# Resource Version, Generation, and Concurrent Update Handling in Kubernetes

## 1. Why Distinguish Versions of an Object?

A Deployment can be touched by multiple actors nearly simultaneously: an engineer changing an image via `kubectl`, a GitOps system syncing manifests, an HPA adjusting replica counts, and the Deployment controller updating rollout status. If one actor overwrites data just modified by another, the system risks a **lost update**.

Kubernetes addresses many of these situations using an API built on the **desired state** model and **optimistic concurrency control**. On API objects, three concepts often appear together yet carry distinct meanings:

- `metadata.resourceVersion`: a version marker of the **stored object**, used for change detection, write preconditions, and event watching.
- `metadata.generation`: the generation of the **desired state**, typically incrementing when `spec` changes on resource types that support this semantic.
- `status.observedGeneration`: the generation that the **controller reports having observed/processed**; the exact field location depends on the resource/controller and not every type includes it.

After this lesson, you will be able to explain the meaning of these fields, intentionally reproduce a `409 Conflict` concurrent update error, choose low-risk remediation methods, read controller status, and understand the `list → watch → relist` cycle.

The overarching context is the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module: deploying, updating, monitoring, and troubleshooting workloads based on desired state, combining knowledge of Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling.

## 2. Reading an Object Through the Kubernetes API

A Kubernetes resource typically consists of identification info (`apiVersion`, `kind`), metadata (`metadata`), desired configuration (`spec`), and observed state (`status`) if the object type has those fields.

The example below only **illustrates fields in an API response** for a Deployment; do not use it verbatim as a creation manifest because `resourceVersion`, `generation`, and `status` are all system-managed.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: rv-lab
  resourceVersion: "rv-B"  # Symbolic string, NOT a valid value to submit to the API
  generation: 4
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
          image: nginx:stable-alpine
status:
  observedGeneration: 3
  availableReplicas: 2
```

In this illustrative scenario, `spec.replicas: 3` is the desired request, while `status.availableReplicas: 2` is the state observed by the controller. `generation: 4` versus `observedGeneration: 3` suggests the controller has not yet reported observing the latest generation. When both values match, the controller has acknowledged that generation; **you cannot conclude from equality alone that the Deployment is ready**.

> The fields above are managed by the API server and controllers under different rules. Do not manually set `resourceVersion` or `generation` in GitOps manifests, and do not treat `status` as a place to declare workload desired state.

## 3. `metadata.resourceVersion`: Object Version and Write Preconditions

### 3.1. What Does Resource Version Mean?

The API server assigns `resourceVersion` as an **opaque string** for versioned resources. When an object write modifies it, the version value may change. This is not a semantic version like `1.2.3`, a wall-clock timestamp, or a count of `spec` edits.

Safe usage rules:

1. **Keep it as an unmodified string**; do not cast to an integer and do not assume values from two different objects can be compared with less-than/greater-than.
2. For a full-object update via `PUT`, pass the previously read `resourceVersion` as a precondition before writing. If the currently stored object differs, the API server may return `409 Conflict`.
3. For change tracking, use the `resourceVersion` from a `LIST` response to initiate `WATCH` for subsequent events; do not invent or increment the value yourself.
4. Do not treat a higher `resourceVersion` as proof that a rollout finished: the controller could be writing `status` updates while Pods are still not Ready.

A change to `metadata.annotations` or `status` can produce a new `resourceVersion` **without creating a new `spec` generation**. Conversely, a Pod change does not automatically mean the Deployment's `resourceVersion` changed; each object has its own version.

### 3.2. How Do GET, PATCH, and PUT Differ Under Contention?

| Operation Type | Meaning | What to Watch Out For |
| --- | --- | --- |
| `GET` | Reads a snapshot of the object and its current `resourceVersion` | Snapshot can become stale immediately after receipt |
| `PUT`, e.g., `kubectl replace` | Sends the **entire** modified object along with the expected `resourceVersion` | Can hit `409` if any party updated the stored copy |
| `PATCH` | Sends only the changed portion; supports JSON Patch, JSON Merge Patch, and Strategic Merge Patch depending on API type | Not every patch automatically checks stale versions; can overwrite a shared field if preconditions are missing |
| Server-Side Apply | Declares the fields an actor intends to manage; the API server tracks **field ownership** in `managedFields` | Can report field ownership conflicts; different cause from a `PUT` with stale `resourceVersion` |
| `WATCH` | Receives a stream of object change events | Must handle disconnects, expired versions (`410 Gone`), and resynchronization |

**Lost update example:** A reads `replicas: 2`; B raises it to 4; A sends back an old copy containing `replicas: 2` alongside another edit. With a full update conditioned on `resourceVersion`, the API rejects the stale copy so A reads again. If A used an unconditional patch directly modifying `replicas`, the request could overwrite B's decision. Thus **choosing the right API operation and setting proper preconditions** matters more than merely knowing the `resourceVersion` field name.

### 3.3. `409 Conflict` Does Not Always Have the Same Cause

`409` can occur due to:

- **Stale `resourceVersion`:** an update requires matching the read copy, but another user/controller already modified the object.
- **Server-Side Apply conflict:** an actor tries to modify a field currently owned by another field manager. The API server can reject it even when the client did not send a stale `resourceVersion`.

Resolution differs: for stale copies, **GET again and recompute the change**; for field ownership disputes, determine who should manage that field and adjust ownership boundaries.

## 4. `metadata.generation`: Version of Desired State

### 4.1. When Does Generation Increment?

`metadata.generation` is an integer managed by the API server, representing the **generation of desired configuration** per each resource type's strategy. For a Deployment, changing `spec` (such as replica count or container image in the Pod template) typically increments generation. A controller writing only `status` or a user editing annotations on the **Deployment's metadata** generally does not increment generation.

Specific distinctions:

| Action on Deployment | `resourceVersion` | `generation` |
| --- | --- | --- |
| Create Deployment | Assigned by API server | Receives initial generation |
| Change `spec.replicas` from 2 to 3 | Changes | Increments |
| Change image in `spec.template.spec.containers` | Changes | Increments |
| Modify only `metadata.annotations` of the Deployment itself | Changes | Usually stays unchanged |
| Controller updates `status` | Changes | Usually stays unchanged |
| Only related Pods receive new events; Deployment itself is untouched | Not necessarily changed | Not necessarily changed |

Note the difference between an annotation on the Deployment's `metadata.annotations` and an annotation inside `spec.template.metadata.annotations`: the second belongs to the **Pod template inside `spec`**, so changing it increments generation and can trigger a new rollout.

**Scope of applicability:** Do not treat Deployment behavior as an invariant law for every object type or CRD. Each API resource has its own update strategy. For custom resources, inspect that type's schema, controller documentation, and `observedGeneration` placement.

### 4.2. Generation Is Not Rollout Revision

Deployments also carry the `deployment.kubernetes.io/revision` annotation used by the Deployment controller to track **Pod template/ReplicaSet** versions in rollout history.

- `generation` describes the desired-configuration generation of the **Deployment**; changing `replicas` can increment generation without creating a new ReplicaSet.
- `deployment.kubernetes.io/revision` primarily ties to **Pod template rollout** history.
- `resourceVersion` describes the storage version of the **API object**, including when status changes.

Therefore, do not substitute any one of these three fields for another in dashboards or update scripts.

## 5. `observedGeneration`: Has the Controller Seen the New Config?

The Deployment controller reads `spec` via the API, orchestrates ReplicaSets/Pods, and updates `status`. `status.observedGeneration` reflects the Deployment generation that the controller **has observed/processed enough to report status**, not a guarantee that all replicas are Ready.

Typical state flow:

```mermaid
sequenceDiagram
    participant U as Operator
    participant A as API server
    participant C as Deployment controller
    participant N as Scheduler and kubelet
    U->>A: PATCH spec.replicas = 3
    A-->>U: new resourceVersion; generation = 5
    C->>A: GET/WATCH Deployment generation 5
    C->>N: Ensure desired replica count
    C->>A: Update status.observedGeneration = 5
    N-->>C: Pod/ReplicaSet state changes
    C->>A: Update availableReplicas, conditions
    A-->>U: GET latest status
```

Steps occur **asynchronously**; the update order of individual `status` fields may differ from the illustration. Do not use the diagram to predict readiness timing.

| Observation | Interpretation and Next Step |
| --- | --- |
| `observedGeneration < generation` | Controller has not yet reported observing the latest desired generation; check controller/rollout and wait within a reasonable window |
| `observedGeneration = generation`, `availableReplicas` short of target | Controller has seen the new config, but the app is not ready yet; inspect Pods, readiness probes, image pulls, scheduling |
| `observedGeneration = generation`, ready replicas met | Positive signal; still verify rollout/availability conditions matching system requirements |
| `observedGeneration` field absent | That API/controller may not publish this field; do not automatically assume the controller is broken |

For Deployments, also run:

```bash
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab rollout status deployment/web --timeout=180s
kubectl -n rv-lab describe deployment web
```

Inspect `status.conditions` (e.g., `Available`, `Progressing`), `updatedReplicas`, `readyReplicas`, `availableReplicas`, and events. In real rollouts, deciding "success" must rely on completion conditions and application health, not just comparing generation numbers.

> With custom controllers, the field name/location may differ, such as `status.conditions[*].observedGeneration`. If writing your own controller, explicitly publish which generation was reconciled and update status via the corresponding subresource.

## 6. Hands-On: Reproducing Concurrent Updates on a Test Cluster

This lab uses a small Deployment in a separate namespace. You need a learning Kubernetes cluster, reachable `kubectl`, and permissions to create Deployments/namespaces. **Check your context before running**; do not perform this conflict exercise on production workloads.

### 6.1. Initialize the Deployment

```bash
kubectl config current-context
kubectl cluster-info

kubectl create namespace rv-lab
kubectl -n rv-lab create deployment web --image=nginx:stable-alpine
kubectl -n rv-lab rollout status deployment/web --timeout=180s
kubectl -n rv-lab get deployment web -o yaml
```

If the `rv-lab` namespace already exists from a prior session, confirm the resources belong to the lab before reusing or choose a different namespace. This guide assumes a newly created namespace.

Note three fields from the YAML output:

- `metadata.resourceVersion`: current version string.
- `metadata.generation`: desired generation.
- `status.observedGeneration`: generation observed by the controller; may update slightly behind `generation`.

You can extract individual fields for easy comparison **without installing `jq`**:

```bash
kubectl -n rv-lab get deployment web -o jsonpath='{.metadata.resourceVersion}'
kubectl -n rv-lab get deployment web -o jsonpath='{.metadata.generation}'
kubectl -n rv-lab get deployment web -o jsonpath='{.status.observedGeneration}'
kubectl -n rv-lab get deployment web -o jsonpath='{.status.availableReplicas}'
```

Each JSONPath command may omit a trailing newline; subsequent commands still run independently. If `observedGeneration` is empty, read again after the controller reconciles.

### 6.2. Using Two Actors to Create a Stale `resourceVersion`

In **Terminal A**, save an older snapshot of the Deployment:

```bash
kubectl -n rv-lab get deployment web -o yaml > web-stale.yaml
```

In **Terminal B**, immediately update `spec.replicas` on the same Deployment:

```bash
kubectl -n rv-lab scale deployment/web --replicas=2
kubectl -n rv-lab get deployment web -o yaml
```

Back in **Terminal A**, try submitting the saved snapshot as-is, which contains the pre-update `resourceVersion`:

```bash
kubectl replace -f web-stale.yaml
```

Expected result: the API **rejects** the `replace` operation with an error similar to `Error from server (Conflict) ... the object has been modified` (HTTP `409`). This is intentional protection: Terminal A cannot blindly overwrite a newer update with an entire stale copy.

You can inspect the state again after the error:

```bash
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab get deployment web -o wide
```

The rejected `replace` does not delete the Deployment and does not undo Terminal B's `scale`. If a controller wrote `status` between commands, `resourceVersion` may change further; that does not affect the lesson's point.

### 6.3. Recovering Properly After a Conflict

Suppose the intent in Terminal A is to raise replicas from the current value 2 to 3. First read the latest copy, confirm operational intent, and use a conditional operation:

```bash
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab scale deployment/web --current-replicas=2 --replicas=3
kubectl -n rv-lab rollout status deployment/web --timeout=180s
```

`--current-replicas=2` is a **precondition check**: if the current desired replica count is no longer 2, the scale operation is rejected instead of silently overwriting. Re-read and decide how to handle it if the condition no longer holds; do not just bump it to a higher number to force success.

If the application runs with an HPA controlling the replica field, inspect the HPA and autoscaling policy before manual scaling. On real systems, a field should have a single clear decision owner.

For controller programs needing to modify multiple fields, the general workflow is:

```text
Loop with bounded retries:
  1. GET current object from API.
  2. Recompute desired change on the freshly read copy.
  3. UPDATE with corresponding resourceVersion/precondition.
  4. If 409 due to stale version: brief backoff, return to step 1.
  5. If another error: log and return error per cause.
Retries exhausted: report error so humans/controllers can investigate.
```

**Do not** keep the same stale snapshot and resend it repeatedly; that is not conflict handling. When using Kubernetes client libraries, prefer helpers supporting `RetryOnConflict` with explicit **refetch + recompute** logic.

### 6.4. Comparing `resourceVersion` and `generation` After Metadata Edits

Read both `resourceVersion` and `generation` before running:

```bash
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab annotate deployment web training.kubernetes.io/note=metadata-only --overwrite
kubectl -n rv-lab get deployment web -o yaml
```

Expected observation for Deployment: `resourceVersion` changes when the metadata annotation is written, while `generation` typically stays unchanged because `spec` did not change. `status.observedGeneration` also has no reason to increment merely from this annotation edit.

Next, modify an actual `spec` value to compare. After Step 6.3, desired replicas are 3; reduce to 1 to observe generation incrementing:

```bash
kubectl -n rv-lab scale deployment/web --current-replicas=3 --replicas=1
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab rollout status deployment/web --timeout=180s
```

After updating `spec.replicas` from 3 to 1, the Deployment's `generation` increments when the API accepts the change. `resourceVersion` may change **multiple times** as the controller continues updating status for that same generation.

### 6.5. Cleanup

Once finished checking and with the context still pointing to the practice cluster:

```bash
kubectl config current-context
kubectl delete namespace rv-lab
```

The `web-stale.yaml` file on your workstation is only an experimental snapshot; you can delete **just that file** when no longer needed. Never commit snapshots containing old `resourceVersion` values into a GitOps repository for application to other environments.

## 7. Conditional PATCH and Server-Side Apply

### 7.1. JSON Patch with a `test` Operation

When only a few fields need updating, `PATCH` can be more suitable than replacing the entire object. Still, a patch that does not check prior state can collide with another user's operation.

JSON Patch supports a value-checking operation:

```json
[
  {"op": "test", "path": "/spec/replicas", "value": 2},
  {"op": "replace", "path": "/spec/replicas", "value": 3}
]
```

The API applies the change only if the `test` operation succeeds. If replicas are no longer 2, the patch is rejected and you must re-evaluate your intent. This is an example of a precondition on a **business field**; you can also use `test` on `/metadata/resourceVersion` to bind to a specific snapshot, using the exact value just read.

In CLI, sample syntax for terminals supporting single quotes (Bash/PowerShell):

```bash
kubectl -n rv-lab patch deployment web --type=json -p='[{"op":"test","path":"/spec/replicas","value":2},{"op":"replace","path":"/spec/replicas","value":3}]'
```

Run this command **only while the namespace/Deployment still exist and currently have `replicas: 2`**; if you already ran Step 6.5, recreate the lab first. On Windows `cmd.exe`, quoting rules differ; use a patch file instead of copying single-quoted strings verbatim.

Do not assume a failed `test` operation always returns one fixed HTTP status code; read the returned message and current state.

### 7.2. Server-Side Apply Protects Field Ownership

Server-Side Apply (SSA) lets an actor manage a set of fields; the API server records this in `metadata.managedFields`. For instance, a GitOps system manages the image and Pod template config; another actor attempting to change a GitOps-managed field may encounter an ownership conflict.

```bash
kubectl -n rv-lab get deployment web -o yaml --show-managed-fields
```

Inspect `managedFields` to understand who wrote which fields. When applying manifests via SSA, clearly standardize each actor's field manager:

```bash
kubectl apply --server-side --field-manager=training-gitops -f deployment.yaml
```

`deployment.yaml` is your actual declarative manifest, not a `web-stale.yaml` snapshot containing API versions/status. The command above is illustrative syntax; the file must exist, be valid, and describe a namespace/Deployment you are permitted to manage.

Do not use `--force-conflicts` as a default "fix". That flag can take over field ownership from another actor and create a continuous overwrite loop with GitOps/controllers. First determine who the intended owner of the field is, then adjust manifests or divide responsibilities.

### 7.3. Why Does `status` Need Its Own Subresource?

Many resources, including Deployment, have a `/status` subresource. Controllers update observed state via a separate endpoint, decoupled from desired-config changes. For resource types supporting `/status`:

- Writing to the main object to change `spec` does not mean a client can arbitrarily set `status`.
- Updating/patching `/status` should not change `spec`; enforcement rules are defined by the API resource.
- RBAC can grant separate permissions for `deployments` and `deployments/status`.

Check the current account's permissions when needed:

```bash
kubectl auth can-i update deployments -n rv-lab
kubectl auth can-i update deployments/status -n rv-lab
```

This matters when writing Kubernetes Operators: the controller reflects state via `status`, while users/GitOps express intent via `spec`. Separating the two flows reduces unnecessary contention, though the object's **`resourceVersion` can still change** after a status write.

## 8. Using `resourceVersion` During LIST and WATCH

`resourceVersion` also serves another problem: watching changes across many objects without continuous GET polling.

A client/controller typically:

1. Performs a `LIST` on a resource collection, receiving both the items **and** the List's `metadata.resourceVersion`.
2. Builds initial local state from the returned list.
3. Opens a `WATCH` starting from the List's `resourceVersion` to receive `ADDED`, `MODIFIED`, `DELETED` events (and other event types per the API).
4. When the watch stream disconnects, resumes watching from the last tracked version properly; when that version is too old and the API returns `410 Gone`, **re-LISTs** to restore a snapshot before continuing `WATCH`.

Illustrative HTTP model for the Deployment endpoint in a namespace:

```http
GET /apis/apps/v1/namespaces/rv-lab/deployments
# Read metadata.resourceVersion from the LIST response, call it <LIST_RV>

GET /apis/apps/v1/namespaces/rv-lab/deployments?watch=1&resourceVersion=<LIST_RV>
# Receive ADDED / MODIFIED / DELETED events...
```

This is a request model for understanding the API, not a shell command to run directly. In real applications, use the Kubernetes client/informer library for your language; they handle complex caching, watching, relisting, and retries beyond this example.

A quick way to observe from the CLI:

```bash
kubectl -n rv-lab get deployments --watch
```

Open this command in a separate terminal, then modify the Deployment from another terminal to see output updates (assuming permissions and the namespace still exists).

### 8.1. Distinguishing `resourceVersion` of a List from an Item

In a `LIST` response:

- `list.metadata.resourceVersion` lets the client identify the synchronization point for the **entire list**, suitable for starting a subsequent watch.
- `items[i].metadata.resourceVersion` describes the version of **each individual item** and may differ across items.

Do not take the `resourceVersion` of the "last item in the list" as a substitute for the list `resourceVersion`; item display order is not the commit order of all changes.

### 8.2. `410 Gone` Differs from `409 Conflict`

| HTTP Status | Typically Encountered When | Remediation |
| --- | --- | --- |
| `409 Conflict` | UPDATE has stale version or SSA ownership conflict | Re-GET and recompute change; or resolve ownership |
| `410 Gone` | WATCH requests a `resourceVersion` too old, no longer in servable history | Perform a fresh LIST to resync cache, then WATCH from the new list `resourceVersion` |
| `403 Forbidden` | ServiceAccount/User lacks permission on resource or subresource | Inspect RBAC and confirm required permissions; do not solve by endless retries |
| `429 Too Many Requests` | API server is rate-limiting | Controlled backoff/retry and respect `Retry-After` if provided |

Watch streams may emit `BOOKMARK` events to aid progress tracking; bookmark delivery timing is not guaranteed. Even with bookmarks, clients need recovery logic when watches disconnect or expire. A cache must not be treated as guaranteed latest state at all times; decisions requiring strong guarantees must use conditional API updates.

## 9. Safe Operations When Multiple Controllers Update Concurrently

A real Kubernetes system has multiple asynchronous reconciliation loops. HPA, GitOps, admission webhooks, and operators may interact with the same resource; the goal is preventing multiple actors from fighting over a single field and causing oscillation.

| Scenario | How to Detect | How to Handle |
| --- | --- | --- |
| Job updates whole Deployment with previously read YAML | `409 Conflict` on `replace` or client update | Re-GET, recompute changes, send updated copy with precondition |
| GitOps keeps reverting image to old value | Event history, GitOps sync, and `managedFields` | Identify source of truth; update source manifest or hand over field ownership clearly |
| HPA and manual scaling pull `replicas` back and forth | `kubectl get hpa`, `kubectl describe hpa`, replica history | Inspect HPA config; avoid long-term manual control of the same field |
| New `generation` but `observedGeneration` hasn't caught up | `get deployment -o yaml`, controller logs/events | Check reconcile progress, controller health, and API errors; allow brief lag |
| `observedGeneration` caught up yet Pods are not Ready | `rollout status`, `describe pod`, `get events` | Diagnose scheduling, image pull, probes, network/volumes; equal generation does not prove readiness |
| Watch client stops updating | `watch` logs, `410 Gone`, connection timeouts | Relist and reopen watch from new list RV; monitor cache lifecycle |
| Controller retries conflicts endlessly | `409` rate, reconcile logs, latency | Bounded retries/backoff; resolve field ownership, avoid contention loops |
| Controller cannot update `status` | `403 Forbidden`, RBAC rules | Grant right subresource permissions if approved; do not work around by writing `spec` |

**Principles for safe controller implementation:**

- Write **idempotent** reconcilers: re-running with the same target produces no unnecessary changes.
- Start from the latest source of truth and apply small, meaningful changes; do not hold stale object copies for long.
- On version conflicts, re-GET and recompute intent. Set retry limits and backoff so you do not overload the API server.
- Track convergence using `generation`, `observedGeneration`, status conditions, Pod health, and events; each indicator answers a different question.
- Split responsibilities cleanly: users/GitOps manage declarative `spec`, controllers report `status`; HPA or autoscalers should have designed control over replicas.
- Do not log full sensitive objects, Secrets, or tokens just to trace versions; when investigating, prioritize name, namespace, generation, `resourceVersion`, error type, and relevant field info.

## 10. Comprehension Exercises

### Exercise 1 — Interpreting an Update Sequence

Suppose a Deployment goes through the following timestamps (**RV codes are symbolic labels with no numeric ordering**):

| Time | Action | `resourceVersion` | `generation` | `observedGeneration` |
| --- | --- | --- | --- | --- |
| T0 | Deployment stable with two replicas | `rv-A` | 7 | 7 |
| T1 | User changes `spec.replicas` to three | `rv-B` | 8 | 7 |
| T2 | Controller records generation 8 in status | `rv-C` | 8 | 8 |
| T3 | User adds an annotation to Deployment metadata | `rv-D` | 8 | 8 |

Answer: Does T1 prove three Pods are Ready yet? Why can T2 change `resourceVersion` while `generation` remains 8? Does T3 trigger a new Pod template rollout?

**Hint:** T1 only reflects desired state; T2 writes `status`, not `spec`; T3 only edits Deployment metadata.

### Exercise 2 — Choosing an Update Operation

Two operators edit `spec.replicas` concurrently. A reads 2, B changes it to 4, and A wants to set it to 3. Compare:

- A runs `kubectl replace` with the previously read `resourceVersion`.
- A runs an unconditional patch setting `replicas: 3`.
- A runs `kubectl scale --current-replicas=2 --replicas=3`.

Which cases are rejected when the value is already 4? Which case can overwrite B's decision? When rejected, how should A re-read and align operational intent?

### Exercise 3 — Designing a Cache Sync Loop

Write pseudocode for a client watching Deployments in a namespace: `LIST`, save `list.metadata.resourceVersion`, open `WATCH`, handle updates, and recover on `410 Gone`. Explain why you cannot simply use the last item's `resourceVersion` as the watch starting point.

### Exercise 4 — Monitoring a Deployment Rollout

After an image update, the API shows `generation=12`, `observedGeneration=12`, yet `availableReplicas=0`. List at least three plausible hypotheses and the commands to confirm or rule them out before declaring rollout success.

## 11. Key Takeaways

- **`resourceVersion`** answers "has this stored object copy changed?" and supports concurrent write checks or watch resumption.
- **`generation`** answers "what is the desired configuration generation?" for object types with that generation semantic.
- **`observedGeneration`** answers "up to which generation has the controller reported observing?", yet **does not replace Ready/Available status checks**.
- **`409 Conflict`** on updates signals contention to resolve: refetch, recompute changes, or clarify field ownership.
- **`410 Gone`** during watch signals tracking history is too old: relist and restart watch.
- For safe operations, combine declarative configs, appropriate preconditions, bounded retries, least-privilege RBAC, and observation of workload convergence conditions.

### References

- [Kubernetes: API Concepts — Resource Versions](https://kubernetes.io/docs/reference/using-api/api-concepts/#resource-versions)
- [Kubernetes: API Concepts — Efficient Detection of Changes](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes)
- [Kubernetes: Objects — Understanding Kubernetes Objects](https://kubernetes.io/docs/concepts/overview/working-with-objects/)
- [Kubernetes: Deployment Status](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#deployment-status)
- [Kubernetes: Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [kubectl scale reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_scale/)
