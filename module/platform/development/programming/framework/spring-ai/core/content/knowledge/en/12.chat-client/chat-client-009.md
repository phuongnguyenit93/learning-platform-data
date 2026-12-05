# Using stream to Receive Streaming Results

With a standard chat call, the application waits for the model to finish generating the entire answer before receiving the result. With streaming, the application receives content parts while the model is still generating. Users can start reading sooner, especially for long answers or tasks that take time to process.

Spring AI provides streaming APIs through `ChatClient`. Instead of calling `call()`, the application calls `stream()` and chooses to receive text chunks via `content()` or structured responses via `chatResponse()`. These APIs return a `Flux`, fitting Reactor and Spring WebFlux's asynchronous model.

This lesson explains how to create content streams, return results over HTTP Server-Sent Events (SSE), handle errors and stream cancellation, accumulate response chunks when persistence is needed, and test streaming behavior.

After this lesson, you will be able to:

- Distinguish a complete invocation via `call()` from a streaming invocation via `stream()`.
- Receive text chunks via `Flux<String>`.
- Receive structured responses via `Flux<ChatResponse>`.
- Stream content progressively to clients using WebFlux and SSE.
- Handle errors, timeouts, stream cancellation, and backpressure.
- Distinguish intermediate chunks from a completed answer.
- Test streaming flows without depending on fixed generated text.

## 1. How Does Streaming Work?

In non-streaming mode, the application sends a prompt and waits for the complete response. In streaming mode, the provider emits result parts over time; Spring AI turns them into items in a `Flux`.

~~~text
Non-streaming:
Application -> send prompt -> wait for model -> receive full response

Streaming:
Application -> send prompt -> receive chunk 1 -> chunk 2 -> chunk 3 -> ...
                                              -> stream completes or errors
~~~

A chunk does not necessarily correspond to exactly one token. A provider may batch multiple tokens into one data unit, or split content in its own way. Therefore, refer to them as chunks/content fragments rather than assuming each event is one token.

Overall flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Spring Boot
    participant S as Spring AI ChatClient
    participant P as Provider / Model
    C->>A: HTTP request
    A->>S: prompt().stream()
    S->>P: Send streaming prompt
    P-->>S: Chunk 1
    S-->>A: Flux item 1
    A-->>C: SSE event 1
    P-->>S: Chunk 2
    S-->>A: Flux item 2
    A-->>C: SSE event 2
    P-->>S: Final chunk
    S-->>A: Final Flux item
    A-->>C: Final SSE event
    P-->>S: Done
    S-->>A: Complete signal
    A-->>C: Close response
~~~

Streaming reduces the wait time before the user sees the first content. It does not necessarily shorten total generation time; the model still needs time to generate the full answer.

## 2. Distinguishing `call()` and `stream()`

The two invocation modes serve different user experiences:

| API | Common Return Type | When Appropriate |
|---|---|---|
| `call().content()` | `String` | Only the complete text content is needed. |
| `call().chatResponse()` | `ChatResponse` | Generations and metadata are needed after the model finishes. |
| `stream().content()` | `Flux<String>` | Incremental text is desired. |
| `stream().chatResponse()` | `Flux<ChatResponse>` | Structured response fragments and per-event metadata need to be processed. |

Standard call example:

~~~java
String answer = chatClient.prompt()
    .user("Explain Spring AI ChatClient.")
    .call()
    .content();
~~~

Streaming example:

~~~java
Flux<String> chunks = chatClient.prompt()
    .user("Explain Spring AI ChatClient.")
    .stream()
    .content();
~~~

The main differences are the return type and when the application receives content. `call()` fits when results must be processed as one complete unit. `stream()` fits when forwarding parts to a UI or processing a stream over time.

## 3. Receiving Content via `stream().content()`

`content()` is the simple choice when the application only needs text:

~~~java
public Flux<String> streamAnswer(
        ChatClient chatClient,
        String question) {

    return chatClient.prompt()
        .system("""
            You are a technical assistant.
            Reply in English, clearly and point by point.
            """)
        .user(question)
        .stream()
        .content();
}
~~~

This method returns a `Flux<String>`. Each element holds a content fragment received from the stream. The client can display these fragments sequentially to produce a progressive typing effect.

Do not call `subscribe()` inside a service just to kick off a stream and return another result. Return the `Flux` to the caller so the framework manages subscription, completion signals, errors, and cancellation. Likewise, never call `block()` inside a WebFlux processing flow because doing so turns an asynchronous call into a synchronous wait.

### 3.1. Accumulating Chunks into One String

Sometimes an application still needs the full content, such as persisting the answer after generation finishes. You can collect the chunks:

~~~java
Mono<String> completeAnswer = chatClient.prompt()
    .user("Write a short guide on Spring AI.")
    .stream()
    .content()
    .collectList()
    .map(chunks -> String.join("", chunks));
~~~

This still consumes data from the streaming API, yet emits a single string only after the stream completes. It is useful when a complete copy must be stored, though it no longer delivers progressive content to the user in the final step.

If you need to both display chunks and persist the full text, use appropriate Reactor operators to observe and accumulate data within the same pipeline. Avoid sharing a mutable `StringBuilder` across multiple requests; each subscription needs its own isolated state.

## 4. Receiving `ChatResponse` as a Stream

When more than plain text is required, use `stream().chatResponse()`:

~~~java
Flux<ChatResponse> responses = chatClient.prompt()
    .user("Explain how ChatModel works.")
    .stream()
    .chatResponse();
~~~

Each element is a `ChatResponse` corresponding to an event/response chunk. Depending on the provider, the generation may hold a text fragment, metadata, or other data. You can extract text when generation and output exist:

~~~java
Flux<String> chunks = responses
    .mapNotNull(response -> {
        Generation generation = response.getResult();
        if (generation == null || generation.getOutput() == null) {
            return null;
        }
        return generation.getOutput().getText();
    })
    .filter(text -> !text.isBlank());
~~~

This example illustrates extracting text and skipping events without text. In a real application, do not discard needed metadata; handle usage, finish reason, or provider details separately when present. Some metadata appears only on the final event or is unsupported by the provider during streaming.

Choose `content()` when only text strings are needed. Choose `chatResponse()` when you need to preserve response structure, inspect generations, or read metadata. Do not assume every event holds full information like the final response in `call()` mode.

## 5. Returning Streams Over HTTP with Server-Sent Events

Server-Sent Events (SSE) is a common way for servers to push one-way events to browsers over HTTP. With Spring WebFlux, a controller can return a `Flux` and declare media type `text/event-stream`.

The controller example below assumes the application runs on Spring WebFlux, typically via `spring-boot-starter-webflux`.

Minimal controller example:

~~~java
@RestController
@RequestMapping("/api/chat")
public class ChatStreamController {

    private final ChatClient chatClient;

    public ChatStreamController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping(
        value = "/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestParam String message) {
        return chatClient.prompt()
            .user(message)
            .stream()
            .content();
    }
}
~~~

The controller returns the `Flux` directly so WebFlux turns its elements into streaming response data. Do not spawn threads manually to write parts to the response when the framework already manages the reactive stream.

To distinguish content events from error events, you can return `ServerSentEvent<String>`:

~~~java
@GetMapping(
    value = "/stream-events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE
)
public Flux<ServerSentEvent<String>> streamEvents(
        @RequestParam String message) {

    return chatClient.prompt()
        .user(message)
        .stream()
        .content()
        .map(chunk -> ServerSentEvent.builder(chunk)
            .event("chunk")
            .build())
        .onErrorResume(error -> {
            log.warn("Chat stream failed", error);
            return Flux.just(
                ServerSentEvent.builder(
                    "Unable to complete the response. Please try again."
                ).event("stream-error").build()
            );
        });
}
~~~

This example emits a safe `stream-error` event if the stream fails. In production, decide clearly whether the response should terminate after an error event or use a structured event format with an error code and request ID. Never send stack traces, API keys, or sensitive details to clients.

SSE is a one-way stream from server to client. If the UI needs to send new messages or perform continuous two-way actions, the client can send separate HTTP requests per turn; WebSocket is another option when true continuous bidirectional communication is needed.

## 6. Consuming SSE on the Browser

For a simple GET endpoint, the browser can use `EventSource`:

~~~javascript
const source = new EventSource("/api/chat/stream?message=" +
  encodeURIComponent("Explain Spring AI"));

source.onmessage = (event) => {
  appendText(event.data);
};

source.onerror = () => {
  source.close();
};
~~~

If the server names events such as `chunk` and `stream-error`, the client can subscribe by event name. Using `stream-error` distinguishes application stream errors from the `error` event that `EventSource` uses to signal connection state:

~~~javascript
source.addEventListener("chunk", (event) => {
  appendText(event.data);
});

source.addEventListener("stream-error", (event) => {
  showStreamError(event.data);
  source.close();
});
~~~

This snippet illustrates browser consumption. When prompts must be sent in a POST body or custom auth headers are needed, standard `EventSource` has method and header limitations; you can use `fetch()` to read the response stream or an SSE library that supports request configuration. Never place provider API keys in client-side JavaScript.

## 7. Handling Errors During Streaming

Errors can happen before the first chunk or after the client has already received partial content. Common causes include:

- Invalid or expired credentials.
- Provider rate limits, quotas, or concurrent request limits.
- Timeouts, network failures, or closed connections.
- Model does not support the requested feature or parameter.
- Client disconnects before the model finishes.
- Response conversion errors or errors inside the Reactor pipeline.

You can handle errors with Reactor operators:

~~~java
public Flux<String> streamWithErrorHandling(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .onErrorMap(error ->
            new ChatStreamException("Unable to generate response", error)
        );
}
~~~

At the HTTP layer, map errors to an appropriate event or status code. If an error occurs before streaming starts, the server can return a normal HTTP error. Once response headers and the first chunk have been sent, the initial HTTP status can no longer be changed; use an event protocol to signal the error and close the stream.

Do not automatically retry every error. If partial content was already emitted and you retry the whole request, the user may receive duplicate content or two different answers concatenated together. Retry only when you can confirm no data was emitted yet, or when the client supports attempt IDs and replaces partial content.

## 8. Stream Cancellation and Handling Client Disconnects

Users may close the page, switch conversations, or press stop while the model is generating. When a subscription is canceled, Reactor propagates the cancel signal upstream through the pipeline; whether the underlying provider request stops depends on the specific integration and protocol.

Applications should:

- Not hold onto resources or subscriptions after the client disconnects.
- Not keep writing data to a closed response.
- Record `cancelled` status separately from `completed` and `failed`.
- Release semaphores, concurrency slots, or per-request resources.
- Verify the cancellation behavior of the active provider instead of assuming the model always halts immediately.

On the client side, calling `EventSource.close()` or aborting a fetch reader stops receiving data. The server/framework handles the disconnect; a service should not create a detached subscription outside the request lifecycle.

## 9. Backpressure, Timeouts, and Concurrency Limits

`Flux` supports Reactor's backpressure model: subscribers can regulate how many items they request. However, emission speeds across providers, adapters, and transports may differ, and some layers buffer data. Measure actual behavior under rising load.

Operational practices:

1. Cap concurrent streams according to provider quotas and capacity.
2. Set connection and overall timeouts suited to the task.
3. Bound prompt lengths and output tokens to prevent abnormally long streams.
4. Track time to first chunk, inter-chunk latency, and total duration.
5. Apply per-user or per-tenant rate limits.
6. Release resources on completion, error, or cancellation.
7. Check whether proxies or load balancers buffer or time out, breaking streaming behavior.

Avoid arbitrarily adding `publishOn` or large buffers just to mask consumer speed issues. Those operators alter scheduling and memory consumption. Tune them only after observing the pipeline and identifying the bottleneck.

## 10. Persisting Answers After Stream Completion

If conversation content needs to be persisted, mark an answer as complete only after the stream emits its completion signal. A stream that errors after a few chunks is not a successful answer.

Example accumulating and saving after completion:

~~~java
public Mono<String> generateAndStore(
        String conversationId,
        String question) {

    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .collectList()
        .map(chunks -> String.join("", chunks))
        .flatMap(answer ->
            conversationStore.appendAssistantMessage(
                conversationId, answer
            ).thenReturn(answer)
        );
}
~~~

`conversationStore` is an application-defined persistence service. This example waits for the stream to finish before writing one assistant message. In a real system, verify conversation ownership before persisting, handle empty answers, and prevent duplicate writes if the client retries.

If partial progress must be persisted, use explicit statuses such as `IN_PROGRESS`, `COMPLETED`, `FAILED`, or `CANCELLED`. On failure or cancellation, keep a marker showing the content is partial so subsequent turns do not mistake it for a complete reply.

## 11. Tool Calling and Structured Output While Streaming

Text streaming works well for progressive display. However, not all outputs should be treated as plain text strings:

- Tool calls may be emitted through metadata or dedicated structures; do not execute anything merely because a text fragment looks like JSON.
- Structured output may be invalid until the entire response has arrived.
- Partially generated JSON can miss closing braces or required fields.
- Multimodal content can have data types other than text chunks.

If the model produces a tool call, wait for and process the tool call structure according to the Spring AI/provider API, validating tool name, arguments, and permissions before execution. Never trigger sensitive actions based on an incomplete chunk.

For JSON or DTOs, generally accumulate the full response before parsing and validating. To show progress during generation, emit separate status events while keeping structural validation at the end.

## 12. Security for Streamed Content

Progressively displayed content must still be treated as untrusted data:

- Escape content when inserting into the DOM; never assign chunks directly to `innerHTML`.
- Never execute code, SQL, or commands generated by the model.
- Do not include credentials or sensitive data in prompts unless necessary.
- Apply task-appropriate moderation/validation before or during content emission.
- Consider buffering a slice of content if inspection is needed prior to display.
- Do not log full streams if content could contain personal data.

Moderation after the entire response arrives cannot stop the user from seeing the earliest chunks. For tasks with strict content-control requirements, design incremental checking or delay display until enough content is available for moderation.

## 13. Testing Streaming

Unit tests should focus on pipeline behavior:

- Chunks are emitted in the expected order.
- Content accumulates properly when the stream completes.
- Mid-stream errors propagate or map properly.
- Client cancellation is handled and resources are released.
- An empty stream does not cause the service to persist a fake answer.
- Errors are never treated as successful content.

Example using `StepVerifier` to test a `Flux` returned by a service:

~~~java
StepVerifier.create(service.streamAnswer("Good morning"))
    .expectNext("Good ")
    .expectNext("morning")
    .verifyComplete();
~~~

This test assumes the service is configured to emit two fixed chunks from a mock or fake `ChatClient`. Do not call a real model in this unit test.

Testing errors:

~~~java
StepVerifier.create(service.streamWithErrorHandling("Question"))
    .expectError(ChatStreamException.class)
    .verify();
~~~

Integration tests can use a real provider to verify streaming configuration and HTTP SSE end-to-end. Because content is non-deterministic and chunk boundaries can vary, do not assert that a model always emits an exact chunk count or fixed split strings. Verify that the response carries data, the stream terminates cleanly, errors surface properly, and the final content satisfies business criteria.

## 14. Observing and Diagnosing Streams

Useful metrics include:

| Metric | Meaning |
|---|---|
| Time to first chunk | Time from request arrival until the first chunk is emitted. |
| Inter-chunk delay | Interval between consecutive chunks. |
| Stream duration | Total duration of the stream. |
| Chunks received | Number of content fragments received. |
| Completion/cancellation/error count | Counts of completed, canceled, or failed streams. |
| Token usage | Usage reported by the provider, when available. |
| Concurrent streams | Number of simultaneously active streams. |

Include request ID and model/provider in logs for traceability. Do not log API keys, access tokens, or full user content unless necessary and properly protected.

When a stream is slow, check provider connection time, time to first chunk, inter-chunk intervals, proxy buffering, and client consumption rate. When a stream drops mid-way, check timeouts, disconnects, provider limits, and Reactor pipeline errors.

## 15. Common Issues and Fixes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Client receives data only after model finishes | Using `call()`, `collectList()`, or a proxy buffering the response. | Use `stream()` and inspect transport/proxy configuration. |
| Controller returns a single string instead of a stream | Called `block()` or collected results before returning. | Return `Flux` directly from the WebFlux endpoint. |
| Stream ends with no answer | Model/provider returned empty content or failed before the first chunk. | Inspect responses, error logs, and empty-stream branches. |
| Duplicate content after retry | Retried the full request after already emitting partial output. | Avoid blind retries; manage attempt IDs and partial state. |
| Incomplete answer persisted | Wrote chunks without tracking terminal stream state. | Mark `COMPLETED` only when the `Flux` completes. |
| Client closes connection yet request keeps running | Cancellation did not propagate to provider or a detached subscription exists. | Inspect the cancellation chain and integration behavior. |
| SSE does not distinguish chunks from errors | Emitting only default text events. | Use explicit event names or typed payloads. |

## 16. Hands-On Exercise

Build a streaming chat endpoint with Spring Boot:

1. Create a `ChatClient` from `ChatClient.Builder`.
2. Write a service returning `Flux<String>` using `stream().content()`.
3. Create a WebFlux endpoint with `produces = text/event-stream`.
4. Write an SSE client that appends chunks into an escaped display area.
5. Add a dedicated error event and never send stack traces to the browser.
6. Close the connection mid-stream and observe cancellation.
7. Add chunk accumulation so assistant messages are persisted only after stream completion.
8. Test chunk ordering, errors, and completion with `StepVerifier`.
9. Record time to first chunk, total duration, and concurrent stream counts.

Compare the experience of `call().content()` versus `stream().content()` on the same question. Note time to first content, total duration, and behavior when the client disconnects.

## 17. Key Takeaways

- `call()` returns results after completion; `stream()` emits incremental results through a `Flux`.
- `stream().content()` fits when only text fragments are needed.
- `stream().chatResponse()` fits when response structure and metadata are needed.
- A chunk is not necessarily a single token or a complete sentence.
- WebFlux can return `Flux` directly over SSE with `text/event-stream`.
- Do not call `block()` or manually `subscribe()` inside a streaming request service.
- Handle errors, timeouts, cancellation, and backpressure as distinct states.
- Persist complete answers only when the stream emits its complete signal; mark output partial on error or cancellation.
- Never execute tool calls or parse structured output from incomplete chunks.
- Test stream behavior and state transitions instead of relying on fixed chunk counts or fixed wording.
