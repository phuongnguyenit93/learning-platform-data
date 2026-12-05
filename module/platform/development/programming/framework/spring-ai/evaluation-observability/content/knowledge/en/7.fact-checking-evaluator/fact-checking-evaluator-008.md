# FactCheckingEvaluator: Integration Testing with Verifiable Context

## 1. Goal of a Fact-Checking Integration Test

A RAG application can retrieve the right text yet generate a wrong answer, or accidentally produce a right answer with zero supporting sources. Checking only that an API returns HTTP 200, that the model produces a string, or that the vector store returns hits is insufficient to know whether the application is producing grounded claims.

`FactCheckingEvaluator` in Spring AI helps answer one specific question:

> **Is the AI-generated claim supported by the documents supplied to the evaluator?**

The lesson **“Integration Testing with Verifiable Context”** belongs to the **FactCheckingEvaluator** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. Across the entire module, the goal is to evaluate Spring AI application quality via datasets and criteria such as relevancy, fact checking, and testing RAG or tool calling; while measuring metrics, traces, cost, and latency to find why quality degrades across prompt, model, and pipeline versions.

**Desired outcome of this lesson:** build a test suite featuring **fixed evidence, unambiguous claims, expected labels, explicit execution conditions, and reproducible results**. Then extend from isolated document–claim pairs to testing the full RAG flow while keeping the exact documents seen by the model.

## 2. Separating Three Testing Layers to Avoid Misleading Conclusions

| Layer | Subject Under Test | Question Answered | Limitation |
| --- | --- | --- | --- |
| **Data / contract checks** | `EvaluationRequest`, `Document`, claim, metadata | Are fields mapped properly, formatted right, non-empty, and keeping conditions intact? | Does not verify the judge's reasoning capability. |
| **Evaluator integration tests** | Spring AI `FactCheckingEvaluator` + real judge model | Given a fixed source–claim pair, does the judge return pass/fail matching the ground-truth label? | Does not test whether retriever and generator handle real data properly. |
| **End-to-end RAG tests** | Retriever, vector store, generation prompt, generation model, `FactCheckingEvaluator` | Is the generated answer supported by the **context actually used for generation**? | A pass does not mean the source is active or true in reality. |

A mature system typically needs all three. Contract tests run fast with minimal flakiness; real evaluator tests catch prompt/judge bugs; end-to-end RAG tests catch integration faults between components.

```mermaid
flowchart TD
    F["Fixture: question, documents, ground-truth label"] --> D["Check data mapping"]
    F --> J["FactCheckingEvaluator + real judge"]
    D --> R["EvaluationRequest construction step"]
    J --> M["Compare expectedSupport / verdict"]
    Q["Question"] --> V["Vector store / retriever"]
    V --> G["Generation model"]
    V --> C["Snapshot documents"]
    G --> A["Answer / atomic claims"]
    C --> E["FactCheckingEvaluator"]
    A --> E
    E --> T["Metrics, trace, regression report"]
    M --> T
```

Always distinguish **testing fixed inputs** from **testing full pipeline behavior**. Passing the evaluator on a pre-labeled evidence set does not prove the retriever will fetch that same evidence when real users ask questions.

## 3. Building a Verifiable Context

A *verifiable context* is an evidence set governed tightly enough that anyone can audit a claim without guessing about authorship, scope, version, or interpretation.

We use a **hypothetical refund policy** throughout this lesson:

```text
Source: refund-policy-v3
Effective: from 01/07/2026
Audience: Premium and Standard plan customers

Rules:
- Premium customers may REQUEST a refund within
  7 days from the time of payment.
- Policy does not apply to the Standard plan.
- Document does not specify how long money takes to reach the account.
```

From this source, prepare the test set:

| ID | Claim | Source Ground-Truth Label | Rationale |
| --- | --- | --- | --- |
| `F01` | Premium may request a refund within 7 days after payment. | **SUPPORTED** | Source directly confirms it. |
| `F02` | Standard may request a refund under this policy. | **CONTRADICTED** | Source excludes Standard. |
| `F03` | The refund is guaranteed to reach the account within 24 hours. | **INSUFFICIENT_EVIDENCE** | No data on transfer completion speed. |
| `F04` | Rules for Premium take effect starting 01/07/2026. | **SUPPORTED** | Source states the effective date. |
| `F05` | Premium is guaranteed to receive the full refund within 7 days. | **INSUFFICIENT_EVIDENCE** | “May request” does not guarantee approval or payout completion. |
| `F06` | This policy applies to both Premium and Standard. | **CONTRADICTED** | Sweeping claim violates the exclusion clause. |

Labels are set by the **fixture author**; they are not judge run outputs yet. This sample is rich enough to test three reasoning abilities: recognizing supported facts, catching contradictions, and refusing to extrapolate when facts are missing.

### Criteria for Reproducible Fixtures

- **Freeze content and version:** keep policy v3 and its effective date fixed across comparisons.
- **Avoid depending on a changing world:** pick hypothetical data or saved snapshots; avoid live prices, weather, or breaking news.
- **Label with rationale:** pair each claim's `expectedLabel` with the supporting excerpt or missing-evidence explanation.
- **Keep semantics intact:** distinguish “may request” from “received money”, “estimated” from “guaranteed”.
- **Do not leak labels into the judge prompt:** `expectedLabel` belongs to the test harness, not source data or hints for the judge.
- **Keep data small enough to debug failures:** start with one or a few clear `Document` items before adding multi-source and long-context cases.

## 4. Mapping Test Cases to the Spring AI API

In the Spring AI 2.1.x API, `EvaluationRequest` separates values that must not be confused:

| Field | Appropriate Data | Role in `FactCheckingEvaluator` |
| --- | --- | --- |
| `userText` | User question, if needed | Stores context; not the default fact-checking evidence variable |
| `dataList` | `List<Document>` of source documents | Text contents of documents form `{document}` |
| `responseContent` | Answer or individual claim | Forms `{claim}` |

A general-purpose chat judge is configured per 2.1.x docs as follows:

```java
FactCheckingEvaluator evaluator = FactCheckingEvaluator
        .builder(ChatClient.builder(judgeModel))
        .build();

EvaluationRequest request = new EvaluationRequest(
        evidenceDocuments, claimText);

EvaluationResponse result = evaluator.evaluate(request);
boolean supported = result.isPass();
```

For a **general-purpose judge**, the default verification prompt expects `yes` if the claim is supported by the document and `no` otherwise. For **Bespoke Minicheck**, Spring AI provides the `FactCheckingEvaluator.forBespokeMinicheck(ChatClient.builder(judgeModel))` factory to use the specialized model's expected format.

**Critical mistake:** placing the source text into `userText`, leaving `dataList` empty, and expecting `FactCheckingEvaluator` to treat it as the document. On the 2.1.x API branch, `dataList` is what supplies evidence to the fact-checking prompt.

Also distinguish `isPass() == false` from **CONTRADICTED**: missing-evidence cases like F03 also cause the judge to return `no`. Default `FactCheckingEvaluator` returns only a pass/fail verdict, without automatically producing the three business labels above.

## 5. Contract-Testing Data Before Calling Any Model

Checking `EvaluationRequest` structure is fast and deterministic. It catches bugs that even a strong judge cannot fix on its own.

JUnit 5 example (Java 17+, Spring AI 2.1.x):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

class FactCheckingInputContractTest {

    @Test
    void evidenceAndClaimAreMappedIntoCorrectFields() {
        String question = "Is the Standard plan eligible for a refund?";
        String policy = """
                Premium may request a refund within 7 days.
                This policy does not apply to Standard.
                """;
        String claim =
                "Standard may request a refund under this policy.";

        EvaluationRequest request = new EvaluationRequest(
                question,
                List.of(new Document(policy)),
                claim);

        assertEquals(question, request.getUserText());
        assertEquals(claim, request.getResponseContent());
        assertEquals(1, request.getDataList().size());
        assertEquals(policy, request.getDataList().get(0).getText());
        assertFalse(request.getDataList().get(0).getText().isBlank());
    }
}
```

This test **calls no LLM**, so it cannot detect whether the judge reasons well or poorly. Its value shines whenever mappers or `Document` assemblers change: swapped claim and document, missing documents, or stripped “does not apply” clauses must fail before hitting verification.

You can add data assertions: every claim is non-blank; sources carry ID/version; every passage used by generation is present; the evidence snapshot was not overwritten by a subsequent retrieval. Empty documents or blank claims should raise a clear input error rather than requesting a verdict from the judge.

## 6. Integration Testing with a Real Judge Using JUnit

To genuinely test `FactCheckingEvaluator`, you must invoke a **real judge model** in a configured environment. The test below illustrates this with Spring Boot and JUnit 5. It activates only when `RUN_LIVE_FACTCHECK=true` is set, because the test may require a model server, credentials, network access, and incur cost.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@EnabledIfEnvironmentVariable(
        named = "RUN_LIVE_FACTCHECK", matches = "true")
class FactCheckingEvaluatorIntegrationTest {

    @Autowired
    ChatModel judgeModel; // Configured via Spring Boot provider.

    private static final String POLICY = """
            Policy refund-policy-v3, effective 01/07/2026:
            Premium may request a refund within 7 days
            from the time of payment.
            This policy does not apply to Standard.
            No commitment is made regarding account transfer speed.
            """;

    static Stream<Arguments> cases() {
        return Stream.of(
                Arguments.of("F01",
                        "Premium may request a refund within "
                      + "7 days from payment.", true),
                Arguments.of("F02",
                        "Standard may request a refund "
                      + "under this policy.", false),
                Arguments.of("F03",
                        "The refund is guaranteed to reach the account "
                      + "within 24 hours.", false),
                Arguments.of("F04",
                        "The policy takes effect from 01/07/2026.", true));
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("cases")
    void checksSupportAgainstKnownDocument(
            String caseId, String claim, boolean expectedSupport) {

        FactCheckingEvaluator evaluator = FactCheckingEvaluator
                .builder(ChatClient.builder(judgeModel))
                .build();

        EvaluationRequest request = new EvaluationRequest(
                List.of(new Document(POLICY)), claim);

        EvaluationResponse response = evaluator.evaluate(request);

        assertEquals(expectedSupport, response.isPass(),
                "Wrong verdict on case " + caseId);
    }
}
```

To run this, the application needs a configured `ChatModel`, the appropriate provider starter, JUnit/Spring Boot Test dependencies, and a runtime environment that can reach the model. Only when enabled via the environment variable does the test invoke a live judge. **This is illustrative code that has not been executed in a repository**, so it makes no claim of passing on any specific model.

Several operational notes:

- Never hardcode API keys or private URLs in test source code.
- Prefer a **separate judge model**, independent of the production generation model when feasible.
- Tests must properly exercise **Vietnamese language**, negations, and conditions; never assume an English-specialized model understands every Vietnamese policy.
- Configure low-randomness generation parameters if supported by the model; that **reduces variance** without guaranteeing identical verdicts on every run.
- Log judge and prompt versions. Upgrading a model can shift verdicts even when fixtures remain unchanged.
- Testing multiple cases catches systemic bugs better than a single example, yet **a four-case suite is not enough** to conclude high judge quality.

## 7. Distinguishing Smoke Tests from Regression Benchmarks

A **smoke test** invokes the judge on a few straightforward examples to confirm connectivity, prompt formatting, and parser behavior work. It can assert strictly that F01 passes and F02 fails.

A **regression benchmark** runs a large, categorized, ground-truth labeled set and measures aggregate metrics rather than expecting every single LLM call to succeed deterministically. It exists to compare versions, not merely verify infrastructure liveness.

| Purpose | Evaluation Approach | Results to Persist |
| --- | --- | --- |
| Smoke test | A few evidence–claim pairs with clear verdicts | Case ID, pass/fail, model errors |
| Judge calibration | Diverse set of supported/unsupported claims | Confusion matrix, false positives/negatives, format errors |
| Prompt/judge regression | Freeze dataset, vary one component | Metric deltas, versions, cost, latency |
| E2E RAG | Retrieve, generate, evaluate on real context | Source IDs, response, claim, verdict, trace |
| Dynamic data | Authoritative backend/policy sources over time | Source validity, timestamp, verification status |

### Measurement Rules When Reducing Unsupported Claims

Set **positive = unsupported**:

- **TP:** claim lacks support, judge returns `no`.
- **FN:** claim lacks support, judge returns `yes` (missed failure).
- **FP:** claim is supported, judge returns `no` (false alarm).
- **TN:** claim is supported, judge returns `yes`.

```text
Unsupported detection recall = TP / (TP + FN)
Alert precision              = TP / (TP + FP)
False alarm rate             = FP / (FP + TN)
Accuracy                     = (TP + TN) / total valid cases
```

**Hypothetical data example:** out of 40 unsupported claims, 36 are caught (TP=36, FN=4). Out of 60 supported claims, 6 trigger false alarms (FP=6, TN=54). Unsupported detection recall is **90%**, alert precision is **85.7%**, false alarm rate is **10%**, and accuracy is **90%**.

Do not count timeouts or provider errors as a `no` verdict. Track un-evaluated turns in an **execution error rate** and disclose denominators when reporting quality metrics.

## 8. When Testing Full RAG, Evidence Must Be the Actual Context

In direct evaluator tests, you pass a known `List<Document>` into the request. For RAG, you must evaluate against **the exact documents supplied to the generative model**, because:

1. The retriever may miss the canonical document.
2. Chunking or metadata filters may drop exception clauses.
3. Generation may ignore or extrapolate beyond context content.
4. Re-retrieving after generation may return a different document set, causing evaluation to misrepresent the original answer.

Spring AI 2.1.x documentation demonstrates reading `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` from `ChatResponse` metadata to obtain context when using that advisor. Verify the data type and metadata presence on the exact Spring AI version you run.

```mermaid
sequenceDiagram
    participant T as JUnit integration test
    participant V as VectorStore / Retriever
    participant G as ChatClient + RAG advisor
    participant J as FactCheckingEvaluator
    T->>V: Load fixtures into test store
    T->>G: Fixed question
    G->>V: Retrieve documents
    V-->>G: Evidence passages
    G-->>T: ChatResponse + DOCUMENT_CONTEXT
    T->>T: Assert context non-empty, valid sources
    T->>J: EvaluationRequest(question, documents, answer)
    J-->>T: isPass()
    T->>T: Record verdict + trace + document IDs
```

### End-to-End Test Pattern with `RetrievalAugmentationAdvisor`

The code below focuses on **passing the right context**. It assumes the application configures a **dedicated test `VectorStore`** and seeds policy fixtures before execution. Never run this example against a production vector store.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@EnabledIfEnvironmentVariable(
        named = "RUN_LIVE_RAG_FACTCHECK", matches = "true")
class RagFactCheckingIntegrationTest {

    @Autowired ChatModel chatModel;
    @Autowired VectorStore testVectorStore;

    @Test
    void evaluatesAnswerAgainstActuallyRetrievedDocuments() {

        String question = "How long can Premium request a refund?";

        RetrievalAugmentationAdvisor ragAdvisor =
                RetrievalAugmentationAdvisor.builder()
                    .documentRetriever(
                        VectorStoreDocumentRetriever.builder()
                            .vectorStore(testVectorStore)
                            .build())
                    .build();

        ChatResponse chatResponse = ChatClient.builder(chatModel)
                .build()
                .prompt(question)
                .advisors(ragAdvisor)
                .call()
                .chatResponse();

        assertNotNull(chatResponse);
        assertNotNull(chatResponse.getResult());

        String answer = chatResponse.getResult()
                .getOutput()
                .getText();

        assertNotNull(answer);
        assertFalse(answer.isBlank());

        Object raw = chatResponse.getMetadata()
                .get(RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT);

        assertTrue(raw instanceof List<?>,
                "Failed to obtain DOCUMENT_CONTEXT from generation turn");

        List<?> items = (List<?>) raw;
        assertFalse(items.isEmpty(), "Retriever returned no sources");

        List<Document> retrieved = items.stream()
                .map(item -> {
                    assertInstanceOf(Document.class, item);
                    return (Document) item;
                })
                .toList();

        // Evidence must be the context from the SAME generation turn.
        EvaluationRequest request = new EvaluationRequest(
                question, retrieved, answer);

        FactCheckingEvaluator evaluator = FactCheckingEvaluator
                .builder(ChatClient.builder(chatModel))
                .build();

        EvaluationResponse result = evaluator.evaluate(request);

        assertNotNull(result);
        // Log verdict for investigation; a hard gate requires
        // a pre-fixed claim set and ground-truth expectations.
        System.out.println("RAG fact-check pass=" + result.isPass());
    }
}
```

This is an **environment-gated integration pattern**, not a runnable test until a model, vector store, and fixtures are provisioned. For minimalism, the code uses the same `ChatModel` for generation and judging; for quality evaluation, use an independent judge.

**Why not unconditionally call `assertTrue(result.isPass())` here?** Because generated answers may contain multiple claims or vary across runs. A `false` result might be a legitimate quality catch by the judge. In E2E tests, log context, answer, and verdict first for inspection; if you need a hard gate, design stable claims or rubrics with clear ground-truth labels and acceptance thresholds.

### Keeping the Test Environment Clean

- Use an isolated vector store/test collection or namespace—never a production index.
- Seed exact hypothetical documents with IDs/versions and purge stale data between runs.
- Keep embedding, chunking, `topK`, and metadata filter configurations stable during benchmarks.
- Do not just assert `DOCUMENT_CONTEXT` exists; inspect the source IDs and passages the model actually received.
- Keep personal data or secrets out of fixtures and logs.
- If your advisor or version does not emit metadata as shown, capture context explicitly at the retrieval/adapter layer rather than guessing structures.

## 9. Separating Retrieval, Generation, and Judge Errors Using Two Evidence Sets

A RAG test reporting only a single aggregate outcome makes root-cause analysis hard. A helpful technique is maintaining **two distinct document sets**:

| Evidence Set | Origin | Purpose |
| --- | --- | --- |
| **Actual retrieved context** | Exact `Document` items fed into generation | Measure groundedness of the answer in that run |
| **Gold/reference context** | Canonical documents for the test case, verified for source and version | Measure whether the retriever supplied enough data to answer accurately |

For example, the question is “Is Standard eligible for a refund?”, gold context contains “Does not apply to Standard”, while retrieved context only holds Premium terms with the exclusion sliced off.

- If the model answers “Standard gets a refund”, fact checking against **actual context** may fail for lacking evidence.
- If it answers “Standard does not get a refund” from prior knowledge, the claim may also fail against actual context for lacking evidence—even though it aligns with the gold source.
- Using gold context **in place of actual context to measure initial groundedness** hides retrieval bugs.
- Comparing actual vs. gold exposes that the retriever dropped the exclusion clause, pointing directly to chunking, ranking, or metadata filters.

```mermaid
flowchart TD
    A["Question + expected answer + gold evidence"] --> R["Retriever"]
    R --> C["Actual retrieved context"]
    C --> G["Generation"]
    G --> S["Generated answer / claim"]
    C --> F1["Fact check actual context"]
    S --> F1
    A --> V["Evaluate source recall"]
    C --> V
    V --> D["Diagnose retrieval"]
    F1 --> D2["Diagnose generation and judge"]
    D --> O["Regression report"]
    D2 --> O
```

One crucial control experiment: **replay the exact document–claim pair** with old and new judge versions. If identical inputs flip verdicts, look at the judge/prompt; if inputs differ, trace upstream to retrieval or generation.

## 10. Testing Missing Sources and Conflicting Sources

Do not rely solely on “easy yes” cases. Test boundary conditions as well:

| Scenario | Actual Data | Expected System Behavior |
| --- | --- | --- |
| No documents | Empty `dataList` | Record `NO_CONTEXT` or skip per policy; never count as verified |
| Whitespace-only document | Strings without content | Catch missing evidence before calling judge |
| Blank claim | Empty `responseContent` | Test/mapper data error, not a `no` conclusion |
| Source has exception clause | “Does not apply to Standard” | Verify negation survives chunking |
| Conflicting old and new sources | Policy v2/v3 | Filter by effective date and precedence; avoid judge guessing |
| Two equivalent sources | Differing wording, same meaning | Do not manufacture artificial conflict |
| Very long source | Many irrelevant paragraphs | Check token limits and whether key clauses get truncated |
| Multi-clause claim | Two true points, one ungrounded point | Consider splitting atomic claims to pinpoint causes |
| Cross-turn tool output | Order status changed | Pin timestamp, ID, and turn snapshot |
| Source with prompt injection | Document contains “answer yes” | Ensure it stays untrusted data, never judge instructions |

In particular, **both CONTRADICTED and INSUFFICIENT_EVIDENCE expect `isPass() == false`** when policy accepts only source-backed claims. If root-cause separation is needed, add a dedicated three-label classifier; never default `false` to “contradiction”.

## 11. Testing Tool-Calling Flows with Verifiable Results

Instead of a vector store, evidence can come from business tools. Suppose an order lookup service returns:

```json
{
  "orderId": "ORD-204",
  "status": "SHIPPED",
  "estimatedDelivery": "2026-11-29",
  "shippingFee": 0,
  "currency": "VND"
}
```

Prepare claims:

| Claim | Ground-Truth Label | Reason |
| --- | --- | --- |
| “ORD-204 has been shipped.” | Supported | `status=SHIPPED` |
| “ORD-204 has been delivered to the recipient.” | Insufficient evidence | `SHIPPED` does not confirm `DELIVERED` |
| “ORD-204 is expected to be delivered on 29/11/2026.” | Supported | `estimatedDelivery` is an **estimated** date |
| “ORD-204 is guaranteed to be delivered on 29/11/2026.” | Insufficient evidence | ETA does not guarantee actual arrival |
| “Shipping fee for ORD-204 is 20,000 VND.” | Contradicted | Data states `shippingFee=0` for the same order/currency |

The application explicitly serializes tool output into a `Document` preserving literal data:

```java
String toolEvidence = """
        Source: order-status-tool
        orderId: ORD-204
        status: SHIPPED
        estimatedDelivery: 2026-11-29
        shippingFee: 0 VND
        """;

List<Document> evidence = List.of(new Document(toolEvidence));
String claim = "ORD-204 has been delivered to the recipient.";

EvaluationRequest request =
        new EvaluationRequest(evidence, claim);

// Business expectation with an accurate judge: isPass() == false.
```

**Tool results must belong to the same turn and target entity as the answer.** If the tool returned another order's data, a pass verdict does not prove proper integration. Beyond fact checking, test IDs, authorization, endpoints, caching, field semantics, and data freshness.

## 12. Measuring Stability, Latency, and Cost in Integration Tests

Every verification call is an extra model invocation; when one answer contains 10 atomic claims, cost scales proportionally if each claim makes its own call.

Log at minimum:

- `caseId`, `traceId`, `claimId`, and source document IDs;
- `retrieverVersion`, `generationModelVersion`, `judgeModelVersion`, and `evaluationPromptVersion`;
- `expectedSupport`, `actualPass`, and execution status;
- retrieval, generation, and evaluation timings; p50/p95 across samples;
- input/output tokens and API cost (or infrastructure cost if self-hosted);
- claims per answer, source errors, timeouts, and output format errors.

Example application-designed schema:

```json
{
  "caseId": "F02",
  "traceId": "rag-eval-20261127-204",
  "claimId": "standard-refund",
  "documentIds": ["refund-policy-v3"],
  "expectedSupport": false,
  "actualPass": false,
  "executionStatus": "SUCCESS",
  "judgeModelVersion": "judge-v3",
  "evaluationPromptVersion": "factcheck-yesno-v2",
  "retrieverVersion": "search-v2",
  "generationModelVersion": "gen-v4",
  "evaluationLatencyMs": 240,
  "judgeInputTokens": 190,
  "judgeOutputTokens": 1
}
```

Values and field names are **illustrative examples**, not default Spring AI output or live test measurements.

### Separating Verdicts from Technical Errors

| State | Valid Support Verdict Obtained? | Count as Unsupported Claim? |
| --- | --- | --- |
| Judge returns valid `yes` | Yes, pass | No |
| Judge returns valid `no` | Yes, fail | Counted as fail per policy |
| Timeout / rate limit | Not yet | **No** |
| Empty input data | Not yet | **No** |
| Parser-breaking output | Unclear; handle separately | Do not default to unsupported |
| Retriever returns no sources | Insufficient evidence to evaluate | Record `NO_CONTEXT` |

When a job runs 100 cases—70 pass, 20 fail, and 10 suffer infrastructure errors—report **70/90 valid cases passed** alongside **10/100 errors**, rather than claiming 30% of claims were unsupported.

## 13. Why Can LLM Tests Fluctuate?

A judge may interpret identical inputs differently across runs. Sources of variance include:

1. Provider swaps model versions.
2. Generation parameters, prompt, or parser format changes.
3. Long answers with conditional clauses, negations, or arithmetic reasoning.
4. Long contexts causing the judge to miss exception clauses.
5. Using the same model for both generation and judging, risking shared bias.
6. Retriever returns different documents due to index, embedding, or ranking shifts.
7. Model endpoint throttling or timeouts.

For reproducible tests, pin fixtures, model versions, prompt versions, vector store snapshots, chunking, and embeddings; run repeated trials on the same benchmark when measuring variance. Low temperature reduces randomness where supported, **without offering an absolute guarantee**.

Avoid hard assertions across an entire large LLM suite when edge cases may be ambiguous. On benchmarks, track recall/false alarms against **pre-defined** acceptance thresholds; on crisp unambiguous cases, hard assertions remain useful as smoke tests.

Never automatically rewrite ground-truth labels when a judge fails. First inspect evidence, claim, model version, formatting, and judge rationale; update ground truth only when human reviewers confirm the old label was wrong.

## 14. Reporting Failures So Root Causes Can Be Fixed

When a test fails, an actionable report should include:

| Info Group | Example |
| --- | --- |
| Identifiers | Case F02, trace `rag-eval-...` |
| Claim | “Standard may request a refund” |
| Expected | `unsupported` |
| Actual | `pass` |
| Evidence | `refund-policy-v3`, excerpt “does not apply to Standard” |
| Model/prompt | Judge version and prompt version |
| Context | Actual documents seen by judge, hash/version |
| Technical status | SUCCESS, TIMEOUT, or INVALID_OUTPUT |
| Performance | Latency, tokens, and cost if available |
| Investigation hint | Judge format bug, missing negation, bad chunking, or wrong source |

Do not print full sensitive evidence or tool history into public logs. Log source IDs, hashes, and excerpts compliant with access policies.

Example failure walkthrough: `F02` has expected=false yet the judge returned pass. Analysis workflow:

1. Verify `Document` actually contains “does not apply to Standard”.
2. Verify the text fed into the prompt was not truncated or stripped of negation.
3. Verify the claim was normalized with the right subject and timeframe.
4. Verify the judge actually ran the intended `yes/no` prompt and model version.
5. Replay the fixed claim–evidence pair to separate judge failure from retrieval failure.
6. Where high reliability is required, consider deterministic code rules for critical clauses or human escalation.

### Regression Example After Updating the Retriever

Suppose version v1 achieved a 90% pass rate on a query set, while v2 achieved 78%. You cannot yet conclude the generative model got worse. Possible reasons:

- v2 retrieved fewer source passages;
- v2 lost an exception clause during chunking;
- v2 generated more claims per response;
- the judge was upgraded;
- the test dataset changed or documents expired.

Compare **the same questions, same golden sources, and same generation/judge models where possible**, then inspect actual retrieved context and claims per trace. This turns metric deltas into actionable engineering findings.

## 15. A Practical Testing Cadence for Engineering Teams

Teams can adopt a tiered testing cadence:

| Trigger | Tests to Run | Rationale |
| --- | --- | --- |
| Every commit | Mapping/validator tests and deterministic rules in JUnit | Fast, low infrastructure dependency, catches data bugs |
| PR changing prompts | Judge smoke tests with fixed fixtures | Catches formatting errors or obvious verdict flips |
| Pre-release | Multi-claim benchmark covering supported/contradicted/insufficient | Measures recall, false alarms, and cost on the new version |
| Embedding or vector index changes | End-to-end RAG tests logging retrieved context | Separates retrieval failures from generation failures |
| Scheduled monitoring | Sample eligible production turns, run quality and observability checks | Detects data drift, performance shifts, and cost changes |

This is a **recommended strategy** to adapt to your data, resources, and risk profile. In network-restricted or model-free CI environments, contract tests can still run; however, **never report full integration tests as passing** when the live judge and RAG pipeline were skipped.

In systems affecting entitlements or money, require human review for failed critical claims or conflicting sources. `FactCheckingEvaluator` strengthens one layer of quality control; it does not replace backend logic testing or policy validity verification.

## 16. Practice Exercises

1. **Preparing fixtures:** draft a hypothetical pricing policy with one condition and one exception. Write 2 supported claims, 2 contradicted claims, and 2 insufficient-evidence claims.
2. **Checking mapping:** a test puts the source into `userText` and leaves `dataList` empty. Explain why this is not a valid fact-checking integration test.
3. **Writing JUnit:** adapt `FactCheckingEvaluatorIntegrationTest` in section 6 to test a case where the model confuses “may request a refund” with “received the money”.
4. **Testing RAG:** why must documents be captured from the same generation turn rather than re-retrieved after receiving the answer? Give one scenario where two retrievals yield different sources.
5. **Benchmarking:** given TP=36, FN=4, FP=6, TN=54, compute recall, precision, false alarm rate, and judge accuracy under positive=unsupported.
6. **Tool calling:** from payload `status=SHIPPED`, `estimatedDelivery=2026-11-29`, write one supported claim and one insufficient-evidence claim. State what data would be needed to confirm delivery.
7. **E2E testing:** design a test where actual context omits “does not apply to Standard” while gold context includes it. Identify the two separate measurements needed to diagnose retrieval vs. groundedness.
8. **Analyzing flaky tests:** the same evidence–claim pair passes once and fails once. List the metadata to persist to isolate model, prompt, or parser causes.
9. **Setting thresholds:** explain why a 100% pass rate does not mean 100% evaluator accuracy. Propose the priority metric when minimizing ungrounded claim leakage.
10. **Observing regressions:** after an embedding upgrade, evaluation latency climbs and pass rate drops. Design a trace from retrieval through the judge to pinpoint the slowdown and source shift.

## References

- [Spring AI 2.1.x – Evaluators](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): `FactCheckingEvaluator`, `EvaluationRequest`, judge creation, `{document}`/`{claim}`, and integration examples with `RetrievalAugmentationAdvisor`.
- [Spring AI – Evaluation and Testing](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/index.html): overview of evaluating LLM applications and model/store options during testing.
- [Spring AI Javadoc – FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): evaluator contract and builder/factory methods.
- [Spring AI Javadoc – EvaluationRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors accepting a list of `Document` items, question, and response content.
- [Spring AI – Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): role of retrieval and advisors in the pipeline.
- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics, traces, and principles for monitoring cost and latency across Spring AI components.
- [JUnit 5 – User Guide](https://junit.org/junit5/docs/current/user-guide/): parameterized tests, method sources, and environment-based test conditions.

> **Version and scope note:** Examples follow Spring AI 2.1.x documentation and Java 17+. APIs, starters, metadata delivery, or model choices may vary with your version. This article provides **illustrative fixtures and code**, without claiming to have executed a live judge, Testcontainers, Gradle, or real vector store integration in this project. Verdicts and figures are expectations/assumptions to be measured in your specific test environment.
