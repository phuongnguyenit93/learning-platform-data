# Distinguishing Query and Document Representation Modes When Supported by the Model

In semantic search, applications typically convert both user questions and document passages into embedding vectors and compare them within a shared vector space. However, some models are trained specifically for asymmetric retrieval: a question input may require different encoding than a document passage input.

These modes are commonly referred to as query/document, search_query/search_document, or retrieval_query/retrieval_document. Selecting the right mode helps the model generate vectors suited to each text's role in retrieval. This lesson explains how they work, provider examples, and how to integrate both modes into the Spring AI EmbeddingModel and VectorStore pipeline.

## 1. Why Might Queries and Documents Require Two Modes?

Consider a technical documentation store. A user enters a short question: “How do I rotate an API key?”. A document in the store might be a long passage describing credential management procedures, rotating tokens, updating secrets, and restarting services.

Questions and document passages differ sharply in form:

- Queries are typically short—questions, phrases, or search intents.
- Documents are typically longer, carrying context, terminology, and multiple related details.
- The model's objective is to place a query close to document passages capable of answering it, even when the wording differs.

A symmetric embedding model applies the same encoding to both sides. An asymmetric retrieval model can accept separate instructions or tasks for queries and documents to optimize the relationship between the two input types.

~~~mermaid
flowchart TD
    A["Document passage"] --> B["Document mode"]
    B --> C["Document embedding"]
    D["Search question"] --> E["Query mode"]
    E --> F["Query embedding"]
    C --> G["VectorStore"]
    F --> G
    G --> H["Rank document passages"]
~~~

The core principle is that the two modes may encode inputs differently while their output vectors must still be meaningfully comparable. A model trained for retrieval learns to align related queries and documents closely within a shared space.

## 2. Distinguishing Symmetric and Asymmetric Embeddings

**Symmetric embedding** uses the same representation for all inputs. If a model does not publish separate modes for queries and documents, the application generally sends both text types through the same pipeline.

**Asymmetric embedding** distinguishes the input's role. The model or API may accept a task type, input type, prompt, or prefix indicating whether the text is a query or a document.

| Aspect | Symmetric | Asymmetric |
|---|---|---|
| Input | Single processing path | May have separate query and document modes |
| Instruction | Same for all texts | Depends on the text's role |
| Output vectors | Same embedding space | Must be compatible in a shared retrieval space |
| Use cases | Sentence-to-sentence comparison, clustering similar content | Questions finding document passages, search queries finding passages |
| Integration needs | One shared embedding flow is usually enough | Must select the right mode at both write time and query time |

Having two types of text does not automatically mean you should use two modes. Enable asymmetric mode only when the model card or model documentation explicitly specifies how to use it. Inventing prefixes or setting unsupported task types can degrade embedding quality.

## 3. Applying Both Modes at the Right Stages

In a RAG pipeline, embedding happens at two distinct points in time.

### During Document Ingestion

The application loads documents, splits them into chunks, cleans content, and generates an embedding for each chunk. If the model supports document mode, each chunk must be sent using the document-designated mode.

~~~text
Source document
    -> Chunking
    -> Preprocessing
    -> Embedding with DOCUMENT mode
    -> Store vectors and metadata in VectorStore
~~~

Document mode signals to the model that the input is content intended to be retrieved to answer questions. For some models, this mode also guides how longer paragraphs or passages are represented.

### During Search

When a user submits a question, the application generates an embedding for the question using query mode, then sends the query vector to VectorStore to locate the nearest document vectors.

~~~text
User question
    -> Preprocessing per query rules
    -> Embedding with QUERY mode
    -> VectorStore top-k search
    -> Relevant chunks
~~~

Using document mode for questions or query mode for all documents ignores how the model was trained for retrieval. Results may still come back, yet ranking quality can suffer.

## 4. Examples of Role-Specific Modes Across Providers and Model Families

Mode names differ across providers. Consult documentation for your exact model and API version.

### Cohere: input_type

Several Cohere embedding models support the **input_type** field in embedding requests:

- **search_document**: used when generating vectors for indexed document passages.
- **search_query**: used when generating vectors for search queries.

Examples illustrating the intent of both requests:

~~~json
{
  "texts": ["Procedure for rotating API keys and updating secrets."],
  "input_type": "search_document"
}
~~~

~~~json
{
  "texts": ["How do I rotate an API key?"],
  "input_type": "search_query"
}
~~~

These payloads illustrate the API semantics; verify exact request structure, field names, and supported models in the Cohere documentation for your active version. Do not send `search_query` for all documents merely because the application calls one shared embedding endpoint.

### Google Vertex AI: task type

Several embedding models on Vertex AI support task types describing the purpose of the text. Two key values for retrieval are:

- **RETRIEVAL_DOCUMENT**: generates embeddings for content to be stored and searched.
- **RETRIEVAL_QUERY**: generates embeddings for questions or queries.

Other task types may serve classification, clustering, code search, or other language tasks. Use only values supported by your specific model. Not all embedding models on Vertex AI support every task type.

### E5: Role-Based Prefixes

Some models in the E5 family instruct applications to prepend a prefix to text prior to encoding:

~~~text
passage: Configure the application to read the API key from the secret manager.
query: How can the application read an API key securely?
~~~

The `passage` prefix applies to document content; the `query` prefix applies to search queries. The prefix is part of the input convention the model was trained on, not arbitrary metadata. Apply it only for models that require this prefix.

### Models Without Separate Modes

Some models or APIs offer only a single general-purpose embedding mode. When model documentation describes no query/document task, send both text types through the identical flow. Do not graft another model's `input_type`, `task_type`, or prefix onto it.

## 5. Keeping Query Vectors and Document Vectors Compatible

Using two modes does not mean building two unrelated vector stores. For asymmetric retrieval models, the query encoder and document encoder are designed so their outputs are comparable in the same retrieval space.

Conditions to maintain:

1. **Same model or compatible encoder pair:** query mode and document mode must belong to the same model suite designed for retrieval.
2. **Same dimensions:** query vectors must match the dimensionality stored in VectorStore.
3. **Same version and configuration:** changing models, revisions, or embedding-affecting parameters can alter the vector space.
4. **Consistent preprocessing rules:** keep text normalization, language handling, prefixes, character stripping, and content cleaning consistent.
5. **Matching metric:** use cosine, dot product, or Euclidean distance per model recommendations and index configuration.
6. **Do not mix embedding profiles:** vectors within the same search set must come from a single compatible profile.

For example, a query embedding generated by an E5 model with the `query` prefix can be compared against a document embedding from the same model using the `passage` prefix. Do not compare it directly against vectors generated by another model merely because both have 768 dimensions.

Matching dimensions only guarantee technical array-size compatibility. They do not prove two vectors inhabit the same semantic coordinate system.

## 6. Integrating Both Modes into Spring AI

Spring AI provides abstractions such as EmbeddingModel and VectorStore. The typical flow is:

- Calling `VectorStore.add(documents)` embeds the `Document` items and stores vectors and metadata.
- Calling `VectorStore.similaritySearch(request)` embeds the query text and searches for the nearest vectors.

The critical check is how the underlying `EmbeddingModel` is invoked across these two paths. Many `VectorStore` configurations accept a single `EmbeddingModel` and reuse it for both document writes and query embeddings. A fixed task-type property on that bean can cause both sides to use the exact same mode.

Therefore, when a model requires two modes, inspect the Spring AI adapter for your exact version:

1. Does the adapter support specifying task type or input type separately for documents and queries?
2. Which overloads does `VectorStore` call when adding a single `Document`, adding a batch of documents, and searching with a query?
3. Can the adapter determine input role per invocation, or does it only expose one shared option?
4. Is there an official configuration mechanism to distinguish the two modes without altering how data is encoded?

Do not assume a property named `task-type` or `input-type` automatically switches values per method. Verify adapter behavior and test actual outgoing requests.

### Designing a Role-Aware Embedding Gateway

If the adapter does not expose per-call task selection, you can introduce an application-layer abstraction that explicitly separates the two operations:

~~~java
import java.util.List;

public interface RetrievalEmbeddingGateway {

    List<float[]> embedDocuments(List<String> documentChunks);

    float[] embedQuery(String query);
}
~~~

This is an application-defined interface, not a built-in Spring AI interface. An adapter implementing this interface invokes the provider using the appropriate mode:

~~~text
embedDocuments(chunks)
    -> provider embedding API
    -> DOCUMENT mode
    -> document vectors

embedQuery(query)
    -> provider embedding API
    -> QUERY mode
    -> query vector
~~~

At the integration layer, two implementation paths exist:

- Create an adapter compatible with `EmbeddingModel` that distinguishes document-oriented call paths from query-oriented ones. Remember to handle batch methods if `VectorStore` uses batch embedding.
- Customize the storage layer or retrieval flow to call the role-aware gateway, then write or search using the precomputed vectors.

The first approach preserves familiar `VectorStore` usage if extension points in your Spring AI version support role differentiation. The second approach fits when the backend accepts precomputed vectors from the application or when the standard abstraction cannot express both modes.

Exact implementation code depends on the provider SDK, Spring AI version, and VectorStore. Never assume a uniform API method across all providers; the adapter must pass the exact task type, input type, or prefix prescribed by model documentation.

## 7. Example Application Processing Flow

Suppose an application stores operational runbook passages. During ingestion, the gateway uses document mode for each chunk:

~~~java
List<String> chunks = List.of(
    "Configure the API key via the secret manager.",
    "Set least-privilege permissions for the PostgreSQL account."
);

List<float[]> documentVectors =
        embeddingGateway.embedDocuments(chunks);
~~~

When a user asks a question, the gateway uses query mode:

~~~java
String question = "How can I protect an API key?";

float[] queryVector =
        embeddingGateway.embedQuery(question);
~~~

These two snippets illustrate the boundary of application responsibilities. To store `documentVectors` and search with `queryVector`, integrate with your backend's vector write/search API or an appropriate `VectorStore` adapter. Never pass already-generated vectors into an API expecting query text and cause it to re-embed them.

In production systems, batch document chunks within provider limits to reduce request count and cost. Queries are typically embedded per search request. Whether batched or single-item, the task type must remain consistent for all inputs sharing a role within a request.

## 8. Testing to Catch Misconfigured Modes

Testing goes beyond verifying that the API returns a vector. Confirm that the right mode is invoked and that ranking quality improves on your application's data.

A useful test suite might cover:

| Test | What to verify |
|---|---|
| Document ingestion | Every chunk is embedded using document mode |
| Query retrieval | Every question is embedded using query mode |
| Batch ingestion | Batches do not fall back to query mode |
| Vector dimensions | Query and document vectors share identical dimensions |
| Model compatibility | Same model family/revision and compatible retrieval config |
| Retrieval ranking | Expected documents appear in top-k |
| Metadata filters | Tenant, access control, and document status filters still apply |
| Error handling | Provider errors or unsupported task types are reported clearly |

You can use a mock provider to inspect request parameters. For instance, when ingesting three chunks, assert the adapter sends three inputs with document mode; when searching, assert the question is sent with query mode. This catches dispatch bugs that are hard to spot by looking at output vectors alone.

Next, evaluate against a query set with relevance labels. Compare Recall@k, MRR, or nDCG between the properly mode-separated setup and a single-mode setup. Test short queries, long questions, synonyms, domain terminology, and differently phrased questions.

Do not conclude asymmetric mode is superior from just a couple of examples. Effectiveness depends on the model, language, chunking, data quality, and actual query distribution.

## 9. Changing Modes and Managing Vector Lifecycle

If an application previously stored documents using a general mode and later switches to document mode, older vectors may no longer align optimally with the new query mode. Re-generate document embeddings under the proper mode and model profile.

A controlled migration workflow:

1. Record the current model, revision, dimensions, document mode, query mode, preprocessing, and metric.
2. Define a new embedding profile specifying the model and both modes clearly.
3. Re-generate document vectors into a new collection or table.
4. Run the evaluation query suite against the new collection, comparing quality and latency.
5. Shift search traffic to the new collection once results meet expectations.
6. Clean up the old collection only after confirming the migration and rollback window have closed.

Never switch query mode while document vectors remain generated under an incompatible convention. If a provider updates a model or alters input handling, treat it as an embedding profile change and re-evaluate the entire retrieval path.

You can store profile metadata in document metadata or a dedicated management table:

| Field | Example |
|---|---|
| embedding_provider | Active provider |
| embedding_model | Model name |
| model_revision | Version or revision |
| embedding_dimensions | Vector dimensions |
| document_task | search_document or RETRIEVAL_DOCUMENT |
| query_task | search_query or RETRIEVAL_QUERY |
| preprocessing_version | Normalization/chunking rule version |
| distance_metric | Retrieval metric |

Record concrete values according to your provider's conventions. Metadata aids traceability and operations; it does not substitute for ensuring vectors inside an index are mutually compatible.

## 10. Common Pitfalls

**Using the same task for both queries and documents.** This ignores the model's retrieval design. Verify which mode is sent at both ingestion and search time.

**Swapping the two tasks.** Sending questions in document mode and passages in query mode reverses the intended input convention. Test outgoing requests at the adapter layer instead of inspecting only final outputs.

**Adding prefixes to every model blindly.** Prefixes like `query:` and `passage:` only apply to models trained with that convention. For providers using task types or symmetric models, improper prefixes can hurt quality.

**Assuming every Spring AI provider supports separate modes.** A shared abstraction does not guarantee every adapter exposes identical parameters. Check documentation and APIs for your exact version before designing configuration.

**Changing query mode without re-embedding document vectors.** The two sides can fall out of alignment with already-indexed data. Plan document re-embedding whenever changing the embedding profile.

**Mixing vectors from multiple models in one index.** Equal dimensions do not mean a shared semantic space. Separate collections or version data whenever model profiles are incompatible.

**Neglecting to test the batch path.** Ingestion typically sends multiple chunks per request. If overrides or settings only cover single-item calls, batches may fall back to defaults and produce mismatched data.

**Setting similarity thresholds without re-evaluating.** Score distributions shift when switching tasks or models. Recalibrate thresholds and top-k on a labeled query set.

## 11. Adoption Workflow

When integrating a model supporting query/document modes into Spring AI, follow this sequence:

1. Read the model card to confirm whether the model supports asymmetric retrieval.
2. Document the exact mode, prefix, or task type needed for documents and queries.
3. Check whether the Spring AI adapter supports passing modes per role.
4. Verify which embedding path VectorStore invokes for adding a document, batching documents, and similarity search.
5. If needed, build an adapter or gateway separating document embedding from query embedding.
6. Prepare a small document set, ingest with document mode, and search with query mode.
7. Verify dimensions, metric, metadata filters, and result rankings.
8. Evaluate Recall@k, MRR, or nDCG on a representative dataset.
9. Record the embedding profile and plan re-embedding whenever changes occur.

When a model supports two modes, accurately distinguishing input roles becomes part of the data contract between EmbeddingModel and VectorStore. Explicitly managing both embedding paths lets the search system leverage the model's training while keeping indexed data compatible throughout its operational lifecycle.
