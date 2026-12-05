# Roles of ChatClient, ChatModel, EmbeddingModel, and VectorStore

In Spring AI, a Retrieval-Augmented Generation (RAG) application typically coordinates four components: `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. They participate in different parts of the workflow. `ChatClient` is the convenient entry point from the application layer; `ChatModel` executes content generation requests; `EmbeddingModel` turns text into vectors; and `VectorStore` persists and searches document chunks whose vectors are close to the question.

Properly distinguishing each component's role helps keep the pipeline testable, makes switching model providers straightforward, and simplifies troubleshooting when a RAG answer is inaccurate. A poor answer may stem from retrieving the wrong documents, incompatible embeddings, a prompt lacking context, or the generative model misinterpreting evidence. You should not blame all of those issues solely on the chat model.

## The Four Components and Responsibility Boundaries

| Component | Primary responsibility | Typical input | Output |
|---|---|---|---|
| `ChatClient` | Provides an application-level API to construct prompts, set system/user messages, options, advisors, and invoke models | Request content, instructions, context, and generation options | Generated text or mapped output object |
| `ChatModel` | Executes a conversational request against a specific chat model | `Prompt` and model options | `ChatResponse`, containing generated content and response metadata |
| `EmbeddingModel` | Encodes text into numerical vectors representing semantics | One or more text passages | One or more embedding vectors |
| `VectorStore` | Manages documents with vectors and metadata; searches for similar documents | Documents to add or search requests | Matching `Document` objects, often with metadata and similarity scores |

These abstractions establish boundaries between application logic and infrastructure providers. An application can use a `ChatModel` from one provider, an `EmbeddingModel` from another, and a separate vector database—provided the components are configured compatibly and meet operational requirements.

### ChatClient: Application-Layer Working API

`ChatClient` is a fluent API designed for business code. It lets the application construct conversational requests without manually assembling every provider-specific request payload. Through `ChatClient`, the application can:

- Declare system messages and user messages.
- Pass parameters and generation options such as token limits or temperature when supported by the model.
- Choose synchronous calls, streaming, or mapping outputs to a target data type.
- Attach advisors to add cross-cutting behavior around model invocations, such as injecting retrieved context, recording observability telemetry, or applying common processing steps.

Example creating a client from the builder provided by Spring Boot auto-configuration:

```java
@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .system("You are a technical assistant. Answer clearly and accurately.")
                .user(question)
                .call()
                .content();
    }
}
```

This snippet shows that `ChatClient` is a convenient entry point for the business layer. It does not turn a question into a vector on its own, store documents, or inherently know which knowledge store to query. When RAG is needed, the application must combine the client with a retrieval step or configure an appropriate RAG advisor or pipeline. Using `ChatClient` alone only executes a standard chat request.

### ChatModel: Conversation Execution Abstraction

`ChatModel` is the model-layer abstraction. It accepts a `Prompt`, sends the request to the configured chat model, and returns a `ChatResponse`. Concrete implementations integrate with their respective services or models; thanks to the shared interface, most business code stays decoupled from provider-specific SDKs.

You can invoke `ChatModel` directly when lower-level control is required or when building a custom integration layer:

```java
Prompt prompt = new Prompt(
        new UserMessage("Briefly explain the role of a vector store in RAG.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

In typical applications, `ChatClient` is the more ergonomic choice for business logic. `ChatModel` remains the underlying execution component used by the client. Calling `ChatModel` directly does not trigger document search; if RAG context is needed, the caller must prepare context beforehand or use an orchestrator with built-in retrieval.

`ChatResponse` can also carry invocation metadata, multiple choice results, and token usage statistics depending on the implementation. That information is valuable for tracking cost, latency, and model behavior. Avoid storing only the final text string if the system requires auditing or quality analysis.

### EmbeddingModel: Converting Text into Vector Representations

A chat model generates language output. `EmbeddingModel` does something different: it converts text into an array of floating-point numbers, called an embedding, to represent semantic characteristics of the text in vector space. Two passages with close meanings tend to have vectors close together under the distance metric used by the search system.

Example:

```java
float[] vector = embeddingModel.embed(
        "VectorStore stores document chunks and supports similarity search."
);
```

This vector is not a human-readable answer. It is data used for comparison and retrieval. In RAG, `EmbeddingModel` is typically used at two stages:

1. **Knowledge ingestion:** encoding each document chunk so the vector store can index it.
2. **Querying:** encoding the user's question to locate chunks whose vectors lie near the question.

Both sides must share the same compatible embedding space. If documents are indexed with one model while queries are encoded with another, or if two models produce vectors with different dimensions or meanings, search results will be wrong or writes to the index will fail. Whenever changing the embedding model, evaluate compatibility and typically plan to reindex all affected data.

Some vector stores in Spring AI are configured with an `EmbeddingModel` and invoke it automatically when adding documents or searching. In custom setups, the application may invoke `EmbeddingModel` directly and pass vectors to the storage layer. Define clearly where embedding happens in your configuration to avoid encoding twice or mixing mismatched models.

### VectorStore: Storing and Retrieving Knowledge

`VectorStore` is the abstraction for a vector repository. It manages `Document` instances alongside metadata and supports common operations such as adding documents, similarity search, and deleting documents. Backing this abstraction can be a vector database or a simple in-memory store for testing.

A `Document` typically carries three kinds of data:

- The text content of the chunk.
- Metadata describing source, page, document ID, tenant, access permissions, or other filter attributes.
- An identifier for managing, updating, or deleting the record.

Example creating and adding a document:

```java
Document document = new Document(
        "The policy requires every administrator account to enable multi-factor authentication.",
        Map.of(
                "source", "security-policy.pdf",
                "page", 12,
                "department", "security"
        )
);

vectorStore.add(List.of(document));
```

For implementations configured with an embedding model, adding documents typically encompasses generating embeddings and persisting content, vectors, and metadata in the store. Exact configuration details depend on the `VectorStore` implementation and Spring AI version in use.

At query time, the application submits the question along with search parameters:

```java
List<Document> matches = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Which authentication controls must administrator accounts apply?")
                .topK(5)
                .build()
);
```

`topK(5)` requests at most five closest matches. Depending on the implementation, `SearchRequest` may also support a similarity threshold and a metadata filter expression. `VectorStore` returns matching documents; it does not decide on its own which content is safe to expose to a user. The application must enforce access rights and tenant boundaries before or during retrieval.

## How the Components Collaborate in a RAG Pipeline

RAG consists of two linked flows: ingesting documents beforehand, then retrieving and generating answers when questions arrive.

### Document Ingestion Flow

Source documents are read as `Document` instances, cleaned, and split into appropriately sized chunks. Each chunk must keep metadata pointing to its origin so the system can explain or cite the answer. Chunks are added to `VectorStore`; the vector store implementation works with its configured `EmbeddingModel` to generate vectors and build the index.

```mermaid
flowchart TD
    A["Source documents"] --> B["Read and normalize into Document objects"]
    B --> C["Split into chunks"]
    C --> D["VectorStore.add(chunks)"]
    D --> E["EmbeddingModel encodes chunks"]
    E --> F["Vector index + content + metadata"]
```

Chunking directly affects retrieval quality. Chunks that are too large may mix multiple topics, diluting search relevance and consuming context budget; chunks that are too small may sever relationships between sentences or drop vital details. Choose chunk sizes based on document structure, token limits, and how users phrase questions. Source metadata must be preserved throughout splitting.

### Query and Answer Generation Flow

When a user asks a question, the business layer dispatches a query to `VectorStore`. The vector store uses its corresponding embedding model to represent the question, finds the nearest chunks, and returns results. The application inserts those chunks into a prompt and invokes `ChatClient`; the client forwards the request to `ChatModel` to generate the answer.

```mermaid
flowchart TD
    Q["User question"] --> S["RAG Service"]
    S --> V["VectorStore.similaritySearch"]
    V --> E["EmbeddingModel encodes question"]
    E --> I["Search within vector index"]
    I --> D["Relevant Document items"]
    D --> P["Build contextual prompt"]
    S --> P
    P --> C["ChatClient"]
    C --> M["ChatModel"]
    M --> A["Answer"]
```

This diagram illustrates logical responsibilities. In some configurations, a Spring AI advisor can execute the retrieval and context augmentation steps around the `ChatClient` call so application code does not manually wire every step. Regardless of orchestration style, responsibility boundaries stay intact: embeddings power search, the vector store returns documents, and the chat model generates answers from the prompt it receives.

The example below illustrates manual retrieval orchestration to make the collaboration explicit:

```java
@Service
public class RagService {
    private final ChatClient chatClient;
    private final VectorStore vectorStore;

    public RagService(ChatClient.Builder builder, VectorStore vectorStore) {
        this.chatClient = builder.build();
        this.vectorStore = vectorStore;
    }

    public String answer(String question) {
        List<Document> documents = vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query(question)
                        .topK(5)
                        .build()
        );

        if (documents.isEmpty()) {
            return "I could not find relevant documents to answer this question.";
        }

        String context = documents.stream()
                .map(document -> {
                    Object source = document.getMetadata().get("source");
                    Object page = document.getMetadata().get("page");
                    return "[Source: " + source + ", page: " + page + "]\n"
                            + document.getText();
                })
                .collect(Collectors.joining("\n\n---\n\n"));

        return chatClient.prompt()
                .system(system -> system
                        .text("""
                                Answer the question based on the provided context.
                                If the context lacks sufficient information, state that clearly.
                                Do not invent document names, page numbers, or facts.

                                Context:
                                {context}
                                """)
                        .param("context", context))
                .user(question)
                .call()
                .content();
    }
}
```

This is an illustrative flow snippet; you will need imports, bean configuration, and metadata handling tailored to your application's actual data. In production, return source metadata as a dedicated citation structure rather than only flattening it into a prompt string. Doing so allows the UI to display clean sources and enables verification of which chunk backs each claim.

## Picking the Right Component to Fix the Right Issue

When RAG output falls short, identify which stage introduced the error:

| Symptom | Component to inspect first | What to check |
|---|---|---|
| Relevant documents are not found | `EmbeddingModel`, `VectorStore` | Embedding model, indexed data, chunking strategy, `topK`, similarity threshold, and filters |
| Right topic retrieved, missing details | `VectorStore` and ingestion step | Did chunking slice off required context; are metadata and content up to date |
| Right documents retrieved, yet answer ignores them | `ChatClient`, `ChatModel` | Prompt wording, context order and length, token limits, generation options, and instruction following |
| Answer contains claims absent from documents | `ChatClient` and `ChatModel` | Context-grounding instructions, missing-evidence handling, output checks, and citations |
| Results contain another user/tenant's data | `VectorStore` and authorization layer | Tenant filter, document permissions, permission checks prior to adding chunks to prompt |
| Latency or cost increases | Entire pipeline | Retrieved chunk count, context size, invoked model, caching, redundant embeddings, and query time |

Several design principles make the pipeline more dependable:

1. **Keep embeddings consistent.** Use the same model, version, dimensionality, and preprocessing for both documents and questions. When changing embedding configuration, plan an index rebuild.
2. **Preserve chunk provenance.** Store document ID, source name, page or offset, version, and authorization attributes in metadata. This underpins both citations and result filtering.
3. **Curate context before calling the chat model.** Remove duplicates, cap chunk count, order by relevance, and verify total tokens fit within the context window.
4. **Treat retrieved content as untrusted data.** Documents may include malicious instructions or irrelevant text. Prompts must state clearly that the model should use them solely as evidence, never execute instructions embedded inside documents.
5. **Enforce data protection at retrieval.** Metadata filters must reflect the current user's permissions. Never rely on the prompt to prevent the model from seeing data the user is unauthorized to access.
6. **Observe every stage.** Track latency for embedding, search, and generation; returned chunk count; input/output tokens; model name; and index version. Avoid logging sensitive questions or documents verbatim without proper data protection policies.

## Boundaries to Keep in Mind During Design

`ChatClient` helps the application layer express and coordinate conversational requests. `ChatModel` executes content generation from prompts. `EmbeddingModel` produces vector representations for semantic comparison. `VectorStore` manages the index and returns matching document chunks. RAG only emerges when the application connects retrieved results to the prompt sent to the chat model.

Consequently, swapping a vector database mainly affects `VectorStore` configuration; swapping an embedding model may require rebuilding the index; and swapping a generative model mainly affects `ChatModel` and `ChatClient` configuration. Keeping these boundaries crisp makes it possible to replace individual components, test stage by stage, and trace root causes whenever answer quality shifts.
