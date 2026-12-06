# RollingUpdate and OnDelete Strategies

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, we explore how Kubernetes orchestrates workloads from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—while practicing deploying, updating, monitoring, and troubleshooting based on **desired state** and **safe operational** principles. In the **DaemonSet** chapter, this lesson focuses on a critical decision when changing an agent running across multiple nodes: **update automatically step by step, or update Pods only when the operator permits deleting old Pods?**

After this lesson, you can:

1. Explain how a DaemonSet selects **eligible nodes** to maintain Pods and distinguish it from Deployment/ReplicaSet.
2. Describe how `updateStrategy.type: RollingUpdate` and `OnDelete` behave, especially when modifying `spec.template`.
3. Understand `maxUnavailable`, `maxSurge`, `minReadySeconds`, and their impact on agent availability on each node.
4. Practice updating a DaemonSet automatically and then switching to manual updates; observe `desiredNumberScheduled`, `updatedNumberScheduled`, and `numberReady`.
5. Read rollout progress, revision history, Pod/Node conditions, scheduler/kubelet events, and handle broken updates without disrupting the entire cluster.

> **Operational Warning:** DaemonSets are often used for logging, monitoring, networking, storage, or security agents. A bad change can affect **every eligible node**, not just a single service. The commands modifying DaemonSets below are strictly for an **authorized lab cluster**—never run them against production CNI, CSI, log agents, or system DaemonSets.

## 1. What Does a DaemonSet Do?

A **DaemonSet** is a controller that ensures **each eligible node** runs one Pod of the corresponding workload (excluding transient windows, such as rollouts with surge). When a matching node joins the cluster, the controller creates a Pod to run on that node; when a node leaves the cluster or is no longer eligible, the controller adjusts the Pod set to match the desired state.

Typical use cases:

- Collecting logs or metrics from each node.
- Running host observability, runtime security, or compliance-checking agents.
- Running certain networking, DNS/node-cache, or storage node plugin components.
- Running an internal daemon where **each node** needs one instance.

DaemonSet **does not use `spec.replicas`** for operators to pick a Pod count like a Deployment. The desired Pod count is derived from the **selected set of nodes** via labels/affinity, taints/tolerations, and related constraints.

```mermaid
flowchart TB
    DS["DaemonSet node-agent\nPod template and updateStrategy"]
    N1["Node worker-a\neligible"]
    N2["Node worker-b\neligible"]
    N3["Node worker-c\nineligible by nodeSelector/taint"]
    DS -->|"maintains Pod"| P1["node-agent-... on worker-a"]
    DS -->|"maintains Pod"| P2["node-agent-... on worker-b"]
    P1 --> N1
    P2 --> N2
    DS -.->|"does not create Pod"| N3
```

### 1.1. “Every Node” Does Not Mean “Every Node Regardless of Conditions”

A DaemonSet can select only Linux nodes via `nodeSelector`, require specific hardware via node affinity, or avoid nodes carrying taints the Pod does not tolerate. DaemonSet Pods automatically receive **several system tolerations** from Kubernetes to operate in special node states, but that does not mean they automatically bypass every custom taint.

In modern Kubernetes, the DaemonSet controller creates Pods targeting eligible nodes and the scheduler participates in binding Pods to the right nodes. Scheduling, admission, image pulling, volume mounting, and readiness checks can still fail.

**Counting Pods first and inferring node counts is error-prone.** Cross-check:

```bash
kubectl get nodes -o wide
kubectl get daemonsets -A -o wide
kubectl describe daemonset NAME -n NAMESPACE
```

Inspect node selectors, tolerations, eligible node count, and Pods per node. System DaemonSets in `kube-system` should only be viewed read-only while learning.

## 2. What Triggers a New Rollout?

A DaemonSet contains `spec.template`, i.e., the **Pod template** holding Pod metadata and container configuration. When the template changes, the DaemonSet controller detects that existing Pods no longer match the new template. The **update strategy** dictates how the controller handles those old Pods.

Examples of Pod template changes:

- Changing container image/tag/digest.
- Changing environment variables, command/args, requests/limits, or probes.
- Adding/editing an annotation inside `spec.template.metadata.annotations`.
- Changing mounts/volumes or `securityContext` of the Pod template.

Examples that do **not** trigger a rollout on their own:

- Editing only `metadata.labels` or `metadata.annotations` on the **DaemonSet object**, outside the Pod template.
- Changing display notes/documentation outside the API, such as editing a runbook.
- Changing `updateStrategy` without changing the template: this alters the **policy for handling Pods that need updating**, without itself creating a new Pod template revision.

**Distinguishing the two metadata locations:**

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent
  annotations:
    example.com/change-ticket: "CHG-2001"  # On the DaemonSet object
spec:
  selector:
    matchLabels:
      app: node-agent
  template:
    metadata:
      labels:
        app: node-agent
      annotations:
        example.com/agent-revision: "v2"    # On the Pod template
    spec:
      containers:
        - name: agent
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 3600"]
```

The snippet above is only a minimal manifest illustrating field locations; it lacks full operational settings. Editing an annotation on the **Pod template** modifies the template and can trigger a rollout; editing an annotation in `DaemonSet.metadata` does not do so by default.

### 2.1. How Does a DaemonSet Track History?

DaemonSet uses **ControllerRevision** records to maintain template revision history; it **does not create ReplicaSets** like a Deployment. You can inspect this via:

```bash
kubectl rollout history daemonset/node-agent -n daemonset-lab
kubectl get controllerrevisions -n daemonset-lab
```

History must actually exist to roll back. `revisionHistoryLimit` bounds how many old revisions are retained per controller policy; do not treat `ControllerRevision` as a backup for ConfigMaps/Secrets, data, or node infrastructure.

## 3. RollingUpdate: Controller Replaces Pods Step by Step

`RollingUpdate` is the **default strategy** of a DaemonSet. When the Pod template changes, the DaemonSet controller automatically replaces old Pods with new Pods within availability limits and, if configured, surge limits.

Configuration example:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  minReadySeconds: 5
```

**Meaning:**

- `maxUnavailable`: maximum number of **desired nodes/DaemonSet Pods** permitted to be unavailable during the rolling update. Can be an integer or percentage; for percentages, Kubernetes rounds per controller rules.
- `maxSurge`: number of DaemonSet Pods **above the desired node count** that may be created during an update. Setting this greater than 0 allows some nodes to temporarily run **both the old and new Pods**.
- `minReadySeconds`: a Pod must stay continuously `Ready` for this duration before counting as `Available` under relevant conditions.

If unspecified, defaults are typically `maxUnavailable: 1` and `maxSurge: 0`. `maxUnavailable` and `maxSurge` **cannot both be 0 simultaneously**; if both were 0, Pod replacement could not make progress in either direction.

### 3.1. RollingUpdate with `maxSurge: 0`

When surge is disallowed, to replace a Pod on a node, the controller must generally terminate the old Pod before the new Pod can run on that node. The `maxUnavailable` limit controls how many nodes undergo this disruption window during the rollout.

```text
Three eligible nodes: worker-a, worker-b, worker-c
RollingUpdate: maxUnavailable=1, maxSurge=0

Initially:
worker-a  agent v1 [Ready]
worker-b  agent v1 [Ready]
worker-c  agent v1 [Ready]

During transition:
worker-a  agent v1 [deleted] -> agent v2 [Starting] -> [Ready]
worker-b  agent v1 [Ready]
worker-c  agent v1 [Ready]

Next:
worker-a  agent v2 [Ready]
worker-b  agent v1 [deleted] -> agent v2 ...
worker-c  agent v1 [Ready]
```

This is an **illustrative diagram**, not a guarantee of node ordering. The controller can pick nodes in its own order; scheduling, image pull, and readiness times vary.

For critical node agents, the gap without an agent while replacing the old Pod with the new one can cause **temporary monitoring loss** or degraded functionality. For example, if it is a vital network component, you need a dedicated update plan and recovery strategy; do not assume `RollingUpdate` automatically means zero downtime.

### 3.2. RollingUpdate with `maxSurge` Greater Than 0

Example:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
```

With appropriate configuration, the controller can create the **new Pod** on a node **before** terminating the old Pod; once the new Pod is available, the old Pod is cleaned up. The benefit is reducing agent downtime gaps on nodes; the cost is **temporarily consuming resources for two Pods on the same node**.

```mermaid
flowchart LR
    A["Node: Pod agent v1 Ready"] --> B["Create agent v2 on same node\nif eligible"]
    B --> C["Wait for agent v2 Ready / Available"]
    C --> D["Terminate agent v1"]
    D --> E["Only agent v2 remains"]
```

**Do not enable surge mechanically.** Many daemons use `hostNetwork`, `hostPort`, exclusive sockets or lock files, node-level mounts, or allow only one process to manage a resource. Two instances running on one node can:

- Compete for the same port or endpoint.
- Write to the same file/socket and corrupt state.
- Exceed memory/CPU or attach/mount limits.
- Process the same event twice, causing duplicate logs, metrics, or side effects.
- Conflict while managing iptables/eBPF, devices, kernel modules, or host configuration.

`maxSurge` is supported in modern Kubernetes versions; verify API server/kubelet compatibility and application behavior before using it. For specialized CNI/CSI agents, follow the vendor's runbook; **being able to create a new Pod does not prove concurrent execution is safe**.

### 3.3. Reading RollingUpdate Rollout Status

```bash
kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl describe daemonset node-agent -n daemonset-lab
kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s
```

`rollout status` waits until the DaemonSet reaches updated conditions per controller status. A successful exit **is not** an end-to-end test for the agent: a Ready Pod might still fail to ship logs, fail to collect metrics, or fail to process required node data.

## 4. OnDelete: Replace Old Pods Only When Deleted

`OnDelete` is a strategy that **does not automatically replace existing Pods just because the Pod template changed**:

```yaml
spec:
  updateStrategy:
    type: OnDelete
```

When an operator updates the image, env, or another field in `spec.template`:

1. The API server records the new Pod template on the DaemonSet.
2. The DaemonSet controller **does not automatically delete old Pods** merely to update the template.
3. Existing Pods keep running with their previously created configuration unless something else causes them to be replaced.
4. When **an old Pod is deleted** (or lost for another reason), the controller creates a replacement Pod on the eligible node using the **latest template**.
5. When a new eligible node appears, the Pod created on that node also uses the **current template**, which may differ from older Pods still running.

Therefore, with `OnDelete`, **multiple agent versions may exist across nodes** during transitions. This provides manual control while introducing version-drift risk that must be tracked.

### 4.1. Comparing RollingUpdate and OnDelete

| Criterion | RollingUpdate | OnDelete |
| --- | --- | --- |
| When `spec.template` changes | Controller **automatically** replaces Pods per policy | Old Pods are **not automatically replaced** solely because the template changed |
| Pace control | `maxUnavailable`/`maxSurge` with readiness/availability | Operator or automation decides **which Pod to delete, and when** |
| New node joins | Pod uses current template | Pod uses current template |
| Updating node subsets | Indirectly via node eligibility or rollout workflow | Can selectively pick Pods/nodes to delete; requires a clear runbook |
| Major risk | Broken Pod template spreads across many nodes during rollout | Mixed versions linger long term; mistakes deleting the wrong Pod |
| Completion check | `rollout status` and updated/available Pod counts | Must verify every node and proactively replace all old Pods |
| Best suited when | Agent tolerates automated replacement, has clear readiness, and tolerates bounded disruption | Sensitive agent requiring per-node approval or controlled maintenance windows |

**OnDelete is not a DaemonSet `pause`.** `kubectl rollout pause` is for controllers supporting pause (typically Deployment), **not a way to pause a DaemonSet**. Switching a DaemonSet to `OnDelete` applies `OnDelete` behavior to future Pod template changes; it does not roll back or undo Pods already updated earlier.

### 4.2. Common Pitfalls When Observing OnDelete

`kubectl get daemonset` can still report `DESIRED`, `CURRENT`, and `READY` all equal to the desired node count even while **Pods on some nodes still run the old template**. Check `UPDATED`/`updatedNumberScheduled` and actual Pod specs separately.

A `kubectl rollout status` command can also **wait until timeout** (per `--timeout`) while old Pods remain, because `OnDelete` does not replace them automatically to make progress. A timeout here can be the **expected consequence of a manual strategy**, not a scheduler bug.

If you plan to use `OnDelete` to update a specific group of nodes, keep a verification table:

- Which nodes are already on the updated version?
- Which nodes still have old Pods?
- Do readiness and agent health meet criteria?
- Are there any error signs in logs, networking, metrics, or storage?
- Is it safe to proceed to the next node?

## 5. Fields and Metrics to Understand When Monitoring

`DaemonSet.status` provides several counters to read together:

| Field | Question | Interpretation |
| --- | --- | --- |
| `desiredNumberScheduled` | How many nodes did the DaemonSet determine need a Pod? | Target per node conditions and selector |
| `currentNumberScheduled` | How many desired nodes already have a DaemonSet Pod? | Does not imply Pods are Ready or updated |
| `updatedNumberScheduled` | How many desired nodes have a Pod on the current Pod template? | Most important when using OnDelete and tracking rollouts |
| `numberReady` | How many nodes have a Ready DaemonSet Pod? | Basic health check; does not prove agent business functionality |
| `numberAvailable` | How many Pods/nodes count as available per readiness criteria? | Can be affected by `minReadySeconds` |
| `numberUnavailable` | How many desired nodes do not yet have an available Pod? | Tied to rollout budget and disruption |
| `numberMisscheduled` | Are there DaemonSet Pods on nodes no longer in the desired set? | May happen when labels/taints/node eligibility change |
| `observedGeneration` | Which spec version has the controller observed? | If lower than `metadata.generation`, status may lag behind the new spec |

Direct queries:

```bash
kubectl get daemonset node-agent -n daemonset-lab -o yaml

kubectl get daemonset node-agent -n daemonset-lab \
  -o jsonpath='{.status.desiredNumberScheduled}{" desired; "}{.status.updatedNumberScheduled}{" updated; "}{.status.numberReady}{" ready; "}{.status.numberAvailable}{" available\n"}'

kubectl get pods -n daemonset-lab -l app=node-agent -o wide
```

**Be careful with instantaneous readings:** Status updates asynchronously. While switching strategies or adding/removing nodes, counters can temporarily diverge from what you calculate from a `kubectl get nodes` snapshot. If `observedGeneration` has not caught up, wait and re-check before concluding the controller is stuck.

## 6. Choosing Rollout Parameters Based on Risk

### 6.1. `maxUnavailable`: Trading Speed for Disruption Level

Suppose a DaemonSet has 20 eligible nodes:

- `maxUnavailable: 1`: typically limits to at most one node unavailable due to rolling update at a time; suits cautious rollouts.
- `maxUnavailable: "20%"`: budget corresponds to at most four nodes in this 20-node example; rollout can be faster, but the blast radius is larger if the new Pod fails.
- `maxUnavailable: 0` and `maxSurge: 1`: prioritizes getting the new Pod available before replacing the old one, but requires an agent safe for overlap and sufficient node capacity.

Percentages are rounded according to Kubernetes rules. Check the **actual desired node count** at rollout time, as `nodeSelector`/taints can alter the node set.

Do not pick a large number merely to speed up logging/security/CSI upgrades without measuring impact. Conversely, `maxUnavailable: 1` on large clusters can prolong rollouts; balance maintenance duration against service reliability and simultaneous-failure risk.

### 6.2. `maxSurge`: Reducing Gaps at Higher Cost

Surge helps when two agent versions **can run side by side** without violating resource, port, or socket constraints. For instance, a read-only node metrics exporter tolerates surge more easily than a daemon holding exclusive ownership of a device. Even then, creating an extra Pod can fail if nodes are near memory/CPU limits or namespace quotas disallow it.

If enabling surge leaves new Pods `Pending`, **do not immediately force-delete old Pods** to free up space, especially for CNI/CSI. Inspect Events, requests/limits, host ports, and application constraints; adjust the strategy per your runbook.

### 6.3. `minReadySeconds` and Readiness Probes

When `minReadySeconds: 10`, a Pod must remain continuously Ready for at least 10 seconds before counting as available in DaemonSet semantics. The readiness probe should check a meaningful condition:

- For a log collector: can the agent read source paths and process its queue?
- For an exporter: does the metrics endpoint respond adequately?
- For a network agent: does the health endpoint reflect the required dataplane?

Readiness cannot guarantee every node agent function is healthy. A Pod returning HTTP 200 while no longer shipping logs can still look “green”; use dashboards, logs, and specialized checks.

## 7. Lab A — RollingUpdate a DaemonSet Without Host Privileges

The lab runs BusyBox in a loop printing logs with the node name. It **does not mount hostPath**, requires no `privileged` mode, and touches neither CNI/CSI nor host filesystems. The goal is observing controller behavior, not building a production agent.

### 7.1. Prerequisites

- A lab cluster with at least one Linux worker node able to run Pods and pull `busybox:1.36`.
- `kubectl` configured for the right context; permissions to create/delete namespaces and DaemonSets.
- Nodes with sufficient resources; inspect taints if Pods are not scheduled. If the cluster has only a control-plane node with default taints, the demo DaemonSet may have zero eligible Pods; do not add broad tolerations just to demo on the control plane.
- Create namespace `daemonset-lab` only if that name is not already used by someone else; never delete shared namespaces.

Check:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl auth can-i create daemonsets.apps -n default

kubectl create namespace daemonset-lab
```

### 7.2. Write the Manifest

Create `daemonset-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent
  namespace: daemonset-lab
  labels:
    app: node-agent
spec:
  revisionHistoryLimit: 5
  minReadySeconds: 3
  selector:
    matchLabels:
      app: node-agent
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  template:
    metadata:
      labels:
        app: node-agent
      annotations:
        example.com/lab-description: "DaemonSet rollout experiment"
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      terminationGracePeriodSeconds: 20
      containers:
        - name: agent
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              trap 'echo "SIGTERM received"; exit 0' TERM INT
              echo ready > /tmp/ready
              while true; do
                echo "node=$NODE_NAME agent heartbeat"
                sleep 10
              done
          env:
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/ready"]
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "24Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Explanation:

1. `nodeSelector` filters for Linux nodes; taints/tolerations and actual scheduling still decide whether Pods can run.
2. `maxUnavailable: 1`, `maxSurge: 0` perform a cautious update, replacing Pods one by one without running two agent Pods simultaneously on one node.
3. `NODE_NAME` comes from the **Downward API**, letting logs identify which node the Pod runs on without granting Kubernetes API access inside the container.
4. `readinessProbe` checks a local marker file. It is **only suitable for this lab**, not a real health check for logging/network agents.
5. Small resource requests keep the lab lightweight, though total Pod usage still scales with eligible node count.

### 7.3. Apply the Manifest and Verify Each Eligible Node Has a Pod

```bash
kubectl apply -f daemonset-demo.yaml

kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s

kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl describe daemonset node-agent -n daemonset-lab
```

Compare each Pod's `NODE` column against eligible nodes. If the DaemonSet shows `DESIRED=0`, inspect `nodeSelector`, taints, worker nodes, and node eligibility before judging the rollout command.

View logs of **one** actual Pod:

```bash
kubectl get pods -n daemonset-lab -l app=node-agent
kubectl logs POD_NAME -n daemonset-lab -c agent --tail=20
```

Replace `POD_NAME` with an observed Pod name; logs will print `node=... agent heartbeat`. This only proves the container is running, not whether a production agent is fulfilling its duties.

### 7.4. Trigger a RollingUpdate by Changing the Pod Template

`kubectl set env` is a simple way to modify the Pod template while keeping the same image:

```bash
kubectl set env daemonset/node-agent \
  -n daemonset-lab AGENT_REVISION=v2

kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s

kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl rollout history daemonset/node-agent -n daemonset-lab
```

Because `RollingUpdate` is active, the controller gradually replaces Pods running the old template with Pods having `AGENT_REVISION=v2`. You can open another terminal to watch:

```bash
kubectl get pods -n daemonset-lab -l app=node-agent -w -o wide
```

Stop watching with **Ctrl+C**. If the cluster has only one worker node, Pod replacement may finish too fast to observe multiple steps; that does not change the meaning of the strategy.

To inspect the version in an actual Pod template, replace `POD_NAME`:

```bash
kubectl describe pod POD_NAME -n daemonset-lab
kubectl get daemonset node-agent -n daemonset-lab -o yaml
```

Compare `Environment`/`AGENT_REVISION` on the Pod with `spec.template.spec.containers` in the DaemonSet; verify `updatedNumberScheduled` equals `desiredNumberScheduled` after rollout.

## 8. Lab B — Switching to OnDelete and Updating Pods Individually

Start this only after completing Lab A, with the agent currently on env version `v2` and working inside namespace `daemonset-lab`.

### 8.1. Change Strategy Without Deleting Pods

Switch the DaemonSet to `OnDelete`:

```bash
kubectl patch daemonset node-agent -n daemonset-lab \
  --type=merge \
  -p '{"spec":{"updateStrategy":{"type":"OnDelete","rollingUpdate":null}}}'

kubectl get daemonset node-agent -n daemonset-lab \
  -o jsonpath='{.spec.updateStrategy.type}{"\n"}'
```

Setting `rollingUpdate: null` in the merge patch removes `RollingUpdate`-specific fields when switching to `OnDelete`. In a full YAML manifest, simply set `updateStrategy.type: OnDelete` and omit `rollingUpdate`.

When only the strategy changes **without** modifying the template, running Pods do not need to be replaced solely for that action.

### 8.2. Edit the Pod Template Under OnDelete

```bash
kubectl set env daemonset/node-agent \
  -n daemonset-lab AGENT_REVISION=v3

kubectl get daemonset node-agent -n daemonset-lab \
  -o jsonpath='{.spec.updateStrategy.type}{"\t"}{.status.updatedNumberScheduled}{" updated / "}{.status.desiredNumberScheduled}{" desired\n"}'

kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl rollout history daemonset/node-agent -n daemonset-lab
```

Expected observations:

- The DaemonSet Pod template has `AGENT_REVISION=v3`.
- **Existing Pods still use `AGENT_REVISION=v2`** because `OnDelete` does not replace them automatically.
- `updatedNumberScheduled` may be **less than** `desiredNumberScheduled` until old Pods are replaced.

If a Pod crashes/is lost right now, the controller can recreate it with the `v3` template **without manual deletion**. Thus `OnDelete` does not guarantee preserving 100% of old Pods across all failure types.

### 8.3. Authorize Updating One Node by Deleting Only the Lab Pod

List Pod names and nodes first:

```bash
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
```

Choose **one Pod created by the lab DaemonSet**, note its node in the `NODE` column, and then run:

```bash
# Run ONLY against the node-agent DaemonSet Pod in the lab namespace
kubectl delete pod POD_NAME -n daemonset-lab --wait=true

kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl describe daemonset node-agent -n daemonset-lab
```

The controller creates a replacement Pod on the eligible node using the `v3` Pod template. Other undeleted Pods may still be running `v2`. **Do not run `kubectl delete pods --all` or broad selectors** to simulate `OnDelete` in clusters with system components. Do not force-delete Pods to “hurry up” the controller when a node/network is failing.

Verify the new Pod on that node is Ready with `AGENT_REVISION=v3` before considering proceeding. When updating all nodes **with OnDelete**, a maintenance procedure should go node by node from a list, delete the corresponding Pod, wait for the replacement to be ready, and verify actual health before moving on.

### 8.4. Switch Back to RollingUpdate to Update Remaining Old Pods

In the lab, instead of manually deleting every remaining Pod, you can switch back to the automated strategy:

```bash
kubectl patch daemonset node-agent -n daemonset-lab \
  --type=merge \
  -p '{"spec":{"updateStrategy":{"type":"RollingUpdate","rollingUpdate":{"maxUnavailable":1,"maxSurge":0}}}}'

kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s

kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
```

Upon switching back to `RollingUpdate`, the controller processes Pods not matching the latest template within the configured budget. If the lab only had one node and its Pod was already manually replaced in the previous step, there may be **no old Pods left** to update; that is a valid outcome.

**Do not perform this on a production agent** without inspecting remaining nodes and verifying the safety of the new template. Switching to `RollingUpdate` authorizes the controller to proceed automatically across all unchanged nodes.

## 9. Checking History, Restart, and Rollback

### 9.1. Rollout History and Undo

DaemonSets support inspecting rollout history:

```bash
kubectl rollout history daemonset/node-agent -n daemonset-lab
kubectl rollout history daemonset/node-agent \
  -n daemonset-lab --revision=2
```

Revision `2` is just an **example**; read actual revision numbers before querying or rolling back. When a new Pod template causes errors, you may consider:

```bash
kubectl rollout undo daemonset/node-agent -n daemonset-lab
kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s
```

`rollout undo` reverts the DaemonSet to the **Pod template** of a previous revision, if that revision is still retained. **Pod replacement behavior after undo still follows the current `updateStrategy`.** If the DaemonSet is set to `OnDelete`, reverting the template to an older version **does not automatically force** all running Pods to be replaced; you must verify each Pod or deliberately switch strategies.

Rollback does not restore resources outside the Pod template: ConfigMaps, Secrets, NetworkPolicies, Services, node configuration, stored data, or CNI/CSI infrastructure. If GitOps/Helm/another controller is managing it, the source of truth may re-apply the broken template after a manual undo.

### 9.2. Rollout Restart vs. Undo

```bash
kubectl rollout restart daemonset/node-agent -n daemonset-lab
```

`restart` updates the Pod template (typically via a timestamp annotation) to trigger a Pod replacement under the current strategy. It does **not** select an image from an earlier revision. With `RollingUpdate`, Pods are replaced gradually; with `OnDelete`, old Pods are not deleted automatically just because the template changed.

Do not use `rollout restart` on logging/CNI/CSI daemons just to “see if the error goes away”: the impact can spread across every eligible node.

## 10. When to Choose RollingUpdate, OnDelete, or Node Pool Adjustments?

### 10.1. Agents Safe for Per-Pod Replacement

A small, read-only metrics exporter with clear readiness/telemetry and no exclusive locks fits `RollingUpdate` with low `maxUnavailable`. If overlap is supported and capacity is sufficient, consider `maxSurge`. Before going to production, test image errors, restarts, and drains on lab nodes.

### 10.2. Agents Replaced Only After Per-Node Verification

A daemon with deep host impact or serving critical components may need `OnDelete` with a structured workflow:

1. Select an approved node.
2. Confirm redundancy and maintenance window.
3. Identify the exact Pod on that node.
4. Delete the old Pod in a controlled manner and wait for the replacement.
5. Verify agent functionality and node health.
6. Record the updated revision/node before moving to the next node.

**OnDelete only provides the API mechanism**; it does not perform testing, approvals, or data protection automatically.

### 10.3. Updating by Node Groups

In large clusters or multi-zone topologies, you can use node labels/affinity, separate pools, or multiple DaemonSets with **non-overlapping** selectors, depending on architecture and governance. Control who can edit node labels and prevent a node from accidentally running **two copies of an agent** or none at all.

Merely changing `nodeSelector` can cause a DaemonSet to create/delete Pods across many nodes—it is not a “zero-impact” canary mechanism. For CNI/CSI or foundational node agents, follow the upgrade instructions provided by that system.

### 10.4. Decision Matrix

| Criterion | RollingUpdate | OnDelete |
| --- | --- | --- |
| Tolerates brief disruption on a few nodes | Yes, within controlled budget | Can proactively pick nodes/maintenance windows |
| Needs controller to auto-complete rollout | Suitable | Unsuitable without external automation deleting old Pods |
| Needs per-node approval | Requires additional orchestration tooling | Better suited |
| Wants uniform version across all nodes during updates | Achievable once rollout completes; transition still mixes versions | Mixed versions may persist if nodes are missed |
| Can run two agents on the same node | May consider `maxSurge > 0` | Not a built-in feature of OnDelete |
| Needs to limit blast radius if agent breaks | Choose low `maxUnavailable`, monitor, and roll back | Update selectively node by node, monitor |

## 11. Diagnosing When a DaemonSet Rollout Does Not Complete

### 11.1. Investigation Order

Start with **read-only** commands:

```bash
kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl describe daemonset node-agent -n daemonset-lab
kubectl get daemonset node-agent -n daemonset-lab -o yaml
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl get events -n daemonset-lab \
  --sort-by=.metadata.creationTimestamp
kubectl get nodes --show-labels
```

Once a Pod appears, inspect a specific Pod:

```bash
kubectl describe pod POD_NAME -n daemonset-lab
kubectl logs POD_NAME -n daemonset-lab -c agent --tail=100
kubectl get pod POD_NAME -n daemonset-lab -o yaml
```

When investigating production, do not print Secrets/tokens or sensitive details to public logs. Viewing `-o yaml` can expose environment variables or sensitive configs if pasted unredacted into insecure channels.

### 11.2. Symptom Table

| Symptom | Common Cause | Verification and Action |
| --- | --- | --- |
| `DESIRED=0` despite cluster having nodes | `nodeSelector`/node affinity mismatch, or untolerated taint | Inspect node labels, taints, Pod template, and eligibility rules |
| `DESIRED > CURRENT` | Pod not created/bound yet, ineligible node, or admission error | `describe daemonset`, Events, scheduler, quota, and RBAC/admission |
| Pod `Pending` | Insufficient resources, node/taint constraints, image/volume, or `hostPort` | `describe pod`, `FailedScheduling`, CSI/CNI/port constraints |
| RollingUpdate stalled at one Pod | New Pod not Ready/Available and `maxUnavailable` budget exhausted | Inspect readiness, startup, image pull, and node health |
| `ImagePullBackOff` on multiple nodes | Wrong tag/digest, registry auth, or node networking | Check template image, Events, pull secret; fix template and roll out again |
| `CrashLoopBackOff` after upgrade | Bad command/env/config/permissions/liveness | Inspect `logs --previous`, container state, resources, and probes |
| `updatedNumberScheduled < desiredNumberScheduled`, Pods still Ready | `OnDelete` has old Pods remaining, or `RollingUpdate` unfinished | Check strategy and each Pod's revision, not only the READY column |
| Env changed under `OnDelete` but Pods unchanged | Expected `OnDelete` behavior | Selectively delete lab Pod or execute node-by-node plan |
| Rollout times out | Pods not updated/available, failing readiness, or `OnDelete` waiting for old Pods | Read status, events, template, strategy, and node eligibility |
| Surge causes new Pods to be `Pending` | Insufficient CPU/memory, or `hostPort`/socket/volume forbids two Pods | Inspect capacity and agent characteristics; disable/reduce surge if unsafe |
| New node lacks agent | Node unselected, tainted, image pull, admission, or scheduler | `get nodes --show-labels`, `describe node/pod/daemonset` |
| Pod present on an unselected node | Node labels/taints changed, status not reconciled yet, or old Pod terminating | Check `numberMisscheduled` and controller events |

### 11.3. Rollout Stuck After Strategy Change

A classic scenario:

1. DaemonSet was on `RollingUpdate` and some Pods moved to the new version.
2. Operator switched to `OnDelete` while old Pods still existed.
3. Thereafter `kubectl rollout status` hangs because `updatedNumberScheduled` remains low.

The fix is not deleting all Pods immediately. Identify **which version is running on which node**, the stability of the new agent, maintenance windows, and why the strategy was changed. If you want automated completion, decide to switch back to `RollingUpdate` with a safe budget; if doing selective validation, continue `OnDelete` via the node checklist and health checks.

### 11.4. Node Drain and DaemonSet

`kubectl drain` usually requires special handling for DaemonSet-managed Pods. The `--ignore-daemonsets` option lets drain skip DaemonSet Pods that cannot be deleted via standard drain eviction; **it does not mean DaemonSet Pods were evicted or the agent stopped**.

Therefore, do not use drain as a shortcut to replace all DaemonSet Pods to trigger `OnDelete`. Node maintenance, CNI/CSI drivers, Pod eviction, system services, and agent execution on cordoned nodes must follow infrastructure runbooks.

## 12. Deployment Safety and Incident Recovery

A DaemonSet update directly affects the infrastructure running applications. Before modifying critical environments:

1. **Identify the agent and blast radius.** For a log collector, risk may be telemetry loss; for CNI/CSI, risk may be loss of networking/volume mounts across many nodes.
2. **Confirm source of truth.** Inspect current template, Git/Helm/Operator, image digest, registry, Secrets/ConfigMaps, and target revision.
3. **Check node conditions.** List eligible nodes, taints/labels, OS/arch, resource capacity, and zone distribution.
4. **Verify overlap safety.** Enable surge only if the agent has no port/socket/lock contention and does not interfere with devices.
5. **Choose an explicit strategy.** `RollingUpdate` with a small budget or per-node `OnDelete`; have a plan for stuck Pods and finite timeouts.
6. **Design useful health signals.** Pod readiness, agent functionality, node metrics, log shipping/CSI/CNI metrics, and SLO alerts.
7. **Minimize privileges.** If the agent requires `hostPath`/`privileged`/`hostNetwork`, carefully review privileges and Pod Security Admission. This lab requires no host privileges at all.
8. **Monitor during and after rollout.** `updatedNumberScheduled`, `numberReady`, `numberAvailable`, Events, application error rates, and infrastructure availability.
9. **Recover deliberately.** Roll back to a retained template revision or apply a verified manifest; restore ConfigMaps/Secrets/underlying dependencies separately if the fault lies outside the template.
10. **Synchronize changes.** GitOps/Helm can overwrite manual `kubectl set env`/`undo`. After an incident, update the desired-state source to prevent regressions.

**Do not treat DaemonSet rollout completion as proof the cluster is healthy.** CNI/CSI or security agents can report ready while still misbehaving functionally. Run domain-appropriate tests for the agent type: network connectivity, volume attach/mount, metrics scraping, log ingestion, and checks across node types.

## 13. Cleaning Up Within Lab Scope

After completing the exercises and confirming namespace `daemonset-lab` **was created exclusively by you**, you can delete the DaemonSet and then the namespace:

```bash
kubectl delete daemonset node-agent -n daemonset-lab
kubectl delete namespace daemonset-lab
```

If the namespace is shared, **do not delete the namespace**; clean up only the lab DaemonSet when authorized. Deleting a namespace deletes all namespaced resources inside it, potentially impacting PVCs, Secrets, or other workloads. Do not use broad selectors or names resembling system DaemonSets during cleanup.

## 14. Self-Check Questions

1. Why does a DaemonSet lack `spec.replicas` like a Deployment yet still have `desiredNumberScheduled`?
2. If you edit `DaemonSet.metadata.annotations` without editing `spec.template`, will the DaemonSet definitely create new Pods?
3. How does default `RollingUpdate` handle replacing Pods across nodes?
4. How do `maxUnavailable: 1` and `maxSurge: 0` differ from `maxUnavailable: 0` and `maxSurge: 1`?
5. Why can surge cause errors for agents using `hostPort` or an exclusive socket on the host?
6. When switching a DaemonSet to `OnDelete` and then changing the image, are old Pods replaced automatically?
7. If a DaemonSet uses `OnDelete`, will a newly joined node use the old template or the current template?
8. Why does `READY=DESIRED` not imply all nodes are running the new revision?
9. Why can `kubectl rollout status` time out under `OnDelete` even when the scheduler and kubelet are working normally?
10. How do `kubectl rollout restart` and `kubectl rollout undo` differ?
11. If an `OnDelete` DaemonSet is undone back to an old template, do all running Pods automatically revert to the old version?
12. When a network agent DaemonSet update fails across multiple nodes, why should you avoid force-deleting Pods in bulk?
13. Does `kubectl drain --ignore-daemonsets` delete/evict DaemonSet Pods?
14. What checks beyond `Pod Ready` are meaningful for logging, CSI, or CNI agents?

**Hints:** (1) Pod count depends on eligible nodes; (2) no, the Pod template must change; (3) the controller replaces Pods step by step within budget; (4) the second configuration can create the new Pod before stopping the old Pod, but uses extra resources; (5) two instances can collide; (6) no; (7) current template; (8) old Pods can still be Ready; (9) old Pods have not been deleted proactively, so updated count has not converged; (10) restart triggers Pod recreation using the template updated with an annotation, whereas undo restores an earlier revision's template; (11) no, `OnDelete` requires Pods to be replaced; (12) it can wipe out infrastructure functionality; (13) no; (14) testing log shipping, network connectivity, volume attach/mount, and specialized metrics.

## Summary

A DaemonSet places one Pod on **each eligible node** per node-selection policies, not a fixed replica count. When the Pod template changes, **`RollingUpdate`** automatically replaces Pods within `maxUnavailable`/`maxSurge` budgets, whereas **`OnDelete`** leaves old Pods running and uses the new template only when those Pods are deleted or recreated. Thus, choosing a strategy is a trade-off among **speed, control, availability, and blast radius**.

For safe operations, monitor `desiredNumberScheduled`, `updatedNumberScheduled`, `numberReady`, `numberAvailable`, Pod/Node Events, and real agent health together; never infer update completion solely from Ready Pod counts. `maxSurge` does not suit every daemon, `OnDelete` can leave mixed versions running, and rollback only restores the Pod template rather than guaranteeing recovery of underlying infrastructure. Select strategies based on the risk profile of the **agent running on each node**, validate in a lab, and resync your desired-state source after every change.
