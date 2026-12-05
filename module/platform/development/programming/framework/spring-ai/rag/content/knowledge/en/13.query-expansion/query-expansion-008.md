# Trading Off Higher Coverage Against Cost and Result Noise

In Retrieval-Augmented Generation (RAG), query expansion produces additional phrasings or related queries from an initial question to increase the likelihood of finding relevant documents. This technique helps when users use synonyms, alternative names, abbreviations, or phrasings different from the documentation. However, each extra query can bring additional search calls, duplicate candidates, and irrelevant content.

In the **SPRING_AI_RAG** module, query expansion should be evaluated as a trade-off between coverage, precision, latency, and cost. Increasing the number of queries does not automatically make the system better. A sound pipeline expands only with good reason, bounds candidate counts, merges results deliberately, and measures impact on a representative question set.

## 1. What Problem Does Query Expansion Solve?

Users and documents may express the same concept in multiple ways. For example, a user asks “how do I get a refund for an order?” while the documentation uses terms like “transaction reimbursement”, “refund”, or “refund process”. Searching with a single phrasing can miss the right passage if the embedding model or keyword index does not capture that relationship.

Query expansion creates additional variants to search across multiple phrasings:

~~~text
Original query:
How do I get a refund for an order?

Expanded queries:
1. How is the order refund process carried out?
2. How to refund a paid order.
3. Eligibility conditions and steps to reimburse a purchase transaction.
~~~

Queries can be executed separately or via a multi-query search mechanism. Results are then merged, deduplicated, and ranked to build a final evidence set.

Query expansion is especially useful when:

- Documents and users use different terminology.
- Abbreviations, full names, commercial names, or aliases exist.
- A business concept goes by different names across departments.
- The question is short and can be phrased in several equivalent search ways.
- The knowledge base spans multiple sources or document groups with differing terminology conventions.

Expansion does not fix every retrieval issue. If documents are unindexed, chunks are split poorly, or metadata filters wrongly exclude sources, adding more queries will not recover missing or inaccessible evidence.

## 2. Coverage vs. Result Noise

Two key concepts when evaluating query expansion are **recall** and **precision**.

- **Recall (coverage):** out of all relevant evidence that should be found, how much did the system retrieve?
- **Precision (accuracy):** out of all retrieved results, how many are actually relevant?

Query expansion typically aims to raise recall: each variant can surface documents missed by the original query. Yet overly broad or drifted phrasings can also pull in many irrelevant results, lowering precision.

For instance, the question “Account lockout policy on failed logins” might be expanded into:

- Number of wrong password attempts before locking an account.
- Account lockout procedure due to failed logins.
- How to unlock a user account.
- Policy protecting accounts against password-guessing attacks.

The first three queries can support facets of the question. The last query might pull in general login security documentation, even though the user only needed the lockout threshold and unlock procedure. Putting all results into the context can distract the model or cause it to answer more broadly than requested.

You can frame the goal with two questions:

1. Do the additional queries retrieve new evidence that the original query missed?
2. Is that new evidence relevant enough to justify the added cost and noise?

Higher recall is only valuable if the new evidence helps produce a more accurate answer. If recall rises while the context fills with redundant text, answer quality may not improve.

## 3. Why Does Query Count Increase Cost?

Suppose a question is expanded into \(m\) queries. If each query retrieves up to \(K\) results, raw candidates can reach \(m \times K\), before counting other search sources such as keyword search.

For example, with 4 queries and top K of 8:

\[
4 \times 8 = 32 \text{ raw candidates}
\]

However, unique results may be fewer because multiple queries hit the same chunk. Without deduplication, the same passage can occupy multiple context slots. Keeping everything forces the application to process more text and can blow past the token budget.

Overall cost can be pictured as:

~~~text
Total expansion cost
  = Cost of generating expanded queries
  + Search cost across all queries
  + Merging and deduplication cost
  + Reranking cost (if used)
  + Context token and generation cost
~~~

These components depend on architecture:

- Using a chat model to generate variants adds an extra model call plus input/output tokens.
- Running separate searches per variant increases requests to the vector store or search service.
- Running in parallel can keep latency near the slowest query, yet increases concurrency and load on the backend.
- Merging many candidates increases processing, sorting, and reranking cost.
- Longer context consumes more generation tokens and can increase latency.

Do not measure only the cost of the expansion step. Measure total cost per question alongside final answer quality.

## 4. Common Query Expansion Approaches

There are several strategies with different cost and control profiles.

| Strategy | How It Works | Advantages | Limitations |
|---|---|---|---|
| Synonym dictionary | Adds pre-managed equivalent terms | Fast, deterministic, easy to control | Requires maintaining dictionary; hard to cover all phrasings |
| Taxonomy expansion | Adds parent/child names or category concepts | Useful for structured domain terminology | Can over-broaden if taxonomy relationships are imprecise |
| LLM multi-query generation | Uses an LLM to generate equivalent phrasings | Flexible with natural language | Carries model cost and query drift risk |
| Entity/alias expansion | Replaces or adds full names, codes, and aliases | Useful for products, systems, and internal terms | Requires a reliable alias source |
| Template-based manual expansion | Uses templates for known question types | Predictable and easy to test | Less flexible for novel questions |

For example, an internal terminology dictionary can map “time off form” to “leave request”, “PTO request”, and “absence application”. If source documents consistently use a canonical term, alias expansion can boost recall without calling an LLM.

For complex natural-language questions, a language model can produce diverse phrasings. However, cap variant counts and require variants to keep the exact intent, subject, conditions, and scope of the original question.

## 5. Over-Expansion Causes Query Drift

**Query drift** happens when expanded queries gradually wander away from the initial need. Each variant may sound plausible while emphasizing a sub-topic or adding an unstated assumption.

Example:

~~~text
Original question:
Are probationary employees entitled to annual leave?

Variants:
1. Annual leave policy for probationary employees.
2. Eligibility conditions for annual leave during probation.
3. Leave entitlements and benefits package for new hires.
4. Rules on working hours, contracts, and insurance for new hires.
~~~

The first two variants stay close to the question. The third expands into general benefits; the fourth drifts even further. Results from the latter two variants may contain many documents that do not answer the annual leave question.

To limit drift:

- Require variants to keep the exact search intent.
- Preserve subject, conditions, negations, time milestones, and identifiers.
- Change only wording or equivalent terminology.
- Do not add sub-questions merely because they relate to a broader topic.
- Cap variant counts and drop variants nearly identical to the original query.
- Compare each variant against the original question before dispatching to the retriever.

If the user truly asked multiple independent questions, query decomposition is better suited than paraphrasing variants. Expansion should keep a single search goal and vary how that goal is expressed.

## 6. Choosing the Number of Expanded Queries

Variant count is an important parameter. Too few queries may fail to cover needed phrasings; too many increase cost, duplication, and noise.

There is no single right number for every system. You can start small—such as 2 or 3 extra variants—and evaluate on a real query set. This is an experimental starting point, not a Spring AI default or fixed recommendation.

Base your choice on:

- Degree of terminology ambiguity.
- Number of common aliases or phrasings.
- Diversity of document sources.
- Marginal recall gain from adding each variant.
- Result overlap rate across queries.
- Model, search, and reranking costs.
- API latency limits.

You can use an incremental strategy:

1. Run the original query.
2. If the query is clear and results are good enough, stop.
3. If there are signs of missing evidence or vocabulary mismatch, generate a few variants.
4. Search and merge candidates.
5. Expand further only if new results are likely to add needed evidence and budget permits.

This avoids expanding unconditionally on every request.

## 7. Adjusting top K with Query Count

If every variant fetches a large top K, the candidate pool balloons quickly. One way to control this is tuning K by query count or setting an overall candidate budget.

Example:

| Query Count | Top K per Query | Max Raw Candidates |
|---:|---:|---:|
| 1 (original only) | 10 | 10 |
| 2 | 6 | 12 |
| 3 | 5 | 15 |
| 4 | 4 | 16 |

This table simply illustrates keeping total raw candidates roughly similar. Actual top K must be tuned to retrieval quality, corpus size, and backend search behavior. Cutting K too aggressively can lose relevant evidence in a variant; keeping K too large pushes excessive noise into merging.

Another option is capping unique candidates after deduplication, then reranking that set. Whichever approach you pick, monitor recall before and after applying limits to verify whether evidence is dropped too early.

## 8. Merging Results, Deduplication, and Provenance

After running multiple queries, the system must merge the result lists. Do not sequentially concatenate every list straight into the context, because a single chunk can appear multiple times and ordering across lists is inconsistent.

A common workflow:

1. Collect results from the original query and variants.
2. Normalize chunk or document identifiers.
3. Remove duplicate records by stable ID or an appropriate content key.
4. Record which queries found each chunk and at what rank.
5. Fuse scores or rankings.
6. Rerank the unique candidate set if needed.
7. Select final chunks within the token budget and retrieval policy.

**Reciprocal Rank Fusion (RRF)** is a rank-based fusion method. For a document appearing in multiple lists, a composite score can be calculated as:

\[
RRF(d) = \sum_{q \in Q} \frac{1}{k + rank_q(d)}
\]

Where:

- \(d\) is a document or chunk.
- \(Q\) is the set of queries.
- \(rank_q(d)\) is the document's rank in the result list for query \(q\).
- \(k\) is a constant dampening the weight of top positions.

RRF lets you combine lists without directly comparing similarity scores across incompatible scales. However, a chunk matched by several near-duplicate queries does not necessarily carry more independent evidence; therefore, control variant quality and diversity.

When deduplicating, retain metadata about the source and the queries that matched the chunk. This supports observability, debugging, and evaluating which variants contribute new results.

## 9. Integrating Query Expansion in Spring AI

Spring AI provides query-expansion abstractions within the RAG pipeline. An expander can produce multiple queries from one Query for the retrieval step. In versions providing **QueryExpander** and **MultiQueryExpander**, applications can configure multi-query generation via a chat model and decide whether to retain the original query in the list.

Package names, builders, and how components connect to advisors or retrievers can vary across Spring AI releases. Check the API of your project's version. Conceptual example:

~~~java
// Illustrative configuration idea; verify API against your Spring AI version.
QueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();

List<Query> expandedQueries = queryExpander.expand(originalQuery);
~~~

Depending on the implementation, **numberOfQueries** may mean generated queries or total variant cap per the specific API. Check your version's contract to avoid confusing variant count with total queries including the original question.

After expansion, the application retrieves for each query, applies identical security filters, and merges results. Pseudocode example:

~~~java
// Pseudocode: retrieval fan-out and merge are application orchestration logic.
List<Query> queries = queryExpander.expand(originalQuery);

List<SearchResult> resultLists = new ArrayList<>();

for (Query query : queries) {
    SearchRequest request = SearchRequest.builder()
        .query(query.text())
        .topK(perQueryTopK)
        .filterExpression(mandatoryAccessFilter)
        .build();

    resultLists.add(retrievalService.search(request));
}

List<Document> candidates =
    resultMerger.deduplicateAndFuse(resultLists);

List<Document> selected =
    contextSelector.selectWithinTokenBudget(candidates);
~~~

This snippet illustrates application responsibilities; it does not imply classes like **SearchResult**, **resultMerger**, or **contextSelector** are standard Spring AI APIs. Specific VectorStores and retrievers may offer different orchestration mechanisms. What matters is enforcing mandatory filters on every sub-query and merging results before assembling context.

## 10. Keeping Access Policies Consistent Across All Queries

Query expansion may generate multiple variants, but must never alter permission scope. Every sub-query must inherit the initial request's security context.

For instance, a user in tenant **tenant-42** requests refund rules. Even if the model generates extra queries like “refund”, “transaction reimbursement”, and “money-back policy”, every query must stay restricted to the tenant and document groups the user is permitted to view.

Principles to uphold:

- Obtain tenant, principal, groups, and roles from a trusted authentication source.
- Build mandatory filters server-side before fanning out queries.
- Apply filters to vector search, keyword search, and any other retriever.
- Never let the model pick collections, namespaces, or tenants.
- Never treat user-supplied metadata or phrases as authorization proof.
- Strip unauthorized results before reranking, logging, caching, and context building.
- Partition caches by permission scope and query context.

If the backend cannot enforce a mandatory ACL condition, use isolation strategies or a controlled authorization layer before content crosses data boundaries. Never run an unrestricted query and filter only at the final step if unauthorized results could surface in intermediate components.

## 11. Example: Expanding Queries for Domain Terminology

Suppose a user asks:

~~~text
How many WFH days per month can an employee request?
~~~

The knowledge base might use “working from home” or “remote work” instead of “WFH”. Using only the original question may miss documents written with official terminology.

Possible queries:

1. How many days per month are employees allowed to work from home?
2. What is the monthly remote work day limit for employees?
3. How does the WFH policy specify maximum work-from-home days?

Each query searches an equivalent phrasing. Suppose the results are:

| Query | Primary Result | Notes |
|---|---|---|
| Original question | FAQ doc containing “WFH” | Finds partial content |
| Variant 1 | HR policy using “working from home” | Adds authoritative source |
| Variant 2 | Remote work guide | May overlap with variant 1 |
| Variant 3 | Internal memo about WFH | May be an outdated version |

After merging, the system must remove duplicate chunks, inspect version metadata, and prioritize active documents. If the third variant only locates an old memo, do not insert it into context simply because it is a new hit. More sources do not equal better evidence quality.

## 12. Measuring Marginal Contribution of Each Variant

Instead of comparing only the original query against the entire expanded set, measure each variant's contribution. This shows which variants actually uncover new evidence.

For each variant, track:

- Newly discovered unique chunks.
- Relevant chunks per evaluation labels.
- Overlap rate with already-retrieved results.
- Candidate tokens added.
- Improvement in Recall@K or post-merge retrieval metrics.
- Added cost and latency.

Example:

| Step | New Unique Chunks | New Relevant Evidence | Overlap Rate |
|---|---:|---:|---:|
| Original query | 8 | 5 | — |
| Add variant A | 4 | 2 | 50% |
| Add variant B | 2 | 0 | 75% |
| Add variant C | 1 | 0 | 90% |

In this example, variant A adds two pieces of relevant evidence. B and C mostly yield duplicates or irrelevant hits. The system could stop after A once quality targets are met, reserving remaining budget for reranking or generation.

This is the **marginal gain** lens: the benefit of a new query must be weighed against the added cost of running that query.

## 13. Stopping Strategies and Retrieval Budgets

A pipeline can enforce explicit bounds:

- Maximum variant count.
- Total search calls.
- Total unique candidates.
- Maximum tokens allocated to context.
- Time budget for expansion and retrieval.
- Concurrency and retry caps.

Expansion can stop when:

- Sufficient relevant evidence has been found per evaluation criteria.
- New variants add no relevant chunks.
- Duplication rate climbs high.
- Token, time, or request budgets are nearly exhausted.
- New queries start drifting from the original intent.

An adaptive stopping mechanism can operate in a loop:

~~~text
Original query
    |
    v
Search and evaluate results
    |
    v
Sufficient evidence?
   / \
 Yes  No
 |      |
Stop   Generate next variant
        |
        v
   Search, dedup, and evaluate
        |
        v
   Budget left and marginal gain?
       / \
     Yes  No
     |      |
   Loop   Stop
~~~

Evaluating “sufficient evidence” can rely on calibrated metrics, reranker signals, or business criteria. Do not rely on one universal similarity threshold across all models and vector stores without evaluation.

## 14. Evaluating Expansion on a Benchmark Query Set

To know whether query expansion helps, build a question set with ground-truth relevance judgments. Each question should list relevant documents or chunks, optionally with relevance grades.

The evaluation set should include:

- Questions using synonyms or aliases different from the documents.
- Questions containing abbreviations and full names.
- Questions in a different language from the documents.
- Questions with proprietary business terms.
- Already-clear questions to test whether expansion hurts precision.
- Questions with no supporting evidence in the corpus.
- Questions with conditions, negations, codes, and numbers needing exact preservation.

Compare at least these configurations:

| Configuration | Execution | Purpose |
|---|---|---|
| A | Original query only | Baseline |
| B | Original query + 1 variant | Measure small expansion gain |
| C | Original query + 2 or 3 variants | Measure added gain and cost |
| D | Expansion + dedup + rank fusion | Measure merging impact |
| E | Conditional expansion with budget caps | Measure operational efficiency |

Hold chunking, embedding model, vector store, filters, total top K, reranker, and generation model fixed across configurations. Changing multiple components at once makes it impossible to attribute changes to expansion.

Metrics to monitor:

- Recall@K and Precision@K.
- MRR or nDCG to assess ranking.
- Context precision and context recall.
- Chunk duplication rate.
- Unique candidates per query.
- Fraction of variants producing new relevant evidence.
- Answer faithfulness and citation correctness.
- Latency, tokens, request count, and cost per successful question.

Inspect both retrieval quality and final answers. Expansion may raise recall while widening context; the generation model can get distracted or pick the wrong document version if reranking and source filtering are weak.

## 15. Latency and Cost Optimization

Query expansion increases sequential latency if queries execute one after another. Running in parallel lowers overall wait time but raises concurrent requests and quota risk.

Optimization tactics:

1. Trigger expansion only for query groups prone to terminology mismatches.
2. Prefer pre-built alias dictionaries and taxonomies before calling an LLM.
3. Cap variant counts and total candidates.
4. Run in parallel within provider concurrency limits.
5. Use timeouts and cancel remaining queries once budget runs out or results suffice.
6. Deduplicate before reranking to avoid paying ranking costs on the same chunk repeatedly.
7. Cap total context tokens and prioritize authoritative sources.
8. Cache variants for stable queries, partitioned by context and data policy.
9. Track cost per evidence-backed answer, not just cost per request.

If a question recurs frequently with stable aliases, caching or dictionaries can cut LLM calls. For conversation-history-dependent questions, never cache solely on short text because identical sentences carry different meanings across conversations.

## 16. Pipeline Observability and Investigating Poor Results

To understand whether expansion helps or adds noise, trace every stage rather than looking only at final answers.

Useful telemetry:

- Whether the original question was normalized.
- Counts of generated and dropped variants.
- Expansion prompt version and model.
- Duration and tokens for variant generation.
- Retrieval request count, per-request latency, and error codes.
- Raw candidates, unique candidates, and duplication rate.
- Merged results, ranks, and reranking outcomes.
- Final context token count.
- Confirmation that tenant/ACL filters ran on every branch.
- Latency, cost, and sampled evaluation scores.

Never log full sensitive content or conversation history in default logs. Log query IDs, chunk IDs, counts, variant codes, statuses, and error codes; if query text must be logged for debugging, enforce access policies and retention limits.

When expansion worsens results, inspect in order:

1. Do variants still preserve original intent and conditions?
2. Did any variant drift into another topic?
3. Did result counts grow mainly from new chunks or duplicate records?
4. Did the merger lose strong rankings from the original query?
5. Did the reranker prioritize the right evidence and version?
6. Did context exceed budget or include too many unrelated sources?
7. Were security filters applied consistently across every branch?

Retaining the original query and per-result provenance makes bugs reproducible, enables baseline comparisons, and lets you disable harmful variants without turning off all expansion.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Generating too many variants | Increases requests, latency, and cost | Cap query counts and budgets |
| Variants drift from original question | Pulls in irrelevant documents | Check semantic drift and keep conditions |
| Dropping the original query | Risk losing best baseline hits | Include original query in merging |
| Concatenating results without dedup | Duplicate chunks crowd context | Deduplicate by stable ID |
| Treating similarity scores across queries as equal scale | Inconsistent rankings | Use rank fusion or calibrated normalization |
| Large top K for every variant | Candidate pool balloons fast | Split K budget or cap total candidates |
| Measuring only recall | Context may contain heavy noise | Measure precision, context quality, and answer quality |
| Expanding without uniform ACLs | Risk leaking data via one search branch | Enforce mandatory filters on every query |
| Caching without context | Wrong variants applied to different questions | Partition cache by context and version |
| Not measuring marginal gain | Keeps querying despite zero new evidence | Track marginal gain and stop adaptively |

## 18. Query Expansion Deployment Checklist

Before enabling expansion in a Spring AI RAG pipeline, verify:

- The retrieval problem expansion is meant to solve is clearly identified.
- An original-query-only baseline exists for comparison.
- The expansion strategy fits terminology sources and query patterns.
- Variant count is bounded and preserves search intent.
- Subject, negations, conditions, dates, codes, and numbers are preserved.
- The original query is retained in the result set.
- Every retrieval branch enforces identical tenant, ACL, and mandatory filters.
- Results are deduplicated and merged prior to context assembly.
- Top K, candidate counts, concurrency, latency, and context tokens are bounded.
- Stopping criteria exist for low marginal gain or exhausted budgets.
- Evaluation covers Recall@K, Precision@K, rankings, context, and answers.
- Query counts, duplication rates, latency, and cost are monitored in production.
- Caches and logs comply with data protection policies.

Query expansion helps RAG uncover multiple phrasings of a single information need and can boost evidence coverage. That gain stays sustainable only when variant counts are controlled, duplicates are stripped, rankings are merged sensibly, and every query maintains identical security boundaries. In Spring AI, treat expansion as a budgeted retrieval step: expand only when evaluation data proves the added evidence outweighs the cost and noise it introduces.
