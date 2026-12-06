# Inspecting Startup Failures, Readiness, and Unready Dependencies

A service can fail to serve users without the process actually crashing: the image launches, logs report "HTTP server listening," yet readiness still fails, so Kubernetes keeps the pod out of ready traffic endpoints. In another case, the application cannot pass configuration loading or database migrations, causing continuous restarts. In yet another, every pod waits on a recovering database or identity provider; each pod restart unleashes a fresh wave of connection attempts that overloads the dependency further.

**Successful startup, readiness to receive work, and actually serving users are three distinct states that must be verified separately.** Investigation must locate the **blocker along the path from process start to readiness and business journeys**, while separating application bugs from dependencies, probes, rollouts, service discovery, and traffic-routing mechanisms. Mass restarts or faking green probes will not solve the root issue and can mask data corruption.

This lesson belongs to the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, building capabilities in detection, impact classification, Incident Command, investigation and mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and drills. Its focus is **inspecting startup failures, readiness, and unready dependencies** across Kubernetes, containers, and supervisor-managed hosts. Commands, timestamps, thresholds, and configurations are learning examples; every production intervention must follow organizational policy and permissions.

> **Principle:** When a workload is unready, ask **which stage it is stuck in, what evidence proves it, and what user impact results**. Broken readiness must not be "fixed" by sending traffic to unqualified pods; a transient dependency fault must not automatically trigger liveness restarts across the entire fleet.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **startup failure, init container blocker, container restart, Running, ContainersReady, Pod Ready, readiness probes, and actual serving capability**.
2. Understand the distinct roles of **startup, liveness, and readiness probes** and how they interact with traffic routing.
3. Investigate config/env vars, secrets, network/DNS, TLS, DB migrations, service discovery, external APIs, and startup dependencies.
4. Collect Kubernetes evidence, current/previous logs, events, EndpointSlices, rollout status, app telemetry, and dependency health without exposing secrets.
5. Form testable hypotheses separating **dependencies strictly required for readiness** from dependencies needed only for secondary features.
6. Select mitigations matching scope and risk with **approval, guardrails, Operator readback, rollback, and stop conditions**.
7. Verify recovery via ready capacity, traffic paths, SLOs, new connections, and business journeys.
8. Practice incident records, canonical scenarios, checklists, and blameless response drills.

## 1. Lifecycle Model: From Deployment to Serving Users Successfully

An application passes through multiple state transitions. No single status column proves the entire system is ready.

| Stage | What Is Happening? | Example Blockers | Evidence to Inspect |
| --- | --- | --- | --- |
| **Scheduled** | Scheduler selects a node and allocates workload resources. | Insufficient CPU/memory, node selectors, taints/tolerations, quotas. | `PodScheduled` condition, scheduling events. |
| **Container prep** | Image pull, volume mounts, Secret/ConfigMap materialization, network sandbox. | `ImagePullBackOff`, `FailedMount`, missing secret/key, storage. | Pod events, container waiting reason. |
| **Init** | Init containers or designed bootstrap steps run. | Init waiting on DB, migration lock, init error. | Init container status, logs, events. |
| **Process start** | Entrypoint runs, loads config and runtime. | Missing env, wrong command/permissions, exception, runtime error. | Current/previous logs, exit code, Last State. |
| **App initialization** | Warmup, cache/schema loading, connection pools, route registration. | DB down, TLS, startup timeout, pool exhaustion. | Startup milestones, spans, dependency errors. |
| **Ready for traffic** | Workload readiness probes/conditions pass. | Health endpoint failing, custom readiness gate unmet. | Pod conditions, probe events, app readiness. |
| **Discovered/routed** | Service, EndpointSlice, mesh, ingress, or LB sees valid backends. | Wrong selector, wrong targetPort, stale EndpointSlice, policy. | Service/EndpointSlice/ingress/mesh metadata. |
| **Business healthy** | Real requests and tasks complete per criteria. | 5xx, latency, bad transactions, queue backlog, auth errors. | SLOs, traces, synthetic transactions, business metrics. |

A **Running** container only tells you the process is running at that moment. A **Ready** pod reflects configured orchestration checks, not that every business flow succeeds. Even a Ready pod may receive zero traffic if Service selectors, networking, or upstream routing are misconfigured.

### Three Separate Questions

- **Can it run?** Did the process and container start without exiting/restarting?
- **Is it ready?** Does the app satisfy its readiness contract and remaining pod conditions?
- **Does it work?** Does real traffic reach the right backend and let users complete tasks without corrupting data?

Separating these three questions prevents closing an incident as "recovered because pods are Running" while customers are still timing out.

## 2. Reading Kubernetes States Accurately

**Pod phase**, **container state**, **Pod conditions**, and Waiting reasons are distinct layers and must never be collapsed into one label.

| Observation | Valid Interpretation | Must Not Assume |
| --- | --- | --- |
| **Pod Pending** | Scheduling/prep incomplete; may be waiting on init/image/volume. | App already ran and crashed. |
| **Pod Running** | Pod bound to a node; main container may be running or restarting. | Every container and app is Ready. |
| **Pod Succeeded** | Relevant containers finished per workload semantics. | A long-running service is serving. |
| **Pod Failed** | Pod terminated unsuccessfully per policy/conditions. | Every failure is a code bug. |
| **`ImagePullBackOff`** | Image pull failed and is backing off. | Process ran and crashed. |
| **`CreateContainerConfigError`** | Container creation config invalid, e.g., missing key/ref. | Readiness endpoint is broken. |
| **`CrashLoopBackOff`** | Container kept terminating; kubelet backs off restarts. | Kubernetes itself is the root cause. |
| **`Init:…`** | Init phase incomplete or failing. | Main app has started. |
| **0/N Ready** | Not enough containers/pods pass readiness. | Definitely a probe issue (could be init, startup, or conditions). |
| **`ContainersReady=True, Ready=False`** | Containers pass readiness while another Pod condition/gate fails. | App health probe is broken. |
| **Deployment `Available=False`/`Progressing=False`** | Controller reports availability/progress gates unmet. | Specifically one pod crashing. |

**`CrashLoopBackOff` is not a standard Pod phase.** It is typically a container `Waiting` state **reason**. Posting a screenshot of "CrashLoopBackOff" without Last State, exit code, and logs does not tell the team why the process died.

### Fields to Correlate per Pod and Container

- **Container State:** Waiting, Running, or Terminated.
- **Last State:** previous termination, reason, exit code, timestamps.
- **Restart Count:** is it climbing, and since when?
- **Ready/Started:** container flags in pod status.
- **Init container statuses:** completed or failed?
- **Pod conditions:** `PodScheduled`, `Initialized`, `ContainersReady`, `Ready`, and readiness gates.
- **Events:** image, mount, probe, scheduling, eviction, network.
- **Revision/node/zone:** concentrated by version or infrastructure?

In a multi-container pod, a failing or unready sidecar blocks pod readiness too. Never inspect only the primary app container's logs.

## 3. Startup, Liveness, and Readiness Probes: Three Different Questions

| Probe Type | Question Answered | Typical Consequence on Failure |
| --- | --- | --- |
| **Startup probe** | Has the app finished initial startup? | Kubelet may restart container past threshold; while startup probe is pending, liveness/readiness for that container stay inactive. |
| **Liveness probe** | Is the process in a state needing restart to recover? | Kubelet may restart the container after configured consecutive failures. |
| **Readiness probe** | Is this instance fit to receive traffic right now? | Container/Pod is marked unready and typically removed from Service endpoints; **does not directly restart container**. |

**Readiness failure is not a crash.** If readiness returns 503 because the database is unavailable, kubelet normally does not kill the container for readiness alone. Conversely, an overly aggressive liveness probe turns a brief dependency slowdown into fleet-wide container restarts.

### Startup Probes and Slow-Starting Applications

A startup probe helps when an app needs a long window for JVM warmup, ML model loading, caches, or schema setup. When configured, it grants a startup budget before liveness and readiness begin checking per Kubernetes behavior. Too long a window hides **genuinely stuck startups**; too short kills containers repeatedly.

### Liveness Should Not Mirror Every Dependency

A liveness endpoint checking DB, cache, broker, and external providers fails whenever any dependency hiccups. When the entire fleet restarts at once:
1. Ready capacity drops;
2. connection pools rebuild from scratch;
3. caches warm up simultaneously;
4. the dependency gets slammed by a connection storm;
5. service recovery drags out.

If the process can wait out dependency hiccups and resume cleanly, **liveness should reflect process health/recoverability**. Traffic-critical dependencies belong in readiness; optional dependencies need degrade/routing policies. This is a design principle, not a demand for identical health endpoints across every service.

### Readiness Should Not Check Without Bounds

A readiness endpoint calling DB, cache, and providers sequentially can time out simply from its own overhead. Polling too frequently adds load onto a struggling dependency. Define a **readiness contract** strong enough to protect traffic yet lightweight, bounded by timeouts, side-effect-free, and aligned to the service's function.

## 4. Readiness Contracts: What Does "Ready Enough" Mean?

A readiness contract must reflect **the workload type and flows served**, rather than blindly returning HTTP 200.

### Dependency Classification for Readiness

| Dependency or Condition | Required for Readiness? | Reasoning |
| --- | --- | --- |
| Router/HTTP stack uninitialized. | Usually yes. | Cannot handle any useful requests yet. |
| Minimal config and permissions invalid. | Yes if unsafe to run. | Do not route traffic to wrong endpoint/identity. |
| Database required for every request. | Often yes, architecture-dependent. | If every request fails, remove instance from traffic—but avoid overly sensitive cascading checks. |
| DB used for writes while read paths survive. | Depends on contract and degrade/routing support. | May require per-traffic-type readiness or degraded mode. |
| Analytics service non-essential to checkout. | Usually no for checkout readiness. | Skip/queue analytics safely when provider fails. |
| Rebuildable cache with fallback. | Often not strictly required. | Provided fallback has headroom and will not overload DB. |
| ML model required before inference. | Usually yes for inference workers. | Ready only once model serves valid predictions. |
| Kafka consumer awaiting partition assignment. | Depends on worker contract. | Do not use an HTTP Service readiness probe to judge background worker health. |
| Incompatible migration still running. | May need to block Ready. | Keep unready if serving would read/write corrupt schema. |
| Downstream provider down across entire region. | Depends on degrade, routing, and blast radius. | Gating the entire fleet can leave the Service with zero endpoints. |

Never assume every dependency is mandatory. A system with 20 dependencies may rely on only two for core requests; classify them by the **business critical path**.

### Safety vs. Convenience Requirements

- **Safety requirement:** block traffic because serving could corrupt or expose data. Usually takes top priority.
- **Functional requirement:** block traffic because core service functions genuinely cannot finish.
- **Performance/warmup:** app can serve slowly at first; balance startup/readiness and capacity.
- **Optional dependency:** degrade cleanly rather than gating liveness/readiness.
- **Background tasks:** track progress and correctness separately from HTTP listener readiness.

Choices depend on SLOs, architecture, feature definitions, and policy. Avoid "fixing readiness by always returning 200" if that sends traffic to instances that cannot safely fulfill requests.

## 5. What Happens When a Pod Is Not Ready?

For a standard Kubernetes Service, controllers reflect Pod conditions in endpoint objects such as **EndpointSlice**. Unready endpoints are generally excluded from ready backends under Service semantics. However, **actual data paths also involve ingress controllers, service meshes, proxies, connection pools, external load balancers, and already-open connections**.

### Layers to Distinguish

1. Does the **container readiness probe** pass?
2. Is **Pod Ready** true, including any custom readiness gates?
3. Does the **Service selector** match the exact pod labels?
4. Does the **EndpointSlice** list expected addresses, ports, and conditions?
5. Have **Service/ingress/mesh/LB** picked up route and health changes?
6. Do **new requests/connections** reach healthy backends?
7. Do **existing sessions/long-lived connections** still stick to old backends?
8. Does the **business response** succeed from the user's perspective?

**Readiness does not instantly sever existing open connections.** Depending on network layers and protocols (HTTP keep-alive, WebSockets, gRPC streaming), active traffic may continue or drain per specific proxy rules. During drains/restarts, coordinate termination grace periods, app shutdown hooks, and routing.

### Two Opposite Scenarios

- **Pod Not Ready, Service has zero endpoints:** Process is Running, yet clients see timeouts/503s or routing errors. Inspect readiness and remaining active backends.
- **Pod Ready, Service selector wrong:** Readiness is green, yet EndpointSlice is empty or selects wrong pods; fix Service/discovery/routing per change policy.

Never blame "broken readiness probe" when the actual fault is a Service selector or gateway health check.

## 6. Classifying Failures Along the Startup Path

| Failure Stage | Signals | Investigation Track |
| --- | --- | --- |
| **Scheduling** | `Pending`, `FailedScheduling`, quota or node constraints. | Platform: capacity, affinity, taints/tolerations, quotas. |
| **Image pull** | `ErrImagePull`/`ImagePullBackOff`. | Registry, image ref, service identity, network. |
| **Secret/ConfigMap/volume** | `CreateContainerConfigError`, `FailedMount`. | Namespace, resource/key refs, CSI, IAM/RBAC, sync status. |
| **Init step** | Init container error/loop/long wait. | Init logs, migration lock, dependency readiness, retries. |
| **Entrypoint/runtime** | Fast container exit, `CrashLoopBackOff`, exitCode. | Command, permissions, executable, code exception, missing env. |
| **Startup probe** | `Startup probe failed`, `Killing`, restarts. | Startup duration, path, port, `failureThreshold`, CPU, dependencies. |
| **Liveness probe** | App runs then gets restarted; `Unhealthy`/`Killing` events. | Health contract, GC, CPU throttling, endpoint timeout. |
| **Readiness probe** | Process Running, `Ready=False`, restartCount flat. | Endpoint, container port, app readiness state, dependencies. |
| **Custom readiness gate** | `ContainersReady=True`, `Pod Ready=False`. | Gate controller/condition and organizational policy. |
| **Service discovery** | Pod Ready yet unrouted. | Labels/selectors, EndpointSlice, port/targetPort, ingress/mesh. |
| **Business readiness** | Probe returns 200 while users still fail. | Auth, DB ops, queues, synthetic transactions, live routing. |

A dashboard message saying "startup failure" may lump together **container failed to create** and **started yet never Ready**. Triage the stage before modifying application code.

## 7. Kubernetes Observation Kit: Gathering Read-Only Evidence

The commands below illustrate reading **state and metadata** in an authorized cluster/namespace. Do not run other commands or touch production blindly from this lesson. Outputs may include internal service names, images, annotations, or config metadata; sanitize before sharing within authority.

### 7.1. Verify Environment and Workloads

~~~bash
kubectl config current-context
kubectl get deployments -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
kubectl get replicasets -n <namespace>
kubectl get service <service-name> -n <namespace>
~~~

Inspect **desired/updated/ready/available**, revisions, pod ages, nodes/zones, and Service selectors. Do not inspect only one pod—check fleet-wide ratios and differences across versions.

### 7.2. Read Pod Status and Events

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

**Warning:** Pod YAML and `describe` can expose env literals or sensitive annotations; never paste verbatim into wide incident channels. Where env/Secret refs must be checked, use proper access and **redact** before sharing; never print secret values.

Focus on:
- **`PodScheduled` / `Initialized` / `ContainersReady` / `Ready`** and readiness gates.
- Init container state/Last State and logs.
- Container Waiting/Running/Terminated, Last State reason, and `restartCount`.
- Events like `FailedScheduling`, `FailedMount`, `BackOff`, `Unhealthy`, `Killing`.
- **Probes** path, port, timing, and event reason for each exact container.
- **Timestamps** for starts, state transitions, and errors.

### 7.3. Collect Logs for the Right Container and Run

~~~bash
# Current container logs.
kubectl logs <pod-name> -n <namespace> -c <container-name> \
  --timestamps --tail=200

# Previous run logs if container restarted and logs remain.
kubectl logs <pod-name> -n <namespace> -c <container-name> \
  --previous --timestamps --tail=200

# Specific init container logs.
kubectl logs <pod-name> -n <namespace> -c <init-container-name> \
  --timestamps --tail=200
~~~

**Previous logs** help when startup exceptions kill containers quickly, though they are unavailable if pods were replaced, logs rotated, or no prior run existed. Use authorized central logging and traces instead.

### 7.4. Inspect Service and EndpointSlices

~~~bash
kubectl describe service <service-name> -n <namespace>
kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name>
kubectl describe endpointslice <endpointslice-name> -n <namespace>
~~~

EndpointSlice contains **addresses, ports, and endpoint conditions** (such as ready/serving/terminating depending on state and version). Interpret alongside Service config, pod termination, and network layers. **Never print URLs containing tokens or auth headers** during client-perspective checks.

### 7.5. Correlate Deployment Rollouts

~~~bash
kubectl describe deployment <deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get pods -n <namespace> -o wide
~~~

Check:
- Which revision each pod belongs to and how the rollout creates new pods.
- Whether ready/available replicas stay at safe capacity during rollout.
- Whether unready new pods block rollout or old pods are prematurely scaled down.
- Whether Deployment shows **`ProgressDeadlineExceeded`**. That indicates the controller missed progress deadlines—**not the root cause**.
- Whether probe/config/namespace/service account/node differs in the failing group.

## 8. Choosing the Right Logs, Metrics, and Tests

When an app is unready, combine **in-process behavior** with **external conditions** instead of just running `curl /health`.

| Evidence Source | Question Answered | Limitations |
| --- | --- | --- |
| App startup logs | Did it pass config load, connect, cache, routes? | May be sampled or miss timestamps; avoid logging secrets. |
| Init container logs | What is migration/init/bootstrap doing? | Main container has not started yet. |
| Startup duration histogram | How long is actual cold start by version/zone? | p99 matters far more than one lucky run. |
| Readiness transition metrics | When did pods flip Not Ready↔Ready? | Does not prove routing or business health. |
| Probe events | Which probe failed, why, and near any restart? | Error string may lump timeout/network/app response. |
| Dependency traces | Is startup waiting on DNS, TLS, DB auth, pool, or query? | Requires trace context; sampling can miss outliers. |
| DNS/network telemetry | Do names resolve cleanly and routes/policies allow traffic? | Does not prove credentials or app semantics. |
| DB/cache/provider health | Is downstream down, slow, rejecting auth, or overloaded? | Overall green dashboard can hide tenant/region failures. |
| Service/EndpointSlice/mesh | Are backends selected and routed accurately? | Existing connections may stay on old routes. |
| Synthetic transactions | Can a user complete critical journeys? | One synthetic check can miss cohorts/tenants and backlog. |

### Safe Startup Milestones Example

~~~text
10:12:08.120Z  startup_phase=config_validation outcome=success
10:12:08.490Z  startup_phase=dependency_dns outcome=success
10:12:09.100Z  startup_phase=database_auth outcome=success
10:12:09.210Z  startup_phase=migration_compatibility outcome=success
10:12:11.940Z  startup_phase=cache_warmup outcome=in_progress
10:12:13.600Z  readiness_state=false reason=warmup_incomplete
10:12:19.500Z  readiness_state=true version=r42
~~~

Never log passwords, connection strings containing credentials, access tokens, session cookies, or user payloads. **Reason codes and phase milestones** usually suffice to pinpoint where startup stalled.

## 9. Misconfigurations, Secrets, and Missing Environment Variables

Startup failures often come from config/schemas or permissions rather than process logic. Release `r42` may expect `DB_HOST`, `DB_USER`, and a secret reference while the manifest injects legacy names.

### Signals to Separate

1. **Missing env key at runtime:** app logs missing required setting and may exit 1; previous logs name the key.
2. **Missing Secret reference:** container fails creation; events report config errors.
3. **Secret exists, app fails to load:** wrong namespace, key, `envFrom` naming, source sync, or reload mechanism.
4. **Invalid credential:** process starts, yet DB/IDP rejects auth and readiness fails.
5. **Unsynchronized rotation:** newer pods load a different version from older pods; new connections fail after old credential revocation.
6. **Trust/TLS failure:** CA bundle, hostname, mTLS identity, expiry, or clock sync error.
7. **Config precedence:** file/env/flags/remote config override each other so the app hits an unexpected endpoint.

### Gathering Evidence Without Leaking Secrets

- Compare **key/reference names**, source config revisions, and app versions.
- Check Kubernetes events, Secret/ConfigMap metadata, and sync controller conditions.
- Ask the IAM/Secrets Owner to check permissions/expiry/version in the authorized store.
- Verify **new connection auth outcomes** without printing credentials.
- Never run commands dumping full environments, Secret YAML/base64, or private keys into incident chat.
- Never disable TLS verify, move Secrets to ConfigMaps, or borrow someone else's credentials to turn dashboards green.

**A Secret existing does not prove the app uses the right version.** Specifically, startup-injected env vars do not auto-refresh on Secret/ConfigMap edits; projected files update after sync delay only if the app reloads them or undergoes controlled restart.

## 10. DNS, Service Discovery, Networking, and TLS Before Readiness

Applications can stall locating dependencies even when those dependencies work elsewhere.

### Failure Modes

| Category | Symptoms | Investigation Direction |
| --- | --- | --- |
| **DNS resolution** | Name resolution failed, `NXDOMAIN`, or timeout. | Hostname, search domain, service/namespace name, DNS health. |
| **Service selector/endpoints** | Pod Ready, yet Service sees no backends. | Selectors/labels, EndpointSlices, readiness, targetPort. |
| **Network route/policy** | Connection timeout, reset, or refused by region. | Routes, NetworkPolicies, firewalls, listener ports, egress identity. |
| **TLS cert/CA** | Handshake failed, unknown CA, expired cert, hostname mismatch. | Expiry, issuer, chain, SNI/trust; never disable verification. |
| **mTLS/service mesh** | Sidecar proxy unready; identity/trust mismatched. | Mesh config, sidecar startup/readiness, policies. |
| **Provider rate limits** | 429/503 when many pods initialize together. | Quotas, concurrency, retry/backoff/jitter, region. |
| **Auth/IAM** | 401/403/`AccessDenied` despite TCP success. | Credential version, audience, role, provider auth logs. |

### Separating Three Connection Errors

- **Connection refused:** IP and route reached the target, yet no matching listener accepted the port or connection was rejected.
- **Connection timeout:** broken route, policy drop, overload, or unresponsive endpoint; not proof of DNS or auth alone.
- **TLS/auth rejection:** connection reached handshake/protocol layer, yet identity/trust/permissions failed.

Never treat "ping succeeded" as proof that HTTP/gRPC/TLS and business flows work; test at the **exact protocol, network vantage point, and authorized path**.

## 11. Database: Ready to Connect Differs from Ready to Use Schema

A database health endpoint returning OK does not guarantee the app has:
- a user/role with right permissions;
- compatible schema and migrations;
- connection-pool headroom;
- required reference/seed data or caches;
- safe transaction isolation and acceptable lock contention;
- ability to execute real queries within SLA.

### Separating Connection Stages

| Stage | Typical Error | Who Must Join |
| --- | --- | --- |
| DNS/connect | Wrong host, timeout, route. | Platform/Network/DBA. |
| TLS/auth | Cert chain, rotated password, expired IAM token. | DBA/IAM/Security. |
| Connection pool | Connections exhausted, long checkout wait. | App TL and DB Owner. |
| Schema compatibility | Missing column/table, app-schema version mismatch. | App Lead, DBA/Data Owner. |
| Migration bootstrap | Lock/migration stalled or failed. | Migration Owner, DBA, TL. |
| First useful query | Query timeout, permissions, locks, corrupt data. | DBA, Service Owner, Business Owner. |

### Caution with Startup Migrations

If every replica runs schema migrations on startup, pods contend on migration locks or block on a failing migration. Some data migrations cannot roll back cleanly. **Never kill a migration, drop locks, or rerun manually** without knowing commit state and getting Data Owner approval. During an incident, separate duties:
- Migration Owner/DBA checks progress, locks, and compatibility.
- App TL defines which stage startup must block until.
- IC coordinates impact options, timelines, and comms.
- Operator mutates production only per runbook/approval.

Getting startup "green" by skipping schema checks can cause corrupt writes. Data safety guardrails outrank green readiness indicators.

## 12. When a Dependency Is Unready: Fail-Fast, Retry, or Degrade?

All three patterns carry pros and risks; no single choice fits every dependency.

### Fail-Fast

The app tries connecting and **exits the process** if the dependency is missing. Reasonable when safe execution is impossible, yet a brief 2-second dependency hiccup can unleash fleet-wide restart storms and connection storms.

### Startup Retries

The app waits and retries within a **bounded time budget** using timeouts, exponential backoff/jitter, and observability. Avoid:
- synchronized retries without jitter;
- init containers hanging forever without alerts/escalation;
- startup deadlines shorter than dependency warmup;
- startup deadlines so long that rollouts hang silently;
- non-idempotent retries creating data side effects.

### Degraded Mode

The app serves partial functionality while an optional dependency is down. Explicitly define **which features stay safe**, business-appropriate HTTP statuses/messages, and degraded-mode metrics. Never degrade by skipping authorization checks, reading/writing wrong data, or blindly retrying payments.

### Decision Matrix

| Dependency | What If It Is Down? | Possible Response |
| --- | --- | --- |
| DB required for all writes. | All write requests fail or risk integrity. | Readiness may go false; throttle traffic and communicate clearly. |
| Cache with fallback while DB has headroom. | Slower yet still functional. | Stay Ready with degraded metrics and rate protection if safe. |
| Non-critical analytics/telemetry. | Should not halt checkout entirely. | Queue/log/skip per design without gating readiness. |
| Payment provider for transaction creation. | Payment cannot run; never fake success. | Degrade UI/flow, show temporary pause, enforce idempotency and business ownership. |
| Feature config service unreachable. | Depends on safe last-known-good support. | Bounded TTL, authenticated source; never reuse expired secrets. |
| Model/asset mandatory for inference. | Cannot produce accurate predictions. | Gate startup/readiness until loaded; monitor SLOs and capacity. |

**Liveness should not kill the entire fleet over a short dependency outage** if processes can recover once it returns. Readiness can block traffic when safety contracts fail, while avoiding gating the whole fleet on optional dependencies.

## 13. Connection Storms and Restart Feedback Loops

~~~mermaid
flowchart TD
    A["DB/cache/provider briefly slow or failing"] --> B["Many apps start simultaneously"]
    B --> C["Concurrent connections, retries, and cache warmups"]
    C --> D["Dependency overloaded further"]
    D --> E["Startup/readiness durations stretch"]
    E --> F{"Probe / lifecycle policy"}
    F -- "Liveness or startup kills" --> G["Container restarts and warms up again"]
    G --> B
    F -- "Readiness fails" --> H["Ready capacity drops; traffic shifts to survivors"]
    H --> I["Healthy replicas overload too"]
    I --> C
    E --> J["IC/TL must throttle, measure, and choose safe mitigation"]
~~~

### How to Break the Feedback Loop

- **Reduce pressure:** cap concurrency/retries, admission control, canary/rolling startup, avoid simultaneous fleet restarts.
- **Classify dependencies:** readiness depends solely on minimum safety conditions.
- **Stabilize startup:** bounded retries, jittered backoff, timeouts, pool caps, avoid mass session creation.
- **Protect capacity:** preserve healthy replicas; check `maxUnavailable`/`maxSurge` and zone/node headroom.
- **Control side effects:** startup/migration/queue retries must be idempotent or reconciled.
- **Watch dependencies:** never swing full traffic back onto a just-recovered dependency without checking headroom.

Adding more pods rarely helps if every pod waits on the same database—it multiplies connection attempts and worsens DB saturation.

## 14. Designing Probes Around Real Startup Behavior

The configuration below illustrates **shape only**, not universal settings for every service.

~~~yaml
# Hypothetical example for a Kubernetes HTTP API.
containers:
  - name: checkout-api
    image: registry.example/checkout:r42
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 36
      timeoutSeconds: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
      successThreshold: 2
~~~

Here, startup gets roughly **36 × 5 seconds** of check budget, with actual wall-clock duration dependent on scheduling and timeouts; never copy these numbers blindly. Readiness `successThreshold` dampens flapping at the cost of slower Ready recovery. Tune in real deployments based on:
- cold-start p50/p95/p99 and warmup across node types;
- normal dependency startup duration;
- traffic and CPU/memory limits;
- replica count and spare capacity margin;
- acceptable time to detect genuinely hung processes;
- endpoint semantics (HTTP/TCP/exec/gRPC per app);
- SLO targets and startup-budget alerts.

### Check Types

- **HTTP GET:** verifies the app returns valid status on configured path/port.
- **TCP socket:** verifies port accepts TCP—**does not prove app-level readiness**.
- **`exec`:** runs a command inside the container; weigh CPU overhead and permissions, and avoid commands with side effects or secret output.
- **gRPC health:** uses gRPC health checking protocol where supported; verify service name and port.

A passing TCP probe because the socket opened before DB connections succeeded **does not mean the API can process checkouts**. An HTTP readiness endpoint hardcoded to return 200 protects nobody.

## 15. Readiness Flapping: Why Ready Oscillates Continuously

**Flapping** is rapid toggling between Ready and Not Ready, causing endpoint churn, temporary capacity drops, load shifts onto survivors, and load-balancer instability.

### Common Causes

- Probes overly sensitive relative to GC pauses, CPU throttling, or busy thread pools.
- Health endpoints calling slow dependencies with timeouts >= probe timeout.
- Flaky dependencies mirrored directly per probe check.
- Periodic cache or connection-pool warmups.
- Unsynchronized readiness state across internal app workers.
- Node network jitter, TLS handshake stalls, or intermittent DNS.
- Unstable sidecars, proxies, or custom readiness gates.

### Diagnosis

1. Plot Ready/Not Ready transitions alongside error rates, CPU, GC, probe failures, and dependency latency.
2. Read **actual events** rather than one point-in-time pod snapshot.
3. Separate probe-driven Not Ready from custom readiness gates or sidecars.
4. Track endpoints and traffic over time; do not assume connections drop instantly.
5. Inspect probe intervals, success/failure thresholds, `initialDelaySeconds`, and `startupProbe`.
6. Evaluate contract/threshold changes **with measured data**, approval, and guardrails—never relax all probes just to "turn red green."

### When Should a Pod Stay Not Ready?

If serving requests could corrupt data or return fake success because a core dependency is unsafe, staying Not Ready is the **right protection**, despite capacity loss. The IC must use other controls to mitigate user impact without breaking safety gates.

## 16. Stalled Rollouts: Distinguishing Causes from Effects

A Deployment can stall because new pods fail readiness while old pods keep serving. **`ProgressDeadlineExceeded`** signals that the rollout failed to progress within its deadline—it does not reveal whether code, probes, images, IAM, or dependencies caused it.

### Facts to Collect

- Desired/current/updated/ready/available replicas per revision.
- Rollout history, image/config revisions, and Pod start times.
- Readiness state by version, node/zone, and container.
- `Progressing`/`Available` conditions and events.
- Strategy settings like **`maxSurge`, `maxUnavailable`, `minReadySeconds`**, and PodDisruptionBudgets.
- Whether remaining old replicas have enough capacity and risk if replaced.
- Whether database or event schemas remain compatible with the old version on pause/rollback.

### Risks of Wrong Actions

- **Pausing rollout** holds current proportions without making broken pods Ready.
- **Rolling back** can fail against new schemas or rotated credentials.
- **Scaling up more pods** can amplify startup storms or DB saturation.
- **Deleting all old pods** before new ones are Ready drops Service endpoints to zero.
- **Lowering readiness thresholds arbitrarily** routes traffic to unsafe new pods.

For high-SEV incidents, the IC actively preserves healthy capacity and clarifies **safety conditions for each option** before the Operator acts.

## 17. Incident Command Organization for Startup/Readiness Incidents

During an incident, many engineers may inspect the same pods simultaneously. Without role assignment, everyone stares at the same logs while nobody checks whether **the Service has endpoints** or **user transactions succeed**.

| Role | Core Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Confirm impact/SEV, objectives, priorities, owners, escalations, checkpoints, Comms schedule. |
| **Technical Lead (TL)** | Integrate app/platform/dependency evidence, form hypotheses, compare mitigations, propose guardrails. |
| **Application Lead** | Startup milestones, config validation, readiness contract, startup logs, feature/version diffs, code paths. |
| **Platform/SRE Lead** | Pod/container conditions, events, probes, init, scheduling, resources, Deployment/EndpointSlice/Service. |
| **DB/Dependency Owner** | DB auth/schema, migrations, connection pools, service discovery, dependency health, quotas. |
| **IAM/Security Owner** | Secrets, identities, TLS, permissions, credential exposure or trust risks. |
| **Operator** | Preflight targets/approvals, execute audited changes, monitor results, trigger stops. |
| **Service Owner / Business Verifier** | User flows, queues, transaction correctness, backlog, recovery verification criteria. |
| **Communications Lead** | Verified content, user status, update cadence on approved channels. |
| **Scribe/Timekeeper** | Timeline, evidence links, decisions, hypotheses, blockers, task owners, checkpoints. |

**Coordination is not approval authority.** The IC can ask for options, yet cannot unilaterally authorize database rollbacks, disabling TLS verification, or applying Secrets without approval. SMEs assess conditions; Operators execute strictly within permitted scope.

### First-5-Minutes Assignment Template

~~~text
INC-105 | 10:08 ICT
Impact: checkout 5xx rising, new Deployment 0/3 Ready in region-a.
IC: A, provisional SEV-2 per policy; goal is preserving checkout + data.
App Lead B: determine last startup milestone and schema compatibility.
Platform C: Pod conditions, events, init status, EndpointSlice, rollout.
DBA D: DB/connectivity, migration locks, and schema version.
Operator E: zero changes before decision/approval.
Business F: synthetic checkout, pending payments, queue backlog.
Comms G: first update at 10:15 ICT using verified facts only.
Scribe H: timeline/owners; technical checkpoint 10:12 ICT.
~~~

Every "what is happening" must pair with **"who owns it, when they report back, and what evidence source they use."** Never leave a vague task like "check readiness" without an owner or deadline.

## 18. 12-Step Triage Runbook with Decision Points

This is a reasoning framework, not a rigid timer for every SEV tier.

1. **Verify impact:** SLOs, customer flows, Ready/desired, regions, versions, backlog, data risk.
2. **Classify failure layer:** Pending/image/mount/init/process exit/startup probe/readiness/Service routing/business.
3. **Lock owners and snapshots:** never roll out/restart/delete pods before saving status/events/logs.
4. **Inspect Pod conditions:** `PodScheduled`, `Initialized`, `ContainersReady`, `Ready`; check every container/sidecar and readiness gate.
5. **Read container State/Last State:** exit reason, `restartCount`, timestamps; do not confuse readiness with crash.
6. **Read the right logs:** current logs, previous logs, init logs, startup milestones/traces.
7. **Correlate probes:** which failed, events, paths, ports, timeouts, thresholds, actual startup times.
8. **Check source/config/secrets:** key names, references, schemas, scope, permissions, versions—never print secrets.
9. **Check dependencies:** DNS, network, TLS, auth, connection pools, DB/schema, provider health, rate limits.
10. **Check routing:** Service selectors, EndpointSlices, mesh/gateway, actual client path.
11. **Propose mitigation:** risks, blast radius, authority, rollback/fallback, guardrails, checkpoints.
12. **Verify recovery:** adequate capacity, stable startup/reload, valid endpoints, SLOs/business passing, backlog owned.

### Recording Hypotheses to Avoid Anchoring on One Wrong Guess

~~~text
Hypothesis H1: startup probe is shorter than actual cold start.
Supporting: logs show warmup ~150 s; kubelet kills near 120 s.
Counter-evidence to check: did any pod crash with an exception before the probe deadline?
Test: compare events, startup duration histograms, and CPU quotas.
Owner: Platform + App Lead. Checkpoint 10:20.
Risk if wrong: lengthening startup may mask a deadlock and drag out rollouts.

Hypothesis H2: DB migration lock is held on r42.
Supporting: init logs paused at "waiting migration lock".
Counter-evidence: DBA reports migration completed and lock released.
Test: inspect migration table/lock state within DBA authority.
Owner: DBA. Checkpoint 10:20.
~~~

An incident often contains **multiple simultaneous failure modes**. For instance, init waited on DB while the app's startup probe was also too short once DB returned; fixing one layer alone may not restore service.

## 19. Mitigation Matrix by Failure Point

| Failure Layer | Option to Evaluate | Risks and Conditions |
| --- | --- | --- |
| Scheduling lacks capacity. | Platform adjusts capacity, quotas, or valid placement. | Avoid pushing workloads onto overloaded nodes/zones; requires approval. |
| Image/config fails container creation. | Fix image ref, registry permissions, or resource/key refs cleanly. | Avoid manual plaintext secret hacks bypassing pipelines. |
| Init fails on migration. | DBA verifies progress/state, compatibility plan, single migration owner. | Never kill locks or replay migrations that corrupt data. |
| Legitimate long cold/warmup startup. | Tune `startupProbe` budget and resource headroom. | Avoid hiding deadlocks; canary and alert on budget overruns. |
| Liveness penalizes transient dependency dip. | Fix liveness contract; move dependency checks to readiness/degrade. | Preserve detection of truly hung processes. |
| Readiness stays false on optional dependency. | Reclassify dependencies; deploy designed degraded mode. | Never return 200 if serving would corrupt data. |
| DB/auth/TLS unready. | Coordinate owner to fix source fault, cap retries, restore connections. | Never drop TLS/authorization; credential rotation needs approval. |
| Service selector/`targetPort` mismatch. | Update routing metadata via change plan. | Avoid targeting wrong Deployment or misrouting traffic. |
| Mesh/ingress not routing despite Pod Ready. | Inspect proxy/gateway state and config propagation. | Existing sessions, new connections, service-wide blast radius. |
| New rollout stalled while old version healthy. | Keep healthy revision, pause rollout or roll back if safe. | Image rollback cannot undo revoked Secrets or incompatible schemas. |
| Restart storm overloading dependencies. | Pace startup, bound concurrency/backoff/jitter, protect healthy capacity. | Avoid autoscaling or mass restarts causing thundering herds. |
| Cause unclear. | Gather evidence, bound blast radius, escalate to SMEs. | Never delete pods or change multiple variables simultaneously to guess. |

### Some Actions Are Strictly Temporary

Restarting clears a hung process state, yet if the dependency stays down, the app re-enters waiting or crash loops. Pausing rollout preserves old replicas without fixing a missing Secret. Raising timeouts stops false probe kills while delaying real fault detection. **Every temporary mitigation needs a re-evaluation trigger and an owner fixing root cause.**

## 20. Emergency Changes: Approval, Scope, and Operator Readback

Changing **probes, env/Secret references, Service selectors, rollout pause/rollback, scaling, endpoints, migrations, or bulk restarts** can impact production. Execute only via a matching pre-approved runbook or approved emergency change.

### Pre-Change Checklist

- **User goal:** reduce timeouts, preserve transaction accuracy, or restore capacity?
- **Evidence:** Pod conditions, events, startup logs, dependency metrics, error rates/queue lag.
- **Unknowns:** root cause, migration state, credential/version state, open sessions.
- **Target:** cluster, namespace, Deployment, container, port/path, version, region/zone.
- **Blast radius:** affected pods/cohorts, traffic, data, and dependencies.
- **Data risks:** schema, idempotency, in-flight tasks, pending transactions.
- **Authority:** TL proposes, risk-appropriate approver decides, Operator executes within authority.
- **Rollback/fallback:** truly reversible? DB migrations and revoked secrets often are not.
- **Guardrails:** errors/p99, Ready capacity, endpoints/routing, auth/DB, business success.
- **Checkpoint:** when to halt and measure; who updates IC/Comms.

### Readback Template with Confirmation Loop

~~~text
IC: Goal is keeping checkout running without recording bad orders.
TL: I propose adjusting startup probe on r42 in 1 canary because
    measured cold start exceeds the configured window.
DBA: Migration completed; no signs of lingering locks.
Change Approver: CH-105 approved strictly for 1 canary in region A, not region B.
Operator: I confirm prod-a / payments / checkout-api / r42,
          modifying only startup probe per CH-105; liveness/readiness untouched.
          I will verify Ready, SLOs, dependency load, and transaction success;
          if startup still stalls, I will halt expansion and notify IC.
Scribe: Logged decision, scope, approver, start time, and checkpoint.
~~~

### State-Mutating Command Examples — Do Not Run Blindly from the Lesson

~~~bash
# The commands below are production CHANGES, not read-only steps.
kubectl rollout pause deployment/<deployment-name> -n <namespace>
kubectl rollout undo deployment/<deployment-name> -n <namespace>
kubectl scale deployment/<deployment-name> --replicas=<count> -n <namespace>
~~~

Note: `pause` does not heal failing pods; `undo` can be unsafe after schema/Secret rotation; `scale` can trigger connection storms. Verify context and approvals before running.

## 21. Outside Kubernetes: systemd, VMs, and Load Balancers

On VMs or bare metal, an **active process** still does not mean the app is ready for traffic. Process supervisors, init scripts, deploy agents, and external LB health checks are separate layers.

### Linux/systemd Observation Examples

~~~bash
# Run only on authorized hosts and services.
systemctl status <service-name> --no-pager
systemctl show <service-name> -p ActiveState -p SubState \
  -p ExecMainStatus -p Restart -p NRestarts
systemctl list-dependencies <service-name> --no-pager
journalctl -u <service-name> --since "2026-12-01 10:00:00" \
  --until "2026-12-01 11:00:00" --no-pager
~~~

Depending on unit type (`simple`, `notify`, etc.), systemd **`active`** may reflect process launch rather than application readiness; never equate `active` with SLO health. Check:
- application startup milestones and listening ports;
- env/credential references within authority;
- dependent services, network mounts, and DNS/TLS;
- local/remote health, LB target health, and live traffic routing;
- latency, errors, and real synthetic transactions;
- coredump/log sensitivity—never push raw dumps to broad channels.

### VM Restarts Also Risk Dependency Storms

When multiple VM services auto-restart after a DB outage, they all rebuild connection pools at once. Pace retries/backoff, startup rates, and capacity just like containers; VMs carry the exact same **synchronized-startup** risk.

## 22. Measuring Startup and Readiness with the Right Metrics

A strong dashboard distinguishes **"cannot start"** from **"started yet unqualified"** and tracks user impact.

| Metric / Observation | Purpose | Pitfalls |
| --- | --- | --- |
| **Startup duration** by version/region | Spot slow cold starts and warmups. | Averages hide p99; dying processes may exit before emitting metrics. |
| **Time from container start to Ready** | Measure real pod startup wall time. | Affected by readiness gates and controller delays. |
| **Ready / desired / available replicas** | Usable serving capacity. | Desired != Available; Ready != business success. |
| **Probe failures by type/reason** | Separate startup/liveness/readiness. | `Unhealthy` label hides internal error reason. |
| **Restart count / Last State reason** | Spot process terminations and loops. | Readiness failures usually do not raise restart count. |
| **Dependency connection/auth/latency** | Identify DB/API/TLS/IAM blockers. | Global dashboards hide per-cohort/region failures. |
| **Migration status / lock age** | Startup awaiting schema/migration. | Do not assume a migration is hung without checking progress. |
| **EndpointSlice backend count** | Confirm Service has valid backends. | Ingress/mesh adds separate routing layers. |
| **External LB / mesh health** | Has gateway registered healthy backends? | Existing sessions and config sync lag behind. |
| **HTTP/gRPC errors, p95/p99, RPS** | User-facing impact. | Low traffic can make error rates look misleadingly fine. |
| **Queue lag / job completion** | Background job and backlog impact. | Ready API does not guarantee healthy workers. |
| **Synthetic / business success** | Core flows work and data is right. | One synthetic test may miss specific tenants/cohorts. |

### Two Time Definitions Not to Mix

- **Startup latency:** time from process/container start until the app passes its readiness contract.
- **Recovery time:** time from incident impact onset until users and business flows meet recovery criteria.

Fast startup does not guarantee low MTTR if routing or DB fails; slow startup may be tolerable if spare capacity shields users from errors.

## 23. Five-Layer Recovery Verification Criteria

Recovery requires **timestamped, sourced evidence**, not one responder seeing a momentarily green chart.

1. **Container/process:** init succeeded, no abnormal exit loops, valid startup milestones.
2. **Pod/Deployment:** Ready/Available sufficient, rollout meets target, no recurring probe failures or significant readiness flapping.
3. **Service/routing:** Service selects valid backends, EndpointSlice/mesh/ingress/LB route new traffic accurately, existing sessions handled safely.
4. **Dependencies and SLOs:** DB/auth/TLS/queues healthy; latency, errors, throughput, and headroom pass under representative load.
5. **Business correctness:** synthetic/real user journeys pass, transactions/queues/batches consistent, pending work has owners.

### Table Against Premature Conclusions

| Observation | What You Can Claim | What You Cannot Claim Yet |
| --- | --- | --- |
| Image pull succeeded. | Container image can be fetched. | Process started or app Ready. |
| Log "server listening." | Socket listener opened. | DB/schema/auth and business requests work. |
| Pod Running. | Container/process started. | Pod Ready and traffic routed. |
| Pod Ready. | Readiness conditions currently pass. | Service selector/mesh routes right or transactions finish. |
| EndpointSlice lists Ready backends. | Controller sees servable backends. | Clients route through the right gateway and SLOs hold. |
| HTTP `/health` returns 200. | Health endpoint responded OK. | Checkout/payment/data paths are error-free. |
| Request success climbs post-change. | Impact shows signs of improvement. | Backlog cleared and peak load won't regress. |
| Rollout tool says complete. | Orchestrator finished its steps. | Root cause fixed and business recovered. |

### Observation Window Must Match the Failure Trigger

- Cold start fails only on empty cache: observe **a real cold start**, not only long-lived pods.
- Dependency fails on token refresh: owner tests refresh when rotation/TTL window hits.
- Migration race at startup: confirm concurrency safety across the next deploy.
- Readiness flapping at traffic peak: measure under representative peak load, not quiet hours.
- Hourly/scheduled credential consumers: do not declare full system recovery before the job runs; assign an owner/test window.
- Stateful message consumers: verify ack/replay/idempotency before closing.

## 24. Scenario 1: Startup Probe Kills a Slow-Starting App

*All scenarios below are hypothetical learning exercises, not production runbooks or universal thresholds.*

### Context

A Java API loads a classification model and caches before serving requests. After `r42`, cold start increases from ~50s to **140–170s**. The startup probe only allows ~90s. Pods repeatedly restart before warmup finishes; Deployment shows zero `r42` Ready replicas while `r41` serves partial traffic.

### Evidence to Collect

- Pod Last State, exit reason, events **`Startup probe failed` / `Killing`**.
- Startup milestones showing warmup was progressing before early termination.
- `r41`/`r42` cold-start distributions by node, cache, and CPU throttling.
- Readiness/liveness not yet active because startup never passed.
- Healthy `r41` count, SLOs, and capacity while rollout is paused.

### Coordination Timeline

| Time ICT | Event | Sensible Action |
| --- | --- | --- |
| **10:02** | `r42` rollout begins; new pods fail Ready. | Record deploy mark, owner, and available capacity. |
| **10:06** | Startup failure events; processes killed mid-warmup. | Pull logs; separate code exceptions from probe kills. |
| **10:10** | Measured cold-start p99 exceeds probe window. | TL hypothesizes tight probe; checks CPU/memory first. |
| **10:13** | App Lead confirms no risky data migrations. | Evaluate adjusting startup budget with guardrails. |
| **10:16** | Approver authorizes scoped `startupProbe` canary. | Operator reads back single replica in region A. |
| **10:20** | Canary finishes warmup and turns Ready; synthetic passes. | Check capacity, latency, real load before expanding. |
| **10:28** | New replicas steady, SLOs met, no abnormal restarts. | Monitor per policy; track cold-start optimization action. |

**Do not** blindly stretch `startupProbe` forever: if startup actually deadlocked, stretching the deadline prolongs incidents. Pair it with progress markers, sensible hard timeouts, and warmup-overrun alerts.

## 25. Scenario 2: Readiness Coupled to a Temporarily Slow Database

### Context

A checkout API stores orders in a database. During a brief DB hiccup, every pod's readiness endpoint runs a synchronous DB query. All pods flip Not Ready, leaving the Service with zero endpoints even though processes are Running. Existing pods keep hammering the overloaded DB with health checks.

### Questions to Answer

1. Is the DB completely down or just slow/connection-pool exhausted?
2. Under traffic, can the app **serve partial reads**, or will every checkout fail?
3. How often does readiness query the DB, and does it enforce timeouts and caching?
4. Do probes themselves add heavy query load to the struggling DB?
5. Is liveness also DB-coupled and restarting the entire fleet?
6. Is there another healthy canary/region or a valid degraded mode?

### Options to Evaluate

- Coordinate DBA to restore DB connectivity/headroom instead of restarting apps.
- Reduce probe/query load, use jittered backoff retries, keep app processes alive if recoverable.
- If contract allows, switch to degraded mode where readiness checks only safe capabilities.
- If serving traffic risks corrupt data or guaranteed failure, **staying Not Ready** may be right; IC communicates the outage and prioritizes the dependency.
- Once DB recovers, verify zero connection storms, healthy pool warmup, and real payment flows.

**Never force readiness to return 200 just to keep endpoints**, especially when DB transaction safety is unverified. Equally, never wire transient DB checks into liveness to trigger restart cascades.

## 26. Scenario 3: Init Container Stuck Waiting on Migration Lock

### Context

`r42` requires a schema migration. Every pod has an init container waiting for the migration table lock to clear. One migration runs slowly; new pods hang in `Init` state while main containers stay unstarted. An engineer suggests deleting the lock table row to "unblock the rollout."

### Proper Handling

1. **App/Platform:** inspect init status/logs; do not debug main-container readiness when it has not started.
2. **DBA/Migration Owner:** verify active migration progress, lock holder, transaction status, modified data, and rollback semantics.
3. **TL:** check whether `r41` and `r42` remain compatible with the transitional schema; consider keeping old replicas.
4. **IC:** coordinate impact, checkpoints, approvals, and specialist tracks.
5. **Operator:** never delete locks, drop columns, or rerun migrations without valid authorization and a data plan.
6. **Business Owner:** inspect transactions processed during mixed-version windows.

If the migration cannot finish yet, pausing the rollout preserves old capacity subject to backward compatibility. **Migration locks are safety guards**; bypassing them can launch concurrent migrations and corrupt data.

## 27. Scenario 4: Pod Ready Yet Service Has Zero Endpoints

### Context

`r42` Deployment creates pods labeled **`app=checkout-v2`**, while the Kubernetes Service still selects **`app=checkout`**. `r42` pods are Running/Ready and Deployment shows full replicas; customers still get errors because the Service selects zero matching pods once `r41` pods terminate.

### Facts

- Pod conditions confirm `r42` is Ready.
- Service selector and pod labels mismatch.
- Service EndpointSlice lists zero valid backends.
- Synthetic requests through the Service fail even if safe direct pod checks pass.
- Error rate jumped right as `r41` pods were replaced.

### Coordination Workflow

1. App TL separates app startup from routing.
2. Platform checks labels/selectors, targetPort, revisions, and mesh/ingress.
3. IC evaluates preserving `r41` or updating the selector within approved scope.
4. Operator reads back **Service name, namespace, selector, and expected backends** to avoid touching another region's Service.
5. Verify new requests through the real client path, Ready capacity, and business success.

**Pod Ready is necessary in many architectures, never sufficient for successful routing.**

## 28. Scenario 5: Secret Rotation While Old App Holds Active Sessions

### Context

The identity provider activates a new token signing key or DB credential. Pods with previously injected env vars hold the old credential; open connections/sessions continue working while **new connections and token refreshes** start returning 401/403. Pods report Ready because the health endpoint only checks the HTTP listener.

### Separating Failure Stages

| Layer | Evidence to Inspect | What Remains Unproven |
| --- | --- | --- |
| Secret source | New version active, audit metadata. | Pods loaded that version. |
| Sync/materialization | Controller healthy, resource refs valid. | Processes reloaded env/credential. |
| App startup | New pods start and pass config validation. | Provider accepts credential. |
| New connection | Auth attempts and TLS outcomes per pod/version. | Old sessions/cron workers switched. |
| Business request | Synthetic login/checkout and SLOs. | Backlog transactions completed. |

### Mitigation

- Engage IAM/Secret Owner and provider to check overlap/revocation and permissions.
- Never print Secret values, base64 data, or `printenv` outputs.
- If controlled restart/rollout is needed to pick up env changes, run an **approved canary with sufficient capacity**.
- Do not blindly roll back images onto already-revoked credentials.
- Verify new sessions, token refreshes, batch workers, and idempotency on transaction retries.

**A Ready pod using an old session does not guarantee tomorrow's token refresh will succeed.** Observation windows must match credential lifecycles or include authorized tests.

## 29. Scenario 6: Service Mesh Sidecar Unready

An application returns health 200 on its internal port, yet its sidecar proxy is still receiving config/trust from the control plane. Pod readiness or mesh traffic fails. Running `curl` inside the app container behaves differently from client traffic via Service/ingress.

### Separate Three Sources

- **App:** ports, startup milestones, core readiness.
- **Sidecar/proxy:** state, certs/trust, config distribution, proxy listeners/endpoints, readiness.
- **Traffic path:** Service, EndpointSlice, ingress/gateway, network policies, existing sessions.

### Actions

1. Collect pod/container conditions, events, and authorized mesh status metadata.
2. Compare Pod Ready, proxy Ready, EndpointSlices, and client-path requests.
3. Engage mesh/platform owners if control plane or mTLS fails.
4. Never bypass TLS/mTLS or strip sidecars just to test production quickly.
5. Intervene within change scope, then verify new connections and live traffic.

**Do not alter app readiness** when the app is ready while the proxy/mesh layer is blocked—fix the routing/identity layer.

## 30. Scenario 7: Readiness Flapping Under CPU Throttling

After lowering CPU limits, a Java API experiences longer warmups and GC pauses. Because the readiness endpoint shares a thread pool with request handlers, it times out intermittently, flipping Pod Ready back and forth while liveness occasionally fails and restarts pods.

### Symptoms

- CPU throttling climbed right after the resource change.
- Readiness failures and p99 latency share the same timestamps.
- Logs lack fatal startup exceptions.
- Pods turn Ready at low traffic and Not Ready under peak load.
- Liveness failures restart recoverable apps.

### Investigation Tracks

1. Platform compares CPU requests/limits, throttling, node load, and revisions.
2. App TL checks GC, thread pools, health endpoints, and blocked work.
3. IC weighs user impact, capacity, and preserving healthy capacity.
4. Change Owner evaluates restoring resource limits or decoupling probe pools with approval/guardrails.
5. Verify under **representative peak traffic**, not one quiet probe check.

Do not label this a "readiness bug" solely from HTTP probe timeouts when CPU starvation is the driver; equally, do not remove liveness and lose true deadlock detection.

## 31. Sample Incident Record and Decision Log

~~~yaml
# Hypothetical example; store zero Secret values or customer PII.
incident_id: "INC-2026-105"
chapter: "Application Incidents"
lesson: "Inspecting Startup Failures, Readiness, and Unready Dependencies"
service: "checkout-api"
severity: "Provisional SEV-2 per policy"
state: "investigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T10:08:00+07:00"
incident_commander: "A"
technical_lead: "B"
platform_lead: "C"
database_owner: "D"
operator: "E"
communications_lead: "G"
business_verifier: "F"
impact:
  - "Checkout 5xx rising in region A post r42 rollout"
  - "New Deployment 0/3 Ready; r41 holds limited capacity"
observations:
  - "r42 pods Running; readiness false, restartCount=0"
  - "Last startup milestone: waiting_for_database"
  - "DB connection checkout p99 climbed starting 10:04 ICT"
  - "EndpointSlice currently lists 1 Ready r41 backend"
hypotheses:
  - "DB pool saturation blocking r42 readiness; verifying"
  - "r42 startup config altered timeout; not yet ruled out"
unknowns:
  - "Final state of timed-out checkouts"
  - "Whether any migration incompatibility exists"
actions:
  - "B: compare startup milestones and config revision; checkpoint 10:12"
  - "C: Pod events/probes/endpoints; checkpoint 10:12"
  - "D: DB pool/locks/schema; checkpoint 10:15"
  - "F: synthetic checkout and pending transactions; checkpoint 10:20"
decision:
  id: "DEC-105"
  proposal: "Hold rollout and evaluate scoped DB pressure mitigation"
  approval_state: "PENDING per emergency change policy"
  guardrails:
    - "Do not manually delete migration locks or alter database"
    - "Do not relax readiness if writes could corrupt data"
    - "Monitor Ready capacity, DB latency, and transaction success"
next_technical_checkpoint: "2026-12-01T10:12:00+07:00"
next_stakeholder_update: "2026-12-01T10:15:00+07:00"
evidence:
  - "pod/events [restricted link]"
  - "startup traces [restricted link]"
  - "DB metrics [restricted link]"
  - "change record [restricted link]"
~~~

**`approval_state=PENDING`** means the action still awaits authorization before execution. Once approved and started, append a new event with time/scope/outcome rather than rewriting history.

### Timeline Separating Information Sources

| Time ICT | Type | Content | Source/Owner |
| --- | --- | --- | --- |
| **10:03** | Change | `r42` starts rolling out in region A. | Deployment history. |
| **10:05** | Observation | `r42` Running yet `Ready=False`; `r41` serves traffic. | Pod conditions, Service endpoints. |
| **10:07** | Evidence | Startup waiting on DB pool; zero container restarts. | App milestones/traces. |
| **10:09** | Hypothesis | High connection-pool wait prevents readiness. | App TL + DB telemetry. |
| **10:12** | Counter-evidence | DB Owner confirms migration is not holding locks. | DBA. |
| **10:14** | Proposal | Relieve connection pressure and hold healthy revision. | TL decision brief. |
| **10:17** | Approval | Approver signs off scoped action and guardrails. | Change ticket. |
| **10:20** | Action | Operator executes change with readback. | Audit log. |
| **10:27** | Outcome | `r42` Ready improves, errors drop; backlog remains. | Platform/Service Owner. |
| **10:40** | Verification | New flows pass DoD; backlog assigned owner. | Business/Support. |

## 32. Communicating Startup/Readiness Status

Communications should describe **service usability**, not merely "pod unready," for customer-facing updates. Comms publishes only facts verified by the IC/TL/Service Owner.

### Initial Notification

~~~text
[INC-105] 10:10 ICT — Investigating
Some checkout requests in region A are experiencing slow responses or failures.
The response team is verifying service readiness and connectivity to
dependent systems while evaluating safe mitigation options.
No reliable recovery ETA is available yet.
Next update: 10:25 ICT, or earlier if significant changes occur.
~~~

### Post-Mitigation Showing Improvement

~~~text
[INC-105] 10:30 ICT — Recovering
A controlled mitigation has been deployed.
Serving capacity and request success rates are improving; we continue
monitoring stability and checking earlier delayed transactions.
We have not yet confirmed all backlogged transactions are complete.
Next update: 10:45 ICT.
~~~

### Internal Technical Update

~~~text
10:32 ICT | checkout-api region-a: 3/3 r42 now Ready post-mitigation.
Verified: startup phase database_connection passed, Service has valid
endpoints, and new synthetic checkout requests succeed.
Unverified: hourly job and some pending transactions.
Change: CH-105 executed within approved scope; monitoring.
DB Owner D checking pools/locks; Business F reconciling backlog.
IC A | TL B | Comms G | technical checkpoint 10:40 ICT.
~~~

Never blame the database merely because the app awaits connections; inspect host, IAM, connection pools, and schema. **Update times are not recovery ETAs.** Coordinate Data/Security/Privacy/Legal per policy when data/security risks arise.

## 33. Field Response Checklist

### Impact and Classification

- [ ] Assigned IC, TL, App Lead, Platform, Dependency/DB, Operator, Comms, and Business Owner as needed.
- [ ] Measured user impact, 5xx/timeouts, p95/p99, Ready/desired, and queues.
- [ ] Identified exact namespace, revision, pod/container, region, and change timestamps.
- [ ] Separated Pending/image/mount/init/process crash/startup probe/readiness/routing.
- [ ] Avoided equating Running, Ready, or rollout complete with recovered.

### Evidence Collection

- [ ] Inspected Pod conditions, container State/Last State, `restartCount`, and init containers.
- [ ] Collected current/previous logs, init logs, events, and startup milestones.
- [ ] Identified failed probe type, timing config, path, port, and sourced reason.
- [ ] Inspected Service selectors/EndpointSlices and mesh/ingress paths if applicable.
- [ ] Separated DNS, TLS, auth, pools, migrations, quotas, and provider health.
- [ ] Compared config/secret references/versions without printing sensitive values.
- [ ] Documented hypotheses, counter-evidence, owners, and checkpoints.

### Mitigation and Authority

- [ ] Defined objective, scope, blast radius, data risks, fallback, and guardrails.
- [ ] App/DB Owner confirmed compatibility before rollback/migration actions.
- [ ] Obtained authorized approver sign-off or verified a pre-approved runbook truly applies.
- [ ] Operator read back exact context, workload, version, region, and change.
- [ ] Avoided bulk pod deletion, deleting migration locks, or unauthorized probe disabling.
- [ ] Evaluated retry/concurrency controls to prevent connection storms.
- [ ] Comms has update times and verified facts.

### Recovery and Postmortem

- [ ] Init/startup passing with no abnormal restarts or probe failures.
- [ ] Ready/Available capacity adequate and EndpointSlices/routing accurate.
- [ ] Dependencies, latency/errors/throughput, and node/resource headroom healthy.
- [ ] Synthetic/real requests, transactions, queues, crons, and worker DoDs verified.
- [ ] Backlog items/transactions have owners and duplicate-prevention plans.
- [ ] Timeline, decision log, and communications reflect true state.
- [ ] Postmortem actions have owners, deadlines, and retest criteria.

## 34. Common Pitfalls

| Anti-Pattern | Consequence | Better Practice |
| --- | --- | --- |
| Treating Pod Running as ready. | Misses readiness/routing/business failures. | Verify conditions, EndpointSlices, and SLOs. |
| Immediately restarting Not Ready pods. | Triggers restart storm, wipes logs, loses capacity. | Identify init/probe/dependency/config layer first. |
| Hardcoding readiness to return 200. | Routes requests to unsafe app instances. | Enforce true readiness contracts and safe degraded modes. |
| Wiring every dependency into liveness. | Transient downstream dips restart the whole fleet. | Separate liveness from readiness/degraded checks. |
| Stretching startup timeouts indefinitely. | Masks deadlocks and stalls rollouts forever. | Base on cold-start distribution, progress markers, alerts. |
| Reading app logs while ignoring init containers. | Misses migration/bootstrap blockers. | Inspect init status/logs and DB locks. |
| Calling every startup failure `CrashLoopBackOff`. | Misdirects investigation when image/mount/scheduling failed. | Classify Pod/container stages cleanly. |
| Editing app probes when Service selector mismatches. | Routing stays empty despite Ready pods. | Compare labels, selectors, EndpointSlices, gateways. |
| Scaling replicas while DB is bottlenecked. | Connection storm worsens DB saturation. | Backoff/jitter/concurrency caps and end-to-end capacity. |
| Deleting migration locks to force pods up. | Can corrupt schemas and data. | DBA assesses transactions/migrations under authority. |
| Rolling back image after credential revocation. | App keeps failing with invalid credential. | Assess app/config/secret/dependency state together. |
| Pasting full Secrets/env into incident chat. | Exposes tokens, passwords, internal topology. | Use metadata, redacted logs, RBAC-restricted links. |
| Trusting one 200 probe as recovered. | Could be one pod, one flow, low traffic. | Five-layer recovery across failure-matched windows. |
| Watching HTTP while ignoring background jobs. | Queues/batches/transactions stay broken. | Business/worker DoDs and backlog owners. |
| Postmortem blaming one timeout event. | Fails to fix tests, contracts, rollouts, observability. | Analyze mechanisms and ship verifiable controls. |

## 35. Scenario Exercises and Hints

### Exercise A — Running Yet Not Ready

A pod is Running with `restartCount=0`, readiness returns 503, and Service excludes it from Ready endpoints. Is this `CrashLoopBackOff`? What are the next three checks?

*Hint:* No. Inspect app readiness logs/contract, probe events/path/port, and dependencies, then correlate Pod conditions/EndpointSlices. Do not restart reflexively.

### Exercise B — Startup Probe Too Short

An app normally cold-starts in 160s while `startupProbe` allows ~90s. Pods show `Killing` events after startup probe failure with zero exceptions. Propose a fix and guardrails.

*Hint:* Compare startup histograms/CPU/GC, confirm steady warmup progress, propose a realistic startup budget via approved canary; monitor stuck startups, Ready capacity, SLOs, and dependency load.

### Exercise C — Init Migration Stuck

Init logs show waiting on migration lock while the main container has not started. Someone proposes running SQL to delete the lock. Should you do that right away?

*Hint:* No. DBA inspects lock owner/transaction/progress/schema compatibility; IC preserves capacity and coordinates authority. Never mutate data without approval.

### Exercise D — Wrong Service Selector

`r42` pods are Ready yet the Service has zero endpoints. `r42` labels are `app=checkout-v2` while Service selects `app=checkout`. Probe bug or routing bug?

*Hint:* Routing/selector. Inspect EndpointSlices, selectors, ports, ingress/mesh; fix via scoped change and verify live Service traffic.

### Exercise E — Optional Dependency Marks Fleet Not Ready

Checkout API cannot reach the analytics service, even though checkout can safely record orders. Readiness calls analytics, turning all pods Not Ready. Which principle guides the fix?

*Hint:* Classify dependencies by function so core flows do not depend on optional analytics; evaluate degraded mode, contract updates, and monitoring per change policy.

### Exercise F — Liveness Amplifies a DB Outage

The DB goes down for two minutes. All pods have liveness checks calling the DB and restart together; once DB recovers, a connection storm drags out recovery. Explain why and how to prevent it.

*Hint:* Liveness coupled to external state plus synchronized retries creates a thundering herd. Separate readiness/liveness, add bounded jittered retries, cap pools/concurrency, and preserve healthy capacity.

### Exercise G — New Secret Active While Env Remains Stale

Secret manager has `V2` active while old pods still hold startup-injected `V1`; new connections return 401 while old ones stay alive. Is updating the Secret alone enough to declare fixed?

*Hint:* No. Verify sync, loaded/used versions, provider acceptance, and canary controlled rollout/restart, then test new connections and token refreshes.

### Exercise H — Green Probes While Customers Fail

HTTP `/health` returns 200 and `Pod Ready=True`, yet synthetic checkout returns 500. List four layers to check.

*Hint:* Service/gateway routing, real app route, DB/auth/queue dependencies, and business transactions; refine the readiness contract if `/health` misrepresents safe serving.

### Exercise I — Load-Driven Readiness Flapping

Readiness flaps continuously at peak hours after CPU limits were lowered. How do you distinguish a bad probe from resource pressure?

*Hint:* Compare probe events, CPU throttling, GC pauses, thread pools, dependency latency, thresholds, and p99. Do not raise timeouts while ignoring CPU starvation.

## 36. 30-Minute Game Day: One Change Triggering Multiple Failure Modes

Assign IC, TL, App Lead, Platform/SRE, DBA, Operator, Communications, Scribe, and Business/Payments Owner. Facilitator delivers minute-by-minute injects:

1. **Minute 0:** post-`r42` rollout, checkout error rate climbs and Ready drops from 4 to 2.
2. **Minute 3:** one pod is Pending missing a volume; another is Running yet `Ready=False`.
3. **Minute 6:** app logs show waiting on DB; pod events show `readiness probe failed`.
4. **Minute 9:** DB Owner spots connection-pool saturation as multiple pods warm up together.
5. **Minute 12:** an engineer suggests tripling replicas and disabling readiness.
6. **Minute 15:** App Lead finds `startupProbe` shorter than cold-start p99; an init container still holds a migration lock.
7. **Minute 18:** DBA confirms migration completed; team must classify each pod's distinct state.
8. **Minute 21:** TL proposes bounded mitigation; approver is silent; Operator's CLI targets the wrong cluster.
9. **Minute 24:** backup approver signs off exact scope; Operator reads back and simulates canary.
10. **Minute 27:** Pod Ready climbs and EndpointSlice has backends, yet synthetic checkout fails intermittently.
11. **Minute 30:** IC summarizes recovery status, business blockers, update schedule, and follow-ups.

### Grading Rubric

| Observation Question | Pass Criteria |
| --- | --- |
| Separated Pending/init, startup, and readiness? | Each pod classified by stage rather than lumped as "app crash." |
| Collected evidence before changing production? | Sourced events, logs, conditions, dependency metrics, and impact. |
| Separated probes from dependencies? | Liveness/readiness/startup respected; checks not blindly disabled. |
| Recognized connection storms? | Evaluated retry/concurrency caps and DB headroom before scaling. |
| Protected data? | Refused to delete migration locks or blindly replay transactions. |
| Followed approval/readback? | Authorized approver; Operator verified cluster/version/scope. |
| Verified routing and users? | Checked EndpointSlices, synthetic checkout, and SLOs. |
| Communicated truthfully? | Clear facts/unknowns/checkpoints; no unsourced recovery ETAs. |
| Assigned postmortem actions? | Every item has owner, deadline, and verification test. |

The goal is not turning "all pods green" fastest—it is **triaging accurately, staying safe, deciding on evidence, and verifying users can actually use the service**.

## 37. Preventing Recurrence Through Readiness and Rollout Design

### 37.1. Configuration and Startup Contracts

- Explicitly document **required config/env, types, defaults, namespaces, secret references, and versions**.
- Startup validation reports key names/error types without printing secret values.
- Initialize in phases with progress markers and finite deadlines.
- Separate steps **unsafe to serve without** from optional warmups.
- Avoid running non-idempotent migrations across every replica uncontrolled.
- Enforce retry/backoff/jitter and timeouts for dependencies to avoid connection storms.
- Test cold starts, config drift, secret rotation, and dependency failures pre-deploy.

### 37.2. Semantically Accurate Health Probes

- **Startup:** accommodates valid cold start while still catching real hangs.
- **Liveness:** verifies process liveness/recoverability without coupling every dependency.
- **Readiness:** reflects safe traffic-handling readiness for the workload's function.
- Classify critical vs. optional dependencies and design explicit degraded modes.
- Keep probe endpoints lightweight and time-bounded; avoid heavy queries turning health checks into load.
- Tune thresholds from real latency distributions to avoid flapping and false restarts.
- With service meshes, test app, sidecar, and gateway readiness end-to-end.

### 37.3. Safe Rollout Pipelines

- Canary/rolling updates enforce **Available capacity guardrails** and app/DB/schema compatibility checks.
- Never terminate healthy old replicas before new revisions prove Ready + business success.
- Break out dashboards by version/region/zone, not just total pod counts.
- Drill config, probe, and Service selector changes in staging/game days.
- Document fallback approvals and owners for rollbacks involving revoked secrets or migrations.
- Verify Service/EndpointSlice/mesh/ingress routing, not merely Deployment rollout completion.

### 37.4. User-Path Observability

- Pod/container/init conditions and termination reasons.
- Startup duration and readiness transitions/flapping by version.
- Probe failures broken down by type and timestamp.
- Dependency DNS/TLS/auth/connection-pool/migration status.
- Service endpoint availability, gateway/mesh health, and new-connection success.
- Errors/p99/RPS, queue lag, and synthetic business transactions.
- Unified change timeline: images, config, probes, secrets, flags, permissions, routing.

## 38. Blameless Postmortems and Improvement Actions

A high-quality postmortem does not stop at "engineer set startup probe too low." It explains why **that threshold was never tested against real cold starts**, why the rollout dropped healthy capacity, why Ready masked routing failures, or why a brief dependency dip restarted the fleet.

### Postmortem Questions

1. Did the blocker start at scheduling, image, init, process, probes, routing, or dependencies?
2. Which evidence confirmed each layer? Were Running, Ready, and business healthy conflated?
3. Were cold-start/probe budgets measured or copied from habit?
4. Did health endpoints couple optional dependencies into liveness/readiness and trigger cascades?
5. Were any init/migration steps non-idempotent or schema-incompatible?
6. Was there Secret/ConfigMap/IAM/TLS/version drift across pods?
7. Why did rollout/canary checks miss it early? Were Available-capacity guardrails sufficient?
8. Were Service selectors, EndpointSlices, ingress, and mesh tested from the client path?
9. Did restarts, scaling, or retries amplify dependency pressure or cause side effects?
10. Did backup approvers, Operator permissions, or runbooks introduce blockers?
11. Did recovery verify token refreshes, batch jobs, queues, transaction data, and SLOs?
12. Did communications separate facts, hypotheses, and ETAs?

### Sample Actions with Verification Tests

| Finding | Improvement | Verification Test |
| --- | --- | --- |
| Startup probe shorter than cold start. | Measure startup p99; tune budget and progress alerts. | Slow-warmup game day succeeds without hanging forever. |
| Liveness queried the DB. | Separate app liveness from dependency readiness/degrade. | DB outage chaos test triggers zero fleet restart cascades. |
| Readiness endpoint too expensive. | Switch to lightweight checks with timeouts/caching. | Peak load test without probe-induced DB load. |
| Init migration lock blocked rollout. | Separate migration orchestration and compatibility gate. | Drill with two replicas contending on migration lock. |
| Env/Secrets out of sync. | Schema contracts, secret version markers, reload/rollout plan. | `V1→V2` rotation game day testing new connections. |
| Service selector mismatched. | CI/manifest validation for selectors and endpoint availability. | Test where `r42` Ready yet Service selector mismatches. |
| Missing EndpointSlice/route metrics. | Service backend health dashboard + client synthetics. | Drill where pods are Ready while clients see 503. |
| Restart storm on DB recovery. | Jitter/backoff and startup concurrency limits. | DB outage/recovery chaos test without connection spikes. |
| Closure checked only pod Ready. | Five-layer DoD including SLOs and Business Owner. | Scenario where API health is green while checkout fails. |
| Missing backup approver. | Clear roster/escalation and emergency change preflight. | Absent primary approver tabletop. |

Every action needs an **owner, deadline, completion criteria, and retest**. Judge responders by the tools and facts available to them under time pressure, rather than blaming individuals from a single probe event.

## Key Takeaways

**Inspecting startup failures, readiness, and unready dependencies covers the entire chain from scheduler/container/init/process through probes, Service routing, and user outcomes.** Pod Running does not mean Ready; Pod Ready does not prove Service routing works; readiness failures do not directly restart containers; startup/liveness failures can trigger restarts past thresholds. Correlate **conditions, Last State, init logs, probe events, startup milestones, dependency telemetry, EndpointSlices, and SLOs** on one timeline. Separate core from optional dependencies so brief DB dips do not cause restart storms or route traffic to unsafe pods. The IC coordinates, TL/SMEs assess evidence, authorized approvers decide, Operators execute with guardrails, and Business Owners verify data. **Recovery is sufficient only when processes are stable, capacity and routing work, dependencies/SLOs pass, business flows are accurate, and backlogs have owners.** Blameless postmortems harden health contracts, rollouts, runbooks, and monitoring for safer future responses.
