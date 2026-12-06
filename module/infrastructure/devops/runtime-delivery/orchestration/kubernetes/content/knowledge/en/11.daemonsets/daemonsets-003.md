# Applications for Log Collection, Monitoring, or Networking and Storage Support

In Kubernetes, many applications need to run **a group of Pods to serve users**, but there are also components that must run **on each eligible node**: collecting container logs on the node, exporting OS metrics, setting up the network dataplane, or assisting kubelet in mounting volumes. These per-node tasks are classic use cases for **DaemonSet**.

A DaemonSet ensures that on every **eligible node**, there is a Pod it manages according to the declared Pod template. When a new node joins the cluster and meets the criteria, the controller automatically creates a corresponding Pod; when a node is removed, the associated Pod no longer needs to be maintained on that node. This differs from a Deployment: a Deployment targets **a total number of replicas**, without a default goal of “one replica per node”.

In the **DaemonSet** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, this lesson connects Pod orchestration with networking, storage, scheduling, RBAC, monitoring, and cluster troubleshooting. The goal is not just knowing the command to create a DaemonSet, but understanding **why DaemonSet is chosen, what permissions are required, and how to operate it without compromising node safety**.

After this lesson, you can:

- Explain how DaemonSet runs Pods on eligible nodes and distinguish it from Deployment, StatefulSet, and Job.
- Identify **log collector/agent**, **node monitoring exporter**, **CNI/network node agent**, and **CSI storage node plugin** patterns.
- Understand the meaning of `nodeSelector`, node affinity, taints/tolerations, CPU/RAM resources, host access permissions, and update configurations.
- Deploy a demo DaemonSet **without hostPath, privileged mode, or cluster-admin rights** to observe one Pod per node.
- Check `DESIRED`, `CURRENT`, `READY`, `AVAILABLE`, Events, logs, rollouts, and why a Pod does not run on an expected node.
- Evaluate when an infrastructure component needs a DaemonSet versus a centralized model or another workload controller.

## 1. Why Is DaemonSet Suitable for Per-Node Components?

Suppose a cluster has four worker nodes, each generating logs from running containers. If you deploy **a single log collector** as a Deployment, that collector sits on one arbitrary node; reading log files from the other three nodes would require remote access or complex filesystem sharing. In contrast, a DaemonSet log agent runs close to where logs are produced, reads logs locally, and ships them to a centralized backend.

```mermaid
flowchart TB
    DS["DaemonSet: node-agent"] --> C["DaemonSet controller"]
    C --> N1["Node worker-a"]
    C --> N2["Node worker-b"]
    C --> N3["Node worker-c"]
    N1 --> P1["Pod agent-a"]
    N2 --> P2["Pod agent-b"]
    N3 --> P3["Pod agent-c"]
    P1 --> BACKEND["Centralized logs/metrics backend"]
    P2 --> BACKEND
    P3 --> BACKEND
```

In the diagram, the controller creates Pods through the Kubernetes API rather than running them directly on nodes. The scheduler and kubelet handle the remaining steps. **There is no guarantee every node in the cluster is selected**: only nodes satisfying selection criteria, taints/tolerations, schedulability, and policies.

### 1.1. Choosing the Right Controller

| Need | Typically Suitable Controller | Reason |
| --- | --- | --- |
| API application with 3–10 replicas running on suitable nodes | `Deployment` | Replica count is the main target; scheduler picks nodes |
| Each Linux node has a task reading host logs | `DaemonSet` | Pod count varies with the number of eligible nodes |
| Each node needs a node resource observation agent | `DaemonSet` | Needs node coverage and local data access |
| Each node must have a compatible CNI/CSI plugin | Vendor/add-on managed DaemonSet, commonly used | Initializes node functions and coordinates with kubelet/network runtime |
| Centralized log/metrics system receiving data from agents | `Deployment` or `StatefulSet` depending on architecture | Backend does not necessarily require one Pod per node |
| One-off task to initialize/migrate data | `Job` | Needs completion rather than continuous presence per node |
| Database needing stable identity and storage | `StatefulSet` | Does not use node count as database replica count |

A DaemonSet has `spec.template` and Pod containers like other workloads, but **does not use `spec.replicas` to request a fixed Pod count**. The target count depends on the set of eligible nodes when the controller reconciles.

### 1.2. “Per-Node” DaemonSet Does Not Strictly Mean One Pod Always Running

At any point in time, you may observe:

- A newly registered node whose DaemonSet Pod has not yet been scheduled or finished pulling its image.
- A node failing `nodeSelector`/affinity, having an untolerated taint, or lacking resources.
- A Pod being replaced during a rolling update, causing a temporary gap between desired and ready counts.
- A disconnected or overloaded node preventing kubelet from creating containers.
- A “misscheduled” Pod sitting on a node no longer considered eligible by the DaemonSet after label/taint changes.

Therefore, inspect the status fields instead of saying “a DaemonSet is guaranteed to always have exactly one Pod running on every node”.

## 2. How DaemonSet Identifies Nodes and Creates Pods

A DaemonSet consists of:

```text
DaemonSet
├── metadata.name / metadata.namespace
├── spec.selector                  ← Pods managed by the DaemonSet
├── spec.template.metadata.labels  ← must match selector
├── spec.template.spec             ← containers, volumes, service account,
│                                    nodeSelector, affinity, tolerations...
└── spec.updateStrategy            ← how Pods are replaced when template changes
```

The Kubernetes DaemonSet controller watches nodes and determines which nodes **should have a Pod**. In modern behavior, the controller creates a Pod constrained to the target node via appropriate node affinity, then the scheduler checks feasibility and binds the Pod. Kubelet on the node runs the container.

### 2.1. Selecting Nodes by Label

Example running only on Linux nodes:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
```

`nodeSelector` is an **AND** condition across listed keys. If a node lacks the label or has a different value, it does not qualify. Inspect actual labels:

```bash
kubectl get nodes -L kubernetes.io/os
kubectl get nodes --show-labels
```

On clusters with Linux/Windows or distinct node pools, selecting OS/pool helps avoid running incompatible agents. For an admin-labeled node pool:

```yaml
nodeSelector:
  kubernetes.io/os: linux
  workload.example.com/node-agent: "enabled"
```

This is an **illustrative label**: the DaemonSet will not run on any node if `workload.example.com/node-agent` has not been created properly in the cluster. Do not label system nodes yourself without authorization and change procedures.

### 2.2. Node Affinity for Flexible Conditions

If you need to select multiple node groups, use `nodeAffinity`:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/os
              operator: In
              values: ["linux"]
```

This is a **Pod spec fragment**, not a standalone manifest. `requiredDuringSchedulingIgnoredDuringExecution` is a scheduling-time constraint; if a node's labels change after a Pod is already running, kubelet does not necessarily evict the Pod immediately solely for no longer matching old scheduling rules. The DaemonSet controller can adjust Pods to reflect the desired node set.

Do not manually hardcode `spec.nodeName` for DaemonSet Pods in the template. Let the controller and scheduler perform node binding properly; manually controlling `nodeName` defeats the per-node semantics of DaemonSet.

### 2.3. Taints and Tolerations

Nodes can carry **taints** requiring Pods to have matching **tolerations** to be scheduled. This is common on control-plane nodes, dedicated nodes, and nodes in special health states.

Example of an **illustrative** toleration accepting `dedicated=observability:NoSchedule`:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: observability
    effect: NoSchedule
```

A toleration **allows** a Pod past a taint barrier, but **does not force** the scheduler to pick that node. To run only on dedicated nodes, you generally need an accompanying `nodeSelector`/affinity.

Kubernetes automatically adds **several special tolerations** to DaemonSet-managed Pods to handle node states, such as not-ready/unreachable conditions or resource pressure per DaemonSet rules. However, do not infer that DaemonSets automatically tolerate **every** organization-defined taint. For control-plane or business taints, check actual manifests and cluster policies.

**Warning:** overly broad tolerations, such as `operator: Exists` for all taints, can allow Pods onto sensitive nodes or place load on the control plane. Grant tolerations only when the agent truly needs them and an administrator approves.

### 2.4. Requests/Limits Still Matter

Suppose a log agent uses `requests.cpu: 100m` and `requests.memory: 100Mi`. A cluster with 100 eligible nodes will need a total budget of about **10 vCPU requests and 10,000 MiB memory requests**, excluding overhead. This is a **logical multiplication from illustrative numbers**, not real-world usage.

A small per-Pod request becomes a large cost when multiplied across nodes. When a DaemonSet updates, surge or restarts can also create load spikes. Check QoS, quotas, priority, scheduler, and node counts before rolling out an agent widely.

## 3. Application 1: Collecting Container and Node Logs

### 3.1. Why Do Log Collectors Typically Run as DaemonSets?

In many Linux Kubernetes setups, kubelet and the container runtime write container stdout/stderr logs to files on the node. Common paths include:

- `/var/log/pods/...`: where logs are stored per Pod/container in many distributions.
- `/var/log/containers/...`: convenient paths/symlinks for finding container logs by namespace, Pod, and container.
- Journal or other system logs may require separate reading methods depending on OS/runtime/distribution.

A log agent may need to read these sources **locally on each node**, parse the CRI format, attach Kubernetes metadata, filter sensitive data, and ship them to a storage/analytics backend.

```mermaid
flowchart LR
    subgraph NODE["Each eligible node"]
      APP["Application Pod stdout/stderr"] --> CRI["Container runtime + kubelet"]
      CRI --> FILE["Container / node log files"]
      FILE --> AGENT["Log collector Pod (DaemonSet)"]
    end
    AGENT --> QUEUE["Buffer / retry / backpressure"]
    QUEUE --> STORE["Centralized logs backend"]
    STORE --> OBS["Search, alert, audit, troubleshooting"]
```

Common agent implementations may use **Fluent Bit**, **Vector**, **OpenTelemetry Collector** (in an appropriate mode), or observability vendor components. The choice depends on destination systems, protocols, log standards, buffer management, and network-outage handling.

**Not all log sources live under `/var/log/containers`.** Applications may write files to other volumes, Windows nodes have different paths/formats, and some system components log to journald or custom sources. Verify node OS/runtime and actual collection strategy.

### 3.2. Granting Host Log Read Access

A collector reading host files typically mounts a node directory via `hostPath`. This example **illustrates only a partial Pod spec**, not a deployment-ready DaemonSet:

```yaml
spec:
  containers:
    - name: log-agent
      image: registry.example.com/observability/log-agent:1.0.0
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

The image above is a **placeholder**. A real agent must be configured to read the mounted path, follow symlinks, decode logs, persist read offsets, and export logs to its destination. `readOnly: true` reduces the risk of accidentally writing to the host log directory, but **does not eliminate the risk of reading sensitive data** or information leakage from the node.

Security considerations:

- `hostPath` exposes part of the node filesystem; many clusters enforce Pod Security Admission or policies blocking this mount type.
- The container user must have **permission to read** host files; do not default to `privileged: true`. Use the lowest privilege level actually required.
- If the agent enriches metadata by calling the Kubernetes API, it usually needs a ServiceAccount and `get/list/watch` RBAC for only the resources it uses. Cluster-wide Pod read access can be sensitive; evaluate and scope it.
- Logs may contain tokens, emails, user IPs, or business data. Design masking, retention, access control, TLS encryption, and auditing for the pipeline.
- Log rotation, truncated files, and backend outages require persistent offset/buffer handling to avoid losing or duplicating logs.

### 3.3. Operational Metrics for a Log Agent

| Metric | Meaning |
| --- | --- |
| Nodes with Ready agent / eligible nodes | Are any areas missing log collection? |
| Input records/bytes per second | Log volume arriving at the agent |
| Output success/retry/drop | Is the backend receiving data steadily or dropping records? |
| Buffer size, backlog, queue lag | Is there congestion from downstream or slow disk? |
| Agent CPU/memory, restartCount | Is the agent getting OOMKilled or restarting repeatedly? |
| Latency from log generation to backend visibility | Observability pipeline quality |
| Missing metadata / parse error rate | Did CRI/app format change after an upgrade? |

A Ready log agent Pod only proves its probe succeeds as configured; **it does not guarantee 100% of logs reach the backend**. Monitor input throughput, output throughput, and retries as well.

## 4. Application 2: Monitoring Nodes and System Resources

### 4.1. Node Exporter or Node Monitoring Agent

Metrics such as CPU, RAM, filesystem, disk I/O, network interfaces, or kernel pressure are tightly coupled to the **node**. Thus, one agent/exporter per node is a natural fit.

For example, **Prometheus Node Exporter** is commonly deployed as a DaemonSet in many systems. The agent may need to read `/proc`, `/sys`, or the node filesystem via appropriate mounts and permissions, then expose metrics over HTTP for Prometheus to scrape. A separate GPU or hardware exporter can likewise run on matching nodes/pools.

```text
Node A: exporter ─┐
Node B: exporter ─┼──> Prometheus/metrics backend ──> Dashboards + alerts
Node C: exporter ─┘
```

DaemonSet handles **having the exporter present on the nodes to observe**; scraping, metric storage, dashboards, and alerting are usually handled by another monitoring system. If the exporter cannot access the node interfaces it needs, the Pod may still be Running while metrics are incomplete.

### 4.2. Distinguishing Observability Components

| Component | Common Deployment Model | Primary Data |
| --- | --- | --- |
| Node exporter / host metric agent | DaemonSet | Per-node CPU/RAM/disk/network |
| Per-node log collector | DaemonSet | Log files on nodes, Pod stdout/stderr |
| OpenTelemetry Collector | DaemonSet, Deployment, or hybrid | Telemetry from nodes, Pods, apps depending on receivers/pipelines |
| `kube-state-metrics` | Usually Deployment | Kubernetes resource states from the API server |
| Prometheus server / remote write gateway | Usually StatefulSet/Deployment depending on platform | Metric collection, storage, querying, or forwarding |
| Metrics Server | Usually Deployment | Resource metrics serving `kubectl top` and related APIs |

Do not confuse **node metrics** with **API object state**. To know the cluster-wide Pending Pod ratio, a system reading the Kubernetes API such as `kube-state-metrics` is appropriate; you do not need one Pod reading the same API data on every node.

### 4.3. Scrape and Network Planning

A node exporter may listen on its own port. If `hostNetwork: true` is used, the Pod shares the node's network namespace and risks port conflicts with host processes; if unnecessary, consider regular Pod networking with Service discovery.

Exposing metric ports requires controlling **who can access them**. Metrics can reveal hostnames, filesystems, interfaces, kernel versions, or topology. Use network policies, TLS/auth, or restrict scrape paths according to the exporter and platform capabilities.

## 5. Application 3: Supporting Networking on Each Node

### 5.1. CNI Node Agent and Dataplane

Container Network Interface (CNI) is the integration standard/framework enabling runtimes to set up Pod networking. Many Kubernetes networking solutions deploy a **DaemonSet node agent** to:

- Set up or maintain dataplane/routing/overlay components on each node.
- Coordinate interfaces, IP addresses, policies, eBPF/iptables, or packet paths depending on the product.
- Report metrics/status and handle network configuration used by Pods on that node.

Many CNIs require host privileges or special mounts and must start early so Pod networking functions. Exact installation details **depend on the CNI**: not all CNIs share the same DaemonSets, mounts, capabilities, or upgrade procedures.

### 5.2. Other Easily Confused Components

- `kube-proxy` is **often** deployed as a DaemonSet on some clusters; however, some dataplanes replace `kube-proxy` and do not need this Pod. Do not conclude a cluster is broken just because `kube-proxy` is absent.
- `CoreDNS` typically runs as a Deployment/ReplicaSet to provide cluster DNS, **not by default** one replica per node.
- Ingress/Gateway data planes may run as Deployments, DaemonSets, or provider-managed components depending on design; distinguish **traffic ingress nodes** from **node network plugins**.
- NetworkPolicy is a **policy declaration resource**; enforcement depends on the CNI/dataplane—creating a NetworkPolicy does not spin up a new DaemonSet.

**Operational warning:** Never delete, scale, swap images on, or edit tolerations of CNI/`kube-proxy` DaemonSets on a production cluster to “test a lab”. Mistakes can prevent new Pods from receiving networking or break connectivity across multiple nodes, complicating even recovery tools.

## 6. Application 4: Supporting Storage on Each Node

### 6.1. CSI Node Plugin and CSI Controller

Container Storage Interface (CSI) is the mechanism integrating storage drivers with Kubernetes. Many CSI drivers split into:

1. **Node plugin**: runs on every node needing volumes, typically as a **DaemonSet**; coordinates with kubelet to stage/mount/unmount volumes on the node.
2. **Controller plugin**: runs centrally, typically as a **Deployment** with appropriate sidecars; handles operations such as provisioning, attach/detach, or snapshots depending on driver capabilities.

```mermaid
flowchart LR
    PVC["PVC in namespace"] --> PV["Cluster-scoped PV"]
    PV --> CSI["CSI controller components"]
    CSI --> STORAGE["Storage backend"]
    POD["Application Pod"] --> K["Kubelet on node"]
    K --> NODE["CSI node plugin (DaemonSet Pod on node)"]
    NODE --> STORAGE
```

The diagram illustrates roles; APIs and attach/mount sequences depend on the driver, volume type, and plugin sidecars. Not every CSI driver has a controller plugin with identical capabilities.

### 6.2. Why Does the Plugin Need to Run per Node?

Kubelet on a node needs a local endpoint or corresponding mechanism to communicate with the driver when a Pod using a PVC is scheduled to that node. DaemonSet deploys the plugin on nodes within the driver's supported scope.

Some CSI node plugins may require:

- Mounting sockets and kubelet directories (for example under `/var/lib/kubelet`) or driver installation paths on the node.
- Running with elevated host privileges/capabilities to perform filesystem mounts or device operations.
- Tolerations/affinity for the right node pools, and tight coordination with the scheduler, topology/zones, and storage backend.
- Ordered upgrade procedures so active volume-mounted Pods are not disrupted.

There is no universal “safe copy-paste” CSI node plugin manifest for all drivers. Use the storage provider's official installation method and check kubelet/driver version compatibility release notes.

### 6.3. Connection to Storage Errors

If an application Pod is stuck in `ContainerCreating` or Events show messages like `MountVolume.SetUp failed`, one possibility is an unavailable CSI node plugin or storage backend. However, it can also stem from an unbound PVC, permissions, node/zone topology, access modes, or backend errors.

Investigate in order:

```bash
# Example commands; substitute real namespaces and resources
kubectl get pvc -A
kubectl get pv
kubectl get storageclasses
kubectl get csidrivers
kubectl get csinodes

# List real DaemonSets per your access rights
kubectl get daemonsets -A
```

Seeing `csidrivers`/`csinodes` does not prove a specific volume mounts successfully. Inspect Pod/PVC Events and logs of the relevant CSI components. Do not restart a storage DaemonSet broadly without understanding the impact.

## 7. Security: Infrastructure DaemonSets Hold Sensitive Privileges

Pods managing networking, storage, or log collection can touch data from many workloads, the host filesystem, or the Kubernetes API. **DaemonSets do not have high privileges by default**; rather, agent requirements tempt operators into granting overly broad privileges.

| Configuration | When It May Be Needed | Risk If Applied Indiscriminately |
| --- | --- | --- |
| `hostPath` | Reading node logs, mounting driver devices/sockets | Exposes node filesystem or affects host data |
| `privileged: true` | Required by some CNI/CSI kernel/device operations | Breaks container isolation boundaries, expands blast radius |
| `hostNetwork: true` | Some node agents need direct host network namespace access | Port conflicts, expanded host network exposure |
| `hostPID: true` | Some host process inspection/monitoring tools | Sees host processes and other Pods' processes |
| `ServiceAccount` + `ClusterRole` | Enriching log metadata or managing resources via API | API permissions may span the whole cluster; risk of data exposure |
| Broad `tolerations` | System agents needing to run on special nodes too | Bypasses node partitioning, impacts control plane |
| `readOnlyRootFilesystem`, dropped capabilities, seccomp | Agents not needing writes or high capabilities | Increases security, but must match agent behavior |

### 7.1. Principles for Reducing Privileges

1. Identify **the exact data sources/tasks** the agent needs: log files, host metrics, or Kubernetes API.
2. Mount **only the necessary directories**, preferring `readOnly: true`; never mount all of host `/` for convenience.
3. If writing buffers/checkpoints is needed, use a dedicated volume with proper permissions rather than granting write access to host logs.
4. Use a dedicated ServiceAccount, setting `automountServiceAccountToken: false` when the agent does not call the Kubernetes API; if API access is required, grant least-privilege RBAC.
5. Prefer non-root, drop capabilities, use `RuntimeDefault` seccomp, and disallow privilege escalation where the image/driver supports it. For CSI/CNI requiring elevated privileges, document the rationale and scope policies to the right namespace.
6. Restrict egress to authorized backends, use TLS/mTLS, manage Secrets securely; avoid printing tokens to logs.
7. Check Pod Security Admission, admission policies, and allowed scopes before enabling host access; do not disable cluster policies just to run a test agent.

### 7.2. Governing System DaemonSets

Most critical networking and storage components live in system namespaces like `kube-system` or dedicated add-on namespaces. Do not treat them as a playground. One faulty rollout can affect **every node**, not just one application.

When upgrading CNI/CSI, check the compatibility matrix, node types, update policies, resilience, health metrics, and vendor rollback procedures. Deploy to a test/canary node pool if tooling supports it, rather than changing the entire cluster simultaneously without risk mitigation.

## 8. Updating DaemonSets and Keeping Services Stable

Changing a DaemonSet's `spec.template`—such as image, env, resource requests, or volume mounts—can create a new revision and cause Pods across nodes to update.

### 8.1. `RollingUpdate` and `OnDelete`

| `spec.updateStrategy.type` | Behavior | Key Notes |
| --- | --- | --- |
| `RollingUpdate` | Controller replaces Pods across nodes sequentially within an update budget | Monitor `maxUnavailable`, Ready states, and per-node impact |
| `OnDelete` | Old Pods are not replaced automatically on template change; new Pods using the new template appear when old Pods are deleted/replaced | Requires a clear Pod-replacement procedure; mixed versions may coexist for a time |

Simple `RollingUpdate` configuration example:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
```

`maxUnavailable: 1` limits the number of DaemonSet Pods unavailable due to the update per controller conditions, aiming to disrupt only one eligible node at a step. For infrastructure agents, this lowers the risk of widespread broken updates. However, nodes can still fail independently, Pods can be evicted, or capacity can run short; the limit **does not guarantee that only one Pod across the entire cluster is ever broken at once**.

Some Kubernetes versions support `maxSurge` for DaemonSet RollingUpdate to create a new Pod before stopping the old Pod under permitted conditions. Yet running two instances simultaneously on one node can cause **conflicts over host ports, sockets, devices, or locks** and duplicate collection. Do not enable surge for CNI/CSI/log collectors without proving compatibility; check your cluster schema and vendor documentation.

### 8.2. Resource Control and Recovery

- Calculate total requests/limits by **eligible node count**, including when the autoscaler adds new nodes.
- Network/storage agents may be dependencies for application Pods to start; agent failures can trigger scheduling/runtime errors across many workloads.
- DaemonSets usually maintain long-lived Pods on nodes; overly sensitive liveness probes causing frequent restarts can lead to dropped logs or flapping dataplanes.
- `OnDelete` does not mean workloads cannot restart: kubelet can still restart containers if processes crash and `restartPolicy` allows.

Monitoring commands:

```bash
kubectl -n node-agent-lab rollout status daemonset/node-heartbeat --timeout=180s
kubectl -n node-agent-lab rollout history daemonset/node-heartbeat
kubectl -n node-agent-lab describe daemonset node-heartbeat
```

These commands apply after creating the lab DaemonSet in the next section; do not run them verbatim on production system DaemonSets.

## 9. Safe DaemonSet Practice: One Heartbeat Pod per Node

The lab goal is **observing the per-node mechanism without touching host files, networking, or storage**. Instead of running a real agent, the Pod periodically logs the node name and Pod name. This lets you inspect the DaemonSet controller, selection, target replica counts, rollouts, and log collection from Pods.

**Prerequisites:** a learning cluster with `kubectl`, at least one Linux node able to run Pods, permissions to create namespaces/DaemonSets/Pods and read logs, and nodes able to pull `busybox:1.36`. On multi-node clusters, results depend on actual labels, taints, resource capacity, and policies. No `hostPath`, `hostNetwork`, or `privileged` mode is required.

### 9.1. Create Namespace and Inspect Nodes

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -L kubernetes.io/os

kubectl create namespace node-agent-lab
kubectl auth can-i create daemonsets.apps -n node-agent-lab
kubectl auth can-i list pods -n node-agent-lab
kubectl auth can-i get pods/log -n node-agent-lab
```

If the namespace name already exists and belongs to someone else, pick a new namespace you are authorized to use and substitute it consistently across all commands. Do not test in system add-on namespaces.

### 9.2. Save the Manifest as `node-heartbeat.yaml`

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-heartbeat
  labels:
    app: node-heartbeat
spec:
  selector:
    matchLabels:
      app: node-heartbeat
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: node-heartbeat
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: heartbeat
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "agent=heartbeat node=$NODE_NAME pod=$POD_NAME namespace=$POD_NAMESPACE"
                sleep 60
              done
          env:
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Explanation:

1. Both `spec.selector.matchLabels` and `spec.template.metadata.labels` specify `app: node-heartbeat`, allowing the DaemonSet to identify Pods it manages.
2. `nodeSelector` picks only nodes labeled `kubernetes.io/os=linux`; nodes with other OSes are not targeted.
3. No `replicas` field is set; Pod count is determined by eligible nodes.
4. `NODE_NAME` uses the **Downward API** `spec.nodeName`; `POD_NAME`/`POD_NAMESPACE` read runtime metadata.
5. The script only prints harmless info to stdout and sleeps; it needs no Kubernetes API calls. Thus `automountServiceAccountToken: false` is appropriate.
6. The container runs non-root, forbids privilege escalation, uses a read-only root filesystem, and drops Linux capabilities; this is a defensive setup for a sample agent. Do not force these exact settings onto real CNI/CSI agents if they need kernel/host operations.
7. CPU/RAM requests are low for the lab and **do not represent** sufficient resource sizing for production log collectors or monitoring agents.

### 9.3. Dry-Run, Apply, and Wait for Synchronization

```bash
# Check schema/admission without creating the DaemonSet
kubectl -n node-agent-lab apply --dry-run=server -f node-heartbeat.yaml

# Create the DaemonSet
kubectl -n node-agent-lab apply -f node-heartbeat.yaml

# Wait for target Pods to be ready or receive timeout notice
kubectl -n node-agent-lab rollout status daemonset/node-heartbeat --timeout=180s

# View DaemonSet and Pods per node
kubectl -n node-agent-lab get daemonset node-heartbeat -o wide
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide
```

`kubectl get daemonset` output usually contains columns like:

```text
NAME             DESIRED   CURRENT   READY   UP-TO-DATE   AVAILABLE   NODE SELECTOR
node-heartbeat   3         3         3       3            3           kubernetes.io/os=linux
```

This **is only a hypothetical example for a cluster with three eligible Linux nodes**, not live command output. If the cluster has only one eligible node, the target may be one Pod. If control-plane nodes have untolerated taints or nodes lack CPU/RAM, Ready Pods may be fewer than the Linux nodes you see.

### 9.4. View Agent Logs Across Nodes

```bash
# Pods of the same app, prefixed to distinguish sources
kubectl -n node-agent-lab logs \
  -l app=node-heartbeat \
  --all-containers=true --prefix=true --tail=5

# Check which node each Pod runs on
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide

# View Events and controller status
kubectl -n node-agent-lab describe daemonset node-heartbeat
kubectl -n node-agent-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Each Pod typically prints lines like:

```text
agent=heartbeat node=worker-a pod=node-heartbeat-xxxxx namespace=node-agent-lab
```

Node and Pod names are **illustrative data**. With multiple nodes, you will see lines with different `NODE_NAME` values. **DaemonSet only ensures deployment placement, not centralized log aggregation**: `kubectl logs -l` lets learners query multiple Pods; production needs a log collection and storage pipeline with proper backpressure and retention.

### 9.5. Change the Pod Template and Observe RollingUpdate

Changing an environment variable is a simple way to create a new template revision without requiring host privileges:

```bash
kubectl -n node-agent-lab set env daemonset/node-heartbeat AGENT_RELEASE=v2
kubectl -n node-agent-lab rollout status daemonset/node-heartbeat --timeout=180s

kubectl -n node-agent-lab rollout history daemonset/node-heartbeat
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide
kubectl -n node-agent-lab describe daemonset node-heartbeat
```

The DaemonSet controller rolls out the new template according to `RollingUpdate` and `maxUnavailable` if the change is accepted. Pods are replaced per node; the container inside an old Pod does **not** pick up the new environment variable in place. Production agents need additional drain/checkpoint workflows, impact measurement, and rollback runbooks.

If the new version has issues, after checking retained history and confirming permissions, you may consider:

```bash
kubectl -n node-agent-lab rollout undo daemonset/node-heartbeat
kubectl -n node-agent-lab rollout status daemonset/node-heartbeat --timeout=180s
```

`undo` restores the historical Pod template when available; it does not revert already-sent log data or external backend changes outside the cluster.

### 9.6. Clean Up Strictly Within Lab Scope

```bash
kubectl -n node-agent-lab delete daemonset node-heartbeat
```

Delete the namespace only when **you created it exclusively** and confirmed it holds no one else's resources/data:

```bash
kubectl delete namespace node-agent-lab
```

If Pods remain in `Terminating` state, check kubelet/node health and finalizers before considering forced remedies; do not recklessly delete node resources.

## 10. Reading DaemonSet Status to Understand Node Coverage

To analyze DaemonSet health, inspect:

```bash
kubectl -n node-agent-lab get daemonset node-heartbeat -o yaml
kubectl -n node-agent-lab describe daemonset node-heartbeat
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide
```

Key `status` fields:

| Field in `status` | Meaning |
| --- | --- |
| `desiredNumberScheduled` | Number of nodes that should run a DaemonSet Pod under current conditions |
| `currentNumberScheduled` | Number of nodes currently running at least one matching DaemonSet Pod |
| `numberReady` | Number of nodes with a Ready DaemonSet Pod |
| `numberAvailable` | Number of nodes with an Available DaemonSet Pod per Ready/available duration checks |
| `updatedNumberScheduled` | Number of nodes with a Pod matching the new Pod template |
| `numberUnavailable` | Number of nodes that should have a Pod but do not have an Available Pod yet |
| `numberMisscheduled` | Number of nodes running a DaemonSet Pod while currently outside the selected node set |
| `observedGeneration` | DaemonSet generation observed by the controller |

**Example:** `desiredNumberScheduled=6`, `currentNumberScheduled=6`, `numberReady=4` means the controller placed Pods on all six eligible nodes, yet **only four nodes are Ready**. The issue could be image pull, kubelet, missing config/Secret, probes, node resources, or crashes; inspect node-level Pods/Events instead of simply bumping a parameter.

`numberMisscheduled` differs from “a Pod mis-scheduled by a bug” in the naive sense: node labels/taints may have changed after the Pod started, leaving the node outside the selected set. Investigate why scheduling eligibility changed before deleting Pods.

## 11. Common Issues with Logs, Metrics, Networking, and Storage

| Symptom | Possible Cause | Investigation Step |
| --- | --- | --- |
| DaemonSet has `DESIRED` lower than node count | `nodeSelector`, affinity, OS/architecture, taints, or ineligible nodes | Compare node labels/taints against Pod template and tolerations |
| `DESIRED` equals N but `READY` is lower than N | Pod Pending/CrashLoopBackOff/ImagePullBackOff/NotReady | `get pods -o wide`, `describe pod`, Events, logs |
| Pods not placed on control-plane nodes | Control-plane taint or `nodeSelector` mismatch | `kubectl describe node`, tolerations; do not grant wildcards arbitrarily |
| Log agent DaemonSet Ready but backend missing logs | Wrong `hostPath`, rotation, permissions, queue/drop/backend TLS | Agent input/output metrics, logs, mount paths, and backend |
| Duplicate logs after restart | Non-persistent offset/checkpoint, at-least-once retry, multiple collectors reading same file | Check position state, dedup, sink retry policy |
| Log agent OOMKilled | Oversized buffer, backpressure, log volume spike | `describe pod`, memory, queue, and flush rate |
| Node exporter lacks host metrics | Missing namespace mount/permissions or scrape port error | Check exporter logs, metrics endpoint, scrape targets |
| Centralized monitoring misses new nodes | DaemonSet Pod not yet ready or service discovery/scrape config not updating | Compare `desiredNumberScheduled` with scrape targets |
| New Pods lose network connectivity | CNI agent failure, node networking, or API/network policy | Pod Events, CNI DaemonSet, kubelet/node conditions |
| Pod stuck in `ContainerCreating` with `MountVolume` | CSI node agent, PVC/PV, topology, or storage backend | Pod/PVC Events, CSI nodes/drivers, node plugin logs |
| DaemonSet RollingUpdate stalled | New Pod not Ready or insufficient resources/node constraints | `rollout status`, `describe ds`, Events, node capacity |
| DaemonSet does not replace Pods after template edit | `updateStrategy.type: OnDelete` or controller not yet converged | Check `updateStrategy`, revisions, Events |
| Pod has overly broad host privileges | `hostPath`/privileged/RBAC beyond actual needs | Review `securityContext`, mounts, ServiceAccount, admission |

### 11.1. Workflow to Isolate a Node Missing an Agent

Suppose node `worker-b` has no log agent Pod:

1. Confirm node existence, labels, taints, and `Ready` condition.
2. Check whether the DaemonSet selects this node via `nodeSelector`/affinity and tolerations.
3. Check if a Pod was created but is `Pending`/`ContainerCreating`.
4. Read Events for `FailedScheduling`, `FailedCreate`, image pull, admission, or quota errors.
5. If the container runs but the agent fails to collect logs, check volume mounts, file permissions, filters, backend, and buffers.

```bash
kubectl get nodes -o wide
kubectl describe node worker-b

# Substitute real namespace and DaemonSet
kubectl -n node-agent-lab describe daemonset node-heartbeat
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide
kubectl -n node-agent-lab get events \
  --sort-by=.metadata.creationTimestamp
```

`worker-b` is a **hypothetical name**; do not copy-paste the command if your cluster uses different node names. Reading `describe node` or cross-namespace data may require broader RBAC permissions than viewing Pods inside a namespace.

### 11.2. Avoid Risky Actions When Troubleshooting System Agents

For CNI/CSI, **do not arbitrarily delete Pods in bulk** or edit container `securityContext`/`volumeMounts` to see if they recover. These components are dependencies for many other workloads; losing mount or network capability can prevent the cluster from creating new Pods needed for recovery.

Appropriate handling:

- Determine the affected scope (nodes/zones/cluster) and preserve a record of the state.
- Compare component/manifest versions against releases and vendor guidelines.
- Isolate to a single test node/pool if possible.
- Check permissions, mounts, API, and error messages, with an approved rollback plan ready.
- Coordinate with infrastructure administrators when node access or CNI/CSI changes are required.

## 12. Designing and Operating Production Agents via Desired State

A production DaemonSet should be treated as **an infrastructure component with its own lifecycle**, not just “a Pod running on every node”.

### 12.1. Design Checklist

1. **Node scope:** OS, architecture, pools, taints/tolerations, and node topology; should the agent run on workers, control plane, or only dedicated nodes?
2. **Sources and sinks:** log/paths, metric interfaces, CNI devices, CSI sockets/backends; are host privileges truly required?
3. **Resources:** CPU/RAM, disk buffers, requests/limits multiplied by node count, and node autoscaling adding Pods.
4. **Security:** least-privilege ServiceAccount/RBAC, exact `hostPath`, root/capabilities only when mandatory, TLS/Secrets, and network egress.
5. **Updates:** `RollingUpdate` or `OnDelete`, unavailable/surge budgets, startup/liveness/readiness sensitivity, and whether per-node-pool rollouts are needed.
6. **Data across restarts:** log offset checkpointing, retry/dedup, queue buffers, and avoiding broken CSI mounts or dataplanes during agent restarts.
7. **Observability:** distinguish “Pod Ready” from “successfully collecting”; track input/output/drop/lag metrics, per-node versions, and coverage-drop alerts.
8. **Recovery:** define rollback commands/conditions, operator responsibilities, retained config/revision/image digests, and node-level runbooks.
9. **Compatibility:** Kubernetes/kubelet versions, OS, CNI/CSI, and other add-ons; never assume a Linux image runs on Windows nodes.
10. **Cost:** log volume, egress, backend storage, total cluster CPU/memory, and impact on business workloads.

### 12.2. Architectural Pitfalls to Avoid

- Deploying **every exporter and backend** as a DaemonSet: only components needing **per-node locality** truly fit.
- Using DaemonSet to run HTTP applications that need traffic-based autoscaling rather than one instance per node.
- Granting log agents `privileged`/`hostPath: /` by default without risk assessment.
- Using wildcard tolerations so agent Pods appear on nodes reserved for the control plane or sensitive workloads.
- Editing CNI/CSI DaemonSets directly via `kubectl edit` in production, bypassing vendor guidance and configuration management.
- Seeing `READY=N` and assuming logs/metrics/volume mounts are all working accurately.
- Writing buffers to the container's writable layer and losing all offsets when a new container starts.
- Ignoring the “one more Pod per node” cost when the cluster autoscaler adds nodes.

## 13. Self-Check Questions

1. Why is a DaemonSet better suited for a log agent reading `/var/log/containers` on nodes than a single-Pod Deployment?
2. How do DaemonSet and Deployment differ in target Pod count and node selection mechanisms?
3. A DaemonSet has `nodeSelector: kubernetes.io/os=linux`. The cluster has four Linux nodes and two Windows nodes. Can you conclude with certainty that `READY=4`? Why or why not?
4. What do tolerations do for a DaemonSet? Do they force the scheduler to choose nodes with matching taints?
5. Why might a log collector need `hostPath`? Is `readOnly: true` enough to eliminate all security risks?
6. How do a node exporter, `kube-state-metrics`, and Metrics Server differ in data and deployment models?
7. Why do many CNI agents and CSI node plugins fit DaemonSets, whereas CSI controllers are usually deployed centrally?
8. If a log agent DaemonSet has all Pods Ready yet the backend is missing logs, which pipeline steps should you inspect?
9. How does `OnDelete` differ from `RollingUpdate` when an operator modifies a DaemonSet's `spec.template`?
10. Why can `maxSurge` be dangerous for network/storage agents that use a host port or exclusive socket?
11. A DaemonSet has `desiredNumberScheduled=6` but `numberReady=4`. What causes should be checked?
12. When a new node is added by the cluster autoscaler, how do DaemonSet CPU/memory requests affect capacity left for application Pods?
13. In the lab, why is `automountServiceAccountToken: false` appropriate, whereas a log collector enriching metadata via the Kubernetes API may need a ServiceAccount with RBAC?

**Suggested answers:** (1) Logs are local per node; DaemonSet ensures an agent on eligible nodes. (2) Deployment maintains total replicas; DaemonSet computes eligible nodes. (3) No—taints, quotas, scheduling, image pull, policies, and kubelet health still apply. (4) They allow bypassing taints per rules; they do not force node selection. (5) To read host logs; read-only still grants read access to sensitive information. (6) Node exporter collects host metrics; `kube-state-metrics` exposes API object state; Metrics Server provides resource metrics. (7) Node-local operations must run near kubelet/runtime; the controller plane does centralized work. (8) Files/mounts/permissions/parsers, offsets, buffers, network, TLS, sink, and drop metrics. (9) `RollingUpdate` replaces Pods automatically within a budget; `OnDelete` waits for Pods to be deleted/replaced. (10) Two instances on the same node can contend for ports/sockets/devices. (11) Inspect Pods/Events, images/permissions/probes/resources. (12) Each new node reserves part of its resources for the agent. (13) The lab makes no API calls; a metadata-enriching collector may need to read Pods/namespaces via the API with least privilege.

**Takeaway:** **DaemonSet is the controller for workloads that must be present on every eligible node**. Log collectors, node monitoring agents, CNI node agents, and CSI node plugins are prime examples, while centralized backends and corresponding control planes usually use other controllers. Sound DaemonSet design balances **node scope → host/RBAC permissions → per-node resources → update strategy → data and metric integrity → recoverability**, rather than merely counting running Pods.
