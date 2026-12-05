# DocumentReader, DocumentTransformer, and DocumentWriter in ETL

In Spring AI, ingesting documents into a RAG system can be organized following the ETL model: reading data from a source, transforming it into Documents suitable for retrieval, and then writing the results to storage. The three primary abstractions are DocumentReader, DocumentTransformer, and DocumentWriter. They separate data extraction, normalization/chunking, and storage into steps that can be replaced, tested, and operated independently.

This lesson explains the responsibilities of and coordination among the three components in a Spring AI pipeline. The focus is on understanding how data flows through each step, how metadata is preserved, how to handle documents from multiple formats, and how to build an ingestion process that can be re-run safely. This is the foundation for preparing embeddings and vector stores for SPRING_AI_RAG applications, while also supporting source provenance, retrieval quality evaluation, data protection, and cost control.

## 1. ETL in RAG Problems

ETL stands for Extract, Transform, Load:

- **Extract:** read data from files, internal systems, databases, websites, or other sources.
- **Transform:** extract content, clean, normalize, enrich metadata, and split documents into appropriate chunks.
- **Load:** write prepared Documents to a vector store or another storage destination.

In RAG, the ETL output is typically a set of Documents with text content, metadata, and stable identifiers. The vector store can use a configured embedding model to convert content into vectors when writing data. When a user asks a question, the system retrieves relevant Documents and passes appropriate content into the LLM context.

ETL is not merely reading a file and calling a save command. A document may contain multiple pages, tables, headings, code blocks, images, or sensitive information. If the extraction step loses structure, the chunking step may separate conditions from conclusions. If metadata is not preserved, the application will struggle to cite sources or filter by permissions. If the write step does not manage versions, running ingestion a second time may create duplicate data or retain expired content.

### Overall Flow

~~~mermaid
flowchart LR
    A["Data source"] --> B["DocumentReader"]
    B --> C["Document"]
    C --> D["DocumentTransformer"]
    D --> E["Document / chunks"]
    E --> F["DocumentWriter"]
    F --> G[("VectorStore or storage destination")]
    G --> H["Retrieval on query"]
~~~

The three abstractions correspond to three simple contracts:

| Component | Java Contract | Responsibility |
|---|---|---|
| DocumentReader | Supplier<List<Document>> | Supplies a list of Documents from a source |
| DocumentTransformer | Function<List<Document>, List<Document>> | Accepts a batch of Documents and returns the transformed batch |
| DocumentWriter | Consumer<List<Document>> | Accepts a batch of Documents and writes them to a destination |

Spring AI provides domain-meaningful methods alongside the Java functional methods:

| Functional Contract | ETL-Readable Method |
|---|---|
| DocumentReader.get() | DocumentReader.read() |
| DocumentTransformer.apply(...) | DocumentTransformer.transform(...) |
| DocumentWriter.accept(...) | DocumentWriter.write(...) |

These ETL-named methods are convenient invocations on their respective abstractions. Therefore, you can compose a pipeline in functional style or use read, transform, and write to make the source code easier to understand.

## 2. DocumentReader: Reading and Extracting Source Data

DocumentReader is responsible for retrieving data from a source and producing one or more Documents. A Reader should focus on understanding the format and extracting content. Chunking, generating embeddings, or writing vectors typically belong to later steps.

A Document in Spring AI represents content along with metadata. Metadata can contain the file name, source path, page, title, publication date, document type, record ID, or attributes needed for filtering and provenance.

### Common Readers

Spring AI provides multiple readers for different formats. Choosing a reader depends on the source structure and extraction goals.

| Reader | Suitable Source | Usage Characteristics |
|---|---|---|
| TextReader | TXT and plain text | Reads file content into a Document; can attach custom metadata |
| JsonReader | JSON objects or arrays | Selects keys to extract into content and create metadata |
| MarkdownDocumentReader | Markdown | Can split by heading, paragraph, code block, blockquote, or horizontal rule depending on configuration |
| JsoupDocumentReader | HTML | Uses CSS selectors to select content regions; can capture title, meta tags, and link URLs |
| PagePdfDocumentReader | PDF | Extracts by page or page groups |
| ParagraphPdfDocumentReader | PDF with suitable table of contents structure | Can split by sections/paragraphs based on the PDF catalog |
| TikaDocumentReader | Multiple formats such as DOC, DOCX, PPT, PPTX, PDF, HTML | Uses Apache Tika to extract content from many file types |

Some readers reside in separate dependency modules, such as readers for PDF, Markdown, HTML, or Tika. You need to add the appropriate dependency according to the Spring AI documentation for the version used in your project.

### Example: Reading a Text File

Suppose a document is placed in the classpath at resources/rag-lab/policies/refund-policy.txt:

~~~java
Resource resource = new ClassPathResource(
    "rag-lab/policies/refund-policy.txt"
);

TextReader reader = new TextReader(resource);
reader.getCustomMetadata().put("docId", "REFUND-001");
reader.getCustomMetadata().put("version", "3");
reader.getCustomMetadata().put("category", "refund");

List<Document> documents = reader.read();
~~~

TextReader reads the file content into a single Document. The Reader automatically adds some metadata such as source and charset; custom metadata allows the application to add identifiers and business information. For large text files, note that the entire content is read into memory before further processing.

### Example: Reading JSON

With JSON data, we can select descriptive fields as Document content:

~~~java
JsonReader reader = new JsonReader(
    new ClassPathResource("rag-lab/products.json"),
    "description",
    "specification"
);

List<Document> documents = reader.read();
~~~

If JSON has many fields, select only the fields that are truly useful for retrieval. Product ID, product category, status, and version should generally be stored as metadata for accurate filtering; there is no need to concatenate everything into one long paragraph.

### Example: Reading HTML

When reading an HTML page, you need to identify the valuable content region. If you naively take the entire body, the Document may contain menus, footers, ads, or repetitive navigation content.

~~~java
JsoupDocumentReaderConfig config =
    JsoupDocumentReaderConfig.builder()
        .selector("article p")
        .includeLinkUrls(true)
        .metadataTags(List.of("author", "date"))
        .additionalMetadata("source", "product-guide.html")
        .build();

JsoupDocumentReader reader =
    new JsoupDocumentReader(resource, config);

List<Document> documents = reader.read();
~~~

The selector in the example only captures paragraph elements inside article. For real websites, inspect sample HTML and the page structure before choosing a selector.

### Choose a Reader by Structure, Not Just by Extension

Two files with the same extension can have very different extraction quality. A PDF might be selectable text, a scanned PDF requiring OCR, or a PDF containing multi-column tables. A DOCX document might have tables and headers/footers; HTML might contain the main content inside a specific region. Open a sample input and inspect the output Document before running in bulk.

For large data sources, control input size, extracted content size, timeouts, and memory. Some readers have character limits or resource limits to prevent oversized documents from exhausting memory. Increase limits only after understanding the impact on heap and processing time.

**Security note:** do not create a reader from arbitrary user-submitted URLs without validation. A URL could point to internal addresses or sensitive services. Use an allowlist of sources, validate scheme/host, limit redirects and download size, and apply timeouts. For uploads, check the actual file type, size, and access permissions before extraction.

## 3. DocumentTransformer: Transforming Documents for Retrieval Goals

DocumentTransformer takes a list of Documents and returns a transformed list. A Transformer can clean content, normalize formatting, split documents, add metadata, or enrich context.

Transformers are often chained sequentially. Order matters: remove noise and preserve meaningful structure before splitting into chunks; afterward, apply the necessary metadata enrichment steps.

### Transformation Categories

| Category | Example | Purpose |
|---|---|---|
| Content normalization | Normalize whitespace, malformed characters, repeated headers/footers | Reduce noise and produce consistent content |
| Splitting | TokenTextSplitter | Create chunks suitable for token limits and retrieval |
| Format normalization | ContentFormatTransformer | Bring content to a uniform format |
| Keyword metadata enrichment | KeywordMetadataEnricher | Add keywords to assist search and classification |
| Summary metadata enrichment | SummaryMetadataEnricher | Add summaries of the chunk or adjacent sections |

Not every step requires an LLM. Text normalization and chunk splitting can be done with deterministic rules. KeywordMetadataEnricher and SummaryMetadataEnricher use a ChatModel to generate metadata, which can increase cost, latency, and the risk of inaccurate metadata. Use them only when there is a clearly evaluated need.

### Splitting with TokenTextSplitter

Long documents often need to be split into multiple chunks for embedding and retrieval. TokenTextSplitter is a DocumentTransformer based on token count. It tries to preserve reasonable break points along punctuation and allows configuring size, overlap, and other limits.

~~~java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(700)
    .withMinChunkSizeChars(250)
    .withMinChunkLengthToEmbed(20)
    .withMaxNumChunks(5000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.transform(documents);
~~~

The parameters in the example are a starting point for experimentation, not the optimal configuration for all data:

- chunkSize sets the target size in tokens.
- minChunkSizeChars helps avoid creating overly short segments when finding break points.
- minChunkLengthToEmbed filters out segments below the configured character threshold.
- maxNumChunks limits the number of chunks generated in a single pass.
- keepSeparator determines whether to retain separators such as newlines inside the chunk.
- chunkOverlap, if configured, retains a portion of tokens across the boundary between two chunks.

Overlap can preserve context when sentences or ideas sit near a boundary, but the repeated portion is embedded and stored multiple times, increasing storage and cost. Evaluate with real queries rather than increasing overlap by guesswork.

TokenTextSplitter preserves metadata from the source Document and copies it to the generated chunks. This is critical: each chunk needs to retain docId, source, version, access permissions, and the fields required for source citation after retrieval.

### Metadata Enrichment

KeywordMetadataEnricher can use a ChatModel to generate several keywords and add them to metadata, typically under the key excerpt_keywords. These keywords can support filtering or search depending on application design. Because this is model-generated content, treat them as suggested metadata and evaluate them before using them as business conditions or access control.

SummaryMetadataEnricher creates summaries and can add metadata for the current, previous, or next section. Summaries help retrieval in documents with long structures, but they do not replace the source text. When answering questions that require exact numbers, conditions, or wording, retrieval still needs to put the original chunk containing the evidence into the context.

Example of generating keyword metadata:

~~~java
KeywordMetadataEnricher enricher =
    KeywordMetadataEnricher.builder(chatModel)
        .keywordCount(5)
        .build();

List<Document> enriched = enricher.transform(chunks);
~~~

This example triggers ChatModel calls during ingestion. If the same document is run again, the system may pay the cost of generating keywords again. You can cache enrichment results by content version or run enrichment only when source content changes.

### Recommended Transformer Order

A basic order can be:

1. Normalize content and remove meaningless boilerplate.
2. Preserve headings, sections, page numbers, and structural information.
3. Split the document into chunks.
4. Check for chunks that are too short, duplicated, or missing context.
5. Add metadata identifying the source and version.
6. Run LLM-based enrichment transformers only when beneficial.

Some metadata must be attached from the start, right when the reader creates the Document, so every transformer can retain it. Metadata added after chunking should be applied consistently to each relevant chunk.

## 4. DocumentWriter: Writing Documents to a Storage Destination

DocumentWriter receives the transformed list of Documents and delivers them to a destination. In a RAG pipeline, the destination is usually a VectorStore. VectorStore implements the DocumentWriter contract, so you can use the write or accept method to write a batch.

Some applications also use FileDocumentWriter to write Document content to a file, for example to inspect extraction output or debug the pipeline.

| Writer | Destination | Use Case |
|---|---|---|
| VectorStore | Vector database or vector index | Store Documents to serve similarity search |
| FileDocumentWriter | Text file | Export extraction results for inspection or saving debug output |
| Custom DocumentWriter | Application-defined system | Write to a data store, queue, or internal service as required |

### Writing to VectorStore

~~~java
DocumentWriter writer = vectorStore;
writer.write(chunks);
~~~

You can call it directly:

~~~java
vectorStore.accept(chunks);
~~~

VectorStore uses the configured embedding model to generate vectors for content when adding Documents. Support for upsert, delete, metadata filtering, batching, and transactions depends on the specific implementation. Check behavior when writing duplicate IDs and how partial failures are handled.

### Writing to a File for Inspection

~~~java
FileDocumentWriter fileWriter =
    new FileDocumentWriter(
        "build/ingestion-preview.txt",
        true,
        MetadataMode.ALL,
        false
    );

fileWriter.write(chunks);
~~~

FileDocumentWriter is useful for observing content after readers and transformers. Note that this writer uses the operating system's default encoding according to current library documentation; if a guaranteed UTF-8 file is required, use a file-writing mechanism whose encoding is controlled by the application. Do not use a preview file as the primary store for retrieval.

## 5. Combining the Three Components into an ETL Pipeline

A basic pipeline can be written step by step for easy debugging:

~~~java
Resource resource = new ClassPathResource(
    "rag-lab/policies/refund-policy.txt"
);

// Extract
TextReader reader = new TextReader(resource);
reader.getCustomMetadata().put("docId", "REFUND-001");
reader.getCustomMetadata().put("version", "3");
reader.getCustomMetadata().put("category", "refund");

List<Document> sourceDocuments = reader.read();

// Transform
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(700)
    .withMinChunkSizeChars(250)
    .withMinChunkLengthToEmbed(20)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.transform(sourceDocuments);

// Load
DocumentWriter writer = vectorStore;
writer.write(chunks);
~~~

The snippet above is an example inside a service that already has Resource and VectorStore configured. Specific imports and reader dependencies need to be added according to the source format and Spring AI version.

It can be written more concisely in functional style:

~~~java
vectorStore.write(
    splitter.transform(
        reader.read()
    )
);
~~~

The concise style suits simple pipelines. During development and operations, keeping the result of each step in a separate variable is often more helpful: you can log the number of input Documents, the number of output chunks, inspect metadata, and pinpoint the exact failing step.

### Multi-Transformer Pipeline

Multiple transformers can be chained in sequence:

~~~java
List<Document> extracted = reader.read();

List<Document> normalized = normalizer.transform(extracted);
List<Document> chunks = splitter.transform(normalized);
List<Document> enriched = metadataEnricher.transform(chunks);

writer.write(enriched);
~~~

In the example, normalizer is an application transformer and metadataEnricher is a configured transformer. Each step should have a clear contract: what input is accepted, what metadata is added or preserved, and how errors are reported.

### Why Not Put All Logic into One Function?

If a single function downloads files, parses, chunks, calls a model to generate metadata, and writes vectors, it becomes very hard to diagnose the root cause when results are wrong. Separating by ETL allows you to:

- Swap parsers without rewriting vector storage logic.
- Experiment with multiple chunking strategies on the same extracted data.
- Inspect content and metadata before calling embeddings.
- Use the same prepared data to compare different vector stores.
- Measure extraction, enrichment, and embedding costs separately.

## 6. Managing Metadata Across the Pipeline

Metadata is the bridge between a chunk and its source document. When an answer requires citations, the system must trace back from the retrieved Document to the specific file, version, and location.

A minimal metadata set usually includes:

| Field | Example | Role |
|---|---|---|
| docId | POLICY-REFUND-001 | Original document identifier |
| source | policies/refund-policy.txt | Controlled source path or URI |
| version | 3 | Content version |
| title | Refund policy | Display name |
| page | 4 | Source page if applicable |
| section | refund-period | Section or content part |
| chunkIndex | 2 | Position of the chunk within the document |
| tenantId | tenant-a | Data scope if the system is multi-tenant |
| accessGroup | support-team | Group permitted to access according to policy |

Not every field is required for every application. Store only metadata with a clear purpose and check the data types supported by the vector store. In particular, tenantId and accessGroup must be generated from a trusted server-side source. Do not allow document uploaders to assign arbitrary access permissions.

When a transformer splits one Document into multiple chunks, source and permission metadata must be copied to all chunks. If metadata is lost at any step, chunks may still be found but cannot be attributed to the right source or filtered by permissions.

Distinguish metadata used to describe a document from metadata used to enforce access policies. Descriptive metadata may come from the source file after validation. Authorization metadata must be verified against application identity and policy; a text field inside a document cannot be treated as proof that a user is allowed to read it.

## 7. Designing Safe Re-Runnable Ingestion

In real environments, ingestion may run multiple times due to sync schedules, retries, administrator re-uploads, or interrupted jobs. If every run inserts new vectors without identifying old records, the vector store will accumulate duplicates.

A safely re-runnable process needs stable identifiers for documents and chunks. You can construct chunk IDs from docId, version, and chunkIndex, or use application-managed IDs. ID generation must be deterministic across runs for the same corpus version.

When a document changes:

1. Detect the new document or new version.
2. Read and transform the content of that version.
3. Generate identifiers for the chunks.
4. Write the chunks of the new version.
5. Switch the version status to active once fully written.
6. Delete or stop retrieving chunks of the old version according to retention policy.

For vector stores that do not support transactions spanning multiple batches, avoid deleting the old version before ensuring the new version has been completely written. A safe strategy is to write the new version into a separate namespace/index, verify counts and metadata, and then switch the alias or active status. The exact mechanism depends on the vector store.

When a document is deleted or access is revoked, the corresponding chunks must be removed from retrieval results. Deleting the source file does not automatically remove vectors stored in the store. Maintain a table or registry mapping docId/version to chunk IDs to perform targeted deletion.

## 8. Batching, Performance, and Resilience

Reading, transforming, and writing the entire document repository at once can cause memory pressure and make jobs hard to recover. For large corpora, process by batch or by document:

- Limit file size and extracted character counts.
- Split the Document list into controlled batch sizes.
- Limit concurrent embedding tasks according to provider quotas and capacity.
- Record status per document and per batch.
- Retry with limits for transient errors such as timeouts or rate limits.
- Place failed documents into a dead-letter / retry queue while preserving the failure reason.
- Avoid infinite retries for malformed files or invalid data.

Not every reader streams content. Some readers load the entire file into memory before returning a list of Documents. When handling large files, choose an appropriate reader, enforce size limits, or design pagination/streaming mechanisms. Similarly, a writer may send batches to the vector store, but batch size and request limits depend on the backend.

Do not increase concurrency solely to reduce runtime. Embedding providers may enforce per-minute request or token limits; vector databases may limit batch sizes or connections. Measure latency and error rates before tuning.

## 9. Pipeline Observability and Stage-by-Stage Troubleshooting

An ingestion job should be able to answer: which documents were read, how many Documents were created, how many chunks were written, which version is active, and at which step an error occurred.

You can track these metrics:

| Stage | Metrics to Track |
|---|---|
| Reader | Files read succeeded/failed, read duration, output Document count, character count |
| Transformer | Input Document count, output chunk count, chunk sizes, processing duration |
| Enrichment | Model call count, input/output tokens, duration, and errors |
| Writer | Chunks written succeeded/failed, write duration, retry count |
| Overall job | Total duration, status, corpus version, and completed document count |

Use ingestionJobId or correlationId to correlate logs across steps. Logs should include docId, version, batchId, and error code. Avoid logging full document contents, especially when sources contain personal data, trade secrets, or credentials.

| Symptom | Stage to Check | Remediation |
|---|---|---|
| No Documents created | Reader | Check read permissions, format, encoding, parser, and file limits |
| Missing or duplicated content | Reader/Transformer | Check selector, OCR, headers/footers, chunking configuration |
| Chunks missing metadata | Transformer | Check input metadata and transformer copying behavior |
| Chunks too short or too long | Transformer | Measure tokens, test different chunk sizes and break points |
| Vector write failed | Writer | Check connectivity, metadata schema, quota, batch size, and timeout |
| Duplicate data after retry | Writer/job management | Check stable IDs, upsert behavior, and job state |
| Outdated documents still retrieved | Version management | Check deletion operations, active status, and version filters |

When investigating an incorrect RAG answer, inspect from the source toward the model: the original file, the Document produced by the reader, the chunks after the transformer, the stored data, the retrieval results, and finally the context sent to the LLM. This helps pinpoint the first step that distorted the evidence.

## 10. Testing Each Abstraction

The three abstractions have clear input/output contracts, so they can be tested independently without calling an LLM or vector database in every test.

**Testing the reader:** use small fixture files, read them into Documents, and assert content, count, charset, and source metadata. For HTML, verify that the selector excludes navigation regions properly. For PDF, verify page count and extracted text.

**Testing the transformer:** pass in a Document whose content exceeds the chunk limit, run the splitter, and assert chunk count, size limits, preserved metadata, and that important sentences are not lost. For Vietnamese content, check diacritics and sentence break points.

**Testing the writer:** use a fake DocumentWriter to capture batches passed in; assert count, IDs, and metadata. Then add integration tests with a real vector store to verify writing, searching, filtering, and deletion.

**Testing the pipeline:** run a fixture document through reader → transformer → writer. Assert total chunk count and traceability from each chunk back to the original document. Test failures at each stage to ensure the job reports clear status and does not mark completion when only partially written.

Example of a simple unit test for a transformer:

~~~java
@Test
void splitterPreservesSourceMetadata() {
    Document source = new Document(
        "Test content long enough to be split into multiple chunks.",
        Map.of(
            "docId", "DOC-TEST-01",
            "source", "fixtures/test-policy.txt",
            "version", "1"
        )
    );

    TokenTextSplitter splitter = TokenTextSplitter.builder()
        .withChunkSize(8)
        .withMinChunkSizeChars(5)
        .withMinChunkLengthToEmbed(1)
        .build();

    List<Document> chunks = splitter.transform(List.of(source));

    assertFalse(chunks.isEmpty());
    assertTrue(chunks.stream().allMatch(
        chunk -> "DOC-TEST-01".equals(
            chunk.getMetadata().get("docId")
        )
    ));
}
~~~

This illustrates the test structure; thresholds need to be adjusted according to splitter behavior and the library version in use. If the content does not exceed the chunk limit, the splitter may return a single chunk. Choose a fixture long enough to exercise the behavior being verified.

## 11. Hands-on Exercise: Ingesting a Policy into VectorStore

Use a simulated refund policy file in the classpath. The goal is to observe each ETL step and verify that metadata remains intact after writing.

**Step 1 — Prepare the file.** Create refund-policy.txt containing a title, claim deadline, eligibility conditions, processing time, and exceptions. Save the file as UTF-8.

**Step 2 — Read the file.** Create a TextReader with a Resource pointing to the file. Add docId, version, and category via custom metadata. Call read and inspect the output Document.

**Step 3 — Transform.** Create a TokenTextSplitter and choose an appropriate chunk size. Call transform and verify that each chunk has meaningful content and preserves docId, source, and version.

**Step 4 — Write data.** Use VectorStore as a DocumentWriter and call write with the chunk list. Record the number of chunks sent and the backend response.

**Step 5 — Verify retrieval.** Query the question “How long after receiving an order do I have to request a refund?”. The results should contain the passage with the deadline and reference start point. Check the metadata of the returned Document to verify the correct source.

**Step 6 — Re-run ingestion.** Run the same document one more time and observe the vector store's duplicate-writing behavior. Then design IDs/upserts or a version-replacement workflow so the job can be re-run safely.

**Step 7 — Test update and deletion.** Create a new policy version in the test environment and verify that retrieval no longer returns content from the old version once the new version is activated. Test deleting the document and verify the corresponding chunks no longer appear.

## 12. Completion Checklist

- [ ] Choose a reader matching the source format and structure.
- [ ] Inspect extracted content, charset, and metadata before transforming.
- [ ] Preserve docId, source, version, and permission info across all chunks.
- [ ] Choose transformers by goal; measure chunk quality instead of guessing settings.
- [ ] Understand cost and latency if a transformer calls ChatModel for enrichment.
- [ ] Use DocumentWriter to decouple storage logic from reading and transformation logic.
- [ ] Determine duplicate-write, upsert, and delete behavior for the vector store in use.
- [ ] Have stable IDs and a versioning strategy so ingestion can be re-run safely.
- [ ] Limit file size, batch size, concurrency, timeout, and retries.
- [ ] Track status across reader, transformer, writer, and the overall job.
- [ ] Have dedicated tests for reader, transformer, writer, and pipeline.
- [ ] Test retrieval after writing to verify evidence and source provenance remain intact.

## 13. References

- Spring AI Reference — ETL Pipeline: https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html

By understanding DocumentReader, DocumentTransformer, and DocumentWriter, learners can design ingestion into small, testable, and replaceable steps. That enables SPRING_AI_RAG to ingest diverse document sources, normalize and chunk in a controlled way, write traceable data to the vector store, and supply reliable evidence for downstream retrieval and generation steps.
