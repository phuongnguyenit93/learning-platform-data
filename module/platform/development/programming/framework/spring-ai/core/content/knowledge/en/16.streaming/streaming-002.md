# Receiving Flux<String> via ChatClient

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between calling a model synchronously and receiving content as a stream.
- Use `ChatClient.stream().content()` to receive `Flux<String>`.
- Return a text stream to clients via Spring WebFlux and Server-Sent Events (SSE).
- Understand subscription, backpressure, cancellation, and how a stream terminates.
- Handle errors, timeouts, and cases where the connection drops after partial content has been sent.
- Test reactive streams and observe streaming operations in a Spring Boot application.

## 1. What is Streaming?

With a synchronous call, the application waits for the model to finish before receiving the entire answer. This approach is simple, but the user has to wait until the model completes generation.

Streaming allows the application to receive content chunks while the model is generating. Instead of waiting for the full response, the application can forward each chunk to the UI for progressive display. This is useful for long answers, conversational assistants, or interfaces that need early feedback.

In Spring AI, `ChatClient` provides a streaming API:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Explain Spring AI in concise steps.")
        .stream()
        .content();
```

`stream()` initiates a request in streaming mode, and `content()` returns a `Flux<String>`. Each element is a segment of content received from the stream. An element does not necessarily correspond to a word or a complete token; chunk boundaries depend on the model, provider, adapter, and transport mechanism.

## 2. Flux<String> in Reactor

`Flux<T>` is a Project Reactor publisher that can emit zero, one, or many elements and then terminate with a completion or error signal. With `Flux<String>`, each element is a text segment.

Three main signal types:

- `onNext(value)`: a new text chunk is available.
- `onComplete()`: the stream completed normally.
- `onError(error)`: the stream terminated due to an error.

Publishers are lazy in standard usage: creating a `Flux` does not mean the request has been executed yet. Execution begins when a subscriber subscribes, such as when WebFlux writes the response to the network or when a test subscribes using `StepVerifier`.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant W as WebFlux controller
    participant S as Streaming service
    participant M as Chat model/provider
    C->>W: Send request
    W->>S: Call streamAnswer()
    S-->>W: Return Flux<String>
    W->>M: Subscribe and send streaming request
    loop While model generates content
        M-->>W: Text chunk
        W-->>C: Send chunk
    end
    M-->>W: Complete or error
    W-->>C: End response stream
```

Because `Flux` can emit multiple elements over time, the application can process each chunk instead of waiting for a complete string.

## 3. Creating a Streaming Service with ChatClient

Example service that accepts a question and returns `Flux<String>`:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAssistant {

    private static final Logger log = LoggerFactory.getLogger(StreamingAssistant.class);

    private final ChatClient chatClient;

    public StreamingAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> streamAnswer(String question) {
        return chatClient.prompt()
                .system("""
                        You are a technical assistant.
                        Answer in English, clearly and point by point.
                        If there is insufficient data, clearly state the limitations.
                        """)
                .user(question)
                .stream()
                .content();
    }
}
```

The service does not call `subscribe()` and does not collect the chunks into a single string. It returns the publisher to the calling layer above to decide how to consume it. This preserves reactivity and lets the framework manage subscription, cancellation, and the response lifecycle.

Do not call `.block()` in a WebFlux processing pipeline to wait for streaming results. Blocking negates reactive benefits and can occupy threads needed to process other signals.

## 4. Returning Flux<String> over HTTP with WebFlux

A WebFlux controller can return `Flux<String>` with content type `text/event-stream` to send content via Server-Sent Events:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/assistant")
public class StreamingController {

    private final StreamingAssistant assistant;

    public StreamingController(StreamingAssistant assistant) {
        this.assistant = assistant;
    }

    @PostMapping(
            value = "/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@Valid @RequestBody QuestionRequest request) {
        return assistant.streamAnswer(request.question());
    }

    public record QuestionRequest(
            @NotBlank @Size(max = 4000) String question) {
    }
}
```

This example is intended for a Spring WebFlux application with the appropriate WebFlux and Bean Validation dependencies. The request is a JSON `POST`, and the response is an SSE stream. If your project uses Spring MVC, verify the web stack and MVC streaming mechanisms; do not assume simply changing the return type will make all MVC configurations behave identically to WebFlux.

The framework encodes each `String` element as SSE data. The client receives consecutive events until the stream completes or the connection closes. For browser clients, native `EventSource` only supports GET; if you need POST with a JSON body, you can use `fetch()` with `ReadableStream` or an SSE library that supports POST.

## 5. How Streaming Differs from Returning a Complete String

Two common ways of calling:

```java
// Wait for the complete result
String answer = chatClient.prompt()
        .user(question)
        .call()
        .content();

// Receive content chunks as they are generated
Flux<String> answerStream = chatClient.prompt()
        .user(question)
        .stream()
        .content();
```

| Criterion | `call().content()` | `stream().content()` |
| --- | --- | --- |
| Return type | `String` | `Flux<String>` |
| When content is received | After the model completes the response | While the model is generating |
| Processing | Easy to use when the full content is needed | Processes each chunk over time |
| Mid-stream cancellation | No publisher to cancel at the caller layer | Subscriber can cancel the subscription |
| HTTP interface | Usually returns a complete response | Can emit SSE or a streaming body |

Streaming does not necessarily make total model generation time shorter. Its main benefit is reducing time to the first chunk and allowing the UI to display content progressively.

## 6. Combining Chunks into a Single String When Needed

Sometimes an application wants to receive a stream, yet a subsequent processing step still needs the entire content. You can aggregate the elements using Reactor:

```java
import reactor.core.publisher.Mono;

Mono<String> completeAnswer = assistant.streamAnswer(question)
        .collect(StringBuilder::new, StringBuilder::append)
        .map(StringBuilder::toString);
```

`collect(...)` only emits the result after the stream completes. Therefore, this approach no longer provides progressive chunk display benefits to the final consumer. It is useful when saving a complete copy, running post-generation validation, or passing the result to an API that only accepts a string.

If you need both progressive display and saving the complete content, design a deliberate pipeline that observes each chunk and accumulates content within memory bounds. Do not store unboundedly long answers by default.

## 7. Subscription, Backpressure, and Cancellation

Reactor uses a subscription to control publisher consumption. A subscriber can request the number of elements it wants to receive via demand. This is the backpressure mechanism that coordinates emission rate and consumption rate.

In WebFlux, the framework manages the subscription while writing the response. Applications typically do not need to call `request(n)` or `subscribe()` themselves.

If the client closes the tab or disconnects, the subscription may be cancelled. Cancellation should propagate upstream through the pipeline so the adapter stops reading the response and releases network resources when supported. The extent to which the provider-side request stops depends on the adapter, HTTP client, and service; do not assume the model stops processing immediately.

You can observe cancellation without logging sensitive content:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .doOnCancel(() -> log.info("Streaming request was cancelled"));
}
```

`doOnCancel` is an observation hook, not a place to perform blocking work. If dedicated resource cleanup is needed, use appropriate lifecycle operators and ensure cleanup does not block the event loop.

## 8. Error Handling in a Streaming Flow

Errors can occur before the first chunk or after partial content has already been sent. For example:

- Invalid API key or lack of permission for the model.
- Provider returns a rate limit or server error.
- Network connection drops mid-stream.
- Provider returns a malformed chunk.
- Client closes the connection while the model is still generating.
- Request exceeds a timeout or service limit.

Errors can be observed at the end of the publisher:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .doOnError(error -> log.warn(
                    "Streaming model request failed: {}",
                    error.getClass().getSimpleName()));
}
```

Do not log full prompts, responses, API keys, or authentication headers. Use a correlation ID, provider/model ID, error type, and timestamp for investigation.

### Errors After Sending Partial Content

Once the HTTP response has started and some chunks have reached the client, the server typically cannot change the status code to a new HTTP error as it could before sending the body. If the publisher terminates with `onError`, the client might only see the stream break after part of the answer.

If the client needs to distinguish completion, errors, and data, define an explicit event protocol—for example, `delta`, `completed`, and `error` types—instead of mixing error messages into the text stream. You can use `Flux<ServerSentEvent<StreamEvent>>` for a typed SSE API. The event schema must be agreed upon between server and client.

Do not automatically retry the entire stream after partial content has been emitted if doing so could cause the user to receive two answers concatenated together. If retries are permitted, emit a new attempt identifier or reset client content according to the designed protocol.

## 9. Timeouts and Stream Limits

Streaming requires clear operational limits:

- Connection timeouts and response read timeouts at the HTTP client/provider level.
- Idle timeout when no new chunks arrive.
- Limits on output tokens and prompt size.
- Limits on concurrent streaming requests per user or tenant.
- Total stream session duration limits according to product requirements.
- Cleanup policies when the client disconnects.

Example using Reactor `timeout` to terminate if no signal arrives within the configured duration:

```java
import java.time.Duration;

return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(30));
```

In this example, `timeout(Duration)` applies a per-signal wait timeout according to Reactor semantics; it is commonly used to detect streams that stay silent too long. It does not replace connection timeouts or overall provider timeouts. HTTP client settings and business limits must be configured separately.

Timeouts must match the task length and provider response time. A value that is too short will cut off valid long answers; a value that is too large can hold resources too long when the provider experiences issues.

## 10. Testing Flux with StepVerifier

Reactor Test's `StepVerifier` lets you verify publisher signals without running a real server:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingContractTest {

    @Test
    void emitsChunksInOrderAndCompletes() {
        Flux<String> chunks = Flux.just("Spring ", "AI ", "streaming");

        StepVerifier.create(chunks)
                .expectNext("Spring ")
                .expectNext("AI ")
                .expectNext("streaming")
                .verifyComplete();
    }

    @Test
    void propagatesStreamError() {
        Flux<String> chunks = Flux.concat(
                Flux.just("Partial content"),
                Flux.error(new IllegalStateException("provider failure")));

        StepVerifier.create(chunks)
                .expectNext("Partial content")
                .expectError(IllegalStateException.class)
                .verify();
    }
}
```

These two tests verify the Reactor contract: chunk ordering, completion signal, and error signal. They do not yet prove that the Spring AI adapter or a real provider streams properly.

For integration tests, use a stub endpoint or test provider environment to verify that the request enables streaming, chunks are decoded correctly, the response terminates, and cancellation is handled. You can use `WebTestClient` to verify the SSE content type and body of a WebFlux endpoint.

## 11. Considerations When Displaying Streaming Content

Chunks may end mid-word, mid-sentence, or mid-character depending on encoding and segmentation. Clients should append elements in order rather than assuming each chunk is a complete sentence.

Some UI considerations:

- Preserve chunk order when updating content.
- Display generating state and completed state distinctly.
- Allow users to cancel the request when they no longer need the answer.
- Handle dropped connections and allow starting a new request according to policy.
- Do not interpret the final chunk as a verified conclusion.
- Avoid rendering arbitrary HTML from model output; encode or sanitize appropriately for the context.

Streaming also has limitations for moderation and validation: content already sent to the client cannot be easily recalled. If a task requires checking the entire answer before display, buffer and validate it first, then return the complete response instead of streaming directly.

## 12. Security and Privacy

A stream may carry internal data over an extended period. You should:

- Authenticate and authorize before calling the model.
- Limit question size and context data.
- Avoid sending unnecessary data to the provider.
- Avoid logging API keys, authentication tokens, or sensitive content.
- Apply quotas and concurrency limits to prevent a single user from opening too many streams.
- Configure appropriate CORS, TLS, and endpoint access policies.
- Close subscriptions and release resources when the client disconnects.

If using a reverse proxy or API gateway, check buffering settings, idle timeouts, and response limits. Proxy buffering can cause the client to receive all content at once, defeating the benefit of streaming.

## 13. Key Takeaways

`ChatClient.stream().content()` returns a `Flux<String>` containing text chunks while the model generates content. The publisher only executes when subscribed to; WebFlux can manage the subscription and convert chunks into SSE for HTTP clients.

Do not block or manually subscribe inside the service. Let cancellation and backpressure flow through the pipeline, set appropriate timeouts and resource limits, and explicitly handle errors occurring after partial responses have been sent. Test with `StepVerifier` for the reactive contract and integration tests for the adapter/provider. Streaming improves when users receive content, but it does not by itself guarantee an accurate or safe answer to display without verification.

## Self-Check Questions

1. What data type does `ChatClient.stream().content()` return, and what does each element represent?
2. Why does creating a `Flux` not mean the request to the provider has started?
3. How does WebFlux use `text/event-stream` to deliver content to clients?
4. What roles do backpressure and cancellation play in streaming?
5. Why is an error occurring after the first chunk difficult to turn into a new HTTP error status?
6. What signals can `StepVerifier` test, and what kind of integration test is needed to verify a real provider?
