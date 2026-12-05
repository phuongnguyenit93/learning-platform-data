# Caching Eligibility and Data Leakage Risks

## Lesson Objectives

After this lesson, you can:

- Identify which data layers in a Spring AI application can benefit from caching.
- Distinguish caching embeddings, retrieval results, and model-generated content.
- Design cache keys reflecting model, prompt, options, tenant, conversation, and access permissions.
- Recognize data leakage risks when caches are shared across users or tenants.
- Define TTL, invalidation, retention, and cache size limits.
- Avoid caching results with side effects, sensitive data, or incomplete streaming outputs.
- Handle cache stampedes, cache poisoning, and stale results.
- Integrate Spring Cache and test data isolation in multi-user environments.

## Why Should Spring AI Applications Consider Caching?

An AI request can execute several time-consuming or costly steps: generating embeddings, querying a vector store, calling a chat model, converting structured output, and post-processing results. If the same input data is reused repeatedly, caching can lower latency, reduce provider calls, and cut costs.

However, AI outputs often depend on context and access permissions. Two users submitting the same question may have different conversation histories, documents, tenants, or permissions. If the cache uses only the question as its key, the application could serve User B an answer generated from User A's private data.

Caching is therefore both a performance optimization and a data boundary that must be designed with the same rigor as a database, vector store, or object storage. Never enable caching simply because an endpoint is called often. First identify reusable data, validity duration, and the audience authorized to receive the result.

## Cacheable Layers in an AI Pipeline

A Spring AI application can cache at several layers. Each layer has distinct characteristics and risks:

| Layer | Cacheable Data | Benefit | Key Conditions |
|---|---|---|---|
| Embedding | Vector representation of a text segment. | Avoids repeated embedding model calls. | Same model/version, dimensions, and preprocessing. |
| Retrieval | List of matched document IDs or chunks. | Reduces vector store queries. | Query, index version, tenant, and ACL must match. |
| Model response | Complete content from a chat model. | Reduces generation latency and cost. | Prompt, history, model, options, and data permissions must be equivalent. |
| Deterministic transformation | Pure parsing, normalization, or computation. | Avoids repeated CPU work. | Function is truly deterministic and depends on no state outside the key. |
| Metadata/config | Model profile, prompt template version, or schema. | Reduces repeated configuration lookups. | Invalidation exists when configuration changes. |

Not every cache needs to store answer text. For example, a retrieval cache can store only document IDs and then load content through an authorization-enforcing repository. This ensures current permissions are checked before placing documents into the prompt.

## How Does Caching Differ from ChatMemory?

`ChatMemory` retains message history so the model can continue a conversation. Caching stores computed results for reuse when inputs and data scopes match.

These two concepts do not replace each other:

- Memory is part of the conversational context; each new turn changes the history.
- A cache is a time-bounded copy of a result; it requires keys and invalidation to determine when it remains valid.
- Clearing a cache does not necessarily delete conversation history.
- Deleting a conversation must handle both memory and any cache entries derived from that conversation.

Do not cache answers solely by `conversationId`. A single conversation changes its contents after each turn. If you want to reuse results within a conversation, the key must reflect the version or hash of the history used to generate the answer.

## Conditions for Cacheability

Before caching an AI result, answer these questions:

1. Does the same key always represent the exact same set of input data?
2. Does the result depend on user, tenant, conversation, or access permissions?
3. Does the result change when the model, prompt, schema, or options change?
4. Can source data be updated or permissions revoked during the cache lifetime?
5. Is the content too sensitive to be stored in a cache?
6. If a stale result is returned, is that acceptable to the business?
7. Is there an invalidation mechanism when data or permissions change?

A result should be cached only when the application can determine its validity throughout the TTL or has a reliable invalidation mechanism. If uncertain, skip caching or use a very short TTL paired with permission checks on every read.

## Cache Keys Must Reflect All Meaningful Inputs

The cache key is the most critical piece of cache correctness. Missing any factor that influences the output can cause the cache to return wrong content with no technical error raised.

For chat responses, influencing components can include:

- Provider and model ID/revision.
- System prompt and prompt template version.
- Normalized user prompt content.
- Conversation history or conversation version.
- Model options such as temperature, top-p, max output tokens, and response format.
- Tool definitions and tool logic version if the model can invoke tools.
- Locale, timezone, or output formatting.
- Tenant, user/role scope, and ACL version when content depends on permissions.
- Retrieved document set or index version when using RAG.

For example, two requests asking the same question "Summarize the contract" but authorized for different documents cannot share a response cache. Similarly, updating a prompt version or JSON schema can render old cached results incompatible with the current contract.

### Generating Keys on the Server

Never accept arbitrary cache keys from the client. The server should construct keys from authenticated data and normalized parameters:

```java
public record AnswerCacheContext(
    String tenantId,
    String userScope,
    String conversationVersion,
    String modelProfile,
    String promptVersion,
    String indexVersion,
    String aclVersion
) {}
```

```java
public String createAnswerKey(
    AnswerCacheContext context,
    String normalizedQuestion,
    String optionsFingerprint
) {
    String material = String.join("|",
        context.tenantId(),
        context.userScope(),
        context.conversationVersion(),
        context.modelProfile(),
        context.promptVersion(),
        context.indexVersion(),
        context.aclVersion(),
        optionsFingerprint,
        normalizedQuestion
    );
    return sha256(material);
}
```

`userScope` can be a user ID, role group, or a well-defined permission scope. Choose the narrowest scope required. `sha256(...)` is an application-defined utility; hashing keeps keys compact and avoids exposing raw sensitive prompts in key names or cache dashboards.

Never place secrets or API keys inside a cache key. If key material contains personal data or prompts, treat the key itself as sensitive even when hashed; hashing does not erase original data from logs elsewhere.

## Caching Embeddings

Embeddings are a common caching candidate because the same text segment indexed or embedded repeatedly produces the same vector when using the same model and configuration.

An embedding key should include:

- Provider and embedding model/version.
- Vector dimensions or configuration.
- Text after preprocessing/normalization.
- Chunking or normalization pipeline version if it affects content.
- Input locale or metadata if the embedding implementation uses them.

For example, the same sentence "Spring AI supports ChatClient" processed by one pipeline that prepends headings and another that does not can yield different vectors. Therefore, the key must represent the exact content being embedded rather than just the display text.

Embeddings can also reveal topics or semantics of source data. Do not assume vectors are harmless data. Apply the same tenant scoping, encryption, access control, and retention appropriate for the source documents.

## Caching Retrieval Results

Vector store queries can be cached to avoid repeated searches. However, retrieval results depend on:

- Query text and embedding model.
- Top-k, similarity threshold, and distance metric.
- Metadata filters.
- Tenant/owner/ACL.
- Index version and document update state.
- Reranker or hybrid search configuration, if present.

If the cache stores only document IDs, reload documents on a cache hit via a permission-checking repository. This detects deleted documents or revoked user permissions.

Do not cache full `Document` lists and serve them directly hours later if ACLs can change. If content must be cached, the key must reflect the ACL version and the system must still reauthorize before use.

## Caching ChatClient Responses

Caching model responses can noticeably reduce costs, but only when the business accepts reusing prior outputs.

Suitable use cases:

- Public FAQs with approved answers.
- Terminology explanations or user-independent content.
- Summaries of immutable documents at a specific version.
- Classification results with fixed inputs and model profiles, if cache semantics are acceptable.

Generally unsuitable use cases:

- Assistants with continuously changing conversation histories.
- Advice depending on personal data or access permissions.
- Prices, inventory, order status, or frequently changing data.
- Content depending on the current time, timezone, or external live data.
- Models with tool calls that produce side effects.
- Content where the product expects a fresh generation every time.

Low temperature does not guarantee fully deterministic results. Provider, model revision, backend, seed, and system state can still affect output. Response caching is a product decision about reusing outputs, not a way to turn a model into a pure function.

## Example Caching Service with Spring Cache

Spring provides caching abstractions via `CacheManager` and `Cache`. You can wrap caching around service methods to control keys and conditions precisely:

```java
@Service
public class CachedAnswerService {

    private final CacheManager cacheManager;
    private final AnswerCacheKeyFactory keyFactory;
    private final ChatClient chatClient;
    private final ConversationRepository conversations;

    public CachedAnswerService(
        CacheManager cacheManager,
        AnswerCacheKeyFactory keyFactory,
        ChatClient chatClient,
        ConversationRepository conversations
    ) {
        this.cacheManager = cacheManager;
        this.keyFactory = keyFactory;
        this.chatClient = chatClient;
        this.conversations = conversations;
    }

    public String answer(
        RequestIdentity identity,
        UUID conversationId,
        String question
    ) {
        Conversation conversation = conversations
            .findOwned(identity.tenantId(), identity.userId(), conversationId)
            .orElseThrow(ConversationNotFoundException::new);

        AnswerCacheContext context = buildContext(identity, conversation);
        String key = keyFactory.create(context, question);

        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("aiAnswers")
        );

        return cache.get(key, () -> generate(question));
    }

    private String generate(String question) {
        return chatClient.prompt()
            .system("Answer concisely and clearly state when information is missing.")
            .user(question)
            .call()
            .content();
    }
}
```

`RequestIdentity`, `AnswerCacheKeyFactory`, `AnswerCacheContext`, `buildContext(...)`, and the repository are application-defined types/methods. The example verifies owner/tenant before accessing the conversation; in a real application, `generate(...)` must use the authorized context, memory, and RAG. If the response depends on history, the key must include the conversation version or a hash of the history used.

`Cache.get(key, Callable)` computes the value on a cache miss. Whether only one computation runs concurrently per key depends on the cache implementation's semantics; verify your provider. If multiple application instances share a distributed cache, consider cluster-level stampedes rather than just within a single JVM.

## Using `@Cacheable` When Appropriate

For simpler services, you can use annotations:

```java
@Cacheable(
    cacheNames = "publicFaqAnswers",
    key = "#cacheKey",
    unless = "#result == null"
)
public String answerPublicFaq(String cacheKey, String question) {
    return chatClient.prompt()
        .user(question)
        .call()
        .content();
}
```

Pass only a server-generated `cacheKey` produced after normalization and scope determination. Never let clients submit keys directly to call this method. For methods with complex access rules or context, explicit cache access in the service usually makes authorization and key construction clearer.

Spring Cache works via proxies in many setups. Self-invocation within the same bean can bypass the proxy and fail to trigger the annotation as expected. Verify how the method is invoked, the cache manager, and the provider. Never use annotations as an excuse to skip authorization; permission checks must run on cache hits as well.

## Configuring Bounded Caches

Caches need size and lifetime bounds. Example with Caffeine:

```java
@Configuration
@EnableCaching
public class AiCacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "aiAnswers",
            "ragResults",
            "embeddings"
        );

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats());

        return manager;
    }
}
```

This is an illustrative configuration; appropriate Caffeine and Spring Cache dependencies are required. The configuration above applies the same policy to all declared caches in the manager. Production may need separate cache managers or per-cache settings because embeddings, retrieval results, and answers have different validity horizons.

`maximumSize` bounds entry count rather than exact total bytes. For large outputs, consider `maximumWeight` and a `weigher`, or use a distributed cache with memory quotas. Never let long AI answers consume heap memory unchecked.

## TTL and Invalidation

TTL defines the maximum duration an entry is considered valid. Short TTLs lower stale-data risk but increase cache misses. Long TTLs increase hit rates but widen the window where outdated content can be served.

Base TTL on how fast the data changes:

| Data | Reference Policy |
|---|---|
| Rarely changing public FAQs | Longer TTL, with invalidation when content is re-approved. |
| Retrieval results from a frequently updated index | Short TTL or keys containing the index version. |
| Order status/inventory | Usually read the authoritative source or use a very short TTL. |
| Personal conversation content | Cache only with a conversation version and explicit permission scope. |
| Embeddings of immutable documents | Can be kept long if model/pipeline version is unchanged and retention allows. |
| Output containing personal data | Do not cache if policy prohibits; if allowed, enforce scoping, encryption, and tight TTL. |

TTL does not replace invalidation. When a document is modified, deleted, or access permissions change, cache entries may need immediate removal instead of waiting for expiration.

### Events Requiring Invalidation

- Source documents are updated or deleted.
- Tenant or owner changes access permissions.
- ACL or classification changes.
- Conversation receives a new message or is deleted.
- Prompt template, system instruction, or output schema changes.
- Model/provider profile or options change.
- Vector index is re-embedded or changes version.
- Results are requested for deletion by users under retention policies.

In distributed systems, emit invalidation events via an outbox/broker so instances evict affected cache entries. Events should carry necessary IDs/versions without sensitive prompts or content when unnecessary.

## Data Leakage Risks Between Users and Tenants

A classic bug is using a cache key such as:

```java
String key = sha256(question);
```

If questions match while permissions differ, results can leak across users. For example, User A asks about their contract; User B sends the exact same question without permission to view that contract. A cache hit can return User A's content.

Required layers of defense:

1. Derive user/tenant scope from the authenticated security context.
2. Verify permissions on the conversation, document, or job before accessing the cache.
3. Include scope and permission version in the key whenever results depend on private data.
4. Reauthorize documents/results on cache hit if permissions can change within the TTL.
5. Invalidate when ACLs change or sources are deleted.
6. Never use a shared cache for private data without partitioning and access controls.

Do not rely on hard-to-guess UUIDs as a substitute for authorization. A cache hit must never bypass owner/tenant checks.

## Cache Poisoning Risks

Cache poisoning happens when incorrect or untrusted data is stored and then reused as a valid result. In AI applications, causes can include:

- A user submits a malicious prompt that populates a shared entry.
- Retrieved data contains prompt injection or false statements.
- The cache key fails to distinguish model/prompt versions, causing old outputs to be served under new logic.
- An unauthenticated request writes into another tenant's cache namespace.
- Unverified tool output or external data is cached as a canonical result.

Mitigations:

- Cache only after outputs pass required validation.
- Partition caches by trust boundary and tenant.
- Never let clients control cache keys or namespaces.
- Version prompts, schemas, model profiles, and indexes.
- Do not treat model-generated content as authoritative data without verification.
- Never cache side-effecting tool results as if they were pure outputs.

When caching human-approved answers, store the approval status and source version; invalidate whenever content is revoked or edited.

## Cache Stampedes and Concurrent Load

A cache stampede occurs when an entry expires or is evicted and many requests simultaneously miss the cache and call the model/provider. This causes sudden spikes in latency, cost, and load.

Mitigations:

- Single-flight or synchronized loading per key.
- Add jitter to TTLs so many entries do not expire simultaneously.
- Use stale-while-revalidate for public data when the business tolerates brief staleness.
- Enforce rate limits and concurrency limits toward the provider.
- Use background refresh for popular FAQs or content.
- Cap the number of requests waiting on the same key and set loader timeouts.

Do not apply stale-while-revalidate to data where access may be revoked, financial states, or sensitive content without checking the live source. Stale data can violate permissions or cause wrong decisions.

## Caching Negative Results

"Not found" results can be cached to avoid repeated queries, but negative caching can also delay newly added data from appearing.

For example, a query finds no documents at `T1`; a document is indexed at `T2`, yet a "no results" cache entry persists until `T3`. Therefore:

- Use short TTLs for negative results.
- Invalidate when ingestion adds or updates documents.
- Partition by tenant and index version.
- Never cache provider errors, timeouts, or rate limits as empty results.

Distinguish "no matching documents found" from "unable to query the vector store". Those two states carry different business meanings.

## Never Cache Side Effects and Tool Execution

Tools can place orders, send emails, process payments, or update records. Never use a response cache to decide whether to re-execute a side effect.

A cache may replay a stale tool call or result that does not reflect current system state. For example, caching an "order created" result does not prove the current transaction is complete or still valid.

For side effects, use operation IDs, idempotency keys, transaction records, and business-state checks. Caching can assist with reading an already-verified state under a suitable TTL, but never replaces the authoritative data source.

## Streaming and Caching

Do not cache `Flux<String>` or individual chunks by default. A stream is complete only when the publisher finishes normally. On error or cancellation, a buffer may hold only part of an answer.

If the product wants to cache streaming results, define the rules explicitly:

- Cache content only after the stream completes normally.
- Never cache partial content from errors or cancellations.
- Cache keys must include full context and permissions just like complete responses.
- Bound the size of accumulated content.
- Decide whether cache hits return a full response or replay with simulated pacing.
- Never use replay mechanisms that leak data to another subscriber.

A simple choice is not caching personal streaming chats at all. If history or final results must be saved, persist them under the conversation/job with explicit access permissions; that is persistence, not necessarily caching.

## Caching Sensitive Data

Prompts, transcripts, internal documents, and answers may contain personal or confidential information. Before caching, determine:

- Is data allowed to reside in provider caches or distributed caches?
- Where is the cache located, who has access, and is it encrypted?
- Is data written to disk or backups?
- Do TTLs and deletion mechanisms satisfy retention policies?
- Should redacted data be cached, or only reference IDs?
- Under what terms does a cache vendor retain or collect telemetry on data?

Do not log cached values. Do not place verbatim prompts or transcripts inside cache keys. For data prohibited from caching, skip caching completely no matter how attractive the performance gain.

## Observing Caches in Production

Useful metrics:

- Hit rate and miss rate by cache name.
- Latency of cache lookups and loaders.
- Estimated model calls avoided.
- Eviction count and entry count.
- Memory footprint or bytes used if exposed by the provider.
- Stampede count or concurrent loads on the same key.
- Invalidation rate and age of entries when served.
- Cache hits rejected due to authorization or version mismatch.

Never put raw prompts, transcripts, document text, emails, or raw user IDs into metric labels. Use cache name, provider, model profile, and pseudonymized tenant ID only when tenant-level analysis is truly needed.

If hit rates are high while answer quality drops or users receive stale data, revisit keys, TTLs, and invalidation. Optimizing hit rate is not a standalone goal; caches must preserve semantics and access control.

## Testing Caches and Data Isolation

Scenarios to test:

1. Identical valid requests within the same scope produce a cache hit.
2. Two tenants with the same question never share private results.
3. Two users in the same tenant with different ACLs never receive unauthorized data.
4. A conversation receiving a new message changes the cache key or triggers invalidation.
5. Prompt/model/options/schema version changes prevent stale cache reuse.
6. Index or ACL version changes refresh the retrieval cache.
7. Deleted documents or revoked permissions are no longer returned from cache.
8. Concurrent cache misses do not trigger more model calls than policy permits.
9. Loader failures do not store errors or partial responses as successes.
10. Cancelled streams do not cache incomplete content.
11. Side-effecting tools are not executed based on cache hits.
12. TTL/eviction and retention behave as configured.
13. Unavailable cache backends follow policy: bypass or fail closed depending on data sensitivity.

For public-data caches, unit tests can verify hit/miss behavior. For multi-tenant data, write integration tests with distinct principals verifying both caching and authorization.

## Handling Unavailable Cache Backends

Not every cache failure should fail the request. When caching is purely an optimization, you can bypass the cache and call the primary source if capacity budget allows. However, enforce concurrency and rate limits so a cache outage does not overload the provider.

For sensitive data, if the cache backend cannot guarantee isolation or policy-mandated encryption, you may need to fail closed rather than falling back to an unsafe cache. The decision depends on data classification and the cache's role.

A cache is not an authoritative data source. If the cache fails, fall back to the database, vector store, or provider under a controlled load policy. Never automatically fall back to a broader cache namespace.

## Common Errors

| Symptom | Possible Cause | Fix |
|---|---|---|
| User receives another user's answer | Key relies only on question or prompt. | Add tenant/user/ACL/conversation scope and verify permissions on hit. |
| Stale results after document edits | Missing invalidation or index version. | Emit invalidation events and version the index. |
| Output violates current schema | Key omits prompt/schema version. | Include prompt and schema version in the key. |
| Cost spikes when cache expires | Cache stampede. | Single-flight, jitter, background refresh, and concurrency limits. |
| Cache stores provider errors | Loader caches exceptions or error strings as results. | Cache only validated successes; never cache timeouts/rate limits. |
| Sensitive data persists too long | Inappropriate TTL/retention or cache lacks delete support. | Review cache backend, TTL, invalidation, and deletion policies. |
| RAG returns documents with revoked access | Retrieval cache holds old documents without reauthorization. | Recheck ACLs on cache hit and invalidate when permissions change. |
| Tool executes duplicate actions | Cache used instead of idempotency. | Use operation records and idempotency keys. |

## Pre-Caching Checklist

- [ ] Identify the data layer to cache and why it is reusable.
- [ ] Determine whether results depend on user, tenant, conversation, or ACL.
- [ ] Generate cache keys on the server including every factor affecting output.
- [ ] Include appropriate model, prompt, options, schema, and index versions in the key.
- [ ] Verify permissions before reading the cache and reauthorize data when needed.
- [ ] Define TTL, invalidation, retention, and deletion policies.
- [ ] Configure entry/weight limits and cache capacity bounds.
- [ ] Establish policies for cache stampedes and unavailable cache backends.
- [ ] Never cache side effects, tool executions, or incomplete streams.
- [ ] Never log sensitive prompts, transcripts, or cached values.
- [ ] Test cross-user/tenant isolation, ACL revocation, and stale data handling.

## Key Takeaways

- Caching can reduce embedding, retrieval, and model generation costs, but should be used only while results remain valid within defined permission scopes.
- Cache keys must reflect model, prompt, options, schema, conversation, tenant, ACL, and index version whenever they affect results.
- `ChatMemory` is conversation history; a cache is a time-bounded copy. Never use a single conversation ID as the sole cache key.
- Cache hits must never bypass authorization. Reauthorize documents/results whenever permissions can change.
- TTL does not replace invalidation when documents, prompts, models, or permissions change.
- Never cache errors, incomplete streaming outputs, or side-effecting tools as pure results.
- Bound caches, prevent stampedes, protect sensitive data, and test cross-user/tenant access isolation.
