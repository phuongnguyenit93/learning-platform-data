# Mocking Models for Deterministic Flow Testing

In a Spring AI application, a language model call can depend on the network, service provider, rate limits, model version, and how the model generates text. If every test calls a real LLM, they are usually **slow, expensive, and hard to reproduce accurately when failing**. On the other hand, many critical application rules can be tested completely without an "intelligent" model: which documents are selected for the prompt, which tool is called with what parameters, after how many steps to stop, how errors are handled, and how telemetry is recorded.

The core technique is **replacing the real model call with a controlled fake/stub/mock model**, then verifying inputs, outputs, and application flow interactions. This lesson belongs to the **Testing Strategy** chapter of `SPRING_AI_EVALUATION_OBSERVABILITY`: using deterministic testing as a foundation for evaluating RAG quality, tool calling, and tracking metrics, traces, cost, and latency when changing prompts, models, or pipelines.

## 1. Objectives and Scope

After this lesson, you will be able to:

- Distinguish **deterministic test outputs** from **variable outputs of a real LLM**.
- Choose appropriate mocking boundaries when an application uses `ChatClient`, `ChatModel`, retrievers, and tool callbacks in Spring AI.
- Build a **scripted fake model**: predefine the result for each call and record requests.
- Test RAG flows with no sources, multiple sources, abstention conditions, and provenance management.
- Test multi-step tool-calling flows, interaction order, allowlists, parameters, and call-count limits.
- Simulate errors, timeouts, retries, and malformed schema outputs, and verify recovery mechanisms stably.
- Distinguish what fakes prove from what must be re-evaluated with a real model and production-like observability.

### 1.1. What does "deterministic" mean?

Given the **same application code, input, initial state, and mock script**, a deterministic test must yield the same result and the same interaction sequence. We explicitly pin variables outside the logic under test:

| Source of variation | How to control in tests | What to verify |
|---|---|---|
| LLM generates different answers | Fake returns pre-written text or tool call structures | Pipeline forwards the right prompt and context and processes the response properly |
| Retriever/vector store returns different chunks | Fake repository returns a fixed list of chunks | Context assembly, metadata, fallback, chunk limits |
| Business API changes or is slow | Fake tool or HTTP stub | Tool name, parameters, authorization, error behavior |
| Clock and backoff vary | Inject a fake `Clock`, scheduler, or sleeper | Retry count, deadlines, timeout, elapsed time logic |
| Random ID generation | Inject a seeded or fixed-sequence ID generator | Request ID correlation, trace/test events |
| Multithreading or async processing | Use a controllable test scheduler or executor | Event ordering and flow termination |

**Mocking does not make a real model deterministic**. It allows application code to be tested against fixed model responses. When measuring relevance, fact checking, groundedness, or the LLM's ability to choose tools on its own, separate evaluation on a real model is still required.

## 2. Choosing the Right Type of Test Double

"Mock" is often used as a generic term, but different test doubles serve different purposes:

| Type | How it works | When to use |
|---|---|---|
| **Stub** | Returns a predefined answer | Testing success or failure branch handling |
| **Fake** | Has a simplified but working implementation, e.g., a result queue and call history | Testing RAG chains and multi-step tool calling |
| **Mock** | Sets interaction expectations, then verifies call counts, arguments, and order | Verifying calls to the right dependencies with Mockito |
| **Spy** | Wraps a real implementation and records calls | Observing an adapter or prompt builder with minimal side effects |
| **Record/replay** | Records real responses, then replays them from fixtures | Reproducing bugs and testing parsers when providers return unusual data |

Record/replay also has limitations: fixtures may contain sensitive data, go stale quickly, and miss provider changes. Sanitize fixtures before storing, version them, and test contracts against the provider on a schedule.

A good fake should have **three capabilities**: return scripted results, record the actual requests received, and **fail if the application calls the model more times than expected**. If a fake silently returns "OK" for every request, tests can easily miss infinite loops or redundant model calls.

### 2.1. Where to place the fake?

Consider a RAG Q&A application that can call a tool to check order status:

```mermaid
flowchart LR
    Q["Question"] --> O["Application Service"]
    O --> R["Retriever"]
    R --> V["Vector Store"]
    O --> P["Build prompt/context"]
    P --> G["Model Gateway"]
    G --> C["Spring AI ChatClient / ChatModel"]
    C --> L["LLM Provider"]
    G --> O
    O --> T["Tool Dispatcher"]
    T --> B["Business API"]
    O --> A["Result and telemetry"]
```

In unit tests for `Application Service`, place fakes at the **Model Gateway** and **Retriever/Tool port**: the real orchestration still runs while external dependencies are pinned. In integration tests for the Spring AI adapter, you can mock deeper at `ChatModel` or the provider HTTP layer to verify that `ChatClient` builds prompts, receives `ChatResponse`, and handles metadata. When running quality evaluations, use a real model with a standard dataset.

Do not put fakes into production code like `if (testMode) return "OK"`. Use **dependency injection** to select adapters via test configuration, keeping product logic independent of test mode.

## 3. Complete Example: Testing a RAG Flow with a Scripted Fake

Let us build an application that answers exchange policy questions. Desired flow:

1. Validate that the question is valid.
2. Retrieve evidence from the document store.
3. If there is no evidence, return an insufficient-data message **without calling the model**.
4. If there is evidence, build a prompt with source IDs and call the model exactly once.
5. Return the answer and retain the list of retrieved documents for observability and diagnostics.

The following example uses Java 17+, separating communication ports so they can be swapped with a real model when running the application. All sources and policies are **hypothetical data**.

### 3.1. Writing the service with clear boundaries

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

record Evidence(String id, String text) {}
record RagResult(String text, List<String> retrievedIds) {}

@FunctionalInterface
interface EvidenceRetriever {
    List<Evidence> retrieve(String question);
}

@FunctionalInterface
interface TextGenerator {
    String generate(String systemPrompt, String userPrompt);
}

final class RagService {
    static final String SYSTEM = """
        Use only the information in the provided documents.
        If there is not enough evidence, state clearly that there is not enough data.
        Do not add terms, fee amounts, or deadlines on your own.
        """;

    private final EvidenceRetriever retriever;
    private final TextGenerator model;

    RagService(EvidenceRetriever retriever, TextGenerator model) {
        this.retriever = Objects.requireNonNull(retriever);
        this.model = Objects.requireNonNull(model);
    }

    RagResult answer(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        List<Evidence> evidence = Objects.requireNonNull(
                retriever.retrieve(question), "Retriever returned null");

        if (evidence.isEmpty()) {
            return new RagResult("Not enough data to answer.", List.of());
        }

        String context = evidence.stream()
                .map(item -> "[%s] %s".formatted(item.id(), item.text()))
                .collect(Collectors.joining("\n"));
        String prompt = "Documents:\n" + context
                + "\n\nQuestion:\n" + question;

        String generated = model.generate(SYSTEM, prompt);
        if (generated == null || generated.isBlank()) {
            throw new IllegalStateException("Model returned no content");
        }

        return new RagResult(
                generated,
                evidence.stream().map(Evidence::id).toList());
    }
}
```

Here `retrievedIds` only means **the documents passed into the prompt**, not proven citations for individual statements in the answer. If the product requires exact citations, a dedicated citation format, parser, and citation verification step are needed.

### 3.2. Building a scripted fake model with history

Instead of writing a fake that always returns the same string, create a queue of responses. The first call pops the first element, the second call pops the second element. The fake also saves copies of the actual arguments received.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

record ModelRequest(String systemPrompt, String userPrompt) {}

final class ScriptedTextGenerator implements TextGenerator {
    private final Deque<String> responses;
    private final List<ModelRequest> requests = new ArrayList<>();

    ScriptedTextGenerator(List<String> responses) {
        this.responses = new ArrayDeque<>(responses);
    }

    @Override
    public String generate(String systemPrompt, String userPrompt) {
        requests.add(new ModelRequest(systemPrompt, userPrompt));
        if (responses.isEmpty()) {
            throw new AssertionError("Unexpected model call outside script");
        }
        return responses.removeFirst();
    }

    List<ModelRequest> requests() {
        return List.copyOf(requests);
    }

    int remainingResponses() {
        return responses.size();
    }
}
```

If the code suddenly makes an extra model call due to a pipeline change, the fake throws an error. If the code skips a step, unused responses remain at the end of the test. This two-way check catches **both over-calling and under-calling**.

### 3.3. Testing with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class RagServiceTest {

    @Test
    void buildsPromptWithEvidenceAndCallsModelExactlyOnce() {
        EvidenceRetriever retriever = question -> List.of(
                new Evidence("policy-v2", "Exchange allowed within 14 days."));
        var model = new ScriptedTextGenerator(
                List.of("The exchange period is 14 days."));

        RagResult result = new RagService(retriever, model)
                .answer("How long is the exchange period?");

        assertEquals("The exchange period is 14 days.", result.text());
        assertEquals(List.of("policy-v2"), result.retrievedIds());
        assertEquals(1, model.requests().size());
        assertTrue(model.requests().get(0).userPrompt()
                .contains("[policy-v2] Exchange allowed within 14 days."));
        assertTrue(model.requests().get(0).userPrompt()
                .contains("How long is the exchange period?"));
        assertTrue(model.requests().get(0).systemPrompt()
                .contains("Do not add terms"));
        assertEquals(0, model.remainingResponses());
    }

    @Test
    void skipsModelWhenThereIsNoEvidence() {
        EvidenceRetriever retriever = question -> List.of();
        var model = new ScriptedTextGenerator(List.of());

        RagResult result = new RagService(retriever, model)
                .answer("What is the exchange fee?");

        assertEquals("Not enough data to answer.", result.text());
        assertTrue(result.retrievedIds().isEmpty());
        assertTrue(model.requests().isEmpty());
    }

    @Test
    void rejectsBlankQuestionBeforeCallingDependencies() {
        EvidenceRetriever retriever = question -> {
            throw new AssertionError("Retriever must not be called");
        };
        var model = new ScriptedTextGenerator(List.of());
        var service = new RagService(retriever, model);

        assertThrows(IllegalArgumentException.class,
                () -> service.answer("  "));
        assertTrue(model.requests().isEmpty());
    }

    @Test
    void rejectsBlankModelAnswer() {
        EvidenceRetriever retriever = question -> List.of(
                new Evidence("policy-v2", "Exchange allowed within 14 days."));
        var model = new ScriptedTextGenerator(List.of("  "));

        assertThrows(IllegalStateException.class,
                () -> new RagService(retriever, model).answer("Exchange period?"));
        assertEquals(0, model.remainingResponses());
    }
}
```

All assertions here are **deterministic** because answers come from the scripted fake. They prove that the application passes data properly and handles branches correctly. They **do not prove** that a real LLM will answer "14 days" or will always obey the instruction "do not add terms."

### 3.4. Connecting this port to real Spring AI

The production application can implement `TextGenerator` with `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;

final class SpringAiTextGenerator implements TextGenerator {
    private final ChatClient chatClient;

    SpringAiTextGenerator(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @Override
    public String generate(String systemPrompt, String userPrompt) {
        return chatClient.prompt()
                .system(systemPrompt)
                .user(userPrompt)
                .call()
                .content();
    }
}
```

The adapter example uses the common Spring AI `ChatClient` API; model/provider configuration and some API signatures may vary depending on the dependency version in use. Unit tests for `RagService` do not depend on those details. When verifying that **Spring AI actually forwards prompts and decodes responses properly**, add an adapter test with a fake `ChatModel` or provider HTTP stub; when measuring **language quality**, run a real model.

## 4. Mocking Multi-Turn Calls to Test Tool Calling

Tool calling is harder than single-turn text RAG: the model can propose a tool call, the application validates and executes the tool, returns the result to the model, and receives the final answer. Even a wrong order or wrong parameter can cause a business bug.

Example flow for checking order status:

```mermaid
sequenceDiagram
    participant U as User
    participant F as Tool Assistant
    participant M as Fake Model
    participant T as OrderStatus Tool
    U->>F: "Status of order DH-001?"
    F->>M: Turn 1 - question
    M-->>F: Call getOrderStatus(orderId="DH-001")
    F->>F: Check allowlist and parameters
    F->>T: lookup("DH-001")
    T-->>F: "In transit"
    F->>M: Turn 2 - tool result
    M-->>F: "Order DH-001 is in transit."
    F-->>U: Final answer
```

### 4.1. Representing model decisions with typed data

Do not test tool calls by searching for the string "getOrderStatus" inside response text. In real systems, tool calls are represented by protocol/metadata structures. In the standalone example below, we use `ModelStep` to distinguish **final answer** from **tool-call request**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

sealed interface ModelStep
        permits ModelStep.FinalAnswer, ModelStep.CallTool {
    record FinalAnswer(String text) implements ModelStep {}
    record CallTool(String name, Map<String, String> arguments)
            implements ModelStep {}
}

record Turn(String role, String content) {}

@FunctionalInterface
interface TurnModel {
    ModelStep next(List<Turn> transcript);
}

@FunctionalInterface
interface OrderStatusLookup {
    String lookup(String orderId);
}

final class ToolAssistant {
    private final TurnModel model;
    private final OrderStatusLookup orders;

    ToolAssistant(TurnModel model, OrderStatusLookup orders) {
        this.model = model;
        this.orders = orders;
    }

    String ask(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Missing question");
        }
        List<Turn> transcript = new ArrayList<>();
        transcript.add(new Turn("user", question));
        boolean invokedTool = false;

        // At most 2 model turns: propose tool, then final answer.
        for (int step = 0; step < 2; step++) {
            ModelStep response = model.next(List.copyOf(transcript));

            if (response instanceof ModelStep.FinalAnswer answer) {
                if (answer.text() == null || answer.text().isBlank()) {
                    throw new IllegalStateException("Final answer is blank");
                }
                return answer.text();
            }
            if (!(response instanceof ModelStep.CallTool call)) {
                throw new IllegalStateException("Invalid model response");
            }
            if (invokedTool) {
                throw new IllegalStateException("Exceeded allowed tool call limit");
            }
            if (!"getOrderStatus".equals(call.name())) {
                throw new IllegalArgumentException("Tool is not allowed");
            }

            String id = call.arguments() == null
                    ? null : call.arguments().get("orderId");
            if (id == null || !id.matches("DH-[0-9]{3,}")) {
                throw new IllegalArgumentException("Invalid orderId");
            }

            invokedTool = true;
            String status = orders.lookup(id);
            transcript.add(new Turn(
                    "assistant_tool_call", "getOrderStatus(orderId=" + id + ")"));
            transcript.add(new Turn("tool_result", status));
        }
        throw new IllegalStateException("Model did not produce a final answer");
    }
}
```

`Turn` is an **internal transcript structure for teaching and flow testing**. When implementing on a real provider, the adapter must map to that protocol's native message/tool-call ID structures; do not send illustrative roles like `assistant_tool_call` as real provider roles. The example also intentionally uses a read-only tool capped at one call. For tools with side effects (placing orders, payments, mutating data), add authorization checks, idempotency, and appropriate action confirmation mechanisms.

### 4.2. Scripting responses in order and verifying tool results

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

final class ScriptedTurnModel implements TurnModel {
    private final Deque<ModelStep> steps;
    private final List<List<Turn>> requests = new ArrayList<>();

    ScriptedTurnModel(List<ModelStep> steps) {
        this.steps = new ArrayDeque<>(steps);
    }

    @Override
    public ModelStep next(List<Turn> transcript) {
        requests.add(List.copyOf(transcript));
        if (steps.isEmpty()) {
            throw new AssertionError("Model called outside script");
        }
        return steps.removeFirst();
    }

    List<List<Turn>> requests() {
        return List.copyOf(requests);
    }

    int remainingSteps() {
        return steps.size();
    }
}
```

### 4.3. Testing the tool-calling chain with JUnit

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class ToolAssistantTest {
    @Test
    void usesCorrectToolArgumentAndPassesResultBackToModel() {
        var fake = new ScriptedTurnModel(List.of(
                new ModelStep.CallTool(
                        "getOrderStatus", Map.of("orderId", "DH-001")),
                new ModelStep.FinalAnswer("Order DH-001 is in transit.")));
        var calledId = new AtomicReference<String>();
        var calls = new AtomicInteger();
        OrderStatusLookup tool = id -> {
            calledId.set(id);
            calls.incrementAndGet();
            return "In transit";
        };

        String answer = new ToolAssistant(fake, tool)
                .ask("Status of order DH-001?");

        assertEquals("Order DH-001 is in transit.", answer);
        assertEquals("DH-001", calledId.get());
        assertEquals(1, calls.get());
        assertEquals(2, fake.requests().size());
        assertEquals(1, fake.requests().get(0).size());
        assertEquals("tool_result",
                fake.requests().get(1).get(2).role());
        assertEquals("In transit",
                fake.requests().get(1).get(2).content());
        assertEquals(0, fake.remainingSteps());
    }

    @Test
    void rejectsUnknownToolWithoutExecutingBusinessCode() {
        var fake = new ScriptedTurnModel(List.of(
                new ModelStep.CallTool(
                        "refundOrder", Map.of("orderId", "DH-001"))));
        OrderStatusLookup forbidden = id -> {
            throw new AssertionError("Tool must not be executed");
        };

        assertThrows(IllegalArgumentException.class,
                () -> new ToolAssistant(fake, forbidden)
                        .ask("Refund DH-001"));
    }

    @Test
    void rejectsSecondToolCallAndStopsLoop() {
        var fake = new ScriptedTurnModel(List.of(
                new ModelStep.CallTool(
                        "getOrderStatus", Map.of("orderId", "DH-001")),
                new ModelStep.CallTool(
                        "getOrderStatus", Map.of("orderId", "DH-002"))));
        var calls = new AtomicInteger();
        OrderStatusLookup tool = id -> {
            calls.incrementAndGet();
            return "In transit";
        };

        assertThrows(IllegalStateException.class,
                () -> new ToolAssistant(fake, tool)
                        .ask("Check order DH-001"));
        assertEquals(1, calls.get());
    }
}
```

These tests prove that **when given specific mocked decisions, the application handles them accurately**. None of them prove that a real model will choose `getOrderStatus`, pick the right `orderId`, or refrain from hallucinating order status.

If you use **framework-orchestrated tool calling in Spring AI** via `ChatClient` and `ToolCallback`, preserve the flow provided by the framework. You can unit test the business callback separately and replace `ChatModel` with a fake returning responses that contain tool-call metadata compatible with your Spring AI version. There is no need to copy the framework's tool orchestration loop into application code just to write tests. The `ToolAssistant` example above is for **cases where the application manages its own orchestration loop**.

## 5. Mocking Errors and Edge Cases, Not Just Happy Paths

To test error-handling logic, the fake must emit the **same kind of signal** the application must react to: exceptions, empty responses, malformed structures, or abnormal call counts. It is not necessary to simulate all provider complexity.

| Simulated scenario | Deterministic application expectation |
|---|---|
| LLM returns empty string or `null` | Fails in a controlled way, does not publish a blank answer |
| LLM returns JSON missing a required field | Parser/validator rejects the invalid object |
| LLM returns a tool not on the allowlist | Rejected before executing business code |
| Tool argument has wrong type, is missing, or invalid format | Parameter validation error raised, API not called |
| Model repeatedly requests tools | Stops at the turn limit and reports failure state |
| Retriever returns no documents | Invents no new facts, falls back per policy |
| Retriever returns duplicate or overly long documents | Applies deduplication, metadata filtering, token/chunk limits as designed |
| Provider returns 429/503 | Retries under proper conditions, count, and backoff; stops when exhausted |
| Provider returns 400 or authentication error | Does not infinitely retry unrecoverable errors |
| Tool times out or returns business error | Distinguishes tool error, stops/recovers per policy |
| Model stream is interrupted mid-flight | Does not return incomplete content as a success |

### 5.1. Example fake throwing an error on the first call

With `TextGenerator` extracted in section 3, a lambda can be used:

```java
TextGenerator unavailableModel = (system, user) -> {
    throw new IllegalStateException("Provider timeout (simulated)");
};

var service = new RagService(
        question -> List.of(new Evidence("policy-v2", "Exchange within 14 days.")),
        unavailableModel);

assertThrows(IllegalStateException.class,
        () -> service.answer("Exchange period?"));
```

The test above only verifies that **the current mechanism propagates errors to the caller**; if the application actually has retries or fallbacks, the test must place the fake inside that component and check attempt counts as well as outcomes after each failure. You cannot claim retries are tested if the code being invoked does not yet contain retry logic.

### 5.2. Testing retries without waiting in real time

A clean design injects **backoff** through an interface so tests do not call `Thread.sleep`:

```java
import java.time.Duration;

@FunctionalInterface
interface Backoff {
    void pause(Duration duration);
}

// Production application:
// Backoff backoff = duration -> Thread.sleep(duration.toMillis());
//
// In tests:
// List<Duration> pauses = new ArrayList<>();
// Backoff fakeBackoff = pauses::add;
//
// After calling the real RetryService, verify model call count,
// pauses, and behavior once maxAttempts is exhausted.
```

This is an **illustration of a dependency injection seam**, not a complete `RetryService`. With Spring's `RetryTemplate` or `@Retryable`, test through the actual proxy/configuration activating retry; calling a self-invoked method inside the same bean can bypass AOP. Timeouts, reactive streaming, and retry schedulers need corresponding fakes to avoid depending on the real clock.

### 5.3. Using structured test data for JSON outputs

If the application requires the model to return:

```json
{"answer":"14 days","sourceIds":["policy-v2"],"confidence":0.9}
```

Create at least these fixtures: valid JSON; missing `answer`; wrong type for `sourceIds`; missing citations; non-JSON text; overly long string; unexpected fields if prohibited by schema. **Test with the real parser and schema validator** in the application code. The fake only supplies malformed inputs to force the parser through the corresponding branches; a fake cannot prove the real model always emits valid schema.

## 6. How to Mock Spring AI Components Directly

Mocking at a business port like `TextGenerator` keeps unit tests insulated from SDK upgrades. However, some cases require testing the Spring AI integration itself. Then you can use fakes or mocks at the corresponding level:

| Component under test | How to mock | Assertions to include |
|---|---|---|
| Application using `ChatClient` | Mock/fake the `ChatModel` that `ChatClient` is built from | Message content, roles, order, options, and response parser |
| Service using `ChatModel` directly | Fake returning a version-compatible `ChatResponse` | `call(Prompt)` invocation count, prompt content, generation mapping |
| RAG Advisor | Fake retriever/vector store, sometimes a fake model as well | Context injected in the right place, advisors run in the right order |
| Tool callback | Fake callback recording input/output, or real tool with fake service | Tool name, schema, parameters, permission checks, and call count |
| Streaming | Fake emitting multiple scripted chunks/events | Chunk assembly, stream completion, cancellation, mid-stream errors, no duplicates |
| Structured output | Model returns fixed JSON | Mapping, validation, malformed response handling |

Conceptually, an adapter test at the Spring AI layer can look like:

```text
Given:
  Fake ChatModel receives Prompt, returns pre-built ChatResponse.
  Real ChatClient is constructed from the fake ChatModel.
When:
  Service calls ChatClient.prompt().system(...).user(...).call().
Then:
  Fake receives the expected messages and model options.
  Service receives/parses the content from ChatResponse.
  No request is sent to an external provider.
```

Note that types such as `Prompt`, `ChatResponse`, `AssistantMessage`, `Generation`, `ToolCall` structures, and tool advisor APIs may differ across Spring AI versions. When writing tests at this level, **align strictly with the project's version**, avoiding copying constructors or builders from guides for a different version. To avoid coupling unit tests to SDK signatures, the main code example used the `SpringAiTextGenerator` adapter.

When testing communication with the provider, an HTTP stub or contract test must verify both actual serialized requests and deserialized responses. An in-process fake `ChatModel` test cannot detect changes to provider endpoints, fields, headers, or API limits.

## 7. Recording Metrics, Traces, and Cost in Mocked Tests

The Spring AI evaluation & observability module cares simultaneously about quality, **metrics, traces, cost, and latency**. Fake models are useful for testing **telemetry emission flows**, though this must stay separate from real operational numbers.

| Can be verified with fakes | Must be measured or cross-checked with a real model |
|---|---|
| Are `llm.request` / `llm.error` events emitted per branch? | Actual provider error frequency |
| Is the same correlation/request/trace ID preserved across RAG and tools? | Real trace distributions, network errors, and provider behavior |
| Are prompt version, model label, and index version attached to records? | Comparative quality across real versions |
| When a fake returns fixed token metadata, does the cost calculator apply the assumed pricing table properly? | Actual token usage, active pricing table, real invoice cost |
| When a fake clock advances 100 ms, does the code calculate duration properly? | Real p50/p95/p99 latency of retriever, tools, and model |
| Are prompts containing PII kept out of metric labels? | Compliance with data policies in production systems |

A test can use Micrometer's `SimpleMeterRegistry` to verify counter increments, or an observation handler that only records events. Direct Micrometer illustration:

```java
import static org.junit.jupiter.api.Assertions.*;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

try (var registry = new SimpleMeterRegistry()) {
    registry.counter("app.ai.flow.requests", "result", "fallback")
            .increment();

    assertEquals(1.0,
            registry.get("app.ai.flow.requests")
                    .tag("result", "fallback")
                    .counter()
                    .count());
}
```

The snippet above only illustrates **testing a metric recorder**. To verify an **application flow**, the registry must be injected into the real component executing the fallback branch and assertions must read the result **after calling the service**—never increment a counter inside the test itself and conclude the flow emitted the metric.

When measuring time, inject a fake `Clock` or `Ticker` to verify calculations. A fake model that responds instantaneously is meaningless for evaluating real latency, nor does it return real tokens for deriving cost. With Spring AI, metric/span names may vary by version; use names/attributes standardized for the project's version. Avoid putting prompt text, full responses, users, or order IDs into high-cardinality metric labels. Data needed for analysis should go into controlled traces/logs with sensitive fields redacted.

## 8. Test Matrix for RAG and Tool Calling

Before implementing fakes, clearly define the **logic branches that must remain stable**. The table below is a suggested test suite:

| Case | Fake input | Deterministic expectation |
|---|---|---|
| RAG-01 | Retriever returns one chunk with `id=policy-v2`; model returns a fixed sentence | Prompt includes chunk + ID, model is called once |
| RAG-02 | Retriever returns empty | Fallback triggers and model is not called |
| RAG-03 | Retriever returns two chunks in selected order | Prompt preserves order or applies deterministic sorting rule |
| RAG-04 | Retriever returns duplicate or unauthorized documents | Dedup/filter logic removes the right chunks before sending to model |
| RAG-05 | Model returns empty, invalid JSON, or missing citations | Validator handles the error instead of silently accepting it |
| TOOL-01 | Model turn 1 proposes allowed tool, turn 2 answers | Tool is called once, result is passed into turn 2 |
| TOOL-02 | Model proposes disallowed tool | Blocked before execution |
| TOOL-03 | Model omits or corrupts `orderId` | Business API is not called |
| TOOL-04 | Model repeats tool calls past limit | Stops and emits a controlled error |
| TOOL-05 | Tool times out / changes schema | Retries/falls back per policy without dangerous re-execution |
| OBS-01 | Fallback, success, and error branches triggered via fakes | Metrics/events emitted with exact labels and counts |
| OBS-02 | Fake clock, fake token usage | Math and formatting are right; never interpreted as real model performance |

For each case, record a clear **test name, input fixture, expected behavior**, and the real component under test. Fixtures can be organized by scenario such as `rag/no-evidence`, `rag/invalid-json`, and `tools/unknown-tool` so regression failures can be added easily. Test data must not contain API keys or real personal information.

### Avoid testing prompt wording too brittlely

For instance, checking `assertEquals` against an entire multi-thousand-character prompt can break tests after formatting edits that do not change behavior. When the requirement is **context structure**, test invariants: presence of question, source IDs, document boundaries, and empty-source handling policy. When the requirement is an **exact prompt version** (such as one locked for a release), test versioned snapshots and review snapshot diffs intentionally.

Using `contains("14 days")` alone cannot verify grounding: having a true statement in the prompt does not mean the model will actually follow it. This is why these tests must be paired with evaluation.

## 9. Relationship to Real-Model Evaluation

The three testing layers work together:

```mermaid
flowchart TD
    U["Code / prompt / model / index change"] --> D["Deterministic tests: fake model, fake retriever/tool"]
    D -->|Pass| C["Contract & integration tests"]
    C -->|Pass| E["Evaluation on real model"]
    E --> M["Relevance • Groundedness • Fact checking • Tool accuracy"]
    M --> O["Cross-check metrics/traces/cost/latency"]
    O --> G{"Meets quality thresholds and SLOs?"}
    G -->|Yes| R["Candidate for release"]
    G -->|No| F["Analyze regression and add test cases"]
    F --> D
```

Deterministic tests are especially helpful when changing `prompt template`, `retriever orchestration`, `tool dispatcher`, retry logic, or schema parsers. If they pass while evaluation drops:

- **Wrong retrieved sources:** check retrieved document IDs, scores, metadata filters, and index/embedding versions.
- **Right sources but wrong answer:** check the prompt actually sent, model version, context length, and how the model uses evidence.
- **Model picks the wrong tool:** check tool descriptions, schemas, actual calls, and task data; mocked tests only prove how the dispatcher handles a tool request.
- **Cost/latency increases:** check token usage, number of model turns, retries, and per-step spans; do not infer p95 from tests using fake models.

**Division of responsibility:** Unit tests with fakes answer "What will the code do *if* the model returns X?"; model evaluation answers "In practice, *does* the model return X, answer accurately, and exhibit the desired behavior?" These are two different questions, and both are necessary.

### Versioning and reproducibility

To keep a failure investigable across multiple prompt, model, and pipeline versions, store in evaluation results:

```json
{
  "caseId": "rag-001",
  "promptVersion": "p-07",
  "modelVersion": "provider-model-version",
  "indexVersion": "docs-2026-11",
  "datasetVersion": "eval-v3",
  "rubricVersion": "r2",
  "retrievedIds": ["policy-v2"],
  "traceId": "trace-example",
  "scores": {"relevance": 2, "groundedness": 2},
  "latencyMs": 812,
  "inputTokens": 520,
  "outputTokens": 48
}
```

These values only illustrate the format, not real measurement results. When saving runs executed with fakes, set `mode="simulated"` to separate them completely from real-model data; never feed scores from fakes into language-quality evaluation dashboards as if they were real results.

## 10. Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Fake always returns "OK" regardless of input | Misses prompts lacking documents or redundant model calls | Record requests, verify turn counts, and use scripted outputs |
| Mocking every method of the service under test | Test only verifies how the mock was configured | Keep service logic real, mock dependencies at boundaries |
| Using a fake to report "100% relevance" | Score only reflects answers written by the test itself | Evaluate on a real model with clear dataset and rubric |
| Checking real LLM responses verbatim with `assertEquals` | Tests become flaky even when answers are semantically right | Use fakes for deterministic branches; rubrics and evaluators for semantics |
| Not inspecting the requests received by the fake | Fake returns right output even when prompt/context is broken | Record and assert critical content and metadata |
| Letting the fake model propose arbitrary tools | May miss allowlist and permission checks | Test allowed tools, forbidden tools, bad arguments, and turn limits |
| Testing timeouts with real `Thread.sleep` | Slow tests dependent on OS scheduling | Inject fake clocks, schedulers, and backoffs |
| Treating a mocked ChatModel as provider compatibility verification | Misses real API changes | Add contract/integration smoke tests |
| Treating fake latency/tokens as production metrics | Wrong conclusions about cost and SLOs | Measure metrics/traces on real models and infrastructure |
| Committing sensitive data in snapshot tests | Data leakage via repository and CI logs | Use synthetic data, redaction, and access controls |

## 11. Practice Exercise

Design a customer support chatbot with two capabilities: answering exchange policy questions via RAG and checking orders via `getOrderStatus`. Use **hypothetical** data: `policy-v2` specifies 14 days; order `DH-001` has status "In transit."

**Part A — Deterministic RAG**

1. Create a fake retriever returning `policy-v2` and a scripted model returning "14 days."
2. Test that the prompt contains the question, document content, and source ID, and that the model is called once.
3. Have the retriever return an empty list: verify fallback and no model call.
4. Have the model return a blank string: verify the error is handled instead of emitting an empty answer.

**Part B — Deterministic Tool Calling**

1. Fake model returns `CallTool("getOrderStatus", {"orderId":"DH-001"})`, then `FinalAnswer("Order is in transit")`.
2. Fake tool records the order ID and returns "In transit."
3. Test model call count, tool call count, and the content of the second turn.
4. Try `refundOrder`, a missing `orderId`, and two consecutive tool calls: verify the flow stops per rules.

**Part C — Connecting to Evaluation and Observability**

1. Add `promptVersion` and `pipelineVersion` labels in test events or traces.
2. Run deterministic tests on every pull request.
3. Build a separate evaluation set containing questions with valid sources, no sources, and tool-requiring questions; call a real model on a schedule or before release.
4. Compare relevance, groundedness, tool-call accuracy, tokens, cost, and latency across prompt/model/index changes. Use traces to diagnose root causes if scores drop.

**Self-check question:** A fake model always returns "14 days," all unit tests are green, yet when using a real model the chatbot answers "30 days." What bug did the tests miss? Answer: unit tests do not verify the real model's ability to read and obey evidence. Check the retrieved documents and actual prompt in the trace, then run evaluation with reference sources to determine whether it is a retrieval or generation failure.

## 12. Takeaways

- **Mocking models** pins a variable dependency so application logic can be tested quickly, cheaply, and reproducibly.
- **Scripted fakes with request history** are more effective than fakes returning a single fixed string; they catch extra calls, missing calls, wrong ordering, and wrong content.
- **RAG** needs tests for context, retrieved sources, fallbacks, and response handling; **tool calling** needs tests for tool names, parameters, permissions, ordering, turn counts, and error handling.
- In **Spring AI**, place fakes at business boundaries to keep unit tests resilient; use fake `ChatModel` or HTTP stubs when testing real `ChatClient` integration.
- Fakes can verify **metric/trace emission mechanisms and simulated calculations**, but cannot measure real answer quality, tokens, cost, or model latency.
- A reliable strategy combines **deterministic tests → contract/integration tests → real-model evaluation → observability**, while versioning prompts, models, datasets, and pipelines.
