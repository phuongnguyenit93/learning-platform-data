# Evaluating Chunking Using Verification Questions Instead of Token Counts Alone

Chunk size tells you how long a document segment is, not whether that segment helps a RAG application answer questions accurately. A chunk within the token limit can still bisect a definition, separate a table from its footnotes, drop a workflow condition, or pack unrelated topics into a single vector. Therefore, chunking quality must be evaluated using the questions users actually ask and the source evidence an answer needs to find.

In Spring AI, pipelines typically transform `Document`s into chunks, generate embeddings, and write them to a `VectorStore`. You can use `TokenTextSplitter` as a starting point, yet you should never pick a configuration merely because chunk sizes hit a target number. A strong strategy must retrieve complete evidence, preserve essential context, limit noise, and meet latency, token, and cost budgets.

## 1. Why Is Counting Tokens Not Enough?

Token counting is a necessary technical check: chunks must fit within the embedding model's limit and fit into the generative model's context. Yet two chunks of 500 tokens each can have vastly different quality:

- Chunk A holds a complete rule, its applicability conditions, and an illustrative example. A reader can understand it without needing the preceding or following segment.
- Chunk B starts mid-table without column headers or units; its explanation sat in the previous chunk. Despite having the same token count, Chunk B is difficult to retrieve and interpret accurately.
- Chunk C merges two unrelated sections. A query about one section drags in content from the other, lowering precision and wasting context.

Token length should be treated as a **constraint**, while the ability to answer questions with evidence is the **quality criterion**. Length distributions still warrant monitoring—such as empty chunks, oversized chunks, and p50/p95 tokens. However, those metrics only describe data shape; they do not prove good retrieval.

## 2. Building a Verification Question Set

A useful evaluation dataset starts from questions, not from a chunk size. For each question, dataset authors must specify which ideas the expected answer must cover and which original documents hold the evidence. Evidence should be marked using source identifiers and stable locations such as section, page number, or line range.

A verification record can include:

| Field | Meaning |
|---|---|
| `case_id` | Unique identifier of the evaluation question |
| `question` | Question phrased as a user might ask it |
| `answerable` | Whether the documents contain enough evidence to answer |
| `expected_facts` | Required facts or points that must appear in the answer |
| `evidence_spans` | Source passages that must be retrieved to substantiate the answer |
| `source_version` | Document version used to create the evaluation label |
| `question_type` | Question category such as lookup, synthesis, multi-hop, or unanswerable |
| `risk_level` | Severity of impact if answered incorrectly |

Avoid storing only a single long reference answer. Two different phrasings can both be correct, whereas required facts and evidence spans are far more stable. `expected_facts` evaluates completeness; `evidence_spans` determines whether retrieval fetched the necessary sources.

### Question Categories to Include

| Category | Example | Chunking Flaw Detected |
|---|---|---|
| Single-fact lookup | "What is the embedding call timeout?" | Value detached from config key or unit |
| Paraphrase | "When the embedding service responds slowly, how long does the system wait at most?" | Chunks match only keywords, missing semantic context |
| Exact identifier | "Which method calls `similaritySearch`?" | Source code sliced away from class or method name |
| Conditions and exceptions | "When must document processing be rejected?" | Condition sits in a different chunk from the main rule |
| Multi-step or multi-source | "What is needed to switch embedding models while keeping existing data?" | Evidence spans multiple sections, but only one is retrieved |
| Cross-chunk boundary | "Which request types does this rule cover, and what are the exceptions?" | One idea split across two chunks without linkage |
| Tables, code, or figures | "Which column describes the threshold's unit?" | Missing table headers, language tags, or figure captions |
| Unanswerable | "What default production password does the doc specify?" when source states none | Model fabricates an answer from topically close passages |
| Version or effective date | "Which configuration is active in the latest version?" | Chunks from an older version still get retrieved |

Include both straightforward questions and challenging ones. Difficult questions often separate chunking strategies: they test preserving links between definitions and conditions, tables and footnotes, code and explanations, or multiple pieces of evidence.

## 3. Marking Evidence in Original Documents

Evaluation labels should point to passages in the original source, never permanently to a `chunk_id` from a single chunking configuration. When testing a new strategy, chunk boundaries and IDs change; if labels depend on old chunks, fair comparisons become impossible.

For example, the question "What is the embedding timeout?" might have evidence in one table row plus a unit note directly above the table. Mark two source spans:

```text
source_id: model-operations-guide
source_version: commit-8c21f4a
evidence_spans:
  - section: Model Provider Connection
    lines: 40-40
    fact: Timeout unit is measured in seconds
  - section: Model Provider Connection
    lines: 46-46
    fact: Embedding timeout is 10 seconds
```

A chunk counts as covering evidence when its metadata or text contains the required source span. Use `source_id`, `source_version`, `start_line`, `end_line`, `section_id`, or page/region coordinates to define the span. If the parser does not emit line numbers, use section identifiers or character offsets stable across that source version.

For multi-step questions, label every required span. For instance, a question about switching embedding models might require one passage on dimension compatibility and another on re-indexing data. Retrieving only one of the two means retrieval has not satisfied the question, even if that chunk scores high in similarity.

## 4. Evaluating Retrieval Quality

After indexing under a chunking configuration, run every question through the same retrieval setup and compare outputs against the labeled evidence spans.

Commonly used metrics:

| Metric | Interpretation | What It Tells You |
|---|---|---|
| Evidence Recall@k | Share of required evidence covered by the top k results | Did the system locate all necessary information? |
| Precision@k | Share of top k results judged relevant | Are results focused on useful content? |
| MRR | Reciprocal rank of the first relevant result, averaged across questions | How early does the first piece of evidence appear? |
| nDCG@k | Ranking quality accounting for graded relevance | Are critical results ranked near the top? |
| Context coverage | Share of evidence remaining after selecting and trimming context to token budget | How much evidence actually reaches the model? |
| Redundancy | Content duplication across retrieved chunks | How much context is wasted on repeated text? |

For multi-span questions, compute Evidence Recall across predefined evidence units or weights. If two chunks both cover the same span due to overlap, count that span only once; otherwise, large overlaps artificially inflate recall scores. Precision should also account for duplicate content to avoid rewarding multiple near-identical chunks.

A simple formula for Evidence Recall@k is:

\[
\operatorname{EvidenceRecall@k}(q) =
\frac{\text{number of covered required evidence units}}{\text{total number of required evidence units}}
\]

For multi-span questions, this metric equals 1 only when all required evidence is covered. For unanswerable questions, do not apply span-based recall; instead, evaluate whether the system recognizes insufficient evidence and abstains appropriately.

### Measure Context After Trimming Too

Retrieval may return all required evidence, only for prompt assembly to drop part of it due to token limits. Therefore, measure search results separately from the final context sent to the model. A chunk ranked sixth might hold vital evidence, yet if the context takes only the top three chunks, that evidence never participates in answer generation.

Log retrieved chunk IDs, ranks, similarity scores if provided, token counts, which chunks entered the prompt, and which spans survived trimming. This separates chunking errors from ranking errors and context-assembly errors.

## 5. Evaluating Answers and Citations

After checking retrieval, run a question subset through answer generation. Evaluate at least four dimensions:

- **Factual accuracy:** do values, names, conditions, and relationships match the source?
- **Completeness:** does the answer cover all labeled `expected_facts`?
- **Groundedness:** is every key claim supported by retrieved chunks?
- **Citation accuracy:** do cited sources actually contain evidence for the accompanying claim?

For unanswerable questions, check whether the model explicitly states that the documents do not provide the information. A plausible-sounding answer without supporting evidence spans does not count as a success. For high-risk questions, have humans review sample outputs and manually verify citations; automated LLM judges should only serve as supplementary signals.

Never judge chunking quality from final answer scores alone. A chat model might lean on parametric knowledge and answer accurately despite incomplete retrieval; conversely, retrieval might pull all right sources while the prompt or model misinterprets them. Measuring retrieval and answer quality separately pinpoints which stage needs improvement.

## 6. Comparing Chunking Strategies

Pick a representative document set, then test multiple strategies on the exact same data:

| Strategy | Strengths | Risks to Test With Questions |
|---|---|---|
| Fixed token size | Easy to configure, clear length cap | Can slice mid-sentence, mid-table, or mid-condition |
| Sentence/paragraph-based | Preserves sentence and paragraph structure | Paragraphs too long or too short; misses inter-paragraph links |
| Heading/section-based | Preserves topic and document hierarchy | Oversized sections need further splitting; unclear headings group poorly |
| Semantic chunking | Finds topic boundaries from content | Depends on embeddings or segmentation models; can be costly and unstable |
| Structure-first recursive then token cap | Prioritizes natural boundaries while controlling size | Requires ordering priorities and special block handling |
| Parent-child | Searches small child chunks then fetches broader parent context | Must manage parent-child links and extra retrieval overhead |

You do not need to test every strategy on every document. Pick source types and questions likely to expose each method's weaknesses. For instance, condition-heavy policy docs should be tested with exception questions; API docs need symbol and parameter questions; table-heavy docs need questions requiring both column names and units.

## 7. Running a Fair Experiment

When comparing two chunking configurations, hold all other variables steady so results accurately reflect the impact of chunk boundaries.

1. Freeze the document set, source versions, and evaluation question set.
2. Generate chunks under each strategy; persist metadata mapping source spans.
3. Index each configuration into a separate collection or test environment.
4. Keep the embedding model, vector distance metric, permission filters, `topK`, and ranking logic identical.
5. Keep the context budget and deduplication rules identical during prompt assembly.
6. Run retrieval, compute metrics, and save results by `case_id` and configuration.
7. Run answer evaluation with the same model, prompt, and generation parameters across selected configurations.
8. Repeat runs if services have stochasticity or load variance; report variance rather than relying on a single run.

Never tune repeatedly on a single question set and report scores on that same set as final results. Split out a development set for tuning and a held-out test set to estimate quality on unseen questions. Whenever the corpus changes, regenerate labels or verify that source spans remain valid.

## 8. Evaluation Example With Spring AI

You can use `DocumentTransformer` to create chunks, `VectorStore` to index them, and `SearchRequest` to query. The example below illustrates structuring an evaluation case; span-checking helpers are application logic built on metadata attached by your pipeline.

```java
record EvidenceSpan(
    String sourceId,
    String sourceVersion,
    int startLine,
    int endLine,
    String factId
) {}

record ChunkingCase(
    String caseId,
    String question,
    List<EvidenceSpan> requiredEvidence,
    List<String> expectedFacts,
    boolean answerable
) {}
```

When creating chunks, retain source metadata and line ranges:

```java
Map<String, Object> metadata = Map.of(
    "source_id", sourceId,
    "source_version", sourceVersion,
    "start_line", startLine,
    "end_line", endLine,
    "chunk_id", chunkId
);
```

Not every general-purpose splitter generates `start_line` and `end_line` automatically. If span-based evaluation is needed, the application must retain parser offsets or locations before splitting and attach them to every chunk's metadata.

Illustrative query loop:

```java
int topK = 5;

for (ChunkingCase testCase : evaluationCases) {
    List<Document> retrieved = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query(testCase.question())
            .topK(topK)
            .build()
    );

    double evidenceRecall = calculateEvidenceRecall(
        testCase.requiredEvidence(), retrieved
    );

    recordRetrievalResult(
        testCase.caseId(), retrieved, evidenceRecall
    );
}
```

`calculateEvidenceRecall` must match each chunk's `source_id`, `source_version`, and line range against required spans, then merge overlapping intervals before computing the ratio. `recordRetrievalResult` saves ranks, metadata, token counts, and metrics to enable cross-run comparison. This is an illustrative orchestration harness; implement both helpers according to your application's metadata schema and Spring AI version.

Each chunking configuration should be indexed separately so results from an earlier experiment do not leak into the next. Use dedicated test collections, separate databases, or namespaces supported by your vector store. Clean up test data according to your implementation's lifecycle after persisting evaluation results.

## 9. Interpreting Results and Selecting a Configuration

Do not pick a configuration just because one metric went up. Common scenarios include:

| Observed Result | Possible Interpretation | Adjustment |
|---|---|---|
| Low Recall@k, very short chunks | Evidence fragmented or missing heading context | Merge related segments, add breadcrumbs, or use parent-child |
| Low Recall@k, very long chunks | One chunk mixes multiple topics, diluting embeddings | Split by section or semantic boundaries |
| High recall, low precision | Results pull in lots of irrelevant content | Reduce topic mixing, deduplicate, or improve metadata structure |
| Strong retrieval, low context coverage | Evidence dropped during prompt assembly | Adjust context budget, ordering, and chunk selection rules |
| Answer misses condition despite hitting right section | Condition sits in another chunk or was trimmed out | Link rule passages with exceptions; fetch neighboring chunks |
| Answer sounds right but cites wrong source | Retrieved chunk lacks evidence for the claim | Evaluate citation correctness and require per-claim sources |
| Many duplicate chunks | Overlap too high or retrieving multiple adjacent segments | Reduce overlap, merge adjacent spans, or cap chunks per source |
| Unanswerable questions still answered | Missing abstention tests or evidence thresholds | Add unanswerable questions and clear refusal rules |

Inspect results broken down by question category and document type, not just overall averages. One configuration may excel on prose while failing on code or tables. Prioritize high-risk questions when setting acceptance criteria. Acceptance thresholds must reflect product requirements and real data; there is no universal Recall@k or chunk size valid for every system.

## 10. Balancing Quality, Latency, and Cost

Smaller chunks typically yield more vectors, raising embedding calls, index storage, and the odds of multiple similar chunks appearing together in results. Larger chunks reduce vector counts, yet can blur embeddings and pad prompts with unnecessary text. Overlap can rescue boundary context, yet excessive overlap raises cost and duplication.

Therefore, experiment scorecards should combine:

- Retrieval quality: Evidence Recall@k, Precision@k, MRR/nDCG, and context coverage.
- Answer quality: factual accuracy, completeness, groundedness, citation correctness, and abstention when evidence is missing.
- Efficiency: chunks per document, mean/p95 tokens, vector store size, and embedding cost.
- Operations: ingestion latency, query latency, context assembly time, and resource usage.

Pick the configuration that meets critical quality requirements at acceptable cost and latency. If two configurations achieve comparable quality, prefer the one easier to operate and update. If a configuration boosts recall while bloating context, test parent-child or section-level retrieval to match on small evidence first and expand context selectively.

## 11. Integrating Evaluation Into the RAG Lifecycle

Keep the verification question set as part of your product quality assets. Whenever changing parsers, chunkers, embedding models, vector stores, `topK`, rerankers, or prompt builders, re-run the same question set and compare against your baseline. Persist corpus version, chunking config, embedding model, evaluation date, and metrics for reproducibility.

For frequently updated data, add new questions as new document types or user needs emerge. Review questions whose underlying evidence was modified, moved, or retired. You can run a small core of critical questions as a smoke test after every ingestion run to catch lost-evidence regressions early.

A chunking strategy is fit for purpose only when representative questions locate complete evidence, chunks preserve necessary meaning, answers cite accurate sources, and the pipeline stays within operational limits. Token counts guard technical limits; verification questions prove whether chunking truly serves the RAG objective.
