# Wrapping a VectorStore to Apply Filtering, Auditing, or Caching Policies

In a Spring AI application, business services typically call `VectorStore` directly to write `Document`s or search for similar content. As the application grows, multiple services begin needing the same set of policies: scoping data by tenant, recording latency and errors, caching query results, invalidating caches after writes/deletes, or blocking unauthorized operations. If each service implements these policies independently, behavior drifts and it becomes all too easy for one query path to forget a filter.

The Decorator pattern wraps a `VectorStore` inside another object that still implements the `VectorStore` interface. Services continue using the familiar API, while the wrapper enforces policies before or after forwarding calls to the backend. You can use a single wrapper for one policy or compose multiple wrappers in an explicit order.

In Spring AI 2.1, `VectorStore` includes write, delete, and retrieval operations; `VectorStoreRetriever` exposes only the read surface. When writing a decorator, you must forward every method supported by the backend, including newer default methods such as `upsert` and searching with a query embedding. A wrapper that only wraps `similaritySearch(SearchRequest)` can accidentally break other overloads or bypass policies on alternate call paths.

After this lesson, you will be able to:

- Explain the decorator pattern and why to wrap `VectorStore` at the application layer.
- Separate policies, logging, caching, and backends into independent responsibilities.
- Enforce mandatory tenant filters across all search queries.
- Attach tenant metadata when adding or upserting `Document`s.
- Restrict deletion by ID by verifying ownership.
- Record latency, result counts, cache hits, and errors without leaking content.
- Design cache keys incorporating tenant, filters, `topK`, threshold, and data versions.
- Invalidate caches after writes or deletes, even when a batch may have partially succeeded.
- Forward the entire Spring AI 2.1 `VectorStore` API properly.
- Configure wrappers as Spring beans without introducing dependency cycles.
- Test tenant isolation, cache invalidation, and opt-in methods.

## 1. Why wrap a VectorStore?

Suppose a RAG application serves multiple customers on a shared vector index. Every `Document` carries `tenant_id` metadata. When a user from tenant A asks a question, every query must stay restricted to tenant A's data. At the same time, the system wants to cache popular queries, record latency, and count results to track quality.

If each service adds filters on its own, a new service may forget `tenant_id`. If each service logs on its own, one might log queries or `Document`s containing sensitive data. If each place caches on its own, cache keys might omit filters or tenants and accidentally serve another customer's data.

A decorator consolidates shared policies into a single control point:

~~~mermaid
flowchart LR
    A[RAG service] --> B[VectorStore decorator]
    B --> C[Policy filter]
    C --> D[Cache]
    D --> E[Audit / metrics]
    E --> F[Spring AI VectorStore backend]
    F --> G[PGvector, Redis, Qdrant, ...]
~~~

Common policies:

| Policy | When executed | Goal |
|---|---|---|
| Tenant filter | Before similarity search and delete-by-filter | Isolate data per tenant |
| Metadata enrichment | Before add or upsert | Attach source, tenant, classification, or version |
| Authorization | Before query, delete, or write | Block out-of-scope operations |
| Audit | Before and after backend calls | Record actor, operation, outcome, and errors |
| Metrics | After or around calls | Measure latency, result counts, and errors |
| Cache | Before search; invalidate after mutations | Reduce latency and backend load |
| Retry / timeout | Around backend calls | Control network failures and wait durations |

Not every policy belongs in the same class. Separating responsibilities lets you swap cache providers without touching tenant logic, or change auditing without affecting filter construction.

## 2. Decorators preserve the VectorStore contract

A decorator implements the same interface as the wrapped object. Therefore, services can accept a `VectorStore` without knowing how many policy layers sit underneath.

Conceptual example:

~~~java
public final class LoggingVectorStore implements VectorStore {

    private final VectorStore delegate;

    public LoggingVectorStore(VectorStore delegate) {
        this.delegate = delegate;
    }

    @Override
    public void add(List<Document> documents) {
        long started = System.nanoTime();
        try {
            delegate.add(documents);
        }
        finally {
            long elapsed = System.nanoTime() - started;
            // Log operation and duration; do not log document content.
        }
    }

    // Remaining methods must also be forwarded or have policies applied.
}
~~~

This is an illustrative skeleton. A production decorator must handle every method on the interface, including default methods with specific behaviors.

### 2.1. Methods to watch out for in Spring AI 2.1

`VectorStore` extends `DocumentWriter` and `VectorStoreRetriever`. The API surface includes:

| Method | Role | Notes when wrapping |
|---|---|---|
| add(List<Document>) | Write Documents; store generates embeddings using configured model | Apply metadata policy and invalidate cache |
| upsert(List<EmbeddedDocument>) | Write Documents with application-supplied embeddings | Opt-in default method; must delegate to preserve backend support |
| delete(List<String>) | Delete by ID | Verify ownership if sharing an index across tenants |
| delete(Filter.Expression) | Delete by metadata filter | Combine with mandatory policy filter |
| delete(String) | Default method accepting string filter | Parses to Expression by default and calls delete(Expression) |
| similaritySearch(SearchRequest) | Search with query, topK, threshold, and filter | Apply policy filter before calling backend |
| similaritySearch(String) | Default method building SearchRequest from query text | Passes through SearchRequest method unless dispatch is altered |
| similaritySearch(float[], SearchRequest) | Search using precomputed query vector | Opt-in default method; wrapper must delegate explicitly |
| getName() | VectorStore name | Can return wrapper name or backend name |
| getNativeClient() | Return native client if provided by implementation | Could expose a path bypassing policies |
| write(List<Document>) / accept(List<Document>) | Inherited write APIs | Route to add so policies still apply |

Two default methods deserve special attention:

- `upsert(List<EmbeddedDocument>)` throws `UnsupportedOperationException` by default. Backends that support it override this method. If a decorator fails to override it, callers hit the decorator's default method and receive an error even though the underlying backend supports it.
- `similaritySearch(float[], SearchRequest)` is also an opt-in capability. Decorators must override and forward this method so backends can use application-supplied query embeddings.

Conversely, `similaritySearch(String)` builds a `SearchRequest` by default and calls `similaritySearch(SearchRequest)` on `this`. `delete(String)` parses the expression by default and calls `delete(Filter.Expression)`. Thus, once a wrapper overrides those two target methods, default call paths still flow through the policy.

### 2.2. Forward everything before adding policies

When creating a wrapper, list every method on the interface for your Spring AI version. Never assume a wrapper preserves all capabilities just because the code compiles: a default method can compile cleanly yet throw `UnsupportedOperationException` at runtime.

In particular, never replace `upsert` with `add`. `add` generates embeddings from text via the store's `EmbeddingModel`, whereas `upsert` writes precomputed vectors with replace-by-ID semantics on supporting backends. The two operations are not equivalent.

## 3. Choosing where to place policies

You can wrap `VectorStore` at three levels:

1. **Use-case-specific adapter**: a particular service calls a wrapper with its own policy, such as restricting searches to published documents.
2. **Shared decorator**: all services receive the same wrapper enforcing tenant, audit, or caching policies.
3. **Layered decorators**: each layer solves a single concern, such as tenant policy → cache → backend.

If a policy acts as a security boundary like tenant isolation, place it at the outermost layer through which every access path must pass. Never allow another service to inject the backend directly and bypass the policy.

Typical ordering:

~~~text
RAG service
  -> TenantPolicyVectorStore
      -> SearchCache
          -> Audit / application metrics
              -> Backend VectorStore
~~~

Tenant policy runs before caching so cache hits cannot bypass tenant checks. Cache keys must include the tenant and policy filters. Auditing can sit outside the cache if you also want to record cache hits; backend observation measures only actual database calls.

A single decorator can combine multiple policies, but keep separate helpers for filter construction, cache keys, audit events, and authorization checks. If the class becomes hard to test, split it into independent decorators.

## 4. Enforcing mandatory tenant filters

A single vector index may store data for multiple tenants. Every `Document` must receive `tenant_id` metadata on write. Every query must combine the application's filter with a mandatory server-generated filter.

Example caller-requested filter:

~~~text
status == 'published' AND category == 'security'
~~~

Mandatory server filter:

~~~text
tenant_id == 'tenant-42'
~~~

The final filter must be:

~~~text
tenant_id == 'tenant-42'
AND status == 'published'
AND category == 'security'
~~~

Never let a user-supplied filter replace the tenant filter. Likewise, never build query strings by concatenating tenant IDs into filter strings; use `FilterExpressionBuilder` to construct typed expressions.

### 4.1. Combining Filter.Expression

Spring AI provides `FilterExpressionBuilder`:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

var tenantFilter = b.eq("tenant_id", "tenant-42");
var statusFilter = b.eq("status", "published");
var finalFilter = b.and(tenantFilter, statusFilter).build();

SearchRequest request = SearchRequest.builder()
    .query("How to secure a vector database")
    .topK(8)
    .filterExpression(finalFilter)
    .build();
~~~

When receiving an existing `SearchRequest`, copy it with `SearchRequest.from(request)` and replace the filter with the combined expression:

~~~java
private SearchRequest applyTenantFilter(
        SearchRequest request,
        String tenantId) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();
    var mandatory = b.eq("tenant_id", tenantId);
    var callerFilter = request.getFilterExpression();

    var combined = callerFilter == null
        ? mandatory.build()
        : b.and(
            mandatory,
            new FilterExpressionBuilder.Op(callerFilter)
        ).build();

    return SearchRequest.from(request)
        .filterExpression(combined)
        .build();
}
~~~

`FilterExpressionBuilder.Op` can wrap an existing `Filter.Expression`. This lets the wrapper preserve the caller's predicates and conjoin the tenant predicate with `AND`.

### 4.2. Filters must come from the security context

The tenant ID must come from the authenticated principal or a server-side `TenantContext`. Never trust a tenant ID in query parameters, request bodies, or frontend-submitted metadata.

When writing `Document`s, the wrapper must also verify tenant metadata:

- If the `Document` lacks `tenant_id`, attach the current tenant.
- If the `Document` has a `tenant_id` matching the current tenant, allow it to proceed.
- If the `Document` has a different `tenant_id`, reject the operation.

Example:

~~~java
private Document attachTenant(Document document, String tenantId) {
    Object existing = document.getMetadata().get("tenant_id");

    if (existing != null && !tenantId.equals(existing)) {
        throw new TenantBoundaryViolationException(
            "Document belongs to another tenant"
        );
    }

    return document.mutate()
        .metadata("tenant_id", tenantId)
        .build();
}
~~~

`Document.mutate()` creates a new builder from existing content, media, metadata, and fields. This preserves the ID and content while adding tenant metadata without mutating the input object.

### 4.3. Portable filters still require backend-specific testing

`Filter.Expression` is a common syntax, yet each vector store translates it into its own native query. Operators, data types, null semantics, and filter execution order can differ.

For tenant isolation:

- Verify whether the backend pushes filters down server-side before ranking.
- Verify that filter fields are declared/indexed as required by the backend.
- Test that tenant A cannot retrieve tenant B's results across every overload.
- If a backend cannot guarantee pre-retrieval filtering or lacks strong enough isolation, use separate collections/indexes/databases for high-isolation tenants.

Never rely on fetching a large `topK` and filtering results in Java to enforce tenant boundaries. Cross-tenant data has already entered the process and could surface in logs, traces, or caches.

## 5. Protecting delete operations

Search queries have tenant filters, whereas deletion by ID takes a plain list of IDs. `VectorStore` does not inherently know which tenant owns an ID. If a wrapper simply calls `delegate.delete(ids)`, a caller could attempt to delete another tenant's IDs.

For a shared index, one of these mechanisms is required:

- Query a manifest/ownership repository to verify all IDs belong to the current tenant.
- Use tenant-scoped structured IDs and verify signatures/ownership before deleting.
- Separate stores or collections per tenant.
- Do not expose delete operations to services without data governance privileges.

Example using an ownership repository:

~~~java
public void delete(List<String> ids) {
    String tenantId = tenantContext.requireTenant();

    ownershipRepository.assertAllOwnedByTenant(tenantId, ids);

    try {
        delegate.delete(ids);
    }
    finally {
        cache.evictTenant(tenantId);
    }
}
~~~

If ownership cannot be verified, delete-by-ID must be rejected in a tenant-scoped wrapper. Never infer ownership merely because IDs look hard to guess.

For delete-by-filter, the wrapper conjoins the tenant filter into the expression before calling the backend. Deletion policies may differ from retrieval policies; do not reuse a document-visibility filter for deletion if that filter does not accurately represent administrative permissions.

## 6. Recording activity without leaking data

A logging decorator is useful for recording:

- Operation: `add`, `upsert`, `delete`, or `query`.
- Backend name.
- Pseudonymized tenant or appropriate internal identifier.
- Start time, duration, and outcome.
- Number of Documents written/deleted or results retrieved.
- Cache hit/miss.
- Exception class on failure.
- Correlation ID or trace ID.

Do not log by default:

- Query text.
- `Document` text.
- Embedding vectors.
- Full metadata maps.
- API keys, authorization headers, or connection strings.
- Filters containing emails, customer names, or personal data.

### 6.1. Example auditing around queries

~~~java
private List<Document> recordSearch(
        String operation,
        String tenantId,
        Supplier<List<Document>> action) {

    long started = System.nanoTime();

    try {
        List<Document> documents = action.get();
        audit.success(
            operation,
            delegate.getName(),
            tenantId,
            System.nanoTime() - started,
            documents.size()
        );
        return List.copyOf(documents);
    }
    catch (RuntimeException exception) {
        audit.failure(
            operation,
            delegate.getName(),
            tenantId,
            System.nanoTime() - started,
            exception.getClass().getSimpleName()
        );
        throw exception;
    }
}
~~~

`AuditSink` is an application-defined interface. The example logs only the error class, not the exception message, because driver or HTTP client messages sometimes embed queries, URLs, or credentials.

### 6.2. Distinguishing business audits from technical metrics

Audits answer who did what, within which scope, and with what outcome. Metrics measure trends and performance.

Do not put tenant IDs, document IDs, query text, or cache keys into metric labels because cardinality can grow unbounded. High-cardinality attributes belong in controlled traces or audits.

Spring AI already instruments `VectorStore` implementations with Micrometer for `add`, `upsert`, `delete`, and `query` operations. Decorators can add policy outcomes or cache hits/misses, while avoiding duplicate timers on the same backend call if Spring AI metrics already suffice.

Spring AI also offers an option to log vector query responses. Responses may contain sensitive document content; response logging is off by default. Enable it only with clear justification, proper log access controls, and retention/redaction policies.

## 7. Caching similarity search results

Caching can reduce vector database calls when identical queries repeat within a short window. However, vector search caching is more complex than caching a pure function because results depend on multiple factors:

- Tenant or principal.
- Query text or query embedding.
- Metadata filters.
- `topK`.
- Similarity threshold.
- Embedding model and version.
- Index/collection generation.
- Policy version.
- Data state and update timestamps.

A cache key containing only query text is unsafe. Two tenants might submit the exact same question while being allowed to see different document sets.

When generating a filter fingerprint, normalize the expression into canonical AST form or use a deterministic serializer and hash the output. Never rely on `Object.toString()` unless it guarantees canonical form. If filters contain sensitive values, use HMAC rather than storing raw expressions or unkeyed hashes in cache keys.

### 7.1. Cache key components

A sound cache key can be constructed from:

~~~text
tenant_id
query_fingerprint
query_mode
filter_fingerprint
topK
similarity_threshold
embedding_model_version
index_generation
policy_version
~~~

There is no need to store raw queries in the key. You can use SHA-256 or HMAC to compute fingerprints. If queries contain sensitive information and keys live in a distributed cache, HMAC with a separately managed secret prevents leaking content through keys.

For the query-embedding overload, fingerprints must be computed deterministically from vector contents—such as the byte representation of `float[]` paired with model version. Never use `Object.toString()` or array identity hash codes.

### 7.2. Cache keys must use the post-policy filter

Correct sequence:

1. Obtain tenant from the security context.
2. Combine the tenant filter with the caller filter.
3. Build the cache key from the scoped request and policy version.
4. Check the cache.
5. On a miss, call the backend with that exact scoped request.

Never look up the cache using the unscoped request before adding the tenant filter. Even a cache hit must pass through tenant resolution and policy enforcement.

### 7.3. Example cache abstraction

~~~java
public interface SearchResultCache {

    List<Document> getOrLoad(
        SearchCacheKey key,
        Supplier<List<Document>> loader
    );

    void evictTenant(String tenantId);
}
~~~

`SearchCacheKeyFactory` can be separated:

~~~java
public interface SearchCacheKeyFactory {

    SearchCacheKey forTextQuery(
        String tenantId,
        SearchRequest scopedRequest,
        String embeddingModelVersion,
        String indexGeneration,
        String policyVersion
    );

    SearchCacheKey forVectorQuery(
        String tenantId,
        float[] queryEmbedding,
        SearchRequest scopedRequest,
        String embeddingModelVersion,
        String indexGeneration,
        String policyVersion
    );
}
~~~

These interfaces are application components, not built-in Spring AI APIs. Implementations can use Caffeine for local caching or Redis for distributed caching.

### 7.4. Protecting cached Documents

`List.copyOf` only makes the list unmodifiable for additions or removals; it does not deep-copy each `Document`. A `Document` may carry a `ContentFormatter` and metadata used by the application. If callers are permitted to mutate `Document`s after retrieval, store and return defensive copies—for instance via `document.mutate().build()` on every element. Alternatively, establish a convention that cached results are read-only and business services must never mutate `Document`s.

For distributed caches, consider encrypting cached payloads, restricting read permissions, keeping TTLs short, and omitting full text if caching IDs or references suffices. A cache is another copy of data and must be protected under the same classification as the vector store.

### 7.5. Invalidating after mutations

After `add`, `upsert`, or `delete`, cached search results may be stale. You can:

- Evict the entire tenant cache.
- Evict by source/document tags if the cache supports tag invalidation.
- Increment `index_generation` or tenant data version so new cache keys no longer hit old entries.
- Broadcast invalidation events via a message broker so all instances clear caches.

For batch writes/deletes, the backend may have processed part of the batch before throwing an exception. Accordingly, the example wrapper invalidates inside `finally` once a mutation is sent, even if the call fails. This avoids serving stale cache entries when backend state is uncertain.

Local per-instance caches cannot automatically know when another instance writes data. Use broadcast invalidation, versioned namespaces, or suitable TTLs when running multiple replicas.

### 7.6. TTL and consistency

Short TTLs bound how long stale data can be served, but do not replace invalidation. Choose TTLs based on freshness requirements:

| Data type | Recommended strategy |
|---|---|
| Public docs that rarely change | Longer TTL, invalidate on publish |
| Frequently updated internal docs | Short TTL and source-level invalidation |
| Recently revoked access permissions | Do not wait for TTL; invalidate immediately and enforce authorization before cache |
| Results with varying thresholds/`topK` | Include parameters in separate keys |
| Queries with dynamic filters | Include filter fingerprint in key |

Do not cache data if policy strictly requires up-to-the-moment freshness without a reliable invalidation mechanism.

## 8. Composite tenant-scoped decorator example

The following example combines tenant filtering, metadata enrichment, delete ownership, caching, and auditing. Interfaces `TenantContext`, `DocumentOwnershipRepository`, `SearchResultCache`, `SearchCacheKeyFactory`, and `VectorStoreAudit` are application-defined components.

~~~java
import java.util.List;
import java.util.Optional;
import java.util.function.Supplier;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class TenantPolicyVectorStore implements VectorStore {

    private static final String TENANT_KEY = "tenant_id";

    private final VectorStore delegate;
    private final TenantContext tenantContext;
    private final DocumentOwnershipRepository ownershipRepository;
    private final SearchResultCache cache;
    private final SearchCacheKeyFactory cacheKeys;
    private final VectorStoreAudit audit;
    private final String embeddingModelVersion;
    private final String indexGeneration;
    private final String policyVersion;

    public TenantPolicyVectorStore(
            VectorStore delegate,
            TenantContext tenantContext,
            DocumentOwnershipRepository ownershipRepository,
            SearchResultCache cache,
            SearchCacheKeyFactory cacheKeys,
            VectorStoreAudit audit,
            String embeddingModelVersion,
            String indexGeneration,
            String policyVersion) {
        this.delegate = delegate;
        this.tenantContext = tenantContext;
        this.ownershipRepository = ownershipRepository;
        this.cache = cache;
        this.cacheKeys = cacheKeys;
        this.audit = audit;
        this.embeddingModelVersion = embeddingModelVersion;
        this.indexGeneration = indexGeneration;
        this.policyVersion = policyVersion;
    }

    @Override
    public String getName() {
        return "tenant-policy(" + delegate.getName() + ")";
    }

    @Override
    public void add(List<Document> documents) {
        String tenantId = tenantContext.requireTenant();
        List<Document> scoped = documents.stream()
            .map(document -> attachTenant(document, tenantId))
            .toList();

        try {
            delegate.add(scoped);
        }
        finally {
            cache.evictTenant(tenantId);
        }
    }

    @Override
    public void upsert(List<EmbeddedDocument> entries) {
        String tenantId = tenantContext.requireTenant();
        List<EmbeddedDocument> scoped = entries.stream()
            .map(entry -> new EmbeddedDocument(
                attachTenant(entry.document(), tenantId),
                entry.embedding()
            ))
            .toList();

        try {
            delegate.upsert(scoped);
        }
        finally {
            cache.evictTenant(tenantId);
        }
    }

    @Override
    public void delete(List<String> ids) {
        String tenantId = tenantContext.requireTenant();
        ownershipRepository.assertAllOwnedByTenant(tenantId, ids);

        try {
            delegate.delete(ids);
        }
        finally {
            cache.evictTenant(tenantId);
        }
    }

    @Override
    public void delete(Filter.Expression filterExpression) {
        String tenantId = tenantContext.requireTenant();
        Filter.Expression scoped = applyTenantFilter(
            filterExpression,
            tenantId
        );

        try {
            delegate.delete(scoped);
        }
        finally {
            cache.evictTenant(tenantId);
        }
    }

    @Override
    public List<Document> similaritySearch(SearchRequest request) {
        String tenantId = tenantContext.requireTenant();
        SearchRequest scoped = applyTenantFilter(request, tenantId);
        SearchCacheKey key = cacheKeys.forTextQuery(
            tenantId,
            scoped,
            embeddingModelVersion,
            indexGeneration,
            policyVersion
        );

        return recordSearch(
            "query",
            tenantId,
            () -> cache.getOrLoad(
                key,
                () -> copyDocuments(delegate.similaritySearch(scoped))
            )
        );
    }

    @Override
    public List<Document> similaritySearch(
            float[] queryEmbedding,
            SearchRequest request) {
        String tenantId = tenantContext.requireTenant();
        SearchRequest scoped = applyTenantFilter(request, tenantId);
        SearchCacheKey key = cacheKeys.forVectorQuery(
            tenantId,
            queryEmbedding,
            scoped,
            embeddingModelVersion,
            indexGeneration,
            policyVersion
        );

        return recordSearch(
            "query_embedding",
            tenantId,
            () -> cache.getOrLoad(
                key,
                () -> copyDocuments(
                    delegate.similaritySearch(queryEmbedding, scoped)
                )
            )
        );
    }

    @Override
    public void accept(List<Document> documents) {
        add(documents);
    }

    @Override
    public void write(List<Document> documents) {
        add(documents);
    }

    @Override
    public <T> Optional<T> getNativeClient() {
        // Do not expose the underlying client through a tenant-scoped wrapper.
        return Optional.empty();
    }

    private Document attachTenant(Document document, String tenantId) {
        Object existing = document.getMetadata().get(TENANT_KEY);

        if (existing != null && !tenantId.equals(existing)) {
            throw new TenantBoundaryViolationException(
                "Document belongs to another tenant"
            );
        }

        return document.mutate()
            .metadata(TENANT_KEY, tenantId)
            .build();
    }

    private SearchRequest applyTenantFilter(
            SearchRequest request,
            String tenantId) {
        return SearchRequest.from(request)
            .filterExpression(
                applyTenantFilter(request.getFilterExpression(), tenantId)
            )
            .build();
    }

    private Filter.Expression applyTenantFilter(
            Filter.Expression callerFilter,
            String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var mandatory = b.eq(TENANT_KEY, tenantId);

        if (callerFilter == null) {
            return mandatory.build();
        }

        return b.and(
            mandatory,
            new FilterExpressionBuilder.Op(callerFilter)
        ).build();
    }

    private List<Document> recordSearch(
            String operation,
            String tenantId,
            Supplier<List<Document>> action) {
        long started = System.nanoTime();

        try {
            List<Document> documents = action.get();
            audit.success(
                operation,
                delegate.getName(),
                tenantId,
                System.nanoTime() - started,
                documents.size()
            );
            return copyDocuments(documents);
        }
        catch (RuntimeException exception) {
            audit.failure(
                operation,
                delegate.getName(),
                tenantId,
                System.nanoTime() - started,
                exception.getClass().getSimpleName()
            );
            throw exception;
        }
    }

    private List<Document> copyDocuments(List<Document> documents) {
        return documents.stream()
            .map(document -> document.mutate().build())
            .toList();
    }
}
~~~

This is an architectural example illustrating how to wrap the API. The following interfaces and types are application-defined: `TenantContext`, `DocumentOwnershipRepository`, `SearchResultCache`, `SearchCacheKeyFactory`, `SearchCacheKey`, `VectorStoreAudit`, and `TenantBoundaryViolationException`. Implement them according to your project's security framework, cache provider, and audit system.

Key points in the example:

- `add` and `upsert` attach tenant metadata before writing.
- `delete` by ID verifies all IDs belong to the current tenant.
- `delete` by filter always injects the tenant filter.
- Both search paths inject the filter before generating cache keys.
- Query embeddings use a dedicated cache key rather than using query text as the fingerprint.
- The cache is invalidated in `finally` because batch mutations might partially succeed before throwing an error.
- `getNativeClient` returns `Optional.empty()` so callers cannot obtain the raw client and bypass tenant policies.
- `accept` and `write` delegate to `add` so no write path bypasses policy.

### 8.1. Why shouldn't the wrapper return the native client?

A native client enables calling backend-specific APIs that may bypass tenant filters, auditing, or cache invalidation. If a tenant-scoped wrapper returns the raw client, callers could invoke queries or deletes directly without passing through policies.

If an administrative task genuinely needs the native client, inject the separate backend bean into an administrative service with appropriate privileges. Never use a tenant-scoped wrapper to hand out native clients to untrusted code.

## 9. Creating a read-only retriever for retrieval services

Not every service needs write or delete permissions. You can expose `VectorStoreRetriever` instead of `VectorStore`:

~~~java
@Bean
VectorStoreRetriever knowledgeRetriever(
        TenantPolicyVectorStore vectorStore) {

    return new VectorStoreRetriever() {
        @Override
        public List<Document> similaritySearch(SearchRequest request) {
            return vectorStore.similaritySearch(request);
        }

        @Override
        public List<Document> similaritySearch(
                float[] queryEmbedding,
                SearchRequest request) {
            return vectorStore.similaritySearch(
                queryEmbedding,
                request
            );
        }
    };
}
~~~

`VectorStoreRetriever` exposes only retrieval operations, not `add` or `delete`. This enforces least privilege at the dependency injection level. The query-embedding overload is overridden so calls continue routing through the wrapper instead of hitting a default method that might throw `UnsupportedOperationException`.

## 10. Configuring decorators in Spring

When multiple `VectorStore` beans exist, name the backend bean and inject it explicitly using `@Qualifier`. Never inject an unqualified `VectorStore` into the wrapper factory if the wrapper itself is marked `@Primary`; doing so can cause a circular dependency or accidentally inject itself.

Example:

~~~java
@Configuration
class VectorStoreConfiguration {

    @Bean("backendVectorStore")
    VectorStore backendVectorStore(
            PgVectorStore pgVectorStore) {
        return pgVectorStore;
    }

    @Bean
    @Primary
    TenantPolicyVectorStore tenantPolicyVectorStore(
            @Qualifier("backendVectorStore") VectorStore backend,
            TenantContext tenantContext,
            DocumentOwnershipRepository ownershipRepository,
            SearchResultCache cache,
            SearchCacheKeyFactory cacheKeys,
            VectorStoreAudit audit) {

        return new TenantPolicyVectorStore(
            backend,
            tenantContext,
            ownershipRepository,
            cache,
            cacheKeys,
            audit,
            "embedding-model-v3",
            "knowledge-index-12",
            "tenant-policy-v2"
        );
    }
}
~~~

This example assumes `PgVectorStore` has already been created and configured by Spring Boot. In a real application, use a qualifier matching the existing backend bean; do not create a second duplicate backend bean if auto-configuration already provides one.

If there are multiple vector stores, create individual decorators with their own policies and distinct bean names. Prevent business services from injecting the raw backend bean directly; only administrative services should be allowed to use it.

## 11. Cache invalidation when data changes

Search caching is only accurate with a refresh strategy. Events requiring invalidation:

| Operation | Cache scope to invalidate |
|---|---|
| add Document | Tenant owning the new Document |
| upsert Document | Tenant(s) of upserted Documents |
| delete by ID | Tenant owning those IDs |
| delete by filter | Deleted tenant and source scope |
| access permission change | Affected tenant, principal, or policy scope |
| embedding model change | New cache key version or clear old cache |
| index/collection change | New index generation |
| updating metadata used in filters | Cached queries that may depend on that metadata |

In the simple example, `evictTenant` clears the tenant's entire cache after a mutation. This is safe, though potentially expensive when a tenant has heavy query traffic. Large systems can use tag-based invalidation by source/document or increment a data version to open a fresh cache namespace.

If a mutation occurs outside the decorator—for instance a DBA modifying data directly or another ingestion worker using the raw backend bean—the cache wrapper will not automatically know. Use event-driven invalidation, TTLs, versioned cache keys, or require every writer to pass through the same policy layer.

## 12. Logging and observability with Spring AI

Spring AI vector stores already emit observations for `query`, `add`, `upsert`, and `delete` operations. Micrometer records timers and traces with low-cardinality tags such as operation and database system.

Decorators should supplement these with policy-level information:

- Whether tenant policy was applied or rejected.
- Cache hit/miss.
- Reason a request was blocked.
- Number of IDs checked for ownership.
- Invalidation scope.
- Audit outcome.

There is no need to re-measure every backend metric already provided by Spring AI. Use dedicated metrics for caching and policies, for example:

| Suggested metric | Meaning |
|---|---|
| vector_policy_denied_total | Count of requests rejected by policy |
| vector_cache_hit_total | Count of cache hits |
| vector_cache_miss_total | Count of cache misses |
| vector_cache_eviction_total | Count of invalidations |
| vector_delete_ownership_check_total | Count of ownership checks |
| vector_policy_filter_applied_total | Count of queries with mandatory filters applied |

Keep metric labels low-cardinality. Never use query text, `Document` IDs, or tenant IDs as Prometheus labels. If per-tenant breakdown is needed, use a controlled audit/analytics pipeline.

## 13. Other useful decorator patterns

### 13.1. Read-only decorator

If a component only needs search, `VectorStoreRetriever` is sufficient. If a downstream API forces accepting a `VectorStore`, create an adapter backed by `VectorStoreRetriever` and block mutations at the application boundary.

### 13.2. Metadata enrichment decorator

Common metadata can be attached before writing:

- `source_system`.
- `ingestion_version`.
- `classification`.
- `created_by`.
- `retention_group`.

Never overwrite existing conflicting metadata without an explicit policy. For `tenant_id`, any `Document` belonging to another tenant must be rejected.

### 13.3. Rate limit decorator

Limit search frequency or written `Document` volume per tenant. Rate limiting can sit before the cache or only guard backend calls depending on the goal:

- When limiting total user requests, apply before the cache so cache hits still count toward quota.
- When protecting database load, apply after the cache so only cache misses consume backend quota.

These two goals differ; do not place a single limiter without knowing which resource it protects.

### 13.4. Timeout and retry decorator

Retries are only safe when operation semantics are understood:

- Searches can generally be retried on transient network errors.
- `add` may create duplicates if the backend does not guarantee idempotent IDs.
- `upsert` replace-by-ID is safer to retry with stable IDs, though batches may have partially succeeded.
- `delete` by ID can be re-sent, though final state should be verified.

Never retry every exception. Classify transient, validation, authorization, and unsupported-operation errors. Client-side timeouts do not prove the backend failed to execute the operation.

## 14. Testing decorators

Decorators must be tested as security and correctness components, not merely to verify they invoke the delegate.

| Scenario | Expected result |
|---|---|
| Tenant A searches without filter | Wrapper adds tenant A |
| Tenant A searches with status filter | Resulting filter is tenant A AND status |
| Caller attempts to pass tenant B | Cannot override tenant filter |
| Tenant A adds Document without tenant_id | Wrapper attaches tenant A |
| Tenant A adds Document with tenant B | Request is rejected |
| Tenant A deletes ID owned by tenant B | Ownership check rejects |
| Tenant A deletes by filter | Filter gets tenant A conjoined |
| Calling similaritySearch(String) | Default method flows through SearchRequest policy |
| Calling similaritySearch(float[], request) | Wrapper delegates exact overload |
| Calling upsert | Backend opt-in is called rather than wrapper's unsupported default |
| Calling write or accept | Metadata policy is still applied |
| Initial search | Cache miss and calls backend |
| Repeated search with identical key | Cache hit, skips backend |
| Same query, different tenant | Different cache key |
| Same tenant, different filter | Different cache key |
| Successful add/upsert/delete | Tenant cache is invalidated |
| Mutation throws error after possible partial write | Cache is still invalidated |
| Native client requested | Tenant-scoped wrapper does not expose raw client |
| Audit failure | Logs operation and error type without sensitive content |

Use a fake `VectorStore` or Mockito to verify filters and delegated methods. Against each real backend, run integration tests verifying metadata filters translate properly with accurate semantics.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Wrapping only similaritySearch(SearchRequest) | Query-vector overload or upsert gets bypassed | Forward every VectorStore method |
| Skipping tenant filter on cache hit | Can serve another tenant's results | Enforce policy before cache and put tenant in key |
| Filtering results only after backend returns | Cross-tenant data entered the process | Push filters into backend requests |
| Building filters via string concatenation | Injection or escaping bugs | Use FilterExpressionBuilder |
| Skipping tenant metadata check on add | Documents get written with wrong tenant | Enrich or reject before writing |
| Deleting by ID without ownership check | Deletes another tenant's data | Use ownership repository or separate stores |
| Returning native client from tenant-scoped wrapper | Callers bypass policies | Never expose raw client through wrapper |
| Cache key missing filter/topK/threshold | Returns results from a different request | Include every result-affecting parameter |
| Cache key contains raw query | Sensitive queries leak via cache keys | Use fingerprint/HMAC |
| Not invalidating after upsert/delete | Stale results continue being returned | Invalidate or increment data version |
| Invalidating only on a single instance | Other replicas retain stale caches | Use distributed invalidation or versioned keys |
| Logging full Documents or queries | Data leakage | Log redacted operational metadata |
| Putting tenant/query labels on metrics | Cardinality explosion | Keep tags low-cardinality |
| Injecting wrapper into itself as delegate | Infinite recursive calls | Use explicit bean names and @Qualifier |
| Retrying add without checking duplicate semantics | Creates duplicates or errors | Use stable IDs and understand backend semantics |

## Key takeaways

- A decorator implements the same `VectorStore` interface and forwards calls to the backend.
- Wrappers must cover `add`, `upsert`, `delete`, request-based search, query-embedding search, `write`/`accept`, and key default methods.
- `upsert` and query-embedding search are opt-in capabilities; wrappers must delegate them explicitly.
- Tenant filters come from the security context, are combined via `FilterExpressionBuilder`, and apply before caching.
- Tenant metadata must be attached on `add`/`upsert`; delete-by-ID requires ownership checks.
- Do not expose the raw native client through a tenant-scoped wrapper if callers could bypass policies.
- Cache keys need tenant, query fingerprint, filter, `topK`, threshold, model/index version, and policy version.
- Invalidate caches after mutations, even when the backend may have partially written before failing.
- Logging should capture only necessary operational details; avoid queries, `Document`s, vectors, and secrets.
- Spring AI already provides Micrometer observations for `VectorStore`; decorators should add policy/cache metrics rather than duplicating timers.
- Expose `VectorStoreRetriever` to read-only services to enforce least privilege.
- Test all overloads, tenant isolation, delete ownership, cache invalidation, and native-client bypasses.

## References

- [Spring AI 2.1 – VectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): VectorStore interface, add/delete/upsert operations, and native client.
- [Spring AI 2.1 – VectorStoreRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStoreRetriever.html): read-only retrieval API and query-embedding overload.
- [Spring AI 2.1 – SearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html): query, topK, similarity threshold, and filter expression.
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, metadata filters, deletions, and shared index partitioning.
- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): Micrometer observations, metrics, and warnings on logging query responses.
- [Spring AI – FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL for creating and combining filter expressions.
- [Spring AI – Document](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/document/Document.html): Document metadata, mutate, and builder.
- [Spring Framework – Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html): abstraction for caching, keys, and eviction.
- [Caffeine Cache](https://github.com/ben-manes/caffeine/wiki): local cache with eviction and expiration.
