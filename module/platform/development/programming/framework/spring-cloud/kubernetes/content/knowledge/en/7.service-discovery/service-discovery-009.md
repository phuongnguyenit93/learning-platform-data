# List Update Strategies and Change Detection Latency

## 1. Objectives and real-world scenario

In the **Service Discovery** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains how instance lists keep up with Kubernetes changes and why an application can continue selecting an old address after a Pod's state has changed.

Running scenario: the `checkout` application calls `inventory` in the `shop` namespace. When replicas scale up, a new version rolls out, or a Pod loses readiness, the caller needs to use the right set of instances. The practical question is: **where does the change appear first, which layer updates later, and how long until new requests use the new results?**

After this lesson, you will be able to:

- Distinguish the endpoint list in Kubernetes, the output of `DiscoveryClient`, and the list LoadBalancer actively uses.
- Compare polling, Kubernetes watch, and caching by latency, cost, and recovery behavior.
- Estimate a latency budget and measure each stage rather than inferring it from a single configuration property.
- Select a mechanism based on namespace scope, RBAC permissions, and actual call-path needs.

This lesson focuses on updating service lists. ConfigMaps, Secrets, and Configuration Watcher belong to the broader module context; updating configuration resources does not mean the instance list has been refreshed.

## 2. Three lists to distinguish

Suppose Kubernetes already has three serving addresses for `inventory`, yet `checkout` only sees two. Before changing configuration, identify which list you are observing.

| Observation layer | Visible data | Question to answer |
| --- | --- | --- |
| Kubernetes API | Service and corresponding EndpointSlice or Endpoints | Have the new address and serving conditions appeared yet? |
| Spring DiscoveryClient | `getInstances("inventory")` | Which instances does this specific client return at call time? |
| LoadBalancer and HTTP path | Instance set supplied by the supplier, chosen address, active connections | Where are new requests actually going? |

The Service name stays the same when replicas change. Comparing only names from `getServices()` misses changes to instance addresses or ports. You need to observe both `getInstances(serviceId)` output and the request path.

```mermaid
flowchart LR
    P["Pod and readiness"] --> K["Service + EndpointSlice"]
    K --> D["DiscoveryClient / client data"]
    D --> S["ServiceInstanceListSupplier"]
    S --> L["LoadBalancer selects instance"]
    L --> H["HTTP request and connection pool"]
```

The diagram depicts a call path where the application selects Pod endpoints directly. If the application calls a Service via DNS and ClusterIP, traffic forwarding happens inside Kubernetes; measure that corresponding path instead.

In a concrete system, also map where caches live and where connections to the API server exist. Do not assume every `getInstances()` call makes a new network query, nor assume every implementation holds data the same way.

## 3. When is an address eligible to serve?

A newly created Pod is not necessarily ready to receive traffic. Readiness represents serving capability, while liveness helps detect conditions requiring a container restart. Probe intervals, timeouts, and success/failure thresholds all contribute to the time before status updates. See the [Kubernetes guide on readiness and liveness probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

EndpointSlice includes `ready`, `serving`, and `terminating` conditions. An IP address merely existing in a resource is not enough to conclude it should be selected for new requests; examine serving conditions. A Service with `publishNotReadyAddresses: true` also behaves differently from a standard Service. See [EndpointSlice endpoint conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Break changes into separate categories for measurement:

| Change | Starting milestone to record | Outcome to observe |
| --- | --- | --- |
| Scaling up replicas | When the scale request is accepted | New endpoint becomes eligible, client sees new address, requests reach new replica |
| Readiness failure | When backend starts becoming unready | Endpoint is no longer eligible and caller excludes it from selection set |
| Rolling update | When rollout begins and at each Pod transition | Old addresses are gradually replaced and new addresses appear |
| Pod termination | When termination begins | Stop selecting for new requests and drain in-flight requests per policy |
| Node or network failure | When the failure actually starts, if determinable | Failure detection, control-plane update, and caller-side error handling |

Waiting for scheduling or image pulls belongs to creating new capacity. It is distinct from how long it takes a client to detect an updated EndpointSlice. Reporting the two intervals separately prevents optimizing the wrong layer.

## 4. List update strategies

### 4.1. Polling: scheduled re-reads

Polling periodically reads current state and compares against the prior snapshot. This makes experiments easy to reproduce, though there is always a wait gap between reads.

Suppose consecutive reads start `P` seconds apart, each read retrieves fresh data instantaneously without retries, and changes arrive independently of the schedule:

```text
0 <= wait time for next read < P
expected wait time approximately P / 2
```

This is a budgeting model. With a `fixedDelay` schedule, task execution time is added before the next run; slow queries make the interval between observations longer than the delay value.

Self-calculation example: a 12-second period makes a change visible after 0.2 seconds if it arrives right before a read, or nearly 12 seconds if it arrives right after one. A fast single measurement does not guarantee every change will be that fast.

When designing polling, answer:

- Does each run read the entire catalog or only needed services?
- If the previous read has not finished, does the next one skip, queue, or overlap?
- When a query fails, do you keep the old snapshot, return an error, or report insufficient data?
- Do caller replicas start simultaneously and query in lockstep?

Jitter spreads query times across replicas. However, that random offset must be included in observed latency; it does not make data fresher on its own.

### 4.2. Kubernetes watch: receiving change streams

The Kubernetes API supports watches to push changes over an event stream. The standard pattern takes an initial snapshot via LIST, records `resourceVersion`, and then WATCHes from that version. If required history is no longer retained and the server returns `410 Gone`, the client must re-list current state and re-establish the watch. See [Kubernetes API: efficient detection of changes](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

Watch avoids waiting a full polling cycle while the connection is healthy. Still, events must traverse the network, processing queues, and consumer layers before affecting requests.

If an implementation uses an informer or watch-backed cache, determine:

1. **Startup:** does it wait for the initial snapshot before advertising discovery readiness?
2. **Updates:** do add, update, and delete operations produce thread-safe read snapshots?
3. **Recovery:** when disconnected, how does the client reconnect and resynchronize?
4. **Observability:** how do you tell whether data was recently confirmed by the source or retained from before an error occurred?

Do not assume the term "resync" in a library means re-fetching everything from the API. Check the exact library and version's behavior before treating it as a freshness guarantee.

If aggregating multiple EndpointSlices for a Service yourself, avoid double-counting addresses while slices transition. Kubernetes notes that an endpoint can temporarily appear in multiple slices and expects consumers to aggregate accordingly in the [EndpointSlice guide](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

### 4.3. Cache TTL: bounding reload frequency

A cache retains results to share across many requests. TTL is an expiration policy at one layer; it does not generate fresher information in the layer below.

Design example: a caller-side cache expires after 8 seconds, yet the upstream source still holds the old address. On reload, the cache may hold that old address for another interval. Lowering TTL only helps if reloading can actually fetch a newer snapshot.

Distinguish four things:

- **Expiration:** the cached entry is no longer valid under the cache policy.
- **Reload:** an operation to fetch another snapshot has occurred.
- **Fresh source:** the returned snapshot actually reflects the change being observed.
- **Adoption:** the instance-selection layer uses that snapshot for new requests.

With on-demand caches, expiration does not mean a background task immediately fetches a new list. The next request must still trigger the read and wait according to the cache's design.

### 4.4. Combining strategies by layer

One design uses a watch for source data, immutable snapshots for reader threads, and a short cache on the consumer side. Another design uses Service DNS to reduce the number of discovery components inside the application.

| Strategy | Advantage | Cost or edge case to handle |
| --- | --- | --- |
| Polling | Easy to reproduce and compare snapshots | Wait gap, periodic query load, delayed schedules |
| Watch | Event-driven reaction when connection is stable | Initial snapshot, reconnect, resync, queueing |
| Cache TTL | Reduces list fetches along the request path | Stale data during TTL, reloads from an already stale source |
| Service DNS/ClusterIP | Application calls a stable name | Must measure Kubernetes forwarding path and actual connections |

This is an architectural decision table. Not every row corresponds to a built-in toggle in every Spring Cloud Kubernetes starter.

## 5. Spring Cloud Kubernetes catalog watch

The 3.3 documentation describes catalog watch emitting a scheduled heartbeat, requiring `@EnableScheduling`. The `spring.cloud.kubernetes.discovery.catalog-services-watch-delay` property is in milliseconds, defaulting to `30000`; it can be disabled with `spring.cloud.kubernetes.discovery.catalog-services-watch.enabled=false`. See [Spring Cloud Kubernetes 3.3 DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

Spring's catalog heartbeat and Kubernetes API WATCH play different roles. A scheduled heartbeat does not prove every cache has been invalidated, nor is it an HTTP health check against each Pod.

When reducing delay from 30 seconds to 3 seconds, a reasonable expectation is that the scheduled task triggers more often if not blocked. From that alone, you cannot conclude:

- Broken Pods are detected within at most 3 seconds from failure start.
- Every `getInstances()` bypasses caches and queries the API server directly.
- LoadBalancer drops old addresses the moment a heartbeat fires.
- In-flight requests or established connections automatically migrate to another Pod.

To understand an integration path, trace who emits the event, who listens to it, who updates the snapshot, and who invalidates the cache. Observing an event only confirms one leg of that chain.

HTTP DiscoveryClient also puts a Discovery Server between the application and the Kubernetes API. The docs require configuring the catalog watcher on both sides; discovery scope must be configured properly on the server side. See the [HTTP client section in the DiscoveryClient guide](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

This lesson uses the 3.3 branch as a configuration reference point without claiming it is the latest version. Projects on another branch should check matching documentation and a compatible BOM. The cacheable DiscoveryClient mechanism introduced in 5.0 is an extra layer that may appear; do not retroactively assume its behavior applies to 3.3.

## 6. Building a latency budget

### 6.1. Naming milestones

| Milestone | Meaning |
| --- | --- |
| `t0` | Backend actually changes serving capacity or experiment begins |
| `tK` | Tool sees required endpoint state in the Kubernetes API |
| `tD` | Caller-side probe first sees the matching instance set from DiscoveryClient |
| `tL` | LoadBalancer's candidate set reflects the change |
| `tR` | New requests exhibit the expected outcome on the live call path |

```text
L_control   = tK - t0
L_discovery = tD - tK
L_selection = tL - tD
L_request   = tR - tL
L_total     = tR - t0
```

Without instrumentation for `tL`, report `tR - tD` only as the remaining segment's latency; do not attribute all of it to caching. Timestamps from observation tools also include sampling intervals and log-write delays.

### 6.2. Calculation example

Suppose an illustrative model has sequential stages:

- Readiness detection and endpoint update: about 4 seconds.
- Scheduled data fetch wait: up to about 3 seconds.
- Consumer-side cache holding old snapshot: up to about 6 seconds.
- Wait until next test request: up to about 1 second.

```text
L_total ≈ 4 + 3 + 6 + 1 = 14 seconds
```

These numbers are chosen for calculation, not Kubernetes or Spring defaults. Real stages may overlap; slow queries, retries, and dropped connections can also make the total larger. Addition gives an initial budget under the stated conditions.

If the target is under 8 seconds, reducing the schedule from 3 to 1 second alone is not enough. You must address the 6-second component, readiness detection speed, or the choice of discovery path.

### 6.3. Measuring additions and removals separately

Slow detection of added replicas wastes new capacity. Slow removal of failing addresses causes failed requests. Measure both goals separately:

```text
L_add    = time caller can use new endpoint - time new endpoint becomes eligible
L_remove = time caller stops choosing old endpoint - time old endpoint is no longer eligible
```

Not seeing requests hit the old address for 10 seconds does not prove it was removed from the selection pool. Traffic may be too low or selection probability small. To be sure, inspect the supplier snapshot or instance-selection decision logs.

## 7. Illustrative configuration and RBAC

Assume the application uses a discovery starter accessing the Kubernetes API directly, such as `spring-cloud-starter-kubernetes-fabric8`, with dependencies managed by your project's BOM. This is only the configuration relevant to the lesson, not a full application config.

```yaml
spring:
  application:
    name: checkout
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - shop
        use-endpoint-slices: true
        catalog-services-watch:
          enabled: true
        catalog-services-watch-delay: 3000
    loadbalancer:
      cache:
        enabled: true
        ttl: 5s

lesson:
  discovery:
    sample-delay-ms: 1000
```

In the 3.3 branch, `use-endpoint-slices: true` switches discovery to EndpointSlices and requires read permissions on that resource. See [EndpointSlice configuration in DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

Spring Cloud LoadBalancer's TTL is a `Duration`; the cache layer can be disabled with `spring.cloud.loadbalancer.cache.enabled=false`. If `spring.cloud.loadbalancer.cache.caffeine.spec` is set, the Caffeine spec can override the standard TTL. See [Spring Cloud LoadBalancer 4.3 caching](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/loadbalancer.html).

The values of 3 seconds, 5 seconds, and 1 second are for experimentation. `lesson.discovery.sample-delay-ms` is read by the lesson's sample code, not a Spring Cloud Kubernetes property.

If discovery already caches data, check how it updates before keeping an extra LoadBalancer cache. Deciding to disable a layer should rest on measured query load and latency; not every deployment needs the same layer disabled.

### 7.1. Read permissions for the lab namespace

The following sample applies to an existing `shop` namespace, granting permissions to ServiceAccount `checkout`. Verify which resources your implementation actually uses.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services", "pods", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-discovery-reader
```

The caller Deployment must set `spec.template.spec.serviceAccountName: checkout`. The sample allows inspecting both Endpoints and EndpointSlices; once you confirm the exact client and metadata needed, you can narrow the granted resources.

Verification commands for practitioners:

```shell
kubectl auth can-i list services --namespace shop --as system:serviceaccount:shop:checkout
kubectl auth can-i list endpointslices.discovery.k8s.io --namespace shop --as system:serviceaccount:shop:checkout
kubectl auth can-i watch endpointslices.discovery.k8s.io --namespace shop --as system:serviceaccount:shop:checkout
```

`--as` requires the executing account to have impersonation permissions; a check failure may come from missing impersonation rights. Also check logs of the Pod running with the actual ServiceAccount. Never add Secret read permissions to fix a service-list read failure.

## 8. DiscoveryClient observation probe

The following lab probe samples `getInstances("inventory")` on a schedule, logging timestamps, call duration, and the sorted address set. It does not refresh LoadBalancer's cache and does not send HTTP health checks to backends.

Place the class in a Spring Boot application using Java 17 or later with the appropriate discovery dependency. Experiments should use a single discovery implementation to avoid confusing results from multiple combined clients.

```java
package example.discovery;

import java.time.Instant;
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;

@SpringBootApplication
@EnableDiscoveryClient
@EnableScheduling
public class DiscoveryLatencyApplication {

    public static void main(String[] args) {
        SpringApplication.run(DiscoveryLatencyApplication.class, args);
    }

    @Bean
    DiscoverySnapshotProbe discoverySnapshotProbe(DiscoveryClient client) {
        return new DiscoverySnapshotProbe(client);
    }

    static class DiscoverySnapshotProbe {
        private static final Logger log =
                LoggerFactory.getLogger(DiscoverySnapshotProbe.class);

        private final DiscoveryClient client;
        private List<String> previous = List.of();
        private boolean hasPrevious;

        DiscoverySnapshotProbe(DiscoveryClient client) {
            this.client = client;
        }

        @Scheduled(fixedDelayString = "${lesson.discovery.sample-delay-ms:1000}")
        public void sample() {
            Instant startedAt = Instant.now();
            long startedNanos = System.nanoTime();
            try {
                List<String> current = client.getInstances("inventory").stream()
                        .map(instance -> "%s|%s|%d|%s".formatted(
                                instance.getMetadata()
                                        .getOrDefault("namespace", "unknown"),
                                instance.getHost(),
                                instance.getPort(),
                                instance.isSecure()))
                        .distinct()
                        .sorted()
                        .toList();

                long durationMs = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startedNanos);
                boolean changed = !hasPrevious || !current.equals(previous);

                log.info("discovery_sample startedAt={} observedAt={} "
                                + "durationMs={} changed={} count={} endpoints={}",
                        startedAt, Instant.now(), durationMs,
                        changed, current.size(), current);

                previous = current;
                hasPrevious = true;
            } catch (RuntimeException ex) {
                log.warn("discovery_sample_failed startedAt={} "
                                + "observedAt={} durationMs={}",
                        startedAt, Instant.now(),
                        TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - startedNanos), ex);
            }
        }
    }
}
```

Each choice in the probe has a specific purpose:

- Sorting and deduplicating addresses prevents ordering variations from triggering false changes.
- Comparing namespace, host, port, and secure flag matches the network target set being measured.
- Using `System.nanoTime()` measures duration within the same JVM; timestamps reconcile logs across components.
- Logging query errors separately prevents masking errors as an empty list.
- Keeping the previous snapshot is solely for comparison and never enters the request path.

If routing depends on metadata such as zone or version, include that field in the compared snapshot. Identical host and port do not guarantee identical routing decisions.

A successful log only proves the DiscoveryClient call completed. If the client returns cached data, that timestamp does not prove a fresh sync with the Kubernetes API just succeeded. Measuring true data age requires a signal directly from the source-update layer.

One-second sampling can increase query load if the implementation hits the network on reads. Enable it only in labs or controlled measurement runs, then remove or throttle it afterward.

## 9. Hands-on three-stage measurement

### 9.1. Preparation

Prerequisites:

- `shop` namespace, `inventory` Deployment, and `inventory` Service selecting the right Pod labels.
- Backends with a readiness probe; if measuring requests, an endpoint returning Pod identity, such as `/whoami`.
- `checkout` running the probe above with the verified ServiceAccount.
- Live call path integrated with Spring Cloud LoadBalancer if measuring that layer. Merely adding `spring.cloud.loadbalancer.*` properties does not automatically turn an ordinary HTTP client into a load-balanced client.
- Clocks synchronized across participating machines; note clock skew if measuring across multiple clocks.

Record baseline replica counts and configuration before testing. The commands below are instructions for learners in a lab cluster, not pre-captured run output.

### 9.2. Watching the source and caller

Open a terminal to capture the baseline and then watch the Service's EndpointSlices:

```shell
kubectl get endpointslices --namespace shop --selector kubernetes.io/service-name=inventory --output yaml
kubectl get endpointslices --namespace shop --selector kubernetes.io/service-name=inventory --watch --output yaml
```

In another terminal:

```shell
kubectl logs --namespace shop deployment/checkout --follow --timestamps
```

If `checkout` runs multiple Pods, following Deployment logs does not guarantee every replica is observed. Pick a specific Pod per measurement and repeat on another Pod. One replica's result does not represent the slowest replica.

Watch output reflects when the tool receives changes. `resourceVersion` is a version marker, not a timestamp you can subtract to obtain milliseconds. When Kubernetes stream events lack timestamps, use your environment's log collector to record receipt time and note the observation error margin.

### 9.3. Testing instance addition

Suppose the lab starts with two replicas:

```shell
kubectl scale deployment/inventory --namespace shop --replicas=3
kubectl rollout status deployment/inventory --namespace shop
```

Record when the scale request is issued, when the eligible new address appears in EndpointSlice, and the first `discovery_sample` line containing that address. With LoadBalancer, generate sufficient new requests and log which backend identity handled each request.

Do not use `rollout status` completion time to assert all DiscoveryClients or LoadBalancers have updated. It is a rollout signal that must be cross-checked against caller observations.

### 9.4. Testing instance removal

Scale down from three back to the baseline of two replicas:

```shell
kubectl scale deployment/inventory --namespace shop --replicas=2
kubectl rollout status deployment/inventory --namespace shop
```

Note the removed Pod's address, watch when EndpointSlice changes, and record when the caller-side snapshot drops that address. If the lab backend has a built-in readiness switch, run a separate readiness test to separate unready states from termination.

For traffic, distinguish requests started before versus after the change. In-flight requests finishing on a draining Pod differ from new selections hitting an ineligible address.

### 9.5. Varying one variable at a time

Run multiple iterations per configuration, changing only one primary factor per run:

| Run | Catalog delay | LoadBalancer cache | What to compare |
| --- | --- | --- | --- |
| A | 3000 ms | Enabled, TTL 5s | Lab baseline |
| B | 1000 ms | Same as A | Does the discovery stage drop proportionally? |
| C | Same as A | Disabled | How does DiscoveryClient-to-request latency change, and how much does read load increase? |
| D | Same as A | Same as A | How long does recovery take after a controlled API connection interruption? |

Run D is only suitable in a test environment with controlled isolation and connection recovery scripts. If unavailable, explicitly record that recovery was not measured; do not extrapolate from normal operation.

Recording sheet template:

| Run | Event | `tK` | `tD` | `tR` | `tD - tK` | `tR - tD` | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Add | Fill during run | Fill during run | Fill during run | Compute after | Compute after | Sampling, config |
| 2 | Remove | Fill during run | Fill during run | Fill during run | Compute after | Compute after | Readiness, termination |

Report sample count, median, p95 when enough samples exist, and maximum observed value. Never label a measured maximum as an absolute upper bound. With a 1-second probe plus query duration, differences smaller than the sampling resolution are insufficient to declare one configuration better.

After the experiment, restore replicas and configuration to the recorded baseline; do not leave high-frequency probes running outside measurement windows.

## 10. Cost and policies when data fails

### 10.1. Estimating polling load

Let `N` be the number of caller replicas, `Q` the average API queries per refresh, and `P` the interval between refreshes in seconds:

```text
queries/second approximately N × Q / P
```

Self-calculation example: `N = 80`, `Q = 2`, `P = 4` yields roughly 40 queries/second. Lowering `P` to 1 second raises it to roughly 160 queries/second. The model excludes retries, pagination, namespace count, or request-triggered queries.

Do not apply this formula verbatim to a watch-backed local cache. For watches, measure stream counts, event volume, initial LISTs, and concurrent reconnect storms. A Discovery Server can centralize part of the cost while adding another component to operate.

### 10.2. Policies when the source cannot be reached

| Design policy | Potential benefit | What must be controlled |
| --- | --- | --- |
| Keep latest snapshot | Continue calling known instances during brief control-plane errors | Data age, dead addresses, alerting |
| Reject selection when data lacks freshness | Avoid using data considered too stale | Reduced availability even while backends may still run |
| Allow stale data within a bounded window | Tolerate brief faults with a clear cutoff | Who measures data age and who enforces the cutoff |

The table describes design choices, not a claim that Spring Cloud Kubernetes provides built-in properties for every policy. If adding custom logic, place it at the right layer and re-measure the request path.

Separate **the source successfully returning an empty list** from **being unable to reach the source and thus not knowing the current list**. The first state can be valid when no eligible instances exist; the second must be recorded as an error or unverified data.

## 11. Diagnosing by slow stage

| Observation | Hypothesis to check | Next evidence |
| --- | --- | --- |
| Pod changed yet EndpointSlice did not update as expected | Readiness, selector, or endpoint update | Pod conditions, Service selector, endpoint contents |
| EndpointSlice updated yet DiscoveryClient is stale | Reading Endpoints instead, wrong namespace, missing permissions, cache, or reconnect | Effective config, RBAC, logs, and sync state |
| DiscoveryClient updated yet requests hit old Pod | Cache/supplier, custom filter, different call path, or established connections | Supplier snapshot, selection logs, request creation time |
| Lowering catalog delay changed little | Another layer dominates budget or nothing consumes the heartbeat | Measure `tK`, `tD`, `tR`; inspect listeners |
| Only some caller replicas are slow | Independent cache or connection state | Per-Pod logs and configuration |
| Fast sometimes, very slow other times | Schedule phase skew, slow tasks, retries, high load, or watch recovery | Per-read duration, errors, queues, and multiple samples |

When changing Pod or Service labels, also check discovery filters. An address absent due to filtering is a selection-criteria issue; raising update frequency will not make it match.

Configuration Watcher tracking config changes does not prove service lists have converged. Environment refresh logs cannot substitute for DiscoveryClient or LoadBalancer snapshots.

## 12. Choosing by deployment goal

Start from the required call path and measurable targets:

1. If only calling an internal Service by a stable name, evaluate DNS/ClusterIP and measure the Kubernetes path before adding application-side discovery.
2. If direct per-instance selection with Spring Cloud LoadBalancer is required, map the list source, every cache, and each layer's update path.
3. Budget separately for endpoint additions, endpoint removals, and connection recovery.
4. Restrict namespaces and read permissions appropriately; enabling cluster-wide scope increases data volume and operational footprint.
5. Measure multiple controlled change cycles, then pick settings that meet targets at an acceptable update cost.

Decision example: a team sets a target to drop ineligible addresses within 10 seconds in most trials after an EndpointSlice changes. If DiscoveryClient updates quickly yet requests keep using an old snapshot for another 15 seconds, fix the list-consuming layer. Raising Kubernetes polling frequency will not fix a slow downstream stage.

A well-understood deployment can explain: **who detects changes, who updates the list, who holds stale data, and which requests already use the new results**. That is the foundation for selecting only the Spring Cloud Kubernetes features your deployment truly needs.
