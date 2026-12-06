# Centralized Log Collection to Preserve Evidence When Workloads Are Replaced

## Why Do Logs Need to Outlive Pods?

Pods and containers in Kubernetes are short-lived. Deployments replace Pods during rollouts, Jobs terminate upon completion, nodes can be drained or fail, and kubelet can restart containers. When a Pod is deleted, data stored solely inside the container's filesystem typically disappears with it. Logs on the node can also rotate out or be lost when a node is replaced.

During incident investigations, logs are often the most important evidence showing what a process did right before stopping. For example, a worker gets `OOMKilled` after processing a malformed message; an API Pod is replaced mid-rollout; or a node loses connectivity before kubelet can flush final logs. If logs live only inside containers or on nodes, operators may have zero data left to determine root cause.

Kubernetes provides a command to read container logs, but it does not provide a durable, cluster-wide centralized log store out of the box. Preserving evidence after workload replacement requires shipping logs off nodes as early as possible, attaching metadata to trace back the source, and storing them in a backend with appropriate retention and access controls.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to design a centralized log collection pipeline for Kubernetes workloads, understand the limitations of local logs, configure node-level agents, ensure logs are shipped and stored securely, and query logs of Pods that have already been replaced.

## Log Flow from Application to Centralized Store

The common model is for applications to write logs to stdout/stderr. The container runtime writes those lines in the runtime's log format on the node; kubelet manages container log placement and rotation. An agent running on each node reads the logs, enriches them with Kubernetes metadata, and ships them to a centralized backend.

~~~mermaid
flowchart LR
    App[Application] -->|stdout / stderr| Runtime[Container runtime]
    Runtime --> Local[Node log files]
    Kubelet[Kubelet log rotation] --> Local
    Local --> Agent[Node log agent DaemonSet]
    Agent --> Parse[Parse and enrich metadata]
    Parse --> Buffer[Retry and disk buffer]
    Buffer --> Backend[Central log backend]
    Backend --> Search[Search, dashboards and alerts]
    Search --> Incident[Incident investigation after Pod replacement]
~~~

Components hold distinct responsibilities:

- **Application:** emits structured logs with timestamps, severity, and required correlation fields.
- **Container runtime:** writes container stdout/stderr to log files on the node in the runtime's format.
- **Kubelet:** manages container logs and rotation per node configuration.
- **Node log agent:** tails log files, tracks newly created and rotated files, enriches metadata, and forwards records.
- **Buffer/queue:** holds logs temporarily when the backend slows down or loses connectivity.
- **Central log backend:** stores, indexes, enforces access control and retention, and serves queries.
- **Dashboard/alerting:** helps locate errors by service, namespace, workload, Pod, container, node, and time.

The agent is typically deployed as a **DaemonSet** so one log-collecting Pod runs on each eligible node. The DaemonSet can be configured with tolerations to run on tainted nodes; decide which nodes host workloads requiring collection and which can be excluded.

## Why Is kubectl logs Not Long-Term Storage?

You can read current logs with:

~~~bash
kubectl logs <pod-name> -n <namespace>
~~~

If a container in the same Pod has restarted, you can inspect logs from the previous container instance:

~~~bash
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous
~~~

These commands are helpful for quick diagnostics, but have clear limits:

- Logs are read from the node storing the container log files; kubelet/runtime must still be able to access those files.
- `--previous` only retrieves logs from the preceding container run within the same Pod if the logs still exist.
- Once a Pod object is deleted and a replacement Pod has a new name/UID, `kubectl logs` is not a mechanism to retrieve the old Pod's logs.
- Kubelet rotates logs according to size and file-count caps; older logs may be purged.
- Disk failure, power loss, or node replacement can wipe unshipped logs.
- Logs written to a container's private filesystem do not automatically enter centralized logging.

Treat `kubectl logs` as an inspection tool near the source while files remain on the node. A centralized backend is what provides durable evidence retention aligned with organizational policy.

## Where Container Logs Are Stored on Nodes

With CRI-compliant container runtimes, container logs are typically written under directories managed by kubelet. On many Linux setups, common paths include:

- `/var/log/containers/`: log paths named by Pod/container, usually symlinks.
- `/var/log/pods/`: directory tree organized by namespace, Pod, and container.
- Actual log files formatted by the runtime, commonly the CRI log format.

Exact paths and rotation behavior depend on kubelet, runtime configuration, and the Kubernetes distribution. Do not assume every cluster shares identical filesystem layouts or runtimes.

The CRI log format includes fields such as timestamp, stream (stdout/stderr), partial/full flag, and log content. The agent needs an appropriate parser to reassemble long or multi-line log lines properly. A misconfigured parser can split one event into multiple records or merge unrelated events together.

Kubelet exposes rotation parameters such as `containerLogMaxSize` and `containerLogMaxFiles`. These bound file size and file count per container. This is a local safeguard to stop logs from filling the node disk, not a long-term retention policy. Increasing file counts merely lengthens the local collection window; it does not replace shipping logs to a backend.

## Applications Should Log to stdout and stderr

For containerized applications, the simplest and most maintainable approach is usually writing logs to stdout/stderr so the runtime and node agent collect them uniformly.

Use structured logs, such as JSON:

~~~json
{
  "timestamp": "2026-12-02T10:15:30.120Z",
  "severity": "ERROR",
  "message": "Database query timed out",
  "service": "order-api",
  "service_version": "3.2.0",
  "environment": "production",
  "operation": "reserve_inventory",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-8c17a2",
  "error_type": "QueryTimeout"
}
~~~

Required fields depend on the application, but should standardize a baseline:

- timestamp with timezone or UTC;
- severity such as `DEBUG`, `INFO`, `WARN`, `ERROR`;
- concise, meaningful message;
- service name and version;
- environment;
- normalized operation or route;
- trace ID/span ID or request ID when available;
- error type and stack trace when needed.

Never log passwords, access tokens, cookies, private keys, payment details, or sensitive personal data. If a user identifier is needed for investigations, use a pseudonymized ID per policy and avoid putting high-cardinality identifiers into metric labels.

### Do Not Log Everything Just for Easy Debugging

Excessive logging drives up ingest and storage costs, creates node disk I/O pressure, consumes agent CPU, and buries critical signals in noise. Choose appropriate log levels:

- `DEBUG` enabled only temporarily or within a narrow scope.
- `INFO` for important business events and state transitions.
- `WARN` for abnormal conditions where the process continues operating.
- `ERROR` for failures where an operation fails or needs investigation.
- `FATAL`/`PANIC` only when the process cannot continue.

Avoid logging the exact same error at every layer if it generates dozens of duplicates for a single request. Log errors where full context exists, and pass trace IDs to link components.

## Deploying a Log Collection Agent on Every Node

A DaemonSet fits when the agent must read Pod log files on the local node. The agent typically mounts the host log directory read-only and uses a separate directory for checkpoints or buffers.

An abbreviated illustrative manifest:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-log-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-log-agent
  template:
    metadata:
      labels:
        app: node-log-agent
    spec:
      serviceAccountName: node-log-agent
      tolerations:
        - operator: Exists
      containers:
        - name: agent
          image: registry.example.com/observability/log-agent:v1.0.0
          args:
            - --config=/etc/log-agent/config.yaml
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: container-logs
              mountPath: /var/log
              readOnly: true
            - name: agent-state
              mountPath: /var/lib/log-agent
            - name: agent-config
              mountPath: /etc/log-agent
              readOnly: true
      volumes:
        - name: container-logs
          hostPath:
            path: /var/log
            type: Directory
        - name: agent-state
          hostPath:
            path: /var/lib/log-agent
            type: DirectoryOrCreate
        - name: agent-config
          configMap:
            name: node-log-agent
~~~

This is a deployment skeleton illustrating the pattern, not a complete manifest for every log agent. Replace the image, flags, parsers, RBAC, `securityContext`, node selectors, volumes, and output configuration for your actual agent. Some agents also need to read metadata or system logs from other paths.

Items to verify:

- The DaemonSet runs on the right node pools, including tainted nodes requiring collection.
- The agent reads only required log files; host log directories are mounted read-only.
- The agent holds only the Kubernetes metadata read permissions needed, never `cluster-admin`.
- Checkpoints and buffers are stored in persistent node storage, not the agent container's writable layer.
- CPU/memory requests and limits keep up with log volume.
- Metrics monitor agent health, tailed file count, successful/failed shipments, and buffer usage.
- TLS and authentication are configured when shipping to the backend.
- Policies prevent collecting Secrets, tokens, or sensitive out-of-scope files.

DaemonSet agents often have permissions to read metadata across multiple namespaces. Scope RBAC to what is needed, protect agent configuration and shipping credentials, and control who can read the centralized backend.

## Enriching Metadata to Trace Back Replaced Pods

A log line with only a message and timestamp is rarely enough in a large cluster. The agent should enrich records using the Kubernetes API or file path info:

- cluster;
- namespace;
- Pod name and Pod UID;
- container name;
- node name;
- workload kind/name if derivable;
- image name, tag, or digest when accessible to collector/backend;
- standardized organizational labels such as team, project, and environment.

Pod names can be reused in various scenarios over time; Pod UID uniquely identifies one Pod creation. Store both. Once a Pod is replaced, querying by namespace, workload, service, and time range still finds the old Pod UID's logs.

Pod metadata must be attached at collection time. After a Pod is deleted, the agent can no longer look up that object from the API. Never rely on post-hoc metadata lookups; persist required fields alongside the log record before the object disappears.

Example of an enriched record:

~~~json
{
  "timestamp": "2026-12-02T10:15:30.120Z",
  "severity": "ERROR",
  "message": "Database query timed out",
  "service.name": "order-api",
  "service.version": "3.2.0",
  "k8s.cluster.name": "prod-ap-southeast-1",
  "k8s.namespace.name": "commerce-prod",
  "k8s.pod.name": "order-api-7c8d9f6b8d-k2m4p",
  "k8s.pod.uid": "6d2b4f7a-3e2b-4f9b-9b1f-2b6b3a4c5d6e",
  "k8s.container.name": "api",
  "k8s.node.name": "worker-07",
  "container.image.name": "registry.example.com/commerce/order-api",
  "container.image.tag": "3.2.0",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

The data above is illustrative sample data. Not every agent automatically resolves image digests or workload owner references; verify enrichment capabilities of your collector and backend.

### Choosing Labels and Fields to Avoid Excessive Cardinality

Some backends, such as label-indexed log stores, incur high costs if every field becomes an indexed label. Pod UID, request ID, trace ID, and user ID change constantly; indexing all of them as labels explodes label combinations.

Separate:

- **Low-cardinality indexed labels/fields:** cluster, namespace, service, environment, severity, workload.
- **Structured metadata or query-time filter fields:** Pod UID, Pod name, container ID, trace ID, request ID, image digest.
- **Log body:** message, stack trace, and sanitized payload.

Exact storage structures depend on the backend. The goal is to remain able to query old Pods and related traces without creating oversized indexes or uncontrolled ingest costs.

## Handling Multiline Logs, Large Logs, and CRI Format

An exception may span many stack-trace lines. If the agent treats each line as an independent record, operators see fragmented stack traces that are hard to search. Conversely, a faulty parser can merge two separate events into one record.

The agent must understand the runtime format and application multiline rules. For CRI, the parser must handle timestamps, stdout/stderr, and partial/full flags. For JSON logs, prefer one event per line to keep parsing simple. If an application must emit multiline text, configure the multiline parser around event start markers—such as timestamp or severity—and test against real logs.

For very long logs:

- set sensible maximum record sizes;
- enable long-line handling as supported by the agent;
- avoid silently dropping oversized lines;
- track counters for truncated or dropped records;
- store full stack traces in dedicated fields if supported by the backend.

If a parser fails, internal agent metrics and logs should surface it. Never let a single parse error halt the entire collection pipeline.

## Buffering, Retries, and Delivery Guarantees

A centralized backend can slow down, disconnect, or reject writes due to quotas. Agents need retry and buffering mechanisms to minimize log loss during disruptions.

A delivery flow may consist of:

1. Agent reads the file and checkpoints its read offset.
2. Record is parsed and enriched with metadata.
3. Agent places the record into a queue/buffer.
4. Agent sends a batch to the backend over an authenticated, encrypted connection.
5. Backend acknowledges batch receipt.
6. Agent updates delivery status/checkpoint per product semantics.

Configure:

- retries with backoff and jitter;
- reasonable batch sizes and timeouts;
- bounded queues;
- disk-backed buffers where supported by the agent and plugins;
- alerts when buffers approach capacity;
- tracking of dropped records and retry counts;
- overflow policy: drop oldest, drop newest, block, or shed low-priority logs.

In-memory buffers can be lost on agent restart or node reboot. Disk buffers survive within the node lifecycle, but are still lost if the node or disk is destroyed. To protect against node loss, ship logs off-node to a durable backend or external relay promptly.

Do not promise exactly-once delivery based solely on an agent. When an agent retries a batch after a timeout, the backend may have already persisted the prior batch whose ACK was lost, resulting in duplicates. Most real-world systems provide at-least-once or best-effort semantics depending on configuration. Use timestamp, Pod UID, container ID, offset, and event ID (if available) to identify or deduplicate downstream.

### Backpressure and Node Disk Pressure

If the backend stops accepting logs for an extended period, buffers grow. When node disks near full, the agent writing buffers can itself trigger `DiskPressure`, causing Pod evictions and generating even more error logs.

Bound disk buffers relative to node capacity, configure early warnings, and decide which logs take priority when full. Some setups prioritize `ERROR`/`WARN` over `DEBUG`/`INFO`; whenever logs are filtered or dropped, record counts and reasons so operators know where data gaps exist.

Never configure unbounded buffers on `hostPath`. Size capacity based on log rate, tolerable backend outage duration, and node count. For instance, if a node emits 2 MiB of logs per minute and must tolerate a 3-hour outage, raw buffering alone needs roughly 360 MiB before accounting for overhead and burst spikes.

## Centralized Backend: Retention, Search, and Access Control

A log backend should satisfy three goals:

- retain data long enough for investigation and audit requirements;
- support queries by service, namespace, workload, Pod UID, node, version, and time;
- enforce user permissions by team, environment, and data classification.

Retention should match criticality and organizational policies. Debug logs can have short retention; production application logs may be kept longer; security/audit logs may require separate policies. No single retention period fits every system.

Verify:

- whether the backend confirms durable writes or merely acknowledges into an in-memory queue;
- replication and backups of the log store;
- retention, deletion, and legal hold capabilities if applicable;
- query isolation by namespace/team;
- encryption in transit and at rest;
- audit trails for log access and exports;
- storage limits, ingest rates, and query concurrency.

Centralized logs can contain more sensitive data than metrics databases. Log read permissions are just as critical as deployment permissions. Never grant cluster-wide log read access to every team if logs might contain other tenants' data.

## Data Security and Log Read Permissions

Logs can contain tokens, emails, IP addresses, request payloads, SQL queries, or personal data. Minimize and scrub sensitive data in the application before writing to stdout/stderr; collector-side masking is only a secondary defense since raw logs already hit the node disk.

Measures to apply:

- allowlist logged fields; never log full requests/responses by default;
- mask or strip tokens, passwords, cookies, authorization headers, and payment data;
- use TLS encryption when agents ship logs;
- issue dedicated agent credentials with rotation and least privilege;
- enforce backend RBAC by team, namespace, and environment;
- audit queries and exports of sensitive logs;
- enforce retention and deletion per policy;
- lock down `hostPath`, agent configs, and ServiceAccounts.

Kubernetes API RBAC for reading Pod logs and centralized log backend permissions are two separate boundaries. Someone blocked from `kubectl logs` could still read logs from the backend if backend permissions are too broad. Manage both surfaces.

## Application Logs, System Logs, and Audit Logs

Do not lump every log category under a single policy:

| Log type | Source | Purpose | Storage approach |
| --- | --- | --- | --- |
| Application logs | container stdout/stderr | Errors, requests, business events, dependencies | Log backend scoped by service/team |
| Container/runtime logs | container runtime and kubelet | Container lifecycle, runtime diagnostics | Infrastructure backend with appropriate retention |
| Node/system logs | journald, syslog, kernel | Node, filesystem, network, kubelet | Dedicated or clearly labeled infrastructure pipeline |
| Kubernetes Events | API objects/events | Scheduling, probes, mounts, controllers | Collected centrally because Events have short retention |
| API audit logs | API server audit pipeline | Who called the API, what action, on which resource | Strict-access security/audit store |

API audit logs do not automatically appear in Pod stdout/stderr. Enabling and exporting audit logs depends on control plane or managed Kubernetes settings. Never use application logs as a substitute for audit logs when investigating who modified a Deployment, Secret, or RoleBinding.

## Querying Logs After a Pod Has Been Replaced

When a Pod is replaced, query first by stable identifiers, then narrow by Pod UID and time window. A conceptual query example:

~~~text
cluster = "prod-ap-southeast-1"
AND namespace = "commerce-prod"
AND service = "order-api"
AND workload = "Deployment/order-api"
AND timestamp BETWEEN incident_start AND incident_end
~~~

Then filter by:

- old Pod name or Pod UID;
- container name;
- node name;
- service version or image digest;
- trace ID/request ID;
- severity and error type.

Pod names change after rollouts, so starting with service/workload and time range is usually best. Once you spot the old Pod, filter by its UID to avoid mixing it up with another instance. Cross-reference logs with events, Deployment revisions, rollout timestamps, metrics, and traces.

You can keep some investigative metadata in workload annotations or labels, but the log backend must store metadata captured at collection time. Never depend on the Pod object still existing to reconstruct context.

## Practice Scenario: Investigating a Deleted Worker

Suppose a data-processing Job creates Pod `worker-abc`. The Pod exits with an error code, the controller spawns a replacement Pod, and the old Pod is eventually garbage-collected. Operators need to know which shard the old worker processed and why it failed.

Follow this sequence:

1. Locate the Job by namespace and incident time range.
2. In the log backend, filter by service/workload, Job name, Pod name, or Pod UID of the old worker.
3. Inspect container name, node name, image digest, and version.
4. Search logs by trace ID or shard ID to connect processing steps.
5. Cross-check Kubernetes Events, Job status, and restart/failure metrics.
6. Check whether logs have gaps or duplicates from retries/agent resends.
7. Check whether the node agent experienced backlogs, dropped records, or export errors during that window.
8. Verify business state and document the timeline.

Completion criteria:

- Logs of the replaced Pod are retrieved from the backend.
- Every record contains namespace, Pod UID, container, and timestamp.
- Node, image/version, and owning workload of the Pod can be identified.
- Trace ID or shard ID links processing steps if emitted by the application.
- Logs align with Job conditions, events, and metrics.
- Any data gaps are understood if the node died before shipping logs or buffers filled up.

## Centralized Logging Implementation Checklist

1. Standardize applications to write to stdout/stderr, preferring single-line structured JSON events.
2. Standardize timestamps, severity, service, version, environment, and trace/request IDs.
3. Deploy a node agent as a DaemonSet across all target nodes.
4. Mount host logs read-only; place checkpoints and buffers in dedicated agent storage.
5. Configure CRI and multiline parsers; monitor parse errors and long lines.
6. Enrich namespace, Pod name, Pod UID, container, node, and workload metadata.
7. Use TLS, dedicated credentials, and least-privilege RBAC when shipping to the backend.
8. Enable retries, backoff, disk buffering, and alerts on backlogs/dropped records.
9. Set retention, replication, backups, and access controls per log type.
10. Separate application logs, node logs, Events, and API audit logs by purpose.
11. Test Pod restarts, Pod deletions, rollouts, node drains, and backend outages.
12. Drill querying logs of an old Pod after the object has been deleted.

## Operational Principles

- Treat local logs on nodes as temporary; ship logs off nodes early.
- Use stdout/stderr as the standard container log stream whenever suitable.
- Deploy agents per node and monitor the collection health of the agents themselves.
- Record Pod UID alongside Pod name to distinguish distinct Pod creations.
- Attach service, namespace, workload, container, node, version, and timestamp to logs.
- Use bounded buffers, retries, and alerts when the backend slows down or buffers near full.
- Understand that losing a node before logs ship can lose data; local buffers do not survive node loss.
- Expect possible duplicate logs on retries and design ingestion/queries accordingly.
- Manage retention, backups, TLS, credentials, and log read permissions.
- Never log sensitive data and never treat application logs as API audit logs.
- Regularly test log retrieval across Pod replacements, rollouts, and node failures.

Centralized log collection preserves evidence beyond the short lifespan of Pods and containers. Applications emit logs to stdout/stderr; the runtime and kubelet buffer them temporarily on nodes; a DaemonSet agent ships enriched logs to a backend with retention. Once a Pod is replaced, operators can still query by service, workload, Pod UID, node, version, and time. Making this pipeline reliable requires monitoring agents, parsers, buffers, retries, access controls, and potential data gaps if nodes fail before logs are shipped.
