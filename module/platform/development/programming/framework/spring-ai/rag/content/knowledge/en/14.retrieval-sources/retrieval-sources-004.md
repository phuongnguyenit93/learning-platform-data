# Retrieving from Keyword Search Engines or Full-Text Indexes

In a Retrieval-Augmented Generation (RAG) application, vector search is not the only way to find documents. Many questions require exact matches against product names, error codes, policy numbers, contract IDs, technical terminology, or exact phrases appearing in documents. In such cases, a keyword search engine or full-text index can retrieve evidence more accurately and predictably.

Spring AI provides the `DocumentRetriever` abstraction to connect the RAG pipeline with diverse data sources, including search engines, vector stores, databases, and knowledge graphs. `VectorStoreDocumentRetriever` is the built-in implementation for semantic search over a vector store. For full-text search sources, an application can use a search engine's native API or an adapter such as Redis full-text search, then map results into `List<Document>` via `DocumentRetriever`.

This lesson explains how keyword search works, when to use it, how to integrate Redis full-text search with Spring AI, how to wrap a search engine as a `DocumentRetriever`, and how to combine lexical retrieval with vector retrieval to improve RAG coverage.

## 1. What Are Keyword Search and Full-Text Search?

Keyword search finds documents based on the occurrence of words, phrases, or identifiers in the content and indexed fields. Full-text search extends this by analyzing text into terms, normalizing them, and ranking documents by relevance.

Unlike simple substring matching, a full-text engine typically performs these steps:

1. **Tokenization:** splits text into tokens or terms.
2. **Normalization:** normalizes letter case, Unicode, punctuation, and whitespace.
3. **Language analysis:** may apply stemming, lemmatization, stopword filtering, or language-specific analyzers.
4. **Indexing:** builds an inverted index mapping each term to the documents and positions containing that term.
5. **Query parsing:** parses the query string into terms, phrases, AND/OR operators, or field conditions.
6. **Ranking:** computes relevance scores, usually based on term frequency in the document, term rarity, and document length.

For example, when a user asks "which login workflow triggers error `AUTH-401`?", keyword search can match the exact code `AUTH-401`. Vector search might find chunks describing authentication errors or expired tokens even without containing the exact code. The two approaches target different kinds of signals.

### 1.1. Inverted Index

Instead of scanning every document on each query, a full-text engine builds an inverted index. For example:

| Term | Documents Containing Term |
|---|---|
| `AUTH-401` | D12, D48 |
| `refresh-token` | D12, D18, D48 |
| `session-expired` | D18, D27 |
| `login-policy` | D27, D48 |

For the query `AUTH-401 refresh-token`, the engine can compute the intersection or union of term posting lists depending on query mode, then rank the matching documents. An inverted index enables fast retrieval at large dataset scale, though quality depends on the analyzer, field mappings, and query phrasing.

### 1.2. BM25 and TF-IDF

BM25 and TF-IDF are common ranking methods in full-text search.

- **TF-IDF** increases scores when a term appears frequently in a document while down-weighting terms that appear in most documents.
- **BM25** builds on term frequency and rarity while saturating the gain from repeated occurrences and normalizing by document length. This prevents a long document from automatically ranking first simply because it repeats a word many times.

A simplified form of BM25 for term `t` in document `d`:

\[
\operatorname{BM25}(d,t)=\operatorname{IDF}(t)\cdot
\frac{f(t,d)(k_1+1)}{f(t,d)+k_1(1-b+b\cdot |d|/\operatorname{avgdl})}
\]

Here `f(t,d)` is the term frequency in the document, `|d|` is the document length, `avgdl` is the average document length, and `k1` and `b` control term saturation and length normalization. This is a ranking model, not the probability that a document is correct.

## 2. When Should You Use Keyword Search?

Keyword/full-text retrieval is useful when the question contains surface signals that the user expects to match verbatim:

| Question/Data Type | Why Lexical Search Helps |
|---|---|
| Error codes such as `AUTH-401`, `ERR-0092` | Codes must match exactly; embeddings may treat similar-looking codes as close |
| Class names, APIs, methods, or variables | Exact symbols must be located in documentation or source code |
| Policy numbers, clauses, ticket IDs | Identifier strings matter more than general semantics |
| Product names, versions, SKUs | Specific keywords narrow down results effectively |
| Quoted phrases | Phrase search finds terms in their sequence of appearance |
| Questions about a rare term | A rare term is a strong signal in a full-text index |

For example, for the question "Which placeholder does `QuestionAnswerAdvisor` use to insert documents?", full-text search can locate exact chunks containing `QuestionAnswerAdvisor` and `question_answer_context`. For "How does this advisor append documents to the prompt?", vector retrieval can find an equivalent explanation even without matching keywords.

Do not choose lexical search for every query. When users phrase questions using synonyms, long descriptions, or wording very different from the source text, keyword search may miss relevant documents. In those cases, semantic search or hybrid search is usually more suitable.

## 3. Distinguishing Full-Text Query Types

A full-text engine typically supports multiple modes:

| Query Type | How It Works | Use Case |
|---|---|---|
| Term search | Searches one or more terms after analysis | Finding specialized terms or keywords |
| Phrase search | Matches a phrase in near-verbatim order | Process names, quoted sentences, or fixed expressions |
| AND | Requires all terms to appear | Finding documents satisfying all critical conditions |
| OR | Accepts any of the terms | Broadening scope when a query contains synonyms |
| Field search | Searches only within a specific field | Searching titles, bodies, document codes, or authors |
| Prefix/wildcard | Matches prefixes or string patterns | Looking up structured codes, if the engine and policy permit |
| Fuzzy search | Tolerates minor spelling differences | Handling typos, proper names, or near-matches |

These modes have different semantics across search engines. Check the specific parser and analyzer instead of assuming `"phrases"`, `AND`, wildcards, or fuzzy queries behave identically across every backend.

Avoid using leading wildcards or overly broad fuzzy queries by default. They can increase search cost, introduce noisy results, and return similar-looking but wrong codes.

## 4. Integrating Full-Text Search into Spring AI Architecture

Spring AI defines `DocumentRetriever` as an abstraction for retrieving `Document` instances from a data source. The contract accepts a `Query` and returns a `List<Document>`:

```java
package org.springframework.ai.rag.retrieval.search;

public interface DocumentRetriever extends Function<Query, List<Document>> {

    List<Document> retrieve(Query query);
}
```

This interface lets RAG consume a search source without depending on how the backend executes queries. The backend can be Elasticsearch, OpenSearch, Redis Search, Apache Lucene, PostgreSQL full-text search, or an internal search service.

In current Spring AI, `VectorStoreDocumentRetriever` is the built-in implementation for vector similarity search. Do not assume Spring AI ships a single generic `KeywordDocumentRetriever` for all search engines. For keyword/full-text backends, applications typically create an adapter implementing `DocumentRetriever` or use the dedicated API of an available adapter.

```mermaid
flowchart TD
    A[User question] --> B[Query / QueryTransformer]
    B --> C[DocumentRetriever]
    C --> D[Keyword or Full-text Engine]
    D --> E[Search hits]
    E --> F[Map to Spring AI Document]
    F --> G[DocumentPostProcessor]
    G --> H[QueryAugmenter]
    H --> I[Chat model]
    I --> J[Grounded answer]
```

`DocumentRetriever` is solely responsible for finding and returning documents. Preparing prompts, generating answers, citing sources, and evaluating quality live in downstream pipeline components.

## 5. Using Redis Full-Text Search with Spring AI

Redis Search and Query supports both vector similarity search and full-text search on `TEXT` fields. In Spring AI 2.1.0, `RedisVectorStore` provides the `searchByText(...)` method to find documents by keyword or phrase.

Maven dependency for Redis vector store:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-redis</artifactId>
</dependency>
```

Manage versions with the corresponding Spring AI BOM. Redis requires Redis Stack/Redis Query Engine enabled with a schema containing indexed text fields. Schema initialization in Spring AI is opt-in; enable `initialize-schema` only when you want the adapter to create the schema from application configuration.

### 5.1. Configuring Content and Metadata Fields

Example creating `RedisVectorStore` with a `content` field, BM25, and metadata fields:

```java
RedisVectorStore redisVectorStore = RedisVectorStore.builder(jedisClient, embeddingModel)
    .indexName("rag-documents")
    .prefix("rag:")
    .contentFieldName("content")
    .embeddingFieldName("embedding")
    .textScorer(RedisVectorStore.TextScorer.BM25)
    .inOrder(false)
    .metadataFields(
        RedisVectorStore.MetadataField.tag("tenantId"),
        RedisVectorStore.MetadataField.tag("status"),
        RedisVectorStore.MetadataField.text("title"),
        RedisVectorStore.MetadataField.text("contentType")
    )
    .initializeSchema(true)
    .build();
```

The example assumes `jedisClient` and `embeddingModel` are configured. `RedisVectorStore` requires an `EmbeddingModel` for vector features; calling `searchByText` does not embed the query, searching directly against the text field instead. If you only need lexical search, you can use a dedicated Redis Search client to avoid depending on the application's vector setup.

The field passed to `searchByText` must be a `TEXT` field in the Redis index. Metadata used for filtering must be declared with the proper `TAG`, `TEXT`, or `NUMERIC` type in the schema. If a metadata field is undeclared, the backend may fail to filter or return the field as expected.

### 5.2. Calling searchByText

Example searching for content containing the terms "Spring AI":

```java
List<Document> matches = redisVectorStore.searchByText(
    "Spring AI",
    "content",
    10,
    "tenantId == 'tenant-a' && status == 'PUBLISHED'"
);
```

Parameters include:

- `query`: string to search for.
- `textField`: `TEXT` field to search, such as `content` or `title`.
- `limit`: maximum number of results.
- `filterExpression`: optional metadata condition using Spring AI filter syntax.

Redis full-text search supports single-term matching, ordered phrase matching when `inOrder` is enabled, OR-semantics term matching when `inOrder` is disabled, stopword filtering, and multiple ranking algorithms. BM25 is the default choice in current Spring AI documentation; TF-IDF, BM25STD, DISMAX, or DOCSCORE can be chosen depending on configuration.

Note that `searchByText` is a method specific to `RedisVectorStore`, not part of the general `VectorStore` interface. If the variable is declared only as `VectorStore`, inject the concrete `RedisVectorStore` bean or wrap the text-search API in a dedicated service.

## 6. Wrapping Redis Full-Text Search as a DocumentRetriever

To use keyword search in Modular RAG, create an adapter implementing `DocumentRetriever`. The adapter converts `Query.text()` into a Redis query, applies a server-determined filter, and returns a list of `Document` instances.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.vectorstore.redis.RedisVectorStore;

public class RedisFullTextDocumentRetriever implements DocumentRetriever {

    private final RedisVectorStore redisVectorStore;
    private final SearchAccessPolicy accessPolicy;
    private final int limit;

    public RedisFullTextDocumentRetriever(
        RedisVectorStore redisVectorStore,
        SearchAccessPolicy accessPolicy,
        int limit
    ) {
        this.redisVectorStore = redisVectorStore;
        this.accessPolicy = accessPolicy;
        this.limit = limit;
    }

    @Override
    public List<Document> retrieve(Query query) {
        String filter = accessPolicy.currentFilterExpression();
        return redisVectorStore.searchByText(
            query.text(),
            "content",
            limit,
            filter
        );
    }
}
```

`SearchAccessPolicy` is an application-defined interface. It must derive tenant and permissions from the authenticated identity and build a safe filter. Never accept filter expressions directly from users or concatenate unvalidated request strings.

Register the retriever as a bean:

```java
@Bean
DocumentRetriever keywordDocumentRetriever(
    RedisVectorStore redisVectorStore,
    SearchAccessPolicy accessPolicy
) {
    return new RedisFullTextDocumentRetriever(redisVectorStore, accessPolicy, 8);
}
```

Then attach the retriever to `RetrievalAugmentationAdvisor`:

```java
Advisor keywordRagAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(keywordDocumentRetriever)
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(keywordRagAdvisor)
    .user(question)
    .call()
    .content();
```

When retrieval succeeds with no matching documents, the empty-context policy instructs the model to acknowledge missing evidence. Redis errors, timeouts, or access permission errors must be handled as retrieval failures rather than silently turned into empty results.

## 7. Integrating Elasticsearch, OpenSearch, Lucene, or PostgreSQL

Redis is one example where a text-search API is exposed directly on `RedisVectorStore`. For other backends, use the native search client and implement `DocumentRetriever` similarly.

| Backend | Retrieval Approach | Points to Watch |
|---|---|---|
| Elasticsearch | Use `match`, `match_phrase`, `multi_match`, `term`, and `bool` queries via the Elasticsearch Java client | `match` uses an analyzer; `term` is typically for keyword/exact fields |
| OpenSearch | Use OpenSearch Query DSL via the corresponding client | Verify analyzers, mappings, scoring, and filters for your cluster version |
| Apache Lucene | Create an `IndexSearcher`, parse queries, and read `ScoreDoc` | Application manages the index, updates, commits, and lifecycle itself |
| PostgreSQL Full Text Search | Use `tsvector`, `tsquery`, `websearch_to_tsquery`, and `ts_rank` | Choose a language-appropriate text search configuration; verify Vietnamese word segmentation support |

Conceptual SQL example with PostgreSQL:

```sql
SELECT
    id,
    title,
    content,
    ts_rank(search_vector, websearch_to_tsquery('simple', :query)) AS rank
FROM rag_document_chunk
WHERE tenant_id = :tenantId
  AND status = 'PUBLISHED'
  AND search_vector @@ websearch_to_tsquery('simple', :query)
ORDER BY rank DESC
LIMIT :limit;
```

`search_vector` is a `tsvector` column created and updated during document ingestion. `simple` is an illustrative configuration only; select a configuration/language fitting your data and word analysis needs. PostgreSQL does not fully solve Vietnamese word segmentation merely by changing the configuration name. A dedicated tokenizer or a search engine with an appropriate analyzer may be required.

After receiving results, the adapter converts each hit into a `Document`:

```java
Document document = Document.builder()
    .id(hit.chunkId())
    .text(hit.content())
    .metadata(Map.of(
        "sourceId", hit.sourceId(),
        "sourceVersion", hit.sourceVersion(),
        "pageNumber", hit.pageNumber(),
        "title", hit.title(),
        "tenantId", hit.tenantId()
    ))
    .build();
```

`hit` in the example is an application record mapped from the backend result. Keep `Document.id` stable and preserve locator metadata so downstream steps can generate citations and check permissions. Do not push entire raw search hits or unnecessary internal fields into the prompt.

## 8. Designing Analyzers and Indexes for Vietnamese

Vietnamese features tone marks and multi-syllable words separated by spaces. A multi-syllable sequence does not necessarily correspond to independent words. If an analyzer splits tokens strictly on whitespace, phrases like "hệ điều hành", "quản lý truy cập", or "xác thực đa yếu tố" may not be handled optimally for phrase or semantic matching.

When designing a Vietnamese index:

- Normalize Unicode consistently, typically using NFC, at both indexing and query time.
- Test letter casing, Vietnamese diacritics, special characters, and input variations.
- Evaluate tokenizers that support Vietnamese word segmentation or domain-specific term dictionaries.
- Keep an original field so phrase searches and citations do not alter source content.
- Optionally add a secondary accent-folded search field if business requirements need unaccented search; do not strip diacritics from the original field.
- Handle acronyms, class names, APIs, error codes, and document numbers separately using keyword/exact fields.
- Choose a stopword list based on real query sets; common language words may carry meaning in the business domain.

Do not strip Vietnamese diacritics across the entire index by default. Words differing only by tone marks can carry completely different meanings; if accent-insensitive search is needed, maintain a separate normalized field and evaluate precision to prevent noisy matches.

### Full-Text Fields and Exact Fields

A document can contain multiple fields serving different objectives:

| Field | Search Type | Example |
|---|---|---|
| `title` | Full-text, analyzed | Document title |
| `content` | Full-text, analyzed | Chunk content |
| `sourceId` | Exact/tag/keyword | `policy:POL-ACCESS` |
| `errorCode` | Exact or controlled prefix | `AUTH-401` |
| `version` | Exact | `v3.2.1` |
| `tenantId` | Exact filter | `tenant-a` |
| `status` | Exact filter | `PUBLISHED` |

Passing all fields through a single generic text analyzer can break identifiers. For example, `AUTH-401` might be split into `AUTH` and `401`; when exact matching is required, keep a separate keyword field and query it with exact matching.

## 9. Metadata Filtering and Access Control

Full-text search also requires filtering by tenant, status, classification, and user scope. Never search across the entire index and filter permissions afterward in the application, because out-of-scope content could appear in logs, traces, or intermediate processing steps.

With Redis, `searchByText` accepts an optional `filterExpression`. Filters must be generated server-side:

```java
String filter = accessPolicy.filterFor(authenticatedPrincipal);

List<Document> documents = redisVectorStore.searchByText(
    question,
    "content",
    8,
    filter
);
```

`accessPolicy.filterFor(...)` is application logic, not a Spring AI API. It must inspect tenant, roles, and access scope from the authenticated principal. If permissions cannot be determined, reject the query or return an empty set following fail-closed policy.

With Elasticsearch/OpenSearch, security conditions are typically placed inside the `filter` clause of a `bool` query so they do not affect relevance scores. With PostgreSQL, tenant and status conditions belong in `WHERE` and must be parameterized. Never concatenate raw user input into SQL or query DSL strings.

Beyond querying, re-verify permissions when a user opens a citation. Permissions can change after results have been retrieved; endpoints serving original documents must re-authenticate and authorize at open time.

## 10. Combining Keyword Search and Vector Search

Hybrid retrieval combines lexical search and semantic search to leverage the strengths of both:

- Keyword search excels at identifiers, proper names, exact terms, and phrases.
- Vector search excels at paraphrasing, synonyms, and semantic questions.

A pipeline can run both retrievers on the same question:

```mermaid
flowchart TD
    A[Query] --> B[Keyword DocumentRetriever]
    A --> C[VectorStoreDocumentRetriever]
    B --> D[Lexical hits list]
    C --> E[Semantic hits list]
    D --> F[Deduplicate and rank fusion]
    E --> F
    F --> G[DocumentPostProcessor / reranker]
    G --> H[ContextAugmenter]
    H --> I[LLM]
```

Do not add BM25 scores directly to cosine similarity without normalization, because the two scores have different scales and distributions. A common approach is Reciprocal Rank Fusion (RRF), which combines ranks rather than raw scores:

\[
\operatorname{RRF}(d)=\sum_{r\in R}\frac{1}{k+\operatorname{rank}_r(d)}
\]

Here `R` is the set of result lists from retrievers, `rank` is the document's position in each list, and `k` is a constant dampening the influence of top positions. After merging, you can rerank using a specialized model or a `DocumentPostProcessor` to select the final context.

`ConcatenationDocumentJoiner` in Spring AI can concatenate document lists from multiple queries or sources and retain the first occurrence on duplicate IDs. It is not synonymous with RRF. When rank fusion is needed, implement an appropriate `DocumentJoiner` or merge/rerank in a dedicated step.

## 11. Evaluating Keyword Retrieval Quality

Do not evaluate full-text search solely by whether queries return results. Build a realistic query set and mark the expected chunks. Common metrics include:

| Metric | Meaning |
|---|---|
| Precision@k | Proportion of top K results that are truly relevant |
| Recall@k | Proportion of relevant evidence found in top K |
| MRR | Position of the first relevant result |
| nDCG@k | Ranking quality when relevance levels vary |
| Zero-result rate | Proportion of queries returning no results |
| Exact-match success | Proportion of exact code/name queries finding the right document |
| p50/p95 latency | Retrieval latency |

Segment the evaluation dataset by query type:

- Error codes, document codes, class names, and APIs.
- Verbatim phrase or quote searches.
- Synonym or natural-language phrasings.
- Questions with typos, missing diacritics, or abbreviations.
- Vietnamese questions and mixed Vietnamese/English questions.
- Queries with tenant, status, and temporal conditions.

Compare keyword-only, vector-only, and hybrid on the same question set. If hybrid increases Recall while hurting Precision or adding excessive latency, tune limits, analyzers, fusion, and reranking.

## 12. Observability and Operational Optimization

Monitor each stage to identify whether quality drops originate in the analyzer, query, index, or post-retrieval steps:

| Group | Information to Track |
|---|---|
| Query | Raw query, normalized query, query type, and searched fields (with sensitive data scrubbed from logs) |
| Index | Document/chunk count, term count, index size, update timestamps, and indexing errors |
| Retrieval | Hit count, top ranks, zero-result rate, applied filters, and backend latency |
| Quality | Precision@k, Recall@k, MRR/nDCG, and evaluation results by query category |
| Resources | CPU, heap, cache, queues, I/O, and index storage |
| RAG | Document count after fusion, context token count, valid citations, and groundedness |

Optimization directions:

- Limit hits fetched from each retriever prior to fusion.
- Use indexed metadata filters and select appropriate search fields.
- Keep query parsing simple for exact lookups; enable fuzzy/prefix only when needed.
- Separate full-text and exact fields so analyzers do not break identifiers.
- Choose analyzers and stopword lists tailored to real data.
- Update indexes via events or controlled batches; delete stale chunks when documents are retired.
- Cap context after fusion and reranking before invoking the LLM.
- Cache query results only when the cache key includes query, tenant, filter, and index version.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Finds exact error code but misses explanatory text | Searching only exact terms or code resides in another field | Combine exact code field with full-text content and vector retrieval |
| Unaccented Vietnamese query returns too many results | Accent folding erases word distinctions | Keep original and unaccented fields separate; evaluate precision |
| Phrases split incorrectly | Unsuitable analyzer or phrase mode not enabled | Inspect token stream, analyzer, and phrase search settings |
| Results contain the words but miss the right document | Stopwords, stemming, or ranking skewed results | Inspect analyzers at both indexing and query time; review top hits and scores |
| Metadata filter finds nothing | Field not declared with right type or stale schema | Check mapping/schema and recreate index if needed |
| `searchByText` missing on `VectorStore` variable | API belongs specifically to `RedisVectorStore` | Inject the concrete type or wrap in a service adapter |
| Full-text search works but RAG lacks context | Retriever not attached to advisor or wrong Document mapping | Check `DocumentRetriever`, `Document.id`, text, and metadata |
| Lexical and vector results rank inconsistently | Scores are on different scales | Use rank fusion or a reranker; never add raw scores directly |
| Another tenant's documents appear | Missing or incorrect permission filter | Build filters server-side, fail closed, and test tenant isolation |
| Deleted documents still appear | Index missed deletion event or stale cache | Synchronize delete/update operations and invalidate caches by version |

## 14. Recommended Implementation Workflow

1. Determine whether queries require exact matching on codes, names, phrases, or terminology.
2. Choose a backend with a full-text engine and analyzers suitable for your language/data.
3. Design separate full-text fields, exact fields, and metadata filter fields.
4. Index chunk content along with `sourceId`, `sourceVersion`, `chunkId`, locators, and access metadata.
5. Select scoring such as BM25 or TF-IDF; configure phrases, stopwords, and tokenizers against real query sets.
6. Use Redis `searchByText` in Spring AI 2.1.0 if the backend is Redis Search; for other backends, write a `DocumentRetriever` adapter using the native client.
7. Attach the retriever to `RetrievalAugmentationAdvisor` and verify returned results are `Document` instances with complete metadata.
8. Apply tenant/permission filters server-side before placing documents into prompts.
9. If needed, combine lexical and vector retrieval via rank fusion and then rerank.
10. Evaluate Precision@k, Recall@k, MRR/nDCG, exact-match success, latency, and cost.
11. Monitor index freshness, document updates/deletions, and source-versioned caching.

Keyword search and full-text indexes help RAG handle queries that require matching specific names, codes, and phrases. In Spring AI, `DocumentRetriever` provides a unified integration point for bringing results from search engines or databases into Modular RAG; Redis `searchByText` is a built-in option for full-text retrieval in the Spring AI 2.1 line. When analyzers match the language, exact fields remain separate, permission filters are enforced, and evaluation runs on real queries, lexical retrieval effectively complements vector search to produce more trustworthy context.

## References

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference — Redis Vector Store and Text Search](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Spring AI API — DocumentRetriever](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html)
- [Elasticsearch — Full text queries](https://www.elastic.co/guide/en/elasticsearch/reference/current/full-text-queries.html)
