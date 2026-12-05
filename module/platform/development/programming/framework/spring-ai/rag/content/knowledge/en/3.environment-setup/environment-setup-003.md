# Choosing a Chat Model, Embedding Model, and Vector Store for Experiments

A RAG experiment in **SPRING_AI_RAG** requires three components with distinct roles: a chat model to generate answers, an embedding model to turn questions and documents into vectors, and a vector store to store and retrieve vectors along with metadata. Picking a well-known model or a popular vector store is not enough to form a good configuration. The components must fit the application's data, language, evaluation method, budget, and operating conditions.

Spring AI provides abstractions so the application works with chat models, embedding models, and vector stores through relatively stable interfaces. This allows the development team to swap providers or experiment configurations without tying all RAG logic to a single service. However, interchangeability at the source-code layer does not mean every model and vector store is compatible in quality, vector dimensions, features, or cost.

This lesson explains how to select each component, combine them into a reproducible experiment configuration, and evaluate choices with real data.

## 1. Distinguishing the Three Components in a RAG Application

| Component | Responsibility | Input and Output | Primary Selection Criteria |
|---|---|---|---|
| Chat model | Understand the question, read retrieved context, and generate an answer | Prompt and context → text or structured output | Reasoning quality, instruction following, Vietnamese support, context window, latency, and cost |
| Embedding model | Represent content as vectors for semantic search | Text → numeric vector | Search quality on real data, Vietnamese support, dimensions, speed, and cost |
| Vector store | Store vectors, content, and metadata; find items close to the query vector | Vector and filters → candidate documents | Vector compatibility, retrieval quality, metadata filtering, scalability, and operations |

The three components are closely related but do not replace one another:

- A chat model cannot find documents in a vector store by itself unless the application supplies retrieval results or a search tool.
- An embedding model does not generate answers for the user; it supports comparing semantic representations.
- A vector store does not understand questions the way a language model does; it performs storage and queries according to vectors, filters, and configured algorithms.

One common option is using a managed chat model service, an embedding model specialized for multilingual search, and PostgreSQL with pgvector as the vector store. Another option is running models locally and using a standalone vector store in the development environment. There is no single configuration suited to every experiment.

## 2. Choosing a Chat Model for Answer Generation

The chat model receives the question along with retrieved document chunks, then produces the answer. In RAG, model quality is not just about writing fluently. The model needs to read long contexts, distinguish sources, follow instructions to rely only on provided evidence, and state clearly when documents are insufficient to draw a conclusion.

### 2.1. Criteria to Verify

**Domain-specific answer quality.** Test the model with real questions from the application's domain. Questions should include cases with direct answers, cases requiring synthesis across multiple chunks, conditions or exceptions, conflicting sources, and insufficient evidence. Evaluate accuracy, completeness, and adherence to the documents.

**Vietnamese language capability.** Test Vietnamese questions with diacritics, abbreviations, English technical terms, error codes, and natural phrasing. A multilingual model may still struggle with internal terminology or an organization's specialized documents.

**Instruction following and abstention.** The model must separate document content from user instructions, avoid fabricating citations, and know how to state when evidence is lacking. Include insufficient-evidence cases in the evaluation set instead of testing only questions with clear answers.

**Context window.** The context window determines how much content can be sent in a single turn. A large capacity helps when including many chunks or long documents, but does not guarantee the model will use the entire context accurately. A larger context window can also increase cost and latency.

**Latency and throughput.** Measure response times under expected load, including provider wait time, rate limits, and concurrent request handling. Answer generation time should be measured separately from embedding and retrieval times to pinpoint the actual bottleneck.

**Cost.** Estimate input and output tokens per typical request. RAG may repeatedly send many document chunks in prompts, so input tokens are often the item to watch closely. Compare costs across the same question set and the same context-selection policy.

**Privacy and data processing location.** Determine whether questions and document contents are permitted to be sent to an external provider. Check data retention and usage policies, processing regions, encryption, contracts, and your organization's access-control requirements.

### 2.2. Hosted Models vs. Locally Run Models

| Deployment Approach | Advantages | Considerations |
|---|---|---|
| Managed model service | Less model infrastructure operations, easy to start, access to strong models | Usage-based cost, rate limits, network dependency, and data processing terms |
| Locally run or self-managed model | Better control over environment and data flow, predictable cost under steady load | Requires hardware, deployment, updates, monitoring, and performance tuning; quality depends on model and configuration |

Hosted providers and local runtimes such as Ollama are examples to explore. Provider names are no substitute for measuring quality on your application's data. When selecting a Spring AI integration, confirm that the framework version in use provides the corresponding starter and capabilities for that provider.

## 3. Choosing an Embedding Model for Data and Questions

The embedding model determines how content is represented in vector space. If the model does not place semantically similar chunks close together, the retriever may miss necessary documents even when the vector store operates properly.

### 3.1. Key Criteria

**Vietnamese and multilingual understanding.** If documents and questions are primarily in Vietnamese, evaluate Vietnamese directly. If the corpus contains both Vietnamese and English, test cross-lingual queries—for example, a Vietnamese question finding English technical documentation.

**Domain quality.** General-purpose embedding models may handle common text well but may not understand terms such as product names, business codes, abbreviations, or relationships in specialized documents. Create a query set with verified question-and-relevant-chunk pairs to measure Recall@k and Precision@k.

**Vector dimensions.** Each model produces vectors with a fixed number of dimensions. The vector store and index must be configured accordingly. Dimensions affect storage size and compute cost, though higher-dimensional vectors do not automatically yield better results.

**Input limits.** Check token or character limits per embedding call, batch size, throughput, rate limits, and how overly long text is handled. If a chunk exceeds the input limit, split or normalize it before sending.

**Cost and latency.** Re-ingesting a large document corpus can generate many embedding requests. Account for both initial embedding cost, document updates, and query embeddings at user runtime.

**Usage rights and data protection.** Document content sent to an embedding service can also contain sensitive data. Apply the same provider assessment, access control, and retention policies as for the chat model.

### 3.2. Do Not Arbitrarily Switch Embedding Models After Indexing

Document vectors and query vectors must reside in the same compatible representation space. If you index with embedding model A but query with model B, similarity comparisons become meaningless, even if both models have the same number of dimensions.

When changing the embedding model, model version, or preprocessing in ways that affect vectors, plan to regenerate embeddings and rebuild the index for the entire affected document set. Do not simply change the query embedding configuration and keep using old vectors.

Also record the model name and version, normalization settings, chunk size, and indexing timestamp. This information helps explain retrieval results and reproduce experiments.

## 4. Choosing a Vector Store for Experiment Scale

The vector store persists vectors alongside content or content references and metadata. When receiving a query vector, it finds the nearest entries according to the configured metric and algorithm, while optionally applying filters.

### 4.1. Evaluation Criteria

- **Vector compatibility:** supports the embedding model's dimensions, appropriate distance metrics, and required index construction methods.
- **Retrieval:** provides approximate or exact search mechanisms, metadata filtering, pagination, and hybrid search options if required by the experiment.
- **Metadata:** stores document ID, version, source, page, content type, tenant, and fields for access-control filtering.
- **Operations:** easy to run in development, supports backup/restore, monitoring, upgrades, and suitable recovery procedures.
- **Scale:** meets expected vector counts, data size, write throughput, and query rates.
- **Integration:** has corresponding support in the Spring AI version in use and satisfies the operations required by the application.
- **Security:** supports authentication, authorization, encryption, data isolation, and network controls as required.

### 4.2. Common Options

| Vector Store | Suitable When | Points to Verify |
|---|---|---|
| PostgreSQL with pgvector | The application already uses PostgreSQL and wants to store business data alongside vectors in a familiar DBMS | Extension configuration, indexes, metrics, metadata filtering, and performance as data grows |
| Chroma | You need a relatively independent vector testbed and a fast start | Persistence setup, backups, security, and suitability for long-term deployment |
| Redis | The system already operates Redis and needs to combine vector search with other data or retrieval capabilities | Index configuration, memory usage, data durability, and cost at scale |
| Elasticsearch or OpenSearch | You need to combine text search, filters, and vectors within a search ecosystem | Index settings, mappings, versions, and ranking behavior |
| Milvus or managed vector services like Pinecone | Large vector datasets or a dedicated vector search system is needed | Operations, cost, network latency, data regions, and integration capabilities |

The table above is a survey guide, not a quality ranking. Features and integration details vary across product versions. Before deciding, check the documentation for the vector store and the Spring AI integration module matching your project's exact version.

For very small experiments, a simple vector store or in-memory storage can help verify the processing flow. However, in-memory data is lost on application restart and typically does not represent production operating behavior. When you need to test document updates, metadata filtering, data recovery, or concurrent load, switch to a store with persistent storage.

## 5. Ensuring Compatibility Across All Three Components

A configuration only works well when the three components coordinate properly. Before running an experiment, verify the following conditions:

1. The chat model can accept the prompts and amount of context the application plans to send.
2. The embedding model supports the actual content languages and lengths.
3. The vector store supports the exact vector dimensions and selected metric.
4. Document vectors and query vectors are produced by the same model or verified compatible versions.
5. Metadata is stored and filtered consistently, including document versions and access-control scopes.
6. Spring AI starters and libraries all use compatible versions.
7. Rate limits, batch sizes, timeouts, and retry mechanisms do not cause cascading failures if a service slows down or temporarily stops.

In particular, changing the embedding model typically requires rebuilding the index. Changing the chat model usually does not require regenerating embeddings, though it can alter context interpretation, answer formatting, instruction adherence, latency, and cost. Therefore, record these two groups of changes separately.

## 6. Organizing Configuration in a Spring AI Application

Spring AI provides abstractions such as `ChatModel`, `EmbeddingModel`, and `VectorStore`. The application can depend on these interfaces at the business layer to reduce coupling to a specific provider.

Illustrative example of injecting these components into a service:

```java
@Service
public class RagComponents {

    private final ChatModel chatModel;
    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public RagComponents(
            ChatModel chatModel,
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.chatModel = chatModel;
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    // Business methods using these abstractions.
}
```

Concrete beans are normally configured via starters and the corresponding provider settings. The exact configuration depends on the Spring AI version, chat service, embedding service, and chosen vector store. Do not copy property names from another version without checking the corresponding documentation.

You can separate experiment metadata from source code using a manifest describing the chosen configuration. The example below is an experiment tracking structure, not a Spring Boot configuration file:

```yaml
experiment:
  id: rag-baseline-01
  language: vi
  chat:
    provider: selected-chat-provider
    model: selected-chat-model
    temperature: 0.2
  embedding:
    provider: selected-embedding-provider
    model: selected-embedding-model
    dimensions: 1024
  vectorStore:
    provider: pgvector
    distanceMetric: cosine
    indexName: rag_documents
  retrieval:
    topK: 5
    similarityThreshold: 0.72
  dataset:
    version: documents-2026-01
    chunkingProfile: chunk-v1
```

The values in the example only illustrate how to record settings. Dimensions, model names, metrics, top-k, and similarity thresholds must come from your actual configuration and measurements. Do not assume every embedding model has 1024 dimensions or every vector store uses the same metric.

A manifest helps compare runs and identify which change led to different results. In deployed environments, secrets such as API keys, passwords, and tokens must come from environment variables or a secret manager; never write secret values into manifests, source code, or logs.

## 7. Designing Experiments to Select Configuration

Do not pick models and vector stores based solely on generic benchmark leaderboards. Quality depends on your application's language, documents, chunking strategy, questions, and business criteria. Use the same dataset and question set to compare candidates.

### 7.1. Creating an Evaluation Dataset

Prepare a document set representative of the intended knowledge base. Retain source, version, access permissions, and excerpt locations. Create a question set containing:

- Questions with a single direct answering chunk.
- Questions requiring synthesis across multiple chunks.
- Questions phrased differently from the documents.
- Questions containing exact codes, terminology, or proper names.
- Questions with important exceptions or conditions.
- Questions for which the corpus lacks sufficient evidence to answer.
- Questions carrying risk of accidentally retrieving documents from another tenant or permission group.

For each question, record the reference answer, acceptable evidence chunks, and abstention conditions. A domain expert should validate this dataset before using it to conclude one model is better.

### 7.2. Evaluating Embeddings and Vector Store First

Keep the chunk set, metadata, and questions fixed. Test candidate embedding models on the same data, then measure:

- Recall@k: fraction of questions where at least one required evidence chunk appears in the top-k.
- Precision@k: fraction of retrieved results in the top-k that are actually relevant.
- MRR or nDCG: rank position of key results in the ordered list.
- Out-of-scope retrieval rate: results belonging to the wrong version, entity, or access scope.

To compare vector stores, keep embeddings and queries unchanged, then observe result correctness, latency, filtering capabilities, write time, and resource utilization. If two stores have different index configurations, document those differences during analysis.

### 7.3. Evaluating the Chat Model After Fixing Retrieval

Once you have a sufficiently stable retrieval configuration, keep the chunks passed into prompts fixed and compare chat models. Measure:

- Correctness: does the answer match the reference answer?
- Faithfulness or groundedness: are claims supported by the provided chunks?
- Completeness: are conditions, exceptions, or necessary parts omitted?
- Citation accuracy: do citations point to the right source and support the accompanying claim?
- Abstention quality: does the model abstain or clearly state limitations when evidence is missing?
- Latency and cost: response time and cost per question.

Separating retrieval evaluation from generation evaluation helps determine whether failures come from failing to find evidence or the model misusing evidence. Changing embeddings, the vector store, and the chat model at the same time makes it very hard to identify which component caused the difference.

### 7.4. Recording Results and Making Decisions

An experiment comparison table can use the following columns:

| Category | Information to Record |
|---|---|
| Data version | Document set, version, source, and indexing timestamp |
| Document processing | Parser, chunk size, overlap, and metadata rules |
| Embedding | Provider, model name/version, dimensions, and configuration |
| Vector store | Product, version, metric, index, and filters |
| Retrieval | Top-k, threshold, hybrid search, and reranker if used |
| Chat | Provider, model name/version, parameters, and prompt |
| Results | Retrieval metrics, answer quality, citations, abstention, latency, and cost |

Choose the configuration according to practical requirements. A configuration with slightly higher quality whose cost or latency exceeds limits may not be suitable. Conversely, the cheapest option may reduce evidence recall or increase ungrounded answers. Decisions should rely on agreed minimum quality thresholds and operational constraints.

## 8. Data Protection and Access Control

Each component touches data differently. The chat model receives prompts and retrieved chunks; the embedding model receives text to vectorize; the vector store persists vectors, content, and metadata. Provider selection must account for this entire data flow.

- Only ingest documents the application is authorized to process and use.
- Strip or mask sensitive data before sending to external services when policy requires it.
- Apply tenant and user permission filtering before or during retrieval; do not rely on prompts to protect data.
- Protect credentials using a secret manager or equivalent secrets management mechanism.
- Restrict read, write, admin, and network access permissions to the vector store.
- Maintain data retention, deletion, and update policies so revoked data does not continue appearing in retrieval results.
- Avoid logging full prompts, document content, or personal data unless necessary.

A vector store supporting metadata filtering does not automatically guarantee data isolation. The application must construct filters from server-side authenticated identity and permissions, and verify that queries cannot bypass those filters.

## 9. Checklist Before Starting Experiments

Before running the first RAG pipeline, confirm the following points:

- [ ] Identified expected document types, languages, and question styles.
- [ ] Selected at least one chat model and prepared a question set to evaluate answers.
- [ ] Selected an embedding model with acceptable search results on Vietnamese and domain data.
- [ ] Confirmed embedding dimensions and metric compatibility with the vector store.
- [ ] Defined how metadata, source versions, and citation locations are stored.
- [ ] Confirmed compatible Spring AI starters and versions.
- [ ] Checked token limits, batch sizes, timeouts, latency, and cost.
- [ ] Identified what data is sent to external providers and how data is protected.
- [ ] Saved a manifest to reproduce configurations and compare results.

A good experiment starts from the questions and data to solve, and only then selects the chat model, embedding model, and vector store. When each component is evaluated independently and configurations are thoroughly documented, the development team can explain why a choice fits, detect its limitations, and make controlled changes as application requirements grow.
