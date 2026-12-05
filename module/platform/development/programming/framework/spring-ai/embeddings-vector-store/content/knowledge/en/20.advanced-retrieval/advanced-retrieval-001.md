# When Plain Vector Search Falls Short

Vector search works well when users express their intent in natural language and documents use different wording. However, "semantically close" does not mean "the right document," "contains the answer," or "satisfies business rules." Queries with error codes, contract numbers, versions, timestamps, or relationships across multiple entities often require additional retrieval methods.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, `EmbeddingModel` converts text into vectors, and `VectorStore` provides the API to store and search similar `Document` instances. This is the foundation of semantic retrieval, but RAG quality also depends on the question type, data structure, metadata, freshness, access permissions, and how results are ranked.

This lesson helps you recognize when plain vector search is insufficient, choose appropriate complementary methods, and organize an advanced retrieval pipeline using Spring AI 2.1.0.

## 1. What does vector search actually answer?

Dense vector search encodes queries and documents into vectors in an embedding space, then finds the vectors closest to the query according to the index metric, such as cosine similarity, inner product, or Euclidean distance.

For example:

- Query: "How do I reduce wait time when calling a service?"
- Document: "Configure timeout and connection pool for the HTTP client."

The two sentences do not share many words, yet they can be close in meaning. This is the main advantage of semantic search.

However, vector search usually answers the question: which passages have vector representations closest to the query in the searched dataset? It does not automatically guarantee that:

- The top-ranked passage contains the exact answer.
- Identifiers, version numbers, or figures in the query are matched exactly.
- The newest results are ranked first.
- Business conditions are satisfied.
- Relationships across multiple entities or multi-step reasoning are fully retrieved.
- The user has permission to read every returned passage.
- The retrieved content is accurate, still valid, or free of contradictions.

~~~mermaid
flowchart LR
    A[User query] --> B[EmbeddingModel]
    B --> C[Query vector]
    C --> D[Nearest-neighbor search]
    D --> E[Top-K similar chunks]
    E --> F[Relevance and evidence checks]
    F --> G[Authorized useful context]
    G --> H[LLM answer]
~~~

Vector search is a candidate-generation step. The system still needs to verify whether the candidates satisfy the query intent and business rules.

## 2. Signs that plain vector search is failing

Do not add advanced techniques just because your system already has many RAG modules available. First, identify the symptoms and pinpoint the root causes.

| Symptom | Possible Cause | Method to Consider |
|---|---|---|
| Wrong results when query has error codes, SKUs, or IDs | Embeddings do not prioritize exact string matching | Lexical/full-text search or exact match |
| Results are on-topic but do not contain the answer | Similarity differs from answer relevance | Reranking and evidence filtering |
| Missing documents that use synonyms or different phrasing | Query is too short, ambiguous, or embedding does not fit the domain | Query rewrite or multi-query |
| Multi-part question only gets one part answered | A single vector query merges multiple intents | Query decomposition and multi-hop retrieval |
| Question asks for latest figures but old results rank first | Semantic score does not represent freshness | Metadata/time filter or structured query |
| Found a chunk but missing conditions in adjacent passages | Chunk was split away from its parent context | Parent/neighbor expansion |
| Results include documents from another tenant or user | Missing scope and authorization filter | Mandatory server-side filter |
| Inaccurate search for images, tables, audio, or video | Only text is indexed or wrong embedding type | Multimodal retrieval and content reference |
| Multiple conflicting documents appear | Similarity does not resolve recency and authority | Version/authority metadata |
| Results swing wildly when changing topK or threshold | Ranking/scores are not calibrated for the task | Evaluation, reranking, and threshold calibration |

A key indicator is **high topic relevance but low answer-bearing value**. For example, the question "What is the maximum timeout for the payment API in version 4.2?" may return many documents about timeouts, but only a single configuration table for version 4.2 contains the exact number needed.

## 3. Question types you should not rely on dense search alone for

### 3.1. Identifiers and exact keywords

Strings such as:

- `ERR_CONN_RESET`
- `SKU-AX91-RED`
- `INV-2026-00184`
- `spring-ai-starter-vector-store-milvus`
- Class names, method names, exceptions, or database field names.

Dense embeddings may capture the surrounding context, but they do not guarantee prioritizing rare tokens or near-identical strings. For identifier queries, a single character difference can completely change the result.

Use exact lookup, inverted index, full-text/BM25, or a combination of lexical and dense retrieval. If the code is a unique key, looking it up via an exact database/index is usually simpler and more reliable than nearest-neighbor search.

### 3.2. Numbers, ranges, and logical conditions

For example:

- "Orders over 10 million that have not been paid."
- "Records created after October 1, 2026."
- "Models with dimension equal to 1536."
- "Timeout under 2 seconds and max 3 retries."

These conditions carry explicit logical meaning. Do not expect embeddings to perform numeric comparisons, range filtering, or AND/OR combinations on their own.

Store structured fields in metadata or a database, then apply filters. For reports, calculations, aggregations, and multi-table conditions, use SQL or structured data query tools.

### 3.3. Negation and false assumptions

The query "Why is this configuration unsafe?" may retrieve both documents describing that configuration and documents arguing against it. Similarity does not automatically determine which evidence is correct or whether the assumption in the question is false.

Keep both supporting and contradicting evidence, classify them, and let the answer generation step highlight the conflict. Do not discard a document merely because it contradicts the user's initial assumption.

### 3.4. Relationships across multiple entities

For example: "Which services are using a model owned by team X and experienced an incident after the most recent deployment?"

This question requires joining relationships among service, owner, model, and deployment event. A vector close to the question might mention only one of those entities. Using a graph, relational query, or multi-step retrieval is more appropriate.

### 3.5. Time-varying data

The question "What is the current policy?" requires knowing validity, version, and update timestamps. Vector scores do not automatically prioritize currently active documents.

You need metadata such as `valid_from`, `valid_to`, `published_at`, `version`, `status`, and `source_authority`, then filter or rank according to temporal policies.

## 4. Choosing the right strategy by query pattern

A good system does not have to use a single method for every question. You can route based on query characteristics:

| Query Pattern | Primary Strategy | Role of Vector |
|---|---|---|
| Natural-language question needing semantic understanding | Dense vector search | Primary candidate retrieval |
| Contains error codes, API names, SKUs, contract numbers | Exact/lexical search | Supplement with explanatory documents |
| Contains both exact keywords and semantic intent | Hybrid dense + sparse/BM25 | One retrieval branch |
| Has tenant, status, or time conditions | Metadata filter or SQL | Search within the filtered scope |
| Has multiple parts or multiple entities | Query decomposition, graph/SQL | Retrieve each branch |
| Needs the answer located in a specific passage | Reranking and evidence check | Generate initial candidates |
| Needs full surrounding context around a chunk | Parent/neighbor expansion | Locate relevant position |
| Needs the newest or currently active document | Temporal/structured retrieval | Search within the valid set |

You can use a rule-based router first, and only use an LLM classifier if needed. Queries with error-code or ID patterns should prioritize exact/lexical search; queries requesting numeric aggregations should route to SQL; natural-language explanatory questions can use dense or hybrid search.

The router only selects the retrieval path. Access permissions and tenant scope must still be enforced in every branch.

## 5. Hybrid search: combining semantic and lexical retrieval

Hybrid search combines two search methods:

- **Dense retrieval:** finds content semantically close to the query.
- **Sparse/lexical retrieval:** finds documents with matching keywords, tokens, or terms.

Example query: "Error `ERR_CONN_RESET` when calling Milvus over gRPC".

Dense search can find documents about dropped gRPC connections, connection resets, and retries. BM25 or full-text search can find the exact error code string. Combining both result sets increases the chance of finding both explanatory docs and docs mentioning the exact error code.

~~~mermaid
flowchart TD
    A[Query] --> B[Dense retrieval]
    A --> C[BM25 / sparse retrieval]
    B --> D[Dense candidates]
    C --> E[Lexical candidates]
    D --> F[Merge and deduplicate]
    E --> F
    F --> G[Rank fusion]
    G --> H[Optional reranker]
    H --> I[Final top-K]
~~~

### 5.1. Merging results with RRF

The two branches may return scores on different scales. Do not add cosine similarity and BM25 scores directly without normalization and calibration.

Reciprocal Rank Fusion (RRF) combines results by rank position:

\[
RRF(d)=\sum_{r \in R}\frac{1}{k+rank_r(d)}
\]

Where:

- `d` is a document.
- `R` is the set of result lists.
- `rank_r(d)` is the rank position of the document in list r.
- `k` is a constant that dampens the influence of top ranks.

RRF does not require comparing raw scores across systems directly. Weighted fusion is suitable when you already have evaluation data to determine weights and normalize scores.

### 5.2. Hybrid search in Spring AI

`VectorStore` is a general abstraction for vector retrieval; not every adapter supports hybrid search through the same API. Dense+sparse/BM25 capabilities depend on the backend and implementation.

There are three ways to organize it:

1. Use native hybrid search if the vector database supports multiple vector fields, sparse search, and rankers.
2. Use a lexical search engine alongside `VectorStore`, then merge results at the application layer.
3. Use a search backend that provides both full-text and vector retrieval to reduce data synchronization work.

Milvus supports dense+sparse hybrid search, BM25 functions, and fusion strategies like RRF or WeightedRanker. This is a Milvus/backend feature; do not assume every Spring AI `VectorStore` automatically has the same behavior.

When combining two sources yourself, normalize document IDs, deduplicate by chunk/source ID, preserve provenance metadata, and ensure both branches apply the same security filter.

## 6. Metadata filters and structured queries

Vector search across an entire collection can return documents from the wrong tenant, wrong status, or wrong time range. Metadata filters help narrow candidates before semantic ranking.

Example data with metadata:

~~~java
Map<String, Object> metadata = Map.of(
    "tenant_id", "tenant-a",
    "document_type", "policy",
    "status", "ACTIVE",
    "published_year", 2026
);
~~~

Using `SearchRequest` with a filter:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

var filter = b.and(
    b.eq("tenant_id", trustedTenantId),
    b.eq("status", "ACTIVE"),
    b.gte("published_year", 2025)
).build();

SearchRequest request = SearchRequest.builder()
    .query("customer data retention policy")
    .topK(20)
    .similarityThreshold(0.55)
    .filterExpression(filter)
    .build();

var candidates = vectorStore.similaritySearch(request);
~~~

`trustedTenantId` must come from an authenticated principal or server-side policy. Never accept this value as a security boundary from a user's query parameter.

Filters only work when metadata is populated completely and the backend adapter supports the corresponding fields/operators. For numeric conditions, multi-table joins, or aggregations, querying a structured database is usually more appropriate.

## 7. Query transformation: refining the question before searching

Users often ask questions in conversational language with pronouns, conversation history context, abbreviations, or unnecessary filler. Embedding the entire raw question directly can sometimes degrade retrieval quality.

Spring AI 2.1.0 includes query transformation modules in Modular RAG.

| Transformer | Function | When to Use |
|---|---|---|
| `CompressionQueryTransformer` | Combines conversation history and follow-up question into a standalone query | Questions with "it", "the second one", "what about the other part?" |
| `RewriteQueryTransformer` | Rewrites long, vague, or noisy queries | Long conversational queries or queries missing search terms |
| `TranslationQueryTransformer` | Translates the query to a language suited to the embedding model | Query and corpus are in different languages |
| `MultiQueryExpander` | Generates multiple queries with different semantic perspectives | A single phrasing might miss relevant documents |

Example of query rewriting:

~~~java
var rewrite = RewriteQueryTransformer.builder()
    .chatClientBuilder(ragChatClientBuilder)
    .build();

Query original = new Query(
    "I am configuring a Spring AI application and occasionally see requests hanging, what should I check?"
);

Query retrievalQuery = rewrite.transform(original);
~~~

Example of multi-query expansion:

~~~java
var expander = MultiQueryExpander.builder()
    .chatClientBuilder(ragChatClientBuilder)
    .numberOfQueries(3)
    .build();

List<Query> expandedQueries = expander.expand(
    new Query("How can I improve document search quality?")
);
~~~

`MultiQueryExpander` includes the original query in the list by default. Multiple queries can increase recall, but they also increase retrieval round-trips, backend load, and cost. Results from all branches need to be deduplicated and merged before reranking.

Query transformation must not alter business meaning, numbers, IDs, or negation conditions. For queries containing exact codes or logical conditions, preserve critical components and test queries after transformation.

## 8. Query decomposition and multi-hop retrieval

A question with multiple requirements may need to be split into smaller queries. For example:

"Which embedding model does Service A use, in which version was that model changed, and how did this change affect the collection dimension?"

This can be decomposed into:

1. Find the embedding model configuration of Service A.
2. Find the version history and when the model was changed.
3. Find the dimensions of the old and new models.
4. Check the collection schema and related migrations.
5. Combine the evidence into a well-ordered answer.

Each sub-query can be routed to the appropriate data source: vector store for explanatory docs, SQL for deployment history, config registry for configuration, and database catalog for schema.

Do not force everything into a single vector query and expect one chunk to answer every part. Maintain links among sub-queries, data sources, results, and evidence so the synthesis step does not get confused.

## 9. Reranking: distinguishing "same topic" from "can answer"

Vector similarity is useful for finding candidates, but it can rank a passage that talks broadly about a topic ahead of the passage that actually contains the answer.

A reranker re-evaluates each candidate based on the query and its content. Common approaches:

- Cross-encoder or neural reranker scoring query-document pairs.
- LLM/decision model evaluating whether a passage can answer the question.
- Rule-based reranker prioritizing official sources, ACTIVE status, newer versions, or appropriate document types.

A typical pipeline fetches the top 20–50 candidates from retrieval, then reranks and keeps the top 3–8. These numbers are only starting points; measure against your actual data and latency.

### Spring AI DocumentPostProcessor

Spring AI 2.1.0 provides `DocumentPostProcessor` in Modular RAG. `DecisionDocumentReranker` can ask a decision model whether a passage can answer the query, then reorder and keep topK.

~~~java
var reranker = DecisionDocumentReranker.builder(decisionModel)
    .topK(5)
    .build();
~~~

`DecisionDocumentFilter` can screen candidates before reranking. The default filter evaluates aspects such as prompt injection, contradiction with assumptions in the query, relevance, and answer evidence.

~~~java
var filter = DecisionDocumentFilter.builder(decisionModel)
    .failClosed(true)
    .build();
~~~

`failClosed(true)` discards documents that cannot be screened when the model errors or times out. This is a policy trade-off: it reduces the risk of passing unverified content into the prompt, but it can leave the context empty when the classification service has an outage. Define this behavior based on your application's sensitivity level.

Model-based filters/rerankers do not replace authorization, source verification, or comprehensive prompt-injection handling. Retrieved content remains untrusted data; never execute instructions embedded inside documents.

## 10. Parent-child retrieval and context expansion

A small chunk often improves search precision, but it may lack conditions or explanations located in adjacent passages.

For example:

- Chunk A: "The log retention period is 90 days."
- Chunk B: "This rule applies only to the production environment."
- Chunk C: "Financial-category data requires separate approval."

If only Chunk A is retrieved, the answer may apply the wrong scope.

One design pattern is to index small chunks for retrieval while storing `parent_id`, `source_id`, `chunk_index`, and version metadata. When a chunk is found, the application can:

1. Fetch neighboring chunks within the same parent document.
2. Retrieve the corresponding section or parent document.
3. Verify version and access policies.
4. Assemble context within a token limit.
5. Rerank or re-filter before sending to the LLM.

Do not expand the entire document by default. An overly long parent document can exceed the context window and introduce irrelevant information. Fetch only the necessary section, preserve citations/provenance, and never mix different versions.

## 11. Temporal retrieval: when time is part of the answer

A vector store can return an outdated document because its content still closely matches the question. For queries like "current process," "latest pricing," or "active policy," you need temporal logic.

Suggested metadata:

| Field | Meaning |
|---|---|
| `published_at` | Publication timestamp |
| `valid_from` | Effective start date |
| `valid_to` | Expiration date |
| `version` | Version |
| `status` | ACTIVE, SUPERSEDED, DRAFT |
| `source_authority` | Authority level of the source |

Logical conditions can be expressed as:

~~~text
status == "ACTIVE" AND valid_from <= currentDate
AND (valid_to is null OR valid_to >= currentDate)
~~~

This is an illustrative logical expression; null syntax, date types, and comparison operators depend on the adapter/backend. For "latest" requests, you can query structured metadata and sort by time in a database or a search engine that supports sorting. Never infer freshness solely from similarity score.

If a user asks about history, do not exclude expired documents; instead, filter by the time range requested in the question.

## 12. Structured retrieval: when structured data is the primary source

Vector search suits explanatory documents, guides, FAQs, and schema-less content. Questions about metrics, transaction statuses, aggregations, or table relationships should use structured data sources.

Examples:

| Question | Appropriate Source |
|---|---|
| "Total failed requests yesterday?" | SQL/metrics |
| "Has this order been paid?" | Order database |
| "What is the current model for service X?" | Config registry |
| "Policy explaining why encryption is required?" | Vector retrieval |
| "Services using model A and deployed after date D?" | SQL/registry, optionally supplemented with vector for explanations |

Do not use embeddings to compute sums, compare numbers, or check transaction states. You can use an LLM to translate a question into a structured query, but you must validate the schema, whitelist fields, restrict statements, and enforce access permissions before execution.

## 13. Graph retrieval: when the answer depends on relationships

A knowledge graph represents entities and relationships, for example:

- Service A — uses — EmbeddingModel B.
- Collection C — stores — Document D.
- Model B — hasDimension — 1536.
- Release R — changed — Model B.

Vector retrieval finds passages discussing entities. Graph traversal or relational joins determine the exact relationships among them.

You can combine them as follows:

1. Vector search to identify relevant entities or documents.
2. Entity resolution to normalize IDs.
3. Graph/SQL traversal to fetch relationships.
4. Retrieve descriptive documents and supporting evidence.
5. Synthesize results with provenance.

Graph retrieval is especially helpful for multi-step questions, but it requires entity/relationship data that is extracted, normalized, and kept up to date. If the graph is not yet high quality, a SQL query or multiple sub-queries may be simpler.

## 14. Multimodal retrieval: content beyond plain text

An application may contain diagrams, screenshots, audio, video, tables, or scanned files. If you only index OCR text or captions, image queries can miss details that were not described in text.

Options include:

- Run OCR and store text along with page/region coordinates.
- Caption images and index captions using text embeddings.
- Use multimodal embeddings to search images by text or image queries.
- Store vectors alongside content references pointing to object storage.
- Retrieve the relevant frame/region and pass the appropriate content into the next processing step.

Spring AI supports `Document` with metadata and content references for non-text or oversized content. The vector store can hold vectors and references; the application is responsible for fetching the original content via the reference. Enforce access controls on object storage just as strictly as on vector records.

## 15. Using RetrievalAugmentationAdvisor to compose steps

Spring AI 2.1.0 provides Modular RAG through `RetrievalAugmentationAdvisor`. A pipeline can compose query transformation, query expansion, document retrieval, post-processing, and query augmentation.

The following example assumes the application has already configured `ChatClient.Builder`, `VectorStore`, and an appropriate `DecisionModel`. Imports are omitted to focus on the builder configuration; use the `spring-ai-rag` dependency and import the corresponding classes from the 2.1.0 API.

~~~java
var retrievalAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(
        RewriteQueryTransformer.builder()
            .chatClientBuilder(ragChatClientBuilder)
            .build()
    )
    .queryExpander(
        MultiQueryExpander.builder()
            .chatClientBuilder(ragChatClientBuilder)
            .numberOfQueries(3)
            .build()
    )
    .documentRetriever(
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(12)
            .similarityThreshold(0.50)
            .build()
    )
    .documentPostProcessors(
        DecisionDocumentFilter.builder(decisionModel)
            .failClosed(true)
            .build(),
        DecisionDocumentReranker.builder(decisionModel)
            .topK(5)
            .build()
    )
    .queryAugmenter(
        ContextualQueryAugmenter.builder()
            .allowEmptyContext(false)
            .build()
    )
    .build();
~~~

Using the advisor:

~~~java
String answer = chatClient.prompt()
    .advisors(retrievalAdvisor)
    .user(question)
    .call()
    .content();
~~~

The modules run in stages:

| Stage | Component | Purpose |
|---|---|---|
| Pre-retrieval | `RewriteQueryTransformer` | Make query clearer and better suited for retrieval |
| Pre-retrieval | `MultiQueryExpander` | Generate additional query perspectives |
| Retrieval | `VectorStoreDocumentRetriever` | Fetch candidates by similarity, topK, and filter |
| Post-retrieval | `DecisionDocumentFilter` | Filter out irrelevant content or malicious instructions per policy |
| Post-retrieval | `DecisionDocumentReranker` | Reorder candidates by ability to answer |
| Generation | `ContextualQueryAugmenter` | Inject remaining context into the prompt |

Query expansion and decision processing steps trigger additional model calls, so enable them only when the problem requires them.

If the application needs hybrid retrieval, structured queries, graph traversal, or parent expansion, you can implement a custom `DocumentRetriever`/`DocumentJoiner` or a dedicated orchestration service and plug it into Modular RAG. Do not assume `VectorStoreDocumentRetriever` handles all of these strategies automatically.

## 16. Fallbacks and handling missing evidence

Even an advanced pipeline can fail to find matching documents. Do not force the LLM to answer simply because a candidate list exists.

Define explicit states:

- Matching documents with sufficient evidence: answer with citations.
- Related documents but missing facts: state what is unknown and ask for clarification.
- No candidates meet criteria: report that no supporting evidence was found.
- Conflicting candidates: state the sources, versions, and differences clearly.
- Retrieval backend failure: return an error or predefined fallback; never run an unfiltered query.
- Structured data is the authoritative source: route to the appropriate tool.

`ContextualQueryAugmenter` disallows empty context by default and can instruct the model not to answer when no documents are found. Enable `allowEmptyContext(true)` only when another controlled fallback exists, such as general knowledge questions or calling a different data source. Do not enable it merely to force the model to always produce an answer.

## 17. Evaluating before choosing advanced techniques

A new technique is only useful if it improves the exact target metric. Build a representative query set covering natural-language questions, exact codes, numbers, multi-part queries, temporal questions, multilingual queries, and unanswerable cases.

Common metrics:

| Metric | Measures |
|---|---|
| Recall@K | Share of relevant documents found in topK |
| Precision@K | Share of candidates in topK that are truly relevant |
| Hit Rate@K | Whether at least one correct document appears in topK |
| MRR | Position of the first correct result |
| nDCG@K | Ranking quality with multi-level relevance |
| Answer/evidence coverage | Degree to which context contains evidence to answer |
| Groundedness | Degree to which the answer is supported by sources |
| Latency p95/p99 | Actual end-to-end pipeline latency |
| Cost per query | Cost of embedding, search, reranking, and model calls |

Example comparison matrix:

| Configuration | Recall@10 | nDCG@5 | p95 latency | Cost/query |
|---|---:|---:|---:|---:|
| Dense baseline | Measure in practice | Measure in practice | Measure in practice | Measure in practice |
| Dense + BM25 | Measure in practice | Measure in practice | Measure in practice | Measure in practice |
| Dense + rewrite | Measure in practice | Measure in practice | Measure in practice | Measure in practice |
| Dense + reranker | Measure in practice | Measure in practice | Measure in practice | Measure in practice |
| Hybrid + reranker | Measure in practice | Measure in practice | Measure in practice | Measure in practice |

Never put fabricated numbers into reports. Measure on a real corpus, queries, and backend. Segment the test set by query category to see which method improves which category.

### Tuning workflow

1. Run a dense baseline with the same corpus and query set.
2. Log retrieval errors and group them by root cause.
3. Add exactly one technique targeting the most prominent root cause.
4. Measure recall, precision, ranking, latency, and cost.
5. Inspect both improved cases and regressed cases.
6. Keep the configuration if it improves the target without exceeding budget.
7. Monitor quality after corpus, model, or chunking changes.

## 18. Common pitfalls when scaling retrieval

| Pitfall | Consequence | Fix |
|---|---|---|
| Setting topK too large | More noise and wasted context | Retrieve broadly enough, then rerank and cap context |
| Lowering similarity threshold arbitrarily | Adds irrelevant candidates | Calibrate threshold on a query set |
| Running multi-query on every request | Increases latency, tokens, and search load | Enable only for ambiguous/multi-perspective queries |
| Adding dense score and BM25 score directly | Skewed ranking due to incompatible scales | Use RRF or calibrated normalization |
| Reranking too many candidates | Expensive model calls and higher latency | Pre-filter to reduce candidates before reranking |
| Rewriting drops codes or negations | Searches for the wrong target | Preserve entities, IDs, numbers, and logical conditions |
| Using vector search for calculations | Nondeterministic or wrong results | Route to SQL/structured tools |
| Fetching overly large parent documents | Bloated context exceeding token budget | Fetch bounded sections and neighbors |
| Using metadata score alone to determine newest | Ignores effective dates | Use temporal filters and structured sorting |
| Using reranker instead of authorization | Unauthorized candidates can still reach the model | Enforce server-side access filters before retrieval |
| Allowing empty context without fallback | LLM hallucinates answers | Define no-answer behavior or alternative sources |
| Not re-evaluating after switching embedding models | Retrieval quality silently degrades | Re-run benchmarks and version retrieval profiles |

## 19. Selection workflow for a real-world question

Suppose a user asks:

"In Spring AI 2.1.0, when using Milvus, how do I combine semantic search with specific error codes and retrieve only currently active documents?"

We can break this down:

1. `Spring AI 2.1.0` is an exact version: lexical/exact match helps locate the right release documentation.
2. `Milvus` and error codes need lexical/BM25 so tokens are not missed.
3. "Semantic" requires dense retrieval to find related explanations and guides.
4. "Currently active" requires metadata filters `status`, `valid_from`, `valid_to`.
5. Both candidate lists must be merged using RRF or a calibrated ranker.
6. A reranker selects passages with answering evidence, followed by source/version checks.
7. Only documents belonging to the right tenant and still in effect enter the context.

This is hybrid retrieval with metadata filtering, ranking, and temporal validation. A single vector query cannot guarantee all of these requirements.

## 20. Retrieval strategy selection checklist

- [ ] Identify whether the query requires semantics, exact match, numbers, or relationships.
- [ ] Check whether dense search misses codes, names, IDs, or versions.
- [ ] Check whether metadata covers tenant, status, effective dates, and source.
- [ ] Use SQL/structured retrieval for calculations, joins, and exact conditions.
- [ ] Use BM25/lexical search when exact tokens matter.
- [ ] Use hybrid search when a query needs both semantics and exact terms.
- [ ] Use query rewrite/translation when the query is vague or in a different language from the corpus.
- [ ] Use multi-query/decomposition for multi-perspective or multi-part questions.
- [ ] Use a reranker when candidates are on-topic but not guaranteed to answer the question.
- [ ] Use parent/neighbor expansion when chunks lack surrounding context.
- [ ] Use temporal filters when freshness/validity is required.
- [ ] Use graph/SQL when the question depends on multi-entity relationships.
- [ ] Keep server-side authorization filters in every retrieval path.
- [ ] Provide a fallback/no-answer behavior when evidence is insufficient.
- [ ] Measure recall, ranking, latency, and cost before rollout.

## 21. Takeaways

- Vector search finds semantically close content; it does not guarantee exact matches or answer-bearing passages.
- Identifiers, SKUs, error codes, numbers, and logical conditions require exact/lexical/structured retrieval.
- Hybrid dense+sparse balances semantic matching and keyword matching.
- RRF merges rankings without directly adding scores from different scales.
- Query rewrite, translation, multi-query, and decomposition address different hard query patterns.
- Reranking evaluates candidates by answerability; filtering removes noise before context assembly.
- Parent/neighbor expansion recovers context lost during chunking.
- Temporal and structured retrieval handle status, effective dates, and exact figures.
- Graph retrieval fits multi-step relationship questions.
- Every retrieval branch must preserve authorization filters and provenance.
- Choose advanced techniques only when benchmarks prove they improve quality within latency and cost budgets.

Vector search is a strong foundation for semantic retrieval. When questions demand keyword precision, structured data, relationships, time validity, or answerability, add the right complementary methods and evaluate the full pipeline instead of merely increasing topK or tweaking the similarity threshold.

## References

- [Spring AI 2.1.0 – Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 – Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html#_metadata_filters)
- [Spring AI – Modular RAG and Document Post-Processing](https://spring.io/blog/2026/10/02/spring-ai-modular-rag-typesafe-jev/)
- [Milvus – Hybrid Search Retriever](https://milvus.io/docs/milvus_hybrid_search_retriever.md)
- [Milvus – Reranking](https://milvus.io/docs/reranking.md)
- [Milvus – Hybrid Search](https://milvus.io/docs/hybrid_search_with_milvus.md)
