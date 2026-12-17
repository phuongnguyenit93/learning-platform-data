# Distinguishing Application, Runtime, Host, and Kubernetes Audit Logs

> **Chapter:** Runtime Monitoring  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Having scanned images, SBOMs, signatures, registries, SecurityContexts, secrets, and Pod policies still does not mean workloads will always behave properly. Once deployed, an anomalous request, container crash, kubelet disconnect, or over-privileged API request can leave evidence across **different logging layers**. To perform accurate DevSecOps container monitoring and incident response, you must know **who generates each log, what each layer can observe, which records may be missing, and how to correlate evidence without leaking secrets**.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Clearly distinguish **application logs**, **container stdout/stderr & CRI log files**, **runtime daemon/kubelet logs**, **host/kernel/LSM logs**, **Kubernetes Events**, and **Kubernetes API audit logs**.
2. Choose the right investigation source for HTTP 500 errors, container OOM/crashes, image pulls, Pod changes, Secret access, or requests to create privileged Pods.
3. Explain the data path from application → stdout/stderr → container runtime/CRI → kubelet → `kubectl logs` and log collector; identify log rotation, restarts, node loss, and retention.
4. Understand audit policies, audit levels/stages, and key fields such as `auditID`, `user.username`, `verb`, `objectRef`, and `responseStatus`; avoid confusing Kubernetes Events with API audit logs.
5. Design structured logging, correlation IDs/trace IDs, UTC timestamps, namespace/Pod/container/Node labels, reliability, and storage costs.
6. Reduce the risk of exposing Secrets, ServiceAccount tokens, Authorization headers, PII, and customer data in logs; apply least privilege to log agents, log readers, and retention.
7. Practice with a Docker/Kubernetes sandbox and synthetic audit records; perform safe positive/negative tests and store verifiable evidence.
8. Build a multi-source triage workflow, dashboards/alerts, incident response, and a checklist for production monitoring.

**Scope Limitations:** Examples are primarily intended for Linux containers in Docker and Kubernetes. File names, journald services, CRI formats/rotation, managed control-plane logging, and audit permissions differ across runtimes, node OSes, Kubernetes versions, cloud providers, and cluster configurations. Do not assume a logging feature **is enabled** simply because Kubernetes or Docker theoretically supports it.

## 1. Five Questions, Six Data Sources

When someone says "check the Kubernetes logs," you need to ask **logs of what**. For example:

- **What did the application do?** HTTP requests, order creation, business logic errors → application logs/traces.
- **What did the process/container print?** stdout/stderr, stack traces, logs from sidecars → container log streams per CRI.
- **How was the container created, stopped, or restarted?** Container runtime events, runtime daemon, kubelet, and Pod status.
- **What did the node/kernel detect?** OOMs, filesystem pressure, auditd, AppArmor/SELinux denials, kernel errors.
- **Who asked the Kubernetes API to do what, and what result did the API return?** Kubernetes API server audit logs.
- **What are the Kubernetes controllers/scheduler reporting?** Kubernetes Events (API Event objects), Pod conditions, and controller logs.

### 1.1. Quick Comparison Table

| Source | Who generates the data? | Questions it answers well | What it cannot prove |
| --- | --- | --- | --- |
| Application log | App code/framework/sidecar | Requests, errors, business events, trace context | All kernel calls or all RBAC changes |
| Container stdout/stderr (CRI log) | Process inside container; runtime captures streams | What the app printed to stdout/stderr, per container/restart | That this record is inherently a daemon log or API audit |
| Runtime daemon / kubelet log | containerd, CRI-O, dockerd, kubelet | Sandbox creation, image pull, runtime failure, log rotation | Business meaning of an HTTP request |
| Host/kernel/LSM log | Linux kernel, journald, auditd, SELinux/AppArmor, node agents | OOM, disk, syscall/LSM denials, host health | Who called the Kubernetes API unless correlated |
| Kubernetes Event | Scheduler, kubelet, controllers, Event-emitting components | FailedScheduling, Pulling, BackOff, eviction | A complete, durable record of every API caller |
| Kubernetes API audit | API server audit subsystem per audit policy | API verb/resource/actor/result, admission/request stages | Every `exec` command inside a container or all application data access |

**Rule:** A single incident may require **multiple sources**. A container crash might leave a stack trace in stdout, an OOM reason in Pod status, an OOM entry at the kernel/node level, and an API audit entry for the faulty deployment command. No single source covers everything on its own.

### 1.2. Observability Flow Diagram

~~~mermaid
flowchart TD
    APP["Application process<br/>structured app events"] --> OUT["stdout / stderr"]
    OUT --> CRI["CRI runtime log files<br/>container + timestamp + stream"]
    CRI --> KUBELET["kubelet: container log access<br/>rotation / retention"]
    KUBELET --> KLOG["kubectl logs via API/kubelet"]
    CRI --> AGENT["Node log collector<br/>metadata enrichment"]
    RUNTIME["containerd / CRI-O / Docker daemon"] --> HOST["node journald / runtime logs"]
    KERNEL["Linux kernel / OOM / LSM / auditd"] --> HOST
    HOST --> AGENT
    EVENTS["K8s Events API"] --> EVWATCH["Event watcher / exporter"]
    APISERVER["Kubernetes API server"] --> AUDIT["API audit backend<br/>log / webhook"]
    AGENT --> SIEM["Central logs / SIEM / search"]
    EVWATCH --> SIEM
    AUDIT --> SIEM
    SIEM --> ALERT["Alerting / incident investigation"]
~~~

This diagram is a **conceptual** architecture; do not assume all connections are deployed by default. Managed Kubernetes may export control-plane audit logs through a separate service; some node images do not use journald, and collectors must be configured with specific permissions.

## 2. Application Logs: Business Events Understood by the Application Itself

### 2.1. Fields the Application Should Emit

A JSON-structured log line makes querying and correlation easier:

~~~json
{
  "timestamp": "2026-12-14T03:15:26.351Z",
  "level": "WARN",
  "service": "orders-api",
  "environment": "staging",
  "event": "payment_authorization_failed",
  "request_id": "req-demo-7f2",
  "trace_id": "demo-trace-008",
  "http_method": "POST",
  "route": "/api/orders/{orderId}/authorize",
  "http_status": 502,
  "duration_ms": 187,
  "error_code": "PAYMENT_UPSTREAM_UNAVAILABLE"
}
~~~

This is **synthetic data**, not a real user request. `timestamp` should be in UTC RFC 3339/ISO 8601 with appropriate precision; `trace_id`/`request_id` are correlation hints, **not credentials or verified proof of identity**.

Useful fields: severity, service/version, environment, operation, **normalized** HTTP route, error code, latency, request/trace/span IDs, retry attempt, and hashed/de-identified workload/tenant ID per policy. **Do not** log raw HTTP bodies, Authorization headers, passwords, private keys, access tokens, cookies, raw connection strings, or PII out of debugging habit.

### 2.2. When Should a Container Write to stdout/stderr?

A typical containerized application writes:

- **stdout:** informational events and logs standardized per the log policy.
- **stderr:** errors/warnings if the logging stack is designed that way.

Docker/CRI capture both streams separately, but **stdout does not mean safe and stderr does not always mean error**: severity resides in the message content or stream metadata, requiring a stable schema. A framework might write all logs to stderr; do not automatically classify every stderr line as a security incident.

Do not require applications to write log files into `/var/log/app` inside a read-only image unless truly necessary. If an app must write files, mount dedicated storage and configure appropriate rotation, quotas, retention, and log collectors.

### 2.3. Health Checks/Metrics/Traces Are Different Data from Logs

Metrics measure error rates, p95 latency, and CPU/memory as time series. Traces represent relationships between spans across services. Logs provide detailed messages/events. The three sources complement one another; **a log line with a `trace_id` does not automatically create a distributed trace**.

### 2.4. The Log Injection Threat

User input containing newlines, control characters, or JSON-like strings can spoof log structure if the application concatenates strings unsafely. Use a structured-encoding logger, limit field sizes, normalize/escape control characters, and avoid placing raw untrusted text into fields used for security analysis. The central log pipeline must separate trusted metadata from the collector from fields self-reported by the app.

## 3. Container Logs: stdout/stderr, CRI, and `kubectl logs`

### 3.1. Basic Path on Kubernetes

Typically, process/container stdout/stderr are written by the runtime as CRI logs on the node, for example Pod log paths under `/var/log/pods/...` with symlinks under `/var/log/containers/...`. This is a **common path**, not a contract across every node OS/container runtime. Kubelet manages log access and has rotation mechanisms per node configuration; collectors usually tail these files/streams.

A CRI log line typically follows this structure:

~~~text
2026-12-14T03:15:26.351000000Z stdout F {"level":"INFO","event":"request_completed","request_id":"req-demo-7f2"}
2026-12-14T03:15:27.101000000Z stderr F upstream timeout
~~~

In the CRI text format, there is a timestamp, stream (`stdout`/`stderr`), a tag indicating a full/partial record (usually `F` or `P`), and the content. An `F` line is a complete record per stream-framing convention; **it does not mean the business request succeeded**. Overly long records can be split into partial records; collectors must support reassembly and truncation checks.

### 3.2. Fetching Logs via the Kubernetes API

~~~bash
# Only read namespaces/Pods that you are authorized to access.
NS="security-sandbox"
POD="example-api"

kubectl logs -n "$NS" "$POD" -c app \
  --timestamps --since=10m --tail=100

# When a Pod has multiple containers, specify explicitly:
kubectl logs -n "$NS" "$POD" \
  --all-containers=true --timestamps --tail=100

# When a container has restarted and logs from the previous instance still exist:
kubectl logs -n "$NS" "$POD" -c app \
  --previous --timestamps --tail=100
~~~

**Practical Conditions:** `--previous` only retrieves logs from the previous container instance that kubelet still retains. If the container has not restarted, old logs have been rotated/purged, the Pod was deleted, the Node was lost, or retention is insufficient, the command may fail or return no data. `kubectl logs` is not a historical log store with a long-term retention SLA.

### 3.3. Docker Logs Are Not Docker Daemon Logs

~~~bash
# stdout/stderr data from the process inside the container:
docker logs --timestamps --since 10m --tail 100 my-sandbox-container

# Daemon events for start/die/restart/other lifecycle actions:
docker events --since 10m --until 0s \
  --filter container=my-sandbox-container
~~~

`docker logs` depends on the logging driver/dual logging and daemon support mechanisms, and cannot read data identically from every driver. `docker events` is a lifecycle/daemon event stream, **not** the entirety of stdout/stderr or diagnostic logs of `dockerd`.

### 3.4. Container Runtime Daemon and Container Output Are Two Separate Sources

An app `panic` printed to stderr will appear in container logs; containerd/CRI-O may record sandbox/network/storage creation failures in daemon/node logs. If you only check app logs, you may miss container creation errors because the process never started. If you only check daemon logs, you may miss the app's request ID and stack trace.

### 3.5. Log Rotation and Data Loss

Kubelet retains only a configured file/size limit; on containerd/CRI-O, collectors must handle file rename/inode rotation, partial lines, duplicate reads, and Pod recreation. Kubelet `containerLogMaxSize`, `containerLogMaxFiles`, and retrieval behavior vary across versions/configurations. Check the managed node configuration, collector checkpoints/offsets, and central retention.

A Pod generating 1 GiB of stdout/minute while the collector is failing can exhaust ephemeral storage, trigger eviction, or lose logs due to rotation. Bound log volume in the application, apply resource quotas, and use backpressure/alerts instead of leaving `DEBUG` log levels on indefinitely.

## 4. Runtime Daemon, Kubelet, and Host Logs

### 4.1. Which Component's Logs?

| Component | Things typically recorded | Access location/source depending on environment |
| --- | --- | --- |
| `kubelet` | Pod sandbox creation, probes, mounts, image pulls, log rotation, CNI/CSI interactions | journald, node log service, managed node logging |
| `containerd` | CRI/runtime operations, snapshots, image unpack, shim/container lifecycle errors | journald/service logs or provider node diagnostics |
| `CRI-O` | Pod sandbox/container creation, OCI runtime, storage/network errors | journald or CRI-O logging config |
| `dockerd` | Docker Engine daemon, networking, logging driver, container lifecycle errors | service logs/daemon diagnostics on the Docker host |
| `kernel` | OOM kill, filesystem, kernel warnings, network/device errors | journald kernel stream, `dmesg`, or per-node syslog |
| `auditd`/LSM | Audit rules, AppArmor/SELinux denials, certain security syscall events | host audit records, `ausearch`, journal/OS-specific audit |

Linux nodes may use journald:

~~~bash
# ONLY on Linux nodes/labs you are authorized to observe.
# Unit names vary by distro/managed service.
journalctl -u kubelet --since "10 minutes ago" --no-pager
journalctl -u containerd --since "10 minutes ago" --no-pager
journalctl -k --since "10 minutes ago" --no-pager
~~~

If the commands above return no data, it could be because kubelet runs under a different service name, CRI-O is used instead of containerd, the provider blocks host journal access, the node OS does not use systemd, user permissions are insufficient, or retention has expired. Do not immediately conclude "the runtime had no errors."

**Access Permissions:** Host journals and audit logs may contain Pod names, storage paths, internal endpoints, or sensitive data. Do not instruct staff to SSH directly into production nodes, add `hostPath` mounts to read `/var/log`, or run a privileged DaemonSet solely to collect logs. Have platform/SRE configure a collector with approved permissions and scope.

### 4.2. Differences Between Kubelet Errors and Application Errors

**Scenario A:** A Pod fails to run due to `FailedCreatePodSandBox`. The application process may not exist yet: `kubectl logs` typically has no data. Inspect Pod Events, kubelet/CRI/CNI logs, and node health.

**Scenario B:** The container runs, the app log records a database timeout and exits with code 1; the Pod enters `CrashLoopBackOff`. Inspect application stdout/stderr and `kubectl logs --previous`, Pod restart count/status, and database/NetworkPolicy/DNS metrics. `CrashLoopBackOff` is a backoff state during restarts; it does not by itself identify the root cause.

**Scenario C:** A container is OOM-killed. Kubelet/Pod status may show `reason: OOMKilled` or exit code 137 depending on the case, and kernel/cgroup metrics provide additional evidence. **Exit code 137 alone does not prove OOM**: a process can receive `SIGKILL` for other reasons.

### 4.3. OOM, Disk Pressure, and Network Errors

When a node experiences pressure, Pods can be evicted; check `kubectl describe node` (per RBAC), Node conditions and metrics, kubelet Events, and host kernel storage/journal logs. When CNI fails, a Pod may get stuck creating its sandbox, and `kubectl logs` cannot exist yet. Do not enable `hostNetwork` or `privileged` as a default "fix."

### 4.4. Combining Host Security Telemetry

Falco/eBPF runtime detections, Linux auditd, AppArmor/SELinux denials, and file-integrity monitoring can help detect:

- Unexpected processes starting inside a container;
- Access to file paths/host devices denied by policy;
- Attempts to open a Kubernetes ServiceAccount token or host runtime socket;
- A container initiating network connections outside its baseline;
- A process attempting a syscall blocked by seccomp/LSM.

These systems have **different observability scopes and reliability**. For instance, an eBPF sensor may not see guest processes inside a sandbox VM the same way it sees host Linux containers. A security alert is a **signal requiring investigation**, not automatic proof of malicious behavior or user attribution.

## 5. Kubernetes Events: Operational State and Progression, Not an Audit Trail

Kubernetes Events are API objects generated by the scheduler, kubelet, controllers, and other components to describe occurrences such as `Scheduled`, `Pulling`, `FailedScheduling`, `BackOff`, or `Killing`.

~~~bash
NS="security-sandbox"

kubectl get events -n "$NS" \
  --sort-by=.lastTimestamp

kubectl describe pod -n "$NS" example-api

# events.k8s.io/v1 API when supported by the cluster:
kubectl get events.events.k8s.io -n "$NS" -o yaml
~~~

**Durability:** Kubernetes Events have TTLs, aggregation, and rate limits; multiple Events of the same type may be collapsed into counts and recent occurrences. Do not use `kubectl get events` as the sole source for compliance auditing or Pod launch history from months ago.

### 5.1. Sample Event Explaining Why It Is Not an API Audit

~~~yaml
apiVersion: events.k8s.io/v1
kind: Event
metadata:
  name: synthetic-backoff-event
  namespace: training
reason: BackOff
type: Warning
note: Back-off restarting failed container app
regarding:
  kind: Pod
  namespace: training
  name: example-api
reportingController: kubelet
reportingInstance: demo-node
eventTime: "2026-12-14T03:16:20Z"
action: BackOff
~~~

This is only an **abbreviated example for reading comprehension**, not a manifest to create in a cluster. It explains that kubelet is reporting `BackOff`, but **does not** indicate which API user created the Deployment/Pod or who modified RBAC. Events may lack both the corresponding request and response details.

### 5.2. Avoid Confusing a "Killing" Event with Process-Kill Tracing

A Kubernetes Event with reason `Killing` may relate to Pod/container lifecycle. It does not by itself confirm the Linux signal origin, an OOM cause, or that an attacker killed a process. Correlate Pod status, kernel/cgroup logs, kubelet logs, and any audit records of delete/evict operations.

### 5.3. When to Use Events

Events are very useful **during initial triage** to pinpoint whether the issue is at the scheduler, image pull, probes, or volume mount layer; however, transition to logs/metrics with proper retention and the security audit backend for prolonged incident investigations or compliance.

## 6. Kubernetes API Audit: Who Called the API, Did What, and with What Result?

The Kubernetes API server has an **audit subsystem** that creates records of API requests according to an **audit policy**. This is a **control-plane** mechanism; it is not an application process log and is not necessarily enabled or retained by default on every cluster or managed Kubernetes service.

**Example questions:**

- Which user requested creating a Pod with a privileged container?
- Which ServiceAccount attempted `get/list/watch secrets`?
- Who ran `patch rolebindings`, changed a namespace PSA label, or added an ephemeral container?
- Was the request denied or allowed by the API server? What were the HTTP status and API verb?
- Which Pod/container had a `kubectl exec` command requested against it (though **without** a transcript of all shell commands typed inside)?

### 6.1. Basic Audit Fields

An abbreviated representative record:

~~~json
{
  "kind": "Event",
  "apiVersion": "audit.k8s.io/v1",
  "level": "Metadata",
  "auditID": "f0000000-1234-4000-8000-000000000001",
  "stage": "ResponseComplete",
  "requestURI": "/api/v1/namespaces/training/secrets",
  "verb": "list",
  "user": {
    "username": "system:serviceaccount:training:reporter",
    "groups": ["system:serviceaccounts", "system:serviceaccounts:training", "system:authenticated"]
  },
  "sourceIPs": ["192.0.2.25"],
  "userAgent": "kubectl/v1.example (synthetic)",
  "objectRef": {
    "resource": "secrets",
    "namespace": "training",
    "apiVersion": "v1"
  },
  "responseStatus": {
    "metadata": {},
    "status": "Failure",
    "reason": "Forbidden",
    "code": 403
  },
  "requestReceivedTimestamp": "2026-12-14T03:17:00.000000Z",
  "stageTimestamp": "2026-12-14T03:17:00.021000Z"
}
~~~

This is a **synthetic audit record**, not a record from a real cluster. `responseStatus.code: 403` indicates the request was denied; `user.username` identifies the API principal recorded by audit per authentication/impersonation mechanisms; it **does not prove** who actually controlled the process that used the credential. `sourceIPs` may be a proxy/NAT IP, API gateway, or network hop depending on the environment, not always the end user's IP.

### 6.2. Audit Levels: Choosing the Minimum Appropriate Level

| Level | Data typically recorded | Trade-off |
| --- | --- | --- |
| `None` | Do not audit requests matching this rule | Investigation gaps; use only by explicit decision |
| `Metadata` | Request metadata, caller, resource, timestamps, status; does not store request/response bodies | Better data protection, sufficient for many security questions |
| `Request` | Metadata + request body (when present/applicable) | May store sensitive objects, high cost |
| `RequestResponse` | Metadata + request/response bodies (when present and captured) | High cost, risk of exposing Secrets/tokens/PII; strictly restrict |

**Design Recommendation:** Prefer `Metadata` for sensitive resources such as Secrets and token requests; avoid `RequestResponse` for Secrets, ServiceAccount tokens, ConfigMaps accidentally holding credentials, and admission payloads containing customer data. Ensure that audit sinks, SIEMs, and users with log-viewing access have authorization no less strict than the original resource.

### 6.3. Audit Stages: Lifecycle of an API Request

Common stages include:

- `RequestReceived`: the request is received by the API server;
- `ResponseStarted`: response headers are sent, typically associated with long-running requests such as watch/streaming;
- `ResponseComplete`: the request has completed according to the API server;
- `Panic`: the request encountered a panic.

A policy can specify `omitStages: ["RequestReceived"]` to reduce event volume. If you only look at `ResponseComplete`, keep in mind that some long-running requests may have different stages; do not infer from a missing stage that the request never occurred.

### 6.4. Audit Backends and Managed Kubernetes Limitations

API server audit logs can be sent to a log file or a webhook backend depending on control-plane configuration. Managed Kubernetes typically provides specific configuration toggles and a cloud logging service; namespace users usually **cannot** read or modify the entire API audit configuration. You need:

1. Ownership of the audit policy and backend;
2. Access credentials/control-plane permissions;
3. Encryption, transmission, retention, and tamper protection;
4. Clock sync, ingestion delays, and failure/backpressure alerts;
5. Coverage definitions when API audit is disabled, dropped, or rotated.

Do not attempt to mount control-plane audit logs or log into production control-plane nodes to retrieve data without authorization.

## 7. Audit Policy: What Is Present, What Is Missing, and Why Not Log Every Payload

### 7.1. Security-Oriented Sample Audit Policy

This is a structural example **for discussion and static review only**; **do not** deploy it onto a live API server. Audit policy file paths, flags, webhook configs, encryption, policy versioning, and log retention are coordinated by the cluster/platform owner.

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages:
  - RequestReceived
rules:
  # Do not store request/response bodies for secrets.
  - level: Metadata
    resources:
      - group: ""
        resources:
          - secrets
          - serviceaccounts
          - serviceaccounts/token
  # Record metadata of changes to permissions and policies.
  - level: Metadata
    resources:
      - group: rbac.authorization.k8s.io
        resources:
          - roles
          - rolebindings
          - clusterroles
          - clusterrolebindings
      - group: admissionregistration.k8s.io
        resources:
          - mutatingwebhookconfigurations
          - validatingwebhookconfigurations
          - validatingadmissionpolicies
          - validatingadmissionpolicybindings
  # Track namespace/Pod changes and debug/exec subresources.
  - level: Metadata
    resources:
      - group: ""
        resources:
          - namespaces
          - pods
          - pods/exec
          - pods/attach
          - pods/ephemeralcontainers
          - pods/log
  # Catch-all; do not infer all workloads are equally noisy.
  - level: Metadata
~~~

**How to evaluate:**

- Rules are evaluated in order; the first matching rule determines the audit level for a request. Simulate/assess volume before applying.
- Audit metadata for `secrets` can show **who requested what**, without storing the Secret value itself in the body. However, URIs, object names, labels, and user agents can still contain sensitive information.
- `pods/exec` or `pods/attach` audit records can show that an API request was initiated, but **they are not a terminal transcript** of commands a user typed in the shell.
- `pods/log` audit records may only show that a user requested to read logs; they **do not** mean the audit log contains stdout/stderr lines.
- `ResponseComplete` with `responseStatus.code=200` only indicates success for that API operation; it does not prove host-level or application effects have completed.
- A `catch-all Metadata` rule can generate high traffic; systems must balance audit scope, retention, SIEM cost, and log loss risk. Do not replace all production policies with this example by default.

### 7.2. Selecting Priority Resources

| Resource/subresource | Security questions to answer | Minimum fields to check |
| --- | --- | --- |
| `secrets` | Which SA/user ran get/list/watch on a Secret? | user, verb, objectRef, status, timestamp |
| `serviceaccounts/token` | Who requested a token for which SA? | caller, namespace, SA, request result; **do not store the token** |
| `pods/exec` / `pods/attach` | Who opened a session into which Pod? | principal, object, subresource, time/stage/status |
| `pods/ephemeralcontainers` | Who added a debug container? | principal, action, target Pod, denial/result |
| `rolebindings` / `clusterrolebindings` | Who changed a subject's permissions? | actor, verb, name, response |
| `namespaces` | Who changed the PSA enforce level label? | actor + metadata; to know old/new values, need an additional source/approved policy |
| `validatingadmissionpolicies` | Who modified the gate blocking privileged/mounts? | actor, resource, result |
| `deployments` / `pods` | Who rolled out a new PodSpec? | API actor, objectRef, action; check GitOps commit/PodSpec to understand changes |
| `events` | Who queried/deleted Event objects? | API audit if policy covers it; **distinct from Event contents** |

**Caveat:** Some read actions may be monitored via metrics or audit sampling if volume is too high; do not assume the logging levels in this table are active on every cluster. If compliance requires full coverage, measure load and loss rate before accepting.

### 7.3. API Status, Authentication, and Authorization Are Not Synonymous

- HTTP `401 Unauthorized` generally indicates an authentication/valid-credentials issue, depending on the API path/flow.
- HTTP `403 Forbidden` generally means authentication identified a principal, but an authorizer/admission controller forbade the operation; read `responseStatus.reason`, admission messages, and the authentication chain.
- HTTP `404 NotFound` does not prove a resource never existed or that the API actor is benign; the resource may have been deleted, the path may be wrong, or a policy may intentionally reduce metadata leakage.
- HTTP `2xx` does not guarantee business/app success, that the resource ended up `Running`, or that the Pod was scheduled and executed.

**Impersonation Note:** If a user has `impersonate` permission, audit logs may contain information about both the caller and the impersonated identity depending on schema/configuration. Do not strip the relevant fields during normalization, and do not attribute a real person solely from `user.username`.

### 7.4. Kubernetes Events Do Not Have a `RequestResponse` Level

Audit levels belong to the **Kubernetes API audit subsystem**. A Kubernetes Event object only has fields describing state/events; you cannot add `audit level: RequestResponse` to an Event to automatically record every API call. Auditing must be configured in the control plane with role-appropriate permissions.

## 8. Correlation: Joining Timelines Without Mismatching Objects

### 8.1. Why Are Correlation Keys Needed?

A Pod named `orders-api-7b6...` may be deleted and another name appear after a rollout; container IDs change on restart. Relying solely on Pod name or IP can wrongly link separate runs. Preferred fields:

| Evidence type | Keys to examine | Reliability/limitations |
| --- | --- | --- |
| App logs | request_id, trace_id, span_id, service/version | Can be supplied by app/client; does not prove API caller |
| Container logs | container ID, Pod UID, container name, stream, restart attempt, node | Collector metadata must be reconciled with API/kubelet |
| K8s Pod/Events | Pod UID, namespace/name, involved object/`regarding`, reason, timestamps | Event TTL/aggregation; object names can be reused |
| Runtime/kubelet | Container/sandbox ID, Pod UID, node name, CRI error, timestamps | Identifiers/runtime formats vary by vendor |
| Host/kernel | boot ID, node ID, PID, cgroup path, container ID when enriched | PIDs are reused; host clocks/collector mapping have limits |
| API audit | `auditID`, user, verb, objectRef, requestURI, sourceIPs, responseStatus, stage | AuditID identifies one API request, not an app trace ID |

**Warning:** A Pod name, node name, or IP alone is insufficient as a long-term identifier key. Metadata from a central collector/kubelet is usually more trustworthy for container location than a self-reported `"pod":"some-name"` string written by the application. Data from the app is **untrusted input** when used for security attribution.

### 8.2. Time Synchronization and Ingestion Delay

Store at least two timestamps when needed:

- `event_time`: the time the source generated the event.
- `ingest_time`: the time the collector/backend received the record.

Device/node clock skew, buffers, retries, and time zones can reorder entries on dashboards. Prefer UTC, time synchronization, and noting clock skew. **Do not** assume two records with close timestamps belong to the same request if correlation keys are missing.

### 8.3. Illustrative Timeline for a Failed Request

~~~text
03:15:26.351Z  APP    req-demo-7f2 POST /orders/authorize -> 502
03:15:26.355Z  TRACE  req-demo-7f2 service orders-api -> payment-api timeout
03:15:27.001Z  K8S    Pod worker restart count changed 2 -> 3
03:15:27.020Z  KUBELET container failed / probe result
03:15:27.025Z  HOST   OOM/cgroup event?  [to be verified]
03:17:00.000Z  AUDIT  SA reporter list secrets -> 403 [separate signal]
~~~

**Do not link blindly:** The `list secrets` API audit at 03:17 may be independent of the HTTP 502 at 03:15. To attribute causality, check principal/Pod UID, request trace, Node identity, network flows, and audit timeline. The line "OOM/cgroup event?" is a **hypothesis to be verified**, not evidence.

### 8.4. Correlation Statement Template for Reports

~~~text
Observation:
  Pod UID=..., containerID=..., node=...
  App request_id=... failed with code ...
  Kubelet/runtime event at time ... states ...
  API auditID=... user=... verb=... status=...

Correlation:
  Strong: exact Pod UID/container ID or request/trace ID when available.
  Moderate: same service/node/short time window with supporting event.
  Weak: name/IP/time only; cannot establish causality.

Unknowns:
  Missing host logs from node ...
  Audit policy excludes subresource ...
  Collector ingestion gap ...
~~~

Report language should separate **observed**, **inferred**, and **unknown**; do not turn coincidental timing into an assertion of the culprit.

## 9. Collection Architecture: Routing and Access Control by Log Type

### 9.1. Reference Production Model

~~~text
Application stdout/stderr       API server audit backend
       |                                 |
       v                                 v
CRI log files (node)             Control-plane audit sink
       |                                 |
       v                                 v
Node log agent -> Enrichment    Secure transport/auth
       |                                 |
Node runtime/kubelet/kernel  ---+--------+
       |                       |
       +--> Central log pipeline / SIEM
                 |    \
                 |     +--> Short hot searchable retention
                 +--------> Encrypted restricted archive
                 |
          Alerting + incident evidence
~~~

Do not use a **single read-all permission** for every dashboard:

- App team: logs/metrics for their permitted services/namespaces, with redaction.
- Platform SRE: runtime/kubelet/node logs for operational needs.
- Security/IR: API audit with principals/permission changes and host security evidence; view access on a need-to-know basis.
- Compliance: immutable/tamper-evident archive per policy, without automatically granting Secret-reading privileges.

### 9.2. Collector Enrichment and Metadata Sources

A node log agent can attach namespace, Pod UID/name, container name, Node, workload labels, image digest, and cluster ID via the API/kubelet. You must:

1. Fetch only fields truly needed for filtering/correlation; avoid attaching all annotations that might contain secrets.
2. Protect the log agent's ServiceAccount (only necessary read RBAC) and mounted host paths if any.
3. Use namespace/Pod UID provided by the API/CRI rather than trusting values self-reported by the app.
4. Verify correctness during Pod recreation, image pull digest changes, node reboots, and log rotation.
5. Record enrichment provenance: which collector supplied `cluster_id`/`node`/`container_id`?

### 9.3. Node DaemonSet Collectors Do Not Necessarily Need `privileged`

Some collectors need to mount log directories or read the systemd journal on the host. Those permissions can be very sensitive even with read-only mounts, because they can read tokens/PII in logs. Choose a model supported by your platform vendor and constrain host volumes, Linux capabilities, seccomp, IAM, network egress, and ServiceAccount; avoid granting `privileged` just because a default Helm chart template does.

On managed services, prefer official evaluated node/control-plane logging integrations instead of running a custom `hostPID`/`hostPath` DaemonSet.

### 9.4. Delivery Semantics: Loss, Duplication, and Out-of-Order Arrival

Collectors may deliver **at-least-once** (duplicates on retry) or have **at-most-once** segments (loss on crash/full queue), depending on product/config. Do not assume a log pipeline is exactly-once.

Design should include:

- Record ID/ingestion source + offset or deterministic fingerprint if the backend supports it;
- Clear buffer/quota/overflow behavior; prevent log agents from filling up the node;
- Compression/batching, encryption in transit, retry/backoff, and rate limits;
- SLOs for ingestion delay, dropped lines, parse failures, and index errors;
- Field cardinality controls: `request_id`/`trace_id` should not be unbounded-cardinality metric labels.

### 9.5. Logs, Metrics, and Alerts Should Be Linked

Do not alert on every `ERROR` line. Instead combine:

- App error rate and p95 latency;
- Pod restart rate and `lastState.terminated.reason`;
- Kubelet/CRI sandbox failure rate;
- Node disk/inode/memory pressure;
- Audit of unusual RBAC/Secret/Pod exec operations;
- Runtime eBPF/LSM alerts and network egress.

**Example:** 100 HTTP 404 lines may be normal traffic; a single `clusterrolebinding` granting `cluster-admin` or disabling PSA can be critical even with zero `ERROR` entries in app logs.

## 10. Log Security: Secrets, Access Control, Integrity, and Retention

### 10.1. Data That Must Never Be Logged Verbatim

| Data | Risk if it enters logs | Mitigation |
| --- | --- | --- |
| API tokens, JWTs, Authorization headers | Reused as bearer credentials | Redact at source, exclude from audit bodies |
| Kubernetes Secrets, cloud credentials | Bypasses RBAC/IAM when log viewers have lower privilege | Metadata auditing, masking, and restricted viewers |
| Passwords, DB URIs with credentials | Downstream system access | Structured scrubber + secret scanning |
| Cookies/session IDs, PII | Session hijacking / privacy leak | Use stable surrogates/salted hashing when appropriate |
| Raw request/response bodies | May contain PII or business secrets | Log route/status/error code instead of payload |
| Stack traces & environment dumps | May contain file paths, env secrets, config | Limit debug mode, use sanitizers and access controls |
| ServiceAccount token files | Can be used to call Kubernetes API or federate | Never `cat` tokens in labs/triage |

**Two-Layer Risk:** Application logs can accidentally contain sensitive data; `RequestResponse` auditing can also accidentally capture those payloads. Security logging must not create a new Secret store easier to read than the original system.

### 10.2. Protecting Sources, Transit, and Storage

- **Source:** sanitize log statements, limit `DEBUG` log levels and untrusted field sizes.
- **Agent:** run with least privilege; normalize log sources/symlinks; guard against log spoofing/tampering per threat model.
- **Transit:** TLS and distinct agent identity, certificate rotation; isolate audit backend network paths.
- **Storage:** encryption at rest, RBAC/ABAC by team/namespace/data sensitivity, tamper-evident or append-only storage when compliance requires.
- **Access:** audit who queries/exports logs; `kubectl logs` itself is an action requiring `pods/log` RBAC.
- **Lifecycle:** retention per legal/compliance; sensitive data needs expiration/redaction; do not retain indefinitely "just in case of investigation."
- **Backups:** archive snapshots must also have matching encryption/retention and access controls.

### 10.3. Caution with `pods/log` and `pods/exec` Permissions

RBAC for `get pods/log` can let a user read stdout/stderr containing sensitive data. Permission for `create pods/exec` can let a user open a shell inside a container and read mounted tokens/Secrets if filesystem permissions allow. These are **two distinct permissions**, and both need restriction.

API audit can record requests to read logs or exec, but does not capture the full content a user viewed or executed. To reduce risk, design apps not to log tokens, run non-root, restrict Secret mounts, use break-glass procedures for interactive debugging, and monitor API audit logs where accessible.

### 10.4. Incident Management When a Secret Is Found in Logs

1. Treat the log store as having **exposed the credential**, not merely needing a line deleted from a dashboard.
2. Scope the exposure: credential type, TTL, backends, principals permitted to read logs/exports/archives, and exposure window.
3. Rotate/revoke the token/key in the authoritative system (Kubernetes, cloud STS, DB, signing key) and evaluate issued sessions.
4. Redact/purge copies per retention policy and backend capabilities; retain forensic metadata without keeping the raw credential widely readable.
5. Fix the log source, pipeline masking, CI secret scanning, and regression tests to prevent recurrence.

Never promise that "deleting a log line" revokes a JWT that may already have been copied.

## 11. Triage Methodology: Start from Symptoms, Pick the Right Logs

### 11.1. Decision Tree

~~~text
INCIDENT REPORTED
    |
    +-- Anomalous API request / suspected permission change?
    |     +-- API AUDIT: actor, verb, objectRef, status, auditID
    |     +-- RBAC/admission/GitOps context and current resource state
    |
    +-- Pod not starting?
    |     +-- EVENTS + Pod conditions
    |     +-- If FailedScheduling: scheduler/node/quota
    |     +-- If FailedCreatePodSandBox: kubelet / CRI / CNI
    |     +-- If ImagePullBackOff: registry/pull credentials/egress
    |
    +-- App returning errors while container is Running?
    |     +-- APP LOG + TRACE + METRICS
    |     +-- CONTAINER LOG (right container, right Pod UID)
    |     +-- Related network/DB/backends
    |
    +-- Container crash/OOM/restart?
    |     +-- POD STATUS + previous container logs
    |     +-- KUBELET / KERNEL / cgroup metrics
    |     +-- App stack trace and resource profile
    |
    +-- Suspected host/privilege abuse?
          +-- HOST/KERNEL/LSM + runtime sensor
          +-- PodSpec, image, host mounts, node/CSI IAM
          +-- API AUDIT who created/modified Pod/role/namespace policy
~~~

**Do not treat branches as mutually exclusive:** An image pull failure can be caused by registry auth/secrets/NetworkPolicy, while Kubernetes API audit can help identify who recently changed `imagePullSecret` or a ServiceAccount. Use the initial branch to prioritize sources, then confirm through multi-source correlation.

### 11.2. Symptom and Evidence Matrix

| Symptom | Priority source | What to verify | What NOT to conclude |
| --- | --- | --- | --- |
| HTTP 500 spike | App JSON logs, traces, metrics | request_id, route, upstream, app version | Kubelet or an attacker caused it without evidence |
| `CrashLoopBackOff` | Previous container stdout/stderr, status, events | Exit reason/restart, startup probe, config | Every crash is OOM |
| `OOMKilled` | Pod status, cgroup/node metrics, kubelet/kernel | Memory usage/limit, node pressure | Exit 137 is always OOM |
| `FailedScheduling` | Scheduler Events, Node conditions, quotas | Taint, affinity, CPU/memory, admission | The image or runtime daemon started |
| `FailedCreatePodSandBox` | Pod Events, kubelet/CRI/CNI logs | Runtime handler, network, sandbox ID | App logs will have enough data |
| Image pull fail | Events, kubelet/CRI, registry/network | Digest, credentials, DNS, rate limit | The app process ran |
| `get secrets` denied | API audit, RBAC, admission | principal, verb, status 403, objectRef | The token wasn't exposed simply because one request was denied |
| Privileged Pod appears | Live PodSpec, API audit, PSA/admin changes | actor, controller, approvals, host mounts | The runtime sandbox fully protected the Node |
| SELinux denial | Host audit/LSM + Pod/volume metadata | Label, access path, policy | Just run `chmod 777` |
| Audit suddenly has no data | Audit pipeline/control-plane settings, sink metrics | Enablement, error/drops, filter rules, retention | There was no API activity |

### 11.3. From Hypothesis to Grounded Conclusion

A good investigation uses three labels:

- **Observed:** verified log/source/timestamp/ID accurately describing the collected data.
- **Inferred:** conclusion drawn from at least one reasoned link, with clear confidence and assumptions.
- **Unknown:** time intervals missing logs, unavailable audit policy, clock drift, unlinked identity, or uninspected artifacts.

For example, "500s spiked after the 03:14 deploy" is only a temporal correlation; concluding the deployment caused the failure requires traces, metrics, code changes, runtime evidence, or regression tests.

## 12. Three Multi-Source Incident Response Scenarios

### 12.1. Scenario A — API Returns 502 After Rollout

**Synthetic observation:** `orders-api` error-rate dashboard rises; application logs show `payment_upstream_timeout`; Pod does not restart.

**Sources and sequence:**

1. App logs: filter by normalized route, `request_id`, upstream, app version, duration.
2. Traces: inspect spans calling the payment service, DNS/connect/TLS/server response if instrumentation exists.
3. Deployment/Pod metadata: image digest, rollout time, Pod UID/Node, probes.
4. Kubernetes Events: if no Events appear, you cannot conclude the Node is healthy; record "no matching Events found within retention window."
5. API audit/GitOps: if enabled, locate the actor and request updating the Deployment/ConfigMap, and reconcile with approved commits.
6. Runtime/network: check node metrics/CNI/network latency when app logs suggest infrastructure issues.

**Do not:** Enable `privileged` or mount the host daemon socket to debug an HTTP 502, dump Authorization headers into logs, or disable NetworkPolicy before gathering evidence.

### 12.2. Scenario B — ServiceAccount Attempts to List Secrets

**Synthetic observation:** Audit record `system:serviceaccount:training:reporter` `list secrets` → 403.

**Mandatory questions:**

1. Which Pod/Job uses this KSA? Do multiple Pods share the same SA?
2. Was the actor the application, an init/sidecar container, a debug session, or an attacker using a copied JWT? Audit alone cannot answer this.
3. Does the Pod have an auto-mounted token, explicit projected token, env credentials, or a cloud federated role?
4. Were there other successful API calls before/after the 403? Was there egress to cloud metadata/STS?
5. Did GitOps/CI change the image, RBAC, SA token audience/expiration, or Secret grants around this time?
6. Is it necessary to rotate/revoke tokens/sessions, reduce permissions, isolate the workload, and preserve audit evidence?

**Correct conclusion:** `403` proves that the specific request was denied. It **does not prove** credentials were not leaked, that the app is benign, or that the data plane is completely safe.

### 12.3. Scenario C — Pod Not Ready Due to Runtime Handler

**Synthetic observation:** Pod has `runtimeClassName: sandboxed`, `nodeName` assigned, Event `FailedCreatePodSandBox`.

**Priority sources:**

- Pod Events and kubelet logs for that exact node;
- CRI/runtime handler logs, guest/VMM logs if the sandbox runtime uses a VM;
- RuntimeClass object, node labels, and containerd/CRI config verified by the platform team;
- Image pull status and Node/Pod conditions;
- API audit if checking who changed RuntimeClass/Pod template, not as a substitute for kubelet diagnostics.

**Do not:** Remove `runtimeClassName` to let an untrusted workload run temporarily on a weaker default runtime. Fail closed, restore the proper runtime handler, or move to an approved pool/trust tier.

### 12.4. Sample Shift-Handoff Timeline

~~~text
Incident ID: INC-TRAINING-001 (synthetic)
Service / namespace: orders-api / training
Pod UID / container ID / Node: <collected values>
Time window UTC: 03:10 - 03:30

Observed:
  03:14 Deployment version changed in GitOps history.
  03:15 App error rate and HTTP 502 increased.
  03:15 No matching Pod restart found in current status.
  03:17 One API audit request list secrets -> 403 by KSA reporter.

Hypotheses:
  H1: Upstream payment provider degraded.
  H2: New application config increased timeout risk.
  H3: Separate security anomaly unrelated to payment 502.

Missing:
  Trace sampling gap; host logs not available; audit coverage unknown.

Next actions:
  Preserve evidence; verify provenance of rollout;
  compare canary and prior version without exposing secrets;
  review ServiceAccount activity separately.
~~~

Do not merge a "business root cause" and a "security anomaly" into the same incident simply because both appeared within the same 5 minutes.

## 13. Lab A — Docker: Separating stdout, stderr, Lifecycle, and Daemon Logs

**Objective:** Create an **unprivileged** container that emits synthetic app logs to stdout/stderr, observe its exit status and Docker lifecycle events, and understand why `docker logs` is not the same as the Docker daemon's journal.

**Prerequisites:** Docker Engine/CLI with permissions on a **local sandbox daemon** and a Bash/WSL/Linux/macOS shell. Do not run against a production Docker context, do not mount host paths, and do not use Secrets. Image `busybox:1.36` is used for the lab; production must pin an approved digest.

### Step 1. Preflight and Unique Naming

~~~bash
docker context show
docker version

# Confirm the Docker context belongs to a lab environment you own.
LAB_CONTAINER="runtime-monitor-demo-$(date +%s)"
START_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

docker pull busybox:1.36
~~~

**Note:** If the Docker context points to a remote server or a shared multi-user daemon you are not authorized to operate on, **stop the lab**. Do not switch to a remote root daemon or modify the logging driver just to run the exercise.

### Step 2. Create a Non-Root Container and Emit Records

~~~bash
docker create \
  --name "$LAB_CONTAINER" \
  --network none \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  busybox:1.36 \
  sh -c '
    echo "{\"level\":\"INFO\",\"source\":\"app\",\"event\":\"request_started\",\"request_id\":\"req-demo-1\"}"
    echo "{\"level\":\"WARN\",\"source\":\"app\",\"event\":\"simulated_timeout\",\"request_id\":\"req-demo-1\"}" >&2
    echo "{\"level\":\"INFO\",\"source\":\"app\",\"event\":\"request_finished\",\"http_status\":504}"
    exit 17
  '

docker start "$LAB_CONTAINER"
RESULT="$(docker wait "$LAB_CONTAINER")"
printf 'Exit status from docker wait: %s\n' "$RESULT"
test "$RESULT" = "17"
~~~

**Expected:** The container is created, runs, and stops with exit code 17 **as intentionally returned by the script**. Exit 17 does not mean "Docker failed"; it is the exit code returned by the process. In production, rely on app/Pod state and business logic to interpret exit codes.

### Step 3. Inspect stdout/stderr via the Docker Logging Driver

~~~bash
docker logs --timestamps "$LAB_CONTAINER"
docker inspect "$LAB_CONTAINER" \
  --format 'Name={{.Name}} Status={{.State.Status}} ExitCode={{.State.ExitCode}} LogDriver={{.HostConfig.LogConfig.Type}}'
~~~

**Expected:** Three JSON lines from the script appear, along with timestamps added by the log interface; the WARNING line came from stderr inside the engine, while `docker logs` displays both streams (how streams are distinguished in output/collectors depends on the logging driver/API). `docker inspect` shows `ExitCode=17` and status `exited`.

**Limitation:** If the log driver does not support Docker log readback or logs were rotated/shipped away, `docker logs` may not return complete data; do not treat that as proof the app never printed logs.

### Step 4. View Daemon Lifecycle Events in the Same Window

~~~bash
END_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

docker events \
  --since "$START_UTC" \
  --until "$END_UTC" \
  --filter "container=$LAB_CONTAINER" \
  --format '{{.Time}} {{.Action}} {{.Actor.ID}}'
~~~

**Expected:** Actions such as `create`, `start`, and `die` may appear, depending on daemon event retention and timestamp precision. If the container was created and exited within the same second, you may need a wider `--since` window. **Do not** automatically treat empty output as "no lifecycle events occurred"; daemon event storage has limits.

If your lab host uses systemd, and only if you have permission and truly need daemon diagnostics:

~~~bash
# Optional on your own Linux lab host; may not exist:
journalctl -u docker --since "10 minutes ago" --no-pager
~~~

The three streams are already distinct: JSON app logs, Docker daemon lifecycle events, and host daemon journal. There is no reason for them to contain identical content.

### Step 5. Clean Up Resources by Exact Name

~~~bash
docker rm "$LAB_CONTAINER"
~~~

Do not run `docker system prune` or `docker rm -f $(docker ps -aq)`. Do not keep dead containers around: save non-sensitive evidence such as the exit code and log excerpts, and delete only your lab object.

### Sample Results Table

| Verification | Expected | Assessment |
| --- | --- | --- |
| stdout | `request_started` and `request_finished` | PASS if both are seen |
| stderr | `simulated_timeout` printed by app | PASS if warning content is seen |
| Exit status | `17` | PASS if inspect/wait matches |
| Lifecycle events | create/start/die present in window (if daemon retains events) | If missing, note retention/window limitation |
| Daemon journal | May have infrastructure logs, not app JSON | Optional when host denies access |
| Credential handling | No tokens/Secrets/host paths used | Mandatory PASS |

**Lab Conclusion:** `docker logs` shows messages **the process printed**, `docker events` shows **daemon-managed lifecycle**, and the Docker host journal is **service diagnostics**. One source cannot replace all the others.

## 14. Lab B — kind: App Logs, Multiple Containers, Events, and Pod Status

**Objective:** On a local `kind` Kubernetes cluster, run a **non-privileged** Pod with an app container and a sidecar container, inspect per-container logs, Pod UID/restart count, Events, and understand the limitations of `kubectl logs --previous`.

**Prerequisites:** `kind`, Docker/engine supporting kind, `kubectl`, Bash shell, and sufficient resources to create a cluster. Do not use a company cluster, do not create privileged DaemonSets, and do not mount host logs or runtime sockets.

### Step 1. Create an Independent Cluster Without Name Collisions

~~~bash
set -euo pipefail
LAB_CLUSTER="runtime-log-sandbox"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: lab cluster already exists, do not overwrite" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

**Context Protection:** `kind create cluster` may change your kubeconfig current context. Every subsequent Kubernetes command explicitly specifies `--context "$CTX"` to avoid accidentally touching another cluster.

### Step 2. Create a PSA Restricted Namespace

~~~bash
cat > runtime-log-namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: runtime-log-lab
  labels:
    owner: runtime-log-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f runtime-log-namespace.yaml
kubectl --context "$CTX" get namespace runtime-log-lab --show-labels
~~~

This is a namespace **inside local kind**. PSA can reject a misconfigured Pod before runtime; in production, changing namespace labels is an action requiring RBAC/approval.

### Step 3. Create a Pod with Two Log Streams

~~~bash
cat > runtime-log-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: multi-container-logger
  namespace: runtime-log-lab
  labels:
    lab: runtime-monitoring
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          i=0
          while [ "$i" -lt 12 ]; do
            echo "{\"level\":\"INFO\",\"source\":\"api\",\"event\":\"heartbeat\",\"seq\":$i,\"request_id\":\"req-demo-k8s\"}"
            i=$((i + 1))
            sleep 2
          done
          echo "{\"level\":\"WARN\",\"source\":\"api\",\"event\":\"synthetic_retry\"}" >&2
          sleep 3600
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: sidecar
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          echo "{\"level\":\"INFO\",\"source\":\"sidecar\",\"event\":\"started\"}"
          sleep 3600
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply --dry-run=server -f runtime-log-pod.yaml
kubectl --context "$CTX" apply -f runtime-log-pod.yaml
kubectl --context "$CTX" -n runtime-log-lab wait \
  --for=condition=Ready pod/multi-container-logger --timeout=180s
~~~

**Expected:** A Ready Pod containing `api` and `sidecar`; the app writes JSON heartbeats and the sidecar writes a startup line. The Pod has `automountServiceAccountToken: false` and all containers drop `ALL` capabilities, run non-root, and use a read-only rootfs. If the Pod does not become Ready due to image pull/node resources/PSA, use Events to isolate the error rather than disabling protections.

### Step 4. Read Each Container and Distinguish Event Sources

~~~bash
kubectl --context "$CTX" -n runtime-log-lab logs \
  multi-container-logger -c api \
  --timestamps --tail=30

kubectl --context "$CTX" -n runtime-log-lab logs \
  multi-container-logger -c sidecar \
  --timestamps --tail=30

kubectl --context "$CTX" -n runtime-log-lab logs \
  multi-container-logger --all-containers=true \
  --timestamps --tail=50
~~~

**Expected:** `api` shows heartbeats and the fixed lab `request_id`; `sidecar` contains only the sidecar's message. Same Pod, yet **distinct container log streams**. `--all-containers` is handy during triage, though collectors may need to add prefixes/metadata so you know which line came from which container.

### Step 5. Check Pod Identity, Status, and Kubernetes Events

~~~bash
kubectl --context "$CTX" -n runtime-log-lab get pod \
  multi-container-logger \
  -o jsonpath='{.metadata.uid}{" node="}{.spec.nodeName}{" phase="}{.status.phase}{"\n"}'

kubectl --context "$CTX" -n runtime-log-lab get pod \
  multi-container-logger -o json |
  jq -r '.status.containerStatuses[] |
    [.name,.containerID,(.restartCount|tostring),(.state|keys|join(","))] |
    @tsv'

kubectl --context "$CTX" -n runtime-log-lab get events \
  --sort-by=.lastTimestamp

kubectl --context "$CTX" -n runtime-log-lab describe pod \
  multi-container-logger
~~~

**Expected:** Pod UID, `nodeName`, `containerID`s, and `restartCount` are displayed. Events may show `Scheduled`/`Pulling`/`Started`, but retention is **not guaranteed** due to TTL/aggregation. Container heartbeat logs are not Events API objects, and Events API objects are not audit records of the Pod creation request.

### Step 6. When Is `--previous` Meaningful?

~~~bash
# This Pod does not intentionally crash, so previous logs may not exist.
# Check only to observe the missing-previous-instance message:
kubectl --context "$CTX" -n runtime-log-lab logs \
  multi-container-logger -c api --previous --tail=10
~~~

If the command reports no previous terminated container, that is the **expected result** for a Pod that has not restarted. **Do not induce crashes/evictions on other clusters** just to "force" previous logs to contain data. If you want to test crashes, create a separate Pod in the sandbox with `restartPolicy: Always` and an intentionally exiting command, while still separating application errors from kubelet/CRI issues.

### Step 7. Clean Up the Cluster by Exact Lab Name

~~~bash
kind delete cluster --name runtime-log-sandbox
~~~

Do not run `kubectl delete pods --all -A` or `docker system prune`. **Lab B does not automatically enable Kubernetes API auditing**; therefore you can collect Events/Pod/app logs, but do not yet have corresponding control-plane audit logs. Lab C will use **synthetic** audit records without pretending they came from a real cluster.

## 15. Lab C — Analyzing Synthetic JSONL Audit Logs and Avoiding False Conclusions

**Objective:** Analyze two distinct API requests—one **403 Forbidden** when a ServiceAccount lists Secrets and one **201 Created** when a user creates a Pod—using `jq`. Identify `auditID`, `user.username`, `verb`, `objectRef`, timestamps, and status; no token or cluster required.

**Prerequisites:** Bash, `jq`, and write access to a **personal scratch directory**, not the repository/lesson directory. All records are completely **synthetic**, use documentation-reserved address ranges, and contain no production data.

### Step 1. Create a Scratch Directory and Synthetic Audit Records

~~~bash
set -euo pipefail
LAB_DIR="$(mktemp -d /tmp/k8s-audit-training.XXXXXX)"
cd "$LAB_DIR"

cat > audit.jsonl <<'JSONL'
{"kind":"Event","apiVersion":"audit.k8s.io/v1","level":"Metadata","auditID":"demo-0001","stage":"ResponseComplete","requestURI":"/api/v1/namespaces/training/secrets","verb":"list","user":{"username":"system:serviceaccount:training:reporter","groups":["system:authenticated","system:serviceaccounts:training"]},"sourceIPs":["192.0.2.25"],"objectRef":{"resource":"secrets","namespace":"training","apiVersion":"v1"},"responseStatus":{"status":"Failure","reason":"Forbidden","code":403},"requestReceivedTimestamp":"2026-12-14T03:17:00Z","stageTimestamp":"2026-12-14T03:17:00.021Z"}
{"kind":"Event","apiVersion":"audit.k8s.io/v1","level":"Metadata","auditID":"demo-0002","stage":"ResponseComplete","requestURI":"/api/v1/namespaces/training/pods","verb":"create","user":{"username":"operator@example.invalid","groups":["system:authenticated"]},"sourceIPs":["198.51.100.18"],"objectRef":{"resource":"pods","namespace":"training","name":"demo-logger","apiVersion":"v1"},"responseStatus":{"status":"Success","code":201},"requestReceivedTimestamp":"2026-12-14T03:18:00Z","stageTimestamp":"2026-12-14T03:18:00.130Z"}
JSONL

jq -e . audit.jsonl >/dev/null
echo "PASS: both synthetic JSONL records parse"
~~~

`auditID` in this lab is merely a representative string, **not a real UUID assigned by an API server**. Do not send this file into a production SIEM or pass it off as real incident evidence.

### Step 2. View API Decisions by Principal

~~~bash
jq -r '
  [
    .auditID,
    .stage,
    .user.username,
    .verb,
    (.objectRef.namespace // "-"),
    (.objectRef.resource // "-"),
    (.objectRef.name // "-"),
    ((.responseStatus.code // 0) | tostring)
  ] | @tsv
' audit.jsonl
~~~

**Expected:**

~~~text
demo-0001  ResponseComplete  system:serviceaccount:training:reporter  list    training  secrets  -            403
demo-0002  ResponseComplete  operator@example.invalid                 create  training  pods     demo-logger  201
~~~

Actual tab formatting differs from the illustrative spaces shown above. `403` and `201` are the outcomes of **two independent requests**, not "403 followed by 201 in a single request."

### Step 3. Filter Only Denied Requests

~~~bash
jq -r '
  select(.responseStatus.code == 403) |
  [.auditID, .user.username, .verb, .objectRef.resource, .requestURI] |
  @tsv
' audit.jsonl
~~~

**Expected:** Only `demo-0001`. Investigation questions: "What permissions does SA `reporter` have, which Pods use its token, and are there egress flows or other API calls in the same window?" Do not conclude the token has not been exposed solely because the request was denied.

### Step 4. Verify Records Do Not Contain Request/Response Bodies

~~~bash
jq -r '
  [.auditID,
   (has("requestObject") | tostring),
   (has("responseObject") | tostring),
   .level] | @tsv
' audit.jsonl
~~~

**Expected:** `false` for both `requestObject` and `responseObject` because both records were constructed at level `Metadata`. **Note:** Seeing `Metadata` in two synthetic lines does not prove the production audit policy is at `Metadata`; you must inspect the actual configuration or a sample with verified provenance.

### Step 5. Do Not Infer the "Real Human User"

Suppose an attacker copies a ServiceAccount token and calls the API from a machine outside the cluster. API audit will still record the username of the **ServiceAccount** represented by that token. `sourceIPs`, `userAgent`, `requestURI`, and timestamps are clues, not definitive proof of who operated it. Attribution requires combining token lifecycle, workload/node networking, cloud STS, app/CRI logs, and deployment events.

### Step 6. Clean Up the Exact Scratch Directory

~~~bash
# Only after verifying the directory path returned by mktemp:
printf 'Lab scratch directory: %s\n' "$LAB_DIR"

# Never run rm -rf on an empty variable or an arbitrary path.
if [ -n "$LAB_DIR" ] &&
   [ -d "$LAB_DIR" ] &&
   [ "$(basename "$LAB_DIR" | cut -c1-19)" = "k8s-audit-training." ]; then
  rm -f "$LAB_DIR/audit.jsonl"
  rmdir "$LAB_DIR"
fi
~~~

**PASS Criteria:** Both records parse, `403` filters to exactly one record, `201` represents a separate request, no bodies/tokens are present, and the learner can explain why **identity in audit ≠ actual operator**.

## 16. Lab D — Read-Only Evidence Inspection on an Authorized Cluster

**Objective:** Inspect namespaces, Pods, Events, logs, and existing RBAC permissions to understand **which sources are actually available**. This lab does not attempt to enable an audit backend/control-plane logging, install DaemonSets, modify Pods, or fetch Secrets.

**Prerequisites:** `kubectl` in a context approved by the operator. If you only have access within a single namespace, stay within that scope; do not request `cluster-admin` just to complete the exercise.

### Step 1. Verify Context and API Permissions

~~~bash
NS="APPROVED_NAMESPACE"

kubectl config current-context
kubectl auth whoami

kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list events -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i create pods/exec -n "$NS"
kubectl auth can-i get secrets -n "$NS"
~~~

**Expected:** Each `can-i` returns yes/no if supported by the API and credentials. `no` for `get secrets` or `pods/exec` may be the **intended security posture**; do not escalate permissions. If `auth whoami` is unavailable in the client/server version, record "could not verify principal with this command."

### Step 2. Inspect Logs and Events of the Designated Pod

~~~bash
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"
CONTAINER="APPROVED_CONTAINER"

kubectl get pod -n "$NS" "$POD" -o wide
kubectl describe pod -n "$NS" "$POD"
kubectl get events -n "$NS" --sort-by=.lastTimestamp

# Do not print environment variables or Secrets.
kubectl logs -n "$NS" "$POD" -c "$CONTAINER" \
  --timestamps --since=15m --tail=100
~~~

If `get pods/log` returns `no`, **skip the logs step** and report the RBAC limitation. If logs contain PII/tokens, **do not copy them into public tickets or shared windows**; use approved redaction/export systems.

### Step 3. Check Pod UID, Container Restarts, and Node

~~~bash
kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    namespace: .metadata.namespace,
    name: .metadata.name,
    uid: .metadata.uid,
    node: .spec.nodeName,
    phase: .status.phase,
    containerStatuses: [
      .status.containerStatuses[]? |
      {name, containerID, restartCount, state, lastState}
    ]
  }'
~~~

**Explanation:** UID prevents confusing recreated Pods; `restartCount`/`lastState` help decide whether to try `kubectl logs --previous`. Runtime status fields **do not** provide business request traces or API audit records.

### Step 4. Assess API Audit Coverage Without Reading Control-Plane Files Directly

Use only sources provided by the organization:

1. Platform owner confirms the audit backend is enabled for the cluster and API version.
2. Check audit policy version/levels/stages (if valid documentation is provided).
3. Query via the authorized SIEM/cloud audit viewer filtered by namespace, time, and resource; **do not download raw Secret payloads**.
4. Look for an API request you know occurred (e.g., an authorized user getting Pod metadata). `ResponseComplete` may appear if the rule and sink capture it.
5. If no record appears, check ingestion delay, audit policy exclusions, backend loss/retention, and query permissions; do not conclude "no API calls occurred."

Do not apply audit policies or restart the API server in this lab; that is a cluster-level change belonging to the platform team.

### Step 5. Non-Disclosing Results Table

| Source | Permission to observe? | Records in time window? | Coverage/limitations |
| --- | --- | --- | --- |
| Container logs | yes/no | Yes/no/not checked | stdout/stderr, exact Pod UID/container |
| Events API | yes/no | Yes/no/not checked | TTL and aggregation |
| Kubelet/CRI logs | Per platform owner | Yes/no/not checked | Node/host permissions |
| Host/kernel/LSM | Per platform owner | Yes/no/not checked | OS/LSM/sensor support |
| API audit | Per platform owner | Yes/no/not checked | Policy/backend/stages/retention |
| App traces/metrics | Per owner | Yes/no/not checked | Sampling/trace coverage |

**PASS Criteria:** No cluster resources modified; lack of permissions explicitly recorded; clearly distinguishes sources that actually have records from those **not configured or not authorized**. Never conclude "configuration is safe" solely because a dashboard is empty.

## 17. Detection & Alert Design: Avoiding High Log Volume with Low Signal

### 17.1. Useful Signals for Container DevSecOps

| Detection | Priority source | Plausible scenario | False positives to check |
| --- | --- | --- | --- |
| ServiceAccount denied `get/list secrets` repeatedly | Kubernetes API audit | Token misuse, RBAC probing | Controller deployed with incorrect permissions |
| Actor creates/modifies dangerous ClusterRoleBinding | API audit + GitOps | Privilege escalation or unapproved change | Approved release change |
| User opens `pods/exec` outside change window | API audit + IAM/SSO | Unusual interactive access | Approved break-glass access |
| Namespace PSA label downgraded | API audit + namespace inventory | Admission guardrail bypass | Maintenance exception with TTL |
| New Pod with privileged/hostPath/socket | Admission, PodSpec inventory, runtime monitoring | Host exposure/lateral movement | CNI/CSI agent with narrow exception |
| Container restart rate spikes | Pod status/kubelet/metrics | Crash-loop, bad config, exploit impact | Planned rolling upgrades |
| App 5xx/p99 spikes after deploy | App logs/traces/metrics | Regressions, downstream failure | Traffic burst, dependency outage |
| Runtime sandbox failures increase | Events + kubelet/CRI logs | Handler/guest/CNI misconfig | Node pool rolling upgrade |
| Host OOM/LSM denials spike | Kernel/host audit/metrics | Resource abuse or forbidden access | Approved stress test |
| Logging agent stopped/queue full | Collector telemetry | Blind spot, evidence loss | Controlled planned maintenance |

### 17.2. Reference Detection Logic — Do Not Deploy Verbatim

~~~text
RULE SA_SECRET_ENUMERATION:
  SOURCE kubernetes_api_audit
  MATCH verb IN ["get", "list", "watch"]
  AND objectRef.resource == "secrets"
  GROUP BY cluster_id, user.username, objectRef.namespace
  WINDOW 5 minutes
  ALERT IF unusual burst OR denied attempts above approved baseline
  ENRICH WITH service_account_owner, Pod UID, token usage audit

RULE PSA_DOWNGRADE:
  SOURCE api_audit + namespace live-state/GitOps diff
  MATCH resource == "namespaces" AND verb IN ["patch", "update"]
  CONFIRM pod-security.kubernetes.io/enforce changed to weaker level
  ALERT IF not covered by approved change/exception

RULE RUNTIME_OBSERVABILITY_GAP:
  SOURCE collector_health_metrics
  ALERT IF ingestion missing, queue drops high, node logs unavailable
  ANNOTATE incident timeline WITH coverage gap
~~~

This is pseudocode for designing detectors, not YAML rules for Falco, Sigma, or a specific SIEM. You must add standardized schemas, baselined thresholds, sampling, suppressions, **managed** allowlist sources, and data access checks.

### 17.3. Negative Testing Without Dangerous Behavior

Instead of actually attempting to fetch production Secrets, you can:

- Use **synthetic audit records** from Lab C to unit-test parsers/detectors in an isolated CI environment;
- Use a sandbox namespace and an authorized principal to query `kubectl auth can-i get secrets` (authorization review) to check RBAC without reading payloads;
- Use server-side dry-run on a `kind` cluster for a Pod violating PSA, verifying the `Forbidden/violates PodSecurity` reason without creating a real privileged Pod;
- Emit benign app logs with synthetic request IDs to test parsers, timestamps, and routing.

**Limitation:** `kubectl auth can-i` does not generate the same `get secrets` audit event as a real `GET` request; a dry-run denial also differs from an event for a real Pod creation attempt. When reporting, state clearly **which detector/policy** the test verified, and do not confuse "tested authorization" with "tested SIEM receiving production audit logs."

### 17.4. Separating High-Confidence from High-Volume

A "500 app error" metric may need on-call SRE. A `patch clusterrolebindings` by an unknown principal may need Security immediately even when the system shows zero app errors. Separate severity:

- **Critical:** permission/control-plane changes, host escape/secret exfiltration with clear evidence and scope.
- **High:** repeated suspicious API denials, new Pods with host privileges outside baseline, major blind spots.
- **Medium/Info:** app restarts, image pulls, audit policy warnings, with no signs of privilege abuse.

These are illustrative classifications; actual severity depends on assets, threat model, confidence, business impact, and organizational context. Do not page critical solely because of one `WARN` line in stderr.

## 18. Incident Response and Preserving the Chain of Evidence

### 18.1. Safe-Order Playbook

1. **Identify the target:** cluster/namespace/service, Pod UID, Node, container ID, owner, and UTC time range.
2. **Preserve volatile data:** recent app logs, `kubectl logs --previous` if present, Kubernetes Events/Pod status, Node journal/CRI logs per permissions, audit backend, and runtime sensor alerts.
3. **Verify provenance:** where each file/record came from, exact query/filter used, ingestion timestamp, collector version, access controls, and hash if required by process.
4. **Build the timeline:** use `auditID` for API calls, Pod UID/container ID for lifecycle, `request_id`/`trace_id` for app flows; note clock skew and missing windows.
5. **Classify the incident:** app/registry/scheduling failure, credential misuse, privileged Pod, host compromise, data access, or multiple concurrent incidents.
6. **Approved containment:** restrict egress, tighten RBAC, isolate Pod/node, rotate credentials per runbook; assess availability impact before deleting/draining.
7. **Recover:** redeploy from a trusted image digest, fix PodSecurity/NetworkPolicy/IAM, patch runtime/node if needed; do not simply delete logs.
8. **Re-verify:** negative tests, alert pipeline health, audit coverage, token/session revocation, and post-recovery behavior.
9. **Postmortem:** root cause, timeline, coverage gaps, logging policy updates, incident response improvements, and remediation owners/ETAs.

### 18.2. Preserve Evidence Instead of Copying Widely

Record:

~~~text
Case: IR-TRAINING-002
Collection source: kubectl logs / central SIEM / K8s API audit / node journal
Collector & identity: authorized platform/Security account
Collected at UTC: ...
Source time range UTC: ...
Cluster/namespace/Pod UID/Node/container ID: ...
Exact query/filter (without secrets): ...
Hash of evidence artifact: ... (if required)
Storage location: approved restricted evidence system
Access control + retention: ...
Known gaps: audit not enabled for ..., node log rotated at ..., clock skew ...
~~~

You do not need to store raw JWTs/cookies, private keys, or Secret values to prove a request denial occurred. If ultra-sensitive data must be retained for legal investigation, use a dedicated vault/encrypted evidence procedure with need-to-know access restrictions.

### 18.3. Choosing Actions by Failure Class

| Observation | Typically appropriate action | What NOT to do |
| --- | --- | --- |
| App stack trace exposes secret | Rotate/revoke, fix logger, handle copies | Delete only the line and assume safety |
| Node journal shows runtime crash | Investigate node/CRI, approved drain, fix image/handler | Disable seccomp or run privileged as a fix |
| API audit shows RoleBinding broadening permissions | Review actor/change, revoke per incident, audit lateral use | Immediately blame a developer without evidence |
| Kubernetes Events lost due to TTL | Increase monitoring/central retention per process | Fabricate old events or claim it never happened |
| Log collector unavailable | Alert on coverage gap, restore sink/queue, shrink risk window | Treat an empty dashboard as a clean workload |
| API audit disabled | Investigate change/health, restore policy, audit gap | Enable `RequestResponse` for all Secrets "to log enough" |

### 18.4. Coordinated Responsibilities

- **Application owner:** business errors, structured log schema, request traces, redaction, and logging volume.
- **Platform/SRE:** kubelet/CRI/node health, CNI/CSI, log shipping, time sync, capacity/retention.
- **Security:** API audit policy, SIEM detections, log data classification, credential compromise response, escalation.
- **IAM/compliance:** audit/archive access controls, retention, incident legal hold, and deletion.

A team should not use host admin privileges to bypass separation of duties when they only need to read app logs via RBAC.

## 19. Production Checklist: "Having Logs" Is Not Enough for "Investigatability"

| Control group | PASS condition | Evidence to retain |
| --- | --- | --- |
| App logging | Structured fields, severity, UTC timestamps, request/trace IDs | Schema, sanitized sample, test |
| Log safety | No tokens/passwords/raw Secrets/PII outside policy | CI tests, redaction configuration |
| stdout/stderr | Process logs reach CRI/engine for the right container | Runtime test with app/sidecar |
| Container identity | Collector attaches Pod UID, container ID/name, node, cluster | Enriched sample + provenance |
| Multi-container | Way to distinguish sidecar/init/app | Per-container log query |
| Restart visibility | Previous logs available when retained, central retention exceeds node rotation | Sandbox crash test and query |
| Rotation | Size/files/ephemeral-storage limits, does not fill node | Kubelet/CRI config, capacity alerts |
| Runtime daemon | Kubelet/CRI diagnostics collected per node pool | Node logging configuration |
| Host/kernel/LSM | OOM/security denials captured where supported | Audited sensor/journal coverage |
| Kubernetes Events | Event stream collected if history > TTL is needed | Exporter config + retention |
| API audit enabled | Audit policy has proper scope/levels, backend actually functioning | Control-plane config + audit sample |
| Audit sensitivity | Does not store Secret/token bodies; restricts `RequestResponse` | Policy rules, data protection review |
| Actor attribution | Has user/verb/namespace/objectRef/status/auditID | Redacted audit record sample |
| Long-running API | Plan for `ResponseStarted` and stage omissions | Audit stage coverage test |
| API access to logs | `pods/log` granted only to authorized individuals/groups | RBAC check + access review |
| Log collector RBAC | Low-privilege agent, restricted host mounts | ServiceAccount/PodSpec inventory |
| Transport/storage | TLS, encryption, backend ACL, tamper evidence when required | Config/audit/access tests |
| Retention | Hot/cold retention suited to incident/compliance needs | Approved schedule and deletion tests |
| Pipeline health | Alerts on ingestion loss, parser errors, queue drops, lag | Dashboard + test alert |
| Correlation | Separates source timestamp/ingest timestamp, Pod UID, and trace ID | Example incident timeline |
| Detection | Logic tests for API RBAC/PSA/Secret events and OOM | Detection-as-code tests |
| CI/CD | Image digest/SBOM/provenance tied to log version | Deployment evidence |
| Runtime incidents | Runbooks linking app→CRI→node→audit, with owners | Incident drill and results |
| Privileged access | No abuse of hostPath/socket to read logs | Admission policy and exception audit |
| Coverage gaps | Inventory of clusters/nodes not emitting logs or with disabled sinks | Gap register, owner, remediation |

**Acceptance Criteria:** Learners must demonstrate at least **four distinct sources** through explanation and three types of lab evidence (app/container stdout, lifecycle/Events, synthetic audit records), know where real access resides, explain why missing data does not mean "no event occurred," and distinguish API audit logs from runtime telemetry.

## 20. Self-Assessment Questions and Case Exercises

### 20.1. Knowledge Questions

**Question 1.** An application writes the JSON line `{"level":"ERROR","request_id":"x"}` to stderr. Is that an application log, a Docker daemon log, or a Kubernetes API audit log?

**Question 2.** A container failed to be created by kubelet due to `FailedCreatePodSandBox`. Should you expect `kubectl logs` for the app to contain a full stack trace?

**Question 3.** In a CRI-formatted log file, does the `stdout F` marker mean the app's HTTP request succeeded?

**Question 4.** What is the difference between `docker logs` and `docker events`?

**Question 5.** In Kubernetes, when is `kubectl logs --previous` used and why might data be missing?

**Question 6.** A Pod has three containers; why shouldn't you use a single app log line to represent the entire Pod?

**Question 7.** Does a `FailedScheduling` Event provide the identity of the user who created the Deployment?

**Question 8.** Kubernetes API audit records `verb=list`, `resource=secrets`, and `responseStatus.code=403`. What is the minimum permissible conclusion?

**Question 9.** A ServiceAccount username appears in API audit logs. Can you conclude the request was executed by a process inside the current Pod?

**Question 10.** How does audit level `Metadata` differ from `RequestResponse`, and why do Secrets require caution?

**Question 11.** Is `auditID` the same kind of ID as an application `trace_id`?

**Question 12.** Does Kubernetes API audit record a full transcript of shell commands after a user runs `kubectl exec`?

**Question 13.** Why do API audit logs and Kubernetes Events have different retention/coverage policies?

**Question 14.** An app log line includes `pod_name`. Is it as trustworthy as the Pod UID provided by the API/kubelet?

**Question 15.** Is container exit code 137 always proof of a kernel OOM-kill?

**Question 16.** A namespace shows zero `kubectl get events` over 24 hours. Does that prove no Pod changes occurred?

**Question 17.** Why might a user with `get pods/log` permission see sensitive data even without `get secrets`?

**Question 18.** Why not enable `RequestResponse` auditing for every resource solely for forensics?

**Question 19.** If the central SIEM receives no logs for 30 minutes, what is the conclusion about attacker activity during that window?

**Question 20.** To investigate a `BackOff` caused by a container crash, which sources should you fetch first?

**Question 21.** Why might a sandboxed runtime like Kata/microVM make it difficult for a host eBPF sensor to see processes inside the guest?

**Question 22.** Does an API audit response status code 201 prove the Pod will be scheduled and run `Ready` by the runtime?

**Question 23.** An app log contains a JWT that expired yesterday; can you assume there is zero risk and skip handling the log store?

**Question 24.** If Node A's clock is 3 seconds ahead of Node B's and the collector backlog is 15 seconds, what must an event-timestamp investigation do?

### 20.2. Suggested Answers

1. **Application log** emitted by the process and captured by container logging via stderr; not Docker daemon diagnostics or API server audit.
2. **No.** The process never started, so you need Pod Events and kubelet/CRI/CNI logs; app stdout/stderr may be empty.
3. **No.** `F` denotes full-record framing in CRI logs, not an app success status.
4. `docker logs` reads stdout/stderr per the logging driver; `docker events` shows daemon lifecycle/actions.
5. When you want logs from the container instance immediately prior to a restart; data may be missing because no restart occurred, log rotation happened, the Pod/node was lost, or due to retention/config.
6. Each container has its own stdout/stderr stream and lifecycle; you must identify the right container name/ID, including init/sidecar containers during investigations.
7. **Not sufficiently.** The Event describes a scheduler decision; API audit/GitOps are needed to trace the actor who created/modified the resource.
8. A specific API request to list Secrets was denied (typically Forbidden); do not conclude the KSA token hasn't been compromised or lacks other permissions.
9. **No.** The token could have been copied and used elsewhere; correlate Pod UID, credential lifecycle, `sourceIPs`, network, audit, and sessions.
10. `Metadata` omits request/response object bodies; `RequestResponse` can contain sensitive bodies, including Secret values/tokens if unrestricted.
11. **No.** `auditID` identifies an API request; `trace_id` links application spans/requests and requires separate correlation.
12. **No.** Audit can record opening/initiating the `exec` subresource, not automatically every command typed afterward.
13. Events have TTLs/aggregation and are emitted by controllers/kubelet; API audit is emitted by the API server per policy/backend with separate scope and retention.
14. **No.** App-reported Pod names can be forged/spoofed; Pod UID from the collector/API is more trustworthy for lifecycle identity.
15. **No.** Exit code 137 indicates the process received `SIGKILL` in many cases; verify Pod terminated reason, OOM/cgroup metrics, and kernel/kubelet evidence.
16. **No.** Event TTL/permissions/aggregation/collector gaps can leave queries empty; check Pod history, GitOps/API audit, and other logs.
17. The app may accidentally print tokens/PII to stdout; log readers see that content even without direct access to the Secrets API.
18. It consumes high storage/performance and can store raw Secrets/PII/authorization payloads; data minimization and role-based access are required.
19. **Unknown.** That is a coverage gap; restore the pipeline, check audit in alternate sources, and document the uncertainty.
20. `kubectl describe pod`/Events, current/`--previous` container logs, terminated state/restart count, kubelet/CRI, and host/cgroup metrics if needed.
21. The guest kernel/VMM has a separate process/kernel boundary; a host sensor may lack syscall/guest-process visibility equivalent to standard Linux containers.
22. **Not yet.** API 201 indicates object creation succeeded; scheduling, image pull, kubelet/runtime, probes, and app startup happen afterward.
23. **Still must be reviewed.** The credential may have been copied while still valid, and logs/archives may have multiple copies; verify expiry, revoke/rotate, and check downstream sessions.
24. Retain both `event_time` and `ingest_time`, note clock skew, use Pod UID/auditID/trace IDs, compare source ordering, and avoid conclusions based solely on timestamps.

### 20.3. Comprehensive Case Exercise

A service `inventory-api` in namespace `production` begins returning many HTTP 503 responses. Within the past 10 minutes:

~~~text
03:14:00  GitOps: new Deployment image digest approved
03:14:03  API audit: user ci-deployer patch deployments -> 200
03:14:08  Kubernetes Event: Scheduled Pod inventory-api-xyz
03:14:12  Container stdout: app started version 2.4
03:14:30  App log: upstream db connection timeout, req-demo-001
03:14:33  Metric: HTTP 503 rate rises
03:17:00  API audit: SA inventory-reader get secrets -> 403
03:18:00  Kubelet Event: BackOff restarting container app
03:18:02  Host journal: no OOM entry available in current query
~~~

Write an incident note answering:

1. Which lines are **application**, **CRI/container**, **Events**, **API audit**, **host**, and **metrics**?
2. What does `API audit ci-deployer patch deployments→200` prove, and what does it not yet prove?
3. Is `inventory-reader get secrets→403` definitely the cause of the 503s? Why or why not?
4. After `BackOff`, which read-only command should be run to inspect previous container logs?
5. Is "no OOM entry" enough to rule out an OOM hypothesis?
6. What data must absolutely never be pasted verbatim into a public ticket?
7. What are the first two actions to reduce impact without relaxing SecurityContext or NetworkPolicy?

**Guided Answer:** GitOps/audit provide deployment context; `Scheduled`/`BackOff` Events represent Kubernetes state; `stdout` is the container stream showing app startup; the timeout is an application log; 503 rate is metrics; the host journal reflects only the scope of the query. API audit 200 does not prove the Pod became Ready or the app is healthy. The 403 is an anomaly requiring separate investigation; there is insufficient causal link to the HTTP 503s. Fetch `kubectl logs -n production POD -c app --previous` per RBAC. Do not rule out OOM if source/retention coverage is incomplete. Keep tokens/headers/PII out of tickets; verify the rollout and app/backend traces, consider rolling back to an **approved application release** if evidence points to a regression, and investigate the SA anomaly separately.

## 21. References

### Kubernetes: Logs, Events, API Audit

- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): stdout/stderr, node logging, CRI, kubelet, rotation, and cluster-level logging.
- [Kubernetes — kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/): `--previous`, `--timestamps`, `--tail`, `--since`, multi-container flags.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy levels, stages, backends, and `RequestResponse` risks.
- [Kubernetes — Audit Event API](https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/): audit events/policy schema, fields, and request stages.
- [Kubernetes — Event API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/): Kubernetes Event objects.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): logs, status, Events, and troubleshooting failures.
- [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/): eviction causes and Node conditions.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod status, container states/restarts, and conditions.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): permissions for `pods/log`, `pods/exec`, Secrets, and other resources.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): avoiding credential exposure via logs/mounts.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): protecting collectors/workloads with restricted security settings.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/): role of the CRI runtime and kubelet.

### Docker, OS, and Observability

- [Docker — Container logs](https://docs.docker.com/engine/logging/): stdout/stderr, logging drivers, retention, and `docker logs` conditions.
- [Docker — docker container logs CLI](https://docs.docker.com/reference/cli/docker/container/logs/): querying container logs per driver.
- [Docker — docker system events CLI](https://docs.docker.com/reference/cli/docker/system/events/): daemon event stream.
- [Docker — View daemon logs](https://docs.docker.com/engine/daemon/logs/): diagnosing the Docker Engine daemon, distinct from application logs.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): timestamp, observed time, severity, body, attributes, and trace correlation.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): field naming and linking services/traces/logs.
- [Linux — systemd journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): reading journals by unit/time window when supported by the node OS.
- [Linux — auditd](https://linux-audit.com/): Linux audit overview; consult OS/vendor documentation for accurate configuration.
- [Falco — Runtime Security](https://falco.org/docs/): example runtime detection system; depends on sensor/container/guest visibility.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): sandbox cluster for hands-on practice.

**Further Learning:** Connect this lesson with *workload identity* (ServiceAccount tokens and audit attribution), *Pod Security* (processes/capabilities/LSM), *container networking* (egress/traces), *secrets* (log redaction), and *incident response* (containment, rotation, forensic preservation). When deploying specific technologies, verify the actual Kubernetes, Docker/CRI, collector, node OS, and cloud audit service versions.

---

**Key Takeaway:** **Application logs** answer "what did the code record"; **container/CRI logs** hold stdout/stderr for the exact container; **runtime/kubelet and host/kernel logs** explain creation, execution, termination, or blocks at the node level; **Kubernetes Events** describe operational progression with a TTL; **Kubernetes API audit** shows which principal requested which API operation and the outcome per audit policy. No single source is the "complete truth." Correlate using Pod UID/container ID, `auditID`, request/trace ID, and timestamps with explicit confidence levels, protect tokens/PII, monitor latency/log loss, and always report evidence gaps before concluding a container incident.
