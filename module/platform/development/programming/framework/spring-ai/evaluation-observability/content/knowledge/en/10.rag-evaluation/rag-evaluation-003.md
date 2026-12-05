# Extracting Context from Advisor Metadata by Spring AI Version

> **Chapter:** RAG Evaluation  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — learn to evaluate Spring AI application quality with datasets, relevance, fact checking, and RAG/tool-calling tests; use metrics, traces, tokens, cost, and latency to analyze quality changes across prompt, model, and pipeline versions.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain how **advisor context**, **document metadata**, and **model response metadata** differ from one another.
2. Retrieve the list of `Document`s fetched by a RAG advisor from the shared advisor context, **when supported by the API and advisor in your current version**.
3. Build a metadata reader layer with type, key, and version checks instead of relying on fragile string keys.
4. Detect cases where metadata contains documents that were dropped, truncated, or altered in the final prompt; distinguish **retrieved** evidence from evidence **received by the model**.
5. Feed provenance-tracked data into relevance, fact-checking, RAG evaluation suites, and versioned trace/metric observability.

## 1. Understanding the Three Metadata Types in a Spring AI Pipeline

When configuring `ChatClient` with advisors, the pipeline can pass information between stages via a call-scoped context. This context often holds data written by advisors for downstream components to read. However, **not every advisor automatically exposes the document list**, and API shapes can change across Spring AI versions.

| Information Type | Examples | Purpose | Common Confusion |
| --- | --- | --- | --- |
| **Advisor context** | Map containing retrieved RAG documents, request parameters, intermediate data | Share data between advisors and the `ChatClient` call flow | Does not by default contain the verbatim final prompt |
| **`Document` metadata** | `source`, `title`, `page`, `tenant_id`, `revision` | Describe the provenance of each document/chunk | Not metadata for the entire model call |
| **Model response metadata** | Model ID, token usage, completion status (provider-dependent) | Measure operations and cost of the response | Does not prove which documents the model received |
| **Trace/span attributes** | `trace_id`, `advisor_name`, duration, count | Correlate and measure pipeline performance | Usually holds only IDs and counts, not full evidence |

Imagine the question “How many days in advance does the travel policy require approval?” is sent through a retrieval advisor. The advisor finds three chunks, selects two for context, and the model generates an answer. To diagnose a failure, you need to know:

- **What did the advisor find?** Read retrieval information, potentially from advisor context.
- **What was inserted into the model call?** Inspect the prompt/messages after advisors complete all transformations.
- **How did the model respond?** Read the model output and response metadata.

These three questions complement one another; do not mix up their data sources.

```mermaid
flowchart LR
    Q["Question"] --> A["RAG Advisor"]
    A --> R["Retrieval / rerank"]
    R --> AC["Advisor context metadata"]
    R --> F["Select and insert context"]
    F --> P["Final prompt/messages"]
    P --> M["ChatModel"]
    M --> O["Answer + usage"]
    AC --> E["Retrieval evaluation"]
    P --> G["Groundedness evaluation"]
    O --> G
```

Specifically, **metadata can be evidence that retrieval ran**, but it is insufficient to assert that chunks passed through context assembly and reached the model intact.

## 2. “By Version” Means Following the Actual API Contract

Spring AI versions can differ in **response object types**, **context accessor method names**, **advisor abstractions**, and **keys storing retrieved documents**. Even within the same version, two different advisors may write different data.

Instead of guessing from package names or copying snippets from the web, verify three layers:

1. **The library version actually running:** the resolved Spring AI version in the dependency graph, along with its BOM and related starters.
2. **The specific advisor type:** e.g., `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor`, or a custom advisor. They are not required to share the same metadata key.
3. **The collection point in the call:** the `ChatClient` response, callback/advisor context, or instrumentation immediately before `ChatModel`.

### Compatibility Orientation Table

| API Style in Project Code | Where to Look for Context | What to Verify |
| --- | --- | --- |
| Spring AI with `ChatClientResponse` and `.call().chatClientResponse()` | Check `ChatClientResponse.context()` | Return type, and whether the advisor inserts documents into the map |
| Older Spring AI using advised request/response or other advisor callbacks | Read the context passed to the advisor at the corresponding hook | Callback signature, context lifecycle, and how context is exposed outward |
| Custom advisor injecting context into the prompt | Define your own key/contract, record used documents, and expose the record | Do not label it “standard Spring AI metadata” if it is an internal key |
| Streaming or tool/multi-call flows | Collect context in per-call or per-advisor instrumentation | Whether full context can be recovered via a final response object |

**The table above describes API patterns to check, not fixed method names across all releases.** In practice, some versions provide `ChatClientResponse.context()` and a key on `QuestionAnswerAdvisor`; when adapting code, verify that the class/method/key exists in your exact dependencies. Never assume API names from one release branch apply to another.

### Version Contract Verification Checklist

Before writing code:

- Identify the resolved `org.springframework.ai` version in your dependency graph. With Gradle, inspect via `dependencyInsight` or `dependencies`; with Maven, inspect the dependency tree. Keep Spring AI modules aligned with the active BOM.
- Check the `chatClient.prompt(...).call()` signature and the terminal method that returns the full result. A text-only method such as `content()` typically **does not expose** advisor context.
- Identify the retrieval key published by the advisor in that version, if any. Prefer **public constants** over typing an assumed string literal.
- Inspect the actual value in context: `List<Document>`, a wrapper, or another type? If absent, represent the state as **unobservable**—never treat missing data as “the retriever found nothing.”
- Check when data is written in the pipeline: before or after filtering, compression, reranking, or context truncation.

That last point is crucial. Even if two versions both return a `List<Document>`, the meaning of that list changes if the advisor reorders processing steps.

## 3. Example: Reading Metadata from `ChatClientResponse` When Supported

Some Spring AI variants support a `ChatClient` call pattern that retrieves the full response object:

```java
// Conditional example: use only if your project's Spring AI version
// provides .call().chatClientResponse() and ChatClientResponse.context().
var response = chatClient.prompt()
        .user("How many days in advance must a travel request be submitted?")
        .call()
        .chatClientResponse();

if (response == null) {
    throw new IllegalStateException("ChatClientResponse is missing");
}

var advisorContext = response.context();
// advisorContext is the context shared by advisors at the ChatClient layer.
// Fetch the value using the key published by the advisor in your exact version.
```

**Read the right object:** `response.context()` in this pattern represents the advisor context. By contrast, `response.chatResponse()` (if provided by the API) leads to the model response and may contain usage or provider metadata. The two sources are not interchangeable.

### Where Does the Metadata Key Come From?

Suppose your version's adapter exposes a public key for retrieved documents. A conditional usage pattern is:

```java
// Compiles only if QuestionAnswerAdvisor in your active dependency
// actually publishes the RETRIEVED_DOCUMENTS constant.
String key = QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS;
Object rawDocuments = advisorContext.get(key);
```

Some API versions place this data into the context under a key defined by `QuestionAnswerAdvisor`. **Do not assume** `RetrievalAugmentationAdvisor` or custom advisors use the same constant. If your version does not publish that constant, check the contract of that advisor and write a dedicated adapter; do not “probe around” multiple string keys in production code.

If the application uses streaming, returns only `content()`, or uses an API without `ChatClientResponse.context()`, you may need to collect data directly inside a callback/advisor, or create an advisor dedicated to recording provenance. Do not force-cast a response object lacking context or treat a missing API as a retrieval failure.

## 4. Writing a Type- and Provenance-Checked Reader

For evaluation, data must be stable and structured. You can extract a Java helper **decoupled from the `ChatClient` version**: it accepts the extracted context map and the exact key supplied by the adapter, then validates the list element types.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.ai.document.Document;

public final class AdvisorDocumentReader {
    private AdvisorDocumentReader() {}

    public enum ReadState {
        AVAILABLE, KEY_MISSING, WRONG_TYPE
    }

    public record DocumentRef(
            String documentId, String text, Map<String, Object> metadata) {}

    public record ReadResult(
            ReadState state, List<DocumentRef> documents, String reason) {}

    public static ReadResult read(
            Map<String, Object> context, String retrievedDocumentsKey) {

        Objects.requireNonNull(context, "advisor context must not be null");
        Objects.requireNonNull(retrievedDocumentsKey, "key must not be null");

        if (!context.containsKey(retrievedDocumentsKey)) {
            return new ReadResult(
                    ReadState.KEY_MISSING, List.of(),
                    "Advisor did not publish this key at the observation point");
        }

        Object raw = context.get(retrievedDocumentsKey);
        if (!(raw instanceof List<?> list)) {
            return new ReadResult(
                    ReadState.WRONG_TYPE, List.of(),
                    "Key value is not a List<Document>");
        }

        List<DocumentRef> result = new ArrayList<>();
        for (Object item : list) {
            if (!(item instanceof Document document)) {
                return new ReadResult(
                        ReadState.WRONG_TYPE, List.of(),
                        "List contains a non-Document element");
            }
            result.add(new DocumentRef(
                    document.getId(),
                    document.getText(),
                    Map.copyOf(document.getMetadata())));
        }

        return new ReadResult(
                ReadState.AVAILABLE, List.copyOf(result), "Read successfully");
    }
}
```

Code assumptions: Java 17+; `org.springframework.ai.document.Document` provides `getId()`, `getText()`, and `getMetadata()` in the active version. `Map.copyOf(...)` requires metadata to have no `null` keys or values; if real data can contain `null`, normalize or copy appropriately before storing. This reader code is a domain example and does not yet redact sensitive data or write audit logs.

Usage in the integration layer for a version supporting `context()`:

```java
// Replace retrievedDocumentsKey with a public constant (if available) or
// a key defined and controlled by your application's custom advisor.
AdvisorDocumentReader.ReadResult retrieval =
        AdvisorDocumentReader.read(
                response.context(), retrievedDocumentsKey);

switch (retrieval.state()) {
    case AVAILABLE -> {
        // May be an empty list if the advisor ran but got zero hits.
        // Correlate IDs/metadata with request_id, call_id, trace_id.
    }
    case KEY_MISSING -> {
        // Advisor output was not observed under this key:
        // check advisor configuration or version differences.
    }
    case WRONG_TYPE -> {
        // Contract mismatch; report instrumentation error instead of blind casting.
    }
}
```

### Why Distinguish `KEY_MISSING` from an Empty List?

- `KEY_MISSING`: the adapter did not see data matching the expected contract; the advisor may not have run, may belong to a different version, may use another key, or the context may not have propagated to the read point.
- `AVAILABLE` with `documents.isEmpty()`: the adapter read a **validly typed list containing zero documents**. You need further information to know whether the retriever returned empty or a filter dropped everything.
- `WRONG_TYPE`: the API/contract changed, data was overwritten, or the adapter was applied to the wrong advisor type.

Never collapse all three cases into `List.of()` and report “the retriever found no documents.” Doing so distorts retrieval success rates and RAG evaluation.

## 5. Creating a Compatibility Adapter for Spring AI Upgrades

Keep evaluation **decoupled from the context access method** by normalizing data into an internal contract.

```mermaid
flowchart TD
    A["Running ChatClient / Advisor version"] --> V{"API exposes advisor context?"}
    V -->|Yes| E["Adapter reads context + key"]
    V -->|No| I["Instrumentation inside advisor"]
    E --> N["Normalized RetrievalEvidence"]
    I --> N
    N --> T["Evaluation / Trace / Audit"]
```

Example internal contract:

```java
import java.util.List;

public record RetrievalEvidence(
        String requestId,
        String callId,
        String advisorName,
        String springAiVersion,
        String advisorContractVersion,
        String observationStage,
        boolean available,
        List<String> documentIds,
        String diagnostic) {}
```

`observationStage` can be `retrieved_candidates`, `post_filter_documents`, or `advisor_context_export`. Label the stage accurately according to **verified behavior** rather than assuming all document metadata represents the “final prompt context.”

When upgrading Spring AI, you only update the adapter that reads the API and maps keys/types. Evaluations such as `Recall@K`, `Precision@K`, breakdowns by prompt/model version, and tracing continue working against the normalized `RetrievalEvidence`.

### Step-by-Step Upgrade Strategy

1. Record the Spring AI version, advisor name, and key/value type in the currently running version.
2. Write a test running a fixed question and observe the retrieved IDs in context.
3. Upgrade dependencies; use the compiler and tests to detect removed or changed methods/constants.
4. Update the adapter for the new API; verify it preserves the same definition of candidates and retrieval timing.
5. Compare on an evaluation suite with fixed corpus, queries, `topK`, prompt, and model; record differences if advisor behavior changed.

**Do not simply rename the key until it compiles and assume semantic equivalence.** Changing from “pre-filter hits” to “post-filter documents” can make `Recall@K` scores no longer directly comparable across versions.

## 6. Advisor Metadata Does Not Always Equal Final Model Context

Suppose the golden dataset for the travel question requires two sources:

| ID | Core Content |
| --- | --- |
| `D01#2` | Submit travel request **at least 3 business days** in advance |
| `D02#1` | Approver is the **department head** |
| `D07#4` | Meal allowance policy |

In one run, we observe:

```text
advisor_context["retrieved_documents"] = [D01#2, D07#4, D02#1]
rerank_output                          = [D01#2, D02#1, D07#4]
context_before_token_limit             = [D01#2, D02#1]
prompt_final                            = [D01#2, D02#1 truncated]
answer                                  = "Submit 3 days in advance; HR approves."
```

The key `retrieved_documents` here is an **illustrative log label**, not a claim about a specific Spring AI public key.

If you only read the list from advisor context, the system appears to have both answer sources. Yet the final prompt truncated part of `D02#1` and the model answered wrongly. To determine the root cause, inspect:

- **Retrieval quality:** whether the system found all right documents; here both `D01` and `D02` were found.
- **Context assembly quality:** which segment was dropped/truncated before calling the model; here `D02` was truncated.
- **Generation quality:** whether the model followed the evidence in the final prompt or guessed “HR.”

Do not compute groundedness scores using the `Document` list from an advisor if that list does not faithfully reflect the text the model actually received. Scoring against pre-truncation metadata can **unfairly penalize or miss hallucinations**.

### Three State Types to Name Explicitly

| Suggested Field Name | What It Proves | What It Does Not Guarantee |
| --- | --- | --- |
| `retrieved_document_ids` | The advisor/retriever reported these IDs | All IDs were selected for insertion into the prompt |
| `selected_context_ids` | The pipeline intended to insert these IDs after selection/filtering | Content entering the prompt remained intact |
| `final_prompt_evidence` | Segments recorded at the boundary passing `Prompt` to `ChatModel` | The model truly “attended to” or “reasoned from” those segments |

In applications with chained advisors, observe immediately before the model call or at the provider adapter depending on the boundary you need to verify. Metadata from a context-producing advisor may be recorded before another advisor further modifies the messages.

## 7. Normalizing Provenance When Reading `Document`s from Context

A `Document` typically holds an ID, text, and metadata. Metadata fields such as `source`, `page`, `section`, or `revision` depend on the ingestion pipeline; there is no guarantee every `VectorStore`/reader produces the same structure.

When converting documents into evaluation records, normalize:

| Standard Field | Possible Source | Handling |
| --- | --- | --- |
| `chunk_id` | `Document.getId()` or ingestion-generated metadata | Ensure stability across runs |
| `source_document_id` | Metadata from the ingestion pipeline | Map chunks back to the original document |
| `source_revision` | Source version metadata | Avoid mixing old and new policies |
| `rank` | Position in the list after the observed stage | Start at 1 and specify the stage |
| `text_digest` | Hash of the observed text | Detect when a document has changed |
| `text_length` | Length of the text read | Help detect truncation/compression |
| `access_scope` | User/tenant authorization scope | Prevent leaking unauthorized sources |
| `stage` | Point where documents were captured | Distinguish retrieval, rerank, context selection |

Note that **the same source can appear across multiple chunks**. If golden labels are at the document level while retrieval outputs are at the chunk level, apply a consistent mapping rule; never count three chunks from the same document as three independent pieces of evidence if the criterion requires distinct sources.

### Example Normalized Record

```json
{
  "request_id": "req-73",
  "call_id": "call-73-answer",
  "spring_ai_version": "version-resolved-by-build",
  "advisor_name": "QuestionAnswerAdvisor",
  "advisor_contract_version": "adapter-v1",
  "observation_stage": "advisor_context_export",
  "availability": "AVAILABLE",
  "documents": [
    {
      "rank": 1,
      "chunk_id": "D01#2",
      "source_document_id": "D01",
      "source_revision": "policy-v3",
      "text_digest": "sha256:<calculated-at-runtime>"
    },
    {
      "rank": 2,
      "chunk_id": "D02#1",
      "source_document_id": "D02",
      "source_revision": "policy-v3",
      "text_digest": "sha256:<calculated-at-runtime>"
    }
  ]
}
```

The `spring_ai_version` and digest values in this example are **placeholders illustrating the schema**; real implementations must populate real values. `advisor_name` here is an example label, not a guarantee of default output structure for every `QuestionAnswerAdvisor` version.

## 8. Connecting to RAG Evaluation Metrics

In the Evaluation & Observability module, the document list in advisor context is useful for **retrieval evaluation**, provided you keep provenance and observation limits clear.

| Criterion | Minimum Input | Can Advisor Metadata Be Used? |
| --- | --- | --- |
| `Hit@K` | Golden relevant IDs + ordered document list | Yes, **if** the metadata truly contains hits at the stage being measured |
| `Precision@K` | Golden relevant IDs + top K positions | Yes, if chunk/source granularity is consistent |
| `Recall@K` | Golden relevant IDs + result list | Yes, provided labeled docs and stage definition are clear |
| Context coverage | Golden facts + **final prompt evidence** | Not enough if you only have retrieved documents |
| Answer relevance | Question + answer | Does not strictly require advisor metadata |
| Groundedness | Answer claims + **final context** | Cannot substitute candidate metadata |
| Fact checking | Answer + independent ground-truth source/corpus version | Metadata only identifies source version; insufficient to verify truth |
| Citation accuracy | Cited sentence + marker → final block | Must map to the actual sent context |

### Metric Calculation Example

With `R = {D01, D02}`, the advisor reports candidates `[D01, D07, D02]` at `K = 3`:

- `Precision@3 = 2/3 ≈ 0.67`.
- `Recall@3 = 2/2 = 1.00`.
- `Hit@3 = 1` because at least one relevant document is present.

If the final prompt drops `D02`, **retrieval Recall@3 remains 1**, while coverage of required sources in the prompt drops to `1/2`. Do not silently rename a metric after computing it on a different stage's data; report “retrieval Recall@3” and “final-context evidence coverage” distinctly.

For questions that cannot be answered from the datastore, set `R` may be empty: the standard `Recall@K` formula is undefined. Separately test missing-evidence detection and ensure the model refuses to speculate.

## 9. Combining with Traces, Metrics, Latency, and Cost

Advisor context alone does not solve all observability needs. It provides **source provenance**, while metrics and traces describe **execution behavior**.

```text
trace_id=tr-73
  request_id=req-73
    advisor.question_answer
      metadata_read_state=AVAILABLE
      retrieved_count=3
      observed_stage=advisor_context_export
      retrieved_manifest_ref=audit://req-73/retrieval
    context_assembly
      final_evidence_count=2
      truncated_evidence_count=1
    model.call
      call_id=call-73-answer
      input_tokens=1630
      output_tokens=180
      model_latency_ms=940
      prompt_manifest_ref=audit://req-73/call-73-answer
    evaluation
      retrieval_recall_at_3=1.0
      final_context_coverage=0.5
```

Span names, attributes, and figures are **illustrative**. Check your running Spring AI version and Micrometer/Tracing configuration to see whether they are emitted out of the box or require custom instrumentation. A trace missing metadata fields is not enough to conclude the advisor did not run; instrumentation might be disabled or those fields not exported.

Labels to include in **evaluation records**: `spring_ai_version`, `advisor_name`, `adapter_version`, `prompt_version`, `model_version`, `corpus_version`, `index_version`. For time-series metrics, avoid high-cardinality labels like `question`, `chunk_id`, `request_id`, or `trace_id`; keep those in controlled traces/logs or a dedicated audit store.

Do not mix **token usage** reported by the provider with estimates from an internal tokenizer; when estimating cost, record the model, pricing sheet, and effective date so comparisons remain meaningful. In multi-call pipelines, total cost and latency must sum/aggregate across all attempts, including retries.

## 10. Combining Advisors with Tool Calling

A single request can perform multiple calls:

```text
request req-90
  call-1: model decides to call tool fetchPolicy
  tool-1: returns documents D01, D02
  call-2: RAG advisor retrieves additional D03
  call-2: model receives tool message + advisor context to answer
```

If you only inspect the advisor context of `call-2`, you might see `D03` without seeing `D01`/`D02` because they came from a tool. Conversely, the advisor context of `call-1` does not prove the model saw `tool-1`'s output, since the tool ran afterward.

To evaluate the answer:

1. Record `call_id` for each model call and `tool_call_id` for each tool invocation.
2. Record document metadata from the RAG advisor **and** provenance from tool responses, preserving source and timing.
3. Cross-check everything against the **actual messages passed into that exact model call**.
4. When evaluating citations and groundedness, use final evidence; when measuring retrieval, count only the portion belonging to the retriever under evaluation.

If an advisor does not publish source metadata while a tool does, do not label tool results as “advisor retrieved documents.” Keep the two sources separate in the schema and merge them only when evaluating final context.

## 11. Testing Version-Aware Metadata Reading

Good tests verify both data types and **source semantics**. Suggested test suite:

| Scenario | Setup | Expected Result |
| --- | --- | --- |
| Valid key, `List<Document>` with two elements | Advisor publishes two hits | `AVAILABLE`, two documents in exact order |
| Valid key, empty list | Advisor publishes empty result | `AVAILABLE` and empty list; do not infer why |
| Key missing from context | Advisor missing, disabled, or API changed | `KEY_MISSING` with diagnostic; do not default Recall = 0 |
| Key holds a `String` value | Contract mismatch | `WRONG_TYPE`, no casting |
| Key holds a mixed list | `Document` and another object | `WRONG_TYPE`, do not silently drop invalid items |
| Another advisor overwrites key | Context holds unexpected data | Detect wrong type or advisor/contract mismatch |
| Spring AI version change | API/constant changed | Adapter build/tests fail loudly before release |
| Document present but truncated during prompt assembly | Context metadata retains `D02`, prompt loses facts | Retrieval and final-context coverage report different values |
| Memory/tool results present | Model context receives extra non-advisor sources | Final prompt manifest adds sources without misattributing to advisor retrieval |
| Streaming | No terminal response holding context | Capture via appropriate instrumentation point or report unavailable |

### Minimal Unit Test for the Reader

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;

// Assumes JUnit 5 and static assertions are imported.
String key = "evaluation.example.retrieved_documents";
Document doc = new Document("Business travel policy example");

var available = AdvisorDocumentReader.read(
        Map.of(key, List.of(doc)), key);
assertEquals(AdvisorDocumentReader.ReadState.AVAILABLE,
        available.state());
assertEquals(1, available.documents().size());

var missing = AdvisorDocumentReader.read(Map.of(), key);
assertEquals(AdvisorDocumentReader.ReadState.KEY_MISSING,
        missing.state());

var wrongType = AdvisorDocumentReader.read(
        Map.of(key, "not a List<Document>"), key);
assertEquals(AdvisorDocumentReader.ReadState.WRONG_TYPE,
        wrongType.state());
```

This snippet illustrates the **test body** (must be placed inside a JUnit test method with `org.junit.jupiter.api.Assertions.assertEquals` imported). The key is defined by the test itself; it is **not a standard Spring AI key**. The `Document` constructor and related APIs must be verified against your project's specific dependency version.

Integration tests should use a real or fake advisor in the exact running version, invoke `ChatClient`, and verify that the response context contains the expected key and IDs. To prove documents entered the model request, use a fake/spy `ChatModel` to compare its received prompt against the evidence logs; testing `AdvisorDocumentReader` alone is insufficient.

### A Common Upgrade Pitfall

After an upgrade, the app still returns reasonable answers, yet the dashboard reports “retrieval document count = 0.” If the adapter treats a **missing key** as an **empty document list**, the dashboard can falsely indicate a retriever regression. Fix: separate `KEY_MISSING`/`WRONG_TYPE` from `AVAILABLE`, re-verify the version contract, and only then draw conclusions about retrieval quality.

## 12. Protecting Data When Accessing Advisor Context

Advisor context may contain internal document contents or user information. Never serialize the entire map into general logs just to see which keys exist. Practical safeguards:

- **Minimal logging:** `advisor_name`, read state, count, normalized IDs, revision, and hash; omit raw document text unless strictly necessary.
- **Respect authorization:** metadata may contain `tenant_id` or internal paths; control log/trace viewers and never share data across tenants.
- **Store evidence separately:** if snapshots are needed for groundedness evaluation, encrypt and access-control them in an audit store with proper retention; attach `manifest_ref` to traces.
- **Limit label cardinality:** never use full text, questions, document IDs, or user IDs as metric labels.
- **Monitor instrumentation health:** if reading metadata fails, record the failure source explicitly; never fold missing data into quality scores.

In systems with sensitive data, even plain digests can leak information if the text is short and predictable; consider HMAC with securely managed keys when correlation without exposing source strings is required.

## 13. Practice Exercise

Suppose a team is migrating a RAG application from Spring AI version A to B:

- Version A: `response.context()` returns a document list under a key provided by the advisor.
- Version B: the app still generates answers, but the old key is no longer present in the context.
- For the same golden question, `R = {D01, D02}`.
- In version A, retrieved IDs are `[D01, D07, D02]`, while the final prompt only keeps `D01`.

**Answer the following:**

1. In version A, what are `Precision@3` and `Recall@3` for **retrieval**?
2. Why cannot that `Recall@3` score be used to prove the model received both sources?
3. In version B, why could `context.getOrDefault(oldKey, List.of())` corrupt the dashboard?
4. Which components would you inspect to update the adapter for the new version without changing the evaluation metrics?
5. What additional data do you need to determine whether version B actually answers worse due to the retriever, context assembly, or generation?

### Reference Answers

1. `Precision@3 = 2/3` and `Recall@3 = 2/2 = 1`, because the retrieved IDs contain both `D01` and `D02`.
2. The final prompt only contains `D01`, so **final-context coverage by ID = 1/2**; the model lacked source `D02` even though the retriever found it.
3. `getOrDefault(...)` turns a **no-longer-published key** into an **empty list**, making it look as if retrieval returned zero hits. You need a `KEY_MISSING` state and an incompatible-instrumentation alert.
4. Verify the dependency version, active advisor, response/context API, key name/value type, stage where data is recorded, and run an integration test with a fixed question. Change only the provenance-normalizing adapter.
5. Record retrieval candidates, post-filter source list, and the **final prompt** per `call_id`; add answer evaluation results (answer relevance, groundedness, fact checking, citation accuracy), token/latency metrics and traces, and prompt/model/corpus versions.

## Key Takeaways

- **Read the right metadata:** advisor context differs from `Document` metadata and `ChatResponse` usage metadata.
- **Check version and advisor type:** methods, keys, and value types are only reliable when verified against the running dependency/contract.
- **Normalize via an adapter:** distinguish `AVAILABLE`, `KEY_MISSING`, and `WRONG_TYPE`; record advisor name, version, stage, and provenance.
- **Do not equate retrieval with the final prompt:** retrieved IDs score retrieval; groundedness requires the exact evidence that entered the model call.
- **Observe with context:** attach IDs, versions, traces, metrics, tokens, and cost to separate data errors, instrumentation errors, context assembly errors, and generation errors.
