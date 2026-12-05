# What Problems Do Keyword Search and Semantic Search Solve?

When a user enters a question, the system needs to find documents that are helpful for answering that question. The difficulty is that how users phrase things often differs from how information is written in the documentation. Someone might ask "how do I regain access?", while the document uses the phrase "recovering credentials". If you only match identical words, the system may miss the right document.

Keyword search and semantic search address two different aspects of this problem. Keyword search looks for matching textual signals; semantic search looks for content whose meaning is close to the question. A Spring AI application can use `EmbeddingModel` to convert text into vectors and `VectorStore` to store and retrieve those vectors. When you understand which types of queries each approach solves, you can choose the right search method or combine them to improve retrieval quality.

## 1. The Core Problem: Finding the Right Information Despite Different Phrasing

Suppose a technical support system stores troubleshooting guides. A user asks:

> The service cannot connect to the database after changing the password.

The relevant document might be titled "Updating secrets during database credential rotation". The two passages do not share many identical words, yet they describe the same situation. Keyword search may fail to rank this document high if key terms do not overlap. Semantic search has a chance to recognize the relationship between "changing the password" and "credential rotation".

Conversely, if a user searches for incident ID `INC-2026-0412`, table name `customer_order`, or version `Spring AI 1.0.0`, the system must preserve exact symbols. A result with similar meaning that contains a different ID or version will not satisfy the requirement. This is where keyword search is usually a better fit.

Therefore, before choosing a technology, you need to determine whether users are looking for a specific string, a meaning, or both at once.

## 2. How Does Keyword Search Work?

Keyword search (or lexical search) compares words and phrases in the query against indexed content. A search system typically normalizes text, tokenizes words, removes or handles certain variants, and builds an index for fast lookup. An inverted index maps each term to the documents containing that term.

Upon receiving a query, the system finds documents with matching terms and ranks them. Algorithms such as TF-IDF or BM25 can score how important a term is within a document and across the entire dataset. Ranking can also factor in document length, specific fields, phrase match quality, and application-configured weights.

For example, with the query `HTTP 429 rate limit`, the system can prioritize documents containing the exact `HTTP 429`, `rate limit`, or corresponding error-code fields. Operators can also search for a ticket ID, Java class name, table name, product code, or library version without needing to interpret the meaning of that string.

### Well-Suited Problems

- **Exact identifier lookup:** order IDs, ticket IDs, error codes, document IDs, usernames, or product codes.
- **Terminology and syntax lookup:** API names, classes, methods, table names, field names, configuration keys, error messages, and log snippets.
- **Finding content with required phrases:** contract clauses, exact policy wording, standard names, or a quoted phrase.
- **Filtering datasets by explicit conditions:** combining keywords with filters for date, status, document type, tenant, or access permissions.
- **Search explainable by textual traces:** operators can see which words or fields matched to understand why a document appeared.

### Limitations of Keyword Search

Keyword search depends heavily on spelling and indexing rules. If the question and document use synonyms, different phrasing, or different languages, the right document may not appear in the top results. Adding synonyms, domain dictionaries, stemming, or language analyzer configurations can improve results, but requires maintaining those rules.

Keywords also do not inherently understand relationships between concepts. A document containing many words from the query may still fail to answer the user's intent. For instance, a query about "restoring access" might match an article about "revoking access" because the words are textually similar, even though the actions and outcomes are opposites. Users need to inspect the actual content before relying on the result.

## 3. How Does Semantic Search Work?

Semantic search represents content as numerical vectors using an embedding model. A vector is a representation learned by the model from training data; texts with similar meanings generally have vectors close together in embedding space. The system also converts the query string into a vector, then searches for document vectors close to the query vector according to a metric supported by the vector store, such as cosine similarity, dot product, or Euclidean distance.

For example, the phrases "change database password", "rotate database credentials", and "update connection secret" can be represented as nearby vectors if the embedding model understands the language and domain in use. When a user asks a question using different phrasing, the system can still find relevant documents without requiring exact word overlap.

In Spring AI, `EmbeddingModel` provides the capability to generate embeddings. `VectorStore` provides the interface to store and search documents by vector; depending on configuration, the vector store also persists document content and accompanying metadata. For queries, the application sends text to the vector store's search operation; the integration layer performs the corresponding embedding and retrieval steps.

### Well-Suited Problems

- **Natural-language questions:** users describe a problem in their own words rather than knowing the terminology used in the documentation upfront.
- **Synonyms and equivalent phrasing:** "refund", "get money back", and "reimbursement" can lead to the same group of guides if the model supports the relevant language well.
- **Searching by topic or intent:** the query describes a goal, a symptom, or a situation rather than a fixed phrase.
- **Retrieving documents for RAG:** finding content passages capable of providing context for a language model to generate answers.
- **Content discovery in large document repositories:** users do not yet know the exact title of a document but can describe what they are looking for.

### Limitations of Semantic Search

Nearby vectors do not mean two pieces of content are completely equivalent or that a passage definitely answers the question correctly. Models may group together sentences on the same topic that differ in action, condition, or outcome. Negations, numbers, dates, identifiers, and versions generally need to be verified against the original content or an exact-matching mechanism.

Retrieval quality also depends on the embedding model, language, domain, how documents are split into chunks (chunking), metadata, and similarity settings. A model ill-suited for Vietnamese or internal terminology can produce poorly useful vectors. Chunks that are too long mix multiple topics; chunks that are too short can lose context. Generating embeddings and querying vectors also consume compute resources and incur latency and costs that must be monitored.

A similarity score is a ranking signal, not a probability that a document is correct. A fixed similarity threshold does not guarantee uniform quality across all datasets or question types. Applications must evaluate with real queries and inspect the retrieved content.

## 4. Comparing the Two Approaches by Need

| Aspect | Keyword Search | Semantic Search |
|---|---|---|
| Primary signal | Words, phrases, and text fields matching the query | Proximity between query vector and content vector |
| Phrasing | Effective when wording matches or suitable synonym rules exist | Can find content using different phrasing |
| Codes and symbols | Usually suitable for error codes, IDs, API names, versions | May treat different codes as topically close; do not rely solely on vectors |
| Intent and topic | Hard to infer without matching words | Better suited for queries describing intent or situations |
| Controllability | Controllable via fields, phrases, operators, and analyzers | Depends on embedding model, data, metric, and threshold |
| Preparation cost | Requires building and maintaining text indexes | Requires generating embeddings, storing vectors, and managing embedding lifecycle |
| Common failure mode | Right document uses different words from the query | Document on the same topic but with wrong condition, version, or negated meaning |

Neither approach is always better. Choose the approach based on the type of information users need to find, the characteristics of the data, and the level of precision the business requires.

## 5. Examples of Choosing a Method by Query

| Query | Preferred Method | Reason |
|---|---|---|
| `INC-2026-0412` | Keyword | This is an identifier requiring an exact match. |
| `Spring AI 1.0.0 SearchRequest` | Keyword, optionally combined with version filters | Library name, version, and API must be preserved verbatim. |
| "How do I fix the service losing connection after changing a secret?" | Semantic | The user describes a symptom; the documentation may use different terminology. |
| "Under what circumstances does the policy allow a refund?" | Semantic to locate documents, keyword or structured filtering to verify conditions | Need to search by intent first, then verify exact terms and clauses. |
| "Documents containing the phrase `data retention period`" | Keyword | The user requests a specific phrase. |
| "Documentation on how to reduce API response time" | Semantic | Documents may use "latency", "response time", or "performance tuning". |

A single query can contain both types of signals. For example, "guide to resolving error `ORA-01017` when changing password" has both an error code requiring an exact match and a situation description needing semantic understanding. For this kind of query, combining both methods usually yields better results.

## 6. When Should You Combine Keyword and Semantic Search?

Hybrid search gathers candidates from both a keyword index and a vector store, then merges or re-ranks the results. This approach leverages lexical search's ability to preserve exact codes and phrases while leveraging semantic search's ability to find semantically equivalent content.

A common processing flow:

1. Receive the query and determine explicit conditions such as tenant, document type, status, language, or time range.
2. Run keyword search to retrieve documents matching phrases, codes, or specific terms.
3. Run semantic search to retrieve documents whose vectors are close to the query embedding.
4. Merge candidate lists, deduplicate records, and combine rankings. You can use Reciprocal Rank Fusion (RRF), score normalization, or a reranking model.
5. Apply business rules and access permissions, then return the most relevant passages along with their sources.

Illustrative Java pseudocode example:

```java
List<Document> lexicalResults = keywordSearch.search(query, filters);

SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(10)
        .filterExpression(metadataFilter)
        .build();

List<Document> semanticResults = vectorStore.similaritySearch(request);

List<Document> results = rankFusion.combine(
        lexicalResults,
        semanticResults
);
```

`keywordSearch` and `rankFusion` in this example are components chosen or implemented by the application; the snippet illustrates how to coordinate two result sources, not a built-in hybrid search API shared by every `VectorStore`. Filter syntax and `SearchRequest` options must be checked against the Spring AI version and vector store your project uses.

Not every system needs hybrid search from day one. If the data store is small and queries are mostly identifiers, a keyword index may suffice. If users frequently ask natural-language questions over documentation, semantic search can be a good starting point. When both data and queries exhibit both characteristics, measure the quality of each method before deciding how to combine them.

## 7. Role of EmbeddingModel and VectorStore in Spring AI

In a Spring AI application, a semantic retrieval pipeline typically has two stages.

**Ingestion stage:** the application reads documents from sources, normalizes content, splits documents into appropriate chunks, attaches metadata, and feeds documents into `VectorStore`. The vector store uses the configured `EmbeddingModel` to generate embeddings and stores vectors along with required data. Metadata can include source, document type, tenant ID, version, effective date, or access permissions.

**Query stage:** the application receives a question, sends a search request to `VectorStore`, limits the number of results, and applies metadata filters where appropriate. The vector store generates an embedding for the query, compares it against stored vectors, and returns the closest documents. For cases requiring exact code or phrase matching, the application adds a text search component and merges the results.

Example of querying a vector store using the Spring AI API:

```java
SearchRequest request = SearchRequest.builder()
        .query("How do I restore the database connection after changing the password?")
        .topK(5)
        .similarityThreshold(0.70)
        .build();

List<Document> documents = vectorStore.similaritySearch(request);
```

This illustrative example assumes the application has already configured `VectorStore` and its corresponding dependencies. The `topK` value limits the number of documents requested; `similarityThreshold` filters by similarity threshold if the implementation supports that option. The `0.70` threshold is only an illustrative value, not a standard level applicable to every embedding model or vector store. Check the API of your Spring AI version and calibrate with evaluation data.

With PostgreSQL and PGvector, vectors can be stored in a column of type `vector` and queried using distance operators provided by the extension. If keyword search is needed, the application can use PostgreSQL full-text search or another text-indexing system. Both result sets can be combined at the application layer or via an appropriately designed database query.

Metadata filters play an important role in both semantic retrieval and hybrid architectures. For example, a question may only be allowed to search published documents belonging to the current tenant. Filters help narrow the candidate scope, reduce noise, and support data isolation. However, retrieval filters do not replace authorization checks at the application layer; the system must still ensure users only receive documents they are permitted to view.

## 8. Evaluating Search Quality

Do not choose a method based merely on a few test queries or the feeling that results "look right". Build a query set representative of how users actually search. For each query, record the documents or content passages considered relevant, their relevance grade, and mandatory constraints such as version, tenant, or effective timeframe.

Some commonly used metrics:

- **Precision@k:** out of the top `k` results, how many are relevant. This metric is useful when users only view a small number of results.
- **Recall@k:** out of all known relevant documents, how many the system finds within the top `k` results. This metric matters when missing a document could have serious consequences.
- **MRR (Mean Reciprocal Rank):** measures the position of the first relevant result; suitable when users typically only need to find one good answer.
- **nDCG:** considers both the position and relevance level of multiple results, suitable when multi-level relevance labels exist.
- **Latency and cost:** measures retrieval time, embedding generation cost, vector storage cost, and reranking cost if applicable.

Group queries when evaluating: queries containing codes, natural-language queries, multilingual queries, queries with negations, and queries with metadata filters. A method can achieve a good average score yet still fail on a critical query group. For RAG applications, additionally evaluate whether retrieved passages provide sufficient grounding to produce a correct answer; a good retrieval score does not automatically guarantee the final answer is accurate.

## 9. Common Design Mistakes

- **Using vector search for every type of query:** error codes, contract numbers, versions, and identifiers require exact-matching mechanisms.
- **Treating similarity scores as correctness probabilities:** scores depend on the model, vector store, and metric; calibrate them with real data.
- **Poor chunking:** chunks that are too long mix multiple topics, while chunks that are too short lose conditions and context.
- **Not managing embedding versions:** when changing the embedding model or preprocessing steps, old and new vectors may become incompatible; plan for re-indexing.
- **Ignoring metadata and access permissions:** results can be semantically right yet wrong in tenant scope, status, or viewing permissions.
- **Not updating changed data:** outdated documents can still be retrieved if synchronization, deletion, or expiration marking workflows are incomplete.
- **Testing only a few favorable questions:** your evaluation set must include hard queries, no-result queries, and nearly identical cases with differing conditions.

## 10. How to Make a Decision

Prioritize **keyword search** when requirements center on exact strings, codes, technical names, or mandatory clauses that must match. Prioritize **semantic search** when users describe intent, symptoms, or topics in natural language and documents may use different wording. Choose **hybrid search** when queries commonly contain both exact codes or terms and semantic descriptions.

In Spring AI, `EmbeddingModel` and `VectorStore` form the foundation for semantic search. To implement effectively, prepare quality documents and chunks, attach appropriate metadata, select a vector store based on operational requirements, and measure retrieval quality with representative data. If the business requires exact lookup, add a keyword index and a result-merging mechanism. The final decision should be based on relevance, controllability, latency, and cost for the specific system you are building.
