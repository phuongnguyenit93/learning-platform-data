# MultiQueryExpander and the Number of Generated Queries

In a **SPRING_AI_RAG** application, a single question can be phrased in many ways while still targeting the same information need. Vector search on a single query sometimes misses documents because the user's wording differs from how the knowledge base is written. Spring AI's `MultiQueryExpander` addresses this problem by using a chat model to generate multiple query variants with different semantic perspectives, after which the RAG pipeline performs retrieval for each variant and merges the retrieved documents.

The `numberOfQueries` parameter determines how many variants the model is asked to generate. `includeOriginal` controls whether the input question is kept in the list. These two parameters directly affect the number of retrieval branches, the number of candidate documents, evidence coverage, latency, and cost. It is important to understand that the number of generated queries is distinct from the number of documents fetched per query (`topK`).

## 1. Why Expand One Question into Multiple Queries?

Users typically ask questions in natural language, whereas technical documentation may use different terminology, API names, or structures. For example, a user asks:

> How does Spring AI handle a model timeout when calling the API?

In the knowledge base, relevant content might be written under phrasings such as:

- Configuring retry for a chat model when the provider returns a timeout error.
- Backoff policy and retry attempt limits when an LLM request fails.
- Handling `ReadTimeoutException` in HTTP calls to the model provider.
- Resilience and transient error recovery in Spring AI.

The embedding of the original question may not sit close to all chunks that use the specialized terms above. Generating a set of queries that express the same intent in different ways gives the vector store more opportunities to find the right chunks.

`MultiQueryExpander` is suitable when:

- The question is broad or has multiple equivalent phrasings.
- The documents use domain vocabulary different from the user's wording.
- The question has multiple aspects that require searching via sub-queries.
- A single query frequently misses evidence even though the document exists.

Not every query needs expansion. For short questions containing exact identifiers, class names, version numbers, or error codes, keeping a single query may already be accurate enough. Unnecessary expansion can introduce noise and increase cost.

## 2. How Does MultiQueryExpander Work?

`MultiQueryExpander` implements the `QueryExpander` interface in the `org.springframework.ai.rag.preretrieval.query.expansion` package. It takes a `Query`, calls a chat model via `ChatClient.Builder` to generate variants, and returns a `List<Query>`.

```mermaid
flowchart TD
    A[Input question: Query] --> B[MultiQueryExpander]
    B --> C[Chat model generates different phrasings]
    C --> D[List of expanded Queries]
    A --> E{includeOriginal?}
    D --> F[Final query list]
    E -->|true| F
    E -->|false| G[Generated queries only]
    G --> F
    F --> H1[Retrieval for query 1]
    F --> H2[Retrieval for query 2]
    F --> H3[Retrieval for query n]
    H1 --> J[DocumentJoiner]
    H2 --> J
    H3 --> J
    J --> K[Merged document set]
```

The process consists of three parts:

1. **Variant generation**: the chat model produces queries that differ in wording or angle while preserving the question's search goal.
2. **Keeping or dropping the original query**: if `includeOriginal` is enabled, the initial question is included in the final list alongside the variants. This is the default behavior.
3. **Retrieval and merging**: when used inside `RetrievalAugmentationAdvisor`, the retriever is called for each query; `DocumentJoiner` merges the document lists into a single result set.

`MultiQueryExpander` is only responsible for generating queries. It does not search the vector store itself, decide `topK`, or generate the final answer. Those tasks belong to `DocumentRetriever`, `DocumentJoiner`, post-processors, and the chat model in the pipeline.

## 3. numberOfQueries and includeOriginal Determine the Number of Retrieval Branches

The two most important configuration options are:

| Parameter | Meaning |
| --- | --- |
| `numberOfQueries(n)` | Number of query variants the chat model is requested to generate |
| `includeOriginal(true/false)` | Whether to include the input query in the final list; defaults to `true` |

When `includeOriginal` is `true`, the total final query count equals the number of generated variants plus one original query. When disabled, the list contains only the generated variants.

| Configuration | Requested Variants | Original Query | Expected Total Queries |
| --- | ---: | --- | ---: |
| `numberOfQueries(1)`, original enabled | 1 | Yes | 2 |
| `numberOfQueries(3)`, original enabled | 3 | Yes | 4 |
| `numberOfQueries(5)`, original enabled | 5 | Yes | 6 |
| `numberOfQueries(3)`, original disabled | 3 | No | 3 |

For example, configuring `numberOfQueries(3)` with the default `includeOriginal(true)` generates three variants and keeps the original question. When integrated with the advisor, the system executes four retrieval branches. Spring AI illustrates this setup in its RAG documentation and the technical blog post on Modular RAG. [Spring AI Reference — Query Expansion](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html) · [Spring Engineering Blog — Modular RAG](https://spring.io/blog/2026/10/02/spring-ai-modular-rag-typesafe-jev/)

This is critical when estimating load. Do not interpret `numberOfQueries(3)` as “only three searches in total” if `includeOriginal` remains enabled.

## 4. Configuring MultiQueryExpander Standalone

To clearly inspect expansion results, you can call `expand(...)` directly before wiring this component into the advisor:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;

public class QueryExpansionService {

    private final MultiQueryExpander expander;

    public QueryExpansionService(ChatModel queryExpansionChatModel) {
        this.expander = MultiQueryExpander.builder()
                .chatClientBuilder(ChatClient.builder(queryExpansionChatModel))
                .numberOfQueries(3)
                .includeOriginal(true)
                .build();
    }

    public List<Query> expand(String question) {
        return this.expander.expand(new Query(question));
    }
}
```

`ChatModel` is injected separately for the query-generation step. This lets you control the model used for query expansion and avoids accidentally reusing a `ChatClient` that already has a RAG advisor attached, which would trigger recursive pipeline calls. You can use a `ChatClient.Builder` injected by Spring Boot instead of `ChatClient.builder(chatModel)` if the application manages builders centrally.

The return value is `List<Query>`, not `List<Document>`. When calling `MultiQueryExpander` standalone, the application must run retrieval for each `Query` and merge the results itself. When using `RetrievalAugmentationAdvisor`, this orchestration is handled by the advisor.

## 5. Integrating with RetrievalAugmentationAdvisor

This is the standard usage in Spring AI. `queryExpander(...)` attaches `MultiQueryExpander` to the pre-retrieval stage; `documentRetriever(...)` supplies how documents are fetched per query; `documentJoiner(...)` merges the results.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.core.task.TaskExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MultiQueryRagConfiguration {

    @Bean
    RetrievalAugmentationAdvisor multiQueryAdvisor(
            ChatModel queryExpansionChatModel,
            VectorStore vectorStore,
            TaskExecutor ragTaskExecutor) {

        MultiQueryExpander expander = MultiQueryExpander.builder()
                .chatClientBuilder(ChatClient.builder(queryExpansionChatModel))
                .numberOfQueries(3)
                .includeOriginal(true)
                .build();

        return RetrievalAugmentationAdvisor.builder()
                .queryExpander(expander)
                .documentRetriever(VectorStoreDocumentRetriever.builder()
                        .vectorStore(vectorStore)
                        .topK(5)
                        .similarityThreshold(0.60)
                        .build())
                .documentJoiner(new ConcatenationDocumentJoiner())
                .taskExecutor(ragTaskExecutor)
                .build();
    }
}
```

Attach the advisor to `ChatClient`:

```java
@Bean
ChatClient ragChatClient(
        ChatClient.Builder chatClientBuilder,
        RetrievalAugmentationAdvisor multiQueryAdvisor) {

    return chatClientBuilder
            .defaultAdvisors(multiQueryAdvisor)
            .build();
}
```

In this example, `numberOfQueries(3)` and `includeOriginal(true)` produce four input queries for retrieval. `topK(5)` applies to each query, so before deduplication, the theoretical candidate count can reach up to 20 Documents. This is a simple upper bound; the actual number may be lower because a query might not return five matches or multiple queries might return the same chunk.

## 6. Distinguishing numberOfQueries from topK

These two parameters are often confused, yet they control two different layers:

| Parameter | Processing Layer | Effect |
| --- | --- | --- |
| `numberOfQueries` | Query expansion | Number of distinct search queries generated |
| `includeOriginal` | Query expansion | Whether to include the original query in the list |
| `topK` | Each retrieval call | Maximum number of Documents fetched per query |
| `similarityThreshold` | Each retrieval call | Drops Documents whose similarity score falls below the threshold |
| Post-join/rerank limit | Post-retrieval | Final number of Documents retained to build context |

If you set `numberOfQueries(3)`, `includeOriginal(true)`, and `topK(5)`, the pipeline has four queries, each fetching up to five Documents. That does not guarantee the final result will have 20 Documents. `DocumentJoiner` can remove duplicates, and post-processors can filter, rerank, or cap the chunk count before building context.

You can estimate the raw candidate count with the formula:

\[
N_{candidate}^{max} = (N_{generated} + I_{original}) \times topK
\]

Where `I_original` equals 1 when keeping the original query and 0 when dropping it. For example, three variants, keeping the original query, and `topK = 5` yields a raw candidate upper bound of `(3 + 1) × 5 = 20`.

This formula is used to estimate load and context budget. It does not predict the number of unique Documents after merging.

## 7. Parallel Retrieval and Result Merging

When the advisor receives the query list from `QueryExpander`, it executes retrieval for each query on the `TaskExecutor`. Branches can run in parallel, and results are then passed to `DocumentJoiner` to produce a unified list. If no query expander is configured, the advisor runs only a single query.

`ConcatenationDocumentJoiner` is the default joiner. It combines the document lists, preserves the first occurrence when a Document shares a duplicate ID, and orders results by score. Thus, the same chunk found by multiple variants does not need to appear repeatedly in the context. [Spring AI Reference — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

```mermaid
flowchart LR
    Q0[Original query] --> E[MultiQueryExpander]
    E --> Q1[Query 1]
    E --> Q2[Query 2]
    E --> Q3[Query 3]
    E --> Q4[Retained original query]
    Q1 --> R1[Vector search]
    Q2 --> R2[Vector search]
    Q3 --> R3[Vector search]
    Q4 --> R4[Vector search]
    R1 --> J[DocumentJoiner]
    R2 --> J
    R3 --> J
    R4 --> J
    J --> U[Merged Document set]
```

Parallel execution reduces wait time compared to sequential execution when the backend and executor have sufficient resources. However, increasing the number of branches can put pressure on connection pools, vector database request limits, and thread pools. Configure `TaskExecutor` with limits suited to your traffic instead of increasing the query count without measuring load capacity.

When more sophisticated ranking strategies are required, you can swap out the joiner or add a `DocumentPostProcessor` to rerank after merging. Do not assume scores across every query follow the exact same distribution; evaluate your join/rerank strategy on a real dataset.

## 8. How to Choose the Number of Queries

A larger number of variants can broaden coverage, but it also produces redundant queries, more candidates, and higher cost. Choose the count based on question complexity and measurable quality gains.

| Variant Count | Total Branches (with Original) | When to Try |
| ---: | ---: | --- |
| 1 | 2 | Simple questions where one extra phrasing is desired |
| 2 | 3 | Questions with a few differing terms or phrasings |
| 3 | 4 | Reasonable starting point for multi-angle questions |
| 5 | 6 | Multi-faceted questions, large knowledge bases needing high coverage |
| 8 or more | 9 or more | Try only when benchmarks prove clear benefit and infrastructure handles the load |

There is no single optimal number for every knowledge base. A small FAQ application may need no expansion at all. A multi-team technical documentation repository with rich terminology and varied question styles may benefit from three to five variants. Start small, measure recall and cost, and scale up only if warranted.

### Selection process

1. Build a representative question set covering simple questions, multi-part questions, internal terminology, and difficult queries.
2. Run a baseline with only the original query (`numberOfQueries` disabled or no expander).
3. Test 1, 2, 3, and 5 variants while keeping the embedding model, vector store, `topK`, threshold, and reranker fixed.
4. Compare ground-truth evidence found, unique Document counts, duplication rate, latency, and cost.
5. Pick the smallest count that meets the quality target; enforce a maximum cap to prevent runaway costs.

## 9. When Should the Original Query Be Kept?

`includeOriginal` defaults to `true`. Keeping the original query provides several benefits:

- Preserves the exact wording the user chose.
- Retains proper nouns, error codes, versions, or rare terms that the model might rephrase inaccurately.
- Allows retrieval on both the direct question and LLM-generated perspectives.

You can disable the original query when you only want to search using normalized queries, or when the pipeline already has a separate rewrite step and you do not want an extra branch for the pre-rewrite query. However, verify that the rewrite step does not strip important conditions.

Example:

```java
MultiQueryExpander expander = MultiQueryExpander.builder()
        .chatClientBuilder(ChatClient.builder(queryExpansionChatModel))
        .numberOfQueries(3)
        .includeOriginal(false)
        .build();
```

With this configuration, the final list contains only three variants. Compare against `includeOriginal(true)` on questions with exact identifiers, version numbers, API names, or negation conditions to check whether recall drops.

## 10. Writing Diverse Variants Without Drifting Intent

The quality of `MultiQueryExpander` depends heavily on the prompt and the model generating the queries. A list of four nearly identical sentences does not create diverse search angles. Conversely, overly broad sentences or added assumptions can pull retrieval away from the original intent.

Example with the question “How do I limit retries when the embedding API returns 429?”:

| Query | Assessment |
| --- | --- |
| “Configure retry count when the embedding provider returns HTTP 429” | Preserves intent and varies phrasing |
| “Backoff and rate limit when embedding API calls are throttled” | Adds near-synonym terms useful for technical docs |
| “Handling quota or too many requests errors in embedding client” | Expands to common error descriptions |
| “How to increase embedding provider account quota” | May drift off-intent if the user asked about application-side retries |

When customizing `promptTemplate(...)`, instruct the model to:

- Preserve the search goal and business constraints of the question.
- Produce genuinely different phrasings rather than repeating the original with minor word swaps.
- Preserve API names, classes, methods, error codes, versions, IDs, dates, and numeric values.
- Never invert negations, conditions, or cause-and-effect relationships.
- Never add assumptions, product names, or technologies absent from the question.
- If the question has multiple independent parts, generate corresponding sub-queries without dropping any part.

Spring AI lets you pass a `PromptTemplate` via the `promptTemplate(...)` builder method. Test custom prompts against questions containing identifiers and exact conditions; a prompt that works well on prose can distort queries containing code or version numbers.

## 11. Combining Query Transformation and Query Expansion

`RewriteQueryTransformer` and `MultiQueryExpander` serve different purposes:

| Component | Input | Output | Purpose |
| --- | --- | --- | --- |
| `RewriteQueryTransformer` | One Query | One rewritten Query | Clarify the question, remove noise, or resolve ambiguous wording |
| `MultiQueryExpander` | One Query | List of Queries | Generate multiple semantically equivalent search angles or sub-queries |

Both can be used together in `RetrievalAugmentationAdvisor` when a question is both verbose/ambiguous and requires multiple phrasings to search effectively. For example, rewrite turns a conversational question into a standalone query, and then the expander produces variants to boost coverage.

```java
RetrievalAugmentationAdvisor advisor = RetrievalAugmentationAdvisor.builder()
        .queryTransformers(rewriteQueryTransformer)
        .queryExpander(multiQueryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(new ConcatenationDocumentJoiner())
        .build();
```

Each module adds a model call or a group of operations. Start with one of the two, diagnose any remaining retrieval gaps, and only then add the second component. If both rewrite and expansion generate overly similar queries, cost increases without a proportional gain in coverage.

When combining multiple modules, inspect which version of the query reaches the retriever, joiner, and post-processor. In Modular RAG, the query used for searching may have been rewritten/expanded, whereas post-processing or augmentation still needs the original question to evaluate relevance and generate an answer aligned with the user's intent.

## 12. Impact on Cost, Latency, and Resources

Multi-query increases cost across two layers:

1. **Query generation**: the chat model must process the question and generate a list of variants. Query count, query length, and model choice affect output tokens and generation latency.
2. **Retrieval**: each query spawns a retrieval branch. With four queries each fetching up to five chunks, the vector store must process four retrieval calls and may return up to 20 raw candidates before merging.

| Change | Potential Benefit | Cost / Risk |
| --- | --- | --- |
| Increase `numberOfQueries` | Greater chance of finding different phrasings | More retrieval branches, more candidates, and higher duplication |
| Keep `includeOriginal(true)` | Preserves user query | One extra retrieval call |
| Increase `topK` | Fetches more evidence per query | Larger candidate set, context size, and rerank cost |
| Use a larger expansion model | May generate more accurate, diverse variants | Higher token usage, latency, and model cost |
| Run in parallel | Reduces total wait time when resources suffice | Higher concurrency, connections, and load on vector store |

Control measures include:

- Cap the maximum number of queries by question category or request budget.
- Use an expansion model with low cost and suitable latency; switch to a stronger model only when benchmarks show clear gains.
- Cap generated query length and drop empty or duplicate queries prior to retrieval if the application orchestrates execution.
- Configure `TaskExecutor` with bounds, timeouts, and queue capacities tailored to the vector store.
- Use a moderate `topK` per branch; rerank or cap context after merging.
- Monitor expansion tokens, retrieval call counts, unique chunk counts, p95 latency, and cost per request.

## 13. Evaluating the Effectiveness of Generated Query Counts

Do not evaluate `MultiQueryExpander` solely by the number of sentences generated. The ultimate goal is finding more useful evidence and improving answers.

| Evaluation Layer | Metrics / Questions | Meaning |
| --- | --- | --- |
| Query generation | Valid query count, diversity, duplicate rate | Does the model generate enough variants while keeping intent? |
| Retrieval | Recall@K, Precision@K, MRR, nDCG | Do variants retrieve additional relevant documents? |
| Join | Unique chunk count, duplicate ratio, source coverage | Does merging reduce duplicates and preserve good evidence? |
| Context | Context precision/recall, token count | Does final context contain enough evidence without bloat? |
| Answer | Faithfulness, groundedness, citation correctness | Are answers more accurate with better citations? |
| Operations | Latency p50/p95, retrieval calls, cost | Is the quality gain worth the resource overhead? |

A simple experiment can compare the following configurations on the same question set:

| Experiment | `numberOfQueries` | `includeOriginal` | Expected Total Queries |
| --- | ---: | --- | ---: |
| A — baseline | No expander | — | 1 |
| B | 1 | true | 2 |
| C | 2 | true | 3 |
| D | 3 | true | 4 |
| E | 3 | false | 3 |
| F | 5 | true | 6 |

Keep the embedding model, vector store, metadata filters, `topK`, threshold, joiner, and reranker fixed during the initial pass. Changing multiple factors at once makes it hard to tell whether improvements come from query expansion or another component.

Choose the query count based on marginal gains in recall or answer quality. For example, if moving from three to five variants only yields one duplicate chunk or chunks unused in the answer, the extra cost may not be justified. If moving from one to three variants surfaces a previously missed document, the new configuration may be worthwhile.

## 14. Testing and Handling Abnormal Cases

Test both `MultiQueryExpander` standalone and the advisor pipeline:

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Keep original query | `includeOriginal(true)` | List includes input query alongside variants |
| Drop original query | `includeOriginal(false)` | List contains only generated variants |
| Small count | `numberOfQueries(1)` | Generates one variant as configured |
| Larger count | `numberOfQueries(3)` | Generates three variants; four branches if keeping original |
| Preserve identifiers | Question with `HTTP 429`, `text-embedding-3`, `v2` | Queries do not drop or alter critical identifiers |
| Preserve negation | Question with “not”, “except”, “only when” | Does not produce variants that invert conditions |
| Multi-part | Question with two independent requirements | Sub-queries cover both parts |
| Duplication | Model generates near-identical variants | Measure duplicate ratio and deduplicate before retrieval if needed |
| Sparse retrieval results | Some branches return no Documents | Joiner still merges remaining branches cleanly |
| Single branch failure | Vector store times out on one query | Observe error, retry/fallback per policy; never silently treat partial results as complete |
| Concurrent load | Multiple requests expanding queries simultaneously | Executor and vector store stay within resource limits |

In unit tests, you can mock the chat model to verify configuration and the query list returned by the expander without depending on a live model. Integration tests should run against the target vector store adapter to measure branch counts, merged results, metadata filters, and latency. Whenever changing the chat model or prompt template, re-run the benchmark question set because query generation behavior may change.

## 15. Security and Reliability of Expanded Queries

Query expansion sends question content to an auxiliary chat model. If questions contain personal data, customer IDs, or internal information, evaluate the model provider's data handling policy and restrict what is passed into the query-generation step.

Additionally, LLM-generated queries are untrusted inputs that require controls:

- Never allow query expansion to alter tenant, ACL, or authorization conditions.
- Mandatory metadata filters must be attached from server-side security context on every retrieval branch.
- Preserve business constraints such as dates, versions, product scope, and negations.
- Cap the count and length of generated queries to guard against prompt injection or oversized outputs inflating cost.
- Never treat a generated query as evidence; only Documents returned by retrieval and passing validation may enter the context.
- Log query counts, lengths, and request IDs; avoid logging sensitive content or full questions unless necessary.

If query expansion fails to produce valid variants or the auxiliary model errors out, the application can fall back to the original query according to a defined policy. Fallbacks must be recorded to measure error rates and must never bypass security filters.

## 16. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| More queries do not increase recall | Variants are too similar or fail to expand key terms | Customize prompt, evaluate diversity, and try a smaller count |
| Results contain many duplicate chunks | Multiple queries hit the same chunk | Use a joiner that deduplicates by Document ID and track duplicate ratio |
| Answer drifts from question | Expanded queries add assumptions or drop conditions | Preserve entities, numbers, and negations; keep original query and test prompts |
| Latency spikes sharply | Parallel retrieval branches overwhelm backend resources | Reduce query count, bound TaskExecutor, and inspect connection pool |
| Model cost rises | Too many queries/long outputs or expensive expansion model | Reduce `numberOfQueries`, cap output length, and pick an appropriate model |
| Original query missing from results | `includeOriginal(false)` | Re-enable `includeOriginal(true)` if initial wording must be preserved |
| Only some branches return results | High threshold, overly strict filters, or unsuitable query | Inspect individual queries and metadata filters; never drop security constraints |
| Query expansion loops back into advisor | ChatClient used for expander inherits the main RAG advisor | Use a dedicated ChatClient/model builder for the expansion stage |

## 17. Recommended Implementation Workflow

1. Identify a specific retrieval gap that the original query fails to solve.
2. Build a representative question set and record expected evidence documents.
3. Configure `MultiQueryExpander` with a dedicated auxiliary chat model.
4. Explicitly set `numberOfQueries` and `includeOriginal`; do not rely on defaults when controlling load.
5. Attach the expander to `RetrievalAugmentationAdvisor` via `queryExpander(...)`.
6. Configure `VectorStoreDocumentRetriever` with `topK`, threshold, and per-request security filters.
7. Choose a `DocumentJoiner` to merge and deduplicate; add post-processors if reranking or context limits are needed.
8. Bound concurrency, timeouts, and maximum queries according to budget.
9. Measure recall, duplication, answer quality, latency, and cost on the same test suite.
10. Increase the query count only when marginal benefit is proven and the system sustains the load.

`MultiQueryExpander` gives a single question more opportunities to find evidence through diverse phrasings. `numberOfQueries` controls how many variants are generated, while `includeOriginal` decides whether the original question joins the search branches. Combining these two parameters with `topK`, a joiner, and resource bounds enables a Spring AI RAG application to balance retrieval coverage, context quality, latency, and cost.

## References

- [Spring AI 2.1.0 Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `MultiQueryExpander`, `numberOfQueries`, `includeOriginal`, `promptTemplate`, `RetrievalAugmentationAdvisor` integration, and parallel retrieval.
- [Spring AI API — MultiQueryExpander](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html): class, `expand(Query)`, and builder.
- [Spring AI API — MultiQueryExpander.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.Builder.html): `chatClientBuilder`, `numberOfQueries`, `includeOriginal`, `promptTemplate`, and `build`.
- [Spring AI API — QueryExpander](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/expansion/QueryExpander.html): contract for expanding one Query into a list of Queries.
- [Spring Engineering Blog — Spring AI Modular RAG and TypeSafe Jev](https://spring.io/blog/2026/10/02/spring-ai-modular-rag-typesafe-jev/): example of expanding into three variants, keeping the original query, running parallel retrieval, and merging results.
