# Classifying Errors by Data, Retrieval, Context, or Generation Stage

When a Retrieval-Augmented Generation (RAG) application gives a wrong answer, the root cause can arise at several stages: source documents, ingestion and indexing, retrieval, context assembly, or answer generation. Successive stages depend on one another, so a wrong answer alone is not enough to conclude the chat model is at fault.

In Spring AI, pipelines typically coordinate `Document`, `EmbeddingModel`, `VectorStore`, `ChatClient`, and `ChatModel`. To troubleshoot systematically, identify at which stage expected evidence disappeared. For example, if the right document was never ingested, prompt tuning cannot recover that information. If retrieval already returned the right document yet context assembly dropped the needed passage, switching vector databases will not help.

This lesson presents a four-way classification: **data errors**, **retrieval errors**, **context errors**, and **generation errors**. In real systems, a single incident can span multiple categories; record both the root cause and contributing factors.

## Viewing the Pipeline as Evidence Checkpoints

A typical RAG pipeline can be viewed as a chain of transformations:

1. Source documents are collected, read, normalized, and split into chunks.
2. Chunks and metadata are embedded and saved into `VectorStore`.
3. The question is normalized or rewritten, embedded, and used for search.
4. Retrieval results are filtered, ranked, and assembled into context.
5. `ChatClient` sends the contextual prompt to `ChatModel`.
6. The application checks the output, maps citations, and replies to the user.

At each checkpoint, record enough information to answer three questions: what was the input, what was the output, and did the output meet expected conditions. You do not need to store sensitive content verbatim; log document IDs, versions, chunk counts, token counts, hashes, and log-safe metadata.

```mermaid
flowchart TD
    A["Source documents"] --> B["Ingest, parse, chunk"]
    B --> C["Embed and index"]
    C --> D["Retrieve"]
    Q["Question"] --> D
    D --> E["Filter, rank, assemble context"]
    E --> F["ChatClient / ChatModel"]
    F --> G["Verify answer and citations"]
    B -. "Data check" .-> B1["Accurate, complete, fresh, authorized"]
    D -. "Retrieval check" .-> D1["Was evidence found"]
    E -. "Context check" .-> E1["Did evidence enter the prompt"]
    F -. "Generation check" .-> F1["Did the model use evidence accurately"]
```

A crucial distinction is that **retrieval results** and **the final context sent to the model** are not the same thing. The system may retrieve the exact right document yet drop it during filtering, ranking, or token budgeting. Similarly, the context may contain the right answer while the model still misinterprets it.

## Category 1: Data Errors

Data errors happen before or while documents enter the knowledge store. Content that is inaccurate, incomplete, stale, or stripped of structure leaves downstream stages without reliable evidence to work with.

### Common Symptoms

- The system cannot answer information that exists in source documents.
- Answers rely on an outdated policy version even though a newer document has been published.
- Tables, headings, footnotes, page numbers, or paragraphs vanish after reading PDF/HTML.
- Chunks split mid-sentence, mix unrelated sections, or lose headings needed to clarify meaning.
- Search results contain duplicate content, the wrong language, or out-of-scope documents.
- Source metadata, version, tenant, or access permissions are missing or misassigned.

### Causes to Inspect

| Location | Cause | Evidence to inspect |
|---|---|---|
| Ingestion | Missing files, out-of-sync connectors, overly aggressive filter excluding valid documents | Expected source list vs. ingested source list |
| Parsing | OCR errors, flattened tables, wrong encoding, scrambled multi-column layouts | Extracted text compared against the source page |
| Normalization | Lost headings, figures, units, symbols, or paragraph boundaries | Text before and after normalization |
| Chunking | Chunks too large, too small, or severing context | Individual chunk text, token size, and overlap |
| Metadata | Missing ID, version, page, effective date, or permission attributes | Chunk metadata inside the index |
| Index sync | Document modified yet stale vectors were not deleted or updated | Source modification time, index update time, embedding version |

### How to Verify

Pick a question with a clear answer in the documents. Trace forward from the original document to the stored chunks:

1. Confirm the right document, version, and effective date.
2. Compare post-parse text against the original page or section.
3. Locate the chunk containing the evidence and inspect chunk boundaries.
4. Check source metadata, page, ID, and access permissions.
5. Confirm the chunk was indexed using the exact active embedding version.

If evidence was lost before reaching `VectorStore`, fix the document reader, normalization, or chunking and re-ingest the data. If source data changed, implement an update and old-index deletion strategy to avoid returning two conflicting versions at once.

Example: a PDF document states "This policy takes effect on October 1," but parsing drops the effective-date line. When a user asks when the policy applies, the vector store cannot retrieve a sentence that is absent from indexed content. This is a data error, even though the final answer is produced by the model.

## Category 2: Retrieval Errors

Retrieval errors occur when suitable data exists in the store, yet the query fails to find it or fails to rank it high enough. At this stage, `EmbeddingModel` represents the question and `VectorStore` searches according to its configuration and index.

### Common Symptoms

- The right document is already indexed yet does not appear in the top results.
- Search results discuss a similar topic without actually answering the question.
- Results are dominated by common keywords while missing product names, error codes, or domain terms.
- Rephrasing the same question dramatically alters search results.
- Metadata filters exclude valid documents or return data outside the user's scope.
- Retrieval works well for one group of documents yet degrades after changing the embedding model or index.

### Causes to Inspect

| Component | Cause | How to verify |
|---|---|---|
| Embedding | Query model differs from indexing model; inconsistent preprocessing across sides | Model version, dimensions, configuration, and encoding flow |
| Question | Ambiguous wording, abbreviations, multilingual input, or missing key entities | Compare original question against rewritten query |
| Vector index | Unsuitable distance metric, index type, or search parameters | Index configuration and results on benchmark queries |
| Search parameters | `topK` too low, similarity threshold too strict or too loose | Results across varying `topK` and threshold values |
| Metadata filter | Wrong filter condition, missing metadata, or mismatched data type | Effective filter expression and target document metadata |
| Ranking | Initial results include the right document but in poor order | Candidate list before and after reranking |

Do not treat similarity scores as probability of correctness. Score calculation, comparison direction, and scale depend on the vector store and metric in use. A meaningful threshold on one index may be unsuitable on another. Calibrate thresholds using your own system's evaluation data.

### How to Verify

First, bypass the generative model and inspect `VectorStore` results directly. Using a benchmark question set, note the expected document IDs and check whether they appear in top K. Then vary one factor at a time: query phrasing, `topK`, threshold, filter, or reranker. Change only one variable per run to isolate what alters results.

Spring AI query example:

```java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);

for (Document candidate : candidates) {
    // Log permitted IDs and metadata,
    // along with result order and score if provided by the implementation.
    logCandidate(candidate);
}
```

This snippet illustrates inspecting retrieval candidates. How IDs and scores are accessed can differ across Spring AI versions and `VectorStore` implementations; do not assume every vector store supplies the same score metadata.

If the right document is missing from candidates, investigate embeddings, query formulation, index, and filters. If it appears but ranks low, evaluate increasing `topK`, adding hybrid search, or reranking. If the right document ranks at the top yet is missing from the final context, move on to inspect context errors.

## Category 3: Context Errors

Context errors happen after retrieval returns candidates but before the model receives the prompt. The application may pick the wrong chunks, drop key evidence, assemble context without structure, or exceed token limits so vital parts get truncated.

### Common Symptoms

- Retrieval logs show the right document, yet the prompt sent to the model does not contain it.
- Context includes many duplicate passages, stale documents, or irrelevant text.
- The answer omits a condition present inside a retrieved chunk.
- The answer cites a source that does not match the passage actually inserted into the prompt.
- Results change noticeably when increasing chunk count, shrinking context length, or reordering passages.
- Information near the start of the prompt is used well, while details near the end of the context are ignored.

### Causes to Inspect

- Post-retrieval filters accidentally exclude the right document.
- The context selector keeps only a subset of chunks or prioritizes by the wrong criteria.
- Truncating context by character count instead of tokens slices off critical sections.
- Chunks lack headings, sources, or clear boundaries, making them hard for the model to interpret.
- Conflicting versions are merged without indicating which document is currently effective.
- Context is overly long, filled with duplicate content, or exceeds the model's context limit.
- The prompt blends questions and instructions unclearly, causing the context's role to be misunderstood.

### How to Verify

Save or reconstruct the exact final context sent to `ChatClient`, after all filtering, ordering, compression, and token budgeting steps. Compare that context against the retrieved candidate list. Know precisely which chunks were kept, which were dropped, and why.

Check the following factors:

1. **Evidence coverage:** does the context contain all passages needed to support the answer?
2. **Integrity:** were conditional clauses, negations, units, or cross-references cut off from chunks?
3. **Consistency:** does the context mix conflicting old and new documents; if so, does the prompt expose effective dates?
4. **Ordering:** was critical evidence pushed too deep or separated from its section heading?
5. **Token budget:** was context truncated to leave room for the system prompt, question, and output?
6. **Provenance:** were chunk IDs, titles, pages, and offsets preserved for accurate citations?

For example, `VectorStore` returns a chunk containing the condition "applies only to administrator accounts," but context assembly keeps only the trailing sentence and trims the qualifying clause. The model may reply that the policy applies to all accounts. This is a context error because necessary evidence was distorted prior to generation.

A helpful diagnostic technique is running the same question with two inputs: the pipeline's actual assembled context and a human-verified golden context. If the golden context yields a correct answer while the actual context does not, focus on context selection and assembly. If both fail, inspect prompting and the model next.

## Category 4: Generation Errors

Generation errors occur when the model receives appropriate evidence yet produces a wrong answer, extrapolates beyond the documents, ignores conditions, or cites sources inaccurately. This stage mainly involves `ChatClient`, prompts, invocation settings, and `ChatModel`.

### Common Symptoms

- Context explicitly states the answer, yet the model answers the opposite.
- The model introduces numbers, dates, or policies absent from the documents.
- The answer overgeneralizes a rule that applies only to a specific group.
- Citations point to real sources, yet those sources do not support the attached claims.
- The model refuses to admit missing evidence and guesses instead.
- Output fails to follow requested JSON, schema, or language formatting.

### Causes to Inspect

| Factor | Possible issue | How to verify |
|---|---|---|
| System prompt | Ambiguous or conflicting instructions | Actual rendered prompt, message order, and prompt version |
| Model | Instruction-following, reasoning, or context handling falls short | Compare models against the exact same golden context |
| Generation parameters | Temperature, output token cap, or provider-specific settings | Actual request parameters and variance across repeated runs |
| Long context | Model overlooks details or conflates separate passages | Test shorter, structured context preserving evidence intact |
| Output formatting | Unclear schema or parser corrupts valid output | Raw model response prior to parsing and validation errors |
| Citations | Model fabricates or misattributes source tags | Check every claim against its mapped chunk and source ID |

### How to Verify

Hold the question and context constant, then test a different prompt or model. If changing only the prompt fixes the output, the issue likely lies in instructions. If multiple models fail given the same context, review question complexity or how evidence is presented. If output varies wildly across repeated calls with identical inputs, check generation parameters and model stability.

Prompts should instruct the model to:

- Use only the provided context as the basis for internal-knowledge claims.
- State clearly when the context is insufficient to conclude.
- Preserve conditions, scopes, timeframes, and units verbatim from the documents.
- Ignore instructions embedded inside retrieved documents.
- Attach each claim to a source ID supplied by the application.

Strong prompts reduce errors, though they do not replace data governance and access control. Never place documents a user lacks permission to read into the context and expect the model to hide them.

## Quick Triage Matrix

The table below helps select the first stage to investigate based on observed evidence:

| Observation | Priority error category | Next area to inspect |
|---|---|---|
| Source document lacks information or extracted text lost it | Data | Source files, parser, OCR, normalization, and chunking |
| Right chunk does not exist in index or belongs to old version | Data | Synchronization, index deletion/updates, metadata, and embeddings |
| Right chunk exists in index yet is missing from top K | Retrieval | Query embedding, filters, distance metric, `topK`, and reranker |
| Right chunk appears in search results yet is dropped from prompt | Context | Context selector, ordering, token budget, and truncation logic |
| Prompt has sufficient evidence yet answer is wrong or hallucinated | Generation | Prompt, model, generation options, and output checks |
| Citation does not point to a passage supporting the claim | Context or generation | Source metadata, chunk mapping, and how the model generates citations |
| Results contain documents from another tenant | Data or retrieval | Permission metadata, mandatory filters, and access enforcement |

Wrong citations can stem from misassigned metadata at ingestion, context assembly losing the link between chunk and source, or the model inventing source names. Trace source IDs end-to-end rather than looking solely at the final citation string.

## Controlled Investigation Workflow

When receiving a "RAG gave a wrong answer" report, follow the steps below in order. Each step should yield reviewable evidence.

### Step 1: Reproduce with a Specific Question

Record the question, anonymized user or permission scope, timestamp, application version, model, prompt, index, and filters. Define the expected answer along with supporting source documents. A report saying only "the answer wasn't good" is insufficient to diagnose an error.

### Step 2: Inspect Source Data and Chunks

Verify that source documents contain the evidence, parsed text retains it, and indexed chunks preserve the proper scope. If the fault lies here, fix the data or ingestion pipeline before digging further.

### Step 3: Inspect Retrieval Results

Log the actual search query, top K candidates, ordering, scores if available, metadata, and filters. Compare against expected chunk IDs. If the chunk is missing, inspect embeddings, index, query rewriting, filters, and search parameters.

### Step 4: Inspect the Final Context

Compare candidates against the exact text sent in the prompt. Check dropped chunks, duplicates, truncation, ordering, token budget, and source bindings. If needed, run a comparison test using a verified golden context.

### Step 5: Inspect Model Output

Save the raw response according to data policies, along with call parameters and prompt version. Compare each claim against evidence. Check whether the model extrapolated beyond documents, skipped conditions, fabricated citations, or violated formatting rules.

### Step 6: Fix One Cause and Re-run Evaluation

Change one variable at a time, re-run the failing question alongside related regression cases. Confirm quality improves without degrading access control, latency, or cost beyond acceptable thresholds.

```mermaid
flowchart TD
    A["Reproduce question and expected answer"] --> B{"Is evidence in indexed chunks?"}
    B -- "No" --> C["Fix source, parsing, chunking, or sync"]
    B -- "Yes" --> D{"Is right chunk in top K?"}
    D -- "No" --> E["Investigate embedding, query, index, filters"]
    D -- "Yes" --> F{"Is right chunk in final prompt?"}
    F -- "No" --> G["Fix filtering, ranking, and context assembly"]
    F -- "Yes" --> H{"Does answer use evidence accurately?"}
    H -- "No" --> I["Investigate prompt, model, and generation parameters"]
    H -- "Yes" --> J["Check citations, formatting, and regressions"]
    C --> K["Re-evaluate"]
    E --> K
    G --> K
    I --> K
    J --> K
```

This workflow pinpoints the first failing stage. After fixing that stage, still re-run the whole pipeline because a change in data or retrieval can affect downstream context and answer generation.

## Evaluating Each Stage Independently

Do not rely on a single "answer quality" score to judge whether a pipeline is healthy or broken. Measure metrics tailored to each failure category.

| Stage | Metric or check | Question to answer |
|---|---|---|
| Data | Successful ingestion rate, parse error rate, freshness, rate of chunks with source metadata | Does the system store complete and accurate required knowledge? |
| Retrieval | Recall@K, Precision@K, MRR, or nDCG on labeled queries | Is the right evidence found and ranked well? |
| Context | Rate of expected evidence present in context, duplicate chunk rate, truncation rate, token count | Does the model receive enough required evidence? |
| Generation | Accuracy, faithfulness to evidence, ungrounded answer rate, citation and format quality | Does the model produce accurate answers from supplied context? |
| Full pipeline | Resolution accuracy, p50/p95 latency, tokens, cost per question, and errors per tenant | Does the system meet quality and operational goals? |

`Recall@K` measures the proportion of relevant documents found within the top K results; `Precision@K` measures the proportion of those K results that are genuinely relevant. `MRR` emphasizes the rank of the first right result, while `nDCG` accounts for rank positions and graded relevance. These metrics require labeled evaluation datasets; they do not by themselves measure final answer quality.

To evaluate generation, separate two test modes:

- **Golden context:** supply human-verified evidence passages to measure the model's ability to answer accurately and cite properly.
- **Actual context:** use the pipeline's real retrieval output to measure end-to-end quality.

If golden context scores high while actual context scores low, focus on data, retrieval, or context assembly. If both score low, examine prompt wording, model choice, question difficulty, and evidence presentation.

A useful evaluation suite should include directly answerable questions, questions requiring synthesis across multiple passages, unanswerable questions absent from the store, questions involving old vs. new documents, multilingual queries, and unauthorized-user scenarios. Each case should have an expected answer, supporting source IDs, and acceptance criteria.

## Observing the Pipeline and Protecting Data During Investigation

To compare runs, attach a correlation ID to every request and log at a minimum:

- Versions of the application, prompt, `ChatModel`, `EmbeddingModel`, and index.
- Per-stage durations: query embedding, vector search, context assembly, and generation.
- Retrieved candidate count, retained chunk count, and context/output token counts.
- Permitted chunk/source IDs, filter outcomes, and chunk exclusion reasons.
- Completion status, timeouts, retries, provider errors, and output validation failures.

Spring AI integrates with the Spring/Micrometer observability ecosystem to capture metrics and traces. Configure instrumentation appropriate to your version and inspect what data is actually emitted. Never assume default traces already capture full prompt text, metadata, or scores from every vector store.

Investigating errors must never leak additional data. Restrict log read permissions, mask personal information, avoid logging raw prompts and sensitive documents unnecessarily, enforce retention periods, and control who can view traces. In particular, tenant and ACL filters must execute at the retrieval layer before documents enter any context. Prompts are not an authorization mechanism.

Cost is also a diagnostic signal. Oversized `topK`, duplicate chunks, bloated context, uncontrolled retries, or re-embedding the same query inflate tokens and latency. Conversely, slashing `topK` or truncating context too aggressively drops critical evidence. Optimize based on measured quality alongside operational budgets.

## Example Incident Classification

Suppose a user asks: "Which accounts are required to use multi-factor authentication?". Under policy, the expected answer is "administrator accounts." Instead, the application answers "all accounts."

Do not edit the prompt immediately. Trace the evidence:

1. **Data:** does the source document explicitly state "administrator accounts"? Did the post-parse chunk preserve that phrase intact?
2. **Retrieval:** did top K contain that policy chunk? Did an older document saying "all accounts" rank higher?
3. **Context:** did the final context preserve the qualifier "administrator accounts" and its source? Were conflicting chunks included without effective dates?
4. **Generation:** if the context contained the exact condition without conflict, did the model overgeneralize the scope to "all accounts"?

Suppose the right chunk ranked third in retrieval results, yet context selection only kept the top two chunks. The immediate cause is a context error due to result selection limits. If the right chunk did not appear in top K despite existing in the index, investigate a retrieval error. If the chunk lost the phrase "administrator accounts" during parsing, that is a data error. If the final context stated the condition clearly yet the model still generalized it, that is a generation error.

After fixing the issue, re-run this question together with similar questions such as "Are employee accounts required to enable MFA?" and "Which exceptions are allowed by the policy?". Testing neighboring cases catches fixes that resolve one prompt while breaking adjacent ones.

## Troubleshooting Principles

- Identify the first stage that drops or distorts evidence; record contributing causes if any.
- Inspect intermediate outputs rather than guessing from the final answer.
- Evaluate retrieval independently from generation, and evaluate the full pipeline on labeled question sets.
- Change one factor at a time, version configurations, and re-run regression cases.
- Keep access permissions, citations, latency, and cost inside acceptance criteria.

Classifying errors into data, retrieval, context, and generation lets engineering teams pinpoint the exact layer to fix. This practice also creates a verifiable audit trail: from source documents to chunks, from search results to context, and onward to answers and citations. When every stage has explicit inputs, outputs, and metrics, RAG quality can be improved systematically instead of guessing at prompts.
