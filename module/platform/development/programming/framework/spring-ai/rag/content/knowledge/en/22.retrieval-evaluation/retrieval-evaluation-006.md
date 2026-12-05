# Grouping Results by Language, Query Type, and Document Freshness

An average Recall@K or nDCG score does not tell you whether a Retrieval-Augmented Generation (RAG) system works well for every user and every question type. A retriever may perform well on common Vietnamese queries while struggling on queries mixing English and Vietnamese; handle single-fact lookups well while missing evidence in multi-step questions; or favor newer documents even when a user asks about last year's policy.

Therefore, retrieval evaluation needs to group results by attributes that alter search behavior and relevance criteria. This lesson focuses on three dimensions: **language**, **query type**, and **document freshness**. Grouping helps locate where the system degrades, diagnose root causes, and select appropriate changes for embeddings, query transformation, filters, ranking, or index update policies.

In the `SPRING_AI_RAG` module, retrieval is the step of fetching evidence from a vector store or combined sources before augmenting context for the language model. Group-based evaluation must examine the quality of retrieved documents, evidence coverage, temporal validity, and operational cost. Overall metrics remain necessary, but they cannot replace per-group analysis.

## Why Group Results?

A system can achieve high Recall@10 across an entire test set yet still fail on a critical question group. For instance, if most test data consists of short Vietnamese questions while only a few are multilingual, the overall average will be dominated by the majority group and fail to reflect the experience of the smaller sample group.

Grouping helps answer specific questions:

- Does the retriever handle accented Vietnamese, unaccented Vietnamese, and queries mixing English terminology well?
- Which query types most often lack evidence: direct lookup, comparison, multi-hop, procedural, or temporal queries?
- When a question asks for current status, does the system return expired documents?
- When a user asks about a historical point in time, does the system retain the right older version instead of pulling only the newest document?
- Does a change that boosts the overall score cause a severe drop on an important group?

Grouping also helps distinguish data issues from algorithmic issues. If Vietnamese queries have no Vietnamese documents in the corpus, swapping the embedding model may not solve the coverage gap. If current documents have not been ingested yet, increasing `topK` may only inject more outdated documents into the context.

## Designing a Labeled Evaluation Dataset

To compare groups meaningfully, each test query needs consistent metadata and relevance labels. Store one record per query alongside the set of documents or chunks judged capable of supporting the query.

An evaluation record can contain:

| Field | Description |
|---|---|
| `queryId` | Stable ID of the question |
| `queryText` | Original query content |
| `queryLanguage` | Primary language of the query |
| `languageMix` | Secondary languages or mixed terminology in the query |
| `questionTypes` | One or more question types |
| `asOfTime` | Point in time the answer should reflect |
| `freshnessRequirement` | Requirement for current, historical, or time-unbounded documents |
| `answerable` | Whether the corpus has sufficient evidence to answer |
| `relevantDocuments` | Relevant document/chunk IDs and relevance levels |
| `requiredEvidence` | Mandatory points or sources that must be found |
| `corpusSnapshot` | Corpus/index version used during the evaluation run |

Do not derive all labels solely from the output of the retriever under evaluation. If you only label documents found by the current system, the evaluation set will miss valid documents the system failed to retrieve. Combine expert annotation, manual corpus searches, authoritative sources, and pooling results from multiple independent systems.

### Building relevance labels

Not every document has only two states—relevant or not relevant. For questions needing graded evidence levels, use a rating scale:

| Label | Meaning | Example |
|---:|---|---|
| 3 | Direct, complete, and in-scope support | Current policy stating the exact queried condition |
| 2 | Mostly supports, though needs an extra source or context | Document explains the procedure but omits one exception |
| 1 | Background relevance, provides context only | Document defines related terminology |
| 0 | Irrelevant or out of scope | Document on the same topic applying to a different system |

For temporal queries, the same document can receive different labels depending on `asOfTime`. An expired policy document may be irrelevant for “what rule applies today?”, yet carry high relevance as evidence for “what was the rule in 2022?”. Thus, labels must be tied to both the question and the timestamp, not merely the query-document pair.

### Splitting sets and avoiding data leakage

Split development and test sets by query, user group, or data source as appropriate. If multiple questions are created from the same document or template, avoid letting near-duplicates appear in both sets and create artificially optimistic results.

When comparing retrieval configurations:

- Use the exact same corpus snapshot, relevance labels, and evaluation timestamp.
- Hold chunking, filters, `topK`, and candidate pools fixed when evaluating a single component in isolation.
- Record versions of the embedding model, query transformation, reranker, and index.
- Do not modify labels after inspecting one configuration's results without a formal adjudication process.
- Keep the final test set isolated so you do not continually tune against it.

## Grouping by Language

Language affects tokenizers, embeddings, phrasing, terminology, and sentence structure. In multilingual knowledge bases, distinguish the language of the query from the language of expected or actually retrieved documents.

### Language attributes to record

| Attribute | Example | Why Separate It |
|---|---|---|
| Query language | `vi`, `en`, `ja` | Reflects the language users ask in |
| Relevant document language | `vi`, `en`, `vi+en` | Shows which language collection holds the best evidence |
| Retrieved document language | Distribution of `vi`, `en` in top K | Detects retriever bias toward one language |
| Desired output language | `vi` or `en` | Separates retrieval quality from answer phrasing quality |
| Language mixing style | Vietnamese with English API/class names | Tests technical terminology handling |

Do not assign only a single language label when a query mixes languages. For example, “Làm sao xử lý `Connection refused` trong Spring Boot?” is primarily Vietnamese while containing an English error string and technology name. You can store `queryLanguage=vi` and `languageMix=[en-technical]`.

### Useful test groups

- Accented Vietnamese.
- Unaccented Vietnamese or common typos.
- Vietnamese mixed with English terminology.
- Purely English queries.
- Multilingual queries or queries with translated segments.
- Queries containing API names, class names, error codes, or identifiers that should not be translated.

For Vietnamese, include variations in tone marks, abbreviations, synonyms, and English-Vietnamese terms. Never treat stripping diacritics as an unconditionally safe normalization step; identifiers, proper names, or words can change meaning when diacritics are removed.

### Metrics by language

Measure Recall@K, Precision@K, MRR, and nDCG separately for each query language. Simultaneously check the proportion of retrieved documents whose language complies with policy. If a user asks in Vietnamese, the system may return an English document when it is the sole authoritative source; do not treat this as an error if the product permits cross-lingual retrieval and the answer is still phrased in Vietnamese.

Questions to verify:

- Is Recall lower for Vietnamese queries than for English queries?
- Do accented and unaccented queries retrieve the same set of evidence?
- Are English identifiers rewritten or mistranslated?
- Do Vietnamese queries retrieve only Vietnamese documents even when the English source is authoritative?
- Does the model locate cross-lingual relevant documents when policy allows?

If Vietnamese Recall is low while the corpus lacks relevant Vietnamese documents, consider adding content, translations, or a cross-lingual retrieval strategy. Swapping the embedding model is just one hypothesis to test, not the default conclusion.

## Grouping by Question Type

Question type determines the structure of evidence required. A factual lookup query can be supported by one passage; comparison or multi-step questions typically require multiple documents, conditions, or sources.

### Question type label taxonomy

Use the following groups; a single question may carry multiple labels:

| Type | Characteristics | Retrieval Requirement |
|---|---|---|
| Factual lookup | Asks for a specific value, definition, or rule | Find the exact source and passage with the direct answer |
| Conceptual explanation | Asks “what is”, “why”, or how a mechanism works | Find definitions along with needed explanations or examples |
| Procedural | Asks how to execute step-by-step | Cover full sequence, conditions, and exceptions |
| Comparative | Compares two or more options | Evidence for each subject across matching criteria |
| Multi-hop | Requires combining facts across passages or sources | Retrieve all evidence components, not just one passage near the query |
| Diagnostic | Asks root cause or troubleshooting steps | Retrieve symptoms, conditions, confirmed causes, and fixes |
| Temporal | Asks current state, history, or changes between milestones | Select the right version and effective period |
| Unanswerable | Corpus lacks enough evidence to answer | Avoid returning documents that induce false confidence; support abstention |

Labels should describe evidence requirements rather than relying purely on opening question words. A sentence starting with “why” could be a conceptual explanation or incident diagnostics; a sentence containing “compare” may also be temporal if asking about two versions at two points in time.

### Evaluating each type separately

For lookup, Recall@K and MRR show whether the direct source appears early. For procedural, verify all steps and conditions; finding only one step is not success. For comparative, measure coverage per subject. For multi-hop, use `requiredEvidence` to verify all required components were retrieved.

You can define Evidence Coverage@K:

\[
\operatorname{EvidenceCoverage@K}(q)=
\frac{\text{number of mandatory evidence items found in top K}}
{\text{total number of mandatory evidence items for }q}
\]

This metric complements Recall@K when a question requires multiple pieces of evidence. For example, a query comparing PostgreSQL and MongoDB across three criteria has six evidence groups in its label set (each database needs evidence for three criteria). If retrieval finds only three of the six groups, Evidence Coverage@K is 0.5 even if top K contains many generally related passages.

For questions unanswerable from the corpus, do not compute Recall as a query with an empty gold set in a way that causes division by zero. Separately evaluate the ability to recognize missing evidence: the rate at which the system still returns irrelevant documents, proper abstention rate, and false-abstention rate on answerable queries.

## Grouping by Document Freshness and Validity

“New document” and “currently effective document” are not the same concept. A newly crawled document may be a copy of old content; a policy issued last year may still be in effect. Conversely, a freshly updated page might contain unapproved draft information.

### Separating timestamps

Store separate date/time fields:

| Field | Meaning |
|---|---|
| `publishedAt` | Date the source published the content |
| `updatedAt` | Date the source updated the content |
| `fetchedAt` | Date the application ingested the data |
| `effectiveFrom` | Date the content takes effect |
| `effectiveTo` / `expiresAt` | Date the content expires |
| `asOfTime` | Point in time the query requires the answer to reflect |

Never use `fetchedAt` in place of `publishedAt` or `updatedAt`. A crawler running today does not turn an old document into a fresh document. If the source omits an update date, record it as unknown and avoid inferring it from ingestion time.

### Grouping by question temporal requirement

| Group | Example Question | Evaluation Rule |
|---|---|---|
| Current | “What is the current regulation?” | Prioritize documents effective at `asOfTime`; penalize expired documents presented as current |
| Historical | “What procedure applied in 2022?” | Documents effective during the queried period count as valid evidence |
| Version comparison | “What changed between v2 and v3?” | Must locate both versions and differing sections accurately |
| Time-unbounded | “What is a vector index?” | Freshness may matter less than accuracy and authority |
| Recent news/events | “Were there any changes this week?” | Requires clear corpus snapshots and update timestamps |

### Grouping by document age

In problems where age is a useful signal, create buckets such as:

- 0–30 days.
- 31–180 days.
- Over 180 days.
- Undetermined timestamp.

These thresholds are illustrative examples. Operational docs may need freshness measured in hours or days; standards docs may remain stable for years. Pick buckets matching your domain's rate of change and never use age as a substitute for effective status.

### Temporal retrieval metrics

Besides Recall@K and nDCG, you can measure:

- **Current Evidence Recall@K:** proportion of relevant evidence effective at `asOfTime` appearing in top K.
- **Valid Document Rate@K:** proportion of results with valid effective status at query time.
- **Stale Exposure@K:** proportion of expired results still appearing in top K.
- **Historical Version Accuracy:** rate at which historical queries locate the exact queried version or period.
- **Temporal Evidence Coverage@K:** coverage of mandatory evidence scoped to the timestamp.

These metrics require clear denominators. For instance, `Stale Exposure@K` should only be computed over documents with known validity metadata; documents missing dates should be reported separately as unknown rather than silently treated as fresh or stale.

## Analyzing Intersections Across Groups

The three dimensions—language, query type, and freshness—can interact. For instance, a procedural Vietnamese question about a current policy may face different issues than an English lookup question about an older API version.

Start with marginal slices:

- By query language.
- By question type.
- By temporal requirement and document age.

Then choose a few business-meaningful intersections, such as:

- `vi` + `multi-hop`.
- `vi` + `current`.
- `en` + `historical`.
- `vi+en-technical` + `diagnostic`.
- `procedural` + `current`.

Do not generate every combination if cell sample counts become too small. A slice with 3–5 queries can fluctuate wildly and is insufficient for conclusions. Merge neighboring groups, gather more samples, or clearly report confidence intervals and sample sizes.

### Macro and micro averages

Micro average pools all queries together before computing metrics; larger groups contribute more heavily. Macro average computes each group's metric first and then averages them, giving every group equal weight.

| Aggregation Method | Advantage | Limitation |
|---|---|---|
| Micro average | Reflects performance under real traffic distribution | Large groups can obscure small groups |
| Macro average | Shows balance across groups | Small-sample groups can make results volatile |
| Weighted macro | Assigns weights by business criticality or traffic share | Weights must be justified and agreed upon upfront |

Report both micro and macro averages alongside sample-size tables. If a group carries high risk, such as questions about currently effective policies, set dedicated minimum thresholds instead of letting the overall average decide.

## Example of Grouping and Computing Metrics

An application-defined evaluation data structure:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Set;

public record RetrievalEvalCase(
        String queryId,
        String queryLanguage,
        Set<String> languageMix,
        Set<String> questionTypes,
        String freshnessRequirement,
        Instant asOfTime,
        Set<String> relevantDocumentIds,
        boolean answerable
) {}

public record RetrievedItem(
        String documentId,
        String documentLanguage,
        Instant effectiveFrom,
        Instant effectiveTo,
        Instant updatedAt,
        double score
) {}

public record RetrievalEvalResult(
        RetrievalEvalCase testCase,
        List<RetrievedItem> rankedItems
) {}
~~~

These types are application evaluation data models, not mandatory Spring AI APIs. Retriever output should be mapped into this structure while preserving ranking order and document metadata.

Example computing Recall@K for a query:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class RetrievalMetrics {

    private RetrievalMetrics() {}

    public static double recallAtK(
            Set<String> relevantIds,
            List<RetrievedItem> rankedItems,
            int k) {

        if (relevantIds.isEmpty()) {
            throw new IllegalArgumentException(
                    "Recall is undefined when there are no relevant documents");
        }

        Set<String> retrievedIds = new HashSet<>();
        rankedItems.stream()
                .limit(k)
                .map(RetrievedItem::documentId)
                .forEach(retrievedIds::add);

        long found = relevantIds.stream()
                .filter(retrievedIds::contains)
                .count();

        return (double) found / relevantIds.size();
    }
}
~~~

For `answerable=false`, evaluate the insufficient-evidence branch separately rather than calling `recallAtK` with an empty relevant set.

### Creating slices along each dimension

Example grouping results by query language and question type:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

Map<String, List<RetrievalEvalResult>> slices = new HashMap<>();

for (RetrievalEvalResult result : results) {
    RetrievalEvalCase testCase = result.testCase();

    String languageKey = "language=" + testCase.queryLanguage();
    slices.computeIfAbsent(languageKey, key -> new ArrayList<>())
            .add(result);

    for (String questionType : testCase.questionTypes()) {
        String typeKey = "questionType=" + questionType;
        slices.computeIfAbsent(typeKey, key -> new ArrayList<>())
                .add(result);
    }

    String freshnessKey =
            "freshness=" + testCase.freshnessRequirement();
    slices.computeIfAbsent(freshnessKey, key -> new ArrayList<>())
            .add(result);
}
~~~

A query with multiple `questionTypes` will appear in multiple slices. When computing macro averages across question types, clearly state that this is multi-label slicing; do not sum query counts across groups as if they were mutually exclusive. For intersection reports, use composite keys and build only predefined groups.

### Checking whether a document is effective at query time

You can check the validity interval against `asOfTime`:

~~~java
import java.time.Instant;

public final class FreshnessRules {

    private FreshnessRules() {}

    public static boolean isEffectiveAt(
            RetrievedItem item,
            Instant asOfTime) {

        boolean started = item.effectiveFrom() == null
                || !item.effectiveFrom().isAfter(asOfTime);
        boolean notExpired = item.effectiveTo() == null
                || item.effectiveTo().isAfter(asOfTime);

        return started && notExpired;
    }
}
~~~

The example uses a half-open interval `[effectiveFrom, effectiveTo)`: the document becomes effective at `effectiveFrom` and expires right at `effectiveTo`. Boundary rules must align with the source system. If both timestamps are missing, the function treats the document as unrestricted in time; in real reports, still separate an `unknown` group so missing metadata is not confused with confirmed validity.

## Group-Based Evaluation Workflow

An evaluation cycle can follow this sequence:

1. **Lock targets:** identify user segments, languages, question types, and temporal requirements to guarantee.
2. **Standardize labels:** agree on taxonomies for language, question type, freshness requirement, and relevance scale.
3. **Freeze the corpus:** capture document snapshot, index, parser, chunking, and temporal metadata.
4. **Build representative queries:** sample across each group and add rare yet critical cases.
5. **Run retrieval:** save top K, scores, filters, model revisions, and traces for every query.
6. **Compute metrics:** Recall@K, Precision@K, MRR, nDCG, evidence coverage, and freshness metrics per group.
7. **Analyze discrepancies:** inspect queries, gold documents, retrieved documents, languages, versions, and miss reasons.
8. **Compare configurations:** run paired comparisons on the same query IDs; vary one component at a time when isolating root causes.
9. **Estimate uncertainty:** report sample counts, confidence intervals, and per-query variance.
10. **Decide actions:** improve data, embeddings, rewrites, filters, ranking, or freshness policies based on failing groups.

### Using confidence intervals and paired comparisons

Average scores on a small set can shift markedly when adding or removing just a few queries. Use query-level bootstrapping to estimate confidence intervals for Recall@K, MRR, or nDCG. When comparing two configurations, bootstrap per-query differences on the same query IDs instead of treating the two result sets as independent.

Do not merely report “Recall rose 2%”. Record the query count, baseline value, new value, delta, confidence interval, and any regressing groups. For small groups, treat results as a signal to collect more data rather than a firm conclusion.

## Reading Results and Diagnosing Causes

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Low Recall specifically for Vietnamese | Poorly suited embedding, missing Vietnamese docs, query rewrite distorting terms | Check corpus coverage, accented/unaccented queries, and rewrite variants |
| Vietnamese queries return mostly English docs | Cross-lingual retrieval or misconfigured language metadata filter | Check language policy and English-Vietnamese evidence quality |
| Strong lookup yet weak multi-hop | Narrow candidate pool, missing query decomposition, or missing source | Check `requiredEvidence` and per-step recall |
| Procedural queries miss final steps | Chunking splits procedure, ranking favors opening paragraphs | Check parent-child structure and evidence coverage |
| Temporal queries return expired docs | Missing validity metadata or wrong time filter | Check `effectiveFrom`, `effectiveTo`, `asOfTime`, and index snapshot |
| Historical queries return only latest version | Ranking boosts recent updates without checking queried timestamp | Evaluate version retrieval and effective-interval filtering |
| High micro score yet low macro score | Small or specialized groups perform poorly | Inspect each slice, grow samples, and set thresholds on critical groups |
| High Recall yet low Precision | Overly broad candidate pool or insufficient filtering | Check metadata filters, reranker, and top K |

A scorecard points out where degradation occurs, while traces and failure examples explain why. Save representative queries per group: successful queries, failed queries, borderline queries, and unanswerable queries.

## Reporting Results

A minimal report should include:

- Corpus/index snapshot and evaluation date.
- Versions of embeddings, retriever, rewrite model, reranker, and filter config.
- Query counts by language, question type, and freshness requirement.
- Recall@K, Precision@K, MRR, nDCG, and evidence coverage per group.
- Valid Document Rate@K, Stale Exposure@K, and Historical Version Accuracy for the temporal group.
- Micro, macro, and weighted macro averages with weighting details.
- Confidence intervals or uncertainty measures, especially for small groups.
- Failure examples and confirmed root causes.
- p50/p95 latency, model call counts, tokens, and cost per group.
- Next actions, owners, and re-verification criteria.

Example summary table:

| Slice | Queries | Recall@5 | MRR | nDCG@5 | Notes |
|---|---:|---:|---:|---:|---|
| `vi` | 120 | 0.82 | 0.71 | 0.78 | Includes technical queries |
| `en` | 90 | 0.88 | 0.79 | 0.84 | Better baseline |
| `vi+en-technical` | 45 | 0.74 | 0.63 | 0.69 | Needs review on identifiers and rewrites |
| `multi-hop` | 60 | 0.61 | 0.52 | 0.58 | Missing some mandatory evidence |
| `current` | 80 | 0.86 | 0.77 | 0.82 | Also inspect stale exposure |
| `historical` | 35 | 0.68 | 0.59 | 0.64 | Hard to locate exact old versions |

The numbers above illustrate presentation format only and are not measurements from an actual system. When writing a real report, fill in metrics from your evaluation set and specify `K`, metric formulas, valid sample counts, and confidence intervals.

## Common Grouping Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Reporting only a single average score | Masks regressing groups | Report metrics by slice and macro average |
| Assigning language from a single field | Misses mixed-language queries and cross-lingual docs | Store query language, document language, and language mix separately |
| Allowing only one question type per query | Loses information on multi-intent queries | Allow multi-label tagging and document aggregation rules |
| Treating newly crawled docs as fresh docs | Misjudges freshness | Distinguish published, updated, fetched, and effective times |
| Treating old docs as irrelevant | Breaks historical queries | Attach `asOfTime` and temporal labels per query |
| Building gold sets solely from current retriever hits | Misses valid unretrieved documents | Pool multiple sources and conduct independent review |
| Comparing two configs on different corpora | Cannot tell if changes stem from retriever or data | Lock snapshot and labels |
| Concluding from overly small slices | Easy to overfit to noise | Report sample sizes, confidence intervals, and collect more data |
| Using micro average as sole criterion | Low-traffic user groups get ignored | Combine macro averages and criticality-based thresholds |
| Failing to save retrieval traces | Cannot diagnose root causes | Log ranked IDs, scores, filters, and model revisions |

## Implementation Checklist

- Attach `queryLanguage`, `languageMix`, `questionTypes`, `freshnessRequirement`, and `asOfTime` to every query case.
- Store document language, version, update date, and effective period.
- Build relevance labels and `requiredEvidence` independently of the retriever under test.
- Include accented/unaccented, multilingual, identifier-heavy, and technical queries.
- Include lookup, procedural, comparative, multi-hop, diagnostic, temporal, and unanswerable queries.
- Evaluate current and historical queries against their exact target timestamps.
- Compute Recall@K, Precision@K, MRR, nDCG, and evidence coverage per group.
- Track Valid Document Rate@K, Stale Exposure@K, and Historical Version Accuracy.
- Report micro, macro, weighted macro averages, sample sizes, and confidence intervals.
- Keep corpus snapshot, index, model, filters, and top K consistent during comparisons.
- Save traces and failure examples to diagnose causes per slice.
- Track latency, tokens, and cost per group to understand quality-operations trade-offs.

Grouping by language, question type, and freshness aligns retrieval evaluation with how users actually ask questions and when they need answers. When labels are properly designed, temporal metadata is clearly distinguished, and results are reported both per slice and system-wide, teams can spot weaknesses hidden by averages, prioritize exact root causes, and improve evidence quality for Spring AI RAG.
