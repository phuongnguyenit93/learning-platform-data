# Choosing a Model Based on Language and Content Type to Search

## Why Embedding Selection Affects RAG Quality

In Retrieval-Augmented Generation (RAG), an embedding model converts text into vectors so the system can find passages semantically close to a question. The quality of this step directly determines which documents the language model receives. If the embedding does not represent Vietnamese, technical terminology, or source code well, the retriever may miss necessary evidence even when the documents have been fully ingested.

There is no single best embedding model for every knowledge base. A model trained mainly on general prose may perform well on conversational questions yet fail to accurately locate API names, code snippets, or domain-specific terms. A multilingual model may support Vietnamese questions and English documents, but quality across language pairs still needs verification.

With the **SPRING_AI_RAG** module, choosing an embedding model must align with real data, user languages, question phrasing, document types, and operational requirements. The goal is to select a model that retrieves the right evidence within acceptable latency, cost, storage size, and data protection constraints.

## What Does an Embedding Model Do in the Pipeline?

An embedding model takes text and produces a multi-dimensional numeric vector. Passages with similar meanings are typically trained to have close representations in vector space under a given metric. When a user asks a question, the application generates an embedding for the question and searches for the nearest document vectors in the vector store.

~~~mermaid
flowchart TD
    A[Source documents] --> B[Normalize and chunk]
    B --> C[Embedding model]
    C --> D[(Vector store)]
    Q[User question] --> E[Embedding model]
    E --> F[Query vector]
    F --> D
    D --> G[Top K matching chunks]
    G --> H[Prompt with context]
    H --> I[Chat model]
    I --> J[Grounded answer with evidence]
~~~

In a typical Spring AI setup, `VectorStore` is configured with an embedding model. When adding Documents, the vector store uses the model to embed content; when searching, it uses that model to embed the query and perform similarity search. Exact integration details depend on the vector store and provider.

An embedding is not a summary or a translation of a document. Vectors do not preserve verbatim text for the application to quote. Therefore, you must store the Document or corresponding content along with metadata in the vector store or a linked data store so the original passage can be included in the prompt and used for citations.

## Criteria for Selecting a Model

### Language Handling Capability

The model must effectively represent the languages appearing in both documents and questions. For a Vietnamese knowledge base, evaluate how well it handles:

- Diacritics, punctuation, and natural Vietnamese phrasing.
- Short questions, long questions, synonyms, and common typos.
- Proper names, product names, abbreviations, and English terms mixed into Vietnamese sentences.
- Vietnamese documents with English questions, or vice versa, if the application needs cross-lingual search.
- Text with missing Vietnamese diacritics or encoding corruption, if ingestion sources can encounter that condition.

Do not rely solely on a “multilingual” label or a provider's published language list. Test using your system's actual questions and documents. For technical Vietnamese, a multilingual model may outperform a monolingual model; in other cases, a specialized or domain-tuned model yields better results. Use an evaluation set to decide.

If documents are primarily in English while users ask in Vietnamese, test cross-lingual semantic alignment between the two languages. A model that represents each language well independently may not necessarily map Vietnamese questions and English document passages into compatible vector regions.

### Type of Content to Search

Embedding models are trained on different kinds of data. Select a model according to the content common in your knowledge base:

| Content Type | Query Characteristics | Selection Guidance |
|---|---|---|
| Business docs, guides, FAQs | Natural phrasing, meaning-based search | Multilingual text embedding model or one suited to the primary language |
| Technical and API documentation | Heavy terminology, class/method names, configs, and English terms | Model evaluated on technical text; combine with keyword search for identifiers |
| Source code | Finding functions, code snippets, implementations, or symbol relationships | Code-specialized model or model supporting both code and text |
| Logs and error messages | Short strings, error codes, stack traces, service names | Hybrid search; prioritize lexical search for exact codes and strings |
| Tables and structured data | Finding values, codes, fields, or row/column relationships | Normalize tables into labeled text; combine with structured queries or keyword search |
| Documents containing images or diagrams | Finding information inside images | OCR or description extraction; if searching images directly, use an appropriate multimodal embedding model |

A text embedding model does not inherently understand image pixels. If a PDF contains diagrams or screenshots, you need OCR, captioning, or a dedicated multimodal pipeline. OCR text can then be embedded with a text model once the content has been extracted accurately enough.

### Query and Document Handling Capability

Some models are trained for asymmetric retrieval: document text and questions play different roles. The model may require distinct instructions or prefixes for queries and passages, such as marking whether an input is a search query or a document passage.

If the provider requires specific encoding modes, follow the model's exact instructions and check whether the Spring AI integration supports that configuration. Do not add arbitrary prefixes, as doing so can distort embedding semantics. For symmetric retrieval models, the same encoding method is typically applied to both questions and documents.

Crucially, query embeddings and document embeddings must belong to the same compatible vector space. Do not use model A for indexing and model B for querying merely because both return vectors with the same dimension count. Equal dimensions do not prove two embedding spaces are directly comparable.

### Token Limits and Tokenizer Quality

Each model has its own input limit. If a chunk exceeds the limit, the provider may reject the request or truncate content. The truncated portion may be precisely the key condition, example, or conclusion.

When selecting a model, verify:

- Maximum tokens per input and batch limits.
- How the tokenizer handles Vietnamese, compound words, punctuation, code, and symbols.
- Whether the model automatically normalizes or truncates content.
- Multi-passage support in a single request and rate limits.
- Mandatory preprocessing rules of the model.

Chunk sizes should be decided alongside model limits and retrieval strategy. Do not rely solely on character counts because token counts vary by language, tokenizer, and content. A code snippet, table, or Vietnamese text may have a different token ratio than an English passage of the same character count.

### Vector Dimensions and Storage Size

Higher-dimensional vectors can increase storage size, data transfer costs, and compute resources. Lower-dimensional models can save cost, but retrieval quality must be evaluated on the same question set.

Raw vector storage can be estimated with the formula:

Raw size ≈ N × D × B

Where:

- N is the number of indexed chunks.
- D is the vector dimension count.
- B is the number of bytes per numeric element, depending on storage type.

Actual storage also includes metadata, content, ANN indexes, replicas, and vector store overhead. Check which dimension count the model returns and ensure the vector store is created with a matching dimension configuration. If the provider supports requesting custom output dimensions, verify how dimension reduction is supported and re-evaluate quality.

### Latency, Throughput, and Cost

Embeddings are invoked both during indexing and when users query. For large document repositories, initial embedding cost can be substantial; in production, query volume, batch size, and rate limits affect latency.

Consider:

- Pricing per token or per request and the cost of rebuilding the entire index.
- Throughput when batch-embedding.
- Response latency for a single user question.
- Rate limits, quotas, and retry behavior.
- Self-hosting feasibility, CPU/GPU resource consumption, and operational cost.
- Scalability as document count or user volume grows.

The cheapest model per token does not necessarily yield the lowest total cost. If lower quality forces the system to raise `topK`, call a reranker more heavily, or run multiple answer generation rounds, total cost may increase. Evaluate cost per answer that meets target quality.

### Privacy and Terms of Use

When using an external embedding service, document content and user questions may be sent to the provider. Verify data retention policies, processing locations, data usage terms, access controls, and your organization's legal or contractual requirements.

For internal documents or sensitive data, consider deploying models within controlled infrastructure. In that case, evaluate hardware capacity, model updates, endpoint security, and observability. Even when self-hosted, vectors and metadata can still leak information; access to the vector store must be controlled.

## Choosing Models for Common Scenarios

### Vietnamese Document Store and Vietnamese Questions

Start with a multilingual embedding model with clear Vietnamese support. Create a representative question set including direct questions, paraphrases, synonyms, and text missing diacritics. Evaluate whether the right passages appear in the top K.

For example, a document is titled “Quản lý vòng đời khóa API” (“API Key Lifecycle Management”) while a user asks “Làm sao thu hồi key khi nhân viên nghỉ việc?” (“How do I revoke a key when an employee leaves?”). The model needs to connect the concept of “revoking” with “key lifecycle,” even though the wording does not overlap.

### English Technical Documentation, Vietnamese User Questions

Choose a model with cross-lingual retrieval capability. The evaluation set should pair Vietnamese questions with corresponding English document passages. Specifically test Spring terminology, class names, annotations, and configuration keys, since these strings often remain in English inside Vietnamese sentences.

You can also experiment with query rewriting or translation strategies, but compare them against the original query. Automated translation can corrupt API names, versions, or nuances of the question. If both queries are used, combine and deduplicate results in a controlled manner.

### Source Code and API Documentation

If users frequently ask “Which function checks access permissions?” or “Find where `refreshToken` is called,” general-purpose text embeddings may lack precision. Test models trained for code search or combine semantic retrieval with lexical search on symbol names.

For class names, method names, packages, error codes, and constants, exact-match search is often very helpful. You can use hybrid search to combine vector scores with BM25 or full-text search scores, and rerank afterward if needed. Do not expect embeddings to solve every query containing exact identifiers.

### Logs, Error Codes, and Data Tables

Logs typically contain timestamps, IDs, exception classes, status codes, and technical strings. When a question includes a specific error code, lexical search usually yields more accurate results. Embeddings help when users describe symptoms in natural language, such as “the service refused connection after a timeout.”

For tables, preserve relationships between column names and values when converting to text. If queries need numerical comparisons or date-range filtering, query structured data rather than relying solely on embeddings.

## Evaluating Models Using Your Application's Own Data

Do not pick a model based only on a few test questions or general public benchmarks. Public benchmarks help narrow down candidates, but your real dataset reflects the language, terminology, phrasing, and relevance standards of your knowledge base.

An evaluation process can follow these steps:

1. **Sample documents:** select sources representative of your system's languages, domains, lengths, and content types.
2. **Build a question set:** collect real questions or author questions from documents, covering easy, hard, multilingual, abbreviated, and exact-match queries.
3. **Label evidence:** identify which chunks or documents genuinely answer each question; record relevance grades if possible.
4. **Hold test conditions fixed:** use the same corpus, chunking strategy, filters, `topK`, and vector store across models for a fair comparison.
5. **Compute retrieval metrics:** measure ability to locate the right documents and rank order of results.
6. **Evaluate end-to-end:** feed results into the prompt and check accuracy, groundedness, citations, and abstention when evidence is missing.
7. **Measure operations:** record embedding duration, retrieval latency, throughput, vector storage size, and cost.

Commonly used metrics:

| Metric | Meaning | Question Answered |
|---|---|---|
| Recall@K | Proportion of relevant evidence found within the top K results | Can the system find the needed documents? |
| Precision@K | Proportion of results in the top K positions that are actually relevant | Do results contain too much noise? |
| MRR | Reciprocal rank of the first relevant result, averaged over queries | How early does the first evidence appear? |
| nDCG@K | Ranking quality accounting for graded relevance | Are important results ranked higher? |
| Citation accuracy | Degree to which citations point to the right source and support statements | Can users verify the answer? |

Retrieval metrics and answer generation metrics should be analyzed separately. If the right document is not in top K, the root cause may lie in embeddings, chunking, filters, or the query. If the right document is already in context yet the answer is wrong, examine the prompt, chat model, and evidence synthesis logic.

For example, an evaluation set might contain:

| Question | Expected Evidence | Test Type |
|---|---|---|
| “How to revoke an API key?” | Section on key lifecycle management and revocation | Vietnamese, paraphrased |
| “How does token rotation work?” | Document describing token rotation | Cross-lingual retrieval |
| “Which annotation marks a configuration bean?” | Spring documentation on bean configuration | Technical terminology |
| “Where does error ORA-xxxxx appear?” | Logs or docs containing the specific error code | Exact identifier search |

The evaluation set should be versioned and updated whenever the corpus, model, or chunking changes. Avoid using only questions for which the development team already knows the answer phrased in one fixed way; that easily produces overly optimistic evaluation results compared to real-world usage.

## Integrating an Embedding Model in Spring AI

In Spring AI, applications typically configure an embedding provider via dependencies and corresponding properties. Once a provider supplies an `EmbeddingModel`, `VectorStore` can use that model to embed documents and questions. Property names, model IDs, dimensions, and options depend on the provider.

The example below illustrates adding documents and retrieving through `VectorStore`. Provider configuration is supplied externally via the environment so models can be swapped per environment or for controlled testing.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(List<Document> chunks) {
        // VectorStore uses the configured EmbeddingModel.
        vectorStore.add(chunks);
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

This example assumes `VectorStore` is already configured with an appropriate embedding model and the backend has been initialized with the matching dimension count. In real deployments, add source metadata, access-control filters, and handling for empty results. The `topK(5)` value is purely illustrative, not a universal optimum.

You can directly check the model's output dimensions when diagnosing issues:

~~~java
float[] vector = embeddingModel.embed("How to configure refresh tokens in Spring Security?");
int dimensions = vector.length;
~~~

Do not conclude a model is suitable solely because a vector has the expected length. A vector with valid data type and shape can still exhibit poor semantic quality for Vietnamese or your application's technical domain.

## What Must Stay Consistent When Changing Models

Vectors produced by a model belong to that model's embedding space. When changing the model or preprocessing, you cannot assume old vectors remain compatible.

A transition needs a plan:

- Record the model name, version, dimensions, tokenizer settings, and preprocessing used for indexing.
- Create a new index or collection for the new model to avoid mixing vectors from different spaces.
- Re-generate embeddings for all chunks from saved source content.
- Re-run retrieval and end-to-end evaluations before shifting traffic.
- Compare cost, latency, storage, and quality on the same query set.
- Cut over in a controlled manner and retain rollback capability to the old index for as long as needed.
- Delete the old index per retention policy after confirming a successful transition.

Metric configurations must also align. Cosine similarity, dot product, and Euclidean distance have different characteristics; some models require normalized vectors or recommend a specific metric. The vector store configuration must match how the model was trained and how the backend computes scores. Similarity thresholds from one model should not be copied verbatim to another because score distributions can shift.

## Common Pitfalls

**Choosing a model just because it lists many languages.** A language list does not prove quality on specialized Vietnamese documents. Measure with actual question-and-evidence pairs.

**Using different embedding models for indexing and querying.** Vectors of equal dimensionality may still not share the same space. Only use separate query/document encodings when the model was designed for it and the provider explicitly documents it.

**Using embeddings to replace exact-match search.** Error codes, IDs, class names, and method names often need lexical search or hybrid search.

**Ignoring token limits.** Truncated content prior to embedding can strip away critical answer details. Measure tokens using the model's tokenizer and adjust chunking.

**Measuring only final answer quality.** When retrieval is weak, the chat model may guess or compensate from its parametric weights. Separately evaluate Recall@K, ranking, citations, and faithfulness to sources.

**Changing the model while keeping the old index.** Old vectors may no longer be compatible. Re-embed and re-evaluate before switching.

**Overlooking re-indexing costs.** A newer model may improve quality, but the cost of embedding the entire corpus, storing a new index, and migration time must also factor into the decision.

## Key Takeaways

Choose an embedding model based on the languages of questions and documents, the content types to search, query/document handling capability, token limits, dimensions, cost, latency, and data protection requirements. For Vietnamese and technical knowledge bases, test natural phrasing, English terminology, API names, and cross-lingual queries. Use a labeled question set to compare Recall@K, ranking, citations, and answer quality; when changing models, create a new index and re-embed the corpus to ensure all vectors share the same representation space.
