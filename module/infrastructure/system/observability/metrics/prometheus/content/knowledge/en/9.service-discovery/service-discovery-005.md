# Kubernetes Discovery by Pod, Service, or EndpointSlice

## 1. Why Does Prometheus Need Service Discovery in Kubernetes?

In Kubernetes, an application can be replicated across many Pods, replaced after deployments, or moved to another node. Pod IP addresses change frequently, so manually declaring individual addresses in `static_configs` quickly becomes obsolete.

**Kubernetes service discovery (Kubernetes SD)** lets Prometheus read information via the Kubernetes API, watch object changes, and dynamically build the **scrape targets** list. However, "discovering an object" does not automatically mean "scraping metrics succeeds": the target must also have the right address, port, path, protocol, access permissions, and relabeling conditions.

This lesson is part of the **Service Discovery** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It is an essential part of operating Prometheus across time series, scraping and discovery, PromQL, label design, recording/alerting rules, TSDB, Grafana, performance, and cardinality control.

After this lesson, you can:

1. Accurately distinguish `role: pod`, `role: service`, and `role: endpointslice` in `kubernetes_sd_configs`.
2. Predict the targets each role generates for an application with multiple Pods, multiple ports, and a Service.
3. Write scrape/relabeling configurations that keep the right workloads, namespaces, metrics ports, and important labels.
4. Design least-privilege RBAC permissions so Prometheus can `list/watch` Kubernetes objects.
5. Diagnose cases where targets do not appear, appear with `up=0`, scrape duplicates, or inflate cardinality.
6. Explain why scraping through a load-balancing Service differs from scraping individual Pods.

## 2. Visualizing an Application Running in a Cluster

Suppose the `production` namespace has a `checkout` Deployment with two Pods:

~~~text
Namespace: production

  Deployment checkout (replicas = 2)
           |
           +---- Pod checkout-a
           |       10.20.1.11
           |       app HTTP :8080
           |       /metrics :9100
           |
           +---- Pod checkout-b
                   10.20.1.12
                   app HTTP :8080
                   /metrics :9100

  Service checkout
           port web     80  -> Pod port 8080
           port metrics 9100 -> Pod port 9100

  EndpointSlice(s) of Service checkout
           10.20.1.11:8080, 10.20.1.12:8080
           10.20.1.11:9100, 10.20.1.12:9100
           (simplified representation for the example)
~~~

Each Pod has the label `app=checkout`. The container declares two ports named `http` and `metrics`; the Service also has two ports named `web` and `metrics`, where port `metrics` uses `targetPort: metrics` to point to the named container port.

A Service with a selector is normally wired by Kubernetes to matching Pod endpoints through one or more **EndpointSlices**. An EndpointSlice is not an "exact copy of a Service": it lists actual endpoints, ports, and conditions, and a single Service can correspond to multiple EndpointSlices.

Relationship diagram:

~~~mermaid
flowchart LR
    P1["Pod checkout-a<br/>10.20.1.11:9100"]
    P2["Pod checkout-b<br/>10.20.1.12:9100"]
    S["Service checkout<br/>checkout.production.svc:9100"]
    E["EndpointSlice<br/>addresses + ports + conditions"]
    K["Kubernetes API<br/>LIST/WATCH"]
    SD["Prometheus<br/>Kubernetes SD"]
    T["Relabeling<br/>and scrape targets"]
    P1 --> E
    P2 --> E
    S --> E
    K --> SD
    SD --> T
    T -. "role: pod" .-> P1
    T -. "role: pod" .-> P2
    T -. "role: service" .-> S
    T -. "role: endpointslice" .-> E
~~~

Arrows from targets illustrate **which unit Prometheus chooses to scrape**, not that the Service forwards traffic to Prometheus. In reality, Prometheus actively sends HTTP requests to the target addresses.

## 3. Comparing the Three Key Roles

Prometheus declares the object type to watch via the `role` field inside `kubernetes_sd_configs`.

| Question | `role: pod` | `role: service` | `role: endpointslice` |
| --- | --- | --- | --- |
| Primary discovery unit | Pods and declared container ports | Services and individual Service ports | Endpoint addresses and ports listed in EndpointSlices |
| Typical scrape address | Pod IP + container port | Service DNS + Service port | Endpoint IP + endpoint port |
| What one target represents | One container port on a Pod | One Service port, possibly forwarding to multiple Pods | One specific backend endpoint per port |
| Can scrape each replica separately? | Yes | Unstable if the Service load-balances across multiple Pods | Yes, when endpoints represent individual Pods |
| Depends on a Service? | Not required | Yes | Usually linked to a Service, though EndpointSlices can also be managed independently |
| Notable metadata | Pod name, Pod IP, phase, ready, container port, labels/annotations | Service name, type, port, labels/annotations | EndpointSlice name, endpoint readiness, endpoint port; may include Service/Pod metadata |
| Good fit for | Metrics from Pods/sidecars independent of a Service | Blackbox probing of a Service address or shared endpoint | Metrics from each actual backend selected by a Service |
| Common pitfalls | A Pod with multiple ports generates multiple targets | Only scraping one random Pod behind Service load balancing | Filtering wrong port, ready condition, or missing EndpointSlices RBAC |

**Choose the role based on what you need to measure:**

- Need **per-Pod** metrics and no Service may exist: use `pod`.
- Need to verify **whether a Service is reachable via DNS/HTTP**: use `service`, often paired with the blackbox exporter.
- Need metrics from **each actual backend of a Service**: use `endpointslice` and filter to the right metrics port.

These three roles are **three intentional alternative or complementary strategies**. If you scrape the same endpoint with both `pod` and `endpointslice` without control, you can produce duplicate series, double scrape counts, or double-count metrics in PromQL.

## 4. General Mechanism of `kubernetes_sd_configs`

A scrape job can be declared as:

~~~yaml
scrape_configs:
  - job_name: example
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - production
~~~

When Prometheus runs **inside the cluster** without `api_server`/`kubeconfig_file` configured, Kubernetes SD normally uses the in-cluster environment, token, and CA mounted from the Prometheus Pod's ServiceAccount. When running outside the cluster, configure Kubernetes API connection details with proper authentication and certificates.

The process can be summarized as:

1. The Kubernetes API returns lists and updates of matching objects for the role.
2. Prometheus creates initial targets and adds **discovery metadata** under internal `__meta_kubernetes_*` labels.
3. `relabel_configs` runs **before scraping** to filter targets, adjust `__address__`, `__metrics_path__`, `__scheme__`, and retain queryable labels.
4. Prometheus scrapes remaining targets at the interval defined in the job.
5. Metric samples receive target labels, undergo sample processing if configured, and are written to the TSDB.

### 4.1. Internal Labels and Labels Stored in TSDB

Example initial labels on a Pod target:

~~~text
__address__="10.20.1.11:9100"
__meta_kubernetes_namespace="production"
__meta_kubernetes_pod_name="checkout-a"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_container_port_name="metrics"
__meta_kubernetes_pod_ready="true"
job="kubernetes-pods"
~~~

`__meta_*` labels serve **pre-scrape relabeling** and do not automatically appear as regular labels in TSDB data. To query by namespace, Pod name, Service, or zone, create stable labels with rules:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
~~~

After relabeling, every sample can carry `namespace="production"` and `pod="checkout-a"`. Keep labels useful for operational investigation; avoid copying all metadata, annotations, or values containing dynamic IDs because cardinality can grow sharply.

### 4.2. Namespace Limits and Selectors

By default, Kubernetes SD can discover across all namespaces permitted by RBAC. If you only care about `production`, limiting namespaces as above narrows scope and clarifies access rights.

Kubernetes SD also supports `selectors` to restrict objects via field/label selectors. Selectors on the **Kubernetes API** reduce the objects sent over the wire when filtered well, though each distinct selector combination can open an extra LIST/WATCH stream. `relabel_configs` filters **after discovery**, so it does not reduce API traffic in the same way. Choose filtering based on cluster scale and actual job count.

## 5. `role: pod` — Scraping Metrics Directly from Each Pod

The `pod` role lists Pods and creates a target for **each declared container port**. If a container declares no ports, Prometheus creates a target **without a port** so you can supply one via relabeling. Therefore, if an app declares `http:8080` and `metrics:9100`, you must filter so you do not mistakenly scrape `:8080/metrics`.

Useful metadata includes:

| Discovery label | Meaning |
| --- | --- |
| `__meta_kubernetes_namespace` | Namespace containing the Pod |
| `__meta_kubernetes_pod_name` | Pod name |
| `__meta_kubernetes_pod_ip` | Pod IP |
| `__meta_kubernetes_pod_label_app` | Value of the `app` label |
| `__meta_kubernetes_pod_annotation_prometheus_io_scrape` | `prometheus.io/scrape` annotation if present |
| `__meta_kubernetes_pod_container_name` | Container name corresponding to the target |
| `__meta_kubernetes_pod_container_port_name` | Container port name |
| `__meta_kubernetes_pod_phase` | Status such as `Running`, `Pending` |
| `__meta_kubernetes_pod_ready` | Ready state as `true`/`false` |
| `__meta_kubernetes_pod_node_name` | Node running the Pod |

### 5.1. Example Scraping Each `checkout` Pod via the `metrics` Port

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods-checkout
    metrics_path: /metrics
    scrape_interval: 15s
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [production]

    relabel_configs:
      # Keep only Pods belonging to the checkout application.
      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: checkout

      # Do not scrape other http/health ports on the Pod.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      # Example policy: scrape only Running and Ready Pods.
      - source_labels: [__meta_kubernetes_pod_phase]
        action: keep
        regex: Running
      - source_labels: [__meta_kubernetes_pod_ready]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service
~~~

With both Pods Ready and the `metrics` port declared, you expect **two targets** with addresses like `10.20.1.11:9100` and `10.20.1.12:9100`. Actual results also depend on Pod status, metadata, network policies, and whether the metrics endpoint is working.

**Two key points:**

- A Service is not required for `role: pod` to work. That makes this role ideal for sidecars or Pods with their own metrics not exposed by a Service.
- If you use `keep` on `pod_ready=true`, unready Pods **are excluded from the target list**. In that case, `up == 0` **cannot detect failures on Pods that were filtered out**. To monitor readiness, pair with `kube-state-metrics` or a suitable discovery/alerting strategy.

### 5.2. The `prometheus.io/scrape` Annotation Has No Automatic Effect

Some organizations place annotations on Pods:

~~~yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/path: "/metrics"
    prometheus.io/port: "9100"
~~~

This is a **configuration convention**, not a mechanism where Prometheus automatically interprets all annotations. You must write relabel rules for annotations to influence target/port/path selection.

Example selecting only Pods marked for scraping:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
    action: keep
    regex: "true"
~~~

Dots and slashes in annotation names are normalized to underscores in discovery labels. When reading `prometheus.io/path` or `prometheus.io/port`, map them to `__metrics_path__` or `__address__` at the appropriate step.

**Pitfall:** if a Pod declares multiple ports and you force *all* discovered targets onto the same port from the annotation, you can generate multiple targets with the exact same address. Prefer naming a container port `metrics` and filtering by port name; only write port-rewriting rules when you understand portless containers or special Pod layouts.

## 6. `role: service` — Stable Service Addresses

The `service` role generates **one target per Service port**. Addresses take the Service DNS plus port form, for example:

~~~text
checkout.production.svc:80
checkout.production.svc:9100
~~~

Crucially, Services typically **load-balance** across backend Pods. Scraping `checkout.production.svc:9100/metrics` may hit Pod A on one scrape and Pod B on the next. When tracking **per-process counters**, alternating backends can cause fake resets from the perspective of a single series, distorting `rate()` and missing full data from both Pods.

Therefore, **do not use Service load balancing as a substitute for scraping each replica individually** when the goal is aggregating traffic/latency across all Pods.

### 6.1. Illustrative Service Role Configuration

~~~yaml
scrape_configs:
  - job_name: kubernetes-service-checkout
    kubernetes_sd_configs:
      - role: service
        namespaces:
          names: [production]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_name]
        action: keep
        regex: checkout
      - source_labels: [__meta_kubernetes_service_port_name]
        action: keep
        regex: metrics
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_service_name]
        target_label: service
~~~

The configuration above only explains how **Service discovery constructs addresses**. For a Service with multiple replicas, do not use it as the primary pipeline for measuring per-Pod traffic. Valid uses are Services backed by a truly global scrape endpoint or jobs designed as **blackbox probes** testing the Service address.

### 6.2. Blackbox Monitoring with the Service Role

A blackbox exporter can accept a Service URL via a `target` parameter, perform an HTTP probe itself, and expose `probe_success` and `probe_duration_seconds`. Here we measure **whether the Service is reachable**, not counters from a random Pod.

Example for a Service with port `web`:

~~~yaml
scrape_configs:
  - job_name: kubernetes-services-blackbox
    metrics_path: /probe
    params:
      module: [http_2xx]
    kubernetes_sd_configs:
      - role: service
        namespaces:
          names: [production]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_name]
        action: keep
        regex: checkout
      - source_labels: [__meta_kubernetes_service_port_name]
        action: keep
        regex: web

      # Pass the original URL into the blackbox exporter's target parameter.
      - source_labels: [__address__]
        regex: (.+)
        target_label: __param_target
        replacement: 'http://$1'
      - source_labels: [__param_target]
        target_label: instance

      # Prometheus scrapes the blackbox exporter itself.
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc.cluster.local:9115

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_service_name]
        target_label: service
~~~

You must deploy and configure the blackbox exporter separately with the `http_2xx` module, ensure Prometheus can reach it, and ensure the blackbox exporter can connect to the Service. Measuring `probe_success` from the exporter's vantage point checks the application network path; it **does not replace** detailed per-backend metrics.

### 6.3. A Service Can Have Multiple Ports

If a Service exposes `web` and `metrics`, `role: service` generates targets for both ports. Failing to filter by port name can make Prometheus send `GET /metrics` to the application HTTP port `web` and receive a 404, causing `up=0`. Identify the port via `__meta_kubernetes_service_port_name` or port number before scraping.

For `ExternalName` Services or selectorless Services, Kubernetes does not necessarily maintain Pod endpoints the same way as standard Services. If you want to measure the logical address, `role: service` may still fit; if you need to scrape specific backends, verify whether EndpointSlices are created and updated.

## 7. `role: endpointslice` — Scraping Each Backend Behind a Service

**EndpointSlice** describes the set of endpoints serving a Service or managed independently. It holds addresses, ports, endpoint conditions (such as `ready`, `serving`, `terminating`), and target object references. The `discovery.k8s.io/v1` API has been widely supported since Kubernetes v1.21.

Prometheus's `endpointslice` role discovers the endpoints listed in EndpointSlices. For endpoints referencing a Pod, Prometheus may also see additional container ports **not listed among endpoint ports**; therefore, explicit port filtering is still required. Beyond EndpointSlice metadata, this role typically attaches metadata for the associated Service and referenced Pod.

### 7.1. Commonly Used Discovery Labels

| Discovery label | Value/meaning |
| --- | --- |
| `__meta_kubernetes_endpointslice_name` | EndpointSlice name |
| `__meta_kubernetes_endpointslice_port_name` | Endpoint port name, e.g., `metrics` |
| `__meta_kubernetes_endpointslice_port` | Endpoint port number |
| `__meta_kubernetes_endpointslice_endpoint_conditions_ready` | Endpoint Ready condition |
| `__meta_kubernetes_endpointslice_endpoint_conditions_serving` | Whether the endpoint is serving traffic |
| `__meta_kubernetes_endpointslice_endpoint_conditions_terminating` | Whether the endpoint is terminating |
| `__meta_kubernetes_endpointslice_address_target_kind` | Target object Kind, typically `Pod` |
| `__meta_kubernetes_endpointslice_address_target_name` | Target object name |
| `__meta_kubernetes_service_name` | Associated Service name when present |
| `__meta_kubernetes_pod_name` | Pod name for targets referencing a Pod |
| `__meta_kubernetes_namespace` | Namespace of the EndpointSlice |

Meta labels exist **only during discovery/relabeling** and must be mapped to regular labels to be queried in PromQL. Avoid retaining the EndpointSlice name as a metric label when tracking long-term Service/Pod metrics: EndpointSlices can be recreated or rebalanced, increasing series count without adding operational value.

### 7.2. Sample EndpointSlice Configuration for Service `checkout`

~~~yaml
scrape_configs:
  - job_name: kubernetes-endpointslices-checkout
    metrics_path: /metrics
    scrape_interval: 15s

    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names: [production]

    relabel_configs:
      # Select endpoints belonging to Service checkout.
      - source_labels: [__meta_kubernetes_service_name]
        action: keep
        regex: checkout

      # Keep only the endpoint port named metrics.
      - source_labels: [__meta_kubernetes_endpointslice_port_name]
        action: keep
        regex: metrics

      # Example: scrape only backends advertised as ready.
      - source_labels: [__meta_kubernetes_endpointslice_endpoint_conditions_ready]
        action: keep
        regex: "true"

      # Convert queryable metadata into regular labels.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_service_name]
        target_label: service
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
~~~

With EndpointSlices holding two backends for Service `checkout`, each having a port named `metrics` and marked Ready, the goal is producing **two targets** at the specific backend addresses: `10.20.1.11:9100` and `10.20.1.12:9100`. Note that EndpointSlices may be split across multiple objects; you do not need to declare individual slice names.

**Why filter ports?** A Service can expose `web`, `metrics`, and potentially inferred container ports. Without filtering `__meta_kubernetes_endpointslice_port_name`, Prometheus might try `/metrics` on non-metrics ports or collect duplicate data.

**Why consider Ready carefully?** If you drop targets when an endpoint is not Ready, you will **have no `up=0` series for that target**. Moreover, in Kubernetes, EndpointSlice's `ready` relates to `serving` and `terminating`; Services with `publishNotReadyAddresses` can make `ready=true` even when a Pod is not normally ready to serve. Choose your filtering policy based on measurement goals and understand field semantics in your Kubernetes version.

### 7.3. EndpointSlice Is Not Just Another Version of `role: pod`

For Pods not selected by any Service, `role: pod` can still see them, whereas `role: endpointslice` will not necessarily see them.

Conversely, a manually created and managed EndpointSlice can contain target addresses **not referencing any Pod**. `role: endpointslice` can discover this backend, but `__meta_kubernetes_pod_*` labels will be absent. If your relabeling requires `pod`, write filtering rules suited to the target kind; do not assume every EndpointSlice target is a Pod.

## 8. RBAC: Prometheus Reads the Kubernetes API, Can It Scrape Pods?

Prometheus runs under a ServiceAccount identity and needs **list/watch** permissions on the resources used by each role. Missing RBAC can leave a job with zero targets even when Pods, Services, or EndpointSlices exist and exporters work fine.

In the example where Prometheus runs as ServiceAccount `prometheus` in namespace `monitoring` and discovers only namespace `production`, you can define namespace-scoped Role and RoleBinding as follows:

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
  name: prometheus-discovery
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-discovery
  namespace: production
subjects:
  - kind: ServiceAccount
    name: prometheus
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-discovery
  apiGroup: rbac.authorization.k8s.io
~~~

This is an **illustrative RBAC setup for the three roles considered**. It assumes namespace `monitoring` already exists and the Prometheus Pod specifies `serviceAccountName: prometheus`. To discover across multiple namespaces, grant permissions per namespace or via ClusterRole/ClusterRoleBinding depending on your design. Enabling `attach_metadata` for Node, Namespace, Deployment, or Job may require **additional permissions** on those resources. Do not grant `cluster-admin` just to fix discovery errors.

Verify identity and permissions:

~~~bash
kubectl -n monitoring get serviceaccount prometheus

kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prometheus \
  -n production

kubectl auth can-i list services \
  --as=system:serviceaccount:monitoring:prometheus \
  -n production

kubectl auth can-i watch endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:monitoring:prometheus \
  -n production
~~~

`kubectl auth can-i --as` checks via impersonation for diagnostics; the caller's account must have impersonation rights or use an equivalent verification method. Beyond `list`, check `watch`: discovery needs dynamic updates when workloads change.

**Two separate permission layers:**

- **Kubernetes API permissions:** whether the ServiceAccount can LIST/WATCH objects.
- **Scrape permissions and connectivity:** whether the Prometheus Pod can pass DNS, NetworkPolicy, mesh, TLS, and auth to GET `http(s)://<target>/metrics`.

Reading a Pod via the Kubernetes API does not guarantee HTTP scraping to the Pod IP will succeed. Conversely, reaching an exporter with `curl` does not mean Kubernetes SD has permission to discover it.

## 9. Observing Discovery and Scrape Status

### 9.1. Inspecting Kubernetes Objects

For the example in namespace `production`:

~~~bash
kubectl -n production get pods -l app=checkout -o wide

kubectl -n production get service checkout -o yaml

kubectl -n production get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide

kubectl -n production describe pod <pod-name>
~~~

These commands confirm Pods have IPs/Ready status, the Service has ports, and EndpointSlices have matching addresses/ports. If a Service selector is wrong, a managed EndpointSlice may lack expected backends even though Pods are running.

### 9.2. Checking from Prometheus's Side

In the Prometheus UI, compare:

- **Service Discovery:** discovered targets, `__meta_kubernetes_*` labels, and relabeling decisions (kept or dropped).
- **Targets:** post-relabeling target list, scrape endpoints, Last Scrape, duration, and scrape errors.
- **Status / Configuration:** the actual configuration loaded by Prometheus, not just files on disk.

PromQL expressions:

~~~promql
# Target exists and scrape succeeded: 1; failed: 0.
up{job="kubernetes-endpointslices-checkout"}

# Number of targets present by service/namespace in TSDB.
count by (namespace, service) (
  up{job="kubernetes-endpointslices-checkout"}
)

# Number of samples returned by exporter before metric relabeling.
scrape_samples_scraped{job="kubernetes-endpointslices-checkout"}

# Traffic per Pod, assuming the exporter emits this counter.
sum by (namespace, service, pod) (
  rate(http_requests_total{
    job="kubernetes-endpointslices-checkout"
  }[5m])
)

# Total Service traffic, summed across Pods.
sum by (namespace, service) (
  rate(http_requests_total{
    job="kubernetes-endpointslices-checkout"
  }[5m])
)
~~~

These examples assume `http_requests_total` exists and labels are preserved as configured above. If your exporter uses a different metric name or needs breakdown by status code, adjust selectors accordingly.

**Distinguish two critical cases:**

- `up{...} == 0`: Prometheus **knows the target**, but the latest scrape failed.
- Query `up{...}` returns no series: the target may **not have been discovered**, was dropped by relabeling, lacks API permissions, the Pod is not Ready and was filtered out, or query labels do not match.

Do not treat "no `up=0` alerts" as proof an application is healthy. For workloads requiring two replicas, combine expected replica counts from Kubernetes/`kube-state-metrics` with discovered target counts.

## 10. Common Configuration Mistakes

| Symptom | Likely cause | How to find and fix |
| --- | --- | --- |
| `role: endpointslice` has no targets | ServiceAccount lacks LIST/WATCH on `endpointslices.discovery.k8s.io`; no EndpointSlice; wrong namespace | Check `kubectl get endpointslices`, RBAC, discovery logs |
| Pod has metrics, yet `role: pod` misses it | No container port declared; `port_name` filter mismatch; Pod filtered by phase/ready | Compare container ports and discovery labels; adjust filter or port |
| `service` role yields one target despite 10 Pods | `service` role creates targets per Service port, not per Pod | Use `pod` or `endpointslice` when per-replica data is needed |
| `up=0` on app HTTP port | Accidentally scraping `web/http` instead of `metrics`; wrong path/TLS | Filter by port name, inspect scrape URL and HTTP errors |
| Target vanishes when Pod is not Ready | `keep ready=true` or EndpointSlice hasn't published backend | Revisit readiness filtering policy; monitor readiness via dedicated metrics |
| Pod is Ready yet scrape still fails | NetworkPolicy, TLS/auth, sidecar, DNS, exporter not running | Test from Prometheus network to target, inspect endpoint and logs |
| Multiple identical targets appear | Running `pod` + `endpointslice` together; forgot port filter; multi-container Pod | Compare `job`, `instance`, and label sets; keep a single scrape strategy |
| `sum(rate(...))` doubles after migration | Old and new jobs scrape the same backends and are summed together | Check job labels, canary migrations, and cleanly retire old job |
| EndpointSlice target lacks `pod` label | Endpoint does not reference a Pod | Keep service/endpointslice labels or design matching selectors |
| `__meta_kubernetes_*` metadata missing in Grafana | Meta labels only exist during discovery | Map to `namespace`, `service`, `pod` in target relabeling |
| API server load jumps after adding selectors | Each selector combination can add a LIST/WATCH stream | Audit selectors, consolidate jobs, and measure API cost |
| `up=1` yet app traffic is 0 | Endpoint scrapes fine, but no requests or broken instrumentation | Check counters, logs, traces, routing, and SLOs; do not equate scraping with business health |

## 11. Optimizing Target Count, Cardinality, and API Load

Number of **scrape targets** and number of **time series** are two different metrics. One target can emit thousands of series; a wrong-port target may not consume much TSDB space yet causes failed requests; a duplicate job can double scrapes and stored data.

Example: an app has 20 Pods, each emitting 1,000 series scraped every 15 seconds:

~~~text
20 Pods × 1,000 series = roughly 20,000 series
20 Pods / 15 seconds = roughly 1.33 scrapes/second
~~~

If the same Pods are scraped again by another job with different `job` labels, stored series can jump to roughly 40,000 (assuming label sets differ and both emit data). If label sets match across scrape sources, sample/timestamp collision risks arise instead. Both cases must be avoided via intentional job design.

Principles:

1. **Filter the exact metrics port** using `container_port_name`, `service_port_name`, or `endpointslice_port_name`; this is usually the most effective way to eliminate bogus targets.
2. **Keep useful, stable labels** like `namespace`, `service`, `pod`, `cluster` when needed. Do not blindly map every rapidly changing annotation or label.
3. **Never create labels from dynamic IDs** like request IDs, user IDs, or raw URLs. Use normalized routes like `/orders/{id}`.
4. **Scope discovery reasonably**, while controlling the number of distinct selectors to avoid overloading the Kubernetes API.
5. **Choose intervals to match need**: more frequent scrapes increase samples, connections, and remote write costs; overly sparse scrapes can miss short incidents.
6. **Manage role migrations in phases**, measuring target and series counts before/after and avoiding double-scraping a workload for too long.

For EndpointSlices, Kubernetes can split endpoints across multiple slices, and updates may briefly leave the same endpoint address present in more than one slice. When designing collection and duplicate checks, watch label sets and potential duplicate targets, especially during rolling updates.

## 12. Hands-On Walkthrough: From a Two-Pod Service to a PromQL Dashboard

Suppose the `checkout` system has two Ready Pods, two ports `http` and `metrics`, and Service `checkout` exposes port `metrics`.

**Step 1 — Take a baseline snapshot.** Use `kubectl get pods`, `get service`, and `get endpointslices` to record Pod addresses and endpoint ports. Confirm the exact port name is `metrics` rather than assuming 9100.

**Step 2 — Pick a scrape strategy.** To observe a specific Pod via Pod IP, use `role: pod`. To aggregate all backends of a Service, pick `role: endpointslice` and filter by service name + port name. To check whether the Service URL is reachable, pick `role: service` + blackbox probe.

**Step 3 — Configure and validate syntax.** Back up your config, write the job, and run:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

If using rule files, validate them separately with `promtool check rules` as needed. Then use the proper reload mechanism (such as SIGHUP or POST `/-/reload` if the lifecycle endpoint is enabled and secured).

**Step 4 — Check Service Discovery.** In the Prometheus UI, confirm discovered labels, initial target counts, and reasons if targets were dropped. Check RBAC before concluding a PromQL error.

**Step 5 — Check Targets.** For EndpointSlice, expect two `:9100` targets if both Pods are published as Ready endpoints. Ensure both show `up=1` and app samples appear.

**Step 6 — Check PromQL/Grafana.** Run the queries from Section 9 and compare per-Pod throughput and totals. If target counts or traffic differ from expectations, check application metrics, readiness conditions, and potentially overlapping scrape jobs.

**Step 7 — Test a rolling update.** Update the app version in a test environment. Watch old Pod IPs vanish, new IPs appear, EndpointSlices update, and targets get rediscovered. Verify dashboards still aggregate cleanly by `service`, while `pod` labels change across the ReplicaSet lifecycle.

**Step 8 — Simulate a failure.** Block connectivity from Prometheus to the metrics port or stop the exporter on one Pod. When a Pod stays in discovery yet fails scraping, `up=0` appears; if the Pod is excluded completely by relabeling, its `up` series disappears. Design alerts for both **scrape failure** and **missing expected targets**.

## 13. Knowledge Check Questions

**Question 1.** Service `checkout` has one metrics port and 12 backend Pods. Using `role: service`, how many targets related to the metrics port does Prometheus create?

*Hint:* Usually **one target for the Service port**. It does not create 12 separate targets for the 12 Pods; if you need each Pod, check `role: pod` or `role: endpointslice`.

**Question 2.** A Pod has two container ports named `http` and `metrics`. Does `role: pod` automatically pick only the `metrics` port?

*Hint:* No. `role: pod` discovers all declared ports. You need `keep` on `__meta_kubernetes_pod_container_port_name="metrics"` or an equivalent rule.

**Question 3.** After switching to EndpointSlice, `up{job="kubernetes-endpointslices-checkout"}` is empty. Before editing PromQL, what should you check?

*Hint:* Actual EndpointSlices, namespace, RBAC for `endpointslices`, service name, endpoint port name, Ready condition, and targets dropped by relabeling.

**Question 4.** Why shouldn't error rates be calculated by scraping counters from a multi-Pod ClusterIP Service?

*Hint:* Each scrape can hit a different backend; per-process counters and histograms cannot be reliably observed through a single Service-level series. Scrape each backend and aggregate appropriately in PromQL.

**Question 5.** You want to retain `namespace` and `service` labels in the TSDB. Is merely seeing `__meta_kubernetes_service_name` in discovered labels enough?

*Hint:* Not yet. Discovery metadata must be converted into regular labels via `relabel_configs` to be queryable after ingestion.

**Question 6.** A Pod is removed from an EndpointSlice during a rollout. Does that necessarily produce `up=0`?

*Hint:* No. A target that disappears may no longer get new `up` samples. Combine present target counts, expected Pod counts, and Kubernetes workload signals to detect coverage gaps.

## 14. Operational Checklist

- [ ] Clearly defined goal: per-Pod metrics, per-Service-backend metrics, or Service blackbox probing.
- [ ] Selected the right `role` and enabled only necessary jobs for workloads.
- [ ] Verified Service selectors, container ports, Service ports, and EndpointSlice ports.
- [ ] RBAC `list/watch` granted for the right resources and namespaces; ServiceAccount attached to Prometheus.
- [ ] Relabeling filters metrics port, namespace, workload, and endpoint conditions matching monitoring goals.
- [ ] `namespace`, `service`, and `pod` labels standardized for dashboards/alerts; metadata is not overused.
- [ ] Validated with `promtool check config` and verified live configuration loaded by Prometheus.
- [ ] Service Discovery shows expected targets; Targets shows successful scrapes and accurate URLs.
- [ ] PromQL dashboards do not double-count data across two jobs scraping the same backends.
- [ ] Alerts exist for scrape failures and detection of missing expected targets/Pods.
- [ ] Observed system behavior during rollouts, Pod IP changes, EndpointSlice updates, and unready backends.
- [ ] Monitored Prometheus resources, scrape rates, active series counts, and remote write costs.
- [ ] Restricted API permissions, secured metrics endpoints, and kept sensitive info out of labels.

**Remember:** `role: pod` starts from Pods and container ports; `role: service` starts from Service addresses/ports; `role: endpointslice` starts from actual backend endpoints. Choosing the right role determines **the unit of data you are measuring**, while relabeling, RBAC, port selection, and PromQL queries determine whether that data is accurate, complete, and trustworthy.

## References

- [Prometheus — Kubernetes service discovery configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config)
- [Prometheus — Relabeling and scrape configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Using RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Prometheus — Operator](https://prometheus-operator.dev/) — Reference when using `ServiceMonitor`/`PodMonitor` instead of raw scrape configs
