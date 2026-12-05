# Isolating Caches, History, and Chat Memory by Access Scope

## Why Must Data Be Isolated by Access Scope?

A Retrieval-Augmented Generation (RAG) application may store retrieval results, generated answers, and conversation history to reduce latency, lower cost, or preserve context across multiple turns. This data frequently contains internal document content, customer information, business data, or statements derived from sources that a user is only permitted to view within a specific scope.

If a cache is shared across all users, one request can receive results produced from an earlier request by another tenant. If two conversations share a memory key, a new question can receive another person's history. If access permissions change while the cache still retains stale entries, the system can continue serving content whose permissions have been revoked.

Three categories of data must be isolated:

- **Cache:** temporary copies of queries, retrieval results, embeddings, reranks, or answers.
- **Conversation history:** user and assistant turns persisted to continue a conversation.
- **Chat memory:** the portion of history fed back into context for the next model call; in Spring AI this is typically managed via `ChatMemory` and its corresponding repository.

These three categories differ in lifecycle and purpose, yet all must obey the same access boundaries as the underlying source data. In the **SPRING_AI_RAG** module, proper isolation prevents cross-tenant, cross-user, and cross-group leaks while ensuring cached or historical answers remain aligned with current permissions.

## Access Scope Is Part of Data Identity

Access rights should not be identified solely by a tenant ID. In real systems, what a person is permitted to see may depend on:

- Tenant or organization.
- User or service principal.
- Groups, roles, and granted permissions.
- Per-document or per-record permissions.
- Data classification, project, environment, or data region.
- Access policies and current policy version.

Each request should carry an **access scope** constructed from authenticated identity and server-side policy. Example:

~~~java
import java.util.Set;

public record AccessScope(
        String tenantId,
        String subjectId,
        Set<String> groups,
        Set<String> roles,
        String policyVersion,
        String scopeFingerprint) {
}
~~~

This is an application-defined data type. Never take tenant, subject, roles, or scope fingerprint from the question body or client-supplied metadata. The server reads the principal from the security context, looks up current permissions, and constructs a normalized scope.

The scope fingerprint is a stable identifier of the effective permission set at request creation time. It can be derived from tenant, subject or permission groups, allowed document scopes, and policy version. Avoid placing raw permission lists or sensitive identifiers into cache keys in readable form.

If access rights depend on individual documents, a coarse scope may not suffice. In that case, verify each `Document`'s ACL when returning results, or use a fingerprint that accurately reflects the relevant permission set. Never assume everyone in the same tenant holds identical permissions.

## Distinguishing Cache Layers in RAG

A RAG pipeline may use multiple caches. Each needs its own key, TTL, and invalidation conditions.

| Cache Type | Stored Data | Risk Without Scope |
|---|---|---|
| Embedding cache | Vector of a passage or query | May reveal that sensitive content was processed; shared keys risk mixing data namespaces |
| Retrieval cache | List of `Document` or chunk IDs | May return another tenant's documents or documents with revoked permissions |
| Rerank cache | Ranking or scores for query and candidates | May reuse results across different candidate sets or permissions |
| Answer/response cache | Generated answer | May return an answer containing another user's data |
| Prompt/context cache | Assembled prompt or context | May reuse out-of-scope document content |
| Query rewrite cache | Rewritten query | May bleed conversation history or private entities |

Not every cache needs the identical key. An embedding of public text may be shared if data policy allows and the content is tenant-independent. Retrieval and answer caches typically need tighter scoping because results depend on permissions and viewable data.

Also distinguish application caches from internal provider caches. If a provider stores or reuses prompts/tokens on its own infrastructure, review the provider's data policies and configuration. Partitioning Redis in the application does not control external data lifecycles.

## Designing Cache Keys with Sufficient Context

A cache key must represent every factor that can alter the result. For a retrieval cache, factors typically include:

- Tenant and scope fingerprint.
- Normalized query, plus language if it affects results.
- Canonicalized metadata filters.
- Index/corpus version and embedding model version.
- Search mode, `topK`, similarity threshold, and retrieval configuration.
- Policy or ACL version if permission changes can alter the result set.

Example logical structure:

~~~text
retrieval:
  tenant-scope=<scope-fingerprint>
  index=<index-version>
  embedding=<embedding-model-version>
  filter=<canonical-filter-hash>
  query=<normalized-query-hash>
  topK=<limit>
  config=<retrieval-config-version>
~~~

For an answer cache, include additional factors that alter generated content:

- Model ID and provider/model version if available.
- Prompt template and system instruction version.
- Generation options such as output limit, temperature, or response format.
- List of evidence IDs along with actual document versions placed into context.
- Digest of formatted context.
- Language, locale, and output format.
- Conversation scope or history digest if the answer depends on conversation.

Never use the question alone as an answer cache key. Two people can ask the same question while being permitted to view different documents. Nor should you use `conversationId` alone while ignoring tenant and conversation ownership.

To avoid exposing sensitive queries or IDs in key names, use a keyed HMAC or hash over the canonicalized key string. Hashing only obscures the key name; it does not replace encrypting cache values, securing cache server access, or checking permissions on read.

## Never Trust a Cache Hit as Proof of Ongoing Access

A cache hit only shows that data was previously stored under that key. It does not prove the current user still has permission to view that data.

Permissions can change between cache write and cache read: a user is removed from a group, a document moves to a higher classification, a tenant ends sharing, or a policy is updated. Therefore, cache hits must be evaluated against current permissions.

A safe flow:

1. Authenticate the request and build `AccessScope` from a trusted source.
2. Construct the cache key from the current scope and configuration.
3. Read the cache.
4. On a hit, re-verify permissions on each `Document` or confirm the scope/policy version remains valid.
5. Exclude or reject results that are no longer permitted.
6. On a miss or invalid data, re-retrieve using current filters.
7. Store results only after authorization and provenance checks succeed.

For example, a retrieval cache should store IDs with enough metadata to re-check or store DTOs carrying ACL version info. Storing only concatenated text without provenance and identifiers makes permission checks difficult when policies change.

Short TTLs limit how long stale data persists, but TTL is not an authorization control. A document whose permissions were revoked can still leak within the TTL window if access is not re-verified.

## Service Example Using a Scoped Retrieval Cache

The following example illustrates the processing structure; cache, policy, and retriever interfaces are application components:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;

public class ScopedRetrievalService {

    private final RetrievalCache cache;
    private final AccessPolicy accessPolicy;
    private final ScopedRetriever retriever;
    private final RetrievalKeyFactory keyFactory;

    public ScopedRetrievalService(
            RetrievalCache cache,
            AccessPolicy accessPolicy,
            ScopedRetriever retriever,
            RetrievalKeyFactory keyFactory) {
        this.cache = cache;
        this.accessPolicy = accessPolicy;
        this.retriever = retriever;
        this.keyFactory = keyFactory;
    }

    public List<Document> retrieve(
            String query,
            AccessScope scope) {

        String key = keyFactory.create(query, scope);

        List<Document> cached = cache.get(key);

        if (cached != null) {
            List<Document> visible = cached.stream()
                    .filter(document ->
                            accessPolicy.canRead(scope, document))
                    .toList();

            if (visible.size() == cached.size()) {
                return visible;
            }

            cache.evict(key);
        }

        List<Document> fresh =
                retriever.retrieve(query, scope);

        accessPolicy.assertAllReadable(scope, fresh);
        cache.put(key, List.copyOf(fresh));

        return fresh;
    }
}
~~~

`RetrievalCache`, `AccessPolicy`, `ScopedRetriever`, and `RetrievalKeyFactory` are application-defined abstractions. The key point is that `scope` is passed explicitly to the retriever and `accessPolicy` is re-checked on cache reads. In practice, if part of a cached result is no longer authorized, it is usually better to evict the entire entry and re-retrieve rather than silently serving the remainder, since ranking and coverage may have changed.

Never let clients choose cache keys or pass arbitrary scopes. Cache keys must be generated on the server from normalized queries, effective permissions, and configuration versions.

## Isolating History and ChatMemory

Conversation history can hold questions, answers, user-supplied data, document excerpts, and tool results. If multiple users share a conversation key, content can bleed across conversations.

Spring AI provides the `ChatMemory` abstraction to add, retrieve, and clear messages by conversation ID; `ChatMemoryRepository` is the storage layer implementable across different backends. Advisors such as `MessageChatMemoryAdvisor` or `PromptChatMemoryAdvisor` use the conversation ID to fetch history for a request. These abstractions do not automatically replace the application's conversation ownership authorization policy.

Rules to enforce:

- A client-supplied conversation ID is merely a reference, not proof of ownership.
- Every read, append, or clear of history must verify the caller is authorized to act on that conversation.
- Conversations must be bound to a tenant and owner or approved sharing group.
- Internal conversation keys must be built from verified attributes, never concatenated directly from client strings.
- Never share the same memory namespace across different users, tenants, or environments.
- When permissions change, old history containing sensitive data must be filtered, invalidated, or deleted per policy.

If the application supports group-shared conversations, read/write rights must rely on live membership and policy. Never assume every tenant member can view every conversation in the tenant.

## Creating an Internal Conversation Key

A simple approach maps the public conversation ID to an internal key bound to tenant and owner. Example:

~~~java
public record ConversationOwner(
        String tenantId,
        String subjectId,
        String conversationId) {
}

public interface ConversationAccessService {

    ConversationOwner requireReadable(
            String publicConversationId,
            AccessScope scope);

    ConversationOwner requireWritable(
            String publicConversationId,
            AccessScope scope);
}
~~~

The service checks that the conversation exists, belongs to the right tenant, and the caller holds read or write permission. It then constructs an internal key using a server-side function:

~~~java
public class ConversationKeyFactory {

    public String create(ConversationOwner owner) {
        return "tenant/" + owner.tenantId()
                + "/subject/" + owner.subjectId()
                + "/conversation/" + owner.conversationId();
    }
}
~~~

This is an illustrative example. For systems with sensitive IDs, use unguessable random IDs or HMACs to generate internal keys so identifiers do not appear verbatim in Redis keys or logs. Canonicalize and encode each key component to prevent delimiter collisions.

Never use a conversation ID as an authorization token. An API caller can attempt to swap in another conversation's ID; the server must look up the owner and check permissions before generating the memory key.

## Connecting with Spring AI ChatMemory

In Spring AI, `ChatMemory` typically operates by conversation ID. The application can verify the conversation first and then pass the internal key wherever the advisor reads memory.

Service-level example:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public class ScopedConversationMemoryService {

    private final ChatMemory chatMemory;
    private final ConversationAccessService accessService;
    private final ConversationKeyFactory keyFactory;

    public ScopedConversationMemoryService(
            ChatMemory chatMemory,
            ConversationAccessService accessService,
            ConversationKeyFactory keyFactory) {
        this.chatMemory = chatMemory;
        this.accessService = accessService;
        this.keyFactory = keyFactory;
    }

    public List<Message> read(
            String publicConversationId,
            AccessScope scope) {

        ConversationOwner owner =
                accessService.requireReadable(publicConversationId, scope);

        String internalKey = keyFactory.create(owner);
        return chatMemory.get(internalKey);
    }

    public void append(
            String publicConversationId,
            AccessScope scope,
            List<Message> messages) {

        ConversationOwner owner =
                accessService.requireWritable(publicConversationId, scope);

        String internalKey = keyFactory.create(owner);
        chatMemory.add(internalKey, messages);
    }

    public void clear(
            String publicConversationId,
            AccessScope scope) {

        ConversationOwner owner =
                accessService.requireWritable(publicConversationId, scope);

        String internalKey = keyFactory.create(owner);
        chatMemory.clear(internalKey);
    }
}
~~~

This example demonstrates checking permissions before every operation. Exact signatures of `ChatMemory` and `Message` may vary across Spring AI versions; check the dependency in use when implementing. If an advisor reads and writes memory automatically during `ChatClient` calls, ensure the conversation ID passed to the advisor is the server-verified internal key. Never pass the client's public ID straight into the advisor.

Another option is wrapping `ChatMemory` or `ChatMemoryRepository` with a tenant-aware adapter. The adapter must verify the scope from the request context or accept an allocated internal key; do not rely on unmanaged `ThreadLocal` across asynchronous execution. For async processing, pass the scope explicitly in messages or commands.

## Isolating Memory Repositories and History Replicas

Isolating conversation keys is necessary, but the storage backend itself must also be protected. For Redis, databases, or document stores:

- Use per-tenant namespaces or partitions where appropriate.
- Apply backend ACLs so services access only granted data zones.
- Encrypt data at rest and in transit per system requirements.
- Scope service account permissions to required operations only.
- Enforce TTLs according to conversation retention policies.
- Govern backups, replicas, exports, and admin tools.
- Audit reads/deletes of sensitive data where needed.

If using a shared table, every row must include tenant ID, owner or access scope alongside conversation ID; queries must always include scope predicates. Never query by conversation ID alone. Indexes and unique constraints must also reflect the namespace so two tenants generating the same public ID cannot overwrite each other.

If a repository supports only a conversation ID key, you can use a namespaced internal key. Still, verify permissions before calling the repository; namespacing does not replace authorization.

## Conversation History Is Not an Unbounded Knowledge Source

A prior turn may include a `Document` retrieved while the user still had permission. By the next turn, permissions may have changed or the document may have been revoked. If the entire history is fed back into the prompt, sensitive content can resurface even when current retrieval filters properly.

Define clearly what is stored in memory:

- Store vetted questions and answers.
- Avoid storing full document contexts unless needed for continuity.
- When storing citations or evidence references, keep IDs and versions so they can be re-verified.
- Before reusing old evidence, confirm the user still has read rights to the source.
- Remove or replace stale content that is no longer permitted.
- Never treat an assistant turn from earlier history as authoritative evidence; re-retrieve from authoritative sources when stating facts.

One design pattern stores conversation turns alongside source references rather than copying entire documents verbatim. When a later turn needs to reuse evidence, the server resolves the references and checks permissions, versions, and effective status before placing `Document`s into context. If verification fails, drop the reference or re-retrieve.

Memory can also contain prompt injections introduced by earlier user inputs or documents. When re-injecting history into prompts, preserve proper message roles, bound content size, and enforce untrusted-data handling rules. Never elevate user or retrieved document content into system instructions.

## Isolating Answer Caches by Evidence and Conversation

Answer caches are especially sensitive because they store generated text. The same question can produce different answers depending on tenant, permissions, document versions, or conversation history.

An answer cache key should consider:

~~~text
answer:
  access-scope=<scope-fingerprint>
  question=<normalized-question-hash>
  conversation=<conversation-context-digest>
  evidence=<ordered-document-version-digest>
  prompt=<prompt-version>
  model=<provider-and-model-version>
  options=<generation-options-hash>
  locale=<response-locale>
~~~

If the answer does not depend on history, omit the conversation digest. If it does, include a digest of the relevant history slice in the key or do not cache that answer. Never use raw full history as a key.

Answer cache entries should store evidence references and version metadata to re-verify permissions on a cache hit. If a source is updated or ACLs change, the entry must be invalidated or re-checked. A cached answer must never be treated as public data simply because it was generated in an earlier request.

Do not cache responses containing personal data or secrets if product policy forbids it. For some workflows, caching only retrieval IDs or non-sensitive intermediate computations and generating a fresh answer within the current scope is safer.

## Invalidation When Permissions, Documents, or Policies Change

Caches and memory become stale when source systems change. Define explicit invalidation events.

| Event | Data to Review |
|---|---|
| User leaves group or changes role | Retrieval/answer caches and chat memory tied to permission groups |
| Document revoked or ACL changed | Affected retrieval caches, answer caches, and evidence references |
| Document updated to new version | Retrieval and answer caches referencing old versions per policy |
| Access policy changes | Scope fingerprint and every entry tied to that policy version |
| User deletes conversation | `ChatMemory`, repository records, related caches, and replicas per retention policy |
| Tenant closes or contract ends | Caches, history, and stored data per offboarding workflow |
| Prompt or model profile changes | Answer cache where outputs depend on prompt/model/options |

You can embed versions in keys to avoid serving stale entries, combined with event-driven eviction to reclaim storage. Key versioning triggers cache misses on policy changes, but does not purge old sensitive data from storage on its own; deletion or retention expiration is still required per policy.

For urgent permission revocations, never rely on TTL alone. Implement immediate invalidation or read-time ACL checks. In distributed caches, account for invalidation propagation lag and replicas.

## Concurrency Handling and Consistency

Multiple requests may read/write the same conversation concurrently. Without synchronization rules, concurrent turns can write messages out of order or a request can read incomplete history.

Measures you can apply:

- Use version or sequence numbers for conversations.
- Serialize append operations per conversation when turn order matters.
- Use optimistic locking or transactions at the repository layer.
- Attach idempotency keys for retryable requests.
- Never share a mutable list across requests.
- On concurrent cache misses, use single-flight or narrow-scoped locks if needed to prevent duplicate queries.
- Avoid holding locks while waiting on slow model calls if writes can be separated.

If two requests on the same conversation are allowed to run concurrently, establish message ordering using server timestamps or sequence numbers rather than model response arrival times. A slower request can finish after a newer one; never let a stale response overwrite newer state.

## Testing Cache and Conversation Memory Isolation

Security tests must prove data never crosses scope boundaries, even when keys or IDs collide.

Cases to include:

| Case | Expected Result |
|---|---|
| Two tenants ask the same query | Never share retrieval/answer entries if data or permissions differ |
| Two users in same tenant with different ACLs | Cache and memory never return out-of-scope content |
| Client sends another person's conversation ID | Request rejected before reading memory |
| Identical conversation ID across two tenants | Different internal keys, no overwrites |
| User's group permission is revoked | Prior cache hit invalidated or re-authorized |
| Document ACL is revoked | Absent from old caches or history |
| Cache entry lacks scope/version | Not used; treated as cache miss |
| Two requests write to same conversation | Message ordering and integrity preserved |
| User deletes conversation | Related memory and caches deleted per policy |
| Scope fingerprint changes | Cache key changes or stale entries are invalidated |

High-level test example:

~~~java
@Test
void doesNotShareRetrievalCacheAcrossTenants() {
    AccessScope tenantA = scopeFor("tenant-a", "user-a");
    AccessScope tenantB = scopeFor("tenant-b", "user-b");

    retrievalService.retrieve(
            "API key revocation procedure", tenantA);

    retrievalService.retrieve(
            "API key revocation procedure", tenantB);

    verify(retriever).retrieve(
            "API key revocation procedure", tenantA);
    verify(retriever).retrieve(
            "API key revocation procedure", tenantB);
}
~~~

This example assumes scope factory and retriever mocks. Tests must confirm that keys for the two scopes differ or cache misses occur independently; verifying two retriever calls alone is insufficient if the test fixture does not actually exercise the cache. Add assertions on cache keys or inspect returned `Document`s for each tenant.

For memory, create two owners using the same public conversation ID in different tenants. Verify their internal keys differ and messages never cross-read. For revoked permissions, populate a cache entry prior to a policy change and send a request after the scope fingerprint or ACL changes.

## Observability, Logging, and Data Protection

Monitor caches and memory to catch isolation bugs without turning logs into a replica of sensitive data.

Metrics to track:

- Cache hits/misses by cache type and source tier.
- Entries invalidated due to policy or document version changes.
- Rate of cache hits rejected after re-authorization.
- Failed conversation accesses due to owner/scope mismatch.
- Memory size, message counts, and conversation age.
- Cache and repository read/write latencies.
- Retries, conflicts, or failed appends.
- Answer cache utilization rate and discard rate due to stale evidence.

Never use raw tenant IDs, subject IDs, conversation IDs, verbatim queries, or individual source URIs as high-cardinality metric labels. Logs should use request ID, cache type, policy status, scope tier, or appropriately hashed identifiers. Never log API keys, tokens, message bodies, or entire `Document`s by default.

Detailed traces may be necessary for incident investigation, but require access controls, redaction, retention limits, and auditing. Cache backends need authentication, encryption in transit, per-service ACLs, and restricted network access. Never allow end users direct access to Redis or repositories.

## Common Mistakes

**Using the question as the sole cache key.** Two users can have different permissions and contexts. Include scope, evidence versions, and configuration affecting results.

**Treating tenant ID as the entire access scope.** Users in the same tenant can have different ACLs. Include subject/groups or an effective-permissions fingerprint when required.

**Trusting a cache hit as permanently valid.** Permissions may have been revoked since the write. Re-authorize or check policy version on read.

**Using client-supplied conversation IDs directly as memory keys.** Users can guess or swap others' IDs. Resolve ownership and construct internal keys server-side.

**Using one memory namespace for an entire tenant.** Private conversations can mix. Partition by owner or approved sharing group.

**Keeping full retrieved context in history indefinitely.** History may retain content whose permissions were revoked. Store references that can be re-resolved and permission-checked before reuse.

**Relying on TTL to handle permission revocation.** Content can still be served during the TTL window. Use explicit invalidation and read-time permission checks.

**Caching answers while ignoring model/prompt/evidence versions.** Stale answers can be served after prompts or sources change. Include relevant versions in the key.

**Using mutable global maps or shared memory state.** Concurrent requests can read each other's data. Keep scopes and mappings per-request or in immutable partitioned keys.

**Deleting conversations while forgetting caches and replicas.** Content persists in answer caches, exports, or replicas. Build deletion workflows spanning the entire data lifecycle.

## Key Takeaways

Caches, conversation history, and chat memory can all contain access-controlled data and must therefore be bound to a scope derived from authenticated identity. Cache keys must reflect tenant, effective permissions, data versions, and result-affecting configuration; cache hits must still be re-verified when ACLs change. Client-supplied conversation IDs are not proof of ownership: the server must verify the owner and derive an internal key before reading, writing, or clearing `ChatMemory`. When feeding old history back into prompts, re-check permissions on evidence references and avoid retaining sensitive documents unnecessarily. Combine namespacing, backend ACLs, invalidation, retention, cross-tenant testing, and redacted observability to prevent caches or memory from becoming leak paths across access boundaries.
