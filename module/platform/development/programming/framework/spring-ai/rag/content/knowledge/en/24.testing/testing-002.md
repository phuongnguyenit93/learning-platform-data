# Testing Splitters for Content, Metadata, and Source Link Preservation

In a Spring AI RAG pipeline, a splitter breaks a large `Document` into smaller segments for embedding and retrieval. A splitter can produce chunks within token limits yet still corrupt data if it drops boundary sentences, splits a table row, breaks a code block, or fails to preserve source metadata. When that happens, the vector store still ingests the data and queries may still return results, but answers risk missing evidence or pointing to the wrong document.

Splitter testing must verify three groups of invariants: required content remains covered; source document metadata is accurately preserved on chunks; and each chunk can be traced back to the exact source and evidence location. With `TokenTextSplitter`, Spring AI copies the original document's metadata to its chunks, but the splitter does not automatically generate every type of source offset or deep link an application may need. Links to specific sections, pages, or lines must be preserved from the reader or added via an application-level offset-aware strategy.

## 1. The Splitter's Place in Spring AI ETL

Spring AI structures document ETL around three roles: `DocumentReader` reads the source, `DocumentTransformer` transforms a list of documents, and `DocumentWriter` writes the results. `TokenTextSplitter` is a `DocumentTransformer`, so it can be invoked via `apply(...)` or a domain-specific `transform(...)` method.

```mermaid
flowchart LR
    A[DocumentReader] --> B[Original Document]
    B --> C[TokenTextSplitter]
    C --> D[Chunk Documents]
    D --> E[Embedding]
    E --> F[VectorStore]
    D --> G[Verify content, metadata, source link]
```

Splitter tests should run independently before calling embeddings or the vector store. If a test boots the entire pipeline, failures can originate from the parser, tokenizer, embedding provider, or database, making it difficult to isolate whether the splitter dropped data.

The `DocumentTransformer` contract accepts `List<Document>` and returns `List<Document>`. One input can produce multiple outputs; a batch can contain multiple source documents. Therefore, tests must verify both the one-to-many relationship and that metadata is never mixed across documents.

## 2. Define the Invariants to Preserve

Before writing tests, clearly define what must remain true after chunking. Do not merely assert the chunk count or check that a string appears in the first chunk.

| Category | Invariant | Verification example |
|---|---|---|
| Content | Every required piece of evidence still appears in at least one chunk | Error codes, conditions, conclusions, and API identifiers are not lost |
| Boundaries | Chunks do not break essential structures | Headings stay with paragraphs, table rows retain all columns, code fences are not cut improperly |
| Overlap | Overlap regions match configuration and leave no gaps | Boundary tokens repeat according to the configured overlap count |
| Size | Chunks respect token limits and max chunk count | Use the matching encoding and verify the final chunk |
| Metadata | Source metadata is preserved on all related chunks | `source_id`, version, tenant, URI, and permissions |
| Location | Chunks trace back to section/page/line/span | `page_number`, `section_id`, `start_offset`, `end_offset` |
| Identity | Chunk IDs do not collide and are reproducible per policy | Same source/version/config/span produces the same ID |
| Isolation | Chunks from source A never receive metadata from source B | Split a multi-document batch and assert per source ID |

Invariants should be divided into two types: general splitter invariants and application-added invariants. For example, `TokenTextSplitter` can retain existing metadata, while rules for generating `source_uri#page=...` or `start_offset` are the responsibility of the reader or a custom transformer.

## 3. Understand TokenTextSplitter Behavior Accurately

In Spring AI 2.1.x, create the splitter using its builder. Legacy constructors have been deprecated. Key parameters include:

| Builder parameter | Meaning | Documented default |
|---|---|---:|
| `withEncodingType(...)` | Encoding used for token counting | `CL100K_BASE` |
| `withChunkSize(...)` | Target chunk size in tokens | 800 |
| `withChunkOverlap(...)` | Number of overlapping tokens between adjacent chunks | 0 |
| `withMinChunkSizeChars(...)` | Character threshold for finding a suitable break point | 350 |
| `withMinChunkLengthToEmbed(...)` | Minimum length threshold to include a chunk in results | 5 |
| `withMaxNumChunks(...)` | Maximum number of chunks generated from one text | 10,000 |
| `withKeepSeparator(...)` | Retain separators such as newlines in chunks | `true` |
| `withPunctuationMarks(...)` | Characters used as split break points | `.`, `?`, `!`, newline |

Example explicit configuration:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withEncodingType(EncodingType.CL100K_BASE)
    .withChunkSize(500)
    .withChunkOverlap(40)
    .withMinChunkSizeChars(180)
    .withMinChunkLengthToEmbed(1)
    .withMaxNumChunks(2_000)
    .withKeepSeparator(true)
    .withPunctuationMarks(List.of('.', '?', '!', '\n', ';', '。'))
    .build();

List<Document> chunks = splitter.apply(List.of(sourceDocument));
```

The numbers in this example are illustrative configuration values, not optimal settings for every corpus. In tests, specify them explicitly so results do not depend on default changes across versions.

`TokenTextSplitter` counts tokens using the selected encoding, then decodes segments and may look for break points at punctuation marks. Overlap is measured in tokens and falls within the chunk size; it increases the number of tokens stored and embedded redundantly. In 2.1.x, `withChunkOverlap(...)` is supported; in older versions, check the corresponding API.

An important detail when writing tests: the splitter may trim whitespace at boundaries. For short texts whose token count does not exceed `chunkSize`, the behavior since Spring AI 2.0 is to keep them intact as a single chunk rather than splitting on punctuation. Thus, do not write tests assuming every period produces a new chunk.

## 4. Create Fixtures Capable of Detecting Content Loss

A good fixture must contain checkpoints distributed from the beginning to the end of the text. A fixture with only a single short sentence cannot test chunk boundaries, overlap, or stopping at `maxNumChunks`.

Example test content:

```java
String sourceText = """
    DOC-BEGIN-7F31
    # Deployment Procedure

    Precondition before receiving traffic: readiness probe must succeed.
    Error code HTTP-429 and API /v1/embeddings must remain intact.

    | Component | Condition | Timeout |
    |---|---|---:|
    | Readiness | Continuous success | 30 seconds |
    | Rollback | Health check failure | 5 minutes |

    ```yaml
    readinessProbe:
      periodSeconds: 10
      failureThreshold: 3
    ```

    DOC-END-9A42
    """.repeat(35);
```

This fixture contains begin/end markers, text, exact identifiers, a table, and YAML. After chunking, tests can detect if:

- The ending marker was dropped because `maxNumChunks` was too low.
- `HTTP-429` or `/v1/embeddings` was split or corrupted.
- A table row lost a column or separator line.
- Code fences or YAML field names are no longer intact.
- Vietnamese characters suffered encoding corruption.

In addition to long fixtures, include shorter ones: a short sentence below `chunkSize`, text without punctuation, text with only newlines, a Unicode passage, a long table, and a long code block. Each fixture tests a specific behavior so failures point quickly to the root cause.

## 5. Verify the Splitter Creates Chunks and Preserves Metadata

Create a `Document` with explicit source metadata before splitting. Use scalar/immutable values in fixtures so metadata comparisons are not affected by shared mutable objects.

```java
@Test
void everyChunkKeepsOriginalSourceMetadata() {
    Map<String, Object> sourceMetadata = Map.of(
        "tenant_id", "tenant-a",
        "source_id", "deployment-guide",
        "source_version", "v4",
        "source_uri", "kb://runbooks/deployment-guide",
        "source_title", "Deployment Guide",
        "page_number", 12
    );
    Document source = new Document(longFixture(), sourceMetadata);

    List<Document> chunks = splitter.apply(List.of(source));

    assertThat(chunks).isNotEmpty();
    assertThat(chunks).allSatisfy(chunk ->
        assertThat(chunk.getMetadata())
            .containsAllEntriesOf(sourceMetadata)
    );
}
```

`TokenTextSplitter` copies the source document's metadata to its chunks. The test above verifies that critical provenance fields are not lost. If the application adds per-chunk metadata such as `chunk_index`, `start_offset`, or `end_offset`, test those fields separately; they are not metadata that the default splitter infers automatically.

Verify both required keys and exact values. Asserting only `containsKey("source_uri")` is insufficient because the value could be overwritten with another document's URI. In a batch with multiple sources, every chunk must carry the exact `source_id`, `source_version`, and `tenant_id` of its originating source.

## 6. Verify No Content Is Lost

With a general-purpose splitter, joining chunks back together does not always reproduce the original text byte-for-byte. The splitter may trim whitespace, keep or drop separators per configuration, and overlap introduces repeated content. Therefore, choose a verification approach suited to the goal.

### Verify Required Evidence

This is a practical check for `TokenTextSplitter`: every critical evidence phrase must remain intact in at least one chunk.

```java
@Test
void keepsRequiredEvidenceAcrossChunks() {
    List<Document> chunks = splitter.apply(
        List.of(new Document(longFixture()))
    );

    List<String> texts = chunks.stream()
        .map(Document::getText)
        .toList();

    assertThat(texts).anySatisfy(text ->
        assertThat(text).contains("DOC-BEGIN-7F31"));
    assertThat(texts).anySatisfy(text ->
        assertThat(text).contains("HTTP-429"));
    assertThat(texts).anySatisfy(text ->
        assertThat(text).contains("/v1/embeddings"));
    assertThat(texts).anySatisfy(text ->
        assertThat(text).contains("DOC-END-9A42"));
}
```

Markers must be placed appropriately for the configured chunk size and overlap. If an important sentence can exceed the chunk size, verify smaller spans or use a structure-aware splitter so sentences are not split irrecoverably.

### Verify Round-Trip Without Overlap

With an appropriately designed fixture, `keepSeparator=true`, `chunkOverlap=0`, and without dropping short chunks, you can check that joining the chunks matches the normalized source text:

```java
private static String normalized(String text) {
    return text.replaceAll("\\s+", " ").trim();
}

@Test
void zeroOverlapPreservesNormalizedText() {
    TokenTextSplitter noOverlap = TokenTextSplitter.builder()
        .withChunkSize(180)
        .withChunkOverlap(0)
        .withMinChunkSizeChars(40)
        .withMinChunkLengthToEmbed(1)
        .withMaxNumChunks(1_000)
        .withKeepSeparator(true)
        .build();

    List<Document> chunks = noOverlap.apply(
        List.of(new Document(longFixture()))
    );
    String joined = chunks.stream()
        .map(Document::getText)
        .collect(Collectors.joining(" "));

    assertThat(normalized(joined))
        .isEqualTo(normalized(longFixture()));
}
```

This comparison ignores whitespace differences while still catching dropped or duplicated content. It only suits fixtures and configurations confirmed not to drop short fragments. If documents have complex structure or the splitter drops segments via `minChunkLengthToEmbed`, verify required spans and document the drop policy separately.

### Verify Overlap

When `chunkOverlap > 0`, do not join all chunks and compare directly to the source because overlap regions will repeat. Verify three properties: important boundary content appears at least once; adjacent chunks share a token region per configuration; and the final chunk still covers the end of the source.

To verify the exact overlap token count, use the same encoding configured on the splitter and the same tokenizer version. Do not measure overlap by character count or word count, since a single token can be part of a word, punctuation, or a technical string. If tests do not use the exact same tokenizer, verify anchor phrases in boundary regions rather than asserting an exact token count.

## 7. Verify Token Limits and maxNumChunks

`chunkSize` is a limit in tokens, not characters. Do not use `String.length()` as proof that a chunk obeys the limit. If exact token assertions are needed, the test must use the same encoding type and tokenizer library as the splitter.

Beyond size, verify `maxNumChunks`. When this limit is too low, the splitter can stop before processing the entire content. A test that only checks `chunks.size() <= maxNumChunks` will miss tail truncation bugs.

```java
@Test
void sufficientChunkLimitDoesNotDropTheTail() {
    TokenTextSplitter bounded = TokenTextSplitter.builder()
        .withChunkSize(160)
        .withChunkOverlap(20)
        .withMinChunkSizeChars(40)
        .withMinChunkLengthToEmbed(1)
        .withMaxNumChunks(1_000)
        .build();

    List<Document> chunks = bounded.apply(
        List.of(new Document(longFixture()))
    );

    assertThat(chunks).hasSizeLessThanOrEqualTo(1_000);
    assertThat(chunks).anySatisfy(chunk ->
        assertThat(chunk.getText()).contains("DOC-END-9A42"));
}
```

This test uses a limit wide enough for the fixture. In tests configuring a tight limit, verify that truncation is detected and the pipeline raises a warning or rejects partially processed documents. Never mark ingestion as successful if only part of a document was split while the remainder was silently dropped.

`minChunkLengthToEmbed` also affects coverage: segments shorter than the threshold may be omitted from results. For documents containing headings, error codes, or critical conditions in short segments, write dedicated tests to decide whether to retain, merge with adjacent segments, or intentionally drop them.

## 8. Testing Vietnamese, Unicode, and Punctuation

Vietnamese documents contain diacritics, technical symbols, URLs, and mixed-language content. Tests must confirm the splitter does not corrupt Unicode or split identifiers in ways that destroy meaning.

Cases to include:

- Accented Vietnamese: `Điều kiện triển khai phải được phê duyệt`.
- Mixed case and error codes: `HTTP-429`, `OAuth2`, `JWT`.
- API names and paths: `/v1/embeddings`, `EmbeddingModel`.
- Non-ASCII Unicode: `đ`, `ă`, `ơ`, `ế`, or Japanese/Chinese characters if the corpus supports them.
- Punctuation and newlines: periods, question marks, exclamation marks, semicolons, and multi-line headings.

`TokenTextSplitter` allows configuring `withPunctuationMarks(...)`. For Vietnamese corpora, the default periods, question marks, exclamation marks, and newlines are usually helpful; you can add semicolons or punctuation from other languages if the corpus requires them. Do not mechanically add `:` or `-`, as they appear inside YAML, URLs, error codes, and parameter names.

```java
@Test
void preservesVietnameseAndTechnicalIdentifiers() {
    String text = ("""
        Chính sách bảo mật yêu cầu xác thực đa yếu tố.
        Khi API trả HTTP-429, ứng dụng cần retry có giới hạn.
        Endpoint là /v1/embeddings và model là EmbeddingModel.
        """).repeat(30);

    List<Document> chunks = splitter.apply(List.of(new Document(text)));
    String allText = chunks.stream()
        .map(Document::getText)
        .collect(Collectors.joining(" "));

    assertThat(allText)
        .contains("xác thực đa yếu tố")
        .contains("HTTP-429")
        .contains("/v1/embeddings")
        .contains("EmbeddingModel");
}
```

## 9. Testing Tables and Code Blocks

`TokenTextSplitter` splits by tokens and punctuation marks; it is not a Markdown parser that understands table semantics or code fences. Therefore, a long table or large code block can be split mid-structure.

For tables, verify:

- Column headers stay attached to the rows that require interpretation.
- Column names, units, and values are not separated in ways that lose meaning.
- A row is not split across two chunks without header context.
- Table footnotes stay with the data they explain.

For code:

- The language identifier in code fences is preserved.
- Related configuration lines preserve their indentation.
- Variable names, YAML keys, API paths, and error codes are not altered.
- Opening/closing fences do not leave confusing fragments if a chunk is split.

If these structures are critical, use a Markdown-aware or structure-aware splitter to split by heading, table row, or code block first; then apply a token splitter only to overly long sections. Tests must verify the structure itself after each step, not just flattened text content.

## 10. Inherited Metadata vs. Chunk-Specific Metadata

Source metadata and chunk metadata have different lifecycles.

| Source metadata (inherited) | Chunk metadata (added) |
|---|---|
| `tenant_id` | `chunk_id` |
| `source_id` | `chunk_index` |
| `source_version` | `start_offset`, `end_offset` |
| `source_uri` | `token_count` |
| `source_title` | `chunking_strategy_version` |
| `page_number` or `section_id` | `overlap_group` or `previous_chunk_id` |
| `access_groups` | `embedding_model_version` if index traceability is needed |

Source metadata must be copied intact to chunks. Chunk metadata must accurately reflect actual position and configuration. Never overwrite `source_id` with `chunk_id`, never store the chunker version in `source_version`, and never assign a shared `source_uri` to multiple documents in the same batch.

If metadata contains mutable collections or maps, do not assume metadata copying is a deep copy. Use immutable types or create controlled copies before splitting. Add tests if the application relies on mutating one chunk's metadata without affecting other chunks.

## 11. TokenTextSplitter Does Not Automatically Generate Source Offsets

`TokenTextSplitter` preserves source document metadata, but it does not guarantee generating `start_offset` and `end_offset` for each chunk. If an application needs exact links to a passage in HTML, PDF, or source code, locations must come from the reader/parser or a custom span-preserving splitter.

An application data model may use:

```java
record SourceSpan(
    String sourceId,
    String sourceVersion,
    String sourceUri,
    String sectionId,
    Integer pageNumber,
    int startChar,
    int endChar
) {}
```

With a custom offset-aware splitter, each chunk should satisfy:

- `startChar >= 0`.
- `endChar > startChar` and `endChar <= sourceText.length()`.
- `chunk.getText()` matches the source span or a documented normalization rule.
- Consecutive spans have no unexpected gaps; overlap may make `next.startChar < previous.endChar`.
- The first chunk starts at the beginning of the source and the last chunk ends at the end of the source if full text preservation is required.

Example span verification:

```java
@Test
void everyChunkMapsBackToItsExactSourceSpan() {
    OffsetSplitResult result = offsetAwareSplitter.split(sourceText);

    assertThat(result.chunks()).isNotEmpty();
    int previousEnd = 0;

    for (OffsetChunk chunk : result.chunks()) {
        assertThat(chunk.startChar()).isGreaterThanOrEqualTo(0);
        assertThat(chunk.endChar()).isGreaterThan(chunk.startChar());
        assertThat(chunk.endChar()).isLessThanOrEqualTo(sourceText.length());
        assertThat(chunk.startChar()).isLessThanOrEqualTo(previousEnd);
        assertThat(chunk.endChar()).isGreaterThan(previousEnd);
        assertThat(chunk.text()).isEqualTo(
            sourceText.substring(chunk.startChar(), chunk.endChar())
        );
        previousEnd = Math.max(previousEnd, chunk.endChar());
    }

    assertThat(result.chunks().get(0).startChar()).isZero();
    assertThat(previousEnd).isEqualTo(sourceText.length());
}
```

`OffsetSplitResult`, `OffsetChunk`, and `offsetAwareSplitter` are application-defined types/implementations, not built-in Spring AI APIs. For splitters that trim or normalize content, replace substring equality with an explicit mapping from normalized spans back to source spans; never assume two strings share identical offsets.

## 12. Testing Source Links and Document Navigation Targets

A reliable source link must point to the exact document, version, and location from which the chunk was extracted. This can be tested at multiple levels:

| Link level | Required metadata | Assertion |
|---|---|---|
| Document | `source_id`, `source_version`, `source_uri` | Chunk retains accurate source identity and URI |
| PDF page | Plus `page_number` | Link opens the exact extracted page |
| Markdown/HTML section | `section_id` or anchor | Anchor exists in that exact version |
| Code/text lines | `start_line`, `end_line` or source span | Opens the exact line range containing evidence |
| Exact span | `start_offset`, `end_offset` | Displayed snippet matches source substring |

For PDFs read page-by-page, each input `Document` can represent a single page. When the splitter produces multiple chunks from that page, `page_number` metadata must be retained across all chunks. If a chunk merges content from multiple pages, a single `page_number` field is insufficient; use a list of source spans or split chunks at page boundaries.

Never construct URLs directly from model-generated text. Applications should pass `source_id + source_version + location` to a source resolver, verify user permissions, and generate the link. Tests must verify that the resolver rejects non-existent versions, invalid locations, and cross-tenant documents.

## 13. Testing Multiple Documents in the Same Batch

A common bug occurs when the first document's metadata is accidentally attached to chunks of subsequent documents because a custom transformer reuses a builder or map.

```java
@Test
void chunksNeverMixMetadataBetweenSourceDocuments() {
    Document sourceA = new Document(
        longFixture(),
        Map.of("source_id", "guide-a", "source_version", "v2")
    );
    Document sourceB = new Document(
        longFixture(),
        Map.of("source_id", "guide-b", "source_version", "v7")
    );

    List<Document> chunks = splitter.apply(List.of(sourceA, sourceB));

    assertThat(chunks).isNotEmpty();
    assertThat(chunks).allSatisfy(chunk -> {
        String sourceId = (String) chunk.getMetadata().get("source_id");
        String version = (String) chunk.getMetadata().get("source_version");
        assertThat(sourceId).isIn("guide-a", "guide-b");
        if (sourceId.equals("guide-a")) {
            assertThat(version).isEqualTo("v2");
        }
        else {
            assertThat(version).isEqualTo("v7");
        }
    });
}
```

This test verifies the relationship between `source_id` and version. It can be extended to `tenant_id`, `source_uri`, page, and ACLs. Do not merely check that both sets of IDs appear; verify that every chunk carries the exact metadata combination of its originating source.

## 14. Testing Chunk IDs, Idempotency, and Configuration Changes

Source document IDs and chunk IDs serve different purposes. A source ID identifies the logical document; a chunk ID identifies a specific segment within a specific version and splitting strategy.

If the application needs to upsert or delete stale chunks during re-ingestion, establish a deterministic chunk ID strategy. A key can be derived from:

`tenant_id + source_id + source_version + chunking_config_version + source_span`

For `TokenTextSplitter` without source offsets, you can combine `chunk_index` with configuration and source version, though this is sensitive to ordering or boundary shifts. When changing chunk size or overlap, increment `chunking_config_version` or create a new index namespace so chunks from the old configuration are not accidentally overwritten.

Tests should verify:

- Re-running the same source, version, and configuration produces the same set of chunk IDs if the application guarantees idempotency.
- Two different sources do not produce colliding IDs.
- Two different versions produce different IDs.
- Changing chunking config generates different IDs or a different namespace per policy.
- When a source changes, a manifest identifies which chunks to upsert and which stale chunks to delete.
- When ingestion fails partway through, the next run can reconcile and complete without leaving a mixed-version chunk set.

Do not assume `TokenTextSplitter` generates deterministic IDs using that formula automatically. That is the application layer's responsibility when indexing stability is required.

## 15. Testing Edge Cases

A splitter test suite should cover both normal inputs and inputs prone to content loss.

| Case | What to verify |
|---|---|
| Empty or whitespace-only text | Empty output behavior is defined and creates no phantom chunks |
| Text shorter than `chunkSize` | Not split unnecessarily |
| Text at exact token boundary | Final token is not lost or abnormally duplicated |
| No punctuation | Splitter still makes forward progress and processes the entire source |
| Long single token/identifier | Critical codes or URIs are not corrupted |
| Unicode characters and emoji | No replacement characters or encoding errors |
| Very short final chunk | `minChunkLengthToEmbed` policy is verified |
| `maxNumChunks` limit reached | Unprocessed remaining content is detected |
| Zero overlap | No duplicated region beyond whitespace per policy |
| Large but valid overlap | Does not exceed `chunkSize`, causes no infinite loops or fully duplicate chunks |
| Multi-source batch | No mixing of metadata, URI, or tenant |
| Missing required metadata | Pipeline raises an error or flags insufficient provenance |
| Long tables/code blocks | Structure is preserved or handled by a structure-aware custom splitter |

For invalid values such as a chunk size of 0, the current version's builder provides validation; still write configuration tests to confirm the application fails fast rather than running ingestion with an invalid configuration.

## 16. Distinguishing Tests for TokenTextSplitter vs. Custom Splitters

Do not apply the exact same expectations to every splitter.

| Criterion | `TokenTextSplitter` | Custom structure/offset-aware splitter |
|---|---|---|
| Token limits | Supported per configured encoding | Must be implemented or paired with a tokenizer |
| Source metadata | Copied to chunks | Must be preserved per implementation |
| Token overlap | Supported in Spring AI 2.1.x | Per custom-defined policy |
| Source char offsets | Does not provide an offset contract | Can provide exact spans |
| Markdown table/code awareness | Does not guarantee structural understanding | Can split by AST/section/block |
| Exact reconstruction | May be affected by trim, separators, and overlap | Can be guaranteed via spans and mapping |
| Deterministic chunk IDs | Should not be assumed | Can be designed from source span and config version |

If product requirements only call for token-based text splitting, test `TokenTextSplitter` for coverage, metadata, and chunk limits. If requirements demand deep links to passages, unsplit table rows, or intact code blocks, test a custom splitter against structural and source span contracts.

## 17. Testing the Ingestion Pipeline Before Writing to the Vector Store

After the splitter passes its unit tests, add a component test for reader → splitter → writer adapter. You can replace the embedding/vector store with fakes to verify that the exact expected chunks and metadata reach the next stage.

An ingestion test should verify:

1. The reader produces a `Document` with source ID, version, URI, and location.
2. The splitter creates the expected chunks and preserves source metadata.
3. The provenance validator rejects chunks missing source identity or version.
4. The ID generator produces unique, deterministic IDs per policy.
5. The writer receives the exact list of chunks after validation completes.
6. If coverage or source mapping fails, the batch is never marked as successfully ingested.
7. The manifest records source version, splitter config, chunk count, and processing status.

Do not let the writer persist vectors before required checks pass if the application requires document-level atomic ingestion. If batched writes are necessary, maintain a manifest/state store to detect incomplete batches and resume or roll back cleanly.

## 18. Example JUnit Test Organization

Tests can be organized by the following contracts:

```text
src/test/java/.../ingestion/
  TokenTextSplitterContentTest.java
  TokenTextSplitterMetadataTest.java
  TokenTextSplitterOverlapTest.java
  TokenTextSplitterUnicodeTest.java
  TokenTextSplitterBoundaryTest.java
  SourceSpanMappingTest.java
  ChunkIdentityTest.java
  MultiDocumentIsolationTest.java
  IngestionPipelineContractTest.java
```

A shared fixture factory can build synthetic `Document` instances:

```java
final class SplitterFixtures {

    static Document sourceDocument(
            String sourceId,
            String version,
            String text) {
        return new Document(text, Map.of(
            "tenant_id", "tenant-test",
            "source_id", sourceId,
            "source_version", version,
            "source_uri", "kb://test/" + sourceId,
            "source_title", "Fixture " + sourceId
        ));
    }

    static String longFixture() {
        return ("""
            DOC-BEGIN-7F31
            Deployment requirement: readiness probe must succeed.
            Error code HTTP-429 and endpoint /v1/embeddings must remain intact.
            DOC-END-9A42
            """).repeat(40);
    }
}
```

Fixtures must not contain production data, credentials, or real URIs. Each test should verify a single primary group of invariants so failure messages remain clear.

## 19. Observing and Troubleshooting Splitter Errors

In real ingestion workloads, record metrics and structured logs to detect when a splitter drops data or produces excessive chunks.

Useful metrics:

- Input `Document` count and output chunk count.
- Token count / character length per chunk and size distribution.
- Number of documents hitting `maxNumChunks`.
- Number of chunks dropped due to `minChunkLengthToEmbed`.
- Rate of chunks missing source metadata or source location.
- Coverage error rate, source span error rate, and chunk ID collisions.
- Redundant overlap token count and resulting embedding cost.
- Processing latency broken down by reader, splitter, and document type.

| Symptom | Possible cause | Fix |
|---|---|---|
| End of document lost | `maxNumChunks` too low | Increase limit, detect truncation, and do not mark batch complete |
| Headings or very short passages lost | `minChunkLengthToEmbed` drops the chunk | Merge with adjacent passage or adjust policy by content type |
| Citation opens right document but wrong passage | Missing source offsets or page metadata | Add spans from parser/custom splitter |
| Tenant/version metadata missing | Reader fails to attach provenance or transformer drops metadata | Enforce metadata contract before writer |
| Table split mid-row | Token splitter ignores table structure | Use a Markdown-aware splitter or split by rows first |
| Code block loses its fence | Chunk boundary cuts Markdown structure | Split by block or preserve structural markers |
| Embedding cost spikes | Overlap too large or duplicate chunks | Tune overlap against retrieval quality and token duplication |
| Output changes after upgrade | Defaults, tokenizer, or split algorithm changed | Pin configuration, version the splitter, and run regression fixtures |

Do not log full sensitive document contents for debugging. Use controlled source IDs, versions, chunk indices, lengths, statuses, and synthetic markers in tests.

## 20. Pre-Release Testing Workflow

1. Lock down the splitter implementation, encoding, chunk size, overlap, punctuation marks, and chunk count limit.
2. Create synthetic fixtures for long/short text, Vietnamese, Unicode, tables, code, and technical identifiers.
3. Verify content coverage via anchor/evidence spans; verify round-trip where configuration permits.
4. Verify overlap with the exact tokenizer rather than character counts.
5. Verify source metadata is preserved across all chunks.
6. Verify source links, page/section/line, and source version; use a custom offset-aware splitter if exact spans are required.
7. Test multi-document batches to catch tenant, source ID, or version mixing.
8. Verify chunk IDs, idempotency, and behavior when splitter configuration changes.
9. Run component tests for reader → splitter → writer adapter and confirm batches failing provenance checks are not written.
10. Save a configuration manifest and regression baseline to compare when upgrading Spring AI or the tokenizer.

A splitter meets requirements only when chunks fit processing limits while preserving evidence and source traceability. `TokenTextSplitter` provides token-based splitting and copies source metadata; stricter requirements such as exact offsets, line links, table structure, or code blocks must be formalized as separate contracts and tested with appropriate fixtures.

## References

- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1 — Document Transformers](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/etl/transformers.html)
- [Spring AI API — DocumentTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/DocumentTransformer.html)
- [Spring AI — TokenTextSplitter overlap support](https://github.com/spring-projects/spring-ai/issues/2123)
