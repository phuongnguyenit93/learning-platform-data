# Diagnosing Buffered or Interrupted Streaming

When using Spring AI to stream answers, users expect content to appear incrementally as the model generates it. However, sometimes the entire answer only appears after several seconds, the stream stops mid-sentence, or the connection closes after a fixed interval. These symptoms can originate from the model provider, the Reactor pipeline, Spring MVC/WebFlux, a reverse proxy, a load balancer, or how the browser reads the HTTP response.

To diagnose accurately, inspect each leg of the data flow. First confirm that `ChatClient.stream()` actually emits multiple elements; next verify that the controller writes each element to the response; then check whether any proxy is buffering or timing out; finally verify that the client reads and decodes the stream properly. Having a `Flux` in Java alone does not guarantee users see data in real time.

## 1. How Streaming Works in Spring AI

`ChatClient` supports two primary execution styles:

- `.call()` selects synchronous mode; the model call executes when retrieving `.content()`, `.chatResponse()`, or another response representation.
- `.stream()` selects reactive mode and exposes a stream such as `Flux<String>`, `Flux<ChatResponse>`, or `Flux<ChatClientResponse>`.

Simple example:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Explain Spring AI in three paragraphs.")
        .stream()
        .content();
```

`stream().content()` emits text segments as the adapter receives them from the model. A single `String` element does not necessarily correspond to one tokenizer token; it may contain one or more tokens, a word, a sub-word, or a chunk of text depending on the provider and how the adapter splits chunks.

Overall flow:

```mermaid
flowchart LR
    A[ChatClient.stream] --> B[Provider streaming API]
    B --> C[Flux from Spring AI]
    C --> D[Controller / HTTP writer]
    D --> E[Reverse proxy / gateway]
    E --> F[Network]
    F --> G[Browser fetch / EventSource]
    G --> H[Parser and UI]
```

If any hop accumulates data before forwarding it, the streaming experience degrades into waiting for the full response. If a hop receives no data within its timeout window, the connection may be closed even while the model is still working.

### 1.1. Streaming Is Lazy and Subscription-Driven

A Reactor `Flux` is a publisher. Creating a `Flux` does not necessarily fire the request immediately; execution begins when a subscriber consumes the stream. If code creates a Flux without returning it to the framework, subscribing to it, or accidentally turns it into an unconsumed pipeline, the provider may never be called.

In a controller, return the `Flux` directly to Spring so the framework manages the subscription and writes the response. Do not call `.subscribe()` manually inside a controller and return an empty response; doing so detaches the stream's lifecycle from the HTTP request, making error handling, cancellation, and backpressure difficult.

## 2. Distinguishing Buffering, Timeouts, Errors, and Cancellation

Symptoms can look identical in the UI while having completely different causes:

| Symptom | Common Cause | First Check |
|---|---|---|
| Entire answer appears only at the end | `collectList()`, `block()`, controller buffering, proxy buffering, or client waiting for full body | Measure chunk arrival times at service, controller, and client; test calling the app directly |
| A few chunks arrive, then freeze and close | Proxy/load balancer idle timeout, upstream stalled, or provider hung | Compare the gap between the last two chunks against each layer's timeout |
| Always stops near a fixed time mark | HTTP client timeout, gateway timeout, ingress timeout, or provider limit | Check logs and timeout configuration at every hop |
| Stream ends normally, yet answer is incomplete | Model hit output token limit, stop sequence, or truncation finish reason | Inspect metadata of the final chunk and token limits |
| Server logs show emitting, yet browser does not update | Proxy, compression, JavaScript buffering, or broken SSE parser | Test with `curl -N`, bypass the proxy, and inspect `ReadableStream` |
| Client closes tab or clicks Stop, yet server keeps calling model | Cancellation did not propagate to publisher/upstream | Monitor `doFinally(CANCEL)` and provider resources |
| HTTP status is 200, yet an error occurs mid-stream | Headers were already committed before the failure | Emit a controlled error event, log correlation ID; do not try changing status afterward |

Do not rush to raise timeouts if data is actually being buffered. Increasing a timeout will not deliver chunks sooner; it only makes the connection wait longer.

## 3. Checking the Flow at the ChatClient Layer

First, remove the controller and proxy from the test. Call the service directly in a test or an internal endpoint and observe when each `Flux` item is emitted.

Example adding timing and completion status logging:

```java
import java.time.Duration;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAnswerService {

    private static final Logger log =
            LoggerFactory.getLogger(StreamingAnswerService.class);

    private final ChatClient chatClient;

    public StreamingAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public Flux<String> stream(String question, String requestId) {
        long startedAt = System.nanoTime();

        return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .index()
                .doOnNext(tuple -> {
                    long elapsedMs =
                            Duration.ofNanos(System.nanoTime() - startedAt).toMillis();
                    log.debug("requestId={} chunk={} elapsedMs={} chars={}",
                            requestId, tuple.getT1(), elapsedMs,
                            tuple.getT2() == null ? 0 : tuple.getT2().length());
                })
                .map(tuple -> tuple.getT2())
                .doOnError(error -> log.warn(
                        "requestId={} stream failed: {}",
                        requestId, error.getClass().getSimpleName()))
                .doFinally(signal -> log.debug(
                        "requestId={} stream finished signal={}", requestId, signal));
    }
}
```

The logs record only sequence index, elapsed time, chunk size, and error class. Avoid logging prompt or response text because they may contain personal data or secrets. `doFinally` distinguishes `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`.

What the signals indicate:

- If chunk logs appear steadily yet the browser shows nothing, the problem lies downstream of the service.
- If logs only appear at the end, check the adapter/provider or operators in the pipeline.
- If logs end with `ON_ERROR`, find the root exception and timeouts.
- If logs end with `CANCEL`, the client or an upstream layer canceled the subscription.
- If logs end with `ON_COMPLETE` while content is missing, check finish reason, token limits, and stop sequences.

### 3.1. Do Not Collect a Flux into a Single Result

The following operations turn a stream into a result available only after completion:

```java
// Not suitable if the endpoint needs to emit data incrementally
Mono<List<String>> buffered = chunks.collectList();

// Blocks until the publisher completes
String completeAnswer = chunks.collectList()
        .map(parts -> String.join("", parts))
        .block();
```

Do not use `collectList()`, `reduce()`, `join()`, or `.block()` before returning a streaming response, unless the true goal is to aggregate everything before sending. Also inspect custom logic in services/advisors to see if anything buffers, caches, or waits for `onComplete`.

### 3.2. Checking the Provider Adapter and Reactive Stack

Not every Spring AI provider uses the same HTTP client:

- Some adapters rely on Spring `RestClient` for synchronous calls and `WebClient` for streaming; providers implemented this way require a reactive stack such as `spring-boot-starter-webflux`, even if the application primarily uses Spring MVC.
- Some providers rely on vendor SDKs such as OpenAI, Anthropic, or Google GenAI; these use the SDK's HTTP client for both call and stream and do not necessarily require `RestClient`/`WebClient`.

Check the implementation notes for your exact Spring AI version and provider starter. Do not add WebFlux blindly if the adapter does not require it; conversely, if the adapter uses WebClient for streaming and the reactive runtime is missing, add the compatible dependency.

## 4. Checking Whether the Controller Writes Data Immediately

With Spring WebFlux, a controller can return `Flux<ServerSentEvent<String>>`. Each event is framed according to the SSE protocol and written to the response as the publisher emits items.

```java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/assistant")
public class StreamingAnswerController {

    private final StreamingAnswerService answerService;

    public StreamingAnswerController(StreamingAnswerService answerService) {
        this.answerService = answerService;
    }

    @PostMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<Flux<ServerSentEvent<String>>> stream(
            @RequestBody StreamRequest request) {

        Flux<ServerSentEvent<String>> events = answerService
                .stream(request.question(), request.requestId())
                .map(text -> ServerSentEvent.builder(text)
                        .event("token")
                        .build())
                .concatWith(Mono.just(ServerSentEvent.<String>builder()
                        .event("done")
                        .data("completed")
                        .build()))
                .doOnCancel(() -> {
                    // Record client cancellation by requestId.
                })
                .onErrorResume(error -> Flux.just(
                        ServerSentEvent.<String>builder()
                                .event("error")
                                .data("Unable to complete the answer. Request ID: "
                                        + request.requestId())
                                .build()));

        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .cacheControl(CacheControl.noCache())
                .header("X-Accel-Buffering", "no")
                .body(events);
    }

    public record StreamRequest(String question, String requestId) {
    }
}
```

This snippet assumes the application uses Spring WebFlux and has already authenticated/validated the request before calling the service. In production, `requestId` should be generated or verified by the backend; never use a client-supplied ID to access another user's data. The `error` event must not expose exceptions or internal provider details.

`X-Accel-Buffering: no` is an Nginx-specific header recognized to disable response buffering when configuration allows it. This header has no effect on all proxies or CDNs. You can omit it if your infrastructure does not use Nginx.

### 4.1. Never Change the HTTP Status After Writing the First Chunk

Once a streaming response begins writing its body, the status and headers are usually committed. If the model fails after emitting a few chunks, the controller cannot reliably switch the response to HTTP 500. With SSE, you can send a final `error` event and terminate the stream; the client must interpret this event as an application error even though the HTTP status remains 200.

If an error happens before the response is committed, return an appropriate HTTP status. If an error happens after partial content has been sent, log it with a correlation ID and signal the status through the event protocol. Never send stack traces, raw provider errors, or credentials to the client.

### 4.2. If the Application Uses Spring MVC

Spring MVC also supports streaming via `SseEmitter`, `ResponseBodyEmitter`, `StreamingResponseBody`, or reactive return types with streaming media types. However, writing responses on the Servlet stack still involves blocking behavior and an async task executor; configure an executor sized for the load.

Example with `SseEmitter`:

```java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.Executor;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import reactor.core.Disposable;

@RestController
public class MvcStreamingController {

    private final StreamingAnswerService answerService;
    private final Executor streamingExecutor;

    public MvcStreamingController(
            StreamingAnswerService answerService,
            Executor streamingExecutor) {
        this.answerService = answerService;
        this.streamingExecutor = streamingExecutor;
    }

    @GetMapping(value = "/api/assistant/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter stream() {
        SseEmitter emitter = new SseEmitter(120_000L);
        AtomicReference<Disposable> subscriptionRef = new AtomicReference<>();
        AtomicBoolean cancelled = new AtomicBoolean();

        Runnable cancelSubscription = () -> {
            cancelled.set(true);
            Disposable subscription = subscriptionRef.get();
            if (subscription != null) {
                subscription.dispose();
            }
        };

        emitter.onCompletion(cancelSubscription);
        emitter.onTimeout(() -> {
            cancelSubscription.run();
            emitter.complete();
        });
        emitter.onError(error -> cancelSubscription.run());

        streamingExecutor.execute(() -> {
            if (cancelled.get()) {
                return;
            }

            Disposable subscription = answerService
                .stream("Explain streaming in Spring AI", "mvc-demo")
                .subscribe(
                        text -> {
                            try {
                                emitter.send(SseEmitter.event()
                                        .name("token")
                                        .data(text));
                            }
                            catch (IOException ex) {
                                emitter.completeWithError(ex);
                            }
                        },
                        emitter::completeWithError,
                        emitter::complete);

            subscriptionRef.set(subscription);
            if (cancelled.get()) {
                subscription.dispose();
            }
        });

        return emitter;
    }
}
```

This example illustrates bridging a reactive stream to `SseEmitter`; the `onCompletion`, `onTimeout`, and `onError` callbacks mark cancellation and dispose the subscription to release upstream resources. `streamingExecutor` should be a bounded executor configured in the application. In a pure WebFlux application, prefer returning `Flux` directly so the framework manages backpressure and lifecycle.

## 5. Checking HTTP Protocol and Event Framing

### 5.1. SSE Must Have Valid Event Framing

Server-Sent Events use `Content-Type: text/event-stream`. Each event ends with a blank line. Example:

```text
event: token
data: Hello

event: token
data: world

event: done
data: completed

```

If a server concatenates strings manually and forgets the blank line, the client may wait indefinitely to detect the end of an event. If a chunk contains newlines, the parser must handle them according to SSE rules; never assume one HTTP chunk equals one event.

### 5.2. Network Chunks Do Not Align with Event or Token Boundaries

HTTP can split a single event across multiple client reads or coalesce multiple events into one read. That is normal. In JavaScript, a single `reader.read()` call can return half a `data:` line, several events at once, or the tail of a previous event.

The client must keep incomplete data in a buffer and process an event only when encountering the `\n\n` or `\r\n\r\n` delimiter. Do not render byte by byte or treat each `read()` call as a complete token.

### 5.3. Do Not Set `Content-Length` Manually on Streaming Responses

The server does not know the total body size before the model completes. Let the framework and server container manage framing; do not set a guessed `Content-Length`. HTTP/1.1 can use chunked transfer encoding; HTTP/2 uses DATA frames and does not use the `Transfer-Encoding: chunked` header. The application never needs to construct HTTP chunks manually.

For SSE, keep `Cache-Control: no-cache` or `no-store` per privacy requirements and to prevent response caching that buffers content. Do not set `Content-Type: application/json` when the actual body is SSE.

## 6. Reading Streams Properly from the Browser

If the endpoint uses `POST` to accept the prompt in the request body, use `fetch()` and `ReadableStream`. Browser `EventSource` primarily uses GET and does not natively allow custom JSON bodies or standard Authorization headers; for POST, `fetch()` is usually a better fit.

Example reading a response byte stream and buffering incomplete SSE events:

```javascript
async function streamAnswer(question, requestId, accessToken, signal) {
  const response = await fetch("/api/assistant/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": "text/event-stream",
      "Authorization": `Bearer ${accessToken}`
    },
    body: JSON.stringify({ question, requestId }),
    signal
  });

  if (!response.ok || !response.body) {
    throw new Error(`Streaming request failed: HTTP ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split(/\r?\n\r?\n/);
    buffer = events.pop() ?? "";

    for (const eventBlock of events) {
      let eventName = "message";
      const dataLines = [];

      for (const line of eventBlock.split(/\r?\n/)) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        }
        else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).replace(/^ /, ""));
        }
      }

      const data = dataLines.join("\n");
      if (eventName === "token") appendToAnswer(data);
      if (eventName === "done") markAnswerComplete();
      if (eventName === "error") showStreamError(data);
    }
  }

  buffer += decoder.decode();
  // If the protocol permits a final event without a trailing delimiter, process
  // the remainder using the same tested SSE parser.
}
```

This is a minimal parser for illustration. Production code should use a thoroughly tested SSE parser or fully handle comments, `id`, `retry`, multi-line `data`, CRLF delimiters, and the final event. Always check `response.ok`, handle rejected `reader.read()` calls, and allow users to cancel via `AbortController`.

Example canceling from the UI:

```javascript
const controller = new AbortController();
const task = streamAnswer(question, requestId, accessToken, controller.signal);

// When the user clicks Stop or leaves the screen:
controller.abort();
```

If using `EventSource` with GET, never put long prompts, personal data, or access tokens in the query string. Another pattern is a POST that creates a stream job, returns a short-lived random ID, and opens a GET EventSource on that ID; the endpoint must verify authorization for that ID and never let the ID become an indefinite bearer secret.

## 7. Diagnosing Buffering in Reverse Proxies and Gateways

A `Flux` may emit properly while a proxy still holds the response in a buffer. Nginx enables `proxy_buffering` by default. When enabled, Nginx reads the upstream response into a buffer and may only forward it once enough data accumulates or the response ends. When disabled, data is forwarded to the client as soon as Nginx receives it.

Example Nginx configuration for a streaming endpoint:

```nginx
location /api/assistant/stream {
    proxy_pass http://spring_app;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
}
```

Timeout values are examples and should be chosen based on task SLAs. `proxy_read_timeout` is the maximum time between two consecutive read operations from upstream; it is not a cap on the total response duration. If upstream sends no data within this window, Nginx closes the connection.

Nginx can also honor the `X-Accel-Buffering: no` header sent by upstream unless configuration disables that behavior. When multiple proxy layers exist, inspect every layer: ingress controller, API gateway, service mesh, CDN, and load balancer. Disabling buffering in Nginx does not disable buffering in a CDN.

### 7.1. Checking Compression and Response Transformations

Compression can change when bytes are flushed depending on the middleware, buffer size, and flush behavior. If streaming works directly yet arrives late through a gateway, try disabling compression for the streaming endpoint to isolate the cause. If compression is required, verify the implementation flushes per event/chunk and does not buffer the full response before compressing.

Other middleware can also buffer or mutate bodies: response logging, body caching, ETag filters, API gateway transformations, or security inspection. Temporarily disable components one by one in a test environment to pinpoint the delaying layer.

### 7.2. Load Balancer and Service Mesh Timeouts

Beyond Nginx, check:

- Cloud load balancer idle timeout.
- API gateway request/response timeout.
- Ingress controller stream idle timeout.
- Service mesh sidecar timeout.
- Maximum connection duration or drain timeout during pod rollouts.
- Provider-side HTTP client timeout.

One layer may enforce a 60-second timeout while other layers allow 5 minutes. The connection will be closed first by the shortest timeout. During rollouts, a pod may receive SIGTERM and drop open streams if the grace period is too short.

## 8. Diagnosing Mid-Stream Interruptions

### 8.1. Disconnecting After a Fixed Interval

If every request stops near the same mark—such as 30, 60, or 120 seconds—inspect timeout settings before inspecting prompts:

1. Provider SDK/HTTP client timeout.
2. Spring AI provider timeout and per-call timeout.
3. Servlet async timeout if using Spring MVC/`SseEmitter`.
4. Nginx `proxy_read_timeout` or equivalent gateway timeout.
5. Load balancer idle/request timeout.
6. Browser, mobile network, or client-side `AbortController`.

If a stream has long silent pauses between chunks, an idle timeout can close the connection even though total elapsed time has not exceeded limits. For tasks with long quiet periods, consider SSE heartbeats or a job-polling design.

### 8.2. Distinguishing Model Errors from Normal Finish Reasons

Completing a `Flux` does not mean the model finished the answer as intended. A model can stop because:

- Generation finished (`stop` or equivalent finish reason).
- It hit the output token limit (`length`, `max_tokens`, or provider equivalent).
- It matched a stop sequence.
- Safety filtering or refusal triggered.
- A tool call requires another processing turn.

For deeper diagnostics, use `.stream().chatResponse()` instead of `.content()` to observe metadata across chunks. Inspect the final chunk and the finish reason category or raw finish reason if provided by the adapter. Do not conclude the network dropped just because the answer is shorter than expected.

### 8.3. Errors After Partial Content Has Been Sent

In Reactor, an error after subscription starts is delivered as a terminal `onError`. If the HTTP response has already been committed, the client may only see the connection drop—or receive an error event if the application proactively converts errors into SSE events.

Never use `onErrorReturn("")` to mask an error as a successful result. Record the error type, request ID, timestamp, chunk count sent, and failing layer. Send only a generic message to the client; keep the original exception in controlled logs.

### 8.4. Client Cancellation

When a user closes a tab, navigates away, or clicks Stop, the client may abort the fetch. Cancellation should propagate back through the controller to the `Flux` and the provider request if the adapter supports it. Use `doFinally` or `doOnCancel` to observe cancellation, and avoid continuing expensive work once no subscriber remains unless business logic requires it.

If a stream must continue after the client disconnects, turn it into a background job with an explicit ID and status. Do not keep a subscription tied to a finished HTTP request and expect the client to reattach to the same stream.

## 9. Heartbeats for Streams with Long Quiet Gaps

SSE supports comment lines starting with a `:` character. Comments can act as heartbeats to keep connections alive across proxy idle timeouts; browsers ignore comments as data events. However, heartbeats only help when the application can still emit data and every intermediary forwards them.

Do not send heartbeats too frequently. Pick an interval shorter than the lowest infrastructure idle timeout, with safety margin, without creating excessive load or log volume. If the model provider takes a long time before returning its first token, heartbeats from the application can hold the HTTP connection open, though they will not make the provider generate faster.

For streams that can run for several minutes, consider returning a job ID and letting the client read status or partial output through a separate endpoint. This makes recovery possible if a mobile network drops or a pod is redeployed.

## 10. Backpressure, Buffers, and Resource Limits

Backpressure allows a subscriber to regulate how fast it receives items from a publisher. In streaming applications, never add unbounded buffers simply to avoid errors when clients read slowly.

Principles:

- Avoid unbounded `onBackpressureBuffer()`.
- Set explicit queue bounds if buffering is required and define overflow behavior clearly.
- Do not accumulate the entire output in RAM if you only need to forward it.
- Do not run blocking operations such as slow database queries or file writes on the event loop.
- Cap concurrent streams and total tokens/output length.
- When a client cancels, cancel upstream and release resources.
- Track active stream count, queue depth, chunk rate, and wait times.

If a client reads slowly, backpressure can slow downstream delivery. Depending on the adapter, the provider may hold the connection or continue generating while downstream has not consumed everything. Run realistic load tests to identify where buffers sit and what limits apply.

## 11. Observing Streaming with Timestamps and Correlation IDs

To pinpoint where data stalls, record these timestamps:

| Milestone | Meaning |
|---|---|
| `requestAcceptedAt` | Server received the request |
| `providerCallStartedAt` | Started calling the model |
| `firstModelChunkAt` | Received first chunk from Spring AI |
| `firstHttpWriteAt` | Wrote first chunk to the response |
| `lastHttpWriteAt` | Wrote most recent chunk |
| `clientFirstByteAt` | Client received the first byte |
| `clientFirstEventAt` | Client parsed the first event |
| `streamCompletedAt` | Stream completed normally |
| `streamCancelledAt` / `streamFailedAt` | Client canceled or stream errored |

Useful metrics:

- **Time to first token/chunk:** from request receipt to the first chunk.
- **Inter-chunk gap:** elapsed time between two consecutive chunks.
- **Total generation duration:** total time spent generating content.
- **Client delivery lag:** difference between server write time and client receipt time.
- **Completion/cancellation/error rate:** ratio of normal completion, cancellation, and failure.
- **Concurrent streams:** number of simultaneous active streams.

If the server writes chunks steadily while the client receives them in a burst at the end, suspect proxies, networking, or the client parser. If the model's first chunk is slow, check provider latency, prompt length, queues, and model load. If chunks start fast and then hit a large gap, inspect provider generation, tool calls, blocking advisors, and idle timeouts.

Do not put chunk text into metric labels or default logs. Use request IDs, provider/model IDs, and size/timing measurements for observability.

## 12. Testing Streaming Without Calling a Real Provider

Unit tests should use a fake `ChatModel` or service emitting chunks on a deterministic schedule. You can verify ordering and element count with Reactor `StepVerifier`:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamPipelineTest {

    @Test
    void forwardsChunksInOrderAndCompletes() {
        Flux<String> source = Flux.just("Hello ", "my ", "friend")
                .delayElements(Duration.ofMillis(20));

        StepVerifier.create(source)
                .expectNext("Hello ")
                .expectNext("my ")
                .expectNext("friend")
                .verifyComplete();
    }
}
```

The test above verifies that the reactive pipeline emits items sequentially; it does not test proxies, HTTP flushing, or browsers. Add controller integration tests using `WebTestClient` or `MockMvc` depending on your stack, plus end-to-end tests through your real ingress/proxy.

### 12.1. Testing Cancellation

Create a fake publisher with `doOnCancel` or `Flux.create` to verify that the subscription is disposed when the client aborts the response. Check both the controller and provider adapter to ensure no resource-intensive work continues after the client disconnects.

### 12.2. Testing Mid-Stream Errors

Have a publisher emit two chunks followed by an exception. Verify:

- The first two chunks are delivered in order.
- The client receives an `error` event or an error termination state matching the designed protocol.
- The server logs the correlation ID and error class.
- No stack traces or sensitive data are sent.
- No automatic retry duplicates chunks that were already delivered.

### 12.3. Testing Through Proxies and Browsers

Run a test endpoint that emits chunks on a predictable interval, such as every 500 ms. Call the app directly and through ingress. If direct calls arrive smoothly while calls through ingress arrive bunched up, check buffering/timeouts at ingress. Then test in a browser to rule out parser or UI batching issues.

## 13. Quick Diagnostic Command Set

### 13.1. Using curl to Observe Data Arrival Over Time

```bash
curl -N -i \
  -X POST http://localhost:8080/api/assistant/stream \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/event-stream' \
  --data '{"question":"Explain streaming","requestId":"diag-001"}'
```

`-N` disables curl buffering so data displays as soon as it arrives. Run in sequence:

1. Call the application's `localhost` directly.
2. Call through the internal reverse proxy.
3. Call through the ingress/gateway.
4. Call from the real client environment.

Compare when events appear. If bunching only occurs in the final hop, the issue lies in the network/proxy layer or the client.

### 13.2. Checking Response Headers

Ensure the response contains:

```http
Content-Type: text/event-stream
Cache-Control: no-cache
```

If using Nginx, check `X-Accel-Buffering: no` or `proxy_buffering off`. Never set a fixed `Content-Length` for an unknown-size streaming body.

### 13.3. Checking Logs by Request ID

Search for the same request ID across:

- Controller: acceptance and completion timestamps.
- Service: first chunk, chunk count, and inter-chunk intervals.
- HTTP access logs: status, duration, bytes sent.
- Reverse proxy: upstream response time, request time, and upstream status.
- Provider adapter: timeouts or transport errors if observable without logging payloads.
- Client: first-byte timestamp, first-event timestamp, and abort reason.

## 14. Common Issues and Fixes

| Error | Symptom | Fix |
|---|---|---|
| Calling `.call()` instead of `.stream()` | Only complete output returned | Use `.stream()` and return the publisher to the HTTP layer |
| `collectList()` or `.block()` | All content arrives at the end | Remove aggregation steps from the streaming path |
| Controller calls `subscribe()` itself | HTTP lifecycle detached from publisher | Return `Flux` directly or bridge with cancellation handling |
| Wrong `Content-Type` | Browser does not recognize SSE | Use `text/event-stream` and proper event framing |
| Missing blank line between SSE events | Client waits indefinitely without parsing events | End events with a blank line or use `ServerSentEvent` |
| Proxy buffering | Server emits smoothly, yet browser receives in batches | Disable buffering on the streaming endpoint across all proxies |
| Compression/middleware buffering | Data delayed in blocks | Disable filters one by one and inspect flushing |
| Idle timeout | Stream drops during quiet gaps | Align timeouts or add heartbeats/job pattern |
| HTTP client timeout too short | Provider fails at a fixed duration | Tune timeouts for the task on the right adapter |
| Model output token limit | Stream finishes, yet content is cut off | Check finish reason and adjust limit appropriately |
| Client parser treats read chunk as event | Missing text or broken concatenation | Buffer and parse using SSE delimiters |
| Client ignores cancellation | Model keeps running after user stops | Use AbortController and verify cancellation propagation |
| Blocking on the event loop | Slow chunks or degraded throughput | Move blocking I/O onto an appropriate scheduler/executor |
| Pod rollout drops connections | Streams break during deployments | Configure graceful shutdown/drain and consider resumable jobs |
| Error after headers committed | HTTP stays 200 while stream stops | Emit an SSE error event and log correlation ID |

## 15. Production Readiness Checklist for Streaming

- [ ] Used `ChatClient.stream()` or the provider's corresponding streaming API.
- [ ] Returned `Flux` directly without aggregating/blocking in the response path.
- [ ] Confirmed whether the provider adapter requires WebFlux/reactive stack.
- [ ] Chose WebFlux or Spring MVC streaming to match application architecture.
- [ ] Configured proper `Content-Type` and event framing.
- [ ] Verified the first chunk appears early at both controller and client.
- [ ] Disabled response buffering on necessary reverse proxies/gateways.
- [ ] Checked compression, caching, and middleware that may buffer bodies.
- [ ] Aligned timeouts across provider, server, proxy, load balancer, and client.
- [ ] Addressed idle periods, heartbeats, or job-based streaming if needed.
- [ ] Distinguished completion, truncation, provider error, and client cancellation.
- [ ] Verified browser parser handles split/merged chunks per SSE spec.
- [ ] Bounded stream concurrency, queues, and buffers.
- [ ] Tested cancellation, mid-stream errors, and rollouts.
- [ ] Monitored time-to-first-chunk, inter-chunk gap, completion, and error rates.
- [ ] Protected prompts, responses, and provider errors from uncontrolled logging.

## References

- [Spring AI Reference – ChatClient Responses and Streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference – ChatClient Implementation Notes](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Framework – WebFlux Controller Return Values](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html)
- [Spring Framework – Spring MVC HTTP Streaming](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html)
- [Nginx – Proxy Module: proxy_buffering and proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)

## Conclusion

When Spring AI streaming buffers or drops mid-stream, measure chunk timestamps at every hop from `ChatClient.stream()` to the browser. Confirm that the controller returns the publisher directly with `text/event-stream` and no aggregation or blocking; then check buffering, compression, and timeouts across every reverse proxy/gateway. Separate normal completion, truncation, provider errors, and client cancellation using correlation-ID logs and metadata. Implement properly framed SSE parsing, manage backpressure and cancellation, and test both direct paths and production infrastructure.
