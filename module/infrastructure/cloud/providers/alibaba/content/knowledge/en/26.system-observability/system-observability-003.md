# Simple Log Service and Log Collection Architecture on Alibaba Cloud

## 1. Context and Objectives

In the `CLOUD_PROVIDERS_ALIBABA` module, applications may run on **Elastic Compute Service (ECS)**, **Container Service for Kubernetes (ACK)**, or serverless platforms, connect to databases over a **VPC**, use **OSS** for storage, and leverage event services for asynchronous processing. Every component generates logs. If logs stay only on local hosts or Pods, investigating incidents across multiple services becomes very difficult when instances are replaced, Pods restart, or the system scales out.

**Alibaba Cloud Simple Log Service (SLS)** provides centralized log ingestion, storage, search, and analytics. This lesson belongs to the **System Observability** chapter and focuses on designing a **log collection architecture** that operates securely, scales with load, and controls costs.

After this lesson, learners will be able to:

1. Describe the data flow from applications to SLS **Project/Logstore**, indexing, querying, dashboards, alerts, and long-term storage.
2. Decide when to use **LoongCollector** on ECS, **DaemonSet/sidecar** on ACK, or API/SDK based on requirements.
3. Standardize JSON logs, attach `trace_id`, and handle multi-line Java stack traces.
4. Configure log file collection on ECS and container stdout/stderr collection on ACK using the **AliyunPipelineConfig CRD**.
5. Choose index settings, retention, permissions, and billing mode; verify logs are not lost during node/Pod changes.
6. Build queries, dashboards, alerts, and incident investigation runbooks.

**Running scenario:** a Spring Boot application `checkout-api` running on ECS in staging and on ACK in production. The API calls another service over VPC and writes orders to a database. Operations wants to find all logs for a `trace_id`, measure the 5xx rate, detect collection failures, and trim unnecessary debug data. Project, Logstore, namespace, and quota names in this lesson are **illustrative values** and must be adapted to your actual region and environment.

## 2. Overall Architecture

```mermaid
flowchart LR
    subgraph Sources["Log sources"]
      EC["ECS: app/system log files"]
      AK["ACK: stdout, stderr, files"]
      SV["Alibaba Cloud services: access/audit"]
    end
    subgraph Agents["Collection layer"]
      HC["LoongCollector on ECS"]
      KC["LoongCollector DaemonSet/sidecar"]
      AP["Service integration or SDK/API"]
    end
    subgraph SLS["Simple Log Service"]
      PR["Project"]
      LS["Logstore"]
      IX["Parse, filter, enrich, index"]
    end
    EC --> HC --> PR
    AK --> KC --> PR
    SV --> AP --> PR
    PR --> LS --> IX
    IX --> Q["Search, SQL, dashboard"]
    IX --> AL["Alert / on-call"]
    IX --> SH["Ship to OSS / downstream"]
```

The main path is **emit event → read source → parse/filter → send to SLS → index/query or ship downstream**. A line written via `logger.info()` does not guarantee the log has reached SLS. Each stage must be monitored.

### 2.1. SLS Components

| Component | Role | Design implications |
| --- | --- | --- |
| **Region** | Location of the SLS service and data | Prefer proximity to sources; consider network/cost and data residency requirements |
| **Project** | Management and access isolation unit | Separate production/staging, ownership, or sensitive data |
| **Logstore** | Unit for collecting, retaining, and querying logs | Separate application/access/audit logs by retention, indexing, and data type |
| **Log** | Event containing timestamp, source, key-value content, and tags | Standardize fields before writing; do not rely on arbitrary text messages |
| **Shard** | Data distribution and read/write throughput unit | Monitor quotas/traffic; do not assume SLS has infinite throughput |
| **Index** | Enables keyword/field search and SQL analytics | Index only fields needed for investigation; enable analytics for fields used in aggregations |
| **Collection configuration** | Declares source, processors, and destination | Manage via reviewed configuration; on ACK, CRDs are available |
| **Machine group** | Group of hosts to which collection rules apply | Bind the exact ECS instances and environment to avoid collecting out-of-scope sources |
| **Data shipping/consumer** | Ships logs to OSS/MaxCompute or downstream pipelines | Retention and permissions at the destination are independent of SLS |

A Project can contain multiple Logstores. Illustrative naming:

```text
Region: ap-southeast-1
Project: checkout-staging
  Logstore: app-log
  Logstore: access-log
Project: checkout-production
  Logstore: app-log
  Logstore: access-log
  Logstore: audit-log
```

You do not need a separate Logstore per Pod: Pod names change constantly during rolling updates. However, you should not mix audit, application, and access logs in the same Logstore if they require different retention periods and permissions. SLS does not organize data into `YYYY/MM/DD` folders; queries rely on timestamps, Logstores, and indexes.

## 3. Choosing a Log Collection Approach

### 3.1. By Data Source

| Source | Recommended first approach | Key items to verify |
| --- | --- | --- |
| ECS running Spring Boot writing `/var/log/checkout/app.log` | LoongCollector tailing files incrementally | Permissions, `logrotate`, checkpoints, and multiline handling |
| ECS running a service writing stdout to systemd journal | Supported integration or controlled file redirection | Journal reading mechanism and actual format |
| ACK containers writing stdout/stderr | LoongCollector DaemonSet | Container runtime, Pod metadata, namespace/label selectors |
| ACK writing files inside containers | LoongCollector DaemonSet or sidecar | Mounts, path discovery, lifecycle, and rotation |
| Serverless Pods/isolated runtimes | Sidecar if node-level collectors are unsupported | Per-Pod CPU/memory and volume permissions |
| OSS, WAF, SLB, RDS, or Alibaba Cloud services | Service-native log shipping integration | Log types, schemas, permissions, and region constraints |
| Specialized apps emitting events without files | SLS SDK/API | Batching, retries, timeouts, credentials, and cost |
| Historical files needing one-time import | One-time import | Do not confuse with continuous tailing of newly generated logs |

**LoongCollector** is the next-generation collector succeeding **Logtail**, suitable for supported scenarios. Some legacy platforms still require Logtail. Avoid running two agents collecting the same source into the same Logstore, as that can produce duplicates.

### 3.2. DaemonSet, Sidecar, and Direct Push

**DaemonSet** runs one collector per Kubernetes node, reading logs across multiple containers; it is usually simpler to operate when running many Pods. The collector needs read access to container runtime log paths and valid hostPath configurations. This is the primary choice for ACK when supported by the add-on.

**Sidecar** runs alongside a Pod and is useful for specialized workloads, serverless environments, or dedicated isolation/throughput needs. It consumes extra resources per replica and can complicate Pod startup or termination.

**Direct SDK/API** lets applications send events proactively; suitable for sources without stdout/files or with custom formatting needs. It pushes retry/buffering/credential handling into application code, so it is not the default choice for every Java log line.

### 3.3. Data Design: Logs, Metrics, and Traces Differ

- **Log:** detailed event such as `payment failed`, a stack trace, or an HTTP request record.
- **Metric:** periodic/aggregated measurement such as error rate, p95 latency, or heap usage.
- **Trace:** chain of spans showing a request's journey through gateways, services, and dependencies.

They complement each other. Include `trace_id` and `span_id` in logs to link to OpenTelemetry/ARMS or an equivalent tracing system; do not assume having a log line means you have distributed tracing.

## 4. Standardizing Logs in Java Applications

### 4.1. One JSON Object per Event

For new microservices, prefer **one JSON object per line** written to stdout/stderr:

```json
{
  "timestamp": "2026-11-29T06:20:00.000Z",
  "level": "ERROR",
  "service": "checkout-api",
  "environment": "production",
  "version": "1.4.2",
  "trace_id": "9d6f57e413ae4cef8b1d5d7ab9d27e4b",
  "span_id": "5dd7909770a8b184",
  "request_id": "req-0001",
  "route": "/api/orders",
  "status": 503,
  "duration_ms": 2184,
  "error_code": "PAYMENT_TIMEOUT",
  "message": "Upstream payment timed out"
}
```

This example only illustrates the schema; it contains no real system data.

| Field | Meaning | Rules |
| --- | --- | --- |
| `timestamp` | Event time at the application | UTC ISO-8601, synchronized clocks |
| `level` | DEBUG/INFO/WARN/ERROR | Used consistently across services |
| `service`, `environment`, `version` | Classify workload/release | Never populated arbitrarily from user input |
| `trace_id`, `span_id` | Link logs to traces | Propagate W3C trace context across services |
| `request_id` | Find a request across hops | Do not replace with personal identifiers |
| `route` | Endpoint grouping | Prefer route templates; avoid sensitive IDs in URLs |
| `status`, `duration_ms` | Aggregate errors and latency | Configure numeric indexes for SQL analysis |
| `error_code`, `message` | Business/diagnostic info | Must not contain passwords, API keys, or `Authorization` headers |

**Do not include** sensitive bodies, cookies, access tokens, AccessKeys, DB connection strings, payment accounts, or full AI responses in default logs. Mask inside the application before data leaves the process. Collector-side masking is an extra defense layer, not a substitute for source-level discipline.

### 4.2. Attaching Correlation IDs with SLF4J MDC

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

// Synchronous example; requires a JSON encoder on the logger.
public final class CheckoutService {
    private static final Logger LOG =
            LoggerFactory.getLogger(CheckoutService.class);

    public void handle(String traceId, String safeOrderRef) {
        try (MDC.MDCCloseable ignored =
                     MDC.putCloseable("trace_id", traceId)) {
            LOG.info("checkout_started order_ref={}", safeOrderRef);
            // ... business logic ...
            LOG.info("checkout_completed order_ref={}", safeOrderRef);
        }
    }
}
```

The code above demonstrates setting an MDC field; **it does not by itself turn console output into JSON**. Select a JSON encoder compatible with Logback/Log4j2 and output only approved MDC keys. When using Spring WebFlux, Reactor, `CompletableFuture`, or async processing, you must configure **context propagation**, because thread-local MDC can be lost or carry the wrong `trace_id` across thread switches.

### 4.3. Multi-Line Java Exceptions

Legacy applications may log:

```text
2026-11-29T06:20:00Z ERROR checkout-api Timeout while calling payment
java.net.SocketTimeoutException: Read timed out
    at com.example.PaymentClient.call(PaymentClient.java:91)
    at com.example.CheckoutService.pay(CheckoutService.java:55)
Caused by: java.io.IOException: upstream reset
    at com.example.HttpTransport.send(HttpTransport.java:20)
```

If the collector splits each line into a separate event, correlating a single exception becomes difficult. Two strategies apply:

1. Switch the application to a single-line JSON encoder that serializes the stack trace into a properly escaped `stack_trace` field.
2. For legacy text files, enable multiline parsing with a regex matching the **start of a log record**, such as a timestamp. Test against real stack traces and timestamp-less lines, and cap event size to avoid merging too many lines.

Application time and SLS ingestion time must be distinguished. If a VM has a wrong timezone or skewed clock, data may exist in SLS outside the time window being queried.

## 5. Deploying LoongCollector on ECS

### 5.1. Preparation

1. In the SLS Console, create a **Project** in the same region as the ECS instance, then create a **Logstore** for application logs. Choose Standard if you want SQL analytics/dashboards.
2. In the **Data Collection** flow, choose ECS/file source and install **LoongCollector** following the region's version/OS guide. On Windows or unsupported environments, check the corresponding Logtail option.
3. Configure a **Machine Group** containing the target instances; bind the rule to the right group and environment.
4. Specify the file path, e.g. `/var/log/checkout/app.log`, continuous collection, UTF-8 encoding, and a JSON/multiline parser matching the format.
5. Select the target Project/Logstore, enable needed indexes, and set intentional retention.
6. Emit a new test event and search in SLS; verify timestamp, source, and content.
7. Enable monitoring for agent status, ingested bytes, backlog, parse errors, and upload errors.

LoongCollector on ECS needs read permissions on the log files and directories, sufficient CPU/RAM, and network/DNS/TLS connectivity to the SLS endpoint. Within the same region, prefer internal endpoints when supported and appropriate for the network. Do not hardcode long-lived AccessKeys in scripts or source code; use supported permission/role mechanisms and least-privilege RAM policies.

### 5.2. Inspecting the Source and Log Rotation

```bash
# Run as a user permitted to inspect logs on ECS Linux.
ls -lh /var/log/checkout/
stat /var/log/checkout/app.log
tail -n 20 /var/log/checkout/app.log
df -h /var/log/checkout/
```

Continuous collection normally captures only **newly written** data after configuration and agent attachment; use one-time import if historical files are needed. With `logrotate`, test file renaming, compression, `copytruncate`, and application restarts in staging; verify the collector reads all data without unintended duplicates. Files rotated or deleted too quickly can lose logs if the agent is backlogged.

### 5.3. Isolating Issues on ECS

```text
App writing file?    -> file path, read permissions, volume/rotation?
         |
Agent running?       -> Machine Group received the config?
         |
Parser correct?      -> JSON/multiline/filter dropping logs?
         |
Upload succeeding?   -> network, TLS, region, quota?
         |
SLS receiving?       -> Logstore, time range, index/query?
```

Distinguish **ingested but not yet queryable** from **not ingested**. If indexing is not enabled or field types are wrong, events may exist while SQL queries fail.

## 6. Collecting stdout/stderr from ACK

### 6.1. Installing and Managing the Collector

On ACK:

1. Open the cluster, check **Add-ons**, and inspect existing LoongCollector/Logtail installations. Do not install both agents simultaneously on the same cluster unless explicitly supported by the provider.
2. On supported clusters, install **LoongCollector**; check the DaemonSet and controller/operator in `kube-system`.
3. Prepare the Project/Logstore in the appropriate region and account.
4. Pick **a single source of truth for collection configuration**: SLS Console or CRD. For GitOps, **AliyunPipelineConfig** is recommended over the legacy `AliyunLogConfig` CRD.
5. Restrict sources using Pod labels/namespaces rather than dumping the entire cluster into one Logstore.
6. Test on a staging deployment before rolling out broadly.

Configurations managed by a CRD must be edited on **the CRD itself**; edits made in the SLS Console are not synced back and may be overwritten or ignored. Keep YAML manifests in a reviewed configuration repository.

### 6.2. Example CRD for an Application

The `ClusterAliyunPipelineConfig` example below reflects the structure documented by SLS at the time of writing. **Verify add-on and plugin versions** before applying in production:

```yaml
apiVersion: telemetry.alibabacloud.com/v1alpha1
kind: ClusterAliyunPipelineConfig
metadata:
  name: checkout-stdout-prod
spec:
  project:
    name: checkout-production
  logstores:
    - name: app-log
  config:
    inputs:
      - Type: input_container_stdio
        ContainerFilters:
          K8sNamespaceRegex: "^learning$"
          IncludeK8sLabel:
            app: "^checkout-api$"
    processors: []
    flushers:
      - Type: flusher_sls
        Logstore: app-log
```

`input_container_stdio` is the stdout plugin referenced in container filtering guides. Some legacy configurations use `service_docker_stdout` with `Stdout: true`, `Stderr: true`. Always follow the **schema of your installed version** and its parameter reference; do not mix fields from both formats arbitrarily.

On an admin machine with `kubectl` connected to ACK:

```bash
# Verify the CRD exists before applying.
kubectl get crd | grep -i aliyunpipelineconfig

# After reviewing the manifest and substituting the real Project/namespace:
kubectl apply -f checkout-stdout-prod.yaml
kubectl get clusteraliyunpipelineconfigs

# Agent name may vary by add-on version.
kubectl get pods -n kube-system | grep -i loongcollector

# Confirm target Pods carry the expected source labels.
kubectl get pods -n learning -l app=checkout-api -o wide
```

Prerequisites: valid kubeconfig/RBAC, Project/Logstore already existing or created by CRD/collector per supported behavior, compatible Docker/containerd runtime, and log read permissions. For cross-account or cross-region setups, consult dedicated documentation due to specific restrictions.

**Note:** this is a **cluster-scoped** CRD in the illustrative kind above. It is not a `Deployment` or `ConfigMap` resource, so do not put these fields inside a Pod's `spec.template.spec`.

### 6.3. Verifying Actual stdout

```bash
# View logs of a specific Pod. Get the exact name from get pods.
kubectl logs -n learning checkout-api-<pod-suffix> --since=5m

# Inspect whether the Pod restarted or crashed:
kubectl describe pod -n learning checkout-api-<pod-suffix>
```

`kubectl logs` proves the container runtime still retains the log; **it does not prove** the collector shipped it to SLS. Emit a unique marker (e.g., `event_id=logtest-0007`), query SLS after ingestion, and verify timestamp and source.

Do not assume `kubectl logs deployment/...` reads from every replica. When comparing across Pods, target individual Pods and timestamps to avoid confusion from load balancing or rolling updates.

### 6.4. File Logs Inside Containers

For a file such as `/opt/app/log/app.log`, LoongCollector documents the `input_file` plugin with `EnableContainerDiscovery`. Host paths and in-container paths can differ; check mounts, container runtime, permissions, and collector-supported paths. Whenever the application can be modified, writing structured JSON to stdout is usually preferable to temporary files inside the container filesystem, since files are lost on Pod replacement or rotation unless backed by appropriate volumes.

## 7. Parse, Filter, Enrich, and Data Protection Pipeline

```mermaid
flowchart LR
  A["Raw stdout / file"] --> B["Collector input"]
  B --> C["Parse JSON or multiline"]
  C --> D["Filter, mask, enrich"]
  D --> E["Batch/buffer/retry"]
  E --> F["SLS Logstore"]
  F --> G["Index + SQL + dashboard"]
  F --> H["Transform / ship to OSS"]
```

| Stage | Task | Risk of misconfiguration |
| --- | --- | --- |
| Parse | JSON, delimiter, regex, multiline | Loss of structure or broken/merged records |
| Filter | Drop approved health probes or DEBUG noise | Accidentally dropping investigative evidence |
| Mask | Scrub tokens, emails/PII, sensitive query params | Secrets enter SLS; hard to purge afterward |
| Enrich | Add service, cluster, namespace, Pod, region, version | High cardinality or leaking environment secrets |
| Route | Select Logstore by source/type | Sending prod logs to staging or audit into app logs |
| Buffer/retry | Absorb brief network lag | Full queue, dropped logs, or duplicates on retry |
| Index | Enable search/analytics | Cannot query fields; rising index costs |

New software should **filter and mask sensitive data at the source**. The collector can enrich fields and drop noise, but should not be relied upon to rescue secrets already scattered across outputs. During enrichment, never export raw container environment variables into tags, as they may contain credentials.

Query-friendly JSON logs require consistent field types: `status` appearing sometimes as string `"503"` and sometimes as number `503` complicates analysis. Maintain schema versioning as formats evolve.

### 7.1. Connecting Logs to Request Traces

```text
Gateway  trace_id=abc...  status=504  route=/api/orders
Checkout trace_id=abc...  error_code=PAYMENT_TIMEOUT
Payment  trace_id=abc...  upstream_timeout=true
DB       trace_id=abc...  duration_ms=15
```

Sharing a `trace_id` lets you filter related events, provided the system propagates W3C `traceparent`/context from the gateway through services, database clients, and async workers. Logs and traces can still be partially missing if clients/collectors fail; never draw conclusions from one source alone.

## 8. SLS Indexing and Querying

### 8.1. Ingestion Does Not Equal SQL Query Capability

**Standard Logstores** support indexing and SQL analytics when properly configured. **Query Logstores** are optimized for keyword search and do not support full analytics like Standard; choose according to need. Fields used in `GROUP BY`, `SUM`, `AVG`, or numeric comparisons must have indexes/analytics enabled with matching data types.

| Field | Suggested index type | Common queries |
| --- | --- | --- |
| `service`, `environment`, `level` | text | Filter and group by service/level |
| `trace_id`, `request_id` | text | Look up a specific request |
| `status` | long | Count 4xx/5xx, status distribution |
| `duration_ms` | long/double | p95 latency, AVG |
| `error_code` | text | Top business errors |
| `message` | full-text when truly needed | Search free-form text/stack traces |

New indexes generally **do not apply retroactively to old logs**; querying historical data under a new index requires the documented reindex feature. Enabling full-text indexing on entire JSON payloads containing large bodies increases cost without guaranteed utility.

### 8.2. Search/SQL Examples

In SLS Query & Analysis, choose the right Project, Logstore, and **time range** before running queries. The general syntax is `<search> | <SQL>`.

**Find errors for a service:**

```text
service: checkout-api AND level: ERROR
```

**Find a trace:**

```text
trace_id: 9d6f57e413ae4cef8b1d5d7ab9d27e4b
```

**Count errors by error code:**

```sql
level: ERROR | SELECT error_code, count(*) AS failures
GROUP BY error_code
ORDER BY failures DESC
LIMIT 10
```

**Status distribution (assuming `status` is indexed as numeric with analytics enabled):**

```sql
* | SELECT status, count(*) AS requests
GROUP BY status
ORDER BY requests DESC
LIMIT 20
```

**5xx error percentage:**

```sql
* | SELECT
  100.0 * sum(CASE WHEN status >= 500 AND status < 600
                   THEN 1 ELSE 0 END) / count(*) AS error_pct
```

Results are accurate only if all service logs for the time range are present, without significant duplication, skew from filtering, and with `status` stored as a comparable numeric type. With very small sample sizes, error percentages are noisy; enforce a minimum request threshold in alerts.

### 8.3. Dashboards and Alerts

Dashboards should show **requests, 5xx rate, top-N `error_code`, p95/p99 duration, log volume, and ingestion lag**. In SLS, you can use search/SQL/dashboards and alerts while combining with CloudMonitor or ARMS for metrics and traces.

Do not alert only on `level=ERROR`: also alert when **the pipeline stops sending logs**. If logs are lost, dashboards can display "0 errors" even while the system is broken.

Illustrative policy: 5xx > 3% continuously for 10 minutes **and** request count sufficiently large, with a runbook, recipient group, and silence window. Field names and thresholds must be validated against real data rather than copied without a baseline.

## 9. Reliability: Checkpoints, Buffers, Retries, and Log Loss

Centralized collection is a distributed pipeline with multiple failure points.

| Stage | Cause | Symptom | Control |
| --- | --- | --- | --- |
| Application | Unflushed before crash | Records never reach stdout/file | Bounded async logger queue, flush on shutdown |
| Container/node | Pod deleted, runtime logrotate | Old records lost before read | Node log retention, test rolling updates |
| Collector | Insufficient CPU/memory, parse error | Ingest lag or drops | Agent sizing and metrics, config testing |
| Network/VPC | Wrong region/endpoint, DNS/TLS, packet loss | Upload retries, backlog | Verify egress and buffering |
| SLS | Insufficient throughput/quota/shards | Throttling, ingest failures | Monitor quota/traffic, provision adequate shards |
| Query/index | Wrong time range or missing field index | Not found despite raw ingestion | Verify raw ingest and index configuration |
| Retention | Expired TTL or deleted Logstore | Data gone | Retention/backup policies and delete permissions |

Do not assume **exactly-once** delivery from logger to SLS. Retries, file inode changes, checkpoints, and network glitches can produce duplicate or missing events under certain conditions. For critical logs, attach a consistent `event_id` to detect duplicates/losses in tests rather than counting unkeyed lines.

### 9.1. Pipeline Heartbeat

End-to-end verification approach:

1. Application emits a `event_type=log_pipeline_heartbeat` event at a reasonable cadence with a unique `event_id`, `service`, `environment`, and `timestamp`.
2. Collector ships the event to the Logstore.
3. Query `event_id` and compare event timestamp against receive time to compute **ingestion lag** (when appropriate fields exist).
4. Alert if no heartbeat arrives while the service is running or if lag exceeds the SLO.
5. In staging, briefly cut collector egress in a controlled test, then verify recovered event counts, duplicates, backlog, and disk usage.

Heartbeats also consume storage/index capacity; choose cadence and participating services carefully. Never put secrets or personal data in heartbeat markers.

### 9.2. During ACK Scaling or Rolling Updates

New Pods are picked up by the collector via metadata/filters if supported by the plugin. Deleted Pods may lose tail logs not yet read by the collector. Release testing should verify:

- The final record before `SIGTERM` and initial records of the new Pod are captured.
- The collector DaemonSet has adequate resources as Pod count grows.
- Two collection configs do not read the same stdout source via overlapping selectors.
- Image digest, release/version, and Pod metadata are captured for incident correlation.

## 10. Permissions, Security, and Governance

### 10.1. RAM, Region, Transit, and Storage

- **RAM/least privilege:** separate permissions for creating Projects/Logstores, managing collectors, sending logs, querying, and changing retention; reserve `AliyunLogFullAccess` for administrators when truly required. Scope custom policies by resource for collector identities.
- **Network:** prefer internal endpoints where feasible, configure DNS/TLS, and tighten Security Groups/VPC rules. Never open unnecessary inbound ports just to work around log shipping errors.
- **Encryption:** enforce TLS in transit and encryption at rest/KMS as needed; when shipping to OSS, use private buckets with dedicated lifecycle/permission policies.
- **Secrets:** never embed AccessKeys in logs, public config commits, or pod annotations. Provision secrets/roles through officially supported mechanisms.
- **Sensitive data:** control request payloads, AI prompts, session tokens, headers, IP/PII, and stack traces; data already written into indexes/backups can be hard to purge completely without formal processes.
- **Audit:** monitor who accesses log data and modifies rules; production troubleshooting logs should not automatically be readable by every developer.

### 10.2. Retention Policies

| Log group | Illustrative range for cost estimation | Notes |
| --- | --- | --- |
| Staging/debug | 3–7 days | Avoid leaving DEBUG enabled long-term |
| Production application | 14–30 days | Based on incident investigation windows and budget |
| Access/security | 30–90 days | Control PII/IP exposure and read access |
| Business audit | Per regulations and data classification | Separate store/role; can archive to OSS |

These are **illustrative figures**, not legal/compliance standards. Shipping to OSS/MaxCompute creates an **independent storage lifecycle**: deleting data in SLS does not delete copies elsewhere. Deleting a Logstore permanently destroys all logs inside it without direct recovery.

## 11. Estimating and Optimizing SLS Costs

SLS currently offers **Standard/Query Logstores** and **Pay-by-feature/Pay-by-ingested-data** options with distinct terms and limits. Actual pricing varies by region, storage tier, indexing, retention, usage, shipping, and quotas. Do not apply a single unit price across all workloads.

| Option | Benefit | Caveats |
| --- | --- | --- |
| **Standard** | SQL analytics, dashboards, and observability | Suitable when statistics/aggregations are needed |
| **Query** | Keyword search with a different cost profile | Does not support full SQL analytics |
| **Pay-by-feature** | Billed per consumed feature | Index, read/write, storage, shards, and add-ons |
| **Pay-by-ingested-data** | Billed by raw ingested volume, bundling selected features and baseline retention | Subject to retention/quota limits; overages billed separately |
| **Ship to OSS** | Long-term archive for infrequently queried data | Shipping/storage fees and separate OSS permissions |

### 11.1. Log Volume Calculation Example

Assume `checkout-api` produces **12 million events/day**, averaging **1,200 bytes/event** serialized:

```text
daily_raw_bytes = 12,000,000 * 1,200 = 14,400,000,000 bytes
daily_raw_GB = 14.4 GB  (decimal units)
30_day_raw_GB = 14.4 * 30 = 432 GB

If 30% of noise is eliminated at the source:
daily_raw_GB_new = 14.4 * 0.70 = 10.08 GB
```

Actual stored volume, indexes, compression, tags, and billing **do not equal 432 GB times a fixed rate**. Check actual ingested bytes in the CloudLens/SLS console and billing reports.

Prioritize cost optimization in order: log at appropriate levels → drop approved health-check noise → prevent duplicate collection and huge payloads → index selectively → tune retention/tiering → evaluate billing mode. Never drop error/audit logs solely to shrink GB volume.

### 11.2. Design Mistakes That Inflate Cost

1. Enabling DEBUG across all production services and forgetting to turn it off.
2. Logging entire JSON request/response bodies or infinite repetitive stack traces.
3. Two pipelines collecting the same stdout/file source.
4. Enabling full-text and analytics on large unused fields.
5. Leaving overly long default retention without archival lifecycle rules.
6. Scaling ACK replicas without scaling collector throughput/quotas/shards to match.
7. Shipping logs cross-region unnecessarily, incurring network costs and latency.

## 12. Pipeline Troubleshooting Runbook

| Symptom | Possible cause | First step |
| --- | --- | --- |
| ECS produces no new logs | Agent offline, Machine Group unbound, wrong path/permissions | Check new log lines, agent status, rule, and source |
| ACK `kubectl logs` has logs but SLS is empty | CRD selector mismatch, add-on error, blocked egress | Check CRD, Pod labels, collector/controller |
| Only logs after setup appear; old files missing | Continuous mode collects incrementally only | Use one-time import if history is needed |
| Stack trace splits into dozens of events | Missing multiline parser | Single-line JSON or start-line regex |
| SQL reports invalid field | Analytics not enabled or using Query Logstore | Check Logstore type and field index/type |
| Cannot find `trace_id` | Missing field, broken MDC/context propagation, wrong index | Compare raw events and trace propagation |
| Dashboard shows 0 errors while service fails | Collector stopped or wrong query/time range | Check independent 5xx metrics and log heartbeats |
| Sudden log volume spike | DEBUG left on, duplicate collection, or error loop | Break down by source, level, log lines/second |
| High ingest lag | Node disk/buffer full, resource starvation, network/SLS quota | Check collector metrics, egress, and ingestion stats |
| Logs lost during rollout | Pod/node cleaned up before collector read logs | Test rolling updates; verify rotation/retention |
| Tokens leaked in logs | Unmasked in app/collector | Restrict access, execute data incident response, fix at source |

**Example 503 investigation:** verify error rate from gateway metrics, select a ±5-minute window in the access Logstore, search `route=/api/orders` and `status=503`, extract `trace_id`, search across app/payment Logstores, inspect stack traces alongside database/OSS metrics, and correlate `version`/Pod. If logs from one replica are missing, inspect the pipeline before concluding that replica had no errors.

## 13. Hands-On Exercises and Acceptance

**Part A — Architecture:** diagram source → collector → SLS, separating Projects/Logstores for staging, production, and app/access/audit; specify region, retention, RAM roles, and estimated cost.

**Part B — ECS:** on a staging instance, prepare `/var/log/checkout/app.log`, install LoongCollector per official docs, bind Machine Group/rule, emit 10 new events with `event_id`, verify SLS ingestion and one multiline exception. Rotate the file and verify new events continue arriving.

**Part C — ACK:** on a cluster with LoongCollector, create a `ClusterAliyunPipelineConfig` scoped to one service's namespace and label. Emit 20 JSON events, query by `event_id` and `trace_id`, and verify Pod metadata. Perform a rolling update in staging and compare record counts before/after.

**Part D — Queries/Alerts:** enable field indexes for `service`, `level`, `trace_id`, `status`, `duration_ms`, `error_code`. Write queries to find errors, group by `error_code`, and count HTTP 5xx; build a simple dashboard and alerts for error spikes and missing heartbeats.

**Part E — Operations:** perform a controlled collector egress interruption in staging; observe backlog/lag, recovered events, duplicates/losses; test SLS read access with a least-privilege role and recalculate volume/cost after filtering noise.

**Acceptance criteria:** demonstrate **event flow from app → collector → Logstore → index/query → dashboard/alert** with accurate timestamps/`trace_id`; explain missing or duplicate log edge cases; protect API keys and sensitive data; justify retention/billing/cost with measurements rather than guesses. If no Alibaba Cloud account is available, complete the design and test with simulated data without claiming end-to-end verification on SLS.

## References

- [SLS — Data model](https://www.alibabacloud.com/help/en/sls/developer-reference/data-model): Project, Logstore, Log, tags, region.
- [SLS — Manage Logstores](https://www.alibabacloud.com/help/en/sls/manage-a-logstore): Standard/Query, retention, and billing.
- [SLS — Continuously collect text logs from hosts](https://www.alibabacloud.com/help/en/sls/host-text-log-collection-auto-install): LoongCollector ECS and machine groups.
- [ACK — Log management overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/log-management-2/): Logtail/LoongCollector, DaemonSet/sidecar.
- [SLS — Collect Kubernetes container logs with CRD](https://www.alibabacloud.com/help/en/sls/collect-text-logs-of-self-built-k8s-clusters-deploy-logtail-in-daemonset-mode-2): AliyunPipelineConfig, stdout, file logs, and container filters.
- [SLS — Index-based query and analysis](https://www.alibabacloud.com/help/en/sls/query-and-analyze-logs-in-index-mode/): indexes and SQL.
- [SLS — Log management](https://www.alibabacloud.com/help/en/sls/log-management): retention, shipping, and data loss when deleting Logstores.

*Compiled from reference documentation updated through **29/11/2026**. Collector capabilities, CRD schemas, billing, and SLS limits may vary by version/region; verify against official docs and the console for your workload before production operation.*
