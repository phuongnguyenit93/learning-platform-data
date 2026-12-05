# Update Latency and Multi-Pod Consistency

## Objectives and context

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, what needs to be verified is not merely “the ConfigMap was edited” but also “which Pods are serving with which configuration.” With multiple replicas, update signals, input data, and configuration-consuming objects can change at different times.

This lesson helps you:

- Separate data propagation latency, apply latency, and service-wide convergence time.
- Explain why Configuration Watcher or the refresh endpoint does not produce simultaneous updates across all Pods.
- Design configuration versions, snapshots, and reconciliation mechanisms to prevent mixed usage or out-of-order version application.
- Measure actual state on each Pod, including newly created Pods and terminating Pods.
- Choose a consistency level suited to business policy, access secrets, and system availability.

The running example is `shipping-service` with three Pods. Policy version `101` grants free shipping starting at `500000` VND; version `102` raises the threshold to `600000` VND. A `550000` VND order receives different outcomes depending on which version a Pod uses. This discrepancy must be visible and handled according to the business contract.

## 1. Updating the source does not mean every Pod has applied it

Distinguish four state layers:

| Layer | Question to answer | Appropriate evidence |
| --- | --- | --- |
| Configuration source | Has the desired object been written? | Source name, business version, and API response |
| Pod input | Has this Pod seen the new data yet? | Version inside the file or data just read by the client |
| Serving object | Which version does the bean or client actually use? | Snapshot of the object invoked in the business flow |
| Whole service | Have all required instances transitioned? | Per-Pod observation and functional verification |

The Kubernetes API may already hold version `102` while all three Pods still use `101`. One Pod may already see the new file while its singleton still holds the old value. A test endpoint that reads the new file directly does not prove connection pools or pricing objects changed.

**Convergence** in this lesson means that, after the source stabilizes and both propagation and application mechanisms operate, the in-scope instances eventually all use the desired version. It is a condition to design and observe, not a promise that waiting a fixed number of seconds automatically synchronizes every application.

If an application reads only at startup, or a refresh read old data with no follow-up check, runtime state may fail to converge even after the volume later updates properly.

## 2. Configuration delivery paths have different latency characteristics

| Configuration delivery path | What happens when the source changes | Consequence for convergence |
| --- | --- | --- |
| Environment variables from ConfigMap/Secret | Environment variables in running processes do not change automatically | Recreate Pods or processes by design; waiting is not a solution |
| Regular volume | Files can update after propagation latency | The application still must re-read and reapply |
| Mount via `subPath` | Does not receive automatic updates from the mounted source | Do not rely on file-update waiting models as with regular volumes |
| Client reading Kubernetes API | Client fetches data via its own re-read or watch mechanism | Account for caches, connections, permissions, and apply timing |
| Version-named source and new Pods | Pods are created with the selected reference | Old and new Pods still coexist during rolling deployments |

For volume-mounted ConfigMaps, Kubernetes notes that latency can include the kubelet sync period and cache propagation delay. Cache behavior depends on kubelet configuration; do not assume a figure like “always exactly one minute” across every cluster. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Volume-mounted Secrets carry similar caveats regarding updates, caches, and `subPath`. Beyond data delivery latency, also consider when clients switch credentials and when target systems revoke old values. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Spring Boot does not automatically turn every file change into a behavior change. With Spring Cloud Context, only sources and beans supported by the corresponding mechanism are handled; a new bean may also initialize only when accessed after refresh. See [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

## 3. Decomposing latency with observable milestones

Define milestones for a release of version `v`:

- `t0`: the orchestrator receives a successful source-write response.
- `tInput(i)`: Pod `i` can read the data of version `v`.
- `tTrigger(i)`: Pod `i` receives a reload signal.
- `tApply(i)`: the serving object in Pod `i` switches to version `v`.
- `tVerify(i)`: the observer verifies the behavior or applied state of Pod `i`.

Per-Pod and rollout latencies for a defined target Pod set `P` can be written as:

```text
inputLag(i)       = tInput(i) - t0
applyLag(i)       = tApply(i) - t0
verifiedLag(i)    = tVerify(i) - t0
convergenceLag   = max(verifiedLag(i)), for i in P
mixedWindow     = max(tApply(i)) - min(tApply(i)), for i in P
```

These expressions are meaningful only when milestones, the Pod set, and measurement methods are clearly defined. If any Pod remains unverified, never drop that Pod from the sample and announce the whole service has converged. Pending or timed-out rollouts must be reported separately.

`mixedWindow` describes the spread between version-switch moments across the Pod set; it does not assert that old requests finished. A request started before a Pod switched can still finish afterward using the old snapshot.

### Do not mistakenly add parallel propagation paths

When the application reads a volume while a Watcher monitors the API, there are two separate branches:

```mermaid
flowchart LR
    A[Write ConfigMap] --> W[Watcher sees change]
    W --> N[Send refresh signal]
    A --> K[Kubelet and cache]
    K --> F[New file reaches Pod]
    N --> R[App attempts reload]
    F --> R
    R --> V[Validate and apply snapshot]
    V --> O[Observe behavior]
```

The signaling branch can outpace the file-update branch. Therefore, you cannot always add them simply as “Watcher time plus kubelet time plus refresh time”: several stages run in parallel, and the order in which they meet determines the outcome.

If refresh arrives before the new data and there is no retry, `tApply` may never occur in that cycle. No finite latency formula can hide that failure mode.

### Measuring time without falling for clock skew

UTC timestamps across nodes can drift. When cross-Pod comparisons are needed, account for clock synchronization and error bounds. Inside a single process, measuring intervals with a monotonic clock is safer than subtracting two wall-clock timestamps that may jump.

A central observer can use its own clock to measure from write success until first observing the applied version on each Pod. That result is observation latency: it includes polling intervals, request latency, and sampling moments, not the exact internal switch moment inside the Pod.

## 4. Example of a refresh signal arriving too early

The numbers below illustrate a hypothetical scenario for analysis, not measured benchmarks or Kubernetes defaults:

| Pod | File `102` appears | First refresh | First result | Re-check reading valid data | Applies `102` |
| --- | --- | --- | --- | --- | --- |
| A | Second 8 | Second 12 | Reads `102` | Not needed for this switch | Second 13 |
| B | Second 25 | Second 12 | Still reads `101` | Second 29 | Second 30 |
| C | Second 63 | Second 12 | Still reads `101` | Second 68 | Second 69 |

From second 13 to second 69, the Pods switch versions sequentially. For these three Pods, the apply spread is `69 - 13 = 56` seconds. Beyond second 69, in-flight requests and verification timing still apply.

Without the two re-checks on B and C, files on all three Pods would eventually show `102` while B and C still served `101`. An HTTP success from refresh at second 12 does not prove it read the new version.

For a `550000` VND order, Pod A (already on `102`) denies free shipping, while Pod B (still on `101`) grants free shipping. This is the business impact of concurrent versions, not merely a timestamp discrepancy.

### Meaning and limits of `refreshDelay`

Configuration Watcher provides a delay parameter before emitting events; example configuration for the **Watcher** container:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "10000"
```

The example sets a `10000` millisecond wait. This value can reduce the risk of refreshing before volumes update, but it is not a guarantee that every Pod already has the new file. Measure on your actual cluster and check the mechanism of your Watcher version. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Do not put that parameter into the application and assume it controls kubelet. Never increase the delay indefinitely instead of detecting Pods that failed to receive or apply data.

## 5. Version identifiers and consistency scope

### 5.1. Distinguishing Kubernetes versions from business versions

Include an application-meaningful identifier inside the payload, for example:

```json
{
  "epoch": 102,
  "version": "shipping-2026-11-b",
  "freeShippingThresholdVnd": 600000
}
```

In this example, `epoch` is a sequence number issued by the team's release process for **one policy stream**. `version` is a human-readable, traceable label. One epoch must correspond to exactly one policy payload; if multiple pipelines issue numbers, establish an allocation mechanism or a single clear owner.

`metadata.resourceVersion` serves Kubernetes' internal versioning and concurrency control. Clients must treat it as opaque rather than casting it to a number to compare business versions or order unrelated objects. See [Kubernetes ObjectMeta](https://kubernetes.io/docs/reference/kubernetes-api/definitions/object-meta-v1-meta/).

Pods should include a UID identifier in observation data, because a Pod with the same role or workload name may have been replaced by a new process. An old report from a terminated Pod never substitutes for confirmation from the new Pod.

### 5.2. Different consistency scopes

| Scope | What must be guaranteed | Appropriate design |
| --- | --- | --- |
| Single read | No stitched-together partial property set | Read and validate an entire payload |
| Single JVM | Publish only valid snapshots; prevent stale tasks overwriting newer ones | Swap snapshot references with version checks |
| Single request | Use the same policy from start to finish | Grab snapshot once and pass it down the flow |
| Multi-request workflow | Quote and checkout honor agreed terms | Persist the version or decision data with the business record |
| Multiple Pods | Detect and handle stale instances | Reconcile versions across the actual instance set |
| Multiple services | Compatible behavior during transition | Version protocols, shared decision point, or dedicated orchestration |

A successful update of one ConfigMap does not provide a transaction across two ConfigMaps, one Secret, and clients in multiple Pods. Fields that must change together should live in one cohesive configuration unit; if forced across multiple sources, add compatibility contracts and detection for incomplete combinations.

## 6. Building consistent snapshots inside a Pod

To illustrate the principle, this section uses a non-sensitive JSON file as the policy payload. This is a **custom application design core**, not a feature automatically enabled by Spring Cloud Kubernetes. The JSON in this example is not assumed to be Spring Boot's Config Data import format.

The application needs an adapter to read the selected file or source, parse the full payload, construct the object, and push it into a snapshot store. The adapter can be invoked upon update signals and by a periodic reconciliation loop. If `/actuator/refresh` is used for standard PropertySources, design an explicit bridge; do not assume that endpoint automatically invokes your custom store.

### 6.1. Immutable policy object

Java 17+ sample:

```java
public record ShippingPolicy(
        long epoch,
        String version,
        long freeShippingThresholdVnd) {

    public ShippingPolicy {
        if (epoch < 1) {
            throw new IllegalArgumentException("epoch must be positive");
        }
        if (version == null || version.isBlank()) {
            throw new IllegalArgumentException("Missing policy version");
        }
        if (freeShippingThresholdVnd < 0
                || freeShippingThresholdVnd > 1_000_000_000L) {
            throw new IllegalArgumentException("VND threshold out of allowed range");
        }
    }
}
```

The one-billion VND cap is an illustrative rule of the lesson, not a Kubernetes limit. Use integer VND units here to avoid unit confusion and floating-point representation issues.

### 6.2. Preventing stale tasks from overwriting newer versions

```java
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class PolicyStore {
    public enum ApplyResult {
        APPLIED, ALREADY_APPLIED, STALE
    }

    public record ActivePolicy(ShippingPolicy policy, Instant appliedAt) {
    }

    private final AtomicReference<ActivePolicy> active;

    public PolicyStore(ShippingPolicy initial) {
        active = new AtomicReference<>(new ActivePolicy(
                Objects.requireNonNull(initial), Instant.now()));
    }

    public ActivePolicy snapshot() {
        return active.get();
    }

    public ApplyResult tryApply(ShippingPolicy candidate) {
        Objects.requireNonNull(candidate);
        while (true) {
            ActivePolicy current = active.get();
            long currentEpoch = current.policy().epoch();

            if (candidate.epoch() < currentEpoch) {
                return ApplyResult.STALE;
            }
            if (candidate.epoch() == currentEpoch) {
                if (!candidate.equals(current.policy())) {
                    throw new IllegalStateException(
                            "Same epoch with different policy content");
                }
                return ApplyResult.ALREADY_APPLIED;
            }

            ActivePolicy next = new ActivePolicy(candidate, Instant.now());
            if (active.compareAndSet(current, next)) {
                return ApplyResult.APPLIED;
            }
        }
    }
}
```

A Spring application can register `PolicyStore` as a singleton and inject it into the pricing component. The constructor takes the validated initial snapshot; without a required initial policy, the application should not accept business traffic that depends on it.

Swapping references via `compareAndSet` prevents a slow task processing `102` from overwriting `103` already published by another task. `ALREADY_APPLIED` makes redelivering the same content idempotent; identical epochs with differing content indicate a conflict to investigate. Java's atomic API is documented in [AtomicReference](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html).

This provides single-process consistency only. When a Pod restarts, this in-memory state disappears; preventing a new Pod from booting with stale configuration requires minimum-version checks or versioned source references before accepting traffic. `AtomicReference` does not coordinate across JVMs or provide durable storage.

### 6.3. Grabbing one snapshot for one decision

```java
public final class ShippingCalculator {
    private final PolicyStore store;

    public ShippingCalculator(PolicyStore store) {
        this.store = store;
    }

    public QuoteResult quote(long orderTotalVnd) {
        if (orderTotalVnd < 0) {
            throw new IllegalArgumentException("Invalid order total");
        }
        ShippingPolicy policy = store.snapshot().policy();
        boolean freeShipping = orderTotalVnd >= policy.freeShippingThresholdVnd();
        return new QuoteResult(freeShipping, policy.epoch(), policy.version());
    }

    public record QuoteResult(
            boolean freeShipping,
            long policyEpoch,
            String policyVersion) {
    }
}
```

The version in the response comes from the exact snapshot that computed the result. Never compute using one snapshot and then read `version` from `Environment` or another snapshot to attach to the result.

For multi-step workflows, store the snapshot or decision data alongside the quote/order, with an appropriate expiration and verification rule. Storing only a version code is insufficient if the system can no longer locate and apply that version's contents.

## 7. State reconciliation to overcome early or interrupted events

An update signal should be interpreted as “re-check the source.” Then the application must verify the read contents and applied state. Never treat receiving an event as proof that the job is done.

A reconciliation loop can execute:

```text
1. Identify the target of the release being tracked.
2. Read the entire payload from source or file via a fresh load.
3. Parse, check structure, units, and business constraints.
4. Compare epoch and content against the known target.
5. If input is still stale: record WAITING_INPUT, schedule recheck.
6. If input is invalid: record REJECTED, retain active valid snapshot.
7. If valid: attempt to publish snapshot; handle duplicates or stale versions.
8. Inspect the serving object and record applied version.
9. Continue periodic reconciliation to detect changes or new instances.
```

This is a custom model, not a claim that the default Watcher executes all nine steps. Without a source reporting the release target, an application can only report which version it has seen and used; it cannot infer that a newer version exists that it has not yet received.

Within a steady target rollout, if `102` is desired while the file still shows `101`, the accurate status is still waiting for input. If the source has already moved to `103`, the orchestrator must mark `102` as superseded or decide explicitly how to handle it; do not mark `102` as succeeded merely because the current value “looks newer.” For overlapping rollouts, coordinate targets and handle late notifications per rollout ID.

### Retries, periodic reconciliation, and system load

- Retries with backoff and jitter prevent all Pods from hammering requests simultaneously.
- Set deadlines and alert when exceeding target duration; hitting a deadline does not mean data reverts automatically to the old version.
- Periodic reconciliation heals early or dropped signals, provided the source remains accessible.
- Coalescing closely spaced signals reduces load when only the latest state matters.
- Re-receiving the same version must be idempotent, avoiding duplicate clients, tasks, or business side effects.

Short polling intervals reduce detection latency but increase read, parse, and potentially Kubernetes API load. Separate local file polling from API polling; the two carry different costs and permission needs.

If the application uses the watch API directly, handle disconnects and expired resource versions. Kubernetes notes that clients may need to re-list upon receiving `410 Gone`. Never treat a watch connection as a durable business event store. See [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/).

If every intermediate version must be processed without skipping, a ConfigMap holding current state plus post-event reads is not a sufficient work log. Use a proper persistent queue and acknowledgment mechanism instead of cranking up refresh frequency.

## 8. Observing `desired`, `observed`, and `applied` separately

A management endpoint contract might return non-sensitive state like:

```json
{
  "podName": "shipping-service-example",
  "podUid": "uid-of-this-pod",
  "targetEpoch": 102,
  "observedEpoch": 102,
  "appliedEpoch": 101,
  "applyState": "REJECTED",
  "lastFailureCode": "INVALID_POLICY"
}
```

This is an application-provided data model, not a built-in Spring Boot endpoint. Populate `targetEpoch` only when a trustworthy target source exists; if unknown, report unknown rather than copying `observedEpoch` into that field.

Meaning of the three numbers:

- `targetEpoch`: version requested by the release.
- `observedEpoch`: version the application most recently read; may not yet be validated.
- `appliedEpoch`: version of the snapshot currently serving after a successful apply.

When reporting `APPLIED`, take both version and timestamp from the same snapshot, as with `ActivePolicy` in the example. When reporting errors, log only appropriate error codes and controlled diagnostics. Never return Secrets, passwords, tokens, or the full `Environment` from this endpoint.

### Metrics to measure

| Metric or state | Purpose | Pitfall to avoid |
| --- | --- | --- |
| Time from source write to observed apply | Measure rollout latency | Do not claim observation time is the exact internal switch instant |
| Count of Pods not yet verified at target | Detect non-convergence | Never drop failing or unreachable Pods from the sample to make numbers look good |
| Apply counts by outcome | Separate success, rejection, duplicate, and error | Never attach raw config or secrets as labels |
| Time since last successful reconciliation | Detect stalled update loops | A success tick does not imply a new version if target is unknown |
| Error rates and business behavior | Catch syntactically valid configs with wrong impact | Never rely solely on `Running` status or HTTP 200 from refresh |

Latency histograms recording only completed runs miss stalled rollouts. Also track timeouts, pending counts, and rejections. Across multiple real rollouts, evaluate p95/p99 alongside success rate; three Pods in an illustrative scenario are not enough data to promise a statistical SLO.

Avoid unbounded metric labels per release code. Detailed codes belong in logs or rollout reports; keep metrics on bounded label dimensions.

## 9. Defining the Pod set that must converge

The Pod set is not static under autoscaling, restarts, rollouts, or Pod failures. Checking only the three Pod names captured at the start can miss a fourth Pod newly spawned with old configuration.

A rollout must define:

1. Which instances belong to the workload and changing business scope.
2. Which instances currently receive traffic or can be rotated into serving traffic.
3. How newly created Pods are added and terminated Pods are removed from tracking.
4. How terminating Pods with in-flight requests or tasks are handled.
5. Convergence criteria, timeout criteria, and mid-rollout target changes.

Correlate by UID rather than name alone. A vanished Pod must be marked terminated or replaced; if it remains in the serving path yet unobservable, its state is unknown, not succeeded.

### Readiness does not know the global desired version on its own

You can design a Pod to become ready only after loading a valid policy. You can also enforce a minimum epoch or specific release version, provided the Pod receives that requirement from a trustworthy source. If it reads only local file `101`, it cannot deduce on its own that `102` already exists on the control plane.

If every Pod loses readiness for not yet reaching the target, the service can suffer an outage. Decide explicitly per business capability: continue serving with the old valid version within an allowed window, restrict only operations needing the new version, or stop accepting traffic to protect correctness. Do not apply one blanket rule to every configuration type.

Check convergence separately from serving capacity. For instance, “two out of three Pods are updated” may preserve capacity, yet requests can still hit the third Pod. A majority threshold does not replace controlling traffic routing.

## 10. Choosing a strategy per business requirement

| Requirement | Design to consider | Limitation to accept or handle |
| --- | --- | --- |
| Display content may differ temporarily | Eventually consistent update, measuring latency and retrying | Temporary window of mixed versions |
| One request needs one consistent policy | Immutable snapshot at request start | Different requests may get different versions |
| Quotes must hold terms until checkout | Persist version and decision data on the quote | Requires verification, expiration, and version retention |
| Reduce mixed old/new occurrences | Versioned sources and Pod templates pointing to exact sources | Rolling deployments still have old/new Pods coexisting |
| Verify new group before serving traffic | Blue/green or canary with isolated sources | Route switches and open connections do not form global transactions |
| Switch at a specific business timestamp | Pre-stage, verify readiness, explicit activation rule | Clock skew, slow Pods, and in-flight requests still need handling |
| Every transaction must obey one strictly consistent decision | Shared decision point or domain consistency protocol | Coordination overhead, latency, and partition trade-offs |

### Versioned sources aid reproducibility, without erasing latency

A ConfigMap such as `shipping-policy-102` with preserved contents, referenced from the Pod template, makes it clear which payload new Pods must use. Editing a fixed-name ConfigMap does not trigger a rollout automatically; changing the Pod template does. See [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Even when every new Pod starts with the right configuration from the outset, old Pods may continue serving during replacement. Maintain request and multi-step workflow compatibility during this window.

### `activateAt` is not a perfect global clock

Attaching a future activation timestamp lets you pre-stage payloads and decouple propagation from cutover. Even so, you must prove the payload arrived at all needed instances, account for clock skew, and define rules for Pods that are not ready. An `activateAt` field does not automatically create consensus or abort requests mid-flight under the old policy.

### DiscoveryClient and LoadBalancer do not synchronize policy automatically

`DiscoveryClient` finds instances; Spring Cloud LoadBalancer picks call targets. Neither compares `appliedEpoch` by default to route strictly to Pods on matching versions.

To route by version, you need timely metadata updates, filters, and fallback rules when no compatible instance exists. Metadata propagation also has latency, so still validate at the business decision point. Sticky sessions can reduce users hopping across Pods, without guaranteeing that a Pod's configuration stayed unchanged across requests.

## 11. Hands-on lab: measuring latency and detecting non-convergence

### 11.1. Preparing the lab environment

Assume namespace `training-consistency` and a three-replica `shipping-service` application. Implement the app with the policy-reading adapter, snapshot store, reconciliation loop, and two inspection endpoints matching this contract:

- `/internal/config-status`: returns Pod UID, observed version, applied version, and non-sensitive update state.
- `/quotes/preview?totalVnd=550000`: returns the shipping fee result and the `epoch` used; this is a read-only preview creating no transaction.

These endpoint paths are illustrative patterns for the learner's application, not built-in endpoints provided by adding a starter. For apps using standard Spring Cloud refresh, you can swap the loading path while still exposing identifiers from the object actually serving traffic.

Use only non-sensitive configuration and an authorized lab environment. Keep replica counts steady during baseline measurements for clear interpretation; introduce Pod replacement and autoscaling scenarios afterward.

### 11.2. Supplying an epoch-tagged payload

Illustrative content for `shipping-policy-current.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shipping-policy-current
  namespace: training-consistency
data:
  policy.json: |
    {
      "epoch": 101,
      "version": "shipping-2026-11-a",
      "freeShippingThresholdVnd": 500000
    }
```

Mount the directory using a regular volume, e.g. this Pod template excerpt:

```yaml
spec:
  template:
    spec:
      containers:
        - name: shipping-service
          volumeMounts:
            - name: policy
              mountPath: /etc/shipping-policy
              readOnly: true
      volumes:
        - name: policy
          configMap:
            name: shipping-policy-current
            items:
              - key: policy.json
                path: policy.json
```

This excerpt is not a complete standalone Deployment. The application's adapter reads `/etc/shipping-policy/policy.json`. This file-delivery path does not require granting the application itself ConfigMap API read permissions; API-reading components and any Watcher need separate RBAC for their own roles.

If using Configuration Watcher in the lab, configure the watched sources, target application, and endpoint reachability properly. Do not merely slap a label onto a ConfigMap named differently from the app and assume the Watcher will reliably find every instance. Nor will the Watcher invoke the example's custom loop without explicit integration.

### 11.3. Collecting the instance list and targeting accurately

```powershell
kubectl -n training-consistency get pods -l app=shipping-service -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,DELETING:.metadata.deletionTimestamp'
kubectl -n training-consistency get deployment shipping-service
```

Select each specific Pod to inspect. In the first terminal, replace the placeholder with the observed Pod name and keep it running:

```powershell
$selectedPod = 'SELECTED_POD_NAME'
kubectl -n training-consistency port-forward pod/$selectedPod 18081:8080
```

In the second terminal:

```powershell
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18081/internal/config-status'
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18081/quotes/preview?totalVnd=550000'
```

Stop port-forward before reusing the same local port for another Pod. An automated observer can probe Pods in parallel over a controlled admin channel and correlate results by UID. Manual sequential checks add observation skew; note that limitation clearly.

Never send multiple requests through a Service and assume you checked enough replicas. Results must specify which Pod answered and which version computed the quote.

### 11.4. Updating and building a timeline table

1. Confirm all three Pods apply `101` and a `550000` VND order gets free shipping.
2. Edit the payload to epoch `102`, label `shipping-2026-11-b`, threshold `600000` VND.
3. Record the timestamp when the apply command succeeds:

```powershell
kubectl -n training-consistency apply -f ./shipping-policy-current.yaml
```

4. Monitor the input file, applied status, and quote preview per Pod UID. If the image includes `cat`, read only the designated non-sensitive policy file; never extend this to Secret files.
5. Wait until full convergence evidence is gathered or stop at a chosen lab deadline, such as `90s`. That is a test boundary, not a platform latency guarantee.

Recording table:

| Pod UID | When was file `102` visible? | When was `102` applied? | First time `102` observed | Result for `550000` VND | Final status |
| --- | --- | --- | --- | --- | --- |
| A | Record timestamp | Record app timestamp if available | Record observer timestamp | No free shipping per `102` | Converged/pending/error |
| B | Record timestamp | Record app timestamp if available | Record observer timestamp | No free shipping per `102` | Converged/pending/error |
| C | Record timestamp | Record app timestamp if available | Record observer timestamp | No free shipping per `102` | Converged/pending/error |

Never fill unmeasured timestamps by guessing. If you only have the first external observation, record it as `tVerify`, not `tApply`.

### 11.5. Creating controlled skew scenarios

Run each scenario separately in the lab and clearly document how it was simulated:

- Set a longer reconciliation interval on one instance to observe application-induced latency without mislabeling it kubelet latency.
- Trigger an early reload while input has not changed yet to verify pending status and subsequent reconciliation.
- Feed one adapter invalid data in a new version; verify the old snapshot stays active with an alert.
- Deliver two valid candidates in overlapping order; verify the older candidate does not overwrite the newer epoch inside the same process.
- Scale up an extra Pod after observation begins and verify it joins the tracked set.

Never break a node or alter shared kubelet settings just to induce latency for an exercise. Label any simulation driven by the application adapter accurately as a simulation, never as measurements of a production Kubernetes cluster.

## 12. Recovery and handling non-converging versions

### One Pod remains stale

Identify which layer stalled: input not received, not reloaded, overridden by another source, validation failed, or consuming object unchanged. When replacing the Pod, ensure the startup source or reference is already fixed; replacing a Pod while still pointing to bad inputs only repeats the error.

### Invalid new content

Retain the last valid snapshot if business requirements permit, report non-target status, and alert. Never alter `appliedEpoch` just to make reports match `targetEpoch`. If no valid version exists to serve, stop accepting operations requiring that policy.

### Reverting behavior while preserving version ordering

`PolicyStore` rejects older epochs, so rollback is not re-sending `101` after `102` has been applied. An approach honoring this contract is publishing epoch `103` carrying the old policy's threshold, with a new label indicating a recovery release.

```json
{
  "epoch": 103,
  "version": "shipping-rollback-2026-11-c",
  "freeShippingThresholdVnd": 500000
}
```

The recovery release must still be verified for convergence like any other release. Delayed tasks carrying `102` will not overwrite `103` in processes that have already applied it. If rolling back via versioned source references, explicitly align release identifiers and application epochs so they do not conflict with ordering checks.

### Access secrets and transition windows

Never declare secret rotation complete merely because files changed on every Pod. Verify that clients use the new credentials, in-flight requests/tasks were handled properly, and the target system accepts the new credentials.

If the issuer supports overlapping validity, keep old values active during a controlled transition window and revoke them only after sufficient evidence. If overlap is unsupported, design another workflow or accept a defined maintenance window. Observation payloads must contain only version codes and status—never secret values or hashes usable to probe secrets.

## 13. Completion criteria for an update rollout

A rollout requires all of the following evidence:

- Source and release target are clearly identified, without unexpected overrides.
- Applied version is measured from the serving object, not merely from the API or file.
- The Pod set is correlated by UID, accounting for membership changes during observation.
- Unreachable, rejected, or timed-out instances are reported explicitly.
- Business behavior and boundaries for in-flight requests have been verified.
- A recovery path exists with valid versions, snapshots, and credentials.

For systems tolerating convergence latency, the goal is measurable operational bounds, mismatch detection, and recoverability. For business domains requiring stronger consistency, build versions and decision points into the domain design; speeding up a Watcher or shortening polling intervals will not provide that guarantee by itself.
