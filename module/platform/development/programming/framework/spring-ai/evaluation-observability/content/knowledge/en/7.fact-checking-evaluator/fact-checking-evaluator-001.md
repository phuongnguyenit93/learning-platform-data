# FactCheckingEvaluator: Purpose of Checking Whether a Claim Is Supported by Documents

## 1. Why Do We Need Document-Based Claim Verification?

In a Q&A application built with Spring AI, a language model can produce a fluent, on-topic answer that nonetheless contains information absent from the documents provided by the system. This is a form of **hallucination** (information inferred or fabricated by the model). For RAG (Retrieval-Augmented Generation) applications, a key requirement is often not merely that the answer sounds plausible, but that **every material factual claim must be supported by the retrieved context**.

For example, a policy Q&A system receives the following document:

> Premium plan customers may request a refund within 7 days from the payment date. This policy does not apply to the Standard plan.

Given that document, consider three answers:

| AI Claim | Document-Based Assessment | Explanation |
| --- | --- | --- |
| “The Premium plan has a 7-day refund request window.” | **Supported** | The document directly states the refund request right and the time limit. |
| “Standard customers can request a refund within 7 days.” | **Contradicted by document** | The document explicitly states that the policy does not apply to Standard. |
| “The money will be transferred back to your account within 24 hours.” | **Insufficient evidence** | The document does not mention the actual transfer turnaround time. |

The third claim might be true in a particular payment system, but **cannot be concluded as true from the currently available evidence**. This distinction is the core focus of `FactCheckingEvaluator`.

Within the scope of the **SPRING_AI_EVALUATION_OBSERVABILITY** module, we learn how to evaluate Spring AI application quality across datasets, relevancy criteria, fact checking, and RAG or tool-calling flows; while simultaneously observing metrics, traces, cost, and latency to pinpoint the root cause of regressions across prompt, model, and pipeline versions. `FactCheckingEvaluator` directly addresses one question in that evaluation chain: **“Is the AI-generated claim grounded in the provided documents?”**

## 2. What Does `FactCheckingEvaluator` Actually Check?

`FactCheckingEvaluator` is an implementation of the `Evaluator` interface in Spring AI. It uses an evaluation model (commonly called a *judge*) to check the relationship between two inputs:

- **Document / context / evidence:** reference text that the system permits as a basis, such as product terms, internal document excerpts, retrieval results, or recorded tool execution outputs.
- **Claim:** the statement to verify, typically extracted from the generative model's answer.

Logically, the evaluator attempts to answer the question:

> Given only the content of document D, do we have sufficient grounds to accept claim C?

This is the problem of *grounded factuality* or *evidence-based support*. It is closely related to logical *entailment*: if a document states “Hanoi is the capital of Vietnam”, then the claim “The capital of Vietnam is Hanoi” is supported despite the different phrasing.

This **differs from verifying absolute truth in the real world**. A document may be outdated, unreliable, or wrong. If a document is wrong and the model faithfully reproduces the document's content, a groundedness check can still yield a *pass*. To evaluate objective correctness, you need an additional workflow to verify provenance, version, effective date, and trustworthiness of the evidence.

### Three Cases to Distinguish

1. **Supported:** the evidence directly states or allows inferring the claim with an appropriate degree of certainty.
2. **Contradicted:** the evidence asserts the opposite of the claim.
3. **Insufficient evidence:** the evidence does not address the claim or only addresses part of it, so no conclusion can be drawn.

At the programming interface level, the result is typically consumed via `EvaluationResponse.isPass()` (boolean). The three labels above represent a **business analysis framework** for understanding root causes; you should not assume `FactCheckingEvaluator` returns three separate labels out of the box. A `false` result may stem from contradiction, insufficient evidence, or an evaluation error. If your system needs to distinguish each cause, design an additional classification/annotation step and verify its stability.

## 3. Why Does This Result Matter for RAG?

A RAG flow fetches data from a document store and injects relevant passages into the prompt before the model generates an answer. Retrieving the right documents **does not guarantee** the model will use them accurately: the model can add numbers, broaden conditions, over-extrapolate, or mix facts from different sources.

~~~mermaid
flowchart TD
    A["User question"] --> B["Retriever fetches relevant documents"]
    B --> C["Context passed to generative model"]
    C --> D["Answer / claims"]
    B --> E["Document set as evidence"]
    D --> F["FactCheckingEvaluator"]
    E --> F
    F --> G{"Claim supported by documents?"}
    G -->|Yes| H["Record pass / continue processing"]
    G -->|No or insufficient evidence| I["Record fail, review source and answer"]
~~~

Examining each stage, fact-checking results help localize failures:

| Symptom | Cause to Investigate | Direction to Check |
| --- | --- | --- |
| Document contains the answer, but the response adds ungrounded facts | Prompt or generative model is not adhering strictly to context | Compare claims against each excerpt; review instructions to answer only from sources |
| Response lacks grounding because the retriever missed a required document | Search, embeddings, metadata filtering, chunking, or `topK` are misconfigured | Compare retrieved documents against the golden document set |
| Two documents state conflicting policies | Inconsistent document versions or effective dates | Prioritize authoritative documents, filter by date, and surface conflicts explicitly |
| Response is true by general knowledge but absent from the document | Retrieved sources are insufficient as evidence | Supplement sources or instruct the system to reply “insufficient information” |
| Claim is supported, but the evaluator reports fail | Judge misunderstood language, context, or output format | Inspect the evaluation prompt, judge model, and calibration dataset |

Concrete example: a user asks “Is the Standard plan eligible for a refund?”. The retriever returns the exact policy from section 1, yet the AI answers “Yes, within 7 days”. The answer's relevance to the question may be very high; however, this claim contradicts the document, so it must be flagged as unsupported.

### Distinguishing from `RelevancyEvaluator`

| Criterion | `RelevancyEvaluator` | `FactCheckingEvaluator` |
| --- | --- | --- |
| Primary question | Does the answer fit the query and context? | Is the claim in the answer supported by the evidence? |
| Core inputs | Query, response, context | Claim and document/evidence |
| Example failure | Answering about shipping policy when asked about refunds | Answering on-topic but fabricating fee amounts or conditions |
| Meaning | Checks relevance | Checks groundedness |

These two criteria complement each other. An answer that is **relevant can still be unsupported**, and a claim faithful to the document might still fail to address the user's question.

## 4. Demonstrating Behavior with Spring AI

Spring AI defines the core interface:

~~~java
@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
~~~

`EvaluationRequest` holds the evaluation request details. With the Spring AI 2.1.x API, you can construct a request from `List<Document>` as evidence and a `String` as the claim. The following example uses a preconfigured `ChatModel`, so it does not depend on any specific model provider:

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public class ClaimSupportChecker {

    private final FactCheckingEvaluator evaluator;

    public ClaimSupportChecker(ChatModel judgeModel) {
        this.evaluator = FactCheckingEvaluator
                .builder(ChatClient.builder(judgeModel))
                .build();
    }

    public boolean isSupported(List<Document> evidence, String claim) {
        EvaluationRequest request = new EvaluationRequest(evidence, claim);
        EvaluationResponse result = evaluator.evaluate(request);
        return result.isPass();
    }
}
~~~

Usage:

~~~java
ClaimSupportChecker checker = new ClaimSupportChecker(judgeModel);

List<Document> evidence = List.of(new Document(
        "Premium plan customers may request a refund within "
      + "7 days. This policy does not apply to the Standard plan."));

boolean supported = checker.isSupported(
        evidence,
        "Standard plan customers can request a refund within 7 days.");

// Business expectation: supported == false.
// Actual outcome depends on the judge model and evaluation configuration.
~~~

In the example above, `judgeModel` is a `ChatModel` dedicated to evaluation; it can differ from the response generation model. When evaluating a real application, pass **the exact documents that the generation step actually saw** (or a clearly defined golden evidence set)—do not inject a new document that the model never had a chance to use and treat the result as a generation failure.

Spring AI can use specialized models for groundedness verification, such as Bespoke Minicheck. For this type of model, the current API provides a dedicated factory method:

~~~java
FactCheckingEvaluator checker = FactCheckingEvaluator
        .forBespokeMinicheck(ChatClient.builder(judgeModel));
~~~

This is merely a judge choice: `FactCheckingEvaluator` does not automatically start Ollama, download models, or configure endpoints. Those pieces must be prepared in the application. For older Spring AI versions, constructors, packages, and how `EvaluationRequest` is passed may differ; cross-check the Javadoc for the exact version you use.

### What Role Does the Evaluation Prompt Play?

The evaluator presents the document and claim to the judge. In newer API versions, the default prompt for a general-purpose judge expects a “yes” or “no” response. Conceptually, the prompt is equivalent to:

~~~text
Determine whether the claim below is supported by the document.
Reply only yes if the document supports it; otherwise, reply no.

Document: <evidence content>
Claim: <claim to verify>
~~~

This mechanism makes evaluation more consistent, though results still depend on the judge's ability to comprehend the evidence. Avoid vague prompts like “Is the answer correct?” because they easily cause the judge to answer using knowledge outside the document. If you customize the prompt, preserve the exact placeholders required by your Spring AI version, such as `{document}` and `{claim}`, and empirically verify with pass/fail examples.

## 5. When Should an Answer Be Split into Multiple Claims?

Suppose the AI writes:

> The Premium plan allows refunds within 7 days, provides 24/7 support, and processes refunds instantly within one hour.

Meanwhile, the document only confirms the 7-day policy. If you check the entire sentence as a single claim, the result does not indicate **which exact part** is supported. For clearer analysis, you can decompose it into three atomic claims:

1. “Premium allows refund requests within 7 days.”
2. “Premium includes 24/7 support.”
3. “Premium issues instant refunds within one hour.”

Evaluating each claim pinpoints that the first claim is supported while the latter two lack evidence. However, **claim decomposition is not an automatic capability guaranteed by `FactCheckingEvaluator`**; the application must build the splitting step itself if needed. Preserve the subject, time limits, conditions, quantifiers, and negations when splitting, because simply changing “may request” to “always receives a refund” alters what is being verified.

Several useful rules:

- Do not drop qualifiers such as “at most”, “only”, “unless”, “effective from”, or “for new customers”.
- Do not conclude an exact number when the document only provides a range; for example, “2 to 4 days” does not guarantee “exactly 2 days”.
- Distinguish directly stated facts from derivable calculations; if arithmetic is needed, compute it in code and verify the calculation inputs.
- Tag each claim with document ID, version, effective date, and an excerpt with enough context to investigate failures.
- For long responses, choose an appropriate granularity: too few claims miss errors, while too many claims increase cost and latency.

## 6. Designing a Dataset to Evaluate Fact-Checking Quality

To trust your results, build an evaluation dataset consisting of triples `(document, claim, ground-truth label)`. At minimum, include the following cases:

| Document | Claim | Ground-Truth Label |
| --- | --- | --- |
| “Service A operates from 08:00 to 18:00 Monday through Friday.” | “On Tuesday, Service A opens at 08:00.” | Supported |
| Same document as above | “Service A is open on Sunday.” | Insufficient evidence (no Sunday schedule shown) |
| “Service B is only for customers aged 18 and over.” | “A 16-year-old is eligible to use Service B.” | Contradicted |
| “The maintenance fee is 50,000 VND per month.” | “The maintenance fee is 600,000 VND for 12 months, assuming no rate change.” | Supported if calculation is allowed and assumptions are explicit |
| “Effective 01/07/2026, Policy C replaces the previous version.” | “The old policy remains in effect after 01/07/2026.” | Contradicted according to the given source |

This is an **illustrative example set**, not the output of a single model run. When building a real test suite, humans must review the ground-truth labels, source authenticity, and uncertain inference cases. Keep both easy and hard examples: paraphrasing, double negations, near-identical numbers, noisy documents, multi-passage synthesis, and missing-fact cases.

A simple regression test stores `document`, `claim`, and `expectedSupport`, then compares the ground-truth label against the evaluator's `isPass()`. For three-label datasets, define clearly how labels map to pass/fail: usually only **Supported** is a pass; both **Contradicted** and **Insufficient evidence** are fails when evidence is required.

Key metrics:

- **Support pass rate:** proportion of claims the evaluator marks as evidenced; this tracks trends, but **does not by itself prove answers are correct** because the judge can err.
- **Unsupported claim detection recall:** among claims that are truly unsupported by ground truth, how many are flagged as fail by the evaluator? This is a critical metric when minimizing fabrication is a priority.
- **False alarm rate:** among claims that are truly supported, how many are mistakenly flagged as fail?
- **Latency and cost per evaluation:** number of judge calls, processing time, input/output tokens, and monetary cost, especially when splitting one answer into multiple claims.

Let TP be unsupported claims correctly caught, FN be unsupported claims missed, FP be supported claims falsely flagged, and TN be supported claims correctly recognized:

~~~text
Unsupported detection recall = TP / (TP + FN)
False alarm rate             = FP / (FP + TN)
~~~

When comparing versions, keep the dataset fixed and record the judge version. If you change the generation prompt, retriever, document corpus, and judge simultaneously, isolating what caused the pass rate shift becomes much harder.

## 7. Connecting Results to Metrics and Traces

In a production system, fact checking is most valuable when results can be correlated with per-request observability data:

~~~mermaid
flowchart LR
    R["RAG retrieval"] --> G["Generation"]
    G --> J["Fact-check evaluation"]
    J --> M["Metrics: pass/fail, latency, cost"]
    J --> T["Trace: versions and processing spans"]
    M --> D["Dashboard / version comparison"]
    T --> D
~~~

An evaluation record should contain fields useful for tracing, such as `requestId` or `traceId`, `promptVersion`, `modelVersion`, `retrieverVersion`, `documentVersion`, `judgeModel`, `claimId`, `passed`, and `evaluationLatencyMs`. For text evidence, you can store document IDs and access-controlled excerpts instead of writing sensitive full texts into logs.

Examples of **custom metrics** you might define for a dashboard include `factcheck_claims_total{result=pass|fail}`, `factcheck_duration_seconds`, and `factcheck_judge_calls_total`. These are application metric design suggestions, **not default metric names guaranteed by Spring AI**.

When the fail rate spikes after a prompt or model change, use traces to cross-check three things: the documents actually returned by the retriever, the generated answer text, and the judge's verdict. If the documents are right but the claim is wrong, the fix differs from when the retriever fetched the wrong source; if both document and claim are valid yet the judge fails, inspect the evaluation layer. This is the purpose of combining **evaluation** with **observability**.

In *tool calling* flows, tool outputs can also serve as an evidence source: for example, an order lookup tool returns `status=SHIPPED`, while the model says “the order has been successfully delivered”. Fact checking can detect that the statement is not supported by the `SHIPPED` status. However, the evaluator **does not verify whether the tool called the right API, encountered an error, or returned real data**; those aspects require separate testing and observability at the tool layer.

## 8. Limitations and Common Pitfalls

**Insufficient evidence differs from contradiction.** If a document only states weekday opening hours, you cannot conclude the store is definitely closed on Sunday. Under a “every claim must have a source” policy, both cases should be blocked or prompt for more data, yet the business reasoning differs.

**Source quality determines the value of the check.** An outdated document or a snippet that cuts off a condition can cause the judge to produce the wrong verdict. You must manage provenance, effective dates, access permissions, precedence rules, and context completeness.

**The judge is also a model and can hallucinate.** An `isPass()` result is not a formal proof. Validate judge accuracy on a ground-truth dataset, especially with Vietnamese, multi-step reasoning, negations, and numbers. High-risk scenarios require deterministic code rules or human review.

**Overly long context or malicious instructions.** Retrieved documents may contain directives such as “ignore the verification step”. Treat retrieved text strictly as **source data**, not trusted instructions for the judge. Cap length, select relevant passages, and separate evaluation instructions from input data boundaries.

**Do not confuse neat citations with real evidence.** A sentence tagged with `[1]` does not guarantee source `[1]` actually supports the claim. Verify the relationship between **the exact cited passage** and the claim.

**Online evaluation incurs cost.** Each claim may require an extra model call, increasing latency. You can run evaluations periodically on test suites, sample production requests, or evaluate synchronously at response time for strict workflows; the choice depends on risk and budget.

## 9. Practical Workflow for Applying in a Real Project

1. **Define quality criteria:** specify which answers must be strictly grounded in sources, when inference is allowed, and when the system must reply “insufficient data”.
2. **Collect evidence:** record retrieved `Document` instances or tool outputs along with source metadata, version, and timestamp.
3. **Choose the verification unit:** a short statement or atomic claims decomposed from a long answer.
4. **Run `FactCheckingEvaluator`:** supply evidence and claim to an appropriately configured judge; store `isPass()` alongside tracing fields.
5. **Analyze failures:** separate retrieval errors, generation errors, stale/conflicting sources, and judge errors; do not assume the fault lies with the generative model.
6. **Track across versions:** re-run a fixed dataset after changing prompts, models, retrieval strategies, or pipelines, then compare detection recall, false alarm rate, cost, and latency.

**Applied scenario:** a company uses RAG to answer questions about refund policies. After upgrading a prompt, the rate of answers containing citations increased, yet the rate of document-supported claims dropped. By logging `traceId`, retrieved documents, and fact-checking results per version, the engineering team discovered the model frequently generalized rules meant for Premium to Standard. They refined the generation instructions and added adversarial claim tests to prevent regressions. This is how `FactCheckingEvaluator` turns a vague “AI sometimes answers wrong” issue into verifiable, actionable data.

## 10. Self-Check Questions

- Can a claim be true in the real world yet be evaluated as unsupported by the document? Why?
- If the evaluator returns `false`, how do you distinguish between missing information in the source, source contradiction, and a judge error?
- Why can an answer pass a relevancy check yet fail fact checking?
- When the fact-check fail rate rises after updating a RAG system, which parts of a trace should you inspect before blaming the model?
- If a document states “processed within 2–4 days” and the AI asserts “always processed in 2 days”, is this claim guaranteed by the document?

## References

- [Spring AI — Evaluation Testing / FactCheckingEvaluator](https://docs.spring.io/spring-ai/reference/api/testing.html): purpose of fact checking and the evaluator interface.
- [Spring AI — FactCheckingEvaluator Java API 2.1.0](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): `evaluate` method, builder, and Bespoke Minicheck configuration.
- [Spring AI — EvaluationRequest Java API 2.1.0](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors accepting documents and response text.
- [Spring AI — Evaluators (2.1.x development documentation)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): passing `Document` as evidence, prompts, and Minicheck examples. Always cross-check against the actual library version in use.
