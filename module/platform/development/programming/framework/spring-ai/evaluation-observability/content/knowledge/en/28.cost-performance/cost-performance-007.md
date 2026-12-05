# Optimizing Caching, Batching, and Context Size Based on Metrics

## 1. Why Optimize Based on Metrics?

A Spring AI application can incur high costs and respond slowly because the same content gets embedded repeatedly, identical queries repeat, the model has to read long histories, retrieval returns too many chunks, or evaluators process every item one by one. Caching, batching, and context optimization can cut usage, latency, and infrastructure load.

However, blind optimization can degrade quality: response caches serve stale data, semantic caches confuse similar-looking questions, batching adds wait time, context compression drops key evidence, or low top-k causes RAG to miss documents.

Therefore, start from telemetry and evaluations:

- Identify which operations dominate cost and latency.
- Measure repetition frequency and reusability.
- Separate cache hits, cache misses, and cache bypasses.
- Measure batch size, queue wait, throughput, and errors.
- Measure token counts across each context section.
- Check quality, groundedness, factual correctness, and task success after every change.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, the goal is reducing cost per successful task and latency while preserving quality gates. Caching, batching, and context budgets must be versioned, observed, and tested as part of the pipeline.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish application response caches, semantic caches, embedding/retrieval caches, and provider prompt caches.
2. Design cache keys, TTLs, versioning, invalidation, and tenant isolation.
3. Measure cache hit rate, avoided cost, stale hits, and cache correctness.
4. Prevent cache stampedes, cache poisoning, and stale responses.
5. Design batching for embeddings, evaluations, and provider batch APIs.
6. Balance batch size, queue delay, throughput, and partial failures.
7. Allocate context budgets across system prompts, history, tools, retrieval, and outputs.
8. Optimize chunking, top-k, reranking, deduplication, and history compression.
9. Run benchmarks/ablations with quality guardrails prior to rollout.

## 2. Three Levers and Their Distinct Effects

| Lever | Primarily reduces | Primary risks |
|---|---|---|
| Caching | Repeated computation/usage, latency for reusable data | Stale data, wrong scope, cache misses/poisoning |
| Batching | Request overhead, scheduling, and per-item processing costs | Queue delay, batch failures, memory spikes |
| Context optimization | Input tokens, attention load, and processing time | Dropped evidence, missing history, wrong answers |

~~~mermaid
flowchart TD
    A["Observe cost, latency and quality"] --> B["Find repeated work"]
    B --> C["Cache eligible results"]
    A --> D["Find per-item overhead"]
    D --> E["Batch compatible operations"]
    A --> F["Measure context token breakdown"]
    F --> G["Reduce redundant context"]
    C --> H["Evaluate quality and task success"]
    E --> H
    G --> H
    H --> I{"Quality gates and SLO pass?"}
    I -->|Yes| J["Canary and monitor"]
    I -->|No| K["Rollback or refine"]
~~~

Do not enable all three optimizations simultaneously by default. Change one group at a time or run ablations to isolate where gains come from and catch trade-offs.

## 3. Measure a Baseline Before Adding Caching or Batching

Record a baseline on the same dataset, workload, and version:

| Group | Metrics |
|---|---|
| Usage | Input/output/cached tokens, embedding tokens, model calls/task |
| Cost | Cost/attempt, cost/successful task, cost by operation |
| Latency | End-to-end p50/p95/p99, TTFT, retrieval/model/tool latency |
| Cache | Hit/miss, or potential repetition rate if no baseline cache exists |
| Batch | Items/request, batch wait, throughput, and error rate |
| Context | System/tool/history/retrieval/output token budgets |
| Quality | Relevance, groundedness, factual correctness, retrieval recall, tool correctness |

Measure across simple, RAG, tool, long-context, and high-risk cohorts. A system-wide average can hide the fact that caching helps only one task type or that context optimization hurts long-context cases.

### Break Down Tokens by Source

At minimum, separate:

- System/developer instructions.
- Tool definitions/schemas.
- Conversation history.
- Retrieved documents/chunks.
- User input.
- Output allowance and actual output.

Tracking only total input tokens does not tell you whether to trim history, tool schemas, or retrieval context.

## 4. Distinguishing Cache Types

The word "cache" covers very different mechanisms with different semantics:

| Type | What is stored? | Does a cache hit skip model generation? |
|---|---|---|
| Exact response cache | Complete result for identical input/key | Yes |
| Semantic response cache | Result for semantically close questions | Yes, if policy permits |
| Embedding cache | Computed vector for processed content | Skips only the embedding call |
| Retrieval cache | Search results/chunks for a query and filter | Skips only the corresponding retrieval |
| Reranking cache | Document ranking/scores for a query-document set | Skips only the reranker |
| Tool result cache | Reusable read-only tool outputs | Skips the tool call |
| Provider prompt cache | Provider-stored/reused prompt prefix | No; the model still generates |

One request can hit multiple cache layers. Record which layer hit and which operations were skipped to compute avoided costs accurately.

## 5. Exact Response Cache

An exact response cache returns a stored output when a new request produces the exact same cache key. It fits:

- FAQs with stable content/versions.
- Public lookup results that rarely change.
- Deterministic outputs or outputs safe to reuse.
- Evaluation fixtures with fixed inputs and candidate versions.

Do not cache every answer solely by question text. Outputs can depend on tenant, authorization, time, order data, locale, tool state, or prompt/model versions.

### Conditions for Safe Caching

- Inputs and every variable affecting output are included in the key or version.
- User/tenant/permission scopes are isolated.
- TTL matches source freshness.
- Invalidation runs when source data or policies change.
- High-risk/current-state queries can bypass the cache.
- Cache metadata is recorded to audit versions and hits/misses.

### Cache Keys Must Capture Full Semantics

Example logical key:

~~~text
response-cache:v4:
  tenantScope:
  locale:
  normalizedInputHash:
  systemPromptVersion:
  modelDeployment:
  toolPolicyVersion:
  knowledgeSnapshot:
  responseSchemaVersion
~~~

Do not put raw prompts or PII directly in keys unnecessarily. Use a keyed HMAC/hash with a managed secret and deterministic canonicalization. Hashing does not replace encryption or access control for cached values.

## 6. Semantic Cache

A semantic cache looks up previous results whose embeddings are sufficiently close to a new query. It helps when users phrase the same intent differently and the true answer is genuinely equivalent.

Example:

- "What are support team hours?"
- "When does customer support close?"

Both queries can share an answer if policy, locale, tenant, and timing do not alter the outcome.

### Semantic Similarity Does Not Guarantee Equivalent Answers

Two sentences can have nearly identical embeddings yet differ critically in:

- Negation: "eligible for refund" vs. "not eligible for refund."
- Entities: different order IDs or customer names.
- Time: "today" vs. "yesterday."
- Permissions: identical question from different tenants/users.
- Quantities/units: 10 days vs. 10 hours.
- Current state: order delivered vs. in transit.

Consequently, semantic caches need dataset-calibrated thresholds, entity/slot checks, freshness checks, and authorization checks. Queries about personal state or fast-changing data usually must bypass the cache or revalidate against the source of truth.

### Policy for Semantic Hits

1. Compute query embedding with the recorded model/version.
2. Search candidate cache entries within the matching tenant/security scope.
3. Check the similarity threshold and hard constraints.
4. Check TTL and knowledge/prompt/policy versions.
5. Verify slots/entities and freshness if required.
6. Return the cached answer only when policy allows; otherwise run the normal pipeline.

Do not tune thresholds purely to boost hit rate. Optimize against false-hit rate and task success.

## 7. Embedding Cache

An embedding cache stores computed vectors for content. It reduces cost and latency when:

- Documents are re-ingested with unchanged content.
- Multiple cases share identical queries/templates.
- An evaluation dataset iterates across multiple candidates.
- Batch ingestion retries after partial failure.

Cache keys should include:

- Provider/model/deployment.
- Embedding dimensions and output format.
- Preprocessing/normalization version.
- Content hash.
- Tenant/data-classification scope if vectors represent private data.

If you change the embedding model or dimensions, old vectors cannot be reused automatically. If chunking changes, chunk content hashes change too. Versioned keys prevent mixing incompatible vector spaces.

### Caching Document Embeddings by Content Hash

~~~yaml
embeddingCacheEntry:
  keyVersion: embedding-v3
  provider: provider-a
  model: embedding-model-x
  dimensions: 1024
  preprocessingVersion: normalize-v2
  contentHash: sha256:example-hash
  vectorRef: vector-object-001
  createdAt: 2026-11-27T10:00:00Z
  expiresAt: null
~~~

Illustrative schema. Do not store raw documents in cache metadata; the vector/data store must enforce proper ACLs, encryption, and retention.

## 8. Retrieval and Reranking Caches

A retrieval cache stores search results for a specific query/filter/index state. Cache keys should consider:

- Tenant/ACL scope.
- Query hash or query embedding version.
- Vector index/collection version.
- Metadata filters.
- Top-k and search mode.
- Embedding model/version.
- Reranker model/version and rerank parameters if caching reranked results.
- Knowledge snapshot or index generation.

Omitting ACLs or metadata filters from the key can leak another tenant's documents or documents a user is no longer authorized to view.

### Invalidation When the Index Changes

When ingesting/updating/deleting documents:

- Increment the index generation/version.
- Invalidate caches by collection/tenant if needed.
- Or embed the generation in keys so stale entries automatically miss.
- For deletions or permission revocations, invalidation must meet policy timeliness requirements.

Do not rely solely on long TTLs when access permissions or content can be revoked.

## 9. Tool Result Cache

Tool result caching is safe only when you understand the tool's semantics.

| Tool | Cache suitability |
|---|---|
| Public catalog lookup | Cacheable by version/TTL |
| Rarely changing config read | Cacheable with invalidation |
| Inventory lookup | Short TTL or revalidate |
| Account balance lookup | Usually requires fresh data and authorization |
| Create order / send email | Never cache to skip side effects |
| Payment / state update | Never cache execution results to replay as a new write |

For read tools, keys must include tenant, authorization scope, resource ID, filters, and data version. For write tools, use idempotency keys to prevent duplicate execution; that is an idempotency safeguard, not a response cache substituting for side effects.

## 10. Provider Prompt Caching

Some providers support caching prompt prefixes or cached input tokens. When a stable prefix is reused, the provider may bill cached input at a lower rate or reduce latency. The model still runs generation for the current request.

Distinguish:

- Application response cache hit: returns a stored output, usually without calling the model.
- Provider prompt cache hit: still calls the model and receives a newly generated output; only part of the input is reused/billed differently by the provider.

### Structuring Prompts to Maximize Cacheability

- Place system instructions and static content at the beginning if the provider requires prefix matching.
- Keep prefix ordering consistent across requests.
- Put variable data like the current user query, timestamps, and request-specific facts at the end.
- Avoid injecting random IDs or timestamps inside the stable prefix.
- Verify minimum prefix length, cache retention, and provider-specific rules.

Prompt caching behavior varies across providers, models, and APIs. Verify documentation and usage metadata for your actual deployment; do not assume Spring AI enables it automatically or that every provider shares identical semantics.

## 11. Cache Keys, Canonicalization, and Versioning

A cache key is the contract defining when two computations can share a result. A key missing an output-affecting input causes false hits; a key packed with unstable values causes perpetual cache misses.

### Canonicalization

Before hashing:

- Normalize encoding and Unicode consistently.
- Normalize whitespace when whitespace does not alter semantics.
- Preserve case sensitivity when required by the domain.
- Sort map/filter fields deterministically.
- Normalize numbers, dates, and locales.
- Do not strip punctuation or stop words arbitrarily, as doing so can change meaning.

Canonicalization must be versioned. Whenever normalization logic changes, bump the key version to avoid reading entries created under old semantics.

### Cache Keys Are Not Authorization

Including a tenant ID in a key partitions namespaces, but it does not prove the current caller is authorized to read the value. On a cache hit, still enforce authorization for the current request or restrict access to a properly ACL-protected namespace.

Never trust a client-supplied tenant ID or role without server-side authentication. Never use cache keys as a substitute for access control.

## 12. TTL, Invalidation, and Freshness

TTL is the maximum age of a cache entry. Appropriate TTLs depend on data volatility and the consequences of serving stale data.

| Data | Recommended TTL/policy |
|---|---|
| Versioned public FAQ | Longer TTL; invalidate when content publishes |
| Product catalog | By catalog version or short TTL |
| Query embedding | Longer if model/preprocessing are unchanged |
| Retrieval result | Shorter, governed by index freshness and ACLs |
| Inventory/status | Very short or revalidate |
| Account balance/permissions | Avoid stale caches; verify source of truth |
| Tool write operations | Never cache to skip execution |

TTL is a safety net, not a complete invalidation strategy. For content updates, deletions, or permission revocations, event-driven invalidation or generation versions may be required.

### TTL Jitter

If thousands of entries are populated together at deploy time and expire simultaneously, the cache can trigger an expiry storm. Adding bounded random jitter to TTLs spreads out refreshes.

### Stale-While-Revalidate

For data that tolerates brief staleness:

1. Return the entry if still within the stale window.
2. Have a single worker refresh the entry asynchronously in the background.
3. Store the updated entry after validation.
4. Stop serving stale entries past the maximum stale age.

Do not apply this to authorization, balances, payments, or high-consequence state where business rules demand strict freshness.

## 13. Cache Stampedes, Single-Flight, and Negative Caching

A cache stampede occurs when a popular key expires and many concurrent requests hit the origin simultaneously to recompute it. The model/provider/database absorbs a load burst right when the cache stops protecting it.

Mitigations:

- Single-flight: only one computation runs for a refreshing key while concurrent requests await the same result.
- Distributed locks/leases when multiple instances refresh.
- TTL jitter to avoid synchronized expirations.
- Pre-warming popular keys on deployment when safe.
- Stale-while-revalidate for staleness-tolerant data.
- Bounded refresh concurrency and timeouts.

### Negative Caching

You can briefly cache "not found" outcomes to avoid repeating queries for nonexistent items. However, negative caches need short TTLs and invalidation when the resource is created.

Never cache transient errors, timeouts, 429s, or authorization failures as valid results. Caching errors prolongs a temporary outage long after the provider recovers.

### Distinguish Cache Misses from Source Failures

Record explicitly:

- Miss: no entry exists for the key.
- Expired: entry exceeded TTL.
- Invalidated: entry was explicitly invalidated.
- Bypass: policy disallowed caching.
- Load error: origin failed to return data.
- Serialization error: failed to read/write cached value.

Do not lump every non-hit into `miss`, or you will struggle to notice when the cache backend itself is failing.

## 14. Measuring Cache Effectiveness

Basic hit rate:

\[
\mathrm{Hit\ rate} =
\frac{\mathrm{cache\ hits}}
{\mathrm{hits}+\mathrm{misses}}
\]

A high hit rate is not automatically good. If cache hits serve wrong or stale data, the optimization has failed.

Also track:

| Metric | Meaning |
|---|---|
| Hit rate by cache layer | Shows which layer pays off |
| Miss reason | `cold`, `expired`, `invalidated`, `bypass` |
| Hit latency | Time to fetch cached value |
| Origin latency avoided | Upstream latency saved |
| Avoided tokens/calls | Skipped model/embedding/tool calls |
| Avoided cost | Estimated spend avoided |
| Stale hit rate | Share of stale entries served within policy |
| False-hit/correction rate | Cache hits later found incorrect |
| Eviction rate | Entries evicted due to memory/size limits |
| Refresh failures | Failed background/origin refreshes |

### Calculating Avoided Cost

If a response cache hit replaces a pipeline with average cost `C_origin`:

\[
C_{\mathrm{avoided}} =
N_{\mathrm{valid\ hits}} \times C_{\mathrm{origin}}
\]

Subtract cache infrastructure and refresh costs:

\[
\mathrm{Net\ savings} =
C_{\mathrm{avoided}} -
C_{\mathrm{cache\ infra}} -
C_{\mathrm{refresh}}
\]

This is an estimate; use the usage/cost ledger to measure skipped operations accurately. Provider prompt caching works differently: generation still runs and incurs cost, with only the cached input bucket billed at a distinct rate.

## 15. Cache Economics Example

Suppose a cohort receives 100,000 requests/day. Valid response cache hit rate is 30%; average origin pipeline cost is 0.004 USD; cache infrastructure and refresh cost is 20 USD/day.

Requests served from cache:

\[
100{,}000 \times 0.30 = 30{,}000
\]

Avoided origin cost:

\[
30{,}000 \times 0.004 = 120\ \mathrm{USD/day}
\]

Estimated net savings:

\[
120 - 20 = 100\ \mathrm{USD/day}
\]

If the false-hit rate is 0.5%, roughly 150 wrong responses occur among those 30,000 hits. In a high-risk workflow, that quality cost can outweigh the 100 USD savings. Therefore, track false-hit/correction rates and quality gates alongside hit rate.

The numbers above are hypothetical illustrations, not provider pricing.

## 16. Spring Caching and the Cache Abstraction

In Spring applications, you can use the Spring Cache abstraction to decouple business logic from the cache provider. The backend can be Caffeine, Redis, or another implementation suited to your architecture.

Example service caching public catalog lookups:

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class PublicCatalogService {

    private final CatalogRepository repository;

    PublicCatalogService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "public-catalog",
            key = "#catalogVersion + ':' + #locale")
    CatalogView load(String catalogVersion, String locale) {
        return repository.load(catalogVersion, locale);
    }
}
~~~

This is an illustrative example. Configure `CacheManager`, TTLs, serialization, eviction, and metrics for your backend. Never apply cache annotations mechanically to methods with side effects or security-context dependencies omitted from the key.

### Cache Configuration

~~~yaml
spring:
  cache:
    type: caffeine
~~~

Exact properties and behavior depend on Spring Boot/Spring Framework versions and the cache provider. Production configurations should bound maximum size/weight, expiration, serialization compatibility, and observability.

### Note on Proxies

Spring caching annotations are typically applied via proxies. Self-invocation within the same bean can bypass the proxy so cache advice does not run as expected. Verify invocation paths and integration tests rather than seeing an annotation and assuming caching works.

## 17. What Is Batching and When Should You Use It?

Batching groups multiple compatible items into a single operation to cut request overhead or leverage provider batch APIs.

Good fits:

- Document embeddings when ingesting many chunks.
- Evaluation cases sharing the same evaluator/configuration.
- Reranking multiple query-document pairs when the API supports batching.
- Batched database/vector writes.
- Provider batch APIs for offline workloads that tolerate higher latency.

Do not pack multiple unrelated user questions into one prompt solely to cut HTTP requests if that breaks semantics, privacy boundaries, or per-output evaluation.

### Benefits and Trade-offs

| Benefit | Trade-off |
|---|---|
| Lower request overhead | Waiting to form a batch adds latency |
| Higher throughput | Larger memory/buffers |
| Access to provider batch pricing | Batch APIs may run asynchronously/slower |
| Less scheduling/connection overhead | A single batch failure can impact many items |
| Efficient vector store writes | Retries and partial results become more complex |

Batch size must be measured on real workloads. The largest batch is not necessarily optimal.

## 18. Micro-Batching and Batch Windows

Micro-batching collects items over a short window or until reaching batch capacity:

- Flush when max items are reached.
- Flush when max tokens/bytes are reached.
- Flush when the batch window expires.
- Flush early when an item's deadline approaches.

~~~mermaid
flowchart TD
    A["Incoming items"] --> B["Bounded batch buffer"]
    B --> C{"Max items/tokens reached?"}
    C -->|Yes| E["Dispatch batch"]
    C -->|No| D{"Batch window expired?"}
    D -->|Yes| E
    D -->|No| B
    E --> F["Provider / VectorStore"]
    F --> G["Map results to item IDs"]
    G --> H["Persist per-item outcome"]
~~~

### Batch Windows Affect Latency

Longer batch windows improve batch packing but force the first item to wait the longest. For online user-facing requests, windows must usually be tiny or limited to operations with generous deadlines. For offline embedding/evaluation, longer windows are acceptable.

Record queue wait separately from provider processing time. Measuring only total batch latency hides whether delays come from batch assembly or the provider.

## 19. Embedding Batching

Embeddings are a common batching candidate because many independent documents/chunks can be processed in a single batch request when supported by the provider.

Before batching:

- Check max inputs per request.
- Check max tokens per input and across the entire batch.
- Normalize text and metadata.
- Attach a stable item ID to map outputs back to the right document/chunk.
- Separate items belonging to different tenant/security domains when required by policy.
- Deduplicate by content hash before calling the provider.

### Do Not Confuse Batch Size with Concurrency

Batch size is the number of items inside one request. Concurrency is the number of batch requests in-flight. With batch size = 100 and concurrency = 10, up to 1,000 items may be processing simultaneously.

Cap all of:

- Max items/batch.
- Max tokens/batch.
- Max batches in-flight.
- Max total tokens in-flight.
- Max buffer bytes and queue wait.

### Partial Failures

If a provider fails an entire batch, retrying the whole batch can re-bill items the provider already processed. If the API returns per-item results, persist outcomes per item and retry only failed items. Use idempotency/request IDs when supported by the provider.

## 20. Batching Evaluations and Judges

Evaluation cases can be batched when the evaluator API supports multiple independent inputs. This lowers overhead and boosts throughput, provided you ensure:

- Outputs still map back to each individual case ID.
- One failing case does not discard results for other cases if the API supports partial results.
- Context from one case never leaks into another case.
- Prompt/rubric/evaluator versions match across the batch.
- Output schemas validate each individual item.
- Judges are not biased by seeing other cases' answers alongside the target case.

When an LLM judge evaluates multiple cases in a single prompt, watch for cross-case contamination. If the judge returns a JSON array, validate item count, unique IDs, and schema before persisting results.

### Offline Batch APIs

Some providers offer asynchronous batch APIs suited to evaluation/offline workloads:

- Pricing may differ from synchronous APIs.
- Completion times can be much longer.
- Jobs may require polling or webhooks.
- Cancellations and partial failures carry distinct semantics.
- Results might arrive after the run's deadline.

Use them only when evaluation latency SLAs allow. Never route synchronous user-facing requests onto an async batch API without changing the product contract.

## 21. Measuring Batching Effectiveness

Do not measure only items per batch. Track:

| Metric | Meaning |
|---|---|
| Batch size | Actual items per batch |
| Batch fill ratio | Batch size / configured maximum |
| Batch wait | Time an item waits to be batched |
| Provider processing time | Time provider spends processing the batch |
| Throughput | Items completed per second/minute |
| Cost per item | Total cost divided by valid items |
| Partial failure rate | Share of failed items inside batches |
| Retry amplification | Extra operations generated by retries |
| Memory/buffer utilization | Memory consumed by pending batches |

### Batch Fill Ratio

\[
\mathrm{Fill\ ratio} =
\frac{\mathrm{actual\ items\ in\ batch}}
{\mathrm{configured\ max\ items}}
\]

Low fill ratios can stem from overly short batch windows or sparse traffic. High fill ratios are not automatically good if queue wait and tail latency degrade.

### Comparing Batch Sizes

Test several batch sizes—such as 8, 16, 32, and 64 items—under the same workload and provider tier. Compare throughput, p95 wait, cost/item, error rates, and memory. Pick the operating point meeting latency/SLOs, not necessarily the largest batch.

## 22. Error Handling and Retries in Batches

Batches can fail at multiple levels:

- Request-level failure: the entire batch is rejected.
- Item-level failure: some items fail while others succeed.
- Partial response: missing item IDs or invalid outputs.
- Timeout/unknown: unclear how much the provider processed.
- Persistence failure: provider returned results, yet the app failed to store them.

### Retry Rules

1. Persist the batch ID and list of item IDs before dispatching.
2. Persist the provider request/job ID.
3. Parse and validate each item's output.
4. Mark `success`/`failure`/`pending` per item.
5. Retry only retryable subsets when provider semantics permit.
6. Never retry write operations without an idempotency key.
7. Reconcile unknown outcomes before forming a new batch if double-billing is possible.

If a provider only supports all-or-nothing batches, retrying the whole batch may be necessary, using idempotency/job status APIs if available. Never assume a timed-out batch request went unprocessed by the provider.

### Batch Size and Blast Radius

Larger batches expand the blast radius of a single request-level failure. For critical workflows, use smaller batches or sub-batch checkpoints to contain blast radius.

## 23. Allocating the Context Window

The context window is the total token ceiling a model can process in one request according to model/API semantics. Never consume the entire context window with input, because you also need an output allowance and potentially token/metadata overhead.

A general budget:

\[
T_{\mathrm{input\ budget}} =
T_{\mathrm{context\ limit}}
- T_{\mathrm{output\ reserve}}
- T_{\mathrm{provider\ overhead}}
- T_{\mathrm{safety\ margin}}
\]

Input budget allocation:

\[
T_{\mathrm{input}} =
T_{\mathrm{system}} +
T_{\mathrm{tools}} +
T_{\mathrm{history}} +
T_{\mathrm{retrieval}} +
T_{\mathrm{user}}
\]

Measure each component using a model-appropriate tokenizer or post-request usage metadata. Character count is not an accurate token count.

### Example

Suppose a model has a 32,000-token context limit, output reserve of 2,000, provider overhead of 500, and safety margin of 1,500:

\[
T_{\mathrm{input\ budget}} =
32{,}000 - 2{,}000 - 500 - 1{,}500
= 28{,}000
\]

If system/tool definitions use 3,000 tokens and user input uses 1,000, 24,000 tokens remain for history and retrieval. This is an illustrative budget; real limits depend on the model, deployment, and API.

## 24. Measuring Token Breakdown by Section

Log token estimates before calling the model and actual usage after the response:

| Component | Metrics |
|---|---|
| System/developer prompt | Tokens and version |
| Tool schemas | Tokens, tool count, and schema version |
| Conversation history | Tokens before/after compression |
| Retrieved context | Tokens, chunks, documents, source IDs |
| User input | Tokens |
| Output | Reserved and actual output tokens |
| Total | Estimated input, actual input/output |

Compare estimated vs. actual usage to calibrate tokenizers/counters. Some providers add hidden/system overhead or count tool schemas separately; record the usage source explicitly.

### Token Budgets Need Task-Specific Policies

Simple answers may need zero retrieval. RAG tasks may allocate most of the budget to evidence. Tool workflows must reserve tokens for tool schemas and tool results. Do not enforce one rigid split across every task type.

## 25. Optimizing Retrieval Context from Metrics

Retrieval context is often the fastest-growing input segment when top-k is large or chunks overlap. Measure:

- Number of retrieved documents/chunks.
- Tokens per chunk and total retrieval tokens.
- Recall@k / expected evidence recall.
- Context precision/relevance.
- Duplicate/overlap ratio.
- Reranker score distribution.
- Groundedness/factual correctness.
- Retrieval latency and reranking latency.

### Choosing Top-k with a Quality-Cost Curve

Run the same dataset across `k = 2, 4, 6, 8, 12` or other suitable values. For each `k`, measure evidence recall, groundedness, answer correctness, input tokens, cost, and latency.

Do not shrink `k` solely because input tokens drop. Pick the smallest `k` that still clears retrieval/quality gates across every cohort. Some tasks naturally require more evidence than others.

### Dynamic Top-k

You can adapt `k` based on:

- Retrieval confidence and score gaps.
- Number of evidence sources needed.
- Query/task type.
- Risk level.
- Remaining context budget.

When confidence is low, you can broaden retrieval or ask for clarification. Never grow `k` unboundedly; enforce max chunks/tokens and deadlines.

## 26. Chunking and Overlap

Chunking impacts both recall and context cost:

- Chunks too small: lack surrounding context, increase chunk count and metadata overhead.
- Chunks too large: pack irrelevant text, raise token costs.
- Overlap too large: duplicate text, inflate context tokens.
- Overlap too small: sever relationships between boundary sentences/paragraphs.

### Evaluating Chunking on a Dataset

Create candidate chunking configs:

- Chunk size in tokens.
- Overlap in tokens or percentage.
- Boundaries by paragraph/heading/semantic sections.
- Metadata fields.
- Parent-child retrieval strategy.

Measure:

- Expected evidence recall.
- Context precision.
- Chunks per query.
- Total retrieved tokens.
- Duplicate token ratio.
- Answer groundedness/correctness.
- Index size and ingestion cost.

Do not pick chunk sizes from a rule-of-thumb number without benchmarking on your real documents. Code, tables, policies, and prose have distinct structures.

### Parent-Child Retrieval

You can retrieve small chunks for precise matching, then fetch the parent section or neighboring chunks to restore context. Cap total tokens and deduplicate content. Retain source IDs/offsets for citations and auditing.

## 27. Reranking, Deduplication, and Context Compression

A typical pipeline:

1. Retrieve candidate chunks with broad recall.
2. Rerank by query relevance.
3. Deduplicate identical/overlapping chunks.
4. Select chunks within token budget and evidence coverage.
5. Optionally compress/summarize if permitted by the rubric.

### Reranking

Rerankers can raise precision in the final top-k while adding latency and cost. Measure gains in evidence recall/answer correctness per cohort alongside reranker costs. Skip reranking if simple retrieval already suffices or latency budgets are too tight.

### Deduplication

Deduplicate by document ID, chunk ID, content hash, or overlap similarity. Do not merge identically worded passages from different versions/tenants/sources when provenance matters.

### Context Compression

Compression can:

- Strip boilerplate/navigation.
- Extract relevant passages with source references.
- Summarize long histories.
- Condense structured documents.

Model-based compression can introduce hallucinations or drop conditions/exceptions. Keep original source references and verify claims post-compression. For high-risk workflows, prefer extractive selection or keep required evidence verbatim.

## 28. Managing Conversation History

Long histories inflate input tokens and can reintroduce stale information into context. Do not simply keep the last `N` messages if older messages contain still-active constraints or facts.

Strategies:

- Token-based sliding windows instead of message counts.
- Structured summaries tracking facts, decisions, and unresolved questions.
- Entity/state stores for mutable facts.
- Pruning stale tool outputs that were already processed or can be re-fetched.
- Pinning system instructions and safety constraints in stable positions.
- Tagging mutable facts with timestamps/sources.

### Summaries Are Not the Source of Truth

Conversation summaries can drop details or introduce errors. For critical data such as order status, account balances, permissions, or policy versions, re-query the source of truth instead of trusting an old summary.

### Measuring History Compression

Compare:

- Tokens before/after.
- Fact retention and constraint retention.
- Contradiction rate.
- Task success and user corrections.
- Latency/cost.

If a shorter summary drops deadlines, negations, entity IDs, or exceptions, the optimization caused a regression.

## 29. Prompt Structure and Cache-Friendly Context

If provider prompt caching relies on prefixes, organize prompts into stable and variable zones:

1. Fixed system instructions/version.
2. Stable tool definitions/schema versions.
3. Stable policy/reference instructions.
4. Variable conversation summary/history.
5. Variable retrieved context.
6. Current user input.

Actual ordering must follow API/provider semantics and prompt design. Never move sensitive data or tool results into a shared prefix merely to boost cache hits.

### Measuring Provider Prompt Caching

Track:

- Cached input tokens and uncached input tokens.
- Cache hit/creation metadata if returned by the provider.
- Cached input price vs. standard input price.
- Prefix length/eligibility.
- Cost per request and latency.

Provider caches may enforce minimum prefix lengths, TTLs, or cache-control markers. Check provider docs and response metadata; never assume a cache hit solely because prompts look identical.

## 30. Combining Caching and Context Budgets

Caching can cut costs across multiple context pieces:

- Embedding cache avoids re-embedding queries/documents.
- Retrieval cache avoids repeated vector searches within the same index/ACL state.
- Summary cache avoids re-summarizing the same history snapshot.
- Provider prompt cache lowers rates on stable prefixes.

However, context budgets still must be enforced after cache lookups. A retrieval cache hit might return more chunks than the current budget allows if `top-k` or configs changed; validate size and version before assembling the prompt.

### Avoid Locking In Bad Context via Caching

If you cache retrieval results produced under an oversized `top-k` or poor ranking, the cache keeps replaying that flaw. Keys must include retriever/reranker versions and retrieval parameters. After tuning, bump versions or invalidate stale entries.

## 31. Java Example: Batching Embedding Items

This snippet illustrates application-layer batching. Exact embedding APIs depend on Spring AI and provider versions; the adapter should map outputs back to the proper item IDs.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record EmbeddingInput(String id, String text) {}
record EmbeddedItem(String id, float[] vector) {}

interface EmbeddingBatchClient {
    List<float[]> embed(List<String> texts);
}

final class EmbeddingBatchService {

    private final EmbeddingBatchClient client;

    EmbeddingBatchService(EmbeddingBatchClient client) {
        this.client = client;
    }

    Map<String, float[]> embedBatch(List<EmbeddingInput> items) {
        List<String> texts = items.stream()
                .map(EmbeddingInput::text)
                .toList();

        List<float[]> vectors = client.embed(texts);
        if (vectors.size() != items.size()) {
            throw new IllegalStateException("embedding result count mismatch");
        }

        return java.util.stream.IntStream.range(0, items.size())
                .boxed()
                .collect(Collectors.toMap(
                        i -> items.get(i).id(),
                        vectors::get));
    }
}
~~~

Production code must check max batch items/tokens, empty inputs, null vectors, provider partial errors, per-item retries, timeouts, and cancellation. For large workloads, split into bounded sub-batches instead of holding entire document sets in memory.

## 32. Example Cache and Batch Policy Configuration

Illustrative schema for a pipeline:

~~~yaml
optimizationPolicy:
  version: rag-optimization-v4
  cache:
    embedding:
      enabled: true
      keyVersion: embedding-v3
      maxEntries: 100000
    retrieval:
      enabled: true
      ttlSeconds: 60
      includeTenantAndAcl: true
      indexVersionRequired: true
    response:
      enabled: false
      bypassForHighRisk: true
  batching:
    embedding:
      maxItems: 64
      maxTokens: 20000
      maxWaitMillis: 50
      maxConcurrentBatches: 2
  context:
    maxInputTokens: 24000
    outputReserveTokens: 2000
    maxRetrievedChunks: 8
    deduplicate: true
    compression: extractive
~~~

Values are illustrative, not Spring AI defaults. Validate provider/model limits and task SLOs before applying.

## 33. Measuring Context Quality After Every Optimization

Shorter context does not automatically mean better context. Every change must be evaluated on the same dataset and rubric:

| Change | Quality dimensions to verify |
|---|---|
| Lower `top-k` | Evidence recall, groundedness, factual correctness |
| Smaller chunk size | Context precision, boundary evidence recall |
| Larger chunk size | Irrelevant context, answer completeness |
| Deduplication | Evidence coverage, provenance, and source diversity |
| Reranking | Recall in final `top-k`, ranking quality, latency |
| Document compression | Claim preservation, retained conditions/exceptions |
| History summarization | Entities, negations, constraints, unresolved tasks |
| Semantic cache | False hits, freshness, authorization, and task success |
| Response cache | Stale answers, tenant isolation, correctness |

### Quality Gates for Caching

- Cache hits must never bypass authorization.
- High-risk/current-state queries must obey bypass/revalidation policies.
- False-hit rates must stay below approved thresholds.
- Cached results must match the active prompt/model/index/policy versions.
- User corrections or source mismatches must have a logging and investigation path.

### Quality Gates for Context

- Essential evidence remains present in the context.
- Required facts/constraints are not stripped by compression.
- Groundedness and factual correctness do not regress beyond tolerance.
- Critical cases retain source citations/provenance.
- Task success stays within defined confidence bounds.

Never use an average score to excuse critical case failures.

## 34. Designing Experiments for Caching, Batching, and Context

An experiment should vary few factors at a time to isolate causality:

1. Baseline: caches off, current batching, current context config.
2. Cache experiment: enable one cache layer with explicit key/TTL policies.
3. Batch experiment: adjust only batch size/window/concurrency.
4. Context experiment: adjust one parameter such as `top-k` or history budget.
5. Combined experiment: combine only changes validated individually.

### Experiment Manifest

~~~yaml
optimizationExperiment:
  experimentId: rag-cache-batch-context-v4
  datasetVersion: rag-tool-regression-v4
  rubricVersion: quality-rubric-v4
  candidateVersion: answer-pipeline-18
  optimizationPolicyVersion: rag-optimization-v4
  cache:
    response: disabled
    embedding: enabled
    retrieval: enabled
    semantic: disabled
  batching:
    embeddingMaxItems: 64
    embeddingMaxWaitMillis: 50
  context:
    maxInputTokens: 24000
    maxRetrievedChunks: 8
    historyStrategy: token-window
  pricingVersion: provider-catalog-2026-11-v2
  startedAt: 2026-11-27T12:00:00Z
~~~

Schema is illustrative. Record checksums/config references for exact reproducibility; never store secrets or raw customer prompts in the manifest.

### Paired Comparison

Run the exact same cases on baseline and candidate. Keep task types, test tenant scopes, warm/cold cache states, region, concurrency, and price catalog aligned. Report:

- Quality deltas by dimension.
- Cost per successful task.
- Input tokens/request and model calls/task.
- Cache hits/false hits/stale hits.
- Batch fill ratio and queue wait.
- End-to-end p50/p95/p99 and TTFT.
- Failure, retry, and timeout rates.

If caching makes results order-dependent (cold vs. warm), report both conditions separately.

## 35. Ablation and Net Benefit Analysis

Ablation isolates the impact of each optimization:

| Run | Response cache | Embedding cache | Batch | Context compression |
|---|---|---|---|---|
| Baseline | Off | Off | Off | Off |
| A | On | Off | Off | Off |
| B | Off | On | Off | Off |
| C | Off | Off | On | Off |
| D | Off | Off | Off | On |
| Combined | On | On | On | On |

You do not need to run every combination if costs are high. Pick ablations driven by hypotheses from baseline telemetry.

### Measuring Net Savings

\[
\mathrm{Net\ savings} =
\mathrm{Baseline\ cost}
- \mathrm{Candidate\ cost}
- \mathrm{Optimization\ overhead}
\]

Candidate costs must cover the same scope and comparable successful task counts. If the candidate succeeds on fewer tasks, lower total cost may simply reflect completing less useful work.

### Cost per Successful Task

\[
C_{\mathrm{success}} =
\frac{\mathrm{Total\ cost\ of\ cohort}}
{\mathrm{Successful\ tasks}}
\]

Include failed attempts, retries, and operations billed by providers. If there are zero successful tasks, the metric is undefined.

## 36. Example: Measuring Gains After Optimization

Assume the same 10,000 RAG tasks:

| Metric | Baseline | Optimized |
|---|---:|---:|
| Successful tasks | 9,600 | 9,620 |
| Total candidate cost | 48 USD | 39 USD |
| Embedding calls | 10,000 | 2,000 |
| Average retrieved tokens | 5,000 | 3,600 |
| End-to-end p95 | 3.2 s | 2.5 s |
| Groundedness pass | 97.5% | 97.7% |
| Factual correctness | 98.2% | 98.1% |

Cost per successful task:

\[
C_{\mathrm{baseline}} = 48/9600 = 0.005\ \mathrm{USD}
\]

\[
C_{\mathrm{optimized}} = 39/9620
\approx 0.00405\ \mathrm{USD}
\]

The optimized candidate reduces cost per success by roughly 19%, lowers p95, and slightly raises groundedness. Factual correctness dipped by 0.1 percentage points; check confidence intervals and hard-gate cohorts before concluding there is no regression.

These figures are hypothetical to demonstrate how to interpret results, not a Spring AI benchmark or provider pricing.

## 37. Dashboards and Telemetry for Caching, Batching, and Context

Dashboards should separate each layer and keep dimension cardinality bounded.

### Caching

- Cache requests/hits/misses/bypasses.
- Hit rate by layer and cohort.
- Cache load latency.
- Evictions, expirations, and refresh failures.
- Stale/false-hit/correction events.
- Estimated avoided model calls/tokens/cost.

### Batching

- Items per batch and fill ratio.
- Batch queue wait and provider duration.
- In-flight batches.
- Item successes/partial failures.
- Retry amplification.
- Buffer size and rejected items.

### Context

- Tokens by system/tools/history/retrieval/user.
- Retrieved chunks and duplicate ratio.
- Context compression ratio.
- Evidence recall/groundedness.
- Output tokens and context-window headroom.

### Suggested Metric Names

These are application-designed metric names:

- `ai_cache_requests_total` with labels `cache_layer` and `outcome`.
- `ai_cache_load_duration_seconds`.
- `ai_cache_false_hit_total`.
- `ai_cache_avoided_cost_usd`.
- `ai_batch_items`.
- `ai_batch_wait_seconds`.
- `ai_batch_processing_seconds`.
- `ai_context_input_tokens` with labels `context_section` and `model_family`.
- `ai_context_compression_ratio`.
- `ai_retrieval_chunks_per_query`.
- `ai_retrieval_duplicate_ratio`.

Never place raw queries, document IDs, tenant IDs, request IDs, or cache keys in metric labels. Use access-controlled traces/logs to drill down.

## 38. Runbook When Caching or Batching Causes Regressions

### Cache Hit Rate Rises While Quality Drops

1. Temporarily bypass caching for the affected cohort.
2. Check whether keys omit tenant/ACL/entity/time/version dimensions.
3. Check TTLs and invalidation events.
4. Inspect semantic thresholds and false-hit examples.
5. Check whether cached entries mix prompt/model/index versions.
6. Verify data provenance and authorization.
7. Invalidate the affected namespace and run regression cases.

### Cache Hit Rate Is Low or Origin Load Rises

1. Classify misses: `cold`, `expired`, `invalidated`, `key_mismatch`, `bypass`.
2. Inspect canonicalization and key versions.
3. Check for overly short TTLs or memory evictions.
4. Check for stampedes/refresh concurrency.
5. Inspect traffic mix and actual reuse potential.
6. Increase TTLs only after assessing freshness risk.

### Batch Throughput Rises While Latency Degrades

1. Separate batch wait from provider processing time.
2. Shrink batch windows or batch sizes.
3. Check queue backlogs and memory pressure.
4. Check provider max items/tokens and throttling.
5. Check for partial failures triggering full-batch retries.
6. Re-benchmark against online/offline SLOs.

### Context Tokens Drop While Answer Quality Drops

1. Compare expected evidence recall against retrieved chunks.
2. Inspect chunk boundaries, `top-k`, and rerankers.
3. Check whether deduplication stripped distinct sources.
4. Compare original vs. compressed context on failure cases.
5. Switch to source-preserving compression or selectively expand budgets.

## 39. Practice Exercise: Data-Driven RAG Pipeline Optimization

Preparation:

- A RAG dataset with expected evidence and factual correctness labels.
- A Spring AI pipeline with `EmbeddingModel`, `VectorStore`, `ChatModel`, and evaluators.
- Usage/cost ledger, traces, and cache metrics.
- A baseline with caching disabled and current batch sizes.
- Candidate configs capable of tuning `top-k`, chunking, history budget, and reranking.

Steps:

1. Run the baseline and save dataset/rubric/model/price versions.
2. Measure repeated query/document rates to gauge embedding cache potential.
3. Enable an embedding cache keyed by model/dimensions/preprocessing/content hash.
4. Verify tenant/ACL isolation and invalidation for the retrieval cache.
5. Run embedding micro-batching across multiple batch sizes and windows.
6. Measure batch fill ratio, queue wait, throughput, partial failures, and cost/item.
7. Break down input tokens across system/tools/history/retrieval/user.
8. Run `top-k`/chunking/reranking ablations on the same cases.
9. Test history compression on the long-context cohort.
10. Compare quality gates, cost per successful task, p95, and false-hit rates.
11. Inject content updates/ACL revocations to test cache invalidation.
12. Inject provider 429s/timeouts to test batch retries and idempotency.
13. Canary the new policy on a small slice of traffic with rollback thresholds.
14. Document results and add regression cases for any discovered failures.

### Self-Check Questions

**Question 1:** Does a provider prompt cache hit mean the model skips generation?

No. The provider may reuse a prefix/cached input, but the request still runs generation and produces new output.

**Question 2:** Semantic cache similarity is high. Can we skip the tenant/ACL check?

No. Similarity does not prove access permissions or freshness; authorization must still be enforced.

**Question 3:** Batch size doubled, yet p95 increased. Which metrics should be examined?

Separate batch wait, provider processing time, queue backlog, memory, and partial failures; throughput alone is insufficient.

**Question 4:** Lowering `top-k` reduced token cost, yet groundedness also fell. Can we roll it out?

Only if quality gates still pass across every cohort and risk policy permits. If any hard gate fails, roll back or refine.

**Question 5:** Does an embedding cache key need the model version and dimensions?

Yes. Different vector spaces cannot be mixed safely; preprocessing and content versions also alter vectors.

## 40. Pre-Rollout Optimization Checklist

- [ ] Baseline cost, latency, quality, and usage were measured by cohort.
- [ ] Cache layers and skipped operations are explicitly tracked.
- [ ] Cache keys include every dimension affecting semantics, tenant, and version.
- [ ] Authorization is enforced independently of cache keys.
- [ ] TTL, invalidation, freshness, and deletion policies are defined.
- [ ] Semantic cache thresholds are calibrated with false-hit examples.
- [ ] Cache stampedes, negative caching, and refresh failures are handled.
- [ ] Cache hits/misses/bypasses/evictions/stale hits/false hits are measured.
- [ ] Provider prompt caching is distinguished from application response caching.
- [ ] Batch size, max tokens, concurrency, and batch windows are bounded.
- [ ] Queue wait is measured separately from provider processing time.
- [ ] Partial failures, retries, and idempotency are tested.
- [ ] Context windows include output reserves and safety margins.
- [ ] Token breakdowns across system/tools/history/retrieval/user are recorded.
- [ ] Top-k/chunking/reranking/dedup are benchmarked with evidence recall.
- [ ] History/document compression preserves facts, constraints, and provenance.
- [ ] Quality gates do not degrade beyond approved tolerances.
- [ ] Cost per successful task and p95/p99 meet targets.
- [ ] Cache/batch/context policies are versioned with experiment manifests.
- [ ] Canary plans, rollbacks, and runbooks exist for regressions.
- [ ] Privacy, tenant isolation, retention, and data deletion are verified.

### Official Documentation for Implementation

- Spring Framework Cache Abstraction: https://docs.spring.io/spring-framework/reference/integration/cache.html
- Spring Boot Caching: https://docs.spring.io/spring-boot/reference/io/caching.html
- Spring AI Embeddings: https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Vector Databases: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI Chat Models: https://docs.spring.io/spring-ai/reference/api/chatmodel.html
- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/

**Conclusion:** caching, batching, and context optimization are valuable only when they reduce cost/latency while preserving quality gates. Measure cohort baselines, version policies, protect tenant/ACL isolation and freshness, control queues and retries, and benchmark each change on the same dataset. Track hit quality, batch wait, token breakdowns, and cost per successful task so rollout decisions rest on evidence rather than hit rate or throughput alone.
