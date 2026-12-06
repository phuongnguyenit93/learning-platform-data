# Meaning of Caller-Side Send Completion and Business Confirmation Limits

RSocket **Fire-and-Forget (FNF)** is used to send a one-way message when the sender does not need to receive a result from the receiver. In Spring, the caller uses `send()` and receives a `Mono<Void>`. When the `Mono` completes, it only indicates that the message send operation finished successfully on the caller side; it **does not confirm** that the responder received, processed, persisted the data, or completed the business logic.

This is a critical boundary when designing realtime systems. FNF suits information that can tolerate loss or does not need per-send confirmation. For operations such as creating an order, recording a payment, or writing mandatory audit logs, the application needs a more explicit confirmation mechanism.

## 1. How Does Fire-and-Forget Work?

FNF is one of RSocket's four primary interaction models. The requester sends a request with an initial payload using a `REQUEST_FNF` frame. The responder receives the request and terminates the stream on its side after receiving the frame. The requester also terminates the stream immediately after sending. There is no response payload stream for this interaction.

```mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>C: Create request publisher
    C->>S: REQUEST_FNF (single payload)
    par Lifecycle on requester side
        C-->>C: send() Mono completes
    and Lifecycle on responder side
        S->>S: Receive request and invoke handler
        S->>S: Process business logic
        Note over S: Handler Mono<Void> completes on responder side
    end
    Note over C,S: No response payload / business acknowledgment
```

The two completion milestones in the diagram belong to two independent sides:

- `send()` completes on the requester after the message send operation succeeds according to the client API.
- The handler's publisher completes on the responder after the work composed by the handler finishes on the server side.

RSocket does not propagate the handler's completion event back to the requester in an FNF interaction. Therefore, the caller cannot infer the business outcome from `send()` having completed.

## 2. What Does `Mono<Void>` from `send()` Confirm?

Spring provides the `send()` method for Fire-and-Forget. This method returns `Mono<Void>` to represent the result of the send operation. The Spring documentation explicitly states that this Mono only indicates the message was sent successfully, not that the message was processed.

The following states can be distinguished:

| Observation on caller side | Can conclude | Cannot conclude |
|---|---|---|
| Created `Mono<Void>` | Described a send operation in a reactive pipeline | The message was sent; the publisher might not be subscribed yet |
| `send()` completed | The client API reports the send operation succeeded | The server received it or the handler ran |
| `send()` emitted an error | The client observed an error while creating/sending the request or with the connection | Certainty that the server did not receive it or did not produce a side effect |
| No error received from `send()` | The client-side send operation reported no error | Business logic on the server succeeded or committed |

With Reactor, publishers are lazy. If you create a `Mono<Void>` without subscribing to it or composing it into a subscribed pipeline, the send operation will not execute. In a Spring WebFlux application, you should return the `Mono` to the calling layer or compose it with an existing pipeline rather than subscribing arbitrarily inside a service.

Example:

```java
public Mono<Void> publishTyping(TypingEvent event) {
    return requester.route("presence.typing")
        .data(event)
        .send()
        .doOnSuccess(ignored -> log.debug("Typing event sent"))
        .doOnError(error -> log.warn("Could not send typing event", error));
}
```

`doOnSuccess` here should only be interpreted as the client-side send milestone completing. Do not place logs such as `Order saved` or `Payment completed` here, because that asserts a result that FNF does not provide.

## 3. Responder Completion Is Not a Confirmation Sent Back to the Requester

On the server side, a handler typically receives FNF via `@MessageMapping` and returns `Mono<Void>`:

```java
@Controller
public class PresenceController {

    private final PresenceService presenceService;

    public PresenceController(PresenceService presenceService) {
        this.presenceService = presenceService;
    }

    @MessageMapping("presence.typing")
    public Mono<Void> typing(TypingEvent event) {
        return presenceService.updateTypingState(event)
            .doOnError(error -> log.error("Cannot update typing state", error));
    }
}
```

In this example, the publisher returned from `updateTypingState` is composed into the handler. When the publisher completes, the server knows that the work represented by the service has finished on the server side. If the service merely enqueues a task onto an internal queue and returns `Mono.empty()`, the completion milestone only reflects that enqueueing; it does not mean the background task has finished processing.

Even when the handler completes after writing to a database, the FNF requester does not receive that notification. If the caller needs to observe the outcome, the application must design an interaction with a response or a separate confirmation mechanism.

An error in the handler is also not a business response that the requester can rely on. The server must record its own logs, emit metrics, trigger alerts, or route failed messages to an appropriate internal handling flow. Never assume that an asynchronous error in the handler will cause the client-side `send()` to emit an error.

## 4. Why Can a Successful Send Still Go Unprocessed?

FNF is defined as **best effort**. The RSocket protocol documentation states that an FNF request may not be processed, for example when `SETUP` is rejected or the message is malformed. Because there is no application response, the requester has no end-to-end proof to determine whether the responder executed the business logic.

Common scenarios include:

1. **Connection not validly established:** the server rejects `SETUP`, so the request is not processed as a valid RSocket interaction.
2. **Connection drops around send time:** the client may have handed data over to the transport, but the connection drops before the responder finishes processing.
3. **Invalid message:** the route, metadata, or payload cannot be decoded or fails application rules.
4. **Server-side handler or service fails:** the request reached the server, but processing failed.
5. **Task was only queued:** the handler completed after enqueueing, while the downstream worker may fail or be stopped.

TCP provides ordered byte delivery within an active connection, but that does not turn FNF into a business confirmation or durable storage mechanism. When the connection breaks, the sender has no response to distinguish between the server never receiving the message and the server processing it without sending a reply.

## 5. Retries Can Produce Duplicate Messages

When `send()` emits an error, the requester cannot always know whether the message reached the responder. Automatically resending can cause the same event to be processed twice. Conversely, not resending can cause a message to be lost if an error occurred before the responder received it.

Therefore, *at-most-once*, *at-least-once*, or *exactly-once* guarantees cannot be inferred merely from using FNF. The retry policy must be based on business requirements and a deduplication mechanism on the receiving side.

If you choose to retry, design an idempotent handler. A common approach is to attach a unique `eventId` to each event and record a processed marker on the server side:

```java
public Mono<Void> handle(AuditEvent event) {
    return processedEventRepository.existsById(event.eventId())
        .flatMap(alreadyProcessed -> {
            if (alreadyProcessed) {
                return Mono.empty();
            }

            return auditRepository.save(toRecord(event))
                .then(processedEventRepository.markProcessed(event.eventId()));
        });
}
```

This is an illustrative example of preventing duplicate processing; a real implementation must ensure checking and marking are performed atomically, usually with a unique constraint or a transaction. Checking existence first and writing separately can still suffer from a race condition when two copies arrive concurrently.

For critical events, you can use a transactional outbox to write the event in the same transaction as the business data and forward it via a publisher process. If durable storage, retries, dead-lettering, and consumer tracking are needed, a properly configured message broker is usually a better choice than direct FNF.

## 6. When Should Fire-and-Forget Be Used?

FNF is appropriate when losing an individual message does not corrupt core business state and the requester does not need an immediate result.

| Scenario | Suitability | Reason |
|---|---|---|
| User typing events (`typing`) | High | Short-lived state; newer messages quickly supersede older ones |
| Ephemeral presence signals | High if an expiration mechanism exists | Can be refreshed on the next heartbeat |
| Non-critical metrics or telemetry | High | Tolerates losing some samples |
| Regenerable cache invalidation | Depends on design | Needs a refresh or re-check mechanism if a signal is lost |
| Order creation or payment | Low | Requires explicit result confirmation and error handling |
| Mandatory audit or legal notifications | Low | Requires persistence, traceability, and proof of receipt/processing |

Do not decide based solely on whether the data feels "important." Identify the consequences if a message is lost, duplicated, or processed late. If those consequences must be observed and remediated, direct FNF is usually insufficient.

## 7. When Are Request-Response or Other Confirmation Mechanisms Needed?

If the caller needs to know whether the server accepted or completed a business operation, use `request-response` and clearly define the meaning of the response. For example, a response can distinguish `ACCEPTED`, `COMMITTED`, or `REJECTED`. Do not use an ambiguous `OK` value when these states mean different things.

The client sends a command and waits for a receipt:

```java
Mono<CommandReceipt> submit(OrderCommand command) {
    return requester.route("orders.submit")
        .data(command)
        .retrieveMono(CommandReceipt.class);
}
```

The server emits the receipt only after reaching the milestone committed to by the API contract:

```java
@MessageMapping("orders.submit")
public Mono<CommandReceipt> submit(OrderCommand command) {
    return orderService.submitAndCommit(command)
        .map(orderId -> new CommandReceipt(orderId, "COMMITTED"));
}
```

In this example, `COMMITTED` is only accurate if `submitAndCommit` actually completes the transaction before emitting the result. If the server only enqueues the command, the response should explicitly state `ACCEPTED` and return a tracking ID so the client can query the status later.

| Need | Approach |
|---|---|
| Only send a signal, no confirmation needed | Fire-and-Forget |
| Need to know the server processed up to a business milestone | Request-Response with a clearly defined receipt |
| Need continuous updates on processing status | Request-Stream or an event channel with a correlation ID |
| Need durable storage and retries on consumer failure | Message broker, outbox, and broker acknowledgment mechanisms |

## 8. Observing and Operating FNF

Because the requester does not receive a business acknowledgment, the system must observe both sides:

- **Requester side:** count requests created, `send()` completions, send errors, and retries.
- **Responder side:** count requests received, handler successes/failures, processing duration, and messages rejected due to validation.
- **Reconciliation:** attach an `eventId` or correlation ID to compare emitted events against processed events. IDs help with tracing and deduplication; they do not create confirmation by themselves.
- **Alerting:** monitor discrepancies between sent and processed volume, queue backlog, handler error rate, and processing time.

Avoid logging "processed" on the requester side immediately after `send()`. Use distinct states such as `send_completed`, `received`, `processing_succeeded`, and `processing_failed` in the exact component that observes each state.

## 9. Checklist Before Choosing Fire-and-Forget

- [ ] Is losing an individual message acceptable to the business?
- [ ] Does the caller truly not need a response or business acknowledgment?
- [ ] Is the `Mono<Void>` pipeline properly subscribed to or composed?
- [ ] Does the server-side handler perform its work inside the returned publisher?
- [ ] Are logs, metrics, and alerts configured on the responder side?
- [ ] If retrying, is the handler idempotent with duplicate-processing protection?
- [ ] If events require durable storage, have an outbox or message broker been considered?
- [ ] Do log and metric names distinguish send completion from business completion?

FNF enables one-way messaging with low protocol overhead and no waiting for a response. However, `send()` completion is only a caller-side signal. When designing, place confirmation milestones where the outcome is actually known, and choose request-response or durable messaging if the business requires guaranteed receipt, processing, and traceability.

## References

- [RSocket Protocol — Request Fire-and-Forget](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket, Fire-and-Forget and `send()`](https://docs.spring.io/spring-framework/reference/rsocket.html)
