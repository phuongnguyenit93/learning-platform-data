# RelevancyEvaluator: Providing the Question, Response, and Supporting Data

## 1. Lesson Objectives

A Spring AI application using RAG or tool calling can produce a very natural-sounding response that still **misses the question**, **ignores relevant data**, or **relies on documents that do not belong to the run**. To evaluate response quality, the evaluator must see the exact same supporting information used as grounding, rather than seeing an isolated answer alone.

In Spring AI, `RelevancyEvaluator` takes an `EvaluationRequest` with three parts:

1. **User question (`userText`):** what task was the system asked to solve?
2. **Model response (`responseContent`):** what did the system actually answer?
3. **Supporting data (`dataList`):** RAG documents or reference data used to determine whether the response is relevant to the question and context.

This lesson dives into **how to prepare, pass, and verify these three inputs**. This is one step in evaluating Spring AI application quality with a test dataset, alongside fact checking, RAG/tool flow testing, and observing metrics, traces, cost, and latency across prompt/model/pipeline versions.

After this lesson, you will be able to construct an `EvaluationRequest` with the right data types; write a single-case evaluation test; extract the retrieved `Document` instances in RAG for judging; and avoid bias caused by passing the wrong question, wrong response, or wrong sources.

## 2. Big Picture: What Does One Evaluation Case Need?

Suppose an application advises shoppers on store policies:

| Role | Example Value |
| --- | --- |
| Question | "How long can online orders request a return or exchange?" |
| Document A (retrieved) | "Customers may request a return or exchange for online orders within 14 days of receiving the goods." |
| Document B (retrieved) | "Returned products must meet the original-condition requirements under the policy." |
| Answer | "Customers may request a return or exchange within 14 days of receiving the goods." |

The evaluator checks **whether the answer properly addresses the question based on the provided documents**. In the example above, this is a case *expected to be relevant*; the actual result from the judge LLM can vary depending on the model and evaluation prompt.

~~~mermaid
flowchart TD
    U["Original question"] --> Q["userText: String"]
    R["Retriever / tool data"] --> D["dataList: List<Document>"]
    A["Final answer"] --> C["responseContent: String"]
    Q --> ER["EvaluationRequest"]
    D --> ER
    C --> ER
    ER --> E["RelevancyEvaluator.evaluate(...)"]
    E --> V["EvaluationResponse: isPass()"]
~~~

The three inputs have **distinct roles**. If you put the test author's expected answer into `dataList` when the generator model never saw that data, the evaluation no longer reflects the actual RAG run. Similarly, if `userText` is not the question actually processed, the judge may fail an answer that was valid in the real context.

## 3. EvaluationRequest Structure in Spring AI

The evaluation interface is:

~~~java
@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
~~~

Key APIs:

| Type / Method | Purpose |
| --- | --- |
| `EvaluationRequest(String userText, List<Document> dataList, String responseContent)` | Passes the complete question, context, and response. |
| `getUserText()` | Reads the provided question. |
| `getDataList()` | Reads the list of supporting documents. |
| `getResponseContent()` | Reads the response string to evaluate. |
| `RelevancyEvaluator.evaluate(request)` | Calls the judge model and returns `EvaluationResponse`. |
| `EvaluationResponse.isPass()` | Reads the pass / fail verdict. |

In the Spring AI 2.1 API, `dataList` has type `List<Document>`, where `Document` belongs to the `org.springframework.ai.document` package. Do not substitute `List<String>` when calling the three-argument constructor: convert text content into `Document` objects.

`EvaluationRequest` also provides two-argument constructors for other scenarios (`userText` and `responseContent`, or `dataList` and `responseContent`). **For RelevancyEvaluator and RAG, use the three-argument constructor** so the judge has both the query and the supporting sources. Just because a constructor allows omitting context does not mean it can measure relevance against source documents.

### 3.1. Question: `userText`

`userText` should be the actual question the application received or processed for that turn, not a rewritten question crafted by a tester after seeing the answer.

Example:

~~~java
String userText =
        "What is the return window for online orders?";
~~~

Things to keep in mind:

- Preserve the user's subject and important conditions ("online", "from the delivery date").
- Do not mix case A's question with case B's response and documents.
- For follow-up questions like "What about in-store purchases?", conversation history or the disambiguated query may need to be placed into an **intentional evaluation context**; record both the original question and the clarified version for traceability. Do not silently alter the question's meaning without logging it.
- Do not stuff the entire system prompt or trace into `userText` just to give the judge more information.

### 3.2. Response: `responseContent`

`responseContent` is the **final text the user receives** after the answer-generation step:

~~~java
String responseContent =
        "Customers may request a return or exchange within 14 days from the delivery date.";
~~~

Do not pass the prompt sent to the model, the query sent to the vector store, internal reasoning content, or the full JSON response if the goal is to evaluate the user-facing response text.

If the generation API returns structured output, identify the text field the user actually reads and keep the same convention when comparing versions. For example, a case containing both an answer and citations may require evaluating the full displayed response rather than only the first sentence.

### 3.3. Supporting Data: `dataList`

`dataList` is a list of `Document` objects containing the evidence or context for evaluation:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;

List<Document> supportingData = List.of(
    new Document("Policy: online orders may request a return or exchange "
        + "within 14 days of receiving the goods."),
    new Document("Condition: products must remain in original condition "
        + "according to the return policy.")
);
~~~

Each `Document` holds text content and may carry source metadata. In RAG tests, keep **the exact chunks retrieved and supplied to the generator**, matching the content, count, and order of that run. An on-topic document outside the actual retrieved set should not be added just to "help" the judge.

If the data comes from a SQL table, API response, or function result, you can convert the portion **actually returned by the tool** into `Document` instances as context, and clearly define what the score means in the rubric. This does not mean `RelevancyEvaluator` evaluates tool correctness or database accuracy on its own.

## 4. Complete Example: Evaluating Three Manually Prepared Values

A simple Java example helps verify how data is wired before connecting a retriever. Assume the project already has a configured `ChatModel` bean and you are in a service or test with a `judgeModel` variable:

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public final class RelevancyCheck {

    private final RelevancyEvaluator evaluator;

    public RelevancyCheck(ChatModel judgeModel) {
        this.evaluator =
                new RelevancyEvaluator(ChatClient.builder(judgeModel));
    }

    public EvaluationResponse check(String question,
                                    List<Document> supportingData,
                                    String generatedAnswer) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Missing question");
        }
        if (generatedAnswer == null || generatedAnswer.isBlank()) {
            throw new IllegalArgumentException("Missing answer");
        }
        if (supportingData == null || supportingData.isEmpty()) {
            throw new IllegalArgumentException("Missing supporting data");
        }

        EvaluationRequest request = new EvaluationRequest(
                question,
                supportingData,
                generatedAnswer
        );

        return evaluator.evaluate(request);
    }
}
~~~

How to call it:

~~~java
RelevancyCheck checker = new RelevancyCheck(judgeModel);

String question = "How long can online orders be returned or exchanged?";
List<Document> sources = List.of(
    new Document("Online orders may request a return or exchange within 14 days "
        + "from the time of delivery.")
);
String answer = "Customers have 14 days from delivery to request a return or exchange.";

EvaluationResponse evaluation = checker.check(
        question,
        sources,
        answer
);

System.out.println("Relevancy pass: " + evaluation.isPass());
~~~

The value `true` is a **reasonable expectation** for this example, but it cannot be guaranteed until executed with a specific judge model. `RelevancyEvaluator` uses an LLM to make a judgment; it does not perform a deterministic string comparison. The input validation checks in this example are an **application defensive convention**, not a mandatory requirement across all of Spring AI.

To inspect the assembled data **before incurring judge call costs**, you can check the three getters:

~~~java
EvaluationRequest request =
        new EvaluationRequest(question, sources, answer);

System.out.println(request.getUserText());
System.out.println(request.getDataList().size());
System.out.println(request.getResponseContent());
~~~

In a real application, avoid printing questions, documents, and responses directly to logs if they may contain private data.

## 5. Passing the Exact Supporting Documents from a RAG Turn

A common mistake is running RAG to generate an answer, and then calling the retriever a **second time** to fetch "context for the evaluator." Because the query, vector index, filters, ranking order, or underlying data may differ, you end up evaluating against documents the generator may never have seen.

A better approach is to capture the list of `Document` objects that **the RAG turn actually used**. The Spring AI 2.1 reference documentation demonstrates retrieving context via the metadata key of `RetrievalAugmentationAdvisor`:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class RagRelevancyInputTest {

    @Autowired
    ChatModel chatModel;

    @Autowired
    VectorStore vectorStore;

    @Test
    void useExactlyTheRetrievedDocuments() {
        String question = "What is the return window for online orders?";

        RetrievalAugmentationAdvisor ragAdvisor =
                RetrievalAugmentationAdvisor.builder()
                        .documentRetriever(
                                VectorStoreDocumentRetriever.builder()
                                        .vectorStore(vectorStore)
                                        .build())
                        .build();

        ChatResponse chatResponse = ChatClient.builder(chatModel)
                .build()
                .prompt(question)
                .advisors(ragAdvisor)
                .call()
                .chatResponse();

        assertThat(chatResponse).isNotNull();

        List<Document> retrieved = chatResponse.getMetadata().get(
                RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT);

        assertThat(retrieved).isNotNull().isNotEmpty();

        String answer = chatResponse.getResult()
                .getOutput()
                .getText();

        assertThat(answer).isNotBlank();

        EvaluationRequest request =
                new EvaluationRequest(question, retrieved, answer);

        RelevancyEvaluator evaluator =
                new RelevancyEvaluator(ChatClient.builder(chatModel));

        EvaluationResponse verdict = evaluator.evaluate(request);

        assertThat(verdict.isPass()).isTrue();
    }
}
~~~

**Run prerequisites:** the test requires a `VectorStore` populated with sample return-policy documents, a `ChatModel` bean, Spring AI RAG and test dependencies, and valid model configuration. This is an **integration test that calls a live model**, so results can vary and incur cost/latency. To use a dedicated judge model, inject and pass a separate `ChatModel` bean into `RelevancyEvaluator`.

From the example above, note the three data sources:

| Parameter Passed to `EvaluationRequest` | Data Taken From |
| --- | --- |
| `question` | Variable holding the initial question sent to `ChatClient` |
| `retrieved` | `chatResponse.getMetadata().get(RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT)` |
| `answer` | `chatResponse.getResult().getOutput().getText()` |

The metadata key depends on the RAG advisor/pipeline used. If the application switches to `QuestionAnswerAdvisor` or a custom pipeline, extract context from the exact mechanism that pipeline provides. Do not assume all advisors share the same metadata key.

If the application filters, compresses, drops chunks, or modifies documents **after retrieval but before generation**, capture the final context set that the generator received; taking only the list from an earlier retrieval step may not be enough to reproduce the run.

## 6. When Supporting Data Comes from Tools (Tool Calling)

Tool-calling flows have a similar structure to RAG from an evaluation perspective: the user's question, the tool output used as grounding, and the assistant's final answer.

For example, an assistant calls an order lookup API and receives a normalized result:

~~~text
Question:
"Is order DH-204 eligible for a return?"

Result from lookup tool:
orderId=DH-204
receivedDate=2026-11-20
returnDeadline=2026-12-04
returnEligible=true

Assistant's final answer:
"Order DH-204 is still eligible to request a return,
with a deadline of 2026-12-04."
~~~

If the goal is to evaluate whether the answer **aligns with the tool result and the question**, you can package it as:

~~~java
String question = "Is order DH-204 eligible for a return?";

String toolOutput = """
        orderId=DH-204
        receivedDate=2026-11-20
        returnDeadline=2026-12-04
        returnEligible=true
        """;

String finalAnswer =
        "Order DH-204 is eligible for return until 2026-12-04.";

EvaluationRequest request = new EvaluationRequest(
        question,
        List.of(new Document(toolOutput)),
        finalAnswer
);
~~~

This is **a way to model supporting data for evaluation**, not a claim that `RelevancyEvaluator` collects tool outputs on its own or understands API contracts automatically. You must capture the output returned in **that exact tool call turn** and record the rules for formatting that output.

In a multi-tool-call sequence, each output may need to be normalized with the tool name, timestamp, parameters, and data version to avoid ambiguity. If a tool returns only a status code or inconclusive data, do not insert "inferred" information into `dataList` that the generator did not have.

Checking that a response matches a tool output **does not verify that the tool's data is accurate**. To measure business correctness, validate the tool output or compare against a source of truth independently.

## 7. Normalizing Data So the Judge Can Compare Fairly

### Key Decisions

| Issue | Recommended Handling | Risk If Ignored |
| --- | --- | --- |
| A question has multiple conditions | Keep all conditions intact in `userText` | Passing an answer that only addresses part of the question |
| Answer contains multiple fields | Evaluate the final content actually displayed | Accidentally evaluating raw JSON or intermediate text |
| Multiple RAG chunks | Keep the exact content and chunk set passed to the generator | Context drift, non-reproducible results |
| Chunks carry source metadata | Keep source ID/version for debugging; do not assume metadata is automatically read as evidence by the judge | Hard to diagnose root cause when a document version is wrong |
| No documents retrieved | Record `no_context` and apply a separate test policy | Conflating retrieval failures with generation failures |
| Query rewritten during search | Log both the original question and the rewritten query | Unable to tell why the retriever fetched different documents |
| Context too long | Control size during prompt construction and log any truncation | Judge evaluates a different context or hits token limits |
| Sensitive data | Mask private info before storing traces or sending to the judge per system policy | Data leakage via logs or model providers |

Do not add the test set's "gold answer" into `dataList` when evaluating **relevance to the pipeline's actual context**, because the judge might pass the response using an answer the generator was never given. If your intent is to evaluate against a **reference answer**, treat that as a separate criterion and store it independently so RAG comparisons are not skewed.

### Quick Checklist Before Calling the Evaluator

~~~text
[ ] userText is the question from the exact turn being evaluated
[ ] responseContent is the final response from that same turn
[ ] dataList contains the Document objects actually used as grounding
[ ] No context swapped across cases or versions
[ ] Missing-context cases have an explicit handling policy
[ ] IDs / versions recorded to reproduce source, prompt, model, and judge
[ ] Private data handled according to applicable policy
~~~

## 8. Connecting Evaluation Datasets with Observability

Each `EvaluationRequest` represents **a single case**. When running across hundreds of cases, results begin to reveal quality shifts across versions. A test dataset template should store **controlled inputs** alongside observable metadata:

~~~json
{
  "caseId": "return-policy-01",
  "question": "How long can online orders be returned or exchanged?",
  "expectedBehavior": "State the 14-day window from the delivery date",
  "contextSourceIds": ["returns-policy:v3:chunk-02"],
  "promptVersion": "rag-prompt-07",
  "answerModelVersion": "model-a",
  "judgeModelVersion": "judge-b",
  "judgePromptVersion": "relevancy-rubric-01"
}
~~~

The example above is an **illustrative schema**, not a mandatory Spring AI JSON format. In experiments, also store **the actual context content/signature, actual answer, verdict**, retrieval latency, generation latency, evaluation latency, and token usage; store only fields permitted by data policy.

If the pass rate drops after changing a prompt or adjusting `topK`, inspect the data chain in order:

1. **Question:** did users ask harder questions, change language, or change what information was requested?
2. **Context:** did the document list change sources, drop chunks, or pull the wrong version?
3. **Response:** did the model ignore documents or introduce information outside the context?
4. **Judge:** did the judge prompt/model version change, or was there a bug in how `EvaluationRequest` was built?
5. **Operations:** do traces and metrics show retrieval, generation, or evaluation increasing latency/cost?

For example, on the same question: version A retrieves the "14 days" return-policy chunk, while version B mistakenly retrieves the "12 months" warranty chunk. If answer B fails, the root cause may be retrieval even though the generator faithfully followed the context it received. **A relevancy metric alone is not enough to conclude which step failed.**

You can compute `passRate = cases with isPass() == true / valid evaluated cases`. Only compare runs on the same case set (or a difficulty-controlled set) with the same judge criteria. Also inspect cases that flipped `PASS → FAIL` or `FAIL → PASS`, and cross-check with human evaluation when needed.

## 9. Common Pitfalls and How to Distinguish Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Right answer is marked fail | Wrong question passed or incomplete context | Inspect all three getters and the trace for the same request |
| Inconsistent pass/fail on the same case | Judge model variance or changed parameters | Record model, prompt, parameters, and judge response |
| RAG flow answers wrong despite retriever finding the document | Document not fully included in the prompt, or generator missed it | Compare retrieved documents with the context sent to the generator |
| All missing-document cases fail | Empty `dataList` in a context-based measurement | Separate `no_context` cases and refusal-to-answer rules |
| Score jumps after putting gold answer in context | Evaluation data leaked the answer to the judge | Only use sources the pipeline actually had |
| Tool-output evaluation passes, but business value is wrong | Tool returned wrong or stale data | Test the API/tool and authoritative data source separately |

**Distinction:** `RelevancyEvaluator` measures how well the response aligns with the query and provided context. Checking whether individual claims are supported by source documents typically requires `FactCheckingEvaluator` or another groundedness checker. **Retrieval** quality also needs its own separate measurement.

## 10. Practice Exercises

1. Create three `EvaluationRequest` instances with **the same question and the same document list** but three responses: on-topic and accurate, off-topic, and on-topic but contradicting the number of days. Predict the outcomes before calling the judge.
2. Add a second document containing return conditions. Observe whether an answer stating only the timeframe is judged differently when the rubric requires covering all conditions.
3. In a RAG test, extract `Document` objects from the metadata of a `RetrievalAugmentationAdvisor` turn and compare them against the chunks actually present in the generator's trace.
4. Create a `no_context` case and propose a way to test the "insufficient data to answer" behavior without conflating it with failures in sufficient-context cases.
5. Record `caseId`, `question`, `contextSourceIds`, `response`, `isPass`, `promptVersion`, and `judgeModelVersion` across two runs; identify which cases changed outcomes and document the evidence-backed cause.

**Remember:** In Spring AI, passing the right `userText`, `responseContent`, and `List<Document> dataList` determines whether the evaluation truly reflects the RAG or tool-calling turn you intend to test. Always **preserve the evidence from the same execution turn** and store sufficient metadata for reproducibility before comparing quality, metrics, traces, cost, and latency across versions.

## References

- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): meaning of the three input fields, `RelevancyEvaluator`, and example of extracting context from `RetrievalAugmentationAdvisor`.
- [Spring AI 2.1.0 API — EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors and getters for question, `Document` list, and response.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): RAG pipeline components and the flow of context documents.
