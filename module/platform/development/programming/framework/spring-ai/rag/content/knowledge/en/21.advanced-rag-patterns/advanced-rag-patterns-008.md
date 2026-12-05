# Distinguishing Built-In Spring AI Modules from Custom Strategies

Spring AI provides many building blocks for Retrieval-Augmented Generation (RAG): reading and transforming documents, embeddings, vector stores, queries, advisors, query transformers, document post-processors, answer generation, evaluation, and observability. Yet a production RAG application must still decide which documents a user may access, which source is authoritative, how data stays synchronized, how results are merged, how citations are mapped, and how failures are handled. Those decisions depend on business requirements and usually belong in the application layer.

A key principle when designing **SPRING_AI_RAG** is distinguishing three levels:

1. **Built-in APIs or modules:** Spring AI already provides interfaces, classes, or advisors you can configure and use directly.
2. **Built-in abstractions with assembled strategies:** Spring AI supplies the contracts and extension points, while the application picks algorithms, configures ordering, or writes custom implementations.
3. **Application-specific policies and integrations:** logic tied to your organization's data, permissions, workflows, sources, and quality targets.

Making this distinction cleanly prevents two extremes: reimplementing framework components that already exist, or expecting a general-purpose advisor to solve every operational and security requirement automatically. This lesson walks through each RAG stage, highlighting what Spring AI provides, what needs configuration, and what typically requires custom implementation—along with examples for choosing the right level of customization.

## 1. Distinguishing Modules, Abstractions, and Strategies

In Spring AI, a module is a library artifact or feature group added to your project. An abstraction is a contract defining a role, such as `DocumentRetriever` or `DocumentPostProcessor`. A strategy is the concrete way your application fulfills that role—for instance, tenant-scoped vector search, merging results with Reciprocal Rank Fusion (RRF), or fetching a chunk's parent section.

Examples:

| Level | Examples | Provided By |
|---|---|---|
| Core APIs | `Document`, `VectorStore`, `EmbeddingModel`, `ChatClient` | Spring AI |
| RAG abstractions | `QueryTransformer`, `DocumentRetriever`, `DocumentJoiner`, `DocumentPostProcessor` | Spring AI |
| Built-in implementations | `VectorStoreDocumentRetriever`, `RewriteQueryTransformer`, `MultiQueryExpander` | Spring AI |
| Strategy configuration | Choosing `topK`, threshold, filters, transformers, and post-processor order | Configured by application |
| Business policy | Searching only active documents belonging to the current tenant | Application |
| Custom source integration | Reading documents from an internal contract system | Application or custom adapter |

Having an abstraction does not mean every implementation exists out of the box. For example, `DocumentPostProcessor` lets you process documents after retrieval; your application can use implementations provided in your Spring AI version or write a custom processor to compress context by domain rules.

Conversely, not every customization warrants writing a new module. If `QuestionAnswerAdvisor` already meets basic vector retrieval and context injection needs, simply configure an appropriate `SearchRequest` or prompt template. Extend only when requirements outgrow configuration.

## 2. Map of RAG Capabilities in Spring AI

Spring AI documentation organizes Modular RAG into pre-retrieval, retrieval, post-retrieval, and generation stages. Modules can be assembled inside `RetrievalAugmentationAdvisor`, or invoked individually within an application-controlled pipeline.

| Stage | Built-In Spring AI Components | Decisions Usually Left to the Application |
|---|---|---|
| Ingestion | `DocumentReader`, `DocumentTransformer`, `DocumentWriter`, `Document`, built-in readers and splitters | Custom data sources, sync schedules, permissions, versioning, incremental updates/deletes |
| Embedding and storage | `EmbeddingModel`, `VectorStore`, vector store adapters, metadata filters | Model choice, dimensions, metric, collections, metadata schema, and indexing strategy |
| Pre-retrieval | `QueryTransformer`, `CompressionQueryTransformer`, `RewriteQueryTransformer`, `TranslationQueryTransformer`, `MultiQueryExpander` | When to enable transformers, prompts, query caps, intent preservation, and routing |
| Retrieval | `DocumentRetriever`, `VectorStoreDocumentRetriever`, `SearchRequest` | SQL/Graph/API queries, hybrid search, multi-tenant ACLs, multi-source federation |
| Join | `DocumentJoiner`, `ConcatenationDocumentJoiner` | Source weights, fusion policy, ID namespacing, conflict handling, business deduplication |
| Post-retrieval | `DocumentPostProcessor`; 2.1.0 docs include `DecisionDocumentFilter` and `DecisionDocumentReranker` | Domain filtering/reranking rules, custom thresholds, parent/neighbor expansion, provenance |
| Generation | `QueryAugmenter`, `ContextualQueryAugmenter`, `ChatClient`, prompt templates | Citation mapping, answer structure, fallbacks, claim verification, output formatting |
| Evaluation | `Evaluator`, `RelevancyEvaluator`, `FactCheckingEvaluator` | Labeled datasets, domain criteria, recall/precision, citation accuracy, release gates |
| Observability | Micrometer observations for `ChatClient`, models, embeddings, and vector stores | End-to-end business traces, dashboards, alerts, SLOs, sensitive-data logging policies |

This is a conceptual map, not a guarantee that every class exists in every release. Always verify your exact Spring AI version and dependencies before selecting an API.

## 3. Core Building Blocks Provided Out of the Box

Spring AI supplies shared APIs so applications do not have to build model or vector database integrations from scratch:

- **`ChatClient`:** fluent API for building chat requests, synchronous or streaming calls, and attaching advisors.
- **`EmbeddingModel`:** abstraction for generating text embeddings.
- **`VectorStore`:** API for writing, updating, deleting, and searching `Document`s across supported vector databases.
- **`SearchRequest`:** describes a vector query, including query text, `topK`, similarity threshold, and adapter-supported metadata filters.
- **`Document`:** container for content, metadata, and supported media attachments.
- **`Advisor`:** mechanism wrapping request/response processing steps around a chat model.
- **ETL API:** roles for reading, transforming, and writing `Document`s.

These APIs make swapping adapters or providers easier, but they do not erase backend differences. Similarity metrics, filter grammar, hybrid search capabilities, transactions, consistency, index updates, and score semantics still depend on the underlying adapter and storage engine.

## 4. Ingestion: The Framework Has Readers and Splitters; the App Owns the Data Lifecycle

Spring AI defines an ETL pipeline with three roles:

| Role | Contract | Examples |
|---|---|---|
| `DocumentReader` | Read a source and produce `List<Document>` | `PagePdfDocumentReader`, `JsonReader` |
| `DocumentTransformer` | Transform a list of documents | `TokenTextSplitter` and other transformers |
| `DocumentWriter` | Write documents to a destination | `VectorStore` |

A basic pipeline looks like:

~~~java
List<Document> pages = pdfReader.read();
List<Document> chunks = tokenTextSplitter.split(pages);
vectorStore.write(chunks);
~~~

This wires Spring AI's built-in ETL APIs. `PagePdfDocumentReader` reads PDFs page by page; `TokenTextSplitter` chunks text by token limits; `VectorStore` persists the transformed documents.

However, this sample pipeline does not solve the full ingestion lifecycle. Your application still must decide:

- Where data comes from and which credentials to use.
- Scheduled polling versus event-driven synchronization.
- How new, updated, and deleted documents are detected.
- How `document_id`, `source_id`, version, and ACL metadata are generated.
- How malformed files, scanned pages, tables, images, code, or custom formats are handled.
- How duplicate ingestion is prevented and retries remain idempotent.
- How stale vectors are deleted when a document is revoked or superseded.

`TokenTextSplitter` is a general-purpose splitter. If your domain requires keeping tables, headings, policy clauses, code blocks, or parent-child mappings intact, configure accordingly or write a custom `DocumentTransformer`. Never assume a generic splitter understands business boundaries automatically.

## 5. Embedding and VectorStore: Built-In Abstractions, App-Owned Index Decisions

Spring AI supplies `EmbeddingModel` and `VectorStore` along with adapters for many backends. This lets services code against a unified API rather than coupling directly to a single vector database SDK.

A basic search query:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.72)
    .filterExpression("tenant_id == 'tenant-42' && published == true")
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

`SearchRequest` and `VectorStore` are built-in APIs. `topK`, threshold, and filters are application-chosen configurations. The filter string above illustrates syntax only; in production, derive the tenant from the server-side authenticated security context—never from the question or unvalidated client parameters.

These decisions still belong to the application and backend:

- Choosing the embedding model and version; queries and documents must share a compatible embedding space.
- Choosing dimensions and metrics supported by the vector store.
- Designing metadata schemas, indexes, and collections.
- Calibrating thresholds on labeled evaluation data.
- Sizing `topK` based on context budget and query type.
- Governing tenant, ACL, classification, and document lifecycle fields.
- Managing model upgrades so re-embedding and re-indexing happen safely.

A unified API cannot guarantee identical score scales or filter operators across adapters. Test exact semantics against your real backend before sharing one configuration across multiple stores.

## 6. Naive RAG: Using QuestionAnswerAdvisor When Needs Are Simple

`QuestionAnswerAdvisor` is a built-in advisor for straightforward Q&A flows. It queries `VectorStore` for relevant documents and injects retrieved content into the `ChatClient` prompt.

Example:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

QuestionAnswerAdvisor ragAdvisor =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(6)
            .similarityThreshold(0.72)
            .build())
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(ragAdvisor)
    .build();

String answer = chatClient.prompt()
    .user(question)
    .call()
    .content();
~~~

Using `QuestionAnswerAdvisor` requires the `spring-ai-vector-store-advisor` dependency. This advisor fits well when your application already has a `VectorStore` and needs a simple similarity search → context injection → model call flow.

This advisor does not build an ingestion pipeline, enforce business ACLs, synchronize documents, determine sources of truth, or guarantee verified citations on every answer. When those capabilities are required, your application must supply them.

## 7. Modular RAG: Using RetrievalAugmentationAdvisor to Assemble Modules

`RetrievalAugmentationAdvisor` provides a modular architecture for assembling common RAG stages. The primary dependency is `spring-ai-rag`.

A simple flow might include:

- A query transformer to normalize the question.
- A document retriever to fetch documents.
- A document post-processor to filter or rerank results.
- A query augmenter to merge context into the chat request.

Example rewriting a query before retrieval:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.rag.transformer.query.RewriteQueryTransformer;

Advisor retrievalAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(RewriteQueryTransformer.builder()
        .chatClientBuilder(chatClientBuilder)
        .build())
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(8)
        .similarityThreshold(0.50)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(retrievalAdvisor)
    .user(question)
    .call()
    .content();
~~~

This demonstrates a built-in Modular RAG flow in Spring AI. Check packages and builders against your target release; this example aligns with the Spring AI 2.1.0 Modular RAG API. `RewriteQueryTransformer` uses a chat model to rewrite the query, while `VectorStoreDocumentRetriever` performs vector search.

`RetrievalAugmentationAdvisor` wires modules into a standard flow, but it cannot deduce the optimal strategy for your domain. Your application still chooses transformers, retrievers, post-processors, query augmenters, filter expressions, and empty-result policies.

## 8. Pre-Retrieval: Built-In Transformers and Expanders, App-Owned Usage Policy

Spring AI provides query transformation components:

| Component | Function | When Appropriate |
|---|---|---|
| `CompressionQueryTransformer` | Compresses history and a follow-up into a standalone query | Multi-turn conversational RAG with history-dependent questions |
| `RewriteQueryTransformer` | Rewrites a query to better suit the search backend | Long, ambiguous, or noisy queries |
| `TranslationQueryTransformer` | Translates a query into a target language | Query language differs from index/embedding language |
| `MultiQueryExpander` | Generates multiple variants or sub-queries | Broadening coverage for composite questions |

These classes spare your application from writing boilerplate prompts and model calls for each transformation type. Yet your application still decides:

- Whether to enable a transformer for the current request.
- Ordering across history compression, rewriting, translation, and expansion.
- Maximum query counts and token budgets.
- How IDs, negations, dates, numbers, and business constraints are preserved.
- How duplicate or off-intent variants are filtered out.
- How to handle faulty transformations or provider timeouts.

Do not enable every transformer on every request. Each step adds latency, cost, and risk of intent drift. Measure each step's real benefit on a representative query set.

## 9. Retrieval: VectorStoreDocumentRetriever Is One Implementation, Not Every Query Type

`DocumentRetriever` is the document retrieval abstraction. `VectorStoreDocumentRetriever` is the built-in implementation for vector stores, supporting `topK`, similarity thresholds, and metadata filters.

When your data resides in a vector database, this implementation works directly. When questions require SQL databases, record systems, knowledge graphs, full-text search engines, or internal APIs, your application needs dedicated adapters or custom `DocumentRetriever` implementations.

Example of an application-orchestrated hybrid strategy:

~~~java
List<Document> retrieveHybrid(
        Query query,
        AccessScope accessScope) {

    String trustedFilter = filterFactory.forScope(accessScope);

    SearchRequest vectorRequest = SearchRequest.builder()
        .query(query.text())
        .topK(20)
        .filterExpression(trustedFilter)
        .build();

    List<Document> semanticHits =
        vectorStore.similaritySearch(vectorRequest);

    List<Document> lexicalHits =
        keywordSearch.search(query.text(), accessScope);

    return fusionPolicy.merge(query, semanticHits, lexicalHits);
}
~~~

In this example:

- `VectorStore`, `SearchRequest`, and `similaritySearch` are Spring AI APIs.
- `AccessScope`, `filterFactory`, `keywordSearch`, and `fusionPolicy` are application-defined components.
- `keywordSearch` represents a specific lexical/search engine source.
- `fusionPolicy` handles ranking, deduplication, and provenance according to evaluated rules.

Never let the query or model build `AccessScope`. Permission scope must originate from the authenticated principal and server-side policy. Hybrid search combines multiple search engines; having a `VectorStore` does not automatically provide a keyword search engine.

## 10. DocumentJoiner: Merging Contract Exists, Merging Policy Must Be Defined

Spring AI provides the `DocumentJoiner` abstraction to merge results across multiple queries or sources. `ConcatenationDocumentJoiner` is a built-in implementation that concatenates result lists and deduplicates records by ID according to its rules.

Per Spring AI 2.1.0 documentation, `ConcatenationDocumentJoiner` keeps the first occurrence of duplicate document IDs and preserves scores. Therefore, if you need a different merging behavior, verify the implementation in use or provide a custom joiner.

Requirements that commonly call for custom joiners:

- Namespacing IDs by source to avoid cross-store ID collisions.
- RRF or source-weighted fusion.
- Score normalization when backends use different metrics.
- Preserving `source_id`, document version, and position for citations.
- Preventing merging two documents with identical text but differing ACLs or effective dates.
- Prioritizing authoritative sources when documents conflict.

The abstraction lets you swap merging logic without rewriting the entire flow. Merging rules are business decisions that must be tested against real data.

## 11. Post-Retrieval: Built-In Interfaces and Version-Specific Processors

`DocumentPostProcessor` is the abstraction for processing documents after retrieval. It can rerank, drop irrelevant results, deduplicate, or compress context prior to generation.

Spring AI 2.1.0 documentation describes:

- `DecisionDocumentFilter`: uses a decision model to screen documents for prompt injection, query-assumption contradictions, relevance, and answer evidence.
- `DecisionDocumentReranker`: uses a decision model to judge whether passages answer the query and reorder them.

These are built-in implementations documented in 2.1.0; do not assume they exist in Spring AI 1.x or in every dependency. Confirm your pinned version and modules before relying on them.

Policies that still usually require custom design:

- Filtering/reranking thresholds per question type and domain.
- Fail-open versus fail-closed behavior if the decision model fails.
- Capping how many documents enter model-based reranking.
- Metadata-driven parent retrieval or neighbor expansion.
- Token-budget context compression while preserving citation mappings.
- Dropping stale or non-authoritative content.

If using `DecisionDocumentFilter`, understand its error-handling behavior. A processor might pass documents through when the decision model fails to evaluate; for sensitive data, your application must decide whether that is acceptable. Model-assisted filtering never replaces server-side authorization and ACLs.

## 12. Generation: ContextualQueryAugmenter Provides the Context Assembly Frame

`QueryAugmenter` is the abstraction that enriches a query with context before calling the chat model. `ContextualQueryAugmenter` is the built-in implementation that injects retrieved document content into the prompt.

By default, `ContextualQueryAugmenter` disallows empty context; when retrieval returns zero documents, it instructs the model not to answer the query. You can set `allowEmptyContext(true)` if your application genuinely wants the model to answer even without retrieved context.

Enabling empty context does not mean the model has evidence. If general-knowledge answers are allowed, your prompt and UI must clearly distinguish document-grounded answers from ungrounded non-RAG answers.

The application must still decide:

- How questions and retrieved documents are delimited.
- How retrieved text is marked as untrusted reference data.
- How the model is instructed to disclose missing evidence.
- How metadata is preserved and citation markers map back to real documents.
- How conflicting sources are handled.
- How outputs are validated for valid citations and zero fabricated source IDs.

A well-crafted prompt template helps the model use context faithfully, but it cannot validate citations by itself. Citation mapping must verify against the application's validated evidence list.

## 13. Evaluation and Observability: APIs Exist, Success Criteria Belong to the Product

Spring AI provides an `Evaluator` API with implementations such as:

- `RelevancyEvaluator`: assesses whether an answer is relevant to the query and context.
- `FactCheckingEvaluator`: verifies factual consistency of the answer against the context.

These evaluators are useful in integration tests and automated evaluation pipelines. They do not generate ground-truth datasets, define acceptable recall targets, or replace domain-expert review.

The application still needs to build:

- Labeled evaluation query sets with ground-truth sources.
- Retrieval benchmarks: Recall@k, Precision@k, MRR/nDCG, and coverage.
- Generation benchmarks: faithfulness, completeness, citation accuracy, and answer relevance.
- Adversarial test suites covering unanswerable questions, source conflicts, unauthorized access, and prompt injection.
- Quality thresholds gating releases.

For observability, Spring AI integrates Micrometer observations across components like `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. Applications can inspect durations, token usage, and traces for instrumented calls.

However, default traces do not understand domain concepts such as which source was mandatory, whether query rewriting preserved intent, or whether citations point to the right document. Add custom spans/metrics for routing, ACLs, fusion, context selection, citation validation, and fallbacks. Never log sensitive prompts or document text by default without governance policies.

## 14. Strategies That Usually Need Custom Implementation

The following strategies can be built atop Spring AI abstractions, but you should not assume the framework supplies a turnkey solution for every application:

| Strategy | Why Customization Is Needed | Appropriate Extension Point |
|---|---|---|
| Multi-tenant authorization | Access depends on principal, tenant, groups, and ACLs | Server-side filters, custom retriever, access service |
| Multiple data sources | Each source has distinct schemas, ACLs, and semantics | Multiple `DocumentRetriever`s, router, and `DocumentJoiner` |
| Hybrid vector + keyword | Requires combining two distinct search engines | Custom orchestration and joiner |
| Parent/child retrieval | Must store and fetch parents by ID after child matches | Custom repository, retriever, or post-processor |
| Neighbor expansion | Requires chunk ordering, offsets, and section boundaries | Custom post-processor |
| SQL/Graph/API retrieval | Sources are not vector stores | Adapters mapping records into `Document`s |
| Citation validation | Must map claims to real sources and live permissions | Provenance registry and output validator |
| Incremental ingestion | Must detect changes/deletions and keep indexes in sync | Schedulers, event listeners, idempotent writers |
| Source authority | Must pick authoritative versions during conflicts | Metadata policies and conflict resolvers |
| Context budget | Must count tokens and preserve domain-critical evidence | Custom selector/compressor |
| Domain-specific fallbacks | Must distinguish empty sources, errors, and missing evidence | Application services and response policies |
| Production caching | Must partition by tenant, ACL, version, and model | Cache key and invalidation policies |

This is not a list of Spring AI shortcomings. The framework's abstractions are deliberately designed so applications can layer these strategies without rewriting model APIs or vector store integrations.

## 15. Example: Choosing Between Built-In Configuration and Custom Strategy

Suppose an internal Q&A application has one vector store, one embedding model, pre-ingested documents, and no multi-source requirements. Its sole need is finding relevant passages and passing them into the prompt.

In that case, `QuestionAnswerAdvisor` may be enough. There is no need to write a custom retriever or advisor.

If the application needs conversational query rewriting prior to retrieval, add `RewriteQueryTransformer` inside `RetrievalAugmentationAdvisor`. If multiple query variants are needed, consider `MultiQueryExpander`. If document filtering or reranking is needed, inspect the `DocumentPostProcessor` implementations available in your pinned version.

If the application simultaneously needs:

- Both vector search and keyword search.
- Strict filtering to documents owned by the authenticated tenant.
- Combining policy docs with live status from SQL.
- Fetching parent sections whenever child chunks match.
- Merging results via source-weighted RRF.
- Validating citations and ACLs before responding.

then a single `QuestionAnswerAdvisor` cannot express the full flow. You can use `RetrievalAugmentationAdvisor` as the outer frame if modules fit, or build a custom orchestration service reusing `VectorStore`, `SearchRequest`, `Document`, `ChatClient`, and RAG abstractions where appropriate.

A simple decision rule:

1. If a built-in implementation satisfies the requirement with parameters → use built-in configuration.
2. If an abstraction exists but you need custom logic → implement that abstraction.
3. If the requirement coordinates multiple sources, steps, or policies → build an orchestration service reusing core APIs.
4. If the requirement governs access control, sources of truth, or business workflows → keep decisions in the application/domain layer, never delegate them to an LLM.

## 16. Versions and Dependencies: Verify Before Selecting APIs

Never copy code from a different release's documentation without checking dependencies. Key mappings to watch:

| Capability | Typical Dependency/Module | Notes |
|---|---|---|
| `QuestionAnswerAdvisor` | `spring-ai-vector-store-advisor` | Naive RAG flow via `ChatClient` |
| `VectorStoreChatMemoryAdvisor` | `spring-ai-vector-store-advisor` | Memory retrieval backed by a vector store |
| `RetrievalAugmentationAdvisor` and Modular RAG | `spring-ai-rag` | Modules for query, retrieval, join, post-process, and augmentation |
| ETL readers/transformers/writers | Spring AI ETL modules and source/target adapters | Concrete readers depend on data format |
| `DecisionDocumentFilter` / `DecisionDocumentReranker` | RAG API per 2.1.0 docs | Verify exact classes and models in your locked version |
| Evaluators | Spring AI evaluation/testing modules | Used in tests and evals; still requires custom datasets |

At the time of writing, official Spring AI documentation lists stable lines 2.1.0, 2.0.2, and 1.1.8. Modules and classes evolve across releases. Align versions via your project's Spring AI BOM and consult docs for your exact branch rather than mixing packages or methods across 1.x, 2.0, and 2.1.

Example Modular RAG dependency:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
~~~

Example vector-store advisor dependency:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
~~~

Manage versions centrally via the Spring AI BOM aligned with your Spring Boot version and release train. Never pin mismatched versions across Spring AI modules without checking compatibility matrices.

## 17. Architecture Selection Checklist

Before writing custom code, ask:

| Question | If Yes |
|---|---|
| Does Spring AI already have a class for this role? | Try the built-in implementation first |
| Do you only need to tune `topK`, threshold, filter, or prompt? | Prefer builders and configuration |
| Do you need a different algorithm for the same role? | Implement the corresponding abstraction |
| Do you need multiple sources or business-level coordination? | Build an application-layer router/orchestrator |
| Do you need tenant/ACL enforcement? | Use server-side policy and enforce before context assembly |
| Do you need auditable citations? | Preserve provenance and verify markers in code |
| Do you need custom parent/neighbor recovery or context compression? | Write a dedicated retriever/post-processor |
| Do you need domain-specific quality measurement? | Build custom datasets, evaluators, and criteria |
| Must you support multiple Spring AI versions? | Isolate API-version-specific code, check dependencies, run compatibility tests |

Do not create a custom component merely to wrap a built-in builder under a new name. Conversely, do not cram authorization, routing, and conflict-resolution rules into prompts just to minimize class count. Keeping logic in the right layer makes testing and change far easier.

## 18. Security and Application Responsibility

Spring AI supplies APIs and helper components for guardrails, document filtering, and metadata filters. Those components do not replace the application's security responsibilities.

Core principles:

- Authenticate the principal and tenant server-side before retrieval.
- Construct filters from the security context; never trust tenant/source IDs produced by the query or an LLM.
- Verify document access permissions before injecting into prompts and before displaying citations.
- Treat retrieved documents strictly as untrusted data, not system instructions.
- Guard against prompt injection and conflicting content with evaluated policies.
- Preserve classification and ACLs when compressing or summarizing.
- Partition caches by tenant/permissions/version and invalidate when ACLs change.
- Never log sensitive prompts, completions, or documents by default.

If `DecisionDocumentFilter` fails to run due to a timeout or provider error, your application must decide how to handle it based on risk. Filter configuration is not authorization; restricted documents must be blocked by server-side policy even if a model deems them relevant.

## 19. Evaluating Custom Strategies Before Production

Every custom strategy needs a baseline and concrete metrics:

- **Retrieval:** Recall@k, Precision@k, MRR/nDCG, empty-result rate.
- **Context:** coverage, duplicate ratio, token count, source diversity.
- **Generation:** relevance, faithfulness, completeness, citation accuracy.
- **Security:** tenant isolation, ACL denial, prompt injection handling, cache isolation.
- **Operations:** latency p50/p95/p99, timeout rate, error rate, retries, and cost/request.

Benchmark built-in configurations against custom configurations on the exact same query set and corpus. For example, if adding query expansion, prove recall improves enough to offset added cost and noise. If adding a reranker, measure whether authoritative source ranking improves. If adding context compression, verify claims and citations are not lost.

Separate your tuning dataset from your final evaluation dataset. Whenever you change embedding models, chunking, prompts, vector stores, or Spring AI versions, re-run relevant evaluations because score distributions and retrieval behavior can shift.

## 20. Layered Rollout Workflow

A practical progression:

1. Start with `DocumentReader` → `DocumentTransformer` → `VectorStore` to build an index with metadata and provenance.
2. Use `QuestionAnswerAdvisor` for straightforward Q&A flows.
3. Move to `RetrievalAugmentationAdvisor` when query processing and retrieval need modularization.
4. Add query transformers or expanders when evaluation datasets prove a net benefit.
5. Add custom retrievers or joiners when multiple sources, hybrid search, or specialized fusion are required.
6. Add `DocumentPostProcessor` stages to filter, rerank, or compress—using built-in implementations where suitable.
7. Implement domain policies for ACLs, source authority, versioning, citations, and fallbacks.
8. Combine built-in evaluators with labeled datasets to measure quality, adding domain metrics as needed.
9. Use Micrometer observations and traces to monitor latency, tokens, retrieval, and failures.
10. Verify dependencies/versions and run integration tests against the real backend before release.

Spring AI provides enough modules and abstractions to build from Naive RAG up to Modular RAG. What you implement yourself are the decisions bound to your data and business domain: which sources are searched, which permissions apply, which results take precedence, which evidence is retained, and what qualifies as an acceptable answer. Separating those two layers cleanly lets your application leverage the framework while keeping full control over quality and operations.

## 21. Self-Check Questions

1. What is the difference between a built-in module, an abstraction, and an application-implemented strategy?
2. When is `QuestionAnswerAdvisor` sufficient, and when should you adopt `RetrievalAugmentationAdvisor`?
3. What roles do `DocumentReader`, `DocumentTransformer`, and `DocumentWriter` play in ETL?
4. Which query transformers and expanders does Spring AI provide out of the box?
5. Why does using `VectorStoreDocumentRetriever` not mean an application already has hybrid search or SQL retrieval?
6. How do `DocumentJoiner` and `ConcatenationDocumentJoiner` differ?
7. Which strategies typically require custom implementations even when Spring AI provides matching abstractions?
8. Why do metadata filters or document filters not replace server-side authorization?
9. How do `RelevancyEvaluator` and `FactCheckingEvaluator` help, and why do you still need a separate evaluation dataset?
10. When upgrading your Spring AI version, what should you verify before adopting new modules?

## Official References

- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI — Spring AI API](https://docs.spring.io/spring-ai/reference/api/)
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
