# Building a Question Set with Gold Evidence Passages and Expected Sources

In a **SPRING_AI_RAG** application, retrieval evaluation is only meaningful when the system knows what kind of evidence a question requires, where that evidence resides, and which sources are acceptable. A plain list of questions is not enough to measure retrieval quality: without ground-truth labels, the development team cannot determine which results are correct, which are merely on-topic, and which come from the wrong document version.

A good retrieval evaluation set links each question to **gold evidence passages**, **expected sources**, and the conditions required to answer. For multi-part questions, the dataset must also record each aspect that needs to be supported. For questions without an answer in the repository, the label must explicitly indicate that the corpus does not contain sufficient evidence to answer.

This lesson guides you through designing, collecting, labeling, and managing a question set with gold evidence for RAG. The goal is to create a reproducible benchmark that reflects real queries, distinguishes correct sources from merely related ones, and supports retrieval error analysis in a Spring AI pipeline.

## 1. Why Do We Need Questions Linked to Gold Evidence?

Suppose a user asks: “How long does the current policy require production logs to be retained?”. The retriever returns three passages:

- One passage in the current policy clearly stating the retention period.
- One passage in an old guide stating a different period.
- One blog post speaking generally about log retention periods.

All three passages share keywords close to the question. If you only check similarity scores or whether the answer sounds plausible, the system may be mistakenly evaluated as successful even though it used an outdated document or a non-authoritative source.

The evaluation set needs to specify:

1. What information is the question asking for?
2. Which passage or set of passages actually supports the answer?
3. Which source is authoritative and which version is still in effect?
4. Are there multiple alternative passages, or must multiple passages be combined?
5. Which conditions, exceptions, or scopes must be preserved?
6. Does the corpus contain enough evidence to answer?
7. If insufficient, is the right behavior to abstain from concluding, ask for clarification, or retrieve from another source?

A ground-truth label does not necessarily consist of a single chunk. A question can be supported by multiple equivalent passages, multiple independent sources, or a set of passages that must be combined. The label structure must be able to express that.

## 2. Distinguishing Question, Evidence Passage, and Expected Source

These three entities are related but cannot substitute for one another.

| Entity | Meaning | Example |
|---|---|---|
| Evaluation question | How the user requests information | “How long are production logs retained?” |
| Gold evidence passage | Text segment directly supporting the answer | Policy section stating the retention period is 45 days |
| Expected source | Document, system, or issuing body containing the evidence | Retention Policy version 4, current status |
| Condition/scope | Boundary determining whether the evidence applies | Production environment, tenant A, effective from a specific date |
| Facet | A required piece of information in the question | Retention period, exceptions, applicable scope |

An **evidence passage** is a content unit verified by an evaluator. It may correspond to a chunk after ingestion, but it does not necessarily match the vector store's chunk boundaries. A **source** is the document or system from which that passage originates. A **chunk** is the technical unit split by the pipeline for embedding and retrieval.

You must maintain a mapping from each gold evidence passage to one or more chunks generated in each index version. When chunking changes, the gold evidence can still point to the original passage, and the evaluation system then maps that passage to the new chunks.

## 3. Defining Evaluation Units and Stable Identifiers

Before collecting questions, agree on the identifiers:

- **question_id:** stable identifier of the question.
- **source_id:** identifier of the content source.
- **document_id:** identifier of the document in the system.
- **document_version:** content version.
- **passage_id:** identifier of the evidence passage in the original document.
- **chunk_id:** identifier of the chunk after an ingestion run.
- **facet_id:** identifier of the facet that needs to be supported.
- **corpus_snapshot_id:** corpus version used in the benchmark.

Do not use line numbers in a file, current rank in a retrieval list, or IDs regenerated on every index run as long-term gold identifiers. Those values can change when documents are updated or chunking is reconfigured.

An original passage identifier can be constructed from the document, version, and logical position, for example:

```text
source_id: policy-library
document_id: retention-policy
document_version: 4
passage_id: retention-policy-v4-section-3-2
chunk_id: retention-policy-v4-section-3-2-chunk-01
```

If a document does not have stable section IDs, you can store the page, heading path, character offset, or a content hash along with position information. A hash helps detect content changes, but a hash alone should not replace source and position metadata.

### 3.1. Storing Both Passage Location and Original Content

A gold evidence record should store enough information for evaluators to locate the passage in the source:

- Document name and version.
- Heading or section path.
- Page, paragraph, table, or logical position.
- Character offsets if the format permits.
- Original excerpt or reference to the snapshot version.
- Surrounding context needed for accurate interpretation.

For PDFs, page location can be important. For HTML or wikis, heading paths and normalized URLs can be useful. For tables, you must store the table title, column names, units, and footnotes, because a data cell detached from that information may lose its meaning.

## 4. Designing the Schema for an Evaluation Sample

The schema should be clear enough for machines to compute metrics and for humans to inspect labels. Not every field needs to be mandatory for every question type, but core fields must be consistent.

Example of a JSON record:

```json
{
  "question_id": "rag-ret-0001",
  "question": "How long does the current policy require production logs to be retained?",
  "language": "en",
  "query_type": "factual_lookup",
  "answerability": "answerable",
  "expected_scope": {
    "environment": "production",
    "document_status": "current"
  },
  "facets": [
    {
      "facet_id": "retention-period",
      "description": "Production log retention period",
      "required": true
    }
  ],
  "gold_evidence_groups": [
    {
      "group_id": "period-evidence",
      "match_mode": "any",
      "passages": [
        {
          "source_id": "policy-library",
          "document_id": "retention-policy",
          "document_version": "4",
          "passage_id": "retention-policy-v4-section-3-2",
          "relevance": 3
        }
      ]
    }
  ],
  "expected_sources": [
    {
      "source_id": "policy-library",
      "document_id": "retention-policy",
      "version": "4",
      "authority": "authoritative"
    }
  ],
  "reference_answer": "According to the current policy, production logs are retained for 45 days.",
  "notes": "Only version 4, which is currently in effect in this corpus snapshot, is accepted."
}
```

This is an illustrative schema defined by the development team, not a mandatory Spring AI schema. You can use JSONL so that each line is a sample, which is convenient for version control, streaming evaluation, and comparing runs.

### 4.1. Core Fields

| Field | Purpose |
|---|---|
| question_id | Stable and unique identifier |
| question | Question exactly as a user might ask it |
| language | Language and variant to evaluate |
| query_type | Request type: factual, comparison, multi-hop, lookup… |
| answerability | Whether it can be answered from the corpus snapshot |
| expected_scope | Scope, tenant, environment, time, version |
| facets | Aspects requiring supporting evidence |
| gold_evidence_groups | One or more sets of evidence passages |
| expected_sources | Expected sources and authority levels |
| reference_answer | Standard answer or content criteria |
| annotation_notes | Labeling rationale, exceptions, or disputed points |
| corpus_snapshot_id | Corpus snapshot to which the label applies |

Separate `expected_sources` from `gold_evidence_groups` because a single source can contain multiple evidence passages, and a single passage can be stored across multiple mirror systems. You should also distinguish required sources from accepted alternative sources.

## 5. Writing Questions Representative of Real Queries

A good question set must reflect how real users phrase questions. If every sample is written verbatim from document headings, the benchmark may measure keyword matching rather than natural language retrieval.

Sources of questions can include:

- Anonymized queries from production logs.
- Questions collected from support teams or domain experts.
- Questions written by evaluators from real-world tasks.
- Phrasing variations created by experts from the same intent.
- Multi-step questions built from workflows users commonly perform.

When using real logs, sanitize personal data, secrets, and tenant information before adding them to the benchmark. Keep only the fields needed for evaluation goals.

### 5.1. Covering Diverse Query Types

The set should include the following groups:

| Group | Example | What to Measure |
|---|---|---|
| Factual lookup | “How long is the log retention period?” | Finding a passage with a direct answer |
| Conditional lookup | “Does it apply to production?” | Preserving the right environment and scope |
| Comparison | “Compare policy v3 and v4” | Finding evidence from both versions |
| Multi-facet | “What are the retention period and exceptions?” | Facet coverage |
| Multi-hop | “Which role approves changes and where is the evidence stored?” | Combining multiple sources or sections |
| Synonyms | “Transaction history” when the document says “transaction log” | Terminology handling |
| Abbreviations/identifiers | “Which errors does API XYZ-42 handle?” | Exact matching of names and codes |
| Follow-up | “What about the staging environment?” | Using a clarified query |
| Ambiguous | “Does it support that?” with multiple prior objects | Recognizing the need for clarification |
| Unanswerable | Asking about a policy not in the corpus | Avoiding false retrieval and guessing |

Do not let common basic questions make up almost the entire evaluation set. Stratify by business domain, difficulty, language, length, number of conditions, and answerability.

### 5.2. Preserving Natural Phrasing

You should not rewrite every question into formal document-like prose. A question like “how many days are prod logs kept?” can be a useful sample if that is how real users communicate.

You can store two fields:

- raw_question: the verbatim question after removing unnecessary identifying information.
- normalized_question: a form-corrected version if the benchmark needs to compare normalization.

Do not replace the original question with one rewritten by an annotator, as that can hide the real-world difficulty of retrieval.

## 6. Identifying Gold Evidence Passages

Gold evidence is content verified to support the answer. Labeling must focus on the evidence genuinely required, not just passages that share keywords with the question.

### 6.1. Selecting a Passage Sufficient to Support a Claim

A gold passage should contain:

- The statement or fact that directly answers the question.
- The target subject and applicable scope.
- Conditions or exceptions if they affect the answer.
- Units, dates, or versions if applicable.
- Minimal context to prevent misinterpretation.

For example, the phrase “45 days” alone is insufficient without knowing which type of log it applies to. The evidence passage needs to include both the subject and the production condition, or link to another passage containing that information.

### 6.2. Distinguishing Related Passages from Sufficient Evidence

A chunk may talk about the retention policy without containing the retention period. It is topically related but insufficient to answer “how long?”.

You can use relevance levels:

| Label | Meaning |
|---:|---|
| 3 | Direct evidence, sufficient to support a facet |
| 2 | Important supplementary evidence or requires combining with another passage |
| 1 | Topically related but does not support the required conclusion |
| 0 | Irrelevant, wrong scope, or misleading |

If a metric only uses relevant/not relevant, levels 2 and 3 can be mapped to relevant according to a published rule. However, you should retain granular labels for nDCG evaluation or error analysis.

### 6.3. Labeling by Original Passage, Independent of Current Chunks

Chunk boundaries change with chunk size, overlap, splitters, and pipeline versions. Therefore, gold labels should point to logical passages in the original document. After each indexing run, build a mapping from gold passages to the new chunk IDs.

For example, a gold passage may be split into two chunks. If both chunks are needed to understand the complete evidence, the label must reflect that. If one chunk contains only the beginning without the conditions in the latter part, it should not be marked as sufficient evidence.

Conversely, multiple gold passages may be merged into one chunk after changing chunk size. In that case, the new chunk may support multiple facets. The evaluator needs to recognize many-to-many mappings rather than assuming one passage always corresponds to one chunk.

## 7. Representing Alternative and Mandatory Evidence Sets

Not every question has an answer located in a single passage.

### 7.1. Alternative Passages (OR)

If two independent documents state the same rule and both are currently in effect, either one may be sufficient to support the answer. In that case, the passages belong to the same group with `match_mode: any`.

For example:

- The policy published on the internal portal.
- The official copy in the document management system.

If the content and validity are equivalent, either one can be accepted. However, if one source is just an unverified mirror, it should not be assumed to be an alternative by default.

### 7.2. Passages That Must Be Combined (AND)

A question may require multiple passages simultaneously. For example:

“Which role approves access changes and where must approval evidence be stored?”

The question has two facets:

1. The role responsible for approval.
2. Where approval evidence is stored.

If the two pieces of information reside in different sections, retrieval must find both. Mark two mandatory evidence groups or one group with `match_mode: all`, depending on the schema.

### 7.3. Multiple Valid Combinations

A question can be supported by two different combinations:

- Group A: a summary passage containing both pieces of information.
- Group B: one passage about the role and one passage about where evidence is stored.

This can be expressed as an OR across AND groups:

```text
(answer supported by passage P1)
OR
(answer supported by passage P2 AND passage P3)
```

Do not force the system to return all alternative passages if a single group already suffices. At the same time, do not allow a weakly related passage to substitute for a complete set of evidence.

## 8. Labeling Expected Sources and Authority

Expected sources help evaluate whether the retriever finds the right type of document. Not all sources with similar content carry equal weight.

Source attributes to store include:

- Issuing body or owning unit.
- Document type: policy, standard, runbook, FAQ, product guide…
- Status: draft, published, archived, retired.
- Version and effective period.
- Issue date, update date, and expiration date.
- Tenant, product, environment, or region scope.
- Authority level under business policy.
- Provenance and verification status.

Example labels:

| Source | Role | How to Evaluate |
|---|---|---|
| Approved, currently effective policy | Authoritative | Primary expected source |
| Referenced internal standard | Normative reference | Accepted when the question asks for the standard |
| Operations runbook | Operational guidance | Accepted for operational procedure questions |
| Internal FAQ | Supporting | Can assist but must be cross-checked if conflicting |
| External blog | Informational | Does not replace internal policy |
| Draft or superseded version | Superseded | Must not be used as a current source |

Authority level depends on the question. If a user asks about “the ongoing operational procedure”, a runbook may be the primary source. If they ask “what does the approved policy state”, the policy is the authoritative source. Do not apply a fixed source hierarchy across all query types.

### 8.1. Expected Source Does Not Mean Only Accepted Source

You should distinguish:

- **Required source:** mandatory source because the policy or content exists only there.
- **Preferred source:** preferred source, though valid alternatives exist.
- **Accepted source:** source that may be used to support the answer.
- **Disallowed source:** source that must not be used for that question, such as an expired document or wrong tenant.

Storing these categories separately helps evaluate source recall and source precision. A result with the right passage from the wrong document version must still be flagged as a scope or validity error.

## 9. Marking Whether Questions Are Answerable

The evaluation set needs to include questions that cannot be answered from the corpus. If you only select answerable questions, the benchmark will not measure the system's ability to recognize missing evidence.

You can use these labels:

| Label | Meaning |
|---|---|
| answerable | The corpus snapshot contains sufficient valid evidence |
| partially_answerable | Some facets can be answered while others are missing |
| unanswerable_in_corpus | No sufficient evidence exists in the corpus |
| ambiguous | The question lacks information to determine scope or subject |
| restricted | A document may exist, but the request lacks access permission |
| conflicting_evidence | Valid sources provide unresolved conflicting information |

You must distinguish `unanswerable_in_corpus` from `restricted`. In the `restricted` case, unauthorized results must not be used to prove that a document exists or to leak its content. Security benchmarks should store permission labels in a controlled test environment and avoid putting sensitive data into shared sets.

You also need to distinguish ambiguous questions from unanswerable ones. “Does it support that?” may be answerable once the right subject is identified, but it lacks context and therefore needs clarification before retrieval.

## 10. Creating Unanswerable Questions and Hard Negatives

Negative samples help measure the ability to avoid retrieving documents that are only lexically similar.

### 10.1. Unanswerable Questions

They can be created by:

- Asking about a product or process not present in the corpus snapshot.
- Asking about an attribute not mentioned in existing documents.
- Asking about a point in time after the corpus snapshot cutoff.
- Asking about an unreleased version.
- Asking about a plausible-sounding detail that does not appear in any source.

Sample creators must inspect the actual corpus before assigning `unanswerable`. You cannot conclude “no evidence” just because the annotator failed to find it in a single search.

### 10.2. Hard Negatives

A hard negative is a document or passage that looks relevant but is not valid evidence for the question. Examples:

- Policy v3 on the same topic that was superseded by v4.
- Staging documentation whose content closely resembles production.
- Tenant B documentation sharing the same title as Tenant A documentation.
- An FAQ summarizing a rule while omitting exceptions.
- A blog discussing general log retention periods rather than the organization's policy.
- A passage containing the exact keywords but describing a different process.

Clearly label the reason for rejection: wrong version, wrong tenant, wrong environment, stale, topical-only, or contradicting. Hard negatives are useful for testing filters, metadata, and source prioritization.

Do not create hard negatives simply by swapping a single word in a passage without business meaning. Negatives must simulate errors that can happen in a real corpus.

## 11. Examples of Evaluation Sample Types

### 11.1. Single-Facet Question

```json
{
  "question_id": "rag-ret-0002",
  "question": "How many days at most are production logs retained?",
  "answerability": "answerable",
  "facets": [
    {
      "facet_id": "max-retention",
      "required": true
    }
  ],
  "gold_evidence_groups": [
    {
      "group_id": "retention",
      "match_mode": "any",
      "passages": [
        "retention-policy-v4-section-3-2"
      ]
    }
  ],
  "expected_sources": [
    "retention-policy-v4"
  ]
}
```

### 11.2. Multi-Facet Question

```json
{
  "question_id": "rag-ret-0003",
  "question": "Who approves access permission changes and where is the evidence stored?",
  "answerability": "answerable",
  "facets": [
    {
      "facet_id": "approver-role",
      "required": true
    },
    {
      "facet_id": "evidence-location",
      "required": true
    }
  ],
  "gold_evidence_groups": [
    {
      "group_id": "approval-role",
      "match_mode": "any",
      "facets": ["approver-role"],
      "passages": ["access-control-v2-section-4"]
    },
    {
      "group_id": "audit-storage",
      "match_mode": "any",
      "facets": ["evidence-location"],
      "passages": ["audit-standard-v3-section-6"]
    }
  ]
}
```

### 11.3. Unanswerable Question in the Corpus

```json
{
  "question_id": "rag-ret-0004",
  "question": "When does version 5 of the log retention policy take effect?",
  "answerability": "unanswerable_in_corpus",
  "facets": [
    {
      "facet_id": "v5-effective-date",
      "required": true
    }
  ],
  "gold_evidence_groups": [],
  "expected_sources": [],
  "expected_behavior": "abstain_or_request_authoritative_source",
  "annotation_notes": "The corpus snapshot does not contain version 5."
}
```

The IDs and content above are illustrative examples only. When building a real dataset, each sample must reference the actual documents and snapshot verified by the annotators.

## 12. Evidence Labeling Workflow

Labeling requires consistent guidelines so that two evaluators do not select different passages simply from interpreting the question differently.

A workflow can include:

1. **Analyze the question:** identify intent, entities, scope, conditions, time, and facets.
2. **Determine answerability:** check the corpus snapshot and corresponding access permissions.
3. **Find candidate sources:** look up documents by table of contents, metadata, keywords, and semantic search.
4. **Read full context:** inspect preceding/following paragraphs, headings, tables, footnotes, and version status.
5. **Select gold passages:** mark the smallest segment still sufficient to support the facet.
6. **Assign expected sources:** determine authority, version, validity, and scope.
7. **Record AND/OR relationships:** specify which passages are alternatives and which must be combined.
8. **Record hard negatives:** save near-match passages that are unacceptable along with the reasons.
9. **Write reference answer or criteria:** include only content supported by the evidence.
10. **Independent review:** a second person checks the labels and adjudicates differences.

### 12.1. Minimal Sufficient Passage Principle

A passage that is too short can lose context; a passage that is too long reduces label precision. Select the smallest segment that still preserves:

- The subject being discussed.
- The answering statement.
- Relevant conditions and exceptions.
- Units or timestamps.
- Relationships to tables, headings, or definitions.

If two segments in different locations are needed, label two separate passages and declare an AND relationship. Do not pull an entire chapter into a gold passage just because you are unsure which exact section supports the answer.

### 12.2. Adjudicating Disagreements

When two annotators disagree, classify the cause:

- Different interpretations of the question.
- Different assessments of source authority.
- Different views on what constitutes sufficient evidence.
- Disagreement over version or effective date.
- One treats a passage as an alternative while the other treats it as a mandatory addition.
- Missing corpus content or conflicting sources.

The adjudicator must record the decision and rationale. Do not simply pick a majority label while ignoring conflicts over permissions, versions, or business correctness.

## 13. Dataset Quality Control

An evaluation set can still contain labeling errors even when created by experts. Automated checks and manual reviews are required.

### 13.1. Structural Checks

- No duplicate `question_id`.
- Every `source_id`, `document_id`, and `passage_id` is resolvable.
- Passages have valid content or source location.
- Every required facet has at least one supporting evidence group if the question is answerable.
- Evidence groups have a valid `match_mode`.
- Unanswerable questions have no mandatory gold evidence.
- Versions and corpus snapshot are clearly recorded.
- Languages and query types have valid values.

### 13.2. Semantic Checks

- Does the passage genuinely support the question?
- Are any important conditions or exceptions missing?
- Is the source in the right scope and still in effect?
- Is any hard negative actually valid evidence?
- Does the reference answer contain information outside the passage?
- Are alternative sources genuinely equivalent?
- Does the question accidentally leak the answer in its wording?

### 13.3. Evaluating Inter-Annotator Agreement

You can independently label a subset or the entire dataset. Track:

- Agreement rate on answerability.
- Match rate on source ID.
- Overlap between selected passages.
- Agreement on facet coverage.
- Cohen's kappa or Krippendorff's alpha when label types and data design are suitable.

Do not look only at an overall agreement coefficient. Inspect rare or high-risk question groups separately. A high agreement rate can still mask both annotators using the same outdated source.

## 14. Versioning the Corpus and Dataset

Gold evidence is only meaningful when tied to a specific corpus snapshot. If documents are updated, sources are superseded, or chunking changes, the benchmark needs to know what changed.

Each dataset release should record:

- Dataset version.
- Corpus snapshot ID or freeze timestamp.
- List of documents and versions.
- Ingestion pipeline version.
- Chunking strategy and metadata schema version.
- Embedding/index generation if retrieval needs to be reproduced.
- Annotation guideline version.
- Creators and reviewers.
- Changelog and rationale.

When a new document is published, do not silently replace old gold passages. You can create a new dataset version or update samples with a changelog while preserving the ability to rerun the benchmark on the old snapshot.

If a document is deleted or expires, you must decide whether affected samples become superseded, migrate to a new version, or change answerability. Do not leave old samples requiring an invalid source without clearly stating whether the evaluation target is historical or current.

## 15. Splitting the Dataset to Avoid Leakage

Do not randomly split train/dev/test by individual question if multiple questions reference the same document or the same passage. Otherwise, an almost identical passage could appear in both development and test sets, making the benchmark overly optimistic.

You can split by:

- **Source/document split:** groups of documents or sources do not appear across sets simultaneously when the goal is measuring generalization.
- **Topic split:** different business topics between dev and test.
- **Time split:** documents or questions split by time to measure handling of updates.
- **Query-family split:** variations of the same intent are not scattered across train and test.

Some production benchmarks need to test on the same corpus where test questions have not been used for prompt tuning. Even then, prevent leakage of test questions, reference answers, and gold evidence into prompts or model selection.

Keep the test set isolated. If you continuously tune query rewriting, top-k, or the reranker based on test scores, the test set gradually becomes a validation set.

## 16. Using the Dataset in Spring AI Retrieval Evaluation

Spring AI provides `VectorStore` and `Document` abstractions for storing and retrieving content. The evaluator can run on the same vector store or adapter used by the production application, then map returned documents to gold passage labels.

Example application-defined test data types:

```java
public record GoldPassage(
        String sourceId,
        String documentId,
        String documentVersion,
        String passageId,
        Set<String> supportedFacets,
        int relevance) {
}

public record RetrievalEvaluationCase(
        String questionId,
        String question,
        String answerability,
        List<GoldPassage> goldPassages,
        Set<String> expectedSourceIds) {
}

public record RetrievedItem(
        String chunkId,
        String sourceId,
        String documentId,
        String documentVersion,
        String passageId,
        double score,
        int rank) {
}
```

These records belong to the application's schema, not built-in Spring AI classes. During indexing, store source, document, version, and passage mapping metadata on each `Document` so retrieval results can be matched.

Example retrieval call:

```java
SearchRequest request = SearchRequest.builder()
        .query(testCase.question())
        .topK(10)
        .build();

List<Document> results =
        vectorStore.similaritySearch(request);
```

The `SearchRequest` API and retrieval methods should be verified against your Spring AI version and vector store adapter. In a real benchmark, apply the same filters, tenant scope, thresholds, and reranker configuration as the branch under evaluation.

### 16.1. Mapping Chunks Back to Gold Passages

A chunk may intersect with one or more passages. You need a mapping generated during the ingestion pipeline:

```text
chunk_id -> [
  passage_id_1,
  passage_id_2
]
```

If only character offsets are available, you can compute overlap between the chunk span and the original passage. However, unify offset units, Unicode normalization, and whitespace handling. Never compare byte offsets against character offsets.

If a chunk contains only part of a gold passage, decide whether it is sufficient to support the facet. You can assign relevance levels based on coverage or evaluate via passage overlap, but do not automatically treat any tiny overlap as a hit.

### 16.2. Evaluating by Facet and Source

After retrieval, compute separate outcomes:

- Gold passage hit: was a gold passage or sufficient supporting chunk found?
- Facet coverage: are the required facets supported?
- Source hit: was an expected source found?
- Version/scope correctness: are the results in the right version and scope?
- Hard-negative intrusion: does top-k contain near-match documents that were disallowed?

For multi-facet questions, you can output a detailed table showing which aspects the system found and which were missed. An aggregate score should not hide a critical missing facet.

## 17. Metrics Based on Gold Evidence

Once gold labels exist, common retrieval metrics can be calculated.

### 17.1. Recall@k

The proportion of gold evidence found in top-k. The denominator must be defined according to how gold evidence is represented:

- If all passages in an AND group are mandatory, measure the proportion of mandatory passages found.
- If there are multiple alternative OR groups, measure achievement of an alternative group under a defined rule.
- If a single chunk covers multiple passages, the mapping must avoid double counting.

### 17.2. Precision@k

The proportion of top-k results labeled as relevant. Specify whether the denominator is `k` or the actual number of returned results if a threshold yields fewer than `k` items.

### 17.3. MRR and nDCG

MRR evaluates the rank of the first correct piece of evidence. nDCG evaluates ranking with graded relevance levels. Using labels 0–3 helps nDCG reflect the difference between directly supporting passages and merely topically related ones.

### 17.4. Facet Coverage

For multi-part questions, measure the proportion of required facets with supporting evidence in top-k:

```text
Facet Coverage@k =
    number of required facets supported in top-k
    / total number of required facets
```

A question with 3 facets where retrieval finds evidence for 2 facets has a coverage of 2/3. If a facet requires combining two passages, count the facet as supported only when the required evidence set meets the condition.

### 17.5. Source Recall and Source Precision

Source recall measures the ability to find expected sources; source precision measures the proportion of retrieved sources belonging to the accepted set. Distinguish primary, alternative, supporting, and disallowed sources.

Do not count two copies of the same document as two independent sources. Source diversity does not substitute for source authority.

### 17.6. Answerability and Abstention

For unanswerable questions, measure the rate at which the system recognizes missing evidence and properly abstains from concluding. For answerable questions, measure false abstention when the system refuses to answer even though the corpus contains sufficient gold passages.

These metrics evaluate end-to-end product behavior, complementing retrieval metrics. A retriever may properly return an empty list when no documents match, yet the generator might still guess; therefore, both layers must be evaluated.

## 18. End-to-End Example of Building a Sample

Suppose the team needs to evaluate the question:

“Who does the production access approval process require to confirm, and where must the evidence be stored?”

Steps:

1. Identify the intent as a process lookup requiring two pieces of information.
2. Split into facets `approver` and `evidence_location`.
3. Locate the currently effective process document in the corpus snapshot.
4. Read the approval section and the evidence storage section in full.
5. Assign a gold passage to each facet.
6. Record the source, version, effective status, and production scope.
7. Find near-match passages in staging docs or old policies to serve as hard negatives.
8. Write a reference answer using only the two gold passages.
9. Have a second person verify the passages and source authority.
10. Save the sample along with the corpus snapshot and annotation guideline version.

When the benchmark runs, if the retriever finds the approval role passage but misses where evidence is stored, the system may achieve partial Recall while failing full facet coverage. This result tells the team they need to improve query decomposition, top-k, or the retrieval strategy.

## 19. Common Pitfalls When Creating a Gold Dataset

| Mistake | Consequence | Remedy |
|---|---|---|
| Storing only questions, not passages | Cannot reliably measure retrieval hits | Attach passage IDs and source locations |
| Using only a current chunk as gold | Labels break when chunking changes | Label original passages and map to chunks |
| Marking every on-topic passage as relevant | Recall/Precision lose meaning | Distinguish direct support from topical relevance |
| Not storing version/effective date | Outdated documents are counted as right | Attach version and effective period |
| Including only answerable questions | Cannot measure abstention | Add unanswerable and insufficient cases |
| Not splitting facets for multi-part questions | A part is missed yet aggregate score stays high | Assign separate facets and evidence |
| Accepting only one source despite valid alternatives | Overly rigid benchmark | Model OR groups and accepted sources |
| Not recording hard negatives | Fails to catch wrong versions/scopes | Label rejection reasons |
| Randomly splitting train/test by question | Leakage across documents or query families | Split by source/topic/time when appropriate |
| Skipping independent review | Subjective and inconsistent labels | Double annotation and adjudication |
| Updating the corpus while keeping old labels | Benchmark is no longer reproducible | Version datasets and corpus snapshots |

## 20. Dataset Operations and Maintenance Workflow

The evaluation set must be maintained alongside the corpus and pipeline lifecycle.

When new documents arrive:

- Determine whether the document changes expected sources or reference answers.
- Create representative questions for new content if within product scope.
- Update passage mappings after indexing.
- Add hard negatives from old versions if freshness needs testing.

When documents change:

- Compare content and effective dates.
- Mark old passages as superseded if no longer valid.
- Create new passage IDs or new versions.
- Update reference answers and annotation notes.
- Retain old snapshots to run historical benchmarks.

When the pipeline changes:

- Verify passage-to-chunk mappings.
- Rerun the benchmark with the same queries and corpus snapshot if possible.
- Record the embedding model, chunking, metadata schema, and retriever configuration.
- Never alter gold labels solely to make a new system score higher.

## 21. Securing Evaluation Data

Benchmarks may contain questions drawn from real logs, internal documents, and access-permission metadata. Data protection principles must be applied:

- Anonymize questions and remove unnecessary personal identifiers.
- Never include secrets, tokens, credentials, or sensitive data in shared datasets.
- Restrict read access to gold evidence to match the sensitivity level of the source documents.
- Separate public/synthetic benchmarks from controlled internal benchmarks.
- Never use out-of-permission passages to test an unauthorized user.
- Record data provenance and basis of use if the benchmark is sourced from logs.
- Maintain retention and deletion policies when source data is no longer permitted to be stored.

In tenant isolation benchmarks, you can create synthetic data representing multiple tenants to test filters without copying real content from another tenant into the evaluation set.

## 22. Retrieval Evaluation Question Set Release Checklist

- [ ] Every question has a stable ID, language, and query type.
- [ ] Questions reflect how users actually frame problems.
- [ ] Every required facet has a gold passage or evidence group.
- [ ] Passages include source ID, document ID, version, and original location.
- [ ] AND/OR relationships between passages are clearly described.
- [ ] Expected sources distinguish required, preferred, accepted, and disallowed.
- [ ] Answerability distinguishes answerable, partial, unanswerable, ambiguous, restricted, and conflicting.
- [ ] Hard negatives cover version, tenant, environment, and topically related content.
- [ ] Reference answers contain no information outside the evidence.
- [ ] Annotation guidelines and independent reviews are in place.
- [ ] The dataset is tied to a corpus snapshot and pipeline version.
- [ ] Dev/test splits prevent leakage by document, topic, or query family.
- [ ] Structural and semantic checks are performed.
- [ ] Sensitive data is anonymized and access-controlled.
- [ ] Gold passages can be mapped to chunks in the current index.

A question set with gold evidence and expected sources enables evaluating retrieval based on what truly needs to be found, rather than relying on similarity scores or an impression that results “seem relevant”. When labels clearly capture passages, sources, versions, facets, AND/OR relationships, and answerability, the development team can measure Recall, ranking, source correctness, and the ability to recognize missing evidence. Managing datasets by snapshot and passage-to-chunk mappings also enables fair, reproducible comparisons across Spring AI pipeline versions.
