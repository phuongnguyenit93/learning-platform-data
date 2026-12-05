# Model Observability: Observing ChatModel Operations by Provider

## 1. Context and Objectives

A Spring AI application may use OpenAI to generate answers, Anthropic as a reference model, Ollama for local testing, or another provider to run specialized tasks. When users report that the application is slow, costs are rising, or quality has degraded, you need to know **which ChatModel calls are slow or failing, which provider they are routed to, and how many resources they consume**.

Spring AI relies on Micrometer Observation to track AI operations. At the chat model layer, implementations that support instrumentation create an observation named `gen_ai.client.operation` when executing `ChatModel.call(...)` or `ChatModel.stream(...)`. Observations can produce **metrics** to aggregate duration, throughput, and tokens, and **traces** to inspect the sequence of steps in a request.

This lesson is part of the **Model Observability** chapter in the `SPRING_AI_EVALUATION_OBSERVABILITY` module, where measuring metrics, traces, cost, and latency is combined with datasets, relevance evaluation, fact checking, and RAG/tool-calling testing. The goal is not only to look at provider charts, but also to **use observations to trace changes across prompt, model, and pipeline versions**.

After completing this lesson, you will be able to:

1. Distinguish observations across the `ChatClient`, `ChatModel`, advisor, tool, and HTTP layers.
2. Understand provider/model, operation, latency, error, and token usage attributes.
3. Enable Micrometer/Actuator/Prometheus/tracing in Spring Boot and execute an instrumented `ChatModel` call.
4. Compare behavior across multiple providers without mistaking missing metadata for zero.
5. Read PromQL queries and traces to analyze latency and cost root causes.
6. Combine observability with RAG quality evaluation while keeping content data safe.

## 2. Where Does the ChatModel Layer Sit in the Processing Flow?

`ChatClient` is a convenient API for building prompts and orchestrating advisors; `ChatModel` is the lower-level API for interacting with the provider's model. A request can be observed at multiple layers:

~~~mermaid
flowchart TD
    U["User request or an evaluation case"] --> C["ChatClient: spring.ai.chat.client"]
    C --> AD["Advisor / RAG / tool"]
    AD --> CM["ChatModel: gen_ai.client.operation"]
    CM --> SDK["Provider SDK / transport"]
    SDK --> P["AI provider / inference server"]
    C --> OBS["ObservationRegistry"]
    AD --> OBS
    CM --> OBS
    OBS --> MET["MeterRegistry: metrics"]
    OBS --> TR["Tracer: spans and trace"]
    MET --> PROM["Prometheus / dashboard"]
    TR --> BACK["OTLP / trace backend"]
~~~

The diagram illustrates a **typical flow**; not every component is guaranteed to be present in every case. Calling `ChatModel.call(...)` directly will not produce a `ChatClient` span. With tool calling, the model may be invoked across multiple turns; with RAG, the vector store and advisors also emit observations. Some SDKs/providers do not emit HTTP spans at the same location.

| Layer | Common Observation | What Is Measured |
| --- | --- | --- |
| `ChatClient` | `spring.ai.chat.client` | Client call latency, including related processing steps |
| `ChatModel` | `gen_ai.client.operation` | Model execution latency by provider/model, request, and response metadata |
| Advisor | `spring.ai.advisor` | Duration and configuration of advisors such as retrieval or memory |
| Tool calling | `spring.ai.tool` | Processing time and status of tool operations |
| Vector store | `db.vector.client.operation` | Query/add/delete operations against the vector store |
| HTTP/SDK | E.g. `okhttp.requests` when supported by the provider | HTTP communication status, network, or requests to a gateway |

**Do not sum all durations in a trace** to get the total response time: spans are typically nested, so summing them double-counts time. If you want to compare the speed of **a model call**, use the duration of `gen_ai.client.operation`; if you want to measure the response time **perceived by the user**, measure at the request/client layer wrapping the entire pipeline.

### 2.1. Two Different Meanings of gen_ai.system

In Spring AI 2.1.0, on `spring.ai.chat.client`, the `gen_ai.system` key has the value `spring_ai`: this represents the **client framework**.

On `gen_ai.client.operation`, `gen_ai.system` carries the **provider name determined by the implementation**. Therefore, when viewing latency "by provider," select the `ChatModel` metric/span rather than grouping by `gen_ai.system=spring_ai` from the `ChatClient` layer and concluding that all models belong to the same provider.

## 3. Contents of a ChatModel Observation

According to the Spring AI 2.1.0 observability documentation, the `gen_ai.client.operation` observation is recorded when calling `ChatModel.call(...)` or `stream(...)` and measures the time until the operation completes.

~~~text
ChatModel.call(prompt)
    |
    +-- Observation: gen_ai.client.operation
         gen_ai.operation.name = chat
         gen_ai.system = <provider>
         gen_ai.request.model = <requested-model>
         |
         +-- Provider execution
         |    gen_ai.response.model = <reported-model>
         |    gen_ai.response.id = <if available>
         |    gen_ai.usage.*_tokens = <if available>
         |
         +-- Duration + error / trace context
~~~

This is an **attribute diagram**, not a verbatim generated log. Whether an attribute actually appears depends on the model implementation, provider API, and telemetry export path.

### 3.1. Low-Cardinality Keys: Used for Metrics and Traces

| Observation Key | Meaning | Usage |
| --- | --- | --- |
| `gen_ai.operation.name` | Operation type; for chat models this is typically `chat` | Filter chat separately from embedding/image |
| `gen_ai.system` | Provider reported by the model instrumentation | Compare operations/latency/tokens across providers |
| `gen_ai.request.model` | Requested model | Analyze by model configuration |
| `gen_ai.response.model` | Model reported in the response | Identify aliases, gateways, or the actual model used |

The model names in the request and response **can differ** when using aliases or routing. Some providers do not report complete metadata; do not fill in missing values by guessing.

Low-cardinality keys can become **metric labels**. Therefore, avoid putting request IDs, order IDs, emails, user IDs, or raw prompts into them: overly diverse values cause time-series explosion in Prometheus and may leak sensitive information.

### 3.2. High-Cardinality Keys: Detailed Information in Traces

The following attributes are listed in the Spring AI Reference for `ChatModel`:

| Group | Example Attributes |
| --- | --- |
| Model parameters | `gen_ai.request.temperature`, `gen_ai.request.top_p`, `gen_ai.request.max_tokens`, `gen_ai.request.top_k` |
| Stream | `gen_ai.request.stream`, when present |
| Result | `gen_ai.response.id`, `gen_ai.response.finish_reasons` |
| Tokens | `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.total_tokens` |
| Provider cache | `gen_ai.usage.cache_read.input_tokens`, `gen_ai.usage.cache_creation.input_tokens` |
| Tool definitions | `spring.ai.model.request.tool.names` |

Not every provider supports all parameters or metadata. `top_k` may not exist for a given model; cache tokens may not be returned for every request; an error response may contain no usage.

In Micrometer, high-cardinality attributes are primarily used in **traces**, not added as timer labels by default. If you want to aggregate token counts in Prometheus, use the **dedicated token usage metric** instead of expecting `gen_ai.usage.input_tokens` to be a timer label.

### 3.3. What Do Duration and Errors Tell Us?

- Operation duration indicates **how long the model call layer took**, not the entire RAG retrieval time.
- If a model call throws an exception, the observation may attach an error/exception according to Micrometer instrumentation.
- A successful HTTP response can still **hallucinate** or fail relevance criteria.
- `RelevancyEvaluator.isPass() == false` is a content evaluation outcome, **not equivalent** to a provider call failure.

You need two independent sets of metrics: **operational health** and **answer quality**.

## 4. Provider-Specific Observation: Commonalities and Differences

The provider is the value attached to `gen_ai.system` on an instrumented `ChatModel`. However, sharing the same observation convention does not guarantee that every provider exposes the same usage fields, HTTP spans, or streaming behavior.

| Provider | What to Observe | What to Verify |
| --- | --- | --- |
| **OpenAI** | Model operation, duration, request/response model, reported usage | HTTP-layer `okhttp.requests`, async stream, token cache, HTTP errors |
| **Anthropic** | Model operation, token/response metadata when available | How the provider counts cache tokens and custom async client usage |
| **Ollama** | Local model calls, request model, and latency | Cold start, model loading, usage availability, local server configuration |
| **Azure OpenAI** | Model operation of the corresponding implementation | Deployment alias, response model, region, quota, endpoint |
| **Custom/other provider** | Depends on the integration level of the `ChatModel` class | Whether `ObservationRegistry`, conventions, handlers, and tracing are wired |

This is a **checklist**, not a guarantee that every SDK/provider version supports every attribute. When implementing, check your Spring AI version, starter, and the actual metadata returned by the model you are using.

### 4.1. HTTP Spans May Differ by Provider

The Spring AI 2.1.0 documentation notes that OpenAI and Anthropic also have HTTP-layer observations `okhttp.requests`. For synchronous calls, you may see an HTTP span nested under `gen_ai.client.operation`; specifically, **OpenAI streaming** has parent-child relationship limitations because the async path switches threads. Certain ways of configuring the Anthropic async client also have exceptions.

Therefore:

- **Having a model span without an HTTP child span** does not necessarily prove the request was never sent.
- HTTP status, retries, and trace context need to be verified against the configured SDK/provider.
- Do not mix HTTP attempt duration with operation duration when they are nested.
- For custom providers or providers not using OkHttp, HTTP span names and availability may differ completely.

### 4.2. Provider Metadata Is Not Necessarily Equivalent

Two providers may differ in how they count input/output tokens, cached tokens, thinking tokens, stream completion, and response model names. Failed calls or canceled streams may have no usage at all.

Thus, when comparing "token cost between provider A and B," explicitly record which data was **reported** and which was **missing**. Do not turn "missing usage" into 0 and conclude that a model is cheaper.

## 5. Enabling Micrometer Observation in a Spring Boot Application

In a Spring Boot application, Spring AI integrates with `ObservationRegistry`, Micrometer, and Actuator. To view metrics or traces, the application needs the right starters and exporters.

Example Gradle dependencies for **Spring Boot 4.x / Spring AI 2.1.x**:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    // If you want to export traces with OpenTelemetry/OTLP on Boot 4.x.
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

The snippet above **assumes** the project already uses a BOM managing compatible versions. If running Spring Boot 3.x or another version, use the tracing/OTLP dependencies corresponding to that version; do not blindly apply Boot 4 configuration.

Example `application.yml`:

~~~yaml
spring:
  application:
    name: spring-ai-evaluation-observability
  ai:
    model:
      chat: openai
    openai:
      chat:
        options:
          model: example-model-id

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
~~~

Here `example-model-id` is a **placeholder that must be replaced with a valid model**. The API key is provided securely via the `SPRING_AI_OPENAI_API_KEY` environment variable or appropriate secret management—never put real keys into examples or repositories. A sampling probability of `1.0` is only convenient for **learning/testing environments**; production typically requires lower sampling or a traffic-appropriate strategy.

The configuration above does not automatically create a Prometheus server, Grafana, or a trace backend. On Boot 4.x, refer to the `management.opentelemetry.tracing.export.otlp.*` configuration group in the official documentation to connect the OTLP exporter to your trace receiver.

### 5.1. Three Conditions to See Telemetry

1. **Instrumentation actually runs:** call a `ChatModel` from a provider with observation support integrated. Uninstrumented mocks/stubs may not emit model spans.
2. **Registry/exporter:** metrics require a meter registry; tracing requires a tracer/bridge and a destination.
3. **Accessible endpoint or backend:** Prometheus needs to scrape the application, and the trace collector must receive data.

Simply adding `spring-boot-starter-actuator` does not guarantee external dashboards have data. In particular, for a `ChatModel` constructed manually outside Spring Boot auto-configuration, verify that `ObservationRegistry` has been passed to the builder or wired properly.

### 5.2. Notes When Enabling Actuator

Do not expose all actuator endpoints publicly. `/actuator/prometheus` can reveal internal technology stack details, model names, and providers; restrict access to authorized monitoring systems only. Manage provider keys through environment variables or a secret manager; never hardcode them in lesson files, logs, or sample code.

## 6. Java Example: Calling ChatModel and Inspecting Usage

When you want to observe the lifecycle of a model operation clearly, you can inject `ChatModel` and call it directly:

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.stereotype.Service;

@Service
public class ObservedChatService {

    private final ChatModel chatModel;

    public ObservedChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        ChatResponse response = chatModel.call(new Prompt(question));

        if (response == null
                || response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new IllegalStateException("ChatModel returned no response");
        }

        if (response.getMetadata() != null) {
            Usage usage = response.getMetadata().getUsage();
            if (usage != null) {
                Integer input = usage.getPromptTokens();
                Integer output = usage.getCompletionTokens();
                Integer total = usage.getTotalTokens();

                // Can be used for application-level cost reporting.
                // DO NOT re-increment token counters already recorded by Spring AI.
                inspectUsage(input, output, total);
            }
        }

        return response.getResult().getOutput().getText();
    }

    private void inspectUsage(
            Integer input, Integer output, Integer total) {
        // Placeholder illustrating safe metadata handling.
    }
}
~~~

Spring AI provides `ChatResponseMetadata.getUsage()` and the getters `getPromptTokens()`, `getCompletionTokens()`, and `getTotalTokens()`. If the provider does not return usage data, do not interpret missing values as "0 tokens."

When the model bean is instrumented, calling `chatModel.call(...)` is what creates `gen_ai.client.operation`. The `inspectUsage(...)` method does not perform automatic measurement: Spring AI already has a dedicated token usage metric for providers that report usage. Incrementing again in the same registry can cause metrics to be **double-counted**.

### 6.1. When Using ChatClient Instead of ChatModel Directly

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.stereotype.Service;

@Service
public class ObservedChatClientService {

    private final ChatClient client;

    public ObservedChatClientService(ChatClient.Builder builder) {
        this.client = builder.build();
    }

    public String answer(String question) {
        ChatResponse response = client.prompt()
                .user(question)
                .call()
                .chatResponse();

        if (response == null || response.getResult() == null) {
            throw new IllegalStateException("No ChatResponse returned");
        }
        return response.getResult().getOutput().getText();
    }
}
~~~

With proper configuration, this call produces both a **ChatClient observation** and a **ChatModel observation**. Adding advisors, tools, and a vector store can emit additional spans. Because spans are nested, use the right layer for measuring latency and avoid double-counting.

### 6.2. Multiple Providers in the Same Application

If there are multiple `ChatModel` beans, clearly distinguish their roles:

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AnswerAndJudgeModels {

    private final ChatModel answerModel;
    private final ChatModel judgeModel;

    public AnswerAndJudgeModels(
            @Qualifier("answerChatModel") ChatModel answerModel,
            @Qualifier("judgeChatModel") ChatModel judgeModel) {

        this.answerModel = answerModel;
        this.judgeModel = judgeModel;
    }
}
~~~

The example **assumes the beans are declared** elsewhere. `gen_ai.system` only distinguishes the provider and does not automatically indicate whether a call plays the **answer** or **judge** role. If both call the same provider, correlate them via a workflow span or an application-layer metadata dimension.

## 7. Creating a Business Observation Around an Evaluator

Spring AI already instruments `ChatModel`, but it does not automatically know which calls belong to **relevance evaluation** of a dataset. You can create a custom business-layer observation:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public final class ObservedRelevanceService {

    private final RelevancyEvaluator evaluator;
    private final ObservationRegistry registry;

    public ObservedRelevanceService(
            RelevancyEvaluator evaluator,
            ObservationRegistry registry) {
        this.evaluator = evaluator;
        this.registry = registry;
    }

    public EvaluationResponse evaluate(EvaluationRequest request) {
        return Observation
                .createNotStarted("quality.evaluation", registry)
                .lowCardinalityKeyValue("evaluation.kind", "relevancy")
                .observe(() -> evaluator.evaluate(request));
    }
}
~~~

`quality.evaluation` is an **application-defined observation name**, not a built-in Spring AI name. Depending on trace context, the judge's model span can appear underneath this observation, helping distinguish scoring calls from answer-generation calls.

Do not attach `caseId`, user ID, or prompts as **low-cardinality labels**, as this easily causes series explosion and data leakage. `evaluation.kind=relevancy` has few values and is much more appropriate. If you need to tag the dataset version, use a controlled set of values rather than creating a separate label for every case.

**Note:** this code does not automatically create a `relevance_pass_rate` metric; the application must still collect `EvaluationResponse.isPass()` outcomes and judge failure states through dedicated quality measurements.

## 8. Checking Metrics and Traces with Actuator

Once the application is running and has made at least one model call, verify:

~~~bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/gen_ai.client.operation
curl -s http://localhost:8080/actuator/prometheus
~~~

These are **commands to run yourself**, not executed output. On Windows, you can use `curl.exe` or `Invoke-RestMethod`. The endpoints are only reachable when Actuator and the registry are configured and appropriate access permissions are in place.

### 8.1. Prometheus Series Related to ChatModel

According to the Spring AI Reference 2.1.0:

| Series Name / Type | Meaning |
| --- | --- |
| `gen_ai_client_operation_seconds_count` | Number of completed model operations |
| `gen_ai_client_operation_seconds_sum` | Total duration of model calls (seconds) |
| `gen_ai_client_operation_seconds_max` | Maximum duration recorded in the observation window |
| `gen_ai_client_token_usage_total` | Token counter by input/output/total type |
| `gen_ai_client_operation_active_*` | In-flight operations; suffixes vary by registry/version |

`gen_ai.client.operation` is the **base observation/meter name**; Prometheus converts dots to underscores and appends suffixes. For long task timers, documentation across versions differs in how `active` series names are presented; it is best to inspect the actual `/actuator/prometheus` output before writing queries.

### 8.2. Metric Labels

When exported to Prometheus, label names may look like:

~~~text
gen_ai_operation_name
gen_ai_system
gen_ai_request_model
gen_ai_response_model
gen_ai_token_type
error
~~~

The `error` label and name normalization depend on the convention/registry; verify against actual output. Illustrative example:

~~~text
gen_ai_client_operation_seconds_count{
  gen_ai_operation_name="chat",
  gen_ai_system="openai",
  gen_ai_request_model="example-model-id",
  gen_ai_response_model="example-model-id",
  error="none"
} 12
~~~

**Not measured data:** the number `12` and the model name only illustrate how to read the format. In particular, the number of model calls often differs from the number of user requests because tool calling, retries, RAG orchestration, and judges generate additional calls.

## 9. PromQL: Comparing Models by Provider

Below are sample Prometheus queries once you have confirmed the series and label names as documented in Spring AI 2.1.x.

**ChatModel calls per second by provider:**

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

**Average latency (seconds) by provider:**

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

**Input/output tokens per second by model:**

~~~promql
sum by (gen_ai_system, gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="chat",
    gen_ai_token_type!="total"
  }[5m])
)
~~~

**Model call exception rate** when the timer has an `error` label:

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat",
    error!="none"
  }[5m])
)
/
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

These queries are only valid if your data actually contains those labels. `error!="none"` does not measure incorrect content; it only groups operations tagged with an error at the model layer. A hallucinated response can still have `error="none"`.

### 9.1. Do Not Sum input + output + total

The `gen_ai_client_token_usage_total` metric may contain `gen_ai_token_type=input`, `output`, and `total`. Because `total` is typically already the sum of input and output, **do not add all three together**. Choose one of two approaches:

- Sum `input` and `output`.
- Use only `total`, if the provider reports it completely and defines the total consistently.

If a provider does not report usage, the counter does not increment for that call; this does not prove the call used zero tokens. In dashboards, include a flag or report for **missing usage** to avoid misleading comparisons.

### 9.2. P95 Requires a Histogram

`seconds_sum / seconds_count` only gives the **average**, not P95. Spring Boot does not always enable histogram buckets by default for timers. The Spring AI 2.1-SNAPSHOT metrics documentation recommends configuring:

~~~properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
~~~

When the exporter actually emits the `gen_ai_client_operation_seconds_bucket` series, query:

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

If `_bucket` is absent, the P95 query above will not work; check the registry, histogram configuration, and actual naming before deploying dashboards. For low-traffic providers, short-window P95 can fluctuate heavily due to small sample sizes.

## 10. Analyzing Traces to Pinpoint Latency

Metrics answer "which provider is slow?", while traces help answer "**which step in this specific request** was slow?".

Simulated trace example:

~~~text
POST /api/ask                                  1.85 s
  spring.ai.chat.client                        1.71 s
    spring.ai.advisor: retrieval               0.32 s
      db.vector.client.operation               0.25 s
    gen_ai.client.operation (chat/openai)      1.24 s
      okhttp.requests                          1.17 s
    spring.ai.tool (if any)                    0.07 s
~~~

Do not treat these sample numbers as an actually executed trace; parent-child relationships depend on the real flow, a tool may run before another model turn, and HTTP spans are not always nested during streaming.

To analyze a model span:

1. Check `gen_ai.system` and the request/response model.
2. Check duration and exception; compare against end-to-end latency.
3. Check input/output/total usage if present.
4. Inspect tool calls, advisors, and the vector store in the same trace.
5. Inspect HTTP-layer spans when supported by the SDK/provider.
6. Cross-check prompt/model configuration and context size for the slow case.

If **ChatClient is slow while the model is fast**, check retrieval or tools. If **the model is slow and input tokens increased**, check RAG context, chat memory, and tool schemas. If **provider HTTP errors or retries occur**, inspect quota, network, and backoff. Do not conclude root causes from a single average alone.

### 10.1. Streaming and Time to First Token

Operation latency for `stream(...)` can reflect the time to stream completion, which is not the same as **time to first token (TTFT)**. To measure TTFT, instrument the subscription timestamp, first chunk, and final chunk at the application layer.

Spring AI 2.1.0 also notes an HTTP span limitation for **OpenAI streaming** due to thread switching. A missing HTTP/model parent-child link is not enough to prove a network issue or that the provider was never called.

## 11. Token Usage, Cost, and Comparison Caveats

Spring AI describes `ChatResponseMetadata.getUsage()` with:

~~~java
Integer promptTokens = usage.getPromptTokens();
Integer completionTokens = usage.getCompletionTokens();
Integer totalTokens = usage.getTotalTokens();
~~~

This is the usage **reported** by the provider, not the character length or word count of the prompt.

Simple cost estimation formula for token-billed models:

~~~text
estimated_cost =
    input_tokens  / 1_000_000 * input_price_per_million
  + output_tokens / 1_000_000 * output_price_per_million
~~~

This formula is only an **illustrative framework**, not any provider's pricing table. Providers may charge differently for cached input, reasoning tokens, request types, regions, model versions, gateways, or service tiers.

When comparing costs across providers, record:

| Data | Why It Is Needed |
| --- | --- |
| Provider, request model, and response model | Aliases or routers may be in use |
| Input/output/total usage | Identifies reported resource consumption |
| Cache read/write usage | May be priced differently from standard input |
| Pricing at the time of measurement | Pricing tables change over time |
| Retry count and model call count | A single user request can trigger multiple calls |
| Missing usage | Avoids treating missing data as zero cost |
| Answer/judge role | Separates product cost from evaluation cost |

### 11.1. One User Request Can Trigger Multiple Model Operations

~~~text
A RAG request requiring retrieval and scoring:
  - One embedding generation call for the query
  - One vector store lookup
  - One ChatModel call to generate the answer
  - Possibly tool calling and a second ChatModel call
  - One ChatModel call for RelevancyEvaluator
  - Possibly another ChatModel call for FactCheckingEvaluator
~~~

This is an illustrative scenario, not a default pipeline for every application. Therefore, **the number of model operations differs from the number of user requests**. The same provider may serve both the answer and the judge; the provider label alone does not distinguish roles.

## 12. Connecting Observability to RAG Quality and Evaluation

When changing prompts, models, or providers, to conclude that "quality improved at an acceptable cost," measure separately:

- **Quality:** Relevancy pass rate, groundedness, fact checking, expert labels.
- **Operations:** model call error rate, duration, token usage, retries.
- **Pipeline:** retrieval latency, source coverage, tool-call latency, and end-to-end latency.
- **Cost:** tokens and pricing by version; separate answer/embedding/judge.
- **Reproducibility:** dataset version, answer prompt version, judge prompt version, model/provider, and retriever config.

A simulated results table:

| Metric | Pipeline A | Pipeline B |
| --- | ---: | ---: |
| Relevance pass out of 100 cases | 82 | 87 |
| Mean model-call latency | 0.72 s | 0.58 s |
| Average model calls per case | 1.0 | 1.6 |
| Average input tokens per case | 1,100 | 1,900 |
| Average output tokens per case | 130 | 230 |
| Technical errors at model layer | 0.5% | 2.0% |

Data is for illustration only. B has a higher pass rate and lower mean latency **per call**, but **more calls, tokens, and errors**. You cannot infer lower end-to-end latency or lower total cost from per-call mean model latency alone.

To compare **answer models/providers**, keep the judge model/rubric and dataset fixed. If you change the judge at the same time, a shift in pass rate might simply mean **the yardstick changed**.

### 12.1. How to Investigate When Latency Increases After a Model Change

1. Confirm the dataset and number of cases remained unchanged.
2. Check `gen_ai.system`, `request.model`, and `response.model` for each call.
3. Compare model calls per request to see if extra tool calls or retries occurred.
4. Compare the duration distribution, not just the mean.
5. Compare input/output tokens and cache usage.
6. Use traces to see whether retrieval, generation, tools, or HTTP/network slowed down.
7. Cross-check quality labels so optimizing latency does not degrade accuracy.
8. Record the exact changes made to prompts, pipelines, models, and providers.

## 13. Sampling, Cardinality, and Data Protection

### 13.1. Trace Sampling

Spring Boot documentation notes that tracing uses sampling to limit overhead; setting probability `1.0` for demos makes all traces visible, while production requires configuring it based on load and data policies. Aggregated metrics and sampled traces can differ in coverage; do not use a few traces as the denominator to infer system-wide error rates.

### 13.2. Cardinality

Metric labels should use bounded sets of values such as:

~~~text
gen_ai_system = openai | anthropic | ollama
gen_ai_operation_name = chat
evaluation_kind = relevance | fact_checking
model_version = a controlled set of versions
~~~

Strictly avoid low-cardinality tags containing raw prompts, responses, unique request IDs, phone numbers, emails, or order IDs. They cause series explosion and can leak data.

### 13.3. Logging Prompts and Completions

Spring AI 2.1.0 **does not log chat prompt/completion content by default**. Documented flags include:

~~~properties
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.observations.include-error-logging=false

spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
~~~

Only enable content logging in approved environments with redaction and access/retention policies. Having a trace ID does not make prompt data safe to export freely.

## 14. Common Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `gen_ai.client.operation` not visible | Real model not called, mock model, or no instrumentation | Check `ChatModel` bean, starter, registry, and a real call |
| Model metrics exist but no traces | Missing tracer/exporter/backend or sampling | Check OTLP, sampling, and exporter logs |
| `spring.ai.chat.client` exists but no model span | Flow did not call the model, or custom uninstrumented model | Inspect code path and provider |
| Missing token counter | Provider does not report usage or different mapping | Inspect `ChatResponseMetadata.getUsage()` |
| `request.model` differs from `response.model` | Alias, deployment, or routing | Compare model config and provider response |
| Local provider very slow on first call | Cold start / model loading | Compare first call vs. warmed-up calls |
| Model span exists without HTTP child | Different SDK or streaming limitation | Check provider docs and context propagation |
| P95 query returns no results | No histogram buckets | Enable histogram and check for `_bucket` |
| Call count exceeds user requests | Tools, judge, retries, fan-out | Inspect trace tree and workflow |
| Dashboard cost diverges from invoice | Missing usage, double counting, cache, retries | Audit usage and actual pricing |
| Relevance drops while model error = 0 | API-valid response with incorrect content | Investigate context, prompt, output, and judge |

## 15. Hands-On Exercises

### Exercise 1. Identify Provider Spans

Enable observability with a supported provider. Send one short request and one long request via `ChatModel.call(...)`. Identify `gen_ai.client.operation`, `gen_ai.system`, request/response model, duration, and usage. Note which attributes the provider does not supply.

### Exercise 2. Compare Two Providers

Run the same 20 cases through two providers/models. Record mean/P95 latency, token usage, error rate, and relevance verdicts. Keep the evaluator fixed and inspect the failing cases, not just the overall pass rate.

### Exercise 3. Distinguish ChatClient and ChatModel

Add an advisor that queries a vector store. Read the trace and identify the ChatClient, advisor, vector store, and ChatModel spans. Explain why you cannot sum the durations of all spans to obtain the total request time.

### Exercise 4. Separate Answer Model and Judge Model Costs

Wrap `RelevancyEvaluator.evaluate(...)` with `quality.evaluation`. On the same dataset, analyze call counts and tokens for the answer model versus the judge model. Explain why `gen_ai.system` alone is insufficient to distinguish them when using the same provider.

### Exercise 5. Build a Prometheus Dashboard

Create panels for calls/second by provider, average latency, P95 (when histograms are available), token usage, and error rate. Use the exact series/label names observed from the application; do not guess non-existent label names.

### Exercise 6. Test Security Controls

Verify that prompt/completion logging is disabled by default. Draft an internal policy for temporarily enabling it in a test environment: synthetic data, redaction, access control, retention period, and turning it back off.

## 16. Summary

In Spring AI, `ChatModel.call(...)` or `stream(...)` operations of supported implementations are observed via `gen_ai.client.operation`. Signals such as `gen_ai.system`, requested/reported model names, duration, errors, and token usage (when available) enable behavior analysis by **provider**.

The key is choosing the right measurement layer: `ChatClient` measures the workflow, whereas `ChatModel` measures model provider execution. Not all providers report tokens or HTTP traces identically; streaming has specific limitations, and **observability does not replace quality testing**.

When you correlate traces and metrics with datasets, prompt/model versions, RAG context, and `RelevancyEvaluator` or fact-checking results, you can isolate regressions coming from **retrieval, generation, the model provider, the judge**, or **infrastructure**. Keep measurements transparent, avoid double-counting, and never export sensitive data beyond authorized boundaries.

## References

- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `gen_ai.client.operation`, keys, token usage, and provider/streaming limitations.
- [Spring AI — Chat Response Metadata / Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `ChatResponseMetadata` and `Usage` API.
- [Spring AI — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): model-layer and HTTP-layer observations.
- [Spring AI — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): provider and client instrumentation.
- [Spring AI 2.1-SNAPSHOT — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): Prometheus names, PromQL, token labels, histograms.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, and OTLP.
