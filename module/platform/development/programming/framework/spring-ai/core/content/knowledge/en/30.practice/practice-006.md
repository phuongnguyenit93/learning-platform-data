# Streaming Results with Server-Sent Events and Handling Request Cancellation

When integrating Spring AI, a long answer can take several seconds or longer to complete. If the application returns content only after the model finishes generating, the user has to wait for the entire request. Server-Sent Events (SSE) allow the server to push data incrementally over an open HTTP response so the UI can display content progressively. Users also need a way to stop a request when they no longer need the result.

This exercise builds a flow from Spring AI to the browser: `ChatClient` streams content as a `Flux`, the controller wraps each chunk into an SSE event, and the browser reads events and can cancel using `AbortController`. When the client closes the connection, the server must detect cancellation, stop the subscription, release resources, and update status appropriately. Cancelling in the application does not guarantee the provider immediately stops computing or stops billing; that also depends on the HTTP client, provider, and when the request is processed.

## 1. How Does SSE Work?

SSE is a one-way mechanism for streaming data from server to client over HTTP. The response typically uses the `text/event-stream` content type. The server writes events sequentially; each event is separated by a blank line.

An event may contain:

```text
id: request-123-1
event: token
data: Hello

id: request-123-2
event: token
data: there!

event: complete
data: done

```

Commonly used fields:

- data: payload of the event. If there are multiple data lines, the client joins them with newlines.
- event: event name so the client can distinguish `token`, `complete`, or `error`.
- id: event identifier, which can be used for replay/resume if implemented by the server.
- retry: suggested wait time before `EventSource` reconnects.
- comment: a line starting with a colon, commonly used as a heartbeat.

SSE is not WebSocket. An SSE connection streams data from server to client; the client sends new requests or cancel commands via separate HTTP requests or by closing the current connection.

## 2. Overall Processing Flow

A streaming flow can be organized as follows:

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Spring Controller
    participant S as AI Service
    participant M as Spring AI / Provider

    B->>C: POST /api/assistant/stream
    C->>S: stream(question)
    S->>M: ChatClient stream request
    M-->>S: Flux token
    S-->>C: Flux<String>
    C-->>B: SSE event: token
    M-->>S: next token
    S-->>C: Flux<String>
    C-->>B: SSE event: token
    B--xC: AbortController.abort()
    C--xS: Subscription cancel
    S--xM: Cancellation propagated upstream if supported
    C->>C: Cleanup and record CANCELLED
```

Main steps:

1. The client sends a request containing the content to process.
2. The controller validates the request and generates a request ID.
3. The AI service calls `ChatClient` in stream mode.
4. Each content chunk is wrapped into an SSE event.
5. The browser reads events and updates the UI.
6. If the user cancels, the browser aborts the HTTP request.
7. The server receives the disconnect/cancel signal and terminates the subscription.
8. The application records completed, failed, or cancelled status.

## 3. Choose WebFlux or Spring MVC Stack

Spring AI's streaming API typically returns a Reactor `Flux`. If the application uses Spring WebFlux, the controller can return `Flux` directly and let the runtime manage the subscription and response lifecycle.

If the application currently uses Spring MVC, you can use `SseEmitter` or a reactive return type supported by Spring MVC. `SseEmitter` lets you control emitting events and wire completion/timeout/error callbacks to subscription disposal. You must handle race conditions between a stream finishing very quickly and callback registration.

Do not blindly add the WebFlux starter to an MVC application without understanding which web application type Spring Boot selects. Choose one explicit web model matching your current architecture. The main example in this exercise uses a WebFlux controller returning `Flux<ServerSentEvent<String>>`.

## 4. Declare the Request and AI Streaming Service

The request should have size limits and be validated before calling the model:

```java
public record ChatRequest(
        @NotBlank
        @Size(max = 4000)
        String message) {
}
```

The service uses `ChatClient` to stream content:

```java
@Service
public class AssistantStreamingService {

    private final ChatClient chatClient;

    public AssistantStreamingService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> stream(String question) {
        return chatClient.prompt()
                .system("""
                        Answer directly in English.
                        If data is missing, clearly state what is unknown.
                        """)
                .user(question)
                .stream()
                .content();
    }
}
```

The `stream().content()` method returns `Flux<String>` in Spring AI's `ChatClient` streaming API. Verify the return type and dependencies for the exact Spring AI version in your project. Some tasks need `ChatResponse` instead of just content to read metadata or finish reason; in that case, choose the corresponding streaming method.

The service must not subscribe to the `Flux` itself. The controller or caller above owns the subscription. If the service subscribes itself and returns a different object, cancellation from the HTTP client may not propagate to a publisher detached from the response lifecycle.

## 5. Wrap Flux into SSE Events

The controller converts each token into a `ServerSentEvent`:

```java
@RestController
@RequestMapping("/api/assistant")
public class AssistantStreamController {

    private static final Logger log =
            LoggerFactory.getLogger(AssistantStreamController.class);

    private final AssistantStreamingService assistant;

    public AssistantStreamController(AssistantStreamingService assistant) {
        this.assistant = assistant;
    }

    @PostMapping(
            value = "/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<Flux<ServerSentEvent<String>>> stream(
            @Valid @RequestBody ChatRequest request) {

        String requestId = UUID.randomUUID().toString();

        Flux<ServerSentEvent<String>> body = Flux.defer(() -> {
            AtomicLong sequence = new AtomicLong();
            AtomicBoolean failed = new AtomicBoolean(false);

            ServerSentEvent<String> start = event(
                    requestId, 0, "start", requestId);

            Flux<ServerSentEvent<String>> generated = assistant
                    .stream(request.message())
                    .map(token -> event(
                            requestId,
                            sequence.incrementAndGet(),
                            "token",
                            token))
                    .concatWith(Mono.defer(() -> Mono.just(event(
                            requestId,
                            sequence.incrementAndGet(),
                            "complete",
                            "done"))));

            return Flux.concat(Mono.just(start), generated)
                    .doOnError(error -> {
                        failed.set(true);
                        log.warn(
                                "AI stream failed requestId={} errorType={}",
                                requestId,
                                error.getClass().getSimpleName());
                    })
                    .onErrorResume(error -> Flux.just(event(
                            requestId,
                            sequence.incrementAndGet(),
                            "error",
                            "AI_UNAVAILABLE")))
                    .doFinally(signal -> {
                        if (signal == SignalType.CANCEL) {
                            log.info("AI stream cancelled requestId={}", requestId);
                        } else if (failed.get()) {
                            log.info("AI stream ended with error requestId={}", requestId);
                        } else if (signal == SignalType.ON_COMPLETE) {
                            log.info("AI stream completed requestId={}", requestId);
                        }
                    });
        });

        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .cacheControl(CacheControl.noCache())
                .body(body);
    }

    private ServerSentEvent<String> event(
            String requestId,
            long sequence,
            String name,
            String data) {
        return ServerSentEvent.<String>builder(data)
                .id(requestId + "-" + sequence)
                .event(name)
                .build();
    }
}
```

Key imports include `Flux`, `Mono`, `SignalType`, `ServerSentEvent`, `MediaType`, `ResponseEntity`, `CacheControl`, `AtomicLong`, `AtomicBoolean`, `UUID`, `Logger`, and the corresponding validation/Spring MVC or WebFlux annotations.

The example illustrates `start`, `token`, `complete`, and `error` events. In production, you can use JSON DTOs instead of `String` to send metadata like `requestId`, token index, or finish reason. Never send exception messages, stack traces, API keys, or sensitive content in `error` events.

`Flux.defer` creates a publisher per subscription and initializes per-request sequence/failure state. `concatWith` emits the `complete` event only when the token stream finishes normally. If upstream errors, the `complete` event is not emitted; `onErrorResume` sends a safe `error` event. If the client cancels, the sequence is cancelled and does not attempt to emit `complete`.

## 6. Why Must the HTTP Response Own the Subscription?

Reactor propagates cancellation signals from downstream subscribers upstream. When the browser closes the connection, WebFlux can cancel the publisher writing the response. If that publisher is the `Flux` returned by `ChatClient`, cancellation has a chance to propagate to the HTTP client calling the provider.

Avoid the following anti-pattern:

```java
// Anti-pattern: the subscription is detached from the HTTP response lifecycle.
chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .subscribe(System.out::println);

return Flux.just("Request started");
```

In this wrong example, the server subscribes itself to read tokens, while the HTTP response returns a different `Flux`. When the client disconnects, the model subscription can keep running.

Return the publisher to the framework and avoid calling `subscribe()` manually in streaming request controllers or services. Only the layer owning the lifecycle should decide when to subscribe, cancel, and dispose.

## 7. Cancel Requests from the Browser with AbortController

Native `EventSource` works well for GET streams and auto-reconnects when disconnected. However, `EventSource` does not support arbitrary POST bodies or custom `Authorization` headers. For APIs that send questions via POST, use `fetch` combined with `AbortController`.

Example client reading SSE from a response stream:

```javascript
function startAssistantStream(message, onToken, onStatus) {
    const controller = new AbortController();

    const done = (async () => {
        const response = await fetch("/api/assistant/stream", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "text/event-stream"
            },
            body: JSON.stringify({ message }),
            signal: controller.signal
        });

        if (!response.ok || !response.body) {
            throw new Error("Could not open answer stream");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        try {
            while (true) {
                const result = await reader.read();
                if (result.done) break;

                buffer += decoder.decode(result.value, { stream: true });
                buffer = buffer.replace(/\r\n/g, "\n");

                let boundary;
                while ((boundary = buffer.indexOf("\n\n")) >= 0) {
                    const frame = buffer.slice(0, boundary);
                    buffer = buffer.slice(boundary + 2);

                    let eventName = "message";
                    const dataLines = [];

                    for (const line of frame.split("\n")) {
                        if (line.startsWith("event:")) {
                            eventName = line.slice(6).trim();
                        } else if (line.startsWith("data:")) {
                            dataLines.push(line.slice(5).replace(/^ /, ""));
                        }
                    }

                    const data = dataLines.join("\n");
                    if (eventName === "token") onToken(data);
                    if (eventName === "start") onStatus("started");
                    if (eventName === "complete") onStatus("completed");
                    if (eventName === "error") {
                        onStatus("failed");
                        throw new Error(data);
                    }
                    if (eventName === "complete" || eventName === "error") {
                        return;
                    }
                }
            }
        } finally {
            reader.releaseLock();
        }
    })();

    return {
        cancel: () => controller.abort(),
        done
    };
}
```

Wire the `cancel` function to a Stop button:

```javascript
let activeStream;

function sendQuestion(question) {
    activeStream = startAssistantStream(
        question,
        token => appendToAnswer(token),
        status => showStreamStatus(status)
    );

    activeStream.done.catch(error => {
        if (error.name === "AbortError") {
            showStreamStatus("cancelled");
        } else {
            showStreamStatus("failed");
        }
    });
}

function stopAnswer() {
    activeStream?.cancel();
}
```

This is an illustrative parser for the simple events in this exercise. A production client must also handle comments/heartbeats, `retry` fields, the trailing event frame, multi-byte UTF-8 chunks split across reads, CRLF, reconnection, and JSON payloads according to the full SSE specification. Do not assume each `reader.read()` corresponds to a single event; a chunk may contain part of an event or multiple events.

If using `EventSource` with a GET endpoint, call `source.close()` to close the connection. `EventSource` reconnects automatically by default; if replay is not implemented, reconnecting can trigger a new generation request or produce duplicate content. For costly operations, explicitly design reconnection/idempotency handling.

## 8. Server-Side Cancellation and Practical Limitations

When the client aborts:

1. The browser stops reading and closes the request/response stream.
2. The network stack detects the disconnect.
3. WebFlux cancels the subscription writing the response.
4. Reactor propagates cancellation upstream to source publishers.
5. The HTTP client/provider adapter may cancel the in-flight request if supported.

Steps 1–4 are client/framework/reactive lifecycle mechanics. Step 5 is implementation-dependent. The provider may already have accepted the request and continue processing even though the client connection closed. Therefore:

- Do not promise that cancelling refunds tokens or cost.
- Record cancellation in the application as a request status.
- If the provider supports a dedicated cancellation API, integrate it according to provider docs.
- Set deadlines and output limits to bound work.
- Do not let a cancelled request continue writing results into the conversation as if it completed.

Cancellation is a control signal, not a rollback mechanism for a request already accepted by the provider.

## 9. Distinguish Complete, Error, Cancel, and Timeout

Terminal states carry different meanings:

| Status | Cause | Application Behavior |
|---|---|---|
| COMPLETED | Model stream ends normally | Emit `complete` event, save full result |
| FAILED | Provider, parser, or application encounters an error | Emit safe `error` event, record error code |
| CANCELLED | Client or caller cancels subscription | Stop stream, mark partial/cancelled result per policy |
| TIMED_OUT | Application deadline or network timeout expires | Cancel upstream, report timeout error |
| DISCONNECTED | Connection drops unexpectedly | Cleanup and determine status based on observability |

Do not lump timeouts into cancellations if you need operational analytics. A server-enforced timeout is different from a user actively clicking Stop. Nor does a network disconnect prove the user clicked cancel.

## 10. Use doFinally and Cleanup Properly

Reactor can use `doFinally` to observe terminal signals:

```java
publisher.doFinally(signal -> {
    switch (signal) {
        case ON_COMPLETE -> metrics.completed();
        case ON_ERROR -> metrics.failed();
        case CANCEL -> metrics.cancelled();
    }
});
```

In the controller example above, errors are converted into an `error` event by `onErrorResume`, so `doFinally` may receive `ON_COMPLETE` after the `error` event is sent. The `failed` flag is used to distinguish an error-handled termination from normal completion. If you want to preserve the raw error signal for metrics, record it in `doOnError` before recovering.

`doFinally` is suitable for metrics, logging, and lightweight, synchronous, non-blocking cleanup. Do not perform blocking database operations inside this callback. If persistent status updates need to use reactive APIs, design an explicit lifecycle chain or emit a domain event via an appropriate mechanism. Cleanup must be idempotent because completion, timeout, and disconnect can race in real-world scenarios.

For resources allocated per subscription, consider `using`/`usingWhen` to bind acquisition and cleanup to the publisher lifecycle. Do not hold connections, locks, or file handles longer than the stream needs.

## 11. Saving Partial Results When the User Cancels

Some applications want to keep content generated before the user cancelled; others save only complete results. This is a business decision that must be clearly defined.

If saving partial results:

- Record status as `PARTIAL` or `CANCELLED`; do not mark as `COMPLETED`.
- Record the number of tokens/chunks received and the stop timestamp.
- Clearly mark that the content was not finished by the model.
- Do not insert partial output into conversation memory as a complete answer.
- Do not trigger side effects based on incomplete results.
- Apply the same retention and access policies as conversation data.

If not saving partial results, discard temporary buffers and store only the cancellation status and required metadata. Do not log the entire stream content for debugging convenience.

## 12. Memory Limits and Backpressure

Do not accumulate the entire output into a single `String` if the task can generate long content. When persistence is required, use a bounded buffer or write incrementally through an appropriate mechanism. Configure:

- Input size limits.
- Output token or maximum length limits.
- Stream duration limits.
- Concurrent stream limits per user/tenant.
- Buffer and queue limits across provider, server, and browser.
- A policy for slow-reading clients.

Reactor supports backpressure between reactive publishers and subscribers, but actual throttling depends on the provider HTTP client, adapter, and how the framework writes responses. If any layer buffers unboundedly, backpressure in other layers cannot protect memory.

Do not arbitrarily use `publish().autoConnect()`, `cache()`, or `share()` on per-user streams. Those operators can alter subscription counts, replay data, or make cancellation lifecycles unpredictable.

## 13. Maintain Connections Through Reverse Proxies and Load Balancers

Proxies or load balancers can buffer responses, preventing tokens from reaching the browser immediately. Some layers also close connections if no data is sent within an idle timeout.

Check:

- Response has content type `text/event-stream`.
- Proxy buffering is disabled or configured properly for SSE routes.
- Compression does not batch multiple chunks before sending.
- Read/idle timeouts are long enough for the task.
- Load balancers and service meshes support response streaming.
- Heartbeats are sent if the environment requires keeping idle connections alive.
- Caching is disabled for streaming responses.

With Nginx, you may need `proxy_buffering off` for the SSE location or to send the `X-Accel-Buffering: no` header if infrastructure allows. This is a reverse-proxy-specific configuration, not a universal header required across all platforms.

Heartbeats can use SSE comments, such as a line starting with a colon. A heartbeat is not a model token and must not be rendered as answer content.

## 14. Secure the Streaming Endpoint

SSE holds HTTP connections open for a long time, so protect it like any regular API plus add resource controls:

- Authenticate the user before opening the stream.
- Check conversation/tenant access permissions on the backend.
- Limit input, output, duration, and concurrent streams.
- Apply rate limiting per user/tenant and IP according to policy.
- Do not trust client-supplied conversation IDs or tenant IDs without permission checks.
- Do not send API keys, internal prompts, or exception details in events.
- Protect against CSRF if using cookie authentication with POST endpoints.
- Set explicit CORS origins; do not arbitrarily enable wildcards when using credentials.
- Bound connection lifetime and clean up sessions on disconnect.

Do not let the model decide whether a user has permission to cancel, resume, or read another conversation's stream. Permissions are enforced on the server.

## 15. Event Contract and Versioning

Define an explicit event contract so frontend and backend do not rely on arbitrary strings:

| Event | Data | Meaning |
|---|---|---|
| start | requestId | Stream has been accepted |
| token | text chunk | A piece of content |
| complete | finish metadata | Model stream finished normally |
| error | safe error code | Stream ended due to an error |
| heartbeat | comment | Keep-alive, not content |

If event payloads are complex, use JSON DTOs and version the schema. Keep event names and data types stable; when changing the contract, update client and server compatibly.

Event `id` identifies an event. It does not automatically save output or resume a stream. If resume is needed, the server must store/replay events by request ID and `Last-Event-ID`, verify client permissions, and expire stored data. If resume is not supported, clearly specify that the client must issue a new request after disconnect.

## 16. Avoid Duplicate Generations on Reconnect

`EventSource` automatically reconnects when the connection drops. If a GET endpoint starts a new generation on every request, the browser may accidentally trigger multiple model calls. With a POST endpoint using `fetch`, reconnection is usually implemented in client code, yet request retries still pose a risk.

Solutions:

- Generate an operation ID or idempotency key managed by client/backend.
- Persist operation state: `ACCEPTED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`.
- If a request arrives with the same idempotency key, return current state or replay stored events.
- Do not automatically invoke the model again merely because the browser reconnected.
- Set expiration on stored operations and event buffers.
- Verify user/tenant ownership before reading or resuming.

Do not use an event ID alone as a substitute for idempotency. An event ID marks event position; an operation ID identifies a generation job.

## 17. Test Cancellation with StepVerifier

Unit tests should verify that cancellation propagates to upstream publishers and cleanup runs:

```java
class StreamLifecycleTest {

    @Test
    void cancellationReachesUpstream() {
        AtomicBoolean cancelled = new AtomicBoolean(false);

        Flux<String> source = Flux.<String>create(sink -> {
            sink.onCancel(() -> cancelled.set(true));
            sink.next("first");
            sink.next("second");
        });

        StepVerifier.create(source)
                .expectNext("first")
                .thenCancel()
                .verify();

        assertTrue(cancelled.get());
    }
}
```

This test verifies Reactor cancellation with a simulated publisher. It does not prove a real provider stopped computing. Test the adapter/HTTP client separately if you need to verify network request cancellation.

Cases to include:

- Client receives tokens and completes normally.
- Client cancels after a few tokens.
- Provider returns an error mid-stream.
- Timeout triggers cancellation.
- Browser disconnects while server is writing events.
- Cleanup runs only once or is safe when called repeatedly.
- No `complete` event is emitted after cancellation/error.

## 18. Integration Test the SSE Endpoint

Use `WebTestClient` to test the endpoint at the HTTP level:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class AssistantStreamControllerTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void returnsServerSentEvents() {
        webTestClient.post()
                .uri("/api/assistant/stream")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.TEXT_EVENT_STREAM)
                .bodyValue(new ChatRequest("Hello"))
                .exchange()
                .expectStatus().isOk()
                .expectHeader()
                .contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM);
    }
}
```

This illustrative test checks status and content type. To inspect event contents, configure a fake streaming service returning a deterministic token `Flux` and read the response body as `ServerSentEvent` or `FluxExchangeResult` matching your Spring Framework version. Do not call a real provider in this test.

To test disconnect/cancel at the HTTP level, use a client subscription whose body consumer can be disposed or cancelled, then verify the fake service receives cancellation. Verify behavior on your target web server because disconnect timing can differ across Netty, Tomcat, and proxies.

## 19. Manual Testing with curl

You can observe the event stream using `curl`:

```bash
curl -N \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{"message":"Introduce Spring AI in 3 bullet points."}' \
  http://localhost:8080/api/assistant/stream
```

The `-N` option disables buffering in `curl` to display data as soon as it arrives. To test cancellation, press `Ctrl+C` and observe the cancellation log on the server. This only verifies local behavior; production proxies/load balancers must be tested separately.

Do not place real API keys on the command line or in shell history. If the endpoint requires authentication, use your test environment's secure credential mechanism.

## 20. Observe Streams in Production

Record metrics and logs by request ID without logging raw prompts/tokens:

- Counts of streams started, completed, failed, timed out, and cancelled.
- Time to first token.
- Total stream duration and token/chunk count.
- Concurrent stream count and connection hold duration.
- Aggregate disconnect/cancel rate by client or route.
- Provider request ID if available.
- Retry counts and errors by provider/model.

Do not use request ID or user ID as high-cardinality metric labels. Do not log token content merely to measure speed. If content storage is needed, enforce consent/policy, redaction, retention, and access control.

## 21. Complete Practice Exercise

Build an SSE endpoint for the Spring AI assistant:

1. Create `ChatRequest` with validation and input limits.
2. Create `AssistantStreamingService` returning `Flux<String>` from `ChatClient` streaming.
3. Create a POST endpoint returning `Flux<ServerSentEvent<String>>`.
4. Define `start`, `token`, `complete`, and `error` events.
5. Use request ID and sequence to track event order.
6. Build a browser client using `fetch`, `ReadableStream`, and `AbortController`.
7. Add a Stop button to abort the request.
8. Record cancellation with `doFinally` and clean up resources.
9. Define policies for storing partial output and operation status.
10. Check proxy buffering, idle timeouts, and heartbeats if required by your environment.
11. Write unit tests with `StepVerifier` and integration tests with `WebTestClient` using a fake stream.
12. Test provider errors, timeouts, client disconnects, and reconnections to prevent duplicate generations.

The exercise is complete when the user receives tokens in real time, can stop the stream, the server terminates the subscription and cleans up properly, error events do not leak internal details, and partial/cancelled states are handled according to business rules.

## 22. Self-Assessment Checklist

- [ ] I understand SSE is a one-way HTTP stream and how it differs from WebSocket.
- [ ] I know the structure of `data`, `event`, `id`, `retry`, and `comment` fields.
- [ ] I use the `ChatClient` streaming API to receive a content `Flux`.
- [ ] I let the HTTP response own the subscription rather than subscribing separately.
- [ ] I wrap tokens into SSE events and emit `complete` only on success.
- [ ] I use `AbortController` or `EventSource.close()` to cancel in the browser.
- [ ] I understand cancellation can propagate upstream but does not guarantee the provider stops billing.
- [ ] I distinguish `COMPLETED`, `FAILED`, `CANCELLED`, `TIMED_OUT`, and `DISCONNECTED`.
- [ ] I clean up resources safely and non-blockingly in `doFinally`.
- [ ] I bound input, output, duration, concurrency, and buffers.
- [ ] I check proxy buffering, idle timeouts, and heartbeats.
- [ ] I enforce authentication, tenant ownership, CORS, and CSRF protection.
- [ ] I design explicit event contracts, idempotency, and reconnection handling.
- [ ] I test with `StepVerifier`, `WebTestClient`, and `curl`.
- [ ] I monitor stream lifecycles without logging sensitive content.

Once this checklist is complete, you can implement an SSE endpoint for Spring AI, stream incremental content to the browser, handle cancellation cleanly within the reactive lifecycle, and test completion, error, timeout, and disconnect states.
