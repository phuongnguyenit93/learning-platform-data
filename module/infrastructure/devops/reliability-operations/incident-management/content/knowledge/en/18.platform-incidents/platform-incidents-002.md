# Distinguishing Application Errors from Network, Storage, and Orchestration Layer Failures

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain the four cause categories commonly confused when a service fails: **application**, **network**, **storage/data path**, and **orchestration/control plane**; recognize how they interact.
- Distinguish **observed symptoms**, **proximate causes**, **systemic causes**, and **unverified hypotheses**.
- Trace a request path from the user through DNS, load balancer, ingress, service, pod/VM, dependencies, and data to select a **hypothesis-discriminating test**.
- Interpret signals accurately, including HTTP 5xx, timeouts, DNS failures, TCP resets, TLS errors, `CrashLoopBackOff`, `Pending`, `NotReady`, mount errors, I/O latency, and control-plane timeouts.
- Organize safe triage with **Incident Command**, service owners, Platform/SRE, Network, Storage/Database, and dependency teams; maintain a single source of truth and accountable decisions.
- Execute **primarily read-only** checks via dashboards, tracing, Kubernetes, and Linux; avoid deleting pods/nodes/PVCs, mass restarts, or changing routing without evidence and guardrails.
- Select mitigations at the right layer and verify effectiveness via **SLIs, user journeys, data correctness, backlog, and redundancy capacity**.
- Author runbooks, decision trees, drills, and blameless postmortems to reduce misdiagnosis time and prevent repeat incidents.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from **detection, impact triage, and Incident Command to investigation, mitigation, and recovery verification**, while teaching **emergency communications, blameless postmortems, runbook improvements, and drills**. During an incident, distinguishing failures across layers is not about arguing "which team is at fault," but about **choosing the right action to reduce impact and avoiding breaking healthy components**.

> **Principle:** HTTP 503 is not automatically an application bug; node `NotReady` does not automatically mean a dead machine; PVC `Bound` does not prove I/O works; and `Pod Running` does not mean users can transact. Always ask: **where is the signal measured, what does it show, what does it not show, and which next test best discriminates between hypotheses?**

## 1. Four Failure Categories and Technical Responsibility Boundaries

A service may return the exact same "request timeout" symptom for many reasons. Therefore, failure category names serve as an **analytical model**, not a verdict on which team is to blame.

| Category | Typical Components Involved | Indicative Signals | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Application** | Code, config, runtime, dependency clients, threads/goroutines, connection pools | Exceptions, crashes, recent deploy, internal saturation, wrong route | Having a stack trace does not prove an app bug is the root cause |
| **Network** | DNS, routes, firewalls, CNI, service mesh, TCP, TLS, LB, NAT, inter-zone links | DNS lookup failure, packet loss, connect timeout, handshake error | A network timeout is not always a network infrastructure fault; overloaded backends also time out |
| **Storage / data** | Block/file/object storage, filesystems, database disks, volumes, replication | I/O timeouts, read-only filesystem, mount/attach failures, rising write latency | `PVC Bound` or a running database process does not prove data is written correctly |
| **Orchestration** | Kubernetes scheduler/controllers, node agents, autoscalers, deployments, service discovery/controllers, cloud API | Pod `Pending`, insufficient replicas, stuck rollout, scheduler unable to place workload | `kubectl` timing out does not mean every application has stopped serving |

Two additional axes must be considered **in parallel**:

- **Data plane:** the actual path handling user requests and data reads/writes.
- **Control plane:** the path for configuration, observation, orchestration, deployment scheduling, or resource provisioning.

A control-plane incident may prevent teams from scaling or rolling back while existing workloads continue serving. Conversely, a green control plane does not guarantee a healthy data plane.

### 1.1. Boundaries Are Not Rigid

Examples:

- Deploying a new application version with a wrong database address → DNS/TCP reports errors, yet the triggering change lies in **application config**.
- CNI fails to allocate networking for pods → pods fail to serve and rollouts stall, exhibiting both **orchestration** symptoms and **network** errors.
- Slow storage drags out database queries → the app exhausts its connection pool, returns HTTP 503, and the autoscaler adds pods without helping.
- Loss of the API server → the scheduler cannot schedule new pods; the old data plane keeps running until capacity runs out.
- A shared IAM/KMS failure → multiple services fail to read secrets or decrypt volumes; this belongs to no single one of the four categories alone.

**Separate the "symptom-emitting layer" from the "layer containing the trigger."** An incident may carry multiple technical labels and multiple workstreams while requiring a single unified timeline and Incident Command.

## 2. From User to Data: Mapping the Request Path

A request to a Payment API passes through multiple components. Checking out of order turns "restart the pod" into a reflex instead of a diagnosis.

~~~mermaid
flowchart LR
    U["Client / Synthetic"] --> D["DNS"]
    D --> E["Edge / LB / Ingress"]
    E --> S["Service discovery / route"]
    S --> P["Application Pod / VM"]
    P --> M["Service mesh / internal network"]
    M --> DB["Database / Queue / Storage"]
    P --> V["External provider"]
    C["Scheduler / Controller / Cloud API"] -. "Creates, places, and configures workloads" .-> P
    C -. "Updates endpoints and resources" .-> S
~~~

### 2.1. Distinguishing Request Hops Through Measurements

| Hop | Questions to Ask | Appropriate Observations |
| --- | --- | --- |
| **Client → DNS** | Does the hostname resolve to the expected IP/record from which vantage point? | DNS queries, TTL/cache, resolver logs |
| **DNS → LB** | Can TCP/TLS connect? Does the LB have valid listeners and certificates? | TCP connect time, TLS handshake, LB connection metrics |
| **LB → target** | Which backends are health checks and routing selecting? | Healthy targets, endpoint lists, LB 502/503/504 |
| **Service → pod/VM** | Are endpoints ready, ports/protocols right, and network policies permitting? | EndpointSlice, readiness, routes, CNI |
| **Application** | Did requests reach the process? Are routes/middleware/auth/config failing? | Traces, request logs, exceptions, app latency |
| **Application → dependency** | How are connect/pool/timeout/TLS behaving toward DB, queue, or vendors? | Dependency spans, errors, conn pools, DB metrics |
| **Data** | Do reads/writes succeed and satisfy business logic? | Storage I/O, transaction tests, replication, backlog |
| **Orchestration** | Are replicas, rollouts, node placement, and scaling working properly? | Deployment conditions, scheduler events, node/volume states |

Good triage identifies **how far along the path the request actually reached**, then inspects the broken hop first. You cannot derive that from an aggregate CPU dashboard.

### 2.2. Four Questions About Observation Perspective

1. **Who is measuring?** External client, LB, sidecar, application, database, or control plane?
2. **Where is it measured from?** Region, AZ, node, namespace, VPC, user device?
3. **What is being measured?** Connectivity, protocol, request success, committed data, or control capability?
4. **At what time?** Timestamps with timezones, observation windows, before/after deployment or failover?

Two `curl` checks from two different locations can produce different results **and both be accurate within their scope**.

## 3. Symptoms, Proximate Causes, and Systemic Causes

Do not confuse these three levels:

- **Symptom:** "Payment API 5xx rising."
- **Verified proximate cause:** "App requests fail because DB connections time out."
- **Underlying systemic condition:** for example, "route to DB through AZ B broke after a network change" or "DB overloaded by a new query"; must be verified with evidence.

### 3.1. "Same Symptom, Multiple Hypotheses" Table

| Symptom | Application | Network | Storage/Data | Orchestration |
| --- | --- | --- | --- | --- |
| **HTTP 503** | App returns 503 due to overload/exhausted pool | LB cannot reach backend | DB cannot write, causing app to fail fast | Service has no ready endpoints after rollout |
| **HTTP 504 / timeout** | Handler hung or downstream call prolonged | Packet loss, route, proxy timeout | Slow I/O or slow DB queries | Pods lack capacity, autoscaler cannot scale |
| **Connection refused** | Process not listening on right port | Destination port sends TCP RST, proxy policy, or wrong target | Usually indirect | Service targets old pod/wrong port |
| **DNS resolution error** | App uses wrong hostname | DNS resolver, CoreDNS, or upstream fault | Indirect, unless sharing DNS dependency | Pod/service/controller DNS config incorrect |
| **Pod restart** | Crash, OOM, misconfigured probes | Probe cannot reach endpoint | Startup waits on volume/DB; read-only filesystem | Node eviction/rollout or kubelet restart decision |
| **Pod Pending** | Resource requests too high in manifest | CNI typically surfaces at sandbox creation after scheduling | Unbound PVC/topology mismatch | Missing nodes, taints, affinity, quota, or scheduler issue |
| **Slow transactions** | Inefficient queries/code | Rising RTT, packet retransmits | Saturated DB/volume IOPS | Skewed zone placement, missing replicas |
| **Node NotReady** | Not proof of app code bug | Node cannot reach API | Disk pressure/hung I/O | Kubelet, node controller, API path error |

This table **guides hypothesis generation**, not a deterministic root-cause algorithm. One fault can generate symptoms across multiple rows.

### 3.2. Distinguishing Correlation from Causation

"5xx started after deploy" is a correlation worth investigating; it does not prove the deploy caused the fault. Provider DNS might have failed at that exact moment. Conversely, "all failing pods are in AZ B" suggests a failure domain, yet still requires checking AZ B-specific application configuration.

Collect:

- **Event timeline**: alert onset, deployments/changes, routes, node/VM/storage events.
- **Comparison cohorts**: old/new versions, AZ A/B, healthy/failing pods, request paths.
- **The single differentiating factor** that a test can isolate.
- **Disproving evidence**: are pods running the same version in a healthy zone unaffected? Are requests on the same route succeeding elsewhere?

Record **disproved hypotheses** in the incident log so subsequent responders do not repeat hazardous tests.

## 4. Impact Triage and Organizing Incident Command

Layer-level triage never replaces the first question: **how are users and data being impacted?**

### 4.1. Data for Determining Severity

- Which user journeys are failing: login, checkout, payment, lookup?
- What are success rate, latency, and valid request volume by region/customer segment?
- Is there a risk of **data loss, duplication, corruption, or delay**?
- Could failure of a critical dependency trigger cascading failures?
- Is there a workaround, how much redundancy capacity remains, and when might it exhaust?
- Does the error affect production or only staging/test?
- Are there security, access-control, or communication obligations?

A `Pod Pending` in a test environment may just be a ticket. A network fault failing payment transactions across multiple regions may be Sev1 under **the organization's severity policy**.

### 4.2. Roles When an Incident Spans Multiple Layers

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Coordinate by impact, assign roles, unify source of truth, make policy-aligned decisions, and update cadence |
| **Service/technical lead** | Own end-to-end service impact, synthesize hypotheses and mitigation options |
| **Application owner** | Code/config/rollouts, app logs, traces, runtime, retries/connection pools |
| **Network SME** | DNS, routes, TCP/TLS, CNI, ingress/LB, firewalls, mesh |
| **Storage/DB SME** | I/O, volumes, quorum, replication, correctness, recovery, and fencing |
| **Platform/orchestration SME** | Kubernetes control plane, nodes, scheduler, controllers, autoscaler, rollouts |
| **Communications lead** | Update stakeholders/customers using verified data |
| **Scribe** | Timeline, experiments, decisions, operators, outcomes, open work |
| **Provider liaison** | Support tickets, provider infrastructure scope, update schedule |
| **Authority approver** | Decisions on data risk, cost/resources, or DR exceeding operational authority |

**Do not wait to know the final root cause before engaging an IC** if impact is substantial. Conversely, the IC does not automatically hold authority to manipulate DBs, force quorum, or approve data loss.

### 4.3. Escalation by Type

- **No-ACK:** paged responder fails to acknowledge → backup/last-resort per paging timer.
- **Functional:** need deeper expertise or valid permissions → Network, Storage, Platform, Security, vendor SMEs.
- **Management/authority:** need resources, prioritization, or trade-off decisions beyond operational authority.
- **Incident Command:** coordinates multiple parallel workstreams, never a channel for "blaming" any team.

## 5. Phased Triage Workflow: Avoiding "Restart First, Ask Questions Later"

| Phase | Actions | Minimum Output |
| --- | --- | --- |
| **A. ACK and impact** | Confirm owner, measure SLIs/user journeys and data | Incident ID, provisional severity, scope |
| **B. Locate break point** | Map request path, inspect client/LB/app/dependency measurements | List of failing hops and evidence sources |
| **C. Compare cohorts** | By AZ, version, node, pod, namespace, tenant, endpoint | Error pattern capable of separating hypotheses |
| **D. Classify layers** | App, network, storage, orchestration, shared services | Prioritized hypotheses and unknowns |
| **E. Risk check** | Writer/quorum, volumes, routes, capacity, rollback, permissions | Prohibited actions and authorized operators |
| **F. Controlled small tests** | Read-only probes, approved canaries/mitigations | Data supporting or disproving hypotheses |
| **G. Mitigation** | Pick highest impact reduction at lowest risk | Change log, before/after SLIs |
| **H. Verify recovery** | Real transactions, backlog/data, network, capacity, control plane | Mitigated/recovered status and remaining open work |

### 5.1. Initial Triage Questions

1. **What are users seeing, not just what platform dashboards report?**
2. **Where to where is failing?** Does it differ among external clients, internal nodes, and pods?
3. **What changed right before?** Versions, configs, network policies, storage migrations, node placement?
4. **Is this one fault or multiple simultaneous faults?** Are there common signs around AZs, pools, DNS, IAM, LB, or databases?
5. **Which measure reduces impact without corrupting data or eliminating capacity?**

### 5.2. Execution Order Is Not Always Linear

During a high-impact Sev1, teams can act **in parallel**:

- Service owner measures user impact.
- Network/Platform verifies connectivity paths and endpoints.
- Data team protects writer/quorum/transaction correctness.
- IC prepares mitigation plans and communications.

You do not need to finish every inspection before reducing impact; however, **every state-changing action must have an operator, guardrails, stop conditions, and clear authority**.

## 6. Diagnosing Application Faults: Code, Config, and Runtime

Application errors are typically indicated when **requests reach the intended process** and then fail in logic, configuration, runtime, or dependency calls.

### 6.1. Priority Indicators

- Errors concentrate on **one version/rollout** despite identical networking/zones.
- Stack traces or error types pinpoint a code branch; requests/traces enter the handler.
- A new endpoint fails while older endpoints sharing the same dependencies remain stable.
- Memory leaks, deadlocks, saturated thread/goroutine pools, full internal queues.
- Leaked connection pools, misconfigured client timeouts, retry amplification.
- Feature flags, secrets/configs, schema/migrations, and backward compatibility.
- Health endpoints respond while **business endpoints** fail.
- Errors arise when downstream systems are healthy yet the app mishandles responses.

### 6.2. Separating Logic Errors from Dependency Errors

For example, Payment API returns 500 and logs `database timeout`:

- The **application** may be opening too many connections or issuing inefficient queries.
- The **network** to the DB may be dropping packets or misrouting.
- **DB/storage** may have slow I/O, exhausted connections, or lost quorum.
- **Orchestration** may have scaled too many pods, saturating the DB pool.

Thus logs only reveal **where the error was detected**, not which layer caused it. Inspect **DB-side metrics, networking, scale changes, and query spans**.

### 6.3. Version/Cohort Analysis

| Comparison | Clues When Only One Cohort Fails | Next Verification Test |
| --- | --- | --- |
| New vs old version in same zone | Version-specific code/config/flags | Logs, traces, deployment diff, canary |
| Same version in AZ A vs B | Per-AZ zone/network/storage/dependencies | Per-AZ network/volume/LB health |
| Payment endpoint vs read-only endpoint | Write path, transactions, database, or specific logic | Traces, DB queries, data integrity |
| Same request via edge vs internal call | Ingress/LB/TLS/network policy or different auth | Compare paths and permitted headers |
| One tenant vs multiple tenants | Per-tenant data/config/limits or sharding | Segment SLIs, shard/DB metrics per permissions |

**Do not rely on application rollback merely because "we just deployed"** when independent network/storage failure evidence exists. However, controlled canary rollback can be a useful mitigation if an application change is the strongest hypothesis, approved, and data-compatible.

### 6.4. Runtime Symptoms Can Be Consequences

`OOMKilled` can result from a memory leak, yet also from a sudden request spike when another AZ dies. `CrashLoopBackOff` can come from startup crashes, missing config, inability to reach the DB, or unmounted volumes. Do not reflexively file every restart under "code bug."

## 7. Diagnosing Network Faults: DNS, TCP, TLS, Proxies, and Load Balancers

**Networking** spans multiple layers; a `connection timeout` must be broken down.

### 7.1. Connectivity Check Chain

| Layer | Observation | Hypotheses to Separate |
| --- | --- | --- |
| **DNS** | Hostname lookup → record | Wrong name, resolver fault, TTL/cache, split-horizon DNS |
| **IP routing** | Is there a route to destination, correct source/destination? | VPC/subnet/route table/overlay, network partition |
| **TCP connect** | Does SYN get a reply, timeout, or refused? | Firewall, listener, target not running, packet loss |
| **TLS handshake** | Certificate, SNI, trust chain, protocol version | Expired cert, hostname mismatch, mesh cert, TLS policy |
| **HTTP/gRPC** | Status codes, headers, latency, retries | Ingress/LB/app route, auth, request size, timeouts |
| **Backend endpoint** | Which target does LB/Service pick? | Missing endpoints, health probes, ports, selectors |
| **East-west traffic** | Pod→pod, app→DB, service mesh | CNI/network policy, mTLS, DNS, proxy sidecar |
| **Cross-zone/external** | AZ-to-AZ and vendor egress | NAT, firewalls, DNS resolvers, provider network |

### 7.2. Timeouts and Refused Connections Differ

- **Connect timeout:** client cannot establish a connection within the allotted time; could be packet loss, route/firewall drops, saturated backend, or unresponsive destination.
- **Connection refused:** typically an active TCP-level rejection, such as no listener on that IP/port or an intermediary actively rejecting; does not prove "networking is completely fine."
- **TLS handshake failure:** TCP may have succeeded, yet authentication/protocol policy failed.
- **Read timeout:** TCP connected, but server/proxy/dependency failed to return data in time; cause may lie in app, DB/storage, or network.
- **HTTP 502/503/504:** identify **which component emitted the status code**. A gateway 503 due to zero healthy backends differs from an app returning 503 under overload.

### 7.3. DNS Is More Than One `nslookup` Command

DNS results can vary by:

- OS resolver vs pod resolver.
- Search domains and `ndots` in Kubernetes.
- Application, JVM, proxy, or node caches.
- Split-horizon DNS between internal/external networks.
- Record TTLs and failover state.
- IPv4/IPv6 preference, NAT, and routing to resolved addresses.
- Query location: healthy zone A, broken zone B, external user networks.

A successful lookup from an operator laptop **does not prove failing pods can resolve**. Compare the same hostname from **multiple authorized vantage points**.

### 7.4. Service Networking and Service Mesh

In Kubernetes, a request may traverse `Service`, `EndpointSlice`, kube-proxy or eBPF implementations, CNI, and proxy sidecars. Symptoms may stem from:

- Service selector not matching intended pods.
- Pod not Ready, thus absent from eligible endpoints.
- Wrong `port`/`targetPort` between Service and container.
- NetworkPolicy denying new traffic after rollout.
- Sidecars unable to reach the mesh control plane, invalid mTLS certificates.
- Misconfigured Ingress/Gateway routes or rewrites.
- Load balancer target health probes not reflecting business endpoints.

Do not assume every cluster uses kube-proxy or that every mesh uses sidecars; details depend on deployment architecture.

### 7.5. Evidence Before Modifying Networking

Record **source/destination, protocol, port, AZ/namespace, hostname, timestamp, and DNS, TCP, TLS, and HTTP results**. Before changing firewalls, routes, or mesh policies, assess blast radius: cluster-wide network edits can cause a larger incident than the original fault.

## 8. Diagnosing Storage and Data Path Failures

A system with low CPU can still halt processing because **the data read/write path is slow or unavailable**.

### 8.1. Storage Types to Distinguish

| Type | Examples | Failure Modes |
| --- | --- | --- |
| **Block storage** | VM disks, block PVs | Attach/mount errors, disk I/O timeouts, latency/IOPS limits, per-AZ volumes |
| **File storage** | NFS/SMB/distributed filesystems | Hung I/O, stale handles, network partitions, permissions, locks |
| **Object storage** | S3-compatible/object APIs | API latency/5xx, auth/keys, bucket policies, endpoint network, product consistency |
| **Database/queue** | DB engines on storage, message brokers | Quorum, replication, commit lag, WAL/fsync, backlog, transaction semantics |

A database is a **data service layered above storage**; its failures can stem from queries, resources, networking, quorum, or disks. Do not lump every DB issue into disk failure.

### 8.2. Common Symptoms

- Filesystem switches to **read-only** mode after I/O errors.
- Processes stall on `fsync` or disk I/O; request latency spikes suddenly.
- Pods stuck in `ContainerCreating` or `Pending` because PVCs/volumes have not attached/mounted.
- Issues in StorageClass, PV node affinity, or CSI controller/driver.
- Database goes `read-only` due to lost quorum/leader or data-protection mode.
- Replication lag and queue backlog climb even while HTTP endpoints return success.
- A volume resides in an unavailable AZ; pods in other AZs cannot mount it.
- KMS/IAM failures prevent volumes or objects from being decrypted/accessed despite network connectivity.

### 8.3. What Does `PVC Bound` Mean?

`PersistentVolumeClaim Bound` indicates the PVC is bound to a PV under the binding mechanism. It **does not prove** the volume is currently mounted inside the pod, does not prove the database can read/write, and does not confirm data correctness.

Also verify:

- Pod events for attach/mount.
- CSI/cloud volume status and topology/zone.
- Whether the node holding the volume still holds write access.
- Filesystem usage, read-only status, I/O latency, and kernel errors.
- DB/queue transaction-level tests.
- Replication/quorum and commit points.

### 8.4. Special Caution for Stateful Failover

If an old node is unreachable yet may still be running, **force-deleting pods or force-detaching volumes** can create two writers or divergent data states. Rely on **fencing, consensus/leases, storage access controls, and product runbooks**, with clear authority.

A majority consensus system typically requires `floor(N/2)+1` voting members able to communicate to form a majority, yet **actual write capability still depends on leaders, replication, and product design**. Do not manually bump member counts or promote replicas just to make status green.

### 8.5. Storage Timeouts and Network Timeouts Can Look Alike

NFS, object storage, and distributed DBs **use the network to transfer data**. A hung mount can result from:

- Impaired networking to storage.
- Overloaded storage servers or backend I/O errors.
- Misconfigured client drivers, retries/timeouts, auth, or mount options.
- Lost storage quorum or blocked leases.

Compare **network paths** and **service-side storage metrics** rather than debating "is this network or storage" on gut feeling. What matters is **safely restoring the data path**.

## 9. Diagnosing the Orchestration Layer: Kubernetes and Cloud Control Plane

The orchestration layer ensures workloads are **declared, created, placed, updated, and tracked**—not that every business transaction succeeds.

### 9.1. Components to Distinguish

| Component | Role | Possible Symptoms on Failure |
| --- | --- | --- |
| **API server / etcd** | Stores and serves Kubernetes control state | `kubectl` errors, controllers stop updating; existing data plane may keep running |
| **Scheduler** | Selects nodes for unscheduled pods | Pods `Pending` due to no matching node or scheduler problems |
| **Controller manager** | Reconciles Deployments/ReplicaSets/StatefulSets and other resources | Desired vs actual diverge, slow pod replacement |
| **Kubelet / container runtime** | Manages pods/containers on nodes | Node `NotReady`, containers fail to start, runtime logs |
| **CNI / networking controller** | Provisions pod networking and connectivity | Pod sandbox errors, pod-to-pod failures |
| **CSI / storage controller** | Provisions, attaches/mounts volumes | Stuck PVCs or pods, volume errors |
| **Autoscaler** | Scales replicas or nodes based on signals/policies | Fails to scale under load; may also be blocked by quota |
| **Ingress/Gateway controller** | Syncs edge routing configuration | Routes or backends do not update despite manifest changes |
| **Cloud management API** | Provisions VMs/networks/storage and updates infra | Unable to scale/replace VMs even while existing VMs serve |

### 9.2. Distinguishing States and Causes

| State | Approximate Meaning | Questions to Ask |
| --- | --- | --- |
| `Pending` | Pod has not completed scheduling/starting | Scheduler events? PVC? quota? image? taint/affinity? |
| `ContainerCreating` | Runtime is preparing container/sandbox | CNI, image pull, volume mount, secret/config? |
| `CrashLoopBackOff` | Container exits repeatedly with restart backoff | Exit reason, pre-crash logs, dependency/config? |
| `ImagePullBackOff` | Cannot pull image after retries | Registry auth/network/name/tag/policy? |
| `Running` | Pod bound to a node and at least appropriate containers running | Ready? Is the app serving business endpoints? |
| `Ready=False` | Pod/container failing readiness per probe or related status | Right probe? Dependency, listen port, app startup? |
| `Node NotReady/Unknown` | Control plane considers node unready or lacks fresh updates | Actual guest/host state? Kubelet/API/network/storage? |
| `Deployment Available` | Meets minimum availability per controller conditions | Are user-facing success, routes, and data truly healthy? |

State details can vary by Kubernetes version, runtime, workload kind, and controller. **Read events and telemetry sources** before acting.

### 9.3. Readiness, Liveness, and Startup Probes

- **Readiness:** signals whether a container is ready to receive traffic per configured logic. It is not a full business transaction check.
- **Liveness:** signals whether a container should be restarted per probe. Misconfigured probes or unstable external dependencies can trigger restart loops.
- **Startup:** gives slow-starting apps enough time before liveness/readiness take over.

If a shared dependency degrades, readiness across all pods can fail simultaneously and strip a service of **all endpoints**, even when waiting for the dependency to recover is safer than mass restarts. Probe design must match service **semantics** and retry paths.

### 9.4. PDBs and Replica Placement

`PodDisruptionBudget` mainly protects against certain **voluntary evictions** via API, not node/hypervisor failures. High replica counts all sitting on one node/AZ likewise provide no AZ fault tolerance. Check:

- Actual `topologySpreadConstraints` and affinity/anti-affinity.
- Autoscaling capacity, resource requests/limits, priority, taints/tolerations.
- Whether PDB applies to the type of disruption underway.
- Readiness and endpoints in surviving zones.
- Storage locality for StatefulSets/volumes.
- Whether controllers can create new workloads if API/etcd/cloud API are impaired.

## 10. Primarily Read-Only Verification Cookbook

The following commands are meant for **authorized environments** and observation. Some commands create **test connections** or read logs that may appear in audit trails; do not run carelessly on unauthorized production systems. Values inside `<...>` are illustrative placeholders.

### 10.1. Confirming Cluster and Workload Status

~~~bash
# Check active context to avoid inspecting the wrong cluster.
kubectl config current-context

# Overview of nodes and zones (if cluster carries topology labels).
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

# List deployments/statefulsets and readiness status.
kubectl get deployments,statefulsets -A -o wide

# Workloads in the namespace under investigation.
kubectl get pods -n <namespace> -o wide
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp

# Detailed conditions and events for pod/node.
kubectl describe pod <pod-name> -n <namespace>
kubectl describe node <node-name>
~~~

**Note:** `kubectl describe` may display annotations, env/configs, or sensitive metadata depending on deployment setup. Share logs and output only in channels with appropriate access; never paste raw secrets, tokens, or customer data into public tickets.

### 10.2. Checking Services, Endpoints, and Routes

~~~bash
# List Services and endpoints in the namespace.
kubectl get services -n <namespace> -o wide
kubectl get endpointslices -n <namespace>

# Inspect selectors, ports, and events related to a Service.
kubectl describe service <service-name> -n <namespace>

# Inspect ingress routes, if the environment uses Ingress.
kubectl get ingress -n <namespace>
kubectl describe ingress <ingress-name> -n <namespace>

# If using Gateway API, check resources per installed types/permissions.
kubectl get httproutes -n <namespace>
~~~

`EndpointSlice` reflects **Kubernetes discovery information**, not proof that each target handles transactions properly. For Gateway API, `HTTPRoute` exists only if the CRD/resource is installed; a "resource type not found" message is not the cause of an outage.

### 10.3. Checking Storage and Scheduler

~~~bash
# PVCs, PVs, and StorageClasses represent administrative state.
kubectl get pvc -n <namespace>
kubectl get pv
kubectl get storageclass

# Pod state and scheduling/mount events.
kubectl describe pod <pod-name> -n <namespace>

# PDBs and node capacity / metrics if APIs are available.
kubectl get pdb -n <namespace>
kubectl top nodes
kubectl top pods -n <namespace>
~~~

`kubectl top` relies on the Metrics API; query errors do not prove actual CPU/memory usage is zero or that the cluster is unhealthy. Events may have expired; combine with historical metrics/logs and cloud/provider data.

### 10.4. Checking Networking from Approved Vantage Points

~~~bash
# From an authorized machine or container, inspect DNS.
getent hosts <service-hostname>

# Check route without changing configuration.
ip route get <destination-ip>

# Inspect current TCP sockets on Linux.
ss -s

# Probe a dedicated service endpoint using a non-mutating GET.
# Only use an approved idempotent health-check endpoint.
curl --max-time 5 -sS -o /dev/null \
  -w 'http=%{http_code} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://<service-hostname>/healthz
~~~

Do not hit payment/order-creation endpoints as synthetic tests **without an approved environment, test data, and idempotency mechanism**. Never pass credentials/API keys on the command line or share outputs containing sensitive data. `getent`, `ip`, and `ss` are not installed in every container/OS; substitute appropriate inspection tools when needed.

### 10.5. Checking OS/VM When Authorized

~~~bash
# Read-only Linux observation commands; do not alter config.
date -Is
uptime
df -h
free -h
ip -brief address

# If systemd and kubelet are used, inspect status/logs.
systemctl status kubelet --no-pager
journalctl -u kubelet --since "30 minutes ago" --no-pager

# Recent kernel/I/O info, subject to access rights.
journalctl -k --since "30 minutes ago" --no-pager
~~~

Do not SSH into a node suspected of a network partition to run restarts/formats/deletes before verifying stateful writer protections. Reading logs does not replace observing **I/O throughput, storage backends, DB transactions, and customer SLIs**.

## 11. Decision Tree: Which Layer Is Failing?

~~~mermaid
flowchart TD
    A["User-facing SLI degraded"] --> B{"Does DNS from an appropriate client resolve?"}
    B -- "No" --> C["Check resolver, records, TTL, naming, and shared DNS"]
    B -- "Yes" --> D{"Does TCP/TLS to LB/ingress succeed?"}
    D -- "No" --> E["Routes, firewalls, targets, listeners, TLS/certs, and network"]
    D -- "Yes" --> F{"Does LB have healthy backends / Service endpoints?"}
    F -- "No" --> G["Readiness, selectors, ports, pod placement, scheduler"]
    F -- "Yes" --> H{"Do requests reach app process and handler?"}
    H -- "Unclear/no" --> I["Ingress, mesh, CNI, network policies, routes"]
    H -- "Yes" --> J{"Internal app error or dependency call failure?"}
    J -- "Internal" --> K["Code/config/runtime/version, resources, concurrency"]
    J -- "Dependency" --> L{"Are DB/storage/queue I/O and data path healthy?"}
    L -- "No" --> M["Quorum, volumes, backend I/O, network to storage"]
    L -- "Yes/unclear" --> N["Traces, pools, timeouts, TLS, egress, shared services"]
    C --> O["Compare evidence by zone/version/time"]
    E --> O
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
    O --> P["IC selects low-risk mitigation, re-measures SLIs and data"]
~~~

This tree is a **heuristic**: there is no rigid order when multiple layers break simultaneously. If DNS fails from one client yet works from another, segment by resolver/vantage point. If the service data plane is healthy yet `kubectl` times out, open a separate **control plane** branch rather than assuming an app outage.

### 11.1. Independent Orchestration Check Branch

When rollouts/scaling fail, even before user-facing SLIs degrade:

- Are API server/etcd returning reliable state?
- Do Deployment desired/available/current replicas diverge?
- Does the scheduler report `FailedScheduling` events?
- Do nodes have capacity, quota, compatible taints/affinity, and valid topology?
- Are CNI/CSI creating sandboxes/volumes successfully?
- Can the cloud provider API and autoscaler provision resources?
- Are PodDisruptionBudgets or admission/policies restricting changes?
- How is the existing data plane serving and how long can it survive if another replica fails?

This is an **operability/resilience risk**; severity depends on commitments and projected impact, not just API status.

## 12. Controls and Hypothesis-Discriminating Tests

### 12.1. Choosing High-Information Tests

When multiple hypotheses exist, pick tests that **minimally perturb production** while capable of falsifying at least one hypothesis.

| Competing Hypotheses | Control Comparison | Conditional Interpretation |
| --- | --- | --- |
| New release bug vs AZ network | Compare old/new versions in **the same zone** and request path | Only new version failing points to app/change |
| AZ network vs AZ storage | Compare TCP/TLS path and storage I/O from healthy/failing nodes | Healthy network path with failing volume I/O implicates storage |
| Wrong LB route vs app not handling | Compare edge requests vs internal requests from an approved vantage point | Internal OK, edge fails points to ingress/LB/TLS |
| Slow DB query vs high app CPU | Trace DB spans, DB server metrics, app CPU/threads/pools | DB latency rising before app pool exhaustion points to dependency |
| Scheduler failure vs resource shortage | `FailedScheduling` events, node resources/taints/affinity | Clear scheduler event showing unfit nodes means scheduler is working, not broken |
| PVC binding vs mount error | PV/PVC and pod events/CSI/OS mount evidence | Bound is only binding; mount path is where failure happens |
| API server error vs data-plane outage | External synthetics, LB targets, independent app metrics | API errors with healthy user requests indicate control-plane impact |
| DNS fault vs wrong app hostname | Compare config hostnames, resolver logs, multiple vantage points | Wrong name in new deploy points to config, not global DNS |

### 12.2. Small Tests Are Not Blind Changes

**Reading logs, metrics, and traces** comes first. Any state-changing experiment requires:

- An accountable owner and policy-compliant approval.
- Clear goal, hypothesis, and expected outcome.
- Scoped blast radius (canary, traffic subset, or single replica where appropriate).
- Stop conditions, guardrails, rollback, and verification method.
- Before/after timeline entries so effects are not lost.
- Stateful/data checks before altering nodes/volumes/leaders.

Never "delete one StatefulSet pod to see if it comes back up" just to tell network apart from storage.

### 12.3. Watch Clock Skew and Observation Latency

Log sources may:

- Use different timezones or suffer clock skew.
- Apply sampling, dropping spans when collectors are overloaded.
- Stamp ingestion time rather than event occurrence time.
- Cache dashboards showing stale states.

Therefore, when inferring "A happened before B," record **timestamp source, certainty, and data resolution**. Never build an entire incident theory on an expired event.

## 13. Shared Dependencies Confusing Multiple Layers

A single shared fault can turn all four categories red at once.

### 13.1. Common Examples

- **DNS/CoreDNS:** app dependency calls fail, LB health checks flap, pod startups fail.
- **IAM/KMS/secret manager:** apps cannot fetch credentials, CSI cannot mount encrypted volumes, cloud APIs cannot create VMs.
- **Certificates/mTLS:** network handshakes fail, apps return 503, sidecars error; cause may lie in certificates or cert-issuing control plane.
- **Shared database service:** multiple apps time out, autoscalers scale up and multiply connection pressure.
- **Network partition:** nodes go `Unknown`, storage clients hang, and leader elections shift.
- **Registry:** image pulls fail and stall rollouts while existing pods keep serving.
- **Cloud control API:** cannot make node/volume/LB changes while existing services remain stable.
- **Observability backend:** metrics/logs vanish even though the system may still be healthy; teams need independent synthetic checks.

### 13.2. Signs of Common-Mode Failure

When multiple **code-unrelated services** fail simultaneously:

1. Look for shared dependencies across network/identity/storage/control plane.
2. Compare cohorts that do not use the suspected dependency.
3. Identify centralized changes near the incident timestamp.
4. Check whether monitoring sits inside the same failure domain.
5. Mobilize the dependency's SME without dumping full blame on application teams.
6. Track **per-service impact** under one unified incident when evidence shows a causal link.

Do not merge incidents solely because they happened near the same time; two independent faults can occur concurrently.

## 14. Distinguishing Platform Errors from Application Errors During Deploys

Deployments are usually the first suspect. To avoid mistaken rollbacks, check specific change layers:

| Change Type | Possible Symptoms | Verification Direction |
| --- | --- | --- |
| **App image/version** | 5xx, crashes, memory/CPU, routes | Compare canary/old version, traces |
| **Config/feature flag** | Wrong endpoint selection, TLS, secrets, timeouts | Config/flag diff per permissions, impact scope |
| **Schema migration** | DB errors, locks, query latency, data correctness | DB metrics, migration logs, compatibility |
| **Kubernetes manifest** | Pod Pending, readiness, ports, selectors, affinity | Describe, events, actual endpoints |
| **Ingress/Gateway config** | LB 404/502/503/504, traffic routed to wrong service | Policy diff, target health, routes |
| **Network policy/CNI config** | Connect timeouts on east-west paths | Source/destination policies, flow logs |
| **StorageClass/PVC/CSI** | Mount failures, topology-mismatched data path | PV/PVC, CSI events, zone and volume states |
| **Node image/runtime** | Multiple pods on node crash/fail to start | Node version, runtime/kubelet logs |
| **Autoscaler policy** | Insufficient capacity or scaling saturates downstream | Desired/current, quotas, resource metrics |

**Rolling back one layer may not fix symptoms at another layer.** For instance, reverting an app image will not fix a route blocked by a network policy, and rolling back a schema after new DB transactions can cause data loss. Evaluate each rollback separately.

## 15. Layered Mitigation: Do Just Enough, Accurately

### 15.1. Application Options

- Roll back version or feature flag per policy when evidence implicates the change.
- Shed non-core work; enforce timeouts/retries/backoff and circuit breakers.
- Tune connection pools or concurrency using data, avoiding shifting load onto DBs.
- Pause a failing rollout and preserve healthy serving versions if versions are compatible.
- Add instrumentation/runbooks when only symptoms exist without clear data.

### 15.2. Network Options

- Remove broken backends from LB/traffic in a controlled manner after verifying surviving zone capacity.
- Apply the narrowest fix to routes, DNS, firewalls, NetworkPolicies, or mesh configurations.
- Use pre-designed fallback paths when a zone/endpoint fails.
- Account for TTLs and resolver caches before expecting DNS changes to take immediate effect.
- Avoid opening firewalls to "allow all" or disabling mTLS arbitrarily to cure timeouts.

### 15.3. Storage Options

- Restore read/write paths or reduce I/O load per the data service's runbook.
- Fail over leaders/replicas when consensus/fencing and acceptable RPO exist.
- Restore from backups/snapshots only after evaluating recent data, consistency, and approval authority.
- Reconcile transactions/queues if timed-out requests may have committed.
- Never delete PVCs/PVs, reset quorum, force-detach storage, or run two writers concurrently "just to test."

### 15.4. Orchestration Options

- Fix selectors/ports/topology/taints/affinity after reading accurate scheduler state.
- Restore valid capacity/quotas before scaling replicas in bulk.
- Pause rollouts or use deployment fallbacks if the control plane is impaired.
- Preserve the current data plane when management APIs fail, avoiding unobservable changes.
- Treat PDBs as protection for applicable voluntary disruptions, not a cure for node outages.

### 15.5. Action Risk Matrix

| Action | When to Consider | Must Verify First |
| --- | --- | --- |
| **App rollback** | New version cohort fails, data compatibility remains safe | Config/schema, traffic, verification method |
| **Traffic shift** | LB/zone impaired and alternative targets exist | Headroom, downstream DB, data, rollback |
| **Scale pods/nodes** | Proven capacity shortage | Quotas, budgets, placement, dependency limits |
| **Edit NetworkPolicy** | Legitimate flow proven denied by a rule | Scope, security review, re-observation |
| **Restart process/pod** | Valid runbook and plausible cause | Stateful role, replica count, PDB, in-flight operations |
| **Replace VM/node** | Host confirmed dead and workload recreatable | Volumes, storage writers, fencing, capacity |
| **Storage failover** | Primary unresponsive and product procedures support it | Quorum, lag, RPO, fencing, and approver |
| **Hold and monitor** | Low impact, safe auto-recovery underway | SLIs, deadlines, spread risk, clear owner |

**There is no "restart everything" option in default triage.** Every change needs one lead operator, an execution log, and stop or reversal conditions.

## 16. When the Failing Layer Remains Uncertain

In real incidents, evidence can appear contradictory:

- App logs report DB timeouts, yet DB team reports fast SQL queries.
- Cloud status page is green, yet one AZ suffers packet loss.
- Pods are Ready, yet payment synthetics fail.
- PV is Bound, yet storage logs report I/O retries.
- `kubectl` fails, yet customer SLIs remain normal.

Do not force a team to "claim blame" just to assign coordination. The IC can hold an explicit interim status:

> **Provisional diagnosis:** Client→LB path connects properly; requests reach the application; 40% of calls from app in AZ B to the database time out. Root cause unverified. Two tracks running in parallel: AZ B→DB network and storage/DB backend latency. No evidence of code bug in recent release. Proposed mitigation: reduce traffic from AZ B if A/C have capacity, coordinated by Network and App owners. Next update per announced cadence.

### 16.1. Explicit Certainty Language

- **Verified:** backed by at least one reliable direct source and valid check.
- **Strong evidence:** multiple independent sources align, though short of absolute proof.
- **Hypothesis under test:** plausible, needing a discriminating check.
- **Unknown:** data missing; do not fill gaps with speculation.
- **Ruled out within scope:** applies only to tested cohorts/vantage points, not claimed system-wide.

This habit improves communication and prevents incoming shifts from repeating ungrounded conclusions.

## 17. Case Study: One HTTP 503 with Four Different Origins

**Hypothetical scenario:** Production Payment API runs on Kubernetes across three AZs. Some requests return `503`. The team has SLI dashboards, distributed tracing, LB metrics, cluster events, and DB telemetry. No initial root cause is confirmed.

### 17.1. Branch A – Application Fault

- After rolling out `v2`, only `v2` pods return 503 across AZ A/B/C.
- Traces show requests reaching the handler and failing due to undersized pool configuration or error-handling logic in `v2`.
- `v1` pods in the same zones and using the same dependencies succeed on equivalent requests.
- Strong hypothesis: application/config change, not network-wide failure.
- Mitigation: halt rollout, rollback/canary per policy if compatible, re-measure SLIs.

**Pitfall to avoid:** if `v2` was placed solely in AZ B, version and zone are **confounded**; run proper control comparisons before concluding.

### 17.2. Branch B – Network/Ingress Fault

- LB emits 503s while app logs **show no corresponding requests**.
- EndpointSlices show valid targets and readiness in metadata, yet ingress routes/NetworkPolicies/mesh fail to deliver traffic to pods.
- Internal `curl` from an approved vantage point succeeds; edge requests fail.
- Mitigation: fix routing/endpoints or shift targets safely, monitor SLIs.

**Caveat:** "no logs" could reflect sampling or a broken logging backend; check LB traces/request IDs before concluding requests never reached the app.

### 17.3. Branch C – Storage Fault

- Requests reach the app; traces link 503s to database call timeouts.
- DB host is running, yet disk I/O latency/`fsync` is high; storage backend reports degraded.
- App connection pool exhaustion is a **consequence** of slow DB, not necessarily the root cause.
- Mitigation: Data/Storage SME protects the write path, applies valid load shedding or follows runbook recovery, checks data and queues.

**Caveat:** network faults to the DB can also lengthen query spans. Collect DB-side I/O and network evidence from the exact same timeframe.

### 17.4. Branch D – Orchestration Fault

- New rollout specifies `desired=8` pods, yet only `available=2`.
- Multiple pods sit `Pending` due to resource shortages/taints/volume placement, or readiness leaves very few endpoints.
- LB lacks healthy targets; 503s spike at peak traffic.
- Mitigation: resolve capacity, scheduler constraints, or pause rollout safely; do not restart the two serving pods.

**Caveat:** scheduler events prove pods cannot be placed, yet the underlying cause may be quota, affinity, or AZ loss; do not label it a "scheduler bug" when the scheduler is accurately enforcing missing-node policies.

### 17.5. Four-Branch Comparison Table

| Measurement Point | App Issue | Network/Ingress | Storage/Data | Orchestration |
| --- | --- | --- | --- | --- |
| Requests reach app? | Usually yes | Possibly no | Usually yes | Few/none due to endpoints |
| App logs/traces | Logic/version exceptions | Missing requests or upstream errors | Downstream I/O timeouts | Request capacity/scheduling symptoms |
| LB targets | May be healthy | Routes/probes may be wrong | May look healthy initially | Healthy target count short |
| Pod/node status | Healthy or crashing | Usually healthy | May stay Ready despite data faults | Pending/NotReady/rollout mismatch |
| DB/storage metrics | Usually healthy | Usually healthy | Abnormal I/O/quorum/lag | Usually healthy |
| Discriminating test | Same-zone version comparison | Edge vs internal path | DB-side I/O vs network RTT | Scheduler/PVC/placement events |
| Example mitigation | Version rollback | Fix route | Recover per DB runbook | Scale/fix placement |

Each branch is an **independent simulated scenario**, not four simultaneous conclusions for one incident.

## 18. Synthesis Case Study: Payment Timeouts After Node Outage

### 18.1. Background

At **02:10 ICT**, several nodes in AZ B stop answering heartbeats; Payment API error rates rise and customers see timeouts. Remaining pods in AZ A/C can still serve; the database runs three voting members, one per AZ. The provider has not reported an incident. The on-call team receives a Sev1 page per hypothetical policy.

### 18.2. Illustrative Timeline

| Time ICT | Evidence | Conditional Inference | Decision |
| --- | --- | --- | --- |
| **02:10** | Payment synthetics fail, SLI drops | User-facing impact verified | ACK, open incident/IC |
| **02:13** | Several B nodes `Unknown` | B has issues, hosts not proven dead | Network/Platform investigate, do not delete nodes |
| **02:16** | LB still routing partially to flapping B targets | Zone-scoped serving path fault | Check healthy targets and A/C headroom |
| **02:19** | Apps in A/C still processing; DB A/C retain quorum per cluster metrics | Basis to keep write path, keep checking consistency | Data SME monitors, no force-promote |
| **02:22** | Network probes show B→DB lost connectivity, DNS in A/C healthy | Strong evidence of network failure domain | Propose traffic shift off B |
| **02:26** | A/C verified able to carry load within guardrails | Can reduce impact via controlled routing | IC confirms operator, shift traffic gradually |
| **02:31** | HTTP 5xx drops, retry queue grows | Partially mitigated; data obligations remain | Continue monitoring backlog/transactions |
| **03:00** | B pods still `NotReady`, A/C user SLIs stable | Red nodes do not equal ongoing user outage | Check recovery criteria and redundancy risk |
| **03:40** | Provider confirms AZ B network issue and begins recovery | Network-layer cause gains certainty | Do not rush traffic back to B |
| **05:15** | Synthetics, DB correctness, queues meet hypothetical criteria | Eligible for recovery review per policy | IC updates status, assigns open-work owners |
| **Next shift** | B inspected for network, volumes, workloads, capacity | Failback is a separate change | Runbook, canary, rollback, and accountable owner |

Timestamps are **fictional training figures**, not defining any provider's RTO or SLA.

### 18.3. Why Not Conclude "The App Is Broken"?

App timeouts are the end-of-path symptom; node control loss, broken B→DB connectivity, and misrouted LB traffic coexist. Rolling back the app alone:

- Would not fix networking in B.
- Adding pods in B might increase errors.
- Risks colliding with other responders adjusting routes concurrently.
- Leaves backlog and timed-out-but-committed transactions unreconciled.

### 18.4. Why Not Delete All Nodes in B?

`Unknown` can result from a partition. If a node still runs a database writer or holds an attached volume, forced deletion can cause a **dual writer**. Verify data quorum/fencing and follow dedicated node/VM replacement procedures once evidence suffices.

### 18.5. Handover If Spanning Shifts

The incoming shift needs:

- User SLIs, affected zones, and last update timestamp.
- Verified facts and insufficiently proven hypotheses.
- LB/traffic shift status, target counts, healthy-zone capacity.
- Quorum/replication/volume status and transaction/queue risks.
- Changes made, operators, rollbacks, and stop conditions.
- Incident ID, IC, technical lead, SMEs, provider ticket, and update schedule.
- Open items, acknowledged owners, and failback verification schedule.

## 19. Common Mistakes and How to Avoid Them

| Mistake | Why It Is Dangerous | Better Practice |
| --- | --- | --- |
| **"503 = code bug"** | 503 can come from gateways, network targets, pools, or storage | Identify status origin and request path |
| **"Can ping = healthy network"** | ICMP differs from TCP/TLS/HTTP with different routes/ACLs | Test the actual protocol/port/vantage point |
| **"Cannot ping = machine dead"** | ICMP blocked or network partition | Combine guest/host/cloud/network telemetry |
| **"Node NotReady = should delete"** | Node may still run with stateful writers | Verify control/data planes and fencing |
| **"Pod Running = healthy service"** | Readiness/endpoints/user transactions can still fail | Use end-to-end synthetics and SLIs |
| **"PVC Bound = healthy data path"** | Binding does not mean mounted or succeeding transactions | Check Pod/CSI/OS/DB evidence |
| **"`kubectl` timeout = all apps dead"** | May only affect API server/control plane | Check external SLIs and LB/data-plane telemetry |
| **"Restarting everything fixes it"** | Causes secondary outages, clears caches and state | Scope fault and pick low-risk actions |
| **"Deploy rollback is always right"** | Fault could be network/DB or irreversible migration | Check cohorts, data, and compatibility |
| **"3 replicas = AZ fault-tolerant"** | All replicas may sit in the same zone/node | Verify actual placement and capacity |
| **"Low CPU = healthy DB"** | I/O bottlenecks, locks, or lost quorum can still occur | Check read/write transaction metrics and storage |
| **"5xx dropped = incident over"** | Queues, duplicate/lost transactions, and redundancy may remain broken | Verify data, backlog, and failure readiness |
| **"Green provider status = no outage"** | Status posts lag or exclude tenant scope | Correlate with tenant/service evidence |
| **"Change multiple things to go faster"** | Cannot attribute outcomes, increases blast radius | One operator/change, guardrails, timeline |

## 20. Layered Diagnosis Runbook Template

Below is a Markdown structure teams can adapt to actual tooling, permissions, and architecture. Never place tokens, PII, or credentials in broadly shared documents.

~~~markdown
# Layered incident triage — <service / environment>

## 1. Incident Info
- Incident ID, severity, timestamp with timezone:
- SLIs/user journeys and impact scope:
- IC, technical lead, primary/backup, and communication channels:
- Snapshot time, dashboards/traces/alerts:

## 2. Request Path
- Client → DNS → LB/Ingress → Service/Pod/VM:
- App → dependencies → storage/database/queue/vendors:
- Vantage points tested and results:
- Verified facts / unknowns:

## 3. Four-Layer Analysis
| Layer | Signals | Evidence | Hypothesis | Discriminating Test | Owner |
| --- | --- | --- | --- | --- | --- |
| App | ... | ... | ... | ... | ... |
| Network | ... | ... | ... | ... | ... |
| Storage/Data | ... | ... | ... | ... | ... |
| Orchestration | ... | ... | ... | ... | ... |

## 4. Shared Dependencies and Recent Changes
- DNS/IAM/KMS/certs/registry/mesh/control plane:
- Deploys/configs/DB migrations/network changes:
- Zone/node/version/tenant/endpoint cohort comparison:

## 5. Safety Protections
- Stateful workloads, writers, quorum, volume locality, fencing:
- Capacity/quotas, LB targets, and rollback feasibility:
- Permissions and approvers for high-risk changes:
- Actions prohibited until sufficient evidence exists:

## 6. Mitigation and Observation
- Plan, hypothesis, and success criteria:
- Operator, approval, guardrails, stop conditions:
- Change timeline + before/after SLIs:
- Dependencies, data correctness, and backlog:

## 7. Recovery
- When mitigated? When recovered?
- End-to-end/DB/queue/network/control plane metrics:
- Remaining risks, failback, and owners:
- Update cadence, stakeholder communications:
- Postmortem/action items and review timing:
~~~

### 20.1. Example of Recording a Good Hypothesis

> **H-NET-03:** 40% payment timeouts occur only when apps in AZ B call the DB. Evidence: request traces and network probes from AZ B at matching timestamps; same app version in A/C shows no errors. Unknown whether the DB server has separate I/O degradation. Next test: compare TCP connects/retransmits and DB-side latency from authorized vantage points. Do not force-replace DB nodes before checking quorum/fencing. Owner: Network SME; update checkpoint per IC.

This statement **separates knowns from unknowns**, enabling another team to continue investigating across shift handovers.

## 21. Routing and Action-Limit Pseudo-Policy

The snippet below **only illustrates thinking**, not a ready-to-apply configuration for Kubernetes, Alertmanager, or cloud platforms.

~~~yaml
# PSEUDO-POLICY — training only, do not use as production config.
service_id: payment-api
environment: production
incident_module: DEVOPS_INCIDENT_MANAGEMENT

detection:
  prefer_user_facing_sli: true
  include_data_correctness: true
  collect_independent_vantage_points: true
  correlate_by: [service, environment, region, az, version]

triage:
  maintain_hypotheses:
    - application_code_or_configuration
    - network_dns_tcp_tls_lb_cni
    - storage_volume_database_queue
    - orchestration_scheduler_controller_node
    - shared_dependency
  do_not_conclude_from_single_symptom: true
  record_evidence_and_disproving_tests: true

incident_command:
  assign_ic_by_impact_policy: true
  preserve_service_owner: true
  escalate_to_specialists_as_needed: true
  distinguish_no_ack_from_functional_escalation: true

safety:
  do_not_delete_stateful_pod_or_volume_by_default: true
  check_quorum_writer_fencing: true
  protect_credentials_and_customer_data: true
  require_one_operator_per_stateful_change: true
  require_guardrail_stop_condition_and_rollback: true

mitigation:
  prefer_small_verified_changes: true
  check_surviving_capacity_and_dependencies: true
  monitor_effect_on_user_sli_and_data: true

recovery:
  verify_end_to_end_customer_journey: true
  verify_database_and_queue_correctness: true
  preserve_open_work_owner: true
  failback_separately_with_checks: true
~~~

## 22. Layered Drill and Verification Matrix

Tests should run via **tabletop exercises, staging, sandboxes, or approved failure injection**. Never cause a production outage "to see what happens" without blast-radius limits and stop controls.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| **LY01** | App v2 fails on one endpoint, v1 healthy | Isolate app/version via same-network cohort |
| **LY02** | HTTP 503 because LB has no healthy targets | Do not blame app 503 if requests never reached app |
| **LY03** | HTTP 503 emitted by app handler | Read logs/traces where code fails, remediate app |
| **LY04** | DNS queries fail in only one namespace | Distinguish DNS resolver/config/network policy |
| **LY05** | DNS works from admin laptop but fails in pod | Never use one vantage point to claim global health |
| **LY06** | TCP connects but TLS handshake fails | Separate certificate/SNI/trust from TCP routing |
| **LY07** | TCP connect timeout in AZ B while A healthy | Scope network path by zone; investigate partition |
| **LY08** | Read timeout caused by slow DB I/O | DB/storage evidence verified, not just app logs |
| **LY09** | DB timeout due to app connection pool | Separate pool exhaustion from actual DB backend |
| **LY10** | PVC Bound yet CSI mount fails | Do not treat Bound as recovered storage |
| **LY11** | Zone-bound volume cannot attach to new node | Detect topology, avoid unsafe force-detach |
| **LY12** | Old DB primary only lost control-plane link | Prevent dual writer, check fencing/quorum |
| **LY13** | Pod Pending due to insufficient CPU | Scheduler event pinpoints missing capacity, do not restart app |
| **LY14** | Pod Pending due to taint/affinity | Identify constraint, do not blindly add nodes |
| **LY15** | ImagePullBackOff due to registry auth | Do not confuse with app crash or dead node |
| **LY16** | Pod Running yet readiness false | Do not declare healthy based on Running phase |
| **LY17** | Misconfigured liveness probe triggers restart loop | Check probe config and dependencies, avoid blind rollback |
| **LY18** | API server fails, data plane stays green | Identify control-plane outage and inability to scale |
| **LY19** | CNI fails after node upgrade | Separate pod sandbox/networking from app code |
| **LY20** | Service selector/targetPort wrong | Endpoints and route evidence point to orchestration config |
| **LY21** | NetworkPolicy denies calls to queue | State source/dest/port/decision, apply minimal fix |
| **LY22** | Database loses quorum while pods stay Running | Do not use pod phase as data-health criterion |
| **LY23** | Capacity exhausted when one AZ fails | Check quotas, downstream systems, and traffic-shift guardrails |
| **LY24** | Multiple services fail simultaneously from IAM/KMS | Identify shared dependency rather than separate bugs |
| **LY25** | Metrics backend loses data | Never treat missing metrics as healthy; use independent synthetics |
| **LY26** | Timed-out request still committed transaction | Reconcile idempotency; avoid duplicate retries |
| **LY27** | App rollback fails to fix network outage | Observe results and shift hypothesis instead of repeating restarts |
| **LY28** | New critical alert arrives while IC coordinates | Separate backup/responder handles it; do not suppress because an incident is open |
| **LY29** | Incident spans across shift handover | Handover of IC/technical lead/risks with ACK; new alerts still have primary |
| **LY30** | HTTP success recovers while data backlog persists | Do not close recovery without data owner |
| **LY31** | Provider status green while tenant fails | Trust user/service evidence and open provider ticket |
| **LY32** | Storage API fails while app instances healthy | Distinguish healthy compute from unhealthy data path |
| **LY33** | Retry storm saturates downstream | Recognize amplification secondary fault, apply safe bounds |
| **LY34** | Network/DNS issue and rollout coincide | Control comparison rules out false temporal blame |
| **LY35** | Mitigation change worsens Sev1 | Guardrails trigger safe stop/rollback |

### 22.1. Evidence to Preserve from Drills

- Scenario ID, service, environment, simulated failure domain, and timezone timestamp.
- Before/after state at every layer: client, LB, app, network, storage, controller.
- Hypotheses, evidence sources, control checks, and eliminated causes.
- Alert responder, IC, SMEs, role assignments, and read-back timestamp.
- Diagnostic commands used, permissions, and security constraints.
- Any state-changing steps, operators, guardrails, outcomes/rollbacks.
- SLIs, transaction correctness, data backlog, and post-mitigation behavior.
- PASS/FAIL/BLOCKED outcome, root reason, improvement owner, and retest date.

**"Failed" tests must be recorded honestly.** If staging does not reflect production topology, note the limitation; never use a simplified demo to claim "immune to all network/storage outages."

## 23. Metrics for Evaluating Diagnosis Speed and Safety

| Metric | Goal | Interpretation Limits |
| --- | --- | --- |
| **Time to detect customer impact** | Early detection of lost SLIs/end-to-end flows | Depends on monitoring independence |
| **Time to qualified ACK/engagement** | Appropriate responder begins triage | `Delivered` does not equal ACK |
| **Time to first discriminating evidence** | Obtain evidence separating hypotheses, not mere symptoms | Avoid forcing conclusions without enough data |
| **Wrong-layer intervention count** | Detect actions on unrelated layers increasing risk | Never blame individuals; examine runbooks/observability |
| **Time to mitigation** | User impact reduced | Not identical to node Ready or pod Running |
| **Time to verified recovery** | Service and data meet criteria | Data verification may finish long after HTTP |
| **Critical ownership gaps** | Time important alerts/tasks sit unowned | Never exclude no-ACK incidents from denominator |
| **Rollback/abort on guardrail** | Measure change safety | Stopping on time can be a success, not a failure |
| **Repeat incidents by failure mode** | Spot recurring faults lacking fixes | Requires consistent taxonomy/labels |
| **Runbook and drill coverage** | Failure modes tested and owned | Test count alone does not prove quality |
| **Stateful unsafe-action near misses** | Flag risks of improper deletes/force-detaches | Blameless review prioritizing technical guardrails |

### 23.1. Illustrative Formulas

~~~text
Time to first discriminating evidence =
    First timestamp with evidence sufficient to eliminate/select a hypothesis
    - Recorded triage start timestamp

Verified recovery latency =
    Timestamp when IC/authorized lead verifies recovery criteria
    - Recorded impact start timestamp
~~~

No universal threshold fits all systems. When exact impact onset is unknown, record an **estimated range and confidence** rather than fabricating precision.

## 24. Blameless Postmortems Along the Causal Chain

After an incident, the goal is not proving whether the "app team" or "platform team" was wrong. Reconstruct the chain of events:

1. How were users affected? What metrics and evidence?
2. Which component failed first according to trustworthy data?
3. Through which layers did the fault propagate? E.g., DNS → app dependency timeout → pool exhaustion → HTTP 503.
4. Which systemic conditions prevented tolerating the initial fault? Single-AZ, missing headroom, bad probes, no-ACK?
5. Which decisions reduced impact? Which increased impact, and **why did those choices make sense at the time given system context**?
6. What observability was missing that caused responders to pick the wrong layer? Traces, network flows, DB metrics, controller events?
7. Which runbooks, guardrails, permissions, and coordination mechanisms need fixing?
8. Do on-call schedules, SME coverage, emergency call trees, or shift relief need improvement?
9. Do remaining data/customer obligations have owners and completion criteria?
10. Which actions have **owners, deadlines, retests, and effectiveness criteria**?

### 24.1. Sample Action Items

| Finding | Improvement | Verification |
| --- | --- | --- |
| LB 503 misdiagnosed as app 503 | Add LB-generated status metrics and request ID correlation | Edge vs internal path drill |
| Pod Pending due to volume zone | Review topology/CSI runbooks and storage replica design | Controlled zone-outage test |
| Logs missing dependency spans | Add tracing along app→DB path while protecting data | Test distinguishing network vs DB latency |
| One SME paged for every Sev1 | Cross-training, runbooks, appropriate permissions for backups | SME-unavailable drill |
| Premature failback caused new errors | Checklist for data/capacity/canary and owner | Simulated failback drill |
| Provider outage wiped out metrics | Synthetics from independent failure domains | Monitoring-failure drill |

Document technical and organizational conditions; **never use postmortems to fault responders for not guessing right in the first minute**.

## 25. Practice Exercise: Same Symptom, Four Triage Plans

### 25.1. Problem Statement

Production Checkout API returns increasing 503/504 errors starting at 09:10 ICT. The system runs on Kubernetes across AZ A/B. Observations:

- A rollout of version `v3` began at 09:05.
- EndpointSlice shows ready endpoints dropped from 8 to 3.
- Some pods are `Pending`; two pods are `Running` yet fail readiness.
- Customers calling through the public LB encounter errors; some internal requests to healthy pods succeed.
- App logs show both `dependency timeout` and `config invalid` across different pods.
- A stateful workload's PVC is `Bound`, yet events report mount delays in AZ B.
- Database I/O latency metrics are elevated, though their link to networking is unclear.
- Cloud controller and scheduler logged events around the same time.

### 25.2. Questions

1. Which data should determine severity rather than raw pod count?
2. Formulate at least **four hypotheses across different layers** from the facts.
3. Why is the `v3` rollout an important clue without proving root cause?
4. `EndpointSlice` retains three ready targets: what does this prove and what does it not prove?
5. What control test distinguishes a broken LB route from a failing app handler?
6. At which layer must `PVC Bound` and mount delays be investigated next?
7. How do you distinguish slow DB I/O from packet loss on the network to the DB?
8. If a stateful pod in AZ B holds a writer, what must be verified before replacing it?
9. Name three candidate mitigations along with their guardrails.
10. Which roles should join Incident Command if impact is Sev1?
11. Once 503s drop, what must be verified before declaring recovery?
12. Write a stakeholder update **without asserting an unverified cause**.

### 25.3. Solution Guide

**1. Severity:** measure failed valid transaction rate, latency, affected customer scope, data risk, and cascade potential; apply severity policy.

**2. Hypotheses:** app `v3` config/logic fault; ingress/LB endpoint/routing fault; storage mount/DB I/O degradation; scheduler missing capacity/topology; AZ B-to-DB network issue; potentially multiple concurrent causes.

**3. Rollout:** close timing creates reasonable suspicion, yet requires same-zone/version/endpoint comparisons and checking shared infrastructure events. Never equate correlation with causation.

**4. EndpointSlice:** indicates three endpoints recorded/published as ready for routing under current policy; does not prove those three pods process transactions properly or that the LB has synced routes.

**5. Control comparison:** inspect public LB request IDs and gateway error origins; hit an approved internal idempotent endpoint; compare traces/logs and healthy targets. Avoid generating real transactions during tests.

**6. Storage:** inspect Pod events, CSI attach/mount, PV topology, node/VM/OS I/O, storage provider health, and DB correctness; do not force-detach.

**7. DB:** compare dependency spans, per-AZ TCP/RTT/retransmissions, and DB-side queue/IOPS/latency/quorum in the same timeframe. Elevated server-side I/O metrics are key evidence, yet concurrent network issues remain possible.

**8. Stateful:** assess leader/quorum, last committed state, fencing, access modes, whether old writer still runs, and data consistency. Follow runbooks and proper approvals.

**9. Mitigations:** pause/roll back canary `v3` if schema-safe, adjust LB targets if routing is verified wrong and capacity suffices, resolve scheduling/capacity once `Pending` cause is known; if storage/DB is failing, follow the data runbook. Each option requires its own operator, stop conditions, data checks, and rollback.

**10. Roles:** IC, service lead, app, network/ingress, storage/DB, platform/scheduler, communications, and scribe; engage provider if evidence sits outside local visibility.

**11. Recovery:** SLIs, end-to-end synthetics, DB/queue correctness, data/backlog, capacity/redundancy, alerts/routing, and policy stability duration; assign owners to open items.

**12. Example:** "Checkout API is experiencing elevated error rates and latency since 09:10 ICT. We have verified a reduction in serving endpoints and are concurrently investigating application, orchestration, and storage signals. The team is evaluating controlled impact-reduction measures; final root cause is not yet verified. Next update per IC schedule."

### 25.4. Evaluation Criteria

Work passes if:

- Causes are never concluded from **a single error code, pod status, or deployment event**.
- Evidence and control tests are provided across **app/network/storage/orchestration**.
- Control plane/data plane boundaries are respected and unverified items flagged.
- No commands destructively wipe stateful volumes/writers or overly broaden network policies.
- **Owners, IC, guardrails, and stakeholder updates** are present.
- Recovery is declared only after verifying **users, data, and remaining risks**.

## 26. On-Call Shift Checklist

### Initial Analysis

- [ ] Alert/incident ID, timestamp, and ACK responder recorded.
- [ ] Impact measured via **SLIs and user journeys**, not just pod/node states.
- [ ] Request path diagram and key dependencies mapped.
- [ ] Symptoms, proximate causes, hypotheses, and verified facts separated.
- [ ] Vantage point/zone/version/time recorded for each measurement.
- [ ] Control plane and data plane assessed separately.

### Four-Layer Inspection

- [ ] **Application:** version, code/config, traces, handlers, pools, runtime, rollouts.
- [ ] **Network:** DNS, routes, TCP, TLS, LB, ingress, CNI/NetworkPolicy/mesh.
- [ ] **Storage:** PVC/PV, attach/mount, filesystem, I/O, quorum/replication/data.
- [ ] **Orchestration:** Deployment/StatefulSet, scheduler, endpoints, nodes, autoscaling, control API.
- [ ] Shared dependencies checked: IAM/KMS, DNS, certs, registry, DB.
- [ ] Control comparisons run to distinguish at least top two competing hypotheses.
- [ ] Missing logs or broken monitoring never treated as proof of service health.

### Safe Mitigation

- [ ] IC and workstream owners assigned when impact warrants.
- [ ] One accountable operator per change, with approval/guardrails/rollback.
- [ ] No bulk restarts/deletions while blast radius is unknown.
- [ ] Stateful writer/quorum/fencing checked before altering nodes, pods, or volumes.
- [ ] Capacity and downstream systems checked before traffic shifting or scaling.
- [ ] No tokens, PII, or secrets shared in unauthorized logs/tickets.
- [ ] Critical monitoring never disabled to make dashboards look green.

### Verification and Post-Incident

- [ ] Post-mitigation, re-measure SLIs, end-to-end transactions, and data.
- [ ] Queues/backlog, replication, retries, and remaining risks have owners.
- [ ] Failback has its own plan/canary rather than returning load just because nodes turn green.
- [ ] On-call/backups cover new incoming alerts if the incident spans shifts.
- [ ] Update cadence separates known facts from unknowns.
- [ ] Timeline preserves hypotheses, decisions, and experiment outcomes honestly.
- [ ] Improvement tickets cover runbooks, alerts, tracing, topology, and failure-mode drills.
- [ ] Postmortem focuses on **systemic conditions and decision context**, never blaming individuals.

## Summary

Distinguishing application errors from network, storage, and orchestration layer failures is not a guessing contest over "which team has to fix it." The exact same HTTP 503 can originate from an app handler, an ingress lacking targets, degraded database I/O, or a deployment short on replicas. The key is **mapping the request path, knowing where each measurement sits, comparing across version/zone/vantage point, and continuously updating hypothesis certainty**.

A reliable response process is **ACK → measure impact → Incident Command by severity → multi-layer evidence-based diagnosis → safe tests → guarded mitigation → end-to-end and data verification → blameless runbook/postmortem improvements**. By preserving ownership, decision authority, responder rest, and backup contact paths, operations teams can resolve complex incidents without introducing new outages from intervening at the wrong layer.
