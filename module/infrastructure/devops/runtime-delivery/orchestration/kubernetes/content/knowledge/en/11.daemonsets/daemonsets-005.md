# Resource Management, Privileged Access, and Cluster-Wide Impact

## 1. How Can One DaemonSet Affect the Entire Cluster?

In Kubernetes, a **DaemonSet** manages a set of Pods running on **eligible nodes** instead of setting a total replica count like a Deployment. When a new eligible node appears, the controller attempts to create a DaemonSet Pod on that node; when labels, taints, update schedules, or node lifecycles change, the target Pod set changes as well. This model is ideal for node-level components such as log collectors, monitoring, CNI, CSI node plugins, or security agents.

However, a small change can multiply across nodes:

- An agent using an extra 128 MiB of RAM across 100 nodes can consume **12,800 MiB**, roughly **12.5 GiB**, cluster-wide.
- A broken image rolled out across many nodes can simultaneously cut off log/metrics signals.
- An agent with `privileged` access or host filesystem mounts across every node expands the security risk surface.
- A mis-updated networking or storage DaemonSet can impact many workloads outside the agent's own namespace.

This lesson belongs to the **DaemonSet** chapter in the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, focusing on resource management, elevated privileges, and cluster-wide impact. The guiding principle is that Kubernetes works to reconcile **actual state** toward **desired state**, but operators must declare appropriate resources, privileges, node scope, and safe change procedures.

After this lesson, you can:

1. Explain which nodes should run DaemonSet Pods and why `DESIRED` differs from the total cluster node count.
2. Budget requests/limits per node and cluster-wide, connecting them to QoS, OOM, eviction, and autoscaling.
3. Evaluate `privileged`, `hostNetwork`, `hostPID`, `hostPath`, Linux capabilities, and ServiceAccount/RBAC permissions.
4. Limit blast radius using node selection, tolerations, admission policies, and `RollingUpdate`.
5. Deploy and observe a **non-privileged** DaemonSet in a lab cluster, troubleshoot issues, and clean up within scope.

## 2. Which Nodes Does a DaemonSet Place Pods On?

A DaemonSet is deployed with `spec.selector` and `spec.template` like other workload controllers, but **has no `spec.replicas` field**. The controller determines eligible nodes through labels, node affinity, taints/tolerations, and related rules, then creates Pods with node constraints for the scheduler to finish placement.

```mermaid
flowchart TD
  A["DaemonSet: selector + Pod template"] --> B["Evaluate nodes in cluster"]
  B --> C{"Matches nodeSelector/affinity?"}
  C -->|No| D["Do not run Pod on node"]
  C -->|Yes| E{"Taints/tolerations compatible?"}
  E -->|No| D
  E -->|Yes| F["Node belongs to desired set"]
  F --> G["Create Pod with node constraint"]
  G --> H{"Scheduler, admission, resources allow?"}
  H -->|Not yet| I["Pending / waiting"]
  H -->|Yes| J["Pod started and Ready checked"]
```

**One Pod per node** is the normal target state, not an instantaneous guarantee at every moment. During rollouts, node failures, or state transitions, Pods may be temporarily missing; with `RollingUpdate` configurations supporting `maxSurge`, more than one instance may temporarily exist on a node.

Reading DaemonSet status fields:

| Status Field | Operational Meaning |
| --- | --- |
| `desiredNumberScheduled` | Number of nodes the controller determines need a DaemonSet Pod |
| `currentNumberScheduled` | Number of desired nodes currently having a corresponding Pod |
| `numberReady` | Number of desired nodes with a Ready Pod |
| `numberAvailable` | Number of nodes with an available Pod, including `minReadySeconds` if set |
| `updatedNumberScheduled` | Number of desired nodes with a Pod running the updated template |
| `numberMisscheduled` | Number of nodes running a DaemonSet Pod even though no longer a target node under current criteria |

Read-only commands (replace `LAB_CONTEXT` with your actual context and resource names if needed):

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT -n ds-lab get daemonsets -o wide
kubectl --context LAB_CONTEXT -n ds-lab describe daemonset node-footprint
```

Before creating the lab in Section 8, the namespace and DaemonSet may not exist yet; `NotFound` is not a configuration error.

### 2.1. Node Selector and Affinity

`nodeSelector` restricts nodes to those with matching labels:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
```

If almost all nodes are Linux, this setting **still covers nearly the entire cluster**. To run a canary on a few nodes, use an admin-managed label (for example `observability.example.com/canary: "true"`) and select that exact group. `nodeAffinity` can express richer rules, but never replaces verifying labels before deployment.

### 2.2. Taints and Tolerations

Kubernetes automatically adds several tolerations to DaemonSet Pods for system taints to support node-level agents, such as `node.kubernetes.io/not-ready`, `unreachable`, `disk-pressure`, `memory-pressure`, `pid-pressure`, and `unschedulable`; Pods using `hostNetwork` also receive handling related to `network-unavailable`. Custom taints, including control-plane taints on many clusters, **are not tolerated by default**.

Example of a scoped toleration:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: observability
    effect: NoSchedule
```

**A toleration only permits scheduling onto nodes with the matching taint; it does not force the scheduler to choose those nodes.** If you want the observability node group, pair it with a matching label and selector/affinity. Never add `operator: Exists` for all taints or tolerate the control plane just to raise `DESIRED`.

## 3. Budgeting Requests/Limits per Node and Cluster-Wide

DaemonSets typically run across many nodes, so resource settings must be checked both **per node** and **across the total target node count**.

| Setting | Meaning | Risk If Misconfigured |
| --- | --- | --- |
| `requests.cpu` | Used by the scheduler to calculate CPU placement capacity | Too high causes Pending Pods and reduces CPU available to apps |
| `limits.cpu` | Caps how much CPU a container can use | Too low can cause throttling and slow log/metrics processing |
| `requests.memory` | Memory reserved for scheduling calculations and resource-shortage handling | Too low underestimates actual per-node demand |
| `limits.memory` | Runtime memory cap | Exceeding it can trigger OOM kills and repeated restarts |
| `requests/limits.ephemeral-storage` | Manages temporary disk space demand on nodes | Large caches and buffers can increase disk pressure/eviction |
| `emptyDir` or `hostPath` | Stores temporary data or accesses host paths | Must account for permissions, size limits, and per-node cleanup |

Example **container spec snippet** for a moderate-load agent:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
    ephemeral-storage: "256Mi"
  limits:
    cpu: "400m"
    memory: "512Mi"
    ephemeral-storage: "1Gi"
```

With 40 target nodes, those requests total roughly **4 CPUs and 5 GiB of RAM** for the DaemonSet; this is the *scheduler budget*, not an instantaneous usage reading. You must add sidecars, Pod overhead, and other DaemonSets. When an autoscaler adds nodes, DaemonSet Pods and total budgets scale up too; operational cost can rise even before application Deployments scale.

**Do not assume limits automatically imply empty requests are safe.** When a limit is set while requests are omitted, defaults/admission rules may set request equal to limit if no other default applies. Declare both based on measured data and namespace `LimitRange` policies.

### 3.1. QoS, OOM, and Eviction

Based on CPU/memory settings, Pods are typically classified as `Guaranteed`, `Burstable`, or `BestEffort`. For Guaranteed, containers must set equal CPU/memory requests and limits per QoS rules; Burstable provides at least one guarantee without meeting Guaranteed criteria; BestEffort lacks corresponding requests/limits. QoS affects how Kubernetes prioritizes resource pressure handling, but **does not make a Pod immune to node failures or OOM**.

- **CPU throttling:** the agent keeps running but may fall behind shipping logs, metrics, packets, or events.
- **Memory OOM:** the container is terminated; the DaemonSet controller maintains the desired Pod, so the container may restart repeatedly.
- **Disk pressure:** caches, log buffers, or temp files can exhaust node disk and affect other workloads.
- **Eviction:** kubelet may evict Pods based on resource usage, requests, priority, and resource-shortage signals.

Do not assign high priority just to mask poor sizing. Measure p95/p99 CPU/memory, log bursts, and buffer spikes, and test on both the smallest and busiest nodes before wide rollout.

## 4. Privileges: Container, Host, and Kubernetes API Permissions Differ

Some host-facing DaemonSets genuinely need broader access than ordinary apps: CNI configures networking, CSI node plugins perform mounts, log collectors read runtime logs, and monitoring agents read node info. Still, **not every DaemonSet needs root or `privileged`**.

| Mechanism | What It Allows | Risks to Control |
| --- | --- | --- |
| `privileged: true` | Container gets broad privileges over the host | Weakens isolation, increases impact if image/agent is compromised |
| `runAsUser: 0` | Runs as UID root **inside the container** | Not identical to `privileged`, but far riskier when combined with host mounts |
| `allowPrivilegeEscalation` | Lets processes gain privileges under OS rules | Prefer `false` unless required |
| `capabilities.add` | Grants Linux capabilities like network admin | Grant specific capabilities only after review; avoid `SYS_ADMIN` unless strictly needed |
| `hostNetwork: true` | Uses the node's network namespace | Can collide on host ports, reach node localhost services; NetworkPolicy depends on CNI |
| `hostPID: true` | Shares the node's PID namespace | Expands visibility into and interaction with host processes |
| `hostIPC: true` | Shares the host's IPC namespace | Expands IPC access surface beyond the Pod |
| `hostPath` | Mounts node filesystem into container | Can expose data, credentials, or allow writes modifying the host |
| `hostPort` | Binds a port on the node | Conflicts with other apps/agents, restricts scheduling |
| `ServiceAccount` + RBAC | Kubernetes API access permissions | Can impact the entire cluster if bound to a broad ClusterRoleBinding |

**OS/container privileges, host access, and Kubernetes API permissions are distinct dimensions.** A non-root container can still wield broad API access via a ServiceAccount token with permissive RBAC. Conversely, a Pod without an API token can still compromise a node if it mounts a sensitive `hostPath`.

### 4.1. hostPath Example: Read-Only Is Not Completely Safe

A collector reading host logs might contain:

```yaml
volumes:
  - name: host-logs
    hostPath:
      path: /var/log
      type: Directory
containers:
  - name: collector
    image: example.invalid/collector:v1
    volumeMounts:
      - name: host-logs
        mountPath: /host-logs
        readOnly: true
```

**This is a risk-evaluation snippet, not a directly deployable lab manifest.** Mounting `readOnly` lowers the risk of overwriting logs, yet does not restrict reading sensitive data inside that path. `hostPath` accesses **each node's local filesystem**, not a shared volume across Pods. Never mount `/`, runtime sockets, or credential directories just to simplify debugging.

### 4.2. Pod Security Admission

Kubernetes defines common Pod Security Standard levels: `privileged`, `baseline`, and `restricted`. When a namespace enforces `restricted`, Pods using `privileged`, `hostNetwork`, `hostPID`, or `hostPath` will be rejected by admission. For CNI/CSI or agents strictly requiring host access, the organization needs dedicated namespaces and **scoped** exception workflows—never disable policies across all namespaces to bypass errors.

In our non-privileged lab, we use a namespace labeled `restricted`, a non-root container, `seccompProfile: RuntimeDefault`, a read-only root filesystem, dropped capabilities, and no mounted API token.

## 5. ServiceAccount and RBAC: Avoid Multiplying API Permissions Across Every Node

DaemonSet Pods typically share the same ServiceAccount. When an agent holds cluster-wide API access, a compromise of one Pod on one node can open access to resources across many namespaces.

| Actual Need | Permissions to Consider | Do Not Grant by Default |
| --- | --- | --- |
| Agent only writes logs to stdout | `automountServiceAccountToken: false`, no Role needed | Unused API tokens or `cluster-admin` |
| Read Pod metadata in one namespace | Role with `get/list/watch pods` in that namespace | Cluster-wide wildcard verbs/resources |
| Collect Pod metadata cluster-wide | ClusterRole with only needed resources/verbs, reviewed | Permission to read all Secrets |
| Read Node metadata | `get/list/watch nodes` if legitimately needed | `update/patch nodes`, `nodes/proxy` without justification |
| Specialized CNI/CSI | RBAC per plugin contract, audited, dedicated ServiceAccount | Using `default` and granting wildcards |

Example **read-only ClusterRole for Node info** (illustrates permission scope, **not required for the lab**):

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: node-metadata-reader
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list", "watch"]
```

A ClusterRole **grants permissions to no one** without a RoleBinding or ClusterRoleBinding tying it to a specific identity. If an agent does not need API calls, omit both roles and tokens. In the lab, `NODE_NAME` comes from the **Downward API**, requiring no Node read permission. When checking user RBAC, `kubectl auth can-i` reflects the kubeconfig identity's permissions, **not** the agent ServiceAccount's permissions.

For operators, `pods/exec`, `pods/attach`, and `pods/portforward` allow interacting with sensitive agents. Separate those from read-only `pods/log` permissions and enable auditing per organizational policy.

## 6. Containing the Blast Radius of a DaemonSet

Node scope, privileges, resources, and priority must be evaluated **together**:

1. **Node selection:** use `nodeSelector`/`nodeAffinity` on verified node groups; restrict canaries to a small subset via admin-managed labels.
2. **Taints/tolerations:** tolerate only genuinely required taints; tolerations do not force node selection, so pair them with selection rules.
3. **Resources:** check `allocatable` on the smallest node, requests/limits, and traffic spikes.
4. **PriorityClass:** raise priority only when the agent is truly essential for node operation; excessive priority can preempt application Pods or block scheduling.
5. **Pod Security and RBAC:** restrict host access, API access, and who can modify the DaemonSet's image.
6. **Rollout schedule:** canary separately, then expand in batches with clear verification criteria.

For instance, setting `priorityClassName: system-node-critical` on a routine metrics agent can cause far worse damage than missing metrics. Likewise, `nodeSelector: kubernetes.io/os=linux` only excludes Windows nodes—it **does not create a canary** if all production nodes run Linux.

## 7. RollingUpdate, OnDelete, and Mass-Failure Risks

When a DaemonSet's `spec.template` changes (image, env, resources, `securityContext`, etc.), `updateStrategy.type: RollingUpdate` coordinates Pod replacement within a budget:

```yaml
updateStrategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 1
    maxSurge: 0
```

- `maxUnavailable` limits how many DaemonSet Pods can be temporarily unavailable due to updates across eligible nodes.
- `maxSurge`, when supported by the Kubernetes version, lets new Pods be created while old Pods still exist. For agents modifying the host or binding exclusive ports, two overlapping instances may be unsafe.
- Never set both `maxUnavailable` and `maxSurge` to 0.

`maxUnavailable: 1` makes rollouts more cautious, yet **does not guarantee zero downtime**, especially if only one eligible node exists. Conversely, too high a percentage drops collectors, CNI, or storage components across many nodes simultaneously.

With `updateStrategy.type: OnDelete`, the controller does not replace old Pods automatically after template edits; Pods must be intentionally deleted to be recreated. This gives control over replacement timing, but requires disciplined operational procedures.

**Safe rollout sequence:** verify resources and permissions → run canary on a small node group → check logs/metrics/Pod readiness and node health → expand in batches → confirm application workload health → prepare and test rollback in a lab. Rollback also triggers a new round of Pod replacements and does not automatically revert external data/infrastructure changes.

## 8. Lab: Non-Privileged DaemonSet and Tracking Node Coverage

**Goal:** run a small Pod on each eligible Linux node of a **test cluster**, print the node name via the Downward API, and observe requests/limits, security settings, and rollouts. The lab **creates no `hostPath`, uses no `privileged` mode, and requires no ClusterRole**.

### 8.1. Verify Context and Namespace

Practice only on kind, minikube, or an approved lab cluster. **`LAB_CONTEXT` is a placeholder**: replace it with your verified context name rather than running that literal string. If namespace `ds-lab` already exists with someone else's resources, choose your own name and update manifests/commands consistently.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -l kubernetes.io/os=linux -o wide
kubectl --context LAB_CONTEXT get namespace ds-lab
```

`get namespace` returning `NotFound` before creation is normal. If the lab has only Windows nodes or no schedulable Linux nodes, use another suitable test environment instead of disabling existing node policies.

### 8.2. Complete Manifest

Save the following as `daemonset-safe-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ds-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-footprint
  namespace: ds-lab
  labels:
    app: node-footprint
spec:
  minReadySeconds: 5
  revisionHistoryLimit: 5
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  selector:
    matchLabels:
      app: node-footprint
  template:
    metadata:
      labels:
        app: node-footprint
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: watcher
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "node=$NODE_NAME pod=$POD_NAME rev=$LAB_REVISION"
                sleep 15
              done
          env:
            - name: LAB_REVISION
              value: "v1"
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
              memory: 48Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Security rationale:

- `automountServiceAccountToken: false` because the process only needs the node name from the Downward API.
- `runAsNonRoot` with UID/GID 65534, `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`, and `seccompProfile: RuntimeDefault` minimize process privileges.
- `readOnlyRootFilesystem: true` fits a container that only writes to stdout and creates no files.
- No `hostNetwork`, `hostPID`, `hostPath`, `privileged`, or cluster-wide API access.
- Small requests/limits are for the lab, **not recommended sizing for production agents**.

The lab omits probes because the loop only prints logs and exposes no health endpoint. `Pod Ready` here shows the container is running, **not that a production collector is fulfilling its duties**.

### 8.3. Deploy and Observe Pods on Nodes

```bash
kubectl --context LAB_CONTEXT apply -f daemonset-safe-lab.yaml
kubectl --context LAB_CONTEXT -n ds-lab rollout status daemonset/node-footprint --timeout=120s
kubectl --context LAB_CONTEXT -n ds-lab get daemonset node-footprint -o wide
kubectl --context LAB_CONTEXT -n ds-lab get pods -l app=node-footprint -o wide
kubectl --context LAB_CONTEXT get nodes -l kubernetes.io/os=linux -o wide
```

Expected: each **eligible Linux node** gets one lab Pod, with `DESIRED` and `READY` converging. A single-node cluster typically shows one Pod; clusters with control-plane taints or resource-constrained nodes may have fewer Pods than listed Linux nodes. **Do not hastily add tolerations to place Pods on intentionally protected nodes.**

```bash
kubectl --context LAB_CONTEXT -n ds-lab logs -l app=node-footprint --all-containers=true --prefix=true --tail=10
kubectl --context LAB_CONTEXT -n ds-lab describe daemonset node-footprint
kubectl --context LAB_CONTEXT -n ds-lab get events --sort-by=.metadata.creationTimestamp
```

Compare `node=<NODE>` from logs with the `NODE` column in `get pods -o wide`. Each Pod receives its node name via the Downward API without generating a token or granting `list nodes` to the Pod.

### 8.4. Monitor Resource Usage

```bash
kubectl --context LAB_CONTEXT -n ds-lab top pods
kubectl --context LAB_CONTEXT -n ds-lab get pods -l app=node-footprint -o yaml
```

`kubectl top` requires the Metrics API/metrics-server. Seeing `Metrics API not available` indicates a **missing metric source**, not a Pod failure. Use `describe`/Events and existing lab metric sources; do not install another cluster-wide agent just for this optional step.

Inspect `spec.automountServiceAccountToken` and `securityContext` on the Pod to verify the manifest took effect. Do not exec in to search for tokens or sensitive contents.

### 8.5. Update the Pod Template and Watch RollingUpdate

In the lab namespace, change an environment variable:

```bash
kubectl --context LAB_CONTEXT -n ds-lab set env daemonset/node-footprint LAB_REVISION=v2
kubectl --context LAB_CONTEXT -n ds-lab rollout status daemonset/node-footprint --timeout=120s
kubectl --context LAB_CONTEXT -n ds-lab get daemonset node-footprint -o wide
kubectl --context LAB_CONTEXT -n ds-lab get pods -l app=node-footprint -o wide
kubectl --context LAB_CONTEXT -n ds-lab logs -l app=node-footprint --all-containers=true --prefix=true --tail=10
```

Since `LAB_REVISION` is part of `spec.template`, the edit creates a new revision and the DaemonSet controller replaces Pods via `RollingUpdate`. New logs should show `rev=v2`. On a single node, there may be a brief gap without an agent Pod despite `maxUnavailable: 1`.

Check history and (optionally) practice rollback **only in the lab**:

```bash
kubectl --context LAB_CONTEXT -n ds-lab rollout history daemonset/node-footprint
kubectl --context LAB_CONTEXT -n ds-lab rollout undo daemonset/node-footprint
kubectl --context LAB_CONTEXT -n ds-lab rollout status daemonset/node-footprint --timeout=120s
```

Rollback also replaces Pods; on CNI/CSI or privileged agents, follow dedicated runbooks, monitor node by node, and never assume external data or infrastructure can be rolled back automatically.

### 8.6. Clean Up the Lab Namespace

Delete the namespace only if **`ds-lab` was created by you and contains no one else's resources**:

```bash
kubectl --context LAB_CONTEXT get namespace ds-lab
kubectl --context LAB_CONTEXT -n ds-lab get daemonsets,pods
kubectl --context LAB_CONTEXT delete namespace ds-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/ds-lab --timeout=120s
```

If using a shared namespace, delete only the `node-footprint` DaemonSet and lab resources. The lab creates no host volumes, PVs, or cloud resources. If the namespace stays `Terminating`, inspect remaining resources/finalizers before intervening.

## 9. Runbook for Diagnosing Broken or Multi-Node-Impacting DaemonSets

**Prioritize read-only commands** and align timestamps during investigation:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n ds-lab get daemonset node-footprint -o yaml
kubectl --context LAB_CONTEXT -n ds-lab get pods -l app=node-footprint -o wide
kubectl --context LAB_CONTEXT -n ds-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT get nodes -o wide
```

| Symptom | Common Possibility | Check and Remediation |
| --- | --- | --- |
| `DESIRED` lower than node count | Selector, affinity, taint, or OS/node-group differences | Verify labels, taints, and intended target scope |
| `DESIRED` right but `CURRENT` low | Scheduling, quota, admission, or Pod creation failure | `describe daemonset`, Events, node `allocatable` |
| Pod `Pending` with `FailedScheduling` | Requests exceed capacity, affinity/taint conflict | `describe pod`, requests, node pressure, and taints |
| `ImagePullBackOff` on many nodes | Registry, image/tag, or pull credentials | Pod Events and image/pull configuration |
| Low `READY`, `CrashLoopBackOff` | OOM, image/config error, readiness, or permissions | `describe pod`, `logs --previous`, container state |
| Logging drops data or latency spikes | CPU throttling, undersized buffer, outbound network error | Metrics, queue backlog, resource limits, and agent logs |
| Nodes show `MemoryPressure`/`DiskPressure` after rollout | Agent consuming excess RAM/ephemeral storage or writing host | Compare before/after resource usage, buffers, eviction, and quotas |
| Admission rejects Pod | Pod Security or policy forbids host privileges | Read error message; fix per policy rather than disabling cluster protections |
| Agent cannot read host logs | Different mount path, permissions, or runtime layout | Verify need, exact path, and read-only permissions |
| Pod absent on control-plane | Control-plane protection taint not tolerated | Evaluate whether the agent actually belongs on these nodes |
| `UP-TO-DATE` fails to converge | Rollout blocked by failing Pods or incompatible update | `rollout status`, Events, `updateStrategy`, Pod readiness |
| Multi-node networking abnormal after editing CNI DaemonSet | Network agent update affected hosts | Follow CNI runbook, isolate change window, avoid mass deletion |

To inspect a specific Pod, substitute `POD_NAME` and `CONTAINER_NAME`:

```bash
kubectl --context LAB_CONTEXT -n ds-lab describe pod POD_NAME
kubectl --context LAB_CONTEXT -n ds-lab logs pod/POD_NAME -c CONTAINER_NAME --tail=100
kubectl --context LAB_CONTEXT -n ds-lab logs pod/POD_NAME -c CONTAINER_NAME --previous --tail=100
```

`--previous` only returns logs from a prior container instance if one existed; an error before any restart is normal. Reading logs requires `get pods/log`; viewing Pods/DaemonSets/Nodes requires appropriate `get/list` permissions. On `Forbidden`, verify kubeconfig and RBAC—never grant `cluster-admin` just to read logs.

### Cluster-Wide Incident Workflow

1. Confirm context, namespace, DaemonSet name, and latest **revision**; identify which nodes started failing.
2. Cross-check `DESIRED`, `CURRENT`, `READY`, `UP-TO-DATE`, and `MISSCHEDULED`.
3. Compare a Pod on a healthy node with one on a failing node: image, resources, `securityContext`, mounts, node selectors, tolerations, logs, and Events.
4. Check blast radius onto other workloads: Node Ready, memory/disk pressure, networking, volume attachability, and API latency.
5. Decide whether config can be fixed safely, rolled back per runbook, or rollout halted; for CNI/CSI, **do not mass-delete core Pods to test**.
6. Verify recovery via both DaemonSet status **and real functionality**: logs/metrics arriving, network traffic flowing, and application workloads recovered.

## 10. Real-World Operational Scenarios

### A. Collector Consumes Excessive RAM on Every Node

A logging agent runs on 120 nodes, each Pod growing its buffer during peak hours. Some Pods OOM, and some nodes report `MemoryPressure`. Simply raising memory limits can shift the problem onto other workloads; measure buffer sizing, log rates, backpressure behavior, throughput, and requests/limits. Roll out changes via canary, validate on the busiest node, then expand.

### B. Agent Needs `/var/log` Access but Was Given Full Privileged Mode

The actual requirement is reading a few log paths. Evaluate narrow `readOnly` mounts, UID/GID, and the current runtime's log paths instead of mounting `/` or defaulting to `privileged`. Read-only mounts still grant read access to potentially sensitive data; enforce log security policies.

### C. Faulty CNI DaemonSet Update

An update breaks Pod-to-Pod networking across many nodes. Deleting CNI Pods en masse can sever recovery paths and widen the outage. Track node health, revision changes, and logs/Events, roll back node group by node group per the CNI runbook, and verify the dataplane actually recovers.

### D. DaemonSet Not Running on Control-Plane

The control plane has protective taints, so the agent runs only on workers. If monitoring requires control-plane data, carefully evaluate adding tolerations and node capacity. Never add wildcard tolerations just to make the `DESIRED` column equal the total node count.

### E. Agent Needs No API Access Yet Has a Broad ClusterRoleBinding

If a Pod only needs its node name from the Downward API, disable token automount, remove unnecessary API permissions, and review who can modify the image. When API reads are needed, grant only mandatory resources/verbs and audit RBAC changes.

## 11. Deployment Checklist and Self-Check Questions

### Pre-Wide-Rollout Checklist

| Question | What to Verify |
| --- | --- |
| Which nodes does the DaemonSet run on? | `nodeSelector`, affinity, taints, and tolerations match intended scope |
| Are total resources budgeted? | Requests across node count, capacity on smallest node, and headroom |
| Which host privileges does the agent need? | `privileged`, host namespaces, `hostPath`/`hostPort`, capabilities all justified |
| Is Kubernetes API access genuinely needed? | Dedicated ServiceAccount, token only if needed, least-privilege RBAC |
| Does Pod Security Admission allow it? | Namespace policy fits without disabling cluster protections |
| Is there a canary rollout? | Small node group and clear observation criteria |
| Is the update budget appropriate? | `maxUnavailable`/`maxSurge` and impact if a node briefly loses the agent |
| Is there a recovery plan? | Revisions, rollback, logs/metrics, and node-level runbook |
| Has actual service health been verified? | Not just `READY`, but also logging/metrics/networking/storage |

### Questions

1. **Why not set `replicas: 5` on a DaemonSet?** Because DaemonSet manages coverage by eligible nodes; it has no `spec.replicas` like a Deployment.
2. **100 nodes, each Pod requests 100m CPU: what is total CPU requested?** About 10 CPUs for that DaemonSet across 100 nodes, excluding other components.
3. **Does a Linux-only `nodeSelector` create a small canary?** Not if nearly all nodes are Linux. Select a small group of nodes with an explicit canary label.
4. **Should `operator: Exists` toleration be used by default?** No. It can expose protected nodes; tolerate only required taints.
5. **Does `privileged: false` mean a Pod cannot access multiple namespaces via the API?** No. API permissions are governed separately by ServiceAccount/RBAC.
6. **Does read-only `hostPath` guarantee data security?** No. Risks of reading logs/credentials or sensitive data remain.
7. **Pods OOM on multiple nodes: should you assign `system-node-critical` to prevent restarts?** No. Fix memory usage/limits, OOM causes, and risk to other workloads.
8. **Why might a new DaemonSet not being Ready on the control plane be expected?** Control-plane nodes may have taints/labels/affinity excluding the agent; verify the intended scope.
9. **Does `maxUnavailable: 1` guarantee zero agent downtime on a single-node cluster?** No. A temporary Pod gap can still occur during updates.
10. **Does rolling back a CNI DaemonSet automatically guarantee networking recovers?** No. Monitor actual node/dataplane health per the infrastructure runbook.

### Key Takeaways

- **DaemonSet impact scales with node count**: CPU, RAM, disk, host privileges, and rollout errors.
- **Requests/limits, node selection, tolerations, and priority must be designed together**, not tweaked haphazardly just to get Pods running.
- **Host permissions, container permissions, and Kubernetes API permissions are three separate layers**; apply least privilege and audit all three.
- **Not every DaemonSet needs `privileged`**. The lab used non-root, dropped capabilities, seccomp, read-only root filesystem, and no API token.
- **Changing a DaemonSet changes many nodes**; canary first, bound rollouts, and keep a recovery plan.
- **Monitor both desired state and actual function**: `DESIRED/READY/UPDATED` are only the first step; verify the agent actually delivers logging, networking, or storage.

A well-operated DaemonSet is not only present on the right nodes, but also **uses predictable resources, holds minimal privileges, and keeps blast radius strictly bounded**.
