# Distinguishing DaemonSet from Deployment and Static Pod

In Kubernetes, “running a container on a node” can be achieved with multiple models whose **purposes and desired-state locations differ**. A Deployment typically maintains **N replicas of an application** across the cluster; a DaemonSet aims for **one Pod on each eligible node**; and a static Pod is managed directly by **a single node's kubelet** from local configuration, without cluster-level controller orchestration.

For example, a web service needing three replicas does not necessarily require three different nodes, so a Deployment usually fits. A log-collecting agent needs to run on every worker node, so a DaemonSet fits better. Meanwhile, control-plane components on a cluster bootstrapped with `kubeadm` can be started by kubelet as static Pods even before the API server is ready.

This lesson belongs to the **DaemonSet** chapter in the Kubernetes hands-on track covering Pods, Deployments, and Services through networking, scheduling, RBAC, monitoring, and workload troubleshooting. The goal is choosing **the right Pod management model** and operating from desired state, rather than merely comparing YAML syntax.

After this lesson, you can:

- Distinguish DaemonSet, Deployment, and static Pod by **desired-state source**, scaling unit, scheduling, ownership, updates, and failures.
- Explain why a DaemonSet reacts automatically when nodes are added or removed, whereas a Deployment does not scale replicas with node count.
- Read factors determining **eligible nodes** for a DaemonSet: node selector, node affinity, taints, tolerations, scheduler, and Pod runnability.
- Understand static Pods, local manifest files, and **mirror Pods** in the Kubernetes API; know the limits of managing static Pods with `kubectl`.
- Observe and update a DaemonSet with `kubectl get/describe/rollout`; analyze `desiredNumberScheduled`, `numberReady`, and `numberMisscheduled`.
- Practice comparing a DaemonSet and a Deployment on a custom-labeled group of nodes, while safely handling a missing agent on a node.

## 1. Comparison Table of the Three Models

| Dimension | **DaemonSet** | **Deployment** | **Static Pod** |
| --- | --- | --- | --- |
| Goal | Run one Pod instance on **each eligible node** in steady state | Maintain a **desired number of replicas** of a workload | Run a Pod managed directly by **kubelet on one node** |
| Where is desired state? | `DaemonSet` object in Kubernetes API | `Deployment` object in Kubernetes API | Local manifest file or static Pod source configured for kubelet to watch |
| Managing components | DaemonSet controller, scheduling/kubelet components | Deployment controller → ReplicaSet controller → kubelet | **Kubelet**; no Deployment/DaemonSet controller manages static Pods |
| How Pod count is decided | From the set of eligible nodes | From `spec.replicas`, optionally adjusted by HPA | From each node's individual config; no automatic one-Pod-per-node rule |
| When an eligible node is added | Controller generally creates an additional Pod for the new node | Does not automatically increase replicas just because a node joined | Does not create Pods on the new node unless that node has a corresponding manifest |
| When a node disappears | Scheduling/Pod state changes; controller reconciles across remaining eligible nodes | Controller maintains total desired replicas, potentially replacing the Pod on another node | That node's kubelet stops running the static Pod; no controller moves it to another node |
| Scheduling | DaemonSet controller picks target node; **default scheduler** generally binds Pod via node affinity | Scheduler chooses nodes per Pod constraints | Kubelet runs the Pod **locally on that node**, without Deployment scheduling |
| Updates | DaemonSet `RollingUpdate` or `OnDelete` | Deployment `RollingUpdate` or `Recreate` | Edit the manifest watched by kubelet on each node |
| API object for management? | Yes, supports `kubectl apply/edit/rollout` | Yes, supports `kubectl apply/edit/rollout` | **Mirror Pod** may appear in API, yet is not the desired-state source of the static Pod |
| Suitable examples | Node log agents, metrics collectors, CNI/node networking agents, some storage node plugins | Application API servers, web frontends, backends, stateless workers | Control-plane components configured by kubeadm, some node-bootstrapping services |
| Risk of wrong choice | Agent runs on too many nodes, high host privileges, adding nodes adds Pods | Fails to cover all nodes when node-level logs/metrics are needed | Hard to update uniformly, no rollout API, config drift across nodes |

**Core point:** “one Pod per node” is the DaemonSet's **converged target state** on eligible nodes, not an absolute millisecond-by-millisecond invariant. During rolling updates or while Pods are `Terminating`, observed Pods on a node may temporarily differ from one; if a node is ineligible or lacks capacity, zero Pods may run there.

## 2. Ownership and Control-Loop Diagram

~~~mermaid
flowchart TD
    API["Kubernetes API server"] --> DSC["DaemonSet controller"]
    API --> DEPC["Deployment controller"]
    DSC --> DSP["DaemonSet-managed Pod on eligible node"]
    DEPC --> RS["ReplicaSet"]
    RS --> DP["ReplicaSet-managed Pod"]
    DSP --> SCH["Scheduler / kubelet / container runtime"]
    DP --> SCH
    FILE["Static Pod file on node"] --> KL["That node's kubelet"]
    KL --> SP["Running static Pod"]
    KL -.->|"creates mirror Pod when API available"| MIRROR["Mirror Pod on API server"]
    MIRROR -.-> API
~~~

### 2.1. Pod Ownership

In the Kubernetes API:

- A DaemonSet Pod typically has `metadata.ownerReferences[0].kind=DaemonSet` and the corresponding UID.
- A Deployment Pod typically **does not point directly** to the Deployment; it points to a **ReplicaSet**, and the ReplicaSet points to the Deployment.
- A mirror Pod corresponding to a static Pod **does not turn kubelet into a DaemonSet/Deployment controller**. A mirror Pod is a representation for visibility via the API, not a Pod created from a workload controller's Pod template.

Do not rely on name prefixes to identify ownership. UID, `ownerReferences`, and manifest source are the reliable evidence.

### 2.2. Reconciliation Explains Why a “Deleted Pod Reappears”

When you delete a DaemonSet Pod in an active cluster, the DaemonSet controller sees the eligible node is missing its desired Pod and may recreate it. When you delete a Deployment Pod, the ReplicaSet controller sees total replicas dropped and may create a new Pod on any node meeting scheduling constraints. Meanwhile, deleting a static Pod's **mirror Pod** leaves kubelet holding the source manifest, so kubelet may recreate the mirror Pod afterward; that API action **does not delete the static Pod file on the node**.

To properly turn off an agent:

- DaemonSet: update or delete the **DaemonSet**, or deliberately adjust node eligibility conditions per plan.
- Deployment: update/scale the **Deployment**.
- Static Pod: edit the manifest source watched by kubelet **on the relevant node**, following your distribution's runbook.

## 3. DaemonSet Operates on the Eligible Node Set

A DaemonSet has no `spec.replicas` field like a Deployment. The desired Pod count comes from the set of nodes where the template applies.

Example cluster:

~~~text
node-a: linux, worker, label telemetry=enabled
node-b: linux, worker, label telemetry=enabled
node-c: linux, worker, without telemetry label
node-d: control-plane, custom NoSchedule taint
~~~

A DaemonSet with `nodeSelector: telemetry=enabled` targets `node-a` and `node-b`. It does not create a Pod for `node-c` because the selector does not match; `node-d` is also excluded due to the missing label and may be blocked by its taint. After adding `node-e` with matching labels and conditions, the DaemonSet controller creates a Pod for `node-e` **without editing any replica count**.

### 3.1. NodeSelector and nodeAffinity

Example running only on approved Linux nodes:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        observability.example.com/enabled: "true"
~~~

This is a **Pod template fragment**, not a standalone DaemonSet manifest. Every `nodeSelector` pair must match. You can use `nodeAffinity` to express more complex criteria, such as choosing across multiple labels. When designing eligibility:

- Pick node labels controlled by the admin team; do not assume all nodes look alike.
- Avoid editing labels on production nodes just for a lab unless approved.
- If an agent should run **only on worker nodes**, understand that cluster's labels, taints, and control-plane setup; role label names are not strictly standardized across all distributions.
- Changing node labels can cause DaemonSets to adjust required Pods; verify status and selected nodes after changes.

### 3.2. Taints and Tolerations Decide Placement Eligibility

Even when a node has matching labels, a `NoSchedule` taint can block Pods lacking a matching toleration. The DaemonSet controller **automatically adds several tolerations** so agents can function under node states where regular workloads would not fit.

Typical automatic tolerations include keys related to:

- `node.kubernetes.io/not-ready` and `node.kubernetes.io/unreachable` with `NoExecute` (typically without `tolerationSeconds`).
- `node.kubernetes.io/memory-pressure`, `node.kubernetes.io/disk-pressure`, `node.kubernetes.io/pid-pressure` with `NoSchedule`.
- `node.kubernetes.io/unschedulable` with `NoSchedule`.
- `node.kubernetes.io/network-unavailable` with `NoSchedule` when the Pod uses `hostNetwork: true`.

**These tolerations do not equate to accepting every taint.** For instance, `node-role.kubernetes.io/control-plane:NoSchedule` or organization-specific taints may require explicit tolerations if an agent must run there. Never add `tolerations: [{operator: Exists}]` for all taints without reviewing safety scope.

Tolerations **permit** a Pod to schedule onto a tainted node; they do not force it onto that node—you still need node affinity/selectors, sufficient requests, compatible topology, and valid runtime setup.

### 3.3. DaemonSet Controller and Scheduler Coordination

In standard modern scheduling:

1. The DaemonSet controller determines which node needs a Pod.
2. It creates the Pod with **node affinity targeting that node**.
3. The scheduler binds the Pod to the node after checking scheduling constraints.
4. Kubelet on the node runs the Pod and reports status.

Do not assume the controller always sets `spec.nodeName` directly like a static Pod. DaemonSet Pods remain subject to the scheduler, quotas, admission, requests, affinity, certain taints, and storage constraints.

### 3.4. Is There Always Strictly One Pod per Node?

In steady state, **one Pod per eligible node** is the baseline goal. However:

- New nodes may temporarily lack a Pod due to scheduler or registry delays.
- During a DaemonSet `RollingUpdate` with `maxSurge > 0`, old and new Pods may briefly coexist on one node.
- `Terminating` Pods may not have released resources yet.
- Nodes that recently lost eligibility may still host an old Pod during cleanup.
- New Pods may sit in `Pending`, `ImagePullBackOff`, or `CrashLoopBackOff`, keeping **Ready** below **Desired**.

Evaluate **desired, current, ready, available, updated, misscheduled**, and events together—never just count total Pods.

## 4. Deployment Is a Total-Replica Model, Not Per-Node

A Deployment declares:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: app
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: app
          image: docker.io/library/nginx:stable-alpine
~~~

The Deployment wants **three Pods in total**. The scheduler may pick multiple nodes or place multiple Pods on one node depending on requests, `nodeSelector`/affinity, taints, topology spread constraints, and available resources. There is no default rule of “strictly one Pod per worker node”.

### 4.1. Adding Nodes: How Does DaemonSet Differ from Deployment?

Suppose initially there are two eligible worker nodes:

| Cluster State | DaemonSet (on all eligible worker nodes) | Deployment (`replicas: 3`) |
| --- | --- | --- |
| 2 eligible nodes | Targets 2 Pods, one per node | Targets 3 Pods total |
| Third eligible node joins | Targets 3 Pods | **Still 3 Pods** if `replicas` is unchanged |
| Fourth eligible node joins | Targets 4 Pods | **Still 3 Pods** if `replicas` is unchanged |
| One node fails | Controller tracks remaining eligible nodes and Pod/node states | Controller maintains 3 Pods total, potentially recreating on another node |

A Deployment can use `podAntiAffinity` or `topologySpreadConstraints` to **spread** replicas across nodes, yet that still does not turn it into a model that scales automatically per node. With HPA, a Deployment scales replicas by metrics, not by node count by default.

### 4.2. Why Not Use a Deployment for a Cluster-Wide Log Agent?

Because as node count changes:

- `replicas=N` may not match the eligible node count.
- Even if `replicas` equals node count, the scheduler does not enforce one Pod/node by default.
- When a node is added, an agent does not automatically appear there just because the cluster grew.
- If two agent Pods land on one node while another node gets none, logs or node metrics are missed or duplicated.

DaemonSet solves this directly via the **eligible node → required Pod** relationship.

### 4.3. When Is a Deployment Still Better?

Web apps, APIs, and consumers able to process work on any node generally need load-based autoscaling. They should be managed by replica count and availability/rollout rules, rather than forcing one instance per node. Using a DaemonSet for ordinary application services causes Pod counts to rise with node autoscaling unrelated to application demand.

## 5. Static Pod: Desired State Lives in Each Node's Kubelet

A **Static Pod** is created and managed directly by kubelet via local configuration (usually a manifest directory watched by kubelet). It is **not** managed through Deployment/ReplicaSet/DaemonSet and is **not** scheduled onto other nodes by the scheduler.

In `kubeadm`-created clusters, control-plane components like `kube-apiserver`, `kube-controller-manager`, or `kube-scheduler` commonly run as static Pods. A common manifest path is `/etc/kubernetes/manifests`, though this is **not mandatory across all clusters**; it depends on kubelet configuration and distribution. In managed Kubernetes, the control plane may be provider-managed and not exposed as Pods you can inspect or manipulate.

### 5.1. Kubelet Watches Local Manifests

Kubelet can be configured via `staticPodPath` or equivalent to read Pod manifests. When a file changes, kubelet reconciles the container toward the new configuration. If the file is removed from the watched source, kubelet stops the corresponding static Pod. This workflow is completely different from running `kubectl apply -f` to create Pods on the API server.

Example of a minimal **static Pod definition** (illustrative only, **never place on a production node**):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: local-worker
  namespace: kube-system
spec:
  containers:
    - name: worker
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "while true; do echo heartbeat; sleep 60; done"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
~~~

This file becomes a **static Pod manifest** only if a node's kubelet is configured to watch it as a static Pod source. Saving a YAML file on your laptop does not create a static Pod; conversely, submitting YAML via `kubectl apply` creates an **API-managed Pod**, not a static Pod.

### 5.2. What Is a Mirror Pod?

When kubelet can reach the Kubernetes API server, it typically creates a **mirror Pod** to represent the static Pod in the API so operators can inspect its status with `kubectl`. Mirror Pods often carry names like:

~~~text
local-worker-<node-name>
kube-apiserver-<control-plane-node-name>
~~~

Mirror Pods typically have the annotation `kubernetes.io/config.mirror` marking the reflection. **A mirror Pod is not the primary configuration source**: it can be deleted from the API, yet kubelet still sees the local manifest and can recreate the mirror Pod. Running `kubectl set image deployment/...` cannot modify a static Pod.

### 5.3. Limitations of Static Pods

Static Pods carry key limitations:

- Tied to **one kubelet/one node**; they do not fail over to another node if that node fails.
- Not managed by DaemonSet/Deployment rollout APIs; rolling out uniform versions across nodes requires external node configuration and procedures.
- Cannot reference API-dependent objects such as **ServiceAccount, ConfigMap, and Secret** the way regular API-managed Pods do; static Pods must be self-contained without depending on those objects.
- Lack ReplicaSet/DaemonSet ownership/lifecycle; visibility via mirror Pods depends on API server connectivity and state.
- Manual edits in the static Pod directory can directly impact the control plane and require node access; **do not use file-writing labs here without an isolated test cluster**.

One notable advantage: kubelet can launch static Pods needed to bootstrap the control plane **before the API server is ready**, as long as kubelet/runtime/node satisfy the manifest's requirements. Still, control-plane bootstrapping without the API does not mean application or storage features work independently of the API.

### 5.4. No “One Static Pod per Node” Without Distributing Manifests Yourself

If you tried running the same local agent on every node using static Pods, you would have to ensure:

1. The corresponding manifest exists on every node.
2. Images/credentials/configs are distributed consistently to every node.
3. Newly added nodes also receive the manifest.
4. Updates and rollbacks are coordinated across nodes.
5. Status and errors are aggregated centrally.

DaemonSet solves most of that node-coverage synchronization at the Kubernetes API layer; static Pods are reserved for cases with strong reasons for kubelet to start them independently.

## 6. Choosing a Model by Scenario

| Real-World Need | Typically Suitable Model | Reason / Risk |
| --- | --- | --- |
| Collect logs on all labeled Linux nodes | **DaemonSet** | Auto-covers eligible new nodes, supports rollouts and status tracking |
| Node exporter providing host metrics | **DaemonSet** | One agent per eligible node; control host permissions |
| Network plugin or storage node plugin needed on nodes | **DaemonSet** in many designs | Fits per-node replication, though often needs elevated host rights and tolerations |
| Website or API needing 3–20 replicas by load | **Deployment** | Replica counts, HPA, availability, and workload-based rollouts |
| Queue consumer distributing work without needing one per node | **Deployment** or other controller per app semantics | Optimizes for load rather than node count |
| Control-plane components bootstrapping before API server | **Static Pod** in clusters using kubelet control-plane manifests | Local kubelet can start them independently of the API |
| A single test process running on one node, needing API control | Pod/Deployment with node affinity depending on purpose | Static Pod is not automatically better just because "one node" |
| Each node needs a task run once to completion | Consider **Job** or dedicated operator | DaemonSet is designed for long-running Pods, not guaranteed "run once" batch |
| Database needing stable per-replica storage | Usually **StatefulSet** | DaemonSet does not create per-replica PVCs/ordinals for databases |

**Avoid equating “system agent” with “must be privileged”.** Many node-level DaemonSets require `hostPath`, `hostNetwork`, or elevated privileges, yet privilege levels must derive from actual agent requirements. An app-layer metrics collector may need neither host filesystem access nor runtime sockets.

## 7. DaemonSet Manifest Example: One Pod per Selected Node

This example runs only on nodes labeled `demo.example.com/daemonset-lab=enabled`. The container prints timestamps to prove execution without `hostPath`, `privileged`, or Kubernetes API calls:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-sampler
  namespace: ds-compare-lab
  labels:
    app: node-sampler
spec:
  selector:
    matchLabels:
      app: node-sampler
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  template:
    metadata:
      labels:
        app: node-sampler
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        demo.example.com/daemonset-lab: enabled
      terminationGracePeriodSeconds: 20
      containers:
        - name: sampler
          image: docker.io/library/busybox:1.36
          imagePullPolicy: IfNotPresent
          command:
            - sh
            - -c
            - 'while true; do date; sleep 60; done'
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

### Field Explanations

| Field | Role |
| --- | --- |
| `kind: DaemonSet` | Creates a controller reconciling Pods per eligible node |
| `spec.selector.matchLabels` | Selects Pods owned by the DaemonSet; must match labels in Pod template |
| `spec.template.metadata.labels` | Labels on Pods created by the controller |
| `spec.template.spec.nodeSelector` | Restricts eligible nodes |
| `updateStrategy` | Governs how Pods across nodes are replaced when template changes |
| `automountServiceAccountToken: false` | Prevents auto-mounting API tokens for containers that make no Kubernetes API calls |
| `resources.requests` | Requests used by scheduler to evaluate node capacity |
| `resources.limits` | Configured container resource limits |

There is no `spec.replicas` because DaemonSet computes desired count from node eligibility. Nor does a log-printing agent need a dedicated `Service`: it listens on no service port. If applications need network access to per-node agents, analyze Services/`hostNetwork`/ports separately rather than assuming creating a DaemonSet creates Service endpoints automatically.

## 8. Comparing DaemonSet and Deployment in the Same Lab

An equivalent Deployment using the same image, but with `replicas: 1`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: worker-sampler
  namespace: ds-compare-lab
  labels:
    app: worker-sampler
spec:
  replicas: 1
  selector:
    matchLabels:
      app: worker-sampler
  template:
    metadata:
      labels:
        app: worker-sampler
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        demo.example.com/daemonset-lab: enabled
      containers:
        - name: sampler
          image: docker.io/library/busybox:1.36
          command: ["sh", "-c", "while true; do date; sleep 60; done"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Assuming **one** node is selected initially, the result can be one DaemonSet Pod + one Deployment Pod on that node. When you add the label to a **second node**, the DaemonSet increases `desiredNumberScheduled` from 1 to 2 and creates a Pod for the second node. The Deployment keeps **one replica**; it does not automatically scale to two just because the node count changed.

This is the simplest experiment to tell the two models apart without touching cluster autoscaling or Services.

## 9. Controlled Lab: Select Nodes, Deploy, and Compare

### 9.1. Safe Scope

The lab requires a test cluster with `kubectl`, permissions to create namespaces/DaemonSets/Deployments, at least one ready worker node, and ability to pull BusyBox. To demonstrate **new eligible node → DaemonSet adds Pod**, you need **two schedulable nodes** and permission to modify node labels.

**Do not modify node labels on production clusters or shared nodes without approval.** If you only have read access to nodes, follow the observation parts on existing DaemonSets and skip labeling steps. The lab requires no changes to kubelet, node filesystems, taints, or static Pod manifests.

Check context and nodes:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl describe node <NODE_A>
~~~

Replace `<NODE_A>` with a **worker node you are authorized to modify**. If the cluster has only tainted control-plane nodes, the lab DaemonSet may not schedule; obtain a test worker or proper permissions rather than **adding blanket tolerations to bypass taints**.

### 9.2. Label an Approved Node

First confirm the label key `demo.example.com/daemonset-lab` **is not part of any critical configuration**. Never use `--overwrite` on existing organizational labels.

~~~bash
kubectl label node <NODE_A> demo.example.com/daemonset-lab=enabled
kubectl get nodes -l demo.example.com/daemonset-lab=enabled
~~~

Keep track of **which nodes you labeled** so you remove only those labels at the end. If you lack `patch` node permissions, Kubernetes will deny the command; that does not mean DaemonSet is broken.

### 9.3. Create Namespace and Both Workloads

~~~bash
kubectl create namespace ds-compare-lab
~~~

Save the manifests from Sections 7 and 8 as `daemonset-demo.yaml` and `deployment-demo.yaml` on your workstation, then run:

~~~bash
kubectl apply -f daemonset-demo.yaml
kubectl apply -f deployment-demo.yaml
kubectl -n ds-compare-lab get daemonset,deployment,pods -o wide
kubectl -n ds-compare-lab rollout status daemonset/node-sampler --timeout=180s
kubectl -n ds-compare-lab rollout status deployment/worker-sampler --timeout=180s
~~~

Expected behavior if node A has no blocking taint and sufficient capacity:

~~~text
DaemonSet node-sampler: desired=1, ready=1
Deployment worker-sampler: replicas=1, ready=1
DaemonSet Pod placed on node A
Deployment Pod may be placed on node A
~~~

If rollout times out, inspect the scheduler, image registry, and node conditions before blaming the controller.

### 9.4. Inspect ownerReferences and Node Placement

~~~bash
kubectl -n ds-compare-lab get pods -o wide
kubectl -n ds-compare-lab get pods -l app=node-sampler \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,OWNER:.metadata.ownerReferences[*].kind,READY:.status.containerStatuses[*].ready'

kubectl -n ds-compare-lab get pods -l app=worker-sampler \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,OWNER:.metadata.ownerReferences[*].kind'
~~~

In the output, `node-sampler` Pods have owner `DaemonSet`; `worker-sampler` Pods have owner `ReplicaSet`. View full UID and owner references:

~~~bash
kubectl -n ds-compare-lab get pod <DAEMONSET_POD_NAME> -o yaml
kubectl -n ds-compare-lab get pod <DEPLOYMENT_POD_NAME> -o yaml
~~~

### 9.5. Increase Eligible Nodes Without Scaling Deployment Replicas

If you have a second node `<NODE_B>` you are permitted to label:

~~~bash
kubectl label node <NODE_B> demo.example.com/daemonset-lab=enabled
kubectl get nodes -l demo.example.com/daemonset-lab=enabled
kubectl -n ds-compare-lab get daemonset node-sampler -o wide
kubectl -n ds-compare-lab get deployment worker-sampler
kubectl -n ds-compare-lab get pods -o wide
~~~

Expected result after controller reconciliation:

| Workload | With 1 Eligible Node | With 2 Eligible Nodes |
| --- | ---: | ---: |
| DaemonSet `node-sampler` | Desired 1 | Desired 2 |
| Deployment `worker-sampler` | Replicas 1 | **Still replicas 1** |

The second DaemonSet Pod reaches Running/Ready only if the scheduler, runtime, and node resources allow. The Deployment may sit on A or B depending on scheduling; adding a node label does not force an existing Pod to move immediately.

You can watch via:

~~~bash
kubectl -n ds-compare-lab get daemonset node-sampler -w
~~~

Press `Ctrl+C` once converged.

### 9.6. Inspect DaemonSet-Specific Metrics

~~~bash
kubectl -n ds-compare-lab get daemonset node-sampler \
  -o custom-columns='NAME:.metadata.name,DESIRED:.status.desiredNumberScheduled,CURRENT:.status.currentNumberScheduled,READY:.status.numberReady,AVAILABLE:.status.numberAvailable,UPDATED:.status.updatedNumberScheduled,MISSCHEDULED:.status.numberMisscheduled'

kubectl -n ds-compare-lab describe daemonset node-sampler
kubectl -n ds-compare-lab get events --sort-by=.lastTimestamp
~~~

Explanation:

- `desiredNumberScheduled`: nodes that **should have** a DaemonSet Pod per eligibility.
- `currentNumberScheduled`: eligible nodes currently having at least one DaemonSet Pod.
- `numberReady`: nodes with a Ready DaemonSet Pod.
- `numberAvailable`: nodes with an Available Pod, accounting for `minReadySeconds` if set.
- `updatedNumberScheduled`: nodes with a Pod running the new template.
- `numberMisscheduled`: nodes running a DaemonSet Pod **that should no longer run that Pod** under current conditions.

These values can temporarily diverge during updates, node label changes, or Pod deletions. Never read only `READY` from `get ds` and guess the cause; check events and specific Pods/nodes.

### 9.7. Recreate a DaemonSet Pod to Observe Reconciliation

Get the name of one lab DaemonSet Pod:

~~~bash
kubectl -n ds-compare-lab get pods -l app=node-sampler -o wide
kubectl -n ds-compare-lab delete pod <DAEMONSET_POD_NAME>
kubectl -n ds-compare-lab get pods -l app=node-sampler -w
~~~

If the node remains eligible, the DaemonSet controller will create a replacement Pod on that node. Do not confuse this with `kubectl rollout restart` or a controller unexpectedly increasing replicas; it is **reconciliation** maintaining node coverage. Press `Ctrl+C` to stop watching.

### 9.8. Clean Up Lab and Restore Node Labels

Delete the **lab namespace** after confirming no data needs to be kept:

~~~bash
kubectl delete namespace ds-compare-lab
~~~

Remove only the labels **added by this lab**, and only on approved nodes:

~~~bash
kubectl label node <NODE_A> demo.example.com/daemonset-lab-
kubectl label node <NODE_B> demo.example.com/daemonset-lab-
~~~

**Do not run the node B command if you never labeled node B.** If a label existed prior to the lab, restore its original value rather than deleting it. Deleting a namespace does not delete node labels because Nodes are cluster-scoped resources.

## 10. Observing Static Pods Safely Without Editing Node Manifests

On `kubeadm`-managed clusters, control-plane mirror Pods may exist in the `kube-system` namespace:

~~~bash
kubectl -n kube-system get pods -o wide
~~~

When seeing Pods like `kube-apiserver-<NODE_NAME>` or `kube-scheduler-<NODE_NAME>`, do not conclude solely from the name; inspect annotations:

~~~bash
kubectl -n kube-system get pod <POD_NAME> -o yaml

# If your shell supports quoting like Bash:
kubectl -n kube-system get pod <POD_NAME> \
  -o jsonpath='{.metadata.annotations.kubernetes\.io/config\.mirror}{"\n"}'
~~~

Kubelet-created mirror Pods typically carry `metadata.annotations["kubernetes.io/config.mirror"]`. Confirm there are no DaemonSet/ReplicaSet `ownerReferences`, and inspect `spec.nodeName` and `metadata.annotations`.

**If you see no static Pods**: a managed cluster may run the control plane outside your view, restrict read access to `kube-system`, or deploy components differently. Do not access kubelet files on nodes or create static Pods just to reproduce the example output.

### Why Shouldn't You Practice Deleting Control-Plane Mirror Pods?

Deleting a mirror Pod is not how you update a static Pod. Depending on timing, kubelet may recreate the mirror; tampering with control-plane components can also cause loss of visibility, event noise, or unintended outages if an operator also modifies local files. In this lesson, **observe only**; never `kubectl delete` system Pods and never edit `/etc/kubernetes/manifests` on an active cluster.

To manage static Pods, follow the **platform runbook** for local manifests, control-plane node ordering, health checks, and rollback. That update mechanism cannot be replaced by `kubectl rollout undo`.

## 11. DaemonSet Rolling Update vs. Deployment Rolling Update

Both DaemonSet and Deployment have `updateStrategy`/`strategy`, yet **their progress protection units differ**:

- **Deployment** orchestrates total workload replicas, with `maxSurge` and `maxUnavailable` often defaulting to `25%`, calculated against `spec.replicas`.
- **DaemonSet** orchestrates Pods across eligible nodes. For `RollingUpdate`, common defaults are `maxUnavailable: 1` and `maxSurge: 0`; limits are computed against the set of nodes/DaemonSet Pods to update. DaemonSet has no `spec.replicas`.

### 11.1. A DaemonSet Update Configuration

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
~~~

When `spec.template` changes, the controller gradually replaces Pods across nodes toward the new version. `maxUnavailable: 1` permits at most one DaemonSet Pod to be unavailable at a time due to update progress per controller rules; it **does not guarantee other nodes/apps will not break unexpectedly**.

In supported Kubernetes versions, `maxSurge > 0` lets a new Pod run concurrently with an old Pod on the same node, avoiding node-agent gaps if capacity permits and the app supports two simultaneous instances. For plugins using `hostPort` or exclusive host resource locks, concurrent execution may fail or collide; do not raise surge if the agent does not support two instances/node.

**Percentage rules differ from Deployment:** DaemonSet calculates `maxUnavailable` and `maxSurge` percentages from the desired Pod/node count using DaemonSet rounding semantics (typically **rounding up** for percentage limits). By contrast, Deployment rounds **`maxSurge` up** and **`maxUnavailable` down**. Never copy Deployment math onto DaemonSet without checking documentation for your exact cluster version.

### 11.2. OnDelete Does Not Immediately Update Pods on Template Change

~~~yaml
spec:
  updateStrategy:
    type: OnDelete
~~~

With `OnDelete`, when the Pod template changes, the DaemonSet controller does not immediately replace all old Pods; deleted Pods are recreated with the new template. This model can provide controlled operations on sensitive nodes, at the cost of extra management overhead and version-drift risk if nodes are missed.

### 11.3. Rollout Commands

~~~bash
kubectl -n <NAMESPACE> rollout history daemonset/<NAME>
kubectl -n <NAMESPACE> rollout restart daemonset/<NAME>
kubectl -n <NAMESPACE> rollout status daemonset/<NAME> --timeout=180s
kubectl -n <NAMESPACE> describe daemonset <NAME>
~~~

Run `rollout restart` on a real DaemonSet only when you understand the impact: for CNI, storage plugins, or critical agents, replacing Pods across nodes can affect networking/logging/storage. For infrastructure DaemonSets, follow cluster runbooks and maintenance windows.

### 11.4. Static Pods Have No Rollout Controller

Static Pods have no Deployment/DaemonSet controller evaluating `maxSurge`/`maxUnavailable` cluster-wide. Changing local manifests across multiple nodes must be planned externally, including control-plane health checks and avoiding simultaneous changes to components providing quorum or API availability.

## 12. Troubleshooting: Why Is a DaemonSet Missing a Pod on a Node?

Investigation can start entirely with read-only commands:

~~~bash
kubectl -n <NAMESPACE> get daemonset <NAME> -o wide
kubectl -n <NAMESPACE> describe daemonset <NAME>
kubectl -n <NAMESPACE> get pods -l app=<LABEL> -o wide
kubectl get nodes --show-labels
kubectl describe node <NODE_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `desiredNumberScheduled` lower than node count | Node selector/affinity mismatch; node not considered eligible | `spec.template.spec.nodeSelector`, affinity, node labels, and taints |
| Node has right label but no Pod | Custom taint lacks toleration, admission/quota, or controller has not reconciled | Node taints, `describe daemonset`, events |
| Pod created but `Pending` | Scheduler cannot bind due to resource requests, affinity, taint, or quota | `describe pod`, `FailedScheduling`, node `allocatable` |
| Pod in `ImagePullBackOff` | Image reference/registry auth/node network failure | Pod Events, `imagePullSecrets`, registry, and runtime |
| Pod `Running` but `Ready=False` | Readiness probe, app config, or dependency | Conditions, logs, probe failures |
| Pod `CrashLoopBackOff` | App exit, permissions, liveness, OOM, or host config | `lastState.terminated`, `logs --previous`, `securityContext` |
| `numberMisscheduled > 0` | Previously eligible node changed label/taint; old Pod not yet cleaned up | Current Pod/node, `ownerReferences`, `deletionTimestamp` |
| Missing only on control-plane nodes | `node-role.kubernetes.io/control-plane:NoSchedule` taint or policy | Node taints and tolerations; do not assume DaemonSet runs on every node |
| Agent Pod cannot access `/var/log` | Missing `hostPath` mount or filesystem/SELinux permissions | `volumeMounts`, `securityContext`, and host permissions |
| DaemonSet update stalled midway | New Pod not Ready, image/`hostPort` conflict, insufficient capacity, `maxUnavailable` | Updated/ready status, events, resources, and ports |
| Static Pod appears in API without ownerRefs | May be a mirror Pod, not an "orphaned" Deployment Pod | `kubernetes.io/config.mirror` and kubelet configuration |
| Mirror Pod deleted yet reappears | Kubelet still holds the static Pod manifest | Inspect local source per runbook; do not repeatedly delete via API |
| Deployment Pods do not cover all nodes | Fixed `replicas`; scheduler does not guarantee one Pod/node | Consider DaemonSet if the real goal is a per-node agent |

### 12.1. Do Not Confuse Desired with Ready

If a DaemonSet shows `DESIRED=5`, `CURRENT=5`, `READY=4`, the controller already placed Pods on five eligible nodes, yet **one Pod is not Ready**. Identify which Pod/node is failing; adding nodes will not fix an unready agent on an existing node.

If `DESIRED=4` while you see 5 nodes, first check whether the fifth node is excluded by a selector or taint. Never merely count cluster nodes and assume the controller is broken.

### 12.2. Static Pods and Disconnected API Server

If a static Pod runs on a node without a mirror Pod in the API, kubelet may be unable to reach the API server or create the mirror due to communication errors. Conversely, a mirror Pod visible in the API does not guarantee the process on the node is still alive if status is stale. Cross-check kubelet/runtime status, node health, and your distribution's logs.

When inspecting control-plane static Pods, avoid file manipulations like “copying/moving temporary files inside the exact directory kubelet watches” without a runbook: kubelet may parse matching files in that directory and trigger unintended behavior.

## 13. Operational Safety: Node Agents Hold Sensitive Privileges

DaemonSets for log collection, networking, or storage often touch host internals:

- `hostPath` mounts host directories (such as log directories), which can expose node data/credentials to containers.
- `hostNetwork` shares the node's network namespace, affecting port binding and traffic controls.
- `privileged`, Linux capabilities, and runtime sockets can greatly expand privileges.
- Tolerating all taints can run agents on sensitive infrastructure nodes.
- Cluster-wide agent changes can trigger simultaneous networking, storage, or observability outages.

Therefore:

1. **Principle of least privilege:** grant only genuinely needed host access, capabilities, and ServiceAccount RBAC.
2. **Intentional node selection:** use explicit labels, affinity, and tolerations; never add wildcard tolerations by default.
3. **Resource limits:** set suitable Pod requests/limits so one agent/node does not cause memory pressure across all nodes.
4. **Controlled rollouts:** configure `maxUnavailable`/`maxSurge` based on agent criticality; monitor per-node Ready status.
5. **Verify images:** use trusted registries, verified digests, and safe update workflows.
6. **Watch node churn:** when cluster autoscaler adds nodes, DaemonSets create more Pods and consume part of node capacity; include agent overhead in sizing.
7. **Do not edit control-plane static Pods casually:** node manifests are bootstrap inputs and can break API availability if mis-edited.
8. **Authorization:** permissions to `update/delete` DaemonSets or modify node labels/taints have wider blast radius than regular Pods; apply RBAC and approval workflows.

### DaemonSet Overhead During Autoscaling

The scheduler factors requests of DaemonSet Pods that can run on a node into capacity calculations; node autoscalers/provisioners must also account for agent overhead on new nodes. For instance, a node with 2 GiB allocatable RAM does not offer all 2 GiB to application Pods once CNI, log agents, and kubelet/system daemons take their share.

**HPA normally does not scale DaemonSets by replicas**, because DaemonSets lack `spec.replicas` to adjust like Deployments. If CPU/agent demand per node changes, consider scaling node resources or tuning agent design instead of trying to “scale DaemonSet replicas” per node.

## 14. Self-Check Questions

**1. A cluster has five eligible nodes and adds a sixth. How do a DaemonSet and a 3-replica Deployment react?**  
The DaemonSet typically increases desired Pods from five to six once the new node is eligible; the Deployment still wants three replicas unless another controller changes `spec.replicas`.

**2. A Deployment with `replicas=4` runs across four nodes. Does that guarantee one Pod per node?**  
No. That is merely the current scheduling outcome, not a Deployment invariant. For per-node coverage, use a DaemonSet.

**3. Why might a DaemonSet not run on control-plane nodes?**  
The node may not match selectors/affinity or may carry a specific taint like `node-role.kubernetes.io/control-plane:NoSchedule` that the Pod does not tolerate.

**4. Which object do a DaemonSet Pod's `ownerReferences` point to?**  
Typically to the DaemonSet. Deployment Pods typically point to a ReplicaSet, not directly to the Deployment.

**5. Does a DaemonSet use kube-scheduler?**  
In standard modern mechanisms, yes. The DaemonSet controller specifies the target node via node affinity and the default scheduler binds the Pod after scheduling checks.

**6. You delete a DaemonSet Pod while the DaemonSet still exists; what happens?**  
The controller tries to create a replacement Pod for the eligible node to restore desired state.

**7. Can a static Pod be updated via `kubectl rollout restart daemonset/...`?**  
No. It is managed by kubelet from a local manifest, not orchestrated by the DaemonSet controller.

**8. Is a mirror Pod a configuration copy used to update a static Pod?**  
No. A mirror Pod provides read visibility via the API; the desired-state source is the configuration kubelet watches on the node.

**9. You delete a mirror Pod and it reappears; why?**  
Kubelet still manages the static Pod from the local source and recreates the mirror Pod when the API is reachable.

**10. Does DaemonSet `desiredNumberScheduled=6` with `numberReady=4` mean only four nodes are eligible?**  
No. Six nodes need a Pod, yet only four have a Ready Pod. Investigate which Pods are Pending/CrashLoop/Unready.

**11. Should you use `maxSurge: 1` by default for a DaemonSet binding `hostPort: 9100` on every node?**  
Not by default. Two Pods on the same node using the same `hostPort` can collide; evaluate agent concurrency support and update strategy.

**12. Can a static Pod automatically run on node B if node A fails?**  
Not with basic static Pods. It is bound to node A's kubelet; running on node B requires corresponding manifests/automation on B.

**13. Why might `kubectl get daemonsets -A` not show an agent even though a process is running on nodes?**  
The agent may be a static Pod, an out-of-band system daemon outside Kubernetes, or a DaemonSet in another cluster/context. Check kubeconfig/context and actual ownership.

## 15. Cheat Sheet and References

| Need | Tool / Where to Look |
| --- | --- |
| One Pod per eligible node | **DaemonSet** |
| N replicas cluster-wide | **Deployment** |
| Pod started by kubelet from local manifest | **Static Pod** |
| List DaemonSets | `kubectl get daemonset -A` |
| Inspect coverage/node placement | `kubectl get pods -n <NS> -o wide` |
| Check DaemonSet status | `.status.desiredNumberScheduled`, `numberReady`, `numberMisscheduled` |
| Check why a Pod is missing | `kubectl describe daemonset`, `kubectl describe pod`, `kubectl describe node` |
| Update DaemonSet | `kubectl rollout restart/status daemonset/<NAME>` |
| Identify Pod owner | `.metadata.ownerReferences` |
| Identify static mirror Pod | Annotation `kubernetes.io/config.mirror` |
| Static Pod source | Kubelet configuration, usually a local manifest directory |
| Add node → agent appears automatically | DaemonSet reconciles when node is eligible |
| Prevent a node type from running agent | Matching node selector, affinity, and taints/tolerations |

Official references:

- [DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) — node eligibility, tolerations, scheduling, and update strategies.
- [Perform a Rolling Update on a DaemonSet](https://kubernetes.io/docs/tasks/manage-daemon/update-daemon-set/) — safe DaemonSet update operations.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — replicas, ReplicaSets, and rolling updates.
- [Create Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/) — kubelet local manifests and mirror Pods.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — `nodeSelector`, node affinity.
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) — restricting Pod placement and tolerations.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod status, termination, and readiness.

**Summary:** choose **DaemonSet** when instance count must follow **eligible nodes**; choose **Deployment** when you need **workload replicas scaled by load and availability**; use **static Pods** when kubelet must start a Pod independently from node-local configuration, especially for bootstrapping platform components. Each model has a different desired-state owner, so updating, diagnosing, recovering, and securing them differ accordingly. Picking the right controller before writing YAML is the first step toward operating Kubernetes safely and explainably.
