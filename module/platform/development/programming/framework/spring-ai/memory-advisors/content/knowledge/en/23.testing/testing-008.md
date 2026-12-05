# Testing Streaming with StepVerifier for Completion, Errors, and Cancellation

> **Chapter:** Testing  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Goal:** Test the `ChatClient.stream()` path, `Flux` chains in Spring AI, and how conversational memory (`ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`) reacts when a stream finishes normally, fails, or is cancelled. Focuses on history consistency, privacy, cost, timeouts, and test repeatability.

## 1. Context: one response can end in three ways

A Spring AI tutor streams an answer piece by piece when a learner asks:

> “Please explain MessageWindowChatMemory and show a Java example.”

In streaming mode, `ChatClient` does not wait for the entire reply before sending text to the UI. It returns a `Flux<String>` or `Flux<ChatResponse>`, and each subscription can pass through three distinct termination outcomes:

1. **Completion:** chunks are emitted and the source sends `onComplete`.
2. **Error:** some chunks may have emitted before `onError` occurs.
3. **Cancellation:** the user closes the tab, the HTTP client disconnects, the UI clicks Stop, or the test sends `cancel`. There is no guarantee of receiving `onComplete` or `onError` from the publisher after cancellation.

In a memory-backed app, these three outcomes raise business questions: should partial answers be saved into `ChatMemoryRepository`? Should a cancelled call count as a complete turn? Could `VectorStore` already have written semantic memory? Could a tool call or embedding request still be running?

**`StepVerifier`** from `reactor-test` asserts the exact Reactive Streams signal sequence instead of waiting only for the final result or relying on `Thread.sleep()`.

### Learning outcomes

After this lesson, you can:

1. Use `StepVerifier` with `Flux<String>`, `Flux<ChatResponse>`, and `ChatClient.stream()`.
2. Distinguish `onNext`, `onComplete`, `onError`, and `cancel`.
3. Write completion tests using `verifyComplete()` or `expectComplete().verify(...)`.
4. Write error tests using `expectError()`, `expectErrorMatches()`, and `expectErrorSatisfies()`, inspecting root causes.
5. Write cancellation tests using `thenCancel()`, observing `doOnCancel` and `doFinally(SignalType.CANCEL)`.
6. Verify **no further items emit after cancellation**, along with timeouts and publisher-level backpressure.
7. Use `StepVerifier.withVirtualTime` for pipelines using compatible scheduler/time operators.
8. Stub `ChatModel.stream(Prompt)` to test `ChatClient.stream().content()` without calling a live provider.
9. Assess how complete/error/cancel affect conversational memory and semantic memory writes.
10. Recognize the limits of Reactor unit tests compared to HTTP client disconnects, JDBC, Vector Stores, and production side effects.

## 2. Reactive Streams: signal ordering matters

A `Publisher` follows a core contract:

~~~mermaid
stateDiagram-v2
    [*] --> SUBSCRIBED: onSubscribe
    SUBSCRIBED --> EMITTING: request(n), onNext
    EMITTING --> EMITTING: onNext (0..n)
    SUBSCRIBED --> COMPLETED: onComplete
    EMITTING --> COMPLETED: onComplete
    SUBSCRIBED --> FAILED: onError
    EMITTING --> FAILED: onError
    SUBSCRIBED --> CANCELLED: cancel
    EMITTING --> CANCELLED: cancel
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Three foundational notes:

- **`onNext` does not require a chunk to be a complete sentence.** A single word or half a clause is still a valid stream element.
- **`onComplete` and `onError` are terminal signals from the publisher.** A publisher emits at most one valid terminal signal; `cancel` is an action by the subscriber requesting to stop the subscription, **not a third terminal signal sent by the publisher**.
- **`cancel` does not prove the backend finished aborting external work.** The provider may already have received the prompt, a tool may already have caused a side effect, or results may sit in another queue.

Example of three signal sequences for the same request:

~~~text
Success:
  onSubscribe -> request -> onNext("Hello") -> onNext(" there") -> onComplete

Error:
  onSubscribe -> request -> onNext("Working...") -> onError(ProviderException)

Cancellation:
  onSubscribe -> request -> onNext("Working...")
              -> subscriber.cancel()
  No subsequent onComplete or onError is expected.
~~~

### 2.1. What does StepVerifier actually do?

`StepVerifier` creates a test subscriber, subscribes to the publisher, requests items, checks signals in exact order, and reports assertion failures on mismatches.

| API | Purpose |
| --- | --- |
| `StepVerifier.create(flux)` | Creates a test scenario for an existing Publisher |
| `expectSubscription()` | Expects `onSubscribe` |
| `expectNext("A")` | Next element equals the given value |
| `expectNextMatches(predicate)` | Checks the next element against a predicate |
| `assertNext(consumer)` | Runs arbitrary assertions on one element |
| `expectNextCount(n)` | Counts the next `n` elements |
| `expectComplete()` | Expects the publisher to emit `onComplete` |
| `expectError(Class)` | Expects the publisher to emit `onError` of that type |
| `expectErrorMatches(predicate)` | Asserts a predicate on the error |
| `thenCancel()` | Sends subscription cancellation after prior steps |
| `verify()` / `verify(Duration)` | Runs the scenario and blocks until completion/timeout |
| `verifyComplete()` / `verifyError(...)` | Shorthand combining terminal expectation and verify |

**Always end a scenario with a verify call.** Building `StepVerifier.create(...).expectNext(...)` without calling `verify...` does not run the test.

## 3. Dependencies and test environment

Use a Spring AI/Spring Boot BOM aligned with your application's JDK version. For Reactor unit tests:

**Maven:**

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

**Gradle:**

~~~groovy
testImplementation 'io.projectreactor:reactor-test'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
~~~

In a Spring Boot project with a matching `spring-boot-dependencies`/BOM, avoid pinning a Reactor version different from `reactor-core` or forcing incompatible transitive dependencies.

Examples in this lesson use:

- JUnit Jupiter (`org.junit.jupiter.api.Test`).
- Reactor `Flux`, `Mono`, `SignalType`.
- `reactor.test.StepVerifier`.
- Mockito when mocking `ChatModel`.
- Spring AI classes matching the API line referenced in official docs.

**No LLM keys, vector servers, or real databases are needed** for Flux-level tests and ChatClient tests with fake models. Dedicated integration tests require test backends and non-sensitive data.

## 4. Simplest completion test: verifyComplete

A `Flux.just(...)` terminates normally after emitting all items.

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class SimpleCompletionTest {

    @Test
    void emitsTwoChunksThenCompletes() {

        Flux<String> chunks =
                Flux.just("Hello", " world");

        StepVerifier.create(chunks)
                .expectNext("Hello")
                .expectNext(" world")
                .verifyComplete();
    }
}
~~~

This scenario checks not only the two strings, but also that the publisher emits **`onComplete`** afterward. If the source hangs indefinitely after `" world"`, the test fails.

### 4.1. Why require a timeout?

Per the `StepVerifier` API, `verify()` can block indefinitely if no default timeout is configured and the publisher never emits a terminal signal. CI tests should never hang on a `Flux.never()` source.

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class BoundedCompletionTest {

    @Test
    void verifiesCompletionWithinLimit() {

        Flux<String> chunks =
                Flux.just("A", "B");

        StepVerifier.create(chunks)
                .expectNext("A", "B")
                .expectComplete()
                .verify(Duration.ofSeconds(2));
    }
}
~~~

`Duration.ofSeconds(2)` is a **test wait limit**, not a default ChatModel SLA. Avoid tiny timeouts that turn tests flaky when CI is busy.

### 4.2. Checking content without locking exact chunk boundaries

Providers may split “Hello world” into one, two, or many chunks. Avoid integration tests that hardcode character splits the provider never guarantees.

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AggregatedContentTest {

    @Test
    void verifiesAssembledMeaningInsteadOfChunkCount() {

        Flux<String> chunks =
                Flux.just("Chat", "Memory", " stores context.");

        StepVerifier.create(
                        chunks.reduce(new StringBuilder(),
                                        StringBuilder::append)
                                .map(StringBuilder::toString))
                .assertNext(text ->
                        assertEquals(
                                "ChatMemory stores context.",
                                text))
                .verifyComplete();
    }
}
~~~

For plain text, you can use `collectList()` and `String.join(...)`; never run `reduce`/`collectList` on an infinite or unbounded stream. When testing cancellation, cancel directly rather than collecting the whole stream first.

### 4.3. Testing an empty stream that still completes

~~~java
@Test
void emptyStreamCompletesWithoutContent() {
    StepVerifier.create(Flux.<String>empty())
            .verifyComplete();
}
~~~

**`Flux.empty()` and `Flux.never()` differ**: empty emits `onComplete` immediately; never emits no terminal signal at all. This matters when a backend has no data or a model hangs.

## 5. Testing errors: onError is not onComplete

An LLM provider may fail after streaming part of a reply, or fail immediately upon subscription.

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamErrorTest {

    @Test
    void propagatesFailureAfterPartialText() {

        Flux<String> chunks =
                Flux.concat(
                        Flux.just("Explaining..."),
                        Flux.error(new IllegalStateException(
                                "provider unavailable")));

        StepVerifier.create(chunks)
                .expectNext("Explaining...")
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && "provider unavailable".equals(
                                error.getMessage()))
                .verify(Duration.ofSeconds(2));
    }
}
~~~

The answer emitted partially yet **did not complete**; the app should not treat the text before the error as a fully verified assistant reply unless business rules explicitly store partial responses.

### 5.1. Distinguishing errors on subscribe vs. errors after onNext

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(
                Flux.<String>error(
                        new IllegalArgumentException("Invalid request")))
        .expectError(IllegalArgumentException.class)
        .verify();
~~~

This fails right before emitting any content. Even though both emit `onError`, UI and memory behavior can differ from failing after 200 tokens.

### 5.2. Asserting error types and messages without relying on stack traces

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

StepVerifier.create(
                Flux.<String>error(
                        new IllegalStateException("rate limited")))
        .expectErrorSatisfies(error -> {
            assertInstanceOf(
                    IllegalStateException.class, error);
            assertEquals("rate limited",
                    error.getMessage());
        })
        .verify();
~~~

When providers have custom exception hierarchies or wrap `WebClientResponseException`, assert **stable** properties like HTTP status or retryable codes rather than full stack traces or log messages that vary across versions.

### 5.3. onErrorResume changes the contract

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> recovered =
        Flux.<String>error(new IllegalStateException("model error"))
                .onErrorResume(e ->
                        Flux.just("[Unable to reply right now]"));

StepVerifier.create(recovered)
        .expectNext("[Unable to reply right now]")
        .verifyComplete();
~~~

The `recovered` publisher **completes successfully** because the error was converted into fallback text. That may be fine if the UI needs a message, yet the fallback must never be persisted as a normal model response or hide error metrics.

With a Memory Advisor, check where fallback sits in the chain: if fallback sits **inside** an Advisor responsible for saving, the Advisor sees a completed response and may save the fallback message. If fallback sits **after** the entire ChatClient stream, save behavior differs. Never infer storage from whether the final Flux completed.

## 6. Testing cancellation: thenCancel and cleanup hooks

**`thenCancel()` is an explicit action by the test subscriber**. It does not wait for the publisher to emit `onComplete`. To test cancellation, use a source that does not complete too early:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamCancellationTest {

    @Test
    void cancellationReachesTheSource() {

        AtomicBoolean cancelled = new AtomicBoolean();

        Flux<String> chunks =
                Flux.concat(
                        Flux.just("First"),
                        Flux.<String>never())
                    .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(chunks)
                .expectNext("First")
                .thenCancel()
                .verify(Duration.ofSeconds(2));

        assertTrue(cancelled.get());
    }
}
~~~

Why not use `Flux.just("First")` to test cancellation? A finite source can emit `onComplete` right after `onNext` before the test sends cancel, failing to exercise the “still running” state.

### 6.1. doFinally distinguishes terminal signals

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class FinalSignalTest {

    @Test
    void seesCancellationInsteadOfCompletion() {
        AtomicReference<SignalType> signal =
                new AtomicReference<>();

        Flux<String> chunks =
                Flux.concat(
                        Flux.just("Replying"),
                        Flux.<String>never())
                    .doFinally(signal::set);

        StepVerifier.create(chunks)
                .expectNext("Replying")
                .thenCancel()
                .verify(Duration.ofSeconds(2));

        assertEquals(SignalType.CANCEL, signal.get());
    }
}
~~~

`doFinally` can run after the signal propagates downstream; on real threads/schedulers, observing hooks may require latches or `PublisherProbe` rather than reading a variable immediately after `verify` and assuming all async side effects finished. Here execution is synchronous to keep the test deterministic.

### 6.2. Do not confuse doOnCancel with doOnComplete

| Hook | When invoked? | What you cannot infer |
| --- | --- | --- |
| `doOnComplete` | Source emits `onComplete` | User never cancelled |
| `doOnError` | Source emits `onError` | All side effects were rolled back |
| `doOnCancel` | Subscription cancelled through hook layer | Provider stopped billing |
| `doFinally(SignalType.COMPLETE)` | Ended by completion | Data committed to database |
| `doFinally(SignalType.ON_ERROR)` | Ended by error | UI received zero chunks |
| `doFinally(SignalType.CANCEL)` | Ended by cancellation | External infrastructure finished closing |

`doOnCancel` fits metrics and resource cleanup. **Memory consistency** must still be protected by an explicit commit policy: cancel hooks may never run if the process crashes or disconnects outside Reactor's control.

## 7. Backpressure: request(n) is not cancel

Reactive Streams lets subscribers **request item counts**. `StepVerifier.create(publisher, initialRequest)` checks `request(n)`, though that does not equal the number of tokens a model generates.

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicLong;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class BackpressureTest {

    @Test
    void requestsChunksInTwoBatches() {
        AtomicLong requested = new AtomicLong();

        Flux<Integer> source =
                Flux.range(1, 3)
                        .doOnRequest(requested::addAndGet);

        StepVerifier.create(source, 0)
                .expectSubscription()
                .thenRequest(1)
                .expectNext(1)
                .thenRequest(2)
                .expectNext(2, 3)
                .verifyComplete();

        assertTrue(requested.get() >= 3);
    }
}
~~~

From downstream `request(1)` you **cannot conclude** the SDK/HTTP provider generated only one token: intermediate layers may buffer, or the provider may keep generating without generation-level backpressure.

### 7.1. take(1) can fool completion tests

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> upstream =
        Flux.concat(Flux.just("Part one"),
                    Flux.<String>never());

StepVerifier.create(upstream.take(1))
        .expectNext("Part one")
        .verifyComplete();
~~~

The test **passes** even though `upstream` never emitted `onComplete`. `take(1)` consumes one item, cancels upstream, **and emits `onComplete` downstream**. Using `take(1)` to assert “ChatModel completed” or “Memory Advisor wrote the final response” draws a false conclusion.

### 7.2. PublisherProbe confirms the source was cancelled

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

class ProbeCancelTest {

    @Test
    void propagatesCancellationToPendingSource() {
        PublisherProbe<String> pending =
                PublisherProbe.of(Flux.<String>never());

        Flux<String> source = Flux.concat(
                Flux.just("Explaining"),
                pending.flux());

        StepVerifier.create(source)
                .expectNext("Explaining")
                .thenCancel()
                .verify(Duration.ofSeconds(2));

        pending.assertWasSubscribed();
        pending.assertWasCancelled();
    }
}
~~~

`PublisherProbe` proves the test source subscription was cancelled—not that a live provider stopped billing or a tool rolled back.

## 8. Using virtual time to test time-based operators

`StepVerifier.withVirtualTime` swaps the scheduler for supported Reactor operators, so tests do not wait in wall-clock time for `interval` or `delay`.

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class VirtualTimeChunksTest {

    @Test
    void receivesThreeScheduledChunks() {
        StepVerifier.withVirtualTime(() ->
                        Flux.interval(Duration.ofSeconds(5))
                                .take(3)
                                .map(n -> "chunk-" + n))
                .expectSubscription()
                .thenAwait(Duration.ofSeconds(15))
                .expectNext("chunk-0", "chunk-1", "chunk-2")
                .verifyComplete();
    }
}
~~~

Create `Flux.interval` **inside the lambda**; creating it outside may capture the real scheduler and break virtual time.

### 8.1. expectNoEvent must come after expectSubscription

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
                Mono.delay(Duration.ofSeconds(3)))
        .expectSubscription()
        .expectNoEvent(Duration.ofSeconds(2))
        .thenAwait(Duration.ofSeconds(1))
        .expectNext(0L)
        .verifyComplete();
~~~

If you omit `expectSubscription()`, `expectNoEvent` fails because the subscription signal arrives before the delay expires.

### 8.2. The timeout operator vs. StepVerifier's verify timeout

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
                Flux.<String>never()
                        .timeout(Duration.ofSeconds(3)))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectError(TimeoutException.class)
        .verify();
~~~

`timeout(Duration)` **turns a slow source into `onError(TimeoutException)`**, whereas `verify(Duration)` merely bounds how long the test waits; a test timeout is not an error signal from the publisher.

Virtual time **does not speed up** live LLM HTTP calls, JDBC, Vector Stores, custom `Thread.sleep()` calls, or custom non-replaced schedulers. For real integration, use fake models, latches, or isolated environments.

## 9. Testing ChatClient.stream() with a fake ChatModel

`ChatModel.stream(Prompt)` returns `Flux<ChatResponse>`. `ChatClient.prompt().stream().content()` exposes `Flux<String>`. You can use a Mockito mock model instead of a metered provider.

### 9.1. Response chunk fixture

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

public final class ChatResponseFixtures {

    private ChatResponseFixtures() {
    }

    public static ChatResponse textChunk(String text) {
        return new ChatResponse(List.of(
                new Generation(new AssistantMessage(text))));
    }
}
~~~

The mock response carries text deltas without usage or finish reason. With live providers, individual `ChatResponse` items may also carry tool-call deltas, reasoning, or metadata.

### 9.2. ChatClient completion test

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ChatClientStreamSuccessTest {

    @Test
    void returnsTwoTextChunksAndCompletes() {
        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(Flux.just(
                        ChatResponseFixtures.textChunk("Hello"),
                        ChatResponseFixtures.textChunk(" world")));

        ChatClient client = ChatClient.builder(model).build();

        StepVerifier.create(
                        client.prompt()
                                .user("Hi")
                                .stream()
                                .content())
                .expectNext("Hello", " world")
                .expectComplete()
                .verify(Duration.ofSeconds(3));
    }
}
~~~

This is a **ChatClient unit test without a Memory Advisor**, so it proves nothing about memory writes or clears.

### 9.3. ChatClient mid-stream error test

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ChatClientStreamFailureTest {

    @Test
    void propagatesErrorAfterPartialContent() {
        ChatModel model = mock(ChatModel.class);
        RuntimeException failure =
                new IllegalStateException("provider disconnected");

        when(model.stream(any(Prompt.class)))
                .thenReturn(Flux.concat(
                        Flux.just(ChatResponseFixtures
                                .textChunk("First part")),
                        Flux.error(failure)));

        ChatClient client = ChatClient.builder(model).build();

        StepVerifier.create(
                        client.prompt()
                                .user("Explain memory")
                                .stream()
                                .content())
                .expectNext("First part")
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && "provider disconnected".equals(
                                error.getMessage()))
                .verify(Duration.ofSeconds(3));
    }
}
~~~

Some Advisors or providers wrap exceptions. In integration tests, check stable error categories/outcomes rather than exact SDK message prose.

### 9.4. ChatClient propagating cancellation to the model Flux

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ChatClientStreamCancelTest {

    @Test
    void cancellingClientCancelsFakeModel() {
        AtomicBoolean cancelled = new AtomicBoolean();
        ChatModel model = mock(ChatModel.class);

        Flux<ChatResponse> modelStream =
                Flux.concat(
                        Flux.just(ChatResponseFixtures
                                .textChunk("Replying")),
                        Flux.<ChatResponse>never())
                    .doOnCancel(() -> cancelled.set(true));

        when(model.stream(any(Prompt.class)))
                .thenReturn(modelStream);

        ChatClient client = ChatClient.builder(model).build();

        StepVerifier.create(
                        client.prompt()
                                .user("Test stream")
                                .stream()
                                .content())
                .expectNext("Replying")
                .thenCancel()
                .verify(Duration.ofSeconds(3));

        assertTrue(cancelled.get());
    }
}
~~~

This conclusion is scoped to a fake model and an Advisor-free pipeline. Adding a `StreamAdvisor`, tool calling, or memory requires re-testing the cancel path. Never infer that a real HTTP provider actually stopped generating tokens.

### 9.5. Content, ChatResponse, and ChatClientResponse

~~~java
import reactor.core.publisher.Flux;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.model.ChatResponse;

Flux<String> content = client.prompt()
        .user("Question").stream().content();

Flux<ChatResponse> responses = client.prompt()
        .user("Question").stream().chatResponse();

Flux<ChatClientResponse> advised = client.prompt()
        .user("Question").stream().chatClientResponse();
~~~

These three variables are **three separate prompts**, not three free views of one running request. Subscribing to all three triggers multiple model calls.

- `content()` suits tests checking only text chunks.
- `chatResponse()` is needed when inspecting metadata, generations, or finish reasons.
- `chatClientResponse()` includes advisor context when present, fitting tests of Advisor-propagated data.

Never assume usage or finish reason appears on every chunk; a cancelled stream may never receive trailing metadata.

## 10. Watch out for multiple subscriptions

A cold `Flux` can re-execute its publisher on every subscription:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ColdPublisherTest {

    @Test
    void newSubscriptionStartsNewSourceRun() {
        AtomicInteger invocations = new AtomicInteger();

        Flux<String> source = Flux.defer(() -> {
            invocations.incrementAndGet();
            return Flux.just("Done");
        });

        StepVerifier.create(source)
                .expectNext("Done")
                .verifyComplete();

        StepVerifier.create(source)
                .expectNext("Done")
                .verifyComplete();

        assertEquals(2, invocations.get());
    }
}
~~~

Never call `subscribe()` separately just to log before returning the raw Flux to HTTP: that can trigger **two model calls**, double billing, and duplicate memory writes. Use `doOnNext`/`doFinally` on the single pipeline with redaction and safe labels. `cache()`/`share()` alter semantics and risk sharing data across users, so scope and TTL must be explicit.

## 11. Conversational memory and the three stream termination states

In the `SPRING_AI_MEMORY_ADVISORS` module, pure Flux tests are not enough. You must know what happens to:

- `MessageChatMemoryAdvisor` and `ChatMemoryRepository` when a model stream completes, errors, or cancels.
- `VectorStoreChatMemoryAdvisor` when retrieval succeeded while the memory write may or may not have completed.
- `Session Memory` when event logs append at multiple stages.
- `ChatClient` with multiple Advisors or tool loops performing extra work.

### 11.1. Never infer DB state directly from a signal

| Signal at subscriber | Known with certainty | **Not** yet known |
| --- | --- | --- |
| `onComplete` | This publisher finished normally | Memory committed, tools finished, logs durable |
| `onError` | This publisher failed | User saw zero chunks, memory stayed untouched |
| `cancel` | Subscriber requested cancellation | Provider/Advisor/DB/tool actually stopped |
| `doFinally(CANCEL)` | Reactor chain reached hook via cancel | All external resources stopped cleanly |
| `timeout` turned into `onError` | Timeout operator emitted error | External side effects rolled back |

If your business policy is “save only complete replies,” define an explicit commit boundary. Never use `doOnNext(chunk -> chatMemory.add(...))` to write each chunk as an assistant message: on error/cancel, partial fragments get mistaken for complete replies, bloating the window and breaking turn boundaries.

### 11.2. Recommended persistence policy matrix

| Branch | Save user message? | Save final assistant? | Business event log |
| --- | --- | --- | --- |
| Complete + commit confirmed | Per app policy | **Yes**, if still authorized | `COMPLETED` |
| Error before first chunk | Depends on attempt logging rules | Never save fake final | `FAILED` |
| Error after chunks | Per app; never treat partial as final | **No**, unless explicitly typed partial | `PARTIAL/FAILED` |
| Cancel after chunks | Per app; never treat cancel as success | **No**, unless explicit policy | `CANCELLED` |
| Delete mid-stream | Block writes via tombstone/epoch | Never if access revoked | `DELETION_REJECTED` or minimal audit |
| Tool side effect committed | Record external event state | Do not infer from Flux end | Dedicated tool event |

This is a **recommended application policy**, not a guarantee automatically enforced by every version of `MessageChatMemoryAdvisor`. In Spring AI 2.1.0, `ChatMemory`/`ChatMemoryRepository`/`MessageChatMemoryAdvisor` are deprecated, with docs guiding users toward Session Memory (append-only logs + prompt views). In both architectures, tests must inspect **actually persisted records**, not only the Flux.

### 11.3. One call is not the entire history

`MessageChatMemoryAdvisor` retrieves messages for `conversationId`; `MessageWindowChatMemory` normally keeps up to N messages per window policy, not N tokens. A completed streaming turn updates the repository snapshot.

If the application needs full history, auditing, or partial-state tracking, maintain a dedicated history/event log rather than treating `MessageWindowChatMemory` as a complete event archive.

## 12. Designing a writer that commits only on upstream completion

To illustrate testing persistence without depending on internal Advisor mechanics, build an **app-owned policy**: accumulate text for persistence while still emitting chunks immediately; attempt commit only when the source emits `onComplete`.

First, an application-owned contract:

~~~java
public interface CompletedTurnStore {

    // Must verify conversationId authorization,
    // version/epoch, and idempotency on commit.
    void commitComplete(
            String verifiedConversationId,
            String question,
            String completeAnswer);
}
~~~

### 12.1. Implementing the Flux pipeline

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class CompleteOnlyStreamWriter {

    private final CompletedTurnStore store;

    public CompleteOnlyStreamWriter(
            CompletedTurnStore store) {
        this.store = store;
    }

    public Flux<String> attach(
            String verifiedConversationId,
            String question,
            Flux<String> source) {

        return Flux.defer(() -> {
            StringBuilder answer = new StringBuilder();

            return source
                    .doOnNext(answer::append)
                    .concatWith(Mono.defer(() -> {
                        store.commitComplete(
                                verifiedConversationId,
                                question,
                                answer.toString());

                        return Mono.<String>empty();
                    }));
        });
    }
}
~~~

**Why use `Flux.defer`?** Every subscription gets its own `StringBuilder`, sharing no state across requests. `concatWith` subscribes to `Mono.defer` only when the upstream source emits **`onComplete`**. If upstream emits `onError`, the commit never runs; if the subscriber cancels early, the commit is never subscribed to.

**Important limitations:**

- This handles **text streams** only and can consume significant RAM on long replies. Bound output size or enforce buffer quotas.
- `commitComplete` is synchronous. In production WebFlux, never block the event loop with JDBC; offload commits to a bounded scheduler while preserving completion ordering, and thoroughly test cancellation/transactions.
- `concatWith` is not an atomic barrier against DELETE or crashes. `commitComplete` itself must verify the conversation is still `ACTIVE` and its epoch/revision matches **inside the commit transaction**; otherwise a cancelled/deleted turn can still sneak in during a race.
- If another Memory Advisor also writes automatically, this “complete-only” contract **does not block that other writer**. Enforce a single write owner or decorate the repository to protect every write path.
- On upstream error/cancel, a tool or Vector Store may already have received writes; never infer “zero side effects anywhere.”

### 12.2. JUnit: commit runs only on completion

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CompleteOnlyWriterSuccessTest {

    @Test
    void commitsOnlyAfterAllChunks() {
        CompletedTurnStore store =
                mock(CompletedTurnStore.class);

        CompleteOnlyStreamWriter writer =
                new CompleteOnlyStreamWriter(store);

        Flux<String> output = writer.attach(
                "verified-C1",
                "Explain memory",
                Flux.just("Conversational ", "chat ", "memory"));

        StepVerifier.create(output)
                .expectNext("Conversational ", "chat ", "memory")
                .expectComplete()
                .verify(Duration.ofSeconds(2));

        verify(store).commitComplete(
                "verified-C1",
                "Explain memory",
                "Conversational chat memory");
    }
}
~~~

### 12.3. JUnit: onError does not commit final

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CompleteOnlyWriterErrorTest {

    @Test
    void doesNotCommitOnError() {
        CompletedTurnStore store =
                mock(CompletedTurnStore.class);

        Flux<String> source = Flux.concat(
                Flux.just("Replying..."),
                Flux.error(new IllegalStateException(
                        "provider failed")));

        Flux<String> result =
                new CompleteOnlyStreamWriter(store)
                        .attach(
                                "verified-C1",
                                "Question",
                                source);

        StepVerifier.create(result)
                .expectNext("Replying...")
                .expectError(IllegalStateException.class)
                .verify(Duration.ofSeconds(2));

        verify(store, never()).commitComplete(
                anyString(), anyString(), anyString());
    }
}
~~~

### 12.4. JUnit: cancel does not commit final

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CompleteOnlyWriterCancelTest {

    @Test
    void doesNotCommitWhenSubscriberCancels() {
        CompletedTurnStore store =
                mock(CompletedTurnStore.class);

        Flux<String> source = Flux.concat(
                Flux.just("Partial answer"),
                Flux.<String>never());

        Flux<String> result =
                new CompleteOnlyStreamWriter(store)
                        .attach(
                                "verified-C1",
                                "Question",
                                source);

        StepVerifier.create(result)
                .expectNext("Partial answer")
                .thenCancel()
                .verify(Duration.ofSeconds(2));

        verify(store, never()).commitComplete(
                anyString(), anyString(), anyString());
    }
}
~~~

These three tests catch a specific business bug: `commitComplete` runs only when the source genuinely finishes. They **do not** verify repository atomicity, authorization enforcement, or that cancelled callbacks produced no external side effects.

### 12.5. JUnit: failure at commit time

If the DB rejects the write because the conversation was deleted, the pipeline **must never emit `onComplete` as if it succeeded**.

~~~java
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CommitFailureTest {

    @Test
    void convertsCommitFailureToStreamError() {
        CompletedTurnStore store =
                mock(CompletedTurnStore.class);

        doThrow(new IllegalStateException(
                "conversation deleted"))
                .when(store)
                .commitComplete(
                        "verified-C1",
                        "Question",
                        "Answered");

        Flux<String> result =
                new CompleteOnlyStreamWriter(store).attach(
                        "verified-C1",
                        "Question",
                        Flux.just("Answered"));

        StepVerifier.create(result)
                .expectNext("Answered")
                .expectErrorMatches(e ->
                        e instanceof IllegalStateException
                        && "conversation deleted".equals(
                                e.getMessage()))
                .verify(Duration.ofSeconds(2));
    }
}
~~~

The error signal arrives **after text was already emitted**: in a streaming UI, the user already saw the reply. That is why you must separate **streamed text** from **committed history**. If your product forbids displaying a reply before commit succeeds, buffer the entire answer, commit, and only then emit—trading away real-time streaming UX.

## 13. How to test MessageChatMemoryAdvisor and a real repository

`CompleteOnlyStreamWriter` illustrates a **custom policy**, whereas `MessageChatMemoryAdvisor` has its own implementation and scheduling. When wiring the Advisor, write **characterization tests** against your exact Spring AI/BOM version.

Test setup:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
        .maxMessages(12)
        .build();

ChatClient clientWithMemory = ChatClient.builder(fakeModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor
                        .builder(memory).build())
        .build();
~~~

`fakeModel` is a mock/fake `ChatModel` returning known `Flux<ChatResponse>` streams. Across each branch:

1. Use an **isolated conversation ID** authorized by the test service.
2. Read `memory.get(id)` before subscribing.
3. Subscribe to `clientWithMemory.prompt().user(...).advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, id)).stream().content()` using `StepVerifier`.
4. Wait for all Advisor/repository work to complete per contract, without blind `Thread.sleep`.
5. Read `memory.get(id)` and verify actual persisted messages, roles, ordering, and text.
6. Repeat across completion, error, cancellation, and a second conversation for isolation.

In Spring AI 2.1, `MessageChatMemoryAdvisor` and Session Advisors may dispatch work via schedulers. Tests should use a recording repository mock, `CountDownLatch`, or a repository hook signaling commit completion rather than reading right after seeing one chunk.

**Do not write tests assuming “cancel always erases the user message” or “error writes nothing” unless an app policy or version contract guarantees it.** Record current semantics clearly and separate business requirements; if existing behavior does not fit, add explicit transactional/gating control.

### 13.1. StreamAdvisor also needs tests for all three branches

`StreamAdvisor.adviseStream(ChatClientRequest, StreamAdvisorChain)` returns `Flux<ChatClientResponse>`. It can:

- Inject context before calling the model.
- Observe individual chunks or aggregate into a single response.
- Emit metrics/timings.
- Write to memory, Vector Stores, or external systems.

An Advisor calling `ChatClientMessageAggregator.aggregateChatClientResponse(...)` to process aggregated responses can receive **different callbacks across complete, error, and cancel**. Never assume the aggregator produces a full assistant message when the stream is cancelled or the provider fails mid-flight.

For a custom `StreamAdvisor`, test:

- Success: exact chunk order, completion callback runs once.
- Error: `onError` propagates, no fake final answer persisted.
- Cancel: subscription cancels upstream, final callback is never treated as success.
- Concurrent subscriptions: no shared mutable `StringBuilder`/context across conversations.
- Advisor order: does not make RAG/memory write twice.
- Timeout: after a timeout error, no unguarded late write slips through.

## 14. Testing HTTP streaming and real disconnect cancellations

`StepVerifier` at the service layer does not prove an HTTP client closing its socket cancels the model `Flux`. For WebFlux applications, test with **`WebTestClient`** and observe cancellation in the service.

Sample controller:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
public class DemoStreamController {

    @GetMapping(
            value = "/demo-stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream() {
        return Flux.just("A", "B", "C");
    }
}
~~~

Testing the streaming response body:

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemoStreamHttpTest {

    @Test
    void returnsAllEvents() {
        WebTestClient client = WebTestClient
                .bindToController(new DemoStreamController())
                .build();

        Flux<String> body = client.get()
                .uri("/demo-stream")
                .exchange()
                .expectStatus().isOk()
                .returnResult(String.class)
                .getResponseBody();

        StepVerifier.create(body)
                .expectNext("A", "B", "C")
                .expectComplete()
                .verify(Duration.ofSeconds(3));
    }
}
~~~

This is an **HTTP slice test with a fake controller**, calling neither an LLM nor a Memory Advisor. Depending on framework/codec/transport, SSE framing varies; inspect the raw wire format or `ServerSentEvent<String>` when your API contract requires event IDs/types.

To test real cancellation, use an unfinished source with `doOnCancel` and a `CountDownLatch`:

1. Connect the client and read the first chunk.
2. Cancel the `getResponseBody()` subscription.
3. Verify the server/service observes cancellation within a bounded timeout.
4. Confirm no final response is written to memory and no late task bypasses the gate.
5. Test through your production load balancer/gateway too if they have distinct timeouts or buffering.

**HTTP cancel, Reactor cancel, and provider work abortion are three separate boundaries**: test each boundary and document actual guarantees.

## 15. Testing conflicts between completion and conversation deletion

A classic race condition:

~~~text
T0: Stream C1 starts with epoch=4
T1: Model emits one chunk
T2: User calls DELETE C1, epoch=5
T3: Model emits onComplete
T4: Memory writer tries to commit with epoch=4
=> Commit is rejected even though the source completed.
~~~

Checking `conversation.isActive()` only at stream start is insufficient. If your app forbids writes after DELETE, enforce a transaction/epoch fence **at commit time**.

### 15.1. Fake store to test the scenario

~~~java
import java.util.ArrayList;
import java.util.List;

public final class FencedCompletedTurnStore
        implements CompletedTurnStore {

    private boolean active = true;
    private final List<String> answers =
            new ArrayList<>();

    @Override
    public synchronized void commitComplete(
            String conversationId,
            String question,
            String answer) {

        if (!active) {
            throw new IllegalStateException(
                    "conversation deleted");
        }
        answers.add(answer);
    }

    public synchronized void delete() {
        active = false;
        answers.clear();
    }

    public synchronized int answerCount() {
        return answers.size();
    }
}
~~~

This fake is thread-safe **only within one JVM**. Across multiple instances, maintain state/epochs in the shared database with CAS transactions or fencing respected by every writer.

### 15.2. Testing DELETE before source completion

`Sinks.Many` lets tests emit chunks and terminal signals deterministically without `Thread.sleep()`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class StreamDeletionRaceTest {

    @Test
    void deletionBeforeCompleteRejectsCommit() {
        FencedCompletedTurnStore store =
                new FencedCompletedTurnStore();

        Sinks.Many<String> sink = Sinks.many()
                .unicast()
                .onBackpressureBuffer();

        Flux<String> source =
                new CompleteOnlyStreamWriter(store)
                        .attach(
                                "verified-C1",
                                "Question",
                                sink.asFlux());

        StepVerifier.create(source)
                .then(() -> assertEquals(
                        Sinks.EmitResult.OK,
                        sink.tryEmitNext("Partial")))
                .expectNext("Partial")
                .then(store::delete)
                .then(() -> assertEquals(
                        Sinks.EmitResult.OK,
                        sink.tryEmitComplete()))
                .expectError(IllegalStateException.class)
                .verify(Duration.ofSeconds(3));

        assertEquals(0, store.answerCount());
    }
}
~~~

The test deterministically drives **chunk → delete → complete → rejected commit**. When moving to JDBC, replace the fake with a transactional repository and also test requests running on a separate node.

### 15.3. Case where commit happens before DELETE

- Let the model stream complete and the writer commit succeed.
- Call DELETE after commit; verify written data is purged.
- Retried POSTs for the old turn must be rejected if the conversation is no longer active.
- Never reuse a deleted conversation ID.
- Also test late vector indexing jobs: they must never re-insert memory after purge.

**Cancellation does not replace a deletion fence**: a queued task or model callback can finish even after the HTTP socket closes.

## 16. Testing conversation isolation, RAG, and tools

`MemoryAdvisor.CONVERSATION_ID` is a lookup key; it is **not access permission**. The backend must verify owner/tenant before passing the ID into `ChatClient` or querying `VectorStore`.

| Test case | Expected outcome |
| --- | --- |
| U1/C1 stream succeeds | Only C1 receives those messages |
| U1/C2 stream succeeds | Never automatically pulls C1 history |
| U2 guesses C1's ID | Cannot read/write/delete C1 |
| C1 errors after several chunks | Never saves partial as C2's final |
| C1 is cancelled | Never saves an incomplete final assistant |
| C1 is deleted mid-stream | Never resurrects history or vector memory |
| RAG holds high-similarity Document from another tenant | Never injected into the prompt |
| Two subscriptions share mutable state | Never mixes outputs across two users |

With `QuestionAnswerAdvisor` or `VectorStoreChatMemoryAdvisor`, embedding/vector search costs may already occur **before** the user cancels. Memory indexing may execute asynchronously; apply retention, tombstones, epochs, and app-level idempotency.

### 16.1. Cancelling a stream does not undo tool execution

A tool may already have sent an email, placed an order, or updated progress before the subscriber cancels. `StepVerifier.thenCancel()` only verifies cancellation propagation inside Reactor. To test tool side effects:

1. Use a fake tool with a counter/idempotency key.
2. Pause at the dispatch boundary and issue cancel deterministically.
3. Verify un-dispatched tools never execute.
4. If a tool already committed, assert real state rather than assuming automatic rollback.
5. For supported workflows, test compensation separately.
6. Never treat `ChatMemory.clear` as undoing external side effects.

In Spring AI 2.1, `MessageChatMemoryAdvisor` sits **outside** the tool loop by default and thus usually persists only user and final assistant messages, not intermediate tool calls/results. When full tool transcripts are required, evaluate Session Memory/event logs with dedicated tests.

## 17. Timeouts, retries, and masking errors

### 17.1. A retry is a fresh subscription

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamRetryTest {

    @Test
    void retryResubscribesToPublisher() {
        AtomicInteger attempts = new AtomicInteger();

        Flux<String> source = Flux.defer(() -> {
            if (attempts.incrementAndGet() == 1) {
                return Flux.error(
                        new IllegalStateException("temporary"));
            }
            return Flux.just("Processed");
        });

        StepVerifier.create(source.retry(1))
                .expectNext("Processed")
                .verifyComplete();

        assertEquals(2, attempts.get());
    }
}
~~~

This test deliberately fails **before emitting any chunk**. If failure occurs after partial output, blind `retry(1)` can replay earlier chunks, causing duplicate text in the UI and extra model/tool calls. Design resume/idempotency explicitly rather than assuming an LLM stream can replay safely.

### 17.2. Distinguishing outcomes and metrics

| Outcome | Suggested app metric label | What not to infer |
| --- | --- | --- |
| onComplete + commit succeeded | `outcome=complete` | Provider did not charge |
| provider `onError` | `outcome=error` | Zero chunks emitted |
| subscriber cancel | `outcome=cancel` | Tools rolled back |
| timeout operator emits `onError` | `outcome=timeout` | Only a test timeout occurred |
| DB rejects commit | `outcome=commit_failure` | Answer was saved |
| DELETE during stream | `outcome=deleted` | Streamed bytes were recalled |

These metrics are **application-designed**, not all built into Spring AI. Never put raw prompts, conversation IDs, or user IDs into high-cardinality metric labels. Reconcile usage/cost with your provider since a cancelled stream may already have consumed tokens.

## 18. Common testing mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| StepVerifier hangs forever | `Flux.never()` without deadline | `verify(Duration)` |
| `expectNoEvent` fails immediately | Did not await `onSubscribe` | Add `expectSubscription()` |
| False-positive completion test | Used `take(1)` or fallback | Inspect upstream signal |
| Flaky pass/fail test | `Thread.sleep` or scheduler race | Virtual time/latch/`PublisherProbe` |
| Cancel never triggers | Source already completed | Append `Flux.never()` after chunks |
| Real provider chunks vary | Tight chunk-boundary assertions | Assert aggregated content |
| `expectError` misses error | `onErrorResume` turned it into a value | Test before and after fallback |
| ChatModel runs twice | Two subscriptions on cold Flux | Single controlled subscription |
| `doFinally` flag still unset | Hook runs on another scheduler | Use latch or `PublisherProbe` |
| Completed yet memory lacks final | Async commit / separate transaction | Assert real commit signal |
| Cancelled yet DB holds partial | Writing chunk-by-chunk | Never treat partial as final |
| Tool still runs after cancel | Side effect outside Reactor | Idempotency/authorization |
| Vector memory reappears after DELETE | Late indexing worker | Epoch fence and reconciliation |
| HTTP tests diverge from Flux tests | Different SSE codec/proxy/connection | `WebTestClient` and real integration |
| Retry produces double answer | Retrying after partial output | Resume design with turn ID |
| One user's test pollutes another | Shared conversation ID/state | Isolated test fixtures |

## 19. Testing matrix for a real Spring AI system

| Layer | Complete | Error | Cancel |
| --- | --- | --- | --- |
| `Flux<String>` | `verifyComplete` | `expectError` | `thenCancel` |
| Fake `ChatModel.stream` | Right text deltas | Error after partial | Model Flux receives cancel |
| `ChatClient.stream().content()` | Full text and terminal | Error flows through chain | Cancel reaches upstream |
| Custom `StreamAdvisor` | Completion callback runs once | No fake final saved | Success callback never runs |
| `MessageChatMemoryAdvisor` | Inspect real repository | Check partial/failed state | Never confuse partial with final |
| `VectorStoreChatMemoryAdvisor` | Scoped retrieval + write | Measure vector DB errors/retries | No unauthorized late indexing |
| `Session Memory` | Valid log/view | Error/partial explicitly tracked | Never mark fake completed |
| WebFlux/SSE | Right response body | HTTP/error contract | Client disconnect propagates |
| DELETE mid-stream | Pre-DELETE commit purged | No post-delete writes | No late writes |
| Tool calling | Right tool and final order | Side effects recorded | No double tool execution |
| Metrics | Complete, latency, usage | Error count | Cancel count and token billing |

This is a **multi-layered** test plan. A Flux unit test does not prove JDBC, HTTP proxies, Vector Stores, or providers share the exact same cancellation behavior. Keep live LLM calls out of unit tests; maintain a small, quota-capped integration canary with synthetic data.

### 19.1. Ordering the test suite by operational cost

~~~mermaid
flowchart TD
    U["Reactor/StepVerifier unit tests"]
    C["ChatClient + fake ChatModel"]
    A["Advisor + fake memory repository"]
    D["JDBC/Vector Store integration"]
    H["WebTestClient/HTTP disconnect"]
    P["Provider canary with quota and test data"]
    U --> C --> A --> D --> H --> P
~~~

- **Unit tests:** run fast on every commit, zero network/provider.
- **Component tests:** fake model and in-memory store verifying internal contracts.
- **Integration tests:** real repositories and Spring Boot wiring testing commits/rollbacks and lifecycles.
- **HTTP tests:** observe status/stream behavior on client disconnect.
- **Provider canaries:** fewer runs, strict token/cost caps, zero personal data.

### 19.2. Test quality criteria

A high-value test suite should:

1. Explicitly expect each signal: value, complete, error, or cancel.
2. Enforce reasonable execution timeouts so CI never hangs.
3. Avoid relying on live provider chunk boundaries not promised by the API.
4. Use virtual time where applicable, avoiding `Thread.sleep`.
5. Use fake models/repositories at the unit tier and clearly document guarantees.
6. Test conversation permissions and retrieval metadata filters.
7. Include negative tests: error after chunks, cancel, restart, DELETE, and concurrent requests.
8. Inspect actual memory/session/event-log state rather than Flux content alone.
9. Never log real prompts, sensitive tokens, or raw tool results when debugging.
10. Update characterization tests when upgrading Spring AI rather than assuming unchanged internals.

## 20. Capstone hands-on exercise

**Scenario:** build a Java learning assistant in Spring AI with streaming, conversational memory, RAG, and “Stop generating” / “Delete conversation” buttons.

**Tasks:**

1. Set up JUnit 5, `reactor-test`, Mockito, and the matching Spring AI BOM.
2. Create `Flux.just("Hello", " world")` and test with `verifyComplete()`.
3. Create a source emitting one chunk then `onError`, and test with `expectErrorMatches(...)`.
4. Create a source emitting one chunk then `Flux.never()`, and test with `thenCancel()`.
5. Use `doFinally` to confirm `COMPLETE`, `ON_ERROR`, and `CANCEL` respectively.
6. Add `PublisherProbe` to verify cancellation reaches the source.
7. Test `StepVerifier.create(source, 0)` with `thenRequest`.
8. Write a `withVirtualTime` test for a pipeline using `Flux.interval` or `Mono.delay`.
9. Mock `ChatModel.stream(Prompt)` to emit multiple `ChatResponseFixtures.textChunk(...)` items.
10. Test `ChatClient.stream().content()` across all three termination outcomes.
11. Compare `content()` vs. `chatResponse()` when metadata or finish reason is required.
12. Implement `CompleteOnlyStreamWriter` and run success/error/cancel tests against a fake store.
13. Use `Sinks.Many` to inject DELETE between the first chunk and `onComplete`; commit must be rejected.
14. Wire `MessageChatMemoryAdvisor` with `MessageWindowChatMemory` and inspect actual repository behavior.
15. If full tool event logs are needed, try Session Memory with an appropriate session repository.
16. Add RAG documents from a Vector Store and verify ACLs never retrieve another tenant's documents.
17. Build a WebFlux streaming controller and test its response with `WebTestClient`.
18. Cancel the client subscription; verify the service observes cancel within a bounded timeout.
19. Create a fake tool with an idempotency key; verify stream cancellation never falsely claims tool rollback.
20. Record `outcome=complete/error/cancel` metrics, model call counts, streamed volume, and token usage if supported.
21. Verify whether subscribing twice to a cold Flux triggers two model calls.
22. Write a test report detailing what was proven at the Flux, ChatClient, DB, HTTP, and provider layers—and what remains out of scope.

**Pass criteria:** all three termination outcomes are tested separately, CI never hangs, zero false positives from `take(1)` or `onErrorResume`, history never saves partials as finals against policy, and permissions, deletion, and retries are controlled.

## 21. Self-check questions

**1. Does `thenCancel()` receive `onComplete` from the source?**

No. It actively sends subscriber `cancel`. Never interpret it as the publisher completing.

**2. Why is `Flux.just("A")` unsuitable for testing cancellation?**

The source can emit `onComplete` right after A. Use `Flux.concat(Flux.just("A"), Flux.never())` so work remains pending when cancelling.

**3. Does `verify(Duration)` make the publisher emit a TimeoutException?**

No. It is merely the test's wait deadline. Only the `timeout(Duration)` operator emits `onError(TimeoutException)`.

**4. Why does `take(1).verifyComplete()` not prove the model finished?**

Because `take(1)` cancels upstream after one element and emits `onComplete` downstream itself.

**5. How does `onErrorResume` affect error tests?**

It can replace the error with a fallback value and complete; downstream tests no longer observe the original `onError`.

**6. Can you test ChatClient without a real API key?**

Yes. Mock `ChatModel.stream(Prompt)` to return a deterministic `Flux<ChatResponse>` and test `ChatClient.stream()`.

**7. Why shouldn't you assert exact chunk splits from a live provider?**

Chunk boundaries vary across models, SDKs, networks, and formats. With live providers, prefer asserting aggregated text and contracted metadata.

**8. Does cancel guarantee the provider stopped billing?**

No. Reactor cancellation does not guarantee the provider halted execution or external work rolled back.

**9. Does `onComplete` always mean `ChatMemoryRepository` committed?**

Not in every pipeline. Explicitly test repository state and synchronization with Advisor/transaction lifecycles.

**10. Why must `conversationId` be validated by the backend?**

It is only a lookup key for memory, not proof of access. Verify owner/tenant before retrieval and writes.

**11. Why shouldn't you use `doOnNext` to save every chunk as an assistant message?**

On error/cancel, partial messages can be mistaken for finals, corrupting conversation flow and inflating token context.

**12. What prevents late writes when a user deletes mid-stream?**

Fencing at the write boundary backed by durable state/epoch/version—not subscription cancellation alone.

**13. Why can two subscriptions double model calls?**

A cold publisher re-runs the pipeline for each subscriber, issuing duplicate requests and potentially duplicating memory writes.

**14. What does `PublisherProbe` verify?**

That the test source was subscribed, requested, and cancelled as expected; it does not prove an external provider rolled back completely.

**15. When should you use `withVirtualTime`?**

When the pipeline uses Reactor schedulers/timers created inside the lambda, such as `interval` or `delay`—not live network or provider latency.

**16. Should you automatically retry after streaming several chunks?**

Not by default. Retrying can emit duplicate content, add cost, or re-run tools. Design explicit resume/idempotency contracts.

**17. When testing memory with a `StreamAdvisor`, is checking final text enough?**

No. Check the repository/session log, scoping, message ordering, and actual complete/error/cancel outcomes.

## 22. Conclusion and references

Streaming tests go beyond confirming “the bot returned the right answer.” In memory-backed Spring AI apps, **how a publisher terminates dictates state and operational duties**:

- **Complete:** the source finished; inspect chunks/text and real memory commits.
- **Error:** partial output may have emitted; never treat partials as finals, and inspect root causes and retry policies.
- **Cancel:** the subscriber stopped early; verify cancel propagation without equating it to rollback or provider shutdown.
- **Memory:** `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, Session Memory, and Vector Stores have distinct lifecycles; verify each store explicitly.
- **Security, cost, and consistency:** every subscription, retry, tool loop, and vector retrieval consumes resources; enforce ACLs, idempotency, and deletion fences.

A reliable workflow is: **Flux unit tests → fake-model ChatClient → Memory/StreamAdvisor tests → repository/HTTP integration → provider canaries and race tests**. Each tier has a clear guarantee scope; never treat one green StepVerifier unit test as proof the whole system is safe.

### Official sources

- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, virtual time, and `PublisherProbe`.
- [Project Reactor — StepVerifier Javadoc](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): `create`, `thenCancel`, `expectError`, `verify`.
- [Project Reactor — StepVerifier.Step Javadoc](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.Step.html): `expectNext`, `thenRequest`, `thenAwait`, `expectNoEvent`.
- [Project Reactor — PublisherProbe](https://projectreactor.io/docs/test/release/api/reactor/test/publisher/PublisherProbe.html): verifying subscribe/cancel.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient.stream().content()/chatResponse()/chatClientResponse()`.
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatModel.stream(Prompt)`, `ChatResponse`, and `Generation`.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, streaming chains, and response aggregation.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): Memory Advisors, conversation IDs, `ChatMemoryRepository`, and API migration.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only events and views.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): session advisor lifecycle and schedulers.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loops, `MessageChatMemoryAdvisor`, and Advisor order.