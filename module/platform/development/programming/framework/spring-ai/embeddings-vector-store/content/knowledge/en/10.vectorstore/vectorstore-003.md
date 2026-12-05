# Adding Documents with add and Integrating the DocumentWriter Role

In Spring AI, `VectorStore` is the abstraction that stores `Document` instances together with embedding vectors for similarity search. Once ingestion has read and prepared the data, the application typically calls `VectorStore.add(List<Document>)` to insert documents into the vector store. In an ETL pipeline, this write step can be placed after `DocumentReader` and `DocumentTransformer` via the `DocumentWriter` role.

Understanding both perspectives helps organize ingestion flexibly: `add()` expresses the vector store's specialized write operation, while `DocumentWriter` describes the role of a component that receives a list of documents and writes them to a storage target. During integration, keep IDs, content, and metadata accurate; control batching; understand how `EmbeddingModel` is invoked; and verify the backend's update behavior.

## 1. VectorStore.add in a Spring AI Pipeline

`VectorStore` provides a uniform interface for storing and retrieving documents by vector. In the ingestion step, `add(List<Document>)` receives the prepared list of documents. The vector store adapter usually coordinates with the configured `EmbeddingModel` to generate vectors from the content, then saves the vectors alongside documents and metadata according to the backend's capabilities.

```mermaid
flowchart LR
    A[Data Source] --> B[DocumentReader]
    B --> C[List Document]
    C --> D[DocumentTransformer]
    D --> E[Normalized / Chunked Documents]
    E --> F[DocumentWriter]
    F --> G[VectorStore.add]
    G --> H[EmbeddingModel]
    H --> I[Vector database]
    I --> J[Similarity Search]
```

Component roles:

| Component | Responsibility |
|---|---|
| `DocumentReader` | Read the source and produce a list of `Document` |
| `DocumentTransformer` | Clean text, enrich metadata, filter, or split into chunks |
| `DocumentWriter` | Accept a list of documents and pass them to the write target |
| `VectorStore` | Store documents with vectors and expose search/delete APIs |
| `EmbeddingModel` | Generate embedding vectors from content passed by the vector store |

`DocumentWriter` is a role at the ETL layer; `VectorStore` is a specialized abstraction for vector storage and retrieval. A vector store can fulfill the writer role in a pipeline. If you only need direct writes, calling `add()` is clear and straightforward.

## 2. Preparing Documents Before Calling add

A `Document` typically carries an ID, content, and metadata. The quality of data passed into `VectorStore` determines traceability, updateability, and result filtering later on.

Example creating documents:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

List<Document> documents = List.of(
        Document.builder()
                .id("runbook-payment-v3:chunk-000")
                .text("Before opening traffic, confirm the payment-api health check succeeds.")
                .metadata("source", "payment-runbook.md")
                .metadata("documentId", "runbook-payment-v3")
                .metadata("chunkIndex", 0)
                .metadata("version", "3.0")
                .metadata("service", "payment-api")
                .build(),
        Document.builder()
                .id("runbook-payment-v3:chunk-001")
                .text("If the health check fails, stop the rollout and escalate the incident to the operations team.")
                .metadata("source", "payment-runbook.md")
                .metadata("documentId", "runbook-payment-v3")
                .metadata("chunkIndex", 1)
                .metadata("version", "3.0")
                .metadata("service", "payment-api")
                .build()
);
```

IDs and metadata follow application conventions. Before writing, verify:

- IDs are unique within the backend scope and stable across retries or re-indexing.
- Content is not unintentionally null or empty.
- Metadata uses data types supported by the adapter.
- Chunks fit within the embedding model's token limit.
- `source`, `documentId`, `version`, or equivalent fields are present for traceability.
- Authorization or tenant fields come from a trusted source.

Avoid stuffing complex objects into metadata. Vector stores typically restrict which data types or structures can be stored and filtered in metadata. Complex business data can remain in the source system, while metadata holds only the keys needed for filtering and traceability.

## 3. Adding Documents Directly with VectorStore.add

After creating a `VectorStore` bean and configuring a compatible embedding model, you can call `add()`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexService {

    private final VectorStore vectorStore;

    public KnowledgeIndexService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return;
        }

        vectorStore.add(documents);
    }
}
```

When calling `add`, the application passes the list of documents to the adapter. The adapter is responsible for coordinating with the embedding model and the storage backend. The application does not need to pre-compute vectors if the vector store is already configured to do so.

### 3.1. How is EmbeddingModel Connected to VectorStore?

In Spring AI configurations, `VectorStore` is usually constructed with a compatible `EmbeddingModel`. Depending on the backend, configuration can be handled via Spring Boot auto-configuration or the adapter's own builder.

Conceptual flow:

1. The application calls `vectorStore.add(documents)`.
2. The adapter extracts document content according to its implementation.
3. The adapter calls `EmbeddingModel` to generate vectors for the content to be stored.
4. The adapter stores IDs, content, metadata, and vectors in the backend.
5. Once the write operation completes per the adapter's contract, the method returns.

Do not assume every adapter calls the embedding provider with the same number of requests or the same batch size. Some implementations may split requests or handle them through their own mechanisms. Check the limits of your embedding provider, vector database, and deployed adapter version.

### 3.2. Avoiding Accidental Double Embedding

If the application calls `EmbeddingModel` directly and then passes `Document` objects without attached vectors into `VectorStore.add()`, the adapter may invoke the model a second time. This increases cost and latency.

For standard flows, let `VectorStore` manage embedding generation. Only call `EmbeddingModel` separately when there is a clear requirement such as inspecting vectors, using a custom backend that accepts pre-computed vectors, or controlling an isolated embedding pipeline. Whether pre-computed vectors can be written depends on the backend API; `VectorStore.add(List<Document>)` does not by default accept an application-computed vector array.

## 4. What is DocumentWriter?

In Spring AI ETL, `DocumentWriter` represents a component that receives a list of `Document` instances to write to a storage target. It decouples the read/transform pipeline from the details of the final destination.

A pipeline typically looks like:

```text
DocumentReader
    -> DocumentTransformer
    -> DocumentWriter
```

For example:

- A reader can read files, PDFs, HTML, or data from a database.
- A transformer can clean text, add metadata, or split into chunks.
- A writer can write to a vector store, a document repository, or another target system.

Thanks to this abstraction, the application can change the read source or write destination without rewriting the entire orchestration flow. `DocumentWriter` does not perform chunking or embedding generation itself; that belongs to the transformer or specific writer/adapter.

### 4.1. Using VectorStore as a DocumentWriter

In Spring AI versions where `VectorStore` implements the `DocumentWriter` contract, you can pass the vector store directly to the write step. If you want to decouple dependencies or if an adapter version only exposes the `add` API, you can wrap it with a method reference:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentWriter;
import org.springframework.ai.vectorstore.VectorStore;

DocumentWriter writer = documents -> vectorStore.add(documents);

List<Document> preparedDocuments = transformer.apply(sourceDocuments);
writer.accept(preparedDocuments);
```

This snippet illustrates `DocumentWriter` as a sink accepting a list. Check the exact package and contract of `DocumentWriter` in your Spring AI release; APIs can vary across versions. When `VectorStore` already implements `DocumentWriter` directly, no intermediate adapter is needed.

### 4.2. Creating a Custom Writer When Write Rules Are Needed

A custom writer is useful when the application needs to validate data, record metrics, batch writes, or enforce rules before calling the vector store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentWriter;
import org.springframework.ai.vectorstore.VectorStore;

public final class ValidatingVectorStoreWriter implements DocumentWriter {

    private final VectorStore vectorStore;

    public ValidatingVectorStoreWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public void accept(List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return;
        }

        for (Document document : documents) {
            if (document.getId() == null || document.getId().isBlank()) {
                throw new IllegalArgumentException("Document ID is required");
            }
            if (document.getText() == null || document.getText().isBlank()) {
                throw new IllegalArgumentException("Document text is required");
            }
        }

        vectorStore.add(documents);
    }
}
```

This writer demonstrates a simple validation layer. For media documents, check the appropriate content type instead of requiring `getText()` to be populated. In production, validation should also check metadata, token limits, provenance, and access permissions.

## 5. Combining Reader, Transformer, and Writer

Basic pipeline example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentReader;
import org.springframework.ai.document.DocumentWriter;
import org.springframework.ai.transformer.DocumentTransformer;

public class DocumentIngestionPipeline {

    private final DocumentReader reader;
    private final DocumentTransformer transformer;
    private final DocumentWriter writer;

    public DocumentIngestionPipeline(
            DocumentReader reader,
            DocumentTransformer transformer,
            DocumentWriter writer) {
        this.reader = reader;
        this.transformer = transformer;
        this.writer = writer;
    }

    public void run() {
        List<Document> sourceDocuments = reader.get();
        List<Document> preparedDocuments = transformer.apply(sourceDocuments);
        writer.accept(preparedDocuments);
    }
}
```

This is a minimal orchestration example using the ETL abstractions. The reader, transformer, and writer are injected so implementations can be swapped. For large sources, do not assume `reader.get()` is appropriate because it may return the entire list in memory. In that case, use a paginated reader or custom batch source and invoke transformer/writer in bounded iterations.

### 5.1. Batching Before Calling VectorStore.add

When a source is already partitioned into batches, you can write batch by batch:

```java
for (List<Document> batch : documentBatches) {
    List<Document> prepared = transformer.apply(batch);
    writer.accept(prepared);
}
```

`documentBatches` is a batch source supplied by the application. This caps the number of documents per write, though to truly bound memory, the source must also stream or paginate; avoid materializing a list holding every batch of the entire source upfront.

Batch sizing should account for document count, total tokens, and byte size. If a transformer expands one document into many chunks, bound the output size as well so you do not produce an oversized batch after transformation.

## 6. IDs, Metadata, and Behavior When Adding Duplicate Documents

Document IDs play a crucial role in writes and data lifecycle management. When ingestion re-runs, the application needs to know whether a document is a new record, an update, or an already-written record.

### 6.1. Using Stable IDs

A chunk ID can be constructed from the source document ID, revision, and chunk index:

```text
policy-access:v3:chunk-000
policy-access:v3:chunk-001
policy-access:v3:chunk-002
```

When the same revision is re-ingested, stable IDs give the adapter/backend a chance to recognize the same record. When content changes, the revision or content hash should reflect the change per application policy.

### 6.2. Do Not Assume add Is Always Upsert

The method name `add()` does not guarantee identical behavior across all vector stores when an ID already exists. Backends may update, skip, fail, or apply different semantics depending on the adapter and configuration.

Before designing retries or re-indexing, verify:

- Does a duplicate ID overwrite old content and vectors?
- Is metadata updated alongside content?
- Is adding a batch atomic?
- When one document fails, have preceding documents in the batch already been persisted?
- How are documents deleted by ID or metadata filter?

If upsert is required, use semantics explicitly supported by the backend and test them concretely. Do not rely on general assumptions inferred from the name `add()`.

### 6.3. Essential Metadata

Examples of metadata commonly useful during writes:

| Key | Example | Purpose |
|---|---|---|
| `source` | `access-policy.md` | Origin |
| `documentId` | `policy-access` | Parent document |
| `chunkIndex` | `2` | Chunk sequence |
| `version` | `3.0` | Content version |
| `tenantId` | `tenant-17` | Tenant scope |
| `status` | `ACTIVE` | Validity status |

Metadata must fit the backend's storage and filtering capabilities. Authorization fields must be derived from server-side authentication information; do not trust metadata or filters declared by the client.

## 7. Deleting and Updating Documents

`VectorStore` typically provides deletion APIs by list of IDs and/or filter expression depending on version and adapter. When updating a source document, the application must identify old chunks belonging to that document and delete or invalidate them according to the re-indexing strategy.

Example deleting by ID:

```java
vectorStore.delete(List.of(
        "policy-access:v2:chunk-000",
        "policy-access:v2:chunk-001"
));
```

The snippet above illustrates deletion by ID list. Filter delete syntax and support depend on the adapter. For multi-chunk documents, store `documentId` or `parentId` in metadata so all chunks from the same source can be located and managed.

An update workflow may consist of:

1. Read and build the new revision of the document.
2. Create chunks with IDs tied to the new revision.
3. Write the new revision to the vector store.
4. Verify chunk count, metadata, and retrievability.
5. Switch active status to the new revision.
6. Delete the old revision once it is safe to do so.

Deleting the old revision before writing the new revision succeeds can cause temporary document loss. For critical data, consider a blue-green strategy or validity status flags to avoid gaps.

## 8. Handling Write Errors

Calling `add()` can fail due to the embedding provider, network, rate limits, schema errors, invalid metadata, or an unavailable vector database. Distinguish transient errors from data errors.

| Error Type | Example | Handling Direction |
|---|---|---|
| Transient error | Timeout, HTTP 429, connection failure | Retry with backoff and max attempts |
| Data error | Empty document, token limit exceeded | Fix, split smaller, or route to DLQ |
| Configuration error | Vector dimension mismatch, wrong schema | Halt ingestion and fix configuration |
| Authorization error | Missing write or source read permissions | Stop affected scope and resolve permissions |
| Backend error | Database unavailable | Controlled retry or pause batch |

### 8.1. Retries and Idempotency

If a client times out after the backend already succeeded in writing, a retry can resend the same batch. To avoid creating duplicate records or corrupt overwrites:

- Use stable IDs for every document/chunk.
- Verify the backend's duplicate-ID behavior.
- Use upsert or an idempotency key if supported by the backend.
- Save checkpoints only after a batch has been successfully written.
- Do not advance checkpoints when the writer reports an error.
- Retry partially or split batches to isolate a failing document.

### 8.2. Do Not Assume Atomic Batch Writes

`VectorStore.add(List<Document>)` accepts a list, but the general API does not guarantee all-or-nothing writes across every backend. On error, part of the data may already be persisted depending on the adapter. Therefore, retries must be idempotent and progress must be tracked according to the backend's actual semantics.

If per-document status is required, build a writer/adapter that returns status by ID rather than relying solely on `add()`, which returns no detailed result.

## 9. Verifying Data After Writing

After adding documents, you can check with a similarity search using a representative query:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
        .query("Procedure when the health check fails")
        .topK(5)
        .build();

List<Document> results = vectorStore.similaritySearch(request);

for (Document result : results) {
    System.out.println("ID: " + result.getId());
    System.out.println("Metadata: " + result.getMetadata());
    System.out.println("Score: " + result.getScore());
    System.out.println(result.getText());
}
```

Finding the document in the top K is a useful smoke check, but it does not prove the entire batch was written accurately. Reconcile batch counts, IDs, metadata, and errors. Score is a ranking signal per metric/adapter, not a probability of content correctness.

Recommended checks:

- Input document/chunk count compared against confirmed written records.
- No unintended duplicate IDs.
- Source, version, and tenant metadata intact.
- Vectors have dimensions matching the index.
- Sample queries return the expected documents and sources.
- Old documents are updated or deleted according to policy.

## 10. Choosing the Right Write Approach

| Scenario | Approach | Reason |
|---|---|---|
| A small number of documents | Call `vectorStore.add(documents)` | Simple and explicit intent |
| Standardized ETL pipeline | Use `DocumentWriter` at the sink stage | Separates read source, transforms, and write target |
| Very large source | Read in batches and invoke writer per batch | Bounds memory and request size |
| Custom validation/metrics needed | Wrap `VectorStore` with an application writer | Adds pre/post-write checks and observability |
| Revision-based updates needed | Stable IDs and upsert/re-index workflow | Controls old vs. new records |
| Per-document error tracking needed | Writer/adapter returning detailed results | Simplifies retries and error isolation |

Do not add a `DocumentWriter` layer merely to rename `vectorStore.add()` if it provides no value in orchestration, validation, or substitutability. An abstraction is valuable when it clarifies responsibility boundaries or makes the pipeline easier to test.

## 11. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Calling `add` with an oversized list | High RAM usage, exceeding provider/backend limits | Batch by document count, tokens, and bytes |
| Documents missing IDs or source metadata | Hard to update and trace | Generate stable IDs and standard metadata |
| Assuming `add` is always upsert | Duplicate writes or errors on existing IDs | Verify adapter semantics |
| Generating embeddings separately then calling `add` again | Higher cost and latency | Let `VectorStore` manage embeddings when appropriate |
| Calling `reader.get()` on huge sources | Loads all data into RAM | Use appropriate paginated/streaming readers |
| Ignoring writer errors | False completion signals and data loss | Halt batch or isolate errors with logging |
| Non-idempotent retries | Duplicate records or corrupted content | Stable IDs and backend-appropriate upsert |
| Trusting client-supplied metadata filters | Risk of cross-tenant access | Build filters from authenticated identity |
| Skipping post-write verification | Missing or malformed chunks go undetected | Reconcile IDs, counts, and retrieval smoke tests |

## 12. Implementation Checklist

- [ ] `VectorStore` is configured with a compatible embedding model.
- [ ] Documents have valid IDs, text, and metadata.
- [ ] Document sizes stay within model/provider limits.
- [ ] Batches bound document count, tokens, and bytes.
- [ ] Large sources are read with pagination or streaming.
- [ ] The `DocumentWriter` role is used when decoupling the sink from the pipeline.
- [ ] `DocumentWriter` and `VectorStore` APIs are verified for the Spring AI release.
- [ ] Embeddings are not generated twice unintentionally.
- [ ] Backend duplicate-ID/upsert behavior has been tested.
- [ ] Retries are bounded and write operations are idempotent.
- [ ] Separate handling exists for failed batches and failed documents.
- [ ] Source, version, tenant, and status metadata are preserved accurately.
- [ ] Write outcomes are verified via reconciliation and sample queries.
- [ ] A workflow exists to update/delete old chunks when sources change.

## 13. Key Takeaways

- `VectorStore.add(List<Document>)` is the specialized operation for adding documents to a vector store.
- The adapter typically coordinates with the configured `EmbeddingModel` to generate vectors and persist data.
- `DocumentWriter` describes the sink role accepting a list of documents in ETL; `VectorStore` can fill this role depending on the API release.
- Use `DocumentWriter` to decouple reader, transformer, and writer; call `add()` directly when explicit store interaction is preferred.
- Maintain stable IDs, source metadata, and versions to manage retries, updates, and deletions.
- Batch writes to bound memory, tokens, and request sizes; read large sources via pagination or streaming.
- Do not assume `add()` shares identical upsert, transactional, or atomic batch semantics across all backends.
- Verify counts, IDs, metadata, and retrieval after writing to confirm ingestion.

Properly combining `VectorStore.add()` and the `DocumentWriter` role gives a Spring AI pipeline a clean, replaceable, and controllable write boundary. Paired with bounded batches, stable IDs, and post-write verification, an application can ingest documents more reliably and manage the vector lifecycle effectively.
