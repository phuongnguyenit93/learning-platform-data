# Detecting Missing Replicas and Creating Replacement Objects to Reach Desired State

## 1. Self-Healing Starts from Desired State

In a cluster, Pods and containers can stop for many reasons: process exit, application error, out-of-memory conditions, node disconnection, accidental deletion, or infrastructure maintenance. If a system only ran the exact number of Pods initially created without monitoring their state afterward, a single failure could degrade workload capacity or stop service delivery.

Kubernetes solves this problem through the **desired state** model and *reconciliation loops*. Operators declare the desired state, such as a Deployment requiring three replicas. Controllers observe the actual state and create, delete, or update objects to bring the system closer to the declared state.

*Self-healing* is the platform's ability to detect certain observable deviations or failures and automatically perform recovery actions. For example, when a Pod managed by a ReplicaSet is deleted, the ReplicaSet creates another Pod to maintain the replica count. When a container process terminates, the kubelet can restart the container according to `restartPolicy`.

Self-healing does not mean Kubernetes automatically fixes every application bug. It can restore Pod counts, restart processes, or replace Pods on other nodes; it does not automatically repair corrupted data, resolve business-logic deadlocks, restore backups, or guarantee that a newly created application is functioning correctly.

## 2. Desired State, Actual State, and the Reconciliation Loop

A workload resource typically describes its desired state in `spec`. The actual state is reflected in `status`. Controllers continuously read these two sections and take the necessary actions to reduce any discrepancy.

For example, a Deployment declares `replicas: 3`:

- If only two managed Pods exist, the controller must create one more Pod.
- If four managed Pods exist, the controller must scale down to three in a manner appropriate for the workload type.
- If a Pod is deleted, the ReplicaSet notices the current Pod count is below the desired count and creates a replacement Pod.
- If the image in the Pod template changes, the Deployment orchestrates a rollout to gradually transition to the new version.

```mermaid
flowchart TD
    A[Operator declares spec] --> B[API Server stores desired state]
    B --> C[Controller observes actual state]
    C --> D{Actual state matches desired state?}
    D -- Yes --> E[Continue monitoring]
    D -- No --> F[Create, delete, or update objects]
    F --> G[Scheduler and kubelet execute]
    G --> C
    E --> C
```

This loop operates continuously and asynchronously. After a Pod is deleted, a replacement Pod does not necessarily appear instantaneously: the controller must observe the change, create a Pod object, the scheduler selects a node, the kubelet pulls the image and starts the container, and then probes confirm the state. If the cluster lacks resources or the image cannot be pulled, the process may be delayed.

Different controllers have different responsibilities. The Deployment controller manages ReplicaSets; ReplicaSet maintains the Pod count; StatefulSet manages Pods with stable ordinals; DaemonSet ensures Pods run on eligible nodes; Job manages task runs to completion. The kubelet manages containers on a node. No single process is responsible for fixing every type of failure.

## 3. Distinguishing Container Restart, Pod Replacement, and Workload Recovery

These three actions are often confused, yet they have distinct scopes:

| Event | Primary Component | Outcome | Pod Identity |
| --- | --- | --- | --- |
| Process inside container terminates | Kubelet per `restartPolicy` | Container is restarted within the existing Pod if policy allows | Pod UID and Pod IP usually remain the same |
| Pod is deleted or removed by controller | Workload controller such as ReplicaSet/StatefulSet | Creates a new Pod object as a replacement if desired state requires | New Pod has a new UID and may have a different IP |
| Node loses ability to serve | Node controller, kubelet, workload controller, and scheduler coordinate | Pods on the node may be marked failed/evicted; controller creates replacement Pods when conditions permit | Replacement Pod is a new object; may be placed on another node |

### 3.1. Container Restart Within the Same Pod

A Pod has `spec.restartPolicy` with the following values:

| Value | Behavior |
| --- | --- |
| `Always` | Restarts terminated containers, regardless of exit code |
| `OnFailure` | Restarts containers only when terminated with a non-zero exit code |
| `Never` | Does not restart terminated containers |

For Pods managed by a Deployment or StatefulSet, `restartPolicy` must normally be `Always`. The kubelet can restart only the failed container without replacing the entire Pod. For example, if a sidecar exits while the API container is still running, the kubelet can restart the sidecar within the same Pod.

When a container restarts, the Pod UID usually does not change. The Pod's IP address and volumes are also typically preserved. However, the temporary writable filesystem inside the container may be recreated depending on the runtime and how the container starts; data that needs to be shared or persisted across container restarts should be placed in an appropriate volume.

### 3.2. Pod Replacement

A Pod is an object with a relatively short lifecycle. When a Pod is deleted, a ReplicaSet or another controller creates a new Pod object if needed to maintain the desired state. The new Pod has a different UID; its IP is typically reallocated and may change. Services allow clients to reach a backend group without hardcoding individual Pod IPs.

Pod replacement typically occurs when a Pod object is deleted, evicted, a node is determined to be unavailable, or a controller needs to replace Pods during a rollout. A container merely restarting does not mean the Pod was replaced.

### 3.3. Workload Recovery

Workload recovery is an outcome at the application or replica-group level. A new Pod may already be `Running`, yet the application is not ready, has not synchronized data, or has not joined the cluster. Controllers can only monitor the configured Kubernetes conditions; the application still needs appropriate readiness, startup, and recovery logic.

## 4. ReplicaSet Maintains the Pod Count

A ReplicaSet is a controller that ensures the number of matching Pods matches a selector and the desired replica count. A Deployment normally manages ReplicaSets rather than operators creating ReplicaSets directly.

When a Deployment declares three replicas, the ReplicaSet watches Pods that match its labels and are under its ownership. If a Pod is manually deleted, the ReplicaSet detects that only two Pods remain and creates one more new Pod.

```yaml
apiVersion: apps/v1
kind: ReplicaSet
metadata:
  name: orders-api-rs
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: nginx:1.27
```

The manifest above illustrates the ReplicaSet mechanism; in real applications, ReplicaSets should be managed through a Deployment for convenient rollouts and rollbacks. The selector must match the labels in the Pod template. Controllers with overlapping selectors can compete for ownership of the same Pods and cause unpredictable behavior.

A ReplicaSet maintains the number of existing Pods matching the selector; it does not guarantee all Pods are Ready. If a Pod exists but its readiness probe fails, the ReplicaSet still counts that Pod toward the replica total; it does not automatically create a fourth Pod just because an existing Pod is not Ready. This is why it is necessary to distinguish Pod count from the number of ready serving endpoints.

## 5. Deployment Orchestrates Replacement and Rollout

A Deployment manages ReplicaSets to deploy stateless applications. It adds update strategies, rollout history, and the ability to roll back to a previous revision.

With the `RollingUpdate` strategy, a Deployment can create new Pods before deleting old Pods. Two important parameters:

- `maxSurge`: the number of Pods that can exceed the desired replica count during a rollout.
- `maxUnavailable`: the maximum number of Pods that can be unavailable during a rollout.

For example, with three replicas, `maxSurge: 1`, and `maxUnavailable: 1`, the Deployment can create one extra new Pod and gradually replace old Pods while limiting availability loss according to the strategy. These values should be chosen based on capacity and SLOs.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

In this example, the Deployment maintains three replicas. `minReadySeconds: 5` requires a Pod to stay Ready continuously for at least five seconds before being considered Available for rollout progress tracking. The readiness probe determines whether a Pod is eligible to receive traffic; the liveness probe helps detect containers that are no longer functioning properly and instructs the kubelet to restart the container after consecutive failures reach the threshold.

If new Pods fail to become Ready, the rollout can halt its progress. This is a protective behavior: the Deployment should not continue replacing all old Pods with a broken new version. Operators need to inspect events, logs, probes, and rollout status rather than repeatedly deleting Pods.

## 6. StatefulSet, DaemonSet, and Job Have Different Recovery Models

Not every workload uses a ReplicaSet. Each controller has its own recovery model:

| Controller | Desired State | When an Object Is Lost |
| --- | --- | --- |
| Deployment/ReplicaSet | Maintains a count of interchangeable Pod replicas | ReplicaSet creates a new Pod to meet the count |
| StatefulSet | Maintains Pods with stable ordinals, names, and storage identity | Recreates the Pod with the same ordinal; the corresponding PVC can be reattached |
| DaemonSet | Maintains one Pod on each eligible node | Creates a Pod on matching nodes; the Pod is tied to a specific node |
| Job | Completes the required number of runs or tasks | Creates retry Pods according to `backoffLimit` and Job policy |
| CronJob | Creates Jobs on a schedule | Jobs and Pods are created on schedule; retry handling depends on Job configuration |

### 6.1. StatefulSet

A StatefulSet maintains identity by ordinal such as `ledger-0`, `ledger-1`, `ledger-2`. If Pod `ledger-1` is replaced, the controller creates a new Pod with the same logical name and can reattach that ordinal's PVC. UID and IP may still change.

A StatefulSet does not automatically repair corrupted data or elect a leader. The application must handle replication, quorum, data synchronization, and member recovery. If a volume has not detached from a failed node, attaching the PVC to the new Pod may be delayed or require storage intervention first.

### 6.2. DaemonSet

A DaemonSet ensures Pods are present on eligible nodes, typically used for log agents, node exporters, or networking components. If an agent Pod on a node is deleted while the node remains operational, the DaemonSet controller creates a replacement Pod on that node. If the node is no longer eligible or is removed from the cluster, the DaemonSet adjusts its Pod set according to the target node set.

### 6.3. Job and CronJob

A Job focuses on completing finite work. If a Pod fails, the Job controller can create retry Pods according to `backoffLimit`, `restartPolicy`, and completion status. Not every Job should retry indefinitely; tasks need idempotency or a checkpoint mechanism to avoid writing duplicate data on retries.

## 7. Detecting Failures via Container State and Health Probes

Kubernetes has multiple signals to determine how a container or Pod is performing. The right signal must be used for the right goal.

| Signal | Meaning | Related Action |
| --- | --- | --- |
| Container process exit | Main process has terminated | Kubelet applies `restartPolicy` |
| Consecutive liveness probe failures | Container is no longer operating properly per configured check | Kubelet restarts container |
| Startup probe not yet succeeded | Application has not completed startup within configured threshold | Temporarily delays liveness/readiness probes per startup config |
| Readiness probe failure | Container is not ready to receive traffic | Pod is not considered Ready; Service endpoints generally are not selected to serve |
| Pod deleted/evicted | Pod object terminates or is removed from node | Workload controller may create a replacement Pod |
| Node NotReady/Unreachable | Node does not report status or is unavailable | Node controller applies taints; Pods may be evicted after toleration period |

### 7.1. Readiness Does Not Automatically Restart Containers

A readiness probe answers the question: "Can the container receive traffic right now?" When readiness fails, the Pod transitions to NotReady and EndpointSlice reflects that the endpoint is not ready. The kubelet does not restart a container merely because its readiness probe fails.

If a Pod exists but stays NotReady, the ReplicaSet still counts that Pod as an existing replica. Consequently, a workload can lack serving endpoints even though the number of running Pods equals the desired replica count. You must investigate the application, dependencies, and readiness logic.

### 7.2. Liveness Can Cause a Restart Loop If Misconfigured

A liveness probe should check whether the process is still capable of operating, and should not depend on every external service. If a database is temporarily slow and an API's liveness probe directly checks the database, many Pods may be restarted simultaneously even though the API processes could recover. This causes the incident to spread.

A startup probe suits slow-starting applications. When a startup probe is declared, liveness and readiness probes do not execute until the startup probe succeeds. Probe configurations need realistic timeouts, periods, and failure thresholds.

## 8. Node Failure and the Replacement Pod Creation Process

A node can lose connectivity due to hardware failure, kernel panic, network loss, or kubelet stoppage. The control plane tracks Node status via Node status and Lease heartbeats. When a node fails to send heartbeats within the expected window, its status can transition to `Unknown` or `NotReady`.

The node lifecycle controller can apply taints such as `node.kubernetes.io/unreachable` or `node.kubernetes.io/not-ready`. Pods with matching tolerations can continue existing for a specified duration; once the toleration period expires, Pods can be evicted. Pods created by standard controllers often receive default tolerations for these situations, though timings and behavior can be configured differently.

Once an old Pod is determined to no longer be runnable, the ReplicaSet/StatefulSet or corresponding controller creates a replacement Pod. The scheduler looks for a node that satisfies requests, affinity, topology, taints/tolerations, and other constraints. If no node is eligible, the new Pod remains Pending until capacity becomes available or configuration is adjusted.

```mermaid
sequenceDiagram
    participant N as Node
    participant K as Kubelet
    participant C as Control Plane
    participant W as Workload Controller
    participant S as Scheduler
    N->>K: Node operates and sends heartbeat
    K->>C: Updates Node status / Lease
    N--xK: Node loses connectivity
    C->>C: Detects overdue heartbeat
    C->>C: Marks NotReady/Unknown, adds taint
    C->>W: Pod handled per toleration/eviction
    W->>C: Creates replacement Pod per desired state
    C->>S: New Pod has no node assigned
    S->>C: Selects suitable node
    C->>K: Kubelet on new node runs Pod
```

This process is not instantaneous. It depends on node failure detection time, tolerations, eviction, the scheduler, capacity, and application startup time. For stateful workloads, volume detach/attach and data safety checks can make recovery take longer.

### 8.1. Caution with Pods on Unreachable Nodes

When a node loses connectivity, the control plane may not know for certain whether processes inside the Pod have stopped or are still writing data. Force-deleting a Pod and creating a replacement too early can result in two processes accessing the same data if the old node is actually still running while network-partitioned.

For `ReadWriteOnce` volumes, the CSI driver and storage backend typically have attach/detach mechanisms to restrict simultaneous attachment, though details depend on the driver and backend. For distributed databases, application-level fencing or consensus mechanisms are needed to prevent split-brain. Do not use force delete as the default action when a Pod is in Unknown or Terminating state.

## 9. Service and EndpointSlice Maintain the Serving Path

Pod replacement usually yields a new Pod IP. Clients should not hardcode Pod addresses. A Kubernetes Service provides a stable access point and uses selectors to pick backend Pods. The EndpointSlice controller updates the endpoint set when Pods are created, deleted, or change readiness state.

When an old Pod is lost:

1. EndpointSlice is updated so the old endpoint is no longer used as a Ready endpoint.
2. The workload controller creates a replacement Pod if desired state requires it.
3. The new Pod starts and runs its readiness probe.
4. Once the Pod is Ready, the new endpoint is published for the Service.

During the transition window, the number of endpoints may be lower than desired. If no Ready endpoints remain, the Service has no ready backend to serve requests. A Service existing and having a ClusterIP does not guarantee the backing application is healthy.

## 10. PodDisruptionBudget and Limits of Availability Protection

A PodDisruptionBudget (PDB) lets you declare the maximum voluntary disruption or minimum number of Pods that must stay ready within a Pod group. PDBs are commonly used to prevent voluntary eviction operations such as `kubectl drain` from dropping ready Pods below allowed thresholds.

Example:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

With the selector above, the PDB requires at least two matching Pods to remain ready during PDB-controlled voluntary evictions. If the workload has three replicas and one Pod is failing, a drain operation can be blocked until enough Pods are Ready or the policy is adjusted.

A PDB does not prevent involuntary failures such as node crashes, power loss, kernel panics, or Pods deleted directly by operations that do not go through the Eviction API. Nor does a PDB replace `maxUnavailable` and `maxSurge` in a Deployment's rollout strategy; rolling updates are orchestrated by the Deployment controller under its own strategy.

A PDB must have a selector matching the right Pod group and should not set requirements higher than the workload's actual capacity. An overly strict PDB can stall node maintenance; an overly loose PDB fails to protect the necessary number of replicas.

## 11. Self-Healing Does Not Replace Autoscaling and Data Recovery

The following mechanisms often work together, but solve different problems:

| Mechanism | Goal | Example |
| --- | --- | --- |
| Self-healing | Restores failed objects or processes to reach desired state | ReplicaSet creates replacement Pod |
| Horizontal Pod Autoscaler | Changes replica count based on metrics | Scales Deployment from 3 to 6 Pods when CPU/metrics increase |
| Cluster Autoscaler | Changes node count to accommodate unscheduled Pods or optimize capacity | Adds nodes when Pods are Pending due to resource shortage and config allows |
| Readiness/liveness/startup probes | Provides signals about container state and ability to receive traffic | Marks NotReady or restarts container |
| Replication/backup/restore | Protects and recovers application data | Restores database backup or synchronizes data replicas |

If a Pod is deleted, self-healing can create a new Pod. If workload load increases continuously, HPA can increase replicas. If there are no nodes to run new Pods, Cluster Autoscaler can add nodes if installed and configured. If data in a volume is corrupted, data recovery mechanisms of the application or storage system are required.

Do not treat "having enough Pods" as proof that an application has recovered. Check readiness, endpoints, latency, errors, replication lag, quorum, and relevant business metrics.

## 12. Diagnosing When a Pod Is Not Replaced or Does Not Recover

Useful commands:

```bash
# View Deployment and desired/actual replica counts
kubectl get deployment orders-api -n production

# View ReplicaSets managed by the Deployment
kubectl get replicasets -n production -l app=orders-api

# View Pods, nodes, and status
kubectl get pods -n production -l app=orders-api -o wide

# View Pod details, probes, container state, and events
kubectl describe pod <pod-name> -n production

# View node status
kubectl get nodes
kubectl describe node <node-name>

# View latest events in the namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Monitor rollout progress
kubectl rollout status deployment/orders-api -n production
kubectl rollout history deployment/orders-api -n production

# View current and previous container logs
kubectl logs <pod-name> -n production -c api
kubectl logs <pod-name> -n production -c api --previous

# Check Service endpoints
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-api
```

### 12.1. Symptom and Inspection Guide Table

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| Pod deleted with no replacement Pod | No owning controller, wrong selector, or desired replicas is 0 | Check ownerReferences, Deployment, ReplicaSet, and selector |
| Replacement Pod is Pending | Insufficient CPU/memory, unbound PVC, incompatible affinity/taint | `describe pod`, `describe node`, `describe pvc`, and scheduler events |
| Pod in CrashLoopBackOff | Process exiting repeatedly, misconfiguration, OOM, or overly strict liveness | `logs --previous`, `describe pod`, exit code, and probe events |
| Pod Running but NotReady | Readiness failing or dependency not ready | Check readiness endpoint, logs, and EndpointSlice |
| Node NotReady with old Pod still Unknown | Node disconnected; toleration/eviction not yet completed | Node conditions, taints, Pod tolerations, and events |
| New StatefulSet Pod cannot mount volume | Volume not detached yet, CSI error, or incompatible topology | PVC/PV, VolumeAttachment, CSI events, and storage logs |
| Deployment rollout stalled | New Pod not Ready or insufficient capacity | `rollout status`, `describe deployment`, Pod events, and resource requests |
| New Pod Ready but application still failing | Application has not recovered state, wrong config, or dependency failing | Application logs, SLOs, replication/quorum, and business metrics |

### 12.2. Identifying Who Owns a Pod

A Pod created directly without a controller will not be automatically recreated when deleted. Check `ownerReferences` on the Pod or use `kubectl describe pod` to identify the ReplicaSet, StatefulSet, DaemonSet, or Job managing it.

If the Pod is managed by a ReplicaSet, check the selector and `spec.replicas`. If the Pod has no owner reference, determine who or what system is responsible for recreating it. Do not assume every Pod in the cluster has an automatic self-healing mechanism.

## 13. Common Limitations and Design Mistakes

1. **Checking only Pod count:** A Pod may be Running while NotReady or before the application has synchronized data. Monitor both readiness and business metrics.
2. **Using liveness to check dependencies:** A temporary dependency failure can cause all containers to restart repeatedly. Use readiness for traffic eligibility and design liveness to focus on the process.
3. **Not declaring a controller:** Directly run Pods are not automatically recreated after deletion. Use an appropriate Deployment, StatefulSet, DaemonSet, or Job.
4. **Overlapping selectors:** Multiple controllers may claim the same Pods as part of their group. Design distinct labels and selectors.
5. **Insufficient spare capacity:** The controller creates a replacement Pod, but the scheduler cannot find a suitable node. Calculate requests, headroom, and node scaling capability.
6. **Treating PDB as protection against all failures:** A PDB only regulates certain voluntary disruptions via the Eviction API; it does not prevent node failures or all Pod deletions.
7. **Force-deleting stateful Pods too early:** Can create two processes accessing data concurrently if the old node is still running. Verify fencing and storage before intervening.
8. **Not designing applications for retry/restart:** A new Pod may reprocess the same message or task. Use idempotency, checkpoints, and appropriate transactions.
9. **Assuming self-healing repairs data:** Creating a new Pod does not restore deleted or corrupted data. Replication, backups, and restores are required.
10. **Not verifying endpoints after recovery:** A Pod may be Ready while the Service selector is wrong or endpoints have not updated as expected. Check EndpointSlice and real requests.

## 14. Self-Check Questions

1. How are desired state and actual state used in a reconciliation loop?
2. How does a container restart differ from Pod replacement in terms of UID, IP, and volumes?
3. Why can a ReplicaSet maintain the full Pod count while the workload still lacks enough Ready endpoints?
4. How does a Deployment use `maxSurge` and `maxUnavailable` to control a rollout?
5. How does a StatefulSet handle Pod replacement differently from a Deployment?
6. How does the node controller use heartbeats, conditions, and taints to respond to a node failure?
7. Which types of disruption does a PDB protect against, and which does it not?
8. Why does a failed readiness probe not automatically cause a container restart?
9. When a replacement Pod is Pending, which scheduling and storage constraints should be checked?
10. Why does self-healing not replace data replication, backup, and restore?

Kubernetes self-healing is the coordinated result of the kubelet, controllers, scheduler, node lifecycle, and networking mechanisms. When a container fails, the kubelet can restart the process; when a Pod is lost, the workload controller creates a replacement object; when a node fails, the control plane detects it and schedules new Pods if cluster conditions allow. Understanding each level accurately helps design probes, replicas, storage, disruption policies, and diagnostic workflows aligned with the workload's desired state.
