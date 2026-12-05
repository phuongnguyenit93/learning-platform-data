# Reranking Results and Distinguishing It from Generating Embeddings

In RAG, vector search often finds passages covering the same topic as the question, yet ordering by embedding distance does not necessarily reflect which passage answers the question best. One passage might contain many similar words and concepts while lacking the required evidence; another might use different wording while stating the exact condition or answer.

Reranking handles the ranking step after retrieval: it takes the question and a list of candidate documents, evaluates each candidate's relevance to the question, and reorders them before passing context into the LLM. Embeddings and reranking serve different roles. An embedding model generates vectors to locate candidates across a large dataset; a reranker inspects the retrieved candidates more deeply and decides the final order.

With `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, these two steps form a two-stage retrieval pipeline: the vector store prioritizes coverage and speed, while the reranker prioritizes suitability for the question. Reranking does not generate new embeddings, modify stored vectors, or recover a document missed by the initial retrieval step.

## 1. Why rerank after vector search?

Suppose a user asks: "What are the eligibility conditions for a customer to receive a refund after paying with an e-wallet?" Vector search might return:

| Candidate | Summary of Content | Topical Proximity |
|---|---|---|
| A | Guide to paying with an e-wallet | High |
| B | 30-day refund policy and applicable conditions | Fairly high |
| C | How to link an e-wallet to a bank account | High |
| D | Dispute workflow for double-charged transactions | Medium |

If ranked purely by embedding similarity, A or C may rank ahead of B because they contain many words close to "payment" and "e-wallet." Yet B is the one likely containing direct evidence to answer the question. A reranker evaluates the relationship between the entire question and each passage, then promotes B to the top.

Reranking is especially useful when:

- The query is long or contains multiple conditions; documents only touch on part of the topic.
- Multiple documents share similar vocabulary but differ in intent or applicability conditions.
- Passages containing direct evidence must be prioritized over passages merely discussing the same domain.
- Retrieval combines vector, full-text, or multiple sources and needs a single unified final ordering.
- The LLM context window is limited, so only a handful of top passages fit into the prompt.

Reranking is not mandatory for every query. If vector search already meets quality and latency targets, adding a reranker may only increase cost and response time.

## 2. Distinguishing EmbeddingModel from a reranker

Both components process text, but they differ in inputs, outputs, and goals.

| Criterion | Embedding model | Reranker |
|---|---|---|
| Goal | Represent text as a vector in an embedding space | Evaluate how well a document fits a specific query |
| Indexing input | Document content | Not required during ingestion |
| Query-time input | Query text to generate query vector | Query and each candidate document |
| Output | Numeric vector of fixed dimension | Relevance score, decision label, or rank |
| When used | Ingestion and candidate search step | Post-retrieval, before context assembly |
| Long-term stored data | Document embeddings in the vector store | Usually no reranking vectors stored; scores may be logged for observability |
| Primary cost | Vectorizing documents and queries | Scoring each candidate, typically heavier compute than a vector comparison |

### 2.1. Embeddings are representations; similarity is candidate search

An embedding model encodes text into vectors. Document embeddings are typically generated once at ingestion; query embeddings are generated when a user searches. The vector store compares the query vector against document vectors using cosine, dot product, or the configured metric to find the top K candidates.

```text
Document text ──EmbeddingModel──> document vector ──> vector index
Query text    ──EmbeddingModel──> query vector
query vector + vector index ──similarity search──> candidate documents
```

An embedding model does not directly answer "does this passage provide enough evidence to answer the query?" It builds representations for large-scale semantic comparison. Vector distance is a useful retrieval signal, not the final verdict on answerability.

### 2.2. Rerankers evaluate query-document pairs

A reranker takes the query alongside candidate content and produces a relevance score or decision. A common architecture is the cross-encoder: query and passage are fed into the model together so it can attend to interactions between both texts. This typically evaluates the query-document relationship more deeply than a bi-encoder, but requires running inference per candidate, making it costlier.

Spring AI 2.1.0 includes `DecisionDocumentReranker`, which uses `DecisionModel` to ask a yes/no question for each document: whether the passage can answer the query. This is a decision-model-based reranker; do not confuse it with an `EmbeddingModel` or assume all rerankers share the same cross-encoder architecture.

```text
Query + Candidate A ──Reranker──> relevance score A
Query + Candidate B ──Reranker──> relevance score B
Query + Candidate C ──Reranker──> relevance score C
                                      │
                                      ▼
                              sort by relevance
                                      │
                                      ▼
                                final top K
```

### 2.3. Reranking does not replace embeddings

If you skip embedding retrieval and run a reranker across the entire document repository, the application must score every document per query. Cost grows linearly with dataset size and is usually impractical for large corpora.

If you skip reranking, the application can still search via embeddings, but the top K ordering reflects only the vector store's similarity metric. A two-stage architecture combines the strengths of both:

- Embedding retrieval scans a large corpus to produce a candidate set with strong recall.
- Reranking reorders the candidate set by how well passages answer the question.
- The application places only the final selected passages into the LLM context.

## 3. Two-stage pipeline: retrieve broad, rerank narrow, generate concise

A common setup fetches many candidates in stage one, then uses a reranker to keep fewer documents:

```mermaid
flowchart TD
    A[User query] --> B[EmbeddingModel generates query vector]
    B --> C[VectorStore similarity search]
    C --> D[Candidate set: top 30]
    D --> E[DecisionModel / reranker]
    E --> F[Score query-document]
    F --> G[Sort and keep top 5]
    G --> H[ContextualQueryAugmenter]
    H --> I[ChatModel generates answer]
```

Numbers like 30 and 5 are purely examples. Choose candidate count and final top K based on chunk size, latency, reranker cost, context window, and retrieval quality on real data.

| Parameter | Role | Starting baseline to benchmark |
|---|---|---:|
| Candidate `topK` | Number of documents passed to the reranker | 20–50 |
| Similarity threshold | Drops overly distant candidates at retrieval stage | Based on model and metric score distribution |
| Reranker `topK` | Number of documents retained after ranking | 3–8 |
| Reranker concurrency | Number of concurrent evaluations | Start at 4 when using `DecisionDocumentReranker` |
| Reranker timeout | Maximum wait time for evaluation | Per query SLA |

Do not set candidate `topK` too low solely to cut reranking costs. If the document containing the answer never enters the candidate set, the reranker cannot recover it. First ensure the retrieval stage achieves adequate Recall@K.

## 4. Reranking in Spring AI 2.1.0

Spring AI places reranking in the post-retrieval phase through the `DocumentPostProcessor` interface. This interface accepts a `Query` and a list of `Document` objects, returning the processed list. It serves as the extension point for ranking, filtering, or compressing documents before passing them to the LLM.

Spring AI 2.1.0 GA includes `DecisionDocumentReranker`, which uses `DecisionModel` to evaluate each candidate. Three `DecisionModel` providers supported by Spring AI 2.1.0 are:

- `OpenAiDecisionModel`, using the OpenAI Decisions API.
- `OllamaDecisionModel`, using Ollama's System One endpoint; the default model is `d1-omni:600m`.
- `SystemOneDecisionModel`, using a System One protocol-compatible service.

Spring AI 2.1.0 also includes a Qxotic jinfer integration providing `JinferDocumentPostProcessor` for reranking with locally run models. That is a separate jinfer integration; check that module's version and support conditions when choosing a solution.

### 4.1. Adding dependencies

Example using Ollama `DecisionModel` and Modular RAG:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

Manage versions with the corresponding Spring AI 2.1.0 BOM and Spring Boot 4.2. Ollama must run a version supporting the Decision API/System One; you can pull the default model:

```bash
ollama pull d1-omni:600m
```

### 4.2. Configuring DecisionModel

Example `application.yml` for local Ollama:

```yaml
spring:
  ai:
    model:
      decision: ollama
    ollama:
      base-url: http://localhost:11434
      decision:
        model: d1-omni:600m
```

If using `OpenAiDecisionModel`, configure the corresponding provider via `spring.ai.model.decision=openai` and `spring.ai.openai.decision.api-key`. The Decision API is distinct from chat completions; do not confuse `DecisionModel` with `ChatModel` or `EmbeddingModel`.

### 4.3. Configuring DecisionDocumentReranker in the RAG Advisor

Example fetching 30 candidates from the vector store, then reranking and keeping 5 documents:

```java
import java.time.Duration;

import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.decision.DecisionModel;
import org.springframework.ai.decision.question.YesNoQuestion;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.postretrieval.document.DecisionDocumentReranker;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RerankingConfiguration {

    @Bean
    Advisor retrievalAdvisor(
        VectorStore vectorStore,
        DecisionModel decisionModel
    ) {
        var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(30)
            .similarityThreshold(0.45)
            .build();

        DocumentPostProcessor reranker = DecisionDocumentReranker
            .builder(decisionModel)
            .question(YesNoQuestion.builder()
                .text("Does the `passage` contain direct evidence that answers the `query`?")
                .whenYes("The passage provides information that directly answers the query")
                .whenNo("The passage is only topically related or does not answer the query")
                .build())
            .topK(5)
            .minimumScore(0.0)
            .concurrency(4)
            .timeout(Duration.ofSeconds(30))
            .build();

        return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(retriever)
            .documentPostProcessors(reranker)
            .build();
    }
}
```

`similarityThreshold(0.45)` is illustrative only. Calibrate it for your embedding model, metric, and dataset. `minimumScore(0.0)` preserves ranking behavior; raising the threshold lets the reranker drop low-scoring documents. Never apply a single default threshold across every domain without evaluation.

When calling `ChatClient`, attach the advisor just like standard RAG flows:

```java
String answer = chatClient.prompt()
    .user("What are the eligibility conditions for a customer refund?")
    .advisors(retrievalAdvisor)
    .call()
    .content();
```

In this pipeline, `VectorStoreDocumentRetriever` finds candidates; `DecisionDocumentReranker` orders candidates; `ContextualQueryAugmenter` receives the post-processed list to build context for the chat model.

### 4.4. Using the reranker directly outside an Advisor

If your application already holds candidates from another source, you can invoke `DocumentPostProcessor.process(...)` directly:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

public class ManualRerankingService {

    private final DocumentPostProcessor reranker;

    public ManualRerankingService(DocumentPostProcessor reranker) {
        this.reranker = reranker;
    }

    public List<Document> rerank(String question, List<Document> candidates) {
        return reranker.process(new Query(question), candidates);
    }
}
```

This snippet performs no retrieval. `candidates` must be fetched from a vector store, full-text search, database, or another retrieval source before calling the reranker.

## 5. How does DecisionDocumentReranker score candidates?

`DecisionDocumentReranker` poses a yes/no question for each document with two input fields: `query` and `passage`. `DecisionModel` returns how strongly it leans toward "yes" or "no"; the reranker uses that result to sort the list.

For instance, the default question is equivalent to: "Can this passage answer the query?" For specific business domains, write a narrow question with explicit criteria:

```java
YesNoQuestion question = YesNoQuestion.builder()
    .text("Does the `passage` state the eligibility conditions required by the `query`?")
    .whenYes("The passage explicitly states the eligibility conditions")
    .whenNo("The passage discusses the topic but does not state the required conditions")
    .build();
```

The example above suits queries needing eligibility conditions for a benefit. For technical troubleshooting queries, you can ask whether the passage contains the root cause and fix for the reported error. Avoid vague questions like "Is this passage relevant?" if your true goal is finding answering evidence.

### Notable builder options

| Option | Default | Effect |
|---|---|---|
| `question(...)` | Default relevance assessment question | Customize evaluation criteria for the domain |
| `options(...)` | Default model options | Per-decision-call configuration |
| `topK(...)` | Keep all | Maximum documents retained after reranking |
| `minimumScore(...)` | `0.0` | Drop documents scoring below threshold |
| `timeout(...)` | 60 seconds | Maximum wait time for processing the list |
| `concurrency(...)` | 4 | Number of documents evaluated concurrently by this instance |
| `virtualThreads(...)` | `false` | Use virtual threads on JDK 21+ |
| `executor(...)` | Pool sized by concurrency | Custom executor; when set, the builder's concurrency limit no longer applies |

Each candidate triggers a separate decision call. Reranking 20 documents with the default concurrency of 4 runs up to 4 evaluations in parallel and can total 20 calls. That is why you should bound candidate counts and measure costs before scaling to high query volumes.

### Rerank scores live in metadata

Scored documents carry their score under metadata key `decision.rerank.score`, matching the constant `DecisionDocumentReranker.SCORE_METADATA_KEY`:

```java
for (Document document : rerankedDocuments) {
    Object score = document.getMetadata().get(
        DecisionDocumentReranker.SCORE_METADATA_KEY
    );

    System.out.printf("%s  %s%n", score, document.getId());
}
```

Documents that fail evaluation due to timeout, provider error, or refusal are retained without a score. Unscored documents are placed after scored documents so an unevaluated candidate cannot push a well-scored candidate out of top K. Applications can distinguish "scored low" from "not yet evaluated."

## 6. How does reranking differ from filtering, query expansion, and hybrid search?

These techniques solve different problems and can be combined:

| Technique | Timing | Question Answered | Result |
|---|---|---|---|
| Query transformation/expansion | Pre-retrieval | How should the query be rewritten or expanded to find enough candidates? | One or more new queries |
| Embedding similarity search | Retrieval | Which documents are near the query in embedding space? | Candidate list with similarity scores |
| Hybrid search | Retrieval | How to combine lexical and vector signals to find candidates? | Candidate list from multiple signals |
| Metadata filter | During retrieval | Which documents are permitted in the search scope? | Attribute-constrained candidate set |
| Reranking | Post-retrieval | Among existing candidates, which passage answers the query best? | Reordered and optionally truncated list |
| Filtering/post-retrieval screening | Post-retrieval | Which documents must be dropped for irrelevance, contradiction, or prompt injection? | List retained or dropped per policy |
| Context compression | Post-retrieval | What content can be trimmed while keeping essential evidence? | Shorter context |

Reranking neither rewrites queries nor discovers additional documents. Hybrid search is not reranking: it merges signals during candidate discovery. Metadata filtering is not relevance scoring: it defines the eligible data scope. Filtering removes documents; reranking primarily changes order, though `minimumScore` and `topK` can also shorten the list.

## 7. Filter first, then rerank

Spring AI 2.1.0 includes `DecisionDocumentFilter` to screen candidates before sending them to the reranker. The filter can check for prompt injection, contradictions with query premises, relevance, and answering evidence. After removing candidates unfit for the prompt, the reranker orders the rest.

```java
var documentFilter = DecisionDocumentFilter.builder(decisionModel)
    .concurrency(4)
    .build();

var documentReranker = DecisionDocumentReranker.builder(decisionModel)
    .topK(5)
    .concurrency(4)
    .build();

Advisor advisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(retriever)
    .documentPostProcessors(documentFilter, documentReranker)
    .build();
```

Order in `documentPostProcessors(...)` matters: the filter runs first, then the reranker. Do not pass a passage containing prompt injection into a reranking prompt if a screening step already exists to drop it.

By default both processors fail-open: if the provider errors or times out, unevaluated documents may continue through with a warning log. With `DecisionDocumentFilter`, you can set `failClosed(true)` if security policy requires dropping unverified documents; the trade-off is that an outage may leave context empty. Reranking does not replace security filtering and does not guarantee access authorization.

## 8. Choosing candidate count and final top K

Too low a candidate count misses the chance of finding the answer; too high a candidate count multiplies reranker model calls, latency, and cost. Measure both pre-rerank recall and post-rerank ranking quality.

A tuning workflow:

1. Run vector search with different candidate K values, e.g., 10, 20, 30, 50.
2. Measure Recall@K against relevance labels to verify whether the answer enters the candidate set.
3. Run the reranker on the same candidate sets.
4. Measure MRR, nDCG@K, and Precision@K after reranking.
5. Measure P50/P95 latency, decision call counts, and cost per query.
6. Select the candidate K / final K pair meeting both quality and SLA targets.

Examples:

| Candidate K | Final K | Role |
|---:|---:|---|
| 10 | 5 | Low cost, suited when retrieval is already accurate |
| 30 | 5 | Balances coverage and documents sent to the reranker |
| 50 | 8 | May raise coverage for hard queries at higher cost |

These are experimental starting points, not fixed recommendations. If candidate-set Recall@K is low, improve chunking, embedding model, metadata filters, or hybrid retrieval before relying on a stronger reranker.

## 9. Calibrating score thresholds and avoiding score misinterpretation

Reranker scores help rank candidates within a single query. Never assume a score carries the same absolute meaning across models, providers, question types, or domains. Higher scores generally mean a candidate fits the evaluation criteria better; they are not the probability that the final answer is correct.

To choose `minimumScore`:

- Sample a representative set of queries from logs or business test suites.
- Label documents: relevant, partially relevant, irrelevant, or conflicting.
- Run the reranker on labeled query-document pairs.
- Inspect the score distributions for relevant vs. irrelevant groups.
- Pick a threshold matching your product's precision/recall trade-off.
- Re-validate thresholds across critical query groups and after any model change.

Even if a model outputs yes/no probability-like scores, calibrate on real data. Do not interpret a 0.9 score as "90% guaranteed accurate" unless the provider guarantees calibration for that task. With `DecisionDocumentReranker`, scores serve ordering and minimum-score filtering; they are not a certification of factual correctness.

## 10. Cost, latency, and operational limits

Rerankers typically increase query-time cost because every candidate must be evaluated. With `DecisionDocumentReranker`, each document triggers an individual decision call. A request with 30 candidates can generate 30 calls; `concurrency` controls simultaneous calls, not total call count.

Control measures:

- Cap candidate count at the retrieval layer.
- Deduplicate and apply metadata filters before reranking.
- Place `DecisionDocumentFilter` before the reranker when screening prompt injection or off-topic passages.
- Keep final `topK` small within your context budget.
- Match concurrency to provider rate limits and capacity.
- Set timeouts and track counts of unevaluated documents.
- Enable reranking only for query groups proven by benchmarks to benefit.
- Cache results by query/document version when workloads permit and data is static.
- Avoid sending entire long documents when only one chunk is needed; enforce chunking and token limits upfront.

A reranker can become a bottleneck when vector retrieval is fast yet every candidate requires a network round-trip. Measure retrieval latency, reranking latency, and generation latency separately to see which stage dominates response time.

## 11. Evaluating reranking quality

Never judge a reranker solely by eyeballing a few reasonable-looking results. Use a query set with relevance labels and measure before/after reranking on the same candidate set.

| Metric | What It Measures | Where Used |
|---|---|---|
| Recall@K | Share of relevant documents present in top K | Check candidate generation; reranker cannot recover missed docs |
| Precision@K | Share of relevant documents in top K | Evaluate final list accuracy |
| MRR | Position of the first relevant result | Useful when only a few top passages must hold the answer |
| nDCG@K | Ranking quality accounting for relevance grades and positions | Ideal with multi-level relevance labels |
| Answer correctness | Is the final answer accurate and backed by evidence? | Measure end-to-end RAG impact |
| Citation correctness | Do citations truly support the claims? | Verify evidence traceability |
| P50/P95 latency | Latency of retrieval, rerank, and full pipeline | Check SLA compliance |
| Cost per query | Call count, tokens, and model cost | Control operational spend |

Run ablation tests with the same dataset and queries:

1. Vector search only.
2. Vector search + reranking.
3. Hybrid retrieval + reranking (if hybrid search is available).
4. Filtering + reranking when screening is required.

Compare both quality and cost. If nDCG rises while answer correctness stays flat, context may already be good enough or the bottleneck lies in generation/prompting. If latency jumps sharply while Precision@K barely moves, lower candidate count or rerank only hard queries.

## 12. Common errors

| Error | Consequence | Fix |
|---|---|---|
| Using reranker instead of embedding retrieval across whole corpus | Evaluations scale with total corpus size | Use embedding or lexical search to fetch candidates first |
| Candidate `topK` too low | Answer-bearing document never enters the list | Measure Recall@K and expand candidate pool when needed |
| Candidate `topK` too high | Inflates decision calls, latency, and cost | Cap candidate count, deduplicate, and pre-screen |
| Confusing reranking with generating embeddings | Attempting to re-index documents when only retrieval ordering needs work | Keep embedding pipeline separate; run reranker at query time |
| Hardcoding one score threshold across all models | Drops relevant docs or keeps too much noise | Calibrate on labeled query/document sets |
| Assuming reranking guarantees accurate answers | LLM can still misinterpret context | Evaluate answer correctness and citations; keep prompts grounded |
| Sending prompt-injection passages to reranker | Untrusted text can influence evaluation step | Screen documents pre-rerank and treat retrieved text as untrusted data |
| Unbounded timeout/concurrency | Provider overload and high tail latency | Cap concurrency, timeout, and candidate count |
| Ignoring unscored documents | Cannot tell which results were scored vs. merely retained | Track score metadata and alert on failure/timeout logs |
| Comparing raw scores across two models | Misinterpretation due to differing scales | Compare ranks/metrics on the same evaluation set |

## 13. Checklist for implementing reranking in Spring AI

- [ ] Embedding model and vector store remain responsible for vectorization and candidate search.
- [ ] Candidate `topK` is large enough to hit target Recall@K.
- [ ] Reranker receives the proper original query and passage content to evaluate.
- [ ] Selected an appropriate `DecisionDocumentReranker`, local reranker, or custom `DocumentPostProcessor`.
- [ ] If using `DecisionDocumentReranker`, configured the `DecisionModel` provider and verified quota/latency.
- [ ] Yes/no question specifies concrete domain relevance criteria.
- [ ] Set final `topK`, timeout, and concurrency.
- [ ] Calibrated `minimumScore` using labeled query/document pairs.
- [ ] Understood fail-open behavior and how to detect unscored documents.
- [ ] Screened prompt injection or unsafe content before passing to evaluation/generation prompts.
- [ ] Metadata filters and authorization remain enforced at the retrieval layer.
- [ ] Measured Recall@K, Precision@K, MRR/nDCG, answer correctness, latency, and cost/query.
- [ ] Ran ablation tests comparing vector-only vs. vector + rerank.
- [ ] Defined fallbacks when provider times out or refuses evaluation.

Reranking reorders candidates already found by retrieval. Embeddings build vector representations to locate candidates across large datasets; a reranker inspects the relationship between the query and each passage to bring useful evidence to the front. In Spring AI 2.1.0, you can integrate `DecisionDocumentReranker` as a `DocumentPostProcessor` inside `RetrievalAugmentationAdvisor`, bound candidate counts, measure per-evaluation costs, and validate quality with labeled query sets. Keeping these two responsibilities distinct helps your RAG pipeline both recall enough documents and feed the right ones to answer generation.

## 14. References

- [Spring AI 2.1.0 GA — Decision Models and RAG](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): `DecisionModel` and `DecisionDocumentReranker` introduced in Spring AI 2.1.0.
- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `RetrievalAugmentationAdvisor`, `DocumentPostProcessor`, `DecisionDocumentReranker`, builder options, and post-processor ordering.
- [Spring AI 2.1.0 — Decision Models](https://docs.spring.io/spring-ai/reference/api/decision.html): `DecisionModel`, yes/no questions, scores, providers, and observability.
- [Spring AI 2.1.0 — OpenAI Decision Models](https://docs.spring.io/spring-ai/reference/api/decision/openai-decision.html): configuring `OpenAiDecisionModel` and the Decisions API.
- [Spring AI 2.1.x — DocumentPostProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html): post-retrieval document processing contract.
- [Cohere — Rerank API v2](https://docs.cohere.com/v2/reference/rerank): query + document list input, ranked output, and relevance scores.
- [Cohere — Reranking Best Practices](https://docs.cohere.com/v2/docs/reranking-best-practices): token limits, chunking, document counts, and score threshold calibration.
