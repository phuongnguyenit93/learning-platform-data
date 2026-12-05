# Document and the Roles of Content, ID, Metadata, and Retrieval Score

In Spring AI, `Document` is the central data unit used to represent knowledge content that a Retrieval-Augmented Generation (RAG) pipeline ingests, stores, retrieves, and passes into the language model's context. A `Document` can represent an entire parsed document or a smaller segment (chunk) produced after splitting a document. It combines text content with an identifier and metadata; when returned from a search, the result may also carry a retrieval score.

These four aspects serve different purposes:

- **Content (`text`)** indicates what information the knowledge segment actually contains.
- **ID (`id`)** identifies a specific record so it can be referenced, updated, or deleted.
- **Metadata** describes the origin and attributes of the content, supporting filtering, authorization, and source citation.
- **Retrieval score (`score`)** indicates how relevant a result is to a query according to the search system's scoring method.

Understanding these fields properly helps you design a consistent data model from document ingestion through answer generation. If IDs are unstable, the system struggles to manage chunk lifecycles. If metadata is insufficient, answers are difficult to cite or filter by permissions. If the score is interpreted as a probability of correctness, the application may make poor decisions about evidence quality.

## Where Does Document Fit in the RAG Architecture?

In the `SPRING_AI_RAG` module, the goal is to build RAG applications with Spring AI by combining document ingestion and chunking, embedding, vector stores, retrieval, and context augmentation for the language model. `Document` connects these stages together: document readers produce content, splitters create appropriate `Document` instances, `VectorStore` stores and returns them, and the orchestration layer selects content to place into the `ChatClient` prompt.

A typical flow:

```mermaid
flowchart TD
    A["Source documents"] --> B["Read and normalize"]
    B --> C["Split into chunks"]
    C --> D["Create Document: text + id + metadata"]
    D --> E["EmbeddingModel"]
    E --> F["VectorStore stores content, vectors, metadata"]
    Q["User question"] --> G["Query VectorStore"]
    F --> G
    G --> H["Result Document + score if present"]
    H --> I["Select and assemble context, preserve source links"]
    I --> J["ChatClient"]
    J --> K["ChatModel generates answer"]
```

The diagram illustrates logical responsibilities. In some implementations, `VectorStore` calls `EmbeddingModel` during addition or search; in others, the application may manage embeddings separately. The important point is that the `Document` object must preserve the link between content, identifier, and origin across every step.

## Structure and How to Create a Document

`Document` belongs to the `org.springframework.ai.document` package. Common Spring AI APIs allow creating an object from content alone, from content with metadata, or from an ID, content, and metadata. Exact constructors may vary across Spring AI versions; the examples below illustrate commonly used constructor APIs.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

Document document = new Document(
        "policy-2025-v3-chunk-0007",
        "All administrator accounts must enable multi-factor authentication.",
        Map.of(
                "sourceId", "security-policy-001",
                "sourceName", "security-policy.pdf",
                "page", 12,
                "section", "3.2",
                "version", "2025-10",
                "tenantId", "tenant-a"
        )
);

vectorStore.add(List.of(document));
```

In the example, `text` holds a policy excerpt; `id` identifies the chunk; and metadata describes the document, location, version, and tenant scope. When calling `vectorStore.add`, the configured vector store implementation stores the content along with its vector representation and metadata according to its mechanism.

You can create a `Document` not only from plain text, but also from the output of PDF, HTML, Word, or other data source readers. Regardless of the source, before adding it to the store you should normalize the content, define chunk boundaries, and attach meaningful metadata. Do not leave source information only in the filename or in loader logs; it must travel with the chunk so downstream steps can trace it.

## Content: The Evidence Available to the Model

The content field is typically accessed via `getText()`. This is the text representing the document or chunk. For RAG, the content needs enough information to be understood when placed in context, yet remain focused enough for accurate retrieval.

For example, a chunk containing only the sentence “Applies in this case” will be hard to interpret if the sentence explaining who it applies to is in the preceding chunk. When splitting documents, consider keeping headings, section titles, definitions, or conditional clauses together with the content they qualify. For tables, preserve the relationship between column headers and values; for regulations, keep negations, exceptions, units, effective dates, and scope of applicability intact.

The content of a `Document` usually participates in embedding generation and may later be included in the prompt. Metadata does not automatically replace content: if critical information is stored only in metadata and the context-building layer does not include it in the prompt, the model may not know that information. Conversely, do not stuff every administrative attribute into `text`; use metadata for descriptive and filtering data.

Content management principles:

- Keep normalized text without altering the original meaning or figures.
- Do not merge passages from different topics or versions just to make longer chunks.
- Retain headings and positional context needed for the chunk to be understood independently.
- Avoid putting secrets, unnecessary personal data, or unauthorized data into embedded content.
- Keep traceability back to the source document so you can inspect it when parse errors or wrong answers occur.

## ID: Identifier for Documents and Individual Chunks

`id` identifies a `Document` object within the storage scope. It supports referencing a specific chunk, detecting duplicate records, and updating or deleting data when the source document changes. A single source document can produce many chunks; therefore, the source document ID and individual chunk IDs must be kept distinct.

For example, a document `security-policy-001` with three chunks might use IDs such as:

| Object type | Example ID | Meaning |
|---|---|---|
| Source document | `security-policy-001` | File or document record identifier |
| First chunk | `security-policy-001-v3-0001` | First segment of version 3 |
| Second chunk | `security-policy-001-v3-0002` | Second segment of version 3 |
| Third chunk | `security-policy-001-v3-0003` | Third segment of version 3 |

In systems that require re-ingestion, consider generating deterministic chunk IDs from the source ID, content version, and chunk index or another deterministic identifier. This helps locate the exact record during synchronization. Stable IDs should be designed alongside a strategy for handling changes to content or chunking algorithms; otherwise, a new chunk might unintentionally reuse an old content's ID.

Do not use the same source ID for every chunk. Nor should you assume all `VectorStore` implementations behave identically when adding a record with an existing ID: some implementations replace it, some raise an error, and others follow their own rules. When updating documents, verify the contract of the vector store in use and follow an appropriate delete/add or upsert workflow so stale chunks are not left behind unintentionally.

An ID is also not proof of access rights. Knowing a chunk's ID does not mean the user is allowed to read that chunk's content. Every fetch by ID must still enforce authorization at the application layer or through the data store's access control mechanism.

## Metadata: Origin, Description, and Filter Conditions

Metadata is the set of attributes attached to a `Document`, typically represented as `Map<String, Object>` and accessed via `getMetadata()`. It provides information that chunk text may not contain or should not repeat, such as source, page, section, version, effective period, and data scope.

A useful metadata set for technical documentation or policies might include:

| Field | Example | Purpose |
|---|---|---|
| `sourceId` | `security-policy-001` | Link back to the source document |
| `sourceName` | `security-policy.pdf` | Display name for citations |
| `page` | `12` | Page location in the document |
| `section` | `3.2` | Structural location in the document |
| `version` | `2025-10` | Distinguish between versions |
| `effectiveFrom` | `2025-10-01` | Effective start date |
| `tenantId` | `tenant-a` | Restrict data scope |
| `classification` | `internal` | Sensitivity classification |

Only store metadata with a clear purpose. Field names should be stable, data types consistent, and values verifiable. Some vector stores restrict supported data types, field names, or filtering capabilities; therefore, prefer simple values such as strings, numbers, and booleans, and check implementation support before using nested structures.

### Metadata Supports Retrieval Filtering

Suppose a store holds documents for multiple tenants. A query from tenant `tenant-a` must only search chunks that the user is authorized to access. With a vector store that supports metadata filter expressions, the application can send the tenant condition alongside the query:

```java
SearchRequest request = SearchRequest.builder()
        .query("Which authentication measures must administrator accounts apply?")
        .topK(5)
        .filterExpression("tenantId == 'tenant-a'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

The expression above is an illustrative example; supported filter syntax and operators depend on the vector store. The tenant value must come from an authenticated server-side identity, never directly from unverified user-supplied input. For systems with fine-grained ACLs, the retrieval condition must reflect permissions at the document or document-group level.

Metadata filters help narrow the candidate set, but metadata by itself is not a complete authorization mechanism. If metadata is assigned incorrectly or a filter is bypassed, data can leak across tenants. You must enforce authorization at the application layer and test cross-tenant access scenarios. Never pass unauthorized chunks into the prompt hoping `ChatModel` will refuse to disclose them.

### Metadata Supports Source Citation

When answering, the system often needs to indicate which document, page, or section supports a claim. `sourceId`, `sourceName`, `page`, and `section` form the foundation for building citations. Each chunk must retain source metadata from ingestion through selection into the context.

Example of extracting source information for each result:

```java
for (Document result : results) {
    Map<String, Object> metadata = result.getMetadata();
    String sourceName = String.valueOf(metadata.get("sourceName"));
    Object page = metadata.get("page");

    // Use ID and metadata to build a citation bound to this chunk.
    log.info("documentId={}, source={}, page={}",
            result.getId(), sourceName, page);
}
```

In a production application, return citations as structured fields containing at least the chunk ID, source ID, source name, and location. Do not ask the model to fabricate filenames or page numbers from plain text. The application layer can associate each claim with the list of chunks actually sent in the context, then verify sources before displaying them.

## Retrieval Score: Relevance for a Given Query

When `VectorStore` returns search results, each `Document` may carry a retrieval score, typically accessed through the score API of the Spring AI version in use. This score reflects the relevance between the question and the document according to the vector store's metric or normalization method.

A score is meaningful only within the context of a specific query. The same `Document` can receive different scores when the question changes. The score may also be absent if the implementation does not provide it or does not map it onto the result object.

Example of inspecting ID, score, and source:

```java
List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
);

for (Document result : results) {
    Double score = result.getScore();
    log.info("id={}, score={}, source={}",
            result.getId(),
            score,
            result.getMetadata().get("sourceName"));
}
```

Check the API and behavior of the specific vector store in the version you are using. Meaning, scale, normalization, and comparison direction can vary by implementation; do not assume every system uses the same scale or that higher scores always mean the same thing.

### Score Is Not a Probability of Correctness

A result with a high score only indicates that it is a stronger match under the active search criteria. It does not prove that the content is true, still in effect, or sufficient to answer the question. An outdated document may be semantically very close to the query yet no longer apply. A lower-scoring chunk may still contain a critical legal condition or exception.

Do not:

- Interpret `0.85` as an 85% probability that the answer is correct.
- Compare scores across two vector stores, two metrics, or two embedding models without calibration.
- Apply a single fixed threshold across all question types and datasets.
- Discard a document solely based on score without evaluating recall and impact on evidence.
- Expect the model to infer scores or access rights from text content.

Evaluate scores using a labeled query set. Measure whether relevant documents appear in the top K, their ranks, and how scores are distributed. If a filtering threshold is needed, calibrate it on representative data, monitor false negatives, and re-verify after changing the embedding model, index, or dataset.

## Combining All Four Fields in a Practical Workflow

Suppose an application stores a multi-factor authentication policy. Each chunk can be created as follows:

```java
Document chunk = new Document(
        "security-policy-001-v3-0007",
        "All administrator accounts must enable multi-factor authentication before "
                + "being granted access to the production environment.",
        Map.of(
                "sourceId", "security-policy-001",
                "sourceName", "security-policy.pdf",
                "page", 12,
                "section", "3.2",
                "version", "v3",
                "effectiveFrom", "2025-10-01",
                "tenantId", "tenant-a",
                "classification", "internal"
        )
);

vectorStore.add(List.of(chunk));
```

When a user asks a question, the application retrieves matching chunks and inspects each field:

```java
List<Document> matches = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Which accounts must enable MFA before accessing production?")
                .topK(5)
                .filterExpression("tenantId == 'tenant-a'")
                .build()
);

for (Document match : matches) {
    log.info("id={}, score={}, text={}",
            match.getId(), match.getScore(), match.getText());
}
```

In this workflow:

1. `text` contains concrete evidence about the subject and applicability condition.
2. `id` identifies the exact chunk that was retrieved.
3. Metadata indicates the source document, page, section, version, and tenant scope.
4. `score` helps inspect the relative ranking of results for the current query.

After selecting chunks, the RAG layer assembles the necessary content into the `ChatClient` prompt. The application retains the IDs and metadata of the used chunks to generate citations. If the answer claims that all accounts must enable MFA while the chunk only mentions administrator accounts, you can cross-check the prompt, output, and source ID to determine whether the model overgeneralized or the context lost the condition.

## Document Lifecycle When Documents Change

`Document` is not just input data for a single call. It also participates in the lifecycle of the knowledge base. When a source document is updated, the system needs to know which chunks belong to the old version, which chunks need to be added, and which chunks need to be removed.

A synchronization workflow should:

1. Identify the source document and new version.
2. Re-read, normalize, and split chunks according to the current configuration.
3. Generate consistent IDs for the new version's chunks.
4. Generate embeddings and write the new chunks to the vector store.
5. Delete or deactivate old chunks according to the store's update strategy.
6. Verify that retrieval no longer returns outdated content outside the version retention policy.

Do not simply append new chunks and leave old chunks around indefinitely. When two conflicting versions exist, retrieval may return both and cause the model to synthesize an incorrect answer. Version and effective-date metadata help detect conflicts, but the system still needs rules to select the authoritative version.

If the chunking algorithm or embedding model changes, consider re-indexing. Stable IDs tied to source version and chunking configuration help track changes; embedding/index version metadata helps avoid mixing vectors generated in incompatible vector spaces.

## Common Document Modeling Mistakes

| Design mistake | Consequence | Remedy |
|---|---|---|
| Every chunk shares the same ID | Overwrites, collisions, or inability to manage individual chunks | Generate a distinct, stable ID for each chunk |
| IDs change randomly on every ingestion | Hard to detect stale records and hard to synchronize | Design IDs based on source, version, and position or a deterministic identifier |
| Content is cut off from headings/conditions | Chunks lose meaning or the model misinterprets them | Adjust chunking and preserve relevant structure |
| Source metadata is not propagated to chunks | Cannot cite sources or trace origin | Copy and normalize source metadata during chunking |
| Tenant metadata is missing or wrong | Retrieves data from the wrong scope | Attach metadata from a trusted source and verify filters |
| Storing unnecessary sensitive data in metadata | Increases risk of data exposure via logs or filters | Minimize data, restrict permissions, and limit retention |
| Treating score as absolute confidence | Discards valid evidence or accepts wrong results | Calibrate using a labeled evaluation set |
| Keeping only model-generated citation strings | Citations may be wrong or fail to support claims | Bind citations to chunk IDs actually present in the context |

## Document Design Checklist for RAG

Before putting a set of documents into production, verify that:

- Each `Document` has sufficiently clear content and does not drop critical conditions.
- Each chunk has a unique, traceable ID aligned with the update strategy.
- Source, location, version, and permission-scope metadata are preserved end to end.
- Metadata types are compatible with the vector store and filter expressions in use.
- Access permissions are checked before chunks enter the context.
- Scores are interpreted according to the vector store's contract and calibrated with evaluation data.
- Citations are constructed from actual chunk IDs and metadata, not from model-invented text.
- The update process handles old chunks, conflicting versions, and embedding changes.

`Document` is the bridge between source knowledge and model-generated answers. Content provides the evidence, IDs maintain identifiability, metadata preserves context and provenance, and scores help assess retrieval ranking. When all four aspects are managed consistently, a Spring AI RAG application becomes easier to verify, cite accurately, protect data, and improve in retrieval quality.
