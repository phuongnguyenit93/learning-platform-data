# Caching Retrieval Results Bound to Filters, Access Permissions, and Data Versions

In a Spring AI application, a retrieval request typically passes through several steps: normalizing the question, generating an embedding, applying metadata filters, searching in VectorStore, ranking results, and optionally running a reranker. A retrieval result cache reduces response latency and load on the embedding model or vector store when equivalent requests occur repeatedly.

However, retrieval results depend on more than just the question. Two users submitting the exact same question may be authorized to read different documents. Even the same user changing a filter, tenant, permission group, index version, or search configuration can receive a different result set. If the cache key relies solely on query text, the cache can return out-of-scope data or leak content across users.

This lesson belongs to the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module. The module focuses on generating embeddings, storing vectors, and searching by semantic similarity using EmbeddingModel and VectorStore; alongside handling documents, chunking, metadata/filters, PGvector integration, retrieval quality evaluation, and search cost optimization. In this context, caching must accurately reflect the entire retrieval context and data lifecycle to improve performance while preserving correctness for filters and access control.

## Learning Objectives

After this lesson, you can:

- Distinguish an embedding cache from a retrieval result cache.
- Identify the required components of a cache key for a vector search request.
- Bind cache keys to tenant, effective filters, authorization scope, data versions, and retrieval configuration.
- Design a re-authorization check on cache reads and handle permission revocation.
- Invalidate caches when documents, metadata, ACLs, or indexes change.
- Control TTL, cache stampedes, sensitive data, and observability.
- Write unit tests and integration tests to catch under-scoped cache keys or stale results.

## Distinguishing Embedding Cache and Retrieval Result Cache

These two caches sit at different points in the pipeline and have different validity conditions.

| Cache Type | Stored Data | What the Key Must Reflect | What to Protect |
|---|---|---|---|
| Embedding cache | Vector of a passage or query | Normalized text, model/profile, model version, preprocessing config | Avoid mixing vectors from another model; limit storing sensitive text |
| Retrieval result cache | Retrieved chunks/documents, scores, and required metadata | Query, tenant, filters, effective permissions, data/index version, search config | Never return cross-tenant, unauthorized, misfiltered, or stale results |
| Reranking cache | Order or rerank scores of a candidate set | Query, versioned candidate list, reranker, and config | Never reuse rankings for a different candidate set or model |

An embedding cache can reuse vectors whenever content and embedding configuration match. A retrieval result cache depends on both the state of the data store and the access context at retrieval time. Therefore, caching a vector is not equivalent to caching a search result.

For example, the question "what is the refund process?" may yield the exact same query embedding for two users. Yet one user is only permitted to read internal policies of unit A, while the other is permitted to read documents of unit B. Identical query vectors do not imply identical result lists.

## A Cache Key Must Represent the Entire Retrieval Context

A cache key identifies a computation whose output can be safely reused. If two requests share a key while differing on any factor capable of changing the outcome, the cache risks returning incorrect data. Design the key from an authenticated and normalized Retrieval Context.

A retrieval result cache key typically includes the following groups of information:

| Component | Example | Why It Is Needed |
|---|---|---|
| Tenant or workspace | tenant-42 | Isolate data across customers or workspaces |
| Principal/permission scope | user scope fingerprint, entitlement version | Reflect documents the current principal is permitted to read |
| Effective filter | document type, status, time range, labels | Same query with different filters returns different results |
| Query fingerprint | hash of normalized question | Distinguish query content |
| Corpus/index generation | generation-2026-11-29 | Avoid serving results from an outdated dataset or index |
| Embedding profile | model, version, dimensions, preprocessing | Query vector and vector space must be compatible |
| Search profile | topK, threshold, metric, hybrid weights | Changing algorithms or parameters alters results |
| Reranker profile | model/version, prompt/configuration | Final ranking depends on the reranker |
| Cache schema/key version | retrieval-v3 | Enable controlled key structure and cache payload changes |

Not every application needs every field. Include every parameter that can actually affect results, and omit irrelevant fields to avoid excessive cache fragmentation.

### Tenant and Access Permission Scope

Tenant ID is the minimum isolation boundary when data is partitioned by customer. Never take a tenant from an arbitrary request field and trust it directly as a security boundary. The tenant must be resolved from an authenticated identity or trusted server-side context.

Access permissions may depend on user ID, groups, roles, projects, per-document ACLs, sharing expirations, or ownership relationships. Putting only a role name like `ADMIN` or `MEMBER` into the key is rarely sufficient. Two users with the same role can still be authorized to read two distinct sets of documents.

Two common approaches describe permission scope:

- **Per-principal key:** include the authenticated user identifier and entitlement version in the key. This is easy to reason about and safer when permissions vary heavily per individual, though it can reduce cache hit rates.
- **Authorization scope fingerprint key:** the server computes a fingerprint from the normalized effective permission set, tenant, and policy version. Users sharing the exact same permission scope can share cache entries if the system proves those scopes are equivalent.

Fingerprints must be derived from authoritative entitlement data. Never accept a client-supplied scope string. If the system uses document-level permissions, dynamic memberships, or expiring shares, the fingerprint must reflect those changes or a per-document live authorization check must run before returning results.

A conservative design combines tenant, principal or scope fingerprint, and an authorization epoch. When a principal's permissions or tenant policies change, the epoch increments so new cache keys no longer resolve to results produced under old permissions.

### Filters Must Be Server-Side Effective Filters

In Spring AI, VectorStore can accept filter expressions to constrain searches by metadata. For instance, applications filter by tenant, document type, publication status, or date range. Filters may originate from multiple sources:

- Mandatory server-enforced security constraints, such as tenant ID and ACLs.
- API-permitted business filters, such as document type or publish date.
- Optional user-selected conditions, within authorized limits.

Construct an effective filter after authenticating and combining these sources. The cache key must contain the fingerprint of the effective filter, not merely the client-submitted filter. Even if the client sends no filter, the server may inject tenant and ACL clauses; two requests with identical user-supplied filters must still not share cache entries when their effective scopes differ.

Do not normalize filters by stripping whitespace or sorting strings arbitrarily. That can produce identical fingerprints for two expressions with different meanings. Normalize the expression AST or a typed filter object: sort map keys, normalize types and value representations, and preserve AND/OR grouping and operators. Reorder branches only when the operation is genuinely commutative under the filter's semantics.

When using filter expression strings, never concatenate raw user input directly into expressions. Use a builder or adapter-appropriate binding/escaping mechanism. Cache keys do not replace safe filter construction.

### Data and Index Versioning

Search results change when documents are added, edited, deleted, re-chunked, metadata-updated, ACL-updated, or when indexes are rebuilt. If the cache key does not reflect those changes, the cache may keep returning deleted documents or miss newly ingested ones.

An operationally straightforward pattern assigns each tenant or collection a generation/version. Cache keys embed the active generation. Whenever a change affects retrieval results, the system increments the generation; subsequent requests automatically route to the new cache namespace.

Generations should be managed in a consistent store and updated alongside the data mutation workflow. In asynchronous ingestion pipelines, use a transactional outbox or durable event to signal a version increment once changes are persisted. Do not increment the version before new data is actually queryable, or requests may compute new keys while reading an old index.

When deploying a new index generation, build, validate, and then switch an alias or query route to the new generation. Publish the new generation only after the index is ready. Cache keys pinned to the published generation prevent mixing results from two indexes inside one cache namespace.

Incrementing a single tenant-wide version on every update keeps correctness simple but can cause high cache miss rates. Larger systems can scope versions per collection, corpus, document type, or partition. Ensure every factor affecting retrieval falls within the scope of the updated version.

### Retrieval and Reranker Configuration

With the same query, filter, and data, changing `topK`, similarity threshold, distance metric, hybrid search weights, search mode, or reranker can change the result list and ranking. Those parameters belong in the search profile fingerprint.

For example, a cache entry for `topK=5` cannot satisfy `topK=20` if only five results were stored. You can design a cache storing a larger candidate set and slicing to `topK`, but only when filtering, ranking, thresholds, and reranking semantics permit exact reuse. That is a specialized optimization requiring measurement, not a default assumption.

Whenever changing embedding models, tokenizers, preprocessing, dimensions, or reranking models, bump the profile version. Two models sharing a commercial name but differing in revision or configuration can still produce different vectors and rankings.

## Generating Stable Cache Keys Without Exposing Query Data

Do not place raw questions, filters containing sensitive data, or document lists into Redis or cache key names. Keys often appear in admin tools, logs, metrics, and traces. Instead, build a canonical representation of the Retrieval Context and hash or HMAC it.

A key can follow this logical layout:

~~~text
retrieval:v3:
  tenantFingerprint:
  authorizationFingerprint:
  effectiveFilterFingerprint:
  queryFingerprint:
  corpusGeneration:
  embeddingProfile:
  searchProfile:
  rerankerProfile
~~~

This illustrates the components only. In implementation, build a canonical payload with deterministic field order and encoding, then compute SHA-256 or HMAC-SHA-256. HMAC is preferable when you want to deter guessing queries from hashes for low-entropy inputs. HMAC secrets must be managed and rotated; key versions should appear in the namespace.

The Java example below illustrates a data model for a cache key. Canonical serialization is separated out to enforce consistent field ordering, filter normalization, and numeric formatting.

~~~java
public record RetrievalCacheContext(
    String tenantFingerprint,
    String authorizationFingerprint,
    String effectiveFilterFingerprint,
    String queryFingerprint,
    String corpusGeneration,
    String embeddingProfile,
    String searchProfile,
    String rerankerProfile,
    int keyVersion
) {
}
~~~

A factory converts the context into a key via HMAC. Canonical serialization and the HMAC secret provider are separate dependencies, avoiding ad-hoc string concatenation across services.

~~~java
public final class RetrievalCacheKeyFactory {

    private final CanonicalSerializer serializer;
    private final HmacService hmacService;

    public RetrievalCacheKeyFactory(
            CanonicalSerializer serializer,
            HmacService hmacService) {
        this.serializer = serializer;
        this.hmacService = hmacService;
    }

    public String create(RetrievalCacheContext context) {
        byte[] canonical = serializer.serialize(context);
        String digest = hmacService.sha256(context.keyVersion(), canonical);
        return "retrieval:v" + context.keyVersion() + ":" + digest;
    }
}
~~~

In production implementations, the canonical serializer must guarantee:

- Fields are always written in a deterministic order.
- `null`, empty strings, and absent fields have distinct representations when their semantics differ.
- Integers, floating-point numbers, timestamps, and Unicode are normalized consistently.
- Lists are sorted only when order does not affect results.
- The effective filter has been built and validated server-side.
- No secrets, access tokens, or sensitive data are embedded directly in the key.

Never use Java object `hashCode()` as a persistent cache key. `hashCode` is not a stable serialization format across application versions or processes. Likewise, do not hash maps whose iteration order depends on implementation details.

## Safe Cache-Aside Flow for Retrieval

A typical cache-aside flow executes these steps:

1. Authenticate the principal and resolve the tenant from the security context.
2. Compute the effective permission scope or authorization fingerprint.
3. Build the effective filter from server-side security constraints and valid business filters.
4. Read the active corpus generation and profile versions.
5. Normalize the query and construct `RetrievalCacheContext`.
6. Generate the cache key from the canonical context.
7. Read the cache. On hit, check current permissions on the documents before returning results.
8. On miss, query VectorStore using a `SearchRequest` with the effective filter, map results to the required DTO, verify permissions, and populate the cache.
9. Return the permission-checked result list truncated to `topK`.

Flow diagram:

~~~mermaid
flowchart TD
    A[Retrieval request] --> B[Authenticate principal and tenant]
    B --> C[Compute scope and effective filter]
    C --> D[Read corpus generation and search profile]
    D --> E[Build canonical context and cache key]
    E --> F{Cache hit?}
    F -- Yes --> G[Verify current permissions per document]
    F -- No --> H[VectorStore search with effective filter]
    H --> I[Map to retrieval DTO]
    I --> J[Verify permissions and store in cache]
    J --> G
    G --> K[Limit to topK and return results]
~~~

Crucially, even cache hits pass through permission verification. Including a scope fingerprint in the cache key prevents cross-scope mixing; re-checking permissions protects against revocations, ACL edits, or version sync lags. For low-sensitivity data in systems with strong ACL versioning, you can choose an appropriate verification level, provided you can prove synchronization latency and missing-event behavior.

### Cache-Aside Service Example

The snippet below shows the processing structure. Interfaces such as `AuthorizationService`, `RetrievalContextFactory`, and `RetrievalResultCache` are application abstractions; implement them according to your actual security model and cache backend.

~~~java
public final class CachedRetrievalService {

    private final AuthorizationService authorizationService;
    private final RetrievalContextFactory contextFactory;
    private final RetrievalResultCache cache;
    private final VectorSearchGateway vectorSearchGateway;

    public CachedRetrievalService(
            AuthorizationService authorizationService,
            RetrievalContextFactory contextFactory,
            RetrievalResultCache cache,
            VectorSearchGateway vectorSearchGateway) {
        this.authorizationService = authorizationService;
        this.contextFactory = contextFactory;
        this.cache = cache;
        this.vectorSearchGateway = vectorSearchGateway;
    }

    public List<RetrievedChunk> search(
            AuthenticatedPrincipal principal,
            RetrievalCommand command) {

        AuthorizedScope scope =
            authorizationService.resolveScope(principal, command);

        RetrievalPlan plan = contextFactory.create(command, scope);

        List<RetrievedChunk> candidates = cache.get(plan.cacheKey())
            .orElseGet(() -> {
                List<RetrievedChunk> found =
                    vectorSearchGateway.search(plan);
                List<RetrievedChunk> authorized = found.stream()
                    .filter(chunk -> authorizationService.canRead(
                        principal, scope, chunk.documentId()))
                    .toList();
                cache.put(plan.cacheKey(), authorized, plan.cacheTtl());
                return authorized;
            });

        // Permissions may have changed since the data was cached.
        return candidates.stream()
            .filter(chunk -> authorizationService.canRead(
                principal, scope, chunk.documentId()))
            .limit(plan.topK())
            .toList();
    }
}
~~~

This is an architectural illustration, not a class to copy verbatim into every application. In some systems, post-cache authorization filtering can shrink the list below `topK`. In that situation, the service may perform cursor-based follow-up queries or use a bounded larger `candidateK`, while preserving the effective filter and checking permissions on every result. Never skip permission checks just to fill `topK`.

If the cache stores a list already filtered for a specific scope, the key must reflect that scope and filter. If the cache stores a broader candidate set for reuse across multiple users, that candidate set must never be returned directly; each request must reapply current tenant, ACL, and filter checks. The second pattern is more complex and error-prone, so use it only with a clearly verified control model.

### Applying Filters to VectorStore

At the retrieval layer, the application translates the effective filter into a filter expression supported by the adapter. The illustrative example below assumes the application has already built a safe filter from authenticated tenant and business conditions.

~~~java
SearchRequest request = SearchRequest.builder()
    .query(plan.query())
    .topK(plan.candidateK())
    .similarityThreshold(plan.similarityThreshold())
    .filterExpression(plan.vectorStoreFilter())
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

API names and filter capabilities vary across Spring AI versions and individual VectorStore adapters. Inspect your adapter to confirm how `Filter.Expression` is passed, metadata support, `topK` limits, and similarity ordering. Do not assume every backend supports the exact same operator set or null semantics.

Security filters should be pushed down to backend query execution whenever the adapter supports it, and simultaneously verified in the service before returning content. If the backend cannot enforce required ACL predicates, the application must implement safe candidate fetching, authorization filtering, and backfill querying. Filtering only after fetching a tiny batch can starve users of valid results; filtering only in the backend without application-boundary checks relies too heavily on untrusted metadata.

## Managing the Cache When Data or Permissions Change

Cached results are a time-bounded copy of search results. The system must define which events invalidate that copy.

| Event | What Can Change | Recommended Action |
|---|---|---|
| Document/chunk added | Candidate set, ranking | Increment corpus generation or invalidate by partition |
| Content edited | Embedding, chunks, scores, and ranking | Update data version; purge related cache entries |
| Document deleted | Content and results | Tombstone/delete record, increment version, and evict from cache |
| Metadata/filter field edited | Result set | Increment version or invalidate by document/partition |
| Permission revoked | Authorized document set | Increment authorization epoch, emit invalidation, and recheck on hit |
| Permission granted | Result set may expand | Increment authorization epoch to avoid serving incomplete cached results |
| Embedding model/index changed | Vector space and results | Update embedding profile or corpus generation |
| `topK`/threshold/reranker changed | Result list or ranking | Update search/reranker profile in key |

### Versioning Is Often Easier to Control Than Per-Key Deletion

Deleting individual cache keys is difficult because a single document can appear across many different queries, filters, and scopes. The system may not know every key that depends on that document. Versioning creates a new namespace and renders old keys unused.

For example, a cache key namespaced by tenant and generation:

~~~text
retrieval:v3:tenant-42:generation-108:<digest>
~~~

When ingestion finishes and generation increments from 108 to 109, new requests read only from the generation 109 namespace. Old keys become logically obsolete and are reclaimed physically via TTL or eviction policies.

Versioning must avoid race conditions. If the generation increments before new vectors and metadata are queryable, cache misses will query VectorStore, receive old data, and cache it under the new generation. Clearly define commit timing, index readiness timing, and generation publication timing. With blue/green indexing workflows, publish the generation alongside the alias or routing target only after verification succeeds.

### Permission Revocation Must Prioritize Correctness

When an ACL is revoked, waiting for TTL expiration can let users keep seeing content they are no longer allowed to access. For sensitive data, short TTLs alone are not a sufficient control.

A revocation workflow should:

1. Write the ACL change to the authoritative data source.
2. Increment the appropriate authorization epoch or version.
3. Emit a durable invalidation event to delete affected entries where feasible.
4. On cache hits, verify current permissions before returning content.
5. Track propagation lag from ACL commit until all components observe the new version.

If invalidation events are delayed or lost, live permission checks still prevent serving content to a revoked principal. When new permissions are granted, bumping the version prevents serving stale caches that lack newly accessible documents.

### TTL as a Defense-in-Depth Layer

TTL caps cache entry lifetimes and reclaims memory. However, TTL cannot replace versioning and authorization checks. An entry with a 30-second TTL can still leak data for 29 seconds after permission revocation if the system skips authorization checks on read.

Configure distinct TTLs based on data characteristics:

- Popular queries over a stable corpus can use longer TTLs.
- Results depending on frequently changing metadata should use short TTLs.
- Sensitive content or rapidly changing permissions may bypass caching altogether, or cache strictly per principal with permission checks on every read.
- Empty results can be cached briefly provided the key covers all filters, scopes, and generations.

Add a small random jitter to TTLs to prevent many keys from expiring simultaneously. Jitter does not eliminate versioning requirements; it simply smooths load during cache refreshes.

## Preventing Cache Stampedes and Protecting VectorStore

When a popular key expires, many concurrent requests can hit the embedding model and VectorStore simultaneously. This erases caching benefits and can cause overload.

Common techniques:

- **Per-key single-flight:** only one request executes retrieval; concurrent requests wait for the result or read the cache once populated.
- **Leased distributed locks:** used when multiple instances coordinate; locks must include expiration, ownership tokens, and crash recovery.
- **TTL jitter:** spread out expiration timestamps.
- **Refresh ahead:** proactively refresh popular keys before expiry, strictly using the active context/version.
- **Load shedding/caps:** semaphores, bulkheads, or rate limits on the cache miss path.
- **Bounded negative caching:** cache empty results briefly to avoid wasteful repeated queries, but never cache technical errors such as timeouts or connection failures as empty results.

Stale-while-revalidate can help for slowly changing data, but assess security risks separately. Never serve stale results after the authorization epoch or corpus generation has changed. If the active version cannot be confirmed, treat the lookup as a miss.

Lock keys must also enforce the same tenant isolation and request context boundaries. A distributed lock keyed only by query can force different tenants' requests to wait on one another; worse, if results leak across scopes, locking does not fix a flawed cache key.

## Protecting Cached Content and Metadata

Retrieval results may include raw chunk text, document titles, paths, owners, classification labels, or personal data. Therefore, the cache backend stores application data and requires security controls comparable to VectorStore.

Key practices:

- Store only fields required by downstream steps; do not serialize whole domain objects or credentials.
- Never log queries, chunk text, sensitive filters, or full cache keys.
- Use TLS for connections to Redis or cache services, dedicated application authentication, and least-privilege access.
- Restrict network access, namespaces, and key prefixes per environment/tenant where required by architecture.
- Set TTLs and eviction policies; monitor memory usage and entry sizes.
- Never use Java native serialization for untrusted objects. Prefer DTOs and schema-explicit serializers.
- Encrypt data at rest if mandated by data protection policies; manage keys and rotation separately.
- Implement cache deletion workflows for user data erasure requests or retention expiration.

Never store access tokens, API keys, or security context objects inside the retrieval cache. Store principal IDs or fingerprints designed solely for cache identification, and only when needed.

When sharing a cache across multiple tenants, partition via key namespaces and enforce access controls on the cache backend. Prefixes are not a sole security boundary: the service must still construct keys from authenticated tenants and never let clients choose namespaces arbitrarily.

## Choosing a Result Storage Strategy

Caches can store full result lists or only document references.

| Storage Style | Advantages | Drawbacks |
|---|---|---|
| Store full chunks and needed metadata | Fast cache hits, fewer VectorStore reads | Sensitive data exists in an extra copy; requires tight invalidation |
| Store document/chunk IDs and versions | Smaller payload; can read fresh content from source of truth | Cache hits still require backend reads and version verification |
| Store candidate IDs with scores | Preserves candidate ranking; allows applying live permissions | Requires content hydration and handling deleted documents |
| Store final reranked results | Saves reranker cost | Tightly coupled to query, candidate set, model, and config |

For sensitive documents, storing IDs and versions often reduces copies of raw content. However, hydrating by ID without checking permissions and versions can still expose stale or unauthorized data. Caching full chunks is suitable only when retention, invalidation, and authorization controls are well defined.

Do not cache a `topK` list and serve it to a request asking for a larger `topK`. If caching a broader candidate set, explicitly fix maximum `candidateK`, metric, filters, and reranker. Then test that slicing the list for any smaller `topK` matches direct querying within accepted bounds.

## Testing Cache Keys and Security Behavior

Critical tests must prove that two requests share cache entries only when their contexts are genuinely equivalent.

| Scenario | Expected Behavior |
|---|---|
| Same tenant, principal/scope, query, filter, generation, and profiles | Allowed to cache hit |
| Different tenant | Cache miss; never return another tenant's results |
| Same role but different user with distinct ACLs | Not shared if effective scope differs |
| Different effective filter | Cache miss |
| Identical client filter but server adds different ACL | Different cache key |
| Authorization epoch changes | Different cache key and permissions re-verified |
| Corpus generation changes | Different cache key |
| Embedding profile or reranker version changes | Different cache key |
| `topK` or threshold changes | Different cache key if results are affected |
| Document deleted or permission revoked | No longer returned from cache |
| Cache backend timeout | Follows fallback or error policy; not treated as empty result |
| Two concurrent cache misses | Backend calls stay within designed concurrency limit |

### Unit Test Example for Key Isolation

The following example focuses on the principle: every field capable of changing output must affect the digest. Canonical serializer and HMAC service are mocked to test the factory; integration tests should also test the real serializer.

~~~java
class RetrievalCacheKeyFactoryTest {

    @Test
    void differentAuthorizationScopeProducesDifferentKey() {
        RetrievalCacheContext first = context(
            "tenant-A", "scope-user-1", "filter-7",
            "query-abc", "generation-12", "embed-v2",
            "search-top5", "reranker-v1", 3
        );

        RetrievalCacheContext second = context(
            "tenant-A", "scope-user-2", "filter-7",
            "query-abc", "generation-12", "embed-v2",
            "search-top5", "reranker-v1", 3
        );

        assertNotEquals(keyFactory.create(first), keyFactory.create(second));
    }

    @Test
    void differentCorpusGenerationProducesDifferentKey() {
        RetrievalCacheContext first = context(
            "tenant-A", "scope-1", "filter-7",
            "query-abc", "generation-12", "embed-v2",
            "search-top5", "reranker-v1", 3
        );

        RetrievalCacheContext second = context(
            "tenant-A", "scope-1", "filter-7",
            "query-abc", "generation-13", "embed-v2",
            "search-top5", "reranker-v1", 3
        );

        assertNotEquals(keyFactory.create(first), keyFactory.create(second));
    }
}
~~~

This is an illustrative test snippet; the `context` helper and `keyFactory` are initialized in the test fixture. Add similar tests for tenant, filter, query, embedding profile, search profile, reranker profile, and key version.

### Integration Test for Permission Revocation

A useful integration test scenario:

1. Create tenant A and two principals A1, A2.
2. Create document D1 in tenant A and grant read permission to A1.
3. Send a query as A1; verify VectorStore is called and the result is cached.
4. Revoke A1's read permission on D1 and update the ACL/authorization epoch.
5. Resend the same query as A1.
6. Verify the new cache key or re-authorization step excludes D1 from the results.
7. Send a query as a principal in tenant B and verify D1 cannot be read.
8. Inspect logs/traces to confirm neither D1 content nor sensitive queries appear.

This test must cover both the cache hit path and the cache miss path. Testing only the miss path misses the most common bug: data served directly from cache without checking current permissions.

## Observing Cache Effectiveness and Failures

A high cache hit rate does not guarantee the cache is working correctly. Monitor performance, data freshness, and security boundaries together.

Useful metrics:

- Cache hits, misses, bypasses, and evictions by cache namespace or query type.
- p50/p95/p99 latency for cache reads, VectorStore searches, and total retrieval.
- `EmbeddingModel` and VectorStore calls avoided via cache hits.
- Cache entries rejected due to generation or authorization epoch mismatch.
- Results filtered out after authorization checks on cache hits.
- Cache stampedes, lock waits, lock timeouts, and concurrent refreshes.
- Entry sizes, memory usage, eviction pressure, and backend errors.
- Propagation lag from document/ACL mutation until the new version takes effect.

Avoid attaching tenant ID, user ID, query, or document ID as high-cardinality metric labels. Use bounded labels such as cache name, result status, adapter type, or search profile. Detailed IDs can be written to controlled audit logs when needed for investigation, while still avoiding logging query text and chunks.

Logs should capture correlation ID, cache hit/miss, active version/profile, and processing duration. Do not log raw keys if digests can be correlated back to sensitive data; never log HMAC secrets. When debugging is required, log truncated fingerprints under explicit retention and access controls.

## Implementation Workflow in a Spring AI Application

You can roll this out in the following steps:

1. Decide whether the cache sits before or after VectorStore, and whether a reranker is in the pipeline.
2. List all parameters that alter results: tenant, ACLs, effective filter, query, generation, embedding profile, search profile, and reranker.
3. Build the retrieval context strictly from server-verified data.
4. Normalize filters into typed structures and generate stable fingerprints.
5. Generate cache keys from canonical payloads via hash/HMAC; version the key schema.
6. Implement the cache-aside service and ensure cache hits still verify current permissions.
7. Define TTL, invalidation, generation publication, and failure handling.
8. Limit concurrent cache misses to protect `EmbeddingModel` and VectorStore.
9. Write unit tests for key isolation and integration tests for ACL changes, data updates, deletions, and index switches.
10. Track hit rates alongside latency, invalidation lag, stale results, and authorization-filtered results.

Do not enable result caching across every endpoint immediately upon adding Redis or Spring Cache. Start with one flow that has clear filters and permissions, define its exact cache context, and verify data-mutation and ACL-change scenarios. Once metrics are validated, expand incrementally per query type.

## Common Design Pitfalls

**Using only the query as the key.** The same question can belong to different tenants, users, filters, or data generations. This bug can serve wrong results and leak data.

**Using role names instead of effective permissions.** Roles fail to capture memberships, ownership, document ACLs, and sharing grants. Use versioned principal or scope fingerprints.

**Trusting client-supplied filters.** Clients could drop tenant filters or inject conditions to read unauthorized data. The server must build the effective filter from trusted context and include that filter's fingerprint in the key.

**Relying solely on TTL for permission revocation.** TTL limits lifetime but does not make revocations effective immediately. Increment the authorization epoch and recheck permissions before serving cached results.

**Forgetting corpus generation.** Caches can return deleted chunks or outdated rankings after ingestion or re-indexing. Data versions must be embedded in keys and published at the right point.

**Omitting `topK` or reranker from the search profile.** Caches from an old configuration can return the wrong result count or ordering. Configuration fingerprints must represent every pipeline stage that affects output.

**Caching errors as empty results.** Timeouts, circuit breakers, or connection failures do not mean zero documents matched. Cache only valid business outcomes; distinguish empty results from retrieval failures.

**Checking permissions after streaming partial results.** Never stream or emit content before verifying permissions on the entire payload to be returned. For sensitive data, authorization checks must finish before response serialization.

**Sharing a cache without tenant namespacing.** Hashing queries with HMAC does not create tenant isolation on its own. Tenant and scope must remain explicit components of the context.

**Failing to test serializer stability.** If map ordering or numeric formatting changes across releases, keys can shift unexpectedly or distinct contexts can collide. Canonical serialization needs dedicated tests and a key schema version.

## Pre-Production Checklist for Retrieval Caching

- [ ] Tenant is resolved from an authenticated identity.
- [ ] Effective filter includes server-enforced security constraints.
- [ ] Cache keys include principal or authorization scope fingerprint and version.
- [ ] Query, filter, corpus generation, and embedding/search/reranker profiles are reflected whenever they affect output.
- [ ] Canonical serialization is deterministic; keys use hash/HMAC instead of raw queries.
- [ ] Cache hits verify current permissions before returning content.
- [ ] ACL revocations, document updates/deletes, and index switches have versioning/invalidation mechanisms.
- [ ] TTL and eviction policies match data sensitivity and churn rate.
- [ ] Concurrent cache misses are bounded; cache errors are handled differently from empty results.
- [ ] Cache DTOs contain only needed fields and are protected in transit and at rest.
- [ ] Unit tests prove key isolation; integration tests prove no data leaks on cache hits.
- [ ] Metrics track latency, hit/miss, invalidation lag, and permission-filtered results without high cardinality.

## Conclusion

Retrieval result caching is only safe when the cache key represents the full context capable of changing results. Tenant, effective permissions, effective filter, query, corpus/index version, and retrieval configuration must be normalized into an auditable, versioned context. Cache hits must still respect live permissions; ACL, document, and index changes must invalidate stale caches through observable mechanisms. When these boundaries are properly designed, caching lowers latency and reduces load on `EmbeddingModel` and VectorStore while keeping results accurate for both the data and the caller.
