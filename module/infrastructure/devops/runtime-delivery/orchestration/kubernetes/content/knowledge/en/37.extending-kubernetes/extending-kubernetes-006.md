# Designing Idempotent Reconciliation and Handling Transient Errors

Kubernetes does not control workloads with a one-shot sequence of commands. Users declare the **desired state** of a Pod, Deployment, Service, or Custom Resource; controllers continuously observe **actual state** and make the changes needed to bring the two closer together. Because events can be coalesced, arrive late, or fail midway through processing, **reconciliation** logic must be safe to re-run repeatedly and handle transient errors in a bounded way.

This lesson belongs to the **Extending Kubernetes** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Within the scope of orchestrating Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, learners will design a simple controller/operator with production operational discipline: correct source of desired state, no duplicate resource creation, no doubled external side effects, truthful status reporting, and recovery from API server or dependency failures.

After this lesson, learners will be able to:

- Explain why reconcile is computed from **desired state** and **observed state**, rather than a once-per-event execution handler.
- Write **idempotent** create/update logic, patching only controller-owned fields and handling concurrency conflicts.
- Classify transient errors, configuration errors, and not-found errors; apply retries, exponential backoff, jitter, and intentional requeues.
- Use `status.conditions`, `observedGeneration`, finalizers, owner references, and RBAC to express a Custom Resource's lifecycle.
- Test repeated, interrupted, API-unavailable, cache-lagged, spec-changed, object-deletion, and controller-restart reconciliation flows.

## 1. How Does Reconciliation Differ from One-Time Event Processing?

Suppose a `WebApp` Custom Resource declares an image, replica count, and serving port. The controller must ensure the related Deployment and Service exist with matching configuration, while observing whether Pods are ready.

```text
                User / GitOps
                      |
                      v
         Custom Resource WebApp (spec)
                      |
               watch/informer
                      |
                      v
             Workqueue: namespace/name
                      |
                      v
            Reconcile(request key)
                      |
          GET desired + observed state
                      |
          +-----------+-----------+
          |                       |
   Matches desired? No      Matches desired? Yes
          |                       |
   Create/Patch child          No-op write
          |                       |
          +-----------+-----------+
                      |
        Update status if changed
                      |
               Finish or retry
```

**An event is a signal to recheck, not a work record guaranteed to execute exactly once.** A key in a workqueue can be enqueued multiple times, intermediate events can be collapsed, and a controller can restart after an API call succeeds but before status is updated. Reconcile should always **re-read current state** before deciding what to do.

| Error-Prone Mindset | Proper Design Approach |
| --- | --- |
| "On `Add`, create the Deployment immediately" | "During reconcile, if the CR exists, ensure the Deployment has the desired configuration" |
| "On `Update`, increment replicas by 1" | "Set replica count to match `spec.replicas` and current scaling state" |
| "On `Delete`, delete by name regardless of owner" | "Check UID/owner, finalizers, and resource lifecycle before cleanup" |
| "HTTP POST returned 201 so the job is done" | "Verify the external resource via idempotency key; record status upon observing the result" |
| "An event arrived so state must have changed" | "Read resourceVersion/generation and compare current state; skip writes if unchanged" |

The system strives for **eventual convergence**: after several reconciliation passes and once dependencies work, actual state moves toward desired state. This does not guarantee a fixed convergence time; node capacity, quotas, API availability, object errors, and retry pacing can extend convergence.

## 2. Defining the Source of Truth and Ownership

For example, a user creates a CR with `spec` describing what is wanted, while `status` is updated by the controller to reflect what is happening:

```yaml
apiVersion: platform.example.io/v1alpha1
kind: WebApp
metadata:
  name: catalog
  namespace: shop
spec:
  image: registry.example.com/catalog:v3
  replicas: 3
  port: 8080
```

This is an **illustrative API**, usable on a cluster only after installing the corresponding CRD and a controller handling `WebApp`. Assume the CRD has the `status` subresource, field schemas/validation, and appropriate namespace scope. Responsibilities are partitioned as follows:

| Storage Location | Who Decides? | Example |
| --- | --- | --- |
| `WebApp.spec` | User/GitOps | `image`, `replicas`, `port` |
| Controller-managed `Deployment.spec` | Controller computes from `WebApp.spec` | Container image, Pod template, stable selector |
| Controller-managed `Service.spec` | Controller computes from `WebApp.spec` | Pod selector, Service port and targetPort |
| `WebApp.status` | Controller observes and writes | `observedGeneration`, `conditions`, `readyReplicas` |
| Fields managed by other components | Respect respective owners | Deployment/Pod status by Kubernetes controllers; user-managed annotations |

Never turn `status` into a source of desired configuration. If `WebApp.spec.replicas=3` while the Deployment currently has 2 replicas, the controller can set `Deployment.spec.replicas` back to 3. However, if HPA is also managing the **same** replicas field, the two control loops will fight; establish explicit ownership (for example, the CR stops overwriting `Deployment.spec.replicas` when HPA is enabled, or delegates scaling to the appropriate owner).

### 2.1. Identify Objects by namespace/name, Confirm Identity by UID

`Reconcile(req)` usually receives a `namespace/name` key. The object may already be deleted before the controller reads it, or a **new object with the same name** may have been recreated with a different UID. Therefore:

- `NotFound` when GETting the CR is the normal outcome of deletion: never recreate the CR because of a stale event.
- For child resources, verify `ownerReferences`/UID or identifying labels before modifying or assuming management of an object sharing a name. Never "adopt" an unrelated user object.
- `controllerutil.SetControllerReference` in controller-runtime attaches owner references to same-namespace children with the proper controller owner. The garbage collector can clean up children when the owner vanishes, though this is not a mechanism for cleaning up **infrastructure outside Kubernetes**.
- Owner references are not a security boundary; RBAC/admission and identity checks remain necessary.

### 2.2. Avoiding Pointless Churn

Each reconcile pass should write only when an actual diff exists. Calling `Update`/`Patch` continuously when an object is unchanged increases events, triggers reconcile loops, and burdens the API server. When diffing, account for defaulting, normalization, and fields added by the API server or other controllers; avoid stripping fields you do not own.

For Kubernetes objects, use **Server-Side Apply** with an explicit field manager, or selective updates/patches suited to your library/controller. If using `CreateOrUpdate`, the `mutate` function must know which fields the controller owns and avoid clobbering independent third-party fields. When upgrading API/schema versions, re-test diffing and defaulting so you do not keep rewriting a server-normalized field.

## 3. Invariants of a Repeatable Reconciler

A reliable reconcile loop should satisfy these invariants:

1. **Idempotency:** processing the same `spec` and actual state multiple times neither creates extra resources nor duplicates external side effects.
2. **Eventual convergence:** once dependencies recover, subsequent runs move resources closer to desired state.
3. **Crash safety:** the controller can stop at any step; the next run observes and resumes without relying on in-memory state from the prior process.
4. **Respect for ownership:** only modifies authorized fields/resources; detects name collisions or field manager contention.
5. **Observable status:** reports `Ready` based on real evidence, distinguishing pending rollout from errors requiring user action.
6. **Resource and rate bounds:** retries use backoff, concurrency is bounded, and hot loops are avoided when the API server or dependencies are overloaded.
7. **Repeatable cleanup:** deletion logic runs safely multiple times; `404 Not Found` from external systems can represent completed cleanup.

Abstractly, the state transition can be written as:

\[
R(D, O) \rightarrow (A, S)
\]

Where `D` is desired state read from `spec`, `O` is observed state, `A` is the **minimal** set of permitted changes, and `S` is status reflecting progress. If `O` already matches `D`, then `A` should be empty and running one more time changes nothing.

## 4. Designing a Standard Reconcile Flow

For the illustrative `WebApp`, a sound order is reading the CR, handling deletion, validating `spec`, ensuring child resources, observing readiness, and updating status if needed. One reconcile turn **does not need to wait synchronously** until Pods become ready; it can finish and be re-enqueued by Deployment/Pod events or a bounded requeue interval.

```text
function Reconcile(namespace, name):
    app = GET WebApp(namespace, name)
    if app is NotFound:
        return success       # Object has been deleted
    if GET fails transiently:
        return error         # Workqueue will retry

    if app.deletionTimestamp exists:
        return reconcileDeletion(app)

    if spec is invalid by business rules:
        setConditionIfChanged(app, Ready=False, reason=InvalidSpec)
        return success       # Wait for spec change; avoid hot-looping

    ensureFinalizerIfExternalCleanupRequired(app)
    ensureDeploymentWithExpectedOwnerAndFields(app)
    ensureServiceWithExpectedOwnerAndFields(app)

    observed = GET Deployment/Service state
    setConditionsIfChanged(app, observed)
    if observed not yet ready and no event can reliably wake us:
        return requeueAfter(shortBoundedInterval)
    return success
```

The snippet above is **pseudocode**, not directly runnable code. When an `ensure*` step fails, do not swallow the error and mark `Ready=True`; write an appropriate condition if possible, then return the error to retry. To guard external side effects, **the finalizer must be persisted successfully before creating external resources**. If managing only child Deployments/Services with owner references and no other side effects, a finalizer may be unnecessary.

### 4.1. Controller-Runtime Skeleton in Go

The skeleton below assumes `WebApp` API types, `ensureDeployment`, `ensureService`, `observeAndPatchStatus`, `reconcileDeletion`, and matching imports are defined. Library APIs and event sources must be verified against the project's actual controller-runtime version.

```go
func (r *WebAppReconciler) Reconcile(
    ctx context.Context,
    req ctrl.Request,
) (ctrl.Result, error) {
    var app platformv1alpha1.WebApp
    if err := r.Get(ctx, req.NamespacedName, &app); err != nil {
        // Object deleted prior to processing is normal.
        return ctrl.Result{}, client.IgnoreNotFound(err)
    }

    if !app.DeletionTimestamp.IsZero() {
        return r.reconcileDeletion(ctx, &app)
    }

    if message := validateBusinessRules(app.Spec); message != "" {
        // This helper only writes status if an actual diff exists.
        if err := r.markInvalid(ctx, &app, message); err != nil {
            return ctrl.Result{}, err
        }
        return ctrl.Result{}, nil
    }

    // If external resources exist, persist the finalizer before any side effects.
    if err := r.ensureFinalizer(ctx, &app); err != nil {
        return ctrl.Result{}, err
    }
    if err := r.ensureDeployment(ctx, &app); err != nil {
        return ctrl.Result{}, fmt.Errorf("ensure Deployment: %w", err)
    }
    if err := r.ensureService(ctx, &app); err != nil {
        return ctrl.Result{}, fmt.Errorf("ensure Service: %w", err)
    }
    return r.observeAndPatchStatus(ctx, &app)
}
```

Note that this skeleton assumes `ensureFinalizer` behaves safely even when no finalizer is needed; if it modifies the object and increments `resourceVersion`, subsequent steps should use the updated state or re-GET as needed. Production code must handle conflicts and cache lag, and declare watches on both the CR and child Deployment/Service. Avoid writing `status` via normal `Update` when the CRD enables the status subresource; use `Status().Patch/Update` instead.

### 4.2. Ensuring a Child Resource Exists with Expected Configuration

Decision tree for each child resource:

```text
GET child by namespace/name
    |
    +-- NotFound -> CREATE desired configuration
    |                  |
    |                  +-- AlreadyExists due to race -> re-GET/reconcile
    |                  +-- transient error -> return error to retry
    |
    +-- Found -> verify owner UID
                    |
                    +-- Different owner -> report Conflict, do not overwrite
                    +-- Valid owner -> compare controller-managed fields
                                         |
                                         +-- Identical -> no-op
                                         +-- Different -> controlled PATCH/UPDATE
```

For example, `Deployment` uses stable selectors such as `app.kubernetes.io/instance: catalog`, `app.kubernetes.io/managed-by: webapp-controller`, and an owner reference pointing to the CR's exact UID. `Service` targets the same labels and maps `targetPort` to the container port. When the image changes, only the Pod template changes; the Deployment controller handles rolling updates and confirms replica readiness. Never generate a Deployment with a new random name on every reconcile; use deterministic names or design-chosen identifying keys.

**Never overwrite an entire fetched object** with a sparse object containing only a few fields: doing so can strip annotations, defaulted configuration, or fields owned by other controllers. For immutable fields such as `Deployment.spec.selector`, pick a stable design upfront; changing a selector requires a dedicated migration procedure rather than endless `Update` retries.

## 5. Classifying Errors to Choose the Right Action

Not every error warrants an immediate retry. An overloaded API server differs from an invalid `spec.image`; a brief network drop may clear in seconds, whereas missing RBAC requires an operator to fix permissions.

| Case | Signal | Handling Direction |
| --- | --- | --- |
| CR gone on GET | Kubernetes `NotFound` for parent object | Return success; object was deleted |
| Child missing | `NotFound` when looking up child | Idempotently create child per desired state |
| Child creation name collision | `AlreadyExists` | Re-read, verify owner; do not create a copy or hijack foreign object |
| Stale `resourceVersion` | HTTP `409 Conflict`/`apierrors.IsConflict` | Re-GET latest object, recompute diff, bounded retry |
| API server timeout, `503`, `429`, network drop | Request unserved or outcome uncertain | Return error for backoff retry, re-verify state before next action |
| `spec` violates business rules | Empty image, unsupported configuration | `Ready=False/InvalidSpec`, wait for user fix; no hot retry |
| Schema/admission error fixable via spec | Webhook rejects invalid input fields | Report clearly in status; retry only when a factor can change |
| RBAC `Forbidden` or policy denial | Missing permissions/service account | Report `Ready=False/AccessDenied`, event/alert; avoid high-load loops; slow periodic retry if catching permission fixes |
| External API returns `404` during cleanup | Resource deleted or never existed | May treat cleanup as done **after verifying exact target identity** |
| External API returns `409`, `429`, `5xx` | Conflict, rate limit, or transient error | Re-read state, honor retry delays/idempotency mechanisms, avoid doubling side effects |

**Beware uncertain outcomes:** a `CREATE` operation may have succeeded on the API server or external provider while the response was lost to a timeout. Therefore, on retry, always **GET/list by deterministic identity first** rather than assuming the prior attempt failed completely.

### 5.1. Transient Errors: Return Error, Do Not Build a Busy Loop

In standard controller-runtime, returning an `error` from `Reconcile` requeues the request via the workqueue's rate limiter, typically with backoff. Returning `ctrl.Result{RequeueAfter: ...}` with a `nil` error actively schedules a recheck for slow-changing state (e.g., waiting on an external job or an API without watch). Returning **both an error and a Result** usually causes controller-runtime to prioritize the error and ignore the Result; check the exact behavior for your library version.

```go
// Transient error: controller-runtime manages retry pacing via rate limiter.
return ctrl.Result{}, fmt.Errorf("read Service: %w", err)

// Waiting on an external system lacking event callbacks/watch:
return ctrl.Result{RequeueAfter: 30 * time.Second}, nil

// Everything matches and proper watches exist:
return ctrl.Result{}, nil
```

Never put an unbounded `for { retry() }` loop inside a Reconcile; it ties up a worker, blocks other objects, and amplifies API server load during outages. Even brief local retry loops, such as handling update conflicts, must be bounded and honor `ctx.Done()`.

### 5.2. Exponential Backoff, Jitter, and Rate Limiting

When a dependency fails, synchronized linear retries can cause a **thundering herd**. Per-object backoff reduces pressure; jitter spreads retry timestamps:

\[
t_{n}=\min(t_{\max},t_0\times 2^n)+\operatorname{jitter}
\]

For instance, a base schedule of 1s → 2s → 4s → 8s → 16s → capped at 30s, plus randomness within an allowed range. This is illustrative, not a mandatory controller-runtime default. If an external API returns `Retry-After`, you can honor it within policy bounds; separate per-object retry timing from controller-wide rate limits. When many CRs share one backend, also bound **global concurrency** and request budgets for that backend.

A fixed `RequeueAfter` across thousands of CRs can create synchronized traffic spikes at the exact same second. For periodic polling, add stable/appropriate jitter and prefer event-driven watches whenever infrastructure permits. Avoid pointless `status` writes on every poll because status updates themselves emit events.

### 5.3. Permanent Errors for the Current Spec

If declared input is invalid, the controller should set `Ready=False`, a reason like `InvalidSpec`, a short actionable message, and the current `observedGeneration`. Then return success and wait for a **new spec** or valid trigger. Structural and cross-field validation belongs in CRD schemas/CEL or admission webhooks where appropriate; reconciliation still needs to handle legacy data and cluster-state-dependent business checks.

Never place sensitive data (access keys, tokens, connection strings) into `condition.message` or events. For missing RBAC, webhook downtime, and external dependencies, the line for "permanent" can shift when an admin fixes config, so consider sparse polling or dependency watches along with operational alerts.

## 6. Handling Race Conditions, Conflicts, and Informer Cache Lag

### 6.1. `resourceVersion` Protects Against Concurrent Overwrites

Two workers or controllers can read the same object while one updates first. When an `Update` uses a stale `resourceVersion`, the API server can return a conflict. The right approach is to **GET the latest version, recompute the patch, and retry**, never manually tampering with `resourceVersion` to force a write.

```go
err := retry.RetryOnConflict(retry.DefaultRetry, func() error {
    var latest platformv1alpha1.WebApp
    // Read directly from API server to avoid repeating stale cache after Conflict.
    if err := r.APIReader.Get(ctx, key, &latest); err != nil {
        return err
    }
    before := latest.DeepCopy()
    // Compute condition/status from latest to avoid overwriting newer changes.
    setReadyCondition(&latest, desiredCondition)
    if equality.Semantic.DeepEqual(before.Status, latest.Status) {
        return nil
    }
    return r.Status().Patch(ctx, &latest, client.MergeFrom(before))
})
```

This is an **illustrative pattern**: the reconciler needs `APIReader` wired to read directly from the API server, the corresponding imports (`client`, `retry`, `equality`), and handling for deletion/UID recreation or generation changes mid-reconcile. Ensure `desiredCondition` is derived from **state still valid for the latest generation**; if spec changed meanwhile, recompute or requeue rather than stamping an old `Ready=True` onto a newer generation.

For child resources, beyond `resourceVersion`, Server-Side Apply also tracks **field ownership**. An HTTP `409 Conflict` from two SSA field managers contesting the same field will not resolve by re-reading; you must decide who owns the field or adjust configurations, rather than blindly enabling `force` by default.

### 6.2. Informer Caches Do Not Provide Immediate Read-After-Write Consistency

Controller-runtime typically reads from an informer cache while writing directly to the API server. Immediately after `Create` Deployment succeeds, a subsequent `Get` via the cache can still return `NotFound` because the cache has not caught up. If code interprets that as "create failed" and submits another request with a new name, resources will be duplicated.

How to handle it:

- Child resources with deterministic names: after `Create`, Reconcile can return and let the watch event/wait trigger verify state on the next pass.
- On `AlreadyExists`, re-read, let the cache catch up, and verify owner reference/UID; if strict read-after-write is truly required, use `APIReader`/direct client selectively and weigh the cost.
- Avoid assuming newly written fields have already been observed by other controllers. A Deployment may not yet have created its ReplicaSet/Pods within the same pass.
- `generation` increments when desired config changes per API rules; `resourceVersion` serves write version control and is not a sequence counter substituting for readiness checks.

**Eventual consistency** is a normal part of the architecture, not a reason to force every component to synchronize within a single request.

## 7. Status and Conditions: Reporting Accurate Progress Without Self-Triggering Loops

`spec` is user intent, whereas `status` is controller observation. For the illustrative `WebApp`, a controller might report:

```yaml
status:
  observedGeneration: 4
  readyReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: Progressing
      message: "Deployment has 2/3 replicas ready"
      observedGeneration: 4
      lastTransitionTime: "2026-11-28T10:00:00Z"
```

This example shows status at a point in time, **not a status snippet learners should apply directly**. For a `Deployment`, set `Ready=True` only when the workload meets designed criteria, such as matching Deployment observedGeneration, sufficient updated/ready/available replicas, and an appropriate Service. A Pod in `Running` phase does not prove the application is ready to serve.

| Condition | When to Use | Pitfall to Avoid |
| --- | --- | --- |
| `Ready=True` | Sufficient evidence observed for the current desired state | Never set immediately upon `Create` Deployment success |
| `Ready=False`, `Progressing` | Waiting for rollout or child resource transition | Do not treat normal waiting as a permanent error |
| `Ready=False`, `InvalidSpec` | User configuration needs fixing | Do not hot-retry while spec is unchanged |
| `Ready=False`, `DependencyUnavailable` | Required API/DB/external resource is down | Do not mask the error by returning success with no requeue |
| `Ready=False`, `Conflict` | Ownership contention on field/resource | Never hijack a resource with a different owner |

`metadata.generation` increments when spec changes per API rules; `status.observedGeneration` and `conditions[].observedGeneration` must indicate which generation the controller is reporting on. When a user updates the image, `Ready=True` from the previous generation is **stale** and does not prove the new image is running. Inspect child Deployment status (`observedGeneration`, `updatedReplicas`, `availableReplicas`) and actual conditions before concluding.

When status has not changed, **do not PATCH**. `lastTransitionTime` should update only when the condition's `status` transitions per condition conventions, never set to `now()` on every pass. Use condition helpers such as `meta.SetStatusCondition` (where appropriate) and diff before writing. Kubernetes `Event` records should also be emitted on meaningful state transitions, rather than repeating identical `Warning` events every 10 seconds and causing noise.

## 8. Finalizers: Cleaning Up External Resources Safely and Repeatably

If a controller provisions resources **outside Kubernetes** (such as DNS records, database users, or cloud resources), the Kubernetes garbage collector does not delete them automatically. A **finalizer** keeps the parent object alive in a deleting state so the controller can perform cleanup before letting the API server remove it completely.

```yaml
metadata:
  finalizers:
    - platform.example.io/external-cleanup
```

Correct flow:

1. While the CR is not deleting, **add and persist the finalizer before creating external side effects**.
2. Once `metadata.deletionTimestamp` appears, create no new resources. Locate the exact external resource belonging to the CR using designed keys/UIDs.
3. Call delete or check deletion status. If the external API times out, return an error/requeue and **keep the finalizer**; verify state again on the next pass before deleting.
4. Once the external resource is gone or a `404` is verified for the exact target, treat cleanup as complete.
5. **Only after cleanup finishes** remove the finalizer. Kubernetes completes CR deletion once no finalizers remain.

```text
CR deleted -> deletionTimestamp appears
                    |
                    v
             Finalizer present?
                /       \
               No        Yes
               |          |
               v          v
             Finish     Clean up external resource
                            |
                       +----+----+
                       |         |
               Transient err   Deleted/absent
                       |         |
                     retry       v
                           Remove finalizer
                                 |
                                 v
                           CR disappears
```

Never leave finalizers stuck indefinitely without observability/alerts. If an external provider suffers a prolonged outage, have a risk-assessed exception runbook; **manually removing a finalizer** before cleanup is verified can leave orphaned resources, ongoing costs, or dangling access. Do not use finalizers for routine child Deployments/Services when owner references and garbage collection already manage their lifecycle.

## 9. External Side Effects: Preventing Duplicates on Timeouts

External systems such as cloud APIs, DNS providers, or databases do not share an atomic transaction with the Kubernetes API. Suppose a controller calls `POST /databases` to provision a database and the response times out; on the next reconcile, it does not know whether the database was created. Generating a fresh random ID each time produces two databases.

Safe design practices include:

- **Stable idempotency keys** if supported by the provider, such as a hash of cluster identity, namespace, and **CR UID**, plus resource type; never use request timestamps.
- **Deterministic resource names** or external tags/labels carrying the owner's UID, enabling GET/list lookups to find previously created objects.
- **Read-before-create** and **verify-after-uncertain-result**: if GET finds nothing, create; if timeout occurs, look up by key before retrying. Note that providers have their own eventual consistency, so `GET 404` immediately after a timeout does not always prove CREATE did not happen.
- **Persist external references** into `status` once verified; after restarts, still reconcile against the provider. Never rely solely on status: creation can finish right before writing status fails.
- **Finalizer + idempotent cleanup** to delete the exact resource by UID/external ID, avoiding deleting a recreated resource sharing the same name with a different UID.
- **Controlled compensation** when multiple side effects lack a shared transaction; document which steps are reversible and which require manual intervention.

Example state machine for an external database:

```text
New -> Ensure finalizer -> Provisioning
                          |
                          +-- provider resource exists by key -> Adopt verified ID
                          +-- provider resource absent -> Create with idempotency key
                          +-- timeout -> Retry lookup/backoff
                          |
                          v
                        Ready
                          |
                    deletionTimestamp
                          |
                          v
                     Deleting
                          |
                    Delete idempotently
                          |
                          v
                    Remove finalizer
```

Here `Adopt` strictly means **identifying the resource owned by this exact CR/UID**, never taking over external resources belonging to another owner. For systems requiring once-only creation without idempotency keys or reliable lookup, acknowledge the limitation: a controller cannot guarantee *exactly once* solely via retries; the provider contract/integration must change or a manual approval gate must be added.

## 10. Watches, Queues, and Controller Self-Recovery

Controllers should watch the **root CR** and any child resources whose state determines readiness. In controller-runtime, builders typically use `For(&WebApp{})`, `Owns(&appsv1.Deployment{})`, and `Owns(&corev1.Service{})`, or equivalent mappings. If a change source lacks Kubernetes watches, use authenticated callbacks/webhooks or periodic `RequeueAfter` checks.

| Change Trigger | What Should the Controller Do? |
| --- | --- |
| User updates `WebApp.spec.image` | Enqueue CR, ensure Deployment template matches new image |
| User deletes child Deployment | Owner watch receives delete, next pass recreates child if CR still exists |
| Deployment rollout finishes | Owner watch updates, recomputes `WebApp.status.Ready` |
| API server returns transient error | Return error so workqueue retries with backoff |
| External system changes without events | Poll on a bounded interval, adding jitter if needed |
| Controller restarts or leadership moves nodes | Re-list/reconcile from current state; rely on no in-process memory |

Watching only CR `generation` changes cuts loops from status updates, yet overly aggressive predicates can drop metadata/finalizer updates or child triggers if misplaced. Design watches/predicates around **reasons reconciliation is needed**, and test deletions and child readiness changes. Startup typically needs to re-list existing objects; never assume you only handle resources created after the controller starts.

To avoid overloading the cluster, cap parallel reconciles (`MaxConcurrentReconciles`), use client rate limiters, record workqueue depth and retry metrics, and coordinate multiple controller replicas carefully. Leader election helps keep replicas from acting simultaneously in undesirable ways; **even with leader election, write reconcile idempotently**, because failovers, retries, and other actors can still introduce races.

## 11. Testing Interruptions and Transient Failures

A controller is only resilient after testing **repeated reconciles and mid-step failures**, not just the happy path where creating a CR spawns a Deployment. Suggested test matrix:

| Scenario | Test Action in Test Environment | Expected Outcome |
| --- | --- | --- |
| Repeated reconcile on unchanged state | Invoke reconcile repeatedly on same CR/status | No continuous resourceVersion churn, no extra resources, no useless events |
| Child deleted | Delete controller-managed Deployment in test | Reconcile recreates exactly one Deployment with matching owner UID |
| Timeout after CREATE | Mock API returning timeout while simulating CREATE succeeded | Retry finds existing child/resource, creates no duplicate |
| Conflict on PATCH | Two actors update an allowed shared/contended field | Retry fetches latest version, preserves non-owned fields |
| Spec changed mid-rollout | Change image v2 to v3 while v2 awaits Ready | Never report Ready=True for generation v3 based on v2's info |
| API server returns `429`/`503` | Inject short-lived client test errors | Controller returns error/backoff requeue and recovers when API clears |
| Invalid spec | Set port outside business-rule range | `InvalidSpec` condition, no hot loop, no external side effects |
| Controller restart | Stop controller after creating external resource before writing status | After restart, looks up by key/UID and resumes without duplicating resources |
| Delete CR while external API times out | Set `deletionTimestamp` and simulate delete errors | Finalizer stays, retries; removes finalizer once cleanup is verified |
| Cache lag after Create | Mock cache returning NotFound for one pass | Does not create randomly named resource; waits for cache/event and converges |
| CR deleted then recreated with same name | UID changes | Does not adopt or mistakenly delete external resource of another UID |
| Same CR name in two namespaces | Create `shop/catalog` and `dev/catalog` | Child resources/external keys stay isolated with no collisions |

### 11.1. Recommended Testing Tiers

- **Unit tests** for `desiredDeployment`, `desiredService`, spec validation, diffing, and error classification: fast with minimal environment dependencies.
- **Integration tests** using a simulated API server/etcd at an appropriate level (such as `envtest` for controller-runtime) to verify CRD schemas, status subresources, owner references, and optimistic concurrency. `envtest` typically **does not run kube-scheduler, the Deployment controller, or kubelet**, so it will not create Pods or run real rollouts.
- **End-to-end** on a test cluster (`kind`, `k3d`, or equivalent integration environment) to test real Deployment/Service reconciliation, child watches, readiness, RBAC, and application behavior.
- **Controlled failure injection** for external API timeouts, throttling, API server outages, leader election/failover, delayed events, and controller restarts.

You do not need to break a production cluster to prove retries work. Tests should use isolated namespaces/clusters, demo resources, clean teardown, and timeout caps; when testing cloud side effects, lock down test account scopes and monitor spend.

### 11.2. Signals and Logs to Monitor

To distinguish slow convergence from a stuck reconcile, track:

| Signal | Operational Meaning |
| --- | --- |
| Reconcile success/error counts by type | Distinguish system errors from invalid specs |
| Reconcile duration and `generation`-to-`Ready` lag | Measure convergence speed after changes |
| Workqueue depth, retries, and oldest item age | Detect backlogs or hot loops |
| CR `Ready=False`, reason, observedGeneration | Tell users what the system is waiting on and whether data is fresh |
| API server 429/5xx, client rate limiter | Spot overload or unstable connectivity |
| External API latency, 429, 5xx, retry-after | Tune backoff and concurrency caps |
| Lingering finalizers long after deletionTimestamp | Alert on stuck cleanup or broken external dependencies |

Logs should carry `namespace/name`, UID, generation, correlation reconcile ID, action, and reason. Use structured logging and never print tokens or Secrets. Alert on **orchestration behavioral SLOs** (time from spec change to Ready, error CR ratio, cleanup lag) rather than merely alerting on how many times Reconcile ran.

## 12. Troubleshooting Runbook When a Controller Fails to Converge

The example commands below apply to the illustrative CRD `webapps.platform.example.io` in namespace `shop`; run only when the cluster actually has that CRD and appropriate permissions:

```bash
kubectl config current-context
kubectl -n shop get webapps.platform.example.io
kubectl -n shop get webapp catalog -o yaml
kubectl -n shop get deployment,service,pods -l app.kubernetes.io/instance=catalog
kubectl -n shop get events --sort-by=.lastTimestamp
```

After identifying the **actual controller Deployment namespace/name**, inspect status and logs:

```bash
kubectl -n <controller-namespace> get deploy,pods
kubectl -n <controller-namespace> logs deploy/<controller-deployment> --since=15m
kubectl -n <controller-namespace> describe deploy <controller-deployment>
```

`<...>` are placeholders to substitute, never run verbatim. Never assume every controller lives in `kube-system` or is named `webapp-controller`.

Troubleshooting reasoning chain when not converging:

1. **Does the CR still exist and is spec valid?** Check `generation`, `deletionTimestamp`, finalizers, validation warnings, admission, and required fields.
2. **Is the controller receiving the resource?** Check RBAC for `get/list/watch`, namespace selectors, cache/watch, and controller Deployment health.
3. **Were child resources created/patched?** Read events, owner UID, Deployment/Service spec, `AlreadyExists` errors, admission, quotas, and scheduler.
4. **Are children ready?** Check Deployment observedGeneration, ready/available replicas, Pod readiness, image pulls, Service endpoints, and network/storage dependencies.
5. **Are there transient errors?** Classify 409/429/503/timeouts, inspect retry counts, backoff, and cases where an API succeeded prior to timeout.
6. **Does status reflect the right generation?** Compare `observedGeneration` on CR and children, inspect PATCH/conditions logic, and watch for stale `Ready=True`.
7. **Are deleting objects stuck?** Inspect finalizers and external resources by UID; never delete finalizers manually without assessing consequences.

### Case A: Deployment Created Twice After Controller Restart

The controller named the Deployment using a timestamp, then crashed after CREATE and before writing status. On restart, it saw empty status and created a Deployment with a different name. **Root cause:** relying on "already done" flags in status instead of looking up state via a deterministic identifier. Fix: deterministic name/owner UID, GET before CREATE, handle `AlreadyExists`, patch only owned fields, and safe retries; add tests simulating crashes after API success.

### Case B: Status Constantly Changes Even When Deployment Is Unchanged

The controller sets `lastTransitionTime = time.Now()` and calls `Status().Update()` every 2 seconds. Status events re-enqueue the CR, keeping Reconcile spinning and loading the API server. **Root cause:** status writes lacking diff checks. Fix: normalize and compare conditions, update `lastTransitionTime` only on status transitions, and PATCH only when an actual diff exists; consider suitable predicates, without using predicates to mask pointless write logic.

### Case C: API Server Continuously Returns `409 Conflict`

Two controllers edit `Deployment.spec.replicas`: HPA and the WebApp operator. Retrying conflicts does not solve field ownership contention. **Root cause:** two conflicting sources of intent. Fix: clarify autoscaling mode and ownership of the replicas field, adjust manifests/field managers; retry optimistic conflicts only after ownership is clear.

### Case D: External API Times Out, Resource Is Duplicated

The provider created the database but the response dropped; the controller retried with a new random name. **Root cause:** external side effect missing an idempotency key and lookup. Fix: key derived from CR UID, check existence before retrying, persist external ID upon verification, cap concurrency, and retain a finalizer for cleanup.

## 13. Design Checklist and Practice Questions

| Pre-Release Controller Question | Target Standard |
| --- | --- |
| Does repeating reconcile on unchanged state cause writes? | No-op when desired and observed already match |
| What if a request times out after creating a resource? | GET/verify via deterministic identity before retrying |
| Are two writers modifying the same field? | Explicit ownership and proper conflict handling |
| Does the controller use a cache? | Respect eventual consistency and delayed read-after-write |
| Are `NotFound` errors handled differently for CR vs. child? | Missing parent CR → success; missing child → ensure/create |
| Do invalid spec errors trigger hot retries? | Clear condition and wait for spec change |
| What if the API server or provider throttles? | Backoff, jitter, bounded retries, and concurrency budgets |
| Is `Ready=True` tied to the right generation? | Grounded in child readiness evidence for the new spec |
| What if CR is deleting and external cleanup fails? | Keep finalizer, retry observably, avoid wrong deletions |
| Do restarts or leader failovers corrupt state? | Zero reliance on process memory; safe under repeated runs |

### Practice Questions

1. Why do two consecutive `Update` events for the same CR not guarantee the controller will run Reconcile twice in that order? Given only namespace/name, what should Reconcile read?
2. A Service was deleted accidentally while the CR still exists. Why is returning `NotFound` success immediately on reading the child wrong, whereas `NotFound` when reading the parent CR can be normal?
3. The controller just called `Create` Deployment successfully, yet `Get` via informer cache returns `NotFound`. How do you avoid creating a duplicate?
4. An external provider times out after creating a database. Design an idempotency key and verification sequence before retrying creation.
5. After a user updates the image from `v1` to `v2`, `Ready=True` still carries `observedGeneration` for `v1`. When can `Ready=True` be reported for the new version?
6. CR deletion hangs because the DNS provider returns `503`. Why must the finalizer stay, and which metrics/alerts should fire?
7. An HPA and an operator both edit `Deployment.spec.replicas`. Why is increasing conflict retry counts not a long-term fix?
8. Design at least six test scenarios proving a controller never duplicates children or side effects after restarts and when the API server returns `429`.

### References

- [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/) — control loop and desired state principles.
- [Kubernetes Operator Pattern](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/) — extending Kubernetes with controllers and Custom Resources.
- [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/) — object deletion lifecycle and cleanup.
- [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime) — `Reconcile` types, clients, builders, caches, and controller capabilities.
- [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) — API resource versions, optimistic concurrency, watches, and API server behavior.

**Completion criteria:** a controller can receive the same request multiple times without creating duplicate resources, stop and resume while still converging, handle 409/429/timeouts properly, report `status` matching the current generation, clean up side effects safely with finalizers, and prove this via tests and metrics. That is the foundation for extending Kubernetes while keeping workloads operating at their **desired state** under real-world failure conditions.
