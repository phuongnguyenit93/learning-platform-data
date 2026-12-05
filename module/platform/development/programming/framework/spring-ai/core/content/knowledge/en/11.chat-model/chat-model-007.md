# Using StreamingChatModel for Streaming Results

When calling a model with `ChatModel.call(Prompt)`, the application waits for the model to finish before receiving a `ChatResponse`. With `StreamingChatModel`, the model can return results incrementally over a `Flux`, allowing the UI to display content progressively so users do not have to wait for the entire answer before seeing the first response.

In Spring AI, `ChatModel` extends `StreamingChatModel`, so a chat model can support both synchronous calls and streaming. The streaming API takes a `Prompt` and returns `Flux<ChatResponse>`; a `String` overload returns `Flux<String>` for quick use when only text is needed. This lesson uses the Spring AI 2.1.0 API and Reactor.

## 1. What Is StreamingChatModel?

`StreamingChatModel` is the abstraction for receiving chat responses as a stream. Instead of returning a single completed response, the `stream(...)` method returns a `Flux`, a publisher capable of emitting multiple elements over time.

Two primary methods of the API contract:

```java
Flux<String> stream(String message);
Flux<ChatResponse> stream(Prompt prompt);
```

The `String` method is a default convenience overload; the `Prompt` method returns `ChatResponse` objects so the application can read both content and metadata.

`ChatModel` extends `StreamingChatModel` while also providing `call(Prompt)`. Therefore, if the application has injected a `ChatModel` bean, it can call both `call(...)` and `stream(...)` on the same abstraction.

### 1.1. Comparing call and stream

| Characteristic | `call(Prompt)` | `stream(Prompt)` |
|---|---|---|
| Return type | `ChatResponse` | `Flux<ChatResponse>` |
| How data is received | A single response after processing completes | Multiple chunks over time |
| UI experience | Displayed after the full result arrives | Can be displayed progressively as data arrives |
| Data processing | Reads one response | Consumes each chunk and can aggregate them |
| Best suited when | Complete result is needed before continuing | Early feedback or live content forwarding is desired |

Streaming does not mean each element always corresponds to exactly one token. A chunk may contain part of a word, a whole word, multiple words, or metadata. Chunk size depends on the provider, model, and streaming protocol.

## 2. Data Flow During Streaming

The application constructs a `Prompt`, calls `StreamingChatModel.stream(prompt)`, and consumes `ChatResponse` elements as they are emitted.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Controller
    participant S as Service
    participant M as StreamingChatModel
    participant P as Provider / Model
    U->>C: Send question
    C->>S: streamAnswer(question)
    S->>M: stream(Prompt)
    M->>P: Send streaming request
    loop For each generated chunk
        P-->>M: Response chunk
        M-->>S: ChatResponse chunk
        S-->>C: Text delta
        C-->>U: Display new content
    end
    P-->>M: End stream
    M-->>S: Complete
```

Each chunk typically contains a `Generation` and a corresponding `AssistantMessage`. In a normal text stream, you can extract the new text via `response.getResult().getOutput().getText()`. Some chunks may contain only metadata or another message part type, so the text portion can be empty.

## 3. Calling StreamingChatModel Directly

### 3.1. Creating a Service That Returns Flux<String>

The following example uses `ChatModel` and returns text chunks to the caller:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAnswerService {

    private final ChatModel chatModel;

    public StreamingAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public Flux<String> streamAnswer(String question) {
        Prompt prompt = new Prompt(question);

        return chatModel.stream(prompt)
            .map(response -> response.getResult()
                .getOutput()
                .getText())
            .filter(text -> !text.isEmpty());
    }
}
```

Here, `chatModel.stream(prompt)` returns `Flux<ChatResponse>`. Each response is mapped to its new text portion. `.filter(...)` skips chunks without text, such as metadata-only chunks.

You can inject the `StreamingChatModel` interface directly if the service only needs streaming:

```java
import org.springframework.ai.chat.model.StreamingChatModel;
import reactor.core.publisher.Flux;

private final StreamingChatModel streamingChatModel;

public Flux<String> streamAnswer(String question) {
    return streamingChatModel.stream(question);
}
```

The `stream(String)` overload is convenient when there is only a single user message. When you need a system message, conversation history, or request options, construct a `Prompt` and call `stream(Prompt)`.

### 3.2. Receiving Full ChatResponse Chunks

If you need metadata or generation details, preserve the `Flux<ChatResponse>` type instead of immediately mapping to `String`:

```java
public Flux<ChatResponse> streamResponse(String question) {
    return chatModel.stream(new Prompt(question));
}
```

`ChatResponse` can contain generations, metadata, and finish details. In a stream, do not assume the first chunk or any individual chunk represents the entire answer.

In the Spring AI 2.1.0 API, `AssistantMessage.getText()` returns the text of `TextPart` items; if a message has other parts without any text part, the text value is an empty string. When handling reasoning, media, or tool calls, read `getParts()` and handle the appropriate part type instead of treating the entire response as plain text.

## 4. Using ChatClient for Concise Streaming

`ChatClient` provides a fluent API to build prompts and select streaming modes. When only content strings are needed, you can use `.stream().content()`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class AssistantStreamService {

    private final ChatClient chatClient;

    public AssistantStreamService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> ask(String question) {
        return chatClient.prompt()
            .user(question)
            .stream()
            .content();
    }
}
```

If you need responses and metadata, use `.stream().chatResponse()`:

```java
Flux<ChatResponse> responses = chatClient.prompt()
    .user("Explain how Spring Beans work.")
    .stream()
    .chatResponse();
```

Spring AI also provides `.chatClientResponse()` to receive both `ChatResponse` and the ChatClient execution context, which is useful when advisors attach extra data such as retrieved documents in RAG.

The `.stream()` method selects streaming mode; the actual model call is triggered when the application consumes the publisher—for example, via `.content()` or `.chatResponse()` with an active subscription.

## 5. Returning a Stream to HTTP Clients

A web application can convert `Flux<String>` into Server-Sent Events (SSE). With Spring WebFlux, a controller can return `Flux` directly and set the content type to `text/event-stream`.

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final StreamingAnswerService service;

    public AssistantController(StreamingAnswerService service) {
        this.service = service;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam String question) {
        return service.streamAnswer(question);
    }
}
```

Clients can open an SSE connection and receive events as the server emits data. For example, the endpoint can be tested with curl:

```bash
curl -N --get "http://localhost:8080/api/assistant/stream" \
  --data-urlencode "question=Explain Spring AI in three points."
```

Depending on the application, you can return `Flux<ServerSentEvent<String>>` to attach custom IDs, event names, or metadata per event. If using Spring MVC instead of WebFlux, verify the MVC configuration and appropriate streaming response writing mechanism; the example above illustrates a reactive controller.

### 5.1. SSE vs. WebSocket

| Mechanism | Characteristics | When it fits |
|---|---|---|
| Server-Sent Events | Unidirectional channel from server to client over HTTP | Displaying streaming answers |
| WebSocket | Bidirectional channel where both client and server can send data | Continuous interactive conversations or multiple bidirectional event types |

When the server only needs to push answer chunks to a browser, SSE is usually simpler. WebSocket fits when the client needs to send events while the stream is active or when the application requires a bidirectional protocol.

## 6. Accumulating Chunks into a Complete Answer

Streaming enables progressive display, yet some business flows still need the complete string to save history, analyze, or feed into the next step. Text can be aggregated with Reactor once the stream completes:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Mono<String> collectAnswer(String question) {
    return chatModel.stream(new Prompt(question))
        .map(response -> response.getResult()
            .getOutput()
            .getText())
        .filter(text -> !text.isEmpty())
        .collectList()
        .map(chunks -> String.join("", chunks));
}
```

`collectList()` holds chunks in memory and emits the result only after the stream completes. This is useful when the final result is needed, but it is unsuitable for very long answers or when the primary goal is immediate forwarding. If live display is needed, return `Flux` to the HTTP layer; if persistence is needed, you can record chunks or finalize the record when the stream completes.

Do not take only the first element with `next()` or `take(1)` if the goal is the entire answer. Subsequent chunks carry the continuation of the content.

## 7. Backpressure, Subscription, and Cancellation

`Flux` follows the reactive streams model. Subscribers can request a specific number of elements (demand), and Reactor operators let you regulate how data flows through the pipeline.

Key considerations:

- **Backpressure**: avoid unbounded chunk accumulation in memory. `onBackpressureBuffer()` can grow memory usage if the producer emits faster than the consumer processes; only use bounded buffers with overflow policies when truly necessary.
- **Subscription**: a publisher is only consumed when subscribed to. In a WebFlux controller, the framework manages the subscription; in imperative code, you must explicitly subscribe or pass the publisher to a reactive component.
- **Multiple subscriptions**: a streaming publisher often triggers a new model call per subscription. Avoid subscribing multiple times just to both log and return data; use operators like `doOnNext` within the same pipeline.
- **Cancellation**: when a client disconnects or a subscriber cancels, cancellation can propagate upstream to the provider. Whether the model stops generating immediately or continues briefly depends on the implementation and provider.
- **Do not block the event loop**: avoid calling `.block()` on WebFlux handler threads. Keep the pipeline reactive so you do not tie up threads serving other requests.

Reactive backpressure helps regulate data consumption, but it does not guarantee every provider can pause token generation precisely to match subscriber demand. Some adapters or network clients buffer data at lower layers.

## 8. Error Handling and Stream Termination

A stream can terminate normally, be canceled, or terminate with an error. Errors can arise from timeouts, dropped connections, provider authentication, rate limits, or response conversion failures.

You can attach operators to observe and map errors:

```java
import reactor.core.publisher.Flux;

public Flux<String> streamSafely(String question) {
    return chatModel.stream(new Prompt(question))
        .map(response -> response.getResult()
            .getOutput()
            .getText())
        .filter(text -> !text.isEmpty())
        .doOnError(error -> log.warn("Chat streaming failed", error))
        .doFinally(signal -> log.debug("Chat stream finished: {}", signal));
}
```

`doOnError` is for observing errors; it does not recover the stream itself. You can use `onErrorMap` to translate provider errors into application-layer exceptions, or `onErrorResume` to return a clearly designed fallback stream.

The example assumes the service has declared a logger named `log`.

When setting timeouts with Reactor, distinguish whether the timeout applies between individual signals or to the entire request. Alongside pipeline timeouts, configure appropriate connect/read/request timeouts in the provider client. Never retry indefinitely on a stream that has already emitted partial content, because retrying can generate a brand-new answer and cause the client to receive duplicated or inconsistent text.

When a stream ends, distinguish:

- `onComplete`: the provider ended the stream normally.
- `onError`: the stream ended due to an error; partial content may have been sent earlier.
- `cancel`: the subscriber actively stopped consuming, e.g., the user closed the page or clicked a stop button.

The UI should show an appropriate state for each outcome. If a stream fails mid-way, indicate that the answer is incomplete rather than presenting partial content as the final result.

## 9. Handling ChatResponse Chunks and MessagePart

In Spring AI 2.1.0, message content can consist of multiple `MessagePart` items, such as `TextPart`, `ReasoningPart`, `ToolCallPart`, `ToolResultPart`, `MediaPart`, or `UnknownPart`. During streaming, chunks may carry partial parts along with index info and a `partial` flag.

If only displaying text, `AssistantMessage.getText()` is a convenient way to get text parts. If the application handles tool calls or multimodal data, inspect the part structure and distinguish in-flight partial parts from completed content.

In particular, a `ToolCallPart` in a partial state is only a delta of tool arguments. Never execute a tool from incomplete argument fragments. When building a custom tool-calling loop with `StreamingChatModel`, aggregate chunks using `MessageAggregator` before inspecting complete tool calls. `ChatClient` and advisors use message aggregation mechanisms to reconstruct full content.

If the application needs metadata or finish reasons, do not convert the entire response stream solely to text and discard metadata. Retain `Flux<ChatResponse>` and process generations/metadata as needed.

## 10. Structured Output and Streaming

Streaming JSON or structured output requires more care than streaming plain text. A single chunk may contain only a fragment of a JSON string, insufficient to parse into a valid object.

A safe workflow is typically:

1. Receive and accumulate chunks in order.
2. Wait for the stream to complete normally.
3. Parse the complete content with an appropriate converter.
4. Validate schema and business rules.
5. Use or persist the object only after validation succeeds.

`ChatClient.stream()` does not offer `.entity()` like the blocking API does. If a Java object is needed, aggregate the streamed string and convert it using `StructuredOutputConverter` after completion. Do not parse each chunk as standalone JSON unless the output protocol is explicitly designed as independent records.

## 11. Testing StreamingChatModel

You can test the reactive pipeline without calling a real provider. Criteria to verify include:

- The publisher emits multiple chunks in the expected order.
- Accumulated content matches the expected combined answer.
- Empty or metadata-only chunks do not break the text pipeline.
- Mid-stream errors are propagated or observed properly.
- Cancellation terminates consumption as designed.
- The HTTP endpoint returns a streaming content type and emits events without waiting for the entire response.

Example test using Reactor Test:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import java.util.List;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingAnswerServiceTest {

    @Test
    void emitsTextChunksInOrder() {
        ChatModel model = mock(ChatModel.class);
        when(model.stream(any(Prompt.class)))
            .thenReturn(Flux.just(chunk("Hello "), chunk("world!")));

        StreamingAnswerService service = new StreamingAnswerService(model);

        StepVerifier.create(service.streamAnswer("Hello"))
            .expectNext("Hello ")
            .expectNext("world!")
            .verifyComplete();
    }

    private static ChatResponse chunk(String text) {
        return new ChatResponse(List.of(
            new Generation(new AssistantMessage(text))));
    }
}
```

The `chunk(...)` helper builds a `ChatResponse` containing one generation with text content. The test uses a mock `ChatModel` to verify that the service maps and emits chunks in order without calling a real provider.

Do not test against a real model by requiring answers to match word-for-word. Outputs can be non-deterministic; test chunk ordering, completion states, error handling, and key content properties.

## 12. Common Pitfalls

| Symptom | Possible cause | How to handle |
|---|---|---|
| Only the start of the answer is received | Only reading the first element or using `take(1)` | Consume the entire Flux or accumulate all chunks |
| No data is displayed | No active subscription or controller does not return a streaming type | Ensure the framework consumes the publisher and uses an appropriate content type |
| UI receives an entire paragraph after a delay | Proxy or server is buffering the response | Check reverse proxy, compression, and streaming configuration |
| Error occurs after some text was received | Provider/network failed mid-stream | Display an incomplete status and log the error |
| JSON parsing fails | Parsing individual chunks instead of aggregated content | Wait for stream completion before parsing and validating |
| Tool runs with wrong or missing arguments | Executing a tool call from partial deltas | Aggregate messages and process only complete tool calls |
| Server consumes excessive memory | Unbounded buffering or holding long streams in memory | Limit size, chunk count, and processing duration |
| Model keeps running after client leaves page | Cancellation not propagated or provider does not stop immediately | Check subscription lifecycle and adapter cancellation support |

## 13. Self-Check Questions

1. What data type does `StreamingChatModel.stream(Prompt)` return, and what does each element represent?
2. Why shouldn't each chunk be assumed to be a single token or a complete sentence?
3. What is the inheritance relationship between `ChatModel` and `StreamingChatModel` in Spring AI?
4. When should you use `Flux<String>`, and when should you keep `Flux<ChatResponse>`?
5. How do backpressure, cancellation, and subscription affect a streaming flow?
6. Why must chunks be aggregated before parsing structured output or executing tool calls?
7. When a stream emits an error after partial content, how should the application notify the user and handle it?

## Conclusion

`StreamingChatModel` enables receiving AI responses as a stream via `Flux<ChatResponse>`, while `stream(String)` and `ChatClient.stream().content()` are convenient when only text is needed. Applications must consume chunks in order, distinguish text from metadata or other parts, and manage subscriptions, backpressure, cancellation, and errors. When a complete result is needed, aggregate after the stream completes; for JSON or tool calling, parse or execute only after the data has been reconstructed and validated.

## References

- [Spring AI 2.1.0 – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.0 – ChatClient Responses and Streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 – Streaming Tool Call Arguments](https://docs.spring.io/spring-ai/reference/api/tools.html#streaming-tool-call-arguments)
- [Project Reactor – Flux](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Spring Framework – Reactive Web](https://docs.spring.io/spring-framework/reference/web/webflux.html)
