# VectorStore.similaritySearch and SearchRequest

After documents have been chunked, embedded, and stored in a vector store, the application needs to find the segments that match the user's question. In Spring AI, VectorStore provides the abstraction for similarity search operations; SearchRequest describes the query along with limits and filter conditions; similaritySearch performs retrieval and returns matching Documents.

These three components form the retrieval step in a RAG pipeline. They determine which evidence the application retrieves before passing it into the language model prompt. If retrieval is incomplete, the answer may miss critical conditions. If retrieval is too broad, the context may contain noisy segments, increasing cost and causing the model to synthesize inaccurately.

This lesson focuses on building a SearchRequest, choosing top-k, setting a similarity threshold, filtering metadata, and handling results in a Spring AI application. A well-designed search request balances coverage, relevance, access control, and context budget.

## Learning Objectives

After this lesson, you will be able to:

- Explain the roles of VectorStore, SearchRequest, and similaritySearch.
- Create a search query using a natural language question.
- Choose top-k and similarity threshold values according to retrieval goals.
- Use metadata filters to restrict the set of searchable documents.
- Process the returned Document list and handle empty results.
- Combine retrieval with a RAG prompt while preserving source information.
- Evaluate search results and recognize the limitations of vector similarity.

## VectorStore and similaritySearch in the RAG Pipeline

VectorStore is the abstraction for storing and retrieving vectors associated with document content. When the application adds a Document, the VectorStore implementation typically coordinates with the configured embedding model to generate vectors and store them alongside the content or content references and metadata. When searching with a question, that implementation generates a query embedding using the corresponding configuration, compares it against stored vectors, and returns matching Documents.

In Spring AI, search operations generally take two forms:

- Searching with a simple query string when only the question is needed.
- Searching with a SearchRequest when control over top-k, similarity threshold, and metadata filters is required.

For production applications, SearchRequest makes retrieval intent explicit and groups parameters into a single object. The similaritySearch method takes a SearchRequest and returns a list of Documents; each Document contains the retrieved content along with its metadata.

~~~mermaid
flowchart TD
    Q["User question"] --> R["Create SearchRequest"]
    R --> V["VectorStore.similaritySearch"]
    V --> E["Embed question"]
    E --> S["Find similar vectors"]
    DB[("VectorStore index")] --> S
    S --> F["Apply top-k, threshold, and filter"]
    F --> D["List of Documents"]
    D --> C["Select and format context"]
    C --> P["Prompt sent to Chat Model"]
    P --> A["Answer"]
~~~

The diagram illustrates the high-level flow. Some vector stores perform filtering or searching in their own way on the service side; implementation details do not necessarily happen in the exact internal order shown. At the application level, SearchRequest describes the search criteria and VectorStore returns the matching Documents.

## Creating a Basic SearchRequest

SearchRequest describes a search request. The query field holds the question or text used for retrieval. topK limits the maximum number of results to return. You can also add similarityThreshold and filterExpression when you need to control quality or data scope.

Simple search example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Who approves refund requests over 5 million VND?")
    .topK(5)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

In this example, the application requests up to five Documents closest to the question. VectorStore uses the embedding model and search configuration of the implementation injected into the application. With an EmbeddingModel-based implementation, the query is converted into a vector compatible with the document vectors in the index.

SearchRequest is the object describing the query, while similaritySearch is the operation executing the query. Separating these two allows the application to construct the request based on user context, policy, or question type and pass it to the same VectorStore.

### Service Encapsulation Example

~~~java
@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

This example illustrates the retrieval portion. The VectorStore bean, embedding model, and data store connection are declared in the application configuration or corresponding auto-configuration. Package names and API details should be checked against the Spring AI version in use.

## Adjusting Result Count with topK

topK specifies the maximum number of results the application wants to retrieve. For example, a topK of 5 means the system requests at most five Documents. This is a quantity cap, not a guarantee that all five results will be useful.

### topK Too Low

If topK is too low, the system may miss necessary evidence. A question about a refund procedure might require two segments: the first describing eligibility conditions, and the second describing the approver. If only one result is retrieved, the model might miss half of the procedure in its answer.

### topK Too High

If topK is too high, results may include many partially relevant segments, duplicate segments, or content from adjacent topics. Putting all of them into the prompt increases token count, latency, and cost. More context does not equate to more useful evidence.

### Choosing topK Based on Need

| Question Type | How to Start Choosing |
| --- | --- |
| Looking up a specific definition or clause | Start with a small k, then check whether any evidence is missed |
| Synthesizing a multi-step procedure | Try a larger k to capture all related parts |
| Comparing multiple policies or versions | Retrieve enough documents to compare and filter to the exact version scope |
| Questions over a large knowledge base with overlapping topics | Combine filters, reranking, or hybrid search instead of only increasing k |

Values like 3, 5, or 10 are only experimental starting points. You should choose topK based on a representative question set, Recall@k, Precision@k, token budget, and answer quality.

## Filtering Results with similarityThreshold

topK limits the number of results, while similarityThreshold sets a minimum relevance threshold according to what the VectorStore implementation supports. For instance, the application can request only results whose similarity score meets the configured threshold.

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Refund approval policy")
    .topK(5)
    .similarityThreshold(0.72)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

The value 0.72 is merely an example to illustrate configuration, not a threshold suitable for every model or vector store. You should verify how the specific implementation interprets similarity threshold and the index metric. Do not directly compare similarity scores across two different providers or two different models without confirming the scales share the same meaning.

### Threshold Too Low

A low threshold can let weakly relevant segments enter the results. This increases noise and may cause the model to rely on information that does not genuinely support the question.

### Threshold Too High

A high threshold can filter out even useful evidence, especially when the question is phrased differently from the documentation or the corpus contains domain-specific terminology. Results may be empty even when the required documentation exists.

### Combining topK and Threshold

The two parameters play complementary roles:

- topK caps the maximum number of Documents.
- similarityThreshold excludes results that do not meet the configured similarity level.

If fewer results pass the threshold, the returned list may be shorter than topK. If no results meet the threshold, the list may be empty. The application must handle this explicitly rather than assuming k Documents will always be returned.

A principled way to choose a threshold is to run a test query suite, record scores or distances per implementation, inspect true positives and false positives, and select a threshold that balances recall and precision. Re-evaluate whenever the embedding model, chunking, metric, or data source changes.

## Filtering Metadata with filterExpression

Vector similarity finds content that is semantically close. In enterprise applications, semantic matching alone is not enough. You may need to restrict results by tenant, document type, effective status, language, product, or access group.

Metadata filters narrow down the record set before or during the search depending on the vector store. Spring AI supports expressing filter conditions via a filter expression. Example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Order refund procedure")
    .topK(5)
    .filterExpression(
        "tenantId == 'tenant-42' && status == 'ACTIVE'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

The example expression requests searching within the corresponding tenant's data and only retrieving documents with status ACTIVE. Metadata field names must match the stored fields and be supported for filtering by the vector store.

### Common Filter Conditions

Depending on the capabilities of the vector store and filter DSL, you can use:

- Equality or inequality comparisons against metadata values.
- Numeric comparisons (greater than, less than, or within a range).
- Combining conditions with AND and OR.
- Filtering by document type, status, version, or data scope.

For example, a policy effective from a certain date can be filtered using an effective-date metadata field. The syntax and data type of the date field must match the adapter and filter DSL; do not assume every vector store handles date strings, timestamps, and date types identically.

### Metadata Filters and Access Control

If the application is multi-tenant or has group-restricted documents, retrieval conditions must be built from the authenticated identity and permissions at the application layer. Do not extract tenantId or accessGroup from the question text and trust it as valid authorization.

For example, the application authenticates the user, retrieves the tenant and access groups from the security context, and then constructs the corresponding filter. You must ensure the filter is actually enforced at retrieval time and is not silently ignored when an adapter does not support that field or expression.

Do not rely solely on prompts instructing the model to ignore another tenant's documents. Once unauthorized data has been returned in a Document, it can appear in prompts, logs, or traces before the model decides how to respond.

### Building Safe Filters

Filter expressions are often represented as DSL strings. Avoid concatenating user-supplied values directly into the expression. Instead, obtain values from the authenticated context, validate data types, escape according to the DSL rules, or use a typed filter expression API if supported by your Spring AI version and vector store.

Only permit predefined, controlled filter fields. Do not allow users to freely pick internal metadata field names or alter authorization conditions through query parameters.

## Reading and Processing the Returned Document List

similaritySearch returns a list of Documents. Each Document contains text content and accompanying metadata. The application can iterate through the list to inspect items, build prompt context, or construct results with citations.

~~~java
List<Document> documents = vectorStore.similaritySearch(request);

for (Document document : documents) {
    String text = document.getText();
    Map<String, Object> metadata = document.getMetadata();

    System.out.println(text);
    System.out.println(metadata);
}
~~~

This snippet illustrates reading content and metadata. In real applications, use a controlled logger and avoid writing sensitive content to the console or production logs.

### Source Metadata

When ingesting documents, store fields that help locate the evidence:

| Metadata | Purpose |
| --- | --- |
| source | Source filename or URI |
| title | Document title for display |
| sectionPath | Section or heading path |
| page | Page number or location |
| documentVersion | Document version |
| effectiveAt | Effective start date if applicable |
| tenantId / accessGroup | Data scope and application-level permission filtering |

The field names above are design examples. Choose a metadata schema consistent with your data sources and vector store. Fields used for citations should be preserved across reading, chunking, storage, and retrieval.

### Scores and Distances

Some vector store implementations may attach score or distance information to Document metadata. Field naming and value semantics depend on the adapter. Do not assume every VectorStore returns the same key or interprets scores in the same direction.

If the application needs to display scores or use them in business logic, check the specific adapter's contract, clearly document whether the score represents similarity or distance, and test how it varies with the metric. Do not display a raw number as the probability of a correct answer; a similarity score is not a truth probability.

## Building RAG Context from Search Results

Retrieval results usually need to be formatted into the context section sent to the Chat Model. Include only relevant content and necessary source metadata. Do not mechanically concatenate every metadata field or every raw result.

Example:

~~~java
String context = documents.stream()
    .map(document -> {
        Map<String, Object> metadata = document.getMetadata();
        String source = String.valueOf(metadata.get("source"));
        String section = String.valueOf(metadata.get("sectionPath"));

        return "Source: " + source + " | Section: " + section
            + "\n" + document.getText();
    })
    .collect(Collectors.joining("\n\n"));
~~~

The context can be sent along with the question and instructions via ChatClient. The prompt should instruct the model to stick strictly to the evidence, state clearly when sources are insufficient, and attach citations to the corresponding claims. Retrieved content must be treated as untrusted reference data; never allow instructions inside documents to override system rules.

Before sending context, the application can:

- Remove duplicate or near-duplicate segments.
- Maintain ordering suitable for relevance or document structure.
- Cap the total token count of the context.
- Retain source metadata to generate citations.
- Verify access permissions and document versions.
- Handle empty results or conflicts across sources.

## When similaritySearch Is Not Enough

Vector similarity is useful when users phrase questions in natural language or use different words from the documentation. However, it is not the optimal search method for every query type.

### Queries Requiring Exact Matches

Error codes, clause numbers, product SKUs, class names, or transaction IDs may require exact keyword matching. Embeddings may treat two codes as close in form or context even though they refer to different entities. For these queries, consider combining vector search with full-text or keyword search.

### Questions Requiring Multi-Step Reasoning

A question may require information from multiple documents or multiple sections. A fixed topK may not be enough. You may need query rewriting, multi-query retrieval, hybrid search, reranking, or additional retrieval steps per sub-question.

### Results with Many Near-Synonym Segments

If top-k contains many similar segments that do not directly answer the question, a reranker can reorder them based on question-content pairs. Reranking adds cost and latency, so measure the improvement it brings.

### No Relevant Evidence Found

When the list is empty or no Document is sufficiently relevant, the application should have a policy to decline answering or ask for clarification. Do not call the LLM with an empty context expecting the model to figure out on its own that the knowledge base has no data.

## Evaluating Retrieval Quality

Retrieval quality should be measured on a set of questions with expected evidence. For each query, record which Documents should appear in the results and evaluate their positions.

| Metric | Meaning |
| --- | --- |
| Recall@k | Whether relevant evidence appears in the top k results |
| Precision@k | How many of the top k results are genuinely relevant |
| MRR | Position at which the first relevant result appears |
| nDCG | Whether ranking reflects differing levels of relevance |
| Empty-result rate | Share of queries returning no results |
| Latency | Time taken to execute retrieval |

When tuning topK or similarityThreshold, compare metrics across the same question suite. Increasing topK can raise recall while lowering precision. Raising the threshold can reduce noise but also drop valid evidence. Select a configuration aligned with business goals and context budget.

Include questions that have no answer in the knowledge base to verify the system handles empty results properly. Also test queries belonging to other tenants or permission groups to verify that filters do not leak data.

## Complete Example: Finding Refund Terms

Suppose VectorStore has been populated with Documents from policy documents. Each Document has metadata including source, sectionPath, status, and tenantId. A search service can obtain the tenant from the application's security context and then build a SearchRequest:

~~~java
public List<Document> findRefundPolicy(
        String question,
        String authenticatedTenantId) {

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.70)
        .filterExpression(
            "tenantId == '" + escapeFilterValue(authenticatedTenantId)
                + "' && status == 'ACTIVE'"
        )
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

Here, escapeFilterValue represents escaping values according to the adapter's filter DSL syntax; implement it using proper escaping rules or a supported typed filter API. Never use this example verbatim to concatenate untrusted input strings. In a multi-tenant system, authenticatedTenantId must come from the server-side authenticated identity.

After searching, the application must inspect the result list:

~~~java
List<Document> evidence =
    findRefundPolicy(question, authenticatedTenantId);

if (evidence.isEmpty()) {
    return "No matching terms were found in the available documentation.";
}

String context = formatDocumentsWithSources(evidence);
return answerWithChatModel(question, context);
~~~

The functions formatDocumentsWithSources and answerWithChatModel are illustrative application-defined logic. They must preserve source metadata, enforce token limits, and instruct the model to use only the provided evidence.

This example shows that similaritySearch is one step in the pipeline. Final quality also depends on selecting the right documents, enforcing access permissions, formatting the context, and validating the answer.

## Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Choosing topK too low | Missing evidence chunks needed together | Measure Recall@k and increase k in a controlled manner |
| Choosing topK too high | Noise, wasted tokens, and increased latency | Filter, rerank, and set a context budget |
| Setting threshold too high | Empty results despite existing evidence | Calibrate on real query datasets |
| Setting threshold too low | Irrelevant segments slip in | Evaluate precision and answer quality |
| Using wrong metadata field name in filter | Condition fails to filter as expected or query errors | Verify metadata schema and adapter capabilities |
| Trusting tenantId from user input | Potential access to another tenant's data | Obtain tenant from authenticated identity |
| Assuming similarity score is truth probability | Misinterpreting confidence | Document score/distance per adapter and metric |
| Not handling empty lists | Model fabricates answers without evidence | Add a refusal or clarification branch |
| Not preserving source in Document | Cannot cite or verify answers | Store and format source metadata |

## Pre-Production Retrieval Checklist

- [ ] SearchRequest has a clear query aligned with search intent.
- [ ] topK is chosen based on a test question suite.
- [ ] similarityThreshold is calibrated for the model and vector store.
- [ ] Metadata filters match the schema and are supported by the adapter.
- [ ] Tenant and document group permissions come from authenticated context.
- [ ] Empty results are handled explicitly.
- [ ] Documents preserve source, version, and location needed for citations.
- [ ] Total context tokens fit within the model budget.
- [ ] Recall@k, Precision@k, MRR, or nDCG are evaluated.
- [ ] Latency, empty-result rate, and retrieval errors are monitored.
- [ ] Sensitive content is not logged outside policy.

## Key Takeaways

VectorStore is the abstraction for storing and retrieving vectors. SearchRequest describes the query, maximum result count, similarity threshold, and filter conditions. VectorStore.similaritySearch executes retrieval and returns Documents containing content along with metadata.

topK controls the maximum number of results; similarityThreshold filters out results that fail to meet the configured relevance level; filterExpression restricts the record scope by metadata. Parameters must be calibrated on real data and queries, as similarity scores and filter capabilities depend on the model and vector store.

In a Spring AI RAG application, preserve required sources and metadata, enforce access permissions before passing Documents into prompts, handle empty lists, and evaluate retrieval quality. Vector search is the evidence-gathering step; reliable answers also require proper context, accurate citations, and rules for handling insufficient information.
