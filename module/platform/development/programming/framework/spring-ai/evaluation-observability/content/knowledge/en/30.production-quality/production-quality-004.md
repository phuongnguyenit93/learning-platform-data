# Production Quality: Distinguishing Data, Prompt, Model, and Tool Changes

## 1. Why Must You Pinpoint the Exact Source of Change?

An AI response can differ from yesterday even when the user thinks they sent the exact same question. The input data may have changed, the prompt may have been updated, a model alias may now point to a new revision, or a tool may have returned different data. Multiple factors can also change together in a single release.

Looking solely at a drop in relevance score or noticing that a new response differs from an older one does not tell the development team the root cause. Changes can come from:

- **Data:** the question, conversation history, user profile, RAG documents, or business data changed.
- **Prompt:** system instructions, templates, rendered variables, advisor ordering, memory context, or output schema changed.
- **Model:** provider, model revision, deployment, generation parameters, routing, or fallback changed.
- **Tool:** available tools, names, descriptions, JSON schemas, permissions, implementations, dependencies, or execution results changed.

These four groups interact with one another. A new prompt may cause the model to pick a different tool; a tool returning fresh data changes the final answer; a new model revision may interpret the same prompt differently. To isolate the source of change, you must capture the configuration and data of every interaction, then compare them under controlled conditions.

This lesson belongs to the **Production Quality** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling tests; it also measures metrics, traces, cost, and latency to identify causes of regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Identify the four change groups and the subcomponents inside each group.
- Distinguish intentional changes from unintended changes.
- Create a run manifest recording the data, prompt, model, and tools actually used.
- Compare two runs on the exact same input and context.
- Design replays, shadow runs, canaries, and controlled experiments.
- Use Spring AI observations and traces to trace the execution path.
- Determine when to test a single factor in isolation and when to test interactions across multiple factors.
- Reach conclusions grounded in evidence, evaluators, human review, and operational metrics.

## 2. An AI Output Has More Inputs Than the User Question

A `ChatClient` invocation depends on far more than the question string visible in the UI. Actual results usually depend on a broader execution context:

~~~mermaid
flowchart TD
    USER["User request"] --> DATA["Data and conversation context"]
    DATA --> PROMPT["Rendered prompt and advisors"]
    PROMPT --> MODEL["Provider and model revision"]
    MODEL --> ROUTE{"Tool call requested?"}
    ROUTE -->|No| ANSWER["Final response"]
    ROUTE -->|Yes| TOOL["Tool registry and execution"]
    TOOL --> RESULT["Tool result"]
    RESULT --> MODEL
    ANSWER --> EVAL["Evaluation and review"]
    EVAL --> QUALITY["Observed quality"]
~~~

You can model the outcome as:

\[
Y = f(D, P, M, T, R)
\]

Where:

- `D`: data and context.
- `P`: prompt and pipeline configuration.
- `M`: model/provider and generation settings.
- `T`: tool registry, schemas, and implementations.
- `R`: runtime environment, network, policies, and related dependencies.
- `Y`: response, tool actions, and quality outcomes.

This is a mental model for root-cause analysis. In production, components can depend on one another and exhibit stochasticity. Do not treat `f` as strictly deterministic.

### 2.1. Distinguishing Different Output from Degraded Quality

Two responses being different does not mean the new response is worse. For example:

- The new model responds more concisely while staying complete and accurate.
- The new prompt changes JSON formatting while preserving meaning.
- The new RAG index prioritizes newly updated documents.
- A tool returns a new order status because business state changed.

Distinguish three questions:

1. **Behavior changed:** did the output or execution path change?
2. **Cause changed:** which component changed, and can it explain the difference?
3. **Quality regressed:** did that change push relevance, factuality, safety, task success, latency, or cost past guardrails?

A good dashboard displays change signals separately from quality outcomes. Never automatically classify every behavior change as a regression.

## 3. Four Change Groups and Observable Signals

| Group | What Can Change | Common Signals |
| --- | --- | --- |
| Data | User input, history, memory, RAG corpus, retrieval result, business record | Same prompt/model, but different context or evidence |
| Prompt | Template, system instruction, variables, examples, advisor order, format constraints | Same input/context, but different rendered prompt |
| Model | Provider, requested/reported model, revision, parameters, routing, fallback | Same prompt and data, but different output, finish reason, token usage, or latency |
| Tool | Tool set, description, schema, authorization, implementation, dependency, result | Different tool selection, arguments, execution status, or result |

Beyond these four groups, also capture **runtime/environment** factors such as network, rate limits, database state, feature flags, application build, and configuration. Otherwise, the team may misattribute a runtime failure as a model regression.

## 4. Data Group: Identifying the Context That Actually Reached the Model

### 4.1. User Input

Factors to inspect:

- Did the question text itself differ?
- Was the input normalized, rewritten, or translated before reaching the model?
- Are there new attachments, images, files, or structured payloads?
- Did language, length, entities, or task family change?
- Did the client send different metadata, locale, timezone, or format preferences?

Keep an input fingerprint or controlled reference to verify whether two runs shared the same input. Hashing catches byte-level differences, though it does not prove two sentences carry identical semantics. If you need semantic equivalence, use canonicalization or human review; do not treat embedding similarity as absolute proof.

### 4.2. Conversation History and Memory

An identical question can yield different outputs if conversation history differs:

- The number of prior turns changed.
- The memory summary was updated.
- An older message was truncated due to context window limits.
- The conversation ID pointed to a different memory store.
- History was filtered or reordered.
- System policies or user profiles were injected.

To reproduce runs, record message count, role ordering, message IDs/version references, and memory snapshot version. You do not need to store raw history everywhere; you can store a secure reference to an encrypted, redacted snapshot.

### 4.3. RAG Corpus and Retrieval Results

For RAG, separate corpus changes from how the retriever selects evidence:

| Component | Metadata to Record |
| --- | --- |
| Corpus | Snapshot/version, ingestion watermark, source revision |
| Document | Document ID, document version, content hash, freshness |
| Chunking | Chunker version, chunk size, overlap, chunk ID |
| Embedding | Provider/model/version, dimensions, normalization |
| Index | Index name/version, build timestamp, schema |
| Retrieval | Query rewrite version, filters, tenant scope, `topK` |
| Reranking | Reranker model/version, rank, and score |
| Context assembly | Chunk ordering, deduplication rule, context token count |

If the document ID matches while the content hash differs, the underlying data changed. If the corpus snapshot matches while retrieved chunk IDs differ, check embeddings, query rewriting, filters, index build, and reranking.

Never compare similarity scores directly across two different embedding models or index configurations without calibration. A score of 0.82 in one model does not necessarily mean the same thing as 0.82 in another.

### 4.4. Business Data and External State

Tools or advisors may read business data from databases, CRMs, inventory systems, or external services. The exact same question and prompt must produce a different answer when business state changes.

Store reproducible details:

- Data source and logical dataset version.
- Record revision or event timestamp.
- Query/filter version.
- Read consistency or transaction snapshot where important.
- External API version and response status.
- Cache hit/miss, cache key version, and freshness.

Do not store raw customer records in telemetry just for diffing. Use opaque references and a controlled evidence store.

## 5. Prompt Group: Inspecting Templates and Rendered Prompts

### 5.1. Prompt Template Version Alone Is Not Enough

A prompt template can keep the exact same version yet produce different output because rendered variables changed. For example:

~~~text
System: You are a customer support assistant.
Policy: {{policy_text}}
Locale: {{locale}}
Conversation summary: {{memory_summary}}
Retrieved context: {{retrieved_context}}
User question: {{question}}
Response format: {{output_schema}}
~~~

If `locale`, `policy`, `memory summary`, or `retrieved context` differs, the final prompt is different even though the template ID stayed constant.

You should record:

- `promptTemplateId` and immutable version.
- System/developer/user message structure.
- Prompt compiler/renderer version.
- Hash of the rendered prompt or a secure reference.
- Variable names and redacted values.
- Output schema/structured output version.
- Advisor names and ordering.
- Memory policy and truncation strategy.
- Prompt fragment/source versions if assembled from multiple modules.

### 5.2. Prompt Changes That Are Easily Overlooked

- Changing a single word in the system instruction.
- Adding or removing few-shot examples.
- Reordering examples.
- Changing language or verbosity guidance.
- Altering instruction precedence between user input and retrieved content.
- Changing citation format or JSON schema.
- Injecting policy fragments via feature flags.
- Reordering advisors, query rewriters, or memory advisors.
- Changing max context size or prompt truncation logic.

A text diff reveals what changed. Its actual behavioral impact, however, must be verified on identical inputs, context, and model.

### 5.3. Prompt Versioning

Use immutable versions—never reuse an old version after modifying its content. A manifest should capture both the prompt family and version:

~~~json
{
  "prompt": {
    "templateId": "support-answer",
    "version": "v18",
    "rendererVersion": "3",
    "systemPolicyVersion": "policy-2026-11",
    "advisorChain": [
      "memory-advisor-v4",
      "retrieval-advisor-v7",
      "tool-calling-advisor"
    ],
    "outputSchemaVersion": "answer-json-v2",
    "renderedPromptHash": "sha256:example"
  }
}
~~~

The hash in this example is simulated. A hash only identifies content and does not replace a secure snapshot if you need to inspect or replay the prompt.

## 6. Model Group: Identifying Which Model Actually Ran

### 6.1. Requested Model vs. Reported Model

An application may configure an alias or deployment name. The provider may return a different model ID/revision, or a gateway may route the request to another model.

Record separately:

- Configured provider.
- Requested model/deployment.
- Reported model from response metadata, if present.
- Provider endpoint/gateway identity.
- Model revision, deployment revision, or digest if supported by the provider.
- Fallback model if the request was rerouted.
- Region/zone or serving tier when it affects behavior.

Never assume a model alias is immutable. Aliases can be updated on the provider side without deploying application code.

### 6.2. Generation Parameters

Even with the exact same model revision, output can change when modifying:

- Temperature.
- Top-p or top-k.
- Max output tokens.
- Stop sequences.
- Frequency/presence penalties.
- Seed, if supported by the provider.
- Response format/JSON mode.
- Reasoning effort or model-specific parameters.
- Safety settings and provider-side policies.

Record the actual values sent to the provider, not just the defaults in `application.yml`. Some adapters may ignore or not support a parameter; distinguish requested configuration from effective configuration whenever verifiable.

### 6.3. Provider and Runtime

The same model ID can exhibit different latency or output due to:

- Provider serving-stack changes.
- Gateway or load-balancer rerouting.
- Different model quantization or hardware tiers.
- Provider rate limits triggering fallbacks/retries.
- Timeouts or cancellations.
- SDK/API versions changing serialization.
- Differences between streaming and non-streaming paths.

Record SDK version, adapter version, endpoint identity, retry count, timeout, HTTP status, and effective route. Never store API keys, authorization headers, or credentials.

### 6.4. Signals of a Model Change

When input, rendered prompt, RAG context, and tool set are identical yet output differs, check:

1. Did the requested model change?
2. Did the reported model change?
3. Did the provider/gateway route change?
4. Are generation parameters identical?
5. Did retries or fallbacks occur?
6. Did API/SDK versions change?
7. Did finish reasons, token usage, and latency change?

Do not assume the model is the culprit merely because the response differs. Without evidence of a model revision or route change, keep that conclusion as a hypothesis.

## 7. Tool Group: Inspecting Both Registry and Execution Results

Tool calling has two critical stages:

1. The model decides which tool to call and constructs arguments.
2. The application resolves, authorizes, and executes the tool, then returns the result to the model.

The model does not directly access backing APIs behind tools. The application owns execution and authorization. Therefore, faults can originate in model selection, tool definitions, tool authorization, implementation, or external services. Spring AI models the tool loop via `ChatClient`, `ToolCallingAdvisor`, and `ToolCallingManager` in the Tool Calling documentation.

### 7.1. Tool Registry and Availability

Record:

- Tool names passed to the model in the request.
- Effective tool definitions after merging defaults and per-call tools.
- Tool type and callback implementation version.
- Tool enable/disable states.
- Resolver/registry version.
- Tool selection policy and risk tier.
- Tenant/user authorization scope.
- Feature flags affecting tool availability.

A tool may exist in the Spring application context yet not be attached to a specific request. Record the effective tool set sent to the model, rather than merely listing all tool beans.

### 7.2. Tool Descriptions and Schemas

Models choose tools based on names, descriptions, and schemas. Subtle edits can alter routing:

- Tool name changed.
- Description changed from "look up" to "look up and update".
- Parameter renamed or type changed.
- Required/optional fields changed.
- Enum values or validation constraints changed.
- Schema version changed.
- Two tools with similar descriptions now coexist.

Record `toolDefinitionHash`, `schemaVersion`, and `descriptionVersion`. If the model starts calling the wrong tool after a release, diff tool definitions before and after.

### 7.3. Tool Implementations and External Dependencies

Even with the same tool name/schema, outputs can change due to implementation or dependencies:

- Business logic changed.
- Database query/filters changed.
- API version changed.
- Permission scopes or token claims changed.
- Timeouts, retries, or circuit breakers changed.
- Cache freshness or cache keys changed.
- Response converters or result truncation changed.
- External services returned updated data.

Record tool implementation version, dependency version, status, duration, retry count, error category, and a sanitized result reference.

### 7.4. Tool Output Can Be a Downstream Cause

If a tool returns incorrect or incomplete data, the model can produce a wrong answer even though the prompt and model stayed unchanged. When investigating, follow the chain:

~~~mermaid
sequenceDiagram
    participant M as Chat model
    participant A as Spring AI application
    participant T as Tool service
    participant M2 as Chat model

    M->>A: Tool call name + arguments
    A->>A: Resolve and authorize callback
    A->>T: Execute tool
    T-->>A: Result / error
    A->>A: Validate and convert result
    A->>M2: Append tool result to conversation
    M2-->>A: Final answer
~~~

Compare tool call name, redacted arguments, tool result reference, status, and version. Never look solely at the final answer and blame the model.

## 8. Runtime and Environment Must Also Be Recorded

The four primary groups do not cover every variable. The following factors can also alter outputs or quality:

- Application build, dependency lock, and Java runtime.
- Spring AI, Spring Boot, and SDK versions.
- Feature flags and environment variables.
- HTTP proxies, gateways, DNS, and network routes.
- Rate limits, quotas, retries, and timeouts.
- Database/index availability.
- Cache state and consistency.
- Clocks, locales, timezones, and regional settings.
- Safety filters, moderation policies, and tenant configurations.

Record release ID, config snapshot version, dependency versions, and effective flags. Never dump all environment variables because they may contain secrets.

## 9. Run Manifest: Configuration Record of an Interaction

An effective way to separate causes is creating a manifest for each interaction or assistant turn. The manifest stores versions/references of every component involved in producing the output.

~~~json
{
  "interaction": {
    "interactionId": "int-7f4b",
    "assistantTurnId": "turn-03",
    "conversationRef": "conv-opaque",
    "startedAt": "2026-11-27T12:00:00Z"
  },
  "data": {
    "inputHash": "sha256:input-example",
    "historySnapshotVersion": "history-v5",
    "memoryVersion": "memory-v8",
    "corpusVersion": "kb-2026-11-27",
    "indexVersion": "index-v14",
    "retrievalResultHash": "sha256:retrieval-example"
  },
  "prompt": {
    "templateId": "support-answer",
    "version": "v18",
    "rendererVersion": "3",
    "advisorChainVersion": "chain-v6",
    "renderedPromptHash": "sha256:prompt-example"
  },
  "model": {
    "provider": "provider-a",
    "requestedModel": "chat-alias",
    "reportedModel": "chat-revision-42",
    "parameterSetVersion": "generation-v4",
    "sdkVersion": "adapter-2.1"
  },
  "tools": {
    "registryVersion": "tools-v12",
    "definitionsHash": "sha256:tools-example",
    "executions": [
      {
        "name": "lookupOrder",
        "implementationVersion": "4",
        "schemaVersion": "2",
        "status": "SUCCESS"
      }
    ]
  },
  "runtime": {
    "applicationBuild": "2026.11.27.3",
    "featureFlagSet": "flags-v9",
    "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
  }
}
~~~

All IDs, versions, and hashes are illustrative data. A production manifest should include schema version, provenance, timestamp, and secure references. Never put raw prompts, customer records, secrets, or tool arguments into the manifest solely for debugging convenience.

### 9.1. Manifests Must Record Effective Configuration

There is a gap between intended configuration and what actually ran:

| Requested | Effective Evidence |
| --- | --- |
| Model alias | Reported model, gateway route, or deployment revision |
| Default temperature | Parameter actually sent to the provider |
| Prompt template version | Rendered prompt hash/reference |
| Tool registry version | Actual tool names/definitions in the request |
| Retriever version | Actual index, filters, and returned chunk IDs |
| Feature flag config | Flags evaluated for this interaction |
| Tool implementation version | Actual callback build and dependency |

If the provider does not return a reported model or revision, explicitly record `UNKNOWN`/`NOT_REPORTED`. Never infer a version from an alias or timestamp.

### 9.2. Immutable Manifests

Never update old manifests to reflect current config. If missing metadata is discovered later, create an enrichment record with its own timestamp and provenance. The manifest must describe the execution as it occurred originally.

## 10. Attribution Matrix: Finding Which Component Changed First

When an interaction regression is confirmed, compare manifests between a good run and a failing run:

| Component | Good Run | Failing Run | Different? | Next Evidence |
| --- | --- | --- | --- | --- |
| Input/history | hash A | hash A | No | Hold constant |
| RAG context | chunks 1,2,3 | chunks 1,4,5 | Yes | Replay retrieval |
| Rendered prompt | hash P1 | hash P2 | Yes | Diff prompt |
| Model revision | rev 41 | rev 41 | No | Hold constant |
| Tool definitions | schema 2 | schema 3 | Yes | Replay tool selection |
| Tool result | status success | status success, different payload | Possibly | Compare data source/version |
| Runtime | build 10 | build 11 | Yes | Inspect dependencies/config |

Do not pick the root cause merely by finding the first differing row. One change might have no effect on output while another component is the true cause. Verify through replay or experiments.

### 10.1. Classifying Evidence

- **Observed change:** manifest or trace proves a value differed.
- **Plausible cause:** change has a credible mechanism to alter the result.
- **Validated cause:** controlled replay/experiment shows that change reproduces or eliminates the regression.
- **Unresolved:** missing snapshot, unable to replay, or multiple interacting changes.

Incident reports should state the evidence level. Avoid claiming certainty about root cause from temporal correlation alone.

## 11. Investigation Workflow When Quality Drops

~~~mermaid
flowchart TD
    REG["Quality regression detected"] --> CASE["Select affected interactions"]
    CASE --> MANIFEST["Compare run manifests"]
    MANIFEST --> DATA{"Data/context changed?"}
    DATA -->|Yes| DATAREPLAY["Replay with frozen data"]
    DATA -->|No| PROMPT{"Rendered prompt changed?"}
    PROMPT -->|Yes| PROMPTREPLAY["Replay prompt variants"]
    PROMPT -->|No| MODEL{"Model/provider/parameters changed?"}
    MODEL -->|Yes| MODELREPLAY["Compare model revisions"]
    MODEL -->|No| TOOL{"Tool set/schema/result changed?"}
    TOOL -->|Yes| TOOLREPLAY["Replay tool definitions/results"]
    TOOL -->|No| RUNTIME["Inspect runtime, network and dependencies"]
    DATAREPLAY --> EVAL["Run same evaluator and rubric"]
    PROMPTREPLAY --> EVAL
    MODELREPLAY --> EVAL
    TOOLREPLAY --> EVAL
    RUNTIME --> EVAL
    EVAL --> CAUSE["Record evidence and confidence"]
~~~

Steps:

1. Confirm the regression via evaluator/human review and select affected interactions.
2. Select representative cases alongside control cases with good quality.
3. Load run manifests, trace references, and evidence snapshots.
4. Compare data, prompt, model, tools, and runtime across versions.
5. Check which changes appear in the failing cohort but not in the control cohort.
6. Replay against identical data snapshots and evaluator/rubric versions.
7. Vary one factor at a time to test initial hypotheses.
8. If interactions exist, run factorial or pairwise experiments.
9. Confirm via human review when evaluators lack sufficient confidence.
10. Document root cause, contributing factors, mitigation, and regression tests.

## 12. Replay: Holding Data Constant to Compare Prompt/Model/Tool

Replay re-executes an earlier interaction in a controlled environment. The goal is varying only the exact factor under test.

### 12.1. Frozen Input and Context

A replay case should freeze:

- User input and message roles.
- Conversation history or memory snapshot.
- RAG document/chunk versions and context ordering.
- Tool definitions and sanitized tool result fixtures.
- Output schema and evaluator rubric.
- Locale, timezone, and relevant context variables.

If the current retrieval index differs from the old index, replaying by querying the live index is not an accurate replay. Use stored retrieval evidence or a snapshot index.

### 12.2. Frozen Tool Results

Tools frequently read or write external state. During replay:

- Use redacted fixtures for tool results.
- Mock or record/replay downstream service responses.
- Never re-execute side effects such as payments, emails, deletes, or updates.
- Keep tool result ordering and statuses unchanged when isolating prompts/models.
- Use a test sandbox when testing a new tool implementation.

To test a new tool implementation, swap tool execution inside a sandbox while holding inputs and contract fixtures fixed.

### 12.3. Replay Is Not Always Deterministic

Even with the same prompt and model, outputs can vary due to sampling, provider-side revisions, hidden system changes, or non-deterministic serving. If the provider supports a `seed`, record it, yet still do not assume bit-for-bit identical outputs.

Run multiple trials per condition when estimating variance. Compare distributions or evaluator scores rather than only exact strings.

## 13. Controlled Experiments: Changing One Factor Intentionally

### 13.1. One-Factor-at-a-Time

To test a new prompt, hold data, model, and tool definitions fixed while changing only the prompt. To test a model revision, hold prompt and data fixed.

Advantages:

- Easy to understand and explain.
- Well-suited for testing a specific hypothesis.
- Easy to turn into regression tests.

Limitation: if an interaction exists between prompt and model, testing factors one by one may miss combined effects.

### 13.2. Pairwise Comparison

Select two conditions differing in a single component:

| Run | Data | Prompt | Model | Tools |
| --- | --- | --- | --- | --- |
| A | D1 | P1 | M1 | T1 |
| B | D1 | P2 | M1 | T1 |

Because A and B share identical data/model/tools, quality differences within that test can be attributed to the prompt.

Similarly, compare `M1` vs. `M2` or `T1` vs. `T2` while holding all other factors constant.

### 13.3. Factorial Experiment

When suspecting an interaction between prompt and model, run a 2×2 design:

| Run | Prompt | Model |
| --- | --- | --- |
| A | P1 | M1 |
| B | P2 | M1 |
| C | P1 | M2 |
| D | P2 | M2 |

This design reveals:

- The main effect of the prompt.
- The main effect of the model.
- The interaction between prompt and model.

If `P2` improves quality on `M1` yet degrades quality on `M2`, you cannot conclude `P2` is universally better. Choose configurations per workload/cohort or tailor prompts per model.

### 13.4. Randomization and Sample Design

When experimenting on live traffic:

- Randomize assignment by interaction or user/session depending on the goal.
- Keep assignment sticky within a conversation if history depends on earlier model/prompt behavior.
- Stratify by task family, language, and RAG/tool usage.
- Run the exact same evaluator/rubric version.
- Record inclusion probability and exposure.
- Report confidence intervals, sample counts, and guardrail metrics.
- Never evaluate candidates solely on requests that received user feedback.

For side-effecting tools, run experiments only in safe environments or with tool fixtures. Never let two arms execute the same real-world action.

## 14. Reading Traces to Separate Layers of Change

Traces show execution paths and durations of individual operations. An OpenTelemetry span carries name, parent relationship, timestamps, attributes, events, links, and status. A trace can reveal:

- How long a `ChatClient` call/stream took.
- Which advisors ran and in what order.
- Which provider/model the `ChatModel` request used.
- Which tool ran and its execution duration.
- Whether HTTP calls to a gateway or external service errored or timed out.
- Whether an async operation is causally linked to the original interaction.

Traces do not automatically contain full prompts, completions, or business data. Combine them with the run manifest and evidence store.

### 14.1. Useful Spring AI Observations

Per the Spring AI 2.1.0 Observability reference:

| Observation | Useful Data |
| --- | --- |
| ChatClient | Call/stream, advisors, conversation ID, tool names |
| Advisor | Advisor name and order |
| ChatModel | `gen_ai.request.model`, `gen_ai.response.model`, sampling parameters, finish reason, token usage |
| Tool | `spring.ai.tool.definition.name`, tool type, call ID, duration, and tracing context |
| EmbeddingModel | Embedding operation and provider/model context |
| VectorStore | Vector store operations and timing |

Spring AI distinguishes low-cardinality keys from high-cardinality keys. Low-cardinality keys may appear in both metrics and traces; high-cardinality keys appear only in traces. Never use unique interaction IDs, raw prompts, or tool arguments as metric tags.

For tool calling, argument and result attributes are attached to spans only when explicitly enabled via configuration. Keep them disabled by default in production unless you have a specific investigative need and adequate data protections.

### 14.2. Prompt and Tool Content Are Not Exported by Default

Prompts/completions can be large and contain sensitive data, so Spring AI does not export them by default. Tool arguments and results are also excluded by default. Properties enabling content export require careful review and should only be used in controlled environments and scopes.

For content investigation, prefer storing secure evidence references and using a reviewer UI with authorization, auditing, and retention. Traces should stay focused on operational metadata.

### 14.3. Correlating Application Manifests and Traces

Generate `interactionId` at the application layer and store it alongside `traceId`/span references. `traceId` opens the execution trace; `interactionId` looks up the manifest and evaluation case. Never use `traceId` as a metric label due to high cardinality.

If evaluation workers run asynchronously, use trace links or event correlation to connect the job back to the original interaction. Do not assume consumer spans always share the same trace if your messaging system starts a new trace.

## 15. Spring AI Example: Recording Manifests at the Application Layer

The example below illustrates a schema for an interaction. Versions are injected from configuration or release metadata; they are never inferred from class names.

~~~java
public record ComponentManifest(
        String dataSnapshotVersion,
        String promptTemplateVersion,
        String promptRendererVersion,
        String provider,
        String requestedModel,
        String modelParameterSetVersion,
        String toolRegistryVersion,
        String applicationBuild) {
}

public record InteractionManifest(
        String interactionId,
        String assistantTurnId,
        String traceId,
        ComponentManifest components,
        String inputHash,
        String renderedPromptHash,
        String retrievalEvidenceRef,
        String toolExecutionSummaryRef,
        java.time.Instant capturedAt) {
}
~~~

Create the manifest in the application service at execution time:

~~~java
@Service
public class SupportAssistant {

    private final ChatClient chatClient;
    private final ManifestRepository manifests;
    private final ManifestFactory manifestFactory;

    public SupportAssistant(
            ChatClient.Builder builder,
            ManifestRepository manifests,
            ManifestFactory manifestFactory) {
        this.chatClient = builder.build();
        this.manifests = manifests;
        this.manifestFactory = manifestFactory;
    }

    public String answer(SupportRequest request) {
        InteractionContext context = InteractionContext.start(request);

        ChatResponse response = chatClient.prompt()
                .system("Answer based on the policy and provided evidence.")
                .user(request.question())
                .call()
                .chatResponse();

        String answer = response.getResult().getOutput().getText();

        InteractionManifest manifest =
                manifestFactory.capture(context, request, response);

        manifests.save(manifest);
        return answer;
    }
}
~~~

This is an illustrative skeleton; **InteractionContext**, **ManifestFactory**, and repository are application-defined types. For streaming, persist the manifest after the stream finishes or cancels, recording completion status. If you need `traceId`, read it from the tracing context inside the right execution context and explicitly record when unavailable.

### 15.1. Versioning Tool Definitions

A tool can be declared as follows:

~~~java
@Component
public class OrderTools {

    private final OrderService orders;

    public OrderTools(OrderService orders) {
        this.orders = orders;
    }

    @Tool(
        name = "lookupOrder",
        description = "Look up order status by order ID"
    )
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID") String orderId) {
        return orders.lookup(orderId);
    }
}
~~~

Whenever you change a tool's description, parameter schema, or logic, increment the corresponding version. Never rely solely on Java class names, because implementations can change while class names remain unchanged.

### 15.2. Recording Requested and Reported Models

`ChatModel` response metadata may supply model and usage information depending on the provider. Store the requested model from request configuration and the reported model from response metadata when available. If the provider does not return a revision, record an unreported state instead of copying the alias into the reported model field.

## 16. Diagnostic Examples

### 16.1. Wrong Answers After a Corpus Update

Symptom: relevance stays high, but fact-check drops.

Manifest shows:

- Prompt version unchanged.
- Model revision unchanged.
- Tool set unchanged.
- Index version changed.
- Retrieved chunk IDs and document versions differ.

Hypothesis: new evidence is missing or contradictory. Actions:

1. Replay the exact query with both old and new retrieval evidence.
2. Run fact-checking using the same rubric version.
3. Compare document freshness, ranks, filters, and chunk content hashes.
4. Inspect ingestion/index build jobs.
5. Roll back the index or fix retrieval configuration if regression is confirmed.

### 16.2. Model Starts Calling the Wrong Tool

Symptom: tool errors increase after a prompt release.

Manifest shows:

- Data and model revision unchanged.
- Prompt version changed.
- Tool definitions unchanged.
- Provided tool names identical.
- Tool selection distribution shifted.

Actions:

1. Diff the rendered prompt and system instruction.
2. Replay on identical inputs and tool result fixtures.
3. Check whether the new prompt has ambiguous tool-routing instructions.
4. Human-review incorrect tool calls.
5. Fix the prompt and add regression test cases.

If tool descriptions/schemas also changed, run pairwise tests to separate the effects.

### 16.3. Short, Incomplete Answers After a Model Upgrade

Symptom: output token count and completion length drop; `INCOMPLETE` increases.

Manifest shows:

- Data and rendered prompt hash identical.
- Model reported revision changed.
- Max output tokens unchanged.
- Tool set unchanged.

Actions:

1. Replay the same dataset on old and new model revisions.
2. Run multiple trials if generation exhibits variance.
3. Compare finish reasons, token usage, and evaluator results.
4. Check provider-side model notes or routing changes.
5. Canary old vs. new model by task family before deciding.

Never conclude a new model is worse merely from shorter responses; verify completeness and factuality.

### 16.4. Different Tool Result Despite Unchanged Model and Prompt

Symptom: the model generates wrong order-status answers.

Traces show the tool call succeeded, yet the tool result reference points to a new data source revision.

Actions:

1. Compare query/filters and authorization scope.
2. Compare business record revisions and cache freshness.
3. Replay the model with old and new tool result fixtures.
4. Inspect the API contract and result converter.
5. Fix the data/tool layer if the new result violates business rules.

### 16.5. Both Prompt and Model Changed Together

Simple before/after comparison cannot attribute the change. Use a factorial design `P1/M1`, `P2/M1`, `P1/M2`, and `P2/M2` on the same frozen dataset. If only the `P2/M2` combination degrades, an interaction effect may exist; document the scoped conclusion rather than blaming the prompt or model individually.

## 17. Metrics for Detecting Component Changes

The following metrics are application-defined examples, not default Spring AI metrics:

| Metric | Purpose |
| --- | --- |
| ai_interaction_component_change_total | Count interactions whose component versions differ from baseline |
| ai_data_snapshot_version_total | Traffic by data snapshot |
| ai_prompt_version_total | Traffic by prompt version |
| ai_model_revision_total | Traffic by reported model/revision |
| ai_tool_registry_version_total | Traffic by tool registry version |
| ai_tool_schema_change_total | Count of interactions using a new tool schema |
| ai_tool_execution_total | Total eligible tool executions |
| ai_quality_relevance_pass_total | Relevance pass outcomes |
| ai_quality_evaluated_total | Total cases with relevance evaluation |
| ai_quality_factcheck_fail_total | Fact-check failures |
| ai_tool_execution_failure_total | Tool execution failures |
| ai_interaction_manifest_missing_total | Interactions missing manifests/effective config |

Use only bounded, controlled labels such as component family, release cohort, provider, model family, or active rollout version. If prompt versions or tool schema versions are numerous, store details in the manifest store and use dashboard filters/exemplars to drill down. Never use `interactionId`, `traceId`, raw prompts, user IDs, or tool arguments as metric labels.

### 17.1. Tracking Distribution by Model Revision

~~~promql
sum by (provider, model_family, reported_revision) (
  rate(ai_model_revision_total[1h])
)
~~~

Only use `reported_revision` as a label if the number of revisions is small and controlled during rollout. For dynamic revisions or high cardinality, aggregate in event analytics instead of Prometheus.

### 17.2. Tracking Tool Failures

~~~promql
sum by (tool_name, tool_version) (
  rate(ai_tool_execution_failure_total[15m])
)
/
sum by (tool_name, tool_version) (
  rate(ai_tool_execution_total[15m])
)
~~~

The denominator must instrument every eligible tool execution. If zero executions occurred in the window, display insufficient data instead of 0% failure.

### 17.3. Tracking Quality by Prompt Version

~~~promql
sum by (prompt_family, prompt_version) (
  rate(ai_quality_relevance_pass_total[1h])
)
/
sum by (prompt_family, prompt_version) (
  rate(ai_quality_evaluated_total[1h])
)
~~~

Comparisons are meaningful only under identical evaluator/rubric versions, cohort mixes, and label maturity. If sampling probabilities differ, apply weighted estimators at the analytics layer.

## 18. Release Ledger and Change Timeline

Every production change should create a release record containing:

- Change ID and deployment timestamp.
- Component family: data, prompt, model, tool, or runtime.
- Previous version and candidate version.
- Owner and reason for change.
- Affected cohorts.
- Evaluation dataset and results.
- Canary exposure and guardrail outcomes.
- Rollback reference.

A clear timeline helps correlate quality regressions with releases. However, coinciding timestamps alone do not prove causality. Replay or controlled experiments remain necessary.

### 18.1. A Single Release May Contain Multiple Component Changes

If one release simultaneously changes prompt, model, and tool schema and quality drops afterward, attribution is hard. Whenever possible, roll out independent changes separately or retain detailed snapshots for factorial replay. When changes must ship together, evaluate the combination as one candidate pipeline.

### 18.2. Shadow and Canary

- **Shadow:** run the candidate on selected inputs without returning candidate output to users; used to compare behavior and quality.
- **Canary:** route a slice of live traffic to the candidate; measure quality, latency, cost, and operational failures.
- **Replay:** rerun a fixed dataset; suited for isolating data/prompt/model/tool effects.
- **Rollback:** revert to a stable version if guardrails are breached.

For side-effecting tools, shadow/replay must mock or use a sandbox. Never trigger real actions a second time solely to measure differences.

## 19. Attribution Testing Checklist

| Scenario | Expected Verification |
| --- | --- |
| Same input, RAG corpus changed | Manifest shows different corpus/index and retrieved chunks |
| Same template, prompt variable changed | Rendered prompt hash differs |
| Same prompt, model alias routes to new revision | Requested and reported model are distinguished |
| Model fallback after timeout | Fallback model/route and retry recorded |
| Tool description changed | Tool definition hash/version differs |
| Tool schema changed optional to required | Tool argument validation can shift and is tested |
| Tool implementation changed, schema unchanged | Implementation version differs in manifest |
| Tool result changed due to business data | Result reference/revision differs |
| Two components changed together | Controlled replay or factorial test isolates effects |
| Sensitive prompt content | Traces do not export raw prompts by default |
| Tool arguments contain PII | Global content export remains disabled |
| Interaction stream cancelled | Manifest records completion/cancel status |
| Provider does not report model revision | Reported revision marked `UNKNOWN`/`NOT_REPORTED` |
| Manifest missing a field | Dashboard records missing metadata without over-claiming |
| Replaying a side-effecting tool | Uses fixture/sandbox without executing real actions |

## 20. Step-by-Step Implementation Workflow

1. Identify every component capable of altering output in the pipeline.
2. Assign immutable versions to data snapshots, prompts, model configs, tool registry/schemas, and runtime.
3. Generate `interactionId` and the run manifest at the application layer.
4. Record both requested and effective values, plus metadata unavailable status.
5. Link manifests with Spring AI observations and trace references.
6. Store RAG evidence, tool execution summaries, and output references with access control.
7. Build dashboards for component rollouts and quality outcomes.
8. When a regression appears, select affected interactions and controls.
9. Compare manifests and traces to list hypotheses.
10. Replay each component with frozen data/context.
11. Use factorial designs when interactions are suspected.
12. Human-review cases where evaluators are uncertain.
13. Document root cause and contributing factors in the release/incident ledger.
14. Add regression cases to the evaluation dataset.
15. Canary or roll back according to defined guardrails.

## 21. Hands-On Exercises

### Exercise 1. Separating Data and Prompt Changes

Create a RAG query and store input hash, retrieved chunk IDs, prompt template version, and rendered prompt hash. Modify a document while keeping the prompt fixed; then modify a prompt variable while keeping the document fixed. Identify which manifest fields change in each case.

### Exercise 2. Distinguishing Model Aliases and Revisions

Send the same request through two model deployments. Record requested model, reported model, provider, generation parameters, finish reason, token usage, and latency. Identify which metadata fields are omitted by the provider.

### Exercise 3. Testing Tool Descriptions and Schemas

Create two versions of a tool description or JSON schema. Replay identical inputs and the same model using tool fixtures. Compare tool selection, argument validity, and final answers.

### Exercise 4. Tool Implementation vs. Data Source

Keep tool name/schema fixed while changing the implementation or fixture result. Verify whether the final response changes with the tool result. Record status, duration, and result reference.

### Exercise 5. One-Factor-at-a-Time

Create a relevance regression case. Run baseline and candidate changing only one component at a time. Record evaluator/rubric version and compare outcomes.

### Exercise 6. Factorial Prompt/Model

Run the `P1/M1`, `P2/M1`, `P1/M2`, `P2/M2` matrix on the same dataset. Calculate main effects and the interaction effect; explain why a new prompt may help one model yet hurt another.

### Exercise 7. Trace Investigation

Open the trace of a tool-calling interaction. Cross-check `ChatClient`, `ChatModel`, and tool observations against the manifest. Pinpoint which layer was slow or failing. Verify the trace contains no raw prompts/tool arguments outside policy.

### Exercise 8. Root Cause Report

Simulate an incident where quality drops after a multi-change release. Write a report covering observed changes, hypotheses, replay evidence, validated cause, contributing factors, mitigation, and regression tests.

## 22. Summary

To distinguish changes in data, prompts, models, and tools, you must know exactly which configuration every interaction ran with:

- Data covers input, history, memory, RAG corpus, retrieved evidence, and business state.
- Prompt covers template, rendered variables, advisor chain, memory policy, and output schema.
- Model covers provider, requested/reported model, revision, parameters, routing, and fallbacks.
- Tools cover registry, tool names, descriptions, schemas, authorization, implementation, dependencies, and execution results.
- Runtime/environment must also be versioned to prevent misattribution.
- Immutable run manifests enable side-by-side comparison between passing and failing runs.
- Replaying over frozen data/context isolates individual factors; factorial designs uncover interactions.
- Spring AI observations and OpenTelemetry traces reveal execution paths, though they do not replace manifests/evidence stores.
- Prompts/completions and tool arguments/results should not be exported globally; protect sensitive content.
- Claim a root cause only with strong evidence; if snapshots are missing or replay is impossible, explicitly mark it unresolved.

When every change is versioned, every interaction carries a manifest, and every regression is replayable, the team can isolate the component responsible, evaluate candidates fairly, and keep bugs from returning in future releases.

## References

- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): `ChatClient`, `Advisor`, `ChatModel`, and tool observations; low/high cardinality; model parameters, finish reasons, token usage, and default suppression of prompt/completion export.
- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loop, `ToolCallingAdvisor`, `ToolCallingManager`, tool definitions, callbacks, and application-owned execution.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, parent relationships, attributes, events, links, and status.
- [OpenTelemetry — Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): span structure and relationships among span attributes, events, links, and status.
