# Testing the ETL Pipeline, Metadata, and Chunk Identity

In a RAG system built with Spring AI, search quality depends directly on the data ingested into `VectorStore`. A poor answer can originate from a parser dropping content, a splitter breaking context at the wrong place, lost metadata, IDs changing on every run, or stale chunks remaining in the vector store. Therefore, testing must cover the entire path from source documents to stored and retrieved chunks.

This lesson focuses on three interconnected parts:

- **ETL (Extract, Transform, Load):** reading documents, normalizing, splitting into chunks, enriching data, and loading into the vector store.
- **Metadata:** information enabling source traceability, result filtering, and access-boundary enforcement.
- **Chunk identity:** stable IDs for updating, deleting, preventing duplicate ingestion, and tracking individual chunks across processing runs.

The examples use common Spring AI types such as `Document`, `TokenTextSplitter`, and `VectorStore`. Constructor signatures or `VectorStore` initialization patterns may vary across Spring AI versions and backends; use the APIs corresponding to the version declared in your project.

## 1. Identifying the Data Flow and Contracts to Protect

An ingestion pipeline typically consists of the following steps:

```mermaid
flowchart LR
    A["Source documents"] --> B["Extract: read and parse"]
    B --> C["Transform: normalize"]
    C --> D["Split: divide into chunks"]
    D --> E["Metadata and ID"]
    E --> F["Embedding"]
    F --> G["Load: VectorStore"]
    G --> H["Similarity search"]
```

Each step should have testable inputs, outputs, and failure behavior. For example, a parser takes a PDF file and returns text along with page information; normalization strips extra whitespace without losing Vietnamese diacritics; the splitter produces chunks of appropriate size; metadata enrichment preserves `source_id` and `tenant_id`; and ID generation produces the same result when reprocessing the same document version.

| Step | Contract to Test | Common Bugs |
|---|---|---|
| Extract | Read the right source, recognize format, handle malformed documents per policy | Parser drops pages, uses wrong encoding, silently returns empty content |
| Transform | Controlled normalization, preserving meaningful content and order | Stripping diacritics, merging unrelated paragraphs, removing symbols in source code |
| Split | Size and overlap stay within limits; chunks preserve sufficient context | Splitting mid-sentence or mid-table, dropping content, creating empty chunks |
| Metadata | Required fields present, correct types, and accurate source attribution | Losing `tenant_id`, wrong `source_id`, metadata overwritten |
| Identity | Stable IDs, unique within the designed scope | Generating a new UUID on every run, ID collisions across two sources |
| Load | Writing, updating, and deleting the exact set of chunks | Duplicate ingestion, leftover stale chunks, partial write reported as success |
| Retrieval | Filters and returned data match the contract | Cross-tenant data leakage, missing metadata, retrieving outdated content |

Define invariants clearly before writing tests. A practical set of invariants might include:

1. Every stored chunk has non-blank content and belongs to the right source document.
2. Chunks from the same document share the same `source_id`, `tenant_id`, and source version.
3. `chunk_index` reflects chunk generation order and has no duplicates within a single ingest run.
4. IDs do not change when the same input is reprocessed under the same splitting policy.
5. When a document is modified or deleted, stale chunks are handled according to the chosen update policy.
6. A tenant's query can only receive chunks that the tenant is authorized to read.

## 2. Layering Tests

You do not need to call a real embedding model in every test. Layer tests by scope to quickly pinpoint where failures occur.

| Layer | Component | How to Test | Goal |
|---|---|---|---|
| Unit | Normalization, metadata mapper, ID generator, splitting rules | JUnit, AssertJ; fixed input data | Quickly verify rules and edge cases |
| Component | Pipeline from source `Document` to list of write-ready `Document`s | Mock or fake external dependencies | Verify data is preserved as it flows through steps |
| Integration | `VectorStore`, embedding adapter, and database | Testcontainers or isolated test environment | Verify schema, metadata types, filters, `add`, `search`, and `delete` |
| End-to-end | Ingest documents then query through the application flow | Sample data and fixed embeddings or staging environment | Confirm user-visible behavior |

Unit tests should make up the majority because they run fast and pinpoint failures accurately. Integration tests confirm contracts against the real backend. End-to-end tests only need a few representative scenarios, such as a document being ingested, found by a relevant question, and excluded from another tenant's results.

## 3. Preparing Representative Fixtures

Fixtures are controlled sample data so tests run reproducibly. Avoid using only a single short, clean, perfectly structured paragraph. Create a small set reflecting the kinds of documents the system actually processes:

- Vietnamese text with diacritics, Unicode characters, quotation marks, and punctuation.
- Long documents with headings, subheadings, lists, and repeated footers.
- Tables with column headers, multiple rows, and cells with long content.
- Code blocks with braces, indentation, and special character sequences.
- Empty documents, whitespace-only documents, or files containing unextractable pages.
- Two documents with identical content but different `source_id` or `tenant_id`.
- A document that is updated, shortened, or deleted after the initial ingest.

Each fixture should have expected outcomes at the needed granularity: number of documents produced, key content landmarks that must remain, required metadata, and error-handling policy. For PDF or HTML files, store small fixtures in test resources so tests do not depend on files downloaded from the Internet.

Example creating an input `Document` with Spring AI:

```java
Document source = Document.builder()
    .id("handbook-42")
    .text("Service deployment procedure ...")
    .metadata(Map.of(
        "source_id", "handbook-42",
        "tenant_id", "tenant-a",
        "source_version", "v3",
        "source_type", "handbook"
    ))
    .build();
```

Keep fixtures independent of external embedding services. When testing vector calculations, use fake embeddings with deterministic results; reserve a separate smoke-test group for the real provider if the project needs to verify connection configuration.

## 4. Testing Extract and Transform

### 4.1. Verifying parsing results

For each source type, check both the content and the structural information required by downstream steps. A PDF parser may return text per page; an HTML parser may need to preserve headings and links; a source-code parser needs to preserve meaningful line breaks.

Cases that should have dedicated tests:

- Valid files return expected content in the right order.
- Unsupported file formats fail with a clear error.
- Corrupted or unreadable files follow the retry, skip, or dead-letter policy.
- Files with no meaningful content do not produce empty chunks for embedding.
- An error in one document does not cause other documents in the batch to be lost, if the pipeline is designed to process each document independently.

Do not only assert that `result` is not `null`. Check key phrases or content landmarks, page counts, or source types when those are part of the contract. If the parser may vary whitespace or delimiters, compare content after normalizing under documented rules rather than performing brittle raw-string comparisons.

### 4.2. Verifying normalization

Normalization must be deterministic: the same input and configuration must produce the same output. Common transformations include normalizing line endings, trimming extra leading/trailing whitespace, stripping recognized headers/footers, and converting invalid characters to supported forms.

Do not apply blanket rules like deleting all punctuation or collapsing all whitespace. Those operations can break source code, tables, paths, clause numbers, or sentence structure. Write tests proving meaningful characters survive normalization.

For example, with Vietnamese text, tests should detect accidental stripping of diacritics from strings like `bảo mật` or `bảo mật dữ liệu`. With source code, tests should ensure `{}`, `()`, quotes, and meaningful indentation are preserved. With tables, tests should verify how column boundaries are represented so models still understand cell-to-header relationships.

## 5. Testing Chunk Splitting

Spring AI provides `TokenTextSplitter` to split `Document` instances into chunks according to token limits and related settings. Exact constructors and parameters should be checked against your project's Spring AI version. Whether using a built-in splitter or a custom one, test the output contract rather than just the chunk count.

Quick check example with the splitter:

```java
TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> chunks = splitter.split(List.of(source));

assertThat(chunks).isNotEmpty();
assertThat(chunks).allSatisfy(chunk -> {
    assertThat(chunk.getText()).isNotBlank();
    assertThat(chunk.getMetadata()).containsEntry("source_id", "handbook-42");
});
```

This snippet is only a starting point. Add assertions matching the application's chunking policy:

**Size limits.** If configured by tokens, verify using the same tokenizer or the same splitter. Character length does not equal token count, especially for Vietnamese text, source code, and symbol-heavy content. Check chunks from the beginning, middle, and end of the document.

**Overlap.** When chunks overlap, verify that enough context is retained to understand boundary sentences. Too little overlap loses references; too much overlap increases embedding costs and creates near-duplicate results. Pick a few sentences straddling chunk boundaries to verify behavior.

**Coverage and ordering.** Key points from the document must appear in at least one chunk. Verify chunk ordering matches the source document and detect duplicate chunks beyond the expected overlap. For splitters whose boundary placement may change across versions, prefer asserting content invariants rather than hardcoding the exact full output strings.

**Edge cases.** Test empty documents, documents shorter than the limit, long documents, unusually long single words or lines, Unicode characters, tables, and source code. Explicitly verify whether the pipeline skips, errors, or emits a single chunk for each case.

**Metadata after splitting.** Many splitters copy metadata from the source `Document` to chunks, but the application still needs to test this. In particular, never assume all custom metadata is preserved when switching splitters or upgrading libraries.

## 6. Testing Metadata

Metadata describes a chunk's origin and context. It is commonly used to filter by tenant, document type, version, access permissions, or position within a document. Incorrect metadata can cause wrong search results or leak data across user groups.

A reference set of fields:

| Field | Meaning | Test Rule |
|---|---|---|
| `source_id` | Source document identifier | Non-empty; all chunks of the same document share the same value |
| `tenant_id` | Data ownership scope | Mandatory in multi-tenant systems; must not be lost during splitting |
| `source_version` | Source version or revision | Changes when source content is updated |
| `chunk_index` | Chunk position within the document | Integer, follows a consistent starting convention, and has no duplicates |
| `chunk_count` | Total chunks in this version | Matches actual chunk count after splitting |
| `source_type` | Source kind such as PDF, HTML, or handbook | Within the set of values supported by the application |
| `page_number` / `section` | Location within the document | Accurate when the parser supplies that information |
| `content_hash` | Fingerprint of normalized content | Changes when chunk content changes |
| `chunker_version` | Chunking policy version | Changes when algorithm or config changes affect output |

Not every vector backend supports the same metadata types or filter expressions. Standardize data types and field names before writing. For instance, `chunk_index` should always be an integer; never write string `"2"` sometimes and number `2` other times. Store only fields the application actually needs for filtering, display, or traceability. Avoid putting entire parser objects, sensitive content, or binary data into metadata.

Metadata tests should verify:

1. Required fields are present and non-empty.
2. Values are mapped from the right source document, not leaked from a previous document in the batch.
3. Source metadata survives splitting; chunk-specific metadata like `chunk_index` is added properly.
4. Override rules are enforced: system-controlled data such as `tenant_id` cannot be overwritten by uploader-supplied metadata.
5. Invalid fields are rejected, normalized, or ignored under a consistent policy.
6. Filterable metadata can be stored and queried by the backend with the right type.

An easy-to-miss bug is sharing a single mutable `Map` across multiple chunks. If a later step mutates the map, other chunks' metadata can be altered unintentionally. When adding per-chunk metadata, create a copy of the chunk's map before adding chunk-specific fields.

## 7. Designing and Testing Chunk Identity

A chunk ID is the key `VectorStore` uses to distinguish records. Generating a new random UUID on every ingest typically causes the same document to be inserted multiple times as separate records. Deterministic IDs help the pipeline identify records to update or delete.

One strategy uses the following components to construct the ID:

```text
tenant_id
+ source_id
+ source_version
+ chunker_version
+ chunk_index
+ content_hash
```

Then hash the normalized string with SHA-256 to produce a fixed-length ID. Do not include usernames, private paths, or sensitive information directly in stored IDs. `content_hash` should be computed from content normalized using the exact same rules on every run.

Illustrative example of a deterministic key generator:

```java
String identityMaterial = String.join("\n",
    tenantId,
    sourceId,
    sourceVersion,
    chunkerVersion,
    Integer.toString(chunkIndex),
    contentHash
);

String chunkId = sha256(identityMaterial);
```

Here `sha256` represents the application's hash function. In a real implementation, encode inputs with unambiguous delimiters or use a stably serialized structure so two different sets of fields cannot produce the same concatenated string. Case folding and Unicode normalization must be specified consistently if they affect identity.

### 7.1. Properties to test

- **Determinism:** identical tenant, source, version, chunking policy, position, and content must produce the same ID.
- **Collision avoidance:** two different tenants or two different source documents must not accidentally share an ID within the same vector store namespace.
- **Change sensitivity:** changes to content or source version must generate a new identity per the chosen strategy.
- **Configuration stability:** changing `chunker_version` must be reflected when new settings alter chunk boundaries or content.
- **Within-ingest uniqueness:** no two distinct chunks share an ID.
- **Idempotent replay:** re-running the same ingest must not unexpectedly increase the record count.

Example unit tests for an application's identity generator:

```java
@Test
void sameChunkInputProducesSameId() {
    String first = identity.create(
        "tenant-a", "handbook-42", "v3", "split-v1", 0, "hash-abc");
    String second = identity.create(
        "tenant-a", "handbook-42", "v3", "split-v1", 0, "hash-abc");

    assertThat(first).isEqualTo(second);
}

@Test
void differentTenantsProduceDifferentIds() {
    String tenantA = identity.create(
        "tenant-a", "handbook-42", "v3", "split-v1", 0, "hash-abc");
    String tenantB = identity.create(
        "tenant-b", "handbook-42", "v3", "split-v1", 0, "hash-abc");

    assertThat(tenantA).isNotEqualTo(tenantB);
}
```

This example illustrates the contract of an application-defined identity class; class names and method signatures should match your actual design.

### 7.2. Choosing a policy when documents change

Deterministic IDs only solve identification. The pipeline also must decide how to replace the old set of chunks. There are two common approaches:

**Delete then re-ingest by source.** Find IDs belonging to `source_id` and `tenant_id`, delete the old set, then add the new set. This approach is straightforward and works well when backend operations are sufficiently reliable. Test the scenario where deletion succeeds but insertion fails so a source does not lose all its data.

**Ingest by version then switch the active version.** Write the new version's chunks, verify all were written, update the active version status, and then clean up the old version. This helps minimize data gaps during updates, though it requires clear state management and old-data cleanup.

In both approaches, tests must cover a long document that gets shortened. If the new version has only two chunks while the old version had five, the three leftover old chunks must be deleted or no longer retrievable. Checking only that the new chunks were added is not enough.

## 8. Testing the Load Step with VectorStore

Spring AI provides the `VectorStore` abstraction so applications can add, search, and delete `Document` instances without coupling all business logic to a specific backend. The pipeline should construct the complete list of `Document` instances before calling `add`, including validated IDs and metadata.

Operations to verify at the component layer:

```java
vectorStore.add(chunks);

List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("service deployment procedure")
        .topK(5)
        .build()
);

vectorStore.delete(List.of(chunkId));
```

The snippet above illustrates common operations; filter expressions, overloads, and specific configuration depend on the Spring AI version and vector store used.

In component tests, you can mock `VectorStore` to verify the pipeline sends the exact number of chunks, right IDs, right metadata, and does not call `add` when input data fails validation. Use `ArgumentCaptor` to capture the passed `Document` list and inspect each field. When checking batches, verify ordering if ordering is part of the contract; otherwise compare by ID so tests do not depend on unguaranteed ordering.

Key Load scenarios:

- Initial ingest creates the expected number of records.
- Re-ingesting the same source and version adheres to the idempotency policy.
- Content updates leave no stale chunks behind.
- Deleting a source removes only records belonging to that source and tenant.
- A batch containing invalid records follows the defined all-or-nothing or partial-success policy.
- Embedding or vector-store write failures are reported to the right handler layer; a source is never marked complete if data was not fully written.
- Retries do not duplicate records and do not skip cleanup of old data.

Never assume all backends share identical upsert, transaction, or delete semantics. Integration tests must verify the actual behavior of the backend configured in the application.

## 9. Integration Testing with PostgreSQL and PGvector

If your project uses PGvector, run integration tests against real PostgreSQL in an isolated environment, such as Testcontainers with a PostgreSQL image that includes the `vector` extension. Tests should confirm the extension, tables, indexes, and vector types are created per the project's configuration. `PgVectorStore` bean configuration can vary across Spring AI versions, so reuse the application configuration and replace only the datasource and embedding model with test configurations.

To avoid calling external embedding services during tests, provide a fake embedding model returning deterministic vectors with the exact dimensionality declared in the schema. This lets tests still verify vector writes, reads, metadata filtering, and record deletion. Reserve a separate smoke-test group for calling the real embedding provider using secrets supplied via environment variables or a test secret store.

Include the following scenarios:

1. Initialize a fresh database and verify the schema/vector extension is ready.
2. Add several `Document` instances, search, and verify results contain the expected IDs and metadata.
3. Search with filters on `tenant_id` or `source_id`, verifying only matching records are returned.
4. Delete an ID and verify it no longer appears.
5. Re-ingest the same data to verify application and backend deduplication policies.
6. Send metadata of an unsupported type or a vector with wrong dimensions to verify errors are surfaced clearly.
7. Restart the context or open a new connection to verify written data actually persists in the database rather than existing only in test memory.

Do not claim a test verified semantic ranking merely because a record was returned. With fake vectors, the primary goal is verifying storage and filtering contracts. To evaluate embedding quality and semantic ranking, a labeled query set and separate evaluation process are required.

## 10. Testing Filters and Tenant Boundaries

In multi-tenant applications, metadata like `tenant_id` frequently participates in query predicates. This is part of data access control. Tests must verify the filter is applied across every query path, including default queries, queries with business filters, and queries fetching source records for update or deletion.

Create at least two tenants with easily distinguishable content. Ingest one chunk belonging only to tenant A and one chunk belonging only to tenant B. When querying as tenant A, results must never include tenant B's IDs, content, or metadata. Repeat the test across different search paths and empty-filter cases.

Do not rely on prompt instructions telling the model "not to disclose data" to protect tenants. Data scoping must be enforced at the retrieval layer and tested as a mandatory rule. If the backend supports filter expressions, test syntax and field types on the real backend; also verify the application does not accept user-supplied filters and concatenate them directly into expressions without validation.

## 11. Testing Errors, Retries, and Consistency

ETL typically consists of sequential operations and can fail mid-way. Define the source state after each failure: unprocessed, processing, completed, partially completed, or pending retry. Store this state appropriately for the application's architecture so it can be reconciled against ingested records.

Scenarios to simulate:

- Parser fails before any chunks are produced.
- One document in a batch fails while other documents are valid.
- Embedding provider times out or returns invalid vectors.
- Vector store rejects a batch or loses connection after receiving the request.
- Worker replays the same ingest event due to duplicate message delivery.
- Two ingest runs for the same source occur nearly concurrently.
- An update stops after writing the new version but before cleaning up the old version.

For each scenario, verify logs and business state provide enough information to investigate, retries do not create duplicate data, and queries do not return a half-old, half-new dataset outside the chosen policy. If the backend does not support transactions spanning both embedding and vector writes, provide a compensating mechanism or reconciliation process to detect and repair partial states.

## 12. Evaluating Retrieval Quality After Ingest

ETL testing does not end when `VectorStore.add` throws no exceptions. Verify that stored data can actually serve queries. Prepare a small set of questions paired with expected source chunks. For each question, record the relevant ID or `source_id` and check whether results appear within top-k according to chosen criteria.

Useful metrics:

- **Recall@k:** out of relevant documents/chunks, how many are found in the top k results.
- **Precision@k:** proportion of the top k results that are genuinely relevant.
- **MRR (Mean Reciprocal Rank):** position where the first relevant result appears across multiple queries.
- **Empty retrieval rate:** number of queries that have relevant content in the corpus yet return zero results.
- **Valid metadata rate:** fraction of results carrying all required source and filter fields.

Do not hardcode a single fixed ranking when using a real embedding provider, because models, data, and settings can cause similarity scores to fluctuate. Use thresholds and controlled evaluation datasets; record the model, splitter version, embedding configuration, and source version to compare across changes.

## 13. Organizing Tests in a Spring Boot Project

A simple structure separates tests by responsibility:

```text
src/test/java/...
  ingestion/
    TextNormalizationTest.java
    ChunkSplittingTest.java
    MetadataMappingTest.java
    ChunkIdentityTest.java
    IngestionPipelineTest.java
  vectorstore/
    VectorStoreRepositoryTest.java
    PgVectorStoreIntegrationTest.java
  retrieval/
    TenantFilterIntegrationTest.java
    RetrievalEvaluationTest.java
src/test/resources/
  fixtures/
    handbook-vi.txt
    handbook-table.md
    sample-code.java
```

Unit tests can run on every build. Integration tests use a dedicated profile and Testcontainers to spin up disposable databases. Tests calling external providers should be separated from the default CI pipeline, have cost guardrails, and never log secrets. Test data should be cleaned up after each test or isolated in separate namespaces so parallel tests do not interfere with one another.

Avoid tests that depend on execution order, leftover data from prior runs, or a vector store shared across multiple developers. Every test must set up its own required state and run independently.

## 14. Checklist Before Putting the Pipeline into Production

- [ ] Parser has tests for valid formats, corrupted files, empty inputs, and Vietnamese content.
- [ ] Normalization preserves meaningful information in text, tables, and source code.
- [ ] Splitter is tested for token limits, overlap, ordering, coverage, and edge cases.
- [ ] Required metadata survives every step; data types and field names are consistent.
- [ ] System-controlled metadata cannot be overwritten by input data.
- [ ] IDs are deterministic across reruns, isolate tenants/sources, and update per versioning policy.
- [ ] Re-ingesting data does not create unintended duplicate records.
- [ ] Updating a shortened or restructured document leaves no retrievable stale chunks.
- [ ] Parse, embedding, write, and retry failures have clear processing states.
- [ ] Integration tests verify `add`, `search`, metadata filtering, and `delete` on the real backend.
- [ ] Tenant filters are enforced across every data retrieval path.
- [ ] A retrieval quality evaluation query set exists and tracks changes across versions.

A reliable ETL pipeline must produce data that is consistently traceable, updatable, and retrievable. By testing the individual contracts of the parser, splitter, metadata, identity, and `VectorStore`, the team can isolate bugs faster, catch stale data or access-scope violations early, and upgrade Spring AI configurations while preserving committed ingestion behavior.
