# Recording Versions of Sources, Chunkers, and Embedding Models

A vector in a vector store can only be interpreted accurately when you know **which content version**, **which chunking rules**, and **which embedding model/configuration** produced it. If an application only stores text, vectors, and a few business metadata fields, after a few source edits or model upgrades it becomes difficult to explain why retrieval results changed, which chunks need regeneration, and whether rolling back to older data is possible.

In Spring AI, `Document` carries content with metadata and `VectorStore` stores documents with embeddings for search. Spring AI does not automatically manage the full lifecycle of source, chunker, and embedding profile versions for your application. The ingestion pipeline must record these versions systematically to support reproducibility, auditing, upgrades, and vector retirement.

## 1. Three Version Types to Manage

Three components evolve independently and must be identified separately:

| Component | Represents | Example Changes | Consequence |
|---|---|---|---|
| Source version | Version of the source content | User edits a document, upstream system publishes a new revision | Modified document needs reprocessing |
| Chunker version | Rules for turning content into chunks | Changing splitter, size, overlap, tokenizer, or normalization | Chunk boundaries and contents may change |
| Embedding profile | Vector space and how embeddings are generated | Changing provider/model, model revision, dimensions, task type, or instruction | Compatible vectors must be regenerated |

A new source version does not necessarily imply a chunker or embedding model change. Conversely, changing the chunker or embedding profile can require reprocessing many sources even when raw content has not changed.

For example:

- Document `policy-001` is updated from revision 4 to revision 5: increment the source version.
- The application changes chunk size from 800 to 1,000 tokens: increment the chunker profile version.
- The application switches from embedding model A to model B: create a new embedding profile.
- The model stays the same, but the prefix/instruction used when embedding documents changes: the embedding profile also changes because vectors are produced under a different configuration.

Do not use a single shared `version` field for all three types. A single value does not tell you which component changed or which steps need to be re-run.

## 2. The Version Manifest Model

Each ingestion run should create a manifest describing the inputs and configuration used. You can store the manifest in a relational database or a separate metadata store; the vector store only needs the reference fields required for traceability and filtering.

A manifest for an ingestion run can include:

| Group | Suggested Field | Meaning |
|---|---|---|
| Run | `ingestionRunId` | Unique ID of the run |
| Source | `sourceId` | Stable ID of the source |
| Source | `sourceVersion` | Upstream revision or internal version |
| Source | `sourceHash` | SHA-256 of normalized content |
| Source | `sourceModifiedAt` | Timestamp when the source was modified, if available |
| Chunker | `chunkerProfileId` | Chunking profile name |
| Chunker | `chunkerFingerprint` | Hash of the full chunker configuration |
| Chunker | `chunkCount` | Number of chunks produced |
| Embedding | `embeddingProfileId` | Embedding profile name |
| Embedding | `embeddingSpaceId` | Vector space identifier |
| Embedding | `embeddingDimensions` | Vector dimensions |
| Embedding | `provider` / `model` | Exact provider and model |
| Schema | `metadataSchemaVersion` | Vector record metadata schema version |
| Run | `status` | Processing status |
| Run | `startedAt` / `completedAt` | Start and completion timestamps |

Example manifest JSON:

~~~json
{
  "ingestionRunId": "run-2026-11-28-00042",
  "sourceId": "policy-001",
  "sourceVersion": "revision-5",
  "sourceHash": "sha256:8c5d...e19a",
  "chunkerProfileId": "vi-policy-v3",
  "chunkerFingerprint": "sha256:1a72...d9b0",
  "chunkCount": 18,
  "embeddingProfileId": "openai-embedding-prod-v2",
  "embeddingSpaceId": "sha256:54c1...f0a3",
  "embeddingDimensions": 1536,
  "provider": "openai",
  "model": "text-embedding-3-small",
  "metadataSchemaVersion": 2,
  "status": "READY"
}
~~~

Hash values in this example illustrate formatting only. The manifest should be persisted durably alongside ingestion state, not merely written to ephemeral logs.

## 3. Managing Source Versions with Revisions and Content Hashes

`sourceId` identifies a source throughout its lifecycle, whereas `sourceVersion` identifies a specific content release. If the source system provides a stable revision, ETag, or version ID, store that value. If the source provides no version, you can use the content hash as a technical version.

Do not use `lastModified` alone as a version identifier. Timestamps can be updated even when content did not change, or fail to update properly when content did change. A content hash confirms the actual content.

A standard normalization flow:

1. Read source bytes or content.
2. Decode using an explicit charset.
3. Normalize content according to versioned rules, such as normalizing line endings.
4. Compute SHA-256 over the normalized content.
5. Store both the upstream revision and hash for reconciliation.

Example hashing a normalized string:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ContentHash {

    private ContentHash() {
    }

    public static String sha256(String normalizedContent) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(
                normalizedContent.getBytes(StandardCharsets.UTF_8)
            );
            return HexFormat.of().formatHex(hash);
        }
        catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }
}
~~~

If you need to hash raw bytes, compute `rawSourceHash` separately. Post-normalization `sourceHash` detects whether content changed in a way that affects pipeline processing. Do not discard raw byte information if auditing or exact source comparison is required.

Normalization rules must be versioned. For example, changing how headers, Unicode, HTML, or whitespace are stripped can alter the chunker's input text even though the source file did not change.

## 4. Versioning Chunker Profiles

A chunker profile describes how a source is transformed into a set of smaller `Document` objects. Recording only the splitter name or `chunkSize` is insufficient to reproduce results.

A profile should record:

- Name and implementation version of the splitter.
- Size unit: tokens, characters, or bytes.
- `chunkSize` and `chunkOverlap`.
- Tokenizer and tokenizer version when splitting by tokens.
- Preferred boundaries: headings, paragraphs, sentences, lines, or delimiters.
- Rules for handling tables, code blocks, HTML, and multilingual content.
- Normalization and preprocessing rules prior to splitting.
- How titles, headings, or context are prepended to each chunk.

Example:

~~~yaml
chunker:
  profile-id: vi-policy-v3
  implementation: token-text-splitter
  implementation-version: 1
  size-unit: token
  chunk-size: 900
  chunk-overlap: 120
  tokenizer: model-compatible-tokenizer
  tokenizer-version: 2026-01
  preserve-headings: true
  normalize-line-endings: true
  metadata-schema-version: 2
~~~

`implementation-version` here is an application-managed version. If you rely solely on a class name, a library upgrade can change behavior while the manifest still records the same name. Fingerprint the entire effective configuration, including resolved default values.

The chunker fingerprint can be computed from a canonical configuration representation, such as JSON with sorted keys and no volatile fields like timestamps. If the fingerprint changes, the pipeline knows chunking results may differ and must produce a new chunk set.

## 5. Recording Each Chunk for Traceability

Each chunk must maintain its relationship to the source and run that produced it. Commonly used metadata:

| Metadata | Purpose |
|---|---|
| `sourceId` | Origin source of the chunk |
| `sourceVersion` | Version of the source content |
| `sourceHash` | Hash of the source content |
| `chunkerProfileId` | Chunking profile |
| `chunkerFingerprint` | Fingerprint of chunker configuration |
| `chunkIndex` | Position of the chunk in the output set |
| `chunkHash` | Hash of the chunk content |
| `startOffset` / `endOffset` | Position in normalized content if provided by the splitter |
| `ingestionRunId` | Run that produced the chunk |
| `embeddingSpaceId` | Vector space used for embedding |
| `metadataSchemaVersion` | Metadata schema version |

Example creating a `Document` with ID and metadata:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public Document toVectorDocument(
        String documentId,
        String chunkText,
        SourceRevision source,
        ChunkingProfile chunker,
        EmbeddingProfile embedding,
        int chunkIndex,
        String chunkHash,
        String ingestionRunId) {

    Map<String, Object> metadata = new HashMap<>();
    metadata.put("sourceId", source.sourceId());
    metadata.put("sourceVersion", source.sourceVersion());
    metadata.put("sourceHash", source.sourceHash());
    metadata.put("chunkerProfileId", chunker.profileId());
    metadata.put("chunkerFingerprint", chunker.fingerprint());
    metadata.put("chunkIndex", chunkIndex);
    metadata.put("chunkHash", chunkHash);
    metadata.put("ingestionRunId", ingestionRunId);
    metadata.put("embeddingSpaceId", embedding.embeddingSpaceId());
    metadata.put("metadataSchemaVersion", 2);

    return new Document(documentId, chunkText, metadata);
}
~~~

`SourceRevision`, `ChunkingProfile`, and `EmbeddingProfile` are application-defined data types. Metadata on the vector record should contain fields needed for filtering, reconciliation, or auditing; detailed configuration can live in the manifest to avoid repeating a large JSON payload on every chunk.

If the splitter does not provide exact offsets, do not fabricate `startOffset` and `endOffset`. You can store `chunkIndex` and `chunkHash`, or add position tracking at the chunker layer.

## 6. Generating Deterministic Chunk IDs

Stable IDs prevent ingestion retries from creating duplicate records. You can derive an ID from these components:

`sourceId + sourceVersion + chunkerFingerprint + chunkIndex + chunkHash`

Then hash the canonical string to produce an ID length suitable for the backend.

Example:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ChunkIds {

    private ChunkIds() {
    }

    public static String create(
            String sourceId,
            String sourceVersion,
            String chunkerFingerprint,
            int chunkIndex,
            String chunkHash) {

        String canonical = String.join("|",
            sourceId,
            sourceVersion,
            chunkerFingerprint,
            Integer.toString(chunkIndex),
            chunkHash
        );

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(exception);
        }
    }
}
~~~

In a real implementation, components must be encoded unambiguously before joining—for example, using canonical JSON or length-prefix encoding if values can contain the `|` delimiter. You can use UUIDv5 or a namespaced hash to standardize ID generation rules.

Having `sourceVersion` and `chunkerFingerprint` in the ID means that when the source or splitting strategy changes, new chunks receive new IDs. This is the desired behavior for immutable versioning: the old version can coexist during transition and rollback windows.

Do not generate new IDs on every retry. If content, profiles, and chunk ordering are unchanged, re-runs must produce the exact same IDs so writes can be idempotent.

## 7. Versioning Embedding Profiles and Embedding Spaces

An embedding profile must fully record every setting that affects vectors:

- Provider and endpoint/deployment, if applicable.
- Exact model name and revision/version if published by the provider.
- Actual output dimensions.
- Task type: document embedding vs. query embedding.
- Instructions/prefixes added to input.
- Content normalization rules before calling the model.
- Configuration parameters affecting vectors.
- Adapter or API version when it affects requests.

Example:

~~~yaml
embedding:
  profile-id: openai-embedding-prod-v2
  provider: openai
  model: text-embedding-3-small
  model-revision: provider-managed
  dimensions: 1536
  document-task: document
  query-task: query
  document-prefix: ""
  query-prefix: ""
  preprocessing-version: 2
~~~

If the provider uses a model alias that can be updated server-side, record the deployment timestamp and any revision info the provider exposes. Never assume an alias points to the same model weights throughout the entire data lifecycle.

`embeddingSpaceId` should be a fingerprint of the properties affecting the vector space, not just a model name. Matching dimensions do not mean two profiles are compatible. Changing model, revision, dimensions, task type, or instruction can create a new embedding space and require re-embedding.

For asymmetric retrieval models, documents and queries may require different instructions while still belonging to the same profile designed for compatibility. Never take query vectors from a different model merely because the dimensions match.

## 8. Decoupling Profiles from Source Versions

Source version, chunker profile, and embedding profile form an independent tuple. An ingestion run can be identified by:

`sourceVersion + chunkerFingerprint + embeddingSpaceId`

For example:

| Source | Source Version | Chunker | Embedding | Outcome |
|---|---|---|---|---|
| `policy-001` | `rev-5` | `chunk-v2` | `embed-A` | Already processed |
| `policy-001` | `rev-5` | `chunk-v3` | `embed-A` | Needs re-chunking and re-embedding |
| `policy-001` | `rev-5` | `chunk-v2` | `embed-B` | Can keep chunk text, needs re-embedding |
| `policy-001` | `rev-6` | `chunk-v2` | `embed-A` | Needs reading new source, chunking, and embedding |
| `policy-001` | `rev-6` | `chunk-v3` | `embed-B` | Needs running the full pipeline again |

This separation helps select the exact scope of work:

- Only source version changed: re-read source, chunk, and embed under current profiles.
- Only chunker changed: use stored source content to re-chunk and generate embeddings for new chunks.
- Only embedding profile changed: can reuse chunk text if source and chunker versions remain valid, but must regenerate vectors.
- Metadata schema changed: may only need to migrate metadata/indexes if chunk content and embeddings did not change; check backend requirements before deciding.
- Preprocessing affecting model input changed: must regenerate embeddings even if chunk text looks superficially unchanged.

## 9. Versioned and Stateful Ingestion Workflow

Do not overwrite chunks currently serving queries directly from the start. A run can use these states:

| Status | Meaning |
|---|---|
| `PENDING` | Run created, not yet processed |
| `PROCESSING` | Reading source, chunking, or embedding |
| `STAGED` | New vectors written but not yet published |
| `READY` | Counts, metadata, and dimensions verified |
| `ACTIVE` | Version currently being queried |
| `FAILED` | Run failed |
| `RETIRED` | Old version retired from serving |
| `DELETING` | Purging data |

A typical workflow:

~~~mermaid
flowchart TD
    A[Receive source revision] --> B[Compute source hash]
    B --> C[Resolve chunker profile]
    C --> D[Resolve embedding profile]
    D --> E[Compare against active manifest]
    E --> F{Version tuple already processed?}
    F -- Yes --> G[Idempotent skip]
    F -- No --> H[Create ingestion run]
    H --> I[Chunk per profile]
    I --> J[Generate chunk IDs and metadata]
    J --> K[Embed and write to VectorStore]
    K --> L[Validate count, dimension, metadata]
    L --> M{Validation passed?}
    M -- No --> N[Mark FAILED]
    M -- Yes --> O[Mark READY]
    O --> P[Update active version pointer]
    P --> Q[Keep old version during rollback window]
    Q --> R[Retire and clean up per retention]
~~~

Key steps:

1. Resolve source and profiles from versioned configuration.
2. Check whether the version tuple already has a `READY` run to avoid duplicate processing.
3. Write new chunks with deterministic IDs and staging state.
4. Verify chunk count, hashes, dimensions, metadata, and retrievability.
5. Publish the new version by updating the active pointer in the catalog.
6. Retain the old version long enough for rollback.
7. Clean up the old version per retention policy after confirmation.

The vector store and catalog are usually not in the same transaction. Do not assume writing vectors and updating the active pointer is an atomic cross-system operation. Use `STAGED`/`READY` states and a separate publish step so queries never see incomplete data.

## 10. Storing the Active Version in a Source Catalog

You can use a relational table as the source of truth for the active version:

~~~sql
CREATE TABLE source_catalog (
    source_id varchar(200) PRIMARY KEY,
    active_source_version varchar(200) NOT NULL,
    active_chunker_fingerprint varchar(128) NOT NULL,
    active_embedding_space_id varchar(128) NOT NULL,
    active_ingestion_run_id varchar(200) NOT NULL,
    updated_at timestamptz NOT NULL
);

CREATE TABLE ingestion_run (
    ingestion_run_id varchar(200) PRIMARY KEY,
    source_id varchar(200) NOT NULL,
    source_version varchar(200) NOT NULL,
    source_hash varchar(128) NOT NULL,
    chunker_fingerprint varchar(128) NOT NULL,
    embedding_space_id varchar(128) NOT NULL,
    chunk_count integer NOT NULL DEFAULT 0,
    status varchar(30) NOT NULL,
    started_at timestamptz NOT NULL,
    completed_at timestamptz
);
~~~

This schema is an illustrative model. You can add separate profile tables to store full chunker and embedding configurations, along with appropriate foreign keys and unique constraints.

Once a run is `READY`, update the active pointer inside a database transaction. General example:

~~~sql
UPDATE source_catalog
SET active_source_version = :source_version,
    active_chunker_fingerprint = :chunker_fingerprint,
    active_embedding_space_id = :embedding_space_id,
    active_ingestion_run_id = :ingestion_run_id,
    updated_at = now()
WHERE source_id = :source_id;
~~~

When publishing a source for the first time, use `INSERT` or upsert according to your database's mechanism. Updating the catalog is the version publication point. Old vectors remain in the vector store until cleanup, so the retrieval service must use the active pointer to filter out candidates belonging to old versions.

## 11. Generating Embeddings and Storing Documents with Spring AI

Once you have chunk text and an embedding profile, you can call `VectorStore.add(List<Document>)`. The adapter uses the configured `EmbeddingModel` to generate vectors.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class VersionedVectorWriter {

    private final VectorStore vectorStore;

    public VersionedVectorWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void writeChunks(List<Document> versionedChunks) {
        vectorStore.add(versionedChunks);
    }

    public void deleteChunks(List<String> chunkIds) {
        vectorStore.delete(chunkIds);
    }
}
~~~

`VectorStore` only knows about the documents sent to it. It does not automatically verify that `sourceVersion`, `chunkerFingerprint`, and `embeddingSpaceId` match the version published in the catalog. The pipeline must build accurate metadata and check the manifest before calling `add`.

If you call `EmbeddingModel` directly and write vectors via a native API, preserve the exact mapping between chunk IDs, vectors, and metadata. Avoid embedding twice by calling `EmbeddingModel.embed(...)` and then calling `VectorStore.add(...)` if the vector store also embeds automatically.

With multiple concurrent embedding profiles, do not inject a single `VectorStore` bean and swap models dynamically per request without strict control. Use one store/index/table per embedding space, or a registry mapping each profile to its configured store. Every query must select the exact store corresponding to the query embedding profile.

## 12. Querying Only Within Compatible Embedding Spaces

At retrieval time, the query embedding must belong to an embedding space compatible with stored vectors. Dimensions are the technical compatibility condition; model/profile is the semantic condition.

A retrieval service should:

1. Determine the active embedding profile for the target index/store.
2. Generate the query embedding using the exact matching model and query task.
3. Search in the store dedicated to that embedding space.
4. Retrieve candidates and verify source versions against the active pointer.
5. Return valid chunks along with traceability metadata.

If a vector store holds multiple source versions, use metadata filters to narrow by profile or tenant. Checking the active version per source can be done via the source catalog after fetching candidates. When post-filtering, over-fetch beyond `topK` to compensate for excluded stale candidates; if not enough results remain, fetch further via cursor or widen the candidate window.

Never mix raw similarity scores from two different embedding spaces and compare them directly. If parallel retrieval is needed during a migration, query each store independently and use an evaluated merge/reranking strategy such as rank fusion, rather than treating scores from different models as sharing the same scale.

## 13. Re-chunking and Re-embedding When Configuration Changes

Not every change requires re-running the entire pipeline:

| Change | Re-read Source | Re-chunk | Re-embed |
|---|---:|---:|---:|
| Source content changed | Yes | Yes | Yes |
| Chunk size/overlap changed | No if normalized source was saved | Yes | Yes |
| Splitter implementation changed | No if source content is still usable | Yes | Yes |
| Embedding model changed | No if chunk text is still valid | No | Yes |
| Embedding dimensions changed | No if chunk text is still valid | No | Yes |
| Document/query instruction changed | No if chunk text is still valid | No | Yes |
| Metadata schema changed | Not necessarily | Not necessarily | Not necessarily |
| Only display source title edited | Not necessarily | No | No, if title is not appended to embedding content |

This table assumes normalized source and chunk text were persisted or can be re-read. If the pipeline does not store normalized source copies, it may need to re-read the source to regenerate chunks.

If titles, headings, or metadata are concatenated into text before embedding, changing those fields alters model input and requires regenerating vectors. Record exact preprocessing details in the embedding profile to make accurate decisions.

## 14. Rollback and Cleanup of Old Versions

One advantage of versioned ingestion is being able to roll back without immediate re-embedding. If a newly published version degrades retrieval quality or has bad metadata, you can switch the active pointer back to the previous `READY` run, provided the old vectors still exist.

Rollback workflow:

1. Identify the prior run that is still complete and uses a matching embedding profile.
2. Verify vector count, metadata, and sample queries.
3. Update the active pointer in the source catalog.
4. Confirm the retrieval service returns only the activated version.
5. Audit-log the rollback reason and operator.
6. Keep the faulty run in `FAILED` or `RETIRED` status for investigation.

Do not delete old vectors immediately upon publishing a new version. Set a rollback window based on data criticality and defect detection speed.

Once the retention window expires, delete chunk IDs belonging to the old run using the stored ID list or a filter on `ingestionRunId`, `sourceId`, and `sourceVersion`. Verify deletion scope and audit the operation. When personal data or retention-mandated deletion applies, account for snapshots, backups, caches, and copies in source systems as well.

## 15. Idempotency, Retries, and Concurrency

An ingestion job can be re-executed due to timeouts, worker restarts, or duplicate message delivery. To prevent duplicate records:

- Use a deterministic `ingestionRunId` for a logical processing attempt or an idempotency key based on the version tuple.
- Derive deterministic chunk IDs from source version, chunker fingerprint, index, and content hash.
- Persist per-run state and checkpoints for large batches.
- Switch the active pointer only after all batches are written and validation succeeds.
- Retry by batch/chunk ID; never generate new random IDs on each attempt.
- Use locks or optimistic versioning on the source catalog to prevent two runs from overwriting each other on publish.

If two jobs process the same source concurrently, both may write vectors, yet only one run may publish. Use `expectedVersion` or compare-and-set when updating the active pointer so an older job cannot overwrite a newer result.

Do not rely on sequentially updating an `active=true` flag across thousands of vectors as the sole publishing mechanism if the backend does not guarantee a transaction over the entire chunk set. A catalog pointer publishes a version via a small, controllable update.

## 16. Observing and Auditing the Data Lifecycle

Track metrics at the source, run, and profile levels:

| Metric | Meaning |
|---|---|
| `sourceVersion` | Source revision being processed |
| `sourceHash` | Detecting duplicate or changed content |
| `chunkerFingerprint` | Identifying chunking configuration |
| `embeddingSpaceId` | Identifying vector space |
| `chunkCount` | Number of chunks created/stored |
| `embeddingTokenCount` | Tokens sent to provider |
| `ingestionDuration` | Time to complete the run |
| `failedChunkCount` | Number of failed chunks |
| `activeRunId` | Run currently used by retrieval |
| `staleCandidateCount` | Candidates excluded due to old versions |
| `reindexProgress` | Re-indexing progress |

Logs should include `sourceId`, `sourceVersion`, `ingestionRunId`, profile IDs, and status. Avoid logging full source content, chunk text, API keys, or sensitive metadata.

The manifest and audit trail must be sufficient to answer: which source, which version, which chunker, which model, when was this vector created, and is it currently permitted for retrieval.

## 17. Testing Versioning

An integration test suite should cover these cases:

| Scenario | Expected Outcome |
|---|---|
| Run ingestion twice with the same version tuple | Stable IDs, no duplicate logical records |
| Source revision changes | New chunk set and new manifest created |
| Content changes while upstream revision stays same | Source hash detects the change |
| Chunker fingerprint changes | New chunk IDs generated and re-chunked |
| Embedding profile changes, chunker stays same | Existing chunk text re-embedded |
| Dimensions change | New vectors match new schema/index |
| Model alias changes revision | Manifest detects profile change when revision is supplied |
| A batch fails | Run is not published as ACTIVE |
| Publish succeeds then rolls back | Active pointer reverts to intact old run |
| Two competing runs | Only the valid run per optimistic version publishes |
| Old version cleanup | Active run chunks are not deleted |
| Query uses a different embedding space | Blocked or routed to the matching profile store |

In addition to functional tests, maintain a retrieval evaluation set to measure Recall@K, MRR, or nDCG before and after changing chunkers or models. A technically successful re-embedding does not prove retrieval quality was preserved.

## 18. Common Mistakes

| Symptom | Likely Cause | Fix |
|---|---|---|
| Unknown which model produced a vector | Metadata only stores source ID | Add embedding profile/space ID and manifest |
| Changed chunk size yet old results still appear | Old chunks not retired or retrieval skips version checks | Use active pointers and per-run cleanup |
| Retries create duplicate records | Random chunk IDs or missing idempotency | Use deterministic IDs and run state |
| Same dimensions yet retrieval degrades sharply | Model revision or embedding instruction changed | Create a new embedding space and re-evaluate |
| Rollback unusable | Old vectors deleted immediately after publish | Keep rollback window and backups |
| Inconsistent profile metadata across chunks | Workers used different configs within the same run | Resolve profiles once and record fingerprints in manifest |
| Two jobs overwrite active version | No concurrency control on publish | Use optimistic locking/compare-and-set |
| Re-chunking loses mapping to source | Missing source ID, chunk index, or offsets | Record provenance on every chunk |
| Deleted source still has old vectors | Deleted only current version or missed old runs | Enumerate all runs of the source and apply retention/delete policy |

## 19. Key Takeaways

- Manage source versions, chunker profiles, and embedding profiles independently.
- Use source revisions together with SHA-256 to identify source content.
- Chunker fingerprints must cover splitter, size, overlap, tokenizer, and preprocessing.
- Embedding spaces must record provider, model/revision, dimensions, task type, and instructions.
- Every chunk needs a deterministic ID and metadata tracing back to source/run/profile.
- Publish an ingestion run only after full writes and validation complete.
- Retrieval must use compatible query embeddings and exclude candidates from retired source versions.
- Retain old vectors during the rollback window; clean up per retention and audit policies.
- Use idempotency, controlled retries, and optimistic locking for concurrent ingestion.
- Evaluate Recall@K, MRR, or nDCG whenever changing chunkers or embedding models.

When versions of sources, chunkers, and embedding models are systematically recorded, a Spring AI pipeline can reproduce ingestion, explain the provenance of every vector, upgrade cleanly, and roll back whenever retrieval quality shifts.
