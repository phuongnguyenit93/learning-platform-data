# Inspecting Retrieved Passages Directly Before Calling the Generative Model

In a Retrieval-Augmented Generation (RAG) application, a language model can produce grounded answers only if the retrieval step supplies the right evidence. A wrong answer sometimes stems from the prompt or generative model, yet it can also come from a reader extracting incomplete content, chunking splitting off conditions, unsuitable embeddings, faulty filters, or the vector store returning passages that are merely topically adjacent.

Therefore, before calling the generative model, you need the ability to inspect directly what the retriever found. Examine the actual query, applied filters, returned `Document` list, passage texts, source metadata, and ranking scores if provided by the backend. This step verifies whether the system found the right evidence while avoiding spending tokens and generation cost on an inadequate context set.

Spring AI lets you call `VectorStore` directly to run similarity search. This is a convenient way to inspect retrieval independently of `ChatClient` or an advisor that bundles retrieval and generation. This lesson guides you through creating an inspection flow, systematically reading results, recognizing ranking signals, tuning `topK` and similarity thresholds, verifying access-permission filters, and deciding when verified passages should proceed to the generative model.

## 1. Separating Retrieval from Generation to Isolate Root Causes

A basic RAG pipeline can be viewed in two parts:

- **Retrieval:** receives the question, creates a query embedding, searches chunks in the vector store, applies filters, and ranks results.
- **Generation:** organizes chunks into context, assembles the prompt, and calls the language model to produce an answer.

When inspecting retrieval directly, the application may still call the embedding model to turn the question into a vector. What you separate is the call to the generative model (chat/generative model). The goal is knowing exactly which passages will enter the prompt before incurring generation cost.

```mermaid
flowchart TD
    Q[User question] --> N[Normalize or rewrite query]
    N --> F[Determine access-permission filter]
    F --> E[Embed query]
    E --> V[VectorStore similarity search]
    V --> R[Retrieved Document list]
    R --> I[Inspect text, metadata, and ranking]
    I --> D{Evidence sufficient?}
    D -->|No| T[Investigate retrieval and adjust]
    T --> N
    D -->|Yes| C[Context assembly]
    C --> G[Chat model generates answer]
```

If you invoke a component that bundles retrieval and generation together, such as an advisor answering questions from a vector store, intermediate inspection becomes harder. During development and diagnostics, calling `VectorStore` directly lets you inspect results before sending any chunks to `ChatClient`.

## 2. Direct Retrieval with VectorStore

Spring AI provides `VectorStore` with similarity search operations. A basic example:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.70)
    .build();

List<Document> retrieved = vectorStore.similaritySearch(request);
```

This snippet illustrates constructing a `SearchRequest` and retrieving a list of `Document` objects. Method names, builders, and filter configuration can vary across Spring AI versions; check the exact dependency used by your project. Some older releases have different configuration APIs.

This call performs retrieval. Depending on configuration, the vector store may invoke the embedding model to vectorize the question, then search the index. It has not called the generative model yet. This is a clean seam for evaluating retrieval quality independently.

### 2.1. `topK` and Similarity Threshold

Two parameters commonly need experimentation:

- `topK` caps the maximum number of returned results. Larger values increase the likelihood of capturing valid evidence, yet may introduce extra noise into context.
- `similarityThreshold` sets the minimum similarity threshold according to the semantics of Spring AI and the vector store implementation. Results below the threshold may be excluded.

Do not default to `topK = 5` or assume one fixed threshold fits every index. Choose them based on a test question set, embedding model, chunk size, backend, and context budget.

### 2.2. Adding Filters to the Query

If the knowledge base spans multiple tenants or permission groups, queries must constrain data directly at the retrieval step. Illustrative example of a tenant filter:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.70)
    .filterExpression("tenant_id == 'company-a'")
    .build();
```

Filters must be built from server-side authenticated identity and permissions. Never concatenate a client-submitted `tenant_id` directly into the filter expression. Filter syntax, supported data types, and condition composition depend on the vector store; verify against the specific adapter and backend.

When debugging, log the applied filter logic and appropriate scope identifiers without logging sensitive data. Test both directions: a valid tenant query must find authorized documents; another tenant's query must never return those documents.

## 3. Inspecting Each Returned Document

Upon receiving the `Document` list, inspect at least ID, text content, and metadata. Example:

```java
List<Document> retrieved = vectorStore.similaritySearch(request);

for (int index = 0; index < retrieved.size(); index++) {
    Document document = retrieved.get(index);

    System.out.printf(
        "rank=%d id=%s chars=%d metadata=%s%n",
        index + 1,
        document.getId(),
        document.getText() == null ? 0 : document.getText().length(),
        document.getMetadata()
    );
}
```

This is a development-time inspection example. Getter APIs may differ across Spring AI versions. In environments with real data, avoid printing full texts and sensitive metadata into logs. Instead, build a diagnostic view showing ID, character count, title, source location, version, and a redacted preview snippet.

### 3.1. Fields to Inspect

| Field | Verification Question |
|---|---|
| `id` | Is the ID stable and unique? Can it trace back to the chunk? |
| `text` | Does the passage actually contain evidence answering the question? Are conditions or exceptions missing? |
| `document_id` | Which document does the passage belong to? |
| `document_version` | Is it the currently effective version? |
| `title`, `section_path` | Are the topic and containing section accurate? |
| `source_uri`, `page_number`, or `location` | Can the original source be opened and located? |
| `tenant_id`, `access_groups` | Is the passage within the user's permitted viewing scope? |
| `chunk_index` | Where does this passage sit within the document? |

Not every backend returns all fields or identical metadata types. If a field needed for citations or security is missing, determine whether the bug sits in the reader, transformer, index schema, or adapter before moving to generation.

### 3.2. Read the Body Text, Not Just the Title

A result whose title matches the question may still lack the required evidence. Read the body text to verify:

- Does the passage directly answer the question, or merely discuss a related topic?
- Are numbers, units, applicable subjects, and accompanying conditions intact?
- Are exceptions or negations located in another chunk?
- Was content cut off mid-sentence, mid-table, mid-list, or mid-code-block?
- Are there signs of parser ordering errors, repeated headers/footers, or mixed versions?

For example, the question “What is the processing SLA for refund requests?” might retrieve a chunk titled “Refunds” whose text covers only refund eligibility criteria. That is topically related, yet not evidence for the processing SLA.

## 4. Similarity Scores and Result Rankings

Some vector stores attach similarity scores, distances, or ranking info via metadata or native APIs. However, never assume every `Document` returned by `VectorStore.similaritySearch` carries a standardized score field.

When the backend provides scores, interpret their semantics accurately:

- Some backends return **similarity**, where higher values generally indicate closer matches.
- Some backends return **distance**, where lower values generally indicate closer matches.
- Some backends transform distance into a score or apply custom normalization.
- Score scale and meaning may depend on metrics such as cosine, dot product, or Euclidean distance.

Never directly compare scores across two vector databases, two metrics, or two embedding models without confirming how they are computed. A score of `0.82` does not automatically mean the result is 82% right. Scores are ranking signals, not answer accuracy probabilities.

If you need scores for debugging, read them from the field documented by the backend or adapter, and note the metric name and better direction (higher or lower). Never infer scores from list position. Rank tells you how the backend ordered results; it does not tell you the gap between two results.

## 5. Evaluating Each Passage's Relevance

A practical habit during evaluation is reading each result and labeling it manually. You can use a simple rubric:

| Label | Meaning | Recommended Action |
|---|---|---|
| `DIRECT` | Passage contains direct evidence for the question | Keep as context candidate |
| `SUPPORTING` | Passage adds necessary conditions, definitions, or exceptions | Keep when needed for completeness |
| `RELATED` | Same topic, but does not support the queried conclusion | Consider excluding from context |
| `IRRELEVANT` | Unrelated to the question's intent | Investigate retrieval or discard |
| `CONFLICTING` | Contradicts another passage or another version | Check source, effective date, and precedence policy |

Example for the question “Are probationary employees eligible for annual leave?”:

| Result | Retrieved Content | Assessment |
|---|---|---|
| Chunk A | “Full-time employees receive 12 days of annual leave...” | `RELATED`; does not address probationary employees |
| Chunk B | “Probationary periods do not count toward tenure...” | Possibly `SUPPORTING`; inspect related policy |
| Chunk C | “Probationary employees are granted leave entitlements...” | `DIRECT` if from the right document and version |
| Chunk D | “Procedure for submitting leave requests...” | `RELATED`; helpful only if asked how to apply |

This rubric does not replace automated evaluation or domain experts. It helps developers quickly spot when the top K contains many topically adjacent chunks yet lacks direct evidence.

## 6. Checking the Result Set Before Generation

After inspecting individual passages, evaluate the result set as a whole:

- Is there at least one `DIRECT` passage?
- Do `SUPPORTING` passages supply the necessary conditions?
- Do any passages duplicate content or point to the exact same source region?
- Are there conflicts across versions or documents?
- Do all passages belong to the right tenant and permission groups?
- Does the projected context token total fit model limits?
- Can every planned claim in the answer be tied to one or more specific chunks?

You can place a quality gate before generation. For example, if no sufficiently strong direct or supporting passage exists, the pipeline returns `INSUFFICIENT_EVIDENCE` and skips calling the chat model. If conflicting evidence exists, route to a version-precedence flow or ask the user for clarification.

```java
if (retrieved.isEmpty()) {
    return AnswerResult.insufficientEvidence();
}

List<RetrievedPassage> evidence = relevanceEvaluator.evaluate(
    question,
    retrieved
);

if (!evidenceGate.accepts(evidence)) {
    return AnswerResult.insufficientEvidence();
}

GenerationRequest context = contextAssembler.assemble(question, evidence);
return answerGenerator.generate(context);
```

`relevanceEvaluator`, `evidenceGate`, `RetrievedPassage`, and `AnswerResult` are illustrative internal types, not built-in Spring AI APIs. Applications can implement quality gates using metadata rules, rerankers, evaluator models, or business checks. For critical workflows, define clear criteria and test thoroughly to avoid rejecting too many valid questions.

## 7. Tuning topK and Threshold Based on Evidence

When retrieval underperforms, change one parameter at a time and compare on the exact same question set.

### 7.1. When topK Is Too Low

If valid evidence consistently sits just past the cutoff position, increasing `topK` can raise recall. Keep an eye on context budget: fetching more chunks does not mean sending all of them to the LLM. Retrieve more candidates, then rerank and select a smaller subset.

### 7.2. When topK Is Too High

If the list contains many `RELATED` or `IRRELEVANT` chunks, lower `topK`, improve query quality, add filters, or adopt hybrid search or reranking. Avoid sending excessive noise that distracts the model's attention away from key evidence.

### 7.3. When Threshold Is Too High

If questions use different phrasing from the documentation and valid evidence fails to appear, an overly high threshold may be discarding matching results. Lower the threshold in your evaluation environment and measure recall while watching how much noise increases.

### 7.4. When Threshold Is Too Low

If top K includes many loosely related passages, a low threshold may let noise through. Raising the threshold can improve precision, though it risks dropping valid evidence. Calibrate the threshold against your actual metric and backend rather than copying a number from another system.

A simple experimental matrix:

| Run | topK | Threshold | Goal |
|---|---:|---:|---|
| A | 5 | 0.75 | Strict baseline |
| B | 10 | 0.75 | Check whether evidence sits outside top 5 |
| C | 10 | 0.60 | Test impact of a lower threshold |
| D | 5 | 0.60 | Check noise reduction while keeping topK small |

Values in the table are illustrative test settings only. Metrics to compare include Recall@K, Precision@K, MRR/nDCG, rate of sufficiently evidenced questions, context tokens, and post-generation answer quality.

## 8. Verifying Filters and Access Permissions via Direct Queries

Semantically accurate retrieval is still a serious bug if it returns documents the user is not authorized to view. Therefore, inspect filters and permission metadata alongside content in your diagnostic view.

Test at least these cases:

1. User in tenant A asks about tenant A documents: do results contain the permitted documents?
2. User in tenant A asks a question similar in content to tenant B documents: do results exclude tenant B data?
3. User outside a document's access group: is that chunk excluded right at retrieval?
4. Document permissions were recently revoked: are indexes, caches, and related replicas updated?
5. Missing or wrongly typed metadata filter: does the system fail closed per policy?

Never retrieve all results and filter in the UI, or rely solely on prompting the LLM not to reveal restricted content. Filters must be enforced in the query or an equivalent access-control layer before content enters the context.

## 9. Inspecting the Query and Phrasing

Irrelevant results sometimes originate from the query itself. A short question may lack a subject or context. For example, “What about online orders?” depends on the prior conversation turn. Sending that raw sentence to an embedding model may retrieve documents containing the word “online” unrelated to the topic at hand.

You can inspect each query form separately:

- Original question submitted by the user.
- Query normalized for whitespace, terminology, or typos.
- Standalone query rewritten using conversation history.
- Multiple sub-queries when a question has multiple parts or requires cross-source evidence.

In diagnostic logs, preserve both the original question and the actual query sent to the retriever, subject to data protection rules. When testing query rewriting, compare retrieval results before and after to verify rewriting preserves intent rather than drifting off-topic.

Example:

| Form | Query |
|---|---|
| Original question | “What about online purchases?” |
| Conversation context | Previous turn asked about return eligibility |
| Standalone query | “What are the product return conditions for online purchases?” |

When a rewritten query finds the right documents, log the trace for debugging. Do not drop the original question from generation context if the model needs the user's exact intent and nuance.

## 10. When Hybrid Search or Reranking Is Needed

Vector search excels when questions and documents use different phrasing, yet can struggle with error codes, clause numbers, field names, or exact strings. If vector results miss evidence even though the document contains exact keywords, try:

- **Keyword search:** match exact phrases, error codes, or clause numbers.
- **Hybrid search:** combine vector and keyword scores via backend mechanisms.
- **Reranking:** retrieve a broader candidate pool and re-score against the specific question.
- **Query expansion:** generate controlled query variants to cover synonymous terminology.

When debugging, inspect lists separately before and after reranking. If the right evidence sits in the candidate pool yet ranks low, the issue is ranking. If evidence never appears at all, inspect ingestion, embeddings, filters, or the query.

Avoid adding multiple techniques at once and only checking the final answer. Change one step at a time to isolate which improvement drives the effect.

## 11. Retrieval Test Dataset

For stable evaluation, build a question set labeled with gold evidence. Each case should store:

| Field | Content |
|---|---|
| `question_id` | Test question ID |
| `question` | Original question |
| `query_variant` | Normalized/rewritten query if applicable |
| `expected_document_ids` | Documents containing relevant evidence |
| `expected_chunk_ids` | Gold chunks if identified |
| `required_facts` | Facts that must appear in the evidence |
| `tenant_scope` | Access scope used in the test |
| `answerable` | Whether the question is answerable from the corpus |

Include direct questions, synonym questions, multi-step questions, multi-document synthesis questions, ambiguous questions, and unanswerable questions. The test suite should also cover conflicting documents and coexisting old and new editions.

### 11.1. Recall@K and Precision@K

When gold relevant chunks are labeled, you can measure:

\[
Recall@K = \frac{\text{number of relevant chunks found in top K}}{\text{total number of gold relevant chunks}}
\]

\[
Precision@K = \frac{\text{number of relevant chunks in top K}}{K}
\]

In practice, when the retriever returns fewer than K results, standardize the precision denominator (K vs. actual returned count) and apply the same convention across all comparisons. Add MRR or nDCG to evaluate rank order, especially when the best evidence must appear early.

### 11.2. Evaluating Unanswerable Cases

A good retriever not only finds evidence when present, it also enables recognizing when the knowledge base lacks an answer. Include unanswerable questions in the test suite and check that the system does not treat topically adjacent chunks as false evidence. Measure both true-refusal rate and false-refusal rate alongside recall/precision.

## 12. Safe Diagnostic View for Development Environments

An internal screen or endpoint for inspecting retrieval can display:

- Original question and normalized query.
- Applied filter logic or permission scope.
- `topK`, threshold, embedding model, and vector store/index.
- Result count, rank, and score/metric if supplied by the backend.
- Chunk ID, document ID, version, title, section path, and source location.
- Redacted content preview.
- Relevance label assigned by reviewers.
- Quality-gate decision: sufficient evidence, insufficient evidence, or conflict.

Grant access to the diagnostic view strictly to authorized personnel. Chunk content may contain personal data, trade secrets, or restricted documents. Never expose a public debug endpoint and never let users edit filters arbitrarily to read out-of-scope data.

In production, favor traces and aggregate metrics. If retrieval payloads must be saved for investigation, enforce short retention, access controls, and sensitive-data redaction. Diagnostic logging must never become an uncontrolled replica of the knowledge base.

## 13. Common Issues and Identifying the Faulty Layer

| Symptom | Possible Cause | Next Check |
|---|---|---|
| No results | Empty index, embedding failure, overly strict filter, or threshold too high | Check index status, query embedding, filters, and threshold |
| Results off-topic | Ambiguous query, overly broad chunks, or unsuitable embedding | Read text, test query rewrite, and inspect chunk boundaries |
| Right document, wrong version | Missing version metadata or wrong active-version filter | Inspect document status and metadata index |
| Relevant passage missing facts | Chunk split off conditions or supporting passage sits elsewhere | Check adjacent chunks, headings, and source structure |
| High score yet passage does not answer | Score measures metric similarity, not evidence sufficiency | Manually label relevance and inspect ranking |
| Correct passage outside top K | topK too low or suboptimal ranking | Increase candidate K and test reranking |
| Another tenant's results appear | Permission filter not applied or wrong metadata | Halt generation; inspect backend access policy and filters |
| Citation cannot locate source | Source or location metadata lost | Check reader, transformer, and ID mapping |
| Results change across runs | Index updating, unstable data, or differing config | Log model, index version, filters, and query parameters |

When investigating a wrong answer, capture a single-request trace: original question, actual query, permission scope, search parameters, chunk list, metadata, and relevance decisions. Then pinpoint at which stage valid evidence dropped out. Only move on to checking prompts and generation once retrieval is confirmed to supply sufficient evidence.

## 14. Practical Workflow Before Calling the Generative Model

For a given question, you can follow this sequence:

1. Record the original question and determine the actual query sent to the retriever.
2. Verify identity, tenant, and permission groups; construct filters from trusted data.
3. Call `VectorStore.similaritySearch` directly with the chosen `topK` and threshold.
4. Display results ordered by rank, ID, text preview, and source metadata.
5. Read each passage and label it `DIRECT`, `SUPPORTING`, `RELATED`, `IRRELEVANT`, or `CONFLICTING`.
6. Verify each chunk's version, source location, and permission scope.
7. If evidence is insufficient, adjust the query, filters, chunking, topK, or threshold and re-run.
8. Once evidence suffices, drop noisy passages, deduplicate, and assemble context within the token budget.
9. Only then invoke `ChatClient` or the generation component.
10. Store traces and evaluation results according to the application's data policy.

A helpful rule of thumb is keeping one passing retrieval case and one failing retrieval case in your test suite. Whenever changing the embedding model, chunking, filters, or vector database, re-run both groups to catch regressions before rolling changes out.

## Conclusion

Inspecting retrieval results directly separates retrieval bugs from generation bugs. With Spring AI, you can call `VectorStore.similaritySearch` to examine `Document` results before invoking a generative model, then check text, metadata, sources, permissions, and backend-specific score semantics. Evaluate each passage and the overall evidence set, tune `topK` and thresholds on a labeled question set, and keep permission filters directly inside the retrieval step. Proceed to generation only when context holds sufficient, traceable evidence within your processing budget.
