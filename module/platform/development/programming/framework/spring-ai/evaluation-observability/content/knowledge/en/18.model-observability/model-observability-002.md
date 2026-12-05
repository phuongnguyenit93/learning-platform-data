# Model Observability: Requested Model vs. Actual Reported Response Model Identity

## 1. The Problem: One Request Can Carry Two Model Identifiers

In a Spring AI application, developers often configure a model name for a chat call, such as `answer-model-prod`. However, the model **reported by the provider or gateway in the response** may carry a different name, such as a specific revision name. If you only store the configured name, dashboards risk attributing latency, tokens, and costs to the wrong model.

Spring AI supports observing **two distinct identifiers** within a single `ChatModel` operation:

- `gen_ai.request.model` — the model name the request was sent to, as recorded by instrumentation.
- `gen_ai.response.model` — the model name that generated the response, **according to information provided by the response side**.

The two values may be equal, different, or one may be missing. A difference **does not by itself prove** that the provider silently switched models; aliases, deployments, API gateways, and metadata reporting mechanisms can all affect naming.

This lesson belongs to the **Model Observability** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. In this module, relevance scoring, fact checking, and RAG/tool-calling testing need to be correlated with metrics, traces, cost, and latency across prompt, model, and pipeline versions. Correctly identifying the model is a foundational prerequisite for making those comparisons meaningful.

**Objectives after this lesson:**

1. Distinguish between the **requested** model and the **response-reported** model, along with the provider's role.
2. Read `gen_ai.request.model` and `gen_ai.response.model` in observations and `ChatResponseMetadata.getModel()` in Java.
3. Explain identical, differing, or missing model-name cases without inferring beyond the evidence.
4. Design tracking for aliases, deployments, gateways, fallbacks, streaming, and retries.
5. Write Java code, metadata verification tests, and Prometheus queries for diagnostics.
6. Link model identity to evaluation results and manage cardinality and data security.

## 2. Where the Two Identifiers Live in Spring AI

Spring AI observes model calls through Micrometer. For supported implementations, calling `ChatModel.call(...)` or `stream(...)` creates a `gen_ai.client.operation` observation.

~~~mermaid
flowchart LR
    A["Application / Evaluation suite"] --> O["ChatOptions / Prompt"]
    O --> M["ChatModel"]
    M --> R["Request to provider/gateway"]
    R --> P["Routed model"]
    P --> S["Provider response"]
    M -.->|request.model| OBS["gen_ai.client.operation"]
    S -.->|response.model| OBS
    S --> META["ChatResponseMetadata"]
    META -.->|getModel()| X["Application check"]
    OBS --> T["Metrics and traces"]
~~~

The diagram reflects the **conceptual data flow**. Spring AI does not directly witness every internal provider decision, so `response.model` is the **reported** identity, not cryptographic attestation of the hardware or model binary executed.

| Attribute | Source | Question Answered | Limitation |
| --- | --- | --- | --- |
| `gen_ai.system` | ChatModel instrumentation | Which provider received the call? | Usually the integrated provider identifier, not necessarily the final backend behind a gateway |
| `gen_ai.request.model` | Call model/options per instrumentation | Which name did the application request? | May be an alias or deployment, not the actual revision |
| `gen_ai.response.model` | Response metadata when available | Which model did the response claim produced the result? | May be missing, normalized, keep the alias, or be written by a gateway |
| `gen_ai.response.id` | Response ID when reported by provider | Which response ID needs tracing? | **Not** the model name |
| `ChatResponseMetadata.getModel()` | `ChatResponse` metadata | In Java, which model name does the response report? | May be `null`/blank and depends on the provider |

According to the Spring AI documentation, the four keys `gen_ai.operation.name`, `gen_ai.system`, `gen_ai.request.model`, and `gen_ai.response.model` are designed as **low-cardinality keys** for the `ChatModel` observation. They can appear in both metrics and traces provided the instrumentation and provider actually supply the values.

**Avoid layer confusion:** `ChatClient` observations have `gen_ai.system=spring_ai` because they measure framework activity. To inspect the provider and model name of a call, look at `gen_ai.client.operation` at the **ChatModel layer**.

## 3. Three Layers of Model Names in a Real System

A system can have **at least three names**:

1. **Logical model/role:** an application-assigned name, such as `answer-primary`, `judge-stable`, or `cheap-classifier`.
2. **Requested model:** the actual value sent in the API request, such as `production-chat-alias` or a deployment name.
3. **Reported model:** `response.model` or `ChatResponseMetadata.getModel()` supplied by the responding side.

Sometimes there is a fourth layer, the **actual backend identity**: the specific model version that the gateway/provider actually executed. This layer can only be verified through authoritative audit information from the gateway/provider; the name reported in the response is supporting evidence, not necessarily conclusive proof.

~~~mermaid
flowchart TD
    L["Role: answer-primary"] --> C["Config: production-chat-alias"]
    C --> Q["Request: model = production-chat-alias"]
    Q --> G["Gateway / deployment router"]
    G --> V["Executing backend model"]
    V --> P["Response: reported model"]
    Q --> O["gen_ai.request.model"]
    P --> R["gen_ai.response.model"]
    G -.->|routing logs if available| A["Audit evidence"]
    V -.->|backend identity| A
~~~

Illustrative example (not real model names or actual records):

~~~text
workflow_role       = answer
configured_alias    = support-prod
requested_model     = support-prod
reported_model      = model-family-revision-B
gateway_route_id    = route-17
backend_deployment  = deployment-west-2
~~~

A dashboard that only stores `configured_alias=support-prod` misses the possibility that the alias's backend configuration changed. Conversely, if the dashboard only stores `reported_model`, operators may not know which alias was originally requested. For accurate analysis, **store both**, along with the routing/config version if available.

### 3.1. Why Same Name Still Does Not Guarantee Same Model

Even when:

~~~text
gen_ai.request.model  = support-prod
gen_ai.response.model = support-prod
~~~

two equal strings only confirm that **the requested name and reported name match**. If `support-prod` is a mutable alias whose target changed, the backend may have been upgraded to a newer revision without either label changing.

Conversely, when the two strings differ, that is a signal **to investigate**, not proof of improper provider behavior.

## 4. ChatOptions: Determining the Requested Model Name

In Spring AI, `ChatOptions.getModel()` represents the model name in portable options. Providers also offer specific options, such as `OpenAiChatOptions`. The model configuration can be set at bean initialization or overridden on a **specific call**.

### 4.1. Default Configuration at Startup

Example `application.yml` for an application using the OpenAI Chat Model:

~~~yaml
spring:
  ai:
    model:
      chat: openai
    openai:
      chat:
        model: example-chat-model
~~~

`example-chat-model` is an **illustrative value** that must be replaced with a real model name supported by your provider account. Property names may change across Spring AI major versions; this example is based on current Spring AI documentation, not a universal configuration for all releases.

If an application uses an older Spring AI version with the `spring.ai.openai.chat.options.model` prefix, check the documentation for the **exact dependency version**. When upgrading, do not mix configuration properties from two different version lines.

### 4.2. Overriding the Model in a Single Call

A Java example passing per-call options to `Prompt`:

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;

public final class ModelSelectionExample {

    private final ChatModel chatModel;

    public ModelSelectionExample(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse ask(String text, String requestedModel) {
        if (requestedModel == null || requestedModel.isBlank()) {
            throw new IllegalArgumentException("Model name must have a value");
        }

        Prompt prompt = new Prompt(
                text,
                OpenAiChatOptions.builder()
                        .model(requestedModel)
                        .build()
        );

        return chatModel.call(prompt);
    }
}
~~~

This snippet assumes `chatModel` is an implementation **compatible with OpenAI ChatOptions**. Do not pass `OpenAiChatOptions` to an arbitrary different provider and treat it as a portable model-selection mechanism.

When calling `ChatModel.call(...)` directly, the Spring AI documentation notes that **runtime options in `Prompt` can completely replace startup options**. Avoid passing partial options while assuming all other startup values remain intact. With `ChatClient`, `defaultOptions(...)` and per-prompt options have their own merge semantics; check the version you are using.

### 4.3. When Should the Requested Model Be Recorded?

There are at least three distinct points in time:

- At **deployment**, the application reads the default model name.
- When **building the request**, code may override the model by case type, user tier, or experiment.
- When the **provider receives the request**, the SDK/gateway may normalize values.

To accurately measure a **specific call**, use `gen_ai.request.model` from the observation or record the **effective options after configuration resolution**. Storing only the default model name from YAML can be wrong whenever runtime overrides are used.

## 5. Reading the Actual Response-Reported Model Name in Java

`ChatResponse` exposes `ChatResponseMetadata`, with the `getModel()` getter.

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.prompt.Prompt;

public final class ResponseModelInspector {

    private final ChatModel chatModel;

    public ResponseModelInspector(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String inspect(String question) {
        ChatResponse response = chatModel.call(new Prompt(question));

        if (response == null) {
            return "NO_RESPONSE";
        }

        ChatResponseMetadata metadata = response.getMetadata();

        if (metadata == null) {
            return "MODEL_METADATA_MISSING";
        }

        String reportedModel = metadata.getModel();

        if (reportedModel == null || reportedModel.isBlank()) {
            return "REPORTED_MODEL_MISSING";
        }

        return reportedModel;
    }
}
~~~

The snippet returns placeholder status strings for readability. In a real system, **do not treat** strings like `NO_RESPONSE` or `REPORTED_MODEL_MISSING` as if they were real model names. Keep the `reportedModel` field as `null`/`Optional.empty()` and store the status separately so charts are not skewed.

If you also need the **response ID** and **usage**:

~~~java
ChatResponse response = chatModel.call(prompt);

if (response != null && response.getMetadata() != null) {
    ChatResponseMetadata meta = response.getMetadata();
    String responseId = meta.getId();
    String reportedModel = meta.getModel();
    var usage = meta.getUsage();

    // responseId is the ID of this response, NOT the model ID.
    // reportedModel is the model name reported by the response side.
    // usage may be missing; handle nullable values.
}
~~~

**Do not confuse `response.getResult().getOutput().getText()` with metadata.** Extracting just the text content (or `ChatClient.call().content()`) does not preserve response model metadata for the caller.

### 5.1. Example: Storing the Requested/Reported Pair as a Record

~~~java
public record ModelIdentity(
        String requestedModel,
        String reportedModel,
        String responseId) {

    public boolean hasRequestedModel() {
        return requestedModel != null && !requestedModel.isBlank();
    }

    public boolean hasReportedModel() {
        return reportedModel != null && !reportedModel.isBlank();
    }

    public boolean differsByName() {
        return hasRequestedModel()
                && hasReportedModel()
                && !requestedModel.equals(reportedModel);
    }
}
~~~

`differsByName()` only compares **strings**. It **does not claim the backend switched models**. If the application needs to normalize model names, use a trusted, versioned mapping; do not arbitrarily strip version suffixes or force lowercase in ways that mask meaningful differences.

Data assembly example:

~~~java
String requestedModel = "support-prod";

ChatResponse response = chatModel.call(
        new Prompt(
                "What is the return window for online orders?",
                OpenAiChatOptions.builder()
                        .model(requestedModel)
                        .build()
        )
);

String reportedModel = response != null
        && response.getMetadata() != null
        ? response.getMetadata().getModel()
        : null;

String responseId = response != null
        && response.getMetadata() != null
        ? response.getMetadata().getId()
        : null;

ModelIdentity identity =
        new ModelIdentity(requestedModel, reportedModel, responseId);

System.out.println("Different by name: "
        + identity.differsByName());
~~~

The code above assumes `ChatModel`, `Prompt`, `ChatResponse`, and `OpenAiChatOptions` are imported. The value `support-prod` is an **illustrative alias**: a real provider may reject it if it is not configured.

## 6. Scenarios Where request.model and response.model Differ

| Scenario | Hypothetical Example | Reasonable Explanation | What Cannot Be Concluded Immediately |
| --- | --- | --- | --- |
| **Provider-resolved alias** | Request `chat-prod`, response `chat-revision-7` | Provider reports the concrete executing revision | Does not prove a contract violation |
| **Gateway/router** | Request `balanced-chat`, response `model-B` | Gateway selects a backend by rule | Rules or weights are unknown without gateway logs |
| **Azure deployment** | Request a deployment name, response a model name | Deployment name can differ from underlying model | Exact revision is unknown if response omits it |
| **Failover/fallback** | Request alias `primary`, response `backup-model` | Traffic may have rerouted or retried to another provider | Cannot confirm fallback from two strings alone |
| **Custom ChatModel adapter** | Request `logical-X`, response `engine-Y` | Adapter maps internal names | Implementation must be inspected |
| **Provider preserves alias** | Request `chat-prod`, response `chat-prod` | Actual backend may still be a different revision | Matching strings do not prove a fixed model binary |
| **Missing metadata** | Request `model-X`, response lacks model | Provider/SDK omitted the field or call failed | Does not mean the provider ran an "empty model" |
| **Runtime model override** | Startup `model-A`, specific case picks `model-B` | Request options override the default model | Startup config should not be treated as per-call truth |

All values in the table are **illustrative**, not actual states of the named providers.

### 6.1. Azure OpenAI: Deployment Name Is Not Identical to Model Name

According to the Spring AI documentation for Azure OpenAI, `deployment-name` is the deployment name, a **distinct concept** from the model name. A deployment is an operator-created configuration, and the underlying backend can be managed separately.

Therefore, in dashboards:

- Record the **requested deployment name** when that is the request configuration value.
- Record the **response-side model name** if metadata provides it.
- If you need to track the actual revision or deployment region, add **authoritative Azure/gateway governance metadata**.
- Avoid putting full endpoint URLs or secret keys into metric labels.

### 6.2. Gateways Can Provide Independent Routing Audits

An organization-controlled gateway can log:

~~~json
{
  "routeId": "route-2026-11-27-01",
  "logicalModel": "balanced-chat",
  "requestedModel": "balanced-chat",
  "resolvedBackend": "model-B-deployment-2",
  "reportedModel": "model-B",
  "reason": "capacity-routing"
}
~~~

This is a **hypothetical gateway log schema**, not output automatically generated by Spring AI. If you control the router, this record helps verify name mapping and distinguish between a provider returning an unexpected label and the router intentionally switching backends.

Do not attach unique route IDs as **low-cardinality metric tags**. Use access-controlled spans/logs to correlate traces by ID; metrics should only use controlled name groups.

### 6.3. A Different Response Model Is Not Necessarily an Error

A change in the reported response model name can be **normal** after upgrading a deployment or switching an alias. Treat it as an error only when the project has an **explicit contract**: for example, an evaluation suite that must pin an exact revision during a regression run.

Even with a strict contract, inspect provider metadata and audit sources before drawing conclusions. A label mismatch may stem from character normalization, SDK version, or deployment naming rather than a change in model capability.

## 7. Distinguishing Mismatch, Missing, and Model Call Errors

One way to classify application state:

| Custom Status | Condition | Action |
| --- | --- | --- |
| `MATCHED_BY_NAME` | Both names present and match exactly | Record; still apply version/routing audit when needed |
| `DIFFERENT_BY_NAME` | Both names present and strings differ | Investigate alias/deployment/gateway |
| `REQUESTED_NAME_MISSING` | Name missing from config/observation | Inspect options and instrumentation |
| `REPORTED_NAME_MISSING` | Response did not report a model | Inspect metadata/provider; do not backfill 0 |
| `BOTH_NAMES_MISSING` | Both are missing | Inspect code path and telemetry |
| `MODEL_CALL_ERROR` | Timeout, rate limit, provider error, exception | Record technical error separately |
| `ROUTING_NOT_VERIFIED` | Backend verification required but audit is missing | Do not claim backend identity is confirmed |

These statuses are **recommended by this lesson**, not a built-in Spring AI enum. `MODEL_CALL_ERROR` can happen even when a request model is present but no response model exists because the provider did not finish.

### 7.1. Java: Deterministically Classifying Two Names

~~~java
public enum ModelNameStatus {
    MATCHED_BY_NAME,
    DIFFERENT_BY_NAME,
    REQUESTED_NAME_MISSING,
    REPORTED_NAME_MISSING,
    BOTH_NAMES_MISSING
}
~~~

~~~java
public final class ModelNameClassifier {

    private ModelNameClassifier() {
    }

    public static ModelNameStatus classify(
            String requested, String reported) {

        boolean reqMissing =
                requested == null || requested.isBlank();
        boolean respMissing =
                reported == null || reported.isBlank();

        if (reqMissing && respMissing) {
            return ModelNameStatus.BOTH_NAMES_MISSING;
        }
        if (reqMissing) {
            return ModelNameStatus.REQUESTED_NAME_MISSING;
        }
        if (respMissing) {
            return ModelNameStatus.REPORTED_NAME_MISSING;
        }
        return requested.equals(reported)
                ? ModelNameStatus.MATCHED_BY_NAME
                : ModelNameStatus.DIFFERENT_BY_NAME;
    }
}
~~~

The classifier intentionally **does not auto-normalize aliases**. When mapping `deployment-name → model`, use an organization-approved mapping table recording the mapping version and effective date.

### 7.2. Unit Test Without a Provider

~~~java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ModelNameClassifierTest {

    @Test
    void matchedNamesAreRecognized() {
        assertThat(ModelNameClassifier.classify(
                "model-A", "model-A"))
                .isEqualTo(ModelNameStatus.MATCHED_BY_NAME);
    }

    @Test
    void differentNamesNeedInvestigation() {
        assertThat(ModelNameClassifier.classify(
                "chat-prod", "model-A-revision-2"))
                .isEqualTo(ModelNameStatus.DIFFERENT_BY_NAME);
    }

    @Test
    void missingMetadataIsNotTreatedAsMismatch() {
        assertThat(ModelNameClassifier.classify(
                "model-A", null))
                .isEqualTo(ModelNameStatus.REPORTED_NAME_MISSING);

        assertThat(ModelNameClassifier.classify(
                null, "model-A"))
                .isEqualTo(ModelNameStatus.REQUESTED_NAME_MISSING);

        assertThat(ModelNameClassifier.classify(
                "", "  "))
                .isEqualTo(ModelNameStatus.BOTH_NAMES_MISSING);
    }
}
~~~

This unit test only verifies **metadata classification**, not the actual model running on the provider or gateway side.

## 8. Metrics: Viewing Request and Response Models in Prometheus

For `ChatModel`, Spring AI uses the `gen_ai.client.operation` observation. When Micrometer exports to Prometheus, metric and label names typically normalize dots to underscores.

**Illustrative** series example:

~~~text
gen_ai_client_operation_seconds_count{
  gen_ai_operation_name="chat",
  gen_ai_system="openai",
  gen_ai_request_model="chat-prod",
  gen_ai_response_model="model-A-revision-2",
  error="none"
} 42
~~~

The value `42`, aliases, and model names are **simulated data**. A different provider or instrumentation version may have missing labels or different names. Inspect real data at `/actuator/prometheus` before writing alerting rules.

### 8.1. Counting Request/Response Model Pairs

~~~promql
sum by (
  gen_ai_system,
  gen_ai_request_model,
  gen_ai_response_model
) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

This chart answers: "For each requested name, which response model names are appearing?" It **does not independently prove backend routing** because the response label still comes from the model implementation/provider metadata.

### 8.2. Finding Differing Name Pairs

**PromQL does not support directly comparing the values of two labels on the same sample.** An expression like `gen_ai_request_model!=gen_ai_response_model` in a PromQL selector does not compare two labels against each other; it compares a label against a **literal string**. Therefore, do not use it to compute a mismatch rate.

The reliable approach is to run `ModelNameClassifier` in the application to classify the two metadata values, then record a **custom metric** `model_identity_checks_total` (counter) with a bounded set of labels such as provider, workflow role, and status:

~~~text
model_identity_checks_total{
  provider="openai",
  workflow_role="answer",
  status="DIFFERENT_BY_NAME"
} 5
~~~

Valid PromQL example for the **ratio of differing name pairs among pairs having both names**, by provider and role:

~~~promql
sum by (provider, workflow_role) (
  rate(model_identity_checks_total{
    status="DIFFERENT_BY_NAME"
  }[5m])
)
/
sum by (provider, workflow_role) (
  rate(model_identity_checks_total{
    status=~"MATCHED_BY_NAME|DIFFERENT_BY_NAME"
  }[5m])
)
~~~

These are **application-designed metrics and labels**, not default metrics created by Spring AI. When no complete pairs appear in the observation window, the denominator is 0 or the series is absent; dashboards should display "insufficient data" rather than arbitrarily showing 0%. The `status` label has a small value set, avoiding cardinality explosion.

### 8.3. Tracking Unreported Response Names

Prometheus exporters may represent absent labels differently. Do not filter `gen_ai_response_model=""` and conclude that all missing-metadata calls were captured, because some implementations use a fallback value or omit the label entirely. For reliable measurement, emit a counter `model_identity_checks_total{status="REPORTED_NAME_MISSING"}` at the metadata-inspection layer.

**Denominator note:** if `ChatResponseMetadata` is absent due to an exception, count `MODEL_CALL_ERROR` separately; do not lump all failures into `REPORTED_NAME_MISSING`.

## 9. Do Not Assign Labels Arbitrarily: Cardinality and Consistency

According to Spring AI, `gen_ai.request.model` and `gen_ai.response.model` are designed to be **low-cardinality**. That assumes model names come from a bounded set, such as a configured list of models or deployments.

However, in an application accepting arbitrary user-supplied model names or dynamically generated aliases, the value set can grow very large. In that case:

- Avoid attaching uncontrolled variables as new metric tags.
- Consider an **allowlist** or model-family bucketing when designing **application-added** metrics.
- Keep full names in **access-controlled traces/logs** if genuinely needed for investigation.
- Never put API keys, full prompts, raw responses, emails, IPs, or order IDs into labels.
- Do not erase all name differences via blind normalization; you may lose revision information.

A versioned mapping table, for example:

~~~text
alias           revision family        valid_from
chat-prod       family-A-revision-1    2026-10-01
chat-prod       family-A-revision-2    2026-11-15
judge-stable    family-B-revision-3    2026-11-01
~~~

is **system-managed example data**, not automatically provided by Spring AI. Effective dates and mapping ownership must be confirmed by the provider/gateway administration team.

## 10. Traces: Inspecting a Specific Request

Metrics show aggregates by model, whereas traces let you inspect the processing history of a request involving multiple calls.

~~~text
POST /api/ask                         traceId=abc...
  spring.ai.chat.client              1.45s
    spring.ai.advisor                0.22s
    gen_ai.client.operation          1.08s
      gen_ai.system: openai
      gen_ai.request.model: chat-prod
      gen_ai.response.model: model-A-revision-2
      gen_ai.response.id: resp-123
  quality.evaluation                 0.43s
    gen_ai.client.operation          0.39s
      gen_ai.system: anthropic
      gen_ai.request.model: judge-stable
      gen_ai.response.model: family-B-revision-3
~~~

This is an **illustrative trace**, not a collected trace. `quality.evaluation` is an application-defined observation. Parent-child relationships depend on actual tracing context, especially with streaming/async.

When analyzing:

1. Identify `request.model` on the **model call corresponding to the answer**, not mistakenly the judge.
2. Read `response.model` on the **same span** to compare accurately per call.
3. Check `gen_ai.response.id`, HTTP traces, and gateway logs if routing needs auditing.
4. Inspect model calls caused by retries/tool calling; a single user request may contain multiple name pairs.
5. Read error, duration, and token usage per turn; do not collapse them into one hypothetical model.

### 10.1. Common Pitfalls When Reading Traces

- **Requested model on ChatClient differs from ChatModel:** runtime options, advisors, or other code may override it; inspect the actual model call.
- **Response model exists without request model:** inspect instrumentation/options and tag sources; do not guess.
- **Model span exists without HTTP child span:** the provider SDK or streaming may not preserve parent-child linkage.
- **No response model on failed calls:** an error may occur before the provider generates metadata.
- **Model name matches while tokens/latency change:** a gateway may have upgraded the backend behind an alias without changing labels.

## 11. Streaming, Retries, and Fallbacks Complicate the Picture

### 11.1. Streaming

When using `ChatModel.stream(...)`, data arrives in multiple chunks. Do not assume **every chunk carries full model metadata** or that a final `ChatResponseMetadata` arrives the exact same way as `call(...)`.

For applications that need to record the reported model during streaming:

- Use a response aggregation mechanism supported by Spring AI or the application.
- Only read model names from metadata that actually arrives.
- If none arrives or the stream cancels early, record `REPORTED_NAME_MISSING` or `STREAM_INCOMPLETE` separately.
- Do not arbitrarily pick a model ID from a chunk that does not represent the final result.

The duration of `gen_ai.client.operation` during streaming also does not necessarily equal **time to first token (TTFT)**. If the goal is comparing TTFT across providers, instrument the first-chunk event separately.

### 11.2. Retries

If a provider call fails and is retried, you might see:

~~~text
attempt #1: requested=chat-prod, no response, error=timeout
attempt #2: requested=chat-prod, reported=model-A-revision-2, success
~~~

Do not collapse this into a "missing model name" finding on the successful call. Explicitly store the **attempt number**, error, and corresponding response metadata. Never attach attempt #2's response to attempt #1's request during audits.

### 11.3. Fallbacks

If the application or gateway switches to a backup model:

~~~text
attempt #1: requested=primary-model,  error=rate_limit
attempt #2: requested=backup-model,   reported=backup-model, success
~~~

These are **two separate calls**, so the result belongs to the backup model and costs must be attributed to the successful call. If fallback occurs **inside a gateway** after a request bearing a shared alias, Spring AI may only see the requested alias and the reported model; confirming that fallback happened requires route logs or authoritative gateway metadata.

### 11.4. Do Not Use Response Model as the Sole Final Quality Label

An agent/tool flow can call model A then model B, or an answer model and a judge model. A single final case may involve multiple `gen_ai.client.operation` spans. When recording `RelevancyEvaluator` results, keep the list of calls by role/attempt or identify **the call that produced the final answer**, rather than arbitrarily assigning the first or last model in the trace to the entire case.

## 12. Attributing Cost and Quality to the Right Model

Model names directly affect **token pricing** and **performance comparisons**. For example, when the requested model is an alias and the reported model is a revision name:

~~~text
requested_model     = chat-prod
reported_model      = family-A-revision-2
input_tokens        = 1400
output_tokens       = 210
pricing_rule        = family-A, rate-version-2026-11
~~~

This is a pricing logic example. **Do not pick an arbitrary model name and apply a rate**: providers may bill by deployment, account, region, API, or actual model depending on the contract. Cross-check invoices and effective price sheets.

Simple token cost formula:

~~~text
estimated_cost =
    input_tokens / 1_000_000 * input_price_per_million
  + output_tokens / 1_000_000 * output_price_per_million
~~~

This is only an estimate. Cache usage, reasoning tokens, retries, gateways, and service tiers can introduce separate billing line items. When `reportedModel` is missing, do not automatically pick the cheapest rate or conclude the cost is zero.

### 12.1. What Should a Regression Results Table Store?

| Field | Example | Purpose |
| --- | --- | --- |
| `caseId` | `rag-058` | Links the case to source data |
| `datasetVersion` | `rag-set-v4` | Ensures comparison on the same dataset |
| `answerPromptVersion` | `answer-v7` | Tracks prompt changes |
| `requestedModel` | `chat-prod` | Shows call configuration for the answer turn |
| `reportedModel` | `family-A-revision-2` | Shows which model the provider reported |
| `provider` | `openai` | Breaks down analysis by provider |
| `judgeRequestedModel` | `judge-stable` | Avoids confusing judge with answer |
| `judgeReportedModel` | `judge-revision-3` | Detects changes in the scoring yardstick |
| `relevancePass` | `true` | Quality verdict per rubric |
| `latencyMs` | `850` | Latency of the answer turn |
| `inputTokens` / `outputTokens` | `1400 / 210` | Cost estimation |
| `traceId` | `trace-123` | Traces a specific request |

All values represent an **illustrative schema**. Spring AI does not automatically provide a record matching this exact table. Depending on the system, `caseId`, trace ID, and model versions must be managed at the workflow layer.

### 12.2. Why Store the Judge's Model?

If the answer model stays the same while the judge model is silently upgraded behind an alias, the `PASS` rate of `RelevancyEvaluator` can shift because **the yardstick changed**, not because the chatbot got better or worse.

For A/B comparative evaluations:

1. Pin the dataset, answer inputs, and context when the goal is comparing answer models.
2. Pin the judge model/rubric when comparing answer-model quality.
3. Record both **request and response models** for the answer as well as the judge.
4. If an unexpected model is detected, flag `EXPERIMENT_ENV_DRIFT` and investigate before merging into aggregate statistics.
5. Cross-check a human-labeled sample set to separate judge drift from answer drift.

## 13. Security, Privacy, and Reproducibility

A trace containing a model name may look harmless, but internal deployment names or route metadata can reveal operational topology. Therefore:

- Record only **the identifiers necessary** for measurement purposes.
- Never put API keys, bearer tokens, or endpoints containing secrets into tags.
- Never put user IDs, session IDs, emails, prompt contents, or responses into low-cardinality labels.
- Apply dedicated access controls and retention periods to gateway audit data.
- In multi-tenant setups, never expose one tenant's deployment name to another tenant via dashboards.
- If the application uses rotating aliases, record managed mappings with version and effective date.

A reproducible pipeline should store the **routing policy version**. Relying solely on `gen_ai.request.model` and `gen_ai.response.model` can be insufficient when the backend changes behind an alias without updating the reported name.

## 14. Troubleshooting

| Symptom | Hypothesis to Check | How to Verify |
| --- | --- | --- |
| `request.model` differs from `response.model` | Alias, deployment, gateway routing, or how the provider populates metadata | Inspect response metadata and routing docs/logs |
| `request.model` equals `response.model` yet quality changed | Backend changed behind alias, prompt/data changed, or judge drift | Check versions, gateway audits, dataset, and prompts |
| `response.model` is empty | Provider omitted it, SDK did not map it, or call failed | Inspect `ChatResponseMetadata.getModel()` and trace errors |
| Dashboard only shows `gen_ai.system=spring_ai` | Reading ChatClient observation instead of ChatModel | Filter for `gen_ai.client.operation` |
| Startup model is A but request tag is B | Runtime override in Prompt/ChatClient | Inspect options for that exact call |
| `model-A` call count spikes unexpectedly | Router changed rules or traffic mix shifted | Inspect routing policy and request counts by group |
| Cost increased while model name stayed unchanged | More tokens, more tool/retry turns, or pricing changed | Check usage, call counts, and rate version |
| No HTTP child span | Streaming/SDK lacks propagation or instrumentation | Check provider trace and SDK version |
| Traces are complete but Prometheus lacks model tags | Missing metadata, meter convention, or exporter version | Compare observation against `/actuator/prometheus` |
| Model name has thousands of values | Dynamic/user-provided names causing high cardinality | Apply allowlist/mapping and adjust custom metric export |

### Recommended Investigation Workflow

1. **Read the right operation:** `gen_ai.client.operation` instead of `spring.ai.chat.client`.
2. **Identify the role:** answer, judge, tool-assisted, or retry.
3. **Record both names:** requested and reported, without guessing when missing.
4. **Cross-check model options:** startup configuration and runtime overrides.
5. **Cross-check provider/router:** aliases, deployments, audits, model selection rules.
6. **Cross-check response metadata:** `getModel()`, `getId()`, and usage if present.
7. **Inspect traces and cost:** duration, errors, tokens, attempt count.
8. **Inspect quality:** relevance/fact-checking results under a fixed dataset and judge.
9. **Conclude with calibrated confidence:** a name mismatch is a **signal**; confirming the backend requires additional evidence.

## 15. Hands-On Exercises

### Exercise 1. Record the Model Pair for a Single Call

In a working Spring AI application, call `ChatModel.call(...)` with a model set in `ChatOptions`, then read `ChatResponseMetadata.getModel()`. Record both names and the provider; note if the response does not report a model.

### Exercise 2. Runtime Override

Configure model A as the default, but in one test case use `OpenAiChatOptions.builder().model("model-B")`. Check `gen_ai.request.model` in the actual observation; do not rely on startup configuration to infer the requested model.

### Exercise 3. Self-Classify Statuses

Implement `ModelNameClassifier` and run tests for `MATCHED_BY_NAME`, `DIFFERENT_BY_NAME`, `REQUESTED_NAME_MISSING`, and `REPORTED_NAME_MISSING`. Explain why the classifier cannot verify the backend model.

### Exercise 4. Request/Response Model Dashboard

Inspect `/actuator/prometheus` and locate the `gen_ai_client_operation_seconds_count` series along with its model labels. Write a PromQL query aggregating by requested/reported pairs. Also design an application-emitted metric for mismatch rate with bounded labels.

### Exercise 5. Alias Drift in a Regression Suite

Suppose two evaluation runs both use requested model `chat-prod`, but one reports `model-A-revision-1` and the other reports `model-A-revision-2`. Analyze whether the change in pass rate can be attributed to the prompt. Identify the routing and judge-model information that must be checked.

### Exercise 6. Failover and Cost

Simulate two attempts: the primary model fails and the backup model answers. Build a table of requested/reported model, status, tokens, duration, and cost for each attempt. Explain why the response metadata from the successful attempt must not be attributed to the failed attempt.

## 16. Summary

`gen_ai.request.model` and `gen_ai.response.model` are two identifiers with distinct meanings in Spring AI's `ChatModel` observation. One represents the **requested model name**, and the other represents the **model name reported by the response side**. `ChatResponseMetadata.getModel()` lets you read the reported identity at the Java layer.

They can match, differ, or be missing due to aliases, deployments, gateways, routing, runtime overrides, SDK behavior, or model call errors. **Two differing strings do not by themselves prove an unauthorized model switch; two matching strings do not guarantee the backend remained unchanged.** To know the actual model in a complex routing setup, combine metadata with authoritative audit/routing evidence.

When evaluating a Spring AI application across datasets, RAG/tool calling, relevance, and fact checking, store both the **requested** and **reported** models for both the answer and the judge. Then correlate them with traces, token usage, latency, cost, prompt versions, and pipeline versions to pinpoint the root causes of quality shifts with solid evidence.

## References

- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `gen_ai.client.operation`, low-cardinality keys `gen_ai.request.model` and `gen_ai.response.model`, traces, token usage.
- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatModel`, `ChatOptions.getModel()`, startup/runtime options, and `ChatResponse`.
- [Spring AI Reference — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `ChatResponseMetadata.getModel()`, `getId()`, and `getUsage()`.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): model configuration and overriding with `OpenAiChatOptions.builder().model(...)`.
- [Spring AI Reference — Azure OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/azure-openai-chat.html): distinguishing deployment name from model name.
- [Spring AI Reference — Observability Metrics](https://docs.spring.io/spring-ai/reference/observability/index.html): Prometheus model operation metrics and common keys for observing providers.
