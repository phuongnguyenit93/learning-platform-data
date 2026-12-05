# AsyncRabbitTemplate with CompletableFuture

## 1. Problem: Calling a Service via RabbitMQ Without Blocking the Thread

In **Spring AMQP**, asynchronous processing flows typically use **RabbitTemplate** to send messages to an exchange, **@RabbitListener** to receive from a queue, and **bindings** for routing. For event-style tasks such as "order created," the producer usually does not need an immediate return value. Sometimes, however, an application must **send a request and obtain the matching reply**: checking inventory stock, calculating shipping fees, or looking up order status.

This pattern is called **request–reply**, or RPC over messaging. When using **RabbitTemplate.convertSendAndReceive(...)**, the calling thread blocks waiting for the result or a timeout. **AsyncRabbitTemplate** provides an API returning a **CompletableFuture** so the application can keep executing while the reply is in flight.

For example: an API receives a request to check stock for **SKU-42**. Service A publishes a request to RabbitMQ; Service B processes it and sends a reply; the CompletableFuture on Service A completes when the reply arrives or when an error/timeout occurs. Service A can attach callbacks or return the future to a supporting HTTP layer without calling **get()** or **join()** to block.

**Lesson objectives:** set up a request–reply flow with AsyncRabbitTemplate; declare exchanges/queues/bindings; return replies automatically from @RabbitListener; handle CompletableFuture, timeouts, correlation IDs, idempotency, and errors; and know when to choose RPC versus one-way asynchronous messaging.

> **Version scope:** Examples using **CompletableFuture** apply to **Spring AMQP 3.x and above**, where the asynchronous API uses CompletableFuture. If a project uses Spring AMQP 2.x, some APIs previously returned older Future/ListenableFuture types; check the library version in your project before applying sample code verbatim.

## 2. How Does the Request–Reply Flow Work?

~~~text
Service A (client)               RabbitMQ                Service B (worker)
------------------               --------                ------------------
AsyncRabbitTemplate
    |
    | 1. publish request
    |    exchange: stock.rpc.x
    |    routing key: stock.lookup
    |    replyTo: reply address
    |    correlationId: pairing identifier
    |-----------------------------> exchange
    |                                  |
    |                              binding
    |                                  |
    |                               stock.rpc.q ---------> @RabbitListener
    |                                                         |
    |                                                2. process inventory
    |                                                         |
    |  4. receive reply and                                   |
    |     complete future <----- reply destination <----------|
    |
    | 5. whenComplete / thenApply / error handling
    v
Asynchronous result
~~~

The request message carries **replyTo** so the server knows where to send the reply and **correlationId** so the client matches the exact reply to the waiting call. AsyncRabbitTemplate manages correlation for calls made through its request–reply API; you do not need to create a separate reply queue for every request.

A request–reply call has at least four distinct milestones:

| Milestone | Meaning |
| --- | --- |
| Client publishes request | Client asked RabbitMQ to deliver the message to Service B. |
| Broker accepts request | Can be verified via publisher confirms if configured; does not prove Service B processed it. |
| Worker processes and publishes reply | Worker business logic ran through to sending the result; the reply still needs to reach the client. |
| CompletableFuture completes | Client received and converted the reply, or the future failed due to timeout/error. |

Key point: **a non-blocking client API** does not automatically make the worker faster. RPC over RabbitMQ still depends on routing latency, queue load, worker resources, and reply delivery to the caller.

## 3. Preparing Spring Boot and Topology

The minimal example uses **spring-boot-starter-amqp**. The application needs connectivity to a running RabbitMQ broker; host, port, credentials, and TLS are configured per environment.

~~~xml
<!-- pom.xml: inside <dependencies> -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Topology for this example:

- **Direct exchange**: stock.rpc.x
- **Request queue**: stock.rpc.q, durable
- **Routing key**: stock.lookup
- **Reply destination**: managed by AsyncRabbitTemplate (typically **RabbitMQ Direct Reply-to** when supported by broker and configuration).

Declare the three request components just as in standard Spring AMQP setups:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StockRpcConfig {
    public static final String EXCHANGE = "stock.rpc.x";
    public static final String REQUEST_QUEUE = "stock.rpc.q";
    public static final String ROUTING_KEY = "stock.lookup";

    @Bean
    DirectExchange stockExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue stockRequestQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }

    @Bean
    Binding stockRequestBinding(Queue stockRequestQueue,
                                DirectExchange stockExchange) {
        return BindingBuilder.bind(stockRequestQueue)
                .to(stockExchange)
                .with(ROUTING_KEY);
    }

    @Bean
    AsyncRabbitTemplate asyncRabbitTemplate(RabbitTemplate rabbitTemplate) {
        AsyncRabbitTemplate asyncTemplate =
                new AsyncRabbitTemplate(rabbitTemplate);
        asyncTemplate.setReceiveTimeout(5_000L);
        return asyncTemplate;
    }
}
~~~

In the example above, **RabbitTemplate** and the RabbitMQ connection are auto-configured by Spring Boot from the starter and application properties. **AsyncRabbitTemplate** uses that RabbitTemplate to send requests while managing waiting and reply matching itself. **setReceiveTimeout(5_000L)** caps how long it waits for a reply at 5,000 ms. Choose timeouts based on real SLAs rather than setting arbitrary or unbounded values.

Register the AsyncRabbitTemplate bean in the Spring context so the reply listener's lifecycle is managed alongside the application. In a two-service architecture, Service A holds the producer/AsyncRabbitTemplate and Service B holds the listener; request topology must be declared consistently, typically by an infrastructure owner or a shared configuration module.

## 4. Worker Returning Results via @RabbitListener

In standard request–reply calls, the client already populates **replyTo**. A **@RabbitListener** method with a non-void return type is used by Spring AMQP to publish the reply to that address.

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class StockRpcListener {

    @RabbitListener(queues = StockRpcConfig.REQUEST_QUEUE)
    public String checkStock(String sku) {
        // Demo so it can run standalone; in production, query
        // a service or repository managing inventory counts.
        return "SKU-42".equals(sku) ? "AVAILABLE" : "UNAVAILABLE";
    }
}
~~~

You do not need to publish the reply manually via RabbitTemplate in this example, and **@SendTo is unnecessary** when the request already supplies replyTo: Spring AMQP uses the request's replyTo to send the result. **@SendTo** is useful in other situations, such as defining a default reply destination or handling messages without replyTo.

If the listener returns **null**, do not assume the client will receive a result containing null. Depending on reply handling, the worker may emit no reply message and the client will wait until timeout. For RPC, define an **explicit reply contract**, covering success, not-found, business errors, and response data.

The String example only illustrates the flow. When using DTOs/records, both sides must use a compatible **message converter** (typically JSON), schema conventions, and version compatibility; you cannot arbitrarily send an Object and assume it always materializes as the same Java class on the receiving side.

## 5. Client Sending Requests and Receiving CompletableFuture

The key difference is that **convertSendAndReceive(...)** returns a future for the converted reply instead of blocking the calling thread immediately.

~~~java
import java.util.concurrent.CompletableFuture;

import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class StockRpcClient {
    private final AsyncRabbitTemplate asyncRabbitTemplate;

    public StockRpcClient(AsyncRabbitTemplate asyncRabbitTemplate) {
        this.asyncRabbitTemplate = asyncRabbitTemplate;
    }

    public CompletableFuture<String> checkStockAsync(String sku) {
        if (sku == null || sku.isBlank()) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("SKU must not be blank"));
        }

        return asyncRabbitTemplate.<String>convertSendAndReceive(
                StockRpcConfig.EXCHANGE,
                StockRpcConfig.ROUTING_KEY,
                sku
        );
    }
}
~~~

Returning **CompletableFuture<String>** lets the calling layer compose follow-up work or return an asynchronous result to HTTP frameworks that support this return type. The snippet uses the default **SimpleMessageConverter** with String payloads; producer and listener agree on the data format.

Distinguishing the APIs:

| AsyncRabbitTemplate API | Return Value | Use When |
| --- | --- | --- |
| **sendAndReceive(...)** | Future holding raw **Message** | You need to inspect properties/headers or decode the body yourself. |
| **convertSendAndReceive(...)** | Future holding an object converted by **MessageConverter** | You want business data such as a String or DTO. |
| **RabbitTemplate.convertSendAndReceive(...)** | Synchronous result object | Blocking the thread until reply/timeout is acceptable. |

In Spring AMQP 3.x+, AsyncRabbitTemplate's specialized futures extend **CompletableFuture**, so standard CompletableFuture operators work directly. Do not assume every Spring AMQP major version shares the exact same return type.

## 6. Handling Results Without Calling get() or join()

**CompletableFuture** is especially useful when continuing work once the reply arrives. The following operators do not block the current thread:

~~~java
CompletableFuture<String> future =
        stockRpcClient.checkStockAsync("SKU-42");

future.thenApply(status -> {
    // Transform data when reply arrives.
    return "AVAILABLE".equals(status);
}).whenComplete((available, error) -> {
    if (error != null) {
        // Log/metrics/record error; do not log sensitive data.
        System.err.println("Stock RPC failed: " + error.getMessage());
    } else {
        System.out.println("Available: " + available);
    }
});

// Current thread continues without waiting here.
~~~

Commonly used operators:

| Method | Purpose | Caveat |
| --- | --- | --- |
| **thenApply(fn)** | Transforms the reply into another data type. | If `fn` throws an exception, the downstream future fails. |
| **thenCompose(fn)** | Chains another operation returning a future, avoiding nested futures. | Suited for sequential dependent requests. |
| **thenCombine(other, fn)** | Combines results from two independent futures. | A failure in either affects the combined outcome. |
| **whenComplete(fn)** | Observes success/failure, often for logging and metrics. | Do not use as a substitute for actual error handling. |
| **exceptionally(fn)** | Maps a failure into a fallback value. | Fallback value must make business sense. |
| **handle(fn)** | Computes a new result for both success and failure. | Avoid silently swallowing errors. |
| **get() / join()** | Waits for the future to complete. | **Blocks the thread**, defeating the purpose of the async model. |

Example combining two independent lookups to allow shipping only when both warehouses have stock:

~~~java
CompletableFuture<String> north =
        stockRpcClient.checkStockAsync("SKU-42");
CompletableFuture<String> south =
        stockRpcClient.checkStockAsync("SKU-42");

CompletableFuture<Boolean> inBothWarehouses =
        north.thenCombine(south,
                (a, b) -> "AVAILABLE".equals(a)
                        && "AVAILABLE".equals(b));
~~~

The snippet above only demonstrates **thenCombine**; to query two real warehouses, use routing keys/payloads identifying each warehouse. Both calls in the current example still go to the same request queue.

**Thread caution:** callbacks without the **Async** suffix may run on whichever thread completes the future, such as the reply-receiving thread. Do not run heavy computation or blocking I/O directly inside **thenApply/whenComplete**. When offloading to a dedicated pool, use **thenApplyAsync(..., executor)** or **thenComposeAsync(..., executor)** with an application-managed executor; avoid creating a new pool per request.

## 7. Timeouts, Late Replies, and Responsibility Boundaries

Suppose `receiveTimeout` is set to 5 seconds:

~~~text
t = 0s    Client sends request, future is pending.
t = 1s    Request sits in queue, worker is busy.
t = 5s    Client wait expires; future fails with timeout.
t = 7s    Worker finishes and sends reply.
          Reply is already too late for this call.
~~~

Normally, when the wait time expires, the future **completes exceptionally** (for instance with **AmqpReplyTimeoutException**, depending on version/configuration). **Never interpret a timeout as meaning the worker did not process or was cancelled**. The worker may still update data after the client stops waiting. If a reply arrives after the call's correlation entry was cleaned up, it cannot retroactively complete the already timed-out future successfully.

When handling errors:

~~~java
stockRpcClient.checkStockAsync("SKU-42")
        .whenComplete((reply, error) -> {
            if (error != null) {
                // Timeout, publish error, decoding error... must be
                // classified by exception type and actual context.
                System.err.println("RPC unavailable: " + error);
                return;
            }
            System.out.println("Reply: " + reply);
        });
~~~

To avoid keeping requests pending too long, set **AsyncRabbitTemplate.setReceiveTimeout(...)**. You can also add a deadline at the API/gateway layer, while understanding the interaction: **CompletableFuture.orTimeout(...)** completes the future on the Java side; it **does not cancel messages sitting in RabbitMQ**, nor does it stop the worker from processing. Establish a clear deadline and a policy for handling late outcomes.

Never retry automatically and indefinitely just because of a timeout. For side-effecting operations such as placing orders, debiting funds, or sending emails, the original request may have already succeeded. Retrying without an **idempotency key** risks duplicate actions.

## 8. Correlation ID, replyTo, and Direct Reply-to

An application can send hundreds of concurrent requests. Suppose:

~~~text
Request A -- correlationId: c-101 --\
                                     +--> same worker pool
Request B -- correlationId: c-102 --/

Reply B (c-102) arrives first -> completes future B.
Reply A (c-101) arrives later -> completes future A.
~~~

Because completion order does not necessarily match send order, you must never match replies by "whichever message arrived first." **AsyncRabbitTemplate** uses correlation metadata to map each returning message to the exact waiting future.

RabbitMQ offers **Direct Reply-to** via the special **amq.rabbitmq.reply-to** address. When supported and used, the client avoids declaring a dedicated durable reply queue per request. This is convenient for short RPCs while the client remains connected, though replies over Direct Reply-to are transient and **best-effort/at-most-once**: if the client disconnects or stops waiting, you cannot expect the broker to durably retain the reply for redelivery later.

Some systems use a **fixed reply queue** instead of Direct Reply-to. In that case, configure AsyncRabbitTemplate and the reply consumer compatibly, and account for client replicas: if multiple instances share one reply queue while each holds only its own futures, a reply can be consumed by an instance that does not own that correlation entry.

**Correlation ID serves protocol matching, while business request ID serves idempotency.** The two values may be related, yet they should not be treated as one: a retried business operation may generate a new AMQP message and a new correlation ID, while the **business request ID** must remain stable so the worker recognizes the operation was already executed.

## 9. Handling Common Failure Modes

| Scenario | What Can Happen | How to Handle |
| --- | --- | --- |
| Wrong exchange or routing key; missing binding | Request never reaches worker; future may time out. | Check topology, broker logs; configure publisher returns/confirms where needed. |
| Worker throws an exception | Worker sends no normal reply; request may retry/requeue per listener config while client waits and times out. | Define a business error contract; bounded retries, DLQ; monitor listener errors. |
| Reply arrives after timeout | Worker may have succeeded while client treats call as failed. | Idempotency, final-state query, design for late results. |
| Client disconnects while waiting | Future fails or times out; Direct Reply-to does not durably hold replies across client recovery. | Handle reconnects; pick a communication strategy matching SLAs. |
| Mismatched MessageConverter | Wrong payload type, deserialization errors, or unreadable content. | Align converter configuration and schema versions on both sides. |
| Surge in concurrent requests | Many pending futures, queue backlog, and cascading timeouts. | Bound in-flight requests, apply load shedding, scale workers, and track latency. |
| Request retried without idempotency | Data written or side effects triggered multiple times. | Add a unique business request ID and deduplicate on the worker. |

A **@RabbitListener throwing an exception** does not automatically turn into a business reply that the client understands. When business logic needs to report "SKU does not exist" or "invalid request," return a structured envelope such as **{success, data, errorCode}** with a compatible JSON converter. True system failures should be monitored separately rather than silently mapped to "out of stock."

Regarding delivery confirmations, distinguish carefully:

- **Publisher confirm**: broker confirmed the publish per confirm rules; does not prove the worker returned a reply successfully.
- **Publisher return**: with `mandatory` and returns enabled, detects some unroutable publishes; does not replace business confirmation.
- **Consumer ACK**: pertains to the message the worker received and handled per listener ACK mode; not proof that the client received the reply.
- **Future completed normally**: client actually received and converted the reply; still validate the business contents of the reply.

Systems need a **dead-letter queue** for unprocessable failed requests, retries with sensible backoff, and metrics separating requests sent, successful replies, error replies, timeouts, and dead-lettered messages.

## 10. Operational Metrics and Load Control

An RPC system over RabbitMQ should monitor:

| Metric / Setting | Why It Matters |
| --- | --- |
| **receiveTimeout** | Bounds how long the future waits for a reply; must fit within the caller's deadline. |
| **Request queue depth and consumer lag** | Backlog can push replies past the client's timeout. |
| **In-flight RPC requests** | Number of calls waiting on replies affects memory, connections, and stability. |
| **Latency p50/p95/p99** | Separates normal paths from tail latency and informs timeout sizing. |
| **Timeouts, publish failures, and reply conversion failures** | Different error classes requiring different remediation. |
| **Consumer concurrency and processing time** | Determines request throughput capacity. |
| **Duplicate requests / business IDs** | Reveals whether retries are causing repeated processing. |

Never let in-flight requests grow unbounded. Even when each call returns a CompletableFuture immediately, the template still retains correlation state for every unfinished call. Use rate limits, bulkheads, or semaphores to cap client concurrency while scaling worker concurrency safely.

If an HTTP API returns a CompletableFuture, align the **HTTP timeout**, **RPC receiveTimeout**, and **worker processing time**. An HTTP gateway may close the connection before RabbitMQ delivers the reply; neither the application future nor the worker request is automatically cancelled when the HTTP client disconnects.

Log the **business requestId** and trace ID across request, worker, and reply; keep sensitive payload fields out of logs. AMQP correlation maps replies, while application tracing pinpoints latency across multiple services.

## 11. Verifying Behavior

Practice across two applications or two components in one application:

1. Start RabbitMQ and Service B; verify that exchange **stock.rpc.x**, queue **stock.rpc.q**, and binding **stock.lookup** exist.
2. From Service A, call **checkStockAsync("SKU-42")**. Verify the caller receives a CompletableFuture immediately and the final callback prints **AVAILABLE**.
3. Call multiple SKUs concurrently. Intentionally vary worker processing times to verify replies still correlate to the right requests regardless of arrival order.
4. Add a worker delay longer than **receiveTimeout**. Observe the future failing; then verify the worker may still complete the work despite the client timeout.
5. Pause the consumer and observe request queue growth and multiple future timeouts. Restart the consumer and observe that old queued requests can still be processed.
6. Remove the binding in a test environment to simulate an unroutable request. Verify metrics, publisher returns/confirms (if configured), and timeout behavior.
7. For a side-effecting operation, send two requests with the same **business request ID**; the worker must deduplicate so the side effect executes only once.

**Unit test tip for the caller:** mock AsyncRabbitTemplate to return an incomplete future; invoke the client and assert it returns immediately; complete the future with **complete("AVAILABLE")** or **completeExceptionally(...)** to test downstream chaining. **Integration test tip:** use a real RabbitMQ broker or Testcontainers to verify replyTo, correlation, timeouts, and reply listener lifecycle. Pure mocks cannot verify broker routing.

## 12. When Should and Shouldn't You Use Async Request–Reply?

| Need | Better Fit | Reason |
| --- | --- | --- |
| Need a quick business answer without blocking the caller thread | **AsyncRabbitTemplate + CompletableFuture** | Allows callback composition and timeout control using RabbitMQ as transport. |
| Legacy synchronous API with low traffic needing simple code | **RabbitTemplate.convertSendAndReceive(...)** | Easy to follow, though it blocks the thread while waiting. |
| Broadcast an event for multiple services to react independently | **Publish event, @RabbitListener** | No single matching reply needed; reduces temporal coupling between services. |
| Work lasting several minutes or needing to continue after client leaves | **Async job + persisted state + status query/result event** | Avoids holding large numbers of pending futures and relying on transient replies. |
| Transactions needing strong consistency, durable outcomes, and deduplication | **Workflow/outbox/idempotent consumer with persisted state** | Single RPC calls do not provide exactly-once guarantees or distributed transactions. |

AsyncRabbitTemplate solves **waiting for a reply without occupying the calling thread**, yet it **does not make RPC fully decoupled**: worker processing time still dictates when the client gets its answer. If the goal is background execution with results retrieved much later, persisting task state is usually a better match.

## 13. Hands-On Exercise

**Context:** The Order service needs to ask the Inventory service whether enough stock exists to place an order. The Inventory service may take 100 ms to several seconds depending on load. The Order API must avoid blocking threads waiting on RabbitMQ and report the outcome once the reply arrives.

**Requirements:**

1. Create the request exchange, request queue, binding, and an AsyncRabbitTemplate bean with a 3–5 second receiveTimeout.
2. Write **checkStockAsync(sku)** returning **CompletableFuture<String>** without calling get() or join().
3. Write a **@RabbitListener** receiving the SKU and returning a result per the defined contract.
4. Attach a callback logging the result or error, then add a transformation with **thenApply**; test **thenCombine** across two independent calls.
5. Simulate a slow worker reply, a listener throwing an exception, and a wrong binding. Document each error mode and its observed behavior.
6. Add a **business requestId**, test retrying the same requestId, and explain how duplicate side effects are prevented.
7. Explain why **correlationId**, **publisher confirm**, **consumer ACK**, and **CompletableFuture completion** are four distinct concepts.

**Self-check question:** The client sends a request at 10:00:00 and times out at 10:00:05. The worker finishes at 10:00:07 and updates inventory. Should the client immediately resend a "deduct 1 item" request with a new ID?

**Answer:** No, it should not blindly resend. A timeout only tells the client it did not receive a reply in time; it does not prove the worker failed to update state. Use a **stable idempotency key** or query operation status before deciding to retry, avoiding double-deducting inventory.

## 14. Key Takeaways

**AsyncRabbitTemplate** is Spring AMQP's request–reply API for asynchronous callers. After declaring the exchange, queue, binding, and listener, the client calls **convertSendAndReceive(...)** to obtain a **CompletableFuture**, while the worker can return replies directly from a **@RabbitListener** method. The template handles reply correlation; the application remains responsible for **timeouts**, **error semantics**, **idempotency**, **load control**, **observability**, and choosing the right pattern for the business task.
