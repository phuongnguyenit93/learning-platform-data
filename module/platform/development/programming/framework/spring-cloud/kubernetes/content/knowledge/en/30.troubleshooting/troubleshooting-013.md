# API Server Overloaded by Queries, Watches, or Retries

In the **Troubleshooting** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson handles situations where discovery or configuration integration puts excessive load on the Kubernetes API server. The goal is to pinpoint the load source, pick measures that reduce the right kind of work, and verify the application still receives configuration, endpoint, and Pod status updates as required.

Examples use `order-api` in the `sck-lab` namespace, a separately deployed Configuration Watcher, and multiple application replicas. Spring properties follow Spring Cloud Kubernetes 3.3 and Spring Cloud Commons 4.3; metrics must be cross-checked against your running Kubernetes version. Measurements in examples are synthetic data to explain the method, not universal capacity thresholds or live cluster measurements.

## 1. Identify the Load Type Before Editing Configuration

The phrase "API server overloaded" can appear alongside many symptoms:

| Symptom | Hypothesis to verify |
| --- | --- |
| GET/LIST rises with business traffic | Request path calls discovery/config via API too frequently |
| LIST returns large payloads, latency and CPU rise | Resource scope too broad, large collections, or repeated reloads |
| Many watches open yet stable | May be expected stream count by replicas and resources, not yet proof of a bug |
| WATCH opens/closes and LIST repeats continuously | Reconnects, timeouts, client lifecycle, or `resourceVersion` handling issues |
| Failing requests spike right after rollout | Simultaneous startup, concurrent cache loads, and synchronized retries |
| Repeated `401/403` | Wrong credentials/RBAC still being retried or causing continuous restarts |
| `429`, growing queues, or rising wait times | API server, APF, or an intermediary layer rejecting/throttling load |
| High CPU despite modest QPS | Cost per request, response payload size, or another control plane bottleneck |

Do not conclude Spring is causing overload simply because application logs show timeouts. The application may be a victim of an API server, etcd, or network incident. Correlate timestamps, request sources, and accessed resources.

```mermaid
flowchart TD
    A[API slow or returning 429] --> B[Measure by resource, verb, status, and timestamp]
    B --> C{Dominant load pattern}
    C -->|Dense GET or LIST| D[Repeated call paths, scope, cache, health checks]
    C -->|WATCH continuously reconnecting| E[Timeouts, network, tokens, client lifecycle, relist]
    C -->|Errors triggering bursts of retries| F[Multi-layer retries, backoff, rollouts, restarts]
    D --> G[Change one factor and measure before/after]
    E --> G
    F --> G
    G --> H[Verify API recovers and app still updates properly]
```

### Distinguish Three Types of Cost

1. **Request frequency:** how many new GET/LIST/WATCH calls hit the API server over a time window.
2. **Per-request cost:** object/byte volume, processing, and execution time; one large LIST can cost more than many small GETs.
3. **Stream maintenance cost:** number of open watches, event throughput, memory, and processing on both ends.

Lowering QPS while making LISTs larger, or keeping QPS low while leaking open streams, may fail to resolve the incident.

## 2. Model Load to Know What You Are Looking For

### 2.1. Periodic Queries Multiply by Replicas

Assuming each Pod actually sends `Q` API requests per `T`-second interval:

```text
R_periodic ≈ N × Q / T
```

Where `N` is the number of participating Pods. If 60 Pods each send four requests every three seconds, background load is roughly:

```text
60 × 4 / 3 = 80 requests/second
```

This model applies once you have confirmed calls produce network requests. A single `getInstances()` call may hit a cache, call the API, or trigger multiple requests depending on client/implementation. Do not plug raw Java call counts into the formula before measuring.

Also account for pagination, metadata GETs, health checks, and other clients in the same process. Querying all namespaces may use one broad collection request instead of one request per namespace; thus namespace count does not always scale QPS linearly, though it can raise payload size and filtering cost.

### 2.2. Expected Watch Stream Count

A structural estimate based on client layout might be:

```text
W ≈ N × C × R × S
```

- `C`: independent clients/informers watching the same scope per Pod.
- `R`: number of watched resource types.
- `S`: actual stream scopes per resource, such as multiple separate namespaces.

For instance, 60 Pods each having one watcher set over four resources with one stream per resource can maintain around 240 streams. That number does not mean 240 new requests per second. Stable streams have a completely different cost profile from 240 streams continuously reconnecting.

If every stream requires two initial LIST pages followed by a WATCH, a simultaneous startup burst could generate roughly `60 × 4 × (2 + 1) = 720` startup requests under these assumptions. Newer clients or Kubernetes versions may initialize differently; confirm from actual telemetry.

### 2.3. Multi-Layer Retries Create Amplification Factors

Suppose three independent layers each allow up to three attempts including the initial try, and each outer layer re-runs the entire inner layer on failure:

```text
A_max = 3 × 3 × 3 = 27 attempts at the innermost layer
```

This is an illustrative structural bound, not a Spring Cloud Kubernetes default. Inventory retries across application code, Spring Retry/resilience libraries, HTTP SDKs, and container restart loops. Restarts can also re-trigger config loading and discovery from scratch.

Each mechanism may look reasonable in isolation while combining into an amplification loop: slow API → timeout → retry → higher load → slower API.

## 3. Gather Evidence Without Creating Another Polling Loop

### 3.1. Record the Incident Scope

Save at minimum:

- Time window and latest rollout/scale/config-change timestamps.
- Replica count, restart counts, resolved client family, and SDK version.
- Read namespaces/resources, and whether `all-namespaces` is enabled.
- Active components: `DiscoveryClient`, LoadBalancer, ConfigMap/Secret loaders, Watcher, legacy reload, or custom code.
- Cache, polling, heartbeat, watch, timeout, and retry settings at each layer.
- API server evidence, application logs, and business outcomes across the same window.

Do not treat artifact names as sole proof of the active implementation. An application can also instantiate additional clients, child contexts, or custom schedulers.

### 3.2. Targeted Read Commands

PowerShell examples; substitute the real context before running:

```powershell
$clusterContext = '<context-to-investigate>'
$appNamespace = 'sck-lab'
kubectl --context $clusterContext -n $appNamespace get deployment order-api
kubectl --context $clusterContext -n $appNamespace get pods -l app=order-api -o wide
kubectl --context $clusterContext -n $appNamespace logs deployment/order-api --since=10m --tail=200
```

`logs deployment/...` does not guarantee capturing logs from every replica. Pick a few representative Pods and check timestamps, especially newly started or frequently restarting Pods. If Watcher is named `config-watcher`:

```powershell
kubectl --context $clusterContext -n $appNamespace get deployment config-watcher
kubectl --context $clusterContext -n $appNamespace logs deployment/config-watcher --since=10m --tail=200
```

With appropriate operator permissions, a single control-plane readiness check can aid triage:

```powershell
kubectl --context $clusterContext get --raw='/readyz?verbose'
```

Do not turn these commands into a cluster-wide loop every second. Rely on existing metrics/audit systems, sample logs over short windows, and limit response bodies. Never log tokens, Authorization headers, or Secret contents.

### 3.3. Use Audit Logs to Attribute Request Sources

Useful fields include `username`, `userAgent`, `sourceIPs`, `verb`, `requestURI`, `objectRef`, `responseStatus`, and timestamp/`stage`. ServiceAccount usernames reveal the API identity; `userAgent` helps identify client types though many apps share it. `sourceIPs` may pass through NAT or proxies and do not always map one-to-one to a Pod.

For watches, multiple audit stages can belong to a single request. When counting requests, filter to an appropriate stage or group by `auditID` so each stage is not counted as a new request. [Kubernetes Auditing documentation](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

Questions to resolve from audit logs: which client sends the most LISTs, is `watch=true/1` present, does the same failing `resourceVersion` repeat, and do bursts align with startup/restarts or config changes?

## 4. Read API Server Metrics Using the Right Measurement Type

PromQL examples assume `job="apiserver"`. Substitute your environment's scrape labels, add cluster filters if collecting across multiple clusters, and avoid double-counting one target across multiple jobs. Empty query results do not mean the API receives no load.

### 4.1. Request Rate by Resource, Verb, and Status

```promql
sum by (resource, verb, code) (
  rate(apiserver_request_total{
    job="apiserver",
    resource=~"services|pods|endpoints|endpointslices|configmaps|secrets"
  }[5m])
)
```

Compare GET, LIST, and actual watch verbs present in metrics separately. Do not use one counter to infer open watch count. Standard API server metrics lack ServiceAccount or namespace labels for all groupings; use audit logs to supplement attribution.

### 4.2. LIST Latency and Active Long-Running Requests

```promql
histogram_quantile(
  0.99,
  sum by (le, resource) (
    rate(apiserver_request_duration_seconds_bucket{
      job="apiserver",
      verb="LIST",
      resource=~"services|pods|endpoints|endpointslices|configmaps|secrets"
    }[5m])
  )
)
```

```promql
sum by (resource, verb) (
  apiserver_longrunning_requests{
    job="apiserver",
    resource=~"services|pods|endpoints|endpointslices|configmaps|secrets"
  }
)
```

P99 here measures LIST latency distribution over the window and available samples. Long-lived watches must not be interpreted as ordinary read requests with terrible latency. The long-running gauge helps observe streams yet does not cover every request type; verify metric labels/semantics for your exact version. [Kubernetes Metrics Reference](https://kubernetes.io/docs/reference/instrumentation/metrics/).

### 4.3. Queueing and Rejections from API Priority and Fairness

```promql
sum by (flow_schema, priority_level, reason) (
  rate(apiserver_flowcontrol_rejected_requests_total{job="apiserver"}[5m])
)
```

```promql
sum by (flow_schema, priority_level) (
  apiserver_flowcontrol_current_inqueue_requests{job="apiserver"}
)
```

APF can queue or reject requests exceeding a priority level's concurrency capacity. HTTP `429` does not automatically prove the whole control plane is out of CPU; inspect the response source and matching APF metrics. Cross-check queue wait times, API server CPU/memory, and etcd health through operations tooling. [API Priority and Fairness documentation](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/).

Do not raise the application's priority level or concurrency limits at the start. Identify redundant work first; raising concurrency can push pressure onto storage or starve other control loops.

## 5. Query Branch: Find Polling, Health Checks, and Overly Broad Scopes

### 5.1. Common Places Calling the API Repeatedly

| Location | What to check |
| --- | --- |
| Business requests | Are `getServices()`/`getInstances()` or ConfigMap API reads called on every request? |
| Custom schedulers | Interval, task count, multiple initializations, overlapping runs when prior run hasn't finished |
| Health indicators | Does monitoring hitting health trigger listing services on every probe? |
| Catalog heartbeat | Frequency, replica count, and resources queried per tick |
| LoadBalancer supplier | Is caching active, or does each instance selection re-query discovery? |
| Multiple contexts/clients | Is the client truly a singleton, or recreated per request/refresh? |

A pattern to review in custom code:

```java
@Scheduled(fixedRate = 1000)
public void scanCatalog() {
    discoveryClient.getServices().forEach(discoveryClient::getInstances);
}
```

The cost is not merely one Java method call per second. With many services and replicas, if the implementation issues network requests, scanning can trigger many GET/LISTs. Changes must follow real needs: fetch only needed services, use appropriate caches/informers, or remove scans with no consumers.

### 5.2. Narrow Namespaces and Select Resources Intentionally

Example configuration fragment to merge into existing configuration:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - sck-lab
        service-labels:
          discoverable: "true"
```

Selected Services must carry the matching label. Service labels differ from Pod labels. Before narrowing, inventory genuinely needed target services so you do not exclude a valid dependency.

Do not assume every filter reduces server-side load. SpEL filters can run after data is fetched; inspect `requestURI` and measurements. Returning fewer objects also does not guarantee server query cost drops by the same ratio. [Discovery and namespace scope documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

### 5.3. Check Whether Health Indicators Call Discovery

Spring Cloud Commons includes `DiscoveryClientHealthIndicator`, which can call `getServices()` during health checks. If a monitoring system polls health frequently across all Pods, it can generate unexpected load. The fragment below switches the indicator to `probe()` instead of querying the service list directly:

```yaml
spring:
  cloud:
    discovery:
      client:
        health-indicator:
          use-services-query: false
```

`probe()` still depends on the implementation and may still hit the API. Therefore, measure before and after; do not treat this property as a switch guaranteeing zero Kubernetes requests. [Spring Cloud Commons health indicator documentation](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/common-abstractions.html#_health_indicators).

For Kubernetes probes, pick appropriate health groups. Never turn transient API server slowness into liveness failures that restart all containers and reload everything from scratch. If readiness depends on discovery data staying fresh, define a stale threshold and inspect cache age separately rather than running a heavy collection query on every probe.

### 5.4. Catalog Heartbeat Is Not a Kubernetes WATCH Stream

In Spring Cloud Kubernetes 3.3 docs, catalog watch has a heartbeat interval tuned via `spring.cloud.kubernetes.discovery.catalog-services-watch-delay` in milliseconds. When this path is active and update SLAs permit, you can test a longer interval:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        catalog-services-watch-delay: 60000
```

Measure actual network requests per beat; do not infer from the word "watch" that it is a persistent stream sending only deltas. This property does not tune every informer, Configuration Watcher, or SDK reconnect loop. [Catalog watch documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

When raising the interval, verify how fast new endpoints become usable and old endpoints are removed. A setting that cuts load while violating convergence targets has not met the goal.

### 5.5. Cache at the Right Layer with Bounded Staleness

If the LoadBalancer supplier calls discovery over the network too often and lacks appropriate caching, a test fragment might be:

```yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: true
        ttl: 10s
```

`10s` is an illustrative lab measurement value, not an ideal TTL for every system. Confirm the supplier actually uses the cache. If `DiscoveryClient` already caches, adding another layer can keep stale data around longer; custom Caffeine configurations can also alter how TTL is applied. [LoadBalancer caching documentation](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/loadbalancer.html#_spring_cloud_loadbalancer_caching).

Caches need policies for expiration and refresh failures. Using last-known-good data within accepted bounds can work for certain discovery scenarios; never retain Pod IPs or credentials indefinitely just to keep QPS low. Track data age and last successful refresh time.

One synchronization aspect to check is multiple requests seeing an expired cache concurrently and all triggering reloads. Single-flight loading per key, where appropriate, curbs stampedes; it still needs clear timeouts, cancellation, and error handling.

## 6. Watch Branch: Find Reconnect Loops and Collection Reloads

### 6.1. Distinguish Healthy Watches from Watch Churn

| Trace | Interpretation to verify |
| --- | --- |
| Long-lived stream, events arrive when resources change | Likely normal operation |
| Stream closes on a short fixed interval | Read timeout, proxy/mesh/LB timeout, or client lifecycle |
| Every close is followed by a large LIST | Cache re-initialization or relist loop |
| Stream count grows continuously while Pod count is fixed | Clients/informers created repeatedly or never closed |
| Simultaneous reconnects across many Pods | Shared network event, synchronized rollout, or missing jitter |
| `401/403` logged before each reconnect | Credential or RBAC issue, not mere connection instability |
| `410 Gone` logs/events repeat with the same state | `resourceVersion` handling or data reload needs inspection |

Track client creations, watch opens, watch closes, and reasons where SDK/telemetry permits. Never enable logging Secret event bodies to gather these metrics.

### 6.2. Separate Ordinary Request Timeouts from Long-Lived Watches

Connect timeout bounds establishing the connection. Read/request timeout bounds read operations or request duration per HTTP client semantics. A watch, by contrast, is a stream that may emit no events for long periods.

If a short GET timeout is applied to a watch, the client can endlessly close/reopen streams and re-fetch collections. Check the SDK, proxies, service meshes, and load balancers in front of the API server. Never set every timeout to infinity: that masks dead connections and leaks resources too long.

Between Fabric8 and Kubernetes Java Client, properties, units, and client-construction paths differ by version. Check configuration metadata and actually active auto-configuration code; do not invent a QPS/timeout property and assume it took effect. [Spring Cloud Kubernetes configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

### 6.3. Handle `resourceVersion` and `410 Gone`

The server does not retain history for every `resourceVersion` forever. When a version is no longer served, the client must resync state via the SDK mechanism instead of repeating the same stale request infinitely.

An error response can also arrive as an `ERROR` event inside an already-open HTTP `200` stream. Thus, checking HTTP `410` counters alone is insufficient to rule out `resourceVersion` bugs. Inspect client error-handling logs/events and relist counts.

A single `410` followed by a clean resync does not prove an incident. What needs fixing is an error loop, overly broad relists, or many clients resyncing uncontrollably at once. Preserve API snapshot semantics; never increment `resourceVersion` manually as a business counter. [Kubernetes API resourceVersion documentation](https://kubernetes.io/docs/reference/using-api/api-concepts/#resource-versions).

### 6.4. Reuse Informers/Clients with Appropriate Lifecycles

A business request must never instantiate a new client, open a watch, and abandon it. Prefer framework-managed lifecycles; if creating manually, close streams, executors, and HTTP clients promptly via library APIs.

Within one process, consider sharing informers for the same resource/scope if the implementation supports it. Never carelessly share mutable clients across tenants or differing identities just to cut connection counts.

Also distinguish cache-driven resync callbacks from network LISTs: a "resync" timer does not always send a new request. Measure real requests before tuning a resync period to lower QPS.

## 7. Retry Branch: Break Amplification Loops

### 7.1. Classify Errors Before Retrying

| Condition | Policy to consider |
| --- | --- |
| `429` | Inspect response source, honor valid `Retry-After`, apply backoff and budget limits |
| Transient timeout/network error | Bounded, cancellable retry; inspect root cause and load state |
| `5xx` consistent with transient faults | Selective retry within deadline; do not treat every `5xx` identically |
| `401` | Check credentials/audience/expiration and token refresh; do not hammer with failing credentials |
| `403` | Fix RBAC/subject/scope; avoid tight retry loops that never change conditions |
| `404` | Verify name, namespace, and API; retry only when the workflow expects the object to appear |
| `410` on watch | Resync via proper mechanism; do not replay the expired state verbatim |
| Config parse/validation error | Fix the data; rapid retries will not make invalid data valid |

An SDK may keep probing with backoff to recover when external conditions heal. What must be eliminated are tight, unclassified, unbounded retries or loops repeatedly pulling entire collections.

### 7.2. Backoff, Jitter, and Retry Budgets

Algorithmic policy pattern:

```text
after failure k:
  cap = min(max_backoff, initial_backoff × 2^k)
  cooldown = wait duration from valid Retry-After, if present
  delay = cooldown + random(0, cap)

  if error is not retryable: stop the corresponding retry path
  if attempts, deadline, or retry budget exhausted: stop
  if cancelled or interrupted: propagate cancellation upward
  wait delay without blocking critical processing threads
  execute next attempt
```

This is policy pseudocode, not built-in Spring property names. When `Retry-After` exceeds the remaining budget, stop or defer work per design; never truncate the server-requested wait to squeeze in another attempt.

Backoff spreads retries over time; rate/concurrency limits cap resource usage. The two complement each other. Per-Pod limits must also account for total Pod count: if each Pod allows `r` requests/second, total load can approach `N × r`.

Choose one layer to own the retry policy for an operation. If multiple layers still need separate retries, compute total attempts and deadlines to prevent multiplicative amplification as in section 2.3.

### 7.3. Example Retry Bounds When Loading a ConfigMap

For Spring Cloud Kubernetes 3.3 config loading with auto-configured retry, documentation requires `fail-fast` plus supporting dependencies. Example extra dependencies, versions managed by BOM:

```xml
<dependency>
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
```

Fragment illustrating bounded settings:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        fail-fast: true
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 1000
          max-interval: 5000
          multiplier: 2.0
```

Intervals here are in milliseconds; `max-attempts` is total attempts in that retry path. Check auto-configuration conditions and logs to verify which policy the current load path actually uses. [ConfigMap retry documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

This config is not a universal retry controller for discovery, all HTTP calls, and watch reconnects. Nor does it automatically add `429/403` classification, `Retry-After` handling, or jitter as in the pseudocode above. Evaluate each layer separately and avoid an outer retry loop re-running the entire chain.

If exhausting retries fails startup and Kubernetes keeps restarting the container, Pod-lifecycle load can still continue. Fix the underlying error, limit concurrent rollouts, and check probe policies; shrinking `max-attempts` alone will not stop the full loop.

## 8. Choose Load-Reduction Measures Based on Evidence

### 8.1. Priorities During an Active Incident

1. Identify the largest load source and functions whose frequency can be reduced while preserving serving requirements.
2. Pause simultaneous startup waves or non-essential background scans per operational procedure.
3. Fix config/RBAC/credential errors if they drive clear retry storms.
4. Narrow scopes, fix watch lifecycles, or adjust caches/intervals based on measured traces.
5. Monitor both the API and business behavior after each change; scale out gradually once metrics pass.

If a rollout is causing the burst and procedures permit pausing the updating Deployment:

```powershell
kubectl --context $clusterContext -n $appNamespace rollout pause deployment/order-api
```

Pausing does not stop running Pods, cancel in-flight startup tasks, or block retries inside them. Once the faulty condition is resolved, resume per plan:

```powershell
kubectl --context $clusterContext -n $appNamespace rollout resume deployment/order-api
```

Do not restart the entire application to "clear errors" before gathering evidence. Doing so can trigger fresh config loads, lists, and watches simultaneously.

### 8.2. Avoid Duplicate Configuration-Watching Mechanisms

Inventory in-app reload, standalone Configuration Watcher, custom polling, and rollout pipelines. Enabling multiple mechanisms can cause one edit to trigger multiple refreshes and source re-reads on every replica.

Spring Cloud Kubernetes's legacy PropertySource Reload has been deprecated since the 2020.0 release train; that is no reason to add Watcher while keeping all legacy schedules running. Pick one mechanism matching update requirements and verify migration. [PropertySource Reload documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

A standalone Watcher can keep individual apps from watching config sources themselves, yet still incurs fan-out: one change can send refreshes to many instances, each re-reading sources. Multiple Watcher replicas also do not automatically mean only one processes events; verify HA/coordination in your exact release rather than guessing.

Restrict watched namespaces/resources and coalesce consecutive updates if supported. In Watcher 3.3 documentation, notification-eligibility labels and informer filters are distinct concepts; cutting notifications does not necessarily reduce watched data volume. [Configuration Watcher documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

### 8.3. Pick Only the Features Genuinely Needed

If calling Kubernetes Services by DNS and receiving configuration on the next deployment suffices, you can drop unnecessary discovery APIs or watches. If you need Pod-level load balancing, dynamic metadata, or hot refresh, keep that feature with bounded limits and measurable convergence.

Routing discovery through a central component can reduce direct Kubernetes API clients, but introduces a component needing its own HA, capacity, and resilience. It does not make cost vanish.

## 9. Investigation Example from Hypothesis to Fix

Suppose after scaling up to 60 replicas, the API server sees heavy LIST traffic and some `429` responses. Requests mostly use `order-api`'s ServiceAccount. Logs show timeouts and retries.

Initial hypotheses:

| Hypothesis | Verification test |
| --- | --- |
| Business traffic directly triggers LIST | Compare API requests against business RPS; measure on idle Pods |
| Background scan interval is too tight | Temporarily adjust one schedule in canary; inspect periodic request count |
| Watches close continuously | Measure stream opens/closes, post-reconnect LISTs, and timeouts |
| Startup burst | Correlate new Pod timestamps with API requests and retries |

Audit logs show a three-second period even on Pods receiving zero business requests. Inspection finds a custom scheduler scanning services alongside another heartbeat; the app also queries all namespaces. This trace supports the background-query hypothesis and refutes business traffic as the primary source.

Isolated fixes tested: remove the unused scan, narrow to valid namespaces, tune necessary caches/heartbeats, and stagger rollouts. After each step, keep measuring old/new endpoint convergence and config revisions.

The following table is entirely synthetic to illustrate how to record outcomes:

| Metric under identical test conditions | Before | After |
| --- | --- | --- |
| API requests attributed to test identity | 80/sec | 8/sec |
| `429` rate in measurement window | 4% | 0% observed |
| P99 discovery convergence time | 2 sec | 9 sec |
| Serving Pods with right revision | Full | Full |

If the lab contract allows convergence under 15 seconds, this synthetic latency result passes; if under 5 seconds is required, it does not. Never pick a setting solely because QPS dropped. "0% `429` observed" must also state window length and sample count.

## 10. Bounded Verification Practice

Run in a lab or canary cluster with existing telemetry; never try to overload a control plane just to reproduce symptoms.

1. **Baseline:** hold replica count and business load steady; record requests by verb/resource, latency, errors, and stream counts.
2. **Controlled replica scaling:** test two to four replicas if lab resources and quotas allow. Measure idle background load with no business traffic to find the per-Pod multiplier.
3. **One config change:** narrow namespaces or lengthen the period of the exact identified schedule. Hold other factors constant.
4. **One endpoint change:** add or replace a backend in the lab; measure how long all replicas take to discover the new endpoint set and call it cleanly.
5. **One revision change:** update a non-sensitive ConfigMap via the chosen mechanism; inspect individual Pods, beans, and real behavior.
6. **Controlled fault:** use a lab test double/proxy returning transient errors or `429` with a wait header. Observe retry caps, deadlines, jitter, and recovery; never hammer the real API just to induce `429`.
7. **Lifecycle:** test a controlled restart or watch interruption to ensure the fix does not reduce load only while caches stay warm.

Pre-define time, replica, and traffic caps; stop the test if control plane or business metrics breach lab thresholds. Never run a cluster-wide LIST loop script as a measurement tool.

After changes, reopen port-forward to specific Pods if per-replica diagnosis is needed. One request through a Service usually observes only one instance; it does not prove all caches converged.

## 11. Incident Closure Conditions

Conclude only when evidence exists on both sides:

| API / control plane side | Application side |
| --- | --- |
| Request source attributed to the exact component | Endpoint set and service call path are right |
| QPS/LIST cost or watch churn dropped with clear explanation | Convergence time stays within requirements |
| Queueing, latency, and `429` stay acceptable in measurement window | ConfigMaps/Secrets update through the designed lifecycle |
| No repeated retry bursts on permanent errors | Replicas recover after restarts or interruptions |
| Load verified at target replica scale | Stale data is not retained indefinitely to mask broken sync |

The report should include versions, namespace/resource scope, replica count, concrete changes, measurement window, request budget, and remaining limitations. For Secrets, record only revisions or credential-usage outcomes—never secret values.

Keep APF and control-plane protections in their proper role of isolating noisy flows. The goal of Spring Cloud Kubernetes integration is providing needed discovery and configuration with controlled load; dropping metrics by breaking the application's ability to update has not solved the incident.
