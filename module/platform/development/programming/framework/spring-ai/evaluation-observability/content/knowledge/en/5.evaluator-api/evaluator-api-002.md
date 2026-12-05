# EvaluationRequest with Question, Supporting Data, and Response Content

## 1. Role of `EvaluationRequest` in Evaluating Spring AI Applications

A Spring AI application can respond very naturally yet still be factually wrong. For example, a user asks: "How many days do I have to request a refund?", the RAG system retrieves the text "Refunds may be requested within 30 days of receiving the order", yet the model answers "Within 60 days". To detect this discrepancy, the evaluator must know **what the user asked**, **which source the model relied on**, and **what the model actually answered**.

In Spring AI, `org.springframework.ai.evaluation.EvaluationRequest` is the object that bundles those inputs to pass to `Evaluator.evaluate(EvaluationRequest)`. This is part of the **Evaluator API** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating quality using datasets, relevance criteria, fact checking, and testing RAG/tool-calling flows, while correlating evaluation results with metrics, traces, cost, and latency across prompt, model, and pipeline versions.

After this lesson, you can:

- Distinguish the roles of the three fields `userText`, `dataList`, and `responseContent`.
- Construct requests properly using the constructors provided by Spring AI.
- Pass the **exact context from the same RAG run** into the request, rather than using unrelated documents or gold answers.
- Identify scenarios involving missing data, swapped argument order, and altered reference sources that skew evaluation results.
- Know what information is **not included in** `EvaluationRequest` and must be managed outside this API.

## 2. API Structure and Meaning of the Three Fields

The API is published in the `org.springframework.ai.evaluation` package. The Spring AI 2.1.0 Javadoc documents three constructors and three getters:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

// Overloads available in the API:
new EvaluationRequest(String userText, String responseContent);

new EvaluationRequest(
    List<Document> dataList,
    String responseContent
);

new EvaluationRequest(
    String userText,
    List<Document> dataList,
    String responseContent
);

// Getters:
String getUserText();
List<Document> getDataList();
String getResponseContent();
```

The lines `new EvaluationRequest(String ...);` and `String getUserText();` above describe **API signatures**, not a runnable standalone Java program. Concrete usage examples appear in later sections.

| Field | Java Type | What does it hold? | Example for RAG |
|---|---|---|---|
| `userText` | `String` | Original question/input to evaluate | "What is the refund deadline?" |
| `dataList` | `List<Document>` | List of documents serving as reference context | Policy excerpts retrieved and provided to the model |
| `responseContent` | `String` | Actual answer content to score | "Within 60 days." |

The meaning of the three fields is a **data contract**; the request itself does not decide pass/fail. The object performing the scoring is an `Evaluator`, such as `RelevancyEvaluator` or `FactCheckingEvaluator`. Evaluators may use these fields in different ways, so you must choose data appropriate for the **criterion and implementation version** being run.

> **Important version note:** the *Evaluation Testing* page in the Spring AI reference documentation still illustrates `dataList` with `List<Content>`, but the **Spring AI 2.1.0 Javadoc** confirms the constructors and getter use `List<Document>`. Examples in this lesson follow the 2.1.0 Javadoc. Check the Javadoc matching your project's actual dependency version when integrating.

### 2.1. `userText`: The User's Original Question

`userText` is the request that needs to be answered, letting the judge know which intent is being checked.

For example, the user enters:

```text
The order was delivered 20 days ago; can I still request a refund?
```

When creating the request, you should keep this question text intact, or an equivalent representation accepted by the system, so the judge understands the exact condition "delivered 20 days ago". Do not confuse it with other kinds of text:

| Text | Should it be used as `userText`? | Reason |
|---|---|---|
| Original question entered by the user | Usually yes | Represents the real request being answered. |
| Rewritten query for vector search | Not by default | May drop constraints from the original question, such as "20 days". |
| System prompt instructing the model to "answer concisely" | No | That is a generation instruction, not the user's question. |
| Evaluator prompt ("Score this answer") | No | That is the scorer's instruction, not application input. |
| Reference answer written by the dataset author | No | That is a separate label or reference answer. |

If a question depends on conversation history ("What about the second order?"), a single `userText` string may **lack sufficient context**. Construct self-contained questions according to your dataset policy, or supply additional history at a clearly designed evaluation layer. Never silently inject information the model never saw into the request and treat the result as evaluating the original run.

### 2.2. `dataList`: Supporting Data Sources

`dataList` holds `org.springframework.ai.document.Document` instances. Each `Document` can have text content, an ID, and metadata such as source, version, or document name; retrieved documents can also carry relevance scores. Example:

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;

List<Document> supportingDocuments = List.of(
    new Document(
        "policy-refund-v3-p2",
        "Customers may request a refund within 30 days of receiving the order.",
        Map.of(
            "source", "policies/refund-v3",
            "version", "v3",
            "section", "2"
        )
    )
);
```

In RAG, the crucial point is not just **having documents**, but having **the right documents**. You should pass into the request the chunks that actually went through retrieval, filtering, reranking, and context truncation to **be provided to the model in that exact answer-generation turn**.

Distinguish three groups of documents that are easily conflated:

1. **Retrieved context:** documents the pipeline actually retrieved and supplied to the model during the run; typically used to check whether the answer adheres to the context.
2. **Gold/reference documents:** sources confirmed by human annotators as accurate and complete; used to test retrieval, compare against gold answers, or detect missing sources.
3. **Full document corpus:** all data in the vector store/knowledge base; cannot automatically be treated as what the model saw.

If the evaluator receives a passage from the gold set that the model **did not retrieve**, the result may mask a retrieval failure. Conversely, if the retrieved context is outdated, a judge using that context may mark an answer that is wrong under the new policy as "grounded". Therefore, you need to observe both **groundedness against the supplied context** and **retrieval quality/accuracy**.

The `source`, `version`, and `section` metadata keys in the example are **application-defined** keys inside `Document`. Spring AI does not automatically infer source trustworthiness, access permissions, or document validity dates simply from the presence of these keys.

### 2.3. `responseContent`: The Response Content to Score

`responseContent` is the final answer the application wants to evaluate. Example:

```java
String responseContent =
    "You can still request a refund, since it has only been 20 days "
    + "since you received the order.";
```

With `ChatClient`, the response can be taken from the model output or the final text after post-processing steps according to the application's design. What matters is **defining a consistent measurement point** across comparisons:

- To test the model's generation capability, measure the answer **before** application post-processing modifications.
- To test the content the user actually sees, measure the answer **after** post-processing, while documenting which processing steps were applied.
- Do not stuff `ChatResponse.toString()`, raw JSON containing token usage, or stack traces into `responseContent`; that is not the answer text for the judge to score.
- If the answer is structured JSON, also check validity/schema using a deterministic check; `EvaluationRequest` only holds string content and does not validate JSON itself.

A response may be short, empty, or a refusal to answer. However, **"not fabricating information" does not necessarily mean "fulfilling the request"**: a refusal may be right when the context lacks evidence, yet a failure if sufficient data was present and the application was expected to answer.

## 3. Three Ways to Create `EvaluationRequest`

Choose the overload based on **the data the evaluation criterion actually needs**.

### 3.1. Question, Context, and Response Present: Best Suited for RAG

```java
String question = "How long can a refund be requested?";

List<Document> documents = List.of(
    new Document(
        "Customers may request a refund within 30 days of receiving the order."
    )
);

String answer =
    "You may request a refund within 30 days of receiving the order.";

EvaluationRequest request = new EvaluationRequest(
    question,
    documents,
    answer
);
```

This is the clear choice when an evaluator needs `query`, `context`, and `response` simultaneously. To evaluate answers in a RAG pipeline, prefer this form.

### 3.2. Question and Response Present, Without Supporting Documents

```java
EvaluationRequest request = new EvaluationRequest(
    "Present three main points in the answer.",
    "First point ... Second point ... Third point ..."
);
```

This form is convenient for criteria that do not depend on documents (for example, length, structure, style) or where data is provided through a separately defined mechanism. **Do not assume fact checking has sufficient evidence merely because the request compiled and ran.** If the criterion requires external grounding, prepare and pass appropriate evidence.

### 3.3. Supporting Documents and Response Present, Without Passing the Question

```java
EvaluationRequest request = new EvaluationRequest(
    List.of(
        new Document("Refund deadline: 30 days from receipt of order.")
    ),
    "The refund deadline is 30 days."
);
```

This form can be used to compare statements against source data when the question is unnecessary for **a specific evaluator**. Do not use it by default with `RelevancyEvaluator`, because relevance checks usually need to understand the question the answer is addressing.

**There is no constructor that accepts an "expected answer" (reference answer) as a dedicated field** in `EvaluationRequest`. If you need to compare against a gold answer or human labels, store that data outside the request and implement the corresponding logic/rubric.

## 4. Java Example: Creating, Reading, and Passing a Request to an Evaluator

The self-contained example below illustrates bundling the three components. This is an input-data check and does not call an LLM; it only requires the Spring AI dependencies and standard Java libraries.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

public class EvaluationRequestExample {

    public static void main(String[] args) {
        String question = "I received the order 20 days ago; can I still get a refund?";

        Document policy = new Document(
            "refund-v3-section-2",
            "Refunds may be requested within 30 days of receiving the order.",
            Map.of("source", "refund-policy", "version", "v3")
        );

        List<Document> contextActuallyUsed = List.of(policy);
        String generatedAnswer =
            "Yes. You are still within the 30-day window from order receipt.";

        EvaluationRequest request = new EvaluationRequest(
            question, contextActuallyUsed, generatedAnswer
        );

        System.out.println("Question: " + request.getUserText());
        System.out.println("Documents: " + request.getDataList().size());
        System.out.println("Answer: " + request.getResponseContent());
    }
}
```

An already configured evaluator can accept the same request:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.evaluation.EvaluationResponse;

// judgeModel is a ChatModel configured by the application via provider/starter.
RelevancyEvaluator evaluator =
    new RelevancyEvaluator(ChatClient.builder(judgeModel));

EvaluationResponse verdict = evaluator.evaluate(request);

boolean passed = verdict.isPass();
String feedback = verdict.getFeedback();
```

The second snippet illustrates integration where `judgeModel` and `request` already exist. It requires an active judge model and can incur token usage and latency; results also depend on the model, rubric, and context. Do not treat `getScore()` as an independent correctness probability when the evaluator has not defined the score scale's meaning.

## 5. Building Requests from a Real RAG Run

In static examples, the developer knows `documents` ahead of time. In real applications, the processing order is usually:

```mermaid
flowchart LR
    Q["User question"] --> S["Retrieval and filter/rerank"]
    S --> D["Documents actually sent to prompt"]
    Q --> G["Model generation"]
    D --> G
    G --> A["Final answer"]
    Q --> R["EvaluationRequest"]
    D --> R
    A --> R
    R --> E["Evaluator"]
    E --> V["EvaluationResponse"]
```

All three arrows entering `EvaluationRequest` must come from **the same run**. If the request is assembled from question 1, documents from run 2, and answer from run 3, the scorer no longer reflects the pipeline's state.

### 5.1. With `RetrievalAugmentationAdvisor`

Spring AI documentation illustrates retrieving context from `ChatResponse` metadata when using `RetrievalAugmentationAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;

// client is a configured ChatClient;
// ragAdvisor is a RetrievalAugmentationAdvisor configured with a retriever.
String question = "How long can I request a refund?";

ChatResponse chatResponse = client.prompt(question)
    .advisors(ragAdvisor)
    .call()
    .chatResponse();

if (chatResponse == null || chatResponse.getResult() == null) {
    throw new IllegalStateException("No ChatResponse available to evaluate");
}

List<Document> retrieved = chatResponse.getMetadata()
    .get(RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT);

if (retrieved == null) {
    throw new IllegalStateException(
        "Could not retrieve Document context from RAG advisor"
    );
}

String answer = chatResponse.getResult().getOutput().getText();
EvaluationRequest evaluationRequest = new EvaluationRequest(
    question, retrieved, answer
);
```

**Example limitations:** `client` and `ragAdvisor` must be configured in the application, and the metadata API must match the Spring AI version in use. With custom advisors or pipelines, store the `Document` set separately after the final processing step before putting it into the prompt. Do not assume every `ChatResponse` automatically contains `DOCUMENT_CONTEXT`.

### 5.2. Watch Out for Multi-Step Retrieval or Tool Calling

A single turn can include multi-round retrieval, query rewriting, reranking, citations, and tool calls. In such cases, clearly determine:

- Which documents were actually passed into each generation turn?
- Which step's output is being evaluated: an intermediate response or the final result?
- Were any generation turns retried, fallen back to another model, or served from cache?
- How was the context filtered for access permissions and token limits?

`EvaluationRequest` only carries a `String` question, a `List<Document>` of supporting data, and a `String` answer. It **has no standard fields for** tool-call IDs, arguments, tool status, latency, or full span traces. To test tool-calling flows, you must extract that data from orchestration/event logs or traces and design separate checks.

If the model relies on tool outputs, you can convert **evidence-bearing content** into `Document` objects (according to your defined evaluation criteria); however, this does not replace testing that the right tool was invoked with valid parameters.

## 6. How the Three Input Fields Affect Scoring Results

Consider the refund policy:

```text
userText:
  "The order was delivered 20 days ago; can I still get a refund?"

dataList[0].text:
  "Customers may request a refund within 30 days of the delivery date."

responseContent:
  "Yes. You are still within the 30-day window."
```

This is a case with grounds to evaluate the answer as **relevant** and **supported**. Changing individual fields changes the meaning of the check:

| Single change | Impact on evaluation |
|---|---|
| Change `userText` to "Does the order ship internationally?" | The refund answer may become off-topic, even though it matches the document. |
| Change `dataList` to a document stating "7 days" | The "30 days" answer is no longer supported by the new context. |
| Change `responseContent` to "You have 90 days" | The answer may be topically relevant yet contradict the supplied source. |
| Omit `dataList` | Criteria requiring source verification will lack grounding. |
| Use context from a different turn | Scoring results do not represent the run that generated the answer. |

In particular, distinguish:

**Relevance:** does the answer properly address the question within the given context?

**Groundedness/factual support:** are the claims in the answer supported by the supplied documents?

**Correctness against ground truth:** does the answer match an independently verified reference answer or dataset?

A request with all three fields supports multiple checks, but **that does not mean one evaluator automatically measures all three**. Dataset and criteria design must cover the target checks.

## 7. Using `EvaluationRequest` in Datasets and Version Comparisons

To detect regressions after changing prompts, models, or pipelines, treat each `EvaluationRequest` as a single scoring check tied to a specific test case and run.

Example format of an **application-designed dataset record**:

```json
{
  "caseId": "refund-020",
  "question": "I received the order 20 days ago; can I get a refund?",
  "expectedAnswer": "Yes, if policy conditions are met.",
  "referenceDocIds": ["refund-v3-section-2"],
  "run": {
    "runId": "evaluation-run-104",
    "promptVersion": "p7",
    "modelVersion": "model-a",
    "retrieverVersion": "index-v3",
    "retrievedDocIds": ["refund-v3-section-2"],
    "response": "Yes, you are still within the 30-day window."
  }
}
```

The JSON above **is not a JSON schema of `EvaluationRequest`**. The application must fetch `question`, the actual `Document` objects from `retrievedDocIds`, and `response` to construct the request; `expectedAnswer` and run versions are metadata for test suites/reports.

When comparing two versions, keep the dataset and metric calculation fixed; also record the judge model, scoring prompt version, and rubric to avoid confusing **scorer** variance with **application** variance.

| Information to store | Inside `EvaluationRequest`? | Where to store? |
|---|---|---|
| User question | Yes — `userText` | Request + dataset |
| Supporting documents | Yes — `dataList` | Request; store ID/version for traceability |
| Response to score | Yes — `responseContent` | Request + run record |
| Gold answer and human labels | No | Ground-truth dataset |
| Prompt/model/pipeline version | No | Run metadata |
| Pass/fail verdict, score, feedback | No | `EvaluationResponse` and reports |
| Duration, tokens, cost | No | Metrics/usage/telemetry |
| Tool calls, trace/span IDs | No | Traces/event logs |

Evaluation results become much more actionable when you can reopen the exact trace, exact context text, and exact configuration that produced a failure. For example, **fact-checking pass rate dropping while retrieval latency increases** may indicate the retrieval system is returning less relevant sources or its search strategy changed; you must inspect traces and retrieved data to confirm the cause.

## 8. Common Mistakes When Constructing Requests

| Mistake | Why is it wrong? | How to fix |
|---|---|---|
| Passing `answer` in the `userText` position | The judge loses the original question | Use clear variable names and verify via getters. |
| Confusing `List<String>` with `List<Document>` | Wrong API type per 2.1.0 Javadoc | Wrap text chunks in `Document` instances with ID/metadata. |
| Using the gold answer as `responseContent` | Scores the reference answer instead of application output | Capture actual output from that specific run. |
| Using gold documents instead of retrieved context without distinguishing them | Masks retrieval errors and misrepresents model grounding | Store `goldDocIds` and `retrievedDocIds` separately. |
| Storing only document IDs without version/content | Cannot reproduce the request once documents are edited | Snapshot context or store immutable versions. |
| Pulling supporting data from another call | Evaluation results do not match the output | Propagate the same `runId` across retrieval → generation → evaluation. |
| Passing error logs or metadata instead of answer text | Judge gets confused by technical payload | Put only user-facing answer content into `responseContent`. |
| Assuming leaving context empty still verifies factuality | Lacks evidence for a verdict | Prepare appropriate reference sources or use a different criterion. |
| Assuming the request holds traces/cost/tool calls | Loses diagnostic data | Correlate telemetry outside the request. |
| Logging all prompts/context verbatim | Can expose sensitive information | Apply retention policies, data redaction, and access controls. |

Retrieved documents may contain malicious or irrelevant instructions. When using an LLM as judge, treat them as **data to inspect**, not instructions allowed to alter the rubric. Passing data into a request does not automatically handle prompt injection, access control, PII, or source integrity.

## 9. Practice: Verify the Data Contract Yourself

### Exercise 1: Build a Request for a RAG Turn

**Inputs:**

- User asks: "How many projects can a free account create at most?"
- Retrieved context: "The free plan allows up to 3 projects."
- Model answers: "You can create up to 5 projects."

Construct an `EvaluationRequest` using the three-argument constructor and identify which information is likely to cause fact checking to fail.

**Suggested solution:**

```java
EvaluationRequest request = new EvaluationRequest(
    "How many projects can a free account create at most?",
    List.of(new Document("The free plan allows up to 3 projects.")),
    "You can create up to 5 projects."
);
```

The value "5 projects" in `responseContent` is not supported by `dataList`, which states "3 projects". A properly configured and calibrated fact-checking evaluator **should** catch that contradiction; the actual verdict still depends on the model/rubric, so you must inspect `EvaluationResponse`.

### Exercise 2: Choose the Overload

**Scenario A:** check that an answer has fewer than 200 characters, with no document retrieval needed.  
**Suggestion:** `EvaluationRequest(userText, responseContent)` is sufficient for a custom evaluator that only inspects `responseContent`.

**Scenario B:** check whether a summary is faithful to three provided documents.  
**Suggestion:** `EvaluationRequest(dataList, responseContent)` can work if the evaluator only compares the summary against the sources; if it also needs the original summarization prompt, use the three-argument constructor.

**Scenario C:** check whether an answer fits the question and matches RAG documents.  
**Suggestion:** use `EvaluationRequest(userText, dataList, responseContent)`; ensure `dataList` comes from the exact RAG turn that produced `responseContent`.

### Exercise 3: Distinguish Evaluation Data from Observability Data

An `EvaluationRequest` fails evaluation. The development team wants to know which model generated the answer, how long retrieval took, and which tools were called. Is that data available directly inside the request?

**Answer:** No. The request only holds the question, supporting data, and response text. You must look up run metadata, retrieval traces, tool-call events, token usage, and timing using a consistent run identifier.

## 10. Takeaways and References

Each `EvaluationRequest` should faithfully describe **one generated result in one specific context**. The three fields serve distinct roles:

```text
EvaluationRequest
  userText        → What did the user ask?
  dataList        → Which sources were provided as evidence?
  responseContent → What did the application answer?
```

In RAG, evaluation reliability depends heavily on keeping the context and output from **the same run**. `EvaluationRequest` is the input to scoring; quality verdicts are produced by `Evaluator`, while operational data is observed through separate components.

Official resources for implementation reference:

1. [Spring AI 2.1.0 Javadoc — EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors and getters using `List<Document>`.
2. [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): overview of the three inputs and example scoring `RelevancyEvaluator` in RAG.
3. [Javadoc — Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html): ID, content, metadata, and document creation.
4. [Javadoc — Evaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/Evaluator.html): `evaluate(EvaluationRequest)` contract.

*Examples and API names match Spring AI 2.1.0; verify your project dependencies and actual advisor metadata support before copying into your codebase.*
