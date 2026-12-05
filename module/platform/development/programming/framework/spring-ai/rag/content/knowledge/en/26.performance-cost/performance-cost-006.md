# Cache Keys Tied to Permissions, Data Sources, and Pipeline Versions

Caching helps RAG reduce latency, embedding/model call counts, and retrieval cost. However, a cache key built solely from the question is rarely safe. Two users may send the exact same question while holding different read permissions; a document may have been updated; or the pipeline may have switched its embedding model, chunker, filter, or reranker. If the cache returns stale results without accounting for these changes, the application can leak unauthorized data, cite outdated evidence, or return results incompatible with the current pipeline.

In Spring AI RAG, caches must be bound to **security context**, **source identity and version**, and a **pipeline configuration fingerprint**. Each cache layer stores different data with distinct validity conditions: the embedding cache stores vectors by content and model; the retrieval cache stores ranked sources/chunks by query and permissions; the answer cache stores generated text by context and model. Never share a single key format or one TTL policy across all of them.

## 1. Why a Query-Only Cache Key Is Insufficient

Suppose two users ask "What is the current deployment policy?". User A belongs to the operations team and can read internal runbooks; user B can only read public documentation. If the cache hashes only the query string, user B's request could receive the document list or answer generated for user A.

Even when two users share identical permissions, content changes over time. The `deployment-guide` document updates from v4 to v5 while the cache still holds chunks from v4. Likewise, changing the embedding model, chunk size, metadata filters, or reranker alters the result set. Cached entries no longer represent what the updated pipeline produces.

| Changing condition | If the key omits the change | Consequence |
|---|---|---|
| Tenant or user permissions | Cache shared across access scopes | Cross-user or cross-tenant data leakage |
| ACL or policy version | Permissions revoked yet cache still hits | Users continue receiving revoked data |
| Source version / corpus snapshot | Document updated or revoked | Outdated evidence or invalid sources |
| Query transformation | Same raw question rewritten differently | Wrong retrieval results served |
| Embedding model/version | Query or document vectors change | Inconsistent similarity matching |
| Chunker/parser/index schema | Chunk boundaries and metadata change | Cache points to stale or shifted chunks |
| Retriever/reranker/filter/topK | Rankings or candidate sets change | Cached outputs do not match new configuration |
| Prompt/model/generation policy | Answer generation behavior changes | Old answers served despite updated policy or model |

A cache hit only means an entry was found for a key. It does not prove the current principal still holds read access, that the source remains current, or that the content matches the active pipeline.

## 2. Separating Cache Layers in RAG

Before designing keys, clarify what each cache stores and at which stage it operates.

| Cache type | Stored value | Critical key components |
|---|---|---|
| Embedding cache | Vector of a text segment | Content fingerprint, embedding model/version, dimensions, preprocessing |
| Query transformation cache | Rewritten or expanded queries | Original query, necessary history/context, transformer/prompt version, locale |
| Retrieval cache | Ranked source/chunk references | Effective query, tenant, permissions/ACL revision, index generation, filters, retriever/reranker version, `topK` |
| Context cache | Selected and formatted documents for a request | Retrieval result fingerprint, source versions/locations, formatter/template version, token budget |
| Answer cache | Generated answer | Security scope, evidence fingerprint, history fingerprint, prompt/model/generation/safety version |

Cache layers cannot substitute for one another. The embedding cache does not need to know the final answer; the retrieval cache should not store a generated answer; the answer cache must govern both context and conversation history. For sensitive data, store only verified references in cache and load content from sources with live permission checks on each request.

A safer design caches retrieval references (`source_id`, `source_version`, `chunk_id`, `rank`/`score`) rather than full chunk text. On a cache hit, the application verifies permissions and hydrates content from the source repository or vector store. If text itself must be cached to cut I/O, apply the same scope partitioning, TTLs, encryption, invalidation, and ACL checks.

## 3. Building Security Scope from Verified Identity

Cache keys must reflect the data scope the request is authorized to access. Compute this scope server-side from the authenticated principal, group memberships, tenant, ACLs, and policies. Never treat a `tenant_id`, role, or access group supplied by the client in query/body parameters as authoritative.

A security snapshot can contain:

| Field | Meaning |
|---|---|
| `tenantId` | Authenticated current tenant |
| `scopeFingerprint` | Fingerprint of effective permissions or equivalent permission group |
| `aclRevision` | Revision of ACLs/group memberships used for evaluation |
| `policyVersion` | Version of document-filtering and access policies |
| `principalVersion` | Identity/permission revision if tracked by the system |

You do not need to put raw user IDs or sensitive group lists directly into cache keys. Compute a fingerprint via HMAC over a canonical representation of the permission scope—for example, `scopeFingerprint = HMAC(key, tenant + sortedEffectivePermissions + policyVersion)`. HMAC reduces the risk of inferring groups or queries if cache keys are exposed. Version the HMAC key to support key rotation.

`scopeFingerprint` allows principals with identical effective permissions to share a cache when policy permits. If the application requires strict per-user isolation, add a principal fingerprint to the key. Cache sharing is both a security and performance decision and must be documented explicitly in the design.

## 4. Attaching Source Identity and Version to Cache Entries

A logical document changes over time. Caches must identify the exact version used.

A source reference can look like:

```java
record CachedSourceRef(
    String tenantId,
    String sourceId,
    String sourceVersion,
    String chunkId,
    String sectionId,
    Integer pageNumber,
    int rank,
    double score
) {}
```

`sourceVersion` should be an immutable revision from the source system, a content version, or an ingestion generation. Do not use mutable aliases like `latest` as a version, since one alias points to different content after updates.

Retrieval caches need a mechanism to detect corpus/index changes. You can use:

- Per-tenant or per-collection `indexGeneration`, incremented on source ingestion, update, or deletion.
- An immutable `corpusSnapshotId` for a published snapshot.
- Tag-based invalidation by `sourceId + sourceVersion` to evict entries containing updated or revoked sources.

Collection-wide generation bumps cause broader cache misses after small edits, yet make consistency easy to guarantee. Per-source invalidation preserves more cache entries, yet requires maintaining a reverse index from sources to cache keys. You can combine collection generations with short TTLs or source-level invalidation events.

Cache entries should retain `sourceVersion` and `chunkId` so cache hits can confirm the version still exists, the chunk has not been revoked, and current ACLs still grant read access.

## 5. Creating a Pipeline Fingerprint

A pipeline fingerprint identifies configuration choices that alter results. When a component changes, the fingerprint changes and old cached entries are no longer reused erroneously.

For retrieval caches, include:

- Query transformer ID/version and prompt template version.
- Embedding model/provider/version, vector dimensions, and preprocessing.
- Corpus/index generation, chunker/parser/index schema version.
- Retriever type, similarity metric, threshold, and candidate `topK`.
- Metadata filters, tenant scope, and policy version.
- Hybrid fusion algorithm/weights and candidate depth.
- Reranker model/version and input candidate count.
- Deduplication, source diversity, and context selection policies if caching after those steps.

You do not need to put every application setting into the key—only parameters that change cached values. For instance, changing the chat UI theme does not invalidate retrieval caches; changing ACL filters does.

Compute fingerprints from a canonical, schema-versioned representation:

```java
record RetrievalPipelineConfig(
    String queryTransformerVersion,
    String embeddingModelVersion,
    int embeddingDimensions,
    String chunkerVersion,
    String indexSchemaVersion,
    String retrieverVersion,
    String filterPolicyVersion,
    String rerankerVersion,
    int candidateTopK,
    int finalTopK,
    String fusionVersion
) {}
```

Canonicalization must sort map keys, normalize numeric formatting, and represent nulls/defaults deterministically. Arbitrary object serialization can produce different fingerprints for equivalent configs due to map ordering or formatting differences, or silently omit important fields. Compute `pipelineFingerprint` using a hash/HMAC over the canonical config plus schema version.

## 6. Designing Retrieval Cache Keys

A retrieval key can be structured as:

```java
record RetrievalCacheKey(
    String tenantId,
    String scopeFingerprint,
    long aclRevision,
    String policyVersion,
    String queryFingerprint,
    String queryTransformerVersion,
    String indexGeneration,
    String pipelineFingerprint,
    int topK
) {}
```

Where:

- `queryFingerprint` is an HMAC of the effective query after query transformation and normalization.
- `scopeFingerprint`, `aclRevision`, and `policyVersion` isolate permission scopes.
- `indexGeneration` identifies the queried data snapshot.
- `pipelineFingerprint` identifies the retrieval configuration.
- `topK` is required if the cache stores a list truncated to a result limit.

If the cache holds a wider candidate pool and reranking/`topK` runs afterward, keys and entries must match that boundary. For instance, caching top-100 candidates does not need `finalTopK=5` in the key if downstream reranking applies varying cutoffs, though the key still needs candidate depth and retriever config.

Do not use plain SHA-256 of sensitive questions if cache keys could be inspected—an attacker could run dictionary attacks against common queries. Use HMAC with managed secrets, avoid logging raw keys, and rotate versioned keys. HMAC does not replace encrypting cache values or securing cache store access.

## 7. Query Transformation Must Precede or Be Reflected in Keys

An original question can be rewritten differently depending on history or transformer version. For example:

- Original query: "What if it fails?"
- Effective query: "How should we handle a readiness probe failure?"

If the retrieval cache keys only on the original query, two conversations could accidentally share results even though "it" refers to different subjects. There are two options:

1. Build the cache key from the effective query after transformation, plus transformer version.
2. When caching transformation outputs themselves, include the original query, history/context fingerprint, locale, transformer model/prompt version, and relevant options in that cache key.

Never dump raw full history into cache keys. Build a history fingerprint from canonicalized relevant messages via HMAC. For conversations containing sensitive data, cache query transformations only under explicit retention and isolation policies.

## 8. Re-Checking Permissions on Cache Hits

Including `aclRevision` in the cache key avoids serving entries created under older permission revisions. Even so, re-check permissions on retrieval because invalidation events can arrive late, cache replicas may lag, or ACLs may change out of band.

Retrieval cache hit workflow:

1. Authenticate the principal and retrieve the current server-side security snapshot.
2. Build the key using current tenant, scope fingerprint, ACL revision, and policy version.
3. Read the cache entry.
4. Verify the entry matches the active index generation and pipeline fingerprint.
5. Verify each source reference still exists, matches the version, and is readable by the current user.
6. If any reference is invalid, evict the entry or rerun retrieval within the current scope; never blindly return partial cached results.
7. Hydrate content from verified sources before placing it into context.

If the ACL service cannot verify permissions, do not treat a cache hit as authorization proof. For sensitive data, fail closed or return a transient error per policy. A short TTL does not replace authorization checks at read time.

### Safe Cache Flow Example

```mermaid
flowchart TD
    A[Request] --> B[Authenticate principal]
    B --> C[Load security snapshot]
    C --> D[Build cache key]
    D --> E{Cache hit?}
    E -->|No| F[Retrieval with server-side filters]
    E -->|Yes| G[Verify index generation and pipeline]
    G --> H[Re-authorize source references]
    H --> I{All still valid?}
    I -->|No| F
    I -->|Yes| J[Hydrate exact source version]
    F --> K[Store source references]
    K --> J
    J --> L[Context augmentation]
```

## 9. Retrieval Cache Service Example in a Spring AI Application

Spring AI provides `DocumentRetriever` and `VectorStore` for document retrieval, but do not assume any vector store cache automatically understands your application's tenants, ACLs, and pipeline versions. Wrap the retriever with a cache layer while keeping authorization and hydration under application control.

The example below defines application contracts. `SecurityContextProvider`, `AuthorizedSourceLoader`, and `CacheStore` are project-defined abstractions, not built-in Spring AI APIs.

```java
record SecuritySnapshot(
    String tenantId,
    String scopeFingerprint,
    long aclRevision,
    String policyVersion
) {}

interface SecurityContextProvider {
    SecuritySnapshot currentSnapshot(AuthenticatedPrincipal principal);
    boolean canRead(
        AuthenticatedPrincipal principal,
        CachedSourceRef source
    );
}

interface CacheStore<K, V> {
    Optional<V> get(K key);
    void put(K key, V value);
    void evict(K key);
}

interface AuthorizedSourceLoader {
    List<Document> loadExactVersions(
        AuthenticatedPrincipal principal,
        List<CachedSourceRef> references
    );
}
```

Orchestration service:

```java
public List<Document> retrieve(
        AuthenticatedPrincipal principal,
        String effectiveQuery) {

    SecuritySnapshot security = securityContext.currentSnapshot(principal);
    RetrievalCacheKey key = keyFactory.create(
        security,
        effectiveQuery,
        pipelineFingerprint,
        indexGeneration,
        finalTopK
    );

    List<CachedSourceRef> references = cache.get(key)
        .orElseGet(() -> {
            List<Document> documents = securedRetriever.retrieve(
                effectiveQuery,
                security
            );
            List<CachedSourceRef> refs = referencesFrom(documents);
            cache.put(key, refs);
            return refs;
        });

    boolean allStillAuthorized = references.stream()
        .allMatch(ref -> securityContext.canRead(principal, ref));

    if (!allStillAuthorized) {
        cache.evict(key);
        SecuritySnapshot refreshed = securityContext.currentSnapshot(principal);
        return retrieveAfterCacheInvalidation(
            principal, effectiveQuery, refreshed
        );
    }

    return sourceLoader.loadExactVersions(principal, references);
}
```

This is pseudocode illustrating control order; add proper error handling, concurrency guards, and retry bounds. `securedRetriever` must apply filters from `SecuritySnapshot` server-side on vector/keyword queries. `referencesFrom` must persist only verified source and chunk references. `loadExactVersions` must re-verify permissions before returning content. When permissions change, do not retry infinitely; cap refreshes to a single retry or fail if the policy snapshot keeps shifting.

One crucial detail: when a cache entry holds `topK` references and one source is revoked, merely filtering out that item shrinks the list below `topK` and misses the next valid document. Therefore, in many cases you must evict the entry and rerun retrieval under current permissions rather than dropping an item from the cached list.

## 10. Caching Embeddings by Content and Model Version

Embedding caches reduce costs when identical content is processed repeatedly. Keys must distinguish content and embedding model details:

```java
record EmbeddingCacheKey(
    String tenantId,
    String contentFingerprint,
    String embeddingModelId,
    String embeddingModelVersion,
    int dimensions,
    String preprocessingVersion
) {}
```

`contentFingerprint` should come from canonical preprocessed text and may use HMAC to avoid predictable hashes. If the same text is embedded by two models or two versions, separate cache entries must be created. Dimensions, normalization, and preprocessing also alter vectors.

Sharing embeddings across tenants should only happen if the organization has evaluated privacy, content inference, and timing/deduplication risks. Partitioning by tenant is the safer default. Never treat matching content hashes between two documents as justification to let a user in one tenant read another tenant's document.

Embeddings can also reveal information about source text or count as sensitive data under policy. Cache values require access control, encryption at rest/in transit, retention limits, and deletion aligned with source revocations.

## 11. Answer Caches Need Stricter Keys Than Retrieval Caches

Answer caches store model-generated text, which may contain personal data, internal facts, or citations. Keying solely on query and retrieval references is insufficient.

An answer cache key may require:

- Tenant and security scope fingerprint, ACL revision, and policy version.
- Query fingerprint and conversation/history fingerprint when answers depend on history.
- Evidence fingerprint covering source IDs, versions, chunks/locations, and context order.
- Context formatter/template version and system prompt version.
- Chat model/provider/version, generation parameters, and safety policy version.
- Citation registry version and output schema version.

Even when answers are cached, each hit must re-authorize evidence references, verify source versions, and check response citation mappings. Do not treat a per-response citation ID like `[S1]` as a global identifier; track `response_id + citation_id`.

For sensitive content, personalized questions, or conversations with complex histories, the safest choice may be not caching answers at all. You can still cache retrieval references or embeddings to cut costs while generating fresh answers inside the active security scope.

## 12. TTL, Invalidation, and Permission Revocation

TTL caps how long an entry can live. It limits staleness, yet cannot guarantee immediate enforcement when permissions are revoked.

| Event | Recommended invalidation mechanism |
|---|---|
| ACL or group membership changes | Bump `aclRevision`, rotate scope fingerprint, or evict by principal/group |
| Access policy changes | Bump `policyVersion` so new keys ignore old entries |
| Document updated | Bump source version / index generation; evict entries holding old sources |
| Document revoked/deleted | Evict dependent references and answer caches; re-authorize on hit |
| Re-index or chunker change | Bump index generation / chunking version |
| Embedding model change | New namespace/key for embeddings and index; planned re-embedding |
| Query transformer/reranker change | New pipeline fingerprint |
| Prompt/model/safety policy change | New answer cache namespace |
| Time-based permission changes | Verify permissions at use time, not just cache write time |

Combine:

- **Versioned keys:** old entries become unreachable once revisions advance.
- **Event invalidation:** proactively evict affected entries.
- **TTL:** cap lifetime of leftover entries or missed events.
- **Authorization on hit:** verify live permissions before returning content.

For revoked documents or withdrawn permissions, never use stale-while-revalidate to keep serving sensitive content. Stale serving may suit low-volatility public data, but must never override revocation policies or ACLs.

## 13. Preventing Cache Poisoning

Cache poisoning occurs when bad or untrusted data enters the cache and gets reused across requests. In RAG, poisoning vectors include user-controlled queries, forged metadata, faulty retriever outputs, or key partitioning bugs.

Mitigations:

- Write to the cache only after retrieval completes and results pass permission/provenance checks.
- Never accept tenant, ACL scope, source version, or pipeline version from untrusted payloads.
- Canonicalize inputs to avoid key collisions caused by inconsistent formatting.
- Never allow clients to specify cache keys or cache namespaces.
- Verify source references belong to the expected tenant and index generation.
- Cap entry sizes and key counts per principal/tenant.
- Never cache transient failures as permanent empty results; negative caches need short TTLs.
- Version and emit audit events for cache writes and invalidations.

When using an LLM to rewrite queries, the rewritten text is itself derived input potentially influenced by history or prompt injection. Never let a query transformer alter security filters. Cache only the query text; build permissions independently on the server.

## 14. Cache Stampedes and Distributed Consistency

When a popular key expires, many concurrent requests can hit the retriever or model simultaneously. This cache stampede can cause sharp load and cost spikes.

Mitigations:

- Single-flight / in-flight deduplication so one request computes the value while peers wait.
- Distributed locks with timeouts/leases across multiple instances.
- TTL jitter to spread expiration times.
- Proactive refresh-ahead for public or non-sensitive data.
- Bounded concurrency and controlled fallbacks.
- Short negative caching for empty results, while distinguishing "no results" from "access denied".

In distributed deployments, invalidation events can arrive late or get dropped. Putting revisions/generations into keys lets other instances bypass stale entries as soon as they observe the new revision. For sensitive data, read revisions from a sufficiently consistent store or check permissions directly rather than relying on a potentially stale local revision cache.

## 15. Choosing TTLs by Cache Type

No single TTL fits every cache. Expiration windows depend on data churn, sensitivity, and invalidation reliability.

| Cache type | Illustrative starting TTL | Key conditions |
|---|---:|---|
| Embedding by content hash/version | Long or aligned with source retention | Model/preprocessing version in key; delete per source policy |
| Query transformation | Short | History/transformer version and security scope reflected |
| Retrieval references | Short to medium | ACL revision, index generation, and re-authorization on hit |
| Formatted context | Short | Source version, formatter version, token budget, and permissions |
| Answer cache | Short or disabled | Re-authorize evidence, history, model/prompt/safety versions |
| Negative retrieval result | Very short | Never confuse empty results with access denied or provider errors |

Pick exact intervals based on freshness SLAs and invalidation capabilities. For ACLs and revoked documents, revisions/events and re-authorization remain the primary controls; TTL is only a fallback safety net.

## 16. Integrating with Spring Cache, Caffeine, or Redis

Spring's Cache abstraction standardizes cache operations and lets you swap providers, yet the application must still construct safe keys. `@Cacheable` does not automatically understand tenants, ACL revisions, source versions, or pipeline fingerprints.

Example using Caffeine as a local cache for retrieval references:

```java
Cache<RetrievalCacheKey, List<CachedSourceRef>> retrievalCache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();
```

With annotations:

```java
@Cacheable(
    cacheNames = "rag-retrieval",
    key = "#cacheKey",
    unless = "#result == null"
)
public List<CachedSourceRef> retrieveReferences(
        RetrievalCacheKey cacheKey,
        String effectiveQuery) {
    // Return only source references checked by the retriever and policy.
    return securedRetrieval.execute(cacheKey, effectiveQuery);
}
```

This method illustrates structure only. Never pass a client-supplied `cacheKey`; the service must construct keys from a verified security snapshot. Also watch out for Spring proxy self-invocation if relying on `@Cacheable`. For complex keys, a custom `KeyGenerator` or explicit cache service is often easier to audit.

Redis suits multi-instance deployments sharing caches. Design for:

- Prefixes/namespaces per application, environment, and cache schema version.
- Keys built from canonicalized security/pipeline fingerprints.
- Server-side TTLs with upper bounds.
- TLS, authentication, network isolation, and Redis ACLs.
- Safe serialization, schema versioning, and payload limits.
- Never using Java native deserialization on untrusted cache data.
- Observable, retried invalidation channels/events.
- Encryption or sensitive-data protections per organizational policy.

Avoid storing raw prompts, raw queries, usernames, or document text in Redis keys or values unnecessarily. A cache is a secondary data store and must be protected commensurately with the data it holds.

## 17. Cache Key Builders and Canonical Fingerprints

To prevent each service from assembling keys inconsistently, centralize key creation in a versioned key factory.

```java
final class RetrievalCacheKeyFactory {

    private final FingerprintService fingerprints;

    RetrievalCacheKey create(
            SecuritySnapshot security,
            String effectiveQuery,
            String queryTransformerVersion,
            String indexGeneration,
            String pipelineFingerprint,
            int topK) {

        return new RetrievalCacheKey(
            security.tenantId(),
            security.scopeFingerprint(),
            security.aclRevision(),
            security.policyVersion(),
            fingerprints.hmac(effectiveQuery),
            queryTransformerVersion,
            indexGeneration,
            pipelineFingerprint,
            topK
        );
    }
}
```

`FingerprintService` should use securely managed HMAC keys, support key versioning, and handle secret comparisons in constant time if any secret comparisons exist. Normalize queries according to a defined policy; avoid lowercasing or stripping punctuation if doing so alters retrieval semantics. Query canonicalization must match the evaluated effective-query stage.

Key schemas should carry explicit versions, such as prefix `rag:retrieval:v3:`. Whenever key structure or fingerprinting algorithms change, bump the version so older entries are never misinterpreted.

## 18. Testing Cache Correctness and Security

Cache testing goes beyond verifying hits and misses. You must prove that requests with different permissions, source versions, or pipeline versions never share invalid entries.

| Scenario | What to verify |
|---|---|
| Two tenants send the same query | Keys differ and source references are never shared |
| Two principals have different permissions | Scope fingerprints differ or re-authorization blocks unauthorized sources |
| ACL revoked after cache write | Cache hit does not return revoked content |
| Source version updates from v4 to v5 | v4 entry is not served as current |
| Source deleted/quarantined | Reference invalidated or rejected by re-authorization |
| Embedding model version/dimensions change | Embedding cache key differs |
| Chunker/index schema changes | Retrieval cache misses under new index/pipeline generation |
| Reranker or `topK` changes | Cache entry reflects new configuration |
| History-dependent query rewrite | History/effective query fingerprint separates contexts |
| Cache provider restarts/evicts | System safely reruns retrieval without falling back to a default scope |
| ACL service unavailable | Sensitive cache entries are not served without permission verification |
| Two concurrent requests share one key | Single computation or bounded concurrency |
| Tampered/corrupt serialized cache entry | Validation detects invalid schema or provenance |
| Negative caching | Access denied or provider errors are not cached as "no documents found" |

### Permission Revocation Test Example

```java
@Test
void cachedReferencesAreNotReturnedAfterAccessIsRevoked() {
    AuthenticatedPrincipal principal = principalWithGroup("ops");
    String query = "What is the production deployment procedure?";

    retrievalService.retrieve(principal, query); // populate cache
    accessPolicy.revoke(principal, "deployment-guide");

    List<Document> documents = retrievalService.retrieve(principal, query);

    assertThat(documents)
        .noneMatch(doc ->
            "deployment-guide".equals(
                doc.getMetadata().get("source_id")
            )
        );
}
```

`accessPolicy` and `retrievalService` are application components in this example. Tests must exercise the cache-hit path, not merely clear the cache manually before the second call. If revocation increments policy revision, verify a new key is produced; also test re-authorization independently to catch delayed event propagation.

### Pipeline Version Test Example

```java
@Test
void changingPipelineFingerprintCausesCacheMiss() {
    RetrievalCacheKey oldKey = keyFactory.create(
        securitySnapshot, effectiveQuery, "rewrite-v2",
        "index-41", "pipeline-a", 8
    );
    RetrievalCacheKey newKey = keyFactory.create(
        securitySnapshot, effectiveQuery, "rewrite-v2",
        "index-41", "pipeline-b", 8
    );

    assertThat(oldKey).isNotEqualTo(newKey);
}
```

This unit test verifies key distinctness. Integration tests must further verify that requests actually switch to the new key on config rollout and stop reading old-namespace entries.

## 19. Measuring Cache Effectiveness Without Sacrificing Security

A high cache hit rate does not automatically mean a healthy cache. A cache might achieve high hits by serving stale data or sharing entries too broadly. Monitor performance alongside security guardrails.

| Metric | Meaning |
|---|---|
| `cache_hit_rate` by cache type | Hit rate across embedding/retrieval/context/answer layers |
| `cache_miss_reason` | Miss due to TTL, ACL revision, source update, pipeline version, or key schema |
| `cache_revalidation_failure` | Entries rejected after permission/source checks |
| `cache_invalidation_lag` | Delay from change event until entry eviction |
| `cache_stale_reference_rate` | Share of entries pointing to outdated sources/versions |
| `cache_load_latency` | Time to read and hydrate from cache |
| `recompute_latency` | Time to recompute on miss |
| `embedding/model_calls_saved` | Calls avoided via caching |
| `cache_memory_bytes` | Cache footprint by type |
| `stampede_waiters` | Requests waiting on the same key |
| `cross_scope_cache_denial` | Hits blocked due to scope/ACL mismatch; target is zero unauthorized deliveries |

Do not include raw queries, principal IDs, source titles, or full cache keys in metric labels. Use low-cardinality labels such as `cache_type`, `provider`, `result`, and `reason`. Link investigable request details via trace IDs inside a restricted audit store.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Key is just `hash(query)` | Cross-tenant or cross-permission data leakage | Include tenant, scope fingerprint, ACL revision, and policy version |
| Key includes tenant but omits ACL | Users within one tenant may hold different permissions | Add effective permission fingerprint and re-authorize |
| Relying solely on TTL for revocations | Revoked data keeps serving until TTL expires | Versioned keys, event invalidation, and authorization on hit |
| Cache lacks source versions | Stale evidence served after updates | Store source version / index generation and hydrate exact version |
| Omitting pipeline config from keys | Serves stale retriever/reranker results | Include pipeline fingerprint and cache schema version |
| Keying on raw query when rewrite uses history | Cross-conversation retrieval bleed | Key on effective query or history fingerprint |
| Caching full `Document` without re-authorizing | Sensitive text sits inside cached entry | Cache references, verify permissions, then hydrate |
| Using `latest` in source references | Citations or context drift to different versions | Pin immutable source versions |
| Keying answers on query alone | Returns answers from stale model/context/policy | Key on evidence, history, prompt, model, and safety versions |
| Invalidation events lack revisions | Peer instances keep serving old entries | Put revisions/generations in keys and reconcile |
| Accepting client-supplied cache keys | Cache poisoning or unauthorized scope access | Build keys server-side from verified principal and config |
| Sharing embedding caches cross-tenant unvetted | Content inference or correlation risks | Partition by tenant by default; share only if formally approved |

## 21. Implementation Workflow

1. Inventory cache layers and define exact stored values.
2. Identify principal, tenant, effective permission scope, ACL revision, and policy version.
3. Define source versions, index generations, and update/delete/quarantine flows.
4. Build pipeline fingerprints from settings that genuinely alter outputs.
5. Canonicalize queries/configs and generate HMAC fingerprints with managed key versions.
6. Design dedicated keys for embedding, query transform, retrieval, context, and answer caches.
7. Prefer caching source references; re-authorize and hydrate exact versions on hits.
8. Combine versioned keys, event invalidation, TTLs, and authorization on hit.
9. Handle cache stampedes, negative caching, and policy service outages.
10. Write tests for tenant isolation, ACL revocations, source updates, pipeline changes, and history-dependent queries.
11. Monitor hit rates, stale references, invalidation lag, denials, and cost savings.
12. Roll out via canary; when changing key schemas or pipelines, bump namespace versions and watch miss/recompute spikes.

Well-designed caching saves time and cost while preserving retrieval security invariants. Every cache key should describe the exact context that produced the result: who was authorized to read it, which sources and versions were used, and which pipeline processed the query. On a cache hit, the application must still verify permissions and freshness before injecting data into context. TTLs and hit rates are operational tools—they never replace access control.

## References

- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html)
- [Caffeine — High performance Java caching library](https://github.com/ben-manes/caffeine)
- [Redis — Cache invalidation](https://redis.io/glossary/cache-invalidation/)
- [Redis — Client-side caching](https://redis.io/docs/latest/develop/clients/client-side-caching/)
- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
