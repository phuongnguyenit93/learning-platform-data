# Pod in Terminating State and Assessment Before Force Deletion

When running `kubectl get pods`, a Pod sometimes remains in `Terminating` for several minutes after a delete, rollout, or drain command has been issued. Running `kubectl delete pod --force --grace-period=0` may make the Pod object vanish from the API faster, yet **does not guarantee the process on the Node has stopped**. For stateful applications, workloads writing to volumes, or participants in a leader/quorum cluster, force-deleting at the wrong moment can create two live processes sharing the same logical identity and corrupt data.

This lesson belongs to the **Workload Troubleshooting** chapter of the Kubernetes orchestration module. The focus is on **determining whether a Pod is shutting down normally or genuinely stuck**, distinguishing issues across the application, kubelet/Node, finalizers, and storage; assessing impacts on Deployments, StatefulSets, Services, and PodDisruptionBudgets; and choosing whether to wait, fix the root cause, or force-delete with verified safeguards. Examples use read-only commands for inspection and isolate the force-delete command inside a dedicated risk evaluation section.

## 1. Understanding `Terminating` Accurately

### 1.1. `Terminating` Is a Display Status, Not a Pod Phase

Kubernetes Pods have main lifecycle phases such as `Pending`, `Running`, `Succeeded`, `Failed`, and `Unknown`. The `Terminating` label shown by `kubectl get pods` **is not a distinct `status.phase` value**. It typically indicates that deletion has been requested on the Pod and `metadata.deletionTimestamp` is set while the object still exists in the API.

Inspect these fields to confirm:

| Field | What to Understand |
| --- | --- |
| `metadata.deletionTimestamp` | Timestamp when the API server recorded the intent to delete the Pod. Being populated means deletion was accepted; does not prove the process exited |
| `metadata.deletionGracePeriodSeconds` | Grace period associated with the active deletion request, if recorded |
| `spec.terminationGracePeriodSeconds` | Default graceful shutdown budget for the Pod (typically 30 seconds if unspecified); not an absolute guarantee under infrastructure failures |
| `metadata.finalizers` | List of components that must complete cleanup before the API permanently deletes the object |
| `status.phase` | Pod lifecycle phase, which can remain `Running` even while UI displays `Terminating` |
| `status.containerStatuses` | Running/stopped containers, exit codes, restart counts |
| `spec.nodeName` | Node assigned to the Pod, the starting point to inspect kubelet health and reachability |

**Illustrative** example data:

```yaml
metadata:
  name: payments-0
  namespace: app
  deletionTimestamp: "2026-11-29T03:15:00Z"
  deletionGracePeriodSeconds: 30
  finalizers:
    - example.com/storage-cleanup
spec:
  nodeName: worker-3
  terminationGracePeriodSeconds: 30
status:
  phase: Running
```

This Pod has received a deletion request and still carries a custom finalizer. `phase: Running` does not contradict that it is undergoing termination, yet this record **does not indicate** whether the actual process on `worker-3` has exited.

### 1.2. Pod Deletion Is a Coordinated Sequence

A normal graceful shutdown proceeds as follows:

```mermaid
flowchart TD
    A["User / controller / drain requests deletion or eviction"] --> B["API server sets deletionTimestamp and grace period"]
    B --> C["Pod shows Terminating in kubectl"]
    C --> D["Kubelet on Node observes Pod requires shutdown"]
    D --> E["Execute preStop if configured and eligible"]
    E --> F["Send stop signal to process (typically SIGTERM)"]
    F --> G{"Did container exit within grace period?"}
    G -->|Yes| H["Kubelet cleans up containers and local resources"]
    G -->|No| I["Budget expired: attempt force stop (typically SIGKILL)"]
    I --> H
    H --> J{"Any finalizers or cleanup blockers left?"}
    J -->|Yes| K["API object remains; investigate"]
    J -->|No| L["Pod deleted from API"]
```

This diagram summarizes the common flow; several steps execute asynchronously, and exact ordering depends on container runtime, sidecars, Pod config, Kubernetes version, and infrastructure failures. During shutdown, EndpointSlice may mark the endpoint as terminating so routers stop sending **new traffic** while the application finishes in-flight requests.

Upon receiving the stop signal, the application must actively shut down: stop accepting new requests, wait for in-flight requests within a timeout, flush/commit data, release leases/locks, and exit. If the main process fails to forward signals to child processes (such as a shell without `exec`) or `preStop` hangs, shutdown can stall.

**There is no guarantee everything finishes strictly at 30 seconds:** kubelet processing, Node reachability, `preStop`, finalizers, runtime, and volume cleanup can all affect timing. The grace period primarily governs the normal shutdown budget while the Node is healthy and receives the request.

### 1.3. Who Can Initiate Deletion?

Deletion requests can come from:

- An operator or pipeline directly issuing `DELETE Pod`.
- A Deployment rollout or scale-down, causing the ReplicaSet to trim old Pods.
- A StatefulSet update, scale-down, or template change per its update strategy.
- Job/CronJob completion or controller cleanup tasks.
- `kubectl drain` calling the **Eviction API** for eligible Pods, typically honoring PodDisruptionBudgets (PDBs).
- Node pressure or maintenance taints triggering Pod removal depending on policy.

Inspect `ownerReferences`, Events, and deployment history to trace the change source. `deletionTimestamp` alone **does not record the requester's identity**; if you need the API caller, audit logs (if enabled, accessible, and retained) are the proper source.

## 2. Collect Evidence Before Taking Any Action

Assume namespace `app` and Pod `payments-0`. These are illustrative names; substitute the actual Pod experiencing the issue. Begin by confirming the right cluster:

```bash
kubectl config current-context
kubectl get namespaces
kubectl -n app get pod payments-0 -o wide
kubectl -n app describe pod payments-0
```

When inspecting a production cluster, record **cluster/context, namespace, name, Pod UID, Node, and when Terminating began**. Pod names can be reused by a StatefulSet after an old object disappears; the UID distinguishes the prior instance from its replacement.

### 2.1. Read Metadata and Status Directly

```bash
kubectl -n app get pod payments-0 -o yaml

kubectl -n app get pod payments-0 -o jsonpath='{.metadata.uid}{"\n"}{.metadata.deletionTimestamp}{"\n"}{.metadata.deletionGracePeriodSeconds}{"\n"}{.spec.terminationGracePeriodSeconds}{"\n"}{.metadata.finalizers}{"\n"}{.spec.nodeName}{"\n"}{.status.phase}{"\n"}'

kubectl -n app get pod payments-0 -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.state.running.startedAt}{"\t"}{.state.terminated.reason}{"\t"}{.state.terminated.exitCode}{"\n"}{end}'
```

In PowerShell, JSONPath quoting may need adjustment depending on shell quote parsing; `-o yaml` is always a reliable full reference. If `metadata.deletionTimestamp` is absent, do not assume the Pod is undergoing deletion solely from a UI view or stale screenshot.

Inspect `status.conditions` as well as init containers/sidecars if present. A container showing `Terminated` does not mean the object disappears immediately: finalizers or cleanup errors may still hold it. Conversely, an object disappearing from the API **is not reliable proof** the process on the Node exited once force deletion was used.

### 2.2. Read Events and Logs, Knowing Their Limits

```bash
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl -n app describe pod payments-0

# Replace "payments" with an actual container name in the Pod.
kubectl -n app logs payments-0 -c payments --timestamps --tail=200
```

Events can report `Killing`, `preStop` hook errors, volume mount/unmount issues, Node issues, or component messages; however, Events have finite retention and can be aggregated, delayed, or incomplete. Stdout/stderr logs can show whether the app received SIGTERM and started flushing/closing. Once a Pod is completely deleted, `kubectl logs` access is usually lost; query centralized logging using the Pod UID, container ID, and timestamps.

Do not infer "no Events means kubelet is doing nothing" or "logs say Shutting down so the process is dead". Verify runtime and Node state before concluding a process has exited.

### 2.3. Inspect Owner and Workload Health

```bash
kubectl -n app get pod payments-0 -o jsonpath='{.metadata.ownerReferences}'
kubectl -n app get deployments
kubectl -n app get statefulsets
kubectl -n app get replicasets
kubectl -n app get pdb
kubectl -n app get pods -o wide
```

Understand what owns the Pod:

- **Deployment/ReplicaSet:** the controller manages available replicas. New Pods may spawn during rollouts; still verify readiness, replica counts, and capacity before assuming force deletion is harmless.
- **StatefulSet:** Pods carry persistent identities like `payments-0` and often stable PVCs/volumes. Having the API recreate the same ordinal while the old process still runs is a **high-risk** situation.
- **Job/CronJob:** the Pod may be executing a finite batch task; force-deleting risks duplicate processing if work was uncommitted or non-idempotent.
- **Standalone Pod (no owner):** deleting the object may remove the workload permanently until a deployment workflow recreates it.

PDBs matter especially during drain/eviction; check `disruptionsAllowed` and selectors. However, **PDBs are not the usual reason a Pod that already has `deletionTimestamp` hangs**. A PDB restricts voluntary evictions *before the deletion is accepted*; direct Pod deletion and force deletion bypass Eviction API PDB protection.

## 3. Classifying Why a Pod Stays in Terminating

| Cause Group | Common Evidence | Appropriate Investigation Path |
| --- | --- | --- |
| **Long graceful shutdown** | Elapsed time since `deletionTimestamp` is still within grace; logs show draining/flushing; Node healthy | Check grace period, `preStop`, PID 1 signal handling, actual time needed to drain |
| **Hung hook or non-exiting app** | `preStop` errors/hangs; logs stall mid-shutdown; elapsed time exceeds grace; Node reachable | Check hook, child processes, kubelet/container runtime, and shutdown path |
| **Pending finalizer** | `metadata.finalizers` non-empty; object lingers after containers stopped | Identify finalizer owner, cleanup controller, and dependent resources |
| **Node/kubelet unreachable** | Node `Ready=False/Unknown`, abnormal Node Events, lost heartbeat | Check Node, infrastructure, whether old process still runs, request fencing |
| **Container runtime or volume cleanup stuck** | Node alive yet kubelet reports stop/unmount errors; abnormal VolumeAttachment/PVC | Engage operator for kubelet/runtime/CSI logs; inspect attachments and open file handles |
| **Concurrent rollout, drain, or controller changes** | Multiple Pods stopping, PDB blocking new evictions, resource pressure | Trace controller sequence, replicas, disruption budgets, and operational permissions |
| **Insufficient evidence or stale view** | Screenshot disagrees with `kubectl get ... -o yaml` | Re-fetch live state; compare UID, context, and timestamps |

There is no universal fixed cutoff like "force delete after 5 minutes". A transaction-processing app may legitimately need a long grace period; a Pod with custom finalizers may need its controller to finish cleanup; a network-partitioned Node may still be writing data. Base decisions on **root cause and the impact of replacing the Pod**.

## 4. Investigation Branch A: App Draining Gracefully or Hung in Hook

### 4.1. Verify the Shutdown Budget

```bash
kubectl -n app get pod payments-0 -o jsonpath='{.spec.terminationGracePeriodSeconds}{"\n"}'
kubectl -n app get pod payments-0 -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
kubectl -n app get pod payments-0 -o yaml
```

In the Pod spec, check `containers[].lifecycle.preStop`, image, command/args, and `terminationGracePeriodSeconds`. The grace period typically starts once kubelet begins termination and includes `preStop` execution; if the hook consumes the entire budget, little time remains for the app to catch TERM and exit. Kubelet may allow a short extension in some versions if `preStop` overruns, though shutdown designs must not rely on that.

Example of a hook prone to dragging or hanging:

```yaml
terminationGracePeriodSeconds: 45
containers:
  - name: api
    image: registry.example.com/team/api:2.1.0
    lifecycle:
      preStop:
        exec:
          command:
            - /bin/sh
            - -c
            - "curl -fsS http://127.0.0.1:8080/drain"
```

In this configuration, `curl` lacks an explicit timeout and depends on the app and loopback HTTP path responding. If the handler blocks on a DB call or deadlocks, the hook can burn the entire grace period. This example is purely diagnostic; if the image lacks `/bin/sh` or `curl`, the hook fails instead of hanging.

Clean graceful shutdown design typically covers: flipping readiness to unready, stopping new request acceptance, draining open connections, flushing/committing within a bound, exiting the main process cleanly, and measuring shutdown duration under real load.

### 4.2. Check Signal Delivery to PID 1

A container might run `/bin/sh -c "/app/server & wait"` or a wrapper script that spawns child processes. If the script fails to forward `SIGTERM` to children or waits improperly, the app will not shut down on time. Invoking the executable directly or using `exec` where appropriate ensures clean signal delivery.

```yaml
# Example entrypoint for images that include /bin/sh
command: ["/bin/sh", "-c"]
args:
  - "exec /app/server --port 8080"
```

Do not tweak entrypoints directly in production for unverified experiments: confirm the image actually contains the executable, check startup dependencies, and verify how the process handles `SIGTERM`. Shutdown logs, metrics, and staging tests beat guessing from `Terminating`.

### 4.3. Impact on Traffic and Services

While a Pod terminates, EndpointSlice commonly marks the endpoint `terminating=true` and `ready=false` for older-client compatibility; `serving` may indicate whether the endpoint can still serve during draining. Exceptions exist in readiness behavior, such as Services with `publishNotReadyAddresses`. Never guess traffic routing solely from the `Terminating` label on a Pod.

If the Pod serves behind Service `payments`:

```bash
kubectl -n app get service payments -o yaml
kubectl -n app get endpointslices -l kubernetes.io/service-name=payments -o yaml
```

Inspect endpoints matching the Pod/UID, their `ready`, `serving`, and `terminating` flags, and whether replacement replicas are already Ready. Stopping new Service traffic **does not prove** in-flight connections have closed or no database writer remains active.

**Wait and observe** when the app is legitimately draining, the Node is healthy, and elapsed time remains inside the designed shutdown window. Track active connection counts, request durations, backlog metrics, open transactions, and replacement replica readiness.

## 5. Investigation Branch B: Finalizer Blocking Object Deletion

Finalizers are strings in `metadata.finalizers` used to ensure a controller or cleanup mechanism completes work before an object is removed from the API. When an object carrying finalizers receives a delete request, the API server sets `deletionTimestamp` yet retains the object until the finalizer list is empty.

Inspect finalizers:

```bash
kubectl -n app get pod payments-0 -o jsonpath='{.metadata.finalizers}{"\n"}'
kubectl -n app get pod payments-0 -o yaml
```

If you see an application-domain finalizer such as `example.com/storage-cleanup`, answer:

1. Which controller/system owns the finalizer, and is it running healthily?
2. What state is the finalizer protecting: leases, external resources, snapshots, transaction state, or cleanup steps?
3. Is that controller hitting RBAC, dependency, API, timeout, or resource failures?
4. Is there proof cleanup finished or the system has been safely isolated/fenced?

**Force deletion is not a reliable way to bypass finalizers.** `--force --grace-period=0` may shorten graceful wait, yet the API object stays blocked by remaining finalizers. Manually patching away finalizers bypasses the controller's cleanup contract and can orphan external resources or corrupt state; consider it only under a dedicated procedure with the finalizer owner after verifying consequences. This lesson intentionally omits commands for arbitrary finalizer removal.

Distinguish finalizers on a **Pod** from `kubernetes.io/pvc-protection` on a **PVC**: inspect which object is actually held. A PVC stuck in `Terminating` does not automatically mean the Pod itself carries a finalizer.

## 6. Investigation Branch C: Node Unready or Kubelet Failing Cleanup

### 6.1. Inspect the Node

```bash
kubectl -n app get pod payments-0 -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl get nodes -o wide
kubectl describe node worker-3
kubectl get node worker-3 -o yaml
```

`worker-3` is just an example name. Look for `Ready=True/False/Unknown`, heartbeat timestamps, memory/disk pressure conditions, taints, and Node Events. Proper RBAC is required to read cluster-wide Nodes; lacking permission is an RBAC limit, not proof the Node is healthy.

Node `NotReady` or `Unknown` is a vital signal, yet **is not definitive proof the VM/physical host is powered off**. A Node may simply be network-partitioned from the API server while app processes continue running and writing to storage or databases. If that Pod writes data, force-deleting it so the controller spawns a new Pod risks creating two concurrent writers.

Depending on platform and permissions, Node administrators may need to inspect kubelet logs, container runtime, control-plane-to-Node networking, compute instance state, and monitoring. Workload operators should supply Pod UID, Node, time window, Events, and request confirmation of **whether the old process stopped or was fenced**.

### 6.2. Storage and CSI Checks Are Mandatory for StatefulSets

```bash
kubectl -n app get pod payments-0 -o yaml
kubectl -n app get pvc
kubectl get pv
kubectl get volumeattachments
```

`VolumeAttachment` is cluster-scoped and may be restricted by RBAC; filter PVC/PV lists down to claims used by that Pod. Inspect Events and statuses from the CSI controller/operator if permitted. Verify:

- Which volumes, access modes (`ReadWriteOnce`, `ReadWriteOncePod`, `ReadWriteMany`), and old Node mounts does the Pod have?
- Could an old process/Node still be writing data or holding open file handles?
- Have the CSI driver and storage backend confirmed detach/unmount?
- Does the workload depend on independent leader election, leases, quorum, or fencing?

**`ReadWriteOnce` is not equivalent to application-level locking or writer fencing.** It constrains Node-level mounting under specific conditions, without proving two processes cannot write from the same Node or via another access path. `ReadWriteOncePod` narrows PVC usage further where supported, yet still does not replace verifying old-process termination on an isolated Node before risky actions.

For stateful workloads, the safe order is typically **verify Node and old writer state → perform required fencing/locking per runbook → confirm storage can safely transfer ownership → only then consider force deletion so the controller recreates the Pod**. If these checks remain unconfirmed, escalate to infrastructure and storage owners.

## 7. Eviction, PodDisruptionBudget, and Why Drain Can Be Blocked

When running `kubectl drain`, for many managed Pods the client sends requests to the **Eviction API**. Eviction checks PDBs to prevent dropping available Pods below the declared threshold during voluntary disruptions. If the PDB forbids disruption, eviction is rejected or waits—a different path from a Pod whose deletion was already accepted with `deletionTimestamp`.

Observation commands:

```bash
kubectl -n app get pdb
kubectl -n app describe pdb payments-pdb
kubectl -n app get pods -o wide
kubectl -n app get deployments,statefulsets
```

Verify the PDB's selector matches the Pods, `disruptionsAllowed`, and Ready replicas. If `disruptionsAllowed=0`, check for missing replicas, failing readiness, quorum/capacity limits, or an overly strict PDB. Do not delete Pods directly to "bypass the PDB" when the goal is a safe drain; direct deletion skips eviction safeguards.

Examples:

- A Deployment has 3 replicas and a PDB requires at least 2 Pods Available; draining a Node waits if another replica is unready.
- A 3-replica StatefulSet has only 2 healthy members; another eviction could break quorum if safeguards were bypassed.

If a Pod already has `deletionTimestamp` yet fails to vanish, return to the graceful shutdown, Node, finalizer, and cleanup branches. Increasing `drain` timeout will not fix a stuck finalizer or hung process.

## 8. Decision Criteria Before Force Deleting

`kubectl delete pod --force --grace-period=0` instructs the API to remove the object immediately **without waiting for kubelet confirmation that processes stopped**. If the Node is disconnected from the control plane, the old process can keep running. The controller may then create a replacement while the old instance stays active out of the API server's sight.

### 8.1. Risk Matrix by Workload Type

| Workload / Situation | Force-Delete Risk | Verify First |
| --- | --- | --- |
| Stateless Deployment, multiple healthy replicas, no local state | Relatively low, though in-flight requests drop and replacement load spikes | Is Pod still taking traffic, are new replicas Ready, is Node still running? |
| Queue-backed API/worker | Risk of duplicate or lost processing without proper checkpoint/ack | Ack/retry semantics, idempotency, in-flight jobs, consumer groups |
| Running Job/CronJob | Re-runs task or orphans partial external side effects | Safe retryability, checkpoints, transactions, external locks |
| StatefulSet with PVC / persistent identity | Very high: two processes with same ordinal, write contention, split-brain/corruption | Old Node fenced, leases/quorum, volume detached, owner sign-off |
| Node `Unknown`, old process state unverified | High even for seemingly stateless workloads | Infrastructure proof of Node/instance and app termination |
| Pod with cleanup finalizer | Risks leaving orphaned external dependencies; force does not clear finalizers | Finalizer owner, cleanup status, recovery runbook |

### 8.2. Six Mandatory Questions

Before running force delete in production, decision-makers must be able to answer:

1. **Right object?** Are cluster/context, namespace, Pod name, UID, owner, Node, and deletion timestamp verified?
2. **Why is it stuck?** Legitimate graceful shutdown, hung hook, finalizer, kubelet, or storage? Is there enough evidence to rule out a stale display?
3. **Is the old process still alive?** Have kubelet/runtime evidence or infrastructure checks confirmed the old Node/process stopped? If the Node is unreachable, is proper fencing in place?
4. **Is stateful data involved?** Could PVCs, database transactions, leader leases, queue acks, shared locks, in-flight requests, or local storage be affected?
5. **Is replacement safe?** How will the controller spawn the new Pod, are enough replicas serving, and what are capacity, readiness, and PDB/quorum states?
6. **Who approves and how will we verify?** Are the runbook, service/infra owners, duplicate-writer checks, rollback/recovery steps, and evidence logging clear?

If questions 3 or 4 remain unanswered for a StatefulSet or critical data workload, **do not force delete**. Wait for verification/fencing or escalate properly. Prolonged `Terminating` is a symptom to investigate; it does not grant permission to force delete.

### 8.3. Distinguishing Commonly Misunderstood Commands

| Command / Invocation | Effect |
| --- | --- |
| `kubectl delete pod NAME -n NAMESPACE` | Standard deletion request using configured graceful termination |
| `kubectl delete pod NAME -n NAMESPACE --wait=false` | Client does not wait for completion; **does not mean** force delete or that the Pod stopped |
| `kubectl wait --for=delete pod/NAME -n NAMESPACE --timeout=120s` | Waits for object disappearance from API; does not issue deletion itself |
| `kubectl delete pod NAME -n NAMESPACE --force --grace-period=0` | Force delete; may skip kubelet stop confirmation; risks orphaned running processes |
| Patching `metadata.finalizers` | Bypasses controller cleanup contract; never a default fix |

**Example force-delete command for recognition only—run strictly after full assessment and approval:**

```bash
kubectl -n app delete pod payments-0 --force --grace-period=0
```

In practice, this is a **mutating command** that can immediately trigger the controller to create a new Pod. Never copy commands from documentation into production without verifying Pod identity and the risks above. On Pods with finalizers, the object can still remain because finalizers were not cleared. Never spam repeated force deletes to fix an undiagnosed hang.

## 9. Incident Decision Workflow

```mermaid
flowchart TD
    A["Pod shows Terminating abnormally long"] --> B["Verify cluster, namespace, UID, deletionTimestamp"]
    B --> C{"Graceful shutdown still within expected window?"}
    C -->|Yes| D["Observe logs/draining, capacity, EndpointSlice"]
    C -->|No or unclear| E["Inspect finalizers, containers, Node, Events, volumes"]
    E --> F{"Any uncompleted finalizers?"}
    F -->|Yes| G["Contact/restore controller owning cleanup"]
    F -->|No| H{"Could old Node/process still run?"}
    H -->|Yes or unknown| I["Verify live state; fence if needed"]
    H -->|Confirmed safely stopped| J["Check workload/volume/PDB/quorum and replacement readiness"]
    I --> J
    J --> K{"Risks mitigated and approved?"}
    K -->|Not yet| L["Halt force delete; investigate or escalate"]
    K -->|Yes| M["Consider controlled force delete"]
    M --> N["Verify new Pod, workload, volume, and data"]
    D --> O["Wait for valid exit and verify"]
    G --> O
```

The branch from "verify live state" to replacement evaluation **is only valid once necessary safety prerequisites are met**, especially fencing for stateful systems; never interpret Node `NotReady` alone as authorization to delete.

### Minimum Evidence Template

```text
Cluster/context:    prod-eu-1
Namespace:          app
Pod / UID:          payments-0 / 12345678-aaaa-4444-bbbb-123456789abc
Owner:              StatefulSet/payments
Node:               worker-3
Deletion timestamp: 2026-11-29T03:15:00Z
Grace period:       30s
Finalizers:         []
Node Ready:         Unknown (does not prove process stopped)
PVC:                data-payments-0 (must verify mount/attach)
Replica/quorum:     Unconfirmed
Conclusion:         Not eligible for force delete; escalate to infra to inspect/fence Node
```

This template emphasizes evidence and conclusion boundaries. When escalating to another team, include Pod UID and timestamps rather than just writing "Pod is hung".

## 10. Typical Scenarios

### Scenario A: Pod with `preStop` Finishing Open Connections

**Facts:** A Pod in Deployment `web` has a 120-second grace period and has been `Terminating` for 50 seconds; Node `Ready=True`; logs say "draining 25 requests"; remaining replicas are Ready and serving new traffic.

**Preliminary conclusion:** shutdown is progressing within expected bounds. Force deleting now would abort requests and drive retries. Continue watching connection metrics, observe up to the designed window, verify endpoint readiness, and trace stalled requests only if it overruns.

**Post-incident improvements:** bound timeouts on `preStop` and individual requests, calibrate shutdown windows from real latency, and verify SIGTERM/PID 1 handling.

### Scenario B: Containers Exited Yet Finalizer Persists

**Facts:** Container shows `state.terminated`, Node is healthy, shutdown window elapsed; Pod YAML has `metadata.finalizers: ["example.com/backup-cleanup"]`.

**Preliminary conclusion:** finalizer handling needs investigation. Force delete with grace 0 will not clear finalizers. Identify the controller owning the finalizer, inspect its logs/permissions/dependencies, and confirm backup/cleanup before deciding how to fix cleanup.

**Mistake to avoid:** patching `finalizers: []` just to tidy the screen; external backup state may be left inconsistent.

### Scenario C: StatefulSet on an Unreachable Node

**Facts:** `db-0` is `Terminating`, Node `worker-3` flipped to `Ready=Unknown`; PVC backs a database volume. Kubernetes receives no heartbeat, yet the underlying compute instance state is unverified.

**Preliminary conclusion:** insufficient evidence that `db-0` stopped writing. Force deleting could let the StatefulSet recreate `db-0` in the API with the same identity while the old writer remains active.

**Appropriate action:** engage Node/storage admins and database owners, inspect the old host, enforce fencing/leases/quorum, detach the volume, and fail over per runbook. Only once safe, consider force delete and verify integrity.

### Scenario D: `kubectl drain` Waiting on PDB

**Facts:** Draining a Node pauses on evicting a Deployment Pod; PDB reports `disruptionsAllowed=0` because another replica is unready, and that Pod has no `deletionTimestamp`.

**Preliminary conclusion:** this is not a Pod stuck in `Terminating`; the Eviction API is protecting availability. The right path is restoring readiness/capacity or managing the budget via procedure, rather than deleting Pods directly to bypass PDBs.

### Scenario E: Old Pod Gone After Force Delete Yet Storage Still Fails

**Facts:** Old Pod vanished, controller spawned a replacement Pod, yet the new Pod stays `ContainerCreating` with volume attach/mount Events.

**Preliminary conclusion:** force delete only altered API state; it did not guarantee the old Node released storage attachments. Investigate CSI/PV/PVC/VolumeAttachment and the old writer rather than repeatedly deleting the new Pod. For databases, verify data access exclusivity before allowing writes again.

## 11. Verification After Pod Termination or Remediation

Successful resolution requires proving **service recovery** and **absence of lingering side effects from the old Pod**. Simply seeing the Pod name disappear from `kubectl get` is insufficient.

```bash
# Has the old object disappeared?
kubectl -n app get pod payments-0

# Check owning workload and new Pods (if any).
kubectl -n app get statefulsets,deployments
kubectl -n app get pods -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp

# If Deployment, substitute actual name.
kubectl -n app rollout status deployment/payments --timeout=120s

# If app serves traffic via a Service:
kubectl -n app get endpointslices -l kubernetes.io/service-name=payments -o yaml

# If using volumes:
kubectl -n app get pvc
kubectl get volumeattachments
```

`kubectl -n app get pod payments-0` returning `NotFound` can be expected after successful deletion; if the same name reappears in a StatefulSet, compare the **new UID** to distinguish the recreated Pod. The `rollout status` command above applies only when an actual Deployment exists; for a StatefulSet, check `readyReplicas`, `updatedReplicas`, and `currentRevision/updateRevision` per version and strategy, plus application health checks.

Workload-dependent verification points:

1. **Controller:** desired vs. current replicas, Ready Pods, rollout complete, no create/delete thrashing.
2. **Traffic:** Service/EndpointSlice, request errors, timeouts, latency, active sessions, and SLOs.
3. **Data:** PVC attached cleanly to the right Node, no stray writers/leases, no split-brain, consistent replication/quorum.
4. **Background work:** queue backlog, ack/retries, duplicate or dropped jobs.
5. **Infrastructure:** Node and CSI show no lingering stop/unmount/attach errors; no recurring failure Events.
6. **Audit trail:** record Pod UID, retained logs/Events, decision rationale, and fencing/approval evidence in the incident record; scrub Secrets/tokens before sharing.

To wait read-only for a Pod to disappear:

```bash
kubectl -n app wait --for=delete pod/payments-0 --timeout=120s
```

This wait only confirms the object disappeared from the API within the timeout; if it times out, continue investigating rather than automatically switching to force delete.

## 12. Common Mistakes and Self-Check Exercises

| Misconception | Accurate Understanding |
| --- | --- |
| "Terminating is a Pod phase so `status.phase` must equal Terminating." | It is typically a display status when `deletionTimestamp` is set; phase may remain `Running` |
| "After 30 seconds the process is definitely dead." | Kubelet may not have received the request, Node may be partitioned, or cleanup/finalizers may still be running |
| "Force delete guarantees kubelet killed the process." | The API can delete the object without waiting for Node confirmation |
| "Node NotReady means the machine is powered off." | The Node may only have lost control-plane connectivity while still running and writing storage |
| "ReadWriteOnce completely prevents double writers." | Access modes do not replace application locks, leases, fencing, and verifying old processes |
| "PDB causes a deleting Pod to hang." | PDB primarily governs eviction requests before acceptance; once `deletionTimestamp` exists, inspect other branches |
| "Just delete the finalizer and it's done." | Finalizers are cleanup contracts; stripping them can orphan resources or leave unsafe data state |
| "Old Pod gone from API means the incident is over." | Must verify workload, endpoints, data, volumes, and old processes proportional to risk |

**Practice questions:**

1. A `Terminating` Pod shows `status.phase=Running`. Which two metadata fields confirm deletion was requested?
2. A Deployment Pod has been draining for 80 seconds out of a 120-second grace budget with active requests remaining—what should you observe before taking further action?
3. Why is a StatefulSet Pod on an `Unknown` Node high-risk for `--force --grace-period=0`? What safety evidence is needed?
4. When a Pod carries a custom finalizer, why is force deletion not the right root-cause fix?
5. A `drain` operation cannot evict a Pod due to a PDB. How does this differ from a Pod that already has `deletionTimestamp` yet fails to disappear?
6. After a force delete, the replacement Pod reports a volume attach error. Which sources must be cross-checked to prevent split-brain writes?

**Expected outcome:** learners know to start from `deletionTimestamp`, grace period, finalizers, owner, and Node; read Events/logs/probes/storage in context; distinguish valid graceful termination from cleanup failures; evaluate PDBs and replacement risks; and only consider force deletion once old-process stop, data safety, and operational approval are confirmed. In desired-state orchestration, **removing an object from the API and stopping a workload's real-world side effects are two separate facts that must be verified independently**.
