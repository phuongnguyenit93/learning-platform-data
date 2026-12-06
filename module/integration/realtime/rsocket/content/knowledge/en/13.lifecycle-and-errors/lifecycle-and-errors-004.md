# Representative Error Codes: APPLICATION_ERROR, REJECTED, CANCELED, INVALID

RSocket uses the ERROR frame to notify that an interaction cannot continue normally. Each ERROR carries an error code and descriptive information. Error codes help the receiver distinguish causes at the protocol or application level, deciding whether to display an error, log it, retry, or stop processing.

Within the application-level error group, four common codes are APPLICATION_ERROR, REJECTED, CANCELED, and INVALID. All of them can terminate a stream, but their meanings differ: error during business processing, request rejected, request cancelled, and invalid request. Choosing the right code helps clients handle errors consistently and helps operations teams analyze failures accurately.

## 1. Error Codes and Impact Scope

RSocket distinguishes stream-level errors from connection-level errors. A stream error terminates one specific interaction; other streams on the same connection can continue. A connection error makes the communication session unable to continue and affects all streams using that connection.

A stream-level ERROR frame carries the corresponding stream ID. A connection-level ERROR frame uses stream ID 0. The four codes in this lesson belong to the stream-level application error group:

| Error code | Hexadecimal value | General meaning |
| --- | --- | --- |
| APPLICATION_ERROR | <code>0x00000201</code> | Application encountered an error while processing the interaction. |
| REJECTED | <code>0x00000202</code> | Receiver rejected the request. |
| CANCELED | <code>0x00000203</code> | Interaction was cancelled and reported via ERROR. |
| INVALID | <code>0x00000204</code> | Request is invalid. |

These codes are not HTTP status codes. For example, do not mechanically map REJECTED to HTTP 429 or INVALID to HTTP 400 without considering business semantics and system policies.

Other codes belong to connection scope, such as CONNECTION_ERROR and CONNECTION_CLOSE. When receiving a connection error, the client needs to handle the session lifecycle and affected streams; when receiving a stream error, the client typically only needs to handle the corresponding interaction.

## 2. APPLICATION_ERROR — Error During Application Processing

APPLICATION_ERROR indicates an application-layer failure that prevents the current interaction from completing normally. The cause may be a business error, an unexpected exception, a dependency call failure, or a processing failure condition that the application wants to report to the peer.

Examples:

- Data reading service encounters a database error.
- A business calculation step throws an exception.
- A dependent service returns an error and the application has no fallback.
- A realtime data processing task fails after the stream has started.

APPLICATION_ERROR is a general-purpose code. If the application has multiple types of business errors, include a stable domain error code in the error description or error payload according to a dedicated contract. Do not rely on stack traces or internal exception wording, as they can change across deployment versions.

Example of a handler returning an error when the service cannot process:

~~~java
@MessageMapping("reports.generate")
public Mono<Report> generate(ReportRequest request) {
    return reportService.generate(request)
        .doOnError(error ->
            log.error("Cannot generate report {}", request.reportId(), error));
}
~~~

When the returned Publisher terminates with an error, the RSocket framework converts that error into an ERROR frame according to the library and application's error mapping rules. Configure or test the mapping layer if you need to guarantee that a specific domain exception is transmitted as APPLICATION_ERROR. Do not assume every Java exception automatically maps to the same wire code across all framework versions.

On the client, APPLICATION_ERROR usually needs to be classified by cause. Permanent business errors should not be retried; transient dependency errors may be retried if the operation is safe and within the time budget.

## 3. REJECTED — Request Was Rejected

REJECTED indicates that the receiver refuses to accept the request for processing. The rejection can stem from policy, access permissions, resource conditions, or operational constraints.

Examples:

- Server is overloaded and cannot accept new streams.
- Client is not permitted to use the requested feature.
- A tenant has exceeded its allocated resource limit.
- The system rejects a request due to a business policy.

REJECTED does not necessarily mean the payload is malformed. A request can be structurally valid, yet the server rejects it due to insufficient permissions or insufficient resources. This is what differentiates it from INVALID.

When rejecting due to temporary load, the server can provide appropriate retry guidance in the application contract, such as a suggested wait duration. The client should only retry after backoff and when it knows the request may be accepted later. If rejected due to permissions or a fixed policy, repeated retries do not help and can increase load.

Example of checking conditions before opening a stream:

~~~java
@MessageMapping("telemetry.watch")
public Flux<Telemetry> watch(WatchRequest request) {
    if (!capacityManager.canOpenStream(request.deviceId())) {
        return Flux.error(
            new StreamCapacityRejectedException("Insufficient capacity")
        );
    }

    return telemetryService.watch(request.deviceId());
}
~~~

This is an illustrative domain exception. The RSocket integration layer needs to map it to REJECTED if that is the chosen contract. Simply returning a Java exception does not guarantee the protocol code will be REJECTED unless mapping is configured or verified.

Do not expose internal details in rejection messages. For instance, instead of returning node names or cluster state, return a public reason such as <code>RESOURCE_LIMIT</code> or <code>ACCESS_DENIED</code> per the application contract.

## 4. CANCELED — Interaction Was Cancelled

CANCELED indicates that an interaction was cancelled and is reported via an ERROR frame. Distinguish the CANCELED error code from the CANCEL control frame:

| Component | Role |
| --- | --- |
| CANCEL frame | Requester proactively signals it no longer needs an active stream. |
| CANCELED error code | One side terminates the interaction with ERROR to indicate the request was cancelled. |

In the normal case, when a user leaves a screen and the client no longer wants to receive data, the client disposes the subscription. RSocket sends CANCEL for the corresponding stream; the server receives the cancellation and should stop related work. There is no need to send an additional ERROR with CANCELED merely to acknowledge CANCEL.

CANCELED is useful when the application layer needs to express that a request was cancelled by policy, for example a task cancelled due to timeout or stopped by a task management workflow. If the client receives CANCELED, it should stop processing that stream and release resources.

Example of observing cancellation in Reactor:

~~~java
@MessageMapping("jobs.progress")
public Flux<JobProgress> progress(JobRequest request) {
    return jobService.progress(request.jobId())
        .doOnCancel(() ->
            log.info("Client cancelled watching job {}", request.jobId()))
        .doFinally(signal ->
            log.debug("Job stream ended with signal {}", signal));
}
~~~

<code>doOnCancel</code> observes upstream cancellation. <code>doFinally</code> observes termination types such as complete, error, or cancel. When a source holds listeners, broker subscriptions, or background tasks, attach cleanup logic to the Publisher lifecycle so resources are released when cancellation propagates.

Do not automatically retry an interaction just because CANCELED was received. First determine who cancelled it, why it was cancelled, and whether the user or business workflow still wants to proceed.

## 5. INVALID — Request Is Invalid

INVALID indicates that the request is invalid in structure, format, or protocol/application semantics. The server cannot process the request under the current contract.

Examples:

- Payload cannot be decoded according to the negotiated data MIME type.
- Required field is missing or has the wrong data type.
- Parameter value is outside the valid domain.
- Required metadata is missing or malformed.
- Client sends a request form that the endpoint does not support.

Not every business error is INVALID. For example, a well-formed order ID that does not exist can be represented by a domain error such as NOT_FOUND; a payload missing a field or having a malformed ID is a better fit for INVALID.

Example of validating data before calling the service:

~~~java
@MessageMapping("orders.find")
public Mono<OrderView> find(OrderQuery query) {
    if (query == null || query.orderId() == null
            || query.orderId().isBlank()) {
        return Mono.error(
            new InvalidRequestException("orderId is required")
        );
    }

    return orderService.find(query.orderId());
}
~~~

<code>InvalidRequestException</code> is an illustrative domain exception. The integration layer needs to map this input validation error to INVALID according to the application's RSocket contract. With JSON or Protobuf data, decoding failures can occur before the handler method is called; in that case, handle them in the framework's codec or error-mapping layer.

INVALID is usually an error that cannot be fixed by retrying as-is. The client must fix the payload, metadata, or contract version before resending.

## 6. Comparing the Four Error Codes

| Code | Diagnostic question | Common causes | Client-side handling |
| --- | --- | --- | --- |
| APPLICATION_ERROR | What error did the application hit while processing? | Business exception or dependency failure. | Classify cause; only retry transient errors and safe operations. |
| REJECTED | Why did the server refuse the request? | Capacity, access permissions, or policy. | Respect policy; back off if rejection is temporary. |
| CANCELED | Who or what condition cancelled the interaction? | User stopped, timeout, or task cancellation workflow. | Stop stream and release resources; reopen only when newly needed. |
| INVALID | Which part of the request is invalid? | Payload, metadata, or parameter violates the contract. | Fix the request; do not retry as-is. |

A quick mnemonic:

- APPLICATION_ERROR: accepted for processing, then failed.
- REJECTED: refused to accept for processing.
- CANCELED: interaction was cancelled.
- INVALID: request is invalid.

## 7. Distinguishing Stream Errors from Connection Errors

A stream error terminates only the interaction carrying the corresponding stream ID. For example, a client monitors three devices on three request-streams; one stream receiving INVALID due to a bad device ID does not necessarily stop the remaining two streams.

A connection error has a broader scope. When the connection terminates, all active streams on that connection are affected and the client needs to consider reconnecting. CONNECTION_ERROR and CONNECTION_CLOSE belong to the connection-level group; they differ from the four application codes in this lesson.

| Criterion | Stream error | Connection error |
| --- | --- | --- |
| Scope | One interaction | Entire RSocket session/connection |
| Stream ID in ERROR | Non-zero ID | 0 |
| Other streams on connection | Can continue | Affected by connection closure |
| Typical action | Handle request error, optionally open a new stream | Reconnect and recover needed interactions |

Do not reconnect the entire connection just because one stream returns APPLICATION_ERROR, REJECTED, CANCELED, or INVALID. First determine the ERROR scope and session state.

## 8. Building an Error Mapping Policy on the Server

The application should have a layer that classifies domain errors before converting them into protocol errors. This keeps controllers from having to decide RSocket codes in every method and prevents accidentally leaking internal exceptions externally.

Example application-layer mapping table:

| Domain exception | Expected RSocket code | Reason |
| --- | --- | --- |
| <code>InvalidRequestException</code> | INVALID | Input data does not meet the contract. |
| <code>StreamCapacityRejectedException</code> | REJECTED | Server cannot accept more streams yet. |
| <code>JobCanceledException</code> | CANCELED | Task was cancelled by policy. |
| Unexpected processing exception | APPLICATION_ERROR | Application error without a specialized code. |

This is an example policy, not a mandatory mapping across all frameworks. The same exception may need different codes depending on context. For example, an access permission error may be represented by REJECTED; an authentication error at the SETUP step may use a setup-level code instead of a stream-level code.

A classifier should:

1. Identify input errors that can be safely exposed publicly.
2. Distinguish rejections caused by permissions, capacity, and policy.
3. Recognize cancellations so they are not recorded as normal application errors.
4. Convert unclassified errors into APPLICATION_ERROR.
5. Log full details on the server while returning only safe messages to the client.

Do not catch every exception and turn it into REJECTED or INVALID. That loses important information and causes clients to apply the wrong retry policy.

## 9. Handling Errors on the Client with Reactor

On the client side, RSocket errors usually appear as a terminal error on a <code>Mono</code> or <code>Flux</code>. You can use <code>doOnError</code> to observe, <code>onErrorMap</code> to standardize errors, and <code>onErrorResume</code> to select a fallback flow.

Example handling a request-response:

~~~java
Mono<OrderView> result = requester
    .route("orders.find")
    .data(new OrderQuery("ORD-2026-018"))
    .retrieveMono(OrderView.class)
    .doOnError(error ->
        log.warn("Request orders.find failed", error))
    .onErrorResume(this::isKnownMissingOrder, error -> Mono.empty());
~~~

The example above illustrates recovering from a recognized domain error. In real applications, distinguish not-found errors from INVALID or transport errors; do not turn every error into an empty result, as doing so hides protocol and operational errors.

For retries, apply them only to error types that are likely transient and operations that can be safely repeated:

~~~java
Flux<PriceUpdate> prices = requester
    .route("prices.watch")
    .data(new PriceWatchRequest("ACME"))
    .retrieveFlux(PriceUpdate.class)
    .retryWhen(
        Retry.backoff(3, Duration.ofMillis(500))
            .maxBackoff(Duration.ofSeconds(5))
            .filter(this::isTransientFailure)
    );
~~~

The <code>isTransientFailure</code> function should check the exception type or protocol code after library decoding. Do not retry INVALID, user-initiated cancellation, or permanent policy REJECTED. REJECTED due to temporary overload can be retried after backoff if the server permits. APPLICATION_ERROR also needs to be classified by root cause.

When using <code>retryWhen</code> on a request-stream, each retry attempt can create a new subscription. If the source replays data, the client needs a cursor, sequence number, or event ID to handle duplicates. Retry does not automatically restore the exact read position.

## 10. Error Messages and Security

An ERROR frame carries an error code along with a textual description. This message is useful for diagnostics but may be sent to clients outside the system. Therefore:

- Do not send stack traces, SQL queries, or internal file paths.
- Do not include tokens, passwords, personal data, or sensitive information in error messages.
- Use stable domain error codes such as <code>ORDER_NOT_FOUND</code> or <code>RESOURCE_LIMIT</code> in the application contract when needed.
- Log stack traces and correlation IDs on the server; send a safe correlation ID to the client to aid lookup.
- Do not rely on message text to classify errors when stable protocol codes or domain codes can be used.

The protocol code indicates the error category; the message text helps humans understand details. Do not treat message text as an API contract, since wording can change by locale or version.

## 11. Testing Error Codes

Tests should verify both Publisher behavior and the actual error code transmitted over RSocket. Unit tests for services can assert domain exceptions; integration tests need to run a client/server to verify the mapping layer produces the right ERROR code.

With Reactor, you can test error branches using <code>StepVerifier</code>:

~~~java
StepVerifier.create(
        Mono.error(new InvalidRequestException("orderId required")))
    .expectError(InvalidRequestException.class)
    .verify();
~~~

This is only a unit test for the domain exception. To verify the INVALID code on the wire, you need an integration test going through an RSocket responder and inspecting the exception or error code the client receives according to the API of the library version in use.

The test matrix should include:

| Scenario | Expected result |
| --- | --- |
| Handler encounters application error | Stream ends with APPLICATION_ERROR per configured mapping. |
| Server rejects due to capacity | Stream ends with REJECTED; other streams continue operating. |
| Application cancels task | Cancellation propagates to source; if expressed via ERROR, uses CANCELED per contract. |
| Malformed payload | Request is rejected with INVALID. |
| One stream errors on shared connection | Unrelated streams keep operating if connection is healthy. |
| Connection-level failure | Session closes and client runs reconnect procedure. |
| Client actively disposes subscription | Server observes cancellation; no ERROR CANCELED required for acknowledgment. |

Additionally, verify that the client does not retry infinitely on INVALID or permanent REJECTED, error messages contain no sensitive data, and logs include a correlation ID for tracing.

## 12. Common Mistakes

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Client retries continuously on bad payload | INVALID was misclassified as transient. | Fix the request and exclude INVALID from the retry policy. |
| Server gets more overloaded after rejecting | Client retries REJECTED immediately. | Use backoff, jitter, and an attempt limit. |
| One stream error triggers full client reconnect | Failure to distinguish stream-level and connection-level ERROR. | Check stream ID and error code before closing the session. |
| Client does not stop when user leaves screen | Subscription not disposed or source does not receive cancellation. | Manage Disposable per stream and wire cancellation to the source. |
| Every error appears as APPLICATION_ERROR | Mapping layer collapses all exceptions into one code. | Classify INVALID, REJECTED, CANCELED, and application errors separately. |
| Error message leaks internal info | Returning raw exception message or stack trace. | Standardize public messages and keep details in server logs. |

## 13. Key Takeaways

- APPLICATION_ERROR indicates an error during application-layer processing.
- REJECTED indicates the receiver refused the request even though the request may be structurally valid.
- CANCELED is the error code expressing a cancelled interaction; the CANCEL frame is the control signal for a requester to cancel a stream.
- INVALID indicates the request is invalid in structure, format, or contract semantics.
- The four codes above belong to stream errors; distinguish them from CONNECTION_ERROR and CONNECTION_CLOSE.
- Only retry errors that are likely transient and operations that are safe; do not retry INVALID as-is or user-initiated cancellation.
- Error mapping must be consistent, outbound messages must be safe, and integration tests must verify the actual codes on the wire.
