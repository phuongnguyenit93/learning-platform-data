# Namespace Selectors and Target Discovery Scope in Kubernetes

A Prometheus server runs in namespace **monitoring**, yet needs to collect metrics from applications in **checkout** and **payments**. One engineer adds a target relabel rule keeping only namespace `checkout` and assumes the Kubernetes API will no longer be queried for other namespaces. Another sets **ServiceMonitor.namespaceSelector** expecting Operator to look for ServiceMonitor objects in those namespaces. Both are confusing different selection layers.

This lesson belongs to the **Kubernetes** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, fitting into operating Prometheus from scraping, discovery, relabeling, PromQL, and TSDB to metric design, recording/alerting rules, Grafana, and cardinality control. Focus: **namespace selectors**, Kubernetes API **LIST/WATCH** scope, **discovered targets**, **scraped targets**, and data actually **ingested into TSDB**.

**Learning objectives:** understand `namespaces.names` and `own_namespace` in Kubernetes SD; distinguish `pod`/`service`/`endpoints`/`endpointslice`/`ingress`/`node`; use Kubernetes label/field selectors instead of post-discovery filtering where appropriate; design least-privilege RBAC; distinguish Prometheus Operator's three selector levels; verify via Targets/Service Discovery/API; and control performance, cardinality, permissions, and scraped data sources.

## 1. Namespaces Play Roles Across Multiple Layers

### 1.1. Namespaced vs. Cluster-Scoped Concepts

Pod, Service, Endpoints, EndpointSlice, and Ingress are all **namespaced resources**. Node is **cluster-scoped** and belongs to no namespace. The namespace hosting the Prometheus Pod (**monitoring**) is not necessarily the namespace of monitored Pods (**checkout**).

~~~text
Cluster
├─ Namespace monitoring
│  └─ prometheus-0
├─ Namespace checkout
│  ├─ Pods checkout-a, checkout-b
│  ├─ Service checkout
│  └─ EndpointSlices checkout-...
├─ Namespace payments
│  └─ Pods payments-a, payments-b
└─ Nodes worker-1, worker-2 (cluster-scoped)
~~~

Consequently, you cannot restrict the **node** role by asking for "nodes in namespace checkout." Restricting node discovery requires a Node-level policy aligned with cluster-scoped RBAC.

### 1.2. Lifecycle Path of a Target

~~~mermaid
flowchart LR
  API["Kubernetes API LIST/WATCH"] --> SD["Kubernetes SD: target groups"]
  SD --> R["relabel_configs: keep/drop/rewrite"]
  R --> S["HTTP scrape /metrics"]
  S --> M["metric_relabel_configs"]
  M --> TSDB["Prometheus TSDB"]
~~~

- **API LIST/WATCH:** selects Kubernetes resources via namespace scope, label/field selectors, and API permissions.
- **Service discovery:** turns visible resources into target candidates with metadata labels.
- **Target relabeling:** keeps/drops targets, rewrites address/port/path, and promotes needed metadata labels into regular labels.
- **Scrape:** fetches metrics over HTTP from active targets.
- **Metric relabeling:** processes samples after HTTP scraping, prior to storage.

Targets dropped after discovery **do not reduce** prior LIST/WATCH work. Metrics dropped after scraping **do not eliminate** the HTTP scrape request.

### 1.3. Scope Comparison Table

| Configuration | Layer Affected | What It Does Not Replace |
|---|---|---|
| **kubernetes_sd_configs.namespaces** | Namespaces of namespaced resources watched by Kubernetes SD | Target relabeling and network access |
| **kubernetes_sd_configs.selectors** | Kubernetes server-side object filtering per role | RBAC and metrics endpoint security |
| **relabel_configs** | Which candidates become active scrape targets | API LIST/WATCH selection |
| **metric_relabel_configs** | Which samples are persisted | Target discovery/HTTP scraping |
| **Kubernetes RBAC** | Which resources the API permits GET/LIST/WATCH on | Valid scrape configs or availability |
| **NetworkPolicy/TLS/authorization** | Connectivity to API/metrics endpoints | Cardinality or label grouping |
| **Operator monitor selectors** | Which monitor CRs are selected, which target namespaces | One-to-one equivalent of native `kubernetes_sd_configs` |

A properly bounded pipeline checks **each layer**, not merely a final label in PromQL.

### 1.4. Namespace Has at Least Three Meanings

1. **The Prometheus Pod's own namespace**: e.g., `monitoring`.
2. **Namespaces containing discovered objects**: e.g., `checkout` or `payments`.
3. **Namespaces containing ServiceMonitor/PodMonitor CRs** when using Operator: may differ from the namespaces of monitored Services/Pods.

When using **`own_namespace: true`** in native Kubernetes SD, it refers to the Prometheus Pod's namespace—**not** a ServiceMonitor's namespace or a dashboard namespace.

## 2. Native Kubernetes SD: `names` and `own_namespace`

### 2.1. Omitting `namespaces` Means All Namespaces

~~~yaml
scrape_configs:
  - job_name: pods-all
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
~~~

If **`namespaces`** is not configured, Prometheus Kubernetes SD defaults to discovering namespaced resources in **every namespace** permitted by the API. Keeping only annotated Pods runs **after discovery** and does not make the Kubernetes API restrict the initial Pod list. This snippet lacks port/path selection and is not a complete production config.

### 2.2. A Fixed Namespace

~~~yaml
scrape_configs:
  - job_name: checkout-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - checkout
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: kubernetes_namespace
~~~

This Kubernetes SD job searches only Pods in **checkout**; having Pods in `checkout` does not guarantee HTTP scrapes succeed. Internal label **`__meta_kubernetes_namespace`** exists only during relabeling; to query it later, promote it to a normal label like **`kubernetes_namespace`** as shown.

### 2.3. Multiple Namespaces

~~~yaml
scrape_configs:
  - job_name: business-namespaces
    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names: [checkout, payments, inventory]
~~~

When a new namespace like `support` is created, it **is not automatically added** to the list. If automatic onboarding is desired, update and reload config from your management source or use a different discovery design. Never switch to all-namespaces while skipping RBAC and capacity review.

### 2.4. The Prometheus Pod's Current Namespace

~~~yaml
scrape_configs:
  - job_name: own-namespace-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          own_namespace: true
~~~

If Prometheus runs in `monitoring` with its service account namespace info, this config discovers Pods only in **monitoring**. It will not find `checkout` even if `checkout` has label `team=monitoring`. For each job, pick **`names`** or **`own_namespace`** explicitly and do not assume combining both behaves like a Kubernetes label selector.

### 2.5. What Actually Reduces API Load?

Suppose a cluster has 1,000 namespaces, with only 5 needing monitoring:

- **`names: [5 namespaces]`** narrows API LIST/WATCH scope for namespaced roles.
- Omitting `namespaces` and using **relabel keep namespace** may still watch objects cluster-wide.
- API **`selectors`** can shrink object list/watch payloads, though many distinct selector combinations create extra watchers that should be measured.
- RBAC **Role + RoleBinding** for five namespaces restricts access; relabeling is never a security control.

If automatic monitoring of every new namespace is required, use all-namespaces SD with explicit RBAC/tenant policies rather than treating label filtering as isolation.

## 3. Role Determines Which Resource Kind Is Discovered

| SD Role | Kubernetes Resources | Namespaced? | Characteristics |
|---|---|---|---|
| **pod** | Pods | Yes | Pod/container port candidates |
| **service** | Services | Yes | Service ports; does not guarantee backend Pods exist |
| **endpoints** | Endpoints | Yes | Addresses/ports from Endpoints objects |
| **endpointslice** | EndpointSlices | Yes | Endpoints from `discovery.k8s.io/v1` |
| **ingress** | Ingresses | Yes | Ingress host/path candidates |
| **node** | Nodes | **No** | One target per Node by default, cluster-scoped |

**`endpointslice`** uses the `discovery.k8s.io/v1` API on modern Kubernetes; RBAC must match that resource. Avoid using both `endpoints` and `endpointslice` for the same workload without deduplication.

With `role: pod`, common meta labels include:

~~~text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_phase
__meta_kubernetes_pod_label_app
__meta_kubernetes_pod_annotation_prometheus_io_scrape
__meta_kubernetes_pod_container_port_name
__meta_kubernetes_pod_node_name
~~~

Kubernetes labels/annotations normalize special characters to underscores in **`__meta_...`** names. Annotation **`prometheus.io/scrape`** has no effect unless a scrape job includes a relabel rule using it.

`role: service` can discover a Service even with zero healthy endpoints; hence **discovered** and **`up=1`** are distinct. With **`endpointslice`**, candidate target counts can exceed Pod counts due to ports and associated metadata; inspect actual target lists.

**Nodes have no namespace**: never assume a Pod job's namespace scope restricts the node role or node listing permissions.

## 4. API Selectors Differ from Target Relabeling

### 4.1. Filtering Kubernetes Objects with Label/Field Selectors

In native Kubernetes SD, **`selectors`** can restrict which resources the Kubernetes API LISTs/WATCHes from the start:

~~~yaml
scrape_configs:
  - job_name: checkout-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [checkout]
        selectors:
          - role: pod
            label: "app=checkout,metrics=enabled"
            field: "status.phase=Running"
~~~

This finds Pods in `checkout` with labels `app=checkout` and `metrics=enabled` in phase `Running`. Kubernetes API label/field selectors **use different syntax from PromQL label matchers**. `Running` does not guarantee the app is ready or HTTP `/metrics` succeeds.

### 4.2. Use Only Valid Selector Roles

| Native Kubernetes SD Role | Valid Selector Roles per Docs |
|---|---|
| `pod` | `pod`; `node` when `attach_metadata.node=true` |
| `endpoints` | `endpoints`, `pod`, `service` |
| `service` | `service` |
| `endpointslice` | `endpointslice` |
| `ingress` | `ingress` |
| `node` | `node` |

Prometheus docs note `endpoints` role supports selectors on `pod`/`service`/`endpoints`; `pod` role supports `node` selector when `attach_metadata.node` is enabled. Never put `role: namespace` or `role: service` inside a Pod SD job expecting valid filtering.

### 4.3. Same Intent, Different Execution Layers

**Server-side Kubernetes selector:**

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout]
    selectors:
      - role: pod
        label: "app=checkout"
~~~

**Target relabeling after Kubernetes discovery:**

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout]
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    regex: checkout
    action: keep
~~~

With matching source labels, both can yield similar active targets. However, the server-side selector reduces Pod objects returned by the Kubernetes API, whereas relabeling still receives all Pod objects in `checkout` before dropping unmatched ones.

### 4.4. Selectors Are Not Always More Efficient

Kubernetes SD can reuse LIST/WATCH informers across multiple scrape configs. Prometheus docs warn that each distinct selector combination can spawn a separate LIST/WATCH and increase Kubernetes API server pressure. On very large clusters with a tiny target subset, server-side selectors can still win.

~~~text
Total cluster Pods:                  80,000
Pods in checkout:                     4,000
Pods app=checkout,metrics=true:         250
Scrape jobs with custom selectors:       20
~~~

Do not assume 20 custom selectors always lower load; measure API QPS/watchers, Prometheus CPU/memory, discovered targets, and network traffic. With only a few namespaces, **`namespaces.names`** is often the simplest and most effective filter.

### 4.5. Field Selectors Depend on Kubernetes API Capabilities

~~~yaml
selectors:
  - role: pod
    field: "spec.nodeName=worker-01"
~~~

This is a Pod field selector example. Not every field on every Kubernetes resource supports field selection; invalid fields cause LIST/WATCH errors. A Node hosts Pods from multiple tenants, so `spec.nodeName` is **not a multi-tenant boundary** either.

### 4.6. Selecting the Right Port After Object Selection

When a Pod has multiple containers/ports, a server-side selector `app=checkout` still emits multiple candidate targets. Use target relabeling to keep the metrics port and preserve namespace:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_container_port_name]
    regex: metrics
    action: keep
  - source_labels: [__meta_kubernetes_namespace]
    target_label: kubernetes_namespace
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
~~~

**Selecting the Pod**, **selecting the port**, and **attaching the namespace label to time series** are three independent steps.

### 4.7. Namespace Labels Are Not a Name List

Native **`namespaces.names`** takes explicit namespace names, not a label expression like `team=checkout` to find Namespace objects.

To filter by Namespace object labels you can enable `attach_metadata.namespace` and relabel, though that filters metadata post-discovery, still requires API permissions, and may still watch many namespace objects. Another option is generating/reloading the `names` list from policy. Operator also has its own namespace selector semantics, covered later.

## 5. Namespace Metadata and Labels Stored in TSDB

### 5.1. `__meta_kubernetes_namespace` Does Not Automatically Appear in PromQL

In Kubernetes SD, **`__meta_kubernetes_namespace`** is an internal label available during target relabeling. To filter by namespace in queries:

~~~promql
sum by (kubernetes_namespace) (
  rate(http_requests_total[5m])
)
~~~

promote it via relabeling:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: kubernetes_namespace
~~~

Never assume metrics include a namespace label just because Prometheus runs inside the cluster.

### 5.2. `attach_metadata.namespace: true`

If labels and annotations from the **Namespace object** are needed, enable:

~~~yaml
scrape_configs:
  - job_name: namespace-labeled-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [checkout, payments]
        attach_metadata:
          namespace: true
    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace_label_observability]
        regex: enabled
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: kubernetes_namespace
~~~

When Namespace `checkout` has label `observability=enabled`, its Pods pass the `keep` rule. This is **relabeling on a namespace label**, not server-side namespace selection by label. Prometheus needs cluster-scoped permission to **list/watch Namespaces** to attach this metadata, in addition to Pod permissions.

### 5.3. Meta Labels Are Normalized

A Namespace with:

~~~yaml
metadata:
  labels:
    platform.example.com/monitor: "true"
    business_unit: checkout
~~~

produces meta labels following the pattern:

~~~text
__meta_kubernetes_namespace_label_platform_example_com_monitor
__meta_kubernetes_namespace_label_business_unit
~~~

Dots, dashes, and slashes in Kubernetes label keys normalize to underscores in Prometheus metadata label names. Some versions also expose `labelpresent`/annotation metadata; inspect the Service Discovery UI to confirm exact label names.

### 5.4. Pod Annotations and Namespace Labels Come from Different Sources

| Information | Where Configured | Example Meta Label |
|---|---|---|
| Pod label `app` | `Pod.metadata.labels` | `__meta_kubernetes_pod_label_app` |
| Pod annotation `prometheus.io/scrape` | `Pod.metadata.annotations` | `__meta_kubernetes_pod_annotation_prometheus_io_scrape` |
| Namespace name | `metadata.namespace` | `__meta_kubernetes_namespace` |
| Namespace label `observability` | `Namespace.metadata.labels` | `__meta_kubernetes_namespace_label_observability` when attached |
| Service label `app` | `Service.metadata.labels` | `__meta_kubernetes_service_label_app` for matching roles |

A Pod with annotation `prometheus.io/scrape=true` **can still be dropped** by a `keep` rule checking a Namespace label if the Namespace lacks `observability=enabled`.

### 5.5. Filtering by Namespace Post-Discovery Does Not Narrow LIST/WATCH

~~~yaml
kubernetes_sd_configs:
  - role: pod
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: "checkout|payments"
    action: keep
~~~

With this config, Prometheus still performs default cluster-wide Pod discovery across all RBAC-permitted namespaces. Only active scrape targets are filtered by relabeling.

### 5.6. Cardinality of Metadata Labels

Keep only query-essential labels like cluster/namespace/service/workload/instance. Never `labelmap` all Pod/Namespace annotations or UIDs, session IDs, and revision hashes into TSDB labels; series counts explode across rollouts, driving up storage, WAL, `remote_write`, and PromQL latency.

Example promoting `app` and `namespace`:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: kubernetes_namespace
  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
~~~

If a Pod lacks the `app` label, define an explicit keep/drop policy rather than silently grouping unlabeled Pods into a misleading bucket.

## 6. RBAC, LIST/WATCH, and Kubernetes API Permission Scope

### 6.1. Config Scope Does Not Grant Permissions

In-cluster Prometheus typically authenticates to the API using its ServiceAccount token and cluster CA. Even if **`namespaces.names: [checkout]`** is right, if the ServiceAccount **lacks list/watch on Pods in `checkout`**, discovery fails.

Conversely, a broad ClusterRoleBinding only authorizes API calls; Prometheus can still be scoped down by `namespaces.names`, selectors, and relabeling. **Granted permissions** and **configured discovery targets** are two independent scopes.

### 6.2. Least-Privilege Role/RoleBinding for Pod Discovery

Example allowing ServiceAccount **`prometheus`** in **`monitoring`** to read Pods in `checkout`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus
  namespace: monitoring
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prom-pods
  namespace: checkout
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prom-pods
  namespace: checkout
subjects:
  - kind: ServiceAccount
    name: prometheus
    namespace: monitoring
roleRef:
  kind: Role
  name: prom-pods
  apiGroup: rbac.authorization.k8s.io
~~~

For both `checkout` and `payments`, create a Role/RoleBinding per namespace or one reusable ClusterRole paired with per-namespace RoleBindings. Never grant **`cluster-admin`** just to list Pods.

### 6.3. EndpointSlice Has Its Own API Group

A Role for EndpointSlice discovery in `checkout` can include:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prom-endpointslices
  namespace: checkout
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
~~~

Bind this to the appropriate ServiceAccount with a RoleBinding. Depending on version and metadata enrichment, the `endpointslice` role needs Pod/Service metadata; granting only core `endpoints` is not enough for EndpointSlices.

### 6.4. Cluster-Scoped Permissions

| Configuration | Permissions Often Needed |
|---|---|
| `role: node` | Cluster-wide LIST/WATCH Nodes |
| `attach_metadata.node: true` | LIST/WATCH Nodes |
| `attach_metadata.namespace: true` | Cluster-wide LIST/WATCH Namespaces |
| `attach_metadata.deployment/job/cronjob` | LIST/WATCH auxiliary resources per Prometheus version |
| `endpoints`/`endpointslice` role with Pod metadata | LIST/WATCH corresponding Pods/Services |

Namespace is a **cluster-scoped resource**, even though Pods inside a namespace are namespaced. When `attach_metadata.namespace` is enabled, a Role inside `checkout` cannot grant permission to list/watch Namespace objects.

### 6.5. Controlled Verification with `kubectl auth can-i`

The following are **read-only** examples requiring the caller to hold impersonation rights or an approved SA permission verification method:

~~~bash
kubectl auth can-i list pods -n checkout \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i watch pods -n payments \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i list endpointslices -n checkout \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i list namespaces \
  --as=system:serviceaccount:monitoring:prometheus
~~~

An error denying impersonation is a permission error on **the user running `kubectl`**, not direct proof that the ServiceAccount cannot list Pods. If `can-i` returns `yes`, it confirms API authorization only—not that target `/metrics` is reachable.

### 6.6. NetworkPolicy Is a Different Layer

~~~text
LIST/WATCH succeeds?      RBAC and Kubernetes API connectivity
Candidate targets exist?  Discovery role, namespace scope, and selectors
Active target?            relabel_configs
Target up=1?              HTTP port/path, TLS, NetworkPolicy, exporter
Metrics in TSDB?          metric relabeling, ingest, labels, and time
~~~

Never grant `cluster-admin` for a target TCP timeout; and never open cluster-wide NetworkPolicies to fix RBAC LIST/WATCH errors.

## 7. Operator Namespace Selectors Are Not Native `namespaces.names`

### 7.1. Three Levels of ServiceMonitor Selection

Prometheus Operator builds config from CRDs: `Prometheus`, `ServiceMonitor`, `PodMonitor`, `Probe`, and `ScrapeConfig`. For ServiceMonitor, the selection chain is:

~~~mermaid
flowchart TD
  A["Prometheus.spec.serviceMonitorNamespaceSelector<br>where to find ServiceMonitor CRs"]
  A --> B["Prometheus.spec.serviceMonitorSelector<br>selects ServiceMonitors by CR labels"]
  B --> C["ServiceMonitor.spec.namespaceSelector<br>where to find target Services"]
  C --> D["ServiceMonitor.spec.selector<br>selects Services by labels"]
  D --> E["ServiceMonitor.spec.endpoints<br>port/path/scrape interval"]
  E --> F["Generated SD, relabel, scrape"]
~~~

Layer **A** selects namespaces containing *ServiceMonitors*, not namespaces containing Pods. Layer **C** selects namespaces containing *Services*, not the Prometheus Pod's namespace.

### 7.2. `nil` and `{}` Mean Different Things Across Fields

| Field | Omitted/null | `{}` |
|---|---|---|
| `Prometheus.spec.serviceMonitorNamespaceSelector` | Prometheus CR's namespace only | All namespaces containing ServiceMonitor CRs |
| `Prometheus.spec.serviceMonitorSelector` | Typically selects no ServiceMonitor CRs | All ServiceMonitor CRs within namespace scope |
| `Prometheus.spec.podMonitorNamespaceSelector` | Prometheus CR's namespace only | All namespaces containing PodMonitor CRs |
| `Prometheus.spec.podMonitorSelector` | Typically selects no PodMonitor CRs | All PodMonitor CRs within namespace scope |
| `ServiceMonitor.spec.namespaceSelector` | ServiceMonitor CR's own namespace | Usually still ServiceMonitor CR's namespace |
| `PodMonitor.spec.namespaceSelector` | PodMonitor CR's own namespace | Usually still PodMonitor CR's namespace |

**Exception:** when all resource selectors (`ServiceMonitor`/`PodMonitor`/`Probe`/`ScrapeConfig`) on a Prometheus CR are null, Operator versions treat configuration as **unmanaged**, which is deprecated. Never leave all selectors null as an intentional discovery strategy.

The same `{}` means **all monitor namespaces** in Prometheus CR namespace selectors, whereas in ServiceMonitor namespace selectors it means **only the monitor's namespace** if `any=false` and `matchNames` is empty. Never extrapolate one field's semantics to the other.

### 7.3. Example: Prometheus CR Selecting a ServiceMonitor CR

Suppose the Prometheus CR is in `monitoring`; the ServiceMonitor CR is in namespace `observability`, which carries label **`allow-monitor=enabled`**, and the monitor CR carries **`monitoring=enabled`**:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  serviceMonitorNamespaceSelector:
    matchLabels:
      allow-monitor: enabled
  serviceMonitorSelector:
    matchLabels:
      monitoring: enabled
~~~

This is the **selection snippet of a Prometheus CR**, not a complete Prometheus deployment manifest. Namespace `observability` must carry `allow-monitor=enabled` for CRs inside it to be evaluated.

### 7.4. ServiceMonitor Selecting a Service in `checkout`

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: observability
  labels:
    monitoring: enabled
spec:
  namespaceSelector:
    matchNames: [checkout]
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

Reading accurately:

1. **`metadata.namespace: observability`** is where the ServiceMonitor CR resides.
2. **`spec.namespaceSelector.matchNames: [checkout]`** is where to search for Services.
3. **`spec.selector.matchLabels.app: checkout`** checks **`Service.metadata.labels`**, not Pod labels directly.
4. **`endpoints.port: metrics`** is the **Service port name**, not an arbitrary numeric port string.

A selected ServiceMonitor does not guarantee targets: the Service might lack `app=checkout` or its port might not be named `metrics`.

### 7.5. ServiceMonitor `namespaceSelector.any` and `matchNames`

~~~yaml
spec:
  namespaceSelector:
    matchNames: [checkout, payments]
~~~

selects Services in `checkout`/`payments`.

~~~yaml
spec:
  namespaceSelector:
    any: true
~~~

selects Services across all namespaces. If **`any=true`**, it takes precedence over `matchNames`. When **`any=false` and `matchNames` is empty**, scope is the ServiceMonitor's own namespace. Never apply these semantics to **`serviceMonitorNamespaceSelector`** on the Prometheus CR.

### 7.6. PodMonitor Is Similar but Selects Pods

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout-pods
  namespace: observability
  labels:
    monitoring: enabled
spec:
  namespaceSelector:
    matchNames: [checkout]
  selector:
    matchLabels:
      app: checkout
  podMetricsEndpoints:
    - port: metrics
      path: /metrics
~~~

The Prometheus CR must have matching **`podMonitorSelector`** and **`podMonitorNamespaceSelector`** to select the PodMonitor CR. **`PodMonitor.spec.selector`** selects target Pod labels, unlike ServiceMonitor selecting Service labels.

### 7.7. Operator Selectors Are Not RBAC

Even when CR selectors are valid, the Prometheus ServiceAccount still needs LIST/WATCH permissions on target Pods/Services/EndpointSlices and network reachability to endpoints. Operator also needs CRD/namespace permissions to generate configs. Helm charts may inject release label selectors; inspect the **rendered CR and generated scrape config**, not just Helm values.

## 8. Two Sample Configs: Native Pod Discovery and Operator ServiceMonitor

### 8.1. Native Sample: Scraping Pod Metrics Only in `checkout` and `payments`

A minimal illustrative Prometheus config file:

~~~yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "business-app-pods"
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics

    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - checkout
            - payments
        selectors:
          - role: pod
            label: "observability=enabled"

    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_phase]
        regex: Running
        action: keep

      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep

      - source_labels: [__meta_kubernetes_namespace]
        target_label: kubernetes_namespace

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
~~~

**Assumptions:**

- Pods in `checkout`/`payments` carry label **`observability=enabled`**.
- Pods declare a **named container port `metrics`**.
- That HTTP port serves metrics at **`/metrics`**.
- Pods are Running, and Prometheus has Pod LIST/WATCH RBAC plus network access to `IP:port`.
- `namespace`/`app` labels are retained for user queries.

If an exporter does not declare its port in the Pod spec despite listening on an internal port, `role: pod` may emit a different candidate, and the port-name `keep` rule will drop the target. Fix the Pod spec/Service or design explicit addressing instead of removing `action: keep` carelessly.

### 8.2. Illustrative Pod Manifest

A test Pod with a named container port:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-metrics-demo
  namespace: checkout
  labels:
    app: checkout
    observability: enabled
spec:
  containers:
    - name: demo
      image: example.invalid/checkout-metrics:replace-with-real-image
      ports:
        - name: metrics
          containerPort: 9091
~~~

This is an **illustrative** manifest; the placeholder image cannot be deployed. To practice, use an approved exporter image that genuinely serves Prometheus metrics on port 9091. Declaring `containerPort` **does not open network connectivity** or start an HTTP server.

### 8.3. Queries to Verify Native Config

After Prometheus reloads successfully, check:

~~~promql
up{job="business-app-pods"}
~~~

~~~promql
count by (kubernetes_namespace, app) (
  up{job="business-app-pods"}
)
~~~

~~~promql
sum by (kubernetes_namespace, app) (
  rate(http_requests_total{
    job="business-app-pods"
  }[5m])
)
~~~

**`up=1`** indicates the HTTP scrape succeeded—not that the app is processing traffic or that **`http_requests_total`** exists. If the Counter is not exposed by the exporter, the rate query is empty even when `up=1`.

### 8.4. An Intentionally Equivalent Operator Config Differs in YAML

Example Service in `checkout`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: checkout
  labels:
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 9091
      targetPort: metrics
~~~

ServiceMonitor:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: observability
  labels:
    monitoring: enabled
spec:
  namespaceSelector:
    matchNames: [checkout]
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

Operator uses the **Service selector** and **Service port name**, not requiring Pod annotation `prometheus.io/scrape` or Pod label `observability=enabled` unless explicitly configured. This ServiceMonitor selection path differs from native `role: pod` in candidate identity and metadata. **Having the same intent to scrape `checkout` does not mean both paths yield identical target labels or addresses.**

### 8.5. Avoiding Overlapping Scrape Jobs

If a Pod is scraped by both native `role: pod` and an Operator ServiceMonitor endpoint, Prometheus can ingest two copies of the same underlying data under different labels. This increases sample volume, `remote_write` cost, and can double-count in aggregate queries.

If final labels happen to be identical, two jobs can cause duplicate sample timestamps/out-of-order errors or series collisions. Assign clear ownership: which job scrapes each metrics endpoint, in which namespace, and which labels legitimately distinguish sources.

### 8.6. Conditional Dynamic Namespace Onboarding

Organizations often want apps in new namespaces to be monitored automatically via labels:

- With **native SD**, defaulting to all namespaces and relabel-filtering by Namespace label is one approach, though it requires cluster-wide LIST/WATCH and `attach_metadata.namespace`.
- With **Operator**, `Prometheus.spec.serviceMonitorNamespaceSelector` can select namespaces holding ServiceMonitor CRs via Namespace labels; `ServiceMonitor.spec.namespaceSelector` specifies target namespaces via `names`/`any`.
- To auto-select targets by Namespace label without a Monitor CR, you need extra automation/CR generation or a platform-supported policy; you cannot simply combine two selectors and call it automatic namespace-by-label selection.

Verify that namespace onboarding still respects namespace RBAC, NetworkPolicy, default-deny metrics endpoints, Service port naming, and tenant ownership.

## 9. Performance, Cardinality, and Reducing Kubernetes API Server Load

### 9.1. Sizing Calculation Before Making Changes

Assume:

~~~text
Cluster has 600 namespaces
Average 150 Pods per namespace
Total Pods ≈ 90,000
Of which 5 production namespaces need monitoring
Each production namespace has 150 Pods, 2 container ports
Each Pod has 1 permitted metrics scrape port
Scrape interval = 30s
Metrics samples per scrape/target = 400
~~~

**All-namespaces scope** with `role: pod` may watch roughly **90,000 Pod objects** for discovery before dropping/relabeling. **`namespaces.names`** with 5 namespaces reduces candidate Pods under these assumptions to roughly **750 Pods**.

With 2 candidate ports per Pod and relabeling keeping one metrics port, roughly 750 active targets are scraped. Estimated sample ingestion:

~~~text
Samples/second = 750 × 400 / 30 = 10,000 samples/s
Samples/day = 10,000 × 86,400 = 864,000,000 samples/day
~~~

This is a **simplified estimate**: real targets vary in sample count, Pod churn, missed scrapes, duplicate targets, and histogram sizes. More importantly, **narrowing namespace discovery only reduces resource watching**, not sample volume if all 750 targets remain scraped.

### 9.2. Server-Side Selectors Reduce Objects, Not Always Watchers

If 5 namespaces have 750 Pods yet only 150 carry `observability=enabled`, selector:

~~~yaml
selectors:
  - role: pod
    label: "observability=enabled"
~~~

can shrink objects transferred from the API. However, multiple scrape jobs with distinct selectors may spin up separate LIST/WATCH caches without sharing them; measure total API requests/connections rather than only counting Pods per response.

### 9.3. Expanding Namespace Scope Increases Costs Even Before Scraping

A new namespace with many Pods/EndpointSlices can increase:

- Discovered target groups and relabel evaluations.
- Kubernetes API LIST/WATCH payloads, object caches, and event processing.
- Prometheus SD CPU and memory.
- Active targets if relabeling/selectors also match.
- Scrape network throughput and TSDB/WAL samples if targets are scraped.
- Duplicate targets if `pod` and `endpointslice`/ServiceMonitor overlap.

Do not wait until the TSDB disk fills to check namespace selection; SD load rises before sample ingestion changes.

### 9.4. Which Layer Does Each Limit Protect?

| Measure | Primarily Protects |
|---|---|
| `namespaces.names` | LIST/WATCH resources in specific namespaces |
| API `selectors` | Number of Kubernetes objects returned per selection |
| RBAC | API access boundary |
| Target relabel `keep`/`drop` | Active targets and scrape workload |
| **`target_limit`** | Number of accepted targets in a scrape config |
| **`sample_limit`** | Number of accepted samples per scrape |
| **`body_size_limit`** | Scrape response body size |
| Metric relabel `keep`/`drop` | Samples ingested after scraping |
| Retention, TSDB cardinality budget | Storage capacity and costs |

When **`sample_limit`** or **`target_limit`** is exceeded, scraping/target acceptance can fail entirely per version behavior—never assume it keeps the first N samples and continues normally. Limits do not replace fixing an overly broad scope.

### 9.5. Distinguishing Candidates, Active, and Dropped Counts

~~~text
Discovered Kubernetes objects
  -> candidate target labels
  -> target relabel
      -> active targets
      -> dropped targets
  -> scrape successes / scrape failures
  -> accepted samples
~~~

Measured metrics should track:

~~~text
API watch objects per namespace/role
Discovered target count
Active target count
Dropped target count
Target up/down count
Scrape samples scraped
Samples post metric relabeling
Head series / TSDB and WAL growth
Kubernetes API QPS/watchers
~~~

A config with **10,000 dropped targets** and 50 active targets does not mean it only fetched 50 objects from the Kubernetes API.

### 9.6. Cardinality Warnings from Namespace/Pod Labels

~~~promql
count by (kubernetes_namespace) (
  up{job="business-app-pods"}
)
~~~

and:

~~~promql
topk(
  10,
  count by (kubernetes_namespace) (
    http_requests_total
  )
)
~~~

help inspect current series by namespace, **without** replacing TSDB historical series/cardinality analysis. Series from deleted Pods across rollouts remain within retention, making distinct historical series exceed current active counts.

Avoid storing Pod UIDs, container IDs, or raw paths/request IDs as unbudgeted metric labels, since each label value creates a distinct time series identity.

### 9.7. Least Privilege Also Limits Blast Radius

A Prometheus instance with cluster-wide LIST/WATCH and broad endpoint scraping can observe far more metadata/labels than necessary. For isolation, align discovery scope + RBAC + NetworkPolicy + endpoint auth; relabeling at the end of the pipeline never hides data already accessed upstream.

## 10. Runbook: Target Namespace Missing or Over-Scraped

### 10.1. Identifying Which Layer Failed

| Symptom | Likely Cause | Check |
|---|---|---|
| Namespace `checkout` missing from candidates | Missing in `namespaces.names`, `own_namespace`, RBAC | Native config, API logs |
| Namespace present, specific Pod missing | Wrong API selector Pod labels/phase/field | Pod labels and selectors |
| Target in Dropped | Relabel keep/drop/port/annotation | Service Discovery UI |
| Active target yet `up=0` | Port/path, TLS, NetworkPolicy, app | Targets last scrape error |
| `up=1` yet metric missing | Exporter not emitting, metric relabel drop | Raw `/metrics`, metric relabel |
| PodMonitor CR exists, no generated job | Wrong Prometheus `podMonitor` selectors | Prometheus CR and PodMonitor labels |
| ServiceMonitor selected, empty targets | `namespaceSelector`/Service labels/port name | Service, endpoints, CR |
| Service scraped twice | Pod + EndpointSlice/ServiceMonitor overlap | Targets/labels |
| API reports Forbidden list/watch | Missing RBAC | ServiceAccount, audit/`auth can-i` |
| API watch/network timeout | API endpoint, proxy, permissions, load | Kubernetes API connectivity |
| Namespace label filter lacks metadata | `attach_metadata.namespace` false or missing Namespaces RBAC | SD meta labels |
| New namespace added, no targets | Static `names` list or CR selectors | Onboarding process |
| `node` role ignores namespace | Node is cluster-scoped | Node role & RBAC |
| Namespace label edited, data disappears | API/target selection changed, series stale | Namespace labels, rules/scrapes |
| Sample limit hit after widening scope | Target explosion/cardinality | Scrape limit, series count |

### 10.2. Step 1 — Pin Down Expected Scope

Document:

~~~text
Prometheus name/namespace:
Native Prometheus or Operator:
Expected target namespace(s):
Kubernetes SD role:
Expected target Service/Pod labels:
Metric endpoint/port/path:
Expected target count:
RBAC ServiceAccount:
Known deny/allow policies:
~~~

Only after defining the **valid expectation** can you decide whether a missing target is a bug or intentionally out of scope.

### 10.3. Step 2 — Inspect the Running Config

For **native Prometheus**, inspect loaded config, scrape job, `kubernetes_sd_configs.namespaces`, selectors, and relabel configs. Editing a file on disk does not prove the server reloaded; check **`prometheus_config_last_reload_successful`** and reload timestamps.

If permitted on the host holding the config:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

This checks syntax and structural rules, not whether the ServiceAccount has API access or endpoints are reachable. Trigger reload via your deployment mechanism or an authorized lifecycle endpoint.

### 10.4. Step 3 — Inspect CRDs When Using Operator

~~~bash
kubectl -n monitoring get prometheus platform -o yaml
kubectl -n observability get servicemonitor checkout -o yaml
kubectl -n checkout get svc checkout-metrics -o yaml
kubectl -n checkout get endpointslices
~~~

Requires Prometheus Operator CRDs, exact names, and read access. Do not assume the ServiceMonitor lives in `checkout` when it actually resides in `observability`.

Trace in order: **Prometheus CR namespace selector → CR label selector → ServiceMonitor target namespace selector → Service labels → named ports → RBAC**.

### 10.5. Step 4 — Inspect Current Pod/Service State

~~~bash
kubectl -n checkout get pods \
  -l app=checkout \
  --show-labels

kubectl -n checkout get services \
  -l app=checkout \
  --show-labels

kubectl -n checkout get endpointslices \
  -l kubernetes.io/service-name=checkout-metrics

kubectl get namespace checkout --show-labels
~~~

If the Kubernetes selector requires `metrics=enabled` and a Pod lacks it, the Pod is excluded from resource selection. If a Namespace label keep rule requires `observability=enabled` and the namespace lacks it, targets are dropped during relabeling.

### 10.6. Step 5 — Verify API Authorization and Reachability Separately

Check Role/RoleBinding for the ServiceAccount; run `can-i` or inspect API audit logs if permitted. If targets are discovered yet HTTP scrapes time out, inspect NetworkPolicy/Service port/Pod readiness/TLS instead of blindly widening API permissions.

If all-namespace discovery is configured while the ServiceAccount only has namespace RoleBindings, unauthorized LIST/WATCH calls fail; align config scope or approved permissions.

### 10.7. Step 6 — Check Service Discovery and Targets UI

- **Service Discovery:** inspect candidates, discovered labels, dropped targets, and relabel reasons where available.
- **Targets:** inspect active targets, endpoints, last scrape, scrape duration, and last error.
- **API `/api/v1/targets?state=any`:** view active/dropped target sets via HTTP API per version.

Never conclude "zero targets" solely because a PromQL query returns an empty vector: the target may be failing scrapes or not emitting that specific metric.

### 10.8. Step 7 — Compare Labels and Prevent Duplicate Scrapes

~~~promql
count by (job, kubernetes_namespace, instance) (
  up
)
~~~

If multiple scrape jobs cover one exporter endpoint, queries show multiple instance series. Determine whether they intentionally scrape distinct ports/metrics or represent unwanted duplication.

Remember when checking relabeling that **internal meta labels vanish** after target processing unless promoted to normal labels.

### 10.9. Step 8 — Verify Sample Ingestion

~~~promql
scrape_samples_scraped{job="business-app-pods"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="business-app-pods"}
~~~

If scrapes succeed yet post-metric-relabeling counts are unexpectedly low, inspect `metric_relabel_configs`. If the app endpoint never emits a metric, Prometheus cannot invent it just because the namespace was discovered.

### 10.10. Step 9 — Small Changes, Before/After Verification

Test in an authorized environment in order:

1. Fix namespace scope to match requirements rather than opening all-namespaces.
2. Fix Pod/Service labels or API selectors.
3. Grant approved least-privilege RBAC.
4. Fix port/path/NetworkPolicy if `up=0`.
5. Adjust relabel selection if candidates are dropped.
6. Fix Operator monitor selectors if the CR is unselected.
7. Measure performance/cardinality before expanding namespace counts.

Record **expected vs. actual targets**, edit timestamp, reload status, rollback, and when data begins appearing. After adding a new target, Prometheus **does not backfill prior history**.

## 11. Controlled Lab: Changing Namespace Scope and Predicting Targets

### 11.1. Scope and Safety Constraints

The lab has **two modes**:

- **Paper simulation** using hypothetical Kubernetes resources and rules without cluster execution.
- **Authorized lab cluster** using only test namespaces and ServiceAccounts—never modifying production RBAC, NetworkPolicy, or labels.

In this STEP_4 authoring workflow, the Kubernetes/Prometheus commands below are **training examples only**; no live cluster is modified.

### 11.2. Hypothetical Inventory

~~~text
Prometheus:
  Name: prom-a
  Pod namespace: monitoring
  ServiceAccount: monitoring/prometheus

Pods:
  checkout/checkout-a
    app=checkout, observability=enabled
    phase=Running
    named ports: http:8080, metrics:9091
  checkout/checkout-b
    app=checkout, observability=enabled
    phase=Pending
    named ports: metrics:9091
  payments/payments-a
    app=payments, observability=enabled
    phase=Running
    named ports: metrics:9091
  sandbox/debug-a
    app=debug, observability=enabled
    phase=Running
    named ports: metrics:9091

Namespace labels:
  checkout: observability=enabled
  payments: observability=enabled
  sandbox: observability=disabled
  monitoring: observability=enabled
~~~

Assume each Pod serves an active metrics HTTP endpoint except `checkout-b`, which is not Running yet. Each Pod port is discovered via Kubernetes Pod role, while actual scrape success is evaluated separately.

### 11.3. Exercise A — Omitting `namespaces` in Pod SD

~~~yaml
kubernetes_sd_configs:
  - role: pod
~~~

**Question:** what is the resource scope?

**Answer:** Prometheus attempts to discover Pods in **all namespaces** permitted by Kubernetes API permissions, not just `monitoring` or `checkout`. Which Pod candidates become active targets still depends on relabel configuration.

### 11.4. Exercise B — `names: [checkout, payments]`

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout, payments]
~~~

**Question:** will Pod `sandbox/debug-a` be discovered by Kubernetes SD in this job?

**Answer:** No. It is outside the `names` list and never enters the job's candidate set, even though it carries `observability=enabled`. Discovery scope differs from a final relabel drop.

### 11.5. Exercise C — `own_namespace: true`

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      own_namespace: true
~~~

**Question:** if the Prometheus Pod runs in `monitoring`, is Pod `checkout-a` selected?

**Answer:** No. `own_namespace` binds to the Prometheus Pod's **`monitoring`** namespace, ignoring Pod labels on `checkout` or ServiceMonitor CR namespaces.

### 11.6. Exercise D — API Pod Selector

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout, payments]
    selectors:
      - role: pod
        label: "observability=enabled"
        field: "status.phase=Running"
~~~

**Question:** which Pods pass resource selection per the inventory?

**Answer:** `checkout-a` and `payments-a`. Pending `checkout-b` is filtered out by the API field selector, and `sandbox` is outside `names`. Target port selection may still emit multiple candidate ports per Pod, so two Pods do not automatically mean exactly two active targets.

### 11.7. Exercise E — Keeping the Named `metrics` Port

Combining Exercise D's config with:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_container_port_name]
    regex: metrics
    action: keep
~~~

**Answer:** the `metrics` candidate ports of `checkout-a` and `payments-a` are kept; `http:8080` on `checkout-a` is dropped. If no exporter listens on the real `metrics` port, HTTP scrapes can still fail even though targets are active.

### 11.8. Exercise F — Difference Between `namespaces.names` and Namespace Relabeling

Config 1:

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout]
~~~

Config 2:

~~~yaml
kubernetes_sd_configs:
  - role: pod
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: checkout
    action: keep
~~~

**Question:** if 100,000 Pods exist outside `checkout`, are these equivalent in API workload?

**Answer:** No. Config 1 watches Pods only in `checkout`; Config 2 can LIST/WATCH every Pod in the cluster before dropping non-`checkout` Pods during relabeling.

### 11.9. Exercise G — Enabling Namespace Label Metadata

Adding:

~~~yaml
attach_metadata:
  namespace: true
~~~

and:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace_label_observability]
    regex: enabled
    action: keep
~~~

**Question:** what additional permission is required?

**Answer:** cluster-scoped list/watch on **Namespaces** to read namespace labels. A Role granting `pods` in `checkout` alone is insufficient for `attach_metadata.namespace`. If Namespace labels are missing, targets can all be dropped even with valid Pod labels.

### 11.10. Exercise H — Comparing Operator Selectors

Suppose:

~~~text
Prometheus CR: monitoring/prom-a
ServiceMonitor CR: observability/checkout
Target Service: checkout/checkout-metrics
~~~

Prometheus CR:

~~~yaml
serviceMonitorNamespaceSelector: {}
serviceMonitorSelector:
  matchLabels:
    monitoring: enabled
~~~

ServiceMonitor CR:

~~~yaml
metadata:
  namespace: observability
  labels:
    monitoring: enabled
spec:
  namespaceSelector:
    matchNames: [checkout]
  selector:
    matchLabels:
      app: checkout
~~~

**Answer:** the Prometheus CR can select the ServiceMonitor in `observability` via `serviceMonitorNamespaceSelector: {}` and matching label; ServiceMonitor finds Services in `checkout` matching `app=checkout`. **The Monitor CR namespace and target Service namespace differ**, which is completely valid when API/network permissions support it.

### 11.11. Exercise I — Changing Prometheus CR Namespace Selector to Null

If **`serviceMonitorNamespaceSelector`** is omitted/set to `null`, under standard CRD rules Prometheus inspects only ServiceMonitor CRs in the Prometheus CR's namespace (`monitoring`). The `checkout` ServiceMonitor in `observability` will not be selected unless moved or the selector updated.

**Never edit `ServiceMonitor.spec.namespaceSelector`** when the actual fault is Prometheus failing to select the ServiceMonitor CR.

### 11.12. Exercise J — Empty `ServiceMonitor.spec.namespaceSelector`

If the monitor CR lives in `observability` and `spec.namespaceSelector: {}`, it searches for Services in **`observability`**, not all namespaces. To target `checkout`, use **`matchNames: [checkout]`**, or `any: true` if cluster-wide discovery is genuinely permitted.

### 11.13. Exercise K — RBAC RoleBinding Placed in the Wrong Namespace

Suppose ServiceAccount `monitoring/prometheus` needs to read Pods in `checkout`, yet its RoleBinding is placed only in `monitoring` referencing a Role in `monitoring`. Can it read `checkout`?

**Answer:** No. A namespaced RoleBinding grants permissions solely in the namespace where the RoleBinding exists. Grant permissions in `checkout` (a RoleBinding in `checkout` or a policy-approved ClusterRoleBinding).

### 11.14. Exercise L — Node Role and `names`

~~~yaml
kubernetes_sd_configs:
  - role: node
    namespaces:
      names: [checkout]
~~~

**Question:** can this serve as a policy selecting "nodes belonging to `checkout`"?

**Answer:** No. Nodes are cluster-scoped. To distinguish nodes serving a workload, use node labels/taints/node selectors with cluster-scoped monitoring; never use Namespace names to imply Node ownership.

### 11.15. Exercise M — Cost When Scope Changes

Assume 600 namespaces × 150 Pods = 90,000 Pods. Only 5 namespaces need monitoring, 150 Pods each.

**Answer:** 750 Pod objects in five-namespace scope vs. up to 90,000 Pod objects in all-namespaces (simplified model)—a **120×** reduction in watched objects. Do not automatically assume CPU/queries/storage drop 120×, because relabeling may yield the same active targets and API watch mechanics have baseline overhead.

### 11.16. Exercise N — Cost with 750 Targets

Each target returns 400 samples, scraped every 30s:

~~~text
750 × 400 / 30 = 10,000 samples/s
10,000 × 86,400 = 864,000,000 samples/day
~~~

This is an ideal sample count, not storage bytes. For floats/histograms, retention, and churn, calculate TSDB/WAL/`remote_write` separately.

### 11.17. Exercise O — Operator Selects Monitor, Zero Targets

Prometheus selects the `checkout` ServiceMonitor CR, yet the Service port is named **`web`** instead of **`metrics`** as specified in `spec.endpoints.port`. Answer: the monitor may generate zero desired scrape targets; align the Service port name or endpoint config per supported API. Do not grant `cluster-admin`.

### 11.18. Exercise P — Target `up=0` Despite RBAC `yes`

A target appears in the Targets UI, survives relabeling, yet scrapes time out due to an egress NetworkPolicy block. Answer: reachability/TLS/network issue, not missing LIST/WATCH. Inspect policies/ports/paths and `lastError`.

### 11.19. Lab Report Template

~~~text
Prometheus deployment mode: native / Operator
Prometheus Pod namespace and SA:
Expected target namespaces:
Kubernetes SD role:
API namespace scope and selectors:
Expected Kubernetes objects:
Discovered target count:
Dropped target count:
Active target count:
RBAC API access:
Network/metrics endpoint reachable:
PromQL labels/metrics checked:
Unexpected duplicates or gaps:
Sample/cardinality impact:
Change decision and rollback:
~~~

The lab is complete when you can distinguish **why a Pod is absent from API discovery**, **why a candidate is dropped by relabeling**, and **why an active target still lacks a metric**, without conflating the three into one generic error.

## 12. Review Questions with Answers

### 12.1. Question 1 — Default When `namespaces` Is Omitted

**Prompt:** `kubernetes_sd_configs.role=pod` with no `namespaces` field. Does it search only Prometheus's namespace?

**Answer:** No. The default is **all namespaces** for namespaced resources, subject to API permissions. It selects only Prometheus's namespace when `own_namespace: true` is configured properly.

### 12.2. Question 2 — `own_namespace`

**Prompt:** Prometheus Pod is in `monitoring`, `own_namespace=true`; is Pod `checkout` in namespace `checkout` discovered?

**Answer:** No. Own namespace here is `monitoring`, independent of ServiceMonitor names or Pod owners.

### 12.3. Question 3 — `names` List

**Prompt:** `names=[checkout,payments]`, and later namespace `inventory` is added. Is `inventory` discovered automatically?

**Answer:** No. `names` is a static list. Config must be updated/reloaded, or a governed dynamic onboarding design used.

### 12.4. Question 4 — `role: node`

**Prompt:** Can you use namespace `checkout` to restrict `role: node` to only Nodes running `checkout`?

**Answer:** No. Nodes are cluster-scoped. Use Node labels, node-level filtering, and cluster-scoped RBAC as needed.

### 12.5. Question 5 — `role: service` Without Backend Pods

**Prompt:** A Service has zero healthy endpoints yet Service SD still yields a candidate. Is that contradictory?

**Answer:** No. `role: service` discovers Service ports without proving endpoints are ready. HTTP scrape/`up` may fail.

### 12.6. Question 6 — EndpointSlice RBAC

**Prompt:** Prometheus uses `role: endpointslice`, yet its ServiceAccount only has `get/list/watch` on core `endpoints`. Is that sufficient?

**Answer:** No. EndpointSlice belongs to API group **`discovery.k8s.io`** and requires permissions on **`endpointslices`**; metadata enrichment may also require Pods/Services.

### 12.7. Question 7 — Relabeling by Namespace

**Prompt:** SD omits `namespaces` and relabel keeps `namespace=checkout`. Does that stop the Kubernetes API from watching Pods outside `checkout`?

**Answer:** No. Relabeling runs after discovery. To narrow API scope, use `namespaces.names` or appropriate API selectors.

### 12.8. Question 8 — API Selectors Differ from PromQL

**Prompt:** Can `selectors.label` in Kubernetes SD use a PromQL label matcher like `{app=~"checkout.*"}`?

**Answer:** No. Kubernetes API selectors use Kubernetes label selector syntax such as **`app=checkout`** or **`app in (checkout,payments)`**, not PromQL instant vector selectors.

### 12.9. Question 9 — Selectors and API Watchers

**Prompt:** Each of 100 scrape jobs has its own server-side selector. Does that guarantee lower Kubernetes API load than using no selectors?

**Answer:** No. Prometheus may not reuse LIST/WATCH informers across distinct selector combinations. Measure watch connections/QPS; server-side filtering shines for very small subsets, not for free.

### 12.10. Question 10 — `attach_metadata.namespace`

**Prompt:** `namespaces.names=[checkout]` with `attach_metadata.namespace=true`. Can a Role inside `checkout` grant list/watch on Namespaces?

**Answer:** No. Namespace objects are cluster-scoped; cluster-scoped permissions are needed to fetch namespace metadata when enabled.

### 12.11. Question 11 — Namespace Meta Label in TSDB

**Prompt:** Prometheus discovers Pods in `checkout`, yet metrics lack `kubernetes_namespace`. Was namespace lost during API discovery?

**Answer:** Not necessarily. **`__meta_kubernetes_namespace`** is an internal label that must be promoted via target relabeling to a regular label like `kubernetes_namespace` unless the exporter sets it itself.

### 12.12. Question 12 — Namespace Metadata Label

**Prompt:** To use `__meta_kubernetes_namespace_label_observability`, is declaring `role: pod` alone enough?

**Answer:** Typically **`attach_metadata.namespace: true`** is required to pull labels from the Namespace object, plus list/watch Namespaces RBAC. Without that metadata, a `keep` rule on that label can drop everything.

### 12.13. Question 13 — Pod Annotations

**Prompt:** A Pod has `prometheus.io/scrape=true`. Does native Prometheus scrape it automatically without a scrape job or relabel rule?

**Answer:** No. Annotations are passive metadata; a Kubernetes SD job with matching selection logic or an Operator/agent mechanism is required.

### 12.14. Question 14 — Target Port Name

**Prompt:** A Pod has ports `web` and `metrics`, and relabeling keeps all `app=checkout` Pods. Is only one target per Pod guaranteed?

**Answer:** No. Pod discovery can emit multiple port candidates. Filter by port name in relabeling and inspect Service Discovery/Targets.

### 12.15. Question 15 — Relabel vs. Metric Relabel

**Prompt:** To avoid performing HTTP scrapes against `sandbox` Pods, should you use `relabel_configs` or `metric_relabel_configs`?

**Answer:** **`relabel_configs`** to drop targets before HTTP scraping. `metric_relabel_configs` only drops samples after the HTTP request already occurred; even better is narrowing namespace/API scope if `sandbox` is completely out of bounds.

### 12.16. Question 16 — Missing RBAC

**Prompt:** Namespace `checkout` has matching Pods, yet Prometheus cannot list/watch pods in `checkout`. Will raising `scrape_timeout` fix it?

**Answer:** No. Fix RBAC or scope per policy. Scrape timeout applies to HTTP scraping, not Kubernetes API authorization.

### 12.17. Question 17 — NetworkPolicy

**Prompt:** Target is active, API discovery is healthy, yet `up=0` due to connection timeout. Must the cause be a wrong namespace selector?

**Answer:** No. Likely causes include NetworkPolicy, port/path, TLS, app/exporter, or proxy. Inspect `lastError` before changing RBAC or selectors.

### 12.18. Question 18 — Operator Namespace Selectors

**Prompt:** Prometheus CR is in `monitoring`, ServiceMonitor CR is in `observability`, and target Service is in `checkout`. Which field selects namespace `observability`?

**Answer:** **`Prometheus.spec.serviceMonitorNamespaceSelector`**. `ServiceMonitor.spec.namespaceSelector` finds **target Services**, not ServiceMonitor CRs.

### 12.19. Question 19 — `null` and `{}` in Prometheus CR

**Prompt:** `Prometheus.spec.serviceMonitorNamespaceSelector` is omitted; does it select ServiceMonitors in every namespace?

**Answer:** No. Null defaults only to the Prometheus CR's namespace; **`{}`** selects all namespaces containing ServiceMonitor CRs per that field's API type.

### 12.20. Question 20 — `null` and `{}` in ServiceMonitor

**Prompt:** A ServiceMonitor lives in `observability` with `spec.namespaceSelector={}`. Does it search every Service in the cluster?

**Answer:** No. With `any=false` and empty `matchNames`, it searches **the ServiceMonitor's own namespace**; cluster-wide requires `any: true` per CRD.

### 12.21. Question 21 — Monitor Labels vs. Service Labels

**Prompt:** `Prometheus.spec.serviceMonitorSelector.matchLabels` requires `monitoring=enabled`, while `ServiceMonitor.spec.selector.matchLabels` requires `app=checkout`. Do both inspect labels on the same object?

**Answer:** No. The first checks **ServiceMonitor CR metadata labels**. The second checks **target Service labels**. Both objects need their respective labels.

### 12.22. Question 22 — Port in ServiceMonitor

**Prompt:** ServiceMonitor sets `endpoints.port=metrics`, while the Service has port 9091 named `web`. Will targets scrape properly?

**Answer:** No. `endpoints.port` normally references the **Service port name**; either rename it to `metrics` or update config per the API.

### 12.23. Question 23 — PodMonitor and ServiceMonitor

**Prompt:** Will `PodMonitor.spec.selector.matchLabels` `app=checkout` discover a Service labeled `app=checkout`?

**Answer:** No. PodMonitor selects **Pods**. ServiceMonitor selects **Services**. Prometheus CR uses separate selectors for each Monitor CRD kind.

### 12.24. Question 24 — ServiceMonitor CR Selected, Empty Targets

**Prompt:** A ServiceMonitor appears in generated config, yet targets are empty. Should you edit `serviceMonitorNamespaceSelector` first?

**Answer:** Not necessarily. Since the CR is already selected, check **`ServiceMonitor.spec.namespaceSelector`**, **`spec.selector`**, Service labels/ports, endpoints, RBAC, and networking; the fault lies downstream.

### 12.25. Question 25 — Pod Sizing Math

**Prompt:** 600 namespaces averaging 150 Pods each, with only 5 namespaces needing monitoring. Approximate Pod object counts in both scopes?

**Answer:** **90,000** Pods for all-namespaces vs. **750** Pods for 5 namespaces—a **120×** ratio under assumptions. That is watched object scope, not necessarily a 120× drop in CPU or sample counts.

### 12.26. Question 26 — Sample Rate

**Prompt:** 750 active targets, 400 samples/scrape each, 30s interval. How many samples/s and samples/day?

**Answer:** **10,000 samples/s**, or **864,000,000 samples/day** continuously. Actual disk size depends on labels, floats/histograms, retention, and compression.

### 12.27. Question 27 — Labels and Cardinality

**Prompt:** What happens if you copy every Pod UID and container revision label into time series labels?

**Answer:** Time-series churn/cardinality spikes on every rollout, increasing TSDB, WAL, `remote_write`, and PromQL costs. Keep only necessary dimensions within a budget.

### 12.28. Question 28 — Scope and Security

**Prompt:** Prometheus has a cluster-wide ClusterRoleBinding, while target relabeling drops all Pods outside `checkout`. Can you claim the ServiceAccount can only view `checkout`?

**Answer:** No. RBAC still grants cluster-wide API read access; relabeling only filters scrape targets post-discovery and creates no Kubernetes authorization boundary.

### 12.29. Question 29 — `target_limit`

**Prompt:** There are 20,000 active candidate targets and the job's `target_limit` is 5,000. Does Prometheus randomly scrape 5,000 and skip the rest?

**Answer:** No. Prometheus marks the target set/scrape config failed when exceeding the limit per version behavior; reduce targets via proper selection and sizing rather than treating limits as sampling.

### 12.30. Question 30 — Missing Metric and `up`

**Prompt:** `up{job="business-app-pods"}=1`, yet `http_requests_total` is empty. Is this a Kubernetes discovery failure?

**Answer:** Not necessarily. Discovery and HTTP scraping succeeded, while the exporter may not emit that metric or `metric_relabel_configs` dropped it. Inspect raw `/metrics` and the sample pipeline.

### 12.31. Question 31 — Watch Volume Unchanged When Dropping Targets

**Prompt:** A job omits `namespaces`, discovers 50,000 Pods, and relabeling keeps only 100. Does the Kubernetes API only serve 100 Pod objects?

**Answer:** No. Relabeling executes after LIST/WATCH; discovery scope can still cover 50,000 objects. To reduce API workload, apply `namespaces.names` or selectors at the discovery layer.

### 12.32. Question 32 — `own_namespace` and Namespace Labels

**Prompt:** Prometheus Pod runs in `monitoring` with `own_namespace=true`, and namespace `checkout` has label `owner=monitoring`. Will it find `checkout`?

**Answer:** No. `own_namespace` means the namespace hosting the Prometheus Pod, not namespaces carrying a matching `owner` label.

### 12.33. Passing Criteria

Learners meet requirements when they can explain **the three namespace/monitor/source scopes**, select proper namespace discovery scopes and API selectors, verify RBAC/NetworkPolicy independently, interpret Operator `nil`/`{}`/`any`/`matchNames` selectors, calculate object/sample volumes, and troubleshoot missing/duplicate targets per layer rather than granting unrestricted cluster-wide access.

## 13. Operations Checklists, Acceptance Template, and References

### 13.1. Discovery Scope Checklist

- [ ] Recorded Prometheus Pod namespace, target namespaces, and Monitor CR namespaces (if Operator)?
- [ ] Identified active SD role: `pod`, `service`, `endpoints`, `endpointslice`, `ingress`, or `node`?
- [ ] Avoided applying namespace scope to cluster-scoped Nodes as if Nodes lived in a namespace?
- [ ] In native Kubernetes SD, explicitly decided among all-namespaces, `names`, or `own_namespace`?
- [ ] If using `names`, have an update/reload procedure when new namespaces are created?
- [ ] If omitting `namespaces`, explicitly confirmed all-namespaces intent along with matching RBAC/capacity?
- [ ] If using API selectors, verified Kubernetes label/field syntax and supported selector roles?
- [ ] Avoided conflating API selectors, target relabeling, and metric relabeling as one layer?
- [ ] If using many distinct selectors, measured API LIST/WATCH overhead instead of assuming optimal?
- [ ] Verified discovered candidates and active targets are two distinct counts?

### 13.2. Metadata, Labels, and Cardinality Checklist

- [ ] Confirmed `__meta_kubernetes_namespace` appears in discovered labels for namespaced roles?
- [ ] To query by namespace, promoted a final time-series label such as `kubernetes_namespace`?
- [ ] Distinguished Pod labels/annotations from Namespace object labels?
- [ ] Enabled `attach_metadata.namespace` only when Namespace labels/annotations are required?
- [ ] When `attach_metadata.namespace` is enabled, granted/governed cluster-scoped LIST/WATCH Namespaces RBAC?
- [ ] Label keys with dots/slashes normalized accurately into meta label names?
- [ ] Verified Namespace-label `keep`/`drop` rules do not accidentally drop valid Pods?
- [ ] Avoided `labelmap` on all Pod/Namespace labels with unbounded cardinality?
- [ ] Defined budgets for active/historical series, sample ingestion, and `remote_write`?
- [ ] Prevented duplicate scrapes across `Pod`/`ServiceMonitor`/`EndpointSlice` roles?

### 13.3. Prometheus Operator Checklist

- [ ] Checked `Prometheus.spec.serviceMonitorNamespaceSelector` for where ServiceMonitor CRs are searched?
- [ ] Checked `Prometheus.spec.serviceMonitorSelector` matching Monitor CR labels?
- [ ] Checked `ServiceMonitor.spec.namespaceSelector` for target Service namespaces?
- [ ] Checked `ServiceMonitor.spec.selector` matching Service labels?
- [ ] Checked `ServiceMonitor.spec.endpoints.port` as the named Service port?
- [ ] For PodMonitor, verified `podMonitorNamespaceSelector`/`podMonitorSelector` on the Prometheus CR?
- [ ] Understood `nil`/`{}` differences between Prometheus selectors and monitor `spec.namespaceSelector`?
- [ ] Verified `any: true` takes precedence over `matchNames` in ServiceMonitor/PodMonitor `NamespaceSelector`?
- [ ] Never confused Monitor CR `metadata.namespace` with target Service/Pod namespaces?
- [ ] When CR is selected by Operator yet targets are empty, checked labels/ports/RBAC?
- [ ] Verified generated Prometheus config and rendered CRs match expected Helm values/IaC?
- [ ] Confirmed Operator and Prometheus ServiceAccounts hold distinct, appropriate permissions?

### 13.4. RBAC and Connectivity Checklist

- [ ] Confirmed exact Pod ServiceAccount used for Kubernetes SD?
- [ ] Grants `list`/`watch` on the exact required resources and namespaces?
- [ ] EndpointSlice role uses API group `discovery.k8s.io`?
- [ ] `role: node` or `attach_metadata.node` has cluster-scoped Nodes permission?
- [ ] `attach_metadata.namespace` has cluster-scoped Namespaces permission?
- [ ] Never used `cluster-admin` or broad ClusterRoleBindings to mask small config mistakes?
- [ ] Distinguished Forbidden LIST/WATCH from HTTP metrics endpoint timeouts?
- [ ] Checked NetworkPolicy/Service DNS/Pod IP/port/path/TLS/auth independently?
- [ ] Metrics endpoints not exposed publicly in violation of multi-tenant policy?
- [ ] When using `kubectl auth can-i --as`, verified caller has impersonation rights or an alternative audit method?

### 13.5. Post-Change Accuracy and Performance Checklist

- [ ] Did not rely solely on `up`; inspected actual target lists and labels?
- [ ] Recorded discovered, dropped, active targets, and scrape errors before/after?
- [ ] Configured `sample_limit`/`target_limit`/`body_size_limit` according to capacity?
- [ ] Monitored Kubernetes API watch/list load and Prometheus discovery CPU/RAM?
- [ ] Verified new namespaces cannot overflow scrape targets or quotas unexpectedly?
- [ ] Confirmed PromQL uses `namespace`/`cluster`/`tenant` labels covering the right population?
- [ ] Checked for duplicate endpoints if multiple jobs collect data?
- [ ] Evaluated series churn/retention when Pods are deleted and recreated?
- [ ] When narrowing scope, transferred ownership of alerts for excluded namespaces?
- [ ] Verified config reload and rollback mechanics rather than merely editing YAML on disk?

### 13.6. Quick Decision Matrix

| Scenario | Preferred Mechanism | Verification Check |
|---|---|---|
| Scrape only `checkout` | `namespaces.names: [checkout]` | No Pods discovered outside `checkout` |
| Scrape `app=checkout` Pods in `checkout` | `names` + API Pod label selector | Accurate object/target counts |
| Keep only Pod `metrics` port | Relabel on Pod container port name | HTTP target uses right port |
| Keep `namespace` label in PromQL | Promote `__meta_kubernetes_namespace` | Queries include `kubernetes_namespace` |
| Select Pods by Namespace label | `attach_metadata.namespace` + relabel, or automation | Namespaces RBAC + meta labels |
| Prometheus Pod monitors its own namespace | `own_namespace: true` | Only objects in own namespace |
| Select monitor CR in `observability` | Prometheus CR `monitorNamespaceSelector` | Generated config includes monitor CR |
| Select `checkout` Service from monitor CR elsewhere | `ServiceMonitor.spec.namespaceSelector` | Target Service belongs to `checkout` |
| ServiceMonitor present, zero targets | Service labels/named port/target namespace/RBAC | Target discovery and Service endpoints |
| Kubernetes API Forbidden | Appropriate RBAC Role/RoleBinding/ClusterRole | Audit or `auth can-i` |
| Target `up=0` due to timeout | NetworkPolicy/endpoint HTTP | Last scrape error, connectivity |
| 50,000 Pod candidates yet 100 active | Narrow scope/API selector if appropriate | Measured API watch load drops |
| Exporter scraped twice | Remove overlapping job/role properly | Zero duplicate series/targets |
| Node metrics per app namespace | Dedicated node/cluster-scope design | Never assume Nodes belong to a namespace |

### 13.7. Acceptance Report Template

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Namespace selectors and target discovery scope

Deployment:
  Native Prometheus / Prometheus Operator:
  Version and Kubernetes API version:
  Prometheus namespace / ServiceAccount:
  Target namespace(s) and policy owner:
  Kubernetes SD role:

Selectors:
  Native namespaces.names / own_namespace:
  Native API selectors:
  Operator Prometheus CR monitor NamespaceSelector:
  Operator monitor CR labels:
  ServiceMonitor/PodMonitor target namespaceSelector:
  Target Service/Pod label selector:
  relabel_configs / metric_relabel_configs:

Security and resources:
  API RBAC list/watch:
  Namespace/Node metadata permissions:
  NetworkPolicy / target TLS and auth:
  Discoverable objects:
  Active/dropped targets:
  sample_limit, body_size_limit, target_limit:
  API watch load / CPU / memory:
  TSDB series and samples per second:

Evidence:
  Expected target inventory:
  Discovered labels and API response:
  Target last scrape status:
  Sample labels in PromQL:
  Duplicate or missing targets:
  Change/rollback and approver:
~~~

If API permissions or actual populations have not been verified, mark **NOT VERIFIED**; never mark PASS merely because a ServiceMonitor was created.

### 13.8. Official Prometheus Documentation

1. [Prometheus — Configuration, Kubernetes SD](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): roles, `namespaces.names`/`own_namespace`, selectors, `attach_metadata`, and meta labels.
2. [Prometheus — Configuration, relabel_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): target relabel actions and internal labels.
3. [Prometheus — Configuration, scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): scrape jobs, timeouts, targets/limits, and metric relabeling.
4. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): Targets API, config/status, and query responses.
5. [Prometheus — Promtool command line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config` and config syntax validation.
6. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric label identity and time series cardinality.
7. [Prometheus — Naming practices](https://prometheus.io/docs/practices/naming/): metric/label naming and avoiding unbounded dimensions.
8. [Prometheus — Kubernetes configuration examples](https://github.com/prometheus/prometheus/blob/main/documentation/examples/prometheus-kubernetes.yml): Kubernetes discovery and relabeling examples.

### 13.9. Official Prometheus Operator Documentation

9. [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `serviceMonitorSelector`, `serviceMonitorNamespaceSelector`, PodMonitor, and `namespaceSelector` semantics.
10. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): inspecting ServiceMonitor selection, generated configuration, targets, and labels.
11. [Prometheus Operator — Design](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/getting-started/design.md): resource selectors, nil vs. empty selectors, and monitor lifecycle.
12. [Prometheus Operator — Getting started](https://prometheus-operator.dev/docs/getting-started/introduction/): roles of CRDs, Operator, and Prometheus instances.
13. [Prometheus Operator — API reference, NamespaceSelector](https://prometheus-operator.dev/docs/api-reference/api/#namespaceselector): `any` and `matchNames` in ServiceMonitor/PodMonitor.
14. [Prometheus Operator — API reference, ServiceMonitorSpec](https://prometheus-operator.dev/docs/api-reference/api/#servicemonitorspec): `selector`, `namespaceSelector`, and `endpoints`.

### 13.10. Official Kubernetes Documentation

15. [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): namespaced/cluster-scoped resources.
16. [Kubernetes — Label selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/): `matchLabels`, equality-based, and set-based selection syntax.
17. [Kubernetes — Field selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/field-selectors/): API-supported fields per resource.
18. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role, ClusterRole, RoleBinding, ClusterRoleBinding, and namespace scope.
19. [Kubernetes — Service accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity for Kubernetes workloads.
20. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): endpoint representation and port/service association.
21. [Kubernetes — Network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network reachability and egress restrictions.
22. [Kubernetes — Authorization overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): permission checks and access boundaries.

**Version note:** Kubernetes SD selectors, `attach_metadata`, and EndpointSlice behavior must be verified against your **running Prometheus/Kubernetes versions**. With Operator, `nil`/`{}` semantics must be checked against the **installed CRD version**. Helm chart values do not replace rendered CRs. Sample commands, namespaces, and images are strictly for authorized labs, not production change instructions.

**Conclusion:** A **namespace selector** does not carry a single universal meaning across the Prometheus ecosystem. **Native Kubernetes SD `namespaces.names`/`own_namespace`** bounds resource discovery by namespace, **API selectors** filter objects prior to relabeling, **`relabel_configs`** determine active scrape targets, and **RBAC/NetworkPolicy** govern access. With **Prometheus Operator**, always separate where **ServiceMonitor/PodMonitor CRs** are selected from where **target Services/Pods** are selected. Sound operations require verifying API scope, candidates, active targets, samples, and permissions **at every layer**, preserving clean labels in PromQL, and controlling cardinality/tenant boundaries before broadening discovery.
