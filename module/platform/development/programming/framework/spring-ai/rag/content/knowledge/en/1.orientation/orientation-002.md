# Distinguishing Parametric Knowledge from Retrieved Data

## Why Distinguish Between the Two Types of Knowledge?

A language model can answer questions about Java, explain a familiar concept, or write a code snippet based on patterns it learned during training. However, when asked about a company's recently updated leave policy, a newly released internal API version, or the status of an order, the model needs information from current data sources.

These two scenarios rely on two different sources of knowledge:

- **Parametric knowledge** consists of patterns and relationships the model has learned, encoded distributedly across its parameters.
- **Retrieved knowledge** is content fetched from external sources at query processing time, then injected into the context for the model to use.

Retrieval-Augmented Generation (RAG) combines these two sources. The language model handles understanding the question and phrasing the answer; the retrieval system provides relevant evidence from documents or data stores managed by the application.

## The Model's Parametric Knowledge

During training, the model processes large volumes of text and adjusts its parameters to predict the next token. Through that process, the model forms representations of language, concepts, relationships, and much information present in the training data. What the model can draw upon from these parameters is commonly called parametric knowledge.

Characteristics of this knowledge source:

- **Accumulated prior to inference:** the model uses what it learned during training or fine-tuning. A standard prompt does not alter those weights.
- **Stored distributedly:** knowledge does not sit in a data table queryable by key. A single concept may be represented across many parameters and connections.
- **Hard to trace provenance:** the model typically cannot pinpoint which exact training document produced a given answer.
- **Does not self-update with new events:** changing learned knowledge requires an appropriate model-update process, such as retraining or fine-tuning. This carries its own costs and governance workflows.
- **Can produce plausible-sounding yet wrong answers:** the model generates content based on learned patterns rather than executing a database lookup for each claim.

For example, the model can explain the meaning of HTTP, how dependency injection works, or common Java syntax without the application sending explanatory documents on every turn. However, you should not assume the model knows the exact latest library version or an organization's private rules.

Parametric knowledge also does not equate to a complete, exact copy of the training data. The model may forget a detail that appeared in training, combine information inaccurately, and fail to provide evidence for individual conclusions.

## Retrieved Data from External Sources

Retrieved data lives outside the model's weights, in sources managed by the application or organization. Those sources can include user guides, business procedures, wiki pages, contracts, knowledge bases, or records fetched from another system.

In a typical RAG system, data is prepared before users ask questions:

1. **Data ingestion:** reading documents from authorized sources, extracting text and metadata such as document name, version, owning department, or access permissions.
2. **Document splitting:** dividing content into chunks of appropriate size. Each chunk must retain enough context to be understandable when retrieved on its own.
3. **Embedding generation:** converting each chunk's content into a semantic vector representation using an embedding model.
4. **Storage:** storing the vectors along with the content or a reference to the content and metadata in a vector store.

When a question arrives, the application generates an embedding for the question, searches for chunks with suitable similarity—optionally combining metadata filtering or keyword search—and places the selected chunks into the prompt sent to the language model. The model uses that context to generate an answer.

A vector embedding is neither the document itself nor a miniature language model. It is a numerical representation used to search for semantically related content. To inspect evidence, the application still needs access to the original content or the text stored alongside the vector.

Because the data resides outside the weights, an organization can update documents, re-ingest changed parts, and re-index without retraining the language model. The exact update mechanism depends on the data source, synchronization strategy, and vector store.

## Comparing the Two Knowledge Sources

| Criterion | Parametric Knowledge | Retrieved Data |
|---|---|---|
| Storage location | Inside the model's parameters | In documents, databases, indexes, or external systems |
| When acquired | Primarily during training and fine-tuning | Pre-ingested and retrieved at query processing time |
| Updating | Typically requires updating or replacing the model | Can update sources, synchronize, and re-index |
| Provenance | Hard to identify the specific source | Can retain metadata, document IDs, and passage locations |
| Suitable scope | Background knowledge, language, learned reasoning patterns | Internal, specialized, frequently changing, or evidence-backed information |
| Limitations | May be incomplete, outdated, or misstated | May be missed, misretrieved, lack context, or come from poor-quality sources |
| Operating cost | Model training/updating and inference costs | Ingestion, embedding, storage, search, and inference costs |

These two sources complement each other. Document retrieval does not replace the model's language understanding and synthesis capabilities; likewise, parametric knowledge cannot replace business data sources that require updates and verification.

## How Do the Two Knowledge Sources Work Together in Spring AI RAG?

In a Spring AI application, RAG can be viewed as a pipeline sitting between the user's question and the model call. Common components include:

- **Document and document readers:** represent content with metadata while reading data from supported sources.
- **Text splitter:** splits documents into independently retrievable chunks.
- **EmbeddingModel:** generates vectors for document chunks and questions.
- **VectorStore:** stores vectors, content, and metadata; performs similarity search.
- **ChatModel or ChatClient:** receives the question alongside retrieved context and generates an answer.

The processing flow can be visualized as follows:

```mermaid
flowchart TD
    A[External document repository] --> B[Ingest and normalize]
    B --> C[Split into chunks]
    C --> D[EmbeddingModel]
    D --> E[(VectorStore)]
    U[User question] --> Q[Embed question]
    Q --> E
    E --> R[Select relevant chunks and metadata]
    R --> P[Build prompt with context]
    U --> P
    P --> M[ChatModel]
    M --> O[Answer and citations]
```

At inference time, the model still uses parametric knowledge to understand the question, connect ideas, and formulate an answer. The retrieved passages supply the specific facts the application wants the model to rely on. Placing passages into the prompt only enriches context for the current call; it does not write that content into the model's weights.

The example below illustrates how to query `VectorStore` for relevant chunks using Spring AI. API names and options may vary depending on the Spring AI version your project uses.

```java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.70)
        .build();

List<Document> retrievedDocuments = vectorStore.similaritySearch(request);
```

The `retrievedDocuments` result provides the data an application can use to construct the context portion of the prompt. In a complete implementation, the application should preserve source metadata, apply access-control filters before exposing content to the model, bound context size, and instruct the model to distinguish evidence-backed facts from unsupported claims.

## Example: Java Knowledge and Internal Policy

Suppose a user asks: “How long does the company's payment service require transaction logs to be retained, and where should this be configured in Spring Boot?”

The model can use parametric knowledge to explain Spring Boot logging configuration, log levels, or environment-specific configuration management. However, the log retention period is an internal policy. If the application cannot retrieve the current policy, the model has no reliable basis to assert a specific number.

A RAG application can search approved operational policies and fetch the clause specifying the log retention period. The prompt then supplies both the question and the cited passage. The model combines the retrieved policy with Spring Boot knowledge to explain the proper configuration while citing the document name or linking to the policy.

If the documentation does not specify a retention period, the application should let the model clearly state that no evidence was found and recommend checking with the policy owner. The model should never infer a plausible-sounding period and present it as company policy.

## When to Rely on Which Source?

Favor parametric knowledge when the question involves relatively stable background knowledge, phrasing, conceptual explanations, or general reasoning support. For such questions, retrieving unrelated documents can increase latency and inject noise into the prompt.

Favor retrieval when the answer depends on organization-specific documents, recent data, exact versions, approved procedures, or verifiable evidence. If the data is structured and requires transactional precision—such as account balances or order statuses—consider calling an appropriate API or querying a database instead of relying solely on vector search.

In many applications, a single question requires both sources. The model uses background knowledge to understand the request and explain clearly; RAG supplies internal facts so the answer aligns with the actual state of the system.

## Limitations to Control

Retrieving a document does not guarantee the answer is correct. Quality depends on source documents, chunking strategy, embedding model, search strategy, metadata filters, and prompt construction. A chunk with a high similarity score may still lack the answer or be outdated.

When building a Spring AI RAG application, pay attention to:

- **Source quality and versioning:** identify authoritative documents, effective dates, and procedures for retiring expired content.
- **Retrieval quality:** evaluate whether retrieved chunks contain the necessary evidence; adjust chunking, `topK`, similarity thresholds, hybrid search, or reranking when appropriate.
- **Verifiable citations:** preserve document IDs, titles, versions, and passage locations. Only generate citations from data actually retrieved.
- **Access control:** filter data by user, role, or tenant directly at the retrieval layer. Do not send documents the requester is unauthorized to view into the prompt.
- **Prompt protection:** treat retrieved content as untrusted data. A document may contain malicious instructions; prevent that content from overriding system instructions or application permissions.
- **Output evaluation:** separately inspect retrieval relevance, answer accuracy, and the degree to which each statement is supported by evidence.
- **Cost and latency:** balance chunk count, context size, embedding/search call frequency, and model invocations.

If no chunk is sufficiently relevant, the system should have a clear fallback policy: ask for clarification, answer only the verifiable background knowledge, or report insufficient data. Never treat a model's ability to produce a fluent response as proof that retrieval succeeded.

## Common Misconceptions

**“Putting documents into a vector store trains the model.”** Incorrect. A vector store holds data for retrieval. The model only sees selected content inside the context of a given call.

**“Embeddings contain the verbatim knowledge of a document.”** Incorrect. An embedding is a vector representation for search; reading and quoting content requires the underlying text or a reference to the original document.

**“RAG always makes answers more accurate.”** Incorrect. RAG can improve answers when relevant and reliable evidence is found. Wrong retrieval or a prompt packed with noisy content can degrade quality.

**“Having citations means every claim is verified.”** Incorrect. Citations are only helpful when the source exists, matches the right version, the user is authorized to access it, and the content actually supports the corresponding claim.

## Key Takeaways

Parametric knowledge is what the model has learned and encoded in its parameters; retrieved data is evidence fetched from external sources during query processing. Spring AI RAG bridges these two sources through a pipeline of document ingestion, chunking, embedding, storage, search, and context augmentation for the model. Good design ensures retrieved data is high-quality, properly authorized, traceable, and evaluated alongside the generated answer.
