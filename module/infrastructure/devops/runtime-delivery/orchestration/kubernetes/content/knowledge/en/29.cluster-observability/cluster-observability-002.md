# Collecting Container Logs from stdout or stderr and Managing Node Logs

An API running in Kubernetes suddenly returns HTTP 500 errors. A developer runs `kubectl logs` and sees a few error lines, but after the Pod is replaced during a rollout, those lines can no longer be retrieved. At another time, a node enters `DiskPressure` even though the application only writes to `stdout` and creates no separate log files. Meanwhile, the monitoring system shows two copies of every message because the collection pipeline reads from the wrong sources. All three situations stem from not understanding **where logs are generated, how the runtime/kubelet manages them, and how they must be shipped to a centralized system**.

In Kubernetes, the common pattern is that **applications write logs to standard output (`stdout`) and standard error (`stderr`)**, the container runtime saves those streams as log files on the node, kubelet serves a portion of that data via the Kubernetes API when a user runs `kubectl logs`, and a separate **log collector** ships data from nodes to a storage/query backend. There is no guarantee that `kubectl logs` is long-term log storage or that log files on a node survive after a Pod or node is deleted.

This lesson belongs to the **Cluster Observability** chapter in the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. The module scope covers orchestrating Pods, Deployments, and Services, networking, storage, scheduling, RBAC, and autoscaling; deploying/updating/monitoring/troubleshooting workloads based on desired state and safe operations. The focus here is **collecting container logs from stdout/stderr, node log storage mechanics, and designing controlled node log management**, rather than merely learning a few `kubectl logs` flags.

**Learning objectives:**

1. Explain the differences between `stdout`, `stderr`, log files inside a container, CRI log files on a node, and logs of node services themselves.
2. Describe the pipeline **application → container runtime → node log files → kubelet/kubectl logs → log collector → backend**.
3. Read a CRI log record by timestamp, stream, partial/full flags, and payload, and understand why one logical event can split into multiple records.
4. Use `kubectl logs` with namespace, container, timestamps, previous, since, tail, follow, and label selectors for the right purpose.
5. Understand the limits of `kubectl logs`: it only reads data kubelet still has, not an infinite cluster-wide historical store.
6. Distinguish container logs from node/system logs (kubelet, container runtime, journal, CNI/CSI agents, kernel) as well as control-plane logs.
7. Manage kubelet log rotation/retention, disk usage, ephemeral-storage, node pressure, and log loss when Pods/nodes are replaced.
8. Design a collection pipeline using DaemonSet agents, metadata enrichment, parsing, buffering, batching, retries, TLS, and storage/querying.
9. Choose structured logging, correlation IDs, severity/stream semantics, multiline handling, and avoid excessive cardinality/cost.
10. Protect bearer tokens, Secrets, PII, and tenant data as logs pass through nodes, agents, networks, backends, and dashboards.
11. Complete a lab in an isolated namespace with a harmless Pod writing `stdout`/`stderr`, test log queries, and clean up **without creating log storms or printing credentials**.
12. Use runbooks to diagnose empty `kubectl logs`, log collector lag, duplicate logs, log loss after restarts/rollouts, and `DiskPressure`.

> **Principle:** **`stdout`/`stderr` is a process logging interface, not a long-term storage solution**. Reliable observability requires managing node file lifecycles, log shipping, retention, and correlation with Pods/containers/nodes while protecting sensitive data at the source.

## 1. Distinguishing common log types in Kubernetes

| Log type | Where generated | Examples | Suitable access / habit |
| --- | --- | --- | --- |
| **Application container log** | Main process or sidecar writing `stdout`/`stderr` | HTTP requests, exceptions, task results | `kubectl logs`, node CRI log files, collector |
| **Log file inside container** | Process opens files like `/app/logs/app.log` | Libraries supporting file output only | Not automatically in `kubectl logs` unless forwarded to stdout/stderr |
| **Kubelet log** | Kubelet service on the node | Pod sync, runtime interaction, certificate errors | Node journal/system logs or node observability agent |
| **Container runtime log** | containerd/CRI-O/runtime on the node | Image pulls, CRI failures | journal/service files depending on OS/runtime |
| **CNI/CSI/DaemonSet agent log** | Network/storage/node monitoring agents | Network setup, mount errors | Usually DaemonSet container logs; sometimes host system logs |
| **Kernel/node OS log** | Linux kernel, system services | OOM, filesystem, NIC, disk I/O issues | `journalctl`/`dmesg`/system logs when authorized |
| **Control-plane log** | API server, scheduler, controllers, etcd | Admission, controller reconciliation, consensus | Self-managed node/service logs or managed provider logging |
| **Kubernetes Event** | Controllers/scheduler/kubelet on state changes | `FailedScheduling`, `FailedMount`, `BackOff` | `kubectl get/describe events`, Event API |
| **Kubernetes audit log** | API server audit pipeline | User, verb, resource, authz/admission details | Audit backend with dedicated policy; distinct from app logs |

**Note:** Kubernetes **Events**, application logs, metrics, and traces serve different purposes. Events are objects describing occurrences with separate lifecycle/retention, not a complete history of stdout. Traces represent request journeys across services; logs can carry trace IDs without creating distributed traces by themselves.

### 1.1. stdout and stderr are two process streams

On Unix/Linux systems, a process typically has:

~~~text
file descriptor 0: stdin  (standard input)
file descriptor 1: stdout (standard output)
file descriptor 2: stderr (standard error)
~~~

Application example:

~~~python
# Harmless application illustration; do not run outside the lesson lab.
import json
import sys
from datetime import datetime, timezone

def emit(stream, level, event, **fields):
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
        **fields,
    }
    print(json.dumps(record, ensure_ascii=False), file=stream, flush=True)

emit(sys.stdout, "INFO", "service_started", component="api")
emit(sys.stderr, "ERROR", "sample_validation_error", status=400)
~~~

The container runtime can capture both streams into log records tagged as `stdout` or `stderr`. Do not assume every `stderr` line is an ERROR: some processes/CLIs write progress, diagnostics, or INFO logs to stderr. Conversely, many logging libraries write ERRORs to stdout. **Severity should be an explicit log field, not inferred solely from the stream**.

### 1.2. Why is writing to stdout/stderr recommended?

- Runtime/kubelet has a standard mechanism to receive streams and manage container log files.
- Decouples the application from node log path details and host rotation.
- A log collector can tail one standard source for Pods instead of needing every path inside every image.
- Easy short-term access via `kubectl logs` without running `kubectl exec` into containers.
- Log records can be enriched with namespace/Pod/container/node metadata at the collector.

This is a **very useful deployment convention**, not a prohibition against writing files when justified. However, custom files inside an image/container filesystem are **not collected by kubelet for `kubectl logs` by default**.

### 1.3. Do not shift all logs into files just to "keep them longer"

Writing `/tmp/app.log` inside a container does not make logs durable; the writable layer can disappear when the container/Pod is replaced. Writing to a PVC retains data longer, but introduces rotation, permissions, multi-writer, storage cost, backup, and sensitive-data challenges. For ordinary observability needs, **ship logs to a backend with retention** instead of forcing applications to manage an independent file-logging system.

## 2. Architecture of the log path from process to query user

~~~mermaid
flowchart TB
    A["App process: stdout/stderr"] --> R["Container runtime: CRI logging"]
    R --> F["Node log files (e.g. /var/log/pods)"]
    F --> K["Kubelet: log read API and rotation"]
    K --> API["API server / kubectl logs"]
    F --> C["Per-node collector DaemonSet"]
    C --> P["Parse CRI, metadata, filter, buffer/retry"]
    P --> B["Central logging backend"]
    B --> Q["Search / dashboards / alerts / retention"]
    SYS["kubelet/runtime/systemd/kernel logs"] --> N["Node journal/files"]
    N --> NC["Node log reader (separate config)"]
    NC --> B
~~~

This is a **logical diagram** of a common architecture; Kubernetes does not install Fluent Bit/Vector/OpenTelemetry Collector or a centralized backend by default. Managed Kubernetes offerings may supply their own log agents/managed logging services with different paths or access permissions.

### 2.1. Flow when an app writes a line

1. The process writes bytes to `stdout` or `stderr`; the container runtime captures streams within the running container's scope.
2. The CRI runtime/implementation writes records into log files in a supported format, typically in the Pod log directory on the node.
3. Kubelet manages log paths and rotation for container logs according to configuration and runtime integration.
4. `kubectl logs` asks the Kubernetes API for logs of a Pod's container; the API server proxies to the kubelet/node endpoint, and kubelet reads the relevant portion.
5. The collector on the node tails configured log files/streams, parses metadata, and ships to the backend. The backend stores/queries data under retention/quotas independent of Pod lifecycle.

**A line printed to console is not guaranteed to reach the backend.** Stream buffers, node disk, file rotation, collector tailing, network, brokers, and backend ingestion can all introduce delay, duplication, or loss during failures.

### 2.2. Does Kubernetes include "centralized logging" by default?

Do not assume so. Kubernetes provides primitives so logs can be read at the container/node level; a **cluster-level logging solution** must be deployed separately or managed by the provider. Without an agent/backend, `kubectl logs` can still work for Pods whose logs remain on a node, but you have no long-term search across tenants, request IDs, or incident windows.

### 2.3. Log collection usually lives outside application Pods

A **node logging agent DaemonSet** can run one Pod per eligible node, reading container log files from configured host paths. It does not require every app to install an SDK or sidecar just to tail stdout. However, the collector must be hardened because **hostPath read access to logs of multiple tenants** is a sensitive privilege.

An alternative is a sidecar agent for special apps (e.g., vendor apps that only write to a file in a shared volume), but adding a sidecar brings extra CPU/memory requests, log lifecycle management, and shared-Pod trust boundaries. Use it only when clearly justified.

## 3. CRI log format and log files on Linux nodes

### 3.1. Common paths

On many Linux clusters using a CRI runtime, you commonly see:

~~~text
/var/log/pods/<namespace>_<pod-name>_<pod-uid>/<container-name>/<restart-index>.log
/var/log/containers/<pod-name>_<namespace>_<container-name>-<container-id>.log
~~~

`/var/log/containers` usually holds **symlinks** pointing to log files in `/var/log/pods` (exact paths and naming details vary by runtime/Kubernetes version). Collectors must handle symlink semantics and avoid reading the same physical file **twice** from both directory trees.

**Do not treat these as absolute paths for every cluster:** kubelet's `podLogsDir` can be configured differently; Windows nodes have different filesystems/log paths; managed clusters or alternate runtimes have variations. Verify against platform documentation/runtime configuration rather than hardcoding for every node OS.

### 3.2. What is the structure of a CRI record?

Illustrative example:

~~~text
2026-11-29T01:12:03.123456789Z stdout F {"level":"INFO","event":"ready"}
2026-11-29T01:12:05.234567890Z stderr F {"level":"ERROR","event":"sample_error"}
~~~

Logical structure:

~~~text
<CRI-timestamp> <stream: stdout|stderr> <tag: F|P> <payload>
~~~

| Field | Meaning |
| --- | --- |
| CRI Timestamp | Record timestamp at the logging layer, usually RFC3339/RFC3339Nano |
| Stream | `stdout` or `stderr` written by the container |
| Tag `F` | **Full**: record completes a log line |
| Tag `P` | **Partial**: record is only part of a log line |
| Payload | Content written by the process, either plain text or structured JSON |

The collector must **parse the CRI wrapper layer** before applying application parsers. If an application emits JSON, the JSON is the **payload**, not the entire CRI file line. Do not confuse the CRI timestamp with `timestamp` inside the app JSON: clocks, buffering, and emit times can differ.

### 3.3. Partial records and multiline

A process might write a very long logical line, output without a trailing newline, or a multi-line stack trace. The runtime may split the stream into multiple CRI records:

~~~text
2026-11-29T01:12:10Z stdout P {"event":"large_output","message":"part-1...
2026-11-29T01:12:10Z stdout P ...part-2...
2026-11-29T01:12:10Z stdout F ...end"}
~~~

This is a format illustration, not a real file. The collector should reassemble **P/F fragments strictly per CRI semantics** before parsing JSON/logical events, with buffer/time bounds to prevent memory blowup. A multi-newline stack trace is a **different** multiline problem: it can produce multiple full `F` records that need grouping into one exception event by pattern/app schema.

**Risk:** overly greedy multiline parsing can merge errors from two requests, delay logs, or exhaust collector RAM. Prefer applications emitting **one structured JSON object per line** for each event; bound message sizes and stack trace lengths.

### 3.4. Container restarts and restart-index

When a container in the same Pod restarts, the runtime creates a corresponding log stream/file for the new run. Kubelet may still hold logs from the prior run, allowing `kubectl logs --previous` under certain conditions. However, retained version limits, rotation, and cleanup constrain that availability.

**Do not treat `--previous` as a query across all past restarts.** It typically serves the **previous terminated instance**, not infinite history or already-deleted Pods. If you need to analyze a multi-day CrashLoopBackOff, ship logs continuously to a backend before rotation/cleanup.

### 3.5. File offsets and symlink identity

Collectors normally maintain offsets/checkpoints (file positions) to track how far they have read. File rotation, symlink target changes, container ID changes, node reboots, or collector restarts require a valid file identity strategy (inode/path/fingerprint depending on collector). Lost checkpoints can cause re-reads and duplicates; wrong checkpoints can skip logs.

**Do not run ad-hoc `tail -f` across nodes as a production pipeline**: it lacks lifecycle/checkpoint/retry/metadata/retention handling and risks leaking data to terminals.

## 4. Reading logs with kubectl: accurate yet limited

### 4.1. Reading a Pod/container log

~~~bash
# Check context before fetching logs that may contain sensitive data.
kubectl config current-context
kubectl -n <NAMESPACE> get pods

# Pod with a single main container:
kubectl -n <NAMESPACE> logs pod/<POD_NAME>

# Pod with multiple containers or an injected sidecar:
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME>
~~~

When a Pod has multiple containers, select the right `-c`; do not jump to "the app isn't logging" just because you are reading the wrong sidecar.

### 4.2. Time filtering and limiting output

~~~bash
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> \
  --timestamps=true --tail=100

kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> \
  --since=10m --tail=200

kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> \
  --since-time=2026-11-29T00:00:00Z
~~~

- `--tail` reduces the volume of output sent to your terminal.
- `--since` is a relative duration, `--since-time` is a specific RFC3339 timestamp; do not combine both if the client/API does not support combining them.
- `--timestamps=true` displays timestamps provided by the logging layer; backend queries may use a different app event time or ingest time.
- Logs can contain PII/secrets: **never copy thousands of lines into tickets, chats, or external SaaS tools**.

### 4.3. Live following and previous containers

~~~bash
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> -f \
  --since=1m

# When a container restarted and kubelet still retains the prior instance's logs:
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> \
  --previous --tail=100 --timestamps=true
~~~

`-f` follows until the stream closes or errors; it is not a durable subscription across Pod replacements/restarts. `--previous` requires a previous Pod/container instance to exist with logs still present. If no prior terminated instance exists, Kubernetes may return an error rather than empty output.

### 4.4. Deployments and label selectors

~~~bash
# One Pod chosen by kubectl from the workload (depending on version/selection behavior):
kubectl -n <NAMESPACE> logs deployment/<DEPLOYMENT_NAME> --tail=100

# Select a set of Pods via labels (limit output and concurrency):
kubectl -n <NAMESPACE> logs -l app=<APP_LABEL> \
  --all-containers=true --prefix=true --tail=50 \
  --max-log-requests=5
~~~

Label-selector commands do not replace central logging: they fetch data from currently selected Pods/containers, bound concurrency, and do not guarantee strict global time ordering across Pods. Some flags/behaviors vary by `kubectl` version; run `kubectl logs --help` for your client to verify.

### 4.5. RBAC permissions used by kubectl logs

Commonly required permissions:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-log-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

`pods` and `pods/log` are **separate permissions**. `get pods` does not implicitly grant `get pods/log`, and log read access can expose application data or accidentally printed credentials. This Role only defines rules; a RoleBinding to the proper subject is needed for an actual grant. This is an example for namespace `team-a`; **do not apply to production without approval**.

### 4.6. Why does kubectl logs not replace centralized logging?

| Need | kubectl logs | Centralized logging |
| --- | --- | --- |
| Quick debugging of a running Pod | Suitable | Suitable if already ingested |
| Viewing previous container instance | Available under some conditions | Available if collector ingested before loss |
| Long-deleted Pods | Unreliable/source gone | Available within retention |
| Searching a request ID across hundreds of Pods/nodes | Inconvenient, fragmented | Should support indexed queries |
| Multi-service dashboards/alerts | Limited | Feasible via queries/aggregations |
| 30/90-day retention per policy | No | Backend/storage lifecycle |
| RBAC and tenant access | `pods/log` via Kubernetes RBAC | Dedicated backend authn/authz must be designed |
| Surviving node loss | Not guaranteed | Depends on agent buffering, network, persistence |
| 100% completeness | Not guaranteed | Also **not guaranteed by default**; requires loss monitoring |

If logs are needed for long-term security/audit investigations, design **pipelines, retention, and integrity** independently of Pod lifecycles.

## 5. Container log rotation and retention on nodes

### 5.1. Why is understanding log rotation mandatory?

`stdout` does not "fly straight" to a dashboard. When the runtime writes streams to node files, logs consume **real node storage**. An app writing 50 MiB/min generates 3 GiB/hour; across 20 similar Pods that is 60 GiB/hour before compression, rotation, or backend ingestion. Oversized logs raise node disk pressure risk and affect **other Pods on the same node**.

Kubelet can configure **container log rotation** for CRI runtime log files, using common parameters such as:

| Kubelet setting | Role |
| --- | --- |
| `containerLogMaxSize` | Maximum size per log file before rotation per kubelet mechanism |
| `containerLogMaxFiles` | Number of log files/segments kept per container per policy |
| `containerLogMonitorInterval` | Interval at which kubelet checks rotation conditions when feature/config applies |
| `containerLogMaxWorkers` | Concurrent rotation workers in supporting versions |
| `podLogsDir` | Root directory holding Pod logs per kubelet configuration when supported |

**Do not copy a set of default values from old articles without checking versions.** Defaults and setting support vary across kubelet versions/OSes/distributions; managed Kubernetes may only allow changes via node-pool config or disallow direct customization.

### 5.2. Kubelet config example — illustrative only, do not apply as a Pod

~~~yaml
# KubeletConfiguration fragment — for EXPLANATION ONLY.
# Not a resource to kubectl apply into a namespace.
# Platform/node owners must check actual API version and kubelet config.
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
containerLogMaxSize: 10Mi
containerLogMaxFiles: 5
~~~

With such settings and fast container logging, kubelet can rotate and cap segments within bounds. These numbers **do not mean the centralized system automatically keeps 50Mi of logs**, nor that `kubectl logs` users can retrieve all segments.

### 5.3. Crucial fact: kubectl logs does not read all rotated files

Under common kubelet log-serving behavior, `kubectl logs` usually serves only the contents of the **latest log file** for the selected container instance, rather than concatenating history across all rotated files. For instance, if a container writes beyond `containerLogMaxSize` and rotates, the beginning drops out of `kubectl logs` even if some rotated segments remain on the node.

~~~text
Node:
  container log segment #1: rotated
  container log segment #2: rotated
  container log segment #3: active

kubectl logs:
  Usually fetches only active/latest file data via kubelet

Central collector:
  To preserve full history, must read/ship before segments are deleted,
  or have a policy supporting rotated files per collector design
~~~

Therefore, when application logs have high volume, **increasing backend log retention does not help** if the collector fails to ingest data before the node deletes segments. Balance log volume, kubelet rotation windows, collector lag/buffering, and disk budgets.

### 5.4. Does rotation mean log loss?

Rotation is a mechanism capping file sizes and counts; it removes older logs from the node, which **does not necessarily mean loss from the backend** if already shipped successfully. However, if the backend or network is down long enough for local files to rotate and be deleted before the collector reads them, **data loss** can occur.

Metrics to watch:

- Container log write rate in bytes/s or lines/s.
- Kubelet rotation frequency and lag.
- Collector read offset vs. write head.
- Collector pending queue/buffer bytes, retries, dropped records.
- Log ingestion success/error rates and backend backpressure.
- Node filesystem usage, inode usage, and eviction thresholds.

### 5.5. Node disk pressure and ephemeral storage accounting

Kubernetes can count **container writable layers, container logs, and `emptyDir` local disk volumes** toward local ephemeral storage usage depending on filesystem layout and kubelet accounting mode. When the filesystem holding logs fills up or a node hits `DiskPressure`, kubelet may trigger node-pressure eviction based on those signals.

**This is not the same as "Pod memory OOM".** Rapidly growing log files can trigger storage pressure even while CPU/RAM usage looks normal.

Mitigations:

1. Reduce verbose logging/log levels at the source; enforce rate/size limits.
2. Review container log rotation policy against collector reliability and disk capacity.
3. Set `resources.requests/limits.ephemeral-storage` per workload and platform policy when needed.
4. Monitor overall storage usage, inode pressure, image garbage collection, and log collector buffers.
5. Do not set `containerLogMaxSize` overly large just to retain logs on nodes without checking node capacity and eviction thresholds.

**Layout warning:** kubelet local ephemeral-storage tracking/eviction depends on filesystem layout. Moving `podLogsDir` onto a filesystem not properly accounted for can alter quota/eviction behavior unexpectedly. Never change mount/log paths on production nodes without reviewing kubelet + container runtime + OS image documentation.

### 5.6. Kubelet log rotation differs from application file rotation

If an application writes to `/app/logs/server.log` inside a container or PVC, kubelet CRI stdout log rotation **does not rotate** that file. The application or a sidecar agent must manage file rotation separately, or switch output to stdout/stderr.

**Two mechanisms should not be layered without understanding their interaction:** e.g., an app writing files and batch-copying them to stdout can duplicate entries or distort timestamps/ordering. For legacy apps supporting files only, clearly designate which side owns rotation and offsets.

### 5.7. Pod/Node lifecycle and lifecycle-driven data loss

| Event | Risk to local container logs |
| --- | --- |
| Container restart within surviving Pod | `--previous` may work if prior instance log remains; multiple restarts not guaranteed |
| Pod deleted during rollout | Kubelet/runtime cleanup can delete associated logs |
| Pod evicted | Logs can be lost during Pod/node cleanup; central ingestion beforehand is needed |
| Node reboot | Logs may or may not survive depending on filesystem/runtime/cleanup and timing |
| Node lost/replaced by a new node | Local logs on old node may become inaccessible |
| Collector crashes | Offsets/buffers need persistence; otherwise duplicates/loss can occur |
| Backend unavailable | Full queues/buffers, rotated files, or expired network retries can lose logs |
| Backend retention expires | Logs deleted per policy even if previously ingested |

**Log RPO design** cannot be assumed from "the app writes to stdout". If retaining security/financial audit evidence is required, establish a dedicated shipping/retention strategy, retention policy, and integrity/access controls.

## 6. Node and system service logs: not everything goes through kubectl logs

### 6.1. Kubelet and container runtime are host services

On Linux nodes using `systemd`, kubelet and the runtime usually log to **journald** or service-manager targets. Example read-only commands for personnel authorized on a **test node**:

~~~bash
# Run only on a Linux node with approved privileges, NOT inside an app Pod.
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager
sudo journalctl -u containerd --since "30 minutes ago" --no-pager
~~~

Unit names can differ (e.g., CRI-O instead of containerd), and managed nodes may forbid SSH/journal access. **Do not ask users to run `sudo` on production** just for labs; use platform-managed node log dashboards or ask the cluster owner.

Kubelet logs are helpful when:

- Pod sandbox creation/startup fails.
- Kubelet cannot reach the runtime or API server.
- Container log rotation/read paths fail.
- The node is under pressure, disk/inodes are full, or image garbage collection fails.
- CSI volume mounts or CNI Pod networking setup fail.

### 6.2. Kubelet logs differ from Pod stdout

~~~text
kubectl logs my-pod
  → container logs of my-pod via kubelet.

journalctl -u kubelet on node
  → logs of the kubelet daemon, not my-pod's own logs.
~~~

If an app is in `CrashLoopBackOff`, `kubectl logs --previous` may reveal the process stack trace; kubelet journal may reveal why the runtime failed to start the Pod. The two sources complement each other. On managed Kubernetes, node agent/service logs may appear in a cloud logging service or be restricted.

### 6.3. Other system log sources

- Linux kernel/OS: journal, `dmesg`, and filesystem/system logs depending on distro.
- Runtime: containerd/CRI-O or sandbox VM/runtime agent logs.
- CNI plugins: DaemonSet container logs, host logs, or separate telemetry backends.
- CSI drivers: CSI node/controller Pod logs, kubelet volume manager events, and storage backend logs.
- Node monitoring/security agents: usually DaemonSet containers; may hold sensitive host mounts.
- Windows nodes: Event Log and Windows-specific paths/collection mechanisms; do not assume Linux journal/`/var/log`.

**Node logging is not centralized automatically in the same pipeline as container logs.** Agents must be configured with separate OS/service log sources and proper read permissions. Avoid collecting the entire host journal into a single-tenant app collector if it contains system or multi-tenant logs.

### 6.4. Control-plane logs and managed Kubernetes

In self-managed clusters, kube-apiserver/kube-controller-manager/kube-scheduler may run as **static Pods**, so their container logs appear via runtime/kubelet mechanisms; some services or etcd have separate logging on control-plane nodes. In managed Kubernetes, the provider may retain control-plane access and expose logs only via cloud log integrations/diagnostic settings.

**Do not assume `kubectl logs -n kube-system` shows all API server/audit/etcd logs on every cluster.** Know the control-plane deployment model, RBAC permissions, policies, and provider capabilities.

### 6.5. Kubernetes Events supplement rather than replace app/system logs

~~~bash
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl get nodes
kubectl describe node <NODE_NAME>
~~~

Events help spot `FailedScheduling`, `FailedMount`, `BackOff`, `ImagePullBackOff`, and node pressure. They are **Kubernetes API objects** with separate quotas/retention and event aggregation; they are neither full stdout/stderr nor kubelet journal logs.

## 7. Centralized collection: DaemonSet, sidecar, or provider integration?

### 7.1. Three organizational patterns

| Collection method | When appropriate | Challenges |
| --- | --- | --- |
| **DaemonSet per-node collector** | Common for CRI container log files + host logs | HostPath, node permissions, taints, symlinks, disk/buffers |
| **Sidecar log collector** | Legacy app writing only to a shared volume file or needing a custom parser | Extra per-Pod resource/cost, lifecycle, shared trust boundary |
| **Direct app → remote endpoint/SDK** | Audit/event data needing specific semantics, managed logging | App coupling, retries, backpressure, outages/cost |
| **Provider-managed agent/service** | Cluster already has a standard cloud logging stack | IAM, pricing, filtering, provider schema, and region/retention |

There is no need to run **all three** for the same message without deduplication and clear intent. Duplicate collection paths are a common cause of double billing and duplicate alerts.

### 7.2. What does a node collector need?

A collector like Fluent Bit, Vector, or OpenTelemetry Collector running per node typically needs:

1. **Input**: tail CRI files via valid paths; track file rotations/symlinks.
2. **Parser**: parse timestamp, `stdout/stderr` stream, `P/F` tag, and payload.
3. **Kubernetes metadata**: namespace, Pod UID/name, container name/ID, node, owner workload, and allowed labels/annotations.
4. **Processing**: attach environment/cluster ID, normalize severity/timestamps, redact secrets, handle multiline if needed.
5. **Reliability**: checkpoints, memory/disk buffers, batching/retries/backoff, queue bounds, and dropped-record metrics.
6. **Output**: TLS/mTLS/auth to gateway/backend, batching/compression, and retention/index policy.

Config fields are not shared verbatim across Fluent Bit, Vector, and OpenTelemetry Collector: write the **pipeline design first**, then implement using the exact schema of the platform's chosen software version.

### 7.3. Collector architecture design template

~~~text
Inputs:
  - cri_container_files:
      source: paths/log stream per runtime; controlled symlink reads
      checkpoints: durable local state if supported
  - optional_node_service_logs:
      source: journald/system logs per OS/permissions

Processing:
  - parse CRI wrapper, reassemble partial lines
  - parse app JSON if schema matches
  - enrich cluster/namespace/pod_uid/container/node metadata
  - redact credentials/PII per policy
  - classify tenant/team, keep allowlisted labels only
  - rate/size limits; route parser errors to metrics or dead-letter path

Delivery:
  - batch + retry/backoff + bounded buffer
  - TLS + collector workload identity
  - isolate outputs by tenant/project
  - ingest logs into backend with retention/index policy
~~~

This is **pseudoconfiguration**, **not YAML to apply** to a specific collector. The key point is separating collection, parsing, metadata, security, delivery, and storage.

### 7.4. Read-only HostPath is still a sensitive permission

**Conceptual fragment** of a collector Pod:

~~~yaml
# ONLY TO ILLUSTRATE HOST FILESYSTEM PERMISSIONS; DO NOT kubectl apply.
spec:
  volumes:
    - name: varlog
      hostPath:
        path: /var/log
        type: Directory
  containers:
    - name: log-agent
      volumeMounts:
        - name: varlog
          mountPath: /host/var/log
          readOnly: true
~~~

This is a **hostPath**, which is restricted/rejected by Pod Security Standards `Restricted` policies. Only platform owners should operate collectors in tightly controlled system/namespace trust tiers, with an admission exception **specific to the logging agent**, restricted RBAC/ServiceAccount, and explicit node placement. Never grant `privileged: true` or mount host `/` by default just because an agent needs to read logs.

Read-only host log access can still **expose application secrets/PII from all Pods on the node** if an app logs improperly. Tenants should not be allowed to deploy their own DaemonSet collectors with access to read other tenants' host logs.

### 7.5. Symlinks and mounts

If a collector mounts only `/var/log/containers` while symlinks point to files outside the mounted tree, it can see the symlink yet **fail to read the target**. Some deployments mount `/var/log` (read-only) or both target directories by design. Conversely, a collector reading both symlinks and targets can ingest **duplicate records**.

Verify input paths, symlink resolution, inode tracking, and targets against the runtime layout **before rolling out a DaemonSet across all nodes**. Never modify host paths/symlinks directly using arbitrary shell commands.

### 7.6. Metadata enrichment RBAC

A collector may need `get/list/watch` permissions on certain Kubernetes resources to map Pod UID/container/node/namespace and owner. Example ClusterRole **for design/review only**, without Binding:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: example-log-collector-metadata
rules:
  - apiGroups: [""]
    resources: ["pods", "namespaces", "nodes"]
    verbs: ["get", "list", "watch"]
~~~

**Not every collector needs all three resources.** Prefer the narrowest set matching the agent's metadata needs, use short-lived tokens/credentials, and restrict egress. Never grant `get/list secrets`, `pods/exec`, or `cluster-admin` just to make metadata enrichment "easier"; evaluate metadata sensitivity and cluster-wide list permissions.

### 7.7. DaemonSet coverage

A DaemonSet may not schedule on every node due to taints/tolerations, node selectors, OS architecture, scheduling constraints, or cluster policy. For instance, a Linux-only logging agent will not collect Windows Event logs. Check:

~~~bash
kubectl -n <LOGGING_NAMESPACE> get daemonsets
kubectl -n <LOGGING_NAMESPACE> describe daemonset <LOG_AGENT>
kubectl -n <LOGGING_NAMESPACE> get pods -o wide
kubectl get nodes -o wide
~~~

If the agent does not run on control-plane nodes, tainted GPU nodes, or sandbox node pools, you may have **logging blind spots**. Tolerations for agents must be designed by the platform owner; do not blindly add wildcard tolerations and assume coverage is secure.

## 8. Structured logging: preserving event meaning after leaving the container

### 8.1. One event per JSON line is a good starting point

For new applications, **JSON Lines** works well: one JSON object per stdout/stderr line, with consistent fields that are easy to parse in collectors and backends.

~~~json
{"timestamp":"2026-11-29T02:13:01.432Z","level":"INFO","event":"http_request_completed","service":"orders-api","request_id":"req-demo-1042","method":"GET","route":"/orders/{id}","status_code":200,"duration_ms":18}
{"timestamp":"2026-11-29T02:13:03.512Z","level":"ERROR","event":"db_timeout","service":"orders-api","request_id":"req-demo-1043","dependency":"orders-db","duration_ms":1500}
~~~

This is **synthetic sample data**, containing no real customer IDs or credentials. Fields should follow a governed schema/meaning. A JSON message containing a `timestamp` field does not make kubelet use that timestamp for the CRI wrapper; the collector/backend must deliberately decide **event time**, **observed time**, and **ingest time**.

### 8.2. Useful fields

| Field | Meaning | Notes |
| --- | --- | --- |
| `timestamp` | Time app generated the event | Use consistent timezone/ISO8601/RFC3339; watch clock skew |
| `level`/`severity` | Severity INFO/WARN/ERROR... | Do not infer solely from stdout/stderr |
| `event`/`event_name` | Stable event identifier | Avoid using user-supplied messages as event names |
| `message` | Human-readable description | Must not contain raw tokens or unnecessary PII |
| `service` | Service/application identity | Standardized per deployment owner |
| `request_id` | Correlate request within a service/system | Do not treat as a secret or user identifier to expose |
| `trace_id`/`span_id` | Link to distributed tracing | Requires genuine tracing context propagation |
| `route` | HTTP route template | Use `/orders/{id}`, avoid high-cardinality raw URLs |
| `status_code` | Request outcome | Supports error/rate alerting |
| `duration_ms` | Operation latency | Explicit units |
| `error_type` | Error category | Avoid raw stack traces containing credentials |
| `tenant_id` | Only when needed for isolation/query policy | May be sensitive; enforce permissions, hashing/redaction |

When enriching with Kubernetes metadata, the collector can add `k8s.namespace.name`, `k8s.pod.name`, `k8s.pod.uid`, `k8s.container.name`, `k8s.node.name`, or field names matching backend/OTel Semantic Conventions. **Do not let a process inside a Pod self-assert cluster-trusted metadata** without reconciling against a trusted source.

### 8.3. Severity and stream are not synonymous

A logging library may emit all levels to stdout, or a framework may print stack traces to stderr; that is an application choice. The pipeline should:

1. Preserve the source `stream` from CRI for debugging.
2. Parse `severity` if the app writes structured logs.
3. Have a policy fallback for plain text (e.g., INFO/UNSPECIFIED) while avoiding tagging every `stderr` line as `ERROR`.
4. Never count business errors solely by matching the substring `ERROR`; user-supplied messages can contain that word.

### 8.4. Trace correlation must come from real request context

An API receiving an HTTP request with `traceparent`/request context logs `trace_id` alongside its span. When calling a downstream service, context must propagate over the protocol and instrumentation; generating random `trace_id` values per log line does not link services.

~~~text
HTTP request X
  orders-api log: trace_id=T, span_id=A
  → payment-api log: trace_id=T, span_id=B
  → database-client log: trace_id=T, span_id=C
  → dashboard can filter all logs by T
~~~

Traces and logs have different retention and sampling. A trace may be dropped by sampling while logs with that trace ID still exist; queries should handle that case rather than reporting "no logs found".

### 8.5. Do not put sensitive data into keys/labels

Avoid using user emails, session tokens, full request URLs, account numbers, or raw SQL queries as **labels/index keys**. They raise cardinality/index cost and create privacy risks. Appropriate fields can remain in a **controlled payload** or be stripped/redacted at the source; index only stable dimensions such as cluster, namespace, service, and environment.

### 8.6. How should multiline exceptions be handled?

Plain-text stack trace:

~~~text
2026-11-29 02:18:00 ERROR service request failed
java.lang.IllegalStateException: sample
  at example.OrderService.call(OrderService.java:41)
  at example.Controller.handle(Controller.java:12)
~~~

If the app can emit single-line JSON with `error.type`, `error.message`, and `error.stacktrace` (bounded in length and scrubbed of sensitive data), collectors understand boundaries much more easily. If the app cannot be changed, use multiline rules with timestamp prefixes, timeouts, and max sizes; verify that log events from different containers/streams **are not merged together**.

**Never log giant stack traces or unbounded raw request bodies**: even structured logging can cause log floods and node disk pressure.

### 8.7. Timestamps and timezones

A log record can carry three timestamps:

~~~text
App event time:       02:00:00.100Z
CRI recorded time:    02:00:00.105Z
Backend ingest time:  02:00:08.900Z
~~~

If an agent lags by 8 seconds, dashboard queries by ingest time shift the event away from the request trace. Standardize on UTC, keep node/container clocks synchronized, and deliberately configure the backend's choice of event time vs. ingest time. On timestamp parse errors or clock skew, do not silently drop records; route them to bounded fallback/error metrics.

## 9. Reliability: backpressure, buffers, retries, duplication, and loss

### 9.1. Log pipelines have multiple points of potential data loss

~~~mermaid
flowchart LR
    APP["App stdout/stderr"] --> FILE["Node CRI file"]
    FILE --> AGENT["Collector + checkpoint"]
    AGENT --> QUEUE["Buffer / batch / retry"]
    QUEUE --> NET["Network / egress gateway"]
    NET --> SINK["Ingestion backend"]
    SINK --> STORE["Indexes + retention storage"]
    FILE -.->|"Rotated before read"| LOSS1["Loss"]
    QUEUE -.->|"Buffer full / retries exhausted"| LOSS2["Loss"]
    NET -.->|"Retry after uncertain ack"| DUP["Duplicate"]
~~~

No step provides **exactly-once** delivery merely by enabling `retry: true`. Backend ACK status can be ambiguous after a network timeout, causing agent retries and duplicates. If a node fails completely before shipping, unshipped logs may be lost. Pipelines must define realistic **delivery semantics**, such as best-effort/at-least-once within buffer bounds, and design deduplication if required.

### 9.2. In-memory or on-disk buffering?

| Buffer | Pros | Cons |
| --- | --- | --- |
| In-memory | Fast, minimal disk writes | Lost on agent crash/restart; bounded by RAM |
| Local disk on node | Can survive agent process restarts | Consumes ephemeral storage; lost if node is replaced |
| External durable queue | More independent from Pod/node lifecycle | Adds network, cost, broker ops/backlog |
| Backend write-ahead log/ingestion queue | Absorbs bursts | Depends on backend durability, backpressure, retention |

If using disk buffers, cap buffer size so the **collector cannot fill the node**. Disk buffers on hostPath or PVC carry sensitive-data access risks; enforce encryption/access/lifecycle policies. Placing buffers on the same filesystem as CRI logs can cause storage contention during an incident.

### 9.3. Backpressure when the backend slows down

Example:

~~~text
Applications produce:     30 MiB/min
Collector sends:          20 MiB/min
Backlog growth:           10 MiB/min

Buffer available:         300 MiB
Approximate time to full: 30 min (excluding variation/overhead)
~~~

After that window, the collector must **pause reading, drop records, spill to disk, or retry** per configuration. If pausing reads allows kubelet to keep rotating files, older logs can still be lost. A reliable pipeline needs:

- Ingestion/buffer capacity sized for expected bursts and outage windows.
- Backoff retries and bounded queues to avoid self-DoSing the backend.
- Intentional sampling/filtering for non-critical debug logs.
- Metrics for dropped records, retries, failed exports, buffer utilization, and source lag.
- Alerts when backend log receipts drop unusually **relative to input**, not only when the backend process dies.

### 9.4. Duplicate logs: causes and checks

Duplicate records can result from:

- Two collectors simultaneously tailing `/var/log/containers` and `/var/log/pods`.
- Agent restarts losing checkpoints and re-reading earlier segments.
- Backend receiving a batch while ACK is lost, prompting an agent retry.
- An app shipping remote logs directly while a sidecar/node agent also ships stdout.
- Multiple DaemonSets/logging addons from provider and platform running together.
- Multiline parsers splitting/merging improperly and re-emitting fragments.

Identify sources using **cluster ID + Pod UID + container ID + stream + file identity/offset + timestamp/event ID** per backend capabilities. Not every log carries a stable unique ID; naive dedup heuristics can drop two legitimate events with identical text. Track duplicate metrics and establish clear pipeline ownership rather than blindly stripping matching text.

### 9.5. Why collector liveness is not enough

A collector Pod that is `Running/Ready` can still:

- Lack the right host log mount.
- Fail to follow symlink targets after rotation.
- Hit CRI/JSON parse errors and drop all records.
- Ship data to the wrong cluster/tenant index.
- Fill its buffer while the backend returns 429/5xx.
- Be blocked by network egress or TLS certificate errors.

**Verify end-to-end** using a harmless log canary with a unique marker, query the backend, measure ingest lag, and verify metadata. Never log fake credentials or PII in a canary.

### 9.6. High-priority data should not rely solely on stdout

Security audits, financial transactions, or compliance evidence may require durable event processing, integrity, replay/immutable storage, and strict SLAs. For such data, applications may need to write **business/audit events** to a transactional outbox, queue, or dedicated audit pipeline alongside operational logs. Never rely solely on node stdout logs + best-effort shipping to guarantee zero transaction loss.

## 10. Retention, indexing, and centralized cost

### 10.1. Node retention differs from backend retention

~~~text
Node local container logs:
  bounded by file size/count + Pod/node lifecycle

Backend operational logs:
  e.g. hot 7 days, warm 30 days, archive 90 days
  (POLICY EXAMPLE ONLY; not a Kubernetes default)

Audit/security logs:
  separate retention per organizational/regulatory requirements
~~~

Design the two lifecycles **independently**. Keeping 5 rotated files on a node does not grant 30 days of history. Keeping 90 days in the backend still leaves a 2-hour hole if an agent lost data during a 2-hour outage.

### 10.2. Estimating ingest volume

Suppose a namespace has 30 Pods, each emitting 100 KiB/minute on average:

~~~text
30 Pods × 100 KiB/min = 3000 KiB/min ≈ 2.93 MiB/min
60 min × 24 h ≈ 4.12 GiB/day (estimated binary units)
30 days ≈ 123.6 GiB raw payload (before compression/index/replicas)
~~~

Actual backend storage can differ due to compression, indexes, replicas, metadata, sampling, and retention tiers. Bursts from error loops or debug logging can far exceed averages. Measure **actual bytes/s and p95/p99**, rather than budgeting by Pod count alone.

### 10.3. Avoiding high-cardinality labels

Backends like Loki/Elastic/OpenSearch use different indexing strategies; do not apply one product's exact technical rule to every backend. However, using rapidly varying dimensions (`request_id`, `pod_uid`, full URL with query strings, `user_id`) as labels/indexed dimensions can create **huge numbers of streams/index entries** and inflate cost and query latency.

Design:

- Use low-change dimensions for labels/indexes: `cluster`, `namespace`, `service`, `environment`, and possibly `level` depending on backend.
- Keep `request_id`/`trace_id` in structured payloads; index/search as suited to the backend rather than blindly attaching them as stream labels.
- Control labels injected from Pods/Namespaces, preventing tenants from creating unbounded dimensions.
- Set retention by log class: debug, operational app, security/audit.

### 10.4. Cost controls do not mean discarding critical errors

Ways to reduce cost:

1. Exclude low-value health-check access logs per policy while preserving error rates and latency as metrics.
2. Sample DEBUG/INFO logs under control; remember sampling can miss rare events.
3. Rate-limit log spam at the app/gateway, not only at the collector after the node disk is already written.
4. Emit metric counters/histograms instead of logging an event for every internal tick.
5. Move logs across retention tiers based on log class and incident response needs.
6. Standardize structured fields to avoid indexing redundant or unnecessary data.

**Never sample security audit or compliance-mandated records arbitrarily.** Any log dropping must have an owner, clear requirements, and an investigative impact review.

## 11. Log data security and access permissions

### 11.1. Logs are sensitive data

Application logs can contain:

- Session cookies, Authorization headers, API keys, refresh tokens.
- Customer details, addresses, emails, personal identifiers, or business context.
- SQL query parameters, payment metadata, internal URLs.
- Stack traces, environment variables, command-line arguments, and system paths.
- Secret values accidentally printed by developers while debugging.

Hence there is no such thing as "it's just logs, anyone can read them". `pods/log` read access and backend access can constitute **sensitive data access**, and must align with data classification and tenant boundaries.

### 11.2. Protection at the source

Prioritize **never logging secrets in the first place**:

~~~python
# Illustrative redaction example, not a complete security framework.
SENSITIVE_KEYS = {"password", "authorization", "api_key", "token"}

def safe_fields(fields):
    return {
        k: ("[REDACTED]" if k.lower() in SENSITIVE_KEYS else v)
        for k, v in fields.items()
    }
~~~

This is only a simple key allow/deny example: secrets can appear inside nested JSON, free-text messages, differently named headers, or encoded strings. Production should enforce a **logging schema allowlist**, avoid logging raw request/response bodies unless mandatory, and maintain appropriate tests/secret-scanning policies.

### 11.3. Collector redaction is a supplemental layer, not a final guarantee

If an agent reads raw Secrets from a node log file and redacts them before shipping, sensitive data **already existed on the node**. If pipeline debug/error logs record the raw original payload, data can still leak. Collector/backend redaction reduces spread but does not replace source-level protection.

When redaction hits parse errors or unexpected fields, apply a safe fallback policy: quarantine the record in a protected zone, strip dangerous fields, or drop per classification/incident policy rather than shipping raw bytes to tenant dashboards.

### 11.4. Node collectors have access to logs of many Pods

A collector permitted to read `/var/log` on a node can inspect data across **multiple namespaces/tenants**. User RBAC for `pods/log` does not constrain a collector's hostPath access. Therefore:

- Run platform-owned agents; do not let tenants install arbitrary hostPath agents.
- Protect kubelet/node filesystem access; avoid privileged collectors unless strictly required.
- Isolate output credentials by cluster/tenant/security domain.
- Enforce egress only to approved logging gateways/backends.
- Use mTLS/TLS and rotate agent secrets/identities.
- Enforce backend multi-tenant routing without trusting self-declared app tenant labels.
- Keep agent images/plugins updated and evaluate supply-chain trust.

### 11.5. Kubernetes RBAC and backend authorization are two layers

~~~text
User → kubectl logs
  Kubernetes authn/RBAC for pods/log

User → Logging dashboard
  Logging backend authn/authz/tenant IAM/RLS/index permissions

Collector → Kubernetes API metadata
  ServiceAccount + narrow Kubernetes RBAC

Collector → Log backend
  TLS + backend credential/IAM + write-only scope where possible
~~~

**Never automatically equate "anyone with `get pods` can view all logs in the backend".** Backends may require stricter policies for PII/audit logs. An application team's namespace role should not grant queries over cluster-wide audit logs without justification and approval.

### 11.6. TLS and storage encryption

Collectors should use encrypted transport and verify server identity when shipping logs; backend storage should enforce encryption at rest and key management per policy. Never use `insecure_skip_verify` or unencrypted HTTP to "fix ingestion errors" in production. On TLS errors, inspect the CA chain, SAN/hostname, clocks, certificate rotation, and proxy paths.

### 11.7. Log injection and terminal escapes

If an app prints unescaped user-supplied strings (newlines, ANSI escape codes, JSON control chars), logs can suffer **line forging** or deceptive rendering in terminals/dashboards. Structured JSON serialization, escaping, schema validation, and safe rendering mitigate this risk. Never concatenate raw user input into plain-text log prefixes like `2026-11-29 ERROR admin...` that can mislead readers.

### 11.8. Retention, deletion requests, and legal rules

Log lifecycles may be governed by internal policies, personal-data regulations, or industry/jurisdictional compliance. Define owners, collected fields, storage locations, retention periods, read/export/delete rights, legal holds, and auditability. Do not assume a "Kubernetes standard retention period": Kubernetes does not dictate external logging backend retention.

## 12. Safe lab: observing stdout, stderr, and two containers in one Pod

This lab creates only **namespace `container-log-lab`** and one two-container Pod running harmless commands with a bounded message count. Do not create log storms, modify kubelet rotation, SSH into production nodes, log tokens/Secrets, or **request hostPath access**.

### 12.1. Verification goals

After the lab, you will have observed:

1. Container `app` emits structured events to **stdout** and **stderr**.
2. `kubectl logs` displays both streams in standard output, without **necessarily labeling stdout vs. stderr** like raw CRI records.
3. The Pod has two containers; use `-c app` or `-c helper` to read the intended container's logs.
4. `--tail`, `--timestamps`, `--since`, and `-f` alter how logs are fetched/displayed.
5. `kubectl logs --previous` is **inapplicable** when a container has no prior terminated instance.
6. Local logs differ from a centralized backend: the backend has data only if a cluster logging pipeline is installed and ingesting.
7. Kubernetes Events/Pod conditions are supplemental sources, not application stdout.

### 12.2. Preflight and permissions

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl auth can-i create pods -n container-log-lab
kubectl auth can-i get pods/log -n container-log-lab
kubectl get namespace container-log-lab
~~~

**Proceed only on an approved test cluster.** If the namespace already exists or holds someone else's workloads, do not overwrite/delete it; pick a new namespace per procedure and update all references. If you lack namespace creation rights, ask the platform team for a lab namespace.

`get pods/log` may be needed to read container logs; never ask for `cluster-admin` or use a shared kubeconfig just to read logs.

### 12.3. Create namespace with Pod Security Restricted when permitted

~~~bash
kubectl create namespace container-log-lab

# Label only the lab namespace you manage.
kubectl label namespace container-log-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace container-log-lab --show-labels
~~~

Never modify PSA labels on shared namespaces. If the cluster does not enforce Pod Security Admission, labeling may not enforce anything; still keep the hardened Pod security settings in the manifest. If a provider policy differs, read the exact message instead of disabling policy.

### 12.4. Pod with an app writing JSON to stdout and stderr

Save `log-stream-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: stream-demo
  namespace: container-log-lab
  labels:
    app: stream-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c"]
      args:
        - |
          i=1
          while [ "$i" -le 6 ]; do
            printf '{"level":"INFO","event":"sample_tick","component":"app","seq":%s}\n' "$i"
            printf '{"level":"WARN","event":"expected_demo_warning","component":"app","seq":%s}\n' "$i" >&2
            i=$((i+1))
            sleep 2
          done
          sleep 1200
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: helper
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c"]
      args:
        - |
          echo '{"level":"INFO","event":"helper_started","component":"helper"}'
          sleep 1200
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Checkpoints:**

- No `hostPath`, privileged containers, or cloud credentials.
- `automountServiceAccountToken: false` because the app does not call the Kubernetes API.
- The two containers print only **13 harmless JSON events** (12 from `app`, 1 from `helper`), then sleep for observation.
- No infinite logging loop: after six iterations, both processes simply sleep. Small CPU/memory limits prevent meaningful load.
- `securityContext` fields target PSS Restricted compatibility for Linux workloads on supporting versions; your cluster's admission policies may differ.
- Images/tags are for learning only; production requires approved registries, pinned digests/provenance, and security scanning.

### 12.5. Server-side dry-run then create

~~~bash
kubectl apply --dry-run=server -f log-stream-demo.yaml
kubectl apply -f log-stream-demo.yaml

kubectl -n container-log-lab get pod stream-demo -o wide
kubectl -n container-log-lab wait \
  --for=condition=Ready pod/stream-demo --timeout=180s
~~~

If dry-run or Pod creation is denied by admission/RBAC, **stop** and read the message; do not escalate privileges or enable privileged mode just to "make it run". If the Pod stays Pending, check node capacity, image pull, policies, and Events. The lab needs no Service or inbound network access.

### 12.6. Read logs with the right container and limits

~~~bash
# Container app has both JSON INFO (stdout) and WARN (stderr).
kubectl -n container-log-lab logs pod/stream-demo -c app \
  --timestamps=true --tail=30

# Container helper has one separate event:
kubectl -n container-log-lab logs pod/stream-demo -c helper \
  --timestamps=true

# Inspect multiple containers with prefixes:
kubectl -n container-log-lab logs pod/stream-demo \
  --all-containers=true --prefix=true --tail=20

# Filter relative time window:
kubectl -n container-log-lab logs pod/stream-demo -c app \
  --since=5m --tail=30
~~~

Example lines that may appear:

~~~text
2026-11-29T...Z {"level":"INFO","event":"sample_tick","component":"app","seq":1}
2026-11-29T...Z {"level":"WARN","event":"expected_demo_warning","component":"app","seq":1}
~~~

Exact timestamps, stdout/stderr interleaving order, and prefix formatting depend on runtime/kubectl. **Do not expect raw `stdout F`/`stderr F` tags**: `kubectl logs` normally serves payloads/timestamps rather than raw CRI file lines. To view stream tags in centralized logs, the collector must preserve/enrich that field.

### 12.7. Live follow

The Pod writes 12 app events in roughly the first 12 seconds; to observe `-f` streaming, run the command **right after creating the Pod**:

~~~bash
kubectl -n container-log-lab logs pod/stream-demo -c app \
  --follow --tail=10 --timestamps=true
~~~

If all events finished printing before follow started, `-f` waits with no new logs because the command entered `sleep 1200`. That is expected behavior, **not a broken pipeline**. Stop with Ctrl+C; do not turn the script into an infinite log loop just to get continuous output.

### 12.8. Inspect Pod spec, Events, and container states

~~~bash
kubectl -n container-log-lab describe pod stream-demo
kubectl -n container-log-lab get pod stream-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl -n container-log-lab get pod stream-demo \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl -n container-log-lab get events --sort-by=.lastTimestamp
~~~

Node name, restart counts, and Events help trace log sources if an app/container is not Ready. This lab does not intentionally restart containers; if `--previous` has no logs, that is expected.

### 12.9. Verify centralized logs if the cluster has a logging stack

If your team/platform **granted access** to the backend dashboard:

1. Filter by cluster ID and namespace `container-log-lab`.
2. Filter by Pod `stream-demo` or Pod UID, then container `app`.
3. Search for `event=sample_tick` or `event=expected_demo_warning` during the lab timeframe.
4. Check event count, ingest lag, timestamps, and metadata. Note that a JSON parser may keep the payload as a raw string or extract distinct fields depending on pipeline settings.
5. If missing, check agent coverage on the scheduled node, input paths, buffers, and backend ingestion. **Do not install a duplicate collector when the platform already runs one**.

**If the cluster has no centralized logging, seeing no logs in a dashboard is normal.** The lab still meets its stdout/stderr and `kubectl logs` goals. Never create personal cloud logging accounts or send data to unapproved external endpoints.

### 12.10. Do not create log floods or alter node rotation to learn

This lab **does not attempt**:

- Writing infinite logs to fill filesystems and trigger `DiskPressure`.
- Changing kubelet `containerLogMaxSize`/`containerLogMaxFiles` on nodes.
- SSHing into production nodes or reading `/var/log/pods` of other tenants.
- Mounting hostPath `/var/log` into application Pods.
- Printing Secrets, bearer tokens, or customer data to "test redaction".
- Deleting shared logging DaemonSets or namespaces.

Rotation/backpressure/incident scenarios should be **simulated in isolated environments with fake data and capacity guardrails** managed by platform owners, not daily labs on shared clusters.

### 12.11. Cleanup

~~~bash
kubectl -n container-log-lab get pods
kubectl delete namespace container-log-lab
~~~

**Delete only if you created this namespace yourself and it holds no one else's resources.** Deleting the Pod/namespace can wipe local logs; if the backend already ingested them, records remain per retention policy. Work with the log retention owner if your environment requires purging lab test data from the backend.

## 13. Troubleshooting along the log path: source → file → agent → backend → query

### 13.1. Layered diagnostic flow

~~~text
1. Does the app emit events to stdout/stderr?
   │
   ├─ No → Check app logging config, buffering/flushing, error handling.
   └─ Yes
       ↓
2. Is the container running in the right Pod/container instance?
   │
   ├─ No → Select right -n/-c, restart status, --previous if retained.
   └─ Yes
       ↓
3. Does kubelet serve logs in kubectl logs?
   │
   ├─ No → Kubelet/node health, log file rotation/path, Pod lifecycle, RBAC.
   └─ Yes
       ↓
4. Is the log agent running on the right node and reading the source?
   │
   ├─ No → DaemonSet coverage, mounts, symlinks, parsers, checkpoints.
   └─ Yes
       ↓
5. Is the agent shipping successfully to the backend?
   │
   ├─ No → Network, TLS, auth, 429/5xx, retries/buffers, backpressure.
   └─ Yes
       ↓
6. Does the backend query match cluster/tenant/time/labels?
   │
   ├─ No → Ingest timestamp, parser, index/retention/authorization.
   └─ Yes → Check event completeness/dedup, alert rules, and SLOs.
~~~

### 13.2. Read-only command set for application/Pod

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER> \
  --timestamps=true --tail=100
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER> \
  --previous --tail=100
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl auth can-i get pods/log -n <NAMESPACE>
~~~

If `--previous` errors because no prior container instance exists, check current logs and container state; never restart a production Pod just to generate "previous" data.

### 13.3. When kubectl logs has data but the backend does not

This narrows the problem down nicely: app → CRI → kubelet works for current logs. Check next:

- Is the DaemonSet/logging agent **running on the node hosting the Pod**?
- Are container log paths/symlink targets mounted read-only properly?
- Do input globs and CRI parsers match the runtime log format?
- Is the agent filtering out namespaces/containers or dropping INFO/WARN messages?
- Is the agent queue full, output failing TLS/credentials, or blocked by an egress NetworkPolicy?
- Are backend retention/index/tenant query settings correct?
- Is event time outside the query window due to clock skew or parse errors?

Do not alter app logging to write extra files or enable cluster-wide DEBUG when the fault lies in the collector or backend.

### 13.4. When the backend has data but kubectl logs does not

Logs may have shipped earlier before **node files rotated or the Pod was deleted**. The backend retains them per policy. That does not mean backend data is wrong. Check:

- Query time range and Pod UID/container ID instead of Deployment name alone.
- Was the Pod rolled out/recreated with a new UID?
- Does kubelet only retain the latest log file, or was the previous instance cleaned up?
- Are you targeting the right container and namespace?
- Does the backend have duplicates or event times differing from node time?

### 13.5. Kubelet/container runtime logging failures

With platform owner involvement and appropriate node access, inspect node conditions, runtime health, kubelet journal, log paths/disk/inodes, and rotation status. On managed clusters, use node diagnostics or managed logging support rather than unauthorized SSH.

**Never delete `/var/log/pods` or `/var/log/containers` arbitrarily to free disk**: this destroys evidence, breaks kubelet/collector offsets, and fails to stop the underlying log flood. Use log rotation/cleanup per platform runbook.

### 13.6. When `DiskPressure` and node evictions occur

~~~bash
kubectl get nodes
kubectl describe node <NODE_NAME>
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Node `DiskPressure` can come from image layers, writable container filesystems, local logs, `emptyDir`, agent buffers, or host service files. Use approved node metrics, filesystem accounting, and OS logs to pinpoint usage; do not assume all disk consumption is CRI logs.

Mitigations:

1. If an app is flooding logs, reduce log volume at the source and/or adjust traffic/debug levels per owner.
2. If an agent is backlogged, fix backend/network/retry policies and bounded buffers.
3. If rotation is not working, inspect kubelet/runtime log rotation config, disk/inodes, and permissions.
4. Plan node disk capacity, image/container cleanup, log retention, and ephemeral-storage limits.
5. For untrusted nodes or data-integrity issues, isolate/reprovision per runbook while preserving needed evidence prior to cleanup.

Do not treat adding node disk capacity as the sole fix if log floods scale with Pod count and lack admission or log-volume controls.

## 14. Managing node logs: journald, filesystems, rotation, and visibility

### 14.1. Do not apply one retention policy to every source

On a Linux node, distinguish at least:

| Source | Common storage mechanism | Who owns rotation/retention? |
| --- | --- | --- |
| App stdout/stderr via CRI | Container log files under Pod log directory | Kubelet/CRI runtime per config |
| Kubelet daemon logs | systemd-journald or service logging | Node OS/service manager config |
| Container runtime daemon logs | journald/OS service logging | Node OS/runtime owner |
| Kernel/system diagnostics | journald/kernel ring buffer/syslog | Node OS logging policy |
| CSI/CNI DaemonSet container stdout | CRI Pod log files | Kubelet and collector |
| App writing files into a PVC | App/sidecar file rotation | App/storage team; not rotated by kubelet |
| Logging agent buffers | Dedicated memory/disk/queues | Logging platform owner |
| Central backend | Object/index storage lifecycle | Observability/data governance owner |

If an operator increases `containerLogMaxFiles` while `journald` is filling the node disk, that change will not fix the root cause and could even worsen local storage pressure. If an app writes files to a PVC, kubelet CRI log rotation does not touch those files.

### 14.2. Journald has its own retention and rate limits

On nodes running systemd-journald, journal storage configuration has size and rate-limiting options. **Conceptual example**, not a production config to apply directly:

~~~ini
# SIMULATED journald.conf fragment, do not apply directly to nodes.
[Journal]
SystemMaxUse=1G
RuntimeMaxUse=200M
RateLimitIntervalSec=30s
RateLimitBurst=10000
~~~

General meaning:

- `SystemMaxUse` caps persistent journal disk usage per supported configuration.
- `RuntimeMaxUse` caps volatile/runtime journal usage.
- `RateLimitIntervalSec`/`RateLimitBurst` can cause journald to **rate-limit/drop** excess messages when emission rate spikes, depending on features/version.

Defaults, unit syntax, and `Storage` modes depend on OS image/distribution. **Never apply these values to production nodes straight from study notes**: owners must verify disk layout, journald semantics, and incident retention needs.

### 14.3. OS logrotate is not the default tool for rotating CRI files

Some host files in `/var/log` are managed by **logrotate** or dedicated logging services. Never configure logrotate to operate simultaneously on CRI files managed by kubelet without an explicit design: two controllers rotating the same file can corrupt offsets, lose logs, or complicate debugging.

When a filesystem fills up, the platform team must classify files by owner:

~~~text
CRI container logs  → kubelet/CRI lifecycle
Journald            → journald storage/rate/rotation
Application files   → dedicated app/sidecar/agent
Collector buffers   → collector-specific retention/limits
Other host logs     → system tools/logrotate per policy
~~~

### 14.4. Calculating disk budget for the rotation window

Suppose a node runs **40 containers** writing 25 KiB/s each on average during an incident:

~~~text
Aggregate write rate:
  40 × 25 KiB/s = 1000 KiB/s ≈ 0.977 MiB/s

Over 10 minutes:
  1000 KiB/s × 600 s = 600000 KiB ≈ 586 MiB

Over 1 hour:
  1000 KiB/s × 3600 s = 3600000 KiB ≈ 3.43 GiB
~~~

This is a **raw estimate excluding** rotated segments, write amplification, journald/system logs, images, writable layers, collector disk buffers, and compression. If the backend suffers a 1-hour outage and the agent must hold all records locally, the node needs enough buffer/retention window for peak expected throughput. If kubelet rotation retains less than the volume generated during the outage, the collector can lose messages before shipping.

### 14.5. Node filesystem isolation and monitoring

Nodes commonly have filesystems/signals monitored by kubelet such as `nodefs`, `imagefs`, and—depending on runtime layout—separate filesystems for container layers. Node log paths and storage placement affect eviction and garbage collection. Actual layouts vary:

- Root filesystem and image filesystem may be shared or separated.
- Container logs may share a filesystem with kubelet root dir or live on a separate configured path.
- Collector disk buffers may sit on rootfs, hostPath, emptyDir, or a dedicated volume.
- OS journal may be persistent at `/var/log/journal` or volatile depending on configuration.

**Do not assume from a single "disk 80%" line that all volumes and logs share one filesystem.** During investigation, map mountpoints/usage alongside node signals; only node owners should operate on host filesystems.

### 14.6. Protecting logs on multi-tenant nodes

A node hosts Pods from multiple namespaces; anyone with host filesystem access to CRI logs or journald can read logs from multiple workloads even if Kubernetes RBAC denies `pods/log` on those namespaces. Therefore:

1. Restrict SSH/root/node-admin access.
2. Never grant hostPath log directories to untrusted Pods.
3. Harden the logging DaemonSet with platform-owned identities, image policies, and node security controls.
4. Isolate tenants in the logging backend using verified namespace/cluster metadata.
5. Where strict compliance isolation is required, consider dedicated nodes/clusters rather than relying solely on backend label filtering.

### 14.7. Node-level health indicators

| Metric / event | Interpretation |
| --- | --- |
| Node condition `DiskPressure` | Node storage/inode pressure, not necessarily caused by app logs |
| Local filesystem used/free/inodes | Capacity of filesystems holding container logs/journal/buffers |
| Kubelet log rotation failures | Local log lifecycle may be malfunctioning |
| Collector source read lag | Agent is falling behind file write rate |
| Collector buffer bytes / dropped records | Risk of data loss or node disk pressure |
| Backend 429/503, retry count | Ingestion bottleneck |
| Events `Evicted`/`NodeHasDiskPressure` | Impact on Pod availability |
| Journal rate-limit/drop counters | Host service logs may be getting dropped |
| Node replacement rate | Local history risks disappearing |

## 15. Container and node log troubleshooting table

| Symptom | Possible cause | Verification and remediation direction |
| --- | --- | --- |
| `kubectl logs` returns `Forbidden` | Missing `pods/log` permission or other authn/authz failure | `kubectl auth can-i get pods/log -n ...`; request approved RoleBinding |
| `kubectl logs` returns `container not found` | Wrong container name or Pod lifecycle changed | `kubectl get pod -o yaml`, `containerStatuses` |
| `kubectl logs` empty yet app is working | App writes to a file, un-flushed buffers, wrong container, or no output yet | App logging config, stdout/stderr, select right `-c` |
| `kubectl logs --previous` errors | No previous terminated instance or logs were cleaned up | Restart count, Pod status; use central logs if available |
| Logs disappear after rollout | Pod/container ID changed, old Pod cleaned up | Query backend by Pod UID/owner + time range |
| Only tail end of logs visible | Kubelet rotation / active file limitation | Check `containerLogMaxSize`, log write rate, collector ingestion |
| JSON parse failures in backend | CRI wrapper not stripped or invalid app JSON | CRI parser, payload schema, bad-record metrics |
| Stack trace split across records | Multiline/partial parsing not configured | CRI `P/F` reassembly + multiline app rules |
| Single event recorded twice | Two agents/input globs, checkpoint retry, or app dual shipping | Inspect source paths, output routes, agent restarts |
| Backend lacks new Pod logs | Agent down/node uncovered, network/TLS/backend failure | DaemonSet coverage, input offsets, queue/retry/429 |
| App logs present but kubelet logs missing | Node host journal not collected | Node system log pipeline, journald collector support |
| Backend logs missing one node | DaemonSet blocked by taint/selector/OS | Node list vs. agent Pods, tolerations/OS architecture |
| Agent reports file not found on symlink | HostPath mount omits symlink target, rotation changed path | Mount paths, symlink resolution, file identity |
| Collector reads but fails to send | Wrong credentials, TLS CA, NetworkPolicy, DNS, backend rate limits | Output exporter metrics, TLS/egress config |
| Events show `FailedScheduling` with no app logs | Pod never started a container | Inspect scheduler Events, do not wait for stdout |
| Pod `ImagePullBackOff` has no app logs | Container never started | Image pull events, registry authentication |
| Pod `OOMKilled` with final logs missing | Process killed before flush, buffering, collector lag | `--previous`, container status, central logs |
| Node `DiskPressure` | CRI logs, journald, images, emptyDir, buffers, inodes | Node filesystem metrics, kubelet Events, per-source budgets |
| Collector buffer full | Backend outage or insufficient throughput | Ingest QPS/bytes, retries, buffer tuning, source rate |
| Skewed timestamps or missing query hits | Clock skew, event time vs. ingest time parsing | Timestamps across all 3 layers, UTC/NTP, query range |
| Logs appear under wrong tenant | Metadata enrichment/routing bug or spoofed tenant label | Pod UID, cluster identity, trusted metadata, backend ACL |
| Log message contains token/PII | App mis-logged or pipeline failed to redact | Incident response, credential revoke/rotation, data governance |
| Host journald logs lost | Journal rotation/rate limit/reboot/volatile storage | Journald config, capacity/rate metrics, central shipping |
| Managed API server logs unfindable | Provider restricts control-plane logging | Cloud logging/diagnostic settings, provider docs |
| Changing log level INFO→DEBUG causes cost spike | High-volume output + ingest/index amplification | Log volume, quota/cost alerts, release controls |

### 15.1. Distinguishing "app not running yet" from "app not logging"

A Pod `Pending` due to unschedulability, image pull failures, or volume mount errors typically **has no process writing stdout/stderr yet**. `kubectl logs` having no output is expected. Check Pod Events and container states rather than rushing to fix the logging agent.

### 15.2. Distinguishing pipeline failure from bad query

The backend may have ingested logs while the dashboard filters incorrectly:

- Wrong cluster/project/tenant.
- Old namespace alias, old Pod name, or changed owner label.
- Query time range too narrow or timezone offset.
- Severity filter showing ERROR only while app logs INFO.
- Parser did not extract `event`/`request_id` as expected.
- Retention/index lifecycle moved data to cold/archive tier.

Query by **Pod UID + broad time window + exact harmless marker** before concluding the agent dropped logs.

### 15.3. When node logs are needed, do not over-open host access

An app user with `get pods/log` **does not necessarily have node SSH/`journalctl` access**. When root cause lies in kubelet/runtime, file a ticket with the platform owner including Pod namespace/name/UID/node, timestamps, Events, and redacted error messages; never propose mounting `/var/log` into an app Pod or granting `privileged` to debug.

### 15.4. When app logs emit more data than needed

Turning on cluster-wide DEBUG logging to diagnose a minor incident can trigger log storms, high disk usage, cost spikes, and even severe observability failures. Raise verbosity only per service/Pod with **time-bound config**, size caps, and owner approval. After the incident, revert to normal logging levels and check volume/retention.

## 16. Six real-world scenarios

### 16.1. Case study: CrashLoopBackOff and `--previous`

**Context:** Deployment `checkout-api` has a Pod restarting continuously. A developer checks `kubectl logs` on the current container, sees only a few startup lines, and misses the pre-crash stack trace.

**Investigation:**

~~~bash
kubectl -n checkout get pod <POD_NAME> \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl -n checkout logs pod/<POD_NAME> -c api \
  --previous --tail=100 --timestamps=true
kubectl -n checkout describe pod <POD_NAME>
~~~

If kubelet still holds the previous instance log, `--previous` can reveal the exception before restart. If the Pod was rolled out/recreated or old logs were cleaned up, check the central backend. **There is no guarantee all 15 restarts remain readable from kubelet**.

**Lesson:** current instance logs, previous instance logs, and centralized history are three distinct retrieval scopes.

### 16.2. Case study: Node DiskPressure from a log flood

**Context:** a service raises logging to DEBUG during testing on a shared cluster. Dozens of Pods print an event per request/object, spiking write rate. Nodes still have CPU/RAM headroom yet report `DiskPressure`; several Pods get evicted.

**Investigation path:**

1. Check when the log level changed and service bytes/s.
2. Inspect node disk/inode pressure, container log volumes, journald, and collector buffers.
3. Check kubelet rotation settings, agent source lag, and backend ingestion errors.
4. Curb spam in the app through change processes while preserving security-critical logs.
5. Review capacity/retention/quotas and early alerting.

**Do not:** run recursive deletes on `/var/log/pods` or stop all logging agents on production. That destroys evidence and corrupts checkpoints.

**Lesson:** stdout logs consume **node ephemeral storage**—they are not "free" just because the app creates no explicit file.

### 16.3. Case study: Every event appears twice in the backend

**Context:** after installing OpenTelemetry Collector, dashboards show every log event from a Pod duplicated. Kubelet/`kubectl logs` still shows only one copy.

**Source check:**

~~~text
Log event in CRI file:                   1 time
Collector A reads /var/log/containers:   1 record
Collector B reads /var/log/pods:         1 record
Backend:                                 2 records
~~~

Or a single collector retried after an ACK timeout, creating duplicates. Correlate agent metadata, source offsets, and ingest timestamps to pinpoint the cause; do not assume every duplicate comes from reading two paths.

**Solution:** enforce single input/output ownership per source, deduplicate by policy where appropriate, use durable checkpoints, and inspect retry behavior. **Lesson:** never deploy overlapping logging agents on the same source without a routing/dedup plan.

### 16.4. Case study: Missing logs in managed Kubernetes

**Context:** a team has Pod read access in an application namespace and runs `kubectl logs` normally, yet cannot find API server logs when debugging a webhook issue.

**Possible cause:** managed control planes do not expose control-plane component logs as user-inspectable Pods, or diagnostic control-plane logging has not been enabled / lacks query permissions under provider IAM.

**Workflow:**

- Separate app logs from API server/controller/audit logs.
- Review provider logging settings, permissions, retention, and cost.
- Combine Kubernetes audit/Events from granted sources rather than trying to reach etcd/control-plane nodes.
- For self-managed clusters, inspect static Pods and host service logs through the owner.

**Lesson:** `kubectl logs -n kube-system` does not automatically equal "all control-plane logs".

### 16.5. Case study: Token printed to application logs

**Context:** a developer adds debug logging that prints request headers, including `Authorization: Bearer ...`. The log agent already shipped data to a backend queryable by many people.

**Appropriate response:**

1. Stop logging headers/credentials via a safe deploy/config change.
2. Determine token scope, audience, expiry, RBAC/IAM, and exposure window.
3. Revoke/rotate credentials with the owner and audit access logs for signs of abuse.
4. Trace everywhere data traveled: node files, collector buffers, brokers, backend, dashboard exports, tickets.
5. Clean up per data retention/incident response, without assuming deleting one dashboard entry removes all copies.
6. Add schema allowlist/redaction tests at source and pipeline.

**Lesson:** logs are an **accidental exfiltration path**; backend RBAC, retention, and exports are security boundaries too.

### 16.6. Case study: Backend downtime drops one hour of logs while Pods stay Running

**Context:** the logging backend goes down for 90 minutes. Node agents keep reading/queuing logs, yet disk buffers only hold ~20 minutes. Kubelet rotation deletes older segments before agents can ship them.

**Observations:** `kubectl logs` may still show recent lines; the backend has a gap during the outage or shows some duplicates post-recovery from retries.

**Mitigation:**

- Evaluate ingest backlog, write rate, queue bounds, and node disk budget.
- Increase pipeline capacity or throttle non-critical log volume at the source per policy rather than raising retries infinitely.
- Consider external durable queues for truly critical logs, and separate operational logging from audit event delivery.
- Track lost-record metrics, ingest delay, recovery time, and a source-to-sink canary.
- Declare acceptable residual loss windows; never promise "zero loss" without durable design.

**Lesson:** logs must be shipped **off the node before rotation/cleanup**; retries cannot recover data evicted from every buffer.

## 17. Runbook for designing and operating safe centralized logging

### Step 1 — Classify log sources and purposes

Build an inventory:

~~~text
App stdout/stderr:     API, worker, Job/CronJob, sidecar
Host system services:  kubelet, CRI runtime, journald/kernel
Infrastructure Pods:   CNI/CSI, DNS, monitoring controllers
Control plane:         API server, scheduler, controller manager, etcd
Security/audit:        API audit, cloud IAM events, admission policy
Business/audit events: separate transaction/event pipeline if durability required
~~~

Define debug, performance, security, compliance, and tenant-access needs per source. Do not ship all app payloads or the entire journald stream into a single public index by default.

### Step 2 — Standardize the application logging contract

Establish policy for apps writing `stdout`/`stderr`, structured JSON Lines, UTC timestamps, stable event names, severity, request/trace correlation, message size bounds, and source-side redaction. For legacy file logging, design safe redirection to container streams or file-tailing agents with explicit rotation.

### Step 3 — Verify runtime/node layout

Identify:

- Active container runtime and CRI log format version.
- Kubelet `podLogsDir`, symlinks, and target paths.
- Linux/Windows node differences and managed node constraints.
- Kubelet log rotation policy, journal retention/rate limits, and filesystem layout.
- Node disk/inode capacity and `imagefs`/`nodefs`/ephemeral-storage accounting.

Never run shell commands to modify nodes or inspect host data outside platform-owner permissions.

### Step 4 — Establish clear collector input ownership

Decide who reads CRI logs on each node: provider agent, platform-managed DaemonSet, or sidecar for legacy sources. Avoid two agents tailing the same file without deduplication design. Verify symlink handling, file rotation, restarts, fingerprints/checkpoints, and node coverage.

### Step 5 — Govern log collector permissions and networking

Treat the collector as **data-privileged**:

- HostPath reads only required log paths, never mount host root.
- Minimal container `securityContext` and capabilities; Pod Security exceptions must have clear owners.
- ServiceAccount/RBAC restricted to required metadata resources; never add `get secrets` or `exec`.
- Egress restricted to approved log gateways/backends with verified TLS and credential rotation.
- Enforce tenant isolation at the backend; never trust app-supplied labels as proof of tenant ownership.

### Step 6 — Parse CRI and app payloads accurately

Test against harmless log samples covering stdout/stderr, CRI full/partial, app JSON, plain text, and multiline stack traces. Bound message length and multiline timeouts. When parsing fails, track errors/dropped records rather than silently discarding failing lines.

### Step 7 — Size capacity and failure windows

Estimate steady-state and peak bytes/s, log size distributions, Pod counts, rotation windows, node disk budgets, queue buffers, and backend throughput. Choose retry/backoff and bounded buffering aligned with availability goals; explicitly define the acceptable **log data RPO** for node loss or backend downtime.

### Step 8 — Set backend retention, indexing, and query permissions

Separate operational/debug from audit/security logs. Configure proper retention, cold/archive tiers if needed, and avoid high-cardinality labels or PII exposure. Integrate backend authn/authz with IAM/SSO, govern sharing/exports, and audit access. Never equate `pods/log` RBAC with logging backend permissions.

### Step 9 — Deploy a canary on a few nodes/namespaces

Run a log canary with a non-sensitive marker and compare:

~~~text
Expected app events → kubectl logs output
                          ↓
                     Agent input records
                          ↓
                     Backend ingest count
                          ↓
                     Query/alert visibility
~~~

Measure ingest lag, parse errors, duplicate records, and node disk impact. Test agent restarts or backend outage **only in approved isolated environments**, never by shutting down production logging.

### Step 10 — Monitor sources and bottlenecks

Configure alerts:

| Alert | Reference condition, tune to environment |
| --- | --- |
| Agent missing on node | Eligible node lacks a healthy collector Pod |
| Rising source lag | Collector is falling behind log write rate |
| Dropped records > 0 | Agent dropping logs due to parser, buffer, or output errors |
| Buffer nearing full | Disk/memory buffer near quota, backend slow |
| Backend ingest errors | TLS/auth/429/5xx/prolonged retries |
| Node DiskPressure | Node/ephemeral storage pressure |
| App log volume spike | Misconfigured log level or app spam |
| Canary missing | No end-to-end canary event within committed window |
| Cross-tenant query anomaly | Out-of-scope access attempt on log data |
| Retention mismatch | Queries missing logs prior to required retention horizon |

These are alert categories, not universal thresholds. A node producing no new logs because it hosts no workloads can be valid; measure canary/traffic input and ingestion appropriately to avoid false alarms.

### Step 11 — Prepare incident response

If logs are lost: determine first/last known event, node/Pod UID, rotation window, collector buffers, backend errors, and blast radius. If credentials leak: stop the log source, revoke/rotate tokens, locate everywhere data was sent, and follow data governance procedures. If a node fills up: curb log floods/buffer pressure safely without arbitrarily deleting host log files.

### Step 12 — Re-verify on every upgrade

After changing Kubernetes/kubelet/CRI versions, node OS images, DaemonSet collector versions, backend schemas, or network policies:

1. Check source paths, symlink resolution, and CRI parsers.
2. Check log rotation/journald defaults and node storage filesystems.
3. Review RBAC/hostPath/PSA exceptions and logging agent coverage.
4. Audit high-cardinality labels/fields/PII.
5. Verify the end-to-end canary and query retention.
6. Update runbooks with ownership, on-call, SLA/RPO, and cost.

## 18. Self-check questions

**1. Why are Kubernetes applications generally advised to log to stdout/stderr?**  
Because the container runtime/kubelet has built-in stream capture and container log file management, and log agents can collect from a standard path. That alone does not provide centralized logging.

**2. Do `stdout` and `stderr` automatically correspond to INFO and ERROR?**  
No. Streams are process I/O channels; severity must be logged structurally by the application or parsed explicitly.

**3. Will a file `/app/logs/app.log` inside a container appear automatically in `kubectl logs`?**  
No, unless the application forwards its contents to container stdout/stderr or a suitable pipeline is added.

**4. Does `kubectl logs` pull logs directly from a Loki/Elastic backend?**  
Normally no. Kubernetes API/kubelet serves container logs from node logging paths rather than querying an external backend.

**5. On Linux CRI nodes, how do `/var/log/containers` and `/var/log/pods` typically relate?**  
`/var/log/containers` usually holds symlinks to log files in `/var/log/pods`; specifics depend on runtime/kubelet configuration.

**6. What basic information does a CRI log record carry?**  
Timestamp, `stdout`/`stderr` stream, full/partial flag, and payload.

**7. What do `F` and `P` mean in the CRI log format?**  
`F` is a full log line; `P` is a partial fragment requiring reassembly per parser semantics.

**8. Are multiline stack traces always the same as CRI partial records?**  
No. A stack trace can span multiple separate full records; multiline grouping differs from reassembling CRI partial fragments.

**9. Why should `kubectl logs -c` be used on multi-container Pods?**  
To select the intended container; sidecar logs differ from the main application's logs.

**10. Does `kubectl logs --previous` show all prior restarts?**  
No. It primarily reads the immediately preceding terminated instance if logs remain, not infinite history.

**11. After a Deployment rollout deletes old Pods, is `kubectl logs` guaranteed to read old logs?**  
No. Pod/node logs have short lifecycles and cleanup; central ingestion beforehand is needed to preserve history.

**12. What does kubelet `containerLogMaxSize` control?**  
The file size threshold for container log rotation under kubelet config; not backend retention policy.

**13. Does kubelet `containerLogMaxFiles` make `kubectl logs` return every rotated segment?**  
Not by default. `kubectl logs` normally serves only the latest active log file for the chosen container instance.

**14. If a Pod only prints to stdout, why can the node still hit DiskPressure?**  
The runtime writes stdout/stderr into node container log files, consuming disk space and inodes.

**15. Does logging to a PVC make kubelet manage rotation of that file automatically?**  
No. Application/PVC file logging has its own lifecycle and rotation.

**16. Are kubelet daemon logs the same as an application Pod's logs?**  
No. Kubelet is typically a host service; Pod logs are container stream outputs.

**17. Are Kubernetes Events copies of application stdout?**  
No. Events describe scheduling/state occurrences and have separate retention/aggregation.

**18. Are control-plane logs in managed Kubernetes always viewable via `kubectl logs`?**  
No. Providers may manage those components and expose them only through cloud diagnostics/logging.

**19. What is the typical role of a logging DaemonSet?**  
Running an agent per node to read/parse/ship logs to a central backend, enrich metadata, and manage buffering.

**20. Why is a read-only hostPath log collector still a sensitive privilege?**  
It can read logs across multiple tenants on the node, including credentials/PII if an app logs improperly.

**21. Does a log agent need `cluster-admin` or `get secrets` to enrich Pod metadata?**  
Normally no. Grant only the metadata resources/verbs required by that collector.

**22. Why might a collector mounting only `/var/log/containers` fail to read files?**  
Symlink targets may lie outside the mount, letting the agent see the symlink without reaching the underlying file.

**23. Why can reading both `/var/log/containers` and `/var/log/pods` create duplicates?**  
Both paths may resolve to the same physical log file; tailing both in parallel ingests each message twice.

**24. When the backend is unavailable, does raising retries forever guarantee zero data loss?**  
No. Bounded buffers and kubelet rotation/node failure can still lose logs before shipping.

**25. Can duplicate logs occur even with a single collector instance?**  
Yes. ACK timeouts/retries, checkpoint resets, or ingestion semantics can produce duplicates.

**26. Why is an end-to-end log canary necessary?**  
To prove app → node file → collector → backend → query actually works, not merely that the collector Pod is Running.

**27. How does `trace_id` help?**  
Links log events belonging to the same distributed trace/request when tracing context propagates properly.

**28. Why should `request_id` not be used carelessly as a backend stream label?**  
Very high cardinality inflates index/stream counts, raises cost, and slows queries.

**29. If a JSON log contains `timestamp`, does the CRI timestamp automatically use it?**  
No. App event time and CRI recorded time can differ; collector/backend mapping must be configured explicitly.

**30. Why can querying by ingest time miss events?**  
Collector lag or clock skew separates event time from ingest time; understand timestamp semantics and query ranges.

**31. Does Kubernetes RBAC `get pods` automatically grant `get pods/log`?**  
No. `pods/log` is a subresource requiring its own permission.

**32. Does `pods/log` read access mean permission to view every tenant in the backend dashboard?**  
No. Backends enforce separate IAM/authz/tenant policies and data classifications.

**33. If logs contain a bearer token, is deleting one line from the dashboard enough?**  
No. Revoke/rotate the credential, trace copies/exports, check audits, and fix logging at the source.

**34. Is running `journalctl -u kubelet` appropriate from an application Pod?**  
No. That is a host/node command for authorized operators; app Pods must not mount host journals or run privileged to view logs.

**35. Why avoid enabling cluster-wide DEBUG logging when one service fails?**  
It can cause log floods, high disk/cost, data leaks, and collector overload. Scope changes by service/time.

**36. Is `DiskPressure` always caused by container logs?**  
No. It can stem from images, writable layers, `emptyDir`, journald, agent buffers, or inode exhaustion.

**37. Why does collector `readiness` not guarantee data reaches the backend?**  
The agent might read the wrong files, drop on parse errors, fill buffers, fail TLS output, or query the wrong tenant.

**38. Does Kubernetes define a built-in 90-day retention for application logs?**  
No. Backend retention and data governance are designed by the platform/organization.

**39. Does deleting a Pod always delete log events already ingested by the backend?**  
No. Local Pod logs and central storage retention follow separate lifecycles.

**40. If zero loss of business audit events is required, should you rely solely on stdout/CRI files?**  
No. Use a durable audit/event pipeline tailored to RPO/integrity/compliance alongside operational logging.

## 19. Final checklist and references

| Check item | Expectation |
| --- | --- |
| How does the app log? | Stdout/stderr, structured schema/UTC, volume bounded |
| Which container logs? | Select exact `namespace/pod/container` |
| Stream vs. severity? | Keep stdout/stderr source, parse severity separately |
| CRI parser? | Supports timestamp, stream, `P/F`, partial reassembly |
| Multiline? | Rule/time/size limits, no cross-event merging |
| Local log path? | Verify kubelet/runtime/OS, symlinks, and `podLogsDir` |
| Kubelet rotation? | `containerLogMaxSize`, `containerLogMaxFiles`, and version support |
| Node storage pressure? | Disk/inodes, images, emptyDir, journald, agent buffers |
| Node service logs? | Kubelet/runtime/OS/CNI/CSI coverage and dedicated policy |
| Control-plane logs? | Self-managed or provider-managed integration |
| Collector DaemonSet? | Coverage across nodes, OS, taints, selectors |
| Host mount security? | Read-only needed paths only, never privileged/rootfs by default |
| Agent metadata RBAC? | Get/list/watch needed resources only, no unnecessary Secrets |
| Offsets/checkpoints? | Survives restarts, symlink rotation, prevents duplicates |
| Buffers/backpressure? | Bounded memory/disk queues, retry/backoff, alert dropped records |
| Transport security? | Verified TLS, scoped output credentials, rotation |
| Sensitive data? | Redacted at app; defense-in-depth at collector/backend |
| Tenant routing? | Trusted metadata, dedicated backend authz |
| Schema/indexing? | Stable fields, controlled labels, avoid high cardinality |
| Retention? | Node distinct from backend; operational distinct from audit |
| Availability? | End-to-end canary, agent health, and backend ingest metrics |
| Cost? | Log rate/bursts, compression/index/storage, budgets |
| Querying? | Right tenant/cluster/Pod UID, event vs. ingest time |
| Runbook? | Distinguishes app/file/agent/output/backend/query failures |
| Safe lab? | Isolated namespace, bounded messages, no credentials/host mounts |
| Cleanup? | Delete only lab resources, understand backend retention |

References to verify against your **actual Kubernetes version, kubelet/CRI runtime, OS image, CNI, and logging platform**:

- [Kubernetes Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — stdout/stderr, node logging, cluster-level logging, and rotation.
- [Logging at the Node Level](https://kubernetes.io/docs/concepts/cluster-administration/logging/#logging-at-the-node-level) — CRI files, runtime/kubelet behavior.
- [Log Rotation](https://kubernetes.io/docs/concepts/cluster-administration/logging/#log-rotation) — kubelet rotation and log retrieval limits.
- [kubectl logs Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — `-c`, `--previous`, `--since`, `--tail`, `--timestamps`, and follow.
- [Kubelet Configuration API](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/) — `containerLogMaxSize`, `containerLogMaxFiles`, and kubelet options.
- [DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) — per-node agent deployment and scheduling.
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — disk/memory pressure and eviction.
- [Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — resource accounting/limits for local ephemeral storage.
- [Debugging Kubernetes Nodes with crictl](https://kubernetes.io/docs/tasks/debug/debug-cluster/crictl/) — runtime diagnostics for node owners.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API server auditing separate from app logs.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — separate permissions for `pods/log`.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — hostPath and privileged controls for agents.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/) — collector pipelines, processors/exporters.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — metadata/log field naming.
- [Fluent Bit Documentation](https://docs.fluentbit.io/manual/) — tail input, Kubernetes enrichment, parsing/buffering.
- [Vector Documentation](https://vector.dev/docs/) — sources, transforms, sinks, and delivery.

**Conclusion:** To observe Kubernetes workloads properly, have applications emit structured events to **stdout/stderr**; recognize that the CRI runtime writes node log files, kubelet serves `kubectl logs` with **limits around rotation and Pod/container lifecycles**, and logging agents and backends are separate deployment responsibilities. **Node logs** such as kubelet, container runtime, journald, CNI/CSI, and kernel follow different sources/retention from application stdout. Systems must ship logs off nodes **before rotation/cleanup**, preserve CRI streams/partials/timestamps, maintain checkpoints and bounded buffers/retries, and measure loss/duplicates/ingest lag. Security is as vital as reliability: never log credentials/PII at the source, harden hostPath collectors, Kubernetes RBAC `pods/log`, backend tenant access, and retention. A sound design pairs **structured logs, node storage/rotation policies, centralized collection, source-to-sink canaries, dashboards, and runbooks** to debug rapidly without filling nodes, losing evidence, or leaking sensitive data.
