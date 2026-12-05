# Do Not Block Reactive Threads with Slow Tasks

In a WebFlux application, a request can flow through multiple asynchronous steps without holding a dedicated thread during I/O waits. Event-loop threads handle many connections, so a slow synchronous operation—such as a JDBC query, blocking HTTP call, large file read, or `Thread.sleep()`—can stall numerous other requests if run directly on the event loop.

Spring AI supports both synchronous calls and Reactor-based streaming. However, `.stream()` returning a `Flux` does not automatically make all code inside tools non-blocking. `@Tool`/`MethodToolCallback` callbacks have a synchronous execution contract; in Spring AI 2.1.0, the documentation notes that tool calling is imperative and can form blocking workflows. Spring AI 2.1.1-SNAPSHOT documentation further clarifies that synchronous tools run on Reactor `boundedElastic` during streaming calls. This is a version-specific difference; verify your actual dependency before relying on scheduler details.

This lesson focuses on identifying blocking operations, offloading them from the event loop with Reactor, using `ChatClient` in WebFlux, and designing separate execution paths when business services already expose reactive APIs. The goal is to keep reactive threads free to accept new requests while tools wait on databases, HTTP calls, or external systems.

## 1. Why Does a Blocking Task Stall WebFlux?

WebFlux typically runs on a small number of event-loop threads. One event loop can multiplex I/O for many connections because it spends little time holding a dedicated thread per request. When blocking code runs on an event loop, that thread cannot process other events until the task completes.

For instance, suppose a tool calls an ERP service that takes 2 seconds via a synchronous HTTP client. If it runs on the event loop, that thread cannot serve other requests during those 2 seconds. As more tools block, more event-loop threads get pinned, increasing latency and triggering cascading timeouts.

```mermaid
sequenceDiagram
    participant C1 as Request A
    participant C2 as Request B
    participant E as WebFlux event loop
    participant T as Tool / ERP blocking API

    C1->>E: Receive request A
    E->>T: Call synchronous API
    Note over E,T: Event loop blocked while waiting
    C2->>E: Request B arrives
    Note over C2,E: Request B must wait for free event loop
    T-->>E: Return result after 2s
    E-->>C1: Resume response A
    E->>C2: Start processing request B
```

When offloading the blocking task to a dedicated scheduler, the event loop can continue serving Request B while a worker thread waits on the ERP:

```mermaid
sequenceDiagram
    participant C1 as Request A
    participant C2 as Request B
    participant E as WebFlux event loop
    participant S as boundedElastic worker
    participant T as Tool / ERP blocking API

    C1->>E: Receive request A
    E->>S: Offload blocking task to scheduler
    S->>T: Call synchronous API
    C2->>E: Request B arrives
    E-->>C2: Event loop continues handling request B
    T-->>S: Return result
    S-->>E: Emit result into reactive chain
    E-->>C1: Resume response A
```

`boundedElastic` does not turn a synchronous call into a non-blocking one. It dedicates a worker to wait on that call, keeping the event loop unblocked. Bound worker counts and queues so traffic spikes do not turn into unbounded queues.

## 2. Identifying Blocking Operations in Tools

A tool may look short yet still block because an underlying service uses synchronous APIs. Inspect the entire call chain from the `@Tool` method down to repositories, HTTP clients, and SDKs.

| Operation | Common blocking examples | How to handle |
| --- | --- | --- |
| Database | JDBC, `JdbcTemplate`, JPA/Hibernate, `EntityManager` | Run on a bounded worker or migrate to R2DBC/reactive repositories |
| HTTP | `RestTemplate`, `RestClient`, synchronous Feign, synchronous SDKs | Use `WebClient`/async SDKs or offload synchronous calls |
| File | `Files.readAllBytes`, reading large files, filesystem I/O | Offload I/O; use streaming file APIs where appropriate |
| Queue | Synchronous consumer/client waiting for response | Use reactive/async clients or a dedicated worker |
| Java concurrency | `Future.get()`, `CompletableFuture.join()`, `CountDownLatch.await()` | Compose with `Mono`/`Flux`, or offload the blocking part |
| Delay | `Thread.sleep()` | Use `Mono.delay()` for intentional waiting |
| Misused reactive code | `.block()`, `.blockFirst()`, `.blockLast()` on event loop | Return publishers and compose with operators |

A method without the `synchronized` keyword can still block. For example, `orderRepository.findById(id)` may use JDBC; `paymentSdk.getStatus(id)` may wait on HTTP; `future.join()` may wait on another incomplete task.

## 3. Distinguishing Synchronous, Reactive, and Streaming APIs in Spring AI

`ChatClient` exposes two primary invocation styles:

| API | Return type | Characteristics |
| --- | --- | --- |
| `.call()` | Synchronous result such as `String`, `ChatResponse`, or entity | Caller waits until the model and tool loop complete |
| `.stream()` | `Flux<String>`, `Flux<ChatResponse>`, or `Flux<ChatClientResponse>` | Results are emitted incrementally via Reactor |

`ChatClient.stream()` streams model output, but does not guarantee every service called by tools is non-blocking. Tool methods must still adhere to Spring AI's contract.

With `MethodToolCallback`, asynchronous/reactive types such as `CompletableFuture`, `Future`, `Mono`, and `Flux` are not supported as parameter or return types of tool methods. Those types cannot be represented directly in JSON Schema understood by the model. Hence, the following example is not a valid tool method declaration:

```java
@Tool(description = "Look up order")
Mono<OrderStatus> getOrderStatus(String orderId) {
    return orderService.findStatus(orderId);
}
```

To integrate reactive services into a standard tool calling flow, use an appropriate adapter layer or an application-managed orchestrator. Never return `Mono`/`Flux` as though it were data the model can read.

### Documentation Differences Across Spring AI Versions

- **Spring AI 1.1.x:** tool execution was built into `ChatModel`; reactive apps had to take special care because the tool calling loop was imperative.
- **Spring AI 2.0.x and 2.1.0 stable:** the tool calling loop lives in `ToolCallingAdvisor` inside `ChatClient`. The 2.1.0 docs note that tool calling is an imperative/blocking workflow; built-in advisors have a blocking path for `.call()` and non-blocking handling for `.stream()`.
- **Spring AI 2.1.1-SNAPSHOT:** evolving documentation explicitly states that synchronous tools run on Reactor `boundedElastic` during streaming calls. This is a snapshot, not a stable release; check the source/Javadoc of your exact version before depending on this behavior.

Do not assume a scheduler configuration exists on every builder. For example, Spring AI 2.1.0's `ToolCallingAdvisor.Builder` Javadoc lists configurations for manager, advisor order, eligibility checker, and conversation history; it does not have a `scheduler(...)` method. Another advisor may have its own scheduler, but do not copy that advisor's configuration onto `ToolCallingAdvisor` if the API does not support it.

## 4. Avoiding Patterns That Cause Premature Blocking

### Calling `.call()` Before Building the Publisher

The following snippet calls the model as soon as the controller method executes, before the `Mono` is subscribed:

```java
// Wrong in WebFlux: call() runs synchronously when building Mono.
@GetMapping("/answer")
Mono<String> answer(String question) {
    String result = chatClient.prompt()
            .user(question)
            .call()
            .content();

    return Mono.just(result);
}
```

`Mono.just(...)` merely wraps an already-computed value. It does not move the preceding blocking call onto another scheduler.

### Blocking a Reactive Publisher with `.block()`

```java
// Wrong if called on the event loop.
@Tool(description = "Look up order status")
String getOrderStatus(String orderId) {
    return orderService.findStatusReactive(orderId).block();
}
```

`.block()` waits for the publisher to complete on the current thread. If that thread is a Reactor non-blocking thread, Reactor may throw `IllegalStateException`; otherwise, the thread remains pinned while waiting.

### Using `publishOn` After a Blocking Call

```java
// Wrong: blocking call already ran before publishOn switched downstream.
Mono<Order> order = Mono.just(orderRepository.findById(orderId))
        .publishOn(Schedulers.boundedElastic());
```

`publishOn` switches downstream signal processing after the operator's position. It cannot go back in time to move a `findById` call that already executed earlier.

### Subscribing Manually Inside a Service

```java
// Discouraged: detaches subscription from request lifecycle.
public void notifyAsync(String orderId) {
    notificationService.send(orderId).subscribe();
}
```

Calling `subscribe()` yourself makes it hard for callers to manage errors, cancellation, timeouts, and backpressure. Return `Mono`/`Flux` so the calling layer decides when to subscribe.

## 5. Wrapping a Blocking Call with `Mono.fromCallable`

When JDBC/JPA or synchronous SDKs cannot yet be replaced, create a lazy publisher with `Mono.fromCallable` and place `subscribeOn(Schedulers.boundedElastic())` right after the source.

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<Order> findOrder(String orderId) {
    return Mono.fromCallable(() -> orderRepository.findById(orderId)
                    .orElseThrow(() -> new OrderNotFoundException(orderId)))
            .subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable` runs only upon subscription. `subscribeOn` controls the scheduler where subscription and the callable source execute. The repository call runs on a bounded-elastic worker rather than the event loop.

Do not wrap an already-evaluated value:

```java
// Wrong: repository already ran before Mono was created.
Mono<Order> order = Mono.just(orderRepository.findById(orderId).orElseThrow());

// Right: repository only runs upon subscription.
Mono<Order> order = Mono.fromCallable(() ->
        orderRepository.findById(orderId).orElseThrow())
    .subscribeOn(Schedulers.boundedElastic());
```

If an operation returns multiple elements, use `Flux.defer` or `Flux.fromIterable` suited to the data source. Do not return `null` from `Mono.fromCallable`; Reactor treats a `null` return as an empty publisher. Convert missing records into a business exception or an explicit result type.

## 6. Using `subscribeOn` and `publishOn` in the Right Places

These two operators change execution context at two different points:

| Operator | Effect | Common placement |
| --- | --- | --- |
| `subscribeOn(scheduler)` | Shifts subscription and data emission to the specified scheduler | Immediately after a blocking source wrapped with `fromCallable` |
| `publishOn(scheduler)` | Shifts downstream signal processing from that operator onward | After receiving data, before a step requiring a different scheduler |

Example combining blocking JDBC read with CPU processing:

```java
return Mono.fromCallable(() -> orderRepository.findById(orderId).orElseThrow())
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(orderMapper::toSummary);
```

In this example, the repository runs on bounded elastic; the mapping step moves to the scheduler meant for CPU-bound work. Do not offload blocking I/O onto `Schedulers.parallel()` or `Schedulers.single()`.

`publishOn` is not a substitute for `subscribeOn` on a blocking source. Placing an operator on the wrong side of the source will not keep the blocking call off the event loop.

## 7. Moving Synchronous ChatClient Calls Off the Event Loop

If the application needs `.call()` in a WebFlux endpoint, wrap the entire imperative workflow in `Mono.fromCallable` and offload it. This fits when returning a single response and incremental token streaming is not needed.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@RestController
class BlockingChatController {

    private final ChatClient chatClient;

    BlockingChatController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping("/ai/answer")
    Mono<String> answer(@RequestParam String question) {
        return Mono.fromCallable(() -> chatClient.prompt()
                        .user(question)
                        .call()
                        .content())
                .subscribeOn(Schedulers.boundedElastic());
    }
}
```

The `.call()` and its tool loop run on a bounded-elastic worker. The event loop receives the result only when the publisher emits. This works as a transitional pattern while AI services remain imperative, though it still holds one worker thread for the entire duration of the model and tools. Cap concurrency and gradually migrate I/O services to non-blocking APIs where practical.

Do not use this pattern for a long-running streaming endpoint if real-time incremental output is the goal. When streaming is needed, use `.stream()` and verify the model/advisor/tool scheduler for your exact Spring AI version.

## 8. Using ChatClient.stream in WebFlux

For an SSE endpoint, return the `Flux` directly from `ChatClient.stream()`:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import reactor.core.publisher.Flux;

@GetMapping(value = "/ai/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<String> stream(@RequestParam String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content();
}
```

Do not call `.blockLast()` in the controller. WebFlux subscribes and writes elements into the response stream. If there are tool calls, `ToolCallingAdvisor` orchestrates iterations and completes the stream only when the model gives its final answer per the active version's mechanism.

### Scheduler on the Streaming Path

In Spring AI 2.1.0 stable, the ChatClient docs state that the advisor streaming path uses non-blocking operations, yet tool calling remains an imperative workflow. In 2.1.1-SNAPSHOT documentation, Spring AI describes synchronous tools as running on `Schedulers.boundedElastic()` during streaming. Verify behavior against the exact artifact you run using thread tests or BlockHound rather than assuming every version shares the same mechanism.

When configuring a dedicated scheduler for an advisor, only do so if that advisor's builder exposes a scheduler API. Spring AI 2.1.0's `ToolCallingAdvisor.Builder` Javadoc does not list `scheduler(...)`; do not add that method to your code based on examples from `MessageChatMemoryAdvisor` or other advisors.

If you are using a Spring AI version where blocking tool callbacks might run directly on a reactive thread, choose one of these options:

- Use a Spring AI release with confirmed tool execution offloading.
- Migrate tool services to non-blocking clients and orchestrate reactively at the application layer.
- Manage the tool call loop manually with a reactive orchestrator instead of calling a synchronous manager on the event loop.
- Temporarily run the full imperative `.call()` request on bounded elastic if streaming is unnecessary.

Do not append `.publishOn(Schedulers.boundedElastic())` at the end of a `Flux` and assume earlier callbacks automatically switch threads. Operators only affect downstream stages after their placement.

## 9. Using WebClient or R2DBC to Keep I/O Non-Blocking

If services already expose reactive APIs, keep publishers end-to-end across services and controllers. Example using `WebClient`:

```java
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
class InventoryClient {

    private final WebClient webClient;

    InventoryClient(WebClient.Builder builder) {
        this.webClient = builder.baseUrl("https://inventory.internal").build();
    }

    Mono<InventoryStatus> findStatus(String sku) {
        return webClient.get()
                .uri("/items/{sku}", sku)
                .retrieve()
                .bodyToMono(InventoryStatus.class);
    }
}
```

Do not call `.block()` inside this service. Compose publishers using `flatMap`, `map`, `zip`, or appropriate operators.

Example combining two independent reactive sources:

```java
Mono<OrderOverview> loadOverview(String orderId) {
    Mono<Order> order = orderClient.findOrder(orderId);
    Mono<InventoryStatus> inventory = inventoryClient.findStatusForOrder(orderId);

    return Mono.zip(order, inventory)
            .map(tuple -> new OrderOverview(tuple.getT1(), tuple.getT2()));
}
```

If a source returns `Mono<Void>` or can complete empty, do not use `zip` as if it always emits a value. For operations that only signal completion, consider `Mono.when(...)`; for potentially empty data, handle `defaultIfEmpty` or `switchIfEmpty` according to business rules.

## 10. When the Tool Method Is Synchronous but the Underlying Service Is Reactive

A standard `@Tool` method typically returns completed data for Spring AI to serialize as a string back to the model. Never return a publisher as the result. If a tool method calls a reactive service, avoid calling `.block()` on an unknown-scheduler thread.

Example of an inappropriate design:

```java
@Tool(description = "Look up inventory")
InventoryStatus getInventory(String sku) {
    return inventoryClient.findStatus(sku).block();
}
```

There are two architectural approaches:

1. **Synchronous tool callbacks:** use synchronous services and ensure callbacks run on workers dedicated to blocking work. This aligns with `MethodToolCallback`; enforce thread limits and wait timeouts.
2. **Application-owned reactive orchestration:** let the model emit tool call requests, then have the application dispatch tool names and arguments to `Mono`/`Flux` services, await completion with reactive operators, and construct tool responses for the next model turn. This is custom orchestration, not a `@Tool` method returning `Mono`.

Sketch of reactive dispatch:

```java
import org.springframework.ai.chat.model.ToolContext;
import reactor.core.publisher.Mono;

Mono<String> dispatchReactive(String toolName, String arguments, ToolContext context) {
    return switch (toolName) {
        case "findInventory" -> {
            InventoryRequest request = parseArguments(arguments, InventoryRequest.class);
            authorizationService.assertCanReadInventory(context, request.sku());
            yield inventoryClient.findStatus(request.sku())
                    .map(this::toModelJson);
        }
        case "findOrder" -> {
            OrderRequest request = parseArguments(arguments, OrderRequest.class);
            authorizationService.assertCanReadOrder(context, request.orderId());
            yield orderClient.findOrder(request.orderId())
                    .map(this::toModelJson);
        }
        default -> Mono.error(new UnknownToolException(toolName));
    };
}
```

`parseArguments`, `authorizationService`, `ToolContext`, DTOs, and clients are application-defined components; `parseArguments` must convert JSON errors into controlled input errors. In a custom loop, the application aggregates the model response, validates tool names and arguments, calls `dispatchReactive`, builds `ToolResponseMessage` tied to exact tool-call IDs, updates conversation history, and calls the model for the next turn. Never invoke `ToolCallingManager.executeToolCalls(...)` synchronously on the event loop if that implementation runs blocking callbacks.

When implementing custom orchestration, preserve Spring AI's built-in responsibilities: permissions and tenant isolation, tool-call limits, confirmation, error processing, `returnDirect`, observation/tracing, message ordering, and turn limits. A custom loop must never skip permission checks just because dispatch uses `Mono`.

## 11. Using Bounded `flatMap` When Calling Multiple Services

`flatMap` can subscribe to multiple publishers concurrently. When fanning out multiple I/O calls, set a concurrency cap instead of launching thousands of requests at once.

```java
Flux<InventoryStatus> statuses = Flux.fromIterable(skus)
        .flatMap(inventoryClient::findStatus, 8);
```

The `8` parameter limits concurrent active inner subscriptions. If input ordering must be preserved while still overlapping execution, use `flatMapSequential`:

```java
Flux<InventoryStatus> statuses = Flux.fromIterable(skus)
        .flatMapSequential(inventoryClient::findStatus, 8);
```

Choose the operator based on requirements:

| Operator | Concurrency | Emission ordering |
| --- | --- | --- |
| `concatMap` | Sequential | Preserves source order |
| `flatMap` | Can be concurrent | Completion order |
| `flatMapSequential` | Can be concurrent | Preserves source order |

For tool calls, always tie each result to its corresponding tool-call ID. If the model response requires preserving call list order, use `flatMapSequential` or attach indices and sort before building the tool response.

## 12. Backpressure, Queues, and Resource Limits

Offloading blocking work does not mean accepting unlimited work. `boundedElastic` caps workers and queues; custom schedulers need similar bounds.

Key design considerations:

- Limit concurrent blocking tasks.
- Bound waiting queues and handle full-queue scenarios.
- Set per-dependency timeouts and an overall request deadline.
- Use separate bulkheads for databases, HTTP APIs, file I/O, or SDKs with different quotas.
- Avoid creating a new scheduler per request; create application-scoped schedulers and dispose of them on shutdown.
- Track queue depth, active workers, task wait time, execution time, and rejection counts.

You can create a dedicated bounded scheduler for a specific workload:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Component
class LegacyErpScheduler {

    private final Scheduler scheduler = Schedulers.newBoundedElastic(
            16, 200, "legacy-erp");

    Scheduler scheduler() {
        return scheduler;
    }

    @PreDestroy
    void shutdown() {
        scheduler.dispose();
    }
}
```

Use this scheduler at the blocking source:

```java
Mono<ErpOrder> findLegacyOrder(String id) {
    return Mono.fromCallable(() -> legacyErpClient.findOrder(id))
            .subscribeOn(legacyErpScheduler.scheduler());
}
```

`16` workers and a queue of `200` are illustrative values. Size them based on connection pools, ERP quotas, latency, and measured load. When the queue fills, the publisher may emit a rejection error; map overload errors to actionable responses rather than blindly retrying and worsening load.

## 13. Do Not Use `parallel()` Instead of boundedElastic for Blocking I/O

`Schedulers.parallel()` is meant for short CPU-bound computations, not waiting on JDBC or synchronous HTTP. If blocking tasks run on a scheduler designed for non-blocking work, Reactor may detect it and throw an error when code attempts to block; even when undetected, the small pool of workers still gets pinned.

```java
// Unsuitable for blocking JDBC.
Mono.fromCallable(() -> orderRepository.findById(orderId).orElseThrow())
        .subscribeOn(Schedulers.parallel());

// More suitable for blocking sources.
Mono.fromCallable(() -> orderRepository.findById(orderId).orElseThrow())
        .subscribeOn(Schedulers.boundedElastic());
```

If CPU computation is needed after reading data, switch schedulers after I/O finishes:

```java
return Mono.fromCallable(() -> orderRepository.findById(orderId).orElseThrow())
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::calculateRiskScore);
```

Do not use `Schedulers.elastic()` in new code; that legacy unbounded scheduler hides backpressure issues. `boundedElastic` enforces clearer limits on blocking tasks.

## 14. Timeouts, Cancellation, and Side Effects

Reactive cancellation stops a subscription or stops downstream signal emission. It does not guarantee an already-started synchronous JDBC, HTTP, or SDK call stops immediately.

Example:

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

return Mono.fromCallable(() -> paymentClient.capture(paymentRequest))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(3));
```

If a timeout occurs, the client stops waiting, yet the payment system may have already processed the request. For tools with side effects:

- Use idempotency keys tied to the action/request ID.
- Query status before retrying an operation with an unknown outcome.
- Never assume cancellation rolled back a transaction.
- Use the HTTP/database client's own timeouts to bound low-level I/O.
- Explicitly choose behavior when an SSE client disconnects: continue the business operation or cancel if safe.

Do not substitute Reactor `timeout()` for socket or database timeouts. It only bounds publisher waiting time; underlying blocking clients still need their own timeouts so workers are not held indefinitely.

## 15. Propagating Security Context and Request Data Across Schedulers

When switching from the event loop to a worker thread, do not assume custom `ThreadLocal` values will copy automatically. Values like tenant ID, principal, correlation ID, or locale must be propagated intentionally via context.

With Reactor, use `Context` for subscription-scoped data. With reactive Spring Security, read `SecurityContext` from reactive security context rather than calling an imperative `ThreadLocal`-based API on a worker thread.

Spring JDBC/JPA transactions are typically thread-bound. If a blocking service requires `@Transactional`, open the transaction inside the callable executing on the worker; never open a transaction on the event loop and then hand off `EntityManager` access to another thread. Never share a persistence context or JPA entity manager across workers.

For tool calling, `ToolContext` should be built from authenticated application-layer identity and passed properly into callbacks. Never read principals or tenants from model-generated arguments. When offloading a task, pass only necessary, immutable, clearly request-scoped values.

Example propagating a correlation ID via Reactor Context:

```java
Mono<Order> loadOrder(String orderId) {
    return Mono.deferContextual(context -> {
        String correlationId = context.get("correlationId");
        return Mono.fromCallable(() -> orderService.find(orderId, correlationId))
                .subscribeOn(Schedulers.boundedElastic());
    });
}

Mono<Order> request = loadOrder(orderId)
        .contextWrite(context -> context.put("correlationId", correlationId));
```

If MDC or tracing context is needed on worker threads, configure Micrometer Context Propagation / Reactor integration matching your Spring Boot and Reactor versions. Never store user data in fields of singleton tool beans.

## 16. Error Handling in Reactive Chains

An exception emitted by a publisher becomes an `onError` signal and terminates the current sequence. Use operators matching the error type and recovery policy:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

return Mono.fromCallable(() -> legacyClient.findOrder(orderId))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(2))
        .onErrorMap(TimeoutException.class,
                exception -> new DependencyTimeoutException("Order service timeout", exception))
        .onErrorResume(OrderNotFoundException.class,
                exception -> Mono.empty());
```

`onErrorResume` replaces the failed sequence with a fallback publisher. Do not use `onErrorComplete()` or default values to swallow business errors if doing so misleads the model into thinking the tool succeeded.

In tool calling, map errors into structured results or let exceptions flow to `ToolExecutionExceptionProcessor` per your designed policy. Never send stack traces, connection strings, or secrets back to the model.

## 17. Testing to Detect Blocking

Tests must verify that publishers do not run blocking sources on the event loop and handle errors/cancellation per contract.

### StepVerifier for Blocking Wrappers

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void loadsOrderOnBoundedElastic() {
    Mono<Order> result = orderService.findOrder("ORD-10");

    StepVerifier.create(result)
            .expectNextMatches(order -> order.id().equals("ORD-10"))
            .verifyComplete();
}
```

To verify the exact execution thread, a fake repository can capture the thread name:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

AtomicReference<String> executionThread = new AtomicReference<>();

Mono<String> publisher = Mono.fromCallable(() -> {
    executionThread.set(Thread.currentThread().getName());
    return "ok";
}).subscribeOn(Schedulers.boundedElastic());

StepVerifier.create(publisher)
        .expectNext("ok")
        .verifyComplete();

assertThat(executionThread.get()).contains("boundedElastic");
```

Tests should avoid treating thread names as a production API contract; the goal is simply confirming the source is offloaded during tests.

### BlockHound

BlockHound detects common blocking calls on threads marked non-blocking. Use it in tests or development environments to catch accidental `.block()`, `Thread.sleep()`, and blocking APIs inside reactive pipelines. With third-party libraries, you may need narrow allowlists for known safe cases; never apply broad allowlists to mask application bugs.

### Recommended Test Matrix

| Scenario | What to verify |
| --- | --- |
| Wrapped blocking JDBC/SDK | Source runs on a bounded worker |
| Imperative `.call()` from WebFlux | Workflow runs off the event loop |
| `.stream()` with tools | Tool execution follows the pinned Spring AI version's scheduler |
| WebClient/R2DBC | No `.block()` calls in services/controllers |
| Concurrent requests | Event loop continues serving other requests while a tool is slow |
| Scheduler queue full | Overload errors are handled cleanly |
| Timeout | Client does not wait forever; I/O clients enforce their own timeouts |
| Cancellation | Does not assume side effects were rolled back |
| Security context | Principal/tenant is accurate on workers and inside tool callbacks |
| Service errors | `onError` is mapped per policy and never swallowed |

## 18. Pre-Production Checklist for Reactive Tool Flows

- [ ] Clearly identify whether endpoints use synchronous `.call()` or reactive `.stream()`.
- [ ] Audit tool methods and all called services for JDBC, JPA, synchronous HTTP clients, filesystem I/O, `.block()`, `.join()`, and `Thread.sleep()`.
- [ ] Never return `Mono`/`Flux`/`Future` from `MethodToolCallback` as if the model can consume publishers.
- [ ] Wrap blocking sources with `Mono.fromCallable` and `subscribeOn(boundedElastic)` when orchestrating reactively.
- [ ] Never use `publishOn` after a source to fix an already-executed blocking call.
- [ ] Never call `.block()` on the event loop or manually call `subscribe()` inside controllers/services.
- [ ] For imperative `.call()` in WebFlux, intentionally offload the whole workflow; prefer reactive APIs when streaming is needed.
- [ ] Verify tool calling scheduler behavior on your exact Spring AI version; do not treat snapshot behavior as a stable-release guarantee.
- [ ] Bound workers, queues, concurrency, timeouts, and rate limits per dependency.
- [ ] Propagate `ToolContext`, principal, tenant, and tracing context properly.
- [ ] Use idempotency keys for side effects and resolve ambiguous outcomes after timeouts.
- [ ] Test with StepVerifier, thread assertions, and BlockHound where appropriate.

A reactive application does not need to eliminate every synchronous library overnight. What matters is knowing exactly where blocking happens and offloading it to bounded workers—or replacing it with non-blocking APIs. With Spring AI, remember that standard tool callbacks remain a synchronous execution contract; `.stream()` only describes how model responses are received. Combining Reactor schedulers, tool execution, context propagation, and timeouts properly lets WebFlux keep serving incoming requests while a tool waits on business systems.

## References

- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1 — MethodToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallback.html)
- [Spring AI 2.1 — ToolCallingAdvisor.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ToolCallingAdvisor.Builder.html)
- [Spring AI 2.1.1-SNAPSHOT — ChatClient Implementation Notes](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/index.html)
- [Project Reactor — FAQ: Wrap a Synchronous, Blocking Call](https://projectreactor.io/docs/core/release/reference/faq.html#faq.wrap-blocking)
- [Project Reactor — Threading and Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html)
- [Project Reactor — Context Propagation](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html)
- [BlockHound](https://github.com/reactor/BlockHound)
