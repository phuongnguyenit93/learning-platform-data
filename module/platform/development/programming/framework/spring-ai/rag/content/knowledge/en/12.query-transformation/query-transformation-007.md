# Using a Dedicated ChatClient for Transformation to Avoid Recursive RAG Calls

In a Retrieval-Augmented Generation (RAG) application, `RetrievalAugmentationAdvisor` can invoke a `QueryTransformer` to clarify or rewrite a question before searching for documents. Some built-in Spring AI transformers use an internal `ChatClient` to call a chat model. If that internal `ChatClient` is also configured with the same RAG advisor invoking the transformer, execution flow can loop back into the query transformation step and recurse infinitely.

To prevent loops, create a dedicated `ChatClient` or `ChatClient.Builder` for the query transformation task. This client can share the same `ChatModel` as the application, but it must not have `RetrievalAugmentationAdvisor` or any other advisor attached that could call back into the same RAG pipeline. The `ChatClient` serving RAG answers keeps the retrieval advisor; the client serving the transformer only calls the model to transform queries.

This lesson belongs to the **Query Transformation** chapter of the **SPRING_AI_RAG** module. The module guides building Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. It emphasizes answer quality evaluation, citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Explain why a transformer using `ChatClient` can trigger recursive RAG calls.
- Distinguish the client used for query transformation from the client used to answer with retrieval.
- Create an independent `ChatClient.Builder` from `ChatModel` and configure transformers safely.
- Organize Spring beans to avoid circular dependencies and unintended advisor wiring.
- Inspect call chains, bound depth, and handle errors during query transformation.
- Evaluate cost, latency, and retrieval quality after separating clients.

## 1. The Problem: The Transformer Re-Enters the Same RAG Pipeline

`QueryTransformer` takes a `Query` and returns a transformed `Query`. Transformers such as compression or rewrite typically require a chat model to rephrase the question. Spring AI allows configuring them with `ChatClient.Builder`.

An application might build its answering `ChatClient` like this:

```java
ChatClient ragChatClient = chatClientBuilder
    .defaultAdvisors(retrievalAugmentationAdvisor)
    .build();
```

If this same builder is also passed to `CompressionQueryTransformer`, the flow risks becoming:

```mermaid
flowchart TD
    U[User sends question] --> R[RAG answering ChatClient]
    R --> A[RetrievalAugmentationAdvisor]
    A --> T[CompressionQueryTransformer]
    T --> C[Transformer's internal ChatClient]
    C --> A
    A --> T
    T --> C
```

The call chain can unfold as follows:

1. The user sends a question via `ragChatClient`.
2. `RetrievalAugmentationAdvisor` starts the pipeline and calls `QueryTransformer`.
3. The transformer calls the chat model via its internal `ChatClient`.
4. The internal `ChatClient` executes `RetrievalAugmentationAdvisor` again.
5. The advisor invokes the transformer again, the transformer invokes its internal client, and the loop continues.

The consequences can be stack overflow, hung requests, timeouts, unexpected bursts of model calls, or rapid quota exhaustion. Even if the loop terminates via a timeout, it remains an architectural bug because call count and execution depth are uncontrolled.

What must be checked is the **advisor configuration of the client used by the transformer**, not merely variable names or bean names. Naming a bean `queryTransformChatClient` does not make the client independent if it is still constructed from a builder carrying a RAG advisor.

## 2. Separating the Two ChatClient Responsibilities

In a RAG application, distinguish between two roles:

| Client | Responsibility | Appropriate Advisors |
|---|---|---|
| `queryTransformChatClient` | Clarify, rewrite, or translate questions before retrieval | Typically no RAG advisors; keep minimal configuration for transformation |
| `ragChatClient` | Receive questions, retrieve documents, and generate final answers | Has `RetrievalAugmentationAdvisor` or appropriate RAG advisors |

Both clients can use the same `ChatModel`, endpoint, and credentials. They differ in orchestration. The query-transformation client must never invoke the retriever; the RAG client is permitted to run the retriever once per answering flow.

```mermaid
flowchart TD
    U[User] --> RC[ragChatClient]
    RC --> RA[RetrievalAugmentationAdvisor]
    RA --> QT[QueryTransformer]
    QT --> TC[queryTransformChatClient]
    TC --> CM[ChatModel]
    CM --> QT
    QT --> DR[DocumentRetriever]
    DR --> VS[(VectorStore)]
    VS --> RA
    RA --> CM2[ChatModel generates answer]
    CM2 --> O[Answer]
```

In the diagram, `queryTransformChatClient` only calls the chat model to transform the query. Only after the transformer completes does `DocumentRetriever` search for documents; the chat model is then called for final answer generation. There is no arrow from the transformation client back to the RAG advisor.

## 3. Creating a Dedicated ChatClient from ChatModel

A clean way to separate configurations is creating a new builder directly from `ChatModel` using the `ChatClient` factory, rather than reusing a builder already configured with a RAG advisor.

Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.transformer.CompressionQueryTransformer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueryTransformationConfiguration {

    @Bean
    QueryTransformer compressionQueryTransformer(ChatModel chatModel) {
        ChatClient.Builder queryTransformBuilder =
            ChatClient.builder(chatModel);

        return CompressionQueryTransformer.builder()
            .chatClientBuilder(queryTransformBuilder)
            .build();
    }
}
```

`ChatClient.builder(chatModel)` creates a fresh builder bound to the passed chat model. In this example, `defaultAdvisors(retrievalAugmentationAdvisor)` is not called on the builder, so the transformer's internal call will not re-enter the retrieval advisor.

Factory APIs and packages may vary across Spring AI releases. If your project version provides `ChatClient.create(chatModel)` for direct client creation while the transformer requires a builder, use the corresponding builder factory of that version. The architectural principle remains the same: create a fresh client configuration from the chat model and do not attach RAG advisors to the client used by the transformer.

If the application has multiple `ChatModel` beans, specify the target model explicitly with `@Qualifier`:

```java
@Bean
QueryTransformer compressionQueryTransformer(
        @Qualifier("ragChatModel") ChatModel chatModel) {

    return CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .build();
}
```

Do not let Spring pick the wrong model through ambiguous injection. The model for query transformation can be shared with the answering model, or be a smaller model to cut costs; this decision should be based on rewrite quality, latency, and budget.

## 4. Full Configuration: Separate Query Client and RAG Client

The following example explicitly shows both configuration paths. `QueryTransformer` is built from an independent builder; `RetrievalAugmentationAdvisor` uses that transformer alongside `VectorStoreDocumentRetriever`; finally, `ragChatClient` gets the advisor attached.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.rag.transformer.CompressionQueryTransformer;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RagConfiguration {

    @Bean
    QueryTransformer queryTransformer(ChatModel chatModel) {
        ChatClient.Builder isolatedBuilder = ChatClient.builder(chatModel);

        return CompressionQueryTransformer.builder()
            .chatClientBuilder(isolatedBuilder)
            .build();
    }

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            VectorStore vectorStore,
            QueryTransformer queryTransformer) {

        var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(5)
            .build();

        return RetrievalAugmentationAdvisor.builder()
            .queryTransformers(queryTransformer)
            .documentRetriever(retriever)
            .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatModel chatModel,
            RetrievalAugmentationAdvisor retrievalAugmentationAdvisor) {

        return ChatClient.builder(chatModel)
            .defaultAdvisors(retrievalAugmentationAdvisor)
            .build();
    }
}
```

In this configuration, dependencies flow in a single direction:

```text
ChatModel
  ├── queryTransformer
  │     └── Dedicated ChatClient.Builder, no RAG advisor
  └── ragChatClient
        └── RetrievalAugmentationAdvisor
              ├── queryTransformer
              └── VectorStoreDocumentRetriever
```

`queryTransformer` depends on the chat model but does not depend on `ragChatClient` or `RetrievalAugmentationAdvisor`. The advisor depends on the transformer and retriever. `ragChatClient` depends on the advisor to assemble the answering flow. This structure avoids both runtime call loops and circular bean dependencies in Spring configuration.

This example is a conceptual configuration. Package names, builder methods, and how `RetrievalAugmentationAdvisor` is constructed must be checked against the Spring AI version managed by your project's BOM. If a `ChatClient.Builder` bean is already provided by Spring Boot auto-configuration, do not assume it is an isolated builder: verify what default options and advisors have already been applied.

## 5. Common Misconfigurations

An error-prone setup is sharing the same builder configured with a RAG advisor between both the answering client and the transformer:

```java
// Illustrates a configuration with recursion risk
ChatClient.Builder sharedBuilder = ChatClient.builder(chatModel)
    .defaultAdvisors(retrievalAugmentationAdvisor);

ChatClient ragChatClient = sharedBuilder.build();

QueryTransformer transformer = CompressionQueryTransformer.builder()
    .chatClientBuilder(sharedBuilder)
    .build();
```

When the transformer uses this builder to invoke the model, its internal client may carry the same `RetrievalAugmentationAdvisor`. If that advisor invokes the same transformer, a loop is created.

Another misconfiguration is injecting `ragChatClient` into a query-transformation service and calling `ragChatClient.prompt()` from inside a `QueryTransformer`. This also forms a direct loop if the client has the retrieval advisor attached.

Not every shared use of `ChatModel` causes recursion. `ChatModel` is merely the model-calling abstraction; loops occur when the transformer's internal call path passes through a client/advisor that can re-invoke the transformer or active RAG pipeline.

## 6. Using Dedicated ChatClients for Multiple Transformers

If the application uses compression, rewrite, and translation, each transformer can be configured with an independent builder created from the same `ChatModel`:

```java
@Bean
QueryTransformer sequentialQueryTransformer(ChatModel chatModel) {
    QueryTransformer compression = CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .build();

    QueryTransformer rewrite = RewriteQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .build();

    QueryTransformer translation = TranslationQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .targetLanguage("English")
        .build();

    return new SequentialQueryTransformer(
        List.of(compression, rewrite, translation));
}
```

Here `SequentialQueryTransformer` is an application-level sequential orchestrator. Each transformer receives a builder created from `ChatModel`, not the builder of `ragChatClient`. If those builders share non-RAG settings such as default system instructions or observation hooks, apply them intentionally; never add retrieval advisors to them.

You do not need to create a separate physical client or connection pool per transformer. Multiple builders can reference the same `ChatModel` and share provider-managed connection infrastructure. The goal is separating advisor orchestration configuration, not duplicating the entire model infrastructure.

## 7. When Using a Spring-Managed ChatClient.Builder Bean

Some applications want to manage the dedicated builder as a Spring bean to reuse configuration. You can create a clearly named and qualified bean from `ChatModel`:

```java
@Bean("queryTransformChatClientBuilder")
ChatClient.Builder queryTransformChatClientBuilder(ChatModel chatModel) {
    return ChatClient.builder(chatModel);
}

@Bean
QueryTransformer compressionQueryTransformer(
        @Qualifier("queryTransformChatClientBuilder")
        ChatClient.Builder queryTransformChatClientBuilder) {

    return CompressionQueryTransformer.builder()
        .chatClientBuilder(queryTransformChatClientBuilder)
        .build();
}
```

If there are multiple transformers, verify whether builders are mutated during configuration and how each transformer uses the builder. To reduce the risk of accidental shared mutation, create a separate builder per transformer or create a factory returning fresh builders. Crucially, this bean must never be configured with `defaultAdvisors(retrievalAugmentationAdvisor)`.

Qualifiers help Spring inject the right bean, but do not strip advisors on their own. Inspect where the builder is instantiated and all customizations applied to it before passing it to a transformer.

## 8. Distinguishing Recursion from Spring Dependency Cycles

These two errors are related but distinct:

| Error Type | When It Occurs | Cause | Common Symptoms |
|---|---|---|---|
| Dependency cycle | When Spring initializes the `ApplicationContext` | Bean A needs B, and B directly or indirectly needs A | Bean creation failure, circular dependency error message |
| Runtime recursion | While handling a request | Internal client calls advisor, advisor calls transformer, and transformer calls client again | Unbounded stack growth, repeated requests, timeouts, or excessive model calls |

Example of a dependency cycle:

```text
ragChatClient
  -> retrievalAugmentationAdvisor
      -> queryTransformer
          -> ragChatClient
```

Example of runtime recursion that can happen even when Spring builds beans successfully:

```text
ragChatClient.call()
  -> RetrievalAugmentationAdvisor.before()
      -> QueryTransformer.transform()
          -> internalChatClient.call()
              -> RetrievalAugmentationAdvisor.before()
                  -> QueryTransformer.transform()
                      -> ...
```

Do not work around this by enabling circular references or increasing stack size. Fix the dependency graph and remove RAG advisors from the transformer's internal client.

## 9. Limiting the Responsibilities of the Query Transformation Client

The query-transformation client only needs to perform its defined language task. It does not need to query the vector store, read documents, or generate RAG answers.

Follow these principles:

- Do not attach `RetrievalAugmentationAdvisor`, `QuestionAnswerAdvisor`, or any advisor that re-invokes the retrieval pipeline.
- Do not inject `ragChatClient` into a transformer.
- Do not attach memory advisors that could re-enter the same Q&A flow without a clear need.
- Supply only the necessary history for compression via `Query` per Spring AI's API.
- Limit query and history lengths passed into transformation prompts.
- Use dedicated system instructions requiring preservation of entities, identifiers, timestamps, and original intent.
- Do not put credentials, ACLs, or unnecessary sensitive data into prompts.

If you need to log or observe transformer calls, use appropriate application callbacks/observations. Logging must never call back into `ragChatClient` or execute retrieval.

## 10. Verifying There Are No Recursive RAG Calls

Verify the structure with tests and runtime observability rather than relying solely on the application starting cleanly.

Useful checks:

1. Construct a question with history requiring compression and call `ragChatClient` once.
2. Record how many times `QueryTransformer.transform(...)` is called within the request.
3. Record how many times vector store search is called; in a standard pipeline, retrieval should run the designed number of times rather than multiplying with transformer nesting.
4. Track model call counts separately for transformation and answer generation.
5. Verify that the transformer's builder contains no RAG advisors.
6. Verify that requests have timeouts and reasonable bounds on model call counts.
7. Simulate a transformer failure and verify that fallback does not re-invoke the RAG client.

A service-level mock test sketch can assert that the transformer runs once and the retriever runs once:

```java
@Test
void queryTransformationDoesNotReenterRagAdvisor() {
    // Arrange: mock QueryTransformer and DocumentRetriever.
    // Act: call ChatClient/service with a single question.
    // Assert: transformer and retriever are called only the designed number of times.
}
```

This is an outline of test criteria; how you mock `ChatClient`, advisors, and retrievers depends on your project's API and test structure. You can use spies or mocks at the `QueryTransformer` and `DocumentRetriever` boundaries while avoiding brittle tests on internal provider details.

## 11. Observing and Separating the Two Groups of Model Calls

To investigate costs, categorize calls by purpose:

| Group | Example Span or Operation | Metrics to Track |
|---|---|---|
| Query transformation | `query.compress`, `query.rewrite`, `query.translate` | Call count, tokens, latency, errors, and fallbacks |
| Retrieval | `vector.search` | Query count, topK, result count, latency, and errors |
| Answer generation | `rag.answer` | Context tokens, output tokens, latency, and cost |

Attach the same `requestId` or trace ID to see step ordering. If one request produces nested, repeated transformation spans, investigate unexpected recursion or retries immediately.

Do not write full conversation history or sensitive document content into default traces. Use query hashes, lengths, model IDs, result counts, and durations for debugging. When storing content in development environments, use non-sensitive test data only.

## 12. Cost Optimization and Model Selection

Separating clients does not require using two different models. Three common setups exist:

| Setup | Advantages | Trade-offs |
|---|---|---|
| Same `ChatModel`, two separately configured clients | Simple, consistent, fewer provider configs | Answering model may be large and costly for small rewrite tasks |
| Smaller model for transformer, larger model for answers | Lower cost and latency at transformation stage | Must verify compression/rewrite quality and terminology stability |
| Specialized model for translation or normalization | May perform better for narrow tasks | More integrations, credentials, and operational points |

Measure:

- Proportion of transformed queries that improve Recall@k or Precision@k.
- Rate of queries whose entities, identifiers, or scope are mistransformed.
- Token usage and cost per transformer individually.
- p50/p95 latency of transformation and retrieval.
- Fallback rate, timeouts, 429s, and invalid-output errors.

Do not run compression or rewriting for every request if the question is already clear and standalone. A lightweight router based on question type or request metadata can skip unnecessary steps, provided the routing decision is testable and does not affect ACLs.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Request loops multiple times before timing out | Transformer's internal client has a RAG advisor attached | Create a fresh builder from `ChatModel` without retrieval advisors |
| Stack overflow | Runtime recursion between advisor and transformer | Trace the call graph, isolate clients, and inspect dependencies |
| Spring reports circular dependency | Transformer bean depends on RAG client while RAG client depends on advisor containing transformer | Make transformer depend directly on `ChatModel` or an isolated dedicated client |
| Transformer fails to call model | Builder lacks a model or provider configuration is incomplete | Check `ChatModel`, qualifiers, credentials, and timeouts |
| Transformer calls the wrong model | Multiple `ChatModel` beans exist with ambiguous injection | Use `@Qualifier` and explicit bean names |
| Dedicated client still executes retrieval | Builder was derived from an advisor-configured builder or advisors were added elsewhere | Check builder instantiation and all default advisors |
| Abnormal cost spike | Transformer runs repeatedly, retries infinitely, or triggers on every request | Count calls, set timeouts/retry limits, and transform only when needed |
| Transformed query loses entities | Rewrite/compression prompt does not preserve critical info | Add preservation rules, validate outputs, and fall back to prior query |

## 14. End-to-End Example: Policy Q&A Assistant

Suppose an employee asks about leave policy. They ask “What are the eligibility requirements to apply for leave?” and follow up with “What about special cases?”. The second question needs compression to establish that “special cases” still belongs to the leave policy.

When the second request arrives:

1. `ragChatClient` receives the question and runs `RetrievalAugmentationAdvisor`.
2. The advisor calls `CompressionQueryTransformer`.
3. The transformer uses the dedicated `queryTransformChatClient` to clarify the question using history passed in `Query`.
4. The dedicated client calls `ChatModel` and returns a standalone query; having no RAG advisor, it does not trigger retrieval again.
5. The advisor uses the clarified query to invoke `DocumentRetriever` and retrieve leave-policy chunks.
6. The chat model generates the final answer from the original question and the retrieved context.

The expected outcome is one query transformation, one planned retrieval pass, and one answer generation pass. If traces show the transformer re-invoking the advisor or retrieval counts scaling with nesting depth, the client configurations are still not properly isolated.

## 15. Implementation Checklist

- [ ] Query-transformation client and RAG answering client are clearly separated.
- [ ] The transformer's builder is created independently from `ChatModel`.
- [ ] The internal client has no `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor`, or retrieval-reentering advisor attached.
- [ ] `QueryTransformer` neither injects nor calls `ragChatClient`.
- [ ] `RetrievalAugmentationAdvisor` composes the transformer and retriever with one-way dependencies.
- [ ] `@Qualifier` is used if the application defines multiple `ChatModel` or builder beans.
- [ ] The bean graph has been verified free of dependency cycles.
- [ ] Runtime tests confirm no recursion occurs.
- [ ] Timeouts, retry limits, and fallbacks are configured for the transformer.
- [ ] Model call counts, retrieval calls, tokens, latency, and costs are tracked separately.
- [ ] Query transformation preserves entities and intent; ACLs remain enforced by the backend.

When a transformer uses `ChatClient` to transform queries, build an independent client or builder from `ChatModel` and keep its configuration free of RAG advisors. `ragChatClient` is the client responsible for orchestrating retrieval and generating final answers. Separating these two call paths prevents runtime recursion, dependency cycles, duplicate model calls, and unexpected costs, while making the RAG pipeline easier to observe and test.
