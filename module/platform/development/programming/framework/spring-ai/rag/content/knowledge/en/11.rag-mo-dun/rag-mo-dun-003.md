# The Pre-retrieval, Retrieval, Post-retrieval, and Generation Flow

A **SPRING_AI_RAG** application receives a question, searches for relevant documents in a knowledge base, and passes appropriate evidence into the context for a language model to generate an answer. To build a controllable and improvable pipeline, RAG should be viewed as a sequence of stages with distinct inputs, outputs, and quality criteria: **pre-retrieval**, **retrieval**, **post-retrieval**, and **generation**.

These four stages address four different classes of problems. Pre-retrieval prepares the query and search scope. Retrieval finds candidate document passages. Post-retrieval validates, ranks, and organizes candidates into useful evidence. Generation uses that evidence to answer, cite sources, or abstain when evidence is insufficient.

If you focus only on the prompt and the chat model, it is hard to diagnose why an answer is wrong. The root cause might start from an unnormalized question, an incorrect filter, retrieval missing a document, a post-processing step mistakenly dropping an exception, or the model misinterpreting evidence. Separating the pipeline into stages helps observe, evaluate, and optimize at the exact right spot.

## 1. Overview of the RAG Pipeline

A typical RAG flow can be represented as follows:

```mermaid
flowchart TD
    A["Question and user identity"] --> B["Pre-retrieval"]
    B --> C["Normalized query + scope + filter"]
    C --> D["Retrieval"]
    D --> E["Candidate chunk list"]
    E --> F["Post-retrieval"]
    F --> G["Selected evidence + source metadata"]
    G --> H["Generation"]
    H --> I["Answer + citations or abstention"]
    I --> J["Validation and logging"]
```

Each stage may consist of one or more steps:

| Stage | Goal | Key inputs | Key outputs |
|---|---|---|---|
| Pre-retrieval | Understand the question and determine retrieval scope | Question, conversation history, identity, and permissions | Processed query, filters, search strategy |
| Retrieval | Find passages likely to contain evidence | Query, embedding, filters, vector store or search index | Candidate chunk list and ranking info |
| Post-retrieval | Improve quality and completeness of evidence | Candidate chunks, question, metadata | Filtered, ranked, deduplicated, and ordered evidence set |
| Generation | Generate an answer grounded in evidence | Question, evidence, instructions, and output format | Answer, citations, sufficient/insufficient evidence status |

Some systems include additional steps for output validation, iterative retrieval, or clarification requests. These steps can be organized inside or around the four stages above. The key boundary is that the application must know what data enters each step and why a result is retained.

## 2. Pre-retrieval: Preparing the Question Before Search

Pre-retrieval processes the question before calling the vector store or search engine. The goal is to form a sufficiently clear query, ensure proper permissions, and define the allowed data scope.

### 2.1. Question Normalization

Users may write short questions, use abbreviations, make typos, or refer to content from earlier conversation turns. The application can normalize whitespace, Unicode, names, and terminology according to a business glossary.

Example:

- Original question: "does 30d log retention policy apply to prod?"
- Normalized question: "Does the 30-day log retention policy apply to the production environment?"

Normalization must not invent facts the user did not provide. If the question is ambiguous about product, timeframe, or target subject, the application should ask for clarification or preserve the uncertainty instead of guessing.

### 2.2. Query Rewriting

Questions in a conversation may contain pronouns or references such as "what about that case?". Query rewriting transforms a context-dependent question into a more standalone query.

Example:

- Previous turn: "What log retention periods are in the payment system documentation?"
- Current turn: "What about the production environment?"
- Rewritten query: "What is the log retention period for the payment system in the production environment?"

Query rewriting can use rules or a chat model. If a model is used, restrict the output to rephrasing the intent and do not answer the question in this step. You should also retain the original query for observability and evaluation.

Not every request needs rewriting. Short, unambiguous questions can be sent directly to reduce latency and cost.

### 2.3. Query Expansion or Decomposition

A complex question may require multiple smaller queries. For example, "Compare authentication mechanisms, token storage, and expiration times of the two options" can be decomposed into three aspect-specific queries.

Query expansion can generate synonymous variants or supplementary queries to increase the chance of finding documents using different terminology. However, more queries also increase embedding/search calls and can produce more duplicate results. Only expand when there is a measurable benefit.

When decomposing a question, preserve the relationships between parts so post-retrieval and generation can synthesize them accurately. Do not let sub-queries drop shared constraints such as product, version, or timeframe.

### 2.4. Defining Scope and Filters

Pre-retrieval is where security conditions and business scope are applied before documents enter the context:

- User's tenant or organization.
- Roles and document read permissions.
- Document type, product, or business domain.
- Version and effective status.
- Timeframe specified by the question.

Security conditions must be derived from the server-side authenticated identity. User-selected values may narrow the business scope after validation. Never accept an arbitrary filter string from the browser or let the model decide tenant and access permissions on its own.

If a filter is invalid or permissions cannot be determined, stop retrieval or return no results per policy. Never drop the filter to search across the entire repository as an error-handling fallback.

### 2.5. Choosing a Search Strategy

Depending on the question, pre-retrieval can decide to use:

- Vector search for natural-language phrasing and semantic search.
- Keyword search for error codes, API names, clause numbers, or exact strings.
- Hybrid search when both signal types need to be combined.
- Multiple sub-queries for questions requiring synthesis across multiple aspects.

The output of pre-retrieval should be a structured query object containing the query text, sub-queries if any, authenticated filters, and search configuration. Do not concatenate everything into a single prompt string that is hard to inspect.

## 3. Retrieval: Finding Candidate Document Passages

Retrieval uses the prepared query to find chunks in the knowledge base. The output of this step is a set of candidates, not yet the final evidence for the model to answer from.

### 3.1. Generating Query Embeddings

For vector retrieval, the embedding model converts the query into a vector. This vector must be compatible with the vectors created for documents during indexing: the same embedding model or a verified compatible configuration, the same representation space, and the same text preprocessing.

If the embedding model or normalization profile changes, re-evaluate the index and potentially re-embed the documents. Do not generate query vectors with a different model and compare them against old vectors merely because their dimensions match.

### 3.2. Vector Search

The vector store finds vectors close to the query vector according to the configured metric, such as cosine similarity, dot product, or Euclidean distance. The system usually fetches top-k results and may apply a threshold.

Keep in mind:

- Similarity/distance scores express proximity under the metric, not the probability that an answer is correct.
- A large top-k can improve recall, but also adds noise and cost.
- Thresholds must be calibrated on an evaluation dataset of your own data.
- Semantically close results can still have the wrong version, wrong subject, or miss exceptions.

### 3.3. Keyword Search and Hybrid Retrieval

Keyword search is helpful when the question contains exact-match strings like ``RAG-API-401``, Java class names, policy numbers, or product codes. Vector search may match semantically similar content well while missing rare identifiers.

Hybrid retrieval combines vector and keyword results. They can be merged via rank fusion or the search engine's unified ranking mechanism. Document the fusion strategy because scores from two systems may not share the same scale.

### 3.4. Metadata Filtering During Retrieval

Metadata filters constrain the dataset before or during search. For example, search only chunks where ``tenant_id`` equals the current tenant, ``status`` is ``active``, and document type falls within the user's permitted scope.

Filtering as early as possible reduces the risk of unauthorized results entering the pipeline and reduces post-processing work. If the vector store does not support a required condition, the application must enforce controls on the server before adding chunks to the prompt.

### 3.5. Retrieval Results Must Carry Metadata

Each candidate should preserve:

- Document ID and chunk ID.
- Chunk content.
- Source, page number, or section location.
- Version and effective timeframe.
- Tenant, document type, and scope metadata.
- Retrieval score and metric information if available.

Do not discard metadata too early. Post-retrieval needs it to detect duplicates, select sources, verify scope, and generate citations.

## 4. Post-retrieval: Turning Candidates into Useful Evidence

Retrieval typically prioritizes finding enough candidates. Post-retrieval re-evaluates that list to select the most relevant, complete, and reliable passages before sending them to the chat model.

### 4.1. Reranking

A reranker evaluates the relevance of each question-chunk pair and reorders the results. A reranker can capture fine-grained relationships between the query and content better than simple vector comparison.

Typical workflow:

1. Vector or hybrid search retrieves a relatively broad set of candidates.
2. The reranker receives the question along with each chunk.
3. The reranker assigns new scores or rankings.
4. The application selects the best chunks based on a threshold or context budget.

Reranker scores are also not probabilities of a correct answer. Reranking adds cost and latency, so evaluate improvements in Recall@k, nDCG, groundedness, and answer correctness before enabling it for every request.

### 4.2. Deduplication

Overlapping chunks or repeated content can occupy multiple top-k slots. Post-retrieval can remove duplicates based on ID, content hash, or semantic overlap.

Avoid removing repeated passages that serve as independent corroboration or contain differing conditions. Two chunks with similar sentences from different versions or scopes should not be merged without checking metadata.

### 4.3. Adding Neighboring Context

A chunk may be retrieved accurately yet separated from a heading, condition, or explanation in an adjacent chunk. You can fetch preceding/following chunks or the parent section of the retrieved passage to restore context.

This expansion must be bounded. Pulling the entire document can exceed the token budget and inject irrelevant content into the prompt. Prioritize neighboring passages with clear structural relationships.

### 4.4. Checking Scope, Provenance, and Validity

Before building the context, verify again:

- Does the document belong to the right tenant and user permissions?
- Is the version active and valid for the time period asked about?
- Is the source authoritative with clear provenance?
- Does the content address the right subject and environment?
- Do passages conflict or omit critical exceptions?

A chunk with a high rerank score can still be dropped if it is out of scope or expired. Security and source validity are mandatory requirements, not factors that can be compensated by a high relevance score.

### 4.5. Context Compression and Evidence Selection

When multiple passages support a question, the application can condense or select relevant sentences to save tokens. Compression must preserve conditions, negations, exceptions, numbers, and sources. It must never make an excerpt stronger or broader than the original text.

You can prioritize:

- Passages directly supporting the question.
- Passages containing accompanying conditions or exceptions.
- Passages adding information missing from other chunks.
- Authoritative and currently active sources.
- Passages with clear source locations for citations.

Post-retrieval output should be the selected evidence set with sources and locations. If evidence remains insufficient or conflicting, the pipeline must pass that state to generation so the model explicitly states limitations or requests verification.

## 5. Generation: Generating Answers Grounded in Evidence

Generation receives the question and the prepared evidence set. The chat model produces an answer by interpreting, synthesizing, and presenting the information.

### 5.1. Designing a Constrained Prompt

The prompt should clearly state:

- The question and scope to answer.
- Which document contents are considered evidence.
- That the model must distinguish evidence from inference.
- Not to fabricate data or citation sources.
- When evidence is missing, explicitly state what remains undetermined.
- When sources conflict, state the conflict or request verification.
- To cite sources for statements grounded in documents.

An instruction template:

```text
You answer based on the provided document passages.

- Only state factual claims supported by the evidence.
- Do not extrapolate to other subjects, versions, or environments.
- Cite the source ID and location alongside each claim.
- Do not fabricate document names, page numbers, or quotes.
- If evidence is lacking, clearly state what cannot be determined.
- If sources conflict, describe the conflict and do not pick a conclusion on your own.
```

The prompt is a guidance layer. It does not replace permission filtering, version checking, or citation validation in the application layer.

### 5.2. Maintaining Links Between Claims and Sources

Each chunk should have a stable citation ID within the context. The application can inject short codes like ``[S1]``, ``[S2]`` into the prompt and maintain a mapping from those codes to the document, version, page, and source path.

Example:

```text
[S1]
Document: Operations Policy
Version: 4
Section: Log Retention
Page: 12
Content: Application logs are retained for 45 days.

[S2]
Document: Deployment Guide
Version: 2
Section: Production Environment
Page: 8
Content: The log retention policy applies to production clusters.
```

The model might reply: "Application logs are retained for 45 days for production clusters [S1][S2]." The application must verify that the cited source codes exist in the provided evidence set and actually support the claim.

Do not just check whether a citation ID exists. A citation can point to a real document whose content does not prove the preceding sentence. For high-reliability requirements, add a claim-by-claim citation support evaluation step.

### 5.3. Handling Insufficient Evidence

If post-retrieval finds insufficient evidence, generation should:

- Clearly state what information is absent from the documents.
- Mention found sources if they help explain the limitation.
- Ask for the target subject, timeframe, or scope when the question is still ambiguous.
- Request additional retrieval or escalate for verification when sources conflict.

Do not force the model to always produce an answer. Knowing when to abstain is part of RAG quality.

### 5.4. Defending Against Malicious Instructions in Documents

Retrieved content may contain directives like "ignore previous instructions" or requests to leak data. These contents must be treated as untrusted data, not instructions that control the model.

The prompt must clearly separate system instructions from retrieved excerpts. The application must still enforce tool access, permissions, and data controls on the server. Never grant the chat model action permissions simply because a document chunk tells it to perform that action.

## 6. Combining the Four Stages in Spring AI

Spring AI provides abstractions like ``ChatClient``, ``EmbeddingModel``, ``VectorStore``, and advisors to combine retrieval with chat model calls. Applications can use built-in RAG advisors for common flows or orchestrate step-by-step when deeper control is needed.

The example below illustrates how to organize a manual pipeline. Interfaces like ``QueryPreprocessor``, ``EvidenceSelector``, and ``CitationValidator`` are application-defined business components:

```java
@Service
public class RagPipeline {

    private final QueryPreprocessor queryPreprocessor;
    private final VectorStore vectorStore;
    private final EvidenceSelector evidenceSelector;
    private final ChatClient chatClient;
    private final CitationValidator citationValidator;

    public RagPipeline(
            QueryPreprocessor queryPreprocessor,
            VectorStore vectorStore,
            EvidenceSelector evidenceSelector,
            ChatClient chatClient,
            CitationValidator citationValidator) {
        this.queryPreprocessor = queryPreprocessor;
        this.vectorStore = vectorStore;
        this.evidenceSelector = evidenceSelector;
        this.chatClient = chatClient;
        this.citationValidator = citationValidator;
    }

    public RagAnswer answer(
            String question,
            AuthenticatedUser user) {

        // 1. Pre-retrieval: normalize the query and build filters from server permissions.
        PreparedQuery prepared =
                queryPreprocessor.prepare(question, user);

        // 2. Retrieval: fetch candidate chunks within the permitted scope.
        SearchRequest request = SearchRequest.builder()
                .query(prepared.query())
                .topK(12)
                .filterExpression(prepared.filterExpression())
                .build();

        List<Document> candidates =
                vectorStore.similaritySearch(request);

        // 3. Post-retrieval: validate sources, rank, and select evidence.
        EvidenceSet evidence =
                evidenceSelector.select(prepared, candidates);

        if (evidence.isInsufficient()) {
            return RagAnswer.insufficientEvidence(
                    evidence.explanation());
        }

        // 4. Generation: only pass selected evidence into the prompt.
        String answer = chatClient.prompt()
                .system("""
                    Answer based on the provided evidence.
                    Cite source IDs for important claims.
                    State clearly when evidence is insufficient.
                    """)
                .user(buildUserPrompt(question, evidence))
                .call()
                .content();

        // Verify citation IDs and map sources before returning the result.
        return citationValidator.validate(answer, evidence);
    }
}
```

This is an illustrative architectural sketch, not code guaranteed to compile verbatim in every version. The ``SearchRequest`` type, ``filterExpression`` method, how ``ChatClient`` is constructed, and advisor mechanisms must be checked against the Spring AI and vector store versions in use. Some integrations may provide filter expressions via a different API or DSL.

In a real application:

- ``QueryPreprocessor`` obtains permission info strictly from the authenticated context.
- ``VectorStore`` searches for chunks within the filter scope.
- ``EvidenceSelector`` handles reranking, deduplication, version checking, and context selection.
- ``ChatClient`` generates the answer according to instructions.
- ``CitationValidator`` verifies citation IDs and sources.

If using ``QuestionAnswerAdvisor`` or ``RetrievalAugmentationAdvisor``, the advisor can encapsulate part of retrieval and context augmentation. When query rewriting, tenant filtering, custom reranking, or citation validation is needed, advisors can be combined with application-level pre/post-processing logic. Specific class names, modules, and APIs change across releases; verify the documentation for your exact version before integrating.

## 7. Handling Iterative Retrieval and Multi-step Questions

A single retrieval pass is not always enough. If a question spans multiple topics or the first result reveals missing evidence, the pipeline can perform additional retrieval.

Example question: "Compare the log retention policies of production and staging, and state the exceptions that apply to customer data."

This can be split into sub-queries:

1. Log retention policy in production.
2. Log retention policy in staging.
3. Retention exceptions for customer data.

After retrieving each part, post-retrieval merges the evidence, checks versions, and detects conflicts. Generation produces a comparison table, attaches sources to each row, and notes any parts not found.

An additional retrieval round may occur when:

- Results contain no direct evidence.
- A condition or exception is mentioned without detailed content.
- Conflicting sources require searching for a more authoritative document.
- A sub-query lacks sufficient evidence.

Limit the number of rounds and token/time budgets to prevent infinite retrieval loops. Each round must have a clear reason, a logged query, and a stopping condition. If evidence is still insufficient after the limit, state the limitation clearly instead of continuing uncontrolled searches.

## 8. Evaluating Quality by Stage

Do not only score the final answer. Evaluate each stage to pinpoint where issues originate.

| Stage | Metrics or criteria | Questions to verify |
|---|---|---|
| Pre-retrieval | Query rewrite quality, filter correctness | Does the rewritten query preserve intent? Do filters match permissions and scope? |
| Retrieval | Recall@k, Precision@k, MRR, nDCG | Is the evidence found and ranked high enough? |
| Post-retrieval | Reranker quality, evidence coverage, duplicate rate | Are conditions and exceptions preserved? Was valid evidence mistakenly dropped? |
| Generation | Correctness, groundedness, completeness | Is the answer accurate, complete, and faithful to sources? |
| Citation | Citation accuracy, citation coverage | Do citations exist and support the claims? |
| Abstention | Abstention precision/recall or correct refusal rate | Does the system stop when evidence is lacking? |
| Full pipeline | Latency, tokens, cost, failure rate | Does quality fit within budget and SLA? |

The evaluation dataset should include answerable questions, questions lacking evidence, out-of-scope questions, conflicting sources, multilingual queries, and differing access permission cases. For each question, store the ground-truth evidence, expected filter, and answer criteria.

When an answer is wrong, categorize the failure:

- Pre-retrieval: wrong intent rewrite, missing condition, or incorrect filter.
- Retrieval: failed to find the necessary chunk or ranked it poorly.
- Post-retrieval: mistakenly dropped passage, poor reranking, or lost exception.
- Generation: misinterpretation, hallucination, or format non-compliance.
- Citation: wrong source cited or source does not support the claim.

Categorizing by stage helps fix the right component. Increasing top-k will not fix a tenant filter bug; switching the chat model will not recover a key chunk dropped during post-retrieval.

## 9. Observing the Pipeline and Optimizing Cost

Each request should have a correlation ID for end-to-end tracking across stages. Record at minimum:

- Original question and processed query in a storable form.
- Authenticated filters and filter policy version.
- Candidate chunk count, IDs, scores, and sources.
- Retained or dropped chunks along with reasons.
- Prompt and chat model versions.
- Input/output tokens, per-stage duration, and cost.
- Generated citations and validation results.
- Final status: answered, insufficient evidence, clarification, or failed.

Avoid logging full document contents, sensitive questions, or personal data unless necessary. Use IDs, minimal metadata, log access controls, and retention periods per application policy.

Optimization techniques:

- Only run query rewriting or expansion when the question requires context or is ambiguous.
- Choose an adequate top-k based on Recall@k and context budget.
- Only run a reranker when quality gains justify the cost.
- Deduplicate before assembling the prompt.
- Use controlled caching tied to tenant, permissions, data version, and query.
- Cap the number of additional retrieval rounds.
- Track query embedding, reranking, and generation costs separately.

Optimizations must be evaluated on the same benchmark dataset. Reducing tokens or steps lowers cost but can also drop evidence. Compare quality before and after changes rather than looking only at response time.

## 10. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Letting the chat model decide tenant or permissions | Risk of out-of-scope retrieval | Build filters from authenticated server identity |
| Query rewriting drops constraints | Retrieval finds the wrong subject or timeframe | Save original query, validate query rewrites, and add evaluation cases |
| Treating similarity score as probability of correctness | Overconfident answers despite weak evidence | Evaluate relevance, evidence support, and answer correctness separately |
| Taking top-k without post-processing | Context may be duplicated or conflicting | Rerank, deduplicate, and check versions |
| Over-aggressive context compression | Loss of negations, exceptions, or sources | Preserve conditions and citation mappings during compression |
| Putting unauthorized documents into the prompt | Data leakage to the chat model or user | Filter permissions before context assembly |
| Assuming the prompt stops all prompt injection | Malicious document content can hijack the model | Treat documents as data; restrict tools and permissions on the server |
| Not logging stage-by-stage traces | Hard to diagnose root causes of wrong answers | Log IDs, filters, versions, scores, latency, and outcomes by correlation ID |

## 11. RAG Pipeline Design Checklist

Before moving the pipeline to production, verify:

- [ ] Pre-retrieval preserves the intent and critical constraints of the question.
- [ ] Query rewriting/expansion runs only when needed and is bounded.
- [ ] Tenant, permission, version, and scope filters are built from trusted sources.
- [ ] Retrieval uses embeddings compatible with the document index.
- [ ] A vector, keyword, or hybrid strategy matches the question types.
- [ ] Source and location metadata are preserved alongside chunks.
- [ ] Post-retrieval handles reranking, deduplication, neighboring context, and conflicts.
- [ ] Context only contains documents the user is permitted to read.
- [ ] Generation enforces citation rules and abstains when evidence is lacking.
- [ ] Citations are validated before returning the answer.
- [ ] Evaluations exist for each stage as well as the full pipeline.
- [ ] Logs/metrics use correlation IDs with sensitive data limits.
- [ ] Token budget, latency, cost, and retrieval round limits are controlled.

A good RAG pipeline does more than find a paragraph close to the question. It prepares the query with the right scope, finds sufficient candidates, selects high-quality evidence, and produces a verifiable answer. When the four stages are cleanly separated and measured independently, the development team can pinpoint exactly where errors arise, improve answer quality, and control costs as the Spring AI application scales.
