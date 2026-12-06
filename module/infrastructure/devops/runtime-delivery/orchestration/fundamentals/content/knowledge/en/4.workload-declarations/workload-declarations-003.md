# Distinguishing Stateless Applications, Stateful Applications, and Node-Scoped Tasks

When declaring workloads on Kubernetes, operators need to choose a resource type that accurately reflects how the application runs and is maintained. A web service whose replicas are interchangeable usually fits a `Deployment`. A database requiring stable identity and volumes usually fits a `StatefulSet`. An agent that must run on every matching node is usually managed by a `DaemonSet`.

All three workload types describe a desired state so controllers continuously reconcile it against actual state. The differences lie in how Pod count is determined, Pod identity, how storage is attached, and the scope of nodes to run on. Choosing the right workload type ensures scheduling, discovery, storage, and lifecycle updates operate in line with the application's characteristics.

## 1. Three Workload Types and the Problems They Solve

| Workload Type | Representative Kubernetes Resource | How Pods Are Determined | Key Characteristics to Consider |
| --- | --- | --- | --- |
| Stateless application | `Deployment` | Replica count declared by `spec.replicas` | Pods are interchangeable; updated and scaled by replica count |
| Stateful application | `StatefulSet` | Replicas with ordered stable identities | Stable network identity and volumes bound per Pod |
| Node-scoped workload | `DaemonSet` | One Pod per node matching selection criteria | Pod count changes with eligible nodes; usually supports or augments the node |

Do not pick a workload type by the application's name alone. A web application may store sessions in each Pod's memory, in which case its behavior is no longer purely stateless. Conversely, a stateful application can still run on a `Deployment` if its architecture and storage mechanism do not require stable Pod identity. Base your choice on requirements for data, identity, placement, and lifecycle.

## 2. Stateless Applications and Deployment

A **stateless** workload processes requests without needing to retain unique business state in a single Pod's memory or local filesystem between requests. Data that needs persistent storage is usually kept in external services such as databases, object storage, shared caches, or specialized storage systems.

Common examples include web frontends, stateless APIs, gateways, independent request-processing services, and workers pulling jobs from a shared queue.

### Why Does Deployment Fit?

`Deployment` manages a set of Pods via a `ReplicaSet`. Operators declare the desired replica count; the ReplicaSet controller creates or deletes Pods to bring the count to the target. Pods do not have stable identities: when a Pod is replaced, the new Pod receives a different name and UID, and may be placed on a different node by the scheduler.

This characteristic is useful when replicas are interchangeable:

- **Scaling:** increase `spec.replicas` to get more Pods to handle load; decrease replicas to reclaim resources.
- **Self-healing:** when a Pod is deleted or no longer exists, the ReplicaSet creates a replacement Pod.
- **Rollouts:** when the Pod template changes, Deployment creates a new ReplicaSet and gradually shifts Pod counts between the old and new versions according to the update strategy.
- **Discovery:** a Service selects Pods by label and provides a stable access point while Pod IPs can change.
- **Autoscaling:** a Horizontal Pod Autoscaler (HPA) can adjust replica counts based on configured metrics and policies.

### Deployment Example

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-api
  template:
    metadata:
      labels:
        app: web-api
    spec:
      containers:
        - name: api
          image: example.com/team/web-api:1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

This is an illustrative manifest; replace the image and probe endpoint with values from your actual application. `replicas: 3` instructs the controller to maintain three Pods. The scheduler chooses a node for each new Pod based on resource requests, affinity, taints/tolerations, and other constraints. Kubelet on the chosen node executes the container.

If a `web-api` Pod is deleted, the replacement Pod does not inherit the old Pod's memory or ephemeral writable filesystem. Therefore, the application must be able to start on any suitable node and retrieve needed data from external services. The Service can continue providing the same DNS name even though the backing Pods are recreated.

### Checklist for Stateless Workloads

- Can a request be handled by any replica?
- Are sessions, uploaded files, and business data stored in an appropriate persistent or shared location?
- Does the application handle request retries without creating duplicate side effects?
- Does the readiness probe reflect ability to serve traffic, and does shutdown drain in-flight requests before the Pod terminates?
- If using a PVC, can multiple replicas mount and write to it under the storage backend's access modes and semantics?

Stateless does not mean the application uses no data or cannot use volumes. It describes how the application manages state and identity when a Pod is replaced. A Deployment can still attach volumes; you must clearly define whether data can be shared across replicas and who is responsible for data synchronization.

## 3. Stateful Applications and StatefulSet

A **stateful** workload needs to maintain a stable association between an application replica and its identity, data, or role. Examples include members of a database cluster, distributed storage systems, message brokers, and systems requiring fixed ordering or identity.

A stateful Pod usually requires two kinds of stability:

1. **Stable identity:** Pods have ordinal names such as `db-0`, `db-1`, `db-2`. When a Pod is recreated, its name and ordinal can be preserved even though its UID and new process differ from the old Pod.
2. **Stable storage:** each Pod can receive its own PersistentVolumeClaim via `volumeClaimTemplates`. When a Pod is replaced, the corresponding claim can be reused according to the configured storage and lifecycle policies.

### What Does StatefulSet Manage?

`StatefulSet` manages Pods with ordered, stable identities. Each Pod is bound to an ordinal; StatefulSet can create, delete, and update Pods under ordered management policies. Common characteristics include:

- **Predictable Pod names:** `db-0`, `db-1`, ... allow cluster members to recognize one another.
- **Stable network identity:** often paired with a headless Service to publish individual DNS entries per Pod.
- **Dedicated PVC per Pod:** `volumeClaimTemplates` create claims matching each ordinal, preventing data from being mounted onto the wrong replica.
- **Order management:** the default policy creates or deletes Pods sequentially; behavior can be adjusted when the workload supports parallel startup.
- **Controlled updates:** StatefulSet's rollout strategy should be evaluated against version compatibility and the application's replication mechanism.

StatefulSet provides identity and storage-binding mechanisms. It does not automatically handle data replication, leader election, write conflict resolution, or transaction consistency. Those functions belong to the application or data system.

### Headless Service and Discovery

A standard Service provides a single stable address for a group of endpoints. With StatefulSet, a headless Service (`clusterIP: None`) is commonly used to publish DNS bound to each Pod. The DNS name pattern typically takes the form:

```text
<pod-name>.<service-name>.<namespace>.svc.cluster.local
```

For example, Pod `db-0` belonging to a StatefulSet using Service `db-headless` in namespace `data` can be addressed via `db-0.db-headless.data.svc.cluster.local`. Pod name resolution also depends on how endpoints are published, readiness status, and cluster DNS configuration.

### StatefulSet Example

The Service and StatefulSet are often declared together:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: db-headless
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: client
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
spec:
  serviceName: db-headless
  replicas: 3
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: database
          image: example.com/team/database:1.0
          ports:
            - name: client
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 10Gi
```

This is a structural example, not a production-ready database configuration. You must supply the actual image, data path, initialization config, credentials, probes, StorageClass, and data protection policies for the application. `volumeClaimTemplates` requests one claim per Pod; for example, three replicas will have dedicated claims attached to `db-0`, `db-1`, and `db-2`.

When `db-1` is replaced, StatefulSet creates a new Pod with ordinal `1`. The new Pod can reuse the corresponding PVC if the claim and volume still exist and can attach to the chosen node. The new Pod still has to be scheduled by the scheduler and started by kubelet; stable identity does not mean the old process continues running.

### Checklist for Stateful Workloads

- Does each replica hold its own data, or do multiple replicas access the same dataset?
- How does the application handle data replication and synchronization?
- Are leader election, quorum, or fencing needed to prevent two members from writing simultaneously?
- Do the StorageClass, access mode, topology, and attach/detach times meet recovery requirements?
- During rollouts or scale-downs, does the shutdown order affect quorum and availability?
- Are backups, restores, and data consistency verification procedures in place?

Do not increase `replicas` on a database StatefulSet just to boost capacity without understanding how the database joins the cluster and replicates data. Kubernetes creates additional Pods and volumes; the application must properly configure the new member.

## 4. Node-Scoped Workloads and DaemonSet

A **node-scoped** workload needs one Pod on every node matching the selection criteria. Pods typically perform node-support work or local data collection rather than serving arbitrary business replicas for the whole cluster.

Common examples:

- Agents collecting logs or metrics from each node.
- Security, compliance-checking, or node-monitoring agents.
- Networking or storage components that must run on matching nodes.
- Configuration sync or local resource cleanup processes.

### How Does DaemonSet Work?

`DaemonSet` ensures one Pod exists on each node matching its selector, affinity, tolerations, and scheduling conditions. When a new eligible node joins the cluster, the controller creates a Pod for that node. When a node is no longer part of the target node set, the corresponding Pod can be removed according to state and management policy.

A key distinction is that DaemonSet does not use `spec.replicas` to set the Pod count. The desired number of Pods is derived from the number of eligible nodes. If a cluster has 8 Linux nodes but only 6 carry the selected label, the DaemonSet may maintain 6 Pods instead of 8.

DaemonSet Pods still go through scheduling and execution on nodes. The controller determines target nodes; the scheduler and kubelet participate in placing and running the Pods. `nodeSelector`, node affinity, and tolerations help define which nodes can run the workload.

### DaemonSet Example

The example below illustrates a node log-reading agent reading from `/var/log`:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-log-agent
spec:
  selector:
    matchLabels:
      app: node-log-agent
  template:
    metadata:
      labels:
        app: node-log-agent
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: agent
          image: example.com/platform/log-agent:1.0
          volumeMounts:
            - name: host-logs
              mountPath: /host/var/log
              readOnly: true
      volumes:
        - name: host-logs
          hostPath:
            path: /var/log
            type: Directory
```

The image in the example is a placeholder. Actual configuration must specify log directories, read permissions, resource requests/limits, agent config, and how data is forwarded to the backend. `nodeSelector` restricts the workload to Linux nodes; node affinity or tolerations can be used when more complex conditions are required.

Because DaemonSets often access node resources, apply least-privilege permissions. Mount only required directories, prefer read-only where possible, avoid `privileged` unless needed, restrict ServiceAccount/RBAC, and explicitly define which nodes are allowed to run the agent.

### When Should You Not Use DaemonSet?

- When you only need a fixed number of replicas for a business service; use Deployment.
- When you need dedicated identity and volumes per data member; use StatefulSet.
- When the job runs until completion and exits; use Job.
- When the work must start on a schedule; use CronJob.

DaemonSet fits agents or background components that must be present on each target node. It is not a general-purpose tool for running a one-off finite task across all nodes.

## 5. Distinguishing DaemonSet from Job and CronJob

The phrase "node-scoped task" can cause confusion between a continuously running agent on a node and a batch task that runs to completion. Kubernetes provides different resources for these two needs:

| Resource | Goal | Lifecycle |
| --- | --- | --- |
| `DaemonSet` | Maintain an agent on each matching node | Pod is maintained as long as the node remains in the target set |
| `Job` | Execute a finite task until desired completions are reached | Pod runs and finishes successfully or fails; Job tracks the result |
| `CronJob` | Create Jobs on a schedule | Each scheduled tick creates a new Job, governed by concurrency policy and Job history |

For example, an agent continuously monitoring CPU and logs on every node is a DaemonSet. A one-off filesystem space check on each node may require a Job design with explicit placement constraints or a dedicated batch orchestration mechanism; a DaemonSet would keep maintaining Pods after the process finishes, making it unsuitable for that finite task.

## 6. Workload Selection Flowchart

```mermaid
flowchart TD
    A[Analyze workload execution requirements] --> B{Need one Pod per matching node?}
    B -->|Yes| C[DaemonSet]
    B -->|No| D{Need stable identity or per-replica volume?}
    D -->|Yes| E[StatefulSet]
    D -->|No| F{Finite or scheduled work?}
    F -->|Yes| G[Job or CronJob]
    F -->|No| H[Deployment]
```

This diagram is a starting point. An application may consist of multiple workload types working together: a Deployment running APIs, a StatefulSet running a database, and a DaemonSet running log-collection agents. Each resource is responsible for its own lifecycle pattern.

## 7. Deep Comparison Across Scheduling, Discovery, Storage, and Lifecycle

| Aspect | Deployment | StatefulSet | DaemonSet |
| --- | --- | --- | --- |
| Pod count | Declared replica count | Declared replica count, with ordinals | One Pod per eligible node |
| Pod identity | Can change upon replacement | Stable name and ordinal; UID changes when recreated | Bound to target node; Pod can be recreated |
| Scheduling | Scheduler chooses a suitable node for each Pod | Scheduler chooses nodes, subject to volume/topology constraints | Controller identifies target nodes; Pods are placed on those nodes via scheduling mechanisms |
| Discovery | Usually uses a Service selecting Pods by label | Usually uses a headless Service for per-Pod DNS | Usually serves local node or agent needs; Service used only for specific access needs |
| Storage | Usually fetches data from external services; can use PVC if designed appropriately | Can create separate PVCs per ordinal via `volumeClaimTemplates` | Can mount node data via `hostPath` or appropriate volumes; must manage node-coupling risks |
| Scaling | Increase/decrease replicas independently | Increase/decrease ordinals; must understand impact on members and data | Pod count varies with eligible node count |
| Updates | Deployment manages rollouts via ReplicaSets | StatefulSet manages updates under ordered and status policies | DaemonSet updates Pods on target nodes per update strategy |
| Typical use cases | API, web, frontend, stateless workers | Databases, brokers, storage system members | Log agents, monitoring agents, node networking/storage agents |

All workload types depend on cluster resources. If nodes lack CPU or memory matching requests, Pods may fail to schedule. For StatefulSets, volume topology constraints can also narrow candidate nodes. For DaemonSets, mismatched node selectors or tolerations can leave some nodes without Pods.

## 8. Combining Workloads in a System

An e-commerce platform might use all three types:

1. **Deployment `catalog-api`:** runs multiple stateless API replicas. Service `catalog-api` provides a stable DNS name and distributes traffic to ready Pods.
2. **StatefulSet `catalog-db`:** runs database members with stable identities, each having its own PVC. The database handles replication, quorum, and data consistency.
3. **DaemonSet `node-observer`:** runs an agent on every matching Linux node to collect logs and metrics. The agent sends data to a centralized observability system.

```mermaid
flowchart TB
    U[Client] --> S[Service catalog-api]
    S --> D1[Deployment Pod]
    S --> D2[Deployment Pod]
    S --> D3[Deployment Pod]
    D1 --> DB[StatefulSet database]
    D2 --> DB
    D3 --> DB
    DB --> V1[(PVC db-0)]
    DB --> V2[(PVC db-1)]
    DB --> V3[(PVC db-2)]
    N1[Node A] --- A1[DaemonSet agent]
    N2[Node B] --- A2[DaemonSet agent]
    N3[Node C] --- A3[DaemonSet agent]
    A1 --> O[Monitoring / log backend]
    A2 --> O
    A3 --> O
```

This diagram outlines the relationships between workloads. In real deployments, the database may have a dedicated Service for clients and a headless Service for per-member discovery; how clients reach the primary or replicas depends on the database's design.

The key principle is not forcing a single workload type to solve every problem. Deployment manages interchangeable API replicas; StatefulSet maintains identities and claims for each data member; DaemonSet ensures agents are present on target nodes.

## 9. Management and Diagnostic Commands

Basic commands to observe each workload type:

```bash
# View workloads and Pods
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pods -A -o wide

# Inspect controller details
kubectl describe deployment <deployment-name>
kubectl describe statefulset <statefulset-name>
kubectl describe daemonset <daemonset-name>

# Check rollout status
kubectl rollout status deployment/<deployment-name>
kubectl rollout status statefulset/<statefulset-name>

# Inspect storage and discovery
kubectl get pvc,pv
kubectl get services,endpointslices -A

# Inspect nodes and scheduling events
kubectl get nodes --show-labels
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Common symptoms:

| Symptom | Where to Inspect |
| --- | --- |
| Deployment missing ready replicas | Check ReplicaSet, Pod events, readiness probe, image pull, and node resources |
| StatefulSet Pod stuck in `Pending` | Check PVC, StorageClass, volume topology, resource requests, and scheduling events |
| New StatefulSet Pod runs but fails to join data cluster | Check DNS, headless Service, peer discovery config, replication, and application logs |
| DaemonSet missing Pods on some nodes | Compare node labels, nodeSelector/affinity, taints/tolerations, OS/architecture, and node resources |
| DaemonSet agent runs but cannot read logs | Check hostPath, mount path, read permissions, SELinux/AppArmor, and agent config |
| Rollout degrades service availability | Check readiness, update strategy, replica count, Pod disruption budget, and version compatibility |

When diagnosing, distinguish between the controller having created enough Pods and the application actually being ready. `kubectl get` shows the state observed by the API server; `kubectl describe`, events, logs, endpoints, and client connectivity tests help pinpoint which step is failing.

## 10. Common Misconceptions

- **Stateful applications must always use StatefulSet:** not necessarily. StatefulSet is only needed when per-Pod identity, ordering, or stable volumes are required. An application can still store state in an external service and run on a Deployment.
- **StatefulSet guarantees data replication:** incorrect. It manages Pods and claims; the application or database must handle replication and consistency.
- **A recreated StatefulSet Pod is the same old process:** incorrect. The name and ordinal may remain the same, but the UID, container, and process are new.
- **DaemonSet has a fixed replica count:** incorrect. Pod count depends on the number of nodes matching the scheduling criteria.
- **DaemonSet is how you run a one-off command on every node:** incorrect. DaemonSet maintains Pods; finite tasks belong to Jobs or CronJobs combined with an appropriate work-distribution mechanism.
- **Pods of all three types are handled completely differently by the scheduler:** all regular Pods must be placed onto suitable nodes; the controller determines the Pod set and constraints, while the scheduler chooses placement according to conditions.
- **Using `hostPath` is a general way to persist data across all nodes:** incorrect. `hostPath` ties data to a specific node's filesystem and must be used deliberately; it does not replace PersistentVolumes for data that must survive node changes.

## Self-Check

**Scenario 1:** An API has five replicas, every replica can handle the same request types, and business data lives in a shared database. Which workload type fits? When a Pod is replaced, what must the application guarantee?

**Scenario 2:** A database requires each member to have a stable name and dedicated volume. Why doesn't a standard Deployment provide those management properties out of the box like StatefulSet?

**Scenario 3:** A cluster has 12 Linux nodes and 4 Windows nodes. An agent that only supports Linux needs to run on the matching nodes. Which workload type should be used, and what node selection condition should be declared?

**Scenario 4:** A program needs to run once every night to aggregate reports and then exit. Why is DaemonSet unsuitable?

Suggested answers:

1. Use Deployment. Pods must be interchangeable, not depend on local data from old Pods, and handle retries safely.
2. Deployment manages interchangeable Pods and does not provide ordinals or per-Pod PVCs like StatefulSet. StatefulSet supports stable identity and storage, while the database still has to manage replication and consistency itself.
3. Use DaemonSet with `nodeSelector` or node affinity to select Linux nodes (and add labels if only a subset of nodes is allowed to run it). Verify resources, taints, and tolerations on target nodes.
4. DaemonSet keeps Pods running on eligible nodes. A finite task running on a schedule fits a CronJob creating a Job per run.

When choosing a workload, ask three questions: **are the Pods interchangeable**, **does each Pod need stable identity and data**, and **must the workload be present on every matching node**. The answers help select Deployment, StatefulSet, or DaemonSet while clarifying the application's responsibilities for data and recovery.
