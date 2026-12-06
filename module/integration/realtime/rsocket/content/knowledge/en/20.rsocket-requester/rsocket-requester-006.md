# Sending Fire-and-Forget with `send` and Understanding Completion Signals

In Spring RSocket, `RSocketRequester` provides the `send()` method to perform **fire-and-forget** interactions. The caller sends a request to the responder without requiring a response payload. The API returns `Mono<Void>` to track the send operation on the requester side: the publisher completes when the send operation finishes according to the runtime, or emits an error if the send operation cannot be carried out.

The key point to understand clearly is that the completion signal of `send()` is not a business acknowledgement from the server. Fire-and-forget has no response in the RSocket protocol, so the client cannot rely on `Mono<Void>` to conclude that the server wrote data, finished processing the event, or committed a transaction. If processing confirmation is required, choose request-response or build an explicit acknowledgement mechanism.

## 1. What Is Fire-and-Forget?

Fire-and-forget is a one-way interaction: the requester sends a payload, and the responder receives and processes it without returning a response payload. In the RSocket protocol, the requester initiates the interaction with a `REQUEST_FNF` frame.

```text
Requester (Client)                    Responder (Server)
       |                                      |
       | REQUEST_FNF                          |
       | data + metadata                      |
       |------------------------------------->|
       |                                      | business processing
       |                                      |
       |          no response payload         |
       |                                      |
```

There is no response `PAYLOAD` frame to confirm that the handler has finished. When the server finishes processing, the protocol does not send a success result back to the client in this interaction.

Fire-and-forget is suitable for notifications where the caller does not need an immediate result—such as sending telemetry, recording an audit event without synchronous confirmation, emitting a cache refresh signal, or issuing a best-effort command. For operations requiring confirmation, transactional integrity, or a result shown to a user, request-response is usually more appropriate.

## 2. Sending Fire-and-Forget with `RSocketRequester.send()`

An `RSocketRequester` request is typically built through `route(...)`, `data(...)`, and a terminal operation. For fire-and-forget, the terminal operation is `send()`:

```java
Mono<Void> sendAuditEvent(AuditEvent event) {
    return requester
        .route("audit.record")
        .data(event)
        .send();
}
```

Meaning of each step:

1. `route("audit.record")` selects the route the responder uses to locate the handler.
2. `data(event)` provides the business object for Spring to serialize into the data payload.
3. `send()` selects the fire-and-forget interaction model and returns `Mono<Void>`.

`send()` takes no response type because the interaction has no response payload. Unlike `retrieveMono(Receipt.class)`, it does not ask the server to return a `Receipt` or any other object.

If additional metadata is needed, attach it before calling `send()`:

```java
Mono<Void> publishAudit(AuditEvent event, String traceId) {
    return requester
        .route("audit.record")
        .metadata(traceId, MimeType.valueOf("text/plain"))
        .data(event)
        .send();
}
```

Metadata requires a matching MIME type and decoder on the receiving side. Do not put secret tokens or sensitive data in the route; use appropriate authentication/metadata mechanisms and protect the transport when needed.

## 3. Why Does `send()` Return `Mono<Void>`?

`Mono<Void>` represents an asynchronous operation that emits no data value. The publisher can:

- **Complete:** the send operation on the requester side finished per the API/runtime contract.
- **Error:** the send operation could not complete, e.g., the connection is closed, payload serialization failed, or writing data to the transport failed.
- **Not yet terminal:** the operation is still waiting to be processed or waiting for suitable send conditions.

Because the type is `Void`, there is no `onNext` carrying a response. On success, the subscriber receives `onComplete` without receiving a result object.

```java
requester.route("audit.record")
    .data(event)
    .send()
    .doOnSuccess(ignored -> log.debug("FNF send completed"))
    .doOnError(error -> log.warn("FNF send failed", error));
```

With `Mono<Void>`, the `doOnSuccess` callback may be invoked with `null` when the publisher completes normally. To observe all terminal signals, `doFinally` is also useful:

```java
return requester.route("audit.record")
    .data(event)
    .send()
    .doFinally(signal -> log.debug("FNF finished: {}", signal));
```

`doFinally` receives `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. `CANCEL` is not success; it indicates that the subscriber cancelled the subscription before the publisher finished.

## 4. Client Completion Is Not Server Acknowledgement

This is the most important point when designing fire-and-forget.

The `Mono<Void>` from `send()` indicates the outcome of the send operation on the requester side per the runtime. It does not perform a round-trip to ask whether the server has finished business processing. Because there is no response payload, the client cannot reliably distinguish cases such as:

- The server received and finished processing the event.
- The server received the request and the handler is still processing.
- The server received the request and then encountered an error in business logic.
- The connection was interrupted at a moment leaving the client unsure whether the request reached the server.

Therefore, do not name logs or metrics `serverProcessedSuccessfully` solely based on `send().doOnSuccess(...)`. More accurate names are `sendCompleted` or `outboundSendCompleted`.

```text
Client                                      Server
  |                                           |
  | REQUEST_FNF ----------------------------->|
  |                                           | start handler
  | Mono<Void> completes on client            | continue processing
  |                                           |
  |                                           | handler may complete
  |                                           | or emit an error
  |                                           |
  |       no acknowledgement response         |
```

If the business requirement calls for confirmation that the server processed the request, use one of these approaches:

1. Switch to request-response so the server returns a receipt or processing status.
2. Send fire-and-forget with a correlation ID, then receive the outcome via a separate stream/event.
3. Use a message broker with acknowledgements/durable delivery if storage and delivery guarantees exceed the fire-and-forget contract.

## 5. Subscribing Activates the Pipeline

Reactor publishers are typically lazy. Creating `Mono<Void>` does not mean the request has been sent. Subscription activates execution:

```java
Mono<Void> pending = requester
    .route("audit.record")
    .data(event)
    .send();

// No subscription yet: the send operation has not been triggered.

return pending; // Caller or framework subscribes at the appropriate boundary.
```

If a service method returns `Mono<Void>` to a WebFlux controller or another reactive pipeline, the framework/caller subscribes when handling the outer request. If writing a standalone task with no reactive caller, the application must create a managed subscription:

```java
Disposable sendTask = requester
    .route("audit.record")
    .data(event)
    .send()
    .subscribe(
        ignored -> { },
        error -> log.error("Cannot send audit event", error),
        () -> log.debug("Audit send completed")
    );
```

The `subscribe(onNext, onError, onComplete)` overload is shown here to illustrate where errors and completion are handled. Since the publisher is `Mono<Void>`, `onNext` emits no values; the important parts are error and completion. If a subscription may live long, manage the `Disposable` according to the task lifecycle.

Do not call `subscribe()` inside a service and discard the returned publisher. Doing so detaches errors and cancellation from the caller, making shutdown coordination and testing difficult.

## 6. Server-Side Handler for Fire-and-Forget

On a Spring RSocket server, a handler can receive a payload and return `Mono<Void>`:

```java
@Controller
public class AuditController {

    private final AuditService auditService;

    public AuditController(AuditService auditService) {
        this.auditService = auditService;
    }

    @MessageMapping("audit.record")
    public Mono<Void> record(@Payload AuditEvent event) {
        return auditService.record(event);
    }
}
```

Spring binds the handler to the interaction model chosen by the requester. With fire-and-forget, the handler's publisher is subscribed to and tracked by the framework on the server side; no response payload is sent back to the requester.

If the service completes, the handler completes. If the service emits an error, the error stays on the server side and must be recorded/handled on the server. Because the interaction has no response, the client will not receive that business exception through `send()`.

Example of adding error handling on the server:

```java
@MessageMapping("telemetry.ingest")
public Mono<Void> ingest(@Payload Telemetry telemetry) {
    return telemetryService.store(telemetry)
        .doOnError(error -> log.error(
            "Telemetry processing failed: device={}",
            telemetry.deviceId(), error));
}
```

Do not swallow errors with `onErrorComplete()` just to keep the handler from reporting errors. If business processing fails, the server still needs metrics, logs with a correlation ID, or an appropriate internal retry mechanism.

## 7. Composing `send()` into Reactive Pipelines

`send()` can be composed with other publishers using Reactor operators. For example, sending an event after a business step completes:

```java
Mono<Void> createOrder(CreateOrder command) {
    return orderService.create(command)
        .flatMap(order -> requester
            .route("orders.created")
            .data(new OrderCreated(order.id(), order.createdAt()))
            .send());
}
```

In this example, `flatMap` waits for `orderService.create(...)` to emit an order before initiating the send operation. The final `Mono<Void>` completes after the send publisher completes; it does not confirm that the remote consumer has processed the event.

If multiple events need to be sent from a `Flux` source, `concatMap` can preserve send order per element:

```java
Mono<Void> publishAll(Flux<AuditEvent> events) {
    return events
        .concatMap(event -> requester
            .route("audit.record")
            .data(event)
            .send())
        .then();
}
```

`concatMap` executes each inner publisher sequentially, moving to the next item only after the previous `send()` completes. If `flatMap` is used, multiple send operations may execute concurrently; completion order may differ from input order.

For high-rate event sources, consider backpressure, concurrency limits, and buffers. Do not build an unbounded queue of `Mono<Void>` in memory when the server or connection cannot keep up.

## 8. Handling Send Errors and Retries

Errors from `send()` can occur when the request cannot be sent, such as a closed requester, transport failure, or unserializable data. You can translate errors into application domain errors:

```java
Mono<Void> publish(AuditEvent event) {
    return requester
        .route("audit.record")
        .data(event)
        .send()
        .onErrorMap(error -> new AuditPublishException(
            "Unable to send audit event", error));
}
```

You can retry with backoff when business policy permits:

```java
Mono<Void> publishWithRetry(AuditEvent event) {
    return requester
        .route("audit.record")
        .data(event)
        .send()
        .retryWhen(Retry.backoff(3, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2)));
}
```

However, retrying fire-and-forget can send the same event multiple times. If the previous send reached the server but the client lost connection before observing completion, a retry can produce duplicates. For events requiring exactly-once processing from a business perspective, include an event ID/idempotency key in the payload and let the server deduplicate.

Example DTO with an event ID:

```java
public record AuditEvent(
    UUID eventId,
    String actor,
    String action,
    Instant occurredAt
) {}
```

The server can store `eventId` with a unique constraint or use a time-bounded deduplication store. Fire-and-forget itself does not provide exactly-once processing.

## 9. Timeout and Cancellation

A timeout can be set on the send operation:

```java
Mono<Void> sendWithTimeout(AuditEvent event) {
    return requester
        .route("audit.record")
        .data(event)
        .send()
        .timeout(Duration.ofSeconds(1));
}
```

If a timeout occurs, the operator emits a timeout error and cancels the upstream subscription. This stops waiting on the publisher on the client side, and the runtime may stop an unfinished operation if still possible. However, a timeout does not prove the server has not received the request or started processing it.

Similarly, the caller can cancel the subscription when it no longer needs to wait for the send operation. Cancellation is not a guaranteed business-level abort message sent to the server. If the server has already received `REQUEST_FNF`, the handler may still continue running.

For important tasks, define explicit deadlines and business states instead of inferring them from client-side timeouts/cancellations.

## 10. Distinguishing Send Complete, Handler Complete, and Business Acknowledgement

These three concepts sit at different boundaries:

| Signal | Where Observed? | Does It Prove Server Finished Business Processing? |
|---|---|---|
| `send()` complete | Requester/client | No. Only indicates the send publisher finished per the runtime. |
| Handler `Mono<Void>` complete | Responder/server | Indicates the handler publisher finished; this signal is not sent back to the requester in FNF. |
| Business acknowledgement | A separate application-designed interaction/response/event | Possibly, if the contract clearly defines confirmation conditions and commit timing. |

If the requirement is "the server successfully persisted the audit event", an acknowledgement sent after persistence completes is required, such as:

```java
Mono<AuditReceipt> receipt = requester
    .route("audit.record-and-confirm")
    .data(event)
    .retrieveMono(AuditReceipt.class);
```

Then the server returns `AuditReceipt` after writing succeeds. The client can distinguish success, error, and timeout per the response contract. This is request-response, no longer fire-and-forget.

## 11. Comparing `send()` with `retrieveMono()` and `retrieveFlux()`

The terminal operations of `RSocketRequester` represent different interaction models:

| Terminal Operation | Interaction | Returned Publisher | Has Response Payload? |
|---|---|---|---:|
| `send()` | Fire-and-forget | `Mono<Void>` | No |
| `retrieveMono(Type.class)` | Request-response | `Mono<T>` | At most one |
| `retrieveFlux(Type.class)` | Request-stream | `Flux<T>` | Many |
| `retrieveFlux(Type.class)` with input publisher per channel API | Request-channel | `Flux<T>` | Many, bidirectional |

Do not choose `send()` simply for shorter code. Choose it when the caller genuinely does not need a response payload and accepts having no remote processing confirmation.

## 12. Sending Metadata and Correlation IDs

A fire-and-forget request can still carry routing metadata and custom metadata. A correlation ID is useful for linking client logs with server logs even without a response:

```java
Mono<Void> publish(AuditEvent event, UUID correlationId) {
    return requester
        .route("audit.record")
        .metadata(correlationId.toString(), MimeType.valueOf("text/plain"))
        .data(event)
        .send()
        .doOnError(error -> log.warn(
            "Audit send failed, correlationId={}", correlationId, error));
}
```

The server needs a matching metadata extractor configured to read that metadata, or the correlation ID can be placed inside the payload if it is part of the business contract. Do not log authentication tokens or full sensitive metadata.

## 13. Common Mistakes

| Mistake | Why Is It Wrong? | How to Fix |
|---|---|---|
| Treating `send()` complete as server finished processing | FNF has no response payload/acknowledgement. | Use request-response or a separate acknowledgement if confirmation is required. |
| Creating `Mono<Void>` without subscribing or returning to the framework | Publisher is lazy, so sending never runs. | Return the publisher to the reactive caller or subscribe managed at the task boundary. |
| Using `send()` for operations needing a result | Caller receives no receipt or business status. | Use `retrieveMono(...)`. |
| Swallowing all errors with `onErrorComplete()` | Loses trace of send errors and system errors. | Log/metric, map errors, or retry per policy. |
| Retrying without an event ID | Events may be processed multiple times. | Use an idempotency key and server-side deduplication. |
| Calling `subscribe()` in a service and dropping the subscription | Errors/cancellation detach from caller, complicating shutdown. | Compose `Mono<Void>` and return it to the caller. |
| Using timeout as proof the request never reached the server | Server may have already received or be processing it. | Reconcile via event ID or business state. |
| Assuming client cancel guarantees server handler cancellation | FNF has no response channel to confirm business abort. | Design a separate command/cancel if server-side work must be stopped. |
| Sending an event stream with unbounded concurrency | Can create many pending sends and grow memory. | Use `concatMap`, bound concurrency, and use bounded buffers. |

## 14. Testing Fire-and-Forget

Tests need to verify two sides: the client emits the right interaction and the server receives/executes the handler. Checking only that `Mono<Void>` completes is insufficient to assert that business processing occurred.

Cases to include:

1. Client sends request via the right route and server handler is invoked.
2. Data payload is deserialized into the right DTO.
3. Metadata/correlation ID is extracted if used by the application.
4. `send()` completes when the send operation finishes on the client.
5. Connection or serialization errors propagate as `onError`.
6. Server handler emits an error; verify the error is observed on the server since FNF does not return business errors to the client.
7. Retrying sends the same event ID; server deduplicates and avoids repeating side effects.
8. Client-side cancellation/timeout is not misinterpreted as server-side processing rollback.

Example of testing the client-side publisher:

```java
StepVerifier.create(
        requester.route("audit.record")
            .data(event)
            .send())
    .verifyComplete();
```

To verify that the server processed the event, use a test probe, test repository, or latch in the server-side test fixture. Do not infer that the handler ran solely from the client's `verifyComplete()`.

## Conclusion

`RSocketRequester.send()` performs fire-and-forget: it sends a payload over a route and returns `Mono<Void>`. The publisher only emits completion or error signals, with no response payload. `send()` requires a subscription to run; completion represents that the send operation finished per the client-side runtime, not confirmation that the server processed the business logic. On the server side, the handler can return `Mono<Void>` and must log/handle errors itself because they are not sent back to the requester in FNF. Use fire-and-forget for notifications that need no result, manage retries with event IDs/idempotency, and switch to request-response when an explicit acknowledgement is needed.