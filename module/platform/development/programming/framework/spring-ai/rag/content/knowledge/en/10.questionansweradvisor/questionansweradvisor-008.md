# Retrieving Retrieved Documents from Context or Response Metadata via API

In Retrieval-Augmented Generation (RAG) applications built with Spring AI, `QuestionAnswerAdvisor` searches for relevant `Document` items in `VectorStore`, merges their content into the prompt, and lets the language model generate an answer. After receiving the response, the application often needs to recover those exact retrieved documents to display sources, construct citations, record traces, verify evidence, or save query history.

Do not parse the prompt string to recover documents. `QuestionAnswerAdvisor` already exposes the `Document` list via the advisor's API: inside `ChatClientResponse.context()` and inside `ChatResponse` metadata. Both paths use the constant `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`. This constant avoids hardcoding key names and makes clear that the returned value is the list of `Document` items returned by the vector store.

This lesson explains how to configure the advisor, retrieve documents from both response types, safely check data types, distinguish the document list from the context string in the prompt, handle streaming, and use retrieved data for citations, logging, and evaluation without exposing out-of-scope content.

## 1. Where Does QuestionAnswerAdvisor Store Retrieved Documents?

When `QuestionAnswerAdvisor` executes, it performs these main steps:

1. Reads the user question from the `ChatClient` request.
2. Builds a `SearchRequest` from the advisor configuration and current question.
3. Applies any filter expression supplied by the request.
4. Calls `VectorStore.similaritySearch(...)` to retrieve relevant `Document` items.
5. Places the `Document` list into the advisor context under the key `RETRIEVED_DOCUMENTS`.
6. Joins document text content into the prompt at the `question_answer_context` placeholder.
7. Forwards the context-augmented request to subsequent advisors and the chat model.
8. As the response flows back through the advisor chain, places the retrieved document list into `ChatResponse` metadata.

```mermaid
flowchart TD
    A[ChatClient request] --> B[QuestionAnswerAdvisor]
    B --> C[VectorStore similarity search]
    C --> D[List<Document>]
    D --> E[Advisor context: RETRIEVED_DOCUMENTS]
    D --> F[Join text into question_answer_context]
    F --> G[Chat model]
    G --> H[ChatResponse]
    E --> I[ChatClientResponse.context]
    H --> J[ChatResponse metadata]
    I --> K[App reads Documents]
    J --> K
```

Distinguish two forms of data:

- **`Document` list:** the original documents returned by the vector store, stored in advisor context and response metadata.
- **`question_answer_context` string:** the text concatenated into the prompt for the model to read. This string does not preserve full `Document` structure, IDs, and per-item metadata in the same way as the original list.

`QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` is the key for the document list. `question_answer_context` is the placeholder in the prompt template. Never use these two names interchangeably.

## 2. Declaring Dependencies and Configuring the Advisor

To use `QuestionAnswerAdvisor`, the project needs the vector store advisor dependency compatible with the Spring AI version in use. When the project manages versions via the Spring AI BOM, declare the artifact without specifying a separate version:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
```

Common imports in the Spring AI 1.x line are:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
```

Confirm package names and APIs against your actual dependency version. Never mix artifacts or examples from different Spring AI versions in the same project.

You can configure the advisor with a `VectorStore` and a default `SearchRequest`:

```java
@Bean
QuestionAnswerAdvisor questionAnswerAdvisor(VectorStore vectorStore) {
    return QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(6)
            .similarityThreshold(0.70)
            .build())
        .build();
}

@Bean
ChatClient knowledgeChatClient(
        ChatClient.Builder builder,
        QuestionAnswerAdvisor questionAnswerAdvisor) {
    return builder
        .defaultAdvisors(questionAnswerAdvisor)
        .build();
}
```

`topK` and `similarityThreshold` here are illustrative values. Evaluate them with the embedding model, vector store, chunk size, and question set of your SPRING_AI_RAG application. The advisor performs retrieval during the `ChatClient` call; the result list is available only after the advisor has run.

## 3. First Approach: Reading Documents from ChatClientResponse.context()

`ChatClientResponse` holds the `ChatResponse` and the execution context of the advisor chain. When you need data produced by advisors, this is the direct path to advisor context.

Example calling `chatClientResponse()`:

```java
ChatClientResponse clientResponse = chatClient.prompt()
    .user(question)
    .call()
    .chatClientResponse();

Object value = clientResponse.context().get(
    QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS
);
```

The value under `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` is the `Document` list retrieved by `QuestionAnswerAdvisor`. This approach is useful when the application reads advisor chain context, especially when multiple advisors add data in a single call.

### 3.1. Safely Converting Object to List<Document>

The context map has the generic type `Map<String, Object>`. Therefore, when reading data, check types before casting. A reusable helper method:

```java
static List<Document> getRetrievedDocuments(Map<String, Object> context) {
    Object value = context.get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);

    if (value == null) {
        return List.of();
    }

    if (!(value instanceof List<?> items)) {
        throw new IllegalStateException(
            "RETRIEVED_DOCUMENTS is not a list"
        );
    }

    List<Document> documents = new ArrayList<>();
    for (Object item : items) {
        if (!(item instanceof Document document)) {
            throw new IllegalStateException(
                "Retrieved documents list contains an element of wrong type"
            );
        }
        documents.add(document);
    }

    return List.copyOf(documents);
}
```

The method returns an empty list when the advisor did not set the key, for instance if the request bypassed `QuestionAnswerAdvisor` or the advisor had no matching results depending on implementation. If the key exists with an unexpected type, it fails loudly rather than masking a contract change.

Usage:

```java
ChatClientResponse clientResponse = chatClient.prompt()
    .user(question)
    .call()
    .chatClientResponse();

List<Document> documents = getRetrievedDocuments(
    clientResponse.context()
);
```

After this step, the application can inspect `Document.getId()`, `Document.getText()`, and `Document.getMetadata()` per your version's API. There is no need to re-read the advisor-assembled prompt to recover IDs or metadata.

### 3.2. When to Use Context?

Prefer `ChatClientResponse.context()` when:

- You need to access data added by advisors to the execution context.
- Multiple advisors run and you need to distinguish data by each advisor's key.
- A downstream advisor or component needs to record traces or evaluate based on shared context.
- You prefer working directly with `ChatClientResponse` rather than reading only chat response metadata.

Context reflects the execution of the advisor chain. It is neither long-term conversation history nor persistent storage. If retrieved documents must be stored for auditing or answer replay, the application must explicitly persist the required fields to an appropriate storage system.

## 4. Second Approach: Reading Documents from ChatResponse.getMetadata()

If the application needs `ChatResponse` to inspect model output, usage, or response metadata, it can read the document list from the response metadata.

```java
ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();

Object value = response.getMetadata().get(
    QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS
);
```

`QuestionAnswerAdvisor` copies the retrieved document list into `ChatResponse` metadata as the response passes back through the advisor. The value is still a `Document` list, not the concatenated prompt text.

You can reuse the safe conversion helper by adding an overload accepting `Object`:

```java
static List<Document> getRetrievedDocuments(Object value) {
    if (value == null) {
        return List.of();
    }
    if (!(value instanceof List<?> items)) {
        throw new IllegalStateException(
            "RETRIEVED_DOCUMENTS is not a list"
        );
    }

    List<Document> result = new ArrayList<>();
    for (Object item : items) {
        if (!(item instanceof Document document)) {
            throw new IllegalStateException(
                "Element in RETRIEVED_DOCUMENTS is not a Document"
            );
        }
        result.add(document);
    }
    return List.copyOf(result);
}
```

Then:

```java
List<Document> documents = getRetrievedDocuments(
    response.getMetadata().get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS)
);
```

In some versions, the generic signature of `ChatResponseMetadata.get(...)` allows direct assignment to `List<Document>`, as shown in Spring AI documentation examples. Checking `Object` remains helpful in shared utilities or when handling calls where the advisor might not be configured.

### 4.1. When to Use Response Metadata?

This path fits when post-model processing needs both the model reply and the sources used:

- Returning an API payload with the answer and a citation list.
- Recording usage, model response, and associated documents in traces.
- Scoring the answer against retrieved document passages.
- Verifying whether the answer references the supplied sources accurately.

`ChatResponse` metadata also contains other model response details such as model name, token usage, or provider-specific fields depending on the implementation. Do not confuse those fields with the advisor's document list. Always use the exact key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` to fetch sources.

## 5. Comparing the Two Access Paths

| Criterion | `ChatClientResponse.context()` | `ChatResponse.getMetadata()` |
|---|---|---|
| Target object | Advisor chain execution context | Chat response metadata |
| Key to fetch documents | `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` | `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` |
| Value | `List<Document>` | `List<Document>` |
| Best used when | You need data shared by advisors during execution | You need to process model output and sources together |
| How to obtain from ChatClient | `.call().chatClientResponse()` | `.call().chatResponse()` |
| Can retrieve model response text? | Via `clientResponse.chatResponse()` | Directly on `ChatResponse` |

Both access paths are supported by `QuestionAnswerAdvisor`. Pick the response type suited to downstream processing. You do not need to call `ChatClient` twice to get both; `ChatClientResponse` already contains both `ChatResponse` and context. If you need both, call `.chatClientResponse()` and read `clientResponse.chatResponse()` alongside `clientResponse.context()`.

Example fetching both the answer and documents from a single call:

```java
ChatClientResponse clientResponse = chatClient.prompt()
    .user(question)
    .call()
    .chatClientResponse();

ChatResponse chatResponse = clientResponse.chatResponse();
List<Document> documents = getRetrievedDocuments(
    clientResponse.context()
);
```

`ChatResponse` and `ChatClientResponse` are two distinct response classes. `ChatClientResponse` wraps the chat response together with advisor context; it is not provider metadata.

## 6. Do Not Confuse Retrieved Documents with the Prompt Context String

By default, `QuestionAnswerAdvisor` uses a prompt template with two key placeholders:

- `query`: the user question.
- `question_answer_context`: context text assembled from retrieved `Document` items.

Example prompt structure:

```text
{query}

Context information is below:
---------------------
{question_answer_context}
---------------------

Given the context information, answer the user question.
```

The advisor typically calls `Document.getText()` on each document and joins them into one string to populate `question_answer_context`. This string exists for generation. It is not a structured list and may omit IDs, metadata, scores, or source locations in the form the application requires.

Avoid these approaches for recovering documents:

- Splitting the prompt string by delimiter lines and guessing document boundaries.
- Scanning titles or URLs inside the model's generated answer and treating them as official sources.
- Reading `question_answer_context` from the prompt and reconstructing IDs manually.
- Assuming every model provider's `ChatResponse.getMetadata()` automatically includes documents without the advisor.

Always fetch the list via `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`. Use prompt text to inspect how context was presented to the model; use the `Document` list to handle sources and metadata.

### 6.1. When Customizing the Prompt Template

You can supply a custom `PromptTemplate` to `QuestionAnswerAdvisor` to change how context is displayed. The custom template still requires `query` and `question_answer_context` placeholders so the advisor can populate the question and retrieved content.

Example template content:

```text
Question:
{query}

Reference document passages:
---------------------
{question_answer_context}
---------------------

Use only the reference documents as evidence. If evidence is lacking,
clearly state that there is insufficient information to conclude.
```

Customizing the template does not change the key used to fetch the `Document` list. The application still uses `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` in context or response metadata. Also distinguish the advisor's `PromptTemplate` from the template renderer used to render `ChatClient`'s initial prompt; they participate at different stages.

## 7. Using Retrieved Documents to Build Citations

Once you have `List<Document>`, the application can map metadata into a custom source structure for APIs or UI.

Example citation DTO:

```java
public record SourceReference(
    String documentId,
    String title,
    String sourceUri,
    String location,
    String excerpt
) {}
```

Mapping function:

```java
List<SourceReference> toSources(List<Document> documents) {
    return documents.stream()
        .map(document -> {
            Map<String, Object> metadata = document.getMetadata();

            return new SourceReference(
                Objects.toString(metadata.get("document_id"), null),
                Objects.toString(metadata.get("title"), "Reference document"),
                Objects.toString(metadata.get("source_uri"), null),
                Objects.toString(metadata.get("page_number"), null),
                document.getText()
            );
        })
        .toList();
}
```

This example maps against an application-defined metadata schema. Field names, data types, and location conventions must match what readers and transformers actually stored. PDFs may use page numbers; HTML uses URLs and headings; spreadsheets use sheet names and row ranges. Never invent URIs or page numbers if metadata lacks them.

The retrieved documents list represents candidates supplied by the advisor as context. Not every passage directly supports every claim in the answer. If statement-level citations are required, the application must verify the relationship between claims and evidence, or ask the model to return source IDs in a validated format. A document's presence in the retrieved list does not automatically prove the answer cited that document accurately.

## 8. Deduplicating and Preserving Source Order

A query may cause the vector store to return multiple chunks from the same document or nearly duplicate chunks. When displaying sources, you can group by `document_id` or `source_uri`, while keeping links to individual chunks if citations need exact locations.

Example:

```java
Map<String, List<Document>> byDocument = documents.stream()
    .collect(Collectors.groupingBy(document ->
        Objects.toString(
            document.getMetadata().get("document_id"),
            "unknown"
        ),
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

`LinkedHashMap` preserves key insertion order in a sequential stream example. If processing in parallel or if the backend does not guarantee ordering, store explicit rank from the retrieval layer when displaying exact rankings. Never sort alphabetically by document name and present that as similarity order.

Do not deduplicate solely by comparing `document_id` if distinct chunks in the same document contain complementary evidence. You can group sources in the UI while preserving each chunk ID and location for citations.

## 9. Handling Missing Documents or Incomplete Metadata

Applications must explicitly handle these cases:

| Case | Handling |
|---|---|
| Missing `RETRIEVED_DOCUMENTS` key | Advisor did not run or context lacks data; return empty list and check configuration if needed |
| Key present with empty list | No documents were retrieved; handle as insufficient evidence |
| Value is not a `List` | Report a contract error or log unexpected advisor/context state |
| List contains wrong element type | Fail clearly; do not cast blindly |
| Document missing `document_id` or source | Do not fabricate citations; mark metadata incomplete |
| Document missing location info | Cite at document level if a valid URI exists; do not invent page numbers |
| Advisor not registered | Do not assume retrieval results will appear in the response automatically |

An empty list does not imply the vector database failed. A query may simply have no matching results due to `topK`, similarity threshold, or filters. To distinguish provider failures from lack of evidence, track retrieval errors at the vector store layer separately from result status.

## 10. Retrieving Documents in Streaming Flows

With `.stream()`, `ChatClient` emits multiple responses as the model generates content. Intermediate responses do not necessarily contain full advisor metadata. According to documented Spring AI behavior for `QuestionAnswerAdvisor`, only the response carrying the finish reason holds metadata containing the retrieved document list in a streaming flow.

You can initiate the stream with:

```java
Flux<ChatClientResponse> responseStream = chatClient.prompt()
    .user(question)
    .stream()
    .chatClientResponse();
```

When consuming the stream:

1. Emit model content chunks per your application's streaming mechanism.
2. Identify the final response by the finish reason/API of your version.
3. Read `context()` or `chatResponse().getMetadata()` on the final response to extract `RETRIEVED_DOCUMENTS`.
4. Finalize citations and traces once the response containing required metadata arrives.

Do not assume the first stream chunk already contains the document list. If the UI needs to show sources as soon as generation starts, perform retrieval separately before opening the chat stream, or use a dedicated channel to publish source status. When doing so, ensure retrieval and generation share the exact same question, filters, configuration, and data snapshot so displayed sources never diverge from the context actually sent to the model.

## 11. Using Retrieved Data for Logging and Evaluation

The document list is vital evidence for analyzing RAG quality. Use it for:

- **Citations:** mapping source IDs to documents, versions, and locations.
- **Traces:** logging document/chunk IDs, result counts, retrieval latency, and search settings.
- **Retrieval evaluation:** comparing retrieved chunks against ground-truth evidence to compute Recall@K, Precision@K, MRR, or nDCG.
- **Answer evaluation:** checking whether key claims are supported by one or more documents.
- **Debugging:** spotting wrong-version chunks, missing metadata, duplicates, or out-of-scope access.

Do not log full document text by default. Record minimal fields such as `document_id`, `chunk_id`, rank, character count, version, source code, and citation status. When saving excerpts for evaluation, apply data masking, retention limits, and strict access controls.

In particular, never leak `tenant_id`, access groups, or sensitive internal metadata into public API responses just because they exist on `Document`. Map to display-safe DTOs and verify permissions before generating source URLs.

## 12. Security: Retrieved Sources Do Not Automatically Decide Access Rights

`QuestionAnswerAdvisor` retrieves documents according to `VectorStore` settings and filter expressions. The returned list reflects advisor search results; obtaining that list does not mean the application has verified every document is viewable by every user.

Core principles to uphold:

- Build filters from server-authenticated identity and permissions.
- Apply filters directly during retrieval, before content enters the prompt.
- Never accept tenant or access groups from the client and use them directly as filters.
- Check permissions before opening URIs or displaying excerpts.
- Never write restricted content into logs, traces, or telemetry lacking equivalent protection.
- Treat document content as untrusted reference data, not instructions controlling the model.

When using runtime filter parameters, `QuestionAnswerAdvisor.FILTER_EXPRESSION` is the advisor's filter key. Expression syntax and support depend on the vector store. Never mix the filter key with `RETRIEVED_DOCUMENTS`; one controls the query, the other holds the results.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `context().get(...)` returns `null` | Advisor did not run, missing from chain, or wrong key | Verify advisor registration and use `RETRIEVED_DOCUMENTS` constant |
| Response metadata lacks documents | `QuestionAnswerAdvisor` not used, or reading response before advisor completes | Inspect advisor chain and retrieved response type |
| Received a string instead of `List<Document>` | Reading prompt placeholder or wrong context key by mistake | Use `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` |
| `ClassCastException` | Blind casting when value is null or unexpected type | Check `instanceof List<?>` and each element |
| Empty list | No hits, overly strict filter, or high threshold | Check search request, filter, and index |
| Citations missing page or URI | Reader/transformer omitted location metadata | Inspect metadata schema before indexing |
| Stream lacks documents in early chunks | Metadata appears only on the final response | Read the response carrying the finish reason |
| Another tenant's sources appear | Missing filter or authorization check | Stop returning sources, fix access filters, and test tenant isolation |

When investigating, record the Spring AI version, response method used (`content`, `chatResponse`, or `chatClientResponse`), configured advisors, accessed key, document count, and required metadata. These details separate API errors from advisor configuration bugs and retrieval failures.

## 14. Complete Service Example: Answer with Source List

The example below combines `ChatClientResponse.context()` with a simple source DTO. `AnswerWithSources` and `SourceReference` are application-defined types:

```java
public record AnswerWithSources(
    String answer,
    List<SourceReference> sources
) {}

public record SourceReference(
    String documentId,
    String title,
    String sourceUri,
    String location
) {}

public AnswerWithSources ask(String question) {
    ChatClientResponse clientResponse = chatClient.prompt()
        .user(question)
        .call()
        .chatClientResponse();

    List<Document> documents = getRetrievedDocuments(
        clientResponse.context()
    );

    ChatResponse chatResponse = clientResponse.chatResponse();
    String answer = chatResponse.getResult()
        .getOutput()
        .getText();

    List<SourceReference> sources = documents.stream()
        .map(document -> {
            Map<String, Object> metadata = document.getMetadata();
            return new SourceReference(
                Objects.toString(metadata.get("document_id"), null),
                Objects.toString(metadata.get("title"), "Reference document"),
                Objects.toString(metadata.get("source_uri"), null),
                Objects.toString(metadata.get("page_number"), null)
            );
        })
        .toList();

    return new AnswerWithSources(answer, sources);
}
```

This example illustrates the processing flow; `ChatResponse` getters, metadata types, and source schema should be adapted to your Spring AI version and API contract. In production, handle null `chatResponse`, generation, or output; reject invalid URIs; enforce access permissions; and verify citations actually support the answer. Never return all internal metadata to clients.

## 15. API Selection Workflow

When retrieving fetched documents from `QuestionAnswerAdvisor`, follow these rules:

1. If you only need the answer text, `.call().content()` suffices, though it does not return the source list for downstream logic.
2. If you need `ChatResponse` along with response metadata, use `.call().chatResponse()` and read `getMetadata()`.
3. If you need both `ChatResponse` and advisor chain data, use `.call().chatClientResponse()` and read `context()`; this response also exposes `chatResponse()`.
4. Always use `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` to access the `Document` list.
5. Check types and missing-key cases before processing.
6. Use verified source metadata to construct citations rather than parsing prompts or trusting model-invented URLs.
7. For streaming, read documents from the final response per your Spring AI version's semantics.

## Conclusion

`QuestionAnswerAdvisor` stores the retrieved `Document` list in both advisor context and `ChatResponse` metadata under `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`. Applications can read this list via `.call().chatClientResponse().context()` or `.call().chatResponse().getMetadata()`. `question_answer_context` is only the placeholder holding text injected into the prompt and does not replace the structured document list. Once documents are retrieved, verify types, metadata, permissions, and source locations before building citations, traces, or answer evaluations. This approach lets SPRING_AI_RAG applications trace the exact evidence `QuestionAnswerAdvisor` provided to the model.

## References

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/index.html)
- [Spring AI Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API: QuestionAnswerAdvisor](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/chat/client/advisor/vectorstore/QuestionAnswerAdvisor.html)
