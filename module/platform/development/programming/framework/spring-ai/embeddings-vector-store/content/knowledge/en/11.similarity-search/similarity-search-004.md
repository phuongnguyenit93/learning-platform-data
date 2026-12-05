# Using similarityThreshold and Handling No-Result Cases

Vector search typically returns the documents closest to the question, but "closest" does not mean "relevant enough to use". Even when the vector store contains no matching documents, the algorithm can still rank a few top vectors. If an application always uses those results to generate an answer, the system may feed off-topic content into context and cause the language model to hallucinate.

Spring AI provides the **similarityThreshold** parameter in `SearchRequest` to enforce a minimum similarity level for results. The application must choose the threshold based on actual data and models, while explicitly handling cases where a query returns no documents. A solid search flow must distinguish between a valid query with no matching content, an overly narrow query, ingestion errors, and backend connection errors.

## 1. Why Is a Similarity Threshold Needed?

Suppose a knowledge base contains these passages:

- "Customers may request a refund within seven days of receiving the goods."
- "Defective products are accepted for inspection and replacement under warranty conditions."
- "Orders are delivered to the confirmed address within the estimated timeframe."

A user asks: "I want to get my money back after buying an item."

Vector search can rank the refund passage at the top because the wording is semantically close. However, if the user asks "Is there overnight motorbike parking?" and the store only contains refund, warranty, and delivery policies, the vector store can still return a passage with the highest relative score in the dataset. That passage is merely the closest relative match, not necessarily relevant to the question.

A similarity threshold helps exclude results that fail to meet a minimum relevance level. If no results exceed the threshold, the application can inform the user that the knowledge base lacks relevant information, ask the user for clarification, or switch to another search method.

## 2. What Is similarityThreshold?

**similarityThreshold** is the minimum value that a search result must achieve according to the vector store's similarity evaluation. When building a `SearchRequest`, the application can specify the threshold alongside the query text and maximum result count.

Example with Spring AI:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("How long do I have to request a refund?")
    .topK(5)
    .similarityThreshold(0.72)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

The example uses `0.72` as an illustrative threshold, not a value suitable for every model. The builder syntax must match the Spring AI version used by the project.

In many Spring AI integrations, the threshold is expressed on a scale from 0 to 1, where higher values indicate stricter similarity requirements. However, how backends compute, normalize, or convert scores can differ. Check the documentation and implementation of the vector store in use before interpreting a specific value.

### 2.1. Threshold Is Not Correctness Probability

A similarity score of 0.8 does not mean the document is 80% accurate, nor does it mean the model is guaranteed to answer correctly. It is simply a score used to rank or filter vectors under a specific measurement.

The threshold only helps control candidate relevance. It does not verify that the content is accurate, still in effect, applicable, or authoritative. For example, two policies with similar wording that apply to two different customer groups can still achieve high similarity scores. The application must combine metadata, access scope, and content validation when business rules require it.

### 2.2. Distinguishing topK and similarityThreshold

The two parameters address two different objectives:

| Parameter | Role | Effect |
|---|---|---|
| topK | Limits the maximum number of returned results | Reduces or increases the number of candidates |
| similarityThreshold | Sets the minimum similarity level | Excludes results below the threshold |

For example, `topK` equal to 5 and threshold equal to 0.72 mean the application wants at most five results that satisfy the similarity condition. It may receive only three results or an empty list if not enough candidates meet the threshold.

Increasing `topK` does not replace setting a threshold. If `topK` is too large without an appropriate threshold, many off-topic passages can enter the context. Conversely, a threshold that is too high can drop relevant documents phrased differently from the question.

## 3. Choosing a Low or High Threshold?

A low threshold lets more results through, which generally increases the chance of finding relevant documents but can also introduce noise. A high threshold requires closer matches, which generally reduces off-topic results but can miss useful documents.

| Setting | Advantages | Risks |
|---|---|---|
| Low threshold | Covers more candidates, reduces the risk of missing matches | May receive a lot of irrelevant content |
| High threshold | Results are usually more focused | May return an empty list even when relevant content exists |
| Moderate threshold | Initial balance between coverage and precision | Still requires calibration against real data |

Do not choose a threshold solely by intuition or copy numbers directly from online examples. Scores vary with embedding model, data type, language, chunking strategy, metric, and backend. A threshold that works well for English questions may not suit a Vietnamese document corpus.

## 4. Configuring SearchRequest in Spring AI

A query typically specifies the question, maximum result count, threshold, and metadata filtering condition:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .similarityThreshold(0.72)
    .filterExpression("tenantId == 'tenant-a'")
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

In the example, `filterExpression` restricts the data scope by tenant. Supported expressions and operators depend on the Spring AI version and backend. The tenant condition must be built from a server-side authenticated identity, never directly from access values submitted by the client.

Configuration guidelines:

- The query must not be null or whitespace-only.
- `topK` must align with limits and intended usage.
- `similarityThreshold` must be configured based on evaluation results.
- Filters must restrict strictly to the set of documents the user is authorized to access.
- The model embedding the query must be compatible with the model used when storing documents.

If a backend does not fully support a parameter or implements it differently, inspect the implementation documentation. Do not assume all `VectorStore` implementations behave identically just because they accept a `SearchRequest`.

## 5. Handling Empty Lists Deliberately

When calling `similaritySearch`, the application must check the result list before passing documents to the RAG step or displaying them to the user.

Example:

~~~java
public SearchResult search(String question) {
    if (question == null || question.isBlank()) {
        return SearchResult.invalidQuery();
    }

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.72)
        .build();

    List<Document> documents = vectorStore.similaritySearch(request);

    if (documents == null || documents.isEmpty()) {
        return SearchResult.noRelevantDocuments();
    }

    return SearchResult.found(documents);
}
~~~

**SearchResult** is an application-defined result type used to distinguish invalid queries, no matching documents, and found documents. It is not a built-in Spring AI class.

Do not handle an empty list by automatically generating an answer from the model's general knowledge if the business requirement is to answer strictly from the knowledge base. In RAG, an empty list should usually halt grounded answer generation from documents, or route to an authorized fallback flow using another source.

## 6. Why Might There Be No Results?

An empty list does not always stem from the same cause. Classify the cause before deciding to lower the threshold or ask the user to rephrase.

| Cause | Symptom | What to Check |
|---|---|---|
| Threshold too high | Nearest candidates exist, but none reach the threshold | Test a lower threshold on an evaluation set |
| Store lacks matching data | Search finds no relevant candidates | Check ingested sources and knowledge scope |
| Filter too narrow | Removing the filter or using a test filter yields results | Check tenant, `documentType`, `language`, and status |
| `topK` or backend limit | Candidate count is restricted or query returns too few results | Check backend parameters and limits |
| Poor chunking | Content exists in source, but chunks lack titles or context | Inspect stored chunks and metadata |
| Incompatible model | Query vector and document vectors are not in the same embedding space | Verify model, version, and dimensions |
| Data not written | Source document exists, but vector store has no chunks | Check ingestion status and record count |
| Ambiguous or wrong-language question | Phrasing is not close to stored content | Ask for clarification or try a normalized query |
| Backend or connection error | Exceptions, timeouts, or service errors occur | Handle as a technical error, not as missing documents |

Distinguish empty results from errors. If the database is unreachable or the provider fails, never return a "no documents found" message as if the query succeeded.

## 7. Strategies for Handling No Matching Documents

An application can choose one or combine several approaches below, depending on business needs:

### 7.1. Clearly Communicate Knowledge Boundaries

If the store has no content meeting the threshold, reply concisely that the system could not find sufficiently relevant documents. You can guide the user to provide a product name, document code, timeframe, or more specific terminology.

Example:

~~~text
No sufficiently relevant documents were found to answer this question yet.
You can add the product name or clearly describe the case you need to look up.
~~~

The message should not claim that the information does not exist anywhere. It only reflects the current data store scope and search configuration.

### 7.2. Ask the User for Clarification

If the question is too short or ambiguous, ask for one helpful detail. For example, "how long is the period?" requires knowing whether the user is asking about refund, warranty, or delivery timeframes.

Do not expand the question by guessing sensitive details or choosing an ungrounded topic automatically. If the application can recognize different interpretations, display a brief clarifying question.

### 7.3. Controlled Retry with a Lower Threshold

In some systems, a second search pass with a lower threshold can be executed while explicitly marking those results as lower confidence. For example, the first pass uses 0.75; if no results are returned, the second pass tries 0.65 within the same filter scope.

Do not lower the threshold indefinitely or automatically drop authorization filters to force results. If the second pass finds documents, the application still needs to check whether the content is genuinely relevant before including it in an answer.

### 7.4. Combine Keyword Search or Hybrid Search

Vector search can miss identifiers, proper nouns, clause numbers, or exact phrases. If the user searches by product code or class name, keyword search can supply additional candidates.

Hybrid search combines vector results and keyword results, then merges and ranks them. Deduplicate by ID, preserve sources, and evaluate ranking behavior on a sample query set.

### 7.5. Fall Back to Another Authorized Knowledge Source

Some applications can search another data store or invoke a business service. Only do so when that source is within authorized scope and complies with security policies. Never silently route user data to an unconfigured external service.

## 8. Example Implementation of a Fallback Search Pass

Search passes can be represented with explicit configuration for easier tuning:

~~~java
public List<Document> searchWithFallback(String question) {
    List<Document> results = searchAtThreshold(question, 0.75, 5);

    if (!results.isEmpty()) {
        return results;
    }

    return searchAtThreshold(question, 0.65, 8);
}

private List<Document> searchAtThreshold(
        String question,
        double threshold,
        int topK) {

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(topK)
        .similarityThreshold(threshold)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

This is an illustrative example of a two-pass policy, not a recommended default configuration. In a real application, both thresholds must be determined through empirical evaluation. Authorization filters and tenant conditions must be passed consistently to both passes. If the second pass returns results, attach a fallback status to `SearchResult` so downstream steps can apply stricter checks or require confirmation.

If the vector store throws a technical error, do not catch it and treat it as an empty list to trigger fallback. Distinguish exceptions caused by connectivity, authentication, timeouts, or quotas from a successful search with no matching documents.

## 9. Evaluating and Calibrating the Threshold

To choose a threshold, you need a query set representative of how users actually search. Each question should have one or more pre-identified relevant documents.

An evaluation process:

1. Collect real questions or simulated questions grouped by business domain.
2. Label relevant documents for each question.
3. Run searches across multiple thresholds and `topK` values.
4. Record returned documents, rankings, and no-result cases.
5. Measure relevant document retrieval rate, irrelevant result rate, and latency.
6. Choose a threshold aligned with the business risk level.
7. Re-evaluate when changing the embedding model, chunking, data, or backend.

Metrics you can use:

| Metric | Meaning |
|---|---|
| Precision@k | Proportion of top-k results that are truly relevant |
| Recall@k | Proportion of relevant documents found in top-k |
| Hit Rate@k | Proportion of questions with at least one relevant document in top-k |
| MRR | Evaluates the rank position of the first relevant result |
| nDCG@k | Evaluates ranking quality when multiple relevance levels exist |
| Empty-result rate | Proportion of queries returning no results above threshold |
| Latency | Time to complete the search |

A higher threshold generally increases precision and reduces recall; a lower threshold generally increases recall while precision may drop. This is a trend to measure on real data, not a guarantee for every system.

### 9.1. Choosing Thresholds by Risk Level

For general lookup knowledge bases, you can prioritize finding enough candidates and validate content in a downstream step. For financial, legal, or critical operational procedures, be more cautious with semantically close results from the wrong scope. The right threshold depends on the consequence of putting a wrong document into context.

Do not use a single threshold for all question types if they have different score distributions and risk levels. You can evaluate separately by document type, language, or query group, provided classification does not weaken access controls.

## 10. Monitoring Queries with No Results

Search logs help identify why the system frequently fails to find content:

- Query category or anonymized query identifier.
- Embedding model and version.
- Applied threshold, `topK`, and filter.
- Processing time and backend status.
- Number of candidates returned.
- Termination reason: empty list, technical error, or excluded by policy.
- Whether a fallback pass ran and its outcome.

Do not log full sensitive questions or document contents unless necessary. Use query IDs, hashes, question categories, and aggregate metrics in accordance with retention policies.

Track the empty-result rate over time and by document group. A sudden spike may signal failed ingestion, filter changes, model changes, or a newly raised threshold. An excessively low rate also warrants inspection because the application might be admitting irrelevant results.

## 11. Pitfalls to Avoid

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Treating threshold as correctness probability | Overestimating reliability | Calibrate using a labeled query set |
| Using one threshold across all models and backends | Quality shifts when switching systems | Re-evaluate after every change |
| Repeatedly lowering threshold automatically | Noisy results enter RAG | Cap number of passes and fallback floor |
| Dropping filters when no results appear | May leak out-of-scope data | Keep authorization conditions intact |
| Treating backend errors as empty results | Masks operational incidents | Distinguish exceptions from non-matching searches |
| Always calling the LLM on an empty list | Answers may be ungrounded | Halt RAG or switch to an authorized flow |
| Increasing topK alone to find more content | May add more off-topic results | Calibrate topK and threshold together |
| Not tracking empty queries | Hard to diagnose low quality | Monitor empty-result rate and causes |

## 12. Similarity Search Processing Flow

The processing flow can be organized as follows:

~~~mermaid
flowchart TD
    A["Receive question"] --> B["Validate query"]
    B --> C["Create SearchRequest with topK, threshold, and filter"]
    C --> D["VectorStore similaritySearch"]
    D --> E{"Matching documents found?"}
    E -->|Yes| F["Verify scope and content"]
    F --> G["Pass matching documents to RAG"]
    E -->|No| H{"Fallback policy enabled?"}
    H -->|Yes| I["Try lower threshold or hybrid search"]
    I --> J{"Matching results found?"}
    J -->|Yes| F
    J -->|No| K["Ask for clarification or report missing data"]
    H -->|No| K
    D -->|Technical error| L["Log error and handle incident"]
~~~

At the content verification step, the application must confirm that the document matches the right tenant, version, and business scope. Threshold is only one retrieval condition, not a replacement for this check.

## 13. Principles for Applying with Spring AI

When using `similarityThreshold` and handling no-result cases, apply these principles:

1. Use `similarityThreshold` to exclude candidates below minimum similarity.
2. Understand `topK` as the maximum result count and threshold as a filter condition; calibrate both.
3. Do not interpret similarity scores as correctness probabilities.
4. Verify how each backend computes and applies thresholds.
5. Check for an empty list before invoking the language model.
6. Distinguish queries without matching documents from technical errors.
7. If using fallback, limit retries, keep authorization filters intact, and flag fallback results.
8. Ask for clarification or communicate knowledge-base limits when no matching documents are found.
9. Use keyword or hybrid search when exact codes and names must match.
10. Evaluate thresholds on a labeled query set and monitor the empty-result rate.

In Spring AI, `SearchRequest` helps set thresholds and result limits for `VectorStore`. When the application handles empty lists properly, users receive honest feedback about available knowledge scope and the language model only uses documents that passed an appropriate retrieval step.
