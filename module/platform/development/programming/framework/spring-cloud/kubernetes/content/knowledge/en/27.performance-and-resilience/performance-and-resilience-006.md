# Preventing Many Pods from Reloading Configuration or Retrying Requests Together

In the **Performance and Resilience** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson addresses the phenomenon where many application replicas react simultaneously to a single signal: reloading new configuration, rebuilding resources, or retrying a failed request together. That behavior is often called a *thundering herd*: each individual action looks reasonable, yet aggregate load at a single moment can destabilize the system.

The goal is coordinating ConfigMap, Secret, Configuration Watcher, DiscoveryClient, and Spring Cloud LoadBalancer so configuration changes and failure recovery stay within cluster capacity. After this lesson, you can:

- Distinguish flat delays, debouncing, jitter, and concurrency limits.
- Choose in-place refresh or rolling updates by configuration type.
- Design handling for duplicate configuration events, coalescing rapid changes, and retaining the last known good configuration.
- Set retry limits, timeouts, and safety conditions per operation.
- Observe configuration application, Pod health, and amplified load sent to downstream services.

Timing values and counts in this lesson are illustrative figures for a lab exercise and must be calibrated by measurement. Sections explicitly marked **pseudocode** or **custom design** are not automatic features of Spring Cloud Kubernetes.

## 1. From a Small Change to an Overload Spike

Suppose `order-service` runs 30 Pods. A single refresh causes each Pod to reinitialize a client, warm 200 cache entries, and open 8 new connections.

If every Pod starts at once, the generated volume can be:

```text
Reads to warm cache: 30 × 200 = 6,000
Connection openings: 30 ×   8 =   240
```

Even if a ConfigMap changes only one value, initialization side effects can hit databases, other services, and authentication systems. If a dependent service begins timing out and every Pod retries after exactly one second, a second wave of load hits just as it tries to recover.

```mermaid
sequenceDiagram
    participant C as ConfigMap
    participant W as Watcher
    participant P as Multiple application Pods
    participant D as Dependent service
    C->>W: Change occurs
    W->>P: Refresh notification
    P->>D: Simultaneously open connections and warm caches
    D-->>P: Slow or timeout
    P->>D: Simultaneously retry
    Note over P,D: Load continues amplifying
```

Two load paths must be separated to handle properly:

| Load path | Triggering event | Resources prone to overload | Primary measures |
|---|---|---|---|
| Configuration reload | ConfigMap/Secret change, refresh notification | CPU, connection pools, Kubernetes API, caches, dependent services | Scope filtering, event coalescing, staggered scheduling, bounding heavy work |
| Request retries | Timeout, disconnect, transient error | Threads, queues, connections, target services | Deadlines, backoff with jitter, retry budgets, concurrency control |

Staggering resolves time alignment. Quotas resolve total volume. Large systems usually need both.

## 2. Understand How Configuration Travels from Source to Application

Before adding delays, trace the actual configuration read path:

| Usage mode | When source changes | What the application must do |
|---|---|---|
| ConfigMap injected into env vars | Running process env vars stay unchanged | Create new Pods to pick up new values |
| ConfigMap mounted as normal volume | Files update via Kubernetes sync mechanism | Re-read and apply values per application mechanism |
| ConfigMap mounted via `subPath` | That mount does not receive automatic ConfigMap updates | Change mount setup or replace Pods |
| Application reads via Kubernetes API | Can fetch source state via client | Decide when to read and when to swap active config |

Properties of environment variables, volumes, and `subPath` are described in the [Kubernetes ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/). For Secrets as well, verify exact consumption paths and check the corresponding documentation; do not assume all loading paths update at the same time.

Configuration Watcher supports notifications via HTTP to the refresh endpoint or via Spring Cloud Bus. For volume-read config, `SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY` lets you wait before emitting events. See [Configuration Watcher documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

The example below is a **snippet added to the Watcher container**, not the application container:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "10000"
```

Ten seconds here is a shared wait chosen for the example. It does not generate a separate staggered schedule per Pod, does not guarantee volumes have synced everywhere, and sets no cap on concurrent refreshes. Those are consequences to account for when designing load-spreading around notifications.

Similarly, `@RefreshScope` is not a cross-Pod coordination mechanism. Nor should you assume every bean, connection pool, and client reconfigures safely just because the refresh endpoint was called. Identify specifically which components read values at startup, which can swap in place, and what side effects occur during reconstruction.

## 3. Choose In-Place Refresh or Rolling Update

### 3.1. In-Place Refresh for Small, Safely Swappable Changes

Consider in-place refresh for a business threshold, a sampling rate, or a small rule set if the application supports safe application. The desired workflow is:

1. Read a consistent configuration snapshot.
2. Validate syntax, data types, and business constraints.
3. Prepare new resources within bounded time and concurrency.
4. Publish the new snapshot via an atomic reference swap or equivalent mechanism.
5. Reclaim old resources once in-flight requests using them finish per drain policy.

If preparation fails, retain the last known good snapshot and record an error. For security config requiring immediate revocation, such as leaked credentials, define a separate policy: do not extend old secret usage indefinitely just to preserve traffic.

### 3.2. Rolling Update for Changes Affecting Resource Lifecycles

Changes to connection pool structure, startup flags, or libraries that do not support live reconfiguration are usually safer to control via new Pods. One approach is creating versioned ConfigMaps and updating the reference in the Pod template.

The example below is an **excerpt of a Deployment that already has selector, image, resources, and probes**:

```yaml
spec:
  replicas: 6
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    spec:
      containers:
        - name: order-service
          envFrom:
            - configMapRef:
                name: order-config-r42
```

Changing `order-config-r41` to `order-config-r42` mutates the Pod template and triggers a rollout. Editing only the contents of a ConfigMap while leaving the Pod template unchanged does not trigger a Deployment rollout on its own.

`maxSurge: 1` and `maxUnavailable: 0` pace Pod replacement under rollout rules, assuming the cluster has sufficient capacity. `minReadySeconds` requires a Pod to remain ready for an interval before counting as available. These limits are not a cluster-wide semaphore for all warm-up work, and terminating Pods may still hold resources while draining. See [Deployment documentation](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

If old configuration must stay intact for reproducible rollbacks, version ConfigMaps and consider immutability. Do not delete an older version while workloads still reference it.

PodDisruptionBudget governs voluntary evictions within its scope; do not use it to replace Deployment's `maxUnavailable`/`maxSurge` or to queue in-place refreshes. See [PodDisruptionBudget guide](https://kubernetes.io/docs/tasks/run-application/configure-pdb/).

### 3.3. Accept Overlap Between Two Versions

Both staggered refreshes and rolling updates create a period where old and new Pods serve concurrently. Configuration must be compatible during that window.

For instance, when rotating token signing keys, you may need to distribute the new verification key first, switch the active signing key later, and revoke the old key only after the transition window. If business rules require every request to switch to the same rule at a single boundary, design protocol versioning or appropriate traffic shifting; jitter alone does not produce a cluster-wide atomic cutover.

## 4. Coordinating Configuration Reloads Without Causing Event Storms

### 4.1. Four Mechanisms with Distinct Roles

| Mechanism | Example | Effect | Limitation |
|---|---|---|---|
| Shared delay | Wait 10 seconds after detecting change | Gives config propagation paths time to converge | Pods may still start simultaneously |
| Debounce | Coalesce nearby changes within a 2-second window | Reduces repeated work during a burst of edits | Continuous events can delay work indefinitely |
| Jitter | Each Pod waits a different interval within a 20-second window | Spreads start times | Does not enforce a hard cap on concurrent tasks |
| Concurrency limit | Only 2 Pods warm caches at once | Protects a finite-capacity resource | Requires cross-Pod coordination if the limit is cluster-wide |

With debouncing, add a maximum wait cap. For example, coalesce changes for 2 seconds but process at least once after at most 10 seconds from the first pending event. This is a custom design rule, not a built-in Watcher property set.

### 4.2. Filter Events Before Scheduling

A watch event does not mean the application needs to rebuild all resources. A custom system should:

- Restrict namespaces and config sources each application actually consumes.
- Inspect only keys relevant to components that need live updates.
- Ignore metadata updates when effective payload has not changed.
- Coalesce multiple notifications targeting the same state.
- Avoid simultaneously triggering multiple refresh paths for the same source.

For example, if you chose a notification path from Watcher, verify whether custom polling, file watchers, and Bus events are also triggering refreshes. Route all signals into a single coordination point if multiple delivery paths must coexist.

Use `resourceVersion` as a change-tracking token per Kubernetes API conventions; do not convert it to a number and compare magnitudes to determine a newer business version. An independent option is adding a business revision inside the payload, or computing a fingerprint from a snapshot with canonical key ordering and value types. A fingerprint alone tells whether content differs, not ordering of newer vs. older.

For Secrets, expose only an observability-safe revision identifier. Never log payloads or direct hashes of low-entropy secrets; such hashes can still aid brute-force guessing. Keep comparison markers inside protected scopes with appropriate policies.

### 4.3. Stagger Schedules Differently Per Pod

With a custom coordinator, you can compute a deterministic delay:

```text
spreadDelay = stableHash(podUid, configRevision) modulo spreadWindow
startAfter  = sourceWait + spreadDelay
```

`podUid` comes from the Downward API; `configRevision` represents the target snapshot. The hash function must use a stable representation and non-negative output. The same Pod and revision yield the same delay; different Pods usually get different delays. Hashing only the revision without Pod identity gives every Pod the same schedule again.

This is probabilistic spreading. If 30 Pods spread over a 20-second window, the average is roughly 1.5 starts per second; any particular second can still see more. If one warm-up takes 4 seconds on average, expected concurrency is approximately:

```text
Concurrent warm-ups ≈ (30 / 20) × 4 = 6
```

If the target service only tolerates two warm-ups at once, a 20-second window does not meet the constraint. You can widen the window, reduce warm-up volume, switch to controlled lazy loading, or add cluster-wide quota coordination. Jitter does not replace capacity math.

### 4.4. Single-Flight and Bounded Queue Inside One Pod

*Single-flight* here means only one config-apply task executes at a time inside a Pod. Additional notifications arriving while that task runs are coalesced instead of spawning parallel tasks.

**Pseudocode for a custom coordinator:**

```text
on source change notification:
    mark source re-read needed
    if a task is running or already scheduled:
        just update pending state
    else:
        schedule with debounce and jitter

when schedule fires:
    acquire Pod processing lock
    read latest consistent snapshot from selected source
    if volume path does not yet have desired revision:
        schedule bounded recheck with jitter
        do not mark revision as applied
    if payload matches active snapshot:
        record skipped
    else:
        validate snapshot
        prepare resources with timeout and limits
        if succeeded:
            swap active snapshot
            record applied revision
            drain old resources
        if failed:
            retain last known good state per policy
            record error, avoid infinite retries
    release processing lock in finally
    if newer changes arrived during execution:
        schedule one follow-up run
```

Checks, marking, and scheduling must be synchronized so events are not lost. Avoid holding locks during network calls. A scheduled run must also re-check the current target state at execution time, since a newer revision may have appeared while waiting.

Do not enqueue a separate queue item for every watch event. For declarative state configuration, a single "need to read latest state" flag is usually sufficient; add staggered periodic convergence checks if recovery from missed notifications is needed. If every revision represents an imperative command that must execute, that is a business event stream requiring its own storage, ordering, and acknowledgment mechanisms.

### 4.5. Integrating the Design into Spring at the Right Layer

If HTTP traffic still calls `/actuator/refresh` directly, a listener running after refresh completes cannot delay that refresh itself. Likewise, receiving `EnvironmentChangeEvent` and then sleeping does not turn the default refresh path into a jittered queue.

To apply the coordinator above, integrate explicitly ahead of the config mutation action: customize the notifier, use an authenticated internal endpoint receiving coordination requests, or guard heavy resource reconstruction in application code. Avoid alternate direct paths bypassing the coordinator. This is additional development work; simply copying the `refreshDelay` snippet above does not create this pipeline.

If you need a hard cap on refreshing Pods, use a batched orchestrator or distributed permits with timeouts, expiration, and reclamation when a Pod dies. An in-JVM `Semaphore` limits only one Pod. Leader election can reduce active notification emitters, yet picking a single leader does not update configuration inside all application Pods automatically. Each Pod with local state must still converge.

## 5. Preventing Simultaneous Retries from Overloading Target Services

### 5.1. Pick Exactly One Retry Owner per Hop

A request may traverse a gateway, application, HTTP client, Spring Cloud LoadBalancer, and proxy. If three layers each allow up to three attempts, worst-case calls reaching the final service become:

```text
3 × 3 × 3 = 27 attempts for one original request
```

Check both dependency defaults and infrastructure defaults. Assign one layer to own retries for each hop; remaining layers propagate results or adhere to an agreed budget.

To let the Reactor layer in the next example own retries, you can disable Spring Cloud LoadBalancer retries:

```yaml
spring:
  cloud:
    loadbalancer:
      retry:
        enabled: false
```

This property controls LoadBalancer retries; it does not disable retries in gateways, SDKs, proxies, or business code. See [Spring Cloud LoadBalancer documentation](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

Load balancing distributes target destinations. Jitter distributes send times. Retrying onto a different Pod helps when one instance is unhealthy, yet creates no extra capacity when all instances share an overloaded database. Ensure each attempt selects a target via the proper discovery/load-balancing path instead of pinning a failed Pod address.

### 5.2. Retry Only When Both Error and Operation Are Appropriate

| Situation | Handling |
|---|---|
| Truly read-only GET, transient failure | May retry boundedly if deadline and budget remain |
| HTTP 400, 401, 403, or validation error | Fix payload, permissions, or config; immediate retries rarely help |
| HTTP 429 or 503 with `Retry-After` | Respect server wait guidance; abort if exceeding deadline |
| Timeout during order creation or payment | Outcome may be unknown; require idempotency or state query |
| Deadline expired, canceled, or retry budget exhausted | Stop, return error, or apply business-valid fallback |

`Retry-After` can be seconds or an HTTP-date timestamp. When adding jitter, never send earlier than the time requested by the server. Never clamp wait down to the deadline and still send one more attempt; if time is insufficient, skip that attempt.

An idempotency key must stay unchanged across all retries of the same operation and across target Pod changes. The server needs durable deduplication storage, binding the key to caller identity and request payload, with tight concurrency control so side effects never run twice. Merely adding an HTTP header or storing keys in a single Pod's memory does not provide that guarantee.

### 5.3. Exponential Backoff with Jitter

An illustrative *full jitter* policy for retry attempt `k`, starting at `k = 1`:

```text
cap(k)   = min(maxBackoff, baseBackoff × 2^(k - 1))
delay(k) = randomUniform(0, cap(k))
```

Suppose `baseBackoff = 100 ms`, `maxBackoff = 1,000 ms`: windows for the first three retries are 0–100 ms, 0–200 ms, and 0–400 ms, respectively. Two Pods failing together usually pick different retry times.

Do not share the same fixed seed across all Pods. For per-request retries, sample randomly per attempt; for periodic tasks or revision-based refreshes, Pod-stable offsets are helpful for reproducible operational schedules.

Backoff reduces retry rate; jitter reduces time alignment. You still must bound attempt counts and extra load, because a thousand Pods each doing bounded retries can still exceed target service capacity. Principles of timeouts, retries, and jitter are covered in [Amazon Builders’ Library](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

### 5.4. Overall Deadline Matters as Much as Per-Attempt Timeout

A request with total time budget `D` must account for:

```text
D ≥ target selection and resource wait time
    + sum of attempt durations
    + sum of backoff waits
    + processing and response time
```

For example: up to three attempts at 450 ms each plus two nominal waits of 100 ms and 200 ms already consume 1,650 ms. With an 1,800 ms deadline, very little margin remains, especially when jitter lengthens a wait or a fresh TLS handshake is needed. The overall deadline must be able to terminate the chain before all attempts are spent.

Clearly distinguish `maxAttempts = 3` from `maxRetries = 3`: the latter typically means three additional attempts after the initial call. Read the exact convention of the library in use.

Also cap queued or in-flight requests, connection pools, and queues. Never block processing threads with `Thread.sleep` inside reactive event loops to implement backoff. With circuit breakers, also limit probe counts in half-open state so all Pods do not probe recovery together.

## 6. Bounded Retry Example with WebClient and Reactor

The example below calls a read-only GET API. The passed-in `WebClient` already has its base URL and target selection mechanism configured. If using Spring Cloud LoadBalancer, build it from a `@LoadBalanced` `WebClient.Builder` and service ID; if using Kubernetes Service DNS, use a plain client per the chosen architecture. Do not assume a service ID URL gets discovery automatically when the client is not configured for it.

The snippet focuses on retries, requiring WebFlux/Reactor and Java supporting pattern matching for `instanceof`:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class InventoryClient {
    private final WebClient client;

    public InventoryClient(WebClient client) {
        this.client = client;
    }

    public Mono<String> readStock(String sku) {
        return Mono.defer(() -> client.get()
                    .uri("/stocks/{sku}", sku)
                    .retrieve()
                    .bodyToMono(String.class))
                .timeout(Duration.ofMillis(450))
                .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                        .maxBackoff(Duration.ofMillis(400))
                        .jitter(0.5)
                        .filter(InventoryClient::isRetryable))
                .timeout(Duration.ofMillis(1800));
    }

    private static boolean isRetryable(Throwable failure) {
        if (failure instanceof TimeoutException) {
            return true;
        }
        if (failure instanceof WebClientResponseException response) {
            // Sample policy does not auto-retry when the server asks to wait.
            if (response.getHeaders().containsKey("Retry-After")) {
                return false;
            }
            int status = response.getStatusCode().value();
            return status == 502 || status == 503 || status == 504;
        }
        return false;
    }
}
```

How to read this policy:

- `Retry.backoff(2, ...)` allows at most two retries, three total attempts.
- The 450 ms timeout sits before `retryWhen`, so it applies fresh to each subscription attempt.
- The 1,800 ms timeout wraps the retry operator, so it covers both backoff waits and attempts.
- `.jitter(0.5)` uses Reactor's jitter calculation, which is not identical to the full jitter formula in the earlier section.
- The filter is intentionally narrow: it does not auto-retry 429, auth errors, decode errors, or all connection errors. Responses carrying `Retry-After` surface the error for the policy-owning layer to handle per contract.

Semantics of backoff, retry counts, and jitter are documented in [Reactor's `RetryBackoffSpec` API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/RetryBackoffSpec.html). Connection timeouts, pools, and concurrency limits must be configured separately on the HTTP connector or surrounding resilience layer; the snippet above is not a complete production client.

Client timeouts and subscription cancellation do not prove the server never executed the operation. Do not apply this example directly to payment POSTs. Also inspect traces to confirm every retry actually passes through the intended instance selection path without another layer retrying silently.

## 7. Setting a Load Budget Across All Replicas

Capping at two retries per request only caps individual requests. You can also add a retry budget, for example: over a 10-second window, total extra attempts must not exceed 10% of valid initial calls, with a defined small burst allowance.

```text
A = total attempts sent to target service
O = initial call count
R = extra retry attempts = A - O

Retry ratio          = R / O
Amplification factor = A / O
```

When `O = 0`, do not divide; report a no-sample state instead. When a new window starts, define initial token grants and low-traffic handling. If tokens run out, stop early per policy even if the request has not exhausted its max retries.

For example, with 1,000 initial calls in the window, the budget permits at most about 100 extra attempts. During a widespread outage, not every request receives two retries.

A token bucket inside each Pod creates only a local limit. If each Pod allows 20 retries/second and there are 30 Pods, total rate can reach 600 retries/second; when HPA scales to 60 Pods, that limit can climb to 1,200. A service-wide cap requires splitting budgets by replica count with proper update rules, central token issuance, or enforcement at the target service/gateway.

Similarly, capping at 10 concurrent calls per Pod does not mean only 10 across the cluster. Budget based on actual downstream resource capacity, including post-refresh warm-ups, periodic jobs, and user traffic.

## 8. Readiness, Liveness, and RBAC in This Design

### 8.1. Use Health Signals for Their Intended Purpose

If the old snapshot remains valid and serves safely while preparing a new snapshot, you can keep the Pod Ready to minimize traffic churn. If current configuration no longer allows safe serving, reflect that state and provide an appropriate rollout path.

Avoid designs where every Pod turns NotReady simultaneously just upon receiving a refresh notification. When all endpoints drop out of service together, upstream retries can worsen the outage. For direct Pod calls via DiscoveryClient/LoadBalancer, also confirm that instance providers and caches reflect readiness as intended.

Never tie liveness to a dependent service just because it is slow. Mass restarts wipe caches, rebuild pools, and generate another load wave. Startup and readiness probes should reflect the designed initialization/warm-up process, with timeouts and thresholds grounded in measurements.

### 8.2. Restrict Permissions and Refresh Control Paths

The watching component's ServiceAccount should only have read/watch permissions for required resource types in the chosen scope; determine discovery permissions by actual client and enabled features. Secret read permissions must be granted separately only when needed, not added to every Pod out of habit.

Labels select processing sources, but do not create RBAC boundaries. Namespace `list`/`watch` permission on Secrets can expose objects beyond the labels an application cares about. Design namespaces and access permissions to satisfy the required isolation level.

Refresh endpoints and custom coordinator endpoints are internal control planes capable of triggering heavy load. Protect them with authentication, authorization, network controls, and appropriate rate limits. Never put Secret data into debug logs, events, or diagnostic endpoints.

## 9. Controlled Practice

Practice in a test namespace. Prepare an application service with multiple replicas, a dependent service capable of simulating latency/errors, and a configuration source containing only non-sensitive data. Keep baseline traffic constant across measurement runs.

### 9.1. Measure the Baseline

Run 6 application Pods and have each Pod emit an event when starting/finishing configuration application. Record business revision, Pod identifier, and outcome; avoid logging sensitive configuration values.

Measure concurrent warm-up tasks, new connections per second, dependent service p95/p99 latency, and initial vs. retry call counts. Synchronize clocks or use a tracing system to compare across Pods.

### 9.2. Change Configuration in a Short Sequence

Modify a non-sensitive value three times consecutively in the watched source. Compare two designs:

| Run | Handling | What to verify |
|---|---|---|
| A | Direct refresh via existing notification path | How many resource rebuilds occur; degree of time alignment |
| B | Custom coordinator with debounce, jitter, and single-flight | How many events coalesce; time spread; final revision converged |

Do not set a criterion like "each Pod sees exactly one event." Distributed systems can deliver duplicate notifications. Criteria should be: no redundant heavy rebuilds when snapshot is unchanged, no overlapping tasks inside the same Pod, and all Pods eventually serve with the valid target state.

Next, test an invalid snapshot. Observe that Pods report errors clearly, do not mark that revision as applied, and follow the policy of retaining the previous good config. Restore valid config to verify the recovery path.

### 9.3. Simulate Dependent Service Failures

Have the target service return 503 without `Retry-After` or raise latency above 450 ms briefly. Compare fixed-delay retries against jittered backoff with the same max attempts and overall deadline.

Collect retry timing histograms at fine enough resolution, such as 100 ms if telemetry allows. One-minute averages can completely hide brief load spikes. Confirm retry chains stop at or before the overall deadline and actual retry counts obey the configured policy.

Separately test a response carrying `Retry-After`; the sample policy in Section 6 must stop automatic retries for that response. If implementing header-based waiting, also test the case where wait time exceeds the deadline.

### 9.4. Verify Quota Scope and Duplicate Events

- Scale replicas from 6 to 12 to see if local limits cause cluster-wide load to scale up proportionally.
- Send duplicate notifications for the same state and confirm heavy tasks are skipped when there is no effective change.
- Change configuration while a task is running and verify the latest state is not lost.
- Terminate a Pod mid-processing; remaining Pods keep serving and any distributed permits, if used, must be reclaimed as designed.

These are practice steps for the learner; they do not imply the system already includes a built-in coordinator, retry budget, or load generator.

## 10. Observing to Detect Incidents Early

The metrics below are **suggested names for custom instrumentation**, not default metrics always provided by Spring Cloud Kubernetes:

| Suggested metric | Question to answer |
|---|---|
| `app_config_events_total` | How many source change notifications arrived? |
| `app_config_apply_total{result}` | How many applies succeeded, failed, or were skipped? |
| `app_config_apply_duration_seconds` | How long did loading/preparing config take? |
| `app_config_apply_inflight` | How many tasks are running per Pod and service-wide? |
| `app_outbound_attempts_total{kind,outcome}` | How many initial calls, retries, and errors occurred? |
| `app_retry_budget_rejected_total` | How many retries were rejected due to budget exhaustion? |

Use labels with bounded value sets such as dependency name, attempt kind, and outcome. Put detailed revisions in controlled logs/traces or internal status endpoints; avoid putting individual revisions, idempotency keys, or request IDs into metric labels because time-series cardinality can grow unbounded.

Useful alerts combine signals: unusual rise in apply rate, pool saturation, rising retry ratio, degrading p99, and dropping Ready Pod count. Configuration changes should carry correlation IDs to align with those signals.

During an active incident, prioritize reducing load sources: pause the config change stream, cut retries, shrink warm-up volume, or roll back config versions per procedure. Simply raising timeouts or retry counts can grow backlog further.

## 11. Choose the Amount of Spring Cloud Kubernetes Features Actually Needed

| Deployment need | Option to evaluate |
|---|---|
| Config only needs to change on releases | Versioned ConfigMaps/Secrets and rolling updates; Watcher may be unnecessary |
| Some values need in-place updates | Narrowly scoped refresh, validation, and observable convergence |
| Client-side metadata discovery and instance selection | DiscoveryClient with Spring Cloud LoadBalancer, plus explicit cache/readiness policies |
| Kubernetes Services and DNS already cover routing | Consider using that path to reduce components and API permissions to manage |
| Many Pod warm-ups exceed target service capacity | Add load limits and appropriate coordination; enabling another watcher alone will not solve it |

A sound design must answer: how much work each change triggers, who can trigger it, how long it runs, how many Pods run concurrently, and how the application serves if application fails. When these bounds are explicit, many Pods can converge on new configuration and recover from failures while keeping load within measured system capacity.
