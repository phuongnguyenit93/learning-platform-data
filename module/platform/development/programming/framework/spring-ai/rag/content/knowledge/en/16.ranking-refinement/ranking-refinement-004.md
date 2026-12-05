# Removing Irrelevant and Duplicate Content Passages

Vector search and other retrievers often return many passages that appear to match the question. However, the initial result list may contain passages that merely mention the same topic without providing evidence, multiple copies of the same content, or overlapping chunks caused by the document-splitting strategy. If that raw list is fed straight into the prompt, the model must process noisy content, tokens are wasted, and critical evidence can be obscured.

Ranking refinement is the step of reviewing and refining results after retrieval. The application evaluates relevance, removes duplicates, reduces near-duplicates, preserves complementary perspectives, and limits the context before sending it to the Chat Model. The goal is to produce a smaller yet more useful evidence set while preserving source, version, and original location for verifiability.

In Spring AI RAG, this step can be placed after retrievers return `Document` objects and before content enters the context. With modular RAG architecture, the application can wrap the retriever in a custom refinement component and supply it to `RetrievalAugmentationAdvisor`. The exact arrangement depends on the Spring AI version and pipeline structure.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish topically related passages from passages that actually provide evidence for the question.
- Filter results by relevance and use a reranker when needed.
- Identify exact duplicates, near-duplicates, and overlapping chunks.
- Remove duplicate content while preserving complementary or conflicting evidence.
- Preserve source metadata, version, and location after merging results.
- Organize the post-processing step in a Spring AI pipeline.
- Evaluate the impact of refinement on recall, precision, tokens, and answer quality.

## Why Refine After Retrieval?

A retriever typically optimizes for finding potentially relevant candidates. It does not necessarily know which passage directly answers the question, which merely mentions a term, or whether two results have nearly identical content.

For example, the question is:

~~~text
For a refund exceeding 5 million VND, who must approve it?
~~~

Initial retrieval results might include:

1. A passage stating clearly that requests over 5 million VND require unit director approval.
2. A general introduction to the refund workflow.
3. Another chunk repeating the first passage almost verbatim due to overlap.
4. A passage describing the turnaround time for refund requests.
5. An old document stating the approver is the department manager.

Passages 1, 2, and 4 may add context to varying degrees; passage 3 is duplicate content; passage 5 may be an outdated version or conflicting evidence needing inspection. If you simply take the top-k and concatenate them all into the prompt, the model may repeat itself, confuse versions, or pick the wrong approver.

Refinement needs to answer three questions:

- Does this passage directly support or provide necessary context for the question?
- Does this passage repeat existing information without adding new evidence?
- Would dropping this passage lose an important condition, exception, version, or perspective?

~~~mermaid
flowchart TD
    A["Results from one or more retrievers"] --> B["Permission and metadata checks"]
    B --> C["Exact duplicate removal"]
    C --> D["Relevance evaluation"]
    D --> E["Near-duplicate detection"]
    E --> F["Preserve complementary and conflicting evidence"]
    F --> G["Rank and enforce context limits"]
    G --> H["Document context for Chat Model"]
~~~

The detailed order can vary. For instance, a reranker may run before or after merging duplicates. What matters is that access permissions are checked before content is used, and every removal step preserves traceability without dropping meaningful evidence.

## Distinguishing Relevance and Duplication

These two concepts address two different problems:

| Concept | Question to answer | Example |
| --- | --- | --- |
| Relevance | Does the passage help answer the question? | A passage naming the approver is directly relevant |
| Exact duplicate | Do two passages have the same content or identifier? | Same chunk returned from two queries |
| Near duplicate | Is the content of two passages nearly identical? | Two copies differing only in whitespace or an opening sentence |
| Complementary evidence | Do two passages contribute different information? | One passage states the rule; the other states an exception |
| Conflicting evidence | Do two passages reach different conclusions? | Two policy versions specify different approvers |

A single similarity threshold should not be used to solve all problems. One passage can be very similar to another yet contain a crucial exception. Another passage with a lower similarity score might be the only evidence that correctly answers the question.

## Filtering Irrelevant Passages

### Retriever Scores Are Not Answer Correctness

A vector store may return a similarity or distance score. This score reflects proximity between the query vector and the `Document` vector under the index metric. It is neither the probability that the passage is true nor a guarantee that the passage directly answers the question.

For instance, a question about the approver might retrieve a passage describing the entire refund procedure. That passage is semantically close yet might not name the approver. Conversely, a passage using different terminology while stating the exact role and condition may be the essential evidence.

When filtering by retriever scores:

- Compare scores only within the same model, metric, and implementation.
- Determine whether the score is similarity or distance; the better direction can differ.
- Calibrate thresholds on a labeled query set.
- Do not treat scores from two differently scaled sources as equivalent.
- Retain some fallback candidates when a threshold risks hurting recall.

### Using a Reranker for Query-Document Evaluation

A reranker evaluates the question and document passage pair directly, often yielding a ranking better aligned with specific intent. You can use a cross-encoder or a ranking model exposed via a dedicated service. Rerankers typically add latency and cost, so they should only run on a bounded candidate set.

A common flow:

1. Retriever fetches a relatively broad top-k to preserve recall.
2. Application removes exact duplicates.
3. Reranker scores each query-document pair.
4. Application reorders and drops passages below a calibrated threshold.
5. Context selector retains useful and diverse passages.

For example, vector search fetches 20 candidates; exact dedup leaves 16; the reranker ranks the 16 passages against the query; the application retains only the 5 to 8 best-fitting passages depending on the token budget. These numbers are illustrative and must be tested on real data.

### Evaluating Relevance by Passage Role

Not every passage has to contain the final answer. Some passages provide:

- Term definitions needed to understand the question.
- Applicability conditions of a rule.
- Exceptions or non-applicable cases.
- Preceding or following steps in a procedure.
- Comparative evidence against another version or source.

Therefore, relevance filtering must consider both direct evidence and supporting context. Keeping only passages that mirror the question's wording can drop conditions or exceptions that alter the conclusion.

### Handling Below-Threshold Results

When all passages fall below the threshold, the application should not force-pick a passage just to populate the context. It can:

- Return a status indicating no suitable evidence was found.
- Run a follow-up query if budget remains.
- Rewrite the question or switch to keyword search.
- Ask the user to clarify terminology or scope.

Thresholds must be calibrated per query type or source when score distributions differ. A single threshold across all embedding models, languages, and retrievers rarely sustains quality.

## Removing Exact Duplicates

### Prefer Stable Identifiers

If a `Document` has a stable ID, source ID, and chunk ID, use them to identify duplicates before comparing content. For example, the same chunk can appear multiple times because:

- Multiple queries in `MultiQueryExpander` return the same `Document`.
- Two retrievers read the same data store.
- One source syncs copies of a document from another source.
- Retries or merges repeat the same record.

Suggested metadata:

| Field | Meaning |
| --- | --- |
| sourceId | Document identifier at the origin source |
| documentVersion | Content version |
| chunkId | Chunk identifier within the document |
| sectionPath | Section path |
| page | Page or location |
| contentHash | Hash of normalized content |

The identity key can combine `sourceId`, `documentVersion`, and `chunkId`. The same chunk across two different versions should not be merged if version affects validity or meaning.

### Normalized Content Hashing

When a source does not provide reliable IDs, you can generate a hash from normalized content. Normalization may include:

- Unicode normalization to NFC form.
- Collapsing extra whitespace and normalizing line breaks.
- Stripping non-semantic presentation formatting where rules are established.
- Preserving punctuation, numbers, negations, and identifiers.

Do not strip punctuation or lowercase all characters indiscriminately. For source code, class names and IDs can be case-sensitive. Hashing only detects identical content after defined normalizations; it cannot detect two passages phrased differently with the same meaning.

Java helper example:

~~~java
static String canonicalText(String text) {
    String unicode = Normalizer.normalize(
        text == null ? "" : text,
        Normalizer.Form.NFC
    );

    return unicode
        .replaceAll("\\s+", " ")
        .trim();
}

static String sha256(String text) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(text.getBytes(StandardCharsets.UTF_8));

        return HexFormat.of().formatHex(digest);
    }
    catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException("SHA-256 is unavailable", exception);
    }
}
~~~

The snippet requires imports `java.text.Normalizer`, `java.security.MessageDigest`, `java.security.NoSuchAlgorithmException`, `java.nio.charset.StandardCharsets`, and `java.util.HexFormat`. `HexFormat` has been available since Java 17. If the project targets an older Java version, use an equivalent hex encoding approach.

### Preserving Provenance When Merging Duplicates

When two sources return identical content, keeping a single `Document` in context saves tokens. However, do not discard the remaining source. Preserve the list of source references, URIs, or original IDs in metadata or a result wrapper so full citations can be generated and audited when needed.

If two copies carry different levels of authority, you can pick the primary copy as displayed content while still recording the secondary source. If two copies differ in update date or effective period, inspect the version before merging.

## Detecting Near-Duplicate Passages

Exact hashes cannot detect passages differing by a few words yet repeating most of their content. Near-duplicate detection helps reduce such redundancies.

Common techniques:

| Technique | How it works | Considerations |
| --- | --- | --- |
| Token/ngram overlap | Compares ratio of shared words or phrases | Easy to implement, sensitive to phrasing |
| Jaccard similarity | Compares intersection and union of token/shingle sets | Ignores order if using plain sets |
| MinHash/SimHash | Creates approximate fingerprints to find similar candidates | Fits large sets, requires tuning configuration |
| Embedding similarity | Compares vectors of two `Document` objects | May wrongly merge on-topic passages with different evidence |
| Cross-encoder reranker | Evaluates passage pairs or marginal value against query | Higher cost, requires bounding candidates |

### Comparing Within Appropriate Groups

Do not compare every `Document` against every other `Document` if the result set is large. You can compare only within the same `sourceId`, `documentVersion`, `sectionPath`, or similar content group. This cuts comparisons and avoids merging out-of-scope documents.

For a set of n results, pairwise comparison can require up to n(n-1)/2 checks. As n grows, cost scales quadratically. Cost can be reduced by running exact dedup first, grouping by metadata, or using approximate search structures to find candidate pairs.

### Near-Duplicate Thresholds

A threshold such as Jaccard 0.9 or embedding cosine 0.95 should only be treated as an experimental example. There is no universal threshold across all languages and document types. Two passages on the same topic can have very close embeddings while stating two different conditions.

When deciding whether to merge, examine:

- Do they share the same source and version?
- Do both passages have the same conclusions, conditions, and exceptions?
- Which passage contains supplementary information?
- Would dropping one passage lose citations or source locations?
- Could the two passages conflict due to different effective dates?

When uncertain, keep both or pass them to the reranking step instead of dropping immediately.

## Handling Overlapping Chunks

Chunk overlap is created intentionally to preserve context at boundaries. For instance, chunk A contains sentences 1 to 5, and chunk B contains sentences 4 to 8. Both chunks share two sentences, yet each chunk still has unique content.

If chunk B is dropped solely because of high similarity to chunk A, the application can lose sentences 6 to 8. Better handling:

- Use `sourceId`, `chunkIndex`, `startOffset`, and `endOffset` to recognize adjacent chunks.
- When needed, merge overlapping regions by source offset instead of dropping an entire chunk.
- Keep passages with unique content or additional conditions.
- Do not merge across heading, table, code, or version boundaries when relationships are unclear.
- Preserve source location for citations after merging.

Example metadata:

~~~text
sourceId        = "refund-policy"
documentVersion = "2026-03"
chunkIndex      = 12
startOffset     = 8400
endOffset       = 10200
sectionPath     = "Refunds > Eligibility conditions"
~~~

When two chunks have intersecting offset ranges, the coordinator can identify the repeated region and build one merged passage. This is application-built logic; `VectorStore` does not inherently understand the original content boundaries of every parser.

For tables or source code, merging must respect structure. Two chunks may share column headers or method signatures while each holds distinct rows or statement blocks. Repeated headers are not a reason to discard unique row data or code.

## Preserving Complementary and Conflicting Evidence

### Complementary Passages Are Not Duplicates

Two passages may use similar wording yet answer two distinct parts of the question. For example:

- Passage A states the eligibility conditions for a refund.
- Passage B states the submission deadline.
- Passage C states who holds approval authority.

Do not drop B and C just because they also mention refunds. A good refiner keeps the facets required for a complete answer.

### Never Merge Conflicting Versions

If last year's document states the department manager approves, while the current document states the unit director approves, these are not duplicates to merge. Retain `version`, `effectiveAt`, `status`, and `source authority` metadata to determine the effective document.

When a question specifies no point in time, the application can prioritize the current version per policy. If a conflict exists without an identifiable authoritative source, the answer should clearly state the conflict or ask for clarification instead of picking a conclusion arbitrarily.

### Preserving Claim Provenance

Every retained passage must carry its source, document ID, version, and location. When merging duplicates, multiple source references can be stored. When reranking or reordering, do not sever the link between ranking scores and the corresponding `Document`.

## Recommended Refinement Pipeline

A practical pipeline can be divided into these steps:

1. **Permission check:** remove data the user is unauthorized to access before using content.
2. **Metadata normalization:** attach source ID, version, chunk ID, and content type if available.
3. **Exact dedup:** merge copies by stable identifier or normalized content hash.
4. **Relevance scoring:** use calibrated retriever scores or a unified reranker.
5. **Near-duplicate reduction:** detect near-duplicate passages within appropriate groups.
6. **Evidence preservation:** keep necessary complementary passages, exceptions, and conflicts.
7. **Diversification:** avoid picking too many chunks from a single section when other sections hold useful evidence.
8. **Context budgeting:** bound total `Document` count and tokens before building the prompt.

~~~mermaid
flowchart TD
    A["Candidate Documents"] --> B["Authorization and validation"]
    B --> C["Exact dedup by ID/hash"]
    C --> D["Rerank or relevance filter"]
    D --> E["Near-duplicate detection"]
    E --> F["Keep complementary/conflicting evidence"]
    F --> G["Diversify by source and section"]
    G --> H["Enforce Document count and token limits"]
    H --> I["Context with provenance"]
~~~

The order can shift based on cost. For instance, if the reranker is expensive, running exact dedup first shrinks the candidates requiring scoring. If relevance scores from different sources are incomparable, normalize them or apply a common reranker before ranking globally.

## Post-Processing Example in Java

The following example illustrates an application-built refinement layer. `RankedDocument` holds the relevance score provided by the retriever or reranker and a list of source references. It is not a standard Spring AI data type.

~~~java
public record RankedDocument(
        Document document,
        double relevance,
        List<String> sourceRefs) {
}
~~~

### Relevance Filtering and Exact Duplicate Merging

~~~java
List<RankedDocument> refineExact(
        List<RankedDocument> candidates,
        double minimumRelevance,
        int maxDocuments) {

    Map<String, RankedDocument> unique = new LinkedHashMap<>();

    for (RankedDocument candidate : candidates) {
        if (candidate.relevance() < minimumRelevance) {
            continue;
        }

        String key = duplicateKey(candidate.document());
        RankedDocument current = unique.get(key);

        if (current == null) {
            unique.put(key, candidate);
            continue;
        }

        RankedDocument preferred =
            candidate.relevance() > current.relevance()
                ? candidate
                : current;

        List<String> mergedSources = Stream.concat(
                current.sourceRefs().stream(),
                candidate.sourceRefs().stream())
            .distinct()
            .toList();

        unique.put(key, new RankedDocument(
            preferred.document(),
            Math.max(current.relevance(), candidate.relevance()),
            mergedSources
        ));
    }

    return unique.values().stream()
        .sorted(Comparator.comparingDouble(
            RankedDocument::relevance).reversed())
        .limit(maxDocuments)
        .toList();
}
~~~

The `duplicateKey` function and `sourceRefs` construction must be implemented according to the application's metadata. The snippet demonstrates threshold filtering and preserving duplicate sources. `minimumRelevance` is only meaningful when input scores are normalized or come from the same reranker; do not apply one threshold across differently scaled scores.

Key generation example:

~~~java
String duplicateKey(Document document) {
    Map<String, Object> metadata = document.getMetadata();

    String sourceId = value(metadata, "sourceId");
    String version = value(metadata, "documentVersion");
    String chunkId = value(metadata, "chunkId");

    if (sourceId != null && chunkId != null) {
        return "chunk:" + sourceId + ":" + version + ":" + chunkId;
    }

    return "text:" + sha256(canonicalText(document.getText()));
}
~~~

`value` is a helper converting metadata into a non-empty string. In systems with duplicates across multiple sources, a cross-source exact content hash mode can be added; enable it only when policy allows merging and keep full provenance. Do not use a simplistic key that erases version distinctions.

### Near-Duplicate Reduction

After exact dedup, a near-duplicate comparison algorithm can run on the smaller set. For example, for prose from the same source and version, the application can compute Jaccard similarity on token shingles and merge only when exceeding a calibrated threshold without detecting differing conditions.

Pseudocode:

~~~text
for each candidate in rankedCandidates:
    compare with retained candidates in same source/version group
    if nearDuplicate(candidate, retained):
        merge source references
        preserve the candidate if it contains unique evidence
    else:
        retain candidate
~~~

This is an application algorithm, not a specific Spring AI API. For large sets, use LSH or MinHash to reduce pair comparisons. For critical evidence, keep both when the algorithm is not sufficiently certain.

## Integrating in Spring AI RAG

In Spring AI, a retriever returns a list of `Document` objects; the advisor coordinates retrieval and injects `Document` objects into the context. The refinement step can be placed inside an application-built `DocumentRetriever` adapter:

~~~java
public final class RefiningDocumentRetriever
        implements DocumentRetriever {

    private final DocumentRetriever delegate;
    private final DocumentRefiner refiner;

    public RefiningDocumentRetriever(
            DocumentRetriever delegate,
            DocumentRefiner refiner) {
        this.delegate = delegate;
        this.refiner = refiner;
    }

    @Override
    public List<Document> retrieve(Query query) {
        List<Document> candidates = delegate.retrieve(query);
        return refiner.refine(query, candidates);
    }
}
~~~

`DocumentRefiner` is an application-defined interface. The adapter invokes the underlying retriever, then applies relevance filtering, exact/near dedup, and context limits. Verify the `DocumentRetriever` package and signature against the Spring AI version in use.

Once the refining retriever is ready, it can be supplied to `RetrievalAugmentationAdvisor`:

~~~java
DocumentRetriever refinedRetriever =
    new RefiningDocumentRetriever(baseRetriever, documentRefiner);

RetrievalAugmentationAdvisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(refinedRetriever)
        .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("Who approves a refund request exceeding 5 million VND?")
    .call()
    .content();
~~~

`RefiningDocumentRetriever` and `DocumentRefiner` are application components, not built-in Spring AI classes. This pattern keeps refinement independently testable and lets you swap algorithms without rewriting Chat Model invocation logic.

If the pipeline uses multiple retrievers, results can be merged first and refined once. In that case, preserve source labels and original scores from each retriever. If sources have differing permission policies, enforce permissions in the adapter before merging; shared refinement must never replace authorization.

## Diversifying Context

After deduplication and relevance filtering, the list may still contain too many passages from the same document or section. Diversification helps context cover multiple needed facets.

Selection approaches:

- Cap the maximum number of chunks from a single document or section.
- Favor distinct sections when they answer different parts of the question.
- Use MMR (Maximal Marginal Relevance) to balance relevance against dissimilarity between results.
- Retain authoritative sources and effective versions.
- Retain a definition or foundational condition passage when needed to interpret detailed passages.

MMR can be expressed generally as:

\[
MMR(d) = \lambda \, Rel(d,q)
- (1-\lambda)\max_{s \in S} Sim(d,s)
\]

Where:

- `Rel(d,q)` is the relevance of `Document` `d` to query `q`.
- `Sim(d,s)` is the similarity between candidate `d` and already selected `Document` objects `S`.
- \(\lambda\) tunes the balance between relevance and diversity.

A high \(\lambda\) prioritizes relevance; a low value prioritizes diversity. This is a ranking principle, not a guarantee that selected passages always provide complete evidence. Evaluate on a real question set.

## Bounding Context by Tokens

Even after refinement, total tokens must still be controlled. A list of 5 short `Document` objects can be cheaper than 3 very long `Document` objects. Therefore, count limits should be paired with a token budget.

Context selection workflow:

1. Rank candidates by normalized relevance.
2. Select sequentially by priority order and diversity policy.
3. Estimate tokens using the Chat Model's tokenizer.
4. Add a `Document` only if total tokens remain within budget.
5. Retain source, version, and location for every selected `Document`.
6. If a `Document` is too long, consider splitting along structural boundaries or extracting the evidence-bearing sub-passage; never split between a condition and its exception.

Do not select context based on `Document` count alone. Budget must also leave room for the system prompt, question, conversation history, and generated reply. Keep a buffer to avoid overflowing the context window.

## Evaluating Refinement Effectiveness

Refinement can boost precision while hurting recall if evidence is mistakenly dropped. Therefore, do not judge success solely by a drop in `Document` count.

| Metric | Evaluation question |
| --- | --- |
| Recall@k | Does required evidence still appear after refinement? |
| Precision@k | Does the proportion of relevant `Document` objects increase? |
| Duplicate rate | How many results are duplicates or near-duplicates? |
| Unique evidence coverage | Are distinct conditions, exceptions, and perspectives preserved? |
| Context token count | Do tokens decrease without losing evidence? |
| Faithfulness | Is the answer supported by the remaining `Document` objects? |
| Latency | Do rerank and dedup steps add significant delay? |

The evaluation set should include:

- Queries with many overlapping chunks.
- Queries returning the same `Document` from multiple sub-queries.
- Queries with duplicates across multiple sources.
- Queries requiring both conditions and exceptions.
- Queries with two conflicting document versions.
- Queries requiring exact identifiers or numbers.
- Queries with no supporting evidence.

Compare results before and after refinement on the same query set. Track false removals: dropped passages that actually held unique evidence. These cases matter more than merely counting removed duplicates.

## Observability and Data Protection

Record candidate counts before/after each step, exact duplicate counts, merged near-duplicate counts, below-threshold drops, final `Document` count, and total context tokens. Track latency separately for reranker, hashing, and semantic dedup.

Do not use query text, full `Document` text, or sensitive tenant IDs as metric labels. Use trace IDs, normalized sources, operation types, and counts. When investigation is required, document IDs or hashes can be logged per access policy.

Access permissions must be checked before placing a `Document` into the context. If two duplicates come from two sources where one source is unauthorized, do not keep the content merely because the other copy is valid unless content provenance and permissions are verified. Retrieved content must also be treated as untrusted data to prevent prompt injection.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating similarity score as truthfulness | Retains on-topic passages lacking evidence | Use relevance evaluation or a reranker |
| Filtering by a single threshold | Drops conditions or exceptions | Calibrate thresholds and protect evidence coverage |
| Deduplicating solely by text hash | Misses near-duplicate copies | Combine ID, hash, n-grams, or semantic similarity |
| Using embedding similarity to merge all close passages | Wrongly merges complementary evidence | Compare within same source/version and check unique content |
| Deleting overlapping chunks whole | Loses non-overlapping content | Use offsets to merge intersections and keep unique parts |
| Merging different versions | Loses history or validity status | Include version and effective date in the key |
| Picking one copy and dropping other sources | Loses provenance and verifiability | Merge source references for identical content |
| Comparing scores across different sources | Misranking | Normalize or use a common reranker/rank fusion |
| Limiting only by `Document` count | Context still exceeds token budget | Measure tokens and cap total context |
| Optimizing precision while ignoring recall | Loses unique evidence | Track false removals and Recall@k |

## Implementation Checklist

- [ ] Access permissions and data scope are checked before refinement.
- [ ] Source, document, version, and chunk identifiers exist when provided by the source.
- [ ] Exact dedup prioritizes stable IDs or normalized content hashes.
- [ ] Versions with different effective periods are never merged.
- [ ] Relevance filters are calibrated on a labeled query set.
- [ ] Multi-source scores are normalized or ranked by a common method.
- [ ] Near-duplicate detection does not drop conditions, exceptions, or complementary evidence.
- [ ] Chunk overlaps are handled using positional metadata when available.
- [ ] Provenance is preserved when merging duplicates.
- [ ] Total `Document` count and total context tokens are bounded.
- [ ] Recall@k, Precision@k, duplicate rate, and false removals are evaluated.
- [ ] Count and latency metrics exist for each refinement step.
- [ ] Sensitive content and prompt injection are handled per policy.

## Key Takeaways

Ranking refinement turns a raw retrieval candidate list into a compact and more useful evidence set. Relevance filtering removes passages that do not support the question; exact dedup merges copies sharing identifiers or content; near-duplicate reduction handles near-identical passages; diversification preserves complementary viewpoints. These steps must preserve conditions, exceptions, versions, and provenance.

In Spring AI RAG, refinement can live inside an application-built `DocumentRetriever` adapter before passing it to `RetrievalAugmentationAdvisor`. Evaluate recall, precision, duplicate rate, tokens, and latency together. The goal is to reduce noise and cost while keeping enough evidence for the Chat Model to produce accurate and verifiable answers.
