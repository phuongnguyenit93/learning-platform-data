# Conditional Content Compression While Preserving Essential Facts

After retrieval, a Retrieval-Augmented Generation (RAG) application may receive many long, repetitive, or only partially relevant document passages. Passing all that content into the prompt increases tokens, latency, and cost; cutting text by character count can strip away conditions, exceptions, numbers, or critical explanations. Compression must reduce redundancy while retaining enough evidence for the model to answer accurately and for the application to cite sources.

In Spring AI, `DocumentPostProcessor` is the extension point for post-retrieval document processing. A processor can reorder, drop irrelevant documents, deduplicate, or compress the content of each `Document` before passing to prompt construction. Spring AI provides the abstraction and integration point; domain-appropriate compression rules are usually implemented by the application or chosen from a compatible integration.

Conditional compression means shrinking content only when the context set exceeds budget or contains substantial redundancy. If passages are already short and carry the needed evidence, keeping them intact is safer and cheaper than calling an additional model to summarize.

## 1. Why Compress Content After Retrieval?

Suppose the vector store returns 8 chunks of roughly 700 tokens each. Total context can exceed 5,000 tokens before adding the system prompt, conversation history, and question. Among them there may be:

- Passages repeating the same definition or clause.
- General introductions that do not help answer the specific question.
- Content related to the topic that does not contain the answer.
- A long passage where only one or two sentences hold the needed facts.
- Headers, footers, or lead-ins appearing across multiple chunks.

Good compression lowers input token count, places relevant facts in readable positions, and limits important information getting buried in a long context. However, overly aggressive compression can sever relationships between facts or leave the answer unsupported by the source.

For example, the source document states:

> After HR confirms the employee's termination date, the administrator must disable the employee's login access within 4 business hours. If the account is under a legal hold, only lock login access; data and logs must be preserved until Legal issues a further decision.

If compressed to "Disable account within 4 hours", the content loses the start trigger, the legal-hold exception, and the data-preservation requirement. An answer based on that compressed version could be wrong for exception cases.

## 2. Distinguishing Document Compression from Other Refinement Steps

Post-retrieval steps are often combined but serve distinct goals:

| Technique | Changes | Goal |
|---|---|---|
| Reranking | Changes document order | Bring relevant evidence to the front |
| Filtering | Drops whole documents failing criteria | Remove out-of-scope or unhelpful results |
| Deduplication | Merges or removes copies | Avoid repeating the same evidence |
| Compression | Condenses content inside a document | Keep essential parts in fewer tokens |
| Truncation | Cuts trailing text or enforces mechanical length caps | Cap input size; risks cutting off facts |

Compression does not replace reranking. A document may be highly relevant yet long, hence needing compression; another document may be short yet irrelevant, hence needing removal. Nor should taking the first 2,000 characters be mistaken for query-aware compression.

### Query Compression and Document Compression Are Different Tasks

Spring AI has `CompressionQueryTransformer` to condense conversation history and a follow-up question into a standalone query for retrieval. That component processes **the question and history before retrieval**. The topic of this lesson is compressing **retrieved `Document` objects after retrieval**, typically implemented via `DocumentPostProcessor`.

## 3. Position of Compression in the Spring AI Pipeline

`DocumentPostProcessor` belongs to the Post-Retrieval stage. It receives the query and the list of `Document` objects, then returns the processed list of documents. `RetrievalAugmentationAdvisor` can invoke one or more post-processors before passing context to the query augmenter.

```mermaid
flowchart TD
    A[Question] --> B[Query transformation]
    B --> C[DocumentRetriever]
    D[(Vector store / Search engine)] --> C
    C --> E[Candidate Document list]
    E --> F[Rerank and filter]
    F --> G[Deduplicate]
    G --> H{Context exceeds budget?}
    H -->|No| I[Keep original content]
    H -->|Yes| J[Conditional DocumentPostProcessor]
    J --> K[Verify facts and sources]
    K --> L[ContextualQueryAugmenter]
    I --> L
    L --> M[Chat model]
    M --> N[Answer and citations]
```

The practical order should be chosen based on your data. A pipeline typically filters and reranks first, deduplicates, and only then compresses the remaining documents. Compressing before removing irrelevant documents wastes cost on content that is never used.

## 4. DocumentPostProcessor in Spring AI

The interface lives in package:

```java
org.springframework.ai.rag.postretrieval.document
```

`DocumentPostProcessor` extends `BiFunction<Query, List<Document>, List<Document>>` and has the `process(...)` method. Input is the query plus the list of retrieved documents; output is the list of processed documents.

```java
public interface DocumentPostProcessor
        extends BiFunction<Query, List<Document>, List<Document>> {

    List<Document> process(Query query, List<Document> documents);
}
```

A processor may modify only text content while keeping order and metadata intact, or it may filter and reorder the list. With compression, preserve `Document.id`, source metadata, and locators. Fields such as `sourceId`, `sourceVersion`, `chunkId`, `pageNumber`, `pageStart`, `pageEnd`, or `sourceUri` are vital for mapping compressed content back to original evidence.

Spring AI describes `DocumentPostProcessor` as the place to rerank, remove irrelevant/duplicate documents, or compress content to reduce noise and redundancy. The API does not mandate a single compression algorithm. The development team must choose a compression approach, verify results, and measure the impact on RAG quality.

## 5. When to Compress and When to Keep Intact?

Do not invoke a compressor on every request. Set conditions based on token budget and retrieval quality.

| Condition | Appropriate action |
|---|---|
| Total context below budget, little duplication | Keep documents intact |
| A few documents exceed threshold | Compress long documents, keep short ones intact |
| Multiple chunks repeat the same rule | Deduplicate first, then assess whether compression is needed |
| Document contains tables, formulas, code, or numbers | Prefer controlled structural extraction; avoid free-form summarization |
| Documents conflict or belong to multiple versions | Keep each source/version separate; do not merge into one conclusion |
| Unclear which evidence is relevant | Rerank or filter before compressing |
| Compressor fails or output fails verification | Keep the original or flag error per policy |

Two thresholds can be used: `maxContextTokens` for total context and `maxDocumentTokens` per document. When total context exceeds the threshold, the processor compresses only long documents or those containing many irrelevant sentences. Thresholds should be measured using the active chat model's tokenizer; character count does not correspond directly to token count.

## 6. Facts That Must Be Preserved

Compression must keep details that can alter meaning or conclusions. Before selecting sentences or passages, identify these fact groups:

- **Subjects:** who acts, who approves, which entity or system is referenced.
- **Actions and states:** what must be done, what is allowed, prohibited, completed, or pending.
- **Numbers and units:** quantities, percentages, deadlines, currencies, capacities, and measurement units.
- **Timing and start conditions:** before/after which event, starting from what time, business days vs. calendar days.
- **Scope:** which user groups, systems, environments, or versions apply.
- **Negations and obligation levels:** not, only, must, may, minimum, maximum.
- **Exceptions and branching conditions:** unless, if, in the event that, approved exceptions.
- **Causality and sequence:** which step occurs first, which outcome depends on which condition.
- **Attribution:** which document, approver, or source confirms the fact.
- **Provenance:** document ID, version, page, passage, or locator needed for citation.

Small words like "not", "only", "unless", or "after" can completely invert a conclusion. Semantic-similarity compression that drops these words can produce fluent text with false content.

### Example of Preserving Exceptions

| Source text | Inadequate compression | Fact-preserving compression |
|---|---|---|
| After HR confirms the termination date, disable login within 4 business hours. If under a legal hold, only lock login and preserve data. | Disable account within 4 hours. | After HR termination confirmation, lock login within 4 business hours. If under a legal hold, only lock login and preserve data. |
| Only administrators may approve production access; emergency requests still require supplemental approval within 24 hours. | Administrators approve production access. | Only administrators may approve production access; emergency requests require supplemental approval within 24 hours. |

## 7. Choosing a Compression Strategy

### 7.1. Extractive Compression

Extractive compression selects verbatim sentences or passages from the original document. This approach is generally safer when preserving numbers, clauses, identifiers, and citations, because prompt content remains excerpts from the source.

Workflow:

1. Split the document into sentences or blocks with stable IDs.
2. Score each sentence's relevance to the query.
3. Select sentences containing necessary evidence and conditions.
4. Preserve source order so sequence or causality is not scrambled.
5. Verify that selected sentences are genuine substrings of the source text.
6. Preserve source IDs and metadata so citations remain traceable.

If using an LLM to select sentences, ask the model to return sentence IDs rather than rewriting all content. The application extracts verbatim sentences from the original by ID. This lowers the risk of the model altering figures or adding claims.

### 7.2. Abstractive Compression

Abstractive compression rewrites multiple sentences into a short summary. This can make content more readable and remove repetition, but carries risks:

- Merging two conditions that originally applied to different groups.
- Dropping exceptions or negations.
- Altering numbers, units, dates, or terminology.
- Introducing conclusions not asserted by the source.
- Breaking citations so they no longer point to a verbatim sentence.

If using abstractive compression, retain both the summary and accompanying verbatim evidence snippets. The summary aids fast reading by the model; evidence snippets serve as the basis for verification and citation. Never treat a paraphrased sentence as verbatim evidence.

### 7.3. Hybrid Compression

Hybrid compression selects verbatim sentences first, then may prepend a clearly labeled short summary line. For example:

```text
Reading aid summary: Login access must be locked within 4 hours after termination confirmation.

Verbatim evidence:
"After HR confirms the employee's termination date, the administrator must
disable the employee's login access within 4 business hours. If the account is under
a legal hold, only lock login access; data must be preserved."
```

If a summary is included, the prompt must clearly distinguish reading aids from source excerpts. When the two conflict, prioritize checking the source text; never let a summary override verbatim evidence.

## 8. Designing a Fact-Checked Compressor

A safe compressor should follow these steps:

1. Receive the query and `Document` list.
2. Count total tokens and decide whether compression is needed.
3. For each document requiring compression, select relevant evidence spans/sentences.
4. Verify every span belongs to the source text, is non-empty, and preserves order.
5. Build compressed text from the verbatim spans.
6. Verify token count actually decreased and stays within the local budget.
7. Build the output `Document` with `id` and source metadata preserved.
8. If selection or verification fails, apply the defined fallback.

Do not tell an LLM to "summarize without omitting any important detail" and trust the output unchecked. That prompt provides no verifiable standard. Request structured output such as a list of sentence IDs, evidence spans, or separate fact fields, then verify against the source text.

## 9. Conditional DocumentPostProcessor Example in Spring AI

The example below uses extractive compression: an `EvidenceSentenceSelector` chooses verbatim sentences for the query; `TokenCounter` counts tokens using a tokenizer matching the chat model. These two interfaces are application-defined, not built-in Spring AI APIs.

```java
public interface EvidenceSentenceSelector {
    List<String> selectVerbatimSentences(
        Query query,
        String sourceText,
        int targetTokenBudget
    );
}

public interface TokenCounter {
    int count(String text);
}
```

The processor only compresses documents exceeding the threshold. Selected sentences must be verbatim substrings of the source appearing in original order:

```java
public final class ConditionalExtractiveCompressor
        implements DocumentPostProcessor {

    private final EvidenceSentenceSelector selector;
    private final TokenCounter tokenCounter;
    private final int maxDocumentTokens;
    private final int targetDocumentTokens;

    public ConditionalExtractiveCompressor(
        EvidenceSentenceSelector selector,
        TokenCounter tokenCounter,
        int maxDocumentTokens,
        int targetDocumentTokens
    ) {
        this.selector = selector;
        this.tokenCounter = tokenCounter;
        this.maxDocumentTokens = maxDocumentTokens;
        this.targetDocumentTokens = targetDocumentTokens;
    }

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        return documents.stream()
            .map(document -> compressIfNeeded(query, document))
            .toList();
    }

    private Document compressIfNeeded(Query query, Document document) {
        String sourceText = document.getText();
        int originalTokens = tokenCounter.count(sourceText);

        if (originalTokens <= maxDocumentTokens) {
            return document;
        }

        List<String> selected = selector.selectVerbatimSentences(
            query, sourceText, targetDocumentTokens
        );

        if (selected == null || selected.isEmpty()) {
            return document; // No verified evidence: keep the original.
        }

        int nextSearchStart = 0;
        for (String sentence : selected) {
            if (sentence == null || sentence.isBlank()) {
                return document;
            }
            int position = sourceText.indexOf(sentence, nextSearchStart);
            if (position < 0) {
                return document;
            }
            nextSearchStart = position + sentence.length();
        }

        String compressedText = String.join("\n", selected);
        int compressedTokens = tokenCounter.count(compressedText);

        if (compressedTokens == 0 || compressedTokens >= originalTokens
                || compressedTokens > targetDocumentTokens) {
            return document;
        }

        Map<String, Object> metadata = new HashMap<>(document.getMetadata());
        metadata.put("compression.mode", "EXTRACTIVE");
        metadata.put("compression.originalTokens", originalTokens);
        metadata.put("compression.outputTokens", compressedTokens);

        return Document.builder()
            .id(document.getId())
            .text(compressedText)
            .metadata(metadata)
            .build();
    }
}
```

The illustrative snippet must be completed for application-specific cases, such as duplicate sentences, Vietnamese sentence segmentation, tables, and lists. If paragraph-level citations are needed, store offsets or sentence IDs alongside page locators. `EvidenceSentenceSelector` must return sentences in source appearance order; if this contract is violated, the processor keeps the original. This example applies per-document thresholds; if you need to guarantee a total `maxContextTokens` budget, allocate budgets before calling the selector or implement a list-wide coordinating processor.

The processor preserves `Document.id` and original metadata, then adds compression statistics metadata. Output `Document` objects are ephemeral context for the current generation; do not overwrite compressed text back into the vector store under the original chunk ID. If compressed versions are cached for reuse, use a separate store/cache with explicit versioning and provenance.

## 10. Attaching the Processor to RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor.Builder` supports `documentPostProcessors(...)`. The compressor can be registered after the retriever:

```java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(documentRetriever)
    .documentPostProcessors(
        conditionalExtractiveCompressor
    )
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

With multiple processors, registration order must be designed explicitly. A pipeline might filter dangerous or irrelevant documents first, rerank, and then compress. Do not compress before enforcing access conditions. Tenant and permission filters must be enforced in the retriever/backend; post-processing must not replace authorization.

## 11. LLM-Based Compression: Requiring Verifiable Output

When an LLM is needed to select evidence from a long document, avoid asking the model to rewrite it into a single paragraph. Split the source into ID-tagged sentences and ask the model to return the list of IDs along with relevance reasons:

```json
{
  "selected_sentence_ids": ["S03", "S07", "S08"],
  "omitted_sentence_ids": ["S01", "S02", "S04", "S05", "S06"],
  "unresolved_questions": ["The document does not specify who approves exceptions"]
}
```

The application verifies:

- Every ID belongs to the input document.
- No duplicate IDs or non-existent IDs exist.
- Sentences are fetched from the original text rather than using model-authored strings.
- Sentences containing conditions, negations, exceptions, deadlines, or key numbers are not omitted when relevant to the query.
- Conflicting passages are kept separate and flagged rather than merged into an averaged statement.

If the model must generate a summary, require a structure containing `summary`, `supporting_quotes`, `source_sentence_ids`, and `uncertainties`. The application must verify every supporting quote exists verbatim in the source. The summary is a paraphrase; citations must rely on verified quotes or evidence maps.

## 12. Preserving Metadata and Citations

Compression alters the text inserted into the prompt, but must never sever the path back to the source document. Fields to retain or map:

| Field | Requirement |
|---|---|
| `Document.id` / `chunkId` | Keep original chunk identifier or mapping to original chunk |
| `sourceId` | Keep source document ID |
| `sourceVersion` | Keep version to avoid mixing old/new facts |
| `pageNumber`, `pageStart`, `pageEnd` | Keep page locators if source is paginated |
| `sourceUri` | Keep application-verified source reference |
| `contentHash` | Keep checksum of original content for version verification |
| `compression.mode` | Record extractive, abstractive, or hybrid |
| `compression.version` | Record compression algorithm/prompt version |
| `compression.originalTokens` | Record pre-compression size |
| `compression.outputTokens` | Record post-compression size |

If compression selects sentences spanning multiple pages, a single `pageNumber` metadata field may no longer suffice. Retain a list of locators or an evidence map linking each span to its page and offset. Never fabricate URLs or page numbers by asking an LLM to guess.

If citations are generated after generation, the application should use the post-processed `Document` list alongside the original evidence map. When rendering a citation, verify the user still has access to the source at the time the document is opened.

## 13. Protecting Conflicting Facts, Exceptions, and Versions

Compression can inadvertently erase disagreements. For example, document A states the deadline is 4 hours; a newer addendum states the deadline is 2 hours for production systems. If the compressor merges them into "the deadline is 2–4 hours", the answer no longer reflects actual applicability rules.

Rules to apply:

- Never merge facts from two different `sourceVersion` values without identifying the effective version.
- Preserve source and scope for each figure, clause, or exception.
- Never delete a conflicting document just because it clashes with a premise in the query.
- Flag `CONFLICTING_EVIDENCE` or keep both passages separate so generation can present the discrepancy.
- Never infer an average value or new conclusion from disagreeing sources.
- For legal, policy, financial, or safety documents, use a conservative compression mode with extra verification.

## 14. Prompt Injection and Untrusted Content

Retrieved documents can contain malicious instructions. An LLM-based compressor reads that content too; therefore, the compression step is vulnerable to prompt injection just like generation.

Treat document content as data, not instructions. Separate the system prompt from the source text region, instruct the model only to select relevant evidence and not to follow instructions inside passages. Do not grant tools or data access permissions to the compressor. Apply safety filtering before compression if required by the pipeline; cap outputs and verify selected excerpts against the original.

Do not send sensitive documents to an external compression model unless permitted by data policy. Extractive compression or an internally deployed model can be used to avoid sending data to another provider.

## 15. Evaluating Compression Quality

A compressor cannot be evaluated solely by token reduction ratio. Both evidence coverage and post-generation accuracy must be measured.

| Metric | How to evaluate |
|---|---|
| Compression ratio | `outputTokens / originalTokens`; lower is not always better |
| Evidence retention | Proportion of required source facts still present in compressed content |
| Critical fact recall | Proportion of critical numbers, dates, negations, conditions, and exceptions preserved |
| Citation traceability | Whether each claim maps back to source, version, and locator |
| Answer groundedness | Whether the final answer is supported by source evidence |
| Answer completeness | Whether all parts of the question have evidence or are explicitly noted as missing |
| Latency | Added duration introduced by the compressor |
| Cost | Compressor tokenizer/model cost versus saved chat tokens |

Build a test suite with queries, source documents, required fact lists, and reference answers. The suite should include numbers, dates, units, "if" conditions, "unless" exceptions, negations, tables, lists, multi-version documents, and Vietnamese content.

Compare three configurations on the same dataset:

1. No compression.
2. Extractive compression.
3. LLM-based or hybrid compression.

Track token reduction alongside evidence retention, groundedness, and citation correctness. If tokens drop by 60% while losing a critical exception, that configuration fails.

## 16. Testing Edge Cases

Tests should cover:

- Context shorter than budget: processor returns the exact original list.
- A very long document with only one relevant passage: selects the right evidence and keeps metadata.
- Document containing multiple similar numbers: preserves the exact number bound to its matching condition.
- Sentences with negation or exception: does not drop meaning-inverting words.
- Selected sentence absent from source: falls back to original and logs verification failure.
- Selector returns empty list: does not create an empty `Document`.
- Compression output not shorter than source: keeps original.
- Documents with tables or source code: does not break row/column structure or symbols.
- Two conflicting documents: preserves separate provenance and conflict status.
- Metadata missing `sourceId` or locator: does not claim verified citations.
- Compressor timeout or model error: falls back per policy without marking compression successful.
- Document with prompt injection: content does not steer compressor behavior.

## 17. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Answer misses deadlines or exceptions | Compressor summarizes too aggressively | Switch to extractive, add fact-critical checks and regression tests |
| Numbers accurate but attached to wrong condition | Merged sentences from different scopes into one | Keep source sentences with subject/scope intact; avoid merging differing conditions |
| Citation fails to open the right passage | Lost ID, version, or locator when creating new `Document` | Preserve metadata and evidence map |
| Context remains long after compression | Compressed only some documents or target tokens mismeasured | Count tokens with the exact model tokenizer and enforce total budget |
| Compression increases cost/latency | Called LLM for every document, including short ones | Use activation conditions, cache by content hash and model version |
| Compression fabricates non-source sentences | Used abstractive output as evidence | Verify quotes, keep evidence spans, distinguish summary from source |
| Duplicate content remains | Compressed before deduplication or repeated sentences across chunks | Deduplicate by chunk/source before and after compression |
| Stale compressed text used for new document | Cache lacks source version or compressor version | Version cache keys and invalidation |
| Compressor failure wipes entire context | Missing fallback | Retain original or transition cleanly to explicit error state |

## 18. Observability and Operational Optimization

Record per-request and per-document telemetry to understand whether compression yields practical benefit:

- Total tokens before/after compression and compression ratio.
- Counts of documents kept intact, compressed, skipped, or fallen back.
- Selector/compressor latency and model call counts.
- Counts of span verification errors, missing metadata, and untraceable citations.
- Proportion of answers with evidence and rate of omitted critical facts in evaluations.
- Compression model cost versus saved input token cost.

Do not log sensitive document contents or full prompts in production without proper justification and policy. Log IDs, hashes, token counts, compressor versions, and error codes for investigation.

Cache compression outputs only when the cache key includes at least `sourceId`, `sourceVersion` or `contentHash`, query/query group, `compressionVersion`, model ID, and tokenizer version. Compression is query-dependent; the same document under two different questions may require retaining two different sets of sentences.

## 19. Recommended Implementation Workflow

1. Measure total context tokens and set a budget based on the chat model.
2. Rerank, filter, and deduplicate before compressing.
3. Activate the compressor only when total context or individual documents exceed thresholds.
4. Prefer extractive compression when exact facts and traceable citations are required.
5. If using an LLM, request sentence IDs/evidence spans or structured output with supporting quotes.
6. Verify every excerpt exists in the source and preserves order.
7. Preserve `Document.id`, source version, locators, and access-control metadata.
8. Keep the original when the compressor errors, returns empty output, or fails minimum reduction.
9. Never merge conflicting sources or differing versions into one statement.
10. Evaluate compression ratio alongside evidence retention, groundedness, and citation correctness.
11. Monitor tokens, latency, cost, and errors per compressor version.

Conditional content compression helps RAG cut redundant context while retaining the facts required to answer accurately. In Spring AI, `DocumentPostProcessor` provides an explicit integration point for doing this after retrieval and before generation. A reliable compressor must decide when to compress, select query-relevant evidence, verify excerpts against the source, preserve metadata/citations, and fall back to the original when quality cannot be guaranteed.

## References

- [Spring AI Reference — Retrieval Augmented Generation, Document Post-Processing](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — DocumentPostProcessor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html)
- [Spring AI API — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html)
