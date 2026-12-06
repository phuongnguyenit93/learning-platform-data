# Distinguishing Application, Reactor, RSocket, and Transport Errors

An RSocket request can fail across multiple layers. Identical client symptoms such as `onError`, timeout, or connection closed can originate in business logic, the Reactor pipeline, an RSocket error frame, or TCP/WebSocket/TLS. Looking solely at the outermost exception and retrying risks hiding root causes, repeating side effects, or turning a localized issue into a system-wide outage.

Identify **which layer failed, what scope it affected, and when it occurred**. Four groups must be distinguished:

1. **Application errors**: validation, authorization, business state, databases, or downstream dependencies.
2. **Reactor errors**: terminal signals, timeouts/cancellations, backpressure, schedulers, operators, or reactive pipeline defects.
3. **RSocket errors**: SETUP, protocol frames, route interactions, stream rejections, connection-level errors, or session lifecycles.
4. **Transport errors**: DNS, TCP connect/reset, WebSocket handshakes, TLS, proxies, and networks.

These layers can chain together. For instance, a database timeout is an application-layer dependency error; the handler emits an exception; Reactor turns it into `onError`; RSocket sends `APPLICATION_ERROR`; the client receives a remote error. Separate the original cause from how the error propagated across layers.

## 1. End-to-End Path of a Request

For RSocket running over TCP or WebSocket, a request passes through layers in sequence:

```text
Client application
      │ creates Mono/Flux and subscribes
      ▼
Client-side Reactor pipeline
      │ builds request payload / metadata
      ▼
RSocket requester and protocol session
      │ frame over transport
      ▼
TCP or WebSocket (+ TLS / proxy / network)
      │ frame arrives at peer
      ▼
RSocket responder and route dispatch
      │ decodes payload / metadata
      ▼
Spring @MessageMapping or RSocket handler
      │ calls service / database / dependency
      ▼
Server-side Reactor pipeline
      │ response or error signal
      ▼
RSocket ERROR / PAYLOAD / CANCEL / COMPLETE frame
      │ transport returns frame
      ▼
Client-side Reactor pipeline and application
```

Not every request passes through Spring. Applications may use RSocket Java directly, dispatch handlers manually, or integrate another framework. Yet the protocol and transport boundaries still apply.

A fast way to narrow scope is asking three questions:

- **Did the connection open and SETUP succeed?** If not, do not investigate routes or business logic yet.
- **Did one request/stream fail or did every stream on the connection fail?** One stream points to request-level failure; many streams dropping together point to connection/session/transport failure.
- **Did the server enter the handler?** If not, check SETUP, route, codec, metadata, security, and transport; if it did, check the handler, Reactor pipeline, and dependencies.

## 2. Classification by Layer

| Layer | Typical signs | Typical scope | First place to investigate |
|---|---|---|---|
| Application | `ValidationException`, domain exceptions, database errors, HTTP/dependency statuses | One request or one business operation | Service, repository, validation, security, and business logs |
| Reactor | `TimeoutException`, `OverflowException`, scheduler rejection, cancel, `onErrorDropped` | Subscription/pipeline; can impact many requests if sharing a scheduler | Operator chain, timeouts, demand, schedulers, and subscription lifecycle |
| RSocket | SETUP rejected, remote `APPLICATION_ERROR`, `REJECTED`, `INVALID`, connection error | One stream or whole session depending on frame/code | RSocket frame/error code, stream ID, setup, and session lifecycle |
| Transport | DNS, connect refused/timeout, TLS handshake, WebSocket HTTP status, socket reset | Usually connection or handshake; can affect every stream on the connection | DNS, port, TLS, proxy, Netty, and network |

Classify by **root cause**, not merely by exception class name. A `TimeoutException` could be produced by Reactor `timeout()`, a client request timeout, or a downstream dependency. Locate which operator or component raised the timeout.

## 3. Application Errors: Request Reached Handler Yet Business Logic Failed

Application errors occur after the request has been decoded and dispatched to handler code, or during business authentication/authorization. Common examples:

- Structurally valid payload violates business rules.
- Resource does not exist or state forbids transition.
- Caller lacks permission for the operation.
- Database rejects the transaction, violates a constraint, or drops connection.
- Payment, inventory, or identity service returns an error.
- Response serialization/encoding fails after the handler builds output.

Example of a service emitting an intentional domain error:

```java
@Controller
class InventoryController {

    private final InventoryService inventoryService;

    InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @MessageMapping("inventory.reserve")
    Mono<ReservationView> reserve(@Payload ReserveCommand command) {
        return inventoryService.reserve(command);
    }
}
```

If `reserve(...)` emits `InsufficientStockException`, that is a business error. It does not imply TCP broke, Reactor malfunctioned, or the RSocket session closed. Typically only that request/stream fails; other requests on the same session continue working.

### Validation vs. Resource Not Found

Distinguish invalid input from business state:

| Error | Examples | Handling |
|---|---|---|
| Validation | Negative quantity, blank order code | Return actionable input error; never auto-retry |
| Not found | Product or order does not exist | Return not-found result per contract; do not retry same input |
| Conflict | Order already completed, version mismatch | Client reads latest state or resolves conflict |
| Authorization | Caller lacks permission | Check principal/metadata and policy; do not retry |
| Dependency unavailable | Database or downstream temporarily unreachable | May retry with caps if operation is safe |
| Internal defect | Null dereference, broken invariant | Fix code and preserve traces; never retry blindly |

### Exception as Payload vs. Remote Error

An application can catch exceptions and return an error DTO such as `CommandResult(status="REJECTED")`. In that design, the protocol treats it as a **normal response payload**; the client must inspect the `status` field to understand the business outcome. If the exception escapes the handler and the framework maps it to a remote application error, the client receives an error signal instead of a DTO.

Either contract can be valid, yet pick explicitly. Never alternate between returning a `REJECTED` payload and throwing an exception for the same failure without documenting it. Especially avoid turning every exception into an HTTP-like payload where clients mistakenly assume requests succeeded.

## 4. Reactor Errors: Pipeline Emits Terminal Signals or Misbehaves

Reactor defines three core Publisher signals: `onNext`, `onError`, and `onComplete`. `onError` is a terminal signal: after emitting an error, that subscription emits no further normal items. `cancel` is a downstream action asking to stop a subscription; it is not an exception and does not equate to a business error.

Common failures:

| Symptom | Possible cause | Investigation |
|---|---|---|
| `TimeoutException` | `timeout` operator, request timeout, or dependency timeout | Identify which layer set the timeout and when the timer started |
| `OverflowException` | Producer emits faster than demand or buffer fills | Inspect backpressure, prefetch, and buffer/drop strategy |
| `RejectedExecutionException` | Scheduler/executor shut down or out of capacity | Inspect scheduler lifecycle and queue/thread pool |
| `IllegalStateException` on `block()` | Blocking on a non-blocking thread/event loop | Find `block`, `blockFirst`, `blockLast`, JDBC, or blocking I/O |
| `onErrorDropped` | Error arrives after downstream cancelled/terminated or without subscriber | Inspect races between cancel and async callbacks, cleanup, and hooks |
| Stream stops without error | `cancel`, `take`, timeout, dispose, or normal completion | Trace terminal signals and cancelling operators |
| Data never arrives | Publisher unsubscribed, no demand issued, or upstream emits nothing | Check subscription, `request(n)`, and data source |

### Timeouts Do Not Explain Causes by Themselves

Example:

```java
Mono<OrderView> result = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class)
    .timeout(Duration.ofSeconds(2))
    .checkpoint("orders.find.client-timeout");
```

If this operator emits a timeout, the client waited over two seconds on that subscription. It does not prove the server never received the request. The server may already have committed the business operation while the response arrived late or was lost. For write commands, query status via operation/idempotency keys before re-sending.

Set separate timeouts per boundary when needed: connect/SETUP, request-response, dependency call, and overall workflow. Use distinct metric/log names so you know which timeout fired.

### Blocking on the Event Loop

Never call synchronous JDBC, `Thread.sleep`, `block()`, or blocking I/O directly inside reactive handlers running on the event loop. One blocking call can pin a thread serving many connections, spiking latency across unrelated requests and causing cascading timeouts.

If reactive drivers are unavailable, isolate blocking calls onto an appropriate scheduler:

```java
Mono<Customer> customer = Mono.fromCallable(
        () -> blockingCustomerRepository.findById(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

This is isolation; it does not turn a blocking repository into non-blocking I/O. Cap concurrency, timeouts, and dependency capacity so bounded elastic is not flooded.

### Backpressure and Overflow

`Flux` can emit more items than consumers can process. RSocket supports demand-based flow control for streams and channels, yet applications can still create unbounded buffers or use operators that bypass backpressure. Audit `onBackpressureBuffer`, `publishOn` prefetch, queue sizes, and downstream speed. When using drop/latest, verify business rules allow losing or coalescing data.

## 5. RSocket Errors: Distinguish SETUP, Request Errors, and Connection Errors

The RSocket protocol defines frames and error codes distinguishing session-setup errors, per-stream errors, and connection errors. Not every remote error means the connection closed.

### SETUP Errors

SETUP runs when a peer opens an RSocket connection. If SETUP is rejected, the client has no usable session; route handlers are never invoked. Causes include:

- Unsupported protocol version or SETUP settings.
- Invalid or unsupported data MIME type or metadata MIME type.
- Rejected authentication or connection-level metadata.
- Server refusing connections under current policy.
- Resume requested while server lacks support or does not recognize the session.

Connection setup/resume error codes include `INVALID_SETUP`, `UNSUPPORTED_SETUP`, `REJECTED_SETUP`, and `REJECTED_RESUME` depending on the case. Read the error code and responder logs; never change `@MessageMapping` routes while SETUP has not succeeded.

### Per-Request / Per-Stream Errors

Common stream-level error codes:

| RSocket error code | General meaning | Interpretation |
|---|---|---|
| `APPLICATION_ERROR` | Handler or application reported an error on the stream | Find exception/domain error on responder; session usually stays usable |
| `REJECTED` | Peer rejected the stream/request | Check admission, concurrency, lease, or overload policy |
| `CANCELED` | Stream cancelled per protocol semantics | Check which side cancelled and lifecycle reason |
| `INVALID` | Invalid request/frame | Check protocol, stream state, payload/metadata, and library versions |

Exact exception names and rendering depend on RSocket Java and Spring versions. When diagnosing, preserve the protocol error code when exposed by the library; do not log only `RuntimeException` or wrapped messages.

### Connection-Level Errors

`CONNECTION_ERROR` is a connection/session-scoped error. It can fail multiple streams on the same connection simultaneously. If many in-flight requests fail at the same instant, check connection errors, server shutdowns, transport resets, and proxies before debugging individual routes.

A closed connection may be a graceful close, active server close, protocol error, or lost transport. Distinguish `CONNECTION_CLOSE` (protocol-level connection closure) from `CONNECTION_ERROR` (connection failure), stream `ERROR` frames, and local runtime socket exceptions. If a socket resets abruptly, the peer may never get a chance to send a close or error frame.

## 6. Request-Level Errors Differ from Connection-Level Errors

Blast radius is a major diagnostic signal:

| Observation | Higher likelihood | Evidence to collect |
|---|---|---|
| One request-response fails, next request succeeds | Application error or stream-level RSocket error | Route, stream ID, remote error code, handler exception |
| One request-stream ends with error while session lives | Stream data source/handler failure | `onError`, stream lifecycle, source publisher |
| Fire-and-forget returns no response and client misses server failure | FNF semantics | Server logs/metrics or switch contract to request-response ACK |
| All streams fail simultaneously | Connection/session/transport | Internal connection ID in logs, close reason, Netty exception |
| No requests run because SETUP fails | Connection setup/auth/protocol | SETUP error code and server setup logs |
| Only one instance/region fails | Endpoint, certificate, proxy, or instance-specific defect | Instance, DNS result, TLS chain, and deploy version |

RSocket multiplexes many streams over one connection. Counting failed requests without tracking connection lifecycles misses single connection drops that fail hundreds of streams at once.

## 7. Error Semantics by Interaction Model

| Interaction | Where errors are observable | Key reminder |
|---|---|---|
| Request-response | Client receives response or error for that stream | Remote application error does not close the session by default |
| Fire-and-forget | Requester receives no business response | Handler errors must be observed on responder; `send()` is not a processing ACK |
| Request-stream | Client receives payload sequence then complete/error/cancel | One stream error can terminate just that stream |
| Request-channel | Both sides send payloads on the same stream; error/cancel affects the channel | Track both input and output, half-close, and cancelling side |

For fire-and-forget, if the client must know the server persisted or finished processing, use request-response ACKs or another durable confirmation mechanism. Never mistake completion of the outbound send publisher for business success.

For request-channel, if the client cancels the output subscription, the upstream input may also cancel depending on how the application wired both directions. Verify cancellation propagation and resource cleanup on both sides.

## 8. Transport Errors: TCP, WebSocket, TLS, and Proxies

Transport errors happen before RSocket exchanges frames normally or terminate an active session.

| Failure | Common symptoms | Investigation |
|---|---|---|
| DNS | `UnknownHostException`, hostname fails to resolve | Resolver, DNS records, service discovery |
| TCP connect | `Connection refused`, `ConnectTimeoutException` | Port/listener, firewall, route, service targetPort |
| TCP reset/close | `Connection reset`, `PrematureCloseException`, EOF | Server restart, proxy timeout, network reset |
| WebSocket handshake | HTTP `404`, `401`, `403`, `502`, handshake exception | Mapping path, auth filter, Origin, Upgrade headers, and upstream |
| TLS | `SSLHandshakeException`, PKIX, SAN mismatch, `NotSslRecordException` | CA, chain, hostname, SNI, expiry, TLS/plaintext mismatch |
| Proxy/load balancer | Connects then closes after idle timeout, or fails only on public endpoint | Idle timeout, keepalive, sticky/session routing, and upstream health |

An open TCP port proves only the TCP handshake. A WebSocket `101` proves only HTTP Upgrade. RSocket SETUP must succeed before an RSocket session exists.

## 9. Codec and Payload Errors at the Framework Boundary

A decode/encode failure can happen before the handler is invoked or after the handler produces output:

- Client fails to encode request into payload.
- Server fails to decode payload due to MIME type, schema, or codec mismatch.
- Metadata decoder cannot parse composite metadata or content types.
- Handler returns a type lacking a matching encoder.
- Client fails to decode response payload.

These are serialization/codec failures. They may surface as remote application errors or local client decode errors depending on where they occur. Identify **which side failed encoding/decoding** and check logs to see whether the handler was even entered.

| Location | Evidence | Handling |
|---|---|---|
| Client encode | Exception before frame is sent | Check DTO, encoder, and payload type |
| Server decode request | Request hits transport yet handler is not entered | Check data MIME type, codec, and payload schema |
| Server encode response | Handler completes yet client gets remote error | Check return type, encoder, and response MIME type |
| Client decode response | Server logs sending response yet client decode fails | Check client codec/schema/version |
| Metadata decode | Setup/handler dispatch/auth fails | Check metadata MIME type and per-entry decoders |

Do not try to cure codec errors by changing routes or retrying requests. Retrying the same incompatible payload/schema will keep failing.

## 10. Spring Handler Dispatch and Exception Mapping

With Spring Messaging, separate these steps:

1. Transport receives bytes/frames.
2. RSocket processes SETUP and session.
3. Request payload/metadata are decoded.
4. Route metadata dispatches to `@MessageMapping`.
5. Spring resolves arguments, principal, and validation.
6. Handler invokes services/repositories.
7. Return value encodes into response; exceptions map to errors via framework mechanisms.

If logs show no trace of entering the handler, inspect steps 1–5. Once the handler runs, inspect the service and steps 6–7.

Example logging at the handler boundary:

```java
@Controller
class PaymentController {

    private static final Logger log = LoggerFactory.getLogger(PaymentController.class);
    private final PaymentService paymentService;

    PaymentController(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @MessageMapping("payments.create")
    Mono<PaymentView> create(@Payload CreatePayment command) {
        return Mono.defer(() -> paymentService.create(command))
            .doOnError(error -> log.warn(
                "Payment handler failed, route=payments.create, type={}",
                error.getClass().getSimpleName(), error));
    }
}
```

`doOnError` only observes errors; it does not convert them into success responses. If adding `onErrorResume` to return a fallback, log/count the error before falling back and only do so when the fallback has clear semantics.

When using `@MessageExceptionHandler` to map exceptions into DTOs, clients can receive normal payloads instead of error signals. Document error DTOs and ensure clients inspect status fields rather than assuming any payload implies success.

## 11. Tracking Reactor Terminal Signals

`doOnError` does not capture cancellation. `doFinally` receives `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`, making it useful for lifecycle telemetry:

```java
Mono<OrderView> request = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class)
    .doOnError(error -> log.warn("orders.find failed", error))
    .doFinally(signal -> log.debug("orders.find terminated: {}", signal))
    .checkpoint("rsocket.orders.find");
```

Never log sensitive payloads or metadata just to debug. Attach route templates, interaction types, trace IDs, and bounded-cardinality error categories.

### When to Use `onErrorResume` and `onErrorMap`

```java
Mono<CustomerView> result = customerService.find(customerId)
    .onErrorMap(DataAccessException.class,
        error -> new CustomerStoreUnavailableException("Customer store unavailable", error));
```

`onErrorMap` swaps the exception type while preserving the cause; use it to translate lower-layer errors into errors meaningful at the current boundary.

```java
Mono<CustomerView> result = customerService.find(customerId)
    .onErrorResume(CustomerNotFoundException.class,
        error -> Mono.just(CustomerView.notFound(customerId)));
```

`onErrorResume` switches to an alternate publisher and can make downstream observe completion/success. Use it only when fallback aligns with the contract. Never use `onErrorResume(error -> Mono.empty())` across all exceptions, as it turns real failures into absent data.

`onErrorContinue` is not a general recovery mechanism; its semantics depend on operators and can obscure which items were skipped. Avoid using it to mask RSocket request errors.

## 12. Finding Root Causes in Exception Chains

Frameworks often wrap exceptions through multiple layers. For example, a client may catch `RuntimeException` whose inner cause is `SSLHandshakeException`, or catch a Reactor wrapper around `ConnectException`.

When logging:

- Preserve full stack traces in access-controlled logs.
- Record both the outer exception class and the root cause.
- Preserve the RSocket error code if present.
- Record interaction, route template, stream/session correlation, and endpoint alias.
- Record the stage: DNS, connect, TLS, WebSocket upgrade, SETUP, dispatch, handler, encode/decode, or downstream.

Reactor provides `Exceptions.unwrap(Throwable)` to strip some Reactor-created wrappers. Do not assume every framework wrapper is unwrapped; still walk `getCause()` and retain the full chain.

Simple helper example:

```java
static Throwable rootCause(Throwable error) {
    Throwable current = Exceptions.unwrap(error);
    while (current.getCause() != null && current.getCause() != current) {
        current = current.getCause();
    }
    return current;
}
```

This helper is for logging/diagnostics only; never base retry decisions solely on the bare root cause while ignoring operation context.

## 13. Adding Checkpoints and Reactor Debugging

When stack traces fail to identify the failing operator, add `checkpoint` at key boundaries:

```java
Mono<InvoiceView> invoice = requester
    .route("invoices.find")
    .data(new FindInvoiceRequest(invoiceId))
    .retrieveMono(InvoiceView.class)
    .checkpoint("invoice-service -> rsocket invoices.find");
```

`checkpoint(String)` adds an assembly marker to help locate the pipeline. `Hooks.onOperatorDebug()` can be enabled in development environments to capture wider assembly traces, yet it incurs overhead and should not be turned on globally in production carelessly.

If errors occur in callbacks outside the pipeline or after cancellation, check `onErrorDropped` logs and audit races between callbacks, disposal, and resource cleanup. Never turn dropped-error hooks into silent ignore sinks for uncontrolled exceptions.

## 14. Retry Decision Rules

Never retry simply because the client saw `onError`. Classify by cause, interaction semantics, and side-effect status:

| Error category | Retry? | Conditions |
|---|---|---|
| Validation, not found, authorization | No | Input or permissions have not changed; retrying will not help |
| Conflict/business state | Usually no | Read fresh state or ask user to decide |
| Dependency timeout on read operation | Possible | Cap attempts, backoff, deadline, and dependency budget |
| Timeout on write command | Only with safeguards | Idempotency key/status lookup; outcome may already be committed |
| RSocket `APPLICATION_ERROR` | Not by default | Retry only if application error is explicitly classified transient |
| RSocket `REJECTED` | Possible with backoff | Verify admission/overload policy and appropriate wait time |
| RSocket `INVALID` or invalid SETUP | No | Fix protocol, payload, MIME, or config |
| Connection/transport reset | Possible reconnect | Check whether server processed operation; use idempotency on writes |
| Reactor cancellation | Never auto-retry | Determine who cancelled and why; cancellation may be normal |
| Codec/schema mismatch | No | Fix schema, MIME type, or codec versions |

Filtered retry example for a read operation:

```java
Mono<OrderView> findOrder(String orderId) {
    return Mono.defer(() -> requester
        .route("orders.find")
        .data(new FindOrderRequest(orderId))
        .retrieveMono(OrderView.class))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(this::isTransientReadFailure));
}
```

`isTransientReadFailure` must be implemented according to the application's exception/code and dependency policies. Never use a predicate that always returns `true`. `Mono.defer` builds a fresh request per subscribe/retry; use this pattern only for reads or operations with explicit idempotency.

For write commands, reuse the exact same idempotency key across attempts and retain enough state for clients to look up outcomes after timeouts. Never generate a fresh key on each retry.

## 15. Example Error Classification at the Client Boundary

A client boundary can log the error classification before passing the error through unchanged:

```java
Mono<PaymentView> createPayment(CreatePayment command) {
    return requester
        .route("payments.create")
        .data(command)
        .retrieveMono(PaymentView.class)
        .doOnError(error -> {
            Throwable root = rootCause(error);
            log.warn(
                "RSocket call failed: route={}, errorType={}, rootType={}",
                "payments.create",
                error.getClass().getSimpleName(),
                root.getClass().getSimpleName(),
                error);
        })
        .checkpoint("payments.create requester boundary");
}
```

This boundary cannot always know the exact root cause from the client exception alone. Combine server logs and protocol codes to separate remote application errors from connection failures. Avoid parsing `error.getMessage()` for control flow because messages change across versions and locales.

## 16. Testing Distinction Between Errors and Cancellation

`StepVerifier` helps verify publisher contracts:

```java
StepVerifier.create(Mono.error(new InsufficientStockException("SKU-1")))
    .expectError(InsufficientStockException.class)
    .verify();
```

For cancellation, verify side-effect cleanup:

```java
AtomicBoolean cancelled = new AtomicBoolean();

Mono<Long> source = Mono.never()
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            cancelled.set(true);
        }
    });

StepVerifier.create(source)
    .thenCancel()
    .verify();

assertThat(cancelled).isTrue();
```

In RSocket integration tests, also verify:

- Handler errors return for the right request/stream.
- Sessions remain usable after an application error where supported by protocol/implementation.
- Rejected SETUP prevents route handlers from being invoked.
- Closing connections delivers appropriate terminal signals to active streams.
- Cancelling request-stream/channel frees resources on the server.
- Fire-and-forget is never tested as though the requester receives a business ACK.

## 17. Logs, Metrics, and Traces by Boundary

To classify production errors reliably, capture distinct milestones:

| Boundary | Recommended logs/metrics | Purpose |
|---|---|---|
| Transport connect | connect attempt, duration, endpoint alias, result | Separate DNS/TCP/TLS from post-connect errors |
| WebSocket handshake | status, path template, proxy upstream | Spot HTTP upgrade failures |
| RSocket SETUP | accepted/rejected, setup error code, auth outcome | Separate setup from request routes |
| Request dispatch | route template, interaction, stream outcome | Know whether request reached a handler |
| Handler | duration, domain error category, dependency name | Pinpoint business/downstream errors |
| Reactor lifecycle | complete/error/cancel, timeout stage, scheduler | Identify cancellations, overflows, and starvation |
| Connection lifecycle | active connections, close reason, reconnect | Know if one stream or the whole session failed |

Propagate trace IDs/correlation IDs in logs and tracing context; when passing IDs in metadata, validate and cap size. Never put user IDs, tokens, sensitive payloads, or unbounded connection/stream IDs into metric labels.

### Viewing Errors Over Time

When investigating an incident, assemble a timeline:

1. Client starts request and subscribes.
2. Was a connection already open or did a new connect/SETUP happen?
3. When did the server receive the frame and dispatch the route?
4. When did the handler call dependencies and when did dependencies respond/fail?
5. When did the server emit response/error or close the stream?
6. When did the client receive payload/error/cancel/timeout?

If the client times out at second two while the server commits at second three, the outcome is indeterminate from the client's perspective—not proof the server never acted. That is why idempotency and status lookup matter for commands.

## 18. Layer Classification Decision Tree

```mermaid
flowchart TD
    A[Client receives error or stream stops] --> B{TCP/WebSocket opened?}
    B -->|No| C[Transport: DNS, port, TLS, proxy, network]
    B -->|Yes| D{RSocket SETUP succeeded?}
    D -->|No| E[RSocket setup: auth, MIME, protocol, resume]
    D -->|Yes| F{Server dispatched to handler?}
    F -->|No| G[Route, metadata, codec, security, argument resolution]
    F -->|Yes| H{Server handler emitted error?}
    H -->|Yes| I[Application/dependency error]
    H -->|No| J{Reactor terminal/cancel/timeout?}
    J -->|Yes| K[Reactor operator, scheduler, demand, cancellation]
    J -->|No| L{Multiple streams failing together?}
    L -->|Yes| M[Connection/session/transport error]
    L -->|No| N[Check codec, remote error code, and client pipeline]
```

This diagram shows diagnostic order. A single failure can traverse multiple layers; record both the root cause and where the error became a terminal signal.

## 19. Common Diagnostic Mistakes

| Mistake | Why wrong | Correct approach |
|---|---|---|
| Seeing `onError` and blaming transport | `onError` is just a Publisher terminal signal | Find root cause, RSocket error code, and server logs |
| Seeing `TimeoutException` and retrying immediately | Server may have committed while response was delayed/lost | Identify timeout stage; use idempotency/status lookup |
| Restarting the whole server when one route fails | May be a single request's domain error | Check stream/session blast radius first |
| Treating every remote error as `APPLICATION_ERROR` | Protocol also defines rejected/invalid/connection/setup errors | Preserve error codes and original error types |
| Logging `cancel` as an exception | Cancellation is a lifecycle signal, not `onError` | Measure `doFinally(CANCEL)` and inspect cancelling side |
| Returning empty in `onErrorResume` for all errors | Masks real failures as empty results | Fall back only for specific error types, log before converting |
| Retrying every `RSocketException` | May retry permanent protocol/config errors or unsafe writes | Classify by code, operation, and idempotency |
| Assuming open TCP port means RSocket works | Does not prove WebSocket, TLS, or SETUP succeeded | Verify handshake and SETUP sequentially |
| Reading only client logs | Cannot tell whether handler ran/committed | Correlate client, server, and dependency logs |
| Logging full payloads to debug | Risks leaking tokens, PII, and business data | Log safe metadata, route templates, error categories, and trace IDs |

## 20. Production RSocket Error Checklist

- [ ] Record route template, interaction model, timestamp, and trace/correlation ID.
- [ ] Identify whether failure occurred at connect, SETUP, dispatch, handler, encode/decode, or response receipt.
- [ ] Determine whether one stream or the entire connection/session was affected.
- [ ] Read exception chain and root cause; preserve RSocket protocol error code if present.
- [ ] Distinguish `onError`, `onComplete`, and `cancel`.
- [ ] Inspect timeout operators, demand, buffers, schedulers, and blocking calls.
- [ ] Inspect handler, validation, authorization, database, and dependencies.
- [ ] Inspect codecs, MIME types, route metadata, and argument resolution.
- [ ] For transport errors, inspect DNS, TCP, WebSocket, TLS, proxies, and server lifecycle.
- [ ] For command timeouts, check status/idempotency before resending.
- [ ] Retry only transient errors under bounded policies with backoff.
- [ ] Verify stream/channel cleanup on cancel or connection closure.
- [ ] Correlate client/server/dependency timelines before concluding root cause.

Separating error layers speeds up resolution and prevents counterproductive reactions. Application errors require fixing contracts or business logic; Reactor errors require inspecting operators, demand, and lifecycles; RSocket errors require reading SETUP, error codes, and stream/session scope; transport errors require investigating DNS, TCP, WebSocket, TLS, and proxies. A client-side exception is merely the endpoint of this path, so trace the timeline and evidence across both peers before retrying or tweaking configuration.

## References

- [RSocket Protocol — Error Frames and Interaction Models](https://rsocket.io/about/protocol/)
- [RSocket — Protocol Overview](https://rsocket.io/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
- [Project Reactor — Debugging Reactor](https://projectreactor.io/docs/core/release/reference/debugging.html)
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html)
