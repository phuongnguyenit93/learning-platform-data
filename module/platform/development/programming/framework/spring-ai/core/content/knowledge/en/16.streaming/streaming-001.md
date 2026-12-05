# Differences Between Full Responses and Streaming Responses

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between a synchronous call that returns a complete `ChatResponse` and a streaming call that returns data over time.
- Use `ChatClient.call()` and `ChatClient.stream()` in Spring AI.
- Understand the role of `Flux<String>` and `Flux<ChatResponse>` in response streams.
- Design an HTTP endpoint to send incremental content to clients.
- Handle completion, mid-stream errors, connection cancellation, backpressure, and saving the final result.
- Choose the appropriate mode based on user experience, required metadata, and operational requirements.

## Two Ways to Receive Responses from a Model

When an application sends a prompt to a chat model, there are two common ways to receive the result.

**Full response (blocking/full response):** the application waits for the call to finish and then receives a single `ChatResponse`. At that point, it can read the generation, assistant message, text content, and metadata returned by the provider. This approach is suitable when business logic needs the entire result before processing or returning the HTTP response.

**Streaming response (streaming):** the application receives parts of the content while the model is still generating the answer. Spring AI represents the stream using a reactive API, typically `Flux`. The client can display each part as soon as it arrives instead of waiting for the model to finish.

Both approaches can use the same `ChatModel` and the same prompt. The main difference lies in how data is emitted and how the application handles the response lifecycle.

## Full Responses with `call()`

With `ChatModel`, calling `call(Prompt)` returns a `ChatResponse` after the request completes:

```java
Prompt prompt = new Prompt(
    new UserMessage("Briefly explain what Spring AI is.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

With `ChatClient`, you can retrieve the content directly:

```java
String answer = chatClient.prompt()
    .user("Briefly explain what Spring AI is.")
    .call()
    .content();
```

If you need metadata or the list of generations, retrieve the full `ChatResponse`:

```java
ChatResponse response = chatClient.prompt()
    .user("List three benefits of Spring AI.")
    .call()
    .chatResponse();
```

In this mode, the service typically processes the result after the model finishes its generation turn. For example, the application can validate structured output, save a summary, or construct a response DTO before returning it to the client.

### Full Response Processing Flow

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Spring Boot Service
    participant S as Spring AI
    participant M as Chat Model
    C->>A: Send question
    A->>S: call(prompt)
    S->>M: Send prompt
    Note over M: Model generates full content
    M-->>S: Complete result
    S-->>A: ChatResponse
    A->>A: Validate and create DTO
    A-->>C: Return complete response
```

The advantage of this approach is that it is easy to process as a single unit of data: the application can inspect the response, read usage and finish metadata, and then decide whether to return the result. In return, the user must wait until the model finishes before seeing the answer.

## Streaming with `stream()`

`ChatClient` provides `stream()` to receive data over time. When only text chunks are needed, use `.content()`:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Explain Spring AI and provide an example of using ChatClient.")
    .stream()
    .content();
```

`Flux<String>` is a Project Reactor publisher that can emit multiple strings over time. Each element is a piece of content that the adapter forwards from the response stream. A chunk does not necessarily correspond to a word, a sentence, or an exact model token. Chunk boundaries depend on the provider, transport protocol, and adapter.

If you need response objects instead of just text, use `.chatResponse()`:

```java
Flux<ChatResponse> responseEvents = chatClient.prompt()
    .user("List the steps to integrate Spring AI into an application.")
    .stream()
    .chatResponse();
```

A `ChatResponse` stream may contain incremental generations and metadata depending on how the provider delivers them. Do not assume each element in `Flux<ChatResponse>` is an independent complete response like the result of `call()`.

At the lower-level API, `StreamingChatModel` also provides the `stream(Prompt)` method returning a `ChatResponse` stream in Spring AI versions that support this API. Use the exact abstraction and package for your project's release.

## Comparing the Two Modes

| Criterion | Full Response | Streaming |
|---|---|---|
| `ChatClient` API | `.call()` | `.stream()` |
| Common return type | `ChatResponse` or `String` via `.content()` | `Flux<ChatResponse>` or `Flux<String>` |
| When content is received | After the generation turn completes | Incrementally as data arrives |
| User experience | Wait, then receive the answer | Can display content progressively |
| Business processing | Easy to validate the entire result before returning | Must handle both already-sent parts and potential subsequent errors |
| Metadata | Usually read from the final response | May arrive in the final event or depend on the provider |
| Request cancellation | Cancels the pending call via client/runtime mechanism | Can cancel the subscription and request stopping the upstream stream if supported by the adapter |
| HTTP integration | Standard JSON response | Typically uses Server-Sent Events or an equivalent streaming mechanism |
| Best suited for | Classification, extraction, tasks requiring a complete object | Interactive chat, long explanations, content needing early display |

Streaming does not make the model generate faster by itself. It allows users to receive the first part earlier when the provider supports emitting incremental data. Total model completion time still depends on the model, prompt, network, and provider limits.

## Streaming Requires Support Across Related Layers

For streaming to work end-to-end, multiple components must coordinate:

1. The model/runtime must be capable of emitting content incrementally.
2. The provider API must offer a streaming endpoint or protocol for that request.
3. The Spring AI adapter must support mapping the protocol into a reactive stream.
4. The service must return or forward a `Flux` instead of waiting to collect all content.
5. The HTTP server and client must support incremental data transfer.

Simply calling `.stream()` cannot add streaming to a model or endpoint that does not support it. Before implementing, verify that the model, provider, adapter, and Spring AI version support streaming for the type of request being used.

## Exposing Streaming via a REST API

A service can return `Flux<String>` directly:

```java
@Service
public class AiChatService {

    private final ChatClient chatClient;

    public AiChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public Flux<String> streamAnswer(String question) {
        return chatClient.prompt()
            .user(question)
            .stream()
            .content();
    }
}
```

A controller can expose the stream as Server-Sent Events (SSE):

```java
@RestController
@RequestMapping("/api/ai")
public class AiChatController {

    private final AiChatService aiChatService;

    public AiChatController(AiChatService aiChatService) {
        this.aiChatService = aiChatService;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam String question) {
        return aiChatService.streamAnswer(question);
    }
}
```

With SSE, the server sends consecutive events over the same HTTP connection. The client can read each event and concatenate the content for display. If typed events are needed, you can return `Flux<ServerSentEvent<String>>` and attach an event name or ID according to the API contract.

For long questions or questions containing sensitive data, consider using `POST` instead of placing the entire prompt in the query string. Query strings can appear in access logs, browser history, or proxy systems.

## Distinguishing Chunks, Tokens, and Complete Sentences

A streaming chunk is the unit of data emitted by the adapter. It may contain part of a word, multiple words, or a longer stretch of text. Do not rely on chunk boundaries to:

- Split sentences or paragraphs.
- Assume a chunk is always a single token.
- Parse JSON as soon as the first chunk arrives.
- Execute commands or update state based on incomplete content.

If the application needs a final JSON object, accumulate the content and parse it only after the stream completes, or use an explicitly supported structured streaming mechanism. During the stream, the UI may display temporary text, but it should not treat that text as validated data.

## Accumulating Content When Saving the Final Result

Some applications want to display each chunk while still needing to save the entire answer after completion. In that case, text parts can be accumulated within the scope of the subscription and saved when the stream completes.

Example illustration with a reactive repository:

```java
public Flux<String> streamAndStore(String conversationId, String question) {
    return Flux.defer(() -> {
        StringBuilder completeText = new StringBuilder();

        Flux<String> chunks = chatClient.prompt()
            .user(question)
            .stream()
            .content();

        return chunks
            .doOnNext(completeText::append)
            .concatWith(Flux.defer(() ->
                conversationRepository
                    .saveAssistantMessage(conversationId, completeText.toString())
                    .thenMany(Flux.<String>empty())
            ));
    });
}
```

This example assumes `conversationRepository.saveAssistantMessage(...)` returns `Mono<Void>` and only saves when the stream completes normally. `Flux.defer(...)` creates a separate buffer for each subscription, avoiding sharing a single `StringBuilder` across multiple requests. If the stream errors or is cancelled, the final save step does not run as a successful completion.

In a real application, you must decide how to record an interrupted stream: you may save an `INCOMPLETE` status with a request ID or discard the unfinished text. Do not save partial content as a complete answer. If the repository is blocking, do not call it directly on the event loop; use an appropriate adapter or scheduler.

## Metadata in Streaming

If you only use `.content()`, the application receives text segments and does not retain the full response information. When metadata is needed, use `.chatResponse()` and inspect the events emitted by the adapter.

Some information such as token usage or finish reason may only be present in the final event, may be absent, or may be mapped differently across providers. Do not sum usage from each chunk arbitrarily; use the metadata defined by the provider and avoid double-counting.

If the application needs to record both content and final metadata, design the stream processor to distinguish events containing text from events containing completion information. The exact structure depends on the Spring AI version and provider. Integration tests should verify actual behavior before relying on metadata in the stream.

## Connection Termination and Cancellation

Users may close a tab, navigate to another page, or press a stop button while the model is still generating content. When that happens, the client's subscription may be cancelled.

The application should:

- Allow cancellation to propagate from the HTTP client to the reactive subscription.
- Release resources and stop upstream work if supported by the adapter/provider.
- Avoid continuing to save the answer as a complete result after the client cancels.
- Record the cancelled status if business logic requires tracking it.
- Avoid keeping large buffers or request state in singleton beans.

Provider-side request cancellation capability depends on the adapter and protocol. Client disconnection does not guarantee that the provider immediately stops billing. Verify the behavior of your provider and monitor requests still running after cancellation.

## Backpressure and Resource Limits

`Flux` supports the Reactive Streams backpressure model, allowing subscribers to regulate the amount of data they want to receive. However, how backpressure propagates back to the socket or model provider depends on the adapter and transport. Some layers may buffer data before the subscriber consumes it.

When designing streaming, you should:

- Limit the number of concurrent streams per user or tenant.
- Set timeouts for connection establishment and the entire generation turn.
- Limit prompt length and output tokens.
- Avoid unbounded buffers when accumulating content.
- Track chunk count, time to first chunk, and total completion time.
- Handle slow or disconnected clients.

Avoid using `.collectList()` or gathering all chunks if the goal is to forward data immediately, unless the application needs the full result for subsequent processing.

## Mid-Stream Error Handling

In a full response, errors are usually received before the application has a complete response. In streaming, errors can occur after some chunks have already been sent to the client. As a result, the client may have already displayed part of the answer without receiving the rest.

Reactive error handling can be done in the service:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .onErrorResume(error -> {
            log.warn("AI stream failed: {}", error.getClass().getSimpleName());
            return Flux.error(new AiStreamingException("Unable to complete the answer", error));
        });
}
```

`AiStreamingException` is an application-defined exception. This example translates the error into an internal type for the API layer to handle. Do not send stack traces, API keys, or sensitive provider messages to the client.

With SSE, you can define an explicit event contract such as `chunk`, `complete`, and `error`. If an error occurs after the HTTP response has started, the server typically cannot change the status code like a normal JSON response; it should send an error event according to the agreed protocol or close the stream. The client must know how to distinguish normal completion from error termination.

Do not automatically retry transparently after partial content has already been emitted. If a retry generates a new answer, the client could receive duplicated chunks or two answers concatenated together. If retry is needed, explicitly define a restart event, a generation turn ID, and how the client discards old content.

## Choosing a Mode by Use Case

| Use Case | Suitable Mode | Reason |
|---|---|---|
| Classifying tickets into an enum | Full response | Need to inspect the entire object before routing. |
| Extracting invoice data | Full response | Need to parse, validate, and reconcile fields before saving. |
| Chat assistant on a web UI | Streaming | Users can read the beginning while the model continues generating. |
| Generating long explanations | Streaming | Progressive display helps reduce perceived wait time. |
| Generating content requiring approval | Can stream for preview, but only accept after completion and validation | Temporarily displayed content is not yet a validated result. |
| Background or batch jobs | Usually full response | Can process the result after completion without holding a user connection open. |

Decide based on how the result is used. If the next step requires a valid object, a full response is usually simpler. If the main goal is an interactive experience, streaming can be beneficial.

## Testing Streaming

Unit tests can verify streams using Reactor's `StepVerifier`:

```java
StepVerifier.create(aiChatService.streamAnswer("Explain Spring AI."))
    .expectNext("Spring ")
    .expectNext("AI helps integrate models.")
    .verifyComplete();
```

This test uses a fake or mocked `Flux` source without calling a real model. Cases that should be tested:

- The stream emits multiple chunks in the correct order.
- The stream completes normally.
- The stream emits an error after several chunks.
- The subscriber cancels the subscription.
- Slow clients and buffer/backpressure mechanisms.
- Accumulated content is only saved upon completion according to policy.
- SSE events report errors or completion according to the API contract.

Integration tests with a real provider need to verify that the endpoint actually emits incremental data, the timing of the first chunk, final metadata, and cancellation. Do not only check that the method returns a `Flux`; a `Flux` can still emit a single element after the entire response has been buffered.

Because model output is non-deterministic, do not compare chunks verbatim against a fixed answer in integration tests. Check ordering, minimum counts where appropriate, completion, structure, and business properties.

## Observing Streaming Operations

Useful metrics include:

- **Time to first chunk:** time from receiving the request to when the client receives the first content part.
- **Total generation time:** total time until the stream completes.
- **Chunk count and byte count:** the number and size of emitted data.
- **Cancellation rate:** percentage of users cancelling before completion.
- **Stream error rate:** percentage of streams failing after starting.
- **Token usage and cost:** using metadata returned by the provider when available.
- **Concurrent streams:** number of streams active simultaneously.

Attach a request ID to correlate the controller, service, and provider. Do not log full prompts, chunk contents, or personal data without a clear reason and retention policy. When debugging is needed, prefer redacted metadata and restrict log access.

## Key Takeaways

- `.call()` returns the result after the model finishes; `.stream()` allows receiving data over time via `Flux`.
- `.stream().content()` is suitable when text is needed; `.stream().chatResponse()` is suitable when response objects and metadata emitted by the adapter are needed.
- A chunk is not necessarily a token or a complete sentence; do not parse or execute incomplete data.
- Streaming requires support from the model, provider, adapter, server, and client together.
- Handle cancellation, backpressure, errors after chunks have been emitted, and the policy for saving the final result.
- Do not retry transparently after partial content has been sent without a clear restart protocol.
- Test with `StepVerifier` and provider integration tests; monitor time to first chunk, total time, errors, cancellation, and usage.
