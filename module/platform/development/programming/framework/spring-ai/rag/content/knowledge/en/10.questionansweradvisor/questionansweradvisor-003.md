# Configuring SearchRequest for topK, Threshold, and Filters

In a Retrieval-Augmented Generation (RAG) application, `QuestionAnswerAdvisor` connects a Q&A request with the document retrieval step from `VectorStore`. The advisor receives the question, searches for relevant `Document` entries, and appends the found content to the context sent to the chat model. The quality of that context depends heavily on how `SearchRequest` is configured: how many results to retrieve at most, what minimum relevance level to accept, and which data scope to search within.

Three commonly used settings are `topK`, `similarityThreshold`, and `filterExpression`. `topK` limits the maximum number of chunks; `similarityThreshold` filters results by the backend's score; `filterExpression` restricts the document set by metadata such as tenant, document type, version, or publication status. These parameters complement one another. Choosing a large `topK` does not guarantee relevant results, a high threshold can drop useful sources, and a wrong filter can cause retrieval to miss data or exceed permitted boundaries.

In **SPRING_AI_RAG**, Spring AI provides `SearchRequest` and `QuestionAnswerAdvisor` to configure the retrieval step within the `ChatClient` flow. This lesson explains the role of each parameter, how to use it directly with `VectorStore`, how to attach the advisor to a chat client, how to construct safe filters, and how to tune configuration using real evaluation data.

## 1. The Three Components of SearchRequest

A `SearchRequest` describes a search request against a vector store. For direct retrieval, the request typically contains the query, maximum result count, similarity threshold, and metadata conditions. When using `QuestionAnswerAdvisor`, the advisor takes the question text from the chat call and uses the supplied search configuration to retrieve documents.

| Property | Role | Question to Answer When Configuring |
|---|---|---|
| `topK` | Maximum number of results to return | How many chunks are needed for sufficient evidence without bloating the prompt? |
| `similarityThreshold` | Minimum relevance cutoff based on the score used by the adapter | How weak can a result be before it should be discarded? |
| `filterExpression` | Metadata filtering condition | Which documents belong to the valid retrieval scope? |

The flow can be visualized as follows:

```mermaid
flowchart TD
    Q[User question] --> A[QuestionAnswerAdvisor]
    A --> E[Embed question]
    E --> V[VectorStore finds candidates]
    F[Metadata filterExpression] --> V
    V --> S[Filter by similarityThreshold]
    S --> K[Limit to topK]
    K --> C[Add Documents to context]
    C --> L[Chat Model generates answer]
```

Exact execution order may differ across backends and adapters. Some systems push metadata filters down into the vector query; thresholds may be applied in the backend or inside the adapter; `topK` may be used to fetch candidates prior to filtering. Thus, the diagram shows logical roles rather than guaranteeing that every vector store executes in that exact order.

## 2. Configuring topK

`topK` sets the upper limit on the number of `Document` items returned by the search step. If `topK` is 5, the application requests at most five results. The actual count returned may be smaller if the store lacks enough candidates, metadata filters exclude documents, or the similarity threshold rejects weak results.

### Low topK

Pros:

- Reduces the amount of context sent to the chat model.
- Limits noisy content and duplicate chunks.
- Can reduce latency and generation cost.

Risks:

- Misses explanations, conditions, or exceptions ranked lower.
- Questions requiring synthesis across multiple sources may receive only partial evidence.
- One document with many nearly identical chunks can occupy top slots and push other sources out.

### High topK

Pros:

- Increases the chance of bringing relevant sources into the candidate set.
- Helpful for questions comparing multiple documents or multiple sections of the same document.

Risks:

- Increases context tokens and chat model invocation cost.
- Increases the likelihood of including weak, duplicate, or conflicting chunks.
- Can exceed the context window budget once system prompt, conversation history, question, and expected output are added.

Do not pick `topK` based solely on the total number of documents in the vector store. Start with a small, controllable value, then evaluate ground-truth source recall, context completeness, token counts, and answer quality. For short questions answered within a single passage, a low `topK` may suffice; for questions comparing policies across many documents, evaluate higher values or use multi-step retrieval.

## 3. Configuring similarityThreshold

`similarityThreshold` sets the minimum relevance cutoff according to the vector store adapter's score representation. Its purpose is to filter out results too far from the question to avoid injecting unhelpful content into the prompt.

For example, a higher threshold may reduce result counts. However, there is no universal standard value across all embedding models and backends. You must know whether the adapter returns cosine similarity, cosine distance, dot product, or a transformed score. With similarity, higher scores typically mean greater similarity; with distance, lower values typically mean closer matches. Some adapters normalize scores before applying the threshold.

Therefore, before setting a threshold:

1. Identify the metric and score semantics of your backend.
2. Check the documentation for the exact Spring AI adapter version.
3. Run a labeled question set and inspect the score distribution of relevant vs. irrelevant results.
4. Test multiple thresholds and measure precision, recall, and empty-result rate.
5. Evaluate final answers and citation capability, not scores alone.

The value `0.72` in the examples below only illustrates syntax. Do not copy this value to production without calibrating it on your application's data.

## 4. Configuring filterExpression

`filterExpression` restricts documents based on metadata stored alongside each `Document`. For instance, an application may search only documents belonging to the current tenant, already published, and in the appropriate language. This narrows the candidate set before adding content to the context.

Suppose each chunk has metadata:

```java
Map<String, Object> metadata = Map.of(
    "tenant_id", "tenant-42",
    "document_type", "policy",
    "published", true,
    "version", 4,
    "language", "vi"
);
```

An illustrative filter expression:

```text
tenant_id == 'tenant-42' && published == true && version >= 3 && language == 'vi'
```

Meaning:

- `tenant_id == 'tenant-42'`: restricts to documents belonging to the specified tenant.
- `published == true`: retrieves only published documents.
- `version >= 3`: retrieves only version 3 or higher, provided metadata is stored numerically and the backend supports numeric comparison.
- `language == 'vi'`: restricts to the Vietnamese language.

Metadata names, data types, and operators must match actual stored data. If `version` is stored as a string, `>= 3` may be unsupported or behave differently from integers. If `published` is stored as the string `"true"`, it is not necessarily equivalent to boolean `true`.

Operators such as `==`, `!=`, `>`, `>=`, `<`, `<=`, `&&`, `||`, and parentheses commonly appear in filter grammars, but the exact operator set and syntax depend on the backend/adapter. Do not assume every vector store supports the exact same expression language.

## 5. Building SearchRequest and Retrieving Directly

When you need to control retrieval independently from answer generation, you can call `VectorStore.similaritySearch(...)` with a `SearchRequest`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class PolicySearchService {

    private final VectorStore vectorStore;

    PolicySearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(8)
            .similarityThreshold(0.72)
            .filterExpression(
                "tenant_id == 'tenant-42' && published == true && language == 'vi'"
            )
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

The example uses a fixed tenant to illustrate the expression. In a real application, the tenant must come from the server-side authenticated identity. The `similaritySearch` method returns the retrieved `Document` list; the service can inspect counts, source metadata, and positions before passing results to the answer generation step.

The benefit of separating retrieval is that it can be verified independently:

- Are the expected `source_id` or `chunk_id` values found?
- Does the filter properly restrict tenant, version, and status?
- Do result scores fall within the expected distribution?
- Are there many duplicate chunks or missing independent sources?
- Do total context tokens fit within budget?

## 6. Attaching SearchRequest to QuestionAnswerAdvisor

`QuestionAnswerAdvisor` orchestrates the retrieval step and appends the content of found `Document` items into the chat request context. You can configure `SearchRequest` when building the advisor, then register the advisor with `ChatClient`.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class RagChatService {

    private final ChatClient chatClient;

    RagChatService(ChatClient.Builder chatClientBuilder, VectorStore vectorStore) {
        SearchRequest searchRequest = SearchRequest.builder()
            .topK(6)
            .similarityThreshold(0.70)
            .filterExpression("published == true && language == 'vi'")
            .build();

        QuestionAnswerAdvisor advisor = QuestionAnswerAdvisor.builder(vectorStore)
            .searchRequest(searchRequest)
            .build();

        this.chatClient = chatClientBuilder
            .defaultAdvisors(advisor)
            .build();
    }

    String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

This is a configuration pattern following common Spring AI APIs. Packages, builder methods, and filter overloads may vary across Spring AI versions; check your project's dependencies/Javadoc before copying verbatim. `SearchRequest` inside the advisor acts as the search configuration; the actual question content is taken by the advisor from the chat request to perform retrieval.

Do not place a fixed `.query(...)` in a shared advisor configuration when the intent is to search by the current question. When calling `VectorStore` directly, the query is placed in `SearchRequest`; when using the advisor, the advisor takes the query from the prompt and uses the configured search parameters.

## 7. Dynamic Filters and Multi-Tenant Data

In multi-tenant applications, `tenant_id` must be derived from an authenticated principal, token, or session. Never take tenant ID directly from the question content or a client-modifiable parameter.

A secure flow:

1. Authenticate the user and determine tenant and access permissions.
2. Check read permissions for the document or document group being queried.
3. Build the filter from trusted server-side context, combined with business conditions such as publication status.
4. Execute retrieval and inject only valid `Document` items into the context.
5. Retain source metadata for verification and citation in the answer.

Example illustrating the principle of obtaining the tenant:

```java
String tenantId = currentUser.getTenantId(); // obtained from authenticated principal
```

If building dynamic filter strings is necessary, validate keys and operators against an allowlist and escape string values according to the backend's grammar. Never concatenate user input directly into a filter expression. If your Spring AI version and adapter provide a typed expression filter API, prefer that approach to reduce quoting bugs and injection risks.

A singleton advisor with a fixed filter fits global data scopes like `published == true`, but cannot represent different tenants per request on its own. For dynamic tenant filters, design a per-request advisor/retriever or a custom retrieval component that receives the tenant from the security context. Never mutate state on a shared advisor across concurrent requests, as that can leak filters between users.

Filters do not replace authorization. If a user lacks permission to read a document, the backend or service must exclude it even if its similarity score is very high. Verify that secondary retrieval paths, fallbacks, hybrid search, and rerankers all preserve scope conditions.

## 8. Combining topK, Threshold, and Filters

The three parameters should be tuned together:

| Scenario | topK | Threshold | Filter |
|---|---|---|---|
| Short FAQ, specific questions | Can be low | Exclude weak results | Exclude drafts and wrong languages |
| Questions synthesizing multiple sources | Can be higher | Avoid setting too high and dropping supplemental sources | Restrict tenant, document type, and version |
| Multi-version document store | Depends on number of sources to compare | Based on calibrated scores | Select active version or allow multiple versions per goal |
| Out-of-scope queries | Limit candidates | Threshold helps reduce weak hits | Enforce permission scope first; never widen tenant to find matches |
| Multilingual queries | Measure per query group | May need calibration per score distribution | Use language metadata if policy requires |

For instance, increasing `topK` while keeping the threshold too low can flood the prompt with noisy chunks. Raising the threshold without measuring recall can leave multi-part questions with only one source. Overly strict filters can yield empty results even when relevant documents exist if metadata was mislabeled or valid versions have not been indexed yet.

Log result counts after each step if the backend/adapter allows. This helps distinguish between having no candidates, being excluded by filters, being dropped by the threshold, or being capped by `topK`.

## 9. Handling Empty or Sparse Results

If `similaritySearch` returns an empty list, do not let the model generate an answer from background knowledge without clearly stating the lack of sources. First, check:

- Is the question too vague or missing entity names?
- Does the metadata filter have the right keys, types, and values?
- Were the documents ingested, embedded, and stored into the right collection?
- Is the threshold too high relative to the score distribution?
- Does the query-time embedding model match the ingestion-time model?
- Do the documents belong to the tenant, language, and version the user is allowed to access?

A fallback policy may:

1. Inform the user that sufficiently relevant documents were not found and ask for clarification.
2. Try hybrid search or keyword search within the same authenticated permission scope.
3. Use a lower fallback threshold if evaluated and strictly bounded.
4. Route to structured data sources or business APIs if the question concerns that kind of data.
5. State that there is insufficient evidence rather than claiming something does not exist in reality.

If fallback uses a different threshold, record which branch ran and evaluate its quality separately. Never automatically drop security filters to increase result counts.

## 10. Evaluating Configuration with Real Data

Create a representative question set labeled with relevant sources. Each question should have a ground-truth answer or reference document, language, query type, and answerability status. Include simple questions, multi-source synthesis questions, unanswerable questions, multilingual questions, and metadata-conditioned questions.

Test multiple `topK` and threshold configurations while holding model, chunking, filters, and prompt constant. For each configuration, measure:

| Metric | Meaning |
|---|---|
| Precision@k | Proportion of retrieved results that are actually relevant |
| Recall@k | Proportion of ground-truth sources/chunks appearing in the result set |
| MRR or nDCG | Ranking quality of relevant results |
| Retrieval coverage | Proportion of queries having at least one sufficiently relevant result |
| Empty-result rate | Proportion of queries returning zero results meeting conditions |
| Context diversity | Number of distinct sources and overlap level among chunks |
| Citation coverage | Proportion of key claims supported by cited sources |
| Answer faithfulness | Extent to which the answer adheres to retrieved documents |
| Tokens and latency | Context cost, retrieval duration, and generation duration |

Do not choose a configuration based solely on precision or recall in isolation. For example, a high threshold can produce good precision while driving up the empty-result rate; a large `topK` can boost recall while filling context with repetitive text. Select based on the business cost of false positives vs. false negatives.

Validation and test sets should be kept separate. Using the same question set to select and report results leads to overly optimistic performance estimates. Whenever you change the embedding model, vector store, metric, or chunking, re-run evaluation because score distributions can shift.

## 11. Preserving Sources and Citations with QuestionAnswerAdvisor

`QuestionAnswerAdvisor` injects retrieved content into the prompt, but do not assume every answer generated by the chat model includes accurate citations. Applications must preserve metadata such as `source_id`, `document_title`, `version`, `page_number`, or `chunk_index` to trace which passages were used.

A solid design should:

- Maintain the relationship between chunks and source documents.
- Retain enough metadata to reopen the exact version and content location.
- Instruct the model to answer only from context and clearly state when evidence is lacking.
- Verify that the answer cites the right documents supporting each key claim.
- Avoid exposing internal metadata or sensitive details to end users.

If the UI requires a separate source list, implement an explicit retrieval step in the service to retain `Document` items and metadata, then pass controlled context to the chat model. This is useful when structured citations or snippet previews are required. When using the automatic advisor, verify how retrieval results and metadata are stored in your Spring AI version; do not rely on the model memorizing source IDs.

## 12. Common Pitfalls

- **Choosing `topK` too large:** prompts fill with weak or duplicate chunks, increasing tokens and diluting focus.
- **Choosing `topK` too small:** misses conditions or sources required for synthesis.
- **Copying example thresholds:** score semantics and distributions vary by model, backend, and data.
- **Confusing similarity with distance:** inverted score direction causes filters to drop good results.
- **Mismatched metadata types in filters:** numbers stored as strings, booleans stored as text, or inconsistent keys.
- **Fixed filter across all tenants:** requests from different users may retrieve from the wrong scope.
- **Concatenating filters directly from input:** introduces injection risks or out-of-scope queries.
- **Assuming the advisor auto-cites sources:** answers may lack citations or contain unverified ones.
- **No handling for empty results:** the model may speculate when no evidence is present.
- **Not re-evaluating after changing models or chunking:** previous thresholds may no longer fit.

## 13. Project Implementation Workflow

When configuring `SearchRequest` for `QuestionAnswerAdvisor`, follow this sequence:

1. Identify backend, metric, and score direction; confirm how the adapter applies thresholds.
2. Define the metadata schema and required filter conditions.
3. Ensure tenant and document permissions come from the authenticated security context.
4. Run retrieval directly using `SearchRequest` to verify `topK`, threshold, and filters before attaching the advisor.
5. Measure precision, recall, coverage, empty-result rate, and context tokens on a labeled question set.
6. Choose `topK` and threshold settings aligned with business goals, and validate on an independent test set.
7. Integrate `QuestionAnswerAdvisor` into `ChatClient` and verify the actual context injected.
8. Retain source metadata to generate citations and check answer faithfulness.
9. Build safe fallbacks for empty results; never drop security filters.
10. Monitor score distributions, latency, tokens, empty-result rate, and quality by language/query type.

`SearchRequest` expresses retrieval policy in one clear place. `topK` controls quantity, `similarityThreshold` controls relevance according to backend semantics, and `filterExpression` controls data scope. When all three are tuned and tested together, `QuestionAnswerAdvisor` supplies better-targeted context to the model and supports grounded answers.

## 14. Self-Check

1. How does `topK` differ from `similarityThreshold`?
2. Why must you determine whether scores represent similarity or distance before choosing a threshold?
3. Which metadata fields are commonly used in a `filterExpression` for a multi-tenant knowledge base?
4. Why must tenant ID never be taken from the question or unauthenticated client parameters?
5. When `QuestionAnswerAdvisor` finds no documents above the threshold, how should the application handle it?
6. Which metrics should be measured when tuning `topK` and threshold simultaneously?
7. Why must the application still manage source metadata and verify citations even when using QuestionAnswerAdvisor?
