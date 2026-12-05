# HyDE as a Custom Intermediate Query Generation Step

In RAG, user questions are often short, phrased as questions, and lacking domain terminology. Documents in a knowledge base, by contrast, are typically written as descriptive paragraphs, procedures, policy clauses, or structured guides. Even when both refer to the same topic, the embedding of a short question may not sit close to the embedding of the document passage containing the answer. As a result, the system can miss relevant evidence.

HyDE (Hypothetical Document Embeddings) bridges this gap by using a language model to generate a hypothetical document passage that could answer the question. The application embeds that hypothetical passage and uses the resulting vector to search real documents in the vector store. The hypothetical passage acts only as an intermediate query; it is not a real document and must never be used as evidence for the final answer.

In Spring AI, HyDE can be implemented as a custom `QueryTransformer`. A `QueryTransformer` accepts a `Query` and returns a new `Query`; `VectorStoreDocumentRetriever` then uses the transformed query text to retrieve `Document` objects. This places HyDE in the pre-retrieval stage of `RetrievalAugmentationAdvisor` while keeping the original question as the question the Chat Model must answer.

## Learning Objectives

After this lesson, you will be able to:

- Explain HyDE and why a hypothetical document passage is used as an intermediate query.
- Distinguish a hypothetical document from real retrieved evidence.
- Describe the flow of generating hypothetical text, embedding, and vector search.
- Implement HyDE using a custom `QueryTransformer` in Spring AI.
- Preserve `Query` history and context across transformation.
- Keep the original question for answer generation and citations.
- Combine HyDE with the original query, keyword search, and reranking.
- Control hallucinations, cost, latency, and access control.
- Evaluate HyDE with Recall@k, MRR, nDCG, and answer quality.

## What Problem Does HyDE Solve?

Suppose a user asks:

~~~text
How does a Spring Boot application obtain a new token when the refresh token expires?
~~~

The knowledge base might contain a passage like:

~~~text
When a refresh token expires, the authorization server rejects requests to issue a new access token.
The client must route the user through the re-authentication flow, then store the new token pair
and update the login session according to security policy.
~~~

The question and the passage share the same topic but use different phrasing. The question is a short request; the document is a procedural description using terms such as "issue a new access token", "re-authentication flow", and "login session". An embedding model may map these two text forms into different regions of vector space, making retrieval with the raw question less effective.

HyDE asks the Chat Model to write a hypothetical passage resembling documentation that would answer the question. That passage tends to use terminology closer to how the knowledge base is written. The embedding model turns the hypothetical passage into a vector, and the vector store searches for real `Document` entries near that vector.

### Processing Flow

~~~mermaid
flowchart TD
    Q["Original user question"] --> G["Chat Model generates hypothetical document"]
    G --> H["Hypothetical document passage"]
    H --> E["Embedding Model"]
    E --> V["HyDE query vector"]
    V --> S["VectorStore similarity search"]
    S --> D["Real Documents from knowledge base"]
    D --> P["Filter, merge, and rank"]
    P --> C["Evidence context"]
    Q --> A["Chat Model answers original question"]
    C --> A
    A --> R["Grounded answer"]
~~~

There are two separate data flows:

- The retrieval flow uses the hypothetical passage to build a search vector and fetch real `Document`s.
- The answer generation flow uses the original question together with the retrieved real `Document`s.

Never insert the hypothetical passage into context as if it were verified source material. If the hypothetical passage contains a wrong number, API name, or rule, that content is still just a model guess.

## How Does HyDE Work?

### Step 1: Generate a Hypothetical Document

The Chat Model receives the question and an instruction asking it to write a passage that might appear in documentation answering that question. The output should read like natural explanatory prose using domain-appropriate terminology and structure.

For the refresh token question, for instance, the hypothetical passage might cover:

- Conditions under which a refresh token remains valid.
- How the server validates the refresh token.
- The flow for issuing a new access token.
- How to handle an expired or revoked refresh token.

These serve as topical signals to guide search. The model may invent inaccurate details or add rules that do not exist in the actual system.

### Step 2: Embed the Hypothetical Passage

The Embedding Model converts the hypothetical document into a vector:

\[
v_h = E(h)
\]

Where:

- \(h\) is the hypothetical document passage generated by the Chat Model.
- \(E\) is the embedding model used in the pipeline.
- \(v_h\) is the HyDE query vector.

Real documents were already embedded during ingestion. The vector store compares \(v_h\) against those document vectors using the metric supported by the index, such as cosine similarity or inner product.

The hypothetical document embedding must live in the same vector space as the corpus embeddings. In standard setups, use the same embedding model and preprocessing rules for documents at ingestion time and queries at retrieval time. If the model exposes separate query and document modes, use whichever mode aligns with the index configuration; never mix vectors from two incompatible encoders merely because they share the same dimensionality.

### Step 3: Retrieve Real Documents

The vector store finds the top-k `Document`s whose vectors are closest to \(v_h\):

\[
D_k = TopK_{d \in C}\; Similarity(E(h), E(d))
\]

Where \(C\) is the set of indexed real documents. The returned results are `Document`s from the knowledge base, not the hypothetical document.

### Step 4: Use Real Evidence to Generate the Answer

After retrieval, the application can apply similarity threshold filtering, deduplication, reranking, and context truncation. The Chat Model receives the original question alongside the real `Document`s to produce the answer.

HyDE only improves candidate discovery. It does not verify facts, replace access control, or guarantee that every retrieved result is relevant.

## When Should You Use HyDE?

HyDE is helpful when there is a noticeable gap between how users ask questions and how documents are written:

- Questions are short while documents are long and terminology-heavy.
- Users do not know the specialized terms used in the knowledge base.
- Questions describe a scenario in everyday language while documents use technical phrasing.
- The system lacks enough labeled data to train a specialized retriever.
- Retrieval with the raw query shows low Recall@k even though evidence exists in the knowledge base.

For example, a user asks "Why does the order keep going back to awaiting approval?" while docs use terms like "pending approval state", "workflow transition", and "approval policy". A hypothetical passage can bridge the user's phrasing with the documentation's terminology.

### Poor-Fit Scenarios

| Query Type | Issue with HyDE | Recommended Handling |
| --- | --- | --- |
| Exact code lookup such as ERR-4017 | The hypothetical passage may drop or alter the code | Prefer exact match or hybrid search |
| Lookup of a specific amount, date, or ID | The model may invent or alter numbers | Keep the original query and use filters/keyword search |
| Very short query that is already unambiguous | An LLM call adds latency without improving retrieval | Use the original query |
| Query with negations or strict conditions | The hypothetical passage may weaken or invert conditions | Verify condition preservation and combine with the original query |
| Sources requiring strict legal or business precision | Hypothetical text may steer retrieval to a related but wrong scope | Use deterministic filters, exact queries, and source verification |
| Knowledge base lacks relevant documents | HyDE cannot fabricate real evidence that does not exist | Report that no matching evidence was found |

HyDE does not need to be mandatory on every request. You can route conditionally based on query type, length, initial retrieval results, or measured quality signals.

## How Does HyDE Differ from Rewrite and Multi-Query?

These techniques all alter how search is performed, but they produce different intermediate inputs:

| Technique | Intermediate Output | Goal |
| --- | --- | --- |
| `RewriteQueryTransformer` | Rewritten question | Clarify or condense the query for search |
| `MultiQueryExpander` | Multiple question phrasings | Broaden retrieval coverage from multiple angles |
| HyDE | Hypothetical document passage that could answer the question | Bring the query embedding closer to how real documents are written |
| `TranslationQueryTransformer` | Translated question | Convert the query into a language supported by the embedding model |

Rewriting typically still produces a question-form query. HyDE generates a document-style descriptive passage. `MultiQueryExpander` produces multiple independent queries; basic HyDE produces one hypothetical passage for a query.

HyDE can be combined with the original query or keyword search. Avoid chaining Rewrite followed by HyDE blindly without measuring benefit: each LLM call adds latency and cost, and errors from an earlier step can distort the next step.

## Implementing HyDE as a Custom QueryTransformer

Spring AI provides the `QueryTransformer` interface in package:

~~~java
org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer
~~~

This interface transforms one `Query` into another `Query` via its `transform` method. Spring AI includes built-in transformers such as `CompressionQueryTransformer`, `RewriteQueryTransformer`, and `TranslationQueryTransformer`. HyDE can be implemented as a custom transformer by using `ChatClient` to generate a hypothetical document and placing that text into the returned `Query`.

### Implementing the HydeQueryTransformer Class

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer;

public final class HydeQueryTransformer implements QueryTransformer {

    private final ChatClient chatClient;

    public HydeQueryTransformer(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public Query transform(Query query) {
        String hypotheticalDocument = chatClient.prompt()
            .system("""
                Write one concise hypothetical passage that could appear
                in a technical knowledge base and answer the user's question.
                Use relevant domain terminology and explanatory prose.
                Do not add citations, URLs, document identifiers or references.
                Do not claim that the passage is verified source material.
                Preserve important entities, negations and constraints
                from the question.
                Return only the passage.
                """)
            .user(query.text())
            .call()
            .content();

        if (hypotheticalDocument == null
                || hypotheticalDocument.isBlank()) {
            return query;
        }

        return new Query(
            hypotheticalDocument.trim(),
            query.history(),
            query.context()
        );
    }
}
~~~

This example uses the record-style `Query` API with `text`, `history`, and `context` components. The three-argument constructor preserves existing history and context when replacing the text content. If the Spring AI version in your project exposes a different API, check the Javadoc for that exact version before implementing.

The `hypotheticalDocument` output replaces only the `Query` text for the retrieval stage. `history` and `context` are preserved. This matters because `context` may hold a per-request filter expression; never let the model create or modify filters, tenants, or authorization scopes.

The snippet above sends `query.text()` directly and works well for standalone questions. For follow-up questions, you can construct the input from selected conversation history. Inside `transform`, replace `user(query.text())` with `user(buildHydeInput(query))`:

~~~java
String buildHydeInput(Query query) {
    String relevantHistory = formatRelevantHistory(query.history());

    return """
        Relevant conversation history:
        %s

        Current user question:
        %s
        """.formatted(relevantHistory, query.text());
}
~~~

`formatRelevantHistory` is an application helper that picks only necessary turns and caps tokens. Do not feed the entire history into the prompt if it may contain unrelated details or unnecessary user data.

### Creating a ChatClient for HyDE

Use a dedicated `ChatClient` for hypothetical document generation so you can control its prompt, timeout, token limits, and cost. Query transformation generally benefits from deterministic output; Spring AI documentation recommends configuring a low temperature, such as 0.0, on the `ChatClient.Builder` used for query transformation.

High-level configuration example:

~~~java
ChatClient hydeChatClient = ChatClient.builder(chatModel)
    .build();

QueryTransformer hydeTransformer =
    new HydeQueryTransformer(hydeChatClient);
~~~

The Chat Model is configured at the provider layer with low temperature, output token limits, and an appropriate timeout. Option configuration syntax depends on the provider and Spring AI version. Avoid using a large, expensive model for every query if a smaller model generates an adequate hypothetical passage.

### Preserving History When Generating Hypothetical Passages

If the question is a follow-up such as "What if the refresh token is revoked?", using `query.text()` alone may lack context. In that case, the transformer can include relevant turns from `query.history()` in the prompt to produce a more accurate hypothetical document.

Limit history by token budget and select only relevant turns. Do not send a long full conversation when most of it does not affect the current question. When returning the new `Query`, keep `query.history()` and `query.context()` as shown above.

### Error Handling and Fallbacks

If the Chat Model times out, returns empty output, or fails formatting, the application can fall back to the original `Query` so retrieval proceeds. Your fallback policy should track:

- How often HyDE is invoked.
- Timeout and empty-output rates.
- Fallback rate to the original query.
- Hypothetical document generation latency.
- Retrieval quality for requests with and without HyDE.

Do not swallow all errors silently. Authentication or provider configuration errors must be surfaced and alerted; for transient failures, fall back only when the original query is valid and sufficient request time remains.

## Wiring into RetrievalAugmentationAdvisor

Once you have the custom `QueryTransformer`, register it with `RetrievalAugmentationAdvisor`:

~~~java
DocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.70)
        .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(hydeTransformer)
    .documentRetriever(documentRetriever)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
~~~

This is Spring AI's Modular RAG integration style. `QueryTransformer` runs in the pre-retrieval stage; `DocumentRetriever` receives the transformed `Query` to fetch `Document`s. The user message sent to `ChatClient` remains the original question, while context is augmented from the retrieved real `Document`s.

`VectorStoreDocumentRetriever` uses the query text to run semantic search with support for top-k, similarity threshold, and metadata filters. Thus, when `QueryTransformer` returns the hypothetical document, the vector store embeds that text according to the `VectorStore` embedding configuration.

### Preserving Metadata Filters

Spring AI `Query` holds a context map. `VectorStoreDocumentRetriever` allows passing a per-request filter expression via the `FILTER_EXPRESSION` context key. Therefore, the transformer must preserve `query.context()` when constructing the new `Query`.

Example `Query` with a filter:

~~~java
Query query = Query.builder()
    .text(question)
    .context(Map.of(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "tenant == 'tenant-a' && visibility == 'INTERNAL'"
    ))
    .build();
~~~

Real filters must be built from the authenticated security context and server-side rules. The string above only illustrates syntax. Never accept tenant or permission conditions from the hypothetical document or any LLM-generated content.

If using advisor parameters or dynamic filter expressions in the retriever, verify how context is propagated in your Spring AI version. Regardless of approach, permission filters must be enforced on the vector store query after HyDE transforms the query.

## Preserving the Original Question During Answer Generation

A common design bug is using the hypothetical document as the final question sent to the Chat Model. That can cause the model to answer the hypothetical passage itself, even when it contains fabricated details.

Maintain two separate values:

| Value | Where It Is Used | Is It Evidence? |
| --- | --- | --- |
| Original question | Answer generation prompt and identifying user intent | User request, not evidence |
| Hypothetical document | Generating the search embedding for retrieval | No |
| Retrieved Documents | Context for the Chat Model and citation sources | Yes, after verifying source and permissions |

When integrating via `RetrievalAugmentationAdvisor`, the application calls `ChatClient` with `user(question)` as usual. The transformer only alters the `Query` passed to the retriever. Never overwrite the original question in the answer generation prompt.

If building a custom pipeline, keep `originalQuestion` separate and pass only `hypotheticalDocument` to the retrieval function. After obtaining real `Document`s, construct the prompt from `originalQuestion` and the verified `Document`s.

## Combining HyDE with the Original Query

HyDE can drop identifiers, numbers, negations, or exact constraints. A more resilient strategy runs branches in parallel:

1. Dense retrieval using the original query.
2. Dense retrieval using the hypothetical document.
3. Keyword or exact search using the original query when the question contains exact codes or names.
4. Merge results, deduplicate, and rerank.

For example, "Error AUTH-403 occurs after the refresh token expires" includes error code `AUTH-403`. A hypothetical passage may focus on the refresh token flow and omit the error code. Searching with the original query or keyword search keeps results matching the exact code.

### Merging Results

When combining multiple `Document` lists, you can use a `DocumentJoiner` to merge them. Reciprocal Rank Fusion (RRF) is one way to combine rankings without assuming scores from different retrievers sit on the same scale.

The RRF score typically takes the form:

\[
RRF(d) = \sum_{r \in R} \frac{1}{k_0 + rank_r(d)}
\]

Where:

- \(R\) is the set of result lists from the retrieval branches.
- \(rank_r(d)\) is the rank of Document \(d\) in list \(r\).
- \(k_0\) is a constant that dampens the impact of lower ranks.

After merging, deduplicate `Document`s by ID or content hash, preserve provenance for each source, and optionally rerank against the original question. Never compare raw cosine scores across different embedding models or sources with different metrics without calibration.

### Multiple Hypothetical Documents

An advanced variant generates several hypothetical passages from different angles. You can:

- Generate multiple independent hypothetical documents.
- Embed and retrieve for each passage separately.
- Merge the `Document` lists using RRF or a `DocumentJoiner`.
- Rerank against the original question.

In HyDE research, multiple hypothetical documents can be embedded and their vectors averaged. To average vectors, the application must interact with embedding vectors and vector search APIs directly; concatenating passages into one string and embedding it is not equivalent to averaging individual vectors.

For \(m\) hypotheses, one combination formula is:

\[
v_{hyde} = normalize\left(\frac{1}{m}\sum_{i=1}^{m} E(h_i)\right)
\]

This is a vector-level combination strategy, not the default behavior of `QueryTransformer`. Check your backend's similarity metric, vector normalization, and vector search API before adopting it.

A basic `QueryTransformer` returns one `Query`, which fits a single hypothetical document. Running multiple hypotheses in parallel requires an orchestrator or custom retriever; do not assume registering multiple `QueryTransformer` instances in an advisor creates independent parallel branches. Transformers run sequentially as a transformation chain on `Query`.

## Controlling Hallucination and Query Drift

Hypothetical documents are generated without retrieved evidence. As a result, they can introduce:

- Non-existent class names, APIs, or terms.
- Wrong framework versions.
- Guessed numbers, thresholds, or deadlines.
- Causal claims or business rules absent from documentation.
- An interpretation that drifts away from the user's original intent.

Risk mitigation measures:

1. Instruct the model to keep the hypothetical passage concise and on-topic.
2. Preserve identifiers, negations, numbers, and conditions from the question.
3. Forbid the model from adding URLs, citations, or references.
4. Cap output tokens and generation timeout.
5. Keep the original query as a fallback or parallel retrieval branch.
6. Enforce server-generated metadata filters.
7. Pass only real `Document`s as context and evidence.
8. Rerank results against the original question, not solely the hypothetical document.

Never assume an embedding model automatically washes out every fabricated detail in a hypothetical passage. Dense embeddings may smooth over minor details, but they can still pull search toward the wrong vector neighborhood if the passage drifts off topic.

## Latency and Cost Budget

Compared to raw-query retrieval, HyDE usually adds at least one Chat Model call before vector search. Total latency can be modeled as:

~~~text
T_total =
  T_hypothesis_generation
  + T_query_embedding
  + T_vector_search
  + T_post_processing
  + T_answer_generation
~~~

Depending on integration, query embedding may occur inside `VectorStoreDocumentRetriever`.

Additional cost depends on prompt length, hypothetical passage length, generation model choice, and the number of hypotheses generated. Generating multiple hypotheses or also running the original query increases retrieval calls and fusion overhead.

Controls:

- Enable HyDE only for query segments where raw-query retrieval performs poorly.
- Use a smaller Chat Model if hypothetical passage quality is sufficient.
- Cap output length.
- Set a dedicated timeout and fall back to the original query.
- Cache generated hypotheses for identical queries when permissions, corpus, and configuration remain unchanged.
- Monitor p50, p95, p99 latency and per-request cost.
- Cap the number of retrieval branches when generating multiple hypotheses.

Caching must be keyed by tenant, permissions, prompt version, model, and conversation context. Never share a hypothetical document cache across users with different permissions or data scopes if private context fed into hypothesis generation.

## Evaluating HyDE

You cannot conclude HyDE is better just because it generates fluent, professional-looking prose. Compare retrieval and answers across the same evaluation query set with known ground-truth evidence.

Set up at least three arms:

| Arm | Retrieval Strategy |
| --- | --- |
| Baseline | Original query |
| HyDE | Hypothetical document |
| Hybrid | Original query + HyDE, merged results |

If keyword search is available, include a dense + lexical hybrid arm as well.

### Retrieval Metrics

| Metric | Meaning |
| --- | --- |
| Recall@k | Share of relevant documents appearing in the top-k |
| Precision@k | Share of top-k documents that are actually relevant |
| MRR | Position of the first relevant result |
| nDCG@k | Ranking quality accounting for relevance grades |
| Duplicate rate | Rate of duplicate results after merging |
| Filter correctness | Share of results adhering to metadata filters and permission scope |

### Answer and Operational Metrics

- Faithfulness: is the answer supported by real retrieved `Document`s?
- Answer relevance: does the answer address the original question?
- Citation correctness: do citations point to the right `Document` and position?
- Hallucination rate: do any details appear only in the hypothetical document and not in real sources?
- Generation latency: time to generate the hypothetical document.
- End-to-end latency: total time from receiving the question to returning the answer.
- Fallback rate: fraction of requests falling back to the original query.
- Cost per request: combined cost of hypothesis generation, embedding, retrieval, and generation.

Break down evaluation by query category: conceptual questions, error codes, numeric queries, procedural questions, and multi-condition questions. HyDE may help one category while hurting another.

## Before-and-After HyDE Comparison Example

Suppose the knowledge base contains a document describing token revocation handling:

~~~text
When a refresh token is revoked, the authorization server rejects token issuance requests.
The application clears the old tokens from secure storage and prompts the user to re-authenticate.
~~~

Original query:

~~~text
Why does the app ask me to log in again even though I still have a session?
~~~

A hypothetical document might read:

~~~text
The application must check the refresh token status before requesting a new access token.
If the refresh token has expired or been revoked, the authorization server denies token issuance.
The client must clear stale credentials and redirect the user through the re-authentication flow.
~~~

The hypothetical passage uses terms closer to the real document—such as `refresh token`, `access token`, `authorization server`, and `re-authentication`. The vector store is more likely to surface the relevant document than with the raw query alone.

However, suppose the hypothetical document also adds "refresh tokens expire after 30 days" while the real documentation specifies no such limit. That 30-day figure must never appear in the final answer. Only real `Document`s with confirmed content may serve as evidence.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Feeding the hypothetical document into answer context | The model may state fabrications as facts | Pass only real `Document`s into context |
| Not preserving the original question | Answers drift away from the user's intent | Keep the original question separate in the generation prompt |
| Dropping the original query completely | Misses exact codes, numbers, and constraints | Combine with an original-query branch or keyword search |
| Dropping `Query.context` | Loses tenant or permission filters | Return the new `Query` with the original context |
| Letting the LLM generate metadata filters | Can retrieve outside authorized scope | Build filters from server-side security context |
| Generating overly long hypothetical passages | Increases cost and shifts vector topic | Cap output length and keep passages focused |
| Generating unbounded multiple hypotheses | Spikes latency and retrieval calls | Enforce quotas and concurrency limits |
| Assuming HyDE always improves recall | May increase query drift and lower precision | Run A/B evaluations per query category |
| Using an incompatible embedding model | Vectors live in different representation spaces | Use an encoder compatible with the document index |
| Not tracking fallbacks or timeouts | No visibility into HyDE stability | Emit dedicated metrics for the hypothesis step |

## Implementation Checklist

- [ ] HyDE is implemented as a custom `QueryTransformer` or equivalent pre-retrieval step.
- [ ] The prompt requests a short, on-topic hypothetical document passage.
- [ ] Output tokens, temperature, and timeout are configured.
- [ ] The returned `Query` preserves `history` and `context`.
- [ ] Metadata filters and access controls are server-enforced.
- [ ] The hypothetical document is used strictly to generate the retrieval embedding.
- [ ] Only real `Document`s enter the answer context.
- [ ] The original question is preserved for answer generation.
- [ ] A fallback to the original query exists when generation fails or returns empty.
- [ ] The embedding model is compatible with corpus vectors.
- [ ] An original-query branch is kept for codes, numbers, and exact keywords.
- [ ] Limits are enforced on hypothesis count and retrieval calls.
- [ ] Evaluated on Recall@k, MRR, nDCG, faithfulness, and citation correctness.
- [ ] Latency, cost, timeout, and fallback rates are monitored.

## Key Takeaways

HyDE generates a hypothetical document passage from the user's question, embeds it, and uses that vector to search the real document store. It helps bridge the gap between short user questions and the style of documentation. Because the hypothetical passage may contain inaccuracies, it must only be used to build the search vector—never treated as evidence or placed directly into answer context.

In Spring AI, HyDE can be implemented as a custom `QueryTransformer` registered in `RetrievalAugmentationAdvisor`. When constructing the new `Query`, preserve `history` and `context` so filters remain intact; keep the original question for the Chat Model; and treat only retrieved real `Document`s as evidence. Benchmark the original query, HyDE, and hybrid setups on your actual evaluation set to identify which query types benefit while keeping cost, latency, and query drift under control.

## References

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI API: QueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/QueryTransformer.html)
- [Spring AI API: VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Gao et al. (2022), Precise Zero-Shot Dense Retrieval without Relevance Labels](https://arxiv.org/abs/2212.10496)
