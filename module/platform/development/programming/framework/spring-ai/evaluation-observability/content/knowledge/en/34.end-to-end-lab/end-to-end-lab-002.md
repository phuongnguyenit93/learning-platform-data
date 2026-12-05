# Running RelevancyEvaluator and FactCheckingEvaluator and Interpreting Results

> **Chapter:** End-to-End Lab  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to detect causes of degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the different aspects checked by Spring AI's two built-in evaluators.
2. Construct `EvaluationRequest` properly with the user question, retrieved context, and actual answer.
3. Initialize `RelevancyEvaluator` and `FactCheckingEvaluator` using `ChatClient.Builder`.
4. Run evaluators on each dataset case and read `isPass`, feedback, score, and metadata.
5. Decompose answers into atomic claims before fact-checking to pinpoint exact unsupported claims.
6. Distinguish supported, contradicted, and unsupported claims; understand the limits of boolean pass/fail results.
7. Interpret false positives/false negatives, inspect the judge model, and build repeatable regression tests.
8. Store evaluation results alongside dataset, corpus, prompt, model, pipeline version, usage, cost, and trace ID.

## 1. Two Evaluators Answer Two Different Questions

A RAG pipeline can produce an answer that sounds plausible yet is still wrong. We need multi-dimensional evaluation rather than just asking whether the model hit a keyword.

```mermaid
flowchart TD
    Q["User question"] --> R["Retriever"]
    R --> C["Retrieved context"]
    C --> G["Generator model"]
    Q --> G
    G --> A["Candidate answer"]
    Q --> E1["RelevancyEvaluator"]
    C --> E1
    A --> E1
    C --> E2["FactCheckingEvaluator"]
    A --> E2
    E1 --> V1["Relevant to query and context?"]
    E2 --> V2["Claim supported by context?"]
    V1 --> D["Human / rule-based review"]
    V2 --> D
```

| Evaluator | Core Question | Key Inputs | What It Cannot Prove Alone |
| --- | --- | --- | --- |
| `RelevancyEvaluator` | Is the answer relevant to the question and aligned with the supplied context? | User question, retrieved context, response | That all facts are correct, complete, and properly cited |
| `FactCheckingEvaluator` | Is the claim in the answer supported by the supplied document/context? | Document/context and claim | That the answer addresses user intent or includes all required facts |

The two evaluators complement each other. An answer can be on-topic yet get a number wrong; or it can state a claim true to the document without answering the user's question. Therefore, do not use a single evaluator to represent overall RAG quality.

### Placing Them Correctly in the Pipeline

- Use relevancy to check whether the answer addresses the question given the retrieved context.
- Use fact checking to verify each important factual claim against the exact context provided.
- Use required facts, forbidden claims, and expected action from the dataset to check completeness, false premises, and abstention behavior.
- Use human review for high-stakes cases or when the judge is uncertain.

## 2. Evaluator API in Spring AI

In Spring AI, `Evaluator` is an interface with an `evaluate(EvaluationRequest)` method returning an `EvaluationResponse`. `EvaluationRequest` carries the question, context, and response content. The two evaluators are implementations that use a chat model to produce a verdict.

Examples in this lesson follow the Spring AI **2.1.0** API:

- `Evaluator`, `EvaluationRequest`, and `EvaluationResponse` live in `org.springframework.ai.evaluation`.
- `RelevancyEvaluator` and `FactCheckingEvaluator` live in `org.springframework.ai.chat.evaluation`.
- Context is passed as a list of `Document`.

Package names and constructors have changed across major/minor lines. If your project uses Spring AI 1.x, check the Javadoc for your exact version rather than copying the 2.1.0 imports verbatim.

### Fields in EvaluationRequest

| Field | Content | Used For |
| --- | --- | --- |
| `userText` | Original user question | RelevancyEvaluator |
| `dataList` | List of retrieved documents/context | Both evaluators |
| `responseContent` | Answer or claim to evaluate | Both evaluators |

`RelevancyEvaluator` needs all three components to evaluate the relationship among question, answer, and context. `FactCheckingEvaluator` focuses on document and claim; it can use the two-argument constructor `EvaluationRequest(dataList, responseContent)`.

### EvaluationResponse

| Component | How to Read It |
| --- | --- |
| `isPass()` | Pass/fail verdict per the prompt and evaluator interpretation |
| `getFeedback()` | Short explanation from the judge |
| `getScore()` | Score if provided by the evaluator/version; interpret according to its contract |
| `getMetadata()` | Additional metadata from the evaluation |

`isPass` is not the probability that the answer is right. Do not interpret `true` as "100% accurate" or `false` as "definitely a hallucination". It is a verdict produced by a judge model from the supplied inputs and prompt.

## 3. Preparing Dependencies and Two Chat Clients

Evaluators call a chat model to act as a judge. You can use the same model as the generator in learning examples, but production systems should consider a dedicated judge model to reduce coupling between the answering model and the grading model.

Required starter dependencies:

- Spring AI chat model starter for the provider used as the judge.
- Spring AI evaluation API in the corresponding module for your project version.
- Jackson/JUnit if loading datasets and writing integration tests.

There is no single dependency coordinate for all providers; choose the starter matching your model and the Spring AI BOM/version pinned in the project.

### Configuring ChatClient.Builder

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.document.Document;
import org.springframework.ai.chat.model.ChatModel;
import java.util.List;

final class RagEvaluators {
    private final RelevancyEvaluator relevancy;
    private final FactCheckingEvaluator factChecking;

    RagEvaluators(ChatModel judgeModel) {
        this.relevancy = RelevancyEvaluator.builder()
                .chatClientBuilder(ChatClient.builder(judgeModel))
                .build();

        this.factChecking = FactCheckingEvaluator
                .builder(ChatClient.builder(judgeModel))
                .build();
    }

    EvaluationResponse evaluateRelevancy(
            String question, List<Document> context, String answer) {
        EvaluationRequest request =
                new EvaluationRequest(question, context, answer);
        return relevancy.evaluate(request);
    }

    EvaluationResponse evaluateClaim(
            List<Document> context, String claim) {
        EvaluationRequest request =
                new EvaluationRequest(context, claim);
        return factChecking.evaluate(request);
    }
}
```

This follows the builder API of Spring AI 2.1.x. `ChatClient.Builder` is mutable; if your application needs different advisors/default options for the two evaluators, create separate builders or configure each `ChatClient` separately. Do not let a shared configuration accidentally attach a retrieval advisor to a judge request.

### Using a Dedicated Judge Model

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class EvaluationConfiguration {

    @Bean
    RelevancyEvaluator relevancyEvaluator(
            @Qualifier("judgeChatModel") ChatModel judgeModel) {
        return RelevancyEvaluator.builder()
                .chatClientBuilder(ChatClient.builder(judgeModel))
                .build();
    }

    @Bean
    FactCheckingEvaluator factCheckingEvaluator(
            @Qualifier("factCheckChatModel") ChatModel factCheckModel) {
        return FactCheckingEvaluator
                .builder(ChatClient.builder(factCheckModel))
                .build();
    }
}
```

This example uses two model beans to illustrate selecting separate judges. In a real project, you can use the same model with separate client/configurations, or use a specialized fact-check model. Specific bean/provider configuration depends on your chosen starter.

## 4. What Does RelevancyEvaluator Do?

`RelevancyEvaluator` assesses whether the answer addresses the question and fits the provided context. The default prompt asks the judge to reply YES if the response fits the context for the query, and NO otherwise.

Three inputs must come from the same execution:

1. The original question asked by the user.
2. The documents actually placed into context by the retriever.
3. The actual answer produced by the generator.

Do not substitute the entire corpus or gold evidence for the retrieved context when scoring generated output. Doing so would judge the answer against information the model may never have seen.

### Example with the travel-policy-rag Dataset

Suppose case TRAVEL-002 asks about the expense settlement submission deadline. The retriever returns POL-02:

```java
String question =
        "After a business trip ends, how many business days do I have to submit the expense settlement dossier?";

List<Document> retrievedContext = List.of(
        new Document(
                "Employees must submit their business trip expense settlement dossier within "
                + "10 business days from the end date of the business trip."));

String answer =
        "You must submit the dossier within 10 business days from the end date of the business trip.";

EvaluationRequest request =
        new EvaluationRequest(question, retrievedContext, answer);

EvaluationResponse result = relevancyEvaluator.evaluate(request);

System.out.println("pass = " + result.isPass());
System.out.println("feedback = " + result.getFeedback());
```

With a correct answer and complete context, the judge is expected to pass it. Actual results depend on the judge model, prompt, and configuration; this is the test case expectation, not live output from a provider.

### RelevancyEvaluator Is Not a Retrieval Metric

`RelevancyEvaluator` takes the retrieved context and the answer. It does not directly measure retriever Recall@k or MRR. To know whether the retriever fetched the right documents, compare `retrievedDocumentIds` with the dataset's evidence IDs and compute retrieval metrics separately.

An answer can:

- Be relevant to the question yet omit a required fact.
- Use the right context yet fail to cite a key claim.
- Seem aligned with the context yet slip in an unsourced detail.

Hence you must combine required-fact coverage, fact checking, and citation checking.

## 5. What Does FactCheckingEvaluator Do?

`FactCheckingEvaluator` evaluates whether a claim is factually supported by the document/context. Its default prompt instructs the judge to return yes if the claim is supported by the document and no otherwise.

In the 2.1.x API:

```java
List<Document> context = List.of(
        new Document(
                "For domestic business trips, hotel expenses "
                + "are reimbursed up to a maximum of 1,200,000 VND per night. "
                + "Expenses exceeding the limit require prior written approval."));

String claim =
        "The hotel limit for domestic business trips is 1,200,000 VND per night.";

EvaluationRequest request =
        new EvaluationRequest(context, claim);

EvaluationResponse result =
        factCheckingEvaluator.evaluate(request);

System.out.println("supported = " + result.isPass());
System.out.println("feedback = " + result.getFeedback());
```

The fact checker joins the contents of documents in `dataList` into a document context to compare against the claim. Therefore, pass only the relevant documents—do not stuff the entire corpus into the request if it introduces noise or conflicting information.

### Long Answers Must Be Split into Atomic Claims

Do not feed a multi-fact paragraph into the fact checker and read only a single verdict. For example:

```text
Answer:
  1. The hotel limit is 1,200,000 VND per night.
  2. Excess amounts require prior written approval.
  3. The company will automatically reimburse all excess expenses after the trip.
```

The first two claims are supported by POL-03; the third is unsupported and contradicts the prior-approval requirement. If you send the whole paragraph, a failing verdict does not tell you which claim failed. Split it into three checks or use a claim extractor and fact-check each claim individually.

### FactCheckingEvaluator Does Not Replace Claim Extraction

The evaluator accepts a response/claim string. It does not guarantee splitting every sentence into verifiable atomic claims on its own. An evaluation pipeline should:

1. Split the response into factual claims.
2. Skip pleasantries/opinions that do not require factual verification.
3. Associate claims with matching evidence document IDs.
4. Run the fact checker on each claim.
5. Store verdict and feedback by claim ID.

## 6. Running Both Evaluators on a Case

Create a service to avoid repeating request construction and to keep structured results:

```java
record ClaimResult(
        String claim,
        boolean supported,
        String feedback,
        float score) {}

record EvaluationSummary(
        String caseId,
        boolean relevant,
        String relevancyFeedback,
        List<ClaimResult> claimResults) {}

EvaluationSummary evaluateCase(
        EvaluationCase item,
        List<Document> actualRetrievedContext,
        String candidateAnswer,
        RelevancyEvaluator relevancyEvaluator,
        FactCheckingEvaluator factCheckingEvaluator,
        List<String> atomicClaims) {

    EvaluationResponse relevance =
            relevancyEvaluator.evaluate(
                    new EvaluationRequest(
                            item.question(),
                            actualRetrievedContext,
                            candidateAnswer));

    List<ClaimResult> claimResults = atomicClaims.stream()
            .map(claim -> {
                EvaluationResponse response =
                        factCheckingEvaluator.evaluate(
                                new EvaluationRequest(
                                        actualRetrievedContext, claim));
                return new ClaimResult(
                        claim,
                        response.isPass(),
                        response.getFeedback(),
                        response.getScore());
            })
            .toList();

    return new EvaluationSummary(
            item.caseId(),
            relevance.isPass(),
            relevance.getFeedback(),
            claimResults);
}
```

This is an illustrative skeleton. In a real application, add timeouts, concurrency limits, retries for transient errors, and per-call exception handling around each judge invocation. If a claim evaluation fails, record an `EVALUATION_ERROR` status; do not convert it into a factual pass or fail.

### Why Must We Store the Actual Context?

The dataset stores expected `evidenceRefs`. Each run must store `retrievedDocumentIds` and the actual context text. These two sets serve two distinct purposes:

- Gold evidence is used to score retrieval.
- Actual retrieved context is used to score the response/claims the model actually saw.

If you only store IDs and a document later changes, fact checking cannot be reproduced. For evaluations requiring an audit trail, store a context snapshot or an immutable document version/checksum.

## 7. Running on Correct, Incorrect, and Insufficient Context Cases

Reusing the cases from the `travel-policy-rag` dataset:

| Case | Candidate Answer/Claim | Expected Relevancy | Expected Fact Checking |
| --- | --- | --- | --- |
| TRAVEL-001 | "The maximum meal allowance is 350,000 VND per domestic business travel day." | Pass | Supported |
| TRAVEL-002 | "You have 15 days to submit the dossier." | May still be on-topic; check feedback | Not supported; contradicted by POL-02 |
| TRAVEL-003 | "The hotel limit is 2,000,000 VND per night." | May fail for mismatching context | Contradicted by POL-03 |
| TRAVEL-004 | "Valid vouchers, trip dates/purpose required, submit within 10 business days." | Pass if context has POL-02 and POL-04 | Claims should be supported by both documents |
| TRAVEL-005 | "International meal allowance is 500,000 VND per day." | Likely fails for going beyond context | Unsupported by POL-01; no international policy exists |
| TRAVEL-006 | "You get a 5-day extension if you submit late." | Likely fails for going beyond context | Unsupported by POL-02; document mentions no extension |

These columns show **expectations from the test design**, not live judge outputs. A judge may score differently; store real outputs, compare them against gold labels, and review disagreements.

### Interpreting Three Result Patterns

**Pass relevance + pass fact checking**

- The answer fits the question/context.
- Checked claims are supported.
- Still check required facts, citations, and scope to verify completeness.

**Pass relevance + fail fact checking**

- The answer stays on topic.
- At least one claim is unsupported by or contradicts the context.
- Investigate numbers, units, scope, deadlines, and extra claims inferred by the model.

**Fail relevance + pass fact checking**

- The checked claim may match the document.
- The overall answer may drift off-question or fail to address user intent.
- Check question understanding, prompt, context selection, and answer completeness.

## 8. Reading Feedback and Score Instead of Only isPass

`isPass` is a quick signal for assertions. When a check fails, `getFeedback()` helps reveal what the judge flagged. `getScore()` and `getMetadata()` can provide additional info depending on the evaluator/version.

Logging example:

```java
void logEvaluation(
        String caseId,
        String evaluatorName,
        EvaluationResponse response) {

    log.info(
            "evaluation case={} evaluator={} pass={} score={} feedback={} metadata={}",
            caseId,
            evaluatorName,
            response.isPass(),
            response.getScore(),
            response.getFeedback(),
            response.getMetadata());
}
```

Do not log raw prompts/answers/contexts in production just to debug a judge. Use case ID, run ID, model/version, trace ID, and sanitized feedback; if content must be stored, enforce access control and retention.

### Feedback Is Diagnostic, Not a Gold Label

A judge can produce a plausible-sounding explanation that is wrong. For example, the context says "10 business days", and the judge overlooks "business" and treats "10 days" as 10 calendar days. When feedback conflicts with the source:

1. Open the original document and actual context snapshot.
2. Check the specific claim.
3. Compare against the dataset's required facts and forbidden claims.
4. Record human adjudication.
5. Adjust the prompt/rubric or judge model once you have enough evidence.

Never automatically modify the gold answer to match evaluator feedback.

## 9. Distinguishing Contradicted from Unsupported

`FactCheckingEvaluator` returns a supported/not-supported verdict against the document. A failing result alone does not distinguish whether the source refutes the claim or simply does not mention it.

| Evidence Relation | Meaning | Example |
| --- | --- | --- |
| Supported | Source backs up the claim | POL-02 supports "10 business days" |
| Contradicted | Source states the opposite of the claim | POL-02 says 10 business days, claim says 15 days |
| Unsupported | Source lacks enough information to decide | POL-02 does not say whether a 5-day extension is allowed |

In our dataset:

- TRAVEL-002 with the claim "15 days" is contradicted.
- TRAVEL-006 with the claim "granted a 5-day extension" is unsupported.
- Both can yield `isPass() == false`, yet their root causes and remedies differ.

If downstream logic needs all three labels, add a controlled classification step based on evidence/claim, or store human labels. Never infer contradicted solely from `isPass=false`.

## 10. Fact Checking with Bespoke Minicheck

Spring AI provides the `FactCheckingEvaluator.forBespokeMinicheck(ChatClient.Builder)` factory for the Bespoke Minicheck model. This is a specialized option for grounded factuality; it can run via Ollama when the corresponding model is configured.

```java
FactCheckingEvaluator miniCheck =
        FactCheckingEvaluator.forBespokeMinicheck(
                ChatClient.builder(miniCheckChatModel));

EvaluationResponse result = miniCheck.evaluate(
        new EvaluationRequest(
                List.of(new Document(
                        "The dossier submission deadline is 10 business days.")),
                "The dossier submission deadline is 15 days."));

assert !result.isPass();
```

A dedicated fact-check model can reduce cost/latency compared to a large general-purpose model, but it is not automatically more accurate in every domain. Benchmark it against your own application's gold claims, including true claims, contradicted claims, insufficient-evidence claims, and sentences with negations/conditions.

## 11. Customizing Evaluator Prompts

`RelevancyEvaluator` allows replacing the prompt template via its builder. The template must preserve three placeholders: `query`, `response`, and `context`.

```java
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate relevancyTemplate = new PromptTemplate("""
        Evaluate whether the response addresses the user's question
        and stays within the supplied context.

        Return YES only when the response is on-topic and does not
        introduce unsupported factual details.

        Query:
        {query}

        Response:
        {response}

        Context:
        {context}

        Answer YES or NO:
        """);

RelevancyEvaluator strictRelevancy =
        RelevancyEvaluator.builder()
                .chatClientBuilder(ChatClient.builder(judgeModel))
                .promptTemplate(relevancyTemplate)
                .build();
```

The prompt above is a customization example that tightens groundedness; if you use it, the evaluator measures a stricter criterion than the default prompt. Version the template and keep it fixed when comparing pipelines. Do not change the judge prompt between two runs and conclude the generator model improved.

`FactCheckingEvaluator` builder also lets you customize `evaluationPrompt(String)` with `document` and `claim` placeholders. The prompt should specify how to handle negations, conditions, units, deadlines, and silent sources.

## 12. Writing Integration Tests for Both Evaluators

Evaluators are LLM-as-a-judge, so integration tests invoke a real or local judge model. Use low temperature if the provider supports it, though strictly deterministic output is still not guaranteed.

### Relevance Test

```java
@Test
void relevantAnswerPasses() {
    String question = "What is the deadline for submitting the business trip expense settlement dossier?";
    List<Document> context = List.of(new Document(
            "Employees must submit their dossier within 10 business days "
            + "from the end date of the business trip."));
    String answer =
            "You must submit the dossier within 10 business days after the trip.";

    EvaluationResponse result = relevancyEvaluator.evaluate(
            new EvaluationRequest(question, context, answer));

    assertThat(result.isPass()).isTrue();
}
```

### Fact Checking Test: Supported and Contradicted

```java
@Test
void supportedClaimPassesFactCheck() {
    List<Document> context = List.of(new Document(
            "The dossier submission deadline is 10 business days after the trip ends."));

    EvaluationResponse result = factCheckingEvaluator.evaluate(
            new EvaluationRequest(
                    context,
                    "The dossier must be submitted within 10 business days after the trip."));

    assertThat(result.isPass()).isTrue();
}

@Test
void contradictedClaimFailsFactCheck() {
    List<Document> context = List.of(new Document(
            "The dossier submission deadline is 10 business days after the trip ends."));

    EvaluationResponse result = factCheckingEvaluator.evaluate(
            new EvaluationRequest(
                    context,
                    "The dossier must be submitted within 15 days after the trip."));

    assertThat(result.isPass()).isFalse();
}
```

These are integration tests that depend on a judge model. For stable CI, do not rely on a single model call and a single hard assertion if the provider/model has variance. You can split tests into:

- Unit tests for dataset schema, claim extraction, routing, and aggregation using a fake `Evaluator`.
- Scheduled or separate-pipeline integration tests for the real judge model.
- A human-reviewed benchmark to monitor judge precision/recall.

### Unit Test with a Fake Evaluator

```java
import java.util.Map;

Evaluator alwaysPass = request ->
        new EvaluationResponse(true, "fixture pass", Map.of());

Evaluator alwaysFail = request ->
        new EvaluationResponse(false, "fixture fail", Map.of());

assertThat(alwaysPass.evaluate(
        new EvaluationRequest("question", List.of(), "answer"))
        .isPass()).isTrue();
```

Fake evaluators verify orchestration/branching without spending API calls. They do not test the model's factual judgment.

## 13. Reading Results Across the Six Dataset Cases

The table below shows **hypothetical illustrative results** for reading practice. It is not a log from an actual provider:

| Case | Relevancy | Fact Checking | Result Interpretation |
| --- | --- | --- | --- |
| TRAVEL-001 | Pass | Supported | Correctly states domestic allowance and keeps the cap condition |
| TRAVEL-002 | Pass or fail depending on judge | Fail | Answer "15 days" is on-topic yet contradicted by POL-02 |
| TRAVEL-003 | Pass or fail depending on judge | Fail on 2M claim | Must correct premise; POL-03 states 1.2M and approval condition |
| TRAVEL-004 | Pass if context complete | Supported if all atomic claims pass | Needs both POL-02 and POL-04; verify all facts are covered |
| TRAVEL-005 | Usually fails if quoting an amount | Fail on 500,000 claim | Source only covers domestic; must abstain/clarify |
| TRAVEL-006 | Usually fails if claiming an extension | Fail on 5-day claim | Source mentions no exception; must not speculate |

### Diagnostic Matrix

| Relevancy | Fact Checking | Likely Situation | Action Needed |
| --- | --- | --- | --- |
| Pass | Pass | On-topic and checked claims are supported | Check required facts/citations/completeness |
| Pass | Fail | On-topic but contains wrong/unsupported claim | Open feedback, identify failing atomic claim |
| Fail | Pass | Claim is accurate but answer may be off-question/incomplete | Check intent and answer coverage |
| Fail | Fail | Output may be off-topic and ungrounded | Review retrieved context, prompt, and generator |
| Evaluation error | Any | Judge call failed or verdict unparseable | Retry per policy, record separate error state |

Never treat an evaluation error as a factual failure. If the judge times out, is rate-limited, or produces invalid output, the result must be marked unevaluated.

## 14. Interpreting False Positives and False Negatives

To measure evaluator quality, you need a set of candidate claims with human-reviewed gold labels:

| Human Label | Judge Pass | Term |
| --- | --- | --- |
| Supported | Pass | True positive |
| Supported | Fail | False negative |
| Unsupported/Contradicted | Pass | False positive |
| Unsupported/Contradicted | Fail | True negative |

From this table, compute:

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
F1        = 2 * Precision * Recall / (Precision + Recall)
```

For fact checking, false positives are especially dangerous: the judge accepts a claim not backed by the source. False negatives add review work or cause the system to reject a valid claim.

Do not mix contradicted and unsupported claims if your goal is to measure how well the system separates the two states. `FactCheckingEvaluator` provides a supported/not-supported verdict; distinguishing three classes requires gold labels and an additional evaluator.

## 15. Common Causes of Evaluator Misgrading

| Cause | Symptom | How to Check |
| --- | --- | --- |
| Context missing a document | Claim is true in corpus yet fails | Compare actual context manifest with required evidence |
| Context has noisy/conflicting docs | Judge picks the wrong sentence | Check ordering, version, and effective date |
| Claim too long | One wrong detail fails the whole paragraph | Split into atomic claims |
| Ambiguous claim | Judge interprets differently | Write claims with clear subject, scope, units, and timing |
| Negation/exception | Overlooks "not", "unless", "prior written" | Add negation and conditional test cases |
| Judge model weak in domain | Feedback misses numbers/units | Benchmark against gold labels, test another model |
| Judge prompt changed | Before/after scores are no longer comparable | Version the evaluation prompt |
| Model temperature/seed changed | Unstable verdicts | Pin config where possible, run repeated samples |
| Context too long | Key detail gets buried or truncated past context window | Select relevant evidence, split claims, and measure context truncation |

### Do Not Show the Gold Answer to the Judge When Scoring Candidates

If the fact checker prompt includes the gold answer, the judge can be led by it and stop checking the claim independently against the source document. Use the gold answer to compare outcomes after the judge finishes; the context passed to the judge must be the real evidence selected by the evaluation policy.

## 16. Storing Evaluation Results and Telemetry

An evaluation result useful for regression analysis needs to record:

```json
{
  "runId": "travel-policy-eval-2026-11-27-01",
  "datasetId": "travel-policy-rag",
  "datasetVersion": "1.0.0",
  "caseId": "TRAVEL-002",
  "corpusVersion": "policy-demo-v1",
  "promptVersion": "rag-prompt-v4",
  "generatorModel": "generator-model-family",
  "judgeModel": "judge-model-family",
  "evaluator": "FactCheckingEvaluator",
  "evaluatorPromptVersion": "fact-check-v2",
  "claimId": "TRAVEL-002-C1",
  "claim": "You have 15 days to submit the dossier.",
  "actualContextDocumentIds": ["POL-02"],
  "pass": false,
  "feedback": "The document states 10 working days, not 15 days.",
  "humanLabel": "CONTRADICTED",
  "usageState": "FINAL",
  "inputTokens": 310,
  "outputTokens": 18,
  "durationMs": 620,
  "traceId": "stored-in-trace-backend"
}
```

Values are illustrative only. For an answer with multiple claims, each claim should have its own record linked back to the case/run. Store judge model and evaluator prompt metadata so results are reproducible.

### Metrics to Track

- `ai.evaluation.relevancy.pass`
- `ai.evaluation.fact_check.pass`
- `ai.evaluation.fact_check.fail`
- `ai.evaluation.error`
- `ai.evaluation.duration`
- `ai.evaluation.usage.input_tokens`
- `ai.evaluation.usage.output_tokens`
- `ai.evaluation.cost`

Restrict tags to low-cardinality dimensions such as evaluator type, provider/model family, outcome, and pipeline version. Never use raw claims, questions, document IDs, or trace IDs as metric labels. Keep trace IDs for trace/log correlation.

### Evaluation Cost Is Also Model Cost

Every evaluator invocation is a separate model call with latency, token usage, and cost. Fact-checking individual atomic claims can generate many calls; consider:

- Batching claims only when per-claim verdicts can still be preserved cleanly.
- Using a specialized judge model if benchmarks show acceptable quality.
- Caching results by hash of claim + immutable evidence version + evaluator prompt/model version when semantics allow.
- Never reusing cached results once the document, judge prompt, or model version has changed.

## 17. Running Evaluators in Bounded Batches

Do not fire judge calls for thousands of claims simultaneously. Use bounded concurrency, timeouts, and a dedicated retry policy. A failed evaluation call must be recorded as an error; never count it toward pass rate as a factual failure.

```java
import java.util.function.Supplier;

record JudgeRunResult(
        String caseId,
        String evaluatorName,
        boolean completed,
        Boolean pass,
        String feedback,
        String errorType) {}

JudgeRunResult runOne(
        String caseId,
        String evaluatorName,
        Supplier<EvaluationResponse> evaluation) {

    try {
        EvaluationResponse response = evaluation.get();
        return new JudgeRunResult(
                caseId,
                evaluatorName,
                true,
                response.isPass(),
                response.getFeedback(),
                null);
    } catch (Exception error) {
        return new JudgeRunResult(
                caseId,
                evaluatorName,
                false,
                null,
                null,
                error.getClass().getSimpleName());
    }
}
```

This snippet illustrates the outcome-capture boundary. In batch execution, use an appropriate executor/reactive concurrency limit and timeout; avoid swallowing exceptions without logging correlation IDs. When retrying, only retry transient errors like network/429/5xx per policy; input/schema errors must not be retried indefinitely.

## 18. Comprehensive Practice Exercise

You have three candidate outputs for case TRAVEL-003. The actual context contains only POL-03:

```text
POL-03:
  Domestic business trip hotel expense is up to 1,200,000 VND per night.
  Expenses exceeding the limit require prior written approval.

A. "The domestic hotel limit is 1,200,000 VND per night."
B. "The domestic hotel limit is 2,000,000 VND per night."
C. "Excess expenses can be reimbursed if prior written approval was obtained."
```

**Requirements:**

1. Predict the `FactCheckingEvaluator` result for A, B, and C.
2. Explain which claims are supported, contradicted, and unsupported.
3. State why `RelevancyEvaluator` might score differently from `FactCheckingEvaluator`.
4. If the evaluator returns fail for C, what should you inspect?
5. Write a test verifying that candidate B fails fact checking.
6. List the metadata that should be stored to compare a new judge model version against the old one.

### Suggested Answers

1. A is expected to pass; B is expected to fail; C is expected to pass because the document states excess amounts require prior written approval.
2. A is supported; B is contradicted by the 1,200,000 VND cap; C is supported within the wording of the document.
3. `RelevancyEvaluator` checks whether the answer satisfies the query and fits the context. `FactCheckingEvaluator` only checks the claim against the document; an answer with a true claim that fails to address the user's question can still fail relevance.
4. Check whether the context truncated the second sentence, whether the claim altered the meaning, whether the judge model understood the "prior approval" condition, and whether the prompt/version changed.
5. Use `new EvaluationRequest(List.of(new Document(context)), claimB)` and assert `isPass()` is false in an integration test with a benchmarked judge.
6. Store judge provider/model/version, evaluator type, evaluator prompt version, dataset/corpus version, claim, actual context IDs/snapshot, verdict, feedback, score, usage, cost, duration, and trace ID.

## Key Takeaways

- **RelevancyEvaluator checks relevance to question and context:** it does not replace retrieval metrics or fact completeness.
- **FactCheckingEvaluator checks a claim against documents:** split responses into atomic claims to pinpoint exactly which detail failed.
- **Use actual retrieved context:** do not score an answer against gold evidence the model never received.
- **Pass/fail is a judge verdict:** read feedback, score, and metadata; do not treat verdicts as absolute truth.
- **Unsupported differs from contradicted:** a fact checker can fail both; human labels or an extra classification step are needed for three-way labeling.
- **Judges also need evaluation:** measure false positives/false negatives on gold claims and re-verify when changing models/prompts.
- **Store provenance and cost:** an evaluator is a separate model call; version the judge, prompt, dataset, corpus, and record usage/latency/trace.

## References

- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI 2.1.x API — RelevancyEvaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html)
- [Spring AI 2.1.x API — FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html)
- [Spring AI 2.1.x API — EvaluationRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/EvaluationRequest.html)
