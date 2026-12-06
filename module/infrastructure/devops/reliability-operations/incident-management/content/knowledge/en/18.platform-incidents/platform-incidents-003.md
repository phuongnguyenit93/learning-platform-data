# Inspecting Pods, Rollouts, the Scheduler, and Services in Kubernetes

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain the relationships among **Pod, container, ReplicaSet, Deployment, StatefulSet, DaemonSet, scheduler, node, Service, EndpointSlice, and Ingress/Gateway** along a user request's serving path.
- Distinguish **desired state**, **observed state**, `Ready` and `Available` conditions, rollout progress, and **actual transaction serving capability**.
- Read and interpret `Pending`, `ContainerCreating`, `ImagePullBackOff`, `CrashLoopBackOff`, `OOMKilled`, `Terminating`, `NotReady`, and Deployment conditions without assuming a single root cause.
- Inspect stuck rollouts, drops in ready replicas, configuration/selector changes, scheduling errors, resource limits, quotas, node affinity/taints, and topology spread.
- Inspect the chain **Service → EndpointSlice → Pod → application port → Ingress/Gateway/load balancer**, separating Kubernetes metadata faults from networking or application faults.
- Perform **primarily read-only** investigation steps with `kubectl` and dashboards, recording evidence to select a testable hypothesis.
- Recognize risky actions such as rollback, scale, restart, delete, drain, force-deleting Pods, or altering Service selectors; propose them only with proper authority, guardrails, and data checks.
- Triage impact, coordinate **Incident Command**, escalate to specialists, mitigate, and verify recovery using SLIs, user journeys, data state, and backlog.
- Build runbooks, drills, and **blameless** postmortems to make Kubernetes incident response faster and safer over time.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The overall goal of the module is building service incident management capability from **detection, impact triage, Incident Command, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvements, and response drills**. Kubernetes is a multi-layered orchestration system; seeing a Pod turn green does not mean the entire service has recovered.

> **Principle:** `Pod Running` only reflects one facet of Pod lifecycle; `Deployment Available` is a controller condition; a `Service` having an address does not guarantee usable endpoints; a successful `kubectl rollout status` does not prove customer transactions work. Always **correlate orchestration status with SLIs and end-to-end request paths** before declaring an incident mitigated or recovered.

## 1. Map of Components to Inspect

A request to a service deployed on Kubernetes typically involves both the **data plane** and **control plane**.

~~~mermaid
flowchart LR
    U["Client / synthetic test"] --> D["DNS"]
    D --> L["External LB / Ingress / Gateway"]
    L --> S["Kubernetes Service"]
    S --> E["EndpointSlice / backend discovery"]
    E --> P1["Pod on Node A"]
    E --> P2["Pod on Node B"]
    P1 --> DB["Database / Queue / Storage"]
    P2 --> DB
    DEP["Deployment / ReplicaSet"] -. "Declares and maintains Pods" .-> P1
    DEP -. "Declares and maintains Pods" .-> P2
    SCH["Scheduler"] -. "Selects node" .-> P1
    SCH -. "Selects node" .-> P2
    CP["API server + controllers"] -. "Manages desired state" .-> DEP
~~~

### 1.1. Role of Each Component

| Component | Function | Signs When Experiencing Issues |
| --- | --- | --- |
| **Pod** | Deployment unit holding one or more containers sharing networking and certain resources | `Pending`, containers not running, readiness unmet, restarts |
| **Container/runtime** | Executes the application process | Crashes, OOM, image errors, config, probes |
| **Deployment** | Manages rollouts and replicas of typically replaceable workloads | Missing `Ready`, slow `Updated`, `Progressing=False` |
| **ReplicaSet** | Maintains Pod counts from a template; Deployment typically manages multiple ReplicaSets during rollouts | New ReplicaSet fails to create enough Pods, old ReplicaSet retains Pods |
| **StatefulSet** | Manages Pods with stable identity and usually attached data | Pod ordering, PVCs, identity, replication, and writer/quorum |
| **DaemonSet** | Runs Pods across matching nodes | Nodes missing network/logging/monitoring agents |
| **Scheduler** | Picks suitable nodes for unassigned Pods | `FailedScheduling`, insufficient resources, taints, affinity, topology |
| **Node/kubelet** | Runs containers, reports Pod/node status | `NotReady`, runtime/CNI/CSI errors, node pressure |
| **Service** | Access abstraction and backend selection per configuration | Wrong selector/port, missing endpoints, traffic hitting wrong targets |
| **EndpointSlice** | Represents groups of backend addresses, ports, and conditions | No eligible endpoints, stale/unready endpoints |
| **Ingress/Gateway** | Traffic entry policies and corresponding HTTP/TLS routes | Misconfigured DNS/LB/TLS/host/path/port/backend routes |
| **CNI/CSI** | Pod networking layer and storage integration | Cannot create network sandbox, cannot attach/mount volumes |
| **HPA/node autoscaler** | Requests scaling Pods or node capacity per signals/config | Fails to scale, insufficient quota/capacity/metrics |

### 1.2. Three States to View Separately

1. **Desired:** target configuration, e.g., Deployment expects eight replicas.
2. **Observed:** what controllers/nodes created and report, e.g., only five Pods Ready.
3. **Service outcome:** are user requests/transactions succeeding, is data accurate, and does latency meet SLOs?

A Deployment with all eight Pods Ready can still fail transactions due to database, Service selector, TLS, or LB faults. Conversely, the Kubernetes API server may temporarily lose connectivity while existing Pods **keep serving requests**; that is a management incident requiring risk assessment, not automatic proof of a user outage.

## 2. Impact Triage and Choosing Investigation Scope

Before running dozens of `kubectl` commands, assess **service impact**.

### 2.1. First-Minute Questions

- Is this cluster **production, staging, or a test environment**? Which namespace and service ID?
- Which user journeys are failing: access, checkout/payment, data writes, or queue processing?
- How have success/latency SLIs and per-region/zone synthetics changed?
- Is serving capability completely lost, or is only redundancy/capacity reduced?
- Is there a risk of **data loss, duplication, corruption, or uncommitted writes**?
- Did impact begin near a deployment, Ingress change, node upgrade, storage change, or policy update?
- Is there an **ACKed responder and owner** for the incident, and is an IC needed per severity policy?
- Do monitoring, the Kubernetes API, and paging channels share the same failure domain?

A `CrashLoopBackOff` Pod in staging does not equal Sev1. A Deployment showing `Available=True` while all payment transactions are rejected may be Sev1 under policy, even while Pods appear green.

### 2.2. Impact Map

| Observation | Questions to Confirm | Direction |
| --- | --- | --- |
| One replica fails, user SLIs normal | Does headroom remain, does Pod hold unique state? | Triage at appropriate level, monitor redundancy |
| All app Pods not Ready | Do backends have any healthy endpoints, are all user flows lost? | Page service/platform owner; consider incident |
| Rollout stuck while old replicas still serve | Risk of losing scaling or future deploy capability? | Freeze new changes, analyze rollout |
| Scheduler cannot place new Pods | How long can existing Pods carry load, why is capacity missing? | Platform/on-call and capacity review |
| Service has no Ready endpoints | Which selector, Pod readiness, port, or controller is wrong? | Inspect Service/EndpointSlice/Pods concurrently |
| Ingress returns 503 while internal calls succeed | LB/Ingress/path/TLS or routing fault? | Network/Gateway SME |
| StatefulSet/PVC unavailable | What are quorum/writer, volume topology, RPO, and data state? | Data/Storage SME, avoid force-delete |
| Kubernetes API fails while traffic runs | Are rollouts/scaling/repairs blocked, how much capacity remains? | Control-plane incident/risk assessment |

### 2.3. Three Different Types of Escalation

- **No-ACK escalation:** primary fails to acknowledge alert → backup/last-resort per timer.
- **Functional escalation:** responder is engaged yet needs specialists in scheduler, CNI, CSI, database, gateway, or valid permissions.
- **Authority/management escalation:** must decide on capacity costs, impact scope, data risks, or accepting degraded mode.

The **Incident Commander (IC)** coordinates when criteria are met; the IC does not automatically hold authority to approve any production change or accept data loss.

## 3. Verifying Cluster, Context, Namespace, and Permissions Before Triage

One of the costliest investigation errors is **reading real symptoms in the wrong cluster or wrong namespace**.

### 3.1. Target Identification

~~~bash
# Read-only command: confirm active cluster/context.
kubectl config current-context

# When authorized: list namespaces to avoid wrong target.
kubectl get namespaces

# Inspect Deployments/Pods in verified namespace.
kubectl get deployments -n <namespace> -o wide
kubectl get pods -n <namespace> -o wide
~~~

Values in `<...>` are placeholders for real names; do not copy literally into a shell. When tools use multiple kubeconfigs or secondary contexts, verify **cluster name, environment, and incident channel**. Do not switch contexts or run mutating commands until the target is certain.

### 3.2. Identifiers to Record

| Field | Why It Matters |
| --- | --- |
| **Cluster/context** | Avoid inspecting or altering another cluster |
| **Namespace** | Service/Pod/Deployment resources are typically namespaced |
| **Workload name** | Identify which controller owns which Pods |
| **Pod UID** | Distinguish old vs newly recreated Pods sharing similar names |
| **Image digest/tag** | Identify exact running version when tags may be overwritten |
| **Node and zone** | Spot patterns across failure domains |
| **Labels/selectors** | Link Pods to the right Deployment and Service |
| **Timestamp + timezone** | Compare rollouts, pages, node events, and SLIs |
| **Incident/alert ID** | Tie facts into the shared timeline |

### 3.3. Read Permissions and Security

`describe`, `logs`, and `get -o yaml` can expose hostnames, images, environment variables, annotations, or sensitive details depending on setup. Never paste secret values, bearer tokens, passwords, session IDs, or PII into unauthorized chats/tickets.

Do not use `kubectl exec` into production containers as a default probe. If measurements inside a Pod are required, use approved permissions and runbooks; never turn "debugging" into arbitrary access to customer data.

## 4. Understanding Pod Lifecycle Before Interpreting Errors

### 4.1. Pod Phase Differs from the `STATUS` Column in `kubectl get pods`

**Pod phase** is a high-level value such as `Pending`, `Running`, `Succeeded`, `Failed`, or `Unknown`. The **STATUS** column displayed by `kubectl get pods` often reflects container state or waiting reasons, such as `CrashLoopBackOff` or `ImagePullBackOff`; these labels **are not necessarily the Pod phase**.

| Observation | What Can Be Stated Confidently | What Must Not Be Concluded Immediately |
| --- | --- | --- |
| **Pending** | Pod is not yet in full running readiness per lifecycle | Scheduler is the sole component at fault |
| **Running** | Pod is bound to a node and containers were created, some running or restarting | Application is serving business logic properly |
| **Succeeded** | All containers terminated successfully, no restarts | For long-running Deployments, this is a state to keep |
| **Failed** | Pod terminated in failure per lifecycle state | Root cause is known |
| **Unknown** | Control plane cannot obtain reliable Pod status | Node has definitely powered off |
| **CrashLoopBackOff** | A container is crashing and runtime is backing off restarts | A code bug is the only cause |
| **ImagePullBackOff** | Failed to pull image after multiple attempts | Running Pods have a bug |
| **ContainerCreating** | Container/sandbox is being prepared | Only slow image pulling |
| **Terminating** | Resource is undergoing deletion/waiting to terminate | Deletion is safe or the actual Pod process has stopped |

### 4.2. Pod Conditions to Read Alongside

A Pod may report conditions:

- **PodScheduled:** whether the scheduler found a node.
- **Initialized:** whether Pod init steps met their conditions.
- **ContainersReady:** whether relevant containers pass readiness.
- **Ready:** whether the Pod is deemed ready to serve traffic under Kubernetes criteria.
- **DisruptionTarget** or other conditions depending on version/features.

A `Running` Pod with `Ready=False` should normally **not receive Service traffic through standard routing**; however, inspect EndpointSlices, options like `publishNotReadyAddresses`, and actual route behavior. Readiness is a configured signal, not a full customer transaction test.

### 4.3. Owner References and Controllers

Do not edit or delete a Pod managed by a Deployment without recognizing that the **ReplicaSet will recreate it**. To check ownership:

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get replicasets -n <namespace> -o wide
kubectl describe deployment <deployment-name> -n <namespace>
~~~

`Controlled By` in `describe pod` identifies the owning ReplicaSet, StatefulSet, DaemonSet, or Job. Manually created standalone Pods lack the same controller self-healing behavior.

## 5. Pod Cookbook: Observe Before Changing

### 5.1. Basic Inspection Commands

~~~bash
# Overview of readiness, restarts, age, and placement.
kubectl get pods -n <namespace> -o wide

# View labels and separate cohorts by version/track.
kubectl get pods -n <namespace> --show-labels

# Pods scheduled onto a specific node.
kubectl get pods -n <namespace> \
  --field-selector spec.nodeName=<node-name> -o wide

# Conditions, owner, container states, volumes, and events.
kubectl describe pod <pod-name> -n <namespace>

# Read structured status/metadata when genuinely needed.
kubectl get pod <pod-name> -n <namespace> -o yaml
~~~

Use `-o yaml` only in appropriate channels: Pod specs can expose deployment details. **Never read raw Secret values** for routine triage. When verifying config bindings, compare refs/keys/versions per permissions without exposing contents.

### 5.2. Current Logs and Crashed Containers

~~~bash
# Recent logs from an application container.
kubectl logs <pod-name> -n <namespace> \
  -c <container-name> --since=15m --timestamps

# Logs from the previous container run, if retained by runtime.
kubectl logs <pod-name> -n <namespace> \
  -c <container-name> --previous --timestamps

# Inspect events sorted by time in namespace.
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

No logs **does not mean no errors**: a container may die before flushing, logs may exceed retention, the logging pipeline may fail, or requests never reached the app. `--previous` returns data only if the runtime retained the previous instance; history is not guaranteed.

### 5.3. Interpreting Restart Count Correctly

`RESTARTS=12` indicates the number of container restarts observed by Kubernetes; it does not prove **12 independent incidents**. Check:

- Which container restarted, its exit code, and termination reason.
- Restart timestamps, rollout timings, and node changes.
- `OOMKilled`, probe failures, configs/secrets, or dependency startup.
- Whether an init container or sidecar failed.
- How user SLIs were affected across those restarts.

### 5.4. Inspecting Probes

| Probe Type | Primary Purpose | Risk When Misconfigured |
| --- | --- | --- |
| **Startup** | Gives the app adequate startup time before liveness/readiness act | Slow startups get killed prematurely if window too short |
| **Readiness** | Indicates whether container should receive traffic per design | All endpoints removed if shared dependency fluctuates |
| **Liveness** | Decides whether an unhealthy container must be restarted | Restart storms, lost caches, or startup impact |
| **Workload-specific probes** | Sidecar/service mesh or custom checks | Do not directly represent business transactions |

**Do not use liveness as a detector for every downstream error.** If a slow DB causes all liveness probes to fail, Kubernetes can simultaneously restart recovering apps. Align probe design with self-healing, readiness, and actual impact.

## 6. Common Pod States: Hypotheses and Checks

| Symptom | Priority Hypotheses | Evidence to Inspect | Avoid Rushing To |
| --- | --- | --- | --- |
| **Pending / FailedScheduling** | Insufficient CPU/memory requests; taints; affinity; topology; PV | Pod events, scheduler messages, node allocatable | Increasing replicas or restarting Pods endlessly |
| **Pending / PVC unbound** | StorageClass, binding mode, topology, or storage quota | PVC/PV, events, CSI/provider | Force-binding or deleting data-bearing claims |
| **Long ContainerCreating** | CNI sandbox, image pull, CSI mount, secrets | `describe pod`, node events, CSI/CNI logs per access | Blaming app bugs before container starts |
| **ImagePullBackOff** | Missing image/tag, registry auth, DNS/network, rate limit | Events, image reference, registry health | Using unapproved personal credentials |
| **CrashLoopBackOff** | Startup config, app crash, OOM, dependency, probe | `logs --previous`, termination reason, config diff | Restarting entire Deployment "to try" |
| **OOMKilled** | Memory limit, leak, batch size, load spike, sidecar | Container `lastState`, usage/limits, heap/metrics | Raising limits without checking node capacity |
| **Running, Ready=False** | Readiness probe, dependency, port, app not yet serving | Conditions, probe errors, logs, health | Treating Running phase as sufficient |
| **Ready=True yet 5xx** | Routing, app logic, DB/data, LB, TLS, insufficient probe check | Synthetics, traces, SLIs, Service endpoints | Closing incident based on Pod Ready |
| **Long Terminating** | Finalizers, graceful shutdown, volume detach, node partition | Deletion timestamp, owner, finalizers/events | Force-deleting unfenced stateful Pods |
| **Pod Unknown / Node NotReady** | Kubelet, host, network partition, or API connectivity | Node conditions, cloud, LB, app/data metrics | Asserting the machine is powered off |
| **Succeeded / Completed** | Job/batch finished normally | Owner Job/CronJob, exit code, business outcome | Treating Completed as always an error |
| **Evicted** | Node resource pressure and eviction policy | Events, node pressure, requests/limits | Adding replicas while ignoring node pressure |

### 6.1. Discriminating Checks for `CrashLoopBackOff`

When an app container crashes:

1. Identify container name, image, last termination code/reason.
2. Read `--previous` logs if available; never read only the freshly restarted container's logs.
3. Compare Pods with the same image on other nodes/zones.
4. Check ConfigMap/Secret references, command/args, env vars, and recent changes.
5. Check whether probes are actively restarting the container.
6. Check dependency connectivity, disk, memory, and CPU pressure.
7. Conclude a logic bug only once data strongly rules out other causes.

### 6.2. Proving Scheduling Failure Is Not a Runtime Failure

A Pod not yet assigned to a node with a `FailedScheduling` event reporting insufficient CPU **has no running app process to restart**. Fix resource requests, node allocatable capacity, and placement constraints before swapping images.

Conversely, a Pod assigned to a node and stuck in `ImagePullBackOff` does not mean the scheduler stopped working; the scheduler likely completed its job, while the failure lies in the image/runtime path.

### 6.3. Long-`Terminating` Pods Are Especially Hazardous to Data

If a stateful Pod sits on an unreachable node, Kubernetes may display it as terminating while the old process **keeps running**. Force-deleting an API object is not proof the old machine stopped writing. Use appropriate **fencing, quorum, access lease, or host-state verification** runbooks before creating a replacement writer or moving volumes.

## 7. Deployments, ReplicaSets, and Rollout Progress

A Deployment declares a Pod template and desired replica count. When changing the template, the Deployment typically creates a new ReplicaSet and adjusts old/new Pod counts according to its rollout strategy.

### 7.1. Commonly Confused Columns

~~~bash
kubectl get deployment <deployment-name> -n <namespace> -o wide
kubectl describe deployment <deployment-name> -n <namespace>

kubectl get replicasets -n <namespace> -o wide
kubectl get pods -n <namespace> -o wide --show-labels
~~~

| Field/Condition | Interpretation | Must Not Be Mistaken For |
| --- | --- | --- |
| **spec.replicas / DESIRED** | Target number of replicas | Number of Pods actually serving |
| **status.replicas** | Replicas observed by controller in status | All being Ready |
| **updatedReplicas / UPDATED** | Replicas running the new Pod template | All new replicas handling healthy traffic |
| **readyReplicas / READY** | Pods meeting `Ready` conditions | Successful user transactions |
| **availableReplicas / AVAILABLE** | Replicas Ready for at least `minReadySeconds` per Deployment rules | Healthy end-to-end SLIs and data |
| **unavailableReplicas** | Replicas not yet Available per status | All sharing the same failure mode |
| **Progressing** | Whether the Deployment is recording progress | Automatic rollback on deadline expiration |
| **Available** | Whether Deployment meets controller minimum availability | Business endpoints ready for customers |

A Deployment can be `Available=True` while a partial rollout fails, as long as enough old replicas remain serving. This is not a contradiction; **conditions measure different criteria**.

### 7.2. Read-Only Rollout Commands

~~~bash
# View recorded revision history, depending on history configuration.
kubectl rollout history deployment/<deployment-name> -n <namespace>

# Watch progress with a command timeout; does not alter workload.
kubectl rollout status deployment/<deployment-name> \
  -n <namespace> --timeout=30s

# Read conditions and events on the Deployment.
kubectl describe deployment <deployment-name> -n <namespace>
~~~

`kubectl rollout status` waits until completion by default; `--timeout` prevents waiting indefinitely during triage. A command timeout **does not mean** the Deployment rolled back or failed permanently.

### 7.3. Diagnosing `ProgressDeadlineExceeded`

If a Deployment shows `Progressing=False` with reason `ProgressDeadlineExceeded`, the controller recorded that progress missed its configured deadline. Kubernetes Deployments **do not automatically roll back solely for exceeding the progress deadline**. Investigate causes such as:

- New Pods failing to schedule or lacking capacity.
- Image pull failures or startup crashes.
- Readiness failing or `minReadySeconds` unmet.
- Quotas/admission policies blocking Pod creation.
- Network/volumes/dependencies preventing new Pods from operating.
- Paused rollout, incompatible configs/secrets/ports.
- Ongoing node/zone incident.

Do not run `rollout undo` by reflex; rollback can be unsafe if schemas/data changed or the fault lies in a shared dependency.

## 8. RollingUpdate, `maxSurge`, `maxUnavailable`, and Capacity

### 8.1. Two Key Parameters

- **maxSurge:** how many Pods may be created above `spec.replicas` during a RollingUpdate, per Deployment calculation.
- **maxUnavailable:** how many replicas may be unavailable during the update, per corresponding calculation.

These are **rollout control bounds**, not guarantees that backends handle transactions well. When percentages are used, rounding differs by parameter; understand this when replica counts are small.

### 8.2. Illustrative Example

A Deployment has `replicas=8`, `maxSurge=25%`, and `maxUnavailable=25%`.

~~~text
Desired replicas  = 8
maxSurge          = ceil(8 × 25%)  = 2
maxUnavailable    = floor(8 × 25%) = 2

During rollout under these example bounds:
- Controller may bring total Pods up to 10 during surge.
- Target minimum availability is 8 - 2 = 6.
~~~

**Note:** This explains RollingUpdate bounds, not a guarantee of always maintaining six **healthy transactions**. If a node/AZ fails, Pods crash unexpectedly, or readiness probes are wrong, actual serving Pods may fall short. Resource quotas and node capacity can block new surge Pods.

### 8.3. Why Can a Rollout Worsen an Outage?

- Cluster lacks CPU/memory for surge.
- New Pods need warm-up time yet mark ready too early.
- Old Pods scale down too quickly while downstream systems are overloaded.
- A new version interacts badly with the old schema/config.
- New replicas pack onto a single AZ/node, losing fault tolerance.
- LB/Service endpoints lag in updating or route selectors mismatch.
- Liveness probes mass-restart Pods due to a weak dependency.
- PDBs do not protect every Deployment RollingUpdate change; never treat PDBs as a substitute for `maxUnavailable` or blast-radius evaluation.

### 8.4. Pre-Rollback Evaluation

Rollback **is a state-changing operation**, outside the read-only cookbook. Before approval, ask:

1. Which exact cohort/version did the incident start in, with control comparisons?
2. Are old Pods still running, or can old images/secrets be safely recreated?
3. Are database schemas, migrations, event formats, or API contracts backward-compatible?
4. Do traffic, queues, or feature flags need coordinated rollback?
5. Does the cluster have headroom for reversing the rollout?
6. Who is the operator, approver, decision checkpoint, and rollback/stop condition?
7. Which SLIs, data, and backlogs will prove the rollback helped?

You may **pause a rollout per runbook** to stop adding new Pods, yet that remains a control action requiring approval and timeline logging.

## 9. StatefulSet, DaemonSet, Job, and CronJob: Do Not Apply One Metric to All

### 9.1. StatefulSet

StatefulSets are typically used for workloads needing **stable identity, ordering, or dedicated volumes per Pod**. Triage points include:

- Pod ordinals, identity, and headless service if used by the architecture.
- PVCs bound per replica, zone/attach constraints.
- Quorum, leader/writer, replication, and consistency.
- Actual Pod management and rolling update policies.
- Rejoin/resync conditions, avoiding dual writers on partitioned nodes.

Never infer "three StatefulSet Pods means the database definitely survives losing one AZ." Replica placement and quorum may not satisfy that.

### 9.2. DaemonSet

DaemonSets run Pods on eligible nodes per selectors/taints/tolerations:

- CNI, logging, metrics, or security agents are often DaemonSets.
- A node missing a CNI DaemonSet can block multiple workloads from creating network sandboxes even when scheduled properly.
- DaemonSets are not evaluated with standard Deployment `maxSurge/maxUnavailable` patterns.
- A broken DaemonSet rollout can hit multiple services, requiring failure-domain triage.

### 9.3. Job/CronJob

- `Succeeded/Completed` is the expected state for Jobs.
- Review `backoffLimit`, retries, and CronJob concurrency policy per version/config.
- Re-running Jobs can **duplicate payments, emails, or batch updates** if not idempotent.
- Missed CronJob schedules can cause stale data even while HTTP APIs stay up.
- Evaluate by **business job outcome**, not just Running Pod counts.

### 9.4. Tooling Selection Table

| Workload | Key Evidence | Recovery Cautions |
| --- | --- | --- |
| Stateless Deployment | ReplicaSet, rollout, readiness, endpoints, capacity | Rollback/canary when safe, avoid draining capacity |
| StatefulSet | Ordinals, PVCs, leader/quorum, zone, replication | Never force-delete/reattach before fencing old writer |
| DaemonSet | Node coverage, agent startup, CNI/logging | Agent faults carry node/cluster-wide blast radius |
| Job | Completion/failures, retries, idempotency | Avoid blind reruns creating business duplicates |
| CronJob | Schedule, last run, active Jobs, missed windows | Do not bulk-backfill runs without knowing impact |

## 10. Scheduler: Why Are Pods Not Being Placed on Nodes?

The **scheduler** finds nodes meeting Pod constraints. When no node qualifies, Pods can sit `Pending` with reasons in events. Scheduling failure may be **the scheduler working accurately** against impossible constraints.

### 10.1. Common Constraints

| Condition | Example Failure | How to Inspect |
| --- | --- | --- |
| **Resource requests** | No node has sufficient allocatable CPU/memory | Pod requests and node allocated resources |
| **Taints / tolerations** | Pod does not tolerate taints on eligible nodes | `describe node` and Pod spec |
| **nodeSelector / node affinity** | Required label does not exist on healthy nodes | Pod constraints, node labels |
| **Pod anti-affinity** | Cannot colocate under mandatory rule | Existing Pod distribution/labels |
| **Topology spread** | Large zone skew or domain lacks eligible nodes | `topologySpreadConstraints`, labels, and zones |
| **PVC / volume topology** | Volume pinned to another zone or PVC unbound | StorageClass/PV node affinity, Pod events |
| **Pod priority/preemption** | No valid preemption victim or missing capacity | Events, PriorityClass, and policy |
| **Node conditions** | Node NotReady, pressure, or unschedulable | Node conditions and taints |
| **Resource quota/admission** | Pod rejected at creation, never reaches scheduler | Deployment/ReplicaSet events, ResourceQuota/LimitRange |
| **Cluster autoscaler** | Cannot add nodes due to quota, instance type, max nodes | Autoscaler logs/metrics and cloud API |

### 10.2. Example Reading `FailedScheduling`

~~~text
Warning  FailedScheduling  ...
0/6 nodes are available:
2 Insufficient cpu,
2 node(s) had untolerated taint,
2 node(s) didn't match Pod's node affinity/selector.
~~~

This event is **illustrative**, not real cluster output. It shows **multiple simultaneous conditions**; no single "scale another replica" command guarantees a fix.

### 10.3. Read-Only Scheduler Command Set

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes -o wide --show-labels
kubectl get nodes -L topology.kubernetes.io/zone
kubectl describe node <node-name>

# Namespace resource limits and policies.
kubectl get resourcequota -n <namespace>
kubectl get limitrange -n <namespace>

# Inspect PVC if the Pod claims a volume.
kubectl get pvc -n <namespace>
kubectl get storageclass
~~~

`kubectl describe node` shows **Allocated resources** based on **declared requests/limits**, not instantaneous CPU/memory usage. `kubectl top nodes` uses metrics and may fail when the Metrics API is unavailable.

### 10.4. Hard vs Soft Placement

- `requiredDuringSchedulingIgnoredDuringExecution` is **mandatory at scheduling time**; when no node matches, the Pod can stay Pending.
- `preferredDuringSchedulingIgnoredDuringExecution` is a **preference**, not a guarantee a specific node will be picked.
- `nodeSelector` requires matching labels.
- `topologySpreadConstraints` includes `whenUnsatisfiable` specifying behavior when unmet, such as `DoNotSchedule` or `ScheduleAnyway` per config.
- Taints require matching tolerations, yet **a toleration does not guarantee scheduling** onto that node.

Before "relaxing affinity to get the Pod running," check whether the change **breaks isolation, data guarantees, compliance, volume topology, or AZ fault tolerance**. Never trade a short outage for long-term data risk.

## 11. Capacity, Autoscaling, Quotas, and Requests/Limits

### 11.1. Low CPU Usage Can Still Block Scheduling

The scheduler evaluates **requests** against allocatable capacity and placement rules; a node with low actual CPU utilization can still have high allocated requests, preventing new Pods from fitting.

| Concept | Purpose | Misconception to Avoid |
| --- | --- | --- |
| **CPU/memory request** | Scheduler resource reservation; QoS/resource policy basis | Equals actual utilization |
| **CPU limit** | Runtime CPU cap | Raising limits always improves latency |
| **Memory limit** | Memory cap; exceeding triggers OOM kill | Raising memory limits is free with no node impact |
| **Node allocatable** | Resources scheduler may allocate to Pods | Equals total hardware capacity |
| **Metrics utilization** | Observed usage | Enough to deduce scheduler node selection |
| **Namespace quota** | Caps total requests/limits/objects per config | Node CPU alone suffices even when quota is full |

### 11.2. Inspecting HPA and Cluster Autoscaler

~~~bash
# HPA if configured for workload.
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>

# Current Pod count and readiness.
kubectl get deployments -n <namespace>
kubectl get pods -n <namespace> -o wide

# Usage data if Metrics API works.
kubectl top nodes
kubectl top pods -n <namespace>
~~~

HPA typically computes **desired replicas** from metrics/targets; the cluster autoscaler or node scaling mechanism must supply node capacity. If HPA wants 20 Pods while nodes fit only 10, raising desired replicas does not create CPU. If cloud APIs/quotas/AZs are impaired, inspect the right layer.

### 11.3. Illustrative Capacity Calculation

Suppose a Deployment has `replicas=8` and each Pod requests `500m CPU`, `512Mi memory`. After an AZ outage, healthy nodes retain unallocated allocatable capacity equivalent to **2 CPU and 2 GiB** available for this workload.

~~~text
Remaining CPU by requests:
    2 CPU / 0.5 CPU per Pod = 4 Pods

Remaining Memory by requests:
    2 GiB / 512 MiB per Pod = 4 Pods

Simple bound assuming no other constraints:
    at most 4 new Pods across both resources
~~~

This is an **idealized estimate**, not a guarantee four Pods will schedule: per-node resource fragmentation, affinity, topology, taints, quotas, storage, and reserved system overhead all matter. If a rollout with `maxSurge=2` needs two new Pods and constraints permit, they may fit; verify per node/zone rather than summing cluster totals.

### 11.4. Increasing Capacity During an Incident

When fast scaling is blocked, consider per authority and architecture:

- Pause non-urgent workloads or defer scheduled batches per policy.
- Shed load / apply rate limits / backpressure on deferrable requests.
- Check quotas, node groups, instance types, subnet IPs, and healthy zones.
- Scale incrementally while watching downstream DB/queues to avoid cascade failures.
- Select degraded mode only when business/data owners accept the impact.

Never kill unrelated workloads arbitrarily or raise replicas endlessly just to force a Deployment to `Available`.

## 12. Service: Where Does Kubernetes Actually Route Traffic?

A `Service` provides an access abstraction to a set of backends or defined destinations. Yet having a **Service object** does not guarantee healthy serving addresses.

### 12.1. Service Types

| Type | Purpose | Items to Inspect |
| --- | --- | --- |
| **ClusterIP** | Cluster-internal Service address | DNS, selector, endpoints, port/targetPort |
| **NodePort** | Exposes Service port via node addresses per config | Node reachability, firewalls, health, endpoints |
| **LoadBalancer** | Requests cloud/implementation LB integration | Controller, LB status, target health, IP allocation, quotas |
| **ExternalName** | DNS alias to external name | Does not act as a selector-backed Service with normal EndpointSlices |
| **Headless (clusterIP: None)** | Direct endpoint discovery without virtual ClusterIP | Endpoint records, identity, and client behavior |
| **Selectorless Service** | Backends managed via separate mechanism | Manual/controller EndpointSlice, source of truth, and permissions |

A `LoadBalancer` Service showing `EXTERNAL-IP <pending>` may reflect provisioning/quota/cloud-controller issues, not necessarily an app failure. Conversely, having an external IP does not prove healthy backends.

### 12.2. The Selector, Pod Labels, and `targetPort` Triad

Services typically use selectors to pick matching Pods in the same namespace. Verify:

1. Does Service `spec.selector` match **actual Pod labels**?
2. Are selected Pods `Ready` and eligible to be endpoints?
3. Do Service `port`, `targetPort`, and `protocol` match the port the app actually listens on?
4. If `targetPort` is a **named port**, does that exact port name exist in the Pod spec?
5. Are Services/Ingress/Gateways calling the **right Service port** rather than the container port by mistake?
6. Are NetworkPolicies, service mesh, TLS, or zone routing causing requests to fail after endpoints exist?

### 12.3. Example of a Mismatched Selector During Rollout

~~~yaml
# Illustrative example, NOT a recommendation to edit production directly.
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: payments
spec:
  selector:
    app: checkout-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080

# Meanwhile, the new rollout's Pod template has:
# labels:
#   app: checkout-api
#   track: canary
~~~

If **no eligible `track=stable` Pods** remain, this Service selector will not select canary Pods even if canary Pods show `Ready=True`. This is a **configuration contract mismatch between Service and Pods**, not necessarily a network failure.

**Do not immediately switch the selector to canary** just to see endpoints appear if canary is not cleared for 100% traffic or has incompatible schemas/data. Verify routing strategy, authority, and canary/rollback plans first.

## 13. EndpointSlice and Readiness: The Intermediate Evidence Source

EndpointSlice reflects the **managed list of backend endpoints and conditions/ports** consumed by networking components. It is often the most useful place to explain "Pod is Ready yet the Service does not work."

### 13.1. Inspection Commands

~~~bash
kubectl get service <service-name> -n <namespace> -o yaml

# Filter EndpointSlices by declared Service.
kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name> -o wide

# Inspect detailed conditions and ports in an EndpointSlice.
kubectl describe endpointslice <endpointslice-name> -n <namespace>

# Cross-check Pod labels and readiness.
kubectl get pods -n <namespace> --show-labels -o wide
kubectl describe pod <pod-name> -n <namespace>
~~~

`kubectl get endpointslices` depends on Kubernetes API/resources and RBAC; missing read access must be handled via authorized channels. `get service -o yaml` may expose internal annotations, so share only in approved channels.

### 13.2. Fields to Inspect

- **Service association** via label `kubernetes.io/service-name`.
- **Addresses/ports/protocol:** which IPs and ports endpoints target.
- **Node/zone:** whether backends sit in an affected failure domain.
- **TargetRef:** if present, which Pod each endpoint backs onto.
- **Conditions:** `ready`, `serving`, `terminating` where supported.
- **Endpoint count:** are eligible endpoints present or empty?
- **Special policies:** `publishNotReadyAddresses`, internal/external traffic distribution policies, and proxy behavior.

For terminating Pods, EndpointSlice conditions may represent `serving` and `terminating` separately to support draining depending on API/implementation. **Never assume a single boolean behaves identically across all controllers or route paths.**

### 13.3. Service Diagnosis Table

| Observation | Possibilities | Verification Step |
| --- | --- | --- |
| Service exists, EndpointSlice empty | Selector mismatch, Pods not Ready, or slice not yet created | Service selector, labels, readiness, controller |
| EndpointSlice has addresses, backend 503 | App error, network policy, port/TLS, or LB path | Request traces, Pod logs, TCP/TLS/HTTP |
| Endpoints only in failing AZ | Replica placement / routing policy | Node labels, topology spread, healthy capacity |
| Stale endpoint addresses post-rollout | Controller/route sync lag or reading wrong timestamp | Timestamps, Pod UID, endpoint events |
| Pod Ready yet missing from Service | Pod labels and Service selector do not match | Compare exact labels |
| Named `targetPort` wrong | Fails to resolve backend container port | Pod container port names, Service spec |
| Headless Service returns multiple IPs | Client picks endpoints directly | DNS records, client resolver/cache |
| ExternalName has no selector slice | DNS alias by design, not a controller fault | Verify target hostname and DNS/connection |
| LB external IP pending | Cloud controller, quota, cloud API, config | Service events, provider status/support |

### 13.4. Do Not Equate EndpointSlice with the Live Request Path

Accurate EndpointSlices are not enough: ingress or gateway may route to the wrong Service, dataplane proxies may be out of sync, network policies may block traffic, or Pods may pass health 200 yet fail transactions. Verification always requires **real/approved requests** from suitable vantage points.

## 14. Ingress, Gateway, DNS, and Load Balancer

### 14.1. Separating Control Points

- **Ingress object** declares HTTP(S) routing rules if the cluster uses an Ingress controller.
- **Gateway API** uses resources such as Gateway and HTTPRoute in clusters with that API/implementation installed.
- **Ingress/Gateway controller** translates declarations into live dataplane configuration.
- **External load balancer** manages health checks, listeners, TLS, targets, and DNS.
- **Service** selects Pod/endpoint groups inside the cluster.

Having a valid `Ingress` object in the API while the controller has not synced the LB can still produce 503s or wrong routes.

### 14.2. Observation Commands

~~~bash
# If the cluster uses Ingress API.
kubectl get ingress -n <namespace>
kubectl describe ingress <ingress-name> -n <namespace>

# Applies only if Gateway API resources are installed in the cluster.
kubectl get gateways -n <namespace>
kubectl get httproutes -n <namespace>

# Read Services and backend endpoints in the target namespace.
kubectl get services -n <namespace> -o wide
kubectl get endpointslices -n <namespace>
~~~

`Gateway` or `HTTPRoute` may not exist in clusters without Gateway API; a "resource type not found" error does not prove an outage. For cloud LB configurations, inspect provider metrics/target status per actual access rights.

### 14.3. Distinguishing Status Codes by Origin

| Response | Possible Origin | Crucial Check |
| --- | --- | --- |
| **404** | Unmatched Ingress/Gateway route or app | Host/path, rewrites, route tables, request ID |
| **502** | Gateway received invalid response from backend | TCP resets, connections, proxy logs, backend crashes |
| **503** | Gateway lacks healthy backends, upstream circuit open, or app explicitly returns it | Identify **where 503 is emitted** |
| **504** | Gateway timed out waiting for upstream | Backend latency, network, DB I/O, timeout settings |
| **TLS handshake failure** | Certificate, SNI, trust, policy, mesh | Observe TCP and TLS separately |
| **DNS error** | Resolver, record, TTL, client config | Vantage point, hostname, DNS logs/cache |

Do not "cure 504s" by raising timeouts indefinitely when downstream is congested; holding connections longer can trigger cascade failures.

## 15. Nodes, Kubelet, and Control Plane: When Pods Fail Due to Platform Issues

### 15.1. Node as a Failure Domain

Multiple Pods on the same node losing readiness can result from:

- Kubelet or container runtime failure.
- CNI networking, node routes, or firewall issues.
- Disk pressure, memory pressure, PID pressure, or read-only filesystems.
- Stopped VM/host or isolated node.
- Hung CSI storage attach/mount or device I/O.
- API server/control plane missing heartbeats while existing processes keep running.

### 15.2. Node Command Set

~~~bash
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

kubectl describe node <node-name>

# Pods assigned to the suspected node.
kubectl get pods -A -o wide \
  --field-selector spec.nodeName=<node-name>

# If Metrics API is available.
kubectl top nodes
~~~

`NotReady` or `Unknown` is a state observed by the control plane; **it does not prove the node is powered off**. Before forcibly replacing nodes carrying stateful workloads, inspect **fencing, quorum, and volume writers**.

### 15.3. Can the Data Plane Stay Healthy When the Control Plane Fails?

Yes. When the API server/etcd is impaired:

- Running Pods may continue receiving traffic.
- Rollouts/scaling/replacing new Pods cannot be relied upon.
- Timing-out `kubectl` commands are insufficient to conclude the app stopped serving.
- Observe via **external synthetics, LBs, metrics agents, or provider telemetry** where independent.
- If existing Pods start failing, self-healing may be limited; assess headroom and escalate to Platform.

### 15.4. PDBs Do Not Handle Every Failure

PodDisruptionBudgets typically restrict **voluntary** evictions through the eviction API. They do not prevent kernel panics, node outages, hypervisor failures, or every controller rolling update behavior. Therefore:

- Check `PDB` to see which `drain`/maintenance actions may be blocked.
- Check Deployment `maxUnavailable` during rollouts.
- Check actual replica placement across nodes/zones, not just replica counts.
- Never treat a PDB as proof the app will stay up if an AZ goes down.

## 16. Storage, PVCs, and Stateful Rollout Risks

### 16.1. Basic Inspection Points

~~~bash
kubectl get pvc -n <namespace>
kubectl get pv
kubectl get storageclass

kubectl describe pvc <pvc-name> -n <namespace>
kubectl describe pod <stateful-pod-name> -n <namespace>

# Inspect stateful workloads.
kubectl get statefulsets -n <namespace> -o wide
~~~

`PVC Bound` describes the **binding** between claim and volume. It does not prove healthy volume mounting, read/write I/O, transactions, or replication.

### 16.2. Common Scenarios

| Scenario | Consequence | What Must Be Checked |
| --- | --- | --- |
| PVC bound to AZ B, Pod wants to schedule in AZ A | Pod cannot mount/schedule | PV node affinity, StorageClass, replication |
| Old node lost heartbeats yet still runs | Old writer may still write | Fencing, consensus, host state |
| New database Pod marks Ready too early | App may start writing before sync | Readiness semantics, replica lag, quorum |
| Slow volume I/O | Application timeouts, readiness failures | CSI/provider health, OS I/O, DB metrics |
| Force-delete stateful Pod | Can create duplicate writer | Access modes, quorum, leases, runbook |
| Non-backward-compatible schema migration | App rollback can corrupt data | Migration/rollback plan, data owner approval |

### 16.3. Quorum Is a Technical Condition, Not a Pod Status

For consensus systems requiring a majority of voting members:

~~~text
majority quorum = floor(N / 2) + 1

3 voting members -> requires majority of 2
5 voting members -> requires majority of 3
~~~

This formula is a **general concept**, not a substitute for a specific database's quorum/consistency rules. A StatefulSet with three `Running` Pods can still lose write quorum due to network partitions, disk faults, or leader instability.

If split-brain is suspected: prioritize consistency, preserve a single source of truth, and call the Data/Storage SME; never force-promote/scale/reset membership just to "turn Pods green."

## 17. Evidence-Driven Remediation Decision Tree

~~~mermaid
flowchart TD
    A["SLI / user journey failing"] --> B["Inspect route from client to Service"]
    B --> C{"Does Service have eligible endpoints?"}
    C -- "No" --> D["Service selector, Pod labels, and readiness"]
    D --> E{"Has Pod been scheduled?"}
    E -- "No" --> F["Scheduler: requests, taints, affinity, topology, PVC"]
    E -- "Yes" --> G["Container: image, runtime, probes, dependencies"]
    C -- "Yes" --> H{"Do requests reach app handler?"}
    H -- "Unclear/no" --> I["LB / ingress / CNI / policies / ports / TLS"]
    H -- "Yes" --> J["Logs/traces: app, DB/queue, external dependencies"]
    F --> K["Evaluate mitigations by impact and safety"]
    G --> K
    I --> K
    J --> K
    K --> L["IC assigns roles; operator + guardrails + rollback"]
    L --> M["Verify SLIs, data, and capacity after change"]
    M --> N["Recovery, follow-up, and controlled failback"]
~~~

### 17.1. If User-Facing SLIs Are Normal Yet a Rollout Fails

Do not force a fake "user outage" flow. Check:

- How many old replicas remain serving and do they have headroom?
- Will the failed rollout hurt **resilience** if another node is lost?
- Should new changes be paused and a safe rollback prepared?
- Is there an owner resolving `ProgressDeadlineExceeded` and a review checkpoint?
- Does the service have release/risk-window commitments elevating severity?

### 17.2. If the Kubernetes API Stops Responding

Use independent data-plane metrics, LBs, and external synthetics. Call the Platform/control-plane SME. Never turn an API outage into an instruction to "restart all nodes" without knowing real machine state.

## 18. Structured Triage Process for a Kubernetes Incident

### 18.1. Phase A – Capture a Consistent Snapshot

Record:

1. Impact start time and snapshot timestamp with timezone.
2. Cluster/context, namespace, service, and environment.
3. SLIs/synthetics, failing request paths, and affected zones.
4. Deployment/ReplicaSet/Pod desired, updated, ready, and available counts.
5. Nodes/zones, scheduler events, quotas, and volumes if relevant.
6. Service selectors, endpoints, ports, Ingress/Gateway/LB.
7. Recent changes and prioritized hypotheses.
8. Alert responder, IC, technical lead, and update plan.

### 18.2. Phase B – Build Falsifiable Hypotheses

| Hypothesis | Supporting Evidence | Discriminating Test | Owner |
| --- | --- | --- | --- |
| New rollout has a bug | Only new version crashes | Compare same zone and dependencies | App lead |
| Missing capacity | Pods `FailedScheduling` and high resource requests | Node allocatable/quotas/autoscaler | Platform |
| Misconfigured readiness | Pods run and pass business path, probe fails | Logs/probe path/port, approved internal test | App + Platform |
| Service selector mismatch | Ready pods do not match Service labels | Service selector/Pod labels/EndpointSlice | Platform |
| Ingress network fault | Internal path healthy, public LB fails | Gateway/LB events and request IDs | Network |
| CSI/volume fault | Pod mount events, PVC/zone mismatch | CSI/storage health, PV topology | Storage |
| Shared dependency impacted | Multiple apps lose DB/DNS/IAM together | Compare service cohorts/vantage points | Relevant SME |

This is an investigative template, not a mandate to run branches sequentially. In Sev1, teams can investigate **in parallel** while the IC synthesizes decisions.

### 18.3. Phase C – Pick the Least Destructive Mitigation

Typical priority order:

1. Preserve **data integrity and accountable operators**.
2. Keep currently healthy Pods/paths serving.
3. Isolate faults at the smallest scope and observe changes.
4. Shift traffic or adjust rollouts only with capacity/compatibility and authority.
5. Preserve ability to receive new critical alerts.
6. Record decision maker, executor, guardrails, and stop conditions.

## 19. Decision Matrix for Rollout Incidents

| Symptom | Priority Diagnosis | Candidate Actions After Approval | Do Not Rush |
| --- | --- | --- | --- |
| New replicas fail to schedule | Requests, quotas, taints, AZs | Add capacity or fix verified constraint | Restarting healthy old replicas |
| `ImagePullBackOff` on new version | Registry/tag/auth/network | Fix reference/credentials per runbook, bound rollout | Exposing registry credentials |
| `CrashLoopBackOff` only on new version | Previous logs, config/version | Pause/roll back new version if compatible | Deleting all Pods/DB |
| Readiness fails due to dependency | Probes, dependency availability | Fix dependency/probe design or retain old version | Setting readiness unconditionally true |
| `ProgressDeadlineExceeded` | Pods/events, rollout strategy | Choose fix/rollback with owner and guardrails | Assuming controller auto-rolls back |
| Service has no endpoints | Selectors, labels, readiness | Fix route contract or pick approved fallback backend | Putting untested canary on 100% traffic |
| Quota full during surge | ResourceQuota/requests | Arrange capacity, carefully reduce surge | Raising replicas endlessly |
| PDB blocks maintenance drain | Voluntary eviction, PDB, workload readiness | Defer drain/arrange capacity per change policy | Force-draining production |
| StatefulSet Pod stuck | PVCs, quorum, writer/zone | Data-specific recovery with fencing | Force-deleting/force-detaching |
| Control plane cannot scale | API/etcd/cloud API | Keep data plane healthy, follow emergency protocol | Unplanned controller/cluster recreation |

**Risky mutating commands** like `kubectl rollout undo`, `kubectl rollout restart`, `kubectl scale`, `kubectl delete`, `kubectl drain`, and `kubectl patch/edit` **are excluded from this lesson's read-only cookbook**. Use them only per runbook and approved authority.

## 20. Case Study: Checkout API Rollout Stuck and Service Returning 503

**Hypothetical scenario:** Production Checkout API runs Deployment `checkout-api` with eight replicas in namespace `payments`. A new version rollout starts; old-version Pods are currently serving. Checkout SLIs begin degrading, and the LB returns partial 503s.

### 20.1. Illustrative Timeline

| Time ICT | Observations | Hypotheses and Actions |
| --- | --- | --- |
| **09:10** | Checkout synthetics spike in errors, pager calls primary | ACK, verify user impact and severity |
| **09:12** | Deployment shows `READY 3/8`, `UPDATED 5`, `AVAILABLE 3` | Both new and old replicas insufficient; root cause unconfirmed |
| **09:14** | Two new Pods `Pending` with `FailedScheduling: Insufficient cpu` | Inspect resource requests, node allocatable, and surge capacity |
| **09:16** | One new Pod `CrashLoopBackOff`, logs show missing config key | Investigate new version config, do not delete old Pods |
| **09:18** | Service selector requires `track=stable` while some new Pods carry `track=canary` | Inspect endpoint membership; do not merge two faults into one conclusion |
| **09:20** | EndpointSlice shows few eligible targets, Ingress logs report missing backends on some routes | Coordinate App + Platform + Network |
| **09:22** | IC activated based on impact; non-essential changes frozen | Single incident ID and owner per workstream |
| **09:26** | Propose resolving rollout by version/config while inspecting capacity | Every mitigation needs approval, compatibility, and guardrails |
| **09:34** | Healthy backends regain sufficient capacity; SLI errors drop | Record mitigated, do not declare recovered yet |
| **09:50** | End-to-end synthetics, queues, and data stable over hypothetical window | IC evaluates recovery verification per policy |
| **Post-incident** | Review rollout settings, selectors, quotas, and readiness | File tickets and retest in staging |

All figures, timestamps, and hypotheses are **simulated scenarios**; they do not represent real SLAs or Kubernetes clusters.

### 20.2. Why Can Multiple Causes Coexist?

Three distinct issues:

1. **Scheduler cannot place two new Pods:** insufficient resource requests/node capacity.
2. **One new container crashes:** invalid version/config.
3. **Service selector differs from labels:** even Ready new Pods are excluded from routing.

Do not fix CPU alone and declare config or selector faults resolved. Equally, do not alter Service selectors hastily and accidentally route untested canary Pods into live traffic.

### 20.3. Helpful Inspection Checks

~~~bash
kubectl describe deployment checkout-api -n payments
kubectl get replicasets -n payments -o wide

kubectl get pods -n payments -o wide --show-labels
kubectl get events -n payments \
  --sort-by=.metadata.creationTimestamp

kubectl describe service checkout-api -n payments
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=checkout-api -o wide

kubectl get resourcequota -n payments
kubectl get nodes -L topology.kubernetes.io/zone
~~~

Data enters one shared timeline so the IC sees **what is proven, what is suspected, and the next lowest-risk test**.

### 20.4. What If the Old Version Still Has Enough Capacity?

The IC may prioritize keeping old replicas serving and limiting rollout expansion during investigation rather than replacing everything at once. Still, pausing or rolling back is a **state change** subject to policy, especially if the deployment includes schema migrations.

### 20.5. What If a New Sev1 Arrives While the Team Is Engaged?

The primary may be overloaded; backup or additional responders must **ACK the new stream and take ownership**. Never mute other Sev1 pages merely because the Checkout incident is open. The IC allocates responders by priority and capacity and plans rest breaks when incidents drag on.

## 21. Case Study: StatefulSet Pod Fails to Return After Node `NotReady`

**Hypothetical scenario:** A database on StatefulSet has three voting members across AZ A/B/C. A node in B loses communication; member B's Pod reports `Unknown/Terminating`, while B's PVC remains `Bound`. An engineer suggests force-deleting the Pod so it recreates on another node.

### 21.1. What Must Be Known Before Acting

- Has node B truly stopped running, or is it experiencing a **network partition**?
- Does the database process on B still retain write capability?
- Do A and C hold quorum under the product's mechanism?
- Did replica B record commits not yet replicated to other members?
- What are the PVC's zone locality, single-writer constraint, and attach status?
- Does fencing/epoch/lease guarantee the old writer cannot write?
- What sequence do the storage provider or DB runbook require?

### 21.2. Why Not Force-Delete Immediately?

Deleting a Pod object from the API may simply cause the controller **to forget the old object**; it does not guarantee the process on the isolated node has stopped. If a new instance gains writer/volume access while the old one still writes, split-brain, data loss, or volume corruption can follow.

DB/Storage owners must verify **quorum/fencing, replication, and PV topology**. The IC may choose to keep the service running on A/C, shed load, and await investigation rather than taking unverified destructive actions.

### 21.3. Defining "Recovered"

Not merely "StatefulSet has three Running Pods." Verify:

- Database holds a valid leader/writer and quorum.
- Replicas are caught up, with no split-brain.
- Application-side transactions succeed; retries do not create duplicate records.
- Queues/backlog and pending data have reconciliation owners.
- Volumes/zones recovered safely; readiness reflects usable data health.
- System retains reasonable redundancy post-incident.

If only partially met, mark **mitigated** with open items; do not lump it under a generic recovered label.

## 22. Sample Runbook for Inspecting Pods, Rollouts, Scheduler, and Services

The template below is a **structural framework** for a service; it contains no real phone numbers, tokens, or secret configurations.

~~~markdown
# Kubernetes incident triage — <service / cluster / namespace>

## A. Incident Intake and Impact
- Alert/incident ID, severity, timestamp with timezone:
- User-facing SLIs and failing journeys, region/AZ:
- Primary/backup/IC/technical lead and bridge:
- Verified facts / unknowns:
- Next update cadence:

## B. Cluster and Workload
- Context, cluster, namespace, environment:
- Owner kind/name (Deployment/StatefulSet/DaemonSet/Job):
- Desired / observed / updated / ready / available:
- Image/version, rollout history, and latest changes:

## C. Pods and Runtime
- Pod name/UID, node/zone, phase, Ready, restarts:
- Container state, previous logs, termination reasons:
- Probes, ConfigMap/Secret refs, resource requests/limits:
- Events and expired/missing event data:

## D. Scheduler and Capacity
- FailedScheduling / taints / tolerations:
- Node selector/affinity/topologySpread:
- Quota/LimitRange/HPA/autoscaler/node groups:
- PV/PVC/CSI and zone constraints:
- Remaining capacity, reliability of metrics:

## E. Service and Routes
- Service type/selector/port/targetPort/protocol:
- Pod labels, EndpointSlice addresses/conditions:
- Ingress/Gateway, DNS, LB target health:
- NetworkPolicy/CNI/mesh and TLS:
- Approved internal/external test points:

## F. Mitigation and Safety
- Primary hypothesis and control tests:
- Stateful writer/quorum/fencing and data:
- One operator per change, approver:
- Guardrails, stop conditions, rollback:
- Before/after SLIs, surviving-zone impact:

## G. Recovery, Handover, and Post-Incident
- SLIs/synthetics, transactions, backlog, replication:
- Recovery/failback criteria, observation window:
- Open workstreams/risks, owners, and deadlines:
- IC/technical lead handover and read-back on shift change:
- Tickets for alerts/runbooks/rollouts and drills:
~~~

### 22.1. Pseudo-Policy Configuration for Guardrail Thinking

~~~yaml
# PSEUDO-POLICY — for training only, do not deploy directly.
service_id: checkout-api-production
module: DEVOPS_INCIDENT_MANAGEMENT
environment: production
support: "24x7"

alerting:
  prefer_user_journey_sli: true
  include_rollout_and_available_replica_signal: true
  require_qualified_primary_backup: true
  preserve_critical_escalation_on_no_ack: true

triage:
  confirm_context_namespace_before_actions: true
  examine_pod_conditions_and_container_state: true
  compare_deployment_and_replicaset_status: true
  check_scheduler_events_quota_topology: true
  verify_service_selector_endpointslice_and_ports: true
  distinguish_control_plane_from_data_plane: true

safety:
  read_only_first: true
  do_not_force_delete_stateful_pod_or_pvc_by_default: true
  require_quorum_fencing_review_for_writer_changes: true
  require_operator_approval_guardrail_rollback: true
  avoid_uncontrolled_mass_restart_or_drain: true

mitigation:
  check_old_replica_health_and_capacity: true
  allow_canary_or_rollback_only_with_compatibility_check: true
  verify_load_balancer_and_downstream_capacity: true

recovery:
  verify_end_to_end_sli: true
  verify_data_correctness_and_backlog: true
  preserve_owner_for_open_work: true
  review_runbook_and_drills_after_incident: true
~~~

## 23. Drill and Verification Matrix: From Pod to User

Each exercise should run in **staging/sandbox or tabletop** unless production scope and permissions are explicitly approved. Tests may use simulated data and sample logs instead of causing real outages.

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| **K8S01** | Pod `Pending` due to Insufficient CPU | Recognize scheduler placement failure, inspect requests/allocatable |
| **K8S02** | Pod `Pending` due to untolerated taint | Read event accurately, do not edit nodes carelessly |
| **K8S03** | Pod stuck on impossible nodeSelector/affinity | Identify hard placement and impact of modifying it |
| **K8S04** | Topology spread blocks Pod scheduling | Check labels/zones and `whenUnsatisfiable` |
| **K8S05** | PVC unbound | Separate storage provisioning from app failure |
| **K8S06** | PVC Bound yet mount fails | Check CSI/PV topology, do not equate Bound with healthy |
| **K8S07** | `ImagePullBackOff` due to wrong tag | Check image/events, avoid mass restarts |
| **K8S08** | `ImagePullBackOff` due to registry auth | Resolve via credential policy, never expose secrets |
| **K8S09** | `CrashLoopBackOff` due to app config | Read previous logs, identify rollout cohort |
| **K8S10** | `OOMKilled` after load spike | Check limits/usage/heap and node pressure |
| **K8S11** | Readiness probe hits wrong port | Pod Running yet no ready endpoints, pinpoint exact cause |
| **K8S12** | Liveness probe restarts due to slow DB | Do not confuse dependency outage with container bug |
| **K8S13** | Deployment `ProgressDeadlineExceeded` | Do not claim controller auto-rolls back; inspect pods/events |
| **K8S14** | Rollout `Available` while SLIs degrade | Do not declare recovery based on controller condition |
| **K8S15** | Rollout surge lacks node capacity | Compute requests/quotas, preserve healthy replicas |
| **K8S16** | Pod in zone B becomes `NotReady` | Check node/VM/network, do not assume dead host |
| **K8S17** | Service selector mismatches Pod labels | EndpointSlice confirms missing backend match |
| **K8S18** | Service `targetPort` name wrong | Distinguish Service port from container port |
| **K8S19** | Service has endpoints yet HTTP 503 | Investigate LB/network/app, do not stop at EndpointSlice |
| **K8S20** | LoadBalancer Service pending external IP | Check cloud controller/quotas, do not blame app |
| **K8S21** | Wrong Ingress host/path | Inspect routes and request IDs, preserve healthy endpoints |
| **K8S22** | Gateway API not installed in cluster | Recognize resource-not-found, do not misclassify as outage |
| **K8S23** | DNS fails inside pod, works on laptop | Use proper vantage point and verify resolver |
| **K8S24** | NetworkPolicy denies Pod→dependency | Identify source/target/port, apply narrow approved fix |
| **K8S25** | HPA wants more Pods yet node quota exhausted | Separate desired replicas from Pod creation capability |
| **K8S26** | Kubernetes API server fails, data plane still runs | Use independent synthetics/LB, assess scaling risk |
| **K8S27** | Stateful Pod Terminating on partitioned node | Do not force-delete before fencing |
| **K8S28** | Three StatefulSet Pods Running yet DB loses quorum | Check leader/replication/data, never judge by Pod phase |
| **K8S29** | Deployment has all 8 replicas packed in one AZ | Inspect actual placement and failure-domain risk |
| **K8S30** | PDB blocks voluntary drain | Do not force drain; choose safe maintenance approach |
| **K8S31** | Job Completed yet batch data wrong | Check business outcome and idempotency |
| **K8S32** | CronJob backfill creates duplicate transactions | Detect retries/concurrency and protect data |
| **K8S33** | Rollback image incompatible with new schema | Test blocks rollback and requires data owner |
| **K8S34** | Rollout fails when another Sev1 arrives | Backup handles new incident, IC balances load |
| **K8S35** | IC/technical lead shift change mid-rollout | Read-back, continuous operator and guardrail ownership |
| **K8S36** | HTTP 5xx drops while queue retains backlog | Mark mitigated, do not declare recovered until data verified |
| **K8S37** | Metrics API fails, `kubectl top` unavailable | Do not infer healthy resources; use alternate telemetry |
| **K8S38** | Stale EndpointSlice after change | Inspect timestamps, controllers, and traffic path |
| **K8S39** | Node fails, replacement node lacks CNI DaemonSet | Separate network sandbox failure from app crash |
| **K8S40** | Primary paging channel sits inside failing cluster | Independent channel successfully pages responder with ACK |

### 23.1. Criteria for Passing a Test

- States ID, goal, failure mode, and approved scope.
- Data clarifies whether **Pod, Deployment, scheduler, or Service** caused the symptom; never deduced from one dashboard color.
- Participants know telemetry sources and read-only checks.
- Proposed mitigations include owners, authority, guardrails, and stop conditions.
- Does not create or ignore stateful writer, volume, or data-loss hazards.
- Verifies end-to-end SLIs, data, and open items, not just green resources.
- Produces **PASS/FAIL/BLOCKED**, reason, and retest ticket if not passed.

## 24. Metrics for Reliability and Investigation Quality

| Metric | Meaning | Limitations |
| --- | --- | --- |
| **Time to detect user impact** | Detecting real user-journey faults | Monitoring can fail inside affected cluster |
| **Time to qualified ACK/engagement** | Qualified responder begins triage | `Sent`, `Delivered` are not ACK |
| **Pod scheduling latency** | Delay from Pod creation to node binding | Must separate scheduler vs image/runtime |
| **Pod ready latency** | Delay until Pod reaches Ready condition | Ready alone does not prove business health |
| **Deployment rollout duration** | From change until controller reports completion | Does not prove user-facing effectiveness |
| **Available replica gap** | Gap between desired and available | May not correlate linearly with error rate |
| **Endpoint coverage** | Service has eligible backends and zone spread | Does not prove network path/transactions |
| **Misroute/selector incidents** | Incidents caused by Service/Pod labels/ports/routes | Requires version and config review |
| **Scheduling failure by reason** | Breakdown of resource, affinity, quota, topology failures | Do not lump all Pending as scheduler bugs |
| **Time to mitigation** | When actual user impact drops | Differs from when rollout turns green |
| **Time to verified recovery** | When SLIs, data, and risks meet criteria | Often occurs well after mitigation |
| **Unsafe intervention near misses** | Spotting risk of wrong delete/force-detach | Blameless review to add guardrails |
| **Follow-up closure with retest** | Runbook/capacity/observability flaws fixed and tested | Closed ticket does not guarantee risk vanished |

### 24.1. Do Not Use Restart Count as a Sole Metric

Rising restart counts can come from one repeating config typo; simultaneously, a service with zero Pod restarts can still fail every transaction due to DB/quorum faults. Evaluation must combine **signal quality, user impact, safe decisions, and operational capability**.

### 24.2. Analyzing Timelines Accurately

~~~text
T_alert        = timestamp impact/alert was detected per stated source
T_ack          = timestamp a qualified responder ACKed
T_triage       = timestamp evidence-based investigation started
T_mitigated    = timestamp user impact fell within criteria
T_recovered    = timestamp application/data recovery criteria were met

TTA           = T_ack - T_alert  (per defined policy)
TTEngage      = T_triage - T_alert
TTMitigation  = T_mitigated - T_alert
TTRecovery    = T_recovered - T_alert
~~~

If an alert is never ACKed, **never record TTA as 0**; report no-ACK/unowned critical. When exact impact onset is unknown, record an estimated window and source rather than inventing precise timestamps.

## 25. Blameless Postmortem: Finding Conditions Instead of Someone to Blame

### 25.1. Post-Incident Questions

1. How did the service degrade, and which SLIs/transactions measured it?
2. What across Pods, rollouts, scheduler, Services, or dependencies failed first?
3. Which signals misled responders: `Running`, `Available`, `PVC Bound`, LB 503?
4. Did dashboards/runbooks help responders **discriminate causes** or merely display symptoms?
5. Which controller/selector/resource-request/probe settings created the failure mode?
6. Why was the rollout allowed to proceed despite insufficient capacity/compatibility?
7. Were alert responders missing, lacked specialty coverage, or needed relief on long incidents?
8. Which decisions reduced impact, and what conditions made suboptimal choices look reasonable?
9. Did the incident cause corrupted data, backlogs, traffic loss, or reduced redundancy?
10. Which changes can be **automatically tested pre-deploy** to prevent recurrence?

### 25.2. Verifiable Improvement Actions

| Finding | Improvement | Evidence |
| --- | --- | --- |
| Service selector mismatched Pod template | Add pipeline checks for labels/ports contract | Deployment test builds valid EndpointSlice |
| Quota blocked rollout surge | Compute capacity headroom pre-rollout, alert on node pools | Insufficient-capacity drill without losing healthy replicas |
| Readiness probe returned 200 while checkout failed | Improve meaningful readiness and dedicated synthetics | Dependency failure and traffic-routing test |
| Missing historical scheduler events | Add authorized event collection/metrics | `FailedScheduling` drill preserves full evidence |
| Stateful force-delete lacked guardrails | Add fencing runbook and approval path | Partition drill prevents dual writer |
| No backup coverage when Sev1 spanned shifts | Add relief/backups and handovers | IC/technical lead read-back drill |
| Incompatible schema rollback | Check backward compatibility and migration strategy | Simulated rollback test preserves data |

On-call engineers make decisions under pressure and incomplete information. Postmortems should explain **the context that made a choice look reasonable at the time**, then improve the system so safe decisions become the easy path.

## 26. Synthesis Exercise: Separating Scheduler, Pods, and Services

### 26.1. Exercise Data

A production Checkout API team on Kubernetes receives a page at **10:05 ICT**. Dashboards show checkout success rate dropping sharply and HTTP 503 rising. Hypothetical facts:

- Deployment `checkout-api`: `DESIRED=8`, `UPDATED=5`, `READY=3`, `AVAILABLE=3`.
- Two new Pods sit `Pending` with event `Insufficient cpu`.
- One new Pod is in `CrashLoopBackOff`; previous logs report missing config key `PAYMENT_GATEWAY_MODE`.
- Three old Pods remain Ready across two nodes in AZ A.
- Service `checkout-api` selects labels `app=checkout-api, track=stable`.
- The new Pod template instead sets `track=canary`; old Pods carry `track=stable`.
- Service EndpointSlice currently has three eligible endpoints.
- Ingress routes to the Service, yet LB logs 503 due to low backend capacity during peak hours.
- Database handles queries normally at check time; retry queue is growing.
- Team includes a primary, backup, IC, and Platform, App, and Network specialists.

### 26.2. Questions

1. Why does **`UPDATED=5`** not prove five new Pods are serving?
2. Where are the `Pending` Pods stuck? Why will restarting containers not help?
3. With what evidence can `CrashLoopBackOff` be explained?
4. Are three Ready old Pods sufficient to conclude checkout is healthy?
5. How does the Service selector affect the canary Pods?
6. What does an EndpointSlice with three endpoints reflect? What checks are still missing?
7. Who most proximately emitted the 503s, and how should it be verified?
8. Which workstreams should the IC assign to prevent conflicting changes?
9. Which measures can be considered to reduce impact **without emptying capacity**?
10. Why must the Service selector not be switched to canary immediately?
11. When could rolling back the new version be dangerous?
12. Once SLIs climb back up, which conditions must still be verified before closing the incident?
13. If an AZ A node goes down mid-response, what must the team check?
14. If the database shows no errors yet retry queues risk duplicate transactions, who must join verification?
15. Name two automated pipeline tests to reduce recurrence of similar faults.

### 26.3. Suggested Solution Guide

**1.** `updatedReplicas` counts replicas matching the new Pod template; they may be Pending, unready, or CrashLooping. Cross-check `readyReplicas`, events, and Pod conditions.

**2.** The scheduler cannot find enough allocatable CPU matching requests under current constraints. Restarting unplaced Pods creates zero CPU; inspect requests, node allocations, quotas, and autoscaling.

**3.** Read `logs --previous`, termination reasons, Pod spec/config refs, and version diffs—for example, the missing env key. Also rule out probes/OOM/dependencies before attributing solely to code.

**4.** Not yet. Three Ready Pods may lack capacity for peak load, and readiness does not prove end-to-end checkout. Use SLIs, synthetics, and LB/DB metrics.

**5.** Selector `track=stable` excludes `track=canary` Pods. If stable Pods run short, the Service lacks endpoints even when many canary Pods are Running/Ready.

**6.** Three endpoints are published by the controller as eligible within the Service scope. It does not prove LB→Pod TCP/TLS/HTTP or checkout transactions succeed; inspect the full request path.

**7.** Read LB/Ingress logs, status code origins, and request IDs; do not assume 503 came from the app. The prompt indicates LB backend capacity exhaustion at peak, yet deeper causes still need verification.

**8.** Platform handles scheduling/capacity; App handles config/rollout; Network handles LB/Service endpoint paths; Data/Payment owner inspects retries/transactions; IC coordinates changes, communications updates as needed.

**9.** Pause/limit the rollout and retain stable pods, add valid capacity, fix the new version's config, or apply controlled load shedding. Every action needs approval, an operator, rollback, and guardrails.

**10.** Canary Pods may be unverified, missing configs, or schema-incompatible. Blindly changing selectors could dump 100% of traffic onto broken backends.

**11.** If new schema/data/event formats are not backward-compatible; if rollback drops healthy replicas; or if the root cause lies outside the release. Review compatibility and plan carefully.

**12.** Verify SLIs, checkout journeys, latency, queues, duplicate/lost transactions, capacity/redundancy, and policy stability duration. Open items require owners.

**13.** Node/zone placement of the three stable Pods, capacity in other AZs, scheduler constraints, EndpointSlices, LBs, backups/failover. Never force-delete stateful resources if data/volumes exist.

**14.** Data/Payment owner and appropriate storage/DB SMEs; inspect idempotency keys, transaction statuses, retries/backlog, and reconciliation. `HTTP 200` is insufficient.

**15.** Contract tests checking Service selectors match Pod labels/ports, and staging rollout tests under capacity/probe/config faults; add end-to-end synthetics and canary/rollback checks where supported.

### 26.4. Passing Criteria

Work passes when the learner:

- Distinguishes **Pod, rollout, scheduler, Service, Ingress/LB, and data** layers.
- Does not equate `Updated`, `Running`, `Ready`, or `Available` with healthy transactions.
- Cites evidence from events, logs, Pod labels, EndpointSlices, and request paths.
- Proposes mitigations that preserve data and avoid conflicting operators.
- Maintains Incident Command, escalation, and coverage for new alerts.
- Verifies **business and data** recovery rather than stopping at "green Pods."

## 27. Quick Checklist Before Closing a Kubernetes Incident

### Context and Impact

- [ ] Cluster/context, namespace, service, and environment verified accurate.
- [ ] Alert/incident ID, timestamp, severity, and responder ACK recorded.
- [ ] SLIs, synthetics, and user journeys reflect impact.
- [ ] Control plane separated from data plane; current state separated from root cause.
- [ ] IC/technical lead and scribe assigned when impact requires.

### Pods and Workloads

- [ ] Pod phase, STATUS column, Ready, ContainersReady, restarts, and node/zone checked.
- [ ] `describe pod` and events read with accurate timestamps saved.
- [ ] Current/`--previous` logs inspected as appropriate.
- [ ] Probes, images, config refs, memory, CPU, and dependencies cross-checked.
- [ ] Deployment desired/updated/ready/available counts compared.
- [ ] Rollout history, Progressing/Available conditions, and ReplicaSets checked.
- [ ] StatefulSet/Job/DaemonSet evaluated using their specific semantics.

### Scheduler, Services, and Networking

- [ ] `FailedScheduling`, requests, quotas, taints, node affinity, and topology checked.
- [ ] HPA/node scaling, healthy zones, and capacity/quotas evaluated.
- [ ] Service type, selector, ports/targetPort, and Pod labels match exactly.
- [ ] EndpointSlice shows eligible endpoints per architecture.
- [ ] Ingress/Gateway/LB/DNS/TLS/network policies inspected along the request path.
- [ ] EndpointSlice/Pod Ready never substituted for business transactions.

### Safety and Recovery

- [ ] Stateful resources never force-deleted/force-detached before fencing/quorum checks.
- [ ] All state changes have an operator, authority, approver, guardrails, and rollback.
- [ ] No bulk Pod/node deletions or restarts before assessing blast radius.
- [ ] Capacity and downstream systems checked before scaling or shifting traffic.
- [ ] SLIs, data correctness, backlog, latency, and redundancy verified.
- [ ] Owners assigned for open work, failback, communications, and postmortem.
- [ ] Across shift changes, IC/responders complete handover and backups cover new alerts.
- [ ] Drills and runbooks updated from discovered gaps, without blaming individuals.

## Summary

Inspecting Pods, rollouts, the scheduler, and Services in Kubernetes means **tracing from orchestration state to the live serving path**, not glancing at a `kubectl get pods` table. A Pod can be Running yet not Ready; a Deployment can be Available while customers fail; the scheduler may be working properly when rejecting an unplaceable Pod; a Service can exist while selecting zero eligible endpoints.

A reliable process is **verify impact → read desired and observed states → inspect Pods/containers → compare rollouts/ReplicaSets → analyze scheduler/capacity → verify Service/EndpointSlice/Ingress → choose guarded mitigations → check SLIs, data, and backlog → document blameless postmortems**. Combined with Incident Command, proper specialist escalation, shift handovers, and drills, operations teams can recover Kubernetes services safely without creating secondary incidents in the wrong layer.
