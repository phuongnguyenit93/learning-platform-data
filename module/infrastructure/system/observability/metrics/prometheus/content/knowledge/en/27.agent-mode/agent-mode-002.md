# Components Retained or Stripped Compared to Server Mode

## Learning Objectives

Prometheus has two deployment modes from the same binary: **Server mode** serves collection, storage, querying, and rule evaluation; **Agent mode** focuses on **service discovery → scrape → remote write** to ship metrics to a central storage/query system.

A common misconception is viewing Agent as "a smaller Prometheus Server that keeps every feature with just less RAM." This is an **architectural shift in responsibility**. The Agent still actively pulls metrics from exporters and uses familiar discovery/scrape configuration, yet **provides no queryable local TSDB and runs no local recording rules or alerting rules**. The stripped responsibilities must be fulfilled by the remote backend and its accompanying operational stack.

This lesson belongs to the **Agent Mode** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Learners already know the time series data model, scraping/discovery, relabeling, PromQL, rules, TSDB, Grafana, and cardinality; this lesson connects those components when replacing a Prometheus Server with a dedicated collection agent.

After completing this lesson, you can:

1. List accurately the **retained components**, **stripped components**, and **components moved centrally**.
2. Trace the data flow from exporter to Agent WAL, remote-write queue, remote storage, PromQL, Grafana, and alerting.
3. Distinguish **Agent WAL as a forwarding buffer** from **Server TSDB with blocks/index for historical querying**.
4. Know why enabling `--agent` does not turn a Server with many rule files into "an Agent that still runs rules."
5. Write and validate `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, and `remote_write` configurations.
6. Choose `--storage.agent.path` and appropriate Agent retention flags; avoid confusing them with `storage.tsdb.retention.*`.
7. Interpret the limits of the Agent's web UI/API without concluding "there is no Targets page anymore" or "it can still query because it has an HTTP listener."
8. Diagnose sender queue/backpressure, receiver unavailable, disconnects, WAL truncation, and data gaps.
9. Design HA, source-distinguishing labels, credentials/TLS, and independent monitoring.
10. Evaluate when to choose Agent, Server, or a combination of both.

**Scope:** Statements about CLI/APIs in this lesson are based on current Prometheus Agent Mode and CLI documentation, explicitly noting differences from older docs. All configurations, URLs, numbers, and timestamps used for teaching are **examples**, not changes executed on a real system.

## 1. One Binary, Two Different Operational Roles

### 1.1. Server Mode: Collection Combined with Data Serving

Server mode can perform one or multiple roles:

- Discover targets via service discovery and relabeling.
- Scrape metrics over HTTP and ingest samples into the TSDB head.
- Write WAL, create persisted blocks, perform compaction, and apply local retention.
- Serve instant/range queries via PromQL and the HTTP Query API.
- Evaluate recording rules and store resulting metrics.
- Evaluate alerting rules and send alerts to Alertmanager.
- Optionally configure remote write to forward data to another backend.
- Provide the web UI, target list, service discovery, config/runtime/flags, and self-metrics.

In small deployments, one Server suffices for dashboards and alerts. In deployments with many clusters or thousands of targets, a distributed scraping layer may fit better.

### 1.2. Agent Mode: Collection and Forwarding Only

The Agent still:

- Discovers exporters/targets via the same service discovery system.
- Scrapes using the same semantics for scrape interval, timeout, protocol, labels, metric naming, and relabeling.
- Executes `relabel_configs` and `metric_relabel_configs` per valid configuration.
- Writes data to an **Agent-specific WAL**, buffering temporarily when needed.
- Uses `remote_write` and queues/shards to transmit data to a remote-write receiver.
- Exposes targets, discovery, config, build/runtime info, logs, and self-metrics suited for observing the agent itself.

The Agent does not provide **local PromQL queries**, **recording rules**, **alerting rules**, or **Server TSDB blocks/index for querying**. Querying/rules/alerting must be deployed at a separate backend tier.

Per Prometheus documentation, Agent is **an operational mode inside the Prometheus binary**, not an exporter, a Prometheus client library, or a separate service written in another language.

### 1.3. Responsibility Diagram

~~~mermaid
flowchart LR
    subgraph "Edge / Kubernetes cluster"
      A["Application / Exporters"]
      D["Service Discovery"]
      R["Target Relabeling"]
      S["Prometheus Agent<br/>Scrape & Metric Relabel"]
      W["Agent WAL<br/>temporary buffer"]
      Q["Remote Write<br/>queues/retries"]
      A --> S
      D --> R --> S
      S --> W --> Q
    end
    subgraph "Central observability"
      B["Remote Write Receiver<br/>(compatible backend)"]
      T["Storage + Query Engine"]
      RR["Recording / Alerting Rules"]
      G["Grafana / PromQL clients"]
      AM["Alertmanager / notifications"]
      Q --> B --> T
      T --> RR --> AM
      T --> G
    end
~~~

This is a **role diagram** and does not assume every remote backend ships with a built-in query engine and ruler. A receiver that only accepts Remote Write but **lacks storage/querying/rules** does not replace Server functionality. Each component in "central observability" must be intentionally chosen, configured, and operated.

## 2. Component Comparison Table: Retained, Stripped, Moved

| Feature | Prometheus Server mode | Prometheus Agent mode | Architectural consequence |
|---|---|---|---|
| Target discovery: static, file, Kubernetes, cloud SD… | Yes | **Retained** | No need to rewrite discovery mechanisms |
| Target relabeling | Yes | **Retained** | Can filter/normalize target labels before scraping |
| HTTP scraping of exporters | Yes | **Retained** | Still pulls metrics; does not switch apps to push |
| Scrape interval, timeout, TLS, auth | Yes | **Retained** | Needs network credentials to reach exporters |
| Metric relabeling | Yes | **Retained** | Filters samples before local Agent WAL/forwarding |
| External labels | Yes | **Retained** | Essential to distinguish cluster/agent/replica at backend |
| Remote write | Optional | **Core capability** | Requires a valid remote-write destination |
| Remote-write retries, queues, batching | Yes if remote_write enabled | **Retained** | Requires monitoring backlog/errors/network |
| Local WAL | Server TSDB WAL | **Agent-specific WAL** | Serves forwarding buffer, not query storage |
| Full local TSDB head/index/chunks/blocks | Yes | **Stripped** | No local store serving historical PromQL |
| Local TSDB retention via `storage.tsdb.*` | Yes | **Unused** | Agent has its own `storage.agent.*` flags |
| Instant/range PromQL Query API | Yes | **No local queries** | Grafana must query a queryable backend |
| Rule evaluation engine | Yes | **Stripped** | Run rules on a Server/ruler with a query backend |
| Recording rules | Yes | **Not executed** | No precomputing derived metrics on the Agent |
| Alerting rules | Yes | **Not executed** | Centralized alerting or external monitoring |
| Sending alerts to Alertmanager | Yes if alert rules exist | **Not performed by Agent** | Alertmanager does not receive alerts from Agent scrapes automatically |
| Remote read | Yes when properly configured | **Unused** | Agent does not serve as a query/read source |
| Web UI and status | Yes, full | **Partially retained** | Targets, discovery, config, build; query UI restricted |
| `/-/healthy`, `/-/ready`, self-metrics | Yes | **Retains process monitoring** | Health ≠ data already present at remote |
| Backfilling local TSDB/history | Available with tools/ops | **Not an Agent role** | Handled at backend/separate data pipeline |
| Federation as a query source | Yes if queryable server | **Do not treat Agent as PromQL source** | Query/federation must target an appropriate backend |
| SLO/BI aggregation over 30–90 days | Possible on Server with retention | **Not performed locally** | Requires retention and querying at backend |

**How to read this table:** "Retaining scraping logic" does not mean keeping every Server endpoint. Conversely, "no local TSDB" does not mean the Agent writes zero files: **the Agent still needs a temporary WAL** and risks data loss if storage/remote-write paths fail for too long.

## 3. Components the Agent Retains

### 3.1. Service Discovery Remains the Input Layer

The Agent can use the same target discovery sources as the Server, for example:

- `static_configs` for small systems.
- `file_sd_configs` when target lists need file-driven updates.
- `kubernetes_sd_configs` to discover relevant pods/services/endpoints.
- Other cloud/service discovery mechanisms supported by that Prometheus version.

Typical pipeline:

~~~text
Discovery → relabel_configs → target labels → HTTP scrape
        → metric_relabel_configs → Agent WAL → remote_write
~~~

Keeping discovery semantics identical minimizes changes to the ingestion edge during migration. However, when replanning replica/agent counts, you must control **whether the same target is scraped redundantly by multiple agents**.

### 3.2. Target Relabeling and Metric Relabeling Remain Distinct

Example selecting pods annotated to allow scraping:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'experimental_debug_metric_.*'
        action: drop
~~~

This is a partial example, **not a complete production Kubernetes job**: you still must verify address/port, annotations, RBAC, service discovery permissions, and metric scrape policies. `relabel_configs` shapes targets prior to scraping; `metric_relabel_configs` runs after receiving samples and can discard debug metrics before forwarding.

Do not assume **metric relabeling** is an aggregation operation. Dropping a label that distinguishes two samples can create duplicate label sets without summing their values, corrupting data; fix instrumentation when encountering unbounded labels.

### 3.3. Scraping Remains a Pull Model

The Agent **does not require exporters to push to the Agent**. It still:

- Calls the target's `/metrics` endpoint on `scrape_interval`.
- Marks scrape success/failure via self-generated metrics.
- Enforces scrape limits, TLS, authorization, and standard response validation.
- Handles target lifecycle, staleness, and labels identically to the Server scrape pipeline.

After scraping, however, the Agent **pushes** samples via Remote Write to another system. Therefore, an Agent deployment has two network directions to account for separately: **Agent → exporters (pull requests)** and **Agent → receiver (push batches)**.

### 3.4. Source-Distinguishing Labels Are Critical

Example across multiple clusters:

~~~yaml
global:
  external_labels:
    cluster: cluster-east
    environment: production
~~~

External labels help the backend distinguish sources. You must understand label semantics at each stage (local scraped sample vs. remotely transmitted sample) to avoid adding a colliding `cluster` key that overwrites or creates unexpected data identities.

When running HA agents scraping the same target set, a label distinguishing the replica may be needed to avoid duplicate/out-of-order samples at remote ingestion; **choose a dedup policy matching the backend**, and never assume the remote receiver automatically merges all duplicates.

### 3.5. The Agent's Own Web Status and Health Remain Useful

The Agent retains an HTTP listener/UI to view **targets, service discovery, config, build**, and certain status/telemetry; however, the UI/query engine for browsing time-series data is stripped.

Basic check examples:

~~~bash
curl -fsS http://127.0.0.1:9095/-/healthy
curl -fsS http://127.0.0.1:9095/-/ready
curl -fsS http://127.0.0.1:9095/api/v1/status/buildinfo
curl -fsS http://127.0.0.1:9095/api/v1/targets
~~~

**Port 9095 here is explicitly selected via `--web.listen-address` in the lab**, not a mandatory value. Modern Prometheus CLIs have different default HTTP listeners depending on docs and mode; check `--help` and the running config. A 200 health response only proves the endpoint responds; **it does not prove the receiver has received all samples**.


## 4. Stripped Components and What Must Replace Them

### 4.1. No Local PromQL Queries

In Server mode, operators can call:

~~~text
GET /api/v1/query?query=up
GET /api/v1/query_range?query=rate(http_requests_total[5m])&...
~~~

or enter PromQL directly in the expression browser. In Agent mode, **do not use these query routes as a local datasource**. The Agent does not organize a full TSDB index/chunks to execute historical queries.

For example, if building a dashboard:

~~~promql
sum by (job) (rate(http_requests_total[5m]))
~~~

then **Grafana must connect to a queryable backend**, not the Agent's address. The backend can be a Prometheus Server dedicated to receiving data, a system supporting Remote Write plus a PromQL/query API, or a compatible storage/query architecture.

Not every Remote Write receiver has a query endpoint. You must distinguish the **receiver API**, **storage engine**, and **query API**, testing each capability when designing the central system.

### 4.2. No Local Recording Rules

A Server can load:

~~~yaml
rule_files:
  - /etc/prometheus/rules/*.yml
~~~

and compute:

~~~yaml
groups:
  - name: service-rates
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
~~~

Agent mode **does not run** a rule engine to write `job:http_requests:rate5m` to remote write. In current Prometheus, `rule_files` is an invalid field in Agent configuration (a mode-aware config validator reports an error).

If recording rules are required, configure them on a **central Server/ruler** with queryable data and appropriate evaluation, label identity, and retention policies. Placing rule YAML alongside an Agent without an actual rule engine **produces no recorded metrics**.

### 4.3. No Local Alerting Rules

A Server can evaluate:

~~~yaml
groups:
  - name: api-alerts
    rules:
      - alert: APIUnavailable
        expr: up{job="checkout-api"} == 0
        for: 2m
~~~

and send active alerts to Alertmanager. The Agent **has no alert-rule evaluation**, so it never fires such alerts at the Agent node.

Alerting must be handled by another system: a Prometheus Server/ruler querying data after remote write completes, or an external system directly monitoring liveness/network/queues.

**Important:** Putting `alerting.alertmanagers` in the Agent config does not make it generate alerts itself. In modern Prometheus releases, non-empty `alerting` configs and `rule_files` are rejected by the Agent validator; move both rules and Alertmanager routing configs to the tier actually running the alert engine.

### 4.4. No Full Local TSDB/Query Retention

Server mode writes head chunks, WAL, persisted blocks, indexes, and query metadata. Agent mode uses a **dedicated Agent WAL** to hold/push samples. It does **not** maintain historical persisted blocks for multi-day querying on the Agent itself.

That means:

- No direct historical querying when the receiver fails.
- Do not use `storage.tsdb.path` or Server retention to tune the Agent WAL.
- Do not treat temporary data on the Agent disk as long-term storage.
- You cannot restore a dashboard by turning on a local query API inside the Agent.
- Do not run Server TSDB administrative tasks like block compaction/backfill on the Agent WAL to create long-term retention.

**The Agent WAL is still physically local storage** serving as a temporary buffer for remote write, so saying "the Agent writes nothing to disk" is false.

### 4.5. No Remote Read/Federation Querying Like Server

Remote read enables a query engine to read from a remote source; the Agent has no corresponding query engine. Configuring `remote_read` is not a workaround to turn an Agent into a query node; current Prometheus releases also reject the `remote_read` field in Agent mode.

Likewise, do not design a backend tier using **federation reading metric history from the Agent**. If federation or a multi-cluster view is needed, point to a Server/queryable backend supporting the proper semantics.

### 4.6. Server-Mode Flags Have No Equivalent Effect on Agent

Flags such as:

~~~text
--storage.tsdb.path
--storage.tsdb.retention.time
--query.lookback-delta
--query.max-concurrency
--query.max-samples
~~~

belong to **Server mode** per current CLI descriptions. The Agent has its own **`--storage.agent.*`** flags. Blindly copying old flags when switching modes can cause startup errors, silently ignored settings, or operator misunderstandings about data retention.

Do not describe operations as "the Agent is faster because it turns off all of Prometheus": it still must perform discovery, scraping, parsing, relabeling, buffering, retries, remote-write serialization, and metadata management.

## 5. Agent WAL vs. Server TSDB: Different Data Durability Goals

### 5.1. Data Structure Comparison

| Property | Server TSDB | Agent WAL |
|---|---|---|
| Purpose | Store/query metrics across retention window | Buffer and forward samples to backend |
| Main components | Head, WAL, index, chunks, persisted blocks | Temporary WAL/series metadata, forwarding structures |
| Has index for local PromQL? | Yes | **No** |
| Retention | Local TSDB time/size policy | Separate Agent WAL min/max retention and truncation |
| When remote backend is down | Server can still query locally | Agent cannot query locally; queue/WAL accumulates |
| After successful send | Server data stays locally until retention/compaction | Eligible WAL is cleaned up/truncated per Agent lifecycle |
| Multi-month history data | Yes if retention/storage configured properly | Not intended to retain history |
| Crash recovery | WAL/head/block recovery | Recovers buffer/pending samples within Agent WAL limits |

### 5.2. Lifecycle of a Sample in the Agent

~~~mermaid
flowchart LR
  A["Exporter sample"] --> B["Scrape + relabel"]
  B --> C["Agent WAL"]
  C --> D["Remote-write reader"]
  D --> E["Shard queues"]
  E --> F["Remote Write HTTP"]
  F --> G["Receiver ingests"]
  G --> H["Queryable backend / rules / Grafana"]
  E --> I["Retry on error"]
  I --> E
  C --> J["Truncation / cleanup<br/>per Agent retention"]
~~~

Here "receiver ingests" is a prerequisite for the **remote backend** to hold data, while "successful HTTP response" must be understood per the receiver/ingestion pipeline contract. A queue finishing an HTTP request does not immediately prove Grafana can query the sample on every backend; ingest/indexing latency may exist.

### 5.3. Agent WAL Is Not an Infinite Queue

Agent Mode documentation mentions a **temporary buffer of roughly 2 hours**. Current CLI documentation specifies concrete flags:

~~~text
--storage.agent.path
--storage.agent.retention.min-time
--storage.agent.retention.max-time
--storage.agent.wal-compression
~~~

In the documented CLI, Agent retention defaults are **min-time 5m** and **max-time 4h**. This is not a contradiction to "pick whichever number you like": overview docs may describe older releases/semantics, whereas actual behavior depends on **version, flags, checkpoints/truncation, and destination ingestion capacity**.

Never promise an SLA claiming "a 2-hour network outage will definitely lose zero samples" or "max-time 4h guarantees queue retries for exactly 4 hours." Inspect queues/backpressure, ingest rate, WAL disk, limits, and the docs for **the exact running binary**.

### 5.4. Dedicated Storage Flags

Example running a **lab Agent mode** with a separate data dir:

~~~bash
./prometheus \
  --agent \
  --config.file=agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
~~~

Start a process in Agent mode with `--agent`. `--storage.agent.path` is the buffer directory; **do not point the Agent to an active Server TSDB directory**.

To adjust retention, inspect the actual binary's help:

~~~bash
./prometheus --help | grep 'storage.agent'
~~~

Current releases provide `--storage.agent.retention.min-time` and `--storage.agent.retention.max-time`. Tuning them requires understanding capacity and truncation mechanics; **never arbitrarily raise max-time as a substitute for backups**, and do not assume a new path can read old Server blocks.

### 5.5. Remote Write Failures and Sample Loss

Suppose:

~~~text
09:00  Remote endpoint down
09:05  Agent still scrapes, writes Agent WAL
09:10  Pending samples begin rising
...    Retry/backoff, disk keeps filling
14:00  Remote endpoint comes back up
~~~

If downtime exceeds the actual buffer the Agent can retain, older samples may be truncated **before being sent successfully**. There is no queryable local TSDB for operators to "re-query" history from the Agent.

Impact: data gaps in the central backend, central recording/alerting rules may receive incomplete data, and SLOs are affected. That is why **RPO for metrics** must be evaluated against remote-write backlog/capacity, never promising "Agent WAL guarantees zero data loss."

### 5.6. Why Does the Agent Usually Save Resources?

The Agent does not build **full TSDB indexes and chunks for querying**, nor does it run heavy query engines, rule evaluation, and block compaction like a Server. Therefore, for equivalent collection/forwarding load, it **usually** consumes less CPU/RAM/disk than a Server.

However, savings depend on target count, scrape size, label cardinality, network/receiver behavior, shard queues, series cache, and WAL compression. **There is no fixed 2×/10× ratio** across all workloads. Under extreme label churn or frequent receiver outages, the Agent can still run out of RAM/disk.

## 6. Remote Write Is at the Heart of Agent Mode

### 6.1. Output Must Be a Remote-Write-Compatible Receiver

The Agent sends samples over the Prometheus Remote Write protocol to a URL capable of receiving data (with proper authentication). Common backends include:

- A Prometheus Server with the remote-write receiver **explicitly enabled**.
- A distributed metrics storage system supporting Remote Write and a query API.
- A receiver/ingestion gateway forwarding into a central data store.

Remote Write compatibility **does not automatically imply** a query API or recording/alerting rule support. Verify these features for the intended backend.

### 6.2. Scraping Is Still Pull; Remote Write Is Push

~~~text
Application --(GET /metrics)--> Agent --(Remote Write POST)--> Backend
       pull side                         push side
~~~

If an exporter is unreachable, the Agent cannot produce raw samples. If the backend is unreachable, the Agent can **keep scraping while backlog grows** up to its limits. These two failures have different symptoms and costs.

### 6.3. Each `remote_write` Destination Has Its Own Queue

If two remote destinations are configured, the Agent maintains two separate remote-write queues/retry paths. One slow receiver can impact its respective queue; many destinations increase CPU, network, and memory overhead. Never assume successful delivery to A implies B also received the data.

Use `remote_write`/`queue_config` settings to balance batch size, shards, capacity, and retry/backoff; evaluate against actual metrics rather than tuning by intuition.

### 6.4. Remote Write Transfers Metrics, Not All Server Responsibilities

Remote Write does not automatically "ship over" rule definitions, query caches, TSDB retention settings, dashboards, or Alertmanager routing.

For example:

~~~text
Agent:
  scrape_configs, metric_relabel_configs, remote_write

Central:
  receive + storage/query
  recording rules & alerting rules
  Grafana datasource
  Alertmanager routing
  retention/backups/HA
~~~

If the central backend only ingests data without an engine computing `rate()`, turning on Agent mode has not solved dashboard requirements.


## 7. Complete Lab-Level Agent Configuration Example

### 7.1. `agent.yml`: Scrape and Remote Write

A minimal example, intentionally keeping label and target counts small:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: lab-east
    environment: lab

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-api:8080
        labels:
          service: checkout
    relabel_configs:
      - source_labels: [__address__]
        target_label: instance
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_request_id_.*'
        action: drop

  - job_name: prometheus-agent
    static_configs:
      - targets:
          - 127.0.0.1:9095

remote_write:
  - url: https://metrics-receiver.example.invalid/api/v1/write
    name: central-lab
    # Authentication/TLS: configure using a valid secrets mechanism.
    queue_config:
      capacity: 10000
      max_samples_per_send: 2000
      max_shards: 4
~~~

**This is a training example without a real receiver.** Hostname `checkout-api` may not resolve outside Docker/Kubernetes. Domain `example.invalid` is used to prevent sending real telemetry by mistake; **replace with a real receiver, TLS, and appropriate credentials** before running. Never put passwords/tokens in Markdown or publicly logged environment variables.

Explanation:

- `global.scrape_interval` and `scrape_timeout` still apply to the Agent.
- `external_labels` identifies the cluster/environment on remote write output.
- `scrape_configs` defines jobs just like Server.
- `metric_relabel_configs` can discard unused debug metrics before entering the Agent WAL.
- `remote_write` is the sample destination; a URL alone **does not mean** the destination has enabled a Remote Write receiver.
- `queue_config` bounds memory/concurrency per destination; numbers are illustrative, not universal defaults for all loads.
- Self-scraping job `prometheus-agent` is useful for shipping self-metrics to the central backend. If the Agent listens only on loopback/a different port in a container, pick appropriate `targets`. Never assume `127.0.0.1:9095` is reachable via a Kubernetes Service from another pod.

### 7.2. Stanzas Not to Put in an Agent File

Do not copy the following verbatim from a Server config:

~~~yaml
# Do not use in agent.yml:
rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]

remote_read:
  - url: https://remote-read.example.invalid/api/v1/read
~~~

These fields are **anti-patterns**, not a valid Agent file. In current Prometheus, the Agent validator rejects `rule_files`, non-empty `alerting`, and `remote_read`. The key point is not merely "the Agent ignores rules," but **the configuration fails to start under mismatched mode assumptions**.

The central Server configuration owns rules and Alertmanager per the chosen engine/backend; **do not put rule groups in the Agent expecting it to keep sending alerts**.

### 7.3. Notes on Remote Write Authentication

In production you may use:

- TLS/CA validation and authentication mechanisms supported by the receiver.
- Basic auth or bearer/OAuth/cloud identity via standard Prometheus configuration.
- Secret files, Kubernetes Secrets, service mesh/identity, or secrets managers instead of hardcoding.
- Network policies: allowing the Agent to scrape exporters and push to the right receiver without opening public ports indiscriminately.

For header/token configuration, check the exact `remote_write` schema of the deployed Prometheus version. Avoid fabricating realistic-looking secrets in docs so people are not tempted to copy them verbatim.

## 8. Running the Agent and Checking Mode via CLI

### 8.1. Verify Version Before Running

~~~bash
./prometheus --version
./prometheus --help | grep -E 'agent|storage.agent'
~~~

Current Prometheus documentation specifies:

~~~text
--agent
--storage.agent.path
--storage.agent.wal-compression
--storage.agent.retention.min-time
--storage.agent.retention.max-time
~~~

Some older articles use `--enable-feature=agent` from the experimental Agent phase (Prometheus 2.32), **not a command to copy by default for current releases**. For the binary you are running, `--help` and its matching docs are authoritative.

### 8.2. Validate Config Using Exact Agent Mode

~~~bash
promtool check config --agent agent.yml
~~~

The `--agent` flag on `promtool check config` tells the validator to evaluate YAML with **Agent semantics**. A file valid for Server mode is not guaranteed to be valid for Agent. Run this check before rollout to catch forbidden stanzas like `rule_files` or `remote_read`.

Then run in the lab:

~~~bash
./prometheus \
  --agent \
  --config.file=agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
~~~

**Impact:** This command will actively run a scrape/remote-write process if executed with a valid receiver config. Learners should run it only in a lab they own. The lesson does not execute commands on the user's machine.

Never point `--storage.agent.path` to an existing Server TSDB directory. Never run two writers pointing to the same Agent WAL path.

### 8.3. Why Does the Example Use 9095?

Agent Mode documentation shows UI examples on port 9095, while current CLI docs publish `--web.listen-address` and the binary's default value. To avoid relying on version/defaults, the example specifies **explicitly**:

~~~text
--web.listen-address=127.0.0.1:9095
~~~

When running in a container/pod, check bind addresses and exposed ports. If the server listens only on loopback, access from another pod will fail. If binding `0.0.0.0`, apply NetworkPolicies/firewalls/TLS proxies before exposing externally.

### 8.4. Confirming the Process Is Running as Agent

You can check:

~~~bash
curl -fsS http://127.0.0.1:9095/api/v1/status/buildinfo
curl -fsS http://127.0.0.1:9095/api/v1/status/flags
curl -fsS http://127.0.0.1:9095/api/v1/status/config
~~~

On versions supporting `/api/v1/features`, you can read `prometheus.agent_mode` from the response to confirm:

~~~bash
curl -fsS http://127.0.0.1:9095/api/v1/features
~~~

The Features API endpoint is documented in newer Prometheus releases (e.g., introduced in v3.8); **do not treat a missing endpoint/404 on older versions as proof the process is not running as Agent**. Combine actual command-line flags, startup logs, and version-appropriate UI/status behavior.

### 8.5. Distinguish Config Reload from Operational Mode Change

Reloading YAML via SIGHUP or `/-/reload` (if lifecycle endpoints are enabled) updates reloadable settings such as scrape jobs/remote write, but **cannot switch a process from Server to Agent** if the binary started with a different mode flag. Changing `--agent` generally requires updating the startup command/container args and performing a planned process restart.

Verify the loaded config after reload, not just the file on disk. If reload fails, the Agent may continue running the prior config; check runtime status/logs and scrape/remote_write metrics.

## 9. UI and HTTP API: What Remains Usable, What Does Not

### 9.1. Pages/Status Useful for Operating the Agent

Useful items include:

| Need | How to observe | Notes |
|---|---|---|
| View discovered targets | Web UI Targets or `GET /api/v1/targets` | Useful when a job has no samples at the backend |
| Check service discovery | Web UI Service Discovery / version-supported API | Verify relabeling/target labels |
| View loaded config | `GET /api/v1/status/config` | Payload contains YAML string; restrict sharing if it contains sensitive metadata |
| View binary version | `GET /api/v1/status/buildinfo` | Record version/revision during incidents |
| View startup flags | `GET /api/v1/status/flags` | Pay attention to `storage.agent.path` |
| Read self-metrics | `GET /metrics` | Can be self-scraped and forwarded |
| Health/readiness | `GET /-/healthy`, `GET /-/ready` | Does not prove the remote has finished ingesting |
| View logs | systemd/Docker/Kubernetes logs | Discovery/scrape/queue/TLS errors |

An HTTP 200 status does not guarantee all data has been stored and made immediately queryable by the remote backend. In a lab with an intentionally non-existent remote receiver, the Agent can still show healthy Targets/health while remote write continuously logs errors.

### 9.2. The Query API Is Not an Agent Debugging Tool

Do not use:

~~~text
GET /api/v1/query?query=up
GET /api/v1/query_range?query=rate(http_requests_total[5m])&start=...&end=...
~~~

to query scraped data at the Agent. Instead:

- Debug **discovery/scraping** on the Agent: Targets/Service Discovery/config/self-metrics.
- Debug **forwarding** on the Agent: remote write queue metrics/logs/receiver HTTP status.
- Debug **time series/PromQL** on the backend: query `up`, raw metrics, labels, rules, and Grafana datasource.

If checking `up==1` at the backend still shows no application metrics, ask: was the data scraped? dropped by metric relabel? dropped by write relabel? rejected by receiver? delayed in ingest? or queried with the wrong labels?

### 9.3. Server-Mode Endpoints Not to Expect

Certain TSDB/query-specific endpoints (such as query APIs or TSDB block statistics) no longer have the same Server meaning when the Agent lacks a full local TSDB. Do not write a script asserting "the Agent must return `status/tsdb/blocks` or `/api/v1/query`" and flag the Agent as broken when those endpoints are unavailable.

Specific APIs may change across versions. **Check mode features/contracts** instead of hardcoding a status route list assumed from Server.

### 9.4. Debugging Self-Scrape Without Confusing Metric Source

The Agent can expose scrape/remote storage metrics via `/metrics`. If configured to self-scrape, those self-metrics are also sent to the central backend.

Centrally, you can query:

~~~promql
up{job="prometheus-agent"}
~~~

but recognize this is a **self-monitoring raw scrape metric** forwarded by the Agent itself, not evidence of independent "external monitoring" by the receiver. When the Agent goes down, it sends no more samples to announce it is down; external health checks or independent monitoring sources are needed.


## 10. Querying, Grafana, Recording, and Alerting Move Centrally

### 10.1. The Query Path Changes

~~~text
Server-only:
Grafana --PromQL--> Prometheus Server --> local TSDB

Agent architecture:
Exporter --GET /metrics--> Agent --Remote Write--> Receiver / Storage
Grafana  --PromQL------------------------> Queryable backend
Central ruler --query--------------------> Queryable backend
Central ruler --alerts-------------------> Alertmanager
~~~

Using Agent means **Grafana datasources do not point to the Agent HTTP listener to execute PromQL**. A receiver may ingest samples yet **not necessarily have a query engine**; the architecture must verify storage + query API before migrating dashboards.

### 10.2. PromQL Is Still Used, Just Not on the Agent

Example queries on the central system:

~~~promql
sum by (cluster, job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

~~~promql
up{job="checkout-api"}
~~~

~~~promql
sum by (cluster, job) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
/
sum by (cluster, job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

If `cluster`/`job` labels were altered by external/write relabeling, queries must follow the actual backend label contract. An empty query centrally can be caused by the Agent not scraping yet, remote write failing, receiver rejections, label mismatches, or query timestamps—not only PromQL bugs.

### 10.3. Recording Rules on a Central Server or Ruler

~~~yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: cluster_job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
~~~

This is a Prometheus Server rule format example, **not placed in `agent.yml`**. If the backend uses a dedicated ruler, use its appropriate schema. Rules can miss raw samples if Remote Write arrives late; measure ingest delay and configure evaluation/query offsets as supported by the engine.

### 10.4. Alerting Also Moves Centrally

Example central alert rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutAPIDown
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Unable to scrape checkout-api"
~~~

**Alertmanager does not evaluate PromQL itself.** It only routes alerts already produced by a rule evaluator. The Agent runs no alert evaluator, so merely adding an Alertmanager endpoint **cannot replace** a Server/ruler.

Remote Write, ingestion, evaluation interval, and `for` introduce additional end-to-end alert latency. Specifically, when the Agent or receiver stops sending data, `up` may become **absent/stale** rather than turning into 0; handle telemetry loss separately.

### 10.5. Three Layers to Monitor

| Layer | Content | Tools |
|---|---|---|
| Targets / exporters | Scraping succeeding? | `up`, target status, exporter metrics |
| Agent / forwarding | Agent alive and able to send? | External health probe, Agent remote-write self-metrics |
| Backend / query / ruler | Receiver ingesting, querying, and evaluating? | Receiver storage/ruler metrics, canary PromQL |

Relying solely on health alerts driven by self-metrics **sent by the Agent itself** risks blindness when the Agent goes down completely. Supplement with external health/freshness checks.

## 11. HA, Sharding, and Duplicate Series

### 11.1. Two Ways to Distribute Agents

**Active/active, scraping the same targets:**

~~~mermaid
flowchart LR
  T["Targets"] --> A["Agent A"]
  T --> B["Agent B"]
  A --> R["Remote backend"]
  B --> R
~~~

Pros: if one Agent goes down, another replica still scrapes. Cost: exporters receive twice the scrapes, and Agent/WAL/network/receiver bear doubled load; may require backend-compatible **HA dedup**.

**Sharding, one Agent per target:**

~~~mermaid
flowchart LR
  TA["Target group A"] --> A["Agent A"]
  TB["Target group B"] --> B["Agent B"]
  A --> R["Remote backend"]
  B --> R
~~~

Less duplication, but if Agent A goes down, group A can lose scrapes until orchestration **actively fails over/reshards**. Simply having two Agents does not automatically provide HA for every target.

### 11.2. External Labels and Replica Identity

Two replicas can be distinguished by:

~~~yaml
global:
  external_labels:
    cluster: prod-east
    replica: agent-a
~~~

Replica B uses `replica: agent-b`. The backend can configure the `replica` label as a dedup key, though that behavior **is not automatic in every receiver**. Dropping the replica label to send identical series identities/timestamps can cause duplicate/out-of-order sample errors.

Do not delete source-distinguishing labels without understanding the receiver contract, HA topology, and query deduplication behavior.

### 11.3. Never Share a WAL Directory Between Agents

Each Agent needs its own `--storage.agent.path`; never let two writers share one data directory/PVC to "share a buffer." The Agent WAL is local single-writer storage, not a distributed replicated queue.

### 11.4. Agent Sizing Still Requires Capacity Planning

Determining factors:

- Targets and `scrape_interval`, samples/s, label cardinality/churn.
- CPU for scraping/parsing/relabeling/serializing/compressing Remote Write.
- Memory for series cache and sharded queues.
- Bandwidth to the receiver, TLS, and HTTP retries.
- Agent WAL disk capacity during receiver downtime.
- AZ/region and cross-region egress costs.
- Backend dedup/failover policies.

The Agent eliminates query/compaction work at the edge, **not collection and forwarding costs**.


## 12. What Happens When the Remote Write Receiver Fails?

### 12.1. Illustrative Timeline

~~~text
T0        Receiver healthy, Agent sends remote writes successfully
T1        Receiver down / DNS failure / expired token
T1+1m     Agent keeps scraping and writing samples to Agent WAL
T1+5m     Remote queue backlog grows, retries appear
T1+...    WAL disk usage grows, samples age
T2        Receiver recovers
T2+...    Agent backfills within remaining WAL limits
~~~

Do not assume all old samples will be resent after T2. If the outage lasts longer than the actual buffer can retain, WAL truncation may remove old data.

### 12.2. Pinpointing Where the Pipeline Broke

| Situation | Scrape | Remote write | Consequence |
|---|---|---|---|
| Exporter returns HTTP 500 | Target scrape failed | May still send scrape health metrics | Application metrics missing |
| Target dropped by target relabel | Target not scraped | No raw samples from target | Discovery/relabel issue, not receiver |
| Metric relabel drop | Scrape still downloads body | Sample discarded before Agent WAL | Backend does not see that metric |
| Write relabel drop | Local pipeline has sample | Dropped for remote destination | Only that remote destination misses it |
| Receiver HTTP 401/403 | Scrape normal | Auth rejected | Backlog, retries, risk of data loss |
| Receiver 429/5xx | Scrape normal | Throttled or erroring | Backpressure/queue, retries per config |
| DNS/TLS/timeout | Scrape normal | Connection failed | Pending increases |
| Agent disk full | May scrape but append fails | WAL cannot write more | Local ingestion affected |
| Agent OOM/restart loop | Scrape interrupted | WAL recovers per existing storage | Gaps/backlog occur |
| Central query engine down | Scrape normal | May still ingest | Grafana queries fail even while receiver healthy |
| Central ruler failing | Scrape normal | Ingest may be normal | No recorded metrics/alerts |

### 12.3. Buffer and Catch-Up Capacity Math

Suppose:

- Ingest `20,000` samples/second.
- Receiver down for one hour.
- No filtering and WAL retains sufficient data.

Volume needing to be forwarded to catch up:

\[
20{,}000 \times 3{,}600 = 72{,}000{,}000
\]

samples. This figure is **sample count**, not WAL bytes. Actual cost depends on label metadata, compression, native histograms, queue format, and storage implementation.

If the receiver after recovery processes `25,000` samples/s total while new traffic remains `20,000` samples/s, the ideal backlog drain rate is `5,000` samples/s. Thus:

\[
72{,}000{,}000 / 5{,}000 = 14{,}400s = 4h.
\]

This is only an **illustrative model**: retry/backoff, network, throttling, truncated samples, and receiver concurrency can alter actual results significantly. The Agent WAL is not guaranteed to retain a full four hours of data.

### 12.4. Increasing Queues Does Not Fix Everything

`queue_config` parameters such as `capacity`, `max_samples_per_send`, `max_shards`, and backoff affect memory, throughput, and receiver load.

- Increasing shards can increase parallelism, but also raises RAM usage and receiver load.
- Increasing batch size can lower request overhead, but risks larger retry payloads.
- No queue parameter fixes an invalid token/expired TLS cert or an unsupported receiver protocol.
- No queue parameter recreates records already removed by Agent WAL truncation.

Inspect specific metrics and logs before tuning. When a receiver returns 429, raising `max_shards` endlessly can make matters worse.

### 12.5. RPO Must Be Agreed Upon, Not Inferred from WAL

If the business requires "zero telemetry loss even during a 24-hour receiver outage," Agent WAL alone **is not a durability mechanism providing that guarantee**. You need proper backend/HA/failover and buffering strategies, tested under real load, with the RPO documented in the runbook.

**Remote Write does not mean exactly-once ingestion.** Duplicate/out-of-order/loss behavior depends on protocol, queue retries, receivers, and HA deduplication.

## 13. Observing the Agent When It Has No Local PromQL

### 13.1. Observation Data Sources

The Agent exposes self-metrics on `/metrics`. It can self-scrape its own endpoint and send self-metrics centrally; an external monitor can also scrape self-metrics/HTTP health directly if network and permissions permit.

Separate three questions:

1. Is the Agent process running, discovering targets, and scraping?
2. Is the remote-write queue sending, retrying, or building backlog?
3. Has the backend **ingested and made queryable** samples with acceptable freshness?

Question 1 passing does not prove questions 2–3 pass.

### 13.2. Common PromQL Queries at the Backend

If Agent self-scrape and remote write succeed, the backend can see:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

~~~promql
up{job="prometheus-agent"}
~~~

~~~promql
scrape_duration_seconds{job="checkout-api"}
~~~

Metric names/labels can vary across versions; verify `GET /metrics` on the actual Agent and avoid hardcoding every label. `prometheus_remote_storage_samples_pending` hints at backlog but does not always indicate the **age of the oldest sample**; supplement with timestamp/data-freshness/receiver metrics.

### 13.3. Tracking Data Freshness at the Backend

A central query:

~~~promql
time() - timestamp(up{job="checkout-api"})
~~~

measures the age of the sample picked by the instant selector. However, once a metric becomes absent due to lookback/staleness, the expression may **return no series** instead of returning a huge age. To detect prolonged data loss, you need absence checks against a known expected inventory and synthetic external probes.

Do not write an alert containing only `time() - timestamp(...) > 120` thinking it will always catch a completely vanished Agent. When the series is absent, the comparison condition may emit no output.

### 13.4. External Monitors Complement Self-Scrape

If the Agent dies completely, its self-metrics **can no longer self-report**. An external checker can call `/-/ready` and `/metrics` and alert via an independent path. However:

- Ready 200 does not confirm remote write has no backlog.
- A healthy receiver does not prove the Agent can scrape all targets.
- Agent self-metrics increasing does not prove Grafana can query them.
- Only an end-to-end canary at the backend distinguishes the layers.

### 13.5. Minimum Fleet Dashboard

| Panel | Data | Goal |
|---|---|---|
| Agent liveness | External HTTP health / orchestration | Detect process down |
| Target health | `up` by job/instance | Scrape errors |
| Scrape duration & sample count | `scrape_duration_seconds`, `scrape_samples_scraped` | Scrape load |
| Remote pending | `prometheus_remote_storage_samples_pending` | Backlog |
| Remote failures/retries | Remote storage self-metrics | Auth/network/receiver |
| Memory/CPU | Process and Go runtime metrics | Resource pressure |
| Agent WAL disk | Filesystem metrics/logs | Disk full risk |
| Receiver ingest rate | Backend self-metrics | Samples arrived |
| Freshness/canary | Timestamp of known sample | End-to-end |
| Central ruler health | Rule evaluation metrics | Alerting/recording active |

With many agents, group dashboards by cluster, agent identity, and remote destination. Never add request ID/user ID to self-metric labels to distinguish queues.


## 14. Migrating from Server Mode to Agent Mode Without Dropping Old Responsibilities

### 14.1. Components to Inventory First

An existing Prometheus Server may simultaneously:

- Scrape 300 targets across many jobs.
- Run recording rules feeding 20 Grafana dashboards.
- Run alerting rules for availability and latency.
- Store 15 days of data locally.
- Remote write a subset of metrics to a central backend.
- Serve a Grafana datasource pointing directly at `:9090`.

If you simply change the startup flag to `--agent` without preparation, users can **lose query history, recorded metrics, and alerts** even while new scraping/forwarding works.

Before migrating, build an inventory:

~~~text
Server identity / TSDB path:
Scrape jobs, targets, service discovery, relabel rules:
Local query consumers: Grafana, scripts, API clients, federation:
Recording rules and their downstream dependencies:
Alerting rules and Alertmanager routing:
Remote-write destinations, filtering and auth:
Retention/history requirements:
HA/dedup and external labels:
TSDB storage/backups:
Target SLOs and end-to-end latency budget:
~~~

### 14.2. Step 1 — Prepare the Queryable Backend

Verify the backend is capable of:

- Receiving remote write from the Agent with appropriate protocol and auth.
- Retaining metrics per required retention and backup/RPO.
- Querying data via PromQL or the API used by Grafana.
- Running recording/alerting rules via an actual Server/ruler.
- Sending alerts to Alertmanager/notification pipeline.
- Providing needed capacity/monitoring/HA.

**A Remote-Write-only ingestion endpoint is not enough** if the Server previously served queries, evaluated rules, and alerted.

### 14.3. Step 2 — Migrate Rules and Dashboards

Move recording/alerting rules centrally, verifying they **do not depend on local-only metrics the Agent will not forward**. For instance, metrics generated by old recording rules will **no longer be produced by the Agent** after migration; the central system must generate them from raw data.

Switch Grafana datasources from the local Prometheus Server to the central query endpoint; compare critical raw/recorded metrics at the **same UTC timestamp**, accounting for ingest lag, external labels, and HA dedup.

If historical local Server data is needed, plan to keep the old Server in an appropriate read mode or use migration/backfill tools supported by the backend. **Switching to Agent does not automatically copy old persisted TSDB blocks to the remote backend.**

### 14.4. Step 3 — Validate Agent Configuration

- Remove `rule_files`, `alerting`, and `remote_read` from the agent config.
- Retain necessary `scrape_configs`/discovery/relabeling.
- Configure `remote_write` and credentials.
- Define `external_labels` for cluster/replica and check cardinality.
- Run `promtool check config --agent`.
- Choose a separate `--storage.agent.path`; never reuse the Server TSDB path.
- Establish baseline CPU/RAM/disk and probes.
- Ensure the Agent has network reachability to both exporters and receiver.

### 14.5. Step 4 — Canary Rollout, Avoid Double Counting

Test with a small subset of targets. While the Server and Agent scrape the same targets concurrently:

- **Two copies of the same telemetry** may appear at the remote backend.
- If external labels are poorly designed, duplicate/out-of-order issues can arise.
- If distinguishing labels exist but central `sum(...)` queries do not deduplicate, charts can double count.
- Never run aggregate queries across differing label sets and conclude both modes produce the same numbers.

Design tests using backend HA/replica labels or target partitioning so production results are not doubled. Only migrate more targets after verifying ingest correctness and alerts.

### 14.6. Step 5 — End-to-End Verification

A go/no-go checklist:

1. Agent `/-/ready` and targets status healthy.
2. Remote-write pending/errors at acceptable levels.
3. Backend queries new raw metrics with accurate sample timestamps.
4. Central recording rules produce series with proper units/labels.
5. Central alerting rules detect appropriate test incidents.
6. Grafana dashboards query the new source without relying on local Agent queries.
7. Retention and old history have a dedicated plan.
8. External monitoring detects Agent down/receiver down.
9. HA dedup avoids double counting.
10. Rollback plan returns scraping to the old Server if migration fails.

### 14.7. Rollback Is Not Simply Removing `--agent`

Server and Agent use **different data paths and storage formats for different purposes**. If rolling back to Server mode, use `--storage.tsdb.path` with the appropriate Server TSDB directory; **do not treat the Agent WAL as a Server TSDB immediately queryable by flipping a flag**.

To preserve remote data generated while running Agent, query the queryable backend or execute an appropriate restore/migration workflow. During rollback, review source labels/duplicate scrapes to avoid double counting.

## 15. When to Choose Agent and When to Keep Server?

### 15.1. Scenarios Where Agent Usually Fits

- Many edge/Kubernetes clusters requiring central storage and unified view.
- Teams owning only cluster discovery/scraping while another team manages queries/rules.
- Edge with limited CPU/RAM/disk, needing no local querying/alerting.
- Scaling ingestion per cluster or region without running full Servers everywhere.
- Metrics already have a Remote-Write-compatible backend with confirmed HA/retention/ruler.
- Capability to monitor WAN connectivity, WAL buffer, and remote-write backlog.

### 15.2. Scenarios Where Server Usually Fits

- Need **local PromQL queries** when WAN/central backend is down.
- Must run local alerting to meet safety/on-call needs even when disconnected.
- Need local persisted TSDB with multi-day/week retention and offline forensic querying.
- No remote-write receiver/queryable backend meeting requirements exists yet.
- Small target count where operating one Server is simpler than multiple distributed services.
- Dashboards/automation depend directly on Server query/rule/federation endpoints.

### 15.3. Combined Agent + Server Model

You can deploy:

~~~mermaid
flowchart LR
  A["Cluster A Agent"] --> C["Central receiver"]
  B["Cluster B Agent"] --> C
  C --> Q["Queryable storage"]
  Q --> G["Grafana"]
  Q --> R["Central ruler"]
  R --> AM["Alertmanager"]
  L["Local critical metrics"] --> S["Local Server with rules"]
  S --> AM
~~~

Some workloads require both **local critical alerting** and a **global long-term view**. In that case, keep a local Server for metrics/rules with independent SLAs, while Agent/remote write handles other datasets. Partition targets/labels cleanly to prevent unintended duplicate scraping.

### 15.4. Decision Table

| Criterion | Agent | Server |
|---|---|---|
| Only need to forward metrics centrally | Very suitable | Possible, though often extra query/TSDB costs |
| Need local Grafana queries | No | Yes |
| Need local rules/Alertmanager notifications | No | Yes |
| Central WAN unstable for hours | Finite WAL buffer, data loss risk | Can query/store locally per retention |
| Have Remote Write backend & query/ruler | Suitable | Can also remote write |
| Need 30-day local historical querying | No | Must configure matching storage/retention |
| Many edge sites with one central SRE backend team | Helpful | Can be complex with full Servers at every site |
| Just a single standalone lab machine | Usually unnecessary | Simpler |
| Want edge compaction/backfill | No | Choose appropriate storage/rule system |
| Want minimal local storage | Less, though still needs Agent WAL | More due to full TSDB |

**Decision takeaway:** Agent is not strictly "better" than Server; it fits when **query/rule/history duties are intentionally offloaded to another system**.

## 16. Operational Scenarios and Troubleshooting Matrix

### 16.1. Scenario A — Agent Healthy, Grafana Shows No Data

**Observations:**

~~~text
Agent /-/healthy: HTTP 200
Agent /api/v1/targets: checkout-api target UP
Grafana central query: no data
~~~

**Do not conclude** Prometheus/PromQL is broken. Check sequentially:

1. Did the target scrape the right metric name/path?
2. Was the metric dropped by `metric_relabel_configs`?
3. Does `remote_write.url` have the right receiver, TLS/auth?
4. Is `write_relabel_configs` dropping the metric at the destination?
5. Are Remote Write pending/errors and logs increasing?
6. Is the receiver ingesting into the right tenant/namespace?
7. Is the Grafana datasource using the right backend, labels, and time range?

### 16.2. Scenario B — Dashboards Work, Alerts Vanish After Migration

**Common cause:** Previously the Server ran `rule_files` itself; the Agent evaluates no rules. Raw data still reaches the central backend so dashboards work, but there is no central ruler/Alertmanager pipeline.

**Fix:** Move recording/alerting rules to a backend with a query engine; verify evaluation health, dependencies, and Alertmanager routing. Do not try to "enable `rule_files` in Agent."

### 16.3. Scenario C — Two Agents Scraping Double the Request Rate

**Possible cause:** Active-active Agent replicas send identical data with labels not deduplicated by the backend, or a central `sum` sums across the replica label.

**Fix:** Check external labels and backend HA dedup config; inspect raw series/timestamps/labels. Do not arbitrarily strip the replica label to "merge" data.

### 16.4. Scenario D — Receiver Down Then Recovers, History Still Has a Gap

**Possible cause:** Outage exceeded the Agent WAL's retention capacity, old records were truncated, the receiver rejected late samples, or the remote queue has not caught up yet.

**Investigate:** Time series freshness, remote queue metrics, Agent WAL retention flags, disk logs, receiver errors, and outage timestamps. Never treat the WAL buffer as a long-term historical backup.

### 16.5. Scenario E — Agent Fails Startup After Copying Server Config

**Possible log:**

~~~text
field rule_files is not allowed in agent mode
~~~

**Cause:** Server config contains rules/alerting/remote_read incompatible with Agent semantics.

**Fix:** Run `promtool check config --agent agent.yml`, move rules/alerts centrally, and maintain a valid separate Agent config file. Never just add `--agent` while leaving the Server config untouched.

### 16.6. Quick Diagnostic Table

| Symptom | What to distinguish | Where to check |
|---|---|---|
| Query API on Agent doesn't work | Mode limitation, not crash | Mode/flags and central query endpoint |
| Agent UI lacks graph expression browser | Query engine removed | Use Grafana/backend |
| Agent lists targets, backend empty | Scrape vs. forwarding | Remote write metrics + receiver logs |
| `promtool check config` Server PASS, Agent FAIL | Server-only stanzas | `promtool check config --agent` |
| Recording rule output vanished | Rule engine not running on Agent | Central ruler |
| Alerts vanished | No local alert evaluation | Central Alertmanager pipeline |
| Agent WAL path has no Server blocks | By Agent design | `storage.agent.path` and docs |
| `storage.tsdb.retention.time` doesn't fix Agent backlog | Server flag vs. Agent retention | `storage.agent.retention.*` |
| Agent pending rising | Receiver/network/auth/backpressure | Queue metrics, TLS, HTTP status |
| Receiver 429 worsens when raising `max_shards` | Receiver overloaded | Reduce pressure, check capacity/backoff |
| Agent disk fills during remote outage | Finite buffer and growing WAL | Capacity/truncation/outage |
| Agent healthy yet scrape fails | Process health vs. target health | `/api/v1/targets`, scrape metrics |
| Agent UP yet external probe DOWN | Network path/visibility differs | Probe route, readiness, and firewall |
| Grafana double-counts after HA | Wrong labels/dedup | Replica identity, backend dedup |
| Old Server history missing at backend | Agent does not migrate TSDB blocks | Retention/migration plan |
| Agent restarts repeatedly | Startup config, WAL path, probes, OOM | Logs, storage permissions/capacity |
| Self-metrics missing at central | Agent not self-scraping/forwarding or sender failed | Agent `/metrics`, target status, receiver |
| Missing queries after long outage | WAL truncated/lost samples or receiver delayed | Timestamps, age, RPO, and logs |
| Agent consumes too much RAM | Series churn/queue shards/cache | Labels, queue config, process metrics |
| Central ruler computes wrong SLI | Late samples, labels, duplication | Evaluation timestamp, backend ingest delay |
| Query federation fails reading Agent | No local query source | Point federation to queryable backend |


## 17. Controlled Hands-On Exercise: Observing What Is Retained and What Is Stripped

### 17.1. Lab Preparation

This exercise assumes learners have permission to run an isolated Prometheus instance, **not production**. Required:

- A test exporter serving metrics at `checkout-api:8080/metrics` or an equivalent target.
- A Remote Write receiver capable of ingesting data in the lab.
- A queryable backend to run PromQL after ingestion.
- Access to read the Agent's logs, `/metrics`, `status/config`, and `/api/v1/targets`.
- A separate Agent WAL directory, never pointing to a Server TSDB holding important data.
- `prometheus` and `promtool` binaries of the same or compatible versions.

**Do not execute on a shared cluster** without change permissions and a rollback plan. This is a self-guided exercise; no commands have been executed on the learner's machine.

### 17.2. Step A — Write a Valid Agent Config

Use the example in section 7, replacing the placeholder remote URL with the lab receiver and enabling auth/TLS if required by the backend.

Validate:

~~~bash
promtool check config --agent agent.yml
~~~

Goal: confirm the configuration is valid for **Agent mode**. If the file contains forbidden `rule_files`/`remote_read`/`alerting`, the command must fail so you fix it before running.

### 17.3. Step B — Run the Agent in the Lab

~~~bash
./prometheus \
  --agent \
  --config.file=agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
~~~

Ensure no other process uses `./agent-data` and the receiver URL points to the lab. The Agent starts scraping and remote writing per configuration.

### 17.4. Step C — Observe Retained Parts

In another terminal:

~~~bash
BASE='http://127.0.0.1:9095'

curl -fsS "$BASE/api/v1/status/buildinfo"
curl -fsS "$BASE/api/v1/status/config"
curl -fsS "$BASE/api/v1/targets"
curl -fsS "$BASE/metrics"
~~~

Verify:

- Binary/mode matches startup args.
- Config loaded correctly with `scrape_configs`/`remote_write`.
- Test target appears in the active targets list.
- `up`/scrape status indicates whether the target is being collected.
- Remote storage self-metrics can be found as applicable to the version.
- Process status and target status are **two separate things**.

When printing `status/config`, avoid copying secrets or private contents into public reports/tickets.

### 17.5. Step D — Verify Query API Limitations

While Server mode serves PromQL via `/api/v1/query`, the Agent **does not support local querying**. Do not treat errors/unsupported responses as proof the Agent is not scraping. Switch to the backend and query:

~~~promql
up{job="checkout-api"}
~~~

~~~promql
rate(http_requests_total{job="checkout-api"}[5m])
~~~

Results only appear once the target emits metrics, the Agent scrapes, Remote Write sends, the receiver ingests, and the backend has a query engine.

### 17.6. Step E — Verify the Rule Engine Is Stripped

Test **on a copy of the lab config file** by adding `rule_files`, then rerun:

~~~bash
promtool check config --agent agent-with-rules.yml
~~~

The learning objective is seeing the validator reject mode-incompatible configs rather than starting the Agent with invalid rule files. Then place this rule on the **central Server/ruler** and verify the recorded metric/alert at the backend.

### 17.7. Step F — Controlled Receiver Disconnect Check

Only in a **disposable lab**, intentionally stop the receiver or point the test URL to a failing endpoint for a brief window. Observe:

- Targets continue being scraped if the exporter stays up.
- Remote pending/retries rise.
- Agent WAL disk usage grows within workload bounds.
- Backend lacks new samples or lags.
- After recovery, backlog shrinks and samples can be backfilled.

**Do not prolong the outage excessively** just to test WAL limits on systems holding important data. Never delete `agent-data` or WAL when the receiver fails to ingest.

### 17.8. Step G — Conclude the Lab with a Behavioral Contract

Complete the table:

| Verification | Agent expectation | Where verified |
|---|---|---|
| Target scrape | Yes | Targets/status/self-metrics |
| Service discovery | Yes | Discovery UI/API |
| Metric relabeling | Yes | Config + samples at backend |
| Remote Write forwarding | Yes | Agent queue + backend receive |
| Short-term buffer on receiver error | Bounded | Agent WAL/logs |
| Local PromQL query | No | Mode capability |
| Local recording rules | No | Validator/rule engine |
| Local alerting rules | No | Validator/rule engine |
| Grafana querying | At backend | Central datasource |
| Alert notifications | Central evaluator + Alertmanager | Central monitoring |

## 18. Exercises with Answers

### Exercise A — Does the Agent Still Scrape?

Does Agent mode continue sending HTTP GET requests to exporters?

**Answer:** **Yes**. It preserves service discovery and pull scrape semantics. The Agent does not turn exporters into push clients; **Remote Write is the outbound push** after scraping.

### Exercise B — Local Querying

You point a Grafana datasource to the Agent HTTP port and run `rate(http_requests_total[5m])`. What happens?

**Answer:** The Agent does not support local PromQL queries. Grafana must point to a queryable backend that ingested the samples. The Agent targets UI may still work even when the query endpoint is unsupported.

### Exercise C — Switching Server to Agent and Keeping Rules

The old Server used `rule_files` to compute `job:requests:rate5m`. You switch to `--agent` and keep the same YAML. Will the recorded metric still be generated on the Agent?

**Answer:** **No**. The Agent does not run recording rules; `rule_files` is invalid per the current validator. Move the rule to a central Server/ruler.

### Exercise D — Does Alertmanager Replace the Rule Evaluator?

The Agent sends raw metrics to a central receiver, and Alertmanager is running. Will `up==0` alerts fire automatically?

**Answer:** **No**. Alertmanager does not evaluate PromQL. You need a rule evaluator (Prometheus Server/ruler) centrally to generate alerts and send them to Alertmanager.

### Exercise E — Has Local Storage Disappeared Completely?

The Agent does not use a full Server TSDB. Does that mean it writes zero local files?

**Answer:** **False**. The Agent has its **own Agent WAL** for buffering/retrying remote write; it merely lacks full local TSDB blocks/index for querying.

### Exercise F — Mode-Appropriate Flags

You need to set the Agent's buffer storage path. Choose `--storage.tsdb.path` or `--storage.agent.path`?

**Answer:** `--storage.agent.path`. `--storage.tsdb.path` is for Server mode and does not turn persisted Server blocks into an Agent WAL.

### Exercise G — 2-Hour or 4-Hour Buffer?

The Agent Mode docs mention roughly a two-hour buffer; current CLI has `storage.agent.retention.max-time` defaulting to 4h. Can you promise every sample stays safe for a full 4 hours when the receiver is down?

**Answer:** **No**. Docs/semantics vary across releases, and storage/queues/truncation have limits. Inspect flags on the actual binary, measure WAL/backlog/disk, and define a clear RPO.

### Exercise H — Receiver Down While Targets Are UP

Targets scrape cleanly for 20 minutes, yet no new metrics appear centrally. Is the exporter broken?

**Answer:** Not necessarily. The remote write queue/retries/receiver/auth may be failing. Check sender metrics/HTTP statuses, logs, and receiver. Distinguish scrape success from forwarding success.

### Exercise I — Two HA Agents

Agents A and B scrape the same target, sending the same metric name/labels. Will the backend always deduplicate accurately?

**Answer:** **No**. You need a receiver/backend with an HA dedup policy and proper external/replica labels. Otherwise, double counting or duplicate/out-of-order sample rejections can occur.

### Exercise J — Sharding Loses One Agent

Targets are split A/B; Agent A goes down while Agent B stays up. Will Agent B automatically take over scraping A's targets?

**Answer:** **No guarantee**. Only if discovery/sharding/failover logic is explicitly designed and operated for that purpose.

### Exercise K — Old Server Still Has 15 Days of History

After migrating to Agent, is the old Server's local TSDB automatically pushed to the remote backend?

**Answer:** **No**. New Agent forwarding only processes samples moving through the Agent pipeline. Old history requires a separate retention/query migration/backfill plan if needed.

### Exercise L — Validating Config for Agent Mode

What command verifies a config is Agent-compatible?

**Answer:**

~~~bash
promtool check config --agent agent.yml
~~~

The default Server check may accept `rule_files` configs that the Agent will reject.

### Exercise M — Same Binary, Different Mode

Do you have to download a new set of exporters or a separate Agent binary to run Prometheus Agent?

**Answer:** No. Agent is an operational mode of the **Prometheus binary**, enabled with `--agent` on current versions. Exporters/clients still follow the familiar scrape model.

### Exercise N — Is a Remote Write Receiver a Grafana Datasource?

An HTTP receiver only accepts Remote Write requests and has no query API. Can you use that URL as a PromQL datasource in Grafana?

**Answer:** **Not automatically**. You need a queryable backend supporting PromQL/compatible query APIs. Ingesting samples and querying are two distinct capabilities.

### Exercise O — Monitoring the Agent When It Dies

The Agent self-scrapes `/metrics` and ships self-metrics centrally. If the Agent goes down completely, can it send a new metric announcing it is down?

**Answer:** No. You need external probes/inventory and independent alerting; never rely solely on samples forwarded by the Agent before it died.

### Exercise P — Backlog Calculation

The Agent ingests 20,000 samples/s; the receiver goes down for one hour with no data loss. Approximately how many samples need catching up?

**Answer:** `20,000 × 3,600 = 72,000,000` samples. This is not WAL byte size and excludes extra metadata. If the buffer was truncated, the actual remaining volume to send may be lower due to loss.

### Exercise Q — Catch-Up Rate

The receiver handles 25,000 samples/s while new traffic is 20,000/s. How long does a 72-million-sample backlog take under an ideal model?

**Answer:** Net drain = 5,000 samples/s; `72,000,000 / 5,000 = 14,400 seconds = 4 hours`. There is no guarantee WAL retention lasts long enough for this backlog or that throughput stays constant.

### Exercise R — Dropping Debug Metrics

A metric has a `request_id` label changing on every request. Can the Agent use `metric_relabel_configs` to drop the metric before the Agent WAL?

**Answer:** Yes, once verified unnecessary. However, doing so does not eliminate the cost of the exporter building the scrape payload or the Agent parsing the response body. Prefer fixing instrumentation at the source; if dropping labels instead of metrics, avoid identity collisions.

### Exercise S — Choosing Agent or Server

A team requires local PromQL viewing and alerting even during a six-hour WAN disconnect. Which mode fits better?

**Answer:** **Server mode** or an architecture keeping a local Server for critical data/rules. Standalone Agent WAL does not serve local PromQL/alerting and does not guarantee an infinite buffer.

### Exercise T — Troubleshooting Chain for Grafana No-Data

The Agent shows the target UP and the receiver appears operational, yet Grafana has no metrics. List at least five checks.

**Answer:** Metric/target name; metric relabeling; write relabeling; remote-write pending/errors/TLS/auth; receiver tenant/ingest logs; label contract/external labels; query datasource/time range; central storage/indexing; HA dedup. Do not conclude simply that "the Agent has a query bug."


## 19. Production Checklist When Choosing Agent Over Server

### 19.1. Architecture and Data Contract Checks

- [ ] Identified all roles of the old Server: scraping, local TSDB, querying, rules, alerts, federation, remote write.
- [ ] Selected a **remote-write-receiving backend**, not just any HTTP URL.
- [ ] Backend provides a **storage/query API** meeting Grafana and PromQL needs.
- [ ] Have an appropriate rule evaluator/ruler to run recording/alerting rules.
- [ ] Alertmanager is wired to an **actual rule evaluator**, not expecting the Agent to send alerts.
- [ ] Have central retention, backup, RPO, and historical query plans.
- [ ] Have a migration or dedicated serving plan for old local Server history.
- [ ] Verified receiver protocol version, auth, TLS, tenant/namespace, and ingest limits.
- [ ] Have an independent monitoring system to report Agent down or backend data loss.

### 19.2. Verifying Retained Components

- [ ] Service discovery works with proper permissions and namespaces.
- [ ] `scrape_configs`, `relabel_configs`, and `metric_relabel_configs` validated in Agent mode.
- [ ] Exporters are still **pulled** using `scrape_interval`/`scrape_timeout` and proper auth/TLS.
- [ ] Required metric labels are not dropped or collided by relabeling.
- [ ] `remote_write` has valid URL and credentials, and the receiver actually ingests data.
- [ ] `write_relabel_configs` drops only intended data without losing SLIs/alerts.
- [ ] `external_labels` identifies cluster/replica accurately without invalid duplicates/out-of-order.
- [ ] Agent self-metrics/status/targets can be observed with proper authorization.
- [ ] Measuring scrape sample volume, label cardinality, and churn, not just health status.

### 19.3. Verifying Stripped Components

- [ ] Grafana is not designed to call `/api/v1/query` on the Agent.
- [ ] No `rule_files` kept in Agent configuration.
- [ ] Not expecting the Agent to evaluate recording rules or fire alerting rules.
- [ ] Not configuring `remote_read` as a substitute for local Agent querying.
- [ ] Not treating the Agent WAL as a full local TSDB for history.
- [ ] Not using `storage.tsdb.path` or Server retention flags to configure Agent storage.
- [ ] Not confusing a working Targets/status web UI with a working PromQL engine.
- [ ] Migrated prior recording/alerting rules to the new system and verified outputs.

### 19.4. Startup, Version, and Validation

- [ ] Verified version via `prometheus --version` and `--agent` flag in `--help`.
- [ ] Not copying `--enable-feature=agent` from historical docs without checking the binary.
- [ ] Run `promtool check config --agent agent.yml` before rollout.
- [ ] `--storage.agent.path` points to a dedicated Agent directory, not a Server TSDB path.
- [ ] Intentionally specified web listen address/port with matching network policies and TLS/auth.
- [ ] Loaded config, flags, and build/version verified after startup or reload.
- [ ] Not treating Agent `/-/ready` 200 as proof remote write/receiver/query are all healthy.
- [ ] Not enabling lifecycle/admin APIs merely to inspect status.

### 19.5. WAL, Backpressure, and Remote Write Monitoring

- [ ] Checked which `storage.agent.retention.*` flags the actual version supports and their runtime values.
- [ ] Not treating 2h or 4h as a guaranteed buffer SLA across all scenarios.
- [ ] Measured samples/s, WAL disk usage, backlog, memory, and retry rates when the receiver is slow.
- [ ] Remote-write queues have capacity/shards suited to both Agent and receiver.
- [ ] Have alerts/blackbox checks for receiver unreachable, Agent down, data age, and disk pressure.
- [ ] RPO for prolonged disconnects agreed upon with data consumers.
- [ ] Never manually deleting/truncating Agent WAL to resolve backlogs or auth errors.
- [ ] Upon receiver recovery, monitoring catch-up progress rather than just HTTP 200.
- [ ] Have a plan for handling lost or duplicate samples during failover/HA.

### 19.6. HA and Migration

- [ ] Explicitly chose active/active scraping or sharding, with matching failover strategy.
- [ ] Backend HA dedup matches replica labels and policy verified via raw/query checks.
- [ ] No two Agents write to the same Agent WAL data path.
- [ ] Canary rollout designed to avoid double-counting production data.
- [ ] Alerts/rules/dashboards migrated and tested at the same UTC timestamps.
- [ ] Rollback plan does not assume Agent WAL converts to a Server TSDB with one flag.
- [ ] Not cutting over all traffic before central queries, rules, and data freshness meet requirements.
- [ ] Documented owner/capacity/cost for remote receiver, ruler, Grafana, and Agent fleet.

**Key takeaway to remember:** Prometheus Agent **retains discovery, target/metric relabeling, pull scraping, and remote write**, while **stripping local PromQL queries, full queryable TSDB, recording rules, alerting rules, and remote read**. It uses a **bounded Agent WAL** to forward samples rather than serve as local history storage. To succeed with Agent, first design the **receiver + storage/query + central rules/alerts + HA/monitoring**, then migrate the Server to the new mode.

## References

1. [Prometheus — Agent Mode: retained scraping, removed querying/rules, Agent WAL](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
2. [Prometheus — Command line: --agent, --storage.agent.path, retention flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
3. [Prometheus — promtool check config --agent](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
4. [Prometheus — Configuration: scrape_configs, relabel_configs, remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
5. [Prometheus — Remote write tuning: queue shards, backlog, and series cache](https://prometheus.io/docs/practices/remote_write/)
6. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
7. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
8. [Prometheus — HTTP API: targets, status, build info, and query APIs](https://prometheus.io/docs/prometheus/latest/querying/api/)
9. [Prometheus — Management API: healthy, ready, reload](https://prometheus.io/docs/prometheus/latest/management_api/)
10. [Prometheus — Storage: local TSDB, WAL, blocks, retention](https://prometheus.io/docs/prometheus/latest/storage/)
11. [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
12. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
13. [Prometheus — External labels and metric labels in the data model](https://prometheus.io/docs/concepts/data_model/)
14. [Prometheus — Instrumentation and cardinality best practices](https://prometheus.io/docs/practices/instrumentation/)
15. [Prometheus — Feature flags and version-specific behavior](https://prometheus.io/docs/prometheus/latest/feature_flags/)
16. [Prometheus Blog — Introducing Agent Mode (2021), for historical context](https://prometheus.io/blog/2021/11/16/agent/)
17. [Prometheus — Querying basics, labels, and lookback/staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
18. [Prometheus — PromQL operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)

**Version note:** Agent Mode evolved from its experimental phase with `--enable-feature=agent` to the `--agent` flag in current CLIs. The Agent Mode page summarizes a temporary buffer of roughly two hours, while current CLI docs specify `--storage.agent.retention.min-time` and `max-time` with their respective defaults. Therefore, **prioritize `--help`/flags, loaded config, and docs for the exact deployed version**, rather than picking retention figures from a historical example. Illustrative content and thresholds in this lesson are not measured benchmarks or configurations applied to any specific production system.
