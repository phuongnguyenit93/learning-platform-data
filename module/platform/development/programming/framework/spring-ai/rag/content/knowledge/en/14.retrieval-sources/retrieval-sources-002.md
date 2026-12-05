# VectorStoreDocumentRetriever with Threshold, topK, and Filter

## Role of VectorStoreDocumentRetriever

In Retrieval-Augmented Generation (RAG), an application needs to find document chunks relevant to a question before placing them into a prompt for a language model. Spring AI provides VectorStoreDocumentRetriever to perform this step against a VectorStore and return matching Documents for the retrieval augmentation pipeline.

The retriever accepts a query, asks the vector store to search by embedding, and applies the configured conditions. Three options typically determine the result set:

- **similarity threshold:** the minimum similarity required for a document to be accepted.
- **topK:** the maximum number of documents to retrieve.
- **filter expression:** a filtering condition on metadata, such as tenant, publication status, or document type.

These three options answer three different questions: how close a document must be to the query, at most how many documents to retrieve, and which data scope to search within. Understanding each option and how they combine helps avoid returning too many noisy chunks or missing relevant evidence.

In the **SPRING_AI_RAG** module, the retriever is one component of a pipeline consisting of document ingestion, chunking, embedding, vector storage, retrieval, and context augmentation for the model. Retriever quality affects answers, citations, latency, and token cost; therefore, parameters must be chosen based on evaluation against real data.

## Retrieval Flow

A RAG request typically goes through these steps:

1. The application receives a question and determines the data scope the user is permitted to access.
2. The retriever converts the question into a search request for the VectorStore.
3. The VectorStore searches for vectors close to the query embedding.
4. The filter restricts results by metadata, while the similarity threshold drops results that fail to meet the threshold.
5. topK limits the maximum number of Documents returned.
6. The pipeline uses the Documents and source metadata to build context for the ChatModel.

~~~mermaid
flowchart TD
    A[Question] --> B[VectorStoreDocumentRetriever]
    B --> C[Query embedding]
    C --> D[(VectorStore)]
    F[Metadata filter] --> D
    D --> E[Vector search]
    E --> G[Filter by similarity threshold]
    G --> H[Limit topK]
    H --> I[Document and metadata]
    I --> J[Retrieval augmentation]
    J --> K[Prompt sent to ChatModel]
~~~

The internal execution order among filtering, searching, and thresholding depends on the backend. Logically, the filter limits the scope of valid documents, the threshold sets the acceptable similarity level, and topK caps the number of results. A vector store adapter may push the filter down into the database query or apply it in its own way; verify the capabilities and semantics of the backend in use.

## Configuring VectorStoreDocumentRetriever

You can create the retriever using a builder, providing the vector store, similarity threshold, maximum result count, and metadata filter.

The example below uses Spring AI's Filter.Expression API to find documents belonging to a tenant that have been published:

~~~java
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;

Filter.Expression metadataFilter = new Filter.Expression(
        Filter.ExpressionType.AND,
        new Filter.Expression(
                Filter.ExpressionType.EQ,
                new Filter.Key("tenant_id"),
                new Filter.Value("tenant-a")),
        new Filter.Expression(
                Filter.ExpressionType.EQ,
                new Filter.Key("status"),
                new Filter.Value("PUBLISHED")));

VectorStoreDocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .similarityThreshold(0.72)
                .topK(5)
                .filterExpression(metadataFilter)
                .build();
~~~

The values in the example are for illustration only. Package names and builder APIs may change across Spring AI versions. Check the exact dependency you are using to confirm the filterExpression method, expression types, and filter support of your VectorStore adapter.

The expression above requires both conditions to hold: metadata tenant_id equals tenant-a and status equals PUBLISHED. Multiple conditions can be combined with AND, OR, or negation following the grammar supported by the Filter API and the backend. The data type of Filter.Value must be compatible with the stored metadata type; for example, numbers should be filtered with numeric values rather than arbitrarily converted to strings.

## Understanding similarity threshold

Similarity threshold sets the minimum similarity required to accept a result. In Spring AI's common similarity representation, a higher threshold makes the condition stricter and retains only results with sufficiently high similarity scores. For example, 0.72 is typically understood as accepting only results whose similarity score meets or exceeds the configured threshold.

Do not treat 0.72 as a suitable value for every model or vector store. Similarity scores depend on:

- The embedding model and how it was trained.
- The language of the questions and documents.
- Chunking strategy, text normalization, and preprocessing.
- The distance metric and how the backend converts distance to a similarity score.
- Corpus characteristics and how queries are phrased.

Some backends operate directly on distance, while some adapters normalize scores onto a similarity scale. Therefore, verify the semantics provided by the Spring AI adapter rather than inferring from metric names in the database. Do not copy a threshold from one vector store to another backend without re-measuring the score distribution.

### Threshold Too High vs. Too Low

If the threshold is too high, relevant chunks phrased differently from the question may be dropped. As a result, the retriever returns few documents or an empty list, even when the corpus contains suitable evidence.

If the threshold is too low, the retriever may return many loosely related chunks. These chunks increase noise in the prompt, consume tokens, and make the model more likely to pull in unnecessary information.

Evaluate the query score distribution on a labeled dataset. Take a sample of questions, identify which chunks are truly relevant, and observe the scores of the relevant and irrelevant groups. Choose the threshold based on the trade-off between recall and precision rather than tuning on a few test questions.

## Understanding topK

topK determines the maximum number of Documents the retriever asks to fetch. If topK is set to 5, the retriever retrieves at most five results matching the search criteria. The actual count may be lower due to filters, the threshold, or the data store not having enough results.

topK directly affects the amount of context placed into the prompt:

- **Small topK:** reduces noisy chunks, tokens, and processing time; may miss necessary evidence.
- **Large topK:** increases the chance of finding sufficient evidence, especially for questions requiring synthesis across multiple documents; also increases context size, cost, and risk of content repetition.
- **Excessively large topK:** the model can be distracted by many marginally relevant chunks, even when the top chunks are good.

topK is not the number of chunks the model is guaranteed to read. The retriever may return fewer than the limit; downstream steps may also filter, deduplicate, rerank, or cap context by a token budget.

Start with a small value, such as 4 or 5, then evaluate Recall@K, Precision@K, latency, and context token count. For questions requiring multiple pieces of evidence, you can increase topK or add reranking. For narrow questions, a low topK usually keeps the prompt concise.

## Combining threshold and topK

These two parameters complement each other. Threshold determines whether a result meets the minimum similarity level; topK limits the maximum number of results after querying. The desired outcome can be described as follows:

- Consider only documents within the filter scope.
- Exclude results that fail to meet the threshold according to the adapter's semantics.
- Return at most topK matching results, typically ordered by similarity rank.

For example, topK equal to 5 and threshold equal to 0.72 do not guarantee five Documents will always be returned. If only two documents meet the threshold, the result may contain only two documents. If no documents meet the threshold, an empty result is a valid retrieval outcome.

Do not automatically lower the threshold whenever the list is empty without a policy. An empty result may be caused by an out-of-scope question, an overly narrow filter, an unpopulated index, or an unsuitable threshold. Distinguish these causes using metrics and query inspection.

## Filter Expressions to Restrict Data Scope

A filter expression is a condition on Document metadata. Commonly used fields include:

| Metadata | Example Condition | Purpose |
|---|---|---|
| tenant_id | Equals authenticated tenant | Isolate data across tenants |
| status | Equals PUBLISHED | Exclude draft or retired documents |
| document_type | Equals POLICY or GUIDE | Restrict source types |
| language | Equals vi or en | Select document language |
| department | Belongs to permitted department | Restrict business scope |
| effective_date | Less than or equal to current date | Select effective documents, if the backend supports comparison |

Filters only work when metadata is attached and stored with the correct type during ingestion. If some Documents are missing tenant_id, the filter condition may exclude them or be handled by the backend according to its own rules. Never assume a missing field automatically takes a default value.

### Building Filters from the Security Context

In a multi-tenant application, a tenant filter is a security condition. The tenant value must come from an authenticated principal or security context, not from the question, prompt, or client-submitted metadata.

~~~java
String verifiedTenantId = authenticatedUser.tenantId();

Filter.Expression tenantFilter = new Filter.Expression(
        Filter.ExpressionType.EQ,
        new Filter.Key("tenant_id"),
        new Filter.Value(verifiedTenantId));
~~~

The snippet illustrates constructing a condition from a verified identity. In a real system, verify that the tenant falls within the user's permission scope and use a typed filter API to avoid unsafe string concatenation.

Do not retrieve all documents and then filter by tenant in Java after receiving the Documents. By then, out-of-scope content may already have passed through the application, caches, logs, or prompts. The filter must be applied inside the vector store or at a data layer guaranteeing an equivalent permission boundary before returning content.

### Static Filters and Per-Request Filters

A filter passed to the VectorStoreDocumentRetriever builder is usually configured on the retriever instance. If the retriever is registered as a shared bean with a fixed filter, every request using that instance shares the same filter scope.

This suits a retriever serving a single data store or a fixed scope. In a multi-tenant application, never mutate the filter on a singleton retriever before each request because concurrent requests can overwrite each other's conditions.

If the filter must vary by user, use a retrieval mechanism that receives verified context per request: create a per-request retriever when appropriate, or implement a custom DocumentRetriever that calls VectorStore with a filter constructed from the security context. Never allow clients to pass arbitrary filters to expand access permissions.

## Combining the Retriever with RetrievalAugmentationAdvisor

VectorStoreDocumentRetriever can be used as the DocumentRetriever in Spring AI's RAG pipeline. RetrievalAugmentationAdvisor coordinates retrieval and appends Documents to the prompt for the ChatModel.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

VectorStoreDocumentRetriever documentRetriever =
        VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .similarityThreshold(0.72)
                .topK(5)
                .filterExpression(metadataFilter)
                .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ragAdvisor)
        .build();

String answer = chatClient.prompt()
        .user("How is the process for revoking an exposed API key described?")
        .call()
        .content();
~~~

In the example, the retriever selects Documents based on vector similarity and the metadata filter. The advisor places the retrieved chunks into context before the ChatModel generates an answer. If citations are required, the application must preserve source metadata such as title, source URI, document version, and page or section location throughout the pipeline.

The example above illustrates a filter configured when creating the retriever. For requests requiring a per-request tenant filter, ensure the retriever receives the current request's proper filter following the dynamic design described earlier; do not reuse a fixed filter for all users if permission scopes differ.

## Selecting Parameters Based on Real Data

Tune threshold and topK through a controlled process:

1. Prepare a set of questions representative of the languages, domains, and document types in the corpus.
2. Label the relevant Documents or chunks for each question.
3. Keep the embedding model, chunking, filter, and vector store fixed during a trial run.
4. Test several pairs of threshold and topK on the same query set.
5. Measure Recall@K, Precision@K, MRR, and the rate of queries returning no results.
6. Measure retrieval latency, context token count, and model cost in the answering step.
7. Select a configuration that balances quality, latency, and budget; re-test on held-out data not used for tuning.

The table below illustrates how to interpret the results:

| Observation | Possible Cause | Investigation Direction |
|---|---|---|
| Low recall, few results | Threshold too high, topK too low, unsuitable embedding or chunking | Inspect scores of relevant chunks and test other configurations |
| Low precision, many noisy chunks | Threshold too low, missing filter, or corpus contains many duplicates | Inspect metadata and relevance of topK results |
| No results for a specific tenant | Wrong filter, missing metadata, or tenant has no documents yet | Check ingested metadata and the sent filter |
| Accurate results but context too long | High topK or oversized chunks | Reduce chunk count, cap tokens, or rerank |
| High latency | Broad queries, slow index/backend, or too many results | Track per-step timing and optimize index/filter |
| Citations missing location | Source metadata not preserved | Check ingestion and chunking process |

Do not change threshold, topK, chunk size, and embedding model simultaneously if you want to know which factor made the difference. Test one parameter group at a time, version configurations, and compare on the same dataset.

## Monitoring Retrieval Results in Operations

Record metrics on every retrieval:

- Number of Documents returned and chunk count after post-processing.
- Similarity score or distance score if provided and observable by the adapter.
- Rate of queries returning no results.
- Query embedding duration and vector search duration.
- Filter profile or retrieval scope type, avoiding logging sensitive values.
- Final context size and number of tokens sent to ChatModel.
- Rate of answers with valid citations and groundedness evaluation results.

Do not write API keys, sensitive document contents, or filters containing personally identifiable information into default logs. For metrics, avoid using tenant ID, individual questions, or source URIs as high-cardinality labels. You can record filter type, backend, logical index, and result status to aid diagnostics.

Distinguish an empty list after a successful query from a vector store exception or timeout. An empty list indicates no Documents matched the current criteria; a connection error indicates the query did not complete. Do not turn infrastructure failures into a "no documents found" message.

## Common Mistakes

**Setting the threshold too high by intuition.** Documents phrased differently from the question get dropped. Evaluate the similarity distribution and Recall@K before choosing a threshold.

**Setting a large topK to compensate for poor retrieval.** Many noisy chunks lengthen the prompt and increase cost. Check embedding, chunking, filtering, and reranking before increasing the count.

**Using filters that mismatch metadata types.** Numeric, date, or boolean values may be compared as strings. Standardize the schema and verify backend filter capabilities.

**Trusting client-supplied filters.** Users could modify tenant or status to access unauthorized data. Build filters from the authenticated security context.

**Mutating the filter on a singleton retriever per request.** Concurrent requests can use the wrong filter. Use request context or separate immutable retrievers.

**Assuming every vector store supports the same expressions.** Backends can differ in operators, metadata types, null handling, and filter pushdown to the index. Check the specific adapter.

**Assuming threshold and topK guarantee answer quality.** Those two parameters only control the result set. Quality also depends on the corpus, embeddings, chunking, prompt, and the ChatModel's synthesis capability.

## Key Takeaways

VectorStoreDocumentRetriever uses a vector store to find Documents and can be configured with a similarity threshold, topK, and a filter expression. Threshold sets the minimum similarity, topK caps the maximum number of results, and the filter restricts the metadata scope searched. Verify adapter semantics, select parameters using a labeled question set, and monitor recall, precision, latency, and context tokens. For multi-tenant data, build filters from the security context and apply them before Documents enter the prompt; never mutate shared retriever state per request.
