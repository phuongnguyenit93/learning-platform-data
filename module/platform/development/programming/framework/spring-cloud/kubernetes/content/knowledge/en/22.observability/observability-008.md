# HTTP Client Metrics and API Server Call Costs

In the **Observability** chapter of the **SPRING_CLOUD_KUBERNETES** module, measuring HTTP clients helps answer two distinct questions: how fast and reliably an application calls business services, and how much work Kubernetes integration features generate for the API server. The two questions are related, but they cannot share one simplistic inference.

One request from `order-api` to `inventory-service` does not equal one request to the Kubernetes API server. `DiscoveryClient` may read data already stored in memory; conversely, an informer or Configuration Watcher can continue communicating with the API server even when the application receives zero business traffic.

This lesson uses examples with **Spring Boot 3.5.x**, Spring Framework 6.2, Java 17 or later, and **Spring Cloud Kubernetes 3.3.x** under the project's compatible BOM. Prometheus is used to illustrate queries. Always verify meter names, labels, and instrumentation capabilities against your exact version, client, and registry.

After this lesson, you will be able to:

- Separate business HTTP metrics, discovery/config operation metrics, and Kubernetes API server metrics.
- Build an instrumented HTTP client using builders configured by Spring Boot.
- Read throughput, latency, errors, and retries without confusing logical operations with network requests.
- Estimate the impact of replicas, polling, LIST/WATCH, and namespace scope.
- Design measurements to choose the right Spring Cloud Kubernetes features for your deployment.

## 1. Identify Which Layer You Are Measuring

Consider the `order-api` application running multiple replicas, calling `inventory-service`, and receiving configuration from Kubernetes:

```text
Business request
       │
       v
   order-api ── HTTP client / LoadBalancer ──> inventory-service
       │
       ├─ DiscoveryClient ──> local data or discovery source
       │                                 │
       │                                 v
       └─ ConfigMap/Secret client ──> Kubernetes API server

Configuration Watcher ── LIST/WATCH ──> Kubernetes API server
          │
          └─ refresh notification ──> target applications
```

The actual path depends on the implementation. When using HTTP `DiscoveryClient` via DiscoveryServer, the application also has an HTTP hop to DiscoveryServer; Kubernetes access costs may reside on that server.

| Measurement Layer | Example | What Metrics Show | What Cannot Yet Be Concluded |
| --- | --- | --- | --- |
| Business HTTP client | GET inventory catalog | Duration and outcome of instrumented exchanges | How many Kubernetes API calls served the exchange |
| Application logical operation | `DiscoveryClient.getInstances(...)` | Lookup frequency, response time, empty/error lists | Whether the lookup actually made a network request |
| Kubernetes client HTTP transport | GET/LIST or WATCH connection | Requests/attempts observed by the SDK and instrumentation | Total control plane CPU, storage, and fan-out cost |
| API server | Requests by verb, resource, code | Load received by the API server from clients | That all of that load belongs solely to `order-api` |

Before plotting charts, clearly document **the start point, end point, and scope of each measurement**. A timer wrapping an entire retry loop means something different from a timer recording each individual attempt.

## 2. Enabling Metrics for Spring-Managed HTTP Clients

### 2.1. Use Builders Auto-Configured by Spring Boot

Spring Boot Actuator supports instrumentation for `RestClient`, `RestTemplate`, and `WebClient` when using auto-configured builders. The default observation name is `http.client.requests`. Calling a factory directly to build a new client can bypass observation configuration. See [Spring Boot: HTTP Client Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.supported.http-clients).

The example below is a client calling via Kubernetes Service DNS. It illustrates HTTP instrumentation and does not create Spring Cloud LoadBalancer configuration:

```java
package example.observability;

import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class InventoryGateway {

    private final RestClient client;

    public InventoryGateway(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("http://inventory-service:8080")
                .build();
    }

    public String findInventory(String sku) {
        return client.get()
                .uri("/inventory/{sku}", sku)
                .retrieve()
                .body(String.class);
    }
}
```

The example assumes the project includes the Spring MVC/web starter for `RestClient`, Actuator, and a target Service with the corresponding API. Connect, read, and pool timeouts must be configured according to your chosen HTTP transport; do not treat this short snippet as a complete production client configuration.

The URI template `/inventory/{sku}` keeps the cardinality of the `uri` label bounded. Avoid creating tags containing real SKUs, user IDs, request IDs, or full URLs with dynamic queries.

If using a custom `@LoadBalanced` builder, preserve both observation configuration and LoadBalancer configuration. Merely registering a builder as a bean does not prove it received all Spring Boot customizers.

### 2.2. Preparing Metric Export

If your project manages dependencies with Spring Boot, add the appropriate dependencies without pinning Micrometer versions outside the BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Illustrative configuration in `application.yml`:

```yaml
spring:
  application:
    name: order-api

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: "${spring.application.name}"
      deployment_namespace: "${K8S_NAMESPACE:local}"
    distribution:
      percentiles-histogram:
        "[http.client.requests]": true
```

`K8S_NAMESPACE` must be injected from the Pod's `metadata.namespace` via the Downward API to receive real Kubernetes values. `application` and `deployment_namespace` are common tags in this example, not labels present by default on every application.

Enabling histograms creates extra series for computing percentiles in Prometheus. Enable them only for needed meters and control tag cardinality; never enable them for all meters without evaluating cost. Prometheus still needs a scrape configuration, whereas the `metrics` endpoint serves in-app diagnostics. Exposing an endpoint does not automatically create scrape configs or a `ServiceMonitor`.

Restrict access to management endpoints with appropriate network and HTTP security controls. A Prometheus scraper may need dedicated authentication credentials; never open all of Actuator just to work around a scrape error.

## 3. Reading the True Meaning of HTTP Client Metrics

With Spring Framework 6.2, common labels include:

| Observation Label | Meaning | Reading Notes |
| --- | --- | --- |
| `method` | HTTP method | e.g., `GET`, `POST` |
| `uri` | URI template when available | Should not be paths containing unbounded IDs |
| `client.name` | Name derived from the request URI host | Do not assume it is the logical service name behind all LoadBalancer layers |
| `status` | HTTP status or value representing failure before response | e.g., `200`, `500`, `IO_ERROR`, `CLIENT_ERROR` |
| `outcome` | Exchange outcome group | Should be read alongside status and error |
| `error` | Exception class or `none` | Never put exception messages in tags |

Exported label names may be normalized by the backend, such as `client.name` becoming `client_name` in Prometheus. In the version covered here, an `exception` label may still appear for compatibility but is marked deprecated in the corresponding convention. See [Spring Framework 6.2: HTTP Client Instrumentation](https://docs.spring.io/spring-framework/reference/6.2/integration/observability.html#observability.http-clients).

Client-side latency is not solely processing time on the destination server. It can reflect connection wait, connection establishment, payload transfer, and response handling within the client's observation boundary. Hence, a slow client paired with a fast destination server is entirely possible.

Likewise, observed exchange counts do not always equal transport-level attempt counts. Internal retries or redirects can happen inside a single exchange; retries at an outer layer can produce multiple exchanges. Locate where instrumentation and retries sit before using counts to infer network requests.

If a meter has not appeared yet, trigger a completed exchange and check again. A missing series can be due to zero samples, an uninstrumented client, meter filters, or misconfigured scraping; it does not prove there is zero traffic.

## 4. PromQL for HTTP Clients

The examples below assume the registry exports the timer as `http_client_requests_seconds_*`, labels match the example, and Prometheus is scraping data. Always inspect actual exposition output before using queries verbatim.

### 4.1. Exchange Rate by Call Path

```promql
sum by (client_name, method, uri, status) (
  rate(http_client_requests_seconds_count{
    application="order-api",
    deployment_namespace="shop"
  }[5m])
)
```

The result has units of exchanges/second at the measured boundary. It covers instrumented clients carrying matching tags, not automatically every connection in the JVM.

### 4.2. p95 for a Client Group

```promql
histogram_quantile(
  0.95,
  sum by (le, client_name) (
    rate(http_client_requests_seconds_bucket{
      application="order-api",
      deployment_namespace="shop"
    }[5m])
  )
)
```

The result is in seconds. The query requires histogram buckets; having only `_count` and `_sum` is insufficient to compute p95. Aggregating buckets across replicas before computing the quantile has a different meaning from averaging per-replica p95s.

Micrometer explains the difference between aggregatable histograms and client-computed percentiles in [Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

### 4.3. Tracking Distinct Error Groups

Example 5xx response rate:

```promql
sum by (client_name, status) (
  rate(http_client_requests_seconds_count{
    application="order-api",
    deployment_namespace="shop",
    status=~"5.."
  }[5m])
)
```

Failures before receiving an HTTP response must be tracked separately, for example:

```promql
sum by (client_name, status) (
  rate(http_client_requests_seconds_count{
    application="order-api",
    deployment_namespace="shop",
    status=~"IO_ERROR|CLIENT_ERROR"
  }[5m])
)
```

These are the status groups assumed by this lesson's convention. With other clients or conventions, use actual observed values. When computing error ratios, numerator and denominator must share the exact same client set, filter labels, and time window; distinguish no traffic from a zero error rate.

Do not treat all 4xx responses as infrastructure errors. `404` can be a normal business outcome, whereas `401/403` from the Kubernetes API usually demands investigating authentication or RBAC. Error policies must reflect the API being called.

## 5. Kubernetes SDKs Do Not Automatically Share the Same Instrumentation

Spring Cloud Kubernetes provides discovery implementations based on Fabric8, Kubernetes Java Client, and HTTP `DiscoveryClient` via DiscoveryServer. Which client actually talks to Kubernetes, which transport it uses, and what cache/informer it maintains must be documented before measuring. See [Spring Cloud Kubernetes 3.3: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

**Having Actuator and seeing `http.client.requests` does not prove Fabric8 or Kubernetes Java Client requests are captured in that meter.** The SDK may build its own HTTP transport, interceptors, or event loop outside the Spring Boot builder shown earlier.

Verification steps can include:

1. Identify the active implementation, SDK version, and transport.
2. Look up official metrics/observation support provided by that version, if any.
3. In a test environment, trigger a known API operation and observe which meter's series increments.
4. Check at which boundary instrumentation accounts for retries, redirects, and WATCHes.
5. Cross-check client-side telemetry against API server and background traffic, not just meter names.

If additional instrumentation is needed, place it at an SDK-supported extension point. Never alter authentication logic, disable TLS verification, or swap the Kubernetes client for an underconfigured HTTP client just to get metrics.

You can define a dedicated metric contract for the transport, while noting clearly that these are **proposed names**, not default Spring Cloud Kubernetes meters:

| Proposed Micrometer Name | Type | Scope |
| --- | --- | --- |
| `platform.kubernetes.api.attempts` | Counter | An actual network attempt observed by the transport hook |
| `platform.kubernetes.api.request.duration` | Timer | Finite request duration, per declared boundary |
| `platform.kubernetes.watch.active` | Gauge | Number of active WATCH streams |
| `platform.kubernetes.watch.reconnects` | Counter | Reconnect count, with bounded reason groups |
| `platform.kubernetes.cache.last.sync` | Gauge or suitable status data | Timestamp of most recent successful sync per client definition |

Tags may include `verb`, `resource`, `result`, or a controlled namespace group. Never attach tokens, Secret names, request bodies, or full URLs to series. Time since the last WATCH event does not itself prove the cache is stale: it may simply mean no resource has changed.

## 6. Measuring Discovery Operations Without Calling Them API Requests

Even before instrumenting the transport, you can measure a logical application operation. The example below measures calls routed through this wrapper:

```java
package example.observability;

import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Component;

@Component
public final class ObservedDiscovery {

    private final DiscoveryClient discoveryClient;
    private final MeterRegistry registry;

    public ObservedDiscovery(DiscoveryClient discoveryClient,
                             MeterRegistry registry) {
        this.discoveryClient = discoveryClient;
        this.registry = registry;
    }

    public List<ServiceInstance> instances(String serviceId) {
        Timer.Sample sample = Timer.start(registry);
        String result = "success";
        try {
            List<ServiceInstance> instances =
                    discoveryClient.getInstances(serviceId);
            if (instances.isEmpty()) {
                result = "empty";
            }
            return instances;
        } catch (RuntimeException exception) {
            result = "error";
            throw exception;
        } finally {
            sample.stop(registry.timer(
                    "platform.discovery.lookup", "result", result));
        }
    }
}
```

Callers must invoke `ObservedDiscovery.instances(...)` to be measured. The wrapper does not automatically intercept internal LoadBalancer calls or every `DiscoveryClient` in the system. The name `platform.discovery.lookup` is a custom meter defined by this lesson.

The values `success`, `empty`, and `error` form a bounded tag set; the example avoids putting arbitrary `serviceId` values into tags. Because the Timer already records count and total time, there is no need to add a separate counter just to recount the same operations. The `Timer.Sample` API is described in [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

If the wrapper records 10,000 lookups while the transport records only a few background requests, that may show cache effectiveness. If the transport shows many requests while lookups are few, look for background refreshes, reconnects, health checks, or SDK calls bypassing the wrapper. Do not use the lookup timer to directly estimate HTTP requests to Kubernetes.

## 7. Measuring from the Kubernetes API Server Side

When the cluster allows access to control plane observability, useful metrics typically include:

| Metric | Used to Observe |
| --- | --- |
| `apiserver_request_total` | Request counts by `verb`, `resource`, `code`, and other dimensions |
| `apiserver_request_duration_seconds` | Latency distribution on the API server side |
| `apiserver_response_sizes` | Response size distribution |
| `apiserver_longrunning_requests` | Active long-running requests within the tracked metric scope |
| `apiserver_current_inflight_requests` | Requests occupying inflight limits by API server request kind |

Metrics and labels can vary across Kubernetes versions or providers. Refer to official definitions in [Kubernetes Metrics Reference](https://kubernetes.io/docs/reference/instrumentation/metrics/).

### 7.1. Request Rate of Relevant Resources

```promql
sum by (verb, resource, code) (
  rate(apiserver_request_total{
    resource=~"services|endpoints|endpointslices|configmaps|secrets"
  }[5m])
)
```

The API server uses logical verbs such as `LIST`, `WATCH`, and `GET`; both a LIST and a WATCH use HTTP GET at the transport layer. Do not equate the API server's `verb` label with the HTTP client's `method` label.

This query observes all sources within the scraped series and resource filter, **not `order-api` alone**. If Prometheus scrapes multiple clusters, filter by your system's real cluster identifier label; never implicitly sum them together.

### 7.2. p95 of Service LISTs

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(apiserver_request_duration_seconds_bucket{
      verb="LIST",
      resource="services"
    }[5m])
  )
)
```

This is API server latency for the selected request set, not the total end-to-end latency experienced by the application. Nor does it directly measure freshness of the client's instance list.

WATCH is a long-running stream. A timer that records only upon exchange completion may emit no samples while the stream remains open. Never mix WATCH stream lifetimes with GET/LIST latency and conclude the API server is slow; track stream state, reconnects, and cache sync separately.

### 7.3. Do Not Attribute All Control Plane Load to One Application

Standard labels on `apiserver_request_total` do not include an `application` or service account label to filter precisely per workload. Adding common tags in an application's Actuator does not attach those tags to API server metrics either.

To allocate costs, combine client-side instrumentation, separate client/service account identities per appropriate architecture, authorized logs/audits, and controlled experiments. Auditing also requires tuning log levels and protecting data; never capture Secret request/response bodies solely to count requests.

If a managed cluster does not expose full control plane metrics, state the observation limit clearly. You can still evaluate client-side counts/latencies and application impact without claiming to have measured total API server cost.

## 8. Estimating Costs: Look Beyond QPS Alone

API access cost has multiple dimensions:

```text
cost ≈ request count + returned payload size + open stream count
     + delivered event count + retries/reconnects
     + CPU/memory for processing and caching on both sides
```

This is a reasoning model, not a formula converting directly into exact currency or CPU units. Two LIST calls both returning `200`—one returning a handful of objects and another returning thousands—carry very different costs.

### 8.1. Direct Call Per Business Request Model

Assume a design with the following conditions:

- `N = 40` replicas.
- Each replica receives `R = 20` business requests/second.
- Each request needs one lookup.
- Hypothetical implementation makes two API requests per lookup, with no cache and before retries.

Then:

```text
Q_API = N × R × 2
      = 40 × 20 × 2
      = 1,600 API requests/second
```

This is a **hypothetical load-calculation scenario**, not the default behavior of every `DiscoveryClient`. If each API request averages three attempts due to retries at a given layer, attempt load can reach roughly 4,800/second under the same model.

Do not apply that retry multiplier if the count you are reading already counts individual attempts; doing so double-counts the cost.

### 8.2. Polling Model

Assume 40 replicas, where each refresh makes two finite requests on a 30-second period:

```text
Q_poll ≈ N × F / P
       = 40 × 2 / 30
       ≈ 2.67 requests/second in steady state
```

`F` must be the actual number of requests per refresh cycle, including pagination if any. The formula excludes startup load, retries, other requests, and multiple replicas refreshing in sync at the same instant.

Increasing the polling period lowers call frequency at the cost of higher change-visibility latency. If each response is large, low QPS can still incur substantial bandwidth and deserialization/cache overhead.

### 8.3. LIST-then-WATCH Model

In a hypothetical model where each replica opens one watcher per namespace–resource-type pair, with 40 replicas, two resource types, and one namespace:

```text
open WATCH streams ≈ 40 × 2 × 1 = 80 streams
```

80 streams does not mean 80 requests per second. Under LIST-then-WATCH, there is also initial LIST load, WATCH opens, event delivery, and reconnects after disconnects. Pagination or multiple independent clients can increase request counts further.

Different versions and clients may initialize streams differently from the simplified model above. Inspect actual behavior rather than guessing from informer names.

Kubernetes documents resource versions, watches, and handling expired history in [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/). When clients must resynchronize, a relist wave can create bursts even while business traffic stays flat.

### 8.4. Watch Out for Rollouts and Correlated Disconnects

Steady state does not reflect total load. If many replicas start simultaneously, they may load configuration and initialize caches at once. If a proxy or network blip drops streams together, reconnects can spike sharply.

Therefore, compare at least three phases: startup/rollout, steady state, and post-disruption recovery. A long-term average chart can completely hide critical bursts.

## 9. Reducing Costs Based on Measured Causes

### 9.1. Use Discovery Only When Discovery Data Is Needed

If an application only needs to call a Kubernetes Service via DNS, it may not need an SDK listing Services or Endpoints on every instance. If the application needs instance metadata, specific Pod selection, or custom LoadBalancer policies, discovery can add value.

Spring Cloud Kubernetes LoadBalancer supports Pod-based and Service-based modes. Using Service mode does not automatically guarantee zero API calls to look up Services or ports; measure the actual path. See [Spring Cloud Kubernetes 3.3: LoadBalancer](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

### 9.2. Narrow Namespace and Resource Scope

Restricting discovery to needed namespaces typically shrinks the dataset to manage. Never enable `all-namespaces` simply to avoid understanding namespace resolution.

Distinguish server-side filtering from post-fetch filtering. An in-memory filter expression can reduce results used by the application without shrinking response payload size or the number of watched objects. Conclude request/bandwidth savings only after verifying where the filter executes.

RBAC and discovery filters also play distinct roles: a filter is not a permission boundary. Grant only the permissions required by the chosen features; never grant cluster-wide permissions just to silence `403` errors.

### 9.3. Reuse Clients and Appropriate Caches

Never create a new Kubernetes client per business request. A new client can spin up its own connection pools, threads, or watchers. Inspect bean lifecycles and actual client counts inside each replica.

Caches/informers decouple business request frequency from control plane call frequency, provided freshness policies and resync handling are sound. Adding another cache layer is not necessarily beneficial if the discovery implementation already caches; inspect hit/miss, lookup, transport, and update-time metrics before adding another layer.

### 9.4. Control Retries, Timeouts, and Reconnects

Unbounded retries can overload an already struggling API server. Configure attempt limits, overall deadlines, backoff, and jitter per client capabilities; avoid stacking multiple retry layers that multiply call counts.

A `403` caused by wrong RBAC needs permission/scope fixes; fast retries usually do not help. For `429`, distinguish API server responses from client-side local throttling. Honor client/server-supported retry mechanisms and inspect queues and concurrency limits before raising QPS/burst settings.

Kubernetes API Priority and Fairness classifies and schedules requests. Raising attempt counts creates no extra capacity and can impact other clients. See [Kubernetes: API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/).

### 9.5. Separate Configuration Costs from Refresh Notification Costs

Loading ConfigMaps/Secrets at startup, watching changes, and sending refresh notifications are different workloads. Configuration Watcher can watch resources and notify applications via HTTP or Spring Cloud Bus; documentation describes this flow in [Spring Cloud Kubernetes 3.3: Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Measure the watcher workload and target applications separately. One change can trigger multiple notifications or multiple application re-reads; reducing watcher replicas does not automatically prove all refresh costs dropped. If configuration is mounted as a volume, do not attribute kubelet's volume-sync API calls to the JVM's HTTP client.

### 9.6. Inspect Health Checks and Background Tasks Too

API traffic can stem from discovery health checks, schedulers, config polling, or cache refreshes. If API call frequency tracks probe intervals rather than business traffic, investigate those sources.

Do not place a heavy API query inside every liveness/readiness check without a clear operational reason. Adding monitoring must also avoid generating the very load it alerts on.

## 10. Hands-On: Measuring Before and After a Change

Run this in a test namespace with bounded data and traffic. The commands below illustrate observation; they do not modify Kubernetes client settings.

### 10.1. Confirm Meters on One Pod

```powershell
# Replace POD_NAME with the actual application Pod in the shop namespace.
kubectl -n shop port-forward pod/POD_NAME 18080:8080

# Run in another terminal after generating traffic through InventoryGateway.
curl.exe -s http://localhost:18080/actuator/metrics/http.client.requests
curl.exe -s http://localhost:18080/actuator/prometheus
```

Access must respect the application's security controls. To filter results by tag on the diagnostic endpoint, use the Micrometer name, for example:

```powershell
curl.exe -s "http://localhost:18080/actuator/metrics/http.client.requests?tag=client.name:inventory-service"
```

At `/actuator/metrics`, the name is `http.client.requests`; in Prometheus it may be `http_client_requests_seconds_count`. Do not pass Prometheus-normalized names as the meter name in the diagnostic URL.

### 10.2. Establish a Baseline

Record the same measurement window and conditions:

| Info Group | What to Record |
| --- | --- |
| Architecture | Discovery/client type, transport, cache/informer, DiscoveryServer hop if any |
| Scope | Replica count, namespace, resources, data size |
| Traffic | Business requests/second and lookup operations/second |
| Client | Exchanges/attempts, status/error, latency, retries/reconnects, stream count |
| API server | Requests by verb/resource/code, latency, and response size if observable |
| Service quality | Business latency, errors, time to observe instance/config changes |

Keep both initialization and steady-state phases. If control plane metrics are cluster-wide totals, note background workloads and qualify attribution instead of labeling the total as the exact cost of one application.

### 10.3. Change Only One Factor Per Run

For example, pick one of these changes:

- Narrow from broad scope to only required namespaces.
- Fix per-request client creation to reuse a properly scoped client.
- Tune polling interval to match acceptable update latency.
- Fix nested retries or backoff-free reconnects.
- Test Service DNS calls when client-side discovery is unnecessary.

Hold traffic and data roughly constant, then re-measure. Never accept a change solely because counts fell: confirm lookups remain accurate, configs still update, and the application recovers from disruptions.

### 10.4. Example Verifiable Conclusion

A strong conclusion might read:

> In the test environment, after reusing the client while holding replica count constant, client-side API attempts dropped during steady state; business errors did not increase, and Service change visibility stayed within target. API server figures represent cluster-wide totals and are used for trend cross-checking rather than exact per-application attribution.

This is a **reporting template**, not a measurement result already executed. Real reports must include the measurement window, before/after values, and metric sources.

## 11. Common Fallacies

| Hasty Conclusion | Problem | More Accurate Interpretation |
| --- | --- | --- |
| Actuator is present so all Kubernetes requests are measured | SDK may use a separate transport | Verify instrumentation of the specific client |
| One lookup equals one API request | Caching, pagination, and retries change the ratio | Measure lookups and attempts separately |
| Long-lived WATCH means the API is slow | Confusing stream lifetime with finite request latency | Track active streams, reconnects, and cache sync |
| API server QPS rose because of this application | Metrics usually aggregate multiple clients | Combine client data with authorized identity/source info |
| Low 5xx rate means zero client errors | DNS, TLS, or timeouts may have no HTTP response | Inspect transport error groups and exceptions too |
| Reduce polling as much as possible | Can delay instance/config freshness | Compare both cost and freshness targets |
| Service mode always eliminates all API requests | May still need to discover Services/ports | Measure the implementation and actual call path |
| Filter returned fewer results so API bandwidth dropped | Filter may run after fetching payload | Check where filtering executes and measure response size |
| Averaging per-Pod p95 gives app-wide p95 | Precomputed percentiles do not aggregate that way | Aggregate histogram buckets first, then compute quantiles |
| Putting URL, Pod IP, and request ID in tags helps debugging | Series count grows with dynamic data | Use bounded labels; keep details in appropriate logs/traces |

To evaluate Kubernetes API call costs, you need to know what logical operation the application performs, what the client actually sends, and what the API server receives. Keeping these three measurement layers distinct lets you choose discovery, LoadBalancer, configuration mechanisms, and Configuration Watcher based on deployment needs and observable evidence.
