# Receiving ChatResponse Streams and Metadata

Streaming allows an application to receive responses from a model incrementally instead of waiting for the entire answer to complete. In Spring AI, `ChatModel.stream(Prompt)` and `ChatClient` with `.stream()` provide response streams based on Reactor `Flux`. If you only need content for display, the application can receive text segments; if you need to track generations and metadata, receive `ChatResponse` elements.

The key thing to understand is that a streaming flow can emit multiple partial responses. Each part may contain new content, while metadata such as usage or finish reason may only appear in a final part or may not be provided by the provider. The application should not assume every chunk contains complete metadata or that every call emits the same number of chunks. Treat the stream as a sequence of events that may terminate normally, fail mid-stream, or be cancelled.

## 1. How Streaming Differs from Synchronous Calls

With a synchronous call, the application waits for the model to finish before receiving a `ChatResponse`. With streaming, the application receives multiple response parts over time. This enables the UI to display content earlier and allows tracking the generation process.

| Call Style | Return Shape | Characteristics |
|---|---|---|
| `ChatModel.call(Prompt)` | A single `ChatResponse` | Receives the result after the call finishes |
| `ChatModel.stream(Prompt)` | `Flux<ChatResponse>` | Receives partial responses and accompanying metadata if available |
| `ChatClient.call().content()` | A single `String` | Retrieves the final content via a convenient API |
| `ChatClient.stream().content()` | `Flux<String>` | Receives text parts for progressive display |
| `ChatClient.stream().chatResponse()` | `Flux<ChatResponse>` | Receives partial responses to read generations and metadata |

Streaming does not guarantee the model generates faster or produces better answers. It changes how the application receives and forwards data. Latency to the first chunk, intervals between chunks, and total completion time depend on the model, provider, network, and prompt size.

## 2. Data Flow from ChatClient to the Client Application

A streaming flow typically goes through the following steps:

1. The service builds a `Prompt` from system/user messages and required context.
2. `ChatClient` or `ChatModel` invokes the provider in streaming mode.
3. The provider returns events or chunks according to its protocol.
4. The provider integration converts those events into Spring AI `ChatResponse` objects.
5. The application reads text and metadata from each response.
6. The controller converts the content into an HTTP/SSE stream for the client or passes it to another consumer.
7. Upon completion, the application closes the stream and releases resources.

```mermaid
flowchart TD
    A[Prompt] --> B[ChatClient.stream or ChatModel.stream]
    B --> C[Provider streaming API]
    C --> D[Provider integration]
    D --> E[Flux<ChatResponse>]
    E --> F[Read generation and metadata]
    F --> G[Flux<String> or application events]
    G --> H[HTTP SSE / UI / consumer]
    E --> I[Complete, error, or cancel]
```

`Flux` is a reactive publisher that can emit 0 to many elements, then complete or emit an error. Do not treat each element as an independent answer; multiple elements combine into a single response.

## 3. Receiving Text Segments with `stream().content()`

If the UI only needs to display content as it is generated, `content()` is the concise API:

```java
Flux<String> chunks = chatClient.prompt()
        .system("You are a Spring Boot assistant. Answer clearly in English.")
        .user("Explain the lifecycle of a Spring Bean step by step.")
        .stream()
        .content();
```

Each `String` element represents the content segment emitted at that point. It can be forwarded directly to a WebFlux controller or a reactive consumer.

```java
@GetMapping(value = "/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<String> streamAnswer(@RequestParam String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content();
}
```

This illustrative controller uses Spring WebFlux. For Spring MVC, choose a streaming integration compatible with your stack. Do not return `Flux` from a blocking MVC application and assume every intermediate layer preserves streaming behavior.

`content()` is convenient, but it does not provide full metadata for each response. If you need usage, finish reason, model, or generation details, use `chatResponse()`.

## 4. Receiving `Flux<ChatResponse>` with ChatClient

When you need to observe each response part, use `.stream().chatResponse()`:

```java
Flux<ChatResponse> responses = chatClient.prompt()
        .user("Write an explanation with an example of constructor injection in Spring.")
        .stream()
        .chatResponse();
```

Each `ChatResponse` element can contain the current generation and metadata provided by the provider integration at that moment. To read the text portion:

```java
Flux<String> textChunks = responses
        .map(response -> {
            Generation generation = response.getResult();
            if (generation == null || generation.getOutput() == null) {
                return "";
            }
            String text = generation.getOutput().getText();
            return text == null ? "" : text;
        })
        .filter(text -> !text.isEmpty());
```

This example extracts text from the generation when present. In real code, you may also need to inspect other output types such as tool calls or messages with media depending on the capabilities used. Do not assume every partial response has non-empty text.

## 5. Receiving Streams Directly from ChatModel

If the service has already built a `Prompt` and wants to use the model abstraction directly, call `ChatModel.stream(prompt)`:

```java
Prompt prompt = new Prompt(List.of(
        new SystemMessage("You are a Java assistant. Answer in English."),
        new UserMessage("Explain interfaces and provide a short example.")
));

Flux<ChatResponse> responseStream = chatModel.stream(prompt);
```

This API is suitable when the application needs model-level control over prompts, messages, or options. `ChatClient` is usually more convenient for business services needing a fluent API, default system messages, advisors, or built-in result readers.

Both approaches bring the response stream into Reactor. Choose one based on your application's architectural boundaries; there is no need to route through `ChatClient` if the service already holds a `ChatModel` and only needs to stream directly.

## 6. Reading Generation and Output from Each ChatResponse

`ChatResponse` is Spring AI's response structure. For regular chat, a response may contain a `Generation`; the generation contains an output in the form of an `AssistantMessage` and generation-specific metadata if present.

```java
responses.doOnNext(response -> {
    Generation generation = response.getResult();
    if (generation == null) {
        return;
    }

    AssistantMessage output = generation.getOutput();
    if (output != null && output.getText() != null) {
        // Forward the new text segment to the appropriate consumer.
    }
});
```

In streaming, the output usually represents the content emitted at the current moment. Do not concatenate the full text if an adapter emits cumulative content rather than deltas; understand the semantics of the provider integration and verify with integration tests. For many providers, chunks are incremental, but do not apply this assumption to every implementation without verification.

If the application needs to support multiple generations, use the corresponding generation list API. Do not assume `getResult()` is always sufficient for every mode or provider.

## 7. Reading ChatResponse Metadata

In addition to content, `ChatResponse` can carry overall metadata. Metadata can typically include the model ID, usage, finish reason, or technical information returned by the provider. Some fields are only available when the response completes; some providers do not send them during streaming.

```java
Flux<ChatResponse> responseStream = chatClient.prompt()
        .user("Summarize dependency injection in Spring.")
        .stream()
        .chatResponse();

responseStream.doOnNext(response -> {
    ChatResponseMetadata metadata = response.getMetadata();
    if (metadata == null) {
        return;
    }

    // Read the metadata fields supported by the current provider/version.
    Usage usage = metadata.getUsage();
    String modelId = metadata.getModel();
});
```

This snippet illustrates common metadata APIs in Spring AI; check exact accessors and types for your installed version. `usage` or `model` may be absent in early chunks, missing in intermediate chunks, or unsupported by the provider. Do not assume every element contains a complete copy of metadata.

### 7.1. Usage and Tokens

Usage may describe input tokens, output tokens, or total usage as provided by the provider. With streaming, the provider might send usage in the final event, via a separate response metadata object, or omit it if the endpoint does not support it.

If the application tracks costs, you should:

- Only record usage when the provider actually returns it.
- Distinguish final usage from estimated figures.
- Avoid adding the same usage metadata repeatedly across multiple chunks.
- Determine units and calculation rules per provider/model.
- Handle cases where the stream ends without usage.

Do not assign zero for missing usage, because zero means zero tokens were measured as used, whereas missing means no data was available.

### 7.2. Finish Reason

The finish reason indicates why generation ended, if provided by the provider. For example, it may indicate normal completion, hitting the output limit, or stopping on a stop sequence. Names and mappings of reasons can vary across providers.

With streams, the finish reason may only appear in the final element. If you need to detect truncated content, read end-of-stream metadata when available and combine it with structural/completeness checks on the result. Do not infer completion solely from the fact that the client received some text.

## 8. Distinguishing Content Chunks from End-of-Stream Metadata

A response stream may emit many elements containing text but only one final element containing completion info or usage. Some providers also send metadata separately after the text. Therefore, stream processing should be divided into:

1. **During the stream:** forward new content, preserve ordering, and track timing and status.
2. **When the stream completes:** record final metadata if available, close the call state, and save the complete result.
3. **On error:** log the error type, stop sending content, and mark the result as incomplete.
4. **On cancellation:** release the subscription and resources, and do not assume the model finished generating.

Do not use an empty chunk as an end-of-stream signal unless a specific protocol defines it that way. In Reactor, the complete signal is the stream termination event; an error is a separate terminal signal.

## 9. Combining Chunks into Complete Content

If the application needs to save the full answer after the stream completes, it can accumulate the text parts. For example:

```java
Mono<String> fullAnswer = chatClient.prompt()
        .user("Explain how Spring manages beans.")
        .stream()
        .content()
        .collect(Collectors.joining());
```

`collect(joining())` only emits the complete string after the stream completes. If the stream fails mid-way, the `Mono` errors and no complete answer is produced. If you need both to display each chunk and save the final result, use a service that manages both the stream and an accumulator; avoid subscribing twice to a cold publisher because that can trigger two requests to the provider.

If chunks contain structured data or multiple content types, do not concatenate strings blindly. Use the appropriate API to aggregate messages/parts according to the format provided by Spring AI/provider.

## 10. Returning Streams via Server-Sent Events

A common way to push text to browsers is Server-Sent Events (SSE). Spring WebFlux can return `Flux<ServerSentEvent<T>>`:

```java
@GetMapping(value = "/chat/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<String>> streamEvents(@RequestParam String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .map(chunk -> ServerSentEvent.builder(chunk)
                    .event("token")
                    .build());
}
```

Each chunk is sent as a `token` event. The client can concatenate events in order to display the answer. If you need to send end-of-stream metadata, define a separate event—for example, `complete`—with sanitized fields. Do not send the entire `ChatResponseMetadata` to the client if it contains internal information or unnecessary data.

### 10.1. Reporting Errors in SSE

Once an HTTP stream starts, the status code has usually already been sent. If the provider fails mid-stream, the application can send an error event with a safe message or close the connection according to the product's protocol.

```java
Flux<ServerSentEvent<String>> events = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .map(chunk -> ServerSentEvent.builder(chunk).event("token").build())
        .onErrorResume(error -> Flux.just(
                ServerSentEvent.builder("Unable to complete the response.")
                        .event("error")
                        .build()));
```

Do not put exception messages, internal URLs, API keys, or raw provider payloads into the error event. Log sanitized details on the server for investigation.

## 11. Backpressure, Cancellation, and Client Disconnect

`Flux` supports backpressure at the Reactor layer, but the ability to apply backpressure to the model/provider depends on the underlying adapter and protocol. If a client receives slowly, the application must avoid unboundedly accumulating chunks in memory.

Items to design for:

- Limit concurrent streams per user or tenant.
- Set appropriate overall timeouts and time-to-first-chunk timeouts.
- Cap buffers and response sizes.
- Handle client disconnects and cancellation.
- Release subscriptions, connections, and resources upon termination.
- Track streams cancelled before completion.

You can use `doFinally` to observe termination signals:

```java
Flux<String> chunks = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doFinally(signalType -> {
            // Record COMPLETE, ERROR, or CANCEL using sanitized metrics.
        });
```

When a user closes the page, WebFlux can cancel the downstream subscription. Whether the upstream request stops depends on the provider integration; test this in practice and do not assume the provider definitely cancelled generation. Use time and concurrency limits to protect resources even if upstream does not stop immediately.

## 12. Error Handling and Retries in Streaming

Streaming can fail before the first chunk or after partial content has been sent. Common error categories:

- Invalid credentials or missing permissions.
- Model/endpoint does not support streaming.
- Invalid request or context limit exceeded.
- Rate limit or quota.
- Timeout, connection loss, or provider 5xx errors.
- Event decoding or response conversion errors in the adapter.
- Client cancellation or downstream connection closed.

Retries must be considered carefully. If an error happens before sending data to the client, bounded retries with backoff may be used when errors are transient and the request is suitable. If part of the answer has already been sent, automatically restarting the stream can cause the client to receive duplicate content or two answers concatenated together. In that case, it is usually better to end the stream with an error state and have the client start a new turn per product policy.

Do not retry authentication errors, malformed requests, or unsupported capabilities. For tool calling with side effects, ensure idempotency and action controls before execution.

## 13. Testing Streaming and Metadata

Separate unit tests and integration tests:

1. **Service unit tests:** use `Flux.just(...)`, `Flux.error(...)`, or a fake publisher to verify the service forwards chunks, handles errors, and completes.
2. **Aggregation tests:** verify chunks are concatenated in order and mid-stream errors are not treated as complete results.
3. **Metadata tests:** verify usage/finish reason fields when present and safe handling when absent.
4. **Web layer tests:** verify the endpoint returns the right content type, event names, and data order.
5. **Cancellation tests:** cancel the subscription and verify cleanup at the application layer.
6. **Provider integration tests:** call a real model to verify the streaming endpoint and metadata provided by the provider.

Example testing a text stream with Reactor `StepVerifier`:

```java
Flux<String> fakeChunks = Flux.just("Spring ", "AI ", "streaming");

StepVerifier.create(fakeChunks)
        .expectNext("Spring ")
        .expectNext("AI ")
        .expectNext("streaming")
        .verifyComplete();
```

This is a unit test using a mocked publisher; it does not prove a real provider supports streaming. Integration tests should run separately with managed credentials, bounded quotas, and a specific model ID.

Do not assert a fixed chunk count. Providers may split content differently depending on timing or response length. Check ordering, combined content, terminal state, and latency criteria rather than matching chunk boundaries.

## 14. Observing Streaming in Runtime Environments

Useful metrics:

- Counts of streams started, completed, errored, and cancelled.
- Time to first chunk (time to first token/chunk).
- Total stream duration and inter-chunk intervals.
- Bytes or characters emitted.
- Provider/model ID and prompt version.
- End-of-stream usage metadata when available.
- Timeout, rate limit, and error rates by category.

Do not put prompt/response content, sensitive conversation IDs, or API keys into metric labels. Logs should use correlation IDs, status, and sanitized information. If storing content for evaluation, apply appropriate access controls and retention policies.

End-of-stream metadata is not always available. When the provider does not return usage or finish reason, record it as unavailable rather than guessing. Do not sum usage repeatedly per chunk if the metadata represents a final total.

## 15. Security When Forwarding Partial Content

Streaming causes content to be sent to the user before the entire answer is complete. This has several implications:

- You cannot easily recall already-sent content if a violation is detected at the end.
- Do not stream unverified output directly into command execution or systems with side effects.
- For sensitive data, determine whether the full response must be checked beforehand or if chunk-level filtering policies are required.
- Do not stream internal reasoning or private metadata unless the application has an explicit intent and clear policy.
- Apply rate limits and quotas because a long-open stream still consumes resources.

If business rules require moderating the entire content before display, direct streaming may not be suitable. You can accumulate the result, inspect it, and then return the whole response; this increases wait time but allows control before releasing content.

## 16. Hands-On Exercise: Streaming Endpoint with Metadata

Build an endpoint that lets users ask about Spring Boot and receive answers as a stream:

1. Use `ChatClient.stream().chatResponse()` to receive `Flux<ChatResponse>`.
2. Extract text from generations when present and convert them into `token` events.
3. Monitor response metadata; record usage/model/finish reason only when provided by the provider.
4. When the stream completes, send a `complete` event containing sanitized status if needed by the product.
5. On error, send a generic `error` event and log sanitized details on the server.
6. Handle cancellation when the client closes the connection and release resources.
7. Limit duration, concurrent streams, and output length.
8. Write unit tests for chunks, completion, error, and cancellation; write separate integration tests for a real provider.
9. Measure time to first chunk and total stream time across a representative set of prompts.

The exercise is complete when the client receives content in order, the server distinguishes content from metadata, error/cancel flows are handled cleanly, and the application does not leak sensitive data in logs.

## 17. Self-Assessment Checklist

- [ ] I distinguish synchronous calls from `ChatModel.stream()` and `ChatClient.stream()`.
- [ ] I know when to use `.content()` and when to use `.chatResponse()`.
- [ ] I read generation/output from each `ChatResponse` without assuming every chunk always has text.
- [ ] I understand metadata may only appear at the end or may not be supported by the provider.
- [ ] I handle missing usage and finish reasons without fabricating values.
- [ ] I know how to combine chunks into complete content when needed.
- [ ] I return streaming via WebFlux/SSE and handle errors after the response has started.
- [ ] I manage backpressure, timeouts, cancellation, and client disconnects.
- [ ] I do not blindly retry after partial content has already been emitted.
- [ ] I have unit tests, web layer tests, and integration tests for streaming.
- [ ] I observe latency, stream status, and usage without exposing sensitive content.

After completing this checklist, you can receive `ChatResponse` streams, read content and metadata incrementally, forward streams to clients, and properly handle completion, error, and cancellation scenarios.
