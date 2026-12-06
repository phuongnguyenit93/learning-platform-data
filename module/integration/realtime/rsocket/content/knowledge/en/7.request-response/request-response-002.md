# Sequence of REQUEST_RESPONSE, PAYLOAD, COMPLETE, and ERROR

RSocket uses the **request-response** interaction when the caller sends one request and expects at most one response. On the wire, the caller opens the interaction with a `REQUEST_RESPONSE` frame. If processing succeeds, the receiver returns a `PAYLOAD` frame; the `COMPLETE` flag in this frame marks that the interaction has ended. If processing fails, the receiver sends an `ERROR` frame on the same stream ID.

In Java's reactive model, request-response is typically represented by `Mono<T>`: a publisher that can emit at most one value and complete, complete without a value, or terminate with an error. Understanding how those signals map to frames helps in reading logs, handling timeouts, and designing RSocket APIs accurately.

## 1. Four concepts in the request-response lifecycle

| Name | Role | Typical direction |
|---|---|---|
| `REQUEST_RESPONSE` | Frame that opens the interaction, carrying the request payload with data and optional metadata. | Requester → Responder |
| `PAYLOAD` | Frame carrying the response payload. For request-response, the response has at most one payload. | Responder → Requester |
| `COMPLETE` | Flag inside the `PAYLOAD` frame indicating the stream has completed. This is not a standalone frame type. | Accompanies `PAYLOAD` |
| `ERROR` | Terminal frame signaling a stream error, containing an error code and error message. | Responder → Requester |

`REQUEST_RESPONSE` and `PAYLOAD` are two different frame types. The initial request is not a `PAYLOAD` response. After receiving the request, the responder executes business logic and sends a `PAYLOAD` to return the result. If an error occurs, the responder sends `ERROR` instead of a successful response.

`COMPLETE` is often mentioned alongside `PAYLOAD` because it is a control flag in the header of the `PAYLOAD` frame. There is no separate frame type named `COMPLETE` in the request-response sequence.

## 2. Success sequence: REQUEST_RESPONSE → PAYLOAD + COMPLETE

Suppose the client requests the latest quote for symbol `ACME`:

```text
Requester (Client)                       Responder (Server)
       |                                         |
       | REQUEST_RESPONSE, streamId=1           |
       | data={"symbol":"ACME"}                |
       |---------------------------------------->|
       |                                         |
       |                          process request|
       |                                         |
       | PAYLOAD, streamId=1                     |
       | flags: NEXT=1, COMPLETE=1               |
       | data={"symbol":"ACME","price":42.5}  |
       |<----------------------------------------|
       |                                         |
       | stream ends                             |
```

The steps unfold as follows:

1. The requester creates a new interaction and assigns a stream ID according to the connection's rules. If the requester is the connection initiator, IDs usually belong to the odd sequence; if the server proactively opens an interaction, IDs belong to the even sequence.
2. The requester sends `REQUEST_RESPONSE` along with the request payload. The payload may contain data and metadata, such as route metadata for Spring to route to a handler.
3. The responder receives the frame, decodes the payload, and invokes the business logic.
4. Once a result is ready, the responder sends a `PAYLOAD` frame with the `NEXT` and `COMPLETE` flags enabled. `NEXT` indicates the frame carries an element; `COMPLETE` indicates there are no more elements in this interaction.
5. The requester receives the payload, emits the value to the subscriber, and terminates the `Mono` with a completion signal.

The response uses the **same stream ID** as the `REQUEST_RESPONSE` frame. The responder does not allocate a new stream ID for the response, because the response is the remainder of the interaction already opened by the requester.

Because request-response has at most one response, it does not need a `REQUEST_N` frame to request additional elements like request-stream does. The demand for one response is already inherent in the `REQUEST_RESPONSE` interaction type itself.

## 3. PAYLOAD and the NEXT, COMPLETE flags

A `PAYLOAD` frame can carry data, metadata, or both. The flags in the header indicate whether the frame carries a new element or ends the stream:

| NEXT | COMPLETE | Meaning |
|---:|---:|---|
| `1` | `1` | There is a new payload and the stream ends after this payload. This is the common successful response form for request-response. |
| `1` | `0` | There is a new payload, but the stream continues. This state is common in request-stream or request-channel, not a normal request-response reply. |
| `0` | `1` | The stream completes without emitting a new payload. Can be used to represent an empty result. |
| `0` | `0` | Neither a new element nor a completion signal; not a useful terminal frame for a request-response reply. |

For request-response, the requester expects at most one element. If the responder has a result, `PAYLOAD` typically carries both `NEXT` and `COMPLETE`. If the responder-side publisher completes without emitting a value, the protocol layer can signal completion without `NEXT`; the requester then receives an empty `Mono`.

In Reactor, these three states correspond to three different outcomes:

```java
// One value then complete.
Mono<Quote> found = Mono.just(new Quote("ACME", 42.5));

// No value, but completes normally.
Mono<Quote> missing = Mono.empty();

// Terminates with an error.
Mono<Quote> failed = Mono.error(new QuoteServiceException("Price unavailable"));
```

`Mono.empty()` does not mean an error. If the business logic needs to distinguish "not found" from "request failed", explicitly decide whether to return an empty result, a response DTO with a business status, or a protocol error.

## 4. Error sequence: REQUEST_RESPONSE → ERROR

If the responder cannot process the request, it can terminate the stream with an `ERROR` frame:

```text
Requester (Client)                       Responder (Server)
       |                                         |
       | REQUEST_RESPONSE, streamId=3           |
       | data={"symbol":"UNKNOWN"}             |
       |---------------------------------------->|
       |                                         |
       |                          process request|
       |                          error detected |
       |                                         |
       | ERROR, streamId=3                       |
       | code=APPLICATION_ERROR                  |
       | message="Unknown symbol"               |
       |<----------------------------------------|
       |                                         |
       | stream terminates with onError          |
```

The `ERROR` frame carries an error code and a descriptive message. For an error on a specific request-response, `ERROR` uses the stream ID of the request that caused the error. When the requester receives this frame, the `Mono` terminates with `onError`; no successful `PAYLOAD` response follows on the same stream.

Some common error codes in RSocket:

| Error code | General meaning |
|---|---|
| `APPLICATION_ERROR` | The application or handler encountered an error while processing the interaction. |
| `REJECTED` | The request was rejected by the peer, e.g., due to policy or admission limits. |
| `CANCELED` | The interaction was cancelled. |
| `INVALID` | The frame or interaction content is invalid. |
| `CONNECTION_ERROR` | An error at the connection scope. |
| `CONNECTION_CLOSE` | The connection is being closed. |

You must read both the frame type and the stream ID to determine the error scope. An `ERROR` with a non-zero stream ID usually applies to that corresponding stream; an `ERROR` with stream ID `0` reports a connection-level error and may affect multiple interactions running on that connection.

## 5. Distinguishing protocol errors from business errors in the response

Not every unexpected business outcome needs to become an `ERROR` frame. For example, "no quote available for this symbol" can be a valid query outcome. The application can choose one of two approaches:

**Approach 1: Return a response describing the business outcome**

```java
public record QuoteResult(
    boolean found,
    Quote quote,
    String reason
) {}

Mono<QuoteResult> result = Mono.just(
    new QuoteResult(false, null, "UNKNOWN_SYMBOL"));
```

The requester receives a normal response; the stream completes successfully. The caller reads `found` or `reason` to decide the next business step.

**Approach 2: Terminate the interaction with an error**

```java
Mono<Quote> result = Mono.error(
    new QuoteNotFoundException("Unknown symbol"));
```

The error propagates through the reactive chain. With Spring RSocket, an error escaping the handler can be mapped by the framework into an `ERROR` frame so the peer receives the interaction error.

Choose a business response when it is an expected outcome that the client should handle as part of the normal flow. Use an error when the request cannot be processed according to the agreed contract, such as invalid input data, unauthorized access, or a failing dependency. The API contract should be consistent so the client does not have to guess whether a state might appear as both a successful response and a protocol error.

## 6. Implementing request-response with Spring RSocket

On the server side, a handler typically returns `Mono<T>`. Spring connects this publisher to the incoming RSocket interaction and manages subscribing according to the request lifecycle:

```java
@Controller
public class QuoteController {

    private final QuoteService quoteService;

    public QuoteController(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @MessageMapping("quotes.latest")
    public Mono<Quote> latest(QuoteRequest request) {
        return quoteService.findLatest(request.symbol());
    }
}
```

If `quoteService.findLatest(...)` emits a `Quote`, Spring sends the response payload and completes the interaction. If the publisher is empty, the interaction completes without an element. If the publisher emits an error, the framework handles the error using its RSocket mechanism and sends an error signal back to the requester.

On the client side, `RSocketRequester` builds the request-response publisher:

```java
public Mono<Quote> findLatest(String symbol) {
    return requester
        .route("quotes.latest")
        .data(new QuoteRequest(symbol))
        .retrieveMono(Quote.class);
}
```

`retrieveMono(Quote.class)` represents a response of at most one `Quote` object. When the publisher is subscribed to, the requester executes the interaction and receives a response or an error. If a service method returns a `Mono` to a controller or reactive caller, let the framework/caller manage the subscription; avoid calling `subscribe()` manually inside the service because doing so can detach errors and cancellation from the outer request's lifecycle.

### Client-side error handling

The client can translate protocol errors into application domain errors or apply a fallback:

```java
Mono<Quote> quote = requester
    .route("quotes.latest")
    .data(new QuoteRequest("ACME"))
    .retrieveMono(Quote.class)
    .onErrorMap(error -> new RemoteQuoteException(
        "Cannot retrieve quote", error));
```

If a fallback is needed, handle only errors from which the application can recover:

```java
Mono<Quote> quote = requester
    .route("quotes.latest")
    .data(new QuoteRequest("ACME"))
    .retrieveMono(Quote.class)
    .onErrorResume(TimeoutException.class, error -> quoteCache.find("ACME"));
```

Do not turn all errors into `Mono.empty()` by default. That approach loses the distinction between "no data", "peer rejected the request", "broken connection", and "server encountered an error".

## 7. Cancelling request-response and timeouts

The requester may no longer need the result before the responder replies, for example when a user leaves a screen or the request exceeds the wait timeout. When the subscription is cancelled, RSocket can send a `CANCEL` frame on the active interaction's stream ID to tell the peer to stop work if possible.

```java
Mono<Quote> quote = requester
    .route("quotes.latest")
    .data(new QuoteRequest("ACME"))
    .retrieveMono(Quote.class)
    .timeout(Duration.ofSeconds(2));
```

If a timeout occurs before a response arrives, the `timeout` operator emits a timeout error on the client side and cancels the upstream subscription. The cancellation signal can be propagated to RSocket to stop the interaction. However, if the server has already finished processing or the response is already in flight, cancellation may arrive too late; the application should not assume that a client-side timeout means the server-side business logic definitely did not run.

This is especially important for requests with side effects, such as creating an order or recording a transaction. If the client retries after a timeout, the server may have already processed the first request while the response was lost. Consider using an idempotency key or unique request ID at the business layer to avoid executing side effects twice.

## 8. Frame ordering and stream IDs when reading logs

The stream ID is assigned by the endpoint that opens the interaction. The response and error for that interaction reuse the initial ID:

```text
Client                                  Server
  |                                       |
  | REQUEST_RESPONSE (streamId=1) ------->|
  |                                       |
  |<------- PAYLOAD (streamId=1) ---------|  NEXT + COMPLETE
  |                                       |
```

If the server proactively opens a request-response toward the client, the server assigns an ID from the server's sequence (usually even numbers). The client returns `PAYLOAD` or `ERROR` on that exact ID. Parity indicates which side initiated the stream, not which side sent the response frame.

When inspecting logs, check in the following order:

1. Find the `REQUEST_RESPONSE` frame and note the stream ID.
2. Identify the endpoint that sent the request and the input payload.
3. Find the terminal frame with the same stream ID: `PAYLOAD` with `COMPLETE`, or `ERROR`.
4. If it is `PAYLOAD`, check the `NEXT` flag to see whether the response carries a value or just completes empty.
5. If it is `ERROR`, read the error code and message; check whether the ID is `0` or the stream's ID to determine scope.
6. If there is no terminal frame, check timeouts, cancellation, transport errors, and connection state.

Log example:

```text
C -> S  REQUEST_RESPONSE  stream=1  route=quotes.latest
S -> C  PAYLOAD           stream=1  NEXT=true COMPLETE=true

C -> S  REQUEST_RESPONSE  stream=3  route=quotes.latest
S -> C  ERROR             stream=3  code=APPLICATION_ERROR

C -> S  REQUEST_RESPONSE  stream=5  route=quotes.latest
C -> S  CANCEL            stream=5
```

In this example, stream `1` completes successfully; stream `3` terminates with an error; stream `5` is cancelled by the requester before receiving a result. Each interaction has its own stream ID and does not share the ID of another interaction.

## 9. Testing results and errors

At the application layer, `StepVerifier` helps verify the three main outcomes of `Mono`: emitting a value and completing, completing empty, and terminating with an error.

```java
StepVerifier.create(quoteService.findLatest("ACME"))
    .expectNextMatches(quote -> quote.symbol().equals("ACME"))
    .verifyComplete();
```

Testing the empty case:

```java
StepVerifier.create(quoteService.findLatest("MISSING"))
    .verifyComplete();
```

Testing an error:

```java
StepVerifier.create(quoteService.findLatest("INVALID"))
    .expectError(QuoteServiceException.class)
    .verify();
```

These tests verify the reactive semantics of the service. To test the mapping to RSocket frames, client-server integration tests are needed: send a request through a real requester, verify the response DTO, verify errors received on the client, and test cancellation/timeout when business logic takes time. Frame logs or packet captures can provide additional evidence of `REQUEST_RESPONSE`, `PAYLOAD`, the `COMPLETE` flag, and `ERROR`.

## 10. Common mistakes

| Misconception or bad practice | Consequence | How to handle it |
|---|---|---|
| Thinking `COMPLETE` is a standalone frame type. | Misreading frame sequences and logs. | Treat `COMPLETE` as a flag inside the `PAYLOAD` frame. |
| Assuming the response uses a new stream ID. | Cannot correlate responses with the original request. | Use the same stream ID for `REQUEST_RESPONSE`, `PAYLOAD`, and `ERROR` of an interaction. |
| Thinking request-response needs `REQUEST_N`. | Confusing it with the backpressure mechanism of request-stream/request-channel. | Request-response inherently has at most one response, so there is no need to request more elements. |
| Treating `Mono.empty()` as an error. | Client mishandles the no-result case. | Distinguish empty completion from `onError`; define the API contract for the not-found case. |
| Turning every exception into a successful response. | Client cannot distinguish processing errors from normal business outcomes. | Explicitly choose between a response DTO or a protocol error per the contract. |
| Calling `subscribe()` inside a handler/service. | The subscription is detached from the caller's request, error, and cancellation lifecycle. | Return `Mono` to Spring or compose tasks using reactive operators. |
| Retrying requests with side effects without idempotency. | An operation may be executed multiple times after a timeout or lost response. | Use an idempotency key and design operations to be safely retryable. |
| Treating timeout as proof the server did not process the request. | The client may retry while the first request was already executed. | Treat timeout as an uncertain state; reconcile using a request ID or idempotency key. |

## Conclusion

In RSocket request-response, `REQUEST_RESPONSE` opens an interaction and carries the request payload. On success, the responder returns a `PAYLOAD` on the same stream ID; the `NEXT` flag indicates a response value is present and `COMPLETE` marks the end. On failure, the responder sends `ERROR` on that stream so the requester receives `onError`. In Spring RSocket, `Mono` is the natural representation for the three outcomes: having one value, completing empty, or failing with an error. Understanding the differences between payload, completion, error, and cancellation helps design API contracts, handle timeouts, and diagnose bidirectional interactions reliably.
