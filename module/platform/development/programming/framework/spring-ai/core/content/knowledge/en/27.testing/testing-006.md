# Testing Streaming with Empty Chunks, Errors, and Stream Cancellation

## Learning Objectives

After this lesson, you will be able to:

- Describe the `onNext`, `onComplete`, `onError`, and cancellation signals of `Flux<String>`.
- Distinguish an empty publisher from empty-string or whitespace-only chunks.
- Use Reactor's `StepVerifier` to test data, chunk order, completion, errors, timeouts, and backpressure.
- Verify that cancellation propagates from the consumer to the streaming source.
- Test Spring AI services through a gateway that can be replaced with a fake or mock.
- Verify SSE endpoints with `WebTestClient` and test provider adapters with a mock HTTP server.
- Avoid tests that rely on non-deterministic generated content or hang indefinitely.

## 1. Why Test Streaming Edge Cases?

In Spring AI, `ChatClient.stream().content()` returns a `Flux<String>`. The application receives chunks as the model generates content, after which the stream terminates normally or with an error. Beyond the happy path, the application must handle publishers that emit no chunks, empty chunks, errors before or after partial content has been received, timeouts, and client disconnections.

These edge cases directly impact user experience and system resources. For example, if a client closes a browser tab while the subscription remains active, the provider request may continue consuming quota and connections. If the provider fails after a few chunks and the application automatically retries by appending new content onto the old content, users may receive duplicated or out-of-order answers.

Streaming tests must verify both the data and the publisher lifecycle: what it emits, in what order, how it terminates, and whether it stops when the consumer no longer needs data.

## 2. Reviewing Flux Signals

A `Flux<T>` emits three primary signal types (plus subscriber cancellation):

| Signal | Meaning | What to Verify |
| --- | --- | --- |
| `onNext(value)` | Publisher emits an element. | Content, ordering, and chunk count. |
| `onComplete()` | Publisher finishes normally. | Stream completes at the expected time and emits no further data. |
| `onError(error)` | Publisher terminates with an error. | Error type, timing, and service/controller handling behavior. |
| `cancel()` | Subscriber no longer requests data. | Upstream source receives cancellation and releases resources. |

Cancellation is not a fourth terminal signal sent by the publisher like `onComplete` or `onError`; it is an action performed by the subscriber via `Subscription`. Therefore, a test verifying cancellation must actively cancel the subscription and then confirm that the source received that action.

`Flux` is usually lazy: creating a publisher does not mean the model request has started. The request begins when a subscriber subscribes. `StepVerifier` creates a subscription in tests and lets you control demand as well as cancellation.

## 3. Distinguishing Empty Streams from Empty Chunks

The following cases are distinct:

```java
Flux<String> noChunks = Flux.empty();
Flux<String> oneEmptyChunk = Flux.just("");
Flux<String> whitespaceChunk = Flux.just("   ");
```

- `Flux.empty()` emits no elements and then completes.
- `Flux.just("")` emits one element whose value is an empty string, then completes.
- `Flux.just("   ")` emits one chunk containing whitespace.

In streaming, whitespace can be a valid part of content because chunks may be split mid-word or mid-sentence. Do not automatically `trim()` each chunk before concatenating, as doing so can strip spaces between words. If normalization is needed, perform it after accumulating content or according to a well-defined token/chunk contract.

The application must decide whether a publisher emitting zero chunks counts as a valid empty result or an error. The example below chooses to treat an empty stream as a domain error:

```java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

public interface StreamingGateway {
    Flux<String> stream(String prompt);
}

public final class EmptyModelStreamException extends RuntimeException {
    public EmptyModelStreamException() {
        super("Model completed without emitting content");
    }
}

@Service
public class StreamingAssistantService {

    private final StreamingGateway gateway;

    public StreamingAssistantService(StreamingGateway gateway) {
        this.gateway = gateway;
    }

    public Flux<String> stream(String prompt) {
        return gateway.stream(prompt)
                .switchIfEmpty(Flux.error(new EmptyModelStreamException()));
    }
}
```

In real source code, place `StreamingGateway`, `EmptyModelStreamException`, and `StreamingAssistantService` in separate Java files if they are `public`; the code block above groups them together to illustrate their relationship.

`switchIfEmpty` only triggers when the publisher completes without emitting any elements. It does not trigger for `Flux.just("")` or a whitespace-only chunk. If the product intends to allow empty streams, omit converting to an error and test that behavior explicitly.

## 4. Separating ChatClient from the Logic Under Test

To avoid mocking `ChatClient`'s entire fluent API in unit tests, place a small interface between the service and Spring AI:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

@Component
public class ChatClientStreamingGateway implements StreamingGateway {

    private final ChatClient chatClient;

    public ChatClientStreamingGateway(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public Flux<String> stream(String prompt) {
        return chatClient.prompt()
                .user(prompt)
                .stream()
                .content();
    }
}
```

`StreamingAssistantService` depends only on `StreamingGateway`. In production, Spring injects `ChatClientStreamingGateway`; in unit tests, the test injects a fake or mock returning a publisher with known signals.

This interface does not replace `ChatClient`; it establishes a testing boundary and keeps the service decoupled from provider details. Keep the gateway thin and avoid duplicating prompt-handling or retry logic across multiple layers.

## 5. Using StepVerifier to Test Normal Flows

`StepVerifier` belongs to the `reactor-test` module. Add the appropriate test dependency per your project's dependency management, then assert the expected sequence of signals:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingFluxTest {

    @Test
    void emitsChunksInOrderAndCompletes() {
        Flux<String> source = Flux.just("Spring ", "AI ", "streaming");

        StepVerifier.create(source)
                .expectNext("Spring ")
                .expectNext("AI ")
                .expectNext("streaming")
                .verifyComplete();
    }

    @Test
    void completesWithoutAnyChunk() {
        StepVerifier.create(Flux.<String>empty())
                .verifyComplete();
    }

    @Test
    void preservesAnEmptyStringChunk() {
        StepVerifier.create(Flux.just(""))
                .expectNext("")
                .verifyComplete();
    }

    @Test
    void preservesWhitespaceBetweenChunks() {
        StepVerifier.create(Flux.just("Hello ", "world"))
                .expectNext("Hello ", "world")
                .verifyComplete();
    }
}
```

These tests verify that the publisher emits the expected items and completes. `completesWithoutAnyChunk` only tests `Flux.empty()` behavior; it does not test the service's `switchIfEmpty` policy. Keep those two test types separate.

Always set a timeout for tests that wait on asynchronous signals. `verifyComplete()` can wait indefinitely if a publisher never terminates; for integration tests or sources that might hang, use `verify(Duration)` so the test fails rather than stalling the test suite forever.

## 6. Testing Policy When a Stream Has No Data

With the service shown earlier, you can verify that an empty publisher is converted into an error:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class EmptyStreamPolicyTest {

    @Test
    void convertsEmptyPublisherToDomainError() {
        Flux<String> result = Flux.<String>empty()
                .switchIfEmpty(Flux.error(new EmptyModelStreamException()));

        StepVerifier.create(result)
                .expectError(EmptyModelStreamException.class)
                .verify(Duration.ofSeconds(1));
    }
}
```

In a real service test, mock `StreamingGateway` to return `Flux.empty()` and invoke `StreamingAssistantService.stream(...)`. That way, the test verifies that the service applies the policy rather than merely duplicating an implementation pipeline inside the test.

If business rules allow empty content, verify that the service completes normally and the controller returns an appropriate completion status. Do not let behavior depend on whether the frontend happens to receive a chunk.

## 7. Testing Errors Before Any Chunk Arrives

Errors can occur before the provider emits any data, such as authentication errors, connection failures, or nonexistent models. Tests must confirm the error is propagated or mapped according to policy:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import java.time.Duration;

class StreamErrorTest {

    @Test
    void propagatesFailureBeforeFirstChunk() {
        Flux<String> source = Flux.error(
                new IllegalStateException("provider unavailable"));

        StepVerifier.create(source)
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                                && error.getMessage().equals("provider unavailable"))
                .verify(Duration.ofSeconds(1));
    }
}
```

In production tests, avoid depending on arbitrary exception messages from providers. Assert the internal error type or stable error code generated by your adapter/service. The example above uses a simple `IllegalStateException` to illustrate the `onError` signal.

## 8. Testing Errors After Partial Content Has Been Emitted

This is a critical streaming scenario: the consumer has already received several chunks, and then the publisher terminates with an error.

```java
@Test
void emitsPartialContentThenFails() {
    Flux<String> source = Flux.concat(
            Flux.just("First part ", "next part"),
            Flux.error(new IllegalStateException("connection lost")));

    StepVerifier.create(source)
            .expectNext("First part ")
            .expectNext("next part")
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                            && error.getMessage().equals("connection lost"))
            .verify(Duration.ofSeconds(1));
}
```

Do not expect `onComplete` after `onError`: these are mutually exclusive terminal signals. If the application uses `onErrorResume` to turn errors into a domain event, test the error event and verify that no `completed` event is emitted.

When an error occurs after the HTTP response has already sent part of its body, the server usually cannot change the initial status code. An SSE API can define an `error` event with a safe error code so the client can detect it; without such an event contract, the client may only see the connection close. Never include stack traces or raw exception messages in events sent to users.

## 9. Testing Timeouts and Silent Publishers

A publisher may emit no chunks and also fail to complete—for example, if the upstream connection hangs. This differs from `Flux.empty()`, which completes immediately with zero elements.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamTimeoutTest {

    @Test
    void timesOutWhenNoSignalArrives() {
        StepVerifier.withVirtualTime(() ->
                        Flux.<String>never().timeout(Duration.ofSeconds(5)))
                .thenAwait(Duration.ofSeconds(5))
                .expectError(TimeoutException.class)
                .verify(Duration.ofSeconds(1));
    }
}
```

`withVirtualTime` works when operators use a virtual scheduler supported by Reactor; construct the publisher inside the supplier so operators receive the substituted scheduler. Do not use `Thread.sleep()` to wait for timeouts in unit tests.

`timeout(Duration)` on a `Flux` typically limits the time waiting for the next signal; each new chunk can reset the wait window. It is well suited for detecting a silent stream. The overall request deadline must be managed separately, because a stream that keeps dripping tiny chunks might never trigger an idle timeout.

## 10. Testing Cancellation

When a subscriber cancels a subscription, the source can stop emitting data and release resources. You can use `Flux.create` to observe cancellation in unit tests:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamCancellationTest {

    @Test
    void propagatesCancellationToSource() {
        AtomicBoolean cancelled = new AtomicBoolean(false);

        Flux<String> source = Flux.create(sink -> {
            sink.onCancel(() -> cancelled.set(true));
            sink.next("Partial content");
        });

        StepVerifier.create(source)
                .expectNext("Partial content")
                .thenCancel()
                .verify(Duration.ofSeconds(1));

        assertTrue(cancelled.get());
    }
}
```

The test verifies that the consumer cancelled the subscription and the source received the cancellation callback. In a real adapter, verify that cancellation propagates to the HTTP response body or provider SDK and that resources are released. A fake publisher only proves Reactor behavior in the test layer; it does not prove the provider stopped processing the request.

Do not treat cancellation as a provider error. A user closing the page or clicking a stop button is valid behavior; metrics should distinguish cancellation from connection failures.

## 11. Testing Backpressure

Backpressure lets the subscriber request the number of elements to receive. Demand can be verified step by step:

```java
@Test
void emitsOnlyWhenSubscriberRequestsMore() {
    Flux<String> source = Flux.just("one", "two", "three");

    StepVerifier.create(source, 0)
            .thenRequest(1)
            .expectNext("one")
            .thenRequest(1)
            .expectNext("two")
            .thenCancel()
            .verify(Duration.ofSeconds(1));
}
```

This test verifies that the publisher honors demand in the Reactor example. An HTTP/provider adapter may have its own buffering; backpressure in the application does not necessarily stop the model from generating tokens immediately. Integration testing is needed to observe actual transport and cancellation behavior.

## 12. Testing Services with a Mocked Gateway

A unit test can mock `StreamingGateway` and verify that the service forwards chunks intact, converts empty streams into errors, and propagates upstream errors:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import java.time.Duration;

@ExtendWith(MockitoExtension.class)
class StreamingAssistantServiceTest {

    @Mock
    StreamingGateway gateway;

    @InjectMocks
    StreamingAssistantService service;

    @Test
    void returnsChunksFromGateway() {
        when(gateway.stream("hello"))
                .thenReturn(Flux.just("Hello ", "world"));

        StepVerifier.create(service.stream("hello"))
                .expectNext("Hello ", "world")
                .verifyComplete();

        verify(gateway).stream("hello");
    }

    @Test
    void convertsEmptyGatewayStreamToDomainError() {
        when(gateway.stream("empty"))
                .thenReturn(Flux.empty());

        StepVerifier.create(service.stream("empty"))
                .expectError(EmptyModelStreamException.class)
                .verify(Duration.ofSeconds(1));
    }

    @Test
    void propagatesGatewayError() {
        when(gateway.stream("failure"))
                .thenReturn(Flux.error(new IllegalStateException("upstream failed")));

        StepVerifier.create(service.stream("failure"))
                .expectError(IllegalStateException.class)
                .verify(Duration.ofSeconds(1));
    }
}
```

These tests do not call a real model, so they run fast and deterministically. Additional tests can cover empty chunks, whitespace chunks, errors after the first chunk, timeouts, and cancellation by configuring the corresponding publisher.

## 13. Testing SSE Endpoints with WebTestClient

If a controller transforms `Flux<String>` into Server-Sent Events, verify both the HTTP contract and the event sequence. A contract might define `delta`, `completed`, and `error` events:

```java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class StreamingController {

    private final StreamingAssistantService service;

    public StreamingController(StreamingAssistantService service) {
        this.service = service;
    }

    @GetMapping(value = "/api/assistant/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<StreamEvent>> stream(@RequestParam String prompt) {
        return service.stream(prompt)
                .map(chunk -> event("delta", chunk, null))
                .concatWithValues(event("completed", null, null))
                .onErrorResume(error -> Flux.just(
                        event("error", null, safeErrorCode(error))));
    }

    private ServerSentEvent<StreamEvent> event(
            String type, String text, String code) {
        return ServerSentEvent.builder(new StreamEvent(type, text, code))
                .event(type)
                .build();
    }

    private String safeErrorCode(Throwable error) {
        if (error instanceof EmptyModelStreamException) {
            return "EMPTY_STREAM";
        }
        return "STREAM_FAILED";
    }

    public record StreamEvent(String type, String text, String code) {
    }
}
```

In this example, the `completed` event is appended only when the source completes normally. If the source errors, `concatWithValues` does not emit the completion event, and `onErrorResume` emits an `error` event. `safeErrorCode` returns only allowlisted codes; never include exception messages or stack traces in SSE payloads.

Tests with `WebTestClient` can check status, content type, and events:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.FluxExchangeResult;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@WebFluxTest(StreamingController.class)
class StreamingControllerTest {

    @Autowired
    WebTestClient webTestClient;

    @MockBean
    StreamingAssistantService service;

    @Test
    void streamsDeltaThenCompletedEvent() {
        when(service.stream("hello"))
                .thenReturn(Flux.just("Hello ", "world"));

        var type = new ParameterizedTypeReference<ServerSentEvent<
                StreamingController.StreamEvent>>() {};

        FluxExchangeResult<ServerSentEvent<StreamingController.StreamEvent>> result =
                webTestClient.get()
                        .uri(uriBuilder -> uriBuilder
                                .path("/api/assistant/stream")
                                .queryParam("prompt", "hello")
                                .build())
                        .exchange()
                        .expectStatus().isOk()
                        .expectHeader().contentTypeCompatibleWith(
                                MediaType.TEXT_EVENT_STREAM)
                        .returnResult(type);

        StepVerifier.create(result.getResponseBody())
                .assertNext(event -> assertEquals("delta", event.data().type()))
                .assertNext(event -> assertEquals("delta", event.data().type()))
                .assertNext(event -> assertEquals("completed", event.data().type()))
                .verifyComplete();
    }
}
```

This example targets a WebFlux application and a Spring Boot version supporting the corresponding test slice. Depending on the version, the mock bean annotation may be replaced by a newer bean override mechanism. If the endpoint uses Spring MVC, streaming configuration and testing will differ.

## 14. Testing Errors and Empty Streams at the Controller Layer

With the event contract above, you can test an error after partial data:

```java
@Test
void mapsPartialFailureToErrorEvent() {
    when(service.stream("partial"))
            .thenReturn(Flux.concat(
                    Flux.just("partial content received"),
                    Flux.error(new IllegalStateException("provider failed"))));

    var type = new ParameterizedTypeReference<ServerSentEvent<
            StreamingController.StreamEvent>>() {};
    var result = webTestClient.get()
            .uri(uriBuilder -> uriBuilder.path("/api/assistant/stream")
                    .queryParam("prompt", "partial").build())
            .exchange()
            .expectStatus().isOk()
            .returnResult(type);

    StepVerifier.create(result.getResponseBody())
            .assertNext(event -> assertEquals("delta", event.data().type()))
            .assertNext(event -> {
                assertEquals("error", event.data().type());
                assertEquals("STREAM_FAILED", event.data().code());
            })
            .verifyComplete();
}
```

For an empty stream, the service converts `Flux.empty()` into `EmptyModelStreamException`, so the controller emits an `error` event with code `EMPTY_STREAM`. Tests must verify that no `completed` event is emitted in this case.

In real tests, each test should configure its own mock before calling the endpoint and obtain its own `FluxExchangeResult`. The snippet above illustrates asserting after the response has been produced; do not reuse a result from another test.

## 15. Testing Cancellation Over HTTP

The unit test with `Flux.create` proves Reactor cancellation. To test the endpoint as well, configure a fake gateway that emits one chunk and then waits for the consumer:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingCancellationHttpTest {

    @Test
    void clientCancellationReachesStreamingGateway() {
        AtomicBoolean upstreamCancelled = new AtomicBoolean(false);
        StreamingGateway gateway = prompt -> Flux.create(sink -> {
            sink.onCancel(() -> upstreamCancelled.set(true));
            sink.next("first chunk");
        });

        var service = new StreamingAssistantService(gateway);
        var controller = new StreamingController(service);
        WebTestClient client = WebTestClient.bindToController(controller).build();
        var type = new ParameterizedTypeReference<ServerSentEvent<
                StreamingController.StreamEvent>>() {};

        var result = client.get()
                .uri("/api/assistant/stream?prompt=cancel")
                .exchange()
                .expectStatus().isOk()
                .returnResult(type);

        StepVerifier.create(result.getResponseBody())
                .expectNextCount(1)
                .thenCancel()
                .verify(Duration.ofSeconds(1));

        assertTrue(upstreamCancelled.get());
    }
}
```

This test uses `WebTestClient.bindToController` to verify cancellation at the in-process WebFlux boundary. Use a real WebFlux server in integration tests when you need to verify that a client socket disconnect actually cancels the server-side subscription; in-process tests do not prove every proxy or network layer propagates disconnects immediately.

## 16. Testing Adapters with a Mock HTTP Server

Gateway fake unit tests do not test how the Spring AI provider adapter decodes the streaming protocol. To test the adapter, use a mock HTTP server such as MockWebServer or WireMock and return responses following the exact protocol of your provider.

Scenarios to simulate:

- Valid SSE with multiple events/chunks and a terminal event.
- Response stream with no content events.
- Chunks containing empty strings or whitespace.
- Provider returning an HTTP error before the stream starts.
- Connection closing abruptly after a few events.
- Event payload containing malformed JSON or missing required fields.
- Client cancelling while the response is still open.
- Headers or content types violating the contract.

Provider SSE formats vary. Use fixtures matching the specific adapter/model integration under test; do not assume one generic framing format across all providers. There is no need to call the real provider API for every error branch.

## 17. Do Not Blindly Retry After Partial Output

If a stream fails before the first chunk, policy may allow retrying on transient errors within the remaining deadline. If the stream has already emitted partial content, retrying and appending new data can produce duplicated or incoherent answers.

Tests must verify the exact policy:

- Retryable errors before the first chunk may trigger a bounded number of new attempts.
- Errors after the first chunk do not automatically append a new stream onto old content.
- If the product allows retrying after partial output, the client must receive a new attempt ID or reset event to clear old partial content before displaying the new result.
- User cancellation does not trigger retries.
- Validation errors or non-retryable errors do not trigger new attempts.

Do not only assert mock invocation counts; inspect the event sequence sent to the client to ensure content from two attempts is never mixed.

## 18. Testing Model Non-Determinism

Models can produce different content across runs even with the same prompt. Unit tests for streaming logic should not depend on an exact answer from a real model.

Verify stable properties instead:

- The publisher emits data according to contract.
- Chunks preserve order and concatenate without losing spaces.
- The stream terminates with `complete` or `error` per policy.
- Empty streams, blank chunks, timeouts, and cancellations are handled distinctly.
- SSE events have the expected types and schemas.
- No content is emitted after cancellation.

For evaluation tests using a real model, grade content-level criteria such as relevance, completeness, safety, or structure; never assert exact output strings unless the problem has a strictly deterministic answer. Record the model/version, prompt version, and run conditions for comparison.

## 19. Common Streaming Testing Pitfalls

| Test Mistake | Why It Is Bad | How to Improve |
| --- | --- | --- |
| Using `Thread.sleep()` to wait for chunks | Tests become slow and flaky. | Use `StepVerifier`, virtual time, or synchronization signals. |
| Omitting timeouts on `verify()` | Tests can hang indefinitely. | Use `verify(Duration)` in asynchronous tests. |
| Only testing `Flux.just(...)` | Misses empty streams, errors, timeouts, and cancellation. | Write dedicated tests for each terminal behavior. |
| Treating `Flux.empty()` like `Flux.just("")` | Misses the distinction between zero items and an empty chunk. | Test both cases independently. |
| Only testing errors before the first chunk | Misses failures after partial output. | Use `Flux.concat(data, Flux.error(...))`. |
| Only checking that controller returns 200 | Fails to verify event sequence or error contract. | Inspect the response body with `StepVerifier`. |
| Mocking the entire `ChatClient` fluent chain in every test | Tests become coupled to implementation and hard to maintain. | Extract a gateway interface and mock at the service boundary. |
| Not verifying upstream cancellation | Can keep consuming resources after the client disconnects. | Attach cancellation hooks and write integration tests. |
| Asserting exact real-model content | Tests depend on non-deterministic output. | Use fakes for contract tests and evaluations for quality. |

## 20. Streaming Testing Checklist

- Test exists for a stream emitting multiple chunks and completing normally.
- Separate tests exist for `Flux.empty()` and `""` chunks.
- Test exists for whitespace-only chunks to preserve content boundaries.
- Test exists for errors before the first chunk.
- Test exists for errors after one or more chunks.
- Test exists for timeouts when a stream goes silent.
- Test exists for cancellation and verifies upstream receives cancellation.
- Test exists for backpressure if the application relies on demand.
- Tests exist for SSE status, content type, event ordering, and error events.
- Integration test exists with a mock HTTP server for the provider adapter.
- Timeouts are set on every test that can block/wait.
- Cancellation is not retried, and partial output is not merged with new attempts outside policy.
- Fixed output from a real model is never used as an oracle for unit tests.

## Takeaways

Streaming is a sequence of reactive signals, not just a split text string. `StepVerifier` helps test chunk order, completion, errors, timeouts, demand, and cancellation. Always distinguish `Flux.empty()` from empty or whitespace chunks; each has its own meaning and must follow application policy.

Hide `ChatClient` behind a gateway so service unit tests can use fake publishers. Use `WebTestClient` to test the HTTP/SSE contract and a mock HTTP server to test the provider adapter. Pay special attention to verifying that cancellation propagates upstream and that failures after partial output do not mix attempts. Contract tests should assert stable signals and structure, while generated text quality is measured through evaluations suited to model non-determinism.

## Self-Check Questions

1. Distinguish `Flux.empty()`, `Flux.just("")`, and `Flux.just("   ")`.
2. Which signals of a `Flux` can `StepVerifier` verify?
3. Why should errors before the first chunk and errors after partial output be tested separately?
4. How do you verify that cancellation is propagated to the upstream source?
5. Why does `timeout(Duration)` on a `Flux` usually not replace an overall request deadline?
6. What should be tested using unit tests, `WebTestClient`, and a mock HTTP server?
