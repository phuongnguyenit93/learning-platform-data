# Observing Spring MVC, WebFlux, and HTTP Client Calls

In a Spring Boot application, response time can be spent in the controller, an outgoing HTTP call, connection queuing, serialization, or an uninstrumented block of processing. A slow endpoint does not tell you which layer caused the slowdown; an endpoint returning 200 also does not prove that dependencies are operating normally.

This lesson belongs to the **Java and Spring Boot** chapter of the Datadog module, focusing on reading traces for Spring MVC, Spring WebFlux, and HTTP clients. The goal is to connect an incoming request to downstream work, compare time across layers, and verify errors or latency using a controlled lab.

The examples use JVM applications with **Java 17+ and Spring Boot 3.x**, with each server type running in its own application. This is an illustrative scope, not a claim that every combination of JDK, Spring, and tracer is supported. Before applying in practice, cross-check actual versions against Datadog's compatibility table. [Source: Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

## 1. Distinguish Server Type from HTTP Client Type

Spring MVC is based on the Servlet API. WebFlux is a reactive web stack supporting non-blocking processing and can run on Netty or other suitable servers. An MVC application can still use WebClient for outgoing HTTP calls; seeing WebClient in dependencies does not prove the server runs WebFlux. [Source: Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html), [Spring WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html).

Separate two questions:

| Question | Example to determine |
| --- | --- |
| Which stack handles incoming requests to the application? | Servlet/Spring MVC or WebFlux |
| Which client sends outgoing requests? | RestTemplate, RestClient, WebClient, and the underlying transport |

Spring offers synchronous clients such as RestClient and RestTemplate, and the reactive client WebClient. These abstractions can use different underlying HTTP libraries. [Source: Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html).

During observation, record both the abstraction and the transport. Saying "the application uses RestTemplate" is not enough to determine which HTTP call instrumentation, connection pool configuration, or timeouts are in effect.

Nor should MVC be treated as a model where all processing must stay on a single thread. When an application performs asynchronous work, observe the request lifecycle and actual span relationships rather than inferring from thread names.

## 2. Read a Request Path Across Three Boundaries

The lab uses three logical services:

```text
Test client
  |
  +--> orders-mvc:8081
  |        |
  |        +--> HTTP client --> inventory-lab:8082
  |
  +--> orders-webflux:8083
           |
           +--> WebClient --> inventory-lab:8082
```

For an MVC call, the trace pattern to recognize is:

```text
orders-mvc: receive GET /mvc/orders/{id}         [server]
  |
  +--> HTTP call to inventory-lab                [client]
         |
         +--> inventory-lab: receive request     [server]
```

These three boundaries serve as a reading model. Operation names, intermediate span counts, and the displayed service of the client span may vary by tracer version, schema, and configuration.

Verify:

- Which request the incoming span reflects and when it finishes.
- Which HTTP invocation the client span corresponds to.
- Whether the dependency's server span belongs to the same distributed trace.
- Which spans overlap in time and which run sequentially.
- At which layer HTTP status and exceptions appear.

Datadog supports instrumentation for Spring MVC, WebFlux, WebClient, and many HTTP transports; the compatibility list also specifies certain integrations that require explicit enabling, including HttpURLConnection. [Source: Java integrations](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/#integrations).

## 3. Prepare Observability Before Writing Extra Instrumentation

This lesson assumes a Datadog Agent receiving APM and a suitable `dd-java-agent.jar` are already available. The tracer attaches to the JVM via `-javaagent`; this option must precede `-jar`. Do not place the agent JAR onto the application classpath like a regular library. [Source: Java SDK installation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

The illustrative commands below use PowerShell and lab paths. Substitute the JAR path, Agent address, and artifact names for your environment:

```powershell
java "-javaagent:C:/observability/dd-java-agent.jar" "-Ddd.service=orders-mvc" "-Ddd.env=lab" "-Ddd.version=lesson-18-004" "-Ddd.trace.agent.url=http://127.0.0.1:8126" "-Ddd.integration.httpurlconnection.enabled=true" "-Dserver.port=8081" -jar C:/lab/orders-mvc.jar
```

```powershell
java "-javaagent:C:/observability/dd-java-agent.jar" "-Ddd.service=inventory-lab" "-Ddd.env=lab" "-Ddd.version=lesson-18-004" "-Ddd.trace.agent.url=http://127.0.0.1:8126" "-Dserver.port=8082" -jar C:/lab/inventory-lab.jar
```

```powershell
java "-javaagent:C:/observability/dd-java-agent.jar" "-Ddd.service=orders-webflux" "-Ddd.env=lab" "-Ddd.version=lesson-18-004" "-Ddd.trace.agent.url=http://127.0.0.1:8126" "-Dserver.port=8083" -jar C:/lab/orders-webflux.jar
```

This lesson's MVC app uses `SimpleClientHttpRequestFactory`, which relies on HttpURLConnection, so the corresponding command explicitly enables that integration. This choice makes the transport explicit in the lab exercise.

If running in containers, `127.0.0.1` must be evaluated in the actual network namespace. A container does not automatically reach an Agent or dependency in another container via loopback.

Before proceeding, record the service, environment, version, tracer version, and actual HTTP client. Confirm a simple request appears in APM. There is no need to add custom spans for controllers or HTTP calls when automatic instrumentation already provides the boundaries you need to read.

## 4. Create a Lab Dependency with Controlled Latency and Errors

Use a separate Spring MVC application with the web starter to run `inventory-lab`. The controller snippet below is added to a Spring Boot app that already has a main class and build config:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryLabController {

    public record InventoryDto(boolean available) {}

    @GetMapping("/lab/inventory/{id}")
    public ResponseEntity<InventoryDto> inventory(
            @PathVariable("id") String id,
            @RequestParam(name = "delayMs", defaultValue = "0") int delayMs,
            @RequestParam(name = "mode", defaultValue = "ok") String mode)
            throws InterruptedException {

        int boundedDelay = Math.max(0, Math.min(delayMs, 3000));
        Thread.sleep(boundedDelay);

        if ("error".equals(mode)) {
            return ResponseEntity.status(503)
                    .body(new InventoryDto(false));
        }

        return ResponseEntity.ok(new InventoryDto(true));
    }
}
```

`Thread.sleep` here intentionally simulates waiting in **the lab's MVC stub**, capped at three seconds. It is not how delays should be implemented inside a WebFlux handler.

Endpoint contract:

| Parameter | Lab behavior |
| --- | --- |
| `delayMs=100` | Waits roughly 100 ms before responding |
| `mode=ok` | Returns 200 with `available=true` |
| `mode=error` | Returns 503 |
| `id` | Path value for testing route grouping |

When testing HTTP clients, a dependency with predictable behavior helps distinguish "the tracer did not see the call" from "the application never made the call" or "a timeout occurred before receiving a response."

## 5. Observe MVC with Synchronous HTTP Calls

In `orders-mvc`, use the controller below. The example keeps transport and timeouts explicit for easier reading:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@RestController
public class MvcOrderController {

    public record InventoryDto(boolean available) {}
    public record OrderView(String id, String state) {}

    private final RestTemplate inventoryClient;

    public MvcOrderController() {
        SimpleClientHttpRequestFactory factory =
                new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(500);
        factory.setReadTimeout(1500);
        this.inventoryClient = new RestTemplate(factory);
    }

    @GetMapping("/mvc/orders/{id}")
    public OrderView order(
            @PathVariable("id") String id,
            @RequestParam(name = "delayMs", defaultValue = "0") int delayMs,
            @RequestParam(name = "mode", defaultValue = "ok") String mode) {

        InventoryDto inventory = inventoryClient.getForObject(
                "http://127.0.0.1:8082/lab/inventory/{id}"
                        + "?delayMs={delayMs}&mode={mode}",
                InventoryDto.class, id, delayMs, mode);

        if (inventory == null) {
            throw new IllegalStateException("Empty inventory response");
        }

        return new OrderView(
                id, inventory.available() ? "ready" : "unavailable");
    }
}
```

Send a baseline request:

```powershell
curl.exe -i "http://127.0.0.1:8081/mvc/orders/42?delayMs=100&mode=ok"
```

In the trace, verify the HTTP call sits inside the corresponding MVC request and links to `inventory-lab`. Record the duration of the incoming server span, the client span, and the downstream server span.

If the client span spans nearly the entire request, there is basis to prioritize investigating the dependency call path. However, inspect the downstream server span too to know whether the wait sits inside the dependency or in the gap between client and server.

Errors from `RestTemplate` in this example have no custom business handler. If a real project has `@ControllerAdvice`, interceptors, retries, or circuit breakers, the incoming HTTP outcome may differ. Always document those layers when explaining a trace.

## 6. Observe WebFlux Across the Reactive Lifecycle

In `orders-webflux`, use the webflux starter and an appropriate HTTP connector. The controller returns a `Mono` for the framework to handle:

```java
import java.time.Duration;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@RestController
public class ReactiveOrderController {

    public record InventoryDto(boolean available) {}
    public record OrderView(String id, String state) {}

    private final WebClient inventoryClient = WebClient.builder()
            .baseUrl("http://127.0.0.1:8082")
            .build();

    @GetMapping("/reactive/orders/{id}")
    public Mono<OrderView> order(
            @PathVariable("id") String id,
            @RequestParam(name = "delayMs", defaultValue = "0") int delayMs,
            @RequestParam(name = "mode", defaultValue = "ok") String mode) {

        return inventoryClient.get()
                .uri(builder -> builder
                        .path("/lab/inventory/{id}")
                        .queryParam("delayMs", delayMs)
                        .queryParam("mode", mode)
                        .build(id))
                .retrieve()
                .bodyToMono(InventoryDto.class)
                .map(inventory -> new OrderView(
                        id, inventory.available() ? "ready" : "unavailable"))
                .timeout(Duration.ofMillis(1500));
    }
}
```

Baseline request:

```powershell
curl.exe -i "http://127.0.0.1:8083/reactive/orders/42?delayMs=100&mode=ok"
```

What needs observation is the request processing lifecycle, not how long the `return` statement itself took to execute. A controller can assemble and return a publisher quickly while the underlying HTTP request still needs more time to finish.

Do not add a manual `subscribe()` just to "make the request run." The framework manages subscription to the returned publisher. A detached subscription can spawn work outside the response lifecycle and make observed results differ from the endpoint's intent.

Nor should you add `block()` inside a reactive handler to make spans "easier to read." If you need to investigate an existing blocking call, determine where it actually executes and which threads it affects. Tracing should help understand application behavior, not force the application to change its execution model to fit a desired trace shape.

## 7. Switching Threads Does Not Mean Switching Traces

In Reactor, a chain can switch threads across operators or schedulers. `ThreadLocal` binds to a thread, whereas Reactor Context binds to a subscriber; thus a hand-rolled thread-local variable cannot be treated as always holding the right request context across every callback. [Source: Reactor Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html).

For automatic tracing, verify compatible framework and Reactor integrations, then check parent–child relationships when execution crosses asynchronous boundaries.

Example to investigate:

```text
Incoming HTTP request in progress
  |
  +--> build reactive pipeline
         |
         +--> switch scheduler
                |
                +--> execute WebClient call
```

Signs worth watching for:

| Symptom | What to check |
| --- | --- |
| Client span does not sit under the matching request | Lost context, detached subscription, or missing integration |
| One operation produces multiple identical calls | Multiple subscriptions or retries |
| Log inside callback lacks expected IDs | Active context, when the log runs, and logging config |
| Span ends too early compared to response | Instrumentation boundary or work detached from lifecycle |

Do not use thread name as a request identifier. Two requests can reuse the same thread at different times; a single request can also traverse multiple threads.

If the application dispatches work to custom executors, separate libraries, or manual callbacks, identify which boundaries lack support before adding manual instrumentation.

## 8. Separate HTTP Status, Exceptions, and Business Errors

When calling `mode=error`, the dependency returns HTTP 503. Data paths to inspect include:

1. What status does `inventory-lab`'s server span show?
2. Does the client span record a response or terminate with an exception?
3. Does the incoming controller propagate the error or convert it into a fallback?
4. What HTTP status does the end client receive?

With WebClient, `retrieve()` converts 4xx/5xx responses into `WebClientResponseException` by default; the application can override this handling via `onStatus`. [Source: Spring WebClient retrieve](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html).

Do not assume every non-2xx status is flagged as an error by the tracer in the same way. The Java tracer has separate configuration for HTTP client and server error statuses; current documentation states defaults of `400-499` for clients and `500-599` for servers. Framework-thrown exceptions are also evidence to examine on the actual span. [Source: Java SDK error status configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

For example, the application might catch downstream errors and return a fallback result with HTTP 200. In that case:

- The caller may still receive a degraded result.
- The dependency failed even though the incoming HTTP status is 200.
- Filtering solely by server errors can miss this fallback cohort.

Represent business outcomes with a well-defined signal, such as a returned status field or an application metric. Do not force every fallback into a server error if that is not what the API contract means.

## 9. Timeouts and Retries Change Trace Shape

In the MVC example, the client's read timeout is set to 1,500 ms. In the reactive example, `timeout(Duration.ofMillis(1500))` bounds the publisher's duration at that operator's position. These are different mechanisms; an overall chain timeout does not automatically configure connect timeouts, response timeouts, or connection pool wait times.

Test a dependency slower than the threshold:

```powershell
curl.exe -i "http://127.0.0.1:8083/reactive/orders/42?delayMs=2500&mode=ok"
```

Record what error the client sees, what incoming response returns, and how long downstream keeps running. When the caller cancels waiting, do not infer that all work on the server stopped immediately.

With Reactor, `retry` re-subscribes to upstream. When upstream contains an HTTP call, retry can generate a fresh network request. [Source: Reactor error handling and retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html).

An illustrative variation:

```java
// Illustrating operator placement for a GET call in the lab only:
return callInventory()
        .timeout(Duration.ofMillis(1500))
        .retry(2);
```

If every attempt reaches the HTTP call and fails, the chain can make up to three attempts: one initial attempt and two retries. Total duration also differs depending on whether `timeout` sits per attempt or wraps the entire chain.

In a trace, consecutive client spans may reflect retries rather than duplicated spans. Cross-check how many requests the dependency actually received before disabling an integration out of suspicion of duplicate data.

For APIs with side effects, retry also relates to business idempotency. The lab uses GET to observe behavior; do not copy retry settings verbatim onto write operations without evaluating the API contract.

## 10. Read Latency from the Waterfall Without Assuming CPU

Datadog Trace View provides flame graph, waterfall, and span list views. The waterfall helps inspect start position, duration, and overlap across spans in a trace. [Source: Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Consider hypothetical numbers:

```text
orders request:         320 ms
inventory HTTP client:  280 ms
inventory server:       240 ms
```

You can prioritize inspecting the inventory call path because it accounts for most of the request's wall-clock time. Yet:

- `320 - 280 = 40 ms` does not automatically equal `orders` CPU time.
- `280 - 240 = 40 ms` does not automatically equal network latency.
- Unexplained gaps may include queuing, serialization, transport, scheduling, or uninstrumented sections.

With two branches running concurrently:

```text
Branch A: 180 ms
Branch B: 260 ms
Total request: around 300 ms in the example
```

Do not add 180 and 260 and conclude the request had to take 440 ms. Inspect how much the branches actually overlap.

A long server span may include I/O wait time, not only code burning CPU. When you need conclusions about CPU or blocking, combine traces with runtime metrics, thread evidence, and appropriate profiling over the same time window.

For streaming responses, also determine which lifecycle the span measures. Time to first byte/chunk and time to stream completion are two different quantities.

## 11. Read Resource, Service, and HTTP Data Properly

Call several different IDs:

```text
/mvc/orders/42
/mvc/orders/43
/mvc/orders/44
```

Business-wise, these three requests belong to the same `/mvc/orders/{id}` route. When reading APM, verify how the resource is actually grouped. Do not construct resource names out of order IDs just to distinguish individual requests.

A useful checklist:

| Element | What to verify |
| --- | --- |
| Incoming service | `orders-mvc` or `orders-webflux` matching the app |
| Environment/version | Matches the lab build under test |
| Resource | Meaningful route grouping, not exploding per ID |
| HTTP method/status | Reflects the call under investigation |
| Peer/dependency | Right target host/service |
| Exception | Right layer and attempt |
| Trace ID | Connects incoming request to downstream |

The service name of a client span or peer representation can depend on schema and configuration. Do not demand that the client span carry the name `inventory-lab` simply because the target server uses that service; inspect the distributed trace relationship and peer attributes instead.

For URLs, headers, and query parameters, collect only what serves investigation. Access tokens, credentials, and personal data should not become lab tags. This lesson uses only synthetic IDs, delays, and agreed error modes.

## 12. Use Logs to Explain a Specific Trace

Logs can clarify when the application started calling a dependency, received an error, or returned a fallback. When correlation is configured properly, opening logs from a trace avoids matching lines merely by nearby timestamps.

The Datadog Java tracer supports injecting trace ID and span ID into the logging context via log injection config; the logging layout or JSON encoder still needs to emit and parse the corresponding fields properly. [Source: Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

A helpful application log might contain:

```json
{
  "message": "Inventory lookup failed",
  "lab_case": "java-spring-boot-004",
  "client_type": "webclient",
  "outcome": "timeout"
}
```

Trace/span IDs should be added by the supported logging mechanism; do not copy IDs from another request into a log to fake a link.

In reactive code, check logs inside the callback actually executing and verify the active context there. A log written during publisher assembly and a log written when the publisher emits signals can occur at different times.

If traces exist without logs, check log collection, parsing, indexes, and retention. If logs have IDs yet lack a client span, revisit the integration and lifecycle rather than treating it as solely a log display bug.

## 13. Lab Exercise: Four Scenarios per Web Stack

Run the controllers across three separate lab applications. The MVC app uses the web starter; the WebFlux app uses the webflux starter; the inventory stub uses MVC. The DTOs in the examples reside separately inside each application.

### Step 1 — Verify the Baseline

Send one successful request through MVC and one through WebFlux. Open the respective traces and record the three server–client–server boundaries.

Do not compare the performance of the two stacks from a single first request: warm-up, class loading, and connection establishment can skew it. The goal of this step is to verify data and relationships.

### Step 2 — Introduce Known Latency

Increase `delayMs` from 100 to 500, still below the lesson's timeout. Send a small number of requests and record:

- Caller-observed HTTP duration.
- `orders` server span duration.
- Client span duration.
- `inventory` server span duration.
- Unexplained gaps.

The qualitative expectation is that the increased dependency wait shows up along the call path. Do not require span numbers to equal the exact sleep value because other overhead exists.

### Step 3 — Generate an Error Response

Use `mode=error`. Compare the 503 status on inventory, the exception on the client, and the HTTP response from orders.

If you add handlers or fallbacks to experiment, use a separate run. Document before/after behavior clearly and do not rely solely on span error color.

### Step 4 — Trigger a Timeout

Use `delayMs=2500`. Observe whether the call receives a response or times out first, how the incoming request ends, and when inventory finishes.

With WebFlux, note that the `timeout` operator and the connector timeout are two different scopes. With MVC, confirm the request factory matches the configuration being read.

### Step 5 — Evaluate Context and Attempt Counts

If testing schedulers or retries, change only one factor per run. Count the actual HTTP requests arriving at inventory and compare against the number of client spans.

A client span outside the incoming trace must be investigated separately from multiple client spans caused by retries. Both can look like "unusual traces" yet have different causes.

### Step 6 — Save an Evidence Table

| Case | Stack | Incoming HTTP | Client status/exception | Attempts | Trace ID | Notes |
| --- | --- | --- | --- | ---: | --- | --- |
| Baseline | MVC/WebFlux | Fill actual | Fill actual | Fill actual | Fill actual | Complete relationship? |
| Slow dependency | MVC/WebFlux | Fill actual | Fill actual | Fill actual | Fill actual | Where is slowness? |
| Dependency 503 | MVC/WebFlux | Fill actual | Fill actual | Fill actual | Fill actual | Was error transformed? |
| Timeout | MVC/WebFlux | Fill actual | Fill actual | Fill actual | Fill actual | Which lifecycle ended first? |

Stop test traffic and restore lab options when finished. The code samples in this lesson do not replace real project testing and configuration.

## 14. Triage Missing or Hard-to-Explain Spans

| Symptom | Priority check |
| --- | --- |
| No server span | Agent attached to right JVM, actual server, compatibility, and ingest data |
| Server span exists, HTTP client span missing | Actual client/transport, matching integration, and whether call ran |
| Client span exists, downstream missing | Target tracer, propagation, proxy, and sampling |
| Downstream is in a separate trace | Context injection/extraction and async boundaries |
| Multiple similar client spans | Retries, multiple subscriptions, multiple instrumentation layers |
| WebFlux controller looks too short | Viewing method span or request lifecycle? |
| Server returns 200 while dependency fails | Fallbacks, handlers, and business outcomes |
| Root span long, child spans short | Uninstrumented waits, serialization, scheduling, or other work |
| Routes split per ID | Resource normalization and naming rules |
| Trace seen just now disappears on search | Live vs. indexed source, sampling, retention, and time range |

If an application uses multiple tracing mechanisms simultaneously, determine which component creates each span and propagates context. Do not disable a mechanism based solely on span count; prove whether data is duplicated or describes different layers.

Certain durations outside the request server span also deserve attention. For example, queuing at a proxy or before the server begins processing does not automatically show up inside controller code. Compare caller-side timing with the trace to identify unobserved segments.

## 15. Self-Assessment via an Investigation Scenario

Suppose `orders-webflux` shows rising p95, server CPU does not rise noticeably, and some requests still return 200. A sample trace shows three consecutive inventory calls followed by a fallback log.

A sound conclusion must check:

1. Are the three calls three retry attempts?
2. Did each attempt end with an HTTP response or a timeout?
3. Where did the fallback convert the error into a 200 response?
4. Do the calls share the same trace context as the incoming request?
5. Did latency increase from dependency wait, retry configuration, or something else?
6. Is the sample set of traces sufficient to generalize to the overall p95?

There is not enough evidence to say "WebFlux is slow" from the framework name alone. Nor is there enough to say "CPU is low so the system is healthy" when requests are waiting on a dependency and returning degraded responses.

The learning outcome to achieve is explaining a trace via application behavior: which stack received the request, where the HTTP call ran, how context propagated, how errors were handled, and which boundary held the time. That is the basis for using Datadog to investigate Spring MVC, WebFlux, and HTTP clients with evidence.