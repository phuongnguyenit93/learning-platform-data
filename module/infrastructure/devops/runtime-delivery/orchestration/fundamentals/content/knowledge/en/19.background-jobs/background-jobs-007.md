# Managing Tasks Required on Every Execution Node

Some background processes must run on every node in a Kubernetes cluster rather than running with an arbitrary replica count. Common examples include log collection agents, resource monitoring agents, networking components, storage plugins, or node security processes. When the cluster adds a node, these processes must appear on the new node; when a node is removed, the corresponding Pod terminates with the node's lifecycle.

Kubernetes uses a **DaemonSet** to maintain one Pod on every node matching its selection criteria. DaemonSets fit workloads tied to node-level resources or node-scoped operations. It is not a mechanism for running an arbitrary number of workers and does not by itself guarantee a business application has a single global instance across the cluster. The number of created Pods depends on the set of eligible nodes, selectors, affinities, tolerations, and resource schedulability.

## What Problem Does DaemonSet Solve?

A Deployment maintains a desired replica count across the cluster. The scheduler places those replicas on suitable nodes, with no commitment that every node hosts a Pod. A DaemonSet has a different goal: keeping one Pod on each qualifying node.

Common use cases:

- **Log agent:** reads container or system logs from the node's filesystem and forwards them to a centralized system.
- **Node monitoring:** collects CPU, memory, filesystem, network, and hardware metrics for each node.
- **Network agent:** runs CNI components or packet-processing agents on every node per plugin architecture.
- **Storage agent:** provides the node component of a CSI driver to mount/unmount volumes.
- **Security agent:** monitors processes, configurations, or node activity according to security policies.

DaemonSets typically run in namespaces dedicated to platform components, such as `kube-system` or an operations-owned namespace. Access to the host filesystem, network namespace, devices, or API server must be scoped strictly to what the agent needs.

## DaemonSet Maintains Pods per Eligible Node

The DaemonSet controller watches the cluster's node list and the Pods managed by the DaemonSet. For each eligible node, the controller ensures a matching Pod exists. When a new qualifying node joins, the controller creates a Pod for that node. When a node is deleted, the Pod bound to that node is cleaned up along with resource lifecycle rules.

Node eligibility is determined by the Pod template's constraints, including `nodeSelector`, `nodeAffinity`, and taints/tolerations. Pods still must pass scheduling checks such as CPU/memory requests, extended resources, volumes, and other constraints. A DaemonSet cannot force a Pod onto a node that does not satisfy these requirements.

```mermaid
flowchart TD
    A[DaemonSet controller watches cluster] --> B[Read node list]
    B --> C{Node matches selector/affinity and tolerations?}
    C -->|No| D[Do not create Pod for node]
    C -->|Yes| E[Ensure DaemonSet Pod exists on node]
    E --> F[Scheduler checks resources and constraints]
    F --> G{Schedulable?}
    G -->|Yes| H[Pod assigned to node and started]
    G -->|No| I[Pod unscheduled; inspect events]
    H --> J[Agent operates on node]
    B --> K[New node appears]
    K --> C
```

For each qualifying node, a DaemonSet normally maintains one Pod. If a Pod is deleted or a container crashes, the controller and kubelet coordinate to recreate or restart it per workload lifecycle. If a node no longer matches the criteria, the DaemonSet controller can remove the Pod from that node. Changing labels or taints can therefore alter the target set of nodes.

A DaemonSet does not create a Service to distribute traffic to its Pods. If an agent exposes an administrative endpoint or internal API, you can create a separate Service with matching selectors; service discovery and load balancing are separate concerns from ensuring one Pod per node.

## Distinguishing DaemonSet, Deployment, and Job

| Controller | Primary Goal | How Pod Count Is Determined |
|---|---|---|
| Deployment | Run long-lived applications and maintain a replica count. | `spec.replicas`; the scheduler picks suitable nodes. |
| DaemonSet | Run one Pod on each eligible node. | Number of nodes matching constraints and schedulable. |
| Job | Complete a finite task. | `completions`, `parallelism`, and completion status. |
| CronJob | Create Jobs on a schedule. | Schedule and concurrency/history policies. |

For example, an API needing 6 replicas should use a Deployment. A log collector required on every Linux node should use a DaemonSet. A backup compression task that runs once and exits should use a Job. Running one worker per node merely to scale worker count is not a sufficient reason to use a DaemonSet; verify whether the worker genuinely needs access to node-local resources.

## Selecting Nodes with `nodeSelector` and Node Affinity

A DaemonSet can restrict target nodes using `nodeSelector` or `nodeAffinity`. Example of an agent running only on Linux nodes:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
```

`nodeSelector` requires the node to possess all specified label pairs. For more expressive rules, use `nodeAffinity`:

```yaml
spec:
  template:
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: node-pool
                    operator: In
                    values:
                      - observability
                      - general
```

With `requiredDuringSchedulingIgnoredDuringExecution`, the node must satisfy the criteria at scheduling time. The `IgnoredDuringExecution` part means label changes after a Pod is running do not automatically force kubelet to evict the Pod immediately; the DaemonSet controller can re-evaluate nodes and reconcile Pods toward desired state. Verify the impact when modifying labels used as selectors.

Node labels must be managed deliberately. If an agent must run on both control-plane and worker nodes, do not assume all nodes share identical labels. Inspect actual labels with `kubectl get nodes --show-labels` and write explicit rules.

## Tolerations and Node Taints

Node taints can block regular Pods from scheduling onto a node. The DaemonSet controller automatically adds certain tolerations for common node conditions so platform agents can still be created when nodes are unhealthy or cordoned. However, DaemonSets do not automatically tolerate arbitrary custom taints.

Example observability node pool with a taint:

```bash
kubectl taint nodes worker-05 dedicated=observability:NoSchedule
```

A DaemonSet intended to run on that node needs a matching toleration:

```yaml
spec:
  template:
    spec:
      tolerations:
        - key: dedicated
          operator: Equal
          value: observability
          effect: NoSchedule
```

A toleration permits a Pod to be considered for nodes carrying the matching taint; it does not force the scheduler onto those nodes. Node affinity/selectors must still match and the node must have sufficient resources.

Kubernetes automatically adds several tolerations to DaemonSet Pods, such as taints for `not-ready`, `unreachable`, `disk-pressure`, `memory-pressure`, `pid-pressure`, and `unschedulable`. A `network-unavailable` toleration may also be added in configurations like `hostNetwork` Pods. Exact lists and behavior depend on the Kubernetes version; inspect the actual Pod spec rather than assuming a DaemonSet tolerates every taint.

## Example DaemonSet for a Log Agent

The following example runs a log agent on Linux nodes matching the labels. The agent reads the host log directory read-only and declares requests/limits so the scheduler accounts for resources.

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-log-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-log-agent
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: node-log-agent
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: agent
          image: registry.example.com/observability/log-agent:1.8.0
          args:
            - --path=/host/var/log
          resources:
            requests:
              cpu: 50m
              memory: 100Mi
            limits:
              cpu: 500m
              memory: 300Mi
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

This configuration is illustrative; images, arguments, and log paths must match the actual agent. The `/var/log` path on nodes may differ depending on the operating system and container runtime configuration. If the path does not exist, `hostPath.type: Directory` causes the mount to fail; use `DirectoryOrCreate` only when auto-creating the directory on the host is acceptable.

The DaemonSet's `selector` must match labels in the Pod template. `maxUnavailable: 1` caps how many DaemonSet Pods may be unavailable during a rolling update per the update policy. On large clusters, consider a percentage value to update across slices of the node fleet.

## Impact of `hostPath`, `hostNetwork`, and Elevated Privileges

DaemonSets often integrate with the host node and may require higher privileges than standard applications. These privileges expand the blast radius if an agent is compromised or misconfigured.

| Configuration | Possible Purpose | Risks and Controls |
|---|---|---|
| `hostPath` | Read logs, runtime sockets, or host system data. | Mount only exact paths, prefer read-only, avoid mounting the entire host filesystem. |
| `hostNetwork: true` | Share the node network namespace or bind host ports. | Can conflict on ports and expose endpoints on node networks; restrict ports/interfaces. |
| `hostPID: true` | Inspect host processes for security/monitoring agents. | Exposes host process visibility; grant only when genuinely needed. |
| `privileged: true` | Access devices or perform specialized kernel/network operations. | Very broad permissions; prefer specific Linux capabilities or less-privileged designs. |
| `hostPort` | Open a fixed port on every node. | Conflicts when multiple Pods bind or another agent uses the port. |
| ServiceAccount/RBAC | Read node metadata, Pods, or cluster resources. | Grant only required API verbs and resources; never default to `cluster-admin`. |

If an agent only needs to read logs, do not enable `privileged`, `hostPID`, or `hostNetwork` out of habit. If container runtime socket access is required, mount only that exact socket and recognize that socket access can be equivalent to full control over containers on that node.

Kubernetes Secrets or credentials used to ship data externally must be injected separately for the agent, never baked into the image. Never print tokens, certificate private keys, or full environments to agent logs.

## Sizing Resources by Node Count

A DaemonSet creates a Pod on every qualifying node, so total resource consumption scales linearly with node count. If each agent requests 100m CPU and 200Mi memory, a cluster with 40 qualifying nodes needs roughly 4 CPUs and 8,000Mi of memory requests for the agent alone, excluding overhead and other containers.

When planning capacity, evaluate:

- Node counts per pool and nodes an autoscaler may add.
- Requests/limits of each agent and any accompanying sidecar containers.
- Resources reserved for kubelet, runtime, CNI/CSI, and other system agents.
- CPU/memory bursts during node startup or sudden log spikes.
- Max Pods per node, Pod IP limits, and extended resources.
- Impact when multiple DaemonSets update simultaneously or start after node reboots.

Requests set too low can starve agents of CPU/memory, dropping logs or delaying incident detection. Requests set too high shrink capacity available for business workloads and can prevent DaemonSet Pods from scheduling on smaller nodes. Measure actual usage on representative nodes and test under high node load.

## Lifecycle When Nodes Are Added, Cordoned, Drained, or Deleted

DaemonSets are tightly coupled to node lifecycles:

- **New node:** if the node satisfies selectors/affinity and tolerations, the DaemonSet controller creates the corresponding Pod.
- **Cordoned node:** the node is marked unschedulable for normal Pods. DaemonSet Pods carry a toleration for the unschedulable taint and can still be created there; this is intentional so platform agents remain present.
- **Drained node:** `kubectl drain` skips DaemonSet-managed Pods when `--ignore-daemonsets` is passed; those Pods are not evicted like regular workload Pods.
- **Node shutdown or deletion:** the Pod on the node terminates with the node; when a replacement node joins or the node returns in an eligible state, the DaemonSet ensures the matching Pod exists.
- **Node label/taint changes:** the eligible node set can shift; Pods may be created or deleted upon re-evaluation.

Draining does not relocate DaemonSet Pods to other nodes. A DaemonSet's goal is keeping one agent on every node, so every other node already has its own Pod. When a node is replaced by a new node, the controller spawns a fresh Pod on the new node.

Example draining a node for maintenance:

```bash
# View Pods on the node
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-05

# Cordon the node
kubectl cordon worker-05

# Drain regular workloads; ignore DaemonSet-managed Pods
kubectl drain worker-05 --ignore-daemonsets

# After maintenance, allow the node to accept workloads again
kubectl uncordon worker-05
```

These commands illustrate the workflow. `--ignore-daemonsets` does not delete DaemonSet Pods and does not replace checking other Pods, local data, PDBs, or PVCs. If a node is permanently deleted, the agent on that node goes away with it; an autoscaler or platform creates replacement nodes as needed.

## Updating a DaemonSet

DaemonSet supports two primary update strategies:

| Strategy | Behavior | When Appropriate |
|---|---|---|
| `RollingUpdate` | Controller replaces Pods across nodes in waves, capping unavailable Pods via `maxUnavailable`. | Controlled progressive agent updates. |
| `OnDelete` | Old Pods are replaced only after being manually deleted; controller creates new Pods from the current template. | Need manual per-node/wave control or coordination with maintenance windows. |

Configuration example:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 10%
  minReadySeconds: 10
  revisionHistoryLimit: 5
```

With `RollingUpdate`, `maxUnavailable` can be an integer or a percentage. Percentages are calculated against the desired number of DaemonSet Pods; understand rounding rules and node fleet size to avoid updating too many agents at once. `minReadySeconds` requires a Pod to remain Ready for the configured duration before being counted as Available. `revisionHistoryLimit` caps how many old ControllerRevisions are retained.

Some Kubernetes versions support `maxSurge` for DaemonSet `RollingUpdate` to create a new Pod before deleting the old Pod on a node, though availability and constraints depend on the cluster version. If used, verify the API version and release docs for your cluster; also account for two agents running briefly on one node conflicting over `hostPort`, file locks, or host resources.

Never roll out platform agents fleet-wide all at once if those agents handle networking or storage. Upgrading CNI/CSI out of order can disrupt Pod creation, volume mounts, or node communication. Follow the plugin's upgrade procedure and validate on a canary node group before expanding.

## Observing DaemonSet Status

DaemonSet status reports desired, current, Ready, updated, and misscheduled Pod counts. Common status fields:

| Status Field | Meaning |
|---|---|
| `desiredNumberScheduled` | Number of nodes where the DaemonSet wants a Pod. |
| `currentNumberScheduled` | Number of nodes currently hosting a DaemonSet Pod. |
| `numberReady` | Number of Pods currently Ready. |
| `numberAvailable` | Number of Pods Ready for at least `minReadySeconds`, if configured. |
| `numberUnavailable` | Number of Pods not yet Available. |
| `updatedNumberScheduled` | Number of Pods running the latest template revision. |
| `numberMisscheduled` | Number of Pods running on nodes no longer in the desired set. |

Inspection commands:

```bash
# List DaemonSets
kubectl get daemonsets -A

# Inspect DaemonSet status and conditions
kubectl describe daemonset node-log-agent -n observability

# Inspect agent Pods and corresponding nodes
kubectl get pods -n observability \
  -l app=node-log-agent -o wide

# Monitor rollout
kubectl rollout status daemonset/node-log-agent -n observability

# View revision history
kubectl rollout history daemonset/node-log-agent -n observability
```

If `desiredNumberScheduled` exceeds `currentNumberScheduled`, target nodes lack their corresponding Pod. If `currentNumberScheduled` is high while `numberReady` is low, Pods were created yet are unready or failing at runtime. If `numberMisscheduled` is non-zero, check labels, affinities, taints, and node statuses.

## Diagnosing a Missing DaemonSet Pod on a Node

When a node lacks an agent, check in order:

1. Is the node `Ready` and carrying the labels required by selectors/affinity?
2. Does the node have custom taints the Pod does not tolerate?
3. Does the DaemonSet selector match the Pod template and applied labels?
4. Does the node have sufficient CPU/memory, Pod capacity, and extended resources?
5. Was the Pod created yet stuck in `Pending`, `ImagePullBackOff`, `CreateContainerError`, or `CrashLoopBackOff`?
6. Do `hostPath` volumes, sockets, devices, or security context permissions exist and allow access?
7. Are the registry, network, CNI, and image pull credentials functioning?

Inspection commands:

```bash
# Inspect node labels, taints, and status
kubectl get nodes --show-labels
kubectl describe node worker-05

# Inspect DaemonSet selector, template, and status
kubectl describe daemonset node-log-agent -n observability

# Inspect Pods, nodes, and statuses
kubectl get pods -n observability \
  -l app=node-log-agent -o wide

# Inspect events and logs for a failing Pod
kubectl describe pod <pod-name> -n observability
kubectl logs <pod-name> -n observability

# Inspect recent events in the namespace
kubectl get events -n observability \
  --sort-by=.metadata.creationTimestamp
```

If no Pod was created, inspect selectors, affinity, taints, and node status. If the Pod exists yet is not running, inspect scheduling events, image pulls, mounts, and container runtime messages. Do not inspect only total DaemonSet Pod counts, since an agent can be missing on the exact node you are troubleshooting.

## Designing Readiness and Fault Tolerance for Node Agents

An agent needs health checks reflecting its ability to perform its duty. A process simply existing does not mean the agent can read host logs, reach a collector, or load configuration.

Readiness probes should confirm the agent initialized and can execute its core function. Liveness probes should detect wedged internal states recoverable via restart. Avoid tying liveness probes to an external collector endpoint; if the collector goes down, every agent on every node could restart simultaneously and lose even more logs during recovery.

For log agents, implement bounded buffers, backpressure, and policies for collector disconnects. Unbounded buffers can fill node disks. For monitoring agents, bound metric cardinality and scrape frequency. For network/storage agents, coordinate health checks with plugin upgrade workflows to avoid reporting Ready before the dataplane or mount path actually works.

## Resource Planning and Priority for Platform Agents

Because DaemonSets run across nodes, misconfigured requests or bad images can affect the entire cluster simultaneously. Make sure to:

- Set requests high enough for the scheduler to reserve capacity on the smallest planned node.
- Set limits deliberately; overly tight CPU limits throttle agents and drop events.
- Sum requests of all DaemonSets, kubelet, and workloads on every node.
- Test under log/metric spikes and when multiple agents start simultaneously after a reboot.
- Assign an appropriate `PriorityClass` if the agent is genuinely essential for node operations; avoid casually assigning `system-node-critical`.
- Avoid letting agents consume so much capacity that business workloads cannot schedule.

Networking or storage agents may warrant high priority so nodes function properly, yet priorities must align with cluster design. Preemption by high-priority Pods can evict other Pods from a node; understand the blast radius and avoid triggering capacity-shortage loops.

## Runbook for Deploying a New DaemonSet

Before deploying:

1. Confirm whether the agent truly needs to run on every node or only a subset of nodes.
2. List supported labels, taints, architectures, OSes, and node types.
3. Determine minimal `hostPath`, sockets, devices, `hostNetwork`, or special privileges.
4. Calculate requests/limits across node counts and remaining capacity.
5. Choose the namespace, ServiceAccount, and least-privilege RBAC.
6. Pin immutable image tags or digests; verify the image supports node OS/architectures.
7. Test on a representative subset of nodes, monitoring Pod Ready and agent functionality.
8. Expand selectors to remaining nodes and monitor DaemonSet status.
9. Verify logs, metrics, events, and impact on node workloads.

When updating:

1. Check the current revision, image digest, and health of all agents.
2. Read agent/plugin release notes, especially for CNI, CSI, and security agents.
3. Choose `RollingUpdate` with an appropriate `maxUnavailable`, or `OnDelete` for manual control.
4. Update an observable canary group of nodes first.
5. Monitor `updatedNumberScheduled`, `numberReady`, and `numberUnavailable`.
6. Verify real node functionality after updating, not just Pod status.
7. On failure, halt rollout and roll back the revision if the prior version remains compatible with current config/runtime.

## Common Mistakes

- Using a Deployment when the real requirement is one agent per eligible node.
- Using a DaemonSet for business workers whose scale should be independent of node count.
- Assuming DaemonSets automatically tolerate all custom taints.
- Omitting explicit node selectors/affinity, causing agents to run on unsupported nodes.
- Forgetting that Pods still require sufficient requests and must pass the scheduler.
- Mounting the entire host filesystem or enabling `privileged`/`hostPID`/`hostNetwork` unnecessarily.
- Using a single-architecture image in a multi-architecture cluster.
- Setting requests too low, starving agents under high node load.
- Upgrading CNI/CSI all at once without following plugin procedures.
- Expecting `kubectl drain` to delete or relocate DaemonSet Pods like regular Pods.
- Assuming `cordon` blocks all new Pods, including DaemonSet Pods with the `unschedulable` toleration.
- Checking only total Pod count without verifying which node lacks an agent.

## Remember

A DaemonSet maintains one Pod on every node matching its selectors, affinity, and tolerations. It fits log agents, monitoring agents, network/storage plugins, and node-management daemons. Deployments manage arbitrary replica counts, whereas DaemonSets bind Pod placement to eligible nodes.

In operations, verify labels/taints, resources, host access, and least privilege; understand behavior when nodes join, are cordoned, drained, or deleted; roll out updates in waves and verify Ready status on every node. A DaemonSet does not replace Services, Jobs, or membership management for stateful applications. For reliable cluster self-healing, agents need proper node placement alongside health checks, resource sizing, and controlled update procedures.
