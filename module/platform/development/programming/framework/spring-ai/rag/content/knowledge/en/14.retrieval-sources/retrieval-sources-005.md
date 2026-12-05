# Hybrid Retrieval by Backend Capability and Custom Adapters

A RAG question may require both semantic understanding and exact matching. A user asks "What is error E-104 during synchronization?", while the documentation says "E104 – synchronization timeout". Vector search can recognize two semantically close phrasings; lexical search can locate the exact error code. Relying on only one strategy can miss critical evidence.

Hybrid retrieval combines at least two search strategies, typically lexical search and vector search. Lexical search matches words, phrases, codes, or exact fields; vector search matches semantically similar content. Results are merged and re-ranked using mechanisms such as Reciprocal Rank Fusion (RRF) or calibrated weights.

Spring AI provides the VectorStore abstraction and modular RAG components, yet specific hybrid search capabilities depend on the backend. Some systems run keyword and vector queries in a single request; some expose only vector similarity through the standard adapter; others require a custom adapter or application-layer orchestration. This lesson helps you choose the right implementation approach, map results back into Spring AI Documents, and maintain consistency in metadata, access permissions, citations, latency, and cost in SPRING_AI_RAG.

## 1. Why Vector Search Alone or Lexical Search Alone May Fall Short

The two search strategies have distinct strengths.

**Lexical search** matches based on words and text structure. Systems typically use inverted indexes, text analysis, field boosting, and ranking algorithms like BM25. It excels when queries contain:

- Error codes, product codes, clause numbers, or API names.
- Proper names, version numbers, and identifier strings.
- Phrases that must appear in the document.
- Business keywords with exact meaning.

**Vector search** converts questions and document content into embeddings and searches for nearby vectors. It excels when:

- Users phrase things differently from the wording in the documents.
- Questions use synonyms or natural language.
- Content is semantically related despite sharing no words.
- Users describe a problem by its symptoms rather than its technical term.

For example, a user asks "I cannot log in after changing my phone." The documentation may use the phrase "resetting multi-factor authentication on a new device." Vector search can recognize the semantic relationship. Yet if the user asks "What does error code AUTH-042 mean?", lexical search typically has the advantage in locating the exact code.

| Query | Lexical Search | Vector Search |
|---|---|---|
| Error code AUTH-042 | Strong when the code is indexed accurately | May miss if embeddings do not preserve codes well |
| "Cannot log in after changing my phone" | May lack exact keywords | Good when documentation uses different terminology |
| Specific API name | Matches verbatim | May return on-topic chunks for the wrong API |
| Naturally phrased question | Depends on vocabulary and analyzer | Usually understands meaning better |
| Question containing both code and description | Finds the code, may lack context | Finds context, may miss the code |

Hybrid retrieval combines both evidence sources to leverage their respective strengths. However, it does not guarantee better results automatically. If the analyzer is wrong, the embedding model is unsuitable, filters are inconsistent, or rank fusion is poor, hybrid search can add noise and increase cost.

## 2. Hybrid Retrieval Flow

A typical hybrid pipeline runs lexical and vector retrieval on the same question, then merges results:

~~~mermaid
flowchart TD
    A["User question"] --> B["Query preparation"]
    B --> C["Retrieval scope / ACL"]
    C --> D1["Lexical search"]
    C --> D2["Vector search"]
    D1 --> E["Rank fusion"]
    D2 --> E
    E --> F["Deduplicate by chunk ID"]
    F --> G["Rerank / post-process"]
    G --> H["Context builder"]
    H --> I["ChatModel"]
    I --> J["Answer and citations"]
~~~

Main steps:

1. Normalize or rewrite the question if needed while preserving the original question.
2. Determine the retrieval scope from the authenticated identity.
3. Run lexical search and vector search, optionally in parallel.
4. Merge rankings from the two lists.
5. Deduplicate using a stable chunk identifier.
6. Filter versions and apply post-processing/reranking.
7. Build context within the token budget while preserving source metadata.
8. Generate the answer, then verify citations if required by the business domain.

Distinguish hybrid retrieval from query expansion. Query expansion creates multiple phrasings for the same query; hybrid retrieval uses multiple distinct search mechanisms. Both can be combined, though query and candidate counts grow quickly, requiring limits and cost measurement.

## 3. Choosing a Strategy Based on Backend Capabilities

No single implementation fits every vector database. Before writing an adapter, verify what your backend supports for its specific version and service tier.

| Backend Capability | Implementation Approach | When Suitable |
|---|---|---|
| Native hybrid query | Send keyword query and vector query in the same request; backend fuses automatically | Backend has built-in lexical index, vector index, and rank fusion |
| Native vector + native full-text via separate APIs | Call two APIs on the same backend and fuse in the application | Backend has both features without a suitable single hybrid request |
| VectorStore + separate search engine | Call Spring AI VectorStore and a lexical search service, then fuse | Two systems already exist or have separate search requirements |
| Custom DocumentRetriever | Wrap native hybrid API or multiple retrievers inside a Spring AI adapter | Want to use hybrid retrieval inside RetrievalAugmentationAdvisor |
| Vector-only backend | Pair with an additional lexical engine or switch backends | Backend lacks suitable full-text search |

A key architectural decision is where rank fusion occurs:

- **Fusion in the backend:** the backend accepts both queries, applies filters, and ranks within one request. The application receives a single merged list.
- **Fusion in the application:** each retriever returns a separate list; the application normalizes identifiers, merges, and reranks.
- **Fusion in the adapter:** a custom DocumentRetriever calls multiple sources and returns one unified Document list to the RAG layer.

Prefer native hybrid when the backend fully satisfies requirements for filtering, permissions, ranking, and observability. Use application-level orchestration when coordinating multiple sources or when the backend does not provide the desired strategy.

## 4. Boundaries of VectorStore in Spring AI

Spring AI provides the VectorStore abstraction to add Documents and perform similarity search. This API lets an application swap vector stores without rewriting all vector storage and retrieval code.

Example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Error AUTH-042 during login")
    .topK(10)
    .similarityThreshold(0.70)
    .build();

List<Document> vectorResults =
    vectorStore.similaritySearch(request);
~~~

This call executes vector similarity search according to the VectorStore's capabilities. This standard API is not a portable contract for every kind of lexical search, BM25, or native hybrid query. Do not assume every VectorStore implementation shares the same keyword search capabilities or fusion mechanisms.

A backend may support hybrid search in its native API while Spring AI's VectorStore adapter exposes only part of that functionality through the common interface. When backend-specific features are needed, you can:

- Access the native client if the implementation provides a method for it.
- Use the backend's SDK/client inside an application-managed adapter.
- Write a DocumentRetriever executing native hybrid queries.
- Use a separate lexical retriever and fuse with VectorStore.

In Spring AI 2.1.0, several vector store implementations expose a native client for backend-specific features. For example, AzureVectorStore documentation describes getNativeClient() returning SearchClient; ElasticsearchVectorStore documentation describes the native Elasticsearch client. Availability of a native client and supported operations must be verified on the concrete implementation.

## 5. Native Hybrid Search: Letting the Backend Handle Both Branches

Native hybrid search fits when a single backend manages both keyword-searchable content and vector fields. The application sends the text query alongside the query vector; the backend runs both branches and merges results.

### Azure AI Search

Azure AI Search supports hybrid queries within a single search request: the search field executes full-text search, while vectorQueries executes vector search. Both branches run in parallel and results are merged using Reciprocal Rank Fusion (RRF).

A conceptual request looks like:

~~~json
{
  "search": "Error AUTH-042 during login",
  "vectorQueries": [
    {
      "kind": "vector",
      "vector": [0.12, -0.04, 0.31],
      "fields": "contentVector",
      "k": 20
    }
  ],
  "filter": "tenantId eq 'tenant-a'",
  "top": 10
}
~~~

This JSON illustrates the request structure; the three vector elements merely demonstrate numeric types, not an embedding usable on a real index. The vector field must contain the full number of floats matching the declared dimensions; the filter must follow the index's schema and OData syntax. Tenant must come from the server-side authenticated identity.

AzureVectorStore in Spring AI provides the VectorStore API and can access the native SearchClient via getNativeClient(). If you need a hybrid request containing both search and vectorQueries, an adapter can use the native client instead of calling only similaritySearch. The index schema needs text fields marked searchable, vector fields with matching dimensions/algorithm, and metadata fields configured filterable.

### Elasticsearch

Elasticsearch supports combining full-text/BM25 with dense vector kNN. The native retriever API can combine multiple branches using Reciprocal Rank Fusion or backend-supported ranking strategies.

Spring AI's ElasticsearchVectorStore provides vector similarity search and the native Elasticsearch client via getNativeClient(). When hybrid queries combining BM25 and kNN are required, the application can use the native Elasticsearch client inside a custom adapter and map hits to Documents.

Watch index configuration: text fields must use an appropriate analyzer; dense_vector fields must have the right dimensions and similarity metric; metadata filters must be applied consistently across both lexical and vector retrievers.

### When Using Native Hybrid

Advantages:

- A single backend manages schemas, permissions, and data.
- Both branches can execute within the same request.
- The backend can optimize candidate generation and fusion.
- Easy to keep filters uniform between lexical and vector search.
- The application receives a single ranked list.

Points to verify:

- Is native hybrid supported in your backend version and service tier?
- Is pre-filtering or in-query filtering supported during candidate generation?
- Can lexical and vector candidate counts be tuned independently?
- Does the backend use RRF, weighted fusion, or another algorithm?
- Is semantic reranking or separate reranking available?
- Is the returned score a vector score, lexical score, or fused score?
- Can per-branch scores and ranks be traced?

Do not apply a vector search threshold directly onto a fused score. Post-RRF scores sit on a different scale from cosine similarity or BM25.

## 6. Application Orchestration: Coordinating Multiple Retrievers

When the backend lacks native hybrid search or the application needs to combine different systems, run two independent retrievers:

- A vector retriever using Spring AI VectorStore.
- A lexical retriever using a search engine, SQL full-text, or another search service.

Each branch returns a ranked list of Documents. The application merges by chunk ID or document ID and uses RRF to produce a unified ranking.

~~~mermaid
flowchart LR
    A["Query"] --> B["Retrieval coordinator"]
    B --> C["VectorStoreDocumentRetriever"]
    B --> D["LexicalSearchService"]
    C --> E["Ranked vector list"]
    D --> F["Ranked lexical list"]
    E --> G["RRF fusion"]
    F --> G
    G --> H["Unique Documents"]
~~~

Example service orchestration:

~~~java
public List<Document> retrieveHybrid(
        String question,
        RetrievalScope scope) {

    List<Document> vectorResults =
        vectorRetriever.search(question, scope, 20);

    List<Document> lexicalResults =
        lexicalRetriever.search(question, scope, 20);

    return rrfFusion.fuse(
        List.of(vectorResults, lexicalResults),
        60,
        10
    );
}
~~~

In the example, vectorRetriever, lexicalRetriever, RetrievalScope, and rrfFusion are application-defined components. They are not built-in Spring AI classes. Each retriever must return Documents with stable IDs and source metadata.

Orchestration allows combining diverse backends and changing per-branch strategies. In return, the application must manage concurrency, timeouts, per-branch failures, filtering, rank fusion, deduplication, and telemetry itself.

## 7. Merging Rankings with Reciprocal Rank Fusion

Lexical scores and vector scores usually do not share a scale. BM25 can exceed 10; cosine similarity may lie in a narrow band; another backend may return distances where lower is better. Adding raw scores directly easily lets one branch dominate the other.

Reciprocal Rank Fusion (RRF) merges based on rank position instead of adding raw scores directly:

\[
RRF(d)=\sum_{i=1}^{m}\frac{1}{k+r_i(d)}
\]

Where:

- d is a Document.
- m is the number of result lists.
- r_i(d) is the Document's rank in the i-th list, starting from 1.
- k is a constant regulating the contribution of rank positions.

For example, a chunk ranked 2nd in vector search and 1st in lexical search receives the score:

\[
\frac{1}{60+2}+\frac{1}{60+1}
\]

If another chunk appears only at rank 1 of vector search, its score is:

\[
\frac{1}{60+1}
\]

Chunks appearing high in multiple branches are generally favored. The value 60 is a common constant used in RRF examples, not a top-k and not a similarity threshold. Evaluate an appropriate value for your candidate count and data characteristics.

### Fusion Example

| Chunk | Vector Rank | Lexical Rank | Notes |
|---|---:|---:|---|
| C01 | 1 | 8 | Strong semantic match |
| C02 | 4 | 1 | Exact term/code match |
| C03 | 2 | 2 | Ranked high by both branches |
| C04 | None | 3 | Found only by lexical search |
| C05 | 3 | None | Found only by vector search |

RRF can elevate C03 because both branches rated it well. C01 and C02 retain value because each branch can uncover evidence the other missed.

### When Can Weighted Scores Be Used?

Weighted fusion takes the general form:

\[
S(d)=\alpha S_{vector}(d)+\beta S_{lexical}(d)
\]

This works when both scores have been normalized or calibrated on validation data. If raw scores do not share a distribution, alpha/beta weights cannot solve the scale mismatch.

RRF is usually a safer starting point when scores are incompatible. Weighted fusion can be useful when the backend provides normalized scores or the development team has sufficient labeled data for calibration.

## 8. Deduplicating and Preserving Provenance

A chunk may appear in both lexical and vector results. When merging, do not place the same content into the context twice.

Use a stable chunk ID as the dedupe key. Do not compare text content alone because two identically worded chunks belonging to different tenants, documents, or versions may need to stay distinct.

Retain metadata fields:

| Metadata | Purpose |
|---|---|
| chunkId | Chunk identifier |
| docId | Source document identifier |
| source | Document source |
| version | Document version |
| retrievalSources | Branches that found the chunk |
| vectorRank | Rank in vector retrieval |
| lexicalRank | Rank in lexical retrieval |
| vectorScore | Raw score from vector backend if available |
| lexicalScore | Raw score from lexical backend if available |
| fusedScore | Fused score if computed by the application |
| retrievalStrategy | Native hybrid or application fusion |

Do not overwrite raw scores with the fused score. Keep separate fields so you can investigate why a Document landed at a given position. If one branch did not find the chunk, that branch's rank should be treated as absent rather than assigned an arbitrary value.

## 9. Creating a Custom DocumentRetriever for Spring AI

Spring AI defines DocumentRetriever to fetch Documents from a data source based on a Query. This interface is the right extension point when integrating a native hybrid API or coordinating multiple retrievers.

An adapter can accept a Query, call a backend gateway, and convert results into Documents:

~~~java
public interface HybridSearchGateway {
    List<HybridSearchHit> search(
        String queryText,
        RetrievalScope scope,
        int limit
    );
}

public record HybridSearchHit(
    String id,
    String content,
    Map<String, Object> metadata,
    double fusedScore,
    int rank
) {}

public final class BackendHybridDocumentRetriever
        implements DocumentRetriever {

    private final HybridSearchGateway gateway;
    private final RetrievalScopeProvider scopeProvider;
    private final int limit;

    public BackendHybridDocumentRetriever(
            HybridSearchGateway gateway,
            RetrievalScopeProvider scopeProvider,
            int limit) {
        this.gateway = gateway;
        this.scopeProvider = scopeProvider;
        this.limit = limit;
    }

    @Override
    public List<Document> retrieve(Query query) {
        RetrievalScope scope = scopeProvider.currentScope();

        return gateway.search(query.text(), scope, limit)
            .stream()
            .map(hit -> {
                Map<String, Object> metadata =
                    new HashMap<>(hit.metadata());

                metadata.put("retrievalStrategy", "native-hybrid");
                metadata.put("fusedScore", hit.fusedScore());
                metadata.put("retrievalRank", hit.rank());

                return new Document(
                    hit.id(),
                    hit.content(),
                    metadata
                );
            })
            .toList();
    }
}
~~~

In the example:

- DocumentRetriever, Query, and Document are Spring AI abstractions.
- HybridSearchGateway, HybridSearchHit, RetrievalScope, and RetrievalScopeProvider are application-defined types.
- The gateway calls the native API of Azure AI Search, Elasticsearch, or another backend.
- Scope comes from the server-side authentication context.
- The adapter converts hits into Documents so downstream RAG stages do not depend directly on the backend's SDK.

The gateway may execute a native hybrid query in a single request or call two branches and fuse in the application. Ensure ID, content, and metadata are mapped consistently; never drop source, page, version, or access permissions when creating a Document.

### Attaching the Adapter to RetrievalAugmentationAdvisor

Once you have a DocumentRetriever, you can use it inside RetrievalAugmentationAdvisor:

~~~java
DocumentRetriever hybridRetriever =
    new BackendHybridDocumentRetriever(
        hybridSearchGateway,
        retrievalScopeProvider,
        20
    );

Advisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(hybridRetriever)
        .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("What is login error AUTH-042?")
    .call()
    .content();
~~~

RetrievalAugmentationAdvisor orchestrates fetching Documents and augmenting context for the ChatModel. The adapter hides backend details while ChatClient and the generation layer continue working with standard Documents.

Add the appropriate Spring AI RAG dependency and verify APIs against your BOM version. The example builds on the DocumentRetriever and Query contracts of Spring AI 2.1.x; gateway configuration and native SDK calls belong to application implementation.

## 10. Combining VectorStore and a Lexical Retriever via an Adapter

When no native hybrid API is available, a custom DocumentRetriever can invoke two separate services:

~~~java
public final class CompositeHybridDocumentRetriever
        implements DocumentRetriever {

    private final VectorSearchService vectorRetriever;
    private final LexicalDocumentSearch lexicalRetriever;
    private final RetrievalScopeProvider scopeProvider;
    private final ReciprocalRankFusion fusion;

    @Override
    public List<Document> retrieve(Query query) {
        RetrievalScope scope = scopeProvider.currentScope();

        List<Document> vectorDocs =
            vectorRetriever.search(query.text(), scope);

        List<Document> lexicalDocs =
            lexicalRetriever.search(query.text(), scope);

        return fusion.merge(
            List.of(vectorDocs, lexicalDocs),
            60,
            10
        );
    }
}
~~~

This is an illustrative skeleton. VectorSearchService and LexicalDocumentSearch are application-defined wrappers. VectorSearchService can be implemented by calling Spring AI's VectorStoreDocumentRetriever or VectorStore.similaritySearch; LexicalDocumentSearch can use a search engine SDK.

Notes to keep in mind:

- Both branches must use the same retrieval scope.
- Run in parallel with bounded concurrency if the backend allows.
- Share the same chunk IDs and corpus version.
- Preserve raw rank/score from each branch.
- Deduplicate after fusion.
- Handle scenarios where one branch times out or returns an error.
- Never let a lexical search failure silently mark vector-only results as a successful hybrid retrieval.

If only one branch succeeds, you may fall back according to a defined policy, but tag the fallback status in traces and do not treat those results as equivalent to a full hybrid run.

## 11. DocumentJoiner and Limitations of List Concatenation

Spring AI includes DocumentJoiner to merge Documents retrieved from multiple queries or sources. ConcatenationDocumentJoiner concatenates lists, removes duplicates by ID, preserves Document scores, and sorts results by descending score.

ConcatenationDocumentJoiner fits simple merging when scores share the same semantics. It does not automatically turn raw BM25 scores and cosine similarity into a unified scale. When controlled rank fusion is needed, use:

- Native backend RRF if offered by the backend.
- A custom DocumentJoiner implementing RRF.
- A composite DocumentRetriever that fuses before returning results.

When using a custom DocumentJoiner, retain the map from Query to Document lists and store per-branch ranks. With a hybrid adapter that already returns a finalized list, there is no need to add another joiner merely to re-concatenate the same list.

## 12. Metadata Filters and Authorization Must Apply to Every Branch

Hybrid retrieval expands the retrieval surface area. If the vector branch filters by tenant while the lexical branch does not, unauthorized data can still leak into the context.

Principles:

1. Authenticate the user prior to retrieval.
2. Construct RetrievalScope on the server from actual tenant, roles, and permissions.
3. Pass the exact same scope to both lexical and vector branches.
4. Apply filters inside backend queries whenever possible, prior to building candidate sets.
5. Re-verify permissions before fusion/context assembly if data sources differ.
6. Never read tenantId or accessGroup from the question text.
7. Cache keys must include retrieval scope and corpus version.
8. Citations/source links are returned only when the user has access permission.

Spring AI's portable filter expresses metadata conditions in a common syntax across many VectorStores. However, native lexical filters may use their own syntax. The adapter must translate the same authorization policy to both branches and test the translation. If retrieval runs asynchronously, capture the verified retrieval scope and pass it explicitly into tasks; do not assume ThreadLocal or SecurityContext propagates automatically across every executor.

Do not retrieve all documents and filter permissions only at the end. Doing so can expose unauthorized content in logs, rerankers, caches, or intermediate prompts.

## 13. Designing Indexes to Support Hybrid Search

Hybrid retrieval is effective only when indexes store suitable data for both lexical and vector search.

### Content Fields

Text fields must be indexed so the lexical engine can analyze words, tokens, phrases, and document fields. Depending on the domain, you may need analyzers for Vietnamese, diacritic handling, compound words, identifiers, or synonyms.

Do not force a single analyzer across every field. For example:

- The content field uses a language-appropriate analyzer.
- Code or productId fields preserve raw tokens for exact matching.
- The title field can receive higher boost.
- Source/version/tenant fields serve filtering and do not need to participate in scoring.

### Vector Fields

Embedding vectors must match the exact dimensions and come from a compatible embedding model/revision. Query vectors must live in the same embedding space as document vectors. When models change, manage index versions and plan re-embedding.

### IDs and Metadata

Lexical and vector indexes must map to the same chunk ID. If each backend generates its own IDs, the application must maintain a mapping registry so fusion does not produce duplicates.

Important metadata fields:

| Field | Used For |
|---|---|
| chunkId | Deduplication and citation |
| docId | Document traceability |
| source | Displaying source |
| version | Selecting effective versions |
| tenantId | Data partitioning |
| accessGroup | Access control |
| title/section | Context and citations |
| page | Paginated document traceability |
| language | Filtering or selecting analyzers |
| effectiveFrom/effectiveTo | Content validity period |

## 14. Query Preparation and Exact-Match Protection

Query preparation helps both branches receive better-suited queries:

- Preserve the original question so codes or conditions are not lost.
- Extract identifiers, clause numbers, and exact-match strings into auxiliary fields.
- Normalize whitespace or characters without altering code content.
- Rewrite conversational follow-up questions into standalone queries when the subject is missing.
- Expand synonyms when lexical recall needs boosting.

Do not let query rewriting alter codes, monetary amounts, dates, negations, or product names. You can use a query plan structure:

~~~json
{
  "originalQuery": "What is login error AUTH-042?",
  "semanticQuery": "Cause and resolution for authentication error during login",
  "exactTerms": ["AUTH-042"],
  "filters": {
    "tenantId": "tenant-a",
    "language": "en"
  }
}
~~~

This is an illustrative application-defined structure. Exact terms should feed the lexical query or matching keyword fields; semanticQuery feeds the vector branch. Sensitive filters must be generated from server-side context.

## 15. Choosing Fusion and Reranking Strategies

After receiving two result lists, select an appropriate merging approach.

| Strategy | How It Works | Advantages | Risks |
|---|---|---|---|
| RRF | Sums reciprocal rank scores | No shared score scale required | Does not directly use raw score magnitudes |
| Weighted score | Normalizes then sums weighted scores | Allows tuning branch priorities | Requires calibration and drift monitoring |
| Rank interleaving | Alternates results from each branch | Simple, encourages diversity | Final order may not reflect relevance |
| Native fusion | Executed by the backend | Fewer round trips, leverages backend optimizations | Coupled to backend and version |

A reranker can run after fusion to re-score question–Document pairs. The candidate set should usually be larger than the final context, yet capped to control cost.

Do not rerank all results if retrieval quality is already strong. Measure uplift in nDCG, citation support, and answer correctness against added cost and latency.

## 16. Handling Errors, Timeouts, and Partial Results

With two branches, one branch can fail while the other succeeds. Define explicit behavior:

- If a native hybrid query fails outright, return an error or fall back according to policy.
- If one branch in orchestration times out, use the remaining branch if business policy allows.
- Record a partial-result status in traces.
- Never mark retrieval as a hybrid success if only one branch ran.
- Configure separate timeouts for each backend.
- Retry transient errors with bounds; never retry configuration errors indefinitely.
- Bound concurrency to avoid exhausting connection pools.
- Track error rates per branch.

If a question requires an exact code and the lexical branch fails, a vector-only fallback might miss the exact code. Classify queries containing exact identifiers and apply a fail-closed policy or notify of limitations rather than silently returning incomplete results.

## 17. Observing and Evaluating Hybrid Retrieval

Evaluate hybrid against two baselines: lexical-only and vector-only. Keep corpus, chunking, embedding model, filters, and question set fixed.

### Benchmark Query Set

Include at least:

1. Semantic questions with no overlapping keywords.
2. Questions containing error codes or product codes.
3. Questions combining both exact codes and natural descriptions.
4. Questions with abbreviations or synonyms.
5. Questions requiring multiple evidence chunks.
6. Questions with no answer in the corpus.
7. Questions across two tenants with differing permissions.
8. Questions referencing retired document versions.

### Metrics to Measure

| Metric | Goal |
|---|---|
| Recall@k | Finding relevant evidence |
| Precision@k | Reducing irrelevant candidates |
| MRR/nDCG | Bringing critical evidence to the top |
| Exact-match recall | Locating exact codes and identifier strings |
| Citation accuracy | Citations pointing to the exact chunk |
| Unique-source ratio | Preventing top-k from being crowded by duplicates |
| p50/p95 latency | Controlling retrieval time |
| Error/partial rate | Tracking failures per branch |
| Cost/query | Measuring embedding, search, and reranker costs |
| Unauthorized retrieval count | Must equal 0 |

Do not compare average fused scores alone. BM25, cosine, and RRF scores operate on different scales. Compare rankings and retrieval metrics on a labeled question set.

### Traces to Store

- requestId and original query.
- Normalized query or exact terms.
- Applied retrieval scope, without storing secrets.
- Backend, metric, and index version.
- Candidate list from each branch.
- Raw score, rank, and latency of each branch.
- Fusion strategy and fused rank.
- Document count after deduplication and reranking.
- Final context, token count, and citation IDs.
- Fallback/partial status along with the cause.

Logs and traces must comply with data policies. Store IDs, hashes, and minimal metadata instead of full sensitive contents.

## 18. Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| Hybrid returns more results but quality drops | Poor fusion or overly wide candidates | Evaluate each branch and tune candidates/fusion |
| Exact code does not rank first | Analyzer split or altered the code | Use keyword/exact field and inspect analyzer |
| Vector branch is good but lexical branch is noisy | Wrong analyzer, synonyms, or field boosts | Adjust schema and queried fields |
| One branch dominates all results | Added raw scores on mismatched scales | Use RRF or validated normalization |
| Same chunk appears twice | Deduplicated by text instead of chunk ID | Use stable IDs and keep provenance |
| Post-fusion score is lower than vector score | RRF sits on a different score scale | Never apply vector thresholds to fused scores |
| Wrong tenant results appear | One branch omitted ACL | Create a shared server-side retrieval scope |
| Latency spikes sharply | Branches run sequentially or concurrency too high | Run in bounded parallel; measure each stage |
| Vector and lexical indexes drift out of sync | Unsynchronized ingestion | Share chunk ID/version and monitor index lag |
| Cannot investigate rankings | Logged only fused score | Log per-branch raw rank/score and fusion metadata |

## 19. Lab: Building a Hybrid Retriever for Error Codes

Use a mock corpus with these documents:

- AUTH-042: authentication failure when token expires.
- AUTH-057: multi-factor authentication error on a new device.
- SYNC-104: synchronization timeout error.
- GUIDE-LOGIN: login and account recovery guide.

Steps:

1. Ingest the same set of chunks into the vector store and lexical index, keeping identical chunkId and version.
2. Create a question set containing "What is AUTH-042?", "I cannot log in after changing my phone?", and "How do I handle a synchronization timeout error?".
3. Run vector-only retrieval and save top-k.
4. Run lexical-only retrieval and save top-k.
5. Run native hybrid if supported by the backend; otherwise build two branches in the application.
6. Merge results with RRF and deduplicate by chunkId.
7. Compare the rankings of AUTH-042, AUTH-057, and SYNC-104 across each strategy.
8. Create a custom DocumentRetriever returning hybrid results as Spring AI Documents.
9. Attach the adapter to RetrievalAugmentationAdvisor and inspect the context.
10. Test tenant filtering; confirm no unauthorized Documents appear in either branch.
11. Inject a simulated error in the lexical branch and verify fallback/partial-result handling.
12. Compare Recall@k, MRR, citation accuracy, p95 latency, and cost/query.

The lab succeeds when learners can explain why lexical search finds exact codes, why vector search catches equivalent phrasings, how hybrid fusion orders results, and how the adapter preserves metadata and access permissions.

## 20. Pre-Release Checklist for Hybrid Retrieval

- [ ] Measured lexical-only and vector-only baselines.
- [ ] Verified whether backend supports native hybrid or requires an adapter.
- [ ] Decided where rank fusion runs.
- [ ] Schema includes appropriate searchable, vector, and metadata filter fields.
- [ ] Chunk IDs and versions are consistent across indexes.
- [ ] Exact query terms are preserved intact.
- [ ] Raw scores and ranks per branch are retained separately.
- [ ] Fusion uses RRF or calibrated weighted scores.
- [ ] Vector thresholds are not applied directly to fused scores.
- [ ] Deduplicated by stable ID while preserving provenance.
- [ ] Same retrieval scope/ACL applied to every branch.
- [ ] Timeouts, bounded retries, and partial/fallback policies are in place.
- [ ] Per-branch and fusion-step traces are recorded.
- [ ] Evaluated Recall@k, Precision@k, MRR/nDCG, citations, and latency.
- [ ] Tested tenant isolation and out-of-scope questions.
- [ ] Measured query, embedding, and reranking costs.

Hybrid retrieval enables SPRING_AI_RAG to combine lexical search's precision on exact terms with vector search's semantic understanding. Leverage native hybrid when the backend supports it well; when coordinating multiple sources or custom logic is required, build an adapter following Spring AI's DocumentRetriever contract. Either way, quality comes from proper schemas, consistent filters, principled fusion, and evaluation on real query sets.

## 21. References

- Spring AI Reference 2.1.0 — Vector Stores: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI Reference 2.1.0 — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI API — DocumentRetriever: https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html
- Spring AI Reference — Azure AI Search Vector Store: https://docs.spring.io/spring-ai/reference/api/vectordbs/azure.html
- Spring AI Reference — Elasticsearch Vector Store: https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html
- Microsoft Learn — Hybrid search in Azure AI Search: https://learn.microsoft.com/en-us/azure/search/hybrid-search-how-to-query
- Microsoft Learn — Hybrid search ranking with RRF: https://learn.microsoft.com/en-us/azure/search/hybrid-search-ranking
- Elastic Documentation — Hybrid search: https://www.elastic.co/docs/solutions/search/hybrid-search
