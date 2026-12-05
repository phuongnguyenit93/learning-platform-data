# Handling Chunks That Are Too Short, Too Long, or Contain Only Duplicate Content

Splitting documents into chunks is a critical step in a Retrieval-Augmented Generation (RAG) application. Chunks that are too long can span multiple topics and push noisy content into the context. Chunks that are too short can lose the subject or conditions needed to understand a fact. Duplicate chunks increase vector counts, embedding costs, and the risk of the same content occupying multiple slots in search results.

In Spring AI, `TokenTextSplitter` provides token-based document splitting, while `DocumentTransformer` lets you add custom rules to validate, merge, filter out, or enrich chunks. There is no single optimal chunk size for every document type. Look at source structure, query patterns, embedding model limits, and retrieval evaluation results to decide how to handle them.

This lesson focuses on three recurring problems: chunks that are too short, chunks that are too long, and duplicate chunks. The goal is to produce a set of `Document`s with just enough context, zero lost facts, intact provenance, and verifiability before writing to the `SPRING_AI_RAG` vector store.

## 1. Why Does Chunk Quality Affect RAG?

A RAG pipeline typically searches for document segments close to the query and places them into the LLM prompt. The vector store does not understand the original document's full structure; it searches over individual embedded `Document`s or chunks. Thus, splitting determines what content gets represented and discovered.

A good chunk should satisfy these requirements:

- Focus on a single searchable topic or idea.
- Include enough subject, conditions, units, and timeframes to be understood independently.
- Stay within the embedding model's input limit and the context budget.
- Retain metadata to trace back to document, page, section, and version.
- Avoid heavily repeating content already present in other chunks.
- Preserve critical facts such as negations, exceptions, numbers, and relationships across table cells.

Consider a policy passage:

~~~text
Refund Request Deadline
Customers may submit a request within 30 days from the delivery date.
Products must be unused and in their original packaging.
Digital gift cards are non-refundable.
~~~

If each line is split into an independent chunk, the sentence "within 30 days from the delivery date" loses sight of the fact that it refers to refund requests. If an entire long chapter is packed into one chunk, a query about refund eligibility may pull in unrelated content. If the same passage is ingested multiple times, top-k results may fill with duplicates instead of distinct evidence.

### Three Problem Categories

| Chunk Issue | Symptoms | Impact on RAG |
|---|---|---|
| Too short | Only a heading, a phrase, a stray line, or missing subject | Embeddings lack context; retrieval may miss or return hard-to-interpret snippets |
| Too long | Spans multiple sections/topics, exceeds token budget, or includes unrelated ideas | Vectors blend multiple topics; context wastes tokens and answers struggle to cite evidence |
| Duplicate | Identical or near-identical text, repeated headers/footers, or overlap-induced copies | Wastes storage and embedding calls; top-k gets crowded by the same content |

A chunk cannot be judged by character count alone. A short line like "Non-refundable" can be a crucial condition that must be preserved. A long passage can still be valid if it constitutes a single cohesive regulatory clause. Combine size, structure, and meaning.

## 2. Measure Before Tuning

Before changing splitter settings, measure the current chunk set. Without a baseline, it is hard to tell whether a change improved retrieval or merely altered record counts.

Collect the following metrics:

| Metric | Meaning |
|---|---|
| Chunk count | Total `Document`s after splitting |
| Token size | Token count per chunk using the matching tokenizer |
| p50/p95 percentiles | Typical chunk size and upper-tail large chunks |
| Empty chunks | `Document`s with no useful content after normalization |
| Very short chunks | Segments below a chosen screening threshold |
| Oversized chunks | Segments exceeding target limits or model budgets |
| Exact duplicate rate | Chunks with identical hashes within the same document/version scope |
| Near-duplicate rate | Pairs of chunks with near-identical text per a chosen similarity metric |
| Missing metadata | Chunks lacking required `docId`, `source`, `version`, or location fields |

Measure sizes with a tokenizer matching the target model. Character count is only a quick screen because Vietnamese text, source code, numeric tables, and other languages have different character-to-token ratios. If the embedding model enforces its own token limit, use that limit when capping maximum chunk size.

Never choose thresholds from a single example. Build a representative sample spanning prose, headings, tables, lists, code snippets, and multi-page documents. Measure the size distribution before and after every change.

## 3. Handling Chunks That Are Too Short

Overly short chunks commonly appear when splitting by line or naive delimiters, when headings get detached from their bodies, or when parsers emit many tiny `Document`s. A short chunk can lack its subject, conditions, or link to the preceding sentence.

### Common Warning Signs

- A chunk contains only a heading such as "Conditions" or "Exceptions."
- A chunk contains only a number or a unit.
- A sentence is split into fragments, losing its subject.
- A chunk contains only headers/footers or page numbers.
- A chunk becomes tiny after stripping repeated content or junk characters.

For example, these two chunks are hard to use independently:

~~~text
Chunk A:
Processing Time

Chunk B:
5 to 7 business days after the request is approved.
~~~

Chunk B does not say what is being processed. You can merge the heading with the explanatory sentence:

~~~text
Refund Processing Time
Once a refund request is approved, the funds are processed within 5 to 7 business days.
~~~

### How to Handle Them

**Merge with an adjacent chunk sharing the same context.** If a chunk holds only a heading or a short sentence, merge it into the following paragraph in the same section. Merge only when both share the same document, version, section, and permission scope. Never merge across chapter or clause boundaries merely because a chunk is small.

**Keep headings with body content.** When splitting by heading, embed the parent heading or breadcrumb into the chunk text. For example, `Refund Policy > Processing Time` gives a short passage context without merging an entire chapter.

**Keep short yet meaningful chunks.** A warning, negative condition, or brief definition may need to exist on its own. Do not discard it merely because it falls below a character threshold. Attach the section name and source so the passage remains intelligible.

**Discard uninformative chunks.** Segments containing only page numbers, control characters, divider lines, or decorative headers/footers can be dropped after verifying they carry no business meaning.

**Handle tables structurally.** A table row may be short while carrying a critical key/value pair. Keep column names or table titles with the row instead of arbitrarily merging multiple rows.

### Merging Rules Must Respect Boundaries

Before merging, check at minimum:

1. Do both chunks share the same `docId` and `version`?
2. Are they in the same section or directly adjacent within the same subsection?
3. Do they share the same `tenant`, `accessGroup`, and permission scope?
4. Will merging exceed the embedding model's token limit?
5. Does the merged result preserve headings, clause numbers, and source ordering?

If the answer to any source or permission check is no, do not merge. If merging would make the chunk too long, keep the chunk short and attach the required heading/context instead.

## 4. Handling Chunks That Are Too Long

Overly long chunks typically appear when an entire file or page is stored as one `Document`, parsers drop section boundaries, or splitters use sizes larger than retrieval requires.

Long chunks introduce several problems:

- Embeddings must compress multiple ideas into a single vector.
- A query on one topic may match incidental content inside the chunk.
- Prompts pull in irrelevant text and waste tokens.
- Answers struggle to pinpoint which sentence or passage actually supports a claim.
- Part of the evidence may get truncated when context exceeds limits.

### Choose Split Points by Structure

Prioritize meaningful boundaries:

1. Chapter or heading.
2. Section and subsection.
3. Paragraph.
4. Sentence.
5. Token or character limit, as a last resort.

If a section is long, split by paragraphs or sentences while keeping the parent heading in every chunk. For tables, keep column headers and related rows together. For source code, prefer splitting by class, method, or logical block rather than cutting mid-expression.

### Using TokenTextSplitter in Spring AI

`TokenTextSplitter` is a `DocumentTransformer` that splits a list of `Document`s by token size. Example:

~~~java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(600)
    .withMinChunkSizeChars(200)
    .withMinChunkLengthToEmbed(20)
    .withMaxNumChunks(5000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.transform(sourceDocuments);
~~~

The values in this example are starting points for testing. Measure with a tokenizer and evaluate against a representative question set.

- `withChunkSize` sets the target chunk size in tokens.
- `withMinChunkSizeChars` helps control small fragments when the splitter looks for break points.
- `withMinChunkLengthToEmbed` sets the minimum character threshold for a segment to be retained for embedding.
- `withMaxNumChunks` caps the number of chunks produced in one pass.
- `withKeepSeparator` controls whether separators remain in chunk content.

Verify exact names and configuration options against your active Spring AI version. Never assume every version exposes identical builder options.

### Never Split Purely by Character Count

Cutting every N characters can bisect sentences, identifiers, URLs, expressions, or numeric values. If you must fall back to a character limit because the source environment lacks a tokenizer, look for the nearest punctuation, newline, or word boundary. Then re-check the chunk with the embedding model's tokenizer.

### Target Size and Hard Maximum

Target size keeps most chunks reasonably uniform in length. A hard maximum protects the pipeline from abnormally long sections. You can apply these rules:

- Chunk within target range: keep intact if well-structured.
- Slightly long chunk: split at the nearest paragraph/sentence boundary.
- Chunk exceeding model limit: must split further or reject processing.
- Short yet meaningful chunk: retain and enrich with context.

Never increase chunk size just to lower vector counts. Doing so may trim storage costs while hurting retrieval precision and inflating tokens per answer.

## 5. Handling Duplicate Chunks

Duplicates can arise from several sources:

- Documents ingested multiple times.
- Multiple files containing identical content.
- Headers/footers or boilerplate clauses repeated on every page.
- Chunk overlap intentionally repeating boundary sentences.
- Two document versions sharing nearly identical text.
- Parsers extracting a content region multiple times.

Identify the type of duplication before removing anything. Two identical passages are not always safe to delete.

### Distinguishing Types of Duplication

| Type | Example | Handling |
|---|---|---|
| Exact duplicate in same doc/version | Same passage appears twice due to ingestion retry | Deduplicate by identifier and hash |
| Repeated header/footer | Company name and page number repeated on every page | Detect high-frequency boundary lines; move useful info to metadata |
| Overlap between adjacent chunks | Trailing sentences of one chunk appear at start of next | Keep overlap modest; strip overlap when assembling context |
| Near-duplicate | Two passages differ by a few words or formatting | Use text comparison or validated near-duplicate algorithms |
| Identical text from different sources | Two independent docs cite the same regulation | Preserve provenance; merge only if source policy permits |

### Exact Deduplication Using Hashes

A straightforward approach normalizes Unicode and whitespace, then computes a SHA-256 hash. Compare only within the same tenant, access scope, document, section, and version to avoid deleting distinct content that happens to share wording across independent sources or contexts.

Example Java helper:

~~~java
static String normalizedText(String text) {
    return Normalizer.normalize(text, Normalizer.Form.NFC)
        .replaceAll("\\s+", " ")
        .trim();
}

static String sha256(String value) throws NoSuchAlgorithmException {
    byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(value.getBytes(StandardCharsets.UTF_8));
    return HexFormat.of().formatHex(digest);
}

static List<Document> deduplicateExact(List<Document> documents)
        throws NoSuchAlgorithmException {
    Map<String, Document> unique = new LinkedHashMap<>();
    int index = 0;

    for (Document document : documents) {
        Map<String, Object> metadata = document.getMetadata();
        String docId = Objects.toString(metadata.get("docId"), "");
        String source = Objects.toString(metadata.get("source"), "");
        String version = Objects.toString(metadata.get("version"), "unversioned");
        String tenantId = Objects.toString(metadata.get("tenantId"), "public");
        String accessGroup = Objects.toString(metadata.get("accessGroup"), "");
        String section = Objects.toString(metadata.get("section"), "");

        // Missing source identifier: keep intact, do not lump into an "unknown" group.
        String identity = !docId.isBlank() ? docId : source;
        if (identity.isBlank()) {
            unique.put("unidentified-" + index++, document);
            continue;
        }

        String contentHash = sha256(normalizedText(document.getText()));
        String key = tenantId + "|" + accessGroup + "|" + identity
            + "|" + version + "|" + section + "|" + contentHash;
        unique.putIfAbsent(key, document);
    }

    return new ArrayList<>(unique.values());
}
~~~

Required imports include `Normalizer`, `StandardCharsets`, `MessageDigest`, `NoSuchAlgorithmException`, `HexFormat`, `Map`, `Objects`, `LinkedHashMap`, `ArrayList`, and `List`. The example uses modern Java APIs; on older Java versions, replace `HexFormat` with an appropriate hex encoder.

Hashing detects identical content only after the chosen normalization step. Never blindly lowercase or strip punctuation, as casing, punctuation, and symbols can alter product codes, clauses, or meaning. Whenever discarding a duplicate, write a dedupe report recording the retained chunk, dropped chunk, `docId`, `version`, and source location to preserve auditability.

### Detecting Near-Duplicates

Two passages may differ by a few characters while conveying nearly identical content—for instance, one includes an updated date or minor rewording. You can use:

- Similarity over character or word n-gram sets.
- MinHash or locality-sensitive hashing to surface candidates.
- Cosine similarity between embeddings as a candidate-detection signal.
- Structural and source metadata comparisons before deciding to merge.

High embedding similarity alone is not enough to declare two chunks duplicates. Two passages on the same topic may differ in conditions, effective dates, or numeric values. For policies and legal documents, preserve these differences and evaluate authority/versioning.

A safe workflow finds near-duplicate candidates, compares text and metadata, and merges only after confirming identical logical source and version. Keep a provenance map of all merged chunks.

### Stripping Repeated Headers and Footers

If a line appears on nearly every page, it is likely a header or footer. Count line frequencies per document, normalize whitespace, and detect repeated lines at page tops/bottoms. However, never strip chapter titles, clause numbers, or effective dates solely because they repeat frequently.

One option is moving document title, page number, and publication date into metadata, then stripping decorative boilerplate from chunk text. This cuts noise while retaining traceability.

## 6. Overlap: Preserving Context Without Over-Duplication

Overlap is content repeated between two adjacent chunks. For example, the first chunk ends with two sentences and the next chunk begins with those same two sentences. The goal is avoiding lost context when a boundary splits an idea.

Too little overlap can leave sentences disconnected. Too much overlap causes many chunks to share identical content, inflating vector counts and causing top-k results to fill with near-identical hits.

When choosing overlap:

- Start with a small overlap relative to chunk size.
- Prefer keeping whole related sentences or paragraphs intact rather than enforcing a rigid percentage.
- Track how many sentences repeat across adjacent chunks.
- Check whether top-k returns multiple neighboring chunks differing only slightly.
- During context assembly, strip overlapping text already present in a prior chunk when ordering and provenance are verified.

Overlap is not a cure-all for tiny chunks. If a chunk contains only a heading, attach the heading to its section content. If a chunk is too long, split by structure. Never increase overlap just to mask broken boundary handling.

## 7. Building a DocumentTransformer for Custom Rules

`TokenTextSplitter` handles size-based splitting. Business rules such as dropping empty segments, detecting hash duplicates, attaching breadcrumbs, or recording dedupe reports can live in an application transformer.

A transformer can execute these steps in order:

1. Normalize newlines and Unicode without altering facts.
2. Drop empty `Document`s or segments containing only meaningless characters.
3. Validate required metadata.
4. Run the splitter on long documents.
5. Flag short chunks for merging or review.
6. Detect exact duplicates within the same `docId`/`version`.
7. Record reports on merged or dropped chunks.
8. Return qualifying `Document`s to the embedding step.

Example service orchestration:

~~~java
List<Document> extracted = reader.read();

List<Document> normalized = normalizer.transform(extracted);

List<Document> split = tokenTextSplitter.transform(normalized);

List<Document> deduplicated = deduplicateExact(split);

List<Document> accepted = chunkQualityGate.apply(deduplicated);

vectorStore.write(accepted);
~~~

In this example, `normalizer` and `chunkQualityGate` are application-defined components; `deduplicateExact` is the helper shown earlier. With real data, a quality gate should not automatically delete every short chunk. It should support at least three outcomes—`ACCEPT`, `MERGE_OR_REVIEW`, and `REJECT`—along with explicit reasons.

### Classifying Chunks by Action

| Decision | Example Condition | Action |
|---|---|---|
| ACCEPT | Sufficient context, within token limit, valid metadata | Allow embedding |
| MERGE | Too short with an adjacent chunk in the same section | Merge and re-measure size |
| SPLIT | Too long or spans multiple topics | Split by heading/paragraph/sentence |
| DEDUPLICATE | Duplicate hash within same source and version | Keep canonical copy; record provenance |
| REVIEW | Near-duplicate, missing metadata, or unclear structure | Route to human review |
| REJECT | Empty, pure boilerplate, or invalid source | Exclude from index; log reason |

Persist statuses and reasons in ingestion reports. Whenever a chunk is excluded, you should know why and be able to reproduce that decision later.

## 8. Preserving Metadata and Provenance When Merging or Splitting

When splitting one `Document` into multiple chunks, each chunk must retain source metadata such as `docId`, `source`, `version`, `page`, or `section`. When merging multiple chunks, identify which metadata is shared and which must be represented as a collection of values.

Never merge two chunks from different tenants or permission scopes. Never merge two versions of a document solely because their text looks similar. When merging segments across pages, retain the list of source pages or link to a provenance registry.

Fields to consider:

| Field | Meaning |
|---|---|
| docId | Original document |
| version | Content version |
| source | Source path or identifier |
| section | Heading/section containing the chunk |
| pageStart/pageEnd | Page range if chunk spans multiple pages |
| chunkIndex | Chunk order within the document |
| chunkId | Stable identifier of the chunk |
| contentHash | Hash after normalization |
| transformVersion | Version of normalization/chunking rules |

Stable chunk IDs make ingestion idempotent across retries without creating duplicates. Construct IDs from `docId`, `version`, `section`, and `chunkIndex`, or another stable business key. If chunking rules change, `transformVersion` distinguishes which configuration built which index.

## 9. Verifying Results After Tuning

Do not conclude a configuration is better simply because chunk counts fell or sizes look uniform. Verify whether retrieval and answer quality actually improved.

### Chunk-Level Checks

- No empty chunks or boilerplate-only chunks remain.
- Short chunks are self-explanatory or enriched with headings/context.
- Long chunks stay within embedding limits and prompt budgets.
- Chunks never slice apart negations, conditions, numbers, and units.
- Exact duplicates are handled strictly within source/version scope.
- Metadata and source ordering remain intact.

### Retrieval-Level Checks

Use a benchmark question set with verified answers. For each question, record expected documents and chunks. After changing chunk size, overlap, or deduplication, compare:

- `Recall@k`: does the required evidence appear in top-k?
- `Precision@k`: how many top results are genuinely relevant?
- `MRR` or `nDCG`: how highly is key evidence ranked?
- Unique-source ratio: do top-k results come from diverse independent sources/segments or mostly duplicates?
- Context token count: did total prompt tokens drop?
- Answer correctness and citation accuracy: are answers accurate and properly cited?

A high deduplication rate is not automatically good. If the system accidentally strips clauses across different versions, retrieval may lose essential evidence. Evaluate both accuracy and traceability.

### Testing Edge Cases

Your test suite should cover:

1. Short heading followed by an explanatory paragraph.
2. Short yet critical negative statement.
3. Table with short rows and column headers.
4. Section longer than the chunk limit.
5. Repeated headers/footers across multiple pages.
6. Two near-identical passages with different effective dates.
7. Overlap content between two adjacent chunks.
8. Two independent documents containing identical wording.
9. Documents spanning multiple tenants or `accessGroup`s.
10. Document re-ingested after a retry.

## 10. Practical Example With a Refund Policy

Suppose a source document reads:

~~~text
Refund Policy

1. Deadline
Customers may submit a refund request within 30 days from the delivery date.

2. Eligibility Conditions
Products must be unused and in their original packaging.

3. Exceptions
Digital gift cards are non-refundable.
~~~

A flawed split might yield:

| Chunk | Content | Problem |
|---|---|---|
| C01 | Refund Policy | Title only |
| C02 | 1. Deadline | Too short, lacks facts |
| C03 | Customers may submit a refund request within 30 days... | Valid if full sentence is preserved |
| C04 | 2. Eligibility Conditions | Standalone heading |
| C05 | Products must be unused... | Needs section name to understand condition |
| C06 | 3. Exceptions | Standalone heading |
| C07 | Digital gift cards are non-refundable. | Short sentence, yet critical fact |

Recommended handling:

- Merge C01 and C02 into a breadcrumb or heading for C03.
- Keep C03 with full text and metadata `section=refund-period`.
- Attach the heading "Refund Eligibility Conditions" to C05.
- Retain C07 because it is a crucial exception; attach the heading "Refund Exceptions."
- Never merge C07 into an unrelated section merely to pad size.

If the document contains additional clauses, use a splitter to break long sections into smaller chunks. If two pages share the same footer, strip the footer from text while retaining page numbers in metadata.

Create verification questions:

| Question | Expected Evidence |
|---|---|
| How long do I have to request a refund? | C03, deadline section |
| What condition must the product meet? | C05, eligibility section |
| Are digital gift cards refundable? | C07, exceptions section |
| When did the refund policy take effect? | Answer only if source provides effective-date metadata |

After writing to `VectorStore`, verify top-k results and citations. Specifically, the exception question must retrieve C07 even though that chunk is short. If a quality gate drops every chunk under 100 characters, the system risks losing this critical clause.

## 11. Hands-On Exercise

1. Select a document containing headings, multiple sections, tables, and headers/footers.
2. Run the reader and save the original `Document` list along with metadata.
3. Run `TokenTextSplitter` to establish a baseline; record chunk counts and token distribution.
4. Identify chunks containing only headings, page numbers, or subjectless sentences.
5. Merge short chunks within the same section; keep short yet critical conditions separate.
6. Find oversized chunks; split by heading, paragraph, or sentence.
7. Compute hashes to detect exact duplicates within the same `docId`/`version`.
8. Detect repeated headers/footers and inspect near-duplicate content.
9. Preserve provenance for every merged or discarded chunk.
10. Write the updated chunk set to a test index and run the verification question set.
11. Compare `Recall@k`, `Precision@k`, context token count, citations, and embedding cost.
12. Pick the configuration with strong retrieval quality and record `transformVersion`.

The exercise succeeds when you can explain why each chunk was kept, merged, split, deduplicated, or routed to review; demonstrate that critical facts remain retrievable; and trace every chunk back to its source after transformation.

## 12. Checklist Before Writing Chunks to VectorStore

- [ ] Sizes measured using a tokenizer matching the embedding model.
- [ ] Empty or boilerplate-only chunks handled.
- [ ] Short chunks are meaningful or enriched with headings/context.
- [ ] No merging across section, version, tenant, or permission boundaries.
- [ ] Long chunks split by structure without breaking facts apart.
- [ ] Overlap preserves context without excessive duplication.
- [ ] Exact duplicates checked within source and version scope.
- [ ] Near-duplicates reviewed rather than deleted on embedding similarity alone.
- [ ] Repeated headers/footers handled while preserving source metadata.
- [ ] Every chunk retains required `docId`, `source`, `version`, and location.
- [ ] Merged or dropped chunks have provenance and reason logs.
- [ ] Retrieval and answer evaluation run against a benchmark question set.
- [ ] Splitter, dedupe configuration, and `transformVersion` recorded.

Handling short, long, and duplicate chunks is a balancing act among context, retrieval precision, traceability, and cost. With measurable criteria, clear transformation rules, and verification questions, a `SPRING_AI_RAG` pipeline can produce clean units for embedding and supply stronger evidence to generation.
