# Monitoring API Latency, etcd Health, and Controller Activity

## Objectives

In the **Control Plane Operations** chapter, a Pod not being created, a Deployment rolling out slowly, or a `kubectl` command taking a long time to respond does not necessarily originate from a Node or application. Kubernetes operates on **desired state**: kube-apiserver receives and processes requests, etcd persists cluster state, and controllers continuously watch the gap between `spec` and `status` and take actions to converge them. When one link slows down or becomes unavailable, many workloads are affected together.

After this lesson, you will be able to:

- Distinguish **API availability**, **API processing latency**, **client network latency**, **etcd storage latency**, and **controller reconciliation latency**.
- Read `/livez`, `/readyz`, API error counts, latency percentiles, and metrics related to API Priority and Fairness (APF) when the cluster permits access.
- Recognize etcd health signals: quorum/leader, proposals, WAL fsync, backend commit, database size, and alarms.
- Track reconciliation progress through `observedGeneration`, conditions, Events, leader election, and controller workqueue depth/retries/latency.
- Isolate scenarios involving slow API responses, etcd quorum loss, admission webhook bottlenecks, or stalled controllers.
- Build a read-only checklist, contextual alerts, and safe intervention principles for both self-managed and managed Kubernetes clusters.

The scope aligns with the Kubernetes module goal: deploying, updating, monitoring, and troubleshooting workloads on the cluster while ensuring convergence of Pods, Deployments, Services, and related resources.

## 1. Three links of the control plane

```mermaid
flowchart LR
    C["kubectl / controller / client"] --> A["kube-apiserver<br/>API, authn/authz, admission, APF"]
    A <-->|"read and write state"| E["etcd<br/>quorum, WAL, backend DB"]
    M["kube-controller-manager<br/>reconciles multiple controllers"] <-->|"watch / GET / UPDATE"| A
    S["kube-scheduler<br/>selects Node for Pod"] <-->|"watch / bind"| A
    A --> W["API objects<br/>spec / status / conditions"]
    W --> N["Kubelet, Node, workloads"]
```

The three layers serve distinct roles:

| Layer | Primary function | Symptoms when degraded | Priority signals |
| --- | --- | --- | --- |
| **kube-apiserver** | API gateway, authn/authz, admission, request routing, state read/write | `kubectl` timeouts, HTTP 429/5xx, slow API calls, watch drops | `/readyz`, request rate/errors, latency by verb/resource, inflight/APF |
| **etcd** | Consistent storage of control plane state objects | Data reads/writes may slow down or fail; controllers cannot update status | Quorum/leader, WAL fsync and backend commit latency, pending proposals, DB size/alarms |
| **Controller** | Watches and adjusts resources so actual state converges toward desired state | Deployment short on replicas, status not updating, Pods not replaced | Conditions, `observedGeneration`, Events, controller logs, workqueue depth/retries/processing latency |

**Scheduler** is also an important control plane component with its own distinct responsibility: selecting a Node for Pods awaiting scheduling. A Pod `Pending` due to insufficient CPU, taints, or affinity can appear even when the API, etcd, and controllers are all healthy. Therefore, investigation must pinpoint **which step is bottlenecked** instead of labeling every delay "slow control plane."

A backend failure can cascade: slow etcd I/O slows API writes, increases request queues, delays controller updates, and ultimately keeps a Deployment from reaching its desired replica count. Conversely, an isolated controller bug can slow convergence even while the API and etcd run normally.

## 2. Pre-checks: right cluster, permissions, and deployment model

Before reading metrics or logs:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
kubectl get --raw='/readyz'
```

These commands are read-only. On clusters with RBAC or protected endpoints, `get --raw` may return `Forbidden` or be unavailable on the API endpoint you access; that alone **is insufficient** to conclude the control plane is broken. If `kubectl cluster-info` cannot connect, check DNS/TLS, VPN, proxy, API load balancer, and network connectivity from your workstation before blaming the API server.

### 2.1. Differences between self-managed and managed Kubernetes

| Observability capability | Self-managed cluster | Managed Kubernetes |
| --- | --- | --- |
| `kubectl get`, `describe`, status/conditions | Usually available per RBAC | Usually available per RBAC |
| `/readyz` and `/livez` via API endpoint | Accessible if permitted | Depends on provider and permissions |
| kube-apiserver metrics | Scrapeable from control plane with proper security config | Often exported only via provider-supported monitoring services |
| etcd metrics/logs | Accessible via managed control plane components | Usually no direct access to etcd |
| kube-controller-manager metrics/logs | Configurable to scrape secure endpoint | Often hidden or exposed as aggregated logs/metrics |
| Authority to edit flags, restart components | Depends on admin role | Usually provider-operated; users lack access |

**There is no universal `kubectl get etcd-health` or `kubectl get controller-workqueue` command across all clusters.** Visibility depends on telemetry setup, endpoint protection, RBAC, and product type. When data is unavailable, note the observation limit explicitly and rely on statuses, Events, logs, and platform-provided metrics.

## 3. Measuring kube-apiserver latency and error rates

### 3.1. Availability does not equal good latency

Two common API health endpoints:

- `/livez`: liveness of the API server process; useful for determining whether its supervisor should restart it.
- `/readyz`: readiness to serve traffic; may include dependency checks such as storage/etcd connectivity and initialization hooks.

Examples:

```bash
kubectl --request-timeout=5s get --raw='/livez'
kubectl --request-timeout=5s get --raw='/readyz'
kubectl --request-timeout=5s get --raw='/readyz?verbose'
```

An `ok` response from `/readyz` means readiness checks passed at the moment of the call; it **does not guarantee low latency across all API requests**, does not replace error-rate monitoring, and is not a conclusion on end-to-end application availability. In clusters with multiple kube-apiservers behind a load balancer, a single request hits only **one instance**; check each instance via control plane telemetry where available.

When the API stops responding, `kubectl get --raw` itself may fail to run. In that case, use load balancer health metrics/logs or provider tooling.

### 3.2. Distinguishing latency types

| Latency type | What is measured | When it rises |
| --- | --- | --- |
| **Client-observed latency** | Time from app/`kubectl` sending request until receiving response | Network, TLS, proxy, load balancer, retries, API processing |
| **API request latency** | Server-side processing duration as instrumented by kube-apiserver | Admission, queuing, storage, handlers, object/request size |
| **APF queue wait** | Time a request waits to be admitted for execution under API Priority and Fairness | High API load, shared priority levels, request concurrency |
| **Etcd operation latency** | Time etcd takes to process operations and commit | Disk fsync, CPU, inter-member network, quorum, DB |
| **Controller reconcile latency** | Time a controller takes to process new state, emit changes, and observe results | Workqueue backlog, retries, API errors, controller logic, dependencies |

A `LIST` returning many objects behaves differently in latency from a single-object `GET`. A `WATCH` is a long-lived connection; never mix watch stream durations with short read/write latencies when evaluating API p99.

### 3.3. Metrics and PromQL queries

When monitoring collects kube-apiserver metrics, common series include:

| Metric | Type | How to read |
| --- | --- | --- |
| `apiserver_request_total` | Counter | Request count by `verb`, `resource`, `code`, and exported labels |
| `apiserver_request_duration_seconds_bucket` | Histogram buckets | Estimate p50/p95/p99 request latency percentiles |
| `apiserver_current_inflight_requests` | Gauge | Requests currently executing concurrently by category |
| `apiserver_flowcontrol_*` metrics | Counter/histogram/gauge depending on metric | Requests queued, rejected, or shaped by APF flow control, if exposed by version/config |
| Admission webhook metrics | Histogram/counter depending on version | Webhook wait times, errors, or rejected requests |

**Metric names and labels can change across Kubernetes versions and export policies.** Verify actual metrics in Prometheus/monitoring before copying dashboards or alerts.

Estimate p99 for common API operations, broken down by verb and resource:

```promql
histogram_quantile(
  0.99,
  sum by (le, verb, resource) (
    rate(apiserver_request_duration_seconds_bucket{
      verb=~"GET|LIST|POST|PUT|PATCH|DELETE"
    }[5m])
  )
)
```

Result unit is **seconds**. Results are meaningful only with sufficient traffic in the window and appropriate buckets; low-traffic groups yield noisy p99s. When running multiple API servers, aggregate across instances properly while preserving resource/verb or priority level splits so failing request groups are not masked.

HTTP 5xx error ratio by verb/resource:

```promql
sum by (verb, resource) (
  rate(apiserver_request_total{code=~"5.."}[5m])
)
/
clamp_min(
  sum by (verb, resource) (
    rate(apiserver_request_total[5m])
  ),
  0.000001
)
```

This query computes an approximate ratio per selected group. Inspect **absolute request rate** alongside the ratio because a tiny denominator can make ratios look dramatic; 4xx errors such as `403`, `404`, or `429` mean something different from 5xx. HTTP `429 Too Many Requests` may relate to APF/throttling and must be checked separately rather than assumed to be an etcd failure.

API traffic rate by verb/resource:

```promql
sum by (verb, resource) (
  rate(apiserver_request_total[5m])
)
```

Inflight requests:

```promql
sum by (request_kind) (
  apiserver_current_inflight_requests
)
```

The `request_kind` label may differ in actual metric versions; inspect labels before running queries. For APF, check request wait/rejected metrics by priority level and flow schema if exported; growing queues alongside 429s or higher latency are signals to investigate, **not automatic confirmation** of CPU starvation.

### 3.4. Why is the API slow?

| Signal | Priority hypothesis | Evidence to look for |
| --- | --- | --- |
| API p99 rises across many resources and verbs; etcd commit/fsync is slow | Storage/etcd bottleneck | Etcd leader/quorum, WAL/backend latency, disk metrics |
| Only `CREATE`/`UPDATE`/`PATCH` requests slow down for a specific resource group | Admission webhook, validation, or storage for that resource | Webhook timeouts/errors, API audit/logs, per-resource latency |
| APF queue grows, 429s rise as request rate surges | Overload or suboptimal priority/concurrency allocation | APF metrics, bursty API clients, traffic changes |
| `kubectl` is slow from one host while API metrics look normal | Client → API server/load balancer connection, DNS/proxy | RTT, timeouts, TLS, network, client-specific scope |
| Large `LIST` calls are slow while `GET` is normal | Payload/query/pagination cost, too many objects | List sizes, pagination, watch/cache, controller traffic |
| API requests succeed yet Deployments fail to converge | Controller or scheduler/workload dependencies | `observedGeneration`, conditions, workqueues, Pod Events |

A sound investigation order is to **identify which request group is slow**, correlate request rate/errors, and then check APF, admission, and etcd. Never raise global timeouts or restart the control plane without evidence.

## 4. etcd health: quorum, leader, disk, and data

### 4.1. etcd and quorum requirements

Etcd is a consistent key-value store built on the Raft consensus algorithm. Voting members must maintain **quorum** for the cluster to process consensus operations. Maximum voting member losses tolerated before losing quorum is typically:

```text
quorum = floor(N / 2) + 1
tolerable voting member losses = N - quorum
```

| Voting members | Quorum | Members that can be lost while keeping quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

One `healthy` member does not mean the cluster has quorum; inspect the **entire voting set**, leader status, and mutual connectivity. Members placed in the same zone or sharing storage can fail together. Adding members does not always improve fault tolerance, and incorrect membership operations can break quorum—so membership management requires a dedicated plan.

### 4.2. etcd metrics worth monitoring

| Common metric | Signal |
| --- | --- |
| `etcd_server_has_leader` | Whether the member currently sees a leader; `0` requires investigation |
| `etcd_server_leader_changes_seen_total` | Number of leader changes seen by the member; abnormal growth suggests instability |
| `etcd_server_proposals_pending` | Proposals awaiting processing; sustained rise indicates a bottleneck |
| `etcd_server_proposals_failed_total` | Failed proposals; analyze alongside quorum/leader status |
| `etcd_disk_wal_fsync_duration_seconds_bucket` | Latency syncing WAL to storage |
| `etcd_disk_backend_commit_duration_seconds_bucket` | Latency committing backend database |
| `etcd_mvcc_db_total_size_in_bytes` | Backend database size depending on etcd version |

Across etcd versions, size/debug metrics or labels may change. Some metrics may be renamed or omitted by kube-apiserver or provider monitoring services. Moreover, metrics from **one member** never replace observing **all members**.

Example p99 WAL fsync query (PromQL):

```promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(etcd_disk_wal_fsync_duration_seconds_bucket[5m])
  )
)
```

Example p99 backend commit query:

```promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(etcd_disk_backend_commit_duration_seconds_bucket[5m])
  )
)
```

Results are in seconds. Correlate with disk I/O latency, `proposals_pending`, leader changes, and API request p99 to assess impact. **Never hardcode arbitrary alert thresholds for every cluster**; calibrate to SLOs, baselines, cluster scale, and platform guidance.

### 4.3. Checking endpoint health/status when authorized for etcd

In self-managed clusters, operators with control plane admin privileges can sometimes run `etcdctl` with valid client certificates to check etcd status. The examples below are **command templates only**, not commands to run directly from an ordinary workstation:

```bash
etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/path/to/etcd-ca.crt \
  --cert=/path/to/etcd-client.crt \
  --key=/path/to/etcd-client.key \
  endpoint health

etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/path/to/etcd-ca.crt \
  --cert=/path/to/etcd-client.crt \
  --key=/path/to/etcd-client.key \
  endpoint status --write-out=table

etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/path/to/etcd-ca.crt \
  --cert=/path/to/etcd-client.crt \
  --key=/path/to/etcd-client.key \
  alarm list
```

`127.0.0.1:2379` is valid only when executed where etcd listens on localhost; substitute valid endpoints per cluster config. Never put client keys/certificates into logs, tickets, or code repositories. For multi-member etcd clusters, evaluate **every endpoint** and quorum, not just the nearest endpoint. Available tools and commands vary by etcd version and managed product.

`endpoint health`, `endpoint status`, and `alarm list` are used to **read** state. `member remove`, `defrag`, `compact`, quota changes, or snapshot restores have **operational side effects** and are outside this lesson's read-only diagnostic scope.

### 4.4. Critical etcd failure scenarios

**Quorum loss or leader instability.** The API may report state-persistence errors, timeouts, or failed writes. Check leader changes, `has_leader`, inter-member networking, each member's host/volume health, and quorum requirements. Never change membership before confirming surviving voting members and a recovery plan.

**Slow WAL fsync or backend commit.** API write latency can climb even while `/livez` still passes. Inspect storage latency, IOPS, disk saturation, and temporal correlation with API p99. Never blame etcd solely because kube-apiserver CPU is high.

**Rapid database growth or quota alarms.** API writes can be throttled/rejected once the backend hits its configured size quota; inspect DB size, alarms, growth rate, and provider guidance. Compaction/defrag are maintenance operations requiring prior evaluation, especially on live production clusters.

**etcd not directly observable.** On managed Kubernetes, only API latency metrics and platform events may be visible. When suspecting etcd, record timelines, request failures, and related metrics to share with the control plane ops team or provider; never treat absent etcd metrics as proof the cluster is broken.

## 5. Monitoring controller activity and reconciliation progress

### 5.1. Controllers reconcile using `spec` and `status`

Controllers typically loop through:

1. Read/watch relevant objects from the API server.
2. Compare current state against desired state in `spec`.
3. Create, update, or delete appropriate resources via the API.
4. Update `status`, conditions, and Events when needed; retry on failure.

```mermaid
flowchart TD
    A["Deployment spec changes<br/>metadata.generation increments"] --> B["Controller receives watch/queue item"]
    B --> C["Reconcile against current ReplicaSets/Pods"]
    C --> D["Send requests to kube-apiserver"]
    D --> E["Observed status updates"]
    E --> F["observedGeneration and conditions"]
    F --> G{"Converged?"}
    G -- "Not yet" --> B
    G -- "Yes" --> H["Ready/Available per target"]
```

If API/etcd is slow, controllers cannot persist updates. However, when API request metrics look normal while `observedGeneration` lags or workqueues grow continuously, investigate controller logic, permissions, or workload constraints rather than blaming etcd.

### 5.2. Using API objects to detect slow reconciliation

Example Deployment `checkout-api` in namespace `shop`:

```bash
kubectl get deployment checkout-api -n shop -o wide
kubectl describe deployment checkout-api -n shop

# Compare spec generation with the generation processed by the controller
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.metadata.generation}{" desired / "}{.status.observedGeneration}{" observed\n"}'

# Desired and ready replica counts
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.spec.replicas}{" desired; "}{.status.updatedReplicas}{" updated; "}{.status.readyReplicas}{" ready; "}{.status.availableReplicas}{" available\n"}'

# Controller-reported conditions
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'

kubectl rollout status deployment/checkout-api -n shop --timeout=90s
```

Interpreting accurately:

| Observation | Diagnostic direction |
| --- | --- |
| `observedGeneration < metadata.generation` persists | Controller has not observed/processed the new spec, or cannot write status updates |
| `observedGeneration` caught up yet `readyReplicas` stays low | Controller acted; Pod/scheduling/image/probe/storage/app still has issues |
| `Progressing=False`, `ProgressDeadlineExceeded` | Rollout failed to progress in time; inspect Pod/ReplicaSet Events |
| `ReplicaFailure=True` | Failure creating/deleting replicas; could be quota, admission, API, or RBAC |
| Controller logs show continuous watch/relist/retry | Check for API 429/5xx, networking, queues, or execution errors |

**`observedGeneration` is not a "reconcile count" metric.** When no spec change occurred, equality is normal; right after a change, a brief lag is not automatically an error. Observe over time and correlate with Events and controller metrics.

Not all resource kinds share the same conditions or `observedGeneration`; Nodes, Pods, and custom resources have distinct schemas and controllers.

### 5.3. Workqueue metrics and controller-manager

Controllers use workqueues to process resources needing reconciliation. When monitoring exports metrics from kube-controller-manager or custom controllers, common names include:

| Metric | What it reveals |
| --- | --- |
| `workqueue_depth` | Number of items currently waiting in the queue |
| `workqueue_adds_total` | Rate at which objects are enqueued |
| `workqueue_retries_total` | Frequency of failed reconciliations requiring retries |
| `workqueue_queue_duration_seconds_bucket` | Time items spend waiting in the queue |
| `workqueue_work_duration_seconds_bucket` | Time spent actively processing an item |

Example PromQL for total queued items by queue name:

```promql
sum by (name) (workqueue_depth)
```

Retry rate:

```promql
sum by (name) (rate(workqueue_retries_total[5m]))
```

P99 queue wait duration:

```promql
histogram_quantile(
  0.99,
  sum by (le, name) (
    rate(workqueue_queue_duration_seconds_bucket[5m])
  )
)
```

Queue names, labels, and metric sets vary across Kubernetes releases and controller-runtime/client-go versions. A deep queue during a short burst is not necessarily an error; **sustained depth growth paired with queue latency, retries, and stale status** signals a bottleneck worth investigating.

Controller-manager metrics on self-managed clusters are typically exposed over a secure endpoint (for instance port 10257 in standard configs), requiring proper TLS, authentication, and scrape configuration. On managed clusters, this endpoint may be unreachable. Never expose metrics endpoints to the Internet or disable authentication for debugging convenience.

### 5.4. Leader election and controller health

In multi-instance controller-manager deployments, **leader election** determines which instance actively runs controllers at a given time. Standby instances may still be running without doing primary reconciliation work.

Check control-plane component logs/metrics through authorized channels and look for leader-change events. Never assume "multiple controller-manager processes running" means all of them are reconciling independently.

For standalone controllers run as Deployments or custom operators, check Pod readiness, restarts, leader election `Leases` (if used), logs, workqueues, and RBAC permissions. RBAC errors or API admission denials can also leave a controller running while unable to update objects.

## 6. Isolating bottlenecks across the entire control path

```mermaid
flowchart TD
    A["Workloads fail to converge / kubectl slow"] --> B{"API reachable and ready?"}
    B -- "No / unclear" --> C["Check network/TLS/LB, livez/readyz,<br/>API logs, and platform status"]
    B -- "Yes" --> D{"API request latency/errors high?"}
    D -- "Yes" --> E{"APF queue / admission / etcd?"}
    E --> E1["Compare request breakdown,<br/>webhooks, etcd quorum/disk"]
    D -- "No" --> F{"observedGeneration catching up?"}
    F -- "No" --> G["Controller leader/workqueue/logs,<br/>API watch/retry/RBAC"]
    F -- "Yes" --> H["Pod scheduling, runtime, volumes,<br/>readiness, and application"]
    C --> V["Remediate root cause<br/>and verify end-to-end"]
    E1 --> V
    G --> V
    H --> V
```

Quick triage table:

| Symptom | API | etcd | Controller | Priority checks |
| --- | --- | --- | --- | --- |
| Most API calls time out/5xx | Degraded | Possibly involved | Possibly impacted | Endpoint readiness, LB, API metrics; etcd quorum/storage |
| API `POST/PATCH` slow, `GET` relatively normal | Mutations slowed | Possibly normal | Possible secondary lag | Admission webhooks, APF, storage writes |
| API p99 rises alongside WAL fsync p99 | Slow | Signs of slow I/O | Secondary lag | Disk I/O, etcd members/leader/quorum |
| API healthy, Deployment `observedGeneration` lags | Generally healthy | No error evidence | Signs of lag | Leader, workqueues, controller logs, RBAC |
| Deployment observed, Pod Pending `Insufficient cpu` | Normal | Normal | Pod already created | Scheduler, Node requests, affinity/taints |
| `kubectl` slow for only one user | Likely normal | Likely normal | Likely normal | Client network, auth plugin, proxy, VPN |

These are **hypotheses to verify**, not automated root-cause assignments. For example, the API may look "healthy" in aggregate while one specific CRD group fails due to a conversion webhook.

## 7. Evidence-based control plane troubleshooting workflow

### Step 1 — Record symptoms and scope

Record **cluster/context**, UTC timestamp, failing action, namespace/resource, HTTP codes or client errors, and count of affected users/workloads. Distinguish "kubectl command took 10 seconds" from "API metrics p99 = 10 seconds": the two numbers measure different boundaries.

```bash
kubectl config current-context
kubectl cluster-info
kubectl --request-timeout=5s get --raw='/readyz?verbose'
kubectl get nodes
kubectl get deployments -A
```

`kubectl get deployments -A` can be expensive on clusters with many objects; in large environments, target the relevant namespace to reduce request load and avoid straining an already degraded control plane.

### Step 2 — Separate availability, latency, and authorization errors

If kube-apiserver returns `401`/`403`, inspect authentication, tokens/certs, RBAC, and the requested endpoint. If it returns `429`, examine throttling/APF. If `5xx` or widespread timeouts occur, check API health, LB, etcd, and server logs per permissions.

**Do not turn a `Forbidden` error fetching `/metrics` into "the API is unhealthy."** It merely means the current identity lacks permission to read that endpoint.

### Step 3 — Correlate rate, error, and duration

In monitoring:

1. Compare p95/p99 latency by **verb/resource** against normal baselines and current traffic levels.
2. Compare HTTP 5xx/429 rates across the same breakdowns.
3. Inspect APF wait/rejections, inflight counts, admission latency, and clients generating heavy load.
4. Check client-side and API load balancer latency if only one location fails.

Do not scrape data by repeatedly polling `kubectl get --raw=/metrics` across the cluster; responses can be huge. Use properly configured monitoring/scraping pipelines.

### Step 4 — Inspect etcd when storage signals appear

Look for time correlation between API latency and:

- Whether members have a leader, leader changes, and pending/failed proposals.
- WAL fsync/backend commit latency per member.
- Disk utilization/I/O and database size/alarms.
- Quorum status, inter-member networking, and control plane Nodes/volumes.

If etcd visibility is restricted on a managed cluster, capture API metrics and timestamps to share with the provider's ops team. **Never modify etcd membership by guesswork.**

### Step 5 — Inspect controllers and resource status

```bash
kubectl get deployment checkout-api -n shop -o yaml
kubectl describe deployment checkout-api -n shop
kubectl get replicasets -n shop -l app=checkout-api
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Replace the example selector `app=checkout-api` with the Deployment's actual `.spec.selector`. Compare `generation/observedGeneration`, conditions, queues/retries, and controller logs. Once status has updated and Pods are created, shift focus to scheduler/Nodes/Pods/containers rather than continuing generic control plane debugging.

### Step 6 — Select safe recovery actions

| Investigation finding | Remediation options to evaluate |
| --- | --- |
| API congested by bursty client requests | Reduce tight poll/list loops, use watches and proper backoff, tune client rate limits; review APF per policy |
| Admission webhook timeouts | Restore webhook/backend, verify TLS/Service/EndpointSlice, review timeout/`failurePolicy` with risk assessment |
| Slow etcd disk or full DB | Check storage/quotas/capacity and compaction/defrag/backup policies per admin procedures |
| Etcd lost quorum | Restore connectivity/members/storage per quorum recovery runbook and verified backups |
| Controller workqueue backlog/retries | Fix API/RBAC/dependency errors, check leader election, controller logs, and workqueue limits |
| Scheduler cannot place Pods | Inspect requests/allocatable, taints/tolerations, topology, PVs, and quotas |

In production, changes to API Priority and Fairness, admission webhooks, etcd config, or controller flags can affect the entire cluster. Ensure review and rollback plans; never disable admission/security or delete etcd data simply to make latency graphs drop temporarily.

### Step 7 — Verify recovery

Do not stop at `/readyz` returning `ok`. Confirm:

- API error rates and latency by resource/verb return to baseline/SLO under normal load.
- Etcd maintains stable quorum/leader, and disk WAL fsync/backend commit and alarms return to acceptable levels.
- Controller queues do not grow persistently; retries drop, and `observedGeneration` catches up with `metadata.generation` on new changes.
- Workloads reach desired Ready/Available replicas, Services/EndpointSlices serve traffic, and synthetic tests plus user latency return to target thresholds.
- Alerts close only after an anti-flapping soak window, not after a single good sample.

## 8. Three investigation examples

### Scenario A — Deployment updates slow due to etcd disk I/O

Monitoring reports `PATCH deployments` p99 rising for 15 minutes. During the same window, `etcd_disk_wal_fsync_duration_seconds` spikes and `proposals_pending` grows while request rate barely changes.

How to isolate:

1. Confirm multiple API instances show the same behavior and classify HTTP errors.
2. Inspect etcd members/leader/quorum and per-member WAL/backend latency.
3. Correlate storage I/O, VM/volume health, and any backup/maintenance jobs near the incident start.
4. After storage recovers, watch API p99, controller retries, and Deployment status to confirm cascading effects subside.

Metric correlation alone does not prove root cause; if an admission webhook slowed down simultaneously, separate them with granular data.

### Scenario B — API remains fast yet controller creates no replicas

A Deployment scales from 2 to 3 replicas; `metadata.generation` increments, yet `status.observedGeneration` stays unchanged across multiple cycles. Overall API `GET` and `PATCH` calls are fast and etcd looks healthy; one controller's workqueue grows and logs report permission errors.

Priority check: inspect controller leader status, credentials/RBAC, watch/retry behavior, and deployment controller health. Do not adjust resource requests or add Nodes before any Pod has even been created.

### Scenario C — API mutations slow due to admission webhook

Pod `CREATE` operations suffer high latency while `GET` calls and etcd WAL fsync remain normal. API logs show webhook timeouts; the webhook's Service/EndpointSlice lacks Ready backends.

Remediation: diagnose the webhook workload, verify TLS/Service/endpoints/replicas, and restore the webhook per runbook. Switching `failurePolicy: Ignore` may stop request errors yet bypasses admission checks—a policy/security trade-off requiring separate approval.

## 9. Read-only lab: building a control plane health table

This lab **does not restart kube-apiserver, modify etcd membership, generate heavy load, or alter control plane config**. Use a learning cluster or appropriate read-only access. PromQL snippets serve as query templates where Prometheus/managed monitoring is already set up.

### 9.1. Observing the API from `kubectl`

```bash
kubectl config current-context

kubectl --request-timeout=5s get --raw='/livez'
kubectl --request-timeout=5s get --raw='/readyz?verbose'

# Inspect an object in a namespace you are allowed to read
kubectl get deployments -n shop
```

Record HTTP results, observation timestamps, client-side impact, and any denied endpoints. Never demand admin rights merely to read metrics.

### 9.2. Analyzing available metrics

Build a table (or temporary dashboard in an authorized observability tool) with:

| Layer | Observable indicators | Question |
| --- | --- | --- |
| API | Request rate, 5xx/429 rate, p95/p99 by verb/resource | Elevated across all requests or one specific group? |
| API / APF | Inflight and queue wait/rejections if available | Bottlenecked by load/concurrency? |
| Etcd | Has leader, leader changes, pending proposals | Are quorum and leadership stable? |
| Etcd | WAL fsync/backend commit p99 and DB size | Is storage slow or hitting quota? |
| Controller | Workqueue depth, retries, queue duration | Which controller is lagging? |
| Workload | `generation`, `observedGeneration`, conditions, ready replicas | Has desired state converged? |

If etcd/controller metrics are restricted by a managed cluster, record `Not exposed`; rely on official provider health/telemetry reports alongside API workload statuses.

### 9.3. Reasoning exercise from three simulated samples

| Sample | API p99 | Etcd WAL fsync | Controller queue / status | Priority investigation branch |
| --- | --- | --- | --- | --- |
| A | Rises on GET/WRITE | Rises across multiple members | Queue grows, status lags | Etcd storage/network/quorum, cascading API |
| B | Normal | Normal | One queue retries high, `observedGeneration` lags | Controller leader/RBAC/reconciliation |
| C | Rises mainly on CREATE/UPDATE | Normal | Status may show secondary lag | Admission/APF/request path |

These three samples are hypothetical data, not measurements from a live cluster. Identify **two pieces of evidence to check** before confirming root cause for each sample, then choose one end-to-end signal proving workloads have recovered.

### 9.4. Incident record template

| Field | Data to record |
| --- | --- |
| Timestamp | UTC and dashboard/client timezone |
| Cluster / scope | Context, managed/self-managed, affected area |
| User symptoms | Failing commands/APIs/workloads, request rate, start time |
| API | `/readyz`, p95/p99, 5xx/429, APF/admission |
| Etcd | Leader/quorum, WAL/backend latency, DB/alarms; or visibility limits |
| Controller | Queue/retries, leader, `observedGeneration`, conditions |
| Hypotheses | Explicitly list supporting and refuting evidence |
| Actions | Specific change, actor, timestamp, rollback plan |
| Verification | API latency, status convergence, replicas/Service, synthetic tests |

When saving logs/metrics, avoid exposing client certificates, tokens, Secrets, audit payloads, or sensitive identifiers. Do not include raw request bodies in reports unless necessary.

## 10. Alerting and common misconceptions

### Alert design recommendations

- Alert on API p99 and error rates aligned with **actual SLOs/traffic**; split by verb/resource or critical API paths.
- Alert on sustained `/readyz` failures or Ready API instance counts dropping below designed quorum/capacity, if exposed by the platform.
- Alert on repeated leader changes, members missing a leader, sustained pending proposals, or abnormal etcd disk latency.
- Alert on sustained growth in controller workqueue depth/age/retries paired with lagging resource `observedGeneration`.
- Combine with user-symptom alerts such as synthetic checks and error rates to tell whether an event impacts real service or is merely a brief queue spike.

Never set one fixed p99 threshold for every cluster without considering request mix, load, scale, and SLOs. Use adequate `for` durations to avoid paging on short workload bursts.

| Misconception | Accurate understanding |
| --- | --- |
| "`/readyz` returning ok means the API is fast" | Readiness differs from latency percentiles and error rates |
| "`kubectl` timing out means etcd is down" | Can stem from client network, TLS, APF, admission, API LB, or etcd |
| "One healthy etcd member means quorum holds" | Must verify the full voting membership and leader |
| "Adding API vCPU fixes all p99 spikes" | If etcd disk, webhooks, or APF bottleneck, fix the real bottleneck |
| "`observedGeneration` below generation is always an incident" | Brief lag right after a spec edit is normal; sustained lag warrants investigation |
| "A momentarily deep queue means the controller is broken" | Compare queue duration, retries, incoming rate, and convergence |
| "Deployment having full replicas means control plane is healthy" | Existing workloads can keep running while new API requests fail |
| "Managed Kubernetes lets you read etcd metrics via kubectl" | Providers may hide etcd entirely; use dedicated monitoring/support channels |
| "Lowering webhook timeout or disabling admission is always safe" | Alters cluster-wide policy and security posture |
| "etcd defrag or member remove are read-only diagnostic commands" | They are impactful admin operations; never run without a plan |

## 11. Checklist before drawing conclusions

| Question | Observation source |
| --- | --- |
| Is the API still ready to accept requests? | `/livez`, `/readyz`, API/load balancer health |
| Which requests are slow, and with what status codes? | `apiserver_request_duration_seconds`, `apiserver_request_total` |
| Are requests queued or rejected by APF? | `apiserver_flowcontrol_*` if available |
| Is an admission webhook slowing requests? | Webhook metrics/logs, webhook Service/EndpointSlice |
| Does etcd still have quorum/leader? | etcd endpoint status, `has_leader`/leader changes, provider health |
| Is etcd storage slow or full? | WAL fsync/backend commit, DB size/alarms, storage metrics |
| Are controllers reconciling? | Leader, workqueue depth/retries/queue duration, logs |
| Have workloads converged? | `metadata.generation`/`status.observedGeneration`, conditions, Ready/Available replicas |
| Has the actual service recovered? | Service/EndpointSlice, synthetic tests, user-facing latency/error rate |

A reliable investigation flow is **measure exact symptoms → isolate API → verify etcd → inspect controllers → check scheduler/Pods/application → verify end-to-end**. This approach pinpoints the component slowing Kubernetes convergence without adding extra load or disruption to the control plane.

### Official Kubernetes documentation

- [Control Plane Components](https://kubernetes.io/docs/concepts/overview/components/#control-plane-components)
- [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- [API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)
- [Component Health Checks](https://kubernetes.io/docs/reference/using-api/health-checks/)
- [Kubernetes Metrics Reference](https://kubernetes.io/docs/reference/instrumentation/metrics/)
- [Cluster Troubleshooting](https://kubernetes.io/docs/tasks/debug/debug-cluster/)
- [etcd Operations Guide](https://etcd.io/docs/v3.5/op-guide/)
