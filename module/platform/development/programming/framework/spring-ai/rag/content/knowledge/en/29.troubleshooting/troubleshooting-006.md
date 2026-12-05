# Multi-Query Returns Duplicate Passages and Increases Context Noise

Multi-query helps RAG locate evidence using multiple phrasings of the same question. An original question can be expanded into queries targeting synonyms, domain terminology, causes, conditions, or alternative phrasings. The retriever runs each query and merges the results. This improves the chance of finding relevant documents, yet also easily returns the same passage multiple times or many nearly identical chunks.

If the application simply concatenates all results into one context, the prompt can contain multiple repetitions of the same point. Other important passages get pushed out of the token limit, the model over-attends to a single source, cost rises, and answers can become biased. The problem typically surfaces when the number of query variants grows, chunking has large overlap, or the merge step fails to recognize stable document identity.

In the **SPRING_AI_RAG** module, you must diagnose this issue across all three layers: query expansion quality, retrieval ranking behavior, and how the application merges/selects context. Raising `topK` or adding query variants without measuring diversity can worsen noise.

## Recognizing Symptoms

A question about MFA policy might be expanded into:

- "What are the conditions for enabling MFA on administrator accounts?"
- "When do administrators need multi-factor authentication?"
- "MFA requirement for privileged accounts"
- "Cases exempt from MFA for service accounts"

These queries may all return chunk `policy-access-v3#4.2`. If the application appends results in arrival order, this chunk may appear four times. Other chunks from the same document may also differ by only a few sentences due to overlap.

Common symptoms:

- Prompt context contains multiple passages sharing the same `documentId`, `chunkId`, or source/page.
- Candidate count grows with query variant count while unique document count barely increases.
- Many tokens are spent repeating a single rule or paragraph.
- One document dominates the context even though the question needs evidence from multiple sources.
- Final results contain many similar passages while one aspect of the question is missing.
- Latency and cost climb after enabling multi-query without a corresponding gain in answer quality.

### Distinguishing Types of Duplication

Not every similar result can be dropped using the same rule.

| Type | Example | Initial Handling |
|---|---|---|
| Exact duplicate | Same `Document.id` returned by multiple queries | Merge into one result, retaining which queries found it |
| Source-identity duplicate | Same `sourceId`, version, chunk/page but different index IDs | Use a stable source key to identify |
| Post-normalization duplicate | Identical text differing only in whitespace or formatting | Compare normalized fingerprints |
| Overlapping chunks | Two adjacent chunks repeat most sentences due to overlap | Keep incremental info or merge by parent/source |
| Semantic near-duplicate | Two passages rephrase the same point | Use thresholded, constrained near-duplicate detection |
| Independent corroborating evidence | Two distinct sources confirm the same rule | Usually keep both when credibility or independence matters |

In particular, two documents both stating "MFA is mandatory" may be independent evidence from a policy and an audit guide. Dropping one can weaken verifiability. The goal is to cut useless repetition, not erase corroboration from authoritative sources.

## Measuring Duplication Before Fixing

First, record results per query variant instead of logging only the merged list. For each request, store non-sensitive fields:

- IDs of the original query and query variants.
- Candidate count returned by each variant.
- `Document.id`, `sourceId`, version, chunk/section, and rank.
- Similarity score if provided by the retriever.
- Unique ID count after merging.
- Unique source count and unique chunk count.
- Context token count before/after deduplication.
- Count of mandatory evidence items covered after context selection.
- Time spent in expansion, retrieval, fusion, reranking, and context assembly.

Do not log raw queries or document content if they may contain PII, secrets, or internal data. Use trace IDs, synthetic query IDs, authorized document IDs, and aggregate statistics.

### Duplicate Ratio and Unique Evidence Ratio

Suppose there are \(M\) query variants, each returning a candidate list. Let \(C\) be the total number of candidate occurrences and \(U\) be the number of unique identities:

\[
\text{Duplicate Ratio} = \frac{C-U}{C}
\]

When \(C=0\), report the metric as unavailable rather than dividing by 0.

\[
\text{Unique Result Ratio} = \frac{U}{C}
\]

For example, 4 query variants return a total of 32 candidate entries across only 12 distinct document identities:

- Duplicate ratio = \((32-12)/32 = 0.625\), or 62.5%.
- Unique result ratio = \(12/32 = 0.375\), or 37.5%.

These two metrics measure identity-level repetition. They do not yet reveal whether those 12 documents are useful; combine them with relevance, evidence coverage, and answer quality.

### Measuring Single-Source Concentration

You can track the percentage of candidates or context tokens coming from each `sourceId`. If one source occupies nearly the entire context, verify whether that is because it is genuinely the authoritative document or because query variants repeatedly hit the same passage.

A simple metric:

\[
\text{Source Share}(s)=
\frac{\text{number of selected results from source } s}
{\text{total number of selected results}}
\]

A high source share is not automatically a bug. If one official policy is the sole authoritative source, a high share may be reasonable. Cross-check against the query's evidence requirements.

## Common Causes

### Query Expansion Produces Overly Similar Variants

If the LLM generates five sentences that merely shuffle words, the retriever searches nearly the same vector neighborhood five times. Require each variant to represent a distinct search angle, such as conditions, exceptions, procedures, or alternative terminology. Drop variants identical to the original question or to each other before calling the retriever.

You do not need a large fixed number of query variants. For simple questions, the original query alone may suffice. For multi-faceted questions, generate a small number of clearly targeted variants. Tune the count based on measured marginal gain.

### Chunking Overlap Too Large

Chunking overlap preserves boundary context, yet many consecutive chunks can share overlapping text. When multiple queries hit adjacent chunks, context repetition grows quickly. Inspect `chunkSize`, `overlap`, parent IDs, and how the parser splits headings/tables before changing retrieval.

Do not reduce overlap mechanically. Reducing it too much can drop conditions or explanations sitting in adjacent chunks. Measure both duplicate ratio and evidence coverage after changing chunking.

### Unstable Document Identity

If every ingestion run generates a fresh ID, the same chunk can appear as two different documents. Likewise, an adapter might return different internal IDs for copies from the same source. Persist a stable identity derived from source, version, and chunk locator.

### Appending Lists Instead of Merging

A common bug looks like this:

~~~java
List<Document> contextDocuments = new ArrayList<>();
for (String query : expandedQueries) {
    contextDocuments.addAll(retriever.retrieve(new Query(query)));
}
~~~

This snippet naively concatenates lists. It does not deduplicate, does not preserve rank provenance, and imposes no global document cap. With \(M\) query variants and \(K\) results per query, the candidate pool can reach \(M \times K\).

### Inappropriate Score-Based Merging

Similarity scores from different queries do not necessarily reflect the same scale, especially across multiple retrievers, filters, or indexes. Sorting all results solely by score and slicing the top K can bias toward whichever query yields larger raw scores. Using rank fusion such as Reciprocal Rank Fusion (RRF) is often useful when combining rankings across multiple lists.

### Inconsistent Filters and Access Controls

If query variants do not apply the exact same tenant, ACL, language, or time filters, the result pool can mix out-of-scope documents. Deduplication is not an authorization mechanism. Every retrieval call must run under the same server-validated security context and filters.

## Recommended Processing Pipeline

A merging pipeline can be structured as follows:

~~~mermaid
flowchart TD
    Q["Original question"] --> E["Generate targeted query variants"]
    E --> V["Remove duplicate variants"]
    V --> R["Retrieve each variant separately"]
    R --> I["Attach query ID, rank, and source identity"]
    I --> D["Merge exact duplicates"]
    D --> F["Rank fusion (RRF)"]
    F --> N["Near-duplicate / sibling chunk handling"]
    N --> X["Rerank merged pool"]
    X --> S["Diversify and apply context budget"]
    S --> C["Context with provenance"]
    C --> A["Answer generation"]
~~~

Exact step ordering may vary by backend. What matters is preserving provenance for each candidate, merging before constructing context, and ranking/selecting the final set within a global budget.

### Step 1: Checking Query Variant Quality

Keep the original query as one retrieval branch. Additional variants must broaden search coverage toward specific goals. Discard variants that are empty, overly long, verbatim duplicates, or differ only in punctuation/whitespace.

Store a `variantType` such as `synonym`, `procedure`, `exception`, `terminology`, or `subquestion`. During analysis, this shows which variant types contribute new evidence. Never let the LLM inject ACL or tenant filters into query text; pass filters via trusted configuration.

### Step 2: Preserving Identity and Provenance

Every candidate should retain:

- Stable document identity.
- Which query variant retrieved it.
- Rank within that variant's list.
- Source, version, and chunk locator.
- Retriever score if available, without treating cross-scale scores as equivalent.

Identity should represent a unit of evidence within a specific source version. One key scheme is `tenantId + sourceId + version + chunkId`. If `Document.id` is already unique and stable across ingestions, you may use that ID. Never merge two different versions of a document solely because they share `sourceId`.

If reliable identity is absent, keep candidates separate and emit a missing-metadata warning. Never blindly hash text as an ID substitute, because two independent sources may quote the same sentence.

### Step 3: Merging Exact Duplicates

When the same identity appears from multiple query variants, keep only one entry in the merged candidate list. Record the `matchedQueryIds` set and ranks to track how many branches found it.

Do not just keep the first occurrence and discard the rest of the signal. A document found by multiple independent queries can be a useful relevance signal. Appearance count can serve as a secondary signal, but cap it so a document does not win merely because several paraphrased queries look alike.

### Step 4: Rank Fusion

RRF combines rankings from multiple lists without comparing raw similarity scores directly. For document \(d\):

\[
\operatorname{RRF}(d)=
\sum_{q \in Q_d}\frac{w_q}{k+\operatorname{rank}_q(d)}
\]

Where:

- \(Q_d\) is the set of query variants that retrieved \(d\).
- \(\operatorname{rank}_q(d)\) is the rank of \(d\) in the retrieval list for query \(q\), starting at 1.
- \(w_q\) is the weight of the query; the original query can be given a higher weight if desired.
- \(k\) is a constant smoothing differences among top ranks.

RRF does not guarantee good results if query variants are low quality. It simply fuses ranks more stably when scores are on incomparable scales. Evaluate multiple values of \(k\), original-query weights, and candidate depths on a test set.

### Step 5: Handling Near-Duplicate Chunks

After exact deduplication, examine near-duplicate chunks:

- Same parent document, same version, and adjacent locators: consider merging or picking the complementary passage.
- Identical content after normalization: consider fingerprints to detect copies.
- Semantic near-duplicates: use content similarity or MinHash/SimHash, merging only when sharing source context and without losing critical conditions.
- Different sources or versions: keep separate if they provide comparative value.

A high cosine similarity threshold is not enough to merge arbitrary passages. Two passages may share a topic while one states the general rule and the other states an exception. Inspect overlap and incremental information before dropping either.

### Step 6: Reranking and Diversification

After merging, a reranker can score candidates relative to the original question. Next, select context balancing relevance, diversity, and source authority.

Selection techniques may include:

- Capping maximum chunks from a single source or parent.
- Retaining at least one passage per key subquestion/evidence requirement.
- Using Maximum Marginal Relevance (MMR) to balance relevance and novelty.
- Retaining independent sources when they corroborate an important conclusion.
- Applying a global token budget after merging.

Do not enforce a universal limit of one chunk per document in every scenario. Procedural or multi-hop questions may need multiple passages from the same document. Limits must be guided by evidence coverage.

## Java Examples with Spring AI

The following examples use Spring AI's `Document`, `Query`, and `DocumentRetriever`. Orchestration, query variants, identity, and fusion are application logic that can wrap an existing retriever. Exact query expander configuration depends on the Spring AI version and expansion component used in your project.

### Query Variant and Candidate Models

~~~java
import java.util.List;

public record QueryVariant(
        String id,
        String text,
        String type,
        double weight
) {}

public record RankedHit(
        String variantId,
        int rank,
        org.springframework.ai.document.Document document
) {}

public record QueryRetrievalResult(
        QueryVariant variant,
        List<RankedHit> hits
) {}
~~~

`id` must be stable within a single request. `type` helps analyze which query branch brings new evidence. `weight` can be higher for the original question; do not accept weights from model-generated output without passing application policy.

### Retrieving Each Variant Separately and Preserving Rank

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.DocumentRetriever;
import org.springframework.ai.document.Document;

public class MultiQueryExecutor {

    private final DocumentRetriever retriever;

    public MultiQueryExecutor(DocumentRetriever retriever) {
        this.retriever = retriever;
    }

    public List<QueryRetrievalResult> retrieve(
            List<QueryVariant> variants,
            int topKPerVariant) {

        List<QueryRetrievalResult> results = new ArrayList<>();

        for (QueryVariant variant : variants) {
            List<Document> documents =
                    retriever.retrieve(new Query(variant.text()));
            List<RankedHit> hits = new ArrayList<>();

            int rank = 1;
            for (Document document : documents.stream()
                    .limit(topKPerVariant)
                    .toList()) {
                hits.add(new RankedHit(variant.id(), rank++, document));
            }

            results.add(new QueryRetrievalResult(variant, hits));
        }

        return results;
    }
}
~~~

This snippet assumes each `retrieve` call uses the same security context and filters configured in the retriever. If tenant or ACL filters are passed per request, use an abstraction accepting validated filters and ensure the exact same filters apply to every variant. Never let query expansion alter access permissions.

### Building Document Identity

Metadata must be normalized during ingestion. For example, a document carrying `tenantId`, `sourceId`, `version`, and `chunkId`:

~~~java
import java.util.Map;
import org.springframework.ai.document.Document;

public final class DocumentIdentity {

    private DocumentIdentity() {}

    public static String of(Document document) {
        Map<String, Object> metadata = document.getMetadata();

        String tenantId = value(metadata, "tenantId");
        String sourceId = value(metadata, "sourceId");
        String version = value(metadata, "version");
        String chunkId = value(metadata, "chunkId");

        if (sourceId != null && version != null && chunkId != null) {
            return String.join("|",
                    tenantId == null ? "" : tenantId,
                    sourceId,
                    version,
                    chunkId);
        }

        String documentId = document.getId();
        if (documentId != null && !documentId.isBlank()) {
            return String.join("|",
                    tenantId == null ? "" : tenantId,
                    documentId);
        }

        return null;
    }

    private static String value(
            Map<String, Object> metadata,
            String key) {
        Object value = metadata.get(key);
        return value == null ? null : value.toString();
    }
}
~~~

If `sourceId` can change when documents are moved, use an immutable source ID managed by ingestion. If a source has multiple versions, keep `version` in the identity so historical queries are not merged erroneously with the current version. For data lacking identity, do not auto-merge.

### Merging Exact Duplicate Results

The example below merges matching identities and records which query variants found the document:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public record MergedHit(
        String identity,
        Document document,
        int bestRank,
        int appearances,
        Set<String> matchedQueryIds
) {}

public final class ExactDeduplicator {

    private ExactDeduplicator() {}

    public static List<MergedHit> merge(
            List<QueryRetrievalResult> results) {

        Map<String, MutableHit> merged = new LinkedHashMap<>();
        int unkeyedSequence = 0;

        for (QueryRetrievalResult result : results) {
            for (RankedHit hit : result.hits()) {
                String identity = DocumentIdentity.of(hit.document());

                // Keep candidate separate if there is no stable key.
                if (identity == null) {
                    identity = "unkeyed:" + result.variant().id()
                            + ":" + (++unkeyedSequence);
                }

                MutableHit current = merged.get(identity);
                if (current == null) {
                    current = new MutableHit(
                            identity, hit.document(), hit.rank());
                    merged.put(identity, current);
                }

                current.add(hit.variantId(), hit.rank());
            }
        }

        List<MergedHit> output = new ArrayList<>();
        for (MutableHit hit : merged.values()) {
            output.add(hit.toRecord());
        }
        return output;
    }

    private static final class MutableHit {
        private final String identity;
        private final Document document;
        private int bestRank;
        private int appearances;
        private final Set<String> queryIds = new LinkedHashSet<>();

        private MutableHit(
                String identity,
                Document document,
                int firstRank) {
            this.identity = identity;
            this.document = document;
            this.bestRank = firstRank;
        }

        private void add(String queryId, int rank) {
            appearances++;
            bestRank = Math.min(bestRank, rank);
            queryIds.add(queryId);
        }

        private MergedHit toRecord() {
            return new MergedHit(
                    identity,
                    document,
                    bestRank,
                    appearances,
                    Set.copyOf(queryIds));
        }
    }
}
~~~

This performs exact deduplication by identity. `appearances` is how many times the document appeared across lists; `matchedQueryIds` is how many distinct query branches found it. These two numbers differ if a single variant returned internal duplicates. In production, deduplicate within each variant list first or keep both counts to detect adapter bugs.

### Fusing Ranks with RRF

RRF uses rank rather than summing raw similarity scores:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public record FusedHit(
        String identity,
        Document document,
        double rrfScore,
        Set<String> matchedQueryIds
) {}

public final class ReciprocalRankFusion {

    private ReciprocalRankFusion() {}

    public static List<FusedHit> fuse(
            List<QueryRetrievalResult> results,
            int rrfConstant) {

        if (rrfConstant <= 0) {
            throw new IllegalArgumentException(
                    "RRF constant must be greater than zero");
        }

        Map<String, FusionAccumulator> accumulators = new HashMap<>();
        int unkeyedSequence = 0;

        for (QueryRetrievalResult result : results) {
            Set<String> seenInVariant = new LinkedHashSet<>();

            for (RankedHit hit : result.hits()) {
                String identity = DocumentIdentity.of(hit.document());
                if (identity == null) {
                    identity = "unkeyed:" + result.variant().id()
                            + ":" + (++unkeyedSequence);
                }

                // Each document contributes at most one rank per variant.
                if (!seenInVariant.add(identity)) {
                    continue;
                }

                FusionAccumulator accumulator = accumulators.computeIfAbsent(
                        identity,
                        key -> new FusionAccumulator(hit.document()));

                double contribution = result.variant().weight()
                        / (rrfConstant + hit.rank());
                accumulator.add(
                        contribution,
                        result.variant().id());
            }
        }

        List<FusedHit> output = new ArrayList<>();
        accumulators.forEach((identity, value) ->
                output.add(new FusedHit(
                        identity,
                        value.document,
                        value.score,
                        Set.copyOf(value.queryIds))));

        output.sort(Comparator.comparingDouble(FusedHit::rrfScore)
                .reversed());
        return output;
    }

    private static final class FusionAccumulator {
        private final Document document;
        private double score;
        private final Set<String> queryIds = new LinkedHashSet<>();

        private FusionAccumulator(Document document) {
            this.document = document;
        }

        private void add(double contribution, String queryId) {
            score += contribution;
            queryIds.add(queryId);
        }
    }
}
~~~

To weight the original query higher, set the original variant's `weight` greater than 1 while keeping other variants at chosen weights. Verify rankings on an evaluation set. The RRF score is an internal fusion score, not a relevance probability, and should not be compared directly across runs with different configurations.

## Near-Duplicates and Chunk Overlap

Exact deduplication does not remove two chunks with different IDs that repeat most of the same text. You can layer handling at multiple levels:

### Normalized Content Fingerprints

Normalize whitespace, line breaks, and non-semantic formatting, then hash to identify nearly identical copies. Never arbitrarily strip Vietnamese diacritics, numbers, dates, or technical symbols; such edits can make two differently meaningful passages look identical.

Compute fingerprints during ingestion and store them alongside version metadata. When two chunks share the same fingerprint, consider keeping one copy and linking source attributions if they are genuinely copies.

### Measuring Chunk Overlap

For two chunks from the same parent document and same version, compare token shingles or shared sentences to estimate overlap. If most content overlaps and one chunk merely adds a few trailing sentences, keep the chunk covering the needed information better or merge passages by parent within the token limit.

Never merge across version boundaries. A policy changing a single word from "must" to "may" is a critical change even when the rest of the text is identical.

### Semantic Near-Duplicates

Embedding similarity can spot differently worded passages expressing the same point. However, too low a threshold will erroneously merge conditions, exceptions, or opposite conclusions. Use it only as a combined signal:

- Same tenant, source, or clearly related document group.
- Same version or compatible validity window.
- Similarity exceeding a threshold validated on real data.
- Inspection of incremental information before dropping.

If two independent sources confirm the same requirement, preserve provenance for both or represent them as one evidence item carrying multiple citations. Never silently discard the second source.

## Selecting Diverse Context Within Token Budgets

Even after deduplication and fusion, the application still needs to choose a suitable context set. The candidate pool may still contain many relevant passages exceeding the token limit. Naively picking top K by score easily lets multiple chunks from one source fill the entire budget.

A practical strategy:

1. Ensure key evidence requirements have at least one candidate.
2. Pick documents with high relevance.
3. Penalize candidates overly similar to already-selected content.
4. Cap chunks from the same parent/source if doing so does not lose evidence.
5. Measure token budget on the actual sanitized text plus citation metadata.
6. Stop when the budget is exhausted or no remaining candidate adds sufficient marginal value.

MMR is a reference ranking method:

\[
\operatorname{MMR}(d)=
\lambda\,\operatorname{Rel}(d,q)
-(1-\lambda)\max_{s \in S}\operatorname{Sim}(d,s)
\]

Where \(S\) is the selected set, \(\operatorname{Rel}\) measures relevance to the query, \(\operatorname{Sim}\) measures similarity to already-selected passages, and \(\lambda\) tunes between relevance and diversity. MMR does not replace ACLs, freshness filters, or evidence coverage.

### Example Source-Capped Selection

Suppose the context budget allows 6 chunks. Candidates after fusion are:

| Candidate | Source | Relevance | Role |
|---|---|---:|---|
| A | Policy v3 | 0.96 | Core rule |
| B | Policy v3 | 0.94 | Mostly repeats A |
| C | Policy v3 | 0.91 | Exceptions |
| D | Audit guide v2 | 0.88 | Compliance check steps |
| E | Runbook v1 | 0.84 | Remediation procedure |
| F | Policy v3 | 0.82 | Repeats B |
| G | FAQ | 0.79 | Explanatory example |

Taking just the top 6 lets Policy v3 occupy 4 of 6 slots. Since B and F repeat A, context can keep A, C, D, E, and G, leaving the remaining slot for the best complementary evidence. This decision depends on the question: if asking only about rules and exceptions, C is valuable; if asking about audit procedures, D and E are mandatory too.

## Testing to Prevent Recurrence

Build fixtures containing the same document returned by multiple query variants, overlapping chunks, two versions of the same source, and two independent sources with similar content.

| Test Case | Input | Expected Verification |
|---|---|---|
| Same ID across variants | One document appears in 3 lists | Final context keeps one copy; query provenance includes all 3 variants |
| Internal duplicates in one variant | Same ID repeats within a single list | Contributes at most one rank for that variant |
| Different versions | Same source/chunk but different version | Not merged into a single evidence item |
| No stable ID | Document lacks ID and source metadata | Candidates kept separate, not erroneously merged |
| Chunk overlap | Two chunks, same parent, high overlap | Near-duplicate rule retains incremental information |
| Independent sources | Two sources confirm the same conclusion | Citations/provenance of both remain intact |
| ACL/tenant | Variants query with the same validated filter | No cross-tenant documents in candidates or context |
| Empty/duplicate query variants | Expansion produces duplicate queries | Filtered before retrieval, reducing calls |
| Candidates exceed budget | Many passages with high token counts | Context stays within budget and retains mandatory evidence |
| No results | All retrievers return empty lists | Returns insufficient-evidence status, no fabricated context |

### Example Exact Deduplication Test

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;

class ExactDeduplicatorTest {

    @Test
    void shouldMergeSameDocumentFoundByDifferentVariants() {
        Document policy = new Document(
                "doc-42",
                "MFA is mandatory for administrator accounts.",
                Map.of(
                        "tenantId", "tenant-a",
                        "sourceId", "access-policy",
                        "version", "v3",
                        "chunkId", "4.2"));

        QueryVariant original =
                new QueryVariant("q0", "MFA for admin", "original", 1.5);
        QueryVariant synonym =
                new QueryVariant("q1", "Multi-factor authentication", "synonym", 1.0);

        List<QueryRetrievalResult> input = List.of(
                new QueryRetrievalResult(original,
                        List.of(new RankedHit("q0", 1, policy))),
                new QueryRetrievalResult(synonym,
                        List.of(new RankedHit("q1", 2, policy))));

        List<MergedHit> actual = ExactDeduplicator.merge(input);

        assertThat(actual).hasSize(1);
        assertThat(actual.get(0).appearances()).isEqualTo(2);
        assertThat(actual.get(0).matchedQueryIds())
                .containsExactlyInAnyOrder("q0", "q1");
        assertThat(actual.get(0).bestRank()).isEqualTo(1);
    }
}
~~~

This test proves the same identity produces only one `MergedHit`, while still preserving appearance count and query provenance. Add another test verifying that two different versions produce two distinct identities.

### Monitoring Regressions

On the evaluation set, track before and after the fix:

- Recall@K, MRR, and nDCG.
- Evidence coverage for multi-faceted questions.
- Duplicate ratio and unique result ratio.
- Source diversity and percentage of context from a single source.
- Context token count and duplicate token ratio.
- Answer correctness, groundedness, and citation accuracy.
- Latency, model call count, and cost.

Do not optimize duplicate ratio alone. If deduplication is too aggressive, chunk count drops while Recall and evidence coverage drop as well. Choose configuration based on answer quality alongside diversity and cost.

## Symptom-Based Diagnostics

| Sign in Trace | Possible Cause | Remediation |
|---|---|---|
| Every variant returns the same top documents | Query variants too similar or retriever lacks discrimination | Diversify variants by angle and measure marginal gain |
| One document repeats with the same ID | Missing exact deduplication | Merge by identity and keep query provenance |
| Same content but different IDs | Ingestion generates unstable IDs or copies exist | Standardize source/version/chunk identity |
| Adjacent chunks repeat many sentences | Large overlap or poor chunk boundaries | Inspect chunk size/overlap and handle sibling chunks |
| Top results skew toward one query | List concatenation or skewed score fusion | Use RRF or evaluated fusion |
| One source occupies nearly all context | Missing diversity/source cap or source is truly canonical | Check relevance, authority, and evidence requirements |
| Context shrinks, yet answer quality drops | Overly aggressive deduplication | Keep exceptions, versions, and independent sources |
| Candidates contain another tenant's documents | Inconsistent filters or identity uses only local ID | Fix ACL/filters before retrieval and inspect backend |
| Token budget exceeded after merging | K capped only per variant | Apply global cap after fusion |
| Latency scales with variant count | Sequential retrieval calls | Cap variants, run in parallel with bounded concurrency |

If running retrieval in parallel, enforce concurrency limits and per-branch timeouts. Never spawn unbounded tasks from LLM output. When a branch fails, log partial failure and decide whether to proceed with remaining branches under SLA or return an error.

## Common Remediation Mistakes

| Wrong Fix | Why It Causes Harm | Proper Approach |
|---|---|---|
| Lowering `topK` on all queries immediately | Can lose evidence needed for individual facets | Measure per-query recall, then cap global candidate pool |
| Keeping only documents appearing most often | Can bias toward paraphrased variants | Use rank fusion and controlled variant weights |
| Merging all passages with high cosine similarity | Can delete important exceptions or conditions | Combine similarity with source/version and incremental info |
| Merging by `sourceId` while ignoring version | Breaks historical queries | Use identity with version and locator |
| Dropping a second source for reaching the same conclusion | Loses independent corroboration and citations | Keep multiple provenances when sources add value |
| Treating scores from multiple queries as one scale | Ranking skewed by differing scales | Use rank fusion or verified normalization |
| Deduplicating only at prompt assembly | Candidate metrics and reranking remain noisy | Merge before rerank, then select context |
| Stripping metadata to save context | Loses ACLs, citations, and traceability | Separate internal metadata from model-facing text |
| Running unbounded parallel variants | Queueing, rate limits, and cost spikes | Bounded concurrency and query budgets |

## Operational Checklist

- Keep the original question and generate only variants with clear search objectives.
- Remove empty or duplicate query variants prior to retrieval.
- Record each variant's candidate list, ranks, and query provenance separately.
- Use stable document identities including tenant, source, version, and suitable chunk locators.
- Exact-deduplicate before fusion and retain `matchedQueryIds`.
- Use RRF or an evaluated rank fusion method when scores lack a shared scale.
- Handle chunk overlap and near-duplicates while checking source/version and incremental content.
- Keep independent sources when they provide valuable corroborating evidence.
- Rerank, diversify, and enforce a global token budget after merging.
- Maintain consistent ACL, tenant, freshness, and language filters across every query branch.
- Monitor duplicate ratio, unique evidence ratio, source share, context tokens, and answer quality.
- Test duplicates, versions, missing identity, ACLs, empty results, and context budgets.
- Bound concurrency and query variant counts to control latency, quota, and cost.

Multi-query helps only when additional query branches contribute new evidence. When the application retains ranks and provenance, merges by stable identity, fuses rankings, handles near-duplicate chunks safely, and selects context by relevance and evidence coverage, a Spring AI RAG system can cut duplicate passages while preserving independent sources, critical conditions, and answer quality.
