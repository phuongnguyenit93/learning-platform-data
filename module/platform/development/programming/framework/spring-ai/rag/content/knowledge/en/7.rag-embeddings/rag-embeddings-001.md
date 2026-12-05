# The Role of Document Embeddings and Question Embeddings

In Retrieval-Augmented Generation (RAG), the system needs to convert document content and user questions into vectors so that it can find passages with related meanings. These two transformations are commonly referred to as **document embeddings** and **question embeddings**. They occur at different times and serve different purposes, but they must produce vectors that can be compared within the same representation space.

With the **SPRING_AI_RAG** module, understanding both sides of embeddings helps design proper ingestion and retrieval pipelines. If document vectors and question vectors are incompatible, similarity search will return poor results even if the vector store operates normally. If embeddings are generated properly but the content or preprocessing approach is unsuitable, the retriever can still miss essential evidence.

## 1. What Is an Embedding in RAG Search?

An embedding is a representation of a text passage as a multi-dimensional numeric vector. An embedding model learns to map text into a space such that contents with semantic relationships aligned with its training objective lie close together according to a given metric.

For example, the following two sentences use different wording:

- “How to submit a leave request.”
- “What procedure do employees need to follow to apply for time off?”

A suitable embedding model can represent both sentences as vectors close to each other because they refer to the same information need. Vector search can therefore find relevant documents even when the question does not repeat the exact words in the document.

A vector is only a representation for computation. It is not a summary, a translation, or a textual replacement for the document. When generating an answer, the language model typically needs the original content of the retrieved passages as evidence.

~~~text
Text
   |
   v
Embedding model
   |
   v
Multi-dimensional vector
   |
   v
Compare with other vectors in the same space
   |
   v
Rank potentially relevant content
~~~

In RAG, there are two main types of text that need to be converted into vectors:

- Document or chunk content indexed in advance to serve many subsequent queries.
- Questions or queries converted into vectors when users need to look up information.

## 2. Document Embeddings: Preparing Knowledge for Search

A **document embedding** is a vector generated from the content of a source document or, more commonly in RAG, from each chunk after the document has been read, normalized, and split.

Document embeddings are typically created during the ingestion flow:

1. Read data from PDFs, DOCX files, web pages, databases, or internal sources.
2. Normalize the text, remove content without retrieval value, and preserve source information.
3. Split the document into meaningful chunks.
4. Pass each chunk's content into the embedding model.
5. Store the vector along with the chunk content and metadata in the vector store.

For example, a leave policy guide document is split into three chunks:

| Chunk | Content | Retrieval Purpose |
|---|---|---|
| C1 | Eligibility criteria and covered employees | Find applicability conditions |
| C2 | How to submit a request and the approver | Find the procedure |
| C3 | Rules for unused leave days | Find how remaining days are handled |

Each chunk is embedded separately. When a user asks about the submission procedure, C2's vector has a better chance of ranking higher than C1 and C3. If the entire document were embedded into a single vector, the system would only have one large search unit, making it difficult to pinpoint which section contains the answer.

### What Content Should Be Included in a Document Embedding?

The content used to generate a vector should retain the words and relationships that help the model recognize the topic. Several elements are often useful:

- Section headings or heading paths, if the body text does not clearly convey the topic on its own.
- Definitions and domain terminology.
- The content of the paragraph, clause, or data row.
- Units of measurement, column names, or context needed to understand values.
- Brief descriptive information that helps distinguish passages with similar content.

Not all metadata should be concatenated into the embedded text. Fields such as tenant ID, permission groups, document ID, or update timestamps are usually stored as metadata for filtering and management. If they are arbitrarily appended to the text, the vector may be distorted by identifier strings that carry no semantic meaning. This decision depends on the model and query design; security attributes must still be stored separately and enforced through access policies.

### Storing Vectors Together with Content and Source

An indexed record typically needs to retain at least:

- The embedding vector.
- The original chunk content or a reference to retrieve the content.
- The chunk ID and source document ID.
- Metadata such as page, section, version, document type, and access scope.
- Embedding model or pipeline version information, if re-indexing needs to be managed.

At retrieval time, the vector helps find candidates; the content and metadata help build context, cite sources, enforce permissions, and verify versions. Storing only the vector without a way to recover the original content will not be sufficient to produce a grounded answer.

## 3. Question Embeddings: Turning Search Intent into a Vector

A **question embedding** is a vector generated from a user's question or query at search time. It represents the information need to be matched against the indexed document vectors.

For example, a user asks:

~~~text
Who do I need to submit my leave request to?
~~~

The system passes the question through an embedding model compatible with the one used when indexing the documents. The question vector is then used to find the nearest chunk vectors in the vector store.

The query flow can be described as follows:

~~~text
User question
        |
        v
Normalize query if needed
        |
        v
Query embedding model
        |
        v
Question vector
        |
        v
Vector search in the vector store
        |
        v
Relevant chunks with content and metadata
~~~

Question embeddings are typically generated on demand, rather than precomputed like document embeddings. A new question can generate a new vector; if a user asks the same content again and the system has an appropriate cache, the application can reuse the vector within cache policy and retention limits.

A question does not have to match the form of the document. Users may ask in natural language, use abbreviations, or phrase queries within a conversational context. The embedding model helps map those expressions into the search space. However, embeddings do not guarantee accurate understanding of every query. Contract codes, invoice numbers, proper names, product codes, or exact logical conditions may require combining keyword search and metadata filters.

### Preparing the Question Before Embedding

An application may normalize the query to strip extra formatting, resolve pronouns based on conversation history, or supplement well-defined terminology. However, transformations that alter the user's intent must be avoided.

For example:

- Original question: “What about the department head's limit?”
- Clarified query from history: “What is the expense approval limit for a department head?”

The clarified query can be easier to search if the preceding conversation clearly established the topic as expense approval. Without grounding from the conversation, the system should not invent business context that the user has not provided.

When auditing or citation is needed, both the original question and the normalized query should be kept to explain how the system produced its results.

## 4. Why Must Document and Question Embeddings Be Compatible?

Vector search compares vectors using metrics such as cosine similarity, dot product, or Euclidean distance. The comparison is only meaningful when the vectors are represented in a compatible space.

If document embeddings are created by model A while question embeddings are created by an incompatible model B, the two vectors may have different dimensions or different coordinate meanings. Even if the vector store can store and accept the data, proximity results will no longer be reliable.

The following factors must be ensured:

1. The model or model pair is designed to generate vectors in the same search space.
2. Vector dimensions are compatible with the collection or index configuration.
3. Text preprocessing is aligned between indexing and querying.
4. Vector normalization and similarity metrics match the model.
5. Model versions and embedding configurations are managed consistently.

### Symmetric Models and Asymmetric Models

Some models use the same encoding method for both documents and questions. Other models are trained for asymmetric retrieval: the document side and the query side may use different instructions, prefixes, or endpoints while still generating vectors in a space designed for comparison.

For example, a model may require:

~~~text
Document side:
search_document: Leave policy content...

Query side:
search_query: Who do I need to submit my leave request to?
~~~

The prefixes above only illustrate one type of instruction used by certain models. Do not add prefixes on your own if the model provider does not require them. When a model supports separate modes for document and query, the provider's instructions must be followed on both sides. Using two different encoding schemes is not an error if they were trained to project vectors into the same compatible space.

### Similarity Metrics and Vector Normalization

Common metrics have different interpretations:

| Metric | General Meaning | Notes |
|---|---|---|
| Cosine similarity | Compares the direction of two vectors | Less dependent on vector magnitude |
| Dot product | Scalar product of two vectors | Can be influenced by vector magnitude |
| Euclidean distance | Geometric distance between two vectors | Smaller distance usually indicates closer match |

Cosine, dot product, or distance scores should not be assumed to be the probability that a document correctly answers a question. Scores depend on the model, data, and metric. Filtering thresholds must be calibrated against an actual evaluation query set.

Normalizing vectors to unit length can change the relationship between certain metrics. Follow how the model was trained and what the vector store requires; do not arbitrarily normalize on one side without considering the other.

## 5. How Both Embedding Sides Work Together in a Vector Store

In a RAG pipeline, an application usually does not need to manually store and compare vectors. Spring AI provides abstractions for working with embedding models and vector stores.

- **EmbeddingModel** represents the model that converts text into vectors.
- **VectorStore** provides operations to add Documents and perform similarity search.
- **Document** holds content along with metadata.
- **SearchRequest** represents the search query and options such as result count or filter conditions, depending on the API version.

In a typical integrated setup, `VectorStore` is wired with an `EmbeddingModel`. When adding a Document, the vector store uses the model to create embeddings for the content to be indexed. When searching with a question, it likewise uses the compatible model to generate a query embedding and then executes the search.

~~~text
DATA INGESTION
Document / Chunk
      |
      v
EmbeddingModel
      |
      v
Document vector + content + metadata
      |
      v
VectorStore


QUERYING
Question
      |
      v
Compatible EmbeddingModel
      |
      v
Query vector
      |
      v
VectorStore similarity search
      |
      v
Matching Document / Chunk
~~~

The following Java example illustrates how an application uses Spring AI abstractions. Bean initialization, provider configuration, and some API details may vary by Spring AI version:

~~~java
// Load the split Documents.
List<Document> chunks = documentReaderAndSplitter.loadChunks();

// VectorStore is configured with a compatible EmbeddingModel.
vectorStore.add(chunks);

// When the user asks a question, VectorStore generates a query embedding
// using the configured model and then searches for the nearest Documents.
SearchRequest request = SearchRequest.builder()
    .query(userQuestion)
    .topK(5)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);

// Use the content and metadata of matches to build the context.
String context = contextBuilder.build(matches);
~~~

This snippet focuses on the relationships between components. In a real application, you must accurately configure the provider, model, vector dimension, filter expression, and access policies. Metadata filters must not be omitted simply because `VectorStore` generates query embeddings automatically.

If the application calls `EmbeddingModel` directly for testing or batch processing, use the exact same model and encoding approach that `VectorStore` uses during indexing. If the two processing paths have different configurations, verify that the output vectors are compatible before sharing an index.

## 6. End-to-End Example from Indexing to Answering

Suppose the knowledge base contains a passage in the employee handbook:

~~~text
Employees submit leave requests on the internal portal to their direct manager.
The manager reviews the information and approves before the leave date.
~~~

**At indexing time:**

1. The reader extracts content from the source file and creates a Document.
2. The splitter determines the passage above is a chunk containing complete information about the recipient and the approval step.
3. `EmbeddingModel` generates a document vector from the chunk content.
4. `VectorStore` stores the vector, content, source ID, and metadata such as file name, page, version, and permission group.

**At query time:**

The user asks “Who do I send a leave application to?”. The system creates a question embedding using a compatible model. `VectorStore` finds vectors close to the question vector and returns the chunk containing the information about sending it to the direct manager.

**At answer generation time:**

The application places the chunk content along with source references into the context. The language model can answer that the user needs to submit the request to their direct manager and cite the source document. The answer relies on the retrieved content, not on the numeric vector.

This example shows that the two vectors do not need to be identical. They need to lie in a space where the similarity metric can recognize the relationship between the question and the document passage.

## 7. Common Mistakes When Using Both Types of Embeddings

| Mistake | Symptom | How to Check |
|---|---|---|
| Using different, incompatible models on the two sides | Search results drop sharply or behave erratically | Check model ID, vector space, dimension, and provider docs |
| Changing the embedding model while keeping old vectors | Same query yields unexpected changes in results | Manage versions and re-index with a compatible configuration |
| Generating document embeddings from overly long whole files | Vectors represent too many topics, making specific passages hard to find | Split documents into structural chunks before embedding |
| Question embeddings contain too much conversational filler | Query vector becomes noisy | Normalize queries carefully while preserving original intent |
| Inconsistent document/query prefixes | Poor retrieval quality even with the right model | Apply encoding modes strictly per model documentation |
| Relying solely on a fixed cosine threshold | Misses valid results or admits many weak ones | Calibrate thresholds based on evaluation sets and the model |
| Using only vector search for exact identifiers | Fails to find contract numbers or product codes | Combine keyword search, metadata filters, or hybrid search |
| Lost source metadata | Cannot cite sources even when the right content is found | Preserve document ID, page, section, and version on every chunk |

Changing an embedding model is a major index change. Even if the new vector dimension matches the old dimension, coordinates in the space may have shifted. Never assume old and new vectors are comparable just because they share the same size. Create a new index or collection, re-embed the data, test retrieval, and then switch the read traffic to the new index according to a rollout plan.

## 8. Evaluating Embedding and Retrieval Quality

Good embeddings should help the system surface the necessary evidence in the top result set. Quality cannot be judged simply by inspecting a few vectors or testing a single question.

Build an evaluation query set with ground-truth answers or reference evidence passages. This set should include:

- Questions using synonyms relative to the documents.
- Short, long, or differently phrased questions that do not mirror document terminology.
- Queries containing proper names, codes, reference numbers, and exact terms.
- Questions requiring information synthesized from multiple passages.
- Questions whose answers are not present in the knowledge base.
- Questions across multiple tenants or permission groups if the system enforces access control.

Metrics you can track include:

- **Recall@K:** proportion of questions where the top K results contain the needed evidence.
- **Precision@K:** proportion of results in the top K positions that are actually relevant.
- **MRR:** rank position of the first relevant result in the ranked list.
- **nDCG:** quality of ranking order when multiple relevance levels exist.
- **Context precision and context recall:** how well the context contains useful content and covers necessary evidence.
- **Citation correctness:** whether cited sources accurately support statements in the answer.
- **Latency and cost:** time to generate embeddings, retrieval latency, context token count, and model call cost.

When comparing embedding models or configurations, hold the dataset, chunking strategy, vector store, retrieval parameters, and query set constant if you want to isolate the model's impact. If chunk size, model, top K, and reranker are all changed simultaneously, it is difficult to determine which factor improved or degraded results.

### Distinguishing Embedding Errors from Downstream Errors

A wrong answer does not automatically mean a bad embedding. Inspect each stage step by step:

1. If the right chunk is not in the index, check the reader, splitter, and indexing pipeline.
2. If the chunk is in the index but does not appear in top K, check the embedding, metric, query, and search parameters.
3. If the right chunk is in the results but gets dropped, check filters, reranking, or the context selection step.
4. If the context already contains the right evidence but the answer is wrong, check the prompt, generative model, and citation instructions.
5. If the source or version is wrong, check metadata and the index update workflow.

Logging chunk IDs, document IDs, model version, normalized query, and result lists enables root-cause investigation rather than guessing at embedding changes.

## 9. Data Protection and Embedding Lifecycle

Embeddings are data derived from original content. Although vectors do not directly display readable sentences, do not assume vectors are always harmless or cannot leak information. Depending on the model and data, embeddings can carry semantic traces of sensitive content.

Apply the following principles:

- Only embed content that the system is authorized to process under data policies.
- Protect connections to embedding services and vector stores with appropriate authentication, authorization, and encryption.
- Keep tenant, permission group, and classification metadata on every chunk so retrieval can apply filters.
- Do not use embeddings as a substitute for access control; permissions must be determined from an authenticated identity.
- Avoid logging full content, vectors, or prompts unless there is a clear need and policy.
- When deleting or revoking data, handle vectors, content, caches, secondary indexes, and replicas in accordance with retention policies.

Model lifecycle management is also essential. Recording the model name or version tag, dimension count, preprocessing approach, and indexing timestamp makes it clear how a vector was generated. When changing models, re-index or maintain separate indexes per version. Do not mix vectors from incompatible spaces in the same search operation.

## 10. Checklist for Implementing Embeddings in RAG

Before putting the pipeline into production, verify:

- Documents are normalized and split into meaningful chunks before embedding.
- Each chunk retains its original content and metadata required for traceability.
- Document embeddings and question embeddings use the same model or a compatible model pair.
- Dimensions, vector normalization, and similarity metrics match the model and vector store configuration.
- Specific instructions for document and query modes are applied strictly per provider documentation.
- Embedding models and configurations are clearly versioned.
- Exact-match queries such as codes, proper names, and reference numbers have a complementary search strategy when needed.
- Quality is measured with a representative query set and retrieval/context metrics.
- Model changes have a re-indexing and index migration plan.
- Permission metadata and data protection policies are enforced across every retrieval path.

Document embeddings prepare the knowledge base for search; question embeddings represent the search intent at the moment a user asks a question. Both sides coordinate through the vector store to surface potentially relevant passages. When they operate in a compatible vector space, chunk content is preserved, metadata is thoroughly managed, and results are evaluated against real queries, Spring AI RAG has a solid foundation for retrieving evidence before the language model generates an answer.
