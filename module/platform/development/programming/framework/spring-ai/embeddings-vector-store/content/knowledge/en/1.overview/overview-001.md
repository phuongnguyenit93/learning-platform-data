# What Are Embeddings and Why Represent Data as Vectors?

In real-world applications, data often exists as sentences, documents, conversation snippets, product descriptions, or instructional content. Users can ask about the same issue in many different ways. A search system that only matches keywords may miss a relevant document if the question and the document use different words.

Embeddings partially solve that problem by converting content into a sequence of numbers that can be compared mathematically. When content with similar meaning is represented close together in a vector space, the system can retrieve documents based on semantic similarity rather than relying only on exact word matches.

In Spring AI, EmbeddingModel provides the abstraction for generating embeddings, while VectorStore provides a way to store and retrieve documents along with their vectors. A solid understanding of embeddings is the foundation for designing document processing pipelines, chunking, vector storage, search, and retrieval quality evaluation.

## 1. The Problem with Keyword Search

Suppose a store's knowledge base contains the following documents:

- "Customers can request a refund within seven days of receiving the item."
- "Defective products are replaced under warranty conditions."

A user asks: "I want to get my money back because the item I just bought has an issue, what should I do?"

The query contains the phrases "get my money back" and "item ... has an issue", while the documents use "refund" and "defective products". Simple keyword search may fail to find the first document, even though its content directly addresses the user's need.

Keyword search is still very useful when you need exact matches for order IDs, proper nouns, product codes, clause numbers, or a required phrase. However, keywords do not inherently understand that two different phrasings can express the same idea. This is why systems need an additional way to represent content based on semantics.

## 2. What Is an Embedding?

An **embedding** is a representation of a data object as a numerical vector in a multi-dimensional space. For text-based document search, an embedding model takes a piece of text and returns an array of floating-point numbers with a fixed length determined by the model's architecture.

As an illustrative example, a sentence might be represented by a vector:

~~~text
[0.12, -0.08, 0.43, 0.17, -0.31, ...]
~~~

The numbers above only illustrate the data format, not the output of a specific model. A model can produce vectors with hundreds or thousands of dimensions. The number of dimensions is defined by the embedding model; the application should not arbitrarily change the vector length.

Each dimension is a component in the representation that the model learned from training data. Typically, you cannot simply interpret "the 12th dimension is price" or "the 40th dimension is sentiment". Meaning is distributed across the entire vector, and it is the relationships between vectors that are useful for search.

An embedding model learns to map semantically related content into nearby regions in vector space. As a result, two sentences worded differently that refer to the same need generally have a better chance of receiving closer vectors than two sentences about unrelated topics.

### 2.1. At What Level Do Text Embeddings Operate?

A language model typically processes text through tokens and internal computation layers. Depending on the architecture, the model may generate representations for each token and then aggregate them into a single vector representing the entire input. In search applications, a vector representing a sentence, paragraph, or document chunk is usually what gets stored in a vector store.

Input length and content affect the vector. If you pass an entire very long document at once, the resulting vector may fail to highlight the small piece of information the user is looking for. Therefore, knowledge processing systems usually split documents into appropriately sized chunks before generating embeddings.

An embedding is neither a natural-language summary nor an encoding that can be decoded back to recover the exact original input. It is a numerical representation intended for calculations such as measuring distance and ranking similarity.

### 2.2. Vector Space

You can visualize each vector as a point in a multi-dimensional space. In a two-dimensional space, a point has coordinates (x, y); with embeddings, a point can have hundreds or thousands of coordinates.

The visual example below uses two simulated dimensions to illustrate the idea. Real embeddings typically have many more dimensions and cannot be observed directly in this way.

~~~text
                 Topic A
                    •  •
                 •

       •
  Topic B

                         •       •
                           Topic C
~~~

Points that are close together can represent similar content according to how the model has learned. Being close in distance does not mean two passages are identical; they may use different words, have different lengths, or express the same idea from different perspectives.

This space depends on the embedding model. Two different models may produce vectors with different numbers of dimensions and organize the space differently. You should not take a vector from one model and compare it directly with a vector from another model, even if the two vectors happen to have the same number of dimensions.

## 3. Measuring Similarity Between Vectors

After converting both the query and the documents into vectors, the system needs a metric to determine which vectors are closest to the query vector. Three common approaches are cosine similarity, dot product, and Euclidean distance.

### 3.1. Cosine Similarity

Cosine similarity measures the cosine of the angle between two vectors:

\[
\operatorname{cosine}(A,B)=
\frac{A\cdot B}{\|A\|\|B\|}
\]

Where:

- \(A\cdot B\) is the dot product of the two vectors.
- \(\|A\|\) and \(\|B\|\) are the magnitudes (lengths) of each vector.

Cosine similarity focuses on the direction of the vectors. Under the general mathematical convention, values range from -1 to 1; higher values generally indicate closer alignment in direction. Specific models and systems may produce a narrower score distribution.

### 3.2. Dot Product

The dot product is the sum of the products of corresponding component pairs. If vectors are normalized to unit length (length 1), the dot product equals cosine similarity. If vectors are not normalized, vector magnitude also affects the result.

### 3.3. Euclidean Distance

Euclidean distance measures the straight-line distance between two points:

\[
d(A,B)=\sqrt{\sum_{i=1}^{n}(A_i-B_i)^2}
\]

With this distance metric, a smaller value means the two vectors are closer together. Because cosine similarity is usually ranked with the highest score first while Euclidean distance is usually ranked with the lowest distance first, you need to understand the convention of the vector store you are using.

| Metric | Meaning | Common Ranking Order |
|---|---|---|
| Cosine similarity | Directional closeness | Higher score first |
| Dot product | Inner product, affected by magnitude if unnormalized | Higher score first |
| Euclidean distance | Straight-line distance between two points | Lower distance first |

There is no single similarity threshold that works for all models and all datasets. A score of 0.8 does not mean an 80% probability of being correct. Filtering thresholds need to be chosen by testing on queries and documents representative of the actual application.

## 4. How Do Embeddings Support Semantic Search?

A semantic search workflow typically has two sides:

1. **Document side:** split documents into suitable chunks, generate an embedding for each chunk, and store the vector along with the content, source identifier, and metadata.
2. **Query side:** receive the user's question, generate an embedding using a compatible model, and then search for the nearest vectors in the store.

When a user asks "how do I get my money back?", the question's vector may be closer to the vector of a passage about "refunds" than a passage about "product warranty", even with no exact overlapping words. The vector store returns chunks with strong similarity scores so the application can display them or pass them as context to a language model.

This does not guarantee the results are always right. A model can place content closer together when it uses similar wording for a different meaning, miss proper nouns, or misunderstand a domain-specific rule. Quality depends on the model, chunking strategy, data quality, search method, and evaluation.

### 4.1. Comparing Keyword Search and Vector Search

| Criterion | Keyword Search | Vector Search |
|---|---|---|
| Matching basis | Words, phrases, or data fields | Proximity between embeddings |
| Phrasing differences | May miss if words do not match | Can find semantically similar content |
| Exact identifiers | Very suitable | Usually not a strength |
| Results | Based on matching rules and text ranking | Based on vector similarity |
| Risks | Missing synonyms or alternative phrasings | Returning topically close content with wrong details |

In many systems, combining keyword search and vector search produces better results than using either approach alone. Hybrid search can use vectors to find semantically related content while using keywords to preserve exact matching for codes, names, or specific terms.

## 5. Why Do Applications Need Vector Representations of Data?

Embeddings are useful when an application needs to compare content by meaning rather than just comparing character strings.

- **Semantic search:** finding document passages relevant to a question despite different phrasing.
- **RAG (Retrieval-Augmented Generation):** retrieving relevant knowledge chunks and placing them into context so a language model can generate grounded answers.
- **Content or product recommendations:** finding items with descriptions close to user preferences or currently viewed content.
- **Clustering and data exploration:** grouping text passages with nearby representations to support classification or analysis.
- **Near-duplicate detection:** finding documents or descriptions that are nearly identical to assist with review.

Embeddings provide a convenient representation for these tasks, but they do not perform the entire business logic on their own. For example, in RAG, embeddings and vector search help locate context; the language model still needs to read that context, synthesize an answer, and follow the application's rules.

## 6. EmbeddingModel and VectorStore in Spring AI

Spring AI provides abstractions so applications can work with multiple embedding providers and multiple vector storage backends through a unified integration model.

### 6.1. EmbeddingModel

EmbeddingModel represents a model that converts content into vectors. The application calls this abstraction instead of having to write custom communication logic for each provider.

Minimal Java example:

~~~java
@Service
public class TextEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public TextEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embed(String text) {
        return embeddingModel.embed(text);
    }
}
~~~

This snippet illustrates how to use the abstraction. To run it, the project needs the embedding provider's starter or dependency declared, connection settings configured, and the appropriate bean created according to the Spring AI version in use.

The float[] result is the numerical vector. An application usually does not need to compute vectors manually for every document if it is using a VectorStore, because the vector store can coordinate with the configured embedding model to generate embeddings when adding documents and when searching.

### 6.2. VectorStore

VectorStore is the abstraction that manages adding documents and searching for similar documents. In Spring AI, content is typically wrapped in a Document, which includes the text content and metadata. The vector store persists the vector representation along with the data needed to return the document upon retrieval.

Example flow for adding and searching documents:

~~~java
Document document = new Document(
    "Customers can request a refund within seven days.",
    Map.of("source", "refund-policy", "language", "en")
);

vectorStore.add(List.of(document));

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("I want to get my money back after buying an item.")
        .topK(5)
        .build()
);
~~~

This is a conceptual example; a configured VectorStore bean and the corresponding imports are required. When adding documents, the vector store uses its associated embedding model to generate vectors. When searching, the query string is likewise converted into a vector to compare against stored vectors.

The two components have distinct responsibilities:

| Component | Primary Responsibility |
|---|---|
| EmbeddingModel | Converts text or supported inputs into vectors |
| VectorStore | Stores documents and vectors, and finds documents whose vectors are close to the query |
| Document | Carries the content and metadata of a unit of data |
| SearchRequest | Describes a search query, such as the question text and number of results to retrieve |

Using abstractions makes it easier for an application to switch providers or backends, but it does not eliminate the requirement for compatible configuration. The embedding model and the vector structure in the store must agree on vector dimensionality and how vectors are interpreted.

## 7. From Documents to Retrieval Results

An embeddings and vector store system is typically implemented through the following sequence of steps:

1. **Data ingestion:** read PDFs, HTML, documentation pages, records, or other data sources; extract text and source information.
2. **Cleaning:** handle empty content, extraneous characters, repeated headers, extraction artifacts, and sections that do not need to be searched.
3. **Chunking:** split documents into passages small enough so each vector represents a relatively clear topic or unit of information.
4. **Metadata tagging:** store source, title, page number, document type, language, tenant, or required access permissions.
5. **Embedding generation:** use the same compatible model configuration to convert each chunk into a vector.
6. **Vector storage:** write the content, vector, and metadata to the vector store.
7. **Search:** generate an embedding for the question, find the nearest vectors, and apply appropriate filter conditions.
8. **Evaluation:** check whether the retrieved passages actually contain the answer, then tune the data, chunking, model, and search parameters.

### 7.1. Why Is Chunking Necessary?

A document can contain multiple topics. If you generate a single vector for an entire long document, information from different sections gets merged into one representation. A query about a small detail may struggle to locate the exact section needed.

Splitting documents into chunks lets vectors represent more focused passages of content. However, chunks that are too short can lose context—for example, a sentence containing "this condition" without the preceding heading or explanation. Chunks that are too long, on the other hand, mix multiple topics together.

Chunk size and overlap need to be tested against document structure and question types. You should retain metadata such as title, path, page, or document ID so retrieved passages can be traced back to their origin.

### 7.2. Metadata and Filters

Vectors represent the semantics of the content; metadata stores attributes describing the content and usage context. For example:

~~~json
{
  "source": "refund-policy.pdf",
  "page": 3,
  "language": "vi",
  "documentType": "policy",
  "tenantId": "tenant-a"
}
~~~

When searching, the application can combine vector similarity with metadata conditions—for example, searching only Vietnamese documents, searching only within the policy category, or scoping to the user's tenant. Access-control filters must be enforced on the server side based on authenticated identity and permissions; you should never trust client-supplied metadata to decide which documents a user is allowed to read.

## 8. Storing Vectors with PostgreSQL and PGvector

A vector store can be deployed on specialized vector databases or storage systems. For PostgreSQL, the pgvector extension adds the data types and operations needed to store, compare, and index vectors.

When integrating PGvector with Spring AI, the application still works through the VectorStore abstraction. The backend configuration handles connecting to PostgreSQL, preparing the schema, specifying the vector dimensionality, and selecting an appropriate index type or distance metric.

A vector record typically needs to tie together the following information:

- The chunk's embedding vector.
- The chunk's text content to return after searching.
- Metadata for filtering and source traceability.
- A record or document identifier for updates and deletions when source data changes.

The dimensionality of the vector column must match the dimensionality produced by the embedding model. When switching to a model with a different dimensionality, you need a schema migration plan and must re-generate embeddings for existing data. You cannot simply change the model configuration and continue comparing old vectors with new vectors.

For large datasets, vector indexes can speed up approximate queries. In return, index configuration can introduce trade-offs between speed, memory, storage footprint, and result recall. You should measure on realistic data scale and query load before choosing production settings.

## 9. Limitations to Understand Before Using

Embeddings are a tool for representing and comparing content, not a mechanism that guarantees correct understanding of every text.

- **No guarantee of truth:** two false statements phrased similarly can still have vectors close to each other.
- **Not a replacement for exact search:** identifiers, figures, proper names, and clause numbers require exact-matching strategies or hybrid search.
- **Data and language dependence:** models may perform unevenly across languages, domains, and document types. You should test quality on Vietnamese data and your application's domain-specific terminology.
- **Model dependence:** do not directly compare vectors from incompatible models or versions. When changing models, evaluate carefully and usually regenerate vectors in the store.
- **Chunking dependence:** chunks that lose headings, context, or content boundaries can produce confusing results.
- **Similarity scores require calibration:** scores are ranking signals, not probabilities that an answer is correct. Choose top-k and filtering thresholds through empirical evaluation.
- **Processing and storage costs:** generating embeddings consumes time, compute resources, or API fees; storing many vectors increases storage volume and query cost.
- **Data protection requirements:** embeddings are neither encryption nor data anonymization. Converting text into vectors should not be treated as sufficient protection for sensitive information. You must apply access control, tenant isolation, retention policies, and proper deletion workflows.

A well-built system measures retrieval quality using sample questions with known answers or known relevant documents. You can check whether the right document appears in the top-k, its rank, coverage, and the precision of returned passages. Only then should you tune the model, chunking, metadata, metric, index, and search parameters.

## 10. End-to-End Example

Suppose an application stores a customer support guide. The source document has three passages:

| Chunk | Content |
|---|---|
| A | "Customers can request a refund within seven days of receiving the item." |
| B | "Defective products are accepted for inspection and replacement under warranty conditions." |
| C | "Orders are delivered to the confirmed address within the estimated timeframe." |

The system generates separate embeddings for A, B, and C and stores them with source metadata. A user asks: "I want to get my money back because I just received the item and changed my mind."

The application generates an embedding for the question and searches for the nearest vectors. If the model represents the relationship between "get my money back" and "refund" well, chunk A may rank high. Chunk B might appear if the query hints at a problematic product, while chunk C is generally less relevant.

Search results are only candidate passages. If using RAG, the application passes the relevant chunks into the language model's context, instructs it to answer based on the documents, and can cite sources so the user can verify. If the results contain no passage addressing the specific "changed my mind" case, the system should state the limitation of the documents rather than inferring that the policy definitely allows a refund.

This example shows that embeddings help bridge phrasing differences, while final quality still depends on source content, the retrieval pipeline, and how the application uses the results.

## 11. Initial Design Principles

When starting to build embeddings and vector store features with Spring AI, clarify the following points:

1. Choose an embedding model that supports your application's language(s) and data types; record its name, version, and dimensionality.
2. Use the same embedding configuration for both documents and queries within a single vector space.
3. Split documents according to structure and semantics; retain enough metadata for traceability and filtering.
4. Select a vector store based on data scale, filtering capabilities, operations, backup, and cost.
5. Measure quality with a representative query set before choosing top-k, similarity thresholds, or indexes.
6. Design updates, deletions, and embedding regeneration when source documents or models change.
7. Enforce access control on both stored content and retrieved results.

Embeddings turn text into a numerical representation so computers can measure semantic similarity. In Spring AI, EmbeddingModel creates that representation and VectorStore helps store and find relevant documents. Combined with sensible chunking, metadata, filtering, and retrieval evaluation, these two abstractions form the foundation for semantic search and RAG applications.
