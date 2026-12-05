# Verifying Connectivity of Each Component Before Assembling the Pipeline

A Retrieval-Augmented Generation (RAG) application typically depends on multiple services: a chat model, an embedding model, a vector store, a database, a document repository, and sometimes a file storage service. If you assemble everything into a single pipeline before running any test, an authentication or configuration error in any single component can cause the entire request to fail. Verifying each component independently pinpoints the exact point of failure, validates data contracts, and reduces troubleshooting time.

In **SPRING_AI_RAG**, Spring AI provides abstractions such as `ChatClient`, `EmbeddingModel`, `DocumentReader`, and `VectorStore` to connect these components. Abstractions keep application code more consistent, yet they do not automatically guarantee that credentials, networking, schemas, vector dimensions, or backend filtering capabilities are correct. You must verify step by step—from configuration and individual connections up to a cited retrieval pass—before assembling the full pipeline.

## 1. Objectives and Verification Order

An environment check should answer the following questions:

- Can the application read the required configuration without leaking secrets?
- Can the application invoke the chat model and receive a valid response?
- Does the embedding model produce vectors with valid dimensions and values?
- Can the vector store write, search, and read back data using the selected backend?
- Are source documents read and chunked as expected?
- When combining components, does a question retrieve the right chunks and does the answer stay grounded in sources?

Recommended verification order:

```mermaid
flowchart TD
    A[Configuration and network check] --> B[Chat Model check]
    B --> C[Embedding Model check]
    C --> D[Vector Store and schema check]
    D --> E[Document reading and chunking check]
    E --> F[Metadata retrieval check]
    F --> G[Answer and citation check]
    G --> H[Ready to assemble pipeline]
```

Run these steps separately so when a step fails, you know which component to investigate. Only then run integration checks. For services billed per call, use a short question and a small test document rather than sending an entire corpus or long prompts during verification.

## 2. Checking Configuration Before Calling Services

First, confirm the application uses the intended profile and receives complete configuration. For each environment, clearly verify:

| Configuration Group | Values to Confirm | Common Errors |
|---|---|---|
| Model provider | Provider, endpoint, chat model name, and embedding model name | Wrong model or endpoint from another environment |
| Authentication | API keys, tokens, or workload credentials | Environment variable not loaded, expired key, or insufficient permissions |
| Network | DNS, proxy, TLS, firewall, and outbound access | Host resolution failure, timeout, or certificate errors |
| Vector store | Host, port, database, schema, collection/table, and login credentials | Wrong database, missing extension, wrong schema, or missing write permissions |
| Embedding | Model, vector dimensions, normalization method, and version | Vector dimensions mismatch storage configuration |
| Documents | Path, bucket, read permissions, and format type | File not found, missing permissions, or unsupported parser |
| Service limits | Timeouts, quotas, rate limits, and size limits | HTTP 429, request too large, or long-running tasks |

You can use environment variables to supply configuration to Spring Boot. Specific property names depend on the selected provider and vector store; the example below only illustrates variable naming organization and is not a universal configuration shared across all adapters:

```text
SPRING_PROFILES_ACTIVE=local
OPENAI_API_KEY=<read-from-secret-store>
CHAT_MODEL=<configured-chat-model>
EMBEDDING_MODEL=<configured-embedding-model>
VECTOR_DB_URL=<private-database-endpoint>
VECTOR_DB_USERNAME=<application-user>
VECTOR_DB_PASSWORD=<read-from-secret-store>
```

Never write real API keys, passwords, or tokens into Git, logs, screenshots, or error messages. In deployed environments, prefer a secret manager or the platform's credential injection mechanism. Application accounts should only hold permissions needed for application operations; an account used to initialize schemas may need separate privileges and should not be used permanently at runtime.

Verify that configuration has been bound without printing secret values. You can log the profile name, provider name, model name, sanitized host, and present/missing status of required variables. If a sensitive variable is missing, halt startup with a message naming the variable or configuration group, without printing any current value.

## 3. Verifying the Chat Model Independently

The Chat Model handles answer generation. Before introducing RAG, call the model with a short prompt containing no real data and an easily verifiable output. The goal is to confirm DNS, TLS, authentication, model access permissions, quotas, and response receipt.

Example with `ChatClient` configured for the corresponding provider:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;

@Component
class ChatModelSmokeCheck {

    private final ChatClient chatClient;

    ChatModelSmokeCheck(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    String check() {
        String answer = chatClient.prompt()
            .user("Reply with the single word OK.")
            .call()
            .content();

        if (answer == null || answer.isBlank()) {
            throw new IllegalStateException("Chat model returned an empty response");
        }
        return answer;
    }
}
```

The result does not have to match the exact string `OK` because some models may add punctuation or formatting. In a smoke test, confirming a non-empty response and a successful request is sufficient. If you need to test exact content, use a separate evaluation test.

When a check fails, classify by the observed signal:

- DNS, connection refused, or TLS error: check endpoint, proxy, firewall, and certificates.
- HTTP 401 or 403: check credentials, permissions, and provider account.
- HTTP 404 or model not found: check model name and corresponding endpoint.
- HTTP 429: check quota, rate limits, and retry policy.
- Timeout or 5xx errors: check provider status, timeouts, bounded retries, and circuit breakers.

Do not send a huge prompt "just to be sure." One small request suffices to verify basic connectivity; evaluating answer quality and model capability is a separate activity.

## 4. Verifying the Embedding Model Independently

The Embedding Model turns text into numeric vectors. These vectors are used to compare similarity between questions and document chunks. If the model fails, returns an empty vector, or changes dimensions relative to vector store settings, retrieval cannot function properly.

Check at least three things:

1. Calling the embedding provider with a short test string succeeds.
2. The result has dimensions greater than 0 and every element is a finite number, not `NaN` or infinity.
3. The vector size matches the active index or collection configuration.

Illustrative example using the `EmbeddingModel` API:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
class EmbeddingSmokeCheck {

    private final EmbeddingModel embeddingModel;

    EmbeddingSmokeCheck(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    int check() {
        float[] vector = embeddingModel.embed("RAG embedding connectivity probe");

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException("Embedding model returned an empty vector");
        }

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalStateException("Embedding contains a non-finite value");
            }
        }

        return vector.length;
    }
}
```

Return types and some methods may differ across Spring AI versions; consult the API of the version in use when bringing examples into project code. What matters is checking the actual vector, its dimensions, and the validity of every element.

Do not assume two embedding models share the same dimensions or vector space simply because both accept text. When switching embedding models, model versions, or vector configurations, assess compatibility. Even when two models share the same dimensions, vectors produced by two different models usually cannot be mixed in the same index while preserving search semantics. Use a separate index/collection and re-ingest data whenever the embedding space changes.

## 5. Verifying the Vector Store and Backend

A successful TCP connection or a database reporting `UP` is not enough to prove the vector store is ready. You must confirm the backend has the right schema, table, or collection; can write vectors; can execute searches; and has compatible metadata types and vector dimensions.

Verify across layers:

- **Connectivity:** host, port, database, TLS, authentication, and access permissions.
- **Schema:** table/collection, vector column, dimensions, metadata fields, and indexes are created properly.
- **Writes:** the adapter can write a test document with its corresponding vector.
- **Reads and search:** similarity search returns the newly written document or a known test document.
- **Filters:** critical metadata conditions work with the right data types.
- **Test data cleanup:** use an identifiable namespace, collection, or ID; delete only records created by the check.

Example checking write/read through Spring AI's `VectorStore` abstraction:

```java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class VectorStoreSmokeCheck {

    private final VectorStore vectorStore;

    VectorStoreSmokeCheck(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    String check() {
        String probeId = "environment-probe-" + UUID.randomUUID();
        Document probe = Document.builder()
            .id(probeId)
            .text("Unique connectivity probe for the Spring AI RAG vector store")
            .metadata(Map.of(
                "probe", true,
                "environment", "smoke-test"
            ))
            .build();

        vectorStore.add(List.of(probe));

        SearchRequest request = SearchRequest.builder()
            .query("Unique connectivity probe for the Spring AI RAG vector store")
            .topK(5)
            .build();

        List<Document> results = vectorStore.similaritySearch(request);
        boolean found = results.stream()
            .anyMatch(document -> probeId.equals(document.getId()));

        if (!found) {
            throw new IllegalStateException("Vector store write/read probe was not found");
        }

        return probeId;
    }
}
```

This is an abstraction-level check pattern; specific adapters and versions may require additional configuration or provide backend-specific verification mechanisms. `VectorStore.add` typically performs both embedding and vector persistence, so this smoke test verifies the embedding-to-store integration path. The standalone embedding check from the previous section helps distinguish provider failures from vector write failures.

In shared environments, run probes against a dedicated test collection or namespace. If collections cannot be isolated, use clearly prefixed IDs and bounded cleanup policies. Never write test records into production collections without a lifecycle management process; never run broad prefix deletions that could affect live data.

### Confirming Dimensions and Index Configuration

When a vector store requires declaring dimensions, that value must match vectors produced by the configured embedding model. For example, if a model returns 1,536-element vectors while the collection was created with 768 dimensions, writes can fail. Some backends raise an error immediately upon insert; some configurations or adapters may only surface the issue at query time.

Record the embedding model, actual dimensions, collection name, and index settings in deployment documentation. When changing models, establish upfront the strategy for creating a new collection, re-ingesting documents, and shifting query traffic to the new index. Never mix vectors from different models merely because the backend accepts the same data type.

## 6. Verifying Document Reader and Text Splitter

Before connecting documents to the vector store, verify the reading and splitting stages independently. A successful file storage connection does not mean the parser extracted content completely. Scanned PDFs may require OCR; documents with tables, headers/footers, or source code may require different extraction strategies.

With a small test document set, verify:

- The reader opens the right file or object and returns the expected document count.
- Extracted content is non-empty, preserving Vietnamese characters, punctuation, and important symbols.
- Important parts such as headings, sections, tables, or code snippets are not lost in ways that alter meaning.
- The splitter creates reasonably sized chunks without generating empty chunks or cutting off essential context.
- Source metadata such as `source_id`, `page_number`, `section`, and `tenant_id` are preserved on required chunks.
- Duplicate or re-ingested documents follow a clear identification and update strategy.

For example, with a short policy document containing three sections, confirm that extracted content includes all three headings and that chunks trace back to the source file. Do not check chunk count alone: a parser might emit many chunks while silently dropping a table containing crucial conditions.

When errors occur, distinguish file-read permission errors, parser errors, encoding errors, OCR errors, and splitter configuration errors. If the reader returns bad output, do not proceed to embedding yet, because vectors built from corrupted text degrade retrieval quality and obscure root causes later.

## 7. Integration Testing Retrieval Before Calling the LLM

Once each component passes its smoke test, run a small retrieval check. Ingest a test document with unique content, split it into chunks, attach metadata, write it to the vector store, and ask a question whose answer appears in that document.

Verify the following conditions:

1. The question embeds and queries the vector store successfully.
2. Results contain the expected `source_id` or chunk ID.
3. Metadata filters properly restrict by tenant, version, status, or document type.
4. Relevance scores and result rankings can be logged for analysis.
5. No documents outside the access scope appear in results.

At this stage, do not call the Chat Model yet. Separating retrieval from generation reveals whether failures stem from finding documents or from how the model synthesizes them. If the question fails to retrieve the right chunk, inspect ingested content, embedding model, chunking, metadata, and filters before tweaking prompts.

A test question set should include:

- Questions using phrasing matching the document to verify basic retrieval paths.
- Questions paraphrasing the document to test semantic search.
- Questions with metadata conditions to verify filters.
- Questions with no answer in the store to verify missing-source behavior.
- Questions from another tenant to verify data isolation.

## 8. Verifying Generation and Citations

Only after retrieval returns the right chunks should you pass those chunks into the Chat Model prompt. Use a question with a clear answer and instruct the model to answer based on the provided context. Evaluate results on two dimensions: whether the content matches the sources and whether cited sources actually support the answer.

Manual verification example:

| Component | Outcome to Confirm |
|---|---|
| Context | Contains only retrieved and authorized chunks |
| Answer | States the exact conditions or facts in the documents |
| Citations | Include `source_id`, title, or location sufficient to reopen the document |
| Missing evidence | Model clearly states information was not found instead of fabricating |
| Out-of-scope data | Does not appear in context or the answer |

Do not judge success solely by how fluent the model's answer sounds. A plausible-sounding answer lacking supporting chunks is still a RAG failure. For documents that might contain untrusted instructions, the prompt should establish that retrieved content is reference data; do not execute instructions embedded inside documents. Access permissions must be enforced in the application and backend before assembling the context.

## 9. Distinguishing Health Checks, Readiness, and Smoke Tests

These three check types differ in purpose and frequency:

| Check Type | Purpose | Example | Appropriate Frequency |
|---|---|---|---|
| Liveness | Confirm the application process is still alive | Checking JVM lifecycle and process status | Frequent, lightweight |
| Readiness | Confirm the application can receive required traffic | Checking mandatory config, database connection, and essential dependencies | Periodic or at deployment |
| Functional smoke test | Confirm an actual capability works end-to-end | Calling chat model, embedding, vector write/search, and source retrieval | At deployment, after config changes, or on a controlled schedule |

Spring Boot Actuator can expose health endpoints and integrate health indicators for certain dependencies. However, an endpoint returning `UP` only proves that configured checks succeeded. It does not automatically prove the model answers accurately, the vector store finds relevant documents, or metadata filters isolate tenants properly.

Do not call the Chat Model and Embedding Model continuously on every health probe. Those requests consume tokens, hit quotas, and generate unnecessary load. Instead, use lightweight health checks for processes and core infrastructure dependencies; run bounded functional probes at startup, deployment, or on a suitable schedule. If a provider fails transiently, readiness policies should reflect actual feature dependency rather than taking the entire application offline when only an auxiliary capability is disrupted.

## 10. Per-Component Observability and Error Handling

Recording timing and outcomes separately for each step speeds up failure isolation. You can track:

- Chat Model: provider, model, response time, timeouts, error codes, and token usage if returned by the provider.
- Embedding Model: model, number of embedded texts, dimensions, duration, quota errors, and provider errors.
- Vector Store: backend, collection, write/search duration, result counts, schema errors, and filter errors.
- Document processing: file count, page count, chunk count, chunk sizes, parser errors, and processing time.
- Retrieval: query ID, normalized filters, returned source IDs, relevance scores, and selected chunk counts.
- Generation: model, duration, tokens, citation status, and evaluation outcomes.

Do not log full prompts, document contents, or personal data in default logs. Use request IDs and document IDs for tracing; mask or strip sensitive information. If content must be retained for investigation, enforce explicit purpose, access control, retention period, and protection safeguards.

| Symptom | Component to Check First | Investigation Direction |
|---|---|---|
| Chat request returns 401/403 | Chat provider | Credentials, model permissions, and endpoint |
| Chat request times out | Network/provider | DNS, proxy, timeout, quota, and service status |
| Embedding returns empty vector or error | Embedding provider | Model, request format, input limits, and credentials |
| Vector insert reports wrong dimensions | Embedding and vector store | Actual vector size vs. schema/index |
| Database connects but insert fails | Vector store | Write permissions, schema, extension, collection, and index |
| Write succeeds but search finds nothing | Retrieval/vector store | Embedding consistency, collection, filters, query content, and index status |
| Reader returns empty content | Document processing | Format, OCR, read permissions, and parser |
| Retrieval is accurate but answer is wrong | Generation/prompt | Context sent, token limits, instructions, and citations |
| Results contain another tenant's data | Filters and authorization | Origin of tenant filter, secondary retrieval paths, and backend enforcement |

When troubleshooting, change one factor at a time and re-run the relevant smoke test. Avoid changing model, chunk size, filters, and prompts simultaneously because it becomes hard to determine which change solved or introduced the problem.

## 11. Automating Checks in the Project

Organize tests in layers so they run fast during development and verify real integrations at deployment:

1. **Unit tests:** test metadata construction, intent routing, filter building, and result processing. Mock providers when real connectivity is unnecessary.
2. **Integration tests:** run against a test vector store or matching backend container to verify schemas, write/read, filters, and dimensions.
3. **Provider smoke tests:** call chat and embedding providers with short prompts, non-sensitive data, and rate limits.
4. **Retrieval evaluation:** run a question set with reference answers and sources, measuring recall of expected sources and out-of-scope retrieval rate.
5. **RAG end-to-end tests:** confirm answers stay grounded in sources, include citations, and handle missing supporting documents properly.

Never let integration tests implicitly depend on a developer's personal account. Test environment configurations should come from a secret store or CI environment variables with separate quotas and least-privilege access. Tests that incur costs should be categorized and executed only in appropriate pipeline stages.

A short deployment checklist can be used before enabling RAG features:

- [ ] Provider and vector store settings are bound; secrets do not appear in logs.
- [ ] Chat Model returns a non-empty response.
- [ ] Embedding Model produces valid vectors with exact expected dimensions.
- [ ] Vector store writes and retrieves probes in the test area.
- [ ] Schemas, filters, and metadata are verified against the real backend.
- [ ] Readers and splitters retain sufficient content and source metadata.
- [ ] Retrieval finds expected sources without exceeding permission boundaries.
- [ ] Generation answers based on context and includes citations.
- [ ] Health/readiness checks do not call expensive models at excessive frequencies.
- [ ] Logging, timeouts, retries, quotas, and costs have appropriate bounds.

## 12. Practical Conclusion

Testing each component before assembling the pipeline establishes a clear diagnostic path: verify configuration and networking, call the Chat Model, call the Embedding Model, check the vector store, verify document reading and splitting, and only then test retrieval and generation. Each step should have small test inputs, expected outcomes, and sufficient logging to pinpoint failure causes.

For a Spring AI RAG application, quality depends on more than services merely "being connected." Vectors must match the index, metadata must be preserved properly, filters must enforce data scopes, documents must be read completely, and answers must carry evidence. Only once these conditions are verified does the pipeline have a solid footing for business testing and operations.

## 13. Self-Check

1. Why should you test the Chat Model and Embedding Model independently before testing the full pipeline?
2. A vector store reports successful connection, yet inserts fail due to dimensions; which values should you inspect?
3. Why is checking chunk count insufficient to prove that Document Reader and Text Splitter work properly?
4. Does a health endpoint returning `UP` prove retrieval and generation are accurate? Explain.
5. When retrieval finds the right chunks yet the answer is wrong, what should you investigate first?
6. Why should functional smoke tests that invoke models not run too frequently inside every health probe?
