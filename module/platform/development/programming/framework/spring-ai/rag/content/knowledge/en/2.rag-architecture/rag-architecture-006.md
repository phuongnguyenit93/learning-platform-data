# Distinguishing Naive RAG, Advanced RAG, and Modular RAG

Retrieval-Augmented Generation (RAG) combines external knowledge retrieval with a large language model (LLM). Instead of relying solely on knowledge learned during training, the application finds relevant content from managed data sources, supplies it as context, and instructs the model to generate an evidence-based answer.

In Spring AI, an application can connect embedding models, vector stores, and chat models through abstractions such as `EmbeddingModel`, `VectorStore`, `Document`, and `ChatClient`. However, simply using these components does not automatically settle the RAG architecture. The engineering team still must choose how to retrieve, orchestrate steps, enforce permissions, manage citations, and evaluate quality.

The three terms **Naive RAG** (basic RAG), **Advanced RAG**, and **Modular RAG** describe three ways of organizing and evolving a solution. They are useful for picking an appropriate level of complexity, rather than representing three rigid technical standards. In particular, "advanced" describes the techniques and capabilities of the pipeline, whereas "modular" describes how components are decomposed and orchestrated. A system can be both advanced and modular; conversely, a modular system might only implement basic RAG.

## 1. Naive RAG: One Retrieval Flow Then Answer Generation

Naive RAG typically uses a linear pipeline:

1. Receive the user's question.
2. Convert the question into an embedding.
3. Search for the nearest chunks in the vector store.
4. Combine the found chunks into the prompt alongside the question.
5. Call the LLM to generate an answer.

Documents are prepared ahead of time by extracting text, splitting into chunks, generating embeddings, and storing them with metadata. When a question arrives, the application executes retrieval against that index.

```mermaid
flowchart TD
    A[Question] --> B[Query embedding]
    B --> C[Vector search]
    D[(Vector store)] --> C
    C --> E[Select top K chunks]
    E --> F[Assemble context and prompt]
    F --> G[LLM]
    G --> H[Answer]
```

### Characteristics

- Simple to understand, implement, and observe.
- Typically uses a single query, a single search, and a single answer-generation call.
- Fits relatively uniform knowledge bases, direct questions, and uncomplicated retrieval requirements.
- Having few intermediate steps keeps latency and cost lower than multi-stage pipelines.

For example, an internal procedure Q&A application might fetch the five nearest chunks for a question, insert them into the prompt, and ask the model to answer with source tags. With a small document set, clear content, and steady question patterns, this approach can work well.

### Example with Spring AI

The following snippet illustrates the core flow: retrieving relevant `Document` items and passing the content to `ChatClient`.

```java
List<Document> documents = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);

String context = documents.stream()
    .map(Document::getText)
    .collect(Collectors.joining("\n\n"));

String answer = chatClient.prompt()
    .system("Answer based on the context. If evidence is insufficient, state so clearly.")
    .user("Question: " + question + "\n\nContext:\n" + context)
    .call()
    .content();
```

This is a condensed example of the basic flow. A production application must attach source metadata, enforce access control right inside the query, apply token limits, and handle cases where no documents are found. Method names or search configuration may vary by Spring AI version and vector store adapter.

### Common Limitations

A single similarity search may fail to locate content if the question uses different wording from the documents or contains error codes or exact identifiers. Semantically close chunks may also omit definitions or conditions located in another passage. Retrieved results can mix in stale, duplicate, or out-of-scope content that the user is not authorized to view.

If the prompt receives too many chunks, the model can overlook key evidence or exceed the token budget. If answer instructions do not require citations and no output check exists, the response may sound plausible yet lack document support. These limitations are why teams consider Advanced RAG techniques.

## 2. Advanced RAG: Improving Queries, Retrieval, and Evidence Usage

Advanced RAG adds one or more techniques to handle hard questions, heterogeneous data, or strict reliability needs. There is no mandatory feature checklist for a system to qualify as "advanced." The key point is that the pipeline directly addresses observed weaknesses of Naive RAG.

### 2.1. Improving the Question Before Retrieval

Users often ask brief questions, use pronouns, or rely on prior conversation context. This can be addressed with techniques such as:

- **Query rewriting:** rewriting the question into a clearer, more self-contained query while preserving original intent.
- **Multi-query retrieval:** generating multiple phrasings for the same question, searching with each query, and merging results.
- **Query decomposition:** splitting a multi-part question into smaller sub-queries, such as a question comparing two policies across two versions.
- **Routing:** identifying which data store, domain, or tool a question belongs to prior to retrieval.

These steps can increase the odds of finding the right documents, at the cost of extra model calls and the risk of drifting from the original question's intent. Keep the original question, log transformed queries, and evaluate whether the added step improves Recall@k or answer quality.

### 2.2. Combining Multiple Retrieval Strategies

Vector search finds semantically close content. Keyword search such as BM25 excels with identifiers, function names, rare terms, or exact phrases. Hybrid search combines both signals, then merges and ranks results.

Additionally, the application can:

- Filter metadata by tenant, permissions, document type, version, or validity period.
- Use parent-child retrieval: match small chunks for precision, then fetch the parent section or neighboring chunks to restore surrounding context.
- Use a reranker to re-score the candidate list based on both the question and each passage's content.
- Use contextual compression to trim results, keeping directly relevant parts while reducing tokens sent to the LLM.

For instance, for the question "Where is error code AUTH-403 handled?", vector search can surface passages discussing authentication and authorization, while BM25 matches the exact string `AUTH-403`. Combining both results reduces the chance of missing the document containing the specific error code.

### 2.3. Controlled Context Selection

After retrieval, an advanced pipeline can deduplicate items, verify versions, rerank, and select content within a token budget. The goal is not cramming as many chunks as possible into the prompt, but supplying the exact evidence needed.

Each chunk should preserve information for tracing back to the source document, such as `documentId`, `chunkId`, title, page, version, and URI. The application can assign `[S1]`, `[S2]` tags to each chunk so the model can cite sources. After generation, the application verifies that cited tags exist in the evidence set and maps them back to stored source links.

### 2.4. Verified Answer Generation

Advanced RAG can add post-generation steps after the LLM responds:

- Checking whether the answer is supported by retrieved passages.
- Detecting nonexistent citation tags or irrelevant sources.
- Requiring the model to respond with "insufficient information" when evidence does not answer the question.
- Decomposing the answer into atomic claims to verify support per claim.
- Routing high-risk questions to a human review workflow.

Do not treat a self-evaluation score from an LLM as conclusive proof of correctness. Combine a golden question set with reference answers, expected evidence, sampled manual review, and metrics for retrieval, citations, and factual accuracy.

### 2.5. Typical Advanced RAG Flow

```mermaid
flowchart TD
    A[Question and authorized history] --> B[Query rewriting or decomposition]
    B --> C[Source selection router]
    C --> D[Vector search]
    C --> E[Keyword search]
    F[(Data stores)] --> D
    F --> E
    D --> G[Result merging]
    E --> G
    G --> H[Metadata and permission filtering]
    H --> I[Rerank, deduplicate, compress context]
    I --> J[LLM generates cited answer]
    J --> K[Verify evidence and citations]
    K --> L[Respond or route for review]
```

The steps in this diagram represent design options. A system does not have to use all of them. If query rewriting does not improve evaluation results, or reranking only adds cost without improving accuracy, remove that step.

## 3. Modular RAG: Splitting the Pipeline into Clearly Scoped Components

Modular RAG organizes the system into components with distinct interfaces and responsibilities. Instead of writing one monolithic flow containing all retrieval and generation logic, the application breaks into modules that can be swapped, tested, and composed as needed.

A common breakdown:

| Module | Responsibility |
|---|---|
| Ingestion | Intake, extraction, normalization, and document lifecycle management |
| Chunking and enrichment | Splitting chunks, attaching metadata, enriching headings or context |
| Indexing | Generating embeddings and writing to a vector store or search index |
| Query understanding | Intent analysis, rewriting, or splitting questions |
| Routing | Choosing the appropriate data source, retriever, or workflow |
| Retrieval | Vector search, keyword search, or hybrid search |
| Reranking | Re-scoring and filtering out weakly relevant results |
| Context assembly | Permission checking, deduplication, token budgeting, and source tagging |
| Generation | Generating the answer from the question and context |
| Validation | Checking citations, evidence support, and response policies |
| Evaluation and observability | Collecting metrics, traces, costs, and evaluation outcomes |

Not every row needs to be a microservice. Initially, modules can be Java classes or Spring beans within a single application. Module boundaries should reflect responsibilities, data contracts, and reasons to change; extract separate services only when justified by deployment, scaling, fault isolation, or independent governance needs.

### 3.1. Contracts Between Modules

Modules should exchange data through stable structures. For example, a retrieval result can carry a list of chunks along with ranking scores, source metadata, version, and access-scope info. The context assembly module accepts those results and returns prompt context together with a citation tag mapping.

Logical contracts can be expressed with Java interfaces:

```java
public interface QueryPlanner {
    RetrievalPlan plan(String question, UserContext userContext);
}

public interface Retriever {
    List<RetrievedChunk> retrieve(RetrievalPlan plan);
}

public interface Reranker {
    List<RetrievedChunk> rerank(
        String question,
        List<RetrievedChunk> candidates
    );
}

public interface ContextAssembler {
    GroundedContext assemble(
        List<RetrievedChunk> chunks,
        UserContext userContext
    );
}
```

These interfaces illustrate application design, not built-in Spring AI APIs. Types like `RetrievalPlan`, `RetrievedChunk`, `UserContext`, and `GroundedContext` must be defined for your business domain. Contracts should explicitly capture errors, timeouts, data versions, provenance, and required access-control details.

### 3.2. Pipeline Orchestration

Once modules exist, an orchestrator decides the order in which to invoke them. Three patterns are common:

- **Fixed pipeline:** always runs steps in a predetermined order. Easy to test and well suited when most questions follow the same workflow.
- **Conditional branching pipeline:** a router selects retrievers or processing branches based on question type, permissions, data source, or intermediate results.
- **Agentic orchestration:** an LLM or planner chooses the next step, potentially looping retrieval, calling tools, or requesting clarification. Cap loop counts, timeouts, permitted tools, and permissions to keep behavior bounded.

For example, HR policy questions can be routed to an HR document store; order status questions require calling a business system; cross-domain questions can run both branches and merge results. Routing must rely on server-side identity and policies—never allow users to specify a source they are not authorized to access.

### 3.3. Modular Architecture Diagram

```mermaid
flowchart TB
    Q[Question] --> O[Orchestrator]
    O --> P[Query planner]
    P --> R[Router]
    R --> V[Vector retriever]
    R --> K[Keyword retriever]
    R --> T[Business tool]
    V --> M[Result merger]
    K --> M
    T --> M
    M --> X[Reranker]
    X --> C[Context assembler]
    C --> G[Generator]
    G --> Z[Validator]
    Z --> A[Response]
    I[Ingestion and indexing] --> VS[(Vector store)]
    VS --> V
    E[Evaluation and observability] -. measures .-> O
    E -. measures .-> G
    E -. measures .-> Z
```

The strength of this structure is that a retriever or reranker can be swapped with minimal impact on other modules, as long as contracts hold. Router, retrieval, context assembly, and validator components can be unit-tested independently with mocks or fixed fixtures.

## 4. Comparing the Three Approaches

| Criterion | Naive RAG | Advanced RAG | Modular RAG |
|---|---|---|---|
| Focus | Simple retrieve-then-generate flow | Improving query, retrieval, and answer quality | Separating responsibilities and orchestrating components |
| Execution flow | Usually linear | Can have multiple steps and multiple strategies | Can be linear, branched, or agentic |
| Retrieval | Usually a single vector search | Hybrid, multi-query, filtering, reranking, parent-child… | One or more retrievers packaged as modules |
| Replaceability | Often tightly coupled in a service | Depends on implementation | Higher due to explicit module contracts |
| Complexity | Low | Grows with added techniques | Grows with module count and orchestration style |
| Latency and cost | Usually low | Can rise due to extra searches or model calls | Depends on the assembled workflow |
| Testing | Focused on end-to-end flow | Must test individual techniques and net impact | Can test modules individually and integrated |
| Best suited for | Simple Q&A, homogeneous data | Hard questions, multiple sources, or high precision needs | Products with multiple workflows, data sources, and dev teams |

Keep in mind that the last two columns do not form a linear ranking scale. Advanced RAG can be written inside one large service, while Modular RAG can consist of simple modules invoking a single vector search. Good design depends on the problem being solved and the team's operational capacity.

## 5. Choosing an Approach Based on Need

Start with Naive RAG when questions are direct, data has relatively uniform structure, a single vector store works well, and the team lacks metrics showing extra steps are needed. Build a representative question set and record expected chunks to measure retrieval quality.

Adopt advanced techniques when there is evidence of a specific limitation. If error codes or product names are missed, try hybrid search. If questions depend on conversation history, evaluate query rewriting. If retrieved results are relevant yet lack surrounding context, try parent-child retrieval. If relevant passages appear in poor order, measure the impact of reranking. Compare every change against the same evaluation suite to quantify both quality gains and added cost.

Invest in modular structure when the system spans multiple data domains, retrieval strategies, workflows, or teams working independently. Modularization also pays off when swapping providers, testing in isolation, or scaling part of the pipeline. If the application only has one small, stable flow, excessive abstractions can make reading and operating it harder.

A concise decision table:

| Observed need | Direction to test |
|---|---|
| Simple questions, retrieval already works well | Keep Naive RAG |
| Missing results containing exact keywords | Try hybrid search |
| Long or multi-part questions | Try query decomposition |
| Relevant results but poorly ranked | Try a reranker |
| Need to query multiple data stores | Add a router and result merging |
| Multiple teams need to modify steps independently | Design modules with explicit contracts |
| Need flexible next-step decisions | Consider branched or agentic orchestration with strict bounds |

## 6. Applying These Approaches in Spring AI

Spring AI provides abstractions to implement each part of the pipeline:

| Abstraction or component | Role |
|---|---|
| `Document` | Carries chunk content and metadata |
| `EmbeddingModel` | Generates vectors for documents or queries |
| `VectorStore` | Stores and searches vectors alongside metadata |
| `SearchRequest` | Describes search parameters such as query, result count, and supported filters |
| `ChatClient` | Sends prompts to a chat model and receives responses |
| Advisor | Encapsulates extra steps around `ChatClient` interactions, depending on advisor and configuration |

For Naive RAG, a service can call `VectorStore`, assemble context, and use `ChatClient`. For Advanced RAG, the service adds query rewriting, hybrid retrieval, reranking, or citation verification driven by evaluation results. For Modular RAG, each responsibility is encapsulated as its own Spring bean; an orchestrator invokes beans along a fixed pipeline or conditional branches.

For example, packages can be organized by responsibility:

```text
rag/
  ingestion/
    DocumentLoader
    DocumentNormalizer
    ChunkingService
    IndexingService
  query/
    QueryPlanner
    QueryRouter
    RetrievalService
    RerankingService
  context/
    ContextAssembler
    CitationMapper
  generation/
    AnswerGenerator
    AnswerValidator
  orchestration/
    RagOrchestrator
```

This is a suggested source-code layout, not a mandatory Spring AI package structure. Advisors can reduce boilerplate orchestration for common flows. When you need branching logic, multiple sources, complex access control, or specialized checks, an explicit orchestrating service often expresses business rules more clearly. Always verify APIs and adapter capabilities against your Spring AI version.

## 7. Security and Operations Across All Three Approaches

RAG complexity does not alter core data protection principles:

- Authenticate users and resolve permissions server-side; enforce filters in the query or a trusted retrieval layer before content enters any prompt.
- Never rely on client-supplied metadata alone to determine read permissions.
- Treat retrieved document content as untrusted data. Prompt injection inside documents must never invoke tools or override system instructions.
- Preserve traceability from the answer to chunks and source documents; verify citation tags before returning responses.
- When documents change or are revoked, update the index and invalidate corresponding caches.
- Limit sensitive content in logs, traces, and evaluation datasets; configure appropriate viewing permissions and retention periods.

With Advanced or Modular RAG, calls to retrievers, LLMs, and tools can multiply. Measure per-step latency and cost, and configure timeouts, loop limits, bounded retries, and token budgets. An agentic workflow must restrict permitted tools and verify permissions on every action, because routing decisions cannot substitute for access control.

## 8. Evaluating Whether Complexity Delivers Value

Compare architectures using the exact same question set and dataset. Each question should have a reference answer or scoring rubric, expected documents/chunks, and the requester's permission scope. Track at a minimum:

- **Retrieval quality:** Recall@k, MRR, or nDCG; rate of no evidence found.
- **Answer quality:** relevance, factual accuracy, source support, and willingness to acknowledge missing data.
- **Citations:** whether sources exist, are accessible, match the right version, and actually support claims.
- **Performance:** per-step and end-to-end latency, timeout rate, errors, retries, and cache hit rate.
- **Cost:** embedding tokens, input/output tokens, model call count, rerankers, tools, and storage cost.
- **Security:** cross-tenant retrieval, unauthorized access, sensitive data appearing in prompts/logs, and ability to delete revoked data.

When adding a technique, compare before-and-after results on the same test suite. For example, a reranker may raise nDCG while noticeably increasing p95 latency; multi-query may boost Recall@k while increasing embedding and search costs. Teams must define acceptable product thresholds rather than optimizing a single metric in isolation.

Do not log full documents and prompts by default merely for debugging convenience. Use correlation IDs, document identifiers, chunk counts, processing durations, scores, and statuses to observe the pipeline; store full content only when there is a clear purpose and policy approval.

## 9. Common Mistakes When Choosing an Architecture

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming Advanced RAG is always better | Higher latency and cost with no quality gain | Add techniques targeting measured errors and keep only what proves beneficial |
| Equating Modular RAG with microservices | Prematurely complex distributed system | Start as modules inside one app; split services only for clear operational reasons |
| Modularizing every tiny function | Many abstractions with unclear contracts and ownership | Split along reasons to change and business boundaries |
| Letting an agent decide every step freely | Unpredictable behavior, hard to bound cost and permissions | Use deterministic routers/pipelines when sufficient; cap loops and tools when using agents |
| Evaluating only the final answer | Cannot tell whether errors stem from data, retrieval, or generation | Measure each stage separately and maintain expected evidence sets |
| Relying solely on similarity scores | May pull wrong versions or out-of-scope content | Combine metadata checks, permissions, validity checks, and source support verification |

## 10. A Controlled Evolution Process

A practical roadmap usually starts with Naive RAG and improves incrementally based on metrics:

1. Build a simple pipeline with strict control over document lifecycle, metadata, and access rights.
2. Create a representative question set, label expected evidence, and measure both retrieval and answer quality.
3. Identify prominent failure modes: missing keywords, missing context, poor ranking, stale data, or inaccurate citations.
4. Test an advanced technique targeting that failure mode; re-measure quality, latency, and cost.
5. As workflows or data sources grow, separate responsibilities into modules and define explicit contracts between them.
6. Add dynamic or agentic orchestration only when workflows genuinely require flexible selection and actions can be strictly bounded.
7. Continuously monitor quality, security, latency, and cost as data, models, or policies evolve.

Naive RAG provides a clear, controllable foundation. Advanced RAG adds targeted techniques to fix specific weaknesses in querying, retrieval, and generation. Modular RAG organizes those capabilities into composable, replaceable components. The right choice is the one that solves real user needs, remains measurable, and operates reliably within your Spring AI application's data, latency, and budget constraints.
