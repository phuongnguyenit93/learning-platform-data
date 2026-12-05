# Handling Rapid Consecutive Changes and Avoiding Excessive Refreshes

## Lesson objectives

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, receiving a notification that a ConfigMap or Secret changed is only the first step. When multiple changes arrive close together, triggering a refresh for every single event can cause the application to repeatedly reload sources, invalidate beans, and recreate resources.

After this lesson, you will be able to:

- Distinguish delay, debounce, rate limiting, change coalescing, and skipping unchanged configuration.
- Design sequential processing while still preserving changes that arrive during an active refresh.
- Distinguish received events, desired configuration, and actually applied configuration.
- Handle errors, retries, and multiple replicas without creating cascading refresh storms.
- Identify what Configuration Watcher provides and what you must integrate yourself.

The operational goal is **converging to the valid desired configuration with only the necessary number of applications**, while controlling impact on in-flight requests.

## 1. Why can one configuration edit trigger multiple refreshes?

Suppose the `orders` service experiences three rapid edits:

| Illustrative timestamp | Change |
|---|---|
| 0 ms | Increase payment timeout |
| 400 ms | Adjust retry count |
| 900 ms | Tune timeout again after verification |
| Later | A notification sender retries after not receiving a response |

If each notification immediately triggers a refresh across six Pods, three edits can easily produce 18 refresh executions. Redelivered notifications or two independent trigger paths can drive the call count even higher.

Common causes:

- Operators edit individual keys one by one instead of publishing a complete configuration bundle.
- Pipelines update multiple related ConfigMaps/Secrets in separate steps.
- Multiple components issue refreshes simultaneously: watcher, pipeline, and manual admin calls.
- A request timeout causes the sender to retry even though the receiver may have already processed it.
- Multiple watcher replicas act concurrently without proper coordination.
- Resources update metadata, resync, or get re-observed even when business data did not change.

You do not need to assume Kubernetes watches always send duplicates or reorder events. The point is that the end-to-end processing pipeline has multiple steps and should not rely on the assumption that each edit produces exactly one apply.

In Spring Cloud, refresh can affect configuration binding and bean lifecycles in refresh scope. Bean recreation may occur lazily on subsequent usage, so the cost is not limited to the HTTP response time of the endpoint. See [Spring Cloud Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

## 2. An event is a signal to re-check state

An event says “the source may have changed.” It is not necessarily a business command that must execute independently.

For example:

```text
Currently active configuration: A

Rapidly published versions: B -> C -> D

State-convergence policy:
  re-read desired state and apply D if D is valid
```

Skipping B and C may be appropriate when they are just intermediate timeout values. However, if each step is a mandatory action—such as triggering a payment workflow or a migration—do not use a ConfigMap and expect an event-coalescing algorithm to execute every step faithfully. Those actions require workflows or messages with dedicated semantics.

Thinking in terms of desired state aligns with Kubernetes' reconciliation loop model: observe, compare, and bring current state toward desired state. See [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/).

Track at least three pieces of state:

| State | Meaning |
|---|---|
| `observed` | Signal received or source observed |
| `desired` | Configuration set currently desired to apply |
| `applied` | Configuration set already applied and verified against app criteria |

Receiving an event must not be treated as a successful apply. An HTTP 200 from sending refresh also does not prove every client inside the application is already operating on the new version.

## 3. Distinguishing refresh-throttling mechanisms

| Mechanism | How it works | Main limitation |
|---|---|---|
| Delay | Waits an interval before processing each signal | Can still execute every single signal |
| Trailing-edge debounce | Waits until the source stays quiet for an interval before processing | Continuous edits can starve execution indefinitely |
| Rate limiting | Blocks executions occurring too close together | Must retain pending work that still needs to run |
| Coalescing | Multiple signals collapse into one read of the latest state | Must define the coalescing scope accurately |
| No-op skipping | Skips applying if effective configuration matches active configuration | Must compare true effective data |
| Single-flight execution | Never runs two refreshes concurrently in the same scope | Still must capture signals arriving mid-run |

These mechanisms complement one another. Merely locking so two refreshes cannot run concurrently can still build a long queue of redundant sequential refreshes.

### Example with a 1.5-second wait

Events arrive at `0`, `0.4`, and `0.9` seconds:

- A 1.5-second per-event delay can schedule three tasks at `1.5`, `1.9`, and `2.4` seconds.
- Trailing-edge debounce is expected to produce one processing pass at `2.4` seconds, assuming no further edits arrive.
- A limit of one pass every 5 seconds must retain pending state; never simply drop the final event because it arrived too early.

This is an algorithmic illustration, not a guarantee of scheduler timing or a built-in Spring default configuration.

## 4. Configuration Watcher does not replace every orchestration mechanism

Configuration Watcher can monitor selected ConfigMaps/Secrets and send refresh notifications via HTTP or Spring Cloud Bus. Over HTTP, note that it targets discovered instances rather than a single load-balanced address.

The documentation provides a delay property:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "10000"
```

The value here is in milliseconds and is purely an example. One major purpose is waiting for mounted data to be updated by kubelet before the application re-reads it. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Do not infer from this property that the library guarantees:

- Coalescing all closely spaced events into a single refresh.
- Rate-limiting refreshes within a time window.
- Canceling older tasks when new events arrive.
- Comparing effective configuration before invalidating beans.
- Verifying that all Pods applied the same version.

The following sections present a **supplementary orchestrator design**. Names such as `quietPeriod` and `minInterval` are parameters of the illustrative design, not built-in Spring Cloud Kubernetes properties.

If using Configuration Watcher out of the box, first reduce churn at the source, select only the resources that truly need watching, and measure real refresh counts. Build an additional orchestrator only when operational needs justify it.

## 5. Reducing churn right at the publishing source

Before adding timers and queues, cut down unnecessary writes:

1. Prepare the complete new configuration bundle in the pipeline or admin tool.
2. Validate syntax, types, bounds, and cross-field relationships.
3. Publish a complete dataset in a single resource update whenever possible.
4. Do not repeatedly rewrite identical data just to bump a timestamp.
5. Separate refreshable configuration from metadata and unrelated settings.

Example of a non-sensitive ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: shop
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: orders
data:
  app.release-id: "runtime-r7"
  app.checkout.timeout: "2500ms"
  app.checkout.max-attempts: "2"
```

Source-selection labels and app-mapping annotations are described in [Monitoring ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#monitoring-configmaps-and-secrets).

A single ConfigMap write does not form a transaction with another Secret or with a backend. If two sources must move together, define a version contract, release manifest, or completeness check prior to applying.

Avoid stuffing secrets into ConfigMaps just to pack all data into one object.

## 6. Choosing the right key for coalescing work

The coalescing key should reflect the configuration scope affecting the application:

```text
Centralized orchestration scope:
  cluster + namespace + application + profile/source set

Local execution scope:
  configuration scope + instance identifier
```

If both `orders-runtime` and a Secret affect a single refresh of `orders`, keying only by resource name can still trigger two back-to-back refreshes. Conversely, collapsing all applications onto a single cluster-wide key lets changes in service A delay service B.

Minimum per-key states:

| State | Role |
|---|---|
| Pending change flag | Tracks whether sources must be re-read after the current pass finishes |
| First/last timestamp of waiting batch | Computes debounce and maximum coalesce wait |
| Internal signal sequence number | Detects changes arriving during execution |
| Running flag | Ensures at most one active execution in that scope |
| Last start timestamp | Enforces rate limiting |
| Last successfully applied snapshot | Enables skipping unchanged effective configuration |
| Next retry timestamp and error budget | Prevents rapid retry storms |

The internal sequence number serves orchestrator synchronization only. It is not Kubernetes' `metadata.generation` or `resourceVersion`.

Accept only keys within the allowed scope and evict expired state. Never create unbounded queues keyed by arbitrary names supplied by incoming requests.

## 7. Debounce must preserve the final change

### 7.1. Illustrative parameters

Suppose a custom orchestrator uses:

```yaml
# Illustrative design configuration of a custom orchestrator only.
quietPeriod: 1500ms
maxCoalesceWait: 10s
minIntervalBetweenStarts: 5s
maxConcurrentPerKey: 1
```

Meaning:

- `quietPeriod`: how long to wait for the source to stay quiet before starting.
- `maxCoalesceWait`: cap on how long execution can be pushed back purely by coalescing incoming signals.
- `minIntervalBetweenStarts`: minimum interval between two processing starts for the same key.
- `maxConcurrentPerKey`: at most one execution running at a time.

An eligible execution timestamp can be computed as:

```text
coalesceDue = min(lastSignalAt + quietPeriod,
                  firstPendingSignalAt + maxCoalesceWait)

eligibleAt = max(coalesceDue,
                 lastStartAt + minIntervalBetweenStarts,
                 retryNotBefore)
```

`maxCoalesceWait` only prevents unbounded starvation from trailing debounce. It is not a completion deadline when a prior pass is still running, the source is not ready, retries are backing off, or rate limits disallow starting.

Use a monotonic clock to measure intervals within a process, avoiding skew if the system wall clock adjusts.

### 7.2. Illustrative timeline

Assuming the scheduler fires on time, sources are readable, and no prior constraints remain:

| Time | Event | Expected state |
|---|---|---|
| 0.0 s | B arrives | Mark pending |
| 0.4 s | C arrives | Push back processing time via debounce |
| 0.9 s | D arrives | Scheduled to start at 2.4 s |
| 2.4 s | Pass 1 starts | Read current source state |
| 2.7 s | E arrives while Pass 1 is running | Keep pending flag set; do not overlap |
| 3.2 s | Pass 1 ends | Work still remains to re-check |
| 7.4 s onward | Pass 2 meets min start interval | Re-read source, apply E if different from active version |

If Pass 1 already read and applied E successfully, Pass 2 can exit at the comparison step without executing a heavy refresh. Running an extra reconciliation check does not imply recreating beans an extra time.

### 7.3. Never drop a signal merely because a run is active

An incorrect pattern:

```text
if refresh is in progress:
    drop the new event
```

Suppose the running pass already read D, and then E is published. Dropping event E can leave the application stuck on D until some unrelated future edit happens to wake it up.

The right pattern is recording `pending` or incrementing the signal sequence, then guaranteeing a follow-up reconciliation pass after the current pass finishes.

## 8. Sequential orchestration algorithm

The pseudocode below expresses synchronization principles, not a copy-paste Spring class ready for production:

```text
When receiving a signal for a key:
    inside a short synchronized block:
        increment signalSequence
        mark pending
        record first/last timestamps of the waiting batch
        if no run is currently active:
            reschedule a single wakeup timer per policy

When the wakeup timer fires:
    inside a short synchronized block:
        ignore stale callbacks
        if already running or no longer pending:
            exit callback
        if eligibleAt has not been reached:
            reschedule
            exit callback
        mark running
        consume current pending batch
        save sequenceAtStart
        record lastStartAt

    outside the synchronized block:
        re-read desired source set
        check completeness, parse, and validate
        compute effective configuration identifier
        if equal to currently succeeded applied version:
            record no-op
        else:
            apply via integrated mechanism
            verify result
            mark applied only when success criteria hold
        classify errors if any

    in finally and a short synchronized block:
        clear running state
        preserve any pending signal created while running
        if current sequence differs from sequenceAtStart:
            ensure another reconciliation pass runs
        if error is retryable:
            keep work pending and set retryNotBefore
        if work remains:
            schedule a single next wakeup
```

Key implementation requirements:

- Never hold the synchronization lock while calling APIs, reading files, calling HTTP refresh, or waiting for health checks.
- Canceling an old timer does not necessarily stop a callback that has already started; use a timer generation token or re-check the active deadline under the same lock.
- Events arriving after the final check must still see accurate state and schedule a fresh wakeup.
- Each key only needs a “work remains to check” state; there is no need to buffer every intermediate event in a growing queue.
- Enforce timeouts on external operations so a hung pass cannot hold the key's running slot forever.
- If a timeout does not actually abort the underlying task, do not launch another apply pass overlapping with the still-running task.

At orchestrator startup and after connection recovery, reconcile current sources rather than just waiting for a brand-new event. Kubernetes describes list/watch mechanics and recovering from expired watch history in [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/).

## 9. Skipping unchanged configuration using effective data

### 9.1. Do not treat every metadata change as a reason to refresh

A changing `resourceVersion` indicates the resource revision changed; it does not mean the application's effective timeout changed.

An effective configuration identifier should consider:

- Keys actually used by the application, including deleted keys.
- Parsing and type normalization.
- Source order and override precedence.
- Active profiles and configuration schema version.
- Secret version or Secret change signal handled in a data-protecting manner.

For example, `2500ms` and `2.5s` can be considered equivalent if the application parser normalizes both to the same `Duration`. Conversely, swapping the precedence of two sources can change the effective value even if the key sets look identical.

Do not hash raw YAML including timestamp annotations and treat that as business configuration. Nor should you omit an influential field merely because it was left off an incomplete key list.

### 9.2. Compare against the active applied version, not against all history ever seen

In an `A -> B -> A` sequence, the final `A` may be a valid rollback. If you merely record “`A` was already processed once” and drop it, the application stays stuck on `B`.

The skip condition is typically:

```text
candidateFingerprint == lastSuccessfullyAppliedFingerprint
```

not:

```text
candidateFingerprint is in the set of all fingerprints ever seen
```

If an external system revoked a credential or changed its contract, identical data does not guarantee identical behavior. Verification criteria must reflect the kind of configuration being managed.

### 9.3. Do not compare versions across two sources to infer a release

Do not compare the `resourceVersion` of a ConfigMap against a Secret to infer they belong to the same configuration bundle or which one is the “newer release.” Use explicitly designed release identifiers and version relationships.

Do not assume `metadata.generation` always increments on every ConfigMap/Secret data change. If you need a business version number, define and control it in the publishing workflow.

Never place Secret contents or low-entropy password hashes into logs or metric labels. Use publishable non-sensitive version identifiers.

## 10. Waiting for data readiness without confusing it with debounce

With volume-mounted sources, API events can arrive before the Pod's file updates. Thus, even after the debounce window, the reader may still see the old version.

Distinguish:

| Question | Handling mechanism |
|---|---|
| Is the source still changing rapidly? | Debounce and max coalesce wait |
| Are executions happening too often? | Rate limiting |
| Has the file or source set reached the target version? | Version check and bounded retries |
| Have beans/resources adopted the new version? | Apply and verify behavior |

Kubernetes updates mounted ConfigMaps with propagation delay; environment variables in running processes and `subPath` mounts have separate limitations. See [mounted ConfigMap update behavior](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

For a multi-source bundle, you can publish a non-sensitive manifest describing required versions. The orchestrator applies only once it reads a complete combination matching that contract.

A single release label appearing ahead of the remaining sources is not proof that the full dataset is present. For Secrets, verify via version identifiers or protected tests rather than printing values to compare.

If the read mechanism cannot provide a sufficiently consistent snapshot or objects do not support safe runtime swapping, a rollout with explicitly versioned sources is usually easier to control.

## 11. Errors, retries, and invalid configuration

| Outcome type | Handling approach |
|---|---|
| Data matches active version | End as no-op; avoid heavy refresh |
| Parse or validation failure | Record rejected candidate; wait for new data or corrective workflow |
| Transient connectivity loss | Retry with backoff, jitter, and a budget |
| File has not reached target version | Reconcile again after bounded wait |
| Incomplete ConfigMap/Secret bundle | Stay pending; alert if threshold exceeded |
| Refresh ran yet verification failed | Assess partial apply state; do not mark success |
| Permission error | Fix identity/RBAC or target configuration; avoid tight retries |

An illustrative retry policy might back off from `1s`, `2s`, `4s` up to a ceiling, with jitter and a time budget. This is a design example to tune against your convergence requirements and real overhead.

Principles:

- Do not reset the entire backoff just because a duplicate notification arrives.
- When a new version arrives, re-read desired state; avoid retry queues holding stale payloads.
- Deterministically malformed syntax should not be repeatedly parsed and refreshed in a tight loop while data remains unchanged.
- Exhausting the retry budget must enter an attention-needed state with a recovery path: a newer version, allowed reconciliation action, or controlled recheck cycle.
- Stopping retries does not mean treating the old version as the newly desired applied version.

With Spring context refresh, never assume “on error everything automatically reverts to the old version.” Some bindings or resources may have already changed before another step failed. If atomic snapshot publication is required, build a dedicated mechanism for that configuration group; a generic refresh call does not create a rollback transaction.

## 12. Multiple replicas: coalesce events while updating every required instance

Suppose six Pods serve `orders`. Coalescing changes at the orchestration layer can produce **one distribution pass**, yet six instances still need reconciliation or refreshing.

Do not wrap the refresh operation in a distributed lock so that only one Pod wins the lock and finishes. The remaining five Pods would stay on the old configuration.

Distinguish two scopes:

- **Watcher coordination:** prevent multiple emitters from producing duplicate notification waves.
- **Per-instance execution:** ensure each required Pod converges without overlapping refreshes inside that Pod.

Watcher HA/leader-election behavior depends on version and deployment configuration; do not assume scaling replicas automatically yields a single emitter. Check documentation for your exact release train.

An appropriate tracking table:

| Instance | Desired | Applied | Status |
|---|---|---|---|
| orders-a | runtime-r7 | runtime-r7 | Verified |
| orders-b | runtime-r7 | runtime-r7 | Verified |
| orders-c | runtime-r7 | runtime-r6 | Pending retry |
| orders-d newly created | runtime-r7 | Starting up | Reading source at startup |

Do not retry all already-succeeded Pods merely because one Pod has not converged. If batching or adding jitter to reduce backend load, preserve per-instance inspectability and a clear convergence target.

Spring Cloud LoadBalancer chooses a destination for a single call; it does not guarantee a request sent via a Service reaches every replica. Configuration Watcher has instance-discovery mechanisms for targeting, yet adoption results still need observation.

If using an HTTP watcher, Bus, and a refresh-calling pipeline simultaneously, clarify which path owns emission. Adding a local coalescing layer does not automatically disable paths that bypass it.

## 13. The integration point must actually sit on the refresh path

There are two common placements for a custom orchestrator:

| Placement | Benefit | What must be clarified |
|---|---|---|
| Before notification fan-out | Coalesces changes per application, reducing fan-out waves | Per-instance tracking and recovery on delivery failures |
| At the signal-receiving application | Serializes execution within each instance | Every trigger path must route through the integrated receiver |

Merely adding a “debounce” bean to an application does not make requests sent straight to `/actuator/refresh` pass through that bean. There must be a designed integration point: a replacement sender, adapter, or custom receiver matching the notification path in use.

Likewise, an HTTP filter that simply rejects rapid consecutive requests while returning 200 OK can drop the final change. If not executing immediately, the receiver must either persist pending work or report clearly so the sender can recover.

Do not treat an HTTP timeout as definitive proof that the server did not refresh. Check the applied identifier before resending an expensive operation.

Management endpoints must be protected and restricted to authorized callers. Watcher RBAC must also match watched sources; widening permissions is not a fix for debounce bugs or overlapping updates.

## 14. Hands-on exercise: creating a rapid change burst

### 14.1. Prerequisites

Practice in lab namespace `shop` with non-sensitive data:

- Application `orders` is running and genuinely uses the timeout/max-attempts properties.
- Source `orders-runtime` is configured for the app; app name and notification source map properly.
- Logs or a protected internal endpoint report the applied release and refresh outcome.
- To verify the coalescing algorithm above, the orchestrator must already be wired into the actual processing path.

If using the stock watcher without customization, the exercise still helps measure real behavior, though you must not expect built-in debouncing or strictly single execution.

Verify API import and source selection against [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html) and [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html). This is an application configuration step, not inferred from watcher labels.

### 14.2. Publishing three rapid versions with PowerShell

The script below preserves source-selection labels and annotations in every manifest without writing intermediate files:

```powershell
$changes = @(
    @{ Release = 'runtime-r8'; Timeout = '2500ms'; Attempts = '2' },
    @{ Release = 'runtime-r9'; Timeout = '2500ms'; Attempts = '3' },
    @{ Release = 'runtime-r10'; Timeout = '3s'; Attempts = '3' }
)

foreach ($change in $changes) {
    $manifest = @"
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: shop
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: orders
data:
  app.release-id: "$($change.Release)"
  app.checkout.timeout: "$($change.Timeout)"
  app.checkout.max-attempts: "$($change.Attempts)"
"@
    $manifest | kubectl apply -f -
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to publish lab configuration version.'
    }
    Start-Sleep -Milliseconds 300
}
```

300 ms is the pause between commands; actual timing also depends on API call duration. To align timelines, record when the API accepted each version rather than assuming events are spaced exactly 300 ms apart.

### 14.3. Observing outcomes

Inspect the source and permitted logs:

```bash
kubectl get configmap orders-runtime -n shop
kubectl get pods -n shop -l app.kubernetes.io/name=orders
kubectl logs -n shop -l app.kubernetes.io/name=orders --prefix=true --tail=100
```

Selectors in commands must match actual Pod labels. If many replicas or log limits truncate output, inspect individual Pods.

With an integrated orchestrator, verify:

- After sources stabilize and wait intervals elapse, every required instance converges on `runtime-r10`.
- Inside any single instance, no two apply passes run overlappingly.
- Intermediate versions may be coalesced; strictly one apply is not guaranteed if sources were not ready or an earlier pass had already started.
- An edit arriving mid-refresh still triggers a follow-up reconciliation pass.
- A duplicate notification with unchanged effective data becomes a no-op.
- An A, B, A sequence still applies the final A.
- Invalid configuration is clearly rejected and a subsequent valid version still recovers.

Never use reduced event counts as the sole metric. A system that refreshes zero times because it dropped signals also has low execution counts, yet fails the goal.

## 15. Measuring to tune policy

The metric names below are suggestions for a custom orchestrator, not Spring's default metric list:

| Illustrative metric | Question answered |
|---|---|
| `config_signals_total` | How many incoming signals arrived? |
| `config_reconcile_total` | How many read and comparison passes ran? |
| `config_apply_total` by outcome | How many apply attempts succeeded/failed? |
| `config_noop_total` | How many passes needed no apply? |
| `config_pending` | Is pending work still waiting? |
| `config_apply_inflight` | Is there overlapping execution in the same scope? |
| `config_pending_age_seconds` | How long has the oldest pending work been waiting? |
| `config_apply_duration_seconds` | What is the actual cost of applying? |

Compare read counts, refresh counts, and convergence latency. Many cheap reconciliation checks paired with few heavy refreshes can be a desirable result.

Never put every release ID or fingerprint into metric labels because cardinality grows unboundedly. Keep labels on bounded dimensions; record detailed identifiers in logs or protected internal state.

Useful logs can state:

```text
app=orders instance=orders-a
desired=runtime-r10 applied=runtime-r9
result=pending reason=minimum-interval
```

Never log Secret contents. Set alerts when pending work stalls too long, errors repeat, multiple instances fail to converge, or refresh rate spikes abnormally.

## 16. Conditions for a coalescing policy to operate properly

A complete policy must satisfy:

- Events only wake reconciliation rather than forcing every intermediate version to apply.
- Rate limits and coalescing windows match convergence requirements.
- At most one apply pass runs at a time within the same scope.
- Signals arriving during execution are retained.
- Comparison runs against the currently succeeded applied configuration, supporting rollbacks.
- Retries are bounded, with error classification and recovery paths.
- Every required instance is checked, including newly created instances.
- The orchestration point genuinely sits on the refresh trigger paths.
- Evidence confirms the application adopted the new configuration, rather than merely counting successful HTTP calls.

When these conditions cannot be guaranteed for a configuration category, choose a controlled rollout with explicitly identified sources. Reducing excessive refreshes only makes sense when the application still adopts the desired configuration observably and verifiably.
