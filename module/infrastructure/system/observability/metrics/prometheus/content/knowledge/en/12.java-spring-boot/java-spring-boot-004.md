# Declaring Prometheus Targets for Each Spring Boot Application Instance

## Lesson Objectives

In the **Java and Spring Boot** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, we focus on one concrete task: **adding each Spring Boot application instance to the list of targets Prometheus will scrape**. Spring Boot typically publishes metrics via Actuator and Micrometer, while Prometheus samples them on a schedule, attaches `job`/`instance` labels, stores time series in TSDB, and serves PromQL, recording/alerting rules, and Grafana.

A seemingly valid configuration that points only to a load balancer can cause JVM metrics, request counters, and per-instance statuses to mix or go missing. Therefore, targets must be designed around **real instances**, with a clear grasp of network reachability from Prometheus, how service discovery updates lists during scaling, and how to verify every target in operations.

After this lesson, learners will be able to:

1. Distinguish **application**, **replica/instance**, **scrape target**, **Service/load balancer**, and the label set identifying a time series.
2. Enable the Prometheus endpoint per Spring Boot instance using Actuator and Micrometer, identifying the exact management port and path.
3. Configure `static_configs` for two or more instances and understand how `job` and `instance` labels are formed.
4. Use `file_sd_configs` and appropriate discovery mechanisms for dynamic environments, while understanding why a load balancer address cannot replace per-instance scraping.
5. Implement discovery on Kubernetes via `ServiceMonitor`, `PodMonitor`, or `kubernetes_sd_configs`, and verify that selected targets correspond to individual Pods.
6. Verify targets, secure `/actuator/prometheus`, and troubleshoot `up=0`, vanished targets, and high-cardinality labels.
7. Design queries and alerts that provide both a **service-wide view** and a **per-instance view** for debugging failures.

## 1. Why Scrape Each Instance Individually?

Suppose the checkout service runs three instances of the same release:

```text
checkout-a:8081  (JVM A, Counter A, Heap A)
checkout-b:8081  (JVM B, Counter B, Heap B)
checkout-c:8081  (JVM C, Counter C, Heap C)
```

Each JVM has its own heap memory, threads, garbage collection, uptime, and Counters/Timers. For example, HTTP request counts:

| Instance | `http_server_requests_seconds_count` (illustrative) | `jvm_memory_used_bytes` (illustrative) |
| --- | ---: | ---: |
| checkout-a | 1,200 | 210 MiB |
| checkout-b | 2,800 | 380 MiB |
| checkout-c | 900 | 175 MiB |

Values are illustrative; exported metric names depend on the Micrometer, Boot, and instrumentation versions.

When Prometheus scrapes each instance, the data carries labels such as:

```text
http_server_requests_seconds_count{job="spring-checkout",instance="checkout-a:8081",uri="/checkout",status="200"} 1200
http_server_requests_seconds_count{job="spring-checkout",instance="checkout-b:8081",uri="/checkout",status="200"} 2800
http_server_requests_seconds_count{job="spring-checkout",instance="checkout-c:8081",uri="/checkout",status="200"} 900
```

We can identify which instance has rising errors, which JVM has abnormal memory usage, and sum traffic across JVMs accurately.

### What Happens If You Scrape Only a Load Balancer?

```mermaid
flowchart TD
    P["Prometheus"] -->|"GET /actuator/prometheus"| LB["checkout.internal:8080<br/>load balancer"]
    LB -->|"scrape 1"| A["Spring Boot A"]
    LB -->|"scrape 2"| B["Spring Boot B"]
    LB -->|"scrape 3"| C["Spring Boot C"]
```

If `/actuator/prometheus` requests through a load balancer hit a different instance on each scrape, Prometheus receives independent Counter sets under **one fixed `instance` target label** (the load balancer's address). As a result:

- Counters appear to decrease or reset continuously even though no JVM restarted.
- Histograms, Gauges, and JVM metrics alternate between different Pods instead of reflecting one stable source.
- Each scrape only captures data from whichever instance answered; the remaining instances miss samples in that interval.
- One broken instance while the load balancer routes scrapes to healthy ones still yields `up=1`, hiding the failed instance.
- Recording rules and Grafana aggregating over fake target identities produce wrong rates, error percentages, or memory diagnostics.

**Rule:** use **the metrics endpoint address of each individual instance/exporter** as a scrape target. A Kubernetes `Service` is still useful to *discover* backing Pod endpoints, but Prometheus must actually scrape **each endpoint**, not call the load-balanced ClusterIP as a single target.

Deliberate exceptions must be designed intentionally: an endpoint that genuinely **aggregates system-wide metrics** with valid semantics can be scraped as an independent aggregate source. It does not represent per-instance Spring Boot Counters/JVM stats and does not replace per-replica monitoring.

## 2. Data Architecture from Spring Boot to Prometheus

```mermaid
flowchart LR
    subgraph Pods["Spring Boot instances"]
        A["A: Actuator + Micrometer<br/>/actuator/prometheus"]
        B["B: Actuator + Micrometer<br/>/actuator/prometheus"]
        C["C: Actuator + Micrometer<br/>/actuator/prometheus"]
    end
    D["Static / file SD / K8s SD<br/>ServiceMonitor / PodMonitor"] --> T["Prometheus target manager"]
    T -->|"scrape A"| A
    T -->|"scrape B"| B
    T -->|"scrape C"| C
    A --> S[("Prometheus TSDB")]
    B --> S
    C --> S
    S --> Q["PromQL / recording rules<br/>alerting rules / Grafana"]
```

On each scrape, Prometheus receives samples from **one instance**. The metric name and label set—including `job` and `instance`—determine series identity; any label change creates a new series. `scrape_interval` controls collection cadence. `evaluation_interval` or rule group intervals control recording/alerting rule evaluation cadence; Grafana dashboards have their own refresh rate and query `step`.

Keep label design consistent:

| Label | Role | Recommendation |
| --- | --- | --- |
| `job` | Groups targets sharing a scrape function | E.g., `spring-checkout` |
| `instance` | Scrape target identity, usually defaulted from `__address__` | Sufficient to distinguish replicas |
| `env` | Environment | `dev`, `staging`, `prod` |
| `service` | Logical application name | `checkout` |
| `namespace` | Kubernetes namespace | Useful when monitoring multiple namespaces |
| `pod` | Kubernetes Pod name | Useful for per-replica debugging, though it churns on rollouts |
| `version` | Release version when genuinely needed | Use only if value cardinality is controlled |

Never put `request_id`, `user_id`, or URLs with variable IDs into labels. Proper per-instance scraping will not save the system if cardinality grows unbounded.

## 3. Enabling `/actuator/prometheus` for a Spring Boot Instance

Spring Boot Actuator integrates Micrometer. For Prometheus to scrape metrics in the standard way, a project needs **Actuator** and the **Micrometer Prometheus registry**.

### 3.1. Maven Dependencies

In a Spring Boot project using compatible dependency management (Spring Boot BOM/parent), add:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

This is a **dependencies snippet** to place inside an existing `pom.xml`; do not replace the whole project file. Library versions must be managed by the Spring Boot dependency management in use. Do not arbitrarily pair a new Micrometer version with an older Boot release.

### 3.2. Gradle Dependencies

In a Gradle Spring Boot project:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

The snippet illustrates **Groovy DSL** syntax. For Kotlin DSL, use `implementation("...")` and `runtimeOnly("...")`. If your project uses Spring Boot 4.x or a different starter structure per release, verify the dependency guide matching your exact version.

### 3.3. Configuring the Actuator Endpoint

In `application.yml`:

```yaml
spring:
  application:
    name: checkout

server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
```

This configuration separates **application port `8080`** from **management port `8081`**. To share one port, omit `management.server.port`; Actuator then typically listens on the application server port.

The default path for Prometheus to poll is:

```text
http://<host>:8081/actuator/prometheus
```

In the path illustration, `<host>` is a placeholder for a real hostname/IP. `/actuator/prometheus` **differs** from `/actuator/metrics`: the `metrics` endpoint returns JSON diagnostics by meter name, whereas `prometheus` returns an exposition format suitable for Prometheus scraping.

**Conditions for the endpoint to exist and be reachable:**

- Compatible Actuator and `micrometer-registry-prometheus` dependencies are present.
- The `prometheus` endpoint is exposed over HTTP (by default in Spring Boot, not all endpoints are exposed).
- The port and path are reachable from the Prometheus environment; proxies, firewalls, network policies, and authentication do not block it.
- Any Spring Security configuration protecting the endpoint grants access to the scraper account per security policy.

**Do not enable all endpoints with `include: "*"` just to serve Prometheus.** Other endpoints like `env`, `heapdump`, and `loggers` risk leaking data or exposing management operations. Expose only necessary endpoints and restrict network/permission access.

### 3.4. Ports and Paths Can Differ from Defaults

| Configuration | Typical Metrics URL |
| --- | --- |
| `management.server.port` unset, app on 8080 | `http://host:8080/actuator/prometheus` |
| `management.server.port: 8081` | `http://host:8081/actuator/prometheus` |
| `management.endpoints.web.base-path: /manage` | `http://host:management-port/manage/prometheus` |
| `server.servlet.context-path: /api`, shared management port | Usually `http://host:8080/api/actuator/prometheus` |
| `server.servlet.context-path: /api`, separate management port | Management path uses the dedicated management port/base-path; it does **not** automatically prepend `/api` before `/actuator` |

For WebFlux, also check `spring.webflux.base-path`. With a separate management server port, `management.endpoints.web.base-path` is relative to `management.server.base-path`. Never adjust Prometheus `metrics_path` by guessing; test the real URL with an HTTP request.

## 4. Basic Lab: Two Spring Boot Instances on the Same Machine

The goal is running **two independent JVM processes** from the same artifact on **two separate management ports**. Suppose the artifact is named `spring-metrics-lab.jar`; substitute your project's actual built JAR name.

Terminal A:

```bash
java -jar spring-metrics-lab.jar \
  --server.port=18081 \
  --management.server.port=19081 \
  --spring.application.name=checkout
```

Terminal B:

```bash
java -jar spring-metrics-lab.jar \
  --server.port=18082 \
  --management.server.port=19082 \
  --spring.application.name=checkout
```

On Windows PowerShell, put the entire command on **one line** or use PowerShell's line-continuation syntax; trailing `\` in the examples is POSIX shell line continuation.

Both processes share the logical name `checkout`, yet each has its **own** heap/JVM, counters, and `/actuator/prometheus` endpoint. Verify:

```bash
curl -i http://127.0.0.1:19081/actuator/prometheus
curl -i http://127.0.0.1:19082/actuator/prometheus
```

HTTP 200 and a body containing `# HELP`, `# TYPE`, and JVM/process samples indicate the endpoint is exporting metrics. If it returns 404, check dependencies, endpoint exposure, base-path, and port. If 401/403, check authentication policy rather than assuming the registry is broken.

When requests traverse a proxy, test the exact URL **Prometheus** will call, because a successful request from a developer's terminal does not prove another container or VM has the same reachability.

### 4.1. Declaring **Two** Targets in `prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: spring-checkout
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - "127.0.0.1:19081"
          - "127.0.0.1:19082"
        labels:
          env: lab
          service: checkout
```

**Reading the configuration:**

- `job_name: spring-checkout` provides label `job="spring-checkout"` (unless relabeling or label conflicts alter it per config).
- Each entry in `targets` is an **independent HTTP address**. Prometheus creates two targets with default `instance` values `127.0.0.1:19081` and `127.0.0.1:19082`.
- `metrics_path: /actuator/prometheus` applies to each target; it does not go through application HTTP ports 18081/18082.
- `env` and `service` are shared static labels that preserve distinction because `instance` remains unique.
- `scrape_interval=15s` means each target is scraped on schedule; Grafana queries do not trigger extra scrapes.

Two targets sharing an application name **do not copy each other's metrics**. Each instance publishes measurements for its own process, and Prometheus keeps them in separate series.

### 4.2. Running and Checking the Configuration

In an environment with `promtool` installed:

```bash
promtool check config prometheus.yml
```

Start/reload Prometheus following your lab workflow, then open **Status → Targets** (or the UI's `/targets` path).

Expect two target rows under job `spring-checkout`. If everything connects, both show state **UP** after successful scrapes.

Verify with PromQL:

```promql
up{job="spring-checkout"}

count by (job) (up{job="spring-checkout"})

up{job="spring-checkout",instance="127.0.0.1:19081"}

up{job="spring-checkout",instance="127.0.0.1:19082"}
```

In an ideal lab run, `count by(job)(up{job="spring-checkout"})` returns 2 because two `up` series exist, even if one target is down. To count how many targets **scraped successfully**, use `sum by(job)(up{job="spring-checkout"})`; it sums 0/1 values and drops when a target goes down.

**Controlled experiment:** stop only Terminal B while keeping A running. While Prometheus still configures the port-19082 target, `up{instance="127.0.0.1:19082"}` flips to `0` after the failed scrape; A stays `up=1`. This highlights the critical distinction between a single failed replica and an entire service outage.

## 5. `job` and `instance` Labels: Keeping Data Sources Clearly Separated

Prometheus assigns target labels during discovery and target relabeling. `job` normally comes from `job_name`, and `instance` defaults to `__address__` if not set during relabeling.

Simplified excerpt from two JVMs:

```text
# JVM A via the first scrape target
jvm_memory_used_bytes{area="heap",job="spring-checkout",instance="127.0.0.1:19081",service="checkout"} 223600000

# JVM B via the second scrape target
jvm_memory_used_bytes{area="heap",job="spring-checkout",instance="127.0.0.1:19082",service="checkout"} 354100000
```

This is an **illustrative sample after Prometheus attaches target labels**, not the raw application response body. `/actuator/prometheus` returned directly by Spring Boot usually **does not contain** `job` or `instance`, as Prometheus attaches them on the scrape side.

### Why Shouldn't Every Replica Receive the Same `instance="checkout"`?

If every target overwrites `instance` to the exact same string and all remaining labels match too, series sharing a metric name and label set collide in identity. That destroys source distinction and can trigger duplicate/out-of-order errors during ingestion.

Keep `instance` distinct. If you need stable names across IP changes or restarts:

- Consider dedicated labels such as `pod`, `node`, and `service` to correlate with inventory.
- Accept that Pod UIDs/IPs have lifecycles; per-instance metrics need not keep an immutable identity across rollouts.
- For service-level aggregations, use `sum by (service, env)` or appropriate grouping without erasing the original target identity.

### Distinguishing Spring-Emitted Labels from Prometheus-Added Labels

Spring Boot/Micrometer may emit common tags, such as `application="checkout"`. Prometheus adds `job`, `instance`, and discovery labels. When label names collide, behavior depends on `honor_labels`: by default Prometheus prefers target labels and may rename conflicting source labels to `exported_<label>`. Never rely on "app labels always win" or "Prometheus labels always win" without checking config and actual ingested output.

Example common tags if needed:

```yaml
management:
  metrics:
    tags:
      application: checkout
      env: lab
```

An app-emitted `application` label can legitimately match across two JVMs and helps filter by service. Never add identical `instance` values in common tags. Pick one source of truth for operational labels to avoid unnecessary conflicts between app and discovery.

## 6. Choosing How to Declare Targets by Environment

`static_configs` fits a few fixed JVMs; autoscaling systems need dynamic instance-list updates. The universal rule is that **every target must resolve to a single instance's metrics endpoint**.

| Environment | Common Mechanism | Actual Scrape Target | Common Misconfiguration |
| --- | --- | --- | --- |
| Two-JVM lab | `static_configs` | `127.0.0.1:19081` and `127.0.0.1:19082` | Declaring only one port |
| VMs with inventory | `file_sd_configs` or HTTP SD | Each `VM_IP:management_port` | Forgetting to remove decommissioned VMs |
| Two Docker Compose containers | Targets by each service's DNS | `checkout-a:8081`, `checkout-b:8081` | Using `localhost` inside the Prometheus container |
| Kubernetes with Prometheus Operator | `ServiceMonitor` or `PodMonitor` | Each selected Pod endpoint | Confusing Service ClusterIP with individual Pod endpoints |
| Kubernetes without Operator | `kubernetes_sd_configs`, relabeling | Each Pod/container management port | Missing RBAC or wrong label filters |
| Other cloud/service registries | Native SD, file SD, or HTTP SD | Each independent instance address | Returning a shared load balancer |

If two scrape jobs accidentally select the same endpoint with different labels, the system can record duplicate series and aggregate incorrectly. Establish clear discovery ownership per job instead of enabling multiple discovery sources indiscriminately.

## 7. File-Based Discovery for Changing JVM Lists

Example using `file_sd_configs` when an operations team maintains inventory via an external tool.

**In `prometheus.yml`:**

```yaml
scrape_configs:
  - job_name: spring-checkout-file-sd
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/spring-checkout.yml
        refresh_interval: 30s
```

**File `/etc/prometheus/targets/spring-checkout.yml`:**

```yaml
- targets:
    - "10.30.1.11:8081"
    - "10.30.1.12:8081"
  labels:
    env: staging
    service: checkout
    zone: zone-a

- targets:
    - "10.30.2.15:8081"
  labels:
    env: staging
    service: checkout
    zone: zone-b
```

Three addresses represent **three Actuator endpoints**. Whenever the list updates, Prometheus picks up new target groups without editing the full scrape job. When running in Docker, ensure the host file is **mounted** to `/etc/prometheus/targets/spring-checkout.yml` inside the container.

Operational rules:

- Addresses must be reachable from the Prometheus network; `127.0.0.1` inside a container is not a JVM running on the host.
- Use a tool that generates a full snapshot, validates YAML, and writes to a temporary file before atomically renaming it so Prometheus never reads a half-written file.
- When scaling up, add new targets; when scaling down, remove gone targets. A removed target does not stay `up=0` forever; old series become stale.
- Keep labels stable and avoid placing secrets or dynamic IDs in target groups.
- File SD uses YAML or JSON as appropriate; **HTTP SD** is a separate mechanism with an HTTP 200 + JSON target-groups contract.

## 8. Docker Compose: Connecting to Each Container

Inside a Docker Compose network, service names resolve via internal DNS. If the app runs as two separate services, Prometheus can reach `checkout-a:8081` and `checkout-b:8081`.

Example `compose.yaml` (the application image must be built first):

```yaml
services:
  checkout-a:
    image: example/spring-checkout:lab
    environment:
      SERVER_PORT: "8080"
      MANAGEMENT_SERVER_PORT: "8081"
      MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: "health,prometheus"

  checkout-b:
    image: example/spring-checkout:lab
    environment:
      SERVER_PORT: "8080"
      MANAGEMENT_SERVER_PORT: "8081"
      MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: "health,prometheus"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus-data:
```

Target configuration inside Compose:

```yaml
scrape_configs:
  - job_name: spring-checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - "checkout-a:8081"
          - "checkout-b:8081"
        labels:
          env: lab
          service: checkout
```

`example/spring-checkout:lab` is an illustrative image name; replace it with an image containing your Actuator-Prometheus-enabled app. Containers on the same Compose network do not need to publish management ports to the host to reach each other.

**Limitation:** if a single Compose service is scaled into multiple containers under one DNS name, polling that service name does not guarantee each scrape hits a fixed container. To monitor per replica, use discovery that enumerates individual endpoints/containers or deploy explicitly named targets. Do not treat round-robin DNS or load balancing as safe per-instance scraping without verifying results.

## 9. Kubernetes: One Spring Boot Pod Is One Instance

For a 3-replica Deployment, Prometheus should discover **three Pod endpoints** instead of calling a Service's ClusterIP alone.

```mermaid
flowchart LR
  P["Prometheus CR"] -->|"selects ServiceMonitor"| SM["ServiceMonitor"]
  SM -->|"selects Service"| SV["Service checkout<br/>metrics port"]
  SV --> ES["EndpointSlices"]
  ES --> A["Pod checkout-1<br/>8081"]
  ES --> B["Pod checkout-2<br/>8081"]
  ES --> C["Pod checkout-3<br/>8081"]
```

### 9.1. Deployment with Application Port and Management Port

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: example/spring-checkout:lab
          ports:
            - name: web
              containerPort: 8080
            - name: management
              containerPort: 8081
          env:
            - name: SERVER_PORT
              value: "8080"
            - name: MANAGEMENT_SERVER_PORT
              value: "8081"
            - name: MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
              value: "health,prometheus"
          readinessProbe:
            httpGet:
              path: /actuator/health
              port: management
            initialDelaySeconds: 10
            periodSeconds: 10
```

This is a sample manifest illustrating target selection rules, not a complete production deployment: namespace `demo` and the image must exist; production manifests must add resource requests/limits, security contexts, rollout strategies, and cluster-policy requirements.

### 9.2. Service Declaring a Named Metrics Port

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: demo
  labels:
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: web
      port: 8080
      targetPort: web
    - name: metrics
      port: 8081
      targetPort: management
```

The Service selects Pods via `app=checkout`. `metrics` is the **Service port** name; `management` is the **container port** name inside the Pod. These two names have distinct roles even though both map to TCP 8081.

The Service handles normal application traffic via ClusterIP. With a ServiceMonitor, the operator reads the endpoints backing the Service and generates scrape targets for the corresponding Pods/endpoint addresses.

### 9.3. ServiceMonitor Selecting the Right Service and Port

With Prometheus Operator and the `ServiceMonitor` CRD installed:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: demo
  labels:
    monitoring: platform
spec:
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
```

Three selection layers must align:

1. **Prometheus CR selects the ServiceMonitor** via `serviceMonitorSelector` and `serviceMonitorNamespaceSelector`.
2. **ServiceMonitor selects the Service** via `spec.selector.matchLabels` within its permitted namespaces.
3. **Service selects Pods** via `spec.selector`; endpoints from those Pods become scrape targets via the operator/discovery mechanism.

`ServiceMonitor.spec.endpoints[].port` here is the **Service port name** `metrics`. Putting the container port name `management` instead can cause the ServiceMonitor to find no matching endpoints.

Example Prometheus CR selector fragment:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring-enabled: "true"
```

This fragment requires the namespace holding the ServiceMonitor (e.g., `demo`) to carry label `monitoring-enabled="true"`. This is a **selection pattern**, not a universal default across all charts. Many `kube-prometheus-stack` installs match by release label; always inspect your **cluster's actual Prometheus CR** when a ServiceMonitor isn't picked up.

**Distinguishing namespace selectors:** `serviceMonitorNamespaceSelector` on the Prometheus CR selects namespaces containing ServiceMonitor objects. `namespaceSelector` on the ServiceMonitor (if set) selects namespaces containing target Services. When both Service and ServiceMonitor live in `demo`, `ServiceMonitor.spec.namespaceSelector` can usually be omitted.

### 9.4. Verifying Three Pods Become Three Targets

In a Kubernetes environment where inspection is permitted:

```bash
kubectl get pods -n demo -l app=checkout -o wide
kubectl get service checkout -n demo -o yaml
kubectl get endpointslice -n demo -l kubernetes.io/service-name=checkout
kubectl get servicemonitor checkout -n demo -o yaml
```

On Prometheus's **Targets** page, expect Pod endpoint addresses resembling:

```text
10.42.1.17:8081  UP
10.42.2.09:8081  UP
10.42.3.25:8081  UP
```

These are **example IPs**, not output from a live cluster. If three Pods exist yet only two targets appear, inspect endpoint readiness, Service selector labels, port names, and relabeling before concluding Prometheus randomly skipped a Pod.

### 9.5. PodMonitor When No Service Is Needed

`PodMonitor` selects Pods directly:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout
  namespace: demo
  labels:
    monitoring: platform
spec:
  selector:
    matchLabels:
      app: checkout
  podMetricsEndpoints:
    - port: management
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
```

With PodMonitor, `port: management` references the **container port name** inside the Pod, not the Service port `metrics`. The Prometheus CR must also have `podMonitorSelector`/`podMonitorNamespaceSelector` matching this resource.

Do not configure both **ServiceMonitor and PodMonitor** for the same Pods/endpoints "just as a backup," as duplicate scraping increases load and causes confusion when summing series.

| Criterion | ServiceMonitor | PodMonitor |
| --- | --- | --- |
| Selects by labels | Service | Pod |
| Requires a Service | Yes | No |
| Endpoint port name | Service `spec.ports[].name` | Container `ports[].name` |
| Prometheus CR selector | `serviceMonitorSelector` | `podMonitorSelector` |
| Use when | App already has a Service and discovery should follow Services | Workload should be scraped directly at the Pod level |

## 10. Direct Kubernetes Discovery Without the Operator

If Prometheus runs via `prometheus.yml` rather than Prometheus Operator, use `kubernetes_sd_configs` to discover Pods and `relabel_configs` to keep only containers naming a `management` port.

Example job:

```yaml
scrape_configs:
  - job_name: spring-checkout-pods
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["demo"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: checkout
        action: keep

      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: management
        action: keep

      - source_labels: [__meta_kubernetes_pod_phase]
        regex: Running
        action: keep

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - target_label: service
        replacement: checkout
```

**Data flow:**

- `role: pod` discovers Pod/container ports from the Kubernetes API. Because Pods declare both `web` and `management` ports, Prometheus discovers both and must filter on `__meta_kubernetes_pod_container_port_name="management"`.
- `__meta_kubernetes_pod_label_app` reads the Pod's `app` label; the `keep` rule selects only `checkout`.
- `__meta_kubernetes_pod_phase` filters for `Running` Pods; that alone does not mean every running Pod has a ready endpoint or is eligible for traffic.
- `__meta_kubernetes_pod_name` and `__meta_kubernetes_namespace` are temporary meta labels. Copying them to `pod` and `namespace` helps PromQL slice targets per instance.
- `instance` still defaults to `PodIP:managementPort` after target relabeling (unless overridden). When a Pod is replaced, the new target receives an address/labels reflecting its own lifecycle.

**Environment requirements:** Prometheus needs Kubernetes API permissions to list/watch Pods in the selected namespaces, network access to Pod IP/management port, and a CA/token when running in-cluster. Using `role: endpointslice` requires permission to read EndpointSlices and can leverage Service metadata; that is an alternative when discovering via Services. The configuration above uses `role: pod`, so it does not require switching to EndpointSlice.

In clusters already managed by the Operator, do not add this native job alongside a ServiceMonitor for the same Pods unless deliberately running separate scrape jobs for distinct purposes.

## 11. Scaling and Target Lifecycle: Changing Replica Counts Is Not a Scrape Error

Suppose the checkout Deployment scales from 2 to 4 replicas:

```text
Before scaling:
  Pod A → PodIP-A:8081   up=1
  Pod B → PodIP-B:8081   up=1

After scaling succeeds:
  Pod A → PodIP-A:8081   up=1
  Pod B → PodIP-B:8081   up=1
  Pod C → PodIP-C:8081   up=1
  Pod D → PodIP-D:8081   up=1
```

With proper discovery, Prometheus adds the two new targets as inventory/EndpointSlices/Pod discovery updates. Each target begins producing series once its first scrape finishes. This can lag behind Kubernetes Pod creation due to discovery sync, readiness, startup, scrape interval, and network timing.

When a rollout replaces Pod A with Pod E:

- Pod A leaves discovery: its `up` series and JVM metrics become stale for instant queries, while historical data remains until retention expires.
- Pod E joins: new metrics carry a new `instance`/`pod` label. E's Counters start from E's own process state rather than "continuing" A's Counters.
- Grafana panels grouped by `service` still display continuous aggregated trends; panels grouped by `pod` show two separate lifecycles. Do not force A and E onto the same `instance` label to pretend they are one immutable JVM.

### 11.1. `up=0` vs. Absent `up` Series

| Observation | Closest Meaning | Next Step |
| --- | --- | --- |
| `up{instance="A"}=1` | Prometheus scraped endpoint A successfully | Check metric quality and backend/health status |
| `up{instance="A"}=0` | A is still an active target, but scraping failed | Check network, port, Actuator, auth, timeout, response |
| No `up` for A after rollout | A was removed from discovery or its series went stale | Check Kubernetes Pod lifecycle, selectors, ServiceMonitor |
| No `up{job="spring-checkout"}` at all | Job has discovered no targets or no longer exists | Check Prometheus config, ServiceMonitor selectors, namespace/RBAC |
| `up=1` yet custom metrics missing | Response scraped, but meter uninitialized or wrong label selector | Check Micrometer registry, meter names, code, filtered metrics |

Do not confuse "Pod A no longer exists after a rolling update" with "Pod A is down." Once no longer a scrape target, `up=0` is not the standard representation of a deleted Pod.

### 11.2. Comparing Expected Replicas vs. Actual Targets

For a job that must always keep at least one replica, `absent(up{job="spring-checkout"})` can detect loss of the **entire job**. However, it will not fire when one of three Pods disappears from discovery while two Pods remain healthy.

To compare expected replicas against real targets, use a reliable inventory source such as **kube-state-metrics** (if deployed) or an expected count from orchestration:

- `kube_deployment_spec_replicas` is the desired replica count of a Deployment.
- `kube_deployment_status_replicas_available` is the number of replicas Kubernetes considers available.
- `count(up{job="..."})` is the number of `up` time series Prometheus sees, including `up=0`, and can return empty when no input exists.
- `sum(up{job="..."})` reflects total targets that scraped successfully among currently existing series.

`kube-state-metrics` metrics exist only when the exporter is running and scraped, and `job`/labels can vary by installation. When comparing, **match namespace and deployment/service** to avoid summing unrelated workloads. Never build a "lost one Pod" alert solely on `up==0`.

## 12. PromQL: Keeping Both Per-Instance and Service-Wide Views

Once targets are scraping, start with `up` and inspect the actual exported metric names. Spring Boot uses Micrometer meter names; in Prometheus exposition, names are normalized. For example, Timer `http.server.requests` typically emits series prefixed with `http_server_requests_seconds`, depending on version and meter type.

### 12.1. Scrape Health per Instance

```promql
up{job="spring-checkout"}

# Count known instances:
count by (job) (up{job="spring-checkout"})

# Total instances scraped successfully:
sum by (job) (up{job="spring-checkout"})

# Discovered instances failing to scrape:
up{job="spring-checkout"} == 0
```

Note: with Prometheus Operator, `job` may be generated from the Service/ServiceMonitor name or operator config rather than `spring-checkout`. Inspect **real labels from `/api/v1/targets` or querying `up`** before copying selectors verbatim.

### 12.2. JVM Memory per Instance

Example with the common heap memory meter:

```promql
sum by (instance) (
  jvm_memory_used_bytes{job="spring-checkout",area="heap"}
)
```

Each result represents one JVM target. If the source metric carries pool/`id` labels, `sum by(instance)` combines pools within **the same instance**. For application-wide comparisons, use `service`/`namespace` labels according to your actual discovery config.

Never sum heap across multiple JVMs and interpret it as "one JVM's heap"; that is a sum across processes.

### 12.3. Request Rate and HTTP Errors

With an appropriate HTTP server Timer metric:

```promql
# Requests per second, split by instance:
sum by (instance) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)

# Total requests per second for the whole service:
sum by (service) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)

# HTTP 5xx rate by instance:
sum by (instance) (
  rate(
    http_server_requests_seconds_count{
      job="spring-checkout",
      status=~"5.."
    }[5m]
  )
)
```

**Compute `rate` before `sum`** so each JVM's counter resets on restart are handled properly. Summing Counters before taking `rate` lets changing replica sets and individual resets distort the rate.

Not every version/stack exports identical HTTP metric names or `status` labels. Verify against `/actuator/prometheus` and the Prometheus API instead of blindly copying example selectors.

The `[5m]` range is the data lookback window for `rate`, not the scrape interval. With `scrape_interval=15s`, a 5-minute window normally provides ample samples while a target is active; `rate` requires at least two samples in the window to return a value.

### 12.4. Shared Recording and Alerting Rules

Example recording rule (`service` must exist in target labels to group by it):

```yaml
groups:
  - name: checkout-http
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_server_requests_seconds_count{
              service="checkout"
            }[5m])
          )
      - alert: CheckoutInstanceScrapeFailed
        expr: up{service="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape instance {{ $labels.instance }}"
```

The first rule produces a **total traffic** series; the second keeps the **`instance` label** to flag the specific failing target. Do not collapse `up==0` into a single service-wide alert if operators need to know which Pod failed.

Another alert for **total loss of all targets** can use:

```promql
absent(up{service="checkout"})
```

Apply this only when the service is always expected to have at least one replica; a batch job or scheduled-down environment may legitimately have an empty target list.

## 13. Protecting Actuator Ports and Application Resources

The `/actuator/prometheus` endpoint often exposes details such as JVM internals, thread names, routes, framework components, and environment labels. It is a management endpoint capable of leaking internal structure if left public.

Principles:

1. **Expose only needed endpoints:** `management.endpoints.web.exposure.include=health,prometheus` for labs, and review true needs in production. Never open all endpoints just to scrape.
2. **Separate ports where appropriate:** `management.server.port` runs management on a dedicated port. That port should be reachable only from Prometheus and authorized monitoring systems.
3. **Restrict network paths:** NetworkPolicy, security groups, ACLs/firewalls, or controlled reverse proxies; never require publishing metrics to the Internet.
4. **Authenticate if policy demands:** Spring Security can guard endpoints; Prometheus must configure `basic_auth`, `authorization`, TLS/client certificates, or an equivalent mechanism. Never put passwords/tokens into metric labels.
5. **Do not misconfigure binds:** setting `management.server.address: 127.0.0.1` inside a container can block Prometheus from outside the Pod/container, even though `curl localhost` inside the container works.
6. **Avoid excessive scrape load:** Actuator/Micrometer incurs cost when building exposition; choose sensible intervals and keep label and meter family counts bounded.

Example scraping over HTTPS with CA and token loaded from files (fragment only; requires real files/certs):

```yaml
scrape_configs:
  - job_name: spring-secure
    scheme: https
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["checkout-a.internal:8443"]
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/checkout-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
```

If an application defines a custom Spring Security `SecurityFilterChain`, endpoint access rules depend on that app config and may differ from Spring Boot defaults. When encountering HTTP 401/403, audit authentication/authorization properly rather than disabling all security.

### Warning on Label Cardinality

Across multiple replicas, a metric like `http_server_requests_seconds_count` often carries `method`, `uri`, `status`, `exception`, and `outcome` labels depending on stack. Never attach route labels containing concrete IDs, usernames, sessions, or request IDs.

For instance, 10 instances × 6 HTTP methods × 20 normalized routes × 5 status groups × 2 outcomes can produce up to roughly **12,000 series** from a single metric family if every combination occurs. With histogram buckets enabled, series counts grow further by bucket count. Scaling replicas and label dimensions simultaneously quickly strains TSDB and PromQL resources.

## 14. Runbook: Spring Boot Target Missing or `UP=0`

| Symptom | Potential Cause | How to Check |
| --- | --- | --- |
| `/actuator/prometheus` returns 404 | Missing registry, endpoint not exposed, wrong context path, wrong port | Check dependencies, `application.yml`, actual path |
| `/actuator/prometheus` returns 401/403 | Spring Security, gateway, or proxy blocking access | Verify credentials/authorization, network rules |
| `/actuator/prometheus` returns 200 but Prometheus scrape errors | Bad format/headers, timeout, network differs from Prometheus host, duplicate series | Targets `lastError`, `curl -i` from same environment |
| Target missing in `/targets` | Not configured, SD not finding it, relabel dropped, monitor not selected | Service Discovery, job config, ServiceMonitor/PodMonitor selectors |
| Only one target appears for three replicas | Scraping Service ClusterIP/load balancer or missing endpoint discovery | Check `scrapeUrl` and `instance`, EndpointSlices/PodMonitor |
| Target `UP=0` only in Docker | Wrong `localhost`/host IP inside container | Use service DNS or reachable container address |
| Target `UP=0` in Kubernetes | NetworkPolicy, Pod not ready, wrong port/port name, Actuator bound to localhost | Check Pod IP:port and network policies |
| Target appears but custom metrics are empty | Meter unregistered, no events triggered yet, wrong tag/query | Read exporter body, check Micrometer meter names |
| `count(up)` differs from Kubernetes replicas | Lifecycle/readiness/filter, SD lag, dropped target, or duplicate scrapes | Compare Pods, EndpointSlices, active/dropped targets |
| `up=1` yet app is unhealthy | Actuator metrics returns 200 while business errors occur elsewhere | `/actuator/health`, business metrics, and logs |
| Metrics fluctuate across scrapes | Scraping a load balancer across multiple JVMs or unstable target | Check target identity, Counter resets, network path |
| Series spike after rollout | Dynamic tags added or duplicate scrape jobs | Inspect `prometheus_tsdb_head_series`, sample counts, labels |
| Grafana "No data" after deployment | `instance`/`pod` changed, selectors hardcoded old names | Query by `service`/`namespace` and check new series |

### 14.1. Diagnosing from Outside In

1. Open Prometheus **Targets**, check target count, `job`, `instance`, `scrapeUrl`, health, and `lastError`. With Prometheus Operator, do not assume `job` equals a lab static-config name.
2. If the target **does not exist**, check SD first: static list, file SD, Pod/Service labels, Prometheus CR selectors, RBAC, and endpoint port names.
3. If the target **exists but is DOWN**, test HTTP connectivity from Prometheus's network context to the exact `scrapeUrl` (management port, path, TLS/auth), then read app logs.
4. If the target is **UP yet missing metrics**, inspect raw exposition, Micrometer registry, meter filters, and labels/metric names. Remember `up=1` does not guarantee every business metric is present.
5. If values **look wrong or erratic**, check for scraping through a load balancer, unstable target labels, Counter resets, or wrong `rate`/`sum` ordering.
6. If load rises after scaling, inspect `scrape_duration_seconds`, `scrape_samples_scraped`, TSDB head series, and rule/query evaluation times.

### 14.2. Useful APIs

```bash
# List active/dropped targets:
curl -fsS "http://127.0.0.1:9090/api/v1/targets?state=any"

# Query scrape status:
curl -G "http://127.0.0.1:9090/api/v1/query" \
  --data-urlencode 'query=up{job="spring-checkout"}'
```

When Prometheus runs off-host or requires auth, update URL/port/credentials accordingly. These APIs only **observe state**; they do not replace testing HTTP exposition directly.

## 15. Practice: Verifying Both Instances and Handling One Stopping

**Context:** You enabled Actuator/Micrometer, launched two JVMs on ports `19081` and `19082`, and configured Prometheus scraping with `static_configs`.

Follow in order:

1. Independently access `http://127.0.0.1:19081/actuator/prometheus` and `http://127.0.0.1:19082/actuator/prometheus`, confirming both emit valid JVM/process data.
2. Validate config with `promtool check config prometheus.yml`. Confirm the job lists **two** entries under `targets`.
3. Inspect the Targets page: verify two targets with distinct `instance` labels and UP state after scraping.
4. Run `count by (job) (up{job="spring-checkout"})`; in the initial static lab, expect 2.
5. Stop JVM B. After failed scrapes, `up{instance="127.0.0.1:19082"}` should drop to 0 while JVM A stays 1. `sum by(job) (up{job="spring-checkout"})` drops to 1.
6. Restart JVM B. Watch `up` return to 1, and note JVM B's Counters restart from 0. Query `rate` per series rather than comparing raw Counter totals between JVMs.
7. If running on Kubernetes, scale the Deployment from 2 to 3 and back to 2; compare Pods, EndpointSlices, Targets, and labels. Do not treat a newly deleted Pod as an endless scrape failure.

**PASS criteria:** target count matches configured or discovered instances (in valid readiness states), each target has a distinct identity, one instance failing leaves the other instance's data intact, and service-level PromQL aggregates cleanly across samples.

### Extension Exercise: Detecting an Instance Removed from Inventory

With `file_sd_configs`, remove the line `"10.30.1.12:8081"` and inspect `up{instance="10.30.1.12:8081"}`. It does not automatically switch to 0; once Prometheus stops tracking it, the series can go stale. Knowing whether **all expected replicas exist** requires an authoritative inventory source, such as `kube-state-metrics` or records from a deployment management system.

## 16. Self-Check Questions

**1.** A Spring Boot Deployment has 4 replicas, yet Prometheus scrapes `checkout.demo.svc:8081` once via ClusterIP. Does that prove all 4 replicas are healthy?

**Answer:** No. A single request through ClusterIP typically hits one chosen endpoint; `up=1` only proves scraping that load-balanced address succeeded. Configure discovery per Pod/endpoint and verify 4 separate targets.

**2.** The app uses HTTP port 8080 and `management.server.port=8081`. Which target port must Prometheus use?

**Answer:** Port 8081 with `metrics_path: /actuator/prometheus` unless base-path or other server settings changed.

**3.** How do `/actuator/metrics` and `/actuator/prometheus` differ?

**Answer:** `/actuator/metrics` serves diagnostic meter lookups; `/actuator/prometheus` outputs samples in Prometheus scrape format.

**4.** Why doesn't sharing `job="checkout"` across many targets cause series collisions?

**Answer:** Targets carry distinct labels—usually `instance`, plus optional `pod`/`namespace`. The `job` label groups instances performing the same role.

**5.** When a Pod is deleted from discovery, does its `up` series necessarily become 0?

**Answer:** No. The series can disappear/become stale. `up=0` applies to targets still tracked whose scrapes fail.

**6.** In a ServiceMonitor, which field must `port: metrics` match?

**Answer:** `Service.spec.ports[].name`. In a PodMonitor, `port: management` matches the container port name.

**7.** Prometheus does not pick up a ServiceMonitor even though the Service and Pods are running. What do you check?

**Answer:** Prometheus CR `serviceMonitorSelector`, `serviceMonitorNamespaceSelector`, ServiceMonitor labels, namespace, RBAC, and Operator settings.

**8.** When summing request rates across JVMs, what is the proper Counter processing order?

**Answer:** `rate` per series first, then `sum by(service)` or desired grouping. Avoid summing Counters before applying `rate`.

**9.** How do `count(up)` and `sum(up)` differ?

**Answer:** `count` counts present `up` series including zeros; `sum` adds the 0/1 values, reflecting how many targets scraped successfully among those series.

**10.** A dashboard filtering on `pod="checkout-xyz"` suddenly shows No data after a rollout. What likely happened?

**Answer:** The old Pod was replaced by a new Pod with a different label; query by service/namespace or select the active Pod instead of mistaking a vanished Pod for a scrape failure.

## 17. Per-Instance Spring Boot Deployment Checklist

- [ ] Each JVM/Pod exposes its own `/actuator/prometheus`; Actuator and the compatible Micrometer Prometheus registry are installed.
- [ ] The endpoint is deliberately exposed; management port/base-path verified via the actual URL.
- [ ] Scrape port and path are reachable from the **Prometheus network**, not just from a local browser.
- [ ] Target discovery yields **one endpoint per instance**, not a single shared load balancer.
- [ ] `job` and `instance` clearly separate sources; replicas are not forced onto identical label sets.
- [ ] For file SD, inventory updates completely and writes atomically/safely.
- [ ] For Docker Compose, container DNS/addresses match the network context.
- [ ] For ServiceMonitor, Monitor labels match the Prometheus CR, Service labels match, and `endpoints[].port` matches the Service port name.
- [ ] For PodMonitor, Pod labels match and `podMetricsEndpoints[].port` matches the container port name.
- [ ] For native Kubernetes SD, RBAC, role, namespace, relabeling, and management port are configured.
- [ ] Pods are not accidentally scraped twice across multiple jobs/Monitors.
- [ ] Checked the Targets page or `/api/v1/targets?state=any`: expected target count, `scrapeUrl`, and labels confirmed.
- [ ] Tested `up=1`, `up=0`, and vanished targets with dedicated runbooks for each case.
- [ ] PromQL applies `rate` before aggregating counters, retaining both service and instance perspectives.
- [ ] Actuator management endpoints are protected via appropriate network controls, TLS, and auth.
- [ ] HTTP metric cardinality and replica multiplier effects are controlled; monitored ingest, TSDB series, and query costs.
- [ ] Dashboards and alerts do not hardcode old Pod names across scaling/rollouts.

## References

- [Spring Boot — Metrics and Prometheus](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Micrometer, registry, `/actuator/prometheus`, and meter names.
- [Spring Boot — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, endpoint access, and management security.
- [Spring Boot — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html): `management.server.port`, base-path, and context path.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `static_configs`, `file_sd_configs`, `kubernetes_sd_configs`, relabeling, and labels.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vectors, staleness, and lookback.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): choosing Counter/Gauge/Histogram and instrumenting application metrics.
- [Prometheus — Naming](https://prometheus.io/docs/practices/naming/): labels, units, and cardinality.
- [Prometheus Operator — Getting Started](https://prometheus-operator.dev/docs/developer/getting-started/): `ServiceMonitor`, `PodMonitor`, and how Prometheus selects monitors.
- [Prometheus Operator — API Reference](https://prometheus-operator.dev/docs/api-reference/api/): selectors, ports, and custom resource fields.
- [Kubernetes — Services and EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/service/): Service selectors and endpoint discovery.
