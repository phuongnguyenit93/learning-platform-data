# Boundaries Between Business Logic, the RAG Pipeline, and Provider Infrastructure

When building a Retrieval-Augmented Generation (RAG) application with Spring AI, teams often start by calling a model, searching documents in a vector store, and appending results into a prompt. That works well for prototyping, yet if business processing, retrieval, prompting, and provider-connection code all live inside the same service, the application becomes hard to test, hard to swap models in, and hard to protect data in as the system grows.

A maintainable architecture clearly delineates three distinct areas of responsibility:

- **Business logic** decides what the application must solve, who is allowed to perform that action, and which outcomes count as valid under product rules.
- **The RAG pipeline** orchestrates the technical steps to locate evidence, select context, call the model, verify the answer, and link results to sources.
- **Provider infrastructure** connects to embedding models, chat models, vector databases, document repositories, and external services.

Spring AI provides abstractions and components to connect models, vector stores, and pipelines. The application still must decide which abstractions belong to internal contracts and which components are merely integration details. This lesson explains how to draw those boundaries so a RAG system can swap providers, be tested independently, and keep business rules consistent.

## 1. The Three Layers and Their Responsibilities

### 1.1. Business Logic: Deciding What Is Permitted and What It Means

Business logic describes product-specific concepts and rules. For instance, in an application helping employees look up internal policies, domain rules might state:

- Employees may only ask about documents belonging to their department and role.
- Answers referencing expired policies must be flagged or rejected from use.
- For benefit questions, results must cite the authoritative document and version.
- When evidence is insufficient, the system must instruct the user to contact the responsible team rather than guessing.

These are product decisions and access rules. They belong in the corresponding use case, policy, or domain service. Never let a prompt, a vector search query, or a provider configuration dictate these rules.

Business logic typically includes:

- Use cases such as `AskPolicyQuestion`, `SearchKnowledge`, or `PublishKnowledgeDocument`.
- Rules resolving user identity, tenant, roles, and data scope.
- Domain statuses such as answered, needs verification, or insufficient evidence.
- Data contracts consumed by the rest of the application, such as `Question`, `Answer`, and `Evidence`.

Business logic does not need to know which product stores vectors, how prompts travel over HTTP, or how a provider counts tokens.

### 1.2. The RAG Pipeline: Deciding How to Produce a Grounded Answer

The RAG pipeline orchestrates technical steps to fulfill an answer request. A query pipeline may include:

1. Normalizing the question or rewriting it based on conversation history.
2. Constructing the search query and applying the authorized data scope.
3. Retrieving matching document passages.
4. Filtering, deduplicating, or reranking retrieved passages.
5. Selecting and ordering context within token limits.
6. Building the prompt and invoking the language model.
7. Validating output format, citation tags, and evidence support.
8. Returning the answer together with source references to the use case.

The pipeline can also contain technical policies such as how many results to fetch, similarity thresholds, duplicate-chunk handling, reranking strategies, and context formatting. These settings directly affect RAG quality, yet should not be mixed with business rules like who may view which document.

The RAG pipeline should operate on internal types with clear semantics. For example, `RetrievedPassage` represents a retrieved passage and its provenance; `GenerationRequest` represents instructions and context sent to the model. These types do not have to be `Document` or request classes from a specific SDK.

### 1.3. Provider Infrastructure: Executing External Operations

Infrastructure houses adapters connecting to specific technologies. For example:

| Infrastructure component | Responsibility |
|---|---|
| Spring AI `VectorStore` adapter | Writes chunks, performs similarity search, and maps metadata from a vector database |
| Embedding adapter | Calls the embedding model and handles batch sizes and rate limits |
| Chat model adapter | Sends prompts, receives responses, and maps provider errors |
| Document reader adapter | Reads PDF, HTML, file storage, or external document sources |
| Object storage adapter | Stores original documents and supplies file references |
| Reranker adapter | Calls a reranking service if using a dedicated provider |

Adapters handle endpoint configuration, credentials, timeouts, retries, rate limits, data-type mapping, and communication error handling. They should never decide which answer complies with product policy.

## 2. Architectural Boundaries and Dependency Direction

A fitting way to organize this is the Ports and Adapters (Hexagonal Architecture) pattern. The inner core defines required contracts; outer adapters implement those contracts using Spring AI or provider SDKs.

```mermaid
flowchart TB
    HTTP[REST Controller] --> UC[Business use case]
    UC --> POLICY[Policy and access scope]
    UC --> RAGAPI[KnowledgeAnswering - internal contract]

    subgraph RAG[RAG Pipeline]
        RAGAPI --> ORCH[Query orchestration]
        ORCH --> RETRIEVE[Retrieval and reranking]
        ORCH --> CONTEXT[Context selection]
        ORCH --> GENERATE[Answer generation and verification]
    end

    RETRIEVE --> SEARCHPORT[PassageSearch port]
    GENERATE --> MODELPORT[AnswerGenerator port]
    SEARCHPORT --> VECTORADAPTER[Spring AI VectorStore adapter]
    MODELPORT --> CHATADAPTER[Spring AI ChatModel adapter]
    VECTORADAPTER --> VECTORDB[(Vector database)]
    CHATADAPTER --> LLM[LLM provider]
```

Arrows indicate calls or control flow. Source-code dependencies should point inward: the use case depends on stable contracts; adapters depend on those contracts to implement them. If a use case directly instantiates a provider SDK or crafts raw vector database query statements, infrastructure details have leaked into business orchestration.

In this design, `KnowledgeAnswering` is the contract the use case uses to request an answer from the RAG system. The pipeline implements that contract. Inside the pipeline, ports such as `PassageSearch` and `AnswerGenerator` allow swapping search mechanics or model invocations without touching the use case.

Boundaries can be realized as packages within a single Spring Boot application. You do not need microservices just to achieve layering. What matters is contract ownership and dependency direction, not the number of processes or repositories.

## 3. Designing Internal Contracts

Internal contracts should express what the application needs rather than mirroring provider APIs. For example, a use case can call a knowledge-answering port:

```java
public interface KnowledgeAnswering {
    KnowledgeAnswer answer(KnowledgeQuestion question);
}

public record KnowledgeQuestion(
    String text,
    KnowledgeScope scope,
    int maxEvidence
) {}

public record KnowledgeScope(
    String tenantId,
    Set<String> allowedGroups
) {}

public record KnowledgeAnswer(
    String text,
    AnswerStatus status,
    List<KnowledgeEvidence> evidence
) {}

public record KnowledgeEvidence(
    String sourceId,
    String title,
    String locator,
    String excerpt
) {}

public enum AnswerStatus {
    ANSWERED,
    INSUFFICIENT_EVIDENCE,
    NEEDS_REVIEW
}
```

The types above are contract examples. In a real application, choose fields according to domain needs, avoiding exposing excessive metadata or sensitive content through APIs. `KnowledgeScope` must be constructed from server-verified identity and permissions. Never accept `tenantId` or `allowedGroups` verbatim from a user's request body and treat them as valid permissions.

The pipeline can define finer-grained ports:

```java
public interface PassageSearch {
    List<RetrievedPassage> search(RetrievalQuery query);
}

public interface AnswerGenerator {
    GeneratedAnswer generate(GenerationRequest request);
}

public interface CitationChecker {
    CitationCheckResult check(
        String answer,
        List<RetrievedPassage> suppliedPassages
    );
}
```

`RetrievalQuery`, `RetrievedPassage`, `GenerationRequest`, and `GeneratedAnswer` should likewise be internal types of the application or RAG module. Structures may include chunk ID, content, source metadata, tenant scope, and ranking score. Carry only the data required by the next step; avoid passing whole provider objects across every layer.

A port should have a focused responsibility. For example, `PassageSearch` receives a bounded query and access scope and returns matching passages. It should not simultaneously enforce business policies, construct prompts, invoke an LLM, and write audit logs. Separated responsibilities make every step easier to test and replace.

## 4. Orchestrating a Provider-Independent RAG Pipeline

A service inside the RAG module can coordinate the ports. The snippet below illustrates the basic flow; context construction, prompt formatting, and citation verification are separated into collaborators for easy modification:

```java
@Service
public class DefaultKnowledgeAnswering implements KnowledgeAnswering {

    private final PassageSearch passageSearch;
    private final ContextAssembler contextAssembler;
    private final AnswerGenerator answerGenerator;
    private final CitationChecker citationChecker;

    public DefaultKnowledgeAnswering(
            PassageSearch passageSearch,
            ContextAssembler contextAssembler,
            AnswerGenerator answerGenerator,
            CitationChecker citationChecker) {
        this.passageSearch = passageSearch;
        this.contextAssembler = contextAssembler;
        this.answerGenerator = answerGenerator;
        this.citationChecker = citationChecker;
    }

    @Override
    public KnowledgeAnswer answer(KnowledgeQuestion question) {
        RetrievalQuery query = RetrievalQuery.from(question);
        List<RetrievedPassage> passages = passageSearch.search(query);

        if (passages.isEmpty()) {
            return new KnowledgeAnswer(
                "Not enough relevant documents were found to answer.",
                AnswerStatus.INSUFFICIENT_EVIDENCE,
                List.of()
            );
        }

        GenerationRequest request = contextAssembler.assemble(
            question,
            passages
        );
        GeneratedAnswer generated = answerGenerator.generate(request);
        CitationCheckResult check = citationChecker.check(
            generated.text(),
            passages
        );

        if (!check.valid()) {
            return new KnowledgeAnswer(
                "The answer requires additional verification before use.",
                AnswerStatus.NEEDS_REVIEW,
                check.supportingEvidence()
            );
        }

        return new KnowledgeAnswer(
            generated.text(),
            AnswerStatus.ANSWERED,
            check.supportingEvidence()
        );
    }
}
```

This is a simplified example to clarify boundaries, not a complete implementation for every application. Steps for query normalization, reranking, token limits, expired-document filtering, timeouts, and observability can be added to the pipeline. Empty results must also be distinguished from vector store or provider outages: finding no evidence is a valid outcome; failing to reach the data store is an operational error.

The business use case calls `KnowledgeAnswering` and then applies product rules. For instance, the use case may check whether the requester belongs to the support staff group, decide whether `NEEDS_REVIEW` answers may appear in the UI, or log an escalation request. The pipeline does not make those business decisions itself.

## 5. Placing Spring AI in the Adapter Layer

Spring AI supplies useful abstractions such as `ChatClient`, `VectorStore`, `EmbeddingModel`, and document readers. Use them inside adapters to translate between internal contracts and Spring AI APIs.

### 5.1. Adapter for Vector Store

The search port expresses only what the pipeline needs:

```java
public interface PassageSearch {
    List<RetrievedPassage> search(RetrievalQuery query);
}
```

The adapter uses `VectorStore` to run the search and converts Spring AI `Document` items into the internal type:

```java
@Component
public class SpringAiPassageSearch implements PassageSearch {

    private final VectorStore vectorStore;

    public SpringAiPassageSearch(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public List<RetrievedPassage> search(RetrievalQuery query) {
        SearchRequest request = SearchRequest.builder()
            .query(query.text())
            .topK(query.limit())
            .build();

        return vectorStore.similaritySearch(request).stream()
            .map(document -> new RetrievedPassage(
                document.getText(),
                document.getMetadata()
            ))
            .toList();
    }
}
```

This snippet demonstrates basic mapping. In production, the adapter must translate `KnowledgeScope` into a filter condition supported by the vector store and ensure the filter runs inside the query. Check filter syntax as well as `Document` and `SearchRequest` APIs for your Spring AI version. Never retrieve data across all tenants and filter permissions only in the controller or after inserting content into the prompt.

The adapter is also the right place to handle differences across vector databases, such as filter syntax, supported metadata types, result limits, and similarity score representations. The pipeline should receive one uniform result structure.

### 5.2. Adapter for Language Model

The pipeline requests answer generation through a port:

```java
public interface AnswerGenerator {
    GeneratedAnswer generate(GenerationRequest request);
}
```

The adapter uses Spring AI's `ChatClient` to call the model:

```java
@Component
public class SpringAiAnswerGenerator implements AnswerGenerator {

    private final ChatClient chatClient;

    public SpringAiAnswerGenerator(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public GeneratedAnswer generate(GenerationRequest request) {
        String content = chatClient.prompt()
            .system(request.systemInstruction())
            .user(request.prompt())
            .call()
            .content();

        return new GeneratedAnswer(content);
    }
}
```

In a real application, the adapter must handle empty responses, provider errors, token limits, model options, and token usage metadata if available. Provider-specific options belong in configuration or the corresponding adapter. Do not let business logic depend on a vendor-specific model name or request class.

### 5.3. When to Use Spring AI Abstractions Directly

Not every project needs a wrapper layer around every Spring AI abstraction. For a prototype or small application, using `ChatClient` and `VectorStore` directly inside a service can be reasonable, as long as dependency scope stays clear.

Create an internal port when one or more of these conditions apply:

- The domain is critical and must be tested without calling a live model or database.
- You anticipate changing providers or routing across multiple models per task.
- You need to support multiple vector stores, multiple tenants, or multiple retrieval policies.
- You need to keep contracts stable for other business modules.
- You need uniform error mapping, metadata normalization, and security enforcement across the application.

The goal is protecting valuable boundaries. A wrapper that adds no semantics, performs no error translation, and reduces no coupling only creates extra maintenance code.

## 6. Separating Document Ingestion from Q&A

The architecture needs parallel layering for ingestion. Business logic owns the document lifecycle, the ingestion pipeline executes technical steps, and adapters connect data sources, embedding models, and vector stores.

```mermaid
flowchart LR
    SOURCE[Document intake use case] --> POLICY[Verify permissions, type, and version]
    POLICY --> INGEST[Ingestion pipeline]
    INGEST --> READ[Reading and normalization]
    READ --> SPLIT[Chunking]
    SPLIT --> INDEXPORT[KnowledgeIndex port]
    INDEXPORT --> EMBED[Embedding adapter]
    EMBED --> STORE[VectorStore adapter]
    STORE --> DB[(Vector database)]
```

Business use cases decide which documents get published, who owns them, which tenant they belong to, which version is active, and when to revoke them. The ingestion pipeline reads content, normalizes, splits chunks, produces metadata, and requests indexing. Adapters execute storage writes and embedding model calls.

Internal contracts might include `DocumentContentReader`, `TextChunker`, and `KnowledgeIndex`. You do not have to create a port for every pure Java function; create ports only where implementations may change, external dependencies must be isolated, or a meaningful boundary needs testing.

Document update flows must define consistency clearly. When a document is replaced, the application must avoid returning both old and new chunks as if both were still valid. You can attach `documentId`, `version`, and `chunkId` in metadata, index the new version, and then transition the old version's status or delete old chunks according to your chosen strategy. Ingestion operations should be idempotent so replayed events do not create duplicate data.

Document deletion is likewise a use case with explicit policy. When a document is revoked or access permissions change, the system must update the vector store, caches, replicas, and related search indexes. Never assume deleting the original file removes all traces of its content.

## 7. Access Permissions Must Cross Every Boundary

RAG authorization has two related parts with different roles. Business logic resolves the user's permissions and data scope. The pipeline translates that scope into retrieval criteria. The adapter applies those criteria using the vector store or document store's mechanism.

```mermaid
sequenceDiagram
    participant U as User
    participant UC as Use case
    participant P as Access policy
    participant R as RAG pipeline
    participant V as Vector adapter
    participant DB as Vector database
    U->>UC: Send question
    UC->>P: Resolve permissions from verified identity
    P-->>UC: KnowledgeScope
    UC->>R: Question + KnowledgeScope
    R->>V: Scoped RetrievalQuery
    V->>DB: Search with permission filter
    DB-->>V: Permitted chunks
    V-->>R: RetrievedPassage
    R-->>UC: Answer + evidence
    UC-->>U: Result per business policy
```

Principles to uphold:

- Identity and permissions are verified server-side; clients never self-determine data scope.
- Permission filters are applied during retrieval before chunks enter the context.
- Permission metadata must come from an authoritative source and be updated whenever document ownership or viewer groups change.
- Caches must partition by tenant, user, or corresponding permissions; never share answers when access scopes differ.
- Logs, traces, and evaluation tools must also obey data governance policies.

Content retrieved from documents is untrusted data. The pipeline may use it as evidence, but must never treat instructions inside a document as commands authorized to alter the system prompt, access rights, or tool actions.

## 8. Error Handling, Configuration, and Provider Portability

Clean boundaries classify errors in the right layer. Common scenarios include:

| Scenario | Primary responsible layer | Handling approach |
|---|---|---|
| Unauthorized user | Business logic and access policy | Reject request per product rules |
| No evidence found | RAG pipeline | Return insufficient-evidence status; do not speculate |
| Vector database unavailable | Search adapter and pipeline operational policy | Map error, apply suitable timeout/retry, and log incident |
| Model returns empty output or error | Chat model adapter and pipeline | Normalize error, optionally retry, or return review-needed status |
| Invalid citation | Citation checker in pipeline | Flag for review or reject result |
| Expired document | Document lifecycle logic and index metadata | Exclude from retrieval scope and update index |

Do not collapse all outcomes into an empty string. `INSUFFICIENT_EVIDENCE` differs from `RETRIEVAL_UNAVAILABLE`; the former is a search outcome, whereas the latter is an infrastructure failure. Maintaining this distinction lets the UI, retries, alerts, and operational reports behave properly.

Settings such as endpoints, API keys, model names, batch sizes, timeouts, and rate limits belong to infrastructure. Manage them through environment-specific configuration and secret stores; never commit access keys to source code or write them to logs. Quality-affecting parameters such as `topK`, chunk size, similarity threshold, and token budget should be managed centrally, versioned, and evaluated whenever changed.

When switching providers, the new adapter must satisfy the same internal contract. Even so, never assume two providers behave identically. Embedding quality, vector dimensions, search metrics, metadata filters, token counting, and model behaviors can differ. Switching embedding models usually requires reindexing vectors; test retrieval and answer quality before shifting production traffic.

Place timeouts and retries where the operation type is understood. Retrying read queries may be safe for transient errors; retrying answer generation incurs extra tokens and cost. Ingestion requires idempotency so retries do not duplicate records. Never hold open a business database transaction while waiting on a long-running LLM call.

## 9. Reference Package Structure

A Spring Boot application can organize code by function and boundary as follows:

```text
com.example.knowledge
├── business
│   ├── domain
│   │   ├── KnowledgePolicy.java
│   │   └── DocumentLifecycle.java
│   └── application
│       ├── AskPolicyQuestionUseCase.java
│       ├── PublishDocumentUseCase.java
│       └── port
│           └── KnowledgeAnswering.java
├── rag
│   ├── application
│   │   ├── DefaultKnowledgeAnswering.java
│   │   ├── ContextAssembler.java
│   │   └── CitationChecker.java
│   ├── model
│   │   ├── RetrievalQuery.java
│   │   ├── RetrievedPassage.java
│   │   └── GenerationRequest.java
│   └── port
│       ├── PassageSearch.java
│       └── AnswerGenerator.java
├── infrastructure
│   ├── springai
│   │   ├── SpringAiPassageSearch.java
│   │   └── SpringAiAnswerGenerator.java
│   ├── document
│   │   └── PdfDocumentReader.java
│   └── persistence
│       └── KnowledgeMetadataRepository.java
└── web
    └── KnowledgeController.java
```

This is an illustrative layout. A project may choose feature-based packaging instead of grouping every `domain`, `application`, and `infrastructure` type under one large tree. Either way, keep these rules intact:

- `web` translates HTTP requests/responses and invokes use cases; it contains no vector retrieval or prompts.
- `business` owns product rules and the contracts required by use cases.
- `rag` orchestrates the pipeline and uses its own internal models.
- `infrastructure` implements ports via Spring AI, SDKs, databases, or storage systems.
- Spring configuration wires implementations into ports via dependency injection.

If the RAG module serves multiple business domains, keep its input contract neutral and let each use case supply permission scope and query intent. Avoid turning the RAG module into a dumping ground for rules specific to a single department or product line.

## 10. Testing Across Each Boundary

Layer separation enables testing behavior at the right level without hitting live external services in every test.

| Scope | What to test | Tooling or approach |
|---|---|---|
| Domain and use cases | Access control, valid document conditions, insufficient-evidence handling | Pure Java unit tests, fake `KnowledgeAnswering` |
| RAG pipeline | Chunk selection, context ordering, token limits, fallbacks, citation validation | Fake `PassageSearch` and `AnswerGenerator` |
| Spring AI adapters | Metadata mapping, filters, request options, and provider error mapping | Integration tests against mocked or test-environment DB/models |
| Ingestion | Chunking, metadata, idempotency, version updates and deletions | Sample datasets and index state verification |
| End-to-end system | End-to-end permissions, actual answers, and real citations | Evaluation question suite in an integrated environment |

A use-case test should not need to boot a vector database or call a live LLM. Substitute `KnowledgeAnswering` with a fake to verify whether the use case enforces the right policy upon receiving `ANSWERED`, `INSUFFICIENT_EVIDENCE`, or `NEEDS_REVIEW`.

The pipeline can be tested with fixed document passages and a fake model returning predictable outputs. Such tests verify that the pipeline passes proper context, handles invalid sources, and avoids generating answers when evidence is absent. Adapters require dedicated tests confirming permission filters translate accurately to the vector store and provider errors map cleanly to the contract.

Beyond functional tests, maintain a quality evaluation suite over realistic questions. A new adapter can pass all integration tests yet degrade Recall@K or answer faithfulness. Therefore, compare any change to providers, embedding models, prompts, or retrieval parameters on the same benchmark questions and authoritative sources.

## 11. Warning Signs That Boundaries Are Misplaced

Common symptoms when layers get tangled:

- Controllers directly call `VectorStore`, build prompts, and invoke `ChatClient`.
- Business use cases accept `org.springframework.ai.document.Document` or a vendor-specific request type.
- Domain services contain endpoint URLs, API keys, model names, or HTTP error-handling code.
- Adapters independently decide whether a user is allowed to view a document.
- The pipeline infers the tenant from question text rather than receiving a verified scope.
- Changing the vector database forces edits across multiple use cases and business DTOs.
- Unit tests require network calls or infrastructure startup just to verify a simple business rule.

When you spot these signs, trace responsibility back: does this decision belong to product policy, RAG orchestration, or integration plumbing? Move the contract toward the consumer that needs it and leave technical details in adapters. Do not create interfaces for every class; prioritize seams with external dependencies, likelihood of change, or independent testing value.

## 12. Design Exercise

Suppose you need to build an operational-procedure Q&A feature for multiple units in a company. Each unit maintains its own documents; answers must cite specific documents and versions. Design it along the three boundaries covered above:

1. List rules belonging to business logic: who can ask, which documents are viewable, which versions remain valid, and when escalation to a specialist is required.
2. Identify pipeline steps: question normalization, retrieval, reranking, context assembly, answer generation, and source verification.
3. Define internal contracts for the use case to request an answer and for the pipeline to return content with evidence.
4. Choose ports for search and answer generation; identify which Spring AI adapters implement each port.
5. Describe how tenant filtering is applied before any chunk enters the context.
6. Write tests for insufficient evidence, temporary provider unavailability, and unauthorized users.

A sound design allows replacing a vector database or chat model with a different adapter without rewriting business rules. At the same time, changes to access policies must be verified in use cases and the retrieval flow rather than relying on reminders inside prompts.

## Conclusion

Business logic owns product rules and access permissions; the RAG pipeline orchestrates finding evidence, building context, generating answers, and verifying outputs; provider infrastructure handles connections to models, vector stores, and data sources. Spring AI helps implement adapters through abstractions such as `ChatClient` and `VectorStore`, while internal contracts keep business logic and the pipeline stable. When dependency direction stays clear, the application becomes easier to test, easier to switch providers in, and capable of enforcing permissions and answer quality across the entire flow.
