# HTTP Streaming Integration and Event Contracts

When a Spring Boot application needs to return AI results incrementally, HTTP streaming lets the server send content chunks to the client without waiting for the model to finish generating the entire answer. However, streaming data only solves transport. The application still needs an **event contract** so clients know which parts are content, which indicate start, completion, or failure, and how to handle ordering, cancellation, or reconnection.

In Spring AI, `ChatClient`'s streaming API typically returns a Reactor `Flux`. The application can convert content chunks into Server-Sent Events (SSE), NDJSON, or a plain-text stream. This article focuses on SSE for unidirectional server-to-client streaming while comparing the other formats and walking through the decisions required for a reliable production API.

## 1. How Does HTTP Streaming Differ from a Normal Response?

With a normal response, the server waits until processing finishes and returns one complete body. With streaming, the server begins sending the body while data is still being generated or processed.

| Normal Response | HTTP Streaming |
|---|---|
| Returns one complete JSON object | Returns multiple data parts over time |
| Client typically parses after the full body arrives | Client processes each event/chunk as it arrives |
| Simple for short request/response interactions | Suited for long AI generation, logs, or progress updates |
| Cannot display the beginning before completion | Can display content as soon as the first chunk arrives |

Streaming does not mean each chunk corresponds to one token. Adapters, HTTP servers, proxies, or the network can coalesce multiple tokens into one chunk or split a piece of content across multiple chunks. Therefore, the contract should describe a chunk as a **content segment**, never promising a one-to-one mapping to a token.

## 2. Choosing a Streaming Transport Format

Three common options:

| Format | Content-Type | Characteristics | When Appropriate |
|---|---|---|---|
| Server-Sent Events | text/event-stream | Includes event name, ID, data, and client-side reconnect support | Server pushes unidirectional content to browsers |
| NDJSON | application/x-ndjson | Each line is an independent JSON object | Clients need to parse JSON events across diverse platforms |
| Raw text stream | text/plain or text/plain;charset=UTF-8 | Transmits consecutive text segments only | UI only renders plain text and needs no event lifecycle |

SSE fits many chat applications because browsers include native `EventSource` support and the format provides control fields. NDJSON is flexible for native clients or service-to-service calls. Raw text is the simplest, but it cannot cleanly represent start, error, completion, or metadata states.

Do not choose a format merely because it is easy to serialize. Choose based on client capabilities, reconnect needs, event lifecycle, and error handling.

## 3. Designing the Event Contract Before Writing the Controller

An AI stream typically needs at least four event types:

- **start:** the server accepted the request and started streaming; may carry a request ID and non-sensitive metadata.
- **delta:** a new content segment; the client appends this segment to the displayed output.
- **done:** the model stream completed normally; this is the successful terminal state.
- **failure:** the stream failed after the HTTP response had already started; the payload has type `failure` with a stable error code and safe message. Naming the event `failure` avoids confusion with `EventSource`'s built-in `error` connection event.

You can add events such as `usage`, `citation`, `tool_status`, or `heartbeat` when the use case calls for them. Avoid creating multiple event types with overlapping meanings.

Example shared data structure:

~~~java
public record AiStreamEvent(
    String requestId,
    long sequence,
    String type,
    String delta,
    String code,
    String message
) {
}
~~~

Field semantics:

| Field | Rule |
|---|---|
| requestId | Server-generated ID for a single stream |
| sequence | Monotonically increasing sequence number within the stream, starting at 1 |
| type | `start`, `delta`, `done`, or `failure` |
| delta | Populated for `delta` events; contains only the new text segment, not the full answer |
| code | Stable error code for `failure` events |
| message | Safe message containing no stack traces or internal data |

Not every event needs every field. You can define separate DTOs per event type for larger contracts. What matters is that clients know clearly which fields are required, which appear only on specific event types, and how to handle absent fields.

## 4. Ordering Rules and Terminal States

A typical successful stream sequence:

~~~text
start → delta → delta → delta → done
~~~

A stream that fails after starting:

~~~text
start → delta → failure
~~~

Recommended rules:

1. Each stream has exactly one `start` event.
2. `sequence` increases monotonically with no duplicates within a stream.
3. `delta` carries only new content; the client appends segments in order of receipt.
4. `done` is emitted only when the data source finishes normally.
5. `failure` is a terminal event replacing `done`; never emit `done` after `failure`.
6. After emitting a terminal event, the server closes the stream.
7. Clients must tolerate unexpected stream termination caused by network drops or tab closures.

The HTTP status code can only be changed before the response is committed. If authentication or request-validation errors occur before the first event, return the appropriate HTTP 4xx/5xx status. Once the server has sent a `start` or `delta` event, it cannot reliably switch the response to HTTP 500; in that case, send a `failure` event and close the stream.

## 5. How Is SSE Framed?

SSE is a UTF-8 text format. An event can include `id`, `event`, and `data` lines, followed by a blank line to terminate the event:

~~~text
id: req-81:1
event: start
data: {"requestId":"req-81","sequence":1,"type":"start"}

id: req-81:2
event: delta
data: {"requestId":"req-81","sequence":2,"type":"delta","delta":"Hello"}

id: req-81:3
event: done
data: {"requestId":"req-81","sequence":3,"type":"done"}

~~~

Each event ends with a blank line. JSON inside `data` is serialized onto a single line; if the payload contains newlines, the serializer escapes them per JSON rules. Do not hand-assemble SSE with raw string concatenation when the framework provides `ServerSentEvent`, because escaping and framing are easy to get wrong.

SSE supports these fields:

- `id`: event identifier, sent back by browsers via `Last-Event-ID` on automatic reconnect.
- `event`: event type name.
- `data`: payload.
- `retry`: reconnect delay in milliseconds.
- `comment`: comment line, commonly used for heartbeats.

Event IDs do not automatically recover lost content. To support replay, the server must persist events or be able to reconstruct the stream from a reliable cursor.

## 6. Creating a Stream from ChatClient

Spring AI provides a fluent API for streaming generated content. The following example retrieves text segments from `ChatClient`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class AiTextStreamService {

    private final ChatClient chatClient;

    public AiTextStreamService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> streamText(String question) {
        return chatClient.prompt()
            .system("Answer in English, clearly and concisely.")
            .user(question)
            .stream()
            .content();
    }
}
~~~

This snippet returns `Flux<String>`. Each element is a text chunk emitted by the adapter. Clients should not assume each element is a complete word or token. If you need metadata, finish reasons, or tool calls, use the response-level streaming API appropriate for your Spring AI/provider version rather than `.content()` alone.

## 7. Converting Flux to SSE with an Event Contract

An orchestration layer can add request IDs, sequence numbers, and lifecycle events around the model output:

~~~java
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class AiEventStreamService {

    private final ChatClient chatClient;

    public AiEventStreamService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<ServerSentEvent<AiStreamEvent>> stream(String question) {
        return Flux.defer(() -> {
            String requestId = UUID.randomUUID().toString();
            AtomicLong sequence = new AtomicLong();

            Flux<ServerSentEvent<AiStreamEvent>> start =
                Flux.just(event(requestId, sequence, "start", null, null, null));

            Flux<ServerSentEvent<AiStreamEvent>> body = chatClient.prompt()
                .system("Answer in English.")
                .user(question)
                .stream()
                .content()
                .filter(chunk -> chunk != null && !chunk.isEmpty())
                .map(chunk -> event(
                    requestId, sequence, "delta", chunk, null, null))
                .concatWith(Mono.fromSupplier(() ->
                    event(requestId, sequence, "done", null, null, null)))
                .onErrorResume(error -> Flux.just(event(
                    requestId,
                    sequence,
                    "failure",
                    null,
                    "AI_STREAM_FAILED",
                    "Unable to complete the answer."
                )));

            return start.concatWith(body);
        });
    }

    public Flux<AiStreamEvent> streamEvents(String question) {
        return Flux.defer(() -> {
            String requestId = UUID.randomUUID().toString();
            AtomicLong sequence = new AtomicLong();

            Flux<AiStreamEvent> start = Flux.just(new AiStreamEvent(
                requestId, sequence.incrementAndGet(), "start", null, null, null));

            Flux<AiStreamEvent> body = chatClient.prompt()
                .system("Answer in English.")
                .user(question)
                .stream()
                .content()
                .filter(chunk -> chunk != null && !chunk.isEmpty())
                .map(chunk -> new AiStreamEvent(
                    requestId, sequence.incrementAndGet(), "delta", chunk, null, null))
                .concatWith(Mono.fromSupplier(() -> new AiStreamEvent(
                    requestId, sequence.incrementAndGet(), "done", null, null, null)))
                .onErrorResume(error -> Flux.just(new AiStreamEvent(
                    requestId,
                    sequence.incrementAndGet(),
                    "failure",
                    null,
                    "AI_STREAM_FAILED",
                    "Unable to complete the answer."
                )));

            return start.concatWith(body);
        });
    }

    private ServerSentEvent<AiStreamEvent> event(
            String requestId,
            AtomicLong sequence,
            String type,
            String delta,
            String code,
            String message) {

        long next = sequence.incrementAndGet();
        AiStreamEvent data = new AiStreamEvent(
            requestId, next, type, delta, code, message);

        return ServerSentEvent.<AiStreamEvent>builder()
            .id(requestId + ":" + next)
            .event(type)
            .data(data)
            .build();
    }
}
~~~

Key points to note:

- `Flux.defer` creates a dedicated request ID and sequence counter for each subscription. Do not place `AtomicLong` as a field on a singleton service because concurrent users would scramble sequence numbers.
- `start` is emitted before subscribing to the model content stream.
- `concatWith` emits `done` only after the content source completes normally.
- `onErrorResume` turns post-start errors into a `failure` event without exposing the underlying exception.
- If the client cancels the subscription, Reactor propagates the cancel signal upstream; the application should ensure provider calls and related resources are cancelled or cleaned up as supported by the adapter.

This example illustrates the event contract. In production, validate and bound `question` before calling the service, and add timeouts, metrics, and an appropriate retry policy. Do not automatically retry after `delta` events have already been emitted if re-invoking the model could produce a different answer or duplicate text.

## 8. Exposing an SSE Endpoint in WebFlux

A WebFlux controller can return `Flux<ServerSentEvent<T>>` directly:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/ai")
public class AiStreamingController {

    private final AiEventStreamService streamService;

    public AiStreamingController(AiEventStreamService streamService) {
        this.streamService = streamService;
    }

    @PostMapping(
        value = "/stream",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public ResponseEntity<Flux<ServerSentEvent<AiStreamEvent>>> stream(
            @RequestBody StreamRequest request) {

        Flux<ServerSentEvent<AiStreamEvent>> body =
            streamService.stream(request.question());

        return ResponseEntity.ok()
            .contentType(MediaType.TEXT_EVENT_STREAM)
            .cacheControl(CacheControl.noCache())
            .header("X-Accel-Buffering", "no")
            .body(body);
    }
}
~~~

Request DTO:

~~~java
public record StreamRequest(String question) {
}
~~~

This is a WebFlux example. If your application uses Spring MVC, you can use `SseEmitter` or streaming mechanisms supported by the servlet stack. Do not mix reactive and blocking styles carelessly; in particular, avoid running long blocking tasks on the WebFlux event loop.

The `X-Accel-Buffering` header is a hint for certain Nginx setups, not a mandatory SSE header. Configure reverse proxies, ingresses, and gateways so responses are not unintentionally buffered. Do not manually set `Content-Length` on streaming responses. The HTTP server selects the appropriate transfer framing for the HTTP version; you do not need to set `Transfer-Encoding: chunked` manually.

## 9. POST or GET for SSE?

The browser's native `EventSource` only supports `GET` and does not allow arbitrary request bodies or `Authorization` headers. Yet AI queries usually require `POST` because they carry JSON bodies and may contain sensitive content.

Three design options:

| Approach | Flow | Trade-offs |
|---|---|---|
| GET + EventSource | Opens stream using a pre-issued ID | Convenient reconnects; avoids putting sensitive prompts in query strings |
| POST + fetch streaming | Sends arbitrary body/headers and reads `ReadableStream` | Client must parse SSE or NDJSON and manage reconnects itself |
| POST creates job + GET streams | `POST` creates conversation/job, `GET` streams by opaque ID | Decouples request authentication from stream connection; requires job lifecycle management |

Never put prompts, tokens, or personal data in query parameters just to use `EventSource`. URLs can show up in browser history, proxy logs, analytics, or referrers. For `POST` streaming, use `fetch` with a proper parser; if reconnects are required, build a resume endpoint keyed by stream ID and event cursor.

## 10. Consuming SSE on the Client

With `GET` and `EventSource`, the browser parses SSE frames and dispatches events by name:

~~~javascript
const source = new EventSource("/api/ai/streams/stream-81", {
  withCredentials: true
});

source.addEventListener("delta", (event) => {
  const payload = JSON.parse(event.data);
  appendText(payload.delta);
});

source.addEventListener("done", () => {
  source.close();
});

source.addEventListener("failure", (event) => {
  const payload = JSON.parse(event.data);
  showStreamError(payload.message);
  source.close();
});

source.addEventListener("error", () => {
  // This is an EventSource connection/reconnect error, not an API failure event.
  showConnectionProblem();
});
~~~

This snippet assumes a `GET` endpoint for an already-created stream ID. With `POST` + `fetch`, the client reads bytes from `ReadableStream`, decodes UTF-8 in streaming mode, splits events on blank lines, joins `data` lines, and handles event names/IDs. Never assume each `reader.read()` yields one complete event: a single event may span multiple reads, or multiple events may arrive in the same network chunk.

When handling `delta` events, the client appends content in `sequence` order and can detect missing or duplicate events. On `done`, mark the stream successful. On `failure`, show an appropriate error and keep already-received content if product UX permits. If the connection closes without a terminal event, display an interrupted state rather than treating it as complete.

## 11. NDJSON and Raw Text Streams

If clients do not need SSE's reconnect features, NDJSON offers a simpler contract:

~~~java
@PostMapping(
    value = "/stream-ndjson",
    produces = "application/x-ndjson"
)
public Flux<AiStreamEvent> streamNdjson(@RequestBody StreamRequest request) {
    return streamService.streamEvents(request.question());
}
~~~

Each event is serialized as a single JSON object per line. Clients must read by newline boundaries rather than TCP chunk boundaries. If a JSON string contains newlines, the JSON serializer escapes them inside the string; the physical transport newline terminates the record.

A raw text stream can return `Flux<String>` with `Content-Type: text/plain`. This works if clients only concatenate text chunks. When you need to distinguish `start`, `delta`, `done`, `failure`, citations, or tool status, raw text lacks structure and forces you to invent custom framing.

Do not change formats mid-stream on the same endpoint. Publish a clear `Content-Type` and event schema so clients select the right parser.

## 12. Reconnect, Event IDs, and Replay

`EventSource` automatically reconnects when a connection drops and can send a `Last-Event-ID` header containing the last received event ID. However, the browser cannot automatically recover events the server never stored.

If replay is needed:

1. Every event has a unique, ordered ID within the stream.
2. The server persists events or retains enough state to reconstruct events from a cursor.
3. The client reconnects with the stream ID and `Last-Event-ID`.
4. The server sends only events after the acknowledged cursor.
5. If the cursor is too old or retention has expired, return a stream-expired status and ask the client to start a new stream.

For AI generation, replay must account for cost and non-determinism. Re-running the model can generate different text, so it cannot pretend to be an exact continuation of the old stream. If the product needs resume support, persist emitted deltas and replay from storage; do not call the model again to rebuild history.

If you do not implement replay, document explicitly that reconnecting starts a new request or stream. Do not emit event IDs that imply server recovery when no event store exists.

## 13. Heartbeats, Timeouts, and Buffering

An SSE connection can sit silent while the provider processes the prompt or waits for the first token. Some proxies close idle connections; heartbeats keep the connection alive when supported by the infrastructure.

Settings to configure:

- Send periodic comment heartbeats if wait times can be long and proxies require activity.
- Configure separate timeouts for upload, time-to-first-token, and total stream duration.
- Disable buffering in reverse proxies as needed.
- Check gzip/compression layers, as some compressors buffer output before flushing.
- Limit concurrent open streams and maximum connection lifetimes.
- Clean up resources on client disconnect or request timeout.

A heartbeat is not AI content and must not count toward TTFT. Nor does it replace `delta` events. Over HTTP/2, do not manually set hop-by-hop headers like `Connection`; let the server and proxy manage transport semantics.

## 14. Backpressure and Buffer Limits

Reactor `Flux` supports backpressure between publishers and subscribers, though not every provider or HTTP gateway handles slow consumers the same way. If a client reads slowly, buffers may grow or upstream delivery may slow down depending on the adapter.

Best practices:

- Avoid `collectList` or buffering the entire response before returning.
- Do not use `publishOn` with an unbounded queue.
- Set explicit buffer bounds where needed and define overflow behavior.
- Monitor open stream counts, emission rates, and unconsumed bytes.
- Cancel upstream when the client disconnects if the provider adapter supports cancellation.
- Bound maximum output length and stream duration.

A slow client must not cause the server to hold unbounded resources. If end-to-end backpressure cannot be maintained through the provider, enforce explicit memory budgets and cancellation policies.

## 15. Handling Errors Before and After Response Commit

Errors must be handled across two distinct phases:

| Timing | Examples | Response Strategy |
|---|---|---|
| Before response commit | Invalid JSON, unauthorized, quota exceeded | Return HTTP 400, 401, 403, or 429 as appropriate |
| After events have been sent | Provider timeout, model error, tool failure | Emit a `failure` event with a stable code, then close the stream |
| Client disconnect | User navigates away or closes tab | Cancel subscription and clean up resources |
| Abnormal stream termination | Network drops before `done`/`failure` | Client marks stream interrupted and allows retry per policy |

Never send raw exception messages to clients. Log exceptions server-side under a correlation ID and return a code such as `AI_PROVIDER_TIMEOUT` or `AI_STREAM_FAILED`. If partial content was already streamed, the product must decide whether to retain the received text or clear it from the UI.

Be careful with retries: once `delta` events have been sent, calling the model again can produce a different answer and duplicate output. Auto-retry only before any content has been emitted, or when a genuine resume mechanism backed by stored output exists.

## 16. Securing Streaming APIs

HTTP streaming does not relax API security requirements:

- Authenticate and authorize before starting the stream.
- Re-check access permissions on the conversation/stream ID on every resume.
- Enforce limits on prompt size, concurrent streams, duration, and quotas.
- Never place sensitive prompts or tokens in URLs.
- Configure explicit CORS rules; never combine wildcards with credentials.
- With cookie authentication, enforce appropriate CSRF protection on `POST`.
- Ensure event payloads never leak secrets, stack traces, or another tenant's data.
- Do not log full prompts and responses by default.
- Terminate active streams if sessions expire or user permissions are revoked when required by the use case.

SSE is a transport channel, not an authentication mechanism. Event IDs are not credentials either; even hard-to-guess stream IDs require backend authorization checks.

## 17. Testing the Event Contract

Tests should verify both payload content and event ordering:

1. A successful stream emits `start`, one or more `delta` events, and then `done`.
2. No empty `delta` events are emitted.
3. `sequence` increases monotonically and is isolated across streams.
4. A provider error after `start` emits `failure` and never emits `done`.
5. Client cancellation terminates the subscription and releases resources.
6. Responses have the proper `Content-Type` and are not buffered by test config.
7. Payloads conform to the schema and leak no internal data.
8. Reconnects are tested as resume only if the server actually stores and replays events.

Example verifying event ordering with `StepVerifier`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class AiStreamContractTest {

    @Test
    void shouldEmitEventsInOrder() {
        Flux<ServerSentEvent<AiStreamEvent>> events = Flux.just(
            ServerSentEvent.<AiStreamEvent>builder()
                .event("start")
                .data(new AiStreamEvent("req-1", 1, "start", null, null, null))
                .build(),
            ServerSentEvent.<AiStreamEvent>builder()
                .event("delta")
                .data(new AiStreamEvent("req-1", 2, "delta", "Hello", null, null))
                .build(),
            ServerSentEvent.<AiStreamEvent>builder()
                .event("done")
                .data(new AiStreamEvent("req-1", 3, "done", null, null, null))
                .build()
        );

        StepVerifier.create(events)
            .assertNext(event -> assertThat(event.event()).isEqualTo("start"))
            .assertNext(event -> {
                assertThat(event.event()).isEqualTo("delta");
                assertThat(event.data().delta()).isEqualTo("Hello");
            })
            .assertNext(event -> assertThat(event.event()).isEqualTo("done"))
            .verifyComplete();
    }
}
~~~

This test verifies a sample event contract without calling a real provider. Add service tests with simulated `Flux` streams covering success, failure, and cancellation; run separate integration tests against the Spring AI adapter and real proxies.

## 18. Common Integration Pitfalls

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Client receives content only after model finishes | Controller collected the `Flux` or proxy buffered output | Return `Flux` directly; check flushing and proxy buffering |
| Client JSON parse errors | Reading by network chunk boundaries instead of event/line boundaries | Use a compliant SSE parser or NDJSON line parser |
| TTFB arrives without text | Server sent headers/heartbeats before content | Measure the first `delta` event carrying content |
| Duplicate events after reconnect | Server replayed wrong cursor or client re-appended events | Use event IDs/sequence numbers and deduplicate |
| UI reports success despite stream failure | Client treats socket close as completion | Mark success only upon receiving `done` |
| `failure` event cannot change HTTP status | Response already committed before the error occurred | Use a `failure` event with an error code in the payload |
| Multiple streams share sequence numbers | Sequence state stored on a singleton | Create state inside `Flux.defer` per subscription |
| Client closes page while model keeps running | Cancellation not propagated upstream or to adapter | Verify cancellation propagation and provider cleanup |

## 19. Streaming Endpoint Design Workflow

1. Decide whether clients need SSE, NDJSON, or raw text.
2. Define event types, schemas, sequence rules, and terminal states.
3. Choose the HTTP boundary: validate requests before opening the stream.
4. Use `ChatClient` streaming to produce a content `Flux`.
5. Transform the `Flux` into events, emitting `start`/`delta`/`done` or `failure` in order.
6. Return the right `Content-Type` and configure cache/proxy settings properly.
7. Handle authentication, authorization, quotas, timeouts, and cancellation.
8. Define the reconnect/replay policy; do not promise resume without persisting events.
9. Test client parsing, event ordering, errors, cancellation, and buffering.
10. Monitor TTFT, total duration, stream failures, active connections, and usage.

HTTP streaming delivers AI content to clients sooner, but integration quality depends on the event contract and connection lifecycle management. With clear event schemas, sequence numbers, and terminal states, clients can process incremental output reliably while the backend retains control over authentication, errors, timeouts, cancellation, and data boundaries. This forms the foundation for deploying Spring AI streaming reliably across diverse clients and runtime environments.
