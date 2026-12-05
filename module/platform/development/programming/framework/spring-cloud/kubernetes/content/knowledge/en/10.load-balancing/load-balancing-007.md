# Replica List Caching and Pod Eviction Delay

In the **Load Balancing** chapter of the **SPRING_CLOUD_KUBERNETES** module, replica list caching lets an application reuse instance information when selecting a call target. In return, a caller may continue seeing a Pod that is no longer suitable to receive new requests.

A common scenario: Kubernetes has already marked a Pod unready or terminating, yet orders-api still occasionally selects the old address of inventory-api. That symptom must be traced through endpoint status, DiscoveryClient data, cache layers, and instance-selection timing. Looking only at Pod status or reducing a single TTL property is not enough to pinpoint the cause.

This lesson connects DiscoveryClient, Spring Cloud LoadBalancer, RBAC, and Pod health tracking within the module's scope. ConfigMap, Secret, and Configuration Watcher may participate in supplying or updating configuration, but do not by default clear every discovery cache when Pods change.

After this lesson, you will be able to:

- Identify which layers hold the instance list.
- Distinguish cache TTL from Pod eviction delay in target selection.
- Explain why multiple cache layers can keep stale data alive longer than expected.
- Choose cache configuration matching the actual discovery source.
- Measure update milestones without confusing request completion time with target-selection time.
- Coordinate discovery updates with controlled application shutdown.

## 1. What data does the cache actually hold?

In this lesson, “replica list” means the list of instances eligible as targets for a service ID, typically represented as ServiceInstances. It is not the desired replicas count in a Deployment.

Example snapshot for inventory-api:

~~~text
serviceId = inventory-api

[
  instance A -> 10.42.1.21:8080,
  instance B -> 10.42.2.22:8080,
  instance C -> 10.42.3.23:8080
]
~~~

A cache can hold this snapshot so LoadBalancer does not have to rebuild the list from the discovery source on every selection.

Distinguish between these types of data:

| Data type | Example | Controlled by the instance list cache TTL? |
| --- | --- | --- |
| Candidate list | Three addresses of inventory-api | Yes, if in the configured cache layer |
| Business result | Stock count of a product | No |
| DNS resolution | Service name to network address | No |
| HTTP connection pool | Open connections to an address | No |
| Desired replica count | replicas: 3 in Deployment | No |
| Resource state in discovery | Client's local copy of Service, Pod, or endpoint | Has its own update mechanism, not tied to the same TTL by default |

A cache holding three instances does not mean the Deployment always has three ready Pods. Conversely, a Deployment having three Pods does not prove every caller sees all three addresses.

Application-side caches usually live inside each caller process. Two orders-api Pods can hold two different snapshots at the same moment. Refreshing the list on one caller does not prove the remaining callers have converged.

## 2. Sketch the data path before tuning TTL

A direct call flow based on Kubernetes DiscoveryClient can be illustrated as:

~~~mermaid
flowchart LR
    K["Kubernetes API: Service, Pod, endpoint"] --> D["Internal DiscoveryClient state"]
    D --> S["Supplier retrieving instance list"]
    S --> C["LoadBalancer cache if enabled"]
    C --> L["Select an instance"]
    L --> H["HTTP client sends request"]
~~~

The boxes represent responsibilities to inspect; not every implementation has the exact same set of independent layers shown.

In an HTTP discovery architecture, intermediate components exist as well:

~~~text
Kubernetes API
  -> Discovery Server and server's internal state
  -> HTTP DiscoveryClient in calling application
  -> additional cache if enabled
  -> LoadBalancer supplier and cache
  -> instance selection
~~~

If the server's HTTP output is already stale, disabling the LoadBalancer cache on the caller only makes the caller re-read the stale source more frequently.

Also identify the load-balancing target:

| Call path | Where to observe when a Pod leaves the system |
| --- | --- |
| Selecting instances directly from DiscoveryClient | Endpoint list visible to caller and selected target |
| Calling DNS of a ClusterIP Service | Endpoints and networking layer traffic forwarding behavior |
| Integrated Kubernetes LoadBalancer in SERVICE mode | Service-level target and downstream forwarding layer |
| Through gateway or service mesh | Both application target selection and involved intermediate layers |

An in-JVM instance-list TTL does not directly control DNS caches or the entire Kubernetes dataplane.

In the lab section, assume orders-api uses Spring Cloud LoadBalancer to pick inventory-api endpoints directly. Do not use timings from this path to assume every Service or gateway architecture exhibits identical latency.

## 3. “Pod eviction” is a sequence of milestones

When a Pod stops taking new traffic, distinguish at least these stages:

1. A signal appears indicating it should stop receiving new requests.
2. Kubernetes publishes the corresponding endpoint state.
3. DiscoveryClient observes the change.
4. The effective list in LoadBalancer no longer offers that Pod for selection.
5. Previously started requests complete or fail.
6. The process and Pod terminate.

These milestones do not necessarily happen simultaneously or in a strict sequential order across all components. For instance, a process might exit before a disconnected caller updates its discovery view.

With EndpointSlice, a terminating endpoint may remain present in the object rather than disappearing immediately. Kubernetes publishes conditions such as ready, serving, and terminating for consumers to handle. Not seeing an address vanish from YAML is not the sole criterion for whether it is still eligible for new traffic. [Kubernetes Pod termination flow](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/), [EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Illustrative excerpt:

~~~yaml
addresses:
  - 10.42.2.22
conditions:
  ready: false
  serving: true
  terminating: true
~~~

This example depicts a terminating endpoint that may still serve to finish in-flight work. Do not assume every DiscoveryClient interprets all those conditions identically. Check your application's implementation and version.

The include-not-ready-addresses property affects whether unready addresses are included. If the goal is business calls to ready instances, do not enable it merely to avoid an empty list. Also check whether the Service uses publishNotReadyAddresses or special endpoint publishing settings. [Spring discovery properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html), [Kubernetes EndpointSlice](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

## 4. TTL is not a system-wide Pod eviction deadline

### 4.1. TTL bounds a cache entry, not Pod state

TTL answers the question: “How long may an entry written to the cache be reused under the expiration policy?”

It does not directly answer:

- How long Kubernetes takes to detect readiness changes?
- Is DiscoveryClient receiving updates?
- Is an upstream source returning a stale snapshot?
- Did a request already select the Pod before the cache refreshed?
- Have other callers stopped holding that address?

Cache TTL expiration also does not mean a network request fires at that exact instant. Fetching a new list may happen on the next access or according to the active implementation's refresh mechanism.

### 4.2. A timeline with an extra cache layer

Suppose the LoadBalancer cache keeps the list for 15 seconds, written at t = 0. These numbers are illustrative, not benchmark data.

| Time | Event |
| --- | --- |
| t = 0 | LoadBalancer cache receives list A, B, C |
| t = 2 | B's endpoint is observed as no longer ready |
| t = 4 | Caller's DiscoveryClient already returns list A, C |
| t = 10 | LoadBalancer can still use unexpired snapshot A, B, C |
| t = 15 | Cache entry reaches expiration |
| t = 16 | An access fetches list A, C from the updated source |

In this example, discovery was fresh as of t = 4, yet a downstream cache layer held stale data for an extra window.

Changing TTL to 5 seconds can shrink the wait attributable to that layer. It does not automatically pull t = 2 or t = 4 back to t = 0.

### 4.3. Cache refilled with stale data

Suppose LoadBalancer TTL is 10 seconds, while the discovery source updates only at t = 12:

| Time | Discovery source | LoadBalancer cache |
| --- | --- | --- |
| t = 0 | A, B, C | Loads A, B, C |
| t = 2 | Does not yet reflect B's change | Still holds A, B, C |
| t = 10 | Still returns A, B, C | Expires and reloads A, B, C |
| t = 12 | Switched to A, C | Newly reloaded entry still contains B |
| t = 20 | A, C | Next access can load A, C |

Expiration at t = 10 failed to remove B because upstream was not fresh yet. The stale-data window measured from t = 2 can exceed a single LoadBalancer TTL.

This is why a single TTL value cannot serve as an end-to-end latency guarantee. If upstream stalls out of sync for long periods or retains stale data on error, there is no basis to promise a finite bound from downstream cache configuration alone.

### 4.4. An analytical model, not a guaranteed formula

For a simple update path, delay can be decomposed as:

~~~text
Delay to stop selecting endpoint
  ≈ time to detect and publish change
  + time for discovery to reflect change
  + time downstream snapshots remain in use
  + time until next selection or observation
~~~

Components can overlap. Only when you understand each layer's update mechanism can you use this model for latency budgeting.

## 5. Configuring Spring Cloud LoadBalancer cache

### 5.1. Enabling cache with an explicit expiration

A configuration for comparison in a lab environment:

~~~yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: true
        ttl: 5s
        capacity: 256
~~~

The 5s value is an experimental choice. Do not treat it as a universal recommendation for all systems.

Spring Cloud Commons documentation describes TTL measured from entry write time, a default of 35s, and an initial capacity of 256 in the standard setup. Verify your version, provider, and effective configuration before applying those numbers in analysis. [Spring Cloud Commons properties](https://docs.spring.io/spring-cloud-commons/reference/configprops.html).

Concepts to understand accurately:

| Property | Meaning to check | Misconception |
| --- | --- | --- |
| enabled | Whether the configured LoadBalancer cache mechanism is active | Disables all caches in discovery and HTTP |
| ttl | Entry lifetime in the corresponding cache layer | Maximum time for every caller to evict a Pod |
| capacity | Initial capacity in the standard configuration | Maximum discovered Pods or hard memory cap |

A single entry can hold an entire list of multiple instances. Do not use capacity to tune backend replica counts.

### 5.2. Disabling the extra cache layer to measure impact

~~~yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: false
~~~

This configuration is useful when comparing against a DiscoveryClient that already maintains and synchronizes its own state. Verify the effective supplier actually follows this setting, especially when custom beans or cache managers exist.

LoadBalancer documentation advises avoiding redundant caching when DiscoveryClient already caches. What must be decided is which layer owns list retention and what freshness the application needs, not disabling caches everywhere. [Spring Cloud LoadBalancer cache](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

Disabling the extra cache does not mean every instance selection triggers a Kubernetes API query. With implementations keeping internal state, DiscoveryClient calls may read that locally watched state.

Do not use ttl: 0s as a substitute for enabled: false. How zero duration is interpreted can depend on provider and configuration; when an explicit toggle property exists to disable a mechanism, use that property and verify the result.

### 5.3. Caffeine can change the config you think is active

If using Caffeine and specifying a custom specification, the specification can override global TTL and capacity settings. [LoadBalancer cache provider docs](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

Misleading example:

~~~yaml
spring:
  cloud:
    loadbalancer:
      cache:
        ttl: 5s
        caffeine:
          spec: expireAfterWrite=30s,maximumSize=256
~~~

Do not conclude the system uses 5 seconds solely from the ttl line. When this Caffeine specification takes effect, the duration specified there is 30 seconds.

When intentionally using Caffeine, keep a consistent configuration, for example:

~~~yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: true
        caffeine:
          spec: expireAfterWrite=5s,maximumSize=256
~~~

This snippet applies only to applications that have Caffeine and use its corresponding provider. maximumSize limits cached entries per cache policy, not Pods within each list.

## 6. Update layers easily overlooked

### 6.1. Internal DiscoveryClient state

A Kubernetes-based implementation can maintain resource data via list/watch, informers, or equivalent sync mechanisms. The API having fresh data does not prove internal state on every caller is already fresh.

When in doubt, compare simultaneously:

- Endpoint state read directly from the Kubernetes API.
- The list returned by the caller's own DiscoveryClient.
- The candidate list LoadBalancer is actually using.

If the first two layers already differ, lowering LoadBalancer TTL only tunes downstream of a synchronization issue.

Properties cache-loading-timeout-seconds and wait-cache-ready relate to discovery data initialization in documented implementations. They are not Pod eviction TTLs during steady-state execution. [Spring Cloud Kubernetes properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

### 6.2. HTTP discovery and response caching

When using Discovery Server, measure both server and caller sides. The server may already reflect a change while the client or an intermediate layer still holds a cached response; the opposite can also occur if the server has not synced yet.

Spring Cloud Kubernetes documentation describes cacheable discovery client options added starting in the 5.0 line, with cacheable.reactive.enabled and cacheable.blocking.enabled under discovery. Use them only when your project's implementation and version support them. These options are a separate layer from loadbalancer.cache.enabled. [Cacheable discovery client](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Do not assume LoadBalancer TTL also configures expiration for a Spring Cache or HTTP response cache.

### 6.3. Catalog watch and change events

Catalog polling or heartbeat intervals can assist change detection as configured. However, an emitted event does not prove every custom cache subscribed and evicted the right key.

If a design relies on event-driven invalidation, verify the full chain: change detection, event emission, receiver, invalidated key, and next list fetch. Do not change catalog-services-watch-delay and assume it is the TTL for all of discovery. [Catalog services watch](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 6.4. Health-check suppliers or custom suppliers

A health-check supplier can hold state and run on its own check cadence. A custom supplier might store lists in a variable, use a separate timer, or retain stale data when upstream fails.

Standard cache properties do not automatically govern every cache created in application code. Document the active supplier pipeline before assuming a configuration change took effect.

In pipelines with per-request filters, never cache a filtered result built for one specific request and accidentally reuse it for another. Caching the source list and filtering candidates by context are two responsibilities to keep cleanly separated.

## 7. Designing measurements that distinguish root causes

Suppose inventory-api has three Pods A, B, C and you want to measure evicting B once it is no longer eligible for new traffic.

Use a dedicated lab namespace, target a specific Pod, and record both its UID and IP. A Pod name or IP may reappear in another lifecycle; UID avoids confusing old and new instances.

### 7.1. Choosing observation milestones

| Milestone | Meaning |
| --- | --- |
| T0 | Change request sent or drain signal issued |
| T1 | First time the observer sees the endpoint no longer ready or eligible |
| T2 | First time DiscoveryClient is observed dropping that instance |
| T3 | First time the caller's effective list is confirmed free of that candidate |
| T4 | Target-selection timestamp of a specific request |
| T5 | Completion timestamp of that request |

T1 and T2 in a polling loop are **observation** timestamps, not automatically the true change timestamp on the source system. Sampling intervals and network latency introduce error bounds.

T4 does not equal T5. A request started before endpoint eviction can finish afterward without proving a faulty new selection occurred.

With multiple callers, record the caller identifier too. If you measure only one orders-api Pod, conclusions apply only to that Pod and observation window.

### 7.2. Minimal data to collect

A useful tracking record might contain:

~~~text
observedAt
callerPodUID
serviceId
backendPodUID or endpoint to correlate
endpointReady / endpointTerminating if available
candidate list or list fingerprint
requestId
attemptNumber
selectedAt
completedAt
outcome or error type
~~~

This is a schema designed by the application or test harness, not a default Spring Cloud Kubernetes log format.

Synchronize clocks across machines or note clock skew when comparing timestamps. To measure intervals within one process, use a monotonic clock; UTC timestamps correlate events across sources.

You do not need to log all annotations, Secrets, or request payloads to measure endpoint eviction. Keep only the identifiers and states needed for measurement.

## 8. Observing Kubernetes and DiscoveryClient

### 8.1. Recording source Pods and endpoints

The following commands are for learners to run in an authorized lab cluster. This lesson does not assume they have already been executed.

~~~powershell
kubectl -n shop-demo get pods -l app=inventory-api -o wide
kubectl -n shop-demo get endpointslices -l kubernetes.io/service-name=inventory-api -o yaml
~~~

A Service can have multiple EndpointSlices. Inspect all related slices and check targetRef, addresses, ports, and conditions; do not inspect only an object matching the Service name.

A short sampling loop can print observation timestamps and states:

~~~powershell
1..20 | ForEach-Object {
    $snapshot = kubectl -n shop-demo get endpointslices -l kubernetes.io/service-name=inventory-api -o json | ConvertFrom-Json
    $observedAt = [DateTimeOffset]::UtcNow.ToString("o")

    foreach ($slice in $snapshot.items) {
        foreach ($endpoint in $slice.endpoints) {
            [pscustomobject]@{
                ObservedAt = $observedAt
                Slice = $slice.metadata.name
                ResourceVersion = $slice.metadata.resourceVersion
                Addresses = ($endpoint.addresses -join ",")
                PodName = $endpoint.targetRef.name
                PodUID = $endpoint.targetRef.uid
                Ready = $endpoint.conditions.ready
                Serving = $endpoint.conditions.serving
                Terminating = $endpoint.conditions.terminating
            } | ConvertTo-Json -Compress
        }
    }

    Start-Sleep -Seconds 1
}
~~~

Timestamps are recorded when the observer machine receives and processes the snapshot. resourceVersion identifies resource versions, not a timestamp directly convertible into milliseconds.

Each loop iteration also takes command execution time, so actual cadence is not exactly one second. Keep sampling bounded to experiments; do not replicate high-frequency polling loops across the whole cluster for routine monitoring.

### 8.2. Reading snapshots from inside the caller

An internal diagnostic component can log the list returned by DiscoveryClient:

~~~java
package com.example.orders;

import java.time.Instant;
import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Component;

@Component
public class DiscoverySnapshotProbe {

    private static final Logger log =
            LoggerFactory.getLogger(DiscoverySnapshotProbe.class);

    private final DiscoveryClient discoveryClient;

    public DiscoverySnapshotProbe(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public void printSnapshot(String serviceId) {
        List<String> candidates = discoveryClient.getInstances(serviceId)
                .stream()
                .map(instance -> instance.getInstanceId() + "@"
                        + instance.getHost() + ":" + instance.getPort())
                .sorted()
                .toList();

        log.info("discoverySnapshot observedAt={} caller={} service={} candidates={}",
                Instant.now(),
                System.getenv().getOrDefault("HOSTNAME", "unknown"),
                serviceId,
                candidates);
    }
}
~~~

The example requires Java 17+ and an application with DiscoveryClient configured. Invoke the probe in a controlled diagnostic context; do not place this blocking call on the WebFlux event loop.

The probe reads only DiscoveryClient output. It does not prove the effective list after every supplier and LoadBalancer cache is identical. When measuring T3 or selected targets, add observation points at the supplier chain or LoadBalancer lifecycle appropriate for your version.

Adding a probe can also trigger discovery access or warm caches earlier. Keep measurement methods consistent across runs and note this effect when interpreting results.

### 8.3. Checking permissions and update channels

For a caller reading the Kubernetes API directly, verify the right ServiceAccount and read permissions required by the implementation, including list/watch on the active endpoint source. For EndpointSlice, the API group is discovery.k8s.io.

~~~powershell
$callerIdentity = "system:serviceaccount:shop-demo:orders-discovery-reader"

kubectl auth can-i list endpointslices.discovery.k8s.io -n shop-demo --as=$callerIdentity
kubectl auth can-i watch endpointslices.discovery.k8s.io -n shop-demo --as=$callerIdentity
kubectl -n shop-demo logs deployment/orders-api --tail=100
~~~

The person running --as needs appropriate impersonation rights. Beyond RBAC, check API connection errors, broken watches, reconnects, and cache init or sync errors.

Do not grant Secret read permissions to fix an EndpointSlice watch error. Added permissions must match the resource, verb, and namespace actually missing.

## 9. Comparing configurations via a controlled experiment

### 9.1. Preparing identical starting conditions

Hold the following constant across runs:

- Same application and library versions.
- Same service ID, namespace, and endpoint source.
- Explicitly recorded backend and caller replica counts.
- Same load generation and data collection methods.
- Same readiness and shutdown mechanics.
- No unintended changes to other caches outside the experiment scope.

Before each run, verify the caller sees all ready instances and the cache under test is active. If you do not warm the cache in cache-enabled runs, the test may miss the exact stale-list condition you intended to examine.

### 9.2. Choosing variations aligned with the goal

Three configurations can be compared:

| Run | Extra cache in LoadBalancer | Purpose |
| --- | --- | --- |
| A | Disabled | Estimate remaining latency in the discovery source and other layers |
| B | TTL 5s | Observe the impact of an intentionally short expiration |
| C | TTL 20s | Compare behavior with a longer snapshot retention period |

Numbers are experimental test values, not default operational targets.

When testing Pod deletion, select a specific Pod in the lab environment and allow normal termination:

~~~powershell
$retiringPod = "inventory-api-REPLACE_WITH_POD_NAME"
kubectl -n shop-demo delete pod $retiringPod --wait=false
~~~

Replace the placeholder with the Pod whose UID was recorded. This command alters workloads when executed; do not run it against serving environments outside the experiment scope.

Deleting a Pod and failing readiness are two distinct scenarios. Do not merge their timings into one combined delay without recording the trigger. ReplicaSet may also create a replacement Pod while you observe.

### 9.3. Measuring selection and outcomes in two streams

The first stream records source states and snapshots. The second stream sends continuous requests at a controlled rate through the caller.

The backend should return the Pod identifier in the test endpoint or log it alongside a request ID. Record errors, start timestamps, completion timestamps, and attempt numbers. Recording only successful responses drops failed attempts that selected a stale Pod and could not connect.

Do not use retries to hide errors in initial runs measuring cache impact. If the system mandates retries, log each attempt separately to distinguish “first attempt picked stale address” from “request eventually succeeded.”

### 9.4. Interpreting results

Suppose illustrative results show:

| Observation | Hypothesis to verify next |
| --- | --- |
| T1 and T2 are close, T3 is noticeably later when cache is enabled | Post-discovery cache may contribute significant delay |
| T2 is consistently late across all three runs | Inspect discovery source and sync channel |
| T3 is fresh yet responses still arrive from old Pod | May be in-flight requests or another routing layer |
| Only one caller still uses old Pod | Compare snapshot, config, and update connectivity of that caller |
| Cache disabled yet data stays stale for a long time | Search for upstream cache or sync errors |

These are diagnostic leads, not conclusions from one log line. Repeat sufficiently, vary trigger timing relative to cache population, and inspect latency distributions. One lucky run cannot represent the worst case right after a stale snapshot was reloaded.

If the sampling interval is one second, do not report results with millisecond precision as if the source were watched continuously.

## 10. Coordinating caching with graceful application shutdown

Shrinking the stale-address window and shutting down applications cleanly solve two different parts of the same event.

An intentional shutdown normally requires:

1. Making the workload ineligible for new selection.
2. Letting that signal propagate to routing and discovery components.
3. Completing in-flight requests.
4. Stopping the process within the grace period allowed by Kubernetes.

If the process closes its port immediately while a caller still holds an old address, callers may hit connection errors. If the process keeps accepting new requests indefinitely, draining never finishes.

Example Spring Boot configuration:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

And an illustrative Pod spec excerpt:

~~~yaml
spec:
  terminationGracePeriodSeconds: 40
~~~

These are values for analysis, not guarantees that every request will finish. timeout-per-shutdown-phase is a per-phase shutdown timeout, not a discovery TTL or an implicit total cap across all shutdown steps. How the web server stops accepting new requests must also be checked against the active server. [Spring Boot graceful shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

The Pod's grace period must also cover pre-exit tasks, including preStop if configured. Do not allocate the entire grace period to a sleep step and expect the application to retain that full window to drain requests. [Pod termination and preStop](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

A fixed preStop delay does not by itself prove every caller refreshed discovery. If using a wait window to aid state propagation, measure actual delay, clarify whether the app accepts or rejects requests during that window, and still budget for variance.

Graceful shutdown primarily handles process exit and already-accepted requests. It does not remotely flush caller caches, nor does it force every call using a stale address to succeed.

## 11. Choosing policies by need, not just by smallest TTL

| Goal | Potentially suitable option | Trade-off to measure |
| --- | --- | --- |
| Avoid redundant snapshot retention | Rely on discovery's update mechanism, drop extra cache where suitable | Load and cost per list fetch from discovery |
| Reduce list rebuilds or fetches | Keep cache with explicit expiration | Window of stale list usage |
| Evict endpoints quickly on state change | Check sync and supported event-driven invalidation | Reliability of event channel and disconnect behavior |
| Retain availability during temporary discovery failure | Define explicit stale-data policy if supported | Risk of choosing unusable addresses |
| Reduce errors during rollouts | Coordinate readiness, list updates, and draining | Rollout duration, headroom resources, and in-flight work |

A small TTL shortens snapshot retention slightly, but can raise delegate accesses, HTTP discovery calls, or list-construction overhead. Kubernetes API load impact depends on whether delegates read internal state or query the API directly.

With many callers and service IDs, synchronized expirations can create bursts of re-fetching. Measure at the layer actually bearing the load, rather than counting only business requests.

If considering retaining stale data on errors, specify which states are acceptable and for how long. Never let a temporary resilience fallback turn into indefinite stale-list retention without operational alerts.

Changing TTL via ConfigMap also does not guarantee running cache managers and suppliers reconfigure immediately. Check bean lifecycle, configuration reload behavior, and the active refresh mechanism. Configuration Watcher only makes sense inside an explicitly designed update flow; do not assume it manages instance caches by default.

## 12. Diagnosing by where the list lags

| Symptom | What to inspect | What not to jump to concluding |
| --- | --- | --- |
| Pod unready yet endpoint still treated as eligible | Probes, Service, endpoint conditions, observation timing | LoadBalancer cache is definitely broken |
| API is updated yet DiscoveryClient holds old address | Sync, watch permissions, connectivity, upstream caches | Lowering downstream TTL will cure the whole problem |
| DiscoveryClient dropped address yet LoadBalancer still selects it | Active supplier, extra cache, Caffeine config | Kubernetes has not evicted the Pod yet |
| No longer chosen for new calls yet responses still arrive | Earlier in-flight requests, processing time, retries | A new selection happened after endpoint eviction |
| Disabled standard cache yet behavior unchanged | Custom beans, other caches, effective config | Property is definitely ignored by framework |
| Only a few callers converge slowly | Per-process version, config, and individual state | Whole system must be restarted |
| New Pod ready yet not selected | Snapshot retention window and candidate criteria | New Pod is malfunctioning |
| No errors yet old Pod still picked | Backend still serving, retries, or drain behavior | List is completely fresh |

Do not treat “restarting the caller fixed it” as sole evidence of a cache bug. A restart can simultaneously re-establish watch connections, load new config, and rebuild multiple beans.

If you temporarily lower TTL to reduce operational impact, still find where data went stale. A mitigation that reduces error counts does not prove the root cause was resolved.

## 13. Criteria for completing the analysis

You understand and control the scenario when you can demonstrate:

- Whether the live call path picks endpoints directly or routes through a Service target.
- Which layers hold the list and how each layer updates.
- Effective TTL, cache provider, and configuration verified against the version.
- Discovery update permissions and network paths working properly.
- Endpoint state-change time, discovery update time, and caller stop-selecting time separated.
- Results include caller ID, instance ID, and necessary per-attempt details.
- In-flight requests separated from new selections.
- Experiments document sampling error and observation scope limits.
- Shutdown policy aligned with propagation latency and active work.
- Decisions to keep or drop extra caches backed by measured data.

Good configuration is not merely a tiny TTL. It lets you explain at which layer an address went stale, for how long, which caller still used it, and what mechanism returns the system to a valid target list.
