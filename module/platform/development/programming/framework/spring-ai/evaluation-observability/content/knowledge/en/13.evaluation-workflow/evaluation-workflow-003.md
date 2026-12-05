# Storing Prompt, Model, Data, and Parameter Configurations for Each Run

A Spring AI evaluation report states: "Version B scored 94%, Version A scored 89%." This result is insufficient to conclude that Version B is better if the team does not know **which prompt, model, corpus, test data, and scorer each of the two runs used**.

For example, Version B might use a new prompt while also using updated policy documents, a provider model whose underlying revision changed, and an evaluator scoring against a more lenient rubric. In that case, the higher score does not solely reflect prompt effectiveness. Another scenario: a report records the same model name, yet that name is merely an **alias** pointing to a version updated by the provider since the prior run; again, the team cannot claim all conditions remained equal.

The solution is to design a **run manifest**: a structured record describing the configuration and data sources of each evaluation run, including identity, timestamp, versions, parameters, and integrity checksums. The run manifest must link to **execution attempts**, **evaluator results**, and **operational evidence** such as traces, metrics, tokens, and costs.

In the **Evaluation Workflow** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module, storing configurations helps learners evaluate Spring AI quality using datasets, relevance, fact checking, and RAG/tool-calling testing, while determining why changes in prompts, models, or pipelines cause quality, latency, and cost to rise or fall.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why every evaluation run needs a manifest and why storing only `runId` is insufficient.
2. Distinguish **desired configuration**, **resolved configuration**, and **actual observed evidence per attempt**.
3. Design a storage structure for prompt versions, models, datasets, embeddings/indices, retrieval, tools, memory, evaluators, and operational parameters.
4. Distinguish a version tag from a content digest; know when to store an immutable snapshot rather than only a friendly name.
5. Store metadata across the layers `run → case → attempt → call → verdict` to support retries, tool calling, and multi-turn model calls.
6. Watch out for model aliases, dynamic data, provider-side changes, and LLM nondeterminism when making claims about reproducibility.
7. Build a Java example that writes manifests without overwriting older ones and without leaking secrets into reports.
8. Compare two runs on a common frame of reference and classify changes caused by the application, data, infrastructure, or scorer.
9. Connect manifests with traces, tokens, cost, latency, and CI/CD release gates.
10. Protect sensitive data when storing prompts, context, tool arguments, and metadata.

## 2. What Is a Run Manifest?

A **run manifest** is a structured record describing a single evaluation run, including:

- **Run identity:** `runId`, start timestamp, environment, triggering user or system.
- **Task and dataset:** dataset ID/version, case list or snapshot, labels, and reference sources.
- **Application configuration:** prompt, model/provider, generation parameters, RAG, tool calling, memory/advisors.
- **Evaluation configuration:** rubric set, evaluator/judge, pass-rate calculation rules, mandatory cases.
- **Execution configuration:** concurrency, retries, timeouts, rate limits, random seed if applicable, application build and dependencies.
- **Evidence links:** locations storing answers/context/tool events, traces, metrics, and scorecards.
- **Status:** `CREATED`, `RUNNING`, `COMPLETED`, `PARTIAL`, `FAILED`, or `CANCELLED`.

A manifest is a **data contract designed by the development team**. Spring AI provides many APIs supporting model calls, RAG, tools, and evaluators, but you should not assume Spring AI automatically generates a complete manifest matching this structure.

### 2.1. A Manifest Is Not a Request Log

| Data Type | Scope | Purpose |
| --- | --- | --- |
| **Run manifest** | One evaluation batch under a defined configuration | Know "which version is being tested" |
| **Case/dataset record** | Business scenario | Know "what is expected" |
| **Attempt evidence** | One execution of a single case | Know "what happened" |
| **Model/tool call event** | One call within an attempt | Know "which component was called, with what args and result" |
| **Evaluation verdict** | One metric scoring one attempt | Know "pass or fail, under which rubric/judge" |
| **Trace/metrics** | Request path and operational request set | Know "which step was slow/errored, how resources were used" |

**Do not dump all request contents into the manifest.** The manifest describes configuration and links to evidence; answers, context, and tool results belong per attempt in an appropriate access-controlled store.

### 2.2. Relationship Between Runs and Attempts

~~~mermaid
erDiagram
    DATASET_VERSION ||--o{ TEST_CASE : "contains"
    EVALUATION_RUN ||--o{ EXECUTION_ATTEMPT : "executes"
    TEST_CASE ||--o{ EXECUTION_ATTEMPT : "run multiple times"
    EVALUATION_RUN ||--|| RUN_MANIFEST : "described by"
    EXECUTION_ATTEMPT ||--o{ MODEL_CALL : "can invoke"
    EXECUTION_ATTEMPT ||--o{ TOOL_EVENT : "can invoke"
    EXECUTION_ATTEMPT ||--o{ EVALUATION_VERDICT : "scored by"
    EXECUTION_ATTEMPT }o--o| TRACE : "links when available"
~~~

A single case may run multiple times due to retries, baseline/candidate comparisons, or repetitions to measure variance. One attempt may call the model twice during tool handling, and may also be re-scored by a new evaluator. Therefore, separate IDs are needed beyond just `caseId`.

## 3. Three Configuration States: Declared, Resolved, and Observed

A common pitfall is writing a value in a configuration file and treating it as proof that the provider actually used that exact value.

### 3.1. Desired Configuration — What the Team Requested

Example of a declared run:

~~~yaml
model:
  provider: "example-provider"
  requestedModel: "chat-model-stable"
  temperature: 0.2
  maxOutputTokens: 512
~~~

This is what the test harness **intends to send**. It does not prove the provider accepted `temperature=0.2`, used the expected model revision, or applied the intended token limit.

### 3.2. Resolved Configuration — Values Actually Used by the Application

The application may resolve settings from properties, environment variables, feature flags, SDK defaults, or per-request options. Record values **after resolution**:

~~~json
{
  "resolvedConfiguration": {
    "requestedModel": "chat-model-stable",
    "temperature": 0.2,
    "maxOutputTokens": 512,
    "topK": 5,
    "enabledAdvisors": ["rag", "conversation-memory"]
  }
}
~~~

If application properties specify `topK=5` yet a specific call overrides it to `topK=3`, the manifest and attempt evidence must record that difference.

### 3.3. Observed Execution — What Actually Happened

Within an attempt, capture events from the actual call:

~~~json
{
  "modelCall": {
    "requestedModel": "chat-model-stable",
    "responseModelId": "provider-reported-model-id-if-available",
    "status": "SUCCESS",
    "inputTokens": 1800,
    "outputTokens": 235,
    "durationMs": 970
  }
}
~~~

`responseModelId` only serves as verification when **actually returned by the provider** and documented by the provider. If the provider does not return an immutable build/model revision, record "unavailable" rather than inferring it from an alias name.

**Rule:** desired config is intent; resolved config is what the application applied; observed execution is evidence that the request executed. Only by distinguishing all three layers can you avoid reports that "look identically configured" yet behaved differently.

## 4. A Practical Manifest Schema

The example below describes a run for the hypothetical *Sao Mai* policy chatbot. All version names, models, and policy data are illustrative only; they do not represent a real model or dataset.

~~~json
{
  "schemaVersion": "evaluation-run-manifest-v1",
  "runId": "policy-eval-2026-05-18-candidate",
  "createdAt": "2026-05-18T09:00:00Z",
  "environment": "staging",
  "application": {
    "service": "support-assistant",
    "buildId": "build-2481",
    "commitId": "source-revision-id",
    "springAiVersion": "recorded-project-version",
    "javaVersion": "21"
  },
  "dataset": {
    "datasetId": "policy-eval",
    "version": "v3",
    "snapshotRef": "artifact:dataset/policy-eval/v3",
    "contentDigestRef": "artifact-metadata:dataset-sha256",
    "caseCount": 100
  },
  "prompt": {
    "templateId": "policy-answer",
    "templateVersion": "v4",
    "templateRef": "artifact:prompt/policy-answer/v4",
    "templateDigestRef": "artifact-metadata:prompt-sha256",
    "variableSchemaVersion": "v2"
  },
  "model": {
    "provider": "example-provider",
    "requestedModelId": "chat-model-stable",
    "temperature": 0.2,
    "topP": 0.9,
    "maxOutputTokens": 512,
    "responseFormat": "text"
  },
  "rag": {
    "corpusVersion": "policy-v3",
    "indexSnapshotRef": "artifact:index/policy-v3",
    "embeddingModelId": "embedding-model-v1",
    "chunkingVersion": "chunker-v2",
    "queryRewriteVersion": "rewrite-v1",
    "retrievalTopK": 5,
    "filterPolicyVersion": "access-filter-v2",
    "rerankerVersion": "none"
  },
  "toolCalling": {
    "toolCatalogVersion": "tools-v2",
    "toolSchemaRef": "artifact:tools/tools-v2",
    "backendFixtureVersion": "fixtures-v4"
  },
  "memory": {
    "policyVersion": "session-memory-v1",
    "caseIsolation": "new-conversation-per-independent-case"
  },
  "evaluation": {
    "rubricVersion": "policy-rubric-v3",
    "judgeVersion": "judge-config-v2",
    "referenceSourceVersion": "policy-v3",
    "criticalCasesRequired": true
  },
  "execution": {
    "maxInFlightCases": 4,
    "maxAttemptsPerCase": 2,
    "perCallTimeoutMs": 25000,
    "batchDeadlineMs": 900000,
    "seed": null
  },
  "privacy": {
    "storeRawPrompt": false,
    "storeRawToolArguments": false,
    "evidencePolicyVersion": "evidence-minimal-v1"
  }
}
~~~

A real manifest can be smaller. Start with fields that **determine outcomes or help explain results**, and expand as the system grows.

### 4.1. Choosing Required and Optional Fields

| Field Category | Should It Be Required? | Reason |
| --- | --- | --- |
| `schemaVersion`, `runId` | Yes | Enables parsing and identification |
| `datasetVersion`/snapshot | Yes | Identifies test cases and expectations |
| `promptVersion` and prompt resolution | Yes when app uses prompt templates | Explains content sent to the model |
| Requested model/provider | Yes | Comparisons, cost, and latency |
| Actual model revision | When provided by provider | Never fabricate if missing |
| `corpus/indexVersion` | Yes for RAG | Separates source changes from retrieval |
| Tool schema/backend fixture | Yes for tool-calling cases | Reconstructs behavior and permissions |
| Memory policy/isolation | Yes for multi-turn cases | Prevents conversation cross-talk |
| Rubric/judge | Yes for semantic scoring | Scores depend on the scoring method |
| Random seed | If supported by model/provider | Helps partially constrain variance |
| Quota/load/concurrency | Yes when comparing latency/cost | Load differences skew comparisons |
| Raw prompt/tool results | Not by default | May contain sensitive data |

When a configuration category does not apply, mark `NOT_APPLICABLE` or omit the field per a clear schema; **do not** fill in fake values just to look complete.

## 5. Storing Prompts Properly: Templates, Variables, Advisors, and Effective Prompts

Saving only `promptVersion=4` is usually not enough. In Spring AI, the effective prompt can be assembled from:

1. System instructions or message templates.
2. User messages and conversation history.
3. Content variables interpolated into the template.
4. RAG context supplied by advisors/retrievers.
5. Instructions or messages from tool calling.
6. Truncation, compression, reordering, or context transformation steps.
7. Defaults or overrides on `ChatClient`/`ChatModel`.

### 5.1. Distinguishing Prompt Template from Effective Prompt

A **prompt template** is a structure with placeholders, for example:

~~~text
SYSTEM:
  You are a policy Q&A assistant.
  Only assert claims supported by authoritative sources.
USER:
  Question: [question]
  Evidence: [retrieved_context]
~~~

**Effective prompt/messages** are the contents after the application substitutes `question` and `retrieved_context` with real data for an attempt, along with any added messages. The effective prompt may contain internal info or personal data, so **do not store it raw in the manifest by default**.

A clean way to organize this:

- In the manifest: `templateId`, `templateVersion`, `templateDigest`, allowed variables, and variable schema.
- In attempt evidence: resolved version, context document IDs, message roles/order, token counts, and a secure reference to the effective prompt when retention policy permits.
- In traces/metrics: duration, status, model ID, and bounded-cardinality tags; avoid raw prompts.

### 5.2. Prompt Changes via Advisors Are Also Configuration Changes

Keeping the same template while reordering advisors or modifying RAG filters can produce a completely different effective prompt. Record attributes such as:

| Attribute | Example | Hard to Explain If Missing |
| --- | --- | --- |
| `advisorChainVersion` | `advisors-v3` | Why context differs |
| `ragPromptAugmentationVersion` | `rag-format-v2` | Evidence ordering and formatting |
| `memoryWindowPolicy` | `last-6-turns` | Why follow-up turns changed behavior |
| `contextTruncationPolicy` | `token-budget-v2` | Why key sources were truncated |
| `citationFormatVersion` | `citation-v1` | Why citations changed |

If the application lacks these components, do not invent versions; fields should reflect actual configuration.

### 5.3. What Does Hashing Prompts Accomplish?

A digest like SHA-256 checks **whether two byte sequences are identical**. However:

- Two templates with the same version name but different digests → content changed silently or versioning failed.
- Two templates with identical digests yet different variables, context, or advisors → effective prompts can still differ.
- A digest alone does not prove a prompt is correct, complete, or privacy-safe.
- A raw hash of low-entropy sensitive data can leak content signals in some settings; apply an appropriate protection model, such as internal references and access control rather than exposing hashes broadly.

Compute digests from **well-defined immutable artifacts**, never from files modified after the run finishes.

## 6. Storing Models and Generation Parameters Properly

When evaluating LLMs, parameters affect both answers and token counts:

| Group | Illustrative Fields | Role |
| --- | --- | --- |
| Identity | Provider, requested model ID, provider-reported revision | Identifies the selected model |
| Sampling | Temperature, top-p, seed (if available) | Controls diversity/randomness |
| Output | Max output tokens, stop sequences, response format | Constrains length/structure |
| Tool | Tool catalog, tool choice policy | Affects action selection and turn count |
| Reasoning options | Reasoning/effort parameters if supported by provider | Can impact latency/tokens/cost |
| Transport | Timeout, retries, region, SDK version | Affects operational behavior |
| Pricing | Price table version/currency/effective date | Calculates point-in-time cost |

**Field names in the table are conceptual**, not universally supported or identically defined across every provider or Spring AI model option. When a parameter is unsupported by a provider, note that explicitly rather than assuming it took effect.

### 6.1. "Same Model Name" Does Not Guarantee Same Model Build

A name like `model-stable` may be an alias. If the provider updates the underlying model behind the alias, two runs still record the same requested model while behaving differently. Also capture:

- The model ID returned in the response, if provided by the provider.
- Run timestamp and relevant region/endpoint.
- SDK/client version and resolved options.
- Notes on whether model revisions can be pinned or not.

**Never claim absolute reproducibility** when the provider does not offer immutable versions. You can re-run *under closely matching conditions*, not guarantee identical outputs.

### 6.2. A Seed Does Not Turn an LLM into a Deterministic Function

Some providers support a seed, yet outputs can still vary due to model builds, backend compute, request scheduling, or pipeline components outside the model. Even at low temperature, linguistic phrasing can vary.

For critical cases, consider running multiple repetitions under the same configuration, storing each `attemptId`, and reporting pass rates/variance ranges instead of treating a single generation as absolute truth.

### 6.3. Runtime Overrides Must Be Recorded Per Call

In an attempt with tool calling:

~~~text
ChatModel call #1: model A, temperature 0.2
Tool getOrderStatus: order DH-123, result IN_TRANSIT
ChatModel call #2: model A, temperature 0.0
~~~

If individual calls use different options, the run-level manifest only describes **defaults**; `modelCallId`-level evidence must record actual overrides. Likewise, save token counts for **each individual call**, avoiding the assumption that one attempt equals one model request.

## 7. Test Data: Versions, Snapshots, Ground Truth, and Integrity

When comparing `baseline-v1` and `candidate-v2`, keeping the same `datasetVersion` is necessary but insufficient if files under that version are edited in place.

### 7.1. What a Dataset Record Should Include

- `datasetId` and `datasetVersion`.
- Immutable snapshot or artifact path with content digest.
- `caseCount` and IDs of cases included in the run.
- Language, tags, risk groups, and sampling rules.
- Expert-verified reference facts/documents.
- Authoritative source version and effective date.
- Synthetic case generation rules or sampling seed if applicable.
- Real/anonymized data usage and retention policies.

Example:

~~~yaml
dataset:
  id: support-quality-eval
  version: v5
  snapshotRef: "artifacts/datasets/support-quality-eval/v5.jsonl"
  digestAlgorithm: SHA-256
  digestValue: "computed-at-snapshot-time"
  caseCount: 200
  labelPolicyVersion: label-policy-v2
  referenceCorpusVersion: policy-v3
  split: held-out
~~~

`computed-at-snapshot-time` is a placeholder showing metadata that must be computed from the real artifact, not a real digest.

### 7.2. Never Mix Reference Sources with Retrieved Sources

Three data groups must remain separate:

| Field | Meaning | Where Used |
| --- | --- | --- |
| `referenceDocuments` | Verified official documents serving as ground truth | Factual correctness |
| `retrievedDocuments` | Documents returned by the retriever during the attempt | Retrieval hit@k/Recall@k |
| `effectiveContext` | Actual content received by the model after filtering, transformation, truncation | Groundedness |

If case `REFUND-001` expects the 14-day policy yet the retriever fetches an outdated 30-day document, a 30-day answer can be grounded in retrieved context while **failing factual correctness**.

Putting reference documents into the retrieved-context slot during scoring hides retrieval failures. The run manifest must record the dataset's reference sources; attempt evidence must record the actual sources fed by the pipeline into the model.

### 7.3. When Policy Sources Change

Suppose `policy-v3` applies today, and next cycle switches to `policy-v4`. If expected answers change, create a **new label/dataset version** or maintain reproducible change history.

Never silently edit `expectedFacts` on `REFUND-001` inside the same snapshot and compare an old baseline against a new candidate, because the two runs used **two different ground truths**.

### 7.4. Regression Datasets Differ from Production Samples

- **Regression/held-out dataset:** pre-selected, clearly labeled snapshot used for version comparisons.
- **Production sample:** live requests sampled by policy, often with delayed or missing labels. Store `samplingPolicyVersion`, sampling probability or stratification, and unreviewed counts.

Never extrapolate PASS rates from a sample selected because it "showed error signals" to an overall production PASS rate without accounting for sampling bias.

## 8. RAG: Store Corpus, Index, and Transformation Chain

Recording only `retrievalTopK=5` is not enough to reproduce RAG. Outcomes depend on many components:

~~~mermaid
flowchart LR
    A["Corpus snapshot"] --> B["Chunker<br/>size / overlap"]
    B --> C["Embedding model"]
    C --> D["Vector index"]
    Q["Question"] --> R["Query rewrite / embedding"]
    D --> S["Retriever + filters"]
    R --> S
    S --> T["Rerank / context assembly"]
    T --> U["ChatModel"]
    U --> V["Answer"]
~~~

### 8.1. RAG Metadata Matrix

| Component | Fields to Store | Hard to Diagnose If Missing |
| --- | --- | --- |
| Corpus | `corpusVersion`, source IDs, effective dates | Outdated vs. current documents |
| Chunking | Chunk size/overlap, splitter version, preprocessing | Missing evidence snippets |
| Embeddings | Provider/model ID, dimensions, options | Incompatible vectors |
| Index | Snapshot/rebuild ID, index schema, vector store config | Search results shift |
| Query transform | Rewrite prompt/version, query filters | Actual query differs from input |
| Retrieval | `topK`, similarity threshold, filter policy, search type | Missing or mixed sources |
| Reranking | Reranker model/version, limit | Context ordering changes |
| Context assembly | Document selection, order, token budget, formatting | Evidence truncated before generation |
| Citation | Citation generation policy, source ID mapping | Cited source does not support claims |

These fields are not mandatory Spring AI APIs. They describe quality-affecting factors and should be captured from the **actual configuration** of the project's pipeline.

### 8.2. Run Config and Per-Retrieval Evidence Are Not Identical

The manifest may specify `topK=5`. Yet an individual attempt must store:

~~~json
{
  "caseId": "REFUND-001",
  "attemptId": "run-candidate-REFUND-001-1",
  "retrieval": {
    "requestedTopK": 5,
    "returnedDocumentIds": [
      "policy-v2#refund",
      "policy-v3#refund",
      "faq-billing"
    ],
    "effectiveContextDocumentIds": [
      "policy-v3#refund",
      "faq-billing"
    ],
    "usedFilterVersion": "policy-current-v2"
  }
}
~~~

In this example, the retriever returned 3 documents and context assembly used 2. To score `retrievalHit@k`, inspect retriever output; to score groundedness, you need the actual context received by the model, not just document IDs.

### 8.3. Data Freshness Is a Quality Parameter

A corpus may be rebuilt daily; the same `index-latest` name yesterday and today may not hold identical contents. For rigorous evaluation, store an immutable snapshot or content digest/version rather than just `latest`.

If live sources are queried directly and cannot be fully snapshotted, the report must state query-time reproducibility limits.

## 9. Tool Calling and Memory: Configurations Must Also Be Stored

A common mistake when comparing two runs is focusing on the model and prompt while overlooking tool schema versions or memory policies.

### 9.1. Tool Calling

Record:

- Names of tools exposed to the model.
- Tool description/schema version and `tool choice` policy.
- Backend/API version, environment, fixtures, or initial state snapshot.
- Authentication, authorization, confirmation requirements, and idempotency policies.
- Timeouts, retries, max tool rounds, and error caps.
- How tool results are returned to the model and how outputs/errors are logged.

Manifest example:

~~~yaml
toolCalling:
  catalogVersion: tools-v3
  exposedTools:
    - getOrderStatus
    - calculateShippingFee
  schemaRef: "artifacts/tools/tools-v3.json"
  fixtureVersion: order-fixtures-v2
  authorizationPolicyVersion: order-access-v4
  maxToolRounds: 3
~~~

For state-mutating tools like `refundOrder`, never run against real production without safety controls. Use test doubles or sandboxes and assert backend postconditions. **Prompts/evaluators cannot replace transaction safeguards.**

### 9.2. Memory Advisors

When evaluating multi-turn conversations, record:

- Memory advisor/policy version.
- How conversation/session IDs are scoped.
- History turn window or summarization strategy.
- Read/write/expiration rules and cross-case reset rules.
- Ordering of memory alongside RAG context in the prompt.
- User and environment isolation policies.

Two concurrent cases must never accidentally share a conversation ID and cross-contaminate answers. For multi-turn tests within a single case, maintain turn ordering while still running independent cases in parallel.

### 9.3. Tools and Memory Are Independent Sources of Change

If the model reports an incorrect order status:

- The tool backend might have returned stale data.
- The model might have skipped calling the tool.
- Memory might have injected an order status from a prior turn.
- The tool result might be right, yet the prompt misinterpreted it.
- Access permissions might have been misapplied.

If only requested model and prompt version are saved, isolating the cause is very hard. The run manifest paired with attempt/tool/memory evidence provides the basis for localization.

## 10. Evaluators and Rubrics Are Also Versioned

Scoring results are not immutable truths. In Spring AI, evaluators such as `RelevancyEvaluator` and `FactCheckingEvaluator` assist semantic evaluation. When using an LLM-as-a-judge, verdicts depend on the judge model, judge prompt, rubric, and inputs fed to the judge.

### 10.1. Which Fields Should Be Recorded?

| Field | Meaning |
| --- | --- |
| `evaluatorId`/`evaluatorVersion` | Scorer type/version |
| `rubricVersion` | PASS/FAIL criteria and failure definitions |
| `judgeModelProvider`/`judgeModelId` | Model used for scoring, if any |
| `judgePromptVersion` | Judge instruction template |
| `judgeParameters` | Judge sampling/format/timeout/retry settings |
| `referenceSourceVersion` | Authoritative source for factual correctness |
| `inputEvidenceRefs` | Which answer/context the judge inspected |
| `humanReviewPolicyVersion` | When domain experts verify |
| `resultSchemaVersion` | Verdict structure and score scale |

A `passRate` from `judge-v1` cannot be directly compared in absolute terms with `judge-v2` if their rubrics or strictness differ. You can re-run both judges over the same fixed set of answers/evidence to measure scoring shift.

### 10.2. Scoring Relevance and Groundedness with the Right Data

- **Relevance:** compare question and actual answer.
- **Groundedness:** actual answer and **effective context** received by the model.
- **Factual correctness:** actual answer and verified reference facts/documents.
- **Retrieval metric:** relevant document IDs/labels and actual retrieved results.
- **Tool correctness:** expected tool, actual tool events, and backend state when needed.

`FactCheckingEvaluator` relies on the supplied context to verify answer support; it **does not inherently know the latest policy if the context lacks the authoritative source**. Always interpret results relative to specific inputs and rubrics.

### 10.3. Verdict Statuses

An evaluation system should distinguish:

- `PASS`: sufficient evidence and criterion satisfied.
- `FAIL`: sufficient evidence and criterion not satisfied.
- `NOT_EVALUATED`: missing evidence, evaluator timeout/error, or unlabeled.
- `NOT_APPLICABLE`: metric does not apply to the case.
- `EXECUTION_ERROR`: pipeline failed to produce a valid response to score.

Never treat `NOT_EVALUATED` as PASS. When comparing runs, report both evaluated and unevaluated counts; if evaluator behavior differed between runs, overall scores can skew even when the application did not change.

## 11. Operational Config: Concurrency, Timeouts, Retries, Quotas, and Budgets

When evaluating both quality **and** latency/cost, execution conditions are part of the experiment.

| Parameter | Why Store It |
| --- | --- |
| `maxInFlightCases` | Affects load, rate limits, and latency |
| `maxProviderConcurrentCalls` | Caps simultaneous model calls |
| RPM/TPM budget | 429s or throttling can slow down a batch |
| Model/tool/evaluator timeouts | Determines technical completion rate |
| Retry strategy/backoff | Impacts request count, latency, and cost |
| Batch deadline | Separates completed runs from aborted runs |
| Region/endpoint | Can affect latency and availability |
| Cache policy/version | Can affect token billing and response time |
| Sampling config | Affects case selection and scoring/telemetry rates |
| Runtime/build | Java/Spring AI/SDK code, container, dependencies |

### 11.1. Batch Runs with Bounded Concurrency

A 200-case batch running at `maxInFlight=4` behaves differently from the same dataset at `maxInFlight=32` under tight provider quotas. At 32, many cases may hit 429s/timeouts or retries; comparing p95 against 4 and blaming the prompt for making the app slow is invalid.

When comparing baseline and candidate, maintain equivalent load conditions or explicitly disclose differences. If account-wide limits are shared with other jobs, note external load where observable.

### 11.2. Manifest Does Not Replace Retry Events

The manifest may state `maxAttempts=3`, yet attempt evidence must record whether retries actually occurred, why, and how many times. A request producing a correct answer after 3 retries achieves quality PASS, yet incurs higher cost and latency than one passing on the first attempt.

Never merge technical failures and quality failures into a single status.

### 11.3. Pricing Tables Are Versioned Data

To calculate token-based model cost:

\[
\text{Cost} =
\frac{\text{inputTokens}\times\text{priceInputPerMillion}}{10^6}
+
\frac{\text{outputTokens}\times\text{priceOutputPerMillion}}{10^6}.
\]

Example with **hypothetical pricing** of 2 USD per million input tokens and 8 USD per million output tokens: 2,000 input and 500 output tokens give an estimated cost of:

\[
\frac{2000\times2+500\times8}{10^6}=0.008\;\mathrm{USD}.
\]

To keep calculations reproducible, store the **rate table and effective date**, separating answer generation cost from evaluator cost. Actual charges may also depend on embeddings, reranking, caching, tools, infrastructure, and provider billing rules.

## 12. Java: Immutable Manifest Structure and JSON Serialization

This Java 17+ example uses Jackson and `JavaTimeModule`, commonly usable in Spring Boot applications once the corresponding dependencies are declared. Its goal is to **model records and write a manifest once**, rather than automatically extracting every default from Spring AI.

### 12.1. Declaring Typed Records

~~~java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;

public final class EvaluationRunSchema {

    public record PromptConfig(
            String templateId,
            String templateVersion,
            String templateDigest) {}

    public record ModelConfig(
            String provider,
            String requestedModelId,
            Double temperature,
            Double topP,
            Integer maxOutputTokens) {}

    public record DataConfig(
            String datasetId,
            String datasetVersion,
            String datasetDigest,
            String corpusVersion,
            String indexVersion) {}

    public record EvaluationConfig(
            String rubricVersion,
            String judgeVersion) {}

    public record ExecutionConfig(
            int maxInFlight,
            int maxAttempts,
            long perCallTimeoutMs) {}

    public record RunManifest(
            String schemaVersion,
            String runId,
            Instant createdAt,
            String environment,
            String applicationBuild,
            PromptConfig prompt,
            ModelConfig model,
            DataConfig data,
            EvaluationConfig evaluation,
            ExecutionConfig execution,
            Map<String, String> safeExtra) {

        public RunManifest {
            Objects.requireNonNull(runId, "runId");
            Objects.requireNonNull(createdAt, "createdAt");
            Objects.requireNonNull(prompt, "prompt");
            Objects.requireNonNull(model, "model");
            Objects.requireNonNull(data, "data");
            Objects.requireNonNull(evaluation, "evaluation");
            Objects.requireNonNull(execution, "execution");

            // Never use arbitrary untrusted input as a file/directory name.
            if (!runId.matches("[A-Za-z0-9_-]+")) {
                throw new IllegalArgumentException("Invalid runId");
            }
            if (execution.maxInFlight() < 1
                    || execution.maxAttempts() < 1) {
                throw new IllegalArgumentException("Invalid execution limits");
            }

            safeExtra = safeExtra == null
                    ? Map.of() : Map.copyOf(safeExtra);
        }
    }

    private EvaluationRunSchema() {}
}
~~~

`safeExtra` should contain only vetted, bounded metadata; **never** put API keys, raw prompts, usernames, or passwords in it. Strongly typed records reduce field typos and make schema reviews straightforward.

### 12.2. Writing JSON Without Overwriting Existing Manifests

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class RunManifestWriter {

    private final ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule());

    public Path writeNew(
            Path runDirectory,
            EvaluationRunSchema.RunManifest manifest)
            throws IOException {

        Files.createDirectories(runDirectory);

        Path output = runDirectory.resolve("run-manifest.json");

        // CREATE_NEW refuses to overwrite if the file already exists.
        try (OutputStream stream = Files.newOutputStream(
                output,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {

            mapper.writerWithDefaultPrettyPrinter()
                    .writeValue(stream, manifest);
        }

        return output;
    }
}
~~~

This snippet illustrates **overwrite protection**, though it is not yet crash-safe production persistence: if the process dies mid-write, the file could be truncated. A complete design writes to a temp file in the same directory, flushes/syncs appropriately, atomically renames where supported by the filesystem, handles `FileAlreadyExistsException`, and validates the manifest after writing.

Never automatically modify a manifest already linked to historical verdicts. When a misconfiguration is discovered, save a **new run** or an audited amendment event, preserving the historical record to explain differences.

### 12.3. Creating an Illustrative Manifest Instance

~~~java
import java.time.Instant;
import java.util.Map;

EvaluationRunSchema.RunManifest manifest =
        new EvaluationRunSchema.RunManifest(
                "run-manifest-v1",
                "policy_eval_candidate_v4",
                Instant.parse("2026-05-18T09:00:00Z"),
                "staging",
                "build-2481",
                new EvaluationRunSchema.PromptConfig(
                        "policy-answer", "v4", "sha256-from-artifact-store"),
                new EvaluationRunSchema.ModelConfig(
                        "example-provider", "model-stable", 0.2, 0.9, 512),
                new EvaluationRunSchema.DataConfig(
                        "policy-eval", "v3",
                        "sha256-from-dataset-snapshot",
                        "policy-v3", "index-v3"),
                new EvaluationRunSchema.EvaluationConfig(
                        "policy-rubric-v3", "judge-v2"),
                new EvaluationRunSchema.ExecutionConfig(
                        4, 2, 25000),
                Map.of("task", "policy-rag"));
~~~

In a real project, **compute digests from the stored artifact bytes**, rather than using illustrative strings like `sha256-from-artifact-store` as valid digests. Likewise, record resolved fields from actual application configuration; never hand-fill expected values and treat them as observed results.

## 13. Snapshots and Content Digests: How to Detect Hidden Changes?

A tag like `v1` is just a team-assigned label. To detect when a file is modified without bumping its tag, use a **content digest**.

### 13.1. Java Example Computing SHA-256 for an Artifact File

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ArtifactDigest {

    public static String sha256(Path file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");

            try (InputStream raw = Files.newInputStream(file);
                 DigestInputStream input =
                         new DigestInputStream(raw, digest)) {

                byte[] buffer = new byte[8192];
                while (input.read(buffer) != -1) {
                    // DigestInputStream updates the digest as bytes are read.
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    private ArtifactDigest() {}
}
~~~

When saving the manifest, record `algorithm=SHA-256` alongside the actual digest value and a reference to the artifact. On re-runs, read the artifact, recompute its digest, and verify it matches.

### 13.2. What Are the Limitations of Digests?

- A file hash does not guarantee **label quality** or source accuracy.
- Matching hashes do not guarantee external dynamic dependencies (providers, databases, tools) remained unchanged.
- Without canonical JSON serialization, semantically identical structures can yield different bytes; choose canonicalization or hash the **exact artifact bytes**.
- Mutable object storage paths remain risky; pin by version ID/snapshot and enforce immutability policies.
- Never treat a digest as a substitute for inspecting content. For fact-checking cases, reviewers still need authorized access to source contents.

### 13.3. Which Artifacts Need Integrity Checks First?

Prioritize:

1. Datasets and label sources.
2. Prompt templates and rubric/judge prompts.
3. Tool schemas, document source snapshots, and index metadata.
4. Pipeline configs and test fixtures that directly affect outputs.
5. Verdict/metrics reports after run completion when auditing is needed.

You do not need to hash every span or every individual token. Choose the evidence granularity appropriate to comparison goals and storage costs.

## 14. Linking the Manifest with Attempts, Verdicts, and Traces

A run may contain 100 cases, and a case may be repeated 3 times. Within each attempt, the model may be called across multiple turns.

### 14.1. Attempt Record

~~~json
{
  "runId": "policy_eval_candidate_v4",
  "caseId": "REFUND-001",
  "attemptId": "candidate_v4_REFUND-001_rep1",
  "repeatIndex": 1,
  "startedAt": "2026-05-18T09:01:14Z",
  "endedAt": "2026-05-18T09:01:16Z",
  "effectiveConfigRef": "run-manifest:policy_eval_candidate_v4",
  "actualRetrievedDocumentIds": [
    "policy-v3#refund"
  ],
  "effectiveContextRefs": [
    "secure-context-ref-01"
  ],
  "modelCallIds": ["model-call-001"],
  "toolCallIds": [],
  "answerRef": "secure-answer-ref-01",
  "technicalStatus": "COMPLETED",
  "traceId": "trace-id-if-observed"
}
~~~

Trace/evidence IDs are illustrative. In a real system, record `traceId` only when emitted by tracing, and never invent an ID and treat it as exported.

### 14.2. Verdict Record

~~~json
{
  "evaluationId": "candidate_v4_REFUND-001_groundedness_judge2",
  "attemptId": "candidate_v4_REFUND-001_rep1",
  "metric": "groundedness",
  "status": "PASS",
  "rubricVersion": "policy-rubric-v3",
  "judgeVersion": "judge-v2",
  "evidenceRefs": [
    "secure-context-ref-01",
    "secure-answer-ref-01"
  ],
  "feedback": "Key claims are supported by the provided context."
}
~~~

**A manifest is not itself a verdict.** The manifest records how the application was configured; the verdict records rubric conclusions on execution evidence. Diagnosis requires inspecting all three.

### 14.3. Linking Keys Table

| Key | Data Owner | Purpose |
| --- | --- | --- |
| `runId` | Run manifest | Groups the same experiment batch |
| `caseId` | Dataset | Looks up scenario expectations |
| `attemptId` | Execution evidence | Joins answer/context/tools with scores |
| `modelCallId` | Model usage events | Counts calls, tokens, and latency |
| `toolCallId` | Tool events | Checks tool name, args/status, side effects |
| `evaluationId` | Verdicts | Prevents overwriting multiple scoring passes |
| `traceId`/`spanId` | Tracing | Diagnoses request timing and errors |
| `artifactDigest` | Artifact store | Verifies exact snapshot used |

Do not use `caseId` in place of `attemptId`: the same case can have multiple runs with different outputs. Nor use `traceId` as the sole case ID, since traces can be sampled or a workflow can span multiple traces.

## 15. Storage Model and Manifest Freeze Workflow

An example per-run directory layout:

~~~text
evaluation-artifacts/
└── policy_eval_candidate_v4/
    ├── run-manifest.json
    ├── artifact-index.json
    ├── case-attempts.jsonl
    ├── model-calls.jsonl
    ├── tool-events.jsonl
    ├── evaluator-verdicts.jsonl
    ├── metrics-summary.json
    └── completion-summary.json
~~~

This is an **organizational suggestion**, not a directory generated automatically by Spring AI. Records containing sensitive data can reside in a separate store, with JSONL files holding only references.

### 15.1. Writing Workflow Across the Run Lifecycle

~~~mermaid
flowchart TD
    A["Create run ID + resolve config"] --> B["Snapshot / pin artifacts"]
    B --> C["Compute digests + validate manifest"]
    C --> D["Write new manifest without overwrite"]
    D --> E["Execute cases with attempt IDs"]
    E --> F["Record evidence + usage + trace refs"]
    F --> G["Score metrics + save verdicts"]
    G --> H["Aggregate and record run status"]
    H --> I["Close run / save completion summary"]
    I --> J["Compare baseline + candidate"]
~~~

**Configuration manifests should be frozen before execution begins.** If unexpected runtime events occur, such as provider failover or a model alias shift detected mid-run, record them in **observed events or the run completion summary** rather than silently mutating the original desired config.

### 15.2. Run Status Is Not Pass Rate

A run may end in:

- `COMPLETED`: every case reached a terminal execution outcome per the contract.
- `PARTIAL`: some cases were unprocessed or their results were not persisted.
- `FAILED`: the batch could not finish due to critical runner/infrastructure errors.
- `CANCELLED`: stopped deliberately.

Simultaneously, quality results can contain many `PASS`, `FAIL`, and `NOT_EVALUATED` verdicts. A `COMPLETED` run does **not** mean 100% of answers passed quality checks.

### 15.3. Restrictions on Editing a Locked Manifest

If post-run discoveries require supplemental information, create an addendum record containing:

- `runId` and a reference key to the original manifest.
- Timestamp of discovery.
- Amended or appended fields.
- Reason and verification source.
- Creating user or job.
- New report/metadata version.

This lets readers distinguish declared configuration at run time from later corrections. Never rewrite history silently.

## 16. Using Manifests for Fair Baseline vs. Candidate Comparisons

The goal of versioning is not storing metadata for decoration; it answers **which change actually caused the difference**.

### 16.1. Example Comparing Two Runs

| Configuration | Baseline | Candidate |
| --- | --- | --- |
| Dataset | `policy-eval-v3` | `policy-eval-v3` |
| Reference facts | `policy-v3` | `policy-v3` |
| Prompt template | `prompt-v4` | `prompt-v5` |
| Model/provider | `model-A` | `model-A` |
| Corpus/index | `index-v3` | `index-v3` |
| Retrieval `topK` | 5 | 5 |
| Tool schema | `tools-v2` | `tools-v2` |
| Judge/rubric | `judge-v2 / rubric-v3` | `judge-v2 / rubric-v3` |
| maxInFlight | 4 | 4 |
| Provider quota regime | Same hypothetical contract | Same hypothetical contract |

If only `prompt-v4 → prompt-v5` changed, attributing score differences to the prompt has stronger grounding, **though still not absolute proof** due to output stochasticity, provider model aliases, or runtime variance.

### 16.2. Hypothetical Results

On the same 100 cases scored under one rubric:

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| Relevance PASS | 92/100 | 95/100 |
| Groundedness PASS | 96/100 | 93/100 |
| Factual correctness PASS | 94/100 | 93/100 |
| Tool contract tests | 100/100 | 100/100 |
| p95 latency | 2.1 s | 2.7 s |
| Average input tokens | 1,200 | 1,850 |
| Estimated model cost/request | 0.004 USD | 0.005 USD |

Numbers are for analysis practice only. The candidate improved relevance, yet groundedness/factual correctness dropped while latency and tokens increased. Do not ship merely because an "overall score is higher" if critical gates fail.

### 16.3. Check Configuration Diffs Before Reading Scores

A comparison workflow should proceed in order:

1. Check whether `schemaVersion` across both manifests is compatible.
2. Compare `datasetVersion` and snapshot digests; not just names.
3. Compare authoritative sources and effective dates.
4. Compare provider/model IDs, resolved options, and available revision info.
5. Compare prompt template digests and advisor chains.
6. Compare corpus/index/embedding/chunking/retrieval settings.
7. Compare tools, memory policies, and fixtures.
8. Compare rubrics, judges, reference sources, and metric formulas.
9. Compare concurrency, retries, timeouts, region/load, and key environment variables.
10. Only then compare **per-case verdicts**, sample sizes, traces, tokens, latency, and cost.

If two manifests differ across many fields, the report should state "multiple factors changed simultaneously" and avoid attributing results to a single factor.

### 16.4. Dataset and Evaluator Changes Require Dedicated Comparisons

If a reference case changed from "30 days" to "14 days" due to a policy update, the old baseline and new candidate were scored against **two different ground truths**. For a fair comparison, re-run both application versions against the new dataset/source snapshot where feasible and safe.

If the judge changed from `judge-v1` to `judge-v2`, take the **same saved outputs/evidence** and score them with both judges to isolate scoring drift; you do not need to re-run the generation model purely to separate judge impact, provided evidence is sufficient.

## 17. Manifests Combined with Observability: Finding Root Causes of Regressions

Suppose factual correctness drops after a release. The manifest reveals which components changed; observability shows which components a specific request traversed, how long each took, and where failures occurred.

### 17.1. Signals to Link Together

| Signal | Source | Meaning |
| --- | --- | --- |
| `runId`, `releaseVersion` | Manifest and deployment metadata | Scopes the version |
| `caseId`, `attemptId` | Test harness | Identifies the failing case |
| Retrieved docs/context refs | RAG evidence | Distinguishes retrieval vs. generation faults |
| Tool events/status | Dispatcher/backend | Verifies exact action and permissions |
| `traceId`, span durations | Tracing | Exposes slow steps, retries, timeouts |
| Token usage/model call count | Provider usage | Explains long contexts, costs |
| Verdict/rubric/judge | Evaluation results | Names failed criterion and scoring method |
| Cost table version | Pricing metadata | Recomputes costs accurately for the period |

### 17.2. Investigation Example

After a prompt change, a policy case answers "30 days". The run manifest shows `corpusVersion=policy-v3`, yet attempt evidence shows the retriever returned `policy-v2#refund`. This points to inspecting the **index snapshot/filter**, rather than concluding the model erred purely from text.

Conversely, if attempt evidence shows `policy-v3` was inside effective context yet the model still said 30 days, investigation shifts toward the **prompt, model, or evidence utilization**.

Traces can reveal slow VectorStore queries or model retries; they aid performance diagnosis yet **do not score content quality**. An HTTP 200 call can finish very fast and still fail factual correctness.

### 17.3. Signs of Insufficient Evidence

If effective context was not stored, groundedness for an attempt cannot be verified solely from `corpusVersion`. If the provider did not return usage, exact token counts cannot be claimed by guessing. If trace sampling dropped a request, record `traceUnavailable` or equivalent.

In every case, **missing metadata must never be replaced with guessed values** to force a conclusion in the report.

## 18. Security and Governance of Configuration Data

Manifests may appear to be harmless metadata, yet they can expose sensitive information if designed carelessly.

### 18.1. Never Store Secrets

Strictly never write into a manifest:

- API keys, bearer tokens, passwords, database credentials.
- Connection strings containing usernames/passwords.
- Auth headers or tool outputs containing session tokens.
- Encryption keys or secrets used for request signing.

You may record a **managed secret identifier** or `secretConfigVersion` per policy, never the actual secret value. Directly hashing a low-entropy secret is also not a safe default.

### 18.2. Raw Prompts and Test Data

Effective prompts may contain:

- User personal information.
- Internal RAG documents.
- Transaction states/tool responses.
- Conversation history and copyrighted content.

Store template versions, content digests, and permissioned references. If raw evidence must be retained for re-scoring, use a separate encrypted, access-controlled store with retention limits and deletion workflows. Never put raw prompts or `userId` into Prometheus metric labels due to data exposure and high cardinality.

### 18.3. Retention Lifecycle and Auditing

Define:

1. Who can read manifests and evidence?
2. Which datasets/reference sources are permitted?
3. What are retention periods for run manifests, raw answers, and traces?
4. When source labels are corrected, is there an audit trail and new version?
5. Is sharing data with an external LLM judge permitted?
6. Must data be sanitized before promoting production failures into a regression dataset?

Separate configuration-management permissions from raw-content viewing permissions where needed. **A technically complete manifest does not imply all its contents may be publicly exposed.**

## 19. Integrating into CI/CD and Release Workflows

A run manifest is an input to the release gate, not merely an appendix to a report.

### 19.1. Suggested Flow

~~~text
Commit / configuration change
  → resolve build + prompt/model/pipeline versions
  → select immutable dataset snapshot and rubric
  → create runId and manifest
  → run evaluation cases with attempt IDs
  → collect actual answer/context/tool evidence
  → compute verdicts and operational metrics
  → validate gate and compare baseline
  → store immutable report + links
  → approve / reject candidate
~~~

If a run is canceled mid-way, the manifest still exists with `status=PARTIAL` or `FAILED`. Never report a release gate as PASS when mandatory cases were not executed or scored.

### 19.2. Illustrative Release Gate

~~~yaml
releaseGate:
  requiredManifestSchema: run-manifest-v1
  requireDatasetSnapshotDigest: true
  requirePromptArtifactVersion: true
  requireJudgeAndRubricVersions: true
  criticalFunctionalTests: must-pass
  quality:
    groundednessPassRate: ">= 0.95"
    factualCorrectnessPassRate: ">= 0.98"
    criticalCases: must-pass
  operations:
    p95LatencyMs: "<= 2500"
    technicalErrorRate: "<= 0.01"
  statusRequirements:
    incompleteCriticalAttempts: 0
    notEvaluatedCriticalCases: 0
~~~

These are **hypothetical thresholds**, not Spring AI defaults. Real criteria must reflect risk tolerance, dataset/label reliability, and production load. In particular, tool authorization failures can never be compensated by high relevance scores.

### 19.3. Minimum Handoff Artifacts

A solid handoff package typically includes:

- Run manifest with resolved config and snapshot links.
- Dataset ID/version and digest.
- Prompt/rubric/judge artifact refs and digests as needed.
- Attempts/results with complete statuses.
- Quality report by group, sample size, and failures.
- Metrics/traces/usage/cost summary with measurement methodology.
- List of new regression cases and release decision.

## 20. Hands-On Exercise: Recording Configuration and Diagnosing Score Drops

**Scenario:** a Spring AI chatbot querying hypothetical refund policies via RAG, with a `getOrderStatus` tool to read order status. The team is preparing to test a new prompt and adjust `top-k`.

### Part A — Creating the Baseline Manifest

1. Select a 20-case dataset covering reference facts, current sources, missing-source cases, and tool cases.
2. Record `datasetVersion`, prompt template version, model/provider, model options, corpus/index, top-k, tool schema, rubric, and judge.
3. Record code/build version, environment, and concurrency/timeout/retry settings.
4. Snapshot the dataset and prompt, computing real digests from the artifacts.
5. Generate a new `runId` and save `run-manifest.json` using non-overwriting writes.

**Output:** a manifest with at least 15 essential fields, containing zero secrets.

### Part B — Running and Saving Attempt Evidence

Run all 20 cases; each case requires an `attemptId` and actual answer. For RAG cases, save retrieved document IDs and effective context refs. For tool cases, save tool name/args/status/postconditions where applicable. Record tokens, duration, and trace ID when real tracing exists.

**Output:** `REFUND-001` can be traced from case to answer, context, and model call of the exact attempt.

### Part C — Single-Change Candidate

Change only the prompt template from `prompt-v4` to `prompt-v5`, keeping dataset, model, index, judge, rubric, and load as identical as possible. Create a new run, new manifest, and new results. Use a diff table to verify which fields changed.

**Output:** report listing PASS→FAIL and FAIL→PASS cases, along with analysis caveats due to model stochasticity.

### Part D — Multi-Variable Candidate

Simultaneously change `top-k=3 → 5` and the corpus snapshot. Run a new evaluation and observe groundedness, factual correctness, tokens, and p95. Explain why quality changes cannot be attributed solely to `top-k`.

**Output:** configuration comparison report noting confounding factors and a controlled re-test plan.

### Part E — Changing the Judge Without Re-Running the Model

If answers and effective context were saved sufficiently, create a new rubric/judge version, re-score the same attempt evidence, and compare verdicts. Separate "score changed due to judge" from "score changed due to model" and save a new `evaluationId`.

**Output:** two verdict sets referencing the same attempt, differing in `judgeVersion`/`rubricVersion`.

### Part F — Checking Cost and Latency

Aggregate token usage, cost under the hypothetical rate card, and p95 latency from an appropriate distribution. Separate answer generation cost from scoring cost. Where usage or traces are missing, state the limitation rather than inventing fake data.

**Output:** table showing quality, technical completion, latency, and cost per run.

### Acceptance Checklist

- [ ] Each run has a unique `runId`, schemaVersion, and timestamp.
- [ ] Dataset snapshot and reference labels have immutable versions/digests.
- [ ] Prompt template version and advisor/context impacts are recorded.
- [ ] Model/provider, resolved options, and revision limitations are documented.
- [ ] RAG corpus/index/chunker/embedding/retrieval parameters are stored when applicable.
- [ ] Tool schema, fixtures, authorization, and memory policies are recorded if used.
- [ ] Evaluator/rubric/judge versions are stored.
- [ ] Concurrency, timeouts, retries, and load parameters are in the manifest.
- [ ] Manifest is never overwritten post-run; completion summary is saved at the end.
- [ ] Attempt evidence and verdicts correctly join `runId`/`caseId`/`attemptId`.
- [ ] No secrets or out-of-scope raw sensitive data are stored.
- [ ] Baseline/candidate comparison checks config compatibility before comparing scores.
- [ ] Quality scores are never conflated with HTTP success, latency, or cost.
- [ ] Cases lacking evidence or encountering judge errors are clearly marked `NOT_EVALUATED`.

### Self-Check Questions

1. Why is recording only prompt and model names insufficient to reproduce an evaluation run?
2. What is the difference between desired, resolved, and observed configuration?
3. When `promptVersion` stays the same yet the template's SHA-256 changes, what must the team investigate?
4. Why can the same `corpusVersion` with a different index snapshot produce different RAG results?
5. If an answer faithfully follows retrieved documents yet violates current policy, which manifest and attempt evidence fields prove what happened?
6. Should 3 runs of the same case share one `attemptId`? Why or why not?
7. When a provider updates a model alias without changing its name, what should be recorded and what reproducibility limits remain?
8. If a new judge gives higher scores on the exact same answer/context, is that enough evidence to claim the prompt improved?
9. Why must concurrency and quota settings be recorded when comparing p95 latency?
10. Should `API_KEY`, raw tool arguments, or full prompts be stored inside `run-manifest.json`?
11. When a provider does not return token usage, is it acceptable to record "estimated" tokens as official usage figures?
12. If a run finishes only 90/100 cases, why must it not be marked `status=COMPLETED` and reported with a quality pass rate over all 100 cases?
13. When prompt, top-k, and embedding model all change at once, what is an appropriate way to conclude what drove improvements?
14. Does re-scoring the same attempt with a new judge change the trace, latency, or retrieval results of the original execution?

## 21. Summary

**Storing configuration for every run** is the foundation for turning Spring AI evaluation into a verifiable, comparable process rather than a collection of context-free scores. An **immutable run manifest** must identify the dataset and authoritative sources, prompt templates and context assembly, model/provider and parameters, RAG corpus/index/retrieval, tool/memory configuration, evaluator/rubric, and execution conditions.

However, a manifest only states **how the system was configured**. To know what actually happened, it must link to `attemptId`, retrieved/effective context, model/tool calls, answers, usage, and traces. To know how well requirements were met, verdicts need rubric/judge versions and source evidence. Together, the three layers **manifest → execution evidence → evaluation result** enable accurate investigation whenever quality, tokens, cost, or latency shift across prompt, model, and pipeline versions.

### References

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Java — MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)
