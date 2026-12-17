# Graceful Shutdown, Library Upgrades, and Runtime Configuration Verification

A new release can pass health checks cleanly and still drop orders. Suppose the Orders Service is handling `POST /orders`; while calling Inventory over an HTTP client, the container receives a termination signal. If the application closes the connection pool or event loop before active requests finish, the client may throw I/O errors, trigger unsafe retries, or leave transactions with unknown outcomes. In another rollout, an upgraded HTTP library silently changes default timeouts, redirects, TLS behavior, or pool sizing, while dashboards still display the *desired* settings from the old YAML file. Both incidents stem from the same principle: **client lifecycles and effective runtime configuration must be explicitly managed, verified, and tested under load**.

This article belongs to the **Operations and Incidents** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients for service integration, covering URIs, headers, methods, and responses through authentication, timeouts, retries, connection management, JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and fault testing. Its direct focus is **graceful shutdown, library upgrades, and verifying effective runtime configuration** for outbound HTTP clients.

> **Principle:** Stop admitting new work → finish or bound-cancel in-flight work within the deadline → close response bodies, connection pools, schedulers, and exporters in ownership order → verify no active/pending resources remain. When upgrading libraries, verify the *effective runtime configuration* and actual connection behavior via integration tests rather than assuming values from a single config file.

Hosts like `inventory.example` and `payments.example`, IDs, secrets, and durations in examples are synthetic. Java snippets target JDK 21 and compatible Spring Boot/Spring Framework libraries. **Defaults in Spring Boot, Reactor Netty, and Apache HttpClient change across versions**: check the documentation for the exact version pinned in your build artifact before applying.

## 1. Scenario: Rolling Update Drops Orders Responses

~~~mermaid
sequenceDiagram
    autonumber
    participant LB as Load balancer
    participant O as Orders Pod A
    participant I as Inventory
    participant DB as Orders DB
    LB->>O: POST /orders
    O->>I: Reserve stock (outbound HTTP)
    Note over O: SIGTERM / Pod terminating
    O->>O: Stop admission of new work
    I-->>O: 200 reserved
    O->>DB: Commit order
    DB-->>O: Commit OK
    O-->>LB: 201 Created
    O->>O: Close outbound HTTP resources
~~~

This is the ideal flow. If the connection pool is disposed before Inventory responds, or the process receives `SIGKILL` before sending the response, the caller may time out even though the server committed. The caller's client must treat this as an **ambiguous outcome** and apply reconciliation/idempotency per contract. Graceful shutdown reduces dropped requests; it **does not guarantee exactly-once effects** and does not roll back downstream commits.

### 1.1. Four Kinds of "Closing" to Distinguish

| Component | Role | Proper Shutdown |
| --- | --- | --- |
| Inbound HTTP server | Accepts requests from users/gateways | Stop accepting new requests, drain in-flight |
| Outbound HTTP client | Calls Inventory/Payment | Stop issuing new calls, complete/cancel in-flight, close pool |
| Background workers | Retries, queue consumers, scheduled tasks | Stop intake, drain/cancel jobs, checkpoint |
| Telemetry/DB/messaging | Exports logs/traces, transactions, messages | Flush or close after producers stop within deadline |

**Spring Boot web server graceful shutdown does not automatically ensure that all outbound clients and custom executors shut down properly.** It covers only part of the lifecycle; ownership of connection managers, raw Reactor Netty resources, and background jobs must be designed explicitly.

### 1.2. Expected Outcomes During a Deployment

- No new inbound work is routed to a draining instance, except requests already accepted before the boundary.
- Normal in-flight requests finish while deadline remains.
- Requests exceeding the deadline undergo clean cancellation/timeout instead of hanging forever.
- Open streaming bodies are closed/cancelled; leased/pending connections are returned to the pool.
- No unbounded retries occur while the service is shutting down.
- The process exits before the orchestrator's deadline; if force-killed, the event is measured and investigated.
- New instances serve traffic with **proven runtime configuration**: TLS, proxy, connect/response/acquire timeouts, retries, pool sizing, and headers.

## 2. Instance Lifecycle State Machine

A useful operational model:

~~~mermaid
flowchart TD
    A["STARTING"] -->|Initialization OK| B["READY"]
    B -->|Termination requested| C["DRAINING"]
    C -->|No in-flight work| D["CLOSING_RESOURCES"]
    C -->|Grace deadline exhausted| E["CANCEL_REMAINING"]
    E --> D
    D -->|Resources disposed| F["TERMINATED"]
    C -->|OS forced kill| G["FORCED_TERMINATION"]
    D -->|OS forced kill| G
~~~

This state machine is an **application-defined model**, not literal state names published by Spring Boot.

### 2.1. Admission and Draining

When transitioning `READY → DRAINING`:

1. Stop creating new logical operations from HTTP ingress, schedulers, or queue consumers per policy.
2. Signal the orchestrator/load balancer to stop sending **new traffic**.
3. Keep outbound HTTP clients and connection pools active so already-admitted requests can finish.
4. Record in-flight counts, active/pending pool metrics, and the grace deadline.
5. Wait for all tasks to finish; if the deadline expires, cancel according to operation type.

Note: a load balancer may still send a few requests over existing keep-alive connections during propagation delay. Never assume flipping readiness stops all upstream traffic instantaneously.

### 2.2. Close Resources Only When No Owners Remain

**Wrong order:** `dispose connection pool → wait for in-flight`. Requests waiting on responses may be aborted before they have a chance to return results.

**Correct principle:** `stop intake → await in-flight/bounded cancellation → close response bodies → dispose pools/event loops → flush telemetry`. Actual ordering may diverge from Spring `SmartLifecycle` phases or bean destruction order and must be tested. If a background job still uses the client, the job's owner must stop before the client closes.

### 2.3. Deadline Is a Global Budget

Suppose the orchestrator grants 45 seconds before force-kill. An **illustrative** budget:

| Phase | Budget | Exit Condition |
| --- | ---: | --- |
| Stop receiving traffic / propagation | 5s | Readiness false, load balancer draining |
| In-flight HTTP work | 25s | Active requests reach 0 |
| Cancel / cleanup | 10s | Active outbound calls, buffers, workers terminate |
| Flush logs/traces, process exit | 5s | Clean exit before force-kill |

Total = 45s, while reserving margin for scheduler/container overhead and verifying whether phases overlap. Never set every layer's timeout to 45s; stacked timeouts will exceed the overall grace period.

## 3. HTTP Server Shutdown Differs From Outbound Client Shutdown

Spring Boot graceful shutdown handles the **inbound server**. Apache `CloseableHttpClient` or JDK `HttpClient`, Reactor Netty's `ConnectionProvider`, scheduled retry executors, and upload streams each retain their own lifecycles.

### 3.1. Spring Boot Server Graceful Shutdown

Illustrative Spring Boot configuration:

~~~yaml
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
server:
  shutdown: graceful
~~~

**Version note:** Newer Spring Boot releases may enable graceful shutdown by default, whereas earlier 3.x lines required `server.shutdown=graceful`. Do not assume defaults from the framework name alone. Verify your exact version against [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html), inspect the effective property, and send a real termination signal in an integration test.

`spring.lifecycle.timeout-per-shutdown-phase` is a budget **per phase** of `SmartLifecycle`; it does not automatically act as a global deadline across all client resources or match `terminationGracePeriodSeconds`. Clarify phases, bean lifecycles, and orchestration budgets separately.

### 3.2. Embedded Server Caveats

Tomcat, Jetty, and Reactor Netty each behave differently when rejecting new connections/requests; versions vary between closing at the network layer or returning a status code. Do not write tests asserting that every server must return `503` during drain. Check the actual server engine running and assert the core invariants: **no new unauthorized work admitted, in-flight work processed within the grace budget**.

### 3.3. Do Not Use Readiness as Liveness

- **Readiness:** whether the instance should receive **new traffic**.
- **Liveness:** whether the instance is broken and must be restarted.
- **Startup probe:** allows slow startup without liveness killing the container prematurely.

During shutdown, readiness becoming false is normal; never force liveness to fail just to kill the process immediately. Kubernetes manages Pod termination and `EndpointSlices` separately; application readiness is part of admission policy, not a replacement for the termination lifecycle.

## 4. Kubernetes Termination and Time Budgets

In Kubernetes, once a Pod is marked Terminating, `EndpointSlices` update readiness state; kubelet executes `preStop` if configured, sends TERM/stop signal to the container runtime, waits up to `terminationGracePeriodSeconds`, and may then send `SIGKILL`. Exact ordering and latencies depend on the runtime and orchestrator; **readiness removal and SIGTERM are not atomic**.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders
          image: registry.example/orders:2026-12
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
~~~

This is an **illustrative manifest**; probe groups, network security, ports, TLS, and images must fit the application. `/actuator/health/readiness` and `/liveness` must be configured and exposed appropriately in Spring Boot. Never expose Actuator endpoints containing sensitive runtime configuration publicly.

### 4.1. `preStop` Is Not "Free" Budget

If `preStop` exists, it runs **inside the same termination grace period**. If `preStop` sleeps 15s out of a 20s grace period, the application gets almost no time left to drain. If a `preStop` delay is needed so gateways can update endpoints, measure real propagation time, keep the delay small, and ensure `SIGTERM` still triggers the full lifecycle.

### 4.2. PID 1 and Signal Delivery

In a container, a shell wrapper without `exec` may fail to forward `SIGTERM` to the JVM. When the JVM never sees the signal and the application context never closes, shutdown hooks do not run; kubelet exhausts the grace period and kills the process. Test with real container orchestration instead of assuming Ctrl-C in an IDE behaves identically.

### 4.3. Four Timestamps to Measure

~~~text
T0 Pod terminating
T1 Endpoint no longer receives normal new traffic
T2 JVM receives TERM and starts drain
T3 Last in-flight response completes
T4 HTTP client pools/executors stopped, process exits
~~~

Track `T3−T2` (drain latency), `T4−T2` (shutdown duration), failed requests between T0–T4, and forced kills. Never emit a metric like "graceful shutdown took 20s" without knowing whether it measures ingress drain or outbound cleanup.

## 5. In-Flight Operations and Ambiguous Outcome Risk

A request sending `POST /payments` might receive `201` just before shutdown. If the application commits the order and the process dies before the caller receives `201`, the caller sees a timeout or connection reset even though payment succeeded.

**Do not treat graceful shutdown as an exactly-once guarantee.** Sound design generally requires:

- Idempotency keys for write operations when supported by the API.
- Reconciliation or operation status endpoints to verify outcomes after timeouts.
- Transactional outbox to prevent lost events between DB commit and message delivery.
- Retry budgets and deadline/cancellation propagation per contract.
- Distinguishing `connect timeout`, `response timeout`, `pool acquire timeout`, and `server 5xx`.

### 5.1. Cancellation Policy by Operation Type

| Work Type | Action Near Grace Period Expiration |
| --- | --- |
| In-flight idempotent GET | Cancel/close at deadline; caller can retry if valid |
| PUT/POST with idempotency key | Cancel client call while retaining durable intent/key to resolve outcome |
| POST without idempotency support | Do not retry blindly; reconcile state or compensate |
| Streaming download | Close stream, delete temp file, never publish partial artifact |
| Streaming upload | Stop publisher, close source, verify whether server received complete payload |
| Long-running background task | Checkpoint/defer if supported; use job ID/outbox |
| WebSocket/SSE | Dedicated draining/close protocol rather than a single HTTP request timeout |

## 6. Resource Lifecycle: Who Owns the HTTP Client?

A client shared across calls should normally live for the **application lifecycle**. Creating a new client per request forfeits connection reuse, increases DNS/TLS handshakes, and spawns extra thread pools. Yet if the service fails to close the client/connection manager on shutdown, active event loops, sockets, or requests can keep the process alive past the grace period.

### 6.1. Ownership Diagram

~~~text
ApplicationContext
  + OrdersGateway
      + RestClient (API facade)
        + ClientHttpRequestFactory
          + Apache CloseableHttpClient
            + PoolingHttpClientConnectionManager
  + InventoryReactiveGateway
      + WebClient
        + ReactorClientHttpConnector
          + ConnectionProvider
          + LoopResources
  + RetryExecutor / JobConsumer
  + Tracer / Metrics / Exporter
~~~

**Rule:** Every resource should have **one lifecycle owner**. Never let one gateway dispose a shared provider used by two other gateways; never manually dispose a resource managed by Spring Boot mid-request.

### 6.2. Closing in Dependency Order

1. Stop ingress, schedulers, and queue consumers so no new calls originate.
2. Wait for in-flight gateways and retries to complete or be cancelled within deadline.
3. Close streamed response bodies and request publishers.
4. Dispose/close HTTP client connection pools and event loop resources owned by the application.
5. Flush logs/traces/metrics within budget and close exporters.
6. Close the application context and exit the process.

Spring bean destruction order and `SmartLifecycle` phases may differ from the idealized diagram; **verify with a real termination test** rather than trusting wiring diagrams alone.

## 7. JDK HttpClient: Bounded Shutdown on JDK 21+

Starting in **JDK 21**, `java.net.http.HttpClient` provides `shutdown()`, `awaitTermination(Duration)`, `shutdownNow()`, `isTerminated()`, and `close()`. `shutdown()` stops accepting new requests and allows submitted requests to finish **without blocking**. `close()` initiates an orderly shutdown **and waits for completion**, which can block indefinitely if body publishers/subscribers remain open. `shutdownNow()` makes a best-effort attempt to cancel operations, **with no guarantee** that all threads or network exchanges terminate immediately.

### 7.1. Bounded Shutdown Example

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

public final class JdkClientLifecycle {
    private JdkClientLifecycle() {}

    public static boolean stop(
            HttpClient client, Duration grace)
            throws InterruptedException {

        client.shutdown(); // Stop accepting new requests.

        if (client.awaitTermination(grace)) {
            return true;
        }

        client.shutdownNow(); // Best effort cancellation.
        return client.awaitTermination(Duration.ofSeconds(2));
    }
}
~~~

This code uses **JDK 21+ APIs**. The caller must enforce an overall shutdown budget at the application/orchestrator layer and handle `InterruptedException`: restore the interrupt flag at the appropriate boundary, record metrics, and never report a clean shutdown if this returns `false`. `shutdownNow()` is not a "synchronous force kill," and this snippet alone cannot prove every socket is closed.

### 7.2. Why `client.close()` Can Hang the Application

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

// If response.body() has not been closed or read to EOF:
client.close(); // Can wait indefinitely / exceed grace period.
~~~

Per the JDK API, streaming response bodies such as `ofInputStream()`, `ofLines()`, or `ofPublisher()` must be read, cancelled, or closed per contract for orderly shutdown to complete. A custom `BodySubscriber` that neither requests data nor cancels its subscription can also prevent client termination. Shutdown handlers must track owned open response bodies and clean them up before awaiting `awaitTermination`. See: [JDK 21 HttpClient lifecycle](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html).

### 7.3. JDK 17 and JDK 21 Do Not Share the Same Shutdown API

`shutdown()`, `awaitTermination()`, and `close()` **do not exist on JDK 17's public `HttpClient` API**. Code that builds on JDK 21 will fail to compile under `--release 17` if it calls those methods. On JDK 17, manage lifecycles by closing/cancelling bodies and managing executors/admission at the application layer; do not copy JDK 21's `HttpClient.close()` into a Java 17 project and claim dual compatibility.

### 7.4. Do Not Close or Recreate a JDK Client Per Method Call

~~~java
// ANTI-PATTERN: creating a new HttpClient for every request.
HttpClient client = HttpClient.newHttpClient();
return client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

Create one singleton/application-scoped client per destination policy, reuse it across calls, and stop it during application shutdown. If different downstreams require distinct SSL, proxy, or auth settings, create separate clearly owned client instances instead of mutating a global client across requests.

## 8. Apache HttpClient 5: Close the Client After Draining

In Apache HttpClient 5 Classic, `CloseableHttpClient` and `PoolingHttpClientConnectionManager` have separate lifecycles. An open `CloseableHttpResponse` holds a lease; wait for all active requests and response bodies to be consumed/closed **before closing the client**.

### 8.1. Application-Scoped Configuration

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(10)
                .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .evictExpiredConnections()
        .build();
~~~

This snippet demonstrates connection manager and client ownership only; timeouts, pool sizing, authentication, and TLS depend on workload. When Spring manages a `@Bean(destroyMethod="close")` for `CloseableHttpClient`, avoid calling `close` inside request handlers and avoid having multiple beans close a shared manager.

### 8.2. Inspecting the Pool Before Closing

~~~java
var stats = manager.getTotalStats();
System.out.printf(
        "leased=%d available=%d pending=%d max=%d%n",
        stats.getLeased(),
        stats.getAvailable(),
        stats.getPending(),
        stats.getMax());
~~~

Read `getStats(route)` to distinguish a hot route from the total pool. During graceful shutdown:

1. Stop issuing new calls to this client.
2. Wait for current calls and response bodies to finish within the deadline.
3. If the budget expires, cancel remaining requests per ownership rules.
4. Record a final leased/pending snapshot.
5. Call `apacheClient.close()` once via its lifecycle owner.

Never assume `close()` proves downstream requests succeeded. If a body is closed mid-stream, the connection may be discarded rather than reused; that is expected during forced cleanup.

### 8.3. Apache Classic Differs From Apache Async

`CloseableHttpAsyncClient` has its own `start()` and close/shutdown mechanics; do not apply blocking Classic close logic to an Async client. If an upgrade switches from Classic to Async, re-test backpressure, event loop ownership, connection manager behavior, and cancellation. [Apache HttpClient connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html) documents the two distinct manager types.

### 8.4. Shutdown While Leases Are Still Held

If a client has max pool 1, request A holds a response body stream, and request B waits for a lease: closing the manager while waiting on B typically leaves B unable to proceed. The right order is to close/cancel response A, stop or complete B within the deadline, and **only then** dispose the manager. An integration test with max pool 1 and a fake slow server exposes this race immediately.

## 9. Spring RestClient: Facade and Request Factory Ownership

`RestClient` is a facade backed by a `ClientHttpRequestFactory`; the underlying transport may be JDK, Apache HttpClient 5, or another engine. **You cannot infer lifecycle, pooling, or timeout behavior from the name `RestClient` alone.**

### 9.1. Application-Owned Apache Client

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

@Configuration
public class OutboundClients {
    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(10)
                .build();
        return HttpClients.custom()
                .setConnectionManager(manager)
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            CloseableHttpClient inventoryApacheClient,
            RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.example")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(
                                inventoryApacheClient))
                .build();
    }
}
~~~

This is the bean ownership pattern for Apache HttpClient 5 compatible with Spring Framework using HttpComponents 5. Additional TLS, credentials, proxy, and request timeout settings must be managed on this factory. Inject Spring Boot's auto-configured `RestClient.Builder` when tracing/observation is enabled; creating a standalone builder drops interceptors and observation hooks. By default, `CloseableHttpClient` owns the manager built here; if `setConnectionManagerShared(true)` is set, the manager lifecycle must be managed separately instead of relying on `client.close()`.

### 9.2. Bean Lifecycle Does Not Guarantee Business Drain Order

`@Bean(destroyMethod="close")` instructs Spring to close the resource when the context stops, but if a custom retry scheduler or background worker still calls the client, the bean may close while tasks are active. Design an owner coordinator that stops producers first, awaits active calls, and then closes the transport in the bean destroy hook. Verify `SmartLifecycle` phase ordering for your Spring version.

### 9.3. Never Return a Response Stream Outside `exchange()`

~~~java
// WRONG: once the callback exits, the response may already be closed.
InputStream stream = client.get()
        .uri("/downloads/{id}", id)
        .exchange((request, response) -> response.getBody());
~~~

Instead, copy/consume the body inside the callback or use a streaming API with explicit lifecycle ownership. Unclosed response bodies can hang JDK/Apache client shutdown because leases are never released.

## 10. Spring WebClient / Reactor Netty: Global vs Owned Resources

`WebClient` can run on Reactor Netty or another HTTP connector. For Reactor Netty, distinguish:

- **Global resources:** `HttpResources` shares event loops and connection pools process-wide.
- **Custom ConnectionProvider:** a pool created by the application for a specific dependency.
- **Custom LoopResources:** application-created event loops with their own shutdown lifecycle.
- **Spring-managed ReactorResourceFactory:** ties global/loop resources to the `ApplicationContext`.

### 10.1. Custom Provider With a Bounded Pool

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider =
        ConnectionProvider.builder("inventory-outbound")
                .maxConnections(20)
                .pendingAcquireMaxCount(40)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .disposeTimeout(Duration.ofSeconds(5))
                .metrics(true)
                .build();

HttpClient nettyClient = HttpClient.create(provider);
WebClient inventoryWebClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .baseUrl("https://inventory.example")
        .build();
~~~

`disposeTimeout` bounds pending acquires during provider disposal per [Reactor Netty Connection Provider](https://projectreactor.io/docs/netty/release/reference/http-client.html). **It is not a grace period for full HTTP business requests**, and once disposal starts, new acquires can fail fast. Dispose only after operations relying on the provider have drained or been cleanly cancelled.

### 10.2. Disposing a Custom Provider

~~~java
import java.time.Duration;

// Call only after stopping consumers and draining in-flight calls.
provider.disposeLater()
        .block(Duration.ofSeconds(8)); // Bounded wait at shutdown boundary.
~~~

Avoid calling `block()` on a Reactor Netty event loop; execute it on an appropriate lifecycle thread. If `block` times out, log the failure and proceed with shutdown per policy. Per the API, `disposeLater` initiates disposal; it does not mean "keep the provider alive until someone subscribes."

### 10.3. Never Dispose Global Resources Prematurely

~~~java
// RISKY: affects every client using global Reactor Netty resources.
HttpResources.disposeLoopsAndConnections();
~~~

If a service runs multiple `WebClient`s on the default global `HttpResources`, disposing it when one gateway bean stops breaks the remaining clients. When a Spring application context may restart within the same JVM (e.g. WAR/container), Spring offers `ReactorResourceFactory` to tie global resources to the `ApplicationContext`; see [WebClient Configuration and Resources](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html).

### 10.4. Reactive Cancellation Must Reach the Connector

Cancelling a `Mono`/`Flux` tells the caller to ignore future output, yet if a custom callback retains a `DataBuffer`, stream, or independent retry task, resources stay pinned. Tests must prove pending/active connections drop and subsequent requests succeed. **`subscription.dispose()` or `Mono.timeout()` alone does not prove the pool is clean.**

## 11. Retries, Timeouts, and Shutdown: Cut Loops in Time

A call with `maxAttempts=5` and long backoffs can easily outlast shutdown. If retries continue once the process enters `DRAINING`, the retry scheduler keeps generating new work after ingress stopped.

### 11.1. Policy During Draining

| State | New Call | Retrying an In-Flight Call |
| --- | --- | --- |
| READY | Allowed per quota | Allowed per retry contract |
| DRAINING, budget remaining | Reject new logical operations | Continue only if within remaining deadline and safe |
| DRAINING, budget nearly exhausted | Reject/defer | Cancel or stop retrying; persist durable intent if needed |
| CLOSING_RESOURCES | Reject | Must not initiate new connection acquires |
| TERMINATED | No | No |

Do not raise `connectTimeout=10s` or `maxAttempts=10` just because "shutdown sees timeouts." That pushes more requests past the grace period and increases ambiguous outcomes.

### 11.2. Budget Propagation

~~~text
Pod remaining shutdown grace = 18s
Current user request remaining deadline = 9s
Inventory request configured timeout = 12s

Effective per-attempt budget <= min(18s - cleanupMargin, 9s, 12s)
~~~

An operation has its own deadline, while Pod grace period acts as an outer cap. Never treat the 18s grace period as permission to keep running when the caller timed out after 9s. Retry policies must account for backoff and connection acquire time.

### 11.3. Never Unsafely Cancel a Committed Request

Cancelling an outbound Payment request just as the response arrives can leave the payment executed while Orders lacks confirmation. Combine idempotency keys, operation status/reconciliation, or audit workflows; after a restart, never automatically "retry the POST" without knowing its prior outcome.

## 12. Observability Signals for Shutdown

Metrics and logs to monitor:

| Signal | What It Diagnoses | Safe Labels |
| --- | --- | --- |
| `application.shutdown.duration` | Total shutdown duration | service, environment, outcome |
| `application.shutdown.inflight` | Remaining requests/jobs | operation category |
| `http.client.active` | Outbound in-flight calls | dependency alias, method |
| `http.client.pool.leased` | Leased connections | dependency/route template |
| `http.client.pool.pending` | Pending acquires | dependency |
| `http.client.pool.acquire.timeout` | Pool starvation | dependency |
| `http.client.cancelled` | Cancelled during shutdown | reason=deadline/draining |
| `http.client.errors` | Post-termination transport errors | type, dependency |
| `application.shutdown.forced` | Forced kills | service, version |
| `observability.exporter.dropped` | Telemetry dropped on flush | signal type |

These are **illustrative metric names**, not a built-in Micrometer/OpenTelemetry catalog. Map them to your runtime/registry names and keep raw URIs, trace IDs, customer IDs, tokens, and request bodies out of labels.

### 12.1. Illustrative Structured Event

~~~json
{
  "event": "shutdown_drain_complete",
  "service": "orders",
  "release": "orders-2026.12.11.1",
  "instance": "orders-pod-a",
  "drainDurationMs": 8250,
  "inflightAtStart": 17,
  "inflightAtEnd": 0,
  "outboundPoolPending": 0,
  "result": "graceful"
}
~~~

Logs should carry release identifier, process/instance ID, and event timestamp; omit credentials, raw config dumps, bearer tokens, and tenant-level business data. When `SIGKILL` occurs, the process cannot emit a "forced kill" log; infer it from orchestrator termination events, exit status, and correlated telemetry.

## 13. Why Upgrading an HTTP Library Is an Operational Change

Upgrading `httpclient5`, `reactor-netty-http`, Spring Boot, or the JDK can alter behavior without touching business code:

| Area | Example Upgrade Risk | Verification Method |
| --- | --- | --- |
| Dependency graph | BOM pulls a different Netty version | Resolved runtime dependency tree |
| Pool defaults | Max connections, pending acquire, eviction change | Pool metrics + concurrent load test |
| Timeouts | Connect, response, or read-idle semantics change | Fault-injected slow server |
| TLS | Supported versions/ciphers/truststore behavior differ | TLS handshake integration test |
| ALPN/HTTP/2 | Negotiates HTTP/2 instead of 1.1 or vice versa | `HttpResponse.version()` / transport logs |
| Proxy | `ProxySelector`, HTTP CONNECT, auth behavior differ | Local proxy capture |
| Retry/redirect | Handling of 307/308, 429/503, or body publishers changes | Multi-hop mocked tests |
| Headers | Compression, transfer-encoding, default user-agent | Wire-level capture |
| Connection reuse | Eviction, keep-alive, idle TTL change | Multi-request pool tests |
| Reactive buffers | Ref-count/discard/cancel semantics change | Leak detector + cancellation tests |
| Instrumentation | Client observations/spans duplicated or dropped | Parent trace/metrics tests |
| Shutdown | API and event loop disposal behavior differ | SIGTERM/drain test |

Upgrading a dependency means more than "it still compiles." **Compatibility** spans source/binary APIs, runtime behavior, wire protocols, operational metrics, and security posture.

### 13.1. Classifying Changes

1. **Patch upgrade:** still carries regression risk; run focused TLS/timeout/pool tests.
2. **Minor upgrade:** review new defaults, deprecations, HTTP/2 behavior, and API migration notes.
3. **Major upgrade:** build a full migration plan and compatibility matrix; never assume automatic compatibility.
4. **JDK upgrade:** check new APIs, TLS providers, ALPN, networking defaults, and JVM flags.
5. **Spring Boot upgrade:** review curated dependency versions in the BOM, actuator/tracing changes, and request factory selection.

Never blindly pick "latest"; verify mutual compatibility across the JDK, Spring Framework/Boot, Reactor Netty, Apache HttpClient, native Netty transports, and OpenTelemetry/agents.

## 14. Dependency Management: The Source of Truth Is the Resolved Runtime Classpath

Spring Boot's BOM curates a compatible set of versions; manually overriding a transitive dependency can break that tested set. [Spring Boot Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html) emphasizes curated dependency versions. That does not forbid overrides for security fixes, but it means overrides **must be evaluated and tested**.

### 14.1. Build Declarations Are Not the Resolved Runtime

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    // Dependency versions may be managed by the Spring Boot BOM.
}
~~~

An application may end up with multiple HTTP clients and transports because both MVC and WebFlux sit on the classpath. This can affect the default `RestClient` request factory, Reactor Netty connector, test bootstrapping, and auto-configuration. **Never guess** the transport from starter names; inspect the actual runtime bean and request factory.

### 14.2. Commands to Inspect the Dependency Graph

~~~bash
# Run manually in an appropriate project when authorized:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency httpclient5 --configuration runtimeClasspath
./gradlew dependencyInsight --dependency reactor-netty-http --configuration runtimeClasspath
./gradlew dependencyInsight --dependency netty-handler --configuration runtimeClasspath
~~~

~~~bash
# Maven equivalents:
mvn dependency:tree -Dverbose
mvn dependency:tree -Dincludes=org.apache.httpcomponents.client5:httpclient5
mvn dependency:tree -Dincludes=io.projectreactor.netty:reactor-netty-http
~~~

These commands are **learner guidance**, not actions being executed against this repository. Behavior may vary by build tool plugin and version. Record **resolved runtime versions**, not just direct `implementation` declarations. With Gradle, use dependency locking/verification metadata where appropriate; with Maven, use `dependencyManagement`, Enforcer, and BOMs per project convention.

### 14.3. Upgrade Inventory

~~~text
Release artifact digest:
JDK vendor/version:
Spring Boot/Spring Framework:
Spring WebClient/Reactor Netty/Netty:
Apache HttpClient 5/Core 5:
OpenTelemetry/Micrometer/agent:
Native DNS/TLS transport libraries:
Active profiles:
Config source revision:
~~~

Record this under controlled release/audit metadata without logging secrets or full environment variables. If the artifact overrides dependencies, document the reason, scope, and removal plan.

### 14.4. SBOM and Security Advisories

Use SBOMs (CycloneDX/SPDX), vulnerability scanners, and vendor advisories to identify flaws in Netty, Apache HttpClient, TLS/HTTP parsing, or transitive dependencies. **A CVSS score alone does not measure your system's actual risk**; assess exploit preconditions, reachability, exposed endpoints, fixes, and regression risk. Never delay critical security patches solely because "patches are usually safe"—nor pull a standalone Netty jar outside the BOM without running compatibility tests.

## 15. Upgrade Playbook: Before – During – After

### 15.1. Before the Upgrade

- Record current versions, runtime classpath, JDK, client engines, and a config snapshot.
- Document expected connect timeout, response timeout, pool limits, retries, TLS/ALPN, proxy, auth, redirects, and shutdown behavior.
- Read release notes, migration guides, and advisories for each library; classify impact.
- Prepare a dependency lock/SBOM diff and a rollback artifact.
- Set up mock HTTP servers, proxies, and TLS endpoints, and record baseline metrics under live traffic.
- Define deployment gates for error rate, p95/p99 latency, pending/leased counts, resets, TLS failures, and graceful drain duration.

### 15.2. During the Upgrade

1. Update **one cohesive group of related dependencies** in a reproducible branch/build.
2. Verify resolved runtime versions and eliminate unintended duplicate or overridden jars.
3. Run the compatibility, fault-injection, and integration test matrix.
4. Capture the new effective configuration snapshot on canary.
5. Deploy to a low-traffic canary; compare **matching workloads**, not peak vs off-peak hours.
6. If metrics and gates pass, ramp traffic gradually within policy.

### 15.3. After the Upgrade

- Confirm the running version via artifact digest/build info, not just image tags.
- Confirm actual transport, HTTP version, TLS/proxy settings, and request paths.
- Compare error rate, latency, connection churn, pool pending, retry amplification, and shutdown faults.
- Record the ship/rollback decision with evidence; archive the config snapshot and SBOM diff.
- Remove obsolete overrides and update runbooks/alerts/dashboards if metric names changed.

## 16. Why Reading `application.yaml` Is Not Enough

Suppose a repository contains:

~~~yaml
outbound:
  inventory:
    connect-timeout: 700ms
    response-timeout: 3s
    max-connections: 40
    pending-acquire-timeout: 500ms
~~~

These are **application-defined custom properties**, not Spring Boot built-in keys. Without `@ConfigurationProperties`/binding code that wires these values into the Apache/Reactor/JDK builder, this file **has zero effect** on the HTTP client's runtime behavior.

### 16.1. Four Layers of "Configuration"

~~~mermaid
flowchart TD
    A["Desired configuration: YAML, env, CLI, defaults"] --> B["Resolved Environment + bound properties"]
    B --> C["Constructed HTTP client/connector/SSL/proxy/pool"]
    C --> D["Observed network behavior: timeout, TLS, route, HTTP version"]
    B --> E["Actuator /env, /configprops"]
    C --> F["Client descriptors + runtime metrics"]
    D --> G["Integration probe and packet/Mock server evidence"]
~~~

| Layer | What It Proves | What It Still Does Not Prove |
| --- | --- | --- |
| Desired configuration | What values the team intended | Whether the running build picked them up |
| Resolved/bound properties | What Spring `Environment`/`@ConfigurationProperties` received | Whether the builder actually used them |
| Constructed client | What policies the object/connector was built with | Whether the server negotiated as intended |
| Network-observed behavior | Actual timeouts, TLS, proxy, redirects, and protocol | Which config source produced them without provenance |

**The operational goal is reconciling all four layers.** A screenshot of `application-prod.yaml` or `/actuator/env` alone cannot prove a timeout is enforced on outbound connections.

### 16.2. Spring Property Source Precedence

Spring Boot evaluates `application.yaml`, profile-specific files, environment variables, JVM system properties, command-line options, config imports, and other sources. Higher-precedence sources override config files. For example:

~~~yaml
# application.yaml
outbound:
  inventory:
    response-timeout: 3s
~~~

~~~text
# An override at deploy time:
OUTBOUND_INVENTORY_RESPONSETIMEOUT=5s
~~~

The runtime value may be **5s** if the property binder applies it properly. Under Spring relaxed binding, dashes are removed when mapping canonical property names to environment variables (e.g. `response-timeout` → `RESPONSETIMEOUT`). Verify against [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) and check property precedence for your version. Never guess from env var naming or a single local file.

### 16.3. `@ConfigurationProperties` for an Explicit Contract

~~~java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(
        prefix = "outbound.inventory",
        ignoreUnknownFields = false)
public record InventoryHttpProperties(
        URI baseUrl,
        Duration connectTimeout,
        Duration responseTimeout,
        int maxConnections,
        Duration pendingAcquireTimeout) {

    public InventoryHttpProperties {
        if (baseUrl == null || !"https".equals(baseUrl.getScheme())) {
            throw new IllegalArgumentException("HTTPS baseUrl required");
        }
        if (connectTimeout == null || connectTimeout.isNegative()
                || connectTimeout.isZero()) {
            throw new IllegalArgumentException(
                    "Positive connectTimeout required");
        }
        if (responseTimeout == null || responseTimeout.isNegative()
                || responseTimeout.isZero()) {
            throw new IllegalArgumentException(
                    "Positive responseTimeout required");
        }
        if (maxConnections < 1) {
            throw new IllegalArgumentException(
                    "maxConnections must be positive");
        }
        if (pendingAcquireTimeout == null
                || pendingAcquireTimeout.isNegative()
                || pendingAcquireTimeout.isZero()) {
            throw new IllegalArgumentException(
                    "Positive pendingAcquireTimeout required");
        }
    }
}
~~~

This record adds constructor validation and represents **application-specific config**. Binding must be enabled via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(InventoryHttpProperties.class)`; constructor validation alone does not prove the HTTP client builder uses these values. Never accept an unvalidated user-supplied `baseUrl`: outbound allowlists and SSRF policies must still be enforced.

### 16.4. Bind First, Then Wire Into the Builder

~~~java
ConnectionProvider provider =
        ConnectionProvider.builder("inventory")
                .maxConnections(props.maxConnections())
                .pendingAcquireTimeout(
                        props.pendingAcquireTimeout())
                .build();

HttpClient http = HttpClient.create(provider)
        .option(
                io.netty.channel.ChannelOption.CONNECT_TIMEOUT_MILLIS,
                Math.toIntExact(props.connectTimeout().toMillis()))
        .responseTimeout(props.responseTimeout());
~~~

This Reactor Netty example creates the client **once per dependency**, not per request. Because `responseTimeout` may be phase-specific, the application still needs an overall deadline. This snippet does not configure pending queue caps, TLS settings, DNS, proxies, or read-idle timeouts: verify the complete policy rather than treating five builder lines as production-ready.

## 17. Actuator: Useful, but Not Complete Proof

Spring Boot Actuator provides `env` and `configprops` to inspect property sources and bound values. Both endpoints apply **sanitization** and risk leaking metadata or secrets if misconfigured; never expose them to the public Internet just to debug.

### 17.1. What Each Endpoint Proves

| Actuator | Purpose | Limitation |
| --- | --- | --- |
| `/actuator/env` | Environment properties, sources, and effective precedence | Does not prove the transport builder consumed them |
| `/actuator/configprops` | Bound `@ConfigurationProperties` beans | Does not prove network behavior; output may be sanitized |
| `/actuator/conditions` | Auto-configuration conditions matched/unmatched | Does not verify custom factories |
| `/actuator/beans` | Bean instances/types | Does not directly reveal safe pools/timeouts |
| `/actuator/health/readiness` | Readiness state | Does not represent every HTTP dependency |
| `/actuator/metrics` | Meter names/data when available | Does not by itself prove TLS/proxy behavior |

Expose management endpoints only over an authenticated management path with RBAC, TLS, IP allowlists, audit logs, and safe `show-values` policies. Never set `management.endpoint.env.show-values=ALWAYS` on the Internet or expose key/truststore passwords. See [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### 17.2. Do Not Mistake Sanitized Values for "Missing Config"

Seeing masked/sanitized Actuator fields does not mean the bean received `null` or failed to load the secret. To prove secrets are applied, use behavioral tests, truststore fingerprints, or certificate diagnostics **without logging secret values**; never enable full value exposure as a debugging shortcut.

### 17.3. Outside Spring Boot

Plain JDK HttpClient or Apache clients lack Actuator. Build a **sanitized runtime client descriptor** at client construction time capturing transport type, version, timeout durations, max connections, and proxy/TLS policy aliases, and verify it in integration tests. Because a descriptor reflects constructor inputs, you still need network-observed behavior to confirm real handshakes and timeouts.

## 18. Verifying Which Transport Is Actually Active

A single service might simultaneously run:

- `RestClient` backed by Apache HttpComponents `HttpComponentsClientHttpRequestFactory`.
- `RestClient` backed by JDK `JdkClientHttpRequestFactory`.
- `WebClient` backed by Reactor Netty `ReactorClientHttpConnector`.
- A custom JDK `java.net.http.HttpClient` for a dedicated dependency.
- A Feign/OkHttp client invoked by another module in the same process.

Two clients targeting the same `baseUrl` can differ in pool sizing, proxy/TLS config, or redirect policy. **Never infer the underlying transport from the HTTP client interface.**

### 18.1. Secret-Free Runtime Descriptor

~~~java
public record OutboundClientDescriptor(
        String dependencyAlias,
        String facadeType,
        String transportType,
        String proxyPolicy,
        String tlsPolicy,
        long connectTimeoutMs,
        long responseTimeoutMs,
        int maxConnections,
        int pendingAcquireMaxCount,
        String configRevision) {}
~~~

Construct the descriptor **inside the transport factory itself**, after bound properties are validated and applied to the builder. Attach the updated descriptor to release metadata on rebuilds. Never store usernames, passwords, proxy credentials, private keys, sensitive internal hostnames, or raw truststore contents inside it.

Illustrative log entry:

~~~json
{
  "event": "outbound_client_config_applied",
  "dependency": "inventory",
  "facade": "WebClient",
  "transport": "ReactorNetty",
  "connectTimeoutMs": 700,
  "responseTimeoutMs": 3000,
  "maxConnections": 40,
  "pendingAcquireMaxCount": 80,
  "tlsPolicy": "internal-mtls-v3",
  "proxyPolicy": "direct-internal",
  "configRevision": "sha256:config-revision-example"
}
~~~

**A descriptor still is not network proof.** A library might ignore a property, apply a different default, or callers might inject a different client. Combine bean wiring assertions, fake-server tests, and runtime observations as shown below.

### 18.2. Which Factory Created `RestClient`?

When using Spring Boot's auto-configured `RestClient.Builder`, avoid replacing it with `RestClient.create()` inside a gateway, as that drops configured observations, interceptors, and request factories. In integration tests, rather than merely asserting the `RestClient` bean exists, use a local server/proxy to verify:

1. Requests go through the configured transport factory.
2. Short timeouts fire against a slow downstream.
3. TLS/certificate validation has not been disabled.
4. Header/`traceparent`/correlation propagation works.
5. Connection pool stats on the **intended manager** change during calls.

When a transport factory hides public getters, test via custom wiring/factory beans or an instrumented fake connector. Never use Java reflection to crack open framework private fields as a production observability mechanism.

## 19. JDK HttpClient: Introspection and On-Wire Verification

JDK `HttpClient` exposes getters for several builder-level options:

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .followRedirects(HttpClient.Redirect.NEVER)
        .proxy(ProxySelector.of(
                new InetSocketAddress("127.0.0.1", 8888)))
        .version(HttpClient.Version.HTTP_2)
        .build();

assert client.connectTimeout()
        .orElseThrow().equals(Duration.ofMillis(700));
assert client.followRedirects() == HttpClient.Redirect.NEVER;
assert client.proxy().isPresent();
assert client.version() == HttpClient.Version.HTTP_2;
~~~

**Limitation:** getters reflect configured preferences. `client.version() == HTTP_2` is the preferred HTTP protocol, **not the protocol actually negotiated**. Upon sending a request:

~~~java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
System.out.println(response.version()); // HTTP_1_1 or HTTP_2
~~~

For HTTPS connections, inspect the TLS session when present:

~~~java
response.sslSession().ifPresent(session -> {
    System.out.println(session.getProtocol());
    System.out.println(session.getCipherSuite());
});
~~~

Never dump private keys, truststore passwords, session secrets, or arbitrary headers. Seeing a negotiated TLS protocol/cipher **does not prove truststore/hostname validation is secure**; run negative tests with untrusted certificates and hostname mismatches.

### 19.1. Request Timeout Is Not Connect Timeout

~~~java
var client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .build();

var request = HttpRequest.newBuilder(target)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
~~~

`client.connectTimeout()` belongs to the client, while `request.timeout()` applies to the HTTP request. With streaming response bodies, pay attention to consumption, body reading, and cancellation lifecycles; do not assume request timeout acts as an invariant total deadline wrapping every custom streaming operation across all JDK versions and handlers.

### 19.2. A Common `RestClient` Wiring Mistake

~~~text
application.yaml: outbound.inventory.connect-timeout=700ms

RestClient.builder().baseUrl(...).build()
  -> custom ClientHttpRequestFactory never applied 700ms

Actual connection: falls back to factory/default timeout
~~~

That is why you must verify the **HTTP request factory** and run a connect fault test rather than reading `Environment` alone.

## 20. Verifying TLS, Hostname Verification, and Truststores

A JDK, Netty, or Apache upgrade can alter TLS providers, ALPN, cipher suites, certificate parsing, or default truststores. A successful production connection does not prove verification policies are enforced.

### 20.1. TLS Test Suite

| Test Endpoint | Expectation |
| --- | --- |
| Server cert signed by trusted test CA, matching SAN | Handshake succeeds |
| SAN mismatches hostname | Connection fails per hostname verification policy |
| Self-signed / unknown CA | Fail closed |
| Expired certificate | Fail closed |
| Server supports only forbidden protocols/ciphers | Fail closed |
| mTLS server requiring client certificate | Only clients with valid keystore/cert succeed |
| Server offering ALPN HTTP/2 | Expected protocol negotiated and recorded |
| Proxy CONNECT to HTTPS | Tunnel and target TLS verification both succeed |

All certificates and keys must be **test fixtures**; never place production secrets in CI. Never disable TLS verification to silence upgrade errors: `trust-all` or `hostnameVerifier=(host,session)->true` turns regression tests into false positives.

### 20.2. A Truststore Is a Policy, Not a Password to Log

Runtime snapshots should record approved aliases, config revisions, or public truststore digests, **never** private keys or passwords. On a `CertificateException`, check the certificate chain/SAN, intermediate CAs, clock skew, proxy interception, TLS provider, and exact truststore path/version used by the running process. Never download a CA over plain HTTP during an incident and blindly trust it.

### 20.3. Server Name, Redirects, and SSRF

TLS hostname verification can pass while a request still reaches an unauthorized host if the URI comes from unvalidated input. Enforce per-dependency destination allowlists and redirect policies; after upgrades, confirm SSRF egress policies remain effective across DNS changes, HTTP redirects, and proxies. TLS is one layer, not the whole outbound security model.

## 21. Verifying Proxy and DNS Routing

In enterprise topologies, outbound HTTP calls can traverse:

~~~text
Orders -> direct Inventory (private network)
Orders -> forward proxy -> external Payments
Orders -> service mesh sidecar -> Inventory
~~~

If `HTTPS_PROXY`/`HTTP_PROXY`/`NO_PROXY`, JVM properties, or `ProxySelector` change during a base-image upgrade, requests may unexpectedly traverse or bypass proxies. **Never assume all Java libraries read environment variables identically.** JDK, Apache, and Reactor Netty each have their own proxy configuration mechanisms.

### 21.1. Local Proxy Integration Test

1. Start a local fake HTTP proxy that captures requests.
2. Start a target test server and configure the client proxy explicitly.
3. Send an HTTP call; assert the proxy received the request per protocol contract.
4. For HTTPS, assert `CONNECT` and verify the target TLS certificate is still validated.
5. Send a request to a `NO_PROXY` destination; assert the proxy **did not** see it.
6. Simulate proxy `407 Proxy Authentication Required` and verify error handling.
7. Assert `Proxy-Authorization` is never forwarded to the origin server.

Never log proxy credentials in debug logs or embed them in query strings. Verify whether DNS runs client-side or proxy-side per your architecture; some proxies resolve target hostnames on the proxy side.

### 21.2. DNS Failover Differs From Pool Lifecycle

HTTP clients can keep using keep-alive connections to old IPs after DNS records change. DNS TTL, connection TTL/`maxIdleTime`, and service discovery must be designed together; never assume every request re-resolves DNS. During downstream rolling updates:

- Verify traffic shifts to new pods as old pods drain.
- Monitor stale connections and connection resets.
- Check that pool `maxLifeTime`/idle eviction is short enough to rotate backends smoothly.
- Avoid ultra-short TTLs that cause excessive reconnect and TLS handshake churn.

## 22. Verifying Effective Timeouts With Faults, Not `sleep` Guessing

A naive `Thread.sleep(3000)` test asserting a 3-second timeout is prone to flakiness. Use a fake HTTP server/proxy exercising distinct phases:

| Fault | Expected Phase | Parameter Verified |
| --- | --- | --- |
| Blackhole / unroutable test destination | Connect | Connect timeout / bulkhead |
| Server accepts request then sends no headers | Waiting headers | Response/request deadline |
| Server sends headers then trickles body slowly | Reading body | Read-idle / overall deadline |
| Pool max 1, request A holds body | Waiting lease | Pending acquire timeout |
| TLS server stalls handshake | TLS phase | Handshake timeout, deadline |
| Proxy never answers CONNECT | Proxy tunnel | Proxy / connect deadline |
| Server returns 429 + `Retry-After` | Retry scheduler | Retry budget / backoff |
| Server returns 503 then 200 | Resilience semantics | Attempts, status handling |

### 22.1. Every Timeout Needs Evidence

~~~text
Configured in YAML: 700ms
Bound property: 700ms
Builder applied: CONNECT_TIMEOUT_MILLIS=700
Test: blackhole connect terminated within bounded upper test deadline
Observed error classification: connect timeout
~~~

This is an **illustrative expectation**, not an observed run. Test deadlines need margin and must distinguish timeout errors from unrelated network/platform errors. Do not assert exact millisecond elapsed times on shared CI runners; use sensible upper bounds plus fault injection confirming the targeted phase aborted.

### 22.2. Enforce an Overall Deadline

One operation might spend 400 ms in pending acquire, 600 ms connecting, 2s waiting on response, and then retry 3 times with backoff. Every per-phase timeout stays green while total latency breaches the SLA. Propagate a single budget from the caller that shrinks across retries instead of resetting to the full SLA per attempt. While `DRAINING`, the budget is further capped by remaining shutdown grace.

### 22.3. Beware When Switching Transports

Reactor Netty's `responseTimeout`, Apache Classic's `responseTimeout`, and JDK's `HttpRequest.timeout` do not necessarily share **identical timing semantics**. When migrating transports, run phase-specific fault tests rather than copying numeric values and assuming behavioral parity.

## 23. Admission Gate: Atomically Rejecting New Outbound Operations

Combining an unguarded `volatile boolean draining` flag with a separate `inFlight++` introduces a race: thread A reads `draining == false`, thread B sets `draining = true`, sees `active == 0`, and closes the client; then thread A increments `inFlight` and runs an HTTP call on a closed client. Use an **atomic admission gate** for logical operations owned by the component.

### 23.1. Java Gate Using a Lock and Condition

~~~java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class OutboundAdmissionGate {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition noInflight = lock.newCondition();
    private boolean draining;
    private int inFlight;

    public <T> T execute(Callable<T> call) throws Exception {
        lock.lock();
        try {
            if (draining) {
                throw new IllegalStateException("Gateway is draining");
            }
            inFlight++;
        } finally {
            lock.unlock();
        }

        try {
            return call.call();
        } finally {
            lock.lock();
            try {
                inFlight--;
                if (inFlight == 0) {
                    noInflight.signalAll();
                }
            } finally {
                lock.unlock();
            }
        }
    }

    public boolean drain(Duration timeout)
            throws InterruptedException {
        long remaining = timeout.toNanos();
        lock.lockInterruptibly();
        try {
            draining = true;
            while (inFlight > 0 && remaining > 0) {
                remaining = noInflight.awaitNanos(remaining);
            }
            return inFlight == 0;
        } finally {
            lock.unlock();
        }
    }

    public boolean isDraining() {
        lock.lock();
        try {
            return draining;
        } finally {
            lock.unlock();
        }
    }
}
~~~

This is a **primitive for synchronous logical operations**, not a Spring Boot built-in. `drain` flips state under the lock and waits for already-admitted operations; there is no race window between the flag check and the counter increment. It **does not** automatically cancel overdue tasks, verify committed business state, intercept calls bypassing the gate, or work properly for a lazy reactive `Mono` constructed before returning and subscribed to later.

### 23.2. Common Mistake When Wrapping Reactor With a Gate

~~~java
// WRONG: wraps only lazy publisher creation; inFlight drops back to 0 immediately.
Mono<Order> mono = gate.execute(
        () -> webClient.get().uri("/orders/42")
                .retrieve().bodyToMono(Order.class));
~~~

In a reactive pipeline, **admission and exit must bind to the subscription lifecycle**, not publisher construction. Use appropriate reactive operators/hooks (`defer`, `doFinally`, `usingWhen`, or a tested custom filter), handle **complete, error, and cancel**, and prevent retry resubscriptions from spawning work after draining starts. If using framework auto-instrumentation, verify it covers all request paths.

### 23.3. Grace Period Expiration Does Not Auto-Cancel

`gate.drain(Duration.ofSeconds(10))` returns `false` if calls are still in flight after 10s, meaning those calls may still be executing. The owner must then:

1. Log remaining in-flight counts and safe identifiers.
2. Cancel owned futures/subscriptions.
3. Close any open response bodies.
4. Allow a small cleanup window shorter than remaining shutdown grace.
5. Close the client/connection manager once tasks stop, or accept forced termination per policy.

Never invoke an unbounded blocking `client.close()` right after the gate times out; that defeats bounded shutdown.

## 24. Runbook: Verifying an Instance Actually Drained Cleanly

### 24.1. Before Sending TERM

Capture baseline: service version/artifact digest, active profiles/config revision, active requests, outbound active/leased/pending counts, CPU/heap/native memory, pool acquire errors, 5xx/timeouts, open streams, queue lag, and retry backlog.

### 24.2. During Drain

1. Stop admission on the instance per ingress/orchestrator policy.
2. Flip readiness to false and confirm gateways progressively remove the endpoint.
3. Send TERM via the target environment's native mechanism rather than simulating by closing a browser tab.
4. Confirm active in-flight requests drop to zero with no new logical operations past the boundary.
5. Verify already-admitted Inventory/Payment calls are allowed to finish within the deadline.
6. Monitor response resets/499/502/503 keeping **proxy-specific semantics** in mind (499 is a non-standard code used by certain proxies).
7. Verify outbound pool pending/leased counts drop and reactive subscriptions/streams are released.
8. Confirm the process exits before forced kill.

### 24.3. After Pod/Process Termination

Check:

- Termination events/exit reasons distinguishing graceful exit vs forced kill.
- Whether the rate of cancelled/timed-out requests during the window breached SLOs.
- Any in-flight operations with unknown outcomes; resolve via idempotency/reconciliation.
- Zero lingering background workers from the old process (if process exited).
- Zero double-commits or duplicate side effects from retries or restarts.
- New instances report ready with pool metrics and transport config matching the release.

### 24.4. Do Not Treat "Pod Exited 0" as Full Proof

A process can exit with code 0 and still drop requests if it closed HTTP clients early, dropped events before commit, or exited before load balancers finished draining. Combine **request-level evidence** and **client lifecycle metrics** with container exit status.

## 25. Symptom-Based Incident Playbooks

### 25.1. Incident A: Spike in 502 / Connection Resets During Rolling Updates

**Symptom:** p99 latency spikes and upstream proxies log connection resets while Pods enter `Terminating`.

Check in order:

1. Termination timeline: Pod marked Terminating, readiness false, `SIGTERM`, process exit.
2. Is `terminationGracePeriodSeconds` large enough for `preStop` + Spring phases + cleanup?
3. Are active requests/responses aborted immediately when the client pool closes?
4. What is the effective `server.shutdown` value on the running release?
5. Do retry workers or async callbacks keep firing HTTP calls after the gateway closed?
6. Are ingress keep-alive connections still sending traffic to the Pod during propagation delay?
7. Is an upstream timeout shorter than the drain window causing callers to cancel early?

**Remediation:** align admission, lifecycle ordering, and timeout budgets; expand the grace period only if genuinely needed and supported by orchestration. Never extend graceful timeouts indefinitely to mask hung request streams.

### 25.2. Incident B: Pool Pending Rises After Upgrade Even Though `app.yaml` Unchanged

**Hypotheses:** the newly resolved Reactor/Apache version changed defaults, config binding was never wired, response bodies are leaking, or HTTP/2 negotiation changed.

Check:

- Resolved runtime dependency tree and actual client transport.
- Pool total/per-route max, leased, pending, and wait-time p95/p99.
- Are response streams / `DataBuffer` instances being consumed, closed, and cancelled?
- Does Reactor Netty's `pendingAcquireTimeout` match the intended value?
- Is one destination hot or is the entire pool exhausted?
- Changes in connection TTL, idle eviction, HTTP version, or retry attempts.

**Never** blindly raise `maxConnections` until pending disappears. If bodies are leaking, leased connections will simply climb to the new cap.

### 25.3. Incident C: TLS Handshake Failures on Canary

**Symptom:** `SSLHandshakeException` or certificate path building errors appear only on the new image/JDK.

Check:

1. JVM vendor/version, truststore path/CA chain revision, and JVM system properties.
2. Certificate SANs, expiration, intermediate CAs, and system clock.
3. SNI/hostname sent for the destination, ensuring no proxy altered the target.
4. TLS protocol and cipher suite support between client and downstream.
5. Client certificate/keystore if mTLS is used.
6. ALPN/HTTP/2 negotiation; run a local TLS fixture with valid and invalid certificates.

**Never** work around this with trust-all or disabled hostname verification. Roll back or apply a verified truststore/cert/provider fix.

### 25.4. Incident D: `NoSuchMethodError` After Upgrade

**Symptom:** code compiles cleanly, yet invoking Netty/Apache/Spring at runtime throws `NoSuchMethodError`, `ClassNotFoundException`, or `LinkageError`.

Inspect the runtime dependency graph, BOM overrides, duplicate jars, shaded dependencies, and the actual deployment artifact. Align on a compatible version set, rebuild and re-test the artifact; never patch production by copying a single jar off a developer laptop.

### 25.5. Incident E: Missing or Duplicate Traces After Library Upgrade

Inspect the OpenTelemetry Java agent, Micrometer tracing, Spring Boot auto-configured `RestClient.Builder`/`WebClient.Builder`, propagators (W3C/B3), cross-thread context propagation, and instrumentation owners. Pairing a newer Java agent with an old manual `SpanKind.CLIENT` filter can produce duplicate spans. Tracing breakage does not mean the HTTP client failed; verify network behavior independently.

### 25.6. Incident F: Pod Refuses to Stop and Hits `SIGKILL`

Check for stuck streaming response bodies, a hanging JDK 21 `HttpClient.close()`, event loops disposed by the wrong owner, un-shutdown executors, unstoppable background jobs, unbounded exporter flushes, and whether shutdown hooks actually received the signal. Capture thread dumps and metrics in staging while the process is alive; after `SIGKILL`, only pre-collected container logs and diagnostic artifacts remain.

## 26. Canary, Rollback, and Go/No-Go Gates

A canary should only be compared against a baseline sharing the same request mix, region, dependency health, and load level. Example release plan:

~~~text
Stage 0: CI tests, local fake network, staged TLS, shutdown drill
Stage 1: Canary on one instance or 1% traffic
Stage 2: 10% traffic after gate pass
Stage 3: 50% traffic after gate pass
Stage 4: Full rollout + post-deploy observation
~~~

These percentages are **illustrative**, not universal SLO rules. Configure **automated rollback/stop signals** driven by pre-agreed metric thresholds and sufficient request volume for statistical significance.

### 26.1. Release Gates

| Gate | Pass Condition | On Failure |
| --- | --- | --- |
| Dependency compatibility | Resolved versions/locks/SBOM match approval | Stop build |
| Effective config | Bound + applied + network behavior verified | Block deploy |
| TLS/proxy | Positive/negative handshake and routing tests pass | Block deploy |
| HTTP correctness | Status/error/redirect/retry semantics verified | Block deploy |
| Pool | No leaks; pending/acquire latency within budget | Block deploy |
| Shutdown | In-flight drain/cancel within grace; zero forced kills | Block deploy |
| Canary error rate | Within defined error budget threshold | Rollback/hold |
| Canary latency | p95/p99 degradation within threshold | Rollback/hold |
| Connection churn | No abnormal spike from pool/config change | Investigate |
| Auth/privacy | TLS, tokens, headers, egress policies intact | Immediate rollback |
| Trace/metrics | No total loss of diagnostic visibility on rollout | Hold if blocking diagnosis |

### 26.2. Rollbacks Also Carry Risk

Rolling back the application artifact does not automatically roll back configuration, truststore, schema, or proxy changes. Verify a rollback matrix:

- Is the old artifact compatible with the current DB schema and config format?
- Does the old HTTP library work with the new truststore/cipher policy?
- Do proxy ACLs or rotated client certificates still permit the old release?
- Does outbound idempotency/reconciliation state survive across versions?
- If rolling back mid-flight, is there a way to resolve write outcomes?

Never roll back a non-backward-compatible migration without a recovery plan. Prefer *expand/contract* and dual compatibility for schemas and configs.

## 27. Unit Testing the Admission Gate: Never Close While In-Flight

First, verify the atomic state transition from Section 23 without network dependencies:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class OutboundAdmissionGateTest {
    @Test
    void drainWaitsForInFlightAndRejectsNewWork()
            throws Exception {

        OutboundAdmissionGate gate = new OutboundAdmissionGate();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try (var executor = Executors.newFixedThreadPool(2)) {
            var active = executor.submit(() ->
                    gate.execute(() -> {
                        started.countDown();
                        assertTrue(release.await(
                                2, TimeUnit.SECONDS));
                        return "ok";
                    }));

            assertTrue(started.await(2, TimeUnit.SECONDS));

            var draining = executor.submit(() ->
                    gate.drain(Duration.ofSeconds(3)));

            long deadline = System.nanoTime()
                    + Duration.ofSeconds(2).toNanos();
            while (!gate.isDraining()
                    && System.nanoTime() < deadline) {
                TimeUnit.MILLISECONDS.sleep(5);
            }
            assertTrue(gate.isDraining());
            assertThrows(IllegalStateException.class,
                    () -> gate.execute(() -> "new-work"));
            assertFalse(draining.isDone());

            release.countDown();
            assertEquals("ok", active.get(2, TimeUnit.SECONDS));
            assertTrue(draining.get(2, TimeUnit.SECONDS));
        }
    }
}
~~~

This example requires **JDK 19+** because `ExecutorService` is used in try-with-resources; use `shutdownNow()` in a `finally` block for JDK 17. This tests locking and admission only; it **does not prove Spring lifecycle ordering, TCP draining, or database outcomes**. Production tests must clean up tasks inside `finally` even when assertions fail: if `release` is never counted down, `ExecutorService.close()` can stall until the task timeout. Structure test helpers to prevent hanging CI runners.

### 27.1. Testing the Drain Timeout Path

~~~text
1. Gate holds one active call via CountDownLatch.
2. Call drain with a 100ms budget.
3. Assert drain returns false.
4. Assert new requests are rejected.
5. Release the held call.
6. Assert in-flight returns to 0.
7. Do not close the underlying client until the owner has cleaned up/cancelled.
~~~

Avoid long `Thread.sleep` calls to fake an active request; await a latch signaled by the running task and poll state with a bounded deadline.

### 27.2. Testing Reactive Subscriptions

For `WebClient`, verify:

- Publisher created before drain but subscribed after drain → **rejected** per policy.
- Subscription started before drain → allowed to complete or cancel within budget.
- `doFinally`/resource cleanup executes across `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`.
- Retry resubscription after drain never initiates new logical work.
- After cancellation, Reactor Netty provider active/pending counts return to baseline.

A unit test that constructs a `Mono` without subscribing **is insufficient**. Use `StepVerifier`, a fake upstream, and latches to exercise timing and cancellation.

## 28. Shutdown Integration Test With Fake Inventory

Use a local MockWebServer/WireMock/test HTTP server:

~~~mermaid
sequenceDiagram
    participant Test as Test Driver
    participant App as Orders App
    participant Mock as Mock Inventory
    Test->>App: POST /orders (A)
    App->>Mock: GET /slow
    Mock-->>App: 200 headers, slow body
    Test->>App: Trigger draining / TERM
    Note over App: New logical requests rejected
    Test->>App: POST /orders (B)
    App-->>Test: Not admitted / gateway rerouted
    Mock-->>App: Remaining body
    App-->>Test: A completes within grace
    Note over App: Close clients/pools
    Test->>Test: Assert process exit and resource cleanup
~~~

### 28.1. Two Test Levels That Do Not Substitute for Each Other

1. **`ApplicationContext` lifecycle test:** closes the context and verifies beans, clients, and executors stopped cleanly. Does not require Kubernetes signals or `EndpointSlice`s.
2. **Process/orchestrator integration test:** runs the real application as a subprocess/container, delivers `SIGTERM`/Pod deletion, and measures readiness, in-flight responses, exit duration, and termination events. Only this level proves real signal handling and runtime lifecycle behavior.

A passing `context.close()` test **does not** prove the container image's PID 1 forwards `SIGTERM` or that readiness traffic drains cleanly.

### 28.2. MockServer Client-Path Test

~~~java
// Pseudocode for an integration test with its own orchestrator:
mockInventory.enqueue(
        slowResponseWithHeadersThenBody());

var operationA = sendPostOrdersAsync();
awaitInventoryRequestArrived();

triggerAppShutdown();
assertNewLogicalOperationsNotAdmitted();

releaseInventoryResponseBody();
assertOrderACompletesWithinGrace();
assertNoNewOutboundRequestsAfterDrainBoundary();
assertAppTerminatesCleanly();
~~~

These helpers are **pseudocode**, not a built-in Java library. Use deterministic latches on both the mock server and test driver to prevent scheduling races. When simulating a restart after `SIGKILL`, also test idempotency/reconciliation to verify resolution of operation A's ambiguous outcome.

### 28.3. Verifying Close Order With Fake Resources

Create fake `RetryScheduler`, `OutboundGateway`, and `ConnectionProvider` stubs that record state transitions:

~~~text
stopAdmission
awaitInFlight
cancelRemaining (optional)
closeResponseBodies
disposeConnectionProvider
flushTelemetry
contextTerminated
~~~

Assert no `acquireConnection` occurs after `disposeConnectionProvider`, no scheduler callbacks fire after cancel, and `awaitInFlight` genuinely waits for active calls. Then run an integration test against the real transport to verify event loops and pools.

## 29. Regression Matrix for Library Upgrades

A minimal matrix covering behavior, versions, and failure modes:

| # | Scenario | Before/After Assertions |
| ---: | --- | --- |
| 1 | Dependency resolution | Spring/Apache/Reactor/Netty versions pinned as intended |
| 2 | Application startup | No `NoSuchMethodError`/`LinkageError` |
| 3 | Spring REST client wiring | Actual request factory/transport matches intent |
| 4 | Spring WebClient wiring | Actual connector and provider match intent |
| 5 | JDK connect timeout | Test connect fault terminates within bound |
| 6 | Apache pool lease timeout | Pending waiters time out properly |
| 7 | Reactor pending acquire | Bounded queue, max, and pending timeout enforced |
| 8 | Delayed response headers | Response/request deadline enforced |
| 9 | Read body idle | Body stream never hangs indefinitely |
| 10 | Body exceeds byte cap | Rejected/cancelled without OOM |
| 11 | TLS valid chain/SAN | Handshake succeeds |
| 12 | TLS untrusted/expired/wrong SAN | Fails closed |
| 13 | mTLS valid/invalid client cert | Only trusted identity passes |
| 14 | ALPN HTTP/2 | Negotiates protocol per capability |
| 15 | HTTP/1.1 keep-alive | Reuse and lease lifecycle correct |
| 16 | HTTP/2 stream cancel | Stream slots not held indefinitely |
| 17 | Proxy HTTP route | Proxy capture verified |
| 18 | HTTPS CONNECT | Tunnel and TLS validation verified |
| 19 | `NO_PROXY` route | Bypasses proxy per policy |
| 20 | Proxy `407` | Auth/error semantics without leaks |
| 21 | Same-origin redirect | Allowed or rejected per policy |
| 22 | Cross-origin redirect | Credentials/headers not forwarded against policy |
| 23 | Retry 503 → 200 | Attempts, budget, and backoff verified |
| 24 | Retry POST ambiguous outcome | Idempotency/operation status verified |
| 25 | Invalid JSON / 4xx / 5xx | Error mapping and body cleanup verified |
| 26 | JDK streaming `InputStream` | Close/cancel works and follow-up request succeeds |
| 27 | `RestClient` exchange body | Stream never leaked out of callback |
| 28 | `WebClient` `DataBuffer` cancel | Buffers released without native memory leak |
| 29 | Apache pool max 1 | Pending → release → follow-up succeeds |
| 30 | Reactor provider max 1 | Cancel/dispose leaves zero pending |
| 31 | Executor switch | Request context and `traceparent` preserved |
| 32 | Active request + SIGTERM | Completes before grace if budget allows |
| 33 | New request after drain | Rejected by old instance |
| 34 | Hung body + grace deadline | Bounded cancellation / forced outcome |
| 35 | Graceful JDK client shutdown | Never blocks forever on unclosed body |
| 36 | Apache close | Leased/pending return to baseline |
| 37 | Reactor global resources | Not disposed by an unrelated gateway |
| 38 | Telemetry exporter down | Business flow unaffected if policy dictates |
| 39 | Runtime config override | Applied value matches effective property |
| 40 | Truststore/proxy config change | Observed behavior reflects the change |
| 41 | Canary metrics | Error rate, latency, acquire timeouts show no regression |
| 42 | Rollback compatibility | Old artifact/config/schema compatible |
| 43 | Build artifact digest | Deployed version matches tested digest |
| 44 | Shutdown across repeated releases | Zero event-loop or thread leaks |

### 29.1. Which Tests Fit Unit, Integration, or Staging?

| Tier | Scope |
| --- | --- |
| Unit | Config validation, admission gate, timeout budget math, retry policy |
| Component | Factory wiring, request factory selection, custom interceptors |
| Integration | Real JDK/Apache/Reactor transport + fake HTTP/TLS/proxy |
| Process | Spring Boot context, OS signals, bean lifecycle |
| Staging | Kubernetes `EndpointSlice`/readiness/TERM, rolling updates, sidecars |
| Canary | Live-traffic metrics, SLOs, rollback |

Not every test belongs in production; reproduce faults safely in CI/staging and observe canaries via bounded telemetry.

### 29.2. Tests Must Run Against the Exact Target Artifact Version

If CI runs on JDK 21 while production runs on JDK 17, shutdown API tests may pass in CI while the production artifact is incompatible. Pin toolchain/runtime versions, inspect `java -version` or build metadata **inside the real runtime image**, and compare artifact digests across staging, canary, and production. If libraries ship OS/architecture-specific native Netty transports, cover those platforms in the test matrix.

## 30. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Closing outbound pool immediately on SIGTERM | In-flight requests fail | Stop admission → drain → dispose |
| Flipping readiness false and assuming traffic stops immediately | Races with gateway propagation and keep-alive | Test real orchestrator; leave margin in grace budget |
| Treating liveness as readiness | Restarts draining Pods | Keep probes distinct |
| Setting `preStop` too long | Starves application drain budget | Account for `preStop` inside total termination grace |
| Shell PID 1 not forwarding SIGTERM | JVM skips shutdown lifecycle | Use `exec` / proper runtime signal handling |
| Letting retry schedulers run during draining | New work hits closed client | Stop schedulers; bound retries and deadlines |
| Raising all timeouts for shutdown | Exceeds grace, triggers force-kill | Propagate remaining budget and cancel policy |
| Closing shared client per HTTP request | Socket churn, loses pool reuse | Application-scoped owner |
| Not closing clients/providers on context shutdown | Thread/event-loop/connection leaks | Explicit bean lifecycle ownership |
| Disposing global Reactor `HttpResources` in one gateway | Breaks all other `WebClient`s | Spring-managed resources or dedicated provider |
| Blocking on JDK 21 `HttpClient.close()` with open `InputStream` | Shutdown hangs | Consume/cancel/close bodies; bounded shutdown |
| Calling JDK 21 shutdown APIs in a Java 17 project | Compilation fails | Verify JDK target/toolchain first |
| Using Apache Classic close logic on an Async client | Lifecycle mismatch | Use the matching client/manager API |
| Checking only `application.yaml` | Properties may be overridden or ignored | Resolve → bind → apply → observe |
| Checking only `/actuator/env` | Does not verify builder applied the config | Factory descriptor + behavioral test |
| Exposing `/actuator/env` publicly to debug | Leaks secrets/metadata | RBAC/TLS/sanitization |
| Setting `show-values=ALWAYS` in prod | Secret leaks | Keep sanitization; use behavioral tests |
| Logging full env, proxy passwords, or truststores | Credential leaks | Sanitized allowlisted descriptor |
| Assuming requesting HTTP/2 means HTTP/2 was negotiated | Wrong protocol assumptions | Assert negotiated response version |
| Assuming TLS handshake success proves hostname verification | Might be trust-all | Negative TLS SAN/untrusted tests |
| Disabling TLS verification after a failed upgrade | Opens MITM vulnerability | Fix cert/truststore/host or roll back |
| Setting `HTTPS_PROXY` assuming all clients honor it identically | Unexpected bypass or routing differences | Explicit proxy policy and local proxy tests |
| Creating a new `ConnectionProvider` per request | Resource churn, hard to dispose | Reuse per dependency/lifecycle |
| Increasing max connections to mask body leaks | Exhaustion simply recurs at the higher limit | Close bodies; monitor leased/pending |
| High `maxAttempts` on a draining Pod | Retries run past kill deadline | Cap retries by remaining budget |
| Treating client cancellation as Payment rollback | Duplicate side effects | Idempotency / reconciliation |
| Bumping a single Netty jar outside Boot BOM untested | Binary incompatibility | Audit runtime graph; migrate systematically |
| Trusting build declarations instead of runtime graph | Misses transitive overrides | Inspect resolved dependencies + artifact digest |
| Running only unit tests when upgrading TLS/HTTP clients | Misses wire-protocol regressions | Fake TLS/proxy/network tests |
| No rollback artifact/config | Cannot revert during an incident | Versioned rollout + compatibility plan |
| Comparing canary metrics across different traffic profiles | False regressions or false passes | Baseline normalized by workload |
| Checking only exit code 0 | Silently dropped requests | Correlate request-level outcomes + shutdown timeline |
| Testing "graceful" solely via `context.close()` | Ignores PID 1, TERM, Kubernetes | Process/orchestrator integration tests |
| Putting trace ID, tenant/user ID in metric labels | Cardinality / PII leaks | Bounded route/dependency/status labels |
| Logging generic "timeout" for every phase | Tunes the wrong setting | Distinguish acquire/connect/headers/read/overall |

### 30.1. Lifecycle Code Review Checklist

- [ ] A single owner is responsible for each shared HTTP client/manager/provider?
- [ ] New logical operations are rejected during draining via atomic admission?
- [ ] Background schedulers and queue consumers stop producing new work?
- [ ] In-flight work is awaited with a deadline shorter than termination grace?
- [ ] Retry policy respects remaining operation and shutdown budgets?
- [ ] Response bodies and stream publishers are consumed/closed/cancelled on success, error, and cancel?
- [ ] Shared Reactor Netty global resources are never closed by an unrelated gateway?
- [ ] Target JDK version matches the APIs used, especially `HttpClient.shutdown()`?
- [ ] Apache Classic vs Async shutdown matches the actual client type?
- [ ] Telemetry flushing is bounded so it cannot block JVM exit indefinitely?
- [ ] Process `SIGTERM` and forced-deadline tests exist?
- [ ] Ambiguous POST/PUT outcomes have an idempotency/reconciliation policy?

### 30.2. Upgrade Code Review Checklist

- [ ] Baseline versions, dependency graph, JDK vendor, and artifact digest recorded?
- [ ] Release notes, migration guides, and security advisories reviewed?
- [ ] Spring Boot BOM/overrides checked and locked on the runtime classpath?
- [ ] Zero unintended duplicate or conflicting transitive versions?
- [ ] Focused tests covering TLS, proxy, HTTP/2, timeouts, retries, and body handling?
- [ ] Load tests verifying pool concurrency, cancellation, and zero resource leaks?
- [ ] Tracing/metrics compatibility tests confirming no duplicate spans?
- [ ] Effective config snapshots captured for both canary and previous release?
- [ ] Rollback artifact, config, and schema compatibility verified?
- [ ] Go/no-go metrics and SLO stop criteria defined?

### 30.3. Effective Configuration Review Checklist

- [ ] Desired YAML distinguished from bound properties?
- [ ] `@ConfigurationProperties` enabled and validated?
- [ ] Bound values wired into the **intended transport builder**?
- [ ] Actual `RestClient` request factory / `WebClient` connector verified?
- [ ] Actual connect, response, pending, and overall timeouts verified per phase?
- [ ] TLS, truststore, hostname verification, and proxy verified with positive and negative tests?
- [ ] Negotiated HTTP version verified?
- [ ] Pool leased/pending/max, retry attempts, and connection churn measured?
- [ ] Origin of any config override confirmed without logging secrets?
- [ ] Actuator endpoints protected with proper RBAC and sanitization?
- [ ] Canary confirmed running the exact tested artifact and config revision?

## 31. Hands-On Lab: Rolling Upgrade Without Dropping Outbound Requests

**Prompt:** An Orders API calls Inventory via `RestClient` backed by Apache HttpClient 5, and another workflow calls a Fraud API via `WebClient`/Reactor Netty. Prepare an HTTP library upgrade, prove effective runtime configuration, run a rolling update with in-flight requests, and verify both clients stop and restart safely.

### 31.1. Input Fixture

~~~yaml
# Application-specific configuration, not Spring Boot built-ins:
outbound:
  inventory:
    base-url: https://inventory.example
    connect-timeout: 700ms
    response-timeout: 3s
    max-connections: 10
    pending-acquire-timeout: 500ms
  fraud:
    base-url: https://fraud.example
    connect-timeout: 900ms
    response-timeout: 4s
    max-connections: 8
    pending-acquire-timeout: 700ms
~~~

~~~yaml
# Spring Boot server lifecycle (verify version/default):
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

~~~yaml
# Kubernetes fixture:
terminationGracePeriodSeconds: 45
~~~

These values are **lab fixtures**, not production recommendations. Generate controlled test certificates and TLS/proxy fixtures; never point `inventory.example` at production. Never disable TLS verification to make tests pass.

### 31.2. Stage A — Baseline

1. Inspect the resolved runtime dependency graph (not just build declarations).
2. Record versions for JDK, Spring Boot/Framework, Apache HttpClient/Core, Reactor Netty/Netty, and Micrometer/OpenTelemetry.
3. Record artifact digest and config revision; verify active profiles.
4. Capture sanitized client descriptors from the factories.
5. Run 50 baseline requests covering: success, 503 retry, slow response, TLS handshake, and proxy.
6. Record p95/p99 latency, leased/pending counts, acquire errors, connection reuse, and transport errors.

**Evidence:** traceable baseline artifact/config identity and metrics.

### 31.3. Stage B — Verify Effective Configuration

1. Override `outbound.inventory.response-timeout` from 3s to 1s via an authorized deployment config source.
2. Verify `Environment`/`@ConfigurationProperties` binds 1s.
3. Verify the client factory applies 1s to the underlying engine.
4. Have fake Inventory delay response headers past 1s; assert the expected timeout phase fires.
5. Verify proxy routing, trusted/untrusted TLS certs, and negotiated HTTP version.
6. Query `/actuator/env` and `/actuator/configprops` strictly via the management plane and confirm sanitization.
7. Remove the override and verify original behavior returns.

**Evidence:** consistency across all four layers (desired → bound → constructed → observed). If a bean binds cleanly while network timeouts still follow library defaults, the lab fails.

### 31.4. Stage C — Drain Under Load

1. Configure fake Inventory to stream bodies slowly; launch 5 HTTP operations.
2. Wait until all 5 operations are admitted.
3. Mark the instance `DRAINING` / send `TERM` according to test tier.
4. Send 2 more logical operations; assert they are rejected/rerouted per admission policy.
5. Release the fake Inventory responses; assert the first 5 requests complete within grace.
6. Confirm in-flight count drops to 0.
7. Verify Apache leased/pending return to 0 and Reactor's provider disposes under proper ownership.
8. Verify telemetry flushes within deadline and the process exits cleanly.

**Evidence:** request-level status, shutdown timeline, pool metrics, and zero new calls past the drain boundary.

### 31.5. Stage D — Forced Expiration

1. Hold a response body stream open beyond the grace budget.
2. Trigger draining and wait for the timeout.
3. Assert cancellation/cleanup emits events and closes the stream/connection.
4. If the request was a mutating POST, determine outcome via idempotency/status endpoint after restart.
5. Assert no blind retry created duplicate side effects.
6. Record forced termination if the orchestrator actually killed the Pod.

**Evidence:** **controlled** failure and a working recovery path—not every request must succeed.

### 31.6. Stage E — Upgrade and Canary

1. Upgrade versions per the chosen BOM/compatibility plan.
2. Run the full regression matrix from Section 29.
3. Deploy canary with the exact tested artifact digest.
4. Compare actual config descriptors and timed fault tests against the previous release.
5. Compare p95/p99, error rate, TLS resets, pool pending, retry attempts, and shutdown duration.
6. If gates breach, roll back while accounting for config/schema compatibility.
7. Record the final decision along with evidence and unresolved risks.

### 31.7. Acceptance Report Template

| Item | Expected | Observed | Result |
| --- | --- | --- | --- |
| JDK/Apache/Reactor/Spring runtime versions | Match approved versions | *(fill in)* | PASS/FAIL |
| Artifact digest/config revision | Match CI artifact | *(fill in)* | PASS/FAIL |
| `Environment`/configprops binding | Correct values | *(fill in)* | PASS/FAIL |
| Actual request factory/connector | Intended engine | *(fill in)* | PASS/FAIL |
| Network-observed connect timeout | Correct phase | *(fill in)* | PASS/FAIL |
| Network-observed response timeout | Correct phase | *(fill in)* | PASS/FAIL |
| Pool max/acquire wait | Within limits | *(fill in)* | PASS/FAIL |
| TLS trusted/untrusted tests | Expected pass/fail | *(fill in)* | PASS/FAIL |
| Proxy/CONNECT/no-proxy routes | Match policy | *(fill in)* | PASS/FAIL |
| Negotiated HTTP version | Observed | *(fill in)* | PASS/FAIL |
| Ready → Draining | No new work admitted | *(fill in)* | PASS/FAIL |
| In-flight operations | Complete/cancel within deadline | *(fill in)* | PASS/FAIL |
| Apache pool/Netty provider cleanup | No stuck resources | *(fill in)* | PASS/FAIL |
| JDK streaming body shutdown | No indefinite block | *(fill in)* | PASS/FAIL |
| Ambiguous POST outcome | Reconciled, zero duplicates | *(fill in)* | PASS/FAIL |
| Process SIGTERM/Pod lifecycle | Graceful exit before deadline | *(fill in)* | PASS/FAIL |
| Canary metrics | Within SLO gates | *(fill in)* | PASS/FAIL |
| Rollback readiness | Artifact/config compatible | *(fill in)* | PASS/FAIL |

### 31.8. Acceptance Criteria

**Pass** if proven by test evidence: runtime config lives beyond the YAML file, HTTP clients use the intended transport/timeouts/TLS/proxy, graceful drain never closes pools before active work finishes, new requests are blocked on draining instances, overdue operations clean up under clear ownership, the process exits within the grace budget, and the new release does not regress error/latency/pool metrics past thresholds.

**Fail** if you merely set `server.shutdown=graceful` and screenshot "JVM exited 0", or if Actuator prints `response-timeout: 3s` without any network test proving the actual connector enforces that timeout.

## 32. Self-Check Questions

1. How does inbound HTTP server graceful shutdown differ from outbound HTTP client shutdown?
2. Why can a Pod that received `SIGTERM` still hold active outbound HTTP calls?
3. Describe the states `STARTING`, `READY`, `DRAINING`, `CLOSING_RESOURCES`, and `TERMINATED`.
4. Why must admission stop before the connection pool is disposed?
5. Does a false readiness probe mean the load balancer stops all keep-alive requests instantaneously?
6. Should a liveness probe fail merely because an instance is draining normally?
7. What is Kubernetes `terminationGracePeriodSeconds` used for?
8. Does `preStop` count against the total grace period?
9. Why can a shell entrypoint that fails to forward `SIGTERM` break graceful shutdown?
10. What are the main Spring Boot `server.shutdown` values, and is the default fixed across versions?
11. Is `spring.lifecycle.timeout-per-shutdown-phase` a global timeout or per-phase?
12. Do embedded Tomcat, Jetty, and Reactor Netty necessarily return the same status when rejecting new requests?
13. Does graceful shutdown guarantee zero ambiguous outcomes on write operations?
14. Why can a payment POST that timed out during shutdown have already committed?
15. When are idempotency keys, reconciliation, and transactional outboxes needed?
16. Why can creating a new client per request increase TLS handshakes and connection churn?
17. What does "single lifecycle owner" mean for `CloseableHttpClient` or `ConnectionProvider`?
18. Why must one WebClient gateway not dispose the shared global `HttpResources` of all gateways?
19. Which lifecycle APIs did JDK 21 add to `java.net.http.HttpClient`?
20. How does `HttpClient.shutdown()` differ from `HttpClient.close()`?
21. Does `HttpClient.shutdownNow()` guarantee all network tasks stop instantaneously?
22. What does `awaitTermination(Duration)` returning `false` mean?
23. Why can `HttpClient.close()` hang if `BodyHandlers.ofInputStream()` was not closed/consumed?
24. Does JDK 17 support `HttpClient.shutdown()`/`close()` like JDK 21?
25. Should Apache Classic `CloseableHttpResponse` be closed before or after manager disposal?
26. What states does `PoolingHttpClientConnectionManager.getTotalStats()` report?
27. Why do you need both per-route and total pool stats?
28. Do Apache Classic and Async share identical shutdown APIs?
29. Why can you not tell whether `RestClient` uses JDK or Apache from the interface name alone?
30. Which customizations on Spring Boot's auto-configured `RestClient.Builder` can be lost if replaced by a manual builder?
31. Which lifecycle owner should manage `ClientHttpRequestFactory` in an application?
32. Why must `RestClient.exchange()` never return a live `InputStream` outside its callback?
33. Is Reactor Netty's `ConnectionProvider.disposeTimeout` an overall business operation deadline?
34. How does `ConnectionProvider.disposeLater()` differ from disposing global `HttpResources`?
35. Why should you avoid calling Reactor `block()` from a Netty event-loop thread?
36. During `DRAINING`, which two remaining deadlines must a retry policy respect?
37. Why can a retry scheduler running past drain cause "disposed" client errors?
38. How do `service.name`, release ID, and config revision aid shutdown investigations?
39. How do you detect a forced `SIGKILL` if the process could not log before dying?
40. Why can an HTTP library upgrade change TLS, ALPN, or HTTP/2 behavior without business code edits?
41. What does the Spring Boot BOM manage, and when do version overrides require special review?
42. How does the resolved runtime dependency graph differ from `implementation` declarations in a build file?
43. Which Maven or Gradle commands reveal the actual `reactor-netty-http` version?
44. Why can `NoSuchMethodError` appear only at runtime despite a clean compile?
45. How does an SBOM help identify and address dependency security risks?
46. Why should you not prioritize or apply library patches solely by CVSS score?
47. What are the four layers of effective configuration discussed in this article?
48. Why might `outbound.inventory.response-timeout=3s` in YAML have no effect on any client?
49. What does `@ConfigurationProperties` prove, and what does it still fail to prove?
50. Which property can `OUTBOUND_INVENTORY_RESPONSETIMEOUT` override via relaxed binding?
51. Which config sources can override `application.yaml` under Spring Boot property precedence?
52. What do `/actuator/env` and `/actuator/configprops` help debug, and what are their limits?
53. Why should `show-values=ALWAYS` never be enabled on a public Actuator endpoint?
54. How can you prove a client uses the right TLS policy without logging truststore passwords?
55. Why does a configured HTTP/2 preference not prove HTTP/2 was negotiated?
56. What observational data do JDK `HttpResponse.version()` and `sslSession()` provide?
57. Which negative TLS tests confirm hostname verification remains enabled?
58. Why is trust-all TLS a dangerous incident "fix"?
59. Do all Java HTTP libraries handle `HTTPS_PROXY` and `NO_PROXY` identically?
60. What must proxy tests verify regarding `HTTP CONNECT` and `Proxy-Authorization`?
61. Does a DNS backend IP change guarantee clients drop all existing keep-alive connections immediately?
62. How do pool `maxLifeTime` and idle eviction relate to failover and rolling updates?
63. At which phases do pool acquire timeout, connect timeout, response header timeout, and read-idle timeout occur?
64. Why can copying identical timeout numbers from JDK to Apache or Reactor Netty alter behavior?
65. Which race between state check and in-flight increment must an atomic admission gate prevent?
66. Why can a synchronous gate not simply wrap construction of a reactive `Mono`?
67. Which terminal signals must release reactive resource ownership?
68. Why does `gate.drain()` returning `false` not mean requests have been cancelled?
69. Does a `context.close()` test prove Kubernetes `SIGTERM` and `EndpointSlice` draining work properly?
70. Which timestamps and resources must a `SIGTERM` integration test measure?
71. Why must shutdown tests check both already-admitted requests and requests arriving after draining starts?
72. Which canary metrics signal a pool exhaustion regression?
73. Why must baseline and canary traffic be compared under matching workload profiles?
74. Does rolling back an application artifact automatically restore truststore/config/DB schema compatibility?
75. Does exit code 0 prove no user responses were lost?
76. When a client times out after a downstream commit, how do you determine the outcome?
77. What evidence about versions, configuration, network behavior, and shutdown does a successful rollout require?
78. When should a rollout stop immediately even if p95 latency has not risen (e.g., TLS/credentials/privacy)?
79. Why must retry attempts be bounded while a Pod is within termination grace?
80. Which transport error categories must an effective incident runbook distinguish before adjusting timeouts?

## 33. Official References

- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): embedded server lifecycle, `server.shutdown`, and `spring.lifecycle.timeout-per-shutdown-phase`; check the exact running Spring Boot version.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence, relaxed binding, `@ConfigurationProperties`, config imports, and profiles.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): `env`, `configprops`, `conditions`, management exposure, and sanitization.
- [Spring Boot — Build Systems / Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html): Spring Boot BOM and curated dependency versions.
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): liveness/readiness and Kubernetes integration.
- [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): `terminationGracePeriodSeconds`, `preStop`, stop signals, `EndpointSlices`, and forced kills.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): container states, readiness, and lifecycle.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `shutdown`, `shutdownNow`, `awaitTermination`, `close`, streaming body caveats, and proxy/version getters.
- [JDK 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): actual HTTP version and SSL session.
- [JDK 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): per-request timeout and URI/method semantics.
- [Apache HttpClient 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): Classic/Async pool managers, per-route limits, and connection reuse.
- [Apache HttpClient 5 — API Documentation](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/): `CloseableHttpClient`, `PoolingHttpClientConnectionManager`, `RequestConfig`.
- [Spring Framework — RestClient / REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, request factories, `retrieve()`, and `exchange()`.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): connector selection, global Reactor Netty resources, and `ReactorResourceFactory`.
- [Reactor Netty — HTTP Client Connection Provider](https://projectreactor.io/docs/netty/release/reference/http-client.html): `ConnectionProvider`, `disposeLater`, pool metrics, pending queue, and timeouts.
- [Reactor Netty — Reference Guide](https://projectreactor.io/docs/netty/release/reference/): TLS, proxy, logging, resource management, and client lifecycle.
- [OpenTelemetry — HTTP Span Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP client spans, error statuses, and observability fields.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): outbound security, auth, TLS, and API protections.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/): SBOM formats for tracking supply-chain dependency graphs.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, and resolved graphs.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspecting transitive dependencies and effective runtime versions.

**Conclusion:** Reliable HTTP client operations demand three coordinated forms of evidence: **(1) proper lifecycle management** — stop admitting new work, drain or cancel in-flight calls within deadlines, and close responses, pools, and event loops by owner; **(2) controlled upgrades** — manage versions via BOMs and dependency graphs, execute a regression matrix, and enforce canary/rollback gates; **(3) verified real configuration** — look past YAML and Actuator to verify bound properties, constructed clients, and network-observed TLS, proxy, HTTP version, and timeouts. Graceful shutdown lowers connection resets without turning timeouts into transaction rollbacks; writes with ambiguous outcomes still require idempotency and reconciliation. A release should only be considered safe once it satisfies functional, resource, security, and operational checks **on the exact running artifact and configuration**.
