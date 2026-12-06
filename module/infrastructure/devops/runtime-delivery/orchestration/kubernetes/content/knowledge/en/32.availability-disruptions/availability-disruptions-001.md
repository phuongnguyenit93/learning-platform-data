# Distinguishing Voluntary Disruptions from Unexpected Incidents

> **Chapter:** Availability and Disruptions
>
> **Scope:** Kubernetes in DevOps operations: maintaining workload availability during Deployment updates, node maintenance, replica changes, and unexpected failures. This lesson focuses on how to classify events, select appropriate controls, and verify user-facing impact.

## 1. Why distinguish between the two types of disruptions?

An application running on Kubernetes can lose availability when a container or Pod stops serving requests. However, the causes leading to that state vary greatly:

- Operations staff schedule node maintenance and request Pod eviction to work safely.
- A pipeline deploys a new version, and the controller replaces Pods according to the rolling update strategy.
- A node loses power, network connectivity is partitioned, a container gets OOMKilled, or the application crashes.
- An intentional change accidentally exposes a bug, preventing new Pods from becoming Ready.

The first and second cases involve **deliberately initiated actions** that can be planned. The third case is an **unexpected incident**. The fourth case has both dimensions: the rollout operation was planned, but the application losing availability is an unexpected consequence.

Therefore, two questions must be separated:

1. **What event caused the Pod to stop, be replaced, or stop receiving traffic?** This is the *cause and controllability* axis.
2. **Were users affected, for how long, and to what extent?** This is the *availability outcome* axis.

A planned event does not guarantee zero downtime. Conversely, an unexpected node failure might cause no errors for users if the system still has healthy replicas in other failure domains.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between **voluntary disruptions** and **involuntary disruptions** in Kubernetes.
2. Explain why **PodDisruptionBudget (PDB)**, the **Eviction API**, the **RollingUpdate** strategy, and recovery mechanisms do not solve the same class of problems.
3. Read Deployment, Pod, PDB, and node status to determine actual impact instead of relying solely on a single Event.
4. Build runbooks for node maintenance and node outage handling, checking readiness, EndpointSlices, and SLIs before and after intervention.
5. Practice a rollout in an isolated namespace and observe the disruption budget of a multi-replica application.

## 2. Concepts: Voluntary and Involuntary Disruptions

### 2.1. Voluntary Disruption

A **voluntary disruption** is when a Pod is stopped or removed from service due to a deliberately initiated operational or transition action. Depending on the execution path, there may be coordination mechanisms before the Pod is terminated.

Common examples:

- Node maintenance using `kubectl drain` to relocate workloads.
- A node management system using the **Eviction API** to clear Pods before replacing a node.
- An operator deliberately deleting a Pod or scaling down a workload.
- Updating a Pod template, triggering a rollout that replaces Pods.
- Resizing or restructuring a cluster with an orchestration tool that moves Pods.

Not all of these actions are blocked by a PDB. **PDBs are primarily enforced through the Eviction API**; direct Pod deletion, scaling down replicas, or rolling update mechanisms may take different paths and are not blocked by a PDB acting as a controller gate.

In practice, the goal of an intentional action is maintenance, optimization, or upgrading; **unintended loss of traffic or availability must still be treated as an incident** for investigation.

### 2.2. Involuntary Disruption

An **involuntary disruption** occurs when a Pod becomes unavailable due to a failure or change outside the workload's pre-coordinated control:

- Node power loss, hardware failure, or kernel panic.
- Node network disconnect or loss of contact with the control plane.
- Container OOMKilled, runtime error, or continuous crashing.
- Disk exhaustion, memory pressure, and node conditions leading to failures or resource-pressure eviction.
- Connection failures to dependencies, storage, or networking preventing the application from serving requests.
- System errors causing a Pod to lose its Ready status even without planned maintenance.

Some failures stop the Pod; others leave the Pod running but unable to serve traffic. For **availability** goals, both must be monitored.

Kubernetes can self-heal by restarting containers, creating replacement Pods, moving workloads to other nodes, or updating EndpointSlices. The speed and completeness of recovery depend on the workload controller, nodes, scheduler, capacity, readiness, and the health of dependencies.

### 2.3. Comparison Table

| Aspect | Voluntary | Involuntary |
|---|---|---|
| Trigger | Planned maintenance, rollout, scaling, eviction request | Application, node, network, memory, or storage failure |
| Can timing be chosen? | Usually yes | Usually no |
| Can sequence be controlled? | Yes, via rollout/eviction/runbooks | Primarily prevention and post-failure recovery |
| Does PDB protect? | For evictions via the Eviction API, subject to conditions | Cannot prevent incidents; non-Ready Pods still consume budget |
| Key mechanisms | PDB, Eviction API, rollout strategy, graceful shutdown | Replicas, health probes, scheduling, self-healing, failure-domain spread |
| Verification signals | PDB, rollout, Events, Ready Pod count, SLI | Node/Pod Events, restart/termination reason, health, SLI |
| Typical risks | Evicting too many Pods, misconfigured drain/rollout | Multiple replica failures, node outage, dependency bottleneck |
| Goal | Limit the impact of planned changes | Fault tolerance, fast detection, service recovery |

**Do not classify solely from the `STATUS` column of `kubectl get pods`.** The same `Terminating` or `Pending` status can appear across many scenarios. You need to know who or what triggered it, whether maintenance or a rollout was scheduled, and the level of user impact.

## 3. How does a disruption sequence unfold in Kubernetes?

~~~mermaid
flowchart TD
    A["Pod serving traffic"] --> B{"Event causes Pod<br/>to lose serving ability?"}
    B -- "Voluntary request" --> C{"Uses<br/>Eviction API?"}
    C -- "Yes" --> D["Check PDB / eviction conditions"]
    D -- "Allowed" --> E["Pod termination and replacement<br/>by controller"]
    D -- "Temporarily rejected" --> F["Keep Pod; caller retries<br/>or investigates budget"]
    C -- "No" --> G["Controller/direct Pod deletion<br/>applies its own rules"]
    B -- "Unexpected failure" --> H["Node/Pod/container<br/>no longer Ready/Running"]
    H --> I["Kubelet/controller/scheduler<br/>attempts recovery"]
    E --> J["Readiness & EndpointSlice<br/>update serving routes"]
    G --> J
    I --> J
    J --> K["Measure errors/latency and<br/>user availability"]
~~~

In this diagram:

- **PodDisruptionBudget does not create new replicas.** A Deployment/ReplicaSet or corresponding controller manages the desired state, while the scheduler selects an eligible node.
- **Eviction API** is a path to request Pod removal through a mechanism that evaluates PDBs. If rejected due to budget, the caller typically retries later; do not assume the Pod or node has failed.
- **RollingUpdate** uses the workload controller's own strategy; a PDB does not directly limit Deployment/StatefulSet rolling updates.
- **Readiness** determines whether a Pod is considered ready to serve; kube-proxy, EndpointSlices, and the dataplane update traffic routing, though propagation delays, open connections, and application shutdown times remain.

The endpoint of both branches is measuring the **outcome**: whether requests still succeed, whether latency breaches the SLO, and whether critical functions are disrupted.

## 4. What does a PodDisruptionBudget protect?

### 4.1. A PDB is a disruption budget, not a recovery tool

**PodDisruptionBudget** is a `policy/v1` resource that specifies the number of Pods in a workload group that must remain healthy when handling **voluntary evictions** via the Eviction API.

Example: Deployment `checkout-api` has 3 Ready Pods. To ensure at least 2 Pods are maintained when a node drain tool requests eviction, you can use a PDB:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: orders
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout-api
~~~

Selected Pods must be in the same namespace as the PDB and have the label `app: checkout-api`. This PDB assumes the Pods belong to a workload with a compatible scale controller (such as a Deployment) so Kubernetes can calculate the expected Pod count.

When all 3 Pods are Ready, the budget typically allows **1 eviction** at a time. If only 2 Pods remain healthy, the budget may drop to **0**, and new eviction requests are blocked until more Pods become Ready. However, this is just a snapshot; status fields and pending evictions determine the actual value.

### 4.2. minAvailable and maxUnavailable

A PDB supports selecting **one of two** fields:

- `minAvailable`: the number or percentage of Pods that must remain **healthy**.
- `maxUnavailable`: the number or percentage of Pods allowed to be unhealthy, based on the workload scale managed by the controller.

Do not declare both fields in the same PDB.

Example of `maxUnavailable`:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: orders
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
~~~

For a 3-replica workload, `minAvailable: 2` and `maxUnavailable: 1` generally yield equivalent results under normal conditions. With percentages, Kubernetes rounds according to the field's rules: calculate specifically for each replica count rather than assuming "30% of 3 Pods" behaves continuously.

| Expected Replicas | PDB | Minimum Healthy Pods (typical) | Allowed Evictions When All Ready (typical) |
|---:|---|---:|---:|
| 3 | `minAvailable: 2` | 2 | 1 |
| 3 | `maxUnavailable: 1` | 2 | 1 |
| 5 | `minAvailable: 4` | 4 | 1 |
| 5 | `maxUnavailable: 20%` | 4 | 1 |
| 3 | `maxUnavailable: 30%` | 2 | 1 (percentage rounded up) |

Simplified calculation when a controller specifies the desired replica count:

~~~text
desiredHealthy ≈ replicas - allowedUnavailable
disruptionsAllowed ≈ max(0, currentHealthy - desiredHealthy - pendingEvictions)
~~~

This expression helps visualize the concept and **does not replace Kubernetes state logic**; the PDB controller also handles information from the scale controller, Pod conditions, recorded eviction requests, and rounding. Always read the actual `status.disruptionsAllowed` before acting.

### 4.3. PDB Status Fields

~~~bash
kubectl -n orders get pdb
kubectl -n orders describe pdb checkout-api
kubectl -n orders get pdb checkout-api -o yaml
~~~

Fields to understand:

| Field | Meaning |
|---|---|
| `status.currentHealthy` | Number of Pods counted as healthy when observed by the controller |
| `status.desiredHealthy` | Minimum healthy Pods required by the budget |
| `status.expectedPods` | Expected Pods determined by the scale controller |
| `status.disruptionsAllowed` | Number of voluntary evictions currently acceptable |
| `status.disruptedPods` | Pods recorded as currently undergoing disruption |
| `status.conditions` | Signals such as the `DisruptionAllowed` condition and current reason |
| `status.observedGeneration` | PDB generation observed by the controller, helping verify whether status reflects the latest spec |

The `currentHealthy` field reflects health according to the PDB's evaluation mechanism, tied to the Ready status. It **does not replace** checking HTTP/gRPC SLIs, latency, database connectivity, or application correctness.

**Note on selectors:** in `policy/v1`, an empty selector can match all Pods in the namespace, unlike the older `policy/v1beta1` API behavior. To avoid accidentally affecting other workloads, define `matchLabels` explicitly so it matches the exact set of Pods to protect.

### 4.4. Which cases does a PDB not protect?

A PDB **does not**:

1. Prevent node failures, network outages, OOMKilled events, or container crashes.
2. Automatically increase replicas, fix readiness, or self-heal the application.
3. Directly block every `kubectl delete pod` command; direct deletion can bypass the Eviction API's PDB check.
4. Directly limit Pod replacement progress during a Deployment/StatefulSet **rolling update**; those controllers have their own mechanisms.
5. Guarantee zero downtime if the application has only one replica, misconfigured readiness, insufficient capacity, or all replicas concentrated on a single node.
6. Ensure databases, caches, and dependencies can serve traffic while front-end Pods remain Ready.

Pods losing availability due to unexpected incidents can still **reduce the eviction budget**, because the healthy Pod count drops. That is intentional: when a cluster is degraded, the controller restricts further voluntary disruptions.

### 4.5. Unhealthy Pods and unhealthyPodEvictionPolicy

A Pod may fail readiness or stay stuck starting up, making drain progress difficult. The `unhealthyPodEvictionPolicy` field in a PDB adjusts how the Eviction API handles **running but unhealthy Pods**:

- `IfHealthyBudget` is the default behavior: only allows evicting unhealthy Pods when the health budget allows it.
- `AlwaysAllow` allows evicting running unhealthy Pods to prevent a failing Pod from blocking a drain indefinitely.

Example if evicting unhealthy Pods is truly needed:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: orders
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: checkout-api
~~~

Verify that your Kubernetes version supports this field and check its behavior in the current cluster. `AlwaysAllow` **does not make Pods healthier** and does not disable the PDB for healthy Pods; it targets situations where unhealthy Pods need to be cleared from a node. Monitor closely because insufficient capacity or configuration errors can cause replacement Pods to also remain non-Ready.

## 5. Eviction API and Node Drain: A Voluntary Operation

### 5.1. Cordon, drain, and uncordon are three distinct actions

- **Cordon:** marks a node as unschedulable so the scheduler does not place new regular Pods on it. It **does not** move running Pods.
- **Drain:** prepares a node for maintenance by attempting to remove eligible Pods, typically through the Eviction API, and waiting for them to be relocated or deleted according to conditions.
- **Uncordon:** allows the scheduler to place Pods on the node again after maintenance is complete.

Example commands:

~~~bash
kubectl cordon <NODE_NAME>
kubectl drain <NODE_NAME> --ignore-daemonsets --timeout=10m
kubectl uncordon <NODE_NAME>
~~~

This is an **illustrative runbook**, not instructions to run blindly on any cluster. `drain` can affect multiple namespaces and workloads on the same node. Inspect related Pods, PDBs, storage, and capacity beforehand; execute within an approved maintenance window. Do not run these commands on a production cluster without authorization.

`--ignore-daemonsets` acknowledges that DaemonSet Pods are not removed by drain like regular Pods. The command may require other options for Pods using `emptyDir`; `--delete-emptydir-data` accepts losing ephemeral data when a Pod is deleted. Do not add this flag mechanically if workloads rely on local data.

### 5.2. Why does a PDB pause a drain?

Suppose three `checkout-api` Pods have a PDB with `minAvailable: 2`. If one Pod has lost Ready status, only two healthy Pods remain. When draining a node hosting one of the healthy Pods, eviction may be temporarily rejected because it would drop healthy Pods below 2.

The Eviction API caller may receive a budget rejection error (e.g., HTTP 429 in some cases), and `kubectl drain` typically retries and waits. How to handle it:

1. Check PDB `disruptionsAllowed`, `currentHealthy`, and `desiredHealthy`.
2. Investigate why the Pod is not Ready: image, readiness, capacity, network, storage, or a bug.
3. Restore Pod health or schedulability first; verify whether scaling up replicas or fixing the application bug is appropriate.
4. Only consider controlled PDB adjustments after clearly evaluating the impact.

**Do not delete a PDB just to "let drain finish"** without a load-bearing and recovery plan. Doing so can allow the last healthy replicas to be removed.

### 5.3. Force delete and bypassing PDB

Direct Pod deletion operations, especially with forced options or tools that bypass the Eviction API, are not bound by PDB constraints. In emergencies where a node must be cleared urgently, that is a separate risk decision and must weigh actual availability.

Do not confuse the `--force` flag of `kubectl drain` with "bypass all PDBs"; its primary meaning relates to allowing drain to proceed when there are Pods not managed by a controller or under specific CLI version conditions. To understand what a command is doing, read the returned messages and the documentation for your `kubectl` version.

## 6. Voluntary RollingUpdate: A Different Controller

When the Pod template in a Deployment changes, Kubernetes creates a new ReplicaSet and replaces old Pods according to `strategy.rollingUpdate`.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: registry.example.invalid/checkout-api:1.8.3
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
~~~

With `replicas: 3`:

- `maxSurge: 1` allows the Deployment to temporarily run one extra Pod above the desired replica count during the rollout.
- `maxUnavailable: 0` instructs the controller to maintain available Pods up to the strategy's threshold during the rollout.
- The readiness probe must reflect true request-handling capability, otherwise the controller may consider a new Pod available too early.
- If new Pods fail to become Ready, the rollout may slow down or stall; check `progressDeadlineSeconds` and the Deployment's `Progressing` condition.

**Distinction from PDB:** Pods made unavailable or deleted during a rolling update may count toward PDB budget status, but the Deployment **is not directly throttled by a PDB during rollout**. To control rollouts, configure `maxSurge`, `maxUnavailable`, readiness/startup probes, and graceful shutdown in the application; to control evictions during drains, configure a PDB.

This matters when an operator sees PDB `disruptionsAllowed: 0` and assumes the Deployment "cannot delete any Pods." The Deployment still follows its own update logic; conversely, an ongoing rollout can cause a node drain to wait because the PDB budget is exhausted.

### 6.1. Rollout Indicators to Read

~~~bash
kubectl -n orders get deployment checkout-api
kubectl -n orders describe deployment checkout-api
kubectl -n orders rollout status deployment/checkout-api --timeout=180s
kubectl -n orders get replicasets -l app=checkout-api
kubectl -n orders get pods -l app=checkout-api -o wide
~~~

Compare `desired`, `updated`, `ready`, `available`, the version/image on each Pod, Events, and health endpoints. New Pods showing `Running` with `Ready=False` can still prevent a rollout from reaching its target.

### 6.2. Graceful Termination and Open Connections

When a Pod is terminated intentionally, Kubernetes marks it for deletion and kubelet sends a stop signal to the container following the termination sequence. The application must be able to stop accepting new requests, finish in-flight requests within the time limit, and close resources.

Example Pod template:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: checkout-api
      image: registry.example.invalid/checkout-api:1.8.3
      ports:
        - containerPort: 8080
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
        periodSeconds: 5
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
~~~

The `preStop` example illustrates a buffer delay; **do not blindly add sleep to every application**. The hook runs within the grace period and must be supported by the container image. Propagation of endpoint changes to proxies, client keep-alive behavior, and actual request completion times vary. Proper configuration depends on the protocol, application, and routing path.

When a node dies unexpectedly, **there is no guarantee that Pods will receive SIGTERM or complete preStop**. This is the fundamental difference between coordinated Pod termination and sudden failure.

## 7. How does an unexpected failure unfold?

### 7.1. Node Unreachable

For example, a node stops reporting status due to a power outage or network partition.

~~~mermaid
flowchart LR
    N["Node unreachable"] --> A["Node conditions / Lease<br/>stop updating"]
    A --> B["Control plane detects<br/>NotReady/Unknown"]
    B --> C["Pods on node may<br/>stop serving traffic"]
    C --> D["Endpoint / routing<br/>and node lifecycle handle state"]
    D --> E["Controller creates/maintains<br/>replicas when appropriate"]
    E --> F["Scheduler needs healthy node<br/>and sufficient resources"]
    F --> G["New Pod Ready; check SLI"]
~~~

Recovery can take time due to node detection mechanisms, default tolerations for `not-ready`/`unreachable` node states, node-controller eviction, volume detach/attach procedures, and replacement Pod scheduling. For a StatefulSet using exclusive PersistentVolumes, split-brain risk and fencing are critical; do not force-delete old Pods just to "speed things up" without knowing whether the node is actually powered off.

A PDB does not prevent a node outage because the node fails before any eviction negotiation can happen. Non-Ready Pods on that node typically lower `currentHealthy` and reduce allowed voluntary evictions on the remaining nodes.

### 7.2. Container Crash or OOMKilled

Symptoms:

~~~text
NAME                            READY   STATUS             RESTARTS
checkout-api-6bcf5c8d76-ab123  0/1     CrashLoopBackOff   8
~~~

Inspection:

~~~bash
kubectl -n orders describe pod <POD_NAME>
kubectl -n orders logs <POD_NAME> -c checkout-api --previous --tail=100
kubectl -n orders get pods -l app=checkout-api -o wide
~~~

If `Last State: Terminated` shows `Reason: OOMKilled`, investigate memory usage, container limits, memory pressure, and release changes. If a Pod restarts while remaining on the same node, there is no node outage; however, from a user perspective, lost endpoints or failed requests still constitute an unexpected disruption.

Kubelet can restart containers according to `restartPolicy`; the controller can replace a Pod if it fails or is deleted. User fault tolerance depends on whether Ready replicas remain and whether routing updates fast enough.

### 7.3. Pod Running but Service Failing

A Pod in `Running` phase only indicates that containers are running/started according to the Pod model; it does not prove requests are succeeding. A dependency timeout, congested queue, or database connection refusal can render the service unavailable even while Pods stay Running.

Check:

- Whether `readinessProbe` marks the Pod unready when it cannot handle requests.
- The actual number of Ready endpoints on the Service.
- HTTP 5xx/gRPC error rates, p95/p99 latency, and client-side timeouts.
- Logs and traces distinguishing internal errors from dependency errors.

This is why disruption classification must rely on both **cluster operations** and **application SLIs**.

## 8. Identifying Mixed Cases: Intentional Action, Unexpected Outcome

Classifying along two axes describes incidents more accurately:

| Trigger | Outcome | Reasonable Classification |
|---|---|---|
| Node drain during maintenance window; Pods relocate with no service errors | Maintenance goal achieved | Voluntary disruption, no significant user impact |
| Node drain; all replicas were on the same node; application goes down | Downtime due to lack of fault tolerance | Voluntary action causing unintended impact |
| Deployment rolling update succeeds; enough Ready Pods and stable SLIs | Controlled change | Voluntary rollout, no outage |
| Deployment rolls out new image causing CrashLoopBackOff | Loss of availability after deploy | Voluntary rollout, **unexpected application failure** |
| Node loses power; replicas in other zones stay healthy | No user disruption | Unexpected infrastructure failure tolerated by the system |
| Node loses power, stopping the sole Pod | Service outage | Unexpected incident, lack of redundancy |

Do not classify an outage as "planned maintenance" merely because it occurred inside a maintenance window. Conversely, do not label every Pod termination an incident if the system completes a rollout with SLIs staying within thresholds.

### 8.1. Example Event Timeline During a Bad Deploy

~~~text
09:00  Deployment of image v2.1 starts planned rollout.
09:01  New ReplicaSet creates Pods; new Pods enter CrashLoopBackOff.
09:02  Readiness fails; no new Ready endpoints.
09:03  Old replicas keep serving if strategy and capacity allow.
09:06  Rollout exceeds deadline; condition Progressing=False.
09:08  Operations team rolls back per runbook.
09:10  Error rate drops; desired replicas return to Ready.
~~~

From this timeline, three aspects can be separated: the **voluntary action** (rollout), the **abnormal failure** (new Pods crashing), and the **user impact** (which may or may not occur depending on old replicas and traffic flow).

## 9. Measuring True System Availability

Kubernetes metrics show whether Pods/Deployments meet desired configuration:

| Layer | Data to Inspect | Limitations |
|---|---|---|
| Deployment | Desired, Available, Updated, Unavailable replicas; rollout conditions | Does not directly measure user experience |
| Pod | Ready, restart count, termination reason, Scheduling/Node conditions | A Ready Pod does not guarantee all business endpoints succeed |
| PDB | `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` | Only an eviction budget, not request success rate |
| Service/EndpointSlice | Number of ready endpoints, ports, and endpoint conditions | Having endpoints does not prove the client path works |
| Ingress/API | Success rate, 5xx, latency, timeouts, request volume | Can be noisy due to downstream dependencies |
| Business checks | Completion rate of critical transactions | Covers business paths, but requires careful design and accurate measurement |

From an SRE perspective, an SLI can be defined as:

~~~text
availability = successful valid requests / total valid requests
~~~

Illustrative example (not a universal target for every product): out of 10,000 valid requests, if 9,990 succeed, the success rate is 99.9%. Teams must agree on what counts as "valid" and "successful," whether client-side bad requests are excluded, and the measurement window length.

Kubernetes metrics such as `availableReplicas=3` are important signals, but they **cannot replace** user-facing SLIs and SLOs. A cluster may have three Ready Pods that all return errors because they share a broken backend.

## 10. Selecting Disruption-Mitigation Measures by Risk

### 10.1. Increasing Fault Tolerance

- **Multiple replicas:** at least more than one instance for services requiring high availability; replica count must be based on load demand and tolerable failure levels.
- **Failure-domain distribution:** use `topologySpreadConstraints`, anti-affinity, or scheduler configuration to avoid placing all replicas on one node or zone.
- **Sufficient spare capacity:** the scheduler needs healthy nodes and capacity to place replacement Pods; adding replicas without available resources will not resolve an outage.
- **Appropriate readiness and startup probes:** prevent sending traffic to Pods not yet ready to serve; avoid over-coupled readiness checks that cause all Pods to drop out of the Service over a transient dependency blip.
- **Graceful termination:** handle SIGTERM, drain requests, respect termination windows, keep-alive connections, and message consumers.
- **Dependency resilience:** timeouts, bounded retries, circuit breakers, or degraded modes where appropriate; avoid retry storms.

### 10.2. How do PDB, scheduling, and rollout work together?

Suppose 3 frontend Pods all run on one node. A PDB with `minAvailable: 2` can prevent draining that node if multiple Pods would be evicted. However, if that node loses power, all 3 replicas can stop simultaneously, and the PDB cannot save them.

To reduce this risk, combine PDBs with replica distribution:

~~~yaml
spec:
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
~~~

This snippet is **part of a Pod template**; it assumes nodes have the `kubernetes.io/hostname` label and the cluster has enough eligible nodes. If topology or capacity is insufficient, `DoNotSchedule` can leave Pods Pending. Balance distribution requirements against scheduling feasibility according to your goals.

Design model:

~~~mermaid
flowchart LR
    A["Multi-replica application"] --> B["Failure-domain scheduling spread"]
    A --> C["PDB controls evictions via API"]
    A --> D["RollingUpdate controls Pod replacement on deploy"]
    A --> E["Readiness / graceful shutdown"]
    B --> F["Reduces risk of simultaneous replica loss"]
    C --> G["Reduces impact of voluntary maintenance"]
    D --> H["Reduces impact of updates"]
    E --> I["Reduces errors at traffic-shift boundaries"]
    F --> J["SLI & real availability"]
    G --> J
    H --> J
    I --> J
~~~

## 11. Runbook A: Before, During, and After Node Maintenance

### A1. Identify Affected Pods

~~~bash
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=<NODE_NAME>
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

Depending on the cluster, coordinate with namespace owners to identify which workloads are stateful, use local storage, or have strict SLAs. `get pdb -A` is read-only; do not infer a node's budget from a PDB in a single namespace.

### A2. Verify Safety Conditions Before Draining

Check at minimum:

1. Workloads have enough Ready replicas per SLO, with accurate PDB selectors and adequate budgets.
2. Other nodes have capacity for incoming Pods; taints/tolerations, affinity, volume topology, and quotas do not block scheduling.
3. Whether any Pods use `emptyDir`, local PVs, DaemonSets, static Pods, or special controllers requiring separate procedures.
4. Readiness, graceful termination, autoscaling, and traffic balancing are verified.
5. An approved maintenance window, an owner watching SLIs, and stop/rollback criteria are in place.

### A3. Execute with Observation

~~~bash
kubectl cordon <NODE_NAME>
kubectl drain <NODE_NAME> --ignore-daemonsets --timeout=10m
kubectl get pods -A -o wide --field-selector spec.nodeName=<NODE_NAME>
~~~

During the drain, observe:

- Whether PDB `disruptionsAllowed` drops, and whether evictions are rejected or waiting.
- Whether controllers create enough replacement Pods, and whether they schedule and become Ready.
- Whether application error rates, latency, endpoints, and traffic cross thresholds.

If the drain is blocked, **investigate the root cause first**; do not force-delete Pods just to push the procedure through. If SLIs degrade, halt further changes and execute the appropriate recovery runbook.

### A4. After Maintenance

~~~bash
kubectl get node <NODE_NAME>
kubectl uncordon <NODE_NAME>
kubectl get nodes -o wide
kubectl get pdb -A
~~~

Only `uncordon` once the node is healthy again and confirmed ready for workloads. Verify Ready Pods, endpoint status, and SLIs; record the maintenance completion time.

## 12. Runbook B: Handling Unexpected Disruptions

### B1. Distinguish Node Loss from Container/Application Failure

~~~bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
kubectl -n orders describe deployment checkout-api
kubectl -n orders get pods -l app=checkout-api -o wide
~~~

If a node is `NotReady` or `Unknown`, inspect node conditions, Pods scheduled on that node, related events, and the status of other nodes. If nodes are healthy while containers are in CrashLoopBackOff, focus on the application, image, resources, and dependencies.

### B2. Assess Service Impact

- How many replicas are Ready and in which failure domains?
- How many serviceable endpoints does the Service currently have?
- Are HTTP/gRPC SLIs, timeouts, and latency breaching thresholds?
- Have replacement Pods been scheduled, or are they blocked by insufficient CPU/RAM, taints, affinity, or quotas?
- Do stateful workloads risk using volumes on an unreachable node, or do they require a fencing procedure?

### B3. Fix the Root Cause Without Bypassing Safety

If the failure stems from insufficient capacity, expanding capacity or adjusting workloads according to procedure can help replicas return. If caused by a post-release bug, a rollback may be appropriate. If a node is only network-partitioned and still running, avoid having two simultaneous owners on exclusive storage or force-deleting stateful Pods before knowing the node's true state.

After recovery, verify:

~~~bash
kubectl -n orders rollout status deployment/checkout-api --timeout=180s
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders get pdb
~~~

In addition to these commands, check SLI dashboards and live transactions. If a PDB still shows `disruptionsAllowed: 0` after an incident, that may indicate healthy replicas have not fully recovered; do not proceed with maintenance on another node.

## 13. Hands-On Lab: Planned Rollout and Observing PDB

This lab runs strictly inside an **isolated namespace**, using images permitted by the cluster. It does not require draining a real node; draining is a node-wide operation that can affect other workloads.

### 13.1. Prepare a Three-Replica Deployment and PDB

Save the following manifest to `lab-availability.yaml` on your practice machine:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-availability
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: availability-demo
  namespace: lab-availability
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: availability-demo
  template:
    metadata:
      labels:
        app: availability-demo
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: availability-demo
  namespace: lab-availability
spec:
  selector:
    app: availability-demo
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: availability-demo
  namespace: lab-availability
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: availability-demo
~~~

Deploy:

~~~bash
kubectl apply -f lab-availability.yaml
kubectl -n lab-availability rollout status deployment/availability-demo --timeout=180s
kubectl -n lab-availability get pods -l app=availability-demo -o wide
kubectl -n lab-availability get service availability-demo
kubectl -n lab-availability get pdb availability-demo
~~~

Expected state once all three Pods are Ready and the PDB controller updates status: `currentHealthy=3`, `desiredHealthy=2`, and `disruptionsAllowed=1`. If the cluster lacks capacity for three replicas, do not interpret the budget against these expectations; inspect Pending Pods and scheduler Events first.

### 13.2. Observe Budget Before Rollout

~~~bash
kubectl -n lab-availability describe pdb availability-demo
kubectl -n lab-availability get pdb availability-demo -o jsonpath='{.status.disruptionsAllowed}{"\n"}'
kubectl -n lab-availability get deployment availability-demo
kubectl -n lab-availability get pods -l app=availability-demo --show-labels
~~~

Record a snapshot of `currentHealthy`, `desiredHealthy`, `expectedPods`, and `disruptionsAllowed`. Because PDB status has synchronization lag, if it does not match expectations immediately after applying, observe Pod Ready conditions, generation/status, and events.

### 13.3. Perform a Planned Rollout

To trigger a Pod template change without changing the image, run `rollout restart` **only inside the lab namespace**:

~~~bash
kubectl -n lab-availability rollout restart deployment/availability-demo
kubectl -n lab-availability rollout status deployment/availability-demo --timeout=180s
kubectl -n lab-availability get replicasets -l app=availability-demo
kubectl -n lab-availability get pods -l app=availability-demo -o wide
kubectl -n lab-availability get pdb availability-demo
~~~

Observe how the controller creates new Pods, waits for readiness, and then removes old Pods. At certain moments, the Pod count may exceed 3 due to `maxSurge: 1`. Note: **a PDB does not limit Deployment rollouts**, so a point-in-time `disruptionsAllowed` value must not be used as the sole explanation for rollout progress.

### 13.4. Simulate a Tightened Budget (Without Draining)

In the lab, you can temporarily scale the Deployment from 3 down to 2 replicas to observe the budget status after the Pods and PDB controller converge:

~~~bash
kubectl -n lab-availability scale deployment/availability-demo --replicas=2
kubectl -n lab-availability rollout status deployment/availability-demo --timeout=180s
kubectl -n lab-availability get pdb availability-demo
kubectl -n lab-availability describe pdb availability-demo
~~~

With `minAvailable: 2` and both Pods Ready, the budget typically shows `disruptionsAllowed=0`. This scale command is a **voluntary controller change**, not an Eviction API test; it can reduce replicas even though the PDB will not allow a new eviction. This is the exact distinction you need to recognize.

Restore:

~~~bash
kubectl -n lab-availability scale deployment/availability-demo --replicas=3
kubectl -n lab-availability rollout status deployment/availability-demo --timeout=180s
kubectl -n lab-availability get pdb availability-demo
~~~

If you want to test the Eviction API with a drain, do so only on a **dedicated lab node**, ensuring no other workloads are affected and a node recovery procedure is in place. Do not use shared or production nodes just to demonstrate a PDB.

### 13.5. Cleanup

After confirming the namespace was created specifically for this lab and contains no resources that need to be kept:

~~~bash
kubectl delete namespace lab-availability
~~~

### Expected Outcomes

- You can read `currentHealthy`, `desiredHealthy`, and `disruptionsAllowed` when the workload has 3 and 2 replicas.
- You can explain why `rollout restart` and `scale --replicas=2` still let the controller change Pods even when the PDB reports a low budget.
- You understand that `maxSurge`, `maxUnavailable`, and readiness govern rollout throttling.
- You do not confuse intentional fault-injection exercises in a lab with unexpected outages in production.
- You know to use real user metrics to verify that a rollout causes no service degradation.

## 14. Common Operational Mistakes

| Symptom | Misleading Conclusion | Better Analysis |
|---|---|---|
| `kubectl drain` waits due to PDB | "Kubernetes blocks maintenance." | PDB is protecting healthy Pod count; check budget, Ready Pods, and replacement schedulability |
| PDB shows `disruptionsAllowed: 0` yet rollout still replaces Pods | "PDB is broken." | Deployment rollouts use their own strategy and are not directly limited by PDB |
| Node crash wipes out all replicas despite PDB | "PDB guarantees HA." | PDB does not prevent node failures; replica distribution and spare capacity are required |
| Many Pods `Running` yet users see 5xx | "There is no disruption." | Inspect readiness, backends, metrics, traces, and SLIs |
| Planned rollout causes downtime | "That's just expected downtime." | The action was planned, but out-of-threshold impact is an incident requiring investigation |
| Drain command prompts about `emptyDir` | "Ephemeral data can always be ignored." | Ephemeral data may still matter; verify whether data loss is acceptable |
| Pods Pending after a node outage | "Just increase replicas." | May lack capacity or hit PV topology, taints, affinity, or quotas |
| StatefulSet Pod on partitioned node shows "deleted" in API | "Volume can be reattached immediately." | The old node may still be running; verify fencing/ownership and data safety |
| Non-Ready Pod stalls drain | "Delete the PDB to speed it up." | Investigate the unhealthy Pod, budget, and `unhealthyPodEvictionPolicy`; avoid removing the last healthy replicas |
| `Available` replicas equal desired | "Every transaction is succeeding." | Deployment availability does not replace request SLIs and business testing |

## 15. Self-Assessment Scenarios

**Scenario A — Controlled update:** A 4-replica Deployment has `maxUnavailable: 1` and `maxSurge: 1`. During rollout, the controller gradually removes old Pods after new Pods qualify. Zero request errors occur.

**Analysis:** This is a voluntary change; Pod termination events do not equal downtime. Verify readiness and SLIs, and understand that RollingUpdate differs from drain-initiated eviction.

**Scenario B — Sudden node death:** All three Pods of a service run on node A. Node A loses power; all three Pods stop serving.

**Analysis:** Unexpected disruption. A PDB cannot prevent node loss; prevention relies on spreading Pods across failure domains, spare capacity, and accurate readiness/routing. Recovery depends on the scheduler's ability to place new Pods.

**Scenario C — Blocked drain:** A three-replica workload has PDB `minAvailable: 2`, but only two Pods are Ready and one is in CrashLoopBackOff. Node maintenance is waiting on eviction.

**Analysis:** The budget may be 0. Fix the failing Pod or restore healthy capacity, check PDB status, and review the maintenance plan. Restoring one Pod to healthy can create eviction headroom.

**Scenario D — User-impacting rollout:** A new release is scheduled, but the new Pods have a misconfigured readiness probe. The controller allows the rollout to proceed based on current signals; traffic errors spike.

**Analysis:** The rollout action was voluntary, but user impact was unexpected. Fix the probe to match application behavior, roll back per runbook if needed, and verify error rates and latency after recovery.

**Scenario E — PDB and scaling:** PDB `minAvailable: 2`, Deployment currently has 3 Ready Pods. An administrator lowers `replicas` to 1 via a configuration change.

**Analysis:** A PDB is not a general blocker against controller scale-down. Changing replica counts can push a service below desired availability even with a PDB defined. Enforce scale controls in pipelines and change policies.

**Scenario F — Stateful storage:** A node running a database Pod loses connectivity, and the controller wants to start a replacement Pod on another node.

**Analysis:** Clarify node status and volume ownership before applying forced actions. Speeding up recovery with uncontrolled force deletion can cause write conflicts or data corruption.

## 16. Checklist Before Concluding on a Disruption

| Question | Evidence Source |
|---|---|
| Who or what initiated the Pod stop? | Maintenance schedule, pipeline, audit/change log, Events |
| Was there an Eviction API request or a controller change? | Commands/automation used, drain logs, rollout history, audit events |
| Does the PDB apply to the right Pods? | PDB selector, namespace, current/desired healthy, disruptionsAllowed |
| What strategy is the Deployment using to replace Pods? | `spec.strategy`, ReplicaSet, desired/updated/available |
| Are nodes healthy? | Node conditions, Events, status, and network |
| Are replicas spread across multiple failure domains? | `kubectl get pods -o wide`, node labels, topologySpreadConstraints |
| Is there enough capacity/schedulability for replacement Pods? | FailedScheduling Events, quotas, taints/affinity, volume binding |
| Do stopped Pods shut down gracefully? | preStop, terminationGracePeriodSeconds, logs, request draining |
| Are healthy endpoints left to serve traffic? | Service, EndpointSlice, readiness |
| How are real users impacted? | SLI error rate, latency, timeouts, business success rate |
| Is the system stable after remediation? | Rollout status, health, SLIs over a sufficiently long observation window |

## 17. Key Takeaways

1. **Voluntary disruptions** stem from intentionally initiated actions; **involuntary disruptions** stem from unexpected failures. User impact level is a separate evaluation axis.
2. **PDBs control evictions via the Eviction API** within defined limits; they do not fix node or application failures or replace rollout strategies.
3. **RollingUpdate** uses `maxSurge`, `maxUnavailable`, readiness, and graceful termination to limit Pod replacement impact during deployments.
4. **Node outages and container crashes** can occur without warning; multiple replicas, failure-domain scheduling spread, and spare capacity are the foundation of fault tolerance.
5. **A maintenance operation can trigger an incident.** If the outcome exceeds acceptable impact thresholds, treat it as an incident even if the initial change was scheduled.
6. **Verify with data:** Pod Ready status, PDBs, EndpointSlices, Deployment conditions, and real SLIs must be read together.
7. **Safe operations** require pre-checks before drains or rollouts, choosing the least disruptive action, verified recovery, and fixing configuration at the managed source.

The right mindset is: **identify the trigger → classify the disruption path → apply the right protection mechanism → measure user impact → verify recovery**. When you do not mistake a PDB for whole-system fault tolerance, you will choose far better Kubernetes maintenance and incident-response procedures.
