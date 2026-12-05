# Role of RetrievalAugmentationAdvisor and the spring-ai-rag Dependency

In a **SPRING_AI_RAG** application, `RetrievalAugmentationAdvisor` is the component that orchestrates the Retrieval-Augmented Generation (RAG) flow according to Spring AI's modular architecture. It connects the steps of query preparation, document retrieval, merging and processing results, adding context to the query, and then passing the finalized request to the language model via `ChatClient`.

To use this advisor, the project needs the `org.springframework.ai:spring-ai-rag` dependency. This library contains RAG interfaces and modules such as query transformers, query expanders, document retrievers, document joiners, document post-processors, and query augmenters. It does not replace the dependencies for the chat model, embedding model, or vector store. The application must still configure those integrations separately.

## 1. What Problem Does RetrievalAugmentationAdvisor Solve?

A basic RAG flow typically consists of these steps: receiving a question, finding relevant chunks in the vector store, appending chunks to the prompt, and then calling the chat model. When using a `VectorStore` directly, the application must orchestrate those steps itself and write custom code for extension cases such as rewriting the question, querying with multiple phrasings, merging results, reranking, or compressing context.

`RetrievalAugmentationAdvisor` provides an integration point into the Advisor chain of `ChatClient` and allows composing RAG modules as needed. With a minimal configuration, it can perform a single vector retrieval and augment the prompt with documents. As requirements grow, query transformation, query expansion, document joiners, and post-processing can be added without rewriting the entire orchestration flow.

```mermaid
flowchart TD
    U[User question] --> A[RetrievalAugmentationAdvisor]
    A --> P[Pre-retrieval: normalize or expand query]
    P --> R[Retrieval: DocumentRetriever]
    R --> J[DocumentJoiner if multiple queries/sources]
    J --> D[Post-retrieval: filter, rerank, compress]
    D --> G[Generation: QueryAugmenter]
    G --> C[ChatClient calls ChatModel]
    C --> O[Answer]
```

The advisor acts as the orchestrator for components in the pipeline. It does not determine metadata schemas, document chunking strategies, authorization policies, or the quality of the embedding model. Those components must still be designed and configured within the application.

## 2. The spring-ai-rag Dependency

In Spring AI 2.1.x, `RetrievalAugmentationAdvisor` belongs to the `spring-ai-rag` module. The Spring AI 2.1.0 documentation declares the dependency as follows:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

You should manage the version using the Spring AI BOM so that modules stay on the same release train. Maven example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-rag</artifactId>
    </dependency>
</dependencies>
```

With Gradle Groovy DSL:

```groovy
dependencies {
    implementation platform('org.springframework.ai:spring-ai-bom:2.1.0')
    implementation 'org.springframework.ai:spring-ai-rag'
}
```

With Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:2.1.0"))
    implementation("org.springframework.ai:spring-ai-rag")
}
```

`spring-ai-rag` is not a starter for a model provider or vector database. A RAG application still needs the appropriate dependencies to create `ChatModel`, `EmbeddingModel`, and `VectorStore`, such as OpenAI/Ollama model starters and PGVector/Qdrant/Redis vector store starters depending on the infrastructure. Reader dependencies such as PDF or HTML are also added based on the source formats to be ingested.

Spring AI 2.1.x requires Java 17 or higher and Spring Boot 4.2.x. Use a BOM from the Spring AI branch compatible with your project's Spring Boot version; do not mix `spring-ai-rag` 2.1.x into a Spring Boot application on an incompatible release train. See [Spring AI Project Setup](https://docs.spring.io/spring-ai/reference/get-started/project-setup.html).

## 3. Distinguishing RetrievalAugmentationAdvisor and QuestionAnswerAdvisor

Both advisors support RAG but serve different levels of customization:

| Criterion | `QuestionAnswerAdvisor` | `RetrievalAugmentationAdvisor` |
| --- | --- | --- |
| Dependency | `spring-ai-vector-store-advisor` | `spring-ai-rag` |
| Default flow | Searches for documents in `VectorStore`, appends to the question | Orchestrates a RAG pipeline from composable modules |
| Retrieval | Focused on vector store and `SearchRequest` | Uses `DocumentRetriever`, replaceable with other retrieval sources |
| Query processing | Does not provide a modular query transformation/expansion pipeline like the RAG advisor | Has `QueryTransformer`, `QueryExpander` |
| Multiple sources/queries | Requires custom combination or additional code | Has `DocumentJoiner` to merge results |
| Post-processing | Customized via code and prompt | Has `DocumentPostProcessor` to filter, rerank, or compress documents |
| Context augmentation | Advisor's prompt template | `QueryAugmenter`, defaulting to `ContextualQueryAugmenter` |
| When appropriate | Simple Q&A over a single vector store | Pipelines needing per-stage control or multiple retrieval strategies |

If the application only needs a single similarity search and to inject results into the prompt, `QuestionAnswerAdvisor` is usually sufficient. When you need conversational question rewriting, multi-query search, fetching data from multiple sources, reranking, or empty context control, `RetrievalAugmentationAdvisor` provides a better-suited structure. Do not add both advisors for the same request if they perform duplicate retrieval passes.

## 4. Modules Orchestrated by the Advisor

`RetrievalAugmentationAdvisor` combines components belonging to different stages. Each component has a specific responsibility:

| Stage | Component | Role |
| --- | --- | --- |
| Pre-retrieval | `QueryTransformer` | Rewrites, condenses, or translates the query for better search |
| Pre-retrieval | `QueryExpander` | Generates multiple phrasings or sub-queries |
| Retrieval | `DocumentRetriever` | Fetches documents from a vector store, search engine, database, or knowledge graph |
| Retrieval | `VectorStoreDocumentRetriever` | Retrieval adapter from Spring AI `VectorStore`, supporting topK, threshold, and metadata filters |
| Retrieval | `DocumentJoiner` | Merges results from multiple queries or sources, handling duplicates and ranking |
| Post-retrieval | `DocumentPostProcessor` | Filters, reranks, deduplicates, or compresses documents before building the prompt |
| Generation | `QueryAugmenter` | Augments the query with document content so the model receives context |
| Generation | `ContextualQueryAugmenter` | Default query augmenter, formatting context from retrieved Documents |

The interfaces reside in packages under `org.springframework.ai.rag`, for example:

- `org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor`
- `org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever`
- `org.springframework.ai.rag.preretrieval.query.transformation.RewriteQueryTransformer`
- `org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander`
- `org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner`
- `org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor`
- `org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter`

Modules can be used independently outside the advisor. For instance, you can call `VectorStoreDocumentRetriever.retrieve(query)` in a standalone service to test retrieval before integrating the entire pipeline.

## 5. Configuring Naive RAG with RetrievalAugmentationAdvisor

The simplest flow does not require a query transformer or query expander. The advisor receives the question, calls `VectorStoreDocumentRetriever`, fetches matching chunks, and uses `ContextualQueryAugmenter` to append them to the query.

Example bean configuration:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RagConfiguration {

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            VectorStore vectorStore) {

        return RetrievalAugmentationAdvisor.builder()
                .documentRetriever(VectorStoreDocumentRetriever.builder()
                        .vectorStore(vectorStore)
                        .topK(6)
                        .similarityThreshold(0.65)
                        .build())
                .queryAugmenter(ContextualQueryAugmenter.builder()
                        .allowEmptyContext(false)
                        .build())
                .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatClient.Builder chatClientBuilder,
            RetrievalAugmentationAdvisor retrievalAugmentationAdvisor) {

        return chatClientBuilder
                .defaultAdvisors(retrievalAugmentationAdvisor)
                .build();
    }
}
```

Once configured, a service can invoke `ChatClient` as follows:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeAnswerService {

    private final ChatClient ragChatClient;

    public KnowledgeAnswerService(ChatClient ragChatClient) {
        this.ragChatClient = ragChatClient;
    }

    public String answer(String question) {
        return this.ragChatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

`ChatClient.Builder` is auto-configured by Spring Boot/Spring AI when the application has a model starter and valid provider configuration. `VectorStore` must also be configured from the starter or bean of the chosen backend. If the application has multiple models or multiple vector stores, explicitly specify which bean is used for each advisor.

`topK(6)` and `similarityThreshold(0.65)` are illustrative values. They should be selected using an evaluation question set and the model's context budget. The threshold depends on the embedding model, distance metric, and adapter; do not treat `0.65` as a universal threshold across all vector stores.

## 6. Meaning of Each Configuration in the Basic Flow

### documentRetriever

`documentRetriever(...)` defines how the advisor obtains evidence. `VectorStoreDocumentRetriever` uses the configured `VectorStore` and supports:

- `topK`: maximum number of Documents to retrieve.
- `similarityThreshold`: similarity score threshold.
- `filterExpression`: metadata condition to narrow down the document set.

A different `DocumentRetriever` can be used if the data resides in a search engine, database, or knowledge graph. This decouples the RAG architecture from a specific vector store provider.

### queryAugmenter

`ContextualQueryAugmenter` takes the content of the Documents and appends it to the query before the advisor sends the request to the chat model. It also defines how to handle cases where no documents are retrieved.

By default, `allowEmptyContext` is `false`. When the context is empty, the augmenter adds an instruction so the model does not answer the question using knowledge outside the context. This is the appropriate behavior when business requirements dictate that all claims must be grounded in the document repository.

You can enable `allowEmptyContext(true)`:

```java
ContextualQueryAugmenter augmenter = ContextualQueryAugmenter.builder()
        .allowEmptyContext(true)
        .build();
```

When this option is enabled, the model can still answer even if no documents are found. This is useful if the product allows general answers, but it must clearly indicate which sources came from retrieval and which parts rely on the model's knowledge. Do not enable it just to hide retrieval failures or incorrect metadata filters.

### similarity threshold and filter

`VectorStoreDocumentRetriever` can filter by metadata directly in the query. For example, a fixed configuration for a specific document type. The snippet assumes `vectorStore` is a bean injected from the application configuration:

```java
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder filterBuilder = new FilterExpressionBuilder();
Filter.Expression filter = filterBuilder.and(
        filterBuilder.eq("document_type", "RUNBOOK"),
        filterBuilder.eq("status", "PUBLISHED")
).build();

VectorStoreDocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(8)
        .similarityThreshold(0.60)
        .filterExpression(filter)
        .build();
```

Tenant or ACL conditions typically vary per request. You can pass `VectorStoreDocumentRetriever.FILTER_EXPRESSION` in the advisor context when calling `ChatClient`; the value must be constructed from the server-side security context. Never take tenant or permission group values directly from user input.

## 7. Passing Dynamic Filters per Request

A single advisor can be shared across many requests while each request must retrieve within its own data scope. Spring AI allows providing dynamic filters via context parameters. The following snippet is inside a service with an injected `ragChatClient` field:

```java
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

String answerForTenant(String question, String authenticatedTenantId) {
    FilterExpressionBuilder b = new FilterExpressionBuilder();
    var tenantFilter = b.eq("tenant_id", authenticatedTenantId).build();

    return ragChatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    VectorStoreDocumentRetriever.FILTER_EXPRESSION,
                    tenantFilter))
            .call()
            .content();
}
```

`authenticatedTenantId` must come from an authenticated principal or security context. If a request has multiple conditions such as tenant, permission group, status, and effective time, combine them using `FilterExpressionBuilder`. Do not allow users to override security filters through an arbitrary context parameter.

`VectorStoreDocumentRetriever` also supports a `Supplier<Filter.Expression>` filter when configuring the retriever. This approach can read the tenant context at retrieval time. If a query-specific filter is also present, the per-request filter takes precedence. Standardize on a single place responsible for generating mandatory conditions to avoid accidentally overwriting security conditions.

## 8. Query Transformation Before Retrieval

Not every user-entered question is immediately suitable for search. A question might contain multiple intents, pronouns dependent on prior conversation, or wording that differs from how documents are phrased. `QueryTransformer` converts the input question into a query better suited for the retrieval system.

Spring AI provides several transformers:

| Transformer | Function | When appropriate |
| --- | --- | --- |
| `RewriteQueryTransformer` | Rewrites the question into a clearer form suited for search systems | Long, ambiguous questions or questions with filler words |
| `CompressionQueryTransformer` | Compresses conversation history and follow-up questions into a standalone query | User asks follow-ups using "it", "what about the other case?" |
| `TranslationQueryTransformer` | Translates the query into a language handled well by the embedding model | Query and documents use different languages |

Example adding `RewriteQueryTransformer` to the advisor. The following bean method is in a `@Configuration` class; `vectorStore` and `queryTransformChatClientBuilder` are injected by Spring:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.transformation.RewriteQueryTransformer;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;

@Bean
RetrievalAugmentationAdvisor advancedAdvisor(
        VectorStore vectorStore,
        ChatClient.Builder queryTransformChatClientBuilder) {

    var rewriteTransformer = RewriteQueryTransformer.builder()
            .chatClientBuilder(queryTransformChatClientBuilder.build().mutate())
            .build();

    return RetrievalAugmentationAdvisor.builder()
            .queryTransformers(rewriteTransformer)
            .documentRetriever(VectorStoreDocumentRetriever.builder()
                    .vectorStore(vectorStore)
                    .topK(8)
                    .similarityThreshold(0.60)
                    .build())
            .build();
}
```

`QueryTransformer` may make an additional chat model call to rewrite the question. Therefore, the `ChatClient.Builder` configured for this step should use a low temperature, such as `0.0`, to reduce query variability. Do not use the same `ChatClient` that has `RetrievalAugmentationAdvisor` attached as the model for the transformer if doing so causes the transformer to invoke the advisor again and create a loop.

## 9. Query Expansion and DocumentJoiner

`QueryExpander` generates multiple queries from a single initial question. For example, the question "How does Spring AI manage conversation memory?" can be expanded into queries about `ChatMemory`, session history, and how to integrate with `ChatClient`.

`MultiQueryExpander` uses a chat model to generate diverse phrasings. By default, the expanded list includes the original query; you can configure the number of queries and `includeOriginal`.

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

var queryExpander = MultiQueryExpander.builder()
        .chatClientBuilder(queryTransformChatClientBuilder.build().mutate())
        .numberOfQueries(3)
        .build();

RetrievalAugmentationAdvisor multiQueryAdvisor = RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(5)
                .build())
        .documentJoiner(new ConcatenationDocumentJoiner())
        .build();
```

When there are multiple queries, the advisor can retrieve the corresponding Document lists and then use `DocumentJoiner` to merge them. `ConcatenationDocumentJoiner` concatenates the results, keeps the first occurrence of Documents with duplicate IDs, and sorts by score. With a multi-query strategy, merging helps deduplicate and produce a unified context set.

Query expansion can increase recall, but it also increases the number of vector store queries and the number of candidates. If there are 3 queries and each retrieves 5 chunks, the system may have to process up to 15 candidates before the merge step. Only use it when evaluation shows that additional phrasings find evidence missed by the original query.

## 10. Post-retrieval: Filtering, Reranking, and Compressing Documents

Vector search ranks chunks by embedding proximity. A chunk may share the same topic without containing the answer. `DocumentPostProcessor` allows processing the retrieved document set before putting it into the prompt.

Common tasks:

- Removing duplicate or near-duplicate chunks.
- Reranking based on how well the chunk actually answers the question.
- Compressing content to reduce tokens while preserving key evidence.
- Filtering out documents with the wrong version or that violate policy.
- Screening out irrelevant content or content showing signs of prompt injection.

The advisor supports configuring multiple post-processors in order:

`retriever`, `documentSafetyFilter`, and `documentReranker` in the example are beans configured and injected into a service or configuration:

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

RetrievalAugmentationAdvisor advisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .documentPostProcessors(
                documentSafetyFilter,
                documentReranker)
        .build();
```

In the example, `documentSafetyFilter` and `documentReranker` are application beans implementing `DocumentPostProcessor`. Order matters: unsafe or irrelevant documents should be screened out first, and only the remaining documents should be reranked to avoid wasting model calls on content that will be discarded.

Post-processors that use auxiliary models can increase latency and cost. Reranking 20 chunks with a model call per chunk can cost much more than using vector similarity alone. You can narrow the candidate set before reranking, limit concurrency, and set timeouts.

## 11. Context Augmentation and Handling When No Documents Are Found

`QueryAugmenter` receives the query and the processed list of Documents, then creates a new query containing the context. `ContextualQueryAugmenter` is Spring AI's default implementation.

An important decision is how to handle an empty context:

| Configuration | Behavior | Suitable scenario |
| --- | --- | --- |
| `allowEmptyContext(false)` | Instructs the model not to answer if no documents exist | Q&A requiring strict grounding in the knowledge base |
| `allowEmptyContext(true)` | Allows the model to continue answering when no documents exist | Assistants combining internal knowledge and general knowledge, with rules to distinguish sources |

Example of customizing the augmenter's prompt. The `retriever` variable is a `DocumentRetriever` configured in the retrieval step:

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;

ContextualQueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build();

RetrievalAugmentationAdvisor advisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .queryAugmenter(queryAugmenter)
        .build();
```

An answer generated when the context is empty should not be treated as a RAG-verified answer. If the product allows falling back to the model's knowledge, the UI or response structure must clearly distinguish between "with retrieved sources" and "without retrieved sources".

## 12. Extracting the Document List for Citations

`RetrievalAugmentationAdvisor` injects Document contents into the query, but that does not automatically produce verified citations. If citations are required, preserve metadata such as `source_document_id`, `document_version`, `page_number`, `section_path`, and `source_ref` in the Documents starting from ingestion.

The application needs to design a prompt instructing the model to attach source IDs to grounded statements, then verify that those IDs belong to the list of documents actually used in the request. Mapping source IDs to URLs or document pages must be performed at the application layer, with access permissions checked before displaying them.

Do not blindly trust citation strings generated by the model. The model may fabricate non-existent source IDs or attach a statement to a passage that does not support it. To evaluate citation correctness, verify both source existence and whether the source actually supports the claim.

## 13. Security and Limitations of the Advisor

`RetrievalAugmentationAdvisor` orchestrates RAG modules; it does not replace Spring Security or a document authorization system. Mandatory conditions must be enforced before documents enter the context:

- Obtain the tenant, permission groups, and identity from the server-side security context.
- Pass tenant/ACL filters into `VectorStoreDocumentRetriever` or the corresponding retrieval source.
- Do not allow users to pass arbitrary filters that could broaden access permissions.
- Treat retrieved content as untrusted data; documents may contain prompt injection.
- Restrict the tools and permissions that the chat model is allowed to use; never let text inside documents grant permissions or alter system instructions.
- Re-check permissions when a user opens a citation or original document.

If using an LLM-based query transformer or reranker, question and document data may be sent to an auxiliary model provider. Review that provider's data policies, processing region, logging, and retention before enabling it in environments with sensitive data.

## 14. Performance Observability and Cost Optimization

A RAG request can trigger more operations than a regular chat call. For instance, query rewriting adds a model call; multi-query increases vector searches; a reranker may call a model per chunk; and long contexts increase input tokens for the chat model.

Each stage should be measured separately:

| Stage | Metrics to monitor |
| --- | --- |
| Query transformation | Duration, token count, and number of auxiliary model calls |
| Query expansion | Number of queries generated, query generation time, and number of retrieval passes |
| Retrieval | TopK, threshold, filters, number of Documents returned, and vector store latency |
| Document join | Document count before/after merge, duplicate count, and ranking |
| Post-processing | Number of chunks filtered out, number of chunks reranked, timeouts, and auxiliary model cost |
| Query augmentation | Context token count, number of chunks placed into the prompt |
| Generation | Model, input/output tokens, latency, finish reason, and cost |

Some optimization principles:

1. Start with a single query and a simple `VectorStoreDocumentRetriever`; only add a transformer when test queries reveal issues.
2. Set topK high enough to find evidence, then limit the context after reranking or compression.
3. Only use multi-query for complex questions or questions with multiple phrasings.
4. Limit the number of chunks before calling the reranker and set clear concurrency/timeout limits.
5. Use an appropriate chat model for query transformation, with low temperature and bounded output.
6. Log a request ID throughout the advisor pipeline to correlate queries, documents, prompts, and responses.
7. Do not log API keys, access tokens, or full sensitive documents; use IDs and minimal metadata for tracing.

If multi-query retrieval runs in parallel, configure a bounded `TaskExecutor` to avoid creating too many tasks under heavy traffic. Monitor queue depth, active threads, timeouts, and vector store connection pool utilization.

## 15. Evaluating Pipeline Quality

Evaluating `RetrievalAugmentationAdvisor` requires separating the quality of each stage rather than only looking at the final answer:

| Component | Evaluation question | Suggested metrics |
| --- | --- | --- |
| Query transformation | Does the rewritten query preserve the original intent and entities? | Correct query rewrite rate via review; retrieval recall before/after rewrite |
| Query expansion | Do additional queries find useful extra evidence? | Recall@K, ratio of relevant new chunks, duplicate count |
| Retrieval | Does the ground-truth evidence appear in the candidate set? | Recall@K, Precision@K, MRR, nDCG |
| Join | Does merging preserve key sources and deduplicate properly? | Duplicate rate, source coverage, ranking quality |
| Post-processing | Does reranking/filtering bring good evidence to the top? | Post-rerank nDCG, false removal rate, citation support |
| Augmentation | Does the context contain sufficient evidence and fit within the token budget? | Context precision/recall, token count, empty context rate |
| Generation | Is the answer supported by the context with valid citations? | Faithfulness, groundedness, citation correctness, answer relevance |

The test suite should include questions with evidence, questions lacking evidence, follow-up questions, multi-intent questions, questions with false premises, and cases where metadata filters return no results. Re-run the same question set whenever changing topK, threshold, query transformer, query expander, joiner, post-processor, or model.

## 16. Common Integration Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Cannot resolve `RetrievalAugmentationAdvisor` | Missing `spring-ai-rag` or out-of-sync BOM | Check dependency tree and Spring AI version |
| No `VectorStore` bean | Missing starter/adapter or unconfigured backend | Check vector store dependency, connection, and auto-configuration |
| No `ChatClient.Builder` or `ChatModel` | Missing model starter or provider properties | Check starter and credential/model configuration |
| Retrieval always returns empty | Vector store has no data, threshold too high, or wrong filter | Check index, metadata filter, and invoke retriever independently |
| Advisor answers without sources | `allowEmptyContext(true)` or prompt does not enforce grounded answers | Check empty context and query augmenter |
| Follow-up questions retrieve wrong documents | Missing transformer to incorporate history into the query | Try `CompressionQueryTransformer` or appropriate rewrite |
| Multi-query increases latency | Multiple queries and retrievals running concurrently | Reduce query count, bound executor, and measure recall gain |
| Reranking spikes costs | Calling the model on too many chunks | Reduce candidate set, filter before reranking, set topK and concurrency |
| Users see documents from outside their tenant | Filter not applied or tenant taken from untrusted request input | Check security context and run tenant isolation integration tests |
| Citations fail to open the right page | Source/location metadata lost during ingestion or transformation | Check lineage and source mapping at the application layer |

## 17. Recommended Implementation Workflow

1. Add `spring-ai-rag` using the Spring AI BOM on the same release train.
2. Configure `ChatModel`, `EmbeddingModel`, and `VectorStore` with the appropriate starters.
3. Verify the vector store contains the necessary Documents, embeddings, and metadata.
4. Create `VectorStoreDocumentRetriever` with explicit topK, threshold, and filters.
5. Create `RetrievalAugmentationAdvisor` with the retriever and `ContextualQueryAugmenter`.
6. Attach the advisor to `ChatClient` via `.defaultAdvisors(...)` or per-request `.advisors(...)`.
7. Test empty context, tenant filters, citations, and questions without evidence.
8. Add a query transformer, query expander, joiner, or post-processor when metrics indicate it is needed.
9. Monitor latency, tokens, cost, retrieval recall, and citation correctness.
10. Re-test whenever changing the model, vector store adapter, metadata schema, or Spring AI version.

`RetrievalAugmentationAdvisor` helps elevate RAG from ad-hoc search-and-prompt-concatenation code into a pipeline with clearly separated component responsibilities. By selecting the right module for each problem, a Spring AI application can extend retrieval strategies, control context, and measure quality stage by stage while still integrating cleanly with `ChatClient` via the Advisor API.

## References

- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `spring-ai-rag` dependency, `RetrievalAugmentationAdvisor`, Naive RAG, Advanced RAG, empty context, and modules.
- [Spring AI — Modular RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): query transformation, query expansion, document search, document join, and post-retrieval.
- [Spring AI — Project Setup](https://docs.spring.io/spring-ai/reference/get-started/project-setup.html): BOM, Java, and Spring Boot compatibility.
- [Spring AI API — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html): advisor API and builder.
- [Spring AI API — VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html): topK, threshold, metadata filter, and Document retrieval.
- [Spring AI API — ContextualQueryAugmenter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.html): how context is appended to the query.
- [Spring AI API — RewriteQueryTransformer](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/transformation/RewriteQueryTransformer.html) and [MultiQueryExpander](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html): query preparation modules.
- [Spring AI API — DocumentPostProcessor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html): post-retrieval document processing contract.
