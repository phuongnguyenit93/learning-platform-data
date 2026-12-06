# etcd and Control Plane State Data

## Learning Objectives

After this lesson, you can:

- Explain what etcd stores, why Kubernetes needs a durable state store, and which components are permitted to communicate directly with etcd.
- Trace the journey from a declarative change via the Kubernetes API until controllers, the scheduler, and the kubelet bring the system to the desired state.
- Distinguish desired state, observed state, change history, and actual process state on nodes.
- Calculate quorum and explain the impact of losing etcd members or network connectivity on cluster operations.
- Know fundamental principles for securing, monitoring, backing up, and restoring etcd, and inspect status through safe Kubernetes interfaces.

## 1. Where does etcd sit in Kubernetes architecture?

**etcd** is a distributed, consistent, durable key-value data store. In Kubernetes, it stores the persisted state of most API objects: Deployment, Pod, Service, ConfigMap, Secret, Node, Role, RoleBinding, Lease, custom resources, etc.

Kubernetes operates on a **desired state** model: users declare what the system should have, and control plane components observe the current state and continuously make the necessary changes to converge toward the declared configuration. etcd provides durable memory for that reconciliation loop.

~~~mermaid
flowchart TB
    Client["kubectl / CI-CD / users / operators"]
    API["kube-apiserver<br/>authentication, authorization, validation, API serving"]
    ETCD[("etcd cluster<br/>durable API object data")]
    CM["kube-controller-manager<br/>reconcile"]
    SCHED["kube-scheduler<br/>node selection"]
    KUBE["kubelet on nodes<br/>execution and status reporting"]

    Client <-->|"HTTPS Kubernetes API"| API
    CM <-->|"LIST / WATCH / UPDATE"| API
    SCHED <-->|"WATCH / BIND"| API
    KUBE <-->|"WATCH / STATUS"| API
    API <-->|"configured storage communication"| ETCD
~~~

Key takeaway: **kube-apiserver is the state data access gateway for Kubernetes components**. Controllers, the scheduler, kubelets, and management applications call the Kubernetes API; normally they **do not access etcd directly**. kube-apiserver has caching layers and read-serving mechanisms, so not every API read corresponds to a direct read from etcd.

### What does etcd store and what does it not store?

| Information type | Included in Kubernetes state stored via API? | Meaning |
|---|---|---|
| Deployment: desired replica count, image, rollout strategy | Yes | Declared part in *spec*. |
| Pod: Pod definition, assigned node, conditions, and reported container status | Yes | Pod is an API object; *status* is the latest observation and may lag behind reality. |
| Service, EndpointSlice, ConfigMap, Secret | Yes | Network configuration, endpoints, and configuration data managed by Kubernetes. |
| Node, Namespace, RBAC, CRDs, and custom resources | Yes | Cluster information and policies represented as API objects. |
| Lease | Yes | Used, for example, for component coordination and leader election. |
| Application logs, Prometheus metrics, data contents inside a PersistentVolume | Not stored in etcd by default | These data belong to their respective logging/metrics/storage systems. |
| Running container processes, process memory, scheduler cache | No | Those are actual runtime state or ephemeral component state. |

Do not assume etcd stores *everything* in the cluster. etcd stores state **reflected as Kubernetes API objects**; activity outside the API, such as disk contents of a database inside a Pod, lives elsewhere.

## 2. From declarative change to converged state

Suppose a Deployment named *web* requests three Pods. An operator applies the following resource:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - containerPort: 80
~~~

The simplified processing chain is as follows:

1. The operator uses *kubectl apply* to send a request to kube-apiserver. The API server performs authentication, authorization, admission, and validation before writing the change.
2. The accepted Deployment state is persisted durably in etcd. The API server can notify watching clients via the *watch* mechanism.
3. The Deployment controller observes the Deployment and creates/updates a ReplicaSet through the API. The ReplicaSet controller creates the required Pod objects, also through the API.
4. The scheduler watches unassigned Pods, selects suitable nodes, and writes the binding decision via the API.
5. The kubelet on each chosen node receives the Pod specification, works with the container runtime to run containers, and updates Pod status via the API.
6. Controllers continue comparing *spec* against *status* and related objects. If a Pod fails or is deleted, the system attempts to recreate one to satisfy the three-replica requirement, subject to resource constraints and policies.

~~~mermaid
sequenceDiagram
    participant U as kubectl
    participant A as kube-apiserver
    participant E as etcd
    participant C as Controllers
    participant S as Scheduler
    participant K as Kubelet

    U->>A: Apply Deployment (replicas=3)
    A->>E: Persist Deployment state
    E-->>A: Write confirmed
    A-->>U: API response
    A-->>C: Watch: Deployment changed
    C->>A: Create ReplicaSet / Pods
    A->>E: Persist new objects
    A-->>S: Watch: Unassigned Pods
    S->>A: Bind Pod to node
    A-->>K: Watch: Pod assigned
    K->>K: Start container
    K->>A: Update Pod status
    A->>E: Persist reported status
~~~

**Distinguishing *spec* and *status*:**

- *spec* describes the state desired by a user or controller, e.g., *spec.replicas = 3*.
- *status* describes the state observed and reported by components, e.g., *status.readyReplicas = 2*.
- Actual state on a node may have changed while *status* has not yet updated due to network latency, API errors, or sync cadence.

If three Pods are requested but only two Pods are Ready, etcd may still store the desired configuration of three and the latest reported status of two. etcd **does not create Pods itself**; controllers and the kubelet execute the orchestration process.

## 3. How does etcd ensure consistency?

An etcd cluster consists of multiple **members**. etcd uses the **Raft** consensus algorithm to elect a leader and replicate changes across members. An entry is considered committed only once approved by a majority of cluster members (*quorum*). This mechanism prevents committed entries from diverging into two valid conflicting histories during network partitions.

Quorum formula for a cluster of *N* members:

\[
\mathrm{quorum} = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

| Member count | Write quorum | Members that can be lost while retaining quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Therefore, **3 or 5 members** are typically chosen to balance fault tolerance against operational overhead. Increasing from 3 to 4 members does not increase the number of simultaneous failures the cluster can tolerate; adding members also increases consensus overhead. Each member typically has its own data directory and should be placed across appropriate failure domains so they do not all lose power or connectivity together.

Example with a three-member cluster A, B, C:

- A loses connectivity, while B and C can still communicate: two members form a quorum; the cluster continues accepting writes once a leader is present.
- A can reach B, while C is isolated: group A+B retains quorum, while C cannot accept writes on its own.
- Only A remains active: no quorum; requests needing consistent state reads/writes may fail or hang waiting. Running Pods on nodes **do not immediately stop**, but creating, updating, and scheduling workloads will be impacted.

Losing the leader can trigger a new leader election and cause a brief disruption. When multiple kube-apiserver instances share one etcd cluster, scaling up the number of API servers **does not replace** the requirement to maintain etcd quorum.

### Watch, revision, and compaction

etcd maintains revisions to track changes and enable watching key-value events. Kubernetes builds **LIST/WATCH** operations on top of the control plane's storage layer so clients can synchronize data efficiently.

- The API returns *metadata.resourceVersion* for objects/lists, used to coordinate LIST and WATCH. In Kubernetes applications, treat *resourceVersion* as an **opaque value** per the Kubernetes API contract; do not add, subtract, or infer ordering across different resource types.
- Controllers typically LIST initial state, then WATCH changes. If the history needed for watching has been compacted (*compaction*) and the API reports the resource version is too old, the client must re-LIST and establish a new WATCH as recommended by client libraries.
- etcd compaction removes historical revisions no longer needed for older queries; *defragmentation* is a separate operation used to reclaim database file space after data has been removed. Both require proper operational policies.

Do not build application logic around internal etcd key paths (such as historical keys under the */registry/* prefix) or the binary encoding of objects. Those are internal storage details, not a stable public Kubernetes interface.

## 4. Deploying etcd in a high-availability control plane

Kubernetes can use different layouts:

| Model | Layout | Considerations |
|---|---|---|
| **Stacked etcd** | etcd runs on the same control-plane machines; common with clusters deployed via kubeadm. | Compact and requires fewer machines, but losing one machine simultaneously loses an API server and an etcd member. |
| **External etcd** | The etcd cluster runs on machines/VMs separated from control-plane nodes. | Better separation of failure domains and resources; requires managing additional networking, TLS, backups, and etcd lifecycle. |
| **Managed control plane** | The provider manages the API server and backing state store. | The Kubernetes API remains the interface; visibility into members, snapshots, and restores depends on the service. |

The number of kube-apiserver replicas, the number of etcd members, and the number of worker nodes serve **different purposes**. A cluster with three kube-apiserver instances does not necessarily have three etcd members, and adding more workers does not help etcd maintain quorum.

In kubeadm, etcd can run as static Pods on control-plane nodes; do not generalize this pattern to every Kubernetes distribution.

## 5. Security: etcd holds sensitive data

etcd can hold Secrets and system configuration data, so anyone with direct access to etcd data could bypass controls enforced at the Kubernetes API.

1. **Restrict network access.** Only authorized components should communicate with the etcd client port (commonly TCP 2379) and peer communication port (commonly TCP 2380). Ports may differ if reconfigured; never expose them to the Internet.
2. **Protect connections and identity.** Use TLS, typically mutual TLS (mTLS) for clients and peers; manage certificates and private keys under least-privilege principles.
3. **Distinguish the two authorization layers.** Kubernetes RBAC applies when calling kube-apiserver; it **does not** automatically control users accessing etcd directly. etcd needs its own protections.
4. **Encrypt data at rest.** Do not assume Secrets are automatically encrypted in etcd: verify the API server/provider's **encryption at rest** policy. In self-managed clusters, EncryptionConfiguration can be configured with an appropriate encryption provider; also protect encryption keys, disks, and backups.
5. **Control backups.** Snapshots contain sensitive state data; encrypt them, restrict access, keep copies in an independent location, and test restorability.

**Never directly modify Kubernetes keys in etcd** using raw write commands. Doing so can break API invariants, bypass admission/RBAC, and create inconsistent state for controllers. Manage Kubernetes resources through kube-apiserver.

## 6. Backups, restoration, and safe operations

Temporary loss of quorum is different from **permanent loss of state data**. Quorum preserves consistency and availability while a majority of members remain; **quorum does not replace backups** in case of accidental deletion, mass corruption, ransomware, or point-in-time recovery.

### Typical backup workflow

1. Identify the deployment model and certificate paths from the actual cluster documentation. Ensure appropriate permissions while minimizing distribution of private keys.
2. Take a consistent snapshot via the etcd maintenance API, e.g., *etcdctl snapshot save* with valid client certificates. Endpoints, certificates, and output locations vary by system.
3. Verify snapshot metadata and usability with the tool matching your etcd version (e.g., *etcdutl snapshot status* on supported versions).
4. Store snapshots in a separate location, encrypt them, and rehearse restoration in an isolated environment. Record snapshot timestamps, etcd/Kubernetes versions, and control plane rebuild procedures.

Illustrative example for an environment with tools and certificates already provisioned (replace paths to match real configuration; do not run verbatim in production):

~~~bash
# Consistent snapshot from a live etcd endpoint
etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/path/to/ca.crt \
  --cert=/path/to/client.crt \
  --key=/path/to/client.key \
  snapshot save snapshot.db

# Verify snapshot with etcdutl if supported by your version
etcdutl snapshot status snapshot.db --write-out=table
~~~

Arbitrarily copying the etcd data directory while the server is running is **not equivalent** to a consistent snapshot. Disaster recovery restoration is an operation capable of replacing entire cluster state; it typically requires stopping or isolating related processes, restoring the snapshot into appropriate data directories, re-establishing member/cluster configuration, handling revisions, and starting the control plane according to your distribution's runbook. **Do not restore directly onto a live cluster just to test commands.**

### Which signals should be monitored?

| Signal | Why it matters | What to check |
|---|---|---|
| Quorum status and leader election frequency | Losing quorum blocks state updates; frequent elections cause instability. | Member health, etcd logs, network issues between members. |
| Storage fsync/commit latency | etcd is sensitive to disk write latency; slow disks increase API response time. | etcd metrics, disk I/O latency, and capacity. |
| Database size, backend quota, *NOSPACE* alarms | Exhausting quota can block writes even if node disk still has OS space. | etcd metrics/alarms, controlled compaction and defragmentation policies. |
| kube-apiserver latency and errors to etcd | Measures direct impact on Kubernetes API requests. | API server logs, metrics, and connectivity/TLS checks. |
| Snapshot age and restore drill results | Untested backups do not prove recoverability. | Snapshot history, checksums, restore tests in isolated environments. |

Defragmentation can consume significant resources and temporarily block processing on the target member; perform it according to your etcd version's guidance, typically one member at a time within an appropriate maintenance window.

## 7. Recognizing etcd-related incidents

**Symptoms alone are not enough to conclude root cause.** *kubectl* errors can stem from authentication, kube-apiserver, network paths, DNS, RBAC, admission webhooks, or etcd. Prefer correlating evidence across multiple layers.

| Symptom | Potential relation to etcd | Approach |
|---|---|---|
| API reads/writes slow or timing out across many resources | etcd overloaded, disconnected, leader changing, or lacking quorum. | Check API server readiness/logs; correlate etcd metrics, logs, and member health. |
| Existing Pods keep running, but Deployments cannot be created/edited | Control plane may be unable to write new state. | Check API server, quorum, and storage access errors; avoid deleting running Pods "to test." |
| API server reports storage errors or out-of-space | Backend quota, disk full, TLS, or etcd endpoint issues. | Check disk space, *NOSPACE* alarms, certificates, and relevant logs. |
| One controller stops receiving new changes | WATCH desynchronization, API connection error, or expired resourceVersion; not necessarily etcd corruption. | Check controller, LIST/WATCH retries, API errors, and target resources. |
| A node reports NotReady | Could be kubelet or node network; insufficient evidence to blame etcd. | Check Node conditions, kubelet, node network, and control plane status. |

On clusters allowing access to kube-apiserver health endpoints, you can start with:

~~~bash
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez?verbose'
~~~

In *readyz* output, health checks often help isolate storage-dependency errors (such as *etcd*). Output depends on version, configuration, and permissions; a single failing command does not by itself prove etcd is broken.

On kubeadm clusters with stacked etcd, mirror Pods can be observed if the API is still serving:

~~~bash
kubectl -n kube-system get pods -l component=etcd -o wide
~~~

This command **does not apply to every cluster**: external etcd and managed control planes may not show etcd Pods in the *kube-system* namespace. When the Kubernetes API loses connectivity completely, use the control plane/etcd administrative access path provided by your operations team.

## 8. Hands-on: observing state data through the Kubernetes API

**Prerequisites:** a practice cluster (such as kind or minikube), connected *kubectl* configuration, and permissions to create/delete namespaces and Deployments. This lab **does not require** direct access to etcd.

### Step 1 — Create resources with desired state

~~~bash
kubectl create namespace etcd-lab
kubectl -n etcd-lab create deployment web --image=nginx:stable --replicas=3
kubectl -n etcd-lab get deployment web
~~~

In the output of the last command, observe the *READY* column and when Pods start up. If the image cannot be pulled or nodes lack resources, the Deployment may not reach 3/3; that discrepancy is useful data for analyzing state.

### Step 2 — Distinguish spec, status, and resourceVersion

~~~bash
kubectl -n etcd-lab get deployment web -o yaml
kubectl -n etcd-lab get replicaset
kubectl -n etcd-lab get pods -o wide
~~~

In the Deployment YAML, locate:

- *spec.replicas*: requested replica count.
- *status.replicas*, *status.readyReplicas*, *status.availableReplicas*: figures recorded by controllers. A *status* field may not appear yet if it has no value.
- *metadata.resourceVersion*: resource version provided by the API to coordinate updates/watches; do not infer timestamps or rollout counts from this value.

Compare those fields against the count of Ready Pods in the list. This is how you observe **state persisted via the API** rather than guessing from running container counts.

### Step 3 — Change desired state and watch controller convergence

In the first terminal:

~~~bash
kubectl -n etcd-lab get deployment web --watch
~~~

In the second terminal:

~~~bash
kubectl -n etcd-lab scale deployment/web --replicas=5
kubectl -n etcd-lab rollout status deployment/web
kubectl -n etcd-lab get deployment web -o yaml
~~~

Result explanation: the *scale* operation modifies *spec.replicas* through kube-apiserver; controllers react to the change, create additional Pods, and update *status*. Watch lets you see intermediate states. Every phase can take time, and if resources are insufficient, it may not reach 5/5.

### Step 4 — Clean up the lab environment

Stop the *--watch* command with Ctrl+C, then:

~~~bash
kubectl delete namespace etcd-lab
~~~

Only delete the practice namespace you just created; this command also deletes resources inside that namespace. Double-check with *kubectl get namespace etcd-lab* if needed.

## 9. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "etcd controls running Pods." | etcd stores state; controllers, the scheduler, kubelet, and the runtime perform orchestration. |
| "Every kubectl get reads directly from etcd." | Access goes through kube-apiserver; the API server may use caches and appropriate consistent-read mechanisms. |
| "Having multiple API servers means data is safe." | API server availability and etcd quorum/backups are two separate concerns. |
| "Three members tolerate losing three machines." | A three-member cluster requires a quorum of two, so it only tolerates one member losing connectivity or failing simultaneously. |
| "status = absolute real-time truth at query time." | Status is reported and persisted observations, which can lag behind nodes. |
| "Secrets are inherently safe because Kubernetes has RBAC." | RBAC protects the Kubernetes API path; you must still secure etcd, encryption at rest, and backups. |
| "With quorum, snapshots aren't needed." | Quorum addresses consistency/availability under certain failures; snapshots provide data recovery after data loss or accidental deletion. |

## 10. Self-check questions

1. Why should a Kubernetes controller use LIST/WATCH via kube-apiserver instead of opening a direct connection to etcd?
2. How many reachable members does a five-member etcd cluster need for writes to succeed? Why does losing three members impair the control plane even though existing Pods may keep running?
3. A Deployment declares five replicas, yet only three Pods are Ready. Which field expresses the desired count, which expresses the observed status, and who drives closing the gap?
4. Why should *resourceVersion* never be interpreted as a clock timestamp or used in arithmetic calculations?
5. If a cluster must be restored after accidental deletion of etcd data, why must backups be restore-tested in an isolated environment before an incident occurs?

**Remember:** etcd is the storage foundation for Kubernetes API state, kube-apiserver is the official communication layer, and reconciliation is the process that moves reality toward desired state. Understanding these three roles helps you deploy, update, observe, and troubleshoot Kubernetes more safely.
