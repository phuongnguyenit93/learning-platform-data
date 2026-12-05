# Combining Rewrite, Multi-Query, and Reranker and Measuring Impact

A RAG query may contain extra backstory, abbreviations, inconsistent terminology, or phrasing that differs from the language in the documentation. Vector search only sees the embedding representations of the query and document chunks. As a result, a rambling question may fail to locate the right passages even when the knowledge base already holds the required information.

This hands-on lab builds an advanced three-stage pipeline. **Rewrite** clarifies the question for search. **Multi-query** generates multiple phrasings to broaden the candidate pool. **Reranker** evaluates each candidate against the question and re-orders them by likelihood of answering it. Then, we measure each stage's individual impact using a question set with ground-truth reference documents.

This lesson belongs to the `SPRING_AI_RAG` module, where the pipeline combines document ingestion, embeddings, vector stores, retrieval, context augmentation, and answer evaluation. Results must demonstrate where quality improves, how much cost and latency increase, and which configuration fits the workload.

## 1. Practice Objectives

After this lesson, learners will be able to:

- Prepare a small corpus and a query set with gold document IDs.
- Establish a retrieval baseline using only the original question.
- Use `RewriteQueryTransformer` to normalize questions before retrieval.
- Use `MultiQueryExpander` to generate multiple semantic variants.
- Merge retrieval results and deduplicate by document ID.
- Use `DecisionDocumentReranker` or an equivalent `DocumentPostProcessor` to re-rank candidates.
- Assemble the components inside Spring AI's `RetrievalAugmentationAdvisor`.
- Measure Recall@k, Precision@k, MRR, nDCG, answer quality, latency, and cost.
- Run an ablation study to identify which component drives each improvement.
- Choose a configuration based on empirical data and SLAs.

Target pipeline:

~~~mermaid
flowchart TD
    A["Original question"] --> B["RewriteQueryTransformer"]
    B --> C["MultiQueryExpander"]
    C --> D["Multiple queries"]
    D --> E["VectorStoreDocumentRetriever"]
    E --> F["DocumentJoiner"]
    F --> G["Candidate documents"]
    G --> H["DecisionDocumentReranker"]
    H --> I["Top documents"]
    I --> J["ContextualQueryAugmenter"]
    J --> K["Chat model generates answer"]
    K --> L["Evaluate quality and cost"]
~~~

Rewrite and multi-query operate before retrieval. The reranker operates after a candidate list has been collected. The three components solve three distinct problems; their evaluation results should not be collapsed into a single number.

## 2. Scenario and Test Dataset

We will build a technical support knowledge base for a RAG application. Users typically describe issues in natural language, while documentation uses technical terminology.

Create the following synthetic documents. Each document needs a stable ID for retrieval evaluation.

| ID | Topic | Core Content |
|---|---|---|
| D001 | Query rewriting | Rewrite verbose questions, strip backstory while preserving proper names, codes, dates, and conditions |
| D002 | Multi-query | Generate different phrasings to search the same intent, keeping the input query in the default list |
| D003 | Vector retrieval | `topK`, similarity threshold, and metadata filter |
| D004 | Reranking | Rank candidates by whether they contain supporting evidence to answer, not just embedding proximity |
| D005 | Retrieval evaluation | Recall@k, Precision@k, MRR, nDCG, and gold document sets |
| D006 | Latency and cost | Call counts for rewrite, expansion, embedding, reranker, and generation |
| D007 | Tenant filter | Attach tenant metadata at ingestion and apply server-side identity-derived filters at query time |
| D008 | Source citation | Store source ID, title, page, and chunk ID for attribution |

Example of creating `Document`s in Spring AI:

~~~java
static Document doc(String id, String text, String topic) {
    return Document.builder()
        .id(id)
        .text(text)
        .metadata(Map.of(
            "doc_id", id,
            "topic", topic,
            "tenant", "training"
        ))
        .build();
}

List<Document> corpus = List.of(
    doc("D001",
        "Query rewriting turns verbose or ambiguous questions into clear search queries. "
        + "The transformer must preserve codes, proper nouns, dates, negation conditions, "
        + "and user constraints.",
        "query-rewrite"),
    doc("D002",
        "Multi-query expansion generates multiple phrasings from different perspectives. "
        + "Queries target the same intent while using synonyms, domain terminology, "
        + "or symptom-based descriptions.",
        "multi-query"),
    doc("D003",
        "Vector retrieval uses embeddings to find chunks near the query. topK limits "
        + "candidate count, similarity threshold filters by score, and metadata filter restricts "
        + "the scope of authorized documents.",
        "retrieval"),
    doc("D004",
        "The reranker inspects the question and each passage, evaluates whether the passage "
        + "contains evidence to answer, and re-orders candidates. Topically similar passages "
        + "lacking answering evidence can be demoted.",
        "reranking"),
    doc("D005",
        "Recall@k measures the share of relevant documents appearing in top k. Precision@k measures "
        + "the share of top k results that are relevant. MRR measures the rank of the first "
        + "relevant document. nDCG evaluates ranking order with relevance grades.",
        "evaluation"),
    doc("D006",
        "Rewrite and expansion add chat model calls. Multi-query triggers multiple "
        + "embedding and retrieval passes. Rerankers often invoke a decision model per "
        + "candidate, so candidate count and concurrency affect latency, tokens, and cost.",
        "cost"),
    doc("D007",
        "Documents must carry tenant metadata at ingestion. At query time, the application derives "
        + "the tenant from verified server-side identity and applies a retriever filter. Never "
        + "use client-supplied tenants as access control.",
        "tenant-security"),
    doc("D008",
        "Citations must retain source ID, title, page, and chunk ID. When generating answers, "
        + "only cite sources present in retrieved context and verify citations point to "
        + "real documents.",
        "citations")
);

vectorStore.add(corpus);
~~~

This snippet uses a single `training` tenant for illustration. In a real application, tenant metadata and filters must come from verified server-side identity. Never use real customer data in public benchmark sets.

### Question Set with Gold Documents

Start with the following eight questions. For each question, record the set of document IDs sufficient to answer it. One question may have multiple gold documents.

| Query ID | Original Question | Gold Document IDs |
|---|---|---|
| Q01 | I already loaded my documents, but whenever I ask slightly wordy questions the results go off-topic. Is there a way to clarify the search query and search with multiple phrasings? | D001, D002 |
| Q02 | Are rewrite and multi-query the same technique, and at which stage should they be placed? | D001, D002 |
| Q03 | If vector search returns 10 passages, how do I pick the 5 that actually answer the question? | D003, D004 |
| Q04 | How do I know whether top 5 found the right documents instead of just topically adjacent passages? | D005 |
| Q05 | If I add rewrite, multi-query generation, and reranking, which calls drive up the cost? | D006 |
| Q06 | When a tenant A user searches, how do we avoid retrieving tenant B's chunks? | D007 |
| Q07 | How can an answer accurately cite the retrieved document and page number? | D008 |
| Q08 | How should we handle a document that shares the same topic but does not contain the answer? | D004, D005 |

Eight questions suffice to smoke-test the pipeline, but not to draw production conclusions. Expand to at least 30–50 questions, covering short queries, long queries, abbreviations, identifiers, negations, multi-part questions, and unanswerable cases.

The gold set must be verified by someone familiar with the corpus. Never treat outputs from the pipeline under test as ground-truth labels.

## 3. Preparing the Spring AI Environment

API examples in this lesson are based on Spring AI 2.1.0. Use the Spring AI BOM and starters compatible with your project's Spring Boot version.

Add the RAG module:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
~~~

The application also needs starters for your chat model, embedding model, and vector store. To try `DecisionDocumentReranker` with an Ollama decision model, add the Ollama starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
~~~

For Ollama, install version 0.40.4 or later and pull the default decision model:

~~~bash
ollama pull d1-omni:600m
~~~

The Ollama starter can auto-configure a `DecisionModel` bean. If using OpenAI Decision Model or System One, configure the corresponding provider per Spring AI Decision Models documentation. `DecisionDocumentReranker` requires a `DecisionModel`; a standard chat model does not automatically substitute for this interface.

If your environment lacks a decision model, you can substitute a `DocumentPostProcessor` using an existing cross-encoder or reranker service. Keep the contract accepting a `Query` and a `List<Document>`, returning the sorted list.

## 4. Establishing the Baseline: Original Query Only

Before adding new components, establish a reproducible baseline.

~~~java
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(10)
    .build();

Query originalQuery = new Query(
    "I already loaded my documents, but whenever I ask slightly wordy questions "
    + "the results go off-topic. Is there any way to improve this?"
);

List<Document> baselineDocuments =
    retriever.retrieve(originalQuery);
~~~

Record results per query ID:

- Ordered list of document IDs.
- Similarity scores if returned by the vector store.
- Result count.
- Retrieval duration.
- Index version and embedding profile.
- Applied metadata filter.

Do not change `topK`, threshold, embedding model, corpus, or filter between runs. If you change any of these variables, log it as a separate experiment.

The baseline answers two questions: how many gold documents does current retrieval find, and at what ranks do relevant documents appear?

## 5. Adding Rewrite with RewriteQueryTransformer

Rewriting turns a natural-language question into a clearer query for the search engine. For instance, the original question may include storytelling, emotion, or unnecessary context. The transformer must retain search-relevant conditions.

Configure `RewriteQueryTransformer`:

~~~java
ChatClient queryChatClient =
    ChatClient.builder(queryChatModel).build();

QueryTransformer rewriteTransformer =
    RewriteQueryTransformer.builder()
        .chatClientBuilder(queryChatClient.mutate())
        .build();
~~~

Spring AI recommends a low temperature, such as `0.0`, for query transformers to improve stability. Configure temperature on your application's chat model provider.

Run rewrite:

~~~java
Query rewrittenQuery =
    rewriteTransformer.transform(originalQuery);

List<Document> rewriteDocuments =
    retriever.retrieve(rewrittenQuery);
~~~

During testing, inspect rewritten queries using the synthetic dataset. For example:

~~~text
Original question:
I already loaded my documents, but whenever I ask slightly wordy questions the results go off-topic.
Is there any way to improve this?

Expected rewritten query:
How to improve vector retrieval quality when queries are verbose or ambiguous
and relevant documents do not appear in results.
~~~

Do not ask the rewriter to guess causes the user never provided. The transformer must preserve proper names, contract codes, versions, dates, quantities, negations, and scope constraints. A shorter rewrite that drops codes or conditions can make retrieval worse.

### Comparing Rewrite Against the Original Question

For each query, record:

- Original query ID.
- Rewritten query text in permitted benchmark environments.
- Whether entities and constraints were preserved.
- Recall@k and MRR before/after rewrite.
- Rewrite latency and token usage.

If production receives sensitive questions, never write raw queries into logs or traces. Use synthetic data for the lab, and use request references with sanitized telemetry in operations.

## 6. Adding Multi-Query with MultiQueryExpander

A single rewrite typically yields one clean phrasing. Multi-query produces multiple phrasings from different perspectives to improve the chance of matching documents that use different terminology.

For example, for the off-topic retrieval question, variants could be:

- Optimizing query embeddings when users write verbose queries.
- Improving vector search recall for ambiguous questions.
- Normalizing queries before searching RAG documentation.
- Why does semantic search return chunks lacking answering evidence?

Configuration:

~~~java
QueryExpander multiQueryExpander =
    MultiQueryExpander.builder()
        .chatClientBuilder(queryChatClient.mutate())
        .numberOfQueries(3)
        .build();

List<Query> expandedQueries =
    multiQueryExpander.expand(rewrittenQuery);
~~~

By default, `MultiQueryExpander` includes the input query in the returned list. You can disable this via `.includeOriginal(false)`. When counting retrieval passes, record the actual number of elements returned by your version, as query count directly drives embedding and vector store calls.

Do not generate mere paraphrases of three identical sentences. Steer expansion to cover synonyms, technical terms, symptoms, goal-oriented phrasings, and facets of multi-part questions. Avoid turning a single question into sub-queries with a different intent.

### Running Retrieval per Query

Spring AI can execute retrieval for expanded queries in parallel inside `RetrievalAugmentationAdvisor`. To inspect individual branches during evaluation, you can invoke the retriever directly:

~~~java
DocumentRetriever multiQueryRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(3)
        .build();

Map<Query, List<List<Document>>> documentsForQuery =
    new LinkedHashMap<>();

for (Query query : expandedQueries) {
    List<Document> documents = multiQueryRetriever.retrieve(query);
    documentsForQuery.put(query, List.of(documents));
}
~~~

The baseline retriever earlier fetched top 10 for one query. In multi-query, lower `topK` per branch to 3 so total candidates do not explode; re-evaluate this value on the gold set.

`DocumentJoiner` accepts a map of queries to per-retriever result lists. In this lab each query uses one vector retriever, so each map value holds a single `Document` list.

## 7. Merging Multi-Query Results

A document may appear across multiple branches. Results must be merged so the same chunk is not injected repeatedly into the context.

Use `ConcatenationDocumentJoiner`:

~~~java
DocumentJoiner documentJoiner =
    new ConcatenationDocumentJoiner();

List<Document> candidates =
    documentJoiner.join(documentsForQuery);
~~~

`ConcatenationDocumentJoiner` deduplicates by document ID, keeping the first occurrence and preserving the document's score. This is a straightforward starting point.

Important note: scores across different queries may not be calibrated on the same scale. If the application needs stable cross-branch rank fusion, evaluate a custom `DocumentJoiner` implementing Reciprocal Rank Fusion (RRF).

A common RRF formula:

\[
RRF(d) = \sum_{q \in Q} \frac{1}{k_0 + rank_q(d)}
\]

Where `rank_q(d)` is the rank of document `d` in query `q`'s results, and `k0` is a smoothing constant that dampens top-rank dominance. The `k0` parameter should be tuned on the gold set. RRF fuses by rank rather than summing uncalibrated similarity scores.

Spring AI provides the `DocumentJoiner` interface to replace the default joiner. Do not assume `ConcatenationDocumentJoiner` performs RRF.

Record after the join step:

- Total candidate count before deduplication.
- Unique document ID count.
- Number of queries contributing hits.
- Number of gold documents found.
- Rank/score of each document per branch if deeper analysis is needed.

## 8. Adding the Reranker

Vector search gathers a broad candidate set. A reranker reads the question alongside each passage to judge which passages can actually answer it. A passage on the same topic without answering evidence may rank high by embedding similarity; a reranker helps demote it.

With Spring AI 2.1.0, you can use `DecisionDocumentReranker`:

~~~java
DocumentPostProcessor reranker =
    DecisionDocumentReranker.builder(decisionModel)
        .topK(5)
        .concurrency(4)
        .build();
~~~

Run on the joined candidates:

~~~java
List<Document> rerankedDocuments =
    reranker.process(originalQuery, candidates);
~~~

In a modular RAG pipeline, the post-processor evaluates against the original user question. Rewriting improves search; it does not alter the user intent that the final answer must satisfy.

`DecisionDocumentReranker` evaluates each document with a decision model. Passing 20 candidates can trigger 20 evaluations, executed concurrently up to the concurrency limit. In this lab, gather around 10 candidates and retain the top 5 to control cost.

Documents left unscored due to timeouts, errors, or refusals are kept behind scored documents; they are not treated as having score `0`. Monitor warnings and the unscored candidate rate to determine whether results are complete.

### Tailoring the Rerank Question to the Domain

The default question asks whether the passage can answer the query. For a specific business domain, you can instruct the reranker to evaluate more strictly, for instance:

- Does the passage contain the policy condition being asked about?
- Does the passage describe steps to resolve this error?
- Does the passage provide evidence for a conclusion, or merely mention the same topic?

The rerank question must focus solely on evidence inside the passage. Never ask the decision model to draw on external knowledge outside the passage.

### Inspecting Rerank Scores

`DecisionDocumentReranker` writes scores into metadata under `DecisionDocumentReranker.SCORE_METADATA_KEY` (`decision.rerank.score` in documentation). You can record document IDs and scores in benchmarks to analyze ranking order. Never log full document contents.

## 9. Combining All Three Components in RetrievalAugmentationAdvisor

Once you understand each stage, compose them into a single advisor for the RAG pipeline.

~~~java
@Bean
Advisor advancedRagAdvisor(
        VectorStore vectorStore,
        ChatModel queryChatModel,
        DecisionModel decisionModel,
        TaskExecutor retrievalTaskExecutor) {

    ChatClient queryChatClient =
        ChatClient.builder(queryChatModel).build();

    QueryTransformer rewrite =
        RewriteQueryTransformer.builder()
            .chatClientBuilder(queryChatClient.mutate())
            .build();

    QueryExpander expander =
        MultiQueryExpander.builder()
            .chatClientBuilder(queryChatClient.mutate())
            .numberOfQueries(3)
            .build();

    DocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(3)
            .build();

    DocumentPostProcessor reranker =
        DecisionDocumentReranker.builder(decisionModel)
            .topK(5)
            .concurrency(4)
            .build();

    return RetrievalAugmentationAdvisor.builder()
        .queryTransformers(rewrite)
        .queryExpander(expander)
        .documentRetriever(retriever)
        .documentJoiner(new ConcatenationDocumentJoiner())
        .documentPostProcessors(reranker)
        .taskExecutor(retrievalTaskExecutor)
        .build();
}
~~~

In this example, `queryChatModel` handles rewriting and expansion. Configure this model with a low temperature. The answer-generation model can be a separate bean used by the endpoint's `ChatClient`.

`topK(3)` sets the candidate count per expanded query. If the expander returns four queries, the maximum raw candidate count is 12 before join deduplication. `DecisionDocumentReranker.topK(5)` sets how many documents are kept after scoring and sorting; it does not cap how many candidates are sent for evaluation. Therefore, cap per-branch `topK` and monitor candidate count to control decision calls.

Create a bounded executor to control parallel retrieval branches:

~~~java
@Bean
ThreadPoolTaskExecutor retrievalTaskExecutor() {
    ThreadPoolTaskExecutor executor =
        new ThreadPoolTaskExecutor();

    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(32);
    executor.setThreadNamePrefix("rag-retrieval-");
    return executor;
}
~~~

Spring manages the `ThreadPoolTaskExecutor` lifecycle when declared as a bean. The worker and queue values above are lab settings; production sizing must account for vector store quotas, latency targets, tenant counts, and concurrency.

Use the advisor in `ChatClient`:

~~~java
String answer = ChatClient.builder(answerChatModel)
    .build()
    .prompt()
    .advisors(advancedRagAdvisor)
    .user(question)
    .call()
    .content();
~~~

By default, `ContextualQueryAugmenter` prevents the model from answering when retrieved context is empty; this avoids hallucinated answers when evidence is absent. Enable `allowEmptyContext(true)` only if the application has an explicit policy for that case.

If the retriever uses a tenant filter, derive the tenant from the server-side security context. Never extract tenant identifiers from the question, prompt, or client-supplied variables.

## 10. Observing the Pipeline per Stage

To measure impact, collect telemetry at every stage. Do not log only total endpoint duration.

| Stage | Fields to Record |
|---|---|
| Rewrite | Duration, token usage, outcome, rewrite version |
| Expansion | Duration, generated query count, outcome |
| Retrieval | Query count, per-branch duration, candidate count |
| Join | Input count, unique document count |
| Rerank | Candidate count, scored count, timeout/failure count, duration |
| Generation | Input/output tokens, duration, outcome |
| End-to-end | Total latency, request ID, config version |

With real user data, never write raw questions, rewritten queries, prompts, completions, or document text to logs/traces. Use query IDs in the synthetic benchmark to correlate results.

Useful metrics:

- `rag_rewrite_latency`
- `rag_expansion_latency`
- `rag_expanded_query_count`
- `rag_retrieval_latency`
- `rag_retrieval_candidate_count`
- `rag_join_unique_count`
- `rag_rerank_latency`
- `rag_rerank_candidate_count`
- `rag_rerank_unscored_count`
- `rag_generation_latency`
- `rag_total_latency`
- `rag_input_tokens`
- `rag_output_tokens`
- `rag_estimated_cost`

Use histograms for latency, counters for errors and retries, and gauges for queue/concurrency. Avoid high-cardinality metric labels such as user IDs, raw queries, or document IDs.

## 11. Evaluating Retrieval with Gold Document IDs

A good answer starts with finding the right evidence. Use the gold document set to evaluate retrieval independently of generation.

For query `q`, let:

- `Gq`: set of relevant document IDs confirmed by evaluators.
- `Rk`: list of top `k` document IDs returned by the system.
- `rank(d)`: 1-based position of the first relevant document in the list.

### Recall@k

\[
Recall@k = \frac{|G_q \cap R_k|}{|G_q|}
\]

Recall measures the proportion of relevant documents found. Multi-query is commonly added to improve the chance of capturing complete evidence.

### Precision@k

\[
Precision@k = \frac{|G_q \cap R_k|}{k}
\]

Precision measures the proportion of top `k` results that are genuinely relevant. A reranker is typically expected to improve precision at the top of the list.

### Mean Reciprocal Rank (MRR)

\[
RR_q = \frac{1}{rank(\text{relevant first document})}
\]

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR_q
\]

MRR reflects the position of the first relevant document. If no relevant document is found, reciprocal rank is 0.

### nDCG@k

For binary relevance, DCG is computed as:

\[
DCG@k = \sum_{i=1}^{k}
\frac{rel_i}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

nDCG evaluates ranking order and rewards placing relevant documents higher in the list. When documents have graded relevance levels, use graded relevance instead of binary labels.

### Choosing the Metric That Matches Your Goal

| Goal | Primary Metric |
|---|---|
| Find complete evidence for multi-part questions | Recall@k |
| Keep top context low-noise | Precision@k |
| Place at least one strong piece of evidence near the top | MRR |
| Evaluate ordering across multiple relevant documents | nDCG@k |
| Measure whether at least one gold doc was found | HitRate@k |

Do not draw conclusions from a single metric. For instance, recall can rise while precision drops sharply if expansion introduces many irrelevant candidates.

## 12. Code for Computing Recall@k, Precision@k, MRR, and nDCG

The snippet below is a simple evaluator for the synthetic dataset. It takes a ranked list of `Document`s and gold IDs.

~~~java
public record RetrievalMetrics(
    double recallAtK,
    double precisionAtK,
    double reciprocalRank,
    double ndcgAtK
) {}

public RetrievalMetrics evaluate(
        List<Document> rankedDocuments,
        Set<String> goldDocumentIds,
        int k) {

    if (goldDocumentIds.isEmpty() || k <= 0) {
        throw new IllegalArgumentException(
            "Gold set and k must be valid"
        );
    }

    List<Document> topK = rankedDocuments.stream()
        .limit(k)
        .toList();

    long hits = topK.stream()
        .filter(document -> goldDocumentIds.contains(document.getId()))
        .count();

    double recall = hits / (double) goldDocumentIds.size();
    double precision = hits / (double) k;

    double reciprocalRank = 0.0;
    double dcg = 0.0;

    for (int i = 0; i < topK.size(); i++) {
        String documentId = topK.get(i).getId();
        boolean relevant = goldDocumentIds.contains(documentId);

        if (relevant && reciprocalRank == 0.0) {
            reciprocalRank = 1.0 / (i + 1);
        }

        if (relevant) {
            dcg += 1.0 / (Math.log(i + 2) / Math.log(2));
        }
    }

    int idealRelevant = Math.min(k, goldDocumentIds.size());
    double idcg = 0.0;

    for (int i = 0; i < idealRelevant; i++) {
        idcg += 1.0 / (Math.log(i + 2) / Math.log(2));
    }

    double ndcg = idcg == 0.0 ? 0.0 : dcg / idcg;

    return new RetrievalMetrics(
        recall,
        precision,
        reciprocalRank,
        ndcg
    );
}
~~~

This is a binary evaluator: documents in the gold set receive relevance `1`, and others receive `0`. For benchmarks with relevance levels, replace `Set<String>` with a map from document ID to relevance grade.

When running the entire gold set, compute metrics per query and take the macro average. Keep per-query results to spot regressions where one question group improves while another degrades.

The evaluator above targets queries with relevant documents. Maintain a separate evaluation set for questions without corpus evidence; measure proper abstention rate, ungrounded answer rate, and false document hits. Never include queries with an empty gold set in the Recall@k denominator.

## 13. Running an Ablation Study: Isolating Each Component's Impact

Run four configurations over the same corpus and gold set.

| Experiment | Rewrite | Multi-query | Reranker | Purpose |
|---|---:|---:|---:|---|
| A — Baseline | No | No | No | Baseline reference |
| B — Rewrite | Yes | No | No | Measure query normalization impact |
| C — Expand | Yes | Yes | No | Measure candidate recall gain |
| D — Full pipeline | Yes | Yes | Yes | Measure post-join reranking impact |

Across every experiment, hold these variables constant:

- Corpus snapshot and source versions.
- Embedding model/revision.
- Vector index, metric, and metadata filter.
- Retriever `topK`.
- Query set and gold labels.
- Answer model, prompt, and generation settings.
- Execution timing window and benchmark infrastructure.
- Deduplication rules and metric calculation.

When comparing C against D, reuse the exact candidate set from C and vary only the reranking step. That way, differences reflect reranker impact rather than retrieval drift.

### Sample Results Table

| Experiment | Recall@10 | Precision@5 | MRR | nDCG@5 | p95 latency | Cost/query |
|---|---:|---:|---:|---:|---:|---:|
| A — Baseline | Record result | Record result | Record result | Record result | Record result | Record result |
| B — Rewrite | Record result | Record result | Record result | Record result | Record result | Record result |
| C — Expand | Record result | Record result | Record result | Record result | Record result | Record result |
| D — Full pipeline | Record result | Record result | Record result | Record result | Record result | Record result |

Do not enter fabricated numbers in your report. Record only measured values, run counts, and variance intervals if available.

## 14. Measuring Answer Quality After Retrieval

Retrieval metrics alone do not prove answers improved. After each configuration, run generation with the same answer model and prompt. Evaluate:

| Criterion | Evaluation Question |
|---|---|
| Correctness | Does the answer match the reference documentation? |
| Faithfulness | Is every claim supported by the retrieved context? |
| Completeness | Are any critical points or conditions omitted? |
| Citation accuracy | Do citations point to the right source and supporting passage? |
| Abstention | When evidence is missing, does the system clearly state there is insufficient information? |

You can use a 0–2 scale:

- `0`: Incorrect, unsupported, or wrong citation.
- `1`: Partially correct, missing details or incomplete citations.
- `2`: Correct, complete, and backed by valid evidence/citations.

Reviewers should inspect the question, gold answer, retrieved document IDs, context content, and final answer. If using LLM-as-a-judge, calibrate against human samples and apply the same rubric across all experiments.

Pay special attention to questions without gold documents. A strong pipeline must know how to abstain when context is insufficient rather than merely maximizing returned document counts.

## 15. Measuring Latency and Cost

These three components increase model and retrieval calls. Measure per-stage cost to see where overhead comes from.

| Component | Additional Work | Potential Cost Increase |
|---|---|---|
| Rewrite | One chat model call to rewrite the query | Input/output tokens and latency |
| Multi-query | One chat model call to generate variants | Expansion tokens |
| Retrieval | One embedding/search pass per expanded query | Embedding requests, vector DB load |
| Join | Merging and deduplication | CPU and memory |
| Reranker | Evaluating each candidate | Decision calls, concurrency, and latency |
| Generation | Generating the answer from final context | Chat tokens |

An estimation model:

\[
Cost_{query} =
Cost_{rewrite} +
Cost_{expansion} +
Cost_{embedding} +
Cost_{vectorSearch} +
Cost_{rerank} +
Cost_{generation}
\]

The actual query count depends on the list returned by the expander. The reranker evaluates each candidate, so 12 candidates can trigger 12 decision calls. Cap candidate count before reranking and set explicit concurrency and timeout limits.

### Measuring Latency

Record separately:

- Rewrite latency.
- Expansion latency.
- Per-branch retrieval latency.
- Join latency.
- Rerank latency.
- Generation latency.
- End-to-end latency.

Retrieval branches can execute in parallel, so total retrieval stage latency tracks the slowest branch plus queue/scheduling overhead rather than the sum of all branches. The reranker has bounded concurrency, so its latency depends on candidate count and per-decision call duration.

Report p50, p95, and p99. A low average can hide very slow requests caused by provider throttling or an overloaded decision model.

## 16. Controlling Benchmark Reproducibility

LLMs can generate slightly different queries across runs. A reranker is also model-based, so scores can fluctuate.

For fair benchmarks:

1. Configure low temperature for rewrite and expansion.
2. Pin model/revisions and prompt templates.
3. Save rewritten and expanded queries inside the synthetic benchmark dataset.
4. Reuse the exact same query list across retrieval comparison runs.
5. Use the same corpus snapshot and index version.
6. Run multiple trials when stochasticity is non-trivial.
7. Report mean and dispersion, not just the best run.
8. If caching rewrite/expansion outputs, apply identical cache rules across related runs.

Separate two experiment modes:

- **Retrieval replay:** fix rewritten/expanded queries to measure the retriever, joiner, and reranker.
- **End-to-end:** let models rewrite/expand per request to measure real-world pipeline quality and cost.

Without separating these two modes, it is hard to tell whether quality shifts came from query generation or vector retrieval.

## 17. Controlling Risks in Query Rewriting and Expansion

A query transformer can inadvertently alter user intent. Multi-query can generate variants that are broader or narrower than the original question.

Mandatory checks:

- Preserve person names, product codes, contract numbers, versions, and timestamps.
- Preserve negations, exclusion clauses, and numeric constraints.
- Do not turn a question into an assertion.
- Do not inject unverified causes.
- Do not drop tenant, permission, or document scope constraints.
- Cap the number of expanded queries to control cost.
- Deduplicate identical or near-duplicate queries if using a custom expander.
- Never log sensitive raw queries in logs or traces.

In production, metadata filters must be enforced in the retriever from verified tenant/ACL context. Every multi-query branch must use the exact same filter. Never allow an expanded branch to bypass filters and access out-of-scope documents.

## 18. Choosing the Right Joiner

`ConcatenationDocumentJoiner` is a good starting point because it is simple and deduplicates by ID. However, scores across branches are not necessarily calibrated on the same distribution.

Use concatenation when:

- Retriever scores share identical semantics.
- You only need simple deduplication and ordering.
- The corpus is small and results are manually inspected.

Consider RRF or a custom joiner when:

- Each query retrieves a different group of documents.
- Scores across branches cannot be compared directly.
- Documents appearing across multiple branches should be boosted by rank consensus.
- You need to combine vector search with keyword/BM25 or multiple sources.

Evaluate the joiner on the same query list and retrieved results. Do not swap the joiner at the same time as the reranker if you want to isolate reranking impact.

## 19. Defining Configuration Selection Criteria

The full pipeline is not always the best configuration. Choose based on SLAs and quality targets.

Example criteria:

- Recall@10 is no lower than baseline.
- nDCG@5 or MRR improves on difficult query groups.
- Citation accuracy does not regress.
- p95 latency stays within SLA.
- Cost/query stays within budget.
- Entity-corruption rate during rewrite remains below a defined threshold.
- Rerank timeout/failure rate stays low.
- Zero cross-tenant access occurs.
- Fallback to baseline retrieval exists when an auxiliary component fails.

You can select configurations by query type. Short, clear queries can run on the baseline; verbose, jargon-heavy, or multi-faceted queries trigger rewrite and multi-query; the reranker runs only when candidate count and difficulty warrant it. Routing rules must be benchmarked to avoid adding complexity without benefit.

## 20. Step-by-Step Hands-On Guide

Follow this sequence in a test environment.

### Part A — Preparation

1. Configure Spring AI 2.1.0 and `spring-ai-rag`.
2. Configure a `ChatModel` for rewrite/expansion and an answer generation model.
3. Configure `VectorStore` and `EmbeddingModel`.
4. Configure `DecisionModel` for the reranker.
5. Ingest the eight synthetic documents `D001`–`D008`.
6. Create the gold query set `Q01`–`Q08`.
7. Verify every document has a stable ID and required metadata.
8. Record model, embedding profile, index version, and `topK`.

### Part B — Baseline and Rewrite

9. Run the baseline with the original question.
10. Record top 10 document IDs and scores.
11. Run `RewriteQueryTransformer`.
12. Verify the rewrite preserves intent, codes, and constraints.
13. Run retrieval with the rewritten query.
14. Compute Recall@10, MRR, and nDCG@10.
15. Compare against the baseline per query.

### Part C — Multi-Query and Join

16. Configure `MultiQueryExpander` with `numberOfQueries(3)`.
17. Save the exact list of generated queries.
18. Run the retriever for each query.
19. Merge results using `ConcatenationDocumentJoiner`.
20. Record candidate count before and after deduplication.
21. Compute Recall@10 on the joined candidate set.
22. Identify which queries surfaced new gold documents.
23. Record added retrieval latency and embedding usage.

### Part D — Rerank and Generation

24. Configure `DecisionDocumentReranker` with `topK` 5.
25. Rerank the same candidate set from Part C.
26. Record rank order before/after rerank and decision scores.
27. Compute Precision@5, MRR, and nDCG@5.
28. Run generation with the top 5 context.
29. Evaluate correctness, faithfulness, completeness, and citation accuracy.
30. Test empty-context or no-gold-evidence cases.

### Part E — Reporting

31. Run all four experiments A/B/C/D across the entire gold set.
32. Compute macro averages and per-query metrics.
33. Measure p50/p95 latency and cost/query.
34. Record expanded query counts, candidate counts, and reranker calls.
35. Identify which query groups improved and which degraded.
36. Select the configuration meeting quality targets, SLAs, and budget.
37. Document the chosen configuration alongside measured evidence.
38. Re-run benchmarks whenever prompts, models, or indexes change.

## 21. Results Report Template

Use the template below to record results. Populate every field with actual measured values.

~~~text
Experiment:
Corpus snapshot:
Gold set version:
Spring AI version:
Chat model + revision:
Embedding model + revision:
Decision model + revision:
Vector index version:
Retriever topK:
Expanded query count:
Joined candidate count:
Reranker topK:

Retrieval metrics:
  Recall@10:
  Precision@5:
  MRR:
  nDCG@5:

Answer metrics:
  Correctness:
  Faithfulness:
  Completeness:
  Citation accuracy:
  Abstention quality:

Performance:
  Rewrite p95:
  Expansion p95:
  Retrieval p95:
  Rerank p95:
  Generation p95:
  End-to-end p95:

Cost:
  Rewrite tokens:
  Expansion tokens:
  Embedding usage:
  Reranker calls:
  Generation tokens:
  Estimated cost/query:

Decision:
  Selected configuration:
  Rationale:
  Trade-off:
  Query groups to monitor:
~~~

When comparing runs, state both absolute and relative changes—for example, how many percentage points Recall@10 gained, how many milliseconds p95 latency increased, and how cost/query changed. Avoid relative percentages when the baseline is 0.

## 22. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Rewrite drops codes or proper nouns | Rewrite prompt is too permissive | Enforce entity preservation and test code-heavy queries |
| Multi-query returns near-identical variants | Expansion prompt lacks diversity | Request distinct perspectives and deduplicate |
| Recall rises while precision drops | Candidate pool is too broad | Tune `topK`, threshold, and reranker |
| Reranker is slow | Too many candidates or low concurrency | Cap candidates before rerank, tune concurrency |
| Reranker leaves some docs unscored | Timeout, refusal, or decision model error | Log unscored count, inspect warnings, and review retry policy |
| Results vary across runs | Stochastic model or shifting alias | Lower temperature, pin revision, save expanded queries |
| Answers worsen despite higher retrieval metrics | Context too long or weak prompt | Inspect final context, token budget, and generation |
| Multi-query leaks documents from another tenant | Filter not applied across every branch | Enforce server-side filter inside the retriever |
| Joiner drops important documents | ID collision or uncalibrated scores | Verify IDs, use a custom joiner/RRF |
| Cost rises without quality gains | Expansion/rerank running on easy queries | Route by query difficulty and measure cost per group |

## 23. Extension Variants

After completing the core pipeline, test each variant independently:

- Compare rewriting before expansion against expanding the original query.
- Compare 2, 3, and 5 query variants.
- Compare concatenation against a custom RRF joiner.
- Compare the decision reranker against a cross-encoder reranker.
- Compare retrieval `topK` of 5, 10, and 20 before reranking.
- Compare rerank top 3, 5, and 8.
- Test running rewrite/expansion on a smaller model versus a larger model.
- Test routing that activates multi-query only for long queries or multi-entity queries.
- Measure Vietnamese queries separately from mixed English/technical-term queries.
- Evaluate the impact of query rewriting on identifiers and exact-match keywords.

Change only one group of parameters per variant. Changing the model, `topK`, joiner, and prompt simultaneously makes it impossible to isolate what caused the change.

## 24. Lab Completion Checklist

- [ ] Have a synthetic corpus with stable document IDs.
- [ ] Have a gold query set with human-verified labels.
- [ ] Have a saved retrieval baseline.
- [ ] Rewrite uses low temperature and preserves entities/constraints.
- [ ] Multi-query produces genuinely distinct phrasings.
- [ ] Recorded the actual number of queries returned by the expander.
- [ ] Every query branch applies the same tenant/ACL filter.
- [ ] `DocumentJoiner` deduplicates properly by document ID.
- [ ] Checked score semantics when merging multiple branches.
- [ ] Reranker evaluates candidates against the original question.
- [ ] Candidate count and reranker concurrency are bounded.
- [ ] Recorded unscored count and reranker failures.
- [ ] Computed Recall@k, Precision@k, MRR, and nDCG.
- [ ] Evaluated correctness, faithfulness, and citation accuracy.
- [ ] Measured p50/p95 latency per stage.
- [ ] Estimated cost/query and model call counts.
- [ ] Completed ablation across baseline, rewrite, multi-query, and full pipeline.
- [ ] Produced a trade-off report on quality, latency, and cost.
- [ ] Tested queries with no supporting documents.
- [ ] No sensitive data logged into logs or traces.
- [ ] Defined selection criteria and fallback when auxiliary components fail.

The lab is complete when you can explain with numbers which component improved recall, which improved top-rank ordering, and which increased latency and cost. An advanced pipeline should only be promoted into `SPRING_AI_RAG` when it improves the target query groups while preserving data security and meeting SLAs.

## 25. References

- Spring AI Reference — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI Reference — Decision Models: https://docs.spring.io/spring-ai/reference/api/decision.html
- Spring AI Reference — Vector Databases: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI API — RetrievalAugmentationAdvisor.Builder: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.Builder.html
- Spring AI API — MultiQueryExpander: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html
- Spring AI API — RewriteQueryTransformer: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/RewriteQueryTransformer.html
- Spring AI API — DocumentPostProcessor: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html
- Spring Blog — Spring AI Modular RAG and TypeSafe Jev: Retrieve More, Keep Only What Answers: https://spring.io/blog/2026/10/02/spring-ai-modular-rag-typesafe-jev/
