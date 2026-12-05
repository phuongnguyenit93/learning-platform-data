# Timeouts, Server Errors, and Impact on Callers

## Goal in the Discovery Server Chapter

In the **SPRING_CLOUD_KUBERNETES** module, HTTP DiscoveryClient retrieves service information through Spring Cloud Kubernetes Discovery Server. This component becomes a dependency on the address lookup path: if the server is slow or fails, calling applications may slow down as well, fail to pick an instance, or continue using a previously stored list depending on configuration.

This lesson focuses on that impact, how to set time limits, how to distinguish root causes, and how to design appropriate responses. After this lesson, you can:

- Identify whether a request is waiting on Discovery Server or on the business service.
- Distinguish connection timeout, response timeout, total deadline, and pool wait time.
- Interpret HTTP errors, empty instance lists, and instance-retrieval errors accurately.
- Choose appropriate retry, caching, circuit breaker, and concurrency-limit policies.
- Verify behavior when errors occur without knocking out the entire application's availability.

The examples use the `checkout` application, the `catalog` target service, and a Discovery Server in the cluster. The timing values are illustrative design numbers; they are not defaults or recommendations applicable to every system. Actual configurations and mechanisms must be verified against the exact versions of Spring Boot, Spring Cloud, and Spring Cloud Kubernetes in use.

## 1. Viewing the Discovery Path and Business Path Separately

```mermaid
sequenceDiagram
    participant U as Caller of checkout
    participant C as checkout
    participant D as Discovery Server
    participant K as Kubernetes API
    participant B as catalog
    U->>C: Business request
    C->>D: Fetch catalog instances when needed
    Note over D,K: Server watches/updates discovery data
    D-->>C: Address list or error
    C->>B: Call selected instance if available
    B-->>C: Business result
    C-->>U: Mapped result or error
```

The diagram shows roles; it does not assert that every business request triggers a discovery request or that the server calls the Kubernetes API synchronously on every lookup. Caching and resource-watching mechanisms can make the actual path vary.

There are three hops to observe:

| Hop | Question to answer |
|---|---|
| `checkout → Discovery Server` | Can service info be retrieved within the allowed time? |
| `Discovery Server → Kubernetes API` | Is discovery data read and updated properly? |
| `checkout → catalog` | After selecting an address, can the business request execute? |

Discovery Server exposes catalog APIs such as `/apps` and `/apps/{name}`; it is not itself a proxy for `checkout`'s business requests. See [role and API of Spring Cloud Kubernetes Discovery Server](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

If `catalog` is still running while Discovery Server is unreachable, a client needing a fresh lookup can still fail. Conversely, a successful lookup does not prove `catalog` is still accepting connections at the returned address.

## 2. Timeouts Have Multiple Different Scopes

### 2.1. Wait Intervals in a Single Instance-List Fetch

A single HTTP discovery call can pass through the following intervals:

```text
Wait to be scheduled
  → wait for connection pool
  → DNS resolution
  → TCP connect
  → TLS handshake if applicable
  → send request
  → wait for/read response
  → decode data
```

Not every HTTP transport uses the same names or scopes for these timeouts:

| Limit | Work segment typically controlled | Common misconception |
|---|---|---|
| Pool acquisition timeout | Waiting to obtain a connection from the pool | Connect timeout may not bound this wait |
| Connect timeout | Establishing connection to the peer | Not equivalent to maximum time for the entire operation |
| TLS handshake timeout | Performing TLS handshake if separated by transport | Switching to HTTPS can add new connection latency |
| Read/response timeout | Waiting for or reading response per library semantics | May bound silence gaps, not total body deadline |
| Operation timeout | Overall discovery operation at an outer wrapper | Does not automatically guarantee the underlying network call stopped |
| Business request deadline | Total remaining time the caller accepts | Must cover both lookup and backend call when both lie on the request path |

In particular, verify whether DNS and TLS fall inside the limits you are configuring. Do not infer from the name `readTimeout` that the entire network path is bounded by one single deadline.

### 2.2. Timing Out Does Not Mean Work Has Stopped

An outer wrapper can stop waiting for a result while the underlying blocking task or socket continues running. For instance, `Future.get(timeout)` bounds how long the calling thread waits for a result, but does not by itself set connect/read timeouts on the HTTP transport.

Similarly, applying a timeout to a reactive chain does not turn an arbitrary blocking call into a cleanly cancellable operation. Inspect scheduler, transport, and resource behavior after cancellation.

Therefore, designs typically need all three together:

- Timeouts at the HTTP transport actually performing discovery.
- Operation time limits and deadlines at the calling layer.
- Concurrency, connection, and queue limits so slow work does not accumulate unboundedly.

## 3. Placing Timeouts on the Right Component in Spring

### 3.1. Distinguishing Three Configuration Groups

| Group | Example or place to check | Scope |
|---|---|---|
| HTTP DiscoveryClient to Discovery Server | HTTP client/request factory actually used by the starter | HTTP requests fetching discovery data |
| Spring Cloud LoadBalancer fetching instance list | `spring.cloud.loadbalancer.service-discovery.timeout` when using the matching supplier | Instance-fetch step for backend selection |
| HTTP client calling business service | Configuration of RestClient, RestTemplate, WebClient, Feign, or chosen library | Requests to `catalog` |

Do not take `spring.cloud.kubernetes.client.request-timeout` and assume it controls HTTP DiscoveryClient. The `kubernetes.client` group serves the corresponding Kubernetes API client; which hop it applies to depends on the component using it. Properties like `cache-loading-timeout-seconds` and `wait-cache-ready` relate to discovery cache initialization, not per-request business limits. Check [Spring Cloud Kubernetes configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

The right way to locate configuration points is to inspect dependencies and auto-configuration for the running version, see which transport is created, and verify the effective timeout with a controlled delayed call. Do not invent a `discovery.read-timeout` key if your version does not provide that property.

### 3.2. Example Limit at LoadBalancer's Supplier

If the call path uses `DiscoveryClientServiceInstanceListSupplier` supporting this property, you can configure:

```yaml
spring:
  cloud:
    loadbalancer:
      service-discovery:
        timeout: 500ms
```

This bounds the step of fetching instances via the supplier; it is not a global setting for all direct calls to `discoveryClient.getInstances(...)`. The property is listed in [Spring Cloud Commons Configuration Properties](https://docs.spring.io/spring-cloud-commons/reference/configprops.html).

In the referenced implementation, the supplier may handle discovery timeouts or errors by returning an empty list to the instance-selection layer. Hence, a "no instances" message on the LoadBalancer side may be a symptom after error handling, insufficient to conclude Kubernetes has no backends. See [DiscoveryClientServiceInstanceListSupplier source](https://github.com/spring-cloud/spring-cloud-commons/blob/main/spring-cloud-loadbalancer/src/main/java/org/springframework/cloud/loadbalancer/core/DiscoveryClientServiceInstanceListSupplier.java) and cross-check the exact tag for your deployed version.

Do not assume a `500ms` setting immediately frees every underlying socket or task. After the wait limit fires, still check the count of active tasks and in-use connections.

## 4. Allocating a Time Budget on the Caller Side

Suppose a `checkout` request must complete within **1,500 ms**. With a sequential path and a cache-miss lookup, an initial budget might look like:

| Component | Illustrative budget |
|---|---:|
| Local processing before/after dependency calls | 100 ms |
| Entire discovery step | 500 ms |
| Entire request to `catalog` | 700 ms |
| Buffer for scheduling, response transfer, and jitter | 200 ms |
| Total | 1,500 ms |

Under the assumptions above:

```text
Total ≈ local processing + discovery + catalog call + buffer
```

If discovery waits 2 seconds, the whole request misses its target before even calling the backend. Raising discovery timeout may reduce timeouts at that layer while increasing user wait time and held resources.

When retries exist, total budget must cover every attempt and backoff interval:

```text
Discovery budget 500 ms
Attempt 1: max 180 ms
Delay before retry: max 60 ms
Attempt 2: max 180 ms
Remaining: 80 ms for other overhead
```

This is an allocation plan, not proof that actual runtime is properly bounded. Measure with fresh connections, reused connections, and busy pools. If connect, DNS, or pool wait sits outside the per-attempt limit, the total can still exceed budget.

At every step, pass along remaining deadline time. Do not start a retry that could wait 180 ms when the caller has only 40 ms left. If a gateway already returned an error to the user while the application keeps looking up and retrying, resources are wasted even though the result is no longer useful.

## 5. Classifying Errors Before Choosing How to React

| Observation | Possible meaning | Initial action |
|---|---|---|
| DNS resolution error | Wrong Service/namespace/domain name or DNS issue | Check URL and DNS from caller's environment |
| Connection refused | Port has no listener or Service path has no usable target | Check port, endpoints, and server Pod state |
| Connect timeout | Could not establish connection in time; may involve network or overload | Check network, policies, server, and pool using evidence |
| Read/response timeout | Connected but did not receive response within transport limit | Check server latency, proxy, load, and client limits |
| TLS/certificate error | Cannot verify peer or incompatible handshake | Fix trust material, hostname, certificates, or TLS config |
| HTTP `401`/`403` from discovery endpoint | API protection layer rejected the client | Check HTTP authentication and authorization |
| Server logs show `403 Forbidden` from Kubernetes API | ServiceAccount lacks permission for required resource/scope | Fix server-side RBAC |
| HTTP `404` | Possibly wrong URL/path or wrong target API server | Verify endpoint contract of the exact version |
| HTTP `429`, `502`, `503`, `504` | Possibly overload, proxy, or backend error | Identify origin and allowed retry policy |
| HTTP `200` with undecodable data | Response violates contract or client/server mismatch | Inspect payload, proxy, and version alignment |
| Valid empty instance list | No matching backend yet or filtered out | Check Service, namespace, selector, readiness, and filters |

Do not repeatedly retry deterministic configuration errors like a wrong URL, wrong CA, or missing RBAC. Retries fit identified transient errors when budget remains.

### Three Observable States

On the application side, distinguish:

1. **Read succeeded, instances present:** can proceed to select and call a backend.
2. **Read succeeded, empty list:** lookup works, but no matching addresses exist at that moment.
3. **Failed to read result:** timeout, transport failure, HTTP error, or decoding failure.

Do not catch every exception and return `List.of()` without preserving error traces. Doing so prevents dashboards and operators from telling "no backends" apart from "lost lookup capability." If an intermediate library already turns errors into an empty list, add observation before that conversion point or at the HTTP transport.

## 6. How Discovery Errors Propagate to Callers

### 6.1. Latency and Resource Exhaustion

When business requests wait on discovery, that wait holds associated resources. With blocking calls, threads are commonly held; with reactive flows, connections, memory, subscription state, and queues still need bounds.

At 200 requests/second, a 2-second wait window can accumulate roughly 400 in-flight calls if no load shedding or error return triggers. This illustrates arrival rate versus resource hold time, not an exact prediction for every workload. As queues grow, endpoints that do not even need `catalog` can slow down if they share resources.

Switching to reactive alone does not eliminate the dependency. Measure and bound pending operations in both models.

### 6.2. Error Outcomes to External APIs

Applications should have a clear dependency error-mapping policy. For example, the `checkout` API might return `503 Service Unavailable` when the required backend cannot be resolved:

```json
{
  "code": "DEPENDENCY_DISCOVERY_UNAVAILABLE",
  "message": "Dependent service temporarily unavailable",
  "traceId": "example-trace-id"
}
```

That is the example's API contract choice, not a status code every integration automatically generates. Another gateway or HTTP client may represent errors via exceptions or different status codes. Inspect the actual mapping path and preserve the root cause in internal logs.

If returning a fallback result, preserve business semantics accurately. Never turn inability to reach `catalog` into "product does not exist", price 0, or a successful order.

### 6.3. In-Flight Requests and Existing Connections

An already-established business connection does not necessarily require an immediate new lookup the instant Discovery Server fails. Subsequent requests may use a cached list or require a fresh lookup depending on the call path. Consequently, an incident may appear as intermittent errors or escalate gradually after caches expire.

Track both failure start time, data age, and last refresh timestamp. Do not conclude "the server is down yet the app is unaffected" simply because a few requests on existing connections or stale data still succeed.

## 7. Retries, Circuit Breakers, and Concurrency Limits

### 7.1. Bounded Retries with a Clear Rationale

One retry can overcome a transient glitch, yet each retry also adds load to a struggling server. Define:

- Which error categories are retried.
- Total attempt count, including the initial attempt.
- Bounded backoff with jitter so multiple clients do not retry in lockstep.
- Overall deadline and maximum retry volume.

For example, if three layers each allow up to two attempts, a single initial operation can trigger up to `2 × 2 × 2 = 8` attempts at the deepest layer, depending on the execution path. Check retries across gateway, business client, LoadBalancer, and HTTP discovery to avoid unexpected load amplification.

Catalog lookup is a read operation, yet retrying the entire business operation can repeat a write that already succeeded on the backend when the caller missed the response. Business idempotency requirements still apply. See [AWS Builders Library analysis of timeouts, retries, and backoff](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

In a test where you want to isolate retries provided by Spring Cloud LoadBalancer, you can use the following configuration if your integration and version support it:

```yaml
spring:
  cloud:
    loadbalancer:
      retry:
        enabled: false
```

This key only controls LoadBalancer's corresponding retry. It does not disable retries in a reverse proxy, HTTP discovery library, or custom application code. The [Spring Cloud LoadBalancer documentation](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html) describes this component's caching and retry mechanisms.

### 7.2. Circuit Breaker

A circuit breaker can temporarily stop sending further requests when a dependency fails consistently, allowing only limited probes to check recovery. Decide whether it protects the discovery step alone or an entire business operation; the two options have different failure metrics and fallback semantics.

The HTTP discovery starter does not by itself guarantee a circuit breaker with an appropriate policy. If adding one, explicitly define failure conditions, measurement window, open duration, half-open probe count, and state observability.

Do not lump a service legitimately having zero instances, HTTP permission errors, and timeouts into the same failure counter without weighing their meaning. A circuit breaker limits blast radius; it does not fix configuration or create new instances.

### 7.3. Concurrency Limits and Queues

A bulkhead limits how many concurrent operations a dependency may occupy. For example, the discovery step can have its own limit so it does not exhaust resources serving independent APIs. Base limits on measured load and throughput.

Once a queue is full, failing fast in a controlled way is usually better than accepting unboundedly and timing out en masse. Do not spawn a new thread pool per request or use an unbounded executor to "offload waiting to the background."

## 8. Caching Reduces Immediate Dependency but Has Limits

Know where caching lives: on Discovery Server, inside DiscoveryClient, in LoadBalancer's supplier, or in application code. Each has different lifecycles and expiration rules.

| Caller-side data state | Action possible under designed policy | Risk to control |
|---|---|---|
| Valid data present | Pick instance from stored data | Backend may have changed since last refresh |
| Data expired, server healthy | Refresh then pick instance | Added latency on refresh |
| Data expired, server failing | Return error or use stale data within dedicated bounds if implemented | Regular TTL does not automatically permit serving stale data |
| No data ever retrieved | Look up or return error when lookup fails | No stale list available as fallback |

Example LoadBalancer cache configuration in a practice environment:

```yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: true
        ttl: 5s
```

The example only applies when the actual supplier path includes the corresponding caching layer and is not overridden by other cache configuration. It does not promise serving expired data when the server fails. How cache configuration works and cases where Caffeine specs override general settings are noted in [Spring Cloud LoadBalancer caching documentation](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html#loadbalancer-caching).

If intentionally designing stale-data usage during failures, record the last successful lookup timestamp, a maximum age limit, a refresh-probe mechanism, and a degraded-mode indicator. With overly stale data, Pods may have been replaced or IPs reused, so continuing to call those addresses can cause errors or hit the wrong target.

Do not fall back automatically to a different namespace or hardcoded backend merely because current discovery failed. Any fallback path must satisfy the same identity, access permission, and business semantics requirements.

## 9. Startup, Readiness, and Liveness When the Server Fails

### 9.1. Newly Starting Applications

An application that has never fetched an instance list differs from a running application that still holds a valid cache. Startup handling decisions must answer:

- Does every feature strictly require discovery immediately?
- Can the app start and return errors only on dependent features?
- While not yet ready, how long to wait and who can observe the cause?

Do not use an infinite wait policy that leaves the Pod stuck starting with unclear outcomes. Nor assume the application must exit on a single transient discovery read failure; behavior must fit the integration and actual requirements.

### 9.2. Readiness Based on Serving Ability

Readiness answers whether the application should receive traffic. If losing discovery renders all essential requests unserviceable, consider factoring that state into readiness. If only a subset of features depends on it while the rest work normally, pulling the entire Pod from the Service may widen the outage unnecessarily.

Liveness answers whether the process needs to be restarted. Do not force liveness to fail merely because a shared Discovery Server lost connectivity: restarting every caller cannot fix a shared dependency and can trigger a thundering herd of startup load. This is also the principle in [Spring Boot Kubernetes probes guide](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Kubernetes reacts differently to readiness and liveness: failing readiness keeps the Pod from receiving Service traffic under readiness rules; failing liveness past its threshold can trigger a container restart. See [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

If all callers are marked unready due to the same dependency, a Service may end up with zero backends receiving traffic. How errors appear to users also depends on Ingress, gateways, and networking; do not assume every case automatically returns HTTP `503`.

## 10. Recording Duration and Errors Directly at the Lookup Layer

The following example measures a direct call to `DiscoveryClient`. It preserves exceptions instead of converting errors into an empty list. The code does not implement timeouts, retries, or caching; those limits must be configured on the right components as described above.

```java
package example.checkout;

import java.util.List;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Component;

@Component
public class CatalogDiscoveryObserver {

    private static final Logger log =
            LoggerFactory.getLogger(CatalogDiscoveryObserver.class);

    private final DiscoveryClient discoveryClient;

    public CatalogDiscoveryObserver(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<ServiceInstance> findCatalogInstances() {
        long startedAt = System.nanoTime();
        String outcome = "error";

        try {
            List<ServiceInstance> instances =
                    discoveryClient.getInstances("catalog");

            outcome = instances.isEmpty() ? "empty" : "success";
            return instances;
        }
        catch (RuntimeException ex) {
            log.warn("Discovery failed for service=catalog", ex);
            throw ex;
        }
        finally {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAt);
            log.info("Discovery service=catalog outcome={} elapsedMs={}",
                    outcome, elapsedMs);
        }
    }
}
```

In the example, `empty` only means the call returned an empty list at the measured boundary. If a lower-level delegate already swallowed errors, observe closer to the delegate/transport. Root causes cannot be reconstructed from list size alone.

For production traffic, use timers, counters, and tracing appropriately rather than logging at INFO on every lookup. Metric labels should have bounded cardinality, such as outcome categories and controlled service names; avoid putting trace IDs, ephemeral Pod IPs, or exception payloads into labels.

Useful metrics include:

- Latency and timeout/error rates of the discovery step, separate from backend latency.
- Attempts per operation, retry volume, and requests rejected due to concurrency limits.
- Cache hits/misses, timestamp of last successful refresh, and age of data in use.
- Pending connections/tasks, queue depth, and pool utilization.
- HTTP server latency, restarts, readiness, and Kubernetes API read errors on Discovery Server.

Maintain trace correlation across incoming `checkout` requests, instance lookup, and requests to `catalog` when observability infrastructure supports it. That shows whether a request failed before or after selecting a backend.

## 11. Controlled Failure Practice

Run only in a prepared test environment, with dedicated test endpoints or proxies on the discovery path. The examples below are learning instructions; do not induce faults on user-facing production systems.

### 11.1. Measure the Discovery API Separately

From a Linux environment sharing the caller's network path, you can run:

```bash
curl --silent --show-error --fail-with-body \
  --connect-timeout 0.2 --max-time 1.5 \
  --output /dev/null \
  --write-out 'http_code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  http://discovery-server.platform.svc.cluster.local:80/apps/catalog
```

`curl` timing milestones are measurements of the test command; many are cumulative times from the start of the operation and must not be added together directly. `http_code=000` indicates no HTTP status was received in the test, not an HTTP code returned by the server. `curl` timeouts also do not configure JVM timeouts.

Adjust URL, TLS, and credentials per environment. Record exit codes and timestamps to cross-check against server logs.

### 11.2. Scenarios to Test and What to Observe

| Scenario in test environment | Key observations |
|---|---|
| Server returns valid list immediately | Baseline latency and ability to call backend |
| Test proxy delays response longer than discovery deadline | Caller finishes within bound and resources are reclaimed |
| Test endpoint returns `503` | Bounded retries without triggering infinite retry load |
| Test endpoint returns `401` or malformed response | Classified accurately, not masked as "no products" |
| Server returns valid empty list | Empty outcome distinguished from transport error |
| No cache yet and server connection drops | Startup or first-call behavior matches contract |
| Cache populated, then server fails, then cache expires | Behavior before/after expiration and data age observed |
| Business endpoint not needing discovery called concurrently | Independent features are not starved by shared resources |
| Server recovers | Errors drop, list refreshes, no synchronized load spike |

For each scenario, record target deadline, actual duration, attempt count, API outcome, dangling tasks/connections, and caller health status. Seeing one fast error response alone does not prove timeout mechanisms released resources properly.

When testing multiple Discovery Server replicas, inspect both individual replicas and shared failure points like DNS or the Kubernetes API. Adding replicas can reduce the impact of one failing server Pod, but does not eliminate every shared point of failure or guarantee replicas hold equally fresh data.

## 12. When Configuration and Certificates Change

Within the module's scope, ConfigMap, Secret, and Configuration Watcher may participate in supplying or notifying about configuration updates. They do not automatically fix a client holding an old URL, swap trust material on every connection pool, or shed load when the server is slow.

If the URL or timeout is injected into the container as environment variables from a ConfigMap, editing the ConfigMap does not update variables of running processes. Trigger a rollout or a designed application/client recreation mechanism. For Secrets holding certificates, specify how TLS material is reloaded and when new connections actually begin using it.

After changes, verify effective configuration, client/server versions, and fault-test outcomes. Do not declare the issue resolved merely because the updated value appears in a Kubernetes resource.

A design able to tolerate Discovery Server outages must answer four things: how long callers wait at most, how retry load is bounded, under what conditions stale data is used, and what response users receive when no backend can be determined. All answers must be verified on the exact call path used by the application.
