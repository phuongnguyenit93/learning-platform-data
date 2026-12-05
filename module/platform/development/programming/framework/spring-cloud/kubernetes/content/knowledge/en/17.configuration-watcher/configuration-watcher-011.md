# Handling Failed, Duplicate, or Rapidly Arriving Notifications

## Lesson Objectives

In the Configuration Watcher chapter of the Spring Cloud Kubernetes module, this lesson addresses a concrete operational scenario: a ConfigMap or Secret changed, yet notification delivery and configuration application did not occur uniformly across Pods.

After this lesson, you will be able to:

- Distinguish resource-watch failures, notification-delivery failures, and configuration-application failures.
- Choose bounded retries, deduplication, and idempotent handling.
- Coalesce bursty updates while ensuring the latest configuration is applied.
- Verify results per Pod, handle partial-success states, and recover after missed notifications.

The Watcher configurations illustrated below reference the Spring Cloud Kubernetes 3.3 line. When deploying, consult the documentation matching your exact image, Spring Boot, and Spring Cloud BOM versions. Orchestration algorithms explicitly noted as custom extensions are not built-in features to assume present in Watcher out of the box.

## 1. The Problem Is Pod Convergence

Suppose `pricing-service` has three Pods. The active configuration is `cfg-a`; an operator updates the configuration source to `cfg-b`.

| Pod | Notification Result | Subsequent Application State |
| --- | --- | --- |
| `pricing-a` | HTTP success | Actively using `cfg-b` |
| `pricing-b` | Watcher timed out | Unknown: may have applied or still processing |
| `pricing-c` | Connection refused | Must inspect Pod and retry when appropriate |

Logging a single line `refresh sent` does not tell the system whether all three Pods converged. Re-notifying all Pods on every error can repeatedly refresh the two healthy Pods even when only one target failed.

In this lesson, the operational objective is: once changes settle and required components recover, every serving Pod must apply the same desired valid configuration within a defined time window.

This is a design goal for applications and operational procedures. Do not infer exactly-once delivery guarantees from using Kubernetes watch, HTTP, or a broker.

## 2. Identifying Where Notifications Are Failing

### 2.1. Separating the Stages of the Flow

Watcher uses HTTP or Spring Cloud Bus. With HTTP, it locates instances via DiscoveryClient and calls `/actuator/refresh` by default. Source and target application selection examples appear in the hands-on lessons. [Configuration Watcher 3.3 Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

```mermaid
flowchart TD
    A[ConfigMap or Secret changes] --> B[Watcher observes change]
    B --> C[Identify target app and instances]
    C --> D[HTTP refresh or Bus event]
    D --> E[Application reloads configuration sources]
    E --> F[Bind, validate, and apply configuration]
    F --> G[Verify version and behavior on each Pod]
```

At each stage, ask a different question:

1. **Observation:** Does the Watcher have permissions and did it notice the source changed?
2. **Routing:** Does the target list match the right namespace, application, port, and path?
3. **Delivery:** Did the notification reach the target, or did the broker accept the message?
4. **Application:** Could the application read the new data and produce a valid configuration?
5. **Verification:** Does live serving behavior reflect the desired configuration?

Never use an earlier stage's outcome in place of evidence from a later stage. In particular, a timeout is an indeterminate outcome, and even HTTP success must be cross-checked against actual application state.

### 2.2. Classification Table for Choosing Actions

The table below proposes a handling policy for a system with an orchestration layer or supplementary operational tooling.

| Symptom | Initial Interpretation | Reasonable Action |
| --- | --- | --- |
| Kubernetes API returns `403` reading ConfigMap | ServiceAccount lacks permissions or wrong namespace | Check RBAC; fix root cause before retrying |
| Watch disconnects | Observation stream interrupted | Monitor reconnection and reconcile current sources |
| Discovery finds no instances | Wrong routing, Service, or no eligible instances | Check selector, endpoints, and readiness; do not mark converged |
| Refresh call returns `401` or `403` | Unauthenticated, unauthorized, or HTTP policy such as CSRF blocked request | Inspect endpoint protection layer; never open publicly as a fix |
| Refresh call returns `404` | Wrong path, base path, or endpoint unavailable | Check Actuator, dependencies, and management port |
| Refresh call returns `405` | Wrong HTTP method | Check POST requirement and intermediate proxies |
| Refresh call returns `429` | Target or proxy is rate-limiting | Honor valid `Retry-After` and bounded retry budget |
| Timeout, connection reset, some `502/503/504` | Potentially transient failure; apply outcome unknown | Verify target state then retry within budget |
| Repeated `500` with binding or validation errors | Broken configuration or application code | Isolate bad revision, fix or roll back source; do not retry forever |
| HTTP succeeds yet version stays stale | Source not updated, precedence override, or bean keeps old value | Check configuration load path and actual behavior |

Do not treat every `5xx` code as a network glitch solvable by retrying. The same status code can originate from a proxy or from bean recreation failures; application logs govern the next step.

RBAC grants access to Kubernetes resources; it does not grant permission to call Actuator. For example, the Watcher's `get/list/watch` permission on ConfigMaps and HTTP `POST` authorization on the application are two distinct control layers. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

## 3. Retrying Failed Notifications Without Adding Overload

### 3.1. Setting Timeouts and Total Budget

An illustrative policy for a test environment:

- Connection timeout: 1 second; response timeout: 4 seconds.
- Maximum 4 attempts, including the initial call.
- Base backoff 500 milliseconds, capped at 5 seconds.
- Total deadline for one processing wave on one target: 30 seconds.
- Concurrency limits per application and system-wide.

These are design parameters, not defaults or property names of Configuration Watcher. Actual timings must reflect observed latency and application load tolerance.

Full jitter formula for the `k`-th wait starting from `k = 0`:

```text
upperBound(k) = min(5 seconds, 500 ms * 2^k)
wait(k)       = random in range [0, upperBound(k)]
```

Jitter spreads out retry timing across multiple targets. If every Pod retries at exactly one second, a minor hiccup easily amplifies into a synchronized request spike.

Before every attempt, check remaining deadline budget. Wait time plus the next call's timeout must fit inside remaining budget. Once budget expires, escalate to alerting and later reconciliation; do not immediately start a fresh retry loop.

When multiple retry layers exist across HTTP client, proxy, and orchestrator, compute total call multiplication. Three retries at each of three layers can amplify into 27 calls hitting the target.

### 3.2. Tracking Each Instance Individually

Store outcomes keyed by the equivalent of:

```text
application + targetPodUid + desiredConfigId
```

Example:

```text
pricing-service / pod-a-uid / cfg-b -> APPLIED
pricing-service / pod-b-uid / cfg-b -> VERIFY_PENDING
pricing-service / pod-c-uid / cfg-b -> RETRY_PENDING
```

These states are a proposed model for your monitoring or orchestration layer, not statuses written into Kubernetes by the default Watcher.

Retry only targets still lacking success evidence. Sending manual POSTs to a load-balanced Service address can hit the same Pod repeatedly; call count does not prove all replicas were covered. Remediation tooling must know the exact instance being targeted.

Replaced Pods must be re-identified through discovery. Never keep calling an old address indefinitely, nor carry over the old Pod's success record to a new Pod simply because the application name matches. A new Pod must load configuration at startup and be verified in the active target set.

### 3.3. Timeout Does Not Prove Refresh Did Not Run

Suppose an application finishes refreshing in 3 seconds, yet the response drops. The Watcher sees a timeout; the application already changed state.

Therefore, when the outcome is unclear:

1. Check the actual version or target behavior if an observation channel exists.
2. If already converged, mark work complete for that target.
3. If not converged or evidence is insufficient, retry within budget.
4. Ensure re-execution produces no extra business side effects.

Retries increase the chance of completion. Idempotency makes retries safe. Both mechanisms belong together.

## 4. Handling Duplicate Notifications With Two Layers of Defense

### 4.1. Distinguishing Duplicate Signals From Duplicate Effects

An update cycle can produce multiple triggers from recovery tools re-sending, multiple active Watchers, or infrastructure delivery behavior. Designs should tolerate this without assuming every message carries a global configuration ID.

**Deduplication** recognizes work already queued or completed to cut redundant processing. **Idempotency** ensures re-applying the same desired state remains safe.

Example of an idempotent effect:

```text
Set business retry limit to 3.
Re-executing still keeps the limit at 3.
```

Example of a non-idempotent effect:

```text
Each refresh event increments the limit by 1.
Each refresh sends an email or creates a transaction.
```

Never tie business side effects directly to how many configuration notifications arrived. If a change genuinely requires a migration, run a dedicated migration workflow with proper identity and execution guards.

### 4.2. Choosing a Properly Scoped Identification Key

For a custom resource-event receiver you build, a change identification key might include:

```text
clusterId / namespace / kind / name / uid / resourceVersion
```

Here, `uid` distinguishes an object deleted and recreated with the same name. When generating dispatch jobs for applications, include target instance identity; one Pod completing does not mean remaining Pods completed.

Keep `resourceVersion` as an API-provided version identifier. Never apply addition, numeric comparisons, or arbitrary string comparisons to derive business update ordering across sources. Kubernetes clients must also handle expired watch history such as `410 Gone` by re-listing state and establishing a fresh watch. [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)

If an HTTP target receives only standard refresh requests, do not assume it knows the `uid/resourceVersion` of the triggering ConfigMap. That key belongs to the observer or orchestrator layer; the application may need a non-sensitive `configId` inside configuration data to report what it applied.

When multiple ConfigMaps and Secrets together form a configuration, a single `resourceVersion` does not describe the entire effective state. Use a shared release code or a source-identifier bundle validated for compatibility before publication.

### 4.3. Distinguishing Seen, In-Flight, and Applied

A common bug is recording a key into an in-memory `seen` set immediately upon receiving a notification and dropping all repeats. If the first attempt timed out or the process crashed before applying, the system discards its own chance to recover.

Distinguish states clearly:

| State in Custom Layer | Meaning | How to Handle Duplicate Notifications |
| --- | --- | --- |
| `PENDING` | Work queued but not yet completed | Coalesce into pending work |
| `IN_FLIGHT` | Execution currently underway | Do not start a second concurrent run for the same target |
| `RETRY_PENDING` | Previous attempt lacked confirmed success | Preserve retry opportunity |
| `APPLIED` | Target verified running desired config | Skip redundant work during retention window |
| `REJECTED` | Configuration candidate determined invalid | Wait for fix, rollback, or controlled intervention |

Deduplication memory needs a TTL and a size bound. The TTL should span the expected retry window. When processes restart or TTLs expire, application-side idempotency must still protect the system.

With multiple orchestrator processes, in-memory keys per process do not provide cluster-wide coordination. Partition ownership or use lease-based coordination with recovery when an owner disconnects. Simply increasing Watcher replicas does not solve duplicate notifications on its own.

## 5. Rapidly Arriving Notifications: Coalescing Work and Protecting Fresh State

### 5.1. Bounded-Wait Debouncing

Suppose a deployment tool writes three times in quick succession:

```text
t = 0 ms     cfg-a -> cfg-b
t = 120 ms   cfg-b -> cfg-c
t = 300 ms   cfg-c -> cfg-d
```

When configuration describes current desired state, applications typically only need to converge to `cfg-d`. Recreating beans for every intermediate state is unnecessary.

A supplementary orchestration layer can apply trailing-edge debouncing:

1. On change, mark the application as needing reconciliation.
2. Wait for a quiet window, e.g., 500 milliseconds.
3. If another change arrives, push back the schedule, up to a max wait cap—e.g., 3 seconds from the first change in the burst.
4. When due, read the current source state and process targets.
5. Changes arriving while running trigger a follow-up reconciliation pass.

In the example with no further updates, one run starts around `t = 800 ms`. Under sustained edits, the 3-second cap prevents waiting for quiet forever.

Debouncing only works when intermediate revisions may be skipped. If business rules require executing every single change in order, use a dedicated command or business event stream with its own log and acks; ConfigMaps do not replace that stream.

### 5.2. `refreshDelay` Serves a Different Purpose From Debouncing

For volume-mounted sources, the 3.3 line supports delaying notifications:

```yaml
# Excerpt of the Configuration Watcher container's env.
env:
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "10000"
```

The unit is milliseconds. Delay accommodates source update propagation latency; it does not guarantee deduplication, event coalescing, or waiting long enough on every cluster. [Watcher: refresh delay](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

Verify how the application consumes configuration: ConfigMap data mounted as a directory volume updates with latency; environment variables populated from a ConfigMap do not change in a running container; `subPath` mounts do not receive ConfigMap updates. Raising the delay cannot fix the latter two cases. [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)

For Secrets as well, verify the active read path and avoid printing values in logs to measure delay. Prefer a separate public release ID or connection health status instead of secret contents.

### 5.3. Preventing Stale Work From Overwriting Fresh Results

Consider two tasks: a retry originating from `cfg-b` is still pending, while `cfg-d` has already become the desired state.

For standard refresh requests, notifications mainly tell the app to reload sources; do not treat each request as an immutable configuration payload. However, if you build an asynchronous read, prepare, and publish layer, an older job can finish late and overwrite a newer snapshot.

Recommended policy:

- Maintain an internal generation counter per application in the orchestrator layer, incremented whenever re-reconciliation is needed.
- This counter is managed under explicit orchestrator ownership; it is not casting `resourceVersion` to an integer.
- Before starting a retry, discard superseded jobs or transition them to reconcile the latest state.
- On a single application instance, run only one read, validate, and snapshot-publish cycle at a time.
- If preparing configuration outside the lock, re-check generation right before publishing under the same update-guarding lock.

Do not check generation only before dispatch and skip checking at publish time; new updates can still arrive during the interval between those two steps.

## 6. Supplementary Orchestration Model to Avoid Lost Updates

The pseudocode below describes a controller or extension layer owned by your engineering team. It is not a built-in API, class, or property of Spring Cloud Kubernetes.

```text
State per application:
  generation
  dirty
  running
  firstPendingAt
  dueAt

onRelevantChange(application):
  under application lock:
    generation = generation + 1
    dirty = true
    if firstPendingAt is unset:
      firstPendingAt = now
    dueAt = min(now + quietWindow, firstPendingAt + maxWait)
    ensure scheduler has a wakeup scheduled

onDue(application):
  under the same lock:
    if running or not dirty: return
    if now < dueAt: reschedule and return
    running = true
    dirty = false
    firstPendingAt = empty
    runGeneration = generation

  try:
    desired = readCurrentConfiguration(application)
    validateDesired(desired)
    targets = discoverCurrentInstances(application)

    for each target, within concurrency limit:
      if target is already verified using desired: continue
      notifyAndVerifyWithBoundedRetry(target, desired, runGeneration)

    record results per target
  finally:
    under the same lock:
      running = false
      if generation != runGeneration: dirty = true
      if dirty: ensure scheduler has next run scheduled
```

Implementation details to finalize:

- Source-read or validation errors must produce clear statuses and actions; never swallow exceptions and mark complete.
- Once retries exhaust, record the list of unconverged targets for periodic reconciliation or operator follow-up.
- The scheduler must re-trigger after `running` finishes if `dirty` remains true; the `dirty` flag alone does not spawn work.
- The instance list may change mid-run. The next reconciliation pass picks up the active target set.
- If recovery across controller restarts is needed, persist state or rebuild jobs from current sources on startup.

Periodic reconciliation should be treated as an independent recovery layer: read desired state, compare against each Pod, and fix only drifted instances. It recovers missed signals; simple deduplication memory cannot do that.

## 7. Applications Must Reapply Configuration Safely

### 7.1. HTTP Success Is Not Enough to Prove Behavior Changed

`@RefreshScope` uses proxies and recreates objects on next access after invalidating the cache. Therefore, refresh endpoint results must be paired with a read or functional check of the affected component. Never assume every singleton updates automatically or that deleting a property always restores its old value. [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)

For visibility, build an internal app-owned endpoint such as `GET /internal/config-state` returning sanitized status:

```json
{
  "pod": "pricing-a",
  "appliedConfigId": "cfg-d",
  "lastApplyStatus": "SUCCESS",
  "lastAppliedAt": "2026-11-24T08:15:00Z"
}
```

This endpoint is a design example, not generated automatically by Spring. `appliedConfigId` must come from application state published after validation, not merely copied directly from `Environment`.

When using an ID like `cfg-d`, the release pipeline must ensure that ID uniquely identifies the exact dataset. When content-change detection is needed, compute a fingerprint over a canonical representation of the effective configuration data—not merely hashing resource metadata.

Never expose Secrets or low-entropy Secret hashes in public APIs, metric labels, or logs. Hashing does not automatically make secret data safe for disclosure.

### 7.2. Read, Validate, Then Publish an Immutable Snapshot

For business configuration with strict consistency requirements, design a dedicated apply gate:

```text
candidate = read all current configuration sources
validate(candidate)
prepare(candidate)                    # Does not alter serving state

under instance apply lock:
  verify candidate has not been superseded
  if effective content matches active snapshot:
    record converged; skip expensive work
  else:
    publish immutable snapshot via an atomic operation
    update appliedConfigId and success timestamp
```

This describes application design. Calling default `/actuator/refresh` does not automatically provide an atomic rollback transaction across the entire bean graph.

For example, `min-price` and `max-price` must satisfy `0 <= min-price <= max-price`. Updating fields directly on a live serving object lets concurrent requests observe an invalid mix of old and new values. Preparing a complete snapshot and swapping atomically avoids intermediate inconsistent states within designed boundaries.

When a candidate is invalid, a custom apply gate can retain the previous valid snapshot and report `REJECTED`. If the app uses standard refresh, test binding/bean-creation failure behavior explicitly; never assume the prior snapshot automatically stays intact.

For resources like connection pools, add proper drain/close lifecycles for in-flight requests. Never destroy old resources while requests still need them.

### 7.3. Multi-Source Edits Do Not Create Automatic Transactions

A Secret and a ConfigMap updated via two API requests can be observed at two different times. Coalescing notifications within a time window does not create a cross-resource transaction.

When two sources must stay compatible:

1. Attach a non-sensitive release identifier to the configuration bundle.
2. Accept a candidate only when all parts pass compatibility checks.
3. While incomplete, wait or re-reconcile within budget.
4. To roll back, publish a compatible dataset under a fresh traceable change.

Especially during credential rotation, maintain a transition overlap where the service provider accepts both old and new credentials. Notification retries cannot rescue a rotation workflow that breaks connectivity immediately.

## 8. When Using Spring Cloud Bus

Spring Cloud Bus connects instances through a broker to propagate state changes or management commands. It adds a transport path; using a broker still must be paired with application-side verification of applied configuration. [Spring Cloud Bus](https://docs.spring.io/spring-cloud-bus/reference/4.3/)

In operational design, separate three pieces of evidence:

| Evidence | Valid Conclusion | What Remains Unproven |
| --- | --- | --- |
| Producer sends message | Notification emission stage progressed | All consumers processed it |
| Consumer or binder acks receipt/handling per transport config | A delivery stage completed | Business behavior uses the right config |
| Each Pod reports applied status and passes behavioral check | Convergence proven for checked Pods | Other Pods or new Pods also converged |

Retries, redelivery, acknowledgments, and dead-lettering depend on binder, broker, and concrete configuration. If adding a dead-letter queue, establish a procedure to inspect root causes and replay under control; never assume dead-letter queues exist merely because a Bus profile is enabled.

Do not place instances into a shared work-stealing consumer group when every instance must receive the signal. Verify fan-out semantics of your Bus/binder setup. One consumer processing a message does not mean the entire application refreshed.

Use Bus only when operations needs that notification channel and the team can operate the broker. For just a few apps in a cluster, adding a dedicated broker can introduce more failure points.

## 9. Hands-On Exercise: Observing Duplicates, Burst Edits, and Partial Failures

### 9.1. Prerequisites and Illustrative Configuration

Run in test namespace `config-lab`; never execute fault-injection scenarios in production serving live users.

Preparation:

- `pricing-service` with three replicas, a Service discovered by DiscoveryClient, and an appropriately protected Actuator refresh endpoint.
- Application has compatible Spring Cloud dependencies and a verified configuration load path capable of reloading on refresh.
- Configuration-consuming beans/components support updates; the check API returns live values actually in use.
- Watcher deployed with required permissions in the namespace and discovering instances.
- An authorized internal management channel to invoke refresh; do not expose the endpoint to the Internet.

The YAML snippets below are excerpts for the exercise, not complete deployment manifests.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: pricing-service
  namespace: config-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "pricing-service"
data:
  application.yaml: |
    pricing:
      config-id: cfg-a
      max-retries: 2
```

Inside the application, minimal exposure for the exercise can be:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

Exposure is one condition for endpoint access; protection rules and dependencies must still align. There is no need to expose `/env` or `/configprops` broadly for this exercise. [Spring Boot Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)

### 9.2. Sending Duplicate Requests

Pick a specific Pod and use your management channel to port-forward. Assume port 8080; if using a different management port, substitute accordingly.

```powershell
# Terminal 1: pick an actual Pod from the list.
kubectl -n config-lab get pods -l app=pricing-service
$pricingPod = 'POD_NAME_TO_INSPECT'
kubectl -n config-lab port-forward "pod/$pricingPod" 18080:8080
```

In another terminal:

```powershell
# Environment variable holding a valid token for the exercise; avoid recording token in history.
$pricingHeaders = @{ Authorization = "Bearer $env:CONFIG_LAB_TOKEN" }
1..3 | ForEach-Object {
    Invoke-RestMethod -Method Post `
        -Uri 'http://127.0.0.1:18080/actuator/refresh' `
        -Headers $pricingHeaders
}
```

The example assumes the application accepts a Bearer token. If using another auth mechanism, substitute credentials provisioned for your test environment.

Observe configuration state and business APIs on that exact Pod. If you built `/internal/config-state`, read it over the same authenticated channel. Expect active values not to increment or trigger unintended side effects from three calls.

Repeat verification on every replica. A single Service call returning right data does not prove remaining Pods match.

### 9.3. Generating a Burst of Consecutive Updates

The snippet below uses PowerShell 7.3+ with default native argument passing, patching the same configuration key three times without temporary files.

```powershell
$pricingChanges = @(
    @{ id = 'cfg-b'; retries = 3 },
    @{ id = 'cfg-c'; retries = 4 },
    @{ id = 'cfg-d'; retries = 5 }
)

foreach ($pricingChange in $pricingChanges) {
    $pricingYaml = "pricing:`n  config-id: $($pricingChange.id)`n  max-retries: $($pricingChange.retries)`n"
    $pricingPatch = @{ data = @{ 'application.yaml' = $pricingYaml } } |
        ConvertTo-Json -Depth 4 -Compress
    kubectl -n config-lab patch configmap pricing-service --type merge --patch $pricingPatch
    Start-Sleep -Milliseconds 150
}
```

Final expectation across all three Pods is `config-id=cfg-d` and `max-retries=5`. Do not set a pass criterion requiring exactly three or exactly one refresh: trigger count depends on the notification path and actual coalescing implemented.

When using mounted sources, record API change timestamp, mount file update timestamp, and application apply timestamp. Those are three distinct milestones.

### 9.4. Inducing a Partial Failure and Recovering

In the lab, use a test proxy or prepared network policy to temporarily block the management path to exactly one Pod while leaving the other two Pods reachable for refresh. Save baseline configuration before injecting the fault so you can restore cleanly.

Then update to a new config ID, observe the error, and restore connectivity. If your Watcher version lacks the desired retry or reconciliation, run a controlled recovery tool or send refresh to the drifted target and re-verify.

Acceptance criteria:

- The two healthy Pods are not hammered with endless refreshes.
- The failed Pod is identified individually with clear cause and attempt count.
- After recovery and running the chosen reconciliation mechanism, all three Pods converge within the time budget.
- Never mark success merely because retry attempts ran out.

### 9.5. Extended Test Matrix

| Test Scenario | What to Observe | Pass Criterion |
| --- | --- | --- |
| Timeout after app already applied | Actual config ID and side effects | Re-sending is safe with no unintended business changes |
| Invalid config, e.g., negative retries | Validation error and active serving state | Error clearly reported; retaining good config is credited only if actually implemented |
| Pod replaced during retries | New UID and updated target list | Does not poll old address forever; new Pod verified |
| Watcher stops while ConfigMap changes | Reconciliation on restart | Converges from current source without relying solely on a past signal |
| Continuous edits exceed debounce window | Max latency to a processing run | Processing executes per custom mechanism's max wait cap |
| Stale retry runs after new revision arrives | Job generation and published snapshot | Stale snapshot never overwrites fresh state |

## 10. Observability, Alerting, and Recovery Decisions

Emit structured logs wherever work actually executes:

```json
{
  "application": "pricing-service",
  "namespace": "config-lab",
  "sourceKind": "ConfigMap",
  "sourceName": "pricing-service",
  "targetPodUid": "example-pod-uid",
  "desiredConfigId": "cfg-d",
  "attempt": 2,
  "outcome": "VERIFY_PENDING",
  "errorCategory": "RESPONSE_TIMEOUT",
  "durationMs": 4000
}
```

Log only fields that component genuinely knows. A generic refresh endpoint does not necessarily know which ConfigMap triggered the call; omit or leave source fields empty if unavailable.

The following metrics are custom suggestions, not built-in Watcher metrics:

- Notification counts by outcome and error category.
- Retry counts, wait duration, and count of unconverged targets.
- Counts of coalesced jobs or discarded superseded jobs.
- Latency from accepted change until the active Pod set converges.
- Age of pending jobs and time since last successful reconciliation.

Keep metric labels bounded in cardinality. Per-run UIDs, `resourceVersion`s, `configId`s, and full exception messages belong in controlled logs rather than time-series labels.

Example alerting policy: detect an application still having unconverged Pods after 60 seconds, including target count and latest reason. This threshold is illustrative; real budgets must fit your config pipeline and business SLAs.

When the prior valid configuration still serves safely, keep serving and report degraded config status. For changes mandatory due to safety or compatibility, readiness may need to reflect unready state per dedicated policy. Avoid turning a transient Watcher disconnect into a liveness failure across all Pods: readiness controls traffic routing, whereas liveness failures trigger container restarts. [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

Recovery procedures should start from root cause and the drifted target set:

1. Identify whether the fault is observation, routing, delivery, or application.
2. Compare desired source state with each Pod's state.
3. Fix permissions, endpoints, networking, or configuration data accordingly.
4. Reconcile and re-trigger only the necessary targets.
5. If rolling back, commit a traceable source change; if rolling restarts are needed, evaluate readiness and gradual rollout capacity.
6. Close out only with evidence that serving Pods converged.

Pick the right level of machinery: a small app set can start with one Watcher, protected endpoints, and a clear recovery procedure. As requirements scale, add bounded retries, applied-state tracking, and reconciliation. Introduce distributed coordination, durable queues, or brokers only when concrete requirements justify them.

## 11. Self-Check

1. **A Pod returns timeout after `POST refresh`. Can you conclude it did not update?** No. Verify actual state; retries must be safe even if the prior attempt already applied.
2. **Pod A applied `cfg-d`. Can you skip notifying Pod B?** No. Outcomes must be tracked per target instance.
3. **Does raising `refreshDelay` eliminate duplicate notifications?** No. Source-wait delay and deduplication/debouncing serve different purposes.
4. **If an event published cleanly via Bus, have all three Pods converged?** Insufficient evidence. Observe application state on every Pod.
5. **If you update a ConfigMap mapped as environment variables and call refresh, will container env vars update?** No. Switch consumption style or perform an appropriate Pod update.
6. **Why must you reconcile after losing a watch?** Because the goal is accurate current state, even when historical notifications were missed.
7. **Should you mark `APPLIED` as soon as an event arrives?** No. That is only the start of the job; finish verification before recording success.

Core takeaway: treat notifications as signals to re-check state. Design so repeats are safe, stale jobs never overwrite fresh state, and every Pod provides evidence it applied the desired configuration.
