# Document Chunking, Source Tracking, and Embedding Update Strategies

## Lesson Objectives

In the **Vector and Semantic Search** chapter of the DATABASE_ENGINE_SEARCH_ELASTICSEARCH module, semantic search often starts from a large document repository: manuals, articles, contracts, catalogs, support tickets, or technical documentation. Each document can exceed the amount of text an embedding model processes effectively in a single call. Therefore, the system must split documents into smaller passages, store the relationship between passages and their origins, and maintain embeddings when content or models change.

This lesson focuses on three design decisions that directly impact retrieval quality and operability:

1. **Chunking:** splitting documents into passages with sufficient context, appropriate sizes, and reasonable boundaries.
2. **Source tracking:** storing IDs, versions, positions, titles, access permissions, and provenance so a chunk can be traced back to the exact source.
3. **Embedding lifecycle:** generating, updating, regenerating, and removing vectors as content, chunking algorithms, or embedding models change.

After this lesson, you can:

- Choose a chunking strategy based on document structure and retrieval goals.
- Distinguish chunk size, overlap, and embedding model token limits.
- Design a source index and a chunk index.
- Store sufficient metadata for citation, display, and source verification.
- Generate deterministic chunk IDs and detect content changes using hashes.
- Plan incremental updates, stale chunk deletion, and orphan data prevention.
- Version chunkers, embedding models, dimensions, and preprocessing.
- Organize full re-embedding using new indexes and alias cutover.
- Handle retries, embedding errors, concurrent updates, source deletion, and quality checks.
- Integrate the pipeline with Java/Spring Data Elasticsearch.

Examples use the Elasticsearch REST API in Kibana Dev Tools. Illustrative vectors in the lab only verify mappings and data flows; they are not semantically meaningful embeddings. Vector mapping/query syntax and source storage behavior must be verified against your deployed Elasticsearch version and model provider.

## 1. Why Must Documents Be Chunked?

### 1.1. Long Documents and Embedding Model Limits

A technical manual can span dozens of pages. An embedding model only accepts a specific maximum number of input tokens. Sending an entire document exceeding that limit can result in rejected requests, truncation, or vectors that fail to represent the intended content.

Even when a document fits within the limit, a single vector for the whole document often loses detail. A manual may cover installation, security, query optimization, and troubleshooting. A single composite vector mixes those topics into one shared representation, making accurate retrieval for specific questions difficult.

Chunking splits the source into smaller passages so each vector represents a meaningful unit of content.

### 1.2. Example of an Unchunked Document

Suppose `elasticsearch-operations.md` has these sections:

```text
1. Cài đặt cluster
2. Thiết kế mapping
3. Phân tích văn bản
4. Query DSL
5. Backup và restore
6. Bảo mật
```

If one embedding is generated for the entire document, the question “How to restore a snapshot?” has to compete with content from the other five topics. When split by heading, the backup passage gets its own vector and is typically much easier to retrieve.

### 1.3. A Chunk Is a Retrieval Unit, Not Necessarily a Display Unit

A chunk is the unit indexed and retrieved. The application can display the exact matched passage, a few sentences before/after it, the entire containing section, or the original document once the user opens the source.

Do not assume the retrieval chunk must be the final content shown to the user. Store enough metadata to fetch the enclosing section or larger source when needed.

### 1.4. High-Level Diagram

```mermaid
flowchart TD
    A["Source: PDF / HTML / Markdown / DOCX"] --> B["Extract and normalize"]
    B --> C["Split by structure"]
    C --> D["Divide into chunks"]
    D --> E["Attach source ID, position, version"]
    E --> F["Generate embedding per chunk"]
    F --> G["Index chunk + vector + metadata"]
    H["Source registry / object storage"] --> G
    G --> I["Vector or hybrid retrieval"]
    I --> J["Read chunk and provenance"]
    J --> K["Display passage + source citation"]
```

Elasticsearch stores a projection serving search; the canonical source repository may reside in object storage, a database, or a separate index. Maintain a stable key linking retrieval results back to the original source.

## 2. Choosing a Chunking Strategy

### 2.1. Fixed-Size Chunking

Fixed-size chunking splits text by a target token count, usually with overlap between consecutive passages.

Illustrative example:

```text
Chunk 0: token 0   ───────────────── token 400
Chunk 1:                    token 360 ───────────────── token 760
Chunk 2:                                              token 720 ───────────
                         <--- overlap 40 --->
```

Advantages:
- Easy to implement and predict chunk counts.
- Relatively uniform sizes.
- Fits unstructured text or serves as a baseline.

Disadvantages:
- Can cut mid-sentence, mid-table, or mid-code block.
- A single idea can be split in two.
- Chunk boundaries do not reflect semantic structure.

Fixed-size fits when a simple pipeline is needed, data is relatively uniform, or you want a benchmark baseline.

### 2.2. Sentence/Paragraph Chunking

This strategy splits by sentences or paragraphs, then groups consecutive units until reaching a target size.

Advantages:
- Preserves sentence/paragraph boundaries.
- Easy to read and display.
- Less likely to split ideas in half than fixed-size.

Disadvantages:
- Chunk length can vary.
- An overly long paragraph can still exceed model limits.
- Quality depends on the sentence splitter and language.

For Vietnamese, test the sentence splitter against periods in abbreviations, decimal numbers, lists, and technical content.

### 2.3. Structure-Aware Chunking

Structure-aware chunking leverages the source's structure:

- Markdown: headings, paragraphs, lists, code fences, tables.
- HTML: title, headings, sections, articles.
- PDF: pages, headings, paragraphs, tables, text regions.
- DOCX: heading styles, paragraphs, tables, sections.
- Source code: files, classes, methods, functions, and comments.

A typical workflow:
1. Extract content and structure.
2. Split into sections by heading or node.
3. Merge consecutive small blocks if needed.
4. Split oversized blocks by paragraph/sentence/token.
5. Keep metadata about heading, page, block, and offset.

This strategy usually produces more coherent chunks because each passage has a relatively unified topic.

### 2.4. Semantic Chunking

Semantic chunking attempts to place boundaries where topics or ideas shift. It can use embedding similarity between adjacent sentences/paragraphs or structural heuristics to detect topic transitions.

Advantages:
- Can keep related ideas in the same chunk.
- Reduces cutting across topics.

Trade-offs:
- Adds extra processing steps.
- Similarity thresholds require calibration.
- Harder to reproduce if models or algorithms change.
- Can produce uneven chunk sizes.

Semantic chunking fits when retrieval quality is critical and evaluation data exists for comparison. Do not assume it always outperforms heading or paragraph structure.

### 2.5. Chunking by Content Type

A corpus often contains multiple document types. Different strategies can be applied:

| Content type | Split approach to try | Metadata to keep |
|---|---|---|
| Manuals/guides | Heading + paragraph | Section path, heading |
| FAQ | One question with its answer | FAQ ID, category |
| Contracts | Articles/clauses and subsections | Clause number, page |
| Articles | Heading + paragraph | Author, published_at |
| Data tables | One table or row group with header | Table ID, header, row range |
| Source code | Class/method/function | File path, symbol, line range |
| Support tickets | Message or conversation turn group | Ticket ID, speaker, timestamp |

Do not apply a single chunker to every format if structures and retrieval objectives differ markedly.

## 3. Choosing Chunk Size and Overlap

### 3.1. Size Measured in Tokens

Embedding model limits are measured in tokens, not characters. A 1,000-character Vietnamese passage can have a different token count than a 1,000-character English passage or code snippet.

Use a tokenizer matching the embedding model to count tokens before calling the model, block oversized chunks, estimate embedding cost, and ensure passages are not silently truncated.

If an exact tokenizer is unavailable, use a safe threshold well below the model limit and monitor request rejection rates.

### 3.2. No One Size Fits Every Corpus

Chunk size simultaneously affects:
- Topic focus of the vector.
- Amount of context available at retrieval time.
- Vector count and index storage size.
- Number of chunks requiring re-embedding when the source changes.
- Ability to rank the exact passage containing the answer.

Chunks that are too small can lack context. Chunks that are too large can mix multiple ideas and bury the specific answer.

You can start experimenting with a few hundred tokens per chunk, then benchmark smaller/larger levels on a representative question set. Specific numbers must be grounded in the tokenizer, model, document types, and application context budget.

### 3.3. What Is Overlap?

Overlap is the portion of tokens repeated between two consecutive chunks. For example, chunk size 400 tokens and overlap 40 tokens:

```text
Chunk A: [0 ................................ 399]
Chunk B:                              [360 ................................ 759]
                                        40 repeated tokens
```

Overlap helps preserve context when a sentence or idea sits near a boundary. However, large overlap increases chunk count, vector count, embedding cost, and the likelihood of returning near-duplicate passages.

### 3.4. Choosing Overlap by Structure

- For short paragraphs, paragraph boundaries may not need overlap.
- For long continuous prose, small overlap can reduce context loss at boundaries.
- For code, keeping functions/methods intact is usually more helpful than token overlap.
- For tables, repeating headers in each table chunk is usually more helpful than repeating an arbitrary span of tokens.
- For contracts, preserving clause numbers and titles keeps passages self-contained.

An overlap ratio around 10–20% is sometimes used as an experimental starting point, not a mandatory rule. Measure retrieval quality and cost to decide.

### 3.5. RAG Token Budget

Retrieved chunks are not the entire context sent to an LLM. Because the generative model's context window is finite, the application also needs tokens for instructions, the user question, multiple retrieved chunks, metadata/citations, and the generated answer.

Therefore, chunk size and top-k chunk count must be designed together. Overly large chunks can exhaust context; too many tiny chunks can fragment reasoning.

## 4. Preserving Context and Structure During Chunking

### 4.1. Heading Path

If a chunk stores only a paragraph without its heading, the text can become ambiguous. For instance, “The default timeout is 30 seconds” does not tell whether it refers to request, cache, or retry timeout.

Store the heading path:

```json
{
  "heading_path": [
    "Vận hành cluster",
    "Cấu hình client",
    "Timeout"
  ],
  "text": "Thời gian mặc định là 30 giây..."
}
```

You can prepend the heading to the embedding input:

```text
Vận hành cluster > Cấu hình client > Timeout

Thời gian mặc định là 30 giây...
```

Store `text` separately for verbatim display and `embedding_text` to represent the contextualized input. Do not overwrite the source content with the heading-prepended string.

### 4.2. Tables

When splitting tables:
- Keep the header with each group of rows.
- Never split a single row across two chunks.
- Store table number, page number, or start/end row indices.
- Convert tables into a structured text format that is easy to embed and display.

Example:

```text
Bảng: HTTP status code

| Code | Ý nghĩa |
| 200 | Thành công |
| 404 | Không tìm thấy |
```

If a table is too long, each chunk can carry the header plus a batch of rows. Repeating headers is intentional so each chunk still conveys column meanings.

### 4.3. Code and Configuration

Do not cut arbitrarily between class and method declarations, YAML blocks, JSON objects, SQL statements, or multi-line related stack traces.

Prefer splitting by symbol or block. If a function is too long, split by logical regions while storing symbol, file_path, and line_start/line_end.

### 4.4. PDFs and Page Positions

For PDFs, retain:
- Document name.
- Start/end page numbers.
- Section or heading if extractable.
- Offset in normalized text if needed.
- Bounding box coordinates if the app needs exact on-page highlighting.

Character offsets only make sense within a specific text representation. If normalizing Unicode, stripping headers/footers, or collapsing whitespace, compute offsets on the stored version or maintain an offset mapping from normalized text back to the original source.

### 4.5. Preceding/Following Context

A single chunk may be retrieved on its own while the application needs adjacent chunks for a complete explanation. Store chunk_index or neighbor links to fetch preceding/following passages when needed.

Do not always attach neighbors to every retrieval hit because that inflates tokens and can pull in unrelated content. Expand only when the matched chunk requires additional context.

## 5. Source and Chunk Storage Model

### 5.1. Separating Source From Chunks

A manageable design uses two record types:

- **Source record:** original document metadata, version, URI, hash, access permissions, and processing status.
- **Chunk record:** passage text, vector, position in source, and reference key back to the source.

Example relationship:

```mermaid
erDiagram
    SOURCE ||--o{ CHUNK : contains
    SOURCE {
        keyword source_id
        keyword source_version
        keyword source_hash
        keyword source_uri
        keyword status
    }
    CHUNK {
        keyword chunk_id
        keyword source_id
        integer chunk_index
        text text
        dense_vector embedding
        keyword source_version
    }
```

There is usually one Source record per active document; the chunk index contains many documents for a single source.

### 5.2. Why Not Repeat the Entire Source in Every Chunk?

If a 5 MB document is split into 100 chunks, repeating the entire source across 100 documents multiplies index storage, update cost, read payloads, and synchronization complexity.

Instead, store chunk text and necessary metadata in the chunk index. The full original source can live in object storage or a source index; each chunk keeps source_id and source_version.

### 5.3. Source Index

The source index can store:

| Field | Role |
|---|---|
| source_id | Stable identifier of the document |
| source_version | Content version |
| source_hash | Hash of normalized content |
| title | Display title |
| source_uri | Path to open the source |
| source_type | PDF, HTML, Markdown, DOCX... |
| language | Language |
| access_groups | Groups authorized to read |
| chunker_version | Version of chunking algorithm |
| embedding_model | Vector-generating model |
| embedding_dimensions | Vector dimensionality |
| chunk_count | Count of generated chunks |
| status | pending, processing, active, failed... |
| updated_at | Update timestamp |

If the original source resides in object storage, source_uri should be an internal key or backend-controlled URL. Do not return direct access URLs if they bypass authorization.

### 5.4. Chunk Index

The chunk index can store:

| Field | Role |
|---|---|
| _id | Stable chunk ID |
| source_id | Links back to source |
| source_version | Source version that generated the chunk |
| chunk_index | Chunk position within the source |
| text | Chunk content for display |
| embedding_text | Content fed into the embedding model |
| content_hash | Hash of text/embedding input |
| heading_path | Heading hierarchy |
| page_start, page_end | Page positions |
| char_start, char_end | Offsets in normalized text |
| chunker_version | Chunker version |
| embedding_model | Model/revision |
| embedding | Vector |
| access_groups | Permission metadata for retrieval filtering |
| created_at | Creation timestamp |

Not every corpus needs every field. Select metadata based on citation, update, filtering, and auditing needs.

### 5.5. Denormalize Necessary Metadata

During vector retrieval, applications often need to filter by tenant, access group, language, or source type before taking top-k. If metadata lives only in the source index, a vector query on the chunk index does not automatically join to the source index like a SQL relation.

Therefore, denormalize required filter metadata onto each chunk, such as tenant_id, access_groups, language, and status. The source index remains the canonical source of truth; chunk metadata is a query-serving copy and must stay synchronized when source permissions or status change.

### 5.6. Join Fields and Parent-Child

Elasticsearch supports parent-child relationships via join fields within a single index and parent-based routing. However, parent-child carries higher query and operational overhead than independent document models.

For vector retrieval, a usually simpler approach is:
- Index chunks as independent documents.
- Store source_id to link back to the source.
- Denormalize filter metadata onto chunks.
- Fetch source records or original files in a subsequent step.

Use parent-child only when the relationship is strictly necessary and benchmarked; do not pick it merely because data has a business parent-child relation.

## 6. Mapping for Chunks and Vectors

### 6.1. Basic Mapping

A chunk index can declare:

```http
PUT /knowledge-chunks-v1
{
  "mappings": {
    "properties": {
      "source_id": { "type": "keyword" },
      "source_version": { "type": "keyword" },
      "chunk_index": { "type": "integer" },
      "title": { "type": "text" },
      "heading_path": { "type": "keyword" },
      "text": { "type": "text" },
      "embedding_text": { "type": "text", "index": false },
      "content_hash": { "type": "keyword" },
      "chunker_version": { "type": "keyword" },
      "embedding_model": { "type": "keyword" },
      "access_groups": { "type": "keyword" },
      "page_start": { "type": "integer" },
      "page_end": { "type": "integer" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

dims 3 is solely for the illustrative lab. Production must declare dimensions matching the embedding model. You cannot ingest vectors whose dimensionality differs from the declared mapping.

Depending on Elasticsearch version, dense_vector options, source storage behavior, and ANN algorithms may differ. Read version-specific documentation before finalizing mappings.

### 6.2. Why Must Model and Dimensions Be Stored?

Two embedding models can generate vectors with different dimensions or different representation spaces. Even with identical dimensions, vectors from two models/revisions are not compatible by default for cosine/dot product comparison.

Each chunk needs to track the model and revision that generated the vector, dimensions, normalization or preprocessing method, chunker version, and embedding input template.

Do not mix vectors from multiple models into the same field and compare them directly as a single vector space.

### 6.3. Similarity and Vector Normalization

Common metrics:
- Cosine similarity: compares vector direction.
- Dot product: scalar product; meaning depends on normalization and model.
- L2 distance: Euclidean distance.

Choose the metric per the model and how vectors are produced. Do not normalize vectors yourself if the model/provider specifies otherwise. With dot product, normalization can change ranking; follow the model's exact guidelines.

### 6.4. Vectors Do Not Replace Text

Keep the chunk text even after vectors are indexed. Text is needed for displaying results, LLM context in RAG, citations, debugging retrieval, and regenerating embeddings when needed.

Vectors cannot be reliably inverted back into original sentences. Storing only vectors means losing the content needed to explain and verify results.

### 6.5. _source and Vector Storage

Do not assume vectors are always returned like text fields in `_source`. Behavior for storing/excluding vectors from `_source`, retrieving vectors via the fields API, and source options can vary by Elasticsearch version/configuration.

Applications should store source text and metadata independently, reading vectors only when truly needed. To regenerate vectors, use embedding_text with the model version rather than relying on fetching vectors back from search responses.

## 7. Chunk Identification and Provenance

### 7.1. Deterministic IDs

A chunk ID should identify the source and position/version. A simple convention:

```text
chunk_id = source_id + ":" + source_version + ":" + chunk_index
```

Examples:

```text
manual-42:v3:000
manual-42:v3:001
manual-42:v3:002
```

Deterministic IDs enable retrying indexing without creating duplicates, overwriting the exact chunk when reprocessing the same version, deleting all chunks of a version, and detecting leftover chunks after a source shrinks.

Do not use vector search result order as IDs; ranking order varies by query.

### 7.2. Hash-Based IDs

You can generate IDs by hashing source_id, source_version, and chunk_index, or from a content hash. Hashing keeps IDs short and avoids special characters, though raw components should still be stored in fields for debugging.

If using content hash as the ID, two identical passages in different locations may collide unexpectedly. Only do so if cross-source deduplication is intentional.

### 7.3. Source Version and Content Hash

source_version identifies the processed source release. source_hash identifies the processed normalized content.

Hashes should be computed over an agreed representation:
- Raw bytes if detecting every file-level change.
- Extracted/normalized text if detecting retrieval content changes.
- embedding_text if determining whether vectors must be regenerated.

Multiple hashes can be stored for distinct purposes: binary_hash, normalized_text_hash, embedding_input_hash.

### 7.4. Provenance for Citations

For accurate citations, each chunk should retain source ID/version, title, source URI, page range if applicable, heading path, offset or line range, and chunk index.

When a user requests the source, the application can display title, section, page, and link to the exact document. Never return chunk text without traceability metadata.

### 7.5. Offsets and Unicode Normalization

If text is normalized (e.g., Unicode normalization, stripping headers/footers, collapsing whitespace), chunk offsets may no longer map directly to bytes or positions in the original file.

Explicitly define whether offsets measure bytes of the raw file, characters in extracted text, characters in normalized text, or token sequences. Name fields to reflect the convention, e.g., normalized_char_start. If verbatim PDF/HTML highlighting is needed, store position mappings or page/bounding-box metadata from the parser.

## 8. Embedding Lifecycle and Types of Changes

### 8.1. What Makes an Embedding Stale?

A chunk's embedding must be regenerated whenever any component affecting the embedding input changes:

- Chunk content changes.
- Chunk boundaries change due to a chunker update.
- Heading/context prefix is added or modified.
- Preprocessing/normalization changes.
- Embedding model or revision changes.
- Dimensions or similarity strategy change with a new model.

You do not need to regenerate vectors if only display metadata changes and embedding_input_hash remains unchanged, unless that metadata is also included in the embedding input.

### 8.2. Change Matrix

| Change | Re-embed needed? | Action |
|---|---|---|
| Display URL changed only | Usually no | Update metadata |
| Access group changed only | No | Sync ACL across all chunks |
| Title changed yet title is excluded from embedding input | No | Update title |
| Heading prefix inside embedding input changed | Yes | Generate new vectors for affected chunks |
| A passage of content edited | Yes for affected chunks | Re-chunk or identify changed chunks |
| Chunk size/overlap changed | Yes | Run new chunker and re-embed new chunks |
| Tokenizer/normalization changed | Yes if embedding input changes | Create new processing version |
| Model/revision changed | Yes | Re-embed using new model |
| Dimensions changed | Yes, and usually needs new mapping/index | Create index compatible with new dimensions |
| Source deleted | No re-embed needed | Delete source and all associated chunks |

### 8.3. Pipeline Versioning

Store explicit version metadata:

```json
{
  "extractor_version": "pdf-extract-v2",
  "normalizer_version": "normalize-v3",
  "chunker_version": "heading-token-v4",
  "embedding_model": "embedding-model-name",
  "embedding_model_revision": "2026-01",
  "embedding_dimensions": 768,
  "embedding_template_version": "template-v2"
}
```

Model/revision names in the example are illustrative. Store exact identifiers provided by your vendor and actual configuration.

Version metadata helps reproduce pipelines, distinguish old/new chunks, investigate retrieval quality, plan re-embedding, and prevent mixing incompatible vectors.

## 9. Incremental Updates for a Single Source

### 9.1. Basic Workflow

When a document changes:
1. Receive update event and validate source.
2. Fetch new source version.
3. Extract and normalize.
4. Compute source hash.
5. If processed content is unchanged, update only required metadata.
6. If content changed, re-chunk.
7. Compare chunks/hashes to identify parts needing embedding.
8. Generate embeddings for new/changed chunks.
9. Index new chunks under the new source_version.
10. Verify chunk counts and status.
11. Flip the source manifest to the new version.
12. Clean up old version chunks once no longer needed.

### 9.2. Incremental Updates by Chunk Hash

If the chunker produces stable chunks and part of a document is unchanged, you can compare embedding_input_hash to reuse vectors of unchanged chunks.

However, edits near the beginning of a document can shift indices of trailing chunks if IDs depend on index. Many chunks might change IDs despite identical content. You can consider stable section ID + local chunk index, hashing content together with heading path, diffing by block before chunking, or reusing vectors by content hash when embedding inputs match identically.

Do not reuse vectors merely because text looks similar if the model input or version differs.

### 9.3. Deleting Stale Chunks After a Document Shrinks

Suppose the previous version had 10 chunks, and the new version has 7. If you only overwrite chunks 0–6, chunks 7–9 remain in the index and can keep appearing in retrieval.

You must include a step to remove chunks from the old version or explicitly identify IDs that no longer exist. Distinct version IDs make deletions scoped and easier to audit.

### 9.4. Delete by Query

Chunks can be deleted by source and version:

```http
POST /knowledge-chunks-v1/_delete_by_query
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "source_id": "manual-42" } },
        { "term": { "source_version": "v1" } }
      ]
    }
  }
}
```

This is an example delete operation; verify the query and document count before executing. On large datasets, Delete By Query can be resource-intensive and execute in batches. Do not query by source_id alone if the goal is deleting one specific version.

### 9.5. Idempotency

An update job may be retried after a timeout. Idempotent design means re-running the same source version neither creates duplicate chunks nor corrupts state.

Measures:
- Deterministic chunk IDs.
- Explicitly record source_version.
- Use index actions with stable _id to overwrite the same chunk.
- Store job state and input hashes.
- Mark the source manifest active only after all chunks succeed.
- Retry failed chunks individually rather than reprocessing everything unnecessarily.

## 10. Safe Content Update Strategies

### 10.1. Delete-Then-Insert

Simple approach:
1. Delete old chunks of the source.
2. Index new chunks.
3. Update source metadata.

Pros: easy to understand and no prolonged duplicates. Cons: there is a window where the source is unsearchable during processing, and mid-flight failures can leave the source missing from retrieval.

Fits small corpora, low-sensitivity update windows, or cases tolerating brief gaps.

### 10.2. Insert-Then-Delete

Alternative approach:
1. Index new chunks.
2. Refresh/verify.
3. Switch application to the new version or mark the new version active.
4. Delete old chunks.

Pros: avoids search gaps. Cons: during transition, both versions coexist and require accurate filtering to prevent returning duplicate results.

Do not simply index new chunks and immediately query everything; if queries do not filter by version, results may mix old and new content.

### 10.3. Source Manifest and Active Version

The source record can track active_version. Backend reads the manifest to know which version is authorized for retrieval.

Example source manifest:

```json
{
  "source_id": "manual-42",
  "active_version": "v3",
  "status": "active",
  "chunk_count": 8
}
```

When querying a specific source, the backend can filter by the active version. For corpus-wide vector search, fetching active version lists and passing filters can become complex at scale. Design an appropriate manifest/cache or index strategy instead of assuming Elasticsearch joins source active_version into every vector query automatically.

### 10.4. Two-Phase Generation

A management pattern:
- Phase 1: create a new generation, index all chunks for that generation.
- Phase 2: verify counts, metadata, vectors, and quality; then route traffic to the new generation.
- Clean up old generation when readers finish.

Generations enable rollback and pre-cutover verification. They can be represented by separate indexes, aliases, or version fields depending on scale.

### 10.5. Full Index Rebuild and Alias Swap

When changing models or dimensions, creating a new index is safe and easy to roll back:

```mermaid
flowchart TD
    A["knowledge-chunks-v1 serving"] --> B["Create knowledge-chunks-v2"]
    B --> C["Re-chunk / re-embed corpus"]
    C --> D["Verify counts, mapping, sample retrieval"]
    D --> E["Atomic alias swap"]
    E --> F["Read traffic moves to v2"]
    F --> G["Keep v1 during rollback window"]
    G --> H["Delete v1 after retention expires"]
```

An alias swap switches target indexes in a single cluster-state operation:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "knowledge-chunks-v1",
        "alias": "knowledge-chunks-read"
      }
    },
    {
      "add": {
        "index": "knowledge-chunks-v2",
        "alias": "knowledge-chunks-read"
      }
    }
  ]
}
```

If the alias does not exist yet, adjust the request to match actual state. Alias operations require appropriate permissions. Do not delete the old index immediately after cutover; keep it for a defined rollback window.

### 10.6. Synchronizing Writes During Rebuilds

If sources keep changing during a full corpus rebuild, the initial snapshot quickly goes stale. You need a sync strategy:
- Briefly pause updates if business permits.
- Record a change log/events from snapshot timestamp and replay into the new index.
- Dual-write to old and new indexes during transition with retry/reconciliation mechanisms.
- Take a snapshot, rebuild, replay accrued events, verify, and cut over.

Do not rely on a one-off source export without change capture if the system receives continuous updates.

## 11. Error Handling and Consistency

### 11.1. Embedding Is an Asynchronous Task

Generating embeddings can call external model services, take time, and hit rate limits. Do not block document update requests waiting for hundreds of chunks to embed unless business requires immediate synchronous behavior.

An asynchronous pipeline can include source change events, extraction/chunking jobs, embedding batch queues, bulk indexing, validation, activation, and cleanup.

### 11.2. Retries and Dead-Letter Queues

Retry transient errors:
- Timeouts.
- Rate limits.
- Connection errors.
- Provider temporarily unavailable.

Do not retry infinitely on permanent errors:
- Input exceeds token limit.
- Mapping dimension mismatch.
- Unparseable data.
- Model does not exist or unauthorized.

Record chunk ID, source version, model version, attempt count, and last error. Route unrecoverable tasks to a dead-letter queue for investigation.

### 11.3. Batching and Concurrency

Batch embedding reduces overhead, yet oversized batches can exceed token/request limits or increase latency. Tune chunks per batch, total tokens per batch, concurrency against provider quotas, retry delay/backoff, and queue limits to avoid unbounded backlogs.

Monitor cost per source and model to catch an anomalous document generating thousands of chunks.

### 11.4. Bulk Indexing Errors

The Bulk API can return HTTP 200 while individual items fail. Always inspect `errors` and each `items[]` entry.

Mark a source active only when:
- All expected chunks indexed successfully.
- Every chunk has a vector with matching dimensions.
- Source/version/chunker/model metadata is correct.
- Actual chunk count matches the manifest.
- Errors have been retried or explicitly accounted for.

### 11.5. Concurrent Updates

Two jobs may process the same source concurrently. If an older job finishes after a newer job, it can overwrite the manifest or activate a stale version.

Solutions:
- Use monotonically increasing source versions or revisions from the source system.
- Activate only if the job's version is still the latest version.
- Use optimistic concurrency control when updating manifests.
- Lock by source ID or serialize jobs per partition.
- Clean up inactive generations after confirming no active readers remain.

### 11.6. Source Deletion

When a document is deleted or access is revoked:
1. Mark the source deleted/disabled immediately in the registry.
2. Ensure retrieval filters exclude that source.
3. Delete associated chunks.
4. Invalidate related caches and copies if any.
5. Record an audit event.

If physical deletion is asynchronous, marking disabled must be fast enough so the document immediately stops appearing in search results.

## 12. Practice: Indexing Sources and Chunks

The lab uses Kibana Dev Tools Console. Create two separate indexes:
- es-lab-sources-007: source metadata.
- es-lab-chunks-007: document passages with illustrative vectors.

Check before creating:

```http
HEAD /es-lab-sources-007
HEAD /es-lab-chunks-007
```

If an index already exists, choose new names and replace them consistently across all requests. Never delete or overwrite indexes containing other data.

### 12.1. Create the Source Index

```http
PUT /es-lab-sources-007
{
  "mappings": {
    "properties": {
      "source_id": { "type": "keyword" },
      "source_version": { "type": "keyword" },
      "source_hash": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": { "keyword": { "type": "keyword" } }
      },
      "source_uri": { "type": "keyword", "index": false },
      "source_type": { "type": "keyword" },
      "language": { "type": "keyword" },
      "access_groups": { "type": "keyword" },
      "chunker_version": { "type": "keyword" },
      "embedding_model": { "type": "keyword" },
      "chunk_count": { "type": "integer" },
      "status": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
```

In this example, source_uri is unindexed to avoid searching by URL. The backend still manages source paths; depending on needs, they can live in a separate registry or use an appropriate mapping.

### 12.2. Create the Chunk Index

```http
PUT /es-lab-chunks-007
{
  "mappings": {
    "properties": {
      "source_id": { "type": "keyword" },
      "source_version": { "type": "keyword" },
      "chunk_index": { "type": "integer" },
      "title": { "type": "text" },
      "heading_path": { "type": "keyword" },
      "text": { "type": "text" },
      "embedding_text": { "type": "text", "index": false },
      "content_hash": { "type": "keyword" },
      "chunker_version": { "type": "keyword" },
      "embedding_model": { "type": "keyword" },
      "access_groups": { "type": "keyword" },
      "page_start": { "type": "integer" },
      "page_end": { "type": "integer" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

Dimensionality 3 is only for fixture readability. Production must use the actual dimensions of the embedding model.

### 12.3. Create Source Metadata

```http
PUT /es-lab-sources-007/_doc/manual-42
{
  "source_id": "manual-42",
  "source_version": "v1",
  "source_hash": "sha256-source-v1",
  "title": "Elasticsearch Operations Manual",
  "source_uri": "s3://knowledge/manual-42-v1.pdf",
  "source_type": "pdf",
  "language": "vi",
  "access_groups": ["engineering"],
  "chunker_version": "heading-token-v1",
  "embedding_model": "demo-embedding-3d",
  "chunk_count": 3,
  "status": "processing",
  "updated_at": "2026-11-29T08:00:00Z"
}
```

URI and hash are mock values. In real systems, use backend-managed URIs and hashes computed from actual content.

### 12.4. Index Three Chunks with Deterministic IDs

The data below illustrates one source with three passages. Vectors are mock numbers solely to verify mappings and indexing flows.

```http
POST /es-lab-chunks-007/_bulk
{"index":{"_id":"manual-42:v1:000"}}
{"source_id":"manual-42","source_version":"v1","chunk_index":0,"title":"Elasticsearch Operations Manual","heading_path":["Cluster","Installation"],"text":"Cài đặt cluster Elasticsearch và kiểm tra trạng thái node trước khi đưa dịch vụ vào sử dụng.","embedding_text":"Cluster > Installation\nCài đặt cluster Elasticsearch và kiểm tra trạng thái node trước khi đưa dịch vụ vào sử dụng.","content_hash":"sha256-c0-v1","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering"],"page_start":1,"page_end":1,"embedding":[0.12,0.21,0.31]}
{"index":{"_id":"manual-42:v1:001"}}
{"source_id":"manual-42","source_version":"v1","chunk_index":1,"title":"Elasticsearch Operations Manual","heading_path":["Cluster","Snapshots"],"text":"Tạo snapshot repository, lập lịch snapshot và kiểm tra trạng thái snapshot trước khi restore.","embedding_text":"Cluster > Snapshots\nTạo snapshot repository, lập lịch snapshot và kiểm tra trạng thái snapshot trước khi restore.","content_hash":"sha256-c1-v1","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering"],"page_start":2,"page_end":2,"embedding":[0.22,0.18,0.41]}
{"index":{"_id":"manual-42:v1:002"}}
{"source_id":"manual-42","source_version":"v1","chunk_index":2,"title":"Elasticsearch Operations Manual","heading_path":["Security","Access control"],"text":"Phân quyền người dùng theo role và chỉ cấp quyền index cần thiết cho từng service.","embedding_text":"Security > Access control\nPhân quyền người dùng theo role và chỉ cấp quyền index cần thiết cho từng service.","content_hash":"sha256-c2-v1","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering","security"],"page_start":3,"page_end":3,"embedding":[0.31,0.14,0.25]}
```

Verify errors: false and every bulk item. If any item fails, fix it before transitioning the source to active status.

### 12.5. Refresh and Check Counts

```http
POST /es-lab-sources-007/_refresh
POST /es-lab-chunks-007/_refresh

GET /es-lab-sources-007/_count
GET /es-lab-chunks-007/_count
```

Expected:
- Source index: 1 document.
- Chunk index: 3 documents.
- Every chunk has source_id=manual-42 and source_version=v1.

Only after confirming all three chunks and zero bulk errors should you transition the source to active:

```http
POST /es-lab-sources-007/_update/manual-42
{
  "doc": {
    "status": "active"
  }
}
```

### 12.6. Find All Chunks of a Source

```http
GET /es-lab-chunks-007/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "term": { "source_id": "manual-42" } },
        { "term": { "source_version": "v1" } }
      ]
    }
  },
  "sort": [
    { "chunk_index": "asc" }
  ]
}
```

Results must return chunks 0, 1, 2 in order. The application can use source_id to fetch source metadata and page_start/heading_path to build citations.

### 12.7. Filtering by Access Permissions

A retrieval query must enforce ACL filters on chunk documents:

```http
GET /es-lab-chunks-007/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "term": { "source_id": "manual-42" } },
        { "term": { "access_groups": "engineering" } }
      ]
    }
  }
}
```

In production, access groups must be determined from the authenticated identity in the backend. Never accept arbitrary access_groups values from the client as authoritative permissions.

### 12.8. Updating Source to v2

Suppose the document is edited: the installation section is updated, the snapshot section is unchanged, and security content is expanded. To simplify the lab, create three new chunks for version v2 with new IDs.

First index v2 chunks:

```http
POST /es-lab-chunks-007/_bulk
{"index":{"_id":"manual-42:v2:000"}}
{"source_id":"manual-42","source_version":"v2","chunk_index":0,"title":"Elasticsearch Operations Manual","heading_path":["Cluster","Installation"],"text":"Cài đặt cluster Elasticsearch, cấu hình discovery và xác minh health của node trước khi mở traffic.","embedding_text":"Cluster > Installation\nCài đặt cluster Elasticsearch, cấu hình discovery và xác minh health của node trước khi mở traffic.","content_hash":"sha256-c0-v2","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering"],"page_start":1,"page_end":1,"embedding":[0.13,0.23,0.33]}
{"index":{"_id":"manual-42:v2:001"}}
{"source_id":"manual-42","source_version":"v2","chunk_index":1,"title":"Elasticsearch Operations Manual","heading_path":["Cluster","Snapshots"],"text":"Tạo snapshot repository, lập lịch snapshot, kiểm tra trạng thái và thử restore trên môi trường xác minh.","embedding_text":"Cluster > Snapshots\nTạo snapshot repository, lập lịch snapshot, kiểm tra trạng thái và thử restore trên môi trường xác minh.","content_hash":"sha256-c1-v2","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering"],"page_start":2,"page_end":2,"embedding":[0.24,0.19,0.42]}
{"index":{"_id":"manual-42:v2:002"}}
{"source_id":"manual-42","source_version":"v2","chunk_index":2,"title":"Elasticsearch Operations Manual","heading_path":["Security","Access control"],"text":"Phân quyền theo role, nguyên tắc least privilege và rà soát quyền index của từng service.","embedding_text":"Security > Access control\nPhân quyền theo role, nguyên tắc least privilege và rà soát quyền index của từng service.","content_hash":"sha256-c2-v2","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering","security"],"page_start":3,"page_end":3,"embedding":[0.32,0.15,0.27]}
```

Refresh and verify v2 has all three chunks before activation:

```http
POST /es-lab-chunks-007/_refresh
GET /es-lab-chunks-007/_count
```

Total chunks temporarily equal 6: three v1 chunks and three v2 chunks. This is an intentional transitional state.

### 12.9. Switching the Source Manifest to v2

After verifying v2 chunks, update the source record:

```http
POST /es-lab-sources-007/_update/manual-42
{
  "doc": {
    "source_version": "v2",
    "source_hash": "sha256-source-v2",
    "chunk_count": 3,
    "status": "active",
    "updated_at": "2026-11-29T09:00:00Z"
  }
}
```

In the application, read the active source_version from the manifest and add the source_version=v2 condition when querying this source. For corpus-wide queries, an efficient active-version management strategy is needed; a source document does not automatically join into every vector query.

### 12.10. Deleting Old Version After Cutover

When no requests need v1 anymore:

```http
POST /es-lab-chunks-007/_delete_by_query
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "source_id": "manual-42" } },
        { "term": { "source_version": "v1" } }
      ]
    }
  }
}
```

Refresh and recount:

```http
POST /es-lab-chunks-007/_refresh
GET /es-lab-chunks-007/_count
```

Expected chunk count returns to 3; all three remaining chunks belong to v2. If the count differs from 3, check bulk errors, delete-by-query response, and version filters.

### 12.11. Creating a Read Alias for the Chunk Index

In production, applications can read through an alias instead of a physical index name:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "es-lab-chunks-007",
        "alias": "knowledge-chunks-read"
      }
    }
  ]
}
```

Then query the alias:

```http
GET /knowledge-chunks-read/_count
```

Aliases allow changing physical indexes without renaming in every client. For full re-embedding, create a new index generation, ingest and verify, then swap the alias in a single remove/add request.

## 13. Organizing Full Re-Embedding

### 13.1. When Is a Full Rebuild Needed?

Full re-embedding is usually required when switching to a new embedding model, incompatible model revision change, dimension change, similarity/indexing strategy change, major chunker change, or preprocessing/embedding template change across the whole corpus.

If editing only a single source, incremental updates are usually cheaper.

### 13.2. Creating a New Index Generation

Example:
- knowledge-chunks-v1: old model, 768 dimensions.
- knowledge-chunks-v2: new model, 1024 dimensions.

Create a new mapping with the right dimensions. Do not attempt to index 1024-dimensional vectors into a 768-dimensional field.

### 13.3. Rebuild and Verification

Before cutover:
- Count processed sources and generated chunks.
- Check embedding and bulk indexing errors.
- Verify dimensions on samples.
- Compare retrieval on an evaluation query set.
- Verify ACL, language, and tenant filters.
- Check latency, memory, and storage size.
- Confirm latest source versions have been replayed.

### 13.4. Alias Cutover and Rollback

Aliases switch readers to the new index via a metadata operation. Keep the old index during a rollback window; if issues arise, switch the alias back to the old index.

Alias cutover does not automatically solve dual-writes. Handle events occurring during rebuild and ensure post-cutover write targets update properly.

### 13.5. Cleaning Up Old Indexes

Delete old indexes only after the rollback window closes, no readers still use the old index, appropriate snapshots/backups are confirmed if required, quality on the new index is stable, and sync/alias jobs are verified.

## 14. Chunk and Embedding Quality

### 14.1. Evaluate Retrieval, Not Just Indexing

Successful indexing does not prove good chunking. You need a question set with relevance labels or expected results.

Measure:
- Recall@k: are relevant chunks found in top-k?
- Precision@k: how many top-k results are actually relevant?
- MRR: position of the first relevant result.
- NDCG: ordering quality with graded relevance.
- Citation accuracy: are source/page/section accurate?
- Context completeness: do chunks contain enough information to answer?

### 14.2. Error Analysis by Chunk Boundary

When queries fail to find answers:
- Check if the parser missed content.
- Did the answer sit across a boundary between two chunks?
- Did the chunk lack heading/context?
- Is chunk size too small or too large?
- Is overlap enough to preserve context?
- Were wrong source versions or ACLs filtered?
- Does the embedding model fit the language/domain?

Do not switch models immediately if the root cause is extraction or chunk boundaries.

### 14.3. Duplicate Chunks

Overlap creating near-duplicate passages is normal to a degree. Too many duplicates, however, can crowd top-k with adjacent chunks holding identical content.

You can reduce overlap, dedupe exact content hashes, cap chunks per source in top-k, group results by source before selecting context, or expand chunks post-retrieval instead of indexing overly large passages.

### 14.4. Reranking and Neighbor Expansion

A RAG pipeline can:
1. Retrieve top-k chunks via vector/hybrid search.
2. Deduplicate and limit chunks per source.
3. Rerank with a dedicated model if needed.
4. Fetch neighbor chunks or the full section.
5. Pass context and citations into the prompt.

Good chunking makes retrieval effective; neighbor expansion restores narrative flow when an answer spans multiple chunks.

## 15. Security and Data Lifecycle

### 15.1. ACLs Must Follow Every Chunk

If a source is readable only by group A, all chunks of that source must carry matching ACLs. When permissions change, update every chunk or have a filtering mechanism preventing stale chunks from being returned.

Do not fetch vector results and check permissions only in the frontend. Permissions must be enforced in backend queries before content enters a prompt or is returned to clients.

### 15.2. Deletion and Retention

Deleting a source may entail cleaning up chunk documents, vector data, retrieval caches, copies in old index generations, pending embedding jobs, and related exports/index summaries.

Use a tombstone/status to block retrieval immediately, then purge data per retention policies. Maintain an audit trail recording which sources were deleted and which jobs processed them.

### 15.3. Source URIs and Access Permissions

Do not store temporary public URLs or long-lived signed URLs inside chunks unless necessary. Store stable source keys; the backend checks permissions and generates appropriate access links.

### 15.4. Personal Data in Embeddings

Embeddings are not anonymized data. Do not feed sensitive information into embedding inputs unless permitted by data policy. Apply masking/redaction before embedding if required by business rules, while keeping clear rules so citations do not leak redacted content.

## 16. Performance and Cost

### 16.1. Chunk Count Drives Cost

If a document has N tokens, chunk size C, and overlap O, chunk count grows roughly inversely with useful tokens per chunk (C - O). Larger overlap increases chunk count.

More chunks increase embedding API calls, vector counts and graph/index structures, metadata storage, bulk indexing/refresh time, and query/merge costs.

### 16.2. Estimating Vector Storage

One float32 vector with D dimensions takes roughly D × 4 bytes for raw values alone, excluding HNSW graphs, metadata, segments, replicas, and other overhead.

Example for 1 million 768-dimensional vectors:
- Raw vectors roughly 1,000,000 × 768 × 4 bytes.
- Actual disk/heap footprint can be significantly higher due to ANN structures and replicas.

This is a rough budgeting estimate; benchmark on real mappings, versions, and hardware.

### 16.3. Optimizing the Indexing Pipeline

- Batch embeddings within token/request limits.
- Use the Bulk API for multiple chunks.
- Limit refreshes during large ingests.
- Size shard counts for storage and concurrency.
- Keep metadata lean.
- Avoid indexing fields not needed for search/sort/aggregation.
- Monitor merges, disk watermarks, and heap.
- Throttle re-embedding jobs so they do not contend with search traffic.

### 16.4. Separating Workloads

For large corpora, you can separate the source registry, chunk/vector index, raw object storage, embedding job queue, and evaluation dataset/metrics.

Separating workloads allows independent scaling, though it requires managing consistency and observability across components.

## 17. Common Errors and Diagnostics

| Symptom | Possible cause | Resolution |
|---|---|---|
| Embedding request rejected | Chunk exceeds token limit | Count tokens with model's tokenizer and re-split |
| Retrieval misses answers | Chunks too large/small or boundaries cut ideas | Inspect chunks and try another strategy |
| Results lack citations | Missing source_id/page/heading metadata | Add provenance to chunks |
| Old chunks still appear after updates | Failed to delete old version or stale chunks | Filter active version and clean up by source/version |
| Document shrunk yet trailing chunks remain | Only overwrote existing IDs | Delete leftover old chunks or use new generation |
| Vector dimension mismatch | Mapping and model dimensions disagree | Create matching index/mapping or re-embed |
| Vectors from two models mixed | Missing model version metadata | Separate indexes/fields or filter model generation |
| Source active before all chunks arrive | Activated too early | Update manifest only after validation |
| Job retry creates duplicates | Non-deterministic IDs | Use deterministic IDs and idempotent operations |
| Old job overwrites newer source | Concurrent updates lack version guard | Serialize by source or use optimistic concurrency |
| Stale ACLs on chunks | Source permissions changed without updating chunks | Sync ACLs and filter in backend |
| New index misses events during rebuild | No change capture during rebuild window | Replay change log before cutover |
| Alias swap causes read errors | New index unverified or incompatible mapping | Validate before cutover, retain rollback |
| Heap/disk grows rapidly | Chunks too small, huge overlap, or excessive metadata | Tune chunking and mappings |
| Wrong page numbers in citations | Offset/page mapping lost during normalization | Keep provenance from extractor and verify offsets |
| Duplicate top-k results | Large overlap or similar adjacent chunks | Dedupe, diversify by source, and reduce overlap |

### Pre-Production Checklist for Chunking/Embedding

```text
[ ] Does the chunker use a tokenizer matching the embedding model?
[ ] Are heading/paragraph/table/code boundaries preserved appropriately?
[ ] Have chunk size and overlap been benchmarked?
[ ] Is embedding input stored/hashed separately from display text?
[ ] Does every chunk have source_id and source_version?
[ ] Are page/heading/offset fields present for citations?
[ ] Are chunk IDs deterministic and retries idempotent?
[ ] Are model, revision, dimensions, and chunker version stored?
[ ] Are ACLs denormalized and filtered in the backend?
[ ] Do updates clean up leftover chunks when a source shrinks?
[ ] Is a source marked active only after all chunks and valid vectors succeed?
[ ] Are retries/backoff/dead-letter handling in place for embedding failures?
[ ] Is there a version guard for concurrent updates?
[ ] Does full rebuild include change capture/replay and alias rollback?
[ ] Have Recall@k, MRR, and citation accuracy been evaluated?
[ ] Have vector storage, heap, disk, and refresh been benchmarked?
[ ] Does source deletion cover chunks, caches, and pending jobs?
```

## 18. Java / Spring Data Elasticsearch Integration

In Java applications, separate the source processing pipeline from online search requests. The Search API should only retrieve ready chunks; an ingestion worker handles extraction, chunking, embedding, and indexing.

A component layout might include:
- SourceIngestionService: receives source events, manages source versions and states.
- DocumentExtractor: extracts text/structure from PDF, HTML, DOCX, or Markdown.
- TextNormalizer: normalizes whitespace, Unicode, and removes unnecessary content.
- ChunkingStrategy: produces chunks with heading/offset metadata.
- EmbeddingClient: invokes the embedding model in batches.
- ChunkRepository: bulk indexes, searches, and deletes chunks by source/version.
- SourceRepository: manages source manifests, active versions, and ACLs.
- ReembeddingJob: rebuilds per model/chunker generation.
- RetrievalService: performs vector/hybrid retrieval and fetches provenance.

### 18.1. Chunk DTO

A DTO can contain:
- chunkId
- sourceId
- sourceVersion
- chunkIndex
- title
- headingPath
- text
- embeddingText
- contentHash
- chunkerVersion
- embeddingModel
- embeddingDimensions
- pageStart, pageEnd
- charStart, charEnd
- accessGroups
- embedding

Do not force the domain DTO to mirror the Elasticsearch mapping identically. You can use a separate document model for persistence and a domain model for ingestion/retrieval.

### 18.2. Batch Embedding Invocation

Pseudo flow:

```java
List<ChunkDraft> drafts = chunker.split(sourceDocument);

List<EmbeddingInput> inputs = drafts.stream()
    .map(draft -> new EmbeddingInput(
        draft.embeddingText(),
        draft.contentHash()))
    .toList();

List<EmbeddingResult> vectors = embeddingClient.embedBatch(inputs);

List<ChunkDocument> documents = combine(
    sourceVersion,
    drafts,
    vectors,
    chunkerVersion,
    embeddingModelVersion);

chunkRepository.bulkIndex(documents);
```

This is pseudocode illustrating processing order; adjust class/method names to your actual implementation. Before assembling vectors, verify that the result count matches the input count and check dimensions of each vector.

### 18.3. Tracking Source Status

The source manifest can track statuses:
- pending: event just received.
- extracting: currently extracting.
- chunking: currently chunking.
- embedding: calling model.
- indexing: writing chunks.
- active: version ready for retrieval.
- failed: processing failed.
- deleted: source revoked.

Do not transition to active before completing validation. If an error occurs mid-way, keep the old version active until the new version is ready if business requires continuity.

### 18.4. Spring Data Elasticsearch and Java API Client

Spring Data Elasticsearch provides repositories/operations for document actions and search; builder APIs vary across versions. For newer vector fields and queries, native queries or the Elasticsearch Java API Client may be needed depending on version.

Recommended practices:
- Pin a Spring Data version compatible with your Elasticsearch cluster.
- Verify the actual mapping after index creation.
- Use bulk operations for chunk batches.
- Handle item-level bulk errors.
- Do not assume repository `saveAll` manages embedding lifecycle automatically.
- Write integration tests against a compatible Elasticsearch version.
- Keep chunking/model invocation logic in the service layer rather than hiding it in hard-to-control entity callbacks.

### 18.5. Required Integration Tests

- New source creates the expected chunk count.
- Re-running the same source version produces no duplicates.
- Content changes update chunks/hashes and vectors.
- Shrinking source leaves no leftover chunks.
- New model version/dimensions cannot be written into old mappings.
- Older jobs cannot overwrite newer versions.
- ACL updates propagate to all chunks.
- Deleting a source removes its chunks from retrieval.
- Partial bulk failures do not activate the source.
- Alias cutover can be rolled back.
- Citations return accurate source, page, and heading.

## 19. Self-Check Questions

1. Why must documents be split before generating embeddings?
2. How does fixed-size chunking differ from structure-aware chunking?
3. Why must chunk size be measured in tokens?
4. What does overlap help with and what costs does it add?
5. When should heading paths be preserved in embedding inputs?
6. Why do tables need headers repeated when split across multiple chunks?
7. How do Source records and Chunk records differ in responsibility?
8. Why must ACL metadata be denormalized onto chunks?
9. Is parent-child join the default choice for chunk retrieval?
10. Why must embedding model and dimensions be stored?
11. What changes cause embeddings to become stale?
12. How does source_version differ from content_hash?
13. Why must chunk IDs be deterministic?
14. What happens if a document shrinks from 10 chunks to 7 without deleting old chunks?
15. What trade-offs exist between delete-then-insert and insert-then-delete?
16. What does the source manifest active version accomplish and what are its limits?
17. Why does changing dimensions usually require a new index?
18. Why is change capture/replay needed when rebuilding a corpus?
19. Why is a bulk HTTP 200 not enough to mark a source active?
20. Which metrics should be evaluated to verify chunking effectiveness?

**Guiding answers:**

1. So each vector represents a focused content unit and stays within token limits.
2. Fixed-size uses length; structure-aware preserves heading/paragraph/table/code boundaries.
3. Models limit inputs by tokens, not character counts.
4. Preserves boundary context; increases chunk count, vectors, and duplicates.
5. When a passage would become ambiguous if separated from its containing section.
6. So each table chunk still conveys column meanings.
7. Source holds metadata/version/URI/status; chunk holds text/vector/position for retrieval.
8. Because vector queries on the chunk index do not automatically join the source index.
9. No; independent chunks + source_id and denormalized metadata are usually simpler.
10. To know which model space a vector belongs to and avoid incompatible comparisons.
11. Content, chunker, preprocessing, embedding template, or model/revision changes.
12. Version identifies a release; hash identifies content under a defined representation.
13. For idempotent retries, overwriting exact chunks, and scoped version deletion.
14. Chunks 7–9 still remain and can return outdated content.
15. Delete-first creates availability gaps; insert-first creates a duplicate window requiring version filters.
16. Identifies the served version; corpus-wide vector queries need an efficient mechanism to enforce active versions.
17. Vector fields have fixed mapped dimensions, and new models may produce different dimensions.
18. To avoid losing source updates occurring while rebuilding.
19. Bulk can contain item-level errors despite HTTP success; inspect every item.
20. Recall@k, Precision@k, MRR, NDCG, citation accuracy, context completeness, and cost.

## 20. Key Takeaways

**Chunking defines the unit of content vector search can find; provenance traces results back to the right source; versioning and update strategies keep embeddings synchronized with documents.** Split by structure when headings/tables/code exist, use token budgets rather than characters, and tune overlap experimentally. Every chunk should carry source ID, source version, position, hash, chunker version, and embedding model metadata.

For small edits, process incrementally by source/version and regenerate vectors only when embedding inputs change. For new models or dimensions, create a new index generation, re-embed, verify, and swap aliases; keep a rollback path and replay events accrued during rebuild. In Java/Spring Data Elasticsearch, decouple ingestion workers from retrieval requests, inspect bulk item-level errors, activate sources only after validation, and always enforce ACLs on chunks before feeding content into context.
