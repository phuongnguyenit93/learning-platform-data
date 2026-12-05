# Customizing emptyContextPromptTemplate for Missing-Data Responses

In Retrieval-Augmented Generation (RAG), there are questions for which the knowledge base returns no matching documents. The application must handle this case explicitly so the model does not speculate and present background knowledge as though it were verified from internal documents. Spring AI provides `ContextualQueryAugmenter` to combine the query with retrieved `Document` objects. When the document list is empty, `emptyContextPromptTemplate` lets you customize the instructions sent to the model.

`emptyContextPromptTemplate` is especially helpful when the product needs a consistent response style, such as reporting that no evidence was found, asking the user to clarify the question, or directing them to contact the responsible team. However, this template has an important behavior to understand accurately: in the standard implementation, it is rendered with no parameters and is used when `allowEmptyContext` is `false`. Therefore, it is a static template; it does not automatically receive the original question via the `{query}` placeholder.

## 1. Empty Context in the RAG Pipeline

A basic RAG flow consists of:

1. Receiving the question from the user.
2. Transforming the query if needed.
3. Retrieving documents from a vector store or search source.
4. Post-processing retrieved documents.
5. Augmenting the query with context.
6. Sending the prompt to the chat model to generate an answer.

`ContextualQueryAugmenter` sits at the context augmentation step. When documents exist, it formats `Document` contents and merges them with the query using the normal prompt template. When there are no documents, it switches to the empty-context branch.

```mermaid
flowchart TD
    A[User Question] --> B[Query transformation]
    B --> C[DocumentRetriever]
    D[(Vector store / Search engine)] --> C
    C --> E[Document List]
    E --> F[Document post-processing]
    F --> G{Any documents left?}
    G -->|Yes| H[Contextual promptTemplate]
    G -->|No| I[emptyContextPromptTemplate]
    H --> J[Context-augmented Query]
    I --> K[Fallback Query]
    J --> L[Chat model]
    K --> L
    L --> M[Response]
```

An empty list can occur because no results were found, metadata filters excluded all documents, or a post-processor removed every result. This serves as a signal for the application to handle missing evidence. `emptyContextPromptTemplate` is not a semantic evaluator; it cannot determine on its own whether a document actually answers the question.

## 2. ContextualQueryAugmenter and emptyContextPromptTemplate

`ContextualQueryAugmenter` resides in the package:

```java
org.springframework.ai.rag.generation.augmentation
```

It is an implementation of `QueryAugmenter` that accepts a `Query` and a `List<Document>`, and returns either an augmented `Query` or one replaced with fallback content.

Key builder options:

| Method | Role |
|---|---|
| `promptTemplate(...)` | Template used when documents are retrieved |
| `emptyContextPromptTemplate(...)` | Template used when the document list is empty and empty context is disallowed |
| `allowEmptyContext(...)` | Specifies whether to continue with the original query when no documents exist |
| `documentFormatter(...)` | Formats the `Document` list into a context string |

By default, `allowEmptyContext` is `false`. When there are no documents, the augmenter uses a default prompt instructing the model to politely state that the question is outside the knowledge base. You can replace that content with `emptyContextPromptTemplate(...)`.

### Behavior by allowEmptyContext

| Configuration | When `documents` is Empty | Template Used |
|---|---|---|
| `allowEmptyContext(false)` | Creates a fallback query guiding the model not to answer without evidence | `emptyContextPromptTemplate` |
| `allowEmptyContext(true)` | Returns the original query so the pipeline continues | `emptyContextPromptTemplate` is not used |

These two configurations serve two different product policies. If the application requires answers grounded in the knowledge base, generally keep `allowEmptyContext(false)`. If the product permits the model to answer using background knowledge when no documents are found, you can set `true`, while clearly distinguishing that the answer is not supported by retrieved context.

## 3. Creating a Static emptyContextPromptTemplate

With the standard `ContextualQueryAugmenter`, the empty-context template is invoked via `render()` without passing a variable map. Therefore, write self-contained content without placeholders like `{query}`, `{context}`, or `{userName}` in this template.

Example of a concise, non-speculative response template:

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;

PromptTemplate emptyContextTemplate = new PromptTemplate("""
    The knowledge base currently found no matching documents to answer this request.

    Respond concisely in English that there is currently insufficient evidence
    in the connected data sources. Do not speculate, do not add information
    from background knowledge, and do not fabricate numbers, clauses, or citations.
    Where appropriate, invite the user to rephrase the question or provide
    a document ID, procedure name, or scope to look up.
    """);

QueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .emptyContextPromptTemplate(emptyContextTemplate)
    .build();
```

In this example, the template is a complete instruction. When retrieval returns an empty list, the augmenter creates a new query from the rendered text. The chat model is still called to produce a reply based on that instruction; `emptyContextPromptTemplate` does not directly return a final string to the user.

Write the message clearly enough for the model to understand that missing documents represent a boundary of the knowledge source. Avoid vague instructions like "try your best to answer," as that phrasing encourages the model to speculate.

## 4. Integrating with RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` coordinates the retriever, post-processors, and query augmenter. The following example uses a vector store and a custom empty-context template:

```java
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

QueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .emptyContextPromptTemplate(emptyContextTemplate)
    .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.72)
        .build())
    .queryAugmenter(queryAugmenter)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

`vectorStore` and `chatClient` are configured at the application layer. `topK(5)` and `similarityThreshold(0.72)` are illustrative values only; evaluate them against real data. Setting the threshold too low can return marginally relevant passages, keeping the list non-empty even when evidence is insufficient. Setting it too high can drop useful documents and increase empty-context frequency.

If the application has post-processors, remember that empty context is determined on the document list reaching the augmenter. A retriever might return results that post-processors subsequently drop completely; in that case, the empty-context branch is still triggered.

## 5. Distinguishing Empty Context from Answers Missing in Documents

This is a critical distinction when designing response policies:

### No documents retrieved

`documents.isEmpty()` is the condition for `ContextualQueryAugmenter` to select `emptyContextPromptTemplate` when `allowEmptyContext(false)` is set. For example, the vector store finds no matches or a metadata filter excludes every document.

### Documents exist but do not contain the answer

If the list contains at least one `Document`, the augmenter uses the normal `promptTemplate`. It does not check whether the document actually answers the question or merely shares the same topic. For instance, the question asks for an approval deadline, while the returned document only describes who has approval authority. That is a non-empty context with incomplete evidence.

To handle the second case, the application needs a post-retrieval sufficiency or relevance evaluation step, such as:

- Using a reranker or `DocumentPostProcessor` to drop irrelevant passages.
- Using an evidence checker to determine whether the documents contain the required facts.
- Decomposing the question into facets and assessing coverage for each facet.
- Setting quality thresholds based on an evaluation question set rather than document count alone.

When the evaluation step drops all documents, the augmenter receives an empty list and uses the empty-context template. If a partially relevant document is kept, the normal prompt should instruct the model to state clearly what has evidence and what cannot yet be concluded.

## 6. Distinguishing No Results from Retrieval Errors

Do not turn every vector store error into an empty list. The two situations mean different things:

| Situation | Meaning | Action |
|---|---|---|
| Search succeeds, no results | Knowledge base found no matching documents for current query/filters | Safe to use empty-context template |
| Valid filter excludes all documents | User has no documents in scope, or filter is too restrictive | Keep permission policy; inspect filter and report missing evidence |
| Vector store timeout / connection lost | Unknown whether the knowledge base contains documents | Handle operational error, retry, or return service error |
| Embedding provider fails before search | Cannot complete retrieval | Report pipeline error; do not assume data is absent |
| Search engine returns auth or config error | Query did not complete | Handle as retrieval error and log error code |

`emptyContextPromptTemplate` handles the empty-list branch; it is not an exception-catching mechanism. If the application catches an error and returns `List.of()` without recording status, the user may see "no data available" while the system is actually disconnected. Keep `NO_RESULTS` separate from `RETRIEVAL_ERROR`.

## 7. Limitation of the Standard Template: No Query Variable

In the standard `ContextualQueryAugmenter` implementation, the empty-context branch invokes:

```java
return new Query(this.emptyContextPromptTemplate.render());
```

Calling `render()` passes no variables to the template. Consequently, the standard `emptyContextPromptTemplate` does not receive `{query}` or `{context}`. If you write:

```java
PromptTemplate emptyTemplate = new PromptTemplate("""
    No data found for question: {query}
    """);
```

then `{query}` is not populated from the original query as it is in the normal `promptTemplate`. The empty-context template should be static text.

Another consequence in the current source is that the fallback branch constructs `new Query(...)` solely from text. `Query` also holds `history` and `context`, so those two fields are not preserved in the fallback branch's returned query. Behavior may change across versions; inspect the source/Javadoc of your release train if the pipeline relies on history or query context.

### When the original question is needed in the fallback message

If the response needs to echo the question or preserve `history` and `context`, implement a custom `QueryAugmenter`. The example below shows calling `PromptTemplate.render(Map)` with the original query while using `query.mutate()` to preserve the remaining fields:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;

public final class QueryAwareEmptyContextAugmenter implements QueryAugmenter {

    private final PromptTemplate emptyTemplate;
    private final QueryAugmenter delegate;

    public QueryAwareEmptyContextAugmenter(
        PromptTemplate emptyTemplate,
        PromptTemplate normalTemplate
    ) {
        this.emptyTemplate = emptyTemplate;
        this.delegate = ContextualQueryAugmenter.builder()
            .allowEmptyContext(true)
            .promptTemplate(normalTemplate)
            .build();
    }

    @Override
    public Query augment(Query query, List<Document> documents) {
        if (documents.isEmpty()) {
            String fallbackText = emptyTemplate.render(
                Map.of("query", query.text())
            );
            return query.mutate().text(fallbackText).build();
        }

        return delegate.augment(query, documents);
    }
}
```

In this example, `emptyTemplate` can contain `{query}` because the application explicitly calls `render(Map.of(...))`. `normalTemplate` is the template for when documents are present and requires the variables used by `ContextualQueryAugmenter`, typically `{query}` and `{context}`. Setting `allowEmptyContext(true)` on the delegate does not alter the empty branch in the custom class because the class handles empty lists before delegating.

This is an illustrative implementation. In production, validate `query`, `documents`, context data, and history policy; never expose authorization metadata or sensitive data in the prompt simply because it is present in `Query.context`. If message personalization is unnecessary, `ContextualQueryAugmenter`'s static template is simpler and requires less custom code.

## 8. Designing Fallback Content for Product Goals

A good template clearly states data limitations and next steps. Tailor the response by scenario:

| Goal | Required Content |
|---|---|
| Internal knowledge base | Clearly state no matching documents were found in internal sources |
| Technical support | Request error code, version, logs, or reproduction steps |
| Policy lookup | Ask for policy name, clause code, or scope of applicability |
| Outdated documentation | Note current source lacks the data; explain how to request an update |
| Out-of-scope question | Explain the assistant's scope boundaries and point to the right channel |

Example for a technical documentation assistant:

```java
PromptTemplate emptyContextTemplate = new PromptTemplate("""
    There are currently no matching technical documents in the connected knowledge base.

    Respond in English, concisely and politely. Clearly state that the assistant
    cannot yet verify an answer from available documentation. Do not fabricate commands,
    configuration parameters, versions, or root causes.

    If the user is troubleshooting an error, ask them to share the error code,
    Spring AI/Spring Boot version, and scrubbed log excerpts to continue looking up.
    """);
```

Example for a policy lookup assistant:

```java
PromptTemplate emptyContextTemplate = new PromptTemplate("""
    The policy repository currently lacks sufficiently relevant evidence to answer this request.

    Inform the user that the applicable clause or timeframe cannot yet be confirmed.
    Do not speculate from other policies and do not invent clause numbers.
    Ask the user to provide the policy code, applicable department, or effective
    date to look up.
    """);
```

Never let the fallback say "the system has no data" if you only know the current retrieval returned no results. A more accurate phrasing is "no matching documents were found in the connected sources." That avoids overclaiming about the organization's entire data estate.

## 9. Choosing Between Refusal, Clarification, and Redirection

No single fallback message fits every question type. You can design three behaviors:

1. **Grounded refusal:** used when the question is out of scope or lacks verifying documents.
2. **Clarification request:** used when the query is too vague or missing a document ID, version, or subject.
3. **Redirection:** used when the data source is not yet connected or another team must handle the request.

If behavior must be chosen by failure mode, the application should classify before calling the augmenter and choose the corresponding template. `emptyContextPromptTemplate` only holds a single configured template for the empty-context branch; it does not analyze why context was empty to pick among the three behaviors.

For example, an empty list caused by a valid `tenantId` filter when the user has no shared documents may need the message "no documents found within your current permission scope." An empty list caused by a query missing a version code may need a clarification prompt. Both situations may enter the empty-context branch, but diagnostic context must come from the application layer.

## 10. An Empty Prompt Does Not Guarantee Absolute Refusal

`emptyContextPromptTemplate` is an instruction sent to the chat model. It is not an execution blocker and cannot guarantee the model will always obey prompt instructions. If business or legal rules strictly prohibit answering when evidence is missing, enforce that decision at the application layer.

You can choose between two styles:

- **Model-generated fallback:** invoke the LLM with the empty-context prompt to generate a natural conversational refusal. Flexible, yet still subject to model behavior.
- **Application-controlled fallback:** when the retriever returns `NO_RESULTS`, the application returns a fixed message or response DTO without calling the LLM. More deterministic and easier to audit.

Never enable `allowEmptyContext(true)` in a flow requiring evidence-backed answers unless another control gate exists. When enabled, the augmenter returns the original query; the model may answer from trained knowledge even without retrieved documents.

## 11. Security and Preventing Data Leaks

Empty context can occur when permission filters exclude all documents. Never drop filters to force results. A missing-data response must still respect tenant boundaries and access rights.

Principles to maintain:

- Build metadata filters server-side from authenticated identity.
- Never include document titles, internal IDs, or sensitive paths in fallbacks if the user lacks view permissions.
- Never reveal that a confidential document exists but was blocked, unless policy allows it.
- Never log full sensitive queries or contexts by default.
- Never turn an access-control error into an answer containing document content.
- If redirecting the user to support, show only approved public contact channels.

Prompt injection in documents is not a cause of empty context by definition; however, if the application filters out malicious documents prior to the augmenter, the post-filter list may be empty. Distinguish "no documents" from "all documents excluded by policy" in internal telemetry, without exposing security details to end users.

## 12. Testing emptyContextPromptTemplate

Test `ContextualQueryAugmenter` directly with both empty and non-empty document lists, in addition to integration tests with a vector store.

### Testing the empty-context branch

```java
@Test
void usesCustomEmptyContextPromptWhenNoDocuments() {
    PromptTemplate emptyTemplate = new PromptTemplate("""
        No evidence found in the knowledge base.
        Do not speculate on the answer.
        """);

    QueryAugmenter augmenter = ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .emptyContextPromptTemplate(emptyTemplate)
        .build();

    Query result = augmenter.augment(
        new Query("What is the approval deadline?"),
        List.of()
    );

    assertThat(result.text())
        .contains("No evidence found")
        .contains("Do not speculate");
}
```

The test confirms the returned query contains the fallback text. It does not test the LLM's final answer; write a separate integration test if you want to verify model behavior.

### Testing allowEmptyContext(true)

```java
@Test
void keepsOriginalQueryWhenEmptyContextIsAllowed() {
    Query original = new Query("Explain the concept of RAG.");

    QueryAugmenter augmenter = ContextualQueryAugmenter.builder()
        .allowEmptyContext(true)
        .emptyContextPromptTemplate(
            new PromptTemplate("No documents found.")
        )
        .build();

    Query result = augmenter.augment(original, List.of());

    assertThat(result.text()).isEqualTo(original.text());
}
```

The test shows the empty template is ignored when empty context is allowed. In this case, the original query proceeds directly to generation.

### Required test matrix

| Case | Expected Result |
|---|---|
| `documents` empty, `allowEmptyContext(false)` | Uses custom empty template |
| `documents` empty, `allowEmptyContext(true)` | Returns original query |
| At least one document present | Uses `promptTemplate`, does not use empty template |
| Document present but lacks the answer | Needs sufficiency check or limitation rule in normal prompt |
| Retriever throws exception | Handled as retrieval error, not disguised as empty result |
| Metadata filter excludes all documents | Empty fallback while recording appropriate internal status |
| Template contains `{query}` in standard branch | Verify no placeholder used since `render()` passes no variables |
| Need to preserve query history/context | Use custom augmenter and test fields after `mutate()` |
| Strict refusal required when evidence missing | Application-controlled fallback or policy gate |

## 13. Observability and Operations

Tracking empty context uncovers both retrieval quality issues and data issues:

| Metric | Meaning |
|---|---|
| `rag_empty_context_total` | Number of requests reaching the augmenter with an empty document list |
| `rag_no_result_rate` | Share of successful searches returning no results |
| `rag_retrieval_error_total` | Count of retriever errors, separated from no-result |
| `rag_filtered_to_empty_total` | Number of requests where post-filters dropped all documents |
| `rag_empty_context_by_source` | Empty rate by source/collection |
| `rag_empty_context_by_query_type` | Empty rate by question category |
| `rag_fallback_mode` | Model-generated vs. application-controlled |
| `rag_fallback_latency` | Latency of the fallback branch |

Do not log document content or personal data merely to count empty contexts. Log correlation IDs, retriever ID, filter category, result count, and error codes. If storing queries for quality analysis, comply with data policy and redact sensitive details.

When the empty-context rate spikes, check in order:

1. Was the data ingested and indexed successfully?
2. Is the query embedding model compatible with the index model?
3. Are `topK` and similarity threshold too strict?
4. Do metadata filters use the right keys and data types?
5. Did a query transformer strip critical terms, codes, or conditions?
6. Is a post-processor filtering too aggressively?
7. Is a data source down or stale?

Do not lower thresholds or drop filters just to reduce the empty-context rate. Identify the root cause and re-measure precision, recall, and access permissions before changing parameters.

## 14. Common Issues and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Empty template does not appear | `allowEmptyContext(true)` | Set `false` if policy requires fallback |
| Template literally prints `{query}` | Used placeholder in template rendered without params | Use static content or a custom `QueryAugmenter` |
| Model answers from background knowledge without docs | Empty context allowed or prompt too loose | Disable `allowEmptyContext`, or return fallback at application layer |
| Documents exist yet model still says no data | Normal `promptTemplate` misconfigured, irrelevant context, or empty formatter | Inspect documents post-filtering and formatter output |
| Filter leaves zero docs and message misleads | Fallback claims the entire repository is empty | Phrase as "not found in connected sources" |
| Retriever times out yet user sees no-data message | Application swallowed exception and returned empty list | Separate `RETRIEVAL_ERROR` from `NO_RESULTS` |
| Original question or history lost in fallback Query | Implementation creates `new Query(renderedText)` | Check version; use custom augmenter with `query.mutate()` to preserve fields |
| Fallback exposes blocked document names | Template includes sensitive metadata | Show only permitted details and preserve permission filters |

## 15. Recommended Implementation Workflow

1. Define product policy when retrieval returns no documents: refuse, ask for clarification, or redirect.
2. Keep `allowEmptyContext(false)` if answers must be grounded in the knowledge base.
3. Write a static `PromptTemplate` for empty context without `{query}` or `{context}` in the standard implementation.
4. Attach the template via `.emptyContextPromptTemplate(...)` on `ContextualQueryAugmenter.Builder`.
5. Integrate the augmenter into `RetrievalAugmentationAdvisor`.
6. Test branches with documents, without documents, when filters drop everything, and when post-processors drop everything.
7. Separate retriever errors from empty search results.
8. If you need the original question in the fallback or need to preserve history/context, implement a custom `QueryAugmenter` using `query.mutate()`.
9. If absolute refusal is mandatory, enforce fallback at the application layer rather than relying solely on LLM instructions.
10. Monitor empty-context rate, retrieval errors, filter-to-empty counts, and retrieval quality.

`emptyContextPromptTemplate` standardizes how `ContextualQueryAugmenter` responds when the document list is empty. To use it properly, keep `allowEmptyContext(false)`, write static templates matching the standard implementation's render contract, and separate no-results from retrieval errors. If you need to reference the question or preserve history/context, use a custom `QueryAugmenter`. When refusal is mandatory, the application layer must enforce that decision explicitly.

## References

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — ContextualQueryAugmenter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.html)
- [Spring AI API — ContextualQueryAugmenter.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.Builder.html)
- [Spring AI API — PromptTemplate](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/prompt/PromptTemplate.html)
- [Spring AI API — Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI issue #7363 — Preserve history and context in ContextualQueryAugmenter](https://github.com/spring-projects/spring-ai/issues/7363)
- [Spring AI source — ContextualQueryAugmenter](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-rag/src/main/java/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.java)
