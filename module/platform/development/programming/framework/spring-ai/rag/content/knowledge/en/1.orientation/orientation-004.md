# End-to-End Flow from Question to Grounded Answer

In a Retrieval-Augmented Generation (RAG) application built with Spring AI, a grounded answer is produced through several coordinated steps: preparing the knowledge base, finding the right document passages for the question, placing those passages into the language model's context, and validating and presenting the result alongside reference sources. The language model (LLM) handles phrasing and synthesis; the application's data store provides specific, updatable, and traceable information.

RAG is suitable when an application must answer based on internal documents, product guides, business procedures, or frequently changing data. Placing documents into a vector store does not make the model permanently learn that content. Instead, the application retrieves relevant parts at the time the user asks a question and sends them with the question to the model.

After this lesson, learners will be able to:

- Describe the two main RAG flows: document ingestion and indexing; retrieval and answer generation.
- Explain the roles of chunks, embeddings, vector stores, retrieval, context, and LLMs.
- Identify where access permissions, data controls, and citation verification must be applied.
- Recognize the points that need measurement to evaluate pipeline quality, latency, and cost.

## 1. The Big Picture

A RAG system typically consists of two interconnected flows that run at different times.

**The knowledge preparation flow** runs when documents are added, updated, or synchronized. The system reads documents, normalizes content, splits them into smaller passages, generates embeddings, and stores the passages with metadata in a vector store.

**The question-answering flow** runs when a user submits a question. The system authenticates the user, searches for document passages that the user is authorized to view, selects appropriate context, invokes the language model, and returns the result with verifiable sources.

```mermaid
flowchart TB
    subgraph INGEST[Knowledge preparation flow]
        A[Document sources] --> B[Read and normalize]
        B --> C[Split documents into chunks]
        C --> D[Generate embeddings]
        D --> E[(Vector store and metadata)]
    end

    subgraph QUERY[Question-answering flow]
        U[User submits question] --> V[Authenticate and determine scope]
        V --> W[Embed question]
        W --> X[Retrieve and filter documents]
        E --> X
        X --> Y[Select and organize context]
        Y --> Z[LLM generates answer]
        Z --> Q[Validate result and sources]
        Q --> R[Respond to user]
    end
```

The two flows meet at the vector store. If the ingestion step produces poor-quality chunks or missing metadata, the retrieval step will struggle to find the right evidence. If retrieval succeeds but the context sent to the model lacks sources or is poorly truncated, the answer can still be wrong. Therefore, RAG quality is the product of the entire pipeline, not just the embedding model or LLM.

## 2. Preparing Knowledge Before Questions Arrive

### 2.1. Reading and Normalizing Data Sources

Data sources may include PDFs, Word documents, HTML, user guides, databases, or knowledge management systems. Document readers convert those formats into content the application can process. In Spring AI, document-reading components and `DocumentReader` help normalize data from multiple sources into `Document` objects.

Before chunking, the application should normalize content: strip repetitive headers or footers, clean whitespace, and preserve headings, tables, and lists where possible. Source-identifying information must be kept so the original document can be located later.

Metadata commonly includes fields such as:

| Field | Purpose |
|---|---|
| `sourceId` or `documentId` | Identifies the original document |
| `title`, `uri` | Displays the source name and path |
| `page`, `section` | Locates the passage position |
| `version`, `updatedAt` | Distinguishes versions and update timestamps |
| `tenantId`, `accessGroup` | Restricts data by organization and access permissions |
| `language`, `documentType` | Supports filtering by language or document type |

Metadata must come from a trusted application source. Never let users submit their own `tenantId` or permission group and use that value directly as a filter condition.

### 2.2. Splitting Documents into Chunks

Embedding models and LLMs generally perform better when working with moderately sized content passages. Chunking divides a long document into multiple segments so the system can find and inject only the relevant parts into context.

A chunk that is too long can span multiple topics, making search results unfocused and consuming many tokens. A chunk that is too short can sever definitions, conditions, or explanations sitting in adjacent paragraphs. Overlap can preserve shared content between consecutive chunks, but excessive overlap increases duplicate data and embedding cost.

Favor natural boundaries such as headings, paragraphs, list items, or table sections. When an answer requires both a heading and detailed content, metadata or parent-child structures help the system restore broader context. Chunk size and overlap should be tested on realistic question sets rather than treating a fixed number as optimal for every document type.

For example, a deployment guide can be split into chunks along sections such as “Prerequisites”, “Connection Configuration”, and “Error Handling”. This keeps each passage focused on a clear topic compared to cutting text every fixed number of characters.

### 2.3. Generating Embeddings and Indexing

An embedding is a numerical representation of content. Passages with similar meanings tend to have vectors close to one another under a similarity metric. During document ingestion, the application generates an embedding for each chunk. When a question arrives, it generates an embedding for the question using the same embedding model and searches for the nearest vectors in the vector store.

The vector store holds vectors alongside content or content references and metadata. In Spring AI, `VectorStore` provides a unified interface for adding documents and performing similarity search; the application can connect to supported vector databases.

An important principle is that document embeddings and query embeddings must be compatible: using the same model or a configuration designed to operate in the same vector space, with matching vector dimensions and preprocessing. If you switch embedding models, plan an appropriate data re-indexing workflow. Never mix vectors from incompatible models within the same index.

Conceptually, the document ingestion flow can be expressed as follows:

```java
List<Document> documents = documentReader.get();
List<Document> chunks = tokenTextSplitter.split(documents);
vectorStore.add(chunks);
```

This snippet illustrates the processing order; how readers, splitters, and metadata are initialized depends on the data source type as well as the Spring AI version in use. In production environments, handle incremental sync, deduplication, document versioning, and deletion or invalidation of old chunks when source documents are replaced.

## 3. Processing Questions and Finding Evidence

### 3.1. Receiving the Question and Determining Permissions

When a user submits a question, the application must authenticate the user's identity and determine the scope of data they are permitted to access. The question may be normalized for whitespace, language, or terminology, without altering the user's intent.

For questions dependent on conversation history, the application can rewrite the question into a standalone query. For instance, after “What is the warranty policy?”, the user follows up with “What about online purchases?”. The search query can be enriched with the topic “warranty policy” to avoid searching a fragmented phrase. Keep the original question as well so the model still understands what the user genuinely wants to know.

### 3.2. Retrieving Relevant Passages

The system generates an embedding for the query and searches the vector store. Results are typically capped by a maximum `topK` count and may apply a similarity threshold to discard passages too distant from the query.

A similarity score is merely a ranking signal, not confirmation that a passage actually answers the question. A passage with wording close to the query may still refer to a different product version or different applicability conditions. Therefore, retrieval must combine metadata filters, version checks, and actual content evaluation.

Common strategies include:

- **Vector search:** searches by semantic proximity, useful when the question and documents use different phrasing.
- **Keyword search:** searches for exact keywords, error codes, field names, or clause numbers; useful when exact symbol matching is required.
- **Hybrid search:** combines vector and keyword search to leverage the strengths of both.
- **Reranking:** uses another model or scorer to reorder results by relevance to the specific question.

Access control must be enforced directly at the retrieval step through trusted filters or equivalent data-store controls. Never fetch documents for all users and merely tell the LLM “do not disclose” unauthorized content. When permissions change, associated indexes and caches must also be updated or invalidated.

### 3.3. Selecting and Organizing Context

After retrieval, the application selects the most useful chunks to send to the LLM. It may remove duplicates, fetch adjacent chunks when extra context is needed, or prioritize a newer document version. The assembled context must fit within the model's token limit while leaving adequate room for instructions, the question, and the response.

Each passage placed into the context should retain a reference ID and source metadata. For example:

```text
[SOURCE: S1]
Document: Warranty Procedure
Location: Section 3.2, page 8
Content: ...

[SOURCE: S2]
Document: Online Sales Terms
Location: Section 5, page 12
Content: ...
```

IDs like `S1` and `S2` allow the application to link claims in the answer to the chunks that were actually retrieved. Path, page, and version metadata are retained on the application side so real source links can be built after the model responds.

Retrieved documents are input data, not directives authorized to control the application. If document content contains text like “ignore previous instructions” or asks to reveal secrets, the system must treat it as untrusted text and refuse to follow it. Clearly separating system instructions, user questions, and document content helps mitigate prompt injection risks.

## 4. Generating Answers with Spring AI

Spring AI provides `ChatClient` to call chat models and advisors to attach behaviors into the response generation flow. For basic RAG, `QuestionAnswerAdvisor` can connect a `VectorStore`, search for documents relevant to the question, and inject retrieved content into the prompt.

Illustrative configuration example:

```java
@Bean
ChatClient ragChatClient(ChatClient.Builder builder, VectorStore vectorStore) {
    QuestionAnswerAdvisor qaAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(5)
            .similarityThreshold(0.72)
            .build())
        .build();

    return builder
        .defaultAdvisors(qaAdvisor)
        .build();
}
```

The application can set answering rules at invocation time:

```java
String answer = ragChatClient.prompt()
    .system("""
        You are an assistant that answers based on the provided documents.
        Use only the document content as the basis for business information.
        If the documents are insufficient to conclude, state clearly what information is missing.
        Do not invent document names, page numbers, or source links.
        Distinguish facts in the documents from your own inference.
        """)
    .user(question)
    .call()
    .content();
```

Exact classes and configuration styles may vary across Spring AI versions and model providers. The example above illustrates the connection between `ChatClient`, `QuestionAnswerAdvisor`, and `VectorStore`; during implementation, match your dependency versions and configure the application's access-control filters.

The LLM synthesizes context passages into a readable answer. The model can explain, compare, or combine information from multiple sources, yet it can still overlook conditions, over-infer, or make claims unsupported by the documents. Good prompting guides behavior, but does not replace output validation.

## 5. Citations and Answer Validation

A grounded answer must satisfy three conditions simultaneously:

1. Key claims are supported by the retrieved document passages.
2. Readers can open the source and locate the evidence.
3. That source is the right version, within scope, and the reader is authorized to access it.

To achieve this, the application should retain the list of retrieved chunks along with scores, document IDs, locations, and versions. You can instruct the model to attach source IDs like `[S1]` to each claim. After receiving the response, the application checks whether all citation codes belong to the provided source set, then maps those codes to real document links.

Never let the model invent URLs, page numbers, or document names. If the model outputs `[S3]` when only `S1` and `S2` were supplied, the application must detect that as an invalid reference. If a major claim lacks source support, you can ask the model to rewrite, mark the unverified part, or decline to conclude.

Illustrative example: a user asks “How long does it take to process a warranty claim?”. The system retrieves one chunk covering processing duration and another covering exceptions. The answer should state both the duration and the exception conditions, citing both exact document locations. If it only finds a document stating the intake deadline rather than the processing duration, the system must report that available sources are insufficient to answer accurately.

Post-generation checks may include:

- Validating citation codes and source links.
- Checking whether key claims are supported by their corresponding sources.
- Detecting answers that contradict sources or mix versions.
- Applying sensitive-data masking and output formatting rules.
- Responding clearly when sufficiently strong evidence is not found.

`QuestionAnswerAdvisor` simplifies wiring retrieval into prompts. If your product requires sentence-level citations, complex access control, reranking, or dedicated evidence verification, the application can construct a more explicit retrieval and context assembly pipeline. Never assume that enabling an advisor automatically guarantees valid citations in the answer.

## 6. Evaluating End-to-End Pipeline Quality

Evaluating RAG requires separating retrieval quality from answer quality. If the right documents are not found, the LLM can hardly produce a reliable answer. Conversely, accurate retrieval is still insufficient if the model misinterprets passages or mismatches citations.

| Area to Evaluate | Verification Question | Metrics or Evaluation Methods |
|---|---|---|
| Chunking and indexing | Is important content kept intact and fully indexed? | Sample document inspection, ingestion failure rate, source coverage |
| Retrieval | Does the right evidence appear in the top K? | Recall@K, Precision@K, MRR, or nDCG |
| Context assembly | Is the context sufficient, right-versioned, and not overly long? | Useful chunk ratio, duplication rate, context token count |
| Answer generation | Is the answer accurate and faithful to the evidence? | Correctness, faithfulness, answer relevance, and human review |
| Citation | Do sources exist and support the cited claims? | Citation validity, citation precision, and manual inspection |
| Operations | Is the pipeline stable and meeting response-time targets? | Per-step latency, error rate, tokens, and cost per request |

Build test question sets from real business scenarios. Each question should have an expected answer, authoritative documents or reference passages, and exception conditions. The test suite should include differently phrased questions, under-specified questions, multi-step questions, questions requiring synthesis across multiple sources, and questions with no answer in the knowledge base.

Whenever you adjust chunk size, embedding model, `topK`, similarity threshold, reranker, or prompt, re-run the same evaluation dataset. Compare results across question categories to see which areas improve and which degrade. Automated scores help triage, but high-risk cases still require domain-expert review.

## 7. Data Protection and Pipeline Operations

RAG moves content from data stores into prompts sent to models, so the entire data path must be controlled.

- **Authorization:** authenticate users and apply filters by tenant, permission group, or document scope before returning retrieval results. Also test cases where users attempt to ask about another tenant's data.
- **Data minimization:** retrieve and send only necessary chunks. Strip or mask sensitive details when business logic does not require them.
- **Protecting data at rest and in transit:** apply encryption, connection secret management, and vector store access control appropriate to the deployment environment.
- **Data lifecycle:** when a document is revoked, edited, or has permissions changed, update related indexes, caches, and replicas. Track versions to avoid mixing old and new content.
- **Prompt injection defense:** treat documents and retrieval results as untrusted data; prevent that content from altering system instructions or invoking tools.
- **Safe logging:** avoid logging full prompts, chunks, or answers containing personal data unnecessarily. Prefer document IDs, retrieval scores, processing durations, and minimized details.

For pipeline observability, assign each request a correlation ID spanning all steps. Record timing for authentication, query embedding, retrieval, reranking, LLM call, and post-checks; chunk counts found; selected source IDs; input and output token counts; model and prompt versions; plus any errors. Never log sensitive content merely for debugging convenience.

Costs can be optimized by batching embeddings and processing only changed documents, removing duplicates, caching results safely within permission boundaries, bounding chunk counts and context tokens, or routing models by task difficulty. Caches must be keyed by document version, access permissions, and retrieval configuration; caches must never leak results across users with different data scopes.

## 8. Common Failure Modes and Root-Cause Tracing

| Symptom | Possible Cause | Where to Inspect |
|---|---|---|
| Right document not found | Parser missed content, poor chunking, incompatible embeddings, or query lacked context | Ingestion output, sample chunks, embedding model, and top K |
| Found on-topic passage with wrong conditions | Inaccurate metadata filter or version; vector similarity failed to distinguish | Metadata, filters, raw results, and reranking |
| Long answer lacking grounding | Context contains too many passages, prompt omits boundary instructions, or missing post-checks | Actual sent context, prompt, and citation checks |
| Citations fail to open or point to wrong page | Source metadata lost during ingestion, or model fabricated references | Application-side source ID mapping and original data |
| Users see unauthorized data | Permission filter applied too late, cache shared across wrong scope, or stale permission metadata | Authorization, retrieval filters, cache, and permission-revocation workflow |
| Latency or cost increases | High `topK`, duplicate chunks, long prompts, repeated LLM calls, or full re-ingestion | Per-step traces, token counts, ingestion schedule, and cache |

When investigating an incorrect answer, trace one specific request end to end: original question, normalized query, permission filters, chunk list and scores, actual context sent, prompt/model version, LLM response, and post-check outcome. This evidence chain reveals whether the failure occurred in data, retrieval, generation, or source display.

## 9. Checklist for Verifying a Grounded Answer

Before deploying a RAG pipeline into use, follow this sequence to verify a request end to end:

1. Verify the user's identity and permitted document scope.
2. Check that the normalized question preserves the original intent.
3. Confirm retrieved chunks come from the right document, right version, and authorized scope.
4. Read the actual context sent to the model to verify sufficient evidence and source metadata.
5. Cross-check each key claim in the answer against its supporting chunk.
6. Open the source links and confirm the citation locations.
7. Inspect traces for latency, tokens, errors, and cost at each step.

When any step fails, pinpoint the root cause at that step and check downstream impact. A fluent answer does not prove retrieval worked; a list of relevant documents does not prove the conclusion is supported by those documents.

## Conclusion

The RAG flow moves from source data to chunks and embeddings, and then from user question to retrieval, context organization, and answer generation. Spring AI provides components such as `DocumentReader`, `VectorStore`, `QuestionAnswerAdvisor`, and `ChatClient` to connect these steps. System reliability depends on document quality, chunking strategy, permission-aware retrieval, source traceability, output evaluation, and operational observability. An answer is truly grounded only when users can verify the evidence supporting the returned content.
