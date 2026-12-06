# Pod Scheduling Gates and Identifying Pods Not Ready for Scheduling

A Pod accepted by the API server **does not automatically mean the scheduler should pick a node for it right away**. Organizations sometimes want to delay scheduling until an external precondition is confirmed: a special quota approved, dedicated hardware prepared, an external orchestrator granting an allocation, or a release check completed. Kubernetes provides **Pod scheduling gates** via `spec.schedulingGates` to explicitly signal "**not cleared to enter scheduling yet**" instead of letting the scheduler retry repeatedly on an unready Pod.

The critical distinction is separating **a Pod intentionally held back by a scheduling gate** from **a Pod already evaluated by the scheduler that found no eligible node**. Both show phase `Pending`, yet their root causes, diagnostics, and fixes are **completely different**.

This lesson belongs to the **Pod Scheduling** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, situating scheduling gates within Kubernetes orchestration of Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. The goal is deploying, observing, and troubleshooting workloads under **desired-state and safe operational principles**.

After this lesson, you will be able to:

- Explain `spec.schedulingGates` and how the scheduler behaves while at least one gate remains.
- Identify a **SchedulingGated** Pod via its spec, `PodScheduled` condition, Events, and `kubectl describe`.
- Distinguish scheduling gates from **readiness gates**, readiness/liveness probes, taints/tolerations, node affinity, and `FailedScheduling` errors.
- Apply the rule **add gates at Pod creation; afterward only remove gates**, never updating an existing Pod to attach new gates.
- Practice creating a Pod with **two independent gates**, removing each gate conditionally with JSON Patch, and watching the scheduler pick it up once the list empties.
- Design gate-releasing controllers, RBAC, admission, and timeouts/monitoring so Pods never wait indefinitely.
- Accurately diagnose Pending Pods caused by gates vs. CPU/memory shortages, taints, selectors, topology/PVCs, or **post-scheduling** failures.

## 1. How Is a Pod Scheduled?

A standard Pod creation path:

1. A client or workload controller (Deployment, Job, StatefulSet, etc.) submits the Pod to the Kubernetes API server.
2. The API server authenticates, checks RBAC, runs admission, and persists the Pod if valid.
3. The **Scheduler** watches unbound Pods, filters out nodes failing constraints or capacity, and selects a matching node.
4. Kubernetes binds the Pod to that node; kubelet prepares volumes, networking, images, and starts containers.
5. The Pod moves through lifecycle states toward Ready when checks succeed; Services route traffic to eligible endpoints.

```mermaid
flowchart TD
    A["Client / Deployment / Job"] --> API["API server: auth, admission, persist Pod"]
    API --> G{"Does spec.schedulingGates have entries?"}
    G -- "Yes" --> HOLD["Hold Pod pre-scheduling: SchedulingGated"]
    HOLD --> EXT["Authorized controller/operator removes gate"]
    EXT --> G
    G -- "No" --> S["Scheduler evaluates nodes"]
    S --> FIT{"Eligible node found?"}
    FIT -- "No" --> FAIL["Pending, FailedScheduling with specific reason"]
    FAIL --> S
    FIT -- "Yes" --> BIND["Bind Pod to node"]
    BIND --> K["Kubelet: volumes, images, containers"]
    K --> READY["Readiness / Pod Ready / Service endpoints"]
```

This diagram shows the **logical flow**, not a synchronous busy-wait loop. Controllers and the scheduler observe state via API watches and queues; Events, status, and the data plane update asynchronously.

### 1.1. Distinguishing Phase, Displayed Status, and Conditions

Kubernetes exposes status across multiple layers:

| Concept | Example | Meaning |
| --- | --- | --- |
| `status.phase` | `Pending` | Pod is accepted yet one or more containers haven't started; **does not state why** |
| `STATUS` column in `kubectl get pods` | `Pending`, `SchedulingGated`, `ContainerCreating`, `ImagePullBackOff` | Diagnostic display summary; may surface a reason rather than raw phase |
| `status.conditions[]` | `type: PodScheduled` with `status: "False"` | Current scheduling condition with reason and message if populated |
| `spec.nodeName` | Node name or empty | Whether the Pod has been bound to a node |
| `spec.schedulingGates` | List of gate names | Whether any condition still **blocks scheduling from starting** |
| Events | `SchedulingGated`, `FailedScheduling`, `Scheduled` as applicable | Operational trace from controllers/scheduler; not permanent audit logs |

Never conclude "the scheduler tried and failed" purely from `phase=Pending`. A Pending Pod may be blocked by a **gate**, by **no eligible node**, or by **kubelet failing to start containers after binding**.

## 2. What Is a Scheduling Gate?

`spec.schedulingGates` is a list of gates defined on the **Pod spec**, each carrying a unique name:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gated-example
spec:
  schedulingGates:
    - name: training.example.com/approval
    - name: training.example.com/reservation
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo 'Container started'; sleep 600"]
```

In this example, **both** gates must be cleared before the normal scheduler can start scheduling the Pod. Names like `training.example.com/approval` and `training.example.com/reservation` are illustrative **qualified names**, not built-in Kubernetes services.

### 2.1. Gates Are Only Blocking Signals—They Do Not Check Conditions Automatically

**Kubernetes will not look up a system named "approval" to ask whether approval happened.** A gate name merely signals "still held back." Releasing the Pod requires a trusted actor:

- An automated controller verifying the external condition and **patching the Pod** to remove its gate.
- A release pipeline with an approval stage triggering gate removal.
- An authorized operator removing the gate after manual verification, as in our lab.

Without an actor removing the gate, the Pod can stay **Pending forever**. Kubernetes will not infer gate completion from a ConfigMap appearing, a PVC binding, free node CPU, or an external state change.

### 2.2. Each Gate Represents a Distinct Responsibility

Example with two gates:

| Gate | Responsible Party | Illustrative Condition |
| --- | --- | --- |
| `training.example.com/approval` | Release approval system | Workload passed operational and security review |
| `training.example.com/reservation` | External resource controller | Capacity allocation/reservation confirmed in external system |

The scheduler **does not interpret the business meaning** of these conditions: it checks only whether the gate list is empty. Only the gate's owner should remove that gate once verified.

### 2.3. One-Way Immutability Rule

Key API semantics:

- You can specify **one or more scheduling gates when creating a Pod**.
- After Pod creation, authorized actors may **remove** existing gates.
- **You cannot add new gates** to an existing Pod or update an ungated Pod back into a gated state.
- Gate names must satisfy API naming rules and contain no duplicates.

This enforces a **one-way** progression: from "waiting for prerequisites" to "eligible for scheduling." If a new requirement arises after a Pod already bound to a node, stopping or re-gating the workload requires a different mechanism (such as pre-creation admission controls, pausing the controller, or recreating the Pod with gates), rather than adding `schedulingGates` to the existing Pod.

## 3. Identifying a SchedulingGated Pod

While gates remain and the Pod has no assigned node, typical observations include:

- `kubectl get pods` may display `STATUS` as `SchedulingGated` (depending on version/CLI) or simply `Pending`.
- `status.phase` remains **`Pending`**; there is no separate `SchedulingGated` phase.
- `spec.schedulingGates` contains at least one entry.
- `spec.nodeName` is **empty**, because the scheduler has not assigned a node.
- The `PodScheduled` condition, once reported by the scheduler, normally shows `status=False` and `reason=SchedulingGated`.
- No containers exist on any node yet, so container logs do not exist and readiness/liveness probes have not begun.

**The authoritative source is `spec.schedulingGates`**, paired with the `PodScheduled` condition and Events. Never rely solely on the `STATUS` column, which varies across client/server versions.

### 3.1. Diagnostic Commands

```bash
# Replace namespace and Pod with real names
kubectl -n scheduling-gate-lab get pod gated-demo -o wide
kubectl -n scheduling-gate-lab describe pod gated-demo

# List remaining gates
kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .spec.schedulingGates[*]}{.name}{"\n"}{end}'

# Does the Pod have a node yet?
kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'

# PodScheduled condition status, reason, and message (if populated)
kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .status.conditions[?(@.type=="PodScheduled")]}{.type}{" "}{.status}{" "}{.reason}{" "}{.message}{"\n"}{end}'
```

If the condition JSONPath returns an **empty line**, the condition may not be populated yet. That does not mean the Pod is scheduled; inspect `spec.schedulingGates`, `spec.nodeName`, and Events.

### 3.2. Why Seeing No `FailedScheduling` Events Is Normal

For a gated Pod, the scheduler **skips normal node-filtering cycles** until all gates are removed. Consequently, there will be **no `FailedScheduling` Events** for CPU shortages, taints, or affinity—even if those exact issues will surface **after** the gates are cleared.

Monitoring systems that alert only on `FailedScheduling` miss Pods stuck waiting on gates. Track gated Pod counts, gate wait durations by gate/namespace, and the health of gate-owning controllers.

## 4. Scheduling Gates Differ From Readiness Gates and Probes

The word "gate" appears in multiple Kubernetes features with very different roles:

| Mechanism | Location | What It Blocks | Who Releases It? |
| --- | --- | --- | --- |
| **Scheduling gate** | `spec.schedulingGates` | Blocks the scheduler from starting Pod scheduling | Controller/authorized actor **removes the entry** |
| **Readiness gate** | `spec.readinessGates` | Can keep **Pod `Ready=False`** even after containers run | Controller updates the corresponding Pod status condition |
| **Readiness probe** | `containers[].readinessProbe` | Marks container NotReady on failure; affects traffic endpoints | Kubelet probing the app |
| **Startup probe** | `containers[].startupProbe` | Grants startup grace time, deferring liveness/readiness until startup passes | Kubelet probing the app |
| **Liveness probe** | `containers[].livenessProbe` | Triggers container restart per policy on repeated failure | Kubelet probing the app |

Readiness gate example:

```yaml
spec:
  readinessGates:
    - conditionType: training.example.com/TrafficApproved
```

This is a **Pod spec snippet**. The Pod still gets scheduled onto a node and runs containers; only the `Ready` condition waits until the custom condition turns `True`. Never confuse `readinessGates` with `schedulingGates`: one governs **serving traffic**, while the other governs **entering scheduling**.

### 4.1. How Services and EndpointSlices Are Affected

An unscheduled Pod normally lacks a Pod IP and Ready containers. It **never becomes an active serving backend** for a Service merely by matching selector labels. Once gates are cleared, the Pod must still:

1. Find an eligible node.
2. Have kubelet start its containers.
3. Pass readiness probes and any Pod readiness gates (if configured).
4. Propagate into EndpointSlices and Service routing.

Thus **removing a scheduling gate does not immediately yield a Ready endpoint**. Monitor the entire path from scheduling through serving.

## 5. Comparing With Other Causes of Unscheduled Pods

This distinction is essential when triaging a Pending Pod.

| Situation | Typical Spec/Status/Event Clues | Appropriate Action |
| --- | --- | --- |
| **Unremoved `schedulingGates`** | Non-empty gate list; possibly `SchedulingGated`, empty `nodeName` | Identify gate owner, verify precondition, remove exact gate |
| **Insufficient CPU/memory request capacity** | After gates clear: `FailedScheduling`, `Insufficient cpu`/`memory` | Inspect requests, allocatable, quotas, autoscaler, node pools |
| **Untolerated taint** | `FailedScheduling` citing untolerated node taint | Check taint and workload policy; add toleration only intentionally |
| **`nodeSelector`/node affinity mismatch** | No node matches selector/affinity | Check node labels and pools; fix constraints/labels per permissions |
| **Pod affinity/anti-affinity or topology spread** | Scheduler reports unmet topology/affinity rules | Check spread, selectors, `topologyKey`, node count |
| **Incompatible PVC or volume topology** | Scheduler reports volume binding/topology or Pod stalls | Check PVC, StorageClass, PV, node/zone affinity; read Events |
| **Quota or admission rejected creation** | API call failed; **Pod object may not exist** | Check apply output, `ResourceQuota`, admission/RBAC |
| **Bound to node yet image pull fails** | `spec.nodeName` populated, `ImagePullBackOff`, pull Events | Fix image, registry, `imagePullSecrets`, node network |
| **Bound to node yet container cannot mount/run** | `ContainerCreating`, `FailedMount`, kubelet Events | Inspect CSI, Secrets, filesystems, runtime, and node |
| **Pod Running yet NotReady** | Containers running, readiness failing | Debug readiness/app/dependencies; **never** related to scheduling gates |

### 5.1. Proper Triage Sequence

1. Confirm whether the **Pod object was created** or rejected by API admission.
2. Check `spec.schedulingGates`. If gates exist, find the owning actor and why prerequisites aren't met.
3. Once gates are empty, inspect `status.conditions[PodScheduled]` and Events to see whether the scheduler found a node.
4. Once `spec.nodeName` is set, inspect kubelet, image pulls, volumes, and containers.
5. Once containers run, inspect readiness/liveness and Service/EndpointSlices.

**Never bump CPU requests, add wildcard tolerations, or delete PVCs while a Pod is merely waiting on a gate.** Conversely, clearing a gate won't cure `Insufficient cpu` or `FailedMount`.

## 6. When Should You Use Scheduling Gates?

Scheduling gates fit scenarios where a Pod is **validly declared**, yet the scheduler should wait for an **external orchestration step**.

### 6.1. Specialized Resource Reservation

Suppose an org allocates GPUs or accelerators via an external quota/reservation service:

- Create the Pod with gate `training.example.com/reservation`.
- Controller verifies an allocation has been granted.
- Only once allocation is confirmed does it clear the gate so the scheduler filters GPU nodes and binds the Pod.

**Distinction:** gates do not grant GPUs or replace device plugins, resource requests, node affinity, or topology. They merely delay **starting scheduler evaluation** until the external step completes.

### 6.2. Organizational Policy Coordination

A pipeline can submit Pods needing data/config sign-off and wait for a security or operations controller to clear the gate. This helps when workload objects may exist upfront while **not yet permitted to consume node capacity**.

If the prerequisite is a **mandatory security control**, never rely **solely** on a scheduling gate, since anyone with `patch pods` access could remove it unless restricted. Enforce admission validation and strict RBAC.

### 6.3. Avoiding Scheduling Churn Before External Prerequisites Ready

If an external dependency is not provisioned yet, letting the scheduler continuously retry creates noisy Events and wasted work. Gates communicate the wait explicitly rather than looking like "no nodes available."

Still, never use gates to mask chronic failures: **every gate needs an owner, metrics, a max timeout, and a cleanup/cancellation policy**.

### 6.4. When Not to Use Scheduling Gates

- **Slow-starting apps:** use startup/readiness probes, not scheduling blocks.
- **Nodes unavailable due to requests/taints/affinity:** fix scheduler constraints or cluster capacity; gates don't create nodes.
- **PVCs using `WaitForFirstConsumer`:** volume binding/provisioning needs node selection from the scheduler itself. Putting a gate to "wait until the PVC binds first" creates a **deadlock** if binding waits on the scheduler.
- **Taking running Pods out of service:** use readiness/drains or deployment rollouts; you cannot add gates to running Pods.
- **Enforcing capacity quotas:** use `ResourceQuota`, `LimitRange`, policies, and capacity planning; gates do not replace them.

## 7. Designing a Scheduling Gate Controller

In production, gates are normally **added at Pod creation** and **removed by a reliable controller**.

```mermaid
sequenceDiagram
    participant W as Workload Controller / Client
    participant A as API server + admission
    participant P as Pod
    participant C as Gate Controller
    participant E as Approval / Allocation System
    participant S as Scheduler
    W->>A: Create Pod (with schedulingGates)
    A->>P: Persist Pod, no node assigned
    C->>P: Watch Pods carrying its gate
    C->>E: Check precondition
    E-->>C: Not ready
    C->>C: Wait/reconcile, emit metrics & status
    E-->>C: Approved
    C->>A: Patch Pod, remove owned gate
    A->>P: Gate list updated
    P-->>S: No gates left → eligible to schedule
    S->>P: Bind node when all constraints pass
```

### 7.1. Gates Must Be Added at Pod Creation Time

Options:

- Client/controller creates the Pod directly with `spec.schedulingGates`.
- Deployment/Job Pod template declares the gate so all generated Pods receive it.
- A platform-operated **mutating admission webhook** injects gates on Pod creation before the API server persists the object, when properly configured and governed.

**Never attempt to add gates after the Pod is persisted**, as Pod API validation forbids it. When enforcing gates via admission, account for Pods spawned by Deployments/Jobs as well as standalone Pods.

### 7.2. One Controller Should Clearly Own One Gate

Example:

```text
Pod schedulingGates:
  - training.example.com/approval
  - training.example.com/reservation

Approval controller:
  removes only training.example.com/approval when approved

Reservation controller:
  removes only training.example.com/reservation when reserved

Scheduler:
  begins only when zero gates remain
```

Design for **retries, concurrent updates, idempotency, and crash recovery**. If two controllers patch the same Pod concurrently using stale array indices, one can delete the wrong element. With JSON Patch, include a `test` operation verifying the exact gate name at that index before `remove`; on conflict, re-read the Pod and retry against the updated list.

### 7.3. Monitoring and Operational Timeouts

Because Kubernetes never clears gates automatically:

- Record remaining gates, owners, Pod creation times, and wait reasons.
- Emit metrics for "gated Pods by gate/namespace" and "gate wait duration."
- Alert when wait durations breach thresholds, especially on Deployments missing replicas.
- Define recovery procedures if a gate controller goes offline: repair, retry, operator review, or controlled Pod cleanup.
- Confirm preconditions against durable state, not transient in-memory caches.

An unowned gate with no release path strands Pods in Pending indefinitely while serving nothing.

## 8. RBAC and Security Around Removing Scheduling Gates

`patch pods` in a namespace is a sensitive permission: RBAC alone does not restrict a patch to only removing one entry in `schedulingGates[]`. Anyone allowed to patch Pods can modify whatever other Pod fields the API allows, so evaluate the full blast radius.

| Task | Required API Permissions | Risks to Control |
| --- | --- | --- |
| Observe gated Pods | `get/list/watch pods` | Exposes metadata/spec; consider internal details |
| Remove gates via API | `patch pods` or appropriate update rights | Broad Roles can modify unintended Pods |
| Create Pods with gates | `create pods` or controller template edit access | Unbounded workload creation without policies |
| Auto-inject gates at admission | Platform-managed admission webhook/policy | Webhook outage can block Pod creation cluster-wide |
| Bind nodes and run Pods | Scheduler/kubelet permissions and cluster rules | Never grant scheduler-level privileges to gate controllers |

Recommended controls:

1. Dedicated ServiceAccount per controller, scoped strictly by namespace and verbs.
2. Admission policies validating permitted Pod spec edits, authorized actors, and gate names (when field-level enforcement is needed).
3. Avoid giving regular users broad `patch pods` merely to open one gate; expose a controlled intermediate API/controller where appropriate.
4. Audit who removed each gate and why; never embed Secrets or sensitive data in gate names.
5. Ensure controllers handle deleted/recreated Pods sharing a name with a **different UID** without confusing two Pods by name.

**Scheduling gates are not a standalone security boundary.** When preconditions are security-mandatory, combine admission, patch restrictions, auditing, and approval workflows rather than trusting gate names alone.

## 9. Hands-On Practice: Creating a Pod With Two Gates and Clearing Them One by One

This lab focuses on **observing state**—no custom controller installation, minimal load, and no node permissions needed. You will see:

1. A baseline Pod schedules normally if the cluster has capacity.
2. A Pod with two scheduling gates stays Pending despite valid image and requests.
3. Removing **one gate** still leaves the Pod gated.
4. Removing the **final gate** lets the scheduler evaluate the Pod; it becomes Running/Ready if no other constraints block it.

**Prerequisites:** a Kubernetes cluster supporting `spec.schedulingGates`, `kubectl`, permission to create namespaces/Pods and patch Pods in the lab namespace, and nodes able to pull `busybox:1.36`. On older clusters lacking `spec.schedulingGates` or where admission blocks it, contact admins; **never enable feature flags, weaken policies, or modify production clusters** just for a lab.

### 9.1. Create the Namespace and Verify Context

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace scheduling-gate-lab

kubectl auth can-i create pods -n scheduling-gate-lab
kubectl auth can-i patch pods -n scheduling-gate-lab
kubectl auth can-i get pods -n scheduling-gate-lab
```

If the namespace already exists or belongs to another team, use a dedicated authorized namespace and update commands consistently. Never delete shared namespaces.

### 9.2. Save Manifest `scheduling-gates-lab.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gated-demo
  labels:
    app: scheduling-gate-lab
    case: gated
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  schedulingGates:
    - name: training.example.com/approval
    - name: training.example.com/reservation
  containers:
    - name: demo
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "START pod=$POD_NAME node=$NODE_NAME"
          sleep 600
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        - name: NODE_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: baseline-demo
  labels:
    app: scheduling-gate-lab
    case: baseline
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: demo
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args: ["echo 'Baseline Pod started'; sleep 600"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Design rationale:

- Both Pods share the same image and tiny resource requests; only `gated-demo` sets `schedulingGates`.
- `restartPolicy: Never` exits cleanly once the sleep ends; normal for labs, not a long-term recovery mechanism.
- No ServiceAccount API token, `hostPath`, `privileged`, or special network egress needed.
- Both gates exist **from Pod creation**; no external controller removes them automatically.
- `NODE_NAME` uses Downward API and prints when the container actually starts, proving scheduling occurred.
- `sleep 600` keeps the Pod alive ~10 minutes if pulls and startup succeed; not a performance target.

### 9.3. Dry-Run and Apply

```bash
# Validate schema and admission on the API server without persisting resources
kubectl -n scheduling-gate-lab apply --dry-run=server \
  -f scheduling-gates-lab.yaml

kubectl -n scheduling-gate-lab apply -f scheduling-gates-lab.yaml

kubectl -n scheduling-gate-lab get pods \
  -l app=scheduling-gate-lab -o wide
```

Expected if scheduler/nodes have capacity:

| Pod | Typical `PHASE` | Possible Displayed `STATUS` | `NODE` |
| --- | --- | --- | --- |
| `baseline-demo` | `Running` once started | `Running` | An eligible node |
| `gated-demo` | `Pending` | `SchedulingGated` or `Pending` | Empty (no node) |

This is an **expectation**, not output from your specific cluster. If `baseline-demo` is also Pending, diagnose the underlying cause (nodes, taints, quota, image, etc.) before attributing anything solely to gates.

### 9.4. Confirm Both Gates and Why It Has Not Scheduled

```bash
kubectl -n scheduling-gate-lab describe pod gated-demo

kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .spec.schedulingGates[*]}{.name}{"\n"}{end}'

kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{.status.phase}{" node="}{.spec.nodeName}{"\n"}'

kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .status.conditions[?(@.type=="PodScheduled")]}{.status}{" "}{.reason}{"\n"}{end}'

kubectl -n scheduling-gate-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Expected gate list:

```text
training.example.com/approval
training.example.com/reservation
```

With no node assigned, `kubectl logs` reports the container doesn't exist yet; that is normal. **No scheduler attempt does not mean kubelet or the image is broken.**

### 9.5. Remove Only the First Gate

Pretend approval succeeded in this **simulated lab**. The following JSON Patch uses `test` before removing element 0:

```bash
kubectl -n scheduling-gate-lab patch pod gated-demo \
  --type=json \
  -p='[
    {"op":"test","path":"/spec/schedulingGates/0/name","value":"training.example.com/approval"},
    {"op":"remove","path":"/spec/schedulingGates/0"}
  ]'

kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .spec.schedulingGates[*]}{.name}{"\n"}{end}'

kubectl -n scheduling-gate-lab get pod gated-demo -o wide
```

Expected remaining gate:

```text
training.example.com/reservation
```

**The Pod still does not get scheduled because one gate remains.** Gate names do not impose a timed wait; the requirement is simply **an empty gate list**.

If the patch fails with `test failed` or a conflict, **do not blindly change the index**. Re-read `schedulingGates`; another actor may have modified or cleared a gate concurrently.

### 9.6. Remove the Final Gate and Watch the Scheduler

Simulate reservation completing:

```bash
kubectl -n scheduling-gate-lab patch pod gated-demo \
  --type=json \
  -p='[
    {"op":"test","path":"/spec/schedulingGates/0/name","value":"training.example.com/reservation"},
    {"op":"remove","path":"/spec/schedulingGates/0"}
  ]'

# Once the list is empty, the scheduler can evaluate the Pod
kubectl -n scheduling-gate-lab get pod gated-demo -o wide
kubectl -n scheduling-gate-lab describe pod gated-demo

# Wait for PodScheduled condition if an eligible node exists
kubectl -n scheduling-gate-lab wait \
  --for=condition=PodScheduled pod/gated-demo --timeout=120s
```

If an eligible node exists and image pulls work, the Pod binds to a node and starts its container. Verify:

```bash
kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl -n scheduling-gate-lab get pods \
  -l app=scheduling-gate-lab -o wide

kubectl -n scheduling-gate-lab logs pod/gated-demo -c demo
```

Expected log when the container starts:

```text
START pod=gated-demo node=<assigned-node-name>
```

This line is **illustrative**, not captured from a particular cluster. `kubectl wait` may time out if the scheduler still finds no eligible node; in that case inspect Events for constraints **that surfaced after clearing the gates**.

### 9.7. Attempt Adding a Gate Post-Creation (Lab Pods Only)

In the lab namespace, attempting to **add** a gate after creation is rejected by API validation:

```bash
# Intentionally triggers a validation error; ONLY use on lab Pods
kubectl -n scheduling-gate-lab patch pod gated-demo \
  --type=json \
  -p='[
    {"op":"add","path":"/spec/schedulingGates/-","value":{"name":"training.example.com/late-gate"}}
  ]'
```

**Expected: API rejection** because new scheduling gates cannot be added to an existing Pod. Once all gates are removed and `schedulingGates` is omitted from the stored representation, JSON Patch may also fail resolving `/-`. Either way, this confirms you cannot put a running Pod back into a gated state.

This is solely an API rule verification in a test namespace. Never run this test on production Pods.

### 9.8. Clean Up the Lab

```bash
kubectl -n scheduling-gate-lab delete -f scheduling-gates-lab.yaml
```

Delete the namespace only if **you created it exclusively** and verified no other user's resources/data remain:

```bash
kubectl delete namespace scheduling-gate-lab
```

If Pods stick in `Terminating`, investigate kubelet/finalizers before considering forced deletion. Never delete Pods belonging to another team's controller in a shared cluster.

## 10. Scheduling Gates in Deployments, Jobs, and Workflows

A manual Pod is easiest to see in a lab, yet scheduling gates work inside **Pod templates** too:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: batch-api
  template:
    metadata:
      labels:
        app: batch-api
    spec:
      schedulingGates:
        - name: training.example.com/approval
      containers:
        - name: app
          image: registry.example.com/team/batch-api:1.0.0
          ports:
            - containerPort: 8080
```

This manifest is **structural only**; `registry.example.com` is not a real lab artifact, so do not apply it as-is.

### 10.1. Every New Pod Receives New Gates

The Deployment controller stamps out Pods from its template. Even after an existing Pod clears its gate and runs, the **Deployment Pod template still lists the gate**. If that Pod is deleted or the controller scales up, **each replacement Pod spawns with the gate**. Thus a gate controller must reconcile **every new Pod**, not clear the Deployment once.

Clearing gates on a live Pod never edits `Deployment.spec.template`. To stop gating future Pods, update the Pod template via a controlled release rather than expecting a Pod patch to alter future replicas.

### 10.2. RollingUpdates Stall Until Gates Clear

When a Deployment updates its image or template, new Pods stay Pending while gated. Until new Pods schedule:

- They never reach Ready/Available.
- `maxSurge` creates extra Pods without adding serving capacity.
- The Deployment rollout stalls per `maxUnavailable` and old Pod status.
- `kubectl rollout status` can time out client-side; the Deployment can also report `ProgressDeadlineExceeded`.

**Right fix:** inspect why gates aren't cleared, check gate controller health, and monitor wait duration. Never raise `maxUnavailable` to "skip" approvals or wipe out old Pods while new Pods are still gated.

### 10.3. Impact on Jobs and CronJobs

A Job whose Pod template includes a scheduling gate spawns unscheduled Pods; the Job makes no progress even though the Job object exists. For CronJobs, new scheduled runs continue spawning gated Jobs, piling up waiting objects unless `concurrencyPolicy`, `startingDeadlineSeconds`, deadlines, and history limits are tuned.

Never abuse scheduling gates as a general business job queue. If you need ordered batch queueing, design proper queues, Job controllers, and data pipelines. Gates control **only when individual Pods become eligible for scheduling**.

## 11. Interactions With the Scheduler, Node Resources, and Volumes

### 11.1. Gates Do Not Relax Node Constraints

Once gates are cleared, the scheduler still checks:

- `requests.cpu` and `requests.memory` against node allocatable and already-bound Pods.
- `nodeSelector`, required node affinity, and topology constraints.
- Taints/tolerations, Pod affinity/anti-affinity, and topology spread.
- Volume binding/topology, node readiness, and enabled scheduling plugins.

If a Pod reports `0/3 nodes are available: Insufficient cpu` after its gate clears, that is a **real capacity shortage**, no longer a gate issue. Investigate requests, node pools, Cluster Autoscaler, and quotas.

### 11.2. Gates Do Not Reserve Resources

An unscheduled gated Pod reserves zero CPU/RAM on nodes. Other Pods can claim free node resources while the gate remains active. Once cleared, capacity may be gone and the scheduler rejects placement until capacity frees up.

**If your app requires guaranteed reservations**, implement a real reservation/capacity-management system rather than relying on a bare gate as a "slot guarantee."

A gated Pod **still exists as an API object**, so it counts toward Pod `ResourceQuota` and admission rules; never try to bypass `ResourceQuota` with scheduling gates.

### 11.3. Avoiding Deadlocks With PVCs

Suppose a StorageClass uses `volumeBindingMode: WaitForFirstConsumer`. Volume selection/provisioning waits for node selection during scheduling.

If you configure a gate to **"clear only once the PVC is Bound before scheduling"**, both sides wait on each other:

```text
Gate controller waits for PVC Bound
             ↓
WFFC PVC waits for scheduler node choice
             ↓
Scheduler skips Pod because schedulingGate remains
             ↓
Neither side makes progress
```

When pairing gates with storage, map the **dependency order** between external controllers, PV/PVC, scheduler, and CSI carefully. Normally, gates clear once external prerequisites finish, leaving topology-dependent volume binding to the scheduler afterward.

## 12. Error Table and Diagnostic Runbook

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Prolonged `STATUS=SchedulingGated` | Gate remains, no actor cleared it | Inspect `spec.schedulingGates`, owner, controller health, audit logs |
| `phase=Pending`, no node, no `FailedScheduling` | Gate present or scheduler hasn't updated status yet | Read spec gates, `PodScheduled` condition, Events |
| Cleared one gate yet Pod stays Pending | Another gate remains | List all gates; never delete another controller's gate |
| Cleared all gates yet Pod stays Pending | Scheduler now finds no eligible node or hasn't processed yet | Inspect `FailedScheduling`, constraints, requests, node readiness |
| `kubectl patch` says adding gate forbidden | Pod already exists; API allows removal only | Recreate Pod with gates or fix template for future Pods |
| JSON Patch `test failed` | Array index shifted; another controller patched concurrently | Re-read Pod, test by name, retry safely |
| Bound Pod (`nodeName` set) with `ImagePullBackOff` | Post-scheduling image/registry failure | Check image, Secrets, network, Events |
| Bound Pod (`nodeName` set) with `FailedMount` | Kubelet/CSI/Secret/PVC issue | Check Pod Events and volume state |
| Deployment rollout stalled | New Pods gated or failing to schedule/become Ready | Check ReplicaSet/Pod template, gate controller, rollout conditions |
| Pending Job with no Running Pods | Job Pod template has gate or nodes lack capacity | Check child Pods, Job deadlines, Events |
| Gates cleared yet Service has no endpoints | Pod unscheduled/NotReady or selector mismatch | Check `PodScheduled`, container Ready, labels, EndpointSlice |
| Gate controller offline | No actor clearing gates | Inspect controller Deployment, logs, leader election, alerts |
| Newly created Pod carries gate again after old Pod cleared | Gate remains in Deployment/Job Pod template | Update template if policy changed, or ensure controller watches new Pods |
| Pod creation rejected by API | Admission, RBAC, field schema, or quota | Direct `apply` failure; not a scheduling error |

### 12.1. Non-Destructive Inspection Workflow

```bash
kubectl config current-context
kubectl -n scheduling-gate-lab get pods -o wide

# Pod spec + status + events
kubectl -n scheduling-gate-lab describe pod gated-demo
kubectl -n scheduling-gate-lab get pod gated-demo -o yaml
kubectl -n scheduling-gate-lab get events \
  --sort-by=.metadata.creationTimestamp

# Cluster context (per permissions)
kubectl get nodes -o wide
kubectl -n scheduling-gate-lab get resourcequotas,limitranges
kubectl -n scheduling-gate-lab get pvc
```

For real Deployments, substitute actual names:

```bash
# Replace <namespace> and <deployment-name> with actual values
kubectl -n <namespace> describe deployment <deployment-name>
kubectl -n <namespace> rollout status deployment/<deployment-name>
kubectl -n <namespace> get replicasets
kubectl -n <namespace> get pods -o wide
```

Tokens inside `<...>` are **placeholders**; never run them literally. `get ... -o yaml` can reveal configuration details or Secret names—review before sharing outside your organization.

### 12.2. Three Illustrative Scenarios

**Scenario A — Pod shows `SchedulingGated` with zero resource-shortage Events.** Inspect remaining gates, owning actors, and whether external checks completed. Never edit `nodeSelector` to "unblock" a Pod before the scheduler has even started.

**Scenario B — Both gates cleared, and now the Pod reports `FailedScheduling: Insufficient memory`.** This is a **valid state transition**: the scheduler began evaluating nodes and surfaced a real capacity bottleneck. Fix requests/capacity, quotas, or placement instead of re-adding gates.

**Scenario C — A Deployment continuously lacks Available replicas after rollout.** The Pod template contains a gate, yet the gate controller only handled initial Pods and missed replacement Pods spawned by ReplicaSets. Fix the controller to watch/reconcile **every new gated Pod**, keying by UID and patching idempotently.

## 13. Production Gate Design and Operations Checklist

1. **Clear purpose:** gates block pre-scheduling prerequisites, distinct from readiness or node resource limits.
2. **Clear ownership:** every gate has a valid qualified name, owning controller, and explicit clear criteria.
3. **Attach upfront:** declare on initial Pod spec or controlled mutating admission; never expect to add gates post-creation.
4. **One-way removal:** delete only completed gates using concurrency-safe patches.
5. **Tight RBAC:** grant controllers only needed permissions without unconstrained `patch pods` across unrelated scopes; enforce admission field/actor checks where needed.
6. **Metrics and operational deadlines:** track gated Pod counts/wait times, alert on stuck Pods, and document intervention procedures.
7. **Check dependencies:** avoid deadlocks with `WaitForFirstConsumer` PVCs or controllers waiting on the scheduler.
8. **Size post-gate capacity:** CPU/memory requests, taints, affinity, and volume topology still apply once scheduling begins.
9. **Controller compatibility:** ensure gate controllers reconcile new Pods spawned by Deployments, Jobs, and CronJobs.
10. **Not a standalone security boundary:** pair with admission, patch restrictions, auditing, and approval workflows.
11. **Rollout awareness:** prolonged gates delay Ready/Available counts, impacting Deployment progress deadlines and SLOs.
12. **Failure drills:** test controller downtime, concurrent patch races, partial gate clearing, node exhaustion, and autoscaler lag.

## 14. Self-Check Questions

1. Where does `spec.schedulingGates` live on a Pod, and how does it affect the scheduler?
2. A Pod shows `status.phase=Pending`. Why is that insufficient to conclude CPU is exhausted?
3. A Pod has two gates, and only one has been cleared. Can normal scheduling begin?
4. Can you add a gate to an existing Pod, or patch a running Pod back into a gated state?
5. How does `PodScheduled=False, reason=SchedulingGated` differ from `PodScheduled=False, reason=Unschedulable` and `FailedScheduling` Events?
6. Does clearing all gates guarantee the Pod immediately becomes Running and Ready? Which steps can still fail?
7. How do scheduling gates and readiness gates differ in timing and Service impact?
8. Why does a gated Pod usually show no `Insufficient cpu` Events even when nodes are out of CPU?
9. Do scheduling gates reserve CPU, RAM, or GPUs for the waiting Pod?
10. Why can a gate waiting for a PVC to become `Bound` deadlock with `WaitForFirstConsumer`?
11. Why isn't clearing the gate on an initial Pod enough when a Deployment recreates Pods?
12. Why must `patch pods` permissions be tightly governed even if intended only for gate removal?
13. Two controllers clear different gates nearly simultaneously. How should you guard against shifted array indices?
14. A Pod has a node assigned and hits `ImagePullBackOff`. Is this still a scheduling gate problem?
15. When designing a gate representing security approval, why are admission/RBAC/audit needed beyond the gate name?

**Suggested Answers:** (1) `Pod.spec.schedulingGates`; prevents the scheduler from evaluating the Pod while non-empty. (2) Pending can reflect gates, scheduling failures, or kubelet not yet starting containers. (3) No. (4) No; gates can only be removed post-creation. (5) Gated means intentionally not started yet; Unschedulable means the scheduler tried and found no eligible node. (6) No; scheduler, kubelet, image pull, volumes, networking, and readiness can still fail. (7) Scheduling gates block node assignment; readiness gates block Pod Ready after startup. (8) Scheduler hasn't evaluated nodes yet due to gates. (9) No. (10) The PVC needs the scheduler to pick a node before binding. (11) Every new Pod inherits gates from the template. (12) RBAC `patch pods` is not field-scoped; policies and strict actors are needed. (13) Re-read Pod, patch with `test` or concurrency controls, and retry idempotently. (14) No; that is a post-scheduling kubelet stage. (15) Gates are signals only and do not verify who is authorized to clear them.

**Takeaways:** **Scheduling gates mean "not cleared to start scheduling yet"; `FailedScheduling` means "tried and found no eligible node."** Inspect **`spec.schedulingGates` → `PodScheduled` condition → `spec.nodeName` → Events → kubelet/container/readiness** in order. Clear gates only after external prerequisites are verified; once the gate list is empty, all CPU, memory, node, taint, and volume constraints still must pass for the Pod to run and serve traffic.
