# Correlating Application Logs, Kubernetes Events, and Distributed Traces

A failed request in a Spring application running on Kubernetes can leave several traces: logs in the calling service, spans for the HTTP call, a restarted container status, and Events emitted by the kubelet. Each source describes a different piece of the incident. Turning them into a trustworthy explanation requires matching identifiers, timestamps, and evidence scopes.

This lesson belongs to the **Observability** chapter of the **SPRING_CLOUD_KUBERNETES** module. It focuses on investigating paths involving `DiscoveryClient`, Spring Cloud LoadBalancer, ConfigMaps, Secrets, Configuration Watcher, and Pod health. You do not need to enable all of these features to use tracing; observe only the components actually participating in your architecture.

## 1. Objectives and Lab Prerequisites

After this lesson, you will be able to:

- Navigate from a business error to the trace, the exact instance's logs, and the exact Kubernetes object's Events.
- Distinguish trace ID, span ID, Pod name, Pod UID, container ID, and configuration revision.
- Collect logs before and after a restart without mixing container lifecycles.
- Read observation timestamps, Event series, and retention limits accurately.
- Identify missing evidence before concluding a root cause.
- Verify context propagation across an HTTP call between two Spring applications.

Tracing examples use **Spring Boot 3.5.x**, Micrometer Tracing with OpenTelemetry, and a compatible **Spring Cloud Kubernetes 3.3.x** version set via the Spring Cloud BOM. This is an example reference baseline, not an upgrade guide.

The lab assumes a namespace `obs-lab`, two applications `orders` and `pricing`, a `pricing` Service on port 8080, and an active OTLP receiver and trace viewer. The Java sections present classes to integrate into sample applications, not a complete cluster deployment manifest bundle.

## 2. Three Data Sources Answer Three Kinds of Questions

| Source | Best-Suited Questions | Key Limitations |
| --- | --- | --- |
| Application logs | Which branch did code take, which exception occurred, which config was used? | Can lack context, be filtered, rotated, or lost before flushing |
| Kubernetes Events | What did a Kubernetes component report about an object? | Not a complete history of every change or failure |
| Distributed traces | Which operations and services did a request traverse, and where was time spent? | Sees only what was instrumented, sampled, and successfully exported |

Distinguish three concepts that all use the word "event":

- **Kubernetes Event:** a resource object reported by a cluster component.
- **Watch event:** a resource change notification over the Kubernetes API, consumed by a client or controller.
- **Span event or Spring application event:** an event inside the tracing system or inside a Spring process.

Configuration Watcher watching a ConfigMap via watch does not mean each change creates a Kubernetes Event. An application failing to read a Secret also does not necessarily emit a `Warning` Event visible via `kubectl get events`.

Kubernetes describes Events as best-effort supplemental data with finite retention. Therefore, "no Event found" does not prove "no incident occurred." See [Kubernetes Event](https://kubernetes.io/docs/reference/kubernetes-api/core/event-v1/).

```mermaid
flowchart LR
    Failure["Failed request"] --> Trace["Trace ID and spans"]
    Trace --> Logs["Service / instance logs"]
    Logs --> Identity["Cluster + namespace + Pod UID"]
    Identity --> Status["Pod / container status"]
    Identity --> Events["Kubernetes Events"]
    Logs --> Revision["Config / deployment revision"]
    Status --> Timeline["Evidence-backed timeline"]
    Events --> Timeline
    Trace --> Timeline
    Revision --> Timeline
```

## 3. Pick Correlation Keys Before Searching

### 3.1. Request Identity

`traceId` connects spans belonging to the same trace. `spanId` identifies a single operation within the trace; services in the same trace normally have different span IDs. Never expect the span ID in `orders` logs to equal the span ID in `pricing` logs.

A business request ID can help locate requests when traces are absent, yet does not automatically become a trace ID. Asynchronous messages, retries, and background jobs also need explicit linking rules.

### 3.2. Workload Identity

| Key | Used For | Common Pitfall |
| --- | --- | --- |
| Cluster or cluster source ID | Separating environments with overlapping names | Identical namespace and Pod name in two clusters are still two workloads |
| Namespace | Scoping resources | Service or Pod names are not cluster-wide unique |
| Pod name | Quick operational Pod lookup | Names can be reused, especially with StatefulSets |
| Pod UID | Identifying one Pod object lifecycle | Container restarts in the same Pod do not change Pod UID |
| Container name | Choosing app container vs. sidecar | Sidecar logs can be mixed with app logs |
| Container ID or restart count | Separating consecutive processes in one Pod | Same Pod UID does not prove same process |
| Service and app version | Grouping by function and release | Does not uniquely identify a single instance |
| Published config revision | Linking config updates to actual behavior | Refresh receipt time may differ from apply time |

IP addresses are useful when tracing a network destination but are not durable identifiers: IPs can be reused, belong to a ClusterIP, or belong to a proxy. Mapping an IP back to a Pod requires mapping data from the **exact incident time window**.

OpenTelemetry defines resource attributes such as `k8s.namespace.name`, `k8s.pod.name`, and `k8s.pod.uid`. Verify your backend actually receives them; setting an application name does not automatically populate full Kubernetes metadata. See [Kubernetes Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/resource/k8s/).

### 3.3. Minimal Key Set for Investigation

A useful evidence bundle typically contains:

```text
cluster
namespace
service.name and application version
pod.name + pod.uid
container.name + container.id or restart count
trace.id + span.id if present
UTC timestamp + search window
config.revision if the incident involves configuration
```

This is a recommended data contract, not a universal default field set across every backend. For example, MDC might use `traceId` while the log store saves `trace_id`; standardize mappings rather than querying a nonexistent field name.

Never attach trace IDs, Pod UIDs, request IDs, or continuously changing revisions as metric labels solely to join data. They belong in logs, traces, or target metadata.

## 4. Preparing Logs with Context and Pod Metadata

In the container spec, retrieve Pod details via the Downward API:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
```

This avoids requiring the application to hold `list pods` permission just to know which Pod it is. Available fields are specified in [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

With Micrometer Tracing, Spring Boot can include trace ID and span ID from MDC in logs. Example customizing the correlation pattern in application configuration:

```yaml
spring:
  application:
    name: orders

logging:
  pattern:
    correlation: "[traceId=%X{traceId:-},spanId=%X{spanId:-},ns=${POD_NAMESPACE:local},pod=${POD_NAME:local},podUid=${POD_UID:local}] "
```

Change `spring.application.name` to `pricing` in the corresponding application. The pattern above enriches text logs; it does not automatically populate trace resource attributes.

When using JSON logging or a collector, configure parsers to keep each field distinct. An **illustrative normalized** record might look like:

```json
{
  "timestamp": "2026-11-24T03:15:00.125Z",
  "level": "WARN",
  "service.name": "orders",
  "k8s.namespace.name": "obs-lab",
  "k8s.pod.name": "orders-example",
  "k8s.pod.uid": "859507bd-3475-4d67-b0ef-7225c71c204d",
  "container.name": "orders",
  "trace_id": "9a4e5b2f1c8d4076ab93d581c27e604f",
  "span_id": "2000000000000001",
  "event": "pricing_call_failed",
  "downstream_status": 503
}
```

This is not JSON output automatically generated by the pattern above. The pipeline requires proper formatting, parsing, and enrichment configuration to yield this structure.

Startup logs, schedulers, or callbacks with no active span can leave trace ID empty. Never fabricate a dummy ID just to make logs "complete." If request logs lose their ID after switching threads, check context propagation across your executor, Reactor, or async mechanism.

Also distinguish the timestamp written by the application, the timestamp added by the container runtime, and the collector's ingestion timestamp. Collector lag is not business latency.

## 5. Propagating Traces Across HTTP in Spring Applications

Spring Boot 3.5 includes configuration for Micrometer Tracing and OpenTelemetry OTLP. Relevant dependencies in this example include:

```text
org.springframework.boot:spring-boot-starter-actuator
io.micrometer:micrometer-tracing-bridge-otel
io.opentelemetry:opentelemetry-exporter-otlp
```

Use versions managed by a compatible BOM alongside the application's web dependency. If a Java agent or another OpenTelemetry starter is already present, review the instrumentation architecture before adding these to avoid duplicate spans.

Sample trace export configuration for the lab:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://otel-collector.observability.svc.cluster.local:4318/v1/traces
```

The endpoint above is an OTLP HTTP example; an actual receiver must be listening and reachable on the network. 100% sampling simplifies lab verification. It does not guarantee the backend receives every span if exporters, queues, or networks fail.

Use the Spring Boot auto-configured builder to create HTTP clients so instrumentation and propagation stay intact. Guidance is available in [Spring Boot Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html). Verify property names against [Common Application Properties 3.5](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

### 5.1. Client in the orders Application

```java
package example.orders;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PricingClientConfiguration {

    @Bean
    RestClient pricingClient(
            RestClient.Builder builder,
            @Value("${demo.pricing-base-url:http://pricing:8080}")
            String baseUrl) {
        return builder.baseUrl(baseUrl).build();
    }
}
```

This example calls via Service DNS in the same namespace. If your project actually uses `@LoadBalanced` and `DiscoveryClient`, configure the client according to that architecture and re-verify propagation after customizers apply. Do not add LoadBalancer solely to generate traces.

`orders` controller:

```java
package example.orders;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class QuoteController {

    private static final Logger log =
            LoggerFactory.getLogger(QuoteController.class);

    private final RestClient pricingClient;

    public QuoteController(RestClient pricingClient) {
        this.pricingClient = pricingClient;
    }

    @GetMapping("/demo/quote")
    public String quote(
            @RequestParam(defaultValue = "false") boolean fail) {

        log.info("event=quote_started demo_fail={}", fail);

        try {
            String result = pricingClient.get()
                    .uri(uriBuilder -> uriBuilder
                            .path("/demo/price")
                            .queryParam("fail", fail)
                            .build())
                    .retrieve()
                    .body(String.class);

            log.info("event=quote_completed");
            return result;
        }
        catch (RestClientResponseException exception) {
            log.warn("event=pricing_call_failed downstream_status={}",
                    exception.getStatusCode().value());
            throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY,
                    "Pricing unavailable",
                    exception);
        }
    }
}
```

This is a lab call path to clearly surface HTTP errors from downstream. Configure explicit timeouts and network error handling before using in production services; the catch block above handles only HTTP error status responses.

### 5.2. Endpoint in the pricing Application

```java
package example.pricing;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class PriceController {

    private static final Logger log =
            LoggerFactory.getLogger(PriceController.class);

    @GetMapping("/demo/price")
    public String price(
            @RequestParam(defaultValue = "false") boolean fail) {

        if (fail) {
            log.warn("event=demo_price_rejected");
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Demo failure");
        }

        log.info("event=price_returned");
        return "100000";
    }
}
```

The fault-injection parameter is strictly for the lab. Never deploy an unauthenticated fault-inducing endpoint like this in production.

When both sides instrument and propagate properly, the trace can contain:

```text
orders: HTTP server /demo/quote
  └─ orders: HTTP client to pricing
       └─ pricing: HTTP server /demo/price
```

All three spans share the same trace ID but have distinct span IDs. Logs in `orders` before or after the call typically fall under the server span's scope, not necessarily the client span visible in the waterfall.

## 6. Reading Kubernetes Events for the Exact Object and Time

Do not link an Event to a Pod by name alone. An Event has its own UID and references the subject object:

| Meaning | core/v1 Event | events.k8s.io/v1 Event |
| --- | --- | --- |
| Related object | `involvedObject` | `regarding` |
| UID of referenced Pod | `involvedObject.uid` | `regarding.uid` |
| Description text | `message` | `note` |
| First observation time | `eventTime` or legacy timestamp fields | `eventTime` |
| Repeated series | `series` if present, or `count` and legacy timestamps | `series.count`, `series.lastObservedTime` |

An Event's `metadata.uid` is not the Pod UID. `metadata.creationTimestamp` is when the Event object was created, not necessarily the latest occurrence of a repeated series.

In older records, `firstTimestamp` and `lastTimestamp` can be helpful. For series-based records, inspect `series.lastObservedTime` and count. Record the API version and which fields are actually populated; do not assume every reporter fills the exact same fields. Cross-check [core/v1 Event schema](https://kubernetes.io/docs/reference/kubernetes-api/core/event-v1/) and [events.k8s.io/v1 definition](https://github.com/kubernetes/api/blob/v0.32.0/events/v1/types.go).

An abbreviated Event record for reading, not a manifest to apply:

```yaml
apiVersion: events.k8s.io/v1
kind: Event
metadata:
  name: pricing-example.event-example
eventTime: "2026-11-24T03:15:00Z"
regarding:
  kind: Pod
  namespace: obs-lab
  name: pricing-example
  uid: 3be351f2-7138-4da2-95c4-84a346b305b9
reason: Unhealthy
type: Warning
note: "Readiness probe failed"
reportingController: kubernetes.io/kubelet
series:
  count: 4
  lastObservedTime: "2026-11-24T03:15:15Z"
```

This record indicates the reporter observed a readiness failure and aggregated four occurrences in a series. It does not provide four individual timestamps, does not prove every business request failed throughout that interval, and does not itself prove the container restarted. Readiness failures and liveness failures have different effects.

Sorting by `metadata.creationTimestamp` orders only Event object creation time. If an existing Event gets its count updated, that sort order does not accurately reflect the latest occurrences.

A `Warning` is also not automatically the root cause of a business failure. An Event near the trace timestamp is only a candidate for further correlation.

## 7. Investigation Workflow from a Business Error

The commands below use PowerShell. They are examples for reading data in an environment where you have access; substitute your cluster, namespace, Pod, and container names.

### Step 1: Pin the Scope

Record the trace ID if available, UTC time window, error seen by users, service, and environment. Example:

```text
Cluster: lab-cluster
Namespace: obs-lab
Investigation window: 2026-11-24T03:14:30Z to 2026-11-24T03:16:30Z
Ingress service: orders
Trace ID: 9a4e5b2f1c8d4076ab93d581c27e604f
Symptom: /demo/quote returns HTTP 502
```

Verify context before running commands:

```powershell
kubectl config current-context

$namespace = 'obs-lab'
$traceId = '9a4e5b2f1c8d4076ab93d581c27e604f'
$fromUtc = '2026-11-24T03:14:30Z'
```

Timestamps in the example are illustrative. In a real investigation, pick a window spanning the incident and widen deliberately if data is missing. Avoid searching entire history and merging records that share a name across different deployments.

### Step 2: Inspect the Trace and Identify the Failing Edge

In the trace backend, look up the trace ID and record:

- Service, span kind, span ID, and parent/child relationships.
- Edge start time, duration, and error type.
- Recorded HTTP status or exception.
- Resource attributes identifying the instance, if present.
- Selected network target or instance, if provided by instrumentation.

HTTP 502 at the gateway or `orders` does not prove `orders` originated the root cause. Follow the downstream edge. In the lab example, you can see `pricing` returned 503 and `orders` translated it to 502.

Never sum durations of nested spans as independent operations. A server span typically already includes the wait time of its child client span; parallel spans can also overlap.

### Step 3: Search Logs by Trace, Then Narrow to a Pod

Example searching logs across all existing `orders` replicas:

```powershell
kubectl -n $namespace logs -l app=orders -c orders --since-time=$fromUtc --timestamps=true --prefix=true --tail=-1 |
    Select-String -SimpleMatch $traceId
```

Then repeat similarly for `app=pricing` and container `pricing` if the trace traverses it.

`--prefix` keeps Pod and container names on each line; `--tail=-1` prevents truncation from default tail limits when querying by selector. Include both cluster and namespace when searching centralized logs after a Pod has been deleted.

Filtering single lines by trace ID can miss multi-line stack traces or startup logs lacking an ID. Once you identify the Pod, fetch the full log window for that container:

```powershell
$podName = 'pricing-example'
$containerName = 'pricing'

kubectl -n $namespace logs $podName -c $containerName --since-time=$fromUtc --timestamps=true --tail=-1
```

Specify the exact container to avoid confusing application logs with proxy or sidecar logs. Options are documented in [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/).

### Step 4: Capture Current Identity and Status

```powershell
$podSnapshot = kubectl -n $namespace get pod $podName -o json |
    ConvertFrom-Json

if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read Pod; not continuing with an invalid snapshot'
}

$podUid = $podSnapshot.metadata.uid
$observedAt = [DateTimeOffset]::UtcNow.ToString('o')

[pscustomobject]@{
    ObservedAt = $observedAt
    Namespace = $podSnapshot.metadata.namespace
    PodName = $podSnapshot.metadata.name
    PodUid = $podUid
    NodeName = $podSnapshot.spec.nodeName
}

$podSnapshot.status.containerStatuses |
    Select-Object name, ready, restartCount, containerID, state, lastState |
    ConvertTo-Json -Depth 8
```

This is a snapshot at command execution time, not a full state history over all timestamps. The current `restartCount` does not pinpoint the exact time of each prior restart. Inspect the relevant container, `lastState.terminated`, reason, exit code, and timestamps if present.

If traces or logs record a different Pod UID than the current snapshot, stop matching by name. You may be looking at a brand-new Pod reusing the same name. Query historical telemetry for the old UID.

### Step 5: Retrieve Logs Before the Restart

If the container restarted and previous logs still exist:

```powershell
kubectl -n $namespace logs $podName -c $containerName --previous --since-time=$fromUtc --timestamps=true --tail=-1
```

`--previous` targets the previous container instance inside the same Pod, not an earlier Pod of the Deployment. It is not an archive of every historical restart.

Logs may have rotated or vanished once the workload lifecycle ended. Investigating after Pod replacement requires an off-Pod log storage pipeline. Node-level log limits are explained in [Kubernetes Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/).

### Step 6: Find Events for the Exact Pod UID

With a core/v1 schema selector:

```powershell
kubectl -n $namespace get events --field-selector "involvedObject.uid=$podUid" -o json
```

Check the returned API version. If explicitly querying `events.k8s.io/v1`, inspect `regarding` references and selectors supported by that API; never assume identical field names to `core/v1`.

Read observation timestamps and series in the JSON. Expand to related ReplicaSet, Deployment, or node if the evidence warrants it. A node Event does not prove every Pod on that node suffered the same error.

If you lack permission to read Events, state clearly "no data due to access permissions" rather than "no Events." Likewise, never escalate the application ServiceAccount's permissions solely so operators can view cluster-wide data.

### Step 7: Assemble a Timeline and Mark Confidence Levels

Create a table with UTC timestamp, source, object identifier, observation, and inference. Keep original timestamps and normalize only time zones for presentation.

Never patch missing log fields by inferring a trace ID or Pod UID from adjacent lines. If you must correlate by time and IP, label it explicitly as an inference and state your confidence level.

## 8. Investigation Example: Container Restart During a Downstream Call

Suppose a system uses `DiscoveryClient` and Spring Cloud LoadBalancer to call `pricing` instances directly. The project team added target-selection logging, linking IPs to Pod UIDs at call time. The table below is hypothetical data for this lesson, not default framework output:

| UTC | Source | Observation |
| --- | --- | --- |
| 03:15:00.000 | `orders` trace | Client span begins calling `pricing` |
| 03:15:00.010 | Target-selection log | Target is IP `10.42.3.17`, belonging to Pod UID U at that moment |
| 03:15:00.210 | Container status collected later | Container in Pod UID U has a termination with reason `OOMKilled` and `finishedAt` around this mark |
| 03:15:00.240 | `orders` trace/log | Call to target encounters connection reset |
| 03:15:00.300 | Application response | User receives 5xx error |
| 03:15:02.000 | Event if emitted by reporter and retained | Signal regarding probe status or restart backoff |
| 03:15:03.000 | Startup log | New `pricing` process starts inside the same Pod UID U |

Timestamps across sources can skew due to clocks and collection timing. Do not treat millisecond display precision as proof that every node's clock is millisecond-synchronized.

Well-supported conclusions:

- The request failure occurred on the downstream call.
- The target was linked to Pod UID U by contemporaneous evidence.
- Pod U's container terminated with reason `OOMKilled` in the relevant window.
- The restart spawned a new process even though Pod UID stayed the same.

Conclusions lacking sufficient evidence:

- Which specific Java heap leak caused it.
- That an earlier ConfigMap change caused the memory growth.
- That every 5xx error during that minute came from this Pod.
- That all clients saw the exact same endpoint set at the same instant.

Additional evidence such as memory metrics, container limits, native memory, load, and memory profiles is needed to explain why OOM occurred. Exit code 137 alone is insufficient to assign OOM as the cause; here the container status `reason` is vital supporting data.

Without target-mapping logs or a server span containing Pod UID, linking a client span to Pod U merely by "current IP matches" is much weaker. That IP may have been reassigned or be a Service IP. Explicitly note missing evidence rather than filling gaps with speculation.

Kubernetes Events in this scenario are supporting data. Container termination causes must be verified via container status and relevant telemetry, without requiring an Event explicitly titled `OOMKilled`.

## 9. Cross-Checking Spring Cloud Kubernetes Features

| Active Component | Evidence to Link | Conclusions to Avoid |
| --- | --- | --- |
| `DiscoveryClient` | Sync/discovery logs, namespace, endpoint type, and instance list at error time | "Service exists so discovery must be right" |
| Spring Cloud LoadBalancer | Client spans, target selection attempts, retries, and instance data | "One span equals exactly one instance selection" when retries or custom instrumentation exist |
| ConfigMap/Secret | Read operations, API results, published revision, apply step | "API read succeeded so business logic uses new value" |
| Configuration Watcher | Change source, target application, notification outcomes, and refresh logs | "Watcher received the event so all replicas updated" |
| Actuator and Pod health | Health group results, probes, container status, and business traces | "Pod is Ready so every request must succeed" |

Configuration Watcher can send refresh notifications via HTTP or via Bus. It is a separate process with its own logs, network paths, and identity; see [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

A configuration change at 03:14 can affect thousands of subsequent requests. Never attach all those requests to Watcher's own trace. Use revisions and instance identity to connect changes to behavior, while keeping traces scoped to individual execution flows.

If HTTP refresh is instrumented with propagation, Watcher's call to the application may have its own refresh trace. That does not make future business requests children of that refresh trace. Never assume Watcher includes all instrumentation required for such linking out of the box.

For 403 errors reading resources, record resource, verb, namespace, outcome, and relevant identity. Do not wait for a Kubernetes Event to confirm every RBAC failure. API audit logs, if enabled and accessible in your cluster, are a distinct source from Events with their own purpose.

Never log ServiceAccount tokens, `Authorization` headers, Secret values, or full configurations solely to correlate requests. Published revisions and source metadata usually suffice for initial correlation.

## 10. Hands-On: An HTTP Error with a Trace but No Corresponding Event

The objective is to verify that the three data sources complement each other and do not all have to emit a record for a single error.

### Step 1: Establish an Observation Path to orders

Pick a running `orders` Pod in the lab and record its Pod name and UID. Open a port-forward in a dedicated terminal:

```powershell
kubectl -n obs-lab port-forward pod/orders-example 18080:8080
```

Replace `orders-example` with the actual name. Port-forwarding to one Pod pins the entry instance; it does not fully simulate an external Ingress or load balancer path.

### Step 2: Send a Request with Valid Trace Context

If both applications are configured for W3C Trace Context, send the following lab request:

```powershell
curl.exe --include --header "traceparent: 00-9a4e5b2f1c8d4076ab93d581c27e604f-1000000000000001-01" "http://127.0.0.1:18080/demo/quote?fail=true"
```

The illustrative header carries version, trace ID, parent span ID, and trace flags per [W3C Trace Context](https://www.w3.org/TR/trace-context/). This fixed ID is for locating one test run; use a fresh ID for subsequent runs rather than reusing one ID across every request.

Client-supplied trace context is not user authentication proof. Entry boundaries must enforce appropriate trust policies; never use trace IDs as access-control keys.

If your system uses a different propagation format or a gateway enforces generating a new trace, do not assume the backend retains the example ID. Check the actual ID in entry-point logs first.

### Step 3: Cross-Check Trace and Logs

With the sample code and a working call path:

- `pricing` deliberately returns 503 for `fail=true`.
- `orders` logs `pricing_call_failed` with downstream status 503 and returns 502.
- The trace contains an edge from `orders` to `pricing` if instrumentation and export are working.
- Logs in both services carry the same trace ID in their respective scopes, while span IDs may differ.

Search request logs on each service and check Pod UIDs. If the trace includes Kubernetes resource attributes, verify they match the log metadata.

If no trace appears, check sampling, propagation, exporters, and time windows. Do not immediately conclude "the request never ran."

### Step 4: Inspect Events and Pod Status

Use the participating Pods' UIDs to check Events and container status. You may see zero error Events for this HTTP failure: an application deliberately returning 503 does not necessarily trigger a restart, probe failure, or Kubernetes Event.

Never fabricate an Event just to fill all three data categories. Report honestly: "Observed HTTP error in trace and logs; no related Events in collected data."

### Step 5: Compare Against a Successful Request

Send `fail=false` with a new trace ID. Compare the same HTTP edge, logs, and instances. This request verifies call-path observability, without proving every network failure path or every replica is fully instrumented.

No Pod restart or RBAC change is needed in this lab. The restart scenario earlier served as practice for reading collected evidence.

## 11. When Data Is Missing or Contradictory

| Symptom | Investigation Direction |
| --- | --- |
| Logs have trace ID but backend has no trace | Sampling, unfinished span, exporter failure, collector drop, or retention |
| Two services show two different trace IDs | Propagation format, client builder, proxy/gateway, dropped context, or async boundary |
| Trace has client span only, no server span | Connection never reached server, missing instrumentation, different sampling, or server failed to export |
| Logs share Pod name but have different UIDs | Pod was replaced; separate the two lifecycles |
| Pod UID matches yet startup logs repeat | Check restart count and container ID |
| Event appears before or after trace in puzzling order | Clock skew, aggregated series, differing observation checkpoints, or collector lag |
| `kubectl logs` is empty while log store has data | Pod deleted, logs rotated, or different query scope |
| No Events in API yet Event store holds old records | Different retention or records persisted outside the API |

A missing server span does not prove the server never received the request. The process may have crashed before exporting the span. Conversely, a "processing started" log does not prove the request finished.

Sampled traces are an observed subset, not full traffic. When suspecting missing data, inspect both sampling rates and pipeline health. Increasing sampling also cannot fix dropped context or bad enrichment.

When using the OpenTelemetry Collector to add resource attributes, verify Pod association rules and metadata permissions. The collector can transform or enrich telemetry without proving causality between Events and spans. See [Transforming Telemetry](https://opentelemetry.io/docs/collector/transforming-telemetry/).

Records coming from nodes or proxies must be attributed to their true source. Attributing all telemetry passing through a gateway to the gateway's Pod breaks linking back to the application Pod.

## 12. Writing Verifiable Conclusions

A concise conclusion should separate observations, inferences, and open gaps:

```text
Symptom:
  A group of orders requests returned 5xx within the identified UTC window.

Identifiers:
  Cluster, namespace, trace ID, service, Pod UID, and relevant container.

Confirmed:
  The client span to pricing failed.
  Target-selection evidence links the call to a specific Pod UID.
  Container status shows a termination with reason OOMKilled.

Inferred:
  Container termination is likely directly related to the call failure.

Unverified:
  What caused memory to exceed the limit.
  Full scope of affected requests.

Next steps:
  Cross-check memory metrics, limits, load, and memory diagnostic data.
```

Use "confirmed" only for what data sources directly prove. When timestamps from two sources are closer than clock skew, never assert strict ordering from timestamps alone.

A strong investigation does not force all three record types into every story. It links the exact request to the exact instance and lifecycle, explains each source's limits, and uses independent evidence to strengthen or weaken hypotheses. That is how logs, Kubernetes Events, and distributed traces become practical operational tools for Spring Cloud Kubernetes applications.
