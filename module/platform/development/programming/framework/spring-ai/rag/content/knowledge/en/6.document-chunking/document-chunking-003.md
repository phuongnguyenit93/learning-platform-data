# Configuring TokenTextSplitter and Inspecting Split Results

In a Spring AI Retrieval-Augmented Generation (RAG) application, retrieval quality heavily depends on how documents are split into smaller segments (chunks). Chunks that are too long can mix multiple topics and exceed the context budget; chunks that are too short can lose definitions, conditions, or explanations needed to answer a question. A misplaced chunk boundary can also separate a heading from its body, separate a row from its column headers, or lose source location info needed for citations.

Spring AI provides `TokenTextSplitter` to split `Document`s by token limits. This component helps standardize input sizes for embeddings and language models while producing smaller `Document`s for indexing. However, configuring the splitter is only part of the problem. Development teams need to observe actual outputs, inspect metadata, detect anomalous chunks, and evaluate evidence retrieval using representative questions.

This lesson guides you through configuring `TokenTextSplitter`, understanding its key parameters, inspecting chunks after splitting, and tuning based on retrieval quality in a SPRING_AI_RAG application.

## 1. Why Split Documents by Tokens?

A `Document` extracted by a reader may contain an entire book chapter, a contract, or dozens of pages of instructions. If you pass the entire document into embedding or context, the system may encounter these issues:

- Content is too long for the embedding model's limit or the LLM's context window.
- A single vector represents many topics, so a query about one part returns lots of unnecessary sections.
- Even when the document is found, the application struggles to pinpoint which passage actually supports the answer.
- A small edit to the document may require re-embedding a massive block of content.

Chunking divides documents into smaller units. Each chunk can be embedded and retrieved independently while still retaining links to its source document, version, and original location.

```mermaid
flowchart LR
    A[Long Document] --> B[TokenTextSplitter]
    B --> C[Chunk 1]
    B --> D[Chunk 2]
    B --> E[Chunk 3]
    C --> F[Embedding]
    D --> F
    E --> F
    F --> G[(Vector store)]
```

Chunking does not automatically make content more accurate. If the reader extracts text in the wrong order, tables lose structure, or headings are dropped, the splitter merely fragments flawed data. Therefore, inspect reader output and normalize content before splitting.

## 2. How Do Tokens Differ From Characters?

A token is the unit a model uses to process text. One token may correspond to a word, part of a word, punctuation, or a character sequence. Token count does not equal character count and does not always equal word count. In Vietnamese, a space-separated phrase can be split into multiple tokens depending on how the tokenizer works.

Thus, a token-based `chunkSize` cannot be verified simply by checking `String.length()`. Character counts remain useful for spotting empty or overly short chunks, but they do not replace token counting with a compatible tokenizer.

Three limits to distinguish:

- **Chunk size:** the maximum amount of content the splitter aims to put into one segment, usually configured in tokens.
- **Embedding limit:** the maximum tokens an embedding model accepts per request or per input, per the chosen model's documentation.
- **Context budget:** total tokens reserved for system instructions, the question, retrieved chunks, and the answer within the LLM's context window.

Chunks must fit both the embedding step and the context-assembly step. A chunk that fits the embedding limit can still be too large if many chunks are retrieved together. Conversely, splitting too small can inflate vector counts, indexing costs, and the number of results that must be reassembled.

## 3. TokenTextSplitter in Spring AI

`TokenTextSplitter` is a document transformer: it takes a list of `Document`s and returns a list of split documents. Conceptual usage:

```java
TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> chunks = splitter.apply(sourceDocuments);
```

In Spring AI versions that provide a builder, you can explicitly configure parameters before instantiating the splitter:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(sourceDocuments);
```

This is an illustrative configuration for starting experiments, not an optimal parameter set for every document. Builder APIs, method names, defaults, and tokenization algorithms may vary by Spring AI version. Check your active dependency before copying code into a project. If your version provides a different constructor or configuration API, preserve the intent of the parameters and adapt initialization accordingly.

### 3.1. Meaning of Common Parameters

| Parameter | Role | Considerations |
|---|---|---|
| `chunkSize` | Target chunk size in tokens | Choose based on embedding model, document structure, and context budget |
| `minChunkSizeChars` | Minimum character threshold to avoid creating tiny fragments during splitting | Increase if documents tend to produce many tiny fragments; check impact on boundaries |
| `minChunkLengthToEmbed` | Minimum length threshold for a segment to be passed to embedding | Avoids indexing segments with just a few characters or no meaningful content |
| `maxNumChunks` | Limit on the number of chunks produced in one document-processing pass | Protects resources and detects anomalous documents; log when hit |
| `keepSeparator` | Controls whether separators used for splitting are retained | Keeping separators can keep output natural and preserve punctuation/boundaries |

Parameter names and exact behavior must be confirmed against your version. In particular, `minChunkSizeChars` and `minChunkLengthToEmbed` are character-related thresholds and should not be mistaken for token limits.

### 3.2. Choosing an Initial chunkSize

You can start with a moderate size, such as the 800-token illustrative config above, and measure results on a real question set. Tune size according to content:

- Reference docs with short sections where answers typically rely on a single clause: try smaller chunks for more focused results.
- Conceptual explanations requiring multiple linked sentences: try larger chunks to preserve the full argument.
- Tables or record-like data: prioritize keeping a row with its headers and required context rather than sticking rigidly to a token count.
- Source code or configs: keep blocks, class names, functions, and related dependencies intact.

Do not increase `chunkSize` just because an answer looks incomplete. The root cause could be the reader, metadata, retrieval, reranking, or context assembly. Inspect chunks and retrieval results before changing parameters.

### 3.3. Boundaries and Separators

A splitter can leverage newlines, punctuation, or separators to pick clean split points. `keepSeparator` affects whether those separators remain in the output. In Vietnamese documents, periods, colons, semicolons, and newlines often carry structural meaning; stripping them carelessly makes text hard to understand.

Not every structure can be handled by a general-purpose token splitter. Tables, nested lists, section headings, code blocks, or form data may require preprocessing or specialized splitters before applying token limits.

### 3.4. Overlap Is Not Always a Parameter of TokenTextSplitter

Overlap is content repeated between two consecutive chunks to reduce the risk of a concept being sliced across a boundary. It helps when an answer requires combining the end of one passage and the start of the next. However, overlap increases embedded tokens and storage, and can produce near-duplicate search results.

Do not assume every version of `TokenTextSplitter` exposes an overlap parameter. If product requirements demand explicit overlap, verify the API of your version or implement a supplementary transformer. Either way, inspect actual chunks to avoid excessive duplication and ensure positional metadata remains accurate.

## 4. Preparing Documents Before Splitting

Before calling the splitter, verify that each input `Document` has valid content and source metadata. A minimal contract might include:

| Field | Purpose |
|---|---|
| `document_id` | Identifies the original document |
| `document_version` | Distinguishes current content from older versions |
| `source_uri` | Links back to the source document |
| `source_type` | Identifies PDF, HTML, DOCX, or other source types |
| `tenant_id`, `access_groups` | Preserves access-control scope |
| `page_number` or `section_path` | Supports locating evidence |

Permission fields must be populated from an authenticated document management system. Never take tenant or access group values from document text or self-declared client requests.

Example of creating an input `Document`:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("document_id", "policy-hr-042");
metadata.put("document_version", "7");
metadata.put("source_uri", "knowledge://policies/hr-042");
metadata.put("source_type", "pdf");
metadata.put("tenant_id", "company-a");
metadata.put("page_number", 8);

Document source = new Document(
    "policy-hr-042:v7:source-page-8",
    extractedText,
    metadata
);
```

This snippet illustrates the data contract. Constructors and accessors on `Document` should match your project's Spring AI version. If a reader returns one `Document` spanning multiple pages, store location info at a granular enough level so downstream transformers can determine which page or range a chunk belongs to.

## 5. Splitting Documents and Inspecting Output

After configuring the splitter, run it on a representative document set and inspect the results before indexing.

```java
List<Document> chunks = splitter.apply(sourceDocuments);

for (int index = 0; index < chunks.size(); index++) {
    Document chunk = chunks.get(index);
    String text = chunk.getText();

    System.out.printf(
        "chunk=%d id=%s chars=%d metadata=%s%n",
        index,
        chunk.getId(),
        text == null ? 0 : text.length(),
        chunk.getMetadata()
    );
}
```

This snippet demonstrates inspecting IDs, character lengths, and metadata. Getters or constructors may vary by version. In production environments, avoid printing full text and sensitive metadata to logs; log only IDs, lengths, source types, page numbers, chunk counts, and necessary warnings. You can store masked samples in test environments so developers can inspect boundaries.

### 5.1. Checking Counts and Content

For each input document, check:

- Whether chunks were produced at all.
- Whether the chunk count stays within expected bounds.
- That there are no empty chunks or chunks containing only punctuation or repeated headers/footers.
- That chunks are not cut in the middle of an identifier, clause number, or critical table value.
- That sentences and paragraphs at boundaries remain intelligible.
- That important content from the source document was not dropped during splitting.

Character counts help summarize length distributions, but they do not prove a chunk is within `chunkSize` tokens. When you need exact token-limit verification, use a tokenizer compatible with the active splitter algorithm and version. Never compare character counts directly against token settings.

### 5.2. Checking Metadata and Lineage

After splitting, each chunk must still carry enough information to trace back to its source and enforce permissions. Depending on the reader and splitter, verify:

- `document_id`, `document_version`, and `source_uri` are preserved accurately.
- `tenant_id` and `access_groups` are not lost or altered.
- Chunk IDs are unique within the collection/index scope.
- `chunk_index` reflects the true order if the application appends this field itself.
- Page or section location matches the chunk's content.
- Metadata from the first input document is not accidentally stamped onto chunks from other documents.

Some transformers copy input metadata, yet applications must still verify this behavior with contract tests for the pinned version. If you need deterministic chunk IDs or extra metadata, add a post-processing step after the splitter to assign IDs and validate lineage.

### 5.3. Example Post-Processing to Assign Chunk IDs

```java
List<Document> addChunkIds(List<Document> chunks) {
    List<Document> result = new ArrayList<>();

    for (int index = 0; index < chunks.size(); index++) {
        Document chunk = chunks.get(index);
        Map<String, Object> metadata =
            new HashMap<>(chunk.getMetadata());

        String documentId = (String) metadata.get("document_id");
        String version = (String) metadata.get("document_version");
        if (documentId == null || version == null) {
            throw new IllegalStateException(
                "Chunk is missing document identifier or version"
            );
        }

        String chunkId = documentId + ":" + version + ":" + index;
        metadata.put("chunk_id", chunkId);
        metadata.put("chunk_index", index);
        metadata.put("parent_document_id", documentId);

        result.add(new Document(chunkId, chunk.getText(), metadata));
    }

    return result;
}
```

This is a simple post-processing example when the chunk list belongs to a single document. If `chunks` spans multiple documents, group by `document_id` and `document_version` before numbering; otherwise, order and IDs will not reflect the proper scope. Adapt the `Document` API to your Spring AI version.

## 6. Evaluating Whether Chunks Fit User Questions

A chunk that looks tidy is not automatically useful for RAG. Evaluate against real questions users will actually ask. Every question in your test suite should identify expected ground-truth documents or evidence spans.

Example with an HR policy document:

| Question | Required Chunk Characteristics |
|---|---|
| How many days of annual leave do employees get? | Preserves the number, unit, eligible group, and related conditions |
| How far in advance must leave be requested? | Does not separate notice period from exceptions or applicability rules |
| Does the policy apply to probationary employees? | Keeps the heading or scope of applicability together with the rule text |
| What are the steps to request leave? | Preserves the step list and execution order |

If a chunk contains only a number without the target group or conditions, retrieval might match the keywords while the LLM lacks sufficient grounds to answer. You can solve this by adjusting boundaries, embedding headings into text, adding parent context, or fetching adjacent chunks at retrieval time.

### 6.1. Metrics to Track

| Metric | Meaning | Warning Signs |
|---|---|---|
| Chunks per document | Fragmentation level | Sudden spikes may indicate parser text duplication or overly small chunks |
| Mean character length and percentiles | Output size distribution | Many very short chunks or a few excessively long chunks |
| Empty or filtered chunk rate | Input quality | Reader or normalization may be producing unusable output |
| Metadata completeness | Share of chunks with required fields | Missing source, version, or permissions breaks citations and filters |
| Recall@K | Whether true evidence appears in top K | Low values may stem from chunk boundaries, embeddings, or retrieval |
| Precision@K | Whether top K results are truly relevant | Low values may stem from multi-topic chunks or overly broad queries |
| Citation validity | Whether cited sources exist and point accurately | Low values usually relate to metadata lineage or source mapping |

Do not blame chunk size for every low retrieval score. Adjust one variable at a time in a controlled manner: keep the embedding model and retrieval settings fixed while comparing chunking; only later test combinations with other factors.

### 6.2. Testing Multiple Configurations

Create an evaluation dataset with identical documents and questions, then run multiple splitter configurations, for example:

| Experiment | Target Chunk Size | Purpose |
|---|---:|---|
| A | 400 tokens | Test focused passage retrieval |
| B | 800 tokens | Balanced baseline for comparison |
| C | 1,200 tokens | Test retention of longer context |

These numbers are only experimental configurations. Pick the final value based on Recall@K, Precision@K, answer quality, citations, vector count, and embedding cost. A config with high Recall but low Precision may flood the context with noisy content.

When comparing runs, record the Spring AI version, relevant tokenizer or model, splitter configuration, parser version, and document checksums. Without tracking these variables, results across runs cannot be reliably compared.

## 7. Content Types Requiring Special Handling

### 7.1. Headings and Multi-Level Content

If a chunk contains body text without its heading, readers and models may not know what topic the passage covers. You can prepend the heading path to the chunk's text or retain `section_path` in metadata. When assembling context, display concise helpful headings so the model understands the scope.

### 7.2. Tables and Structured Data

Do not blindly split tables by token count. Keep headers paired with their corresponding data rows, or serialize each row into labeled prose. For long tables, chunk by groups of rows and retain `sheet_name`, `row_start`, `row_end`, or equivalent coordinates.

### 7.3. Code Blocks and Configuration

Source code usually needs to keep blocks, file names, classes, or functions intact. If a block exceeds the limit, split along syntactic or function boundaries and retain file-path metadata. Chunks should not separate a config line from its property prefix or enclosing section.

### 7.4. Lists and Procedures

For multi-step procedures, preserve step numbering and relationships between steps. If a list must be split, attach the heading or workflow label to each chunk so context is not lost. Avoid merging steps from two different workflows merely because they appear next to each other in the document.

## 8. Writing Chunks to the Vector Store

Only index chunks after they pass content and metadata validation. Example:

```java
List<Document> chunks = splitter.apply(sourceDocuments);
List<Document> indexedChunks = addChunkIds(chunks);

assertChunkContract(indexedChunks);
vectorStore.add(indexedChunks);
```

`assertChunkContract` is an application validation helper, not a Spring AI API. In production, wire validation into the ingestion pipeline and route non-compliant documents to an error or quarantine state. Never proceed with indexing if a chunk lacks mandatory access-control metadata.

When updating a document, delete or invalidate chunks from previous versions by `document_id` and `document_version`. Chunk IDs should be deterministic within a single ingestion pass so retries do not create duplicates. If you change the splitter or chunk size, the new chunk layout will differ; index into a new version or collection, validate, and only then cut retrieval traffic over to the new data.

## 9. Testing TokenTextSplitter

A useful test suite verifies splitter behavior across diverse content types rather than checking just one short paragraph.

Test fixtures should include:

- Vietnamese text with diacritics, punctuation, and long paragraphs.
- Documents with headings, nested lists, and short paragraphs.
- Tables with headers, multiple rows, and units of measurement.
- Code blocks, JSON, or configs with brackets and special symbols.
- Text with extra whitespace, blank lines, and Unicode characters.
- Empty documents or documents containing only headers/footers.
- Very long documents to test chunk-count limits.

Example basic invariant check:

```java
void verifyChunks(List<Document> chunks) {
    Set<String> ids = new HashSet<>();

    if (chunks.isEmpty()) {
        throw new IllegalStateException("No chunks were created");
    }

    for (Document chunk : chunks) {
        if (chunk.getId() == null || chunk.getId().isBlank()) {
            throw new IllegalStateException("Chunk is missing ID");
        }
        if (!ids.add(chunk.getId())) {
            throw new IllegalStateException("Duplicate chunk ID");
        }
        if (chunk.getText() == null || chunk.getText().isBlank()) {
            throw new IllegalStateException("Chunk is empty");
        }
        if (!chunk.getMetadata().containsKey("document_id")) {
            throw new IllegalStateException("Chunk is missing document_id");
        }
    }
}
```

Adjust getter and constructor names in the example to match your Spring AI version. Comprehensive tests should also verify permission metadata, version, source location, ID uniqueness, and length distributions. If the splitter or transformer enforces a chunk-count cap, verify the system logs a warning when hitting the cap rather than treating the document as fully processed.

### 9.1. Verifying No Content Is Lost

For a plain text document, verify that critical passages appear in the output chunks. Avoid always concatenating chunks and asserting exact string equality, since splitters may normalize separators or whitespace. Instead, assert the presence of headings, clause codes, numbers, and key sentences that retrieval needs to find.

For tables or code, verify relationships between fields and blocks. For paginated PDFs, verify chunks retain the correct page numbers. These checks reflect real-world utility far better than comparing chunk counts alone.

### 9.2. Verifying Retrieval Capability

After writing chunks to a test vector store, run known queries and confirm that expected evidence appears in top K. Also test cases where no answer exists in the documents so the system does not retrieve topically adjacent passages and hallucinate.

If results fall short, inspect in order: reader output text, chunk boundaries, metadata, embedding model, permission filters, top K, and reranking. Change chunk size only when evidence shows the splitting strategy is the culprit.

## 10. Common Pitfalls and How to Tune

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Chunks too short and numerous | Split thresholds or input contains many short paragraphs | Inspect reader, separators, and minimum thresholds |
| Chunks contain multiple topics | Size too large or document lacks clear headings | Reduce chunk size or split by structure first |
| Answers miss conditions | Boundary separated condition from main rule | Retain heading/context, increase size appropriately, or fetch neighboring chunks |
| Tables hard to retrieve | Headers separated from data rows | Convert rows to labeled text or use a table-aware splitter |
| Citations point to wrong page | Location metadata not updated after split | Attach location at page/section level and add contract tests |
| Heavy chunk duplication | Excessive overlap or reader produces duplicate content | Reduce repetition, deduplicate, and check headers/footers |
| Sudden spike in chunk count | Parser changed, duplicated docs, or overly small config | Compare parser versions, checksums, and size distributions |
| Some documents truncated | Hit `maxNumChunks` or processing limit | Log warning, raise limit safely, or split ingestion into parts |

There is no single optimal configuration for every source. Store configurations per document group when needed—for instance, policy documents, technical guides, and data tables may each need different splitting strategies. Selecting a configuration must be backed by benchmark questions and metrics.

## 11. Recommended Workflow

When integrating `TokenTextSplitter` into a Spring AI ingestion pipeline, follow this sequence:

1. Pick representative documents for each source type and inspect reader output.
2. Identify the embedding model's token limit and the LLM's context budget.
3. Configure `TokenTextSplitter` with an initial size and version-appropriate thresholds.
4. Run the splitter and record stats on chunk counts, lengths, IDs, and metadata.
5. Read start/end samples and boundary regions to spot broken splits.
6. Confirm lineage, tenant, version, and source location are preserved accurately.
7. Index into a test vector store and run the evaluation question set.
8. Compare configurations, record results, and only then select a config for production ingestion.

Any change to chunk size, parser, tokenizer, or Spring AI version can alter chunk counts and content. Persist the configuration version alongside `ingestion_id` so results remain reproducible and traceable.

## Conclusion

`TokenTextSplitter` splits `Document`s into chunks by token limits in preparation for embedding and retrieval. Settings such as `chunkSize`, minimum thresholds, max chunk caps, and separator retention must be understood according to your Spring AI version's API. After splitting, inspect content, boundaries, metadata, IDs, and source locations, then evaluate with real questions and retrieval metrics. Good chunks preserve enough context to locate exact evidence, remain traceable, and fit the processing budget of the entire pipeline.
