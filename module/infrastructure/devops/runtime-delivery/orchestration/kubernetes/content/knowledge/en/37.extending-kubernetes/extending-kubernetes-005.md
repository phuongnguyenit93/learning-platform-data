# List, Watch, Informer, and Workqueue in a Controller

A Kubernetes controller should not run a loop that "lists every Pod every second and updates immediately" to maintain desired state. As resource counts grow, polling the entire API both wastes bandwidth and invites duplicate operations. Kubernetes provides the **list → watch → informer/cache → workqueue → reconcile** model so controllers receive change signals, process them at a controlled rate, and continuously drive **actual state** toward **desired state**.

For example, a custom `WebApp` object declares an image and replica count. The controller must create/update a matching Deployment; if someone modifies the Deployment manually, it must detect and correct the drift. When the API server or the controller itself restarts, it must resume operating without needing to replay every historical event verbatim. This is why **events wake up reconciliation; an event itself is not a business command requiring exactly-once execution**.

This lesson belongs to the **Extending Kubernetes** chapter of the Kubernetes orchestration module. It focuses on list/watch mechanics, `resourceVersion`, informer caches, event handling, rate-limited workqueues, reconciliation loops, multi-replica coordination, RBAC, and practical failure scenarios. Go examples here illustrate structural patterns based on client-go/controller patterns; workqueue function names may vary across client-go versions. `pseudocode` blocks are marked explicitly and should not be treated as immediately runnable programs without setting up clients, informers, CRDs, and required dependencies.

## 1. A Controller Is a State Reconciliation Mechanism, Not a Chain of Callbacks

### 1.1. Desired State, Actual State, and the Control Loop

In Kubernetes, `spec` describes what the user wants, while `status` and the state of related resources reflect observed results. A controller reads both sides, computes the difference, and applies necessary changes.

Example:

```yaml
# WebApp is an illustrative custom resource;
# it cannot be applied unless the cluster has the matching CRD and controller installed.
apiVersion: apps.demo.example.io/v1alpha1
kind: WebApp
metadata:
  name: catalog
  namespace: app
spec:
  image: registry.example.com/catalog:v2
  replicas: 3
```

The controller ensures Deployment `catalog` runs image `v2` with three replicas. If the Deployment currently has only two Ready Pods because Nodes lack resources, the controller does not treat creating the Deployment as "application complete"; it must distinguish Deployment spec state from actual availability to set meaningful conditions.

```mermaid
flowchart TD
    CR["WebApp: spec.image=v2, replicas=3"] --> R["Reconcile namespace/name"]
    R --> READ["Read current WebApp and Deployment"]
    READ --> DIFF{"Does actual state match desired state?"}
    DIFF -->|No| ACT["Create/patch Deployment, and status if needed"]
    DIFF -->|Yes| DONE["No further writes needed"]
    ACT --> OBS["API/other controllers process change"]
    OBS --> WATCH["Informer receives event / next reconcile pass"]
    WATCH --> R
    DONE --> WATCH
```

Two key properties:

- **Level-based reconciliation:** every run inspects the **current** state, rather than assuming each prior event was emitted and processed exactly once.
- **Idempotency:** re-running reconcile with the same desired/actual state must not trigger pointless side effects, such as rewriting an unchanged Deployment or provisioning a second external resource.

### 1.2. Why Not Do All the Work Inside Event Handlers?

Callbacks receiving `OnAdd`/`OnUpdate`/`OnDelete` can be invoked rapidly and back-to-back. If a callback makes slow API calls, runs migrations, or retries indefinitely, it blocks the event delivery path, causing the informer to fall behind the source.

Design callbacks to **compute a key and enqueue it**. Dedicated workers then read state, decide, and call the API. This decouples event ingestion speed from processing speed, enabling concurrency control, retry/backoff, graceful shutdown, and observability.

| Role | Responsible For | Should Not Do |
| --- | --- | --- |
| `List` | Fetching initial object set plus metadata version | Assume the snapshot will never change |
| `Watch` | Receiving ongoing changes from the API server | Treat the stream as permanently durable or exactly-once |
| `Informer` | Maintaining cache and firing object callbacks | Use cache like serializable transactions across API writes |
| Event handler | Converting events into keys to process | Run heavy business logic or repeated API writes |
| Workqueue | Deduplicating, scheduling, rate-limiting key retries | Act as a durable message broker or sole state store |
| Reconcile worker | Diffing desired/actual and writing controlled updates | Run only on one event type; trust stale event payloads |
| Controller manager | Running informers/workers, leader election, shutdown | Let multiple replicas write to external systems uncoordinated |

## 2. List: Knowing What Exists in the Cluster Before Watching Changes

### 2.1. A LIST Call Provides Objects and an Observation Version

The Kubernetes API allows listing resources by scope. In client-go, a `List` call typically returns a collection of objects along with `ListMeta.ResourceVersion`; for large sets, the API can return multiple pages using `limit` and `continue`. `continue` pages within a consistent list are designed to view the same snapshot per API semantics while pagination remains valid.

Read-only command examples:

```bash
kubectl config current-context
kubectl -n app get deployments -o wide
kubectl -n app get deployments -o json
kubectl -n app get pods -l app=catalog -o wide
```

In JSON, distinguish:

- `metadata.resourceVersion` on the **List object**: version checkpoint for the result set, used for subsequent watch/list calls per API rules.
- `items[i].metadata.resourceVersion`: individual object version, useful for optimistic concurrency on updates.
- `metadata.uid`: object identity; the same `namespace/name` can be deleted and recreated with a new UID.
- `metadata.generation`: generally increments when desired spec changes; controllers can use it to report `status.observedGeneration`.

`resourceVersion` is an **opaque token**, not a clock, timestamp, or integer supporting arbitrary addition/subtraction. Version semantics can depend on operation type and storage backend; never write algorithms that "add 1 and watch".

### 2.2. Why Must You List Before Watch?

If you only start Watching when the controller boots, objects that already existed and receive no new changes may **never be reconciled**. If you only List and stop, all changes after the snapshot are missed.

Combined model:

1. List the initial set of objects by scope/selector.
2. Build the cache from the snapshot and capture its `resourceVersion` checkpoint.
3. Watch from that checkpoint to receive subsequent changes.
4. If the watch expires or disconnects, reconnect properly; if the version is too old, relist/recover via the library mechanism.

Skipping step 3 leaves an **observation gap** between List and the next poll. Watching without building initial state leaves existing unchanged objects unprocessed.

```mermaid
sequenceDiagram
    participant C as Controller / Informer
    participant A as API server
    participant K as Local cache
    C->>A: LIST /webapps
    A-->>C: Snapshot + list.resourceVersion=rvA
    C->>K: Store initial state
    C->>A: WATCH /webapps from rvA
    A-->>C: ADDED / MODIFIED / DELETED...
    C->>K: Update cache, invoke handlers
    Note over C,A: Stream may close on timeout/connection drop
    C->>A: Resume WATCH with appropriate checkpoint
    Note over C,A: If resourceVersion too old: relist/reinitialize stream
```

`rvA` is an illustrative symbol, **not** real version syntax. At the client-go level, `Reflector` and internal informer components typically perform list/watch and checkpoint management; controller authors should not hand-roll a custom watch loop to replace what the library already handles.

### 2.3. Large LISTs: Pagination and Load Limits

When tens of thousands of objects of the same type exist:

- Use namespace-scoped informers or appropriate selectors if architecture allows.
- Never repeat a cluster-wide List on every event.
- Do not read the entire Kubernetes API every time a single key reconciles.
- Choose appropriate `limit`/pagination when calling the client API directly for stats; never combine pages from different points in time as if they were one consistent snapshot.
- Monitor API server request rate, response size, LIST latency, cache memory, and permissions.

Do not misuse label selectors in a way that **loses track** of objects needing cleanup: if an object stops matching a selector, the controller must understand it will vanish from the observed set; filtering and ownership logic must account for adds, updates, and deletes.

## 3. Watch: A Continuous Change Stream, Not a Permanent Log

### 3.1. Basic Event Types

A Watch API can emit:

| Event Type | Typical Meaning | Controller Usage |
| --- | --- | --- |
| `ADDED` | Object appeared in the watched set | Enqueue key for reconciliation |
| `MODIFIED` | Object has a new version/state | Enqueue if the change matters or to ensure reconciliation |
| `DELETED` | Object left the watched set or was deleted | Enqueue key for cleanup/ownership reconciliation |
| `BOOKMARK` | `resourceVersion` progress marker if sent by server | Useful for checkpointing; does not carry full domain object |
| `ERROR` | API reports a watch error, possibly with status | Handled by client/watch machinery; avoid treating as a normal object |

`BOOKMARK` events are not guaranteed on a fixed schedule; requesting bookmarks does not turn watch into a durable queue either. Exact API behavior depends on server capabilities, version, and resource. Rely properly on client-go informers instead of depending on a fixed count of bookmark events.

When Pods/Deployments/CRs change rapidly, multiple events may arrive before a worker processes them. The controller does not need to execute each event payload individually if the goal is **final state**; it must read the latest state and apply idempotent updates.

### 3.2. Expired `resourceVersion` and HTTP 410 Gone

The API server retains only bounded change history; watching from an overly old checkpoint can fail with `410 Gone`/`ResourceExpired`. The right recovery is not to "keep incrementing the version" or ignore missed changes. It must recover **the current state set** (relist) and resume watching from the new checkpoint; informer/reflector libraries normally automate this cycle.

Scenario:

1. The controller disconnects for a long time while Deployment `replicas=2`.
2. A user changes it to 5, then back to 3 while the controller is offline.
3. Upon reconnect, the jump to 5 may no longer exist in watch history.
4. Reconcile sees current spec is 3 and converges the Deployment to **3 replicas**, without needing to "replay" the 2 → 5 → 3 history to reach desired state.

For workflows that must process **every state transition**, such as individual payments or audit events, **do not use Kubernetes Watch as a durable event bus**. Use an appropriate messaging/transactional log system with dedicated deduplication and idempotency.

### 3.3. Watches Can Close Without Any Logic Bug

Watch connections can close due to timeouts, load balancers, API server leader switches, network faults, or resource pressure. This is normal in long-running controllers. What matters is:

- The client reconnects with sensible retry/backoff, avoiding request floods against the API on failure.
- Do not wipe the local cache or recreate all resources upon seeing a single disconnect.
- Monitor watch errors, relist rates, cache lag, and time to resync.
- If the API becomes unavailable, workers may read **stale** cache data; do not treat cached state as absolute confirmation of current cluster conditions.
- Never repeatedly trigger off-cluster side effects just because a watch reconnected.

### 3.4. Difference Between `kubectl --watch` and an Informer

`kubectl get pods --watch` is very useful for **observing** during debugging:

```bash
kubectl -n app get pods --watch
kubectl -n app get deployments --watch
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

However, CLI watch is not a cache + queue + retry library for controllers. Seeing many lines stream across the screen does not mean a controller must process each line independently. The CLI is also bound by RBAC and stops when the terminal closes.

## 4. Informer: Turning ListWatch into a Cache with Callbacks

### 4.1. Internal Building Blocks

In client-go, the foundational pipeline involves these concepts:

- **ListerWatcher / ListWatch:** performs List and Watch calls for a resource/scope/selector.
- **Reflector:** feeds list/watch state into local storage; handles reconnects/relists.
- **Store/indexer:** caches objects, commonly indexed by namespace/name and optionally custom indexes.
- **SharedInformer:** shares one watch/cache stream across multiple handlers for the same object set, instead of opening separate watches per handler.
- **Event handler:** `OnAdd`, `OnUpdate`, `OnDelete` receive signals from the informer to enqueue keys.
- **Lister:** provides fast object reads from cache, **without** making a direct GET to the API server on every call.

```mermaid
flowchart LR
    A["API server"] -->|LIST + WATCH| B["Reflector / ListWatch"]
    B --> C["Local indexer / informer store"]
    C --> E["Lister.Get(namespace/name)"]
    C --> D["OnAdd / OnUpdate / OnDelete"]
    D --> Q["Workqueue: keys"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 --> R["Reconcile state"]
    W2 --> R
    E --> R
    R -->|Create / Patch / Status| A
    A -.->|Next event| B
```

API resources written by workers generate new events that can cycle back to the queue. This is not a bug: **reconciliation must converge**, meaning once states match, subsequent passes produce no useless writes.

### 4.2. What Does a Shared Informer Mean?

If a controller needs multiple handlers on Deployments, use one shared informer (via an appropriate factory) to avoid opening duplicate watch/list streams. When watching different resource types (such as `WebApp` and `Deployment`), separate informers are still needed; the factory unifies lifecycle and scope management.

Benefits and limitations:

| Benefit | Limitation to Remember |
| --- | --- |
| Reduces duplicate List/Watch requests | Cache consumes RAM; overly broad scopes increase memory use |
| Fast reads from local lister | Data has **eventual consistency**, may lag behind just-completed writes |
| Handlers receive add/update/delete signals | Callbacks can fire multiple times on relist/resync; not exactly-once |
| Supports indexed lookups | Index returns only what is in cache; wrong selector/scope omits objects |
| Supports WaitForCacheSync before workers | Initial cache sync does not guarantee two informers hold an identical-timestamp snapshot |

### 4.3. `HasSynced` and `WaitForCacheSync`

When starting informers, wait for initial cache synchronization before letting workers reconcile. If workers run too early, listers can return `NotFound` for objects that actually exist, leading to duplicate creations or mistaken cleanups.

Pseudocode:

```go
// Conceptual pseudocode, not a complete client-go API.
factory := NewInformerFactory(client, namespace, options)
webAppInformer := factory.WebApps()
deploymentInformer := factory.Deployments()

factory.Start(ctx.Done())

if !WaitForCacheSync(ctx.Done(),
    webAppInformer.HasSynced,
    deploymentInformer.HasSynced) {
    return fmt.Errorf("initial informer cache sync failed")
}

startWorkers(ctx, 3)
<-ctx.Done()
shutdownQueueAndWaitWorkers()
```

In real code, factory/client names for CRDs depend on code generators, dynamic informers, or frameworks. Client-go `SharedInformerFactory` provides start and cache-sync methods; check the exact API for your dependency version. The key is **never ignoring sync failures** and honoring context cancellation so the controller does not hang forever when the API server is unreachable.

**Cache sync** mainly indicates the initial list phase has been processed. It does not mean all other controllers have finished updating or that two resource caches share an atomic point-in-time snapshot.

### 4.4. Resync vs. Relist

This is a very common point of confusion:

- **Relist** queries the API again to synchronize the object set when needed, such as after an expired checkpoint.
- **Informer resync** can periodically re-trigger `OnUpdate` callbacks for objects already in the local store even if `resourceVersion` has not changed; it does not necessarily issue a new LIST call to the API.
- **Periodic reconcile** is a controller-level choice, using `AddAfter`, resync, or a custom mechanism to detect drift, especially for off-Kubernetes resources.

Never rely on resync to "fix" a non-idempotent reconciliation loop. If a resync-triggered `OnUpdate` makes the controller send an email a second time, the bug is in how side effects are controlled.

### 4.5. How Should OnUpdate Decide to Enqueue?

For example, a Deployment update that only changes `status.availableReplicas` typically does not require editing WebApp's `spec`, yet may require updating WebApp's `status`. If you filter out every update where `metadata.generation` is unchanged, you can **miss important status changes**. Conversely, enqueuing every update is safe for correctness when reconcile converges, though it can add load.

A balanced approach:

- Enqueue any change affecting desired state or conditions that must be published.
- Use predicates/targeted comparisons if load reduction is needed, backed by tests proving no vital signals are dropped.
- When unsure, prefer cheap/idempotent reconciles before optimizing event filters.
- Never compare pointers of cached objects as mutable data; treat objects returned by listers as **read-only**, and deep-copy before modifying temporary copies.

## 5. Event Handlers: Turning Changes into Keys

### 5.1. Keys, Not Full Objects

For namespace-scoped resources, keys are usually formatted as `namespace/name`; for cluster-scoped objects, keys may simply be `name`. Handlers should convert the object to a key and enqueue it, rather than passing object pointers down a long processing pipeline (the object may already be stale).

```go
// Pseudocode: conceptual types and functions illustrating the three callbacks.
OnAdd(obj):
    key := NamespaceNameKey(obj)
    queue.Add(key)

OnUpdate(oldObj, newObj):
    key := NamespaceNameKey(newObj)
    queue.Add(key)

OnDelete(objOrTombstone):
    key := KeyFromObjectOrDeletedTombstone(objOrTombstone)
    queue.Add(key)
```

In client-go, helpers such as `cache.MetaNamespaceKeyFunc` and `cache.DeletionHandlingMetaNamespaceKeyFunc` can be used for the applicable API version. Distinguish:

- **Key deduplication:** multiple events for the same key can be coalesced by the queue; no need to create an independent task per event.
- **UID:** if an object is deleted and recreated with the same `namespace/name`, the controller must identify the new object via UID/generation when managing external resources or finalizers.
- **Event payload:** only a signal; by the time a worker executes, a newer version may exist or the object may be gone.

### 5.2. `DeletedFinalStateUnknown` and Tombstones

In certain cases, an informer can miss the exact delete event of an object before the cache resynchronizes. The `OnDelete` handler may receive a **tombstone** instead of the object directly, typically represented by `cache.DeletedFinalStateUnknown` in client-go. The tombstone can carry the last known object and key.

If a handler casts `obj.(*v1.Pod)` directly without checking for tombstones, the controller may panic or skip cleanup. Use a tombstone-aware key extraction helper or an explicit branch.

Pseudocode:

```go
func keyForDelete(obj interface{}) (string, error) {
    // client-go helper handling both objects and DeletedFinalStateUnknown.
    return cache.DeletionHandlingMetaNamespaceKeyFunc(obj)
}
```

Rapid delete-and-recreate under the same name requires care: a reconcile reading the newly created object **must not delete the new object's resources** just because an event originated from the old object. When touching external systems, you may need to retain the old UID in work metadata or rely on finalizer/owner identity and precondition checks.

### 5.3. Watching Both Primary and Secondary Resources

The WebApp controller cares about at least two sources:

1. **WebApp:** changes to `spec.image`, `spec.replicas`, deletionTimestamp, or finalizers alter desired state.
2. **Deployments managed by the controller:** edited directly, deleted, or rollout conditions change; must enqueue the **owning WebApp** to fix drift or update status.

Relationship pattern:

```mermaid
flowchart TD
    WA["WebApp catalog changes"] -->|OnAdd/Update/Delete| Q["Queue: app/catalog"]
    DP["Deployment catalog changes or deleted"] -->|Owner reference| OWNER["Identify owning WebApp"]
    OWNER --> Q
    Q --> RECON["Reconcile WebApp app/catalog"]
    RECON --> APPLY["Diff and adjust Deployment/status"]
    APPLY --> DP
```

When using `ownerReferences`, adhere to Kubernetes namespace/scope rules. Never reference an owner in a different namespace for a namespace-scoped dependent. Verify owner kind/API group/UID, not just name; avoid accidentally "adopting" a user-created Deployment without valid ownership.

You can use a namespace-scoped Deployment informer or an owner-UID indexer to map child events back to the parent. If a child resource lacks an owner reference or the owner was deleted, the controller needs an explicit policy: ignore, clean up if ownership is verified, or surface an error for intervention.

## 6. Workqueue: Do Not Treat Events Like a Durable Message Queue

### 6.1. Why Is a Queue Needed?

An informer can receive 100 events in seconds, whereas the API creating Deployments may handle only a few dozen operations per second. A key-based workqueue helps:

- Prevent back-to-back events for the same key from causing redundant work.
- Decouple fast callbacks from slow processing.
- Run multiple workers concurrently on **different keys**.
- Support delayed requeues and rate-limited retries.
- Enable controlled shutdown without endlessly accepting new work.

A typical workqueue exposes operations semantically like `Add`, `Get`, `Done`, `AddRateLimited`, `Forget`, `NumRequeues`, and `ShutDown`. In newer client-go versions, queue APIs may use generic `Typed...` types; constructor names vary by version, while these semantics remain core.

### 6.2. Key Deduplication, Not Exactly-Once

Suppose the informer receives:

```text
10:00:00 WebApp app/catalog replicas 2 -> 3
10:00:01 Deployment app/catalog available 1 -> 2
10:00:02 WebApp app/catalog image v1 -> v2
10:00:03 Deployment app/catalog available 2 -> 3
```

All may resolve to the same key `app/catalog`. The queue can coalesce them or mark an in-flight key dirty to run once more afterward; the worker **does not necessarily run four times**. If a worker is mid-run when an update arrives, the key is re-queued after `Done` per queue semantics.

Notes:

- A key in the queue is an **intent to re-evaluate**, not a complete event payload to replay.
- After a crash, an in-memory queue is lost. When the controller restarts, informers List existing objects to rebuild the work.
- By default, the same key is not processed concurrently by multiple workers from a single queue, yet **two controller replicas with separate queues** can still reconcile concurrently without leader election or another coordination mechanism.
- A workqueue does not provide distributed transactions or locking for external systems.

### 6.3. Worker Loop and Success/Error Handling Rules

Pseudocode illustrating the sequence:

```go
// Version-neutral pseudocode, not complete client-go code.
func worker(ctx, queue):
    while not ctx.Done():
        key, shutdown := queue.Get()
        if shutdown:
            return

        err := reconcile(ctx, key)
        queue.Done(key)

        if err == nil:
            queue.Forget(key)            // reset retry history
        else if isPermanentError(err):
            recordConditionAndEvent(key, err)
            queue.Forget(key)            // avoid endless hot retries
        else:
            queue.AddRateLimited(key)    // rate-limited backoff
```

In real code, use `defer queue.Done(item)` inside the processing helper so it is always called on returns or handled panics. Depending on implementation, `Forget`/`Done` ordering and item types should match the chosen workqueue version's semantics; the pseudocode emphasizes that **every Get must have a Done**, success must **Forget**, transient errors must **backoff**, and permanent errors must **record conditions and avoid infinite hot loops**.

You also need a mechanism for "permanent" errors to be re-evaluated when a user fixes `spec`, a Secret, or a dependency; calling `Forget` does not mean the key can never be enqueued again. Handlers must watch relevant change sources or use controlled periodic checks.

### 6.4. Rate Limiters and Retry Budgets

Transient errors such as HTTP 429/503, API timeouts, conflicts, or unready backends require backoff retries. Configuration errors like invalid image format, missing required fields, or policy rejections should not hot-retry continuously. Different error classes call for different policies:

| Error | Handling Strategy |
| --- | --- |
| API timeout/`TooManyRequests` | Rate-limited retry, honoring `Retry-After` if provided by library/contract |
| `Conflict` on update | Re-GET latest state and recompute patch/update; bounded retry |
| Dependency not Ready | Requeue after an appropriate delay, update condition status |
| Validation error from `spec` | Set `InvalidSpec` condition; wait for user fix and new event |
| `Forbidden` from wrong RBAC | Surface operational/permission error; avoid infinite tight requests |
| API server unreachable | Worker-level backoff and global QPS caps; avoid retry storms |
| External API created resource but response lost | Check idempotency/operation ID before creating again |

Avoid stacking unbounded retry loops across **worker, HTTP client, framework, and gateway** simultaneously. Multiplying layers multiplies requests. Keep retry budgets and concurrency limits tuned for both the API server and external services.

### 6.5. Timed Requeues and Long-Running Operations

If a controller needs to recheck state after 30 seconds, enqueue the key via delayed scheduling like `AddAfter` or return an equivalent `RequeueAfter` result in the controller framework. Never call `time.Sleep(30s)` inside a worker: it ties up the worker and starves other keys.

For asynchronous external resources, such as requesting a cloud load balancer and waiting for provisioning to finish, reconcile should:

1. Issue an idempotent request with a correlation ID/operation ID.
2. Persist/record enough state to know the request was sent.
3. Requeue in a controlled manner.
4. On the next pass, read actual state from the API/cloud.
5. Update conditions once complete or failed.

## 7. Reconcile: Converging Over Multiple Invocations

### 7.1. Typical Steps

For key `app/catalog`:

1. Parse namespace/name; validate key format.
2. Retrieve `WebApp` from the informer lister. If missing, handle deletion/garbage collection per ownership and finalizers.
3. If `deletionTimestamp` is set, run the defined cleanup branch.
4. Validate spec and prerequisites.
5. Compute desired Deployment from current spec.
6. Fetch existing Deployment and compare controller-owned fields.
7. Create if absent, patch/update if drifted, no-op if already matching.
8. Read/evaluate availability status as appropriate, updating `WebApp.status.conditions` and `observedGeneration` when observed changes occur.
9. Return result: success, retry with backoff, or requeue later to wait for readiness.

```mermaid
flowchart TD
    K["Get key from queue"] --> P["Read parent WebApp from cache"]
    P --> E{"Does parent still exist?"}
    E -->|No| CLEAN["Clean up if needed and safe"]
    E -->|Yes| DEL{"Has deletionTimestamp?"}
    DEL -->|Yes| FIN["Finalizer cleanup, remove finalizer when complete"]
    DEL -->|No| VAL{"Is spec valid?"}
    VAL -->|No| STATUS["Write InvalidSpec condition; await fix"]
    VAL -->|Yes| DES["Compute desired Deployment"]
    DES --> ACT{"Child exists and matches spec?"}
    ACT -->|Not found| CREATE["Create child"]
    ACT -->|Exists but drifted| PATCH["Patch controller-owned fields"]
    ACT -->|Matches| CHECK["Observe child status"]
    CREATE --> CHECK
    PATCH --> CHECK
    CHECK --> NEXT["Update status, requeue if needed"]
    CLEAN --> END["Done"]
    FIN --> END
    STATUS --> END
    NEXT --> END
```

This diagram does not replace conflict handling, stale-cache awareness, and concurrency rules. Right after creating an object, the lister may not have received the event yet, so `NotFound` immediately following create can still be normal. Reconcile must wait/requeue or read directly when strict confirmation is mandatory.

### 7.2. When to Use Cache vs. Direct GET?

| Situation | Recommendation |
| --- | --- |
| Computing desired state, routine parent/child lookups | Lister/cache is usually sufficient and lowers API QPS |
| Just created/updated and immediately need the latest server copy | May need a direct GET or wait for event/requeue; cache may not have caught up |
| Update requiring fresh `resourceVersion` hit `Conflict` | Re-GET from API or use retry-on-conflict helper, recompute changes |
| Cleanup involving risk of deleting external resources | Verify UID/identity, owner, and authoritative state to avoid mistaken deletion |
| Only surfacing status metrics where brief lag is fine | Cache is usually acceptable, while documenting eventual consistency |

**Never mutate objects returned by an informer cache.** If patching from an object, make a copy and construct a targeted patch. With Server-Side Apply, understand `fieldManager`, ownership, and conflicts rather than blindly overwriting Deployment fields managed by another controller.

### 7.3. Optimistic Concurrency and the Status Subresource

Kubernetes uses `resourceVersion` to detect concurrent updates based on stale state. When two controllers/users edit an object simultaneously, an update can return `Conflict`. Never bypass conflicts by retrying updates using the stale object:

```go
// Pseudocode for conditional status update logic.
for attempt := 1; attempt <= maxAttempts; attempt++ {
    current := apiGetWebApp(namespace, name)
    if current.notFound {
        return nil
    }
    desiredStatus := deriveStatus(current, deploymentState)
    if equalStatus(current.status, desiredStatus) {
        return nil
    }
    err := apiUpdateStatus(current.withStatus(desiredStatus))
    if err == nil {
        return nil
    }
    if !isConflict(err) {
        return err
    }
}
return RetryableConflict()
```

Note that `status` is typically a separate subresource when the CRD configures `subresources.status`; `update/patch` permissions on `webapps/status` differ from editing `webapps`. The controller should avoid modifying `spec`/`metadata` unnecessarily, and set `status.observedGeneration` to the generation actually evaluated. Writing status on every pass even when unchanged can emit `MODIFIED` events that trap the controller in a pointless self-triggering loop.

### 7.4. Finalizers and Deletion Lifecycle

If a controller must delete external resources before deleting WebApp, use a controlled finalizer. Sequence:

- When a valid new WebApp lacks the finalizer, add the controller's dedicated finalizer.
- When a user deletes WebApp, the API sets `deletionTimestamp`; the object persists because of the finalizer.
- Reconcile detects deletion and runs **idempotent** cleanup on the external API; if the resource is already gone, treat cleanup as done.
- Only after confirming cleanup succeeded and no protected data remains, remove the finalizer.
- If cleanup fails, keep the finalizer, set a condition/Event, and retry with backoff.

**Never add a finalizer without a controller recovery plan**: if the controller stays down permanently or lacks cleanup permissions, resources will stay stuck `Terminating`. Likewise, never arbitrarily remove a finalizer just to make the object vanish. External deletion must verify proper IDs/UIDs, not merely names, since names can be reused.

### 7.5. Reconcile Can Run Multiple Times for the Same State

Suppose a WebApp requests a three-replica Deployment; reconcile runs five times in a row due to watch reconnects, resyncs, and Deployment status updates. Once the Deployment matches desired spec, the next four passes should be mostly read-only, not sending five identical `Patch`/`Update` calls.

With external systems, "create database if absent" can race across replicas or lose responses. Use idempotency keys, unique external identifiers, query-before-create with business constraints, or transactional safeguards where available. **Leader election reduces the probability of concurrent instances acting simultaneously, but does not replace idempotent design**, especially during lease handoffs or when an old process has not yet stopped.

## 8. End-to-End WebApp Controller Architecture Example

This conceptual example ties the pieces together and **is not immediately compilable production code**. A real implementation requires CRD definitions, generated typed clients/informers/listers or dynamic clients, schemes/serializers, controller-runtime if chosen, RBAC, error handling, and unit/integration tests.

### 8.1. Resources and Ownership Relationships

The user creates WebApp. The controller creates a Deployment with an owner reference pointing back to WebApp and identifying labels. Events on both WebApp and Deployment enqueue the **same WebApp key**.

```yaml
apiVersion: apps.demo.example.io/v1alpha1
kind: WebApp
metadata:
  name: catalog
  namespace: app
spec:
  image: registry.example.com/catalog:v2
  replicas: 3
  port: 8080
```

A matching CRD and dedicated controller are required for the YAML above to take effect. Do not run `kubectl apply` without the CRD installed. If the Deployment's Pod template needs readiness/liveness probes, resource requests, Secrets, or Services, the controller must clearly define which fields it manages and how users configure them in WebApp spec.

### 8.2. Starting Informers and Workers

```go
// Pseudocode; type names illustrate architecture only.
func RunController(ctx, webAppClient, kubeClient) error {
    webApps := NewWebAppInformer(webAppClient, namespace="app")
    deployments := NewDeploymentInformer(kubeClient, namespace="app")
    queue := NewRateLimitingKeyQueue("webapp-controller")

    webApps.AddEventHandler(
        OnAdd:    func(obj) { queue.Add(key(obj)) },
        OnUpdate: func(old, now) { queue.Add(key(now)) },
        OnDelete: func(obj) { queue.Add(deleteAwareKey(obj)) },
    )
    deployments.AddEventHandler(
        OnAdd:    func(obj) { enqueueOwnerWebApp(queue, obj) },
        OnUpdate: func(old, now) { enqueueOwnerWebApp(queue, now) },
        OnDelete: func(obj) { enqueueOwnerWebApp(queue, unwrapTombstone(obj)) },
    )

    webApps.Run(ctx.Done())
    deployments.Run(ctx.Done())

    if !WaitForCacheSync(ctx.Done(),
        webApps.HasSynced, deployments.HasSynced) {
        return Error("cache not synced")
    }

    runWorkerPool(ctx, workerCount=3, queue, reconcile)
    return nil
}
```

Important points beyond syntax:

- Two informers exist because the controller manages parent WebApps and observes child Deployments.
- Handlers **only** enqueue; they do not create Deployments directly inside OnAdd.
- Workers start only after both caches finish syncing.
- The workqueue rate-limits retries; worker concurrency is bounded.
- Shutdown respects cancellation: stops enqueuing, lets in-flight operations finish within deadlines, and calls `Done` properly.

### 8.3. Reconcile Pseudocode

```go
func Reconcile(ctx, key string) error {
    ns, name := splitNamespaceName(key)
    parent, err := webAppLister.Get(ns, name)

    if IsNotFound(err) {
        // Parent is gone: do not delete a same-named child
        // if UID/owner does not match.
        return reconcileOrphansSafely(ctx, ns, name)
    }
    if err != nil { return err }

    if parent.DeletionTimestamp != nil {
        return finalizeIdempotently(ctx, parent)
    }
    if err := validate(parent.Spec); err != nil {
        return updateInvalidSpecCondition(ctx, parent, err)
    }

    desired := buildDeployment(parent)
    actual, err := deploymentLister.Get(ns, name)

    if IsNotFound(err) {
        err = createDeployment(ctx, desired)
        if IsAlreadyExists(err) { return RequeueSoon() }
        return err
    }
    if err != nil { return err }

    if !ownedByUID(actual, parent.UID) {
        return PermanentConflict("Deployment exists with different owner")
    }

    if !desiredFieldsEqual(actual, desired) {
        return patchOwnedFieldsWithConflictHandling(ctx, actual, desired)
    }
    return updateWebAppStatusIfChanged(ctx, parent, actual.Status)
}
```

`RequeueSoon`, `PermanentConflict`, and similar functions express policy rather than real Kubernetes APIs. In real implementations, keep in mind:

- `NotFound` and `AlreadyExists` can arise from cache lag or API races.
- The parent can be deleted/recreated while a worker runs; check UIDs.
- Owner references must be valid and properly scoped; a matching Deployment name alone is not enough to claim management rights.
- `Deployment.status.availableReplicas` updates asynchronously after spec changes.
- Once create/patch succeeds, a new reconcile pass will be triggered by watch, so there is no need to busy-wait immediately.
- Business error states should be surfaced in `WebApp.status.conditions`; do not merely log errors and hot-retry.

### 8.4. Minimal RBAC for the Example

The `Role` below in namespace `app` assumes the `webapps.apps.demo.example.io` CRD exists and the controller only manages this namespace. Never grant cluster-admin just to deploy a demo controller.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: webapp-controller
  namespace: app
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: webapp-controller
  namespace: app
rules:
  - apiGroups: ["apps.demo.example.io"]
    resources: ["webapps"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: ["apps.demo.example.io"]
    resources: ["webapps/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: webapp-controller
  namespace: app
subjects:
  - kind: ServiceAccount
    name: webapp-controller
    namespace: app
roleRef:
  kind: Role
  name: webapp-controller
  apiGroup: rbac.authorization.k8s.io
```

`patch/update` permissions on `webapps` are included for handling finalizer metadata; if the controller does not use finalizers or only patches metadata, permissions can be narrowed further per API design. If the controller also manages Services, Events, Leases, or other resources, add **precisely** those required permissions. CRDs are cluster-scoped, and installing CRDs does not belong in this namespaced Role. This is an illustrative snippet and excludes the Deployment running the controller binary or the CRD schema.

Check permissions in an authorized cluster:

```bash
kubectl auth can-i list webapps.apps.demo.example.io \
  -n app --as=system:serviceaccount:app:webapp-controller
kubectl auth can-i watch webapps.apps.demo.example.io \
  -n app --as=system:serviceaccount:app:webapp-controller
kubectl auth can-i patch webapps.apps.demo.example.io/status \
  -n app --as=system:serviceaccount:app:webapp-controller
kubectl auth can-i create deployments.apps \
  -n app --as=system:serviceaccount:app:webapp-controller
```

`--as` may require **impersonate permissions**; if disallowed, do not conclude the service account lacks permissions simply because impersonation returned `Forbidden`. Use `kubectl auth can-i` under your own identity or ask an administrator to verify via the proper workflow.

## 9. Multiple Controller Replicas and Leader Election

### 9.1. One Active Leader, Standby Replicas Waiting

When running multiple controller Pods for availability, each Pod has its own memory, informers, and queue. If all reconcile simultaneously:

- Concurrent Deployment creates contend with `AlreadyExists`.
- Status updates hit `Conflict`.
- External side effects can be duplicated if external APIs lack idempotency.
- Two instances can take conflicting actions using caches from slightly different timestamps.

A common solution is **leader election via Lease** in Kubernetes: only the replica holding the lease runs active reconciliation; other replicas wait to take over. Leases have an expiration and require renewal; if a leader cannot renew, it must stop work promptly and honor cancellation.

Illustrative Lease object example:

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: webapp-controller-leader
  namespace: app
spec:
  holderIdentity: controller-instance-a
  leaseDurationSeconds: 15
```

Do not manually create/edit this Lease to "steal leadership". In real implementations, the leader election library updates `renewTime`, `acquireTime`, and `leaseTransitions`, handling contention via the API. Controller authors configure appropriate durations/identities and **never** treat a Lease as an absolute mutex protecting external resources across every network partition.

### 9.2. Failover Still Requires Idempotency

When the Node hosting the leader loses connectivity, the old leader may briefly remain unaware it lost the lease while a new replica is elected. If both can reach external APIs, overlapping operations remain possible. Therefore:

- Use preconditions/UID/resourceVersion when updating Kubernetes resources.
- Use external operation IDs, fencing tokens, external leases, or transactional safeguards when managing sensitive stateful resources.
- Design every reconcile to resume safely after a controller crash.
- Stop workers cleanly when the context cancels and avoid detached un-cancellable goroutines.

Leader election increases controller availability, but does not automatically guarantee exactly-once processing across all connected systems.

## 10. Operating and Observing a Controller with Informers and Workqueues

### 10.1. Essential Metrics

| Metric / Signal | Usage |
| --- | --- |
| `workqueue_depth` | Number of keys waiting; sustained growth indicates workers are falling behind |
| `workqueue_adds_total` | Enqueue rate; sudden spikes may indicate event storms or feedback loops |
| `workqueue_retries_total` | Requeues due to errors; steady increases require root-cause investigation |
| Queue latency / unfinished work | How long keys wait and how long tasks stay in progress |
| Reconcile duration / errors / result | Latency, error rate, cause codes, and limits per controller |
| LIST/WATCH errors and reconnects | API/RBAC/network issues or expired checkpoints |
| Cache sync time / failures | Slow startups or inability to list/watch |
| API QPS, HTTP 429, conflicts | Whether the controller is overloading the API or contending heavily |
| `observedGeneration` lag and status conditions | Whether new desired specs have been observed and processed by the controller |
| Leader status / lease renewals | Active leader, failovers, and contention frequency |

Exact metric names depend on client-go/framework versions; some workqueue metrics emit automatically when a provider is registered, yet **never assume** every controller exports them. Avoid attaching `namespace/name` keys or UIDs to every histogram metric due to cardinality explosion; use logs/traces for per-key debugging and aggregate metrics by controller/result.

### 10.2. Isolating Failures by Layer

```bash
kubectl config current-context
kubectl -n app get deployment webapp-controller -o wide
kubectl -n app get pods -l app=webapp-controller -o wide
kubectl -n app describe deployment webapp-controller
kubectl -n app get events --sort-by=.metadata.creationTimestamp

# Commands below assume the deployment and label above exist.
kubectl -n app logs deployment/webapp-controller \
  --all-containers --tail=200 --timestamps

# For leader election Lease:
kubectl -n app get lease webapp-controller-leader -o yaml

# Check CRD/CR if installed:
kubectl get crd webapps.apps.demo.example.io
kubectl -n app get webapps.apps.demo.example.io
```

Commands with illustrative names do not mean every cluster has this controller installed. If a Deployment has multiple replicas, `kubectl logs deployment/...` may read only a subset of Pods depending on flags and client version; to investigate leader/follower bugs, target specific Pods and containers.

Symptom classification:

- **Cache never syncs:** check RBAC `list/watch`, CRD/API group existence, API connectivity, namespace selectors, and logs.
- **Cache synced but queue stays empty:** check handler registration, child→owner mapping, filters/predicates, and event types.
- **Queue grows, workers make no progress:** check worker startup, Get/Done pairing, deadlocks, API latency, backoff, and concurrency.
- **Continuous reconciles despite matching state:** check unconditional status patching, broken field diffs, resyncs, and feedback loops.
- **Duplicate creates / high Conflicts:** check UID/owner checks, stale cache, multiple replicas lacking leader election, and retry logic.
- **Objects stuck Terminating:** check finalizers, cleanup errors, RBAC, external dependencies, and recovery paths.
- **Child created yet never Ready:** read Deployment/Pod status, scheduling, image pulls, readiness, Service/networking, and Events; do not automatically blame the informer.

### 10.3. Correlated Log Format Example

```text
time=... controller=webapp key=app/catalog uid=... generation=12
action=reconcile-start queue_retries=2
desired_replicas=3 observed_replicas=2
action=patch-deployment result=success
action=update-status condition=Progressing
duration_ms=125
```

Never log Secrets, tokens, or payloads containing personal data. Key, UID, generation, correlation ID, and API outcome usually suffice to trace execution. Error logs should distinguish: permanent errors awaiting user fixes, transient errors retrying, and uncertain external operations needing reconciliation.

## 11. Common Scenarios

### Scenario A: Controller Restarts and Existing Objects Are Skipped

**Symptom:** CRs existed before the controller booted; the controller only watches new events, missing unchanged objects.

**Cause:** No initial List or failure to enqueue existing objects during cache initialization.

**Design fix:** Use standard informer/ListWatch, wait for cache sync, and ensure `OnAdd` events from initial population or initial reconciliation enqueue existing objects. Test controller restarts when nobody edits any CR.

### Scenario B: Watch Disconnects Long Enough to Hit `410 Gone`

**Symptom:** Controller was offline; upon reconnecting, old watch is rejected due to expired version.

**Cause:** `resourceVersion` checkpoint is too old to replay individual historical events.

**Design fix:** Let reflector/informer relist and resume properly; reconcile from current state and verify convergence. Never try to process "every event" via watch if the business needs a durable log.

### Scenario C: Status Updates Trigger an Infinite Loop

**Symptom:** After every OnUpdate, the controller writes identical `status.conditions` again; the API emits MODIFIED, the key re-enqueues, reconciles, and writes again.

**Cause:** Unconditionally updating status even when unchanged; missing semantic equality or observed generation checks.

**Design fix:** Update only when status actually differs; filter events thoughtfully or keep reconcile cheap/idempotent; measure API QPS and reconcile counts before and after.

### Scenario D: Second Controller Pod Creates Duplicate External Resource

**Symptom:** Two replicas concurrently reconcile one CR and both call an external API to create a resource.

**Cause:** Each Pod has its own queue/cache; missing leader election, idempotency, or fencing.

**Design fix:** Proper leader election, context cancellation on lease loss, external operation IDs, or unique constraints/fencing as suited to the domain. Test killing the leader right after an external API succeeds and before status updates.

### Scenario E: RBAC Error Prevents Informer Sync

**Symptom:** Controller looks `Ready` at the Pod level yet processes no WebApps; logs show `Forbidden: cannot list ...`; queue is empty.

**Cause:** ServiceAccount has `get` permission but lacks `list` or `watch` in the namespace/cluster scope.

**Design fix:** Align Role/ClusterRole with CRD instance scope, grant `get/list/watch` for informers; add `patch/update` on status subresources if needed; startup/readiness should reflect actual cache sync. Avoid granting cluster-admin as a shortcut.

### Scenario F: User Edits Deployment Directly, WebApp Does Not Restore It

**Symptom:** Controller watches WebApp but does not watch Deployment; a user edits the Deployment image directly, WebApp spec is unchanged, so no new event arrives.

**Cause:** Missing child-triggered watches or periodic reconcile to detect drift.

**Design fix:** Watch Deployments with matching owner UID, map child events to the parent WebApp key; add periodic resync/requeue if off-cluster drift is not visible via watch.

### Scenario G: Delete Callback Panics on Tombstone

**Symptom:** Controller occasionally panics when objects are deleted during an informer reconnect/relist.

**Cause:** `OnDelete` assumes every payload is a typed object and does not handle `DeletedFinalStateUnknown`.

**Design fix:** Use a tombstone-aware key extractor, test rapid delete/recreate, and verify UIDs before cleanup.

### Scenario H: Queue Backlog Spikes After API Server Errors

**Symptom:** API 429/503s rise, queue depth and retries climb; workers keep hammering the API, slowing cluster recovery.

**Cause:** Hot retries, excessive worker counts, unnecessary patches, or stacked client retry layers.

**Design fix:** Reduce QPS/concurrency, enable rate limiters/backoff and retry budgets; write only on actual state changes; monitor workqueue depth/latency, distinguishing transient from permanent errors.

## 12. Safe Hands-On Practice in a Sandbox

### 12.1. Lab: Observing List and Watch

In a test cluster where you have read access to Deployments/Pods:

```bash
kubectl config current-context
kubectl -n app get deployments -o wide
kubectl -n app get deployments -o json
kubectl -n app get deployments --watch
```

In a second terminal, within an **authorized lab namespace**, update a test Deployment or change image/tag through an approved pipeline. Observe new events in the watch stream. Record `metadata.uid`, `metadata.resourceVersion`, and `metadata.generation` across multiple `get -o json` reads. Do not assume `resourceVersion` increments by exactly 1 between reads.

If you lack permission to modify resources or have no test Deployment, perform only the read steps; never modify production workloads just to "generate events".

### 12.2. Lab: Cache and Key Deduplication

In a dedicated demo project using client-go or an approved framework:

1. Register an informer for a sandbox namespace and wait for cache sync.
2. Have the handler only enqueue keys, logging received event counts and actual reconcile counts.
3. Rapidly update a field on a demo CR/Deployment multiple times.
4. Compare event counts vs. actual reconciles; observe the queue coalescing keys and reconcile reading the latest state.
5. Restart the controller while the resource is unchanged; verify the initial List causes the resource to be reconciled.
6. Temporarily interrupt API connectivity in the sandbox, verifying reconnect/relist and zero duplicate external side effects.

**Pass criterion:** the controller converges to the final desired spec, not "reconcile count equals event count". If the controller must preserve progress across restarts, business state must live in CR/status, related resources, or a durable datastore—not solely in RAM variables.

### 12.3. Lab: Reconcile and Retry

Using a WebApp demo with matching CRD/controller:

- Create a WebApp with `replicas=2`; verify the child Deployment carries the right owner UID.
- Change `replicas=3`; verify the controller updates the Deployment.
- If permitted, manually edit the child Deployment; verify the controller corrects drift.
- In the sandbox, make a dependency temporarily unavailable; observe workers using `AddRateLimited` rather than hot-retrying.
- Trigger a permanent configuration error; verify status conditions and that a new event wakes reconciliation after fixing it.
- Delete the WebApp and verify finalizer cleanup behaves safely; never delete shared CRDs or PVs.

When injecting faults, set clear boundaries so you do not disrupt the API server, system namespaces, or other users' workloads; stop the lab if safety is uncertain.

### 12.4. Expected Results Table

| Scenario | What to Observe | Expectation |
| --- | --- | --- |
| Startup with existing CRs | Cache sync and reconcile | Parents are processed without needing edits |
| Watch disconnect / expired RV | Informer reconnect, relist | State converges regardless of event history |
| Burst updates on same key | Event count, queue depth, reconcile count | Keys coalesce; final spec wins |
| Child drift | Deployment event → parent key | Drift detected and fixed under proper ownership |
| API 429/Conflict | Retries, delays, API QPS | Bounded backoff, no storm |
| Delete/tombstone | Delete handler, cleanup, UID | No panics, no mistaken deletion of new objects |
| Controller failover | Leader lease, external effects | No duplicate domain actions, accurate status |
| Shutdown | Workers drain and queue shuts down cleanly | No goroutine leaks; restart recovers from API state |

## 13. Production Checklist and Misconceptions to Avoid

### 13.1. Design Checklist

- **Scope/RBAC:** Watched namespaces and resources clearly scoped; minimal `list/watch/get`, status/finalizer/child resource permissions.
- **Informer:** Shared factories/listers where appropriate; `WaitForCacheSync` before workers, handling sync failures.
- **Watch errors:** Never rely on permanent streams; handle reconnects, relists, `410 Gone`, and API backoff.
- **Handlers:** Callbacks only enqueue keys; tombstone-safe; accurate owner references and UID checks.
- **Queue:** Key deduplication, rate limiting, `Done`/`Forget`, bounded concurrency, graceful shutdown, retry budgets.
- **Reconcile:** Level-based/idempotent, patch only on diff; read cache respecting eventual consistency; handle conflicts and AlreadyExists/NotFound races.
- **Status:** Update `observedGeneration`/conditions accurately, avoid continuous status write loops; separate spec/status subresources.
- **Finalizers:** Idempotent cleanup, recovery path if controller fails; never strip finalizers until safe.
- **Multi-replica:** Leader election and/or fencing/idempotency for external APIs; cancel work on lease loss.
- **Observability:** Queue depth, retry rates, work duration, cache sync, watch errors, API 429s, reconcile results, and leader health.
- **Testing:** Restarts, reconnects, event bursts, delete/recreate, stale cache, RBAC denied, conflicts, API outages, and failovers.

### 13.2. Common Misconceptions Table

| Misconception | Accurate Understanding |
| --- | --- |
| "Watch delivers every historical event forever." | Watch history is bounded; 410 Gone requires state recovery via relist |
| "With an informer, you never have to worry about stale data." | Caches are eventually consistent and may lag behind recent writes |
| "Resync means sending a full API LIST every minute." | Resync can replay callbacks from the local store, unlike relist |
| "One event equals one business execution." | Queues coalesce keys; reconcile reads latest state and must be idempotent |
| "Handlers should patch Deployments directly for speed." | Handlers should enqueue; workers manage retries, rate limits, and concurrency |
| "The queue guarantees exactly-once and survives restarts." | Workqueues are typically in-memory; state must recover from Kubernetes/external datastores |
| "Pods with the same namespace/name are always the same object." | After delete/recreate, UID changes; verify identity before cleanup |
| "OnDelete always receives a typed object." | It can receive a `DeletedFinalStateUnknown` tombstone |
| "Calling UpdateStatus continuously is harmless." | It can create feedback loops and increase watch/API QPS |
| "Leader election replaces idempotency." | Lease failovers have split-brain boundaries; external effects need dedicated protection |
| "Cache synced means Deployments are Ready." | Cache sync only confirms initial observation, not workload health |
| "Fix RBAC list/watch errors by granting cluster-admin." | Grant exact verbs/scopes needed and inspect startup logs/conditions |

## 14. Self-Check Questions

1. Why does a controller need to **List before Watch** instead of only listening to events after startup?
2. How do `ListMeta.ResourceVersion` and an individual item's `metadata.resourceVersion` differ? Should you add integers to a resourceVersion token?
3. When Watch returns `410 Gone`, why is relisting and reconciling current state usually the right recovery?
4. Distinguish **relist**, **informer resync**, and **periodic requeue**.
5. Why is `WaitForCacheSync` needed before letting workers process keys?
6. The same key receives four consecutive events. Must the controller execute four reconciles? What guarantees the final result is right?
7. `OnDelete` receives `DeletedFinalStateUnknown`. What risk appears if the handler casts directly to a typed object?
8. When a worker calls `Get` from the queue, which situations call for `Done`, `Forget`, and `AddRateLimited`?
9. Why should you never mutate objects returned by an informer lister?
10. A controller writes identical `status` on every run. Why does this cause a feedback loop?
11. When a Deployment is edited outside the controller, how do you map Deployment events back to the owning WebApp key?
12. Two controller replicas write to an external resource. What risk does leader election reduce, and why is idempotency/fencing still required?
13. A child Deployment has the expected name but a different owner UID. Should the controller seize control and modify it?
14. In production, which metrics distinguish "not receiving events", "queue backed up", and "reconcile hitting API 429s"?
15. When a WebApp is deleted before an external resource finishes cleaning up, what role do finalizers play and how do you avoid permanent hangs?

**Expected mastery:** learners understand the pipeline **List/Watch → Reflector/SharedInformer → cache/indexer → event handler → rate-limiting workqueue → idempotent reconcile**, knowing why `resourceVersion`, cache sync, tombstones, retry/backoff, status/finalizers, ownership, and leader election are required. A reliable controller does not need to remember every event that ever happened; it must **always be able to reconstruct current state and converge safely toward desired state after failures, restarts, or Pod replacements**.
