# Model Observability: Tracking Duration, Finish Reason, and Errors

## 1. Why Track All Three Signals Together?

When a Spring AI application calls a chat model, the operational question is not just **"how long did the model take to respond?"**. A call that finishes very quickly may still have been cut off mid-sentence by a token limit; a call returning a refusal text may be valid policy-compliant behavior; and a call that times out may produce no `ChatResponse` at all from which to read a finish reason.

Therefore, properly observing `ChatModel` requires combining three groups of information:

1. **Duration/latency:** how long the model operation took, whether it is still running or completed, and whether there is a long latency tail.
2. **Generation finish status (finish reason):** did the model stop because it completed, hit the output limit, request a tool call, get filtered for safety, or omit a reason?
3. **Technical errors (error/exception):** did a timeout, authentication failure, quota limit, network error, or provider/SDK exception occur?

This topic belongs to the **Model Observability** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. Across the module, these metrics sit alongside evaluation datasets, relevance criteria, fact checking, and RAG or tool-calling tests; the goal is to uncover why quality, cost, or latency shifted after updating prompt, model, or pipeline versions.

For example, an evaluation suite might report that the answer pass rate dropped from 90% to 75%. From that single number alone, you do not know whether the retriever pulled the wrong sources, the model generated an unsuitable response, the prompt constrained the output too tightly, or the judge calls themselves failed. Duration, finish reason, and exceptions help **narrow down the cause**, though you still must inspect the actual data and responses before concluding.

**Learning objectives:**

- Distinguish `gen_ai.client.operation` from `ChatClient`, tool, advisor, and HTTP observations.
- Read timer `count/sum/max`, active operation counts, and P95/P99 histograms.
- Read `ChatGenerationMetadata.getFinishReason()` and Spring AI 2.1.x's `getFinishReasonCategory()`.
- Classify `COMPLETED`, `TRUNCATED`, `TOOL_CALL`, `FILTERED`, `OTHER`, and `UNSPECIFIED` accurately.
- Separate **protocol-valid model outcomes** from **model call errors**, **data conversion errors**, and **content quality failures**.
- Write Java instrumentation and regression tests for different termination outcomes.
- Design dashboards/alerts while protecting privacy in traces and metrics.

## 2. Three Different Kinds of "Completion"

In practice, a request can "finish" at three different layers.

| Layer | Example | Meaning | Not Equivalent To |
| --- | --- | --- | --- |
| **Model call lifecycle** | Micrometer timer stops and records duration | The `ChatModel` turn completed, errored, or was canceled along the observed execution path | Whether the answer was accurate or complete |
| **Why the model stopped generating** | `stop`, `length`, `tool_calls`, `content_filter` | The provider/model indicates why generation stopped | HTTP success or failure |
| **Business/quality verdict** | `RelevancyEvaluator.isPass()`; fact-checking tests | Whether the response meets quality criteria | Whether the provider call threw an exception |

Example:

~~~text
HTTP request:          200 OK
ChatModel operation:   0.8 seconds, no exception
Finish reason:         length
Answer:                "The refund window is..."
Quality:               FAIL because the answer was cut off and missing information
~~~

The case above is not an HTTP communication error. The model returned a valid `ChatResponse` with the stop category `TRUNCATED`. To fix it, examine output token limits, prompt length, cost, and input data.

Another case:

~~~text
HTTP request:          429 Too Many Requests
ChatModel operation:   exception or retry
Finish reason:         none, because no valid generation was received
Quality:               cannot score this turn
~~~

Do not assign `finishReason="ERROR"` as if it were a provider-returned value: this is a **technical error** and needs a distinct application-layer status.

~~~mermaid
flowchart TD
    U["User request / evaluation case"] --> C["ChatClient / pipeline"]
    C --> M["ChatModel: gen_ai.client.operation"]
    M --> P["Provider / gateway"]
    P --> D{"Did the call return ChatResponse?"}
    D -->|"Yes"| G["Generation metadata"]
    G --> F["Finish reason / category"]
    F --> V["Evaluate content and completeness"]
    D -->|"Exception"| E["Error: timeout, quota, network, auth"]
    E --> O["Record error status and duration"]
    V --> O2["Record quality result and duration"]
    O --> R["Multi-dimensional report"]
    O2 --> R
~~~

This diagram is an application-built analytical model. Spring AI does not automatically export all combined states in the diagram as a single enum.

## 3. Where Is Duration Measured?

In Spring AI, instrumented `ChatModel` implementations create a `gen_ai.client.operation` observation for `call(...)` and `stream(...)`. Observations let Micrometer record durations and link trace context with surrounding operations.

Common measurement layers:

| Observation Layer | Common Name | Reflected Latency |
| --- | --- | --- |
| Application API request | HTTP server observation name depending on Spring Boot | User waiting for the entire request |
| `ChatClient` | `spring.ai.chat.client` | Client call, potentially including advisors |
| Advisor/RAG | `spring.ai.advisor` | Advisor step and child operations |
| Vector store | `db.vector.client.operation` | Vector data query/write operations |
| `ChatModel` | `gen_ai.client.operation` | Model call operation by provider |
| HTTP SDK/provider | E.g. `okhttp.requests` on supported providers | One HTTP attempt to the API/gateway |
| Tool execution | `spring.ai.tool` | Tool call where instrumented |

**Spans can be nested.** Do not sum the durations of `ChatClient` + `ChatModel` + HTTP spans to get total time, because child time is already included inside parent time. If a request calls the model multiple times due to tool calling, judges, or retries, analyze the call count as well.

### 3.1. Call Duration Differs from User-Perceived Latency

An illustrative pipeline:

~~~text
HTTP /api/ask                 2.60 s
  ChatClient                  2.38 s
    Retrieval advisor         0.42 s
      Vector query            0.29 s
    ChatModel #1              0.88 s
    Tool execution            0.15 s
    ChatModel #2              0.71 s
  Application formatting      0.11 s
~~~

These numbers and structure are **hypothetical**, not an actual trace. In a RAG pipeline that also runs `RelevancyEvaluator` synchronously, there may be an additional **judge** ChatModel call, further increasing end-to-end latency.

When measuring:

- **Model latency:** use `gen_ai.client.operation`.
- **Retrieval latency:** use the corresponding vector store/advisor observations.
- **User response latency:** use the HTTP/application span wrapping the entire handler.
- **Offline evaluation latency:** measure the evaluator orchestration as well, not just the model call.
- **Time to first token (TTFT)** during streaming: requires separate measurement for the first chunk, not derived from stream-completion duration.

### 3.2. Streaming and Duration

When calling `stream(...)`, a model may send early tokens quickly yet keep generating for a long time. For example:

~~~text
Subscription time:       0 ms
First chunk:           180 ms
Last chunk:          1,920 ms

Illustrative TTFT:     180 ms
Full-stream time:    1,920 ms
~~~

These two quantities measure different aspects of the experience: users may see text very quickly even though the stream takes longer to finish. When storing metrics, clearly define the start timestamp, first-chunk timestamp, end timestamp, and `cancel`/`error` handling paths.

The observation duration of `ChatModel.stream(...)` **does not automatically equal TTFT**. Some providers/SDKs also process streams on different threads, affecting the parent-child linkage of HTTP spans.

## 4. Default Metrics: Counts, Total Time, and Active Operations

Spring AI uses Micrometer Observation, and meters are converted by exporters into Prometheus series. Base observation name:

~~~text
gen_ai.client.operation
~~~

Typical Prometheus series:

| Series | Measurement Type | How to Read |
| --- | --- | --- |
| `gen_ai_client_operation_seconds_count` | Timer count | Number of **recorded completed operations** |
| `gen_ai_client_operation_seconds_sum` | Timer sum | Total duration of completed operations (seconds) |
| `gen_ai_client_operation_seconds_max` | Timer max | Maximum duration within the registry window |
| `gen_ai_client_operation_active_seconds_count` | Long-task timer gauge | Number of currently running operations in supported versions/exporters |
| `gen_ai_client_operation_active_seconds_sum` | Long-task timer gauge | Elapsed active time summed across currently running operations |
| `gen_ai_client_operation_active_seconds_max` | Long-task timer gauge | Longest currently active operation |

The `active` series names are documented differently across some Spring AI/Micrometer versions. Before writing queries, **inspect the actual series at `/actuator/prometheus`**. `_seconds_count` does not count successes only; failed turns can also record duration and an error label.

For model metrics, low-cardinality keys typically include:

- `gen_ai.operation.name=chat`.
- `gen_ai.system` — provider identified by model instrumentation.
- `gen_ai.request.model` — requested model.
- `gen_ai.response.model` — model reported by the response when available.
- `error` — Micrometer error label; in the Spring AI 2.1-SNAPSHOT metrics page, its value is typically the exception type or `none`.

**Do not treat `gen_ai.response.finish_reasons` on par with the timer labels above.** Spring AI lists finish reasons among **high-cardinality trace attributes**; they are not guaranteed to be default timer labels directly filterable in Prometheus.

### 4.1. Two Basic Calculations

Over a measurement window:

~~~text
completed_model_calls = delta(seconds_count)

mean_model_latency_seconds =
    delta(seconds_sum) / delta(seconds_count)
~~~

Hypothetical example with 50 completed calls totaling 75 seconds of model time:

~~~text
mean_model_latency = 75 / 50 = 1.5 seconds/call
~~~

The mean can hide long tails. If 49 turns are very fast and one takes 30 seconds, the mean does not fully capture user experience. To see P95/P99, you need the duration distribution.

## 5. PromQL: Measuring Throughput, Mean Latency, Error Rate, and P95

The following queries are **examples** based on Spring AI 2.1.x series names when the Prometheus exporter outputs the corresponding labels. They are not results executed inside this repository.

**Chat operations per second by provider:**

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

**Average latency by provider:**

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_sum{
    gen_ai_operation_name="chat"
  }[5m])
)
/
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

**Model errors per second by provider and exception type:**

~~~promql
sum by (gen_ai_system, error) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat",
    error!="none",
    error!=""
  }[5m])
)
~~~

**Model call error rate**, provided the timer actually carries the `error` label with the semantics above:

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat",
    error!="none",
    error!=""
  }[5m])
)
/
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

The denominator here is **model operations**, not user requests. Errors retried at the SDK/gateway layer may appear at the HTTP attempts layer differently from the model operation; check whether each retry is counted before making comparisons.

### 5.1. P95/P99 Requires a Histogram

`seconds_sum / seconds_count` cannot compute percentiles. According to the Spring AI 2.1-SNAPSHOT metrics guide, you can enable histograms for the timer:

~~~properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
~~~

When `gen_ai_client_operation_seconds_bucket` is actually emitted:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system) (
    rate(gen_ai_client_operation_seconds_bucket{
      gen_ai_operation_name="chat"
    }[5m])
  )
)
~~~

If the `_bucket` series is absent, the query above returns no valid results: verify the exporter, config, histogram buckets, and version before building dashboards. For providers with only a few calls, P95 over a 5-minute window can be very noisy.

### 5.2. Active vs. Completed Operations

`active` data is especially useful when investigating hung requests:

~~~promql
sum by (gen_ai_system) (
  gen_ai_client_operation_active_seconds_count
)
~~~

This query only applies when the registry/exporter emits this exact name. **`active_seconds_count` is a gauge of currently running operations**, not completed calls. A long-running active operation is not yet reflected in the duration metrics of completed operations. In environments with long streams, monitor both metrics together.

## 6. Finish Reason: Why Did the Model Stop Generating?

`ChatResponse` can contain one or more `Generation` objects. Each generation has `ChatGenerationMetadata`, where `getFinishReason()` returns the **raw** reason string used by the provider.

Examples of raw values you may encounter:

~~~text
stop
end_turn
STOP
length
max_tokens
tool_calls
content_filter
refusal
SAFETY
~~~

These names are **illustrative** only; no single provider uses all of them. Never blindly map arbitrary unfamiliar strings to `stop` or `error`.

Spring AI **2.1.0** introduces a unified classification `getFinishReasonCategory()`, saving applications from having to build custom mapping tables from `stop/end_turn/STOP/...` for every provider.

| `FinishReasonCategory` | Meaning | Recommended Response |
| --- | --- | --- |
| `COMPLETED` | Model finished generating the answer | Still verify correctness and completeness against business criteria |
| `TRUNCATED` | Answer was cut off by a length or token limit | Check output limit, prompt size, and answer length |
| `TOOL_CALL` | Model requested a tool invocation | Track tool execution and the next model turn; **not an error by default** |
| `FILTERED` | Safety filter blocked output or model refused | Distinguish legitimate safety behavior from workflow errors |
| `OTHER` | Reason has no common mapping or is unrecognized | Safely store raw finish reason and inspect provider docs |
| `UNSPECIFIED` | Provider did not supply a reason | Record missing data; do not assume normal completion |

**Important note:** these categories represent **generation stop** states. They are not equivalent to HTTP status codes, exceptions, content correctness, or quality labels. `COMPLETED` only says generation finished as reported by the provider—it does not prove the answer is accurate.

### 6.1. Why Keep Both Raw Reason and Category?

For cross-provider comparison, `COMPLETED` is a very useful unified label for dashboards. However, to investigate provider-specific issues, you need to know whether the provider returned `stop` or `end_turn`. Conversely, a new raw reason may get bucketed into `OTHER` and require updating your understanding of the API.

An application-designed record:

~~~json
{
  "caseId": "rag-eval-017",
  "provider": "example-provider",
  "requestedModel": "example-model-v2",
  "rawFinishReason": "length",
  "finishCategory": "TRUNCATED",
  "modelCallSucceeded": true
}
~~~

This is an **illustrative schema**, not a record emitted verbatim by Spring AI. For model calls that fail before receiving a response, leave finish reason/category **missing** or mark `NOT_AVAILABLE` separately at the reporting layer—do not arbitrarily assign `UNSPECIFIED` as if the model returned empty metadata.

### 6.2. Tool Call Is a State Transition, Not a Failure

In a tool-calling loop:

~~~text
ChatModel #1 -> finishCategory=TOOL_CALL
Tool "getOrderStatus" -> success
ChatModel #2 -> finishCategory=COMPLETED
Answer -> "The order is out for delivery..."
~~~

This is a **scenario**, not an executed trace. If a dashboard treats `TOOL_CALL` as an error, every tool-enabled agent will be falsely flagged. Measure tool success/error rate, number of model turns, and the final outcome separately.

### 6.3. Is Filtered a Technical Error?

Not necessarily. A provider can return a response with category `FILTERED` and succeed at the HTTP/SDK layer; in that case the model call throws no exception, though the answer may be empty or a refusal. When converting to an entity, `ChatClient.entity(...)` can throw `ContentFilteredException` if the result cannot be converted, according to the Spring AI 2.1.0 documentation.

Therefore, distinguish:

- `FILTERED` is a generation stop reason.
- `ContentFilteredException` is an exception during the conversion/entity step that may relate to content filtering.
- `RelevancyEvaluator.isPass() == false` is the evaluator's verdict.
- `EVALUATION_ERROR` is an application-defined status when the scoring step could not complete.

Do not force these four distinct phenomena into a single `ERROR` label.

## 7. Java: Reading Finish Reason from ChatResponse

When analyzing metadata, retrieve `ChatResponse` instead of only calling `content()`.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.ChatGenerationMetadata;
import org.springframework.stereotype.Service;

@Service
public class ObservedFinishReasonService {

    private final ChatClient chatClient;

    public ObservedFinishReasonService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public void inspect(String question) {
        ChatResponse response = chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();

        if (response == null || response.getResult() == null) {
            System.out.println("No Generation available to read metadata");
            return;
        }

        ChatGenerationMetadata metadata =
                response.getResult().getMetadata();

        if (metadata == null) {
            System.out.println("No finish metadata available");
            return;
        }

        String rawReason = metadata.getFinishReason();

        // Spring AI 2.1.x: cross-provider unified category.
        String category = metadata.getFinishReasonCategory() == null
                ? "UNSPECIFIED"
                : metadata.getFinishReasonCategory().name();

        System.out.println("Raw finish reason: " + rawReason);
        System.out.println("Finish category: " + category);
    }
}
~~~

This example prints **metadata only** for learning purposes and does not log user content. In production, use controlled loggers/telemetry instead of `System.out.println`. `getResult()` usually returns the first generation; if the provider returns multiple generations, inspect each generation rather than assuming all share the same finish reason.

### 7.1. When There Are Multiple Generations

Spring AI 2.1.0 documentation provides `ChatResponse.hasFinishReasonCategory(...)` to check whether **any generation** matches a target category. For example, you can use a condition like:

~~~java
// Directional pseudocode: import FinishReasonCategory from your
// Spring AI version, or obtain the enum via generation metadata.

boolean hasTruncated = response.getResults().stream()
        .anyMatch(gen -> gen.getMetadata() != null
                && gen.getMetadata().getFinishReasonCategory() != null
                && "TRUNCATED".equals(
                        gen.getMetadata()
                                .getFinishReasonCategory()
                                .name()));

System.out.println("Has truncated generation: " + hasTruncated);
~~~

Note that `getFinishReasonCategory()` is only available in Spring AI **2.1.x and later** per release documentation; if a project uses an older version, use `getFinishReason()` with a separately tested mapping, or upgrade the dependency accordingly.

### 7.2. When Metadata Is Missing

If a call succeeds without a finish reason, record **`UNSPECIFIED`** per its semantics. If **no response is returned due to an exception**, record **`MODEL_CALL_ERROR`** rather than synthesizing a fake `Generation` with category `UNSPECIFIED`.

A missing finish reason does not mean the model was truncated, nor does it prove normal completion. Different providers and streaming modes may report metadata inconsistently.

## 8. Classifying Outcomes: Model Errors, Generation Status, and Quality

To avoid turning every `FAIL` into an "AI error," design a clear status table:

| Observed Signal | Suggested Application Status | Where to Address |
| --- | --- | --- |
| Received `ChatResponse`, category `COMPLETED` | `COMPLETED` | Check content against business criteria |
| Category `TRUNCATED` | `TRUNCATED` | Output/context limits, content summarization |
| Category `TOOL_CALL` | `TOOL_HANDOFF` | Tool runtime and next model call |
| Category `FILTERED` | `FILTERED` | Safety policy, refusal/escalation flow |
| Category `OTHER` / `UNSPECIFIED` | `UNKNOWN_FINISH` | Metadata/provider/SDK |
| No `ChatResponse` and no exception | `EMPTY_RESPONSE` | API contract, parser, client adapter |
| Timeout, auth, rate limit, HTTP error, network exception | `MODEL_CALL_ERROR` | Retry/backoff, provider, and infrastructure |
| Response present but JSON parser step failed | `OUTPUT_PARSE_ERROR` | Structured output/parser |
| Response present, relevance test failed | `QUALITY_FAIL` | Answer prompt, retrieval, sources, and judge rubric |

**Labels such as `TOOL_HANDOFF`, `EMPTY_RESPONSE`, `MODEL_CALL_ERROR`, and `QUALITY_FAIL` are an application taxonomy used in this lesson**, not enums automatically returned by Spring AI in `EvaluationResponse`.

### 8.1. One Issue Can Affect Multiple Signals Simultaneously

Suppose the answer model finishes, but its output is cut off (`TRUNCATED`). Next, a parser attempts to deserialize the text as JSON and throws an exception. In that case:

- The model call itself may have **no SDK-layer error**.
- The finish reason is `TRUNCATED`.
- The parser step produces `OUTPUT_PARSE_ERROR`.
- The business case may go unscored or be flagged as incomplete.
- Model latency and parser latency must be measured **separately**.

If a dashboard only shows "exception count increased," developers need traces to know whether the failure came from the provider or the conversion layer.

## 9. Pure Java: An Outcome Classifier for Testing

A provider-independent classifier helps regression tests verify how dashboards interpret metadata. For example:

~~~java
import java.util.Locale;

public enum ChatOutcome {
    COMPLETED,
    TRUNCATED,
    TOOL_HANDOFF,
    FILTERED,
    OTHER_FINISH,
    UNSPECIFIED_FINISH,
    EMPTY_RESPONSE,
    MODEL_CALL_ERROR
}
~~~

~~~java
import java.util.Locale;

public final class ChatOutcomeClassifier {

    private ChatOutcomeClassifier() {
    }

    public static ChatOutcome classify(
            boolean responsePresent,
            boolean callFailed,
            String finishCategoryName) {

        if (callFailed) {
            return ChatOutcome.MODEL_CALL_ERROR;
        }
        if (!responsePresent) {
            return ChatOutcome.EMPTY_RESPONSE;
        }
        if (finishCategoryName == null
                || finishCategoryName.isBlank()) {
            return ChatOutcome.UNSPECIFIED_FINISH;
        }

        return switch (finishCategoryName.trim()
                .toUpperCase(Locale.ROOT)) {
            case "COMPLETED" -> ChatOutcome.COMPLETED;
            case "TRUNCATED" -> ChatOutcome.TRUNCATED;
            case "TOOL_CALL" -> ChatOutcome.TOOL_HANDOFF;
            case "FILTERED" -> ChatOutcome.FILTERED;
            case "OTHER" -> ChatOutcome.OTHER_FINISH;
            case "UNSPECIFIED" -> ChatOutcome.UNSPECIFIED_FINISH;
            default -> ChatOutcome.OTHER_FINISH;
        };
    }
}
~~~

In the code above, `responsePresent` and `callFailed` are supplied by the model-calling layer based on **actual execution outcomes**. Do not set `callFailed=true` merely because the finish category is `FILTERED` or `TRUNCATED`.

### 9.1. Unit Test Without Calling an LLM

~~~java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ChatOutcomeClassifierTest {

    @Test
    void normalCompletionIsNotAnAccuracyClaim() {
        assertThat(ChatOutcomeClassifier.classify(
                true, false, "COMPLETED"))
                .isEqualTo(ChatOutcome.COMPLETED);
    }

    @Test
    void truncatedOutputIsNotAnException() {
        assertThat(ChatOutcomeClassifier.classify(
                true, false, "TRUNCATED"))
                .isEqualTo(ChatOutcome.TRUNCATED);
    }

    @Test
    void toolCallIsNotTechnicalFailure() {
        assertThat(ChatOutcomeClassifier.classify(
                true, false, "TOOL_CALL"))
                .isEqualTo(ChatOutcome.TOOL_HANDOFF);
    }

    @Test
    void distinguishesFilteredAndUnspecified() {
        assertThat(ChatOutcomeClassifier.classify(
                true, false, "FILTERED"))
                .isEqualTo(ChatOutcome.FILTERED);

        assertThat(ChatOutcomeClassifier.classify(
                true, false, null))
                .isEqualTo(ChatOutcome.UNSPECIFIED_FINISH);
    }

    @Test
    void distinguishesEmptyResponseFromThrownError() {
        assertThat(ChatOutcomeClassifier.classify(
                false, false, null))
                .isEqualTo(ChatOutcome.EMPTY_RESPONSE);

        assertThat(ChatOutcomeClassifier.classify(
                false, true, null))
                .isEqualTo(ChatOutcome.MODEL_CALL_ERROR);
    }
}
~~~

These tests **require no API key or provider**. They guard application-layer classification logic rather than verifying whether a real model produces the right finish reason. To verify end-to-end behavior, build a separate integration test suite.

## 10. Observing Finish Outcomes Separately in Micrometer

Finish reasons can live in high-cardinality trace attributes under `gen_ai.response.finish_reasons`. If you need to track the percentage of `TRUNCATED` responses per model, do not assume a `gen_ai_response_finish_reasons` label exists on the Prometheus timer by default.

A proactive approach is to **create a dedicated business metric** after reading `ChatResponse`, using a bounded label set:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.chat.model.ChatResponse;

public final class ChatOutcomeMetrics {

    private final MeterRegistry registry;

    public ChatOutcomeMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(String role, ChatOutcome outcome) {
        registry.counter(
                "application.chat.outcome",
                "workflow_role", role,
                "outcome", outcome.name()
        ).increment();
    }
}
~~~

For example, an application restricts `role` to `answer`, `judge`, or `summarizer`. Keep the value set small to avoid uncontrolled cardinality growth. **Never use questions, raw responses, request IDs, or user IDs as metric tags.**

### 10.1. Why Custom Metrics Must Be Attached at the Right Layer

If you record a metric right after `ChatClient.call().chatResponse()`, it reflects **the outcome returned by the client to the application**, which may have passed through a tool loop or advisors. If you want to count **individual model operations**, instrument each `ChatModel` call or use an appropriate observation handler. The two denominators are different:

~~~text
response_outcomes_per_user_request
model_finish_categories_per_model_call
~~~

A request with tool calling can trigger multiple model calls: the first turn `TOOL_CALL` and the subsequent turn `COMPLETED`. Never take a ratio across two metrics with different denominators and conclude there is a bug.

### 10.2. Wrapping Business Flows with an Observation

You can attach a custom-named observation to correlate answer model calls with the request trace:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public final class TracedAnswerOperation {

    private final ChatModel model;
    private final ObservationRegistry registry;

    public TracedAnswerOperation(
            ChatModel model, ObservationRegistry registry) {
        this.model = model;
        this.registry = registry;
    }

    public ChatResponse call(String question) {
        Observation observation = Observation
                .createNotStarted("application.answer", registry)
                .lowCardinalityKeyValue("workflow.role", "answer");

        observation.start();

        try (Observation.Scope ignored = observation.openScope()) {
            ChatResponse result = model.call(new Prompt(question));

            ChatOutcome outcome = ChatOutcomeClassifier.classify(
                    result != null && result.getResult() != null,
                    false,
                    result == null || result.getResult() == null
                    || result.getResult().getMetadata() == null
                    || result.getResult()
                             .getMetadata()
                             .getFinishReasonCategory() == null
                        ? null
                        : result.getResult().getMetadata()
                                .getFinishReasonCategory().name()
            );

            observation.lowCardinalityKeyValue(
                    "finish.category", outcome.name());

            return result;
        }
        catch (RuntimeException ex) {
            observation.error(ex);
            observation.lowCardinalityKeyValue(
                    "finish.category", "MODEL_CALL_ERROR");
            throw ex;
        }
        finally {
            observation.stop();
        }
    }
}
~~~

`application.answer` is an **application-created observation**, not a default Spring AI name. It separates answer calls from judge calls in traces; the inner `ChatModel` still emits its own `gen_ai.client.operation` observation if supported by the implementation.

The sample code records `MODEL_CALL_ERROR` when a `RuntimeException` occurs and **rethrows the exception** for the caller to handle. If the application has another error policy, design accordingly. Never catch every `Throwable` and silently return `COMPLETED`; never convert exceptions into a `NO` verdict from `RelevancyEvaluator`.

### 10.3. PromQL with Custom Metrics

Assuming the custom counter above is exported as `application_chat_outcome_total`, you can compute the rate of `TRUNCATED` outcomes in the `answer` group among counted statuses:

~~~promql
sum(
  rate(application_chat_outcome_total{
    workflow_role="answer",
    outcome="TRUNCATED"
  }[5m])
)
/
sum(
  rate(application_chat_outcome_total{
    workflow_role="answer"
  }[5m])
)
~~~

If some exceptions were not recorded into the outcome counter, this ratio **does not represent all attempts**. Maintain an explicit denominator and record `MODEL_CALL_ERROR` in the catch branch if reporting by attempts. Do not measure by counting high-cardinality trace fields from a sampled subset of traces and assuming it represents the rate across all traffic.

## 11. Distinguishing Technical Error Categories

| Error | Operational Symptom | Common Handling Path | Note |
| --- | --- | --- | --- |
| **Timeout** | High duration, exception, or canceled request | Check network/provider, deadlines, bounded retries | A timeout does not mean the model generated `TRUNCATED` |
| **Rate limit / quota** | HTTP 429 or corresponding provider exception | Backoff, quota, load distribution | Errors may be retried before the app receives a result |
| **Authentication/authorization** | HTTP 401/403 or exception | Verify secrets, permissions, endpoint | Do not keep retrying with invalid credentials |
| **Transport/network** | Connect/reset/SSL/DNS exception | Inspect HTTP spans, gateway, network | `ChatResponse` may be absent |
| **Request validation** | 400, invalid model/options/schema | Fix input, API version, or model options | Do not confuse config errors with answer quality |
| **Content filtering** | Response has `FILTERED` or entity-conversion exception | Safety policy, valid fallback | Do not automatically classify as a provider outage |
| **Output parsing** | Response arrived, but JSON/entity conversion failed | Fix schema, template, or parser | The model call itself may have finished normally |
| **Tool failure** | Tool throws exception or returns bad data | Inspect `spring.ai.tool` and flow | Model `TOOL_CALL` is not an error |
| **Evaluation judge failure** | Judge timeout, missing verdict, invalid format | Separate `EVALUATION_ERROR` from `QUALITY_FAIL` | Do not distort dataset pass rates |

For retries, there are at least **two layers to distinguish**:

- **Provider/SDK HTTP attempts:** multiple network requests may occur for a single model call.
- **Application model invocation attempts:** the caller decides to re-invoke the entire `ChatModel`, creating multiple model operations.

The two layers do not necessarily emit the same span types or counts. When investigating, retain attempt IDs and per-layer durations rather than assuming one user request maps one-to-one to one HTTP request.

## 12. Streaming: Receiving Chunks, Cancellations, and Stream Errors

When using `stream()`, at least four things can happen:

1. The stream completes after delivering all chunks.
2. The provider sends a finish reason on some chunk.
3. The subscriber **cancels** the stream before the provider finishes.
4. The publisher emits `onError` due to connection/provider issues or internal processing.

Notably, according to Spring AI 2.1.0 documentation, **the finish reason category of each chunk is determined from that chunk's contents**. If a provider spreads a refusal or tool call across multiple chunks, the category of the **final chunk** or **aggregated response** does not necessarily reflect the full semantic state of the entire stream.

Do not read only the final chunk's metadata and report "all streams COMPLETED." If you need to audit the final state of a streaming session, define an explicit **event aggregation strategy**, and keep `CANCELLED` separate from `FAILED` or `COMPLETED`.

### 12.1. Java Example Measuring TTFT and Lifecycle

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;

import reactor.core.publisher.Flux;

public final class StreamTimingService {

    private final ChatClient client;

    public StreamTimingService(ChatClient client) {
        this.client = client;
    }

    public Flux<ChatResponse> stream(String question) {
        return Flux.defer(() -> {
            long startedNanos = System.nanoTime();
            AtomicBoolean seenFirstChunk = new AtomicBoolean(false);

            return client.prompt()
                    .user(question)
                    .stream()
                    .chatResponse()
                    .doOnNext(chunk -> {
                        if (seenFirstChunk.compareAndSet(false, true)) {
                            long ttftMs = TimeUnit.NANOSECONDS.toMillis(
                                    System.nanoTime() - startedNanos);

                            recordFirstChunkLatency(ttftMs);
                        }
                    })
                    .doOnError(ex -> recordStreamError(ex.getClass().getSimpleName()))
                    .doFinally(signal -> {
                        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - startedNanos);
                        recordStreamEnd(signal.name(), elapsedMs);
                    });
        });
    }

    private void recordFirstChunkLatency(long milliseconds) {
        // Record to a custom timer/histogram; do not log chunk content.
    }

    private void recordStreamError(String errorClass) {
        // Categorize errors with bounded cardinality.
    }

    private void recordStreamEnd(String signalType, long elapsedMs) {
        // onComplete, onError, and cancel are distinct signals.
    }
}
~~~

This example measures **time to the first `ChatResponse` chunk**, not necessarily the exact **first text token**: a chunk may contain metadata or tool info before any text arrives. To measure TTFT for **visible text**, record the timestamp only when a chunk actually contains text rendered by the UI.

`doFinally(...)` distinguishes `CANCEL` from `ON_COMPLETE` and `ON_ERROR`; it does not automatically guarantee that Spring AI/model instrumentation records the exact same status into the default timer. Verify the real flow, especially when clients disconnect or users click stop.

## 13. Combining with RelevancyEvaluator and Fact Checking

A single RAG dataset run can produce three sets of signals:

| Group | Data | Example |
| --- | --- | --- |
| **Model operation** | Duration, provider/model, exception, finish reason | `TRUNCATED`, 2.4 seconds, no exception |
| **RAG inputs** | Question, context, source/version, tool output | Retriever fetched an outdated policy |
| **Quality evaluation** | `RelevancyEvaluator.isPass()`, groundedness/claim verification | Response did not address the question |

A `TRUNCATED` case may cause `RelevancyEvaluator` to return `false` because the response is incomplete, yet you **should not assume** every `TRUNCATED` turn is a `QUALITY_FAIL`; sometimes the beginning already contains a sufficient answer. Quality verdicts require a proper rubric and ground-truth labels.

Similarly, a `FILTERED` turn may be policy-compliant refusal behavior. If a benchmark does not distinguish legitimate queries from queries that ought to be refused, quality reports can easily be misinterpreted.

### 13.1. What Else Should the Dataset Record?

Suggested application-designed record:

~~~json
{
  "caseId": "return-policy-2026-033",
  "datasetVersion": "rag-eval-v5",
  "answerPromptVersion": "prompt-v9",
  "answerModelVersion": "answer-model-v4",
  "judgeModelVersion": "judge-model-v2",
  "retrieverVersion": "retriever-v7",
  "answerCallDurationMs": 1180,
  "answerRawFinishReason": "length",
  "answerFinishCategory": "TRUNCATED",
  "answerModelError": null,
  "judgeCallDurationMs": 340,
  "judgeCallStatus": "SUCCESS",
  "relevancePass": false
}
~~~

This is **hypothetical JSON**, not default output from Spring AI. Status fields should be recorded alongside denominator definitions, missing states, versions, and data sources.

### 13.2. Analyzing Results by Group

A useful dashboard can answer:

- Did the `QUALITY_FAIL` rate rise specifically among `TRUNCATED` answers?
- Are there more `FILTERED` outcomes with a new model or prompt version?
- Are cases where the judge timed out accidentally being included in the relevance pass-rate denominator?
- After lowering `max_tokens` to save cost, did the `TRUNCATED` rate and retry count increase?
- Do slower cases have more retrieval chunks or more tool calls?

Analyze using **observed evidence**: keep the judge model/rubric fixed when comparing answer models, and keep the dataset and source context consistent. Never conclude an answer is "correct" simply because `finishCategory=COMPLETED`.

## 14. Designing Operational Alerts Around Behavior, Not Raw Numbers

Suppose a team sets illustrative operational thresholds:

| Signal | Trial Threshold | Action |
| --- | --- | --- |
| Model call error rate | Above 3% for 10 minutes | Check provider/network/quota |
| P95 model duration | Above 4 seconds for 10 minutes | Inspect histograms and slow traces |
| TRUNCATED rate | Above 5% on a stable dataset | Check `max_tokens`, output length, prompt |
| FILTERED rate | Sudden spike over baseline | Inspect question categories and safety policy |
| Tool handoff loop | Model calls per request spike | Check tool outputs and agent loop limits |
| Missing finish metadata | Anomaly after SDK/provider upgrade | Check response mapping and streaming |

These thresholds are **numbers for discussion**, not out-of-the-box SLOs. Calibrate them against real traffic and business requirements. A high `FILTERED` alert does not mean the provider is broken or that safeguards should be disabled.

### 14.1. Avoiding False Alerts on Low Traffic

When only a few calls occur, a single exception can push the error rate to 50%. Good alerts typically use:

- A minimum sample count in the window.
- Error rate paired with absolute error count.
- Controlled provider/model groupings.
- P95 latency backed by histograms and sufficient samples.
- Sustained duration over time rather than triggering on a single data point.

For offline evaluation suites, add **job completion/error** alerts and track suite runtime; an online histogram alone cannot tell you whether a batch finished all expected cases.

## 15. Security and Limitations of Observation Data

Spring AI **does not emit prompt/completion content by default** because they may contain private data. Related documented flags:

~~~properties
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.observations.include-error-logging=false

spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
~~~

Before enabling them for debugging, evaluate data policies, access controls, redaction, retention periods, and environment scope. **Exception messages** can inadvertently contain request fragments, endpoints, or sensitive data; never write raw messages into low-cardinality labels.

Principles:

1. Metric labels should hold only small bounded sets like provider, model family, workflow role, or finish category.
2. Traces may contain response IDs and raw finish reasons in a controlled manner; never place RAG documents or PII directly into attributes.
3. For provider errors, capture the exception class and trace ID; store stack traces/full errors only where appropriate policies exist.
4. Do not assume `gen_ai.response.finish_reasons` is present across every provider/stream; record missing metadata explicitly.
5. If traces are sampled, do not use them as the sole denominator for production-wide error rates.

## 16. Common Pitfalls and How to Investigate

| Symptom | Common Misconception | How to Investigate |
| --- | --- | --- |
| `gen_ai.client.operation` has duration but no `finish_reasons` | Assuming the model never ran | Check provider metadata, `ChatResponse`, and exporter |
| P95 does not show up | Using `sum/count` or forgetting to enable histograms | Check `_bucket` series and registry |
| Timer count rises even when users get no answer | Assuming count only tracks successes | Check `error` label, timeouts, and cancellations |
| High `TRUNCATED` count | Treating it as an HTTP error | Check output limit and prompt/context length |
| `TOOL_CALL` increases | Assuming the model refused to answer | Inspect the tool loop and subsequent model calls |
| `FILTERED` yet `error=none` | Thinking the data contradicts itself | Finish reason and exceptions measure two different things |
| Exception occurred with no finish reason | Backfilling `UNSPECIFIED` | Record `MODEL_CALL_ERROR` since no valid generation exists |
| ChatModel is fast yet request is slow | Optimizing only the model | Inspect RAG, tools, parser, and the full trace |
| Stream responds early yet operation is long | Confusing TTFT with full-stream duration | Measure first chunk and stream-end separately |
| Error rate rises after switching providers | Mixing model errors and quality failures | Check quota, credentials, network, and input validity |
| RAG pass rate drops while model calls succeed | Blaming a broken provider | Inspect source quality, generation, and judge |
| JSON parsing fails after `COMPLETED` | Blaming a provider error | Separate postprocessing/parser from the model call |

### 16.1. Debugging Workflow for a Specific Case

1. Grab the **trace ID/case ID** from the application layer without using PII as a metric label.
2. Determine how many times `ChatModel` was called, including answer, tool loops, and judge.
3. Inspect each model call's duration, active time, retries, and HTTP spans if available.
4. If a response was received, read `getFinishReason()` and category for each generation.
5. If an exception occurred, record its source; never fabricate a fake finish reason.
6. If output was `TRUNCATED`, check output limits, token usage, and RAG payload size.
7. If `TOOL_CALL`, inspect tool results and the follow-up model call.
8. If `FILTERED`, review safety policy and whether refusal was expected.
9. Cross-check quality against expert labels, `RelevancyEvaluator`, and fact checking.
10. Save reproduction details: dataset, prompt/model versions, provider, pipeline, and config limits.

## 17. Hands-On Exercises

### Exercise 1. Reading Duration

Enable Actuator and Prometheus on a Spring AI application. Execute at least 20 `ChatModel.call(...)` turns. Identify `gen_ai_client_operation_seconds_count`, `_sum`, and `_max`; compute mean latency by provider. Explain why the mean is not P95.

### Exercise 2. Building P95

Enable histograms for `gen_ai.client.operation`; verify `gen_ai_client_operation_seconds_bucket` appears. Run a `histogram_quantile` query to obtain P95 by provider. Explain empty charts or low-sample behavior.

### Exercise 3. Inspecting Finish Reasons

Use `ChatClient.call().chatResponse()` to read raw finish reasons and categories. Trigger `COMPLETED`, `TRUNCATED`, or `TOOL_CALL` cases if supported by the provider. Do not force a provider to return a token or finish reason it does not support.

### Exercise 4. Testing the Classifier

Write and run unit tests for `ChatOutcomeClassifier` covering `COMPLETED`, `TRUNCATED`, `TOOL_CALL`, `FILTERED`, `UNSPECIFIED`, empty response, and exceptions. Verify error priority and ensure `TOOL_CALL` is not turned into an error.

### Exercise 5. Streaming and Cancellation

Measure first-chunk latency, full-stream duration, and `doFinally` signals for `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`. Test mid-stream client cancellation; explain why final status cannot be inferred from the last chunk's metadata alone.

### Exercise 6. Linking to RAG Evaluation

On the same 30 cases with a fixed judge, reduce the answer model's output token limit. Track the `TRUNCATED` rate, latency, tokens, relevance pass rate, and answer incompleteness. Separate cost impact from quality impact.

### Exercise 7. Incident Triage Table

Given three scenarios: (a) timeout before receiving a response, (b) `FILTERED` response with HTTP success, (c) `COMPLETED` response with a JSON parser error. Assign separate values for model call status, finish category, parser error, and business outcome.

## 18. Summary

Properly tracking `ChatModel` in Spring AI requires separating **duration**, **finish reason**, and **exceptions**:

- `gen_ai.client.operation` together with `count/sum/max` timers, active operation gauges, and histograms measures latency and throughput by provider/model.
- `ChatGenerationMetadata.getFinishReason()` preserves the provider's raw reason; starting in Spring AI 2.1.x, `getFinishReasonCategory()` maps it consistently into `COMPLETED`, `TRUNCATED`, `TOOL_CALL`, `FILTERED`, `OTHER`, or `UNSPECIFIED`.
- Timeouts, rate limits, auth failures, network issues, and SDK errors are **technical errors**; they can occur before any finish reason exists. Parser failures and content quality belong to separate layers.

**A model call with no exception does not guarantee a correct answer; a `TRUNCATED` result is not necessarily an HTTP error; `TOOL_CALL` is not a failure.** Only by correlating per-turn status with relevance/fact-checking results, RAG context details, traces, and token/cost metrics can an application tell whether regressions come from the model/provider, configuration, retrieval, tools, or the evaluator itself.

## References

- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `gen_ai.client.operation`, duration, high-cardinality `gen_ai.response.finish_reasons` attributes, error logging, and traces.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatResponse`, `ChatGenerationMetadata.getFinishReason()`, `getFinishReasonCategory()`, `ContentFilteredException`, and streaming.
- [Spring AI Release 2.1.0 GA (20/11/2026)](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): changes regarding finish reason categories across providers.
- [Spring AI 2.1-SNAPSHOT — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): Prometheus timers/long-task timers, `error` label, token usage, histograms, and PromQL examples.
- [Spring AI Reference — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `ChatResponseMetadata`, `Usage`, and token/provider details.
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Actuator, Micrometer, tracing, sampling, and exporters.
