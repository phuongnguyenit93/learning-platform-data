# Endpoint Ports, Metric Paths, and Authentication When Scraping Workloads

## Lesson Objectives

An application running in Kubernetes serves metrics at `http://<pod-ip>:9404/internal/metrics`, while its Service declares `port: 9100` and `targetPort: metrics`. You create a `ServiceMonitor` with `endpoints.port: "9404"`, and Prometheus finds zero targets; you change it to `port: metrics`, and the target is discovered yet fails with `404 Not Found`. After fixing `path`, it reports `401 Unauthorized`. Finally, switching to HTTPS triggers `x509: certificate is valid for ...`. These failures belong to **four distinct layers**: finding the endpoint, choosing the port, constructing the URL, and authenticating/verifying TLS.

This lesson belongs to the **Kubernetes** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. Within operating Prometheus from scraping, service discovery/relabeling, and label design to PromQL, recording/alerting rules, TSDB, Grafana, and cardinality management, this lesson dives into **how Prometheus actually reaches a workload's metrics endpoint**, whether configured via native scrape configs, `ServiceMonitor`, or `PodMonitor`.

After studying this lesson, you will be able to:

1. Identify all four parts of an HTTP scrape: `scheme://host:port/path`, timeout, headers, and target identity.
2. Distinguish **container port**, **Service port**, **targetPort**, **EndpointSlice port**, and **NodePort**, knowing which port each discovery mechanism uses.
3. Design `Service` and `ServiceMonitor` with matching named ports, labels, and namespaces; avoid "zero targets" caused by mismatched selectors.
4. Design `PodMonitor` to scrape Pods directly without a Service; distinguish `port`/`portNumber` from `ServiceMonitor.endpoints.port` selection.
5. Use `kubernetes_sd_configs` with `role: pod` or `role: endpointslice`, understanding `__address__`, `__metrics_path__`, `__scheme__`, `__meta_kubernetes_*` labels, and target relabeling.
6. Configure `metrics_path`, `scheme`, `params`, and `scrape_interval`/`scrape_timeout` for workloads not using the default `/metrics` URL.
7. Implement **Bearer token**, **Basic Auth**, **OAuth2**, or **mTLS** via appropriate files/Secrets; distinguish **Kubernetes API** access tokens from **workload metrics endpoint** credentials.
8. Understand HTTPS certificate validation and why `insecure_skip_verify: true` is never a valid production solution.
9. Analyze the differences between `401`, `403`, `404`, `503`, `connection refused`, `timeout`, `x509`, and **undiscovered targets**.
10. Use Prometheus Targets/Service Discovery UI, HTTP API, `kubectl`, and `promtool check config` to prove each layer works.
11. Design least-privilege RBAC/NetworkPolicies, minimizing metrics token exposure and accidental scraping of sensitive endpoints.
12. Complete labs, exercises, and runbooks for verified rollouts rather than randomly toggling ports or disabling TLS.

> **Scope & Versions:** Examples are based on official Prometheus, Kubernetes, and Prometheus Operator documentation. Some CRD fields such as `PodMonitor.podMetricsEndpoints.portNumber` depend on the installed Operator/CRD version; `ServiceMonitor.endpoints.port` is the **Service port name**; `PodMonitor.podMetricsEndpoints.port` is the **Pod port name**. Illustrative URLs, Secret names, namespaces, and versions do not represent real production resources. Verify against your running CRD using `kubectl explain` and check permissions before deploying.

## 1. Scraping a Workload in Kubernetes Is Actually an HTTP Request

### 1.1. Four Required URL Components

A Prometheus target has a URL:

```text
http://10.42.1.25:9404/internal/metrics
└─┬─┘ └───┬───┘ └┬─┘ └──────┬──────┘
scheme      host    port      path
```

Every component must be right:

- **Scheme:** `http` or `https`; independent of whether the Service is `ClusterIP` or `LoadBalancer`.
- **Host:** Pod IP, Service DNS, EndpointSlice address, or proxy matching the discovery type.
- **Port:** TCP port **actively listening** in the workload/sidecar; never guess from the app name.
- **Path:** real HTTP route where the application exposes metrics—`/metrics`, `/actuator/prometheus`, `/internal/metrics`, or a team-defined route.

Beyond the URL, the request may require an **Authorization header, Basic Auth, OAuth2 token, client certificate, CA trust, and TLS SNI**. A target is "UP" only when Prometheus receives a valid metrics response within scrape limits; HTTP `200` with non-Prometheus/OpenMetrics content still fails the scrape.

### 1.2. Two Common Deployment Paths

```mermaid
flowchart TB
  A["App Pod: :9404/internal/metrics"] --> B["Pod port name: metrics"]
  B --> C["Service: port 9100 → targetPort metrics"]
  C --> D["ServiceMonitor: endpoints.port=metrics"]
  B --> E["PodMonitor: podMetricsEndpoints.port=metrics"]
  D --> F["Prometheus Operator generates scrape_config"]
  E --> F
  F --> G["Prometheus HTTP scraper"]
  G --> A
```

Without Operator, Prometheus can use `kubernetes_sd_configs` and `relabel_configs` directly. Both paths ultimately produce **a list of target URLs** for the HTTP scraper.

### 1.3. Never Mistake Discovery for Reachability

A target appearing in the Prometheus Targets UI means **discovery and relabeling produced a scrape target**. It **does not prove**:

- The container is actually listening on that TCP port.
- The Service has valid EndpointSlices/backing Pods.
- NetworkPolicies/firewalls allow the Prometheus Pod to connect.
- The URL path is right or returns valid exposition format.
- Prometheus's token/cert has permission to read metrics.
- The TLS certificate matches the DNS/SNI address.

Layered debugging:

```text
No target             → selectors / discovery / RBAC / target relabeling
Target DOWN, TCP fail → Pod listener / port / EndpointSlice / NetworkPolicy
Target DOWN, HTTP 404 → metrics path
Target DOWN, 401/403  → authentication / authorization
Target DOWN, x509     → TLS trust / hostname / certificate
Target DOWN, parse    → metrics payload / protocol / content type
Target UP             → endpoint scraped successfully on last attempt
```

### 1.4. Where Should You Probe From?

`kubectl port-forward` from a laptop does not prove the **Prometheus Pod** can reach the same endpoint. Port-forwarding tunnels through the API server and kubelet/proxy layers, whereas real scrapes travel **from Prometheus's network** to the Pod IP or Service DNS. End-to-end reachability is only proven when probing from **the same namespace/network policy context** or an environment with equivalent network conditions to Prometheus.

## 2. From Container Port to Service Port and EndpointSlice Port

### 2.1. Running Example Workload

Assume application `payments-api`:

| Component | Illustrative Value | Role |
|---|---|---|
| Namespace | `apps` | Kubernetes resource location |
| Pod label | `app: payments-api` | Service/PodMonitor selector |
| App port | `8080`, named `http` | Business API |
| Metrics port | `9404`, named `metrics` | Dedicated HTTP exporter |
| Metrics path | `/internal/metrics` | Non-default `/metrics` |
| Service name | `payments-api-metrics` | Groups Pod endpoints |
| Service port | `9100`, named `metrics` | Service-side port |
| Service targetPort | `metrics` | Maps to Pod container port named `metrics` → 9404 |

### 2.2. Deployment/Pod Declaring the Metrics Port

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: apps
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: app
          image: example.invalid/payments-api:validated-version
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
            - name: metrics
              containerPort: 9404
              protocol: TCP
```

**Important:** `containerPort: 9404` is declarative metadata; it **does not automatically bind port 9404**. The runtime/process inside the container must actually bind the proper interface and TCP port. If the app binds only `127.0.0.1:9404` inside the Pod, a scraper in another Pod cannot connect via **`Pod IP:9404`**. Usually it must listen on `0.0.0.0:9404` or an accessible interface with appropriate network controls.

The image is a placeholder: do not deploy this manifest directly. For practice, use a real exporter image and verify its port in image docs.

### 2.3. Service Mapping a Named Port

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payments-api-metrics
  namespace: apps
  labels:
    app: payments-api
    monitoring: enabled
spec:
  type: ClusterIP
  selector:
    app: payments-api
  ports:
    - name: metrics
      port: 9100
      targetPort: metrics
      protocol: TCP
```

Meaning:

```text
Service DNS:
  payments-api-metrics.apps.svc.cluster.local:9100
                    │
                    ▼ Service.port → Service.targetPort
EndpointSlice:
  10.42.1.25:9404  (Pod 1, port name metrics)
  10.42.2.19:9404  (Pod 2, port name metrics)
                    │
                    ▼
Workload /internal/metrics
```

`port: 9100` is the **Service port**. `targetPort: metrics` references the **named container port**, here `9404`. For a Service backed by multiple Pods, Kubernetes manages an `EndpointSlice` listing the matching backend Pod endpoints.

### 2.4. Why Are There Three Numbers Without Three Listeners?

| Declaration | Binds a Socket in the Pod? | When Is It Used? |
|---|---|---|
| `containerPort: 9404` | **Does not bind**; app must listen | Metadata helping tools/Services/PodMonitors identify ports |
| `Service.spec.ports[].port: 9100` | Creates no new app listener in Pod | Clients calling ClusterIP/Service DNS on port 9100 |
| `Service.spec.ports[].targetPort: metrics` | References Pod named port 9404 | Kube-proxy/traffic layer routing to workload |
| `EndpointSlice.ports[].port: 9404` | Points to backend port on Pod | Service discovery via `endpointslice` |
| `nodePort` (if NodePort) | Receiving port on Node | Not default for pod-level metrics scraping |

When scraping **Pod IPs or EndpointSlice targets**, you normally see `:9404`. When scraping **Service DNS directly**, you normally use `:9100`. When using **ServiceMonitor**, `endpoints[].port` is the string `metrics`—**not** `"9100"` or `"9404"`.

### 2.5. What Happens with the Wrong Port Name?

```yaml
# Wrong intent: this expects the Service port name, not a number.
endpoints:
  - port: "9404"
```

In the sample Service, `spec.ports[0].name` is `metrics`, so Operator cannot match a port named `9404`. The result is usually **no targets generated**, not HTTP 404. Fix:

```yaml
endpoints:
  - port: metrics
```

### 2.6. Multiple Containers, Multiple Ports

A Pod may run a separate sidecar exporter:

```text
Pod payments:
  container app:       :8080 /api
  container exporter:  :9404 /metrics
```

Port `metrics` belongs to the **exporter sidecar**. Scraping `http` on 8080 may yield 404 on `/metrics` even while the exporter runs cleanly. With `role: pod`, each declared container port can emit a candidate target; use `keep` on `__meta_kubernetes_pod_container_port_name="metrics"`.

## 3. Choosing a Scrape Model: ServiceMonitor, PodMonitor, or Native Scrape?

### 3.1. Decision Matrix

| Approach | Discovery Source | Port Selection | When to Use |
|---|---|---|---|
| `ServiceMonitor` | Services selected by labels, then Service endpoints | **Service port name** `endpoints[].port` | App has a stable Service managed via Prometheus Operator |
| `PodMonitor` | Pods selected directly by labels | **Pod/container port name** `podMetricsEndpoints[].port` or supported `portNumber` | Workload has a dedicated metrics port without needing a Service |
| Prometheus `kubernetes_sd_configs role: pod` | Pods/containers | Metadata `__meta_kubernetes_pod_container_port_*` or target relabeling | Managing scrape config directly, needing custom logic |
| `role: endpointslice` | EndpointSlices of Services | EndpointSlice backend port + metadata | Scraping individual Service backends via modern Kubernetes SD |
| `role: service` | Service DNS/port | Service port | Scraping load-balanced Service address; **not** per-Pod representation |
| `static_configs` | Fixed `host:port` | Host:port in config | Labs or special cases; Pod IPs change so unsuitable long term |

### 3.2. ServiceMonitor Is Not Selected by Pod Labels

When using `ServiceMonitor.spec.selector.matchLabels`, the selected object is **Service metadata labels**. Then `Service.spec.selector` selects **Pods**. The two selectors operate at **two distinct layers**.

```text
Prometheus CR selects ServiceMonitor CR
         │
         ▼
ServiceMonitor.spec.selector selects Service metadata labels
         │
         ▼
Service.spec.selector selects Pod labels
         │
         ▼
EndpointSlice enumerates Pod IP + backend port
         │
         ▼
Prometheus targets
```

Putting `monitoring: enabled` **only on the Pod** and omitting it from the Service prevents the ServiceMonitor from matching the Service, even while the Service routes traffic properly.

### 3.3. PodMonitor Selects Pod Labels Directly

`PodMonitor.spec.selector` selects Pods. No Service object is needed; however, `PodMonitor.podMetricsEndpoints[].port` must reference the **port name declared in the Pod spec** (or `portNumber` if Operator/CRD supports it). If the Pod declares no matching port, Operator may generate no target for that endpoint.

### 3.4. No Need for NodePort/LoadBalancer for Internal Metrics

When Prometheus runs in-cluster and can reach Pods/Services, **ClusterIP and pod/endpoints discovery suffice**. Exposing metrics externally via `NodePort`/`LoadBalancer` just for scraping unnecessarily widens the attack surface—especially risking leaking hostnames, tenant labels, or internal telemetry.

## 4. Configuring `ServiceMonitor` with the Right Port, Path, and Namespace

### 4.1. `ServiceMonitor` Manifest for the Sample Workload

Assuming Prometheus Operator is deployed, the `Service` is in `apps`, and you place the `ServiceMonitor` in `monitoring`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: payments-api
  namespace: monitoring
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      monitoring: enabled
      app: payments-api
  endpoints:
    - port: metrics
      path: /internal/metrics
      scheme: http
      interval: 15s
      scrapeTimeout: 10s
```

**All three layers must match**:

1. Prometheus CR **selects the ServiceMonitor object** with `metadata.labels.team=payments` in namespace `monitoring`.
2. ServiceMonitor `spec.namespaceSelector.matchNames=[apps]` **selects the namespace containing the Service**.
3. ServiceMonitor `spec.selector.matchLabels` **selects Service metadata labels** `monitoring: enabled` and `app: payments-api`.

Once matched, `endpoints.port: metrics` looks up `Service.spec.ports[].name="metrics"`; the Service maps that to Pod container port `9404`. Each resulting endpoint target scrapes `http://<pod-ip>:9404/internal/metrics` (via Operator-generated target discovery).

### 4.2. `spec.endpoints[].port` Is Never the Pod Port Number

In ServiceMonitor:

```yaml
# Right for the example Service:
endpoints:
  - port: metrics
```

In Service:

```yaml
ports:
  - name: metrics
    port: 9100
    targetPort: metrics
```

In Pod:

```yaml
ports:
  - name: metrics
    containerPort: 9404
```

Referencing by **name** survives changing the Pod port from 9404 to 9405, as long as Service `targetPort: metrics` still points to the Pod port name and the app listens on the updated port.

### 4.3. `ServiceMonitor.endpoints.targetPort` Is Not `Service.targetPort`

The Prometheus Operator API includes a legacy field `ServiceMonitor.spec.endpoints[].targetPort` that can pick **container port name/number** from Pod metadata in some setups. It is **different** from `Service.spec.ports[].targetPort` on a Kubernetes Service.

- `ServiceMonitor.endpoints.port`: **name of the Service port**, recommended for Service-backed targets.
- `ServiceMonitor.endpoints.targetPort`: relies on Pod container port metadata, **fails** for non-Pod-backed endpoints, and can yield "no targets" if the listener port is undeclared on the Pod.
- `Service.spec.ports[].targetPort`: backend port to which Service traffic routes.

For workloads with a Service, the cleanest choice is **`ServiceMonitor` `port: metrics`** with consistent Service port naming. Avoid copying `targetPort: 9404` into ServiceMonitor just because the container port is 9404 unless justified and verified against your CRD.

### 4.4. A Service with Two Ports: Choose the Right One

```yaml
spec:
  ports:
    - name: http
      port: 80
      targetPort: http
    - name: metrics
      port: 9100
      targetPort: metrics
```

If `endpoints.port: http`, Prometheus attempts `<pod-ip>:8080/internal/metrics` and gets `404` or `401` depending on the app. If `endpoints.port: metrics`, it hits `<pod-ip>:9404/internal/metrics`. Never assume `Service.spec.ports[0]` by array order is the metrics port.

### 4.5. Extending to Two Metrics Endpoints

A workload with an app metrics endpoint and a sidecar endpoint:

```yaml
spec:
  endpoints:
    - port: metrics
      path: /internal/metrics
      interval: 15s
    - port: envoy-metrics
      path: /stats/prometheus
      interval: 30s
```

Declare both **Service ports** and backing listeners. Verify series uniqueness: never let both endpoints emit identical metric names with identical label sets if they represent separate time series. Operator defaults usually attach distinct `job`/`endpoint`/`instance` labels, yet verify final labels rather than guessing.

### 4.6. How Does the Prometheus CR Select the `ServiceMonitor` Itself?

Illustrative Prometheus CR spec snippet:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  serviceAccountName: prometheus
  serviceMonitorSelector:
    matchLabels:
      team: payments
  # Omitting serviceMonitorNamespaceSelector: searches monitors only in
  # the Prometheus CR's namespace per standard CRD behavior.
  # Other fields (resources, replicas, storage...) omitted in this snippet.
```

Here `serviceMonitorSelector` matches **ServiceMonitor `metadata.labels`**, not Service labels. If the ServiceMonitor lacks `team: payments` or a Helm chart requires `release: monitoring-stack` instead of `team`, the monitor **will not enter generated config**.

**Deployment caveat:** Helm charts and Operator setups vary in selector defaults, and `nil` vs. `{}` differ; check the **rendered CR spec** and version docs. When selecting monitors in namespaces outside Prometheus's own, configure `serviceMonitorNamespaceSelector` appropriately rather than confusing it with `ServiceMonitor.spec.namespaceSelector`.

### 4.7. Two Easy-to-Confuse Namespace Selectors

```text
Prometheus.spec.serviceMonitorNamespaceSelector
    │
    └── Selects namespaces CONTAINING ServiceMonitor objects.

ServiceMonitor.spec.namespaceSelector
    │
    └── Selects namespaces CONTAINING Service objects to scrape.
```

For example, if Prometheus and ServiceMonitor both live in `monitoring` while the Service lives in `apps`, you generally do not need a cross-namespace selector **on the Prometheus CR** to find the ServiceMonitor; you need `ServiceMonitor.spec.namespaceSelector.matchNames: [apps]` to find the **Service in `apps`**. Operator may also set `ignoreNamespaceSelectors` or restrict cross-namespace selection; verify active config and permissions.

### 4.8. ServiceMonitor Exists, Yet Missing from Targets UI

Proceed in order:

1. `kubectl -n monitoring get servicemonitor payments-api -o yaml` — does the CR exist with the expected `labels.team`?
2. `kubectl -n monitoring get prometheus platform -o yaml` — do `serviceMonitorSelector`/namespace selector match the CR?
3. `kubectl -n apps get service payments-api-metrics -o yaml` — do Service metadata labels match the monitor selector?
4. `kubectl -n apps get endpointslice -l kubernetes.io/service-name=payments-api-metrics` — are backend addresses and named ports present?
5. Inspect generated Prometheus config and the **Service Discovery UI**, including dropped targets if visible.
6. Only once the target appears should you debug HTTP `401`/`404`/`x509`.

Never edit tokens/CAs to "fix" a ServiceMonitor that Operator never even selected—that is a discovery error, not an HTTP scrape error.

## 5. `PodMonitor` — Scraping Pods Directly by Declared Port

### 5.1. When Is It Appropriate?

An exporter/sidecar exposes `containerPort: 9404` without a dedicated Service, or you want to select Pods by labels independently of Services. `PodMonitor` selects Pods directly, still requiring network reachability from Prometheus.

### 5.2. PodMonitor for the `payments` App

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: payments-api
  namespace: monitoring
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: payments-api
  podMetricsEndpoints:
    - port: metrics
      path: /internal/metrics
      scheme: http
      interval: 15s
      scrapeTimeout: 10s
```

Unlike ServiceMonitor:

- `spec.selector` matches **`Pod.metadata.labels`** directly.
- `podMetricsEndpoints.port: metrics` matches `Pod.spec.containers[].ports[].name` on a container.
- Service `payments-api-metrics` is not needed to generate targets.
- The Prometheus CR must **select the PodMonitor object** via `podMonitorSelector` and its namespace selector; creating a PodMonitor CR alone does not load it automatically.

### 5.3. Numeric Ports with `portNumber` — Operator Version Dependent

Current Prometheus Operator APIs support:

```yaml
podMetricsEndpoints:
  - portNumber: 9404
    path: /internal/metrics
```

**Important condition:** the Pod must **declare `containerPort: 9404` in PodSpec**; this field does not generate targets for undeclared ports. Older CRD/operator versions lack `portNumber`; `kubectl explain podmonitor.spec.podMetricsEndpoints.portNumber` reveals availability. The legacy `targetPort` field is marked deprecated; prefer port name or `portNumber` when CRD-supported.

### 5.4. Pods with Multiple Containers

`role: pod` can emit one target per declared port. PodMonitor matches the specified name/number; if two containers declare conflicting port names, verify the actual targets. Prefer **unique port names per Pod** and clear sidecar ownership.

### 5.5. PodMonitor Picking the Wrong Container API Port

```yaml
podMetricsEndpoints:
  - port: http
    path: /internal/metrics
```

If `http` maps to port 8080 while metrics live on `metrics` 9404, targets go `DOWN` with HTTP 404, connection reset, or non-metrics responses. Fix **the port name in PodMonitor**, not any Service port (since PodMonitor does not select Services).

### 5.6. Comparison Table When Workloads Change

| Change | ServiceMonitor | PodMonitor |
|---|---|---|
| Pod IP changes during rolling update | EndpointSlice updates automatically if Service selector matches | Pod discovery updates automatically if labels match |
| Pod metrics port changes 9404→9500, name stays `metrics` | Service `targetPort: metrics` resolves by name; ServiceMonitor unchanged | PodMonitor `port: metrics` still resolves by name |
| Service port name changes `metrics`→`telemetry` | **Must update ServiceMonitor `port`** | Unaffected if Pod port name stays `metrics` |
| No Service created | No Service to select | Still selects Pods directly |
| Pod omits named port `metrics` | May break backend mapping or need alternate `targetPort` | `port: metrics` selects no targets |
| Prometheus does not select CR | No scrape config generated from CR | Same, must match `podMonitorSelector` |

### 5.7. Do Not Create Both Monitors Accidentally

If both a `ServiceMonitor` and a `PodMonitor` scrape **the same Pod:port/path**:

- Prometheus may generate **two scrape jobs/targets** for the same exporter.
- Samples can be ingested under two label sets (double-counting queries) or collide in identity if relabeled identically.
- Increases scrape traffic, WAL ingest, `remote_write` costs, and high-cardinality churn.

Establish clear **ownership** of each metrics endpoint: ServiceMonitor or PodMonitor as primary, with any overlap intentional; check `count by(job, instance, endpoint) (up)` and the Targets UI to catch duplicates.

## 6. Which Port Appears in `/api/v1/targets`?

### 6.1. Scrape Address After Target Relabeling

Prometheus uses internal label `__address__` as `host:port`; after relabeling, it builds the scrape URL from:

```text
__scheme__://__address__/__metrics_path__
```

By default, `scheme` is `http` and `metrics_path` is `/metrics`. With Operator ServiceMonitor/PodMonitor, those fields translate into scrape config and targets are relabeled from discovery metadata.

### 6.2. With `role: pod`

Pod:

```yaml
ports:
  - name: metrics
    containerPort: 9404
```

Kubernetes pod SD supplies target metadata:

```text
__address__="10.42.1.25:9404"
__meta_kubernetes_pod_container_port_name="metrics"
__meta_kubernetes_pod_container_port_number="9404"
__meta_kubernetes_namespace="apps"
__meta_kubernetes_pod_name="payments-api-abc..."
```

Use `keep` on `__meta_kubernetes_pod_container_port_name` to avoid scraping API ports by mistake.

### 6.3. With `role: endpointslice`

The metrics Service's EndpointSlice may list `10.42.1.25:9404` and `10.42.2.19:9404`. `role: endpointslice` discovers backend endpoint addresses/ports plus Service/EndpointSlice meta labels, allowing scraping of **each backend Pod** rather than one ClusterIP load-balanced URL.

**Do not assume from `Service.port=9100` that `endpointslice` targets must use 9100.** EndpointSlice ports are backend endpoint ports; Kubernetes Services map from Service port to backend port.

### 6.4. With `role: service` or `static_configs` Pointing to Service DNS

`role: service` discovers targets by **Service DNS + Service port**; a single target `payments-api-metrics.apps.svc:9100` load-balances across Pods. This is **not** equivalent to per-Pod scraping and is usually undesirable when per-replica metrics are needed.

Simple anti-pattern example:

```yaml
scrape_configs:
  - job_name: payments-via-service
    scheme: http
    metrics_path: /internal/metrics
    static_configs:
      - targets: ['payments-api-metrics.apps.svc.cluster.local:9100']
```

In a two-Pod HA workload, each scrape through ClusterIP can land on a different Pod. Time series share `instance` as Service DNS:9100, **interleaving Counters from two Pods with fake resets and distorted rates**. Unless a Service exposes **properly pre-aggregated metrics**, prefer per-Pod endpoint discovery for distinct replica identities.

### 6.5. The `instance` Label Should Reflect the Real Target

A per-Pod target normally gets `instance=10.42.1.25:9404` unless overridden. You can preserve stable labels like `namespace`, `pod`, and `container` via relabeling; however, never collapse `instance`/`pod` so multiple Pods share one identity.

`__address__` is an internal label dropped after relabeling, while `instance` is persisted on samples if unset; do not force `instance` to a shared service name across all replicas.

## 7. Native Scraping with `kubernetes_sd_configs` and Relabeling

### 7.1. When to Use Native Prometheus Configuration?

Without Prometheus Operator or when needing custom scrape logic, Prometheus uses `kubernetes_sd_configs` to watch the API server and emit targets. Two key roles:

- `role: pod`: generates targets from Pods/declared container ports with `__meta_kubernetes_pod_*` labels.
- `role: endpointslice`: generates targets from Service EndpointSlices with Service/endpoint metadata and Pod metadata when Pod-backed.

The Kubernetes `Endpoints` API is deprecated as of **Kubernetes v1.33**, making EndpointSlices the recommended path; avoid choosing `role: endpoints` for new setups merely from outdated configs unless required for compatibility.

### 7.2. Example `role: pod` with Named Port and Non-Default Path

```yaml
scrape_configs:
  - job_name: k8s-pod-metrics
    scrape_interval: 15s
    scrape_timeout: 10s
    scheme: http
    metrics_path: /internal/metrics
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - apps
    relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_pod_label_app]
        regex: payments-api
      - action: keep
        source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - action: replace
        source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Target lifecycle for a matching Pod:

```text
Kubernetes pod SD: __address__=10.42.1.25:9404
Pod port name:      __meta_kubernetes_pod_container_port_name=metrics
Pod label app:      __meta_kubernetes_pod_label_app=payments-api
Job-level scheme:   http
Job-level path:     /internal/metrics

→ GET http://10.42.1.25:9404/internal/metrics
→ Local labels: job, instance, namespace, pod, and sample labels
```

If the Pod also declares API port `http=8080`, that candidate is dropped by `keep`, preventing accidental scraping.

### 7.3. Role of Internal `__meta_*` Labels

Labels like `__meta_kubernetes_pod_container_port_name`, `__meta_kubernetes_namespace`, and `__meta_kubernetes_pod_annotation_*` are **temporary discovery metadata**. To keep `namespace`/`pod` on stored series for querying:

```yaml
- action: replace
  source_labels: [__meta_kubernetes_namespace]
  target_label: namespace

- action: replace
  source_labels: [__meta_kubernetes_pod_name]
  target_label: pod
```

Labels starting with `__` are stripped after target relabeling except special labels used to build the scrape target. Never expect `__meta_kubernetes_*` in PromQL without promoting them to normal labels first.

### 7.4. Customizing Path via Pod Annotations

Suppose Pods carry annotations:

```yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/path: "/internal/metrics"
    prometheus.io/scheme: "http"
```

Config:

```yaml
scrape_configs:
  - job_name: annotated-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [apps]
    relabel_configs:
      - action: keep
        source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scrape
        regex: 'true'
      - action: keep
        source_labels:
          - __meta_kubernetes_pod_container_port_name
        regex: metrics
      - action: replace
        source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_path
        regex: '(.+)'
        target_label: __metrics_path__
      - action: replace
        source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scheme
        regex: '(http|https)'
        target_label: __scheme__
```

Notes:

- `prometheus.io/scrape`, `prometheus.io/path`, and `prometheus.io/scheme` are **chosen annotation conventions**, not built-in Kubernetes automation.
- `.` and `/` in annotation keys normalize to `_` in discovery meta labels.
- Regex `(.+)` overrides path only when the annotation **has a non-empty value**; otherwise the job `metrics_path` or default stays intact.
- `__metrics_path__` should contain only the **path** like `/internal/metrics`, not a full URL.
- `__scheme__` must be `http` or `https` matching the real listener.

### 7.5. If Forced to Use an Annotation for Port Numbers

Some legacy Pod SD configs support `prometheus.io/port: "9404"` and rewrite `__address__`:

```yaml
- action: replace
  source_labels:
    - __meta_kubernetes_pod_ip
    - __meta_kubernetes_pod_annotation_prometheus_io_port
  separator: ';'
  regex: '([^;]+);([0-9]+)'
  replacement: '$1:$2'
  target_label: __address__
```

**Do not make this your default pattern**:

- The regex assumes **IPv4 Pod IPs**; IPv6 requires brackets or proper DNS handling.
- If a Pod declares multiple ports, relabeling can rewrite **multiple discovered targets to the same `__address__`**, creating duplicate scrapes.
- If the annotation points to an unlistening or restricted port, requests fail.
- Port values must be governed; untrusted workloads must not redirect Prometheus toward sensitive internal endpoints.

Prefer **named Pod ports + `keep`** or `PodMonitor`/`ServiceMonitor`, which carry much less risk than port-number annotations.

### 7.6. `role: endpointslice` with Service Port Name

Example scraping each backend from EndpointSlices:

```yaml
scrape_configs:
  - job_name: k8s-endpointslice-payments
    metrics_path: /internal/metrics
    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names:
            - apps
    relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_service_name]
        regex: payments-api-metrics
      - action: keep
        source_labels: [__meta_kubernetes_endpointslice_port_name]
        regex: metrics
      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - action: replace
        source_labels: [__meta_kubernetes_service_name]
        target_label: service
```

**Version check:** exact metadata label names for `endpointslice` must be verified against your running Prometheus/Kubernetes SD version docs and the Discovery UI. Extra targets derived from Pod ports outside the EndpointSlice port may appear without an appropriate `keep` rule.

### 7.7. `role: service` Does Not Replace Per-Pod Scraping

`role: service` targets **Service DNS/Service port**, not individual Pod IPs. For Counters/Gauges needing replica distinction, use `role: pod` or `endpointslice`, or Operator's per-endpoint targets.

### 7.8. Relabeling Order Affects Output

```yaml
relabel_configs:
  - action: keep
    source_labels: [__meta_kubernetes_pod_container_port_name]
    regex: metrics
  - action: replace
    source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
```

Targets pass to subsequent rules only if `keep` matches. A `keep` with a mismatched port name yields **0 targets**, even if `namespace`/`pod` copy rules are right. Inspect all rules in Targets/Service Discovery UI.

## 8. `metrics_path`, `scheme`, and Non-Default URLs

### 8.1. Default `/metrics` Is Wrong for Many Frameworks

| Workload/Framework | Common Path | What to Verify |
|---|---|---|
| Go/Prometheus exporter | `/metrics` | Exporter listener and actual route |
| Spring Boot Actuator + Micrometer Prometheus registry | `/actuator/prometheus` | Dependency/management endpoint exposure, path/base-path/port |
| Envoy proxy | `/stats/prometheus` | Admin listener, admin port security |
| Custom app | `/internal/metrics` | Auth, content type, tenant, route |
| Nginx exporter | Usually `/metrics` on a dedicated exporter port | Do not confuse Nginx web port with exporter port |
| Blackbox exporter | `/probe` with `params.module`/`target` | Do not confuse probe results with scraping exporter's own metrics |

Paths are **common examples**; real paths may change via reverse proxies, servlet base paths, or framework properties. Never infer a URL solely from the tech stack without verifying.

### 8.2. In Native Prometheus Scrape Config

```yaml
scrape_configs:
  - job_name: payments
    scheme: https
    metrics_path: /internal/metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ['payments-api-metrics.apps.svc:9100']
```

This job requests `https://payments-api-metrics.apps.svc:9100/internal/metrics`. If the real listener only speaks plaintext HTTP, you get a TLS handshake/protocol error—**changing `scheme` does not enable TLS on the application**.

### 8.3. In Operator

```yaml
spec:
  endpoints:
    - port: metrics
      scheme: https
      path: /internal/metrics
      interval: 30s
      scrapeTimeout: 10s
```

`spec.endpoints` belongs to **ServiceMonitor**, while PodMonitor uses `spec.podMetricsEndpoints` with similar fields. Match fields to the right object kind.

### 8.4. HTTP Redirects and URL Rewriting

If `/metrics` returns `301/302` to `/login`:

- Prometheus follows redirects by default per HTTP client configuration.
- After redirecting, a `200` containing an HTML login page is **still invalid** metrics.
- Redirecting to another host requires checking credential forwarding risks per HTTP client/version behavior.
- Configure the **exact direct path** and avoid ingress/login redirects for internal scraping.

With HTTPS enabled, certificate validation must also succeed for **the requested/redirected hostname**.

### 8.5. `params` and Query Strings

Some exporters require query params, such as the Blackbox exporter:

```yaml
scrape_configs:
  - job_name: blackbox
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets: ['https://example.invalid/health']
```

This snippet **alone is not enough** to run Blackbox: it also needs relabeling for `__param_target`, `__address__` pointing to the exporter, and module config; it merely illustrates non-`/metrics` paths/params. Never point Prometheus directly at an app health URL expecting Prometheus exposition metrics.

### 8.6. `scrape_timeout` Must Never Exceed `scrape_interval`

```yaml
scrape_interval: 15s
scrape_timeout: 10s
```

If a workload takes 20 seconds to render a huge endpoint, the fix **is not simply bumping timeout to 30s with a 15s interval**. Optimize instrumentation, trim noisy metrics, review exposition/caching, and balance interval/timeout. Prometheus enforces `timeout <= interval`.

### 8.7. HTTP `200` Does Not Prove a Successful Scrape

The response must use valid exposition formatting and matching Content-Type/protocol. A `200 OK` returning an HTML login page, JSON, or HTML proxy error triggers a parse error. Check:

- Response Content-Type, initial body, status code.
- Byte size and sample count.
- `scrape_samples_scraped`, `scrape_duration_seconds`, and `up`.
- Error reason in Prometheus Targets UI.

Never run `curl -I` (HEAD) alone to verify `/metrics`; endpoints may handle HEAD and GET differently.

## 9. Two Totally Different Authentication Layers: Kubernetes Discovery vs. Workload Scraping

### 9.1. Layer A — Accessing the Kubernetes API to Find Targets

With `kubernetes_sd_configs`, Prometheus calls the Kubernetes API to `list`/`watch` Pods, Services, or EndpointSlices depending on role. Inside the cluster, the client typically uses the **Prometheus Pod's ServiceAccount token and CA certificate** at:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
```

This token **authenticates against kube-apiserver for RBAC**. It **does not automatically grant access to an application's `/internal/metrics`** if the app enforces its own auth.

### 9.2. Layer B — Accessing the HTTP Metrics Endpoint

After discovery, Prometheus sends an HTTP request to the workload:

```text
GET /internal/metrics HTTP/1.1
Host: 10.42.1.25:9404
Authorization: Bearer <workload-metrics-token>   # only when required
```

This token is validated by the **workload metrics server**. It may be a platform-issued token, a JWT verified by the workload, or OAuth2 credentials from an identity provider. If the app returns `401`, granting `list pods` RBAC on the Kubernetes API **will not fix it**.

### 9.3. Two-Layer Symptom Table

| Aspect | Kubernetes API Discovery | Workload Metrics Scrape |
|---|---|---|
| Target endpoint | `https://kubernetes.default.svc` | `http(s)://<pod-ip>:<port>/<path>` |
| Identity | Prometheus ServiceAccount or kubeconfig | Bearer/Basic/OAuth2/client cert per app |
| Permissions | RBAC `get/list/watch` on required resources | App/sidecar/proxy grants metrics reader access |
| `403` error | RBAC forbidden on list/watch | Workload authenticated caller yet denied access |
| Targets symptom | Targets absent or discovery error | Target present yet `DOWN` |
| Debugging | Kubernetes API permissions, SD logs | HTTP code/TLS headers/app logs |

### 9.4. Least-Privilege RBAC Example for Pod Discovery in Namespace `apps`

For `role: pod` in `apps` only, a Role + RoleBinding granting `get/list/watch` Pods to the Prometheus SA in `monitoring`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-discover-pods
  namespace: apps
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-discover-pods
  namespace: apps
subjects:
  - kind: ServiceAccount
    name: prometheus
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-discover-pods
  apiGroup: rbac.authorization.k8s.io
```

This manifest **illustrates permissions only for a Pod role in one namespace**. `role: endpointslice` needs permissions on `endpointslices` in API group `discovery.k8s.io` (plus Services/Pods if discovery/metadata requires them); `role: service` uses `services`. Operators must inspect API/RBAC logs and grant least privilege rather than copying a `*/*` ClusterRole.

### 9.5. EndpointSlice Needs Its Own API Group

Additional RBAC rule for EndpointSlices:

```yaml
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

A `role: endpointslice` job may also require **services/pods** to attach metadata/resolve targets; the snippet above **is not guaranteed** complete for all setups. Never assume `get pods` covers EndpointSlices—their API groups differ.

### 9.6. Checking RBAC with `kubectl auth can-i`

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prometheus \
  -n apps

kubectl auth can-i watch endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:monitoring:prometheus \
  -n apps
```

This requires impersonation permissions to act as the SA. If your account lacks them, ask an authorized admin or use an alternative audit mechanism. `can-i=yes` verifies **RBAC** for that query only; it does not confirm the Prometheus Pod mounted the token or can reach the API server over the network.

### 9.7. Never Send the Kubernetes ServiceAccount Token Arbitrarily to Applications

A dangerous config:

```yaml
# Anti-pattern if endpoint is a workload not authorized to receive the API token:
authorization:
  type: Bearer
  credentials_file: /var/run/secrets/kubernetes.io/serviceaccount/token
```

Prometheus's ServiceAccount token carries Kubernetes API privileges. Sending it as a scrape Authorization header to **an arbitrary endpoint** lets that workload capture/log a token with broader privileges than metrics reading. Only send tokens **explicitly issued for the right audience/trust boundary**, ideally dedicated read-only **metrics credentials**.

### 9.8. AuthN vs. AuthZ

- **Authentication (AuthN):** who are you? Is the token/cert/password valid?
- **Authorization (AuthZ):** is that identity allowed to read metrics from this workload?

HTTP `401` usually means missing/invalid credentials; `403` usually means credentials were recognized but lack sufficient permissions. Some proxies return 404 or custom codes to avoid information disclosure; always check workload/proxy logs.

## 10. Bearer Token, Basic Auth, and OAuth2 for HTTP Scraping

### 10.1. Bearer Token in Prometheus Scrape Config

```yaml
scrape_configs:
  - job_name: payments-secure
    metrics_path: /internal/metrics
    scheme: https
    static_configs:
      - targets: ['payments-api-metrics.apps.svc:9100']
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/payments-metrics/token
```

Prometheus reads the token from the mounted file and sends `Authorization: Bearer <token>`. Never place real tokens directly in YAML or Git; `credentials_file` works only when **the file exists, is readable by the Prometheus process**, and the Secret is mounted properly.

**Important:** `authorization.credentials_file` is a **Prometheus `scrape_config`** field, different from `ServiceMonitor.endpoints.authorization.credentials` which is a Kubernetes `SecretKeySelector`. Mixing schemas causes invalid configs or Operator ignores.

### 10.2. Bearer Tokens Do Not Replace TLS

Bearer tokens sent over plaintext HTTP **are unencrypted in transit**. If a workload metrics endpoint exposes sensitive data or uses privileged tokens, enforce HTTPS + CA validation + least-privilege tokens. NetworkPolicies restrict who can connect, **without replacing TLS** on untrusted network paths.

### 10.3. Basic Auth via Password File

```yaml
scrape_configs:
  - job_name: legacy-metrics
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets: ['legacy.apps.svc:9443']
    basic_auth:
      username: metrics-reader
      password_file: /etc/prometheus/secrets/legacy-metrics/password
```

Basic Auth base64-encodes credentials in the Authorization header—**not encryption**—and requires HTTPS. Use read-only credentials, rotate them, and avoid reusing admin passwords. Prometheus supports `username_file`/`password_file` where appropriate.

### 10.4. OAuth2 Client Credentials

When a metrics gateway requires OAuth2 client credentials:

```yaml
scrape_configs:
  - job_name: oauth2-metrics
    scheme: https
    static_configs:
      - targets: ['gateway.apps.svc:9443']
    oauth2:
      client_id: metrics-reader
      client_secret_file: /etc/prometheus/secrets/metrics-oauth/client-secret
      token_url: https://idp.example.invalid/oauth2/token
      scopes:
        - metrics.read
```

`token_url` is a placeholder; verify issuer, scopes/audience, TLS CA trust, and gateway token validation. OAuth2 also introduces a dependency on the IdP/token endpoint and token lifetimes. In Operator CRDs, equivalent config uses **Secret refs** per CRD schema rather than copying `client_secret_file`.

### 10.5. Never Configure Conflicting Authorization Methods

Per Prometheus scrape configuration rules, `authorization`, `basic_auth`, and `oauth2` cannot be combined in conflict to populate the same Authorization header. Pick **one auth method** matching the endpoint.

In Operator, `authorization` cannot be set alongside `basicAuth`, `bearerTokenSecret`, or `oauth2` on the same endpoint. Doing so is a configuration error, not fallback between schemes.

### 10.6. Never Put Tokens in Query Strings or Paths

Never do:

```text
/metrics?token=super-secret
```

Query strings easily leak into access logs, traces, browser/shell history, dashboards, and error reports. Use Auth headers backed by managed files/Secrets without logging credentials, and never store tokens in metric labels or public annotations.

### 10.7. Token Rotation Lifecycle

When rotating a Secret/token:

1. Verify when the new credential becomes valid on the workload receiver.
2. Confirm Prometheus/Operator picked up the updated Secret per version/volume mount behavior; never assume all fields hot-reload identically.
3. Monitor scrape `up`/`lastError` and authorization logs.
4. Maintain a controlled overlap window if supported, preventing an outage between server and client token updates.
5. Revoke the old token once no valid clients still use it.

Avoid mass-restarting Prometheus to force secret reloads without verifying how mounted Secrets and the process actually reread files.

## 11. HTTPS, TLS CA, Hostname Verification, and mTLS

### 11.1. Three Layers Commonly Confused

| Component | Purpose | Failure When Wrong |
|---|---|---|
| `scheme: https` | Uses HTTPS and requires TLS handshake | `server gave HTTP response to HTTPS client` or handshake failure |
| `tls_config.ca_file` | Trusts the CA that signed the server cert | `x509: certificate signed by unknown authority` |
| `tls_config.server_name` | Verifies hostname/SNI against cert SANs | `x509: certificate is valid for X, not Y` |
| `tls_config.cert_file/key_file` | Client certificate for **mTLS** | TLS handshake or app auth fails if client cert missing/wrong |
| `authorization` | HTTP-level token after TLS | HTTP 401/403 if token invalid or lacks permissions |

### 11.2. Scraping HTTPS with CA and Hostname Verification

```yaml
scrape_configs:
  - job_name: payments-https
    scheme: https
    metrics_path: /internal/metrics
    static_configs:
      - targets: ['payments-api-metrics.apps.svc.cluster.local:9100']
    tls_config:
      ca_file: /etc/prometheus/certs/payments-ca.crt
      server_name: payments-api-metrics.apps.svc.cluster.local
      min_version: TLS12
```

The TLS certificate of the **responding server** must be valid for `server_name` (or the URL's DNS name) and signed by a CA trusted in `ca_file`. Because a Service DNS can route to multiple Pods, every backend Pod must present a certificate valid under Prometheus's verification settings.

### 11.3. Scraping via Pod IP When the Cert Only Has Service DNS

ServiceMonitor normally creates per-Pod endpoint targets like:

```text
https://10.42.1.25:9404/internal/metrics
```

Yet the server TLS cert may only list SAN `payments-api-metrics.apps.svc.cluster.local`. If the client uses Pod IP as the default server name, hostname verification fails. Options:

1. Issue certs with SANs matching how the scraper **actually connects** (e.g., Pod identity/DNS or IP if aligned with org PKI policy).
2. Set `tls_config.server_name` to the signed DNS name, **only if all backend Pods legitimately represent that DNS identity** and your trust model allows it.
3. Use a secure metrics proxy/gateway with a valid identity, understanding per-Pod trade-offs.

**Never use `insecure_skip_verify: true` to mask SAN/trust errors in production.** Disabling certificate verification removes server identity guarantees and exposes traffic to MITM and token leakage.

### 11.4. mTLS — Client Must Present a Certificate

```yaml
scrape_configs:
  - job_name: payments-mtls
    scheme: https
    metrics_path: /internal/metrics
    static_configs:
      - targets: ['payments-api-metrics.apps.svc.cluster.local:9100']
    tls_config:
      ca_file: /etc/prometheus/tls/ca.crt
      cert_file: /etc/prometheus/tls/client.crt
      key_file: /etc/prometheus/tls/client.key
      server_name: payments-api-metrics.apps.svc.cluster.local
```

Here:

- `ca_file` lets Prometheus **verify the metrics server's certificate**.
- `cert_file/key_file` lets Prometheus present a **client certificate** to the metrics server/proxy if mTLS is required.
- The server/gateway must trust the client cert's CA and authorize the client identity.

If the server uses one-way TLS only, a client certificate is unnecessary. If the app requires both mTLS and a Bearer token, configure and govern both explicitly.

### 11.5. Protecting the Client Private Key

The client private key is a secret: mount from a Secret/secret manager read-only, lock down file permissions and process access, and never log or commit it. Anyone reading `client.key` can impersonate the Prometheus client until the cert is revoked or expires.

### 11.6. Using `curl` to Pinpoint TLS Errors

Inside an **authorized diagnostic Pod with appropriate trust material**:

```bash
# Verify CA and DNS name; do not skip certificate verification.
curl -v \
  --cacert /etc/certs/ca.crt \
  https://payments-api-metrics.apps.svc.cluster.local:9100/internal/metrics

# If the endpoint enforces mTLS:
curl -v \
  --cacert /etc/certs/ca.crt \
  --cert /etc/certs/client.crt \
  --key /etc/certs/client.key \
  https://payments-api-metrics.apps.svc.cluster.local:9100/internal/metrics
```

Never treat `-k` as a final fix: it **disables server cert verification**, making a request look "successful" while Prometheus config stays broken or insecure. If insecure mode is ever used briefly in an authorized lab to isolate a symptom, restore full verification immediately afterward; verifying CA/SAN directly is strongly recommended.

### 11.7. TLS and HTTP Are Two Separate Failure Layers

`x509` or handshake failures happen **before** the server processes the HTTP request. `401`/`403` means the server/proxy received the HTTP request and rejected authentication/authorization. Never swap Bearer tokens to fix an untrusted certificate, and never change the CA to fix an expired token.

## 12. Secret-Based Authentication in `ServiceMonitor`/`PodMonitor`

### 12.1. Why Do Operator CRDs Differ from Native `scrape_config`?

Operator generates scrape configs from CRDs and manages Secret mounts/references via its own API. A `ServiceMonitor` containing:

```yaml
authorization:
  type: Bearer
  credentials:
    name: payments-metrics-token
    key: token
```

uses a **`SecretKeySelector`**, not a filesystem path. Operator reads the Secret in the monitor's expected namespace and wires it into Prometheus configuration. **Never copy `credentials_file: /...` from `scrape_config` into ServiceMonitor's `credentials` field**, as the schemas differ.

### 12.2. Example HTTPS ServiceMonitor with Bearer Token

Suppose ServiceMonitor is in `monitoring`, Service is in `apps`, and the workload requires HTTPS + token:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: payments-api-secure
  namespace: monitoring
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app: payments-api
      monitoring: enabled
  endpoints:
    - port: metrics
      path: /internal/metrics
      scheme: https
      interval: 30s
      scrapeTimeout: 10s
      authorization:
        type: Bearer
        credentials:
          name: payments-metrics-token
          key: token
      tlsConfig:
        serverName: payments-api-metrics.apps.svc.cluster.local
        ca:
          secret:
            name: payments-metrics-ca
            key: ca.crt
```

Conditions that must hold:

1. Operator/CRD version supports `authorization` and `tlsConfig.ca.secret`.
2. Secrets `payments-metrics-token` and `payments-metrics-ca` exist in **the ServiceMonitor's namespace** per Operator rules—do not assume namespace `apps`.
3. Operator/Prometheus is permitted to access/mount those Secrets.
4. The real listener on Pod port `9404` speaks HTTPS, and all Pods present certs valid for `serverName`.
5. The token has authorization to read `/internal/metrics`, not merely Kubernetes API discovery.
6. Prometheus CR selected the ServiceMonitor, Service metadata matched the selector, and EndpointSlices have backends.

**Never place raw token values in manifests or logs.** Secrets still need encryption at rest, RBAC restrictions, and rotation policies; Kubernetes Secrets are not end-to-end encrypted in every deployment by default.

### 12.3. Which Secret Belongs in Which Namespace?

```text
Namespace monitoring:
  Prometheus CR + Prometheus Pod
  ServiceMonitor/payments-api-secure
  Secret/payments-metrics-token (referenced by ServiceMonitor)
  Secret/payments-metrics-ca

Namespace apps:
  Service/payments-api-metrics
  Deployment/payments-api
  EndpointSlices
```

Do not confuse `ServiceMonitor.spec.namespaceSelector.matchNames: [apps]` with looking up Secrets in `apps`. That selector **chooses Service targets**, not the location of monitor credentials.

### 12.4. PodMonitor Uses Similar Auth Syntax

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: payments-api-secure
  namespace: monitoring
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app: payments-api
  podMetricsEndpoints:
    - port: metrics
      path: /internal/metrics
      scheme: https
      authorization:
        type: Bearer
        credentials:
          name: payments-metrics-token
          key: token
      tlsConfig:
        serverName: payments-api-metrics.apps.svc.cluster.local
        ca:
          secret:
            name: payments-metrics-ca
            key: ca.crt
```

When PodMonitor targets Pod IPs, `serverName` must genuinely match the certificate presented by each Pod; if Pods use distinct per-Pod cert identities, align TLS settings accordingly. If both Service and Pod monitors exist simultaneously, verify against duplicate scraping.

### 12.5. Basic Auth in Operator

Example:

```yaml
spec:
  endpoints:
    - port: metrics
      scheme: https
      path: /internal/metrics
      basicAuth:
        username:
          name: payments-metrics-basic
          key: username
        password:
          name: payments-metrics-basic
          key: password
```

This is `ServiceMonitor.spec.endpoints[].basicAuth`. The Secret normally lives in the ServiceMonitor's namespace. If the Secret or key is missing, Operator logs reconciliation errors or generates broken config; inspect Operator events/logs without leaking Secret values.

### 12.6. mTLS in Operator and Version-Specific TLS Fields

Prometheus Operator APIs provide `tlsConfig`/`SafeTLSConfig` with secret/configmap selectors depending on endpoint type and version. Fields can include `ca`, `cert`, and `keySecret`; check your installed schema:

```bash
kubectl explain servicemonitor.spec.endpoints.tlsConfig
kubectl explain podmonitor.spec.podMetricsEndpoints.tlsConfig
```

An **illustrative intent sketch**, to use only after `kubectl explain` confirms version support:

```yaml
tlsConfig:
  ca:
    secret:
      name: metrics-client-trust
      key: ca.crt
  cert:
    secret:
      name: prometheus-scrape-client
      key: tls.crt
  keySecret:
    name: prometheus-scrape-client
    key: tls.key
  serverName: payments-api-metrics.apps.svc.cluster.local
```

If the installed CRD does not support those Secret refs, use the variant allowed by your API version/reference or a governed alternative. Never blindly copy file-based `tls_config.cert_file` from native Prometheus into Operator CRs.

### 12.7. Never Expose a Broad ServiceAccount Token to Arbitrary Scrape Targets

Prometheus Operator documentation warns that allowing arbitrary file paths in ServiceMonitors/PodMonitors can leak credentials from the Prometheus Pod to malicious targets. Use safe Secret selectors and restrict file references via policy; never let untrusted monitor authors set `bearerTokenFile` pointing to an administrative ServiceAccount token.

To protect the control plane:

- Restrict who can create/edit `ServiceMonitor`/`PodMonitor`.
- Restrict which namespaces/targets a ServiceMonitor can select.
- Enforce policies blocking arbitrary file access if Operator supports and requires it.
- Scope Secret access via least privilege; audit Operator RBAC.
- Monitor target URLs to prevent SSRF-style scraping of sensitive internal endpoints.

### 12.8. Updating a Secret Does Not Automatically Prove Scraping Remains Healthy

After rotation, inspect:

```promql
up{job=~".*payments.*"}

scrape_duration_seconds{job=~".*payments.*"}
```

These selectors are illustrative; Operator may generate different `job` labels. Check actual target labels, error messages, and timestamps. With HTTPS mTLS + Bearer, you may need to rotate **both sets of credentials** and CA certificates cleanly.

## 13. NetworkPolicy, DNS, Service Mesh, and Access Scope

### 13.1. NetworkPolicy Can Block Scraping Even When Discovery Sees Pods

Prometheus may have Kubernetes API `list/watch` permissions and discover the Pod, yet TCP from `monitoring` to `apps`:9404 gets dropped by a NetworkPolicy. The target appears **DOWN**, typically with a timeout. Never alter ServiceMonitor selectors when the target already appears with the right URL.

### 13.2. Example NetworkPolicy for Metrics Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-prometheus-metrics
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app.kubernetes.io/name: prometheus
      ports:
        - protocol: TCP
          port: 9404
```

Notes:

- `namespaceSelector` and `podSelector` **within the same `from` item** match **Pods carrying those labels inside that matching namespace**.
- `app.kubernetes.io/name: prometheus` must actually exist on the Prometheus Pods. Default labels vary by chart/operator; verify with `kubectl -n monitoring get pods --show-labels`.
- Policies enforce only if your CNI supports NetworkPolicy; otherwise they may be ignored.
- If namespace `monitoring` enforces **egress deny**, add matching egress rules for Prometheus to `apps` TCP/9404, plus DNS/API server as needed.
- If TLS terminates at a service mesh proxy or sidecar on another port, allow the actual port carrying traffic to the workload.

### 13.3. Separating Kubernetes API Discovery Traffic from Scrape Traffic

```text
Prometheus Pod
    ├─ HTTPS → Kubernetes API :443       (discovery + RBAC)
    ├─ DNS   → cluster DNS :53           (if using Service DNS)
    └─ HTTP(S) → Pod IP :9404            (metrics scrape)
```

An egress rule for API server `:443` does not allow metrics TCP/9404; an ingress rule opening 9404 does not grant RBAC to list Pods. Verify both **network connectivity** and **API authorization**.

### 13.4. Service Mesh Sidecars May Enforce mTLS/Auth

Istio/Linkerd or other proxies may enforce:

- Strict mTLS between workloads.
- AuthorizationPolicy by service account/namespace.
- Blocking plaintext HTTP from out-of-mesh Prometheus.
- Port rerouting or blocking admin/metrics ports.
- Routing traffic through the sidecar, changing TLS certs/SNI compared to hitting the app directly.

If Prometheus is **outside the mesh**, never assume it can scrape an endpoint enforcing strict mTLS. Deployments may require Prometheus to join the mesh or expose a dedicated metrics port/policy for the collector. **Never disable mesh security across a whole namespace just to get metrics**; align trust boundaries per platform documentation.

### 13.5. Internal Metrics Are Not Non-Sensitive

Metrics endpoints can reveal topology, hostnames, versions, tenant IDs, or request route patterns. Govern:

- Who can connect to the metrics port.
- Who can read scrape Secrets/tokens.
- Any sensitive or high-cardinality labels.
- Rate/resource limits so a misconfigured scraper cannot DoS the app.
- Data retention and query permissions in remote storage/Grafana.

### 13.6. Why `kubectl port-forward` Is Not Enough

Port-forwarding accesses a Pod via the Kubernetes API, bypassing Service routing and NetworkPolicies that apply to Prometheus. It is useful to prove **the listener/path/payload** works, not the end-to-end scrape path:

```text
Laptop port-forward
    ≠ Prometheus Pod egress
    ≠ Pod metrics ingress
    ≠ DNS resolution/Service routing
    ≠ Scraper mTLS/auth identity
```

When debugging NetworkPolicies, test HTTP from an **authorized** Pod sharing Prometheus's network policy/identity using platform-approved tools.

## 14. Quick Diagnosis by Target Symptom

### 14.1. Error Table from Discovery to HTTP and TLS

| Symptom | Failing Layer | Common Cause | Useful Check |
|---|---|---|---|
| Target missing from Targets UI | Discovery/selection | Prometheus did not select `ServiceMonitor`/`PodMonitor`, wrong namespace selector | Prometheus CR selectors, Operator logs, generated config |
| Monitor selected, 0 targets | Service/Pod/endpoint selection | Wrong Service metadata labels, missing EndpointSlices, mismatched named port | `kubectl get service/endpointslice/pod`, Service Discovery UI |
| Target in Dropped targets | Target relabeling | `keep`/`drop` regex mismatch, missing label | Discovery raw/meta labels vs. relabeled labels |
| `connection refused` | TCP listener/port | App not listening, bound to localhost, wrong port, sidecar down | Probe Pod IP:port from equivalent context |
| `context deadline exceeded` / timeout | Network/latency | NetworkPolicy, egress, DNS, slow app, scrape timeout too short | Network traces/namespace policy, `scrape_duration` |
| `no route to host` | Network/routing | Stale Pod IP, route/firewall/CNI | EndpointSlice/Pod IP, connectivity |
| `lookup ... no such host` | DNS | Wrong Service DNS/namespace, DNS egress blocked | `nslookup`/DNS check from authorized Pod |
| HTTP `404 Not Found` | HTTP path | `/metrics` instead of `/internal/metrics`, wrong ingress rewrite | GET right path on right host:port |
| HTTP `401 Unauthorized` | HTTP authn | Missing/expired/wrong token, wrong audience | Auth config, workload auth logs; inspect Secret refs |
| HTTP `403 Forbidden` | HTTP authz | Valid token lacking permissions, service mesh auth policy | Workload/proxy logs and access policy |
| HTTP `301/302` to login | Reverse proxy | Scrape routed through app login UI | Inspect Location header, hit direct metrics endpoint |
| HTTP `503` | Backend/proxy | Service endpoints not ready, upstream overload, sidecar error | Ready endpoints, app/proxy logs |
| TLS `x509 unknown authority` | TLS trust | Missing/wrong CA, cert chain | CA bundle, server chain |
| TLS `x509 valid for X not Y` | TLS hostname | Scraping Pod IP when cert SAN lists only DNS | SNI/`serverName`, SANs, target URL |
| TLS `first record does not look like a TLS handshake` | TLS/protocol | `https` sent to plaintext HTTP listener | App listener scheme, Operator `scheme` |
| TLS client cert rejected | mTLS | Missing/wrong `cert/key`, untrusted by server | Client CA policy, cert expiry, handshake |
| HTTP `200` yet `up=0` | Exposition/parse | HTML, JSON, invalid metrics, gzip/content-type mismatch | GET body, headers, parse error text |
| `up=1` yet app metrics missing | Instrumentation/labeling | Exporter not emitting metric, `metric_relabel_configs` drop | Raw endpoint, TSDB query, relabel rules |
| Scraping Pod via Service produces jumpy counters | Target identity | ClusterIP load-balancing across Pods sharing one `instance` | Per-Pod targets, Pod labels, Counter resets |
| Two targets for same Pod/port | Duplicate discovery | Concurrent ServiceMonitor + PodMonitor, duplicated scrape jobs | Targets UI, duplicate labels, ingestion rate |
| Same job misses another namespace | Namespace selection/RBAC | Namespace selector misses or lacks list/watch | CR selectors + `kubectl auth can-i` |

### 14.2. Start with "Does the Target Exist?"

```mermaid
flowchart TD
  A["Expected metric missing"] --> B{"Target in Prometheus UI/API?"}
  B -->|No| C["Did Prometheus select Monitor? Labels/namespace/RBAC/port?"]
  B -->|Yes| D{"Target UP or DOWN?"}
  D -->|DOWN| E{"What kind of lastError?"}
  E -->|TCP/DNS| F["Port, EndpointSlice, NetworkPolicy, listener"]
  E -->|HTTP 404| G["metrics_path / reverse proxy"]
  E -->|HTTP 401/403| H["Token, scope, authorization"]
  E -->|TLS x509| I["CA, SAN, server_name, cert/key"]
  E -->|Parse| J["Exposition format, Content-Type"]
  D -->|UP| K["Instrumentation, metric relabel, query labels/time range"]
```

If there is **no target at all**, do not start by replacing TLS certs. If the target is `UP` yet metrics are missing, do not grant extra Kubernetes API RBAC endlessly.

### 14.3. Distinguishing Missing Target vs. Target DOWN

- **No target:** config not loaded, discovery finds no resource, or target dropped during relabeling. No `up` series exists for that target.
- **Target DOWN:** target exists and the latest scrape failed. Prometheus typically records `up=0` alongside error text/timestamps.
- **Target UP:** latest scrape succeeded (`up=1`), which **still does not guarantee** the exporter emitted every metric a dashboard expects.

Do not rely solely on `up==0` to catch vanished workloads: if a target drops out of discovery, no series exists to equal 0; pair with an expected target inventory or `absent`/`absent_over_time` in the right context.

### 14.4. Quick Decision by HTTP Status

```text
404 → Wrong URL path or reverse proxy not routing metrics.
401 → Missing/expired/invalid token, Basic credentials, OAuth2 token.
403 → Identity recognized, yet permissions/scope/policy insufficient.
503 → Upstream not ready/overloaded/Service selector/proxy issue.
200 + parse error → Body is not valid Prometheus exposition format.
```

Some security gateways intentionally return 404 instead of 403 to avoid leaking endpoint existence. Use status codes to guide investigation, and confirm in app/proxy logs.

### 14.5. TLS Errors Are Not Fixed by Changing Path

The TLS handshake completes **before** the HTTP GET path is sent, so an untrusted cert fails even when `/metrics` is right. Conversely, HTTP 404 means **connection and handshake succeeded** and the server replied—so check routes/paths first.

### 14.6. When a Target Is Dropped, Inspect Relabel Inputs

Example:

```yaml
- action: keep
  source_labels: [__meta_kubernetes_pod_container_port_name]
  regex: metrics
```

If a Pod names its port `telemetry`, the target gets dropped. Align the manifest/monitor to use the same name or update the regex intentionally. **Never** set `regex: '.*'` just to make targets appear—that can scrape unintended admin/debug ports.

## 15. Inspection Tools: `kubectl`, Prometheus API, `promtool`

### 15.1. Inspecting Kubernetes Resources at the Right Layer

```bash
kubectl -n apps get pods -l app=payments-api -o wide
kubectl -n apps get pods -l app=payments-api --show-labels
kubectl -n apps get svc payments-api-metrics -o yaml
kubectl -n apps get endpointslice \
  -l kubernetes.io/service-name=payments-api-metrics -o yaml

kubectl -n monitoring get servicemonitor payments-api -o yaml
kubectl -n monitoring get podmonitor payments-api -o yaml
kubectl -n monitoring get prometheus -o yaml
```

Run only the monitor commands for CRDs **actually used**; an architecture might use only ServiceMonitor **or** PodMonitor. Do not treat `NotFound` on PodMonitor as a bug if only ServiceMonitor is used.

### 15.2. Verifying Ports on Pods and Services

```bash
kubectl -n apps get pod -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{range .spec.containers[*].ports[*]}{.name}{":"}{.containerPort}{" "}{end}{"\n"}{end}'

kubectl -n apps get svc payments-api-metrics \
  -o jsonpath='{range .spec.ports[*]}{.name}{":"}{.port}{"->"}{.targetPort}{"\n"}{end}'
```

For our example, expect `metrics:9404` on Pods and `metrics:9100->metrics` on the Service. If the named port is absent, Service and PodMonitor mappings will fail.

### 15.3. Checking ServiceMonitor Names and Namespaces

```bash
kubectl -n monitoring get servicemonitor payments-api \
  -o jsonpath='{.metadata.labels}{"\n"}{.spec.selector}{"\n"}{.spec.namespaceSelector}{"\n"}'

kubectl -n monitoring get prometheus platform \
  -o jsonpath='{.spec.serviceMonitorSelector}{"\n"}{.spec.serviceMonitorNamespaceSelector}{"\n"}'
```

Prometheus CR `serviceMonitorNamespaceSelector` picks monitor namespaces, whereas `ServiceMonitor.spec.namespaceSelector` picks Service namespaces. Inspect both separately.

### 15.4. Checking Applied Prometheus Config

```bash
# On an authorized machine/Pod with Prometheus access:
promtool check config /etc/prometheus/prometheus.yml

# HTTP API on Prometheus server with controlled access.
curl -fsS 'http://localhost:9090/api/v1/status/config'
curl -fsS 'http://localhost:9090/api/v1/targets'
```

`promtool check config` validates syntax/schema; it **cannot know** whether a Pod listens on 9404, a token can read metrics, or a CA is valid. Operator generates config into its managed Secret/volume; never assume a local YAML file you just edited is what Prometheus loaded.

### 15.5. Using `/api/v1/targets` to Triage Targets

In Prometheus Targets API/UI, check:

- `scrapeUrl`: does the URL match `scheme://host:port/path`?
- `labels`: are final `job`, `instance`, `namespace`, `pod` accurate?
- `health` and `lastError`: is the failure network, TLS, HTTP, or parse?
- `lastScrape`, `lastScrapeDuration`: when was the last scrape, did it approach timeout?
- `discoveredLabels`/Service Discovery UI: which `__meta_*` labels entered relabeling?
- Dropped targets retention: not all dropped targets may be kept if capped by configuration.

### 15.6. PromQL Diagnostic Queries

```promql
# Current scrape health for the workload:
up{namespace="apps", job=~".*payments.*"}

# Number of successful scrapes recently:
count_over_time(up{namespace="apps", job=~".*payments.*"}[10m])

# Scrape duration, useful when near timeout:
scrape_duration_seconds{namespace="apps", job=~".*payments.*"}

# Samples returned before relabeling:
scrape_samples_scraped{namespace="apps", job=~".*payments.*"}

# Samples after metric relabeling, if exposed by version:
scrape_samples_post_metric_relabeling{namespace="apps", job=~".*payments.*"}

# Check whether the exporter actually emits the app metric:
http_requests_total{namespace="apps"}
```

Metrics beyond `up` may not exist on a given workload; `http_requests_total` is an application example, not auto-generated by Kubernetes. Operator-generated `job`/`namespace` labels vary by config; adjust selectors after checking live target labels.

### 15.7. What If `up` Is Absent?

`up==0` catches **discovered targets failing to scrape**, not targets that **do not exist**. To check expected presence:

```promql
absent(up{namespace="apps", job="payments-api"})
```

This returns a series only if **the entire selector** is absent at evaluation time; it **does not** detect one missing Pod in a group while other Pods still emit `up`. Pair with expected inventory (e.g., kube-state-metrics/Deployment ready replicas) to detect **per-Pod** losses.

### 15.8. `promtool check service-discovery` Has Its Own Scope

`promtool check service-discovery` verifies **discovery and target relabeling** for a job in Prometheus config, if supported by your binary version. It **does not** verify workload TLS/Bearer auth or metrics payloads since it does not perform real HTTP scrapes.

With Operator, job config is auto-generated; running `promtool` requires **the actual generated scrape config**, not just ServiceMonitor YAML. Never modify Operator-managed files directly just to run a debug command.

### 15.9. Never Leak Secrets While Debugging

`kubectl get secret -o yaml` exposes base64 values; base64 **is not encryption**. When verifying Secret/key existence, inspect metadata/key names under proper permissions—never paste tokens or private keys into logs, issue trackers, or chats.

When testing with `curl`, never put live tokens directly on command lines captured by shell history or process listings; use Secret mounts, file permissions, and organization-approved redaction.

## 16. Operational Design: Scrape Interval, Replicas, Labels, and Cardinality

### 16.1. One Target per Pod, Not One Target per Service

Suppose a workload has three Pods, each returning:

```text
http_requests_total{status="200"} 1000
http_requests_total{status="500"} 10
```

When scraping each Pod IP individually, Prometheus stores distinct series:

```text
http_requests_total{pod="payments-1",instance="10.42.1.25:9404",status="200"}
http_requests_total{pod="payments-2",instance="10.42.2.19:9404",status="200"}
http_requests_total{pod="payments-3",instance="10.42.3.22:9404",status="200"}
```

When aggregating:

```promql
sum by (namespace, job, status) (
  rate(http_requests_total{namespace="apps"}[5m])
)
```

If you scrape `Service DNS:9100` and the Service load-balances scrapes across random Pods, you lose per-Pod Counter continuity as consecutive scrapes hit different processes. That produces fake "Counter resets," skewed throughput, and zero per-Pod diagnostics.

### 16.2. `instance` Should Not Be Normalized to a Shared Service Name

Anti-pattern:

```yaml
relabel_configs:
  - target_label: instance
    replacement: payments-api
```

If applied across **every backend Pod** with no other distinguishing label, multiple targets emit time series with **identical label sets**, causing collisions and duplicate samples. Even if `pod` differs, `instance` loses its standard target identity and dashboards break.

Preserve `namespace`/`pod`/`instance` or a stable unique key. To aggregate by Service, use **PromQL aggregation** or recording rules instead of stripping labels and assuming they sum.

### 16.3. Scrape Frequency Should Match Operational Needs

```yaml
endpoints:
  - port: metrics
    path: /internal/metrics
    interval: 30s
    scrapeTimeout: 10s
```

A ServiceMonitor with a 30s interval, two Pods, and 8,000 samples per Pod:

```text
2 Pods × 8,000 samples / 30s
≈ 533 samples/s (excluding churn/overhead)
```

If you accidentally also run a PodMonitor scraping the same endpoint at 15s, ingestion jumps sharply and queries across both jobs double-count. Before tightening `interval`, verify alert latency and SLO requirements.

### 16.4. Application Latency and Scrape Timeout

`scrape_duration_seconds` creeping toward `scrape_timeout` often points to an exporter burning CPU generating metrics or excessive labels/histogram buckets. Raising timeout indefinitely keeps overloaded connections open longer on Prometheus.

Fixes:

- Clean up instrumentation to drop pointless labels like `request_id` or `session_id`.
- Never run heavy DB row/user scans inside `/metrics` on every scrape.
- Serve metrics fast, balancing interval, timeout, and target counts.
- Monitor `scrape_samples_scraped`, `scrape_duration_seconds`, and target health.

### 16.5. Never Put Metrics Endpoints Behind Interactive User Login

A `/metrics` route behind an Ingress with SSO/MFA redirects breaks headless Prometheus HTTP clients. Use an internal **metrics-specific endpoint** protected by Bearer/mTLS/network policy rather than injecting user session cookies into scrape jobs.

### 16.6. Multi-Namespace and Tenancy

If a cluster-wide Prometheus selects Services across namespaces, govern:

- Prometheus CR `serviceMonitorSelector`/`serviceMonitorNamespaceSelector`.
- ServiceMonitor `namespaceSelector`/Service labels.
- Appropriate RBAC watch/list on namespaces and resources.
- Permissions to create ServiceMonitors/PodMonitors in tenant namespaces.
- Per-tenant credential/token endpoints without reusing admin tokens.
- Injecting `namespace` labels so queries/alerts keep accurate identity.

**An overly broad ServiceMonitor selector** can scrape endpoints in unintended namespaces, creating network load and leaking metrics. Use specific selectors, audit generated targets, and enforce governance.

### 16.7. Namespace and Pod Metadata Labels

With native discovery:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
```

These two labels enable:

```promql
sum by (namespace, pod) (
  rate(container_http_requests_total[5m])
)
```

The metric name is illustrative; do not run it if your exporter does not emit it. Attaching discovery metadata differs from instrumentation adding high-cardinality per-request labels.

### 16.8. When the Goal Is Monitoring Service Availability

Per-Pod scraping tracks **each instance**, without proving a client can resolve **Service DNS/Ingress** and get HTTP 200 end-to-end. To monitor Service availability, run **blackbox probing** alongside per-Pod metrics rather than replacing per-Pod scrapes with random ClusterIP scraping.

### 16.9. Prometheus Self-Observability

Beyond `up`/scrape errors, watch:

- `prometheus_sd_discovered_targets` or available SD counts per version.
- `prometheus_target_scrape_pool_sync_total` and config/SD errors if exposed.
- `prometheus_tsdb_head_series`, memory, and ingest throughput.
- Active targets and dropped targets counts.
- CPU/network spent scraping large payloads.
- Remote-write queues if forwarding to a central backend.

**Prometheus self-metric names can change across versions**; inspect your binary's `/metrics` rather than assuming an immutable schema.

## 17. Runbook for Rolling Out Metrics Endpoint Changes

### 17.1. Before Changing a Port or Path

Suppose a team moves metrics from `:9404/internal/metrics` to `:9500/metrics`:

1. Verify the new app version **actually listens on 9500 and serves valid metrics**.
2. Update the Pod container port declaration (keeping the name `metrics` if desired).
3. Keep Service `targetPort: metrics` resolving by name; `Service.port`/`name` do not need to change unless clients depend on them.
4. Change `ServiceMonitor.endpoints.path` to `/metrics`; `port: metrics` stays valid.
5. With PodMonitor, `podMetricsEndpoints.port: metrics` stays valid; update `path`.
6. With native SD using `metrics_path`/named-port `keep`, update path while the named-port rule still matches.
7. Verify HTTPS certs/SANs/tokens and NetworkPolicies allow **TCP/9500**.
8. Sequence the rollout compatibly with rolling updates so Prometheus does not hit the old path on new Pods for too long.
9. Watch Targets UI: track UP/DOWN Pods during rollout and compare pre/post series counts.
10. Keep a rollback plan covering path/port and app deployment if DOWN rates exceed thresholds.

### 17.2. Why Keeping the Port Name Makes Port Changes Easier

In Kubernetes:

```text
Deployment Pod:
  metrics: 9404 → metrics: 9500

Service:
  name: metrics, port: 9100, targetPort: metrics  (unchanged)

ServiceMonitor:
  endpoints.port: metrics  (unchanged)

PodMonitor:
  podMetricsEndpoints.port: metrics  (unchanged)
```

Yet **the app listener and NetworkPolicy** still must be updated. Named ports reduce config coupling without magically turning 9500 into 9404.

### 17.3. Migrating from HTTP to HTTPS

1. Issue server certificates matching **how Prometheus targets Pods/Services**.
2. Configure the HTTPS listener/proxy on the target port.
3. Ensure Prometheus trusts the CA and validates `server_name`.
4. Mount client cert/key if mTLS is enabled; place Secrets in the right namespace/paths.
5. Update `scheme: https` in ServiceMonitor/PodMonitor or scrape job.
6. Canary: verify a few Pods and targets before flipping everything.
7. Never set `insecureSkipVerify` to bypass SAN/cert trust requirements.

An unsynchronized rollout can leave both HTTP and HTTPS Pods behind one Service port, causing Prometheus scrapes to flap. Plan a compatibility window or versioned metrics port/service.

### 17.4. Rotating a Bearer Token

1. Create the new token with proper scope, expiry, and audience.
2. Enable the workload to accept the new token first (or both concurrently during overlap).
3. Update the Secret reference or Secret value and confirm Operator/Prometheus picked it up.
4. Watch for HTTP `401`/`403` in Targets and app logs; never assume updating a Secret immediately updates Prometheus's memory.
5. Revoke the old token once all endpoints accept the new one, keeping a rollback plan if auth policy changes.

Never pass tokens in `kubectl annotate` or shell arguments that leak into logs.

### 17.5. Migrating from `Endpoints` to `EndpointSlice` Discovery

Since the Kubernetes `Endpoints` API is deprecated in v1.33+, plan migration to EndpointSlices:

- Confirm your Prometheus version supports `role: endpointslice`.
- Grant RBAC `list/watch endpointslices.discovery.k8s.io` and supporting resources.
- Update meta-label selectors for ports/services to **EndpointSlice equivalents**; `__meta_kubernetes_endpoints_*` names differ from `__meta_kubernetes_endpointslice_*`.
- Compare target counts pre/post and avoid prolonged overlap where both `endpoints` and `endpointslice` jobs double-scrape.
- Verify Ready endpoints, retained labels, and backend port routing.

### 17.6. Config Reload Does Not Replace Target Verification

`promtool check config` returning 0 plus a successful reload only proves the config parsed and loaded. **After reload, always inspect the Targets UI** and verify HTTP responses per updated workload; a syntactically valid selector matching nothing still yields zero targets.

### 17.7. If an Incident Occurs Mid-Rollout

```text
No targets       → revisit selector/CR/port mapping first.
404              → check app version/metrics path, roll back path if needed.
401/403          → check token overlap/receiver auth policy.
x509             → keep TLS verification enabled; fix CA/SAN/cert rollout.
Timeout          → network policy/Service mesh/listener/CPU and scrape timeout.
Parse errors     → metrics exporter/library/protocol version.
```

Record deployment timestamps, affected target groups, gap duration, and impacted metrics to tune no-data alerts. Do not panic over `up=0` on a single terminating Pod during a controlled rolling update, while never ignoring extended gaps.

### 17.8. Rollback Must Cover Both Configuration and Runtime

If pre-rollout used `path=/internal/metrics` and the new app switched to `/metrics`, rolling back only one side triggers 404s again. Maintain a **compatible versioned bundle** covering app listener, Service mapping, monitor path/scheme, NetworkPolicy, and auth credentials.

## 18. Lab: From Pod Metrics Port to Prometheus Target UP

> **Execute only in an authorized lab namespace/cluster.** This lesson illustrates manifests/commands without **assuming** your workspace already has a Kubernetes cluster, Prometheus Operator, Secrets, or matching exporter. Never create real Secrets/tokens in examples, never expose metrics/NodePorts publicly, and never disable TLS verification to force a pass.

### 18.1. Lab Topology

```text
Namespace: apps

Deployment: payments-api
  Pod A:       :8080   API
               :9404   /internal/metrics   (named port "metrics")
  Pod B:       :8080   API
               :9404   /internal/metrics
        │
        ▼
Service payments-api-metrics:
  name: metrics, port: 9100, targetPort: metrics
        │
        ▼
EndpointSlice:
  2 backend addresses × 9404

Namespace: monitoring

ServiceMonitor payments-api:
  selector: {app: payments-api, monitoring: enabled}
  namespaceSelector: apps
  endpoints: {port: metrics, path: /internal/metrics}
        │
        ▼
Prometheus CR selects ServiceMonitor
        │
        ▼
Prometheus /targets: 2 endpoints UP (when app/network/auth are valid)
```

### 18.2. Cluster Preparation

Requirements:

1. A Kubernetes lab with `kubectl` pointing to the right context.
2. Prometheus Operator installed with `ServiceMonitor`/`PodMonitor` CRDs and a running Prometheus CR.
3. A test exporter/app serving Prometheus exposition at `/internal/metrics` on TCP/9404. If a standard exporter image only serves `/metrics` on 9100, **adjust the example to match the real listener** rather than blaming the product.
4. Permissions to create resources in lab namespaces and view Prometheus UI/Targets.
5. If testing Bearer/HTTPS, a test endpoint supporting them with lab-issued credentials/certs.

**Do not use `example.invalid/...` from the sample deployment for real deployment**, as it is not a pullable registry image. Replace with an approved image and verify port/path.

### 18.3. Verify the Listener Before Creating the Monitor

After deploying the lab exporter, inspect:

```bash
kubectl -n apps get pods -l app=payments-api -o wide
kubectl -n apps get pods -l app=payments-api --show-labels
kubectl -n apps describe pod <pod-name>
```

Replace `<pod-name>` with the actual Pod name (never paste the placeholder literally). Check logs if the app is not listening on 9404; `containerPort` alone does not prove the listener is active.

### 18.4. Verify Service and EndpointSlice

```bash
kubectl -n apps get service payments-api-metrics -o yaml
kubectl -n apps get endpointslice \
  -l kubernetes.io/service-name=payments-api-metrics -o wide
```

Check:

- Service `port.name=metrics` and `port=9100`.
- `targetPort=metrics`.
- EndpointSlice backend `port=9404`.
- Endpoint addresses match expected Pods and readiness.

If EndpointSlice has zero endpoints, check `Service.spec.selector` against **Pod labels** and Pod readiness rather than repeatedly curling Service DNS.

### 18.5. Verify ServiceMonitor and Selectors

```bash
kubectl -n monitoring get servicemonitor -o wide
kubectl -n monitoring get servicemonitor payments-api -o yaml
kubectl -n monitoring get prometheus platform -o yaml
```

Verify the match chain:

```text
Prometheus.serviceMonitorSelector → ServiceMonitor metadata.labels.
ServiceMonitor.namespaceSelector → Service namespace (apps).
ServiceMonitor.selector          → Service metadata.labels.
Service.selector                 → Pod metadata.labels.
ServiceMonitor.endpoints.port    → Service.spec.ports[].name = metrics.
```

If everything matches yet zero targets appear, check Operator controller/reconciliation, ServiceAccount RBAC, and generated scrape config.

### 18.6. Inspect Prometheus Targets UI and API

Access the UI via your platform's approved secure path (configured Service/Ingress or lab port-forward):

```bash
# Example ONLY if the lab Prometheus Service matches this name and port.
kubectl -n monitoring port-forward svc/prometheus-operated 9090:9090
```

Then open `http://127.0.0.1:9090/targets` or run:

```bash
curl -fsS http://127.0.0.1:9090/api/v1/targets
```

Expected: **two targets** (for 2 Deployment replicas with one metrics endpoint each), URL `:9404/internal/metrics`, state `UP`. If a PodMonitor also scrapes the same targets, more targets appear—verify whether intentional.

### 18.7. Controlled Path Error Test

On a **lab** ServiceMonitor you own, change path from `/internal/metrics` to `/does-not-exist` and observe the target go `DOWN` with HTTP 404. Restore the valid path afterward. Never test on production workloads.

Record table:

| State | URL Path | Expected |
|---|---|---|
| Baseline | `/internal/metrics` | UP, when exporter valid |
| Fault test | `/does-not-exist` | 404 / DOWN |
| Restored | `/internal/metrics` | UP after next scrape |

**Do not change ports to fix 404** when TCP/HTTPS already connected and the status proves the path is wrong. Change only the failing parameter.

### 18.8. Named Port Fault Test

In the lab ServiceMonitor, change `endpoints.port: metrics` to `endpoints.port: not-exist`; observe in Service Discovery/Targets that targets disappear or are dropped. Restore `metrics`.

Key lesson: this **is not an HTTP 404** because the scrape job never constructed a URL to request.

### 18.9. Testing PodMonitor Instead of ServiceMonitor

If the lab already has a ServiceMonitor, **pause/deselect** it in the test environment or use distinct job/labels for comparison to avoid unintended double scraping. Deploy a PodMonitor matching `app: payments-api` with `podMetricsEndpoints.port: metrics`. Confirm:

- Per-Pod targets are created directly.
- Does not rely on Service metadata labels.
- Still depends on declared Pod port name and network reachability.

Never store two copies of identical metrics with overlapping labels without understanding the impact on remote TSDB.

### 18.10. Testing Bearer Authentication

If the test app supports tokens, enable auth on the metrics listener, then:

1. Omit token in monitor → expect `401` or `403`, depending on gateway.
2. Create a **lab Secret** holding a reader token via secure admin practice; never record tokens in Markdown.
3. Add `authorization.credentials.name/key` per monitor schema.
4. Verify Operator reconciliation and Prometheus scrape UP.
5. Rotate the lab token and confirm scraping stays healthy after config updates.

If the test app **does not support auth**, do not fabricate an auth claim; stick to theory or a proper protocol-compliant lab proxy.

### 18.11. Testing HTTPS/mTLS

Only against an endpoint with HTTPS enabled:

1. Verify certificate SANs and CA trust.
2. Set `scheme: https`, `tlsConfig.ca`, and matching `serverName`.
3. If mTLS, supply client cert/key via CRD-supported Secret refs.
4. On `x509` errors, fix CA/SNI/SAN without enabling `insecureSkipVerify`.
5. When TLS passes yet returns 401, troubleshoot HTTP auth instead of changing certificates needlessly.

### 18.12. Testing NetworkPolicy in the Lab

From an authorized diagnostic Pod:

```bash
# Only when curl exists in the Pod and exec is permitted.
kubectl -n monitoring exec <diagnostic-pod> -- \
  curl -v --max-time 10 http://payments-api-metrics.apps.svc:9100/internal/metrics
```

If no diagnostic Pod exists, use your platform team's approved method rather than spinning up an arbitrary privileged Pod. Reaching Service DNS tests one Pod; verifying per-Pod reachability requires testing individual Pod IPs/endpoints per network policy.

### 18.13. Verifying Metrics with PromQL

```promql
up{namespace="apps"}

count by (job, namespace, instance) (
  up{namespace="apps"}
)

scrape_samples_scraped{namespace="apps"}

scrape_duration_seconds{namespace="apps"}
```

If `namespace` is absent, inspect actual target labels and adjust selectors. Confirm the **exact Pod count** and verify no two jobs double-scrape the same metrics endpoint with overlapping labels unintentionally.

### 18.14. Required Entries in the Lab Report

| Check | Expected Baseline | Evidence |
|---|---|---|
| Pod container port | `metrics:9404` | Pod spec + listener logs |
| Service mapping | `metrics:9100 → metrics:9404` | Service + EndpointSlice |
| ServiceMonitor selected | Yes | Prometheus CR selectors + generated config |
| Target URLs | `:9404/internal/metrics` | Targets UI/API |
| Target health | UP when network/path/auth/TLS valid | `up=1` + empty lastError |
| Wrong path | 404 and DOWN | Targets lastError |
| Wrong port name | No target/dropped target | Service discovery |
| Missing auth | 401/403 | Workload logs + Targets |
| CA/SAN mismatch | x509/handshake fail | TLS diagnostic |
| Duplicate monitor | 2 jobs for same endpoint | Target labels and counts |

### 18.15. Passing Criteria

Learners can explain **why both Service port 9100 and Pod port 9404 are valid**, choose `ServiceMonitor.endpoints.port: metrics` or `PodMonitor.podMetricsEndpoints.port: metrics` per schema, identify path/scheme/auth from evidence, and prove Prometheus scrapes **each Pod** successfully without exposing a public NodePort.

## 19. Twenty Exercises with Solutions

**Convention:** the sample workload has two Pods, each listening on `9404` (named `metrics`) serving Prometheus metrics at `/internal/metrics`; Service `payments-api-metrics` in `apps` has `port.name=metrics`, `port=9100`, `targetPort=metrics`. Assume Prometheus Operator selected the monitors unless stated otherwise.

### 19.1. Exercise 1 — Distinguishing the Three Port Numbers

In the manifests:

```yaml
# Pod:
containerPort: 9404

# Service:
ports:
  - name: metrics
    port: 9100
    targetPort: metrics
```

**Question:** if Prometheus scrapes each backend Pod via EndpointSlice, which port appears in the URL? Which port does a client calling Service DNS use?

**Solution:** per-Pod targets use **Pod/EndpointSlice backend port 9404**, while clients calling Service DNS use **Service port 9100**. The Kubernetes Service maps 9100 to the container port named `metrics`, which is 9404 here.

### 19.2. Exercise 2 — `ServiceMonitor.endpoints.port`

A ServiceMonitor specifies:

```yaml
endpoints:
  - port: "9404"
```

while `Service.spec.ports[].name=metrics`. Is this right?

**Solution:** **no**. In ServiceMonitor, `endpoints.port` is the **Service port name**, not the backend `containerPort` number. Change to `port: metrics`. When targets have never appeared, do not investigate HTTP 401/404 first.

### 19.3. Exercise 3 — Does `PodMonitor` Work Like ServiceMonitor?

Pod declares:

```yaml
ports:
  - name: metrics
    containerPort: 9404
```

**Question:** what should `PodMonitor.podMetricsEndpoints.port` be?

**Solution:** `port: metrics`, referencing the **declared Pod/container port name**, not a Service port name. You can use `portNumber: 9404` if your Operator CRD version supports it and the Pod **declares** `containerPort: 9404`.

### 19.4. Exercise 4 — Service Port Name Changes

The Service port name changes from `metrics` to `telemetry`, keeping `port=9100, targetPort=metrics`. The Pod port name stays `metrics`. Both a ServiceMonitor and a PodMonitor currently use `port: metrics`. Which needs updating?

**Solution:** **ServiceMonitor** must update to `endpoints.port: telemetry` because it selects the Service port name. **PodMonitor** keeps `podMetricsEndpoints.port: metrics` because it selects the Pod port name. Service traffic still routes to backend named port `metrics` when mappings match.

### 19.5. Exercise 5 — ServiceMonitor Exists, Zero Targets

ServiceMonitor selector:

```yaml
selector:
  matchLabels:
    monitoring: enabled
```

Pods have `monitoring=enabled`, while the **Service only has `app=payments-api`**. Why are there no targets?

**Solution:** `ServiceMonitor.spec.selector` matches **`Service.metadata.labels`**, not Pod labels. Add the required label to the Service per governance or adjust the selector to match the Service, then verify `Service.spec.selector` matches Pods. This is a discovery/selection error, not a URL path issue.

### 19.6. Exercise 6 — Prometheus CR Does Not Select ServiceMonitor

ServiceMonitor metadata:

```yaml
labels:
  team: payments
```

Prometheus CR:

```yaml
serviceMonitorSelector:
  matchLabels:
    release: monitoring-stack
```

**Question:** is the ServiceMonitor selected by Prometheus?

**Solution:** **no**, unless the ServiceMonitor also actually carries `release: monitoring-stack`. Update ServiceMonitor labels or the CR selector per policy. `ServiceMonitor.spec.selector` matching Service labels is a **separate** step.

### 19.7. Exercise 7 — Difference Between the Two Namespace Selectors

Prometheus CR and ServiceMonitor reside in `monitoring`, while the Service is in `apps`. ServiceMonitor has:

```yaml
namespaceSelector:
  matchNames: [apps]
```

**Question:** must you change `Prometheus.spec.serviceMonitorNamespaceSelector` to `apps`?

**Solution:** **no**. Prometheus `serviceMonitorNamespaceSelector` selects **namespaces containing ServiceMonitor objects**—here `monitoring`. `ServiceMonitor.spec.namespaceSelector` selects **namespaces containing Services** to scrape—here `apps`. Check Operator cross-namespace policies and RBAC if targets are still absent.

### 19.8. Exercise 8 — Target Discovered, DOWN with HTTP 404

The Prometheus target exists and TCP connects, yet status is `DOWN` with HTTP 404. The URL shows `http://10.42.1.25:9404/metrics`, while the app exposes `/internal/metrics`.

**Solution:** set `metrics_path` in native scrape config or `path` in ServiceMonitor/PodMonitor to `/internal/metrics`. Never change tokens, CAs, or Kubernetes discovery RBAC to fix a 404 when requests already reach the right Pod and port.

### 19.9. Exercise 9 — `scheme: https` Against an HTTP Listener

The app listens on plaintext HTTP at 9404. The Monitor specifies `scheme: https`. What happens?

**Solution:** TLS handshake/protocol error before any HTTP request—not 404. Switch to `scheme: http` only if plaintext HTTP is intended and allowed by security policy; otherwise enable HTTPS properly on the app/proxy before using `https`. You cannot turn on TLS solely in Prometheus config.

### 19.10. Exercise 10 — Certificate SAN Contains Only Service DNS

Prometheus target URL is `https://10.42.1.25:9404/internal/metrics`, while the cert SAN lists `payments-api-metrics.apps.svc.cluster.local` with no IP SAN. What error occurs?

**Solution:** likely `x509: certificate is valid for ... not 10.42.1.25`. Issue a cert valid for the connected identity or configure `tls_config.server_name` aligned with your trust model, ensuring every Pod backend presents a valid cert. Never rely on `insecure_skip_verify: true` as a final resolution.

### 19.11. Exercise 11 — Kubernetes RBAC and HTTP 401

Prometheus SA already has `list/watch pods` and targets are discovered. Every target returns HTTP 401. Will elevating the ClusterRole to admin fix it?

**Solution:** **no**. RBAC `list/watch` governs Kubernetes API discovery. HTTP 401 from the metrics endpoint is **workload authentication**; check Bearer/Basic/OAuth2, Secret references, audience/scope/expiry. Granting Kubernetes admin privileges creates unrelated security risk.

### 19.12. Exercise 12 — Authorization Credentials in ServiceMonitor

An engineer copies native Prometheus config:

```yaml
authorization:
  type: Bearer
  credentials_file: /etc/prometheus/secrets/token
```

into `ServiceMonitor.spec.endpoints[]` without a Secret selector. Should this be used as-is?

**Solution:** **no**, because ServiceMonitor `authorization` uses **`SafeAuthorization` with a `SecretKeySelector`**, typically:

```yaml
authorization:
  type: Bearer
  credentials:
    name: metrics-scrape-token
    key: token
```

The Secret must reside in the Operator-expected namespace (usually **the monitor's namespace**) with the right key; check CRD/version and operator policies. `credentials_file` is a different field for native Prometheus scrape configs.

### 19.13. Exercise 13 — Why Are Both CA and Bearer Token Needed?

An HTTPS metrics endpoint already has CA trust configured in Prometheus, yet returns 403. You just replaced the CA, clearing `x509`, while HTTP 403 persists. What next?

**Solution:** the CA verifies **TLS server identity**, while the Bearer token/scope or policy governs **HTTP authorization**. TLS has now passed; check token audience/expiry/permissions, metrics gateway policies, or mTLS client identity if multi-layered auth is enforced. Do not keep swapping CAs once the error shifts from `x509` to `403`.

### 19.14. Exercise 14 — Does ClusterIP Replace Per-Pod Scraping?

A workload has three replicas all returning Counter `http_requests_total`; Prometheus scrapes `payments-api-metrics.apps.svc:9100` every 15s via ClusterIP load balancing. Can you compute accurate per-Pod rates?

**Solution:** **no**. The Service can send each scrape to a different Pod while Prometheus sees **one target identity** (Service DNS), mixing Counters across processes and causing fake resets. Use `ServiceMonitor`/`PodMonitor` per-Pod endpoints or a purpose-built **aggregating exporter**; never assume load balancing aggregates Counters.

### 19.15. Exercise 15 — `role: endpointslice` Missing Permissions

Prometheus uses `kubernetes_sd_configs.role=endpointslice`, has `get/list/watch pods`, yet the Kubernetes API returns `forbidden: cannot list resource endpointslices`.

**Solution:** add least-privilege `get/list/watch endpointslices` in API group `discovery.k8s.io` to Prometheus's ServiceAccount in target namespaces. Also check `services`/`pods` permissions if metadata needs them. This is a **discovery RBAC error**, not HTTP metrics endpoint credentials.

### 19.16. Exercise 16 — NetworkPolicy Blocking Metrics

The target URL is right, the app listens on 9404, Service/EndpointSlice are valid, yet Prometheus scrapes time out. Port-forward from a laptop still returns 200. Does that prove the network path is clear?

**Solution:** **no**. Port-forwarding uses a different control-plane path. Check ingress NetworkPolicy on app Pods, egress NetworkPolicy on Prometheus Pods, pod labels in policies, CNI/service mesh, and mTLS. Test from an environment sharing Prometheus's network identity rather than granting admin RBAC for a timeout.

### 19.17. Exercise 17 — Scrape Interval/Timeout

`scrape_interval=15s`, `scrape_timeout=20s`. Is this valid? The workload currently needs 18s to build metrics.

**Solution:** `scrape_timeout` **cannot exceed `scrape_interval`**. Optimize the exporter or raise interval/timeout appropriately. Scraping every 15s when an exporter takes 18s is unsustainable; measure `scrape_duration_seconds` and cut overhead/cardinality.

### 19.18. Exercise 18 — `up=1` Yet Metric Absent

Target is `UP` with valid HTTP 200, yet Grafana query `http_requests_total{namespace="apps"}` returns empty.

**Solution:** the exporter may not emit that metric, instrumentation may use a different name, `metric_relabel_configs` may drop it, `namespace` label may be absent, or Grafana may query the wrong datasource/time range. Inspect the raw endpoint, actual labels/metric names, and scrape samples. Never alter ports/auth when scraping is already UP.

### 19.19. Exercise 19 — Two Monitors Scraping One Endpoint

Both a ServiceMonitor and a PodMonitor scrape `payments-api`'s two Pods on port 9404, path `/internal/metrics`. Target count becomes four instead of two. Did the workload's real traffic double?

**Solution:** no. You likely have **duplicate scraping**. With differing `job`/endpoint labels, queries like `sum(rate(...))` double-count. With identical label sets, collisions/duplicate samples can occur. Assign one authoritative scrape path or separate jobs intentionally and compare final labels.

### 19.20. Exercise 20 — Calculating Load and Capacity Planning

There are **60 Pods**, each returning **5,000 samples per scrape** at a **30-second** interval. What is the hypothetical ingest rate? If a second PodMonitor scrapes the same endpoints every 30s, how much does the rate increase?

**Solution:**

```text
60 Pods × 5,000 samples / 30s = 10,000 samples/s.

If duplicated by a second scrape of equivalent sample size:
  ≈ 20,000 samples/s before relabeling/histograms/churn.
```

This is an estimate, not a live measurement; confirm with actual `scrape_samples_post_metric_relabeling`, remote write/TSDB ingest metrics, and query deduplication.

### 19.21. Capstone Exercise — Safe Transition from HTTP to HTTPS

A workload has:

```text
Pod exporter: :9404 /internal/metrics (HTTP)
Service: name=metrics, port=9100, targetPort=metrics
ServiceMonitor: port=metrics, path=/internal/metrics, scheme=http
Namespace: apps, monitor namespace: monitoring
Prometheus SA has Pod/Service/EndpointSlice discovery permissions.
```

Requirement: switch to **HTTPS + Bearer token** while keeping **two replicas** and not exposing metrics to the Internet. Outline execution order and verification.

**Sample solution:**

1. Verify the application/proxy listener on `:9404` supports TLS and serves `/internal/metrics`; issue server certificates with SANs matching how Prometheus scrapes (Pod IP or designed DNS identity).
2. Provision CA trust via Kubernetes Secret/PKI; do not disable hostname verification.
3. Issue a dedicated **`metrics.read`** (or equivalent) Bearer token rather than reusing a Kubernetes admin SA token.
4. Create Secrets and reference them in the ServiceMonitor's namespace per Operator API; verify Operator/Prometheus can read them.
5. In the ServiceMonitor: keep `port: metrics` and `path: /internal/metrics`, set `scheme: https`, `tlsConfig.ca/serverName`, and `authorization.credentials`.
6. Restrict NetworkPolicies so Prometheus Pods can reach TCP/9404 (plus matching egress if egress-deny applies).
7. Canary/rolling-update with an HTTP→HTTPS transition plan so one Service port does not mix incompatible protocols across Pods without handling.
8. Verify **ServiceMonitor selected**, Service metadata selectors, EndpointSlice backend port 9404, and **two targets** in Prometheus.
9. Confirm TLS trust, HTTP auth, valid exposition, and `up=1` for both Pods over several intervals.
10. Monitor `scrape_duration_seconds`, sample counts, no-data alerts, and app resource usage; maintain a rollback plan covering **app listener + monitor scheme + token/cert + network policy**.

If `x509` appears during rollout, check CA/SAN/SNI; if HTTP 401 appears after TLS passes, check credentials/scope. Never prolong an outage by altering unrelated fields.

## 20. Workload Metrics Scraping Checklist

### 20.1. Application/Exporter Readiness

- [ ] Application actually serves Prometheus/OpenMetrics exposition on the right TCP port and path.
- [ ] Tested HTTP GET (not just HEAD) and verified valid Content-Type and body.
- [ ] `containerPort` declared with right name/number; app binds an interface reachable via Pod IP, not only `127.0.0.1`.
- [ ] With sidecar exporters, confirmed which **container and port** owns the metrics endpoint.
- [ ] Excluded user IDs, emails, secrets, and unbounded per-request labels from metrics.
- [ ] `scrape_duration_seconds` and sample count fit within resource and timeout budgets.
- [ ] Diagnostic/health logs distinguish exporter failures from application bugs.
- [ ] Never expose internal admin/metrics endpoints publicly just to let Prometheus scrape them.

### 20.2. Kubernetes Service/EndpointSlice

- [ ] `Service.spec.selector` matches **Pod metadata labels** accurately.
- [ ] `Service.metadata.labels` carries labels expected by the ServiceMonitor selector.
- [ ] `Service.spec.ports[].name` uses a stable name such as `metrics`.
- [ ] `Service.spec.ports[].port` is the client-facing Service port (e.g., 9100).
- [ ] `Service.spec.ports[].targetPort` points to the Pod backend port by name or number.
- [ ] Pod declared port name `metrics` aligns with the real app listener (e.g., 9404).
- [ ] EndpointSlices contain valid backend addresses, ports, and readiness conditions.
- [ ] Use per-Pod scraping when per-replica Counters/Gauges are needed; never scrape load-balanced ClusterIP mixing multiple processes into one series.
- [ ] Avoid NodePort/LoadBalancer if Prometheus can reach targets inside the cluster.
- [ ] No unintended duplicate scraping across Service and PodMonitors.

### 20.3. ServiceMonitor/PodMonitor Selection

- [ ] Required Operator CRDs installed and version checked via `kubectl explain`.
- [ ] Prometheus CR `serviceMonitorSelector` or `podMonitorSelector` matches **monitor object labels**.
- [ ] Prometheus CR namespace selector allows visibility into the monitor object's namespace.
- [ ] `ServiceMonitor.spec.namespaceSelector` selects target **Service namespaces**.
- [ ] `PodMonitor.spec.namespaceSelector` selects target **Pod namespaces**.
- [ ] `ServiceMonitor.spec.selector` matches **Service labels**, not Pod labels.
- [ ] `PodMonitor.spec.selector` matches **Pod labels**.
- [ ] `ServiceMonitor.endpoints[].port` equals **Service port name**, not container port number.
- [ ] `PodMonitor.podMetricsEndpoints[].port` equals **declared Pod port name**.
- [ ] Use `portNumber` only when CRD-supported and the Pod declares that port number.
- [ ] Avoid legacy `ServiceMonitor.endpoints[].targetPort` when `port` solves it cleanly.
- [ ] Verified controller reconciliation and generated scrape config, not merely manifest creation.

### 20.4. HTTP URL and Scrape Parameters

- [ ] Inspected actual scrape URL in Targets UI: accurate `scheme://host:port/path`.
- [ ] `scheme` matches the HTTP/HTTPS listener.
- [ ] `path`/`metrics_path` points to the real metrics route; never assume `/metrics` for all frameworks.
- [ ] Query params declared cleanly in `params`; never embed tokens in query strings.
- [ ] `scrape_timeout <= scrape_interval`; interval aligned with SLO/detection latency.
- [ ] Redirects reviewed so Prometheus never scrapes HTML login pages.
- [ ] `200` responses return valid exposition rather than JSON or HTML.
- [ ] If overriding `__address__` via annotations, tested against duplicate targets, IPv4/IPv6, and annotation control.
- [ ] Target relabeling does not accidentally drop the metrics port or copy unnecessary metadata.

### 20.5. Kubernetes API Discovery Auth/RBAC

- [ ] Prometheus ServiceAccount has sufficient—yet minimal—`list/watch` on required resources/namespaces.
- [ ] `role: endpointslice` has permissions in API group `discovery.k8s.io`.
- [ ] Prometheus Pod mounts valid Kubernetes API token/CA for in-cluster discovery.
- [ ] Never confuse kube-apiserver RBAC with workload metrics endpoint authorization.
- [ ] Never forward the Kubernetes API SA token arbitrarily to workload metrics HTTP endpoints.
- [ ] Prometheus egress to Kubernetes API/DNS is allowed where restricted.

### 20.6. Scrape Authentication, TLS, and Secret Governance

- [ ] Explicit auth method chosen (none, Bearer, Basic Auth, OAuth2, or mTLS); no conflicting auth schemes.
- [ ] Tokens/passwords stored via file/Secret selectors matching schema—**never hardcoded in Git/logs**.
- [ ] Secrets live in the Operator-expected namespace with exact Secret name/key.
- [ ] Workloads validate token audience/scope and grant read-only metrics access.
- [ ] HTTP secrets sent exclusively over TLS with policy-compliant certificate validation.
- [ ] `ca_file`/`tlsConfig.ca` trusts the server's valid CA.
- [ ] Cert SANs and `server_name` align with the Pod IP or Service DNS used by the scraper.
- [ ] mTLS client cert/key represent a server-trusted identity; private keys protected and rotated.
- [ ] **Never use `insecure_skip_verify` in production configurations**.
- [ ] Prevent arbitrary ServiceMonitors/PodMonitors from reading arbitrary credential files inside the Prometheus container.
- [ ] Secret/cert rotation plan defined, watching for `401`/`403`/`x509` post-change.

### 20.7. Network, Service Mesh, and Security

- [ ] Ingress NetworkPolicy permits Prometheus to reach the target metrics backend TCP port.
- [ ] Egress NetworkPolicy on Prometheus permits traffic to targets and DNS/API server as needed.
- [ ] Pod/namespace selectors in NetworkPolicies match runtime labels accurately.
- [ ] When service mesh enforces mTLS, Prometheus participates in the trust boundary or uses an approved proxy/exception.
- [ ] Never equate working `kubectl port-forward` with Prometheus Pod egress reachability.
- [ ] Avoid routing internal metrics through public Ingress/SSO when secure internal endpoints exist.
- [ ] Reviewed tenant isolation, credential scoping, and permissions to create monitor objects.

### 20.8. Observability and Rollout

- [ ] Baseline captured for active targets, `up`, `scrape_duration_seconds`, samples/s, and error messages.
- [ ] Clear distinction maintained among **missing target**, **target DOWN**, and **target UP yet missing metric**.
- [ ] Inspected generated config, Targets UI/API, and actual scrape URLs after changes.
- [ ] Probed Pods/endpoints safely without leaking Secrets.
- [ ] Canaried before flipping path/scheme/token/cert across the fleet.
- [ ] Changed one layer at a time with coordinated rollback across app listener, Service, Monitor, and security.
- [ ] Monitored EndpointSlice readiness and scrape target churn during Pod rollouts.
- [ ] Queried series with per-Pod labels to avoid mixing Counters across Pods.
- [ ] Checked for duplicate scraping between ServiceMonitor + PodMonitor or overlapping jobs.
- [ ] Configured no-data/missing-target detection beyond `up==0` alone.
- [ ] Documented ownership across exporter endpoint, Service, monitor CRD, Secret, Operator, and Prometheus.

## 21. Key Takeaways and Official References

### 21.1. Six Golden Rules

**1. Workload ports are not Service ports.** `containerPort=9404` is backend port metadata, `Service.port=9100` is the client-facing port, and `Service.targetPort=metrics` maps to port name `metrics`. Per-Pod scrapes usually hit `:9404`; Service DNS scrapes hit `:9100`.

**2. `ServiceMonitor.endpoints.port` selects a Service port name.** `PodMonitor.podMetricsEndpoints.port` selects a Pod/container port name. Never pass `9404` into a name-based `port` field expecting automatic numeric mapping.

**3. Discovery, networking, and HTTP/TLS are three separate layers.** No target → selectors/RBAC/discovery; target DOWN → TCP, path, auth, TLS, exposition; target UP yet missing series → instrumentation/relabeling/query.

**4. Kubernetes API credentials differ from workload metrics credentials.** An SA token allowed to list/watch Pods does not grant GET `/internal/metrics`. Never send a privileged SA token to an unauthorized metrics endpoint.

**5. TLS must verify server identity.** CA and SAN/SNI must match the Pod IP or DNS targeted by the scraper. Enabling HTTPS is more than flipping `scheme`, and disabling verification only masks broken trust.

**6. Scrape individual Pods when per-instance metrics are needed.** Never scrape a load-balanced ClusterIP and treat multi-Pod Counters as one process. Properly configured ServiceMonitors/PodMonitors yield targets matching workload topology.

### 21.2. Quick Reference Before Asking "Why Aren't Metrics Showing Up?"

| Question | Where to Look |
|---|---|
| Did Prometheus select the ServiceMonitor/PodMonitor? | Prometheus CR selectors, monitor metadata labels, Operator config |
| Did the Monitor select the right Service/Pod? | Namespace selectors, `spec.selector`, Service/Pod labels |
| Which Pods does the Service route to? | `spec.selector`, `ports[].targetPort`, EndpointSlices |
| What does the target URL look like? | Prometheus Targets `scrapeUrl` |
| Right port, yet 404? | `path`/`metrics_path` |
| 401/403? | Endpoint auth, Secret token, permissions, expiry, service mesh policy |
| x509? | TLS CA, SAN, DNS/IP, `serverName` |
| Timeout/connection refused? | Listener, NetworkPolicy, egress/ingress, port, app CPU |
| 200 yet metric missing? | Exposition, `metric_relabel_configs`, metric name/labels, query |
| Series count doubled? | Monitor overlap, duplicated jobs, per-Pod identity |

### 21.3. Prometheus Documentation

- [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `scheme`, `metrics_path`, `scrape_timeout`, `authorization`, `basic_auth`, `oauth2`, `tls_config`, and `kubernetes_sd_configs` with `pod`/`endpointslice`/`service` roles.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/targets`, `/api/v1/status/config`, and checking target URLs/labels/`lastError`.
- [Prometheus — Relabeling and target labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `__address__`, `__scheme__`, `__metrics_path__`, RE2 regex, `__meta_kubernetes_*`, `keep`/`replace`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): avoiding high-cardinality labels and keeping clean time-series identity.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config` and `check service-discovery` for config/discovery validation without live HTTP scraping.
- [Prometheus — Exporters and integrations](https://prometheus.io/docs/instrumenting/exporters/): picking exporters for uninstrumented workloads and confirming listener/path.

### 21.4. Kubernetes Documentation

- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): `port` vs. `targetPort`, named container ports, ClusterIP, NodePort, and load balancing.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): backend addresses/ports, readiness, and modern EndpointSlice discovery.
- [Kubernetes — Services, ServiceAccounts, RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): ServiceAccount permissions and `list/watch` verbs by resource/API group.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress and combining `namespaceSelector` + `podSelector`.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): managing credentials/certs in-cluster and security boundaries.
- [Kubernetes — Service accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): Pod identity for Kubernetes API calls, distinct from workload HTTP endpoint tokens.

### 21.5. Prometheus Operator Documentation

- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): ServiceMonitor `Endpoint.port` selecting Service port names; PodMonitor `PodMetricsEndpoint.port` selecting Pod port names, `portNumber`, and `targetPort`; `authorization.credentials` `SecretKeySelector` and TLS config.
- [Prometheus Operator — Getting started](https://prometheus-operator.dev/docs/developer/getting-started/): `ServiceMonitor`, `PodMonitor`, and Prometheus `serviceMonitorSelector`/`podMonitorSelector` examples.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): verifying monitor selection by Prometheus, selectors, generated config, and target labels.
- [Prometheus Operator — Prometheus concepts](https://prometheus-operator.dev/docs/getting-started/introduction/): how Operator turns CRDs into scrape configurations (check links and versions if pages redirect).

**Conclusion:** a workload is scraped successfully when **discovery selects the right Pod**, **the target URL hits the right port/path/protocol**, **the network permits connectivity**, **credentials/TLS validate cleanly**, and **the exporter returns a valid payload**. Verify every step individually rather than escalating privileges, exposing ports publicly, or disabling TLS to hide errors.
