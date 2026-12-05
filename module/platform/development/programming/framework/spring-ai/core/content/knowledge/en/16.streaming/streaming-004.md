# Understanding Partial Returned Data and Assembling Complete Content

Streaming allows an application to receive model-generated content incrementally instead of waiting for the entire answer. In Spring AI, `ChatClient` provides the `.stream()` API to consume content chunks or responses via Reactor `Flux`. The application can forward each chunk to the UI for progressive display while also accumulating them when it needs to save or validate the complete result.

The key point is that a chunk is simply a piece of data delivered at a given moment. Chunk boundaries do not necessarily align with word, sentence, or model token boundaries. To reassemble text, concatenate the parts in their exact order without inserting spaces or newlines unless the protocol specifies doing so.

## 1. How Streaming Differs from Synchronous Calls

With a synchronous call, the application waits for the model to finish before receiving the result. With streaming, the response is emitted in multiple parts:

```mermaid
sequenceDiagram
    participant App as Spring Boot Application
    participant AI as Spring AI
    participant Model as Provider and Model
    App->>AI: Send prompt and request stream
    AI->>Model: Send streaming request
    loop While model emits content
        Model-->>AI: Response part (delta/chunk)
        AI-->>App: Flux emits chunk
    end
    Model-->>AI: Completion signal or final metadata
    AI-->>App: Complete Flux
```

| Characteristic | Synchronous Call (`call()`) | Streaming (`stream()`) |
| --- | --- | --- |
| When content is received | After the complete response | Incrementally while the model generates |
| UI experience | Displayed after waiting | Can display the beginning earlier |
| Common consumption model | Complete value | `Flux` emitting multiple elements |
| Error handling | Usually occurs before returning a result | Can occur after some chunks have already been sent |
| Full validation | Can be performed immediately on the complete response | Typically requires waiting for the stream to end before full validation |

Streaming reduces wait time until the first content arrives, but it does not guarantee a shorter total completion time. The model still needs time to process the prompt and generate the entire answer.

## 2. What a Chunk Is and Is Not

A chunk is a unit of data emitted by the provider or integration in a stream. A chunk may contain part of a word, a whole word, multiple words, or a longer text segment. Boundaries depend on the streaming protocol, how the provider packages deltas, and the integration implementation.

For example, the sentence “Spring AI supports streaming” might be emitted in parts such as:

```text
"Spring"
" AI"
" supports"
" stream"
"ing"
```

This example only illustrates how data can be split; actual chunks are not fixed to this pattern. Therefore:

- Do not assume a chunk is a single token or a complete word.
- Do not insert whitespace between chunks yourself; spaces may already be at the beginning or end of a chunk.
- Preserve emission order when combining content.
- You may encounter chunks containing no text but carrying metadata or control info, depending on the API/provider.
- Do not parse JSON or execute commands based on an individual chunk without a purpose-built streaming parser.

When using `Flux<String>`, the application receives text segments. When using `Flux<ChatResponse>`, each element can also carry generations or metadata. Choose the stream type based on the information your use case needs.

## 3. Retrieving Content Parts with ChatClient

When you need to display text progressively, `ChatClient` can return `Flux<String>` via `.stream().content()`:

```java
import reactor.core.publisher.Flux;

Flux<String> answerChunks = chatClient.prompt()
        .system("You are a technical assistant. Answer concisely and clearly.")
        .user(question)
        .stream()
        .content();
```

`stream()` starts streaming mode; `content()` selects the text content from the responses. `Flux` is a Project Reactor publisher that emits zero or more strings and then completes or emits an error.

A service should return the `Flux` to the web layer or downstream orchestrator instead of calling `subscribe()` itself and managing the lifecycle manually:

```java
import reactor.core.publisher.Flux;
import org.springframework.stereotype.Service;

@Service
class StreamingAnswerService {

    private final ChatClient chatClient;

    StreamingAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    Flux<String> streamAnswer(String question) {
        return chatClient.prompt()
                .system("Answer in English. If information is missing, state it clearly.")
                .user(question)
                .stream()
                .content();
    }
}
```

Publishers are typically lazy: the request to the provider is executed when there is a subscriber. Each subscription can initiate a new model call. Do not subscribe once to display and subscribe a second time just to get the full content, unless you have deliberately designed stream sharing or caching.

## 4. Reading a Response Stream When Metadata Is Needed

If you need to observe generations or metadata instead of only receiving strings, use the response stream API:

```java
import org.springframework.ai.chat.model.ChatResponse;
import reactor.core.publisher.Flux;

Flux<ChatResponse> responseChunks = chatClient.prompt()
        .user(question)
        .stream()
        .chatResponse();
```

Or call `ChatModel` directly with a `Prompt`:

```java
Flux<ChatResponse> responseChunks = chatModel.stream(prompt);
```

A `ChatResponse` stream is useful when the application needs to process deltas, tool calls, or metadata emitted by the provider during streaming. Not every chunk contains complete metadata. Some fields such as usage or finish reason may only appear at the end, if supported by the provider and configuration.

If you only need to display text, `Flux<String>` is simpler. If you need usage, finish reason, or other details, check the streaming API of your exact starter and version to see which metadata is forwarded.

## 5. Combining Chunks into a Complete String

When you need to save the answer, inspect the entire text, or pass it to the next processing step after the model completes, you can accumulate chunks using Reactor operators:

```java
import reactor.core.publisher.Mono;

Mono<String> completeAnswer = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .collect(StringBuilder::new, (builder, chunk) -> builder.append(chunk))
        .map(StringBuilder::toString);
```

`collect(...)` receives each chunk in order, appends it to `StringBuilder`, and emits the final string only when the source completes successfully. The result is a `Mono<String>` because each invocation produces at most one complete string.

Do not insert arbitrary delimiters when joining. If the first chunk ends with a space or the next chunk starts with a space, adding extra whitespace will corrupt the content. Join the received data verbatim.

If the stream emits an error before completing, `collect(...)` also terminates with an error instead of emitting a string treated as complete. This is appropriate when the application must distinguish complete responses from unfinished content.

## 6. Displaying Progressively While Still Needing a Complete Copy

A chat UI may need to send chunks to the browser while the backend also needs to save the final content. Design a single pipeline per request to avoid accidentally calling the model twice.

You can accumulate content in state bound to the subscription and forward chunks to the client in the same pipeline. If you do this, the accumulation state must belong to each request/subscriber—never share a single `StringBuilder` across multiple users. Only save the complete copy after the stream ends successfully; if the stream errors or is cancelled, mark the generation attempt as incomplete.

A simpler option is to stream only to the UI while handling final content persistence in an orchestration layer that controls the subscription and lifecycle. Avoid nested `subscribe()` calls inside a service to “run in the background,” as that loses the caller's control over errors, cancellation, and backpressure.

## 7. Returning Streaming via HTTP with Server-Sent Events

With Spring WebFlux, a controller can return `Flux` directly and set the content type to `text/event-stream`:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class AnswerController {

    private final StreamingAnswerService service;

    AnswerController(StreamingAnswerService service) {
        this.service = service;
    }

    @GetMapping(value = "/ai/answer/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<String> stream(@RequestParam String question) {
        return service.streamAnswer(question);
    }
}
```

Spring WebFlux converts the elements of `Flux` into incrementally sent events. The client application reads each event and concatenates the content for display. For APIs requiring explicit event types such as `token`, `done`, or `error`, you can use `Flux<ServerSentEvent<...>>` to represent structured events.

If using Spring MVC, verify the supported streaming mechanisms and return types in your configured MVC stack. Do not mix WebFlux examples into an MVC controller without checking the corresponding runtime and converters.

## 8. Backpressure and Resource Limits

`Flux` supports backpressure on the application side, but propagating demand all the way back to the provider depends on the HTTP client and integration. The provider may continue sending data while downstream processes slowly; intermediate layers may buffer.

To avoid unbounded resource consumption:

- Limit concurrent streaming requests based on provider and application capacity.
- Limit prompt size, output tokens, and maximum duration.
- Avoid unbounded buffer operators or accumulating very large contents in memory.
- Consider capping total retained characters/tokens if the full response must be saved.
- Track time to first chunk, inter-chunk latency, and total completion time.
- Do not call `.block()` on an event-loop thread of a reactive application.

If the application does not need to store the entire content, forward chunks and keep memory usage minimal. If accumulation is required, enforce size limits and an overflow handling policy.

## 9. Handling Errors After Partial Content Has Been Emitted

Streaming has an important characteristic: errors can occur after the user has already seen part of the answer. For instance, the provider disconnects after a few chunks or the request times out mid-stream.

In that situation:

- `onError` terminates the stream; there is no guarantee that the text received so far is a complete answer.
- Do not save unfinished content as a complete response.
- If the client protocol supports it, send a dedicated error event so the UI displays an appropriate state.
- Do not append a retry onto old content as if the model continued from the exact spot; a new call may generate different content.
- If retry is needed, start a bounded new generation and clearly communicate the state to the client.

Error handling at the controller layer can map exceptions to a typed event. Avoid exposing provider details, API keys, or stack traces in events sent to the browser.

## 10. Cancelling the Stream When the Client Disconnects

When a user leaves a page or closes the connection, the downstream subscription may be cancelled. Reactor propagates the cancellation signal upstream; cancelling the HTTP request to the provider depends on whether the integration and HTTP client support cancellation propagation.

The application should:

1. Avoid creating unnecessary independent subscriptions inside services.
2. Keep the pipeline tied to the HTTP request lifecycle so cancellation can propagate.
3. Release resources and accumulated state when the stream is cancelled.
4. Never record a response as complete when cancellation happens before the completion signal.
5. Track the number of cancelled requests and resource release duration.

Cancellation in the application does not necessarily mean the provider stops billing immediately. Check actual provider and transport behavior.

## 11. Combining Streaming with Structured Output

If a model generates JSON chunk by chunk, the early parts usually do not yet form valid JSON. Do not parse each chunk independently with `ObjectMapper` and treat temporary parse failures as response errors.

For simple requirements, accumulate the entire content, wait for the stream to complete, and then parse and validate:

```java
import com.fasterxml.jackson.core.JsonProcessingException;

Mono<TicketSummary> summary = chatClient.prompt()
        .system("Return JSON matching the TicketSummary structure.")
        .user(ticketText)
        .stream()
        .content()
        .collect(StringBuilder::new, (builder, chunk) -> builder.append(chunk))
        .map(StringBuilder::toString)
        .map(json -> {
            try {
                return objectMapper.readValue(json, TicketSummary.class);
            } catch (JsonProcessingException ex) {
                throw new IllegalArgumentException("Model output is not valid TicketSummary JSON", ex);
            }
        });
```

This example assumes `objectMapper` is configured and `TicketSummary` is an application DTO. In real code, `readValue` can throw a checked exception; wrap or map errors according to the service policy. Also check the model's finish status if metadata is available before treating the JSON as complete.

If the UI wants to progressively show JSON, treat the displayed part as a draft. Only confirm valid data and perform actions after the entire response finishes and passes validation.

## 12. Measuring Streaming Quality

Beyond total model call time, streaming has specific metrics:

| Metric | Meaning | Why It Is Useful |
| --- | --- | --- |
| Time to first chunk | Time from sending the request to the first chunk | Measures when users begin seeing a response |
| Inter-chunk latency | Time interval between chunks | Detects stalled streams or uneven emission rates |
| Total generation time | Time until the stream completes | Measures task completion duration |
| Chunk count/bytes | Count and size of emitted data | Analyzes traffic and memory usage |
| Cancellation rate | Percentage of streams cancelled | Indicates user drop-off or slow requests |
| Error rate | Percentage of mid-stream failures | Evaluates provider and transport stability |

Associate a correlation ID with each call and record the model/provider, status, duration, and final usage if available. Do not log full prompt/response contents if they contain sensitive data.

## 13. Testing Chunk Assembly

You can test stream processing without calling a real model using `Flux.just(...)` or `Flux.error(...)`:

```java
Flux<String> chunks = Flux.just("Spring", " AI", " streaming");

Mono<String> complete = chunks
        .collect(StringBuilder::new, (builder, chunk) -> builder.append(chunk))
        .map(StringBuilder::toString);
```

Cases to test:

1. Multiple chunks are joined in order without adding extra delimiters.
2. Empty chunks are handled without corrupting the content.
3. A normally completing stream emits exactly one combined string.
4. A stream failing after several chunks does not emit partial content as a complete result.
5. Cancellation frees resources and does not record a completed status.
6. JSON is only parsed after receiving the full content.
7. Each subscription does not accidentally trigger an extra unexpected model request.

Integration tests with a real provider should test the event stream, cancellation, timeouts, and final metadata in a cost-bounded environment. Do not assert fixed chunk boundaries or compare chunk splits across runs.

## 14. Self-Check

1. Why does a chunk not necessarily correspond to a single token or word?
2. What data type does `.stream().content()` return, and how does it differ from `.stream().chatResponse()`?
3. Why should chunks be joined in exact order without manually inserting spaces?
4. When does `collect(...)` emit its result, and what happens if the stream errors?
5. Why should you avoid subscribing twice to the same publisher if each subscription can initiate a model call?
6. How should you handle a client disconnect after receiving partial content?
7. Why should you not parse JSON or execute business logic from an incomplete chunk?

Streaming helps applications receive content early and create a continuous response experience. To use it safely, understand that chunks are merely transport segments, concatenate them in order, manage one subscription per call, handle errors and cancellation, and only validate or persist results after the stream completes successfully.
