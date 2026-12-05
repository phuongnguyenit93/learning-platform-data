# Recording Content Hashes, Splitter Versions, and Embedding Versions

A vector index can be reused safely only when the application knows what content and configuration generated each vector. If source documents change, splitting logic changes, or the embedding model is upgraded, some or all vectors may no longer be valid. Without tracking this provenance, ingestion easily creates duplicate data, misses updates, or mixes vectors generated under incompatible configurations.

In Spring AI RAG, separately track hashes of the source document, extracted content, each chunk, and the embedding input. At the same time, record the version and configuration of the parser/OCR, splitter, and embedding model. This information determines when ingestion can be skipped, when only re-chunking is required, and when the entire corpus must be re-embedded.

This lesson covers designing fingerprints, metadata, and index manifests for a SPRING_AI_RAG pipeline. The goal is a workflow that is safely re-runnable, reproducible, and controlled during index updates.

## 1. Why Are Hashes and Versions Needed?

Suppose the application has ingested a refund policy document. Each chunk was converted into a vector and written to the vector store. Later, one of the following changes occurs:

- The source file updates the refund period from 30 days to 45 days.
- The parser is upgraded and extracts content that was previously missed.
- OCR changes version or language pack, altering recognized text.
- The splitter changes chunk size or overlap.
- The embedding model is swapped for another model, or the provider updates the underlying model behind an alias.

Checking only file name or modification timestamp does not tell the application which changes affect the index. Blindly calling `vectorStore.add(...)` can create duplicate vectors. Skipping re-ingestion leaves stale vectors returning outdated content.

A **Hash** is a fingerprint computed from data. Given identical input and normalization rules, a deterministic hash algorithm like SHA-256 produces the exact same value. When content changes, the hash changes accordingly.

A **Version** describes the version of a component or configuration that produced the data, such as `splitter-v3` or an embedding model revision identifier. Versions help humans read and manage change.

A **Fingerprint** combines all output-affecting attributes into a configuration identifier. For example, a splitter fingerprint may include splitter name, algorithm version, tokenizer, chunk size, overlap, and separator-retention rules.

Hashes and versions complement each other. Version labels might be reset or forgotten when parameters change; a fingerprint built from actual parameters catches configuration drift. Content hashes indicate data changed, while fingerprints indicate processing changed.

## 2. Distinguishing Hash Types in Ingestion

Do not use a single hash for the entire pipeline. Each data layer serves a distinct verification purpose.

| Fingerprint | Hashed Input | Used to Determine |
|---|---|---|
| sourceHash | Raw source file bytes | Whether the original file changed |
| extractedTextHash | Text after parser/OCR | Whether extraction output changed |
| normalizedTextHash | Text after normalization | Whether input prepared for chunking changed |
| chunkContentHash | Content of each chunk | Whether a specific chunk changed |
| embeddingInputHash | Exact string sent to the embedding model | Whether embedding input changed |
| splitterFingerprint | Splitter name, version, and config | Whether chunking rules changed |
| embeddingFingerprint | Provider, model revision, dimensions, and relevant params | Whether vector generation changed |
| pipelineFingerprint | Fingerprints of parser, normalizer, splitter, and embedding | Whether overall pipeline config changed |

Hashes can be stored in Document metadata or in a dedicated ingestion registry. For larger systems, a registry is usually better suited for tracking document state, index versions, per-stage errors, and run history. Vector metadata should keep fields needed for retrieval, filtering, and citations.

### Why keep both sourceHash and extractedTextHash?

A file might change external metadata while extracted text remains identical. Conversely, a newer parser might extract additional content from the same file even though `sourceHash` is unchanged. Maintaining both separates file changes from extraction changes.

For example:

- `sourceHash` changes: file bytes changed; re-read required.
- `sourceHash` unchanged while `extractedTextHash` changes: parser/OCR or reader settings changed; evaluate regenerating downstream stages.
- `extractedTextHash` unchanged while `splitterFingerprint` changes: source text is identical, chunking logic changed.
- `chunkContentHash` unchanged while `embeddingFingerprint` changes: chunk text is identical, vectors must be regenerated under the new model.

## 3. Normalizing Inputs Before Hashing

Hashes are meaningful only when normalization rules are well defined. Two visually identical strings can differ byte-for-byte due to line endings, Unicode forms, or whitespace. Conversely, overly aggressive normalization can collapse two differently worded texts into the same hash.

For Vietnamese text, pay attention to Unicode. An accented character can be represented as a precomposed character or a base character plus combining diacritics. Unicode NFC normalization gives equivalent forms a consistent representation.

A conservative normalization rule might:

1. Normalize line endings to LF.
2. Normalize Unicode to NFC.
3. Preserve casing, punctuation, digits, units, and negations.
4. Strip leading/trailing or repeated whitespace only when proven non-significant.
5. Version the normalization rules.

Do not lowercase all text, strip Vietnamese diacritics, remove punctuation, or replace O with 0 just to increase deduplication rates. Those transformations can corrupt identifiers, expressions, proper names, and policy conditions.

Minimal normalization example in Java:

~~~java
static String normalizeForHash(String text) {
    String lineEndings = text
        .replace("\r\n", "\n")
        .replace('\r', '\n');

    return Normalizer.normalize(
        lineEndings,
        Normalizer.Form.NFC
    );
}
~~~

This rule normalizes only line endings and Unicode without altering content. If your application also normalizes whitespace or strips headers/footers, implement that as a separate versioned step and test against sample documents.

## 4. Generating Deterministic SHA-256 in Java

Java's `MessageDigest` provides SHA-256. When hashing multiple metadata fields, do not concatenate strings arbitrarily with a delimiter that could appear inside the data. Length-prefix each field cleanly before feeding it into the digest.

~~~java
static String sha256Fields(String... fields) {
    try {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        for (String field : fields) {
            byte[] bytes = Objects.requireNonNullElse(field, "")
                .getBytes(StandardCharsets.UTF_8);

            byte[] length = ByteBuffer.allocate(Integer.BYTES)
                .putInt(bytes.length)
                .array();

            digest.update(length);
            digest.update(bytes);
        }

        return HexFormat.of().formatHex(digest.digest());
    }
    catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException(
            "SHA-256 is not available",
            exception
        );
    }
}
~~~

Required imports:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;
import java.util.HexFormat;
import java.util.Objects;
~~~

SHA-256 requires no secret key and suits content change detection. If integrity must be protected against an adversary able to modify both data and hashes, use authenticated mechanisms like HMAC or digital signatures with separately managed keys. Plain hashes do not prove source trustworthiness.

### Computing the source file hash

File hashes should be computed over raw bytes prior to parser or OCR processing. For large files, stream the bytes instead of loading the entire file into memory.

~~~java
static String sha256File(Path path) throws IOException {
    try {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        try (InputStream input = Files.newInputStream(path);
             DigestInputStream digestInput =
                 new DigestInputStream(input, digest)) {
            digestInput.transferTo(OutputStream.nullOutputStream());
        }

        return HexFormat.of().formatHex(digest.digest());
    }
    catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException(
            "SHA-256 is not available",
            exception
        );
    }
}
~~~

This snippet uses `DigestInputStream`, `Files`, `Path`, `InputStream`, `OutputStream`, and `IOException`. `transferTo` and `OutputStream.nullOutputStream` are available in modern Java versions; if targeting older Java releases, replace with a buffered read loop.

## 5. Splitter Fingerprint

The splitter determines the boundaries and content of every chunk. Therefore, storing only a label like `splitter-v1` is insufficient if actual parameters can change while the label stays fixed.

A splitter fingerprint should capture all output-affecting factors:

| Attribute | Example | Reason to Record |
|---|---|---|
| Implementation name | TokenTextSplitter | Identifies the algorithm used |
| Library version | spring-ai-x.y.z | Behavior can change across releases |
| Application policy version | splitter-policy-v3 | Tracks custom splitting logic |
| Tokenizer | Tokenizer name and revision | Same token budget can differ by tokenizer |
| Chunk size | 600 tokens | Determines target chunk size |
| Overlap | 80 tokens | Determines overlapping context |
| Min chunk | 200 chars | Determines handling of short segments |
| Separator policy | Keep or drop separators | Affects output text |
| Metadata policy | Copied/enriched fields | Affects lineage and filtering |

Example building a fingerprint from configuration:

~~~java
String splitterFingerprint = sha256Fields(
    "TokenTextSplitter",
    "spring-ai-version-x.y.z",
    "splitter-policy-v3",
    "tokenizer-name@revision",
    "chunkSize=600",
    "overlap=80",
    "minChunkSizeChars=200",
    "keepSeparator=true",
    "metadataPolicy=source-version-section-v2"
);
~~~

These values only illustrate configuration. In your application, bind them from the actual configuration passed to the bean rather than maintaining a separate fingerprint string that could drift from running parameters.

Changing chunk size or overlap must change the fingerprint. Renaming a Java variable without changing behavior does not need to change the fingerprint. The goal is capturing chunk-generation behavior, not every source code edit.

## 6. Embedding Model Fingerprint

Vectors are directly comparable only when they inhabit the same representation space and share compatible processing. Never write vectors from different embedding models into the same index merely because they share the same dimensionality.

An embedding fingerprint should record:

- Provider or model hosting service.
- Model name and specific revision if available.
- Vector dimensions.
- Input/task type if the provider distinguishes query vs. document embeddings.
- Vector normalization or dimension truncation settings, if any.
- Application adapter/configuration version.
- Parameters directly affecting the payload sent to the model.

Example:

~~~java
String embeddingFingerprint = sha256Fields(
    "provider-name",
    "embedding-model-name",
    "model-revision-2026-01",
    "dimensions=1024",
    "document-task-type=RETRIEVAL_DOCUMENT",
    "normalize=false",
    "embedding-adapter-v2"
);
~~~

An aliased model name may point to a different revision on the provider side. If the provider publishes revisions or model snapshots, record them. Without a stable revision, record the verification/deployment date and treat silent provider-side model updates as a risk to evaluate.

Never put API keys, access tokens, or secrets into fingerprints or metadata. Store only provider names, model identifiers, and non-secret technical parameters.

### Distinguishing chunk hash from embedding input hash

The embedding input may differ from raw chunk content. An application may prepend prefixes, headings, task instructions, or selected metadata before calling the model. Therefore:

- `chunkContentHash` hashes the stored chunk content.
- `embeddingInputHash` hashes the exact string sent to the embedding model.
- `embeddingFingerprint` describes the model and vector-generation configuration.

If prefixes or embedding-input formatting change, `embeddingInputHash` changes even when the chunk itself is unchanged. If the model changes while inputs stay the same, `embeddingFingerprint` changes. Together, they determine whether fresh vectors are needed.

## 7. Pipeline Fingerprint and Index Manifest

The pipeline fingerprint summarizes all steps affecting persisted vectors. It can be composed from component fingerprints:

~~~java
String pipelineFingerprint = sha256Fields(
    "reader=tika-reader-v2",
    "ocr=tesseract-vie-eng-v1",
    "normalizer=text-normalizer-v3",
    "splitter=" + splitterFingerprint,
    "embedding=" + embeddingFingerprint
);
~~~

Not every system needs a single combined fingerprint. Storing individual component fields is often more useful when pinpointing which stage changed. A pipeline fingerprint lets you quickly compare two runs; the manifest should still retain all constituent fields.

An index manifest might contain:

~~~json
{
  "indexName": "policies-v4",
  "corpusVersion": "corpus-2026-11",
  "readerVersion": "tika-reader-v2",
  "normalizerVersion": "text-normalizer-v3",
  "splitter": {
    "name": "TokenTextSplitter",
    "fingerprint": "sha256:..."
  },
  "embedding": {
    "provider": "provider-name",
    "model": "embedding-model-name",
    "revision": "model-revision-2026-01",
    "dimensions": 1024,
    "fingerprint": "sha256:..."
  },
  "pipelineFingerprint": "sha256:...",
  "createdAt": "2026-11-28T10:00:00Z"
}
~~~

This is an illustrative structure. Manifests can live in an ingestion database or a versioned configuration store. The `createdAt` field tracks creation time; never include timestamps inside the fingerprint itself, since two runs with identical configuration should not get different fingerprints solely due to time.

## 8. Attaching Hashes and Versions to Document Metadata

Metadata fields should suffice to identify the chunk and trace provenance. Example:

~~~java
Map<String, Object> metadata = new HashMap<>();
metadata.put("docId", "POLICY-REFUND-001");
metadata.put("source", "policies/refund-policy.pdf");
metadata.put("sourceVersion", "3");
metadata.put("sourceHash", sourceHash);
metadata.put("normalizedTextHash", normalizedTextHash);
metadata.put("splitterVersion", "splitter-policy-v3");
metadata.put("splitterFingerprint", splitterFingerprint);
metadata.put("embeddingFingerprint", embeddingFingerprint);
metadata.put("pipelineFingerprint", pipelineFingerprint);
metadata.put("chunkIndex", 0);
metadata.put("chunkContentHash", chunkContentHash);
metadata.put("embeddingInputHash", embeddingInputHash);
~~~

Construct the `Document` with a stable ID using the constructor overload supported by your project's Spring AI version:

~~~java
Document chunk = new Document(
    chunkId,
    chunkText,
    metadata
);
~~~

Once the list of Documents is prepared, write it with `VectorStore`:

~~~java
vectorStore.add(chunks);
~~~

`VectorStore` implementations and metadata filters impose different constraints. Check supported data types, value length limits, upsert behavior, and duplicate-ID handling. If the vector store is ill-suited for storing every fingerprint field, keep the full details in the manifest/registry and copy only essential fields into vector metadata.

Do not rely on vector store metadata as the sole source of state if the backend lacks reliable ingestion-status querying and updates. The registry should record which documents were processed, which version is active, which chunks were written, and which batches failed.

## 9. Generating Stable Chunk IDs and Running Idempotent Ingestion

An ingestion run may retry after a timeout or re-run on a schedule. If every run generates random UUIDs for chunks, the vector store can accumulate duplicates even when content has not changed.

Chunk IDs should be deterministically derived from meaningful fields. Example:

~~~java
String chunkId = sha256Fields(
    "POLICY-REFUND-001",
    "source-version-3",
    splitterFingerprint,
    "section=refund-period",
    "chunkIndex=0",
    chunkContentHash
);
~~~

Given the same document, version, splitter, and chunk output, the ID matches. If content or splitter configuration changes, the ID changes. In production, choose an ID scheme aligned with document lifecycles and your vector store's upsert/delete capabilities.

Idempotency means re-running with the same inputs and configuration creates no duplicate records or unexpected side effects. Follow this sequence:

1. Compute `sourceHash` and query the registry by `docId`.
2. If `sourceHash`, parser/OCR fingerprint, and normalizer fingerprint are unchanged, reuse valid prior parse/normalization outputs.
3. If extracted text and splitter fingerprint are unchanged, reuse stored chunks.
4. If chunk output, embedding fingerprint, and embedding input hash are unchanged, skip calling the embedding model.
5. Upsert by stable chunk ID or write into a versioned index/namespace.
6. Persist batch status and manifest only after confirming write success.

Never mark a document complete merely because a request was sent to the vector store. Verify write results per backend capabilities, record success/failure counts, and support resuming from failed batches.

## 10. Deciding What to Process When Changes Occur

The table below gives directional rules. Systems may require extra steps depending on parser, vector store, and provider capabilities.

| Change | Steps to Re-run | Re-embedding Needed? |
|---|---|---|
| Source file changes | Re-read, transform, and update index | Yes, for chunks with changed inputs |
| Parser/OCR or extraction config changes | Re-extract, normalize, split chunks | Yes, if chunk content or embedding input changes |
| Normalization rules change | Re-normalize, split chunks, and update index | Yes, if embedding input changes |
| Splitter version or parameters change | Re-split chunks, generate new IDs, write new index | Yes, for new chunks |
| Embedding model/revision changes | Keep or rebuild chunks, generate vectors with new model | Yes, for all chunks served in the new index |
| Dimensions or vector type changes | Create compatible schema/index and re-embed | Yes |
| Descriptive metadata changes only | Update metadata if backend supports safely | Usually no, if embedding input stays unchanged |
| Answer generation prompt changes | No ingestion run needed | No |
| Top-k or reranking changes | No ingestion run needed | No, unless the query embedding model changes |

The key is comparing both input hashes and model fingerprints. If `chunkContentHash` stays constant while `embeddingFingerprint` changes, old vectors are incompatible. If the model stays constant while `embeddingInputHash` changes due to a prefix or text edit, fresh vectors are likewise required.

## 11. Re-indexing When Splitter or Embedding Changes

When the splitter changes, chunk counts and boundaries shift. When the embedding model changes, the vector space shifts. Patching subsets directly in a live serving index can leave the index temporarily holding inconsistent data.

A safer strategy builds a new blue/green index:

~~~mermaid
flowchart TD
    A["Current active index: v1"] --> B["Receive config change"]
    B --> C["Create staging index: v2"]
    C --> D["Reprocess corpus and generate embeddings"]
    D --> E["Verify chunk counts, fingerprints, and errors"]
    E --> F["Run retrieval evaluation"]
    F --> G{"Meets criteria?"}
    G -->|Yes| H["Switch alias/route to v2"]
    G -->|No| I["Keep v1 active, fix v2 errors"]
    H --> J["Monitor and retain rollback capability"]
    J --> K["Retire v1 after retention window"]
~~~

Recommended steps:

1. Create a new index/namespace with matching vector configuration.
2. Write the manifest for the new configuration before loading.
3. Run batch ingestion, saving status and errors.
4. Verify document count, chunk count, required metadata, and fingerprints.
5. Run the evaluation question set for retrieval, citations, and answers.
6. Switch the alias or routing configuration to the new index once criteria pass.
7. Monitor errors and quality after cutover; keep the old index during the rollback window.
8. Delete the old index per retention policy once stability is confirmed.

If the vector store lacks alias support, use an active-index configuration setting in the application or a routing layer. Never switch traffic before thoroughly validating the new index.

## 12. Observing and Auditing Ingestion History

Each run should have an `ingestionRunId` and record the facts needed for reproducibility:

| Field | Purpose |
|---|---|
| ingestionRunId | Run identifier |
| docId and sourceVersion | Processed document |
| sourceHash | Source file fingerprint |
| extractedTextHash | Parser/OCR output fingerprint |
| splitterFingerprint | Chunking configuration |
| embeddingFingerprint | Embedding configuration |
| pipelineFingerprint | Overall pipeline configuration |
| inputDocumentCount | Input Document count |
| outputChunkCount | Chunk count after transformation |
| embeddedCount | Chunks vectorized |
| writtenCount / failedCount | Succeeded and failed write counts |
| startedAt / completedAt | Execution timestamps |
| status / errorCode | Status and failure cause |

Do not log API keys, access tokens, or sensitive document content. Hashes are not anonymization: for small or predictable value domains, someone holding a hash can brute-force candidate values to compare. Restrict registry read access and consider HMAC if fingerprint forgery resistance is needed in adversarial environments.

Useful operational metrics include:

- Share of documents unchanged and skipped.
- Share of documents requiring re-parsing or re-OCR.
- Number of chunks changed per splitter version.
- Count of reused embeddings vs. newly generated embeddings.
- Duration and cost per stage.
- Retry counts, upsert errors, and old-data deletion failures.

These allow engineering teams to tell whether a slow ingestion run was caused by OCR, the embedding provider, or the vector store.

## 13. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Content changed yet ingestion skipped | Checking only file name or timestamp | Compare `sourceHash` and `extractedTextHash` |
| Same document has duplicate vectors | Random chunk IDs or `add` without idempotency strategy | Use deterministic IDs and backend-appropriate upsert |
| Splitter changed yet old vectors remain in use | Splitter fingerprint not recorded | Compare fingerprints and build a new index when needed |
| Embedding model changed yet same index queried | Model revision/dimensions unrecorded | Separate indexes by embedding fingerprint |
| Hash keeps changing despite identical text | Unstable normalization or non-deterministic serializer | Version normalization and hash fields in deterministic order |
| Document deleted yet old chunks appear in results | Missing `docId`/version to chunk ID registry | Maintain mapping for targeted deletion |
| Metadata reflects new config while vectors are old | Updating metadata without re-embedding | Record fingerprints only from verified outputs, never pre-emptively |
| Partial re-index leaves queries missing data | Overwriting active index batch by batch | Use a staging index and switch after evaluation |

A critical rule: metadata must reflect new state only after the corresponding operation succeeds. Updating fingerprints up front before a job fails midway misleads subsequent runs into thinking vectors already match the new config when old vectors remain.

## 14. Hands-on Exercise: Tracking a Document Across Two Versions

Use a mock policy document with ID `POLICY-REFUND-001`.

1. Save version 1 of the file and compute `sourceHash`.
2. Read with a parser, normalize text, and compute `extractedTextHash` and `normalizedTextHash`.
3. Split with `TokenTextSplitter` using a named configuration; compute `splitterFingerprint`.
4. Compute `chunkContentHash`, `embeddingInputHash`, and `chunkId` for each chunk.
5. Generate vectors with the configured embedding model; record `embeddingFingerprint` and manifest.
6. Re-run ingestion with nothing changed; verify chunk/vector counts stay flat and embeddings are not unexpectedly re-invoked.
7. Edit one sentence in the document to create version 2; confirm `sourceHash` and relevant content hashes change.
8. Change chunk size or overlap; confirm `splitterFingerprint` changes and chunks regenerate.
9. Switch the embedding model revision in a test index; confirm `embeddingFingerprint` changes and vectors regenerate.
10. Load the new version into a staging index, run verification queries, and switch active only when criteria pass.
11. Verify the registry can trace from `docId` to `sourceHash`, chunk IDs, and vector fingerprints.
12. Simulate a mid-run batch failure; confirm retries neither falsely mark completion nor create duplicate records.

The exercise succeeds when you can explain which hash changes after each action, which stages must re-run, which vectors are reused, which vectors must be regenerated, and how to roll back to the old index if the new index fails quality checks.

## 15. Pre-release Index Checklist

- [ ] `sourceHash` computed for original file and separate hashes for extracted/normalized output.
- [ ] Text normalization rules are versioned and tested with Vietnamese Unicode.
- [ ] Splitter fingerprint includes implementation, version, tokenizer, and actual parameters.
- [ ] Embedding fingerprint includes provider, model revision, dimensions, and relevant parameters.
- [ ] No secrets appear in fingerprints or metadata.
- [ ] Every chunk has a stable ID, content hash, and provenance.
- [ ] Embedding input hash reflects the exact string sent to the model.
- [ ] Registry stores manifests, batch statuses, and `docId`/version to chunk ID mappings.
- [ ] Retrying identical inputs creates no duplicate vectors.
- [ ] Splitter or embedding changes follow an explicit re-indexing policy.
- [ ] New index passes count, metadata, and retrieval benchmark checks before activation.
- [ ] Rollback capability and old-index retirement schedule are in place.
- [ ] Logs never leak sensitive content or credentials.

Content hashes, splitter fingerprints, and embedding fingerprints create the audit trail needed to know where every vector came from and under what configuration. Managed alongside manifests, deterministic IDs, and controlled re-indexing workflows, SPRING_AI_RAG can update indexes accurately, avoid redundant processing, and reproduce retrieval quality across deployments.
