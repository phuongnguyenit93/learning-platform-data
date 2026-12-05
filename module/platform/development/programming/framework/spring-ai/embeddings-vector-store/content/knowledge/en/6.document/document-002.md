# Designing Stable Identifiers for Source Documents and Individual Chunks

In a semantic search system, a source document is typically split into many smaller pieces (chunks) before generating embeddings and storing them in a vector store. When a document is re-ingested, updated, or deleted, the application needs to know exactly which records belong to that document. If a new random ID is generated on every processing run, the vector store can accumulate stale copies, return outdated content, and increase storage costs.

Therefore, stable identifiers must be designed for both the source document and each individual chunk. Stable identifiers allow recognizing the same entity across multiple synchronization runs, supporting controlled updates, scoped deletions, duplicate prevention, and source traceability for search results.

In Spring AI, **Document** carries an ID, content, and metadata. **VectorStore** uses Documents to add, search, and delete data. Applications should proactively generate technically meaningful IDs using consistent rules before calling the vector store, rather than relying on auto-generated IDs on every data load.

## 1. Why Are Stable Identifiers Needed?

Suppose a system ingests a guide document with source code DOC-42 and splits it into 20 chunks. The first ingestion creates 20 vectors. One day later, the sync job runs again on its scheduled interval. If each chunk receives a new UUID, the vector store may end up holding 40 records for the exact same version of content. Search results may return both new and old segments, while the system pays extra for storage and embedding costs.

If IDs are deterministically derived from the document identity and chunk key, subsequent runs can recognize existing chunks. The application can compare content, update what changed, and delete chunks that no longer belong to the current document.

Stable identifiers support the following goals:

- **Duplicate prevention:** the same document and the same chunk are recognized across multiple pipeline runs.
- **Targeted updates:** the application knows which chunk changed so it only regenerates embeddings or updates metadata for that chunk.
- **Scoped deletion:** when a document is deleted or revoked, the application can locate all associated chunks.
- **Traceability:** retrieval results can be traced back to the original document, version, and content location.
- **Operational monitoring:** processing status, errors, retry counts, and sync timestamps can be tracked by ID.
- **Data isolation:** namespacing IDs by tenant and source prevents collisions across systems or customers.

An ID is a record lookup key. It is not document content, does not represent relevance, and does not replace metadata or authorization mechanisms.

## 2. Distinguishing Source Document IDs and Chunk IDs

A source document might be a PDF file, web page, CMS record, wiki article, or business system entity. That document has an identifier at the source level. After splitting the content, each chunk needs its own identifier so the vector store can manage each segment independently.

~~~mermaid
flowchart TD
    A["Data Source"] --> B["Source Document ID"]
    B --> C["Extraction and Chunking"]
    C --> D["Chunk 0"]
    C --> E["Chunk 1"]
    C --> F["Chunk 2"]
    B --> G["Document Manifest"]
    D --> H["Chunk ID 0"]
    E --> I["Chunk ID 1"]
    F --> J["Chunk ID 2"]
    H --> K[("VectorStore")]
    I --> K
    J --> K
~~~

### 2.1. Source Document Identifier

The source document ID identifies an object in the source system. Prefer stable keys provided by the source system, such as:

- Article ID in a CMS.
- Document ID in a records management system.
- Record key in a business database.
- Object ID issued by a file storage service.
- Stable resource ID from an external API.

Do not use titles or file names as the primary ID. Titles can change, files can be renamed, and two different documents can share the same name. URLs also require caution because paths may change when the source system reorganizes content.

If the source has no stable key, the application can generate a UUID when first ingesting the document and persist that UUID in an ingestion management database. Subsequent syncs must look up and reuse the stored ID rather than generating a new UUID for the same document.

### 2.2. Individual Chunk Identifier

A chunk ID identifies a specific content segment belonging to the source document. This ID must be unique within the vector store or namespace being used.

A chunk key can be constructed from:

- Source document ID.
- Positional or structural key of the segment within the document.
- Chunking algorithm version.
- Namespace such as tenant and source system.

For example, document DOC-42 has chunks tied to content sections:

| Source Document | Chunk Key | Meaning |
|---|---|---|
| DOC-42 | section-1-paragraph-1 | First paragraph in section 1 |
| DOC-42 | section-1-paragraph-2 | Second paragraph in section 1 |
| DOC-42 | section-2-paragraph-1 | First paragraph in section 2 |

The positional key must be determined by a stable rule. Using only a chunk sequence number means inserting a paragraph at the beginning of a document can shift the IDs of every subsequent chunk. For structured documents, keys based on source element IDs, heading paths, or stable anchors tend to fluctuate much less.

## 3. Choosing a Chunk ID Generation Strategy

No single strategy fits all document types. Choose based on the capabilities of the data source and how the application updates content.

| Strategy | How It Is Generated | Advantages | Limitations |
|---|---|---|---|
| Position-based ID | Document ID + chunk sequence number | Simple, easy to implement | Inserting or deleting paragraphs can shift IDs of many chunks |
| Structure-based ID | Document ID + section/paragraph anchor | More resilient when content elsewhere changes | Requires a structured source or anchor generation rules |
| Content-hash ID | Hash of the chunk text | Identical content yields the same hash | Changing content produces a new ID; identical segments need extra context |
| Hybrid ID | Document ID + structural key; store content hash separately | Preserves logical identity and detects changes | Requires managing structural keys and a manifest |

### 3.1. Position-Based ID

A straightforward approach is to construct the ID from the source document and chunk index:

**chunkId = documentId + chunkIndex**

This works well when the chunking algorithm always produces identical boundaries and ordering. However, if content at the start of the document changes, later chunks may shift positions. The application will think many chunks changed even though their content remained the same.

If using this strategy, attach the chunker version and compare content hashes before updating vectors. Do not rely on sequence numbers alone to conclude that content changed.

### 3.2. Structure-Based ID

For HTML, Markdown, documents with headings, or source systems with per-block IDs, keys can be derived from the structural path:

**chunkKey = sectionAnchor + paragraphAnchor**

For example, a paragraph in the “Connection Configuration” section can keep a key tied to the CMS block ID. When content in another section changes, this paragraph's ID remains intact.

Anchors must be stable and unique within the document. Do not rely solely on display headings if headings can repeat or are frequently edited. Combining the source block ID with the structural path improves traceability.

### 3.3. Content-Hash ID

Content hashing identifies identical text after normalization. For example, SHA-256 produces a fixed-length fingerprint from the input content.

This strategy is useful for detecting duplicate content or determining whether a chunk changed. However, changing even a single character alters the hash completely. When that happens, hash-based IDs no longer preserve the logical identity of a segment across edits.

In addition, two identical paragraphs can appear in two different places within the same document. Hashing only the text gives them the same ID. If both occurrences must be managed separately, include the document ID and positional/structural key in the hash input.

### 3.4. Recommendation: Use a Hybrid ID

For many document pipelines, a practical approach is to build a stable ID from the source document and chunk key while storing the content hash separately to detect changes.

- **Chunk ID:** identifies the logical identity of the segment.
- **Content hash:** identifies the current content version.
- **Source version:** indicates the source document version.
- **Chunker version:** indicates the rules used to create chunk boundaries.
- **Embedding profile:** indicates the model and vector generation configuration.

Separating these concepts lets the application tell whether a chunk is still the same logical entity with modified content, or whether chunking rules changed even though the source document did not.

## 4. Rules for Designing Stable IDs

A well-designed ID should satisfy several properties:

1. **Unique within a namespace:** no collisions across different tenants, data sources, and documents.
2. **Reproducible:** the same logical key and ID generation rules must produce the same result.
3. **Independent of mutable fields:** display titles, display paths, or update dates should not alter the logical ID if the document identity has not changed.
4. **Free of secrets:** avoid putting emails, phone numbers, access tokens, or personal data into IDs.
5. **Normalized:** input components must follow consistent encoding and normalization rules.
6. **Versioned strategy:** changing ID generation rules requires a data migration plan.

### 4.1. Namespacing to Prevent Collisions

A source ID like 12345 can appear across multiple systems. A document with ID 12345 in CMS A is not necessarily the document with ID 12345 in CMS B. Therefore, the logical key should include tenant and source:

**sourceKey = tenantId + sourceSystem + externalDocumentId**

The chunk ID extends this key with the chunker version and chunk key:

**chunkKey = tenantId + sourceSystem + externalDocumentId + chunkerVersion + chunkAnchor**

Fields must be joined unambiguously. If concatenating strings with a delimiter, escape the delimiter inside values or use boundary-safe serialization such as length-prefixing.

### 4.2. Hashing for Short, Stable IDs

SHA-256 can be applied over a canonical representation of the key components. Hashing gives the ID a fixed length and avoids exposing raw source values directly in the ID string.

Hashing is not encryption or anonymization. Inputs with low entropy can still be guessed by brute-forcing hashes. Do not put sensitive information into keys; if links must be protected, use system-managed opaque IDs or an appropriate keyed hash mechanism.

### 4.3. Do Not Include Every Version in the ID

Not every metadata field belongs in the ID. Putting update timestamps or content hashes into the ID produces a new ID on every edit. That can be useful for immutable versioned archives, but complicates updating a logical chunk in a vector store.

Typically:

- Include tenant, source system, external document ID, chunker version, and chunk anchor in the ID.
- Store source version, content hash, embedding model, and processing timestamp in metadata.
- When multiple embedding generations must coexist, separate them by collection/index generation or corresponding namespace.

Chunker version can belong in the ID because changing the chunking algorithm can change the meaning of a chunk key. Embedding model version is usually tracked separately; whether to include it in the ID depends on your multi-generation vector storage strategy and the backend's record replacement capabilities.

## 5. Generating Stable Identifiers in Java

The following example generates hashed IDs from normalized components. The digest update helper uses length-prefixing so field boundaries cannot collide during concatenation.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class StableIds {

    private StableIds() {
    }

    public static String sourceId(
            String tenantId,
            String sourceSystem,
            String externalDocumentId
    ) throws NoSuchAlgorithmException {
        return hashId(
                "source",
                tenantId,
                sourceSystem,
                externalDocumentId
        );
    }

    public static String chunkId(
            String tenantId,
            String sourceSystem,
            String externalDocumentId,
            String chunkerVersion,
            String chunkKey
    ) throws NoSuchAlgorithmException {
        return hashId(
                "chunk",
                tenantId,
                sourceSystem,
                externalDocumentId,
                chunkerVersion,
                chunkKey
        );
    }

    private static String hashId(String prefix, String... fields)
            throws NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        update(digest, prefix);
        for (String field : fields) {
            update(digest, field);
        }
        return prefix + "_" + HexFormat.of().formatHex(digest.digest());
    }

    private static void update(MessageDigest digest, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(Integer.BYTES)
                .putInt(bytes.length)
                .array());
        digest.update(bytes);
    }
}
~~~

Before calling these methods, the application must validate that inputs are non-null, non-empty, and normalized according to the source's rules. For Unicode values, standardize on NFC if they are used as part of a logical key. Do not arbitrarily lowercase strings if the source system is case-sensitive.

The methods above produce the same ID when all input fields match under the same encoding. If the source ID or chunk key changes, the ID changes too. Thus, identifier quality depends on choosing the right logical key, not just the hash algorithm.

## 6. Attaching IDs and Metadata to Spring AI Documents

**Document** in Spring AI represents a unit of content with an ID, text, and metadata. For chunks, provide an explicit ID when creating the Document so record lifecycles can be managed in the vector store.

The following example assumes the pipeline already has the source ID, chunk key, content, and version details:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void addChunks(
            String tenantId,
            String sourceId,
            String sourceVersion,
            String chunkerVersion,
            List<ChunkInput> chunks
    ) {
        List<Document> documents = chunks.stream()
                .map(chunk -> {
                    String id = chunk.stableId();
                    Map<String, Object> metadata = Map.of(
                            "tenantId", tenantId,
                            "sourceId", sourceId,
                            "sourceVersion", sourceVersion,
                            "chunkKey", chunk.chunkKey(),
                            "chunkerVersion", chunkerVersion,
                            "contentHash", chunk.contentHash()
                    );
                    return new Document(id, chunk.text(), metadata);
                })
                .toList();

        if (!documents.isEmpty()) {
            vectorStore.add(documents);
        }
    }
}

record ChunkInput(
        String stableId,
        String chunkKey,
        String text,
        String contentHash
) {
}
~~~

In this example:

- The Document ID is the stable identifier of the chunk.
- **sourceId** links the chunk to the source document.
- **sourceVersion** records the processed source version.
- **chunkKey** and **chunkerVersion** identify how the segment was defined.
- **contentHash** helps detect content changes.
- **tenantId** supports tenant-scoped data filtering.

Metadata names and data types must align with the vector store adapter. If using metadata filters, verify backend support for data types and filter expression syntax. Tenant filters must be constructed from server-side authentication context rather than accepting arbitrary values from users.

## 7. Document Synchronization: Adding, Updating, and Deleting Chunks

Stable identifiers only pay off when the pipeline tracks the current set of IDs for each document. One approach is to store an ingestion manifest in the business database.

The manifest can store:

| Field | Meaning |
|---|---|
| sourceId | Source document ID |
| sourceVersion | Source version or ETag |
| chunkerVersion | Chunking algorithm version |
| chunkId | ID of each generated chunk |
| contentHash | Hash of the chunk content |
| embeddingProfile | Model and embedding generation configuration |
| status | Processing status |
| processedAt | Timestamp of successful processing |

### 7.1. Creating a New Document

When a document appears for the first time, the pipeline generates the source ID, splits content into chunks, builds chunk IDs, generates embeddings, and saves the Documents. After writing succeeds, the application updates the manifest so it knows which chunks currently belong to the document.

Persist the manifest after confirming the vector write succeeded, or use a recoverable synchronization workflow in case one of the two systems fails. Updating the manifest before the vector store write succeeds can trick the system into believing chunks exist even though the data was never actually stored.

### 7.2. Re-ingesting an Unchanged Document

When the source is rescanned, the application regenerates the list of chunk IDs and content hashes and compares them against the manifest:

- Unchanged ID and hash: the chunk does not need re-embedding.
- Same ID with changed hash: the same logical chunk changed content; update its vector and metadata.
- New ID: a new chunk was added.
- Old ID missing from the new list: the chunk was removed and must be deleted from the vector store.

If the source provides a reliable version or ETag, the application can skip fetching and processing content when the version has not changed. This reduces extraction, chunking, and embedding costs.

### 7.3. Updating Existing Chunks

When the ID stays the same but content changes, the application must update the corresponding record. Never assume **VectorStore.add(...)** always has identical upsert semantics across every adapter. Some backends overwrite by ID, whereas others may throw duplicate errors or behave differently.

Check the adapter in use:

- If a supported upsert operation exists, use it to replace content, metadata, and vector.
- If only add and delete are available, delete the old ID and add the new Document under that ID, accounting for the window when the record is absent and potential failures between the two calls.
- For high-availability requirements, consider writing to a new generation/index and switching an alias or query route once complete, if supported by the backend.

When changing embedding models, address vector space compatibility. If the new model is incompatible with old vectors, do not partially overwrite records in an index actively serving queries if doing so mixes two vector spaces. Build a new index, regenerate embeddings for the full scope, and then switch queries to the new index.

### 7.4. Deleting Chunks That No Longer Exist

After generating the new chunk list, compare it against the old manifest. Old IDs that no longer appear must be deleted from both the vector store and the manifest. Only adding new chunks without deleting obsolete ones causes search results to keep returning content already removed from the source.

Spring AI provides ID-based deletion on the **VectorStore** abstraction. A common call is:

~~~java
vectorStore.delete(List.of(chunkId));
~~~

ID-based deletion capabilities and limits must be verified for the specific adapter. For documents with many chunks, delete in batches sized to the backend's limits.

### 7.5. Deleting an Entire Source Document

When a document is deleted or revoked, query the manifest by source ID to obtain all chunk IDs, then delete the corresponding vectors. Deletion must cover any retained versions or generations if policy requires complete data removal.

Do not reconstruct chunk IDs by re-running the algorithm at deletion time. A manifest storing the list of written IDs is a far more reliable source of truth, especially if the chunking algorithm has been upgraded.

## 8. Consistency and Pipeline Re-runnability

The vector store and manifest database are usually two separate storage systems. A write may succeed in the vector store while failing to update the manifest, or vice versa. Therefore, ingestion needs state tracking and recoverability.

A practical workflow can use these states:

**DISCOVERED → PROCESSING → VECTOR_WRITTEN → MANIFEST_COMMITTED**

If a job fails midway, a worker can read the state to resume or retry. Stable IDs allow retries to identify the target records. However, idempotency still depends on the adapter's write semantics and how the application orchestrates updates/deletes.

Useful principles:

- Store processing state and source version.
- Use bounded retries with backoff for transient errors.
- Record the list of expected IDs and written IDs for recovery.
- Mark completion only after both the vector store and manifest reach a consistent state in the workflow.
- Use an outbox or event queue when cross-system updates must be guaranteed.
- Run periodic reconciliation jobs to detect orphaned chunks or missing manifest entries.

For large documents, process in batches and checkpoint progress. If one batch fails, the application can resume from the incomplete portion without creating duplicates.

## 9. Testing Identifiers and Chunk Lifecycle

Stable identifiers should be tested with concrete scenarios:

| Scenario | Expected Result |
|---|---|
| Re-ingest same document, same version | Produces identical source ID and chunk IDs |
| Run pipeline twice | Produces no duplicate records |
| Edit content inside one chunk | Logical ID is preserved per chosen strategy; content hash changes |
| Add a new chunk | Only the new ID is added |
| Delete a paragraph from source | Deletes the exact obsolete chunk ID no longer referenced |
| Change tenant or source system | IDs belong to a different namespace |
| Change chunker version | Can recognize the new chunk generation and clean up the old generation |
| Change embedding model | Regenerates vectors and maintains index/model compatibility |
| Delete source document | All chunks belonging to the document are deleted per the manifest |
| Retry after mid-run failure | Workflow resumes without creating duplicate data |

Beyond testing ID generation logic, verify the adapter's actual behavior when adding the same ID twice, deleting nonexistent IDs, updating metadata, and batch deleting. These differences directly impact idempotency.

## 10. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Vectors multiply on every import | Generating new UUIDs on every run | Generate deterministic IDs from source key and chunk key |
| Editing one paragraph changes many chunk IDs | IDs rely only on position or sequence | Use structural anchors and store content hash separately |
| Two different chunks share the same ID | Hashing based solely on content | Include document ID and positional/structural key |
| Unable to delete old data | No chunk ID manifest stored or manifest drifted | Maintain a written ID list and reconciliation |
| Adding the same ID causes duplicate key errors | Adapter does not support upsert as assumed | Check adapter semantics and use an appropriate update flow |
| Search returns deleted content | Pipeline only adds new data without removing old chunks | Diff old/new ID sets and delete obsolete IDs |
| ID changes after title edit | Using title as primary key | Use the source's stable external ID |
| Information leakage in IDs | Putting email, name, or sensitive code in IDs | Use opaque IDs and do not treat hashing as encryption |
| New vectors incompatible with old vectors | Mixing models or dimensions in the same index | Manage embedding profiles and index generations |

## 11. Implementation Principles

When designing identifiers for documents and chunks in a Spring AI application, you should:

- Derive document IDs from a stable source-system key or persist a once-issued UUID.
- Namespace IDs by tenant and source system.
- Derive chunk IDs from document ID, a stable structural key, and chunker version.
- Store the content hash separately to detect content changes.
- Store source version, chunker version, and embedding profile in the manifest or metadata.
- Provide explicit IDs on Documents before adding them to VectorStore.
- Never assume add means upsert; verify the specific adapter's behavior.
- Maintain a manifest for updates, deletions, and ingestion recovery.
- Test re-runs, content edits, source deletions, and model changes.
- Never put secrets or personal data inside IDs.

## 12. Conclusion

Stable identifiers are the foundation for managing data lifecycles in embedding and vector store systems. Source documents need an ID rooted in a stable source identity; each chunk needs its own ID based on the source document and a controlled structural or positional key.

A hybrid ID strategy is often effective: keep chunk IDs aligned with logical identity, store content hashes to detect changes, and track source version, chunker version, and embedding profile. In Spring AI, applications attach IDs and metadata to **Document**, then use **VectorStore** to add, search, and delete by ID.

Combining stable identifiers with a manifest, re-runnable synchronization, and clear delete/update workflows prevents duplicate records, limits stale content, and keeps embedding costs under control.
