# Configuring Scrape, Service Discovery, and remote_write in Agent

## 1. Context: Distributed Collection, Centralized Querying

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects metrics by scraping, labels time series, supports service discovery and relabeling, stores data in TSDB, computes PromQL, runs recording/alerting rules, and feeds Grafana. However, when operating hundreds of Kubernetes clusters, network zones, or branch offices, not every collection site needs **local queryable storage and local rule evaluation**.

**Prometheus Agent mode** runs the same Prometheus binary optimized for one specific task:

> **Discover targets, actively pull/scrape them, and forward data via Remote Write to a receiving backend; querying and alerting are handled centrally or by another evaluation system.**

Three configurations determine Agent success:

1. `scrape_configs`: **what metrics to collect, from where, at what interval, and with what security**.
2. **Service discovery (SD) + `relabel_configs`**: **dynamically discover and select targets** to scrape, identifying them accurately as IPs/Pods change.
3. `remote_write` + `write_relabel_configs` + `queue_config`: **ship samples to remote storage**, drop unneeded outbound data, and handle latency, retries, and WAL backlog.

This lesson guides you through configuring the **entire path**, from exporter to queryable data at the backend, covering static/DNS/file/Kubernetes SD, validation with `promtool`, safe labs, security, monitoring, sizing, and runbooks.

### What Should Learners Be Able to Do Afterward?

- Write a minimal `agent.yml`, run `prometheus --agent`, and keep the WAL path clean.
- Declare `static_configs`, `dns_sd_configs`, `file_sd_configs`, and `kubernetes_sd_configs` with the required fields.
- Distinguish **target relabel**, **metric relabel**, and **write relabel** by their impact on network, WAL, and remote backend.
- Design `external_labels` without mixing cluster/tenant data or accidentally doubling samples in HA.
- Configure Remote Write endpoints, TLS/tokens, queue shards/batches/capacity, and understand WAL limits.
- Verify **target discovered → scrape succeeded → enqueued/sent → remote query sees data**.
- Detect and resolve RBAC, relabeling, 429 quota, queue lag, missing metrics, and duplicate series issues.

> **Operational scope:** Endpoints and names in examples represent hypothetical lab environments and contain no real credentials. Startup/reload commands or deployment edits must only be executed in authorized environments, never on live production Prometheus instances.

## 2. How Does Agent Differ from Full Prometheus Server?

| Capability | Prometheus server mode | Prometheus Agent mode |
| --- | --- | --- |
| Scrape targets over HTTP | Yes | **Yes** |
| Static/DNS/file/Kubernetes SD | Yes | **Yes** |
| `relabel_configs` and `metric_relabel_configs` | Yes | **Yes** |
| `remote_write` to one/multiple endpoints | Yes | **Yes** |
| Local query `/api/v1/query` | Yes | **No** |
| Local recording rules/PromQL evaluation | Yes | **No** |
| Local alerting rules and sending to Alertmanager | Yes | **No** |
| Local TSDB blocks for retention/querying | Yes | **No** |
| WAL for forwarding and short-term recovery | Yes, part of TSDB | **Yes, Agent-specific WAL** |
| Web UI viewing targets, discovery, config | Yes | **Yes**, with querying disabled |
| Handles long-term retention itself | Bounded by local storage | **No**; backend dictates retention |
| Point Grafana to query **local Agent** | Yes if in server mode | **No**; Grafana queries remote backend |

**Do not interpret "Agent has no local storage" as using no disk.** The Agent does not store compacted TSDB blocks for queries, yet still requires a persistent **WAL** to buffer and recover unsent data.

### What the Agent Does Not Do for the Backend

The Agent does not handle SLO queries, recording rules, alerting rules, or long-term retention. If the central team needs `sum by(service)(rate(http_requests_total[5m]))`, a query-capable backend/ruler must execute it; **the Agent does not precompute that expression**.

## 3. Scrape and Remote Write Flow Architecture

```mermaid
flowchart LR
    E["Application / Exporter<br/>/metrics"] --> S["Agent scrape manager"]
    D["Static / DNS / file / Kubernetes SD"] --> T["Target relabeling<br/>keep/drop, labels"]
    T --> S
    S --> M["Metric relabeling<br/>filter samples"]
    M --> W["Agent WAL<br/>temporary durable buffer"]
    W --> Q["Remote-write queue<br/>shards / batches / retry"]
    Q --> WR["Remote Write HTTP API"]
    WR --> B["Remote backend<br/>TSDB / ingestion"]
    B --> G["Grafana query"]
    B --> R["Remote ruler / alerts"]
```

Operationally there are **two network directions**:

1. **Pull into Agent:** the Agent opens HTTP/HTTPS connections to exporters or uses the Kubernetes API for discovery.
2. **Push out to backend:** the Agent opens HTTPS connections to the Remote Write receiver.

Prometheus **does not switch exporters to push-scraping** just because Agent mode is enabled. Exporters still expose `/metrics` and the Agent still actively pulls from them.

### Three Hops to Verify Separately

| Hop | Check | Does NOT imply |
| --- | --- | --- |
| SD → target | Discovered/active targets, labels, target URL | Scrape succeeded |
| Target → WAL | `up`, scrape health, post-relabel samples | Remote backend received everything |
| WAL → remote backend | Remote queue, sent/failed/dropped, remote query | Data immediately queryable on every frontend |

**A system can have targets UP on the Agent while remote data lags** due to queue backlog, expired tokens, receiver 429s, or backend indexing lag.

## 4. Running Agent with Current Flags and Separating the WAL Path

Current Prometheus docs use **`--agent`** instead of the `--enable-feature=agent` feature-flag syntax from older 2.x versions.

Example running a **lab Agent on a host with the Prometheus binary**:

```bash
prometheus \
  --agent \
  --config.file=./agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
```

Explanation:

- `--agent`: selects **Agent mode** at startup.
- `--config.file`: YAML file containing `global`, `scrape_configs`, and `remote_write`.
- `--storage.agent.path`: directory for **Agent WAL/state**, **not** the server TSDB path.
- `--web.listen-address`: web management address; loopback example avoids exposing to public networks.

**Never use `--storage.tsdb.path` to set the Agent WAL path.** That is a **server mode** storage flag.

### HTTP Port: Do Not Guess

The Prometheus Agent mode page describes the web UI on **port 9095**, while some `--web.listen-address` lines in general CLI docs show a default of **9090**. Because defaults can differ by mode/version, **always set an explicit listen address/port** in deployments and test the exact endpoint of the running process.

### About Agent Flags in Older Versions

Early Agent releases used `--enable-feature=agent`. **Never mix old flags with current releases from memory**: use `prometheus --version` and `prometheus --help` in the installed environment to select supported syntax.

## 5. Agent WAL: Temporary Durable Buffer, Not Long-Term Retention

Agent has its own WAL to tolerate remote send interruptions. Per Prometheus Agent documentation:

- After successful delivery, old data can be progressively removed via truncation.
- When the receiver cannot accept data, the Agent buffers it temporarily in the WAL within config/disk limits.
- It does not build compacted TSDB blocks for local querying, reducing resources compared to full server mode.
- **There is no guarantee of retaining remote samples indefinitely** if the receiver is down for extended periods.

Agent flags listed in current CLI docs:

| Flag | Current reference value | Meaning |
| --- | --- | --- |
| `--storage.agent.path` | `data-agent/` | Agent WAL/state directory |
| `--storage.agent.wal-compression` | `true` | WAL compression |
| `--storage.agent.retention.min-time` | `5m` | Minimum age tied to truncation conditions |
| `--storage.agent.retention.max-time` | `4h` | Maximum age before forced deletion during a truncation cycle |
| `--storage.agent.no-lockfile` | `false` | Data directory locking mechanism |

**Be careful about "2 hours" and "4 hours":** The Agent overview page still describes roughly a **2-hour** buffer; in current CLI docs, published min/max defaults are **5 minutes / 4 hours**. These are **version-specific WAL limits and execution schedules**, not a promise that every unsent sample is protected for exactly 4 hours. Truncation, checkpoints, ingest rate, volume capacity, and age/drop policies can still cause data gaps.

### Protecting the WAL Path

1. Provision a volume large enough for WAL based on ingest rate and outage budget.
2. Monitor free disk, WAL growth, and remote queue lag.
3. Avoid temporary filesystems easily lost when a Pod/host is replaced.
4. Never run `rm -rf agent-data/wal` to fix queue lag.
5. Never copy Agent WAL data into a server's `--storage.tsdb.path` expecting compatible conversion.
6. If zero data loss is mandatory even during long outages, design a pipeline/receiver with proper durability and replay—Agent mode alone does not provide that SLA.

## 6. A Minimal, Self-Contained `agent.yml`

Lab example with two exporters serving metrics on port 8080 and one Remote-Write-compatible receiver:

```yaml
# agent.yml — example; replace hostnames/credentials per lab environment.
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: lab-hcm
    environment: staging
    agent_replica: agent-a

scrape_configs:
  - job_name: api-static
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080
        labels:
          service: orders
          team: platform

  - job_name: agent-self
    scrape_interval: 30s
    static_configs:
      - targets:
          - 127.0.0.1:9095

remote_write:
  - name: metrics-central
    url: https://remote-write.example.internal/api/v1/push
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    queue_config:
      min_shards: 1
      max_shards: 16
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
```

**This is an illustrative config and cannot run without real exporters, DNS/receiver, and secret.** The token file must be mounted from a secret manager with proper read permissions, never committed to Git, and never printed in logs/tickets.

### Placement of Key Fields

| Setting | Which level? | Purpose |
| --- | --- | --- |
| `global.scrape_interval` | `global` | Default scrape cycle |
| `global.external_labels` | `global` | External labels added when sending remotely |
| `job_name` | Each `scrape_configs` element | Logical job name |
| `static_configs` | `scrape_configs[]` | Fixed target list |
| `queue_config` | `remote_write[]` | Concurrency, batching, and buffer per destination |
| `authorization` | `remote_write[]` | Provides bearer credentials when sending |
| `remote_timeout` | `remote_write[]` | Request send timeout (not inside `queue_config`) |

### To Actually Run in the Lab

Beyond YAML, ensure network names resolve **from the Agent host/container**, the receiver supports Remote Write, credentials are valid, and the WAL path is writable. A YAML file **passing syntax checks does not prove the pipeline works**.

## 7. Understanding `scrape_configs` Before Adding Discovery

An Agent job shares the same structure as Prometheus server:

```yaml
scrape_configs:
  - job_name: api-app
    scrape_interval: 15s
    scrape_timeout: 8s
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - spring-api:8080
```

**Field meanings:**

- `job_name`: default `job` label; must be unique and stable within the Agent.
- `scrape_interval`: interval between scrapes.
- `scrape_timeout`: timeout for a single scrape, **must not exceed scrape interval**.
- `metrics_path`: metrics endpoint path, e.g., Spring Boot Actuator if exposed.
- `scheme`: `http` or `https`; HTTPS requires an appropriate TLS CA/trust if it is a private service.
- `static_configs.targets`: endpoints the Agent can actually connect to from its network.

### A Common Mistake

```yaml
scrape_interval: 15s
scrape_timeout: 30s  # INVALID: timeout exceeds interval
```

If `promtool check config --agent` rejects the file, do not force startup hoping the Agent figures it out. Fix per Prometheus rules.

### Metrics Path Is Not the Remote Write URL

`/metrics` or `/actuator/prometheus` belongs to the **exporter/scrape source**; `/api/v1/push` (on some backends) belongs to the **remote write ingestion API**. Never set Remote Write `url` to the Grafana UI address or an application's metrics endpoint.

## 8. Static Discovery: Suited for Few, Stable Targets

```yaml
scrape_configs:
  - job_name: linux-nodes
    scrape_interval: 30s
    static_configs:
      - targets:
          - node-1.internal:9100
          - node-2.internal:9100
        labels:
          env: staging
          component: os
```

This is a Node Exporter example, assuming each host exposes HTTP `:9100/metrics` and network ACLs allow Agent access.

**Pros:** easy to control, no service discovery API required. **Cons:** requires config updates when hosts/endpoints change, easy to leave stale targets or reused IPs behind.

### When Using Hardcoded IPs

By default `instance` usually comes from `__address__` after target relabeling. If a host changes IP, the same service can appear as a brand-new time series at the remote backend. To keep stable identities, use an **explicit label strategy** without accidentally merging two distinct replicas into the same labelset.

## 9. DNS Service Discovery: Not a Healthcheck

The Agent supports `dns_sd_configs` just like server mode.

```yaml
scrape_configs:
  - job_name: dns-api
    dns_sd_configs:
      - names:
          - api-headless.apps.svc.cluster.local
        type: A
        port: 8080
    metrics_path: /metrics
    scrape_interval: 15s
```

With `type: A`, Prometheus resolves IPv4 addresses from the declared DNS record; `port: 8080` is appended to target addresses. Depending on the setup, `SRV` or `AAAA` may be used with their respective port semantics.

### Misconceptions to Avoid

- DNS only **finds addresses**; it does not prove the exporter returns HTTP 200.
- If a record returns multiple IPs, the Agent scrapes multiple endpoints. Check actual series count at the remote backend.
- A Kubernetes headless service can return Pod IPs; as Pods churn, targets are added/removed.
- DNS caching/TTL, broken resolvers, and network policies can introduce discovery lag.
- Never assume one hostname keeps one fixed IP for the lifetime of a deployment.

**Verification workflow:** check the Agent's UI/Status → Service Discovery and Targets, then cross-check `up{job="dns-api"}` at the **remote query backend**—do not run PromQL on the Agent.

## 10. File-Based SD: Updating Target Lists Without Rewriting Jobs

`file_sd_configs` lets the Agent watch YAML/JSON files for target groups:

```yaml
# Excerpt from agent.yml
scrape_configs:
  - job_name: file-apps
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/apps-*.yml
        refresh_interval: 1m
    scrape_interval: 30s
```

A file matching that pattern can contain:

```yaml
# /etc/prometheus/targets/apps-team-a.yml
- targets:
    - api-a.internal:8080
    - api-b.internal:8080
  labels:
    team: a
    service: catalog

- targets:
    - worker-c.internal:9090
  labels:
    team: a
    service: worker
```

**These two YAML blocks represent two distinct logical files**; do not merge them into a single YAML file. The lesson only illustrates content and does not create real target files in the workspace.

### Update Behavior

Prometheus file SD monitors changes via file/directory watches with a fallback refresh. A validly updated target file can be reloaded **without reloading the entire `agent.yml`**.

- Use **atomic write/rename** when a controller updates target files.
- Check file permissions and mount paths inside containers.
- Avoid writing partial files that produce invalid YAML; the previous target group data may be kept until the file becomes valid.
- Do not place thousands of unrelated files inside the file SD directory, wasting watchers.
- `file_sd` fits third-party-generated inventories when no dedicated SD integration exists.

## 11. Kubernetes SD: Choose Scope and RBAC Before Discovering Pods

An Agent running in Kubernetes can use `kubernetes_sd_configs` to watch the API server:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - apps
```

`role: pod` discovers each Pod and appropriate container ports, providing **meta labels** such as:

```text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_phase
__meta_kubernetes_pod_container_port_name
__meta_kubernetes_pod_annotation_prometheus_io_scrape
__meta_kubernetes_pod_label_app
```

**`__meta_*` labels exist only during target relabeling.** To preserve namespace/Pod/app info in metrics at the remote backend, copy them into normal labels like `namespace`, `pod`, and `app`.

### Least-Privilege RBAC

With discovery scoped to namespace `apps` and `role: pod`, the Agent ServiceAccount needs **list/watch Pods** permissions in that namespace. Never grant `cluster-admin` just to scrape metrics.

Example Kubernetes resources in a **test environment with namespaces `apps` and `monitoring`**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-agent
  namespace: monitoring
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-agent-discover-pods
  namespace: apps
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-agent-discover-pods
  namespace: apps
subjects:
  - kind: ServiceAccount
    name: prometheus-agent
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-agent-discover-pods
  apiGroup: rbac.authorization.k8s.io
```

When an Agent uses an in-cluster ServiceAccount, the Kubernetes client can use the default mounted token/CA for discovery. If the cluster disables token automounting, use an approved identity provider/mount per policy.

**Do not assume RBAC alone guarantees scrape success:** besides API permissions, the Agent needs **network access from the Agent Pod to the application Pod's metrics port**, and the exporter must return valid data.

## 12. Kubernetes Pod Annotations and Relabeling to Pick the Right Endpoints

A common deployment convention uses Pod annotations:

```yaml
# Excerpt of pod metadata + container port; not a complete Pod manifest.
metadata:
  annotations:
    prometheus.io/scrape: "true"
spec:
  containers:
    - name: api
      image: example.invalid/your-api:PINNED_TAG
      ports:
        - name: metrics
          containerPort: 8080
```

Agent discovery and relabel configuration:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    scrape_interval: 15s
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["apps"]
    relabel_configs:
      # Keep only Pods requesting scraping.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"

      # Avoid scraping Pods not Running; other policies may apply per lifecycle.
      - source_labels: [__meta_kubernetes_pod_phase]
        action: keep
        regex: Running

      # Select only the container port named metrics.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
```

**Explicit assumption:** metrics live on the **container port named `metrics`**, at path `/metrics`, over HTTP without internal auth. For Spring Boot Actuator at `/actuator/prometheus`, set `metrics_path` accordingly or relabel `__metrics_path__` from valid metadata. If a container declares no port named `metrics`, the target is dropped—by policy design, not an Agent bug.

### Never Copy All Pod Labels into Metrics

A Pod can carry continuously changing labels like deployment hashes, rollout IDs, or dynamic annotations. Copying all labels explodes series count and remote ingestion cost, and can even leak internal data. Keep only labels with a **stable contract**: `cluster`, `namespace`, `service`, `pod` if needed, `team`, `environment`.

## 13. Order of the Three Relabeling Layers: Target, Metric, and Remote Write

```mermaid
flowchart TD
    SD["Service discovery creates candidate targets<br/>__meta_* / __address__"] --> TR["relabel_configs<br/>target keep/drop/rename"]
    TR --> SC["HTTP scrape /metrics"]
    SC --> MR["metric_relabel_configs<br/>drop/keep individual metrics"]
    MR --> WAL["Agent WAL append<br/>sample accepted"]
    WAL --> EL["external_labels<br/>on remote transmission"]
    EL --> WR["write_relabel_configs<br/>filter samples per destination"]
    WR --> RQ["remote_write queue / receiver"]
```

| Config block | When applied? | What can it do? | Consequence |
| --- | --- | --- | --- |
| `relabel_configs` | Before scrape, on **target labels** | Drop entire targets, change `__address__`/job, copy SD meta labels | Saves network scrape overhead too |
| `metric_relabel_configs` | After scrape, before ingest | Drop unneeded series/metrics | Dropped samples are not written to Agent WAL |
| `write_relabel_configs` | After ingest, before remote send per **destination** | Reduce outbound traffic, route metrics by labels | Agent still had to scrape/ingest those metrics |

**Critical warning:** `metric_relabel_configs` does not apply to autogenerated time series like `up`. To drop an entire target, use target relabeling; to exclude `process_*` metrics only from a remote backend, use write relabeling while still keeping `up` and source scrape health monitored.

## 14. Target Relabel Example: Keep Targets by Team and Port

```yaml
scrape_configs:
  - job_name: prod-nodes
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["apps"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_team]
        regex: platform
        action: keep
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Effect: the Agent only scrapes targets belonging to team `platform` per policy. **This is not a remote write filter**; other targets are not scraped and will not produce `up` for this job.

### Why Place `keep` Before Label Mapping?

Early `keep` conditions reduce work for subsequent steps and improve policy readability. However, the ordering of all relabel steps affects the output; for example, a `replace` mutating a label before a `keep` check can drop targets unexpectedly. Test in staging or run `promtool check service-discovery`.

## 15. Metric Relabel Example: Truly Reducing WAL Cardinality

Suppose an exporter exposes non-essential dynamic metrics:

```text
http_requests_total{service="orders",route="/orders/123456"}
http_requests_total{service="orders",route="/orders/987654"}
```

Best practice is fixing instrumentation so `route` uses a **template**, e.g., `/orders/{id}`. For emergency mitigation, you can drop high-cardinality metrics prior to ingestion per contract:

```yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-1:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_request_id_total"
        action: drop
```

**This is just an example metric name; never add a rule dropping all of `http_requests_total` if it is an SLI needed for alerts.**

### Scope of Impact

Metric relabeling still runs **after scraping and parsing the response**, so it neither shrinks the exporter's response nor saves network bandwidth for that scrape. It reduces the number of samples appended to the Agent WAL and forwarded remotely. If response bodies are too huge, address the exporter/instrumentation or apply `sample_limit`/`body_size_limit`.

## 16. Write Relabel Example: Send Only Required Metrics to Backend A

```yaml
remote_write:
  - name: metrics-primary
    url: https://remote-primary.example.invalid/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "go_.*|process_.*"
```

This is an **illustrative filter**; do not copy blindly to production as it may drop metrics used for meta-monitoring.

**Consequence:** the Agent still scrapes and writes these metrics into the WAL; dropping affects **only the configured remote destination path**. If a destination B does not drop them, B still receives them per B's policy. Never treat write relabeling as a cure for WAL/disk overload from cardinality.

### External Labels Before Write Relabel

In Prometheus, `external_labels` are attached on outbound communication if the sample does not already carry that label; `write_relabel_configs` runs **after external labels**. Thus, you can filter on added `cluster`/`environment` labels. Still, avoid unintentionally overwriting a `cluster` label already emitted by an exporter and filtering blindly on it.

## 17. Choosing `external_labels` So Data Does Not Mix Across Clusters/Regions

An Agent in HCM and an Agent in Hanoi can scrape series with identical `job/instance` (e.g., identical private IPs). If shipped to a shared remote backend without distinguishing labels, two distinct streams can overwrite, collide, or be rejected by the backend for out-of-order samples.

```yaml
global:
  external_labels:
    cluster: prod-hcm
    region: ap-southeast-1
    environment: production
    agent_replica: agent-a
```

The illustrative `region` label must reflect **actual topology**, never copying `ap-southeast-1` blindly as fact. Across multiple Agents, the organization needs a standard cluster/tenant naming convention and owner.

### Which Identities Should Stay Stable?

| Label | Role | Notes |
| --- | --- | --- |
| `cluster` | Distinguish Kubernetes clusters | Must be consistent when scraping multiple clusters |
| `namespace` | Kubernetes namespace | Taken from SD meta label, matching real namespace |
| `service` | Logical application name | Avoid confusing instance/pod name with service |
| `instance` | A specific scrape target | Must avoid collisions |
| `agent_replica` | Distinguish HA senders | Use only if backend/dedup understands its semantics |
| `tenant` | Separate customer data | Must enforce auth/authorization at backend, not just labels |

**A `tenant="a"` label is not a security boundary.** Multi-tenancy requires tokens/headers and tenant enforcement at the receiver/backend; data ingested into the wrong tenant cannot be fixed via query labels.

## 18. Two `remote_write` Destinations: Different Policies per Need

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-central.example.invalid/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/central-token
    queue_config:
      max_shards: 32
      capacity: 10000
      max_samples_per_send: 2000

  - name: metrics-audit
    url: https://remote-audit.example.invalid/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/audit-token
    write_relabel_configs:
      # Forward only approved metrics to the audit store (illustrative).
      - source_labels: [__name__]
        regex: "audit_events_total|slo_requests_total"
        action: keep
    queue_config:
      max_shards: 8
      capacity: 6000
      max_samples_per_send: 1000
```

**Remote destinations have independent queues, retries, metrics, and SLOs.** One target can return 429 while the other succeeds; never sum `sum(samples_failed_total)` across both without labels and lose track of which system is impacted.

### Operational Consequence

Two `remote_write` entries do not form a **distributed transaction**: one receiver can accept data while the other builds backlog. Never promise both stores hold identical data at the exact same timestamp during a network partition.

## 19. Which Systems Actually Act as a Remote Write Receiver?

`remote_write.url` must point to an **ingestion endpoint supporting the Prometheus Remote Write protocol**:

- A metrics backend with a Remote Write receiver (e.g., Mimir-, Cortex-, or Thanos-Receive-compatible systems, or managed providers).
- Another Prometheus **server mode** instance, if HTTP ingestion is enabled per version/flag `--web.enable-remote-write-receiver` and scale/security limits are evaluated.
- A gateway/ingester documented by the vendor as accepting Remote Write.

**Standard Grafana UI is not a Remote Write receiver.** Grafana primarily queries data sources; never set `remote_write.url: http://grafana:3000` expecting it to ingest Prometheus samples.

### Easily Confused URLs

```text
GET  http://exporter:9100/metrics             # Scrape source
POST https://backend.example.invalid/...       # Remote Write receiver
GET  https://backend-query.example.invalid/... # Query API used by Grafana
```

Receiver URLs **are not always `/api/v1/push`**. Each vendor/tenant has a distinct hostname/path. Always use the exact URL documented by the provider.

## 20. Remote Write Protocol 1.0 and 2.0: Verifying Compatibility

Modern Prometheus supports selecting the protobuf message:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    # Common default; requires a Remote Write 1.0-compatible receiver.
    protobuf_message: prometheus.WriteRequest
```

When **both sender and receiver** support Remote Write 2.0 and have been tested:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    protobuf_message: io.prometheus.write.v2.Request
```

**These are mutually exclusive alternatives**; do not send all samples with both simultaneously to the same receiver without duplicate prevention.

| Aspect | RW 1.0 | RW 2.0 |
| --- | --- | --- |
| Protobuf | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Metadata/histograms/exemplars | Depends on config/compatibility | Newer message has richer native support |
| Receiver compatibility | Widely supported | Must verify exact version/provider |
| Body bytes and queue cost | Depends on samples/labels | May differ due to encoding/metadata |

**Changing `protobuf_message` is not simple tuning.** Smoke test receiver responses, histogram/exemplar correctness, and end-to-end remote queries.

## 21. Configuring Authentication, TLS, and Agent Permissions

```yaml
remote_write:
  - name: central-secure
    url: https://remote-write.example.invalid/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/rw-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-ca.pem
      server_name: remote-write.example.invalid
```

**Notes:**

1. Never place tokens directly in code samples, ConfigMaps, logs, dashboard annotations, or URL query parameters.
2. Mount from Kubernetes Secrets/secrets managers with appropriate filesystem permissions.
3. TLS must validate real hostnames/CAs; never use `insecure_skip_verify: true` as a production solution.
4. Tokens should hold permissions to **ingest only to the right tenant/scope**, never admin.
5. Secret rotation must account for how the Agent picks up updated credentials per version behavior or controlled rollout/reload.
6. Outbound network policies should restrict the Agent to permitted receivers, Kubernetes API/DNS, and target exporters.

### Protect the Web UI Too

The Agent web UI exposes **target URLs, service discovery metadata, and configs that may reveal infrastructure details**. Never expose port 9095 to the public Internet. Bind loopback in labs, or apply network policies/Ingress auth/TLS when remote administration is needed.

## 22. Queues: Shards, Batches, and Capacity with Reference Defaults

The Agent uses the same Remote Write queue manager as server mode. Defaults described in current Prometheus docs:

| `queue_config` parameter | Reference default | Controls |
| --- | ---: | --- |
| `min_shards` | `1` | Minimum number of shards |
| `max_shards` | `50` | Ceiling on concurrent send shards |
| `capacity` | `10000` | Buffer of **samples per shard** |
| `max_samples_per_send` | `2000` | Maximum samples per HTTP batch |
| `batch_send_deadline` | `5s` | Flush partially filled batch after deadline |
| `min_backoff` | `30ms` | Initial retry delay |
| `max_backoff` | `5s` | Backoff ceiling |
| `retry_on_http_429` | `false` | Retry HTTP 429 if enabled |

These values can differ by version and change over time; check `prometheus --help`/configuration reference before rollout.

### Sizing Relationships

Suppose:

```text
Samples needing remote write = 40,000/s
Batch 2,000 samples/request
Average request duration = 0.25s
=> one shard with full batches handles ~8,000 samples/s
=> needs at least 5 shards in a simple model
=> add 1.5× margin => try ~8 shards (ceil(5×1.5))
```

This is a **rough planning formula**, not the internal autoscaler algorithm; if the receiver returns 429s, adding shards may only make matters worse.

### Capacity-to-Batch Ratio

Prometheus typically suggests `capacity` at roughly **3–10× `max_samples_per_send`**. With batch=2000, capacity 10000 is 5×. Increasing both capacity and max shards **multiplies potential RAM slots**, without making WAL disk retention last longer.

## 23. Backpressure: What Happens When the Receiver Is Slow?

```mermaid
flowchart TD
  A["Agent scrapes 40k samples/s"] --> B["Agent WAL receives data"]
  B --> C["Shard queues / requests"]
  C --> D{"Receiver fast enough?"}
  D -->|Yes| E["Backlog stable / shrinking"]
  D -->|No| F["Queue full / WAL reader blocked"]
  F --> G["WAL backlog grows"]
  G --> H["Age limit / disk full / truncate -> data loss risk"]
```

If the receiver only handles 30,000 samples/s while the Agent continuously feeds 40,000/s:

\[
R_{\mathrm{backlog}}=40000-30000=10000\ \mathrm{samples/s}.
\]

After one hour, assuming no prior drops:

\[
B=10000\times3600=36\,000\,000\ \mathrm{samples}.
\]

**Do not raise `capacity` to 36 million assuming that gives 1 hour of durability.** RAM queues cause memory pressure; real recovery depends on the WAL, truncation/retention, disk, receiver, and old-data policies.

## 24. Two Agent Replicas: HA Does Not Automatically Fix Duplicate Scrapes

```text
Agent A (cluster=prod, agent_replica=a) -> scrapes api-1
Agent B (cluster=prod, agent_replica=b) -> scrapes api-1
                         |
                         v
                 same remote backend
```

If both Agents scrape the **same target**, two data streams result:

- With identical labelsets/identities and skewed timestamps, the backend may hit duplicate/series conflicts per policy.
- With distinct `agent_replica` labels, the backend stores **two series** requiring HA dedup on the query/ingest path.
- Some backends support an HA tracker/replica labels, yet **do not enable it automatically** just by seeing two agents.

### Distinguishing HA from Horizontal Sharding

| Topology | Benefit | Responsibility |
| --- | --- | --- |
| **Two HA Agents** scraping same targets | Survives losing one Agent | Dedup, 2× cost, label identity |
| **Two Agents partitioning targets** | Lowers load per Agent | Stable target partitioning without gaps |
| **HA + sharding** | Splits load and provides redundancy | Complex topology, ownership, and failover |

**Do not scale Deployment replicas like an application web autoscaler** assuming metrics stay accurate. Design **shard partitioning and HA replica labels** before scaling Agents.

## 25. Splitting Targets with `hashmod` on a Stable Key

Illustrative way to **split targets into 2 groups** using target relabeling:

```yaml
scrape_configs:
  - job_name: partitioned-apps
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["apps"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep

      - source_labels: [job, __address__]
        separator: ";"
        modulus: 2
        target_label: __tmp_shard
        action: hashmod

      # Agent belonging to partition 0.
      - source_labels: [__tmp_shard]
        regex: "0"
        action: keep
```

**Agent partition 1** uses the **same source labels/modulus** with `regex: "1"` in the final step. Verify target lists on both and ensure:

- Each target belongs to exactly **one** partition in a non-HA setup.
- Increasing partitions from 2 to 3 causes `hashmod` to reshuffle most targets, creating churn/discontinuity.
- `job + __address__` changes when a Pod IP changes; rebalancing on IP change is normal here, though a more stable key may be needed depending on goals.
- Never leave both Agents using `regex: "0"` and call it sharding.

**`hashmod` splits targets before scraping**, not series by label during remote write. For large-scale sharding/HA, evaluate Operator tooling with dedicated shard planners.

## 26. Kubernetes Deployment Skeleton: Agent and PersistentVolume

**Abbreviated** example for an Agent in namespace `monitoring`. Requires ConfigMap `agent-config` holding `agent.yml`, Secret `rw-credentials` holding `remote-write-token`, and PVC `agent-wal-pvc` created in the lab environment.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus-agent
  namespace: monitoring
spec:
  replicas: 1
  # With a single-writer PVC and no HA, prevent two Pods sharing the WAL.
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: prometheus-agent
  template:
    metadata:
      labels:
        app: prometheus-agent
    spec:
      serviceAccountName: prometheus-agent
      containers:
        - name: prometheus
          image: prom/prometheus:YOUR_PINNED_VERSION
          args:
            - --agent
            - --config.file=/etc/prometheus/agent.yml
            - --storage.agent.path=/prometheus-agent
            - --web.listen-address=0.0.0.0:9095
          ports:
            - name: web
              containerPort: 9095
          startupProbe:
            httpGet:
              path: /-/ready
              port: web
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /-/healthy
              port: web
            periodSeconds: 10
            timeoutSeconds: 3
          readinessProbe:
            httpGet:
              path: /-/ready
              port: web
            periodSeconds: 5
            timeoutSeconds: 3
          volumeMounts:
            - name: agent-config
              mountPath: /etc/prometheus
              readOnly: true
            - name: agent-wal
              mountPath: /prometheus-agent
            - name: rw-credentials
              mountPath: /etc/prometheus/secrets
              readOnly: true
      volumes:
        - name: agent-config
          configMap:
            name: agent-config
        - name: agent-wal
          persistentVolumeClaim:
            claimName: agent-wal-pvc
        - name: rw-credentials
          secret:
            secretName: rw-credentials
```

### Why Is This a Skeleton, Not a Production Manifest?

1. Missing `resources.requests/limits`, `securityContext`, network policies, `PodDisruptionBudget`, pod placement, and appropriate PVC/StorageClass.
2. `YOUR_PINNED_VERSION` must be replaced with a tested tag/digest; never use unpinned images in production.
3. `Recreate` with one replica avoids WAL contention yet incurs a **scrape downtime gap during rollouts**.
4. HA/zero-downtime requires multiple Agents with **separate** WALs, target partitioning/dedup, and clear rollout policies.
5. ConfigMap reload and token mounting must be verified against Operator/controller mechanics rather than expecting Pods to auto-reload everything.
6. Binding `0.0.0.0` inside the Pod requires a **NetworkPolicy** restricting access to web management.

**An Agent running in a Pod is not automatically granted access to read all namespaces.** The RBAC in section 11 only allows watching Pods in `apps`; SD across additional namespaces requires corresponding RBAC.

## 27. Prometheus Operator Has a Dedicated `PrometheusAgent` CRD

When using Prometheus Operator, instead of manually managing `prometheus --agent` and ConfigMaps, you can use the **`PrometheusAgent` Custom Resource** if supported by your deployed Operator version.

Illustrative example of **selectors**, not a full CRD:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      team: platform
  podMonitorSelector:
    matchLabels:
      team: platform
  scrapeConfigSelector:
    matchLabels:
      monitoring: agents
```

The `ServiceMonitor`, `PodMonitor`, and `ScrapeConfig` CRDs are compiled by the Operator into scrape configs. Never equate the **`PrometheusAgent` CRD** with a `Prometheus` CRD plus flags without reading version/Operator docs.

### Relationship to This Lesson

| Core Agent concept | Conceptual Operator equivalent |
| --- | --- |
| `scrape_configs` | `ServiceMonitor` / `PodMonitor` / `ScrapeConfig` |
| Service discovery | Operator generates jobs and SD configs |
| Remote write | `remoteWrite` config on `PrometheusAgent` spec |
| Agent storage | WAL volume/retention on the Agent resource |
| Labels/relabeling | CRD relabelings, external labels, selectors |

**Never copy a `scrape_configs` snippet directly into `PrometheusAgent.spec`**: CRD schemas differ from raw Prometheus YAML. Check Operator docs, CRD schemas, and generated configs for your exact version.

## 28. Validating Mode-Specific Configuration with `promtool`

Promtool provides the **`--agent`** option for validation:

```bash
promtool check config --agent ./agent.yml
```

This is much more important than plain `promtool check config` when validating configs **for Agent mode**. You can also check syntax/flag versions:

```bash
prometheus --version
prometheus --help
promtool check config --help
```

### Do Not Confuse with Runtime Tests

`promtool check config --agent` proves the file is valid at the config/schema level; it does not prove:

- The Kubernetes API token has permission to watch Pods.
- The Agent has DNS/network access to exporters.
- Remote Write credentials are still valid.
- The receiver has the right path/protobuf/tenant.
- Real data has reached the remote backend and is queryable.

**A valid config is only step one.** You must observe actual discovery/scrapes and the remote backend.

## 29. Testing Service Discovery and Relabeling Before Rollout

Promtool provides the command:

```bash
promtool check service-discovery ./agent.yml kubernetes-pods
```

This is helpful for inspecting targets and relabel outputs in an environment with proper API/network access. For `file_sd`, check:

```bash
promtool check service-discovery ./agent.yml file-apps
```

### What to Cross-Check

- Total **discovered candidates** vs. targets remaining after relabeling.
- `__address__`, `__scheme__`, and `__metrics_path__` after relabeling.
- Are output labels `job`, `instance`, `namespace`, `pod`, and `service` stable?
- Why were targets dropped—wrong annotation, wrong port name, Pod phase not Running?
- Does the target belong to **the right Agent shard/namespace**, or is it being double-scraped?

**Never run `service-discovery` checks against unauthorized clusters**, because it calls the API server and reads Pod metadata even without mutating resources. For file SD, file paths must be mounted in the environment executing the command.

## 30. Observing Agent Health: Disabled Query API Does Not Mean Process Dead

The Agent web interface offers useful inspection endpoints:

```bash
# Read-only requests against the configured lab loopback address.
curl -i 'http://127.0.0.1:9095/-/healthy'
curl -i 'http://127.0.0.1:9095/-/ready'
curl -fsS 'http://127.0.0.1:9095/metrics'
curl -fsS 'http://127.0.0.1:9095/api/v1/targets'
```

These **read-only** endpoints help evaluate the process, target discovery/scraping, and self-metrics. The Agent overview confirms the Agent web UI still shows configuration, targets, and service discovery, yet **has no query capability**.

### A Request Not to Use for Testing Agent

```bash
# Not a passing test for Agent:
curl -G 'http://127.0.0.1:9095/api/v1/query' \
  --data-urlencode 'query=up'
```

The PromQL endpoint is disabled in Agent mode; **never conclude the Agent is broken because you cannot query `up` locally**. To query `up{job="api-static"}`, call the **backend** receiving Remote Write.

### Health/Readiness Does Not Verify the Receiver

`/-/healthy=200` or `/-/ready=200` indicates the web server/process is in a healthy state; they do not confirm **all targets scrape cleanly** or **all remote destinations ACK**. Monitor queues and remote queries end-to-end.

## 31. From `/api/v1/targets` to Live Backend Data

A verification chain:

```text
(1) Agent UI / Service Discovery
    -> target api-1:8080 appears

(2) Agent Targets endpoint
    -> target active, last scrape healthy

(3) Agent /metrics
    -> scrape/remote-write counters rise appropriately

(4) Receiver ingest metrics / HTTP status
    -> requests accepted, no sustained 401/429/5xx

(5) Remote PromQL query
    -> up{job="api-static",cluster="lab-hcm"} has fresh samples
```

### PromQL Examples to Run on a Queryable System

```promql
up{job="api-static",cluster="lab-hcm"}

scrape_duration_seconds{job="api-static",cluster="lab-hcm"}

scrape_samples_post_metric_relabeling{job="api-static",cluster="lab-hcm"}
```

If data is missing, check every hop: discovery, scrape, metric relabel, WAL, write relabel, queue, receiver, tenant, and backend query visibility. **Do not jump to debugging Grafana panels before verifying raw PromQL at the backend.**

## 32. Self-Metrics to Monitor When Agent Cannot Query Locally

The Agent exposes `/metrics` covering scraping, service discovery, Remote Write, and runtime metrics (version-dependent). **To run PromQL against self-metrics, you need a queryable system scraping the Agent or the Agent self-scraping `agent-self` and shipping them successfully to the backend.**

| Metric / metric group | Question |
| --- | --- |
| `prometheus_target_interval_length_seconds` | Are actual scrape intervals falling behind? |
| `prometheus_target_scrapes_exceeded_sample_limit_total` | Are targets exceeding sample limits? |
| `prometheus_sd_discovered_targets` | How many targets come from SD, per implementation/version? |
| `prometheus_remote_storage_samples_pending` | How many samples are waiting in queues? |
| `prometheus_remote_storage_samples_total` | Rate of samples recorded as sent by the sender? |
| `prometheus_remote_storage_samples_retried_total` | Are requests/samples retrying heavily? |
| `prometheus_remote_storage_samples_failed_total` | Are any sends failing non-recoverably? |
| `prometheus_remote_storage_samples_dropped_total` | Are any samples dropped by policy/age? |
| `prometheus_remote_storage_shards` | How many send workers are running? |
| `prometheus_remote_storage_shards_desired` | How many shards does the autoscaler want? |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Latest enqueued timestamp? |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Latest sent timestamp? |
| `process_resident_memory_bytes` | Agent process RSS, RAM pressure? |
| Container/PVC/host disk metrics | Does the Agent WAL volume have free space? |

**Metrics can be renamed, change labels, or be absent depending on version.** Inspect real `/metrics` before building dashboards. An empty query may mean the metric is not exposed, not necessarily 0.

### Where to Run the PromQL Below

All queries in the following sections must run on the **remote query backend** or an **independent Prometheus monitoring the Agent**. Never send them to the Agent's `/api/v1/query`.

## 33. Monitoring Remote Write Lag and Backlog

```promql
# Queue depth per destination.
prometheus_remote_storage_samples_pending

# Current and desired shards.
prometheus_remote_storage_shards
prometheus_remote_storage_shards_desired
prometheus_remote_storage_shards_max

# Rate of float samples sent.
rate(prometheus_remote_storage_samples_total[5m])

# Send failures over 15 minutes.
increase(prometheus_remote_storage_samples_failed_total[15m])
increase(prometheus_remote_storage_samples_retried_total[15m])

# Dropped by policy.
sum by (remote_name, reason) (
  increase(prometheus_remote_storage_samples_dropped_total[15m])
)
```

### Interpreting Lag Correctly

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds

time() - prometheus_remote_storage_queue_highest_timestamp_seconds
```

**Warning:** gauges can equal 0 before any samples are sent; `time()-0` produces a huge nonsensical second count. If the WAL reader stalls, both enqueue timestamp and sent timestamp can freeze, keeping the difference between them near 0. Compare against **`time()`**, last scrape, source cadence, and error counters.

### When Agent `remote_write` Dies, Agent Self-Monitoring Can Vanish Too

An Agent self-scraping `/metrics` and shipping over the exact Remote Write destination that failed will not give the backend **new metrics** during the outage. You need an **independent** system scraping the Agent or monitoring from host/Kubernetes and the receiver.

## 34. Comparing Scraped Samples vs. Sent Samples: They Need Not Match

```promql
# Scraped samples and samples remaining post-metric-relabel per target.
scrape_samples_scraped{job="api-static"}
scrape_samples_post_metric_relabeling{job="api-static"}

# Remote float samples/s sent, per destination.
rate(prometheus_remote_storage_samples_total[5m])
```

Why do the two sides differ?

1. `metric_relabel_configs` may drop some samples before the Agent WAL.
2. `write_relabel_configs` may filter further before sending to each destination.
3. The remote queue may be backlogged (send rate below ingest) or catching up (send rate above ingest).
4. The Agent also self-scrapes `/metrics`, adding samples.
5. Native histograms/exemplars may be counted by counters other than float samples.
6. Scrape counters measure **per target scrape**, whereas remote rate is **per second**, requiring proper unit alignment.

**Never use `sum(scrape_samples_scraped)` as "local ingest samples/s"** without accounting for intervals, failures, relabel filters, and sample types.

## 35. Runbook A: Agent Does Not See Kubernetes Targets

**Symptom:** Agent UI/`/api/v1/targets` shows no targets for `kubernetes-pods`.

1. Verify `--agent` and the right `--config.file` are running; do not look at the wrong Pod.
2. Open **Service Discovery**: are there any discovered candidates?
3. Verify ServiceAccount `prometheus-agent`, mounted token, and `list/watch pods` permissions in the right namespace.
4. Check whether the namespace selector picks `apps` in the current cluster.
5. Check `relabel_configs`: is Pod annotation `prometheus.io/scrape` the exact string `"true"`?
6. Does the container declare a matching **port name `metrics`**?
7. Is the Pod in `Running` phase when the `keep` policy requires it?
8. Compare raw `__meta_kubernetes_*` labels before/after relabeling.
9. Run `promtool check service-discovery` in an authorized lab/identity.
10. Once the target appears, verify **scrape health**—do not stop at discovery alone.

### Checking Kubernetes Permissions When Authorized

```bash
# Requires appropriate impersonation rights; if unavailable,
# test using the ServiceAccount identity per platform team workflow.
kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prometheus-agent \
  -n apps
```

Never request `cluster-admin` as a "quick fix." Grant discovery permissions strictly for the required namespace/scope.

## 36. Runbook B: Targets Discovered Yet `up=0` at Backend

**Scenario:** Agent sees target `api-1:8080`, remote query shows `up{job="api-static"}=0`.

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Connection refused | Exporter not listening/wrong port | Target URL, Pod ports, service logs |
| Timeout | NetworkPolicy/firewall/DNS/CPU | Agent → target path, timeout |
| HTTP 401/403 | Metrics endpoint requires auth | Credentials, authorization policies |
| HTTP 404 | Wrong `metrics_path` | `/metrics` vs `/actuator/prometheus` |
| TLS handshake error | CA/hostname cert mismatch | TLS config, chain, and SANs |
| Sample limit exceeded | Exporter emits too many samples | Scrape logs/metrics, `sample_limit` |
| Invalid text format | Non-standard exposition | HTTP body/content type, exporter version |
| Target flapping | Pod restarts/IP churn | K8s events and discovery changes |

**`up=0` means scraping failed** for a scrape cycle; it does not indicate a Remote Write error on the Agent. If Agent remote write is lagging, remote `up` could also be a **stale sample**, so inspect timestamp/freshness before diagnosing the application as down.

## 37. Runbook C: Scrape Succeeds Yet Remote Query Sees No Metric

An effective verification chain:

```text
Agent /api/v1/targets: target active + last scrape success
  -> did metric_relabel_configs drop the metric?
  -> is the metric actually present in exporter /metrics?
  -> are WAL/Remote Write queues advancing enqueue/sent?
  -> did write_relabel_configs drop the metric for this destination?
  -> receiver HTTP responses, auth, quota, 429/5xx?
  -> is remote query pointing to the right tenant/cluster/time range?
  -> has the backend indexed/made it query-visible yet?
```

### Do Not Overlook Time Ranges

If the Agent was just created, the remote backend cannot magically hold **history from last year**; the Agent only starts scraping and sending samples from deployment onward. For long dashboard/`query_range` windows, earlier periods are naturally empty.

### When Is It a Label Mismatch?

- `external_labels.cluster` differs from the Grafana filter.
- `namespace` was dropped in `relabel_configs` or misnamed.
- `instance` changed due to a new Pod IP, creating a new series.
- Receiver extracts a tenant identifier from HTTP headers different from the tenant being queried.
- HA labels/replica dedup in the backend collapses display to one series by convention.

**Test raw vector selectors with real labels** rather than editing Grafana panels before confirming the metric exists in the queried tenant/backend.

## 38. Runbook D: Receiver Returns 401/403/429/5xx

| HTTP/status | Priority check | Do NOT do |
| --- | --- | --- |
| `401 Unauthorized` | Missing/invalid/expired token, audience | Print token in logs or disable auth |
| `403 Forbidden` | Tenant rights, ingest scope, IP ACL | Increase max shards |
| `429 Too Many Requests` | Quota/receiver concurrency/rate limits | Uncap concurrency |
| `413 Payload Too Large` | Batch exceeds byte limit | Merely increase retries |
| `415 Unsupported Media Type` | RW1/RW2 protobuf mismatch | Switch protocol untested in prod |
| `5xx` | Backend overload, network proxy, storage | Unbounded retry storms |
| Timeout | DNS/TLS/network latency/stuck backend | Blindly raise `remote_timeout` without measuring |

### Remediation Steps

1. Distinguish **network errors** from real HTTP codes.
2. Identify destination `remote_name`, tenant, URL, and receiver logs.
3. Measure send throughput, failed/retried/dropped, pending, and timestamp lag.
4. Classify errors as **transient** or **non-retryable**.
5. Fix auth/protocol errors first; resolve receiver quotas before raising shards.
6. Once the receiver recovers, confirm backlog drains and remote queries have no data loss.
7. For long outages, assess WAL truncation and actual sample loss.

## 39. Runbook E: WAL Full or Agent OOM

**WAL disk full** and **memory queue OOM** are two separate failure modes:

| Symptom | Explanation | Action |
| --- | --- | --- |
| Volume nearly out of space | Slow WAL truncation, receiver down, samples/s burst | Check disk, receiver, backlog, and capacity budget |
| Slow Agent restart | Must replay Agent WAL | Check WAL size, I/O, `startupProbe` |
| Sudden RSS spike | Series cache/shards/capacity/churn | Measure memory and queue parameters |
| Send queue not draining | Receiver slower than ingest | Scale receiver or trim outbound volume |
| New high-cardinality relabel | Series count skyrocketing | Fix instrumentation/metric relabeling |

**Never run `rm -rf` on WAL, delete checkpoint files, or wipe Agent data directories while the process is running.** If corruption/restore intervention is required, follow the team's runbook and valid backups, as mistakes can lose unsent samples.

### Avoiding Restart Loops

For Kubernetes `startupProbe`/`livenessProbe`, budget enough time for WAL replay. If liveness keeps killing the process before readiness, the Agent never catches up on backlog. Raising timeouts without fixing disk I/O is only temporary.

## 40. Runbook F: Two Agents Sending Duplicate Metrics

**Symptom:** remote queries show two identical series differing only in `agent_replica`, ingestion cost rises, or the backend warns about out-of-order samples.

### Investigation

1. List Agent instances, targets, and partition/HA groups.
2. Inspect `external_labels` on each replica.
3. Check if two Agents share the same `hashmod modulus/keep`.
4. Check whether Operator sharding/HA tracker is configured properly.
5. If replicas intentionally scrape the same target, the backend must have a **dedup strategy**; never drop the replica label blindly.
6. If sharding was misconfigured, fix target assignment so **each target lands in one partition** per HA group.
7. Account for cost and data gaps when changing schemes, as altered labelsets create new series.

**Do not use `honor_labels: true` as a duplicate-fix toggle.** `honor_labels` resolves collisions between exporter-exposed labels and scraper-side target labels; it does not implement HA dedup.

## 41. Lab A: Static Scrape → Remote Write in a Test Environment

**Prerequisites:** Agent binary/image, test exporters, and an authorized Remote-Write-capable receiver. Never send test data to a shared production receiver.

### Step 1 — Prepare Configuration

Use the `agent.yml` example in section 6, replacing:

- `api-1:8080` with your real lab exporter address.
- Receiver URL per lab backend docs.
- Token file from a secrets manager or lab secret path.
- `cluster` and `agent_replica` with clearly identifiable test labels.

### Step 2 — Static Validation

```bash
promtool check config --agent ./agent.yml
```

If it fails: fix YAML/schema/paths/auth references; never start an Agent on invalid config to test.

### Step 3 — Start the Lab Agent

```bash
prometheus \
  --agent \
  --config.file=./agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
```

### Step 4 — Read-Only Checks

```bash
curl -fsS 'http://127.0.0.1:9095/-/healthy'
curl -fsS 'http://127.0.0.1:9095/-/ready'
curl -fsS 'http://127.0.0.1:9095/api/v1/targets'
```

### Step 5 — Check Remote Query

On a query-API-capable backend, run:

```promql
up{job="api-static",cluster="lab-hcm"}
```

Expect the target to show fresh samples. If only old data appears, check queue lag/receiver timeline; do not use the Agent query API.

### Step 6 — Wrap Up the Lab

Stop cleanly per lab process management; revoke/delete test tokens per policy, preserving the Agent WAL until confirming unsent data was processed or safely discarded within lab scope.

## 42. Lab B: File SD and Target Relabeling

**Objective:** understand the difference between candidate discovery and active targets. Use `file_sd_configs` from section 10 in staging.

1. Create a test target group containing two exporters.
2. Run `promtool check config --agent` first for schema validation.
3. Run `promtool check service-discovery ./agent.yml file-apps` to inspect discovered targets.
4. Update the target file via atomic replace to add a lab exporter.
5. Verify the new target appears in UI/Targets without editing `scrape_configs`.
6. Use `relabel_configs` to `keep` one team group and observe remaining targets.
7. Cross-check `up` by `job,instance,team` at the remote backend once forwarded by the Agent.
8. If a target is dropped, inspect relabel output instead of blaming the network.

**Never test by adding real production hosts to a production SD file.** This lesson writes no actual target files; the steps describe an isolated lab exercise.

## 43. Lab C: Kubernetes Annotations + RBAC + Remote Verification

**Objective:** build a collection path for Pods selected by labels and annotations.

1. Pick lab namespaces `apps` and `monitoring`.
2. Create ServiceAccount/Role/RoleBinding scoped strictly to authorized permissions.
3. Annotate a lab Pod with `prometheus.io/scrape: "true"` and port name `metrics`.
4. Configure `kubernetes_sd_configs role: pod` targeting namespace `apps`.
5. Use `relabel_configs` to keep annotation/phase/port and map `namespace`, `pod`, `app`.
6. Verify discovered/active targets and scrape status on the Agent web UI.
7. Query `up{job="kubernetes-pods"}` at the backend, verifying labels/tenant.
8. Remove the annotation or change the port name on the **test Pod**; observe the target get dropped properly.
9. Verify historical data remains at the backend per retention, while the dropped target's series stops receiving new samples.
10. Clean up test resources via change management without disrupting shared apps.

### Expected Results Matrix

| Change | Discovery target | Scrape | Remote |
| --- | --- | --- | --- |
| Pod Running, annotation true, port metrics | Kept | Scraped if network allows | Fresh series present |
| Annotation false/absent | Dropped | Not scraped | No new samples from that Agent job |
| Port name not `metrics` | Dropped per policy | Not scraped | No new samples |
| Pod exists yet network blocked | Kept | `up=0` once scrape runs | May send `up=0` to backend |
| K8s API list/watch returns 403 | Discovery fails | No new targets | Risk of data gaps over time |

**Note on stale markers and lookback:** remote queries may still return prior samples within the lookback window right after a target is dropped, depending on protocol/backend staleness handling. Never check a single instant and conclude the drop failed.

## 44. Lab D: Calculating WAL Budget and Remote Backlog

Suppose an Agent ingests into a Remote Write destination:

```text
N_active series       = 240,000
Scrape interval       = 20s
Each series emits 1 sample per scrape
Remote write filtering drops nothing
Receiver outage       = 30 minutes
```

Assumed ingest rate:

\[
R=\frac{240000}{20}=12000\ \mathrm{samples/s}.
\]

Backlog accumulated over 30 minutes:

\[
B=12000\times1800=21\,600\,000\ \mathrm{samples}.
\]

If upon recovery the receiver accepts `24000 samples/s` while the Agent still ingests `12000/s`, net drain rate:

\[
R_{\mathrm{drain}}=24000-12000=12000\ \mathrm{samples/s}.
\]

Ideal catch-up duration:

\[
t_{\mathrm{catchup}}=\frac{21600000}{12000}=1800s=30\ \mathrm{minutes}.
\]

**Not a guarantee:** reality includes batch overhead, retries, receiver query visibility, WAL truncation, and source bursts. Specifically, never size WAL disk using `B×1.5 bytes/sample` from compressed TSDB blocks; Agent WAL records have their own footprint that must be measured.

### Follow-Up Question

If the receiver only achieves `10000/s` while ingest stays `12000/s`, will the backlog shrink? **No**; it grows by roughly **2000 samples/s** until throughput/cost/retry policies change.

## 45. Config Changes and Reloads: Procedures Without Dropping the Send Path

The Agent uses Prometheus config and reload mechanics, though remote-write edits should be treated as **changes carrying data loss or duplication risk**.

### Distinguishing What Can Reload vs. What Needs Restart

| Change | Typical mechanism | What to verify |
| --- | --- | --- |
| Adding scrape job/target or editing `relabel_configs` | Config reload supported | New targets, labels, `up` remotely |
| Adding/editing `file_sd` target groups | File watch updates automatically | Targets and post-relabel labels |
| Editing `remote_write` destination/queue config | Reload/reconfigure may recreate queues | WAL backlog/flush deadline, receiver health |
| Editing `global.external_labels` | Config reload | New series identities/collisions and dedup |
| Toggling `--agent` | **Process restart with new mode** | WAL path, volume, flags |
| Changing `--storage.agent.path` | **Process restart with new data path** | Old WAL data, migration, and rollback |
| Changing `--web.listen-address` | **Process restart** | Matching Service/probes/firewall |

### 7-Step Process

1. Identify the **source-of-truth**: GitOps, ConfigMap, Operator `PrometheusAgent` CRD, or automation.
2. Validate YAML schema with `promtool check config --agent` in a version-matched environment.
3. Review remote endpoints, tokens, tenants, TLS, cluster labels, and relabel policies.
4. Capture baseline: targets, samples/s, pending, lag, errors, WAL disk, receiver throughput.
5. Deploy to staging/canary and trigger reload via the authorized mechanism.
6. Verify **target count, scrape success, remote ACKs, and backend query data**, not just `/-/ready=200`.
7. On failure, roll back via the same source-of-truth, confirming no severe data gaps or duplicate series afterward.

Prometheus supports reloads via **SIGHUP** or HTTP `POST /-/reload` when `--web.enable-lifecycle` is enabled. **Do not enable HTTP lifecycle** just for `/-/healthy`/`/-/ready`. Never expose public management APIs or invoke `/-/quit` to test reloads.

## 46. Where to Put Recording and Alerting Rules When Agent Cannot Query?

Example:

```mermaid
flowchart LR
  P["Pods + Exporters"] --> A["Prometheus Agent"]
  A -->|"Remote Write"| C["Central queryable backend"]
  C --> G["Grafana dashboards"]
  C --> R["Remote ruler / Prometheus server<br/>or Grafana-managed alerts"]
  R --> AM["Alertmanager / notification routing"]
  AM --> O["On-call"]
```

**Do not add `rule_files` to Agent expecting it to evaluate rules like server mode.** The right placement depends on your stack:

- With a **server mode** Prometheus evaluating rules over its own ingested data, define recording/alerting rules on that server.
- With a backend like Mimir that has a ruler, configure rules via the **backend's** API/workflow, not the Agent.
- With Grafana-managed Alerting, Grafana's scheduler can query the backend and evaluate conditions; understand its No Data/Error handling and notification routes.
- With Alertmanager, remember it **receives and routes alerts**, not where PromQL is evaluated.

### Agent Healthy Yet Alerting Can Still Stop

If the backend or ruler goes down, the Agent may keep scraping and shipping, yet **recording/alerting evaluations** stop or error out. Independent meta-monitoring is needed across **Agent**, **receiver**, **ruler**, and the **notification pipeline**.

## 47. When Is Agent Not the Right Choice?

| Requirement | Is Agent suitable? | Explanation |
| --- | --- | --- |
| Edge/branch needing only scrape + forward | **Usually suitable** | Saves resources on local query/TSDB |
| Kubernetes cluster shipping metrics centrally | **Usually suitable** | Uses in-cluster Pod/Service discovery |
| Must run PromQL during long WAN outages | **Insufficient** | Agent has no local query engine |
| Need local alerts when WAN/receiver is down | **Insufficient** | Requires a local evaluator or independent monitor |
| Want 30-day TSDB blocks kept locally at edge | **No** | Agent WAL does not replace queryable retention |
| Need local recording rules to cut traffic | **No** | Agent does not evaluate PromQL |
| Receiver does not support Remote Write | **Not directly** | Requires compatible backend/gateway |
| Want Grafana querying the Agent directly | **No** | Grafana queries the remote backend |
| Want HA with zero sample loss | **Conditional** | Must design per-replica WAL, dedup, partitioning, and outage budget |

**Architecture should serve real requirements**; do not convert every Prometheus server into Agent just to save RAM if a site still requires querying or alerts when central connectivity breaks.

## 48. Common Misconceptions and Corrections

| Misconception | Fact |
| --- | --- |
| "Agent uses no disk" | Agent still needs a **dedicated WAL on disk** |
| "Enabling Agent switches exporters from pull to push" | Agent still **pulls/scrapes**, only pushing to the backend |
| "Put Grafana's URL in `remote_write`" | Grafana UI is not a standard metrics receiver |
| "Agent has `/api/v1/query` like Prometheus" | No local PromQL querying |
| "Agent runs recording/alerting rules" | No; place evaluators at backend/elsewhere |
| "6-hour WAN outage loses zero data since WAL is durable" | WAL **has age limits, truncation, and disk bounds** |
| "Check `up` on Agent to test scrapes" | Check Targets UI/`/metrics` on Agent; query `up` at backend |
| "Discovered means scrape succeeded" | Target can be UP=0 due to network/auth/format |
| "`write_relabel_configs` shrinks local WAL disk" | Runs **after ingest**, not pre-scrape |
| "Metric relabel and target relabel are the same" | One filters **samples**, the other decides **targets** |
| "Copying all Pod annotations to labels is good" | Causes cardinality explosion and leaks metadata |
| "HA 2 agents deduplicate automatically" | Requires explicit replica labels/ingest/query dedup |
| "Every remote write URL is `/api/v1/push`" | Path is determined by receiver/vendor |
| "HTTP 2xx send means all samples are immediately queryable" | Ingest/index/replication lag may exist |
| "Valid config means receiver accepts data" | `promtool` does not test network/auth/quotas |
| "Agent `/-/ready=200` proves remote ACK" | Readiness is not end-to-end data delivery |
| "Raising max shards always lowers lag" | Receiver has quotas/concurrency; more shards can trigger 429/OOM |
| "RW2.0 is automatically compatible with RW1.0 receivers" | Requires matching protobuf message/receiver support |
| "`--storage.tsdb.retention.time` controls Agent WAL" | That is a server-mode storage flag, not Agent WAL |
| "Old `--enable-feature=agent` config is always valid" | Current releases use `--agent`; check version |

## 49. Practice Exercises with Answers

### Exercise 1 — What Three Main Tasks Does Agent Perform?

**Answer:** Service discovery of targets, HTTP scraping/ingestion into Agent WAL, and Remote Write to a backend. It has no local query/alert/rule-evaluation engine.

### Exercise 2 — Does Prometheus Still Pull or Has It Switched to Push?

**Prompt:** An exporter exposes `http://api:8080/metrics`. After enabling Agent, who initiates the request?

**Answer:** The Agent still **pulls via HTTP** from the exporter, then pushes samples to the remote receiver.

### Exercise 3 — Current Mode Startup Flag

**Answer:** `--agent`; older versions may use `--enable-feature=agent`. Check the actual version.

### Exercise 4 — Where Is the Agent WAL Stored?

**Answer:** `--storage.agent.path` flag. Do not confuse with server mode's `--storage.tsdb.path`.

### Exercise 5 — Need Local PromQL Queries While Offline?

**Answer:** Agent cannot satisfy this; requires a query-capable Prometheus server or another local system per architecture.

### Exercise 6 — Why Are External Labels Needed?

**Answer:** To distinguish clusters/replicas when shipping remotely, preventing accidental merging of series sharing identical `job/instance`.

### Exercise 7 — Job with `scrape_interval=15s`, `scrape_timeout=20s`

**Answer:** Invalid config because timeout exceeds interval; reduce timeout or increase interval, then validate.

### Exercise 8 — Static vs. Kubernetes SD

**Answer:** Static requires updating target lists via manual/controller inventory; Kubernetes SD watches the API dynamically to update Pods/Services when granted RBAC.

### Exercise 9 — DNS SD Found an IP; Is the Target Healthy?

**Answer:** Unknown yet. Inspect scrape HTTP results, `up`, and metrics.

### Exercise 10 — Does File SD Require Reloading the Whole Agent When Adding a Target?

**Answer:** Not necessarily; file SD watches valid file edits and updates targets, with a fallback refresh.

### Exercise 11 — Pod Annotation Present Yet Port Name `metrics` Missing

**Answer:** Dropped by relabel `keep` on `__meta_kubernetes_pod_container_port_name`. Declare the port name or adjust the rule per contract.

### Exercise 12 — Agent ServiceAccount Gets Kubernetes API 403

**Answer:** Check namespace, RBAC `get/list/watch pods`, and token identity; never grant `cluster-admin` arbitrarily.

### Exercise 13 — Difference Between Target and Metric Relabeling

**Answer:** Target relabel runs **before scraping** to select/modify targets; metric relabel runs **after scraping, before append** to filter samples.

### Exercise 14 — Use `write_relabel_configs` to Shrink WAL Disk?

**Answer:** Not directly; it filters **right before remote sending** after ingestion. Shrinking WAL requires reducing scraped/ingested samples or changing architecture.

### Exercise 15 — Dropping `up` with Metric Relabel When Target Is Down?

**Answer:** `metric_relabel_configs` does not apply to autogenerated series like `up`; to remove a target entirely, use target relabeling.

### Exercise 16 — Two Remote Destinations

**Prompt:** Primary is healthy, DR backend errors. Is all Remote Write healthy?

**Answer:** No. Each destination has independent queues, credentials, retries, and SLOs.

### Exercise 17 — Using RW2.0 When Receiver Only Speaks RW1.0?

**Answer:** Risks protobuf/content-type errors. Test receiver compatibility; never change `protobuf_message` blindly.

### Exercise 18 — Agent During a 90-Minute Receiver Outage

**Answer:** WAL can buffer backlog within limits, though unlimited preservation is not guaranteed; monitor truncation/age/disk and catch-up capacity.

### Exercise 19 — Calculating Samples/s

**Prompt:** 240,000 active series, scraped every 20s.

**Answer:** Roughly **12,000 samples/s** if each series emits exactly one sample per scrape.

### Exercise 20 — Calculating 30-Minute Sample Backlog

**Prompt:** Ingest 12,000/s, receiver unavailable for 30 minutes.

**Answer:** `12000×1800=21,600,000` backlog samples under the assumed model.

### Exercise 21 — Catch-Up Time

**Prompt:** Backlog 21.6 million, remote sends 24,000/s, source continues at 12,000/s.

**Answer:** Net drain rate `12000/s`, taking roughly **30 minutes** excluding retries/overhead/throttling.

### Exercise 22 — HA Duplicate

**Prompt:** Two Agents scrape the exact same Pod, differing by `agent_replica`.

**Answer:** Creates two series on the backend, requiring dedup or scrape partitioning; adding replica does not turn on dedup automatically.

### Exercise 23 — `hashmod` Two Partitions

**Prompt:** Both Agents keep `__tmp_shard=0`.

**Answer:** Both scrape partition 0 while partition 1 is missed completely. Configure one Agent to keep 0 and the other 1, with matching modulus/keys.

### Exercise 24 — Metric Missing Remotely While Target Is UP

**Answer:** Verify the metric exists at the exporter, check metric/write relabel, WAL/queue/receiver, tenant, and remote query. UP does not guarantee every metric is forwarded.

### Exercise 25 — Agent `/-/ready` Returns 200 While Queue Pending Rises

**Answer:** Not contradictory. The Agent process is ready while the remote path has backlog; monitor self-metrics and backend.

### Exercise 26 — Remote Receiver HTTP 429

**Answer:** Inspect tenant quota/concurrency and backoff, potentially reducing outbound load; never raise shards by default.

### Exercise 27 — Agent OOM After Increasing Capacity

**Answer:** Capacity is **RAM slots per shard**; `shards × capacity` expands memory exposure. Roll back and re-benchmark.

### Exercise 28 — Where to Place Prometheus Alerting Rules?

**Answer:** In a **query-capable backend/ruler or Grafana-managed evaluator**, not locally on the Agent.

### Exercise 29 — `promtool check config` and `--agent`

**Answer:** Run `promtool check config --agent ./agent.yml` on `promtool` versions that support it. Still verify runtime SD, scraping, and remote delivery afterward.

### Exercise 30 — Why Can't Grafana Query the Agent?

**Answer:** The Agent has no local query engine. Grafana must point to the backend receiving Remote Write and providing a query API.

## 50. Acceptance Checklist for Scrape + SD + remote_write in Agent

1. Confirmed **scrape/forward** use case rather than local querying/alerts?
2. Prometheus version supports `--agent` and matching `promtool`?
3. Startup config includes `--config.file` and **`--storage.agent.path`** accurately?
4. Agent WAL path resides on a volume with proper quota/permissions/durability?
5. Evaluated WAL age/truncation without promising infinite recovery?
6. Monitoring free filesystem space, memory, CPU, and WAL growth on Agent?
7. Web listen address/port explicit, management UI not public?
8. Health/startup/readiness probes configured appropriately without confusing them with remote health?
9. `scrape_interval` and `scrape_timeout` valid per job?
10. `metrics_path`/`scheme`/TLS match real exporters?
11. Exporters expose valid metrics and Agent has network reachability?
12. `job_name` stable and non-colliding within one config?
13. Static targets have proper inventory/lifecycle, avoiding fragile hardcoded IPs?
14. DNS SD uses proper record type/port, monitoring TTL/IP changes?
15. File SD uses mountable patterns/paths, atomic updates, and read permissions?
16. Kubernetes SD scopes namespaces properly without watching cluster-wide needlessly?
17. ServiceAccount has sufficient `get/list/watch` RBAC without over-privileging?
18. Relabel `keep` annotation/port/phase matches real Pod labels?
19. `__meta_*` copied into stable labels if needed for backend queries?
20. Not copying unbounded dynamic Pod labels/annotations into metrics?
21. Target relabel, metric relabel, and write relabel distinguished in exact execution order?
22. Understood metric relabel runs post-scrape and does not apply to `up`?
23. Metric filters avoid dropping SLIs/SLOs needed for alerts/recording rules?
24. `external_labels` `cluster`, `environment`, `agent_replica` follow a clear contract?
25. Multi-tenancy enforced by backend auth/ACL, not solely a `tenant` label?
26. Remote Write URL is a real ingestion endpoint, not Grafana UI?
27. Receiver verified to support RW1/RW2 matching `protobuf_message`?
28. TLS CA/hostname and token secrets have least privilege and are never logged?
29. Each destination has its own queue, metric labels, policy, and owner?
30. `queue_config` shards/batch/capacity baselined against receiver quotas?
31. Not raising shards while receiver is in 429/5xx saturation?
32. `capacity` understood as **samples/shard in RAM**, not WAL retention?
33. Alerts configured for remote send failures, retries, dropped samples, and pending backlog?
34. Distinguished queue timestamp lag from backend query visibility lag?
35. Independent system monitors Agent when the `remote_write` path fails?
36. With multiple Agents, designed HA/dedup or sharding without duplicating/dropping targets?
37. Each Agent replica has a dedicated WAL path/volume; never sharing one WAL?
38. Kubernetes rollouts with PVC account for downtime/availability, never treating `Recreate` as HA?
39. Distinguished `PrometheusAgent` CRD/Operator configs from binary `agent.yml`?
40. Executed `promtool check config --agent` prior to every rollout?
41. Tested SD/relabeling via `promtool check service-discovery` or UI?
42. Inspected Agent Targets UI/API and `/metrics`?
43. Verified **remote PromQL** for `up`/real metrics in the right tenant/labels?
44. Evaluated data freshness and continuity, not merely the latest sample?
45. Have reload and rollback workflows for `remote_write`/label changes?
46. Observing missing remote data on WAL truncation/prolonged outages?
47. Have runbooks for RBAC, 0 scrapes, TLS/auth, 429, OOM, HA duplicates?
48. Identified who owns backend querying/recording/alerting rather than assigning it to Agent?
49. Explicitly documented retention/availability/data-loss tolerance expectations?
50. Accepted **end-to-end from discovery to remote query** rather than merely passing config validation?

## 51. Summary: Agent Is a Collector and Forwarder, Not a Mini Queryable Prometheus Server

To configure Agent properly, treat it as a **distributed data pipeline**:

```text
Static/DNS/File/Kubernetes SD
   -> target relabel & target selection
   -> HTTP(S) scrape
   -> metric relabel (before ingest)
   -> Agent WAL (temporary)
   -> external labels & write relabel
   -> Remote Write queues / shards / retries
   -> remote receiver and query backend
   -> Grafana / recording / alerting
```

Three core points to remember:

1. **`scrape_configs` and service discovery match Prometheus server**: the Agent still pulls metrics, attaches labels, and runs relabeling; dynamic targets require proper RBAC/network/port policies.
2. **`remote_write` governs whether data reaches the center**: requires the right receiver URL, token/TLS, queue, and WAL/backpressure design; local scrape success does not mean remote queries have data.
3. **Agent has no local PromQL or recording/alerting rules**: queries, SLOs, dashboards, and notifications must run at the backend/ruler or another evaluator system.

A configuration is truly accepted only when **the right targets are discovered, scraping succeeds, metrics are not dropped unintentionally by relabeling, Remote Write sender/receiver are healthy, and backend queries return fresh data with the right labels**. Only from there should you optimize cost, HA, cardinality, and reliability.

### Official Documentation and Reference Sources

- [Prometheus – Prometheus Agent Mode: purpose, limitations, --agent flag, web UI](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus – Configuration: scrape, relabel, static/DNS/file/Kubernetes SD, and remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Command-line flags: storage.agent.path, retention min/max, and --agent](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus – Promtool: check config --agent, check service-discovery](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus – Remote Write tuning: WAL, queue, shards, and backlog](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus – Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus – Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus – Relabeling and target labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus – File-based service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#file_sd_config)
- [Prometheus – Kubernetes service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config)
- [Prometheus – Management API for health/readiness and lifecycle](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus Operator – ScrapeConfig CRD and PrometheusAgent selectors](https://prometheus-operator.dev/docs/developer/scrapeconfig/)
- [Kubernetes – RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes – Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
