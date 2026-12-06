# Status, Conditions, Finalizers, and Off-Cluster Resource Lifecycles

## 1. The Problem: Kubernetes Managing Things That Do Not Run in the Cluster

Kubernetes can orchestrate Pods, Deployments, Services, networking, and volumes thanks to controllers continuously comparing **desired state** against observed state. When building a **Custom Resource Definition (CRD) and controller/operator**, we can extend this model to off-cluster resources: object storage buckets, provider-managed databases, SaaS service accounts, DNS records, or message queues.

The challenge is that an external provider's API does not share a single transaction with the Kubernetes API server. A bucket creation request can succeed while the controller loses connectivity before writing the result back to the cluster. A delete command might simply return "accepted" and take several minutes to finish deleting. There are also cases where a user deletes a Custom Resource (CR) while the external resource is still serving live data.

Four mechanisms must work together:

1. **`spec`** records what the user wants: bucket configuration, placement region, and whether to retain or delete when the CR is deleted.
2. **`status`** records what the controller observed: external ID, readiness state, errors, and the `spec` version processed.
3. **`conditions`** are structured assertions about current state, such as `Ready=True` or `Ready=False` with a machine-readable and human-actionable reason.
4. **`finalizers`** give the controller a chance to complete cleanup or hand off external resources before the Kubernetes object actually disappears.

**Learning goal:** distinguish sources of desired state from observed state; read `conditions` alongside `observedGeneration`; implement reconciles safe under repeated invocations; handle asynchronous deletion using finalizers; and diagnose stuck lifecycles while protecting data and access permissions.

**Running example:** a CR with `kind: ManagedBucket` in namespace `team-a` describing a cloud-provider-managed bucket. Controller `managedbucket-controller` calls the external API to create/reconcile/delete the bucket and updates CR status. This is an educational example; API group names, resources, and cloud endpoints are illustrative and require real SDKs, IAM, and resource-management integration before production use.

## 2. Desired State Model and the Reconciliation Loop

~~~mermaid
flowchart TD
    U["User / GitOps"] -->|"Create or update spec"| API["Kubernetes API server"]
    API -->|"Watch / enqueue"| Q["Controller work queue"]
    Q --> R["Reconcile CR"]
    R -->|"Read spec / metadata / status"| API
    R -->|"Create / Read / Update / Delete"| E["External provider API"]
    E -->|"Return state or error"| R
    R -->|"Patch status / conditions"| API
    R -->|"Requeue later / retry on error"| Q
~~~

A controller can run reconcile multiple times for **the same object** due to coalesced events, retried requests, cache resyncs, controller restarts, or network errors. Therefore **reconcile must strive for idempotency**: a second call with the same `spec` must not create a second unintended off-cluster bucket.

Different fields serve distinct roles:

| Field | Who Usually Writes It? | Meaning | Should Not Be Used For |
| --- | --- | --- | --- |
| `metadata.name/namespace` | CR creator | Object identity in Kubernetes. | Unique immutable identity across delete and recreate under the same name. |
| `metadata.uid` | API server | Unique identity of a specific **instance lifetime** of the object. | Display as a friendly name or reuse after recreation. |
| `metadata.generation` | API server | Desired configuration generation; typically increments when `spec` changes. | Counting how many times the controller reconciled. |
| `spec` | User or GitOps | Desired configuration. | Storing generated IDs, transient errors, or runtime observations. |
| `status` | Controller | Reconciliation results from external systems, timestamps, and current conditions. | Expressing new intent requiring user decisions. |
| `status.observedGeneration` | Controller | Generation of `spec` the controller has observed/processed up to the reported state. | Confirming the resource is ready if `Ready` is still `False`. |
| `metadata.finalizers` | Controller | Cleanup step names that must complete before deleting the object. | "Locking" an object to forbid user deletion requests. |
| `metadata.deletionTimestamp` | API server | Object received a deletion request and is waiting for deletion conditions to finish. | Exact timestamp when the off-cluster resource vanished. |

**Core distinction:** `spec` is the **input** to the control system; `status` is the **observed output**. Never let a controller edit `spec` just to mark "provisioned", and never treat CR existence as proof that the off-cluster service is working.

## 3. Status Subresource: Writing Status Without Clobbering Spec

For CRDs, declare `subresources.status: {}` so the API exposes a `/status` endpoint. When this subresource is enabled, updating the object through the main resource endpoint is not used to change `status`; the controller must write status via the corresponding **status subresource** API. This lets users/GitOps manage `spec` without colliding with controller observation updates.

Minimal CRD for `ManagedBucket`:

~~~yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: managedbuckets.storage.example.com
spec:
  group: storage.example.com
  scope: Namespaced
  names:
    plural: managedbuckets
    singular: managedbucket
    kind: ManagedBucket
    shortNames:
      - mbkt
  versions:
    - name: v1alpha1
      served: true
      storage: true
      subresources:
        status: {}
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required: ["region", "deletionPolicy"]
              properties:
                region:
                  type: string
                  minLength: 1
                deletionPolicy:
                  type: string
                  enum: ["Retain", "Delete"]
            status:
              type: object
              properties:
                externalID:
                  type: string
                observedGeneration:
                  type: integer
                  format: int64
                conditions:
                  type: array
                  x-kubernetes-list-type: map
                  x-kubernetes-list-map-keys: ["type"]
                  items:
                    type: object
                    required:
                      - type
                      - status
                      - reason
                      - message
                      - lastTransitionTime
                    properties:
                      type:
                        type: string
                      status:
                        type: string
                        enum: ["True", "False", "Unknown"]
                      reason:
                        type: string
                      message:
                        type: string
                      lastTransitionTime:
                        type: string
                        format: date-time
                      observedGeneration:
                        type: integer
                        format: int64
~~~

Schema design notes:

- `status` lives in the custom resource's **schema**, yet the controller is what should update `/status`. The API only enforces endpoint separation; it does not decide when `Ready=True`.
- `x-kubernetes-list-type: map` with key `type` gives the conditions list per-type element semantics, reducing collisions when patching with supporting tools. The controller still needs proper update conflict handling.
- `externalID` is a **non-secret reference**, not an access token or private key. Never put external API credentials into status.
- `deletionPolicy` is declared **required** in the example to avoid silently defaulting to a destructive deletion behavior.
- Grant write permissions for `status` to the controller service account; users typically only need read permissions for CRs and status, while `spec` modification permissions are scoped by role.

Example CR created by a user:

~~~yaml
apiVersion: storage.example.com/v1alpha1
kind: ManagedBucket
metadata:
  name: reports-archive
  namespace: team-a
spec:
  region: ap-southeast-1
  deletionPolicy: Retain
~~~

This CR only declares intent. The controller manages the finalizer, external ID, and conditions during processing.

### 3.1. Separate Permissions for Status

Example namespaced permissions for the controller, assuming the CRD and ServiceAccount already exist:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: managedbucket-controller
  namespace: team-a
rules:
  - apiGroups: ["storage.example.com"]
    resources: ["managedbuckets"]
    verbs: ["get", "list", "watch", "patch"]
  - apiGroups: ["storage.example.com"]
    resources: ["managedbuckets/status"]
    verbs: ["get", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: managedbucket-controller
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: managedbucket-controller
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: managedbucket-controller
~~~

`patch` on the main resource allows the controller to add/remove `metadata.finalizers`; permissions on `managedbuckets/status` apply strictly to the status update path. **This Role does not grant cloud API permissions**: off-cluster IAM/workload identity is a separate permission layer and must be scoped to actual buckets, regions, and operations. For controllers watching multiple namespaces, choose an appropriate Role/RoleBinding or ClusterRole/ClusterRoleBinding while avoiding unnecessary privileges.

## 4. Conditions: Reading Status as an API Contract

`status.conditions` is a standard way to describe independent facets of a lifecycle. Each entry typically carries:

| Field | Interpretation | Operational Rule |
| --- | --- | --- |
| `type` | Assertion name, e.g. `Ready`, `Reconciling`, `Stalled`. | Define exact semantics in controller docs; never assume all operators use identical meanings. |
| `status` | One of `True`, `False`, `Unknown`. | `Unknown` means undetermined, not equivalent to permanent failure. |
| `reason` | Machine-readable reason code, e.g. `Provisioning`, `ProviderUnavailable`, `Available`. | Keep stable and consistently named so automation can filter on it. |
| `message` | Explanation for operators. | Suggest remediation; never include tokens, passwords, or sensitive data. |
| `lastTransitionTime` | Timestamp when **that condition's** `status` last changed. | Normally preserved unchanged if only `reason/message` updates while `status` stays the same. |
| `observedGeneration` | Generation to which this condition assertion corresponds. | Used to distinguish fresh results from stale conditions left over from prior config. |

A system can maintain multiple conditions concurrently, such as `Ready=False` and `Reconciling=True`. Names and semantics of `Ready`, `Reconciling`, and `Stalled` **do not share a universal constraint across every CRD**; controllers must publish a clear status contract. Never rely on `conditions[0]` as "overall state" because array order has no priority semantics.

Example status after successful bucket creation:

~~~yaml
status:
  externalID: "provider-bucket-id-74c2"
  observedGeneration: 2
  conditions:
    - type: Ready
      status: "True"
      reason: Available
      message: "Bucket exists and matches desired configuration"
      observedGeneration: 2
      lastTransitionTime: "2026-11-29T02:00:00Z"
~~~

During a pending region-change request, if `metadata.generation=3` while `Ready=True` still carries `observedGeneration=2`, that only proves the **previous** generation was ready. Automation must not read `Ready=True` alone and conclude the new change succeeded.

### 4.1. When Should observedGeneration Be Updated?

A sound contract for a controller:

1. Upon receiving a new `spec` generation, mark that the controller **has picked up** that generation and begun orchestrating.
2. While off-cluster work is unfinished, set `Ready=False`, `reason=Provisioning` or `Reconciling`, with the corresponding `observedGeneration` if the controller is actively handling that generation.
3. Once the off-cluster resource matches the requested state, update `Ready=True`, `reason=Available`, and `observedGeneration` equal to the reconciled `metadata.generation`.
4. On transient errors, set `Ready=False` or `Unknown` with an appropriate reason and retry plan; never mark success before real verification.

Determining **readiness of a new generation** usually requires both clauses: condition `Ready=True` **and** `Ready.observedGeneration == metadata.generation` (or `status.observedGeneration` per the controller contract). `observedGeneration` only shows which version the controller observed; it does not replace the availability condition.

For a newly created object, `status`, `conditions`, or `observedGeneration` may not exist yet. That is **not yet reconciled**, not automatically an API server failure. Once past an SLO threshold, inspect controller logs, work queue, and events.

### 4.2. Why Not Use a Single Phase Field?

A single field like `status.phase: Running` is convenient for display, yet struggles to express multiple simultaneous truths: the external resource exists, credentials expired, a config sync is ongoing, and a new quota limit was hit. Conditions separate **availability**, **active reconciliation**, and **actionable errors**, provided the controller clearly defines meanings, precedence, and missing-condition cases.

Do not infer every missing condition as `False`; when data is absent, clients should represent `Unknown`/unavailable per the CRD contract.

## 5. Finalizers: Cleanup Covenant Before Object Deletion

A finalizer is an identifier string in `metadata.finalizers`, for example:

~~~yaml
metadata:
  finalizers:
    - storage.example.com/external-resource-cleanup
~~~

It is **not a hook automatically executed by the API server**. The API server only enforces a rule: when an object with finalizers receives a `DELETE` request, it sets `metadata.deletionTimestamp` and keeps the object alive until the finalizers list is empty. The controller owning the finalizer must execute the off-cluster work itself and then remove that string. Once deletion starts, you cannot "cancel" the deletion request by clearing `deletionTimestamp`; nor should you add new finalizers afterward.

~~~mermaid
stateDiagram-v2
    [*] --> Active: CR created
    Active --> Protected: Controller adds finalizer
    Protected --> Reconciling: Sync external system
    Reconciling --> Protected: Success / retry
    Protected --> Terminating: User DELETEs CR
    Terminating --> Waiting: Delete or hand off external resource
    Waiting --> Waiting: API error / operation incomplete
    Waiting --> Done: Verified per deletionPolicy
    Done --> [*]: Remove finalizer, API deletes CR
~~~

Unlike Kubernetes `ownerReferences` and garbage collection, **off-cluster cloud/SaaS resources are not deleted automatically by the Kubernetes garbage collector**. The controller is responsible for managing their lifecycle or explicitly recording that they are retained.

### 5.1. Crucial Ordering: Register the Finalizer Before Creating Externally

Safe sequence on initial creation:

1. Controller reads CR and confirms **`deletionTimestamp` is absent**.
2. If its managed finalizer is missing, **patch metadata to add the finalizer and wait for the API server to confirm persistence**.
3. Only after the finalizer is present, call the external API to create or look up the off-cluster resource.
4. Record `status.externalID` and conditions after observing the outcome.

If you create the bucket **first** and add the finalizer afterward, a user can delete the CR in the gap between. The CR disappears, leaving the controller no object to drive cleanup, resulting in an **orphaned resource** and ongoing billing.

Even so, adding the finalizer upfront **does not guarantee "exactly once" cloud operations**: the controller can still crash after the bucket creation API succeeds and before persisting `externalID`. Thus creation also needs **idempotency and rediscovery via stable identity**.

### 5.2. Two Deletion Policies with Distinct Meanings

Suppose the CR specifies `spec.deletionPolicy`:

| Policy | When User Deletes CR | Condition to Remove Finalizer |
| --- | --- | --- |
| **Delete** | Controller sends request to delete off-cluster resource. | Verify resource is gone or API reports "not found" per provider semantics; retry transient errors. |
| **Retain** | Controller intentionally **keeps the off-cluster resource**, optionally recording handoff info. | Confirm handoff/recording workflow completed; do not invoke external delete. |

Do not treat `Retain` as "forgetting to clean up": maintain records of owner, external ID, labels, billing, access control, and ongoing management. Conversely, `Delete` can destroy data permanently; only offer or allow it after clarifying impact on real resources. For example, defaulting to `Retain` at the process level reduces accidental data loss, and **requiring the policy** in the schema forces users to choose explicitly.

## 6. Reconciling Safely When External APIs Are Slow, Failing, or Asynchronous

When creating an off-cluster resource, outcomes can include:

- **Immediate success:** API returns an external ID and the resource is usable.
- **Accepted/In progress:** API accepts the operation, provisioning takes time; controller must recheck after a delay.
- **Timeout/connection reset:** unknown whether the request created the resource; unguarded retries can create duplicates.
- **429/quota or 5xx:** retryable failures, though rate limits, long-term quotas, and non-retryable config bugs must be separated.
- **403/validation error:** permissions or `spec` are wrong; avoid tight infinite retries without surfacing clear errors in status.
- **External drift:** someone modifies or deletes the external resource via the cloud console; the controller needs a clear policy: restore per spec, error out, or transfer control.

### 6.1. Using Kubernetes UIDs to Avoid Lifecycle Collisions

`metadata.name` can be reused after deleting a CR and creating a new CR with the same name, whereas `metadata.uid` differs. Where supported by the provider, pass a **UID-based idempotency token** and attach labels/tags containing `namespace`, `name`, and `uid` to the external resource.

Example of two lifetimes of `team-a/reports-archive`:

| Lifetime | Kubernetes UID | Handling Rule |
| --- | --- | --- |
| Old CR | `uid-old-111` | Only clean up the bucket verified to belong to the old UID. |
| New CR with same name | `uid-new-222` | Controller must avoid claiming the old bucket for the new object unless an explicit import workflow exists. |

Before **deleting** an external resource, the controller must cross-check both the external ID **and management/ownership identity** if supported by the API. This prevents a delayed old finalizer from accidentally deleting a resource someone else transferred or reassigned.

### 6.2. Reconciliation Loop Pseudocode

The snippet below illustrates the algorithm and **is not complete runnable Go code**. Helpers `patchMetadata`, `patchStatus`, and `provider.*` must handle real-world retries, concurrency, IAM, and errors.

~~~text
reconcile(namespace, name):
    cr = kubernetes.getManagedBucket(namespace, name)
    if cr.notFound:
        return success  # Object has been deleted completely.

    ownedFinalizer = "storage.example.com/external-resource-cleanup"

    if cr.metadata.deletionTimestamp != null:
        if ownedFinalizer not in cr.metadata.finalizers:
            return success

        # Only act on external resources verified as owned by this UID.
        external = provider.findByUID(cr.metadata.uid, cr.status.externalID)

        if cr.spec.deletionPolicy == "Delete":
            if external.exists:
                result = provider.deleteIdempotently(external.id)
                if result.inProgress:
                    patchStatus(cr, Ready=False, reason="Deleting")
                    return requeueAfter(shortInterval)
                if result.error:
                    patchStatus(cr, Ready=False, reason="DeletionBlocked")
                    return retryWithBackoff(result.error)
            # Not found also counts as successful deletion.
        else:
            recordRetainedResourceOwnership(cr, external)

        patchMetadata(removeOwnedFinalizer)
        return success

    if ownedFinalizer not in cr.metadata.finalizers:
        patchMetadata(addOwnedFinalizer)
        return requeueImmediately

    desiredGeneration = cr.metadata.generation
    external = provider.findByUID(cr.metadata.uid, cr.status.externalID)

    if external.notFound:
        result = provider.createWithIdempotencyToken(
            token=cr.metadata.uid,
            region=cr.spec.region,
            ownerUID=cr.metadata.uid
        )
        if result.error:
            patchStatus(cr, Ready=False, reason="ProvisionFailed",
                        observedGeneration=desiredGeneration)
            return retryWithBackoff(result.error)
        external = result.resource

    if not external.matchesDesiredState(cr.spec):
        result = provider.updateIdempotently(external.id, cr.spec)
        if result.error:
            patchStatus(cr, Ready=False, reason="UpdateFailed",
                        observedGeneration=desiredGeneration)
            return retryWithBackoff(result.error)

    if external.isStillProvisioning:
        patchStatus(cr, externalID=external.id,
                    Ready=False, reason="Provisioning",
                    observedGeneration=desiredGeneration)
        return requeueAfter(shortInterval)

    patchStatus(cr, externalID=external.id,
                Ready=True, reason="Available",
                observedGeneration=desiredGeneration)
    return success
~~~

**Critical implementation details:**

- `patchStatus` must use the **`/status` subresource** with optimistic concurrency or safe merge patches, handling `409 Conflict`. Never `Update` an old full object and overwrite a user's newer `spec`.
- Before high-impact actions like **deletion**, refresh data or verify UID/generation/deletionPolicy; reconcile may hold stale cached data while `spec` changed.
- If a provider request times out, **look up by idempotency key/owner UID** before issuing a new `create`. If the provider lacks an idempotency API or reliable lookup, design unique resource names/tags and orphan-detection workflows.
- `status` is the **last recorded observation**, not a cross-system transaction. Even after `Ready=True`, the provider can fail or the resource can be modified out-of-band; the controller must periodically reconcile or receive events per SLOs.
- Avoid aggressive continuous retries: use rate limiting, exponential backoff, and jitter. Emit `reason`/events/metrics so on-call knows what is failing.
- Ensure correct behavior across restarts, multiple replicas contending on one CR, and leader election handoffs. "One leader" does not replace provider-side idempotency.

## 7. Status, Conditions, and Finalizers in a Full Scenario

Assume `ManagedBucket` starts with `generation=1` and `deletionPolicy: Retain`.

| Time | Metadata/Spec | Expected Status/Condition | Controller Action |
| --- | --- | --- | --- |
| T0 — CR created | No finalizer yet; generation 1. | No status yet. | Read CR and add finalizer before any off-cluster side effect. |
| T1 — Provisioning | Finalizer persisted. | `Ready=False`, `reason=Provisioning`, `observedGeneration=1`. | Create bucket with idempotency token, wait for provider completion. |
| T2 — Ready | Spec remains generation 1. | `externalID` written, `Ready=True`, `observedGeneration=1`. | Reconcile configuration, continue periodic observation. |
| T3 — User updates spec | Generation rises to 2. | Old condition may still show `Ready=True` for generation 1. | Reconcile new generation, update status for in-progress step. |
| T4 — Sync complete | Generation 2. | `Ready=True`, `observedGeneration=2`. | Report that changes are realized off-cluster. |
| T5 — User DELETEs | `deletionTimestamp` set; finalizer present. | May show `Ready=False` / `Deleting` per contract. | For `Retain`, record handoff and remove finalizer. |
| T6 — Complete | CR vanishes from API. | CR no longer exists to read status. | Bucket remains off-cluster under Retain policy. |

Under `Delete` policy, step T5 must **wait for provider confirmation that deletion finished** before removing the finalizer. Prolonged `Terminating` is not automatically a Kubernetes bug; it may reflect real cleanup in progress, an unresponsive provider API, or a crashed controller.

### 7.1. Relationship Between deletionTimestamp and ownerReferences

The Kubernetes garbage collector can delete **Kubernetes objects** via `ownerReferences` and propagation policies. Finalizers serve cleanup tasks the controller must run prior to object deletion. **OwnerReferences cannot point to cloud buckets outside the Kubernetes API** and do not replace provider delete calls.

For interdependent CRs, design ownerReferences, propagation, and finalizers to avoid deadlocks: e.g., a parent CR waiting on a child CR to delete while the child CR needs a controller/Secret that was already deleted in order to clean up. Ensure dependencies required for deletion stay available until the end of the lifecycle.

## 8. When Do Finalizers Get Stuck and How Should You Investigate?

`kubectl delete` can block or return early while the CR stays `Terminating`. Common causes:

| Symptom | Possible Cause | Investigation Step |
| --- | --- | --- |
| `deletionTimestamp` present, finalizer unchanged | Controller stopped, lost CR watch, lost leader election, or lacks patch RBAC. | Controller Pods/logs, leader lease, Role/ClusterRole, workqueue metrics. |
| Logs show `403 Forbidden` from cloud | Expired credentials or missing IAM `Delete` permission. | Workload identity, IAM policies, token refresh, resource scope. |
| Provider reports deletion in progress | Asynchronous delete, bucket non-empty, or retention/object lock active. | Operation state, retention rules, remaining objects; avoid forced deletion. |
| Controller cannot find external ID | Status not persisted before crash, or resource modified/deleted out-of-band. | Look up by UID/tag/idempotency key and provider audit logs. |
| `409 Conflict` when patching finalizer | Multiple reconcilers or concurrent object edits. | Fetch latest version, merge/patch only own finalizer, bounded retry. |
| Kubernetes API or admission webhook failing | Unable to patch metadata/status. | API health, webhook rules/availability, timeouts, controller permissions. |
| Deleting interdependent parent/child CRs | Finalizer cleanup missing ServiceAccount, Secret, controller, or child CR. | Dependency graph, deletion order, and remaining finalizers. |

**Safe investigation workflow:**

1. Identify the exact CR, namespace, UID, `deletionTimestamp`, and remaining finalizer strings.
2. Inspect `status.conditions`, `observedGeneration`, events, and controller logs around deletion time.
3. Check IAM, connectivity, and actual external resource state using read-only tools.
4. Determine whether cleanup is **intentionally waiting**, hitting retryable errors, or stuck due to an operational fault.
5. Restore controller/permissions/connectivity or handle retention/operations per runbook; observe until the finalizer clears naturally.

**Do not manually strip finalizers just to make a CR disappear faster.** That instructs the API server to delete the object **without waiting for cleanup**; cloud buckets/resources may be abandoned, keep incurring charges, or retain unprocessed data. If emergency intervention is unavoidable, document the decision, verify external ownership, plan off-cluster deletion/handoff, and audit afterward. These risks are even severer when `Delete` policy exists for data protection compliance.

## 9. Observation and Verification Commands in a Lab Environment

Assume the CRD, controller, and namespace `team-a` are installed on a lab cluster, and CR `reports-archive` was created from the example manifest.

~~~bash
# Verify target cluster before acting
kubectl config current-context

# Explore schema and status subresource via CRD
kubectl get crd managedbuckets.storage.example.com -o yaml
kubectl explain managedbucket.spec
kubectl explain managedbucket.status

# Inspect resource and observed state
kubectl -n team-a get managedbuckets
kubectl -n team-a get managedbucket reports-archive -o yaml
kubectl -n team-a get managedbucket reports-archive \
  -o jsonpath='{.metadata.generation}{"\n"}{.status.observedGeneration}{"\n"}'
kubectl -n team-a get managedbucket reports-archive \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.finalizers}{"\n"}{.metadata.deletionTimestamp}{"\n"}'

# Wait for Ready condition; also inspect observedGeneration
kubectl -n team-a wait --for=condition=Ready \
  managedbucket/reports-archive --timeout=120s

# Kubernetes events for the namespace
kubectl -n team-a get events --sort-by=.lastTimestamp
~~~

Depending on how the controller is deployed, read logs from its actual deployment namespace. For example, if the controller Deployment lives in `operators-system`:

~~~bash
kubectl -n operators-system get deployments
kubectl -n operators-system logs deployment/managedbucket-controller --since=30m
kubectl -n operators-system describe deployment managedbucket-controller
~~~

`kubectl wait --for=condition=Ready` checks the condition via the API; **it does not automatically verify `observedGeneration` for the newly changed generation**. Always inspect both `metadata.generation` and `Ready.observedGeneration` or `status.observedGeneration` per the controller contract.

When the CRD enables `/status`, you can inspect the status endpoint directly via the API path if permitted:

~~~bash
kubectl get --raw='/apis/storage.example.com/v1alpha1/namespaces/team-a/managedbuckets/reports-archive/status'
~~~

This command is read-only and returns an error if the namespace/CR/CRD/API does not exist or permissions are insufficient.

### 9.1. Intentional Create, Update, and Delete Tests

Run only in a lab cluster against authorized test external resources. Apply user-managed YAML:

~~~bash
kubectl apply -f managedbucket.yaml
kubectl -n team-a get managedbucket reports-archive -w
~~~

A test suite should include:

1. Create CR; confirm **the finalizer appears before external ID**, and the provider does not create duplicates across repeated reconciles.
2. Simulate slow/timed-out provider API responses; verify `Ready=False`/reason, backoff retries, and zero duplicates ultimately.
3. Change an updatable `spec` field; verify `generation` increments, conditions reflect the new generation, and `Ready=True` arrives only after actual state matches desired.
4. Restart the controller mid-operation; verify find-by-UID/idempotency resumes without recreating the resource.
5. With `deletionPolicy: Retain`, delete the CR and verify the bucket remains with an updated ownership record; with `Delete` policy **using only an empty test bucket**, delete and prove the finalizer waits until the provider confirms deletion.
6. Intentionally inject delete permission errors or provider unavailability; confirm the CR remains `Terminating` with the finalizer intact, and completes once the dependency recovers.

Never test deletion against real production data buckets. Avoid manually patching out finalizers as a routine test step, as that bypasses the very cleanup logic this lesson verifies.

## 10. Designing APIs and Operating Controllers to Prevent Losing State Track

### 10.1. User-Facing API Contract

For each custom resource, minimal design documentation should answer:

- Which `spec` fields are **immutable** after creation? If a user changes storage region, can the controller update in place or must a new resource be created?
- Does `Ready=True` mean the resource exists, is reachable, has policies synced, or passed end-to-end checks?
- Is `status.externalID` provider-assigned or user-chosen? Can it be rediscovered from owner UID/tags if status is lost?
- On deletion, is the default **Retain** or **Delete**? Who owns residual data and costs?
- When the provider fails transiently, which condition is set, how long does the controller retry, and when do alerts fire?
- When `spec` changes mid-provisioning or during deletion, how does the controller resolve contention?
- With multiple namespaces/tenants, are cloud permissions scoped to the exact resources each tenant may request?

Do not use conditions as a substitute for logs/audits. `status` is the API for users and automation; logs, metrics, traces, and events are operational and debugging data.

### 10.2. Instrumentation and Alerting

| Metric | Operational Meaning | Alert Considerations |
| --- | --- | --- |
| CR count with `Ready=False/Unknown` over threshold | Off-cluster workloads do not match desired state. | Group by namespace/resource type and `reason`; avoid alerting during brief normal provisioning. |
| Prolonged `metadata.generation - observedGeneration` gap | Controller is falling behind on new requests. | Base on reconcile SLOs; prioritize rising generation with zero progress. |
| CRs with long-standing `deletionTimestamp` and active finalizers | Cleanup stuck or abnormally slow. | Segment by deletionPolicy and external operation state. |
| Provider API error/429/latency rate | Bottlenecks or rate/quota limits. | Check backoff, quotas, credentials, networking. |
| Reconcile retries / work queue depth | Controller under-provisioned or looping on errors. | Check replicas, leader, API throttling, logic bugs. |
| External resources lacking valid owner UID | Orphan risk or out-of-band modification. | Trigger inventory, handoff/controlled cleanup workflow. |

Because status can lag behind real events, combine controller metrics with provider metrics. A `Ready=True` condition from hours ago does not prove a cloud bucket is healthy after a subsequent provider outage.

### 10.3. Failure Patterns Leading to Dangerous Errors

| Mistake | Consequence | Better Design |
| --- | --- | --- |
| Creating external resource before adding finalizer | CR deleted in the gap; resource abandoned. | Persist finalizer first, then perform external side effects. |
| Recreating on timeout without UID/idempotency lookup | Duplicate buckets/databases, extra billing, or data leakage. | Stable token and identity-based lookup. |
| Treating `Ready=True` regardless of generation | Automation reports new spec ready using old spec's status. | Compare `observedGeneration` against `metadata.generation`. |
| Writing status via full-object update | Overwrites user spec/metadata or fights controllers. | Use `/status`, targeted patches, and conflict retries. |
| Putting credentials in `status.message` | Secret exposure to CR readers, logs/audits/backups. | Use Secret manager/IAM; record sanitized error codes/messages. |
| Finalizer retrying indefinitely on unfixable errors | CR stuck `Terminating` forever with no clear reason. | Specific condition reasons, alerts, error classification, intervention runbooks. |
| Removing finalizer before provider finishes deleting | Object vanishes while external resource still exists. | Wait for provider confirmation and verify ownership. |
| Auto-deleting data resources without explicit policy | Unintended data loss. | Explicit `deletionPolicy`, data safeguards/records, and proper permissions. |
| Relying solely on ownerReferences | Kubernetes cannot clean up cloud/SaaS resources. | Controller manages lifecycle and dedicated finalizers. |

## 11. Incident Analysis Exercise

**Context:** an operator manages off-cluster buckets via `ManagedBucket`. An operator creates `team-a/monthly-reports`; the controller calls the provider API. After the API returns `201 Created`, the controller restarts before writing `status.externalID`. On restart, the controller calls create again. Later, the operator deletes the CR and sees it stuck in `Terminating`.

**Facts:**

- The CR's `metadata.uid` stayed unchanged across the restart.
- The cloud provider supports owner UID tags and querying resources by tag.
- Two nearly identical buckets exist due to duplicate creation; one carries the matching UID tag, while the other's owner is unverified.
- The CR has finalizer `storage.example.com/external-resource-cleanup` and `deletionPolicy: Delete`.
- Controller logs record `403 Forbidden` when deleting the bucket carrying the matching UID tag.

**Questions and Solution:**

1. **What went wrong?** The controller failed to look up resources by UID/idempotency key after crashing; writing status does not share a transaction with the provider API, causing duplicate creation. Adding a finalizer does not automatically provide idempotency.
2. **Should you manually remove the finalizer?** Not yet. First resolve IAM permissions for delete and verify the bucket belonging to the CR; removing it early destroys the object orchestrating cleanup.
3. **How do you handle the second bucket?** Use provider audit logs, tags, creation timestamps, and ownership verification runbooks; never delete a resource solely by similar name without confirming its owner.
4. **How should the controller be fixed?** Persist the finalizer before side effects; use a stable UID-derived idempotency token; look up resources before creating; write status from observed results; use backoff and reasoned conditions; on Delete verify owner UID and resource absence before removing the finalizer.
5. **Completion criteria?** `Delete` on the UID-matched bucket succeeds and the external object is confirmed gone; the finalizer removes itself; suspected orphaned resources follow an independent verification process without risking another owner's data.

Lesson from this scenario: a controller can achieve **eventual convergence** through retries and idempotency, yet cannot assume an "exactly once" transaction spanning from the Kubernetes API to a cloud API.

## 12. Implementation Checklist for Controllers Managing Off-Cluster Resources

- [ ] `spec` expresses intent with validation and an explicit deletion policy; `status` holds only observations.
- [ ] CRD enables `subresources.status` and declares complete schema/conditions.
- [ ] Controller holds least-privilege RBAC for CR/status and scoped off-cluster IAM.
- [ ] Controller persists finalizer **before** creating external resources.
- [ ] Create/update/delete are idempotent and rediscoverable via UID/tags/external ID after crashes.
- [ ] Status conditions maintain consistent type/status/reason/message/transition time and observedGeneration.
- [ ] Automation checks Ready alongside generation, handling missing or Unknown conditions.
- [ ] Timeouts, 429s, 403s, and provider eventual consistency handled by error class.
- [ ] Deletion cleanup is safely asynchronous, verifying ownership before destructive actions.
- [ ] Finalizer removed only after fulfilling `deletionPolicy`, with alerts if `Terminating` persists too long.
- [ ] Metrics/logs/events cover reconciles, drift alerts, orphans, and provider permissions.
- [ ] Tested controller restarts, retries, rapid spec edits, delete-recreate with same name, and provider disconnects.
- [ ] Runbooks exist for cleanup failures and emergency intervention without arbitrarily stripping finalizers or private data.

**Remember:** `spec` states what is wanted, `status.conditions` explains how far the controller got, `observedGeneration` confirms which config generation the result belongs to, and `finalizers` keep objects alive long enough to fulfill obligations to external systems. Combining **idempotent reconciliation, UID-based ownership, controlled retries, and verified cleanup** enables Kubernetes to safely orchestrate off-cluster resource lifecycles even without shared transactions across systems.
