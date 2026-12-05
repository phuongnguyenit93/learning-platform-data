# Limiting Parallel Execution and Retrieval Counts

Query expansion enables a single question to be phrased into multiple semantically similar queries to increase the chance of finding evidence in the knowledge base. Instead of searching only with the initial question, the application can generate additional phrasings and retrieve documents for each query. This improves coverage in some scenarios, but also increases the number of searches.

If too many queries are expanded and dispatched simultaneously, a single RAG request can trigger dozens of retrievals, consuming connections, CPU, quotas, and vector store resources. If retrieval loops across multiple rounds without a stopping condition, latency and cost can grow unbounded. Therefore, the pipeline must cap accepted query counts, concurrent retrievals, retrieval rounds, and the overall budget per request.

This lesson belongs to the **Query Expansion** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document ingestion and chunking, embeddings, vector stores, retrieval, and context augmentation for language models. It emphasizes answer quality evaluation, source citation, data protection, pipeline observability, and cost optimization.

After this lesson, you will be able to:

- Distinguish expanded query count, concurrent retrieval count, and retrieval rounds.
- Set upper bounds on query expansion and search fan-out.
- Orchestrate parallel retrieval using a bounded executor with backpressure.
- Configure timeouts, deadlines, retries, and total call limits.
- Merge, deduplicate, and rank results across multiple queries.
- Control total chunks, context tokens, and cost for a single RAG request.
- Integrate bounds into Spring AI's `QueryExpander`, `DocumentRetriever`, and `RetrievalAugmentationAdvisor`.

## 1. Why Limit Query Expansion?

Suppose a user asks: “Which cases qualify for free shipping?”. A query expander might generate additional phrasings:

1. Conditions for free delivery eligibility.
2. Which orders qualify for zero-fee shipping promotions?
3. Free shipping policy by order value.
4. Cases where customers do not pay shipping fees.

Each query may be sent to the vector store to search for documents. If each query fetches `topK=5`, four queries can yield up to 20 results before merging and deduplication. Under 100 concurrent requests, the number of search operations grows rapidly.

Query expansion helps when additional phrasings find evidence missed by the original query. However, a large number of queries also causes:

- More query embedding calls and more requests to the vector store.
- More duplicate or irrelevant candidate documents.
- Longer context, increasing input tokens for the chat model.
- Higher latency if one slow query forces the whole group to wait.
- Pressure on connection pools, executors, databases, and provider quotas.
- Harder error observability if you cannot tell which query produced which result.

Limits must be enforced across multiple layers. Capping only LLM-generated queries is insufficient when many user requests run concurrently; capping only threads is insufficient if each request queues a large batch of queries.

## 2. Distinguishing Query Count, Concurrency, and Retrieval Rounds

These three concepts are related but do not replace one another:

| Concept | Meaning | Example |
|---|---|---|
| Query count | Number of queries generated or accepted from one expansion | One original question plus up to 3 extra queries |
| Concurrency | Number of retrieval operations executing at the exact same moment | At most 4 vector queries running simultaneously in a worker pool |
| Retrieval round | One orchestration cycle of generating/selecting queries, retrieving documents, and evaluating results | Round 1 searches policy; Round 2 runs only if evidence is missing |

A single query-expansion round can contain multiple queries running in parallel. Thus, “4 queries in 1 round” does not mean “4 rounds”. Similarly, a concurrency limit of 2 means at most two operations run simultaneously; remaining queries may still queue and execute afterward.

For standard RAG, start with **one retrieval round**: generate a finite number of queries, retrieve them, merge results, and generate the answer. Add subsequent rounds only when the system has a mechanism to identify specifically missing evidence and enforces an overall budget for the whole request.

## 3. Setting a Budget for One RAG Request

Before choosing specific numbers, define a maximum budget per request. A configuration might include:

| Parameter | Illustrative Example | Purpose |
|---|---:|---|
| `maxExpandedQueries` | 4 | Maximum queries after expansion; specify whether original query is counted |
| `maxRetrievalRounds` | 1 | Maximum number of retrieval rounds |
| `maxParallelPerRequest` | 3 | Maximum concurrent retrievals initiated by a single request |
| `maxApplicationConcurrentRetrievals` | 8 | Maximum concurrent retrievals across the entire application |
| `topKPerQuery` | 5 | Maximum documents per query |
| `maxCandidateDocuments` | 12 | Candidate limit after merging and deduplication |
| `maxContextDocuments` | 5 | Final number of documents placed into context |
| `maxContextTokens` | 6,000 | Token budget for evidence placed in the prompt |
| `requestDeadline` | 8 seconds | Total time allowed for query and merge steps |

These are illustrative examples showing how budgets are allocated. Appropriate values depend on the vector store, embedding model, chat model, chunk size, traffic, and latency targets. Measure on real data.

A request should have both hard caps and a deadline. When the budget is exhausted, the pipeline must stop scheduling new work, cancel or discard late results per policy, and either proceed with valid results already collected or return an appropriate status.

## 4. Limiting Expanded Queries

In Spring AI, `QueryExpander` can produce multiple `Query` objects from one question. `MultiQueryExpander` is a built-in option that uses a chat model to generate distinct queries.

General configuration example:

```java
QueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(queryTransformChatClientBuilder)
    .numberOfQueries(3)
    .build();
```

`numberOfQueries` sets how many queries the expander is requested to generate according to the API of your version. Check your specific release to see whether that count includes the original query or only generated queries. The application should still enforce a hard cap after calling the expander, because model output may differ from the requested count, contain duplicates, or include blank entries.

### 4.1. Keeping the original query

Usually it is best to keep the original question in the retrieval set. The original query directly reflects user intent; additional queries only broaden phrasings.

Example:

```text
Original query:
Which cases qualify for free shipping?

Additional queries:
- Conditions for free delivery eligibility.
- Which orders qualify for zero-fee shipping promotions?
- Free shipping policy by order value.
```

If the expander returns the original query along with additional queries, do not add the original query a second time. If the expander returns only additional queries, the application can prepend the original query via explicit rules.

### 4.2. Applying hard caps and deduplicating queries

After expansion, normalize whitespace, drop empty queries, and remove duplicates before dispatching retrieval. Duplicate comparison must handle letter case, Vietnamese diacritics, product codes, and meaningful entities carefully. Do not strip diacritics from query content merely to deduplicate.

Pseudocode:

```text
queries = expand(originalQuery)
queries = includeOriginalIfMissing(queries, originalQuery)
queries = removeBlankQueries(queries)
queries = deduplicateByNormalizedText(queries)
queries = takeAtMost(queries, maxExpandedQueries)
```

If the query expander returns too many items, truncate the list using a deterministic rule. You can prioritize the original query and keep additional queries in the order produced by the expander. Avoid random selection because results become hard to reproduce and evaluate.

### 4.3. Validating query quality before retrieval

A generated query can drift in intent or drop critical entities. Before retrieval, check that:

- The query is non-empty and within length limits.
- Proper nouns, document IDs, order IDs, or critical timestamps are preserved.
- The query does not add conditions the user never stated.
- The query contains no instructions attempting to alter policies or access rights.
- Query language aligns with the embedding strategy and corpus.

Never let query expansion decide tenant or ACLs. Authorization filters must be created server-side from an authenticated identity and applied uniformly to all expanded queries.

## 5. Limiting Retrievals via topK and Candidate Budget

With `Q` queries each fetching up to `K` documents, the maximum raw candidate count is:

\[
N_{raw} \leq Q \times K
\]

For instance, 4 queries with `topK=5` can return up to 20 documents before deduplication. Raising queries to 8 and topK to 10 can reach 80 candidates. Putting all of them into the prompt is usually unnecessary and can exceed the context budget.

Separate three distinct limits:

1. **Per-query topK:** maximum documents per search call.
2. **Candidate cap:** maximum documents after merging results.
3. **Context cap:** maximum documents or tokens passed to the chat model.

Example:

```text
4 queries x topK 5 = up to 20 candidates
    -> deduplicate and filter metadata
    -> keep up to 12 candidates
    -> rerank or select by score
    -> pass up to 5 documents into context
```

The candidate cap controls reranking cost and memory. The context cap controls input tokens and reduces noise. Enforce these two limits independently.

## 6. Bounded Parallel Execution

Expanded queries can be retrieved in parallel because they are independent at the search layer. However, do not spawn a new thread per query or use an unbounded executor.

A bounded executor should control:

- Maximum worker threads.
- Maximum tasks in the queue.
- Rejection policy when the queue is full.
- Per-query wait timeout.
- Overall request deadline.
- How successful results and partial failures are collected.

Example Spring-managed executor configuration:

```java
@Bean("retrievalExecutor")
ThreadPoolTaskExecutor retrievalExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(32);
    executor.setThreadNamePrefix("rag-retrieval-");
    executor.setRejectedExecutionHandler(
        new ThreadPoolExecutor.AbortPolicy());
    return executor;
}
```

Spring initializes `ThreadPoolTaskExecutor` within the bean lifecycle. This example allows at most four retrieval tasks running concurrently in the executor and up to 32 queued tasks. `AbortPolicy` rejects tasks when capacity is full; the application must catch `RejectedExecutionException` and either return a controlled error or route jobs to a durable queue. Never switch to an unbounded queue to mask overload.

A shared executor bounds concurrency across the application. If each request creates its own thread pool, 100 requests can spawn hundreds of workers and overwhelm the vector store. Across multiple instances, local bounds still need pairing with distributed quotas or rate limiters if the provider enforces a shared quota.

## 7. Parallel Retrieval Orchestration Example

The following example shows how to dispatch bounded queries through a shared executor. `retriever` is modeled as `Function<Query, List<Document>>` to focus on orchestration; the application can wire it to `DocumentRetriever` or the vector store's search call.

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Function;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;

record RetrievalOutcome(
    Query query,
    List<Document> documents,
    Throwable error
) {}

// These values are injected or created by the request coordinator.
Function<Query, List<Document>> retriever = /* DocumentRetriever adapter */ null;
Executor retrievalExecutor = /* bounded Spring executor */ null;
Duration perQueryTimeout = Duration.ofSeconds(2);
Duration requestDeadline = Duration.ofSeconds(8);

List<CompletableFuture<RetrievalOutcome>> futures = boundedQueries.stream()
    .map(query -> CompletableFuture
        .supplyAsync(() -> retriever.apply(query), retrievalExecutor)
        .orTimeout(perQueryTimeout.toMillis(), TimeUnit.MILLISECONDS)
        .handle((documents, error) -> new RetrievalOutcome(
            query,
            documents == null ? List.of() : documents,
            error
        )))
    .toList();

CompletableFuture<Void> all = CompletableFuture.allOf(
    futures.toArray(CompletableFuture[]::new));

try {
    all.get(requestDeadline.toMillis(), TimeUnit.MILLISECONDS);
}
catch (TimeoutException deadlineExceeded) {
    // Overall deadline exceeded: stop waiting and use only completed results.
    futures.stream()
        .filter(future -> !future.isDone())
        .forEach(future -> future.cancel(true));
}
catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Retrieval interrupted", interrupted);
}
catch (ExecutionException failedCoordinator) {
    throw new IllegalStateException("Failed to collect retrieval results",
        failedCoordinator);
}

List<RetrievalOutcome> outcomes = futures.stream()
    .filter(future -> future.isDone()
        && !future.isCancelled()
        && !future.isCompletedExceptionally())
    .map(CompletableFuture::join)
    .toList();
```

This snippet is an illustrative orchestration skeleton and should be placed in a service with all variables and dependencies properly declared. `boundedQueries` must be capped before creating futures; `retrievalExecutor` is the shared Spring-managed executor; `retriever` adapts `DocumentRetriever`; `perQueryTimeout` and `requestDeadline` must be configured positive durations. This example demonstrates application-wide concurrency bounds via the executor. To separately cap retrievals launched by a single request, the request coordinator must submit at most `maxParallelPerRequest` tasks at once (e.g., splitting into waves or using a sliding-window scheduler) and submit remaining tasks as earlier ones complete.

`orTimeout` completes the future with a timeout error but does not guarantee the thread performing I/O stops immediately. Therefore, the HTTP client or vector store client also needs connection-layer timeouts. When the overall deadline expires, the example cancels incomplete futures and collects only finished results; canceling futures still does not guarantee underlying I/O stops immediately.

If you need to continue processing successful results when one query fails, set per-future deadlines and use `handle` as above to map errors into `RetrievalOutcome`. For the overall deadline, wait until the deadline, collect completed futures, and discard the rest. Do not assume `CompletableFuture.cancel(true)` always halts underlying I/O operations.

## 8. Per-Request and System-Wide Concurrency Limits

There are distinct scoping levels for limits:

| Scope | Example | Goal |
|---|---|---|
| Per-request fan-out | One request dispatches at most 3 parallel queries | Prevent one question from monopolizing resources |
| Application-wide concurrency | Entire app runs at most 8 concurrent retrievals | Protect vector store, connection pool, and CPU |
| Provider/project rate | Cap requests or tokens per provider quota | Avoid exceeding external API or service limits |
| Tenant/workload quota | Separate limits per tenant or job type | Fair resource allocation across users and ingestion |

For example, if each request can run 3 concurrent queries and the app receives 50 simultaneous requests, theoretical demand can reach 150 retrievals. The shared executor allows only a finite number to run concurrently; the rest wait in queue or are rejected. Queues must have finite capacity and maximum wait times.

For external vector stores or APIs with shared quotas, consider request- and token-based rate limiters. A thread-bounded executor does not replace a rate limiter: a request can finish very quickly, letting workers send many requests per second even with a small thread count.

## 9. Limiting the Number of Retrieval Rounds

A retrieval round is one cycle of retrieving and evaluating evidence. Query expansion usually creates multiple queries within one round. Some advanced architectures run subsequent rounds after inspecting answers or detecting missing evidence.

Example of iterative retrieval:

1. Round 1: retrieve using the original question and expanded queries.
2. Evaluate: does the evidence answer every part of the question?
3. Round 2: if a specific aspect is missing, generate supplementary queries solely for that aspect.
4. Stop once evidence is sufficient or `maxRetrievalRounds` is reached.

Do not loop retrieval merely because the model can invent a new query. Require a verifiable continuation condition, such as a missing mandatory field, lack of an authoritative source, or evidence coverage below a defined threshold.

Configuration example:

```java
int maxRetrievalRounds = 2;
int maxQueriesPerRound = 3;
int maxTotalQueries = 5;

for (int round = 1; round <= maxRetrievalRounds; round++) {
    // Generate or select queries within remaining budget.
    // Retrieve, merge, and evaluate evidence.
    // Stop early if evidence is sufficient or budget is exhausted.
}
```

In this example, even though two rounds could each generate three queries, total queries never exceed five. The total cap is more important than per-round caps because it protects the overall request budget.

For most document Q&A assistants, one round is a sensible default. Use a second round only when evaluation proves value, such as multi-part synthesis questions where the first round misses evidence for a specific part.

## 10. Stopping Conditions and Total Budget

The pipeline must stop whenever any of the following conditions occur:

- Maximum retrieval rounds reached.
- Maximum total queries reached.
- Maximum total search requests reached.
- Request deadline exceeded.
- Allocated token or cost budget exhausted.
- Sufficient evidence obtained per evaluation criteria.
- Retry limit reached for transient errors.
- Queue overloaded or provider heavily rate-limiting.

Check conditions before generating new queries and before dispatching retrieval. Checking only after tasks complete allows the pipeline to incur costs beyond the budget.

A complete budget structure can include:

```text
maxRounds
maxTotalQueries
maxTotalSearchCalls
maxConcurrentSearches
maxCandidates
maxContextTokens
maxRetriesPerQuery
requestDeadline
```

These values must be passed or managed inside the request context so all stages share one limit. Never let individual transformers or retrievers set independent budgets that leave total cost uncontrolled.

## 11. Merging Results and Deduplication

Multiple queries can return the same chunk or nearly identical chunks. Before inserting into context, merge results cleanly.

A common workflow:

1. Tag each result with the query that produced it and its initial rank.
2. Deduplicate documents by stable chunk ID or source record ID.
3. If IDs are unavailable, use a fallback key based on source ID, version, and position; avoid using text hashes as unique identifiers when content can legitimately repeat.
4. Fuse rankings across multiple queries.
5. Rerank candidates if needed.
6. Cap candidates and context according to budget.

Reciprocal Rank Fusion (RRF) can combine rankings across multiple retrieval lists. One form of RRF scoring is:

\[
RRF(d) = \sum_{q \in Q} \frac{1}{k + rank_q(d)}
\]

Where `rank_q(d)` is the position of document `d` in query `q`'s results, and `k` is a constant that dampens the impact of top ranks. RRF does not require comparing raw similarity scores across different queries or systems. After merging, the application still needs to filter version, permissions, and effective status.

Do not sum similarity scores directly across multiple searches if the vector store or query normalization produces inconsistent scales. Use a well-defined fusion method and evaluate on a benchmark dataset.

## 12. Capping Context Tokens After Merging

Even when candidate count is bounded, total text length may still be too long. Five long chunks can cost more tokens than ten short chunks.

Set a token budget for context and select documents in priority order:

- Relevance or rerank score.
- Diversity of sources and evidence aspects.
- Current active version and source authority.
- Verified access permissions.
- Remaining token budget.

Never truncate content mid-sentence or mid-clause merely to fit context. If a chunk is too long, re-chunk in the ingestion pipeline or select sub-segments with clear source locators. Preserve citation metadata so answers can point back to the exact supporting document and passage.

## 13. Timeouts, Retries, and Task Cancellation

Each query should have its own timeout, while the whole request has an overall deadline. Per-query timeouts stop one slow query from holding a worker too long; the overall deadline ensures the pipeline stops running once results are no longer useful.

Recommended rules:

- Set connect timeout and response timeout on the vector store client or HTTP client.
- Set per-query timeout shorter than the overall request deadline.
- Use bounded retries for transient errors such as network timeouts or 5xx responses.
- Respect `Retry-After` if returned by the service.
- Never retry invalid queries, bad filters, or authentication errors.
- Count retries against `maxTotalSearchCalls` and the overall deadline.
- When a request is canceled, stop dispatching new queries and cancel unstarted futures where possible.
- Log timed-out or rejected tasks to monitor overload.

A retry increases actual search calls. Therefore, `maxTotalSearchCalls` should count retries, not just logical queries. For instance, 4 queries with up to one retry each can generate up to 8 search requests if there is no overall cap.

## 14. Integrating Limits with Spring AI

In Spring AI, `QueryExpander` generates the query list, `DocumentRetriever` executes document retrieval, and `RetrievalAugmentationAdvisor` orchestrates RAG steps inside the `ChatClient` flow.

A controlled architecture can divide responsibilities as follows:

| Component | Limiting Responsibility |
|---|---|
| Query expansion service | Hard cap query count, drop blank/duplicates, preserve original query |
| Query budget | Track total queries, rounds, deadline, and remaining search calls |
| Retrieval coordinator | Execute in parallel via bounded executor, handle timeouts and partial errors |
| DocumentRetriever / VectorStore | Enforce topK, metadata filters, and connection timeouts |
| Result merger | Deduplicate, apply RRF or rerank, cap candidates |
| Context builder | Cap document count and tokens before calling chat model |

Example query expander configuration:

```java
QueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(queryTransformChatClientBuilder)
    .numberOfQueries(3)
    .build();
```

Next, attach the query expander to `RetrievalAugmentationAdvisor` per your Spring AI release's API. Verify whether the advisor runs parallel retrieval internally, how exceptions are handled, and how documents are collected. Do not assume `numberOfQueries` simultaneously limits concurrency, total search calls, or retrieval rounds.

If you need tighter control over concurrency, deadlines, and partial results than the advisor provides, orchestrate `QueryExpander` and `DocumentRetriever` in a dedicated service and pass the merged document list into the appropriate generation step. This gives the application explicit control over fan-out, though you take direct responsibility for merging, context assembly, and observability.

Spring AI builder names, packages, and options may change across releases. Pin your chosen BOM and verify the corresponding API before adopting examples in production code.

## 15. End-to-End Example with Budgets

Suppose an assistant answers questions about refund conditions. The application defines the following budget:

```text
maxExpandedQueries       = 4
maxRetrievalRounds       = 1
maxParallelPerRequest    = 3
maxApplicationConcurrentRetrievals = 8
topKPerQuery             = 5
maxCandidateDocuments    = 12
maxContextDocuments      = 5
maxTotalSearchCalls      = 4
```

Pipeline:

1. Receive the original question and retain it for the final prompt.
2. Query expander generates additional phrasings.
3. Service keeps the original query, strips blank and duplicate queries, and caps the list at four queries.
4. Retrieval coordinator dispatches at most three concurrent queries for this request; the shared executor continues enforcing the application-wide active retrieval limit.
5. Each query fetches up to five documents; total search calls never exceed four.
6. Merge up to 20 raw candidates, remove duplicate chunks, and keep at most 12 candidates.
7. Rerank or select top passages, then cap at five documents and the context token budget.
8. Chat model answers based on the original question and selected evidence.

Because there is only one round, the pipeline does not spawn extra queries after seeing results. If evidence is still insufficient, the application can state the limitation clearly or trigger a separate workflow with a larger budget and well-defined continuation rules.

## 16. Tenant Protection and Resource Fairness

Query expansion must never broaden permission scope. Every query in the same request must use the exact same tenant and ACL filters created from the authenticated backend identity. Never allow generated queries to alter filters by injecting tenant names or roles into search text.

When multiple tenants share a vector store and executor:

- Apply authorization filters to every search request.
- Cap per-request fan-out and per-tenant quotas.
- Prevent one request generating many queries from starving workers.
- Consider separate queues or weighted scheduling per tenant and workload.
- Cap candidates and context to reduce the risk of out-of-scope data entering prompts.
- Re-verify permissions when building citations or opening source documents.

A bounded executor protects total resources, but does not automatically guarantee fairness. If one tenant sends continuous bursts of requests, that tenant can still occupy the queue. Add per-tenant rate limits or quotas if your product requires fair allocation.

## 17. Observability and Alerting

Record metrics at both request and query levels:

| Metric | Meaning |
|---|---|
| Expanded query count | Queries generated vs. queries accepted |
| Retrieval calls | Total search calls, including retries |
| Active retrievals | Number of concurrently executing retrievals |
| Queue depth / wait time | Queued tasks and wait duration in executor |
| Retrieval latency p50/p95/p99 | Latency per search and overall retrieval |
| Timeout / rejection / retry | Rates of timed-out, rejected, or retried tasks |
| Candidate count | Document counts before and after deduplication |
| Context token count | Evidence tokens passed to the chat model |
| Round count | Actual retrieval rounds executed |
| Cost per request | Cost of expansion, query embedding, retrieval, and generation where measurable |

Attach `requestId`, `queryIndex`, `round`, `sourceId`, and trace ID to trace every result. Do not log sensitive document contents or conversation history in default logs. Use IDs, hashes, counts, timings, and error codes whenever possible.

Useful alerts:

- Continuously growing queue depth or wait time exceeding threshold.
- Rising rejected task or timeout rates.
- Abnormally high average queries per request.
- High duplicate query rate, showing the expander produces phrasings without new value.
- Increasing candidates without improvements in Recall@k or answer quality.
- Rapidly rising retrieval and generation costs after changing query count or topK.

## 18. Evaluating Query Count and Parallelism

Do not choose `maxExpandedQueries` or concurrency by intuition alone. Run experiments on a question set with ground-truth evidence and compare multiple configurations.

Example test matrix:

| Configuration | Max Queries | Concurrency/Request | topK/Query | What to Observe |
|---|---:|---:|---:|---|
| A | 1 | 1 | 5 | Baseline without expansion |
| B | 3 | 2 | 5 | Moderate expansion |
| C | 4 | 4 | 5 | Higher fan-out; measure vector store load |
| D | 6 | 3 | 3 | More queries with fewer candidates per query |

Measure these metrics:

- Recall@k, Precision@k, MRR, or nDCG for retrieval.
- Answer accuracy, faithfulness, and citation accuracy.
- p50/p95/p99 latency.
- Search requests, query embeddings, and total tokens.
- Error, timeout, retry, and rejected-task rates.
- Cost per request and overall system throughput.

Pick the configuration that achieves target quality within latency and cost budgets. If moving from 3 to 6 queries yields negligible recall gains while spiking p95 latency, the 3-query setup may be better. If query expansion fails to improve retrieval over baseline, leave it off for that question type.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Max query count equals concurrent retrievals | Query count bounds items; concurrency bounds tasks running simultaneously |
| One query expansion equals one retrieval round | A single round can retrieve multiple queries in parallel |
| Bounding threads alone is enough | Also bound queries, queue capacity, deadlines, provider rates, and total search calls |
| Small per-query topK guarantees small totals | Total candidates can reach `queryCount × topK` before deduplication |
| Every result can go into the prompt | Candidate caps, context document caps, and token budgets are required |
| Retries do not consume budget | Retries add search calls and must count toward total request budget |
| Future timeout always stops I/O | HTTP/vector client timeouts are still needed; underlying tasks may keep running if cancellation is unsupported |
| More rounds always yield better answers | Extra rounds help only with clear continuation rules and specific missing evidence |
| A shared executor automatically ensures tenant fairness | Per-tenant quotas or scheduling are needed when tenants share resources |

## 20. Implementation Checklist

- [ ] Defined `maxExpandedQueries` and rules for counting the original query.
- [ ] Stripped blank and duplicate queries prior to retrieval.
- [ ] Set a maximum query limit per request.
- [ ] Set `maxParallelPerRequest` and configured an executor with a bounded queue.
- [ ] Bounded application-wide concurrency and provider quotas where needed.
- [ ] Defined `maxRetrievalRounds` and early-stopping conditions.
- [ ] Enforced `maxTotalSearchCalls` counting retries.
- [ ] Bounded per-query topK, total candidates, and context tokens.
- [ ] Configured per-query timeouts and overall request deadline.
- [ ] Handled partial errors, rejections, retries, and controlled cancellation.
- [ ] Deduplicated and fused rankings before building context.
- [ ] Applied the same authenticated backend tenant/ACL filters to all queries.
- [ ] Monitored queues, concurrency, latency, retries, candidates, and cost.
- [ ] Evaluated configuration using Recall@k, Precision@k, and answer quality.

Limiting parallel execution and retrieval counts lets query expansion boost coverage while keeping resource usage predictable. Manage query count, concurrency, retrieval rounds, and total search calls separately; use bounded executors, deadlines, and backpressure; and then merge results, deduplicate, and enforce candidate and context budgets. In Spring AI, `QueryExpander`, `DocumentRetriever`, and `RetrievalAugmentationAdvisor` provide the integration points, while the application defines request-wide limits and verifies behavior for its specific library version.
