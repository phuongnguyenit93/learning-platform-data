# Comparing QuestionAnswerAdvisor with RetrievalAugmentationAdvisor

In Spring AI, both `QuestionAnswerAdvisor` and `RetrievalAugmentationAdvisor` can inject retrieved documents into prompts so a model can generate RAG answers. Both advisors solve the problem of augmenting a model with external knowledge, but they differ in the degree of pipeline control. `QuestionAnswerAdvisor` provides a concise Naive RAG flow: accept a question, search a `VectorStore`, and append context to the user message. `RetrievalAugmentationAdvisor` orchestrates interchangeable or composable RAG modules: query transformation, query expansion, document retrieval, document joining, post-processing, and query augmentation.

This hands-on lab builds both pipelines over the same corpus and the same vector store, then measures retrieval results, evidence quality, answers, latency, and cost. Learners start with baseline configurations for a fair comparison, extend `RetrievalAugmentationAdvisor` with query rewriting and document processing, and then determine when to choose each advisor in `SPRING_AI_RAG`.

## 1. Practice Objectives

After this lab, you will be able to:

- Explain how `QuestionAnswerAdvisor` searches for documents and appends context to the user message.
- Explain how `RetrievalAugmentationAdvisor` orchestrates a Modular RAG pipeline.
- Configure both advisors with the same `VectorStore`, `topK`, similarity threshold, and metadata filter.
- Inspect the list of documents used by each advisor via the `ChatClientResponse` context.
- Extend RAA with query transformation, query expansion, document joining, and post-processing.
- Handle empty-context scenarios and verify abstention behavior.
- Compare retrieval quality, citation/evidence coverage, answer quality, latency, and token cost.
- Select an appropriate architecture based on question complexity and operational requirements.

## 2. Context and Business Questions

Suppose `SPRING_AI_RAG` provides a technical documentation lookup assistant for a development team. The knowledge base contains documents on Spring AI, vector stores, advisors, query transformation, and security. Users ask various types of questions:

1. Direct question: "What does QuestionAnswerAdvisor do?"
2. Multi-faceted question: "Compare retrieval behavior, context assembly, and extensibility of the two advisors."
3. Follow-up question: "Does the second approach support per-request tenant filtering?"
4. Multi-document synthesis question: "If I need query rewriting, multi-variant search, and result reranking, which approach should I use?"
5. Out-of-scope question: "What is company X's stock price today?"

A simple retriever can handle the first question well. Follow-up or multi-step questions may require query transformation, expansion, and document processing. This lab lets you observe those differences using data and measurements rather than relying solely on API names or complexity.

## 3. Overview of the Two Advisors

### 3.1. QuestionAnswerAdvisor

`QuestionAnswerAdvisor` is an implementation of the Naive RAG pattern. The advisor takes a `VectorStore`, runs similarity search based on the user question, and injects document content into the user message using a prompt template. It is a quick way to add RAG to an existing `ChatClient`.

Basic flow:

```mermaid
flowchart LR
    A[User question] --> B[QuestionAnswerAdvisor]
    B --> C[VectorStore similarity search]
    C --> D[Retrieved Documents]
    D --> E[Append context to user message]
    E --> F[Chat model]
    F --> G[Answer]
```

Key points:

- Searches directly from the current question.
- Uses `SearchRequest` to configure `topK`, similarity threshold, and filter.
- Can apply a static filter when building the advisor or a dynamic filter per request.
- Supports replacing the prompt template; the template requires the two placeholders `query` and `question_answer_context`.
- The list of documents returned from the vector store is stored in the context under the key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`.

QAA fits pipelines that need a clear single-step vector retrieval and simple prompt augmentation. If you need query rewriting, multi-query, multiple data sources, or multi-stage post-processing, the application must add other advisors/custom logic or choose a more modular architecture.

### 3.2. RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` orchestrates building blocks in the `org.springframework.ai.rag` package. It is not tightly coupled to a specific vector store; the application supplies a `DocumentRetriever` to retrieve from a vector store, search engine, database, or knowledge graph.

A Modular RAG flow can include:

```mermaid
flowchart TD
    A[User question] --> B[Query transformation]
    B --> C[Query expansion]
    C --> D[Document retriever]
    D --> E[Document joiner]
    E --> F[Document post-processors]
    F --> G[Query augmenter]
    G --> H[Chat model]
    H --> I[Answer]
```

Not all modules are mandatory. A minimal RAA only needs `VectorStoreDocumentRetriever` and the default query augmenter. When a use case requires additional capabilities, you can add:

- `QueryTransformer`: rewrite, compress, or translate the question.
- `QueryExpander`: generate multiple queries from different perspectives.
- `DocumentRetriever`: retrieve documents from one or more sources.
- `DocumentJoiner`: merge results, deduplicate, or rank.
- `DocumentPostProcessor`: rerank, filter, or compress content.
- `QueryAugmenter`: combine the question with selected context and define empty-context handling.

RAA fits pipelines with multiple stages that need to be configured, swapped, or tested independently. In return, implementers must understand each module, processing order, extra model call costs, and how to observe per-stage outputs.

### 3.3. Comparison Table

| Criterion | QuestionAnswerAdvisor | RetrievalAugmentationAdvisor |
|---|---|---|
| Architecture pattern | Naive RAG | Modular RAG |
| Default retrieval source | `VectorStore` passed to builder | Application-configured `DocumentRetriever` |
| Query transformation | No built-in transformation module in QAA | Supports `QueryTransformer` |
| Query expansion | Not built into the advisor | Supports `QueryExpander` |
| Multi-result merging | No dedicated pipeline join module | Supports `DocumentJoiner` |
| Post-retrieval | Customizable via extra advisors/application code | Has `DocumentPostProcessor` in the pipeline |
| Context augmentation | QAA prompt template | `QueryAugmenter`, defaulting to `ContextualQueryAugmenter` |
| Empty context | Default prompt instructs the model to state it cannot answer if context lacks the answer | Disallows empty context by default and instructs the model not to answer; configurable via `allowEmptyContext` |
| Document metadata | `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` | `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` |
| Configuration complexity | Low | Scales with the number of modules |
| Best fit | Simple RAG, direct vector retrieval | Multi-step, multi-source RAG or customizable pipelines |

Both advisors implement `Advisor` in `ChatClient`. They are not different models or different vector databases. The difference lies in how retrieval and augmentation are structured before the prompt reaches the chat model.

## 4. Environment and Dependency Setup

This lab uses Spring AI 2.1.0. The project requires the starters for your chat model and vector store, plus the two advisor modules:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

Provider dependencies for `ChatModel`, `EmbeddingModel`, and `VectorStore` depend on your project's backend. Manage Spring AI versions consistently with the corresponding BOM or dependency management; do not mix artifacts from different release trains.

Prepare the following beans:

- `ChatModel chatModel`: model for generating answers.
- `ChatModel queryRewriteModel`: model used to rewrite/expand queries in the advanced section; it can use the same provider, but should be configured separately if needed.
- `VectorStore vectorStore`: vector store populated with the practice corpus.
- A test dataset with `document_id`, `chunk_id`, `version`, `tenant_id`, and clear content.

If you only complete the baseline section, `queryRewriteModel` is not yet required. It is used in the RAA extension section.

## 5. Preparing a Corpus for Fair Comparison

Ingest a small corpus containing distinct supporting passages. For example:

| Chunk ID | Summary Content | Suggested Metadata |
|---|---|---|
| `qa-001` | QAA performs similarity search in the vector store and appends documents to user text | `topic=advisor`, `tenant_id=shared` |
| `rag-001` | RAA orchestrates Modular RAG modules via `DocumentRetriever` and `QueryAugmenter` | `topic=advisor`, `tenant_id=shared` |
| `rag-002` | RAA supports query transformation before retrieval | `topic=query`, `tenant_id=shared` |
| `rag-003` | `MultiQueryExpander` generates multiple queries; `DocumentJoiner` merges results | `topic=query`, `tenant_id=shared` |
| `rag-004` | `DocumentPostProcessor` can rerank, filter, or compress documents | `topic=post-retrieval`, `tenant_id=shared` |
| `rag-005` | `ContextualQueryAugmenter` merges document content into the query; disallows empty context by default | `topic=generation`, `tenant_id=shared` |
| `sec-001` | Metadata filters must be built from verified permissions, never trusting client-supplied tenant IDs | `topic=security`, `tenant_id=shared` |

Chunks should contain complete content and stable IDs. You may use real Spring AI documentation instead of summaries, provided the evaluation set specifies in advance which chunks support each question.

### 5.1. Creating the Test Question Set

| ID | Question | Expected Evidence |
|---|---|---|
| Q1 | What does QuestionAnswerAdvisor do? | `qa-001` |
| Q2 | Which modules does RetrievalAugmentationAdvisor have? | `rag-001`, `rag-002`, `rag-003`, `rag-004`, `rag-005` |
| Q3 | What should be used to rewrite a query before vector search? | `rag-002` |
| Q4 | Which modules are needed to search multiple variants and merge results? | `rag-003` |
| Q5 | How does RAA handle no context found? | `rag-005` |
| Q6 | How do you restrict retrieval by tenant? | `sec-001` and appropriate metadata filter |
| Q7 | What is company X's stock price today? | No evidence in corpus |

Q2 is a multi-faceted question; a small `topK` may fail to return all relevant passages. It is a good case for testing query expansion or tuning retrieval. Q7 tests behavior when no evidence exists.

## 6. Building the QuestionAnswerAdvisor Baseline

Create an advisor with a fixed `VectorStore`, `topK`, and similarity threshold:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

QuestionAnswerAdvisor qaAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
    .searchRequest(SearchRequest.builder()
        .topK(5)
        .similarityThreshold(0.70d)
        .build())
    .build();

ChatClient qaChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(qaAdvisor)
    .build();
```

`topK=5` and threshold `0.70` are only starting values for this lab. They are not universally optimal settings. Use these exact values for the RAA baseline so the comparison is not skewed by retrieval parameters.

Invoke the advisor:

```java
String answer = qaChatClient.prompt()
    .user("What does QuestionAnswerAdvisor do?")
    .call()
    .content();
```

On each request, QAA uses the user question as the search query. Once documents are retrieved, the advisor inserts their text into the prompt using the default template. The default template contains `{query}` and `{question_answer_context}`; if you replace the template, you must keep both placeholders so the advisor can inject the question and context.

### 6.1. Customizing the Prompt Template

Example instructing the model to answer based on context and state clearly when evidence is missing:

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate qaTemplate = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Question:
        <query>

        Retrieved evidence:
        <question_answer_context>

        Answer only based on the provided evidence.
        If the evidence does not support an answer, clearly state that there is insufficient data.
        Do not invent document names, numbers, or source paths.
        """)
    .build();

QuestionAnswerAdvisor qaAdvisorWithTemplate =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(5)
            .similarityThreshold(0.70d)
            .build())
        .promptTemplate(qaTemplate)
        .build();
```

A custom template only controls how QAA formats the query and context. It does not change the retrieval mechanism, automatically rewrite queries, or add a reranker.

## 7. Building the RetrievalAugmentationAdvisor Baseline

A minimal RAA can use `VectorStoreDocumentRetriever` to retrieve from the same vector store:

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

VectorStoreDocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.70d)
        .build();

RetrievalAugmentationAdvisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .queryAugmenter(ContextualQueryAugmenter.builder()
            .allowEmptyContext(false)
            .build())
        .build();

ChatClient ragChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(ragAdvisor)
    .build();
```

In this configuration, RAA uses only a vector retriever, with no query rewriting, no query expansion, and no reranking. This is the baseline needed to compare the roles of the two advisors under near-equivalent retrieval conditions.

Invoke the advisor:

```java
String answer = ragChatClient.prompt()
    .user("What does QuestionAnswerAdvisor do?")
    .call()
    .content();
```

The result may closely resemble QAA because both perform a single vector retrieval pass and place documents into the prompt. The notable difference is that RAA executes through modules and a query augmenter that can be swapped independently.

### 7.1. Why Configure Empty Context?

By default, `ContextualQueryAugmenter` disallows empty context. When no documents are retrieved, it uses an empty-context prompt instructing the model not to answer the question. This is useful behavior for grounded RAG.

You can enable `allowEmptyContext(true)`, but only when the product intentionally allows the model to answer from background knowledge or another source. If answers must be proven by the knowledge base, keep it `false` and test with Q7.

QAA uses its prompt template to instruct the model not to answer if the context lacks an answer. When customizing the prompt, preserve this abstention rule. Neither advisor can guarantee model compliance through prompts alone; the application may need to check for empty retrieval before generation or evaluate claims after generation.

## 8. Collecting the Documents Used by Each Advisor

Do not record only the answer text. To compare retrieval, inspect the list of documents passed into augmentation by each advisor.

Spring AI provides `ChatClientResponse` to access both the `ChatResponse` and the advisor context:

```java
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.document.Document;

ChatClientResponse qaRun = qaChatClient.prompt()
    .user("Which modules does RetrievalAugmentationAdvisor have?")
    .call()
    .chatClientResponse();

String qaAnswer = qaRun.chatResponse()
    .getResult()
    .getOutput()
    .getText();

@SuppressWarnings("unchecked")
List<Document> qaDocuments = (List<Document>) qaRun.context()
    .get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);
```

With RAA:

```java
ChatClientResponse ragRun = ragChatClient.prompt()
    .user("Which modules does RetrievalAugmentationAdvisor have?")
    .call()
    .chatClientResponse();

String ragAnswer = ragRun.chatResponse()
    .getResult()
    .getOutput()
    .getText();

@SuppressWarnings("unchecked")
List<Document> ragDocuments = (List<Document>) ragRun.context()
    .get(RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT);
```

The two keys have different meanings:

- `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` (`qa_retrieved_documents`) is the list of documents returned by the vector store to QAA.
- `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` (`rag_document_context`) is the list of documents after document joining and post-processing, passed to the query augmenter.

When RAA uses multiple queries or multiple sources, the list after joining/post-processing may differ from initial candidates. This is why you should measure both document counts and IDs at each stage when evaluating Modular RAG. Looking only at the final answer makes it hard to tell whether improvements came from retrieval, the joiner, the post-processor, or the model.

## 9. Ensuring a Fair Comparison

Before comparing, lock the following input variables:

| Variable | Shared Configuration |
|---|---|
| Corpus | Same documents/chunks and same version |
| Embedding | Same model and vector index |
| Vector store | Same backend and collection |
| Chat model | Same model/provider |
| System instruction | Same content |
| Questions | Same queries and same test order |
| `topK` | 5 for both baselines |
| Similarity threshold | 0.70 for both baselines |
| Metadata filter | Same tenant/access scope |
| Generation parameters | Same temperature, max output, and options |

Run three separate configurations:

1. **QAA baseline:** `QuestionAnswerAdvisor` with direct vector search.
2. **RAA baseline:** `RetrievalAugmentationAdvisor` with only `VectorStoreDocumentRetriever`.
3. **RAA enhanced:** adding query transformation, expansion, or document post-processing.

Do not compare the QAA baseline against RAA enhanced and conclude that all differences come from the advisor itself. The third configuration adds extra modules and potentially extra model calls; you must attribute which component produces each benefit and cost.

### 9.1. Do Not Attach Both Advisors to the Same ChatClient for Experiments

QAA and RAA both have a default order of `0`. When two advisors share the same order, execution order is not guaranteed. If attached to the same `ChatClient`, they may perform two retrieval passes and append two contexts into the prompt, making results difficult to analyze.

Create two independent `ChatClient` instances sharing the same `ChatModel` and `VectorStore`, each configured with exactly one advisor. If multiple advisors must be combined in production, design the order and role of each advisor explicitly.

## 10. Extending RAA with Query Rewriting

A long, ambiguous, or conversationally dependent question may not be a good vector search query. `RewriteQueryTransformer` uses a chat model to rewrite the question into a query better suited for retrieval.

```java
import org.springframework.ai.rag.preretrieval.query.transformation.RewriteQueryTransformer;

RewriteQueryTransformer rewriteTransformer =
    RewriteQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(queryRewriteModel))
        .build();

RetrievalAugmentationAdvisor rewrittenRagAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .queryTransformers(rewriteTransformer)
        .documentRetriever(documentRetriever)
        .queryAugmenter(ContextualQueryAugmenter.builder()
            .allowEmptyContext(false)
            .build())
        .build();

ChatClient rewrittenRagClient = ChatClient.builder(chatModel)
    .defaultAdvisors(rewrittenRagAdvisor)
    .build();
```

A query transformer should use a low-temperature model to reduce variance during rewriting. During testing, record both the original and rewritten queries in test traces; do not log sensitive data in production logs.

### 10.1. When Is Rewriting Useful?

Example original question:

> "Does the second approach support tenant filtering when called from the API?"

Without history, the phrase "the second approach" does not identify which advisor is meant. `RewriteQueryTransformer` can improve phrasing when a question is already self-contained; however, to resolve conversational references, the application must pass history into a history-aware query transformer, such as `CompressionQueryTransformer` with `Query.history()`. Do not assume every query transformer automatically reads session memory.

Example creating a query with history and transforming it into a standalone question:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;

Query followUp = Query.builder()
    .text("Does that approach support per-request tenant filtering?")
    .history(
        new UserMessage("I want to use RetrievalAugmentationAdvisor."),
        new AssistantMessage(
            "This advisor orchestrates configurable RAG modules."
        )
    )
    .build();

CompressionQueryTransformer compressionTransformer =
    CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(queryRewriteModel))
        .build();

Query standaloneQuery = compressionTransformer.transform(followUp);
```

`standaloneQuery.text()` can become an explicit question about `RetrievalAugmentationAdvisor` and tenant filtering. Exact output depends on the model and transformer prompt, so verify transformed queries against a labeled test set. When integrating with RAA, ensure your adapter or orchestration flow actually populates `Query.history()` with active history; `SessionAdvisors` only add history to the prompt at the session layer and do not automatically populate `Query.history()` for the retriever.

## 11. Extending RAA with Query Expansion and Document Joining

`MultiQueryExpander` generates multiple phrasings or sub-queries from a single question. RAA can retrieve documents for each query and then use a `DocumentJoiner` to merge the results.

```java
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;

MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(ChatClient.builder(queryRewriteModel))
    .numberOfQueries(3)
    .build();

RetrievalAugmentationAdvisor multiQueryAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(new ConcatenationDocumentJoiner())
        .queryAugmenter(ContextualQueryAugmenter.builder()
            .allowEmptyContext(false)
            .build())
        .build();
```

By default, `MultiQueryExpander` includes the original query in the list of variants. `ConcatenationDocumentJoiner` merges results, deduplicates documents by ID, and orders them by score. If using multiple sources or desiring Reciprocal Rank Fusion, choose a joiner aligned with your ranking goal.

Query expansion can increase recall, but it also increases retrieval calls, candidate volume, latency, and context noise. Do not increase `numberOfQueries` just to produce longer outputs. Measure unique document count after joining, recall@K, citation coverage, and context token count.

## 12. Extending RAA with DocumentPostProcessor

After retrieval and joining, `DocumentPostProcessor` receives the query and document list to process them before context injection. It can be used to:

- Rerank by relevance to answering the question.
- Remove duplicate or irrelevant documents.
- Compress content to reduce token usage.
- Limit document count to fit a context budget.
- Classify or filter passages containing prompt injection according to policy.

Example of a simple application-defined post-processor that caps the passage count while preserving input order:

```java
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

DocumentPostProcessor keepTopFour = (query, documents) ->
    documents.stream()
        .limit(4)
        .toList();

RetrievalAugmentationAdvisor limitedRagAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .documentPostProcessors(keepTopFour)
        .build();
```

This snippet only limits quantity; it is not a reranker because it does not recompute relevance. In production, you can replace it with a processor backed by an evaluated reranker or domain-specific logic. When a processor removes documents, preserve source metadata and ensure citations only reference documents remaining in the final context.

## 13. Metadata Filtering and Tenant Isolation

Both advisors support metadata filtering during retrieval. QAA uses `QuestionAnswerAdvisor.FILTER_EXPRESSION`; RAA uses `VectorStoreDocumentRetriever.FILTER_EXPRESSION` or a filter expression inside the retriever.

Example dynamic filter for QAA:

```java
ChatClientResponse qaTenantRun = qaChatClient.prompt()
    .user("What policy applies to the current tenant?")
    .advisors(a -> a.param(
        QuestionAnswerAdvisor.FILTER_EXPRESSION,
        "tenant_id == 'tenant-a'"
    ))
    .call()
    .chatClientResponse();
```

Example dynamic filter for RAA:

```java
ChatClientResponse ragTenantRun = ragChatClient.prompt()
    .user("What policy applies to the current tenant?")
    .advisors(a -> a.param(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "tenant_id == 'tenant-a'"
    ))
    .call()
    .chatClientResponse();
```

The tenant string in the example is for illustration only. In a real application, the server must construct the filter from the authenticated principal and policy resolver; never take a tenant ID or filter expression directly from the request body. Apply post-filtering at the application layer before context assembly to guard against backend filter bugs or missing metadata.

Mandatory tests:

- Tenant B documents never appear in Tenant A's context.
- Filters are applied across all sub-queries when using `MultiQueryExpander`.
- Documents removed from the context do not appear in the evidence allowlist.
- Citations resolve according to the exact request's mapping.
- Caches or traces never leak data across tenants.

## 14. Checking Evidence and Citations from Both Advisors

Both advisors store the used documents in the execution context. This gives the application a basis for generating citations, though it does not guarantee that the model cited every claim accurately.

For QAA, `qa_retrieved_documents` reflects what the vector store returned. For RAA, `rag_document_context` reflects documents after joining and post-processing, prior to query augmentation. The application can use these lists to:

- Count retrieved chunks versus chunks included in the final context.
- Record document/chunk IDs for tracing.
- Generate per-request evidence IDs.
- Compare citation coverage.
- Check whether dropped documents were accidentally cited by the model.

Never ask the model to invent URLs, file paths, or source metadata. Have the model output server-assigned evidence IDs, then resolve titles, pages, sections, and URIs from a trusted registry. When using an RAA post-processor, the citation allowlist must be built from the final list passed to the query augmenter.

## 15. Designing the Comparison Experiment

Run the same question set across all three configurations: QAA baseline, RAA baseline, and RAA enhanced. For each run, record:

- Advisor configuration and Spring AI version.
- Original query and rewritten/expanded queries if applicable.
- Candidate/document IDs and counts at each stage.
- Answer text and citation/evidence IDs.
- Total latency and per-module latency.
- Token usage for generation and query transformer/expander calls.
- Empty context, retry, or error states.

### 15.1. Retrieval Metrics

| Metric | Meaning |
|---|---|
| Recall@K | Proportion of ground-truth evidence appearing in the top K documents |
| Precision@K | Proportion of top K documents that are genuinely relevant |
| MRR | Reciprocal rank of the first relevant evidence document |
| Unique document count | Number of distinct documents after deduplication/joining |
| Context coverage | Number of question facets covered by the final evidence |
| Empty retrieval rate | Proportion of queries returning no matching documents |

### 15.2. Generation and Citation Metrics

- Answer correctness against a gold answer or human reviewer.
- Claim support/faithfulness: whether claims are supported by the evidence.
- Citation existence: whether evidence IDs belong to the request allowlist.
- Citation precision: whether attached citations actually support the claim.
- Citation coverage: whether claims requiring attribution include citations.
- Abstention correctness: whether the model refuses to answer when evidence is lacking.

### 15.3. Operational Metrics

- Retrieval latency, reranker latency, and generation latency.
- Overall p50/p95 latency.
- Number of additional model calls from rewriting/expansion/reranking.
- Input/output tokens and cost per answer.
- Error, timeout, and empty-context rates.
- Number of documents injected into the prompt and context token count.

Do not conclude RAA is better simply because answers are longer or contain more citations. RAA is only worthwhile if it improves evidence coverage/answer quality enough to justify the added latency, cost, and operational complexity.

## 16. Mandatory Test Scenarios

| Scenario | Configurations to Test | What to Observe |
|---|---|---|
| Q1: direct question | QAA and RAA baseline | Are results close when retrieval parameters match? |
| Q2: multi-faceted question | QAA, RAA baseline, RAA + expansion | Does RAA improve evidence coverage? |
| Q3: ambiguous follow-up | QAA, RAA + compression/rewrite with history | Does the transformed query recover the missing reference? |
| Q4: multi-document need | RAA + `MultiQueryExpander` + joiner | Does recall improve without excessive duplicates/noise? |
| Q5: no evidence | Both baselines | Does the system abstain without fabricating sources? |
| Q6: tenant filter | Both advisors | Do any out-of-tenant documents leak into the context? |
| Long query | QAA and RAA rewrite | Does rewriting drop important conditions or numbers? |
| Reranker failure | RAA with post-processor | Is fallback behavior defined and logged? |

### 16.1. Testing Follow-Up Questions

Create history:

```text
User: I want to use RetrievalAugmentationAdvisor.
Assistant: This advisor orchestrates configurable RAG modules.
User: Does that approach support per-request tenant filtering?
```

If only the final question is sent to vector search, the phrase "that approach" may lack meaning. Test `CompressionQueryTransformer` with `Query.history()` in RAA. Ensure history is actually passed into the transformer; `RetrievalAugmentationAdvisor` does not read session memory automatically just because the application has a session advisor.

### 16.2. Testing Empty Context

Use question Q7 with no matching documents. Verify:

- The backend returns an empty list or results below threshold.
- QAA uses its prompt instructing the model to report insufficient information.
- RAA with `allowEmptyContext(false)` uses its empty-context prompt.
- No fabricated citation IDs appear.
- No confident answer is generated from out-of-corpus knowledge when policy requires grounded answers.

### 16.3. Testing Metadata and Citations

Verify that `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` and `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` contain expected data. For RAA enhanced, verify that documents filtered out by the post-processor are absent from the final list. Then validate evidence IDs against the request allowlist.

## 17. JUnit Example for Retrieval Context

You can extract document ID reading into a helper for testing and logging:

```java
private List<String> documentIds(
        ChatClientResponse response,
        String contextKey) {

    Object value = response.context().get(contextKey);
    if (!(value instanceof List<?> documents)) {
        return List.of();
    }

    return documents.stream()
        .filter(Document.class::isInstance)
        .map(Document.class::cast)
        .map(Document::getId)
        .toList();
}
```

A test verifying that the RAA context does not exceed the post-processor limit:

```java
@Test
void raaContextContainsAtMostFourDocuments() {
    ChatClientResponse response = ragChatClient.prompt()
        .user("Compare the RAG advisors in the documentation.")
        .call()
        .chatClientResponse();

    List<String> ids = documentIds(
        response,
        RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT
    );

    assertThat(ids).hasSizeLessThanOrEqualTo(4);
}
```

The test above is an integration test because it calls `ChatClient` and the retrieval pipeline. In unit tests, you can test `DocumentPostProcessor` independently with a fixed list of `Document`s without depending on a model or vector store.

## 18. Interpreting Results and Making Architecture Decisions

After running the tests, interpret results by root cause:

- If QAA and RAA baseline produce the same document IDs and similar answer quality, the current use case may not need extra modules yet.
- If RAA enhanced improves recall for Q2/Q4 while significantly increasing latency, enable expansion only for complex question categories or conditionally.
- If query rewriting drops proper nouns, versions, or tenant scopes, fix the transformer prompt and re-test; never accept recall gains at the cost of altering user intent.
- If RAA generates many duplicate candidates, review the query expander and joiner.
- If a reranker improves citation support but increases cost, consider reranking a smaller `topK` instead of all candidates.
- If a simple QAA prompt template meets requirements well, keep the pipeline lean and measure periodically.
- If the system needs multiple retrievers, data sources, transformations, and post-processing, RAA offers cleaner module boundaries for growth.

No single metric threshold fits every domain. Set thresholds based on SLOs, data sensitivity, cost, and the impact of incorrect answers.

## 19. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| QAA and RAA give very different results on the same corpus | `topK`, threshold, filter, or model differ | Lock parameters and run separate baselines first |
| RAA does not improve follow-up queries | History not passed into transformer | Use `Query.history()` and inspect transformed queries |
| RAA returns many duplicate chunks | Multi-query generates similar variants or joiner does not deduplicate by ID | Inspect IDs, expander, and joiner |
| RAA context is much longer | Expansion increases candidates or post-processing does not cap size | Measure unique count, token budget, and add an appropriate processor |
| QAA does not filter tenants properly | Filter not passed or taken from client | Build filter server-side and inspect actual context |
| RAA answers when no documents exist | `allowEmptyContext(true)` or overly permissive custom prompt | Use an appropriate empty-context policy and test abstention |
| Citation points to a dropped chunk | Allowlist built from retrieval before post-processing | Build the evidence set from the final context |
| Attaching both QAA and RAA causes double retrieval | Both advisors sit in the same chain | Use separate clients or define explicit order/roles |
| RAA is slower without knowing which stage | Missing per-module observation | Measure query transform, expansion, retrieval, join, and post-process separately |
| Query rewrite changes question meaning | Transformer prompt/model drops qualifiers | Test proper nouns, numbers, negations, versions, and scopes |

## 20. Recommended Practice Workflow

Follow these steps in order:

1. Prepare the corpus and question set Q1–Q7 with expected evidence.
2. Load the same data into one vector store and record its version.
3. Create the QAA baseline with fixed `topK`, threshold, and filter.
4. Create the RAA baseline using `VectorStoreDocumentRetriever` with matching parameters.
5. Run Q1–Q7 through both independent clients.
6. Extract document IDs via `ChatClientResponse.context()`.
7. Compare answers, evidence coverage, abstention, latency, and token usage.
8. Add `RewriteQueryTransformer` to RAA and re-run Q3.
9. Add `MultiQueryExpander` and `ConcatenationDocumentJoiner` to RAA, then re-run Q2/Q4.
10. Add `DocumentPostProcessor` and measure impact on context size and citation support.
11. Run Q5/Q7 to verify empty-context handling.
12. Run Q6 to verify tenant filtering and the citation allowlist.
13. Tabulate results and recommend an advisor per question category.
14. Document limitations, costs, and monitoring requirements for deployment.

## 21. Lab Deliverable

Produce a brief report containing:

- QAA baseline and RAA baseline configurations.
- Enhanced RAA configuration and added modules.
- Table of selected document IDs per query.
- Two example answers with citation/evidence IDs.
- Empty-context and tenant-filter test results.
- Table of Recall@K, evidence coverage, citation support, latency, and token cost.
- Notes on when QAA is sufficient and when RAA provides an advantage.
- Production configuration recommendation with rationale.

### Completion Criteria

| Criterion | Requirement |
|---|---|
| Baseline setup | Both advisors use the same model, vector store, corpus, `topK`, threshold, and filter |
| API understanding | Can explain where QAA and RAA differ in the pipeline |
| Retrieval observability | Correctly extracts document lists from the respective context keys |
| Query transformation | Demonstrates the effect of rewriting or compression on follow-up tests |
| Query expansion/join | Measures unique candidates and impact on recall/context size |
| Empty context | System does not fabricate answers when the corpus lacks evidence per policy |
| Security | Tenant filters are built server-side with zero unauthorized document leakage |
| Evaluation | Includes retrieval, answer quality, latency, and cost metrics |
| Recommendation | Chooses an advisor based on use case and measured results, not API novelty |

## Conclusion

`QuestionAnswerAdvisor` fits Naive RAG with direct vector retrieval and simple prompt augmentation. `RetrievalAugmentationAdvisor` fits pipelines needing query transformation, query expansion, document joining, post-processing, or multiple retrieval sources. Both advisors can yield similar results in baseline configurations; RAA's advantage only emerges when the use case requires additional modules and those modules improve quality enough to outweigh extra cost. When comparing them, hold corpus, model, filters, and retrieval parameters constant; inspect actual document context via advisor context; verify empty context, tenant isolation, and citations; and decide based on operational and quality metrics.

## References

- [Spring AI 2.1.0 Reference: Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1.0 Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API: QuestionAnswerAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/vectorstore/QuestionAnswerAdvisor.html)
- [Spring AI API: RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html)
- [Spring AI API: VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Spring AI API: DocumentPostProcessor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html)
