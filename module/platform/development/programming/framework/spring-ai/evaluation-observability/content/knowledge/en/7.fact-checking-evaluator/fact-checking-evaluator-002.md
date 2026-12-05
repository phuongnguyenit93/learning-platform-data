# FactCheckingEvaluator: Mapping Data to Claim and Document by Implementation

## 1. Goal of Data Mapping

In a Spring AI application, information flows through multiple layers: the user's question, data retrieved from a vector store or tools, the prompt sent to the model, the generated response, and the evaluation result. To use `FactCheckingEvaluator` correctly, developers must explicitly designate **which part is the statement to verify (claim)** and **which part is the evidence used to verify it (document)**.

This is the topic of the **FactCheckingEvaluator** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality using datasets, relevancy criteria, fact checking, and testing RAG or tool-calling flows; then observing metrics, traces, cost, and latency to identify quality changes across prompt, model, and pipeline versions.

For example, when a user asks “Is the Standard plan eligible for a refund?”, the system retrieves the policy:

> Premium plan customers may request a refund within 7 days. This policy does not apply to the Standard plan.

Yet the model answers:

> The Standard plan is eligible for a refund within 7 days.

To evaluate the statement, two separate pieces of data are required:

| Role | Content in Example | Meaning |
| --- | --- | --- |
| **Claim** | “The Standard plan is eligible for a refund within 7 days.” | What the model asserted, needing verification. |
| **Document** | The policy excerpt specifying the Premium plan and excluding Standard. | Evidence serving as the basis to evaluate the claim. |
| **User question** | “Is the Standard plan eligible for a refund?” | Context of the request, not evidence confirming the policy. |

Because the document negates what the claim asserts, the expected business outcome is **unsupported**. This is a check of *groundedness*, not a verification of absolute truth using external knowledge.

## 2. Exact Mapping from `EvaluationRequest`

In Spring AI, `FactCheckingEvaluator` implements the `Evaluator` interface and accepts an `EvaluationRequest`:

```java
EvaluationResponse result = evaluator.evaluate(request);
```

`EvaluationRequest` has three key input fields:

```java
private final String userText;
private final List<Document> dataList;
private final String responseContent;
```

In the documented Spring AI 2.1.x implementation, the mapping of **`FactCheckingEvaluator`** is:

| Field in `EvaluationRequest` | Actual Data Source | Role in `FactCheckingEvaluator` |
| --- | --- | --- |
| `responseContent` | AI response or extracted claim | **`{claim}`** in the evaluation prompt. |
| `dataList` (`List<Document>`) | Source passages used as evidence | Text content of each `Document` joined into **`{document}`**. |
| `userText` | Original user question | Preserves context for the request and other evaluators; **not an input to `{document}` or `{claim}`** in this default mapping. |

Do not infer from the name `userText` that it always contains “document”, or from `dataList` that it is a list of claims. `FactCheckingEvaluator` reads the text to verify from **`getResponseContent()`** and obtains the evidence text via **`doGetSupportingData(request)`**, which aggregates content from `getDataList()`.

```mermaid
flowchart LR
    A["User question"] --> U["EvaluationRequest.userText"]
    B["Document 1, 2, ... from RAG / tool"] --> L["EvaluationRequest.dataList"]
    C["AI response or individual claim"] --> R["EvaluationRequest.responseContent"]
    L --> J["Join Document.getText()"]
    J --> D["{document}"]
    R --> K["{claim}"]
    D --> F["FactCheckingEvaluator / judge"]
    K --> F
    F --> O["EvaluationResponse.isPass()"]
```

### How Documents Are Joined in the Implementation

In principle, the shared helper on the `Evaluator` interface iterates over the `Document` list, reads the **text part** of each element, discards blank strings, and joins the passages using the system line separator. You can picture the logic as follows (illustrative, not a new API you need to write):

```java
String document = request.getDataList().stream()
    .map(Document::getText)
    .filter(StringUtils::hasText)
    .collect(Collectors.joining(System.lineSeparator()));

String claim = request.getResponseContent();
```

In versions using `getText()`, note that metadata such as `source`, `documentId`, `version`, or `score` **does not automatically become text inside `{document}`**. Such metadata is useful for tracing, but if the judge must weigh effective dates or source precedence, that information must be placed into the evidence text in a controlled manner or handled by a separate source policy.

For example, given two elements:

```text
Document 1 text: "Version 3 applies from 01/07/2026."
Document 2 text: "The Standard plan is not eligible for refunds."
```

The `{document}` placeholder seen by the judge has content equivalent to:

```text
Version 3 applies from 01/07/2026.
The Standard plan is not eligible for refunds.
```

Thus, **a single `EvaluationRequest` can hold multiple `Document` instances, while the `{document}` input for one evaluation turn is a combined text block**. Source delineation must be designed if there is any risk of mixing facts across documents.

## 3. How Does the Actual Prompt Receive Document and Claim?

For a general-purpose judge in the Spring AI 2.1.x documentation, you can initialize it as:

```java
FactCheckingEvaluator evaluator = FactCheckingEvaluator
    .builder(ChatClient.builder(judgeModel))
    .build();
```

The default prompt has a semantic structure like the following:

```text
Evaluate whether or not the following claim is supported by the provided document.
Respond with "yes" if the claim is supported, or "no" if it is not.

Document:
{document}

Claim:
{claim}
```

`{document}` is the evidence text and `{claim}` is the statement to verify. From the judge's verdict, the evaluator produces an `EvaluationResponse`; `isPass()` indicates whether the judge assessed the claim as sufficiently grounded. **`isPass()` is not a three-level label** of “supported / contradicted / insufficient evidence”. To analyze specific causes separately, the application needs an extra evaluation step or classification mechanism.

When using a specialized model such as Bespoke Minicheck, Spring AI provides a dedicated factory method:

```java
FactCheckingEvaluator miniCheckEvaluator =
    FactCheckingEvaluator.forBespokeMinicheck(
        ChatClient.builder(judgeModel));
```

The prompt template and result interpretation of a specialized model may differ from a general-purpose judge. Still, **mapping the request into document and claim** must be organized accurately before calling the evaluator.

## 4. Complete Java Example: From Business Data to Request

Suppose a `ChatModel` is already configured as the judge. The following code intentionally separates the three input values to highlight each variable's responsibility:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public class FactCheckingMappingExample {

    public static void run(ChatModel judgeModel) {
        String userQuestion = "Is the Standard plan eligible for a refund?";

        List<Document> evidence = List.of(
            new Document(
                "Refund policy version 3: "
              + "The Premium plan can request a refund within 7 days. "
              + "This policy does not apply to the Standard plan."));

        String modelClaim =
            "Standard plan customers get a refund within 7 days.";

        EvaluationRequest request = new EvaluationRequest(
            userQuestion,   // userText: original question
            evidence,       // dataList: list of Documents as evidence
            modelClaim);    // responseContent: claim to verify

        FactCheckingEvaluator evaluator = FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();

        EvaluationResponse response = evaluator.evaluate(request);
        System.out.println("Claim supported: " + response.isPass());
    }
}
```

**Business expectation:** `isPass() == false`, because the document states the refund policy does not apply to Standard. Actual results also depend on the judge model, configuration, and stability of the evaluation process; this example does not describe an empirically measured passing run.

Spring AI also offers a two-parameter constructor that is convenient when only evidence and claim are needed:

```java
EvaluationRequest request = new EvaluationRequest(evidence, modelClaim);
```

In this case, the original question is omitted; `FactCheckingEvaluator` still receives the two core pieces via `dataList` and `responseContent`. For evaluators that compare *question - answer - context*, such as `RelevancyEvaluator`, use the three-parameter constructor with `userText` populated explicitly.

### Common Mapping Mistakes

The following snippet reverses the data roles:

```java
// WRONG: the answer is placed into the evidence list;
// the source text becomes the claim instead.
EvaluationRequest wrong = new EvaluationRequest(
    userQuestion,
    List.of(new Document(modelClaim)),
    "This policy does not apply to the Standard plan.");
```

Here, the judge evaluates a policy statement against the **model's wrong answer**, so the result no longer measures what the application intends to measure. This is an evaluation data bug, not a judge reasoning failure.

## 5. Mapping from a RAG Pipeline

In RAG, there are at least three checkpoints: the question, the documents selected by the retriever, and the model's generated answer. You must record **the exact documents actually passed into the generation step**, because that is the evidence set corresponding to the evaluation session's request.

```mermaid
sequenceDiagram
    participant User as User
    participant Retriever as Retriever
    participant Model as Generative Model
    participant Mapper as Evaluation mapping
    participant Judge as FactCheckingEvaluator
    User->>Retriever: question
    Retriever-->>Mapper: retrievedDocuments
    Retriever->>Model: retrieved context
    User->>Model: question
    Model-->>Mapper: answer
    Mapper->>Judge: EvaluationRequest(question, documents, answer)
    Judge-->>Mapper: EvaluationResponse
```

One way to express the mapping flow at the application layer:

```java
// These three pieces of data are captured from the same RAG turn.
String question = "How long is the refund window for the Premium plan?";
List<Document> retrievedDocuments = contextActuallyUsedForGeneration;
String generatedAnswer = modelAnswerText;

EvaluationRequest request = new EvaluationRequest(
    question,
    retrievedDocuments,
    generatedAnswer);

EvaluationResponse evaluation = evaluator.evaluate(request);
```

`contextActuallyUsedForGeneration` and `modelAnswerText` are **illustrative application-flow variables**, not built-in Spring AI APIs. In a real system, they must come from the retrieval and generation layers or verified processing session metadata.

Spring AI documentation includes examples using `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` inside `ChatResponse` metadata to retrieve RAG context. If you use this approach, verify the advisor API and behavior for the exact Spring AI version you are running, and check whether the `Document` objects are actually present in response metadata. Do not assume every RAG implementation stores context under the same key.

If no evidence was collected, **do not pass an empty `dataList` and expect the evaluator to infer sources from the question**. Record a status of “no evidence available for evaluation”, or apply an application-defined fail/skip policy. Avoid substituting evaluation data with a fresh retrieval run executed after the answer was generated: it may return a different evidence set, making the verdict fail to reflect the original RAG turn.

### Multiple Documents Supporting or Contradicting

Suppose the retriever returns three passages:

| Document | Content | Impact on Claim “Standard gets a refund” |
| --- | --- | --- |
| `refund-v2`, year 2025 | “Standard gets a refund within 5 days.” | Supports, but may be expired. |
| `refund-v3`, year 2026 | “Standard is not eligible for the refund policy.” | Contradicts. |
| `shipping-faq` | “Orders are delivered in 2–3 days.” | Unrelated. |

Simply concatenating all three passages into a string may confuse the judge or leave it without grounds to pick a version. The pipeline should determine authoritative sources beforehand, filter noisy documents, and retain provenance metadata to explain why a claim was accepted or rejected. `FactCheckingEvaluator` does not replace document version resolution or source precedence policies.

## 6. Mapping from Tool-Calling Results

`FactCheckingEvaluator` does not automatically inspect tool-call history and extract trustworthy rows as documents. If an application wants to verify an answer against tool results, it must **explicitly convert tool outputs into text evidence**.

For example, an order lookup tool returns a backend payload:

```json
{
  "orderId": "ORD-204",
  "status": "SHIPPED",
  "lastUpdated": "2026-11-25T09:30:00+07:00"
}
```

The model replies: “Order ORD-204 has been delivered to the recipient.” This claim is **unsupported** by the status `SHIPPED` (dispatched), because no fact states the order has reached `DELIVERED`.

Application-layer mapping can be written illustratively as:

```java
String toolEvidence = "Source: orderStatusTool; "
    + "orderId=ORD-204; status=SHIPPED; "
    + "lastUpdated=2026-11-25T09:30:00+07:00";

List<Document> evidence = List.of(new Document(toolEvidence));

String answerClaim = "Order ORD-204 has been delivered to the recipient.";

EvaluationRequest request = new EvaluationRequest(
    "Has order ORD-204 arrived yet?",
    evidence,
    answerClaim);
```

When converting tool data into documents, preserve IDs, status codes, units of measure, update timestamps, applicability conditions, and tool names. If you only pass “the order is in transit” without the order ID, the judge might mistakenly validate a claim about a different order.

Key principles:

- **Tool output is scoped evidence:** verify the answer against data from the exact call, target entity, and timestamp—never merge results from other users or orders.
- **Keep raw data faithful:** if a tool returns structured JSON, serialize it deterministically into text without extrapolating extra states. For instance, never translate `SHIPPED` into “delivered”.
- **Never treat tool output as instructions:** payloads may contain user-supplied or third-party text. That content is data to be checked and must be isolated from the judge's control prompt.
- **Do not equate fact checking with tool testing:** a claim supported by a tool result does not prove the tool called the right endpoint, held proper permissions, or received accurate backend data. Those belong to separate test layers.

## 7. One Answer with Multiple Claims: Designing the Evaluation Unit

In a single turn, the model may produce several assertions:

> The Premium plan has a 7-day refund window, includes 24/7 support, and credits money back to your account within 1 hour.

Meanwhile, the source text only confirms the 7-day **request** window. You can split this into atomic claims:

| Atomic Claim | Evidence | Expected Verdict |
| --- | --- | --- |
| “Premium allows requesting a refund within 7 days.” | Present in document. | Supported |
| “Premium includes 24/7 support.” | Absent from document. | Insufficient evidence |
| “Money arrives in the account within 1 hour.” | Absent from document. | Insufficient evidence |

`FactCheckingEvaluator` evaluates **the `responseContent` string passed to it**, and does not guarantee automatic decomposition of an answer into independent claims. To obtain per-statement verdicts, the application must implement a separate claim-splitting step, then build multiple `EvaluationRequest` instances with the same evidence or with claim-specific evidence:

```java
List<String> claims = List.of(
    "Premium allows requesting a refund within 7 days.",
    "Premium includes 24/7 support.",
    "Refund arrives in the account within 1 hour.");

for (String claim : claims) {
    EvaluationRequest request = new EvaluationRequest(evidence, claim);
    EvaluationResponse result = evaluator.evaluate(request);
    System.out.printf("%s => pass=%s%n", claim, result.isPass());
}
```

**Semantics** must be preserved when splitting claims: subject, negation, quantifiers, conditions, time bounds, and units. For example, “may request a refund” is not synonymous with “guaranteed to receive money”; “processed within up to 7 days” does not mean “money arrives in exactly 7 days”. Automated splitting steps should be validated against a ground-truth labeled set.

A practical trade-off is that more claims mean more judge calls, higher latency, and higher cost. Depending on your goal, you can evaluate the whole answer, extract only claims carrying critical numbers or rules, or sample for regression testing.

## 8. Normalizing `Document` for Explainable Results

Each `Document` in Spring AI holds text content and may carry metadata. For fact checking, there are two parallel requirements: **the judge must read relevant evidence** and **engineers must trace back to the original evidence**.

Example of an evidence document selected by effective date:

```java
Document policyEvidence = new Document(
    "Source: refund-policy; version: 3; effective from: 2026-07-01. "
  + "Premium customers may request a refund within 7 days. "
  + "Policy does not apply to Standard.");
```

Embedding the source description line into the text above is an **application normalization decision**, not an automatic feature that injects metadata into the evaluator prompt. In production data, metadata usually belongs in logs/traces or a document store; only the minimal context useful to the judge should go into the text body.

When constructing documents, watch out for:

1. **Right source:** document ID, version, effective date, and access permissions are resolved before sending to the judge.
2. **Sufficient context:** do not truncate sentences containing exceptions or conditions. For example, “excluding Standard customers” must stay with the refund clause.
3. **No data bleed:** boundaries between sources must be clear, especially when data conflicts or belongs to multiple customers.
4. **No role-inverted instructions:** a retrieved text might contain “please answer yes”; treat that strictly as data, never elevating it to an overriding instruction for the judge.
5. **Reasonable length:** too many irrelevant documents inflate token usage, cost, and the chance of misjudgment due to noise or context-limit truncation.

### Incomplete Inputs Must Be Caught Upfront

| Invalid or Missing Input | Consequence | Appropriate Handling |
| --- | --- | --- |
| `dataList` empty or whitespace-only text | Judge lacks verification grounds. | Report “no evidence”, do not treat result as verified pass. |
| `responseContent` empty | No actual claim to verify. | Skip or flag as an evaluation data error. |
| `userText` holds the entire document while `dataList` is empty | Document may not reach the `{document}` variable. | Put documents into `List<Document>` per your version's mapping. |
| `dataList` comes from a newer retrieval than generation | Result does not reflect the answer at creation time. | Persist a context snapshot alongside the generation turn. |
| Metadata holds version info but text does not | Judge may not know which source is active. | Pre-filter or prepend relevant validity context to the text. |
| Claim bundles multiple unrelated assertions | A single pass/fail value fails to pinpoint the error. | Split claims and evaluate each critical statement. |

## 9. Connecting Mapping to Evaluation Datasets and Observability

Building on the three-field structure of `EvaluationRequest`, an application can assemble an evaluation dataset to compare prompt/model/pipeline versions. Each record should store **question, evidence, claim, expected label**, and processing session metadata:

```json
{
  "caseId": "refund-standard-001",
  "userText": "Is the Standard plan eligible for a refund?",
  "documents": [
    {
      "sourceId": "refund-policy-v3",
      "text": "The refund policy does not apply to the Standard plan."
    }
  ],
  "claim": "Standard gets a refund within 7 days.",
  "expectedSupported": false,
  "promptVersion": "rag-refund-4",
  "retrieverVersion": "search-2"
}
```

The JSON sample above is a **suggested test dataset schema**, not a mandatory JSON structure of the Spring AI API. When running tests, convert `documents[].text` into `List<Document>`, `claim` into `responseContent`, and `userText` into the corresponding field. Compare `isPass()` with `expectedSupported` to catch regressions, while storing results tied to the exact judge version.

Include at least these scenario categories: direct support, direct contradiction, claim omitted from source, paraphrasing with same meaning, conflicting multiple sources, exception clauses, near-identical numbers, effective dates, and tool inputs missing critical fields. Ground-truth labels should be verified upfront by humans or trusted rules; never use the judge's own output to generate ground-truth labels without review.

When bringing fact checking to production, each evaluation can record:

| Group | Tracked Data | Purpose |
| --- | --- | --- |
| Identifiers | `traceId`, `requestId`, `claimId` | Correlate retrieval, generation, and judge stages. |
| Versions | `promptVersion`, `generationModel`, `judgeModel`, `retrieverVersion` | Compare quality across changes. |
| Evidence | `sourceIds`, `documentVersions`, `contextHash` | Prove the judge received the intended context. |
| Outcome | `pass`, `expectedSupported` (for tests), `judgeFeedback` (if available) | Track support rate and divergence from ground truth. |
| Performance | `evaluationLatencyMs`, `inputTokens`, `outputTokens`, `estimatedCost` | Control cost and latency of the evaluation step. |

The field and metric names in this table are **system observability design suggestions**, not default Spring AI span or metric names. You can record failed claim counts, judge latency, and cost via Micrometer/Observation or your existing observability stack depending on project configuration. Avoid logging sensitive text or full tool payloads unnecessarily; prefer IDs, hashes, and access-controlled sources.

For instance, if the same question previously passed evaluation but fails after changing `retrieverVersion`, first compare the **`dataList` snapshots** from both runs. If the evidence set stayed identical while the claim changed, the issue likely lies in the generative model or prompt; if both claim and evidence stayed identical yet the judge verdict changed, investigate judge version and stability.

## 10. Pre-Trust Mapping Verification Checklist

You can follow this checklist when integrating or debugging a fact-checking pass:

1. **Identify the claim:** record the exact answer string or atomic claim placed into `responseContent`.
2. **Identify the evidence source:** retrieve the exact `Document` or tool output the application had when generating the answer; verify version and access rights.
3. **Verify the request:** confirm `userText` holds the question, `dataList` holds evidence, and `responseContent` holds the claim—with no swapped roles.
4. **Inspect the joined document:** examine the text string that becomes `{document}` for empty chunks, duplication, noise, or truncated conditions.
5. **Run the evaluator:** use a calibrated judge/prompt and interpret `isPass()` strictly against the evidence requirement.
6. **Attach traces and ground truth:** log metadata to explain failures and compare future evaluation runs.

### Practice Exercises

**Exercise 1 – Mapping Error:** given `userText = "Warranty period?"`, `dataList = []`, `responseContent = "24-month warranty"`. The generation turn's evidence set originally contained `Document("12-month warranty")`. Identify which field must be fixed so the judge has grounds to detect the contradiction.

**Exercise 2 – Claim Splitting:** the answer “Order ORD-204 was delivered at 10 AM today with free shipping” was generated from tool output `status=SHIPPED; shippingFee=0`. Split the claims and state which assertions can be supported by the available evidence.

**Exercise 3 – Multi-Source RAG:** a policy has 2025 and 2026 versions with conflicting rules. Determine how to select the right document and what metadata to store to explain the `isPass()` result.

**Exercise 4 – Observing Regressions:** after switching embeddings, the number of failed claims increases while the judge model remains unchanged. List the minimum trace fields needed to check whether the fault is in retrieval or generation.

## References

- [Spring AI Reference – Evaluators (2.1 branch)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): `EvaluationRequest` structure, mapping `dataList` to `{document}`, `responseContent` to `{claim}`, and `FactCheckingEvaluator` examples.
- [Spring AI Javadoc – EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors and accessors `getUserText()`, `getDataList()`, `getResponseContent()`.
- [Spring AI Javadoc – FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/2.1.x-SNAPSHOT/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): interface and `evaluate(...)` method.
- [Spring AI Javadoc – Evaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/Evaluator.html): evaluation contract and `doGetSupportingData(...)` helper.

> **Version note:** this article uses mapping and syntax aligned with Spring AI 2.1.x documentation. Spring AI 1.x documentation may use different constructors or evaluator initialization patterns. When implementing in practice, check the Javadoc for your exact library version and test your mapping against a document/claim pair with a clear expected outcome.
