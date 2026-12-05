# Properly Scoped Caching for Embeddings, Retrieval Results, and Answers

A Retrieval-Augmented Generation (RAG) application frequently repeats expensive or slow operations: generating embeddings for the same text, searching the same query, reranking the same result set, or calling an LLM to answer a previously handled request. Caching can reduce latency and cost, but improperly scoped caching can leak another tenant's data, serve results from an outdated document version, or display an answer that no longer reflects current evidence.

In RAG, there is no single cache key shared across the entire pipeline. Embeddings depend on content and embedding model configuration; retrieval results depend on query, index, permission filters, and search settings; answers depend on question, conversation state, evidence, prompt, model, and policies. Each layer requires its own keys, TTLs, invalidation rules, and permission checks.

This lesson covers cache-aside across the embedding, retrieval, and answer layers; designing keys with tenant/access scope; handling document updates and permission revocations; integrating with Spring AI abstractions; and measuring hit rates, token savings, and operating costs to verify whether caching actually delivers net value.

## 1. Where Does Caching Sit in a RAG Pipeline?

A common pipeline can be represented as follows:

```mermaid
flowchart TD
    A[Request and verified identity] --> B[Normalization / Query transformation]
    B --> C{Embedding cache}
    C -->|Hit| D[Stored query vector]
    C -->|Miss| E[EmbeddingModel]
    E --> F[Store embedding]
    F --> D
    D --> G{Retrieval cache}
    G -->|Hit| H[Chunk references]
    G -->|Miss| I[VectorStore / Search]
    I --> J[Store references and scores]
    J --> H
    H --> K[Rehydrate and verify current permissions]
    K --> L[Post-processing / Context augmentation]
    L --> M{Answer cache}
    M -->|Valid hit| N[Stored response]
    M -->|Miss| O[Chat model]
    O --> P[Store response and citations]
    P --> N
```

The three cache layers address different costs:

| Layer | Stored value | Work avoided or reduced | Critical dependencies |
|---|---|---|---|
| Embedding cache | Embedding vector | Calling the embedding model or recomputing vectors | Normalized text, model/revision, dimensions, preprocessing |
| Retrieval cache | List of chunk/document references and ranking scores | Querying the vector store/search engine, and reranker if cached post-rerank | Query, tenant/ACL, filters, index generation, topK, threshold, reranker |
| Answer cache | Response, structured claims, and citation references | Calling the chat model to generate answers | Query, topic/history, evidence, prompt, model, generation options, policy |

Place each cache at the boundary of the operation it aims to avoid. For example, place the embedding cache around `EmbeddingModel`, the retrieval cache around `DocumentRetriever` or the search service, and the answer cache in the application service orchestrating `ChatClient`. Caching at one layer does not automatically replace caching at another.

## 2. Cache-Aside and Basic Caching Policies

Cache-aside is the standard pattern: the application checks the cache first; on a miss, it calls the source of truth and then stores the result in the cache.

```text
value = cache.get(key)
if value exists and is valid:
    return value

value = loadFromSourceOfTruth()
cache.put(key, value, ttl)
return value
```

Common options:

| Policy | Behavior | When suitable |
|---|---|---|
| Cache-aside | Application reads cache; on miss, reads source and populates cache | Most RAG queries; easy control over keys and permissions |
| Write-through | Updates cache synchronously when writing source data | Data requiring immediate post-write consistency with manageable transactions |
| Write-behind | Writes to cache first, syncs source asynchronously | Certain high-throughput systems; must manage data loss and ordering risks |
| Refresh-ahead | Refreshes entries before expiration | Popular results with high recomputation cost and predictable demand |
| Stale-while-revalidate | Serves old data while refreshing in the background | Only when stale data remains safe and acceptable |

For permission-aware RAG, cache-aside is usually easier to govern. Stale-while-revalidate must never serve documents whose permissions were revoked or answers based on superseded policies. Some data can tolerate a few minutes of staleness; ACLs, tenant boundaries, and classifications typically require enforcement against the latest policy.

## 3. Cache Key Design: Core Principles

A cache key must capture every factor that can alter the result. If any factor is omitted, two distinct requests can collide on the same entry even though their correct outputs differ.

A safe key should include:

- **Namespace and schema version:** distinguishes cache type and key structure version.
- **Tenant/access scope:** server-derived tenant and effective permission scope.
- **Input fingerprint:** hash of the normalized content/query.
- **Model/index/config version:** version of the component producing the output.
- **Policy version:** version of permission rules, filters, or prompts.
- **Request options:** parameters affecting output such as `topK`, threshold, locale, or response format.

Do not use raw questions or document text as visible keys in Redis or Memcached. Generate fingerprints using a stable hash. Hashing is not encryption; if inputs have low entropy, hashes can be guessed. For sensitive data, use an HMAC with a server-managed secret or partition caches appropriately.

A general representation:

```text
cache-key = namespace + schema-version + hash(canonical-input-and-scope)
```

Key normalization must be stable. If query normalization alters phrasing without preserving meaning, distinct requests can collide on the same entry. Without normalization, whitespace or Unicode variants can depress hit rates. Define canonicalization per layer and version it.

## 4. Caching Embeddings

The embedding of a string is determined by its input text and model configuration. The same text with a different model, model revision, dimensions, or preprocessing can produce a different vector. Thus, using `hash(text)` alone as the cache key is insufficient.

### 4.1. Components of an Embedding Cache Key

The key should include:

| Component | Reason |
|---|---|
| `tenantNamespace` or data scope | Prevents cross-scope sharing; reduces inference risks about other tenants' data |
| `embeddingProvider` and `modelId` | Different models have incompatible vector spaces |
| `modelRevision` or deployment version | A deployment behind the same model name can be updated |
| `dimensions` | Vectors of different dimensions are incompatible |
| `preprocessingVersion` | Normalization, boilerplate removal, or prefixes alter embeddings |
| `textHash` | Identifies the exact text being embedded |
| `normalizationVersion` | Ensures consistent text normalization |

When embeddings are generated for indexed chunks, you can also include `chunkingVersion` or `documentContentVersion` to simplify invalidation and traceability. Mathematically, an embedding depends on the text sent to the model; a chunking version is not strictly required if `textHash` changes with the chunk, yet it helps with data governance and investigations.

### 4.2. Cache-Aside Around EmbeddingModel

Spring AI provides `EmbeddingModel` to generate vectors. You can wrap calls with a cache-aside service. Example using Spring's Cache abstraction:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.cache.Cache;

public final class CachedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final Cache cache;
    private final String provider;
    private final String modelId;
    private final String modelRevision;
    private final int dimensions;
    private final String preprocessingVersion;

    public CachedEmbeddingService(
        EmbeddingModel embeddingModel,
        Cache cache,
        String provider,
        String modelId,
        String modelRevision,
        int dimensions,
        String preprocessingVersion
    ) {
        this.embeddingModel = embeddingModel;
        this.cache = cache;
        this.provider = provider;
        this.modelId = modelId;
        this.modelRevision = modelRevision;
        this.dimensions = dimensions;
        this.preprocessingVersion = preprocessingVersion;
    }

    public float[] embed(String tenantNamespace, String normalizedText) {
        String key = key(tenantNamespace, normalizedText);
        float[] cached = cache.get(key, float[].class);
        if (cached != null) {
            return cached.clone();
        }

        float[] vector = embeddingModel.embed(normalizedText);
        if (vector.length != dimensions) {
            throw new IllegalStateException("Unexpected embedding dimensions");
        }

        cache.put(key, vector.clone());
        return vector;
    }

    private String key(String tenantNamespace, String text) {
        String canonical = String.join("\n",
            "embedding:v1",
            tenantNamespace,
            provider,
            modelId,
            modelRevision,
            Integer.toString(dimensions),
            preprocessingVersion,
            sha256(text)
        );
        return "rag:embedding:v1:" + sha256(canonical);
    }

    private static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }
}
```

This example assumes `normalizedText` has already passed through a versioned normalization pipeline and `tenantNamespace` comes from the server. `Cache` is `org.springframework.cache.Cache`; cache backend, TTL, and serialization live in application configuration. `float[]` is cloned so callers cannot mutate cached vectors in place.

`EmbeddingModel.embed(String)` is a convenience API for a single string. For batch embeddings, build separate keys per input or an ordered batch key including batch configuration; never share a key across batches with different ordering. If embeddings run locally, caching can still save CPU and latency, though monetary savings differ from request/token-billed embedding APIs.

### 4.3. When Is an Embedding Cache Effective?

An embedding cache is usually effective when:

- Many requests repeat the same content or chunks.
- Ingestion retries may resubmit unchanged chunks.
- The same question or rewritten query is embedded repeatedly.
- The embedding provider incurs significant cost or latency.

It is less effective when content is almost always unique, preprocessing changes frequently, or the cache fragments across too many tiny namespaces. Measure hit rates by source: ingestion, query embedding, and batch re-indexing often behave very differently.

### 4.4. Embedding Cache and Sensitive Data

Embeddings are derived from source content. Do not treat vectors as harmless or incapable of revealing information. Enforce cache read permissions, encryption at rest and in transit, log restrictions, retention limits, and deletion aligned with source policies. Never share caches across tenants just because two text strings match, unless an approved deduplication design proves no side channel or data leak is possible.

## 5. Caching Retrieval Results

A retrieval cache stores the results of a search operation. Depending on cache placement, stored entries may be:

- A list of `chunkId`/`documentId` values with scores and ranks.
- A list of hydrated `Document` objects.
- Post-rerank or hybrid fusion results.

Storing references and scores is usually safer than storing full document text. On a cache hit, the application reloads content by ID and checks current permissions. This also ensures display metadata updates or document revocations take effect without waiting for old cached text to expire.

### 5.1. Components of a Retrieval Cache Key

| Component | Reason |
|---|---|
| Query fingerprint | The question or rewritten query determines results |
| `tenantId` and access-scope fingerprint | Two users asking the same question may have different allowed document sets |
| ACL/policy version | Permission changes alter valid results |
| Dynamic filter fingerprint | Document type, project, date, or other narrowing predicates |
| Vector index generation | Ingestion, updates, or deletes change rankings |
| Retriever configuration version | `topK`, similarity threshold, metric, and search mode affect outputs |
| Hybrid weights/fusion version | BM25/vector fusion weights can reorder results |
| Reranker model/version | Post-rerank caches depend on reranker model and config |
| Query transformer version | Query rewrite or decomposition alters retrieval inputs |

Never omit filters just because a query is cached. The key must represent the **effective scope** actually enforced by the server, not a raw filter string sent by the client. If query context contains allowlisted dynamic filters, canonicalize the criteria object and hash it; never trust raw filter strings as authorization sources.

### 5.2. Cache Before or After Reranking?

| Cache placement | Benefit | Trade-off |
|---|---|---|
| Post-retrieval, pre-rerank | Can reuse candidates across different reranker configurations | Still incurs reranking cost on cache hits |
| Post-rerank/fusion | Skips both search and reranking | Key must include reranker/fusion version and all parameters |
| Post-final post-processing | Easy reuse of final `Document` list | Sensitive to every processor and context policy change |

Cache at a point that maximizes reuse without sacrificing diagnostics. While experimenting with rerankers, caching before rerank lets you compare versions on the same candidate set. Once production stabilizes and reranking is costly, caching after rerank can save additional compute.

### 5.3. Caching References and Re-Checking Authorization

A retrieval cache value can look like:

```java
import java.time.Instant;
import java.util.List;

public record RetrievedChunkRef(
    String chunkId,
    String sourceId,
    String sourceVersion,
    double score,
    int rank
) {}

public record RetrievalCacheEntry(
    String indexGeneration,
    String policyVersion,
    List<RetrievedChunkRef> results,
    Instant createdAt
) {}
```

On a cache hit:

1. Verify the key's tenant/access-scope fingerprint matches the current request.
2. Reload chunks by ID and version.
3. Verify source status, ACLs, and current read permissions.
4. Filter out deleted, revoked, or version-changed entries.
5. If too few results remain because documents became invalid, invalidate the entry and run fresh retrieval to refill `topK`.

Never return stale `Document` objects straight from cache while bypassing permission checks. A short TTL does not protect against a document being revoked immediately after the cache entry was written.

## 6. Caching Answers

An answer cache stores the final response or a structured result containing claims, citations, and abstention status. This layer offers the largest potential savings in chat model cost, alongside the highest risk of staleness or data leakage.

### 6.1. Components of an Answer Cache Key

A key must reflect every input that could change the answer:

- Normalized question and response language.
- Conversation/topic state version or history fingerprint if context-dependent.
- Tenant and access-scope fingerprint.
- ACL/policy version.
- Evidence fingerprint: source IDs, source versions, chunk IDs, and content hashes.
- System prompt, prompt template, and response schema version.
- Chat model/provider/deployment version.
- Temperature, `topP`, max tokens, tool configuration, and relevant generation options.
- Query transformer and retriever/reranker versions if the cache key lacks an evidence fingerprint.
- Timestamp or dynamic context such as current date when answers are time-sensitive.

Never hash only the question. The same question—"How long is the approval period?"—can have different answers depending on tenant, policy, effective date, or supporting evidence.

### 6.2. Two Placements for Answer Caching

**Query-bound cache before retrieval:** key relies on query, topic, scope, policy, and index generation. A cache hit skips both retrieval and generation. This is faster, but requires strict invalidation whenever the index or ACLs change.

**Evidence-bound cache after retrieval:** runs retrieval and verifies evidence first, then builds the key from the evidence fingerprint. A cache hit skips only generation. This still pays search costs, yet makes it much easier to guarantee answers correspond to current source versions and permissions.

| Strategy | Savings | Reliability under data changes |
|---|---|---|
| Query-bound | Retrieval + generation | Heavily dependent on index/policy versions and invalidation |
| Evidence-bound | Generation | Easier to verify exact evidence fingerprints |

For answers involving policies, finance, security, or rapidly changing content, evidence-bound caching is usually easier to keep safe. Use query-bound caching only when index generation and policy versions are tightly controlled, TTLs are appropriate, and immediate invalidation triggers on data or permission changes.

### 6.3. Caching Responses with Citations

Never cache temporary or signed URLs as immutable parts of an answer. Store verified evidence references, then resolve titles, URLs, and locators from the catalog and check permissions at display time. If a citation source is revoked, the cached response must be invalidated or the citation marked unavailable per policy.

If responses use per-request evidence IDs like `E1` and `E2`, do not reuse those IDs blindly across requests. When storing an answer cache entry, store the mapping from claims to `sourceId`, `sourceVersion`, `chunkId`, and locator. On a cache hit, assign fresh evidence IDs or citation DTOs for the current response.

## 7. Semantic Caching Is Not Exact Caching

Exact caches hit only when canonical keys match identically. Semantic caches use embeddings or similarity to decide whether two nearly synonymous queries can share a response.

Consider two questions:

- "How long is the approval period for an access request?"
- "Within what timeframe must an access request be approved?"

The two queries look semantically close, yet their answers still differ if they apply to different tenants, permission types, systems, or policy versions. Semantic similarity does not prove identical business context.

Use semantic answer caching only when:

- An evaluation query set calibrates thresholds and measures false-hit rates.
- Scope, tenant, ACL, topic, locale, and policy match strictly before similarity comparison.
- Evidence fingerprints or index generations remain compatible.
- Questions are low-risk and answers do not depend on personal or real-time data.
- Claims and citations can be verified before returning the cached response.

Do not use semantic caching to bypass retrieval for questions involving numbers, identifiers, clauses, deadlines, permissions, or fast-changing data without strict guardrails. A false hit can be far more damaging than a cache miss.

## 8. TTL, Invalidation, and Versioning

TTL bounds how long an entry survives; invalidation removes entries as soon as underlying dependencies are known to change. TTL and invalidation complement each other.

| Cache layer | Key invalidation triggers | Suggested TTL to start testing |
|---|---|---|
| Embedding | Text/chunk changes, model revision, dimensions, preprocessing version | Long or retention-bound; versioned keys prevent reading stale entries |
| Retrieval | Index updates/deletes, metadata/filter changes, ACL changes, reranker/query transformer changes | Short to medium depending on source volatility |
| Answer | Evidence/source version changes, ACL/policy changes, prompt/model/schema changes, topic state changes | Shorter than retrieval for volatile data; longer for immutable content |

Exact durations depend on update frequency, consistency requirements, and cost. No single TTL fits every system.

### 8.1. Versioned Keys

Instead of scanning and deleting every key when a configuration changes, embed the generation/version into the key:

```text
rag:retrieval:v4:{tenantScope}:{indexGeneration}:{queryHash}:{filterHash}
rag:answer:v3:{tenantScope}:{policyVersion}:{promptVersion}:{evidenceHash}
```

When `indexGeneration` increments, new requests target the new namespace and ignore old entries. Old entries age out via TTL. This simplifies invalidation for global changes, though it does not replace immediate permission-revocation handling if `policyVersion` has not yet been updated.

### 8.2. Event-Driven Invalidation

When a document changes, the ingestion service can emit an event:

```json
{
  "eventType": "DOCUMENT_VERSION_PUBLISHED",
  "tenantId": "tenant-a",
  "sourceId": "POL-ACCESS",
  "oldVersion": "2026-04",
  "newVersion": "2026-10",
  "indexGeneration": "idx-1042"
}
```

Consumers use the event to invalidate entries or bump generations for affected retrieval/answer caches. Design consumers idempotently since events may be redelivered. On ACL revocations, never wait for batch refreshes: bump the policy version or invalidate affected cache namespaces immediately as security requires.

### 8.3. Never Use TTL as a Substitute for Permission Revocation

If a user loses read access to a document, retrieval or answer caches could still hold that content until TTL expires. Therefore:

- Verify current permissions before returning a cache hit.
- Include ACL/policy version or scope fingerprint in the key.
- Invalidate entries on revocation events.
- For high-security requirements, cache references instead of content and rehydrate after authorization.
- Never return stale responses if current permissions cannot be verified.

## 9. Preventing Cache Stampedes and Controlling Concurrency

A cache stampede happens when a popular key expires and many concurrent requests hit the backend simultaneously to recompute it. For example, 100 requests asking the same question right after an answer cache TTL expires can trigger 100 LLM calls.

Common mitigations:

- **Single-flight / request coalescing:** only one request loads a given key; concurrent waiters share its result.
- **Distributed lock:** used when multiple instances coordinate via a cache backend supporting leased locks.
- **TTL jitter:** add/subtract small random offsets so many keys do not expire simultaneously.
- **Refresh-ahead:** refresh hot keys before expiration.
- **Bounded concurrency:** cap simultaneous misses allowed to call embeddings, search, or LLMs.
- **Backoff and circuit breakers:** avoid hammering failing backends.

Locks must carry timeouts/leases and handle crashed workers; never hold locks indefinitely. Never let a request wait on a cache miss indefinitely without a timeout. For sensitive data, lock keys and cache keys must both include appropriate scope so one tenant never waits on or receives another tenant's computation.

## 10. Cache Failures and Fallbacks

Caching is an optimization layer, not an authoritative data store. If the cache backend fails:

- Fall back to bypassing the cache and calling primary sources while healthy, applying rate limits and concurrency caps to avoid overload.
- Never bypass authorization, filters, or evidence verification to maintain speed.
- If primary sources also fail, return an appropriate service error; never serve stale data unless policy permits.
- Never write partial cache entries or entries missing version metadata.
- Track cache backend errors separately from cache misses.

Distinguish `MISS` (key absent), `ERROR` (cache unreadable), `STALE` (entry expired or version invalid), and `DENIED` (current scope not permitted to use entry). Lumping all of these into cache misses blinds you to incidents.

## 11. Integrating Caching with Spring AI

Spring AI provides abstractions for `EmbeddingModel`, `VectorStore`, `DocumentRetriever`, `SearchRequest`, and `ChatClient`. These offer clear integration seams for caching. Do not assume every vector store or model provider enables a unified pipeline cache automatically; decide explicitly whether caching lives in the adapter, service, or application layer.

### 11.1. EmbeddingModel

Place cache-aside in a service wrapping `EmbeddingModel` or a compatible decorator. Keys must include model fingerprint, dimensions, and preprocessing version. When the model or embedding configuration changes, the new version naturally isolates a new namespace.

If Spring AI calls embeddings from multiple flows (ingestion and query), use a shared caching component with a unified key schema. Still isolate namespaces or policies if data in the two flows has different security scopes.

### 11.2. DocumentRetriever and VectorStore

Place the retrieval cache around `DocumentRetriever.retrieve(Query)` so keys cover transformed queries and effective scope/filters. Caching deep inside `VectorStore` may lack topic context, query transformer metadata, or upper-layer ACL state.

When using `VectorStore.similaritySearch(SearchRequest)`, keys must cover the query text/vector fingerprint, canonical filter expression, `topK`, similarity threshold, and index generation. For hybrid retrieval, include lexical retriever, vector retriever, fusion, and reranker configs.

Never let filters in `Query.context` or client-supplied dynamic filters act as authorization scope keys. Use server-derived `AccessScope` and allowlisted filters. On cache hits, rehydrate and verify permissions as described in the retrieval cache section.

### 11.3. ChatClient and Answer Services

Place the answer cache inside the request-orchestrating service after scope and evidence are established. `ChatClient` handles model calls; the application service handles complete key construction and citation validation prior to returning responses.

Example evidence-bound cache-aside pseudocode:

```java
public AnswerResponse answer(QuestionRequest request, UserPrincipal user) {
    AccessScope scope = accessScopeProvider.forUser(user);

    Query query = queryFactory.create(request, scope);
    List<Document> evidence = documentRetriever.retrieve(query);
    evidence = evidencePostProcessor.process(query, evidence);
    authorizationService.assertAllReadable(user, evidence);

    String evidenceHash = evidenceFingerprint(evidence);
    String key = answerKey(
        scope,
        request,
        evidenceHash,
        promptVersion,
        modelVersion,
        responseSchemaVersion
    );

    AnswerResponse cached = answerCache.get(key);
    if (cached != null && citationService.canResolveAll(user, cached.citations())) {
        return citationService.refreshLinks(user, cached);
    }

    AnswerResponse generated = generationService.generate(request, evidence);
    AnswerResponse validated = answerValidator.validate(generated, evidence);
    answerCache.put(key, validated, answerTtl);
    return citationService.refreshLinks(user, validated);
}
```

The services in this snippet are application abstractions. This flow still runs retrieval before checking the answer cache, so it saves only generation. In exchange, it verifies current evidence and read access before reusing a cached response.

For a query-bound cache before retrieval, you must include index generation, policy version, topic state, and all filters in the key, alongside immediate invalidation when documents or permissions change. Never take evidence-bound pseudocode and delete the retrieval step while assuming identical consistency guarantees.

## 12. Storing Caches in Caffeine or Redis

Backend choice depends on deployment topology:

| Backend | Advantages | Trade-offs to consider |
|---|---|---|
| Caffeine | Fast, in-process, flexible eviction and TTL | Per-instance only; lost on restart; cross-node invalidation is harder |
| Redis | Shared across instances, TTLs, atomic operations, coordination | Adds network latency, operational overhead, serialization, and Redis security |
| Managed distributed cache | Less infrastructure maintenance | Cost, provider limits, and data residency constraints |

Caffeine fits short-lived caches or data that does not need cross-instance sharing. Redis fits multi-instance deployments needing shared caches, events, or distributed locks. You can combine L1 Caffeine and L2 Redis, provided you define cross-tier invalidation and consistency rules.

Example Spring Cache configuration with Caffeine:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;

import com.github.benmanes.caffeine.cache.Caffeine;

import java.time.Duration;

@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "ragEmbeddings",
            "ragRetrieval",
            "ragAnswers"
        );
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofMinutes(15))
            .recordStats());
        return manager;
    }
}
```

This example illustrates a single shared TTL. In production, embeddings, retrieval, and answers typically need distinct TTLs, maximum sizes, and eviction policies; register separate cache managers or configure caches by name. Because Caffeine is local, invalidating an entry on one node does not automatically evict it on other nodes.

For Redis, configure TLS, authentication, network isolation, keyspace ACLs, and safe serialization. Never expose Redis publicly or share unrestricted credentials across environments. Keys should never contain raw document text or personal information.

## 13. Cost Analysis: Does Caching Actually Save Money?

A high hit rate does not guarantee major cost savings. A cache might absorb cheap requests while expensive ones keep missing. Measure layer by layer.

A simple single-layer model:

\[
Savings = N \times H \times (C_{load} - C_{hit}) - C_{cache}
\]

Where:

- `N` is total requests.
- `H` is hit rate (between 0 and 1).
- `C_load` is average cost to compute/load from the primary source.
- `C_hit` is cost to read and process a cache hit.
- `C_cache` is infrastructure, storage, operations, and invalidation cost over the measurement window.

This is an estimation model; include locking, networking, refresh, and miss amplification costs if significant.

### Illustrative Example

Suppose one day sees 100,000 query embeddings. Each embedding call costs an equivalent of 0.0002 USD; a cache hit averages 0.00001 USD; hit rate is 60%; amortized daily cache cost is 3 USD.

\[
100000 \times 0.6 \times (0.0002 - 0.00001) - 3 = 8.4\ USD
\]

Estimated net savings are 8.4 USD/day under these assumptions. These figures are hypothetical to illustrate the math, not actual pricing from a specific vendor. If the embedding model runs in-house, `C_load` should reflect CPU/GPU and operating costs rather than API prices.

### Layer-by-Layer Comparison

| Layer | Potential cost savings | Cache costs to account for |
|---|---|---|
| Embedding | API calls, GPU/CPU, latency | RAM/Redis, serialization, key hashing, model/content invalidation |
| Retrieval | Vector DB queries, lexical search, reranking | Cache storage, rehydration, ACL rechecks, index invalidation |
| Answer | Input/output tokens, tool calls, latency | Response storage, evidence validation, citation refresh, policy invalidation |

Do not simply sum savings across layers when hits overlap. For instance, a pre-retrieval answer cache hit avoids both retrieval and generation; do not double-count one request as two independent savings if your cost model already accounts for both.

## 14. Metrics to Track

Track each cache namespace separately:

| Metric | Meaning |
|---|---|
| `cache_requests_total` | Total cache lookups by namespace and outcome |
| `cache_hit_rate` | Ratio of hits over valid lookups |
| `cache_miss_rate` | Ratio of missing or expired keys |
| `cache_error_rate` | Ratio of cache backend errors |
| `cache_evictions_total` | Evicted entries count |
| `cache_stale_entry_total` | Entries rejected due to invalid version/policy |
| `cache_revalidation_denied_total` | Cache hits denied after permission recheck |
| `cache_load_latency` | Time to load from primary source on miss |
| `cache_hit_latency` | Time to handle a hit |
| `cache_bytes` | Storage capacity in use |
| `embedding_tokens_saved` | Embedding tokens avoided when billed by token |
| `llm_tokens_saved` | Generation tokens avoided via answer caching |
| `estimated_cost_saved` | Estimated savings per layer |
| `cache_stampede_waiters` | Requests waiting on the same load key |

Analyze hit rates alongside latency and cost. A cache with a 90% hit rate whose hit latency rivals the primary source or whose storage cost exceeds savings may not be worth keeping. Track p50/p95/p99, hit rate by tenant/query type, and stale/denied rates to catch overly broad keys or sluggish invalidation.

Never attach raw queries, tenant names, user emails, or document text to metric labels due to cardinality and leakage risks. Use controlled labels like cache namespace, model family, outcome, and environment.

## 15. Security and Privacy in Caches

A cache is a copy of data, so apply controls equivalent to your primary store:

- Partition by tenant or access scope whenever data is not shared.
- Derive tenant/user/groups on the server, never from request bodies when building scopes.
- Encrypt in transit and at rest if caches hold sensitive data.
- Restrict read/write permissions by namespace and environment.
- Never log raw keys if they might leak data; prefer hashes or opaque IDs.
- Set appropriate TTLs/retention and delete on source deletion requests.
- Never cache responses holding PII or secrets longer than policy allows.
- Revalidate authorization when serving hits, especially for retrieval and answers.
- Never let a cache backend outage bypass filters or serve another tenant's cache.

If cache keys use HMACs, manage secrets via a secret manager with versioning for key rotation. Rotating an HMAC secret changes key namespaces and can cause mass cache misses; plan rollouts and backend capacity accordingly.

## 16. Topic-Scoped Caching in Conversational RAG

In multi-turn conversations, short follow-ups depend on topic state or earlier turns. A cache key holding only the string "still valid?" is insufficient.

Include in the key:

- `topicId` and topic state version.
- Rewritten query along with transformer version.
- Active constraints.
- Locale and response style if they alter output.
- Evidence fingerprint and policy scope.

When a user switches topics, create a new topic state and new key. When returning to an older topic, verify active constraints and refresh retrieved evidence as needed. Never serve a cached answer from an old topic just because the new question shares the same text string.

For example, two requests asking "How long does it last?" could refer to account lockout duration or audit log retention. They must never share an answer cache entry when their topic states differ.

## 17. Cache Testing Workflow

Caches require unit tests for keys and integration tests for backend behavior. Minimum cases:

| Case | Expected outcome |
|---|---|
| Same text, same embedding model/revision and scope | Embedding cache hit |
| Text changes by one meaningful character | Embedding cache miss |
| Model revision or dimensions change | Embedding cache miss |
| Same query but different tenant | Retrieval cache miss; never serves other tenant's entry |
| Same tenant but ACL/policy version changes | Old entry is not returned |
| Dynamic filter/`topK`/threshold changes | Retrieval cache miss |
| Index generation changes | Old query-bound retrieval/answer entry is not used |
| Chunk deleted or source version changes | Rehydration fails; invalidate and re-retrieve |
| User permissions revoked after cache write | Cache hit denied or entry invalidated |
| Prompt/model/response schema changes | Answer cache miss |
| Topic state changes | Answer cache miss |
| Many concurrent requests miss together | Single load or bounded concurrency |
| Cache backend unavailable | Safe bypass or service error; never drops authorization |
| Semantic cache sees near-synonym from different tenant/topic | Never returns cross-scope response |
| Citation source no longer active | Does not display stale link; re-resolves or invalidates |

### 17.1. Testing Key Isolation

Verify that keys change whenever any critical component changes:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void retrievalKeyIncludesTenantPolicyAndIndexGeneration() {
    RetrievalKey a = keyFor(
        "tenant-a", "scope-1", "policy-7", "index-100", "query-hash"
    );
    RetrievalKey otherTenant = keyFor(
        "tenant-b", "scope-1", "policy-7", "index-100", "query-hash"
    );
    RetrievalKey newPolicy = keyFor(
        "tenant-a", "scope-1", "policy-8", "index-100", "query-hash"
    );
    RetrievalKey newIndex = keyFor(
        "tenant-a", "scope-1", "policy-7", "index-101", "query-hash"
    );

    assertThat(a).isNotEqualTo(otherTenant);
    assertThat(a).isNotEqualTo(newPolicy);
    assertThat(a).isNotEqualTo(newIndex);
}
```

`RetrievalKey` and `keyFor` are application-defined types/helpers. Expand tests to cover filters, `topK`, thresholds, reranker version, and query transformer version. Do not merely test that keys are hashed; test that changing any business condition produces a different key.

### 17.2. Testing Permissions on Cache Hits

Write a cache entry while a user has read access to document A. Then revoke that permission and repeat the exact same request. The test must confirm the application does not return document A's content from the cache hit. Depending on design, the result should be `ACCESS_DENIED`, a fresh retrieval excluding A, or a policy-compliant fallback. This security test matters more than hit-rate checks.

## 18. Common Failures and Remedies

| Symptom | Possible cause | Remedy |
|---|---|---|
| Embedding cache returns wrong model's vector | Key contains only text hash | Add provider/model revision/dimensions/preprocessing version |
| Unusually low embedding hit rate | Unstable canonicalization or changing chunk text | Version normalization and measure hash miss reasons |
| Tenant A receives Tenant B's results | Retrieval key lacks scope or cached `Document` skips revalidation | Include tenant/ACL in key, rehydrate, and recheck permissions |
| Stale retrieval results after ingestion | Unversioned index or missing invalidation | Bump index generation and emit invalidation events |
| Stale answers after policy changes | Answer key lacks policy/evidence version | Add policy/evidence fingerprint and invalidate |
| Broken citations after cache hits | Cached temporary URLs or per-request evidence IDs | Store source/version/chunk references and re-resolve |
| Concurrent misses overload backend | Cache stampede | Single-flight, leased locks, TTL jitter, and bounded concurrency |
| Cache outage overloads primary system | Unbounded bypass | Rate limits, circuit breakers, and miss concurrency caps |
| Memory grows continuously | Bad TTL/max size or high key cardinality | Set quotas, eviction, and track size by namespace |
| Semantic cache returns wrong answers | Similarity threshold fails to separate intent/scope | Use exact cache or add topic/evidence/policy guardrails |
| Cache retains data after user deletion | Missing deletion propagation | Event-driven invalidation and retention policies |

## 19. Recommended Rollout Workflow

1. Measure baseline latency, cost, and repetition across embedding, retrieval, and generation before enabling caching.
2. Select cache backends based on local/distributed needs, data sensitivity, and operations.
3. Design layer-specific keys with schema versions and input fingerprints.
4. Include model/revision/dimensions/preprocessing and scope in embedding keys.
5. Include query, tenant/access scope, policy, filters, index generation, and retriever config in retrieval keys.
6. Include topic/history, evidence, prompt, model, generation options, and response schema in answer keys.
7. Prefer caching retrieval references; rehydrate and verify current permissions before returning results.
8. Prefer evidence-bound answer caches when current evidence verification is required; use query-bound only with tight invalidation.
9. Configure TTLs, versioned keys, and event-driven invalidation for updates, deletes, and ACL revocations.
10. Guard against stampedes via single-flight, TTL jitter, and bounded concurrency.
11. Test tenant isolation, policy changes, stale sources, topic switches, citations, and cache outages.
12. Track hit rates, p95 latency, tokens/cost saved, stale/denied hits, and cache overhead.
13. Expand into semantic caching only after benchmarking false-hit rates on real query sets.

## 20. Pre-Production Cache Checklist

- [ ] Baseline latency, cost, and request repetition measured per layer.
- [ ] Embedding keys include model/revision/dimensions/preprocessing and required scope.
- [ ] Retrieval keys include query, filters, tenant/ACL, policy version, index generation, and `topK`/threshold.
- [ ] Answer keys include topic/history, evidence, prompt/model, and response schema version.
- [ ] Tenant/access scope is derived on the server, not from client inputs.
- [ ] Cache hits still verify current permissions and source status.
- [ ] Citations are re-resolved from the source catalog; signed URLs are not cached long-term.
- [ ] Invalidation triggers on document updates/deletes and ACL changes.
- [ ] TTL, memory/size caps, and eviction policies are configured.
- [ ] Stampede protection and miss-concurrency limits during backend outages are in place.
- [ ] Cross-tenant and cross-user cache isolation tests exist.
- [ ] Post-write policy revocation tests exist.
- [ ] Version-change tests cover model, index, prompt, topic, and filter changes.
- [ ] Metrics track hit/miss/error/stale/denied outcomes, latency, and cost savings.
- [ ] Semantic caching has evaluated thresholds and dedicated guardrails.

Caching can substantially lower embedding, retrieval, and answer generation costs, but only when keys fully represent content, versions, evidence, and permission scope. Spring AI provides `EmbeddingModel`, `VectorStore`, `DocumentRetriever`, and `ChatClient` as clean seams to attach caches; the application remains responsible for keys, invalidation, revalidation, and per-layer metrics. In multi-tenant RAG, cache hits must still honor current authorization. True optimization cuts redundant work while keeping the right source, version, and audience intact.

## References

- [Spring AI Reference — Embedding Models](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html)
- [Caffeine — High performance caching library](https://github.com/ben-manes/caffeine)
