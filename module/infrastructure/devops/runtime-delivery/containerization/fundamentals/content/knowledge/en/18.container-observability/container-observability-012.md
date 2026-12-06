# Boundaries Between CLI Observation and Centralized Metrics or Log Collection Systems

## Context and Objectives

When a container fails, operators typically start with commands such as `docker ps`, `docker inspect`, `docker stats`, `docker logs`, or `kubectl describe`. These commands provide immediate answers about current state: whether a container is running, what exit code its last run returned, what recent logs say, and current CPU and memory levels.

However, CLI commands only see data still available from the runtime, node, or API server at query time. A finished run may no longer appear in container listings; events may have expired from buffers; `docker stats` numbers represent a single moment; local logs may have rotated away or vanished when a node was replaced. When an incident occurs at midnight or impacts multiple replicas across multiple nodes, logging into machines individually and running manual commands cannot produce a unified history.

Centralized observability systems solve a different problem: continuously collecting telemetry from many workloads, storing data over time, aggregating by service and environment, visualizing trends, firing alerts, and supporting post-incident analysis. Metrics show how a system changes over time; logs record detailed events; traces connect operations across components within a single request.

The two layers complement each other:

- **CLI** excels at quick checks, testing a specific hypothesis, and interacting directly with a runtime or cluster.
- **Centralized systems** excel at continuous monitoring, historical comparisons, anomaly detection, multi-node investigations, and sharing evidence across operations teams.

This lesson belongs to the **Observing Operational State, Logs, and Traces** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module teaches how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles.

After completing this lesson, you will be able to:

- Distinguish point-in-time CLI observation from continuously collected telemetry.
- Understand time, scope, and retention limits of `docker logs`, `docker stats`, `events`, and `kubectl`.
- Choose metrics, logs, or traces for specific operational questions.
- Describe telemetry pipelines shipping metrics and logs from containers to centralized backends.
- Understand the roles of Prometheus, exporters, the OpenTelemetry Collector, and log agents.
- Design metric labels while avoiding high cardinality and unnecessary data.
- Combine CLI tools with dashboards, alerts, and historical telemetry during incidents.
- Establish retention, access controls, and data protection for observability data.
- Recognize failures inside the observability pipeline itself.
- Build an operational workflow from alert detection to runtime verification and postmortem.

## What Kind of Evidence Does the CLI Provide?

The CLI is a direct control interface to the Docker Engine, container runtime, Kubernetes API, or node operating system. It is valuable because it responds immediately during active troubleshooting without requiring a separate metrics or logging platform.

### Docker CLI

Commonly used commands:

    docker ps -a
    docker inspect api
    docker stats --no-stream
    docker logs --tail 200 --timestamps api
    docker events --since 30m
    docker top api
    docker system df

Each command answers a specific set of questions:

| Command | Primary Data | Best Suited Questions |
|---|---|---|
| `docker ps -a` | Container state, image, uptime | Which containers are running or stopped? |
| `docker inspect` | Configuration, state, mounts, network, health, metadata | With what configuration was the container created? |
| `docker stats` | Current CPU, memory, network I/O, block I/O | How much resource is being consumed right now? |
| `docker logs` | stdout/stderr lines provided by the logging driver | What messages did the app emit recently? |
| `docker events` | Recent daemon lifecycle events | When did the container start, die, get killed, or restart? |
| `docker top` | Processes running inside the container | Which processes currently exist? |
| `docker system df` | Disk usage of images, containers, volumes, build cache | How much storage is Docker consuming? |

These commands do not form a unified historical datastore. They query the live runtime or whatever local data remains on the host.

### Kubernetes CLI

In Kubernetes, `kubectl` queries the API server and whatever metrics/log sources the cluster exposes:

    kubectl get pods -A
    kubectl describe pod api-7c9d
    kubectl logs api-7c9d -c api --tail=200
    kubectl logs api-7c9d -c api --previous
    kubectl get events -A --sort-by=.lastTimestamp
    kubectl top pods -A
    kubectl top nodes

Their capabilities and limits:

| Command | Primary Data | Key Limitations |
|---|---|---|
| `kubectl get` | Current object state from the API | Not a history of every state transition |
| `kubectl describe` | Object details and retained related events | Events have bounded retention |
| `kubectl logs` | Container instance logs held by the runtime | Does not replace long-term log archiving |
| `kubectl logs --previous` | Logs from the prior container instance after restart | Available only if the runtime still retains them |
| `kubectl get events` | Cluster events within the retention window | Events expire or get compacted |
| `kubectl top` | Recent CPU/memory via Metrics API | Depends on `metrics-server`; not long-term time series |
| `kubectl get ... -o yaml/json` | Object spec and status | Reflects current API state, not full change history |

`kubectl top` typically relies on the Metrics API backed by `metrics-server`. It provides short-lived metrics for immediate observation and autoscaling, not long-term metric storage. Multi-day charts, release comparisons, or historical queries require a dedicated time-series backend.

### CLI Commands Answer Narrow Questions Well

For example, if a container just exited, `inspect` reveals `ExitCode`, `OOMKilled`, `StartedAt`, and `FinishedAt`. `docker logs` reveals messages before exit. `docker events` shows `die` or `oom` events if still inside the event buffer.

When a Pod is not Ready, `kubectl describe` surfaces conditions, restart counts, and events like failed scheduling, image pull failures, or probe failures. `kubectl logs --previous` can show the prior instance's logs.

These are effective initial triage steps. Yet if you need to know when CPU started rising, whether memory climbed steadily for three hours before crashing, which release triggered an error rate spike, or whether replicas on other nodes show identical symptoms, standalone CLI commands lack the history and aggregation required.

## Inherent Limitations of CLI Observation

### Point-in-Time Data

`docker stats` and `kubectl top` provide snapshots or near-instantaneous figures. If CPU spikes for 20 seconds and subsides, an operator running the command afterward misses the peak.

A single measurement does not show:

- Normal service baseline.
- Upward or downward trends.
- Peaks that occurred before the query.
- When an anomaly began.
- Correlations with releases, traffic shifts, or config changes.

Answering those questions requires periodic collection and time-series storage.

### Narrow Scope

CLI commands typically target one daemon, one host, one namespace, or one object. Loops or scripts can query multiple containers, yet aggregating data, synchronizing clocks, enforcing access control, and storing output remain manual burdens.

In clusters spanning hundreds of nodes and thousands of Pods, manual commands cannot yield a consistent overview. Centralized systems ingest data across nodes and allow filtering by cluster, namespace, workload, service, or version.

### Runtime- and Node-Dependent Retention

Local logs rotate away, containers get deleted, or nodes get replaced. Docker events have bounded buffers. Kubernetes events expire after a limited retention window. Previous container logs exist only while the runtime still keeps them.

When investigating an incident from last week, node-local data may already be gone. Centralized systems must ingest telemetry before local eviction and enforce appropriate retention policies.

### No Continuous Baselines or Alerting

CLI commands do not watch thresholds 24/7. Operators can script periodic checks, yet without a scheduler, persistent store, threshold evaluator, and notification router, outages happen unseen between checks.

Metrics backends compute rates, percentiles, and error ratios against baselines. Alerting engines continuously evaluate rules and page on-call responders.

### Hard to Correlate Across Signal Types

A lone error log line does not tell you the service-wide error ratio. A high CPU metric does not show which request caused the load. A slow trace can pinpoint which downstream service stalled.

While CLI commands can pull individual sources, operators must manually stitch together timestamps, container IDs, Pods, nodes, and releases. Centralized observability platforms link metrics, logs, and traces via consistent service identities, labels, trace IDs, and synchronized timestamps.

### Dependent on Node Access and Node Health

Logging into nodes or querying Docker sockets typically requires elevated privileges. When a node hangs, fills its disk, or its daemon stops responding, local CLI tools may become unreachable. Telemetry already shipped to an external backend remains intact for investigation as long as the pipeline delivered it beforehand.

## Metrics, Logs, and Traces Answer Different Questions

Observability is not a single data type. Three primary signals reinforce one another.

### Metrics: Trends and Magnitude

Metrics are structured numeric measurements collected periodically with labels. Examples:

- Container or service CPU usage.
- Memory working set.
- Requests per second.
- Error request ratio.
- Latency histograms.
- Restart counts.
- Queue depth.
- Available filesystem space.

Metrics answer:

- Is the service running slower than normal?
- When did the error rate start rising?
- Did memory grow steadily before the container OOM-killed?
- Is a node experiencing CPU saturation or disk pressure?
- Did p95 latency shift after the latest release?

Metrics are much more storage-efficient than logs for long-term trends, though they lack per-request context.

### Logs: Discrete Events and Detailed Context

Logs are timestamped event records. A log record can carry timestamp, severity, service, message, trace ID, and structured attributes.

Logs answer:

- At which step did a specific request fail?
- Which exception did the application throw?
- What error code did the database return?
- What did the container print right before restarting?
- Which user or job failed, where legitimately logged?

Logs can grow very large and may contain sensitive data. Configure log levels, sampling, redaction, and retention carefully.

### Traces: Request Execution Paths

Distributed traces link spans across multiple services, where each span captures an operation and its duration. Traces answer:

- Which service introduced latency for a request?
- Was time spent in the database, cache, or a downstream API?
- Which components did a request traverse?
- Which span originated an error?

Traces do not replace metrics or logs. Metrics reveal scope and trends; logs capture detailed events; traces connect operations across a request.

### Signal Selection Guide

| Question | First Signal to Check | CLI Assistance |
|---|---|---|
| Is the container currently running? | Runtime state | `docker ps`, `kubectl get` |
| What is current CPU/memory usage? | Recent metrics | `docker stats`, `kubectl top` |
| How did memory grow over 6 hours? | Time-series metrics | CLI measures current state only unless sampled externally |
| Which error occurred on a specific request? | Logs and traces | `docker logs`/`kubectl logs` for retained logs |
| Which release spiked error rates? | Metrics + deployment events + logs | CLI verifies current release/objects |
| Which downstream service slowed a request? | Distributed traces | CLI inspects service state |
| Does a node have disk pressure? | Node metrics and events | `kubectl describe node`, `df` on node |

## Centralized Telemetry Collection Architecture

A centralized system typically spans instrumentation or runtime sources, collectors/agents, transport, storage, and query/alerting.

    Container / Application / Node
          |              |
          |              +-- Runtime and host metrics
          |
          +-- Application metrics, logs, traces
                         |
                         v
                 Node or sidecar agent
                         |
                         v
                 Collector / gateway
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
          Metrics      Logs       Traces
          backend     backend     backend
             |           |           |
             +-----------+-----------+
                         |
                         v
                Dashboard / Query
                         |
                         v
                 Alerting / On-call

You do not necessarily need three separate backend products. A unified platform may handle multiple signals, yet storage, querying, and retention still differ by signal type.

### Metric Sources

Common metric sources include:

- Application instrumentation: request counts, errors, latencies, and business metrics.
- Runtime/container metrics: CPU, memory, network, block I/O, and container states.
- Node exporters or agents: CPU, memory, filesystems, disks, network, and kernel metrics.
- cAdvisor or equivalents: per-container/cgroup resource usage.
- `kube-state-metrics`: Kubernetes object states such as Deployments, Pods, Jobs, and resource requests/limits.
- Metrics from databases, queues, ingress controllers, proxies, and dependencies.

Installing an agent alone does not provide every metric. Applications must instrument key business behaviors; runtime metrics alone cannot tell you successful order counts or per-endpoint error ratios.

### Log Sources

Logs originate from:

- stdout/stderr captured by the container runtime.
- Log files created by applications or daemons.
- Kubernetes CRI log files on nodes.
- API server or platform audit logs.
- Proxy, ingress, database, and external system logs.

Node agents like Fluent Bit, Vector, or the OpenTelemetry Collector read logs, parse formats, attach metadata, and ship them to backends. Agents must track file rotation, offsets, retries, and buffers to avoid losing or duplicating records.

### OpenTelemetry Collector

The OpenTelemetry Collector receives, processes, and exports telemetry. A pipeline consists of:

- Receivers: ingest OTLP, Prometheus scrapes, or log streams.
- Processors: batch, filter, transform, enrich resource attributes, and redact data.
- Exporters: ship metrics, logs, or traces to backends.
- Extensions: health checks, authentication, or operational utilities.

Collectors run as node-level agents or centralized gateways. Node agents read local sources and attach host metadata; gateways enforce central policies, batching, and routing. Size collector CPU, memory, and buffers carefully, as collectors themselves can become overloaded.

### Prometheus and Time-Series Metrics

Prometheus scrapes metric endpoints periodically, stores time series, and exposes PromQL for querying. Targets can be application endpoints or exporters.

Abbreviated config example:

    scrape_configs:
      - job_name: api
        scrape_interval: 15s
        static_configs:
          - targets:
              - api:8080

In Kubernetes, service discovery dynamically discovers Pods or Services using labels and annotations. Avoid hard-coding static targets for dynamic Pod sets when platform service discovery is available.

Prometheus can evaluate alerting rules and route alerts to Alertmanager. At scale or across multiple clusters, remote write, federation, or Prometheus-compatible backends support long-term retention and cross-region querying.

## Structured Metrics and the Cardinality Problem

### What Is a Time Series?

A time series is uniquely identified by a metric name and a set of labels. Example:

    http_requests_total{service="api",method="GET",status="200"}

Each unique label combination creates a separate series. As combinations multiply, series count—and memory, storage, ingestion, and query costs—grow accordingly.

### Avoiding High-Cardinality Labels

Avoid using near-unique per-request values as metric labels:

- `user_id`
- `email`
- `request_id`
- `trace_id`
- Full URLs with dynamic IDs
- `session_id`
- Client IP addresses if the value space is huge without clear need

Those identifiers belong in logs or traces, which handle high-cardinality data differently. Metric labels should hold bounded sets such as service, method, status class, region, or operation type.

For instance, instead of:

    http_requests_total{user_id="928374",request_id="abc..."}

use:

    http_requests_total{service="api",method="GET",status_class="2xx"}

Unbounded cardinality drives up backend costs and can trigger ingestion rejections. Review labels before introducing new metrics to production.

### Choosing Useful Metrics

Common operational metric types:

- Counter: cumulative totals of requests, errors, restarts, or messages.
- Gauge: current active connections, memory usage, or queue depth.
- Histogram: distributions of latencies or request sizes.
- Summary: client-computed quantiles, which have aggregation limits across instances.

For latency, histograms aggregate cleanly across multiple replicas to compute percentiles. Choose bucket boundaries aligned with target response times.

## Centralized Logs: Collection, Parsing, and Storage

### Node Agents

A log agent tails CRI/Docker log files, parses records, and ships them to a collector. In Kubernetes, agents commonly deploy as a DaemonSet so every node hosts one instance.

An agent must:

- Read logs from runtime paths.
- Track inodes and offsets across rotations.
- Enrich records with cluster, namespace, Pod, container, and node metadata.
- Parse JSON or application log formats.
- Redact tokens, passwords, and personal data.
- Batch and retry when the backend is briefly unreachable.
- Bound buffers so the agent never fills node disks.

If an agent spools to disk, apply quotas and alerts to the spool directory. If it buffers solely in memory, an agent restart drops unsent logs.

### Log Backends

Common backends include:

- Loki: indexes stream labels and queries log content.
- Elasticsearch/OpenSearch: indexes log fields for search and analytics.
- Cloud provider logging backends.
- Unified observability platforms combining logs, metrics, and traces.

Select backends based on log volume, ingest rate, query patterns, retention, access controls, cost, and operational effort—not technology buzzwords.

### Structured Logs

Structured logs improve querying and correlation. JSON example:

    {
      "timestamp": "2026-12-01T10:15:30Z",
      "level": "ERROR",
      "service": "api",
      "version": "2.4.1",
      "message": "database connection failed",
      "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
    }

`service`, `version`, and `trace_id` link logs to deployments and traces. Never log credentials, tokens, or full request payloads unnecessarily.

### Retention and Cost

Distinguish retention across tiers:

- Node-local runtime retention.
- Agent buffer/spool retention.
- Hot log backend retention.
- Long-term archive or object storage.

For instance, nodes might keep logs for hours so agents can read them; the log backend retains operational logs for 14 days; critical audit logs follow separate retention rules. This is only an illustrative example; actual durations depend on organizational requirements.

Storage footprint depends on log rate, replica count, record size, compression, index overhead, and retention. Rough estimate:

    Raw size = log bytes/second x retention seconds

Then add overhead for indexes, replication, metadata, and buffers. Base sizing and budgets on measured production rates.

## Dashboards and Alerting

### Dashboards Are More Than Collections of Charts

A good dashboard answers specific operational questions:

- Is the service meeting its SLOs?
- How are request rate, error rate, and latency trending?
- Which replica shows abnormal CPU or memory?
- Did restarts or OOMs spike after a release?
- Which node is running low on disk space?
- Is the logging pipeline experiencing dropped records or backlogs?

Maintain dashboards by service, cluster, and node. Provide template variables for environment, namespace, service, and version so responders narrow scope rapidly.

### Impact-Based Alerting

Avoid paging on every minor metric wiggle. Prioritize alerts reflecting real user or service impact:

- Error ratio exceeding threshold over a sustained window.
- p95/p99 latency breaching SLOs.
- Sudden traffic/throughput drops while upstream demand persists.
- Repeated container restarts or OOMs.
- Node memory or disk pressure.
- Log ingestion lag or dropped records.
- Unreachable metrics scrape targets.

Every alert should include a clear name, severity, impact summary, condition, hold duration, linked dashboard, and runbook.

### Example Prometheus Alert Rule

    groups:
      - name: api-alerts
        rules:
          - alert: ApiHighErrorRate
            expr: |
              sum(rate(http_requests_total{service="api",status=~"5.."}[5m]))
              /
              sum(rate(http_requests_total{service="api"}[5m]))
              > 0.05
            for: 10m
            labels:
              severity: page
            annotations:
              summary: API error rate is high
              description: More than 5 percent of API requests failed.

This is an illustrative example. Verify metric existence, label accuracy, and divide-by-zero behavior; production rules must handle zero-traffic periods and scope services explicitly.

## Combining CLI Tools with Centralized Systems During Incidents

An effective workflow starts from centralized signals and uses CLI tools to verify at the source.

### Step 1: Receive an Alert or Spot an Anomaly on a Dashboard

For example, an alert fires showing `api` error rate spiking after a deployment. Dashboards show:

- When errors began rising.
- Running version.
- Affected namespace and cluster.
- Failing replica count.
- CPU, memory, and latency over the same window.

Metrics establish scope and timeline before logging into any node.

### Step 2: Search Logs by Service, Version, and Trace ID

Query the log backend for exceptions in that exact window. If logs carry trace IDs, inspect the corresponding trace to see which service failed or stalled.

Never begin by downloading logs from every container. Filter by time, service, severity, and trace ID to eliminate noise.

### Step 3: Verify Runtime State with `kubectl` or Docker CLI

Kubernetes example:

    kubectl get pods -n production -o wide
    kubectl describe pod api-7c9d -n production
    kubectl logs api-7c9d -n production -c api --tail=200
    kubectl get events -n production --sort-by=.lastTimestamp

Docker example:

    docker ps -a
    docker inspect api
    docker stats --no-stream api
    docker logs --tail 200 --timestamps api

CLI tools confirm whether the live Pod/container matches the expected image, config, restart count, health state, and local logs on the node.

### Step 4: Inspect the Node When Infrastructure Signals Appear

If metrics indicate disk pressure or memory pressure, inspect the node using OS and runtime tools:

    df -h
    df -i
    free -m
    docker system df

In Kubernetes, check node conditions and events:

    kubectl describe node NODE_NAME
    kubectl get events -A --sort-by=.lastTimestamp

CLI tools reveal live node-level state; centralized metrics show when pressure began and how many workloads are affected.

### Step 5: Document Findings and Update Runbooks

After resolution, record the timeline, root cause, blast radius, involved release, supporting metrics/logs/CLI evidence, and remediation actions. If critical telemetry was missing, add instrumentation or collector coverage for future incidents.

## Centralized Systems Also Have Limitations

Never treat dashboards as infallible truth. Telemetry pipelines can lose or delay data.

### Scrape Gaps and Ingestion Delays

Metrics go unscraped if targets are down, networks fail, or Prometheus overloads. Logs arrive late when agent queues or retries back up. A flat gap on a dashboard does not mean the workload generated no events.

Monitor:

- Scrape success and scrape duration.
- Target availability.
- Collector queue depth.
- Exporter retries and failures.
- Log ingestion lag.
- Dropped log records.
- Backend storage saturation.

### Clock Skew

If node and backend clocks drift, log and trace timelines become misaligned. Enforce NTP or platform time synchronization, and retain both source and ingestion timestamps when supported.

### Sampling and Dropped Data

Trace sampling saves cost, yet aggressive sampling can drop failing requests unless configured properly. Log sampling drops repetitive lines. Metric aggregation hides single-instance spikes.

Understand active sampling policies and ensure important errors are preserved—for example, using tail-based sampling keyed on errors or high latency where supported.

### The Backend Is an Operational Dependency

If the observability backend goes down, applications may keep running while operators fly blind. Agents and collectors need bounded buffers and retries; unbounded queues can fill disks or exhaust memory. Set up alerts for the observability backend and its pipeline health.

### Missing or Misapplied Labels

Metrics missing accurate `service` or `version` labels cannot be linked cleanly to deployments. Logs lacking standard timestamps or container metadata become hard to search. Standardize resource attributes and naming conventions before scaling out.

## Security and Governance for Observability Data

Telemetry can capture usernames, IP addresses, URLs, payloads, SQL queries, tokens, or internal metadata. Govern it according to its sensitivity.

- Redact credentials and personal data before export.
- Restrict query access by team, namespace, and environment.
- Encrypt transport between agents, collectors, and backends.
- Require authentication for scrape endpoints and OTLP receivers where needed.
- Never expose metrics endpoints to public networks without access controls.
- Enforce retention based on operational need, regulations, and cost.
- Audit sensitive data queries and exports.
- Avoid labels that expose identifying information.
- Separate audit/security logs from routine debug logs when retention policies differ.

Never dump full environment variables or request bodies into logs merely to make debugging easier.

## Choosing Between CLI and Centralized Systems

| Scenario | Where CLI Fits | Where Centralized Systems Fit |
|---|---|---|
| Check if a container is running | `docker ps` | Workload status dashboards give fleet overview |
| Read logs from the last few minutes | `docker logs` or `kubectl logs` | Log explorer when filtering across many replicas |
| Investigate an incident from yesterday | Useful only if source data still remains | Metrics/log backends with configured retention |
| Compare before and after a release | Requires manual capture and comparison | Dashboards keyed by version/deployment markers |
| Monitor 100 nodes continuously | CLI scripts hit operational limits | Agents, collectors, and centralized backends |
| Verify a single container's config | `docker inspect` or `kubectl get` | Backends storing config/deployment metadata |
| Alert when error rates spike | CLI cannot page on-call 24/7 | Continuous alerting engines |
| Debug node syscalls or filesystems | CLI/node tools required | Centralized telemetry points to which node needs inspection |
| Trace a request across multiple services | Manual logs are hard to stitch together | Distributed tracing backends and trace IDs |
| Verify the telemetry pipeline isn't losing data | Inspect agents/collectors directly | Pipeline health dashboards |

Select based on the question and time horizon. CLI tools are not obsolete; they remain the direct runtime verification layer. Centralized systems do not replace low-level runtime inspection.

## Practice Lab: Investigating a Service Using Both CLI and Telemetry

The goal is to distinguish point-in-time data from historical data, then combine both to explain an incident.

### Step 1: Check Runtime via CLI

With Docker:

    docker ps -a
    docker stats --no-stream
    docker logs --tail 100 api
    docker inspect api

Record state, restarts, resource usage, and recent logs. Note that these reflect only the moment the commands ran.

With Kubernetes:

    kubectl get pods -n lab -o wide
    kubectl top pods -n lab
    kubectl describe pod api -n lab
    kubectl logs api -n lab --tail=100

If a container restarted, try `--previous` if the runtime still keeps prior logs.

### Step 2: Collect Continuous Metrics

Use Prometheus or an equivalent platform to collect at minimum:

- Per-container CPU usage.
- Memory working set.
- Restart count.
- Request rate.
- Error rate.
- Request latency.

Pick a scrape interval suited to your monitoring goals. Never add `request_id` or `user_id` labels to these metrics.

### Step 3: Collect Centralized Logs

Configure an agent to read workload stdout/stderr and ship to a log backend. Enrich with `service`, `environment`, `namespace`, Pod/container, and `version` metadata. Ensure secrets and personal data are redacted.

Query logs by service and time window rather than loading all cluster logs.

### Step 4: Trigger a Controlled Lab Fault

Run a test endpoint configured to return errors at a defined ratio, or introduce a slow worker. Record the exact start and end times of the test.

Observe:

- CLI tools show immediate logs and live resource usage.
- Metrics show error rate and latency shifting over time.
- Logs reveal detailed exceptions or error messages.
- Traces, if instrumented, highlight which span consumed time.

### Step 5: Build a Timeline

Construct a timeline covering:

1. Release or workload startup time.
2. When metrics first diverged from baseline.
3. First error log entry.
4. Container restart or health check failure.
5. When operators ran CLI verification commands.
6. Remediation time and metric recovery.

Reconcile timestamps and time zones across nodes, collectors, and backends.

### Step 6: Test the Pipeline

Pause the collector in the lab or simulate backend unavailability if the environment permits. Observe queues, retries, ingest lag, and dropped records. Restore the collector and check which records replayed versus which were lost.

Never intentionally disrupt telemetry in production.

### Step 7: Write the Operational Summary

Distinguish clearly between:

- Facts verified directly via CLI.
- Trends confirmed via historical metrics.
- Root-cause details supported by logs and traces.
- Any gaps with missing telemetry.
- Hypotheses lacking sufficient evidence.
- Improvements needed in alerts, instrumentation, or retention.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `docker stats` provides CPU/memory history | It shows near-instantaneous figures; trends require a time-series backend |
| `kubectl top` replaces Prometheus | Metrics API provides short-term snapshots, not long-term history |
| `docker logs` always retains full logs | Retention depends on driver, rotation, and container lifecycle |
| `kubectl get events` keeps events forever | Events have bounded retention and expire |
| Having a dashboard means telemetry is complete | Scrapes, collectors, networks, and backends can lose data |
| Metrics alone explain every failed request | Metrics reveal trends; logs/traces supply request context |
| Centralized logs automatically carry right metadata | Agents must parse and attach proper resource attributes/labels |
| Adding every ID to metric labels helps debugging | High cardinality spikes costs and can overload backends |
| Collectors never fail to deliver logs | Buffers are bounded; slow backends cause delays or drops |
| CLI tools are unneeded once an observability platform exists | CLI remains essential for verifying runtime config and node state |
| Centralized backends don't need monitoring | Pipelines, collectors, and storage need metrics, alerts, and capacity planning |
| Keep logs forever just in case | Retention must balance investigations, security, compliance, and cost |

## Key Takeaways

CLI tools such as `docker ps`, `inspect`, `stats`, `logs`, `events`, and `kubectl get/describe/logs/top` provide fast, direct observation for verifying state or investigating a specific workload. CLI data is point-in-time, narrow in scope, and bound to runtime, node, or API retention.

Centralized metrics, logs, and traces provide history, cross-node aggregation, dashboards, alerting, and correlation. Metrics capture trends and severity; logs record detailed events; traces follow requests across services. Collectors and agents must also be monitored because telemetry pipelines themselves can lag, drop data, or overload.

An effective workflow uses centralized systems to detect anomalies and establish timelines, then uses CLI tools to verify runtime, configuration, and node state directly. Standardize metadata, bound cardinality, protect sensitive data, and set appropriate retention. Never treat a single CLI command as a full history, nor treat a dashboard as absolute proof when pipeline gaps exist.
