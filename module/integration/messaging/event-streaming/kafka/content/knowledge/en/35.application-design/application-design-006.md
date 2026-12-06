# Request-Reply over Kafka and When to Choose HTTP or RPC

Kafka is primarily used for asynchronous event streaming, but it can also implement the request-reply pattern: an application sends a request to a topic, a processing service consumes it, and then sends the result to a reply topic. The requester uses a correlation ID to match each reply back to its original call.

This pattern is useful when requests need to traverse a Kafka pipeline, require durable persistence, load buffering, or temporal decoupling between caller and processor. However, request-reply over Kafka adds latency and operational complexity around timeouts, correlation, reply routing, retries, and late replies. For interactive calls needing immediate answers, HTTP or RPC is usually simpler and more appropriate.

This lesson explains how to design request-reply, implement it with the Kafka Java client and Spring Kafka, handle failure scenarios, and decide among Kafka, HTTP, and RPC.

## 1. How Does Request-Reply over Kafka Work?

A request-reply flow typically has three components:

- **Requester:** builds a request, sends a record to the request topic, and awaits the result.
- **Responder:** a consumer in a consumer group that reads requests, executes business logic, and emits results.
- **Reply channel:** a topic used to transport responses back to the requester.

The requester assigns a unique correlation ID to each request. That ID travels with the request and is copied verbatim onto the response by the responder. When the response arrives, the requester looks up the correlation ID in its map of pending calls and completes the matching call.

```mermaid
sequenceDiagram
    participant A as Requester
    participant RQ as Kafka request topic
    participant S as Responder service
    participant RP as Kafka reply topic

    A->>A: Generate correlation ID
    A->>RQ: Send request + reply topic + correlation ID
    S->>RQ: poll() request
    S->>S: Execute business logic
    S->>RP: Send response + correlation ID
    A->>RP: Consumer receives response
    A->>A: Look up correlation ID and complete Future
```

Kafka does not match requests and responses automatically. The application or framework must manage correlation IDs and response routing.

## 2. Anatomy of a Request-Reply Message

A request should carry everything the responder needs to process and reply:

| Component | Purpose |
|---|---|
| Request ID | Stable business request identifier supporting idempotency |
| Correlation ID | Matches the response with the awaiting call |
| Reply topic | Tells the responder where to send the reply |
| Reply partition (if used) | Routes the reply to the exact requester instance |
| Key | Selects the request partition and preserves key-based ordering |
| Payload | Command or query content |
| Deadline/expiry | Indicates until when the request remains meaningful |
| Schema version | Enables compatible payload interpretation across both sides |

`correlationId` and `reply-topic` can live in Kafka record headers; `requestId` and business fields usually sit in the payload. Because headers are byte arrays, both sides must agree on encoding and header names.

Example request payload:

```json
{
  "requestId": "cmd-8a12",
  "orderId": "order-1001",
  "operation": "CHECK_STATUS",
  "deadline": "2026-11-20T15:30:00Z"
}
```

Illustrative headers:

```text
correlation-id: 4c2e8f8b-...
reply-topic: orders.reply.instance-17
```

Never use `correlationId` as an authentication mechanism. It is purely a message-matching identifier; permission to send requests and read replies must be enforced via authentication and ACLs.

## 3. Choosing a Reply Topic Topology

How replies are routed is a critical design choice. If multiple requester instances read one reply topic using the same consumer group, each record is delivered to only one member of that group. A response may arrive at a different instance from the one that sent the request, whereas the pending `Future` map lives in the original requester's memory.

Three common patterns address this.

### 3.1. Dedicated Reply Topic per Requester Instance

Each requester instance owns a dedicated or preconfigured reply topic. Requests carry that topic name in a header; responders publish replies to that topic.

Advantages:

- Simple routing; replies reach the exact requester instance.
- Correlation ID maps can stay in instance memory.
- Requesters do not waste work reading and filtering each other's responses.

Disadvantages:

- Many instances create many topics.
- Topic lifecycle, ACLs, retention, and partition counts must be managed.
- Creating dynamic topics per request incurs heavy metadata overhead; scope topics per instance or instance group, never per request.

This approach is straightforward for examples and systems with a modest number of requester instances.

### 3.2. Shared Reply Topic with One Partition per Requester

One reply topic has multiple partitions. Each requester instance is assigned a stable partition; requests carry the reply partition, and responders write responses directly to that partition.

This saves topics, but requires clear ownership design:

- Prevent two requester instances from consuming the same reply partition simultaneously.
- Manage assignment and rebalancing when instances start, stop, or get replaced.
- Requesters must recover pending requests after a restart if they intend to keep waiting.
- Responders must validate that the requested target partition belongs to an allowed reply channel.

With standard consumer groups, a rebalance can shift partitions to another instance, leaving the old instance's in-memory `Future` map behind. You therefore need durable pending-request storage or explicit partition ownership/recovery design.

### 3.3. Shared Reply Topic Where Each Requester Group Reads All Responses

Each requester instance uses its own consumer group on the same reply topic. Every group receives every response and filters by correlation ID in memory. This guarantees the originating requester sees its reply, at the cost of every instance reading every response.

This option works at low traffic or with small instance counts. As volume grows, redundant reading and filtering scale linearly with instance count. Do not confuse this with a single shared consumer group, where each response reaches only one member.

## 4. Execution Flow and Required Guarantees

A request-reply workflow should execute in this order:

1. The requester generates a unique correlation ID.
2. The requester registers a `Future` in the pending map before sending the request.
3. The requester sends the request along with the correlation ID and reply route.
4. The responder receives the request, checks schema and deadline, and runs business logic.
5. The responder sends the response carrying the same correlation ID.
6. The reply consumer receives the response, looks up the pending map, and completes the `Future`.
7. The requester cleans up pending state upon completion, error, or timeout.

Registering the pending entry before sending is essential: if a reply arrives rapidly before the `Future` is registered, the requester will miss the pending entry and drop the response.

A request can be processed multiple times due to retries, consumer restarts, or failed offset commits. The responder should use `requestId` as an idempotency key to avoid executing business work repeatedly. `correlationId` matches replies; `requestId` identifies the same business operation across deliveries.

## 5. Requester Example with the Kafka Java Client

The example below shows a requester instance with its own reply topic and a reply consumer running continuously on a separate thread. Kafka client lifecycle, error handling, and shutdown belong in long-lived managed services—never create a new consumer per request.

### 5.1. Tracking Pending Requests

```java
private final ConcurrentMap<String, CompletableFuture<String>> pending =
        new ConcurrentHashMap<>();

private final KafkaProducer<String, String> producer;
private final String requestTopic = "orders.commands";
private final String replyTopic = "orders.reply.instance-17";

public CompletableFuture<String> request(String payload) {
    String correlationId = UUID.randomUUID().toString();

    CompletableFuture<String> response = new CompletableFuture<>();
    pending.put(correlationId, response);

    ProducerRecord<String, String> record =
            new ProducerRecord<>(requestTopic, correlationId, payload);

    record.headers().add(
            "correlation-id",
            correlationId.getBytes(StandardCharsets.UTF_8)
    );
    record.headers().add(
            "reply-topic",
            replyTopic.getBytes(StandardCharsets.UTF_8)
    );

    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            CompletableFuture<String> waiting =
                    pending.remove(correlationId);
            if (waiting != null) {
                waiting.completeExceptionally(exception);
            }
        }
    });

    response.orTimeout(5, TimeUnit.SECONDS)
            .whenComplete((value, exception) ->
                    pending.remove(correlationId));

    return response;
}
```

Key details:

- The pending map is updated before calling `send()`.
- `correlationId` is placed in a header and also used as the key in this example.
- If sending the request fails, the `Future` completes exceptionally.
- `orTimeout()` bounds the wait duration and its callback removes the map entry.
- The reply consumer must run independently, polling the reply topic continuously to complete `Future`s.

This snippet requires Java 9+ because `CompletableFuture.orTimeout()` was added in Java 9. On Java 8, use a managed timeout scheduler instead.

### 5.2. Receiving Replies and Completing the Future

The requester's reply consumer reads its dedicated topic and resolves correlation IDs:

```java
private void handleReply(ConsumerRecord<String, String> record) {
    Header header = record.headers().lastHeader("correlation-id");

    if (header == null) {
        throw new IllegalArgumentException(
                "Reply is missing correlation-id"
        );
    }

    String correlationId =
            new String(header.value(), StandardCharsets.UTF_8);

    CompletableFuture<String> waiting = pending.remove(correlationId);

    if (waiting == null) {
        // Request already timed out, completed, or belongs to another instance.
        log.info("Late or unmatched reply: {}", correlationId);
        return;
    }

    waiting.complete(record.value());
}
```

Start the reply consumer when the requester service boots and close it cleanly on shutdown. If a response arrives after timeout, its pending entry has already been removed; record metrics or log the late reply rather than retaining entries indefinitely.

If a reply lacks a correlation ID, do not silently skip it and leave the record to be redelivered endlessly. In production, route invalid records to a DLT or apply an audited skip policy, then commit the offset per your error-handling policy.

Never block the reply polling thread by waiting on a `Future` inside the listener. Blocking that thread stops it from polling subsequent responses needed to complete other `Future`s.

## 6. Responder Example Handling Requests and Sending Replies

Responders join a consumer group on the request topic. Multiple instances share request partitions. Each request carries a reply topic and correlation ID; the responder copies the correlation ID onto the reply.

```java
while (running) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> request : records) {
        Header correlationHeader =
                request.headers().lastHeader("correlation-id");
        Header replyHeader =
                request.headers().lastHeader("reply-topic");

        if (correlationHeader == null || replyHeader == null) {
            throw new IllegalArgumentException(
                    "Request is missing correlation-id or reply-topic"
            );
        }

        String correlationId = new String(
                correlationHeader.value(),
                StandardCharsets.UTF_8
        );
        String replyTopic = new String(
                replyHeader.value(),
                StandardCharsets.UTF_8
        );

        String result = orderService.handle(request.value());

        ProducerRecord<String, String> reply =
                new ProducerRecord<>(replyTopic, request.key(), result);

        reply.headers().add(
                "correlation-id",
                correlationId.getBytes(StandardCharsets.UTF_8)
        );

        producer.send(reply).get();

        TopicPartition partition = new TopicPartition(
                request.topic(),
                request.partition()
        );
        consumer.commitSync(Map.of(
                partition,
                new OffsetAndMetadata(request.offset() + 1)
        ));
    }
}
```

This sequential example shows sending the reply before committing the request offset. Auto-commit must be disabled because the code calls `commitSync()` explicitly. If a request lacks headers, the sample throws to avoid silently skipping records; in production, catch invalid messages, write them to a DLT successfully before committing their offsets, or apply bounded retries. Continuing without committing causes endless redelivery of the poison record. Also add reply-topic allowlist validation, exception handling, retries, timeouts, and clean shutdown logic.

Sending the response before committing the request prevents committing a request without replying. However, if the reply writes successfully and committing the request offset fails, Kafka can redeliver the request and cause the responder to emit a duplicate reply. Therefore:

- `requestId` must remain stable so the responder recognizes already-processed requests.
- Replies may be redelivered; requesters must handle already-completed correlation IDs or duplicate replies.
- Business side effects must be idempotent.
- Never treat a successful reply send as proof the requester received it.

Configure reply producers with `acks=all` and idempotence enabled for safer producer-level retries. An idempotent producer does not prevent the responder from reprocessing a request after an offset redelivery; `requestId` and business idempotency remain necessary.

For pure consume-process-produce workflows within the same Kafka cluster, Kafka transactions can combine writing replies and committing request offsets atomically. This provides atomicity across Kafka outputs and input offsets, though it does not cover external databases or external systems.

## 7. Correlation ID, Request ID, and Idempotency

These three concepts serve distinct purposes:

| Value | Scope | Purpose |
|---|---|---|
| Correlation ID | One request-reply invocation | Matches the response to the waiting call |
| Request ID / command ID | One business operation | Recognizes the same request across retries or redeliveries |
| Idempotency key | Business effect at the target system | Prevents applying side effects multiple times |

For example, a requester sends an order-creation command with `requestId = create-order-1001` and `correlationId = call-abc`. After timing out, the requester retries with the same `requestId` but a new `correlationId = call-def`. The responder recognizes the existing business command, returns the stored result, and attaches the new `correlationId` to the reply.

Using `correlationId` as `requestId` and generating a new ID on each retry prevents the responder from recognizing duplicate executions—risking double orders or double charges.

## 8. Timeouts, Retries, and Late Responses

A requester timeout only stops the requester from waiting past its deadline. It does not remove the request from Kafka or halt a responder already processing it.

For example, a requester waits 3 seconds while the responder takes 8 seconds. At 3 seconds, the `Future` times out; the responder still finishes and sends a reply at 8 seconds. That response is a late reply.

Define explicit policies for every case:

| Scenario | Recommended Behavior |
|---|---|
| Request failed to send | Return send error and allow policy-driven retry |
| Request sent, no reply yet | Caller times out; processing state may be unknown |
| Reply arrives after timeout | Record late reply, audit, or discard per policy |
| Request resent | Use stable `requestId` to prevent duplicate execution |
| Responder exceeds deadline | Reject or return expired status if business rules allow |
| Reply sent, request offset uncommitted | Reply may repeat; enforce idempotency and duplicate handling |

Retries must use backoff and attempt limits. Unbounded retries amplify load precisely when the responder is degraded, lengthening request queues and worsening outages.

If an in-flight task must be cancelled, design an explicit cancellation command or checkable business status. A requester timeout is not a cancellation protocol.

## 9. Ordering, Partitions, and Backpressure

Kafka guarantees ordering only within one partition. If requests for the same business entity must run in sequence, use a stable key like `orderId` to route them to the same partition.

Replies, however, can arrive in completion order. If a responder processes requests concurrently, a later request can finish before an earlier one. `correlationId` matches each reply correctly, though it does not enforce business order. When ordering is required, serialize processing by key or enforce sequence/version checks at the target system.

Requesters must also cap pending requests. If requests arrive faster than responders finish, the pending map and reply topic can grow without bound. Include:

- A cap on pending `Future`s.
- Admission control or a semaphore to reject or wait at capacity.
- Timeouts and cleanup for every request.
- Metrics for pending count, oldest pending request age, and timeout rate.
- Limits on payload size and processing time.
- Error handling and dead-letter routing for invalid requests.

## 10. Spring Kafka Integration

Spring Kafka provides request-reply support via `ReplyingKafkaTemplate`. The template sends requests, tracks correlation IDs, and returns a `Future` for the result. On the listener side, `@KafkaListener` combined with `@SendTo` emits responses.

Conceptual configuration pattern:

```java
@KafkaListener(topics = "orders.commands", groupId = "orders-service")
@SendTo
public OrderStatus handle(OrderCommand command) {
    return orderService.getStatus(command.orderId());
}
```

On the requester side, `ReplyingKafkaTemplate` is configured with a producer factory and a reply listener container. When sending a request, the application sets the reply topic and waits on the result via correlation IDs managed or configured by the template.

Things to verify for your Spring Kafka version:

- The reply listener container subscribes to or is assigned the correct reply topic and partitions.
- Requests include the expected reply destination headers.
- `correlationId` is propagated intact on responses.
- With multiple requester instances, replies route back to the originating instance.
- Template reply timeouts align with business SLAs.
- When sharing a reply topic, partition assignment and ownership rules are clearly understood.

Never assume adding `@SendTo` alone gives a complete production request-reply setup. Configure the reply container and reply routing per your Spring Kafka version's documentation.

## 11. Security and Reply Channel Governance

Because the `reply-topic` header arrives inside a request, do not trust it blindly. Allowing arbitrary reply topics lets senders trick responders into writing to unintended topics.

Safeguards to apply:

- Enforce an allowlist of allowed reply topics or topic namespaces.
- Restrict each requester to read only its own reply topic.
- Grant responders write access only to authorized reply topics.
- Authenticate requesters and authorize writes to the request topic.
- Validate payloads, schema versions, and record sizes.
- Never store secrets, tokens, or sensitive data in correlation IDs or unprotected headers.
- Set retention limits and quotas on reply topics.
- Monitor invalid requests, rejected reply routes, and late replies.

If reply topics are created per instance, clean up retired instance topics—taking care not to delete a topic while requests are still pending or under investigation.

## 12. When to Choose Kafka, HTTP, or RPC?

Do not pick Kafka just because Kafka already exists in the stack. Start from communication patterns and response-time expectations.

| Criterion | Kafka Request-Reply | HTTP REST | RPC / gRPC |
|---|---|---|---|
| Communication model | Asynchronous over topics; requester can await a `Future` | Direct request/response | Direct remote procedure call |
| Latency | Higher due to brokers, polling, and consumer scheduling | Low for short requests | Low; well suited for service-to-service calls |
| Load buffering | Topics persist requests and absorb bursts | Requires separate queues or mechanisms | Typically needs service-side queuing/backpressure |
| Temporal decoupling | High; requests wait safely if responder pauses | Caller usually expects server online now | Caller usually expects server online now |
| Replay/audit | Re-readable by offset within retention | Not built in like a Kafka log | Not built in like a Kafka log |
| Fan-out | Multiple consumer groups can read the same topic | Requires calling multiple endpoints or emitting events | Requires calling multiple services or emitting events |
| Timeout/cancellation | Must design semantics explicitly | Built-in protocol/client timeouts and cancellation | Native deadlines, cancellation, and streaming |
| Data contract | Record schemas and versioning | JSON/OpenAPI widely used | Protobuf/IDL commonly used |
| Operations | Manage topics, partitions, offsets, correlation, and reply routing | Manage endpoints, auth, gateways, and retries | Manage service discovery, deadlines, and compatibility |

### 12.1. Choose HTTP REST When

- Users or frontends need immediate results to render.
- Requests are short lookups, such as order status or profile details.
- Callers rely on HTTP status codes, caching, API gateways, browser support, or public APIs.
- Requests do not need durable log replay.
- Server unavailability can return an immediate error to the caller.

Example: a web page checking order status should call an HTTP API. The backend reads its database or queries internal services and responds immediately.

### 12.2. Choose RPC/gRPC When

- Service-to-service calls need low-latency synchronous execution.
- Both sides share strict typed contracts and benefit from generated stubs.
- Deadlines, cancellation, streaming, or compact structured serialization are required.
- The caller needs the result right away to continue a processing chain.

Example: a pricing calculation service calling a tax or discount service inside a checkout request. gRPC fits well when both sides are controlled internally and RPC infrastructure exists.

### 12.3. Choose Kafka Request-Reply When

- Requests can wait longer and do not need synchronous answers inside a user interaction.
- Requests must be persisted durably and buffered during responder overload or downtime.
- The work already lives inside an event-driven workflow and results belong on Kafka.
- Requester and responder lifetimes must be decoupled.
- The team can manage correlation IDs, timeouts, retries, idempotency, and late replies.

Example: submitting transaction reconciliation requests to a batch processor. The requester receives a correlation ID and checks results later rather than holding an HTTP connection open for minutes.

## 13. Combining HTTP and Kafka in One System

A common architecture uses HTTP at the system edge and Kafka for asynchronous backend work:

```mermaid
flowchart LR
    U["Web / Mobile"] -->|"POST /orders"| API["Order API"]
    API -->|"Validate + persist"| DB[("Database")]
    API -->|"202 Accepted + requestId"| U
    API -->|"Publish command/event"| K["Kafka"]
    K --> S["Order processor"]
    S --> DB
    S --> K2["Kafka result topic"]
    K2 --> N["Notification / status updater"]
    U -->|"GET /orders/{id}"| API
```

For example, the API accepts an order command, saves initial state, publishes to Kafka, and returns `202 Accepted` with a `requestId`. The client polls HTTP later to inspect status, while Kafka delivers work to consumers and absorbs traffic spikes.

This avoids keeping HTTP connections open during long consumer work. When database updates and event publishing must remain consistent, use a transactional outbox rather than performing two uncoordinated writes.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Missing correlation ID | Cannot match responses to requests | Generate unique ID and echo it on replies |
| Sharing one reply topic and one consumer group across all requesters | Replies route to instances lacking the pending `Future` | Use per-instance reply topics, explicit partition ownership, or broadcast groups with trade-offs |
| Registering pending entry after `send()` | Fast replies arrive before the `Future` exists | Register pending entry before `send()` |
| No timeout or cleanup on pending map | Memory leaks when replies never arrive | Enforce timeouts, cleanup, and in-flight caps |
| Generating a new `requestId` on retries | Responders execute business logic twice | Keep `requestId` stable across retries |
| Committing request before sending reply | Replies lost if publishing fails | Reply before committing or use Kafka transactions |
| Assuming timeout cancels the request | Responder still finishes and creates side effects | Design explicit deadlines or cancel commands |
| Allowing arbitrary reply topics | Risk of writing to unauthorized topics | Enforce allowlists and ACLs |
| Processing concurrently while assuming ordered replies | Results finish out of request order | Correlate by ID and enforce ordering by key/version |
| Using Kafka for brief interactive queries | Unnecessary complexity and latency | Prefer HTTP or RPC |

## 15. Request-Reply Design Checklist

Before going to production, confirm:

- [ ] Request and reply topics have clear names, retention, partitions, and ACLs.
- [ ] Every request carries a unique correlation ID.
- [ ] `requestId` remains stable across retries to support idempotency.
- [ ] Reply destinations are validated against an allowlist.
- [ ] Multiple requester instances reliably receive their own responses.
- [ ] Pending requests have timeouts and cleanup.
- [ ] Late replies and unmatched replies have metrics and logs.
- [ ] Responders implement retries, DLT routing, and error policies.
- [ ] Request offsets commit only after replies are written, or via an appropriate transaction.
- [ ] External side effects have idempotency or outbox/inbox protection.
- [ ] In-flight requests are bounded with backpressure.
- [ ] End-to-end latency, timeout rates, and pending counts are monitored.
- [ ] HTTP/RPC alternatives are evaluated for synchronous interactive needs.

## 16. Key Takeaways

- Request-reply over Kafka is an asynchronous pattern: the requester sends a request, the responder processes it, and returns a reply carrying the correlation ID.
- Kafka does not correlate requests and responses automatically; the application or Spring Kafka manages correlation and reply routing.
- Shared reply topics need partition/consumer ownership strategies; a single shared consumer group can deliver replies to the wrong requester instance.
- Timeouts stop the requester from waiting; they do not cancel the request or responder side effects.
- Retries require stable `requestId`s and idempotency to avoid repeated business execution.
- Kafka fits workflows tolerant of waiting that need buffering, durable request logs, or temporal decoupling.
- HTTP REST fits interactive APIs and short queries; RPC/gRPC fits low-latency service-to-service calls with deadlines.
- Combining HTTP at the edge with Kafka internally delivers fast user responses alongside asynchronous processing.

Choose protocols based on response-time targets, decoupling requirements, durability needs, and error handling. Request-reply over Kafka pays off when asynchronous queueing is part of the requirement; for simple synchronous calls, HTTP or RPC is far easier to operate.
