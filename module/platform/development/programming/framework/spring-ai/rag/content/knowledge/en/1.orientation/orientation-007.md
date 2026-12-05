# Limitations of RAG: Having Relevant Documents Does Not Guarantee a Correct Answer

Retrieval-Augmented Generation (RAG) enables an application to find information in a document repository and inject that information into context so a language model can generate an answer. With **SPRING_AI_RAG**, Spring AI provides the components to build a pipeline for document ingestion, splitting, embedding generation, vector storage, retrieval, and combining context with the model. This approach grounds answers in the application's data, yet merely finding documents that appear relevant does not prove the final answer is right.

The key point to remember is that **retrieval relevance and answer correctness are two separate properties**. A passage may cover the same topic yet omit the actual answer, apply to a different subject, be expired, or lack a critical condition. Even then, the model can weave those details into a fluent yet wrong answer.

After this lesson, RAG builders should be able to recognize limitations at each stage, separately evaluate retrieval quality and answer generation quality, and design grounded, citation-backed responses that abstain when evidence is insufficient.

## 1. Relevant Documents Do Not Equal Sufficient Evidence

Semantic retrieval typically locates passages whose meanings are close to the question. Embeddings represent text as vectors so the system can compare similarity. While helpful when the question and document use different wording, this mechanism does not prove that the retrieved content logically entails the conclusion the user is asking for.

Distinguish the following concepts:

| Concept | Question to Answer |
|---|---|
| Relevance | Does the passage share the same topic or sit close in meaning to the question? |
| Sufficiency | Does the passage directly support the conclusion required to answer? |
| Scope | Does the passage address the exact product, user, data type, environment, and conditions asked about? |
| Authority | Is the source approved, clearly attributed, and appropriate to serve as evidence? |
| Validity | Is the content the right version and currently in effect? |
| Consistency | Do the retrieved passages contradict one another or omit additional conditions? |

For example, the question “How long are customer profile records retained?” might lead the retriever to pick the passage “Application logs are retained for 30 days to support incident investigation.” Both touch on data retention and duration, yet the retrieved passage describes application logs rather than customer profiles. If the model answers “30 days,” it has extrapolated beyond the evidence.

An appropriate answer in this scenario is: “Available documents only specify the retention period for application logs; there is insufficient evidence to determine the retention period for customer profiles.” Such an answer is far more useful than a guessed figure.

## 2. Why Can RAG Produce Wrong Answers Even When Documents Are Found?

A RAG answer passes through multiple stages. An error at any stage can degrade the final result.

| Stage | Common Issue | Consequence |
|---|---|---|
| Document ingestion and parsing | Missing pages, OCR errors, lost tables or headings, misread formatting | Knowledge base starts incomplete or corrupted |
| Chunking | Splitting away conditions, exceptions, headings, or explanations | Retrieved chunk loses necessary context |
| Embedding and search | Two passages sound similar yet differ in subject or purpose | Results look relevant but fail to answer the question |
| Filtering and ranking | Wrong metadata filter, too-small top-k, or poor ranking order | Important documents are missed or wrong ones selected |
| Context assembly | Duplicate or conflicting chunks, or truncation due to token limits | Model receives incomplete or confusing evidence |
| Answer generation | Model fills gaps, infers conditions, or blends incompatible sources | Answer sounds plausible yet lacks document support |
| Citation | Attributing the wrong chunk, page, or document to a claim | Readers cannot verify, or verify against contradicting content |

These errors can compound. For instance, a document is ingested cleanly but split right at the sentence containing an exception; the retriever pulls the general rule; the model never sees the exception and produces a wrong answer. Inspecting only the final answer makes locating which step failed very difficult.

### 2.1. Limitations of Embeddings and Similarity Scores

Similarity scores measure proximity under a vector comparison function. They are neither probabilities of answer correctness, nor source trustworthiness scores, nor fact checks.

A passage with a high similarity score can still:

- Refer to an old version when the question asks about the current version.
- Describe a staging/test environment when the user asks about production.
- Address a different data category or user group.
- Share general keywords without containing the assertion needed to answer.
- State a general rule while omitting an exception located in another passage.

Therefore, never interpret a similarity threshold as “above 0.8 means the answer is guaranteed to be right.” A threshold is merely a retriever parameter that must be calibrated against realistic questions and documents.

### 2.2. Limitations of Chunking and Context

A document is typically split into smaller chunks for efficient embedding and retrieval. However, chunk boundaries can sever relationships between sentences. For example, the first chunk states “The default retention period is 30 days,” while only the next chunk adds “This rule does not apply to customer data under special contracts.” If only the first chunk enters the prompt, the model cannot apply an exception it was never given.

Oversized chunks also cause trouble: irrelevant content occupies space in the context window, raising cost and making it harder for the model to focus. Undersized chunks can separate definitions, conditions, tables, or cross-references. Chunk size and overlap should follow document structure and then be validated against representative questions.

### 2.3. Limitations of the Generative Model

Language models are optimized to produce coherent text. When context lacks a complete answer, the model may fall back on learned knowledge, linguistic patterns, or inference to fill gaps—producing an answer that still reads confidently and fluently.

Prompt instructions like “only use the provided documents” guide behavior, yet do not guarantee strict compliance. When high reliability is required, combine prompt instructions with evidence verification, citation validation, abstention rules, and empirical evaluation.

## 3. Example: Search Result Matches the Topic but Targets the Wrong Subject

Suppose the application's knowledge base contains the following passage:

```text
Source: System Operations Procedure
Section: Log Retention
Content: Application logs are retained for 30 days to support incident investigation.
```

A user asks: “How long are customer profiles retained?”

The retriever selects the passage above because it contains concepts close to the question—data, retention, and duration. However, the document does not state the retention period for customer profiles. If the model answers “Customer profiles are retained for 30 days,” it has misapplied the rule for application logs to a completely different data type.

This situation can be handled in the following sequence:

1. Inspect the passage's metadata: source, section, document type, version, and applicability scope.
2. Compare the subject in the question against the subject in the evidence: “customer profiles” differs from “application logs.”
3. Determine that no passage directly supports the queried retention period.
4. Answer that information is insufficient and clearly note that the retrieved document only addresses application logs.
5. If appropriate, ask the user to clarify scope or search further within customer-profile policy sources.

This example shows that a retrieval result can help guide follow-up search without yet qualifying as sufficient grounds for an answer.

## 4. Evaluating Retrieval Quality Separately from Answer Quality

Do not use a single metric to conclude that a RAG system works well. Evaluate at least two layers: whether the retriever finds appropriate evidence, and whether the model uses that evidence properly.

| Evaluation Layer | Metric or Criterion | Meaning |
|---|---|---|
| Retrieval | Recall@k | Whether required documents/passages appear within the top-k results |
| Retrieval | Precision@k | Proportion of top-k results that are genuinely relevant |
| Retrieval | MRR or nDCG | Whether critical results appear sufficiently high in the ranking |
| Answer generation | Correctness | Whether the answer is accurate relative to authoritative sources or evaluators |
| Answer generation | Faithfulness/groundedness | Whether claims are supported by the retrieved context |
| Answer generation | Completeness | Whether the answer omits conditions, exceptions, or essential parts |
| Citation | Citation accuracy | Whether citations point to the right document and genuinely support the attached claim |
| Abstention | Abstention quality | Whether the system recognizes insufficient evidence and abstains appropriately |

A high Recall@k does not guarantee a right answer: the system might locate the needed passage while the model still misinterprets it. Conversely, getting a few examples right does not prove the retriever is reliable; the model might have guessed correctly from parametric knowledge.

### 4.1. Building an Evaluation Dataset

An evaluation dataset should contain realistic questions and reference answers verified by domain experts. For each question, record acceptable source documents or evidence passages, applicability conditions, and cases where the system ought to abstain.

Include diverse scenarios in the test suite:

- A single effective passage provides a direct answer.
- Multiple related passages exist, yet none answers directly.
- Outdated and current documents contradict each other.
- The answer resides in a table, list, heading, or across consecutive chunks.
- The question omits the target subject, timeframe, or applicability scope.
- The question uses synonyms, abbreviations, typos, or a different language than the document.
- The user lacks permission to read certain documents in the repository.

Evaluate both retrieval results and the final answer. When an answer fails, tag whether the fault lies in ingestion, chunking, retrieval, context assembly, answer generation, or citation. This breakdown points to the right fix rather than blindly increasing top-k or tweaking prompts.

## 5. Designing Pipelines to Reduce Ungrounded Answers

### 5.1. Source and Metadata Management

Each document should carry identifiers and metadata sufficient to verify provenance, such as:

- Document ID, source name, and original path or location.
- Version, issue date, effective date, and active/effective status.
- Chapter, section, page, or excerpt position.
- Document type, product, environment, and applicable business scope.
- Permitted user scope or access permissions.

Metadata lets the system filter by scope and explain why a passage was selected. When documents change, establish a workflow to update or remove stale embeddings so retrieval results never blend conflicting versions.

### 5.2. Structure-Preserving Chunking

When splitting documents, try to keep headings, definitions, conditions, and exceptions together with the content they qualify. For tables, retain column names and units; for procedures, preserve relationships between steps and conditions. Overlap can reduce continuity loss across chunk boundaries, yet it does not replace analyzing document structure.

Inspect chunks directly after ingestion. If a human reader cannot tell which subject or condition a passage addresses, the model will likely struggle in the same way.

### 5.3. Multi-Signal Retrieval

Depending on data characteristics, combine vector search with keyword search (hybrid search), metadata filtering, and reranking. Keyword search excels for error codes, API names, policy numbers, or exact terminology; vector search excels for questions phrased differently from document text.

A reranker can reorder candidates by relevance to the query. Even so, a reranker neither verifies that a source is currently in effect nor proves the content entails the answer. Filters for version, tenant, access permissions, and business scope must still be properly enforced.

### 5.4. Controlled Context Assembly

Before sending context to the model:

- Deduplicate repeated passages and prioritize complementary passages.
- Keep source info and citation locations attached to each passage.
- Detect conflicting passages; apply rules to select the authoritative and effective source, or clearly report the conflict when it cannot be resolved.
- Enforce token budgets without cutting off essential conditions or exceptions.
- Never place documents exceeding the user's permissions into context.

Avoid increasing top-k mechanically. More passages may raise the odds of including evidence, yet can also inject noise, contradictions, and token cost.

### 5.5. Model Guidance and Output Validation

Prompts should explicitly state that the model may make factual claims only when supported by context; must cite sources for key statements; must state clearly when evidence is missing; and must never invent document names, page numbers, or citations.

You can request structured output containing the answer, evidence, sources, and a sufficiency/insufficiency status. After generation, the application should verify that all cited source IDs exist within the retrieved document set. For high-stakes business workflows, add a verification step checking whether each claim is genuinely supported by its cited passage.

A good prompt lowers risk, yet never replaces testing. Validators themselves must also be evaluated, because an automated checker can miss semantic errors or rubber-stamp a citation merely because its ID exists.

## 6. Applying This in a Spring AI Application

Spring AI provides abstractions for connecting embedding models and vector stores. At the retrieval layer, an application can build a search request and receive document objects along with metadata. The illustrative example below focuses on inspecting retrieval results before deciding whether to inject them into a prompt:

```java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.72)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);

for (Document document : candidates) {
    Map<String, Object> metadata = document.getMetadata();

    // Verify source, version, and scope before using as evidence.
    Object source = metadata.get("source");
    Object version = metadata.get("version");
    Object section = metadata.get("section");

    // Record identifiers and retrieval scores per the application's observability mechanism.
}
```

This snippet illustrates the search step; `topK` and `similarityThreshold` are purely starting values to calibrate against your data and evaluation set. The `similaritySearch` output represents retrieved candidates. The application must still verify metadata, access permissions, effective dates, completeness, and whether the passages actually support answering the question before passing them to the model.

In a real-world application, processing can be structured into distinct components:

1. **Ingestion:** read documents, normalize content, split into chunks, and attach metadata.
2. **Indexing:** generate embeddings and write documents to `VectorStore`.
3. **Retrieval:** construct queries, apply filters, search, and rank candidates.
4. **Evidence validation:** verify permissions, sources, versions, scope, and conflicts.
5. **Context assembly:** select sufficiently relevant passages, preserve citation info, and enforce token limits.
6. **Generation:** instruct the model to answer based on evidence and clearly state when information is insufficient.
7. **Answer validation:** verify citations and output rules before returning results.

For simpler cases, Spring AI's built-in RAG advisors help wire retrieval into model calls. When custom rules are needed for document versioning, access control, conflict resolution, or citation verification, structure those steps as observable, testable application logic. Exact class names and configuration details should be verified against the Spring AI version your project uses.

## 7. Pipeline Observability and Cost Optimization

To diagnose why an answer went wrong, each RAG run should leave enough trace data to reproduce it: normalized question, applied filters, candidate chunk IDs, ranking scores, selected chunks, prompt and model versions, token counts, per-step durations, cited sources, and final output.

When logging, account for sensitive data in questions and document contents. Favor identifiers, metadata, and diagnostic metrics; restrict log access and retention in accordance with your application's data policies.

Ways to optimize cost while preserving quality:

- Measure quality on an evaluation set before and after changing top-k, similarity thresholds, or chunk size.
- Run rerankers or extra verification steps only on queries that need them.
- Remove duplicate chunks and trim context to what is truly necessary.
- Cache embedding or retrieval outputs when data freshness and access permissions permit.
- Track input tokens, output tokens, latency, and re-retrieval rates.
- Evaluate the impact of every optimization on recall, groundedness, correctness, and abstention quality.

Reducing chunks or tokens lowers cost yet risks dropping evidence. Increasing chunks may boost recall yet introduces noise. Every adjustment should be tested on the same evaluation set to see the trade-offs clearly.

## 8. Deciding Whether to Answer

Before answering, the pipeline should determine:

1. Are the subject, scope, and timeframe of the question clear?
2. Are selected sources authorized, authoritative, and currently in effect?
3. Does a passage directly support each major claim?
4. Have conditions, exceptions, and conflicting sources been addressed?
5. Do citations point to the right document and exact location?

If evidence is insufficient, the system should explicitly state what cannot be determined, describe the limitations of the retrieved documents, and ask for more details when necessary. If sources conflict without a reliable resolution rule, present the conflict or escalate to verification instead of picking a conclusion arbitrarily.

RAG gives answers the opportunity to rest on the application's documents. Ultimate reliability still depends on data quality, retrieval strategy, context assembly, model behavior, and verification mechanisms. Thus, a sound RAG system must know both when it has enough evidence to answer and when to stop because relevant documents are still insufficient to conclude.
