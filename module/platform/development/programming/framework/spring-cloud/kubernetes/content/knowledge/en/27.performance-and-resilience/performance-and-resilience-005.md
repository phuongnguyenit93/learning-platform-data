# Recovering a Watch After Disconnection or ResourceVersion Expiry

In the **Performance and Resilience** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson addresses the scenario where a Spring application or Configuration Watcher loses its update stream from the Kubernetes API server. The goal is restoring correct state, keeping recovery load bounded, and verifying that changes actually reach where they are used.

A reconnected socket is not enough to conclude the application has received new configuration. Likewise, a Pod still in `Running` is not enough to conclude the instance list used by Spring Cloud LoadBalancer is still valid.

After this lesson, you can:

- Distinguish transient connection errors from `410 Gone` caused by an expired watch checkpoint.
- Describe the LIST–WATCH cycle and how to rebuild the cache after an unreplayable gap.
- Design retries, RBAC, observability, and readiness policies for the watching component.
- Practice interrupting a stream, reconnecting, and verifying convergence without relying on a guessed `resourceVersion`.

## 1. Identify Which Component Is Watching Kubernetes

In a Spring Cloud Kubernetes system, multiple layers can participate in updates:

| Component | Responsibility to identify when investigating |
| --- | --- |
| Kubernetes client or informer | Receives API data, maintains cache, and manages watch stream lifecycle |
| DiscoveryClient | Provides instance info to application code or other components |
| Configuration Watcher | Watches config sources and emits refresh notifications per chosen deployment mode |
| Spring Cloud LoadBalancer | Selects instances from the configured data source; may have its own cache |
| Spring application receiving refresh | Reloads config sources and updates beans supporting live changes |

A name containing "watch" does not guarantee a Kubernetes WATCH connection. For example, DiscoveryClient docs describe catalog watch emitting scheduled heartbeats. That heartbeat interval is not the Kubernetes client's socket reconnect parameter. Therefore, identify whether the implementation is Fabric8, Kubernetes Java Client, or HTTP DiscoveryClient before tuning settings. With HTTP DiscoveryClient, the component talking directly to Kubernetes may reside in DiscoveryServer. [DiscoveryClient Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Running example throughout the lesson: the `orders` application needs a ConfigMap of the same name; a watching component must keep a current copy of that configuration. Decisions below about caches, queues, and retry timings are illustrative designs for this example, not guaranteed defaults across every Spring Cloud Kubernetes version.

## 2. LIST Builds the Baseline, WATCH Tracks Changes

Basic cycle:

1. LIST the resource set within the chosen scope.
2. Build the cache from the full result and capture `metadata.resourceVersion` of the **LIST response**.
3. WATCH the same scope starting from that checkpoint.
4. When the stream is interrupted, attempt to resume from the last safely accepted checkpoint.
5. If the server returns `410 Gone`, invalidate the old cache, LIST again, and start a new watch cycle.

This is Kubernetes' LIST–WATCH contract. Change history is retained for a finite window; this lesson does not assume a fixed retention duration. [Kubernetes API: efficient detection of changes](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

Abbreviated example of a LIST response:

```json
{
  "kind": "ConfigMapList",
  "metadata": {
    "resourceVersion": "7421"
  },
  "items": [
    {
      "metadata": {
        "namespace": "watch-lab",
        "name": "orders",
        "uid": "uid-orders-a",
        "resourceVersion": "7398"
      },
      "data": {
        "demo.version": "v1"
      }
    }
  ]
}
```

The watch starting checkpoint in this example is `7421`, not the item's `7398`. These values only illustrate field placement.

`resourceVersion` must be treated as an opaque string: preserve it verbatim and pass it back to the server. Never increment it by one, convert it into a timestamp, or choose checkpoints using numeric comparisons. A checkpoint is also bound to the resource set it represents. When changing clusters, resource types, namespaces, or selectors, the safe approach in this design is rebuilding the baseline rather than reusing an old checkpoint. [ObjectMeta and ListMeta definitions](https://github.com/kubernetes/apimachinery/blob/master/pkg/apis/meta/v1/types.go).

Scope convention in this example:

```text
scope = {
    clusterIdentity,
    apiGroup,
    apiVersion,
    resource,
    namespace,
    labelSelector,
    fieldSelector
}
```

If an application maintains separate streams for ConfigMaps, Secrets, and EndpointSlices, keep separate sync state per stream. Application design must also define how to handle the period when one source has updated while another has not; merging their data requires a clear business policy.

## 3. Two Different Recovery Scenarios

### 3.1. Disconnection While the Checkpoint Is Still Usable

Suppose `orders`'s cache has been safely updated up to checkpoint `R-a`. Then the TCP connection resets.

The watching component closes the old stream, waits per its retry policy, and opens a new stream from `R-a`. If the request is accepted, the cache continues receiving subsequent changes. There is no need to proactively discard the cache on every network error.

In this lesson's design, "safely" means the change has been applied to the cache and corresponding reconciliation work has been recorded in an internal queue. Merely finishing reading bytes from a socket does not meet that condition.

### 3.2. Server No Longer Serves Required History

Suppose the outage lasts longer and opening a watch from `R-a` returns `410 Gone`. Retrying repeatedly with the same checkpoint will not help the cache catch up.

The recovery plan in this example is:

- Transition cache state to requiring rebuild.
- Stop accepting callbacks from the old watch session.
- Fetch a fresh snapshot without forcing LIST back to the expired checkpoint.
- Replace the cache's authoritative dataset and detect disappeared items.
- Open a watch from the new snapshot's checkpoint.

A fresh LIST can show that current config is `v3`; it does not replay every intermediate transition `v1 → v2 → v3` that occurred during the disconnect. If the system must record every transition for billing or auditing, use a proper event store beyond this watch cache.

In Kubernetes Java Client, reflector code also distinguishes expired watches, updates the resource version after placing items into the store, and replaces the store upon resynchronization. This is a reference for understanding implementation, not application code to copy. [Kubernetes Java Client ReflectorRunnable](https://github.com/kubernetes-client/java/blob/master/util/src/main/java/io/kubernetes/client/informer/cache/ReflectorRunnable.java).

## 4. State Model to Avoid Overlapping Recovery

```mermaid
stateDiagram-v2
    [*] --> Listing
    Listing --> Watching: Snapshot installed
    Listing --> Backoff: Transient error
    Watching --> Backoff: Disconnect or premature stream error
    Watching --> Watching: Normal stream duration ended
    Watching --> Listing: HTTP or Status code 410
    Backoff --> Watching: Baseline and checkpoint still valid
    Backoff --> Listing: Baseline rebuild needed
    Listing --> Blocked: Permission or config error
    Watching --> Blocked: Permission or config error
    Blocked --> Listing: Fixed and watch restart requested
    Listing --> Stopped: Application shutdown
    Watching --> Stopped: Application shutdown
    Backoff --> Stopped: Application shutdown
```

`Blocked` here is an operational state of the watch loop, meaning root cause intervention or controlled recheck is required. It does not require stopping the JVM.

Manage each scope with a single lifecycle owner. When switching sessions, increment `generation` and ignore callbacks belonging to old generations. This prevents a stale callback from an old stream arriving late and overwriting a newly loaded snapshot.

The owner must close streams, cancel scheduled retries, and stop workers on application shutdown. If every error path spawns a new watcher without closing the previous one, connections and notifications can multiply after each incident.

## 5. Classify Errors Before Retrying

The table below shows the proposed handling policy for the illustrative application. Map actual HTTP client exceptions to these categories.

| Symptom | Handling |
| --- | --- |
| Stream ends after requested duration without error | Open next watch from checkpoint; do not treat every normal close as a failure |
| Premature EOF, connection reset, DNS error, or network timeout | Keep valid checkpoint; retry with backoff and jitter |
| HTTP `410` or `ERROR` event with `Status.code=410` | Switch to baseline rebuild; do not loop indefinitely on expired checkpoint |
| `429 Too Many Requests` | Respect server wait guidance if present; slow down retries |
| Transient `5xx` | Rate-limited retry; do not wipe checkpoint solely from status code |
| `401 Unauthorized` | Inspect client credential refresh flow and token source; avoid tight retry loops with bad credentials |
| `403 Forbidden` | Inspect ServiceAccount, verbs, resources, namespace, and RoleBinding; move loop to intervention state |
| `400`, invalid selector, or nonexistent API endpoint | Fix request or API compatibility before continuing |
| Event decode failure or full local queue | Do not advance checkpoint past safely accepted data; surface local failure and execute recovery plan |

An error can appear immediately when opening the request, or as an `ERROR` message inside an already-open stream. The classifier must parse structured status; searching logs for the word "expired" is insufficient.

Example error payload for a simulated transport:

```json
{
  "type": "ERROR",
  "object": {
    "apiVersion": "v1",
    "kind": "Status",
    "status": "Failure",
    "reason": "Expired",
    "message": "watch history is no longer available",
    "code": 410
  }
}
```

## 6. Replacing the Cache Correctly and Keeping Handlers Idempotent

### 6.1. A Fresh LIST Must Evict Disappeared Data

Consider this discovery cache case:

```text
Before outage: cache holds instances A and B
During outage: A is deleted, C is created
After fresh LIST: snapshot holds B and C
Required result: cache holds exactly B and C
```

Simply adding B and C into the old cache leaves A behind. In the illustrative application, build a candidate snapshot and swap the entire authoritative dataset. The old copy may be kept separately as fallback data if policy permits, but it must be marked stale and never silently merged into the new snapshot.

If a LIST spans multiple pages, publish the snapshot only after receiving the complete consistent set. When a pagination chain cannot complete validly, discard the candidate snapshot and start over. Never install page one as the entire current state.

### 6.2. Distinguish Name from Identity

In the `orders` ConfigMap example, use `namespace/name` to locate the current object and also track `uid` to distinguish an object deleted and recreated with the same name. When handling a late deletion event, verify the UID before removing from cache.

Handlers must tolerate repeated invocation: identical input data must not cause duplicate business side effects. Reconciling from current state is usually easier to control than treating every callback as an imperative execute-exactly-once command.

Example: the callback only marks `orders` as needing reconciliation. A worker reads the latest config from cache, validates it, and applies it. Ten rapid changes can coalesce into a single application of the latest state if business rules allow.

### 6.3. Pseudocode for a Self-Managed Component

The snippet below describes the lesson's algorithm, **not a Java API or Spring Cloud Kubernetes configuration**. If a library informer already owns the stream, do not wrap another loop like this outside it.

```text
needList = true
cursor = null
generation = 0

while running:
    try:
        if needList:
            generation = generation + 1
            closePreviousStream()
            markAuthoritativeCacheUnavailable()

            snapshot = listCompleteSnapshot(scope, resourceVersion = unset)
            candidate = buildCache(snapshot.items)

            installSnapshotAndScheduleReconciliation(candidate)
            cursor = snapshot.metadata.resourceVersion
            needList = false
            markBaselineInstalled()

        myGeneration = generation

        with openWatch(scope, cursor, finiteTimeout, allowBookmarks = true) as stream:
            for event in stream:
                if not running:
                    break

                if myGeneration != generation:
                    discard(event)
                    continue

                if event.type == ERROR:
                    raise classifyStatus(event.object)

                if event.type == BOOKMARK:
                    acceptProgressMarkerAfterPriorEvents(event)
                    cursor = event.object.metadata.resourceVersion
                    continue

                applyToCacheAndScheduleIdempotently(event)
                cursor = event.object.metadata.resourceVersion

        if streamEndedAbnormallyEarly:
            waitInterruptibly(backoffWithJitter())
        else:
            recordNormalStreamCompletion()

    catch ResourceVersionExpired:
        needList = true
        cursor = null
        markAuthoritativeCacheUnavailable()

    catch TransientFailure as failure:
        recordFailure(failure)
        waitInterruptibly(backoffRespectingServerDelay(failure))

    catch CredentialOrPermissionOrRequestFailure as failure:
        markRecoveryBlocked(failure)
        awaitControlledRetryOrConfigurationChange()

    catch LocalProcessingFailure as failure:
        markRecoveryBlocked(failure)
        preserveUnprocessedWork()
        awaitControlledRecovery()

finally:
    closePreviousStream()
    cancelRetryScheduling()
```

Functions that install snapshots, accept events, and enqueue work need crisp contracts. In an in-memory design, restarting the process LISTs from scratch. If checkpoints are persisted durably, cache or pending work must be persisted alongside the checkpoint; persisting only the checkpoint while dropping unprocessed items creates gaps.

This illustrative algorithm also avoids blocking on slow HTTP refresh calls directly inside the stream-reading loop. Emitting notifications and applying configuration belong to a reconciliation worker with its own success tracking and retries.

## 7. BOOKMARK Assists Progress, Not Health Checks

When requesting `allowWatchBookmarks=true`, the server may send `BOOKMARK` events carrying a progress marker. Advance the checkpoint via a bookmark only after preceding events have been safely accepted according to the cache or queue contract.

A bookmark is not a full config snapshot to write into the cache. Nor does the server guarantee sending bookmarks periodically, or even sending one in every session. Therefore, silence on a stream is not proof the stream is dead. `timeoutSeconds` bounds request duration, not event-inactivity duration. [ListOptions fields](https://github.com/kubernetes/apimachinery/blob/master/pkg/apis/meta/v1/types.go).

In this lesson's design, finite timeouts rotate connections in a controlled manner. Coordinate this with HTTP client read timeouts and proxy idle timeouts. A healthy stream with no changes should not be treated as failed just because `lastEventTime` is old.

## 8. Backoff, Jitter, and Recovery Load

A hundred replicas reconnecting immediately when the API server returns can trigger a load spike. In the illustrative design, use increasing backoff, cap it, add jitter, and reset only after a sustained period of healthy operation.

Standalone Java helper example for computing wait durations:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

final class ReconnectDelay {
    private ReconnectDelay() {
    }

    static Duration next(int attempt, Duration retryAfter) {
        int exponent = Math.min(Math.max(attempt, 0), 5);
        long ceilingMillis = Math.min(30_000L, 1_000L << exponent);
        long jitteredMillis = ThreadLocalRandom.current()
                .nextLong(ceilingMillis / 2, ceilingMillis + 1);

        Duration localDelay = Duration.ofMillis(jitteredMillis);
        if (retryAfter != null && retryAfter.compareTo(localDelay) > 0) {
            return retryAfter;
        }
        return localDelay;
    }
}
```

The 1-second and 30-second numbers are choices for this example. `retryAfter` is the wait hint already parsed by the HTTP layer if provided by the server; this helper does not parse headers itself. Wait intervals must be cancelable on shutdown. On reactive threads, use an appropriate scheduler instead of blocking the event loop.

Choices that help bound cost in this example:

- Watch only the required namespaces and resource sets.
- Share informers with the same scope within a process when the library supports it.
- Offload slow work to a bounded queue with an explicit full-queue policy.
- Coalesce duplicate refresh requests per application or configuration source.
- Track relist counts and sizes to spot overly expensive recovery loops.

Rough estimate used in this lesson: if `P` independent processes each fetch `N` objects per LIST, a simultaneous rebuild transfers data proportional to `P × N`. Selectors reduce objects of interest; they do not turn read permissions into per-label authorization.

Fabric8 reflector code handles the LIST–WATCH loop, store key synchronization, and its own retry mechanism. Therefore, verify actual behavior in the exact client version pulled by your application's dependencies. Do not assume every network error leads to the exact same number of LIST calls. [Fabric8 Reflector](https://github.com/fabric8io/kubernetes-client/blob/main/kubernetes-client/src/main/java/io/fabric8/kubernetes/client/informers/impl/cache/Reflector.java).

## 9. Connecting to Configuration Watcher and Spring Cloud LoadBalancer

For Configuration Watcher, verify both the source-watching path and the notification-sending path. Spring docs describe notification mechanisms via HTTP refresh or Spring Cloud Bus. Source selection rules, enabling Secret watching, and configuration properties must match the documentation of the exact deployed release. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

In the illustrative application, verify sequentially:

```text
Kubernetes source changed
    → watcher cache reconciled
    → notification task recorded
    → target replica receives notification
    → config source re-read
    → refresh-capable beans use new value
    → business behavior reflects that value
```

A notification delivery failure should not be mistaken for a Kubernetes watch failure. After recovering from a gap, verify target state; do not assume every intermediate notification was replayed merely because the informer obtained a new snapshot.

How the application consumes ConfigMaps also affects the outcome. Environment variables populated from ConfigMaps do not auto-update inside running containers. Volumes update via Kubernetes propagation, whereas `subPath` mounts do not receive ConfigMap updates that way. If the application reads files, account for file propagation time before checking values in Spring. [ConfigMap updates in Pods](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

For discovery, this lesson sets the end-to-end verification criterion as: is an instance removed from the data source still selected by LoadBalancer? Inspect supplier cache settings and refresh intervals instead of checking only reconnect logs.

Watching Pods directly also needs a clear purpose. A Pod existing does not mean its endpoint should receive requests. If the goal is calling a Service via DNS with startup-only config, evaluate whether the application needs a separate watcher at all. Every added watcher introduces another lifecycle to operate.

## 10. RBAC Must Permit Both Initialization and Recovery

The following example is for a component reading only ConfigMaps in the `watch-lab` namespace, not a complete manifest for a Configuration Watcher performing discovery and HTTP refreshes.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-observer
  namespace: watch-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-observer
  namespace: watch-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-observer
  namespace: watch-lab
subjects:
  - kind: ServiceAccount
    name: config-observer
    namespace: watch-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-observer
```

`get`, `list`, and `watch` are separate permissions. Verify permissions on the actual namespace and resource. Labels selecting sources do not restrict RBAC by label; Secret permissions must be granted separately if genuinely needed. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

You can check from an admin account permitted to impersonate:

```powershell
kubectl auth can-i list configmaps -n watch-lab --as=system:serviceaccount:watch-lab:config-observer
kubectl auth can-i watch configmaps -n watch-lab --as=system:serviceaccount:watch-lab:config-observer
```

If using EndpointSlice discovery, verify permissions on `endpointslices` in the `discovery.k8s.io` API group along with any other resources required by the implementation. Do not widen a Role to cluster-wide permissions just to make errors go away.

For Secrets, keep contents out of logs and telemetry. Diagnosing reconnects normally requires only resource type, scope, error code, and watch loop state; payload logging is unnecessary.

## 11. Practicing LIST–WATCH and Reconnect with PowerShell

This lab uses the Kubernetes API directly to observe the mechanism. It does not automatically deploy a Spring app or prove beans refreshed. Commands target a lab cluster, a new `watch-lab` namespace, and an operator permitted to create resources there.

### 11.1. Create the Data Source

```powershell
kubectl create namespace watch-lab

kubectl -n watch-lab create configmap orders --from-literal=demo.version=v1 --from-literal=demo.message=hello

kubectl -n watch-lab label configmap orders lesson=watch-recovery spring.cloud.kubernetes.config=true
```

In the API observation step, the selector uses `lesson=watch-recovery`. The Spring label only supports subsequent integration if your watcher release and config select sources by that label.

### 11.2. Capture a Snapshot and Dataset Checkpoint

```powershell
$apiPath = '/api/v1/namespaces/watch-lab/configmaps'
$selector = [Uri]::EscapeDataString('lesson=watch-recovery')
$listUrl = $apiPath + '?labelSelector=' + $selector

$listJson = kubectl get --raw $listUrl
if ($LASTEXITCODE -ne 0) {
    throw 'LIST failed'
}

$snapshot = $listJson | ConvertFrom-Json
$rv = [string]$snapshot.metadata.resourceVersion

if ([string]::IsNullOrWhiteSpace($rv)) {
    throw 'LIST result is missing resourceVersion'
}

$snapshot.items | Select-Object -ExpandProperty metadata
$rv
```

This dataset is tiny; pagination is not needed in this example. For large datasets, handle `continue` completely before publishing the snapshot.

### 11.3. Open the Stream and Modify Data in Another Window

Keep the variables from the previous step in the same PowerShell window:

```powershell
$watchUrl = $apiPath + '?watch=true&allowWatchBookmarks=true&timeoutSeconds=60'
$watchUrl += '&labelSelector=' + $selector
$watchUrl += '&resourceVersion=' + [Uri]::EscapeDataString($rv)

kubectl --request-timeout=75s get --raw $watchUrl
```

In a second window:

```powershell
kubectl -n watch-lab create configmap orders --from-literal=demo.version=v2 --from-literal=demo.message=updated --dry-run=client -o yaml | kubectl apply -f -
```

Observe the event carrying the new object. If the stream ends after the requested duration, that is an expected completion. This raw command is not an informer's automatic recovery loop.

### 11.4. Simulate a Client-Side Disconnect

Press `Ctrl+C` in the watch window. While the stream is closed, modify the config in the second window:

```powershell
kubectl -n watch-lab create configmap orders --from-literal=demo.version=v3 --from-literal=demo.message=recovered --dry-run=client -o yaml | kubectl apply -f -
```

Re-run the watch command with the old `$watchUrl`. If history is still served, you can observe updates since the initial snapshot.

Lab-specific note: `$rv` in the script is still the initial LIST checkpoint; the script does not update this variable as events arrive. Therefore, reopening may replay events you already saw. Real clients must manage checkpoints as described in the algorithm section.

### 11.5. Test the Expiry Branch Without Guessing Checkpoints

Do not treat a fabricated value like `resourceVersion=1` as a reliable test. It may not correspond to actual history retained on the cluster.

There are two ways to practice:

- On a test cluster where history retention can be controlled, save a real checkpoint and observe the response once that checkpoint is no longer served.
- With a simulated transport for your recovery loop, inject the HTTP 410 response or `ERROR` message from Section 5 to deterministically trigger the baseline rebuild branch.

When that branch runs, the next request must fetch a fresh snapshot; it must not keep sending watch infinitely with the old checkpoint. Re-run the LIST step, capture the new checkpoint, and open a watch from the new checkpoint to observe the equivalent outcome manually.

Also test deleting and recreating the `orders` ConfigMap while the client is disconnected. Post-recovery data must carry the new object's UID; the old object must no longer exist in the authoritative cache.

### 11.6. Verify Target Values

Read the current Kubernetes state:

```powershell
$current = kubectl -n watch-lab get configmap orders -o json | ConvertFrom-Json
$current.data.'demo.version'
$current.metadata.uid
```

To verify the Spring side, you need an `orders` application configured to read this source, an active refresh path, and refresh-capable beans. You can build an internal endpoint returning the applied `demo.version`; this is a test application endpoint, not a built-in Spring endpoint.

The expected outcome is that every replica supposed to receive the final change uses `v3`, or reports an explicit apply error. Reading `v3` via `kubectl` alone only verifies the Kubernetes source.

## 12. Resilience Observability and Readiness Policies

The following metric names are self-implementation suggestions, not built-in metrics guaranteed by Spring Cloud Kubernetes.

| Metric or state | Purpose |
| --- | --- |
| `app_k8s_watch_reconnect_total` | Count reopens, categorized by bounded-cardinality reason |
| `app_k8s_watch_expired_total` | Detect baseline rebuild branch due to expiry |
| `app_k8s_relist_duration_seconds` | Measure time to fetch and install snapshot |
| `app_k8s_watch_connected` | Track whether stream is open; do not use alone to assert convergence |
| `app_k8s_cache_baseline_installed` | Track whether cache has a baseline with no known unresolved gaps |
| `app_config_reconcile_pending` | Track pending config reconciliation work |
| Applied business config version | Compare current source against actual behavior |

Never put individual `resourceVersion`s, UIDs, or Secret contents into metric labels. Log errors by category and rate-limit logs when many replicas recover simultaneously.

Spring Boot advises against tying liveness to external systems because it can cause cascading restarts; readiness should be chosen based on the application's ability to serve. [Spring Boot: probing external state](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.external-state).

Applied to our example:

- **Missing required configuration at startup:** do not accept traffic until a valid copy exists.
- **Using valid configuration when watch disconnects:** may continue serving within the staleness budget set by operations.
- **Data too stale or config no longer meets business requirements:** drop readiness per policy while preserving diagnostics.
- **Watch loop encounters transient errors:** do not turn every reconnect into a liveness failure.

Time since the last event is not a reliable measure of staleness: the source may simply not have changed. If strict staleness bounds are required, design progress confirmation or rate-limited periodic snapshots with per-source thresholds.

For testing, you can set an internal target such as "apply final configuration within 30 seconds after the API server returns to normal." This is a test criterion, which must include backoff, snapshot fetch, queue wait, notification, and application; it is not a default Kubernetes SLA.

## 13. Self-Check of Lab Outcomes

A recovery loop meets this lesson's goals when it demonstrates these cases:

1. Short disconnect: rate-limited reconnect that eventually converges on current data.
2. Expired checkpoint: fetches a fresh baseline instead of looping endlessly on the stale checkpoint.
3. Deleted during disconnect: vanished resources do not linger in the authoritative cache.
4. Recreated with same name: new identity is reflected accurately.
5. Lost permissions: reports the cause clearly without creating a hot retry loop.
6. Slow or failing side effects: read loop does not block indefinitely and pending work remains tracked.
7. End-to-end recovery: applied config or active instance list actually matches desired state.

Self-explanation questions:

- Why must the LIST checkpoint come from the collection's metadata?
- Why can a successful reconnect still leave a deleted instance inside LoadBalancer?
- If the cache received an event but HTTP refresh failed, where does retry responsibility sit in your design?
- When does operations allow continuing with the prior valid config, and what condition terminates permission to use the stale copy?
