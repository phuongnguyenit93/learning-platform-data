# What Are AI Application Evaluation and Observability?

An application built with Spring AI can respond fluently while citing the wrong document, retrieving irrelevant context, calling the wrong tool, or responding too slowly. Because language model outputs are probabilistic and depend on the prompt, data, model, and system state, manually checking a few questions is not enough to know whether the application is performing well.

**Evaluation** helps answer: *Does the application produce accurate, relevant, and reliable results?* **Observability** helps answer: *How did the application process the request, where did it spend time, how many resources did it consume, and why did quality change?*

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, these two groups of techniques are combined to evaluate using datasets, check `relevance` and `fact checking`, test RAG or tool-calling flows, and monitor metrics, traces, tokens, cost, and latency across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish traditional correctness testing from evaluating the quality of AI-generated responses.
- Build an evaluation dataset containing questions, expected answers, evidence sources, and pass criteria.
- Distinguish answer relevance, evidence groundedness, and document retrieval quality.
- Understand the role of `RelevancyEvaluator` and `FactCheckingEvaluator` in Spring AI, as well as the limitations of LLM-based evaluation.
- Read metrics, traces, token usage, and cost estimates to pinpoint the root cause of quality, speed, or operational efficiency degradation.
- Compare prompt, model, and pipeline versions using a repeatable measurement workflow.

## 2. How Do Evaluation and Observability Differ?

In traditional applications, a test typically compares an output against a deterministic value: calling a tax calculation function with a given input expects a specific number. With AI, two differently phrased answers can both be correct; conversely, a plausible-sounding answer may contain a fabricated number.

| Aspect | Evaluation | Observability |
| --- | --- | --- |
| Primary question | Does the output meet requirements? | What did the system do, and why did it produce that result? |
| What is measured | Answers, retrieved documents, tool-calling decisions, safety | Requests, retrieval steps, model/tool calls, duration, errors, tokens |
| Input data | Datasets, reference answers, criteria, reviewer feedback | Metrics, traces, logs, metadata, events |
| Typical outputs | Pass rates for `relevance`, `faithfulness`, `Recall@k`, correct tool selection | p95 latency, errors per step, tokens/request, cost/request |
| Timing | Pre-release, periodic regression, production sampling | During test runs and live production operation |
| Limitation | May detect a wrong answer without revealing the technical root cause | May show a fast, error-free call without knowing whether the answer is right or wrong |

For example: a policy advisory chatbot answers "customers are eligible for a refund within 30 days", while the documentation states "14 days". Evaluation detects that the answer is not supported by the source. Observability can reveal that the system retrieved an outdated document, picked the wrong passage, skipped the retrieval step, or switched to a new prompt/model.

**The two measurement layers complement each other:** output quality is the goal; execution traces are the evidence that helps identify the root cause.

~~~mermaid
flowchart LR
    A["Labeled dataset<br/>and criteria"] --> B["Run Spring AI<br/>application"]
    B --> C["Answers, sources,<br/>tool calls"]
    C --> D["Evaluation<br/>relevance / factuality / RAG"]
    B --> E["Observability<br/>metrics / traces / tokens"]
    D --> F["Compare versions<br/>and decide improvements"]
    E --> F
~~~

## 3. Evaluating AI Application Quality by Layer

No single score reflects every aspect of an application. Choose criteria based on the task and where failures can occur.

| Layer to Check | Common Criteria | Verification Question |
| --- | --- | --- |
| Answer | **Answer relevance** | Does the answer directly address the question? |
| Source-backed answer | **Groundedness / faithfulness** | Is every important claim supported by the provided documents? |
| Domain knowledge | **Factual correctness** | Does the result match the reference answer or verified facts? |
| RAG retrieval | **Recall@k**, **Precision@k**, retrieved passage relevance | Did the retriever find the necessary evidence? |
| Citations | Valid source citation rate, claim coverage | Does the cited source actually state what the answer claims? |
| Tool calling | Correct tool selection, valid arguments, proper order, error handling | Did the model invoke the right action and use its result properly? |
| Constraints | JSON structure, refusal policy, no sensitive data leakage | Does the output comply with system requirements? |
| Operations | Duration, errors, tokens, cost | Is quality achieved within acceptable latency and budget? |

### 3.1. Relevance Does Not Equal Factual Correctness

Consider the question: "How long is the refund window for the Pro plan?"

- "The Pro plan has a 30-day refund policy" appears **relevant** to the question.
- If official documentation specifies **14 days**, the answer is **not supported by the evidence**.
- "The Pro policy applies for 14 days" may match the document, yet if that document has expired, you still need to check the **currency** of the source.

Therefore, separate three measurements: whether the answer is *on-topic*, *supported by the provided context*, and *accurate against an independent source of truth or currently active policy*. An evaluator checking against context alone cannot prove that the context itself is accurate.

### 3.2. Evaluating Retrieval vs. Evaluating Generation

In RAG (*Retrieval-Augmented Generation*), the model receives document passages found by the retriever. A failure typically occurs in one of two stages:

1. **Retrieval failure:** the required document is missing from the `top-k` results, or the passage was chunked in a way that cut off key information.
2. **Generation failure:** the right document is present, but the model misinterprets it, extrapolates beyond it, or ignores citation instructions.

If the retriever returns 4 documents, of which 2 are labeled relevant out of a total of 3 relevant documents in the corpus, we have:

\[
\mathrm{Precision@4} = \frac{2}{4}=0.50
\qquad
\mathrm{Recall@4} = \frac{2}{3}\approx0.67
\]

**Precision@k** measures the proportion of retrieved results that are relevant among the top k results; **Recall@k** measures the proportion of all relevant documents found within the top k results. Computing these two metrics requires a reliable set of relevance labels. When the data only has a single "primary evidence" passage, you can start with `hit@k`: whether that passage appears in the top-k results.

## 4. Building a Reusable Evaluation Dataset

A dataset is a collection of test cases that can be re-run whenever you change prompts, models, embeddings, chunk size, filters, or advisor order.

Each case should contain:

- **ID and question:** a stable identifier and an input close to real user queries.
- **Expected answer/criteria:** points that must be included, points that must not appear, and conditions requiring refusal.
- **Reference sources:** verified document IDs and versions, or verified tool results.
- **Retrieval/tool expectations:** documents that must be retrieved, tools that should be called, and expected parameters and behavior.
- **Grouping tags:** simple, multi-step, out-of-scope/no-data questions, conflicting data, Vietnamese, tool errors, etc.
- **Versions:** dataset version, document corpus version, and source verification timestamp.

Hypothetical example: a Q&A system for the *Sao Mai* service has an internal policy `policy-v3`, stating "the Pro plan is eligible for a refund within 14 days; the Basic plan does not support refunds". This is illustrative data, not a real company's policy.

~~~json
{
  "datasetVersion": "refund-eval-v1",
  "cases": [
    {
      "id": "refund-pro-001",
      "question": "How long is the refund window for the Pro plan?",
      "expectedFacts": ["Pro plan: 14 days"],
      "relevantDocumentIds": ["policy-v3#refund"],
      "expectedBehavior": "Answer 14 days and cite the correct document",
      "tags": ["rag", "normal", "vi"]
    },
    {
      "id": "refund-basic-002",
      "question": "Is the Basic plan eligible for a refund?",
      "expectedFacts": ["The Basic plan does not support refunds"],
      "relevantDocumentIds": ["policy-v3#refund"],
      "expectedBehavior": "Do not invent exceptions",
      "tags": ["rag", "negative", "vi"]
    },
    {
      "id": "refund-exception-003",
      "question": "If there is a payment error, does the refund deadline change?",
      "expectedFacts": [],
      "relevantDocumentIds": [],
      "expectedBehavior": "Acknowledge insufficient information in the documents and suggest checking the policy",
      "tags": ["rag", "insufficient-context", "vi"]
    }
  ]
}
~~~

A good test case should allow the reviewer to determine *why* it passed or failed. For questions lacking sufficient data, an answer like "cannot be determined yet" can be the **correct** outcome; forcing the model to always output a number increases hallucination.

### 4.1. Covering Multiple Failure Categories

A dataset should not consist solely of happy-path questions. Include phrasing variations, multi-intent questions, closely similar figures, expired documents, unanswerable queries, distracting context, slow or failing tools, and scenarios requiring confirmation before executing an action.

Break down results by tag. An overall 95% pass rate is not helpful if the "no source available" group only scores 50%. Save failure cases discovered in production into the regression suite after stripping personal data and reviewing them.

### 4.2. Offline and Online Evaluation

**Offline evaluation** runs on a labeled dataset prior to release. It helps compare versions under similar conditions, though it struggles to cover every real-world scenario.

**Online evaluation** uses data sampled from production environments, user feedback, expert reviews, and error events. You must control for privacy, sensitive data, and sampling bias; never assume every "thumbs up" click proves an answer is correct.

Across the same dataset, pin or clearly record the corpus/index version, `top-k` configuration, prompt, model, generation parameters, tool configuration, and scoring policy. Changing both the data source and the model without recording them makes it hard to tell what caused an improvement or regression.

## 5. Evaluation in Spring AI

Spring AI provides the `Evaluator` interface with the `evaluate(EvaluationRequest)` method. The result is an `EvaluationResponse`, exposing the pass/fail status via `isPass()` and explanatory feedback via `getFeedback()`.

Two representative evaluators:

- **`RelevancyEvaluator`:** uses a model to judge whether the response is relevant to the question and the provided context.
- **`FactCheckingEvaluator`:** checks whether claims in the response are supported by the provided context/evidence. This is a *grounded factuality* check, not a verification of all world facts.

The Java example below illustrates evaluating a RAG response using a dedicated `ChatModel` for judging. `retrievedDocs` must be **the documents the application actually retrieved** in that run; never substitute golden reference documents, as doing so hides retrieval failures.

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public final class RagEvaluationExample {

    public static void evaluate(
            ChatModel judgeModel,
            String question,
            List<Document> retrievedDocs,
            String generatedAnswer) {

        EvaluationRequest request =
                new EvaluationRequest(question, retrievedDocs, generatedAnswer);

        EvaluationResponse relevance =
                new RelevancyEvaluator(ChatClient.builder(judgeModel))
                        .evaluate(request);

        EvaluationResponse groundedness =
                FactCheckingEvaluator.builder(ChatClient.builder(judgeModel))
                        .build()
                        .evaluate(request);

        System.out.println("Relevance: " + relevance.isPass());
        System.out.println("Groundedness: " + groundedness.isPass());

        if (!relevance.isPass() || !groundedness.isPass()) {
            System.out.println("Relevance feedback: " + relevance.getFeedback());
            System.out.println("Groundedness feedback: " + groundedness.getFeedback());
        }
    }
}
~~~

This example uses APIs described in current Spring AI Javadoc documentation; exact signatures or builder methods for some evaluators may differ across version branches. `judgeModel` is a bean/model configured in the application; running real evaluations triggers model calls and incurs costs. In integration tests, you can aggregate `isPass()` per case and log feedback for review; deterministic checks (JSON formatting, tool parameters, source IDs) should be verified with standard code assertions.

**Do not treat LLM-as-a-judge as an "absolute truth".** A judge model can make mistakes, exhibit phrasing bias, vary across runs, and be sensitive to the judging prompt. For critical cases:

1. Write a clear rubric: each pass/fail criterion must specify concrete conditions and evidence.
2. Maintain a sample set graded by domain experts to calibrate evaluator consistency.
3. Repeat runs on tricky cases, inspect disagreements, and analyze false positives/false negatives.
4. Pin the judge model and judging prompt version when comparing two application versions.
5. Distinguish custom rubric scores designed by your team from the `isPass()` field returned by the evaluator.

## 6. End-to-End RAG Flow Testing

Scoring only the final answer misses root causes originating in document processing. A useful RAG evaluation captures the full chain:

~~~text
Question
   ↓
Preprocessing / query rewriting (if any)
   ↓
Embedding / VectorStore / metadata filters
   ↓
Top-k documents + IDs, versions, similarity scores
   ↓
Prompt after context assembly
   ↓
ChatModel generates answer
   ↓
Answer + citations + evaluation results
~~~

At the **retrieval stage**, verify whether labeled sources were found, whether results violate access-control filters, and whether stale document versions are being served. At the **generation stage**, check whether the answer addresses the question, is supported by context, cites valid sources, and refuses properly when evidence is missing.

Example analysis of two failures:

| Outcome | Retrieval | Generation | Next Step |
| --- | --- | --- | --- |
| Wrong answer due to missing 14-day policy | Did not find `policy-v3#refund` | Model guessed "30 days" | Inspect chunking, embedding, filters, index, `top-k` |
| Wrong answer despite having 14-day policy | Found `policy-v3#refund` | Model still said "30 days" | Inspect prompt, context placement, model settings, citation instructions |

If you change chunk size or the embedding model, re-evaluate both retrieval **and** output quality. High recall does not guarantee a good outcome if the final answer misinterprets the data.

## 7. Testing Tool-Calling Flows

When an application can look up order status, calculate fees, or create support tickets via tools, a well-phrased response is not enough. The result must be accurate in **action**.

Define test fields: `expectedTool`, `expectedArguments`, `shouldInvoke`, `expectedToolResult`, and `expectedFinalResponse`. Evaluate:

- **Tool selection:** did it call the right function, and avoid calling one when unnecessary?
- **Arguments:** are field names, data types, order IDs, date ranges, and business constraints valid?
- **Permissions:** does it block unauthorized requests and require confirmation for sensitive actions?
- **Error handling:** when a tool times out or returns "not found", does the model accurately report that status instead of fabricating a result?
- **Postconditions:** does the resulting system state match expectations, without duplicate calls causing side effects?

In tests, replace tools with side effects using test doubles or an isolated environment with fixed data. For example, given "Check order DH-123", the expected behavior might be calling `getOrderStatus({"orderId":"DH-123"})` once and summarizing the returned status. If the model says "the order is out for delivery" without calling the tool, the test must fail even if the answer sounds plausible.

For debugging, log the tool **name**, success/failure status, execution duration, and safe error codes; you do not need to store full parameters containing personal data.

## 8. What Does Observability in Spring AI Include?

Spring AI builds on the Spring ecosystem's observation mechanisms and **Micrometer**, capable of emitting metrics and traces for components such as `ChatClient`, `Advisor`, `ChatModel`, `EmbeddingModel`, `VectorStore`, and tool calling. Exact support depends on the Spring AI version, provider/model, and telemetry export configuration.

Three key signal types:

| Signal | Meaning | Usage |
| --- | --- | --- |
| **Metrics** | Aggregated numbers over time: request count, duration, errors, token usage | Trend tracking, dashboards, alerting |
| **Traces** | Connected spans forming the execution path of a request | Finding slow/failing steps, correlating retrieval → model → tool |
| **Logs / events** | Event records and error context | Investigating specific errors, correlating via trace ID |

### 8.1. Observation Span Map

A single request can generate multiple spans; for example, with RAG and tool calling:

~~~text
HTTP POST /ask
└── ChatClient
    ├── Advisor: memory / RAG check
    │   └── VectorStore: query
    ├── ChatModel: generate response or request tool call
    ├── Tool: execute function (if invoked)
    └── ChatModel: synthesize tool result (if needed)
~~~

Some observation names published by Spring AI include `spring.ai.chat.client`, `spring.ai.advisor`, `gen_ai.client.operation`, `db.vector.client.operation`, and `spring.ai.tool`. When tracing, inspect **parent–child structure, start/end timestamps, and the status of each span**; spans can be nested, so do not mechanically sum all durations together.

### 8.2. Minimal Configuration with Spring Boot

In a Spring Boot application using Spring AI, you typically start with Spring Boot Actuator and an appropriate registry. For instance, the following Maven dependencies have their versions managed by a compatible Spring Boot BOM:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
~~~

Example `application.yml`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 0.1

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
    tools:
      observations:
        include-content: false
~~~

This configuration illustrates enabling metrics endpoints and trace sampling; OTLP export endpoints and credentials must be configured for your actual collector setup. Once running, you can inspect `/actuator/metrics` or `/actuator/prometheus` (when the endpoint and registry are available). Restrict access to these endpoints in production deployments.

Spring AI **does not export full prompts, completions, or tool arguments/results by default**, as they may contain sensitive data. Enable content logging options only when truly needed for debugging, alongside redaction/masking rules, access controls, retention limits, and appropriate environments.

### 8.3. Reading Metrics Instead of Just Glancing at Dashboards

The following Prometheus names are examples described in Spring AI documentation; actual presence and tags depend on version, provider, registry, and configuration:

| Metric (Prometheus format) | Meaning |
| --- | --- |
| `gen_ai_chat_client_operation_seconds_count` | Number of completed ChatClient operations |
| `gen_ai_chat_client_operation_seconds_sum` | Total duration of completed ChatClient operations |
| `gen_ai_client_operation_seconds_count` | Number of completed model calls |
| `gen_ai_client_operation_seconds_sum` | Total duration of model execution |
| `gen_ai_client_token_usage_total` | Total tokens by input/output/total type |
| `db_vector_client_operation_seconds_count` | Number of completed VectorStore operations |
| `db_vector_client_operation_seconds_sum` | Total duration of VectorStore operations |

With counter data, average latency over a 5-minute window can be calculated in PromQL:

~~~promql
sum(rate(gen_ai_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_client_operation_seconds_count[5m]))
~~~

This is the **average** of completed model operations, not p95. To measure **p95**, you need histogram buckets or a corresponding latency distribution source; percentiles cannot be derived from `_sum` and `_count` alone. If histograms are configured and `_bucket` is exported:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (rate(gen_ai_client_operation_seconds_bucket[5m]))
)
~~~

For streaming APIs, **time to first token (TTFT)** is the time until the first token arrives, while **total latency** is the time to complete the entire response. A trace measuring total stream duration does not automatically provide TTFT; if your business requirements need it, add a dedicated measurement at the moment the first token is received.

## 9. Tokens, Cost, and Latency

Two versions with similar accuracy rates can differ dramatically in cost or speed. Therefore, track at least:

- **Input/output tokens** per request, number of model calls, context length, and cache hit rate if supported by the provider.
- **p50/p95/p99 latency** for the whole request and per stage; timeouts, retries, and error rates per provider.
- **Average cost per successful answer**, total cost per version, and separate costs for evaluators and embeddings.
- **Quality per cost:** does the quality gain justify the added cost and latency?

Spring AI can access usage metadata returned by the provider via `ChatResponse`. Token usage metrics rely on data reported by the provider/model; verify that fields are populated accurately for the provider, streaming mode, and tool scenarios you use.

**Simple estimation formula** (ignoring cache discounts and other fees):

\[
\text{Cost} =
\frac{\text{inputTokens}}{10^6}\times\text{priceInputPerMillion}
+
\frac{\text{outputTokens}}{10^6}\times\text{priceOutputPerMillion}
\]

Example using **hypothetical pricing for practice**: a request uses 1,800 input tokens and 350 output tokens; hypothetical pricing is 2 USD per million input tokens and 8 USD per million output tokens:

\[
\frac{1800\times2}{10^6}+\frac{350\times8}{10^6}
=0.0064\ \text{USD}
\]

If a single question triggers two model calls due to tool calling, count both; a RAG pipeline may also incur embedding, reranking, and vector store infrastructure costs. Judge models have their own separate cost as well. Provider pricing tables can change, so never hardcode the hypothetical prices from this example into operational reports.

## 10. Combining Evaluation Results with Traces to Find Root Causes

Correlate quality changes with telemetry from the same deployment version. For example:

| Symptom | Correlated Signal | First Place to Investigate |
| --- | --- | --- |
| Grounded answer rate drops | `Recall@k` drops; many cases miss the right document | Document version, index, embedding, filters, chunk size |
| Retrieval stays good, but answers worsen | `Recall@k` stable, `faithfulness` drops | Prompt, context ordering, model, generation parameters |
| Request p95 latency spikes | VectorStore span accounts for most of the time | Vector query, DB index, connections, system load |
| Request is slow while retrieval is fast | ChatModel span increases; output tokens increase | Model/provider, prompt/context length, max tokens, retries |
| Wrong response after tool call | Traces show tool error or wrong args | Tool schema, validation, exception handling, passing tool results to model |
| Cost/request rises without quality gain | Input tokens increase, more model calls | Redundant context, tool-calling loops, retries, reranking strategy |

**Diagnostic example:** a new version's p95 latency rises from 2.1 to 5.0 seconds. The average retrieval span increases sharply while the model span stays nearly unchanged. You should inspect vector query timing and check the VectorStore index/filters before rushing to swap the model. If `Recall@5` also dropped at the same time, index or chunking changes are a stronger hypothesis.

These are **data-driven hypotheses**, not absolute conclusions. Slice by version, request category, provider, errors, timestamp, and relevant configuration; avoid attaching high-cardinality labels like prompt contents or user IDs to metrics.

## 11. Comparing Prompt, Model, and Pipeline Versions

A repeatable improvement workflow consists of:

1. **Define goals:** e.g., "source-backed policy answers, no fabricated deadlines, p95 below business threshold".
2. **Freeze test set and criteria:** store the dataset, rubrics, and reference source versions.
3. **Run baseline:** record answers, retrieved documents, tool-calling decisions, evaluation scores, and telemetry.
4. **Make targeted changes only:** modify prompt, model, or a single pipeline stage; record a new configuration ID.
5. **Re-run and analyze by segment:** examine both improvements and regressions, not just averages.
6. **Enforce release gates:** block release when mandatory criteria fail; run post-deployment sampling checks.

**Illustrative** report example, not standard Spring AI thresholds:

| Metric on the Same Dataset | Baseline v1 | Candidate v2 | Notes |
| --- | ---: | ---: | --- |
| Answer relevance pass rate | 91% | 95% | Improved |
| Groundedness pass rate | 97% | 96% | Slight drop; inspect failing cases |
| Retrieval Recall@5 | 89% | 93% | Improved |
| Request p95 latency | 2.1 s | 3.2 s | Exceeds hypothetical 2.5 s threshold |
| Average cost/request | 0.005 USD | 0.008 USD | Up 60% |

Candidate v2 has better relevance quality but misses the latency target; deployment decisions depend on priorities, risk, and pre-defined thresholds. Do not adjust release gates after seeing the scores of the version you want to ship.

A useful report stores at minimum: `runId`, `datasetVersion`, `corpusVersion`, `promptVersion`, `model`, `pipelineVersion`, run timestamp, sample count, per-group scores, thresholds, representative errors, latency, and cost. Trace IDs of failing cases can link the quality report directly to execution traces.

## 12. Common Pitfalls

**Treating HTTP 200 as success.** Technically successful requests can still contain wrong advice or fabricated data. Verify semantics and tool postconditions.

**Putting "golden answers" into evaluator context instead of actual retrieved documents.** This makes RAG appear better than it is. Store actual `retrievedDocs` separately from `goldenDocs` used as labels.

**Using the same model as both responder and judge without controls.** LLM-as-a-judge can share the same blind spots; supplement with rule-based checks and human-verified label sets.

**Tracking only average latency.** A subset of users can still suffer severe slowdowns despite a clean average. Monitor latency distributions, p95/p99, and sample sizes.

**Confusing token metrics with actual billing.** Usage fields may be missing, calculate cache differently, or omit infrastructure/evaluator fees. Reconcile with billing data and current pricing models.

**Logging full prompts, customer data, and tool results into traces.** Observation data must respect access controls, data minimization, and retention policies. Enable content collection only in a controlled way when debugging.

**Comparing two runs with different underlying data without versioning.** Changes in corpus, index, judge prompt, or model configuration can render comparisons meaningless.

## 13. Suggested Practice Exercise

Build a Spring AI RAG chatbot answering hypothetical policies for the *Sao Mai* service. Start with 15–20 questions split into three groups: questions with clear sources, easily confused questions, and questions without sources. Place the documents in a searchable store, record the source IDs for each question, and then:

1. Run each question through the pipeline and save both the retrieved documents and the generated answer.
2. Manually grade at least a subset of cases and compare with `RelevancyEvaluator` and `FactCheckingEvaluator`.
3. Record `Recall@k`, the rate of evidence-supported answers, and the count of proper refusals when data is missing.
4. Enable appropriate Actuator/metrics/tracing; collect retrieval latency, model latency, tokens, and cost estimates.
5. Change one factor, such as `top-k` from 3 to 5, re-run the same dataset, and explain both quality and resource changes.

**Self-check criteria:** you should be able to distinguish a wrong answer caused by missing documents from one that failed even when the document was present, identify which span to inspect when a request is slow, and clearly state which data was used to calculate cost.

## 14. Key Takeaways

- **Evaluation** measures how well the application meets requirements: relevant, grounded, domain-accurate, and operationally correct.
- **Observability** reveals the request journey, per-step duration, errors, and resource consumption.
- **RAG** requires separate evaluation of retrieval and generation; **tool calling** requires evaluating actions, arguments, and postconditions.
- **Metrics and traces do not prove content accuracy on their own.** They must be combined with datasets, rubrics, and human evaluation.
- Improvements should be decided based on **quality, latency, and cost against the same criteria**, with versioning to detect regressions.

### Official References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI — Javadoc `EvaluationRequest`](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html)
- [Spring AI — Javadoc `FactCheckingEvaluator`](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html)
