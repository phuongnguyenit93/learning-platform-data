# Same Dimensions Are Not Enough to Guarantee the Same Representation Space

Two embedding models can both produce 768-dimensional vectors, yet their vectors still cannot be interchanged within the same search operation. Dimension count only tells you the length of a vector. It says nothing about what each coordinate represents, how geometric relationships between vectors were learned, or what kinds of text the model was trained to compare.

In a Retrieval-Augmented Generation (RAG) application with Spring AI, this directly affects document ingestion and querying. If document chunks are encoded with one model while questions are encoded with another, `VectorStore` may still accept two vectors of the same size and compute cosine or distance metrics. Those numeric results carry no reliable semantic meaning if the two models do not share a compatible representation space.

Therefore, when designing a pipeline, you must manage an **embedding contract** covering model identity, version, preprocessing, encoding modes for documents and queries, dimensions, and vector configuration. Checking vector size alone is not enough.

## What Does Dimension Tell You?

An embedding represents a text passage as a vector of real numbers. If a model produces a vector with 768 elements, we say the embedding has 768 dimensions. That vector is a point in the mathematical space \(\mathbb{R}^{768}\).

Dimensions determine the structural shape of a vector:

- Two 768-dimensional vectors can be stored in the same vector column of size 768.
- Calculations such as dot product, cosine similarity, or Euclidean distance can be carried out mathematically.
- A vector database can validate that input data has the exact number of elements expected by the schema.

These checks only prove that a vector has a valid shape for computation. They do not prove that two vectors generated from different models can be compared meaningfully.

For instance, model A and model B both produce 768-dimensional vectors. Model A might have learned to place customer support questions close to corresponding answer passages. Model B might have learned a different space to distinguish news article topics. The 120th coordinate in both models does not mean the same feature. Directions and distances learned in each space can also differ.

Imagine two maps that both use a 768-coordinate grid but are drawn in two independent reference systems. A location having coordinates (x, y) on the first map does not mean similar coordinates on the second map point to the same place. The same applies to embeddings: equal dimensionality does not create a shared semantic coordinate system.

## How Is a Representation Space Formed?

An embedding model learns to map text into vectors through its architecture, data, and training objective. Together, these factors determine the geometry of the space:

| Factor | Impact on Embedding |
|---|---|
| Model architecture and weights | Determines how tokens become representations and how they are aggregated into a final vector |
| Training data | Shapes the semantic relationships the model learns |
| Training objective | Dictates which pairs of texts should be close together or far apart |
| Tokenizer | Determines how text is split into tokens |
| Pooling and output processing | Determines how token representations are combined into a single representative vector |
| Vector normalization | Can change vector length and affect how similarity is computed |
| Instructions or task mode | Can cause the same text to be encoded in a query or document role |
| Deployment version and configuration | Can alter vectors even when service name and dimensions remain unchanged |

Two models with the same dimensionality that were trained independently usually produce two different coordinate systems. Even if they were trained on the same type of data, that does not automatically guarantee vector compatibility. They must be intentionally trained or aligned to share a single representation space.

### Symmetric Models and Asymmetric Models

Some models use the same encoding method for query text and document text. Other models are trained for two distinct roles: a query encoder for questions and a document/passage encoder for searchable content. The two encoders may have different input configurations while being trained so that query and document vectors live in the same compatible space.

With an asymmetric model, do not arbitrarily use the document encoder for questions or the query encoder for documents. Follow the model card or provider guidance, including prefixes, instructions, task types, and corresponding invocation patterns. Both modes may produce vectors of the same dimensionality yet carry incompatible meanings if used in the wrong role.

This does not mean every case requires calling the exact same endpoint in the exact same way. A jointly trained query/document encoder pair is valid. What must be ensured is that they belong to the same embedding design verified to be compatible.

## Why Does Mixing Same-Dimension Embeddings Cause Failures?

Suppose documents are encoded with model A and the vectors are saved in `VectorStore`. When a user asks a question, the application uses model B to encode the question. Both vectors have 768 elements, so the vector database reports no size error. However, the distance calculation is comparing two points belonging to two different coordinate systems.

```mermaid
flowchart TD
    D["Document chunk"] --> A["Embedding model A"]
    A --> VA["768-dim vector in space A"]
    VA --> DB["VectorStore"]
    Q["Question"] --> B["Embedding model B"]
    B --> VB["768-dim vector in space B"]
    VB --> S["Compute similarity against stored vectors"]
    DB --> S
    S --> R["Rankings may be wrong despite valid dimensions"]
```

The consequences can be subtle:

- There is no dimension mismatch error because element counts match.
- Queries still return results and scores, making the pipeline look healthy.
- Relevant chunks may rank low while unrelated chunks surface at the top.
- Similarity thresholds calibrated for model A may no longer fit scores from model B.
- Answer quality drops even though `ChatModel` and the prompt did not change.

This is a semantic compatibility failure, not a vector structure error. Increasing `topK`, tweaking prompts, or swapping the chat model may mask symptoms without restoring the true relationship between query vectors and document vectors.

## What to Check Beyond Model Name and Dimensions

Do not store just a string like `embedding-768` and treat it as a complete identifier. The following settings can also alter the vector space or distribution:

| Scenario | Why It Matters | How to Manage |
|---|---|---|
| Two different models with 768 dimensions | Different weights and training objectives | Do not mix vectors without verified compatibility |
| Same model family but different version | A newer version may alter weights or processing | Record model revision and test before migrating |
| Same model but different tokenizer or preprocessing | Tokenized input and actual text differ | Version the normalization pipeline and tokenizer if configurable |
| Wrong query/document mode used | Both roles are trained under different instructions | Use exact encoder, prefix, or task type per model docs |
| Different pooling or normalization | Final vectors can have different geometry and distributions | Pin and record output configuration |
| Dimension reduction via truncation | Truncated vectors share the same size but retain different information | Treat as a new embedding configuration and re-evaluate |
| Changed search metric | Same vectors yield different rankings | Pick the metric recommended for how the model should be used |
| Model provider silently updates deployment | Endpoint name may stay the same while underlying model changes | Track revision or deployment date and run compatibility checks |

Some models support reducing output dimensions. This is a feature specifically designed into training or deployment, but you should not arbitrarily truncate vectors to make two models match in size. Truncation is only meaningful when the model and provider confirm that usage; it does not turn two independent spaces into one.

## Embedding Contract for Spring AI Applications

In Spring AI, `EmbeddingModel` provides an abstraction so applications generate vectors without coupling business logic to a specific SDK. `VectorStore` typically works with a configured embedding model to encode content when adding documents and encode queries when searching. Exact configuration depends on the vector store and integration setup.

Applications should define an embedding version descriptor for each index. For example:

```java
public record EmbeddingSpaceDescriptor(
        String provider,
        String model,
        String modelRevision,
        int dimensions,
        String documentTask,
        String queryTask,
        String preprocessingVersion,
        String normalization,
        String indexVersion
) {}
```

A sample descriptor might record:

```java
EmbeddingSpaceDescriptor descriptor = new EmbeddingSpaceDescriptor(
        "provider-x",
        "retrieval-embed",
        "revision-2025-10",
        768,
        "passage",
        "query",
        "text-normalization-v2",
        "l2-normalized",
        "knowledge-index-v4"
);
```

This is an application-defined configuration management structure, not a mandatory Spring AI class. Specific values should come from deployment configuration and model documentation. You can store the descriptor in index configuration or an internal registry; `Document` metadata can also carry `embeddingSpaceId` for traceability when needed. Do not rely solely on per-chunk metadata to determine the active model, since an index may hold multiple batches ingested at different times.

### Using the Same Space for Ingestion and Querying

With a symmetric embedding model, a straightforward flow can use the same `EmbeddingModel` bean for both documents and questions:

```java
float[] documentVector = embeddingModel.embed(
        "Admin accounts must enable multi-factor authentication."
);

float[] queryVector = embeddingModel.embed(
        "Which accounts must enable MFA?"
);
```

Both vectors above are generated by the same model and configuration. In applications using a `VectorStore` integrated with an `EmbeddingModel`, you normally do not manually generate vectors and call them directly like in this example; the vector store handles embedding according to its configuration.

With an asymmetric model, you must use the exact pair of jointly trained roles. Illustrative structure:

```java
float[] documentVector = documentEmbeddingModel.embed(documentText);
float[] queryVector = queryEmbeddingModel.embed(question);
```

The two bean names only describe their roles. They must be an encoder pair confirmed by the provider or model card to be compatible within the same space. If `documentEmbeddingModel` and `queryEmbeddingModel` are two independent models that merely happen to share the same dimension count, this call pattern is still wrong.

For pipelines where `VectorStore` performs embeddings automatically, verify how the implementation lets you specify the query encoder and document encoder. If the abstraction or adapter being used supports only a single `EmbeddingModel`, confirm whether the model supports the same encoding for both input types. Never assume you can swap any arbitrary model into the bean without re-indexing.

## Vector Storage and Compatibility Control

Vector databases usually validate dimensions because that is a structural requirement for storing and computing distances. Some systems also store the metric, index name, or schema. However, a vector database does not necessarily know which model created a vector, which model revision was used, or whether a query encoder is compatible with a document encoder.

Consequently, the application must manage metadata outside the vector schema:

- A unique embedding space ID, such as `support-search-v4`.
- Explicit provider, model, and revision or deployment.
- Dimensions and metric.
- Preprocessing method, tokenizer, or normalization pipeline version.
- Document/query role and prefix or task instruction.
- Normalization rules and output parameters.
- Index version along with data creation timestamp.

Before writing new vectors to an index, confirm that the ingestion batch descriptor is compatible with the index descriptor. Before querying, confirm that the query encoder configuration belongs to the same contract. If mismatched, reject the query or route to the matching index instead of silently mixing vectors.

A dimension check is still useful:

```java
if (documentVector.length != expectedDimensions) {
    throw new IllegalStateException(
            "Embedding dimension does not match the index schema"
    );
}
```

This check catches size errors, but it will not catch two models that both produce 768 dimensions. Therefore, it must go hand in hand with descriptor validation and version management procedures.

## When Can Vectors from Two Different Models Be Used Together?

Different embedding spaces are not always impossible to combine. There are architectures trained so different encoders map into a shared space, such as dual-encoder models using a query encoder and a passage encoder trained together. Some systems also use transformations or alignment models to project vectors between two spaces.

However, doing so requires clear technical evidence:

1. Model documentation or the training procedure confirms that the encoders share a space or have a learned mapping.
2. Vectors are generated with the proper role and exact instructions.
3. The similarity metric is designed for that encoder pair.
4. Real evaluation sets confirm retrieval quality meets targets.

Compatibility cannot be inferred merely from two models having the same dimensions, same provider, same model family name, or both being trained on Vietnamese data. Nor should you arbitrarily rotate, normalize, or transform vectors with an ad-hoc operation to make them “look similar”; transformations are only valid if defined and verified for that specific alignment objective.

## Changing Embedding Models: How Should You Re-Index?

When changing models, revisions, or configurations that alter the representation space, treat it as a new index version. Do not overwrite a portion of old data with new vectors in the same index and continue querying as if all vectors were compatible.

A controlled migration process includes these steps:

1. **Lock the new contract.** Record the planned model, revision, dimensions, task mode, preprocessing, normalization, and metric.
2. **Create a new index.** Give it a distinct name or version so new vectors do not mix with old vectors.
3. **Reprocess documents.** Read sources, normalize, chunk per the chosen policy, and re-generate embeddings with the new configuration.
4. **Verify integrity.** Cross-check document/chunk counts, IDs, metadata, dimensions, and ingestion errors.
5. **Evaluate retrieval.** Run the benchmark query set, measure Recall@K, MRR, or nDCG, and manually inspect critical queries.
6. **Evaluate RAG answers.** Check accuracy, grounding, citations, abstention rate when evidence is missing, latency, and cost.
7. **Controlled cutover.** Run shadow traffic or parallel comparison, then shift traffic once predefined criteria are met.
8. **Keep a fallback option.** Retain the old index during an observation window so you can roll back if quality or operations degrade.

```mermaid
flowchart TD
    A["Current index: space A"] --> B["Create new index: space B"]
    S["Authoritative document source"] --> C["Parse and chunk"]
    C --> D["Embed with model B"]
    D --> B
    Q["Evaluation query set"] --> E["Query index A and index B"]
    A --> E
    B --> E
    E --> F["Compare retrieval, citation, answer quality"]
    F --> G{"Meets criteria?"}
    G -- "No" --> H["Adjust or keep index A"]
    G -- "Yes" --> I["Shift traffic to index B"]
    I --> J["Monitor and keep rollback path"]
```

If the document corpus is large, you can ingest in batches and track progress. During the transition phase, every request must be routed to the matching index and matching query encoder. Never send space B query vectors into index A just because both share the same dimensions.

## Evaluating Compatibility with Data

Compatibility must be verified at two layers: whether vectors comply with the technical contract and whether retrieval meets business goals.

### Technical Checks

- Do the actual model and revision match the declared descriptor?
- Do the document encoder and query encoder belong to the same verified design?
- Do dimensions, data type, normalization, and metric match the index configuration?
- Are preprocessing, tokenizer, prefixes, and task instructions consistent?
- Does the ingestion batch mix vectors from multiple spaces?
- Are any documents or chunks missing embedding version metadata?

### Quality Checks

Build a labeled, representative query set where each question maps to one or more relevant documents/chunks. Compare embedding versions on the same data and under the same criteria:

| Metric | Meaning |
|---|---|
| Recall@K | Proportion of relevant evidence appearing in top-K results |
| Precision@K | Proportion of results within K that are actually relevant |
| MRR | Position of the first relevant result |
| nDCG | Ranking quality accounting for relevance grades |
| Grounded answer rate | Proportion of answers supported by retrieved evidence |
| Citation accuracy | Proportion of cited sources that actually support claims |
| Latency and cost | Impact of embedding and retrieval configuration on operations |

Do not choose a model merely because it has fewer dimensions or seemingly higher similarity scores. Scores across two different models are not necessarily on the same scale. Comparing with labeled sets and business outcomes reveals which model fits your dataset and query types.

The evaluation set should include questions phrased differently from documents, abbreviations, proper names, identifiers, multilingual queries, queries requiring synthesis across multiple chunks, and questions with no evidence in the store. If the system serves multiple tenants or permission levels, also verify that filters do not leak out-of-scope data.

## Common Misconceptions

| Claim | Reality |
|---|---|
| Same 768 dimensions means vectors are comparable | Equal dimensions only guarantee shape; the same space or an aligned encoder pair is required |
| Same provider means embeddings are compatible | A single provider may release multiple distinct models and vector spaces |
| Same model name means vectors never change | Deployments may receive updated revisions or backend configuration changes |
| Vector database checked dimensions so data is safe | Dimension checks do not detect semantic space mismatches |
| Can use model A for documents and model B for queries if dimensions match | Only valid when the two encoders were designed/trained to share a space |
| Just swapping the `EmbeddingModel` bean is enough | The old index still holds vectors from the prior space; re-embedding and a new index are usually required |
| High scores prove models are compatible | Scores are still computed across incompatible spaces and can create false confidence |

## Pre-Production Checklist for Embeddings

- Specify the exact model, revision, or deployment—do not record dimensions alone.
- Clearly define encoders and instructions used for both documents and questions.
- Record preprocessing version, tokenizer if configurable, pooling, and normalization.
- Attach the descriptor to the index and track ingested batches.
- Validate dimensions to catch structural errors, and validate contracts to catch compatibility errors.
- Do not mix vectors from unverified spaces in the same index.
- Evaluate retrieval and answers on a labeled query set before switching versions.
- Re-index in a controlled manner when changing models or configurations that alter the space.
- Monitor quality, citations, latency, and cost after cutover.

In Spring AI RAG, dimensionality is a necessary technical property of vectors, whereas the representation space is the semantic contract that determines whether comparisons are meaningful. By clearly managing the model, version, encoder roles, and preprocessing configuration, development teams avoid silent errors caused by mixing incompatible vectors and can change embedding models while keeping retrieval quality under control.
