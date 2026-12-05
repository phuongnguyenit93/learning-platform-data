# Choosing Servlet or Reactive Models per Application

When starting a Spring project running on Kubernetes, choosing Servlet or reactive affects how the application handles requests, calls services, reads configuration, performs health checks, and consumes CPU/memory. This is an architectural decision for the application, not a toggle to swap after adding a few dependencies.

This lesson belongs to the **Project Setup** chapter of the **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`) module. The module integrates Spring with Kubernetes through `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher; therefore, the request-processing model must align with the clients and operational patterns your project actually needs.

The goal is not to prove one model is always faster than the other. The goal is to choose the right model for your workload type, downstream calls, libraries in use, team capability, and observability requirements. An MVC application with a properly sized thread pool can be a better choice than a reactive application that still makes blocking calls at every layer. Conversely, a gateway handling many I/O-bound connections can benefit clearly from reactive.

## 1. Two Request-Processing Models

### Servlet/MVC: Each Request Binds to a Thread During Processing

The traditional Servlet model usually uses Spring MVC with Tomcat or Jetty. A request enters a server thread, invokes the controller, service, and repository, and then returns a response. When a downstream operation blocks, the thread waits for the result.

```text
HTTP request
  → servlet thread
  → controller
  → blocking client/repository
  → response
```

This model is easy to understand and fits the JDBC, JPA, and blocking HTTP client ecosystem as well as most CRUD applications. Thread pools, timeouts, and connection pools are still essential; "blocking" does not mean unscalable.

### Reactive: Requests Flow Through an Asynchronous Pipeline

The reactive model usually uses Spring WebFlux with Netty. Controllers return `Mono<T>` or `Flux<T>`, while reactive I/O operations register callbacks and free the event-loop while waiting.

```text
HTTP request
  → event loop
  → Mono/Flux pipeline
  → asynchronous I/O
  → completion/error signal
  → response
```

Reactive can use fewer threads for many concurrent I/O-waiting connections, yet requires the entire critical path to respect the non-blocking model. Calling blocking JDBC, blocking `RestTemplate`, or a blocking Kubernetes client directly on the event-loop erodes those benefits and can stall other requests.

## 2. Initial Comparison Table

| Criterion | Servlet/MVC | Reactive/WebFlux |
|---|---|---|
| Programming style | Sequential, readable for many teams | Asynchronous pipeline, requires familiarity with `Mono`/`Flux` |
| Blocking libraries | Natural integration | Must be isolated on an appropriate scheduler or replaced with reactive clients |
| JDBC/JPA | Direct support | Not a natural fit for the event-loop path |
| Many I/O-waiting connections | Requires thread pool and memory management | Can be efficient with reactive I/O clients |
| CPU-heavy work | Needs thread pool limits | Still must be offloaded from the event-loop; reactive does not speed up CPU |
| Debugging/stack traces | Usually straightforward | Requires understanding signals, context, and async tracing |
| Kubernetes integration | Fits blocking clients | Fits when both clients and pipelines are reactive |
| Learning curve | Easy starting point for CRUD | Suits problems requiring backpressure or streaming |

Do not choose reactive simply because Kubernetes uses asynchronous behavior in a few APIs. Kubernetes does not force Spring applications to use WebFlux. Start from your request paths and the dependencies the project will use.

## 3. Four Questions Before Creating a Project

Before choosing starters, answer:

1. Does the application mainly perform CRUD with JDBC/JPA, or call many services over asynchronous I/O?
2. Are the required clients blocking, reactive, or both?
3. Do requests require streaming, Server-Sent Events, WebSockets, or large streamed payloads?
4. Can the team enforce non-blocking discipline on the event-loop and observe pipeline latencies?

If the answers point mostly to CRUD, JPA, and blocking clients, Servlet/MVC is usually the practical starting point. If the application is a gateway, fans out to many services, holds many I/O-waiting connections, or requires streaming, WebFlux is worth evaluating.

## 4. Spring Cloud Kubernetes Application Model

Suppose `catalog-service` has three responsibilities:

- read a `ConfigMap` for page size and feature flags;
- read a `Secret` to authenticate with the inventory service;
- call `inventory-service` and return data to the client.

Data flow to consider:

```mermaid
flowchart LR
    R[HTTP request] --> W{Servlet or WebFlux}
    W --> C[Catalog controller]
    C --> CFG[ConfigMap / Secret]
    C --> D[Discovery or DNS Service]
    D --> LB[LoadBalancer if needed]
    LB --> I[Inventory service]
    I --> C
    C --> R
```

The same business problem can run on either model. The difference lies in how controllers, HTTP clients, repositories, schedulers, and health endpoints work together.

### MVC Application

```java
@RestController
class CatalogController {
    private final InventoryClient inventoryClient;

    CatalogController(InventoryClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    @GetMapping("/catalog/{id}")
    CatalogView get(@PathVariable String id) {
        Inventory inventory = inventoryClient.findByProductId(id);
        return CatalogView.from(inventory);
    }
}
```

In this example, `InventoryClient` can use a blocking HTTP client. The sequential structure is easy to read: fetch inventory, convert to a view, return response. Set timeouts and downstream error handling so a slow service does not hold threads indefinitely.

### WebFlux Application

```java
@RestController
class ReactiveCatalogController {
    private final ReactiveInventoryClient inventoryClient;

    ReactiveCatalogController(ReactiveInventoryClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    @GetMapping("/catalog/{id}")
    Mono<CatalogView> get(@PathVariable String id) {
        return inventoryClient.findByProductId(id)
                .map(CatalogView::from);
    }
}
```

`ReactiveInventoryClient` must return `Mono` or `Flux` and use a client that supports asynchronous execution. Merely changing the controller return type from `CatalogView` to `Mono<CatalogView>` while still calling blocking libraries does not create a true reactive pipeline.

## 5. Keeping Dependencies and Runtime Consistent

### Servlet/MVC

An MVC project typically has a web starter based on Spring MVC and a Servlet server. If using Spring Cloud Kubernetes, add only the starters for configuration, discovery, or load balancing that the problem demands. Do not add an entire group of starters "just in case."

General path:

```text
Spring MVC
  + blocking HTTP client
  + JDBC/JPA
  + blocking Kubernetes integration if needed
  → servlet thread pool
```

### Reactive/WebFlux

A reactive project uses WebFlux and an appropriate reactive runtime. HTTP clients, repositories, and service calls should follow the same asynchronous model to preserve event-loop benefits.

```text
Spring WebFlux
  + WebClient or reactive client
  + reactive driver if database access is needed
  + suitable Kubernetes integration
  → event loop + pipeline
```

Do not mix both web stacks just because a transitive dependency pulls in another starter. Check the actual runtime and exposed endpoints. An application requiring servlet filters, sessions, or Servlet-specific libraries is often a clearer fit for MVC.

Starter names and compatibility vary with the project's Spring Boot/Spring Cloud/Spring Cloud Kubernetes versions. When creating a project, lock down the BOM and check the compatibility matrix for your chosen version set; this lesson focuses on decision-making, not replacing dependency verification.

## 6. ConfigMap and Secret Across Both Models

ConfigMaps and Secrets are Kubernetes data sources, while how the application reads them depends on project configuration.

### Loading at Startup

If configuration is only needed at startup, both MVC and WebFlux can use ConfigMaps/Secrets as mounted volumes or supported config sources:

```text
ConfigMap/Secret
  → file or Kubernetes API
  → Spring Environment
  → configuration beans
  → controller/client
```

The request-processing model does not dictate how a ConfigMap enters `Environment`. What must be verified is that the source loads before dependent beans are created, property names match, Secrets are not logged, and the Pod has least-privilege permissions if reading the API.

### Updating While the Application Is Running

If a ConfigMap changes after the Pod starts, separate three milestones:

1. The Kubernetes resource has the new value.
2. The application or watcher detects the new value.
3. Active beans/clients serving requests use the new value.

In MVC, a bean holding constructor-bound values does not update automatically. In WebFlux, feeding a new value into a `Mono`/`Flux` also does not automatically alter an already-constructed client. Reactive does not solve configuration lifecycle; you still need refresh, bean recreation, or a rollout according to your chosen strategy.

### Secrets and Client Connections

If a Secret stores a token for `inventory-service`, decide whether the token is read once at startup or reloaded upon rotation. In both MVC and WebFlux, a client caching credentials in memory may need recreation or a per-request credential provider. Never log tokens to verify updates.

## 7. DiscoveryClient and LoadBalancer in MVC or Reactive

`DiscoveryClient` supplies service metadata. Spring Cloud LoadBalancer picks an instance via its integrated mechanism. Both components work in MVC or reactive applications, but the client sitting above them must match the model.

```mermaid
sequenceDiagram
    participant A as catalog-service
    participant D as DiscoveryClient
    participant L as LoadBalancer
    participant I as inventory-service
    A->>D: Get instance list
    D-->>A: ServiceInstance
    A->>L: Select target
    L-->>A: URL/instance
    A->>I: HTTP request
    I-->>A: Response
```

In MVC, a blocking client can perform calls sequentially. In WebFlux, use a reactive client and let the pipeline resume when responses arrive. If discovery lists are fetched in a blocking manner on the event-loop, isolate the call on an appropriate scheduler or choose a reactive API.

A distinction to keep clear:

| Option | Service Lookup Path | When Appropriate |
|---|---|---|
| Kubernetes DNS | Client calls Service name | Only a stable in-cluster address is needed |
| `DiscoveryClient` | App reads cluster data | Instance list or custom filtering is needed |
| Discovery + LoadBalancer | App both discovers and selects target | Client-side selection is required |
| Gateway/mesh | Infrastructure handles routing | Routing rules live outside business beans |

If Service DNS already meets requirements, do not add discovery just because the app uses WebFlux. If discovery is needed, RBAC permissions, caching, timeouts, and behavior when the API server is temporarily unreachable must be explicitly designed.

## 8. Where Is Blocking a Problem in Reactive Applications?

WebFlux uses an event-loop for orchestration work. The event-loop must not be held by long waits such as blocking JDBC, blocking file I/O, blocking HTTP calls, or a blocking Kubernetes client.

Unsuitable example:

```java
@GetMapping("/catalog/{id}")
Mono<CatalogView> get(String id) {
    Inventory result = blockingClient.findByProductId(id); // blocks the event-loop
    return Mono.just(CatalogView.from(result));
}
```

If a blocking client cannot yet be replaced, isolate it on an appropriate scheduler:

```java
@GetMapping("/catalog/{id}")
Mono<CatalogView> get(String id) {
    return Mono.fromCallable(() -> blockingClient.findByProductId(id))
            .subscribeOn(Schedulers.boundedElastic())
            .map(CatalogView::from);
}
```

This reduces impact on the event-loop without making the client non-blocking. Bound concurrency, set timeouts, and monitor scheduler queues. If blocking operations form the primary path, MVC can be a simpler and more predictable choice.

Do not call `block()` inside a reactive controller to turn a pipeline into sequential code:

```java
// Avoid in reactive request path
Inventory inventory = reactiveClient.findByProductId(id).block();
```

`block()` undermines the model's benefits and can cause deadlocks or thread starvation depending on context. Chain pipelines using `flatMap`, `map`, `zip`, and appropriate operators.

## 9. Backpressure, Fan-Out, and Resource Limits

Reactive is often discussed alongside backpressure: downstream can signal how much data it can process. This helps when streaming many items, but does not automatically protect the app from generating too many downstream requests.

Example of a request fetching data for multiple products:

```java
Flux<Inventory> loadAll(Flux<String> productIds) {
    return productIds
            .flatMap(inventoryClient::findByProductId, 16);
}
```

The limit `16` is an illustrative concurrency cap; real values depend on latency, connection pools, `inventory-service` limits, and SLOs. Unbounded `flatMap` can trigger massive fan-out, overwhelming both client and server.

In MVC, corresponding limits may reside in thread pools, queues, semaphores, or batches. Both models need bounds on:

- downstream connections;
- concurrent requests;
- response and buffer sizes;
- wait timeouts;
- retries and backoff;
- maximum load per Pod.

Reactive improves expressing and coordinating I/O under certain loads, but it does not replace rate limits, circuit breakers, timeouts, or capacity planning.

## 10. Health Endpoints and Probes

Kubernetes needs to know whether a Pod has finished starting and is ready to receive traffic. Both MVC and WebFlux can expose health endpoints, yet probe checks must match the actual runtime and port.

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  failureThreshold: 30
  periodSeconds: 10
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 10
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 20
```

This is an illustrative manifest. Endpoints must be secured and exposed according to project policy. Do not include a slow dependency in liveness if restarting will not fix the root cause. Readiness is usually more appropriate when a transient dependency prevents the Pod from serving requests.

Health checks must also respect the processing model. A reactive health indicator must not make blocking calls on the event-loop. An MVC health check may invoke a blocking client, yet still needs short timeouts so probe threads are not held too long.

## 11. Timeouts, Retries, and Downstream Errors

`inventory-service` can become slow or temporarily unavailable. Handling must align with your chosen model:

### In MVC

Configure timeouts on blocking HTTP clients and bound thread pools. If retrying, avoid holding too many threads while waiting. Use a circuit breaker to fail fast when downstream consistently errors.

### In WebFlux

Apply timeouts to pipelines and use bounded retry operators:

```java
Mono<Inventory> find(String id) {
    return webClient.get()
            .uri("/inventory/{id}", id)
            .retrieve()
            .bodyToMono(Inventory.class)
            .timeout(Duration.ofSeconds(2))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(100)));
}
```

This is a skeleton example; only retry recoverable errors and ensure idempotency. Retries can amplify load when the entire cluster is overloaded. Reactive does not make timeouts unnecessary.

## 12. Choosing a Model Through Scenarios

### Scenario A: Internal CRUD with JPA

`catalog-service` handles HTTP requests, reads PostgreSQL via JPA, and calls one small service with a blocking client. The team knows Spring MVC and has no streaming requirement.

Servlet/MVC is the sensible starting choice. Simplicity in transactions, thread dumps, debugging, and JPA libraries usually outweighs forcing a reactive pipeline across every layer.

### Scenario B: Fan-Out API Gateway

A gateway handles many concurrent connections, calls multiple services over HTTP, aggregates responses, and spends more time waiting on I/O than executing CPU work. All clients support reactive.

WebFlux is worth evaluating. Design fan-out limits, timeouts, backpressure, connection pools, and event-loop observability. If one downstream only offers a blocking client, replace it or isolate it carefully.

### Scenario C: Data Streaming

The application emits Server-Sent Events or streams many records while keeping many connections open. Reactive fits better when both the data source and response can stream. Servlet can still support certain streaming patterns, though thread and buffer management must be measured.

### Scenario D: Blocking Kubernetes Client Is the Main Path

The application frequently reads the Kubernetes API with a blocking client while handling mostly CRUD requests. WebFlux is still possible, yet the cost of isolating blocking calls and operating reactive pipelines must be justified. MVC can reduce complexity when there is no clear reactive requirement.

## 13. Observing and Testing by Model

Do not evaluate Servlet or reactive using a single synthetic benchmark. Measure realistic workloads:

| Observation Group | Servlet/MVC | Reactive/WebFlux |
|---|---|---|
| p95/p99 latency | Thread wait, pool wait, and downstream | Event-loop queue, pipeline, and downstream |
| CPU | Thread context switching and serialization | Event-loop, operators, and serialization |
| Memory | Thread stacks, requests, and buffers | Buffers, queues, contexts, and pipelines |
| Bottlenecks | Thread pool, connection pool | Event-loop, scheduler, connection pool |
| Errors | Thread dumps, request logs | Error signals, context, async traces |
| Kubernetes | Readiness, rollout, resource limits | Additional event-loop and scheduler checks |

Testing should cover:

- downstream responding fast, slow, and timing out;
- Service DNS with valid name, wrong namespace, and missing endpoints;
- wrong `targetPort` or application binding to the wrong interface;
- ConfigMap changing while the Pod is running;
- Secret rotation;
- Kubernetes API returning `Forbidden` or becoming temporarily unreachable;
- readiness transitioning from ready to not ready;
- replica count changing during a rollout.

With WebFlux, monitor for event-loop blocking using appropriate observability tools. With MVC, monitor thread pools and long-held threads. Both require trace correlation linking incoming requests to downstream `inventory-service` calls.

## 14. Common Transition Mistakes

### Swapping Only the Starter While Keeping Blocking Clients

The application may start under WebFlux yet still block the event-loop. Inventory all I/O points and verify their corresponding clients.

### Calling `block()` to Bypass Reactive Types

This defeats the pipeline and can introduce bottlenecks. If the team is not ready for reactive, choosing MVC is a clearer decision.

### Assuming Reactive Automatically Load-Balances

Reactive is an asynchronous processing model. Discovery and load balancing remain separate capabilities. You can use WebFlux with DNS Services, or use discovery with an appropriate client; the two concepts are distinct.

### Using Unbounded Retries

Retries in either MVC or WebFlux can turn a minor incident into a request storm. Always bound attempts, backoff, timeouts, and check idempotency.

### Configuring Probes on the Wrong Port

WebFlux may run on a different port than MVC, or an app may use an externally configured port. Cross-check server port, Service `targetPort`, and probes before concluding a Pod is unhealthy.

### Enabling Too Many Spring Cloud Kubernetes Modules

An application calling a Service via DNS does not necessarily need `DiscoveryClient`. An application only reading mounted ConfigMap files does not necessarily need an API configuration client. Each starter adds configuration, permissions, caches, and operational surface area.

## 15. Practical Decision Workflow

You can follow this workflow when creating a project:

```mermaid
flowchart TD
    A[List requests and downstreams] --> B{Mostly JDBC/JPA or blocking clients?}
    B -->|Yes| C[Prefer Servlet/MVC]
    B -->|No| D{High concurrent I/O, streaming, or fan-out?}
    D -->|Yes| E[Evaluate WebFlux/reactive]
    D -->|No| C
    E --> F{Are all critical I/O paths reactive?}
    F -->|Yes| G[Design pipeline, backpressure, and limits]
    F -->|No| H[Replace clients or isolate blocking; re-measure]
    C --> I[Design thread pool, timeouts, and connection pool]
    G --> J[Load test with Kubernetes probes]
    H --> J
    I --> J
```

After deciding, document the choices in project documentation:

- web runtime and server;
- database driver and HTTP client;
- how ConfigMaps/Secrets are read;
- DNS vs. `DiscoveryClient`;
- whether LoadBalancer is enabled;
- where blocking operations are permitted;
- timeouts, retries, circuit breakers, and concurrency limits;
- readiness/liveness/startup probes;
- metrics to monitor.

This record prevents new dependencies from quietly breaking the chosen model.

## 16. Practical Conclusion

Both Servlet/MVC and reactive are valid choices for Spring applications on Kubernetes. MVC typically suits CRUD, JPA, and familiar blocking ecosystems. WebFlux is worth considering for high concurrent I/O, streaming, or fan-out when the entire path can operate asynchronously.

Spring Cloud Kubernetes does not mandate a single model. `ConfigMap`, `Secret`, Service DNS, `DiscoveryClient`, Spring Cloud LoadBalancer, and Configuration Watcher must be integrated into your request model according to concrete requirements. Deployment quality depends on consistency across runtime, clients, RBAC, timeouts, probes, and bean refresh behavior.

Choose the model your team can explain, measure, and operate. If there is no clear reactive requirement yet, start with the simpler path, set bounds, and observe real traffic. If the problem inherently involves heavy concurrent I/O or streaming, invest in reactive from the start and keep the event-loop non-blocking.
