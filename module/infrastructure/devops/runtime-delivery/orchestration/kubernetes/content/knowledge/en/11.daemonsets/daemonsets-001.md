# Role of DaemonSet for Tasks Needed on Eligible Nodes

A Kubernetes cluster has multiple worker nodes. You need an agent collecting logs or metrics on **every eligible node**, including nodes added later. If you use a Deployment with **replicas: 3**, three Pods may be placed by the scheduler on any three nodes, or multiple Pods may land on the same node; when the cluster scales up to five nodes, a Deployment does not automatically ensure an agent runs on the two new nodes. **DaemonSet** solves a different problem: the controller attempts to maintain **one Pod on each eligible node**, and automatically adjusts the number of Pods when the set of eligible nodes changes.

This lesson belongs to the **DaemonSet** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. This knowledge supports Kubernetes operations from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. The focus is on the **desired state** model, selecting nodes with the right scope, safely updating agents, and diagnosing why certain nodes do or do not have a DaemonSet Pod.

## 1. Learning Objectives

After this lesson, you can:

- Explain the differences between **DaemonSet**, **Deployment**, **StatefulSet**, and **Job** in terms of workload execution guarantees.
- Explain how the DaemonSet controller determines **eligible nodes**, creates Pods per node, and reconciles when nodes are added, removed, or change eligibility conditions.
- Use **nodeSelector**, **nodeAffinity**, **tolerations**, and OS/architecture constraints to deploy agents to the right group of nodes.
- Distinguish between a node matching labels and a node actually being able to **schedule and run a Pod**.
- Read status fields such as **desiredNumberScheduled**, **currentNumberScheduled**, **numberReady**, **numberAvailable**, **updatedNumberScheduled**, and **numberMisscheduled**.
- Understand **RollingUpdate**, **OnDelete** strategies, **maxUnavailable/maxSurge** limits, and why caution is required when updating infrastructure agents.
- Design agents following the principle of least privilege, evaluating risks of **hostPath**, **hostNetwork**, service accounts, RBAC, and node resources.
- Practice a minimal DaemonSet on eligible Linux nodes; verify **at most one desired Pod per node** in steady state and observe a rollout.

## 2. What Is a DaemonSet?

A **DaemonSet** is a Kubernetes resource in the **apps/v1** API that manages a set of Pods to ensure eligible nodes have one copy of a task. You do not declare **spec.replicas** for a DaemonSet as you do for a Deployment. The desired number of Pods is derived from the **set of eligible nodes**.

Typical scenarios:

- An agent collecting **logs** on a node and forwarding them to a centralized system.
- An agent exporting **metrics** or host status to monitor infrastructure.
- Node-level components of a **CNI** or networking solution.
- Node-level components of a **CSI driver**, device plugin, or observability system.
- Local daemons for caching, operations, or security when there is a clear technical reason.

Not every observability, logging, or networking component has to be a DaemonSet. Some collectors, gateways, controllers, or centralized storage systems remain well suited for Deployments/StatefulSets. A DaemonSet is chosen because the task **must be present close to each node**, not merely because it “runs in the background”.

### 2.1. Comparison with Other Workload Controllers

| Controller | Primary Desired State | How Pods Are Placed | Typically Used For |
| --- | --- | --- | --- |
| **Deployment** | Desired number of replicas | Scheduler selects suitable nodes for each Pod; does not default to one Pod/node | APIs, web servers, stateless workers |
| **DaemonSet** | One Pod per **eligible node** | DaemonSet controller creates Pods targeting each node; scheduler handles node assignment | Logging, metrics, node agents, plugins |
| **StatefulSet** | Replicas with stable identity/ordinal | Scheduler selects nodes based on constraints; Pod/PVC identity follows specific rules | Workloads requiring state and stable identity |
| **Job** | Completion of a finite amount of work | Pods are created until completion according to Job rules | Batch tasks, one-off migrations |
| **CronJob** | Run Jobs on a schedule | CronJob creates Jobs, Jobs create Pods | Periodic batch jobs |

For example: an API needing **three replicas to increase throughput** typically uses a Deployment; a metrics exporter needing **one copy on each Linux node** fits a DaemonSet.

### 2.2. “One Pod per Node” Is Conditional

The full statement is **one Pod per eligible node according to the configuration and current state**, not every node in the cluster:

- Does the node have the required labels/affinity?
- Does the DaemonSet tolerate the relevant taints on the node?
- Does the node belong to an OS/CPU architecture supported by the container image?
- Do admission, resource quotas, node capacity, and runtime allow the Pod to run?
- Is a rolling update or Pod deletion/replacement currently in progress?

During a rollout with **maxSurge** configured, a node may **temporarily have more than one Pod** of the same DaemonSet. “One Pod/node” describes desired coverage in steady state, not an absolute invariant at all times.

## 3. How Does the DaemonSet Controller Reconcile?

When a node is added to the cluster, the DaemonSet controller checks whether that node matches the Pod template and related constraints. If it is eligible and does not have the required DaemonSet Pod, the controller creates a Pod. When a node is no longer eligible or a Pod disappears, the controller updates status and reconciles the Pod set.

~~~mermaid
flowchart TD
    A["DaemonSet apps/v1 exists"] --> B["Watch node list"]
    B --> C{"Node eligible by selection and taints?"}
    C -->|No| D["Do not desire Pod on this node"]
    C -->|Yes| E{"DaemonSet Pod already on node?"}
    E -->|No| F["DaemonSet controller creates Pod for node"]
    E -->|Yes| G["Monitor Pod and rollout status"]
    F --> H["Scheduler/kubelet schedule and run container"]
    H --> G
    G --> I["Reconcile Desired vs Current/Ready/Available"]
    I --> B
~~~

Modern Kubernetes typically has the **DaemonSet controller select the target node and create the Pod with node affinity pinned to the node name**, after which the **default scheduler** binds the Pod to that node. Therefore, you should not state that a DaemonSet always bypasses the scheduler or runs containers directly on the node.

Having a Pod object does not guarantee the container is active:

~~~text
Eligible node -> Pod created -> Scheduler binds -> Kubelet pulls image
              -> Container runs -> Readiness passes -> Pod Ready
~~~

A Pod can be Pending/ContainerCreating/ImagePullBackOff or NotReady even though the controller determined that the node needs a Pod. This is why you must distinguish **desiredNumberScheduled**, **currentNumberScheduled**, and **numberReady**.

### 3.1. Nodes Added or Removed

Suppose there are three eligible Linux worker nodes:

~~~text
worker-a  -> agent-a
worker-b  -> agent-b
worker-c  -> agent-c
~~~

When **worker-d** is added and meets the conditions with sufficient resources, the DaemonSet creates an additional Pod matching **worker-d**. If a node is removed from the cluster, the desired node count may decrease. If a node's labels or taints change, the node may enter or leave the eligible set, causing the controller to adjust Pods.

There is no case where a DaemonSet “increases replicas from 3 to 4” via manual user scaling like a Deployment; the desired Pod count fluctuates with the set of nodes.

## 4. Minimal DaemonSet Manifest

Example DaemonSet running a simple reporter on eligible Linux nodes:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-reporter
  namespace: operations
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: node-reporter
  template:
    metadata:
      labels:
        app.kubernetes.io/name: node-reporter
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: reporter
          image: busybox:1.36
          command:
            - /bin/sh
            - -c
          args:
            - |
              while true; do
                echo "node agent is running"
                sleep 30
              done
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Key points:

| Field | Meaning |
| --- | --- |
| **apiVersion: apps/v1**, **kind: DaemonSet** | Declares a per-node workload controller |
| **metadata.namespace** | The DaemonSet and its Pods belong to this namespace |
| **spec.selector** | Selects Pods managed by the controller; must match the Pod template |
| **spec.template.metadata.labels** | Labels applied to newly created Pods |
| **spec.template.spec.nodeSelector** | Limits eligible nodes using node labels |
| **spec.template.spec.containers** | Configures the task to run on each node |
| **resources.requests/limits** | Bounds impact on node capacity |

For **apps/v1** DaemonSets, **spec.selector** is required and cannot be arbitrarily changed after the DaemonSet already exists. Labels in the Pod template must match the selector; adding extra labels outside the selector is generally allowed, but you should not change required labels inconsistently.

This example does not use privileged, hostNetwork, or hostPath because a simple reporter does not need deep node access. Production agents may need extra privileges, but each privilege must be justified.

## 5. Which Nodes Are Considered Eligible?

A DaemonSet may not need to run on every node. For example, the following tasks have different scopes:

- Collecting logs on all **Linux workers**.
- Exporting metrics only on **GPU** nodes.
- Running a network agent on both workers and certain control-plane nodes if permitted.
- Running a Windows-specific agent on **Windows workers**.
- Running an **amd64**-compatible plugin on amd64 nodes, and not on arm64 if a suitable image is missing.

To determine the node set, **labels**, **nodeSelector**, **nodeAffinity**, and **taints/tolerations** are typically combined.

### 5.1. Using nodeSelector

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: amd64
~~~

The YAML snippet above requires **both labels** to match on the node. A linux/arm64 node will not be eligible. If the image has a **multi-platform manifest** and the agent supports arm64, check whether locking the architecture is actually necessary.

Do not assume node names or roles by guesswork; inspect actual node labels:

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl get nodes -l 'kubernetes.io/os=linux'
~~~

Node labels such as **kubernetes.io/os** and **kubernetes.io/arch** describe the OS/CPU architecture of the node; they do not prove every image/agent supports that platform.

### 5.2. Using required nodeAffinity

If you need to select one of multiple node pools:

~~~yaml
spec:
  template:
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: agent.example.com/pool
                    operator: In
                    values:
                      - monitoring
                      - observability
~~~

This block sits inside **spec.template.spec** of the DaemonSet. It requires the node to carry the corresponding pool label. With `nodeSelectorTerms`, multiple terms mean OR across terms; inside one term, requirements combine with AND.

**The DaemonSet controller uses node constraints when determining eligible nodes.** When creating a Pod targeting a specific node, the controller may change how node affinity is represented on the created Pod to pin the node name. Therefore, during investigation, inspect the **DaemonSet template's nodeAffinity** together with the **actual Pod spec**, and do not be surprised if their forms differ.

### 5.3. Preferred Affinity and the “Eligibility” Boundary

**preferredDuringSchedulingIgnoredDuringExecution** is a preference condition for the scheduler, not a way to guarantee only a subset of nodes receives DaemonSet Pods. When you need to **completely exclude nodes**, use **nodeSelector** or an appropriate **required nodeAffinity**.

Do not rely on preferred affinity to establish a security boundary or guarantee an agent will not run on unintended nodes.

### 5.4. nodeSelector Is Different from the Pod Selector

These two fields select **different objects**:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: node-reporter
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
~~~

- **DaemonSet.spec.selector** selects **Pods** by labels.
- **Pod.spec.nodeSelector** selects **Nodes** by labels.

If a DaemonSet does not create Pods on Windows nodes, the cause may be in `nodeSelector`. If the Pod template does not match `spec.selector`, the manifest may be rejected by the API right away.

## 6. Taints and Tolerations: Label-Matched Nodes Still May Not Run Pods

Nodes can carry **taints** to prevent or influence scheduling of Pods that lack matching tolerations:

~~~text
node-role.kubernetes.io/control-plane:NoSchedule
dedicated=infra:NoSchedule
node.kubernetes.io/memory-pressure:NoSchedule
~~~

A DaemonSet agent that needs to run on a node tainted **dedicated=infra:NoSchedule** may need a specific toleration:

~~~yaml
spec:
  template:
    spec:
      tolerations:
        - key: dedicated
          operator: Equal
          value: infra
          effect: NoSchedule
~~~

The snippet above **does not allow the agent to bypass every taint**; it only tolerates the specified taint. If the node carries another `NoSchedule` taint that the Pod does not tolerate, the Pod may still be blocked.

### 6.1. Tolerations Automatically Added by DaemonSet

Kubernetes adds several special tolerations to DaemonSet Pods to support infrastructure agent operation, such as for node NotReady, Unreachable, and certain node-pressure taints, as well as **node.kubernetes.io/unschedulable**. The exact combination depends on the DaemonSet mechanism and Kubernetes version; inspect an actual Pod to confirm.

**Do not infer that a DaemonSet automatically tolerates every taint.** For example, organization-created taints such as **dedicated=infra:NoSchedule** usually must be declared explicitly. Control-plane node taint **node-role.kubernetes.io/control-plane:NoSchedule** should also not be assumed to be bypassed by every DaemonSet.

Some infrastructure agents **need** to run on control-plane nodes. That decision must be approved from an architectural and security standpoint—do not add a global toleration just to make `Desired` status equal the total node count.

### 6.2. Cordon, Drain, and DaemonSet

**kubectl cordon** marks a node so it does not accept new regular Pods. DaemonSet Pods have a toleration mechanism for unschedulable nodes, so they **can still be placed on a cordoned node** depending on other conditions.

**kubectl drain** usually requires special handling for DaemonSet Pods because the controller will continue ensuring the agent is present on eligible nodes. The **--ignore-daemonsets** flag skips DaemonSet-managed Pods during the drain process; it does not mean deleting them.

**Do not perform cordon/drain in this lab.** These operations affect the entire node and multiple workloads, and are unnecessary for learning DaemonSet selectors.

### 6.3. NoExecute Is Not the Same as NoSchedule

- **NoSchedule:** blocks new scheduling if the Pod lacks a matching toleration.
- **PreferNoSchedule:** the scheduler tries to avoid the node, but it is not a strict constraint.
- **NoExecute:** can affect already-running Pods, causing eviction if they do not tolerate it according to the rules.

DaemonSets have special default tolerations for certain `NoExecute` taints related to node NotReady/Unreachable. This is part of the mechanism allowing node-level agents to survive certain node issues, not a guarantee that the container will function when the node is truly disconnected.

## 7. Scheduling, Pod Readiness, and Node Resources

After the DaemonSet controller decides a node is eligible, Pod creation and execution still have to pass several conditions:

1. Namespace, quota, admission, and RBAC permit Pod creation.
2. The scheduler can bind the Pod to the target node under constraints.
3. The node has sufficient resources to satisfy requests and compatible limits.
4. Kubelet and the container runtime can pull the image, create containers, and mount volumes.
5. The agent actually becomes Ready if readiness probes are configured.

Common failure patterns:

| Symptom | Possible Explanation |
| --- | --- |
| **desiredNumberScheduled = 0** | No node matches selector/affinity/taints, or no node is in scope yet |
| **desiredNumberScheduled > currentNumberScheduled** | Pods have not been created/recorded on all desired nodes yet, or the controller is still reconciling |
| **currentNumberScheduled > numberReady** | Pods exist but are not Ready yet or have startup/runtime errors |
| Pod **Pending** | Insufficient resources, scheduler constraints, quotas, or volume topology |
| **ErrImagePull / ImagePullBackOff** | Incompatible image tag, registry, credentials, network, or OS/arch |
| Container **CrashLoopBackOff** | Process startup error, missing config/permissions, or misconfigured liveness probe |
| **numberMisscheduled > 0** | A DaemonSet Pod exists on a node no longer considered eligible |

**DaemonSets do not provide free capacity.** If each agent requests 100 MiB of memory and the cluster grows to 100 nodes, total requests scale with the node count. Agents need appropriate resource requests/limits and must be evaluated for their impact on other workloads.

### 7.1. Linux, Windows, amd64, and arm64

DaemonSets for Linux often use Linux-specific binaries, capabilities, host paths, and container images. A linux/amd64 image does not necessarily run on a linux/arm64 node; a Linux agent cannot automatically run on a Windows node.

In mixed-platform clusters:

- Use **nodeSelector kubernetes.io/os** to scope to the right operating system.
- Use **kubernetes.io/arch** if the image/agent only supports a single architecture.
- For multi-architecture images, verify the manifest index and native dependencies.
- If a separate agent is needed for Windows, consider a **separate Windows DaemonSet** with appropriate image/runtime/host compatibility.
- Check CNI, CSI, hostPath, securityContext, and OS permissions, as many node-level agents have deep OS dependencies.

## 8. What Privileges Do DaemonSets Typically Need?

A metrics collector that only reads HTTP metrics from kubelet is different from a CNI plugin that must touch network namespaces or the host filesystem. There is no reason for every DaemonSet to default to **privileged: true**, **hostNetwork: true**, and mounting the entire node filesystem.

### 8.1. Least-Privilege SecurityContext

Example for a simple agent that only needs to write logs to stdout:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
~~~

This is a **container-level securityContext** in the Pod template. For real agents, settings must match the image and how the program writes data. Some node agents require additional OS privileges, which should be reviewed individually rather than granting everything.

### 8.2. hostPath

An agent reading kubelet logs may need to mount a host path:

~~~yaml
volumes:
  - name: node-logs
    hostPath:
      path: /var/log
      type: Directory
containers:
  - name: collector
    volumeMounts:
      - name: node-logs
        mountPath: /host/var/log
        readOnly: true
~~~

This snippet **only illustrates structure**; it is not a complete manifest to apply directly. **hostPath** opens access to the node filesystem; even a `readOnly` mount can expose sensitive data. Actual paths, permissions, policies, and security standards depend on the collector type, OS, and runtime.

In particular, avoid **hostPath: /** with write mounts or **privileged** unless strictly required. Review against Pod Security Admission, organizational policies, and your threat model.

### 8.3. hostNetwork, hostPID, hostPort

Some system agents require **hostNetwork** or **hostPID** to observe the node. These capabilities expand access scope, port conflict risks, and security impact. If **hostPort** is used, another Pod occupying that port on the same node can prevent the agent from running. A DaemonSet's goal is node coverage, but that does not eliminate port/runtime conflicts.

### 8.4. ServiceAccount and RBAC

An agent only collecting logs from `hostPath` might not need Kubernetes API access. If it needs to LIST/WATCH Pods/Nodes/Namespaces to enrich metadata, use a **dedicated ServiceAccount** with minimal RBAC:

- Grant only **get/list/watch** on the resources it needs to read.
- Do not grant **cluster-admin** simply because it is a DaemonSet.
- If a **ClusterRole/ClusterRoleBinding** is needed for cluster-scoped reads, restrict verbs and resources tightly.
- Do not automatically mount a service account token if the agent does not need the API.

These decisions are separate from node scheduling. A DaemonSet eligible on a node does not automatically gain API or host filesystem permissions.

## 9. DaemonSets Do Not Require a Service by Default

Web Deployments are usually placed behind a Service so clients do not need to know Pod IPs. By contrast, many DaemonSet agents **actively push logs/metrics outward** and need no inbound Service. Some exporters receive requests from Prometheus and may need a service discovery mechanism; a DaemonSet can be selected as a backend via a Service or other discovery mechanisms.

Key points to remember:

- **Service.spec.selector** selects Pods by labels within a namespace; it does not enforce one Pod/node.
- DaemonSet manages where Pods exist; **Service** provides addressing and endpoint selection, which is a separate responsibility.
- If a collector wants to reach each node individually, you need a discovery method returning the appropriate Pod/node addresses rather than expecting a ClusterIP to distribute deterministically per node.
- When a Pod is NotReady, EndpointSlice may report **ready=false**, and standard Service routing avoids that endpoint.
- Agents using **hostNetwork** do not automatically turn a Service into NodePort or HostPort.

DaemonSet is designed for node-level execution, not as a replacement for all Kubernetes networking functions.

## 10. DaemonSet Update Strategies

DaemonSet has a **spec.updateStrategy** field with two main behaviors:

| Strategy | When Pod Template Changes | Best Suited When |
| --- | --- | --- |
| **RollingUpdate** | Controller replaces Pods gradually within update limits | You want controlled, automated agent rollout |
| **OnDelete** | Existing Pods are not automatically replaced on template change; new Pods use the current template when created | You need to manually control when each Pod is deleted to update |

**RollingUpdate** is the common strategy. Fields such as **rollingUpdate.maxUnavailable** (commonly defaulting to 1) and **rollingUpdate.maxSurge** (defaulting to 0 where supported) help control coverage and node capacity during Pod replacement.

### 10.1. RollingUpdate and maxUnavailable

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
~~~

With **maxUnavailable: 1**, the strategy aims to limit the number of desired nodes whose DaemonSet Pod is unavailable during the update. However, independent failures such as a node disconnecting, image pull errors, or readiness failures can make the actual state worse than desired; do not treat `maxUnavailable` as an absolute cluster-wide health guarantee.

For critical agents such as networking or log ingestion, this limit is an availability decision that must be carefully tested and observed. A newly Running Pod is not necessarily functioning properly, so the agent may need a meaningful `readinessProbe` and **minReadySeconds**.

### 10.2. maxSurge and Overlap Window

Some Kubernetes versions support **maxSurge** for DaemonSet RollingUpdate. If `maxSurge` is positive and `maxUnavailable` is 0 according to validation rules, the controller can create the new Pod before deleting the old Pod. This reduces coverage gaps but can lead to **two Pods of the same DaemonSet on one node during the transition**.

Risks:

- Two agents reading/writing or holding a lock on the same node resource.
- Contention over **hostPort** or socket files.
- Duplicate log/metric emission.
- Additional capacity needed on an already full node.

Do not enable `maxSurge` by default for every agent. If an agent cannot tolerate two instances running concurrently, deleting the old Pod before creating the new Pod may be safer, alongside planning for a brief per-node downtime.

### 10.3. minReadySeconds

~~~yaml
spec:
  minReadySeconds: 10
~~~

A DaemonSet can require a Pod to remain continuously Ready for a minimum period before being considered **Available**. This prevents the controller from prematurely assuming a newly started agent is stable. The value should match how long the agent actually takes to become ready.

### 10.4. OnDelete

~~~yaml
spec:
  updateStrategy:
    type: OnDelete
~~~

When the Pod template is modified, existing Pods are not automatically replaced solely because of the update. Operators can choose when to delete DaemonSet Pods so the controller recreates them with the new configuration.

**OnDelete does not let you edit the image/env/volume of an existing Pod in place.** It only changes **when old Pods are replaced**. You need a manual rollout plan, coverage tracking, and care to avoid deleting node-critical agents in bulk.

### 10.5. Rollback

You can inspect rollout history and use **kubectl rollout undo daemonset/...** when the appropriate revision still exists, but you must check history and the configuration source of truth. With GitOps/Helm/operators, rolling back directly on the cluster without updating the desired state source may get reconciled back.

## 11. Reading DaemonSet Status Correctly

Basic commands:

~~~bash
kubectl -n operations get daemonsets
kubectl -n operations describe daemonset node-reporter
kubectl -n operations get daemonset node-reporter -o yaml
~~~

Important **status** fields:

| Field | Operational Meaning |
| --- | --- |
| **desiredNumberScheduled** | Number of nodes the DaemonSet determines should have a Pod |
| **currentNumberScheduled** | Number of desired nodes currently having at least one Pod of the DaemonSet |
| **numberReady** | Number of desired nodes with a DaemonSet Pod in Ready state |
| **numberAvailable** | Number of nodes with a Pod considered Available per readiness and minReadySeconds |
| **updatedNumberScheduled** | Number of nodes already having a Pod matching the new template tracked by the controller |
| **numberUnavailable** | Number of desired nodes currently without an Available Pod |
| **numberMisscheduled** | Number of nodes running a DaemonSet Pod that are no longer considered eligible |
| **observedGeneration** | The spec generation observed by the controller, when present in status |

Concise readout:

~~~bash
kubectl -n operations get daemonset node-reporter \
  -o jsonpath='{.status.desiredNumberScheduled}{" desired; "}{.status.currentNumberScheduled}{" current; "}{.status.numberReady}{" ready; "}{.status.numberAvailable}{" available; "}{.status.numberMisscheduled}{" misscheduled\n"}'
~~~

**Desired does not necessarily equal total cluster nodes.** If the selector only targets Linux workers, Windows nodes, tainted control-plane nodes, or nodes in another pool should not be counted as a DaemonSet failure.

When reading status, ask:

1. How many nodes are actually **eligible** based on labels, taints, and template?
2. Does the **desired** count match deployment intent?
3. Which Pods are created but still Pending/NotReady?
4. Are any nodes running an agent Pod even though they are no longer eligible?
5. Has the controller observed the new generation, and have Pods updated to the new template?

### 11.1. Ready vs. Available

**Ready** reflects whether a Pod can serve according to current readiness. **Available** may require the Pod to have been continuously Ready for at least **minReadySeconds**. An agent that just became ready 1 second ago may be Ready but not yet Available if `minReadySeconds` is 10 seconds.

**Container Running** does not prove the agent is collecting logs/metrics properly. Alongside Pod readiness, monitor business/functional agent metrics such as exported record count, scrape success, lag, and permission errors.

## 12. Lab: Running a Reporter on Each Eligible Linux Node

The lab uses a **BusyBox** container that periodically prints the node and Pod names. It requires no hostPath, hostNetwork, privileged mode, or cluster-read RBAC. The goal is to observe the **one Pod per eligible node** mechanism, not to build a real infrastructure agent.

**Prerequisites:** a test cluster, configured `kubectl`, permissions to create Namespaces/DaemonSets in the lab namespace or a pre-assigned namespace, and at least one Linux node allowed to run Pods under policy. Verify capacity and image pull before creating resources.

### Step 1 — Confirm Context and Nodes

~~~bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl get nodes -l 'kubernetes.io/os=linux' -o wide
kubectl auth can-i create namespaces
~~~

Do not assume every Linux node will run the reporter: control-plane taints, custom node taints, or policies may make some nodes ineligible. If no suitable Linux node exists, the lab requires a different cluster or node pool; **do not remove system taints just to force a result**.

### Step 2 — Create a Dedicated Namespace

~~~bash
kubectl create namespace daemonset-lab
kubectl auth can-i create daemonsets -n daemonset-lab
kubectl auth can-i get pods -n daemonset-lab
~~~

If the namespace already exists, verify it is dedicated to your lab. If you lack permission to create a Namespace, use your assigned test namespace and update all **metadata.namespace** fields and **-n** flags throughout the exercise.

### Step 3 — Save daemonset-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-heartbeat
  namespace: daemonset-lab
  labels:
    app.kubernetes.io/name: node-heartbeat
spec:
  minReadySeconds: 5
  selector:
    matchLabels:
      app.kubernetes.io/name: node-heartbeat
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app.kubernetes.io/name: node-heartbeat
      annotations:
        exercise.example.com/revision: "v1"
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      terminationGracePeriodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: reporter
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command:
            - /bin/sh
            - -c
          args:
            - |
              while true; do
                echo "node=$NODE_NAME pod=$POD_NAME utc=$(date -u)"
                sleep 30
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
              drop:
                - ALL
~~~

**Why is this configuration safer for the lab?**

- Runs only on **Linux nodes**, avoiding Windows workers.
- Does not mount the node filesystem, and does not use `hostNetwork` or `privileged`.
- Pods run with a non-root UID and small CPU/memory limits.
- No extra ServiceAccount permissions.
- Command only prints to stdout, modifying neither the host nor other resources.
- **revision annotation in spec.template** helps demonstrate a rollout later.

**Limitations:** The BusyBox image/runtime must still be compatible with the node, admission policy, and filesystem setup. This is a learning configuration and does not prove an arbitrary image runs under every policy. Strict clusters may require additional image policies or securityContext settings.

### Step 4 — Validate with the API Server and Apply

~~~bash
kubectl apply --dry-run=server -f daemonset-demo.yaml
kubectl apply -f daemonset-demo.yaml
kubectl -n daemonset-lab rollout status daemonset/node-heartbeat --timeout=180s
kubectl -n daemonset-lab get daemonsets -o wide
~~~

**--dry-run=server** can catch validation/admission errors and check corresponding permissions without persisting the resource. It does not pull images, run containers, or guarantee node capacity. A successful `rollout status` command also needs to be cross-checked against **Desired**: if Desired is 0, no Pods can be considered as covering nodes per the lab goal.

### Step 5 — Count Pods per Node

~~~bash
kubectl -n daemonset-lab get pods \
  -l 'app.kubernetes.io/name=node-heartbeat' \
  -o wide

kubectl -n daemonset-lab get daemonset node-heartbeat \
  -o jsonpath='{.status.desiredNumberScheduled}{" desired; "}{.status.currentNumberScheduled}{" current; "}{.status.numberReady}{" ready\n"}'
~~~

Expected behavior when the cluster has multiple eligible Linux workers and Pods run successfully: each eligible node has one Pod with a distinct name, and **NODE** in **-o wide** is the corresponding node. During rollout or scheduling failures, Ready Pods may not yet equal desired.

Inspect Pods and target nodes more clearly:

~~~bash
kubectl -n daemonset-lab get pods \
  -l 'app.kubernetes.io/name=node-heartbeat' \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,UID:.metadata.uid,PHASE:.status.phase

kubectl -n daemonset-lab describe daemonset node-heartbeat
~~~

Inspect **Desired**, **Current**, **Ready**, and Events. If a node has no Pod, check node labels/taints/capacity rather than assuming the DaemonSet controller is broken.

### Step 6 — View Logs per Node

~~~bash
kubectl -n daemonset-lab logs \
  -l 'app.kubernetes.io/name=node-heartbeat' \
  --all-containers=true --prefix=true --tail=5
~~~

Because the agent uses the **Downward API** to read **spec.nodeName** and **metadata.name**, each Pod's log shows which node it is on without granting RBAC to read the Node API. This is a lightweight way to demonstrate node-local execution.

### Step 7 — Modify the Pod Template and Observe Rollout

In **daemonset-demo.yaml**, change:

~~~yaml
annotations:
  exercise.example.com/revision: "v1"
~~~

to:

~~~yaml
annotations:
  exercise.example.com/revision: "v2"
~~~

Modify only the annotation **inside spec.template.metadata.annotations**, not **metadata.annotations** of the DaemonSet itself, if the goal is to create new Pods.

Apply and observe:

~~~bash
kubectl diff -f daemonset-demo.yaml
kubectl apply --dry-run=server -f daemonset-demo.yaml
kubectl apply -f daemonset-demo.yaml
kubectl -n daemonset-lab rollout status daemonset/node-heartbeat --timeout=180s
kubectl -n daemonset-lab get pods \
  -l 'app.kubernetes.io/name=node-heartbeat' -o wide
~~~

When Pods are replaced, the **new Pod UID differs from the pre-rollout UID**, even though each node remains the coverage target of the same DaemonSet. **kubectl diff** returns exit code 1 when differences exist, which does not necessarily indicate an error.

Note: when a Pod is deleted and recreated during a RollingUpdate, the Pod name and container ID also change; the DaemonSet object and its UID do not need to be recreated.

### Step 8 — Troubleshoot When a Node Lacks a Pod

If **Desired > Ready**, check:

~~~bash
kubectl -n daemonset-lab describe daemonset node-heartbeat
kubectl -n daemonset-lab get pods \
  -l 'app.kubernetes.io/name=node-heartbeat' -o wide
kubectl -n daemonset-lab get events --sort-by=.metadata.creationTimestamp
kubectl get nodes --show-labels
~~~

If a Pod is **Pending**, inspect:

~~~bash
kubectl -n daemonset-lab describe pod <pod-name>
~~~

Cross-check taints/tolerations, CPU/memory, node selector, admission, and image. Do not delete control-plane taints or arbitrarily escalate container privileges just to “cover every node”.

### Step 9 — Clean Up the Lab

Delete only the DaemonSet created by the lab:

~~~bash
kubectl -n daemonset-lab delete daemonset node-heartbeat --ignore-not-found
~~~

Delete the **daemonset-lab** namespace only if you created it yourself and confirmed it contains no one else's resources. Deleting a DaemonSet typically causes controller-owned Pods to be cleaned up via propagation policy and garbage collection; check status before reusing the name.

## 13. Conditional Advanced Lab: Restricting to a Node Pool

You do not need to modify labels on nodes running production workloads to learn DaemonSets. If the cluster **already has a dedicated node pool** with organization-managed labels, you can edit the DaemonSet template:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        agent.example.com/pool: observability
~~~

Only nodes having both labels are considered eligible by `nodeSelector`. If the lab switches from “all Linux nodes” to “a smaller pool”, `Desired` may decrease; the controller will reconcile Pods to match the new node set.

**If no nodes have that label**, the DaemonSet may create zero Pods. Before deploying, run:

~~~bash
kubectl get nodes -l 'agent.example.com/pool=observability' \
  -L kubernetes.io/os,kubernetes.io/arch
~~~

Avoid modifying node labels/taints yourself in this exercise. Changing node labels affects other workloads using `nodeSelector`, affinity, or scheduling policies.

## 14. DaemonSet and Lifecycle During Node Failures

### 14.1. Agent Container Crashes

If a container in a DaemonSet Pod crashes, kubelet may restart the container according to `restartPolicy`. **The Pod UID typically stays the same** during this kind of restart, while **restartCount** increments. The controller does not need to create a new Pod just because a container instance restarted.

If the Pod is deleted or replaced during a rollout, the controller creates a new Pod for the eligible node; the new Pod has its **own UID**. Distinguish these two cases to correctly interpret logs, alerts, and restart counts.

### 14.2. Node NotReady or Unreachable

When a node loses connectivity, the agent on that node may stop working or reporting metrics. DaemonSet has default tolerations related to NotReady/Unreachable nodes; therefore, do not assume the controller will immediately create a “replacement” copy of the agent on another node. DaemonSet's goal is **each eligible node**, not maintaining a fixed replica count by shifting agents from failed nodes to healthy ones.

When the node recovers, inspect kubelet, container runtime, Pod status, events, and agent logs. Do not use DaemonSet as a substitute for HA of a centralized service.

### 14.3. Node Changes Taint or Label

If a node moves to a pool that no longer matches the selector, the controller may reduce Desired and remove the no-longer-desired Pod. If a node gains a new taint that the Pod does not tolerate, scheduling or Pod survival may change depending on the effect.

**numberMisscheduled** helps identify Pods on nodes no longer considered eligible. However, do not manually delete production Pods before confirming why the node's eligibility changed.

## 15. Impact on HPA, Cluster Autoscaler, and Capacity

**HPA** typically adjusts **spec.replicas** of workloads supporting the scale subresource, such as Deployment. DaemonSet has no **replicas** in that sense; one way a DaemonSet scales is when the **number of eligible nodes** changes, not by setting an arbitrary replica count with `kubectl scale`.

When the cluster adds nodes, the number of DaemonSet Pods may increase accordingly, increasing the resource requests nodes must reserve for system agents. Cluster autoscaler and node pool management mechanisms must account for the resource overhead of matching DaemonSets; if overhead is large, remaining capacity for applications may be smaller than expected.

Example:

~~~text
5 eligible nodes
Each agent requests: 100m CPU + 128Mi memory
=> Total agent requests across 5 nodes: 500m CPU + 640Mi memory
~~~

This is an illustrative sum; requests from other containers on the node must still be accounted for. Do not assume every daemon runs on every node: node selectors, taints, and OS/arch can cause the agent count to differ from total node count.

### 15.1. When to Split into Multiple DaemonSets

A mixed Linux and Windows cluster, or a subset of nodes with GPUs, may require **multiple separate DaemonSets** because:

- Agent images and binaries differ across platforms.
- SecurityContext, hostPath, CNI/CSI drivers, or node capabilities differ.
- Upgrade cycles and policies differ between pools.
- An agent that only needs to collect data on GPU nodes should not consume CPU on every node.

Splitting DaemonSets by groups of nodes with similar support capabilities and policies is usually easier to control than trying to make one DaemonSet cover every platform with complex conditions.

## 16. Troubleshooting DaemonSets

| Symptom | Causes to Check | Remediation |
| --- | --- | --- |
| **DESIRED = 0** | No node matches nodeSelector/affinity, or taints are not tolerated | Inspect node labels, taints, template, and desired scope |
| Eligible node exists but no Pod | Controller has not reconciled yet, admission/quota, or Pod creation error | Describe DaemonSet, Events, permissions |
| Pod Pending with **Insufficient cpu/memory** | Node lacks capacity for requests | Reduce overhead appropriately or expand capacity |
| Pod Pending due to taint | Missing matching toleration | Add only architecturally approved tolerations |
| ImagePullBackOff | Incompatible registry, tag, secret, network, or OS/arch | Check events, image manifest, and node platform |
| Pod Running but NotReady | Bad ReadinessProbe, agent still warming up, or runtime error | Check logs, Pod conditions, readiness |
| **numberMisscheduled > 0** | Pod remains on a node outside the current desired set | Compare node labels/taints, controller reconciliation |
| Update rollout stuck | New Pod not Ready/Available, resources, hostPort, or agent error | Check rollout status, minReadySeconds, Events, metrics |
| Duplicate logs/metrics during update | Two agent versions reading data concurrently, possibly due to maxSurge | Review updateStrategy and dedup/locking |
| Agent missing on control-plane | Control-plane taint lacks approved toleration | Inspect node taints; do not add broad tolerations |
| Agent runs but lacks metadata | ServiceAccount/RBAC missing needed get/list/watch | Check 403 errors, token mount, and ClusterRole |
| Host mount rejected | Pod Security Admission, policy, permissions | Review securityContext/hostPath and approval process |
| Node cordoned yet DaemonSet Pod remains | DaemonSet tolerates unschedulable per system mechanism | Distinguish cordon/drain from deleting DaemonSet |
| Pod deleted and another appears | DaemonSet controller maintains Pods on eligible nodes | Check ownerReferences and desired state |
| Agent Pod restarts repeatedly | Container crash, liveness, OOMKilled, host dependency | Inspect restartCount, lastState, logs --previous |

### 16.1. Layered Diagnostic Workflow

**Layer 1 — Desired scope.** Which nodes should have the agent? Cross-check **nodeSelector**, required affinity, and taints.

**Layer 2 — API/controller.** What are DaemonSet **desired/current/updated** values? Were Pods created? Are there controller error events?

**Layer 3 — Scheduler/runtime.** Is the Pod bound to a node? Is there insufficient CPU/memory, image platform incompatibility, missing volumes, or admission rejection?

**Layer 4 — Application.** Is the container Ready? Is the agent collecting the expected logs/metrics? Are there permission, timeout, or config errors?

**Layer 5 — Platform.** When multiple nodes fail together, check registry, DNS, CNI, CSI, proxy, kubelet, and shared policies; avoid mass restarts before identifying the root cause.

A quick ordered inspection command sequence:

~~~bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl -n operations get daemonsets -o wide
kubectl -n operations describe daemonset node-reporter
kubectl -n operations get pods -l 'app.kubernetes.io/name=node-reporter' -o wide
kubectl -n operations get events --sort-by=.metadata.creationTimestamp
~~~

**Namespace note:** A DaemonSet's namespace is the namespace of its **Pod objects**, not a namespace of nodes. Nodes are cluster-scoped resources; when using a DaemonSet, the node selector can still see nodes across the cluster, provided eligibility and policies are met.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “DaemonSet has replicas like Deployment” | Desired Pod count is derived from eligible nodes |
| “Every node must have a DaemonSet Pod” | Only nodes matching selector/affinity and other conditions |
| “Declaring nodeSelector in DaemonSet selects Pods” | `nodeSelector` selects **Nodes**; `spec.selector` selects **Pods** |
| “DaemonSet bypasses the scheduler” | Modern mechanisms still use the scheduler to bind Pods to controller-targeted nodes |
| “A node always has strictly one Pod at all times” | During rollouts with `maxSurge`, multiple Pods may temporarily run on the same node |
| “DaemonSet automatically tolerates all taints” | Only special default tolerations exist; custom taints may need explicit declaration |
| “Cordoning a node automatically removes DaemonSet Pods” | DaemonSet can tolerate unschedulable; cordon does not equal deleting Pods |
| “Desired equals total cluster nodes” | Desired only counts nodes that should run the agent |
| “Pod Running means the agent is collecting logs properly” | Requires readiness and functional/business metrics |
| “DaemonSet needs no security review because it is a system agent” | hostPath, hostNetwork, privileged, and RBAC can grant extensive permissions |
| “Changing the template in OnDelete immediately creates new Pods” | Old Pods are not replaced automatically on template change; controlled deletion is required |
| “Deployment with replicas equal to node count is a DaemonSet” | Deployment does not guarantee one Pod per node solely by replica count |
| “HPA scales DaemonSet like Deployment” | DaemonSet does not use the replicas scale subresource that way |
| “Daemons automatically shift to healthy nodes when a node fails” | DaemonSet provides per-node coverage, not a centralized HA replica pool |
| “Adding an OS label is enough for an image to run on any CPU” | Must verify image platform, runtime, native dependencies, and policy |

## 18. Production DaemonSet Design Checklist

Before deploying a node-level agent, confirm:

1. **Does the task truly need one copy per node?** Would a Deployment or Job fit better?
2. **Node scope:** Are Linux/Windows, amd64/arm64, node pools, GPUs, and worker/control-plane boundaries clearly defined?
3. **Taints/tolerations:** Is every toleration justified, especially for control-plane nodes and custom dedicated taints?
4. **Image platform:** Does it match runtime/OS/architecture, with version pinning and testing procedures?
5. **Security:** Can the agent run non-root, drop capabilities, and use a read-only root filesystem? Does it need `hostPath`/`hostNetwork`?
6. **RBAC:** Does the ServiceAccount have least privilege, and does it even need to mount an API token?
7. **Resource overhead:** Are requests/limits factored into the capacity of every eligible node?
8. **Rollout:** Can the agent tolerate two Pods/node during surge? Are `maxUnavailable` and `minReadySeconds` reasonable?
9. **Health:** Do readiness/liveness probes accurately reflect agent health without causing restart loops on external dependency issues?
10. **Network/storage:** Are `hostPort`, CNI, CSI, filesystem permissions, and data paths compatible with the nodes?
11. **Observability:** Do you have Desired/Ready/Available/Misscheduled dashboards and functional agent metrics?
12. **Rollback:** Do you have previous images, revision history, and a GitOps/Helm config recovery plan?
13. **Staging environment:** Have you verified deployment on one node pool before expanding cluster-wide?
14. **Operational safety:** Is there a maintenance window, blast-radius limit, and plan if the agent overloads nodes?

## 19. Self-Check Questions

1. Why does a Deployment with **replicas equal to the node count** not guarantee every node has exactly one agent?
2. Does a DaemonSet determine its desired Pod count via **replicas**, or how?
3. What objects do **spec.selector** and **spec.template.spec.nodeSelector** select in a DaemonSet?
4. A node has **kubernetes.io/os=linux** but no DaemonSet Pod. What else should you inspect?
5. Why can a DaemonSet Pod run on a cordoned node while a new Deployment Pod is typically not scheduled there?
6. How does a **toleration** differ from **node affinity**? Why do matching labels alone not guarantee a Pod can run?
7. In DaemonSet status, how do **desiredNumberScheduled**, **currentNumberScheduled**, **numberReady**, and **numberMisscheduled** differ?
8. When you edit **spec.template.metadata.annotations**, what does a DaemonSet RollingUpdate do? Why can the Pod UID change?
9. What is the difference between **RollingUpdate** and **OnDelete** for updating an agent image?
10. Why must a DaemonSet agent with **hostPath: /** or **privileged: true** undergo separate security review?
11. When does **maxSurge** cause two agents on one node, and what are the risks with files, sockets, or `hostPort`?
12. Does a DaemonSet agent strictly require a Service to run? When is separate service discovery needed?
13. If a cluster has **linux/amd64**, **linux/arm64**, and **windows/amd64** nodes, how would you design the DaemonSets and images?
14. If a DaemonSet has enough Ready Pods but logs are not reaching the centralized system, what should you check beyond Kubernetes status?
15. Why do HPA and DaemonSet solve two different scaling problems?

**Takeaway:** **DaemonSet manages per-node coverage, not an arbitrary replica count like Deployment.** To run an agent on each eligible node, you must select the right nodes using labels/affinity, consider taints/tolerations, resources, and platform, and operate with least privilege. Check **Desired → Current → Ready/Available**, inspect Pods per node, and roll out in a controlled manner rather than merely counting total Pods or assuming every node must have an agent.
