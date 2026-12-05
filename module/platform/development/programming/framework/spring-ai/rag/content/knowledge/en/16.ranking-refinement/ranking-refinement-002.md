# Distinguishing Candidate Retrieval from Query-Based Reranking

## Two Steps Solving Two Different Problems

In Retrieval-Augmented Generation (RAG), searching for documents and ordering the documents placed into the prompt are two different tasks. A system usually needs to find a sufficiently broad set of candidates first, and then evaluate more carefully which passages actually help answer the question.

**Candidate retrieval** finds a set of potentially relevant documents from a large data store. Vector search, keyword search, or hybrid search usually handles this step. The primary goal is not to miss necessary evidence.

**Reranking** takes the question along with the retrieved candidate set, evaluates each candidate more closely against the specific requirement, and reorders them. A passage may discuss the right topic without containing the answer; a reranker helps distinguish those two cases.

For example, a user asks: "When an API key is exposed, what steps are in the process to revoke the old key and issue a new one?". Vector search might return a document introducing the API key lifecycle at the top because it shares many terms with the question. Another document describing the exact incident-response steps for an exposed key may sit lower. A reranker evaluates how well each passage answers the exact question and can promote the second document to the top.

In the **SPRING_AI_RAG** module, these two steps work together to select evidence for the language model. Candidate retrieval affects the ability to find evidence; reranking affects the ordering and quality of the final evidence set. Both steps need to be measured separately to know where an issue lies.

## Candidate Retrieval: Expanding Evidence Coverage

Candidate retrieval queries a large corpus to extract a potentially relevant subset. With vector search, the application embeds the query and finds the nearest vectors in the vector store. With keyword search, the system searches for keywords, API names, error codes, or exact phrases. Hybrid search combines semantic signals and keyword signals.

At this stage, the system usually prioritizes **recall**: finding as many truly useful documents as possible within resource limits. Some passages may not yet be the best choices to insert directly into the prompt, but they should still be kept as candidates for the next step to evaluate.

Common parameters:

- **Candidate topK:** maximum number of `Document` objects the retriever fetches from the vector store or search engine.
- **Similarity threshold:** minimum similarity score threshold if supported by the backend.
- **Metadata filter:** restricts documents by tenant, document type, version, language, or status.
- **Search strategy:** vector, keyword, hybrid, multi-query, or multi-source.

For example, the application might fetch 20 candidates from the vector store. This is the set for the reranker to evaluate, not a guarantee that all 20 passages are sent to the answering model. The specific number must be tested against the corpus, latency, and cost.

## Reranking: Selecting Passages That Better Answer the Question

A reranker evaluates the relevance between a specific question and each `Document` in the candidate set. Depending on the model type, it can take the query and passage together to compute a score, or use a decision model answering a narrow question such as "Does this passage provide evidence to answer the query?".

Reranking focuses on **fit for the question**, rather than mere proximity in embedding space. After scoring, the system sorts the `Document` objects by the new score and may keep only the top K passages.

A reranker can detect that:

- Passage A talks about API keys in general without stating the revocation procedure.
- Passage B describes the exact steps to lock a compromised credential and issue a replacement key.
- Passage C discusses creating a new API key without mentioning key-exposure incidents.

Even if all three passages are close to the question in vector space, Passage B has higher answering value. The reranker prioritizes Passage B.

Reranking does not re-search the entire data store. It only sorts or filters the candidate set it received. If critical evidence does not appear in that set, the reranker cannot recover the missed document on its own.

## Comparing Candidate Retrieval and Reranking

| Criterion | Candidate retrieval | Reranking |
|---|---|---|
| Input | Query and large corpus/index | Query and list of candidate `Document` objects |
| Goal | Find a set likely to contain evidence | Bring the best answering `Document` to the top |
| Scope | Entire corpus or filtered scope | Only the retrieved candidates |
| Common signals | Embedding similarity, BM25, metadata filter | Query-passage score, cross-encoder, or decision model |
| Evaluation priority | Recall@N | MRR, nDCG@K, Precision@K |
| Result count | Relatively broad candidate set | Smaller set to place into context |
| Cost | Search and query embedding | Scoring each candidate, usually costlier per document |
| Limitation | May miss evidence | Cannot recover documents outside the candidate set |

The two steps do not compete with each other. Candidate retrieval supplies the raw material; reranking improves the ordering of that material.

## Two-Stage Pipeline in RAG

A typical pipeline can be organized as follows:

~~~mermaid
flowchart TD
    Q[User query] --> A[Authenticate and determine scope]
    A --> B[Candidate retrieval]
    B --> C[Vector / keyword / hybrid search]
    C --> D[Top-N candidate set]
    D --> E[Deduplicate and run safety checks]
    E --> F[Reranker scores against query]
    F --> G[Sort and keep top K]
    G --> H[Limit context and build citations]
    H --> I[ChatModel]
    I --> J[Evidence-based answer]
~~~

Here, access-control filters must be applied directly during candidate retrieval or at an equivalently guaranteed data layer. You must not fetch all data and expect the reranker to filter out unauthorized documents.

If the reranker uses an external model or decision model, candidate content will be sent to that model. Treat retrieved content as untrusted data and consider screening for prompt injection before placing passages into a scoring prompt. Safety screening and relevance ranking are two distinct decisions.

## Example Candidate Retrieval Configuration with Spring AI

Spring AI provides `VectorStoreDocumentRetriever` to find `Document` objects by vector similarity, supporting metadata filters, similarity thresholds, and `topK`. You can configure a relatively broad candidate count so the reranker has sufficient choices.

~~~java
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

var retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .similarityThreshold(0.45)
        .topK(20)
        .build();
~~~

The values 0.45 and 20 are examples only. The similarity threshold depends on the embedding model, metric, and vector store adapter. Verify backend semantics and evaluate with a labeled question set. If the threshold is too high, good evidence may be dropped before the reranker sees it; if `topK` is too low, the candidate set may lack necessary documents.

In multi-tenant applications, add a metadata filter built from the authenticated security context. Do not accept arbitrary tenant filters from the user, and do not defer authorization until after retrieval.

## Reranking in RetrievalAugmentationAdvisor

Spring AI has the `DocumentPostProcessor` abstraction for processing `Document` objects after retrieval and before passing context to the model. This component receives the query and the list of `Document` objects, then returns the processed list. One usage is scoring and reordering candidates.

Starting with Spring AI 2.1.0, `DecisionDocumentReranker` uses a `DecisionModel` to evaluate each passage with a decision question, focusing by default on whether the passage can answer the query. You can set the final `topK` after reranking.

~~~java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

// decisionModel is a configured DecisionModel.
DocumentPostProcessor reranker =
        DecisionDocumentReranker.builder(decisionModel)
                .topK(5)
                .build();

var retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .similarityThreshold(0.45)
        .topK(20)
        .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .documentPostProcessors(reranker)
        .build();
~~~

The example illustrates the Spring AI 2.1.0 API. `DecisionDocumentReranker` lives in the RAG module and requires a configured `DecisionModel` provider. On Spring AI 1.x or 2.0.x, the `DocumentPostProcessor` abstraction exists, but you should not assume 2.1's `DecisionDocumentReranker` is available; you can use a compatible reranker integration or implement a custom post-processor.

To use the advisor, attach it to `ChatClient`:

~~~java
String answer = chatClient.prompt()
        .advisors(ragAdvisor)
        .user("When an API key is exposed, how should we revoke and replace the key?")
        .call()
        .content();
~~~

The processing flow consists of candidate retrieval fetching up to 20 `Document` objects, the reranker scoring and keeping up to 5 `Document` objects, and then the advisor building context for `ChatModel`. The final count can be fewer than 5 if the retriever does not find enough candidates or another post-processor filters results out.

## What Does a Reranker Evaluate?

A good reranker should be guided to evaluate according to the application's retrieval objective. "On the same topic" does not necessarily mean "can answer the question". Criteria can be designed along these dimensions:

- **Answer evidence:** does the passage state direct facts or necessary evidence to answer?
- **Specificity:** does the content match the exact version, product, environment, or entity type asked about in the query?
- **Coverage:** does the passage cover the required parts of the question?
- **Authority and freshness:** is the source authoritative and still effective, if business rules require considering these factors?
- **Contradiction:** does the passage refute a false premise in the question?

Not every factor should be collapsed into a single score. For example, an old document may still be needed to answer a historical question; a document refuting a user's assumption can be crucial evidence. Define criteria based on business logic and preserve source information so the model answers with the right context.

With a cross-encoder reranker, the query and passage are fed into the model together to compute relevance. With a decision reranker, the model receives a question with predefined outcomes, such as yes/no, on whether the passage can answer the query. Both approaches are finer-grained than comparing two independent embeddings, but typically consume more resources.

## Choosing Candidate Set Size and Final topK

Let N be the number of candidates fetched at retrieval and K be the number of `Document` objects kept after reranking. Typically N is greater than K:

`N > K`

For example, the system might fetch 20 candidates and then keep the 5 best passages. The larger N is, the higher the chance of including the right evidence, but the reranker must score more passages. The larger K is, the longer the context sent to `ChatModel`, which can increase cost and noise.

| Change | Potential benefit | Cost or risk |
|---|---|---|
| Increase N | Increases chance of including the right evidence in candidates | Increases rerank latency and cost |
| Decrease N | Reduces load on the reranker | May miss evidence before reranking |
| Increase K | Supplies more evidence into context | Increases tokens and risk of duplicate/noisy info |
| Decrease K | Shorter, more focused context | May lose supplementary evidence needed for multi-part questions |

There is no universally optimal N/K pair. Start from an operable configuration, measure Recall@N and topK quality, and then tune against real queries. Questions requiring synthesis across multiple sources may need a larger K than single-fact lookups.

## Fundamental Limit: A Reranker Cannot Rescue Low Candidate Recall

Suppose the document containing the right answer does not appear in the 20 candidates. Even if the reranker scores very accurately, it still only sorts those 20 passages. Therefore, reranking quality is bounded by candidate retrieval quality.

Two questions can be used for diagnosis:

1. **Is the evidence in the top N?** If not, inspect embeddings, query transformation, chunking, metadata filters, thresholds, `topN`, or hybrid search.
2. **If the evidence is already in the top N, is it promoted into the top K?** If not, inspect the reranker, evaluation criteria, passage data, and score handling.

This analysis avoids replacing a reranker to fix a bug that actually lies in the retriever. Similarly, if candidate retrieval is already strong but the final topK still contains merely on-topic passages, a reranker may be the right improvement.

## Screening, Deduplication, and Reranking

When combining multiple retrieval sources, the pipeline may receive many duplicates or unsuitable content. Processing order must be decided:

- Apply permissions and metadata filters at each source before returning candidates.
- Merge results from multiple branches and deduplicate by stable ID.
- If using a model to score passages, consider prompt-injection screening before sending content to the reranker.
- Rerank valid candidates against the query.
- Enforce `topK` and token budget limits before building the prompt.

Spring AI supports multiple post-processors in `RetrievalAugmentationAdvisor`. With Spring AI 2.1, you can place `DecisionDocumentFilter` before `DecisionDocumentReranker` to screen content before scoring:

~~~java
var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .documentPostProcessors(
                DecisionDocumentFilter.builder(decisionModel).build(),
                DecisionDocumentReranker.builder(decisionModel)
                        .topK(5)
                        .build())
        .build();
~~~

A filter and a reranker solve two different tasks. The filter checks whether content should be forwarded at all, such as detecting prompt injection or irrelevant content. The reranker orders the remaining passages by their ability to answer the query. Do not treat relevance scores as an authorization mechanism; access control must be enforced earlier.

Understand the policy when a post-processor fails. Some default configurations may keep unassessed `Document` objects and log a warning; if security requirements mandate successful screening, choose an appropriate fail-closed mode and accept that a service outage may leave the context empty. Verify the exact behavior of your version and provider.

## Evaluating Retrieval and Reranking Separately

To know which step drives improvement, prepare a labeled question set and evaluate across two stages.

**Evaluating candidate retrieval:**

- Recall@N: proportion of queries where the right evidence appears in the N candidates.
- Candidate coverage: proportion of queries having at least one usable piece of evidence in the candidate set.
- Search latency and cost.
- Empty-query rate and average candidate count.

**Evaluating reranking:**

- MRR: mean reciprocal rank of the first relevant piece of evidence.
- nDCG@K: ranking quality accounting for graded relevance.
- Precision@K: proportion of useful passages in the final K passages.
- Answer evidence rate: proportion of topK sets containing evidence that actually answers the question.
- Citation accuracy and groundedness at the answer generation step.

You can compare rankings before and after reranking on the same candidate set. If the candidate set changes between runs, it is difficult to tell whether improvement comes from the reranker or the retriever.

Example evaluation table:

| Query | Right evidence in top N? | Rank before rerank | Rank after rerank | Conclusion |
|---|---|---:|---:|---|
| Procedure to revoke an exposed key | Yes | 8 | 1 | Reranker improved rank |
| Embedding timeout configuration | Yes | 2 | 2 | Rank remained stable |
| Error code from service X | No | — | — | Candidate retrieval needs improvement |
| Policy for an older version | Yes | 5 | 7 | Reranker lowered rank; review criteria |

The evaluation suite should include short queries, multi-condition queries, exact identifiers, different languages, and cases where documents contain conflicting content. When changing the reranker model or prompt, rerun the same dataset to check for regressions.

## Cost, Latency, and Operations

Reranking adds a processing step before `ChatModel` receives context. If each candidate is scored with one model call, call count can scale with N. A specialized reranker running in batches may have a different cost structure; measure against the specific implementation.

Track at a minimum:

- Input candidate count and post-rerank `Document` count.
- Retrieval latency and rerank latency separately.
- Reranker call count, batch size, concurrency, and timeouts.
- Rate of successfully scored passages and count of unscored passages.
- Rerank score distribution and rank changes.
- Final context token count, time to first token, and total latency.
- Cost per answer meeting target quality.

Do not compare vector store similarity scores directly with rerank scores as if they shared the same scale. Each model's scores have their own semantics and distribution. When swapping rerankers, recalibrate filtering thresholds and measure quality on real data.

For Spring AI 2.1's `DecisionDocumentReranker`, the reference documentation describes scoring each `Document` with a decision model, with default concurrency and timeouts; unscored `Document` objects due to errors or timeouts are placed behind scored `Document` objects. Specific behavior must be verified with the application's version and provider. Do not treat a passage lacking a score due to a timeout as having a score of 0.

## Common Mistakes

**Passing too few candidates to the reranker.** Valid evidence gets dropped in the first step and cannot be recovered by ranking. Measure Recall@N before increasing reranker complexity.

**Using similarity score as the final ranking.** Passages close in topic might not answer the question. Use a reranker when deeper query-passage evaluation is needed.

**Increasing N without bound.** The reranker must process more passages, raising cost and latency. Choose N based on candidate recall and budget.

**Keeping K too large.** Context gets filled with weakly relevant, repetitive passages and inflates token usage. Evaluate Precision@K, nDCG@K, and answer quality.

**Using retrieval thresholds to replace a reranker.** Thresholds only drop candidates below a similarity level; they do not assess whether a passage actually answers the query.

**Comparing two score types directly.** Similarity and rerank scores do not necessarily share a scale. Calibrate each threshold independently.

**Feeding unscreened content into an LLM reranker.** Passages may contain prompt injection. Perform appropriate safety checks before sending content to a scoring model.

**Failing to distinguish scoring errors from low scores.** Timeouts or provider errors are not evidence that a document is irrelevant. Track unscored states and define explicit fallbacks.

## Key Takeaways

Candidate retrieval finds a sufficiently broad candidate set from the corpus, usually optimizing to avoid missing evidence. Reranking evaluates the query alongside each passage in that set to promote well-answering passages and cap the final `topK`. In Spring AI, `VectorStoreDocumentRetriever` handles candidate retrieval, while `DocumentPostProcessor` is the extension point for post-processing; Spring AI 2.1 provides `DecisionDocumentReranker` based on `DecisionModel`. Measure Recall@N first, then measure MRR, nDCG@K, Precision@K, groundedness, latency, and cost after reranking. A reranker only improves the order of what the retriever found; overall pipeline quality depends on both steps.

## References

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: DocumentPostProcessor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html)
- [Spring AI 2.1.0 GA release notes](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
