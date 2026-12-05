# Keeping conversationId and Tenant Scope Independent

A conversational RAG application must remember what the user is discussing while searching only the data that the user is permitted to view. These two requirements are related yet have different scopes: `conversationId` identifies a conversation and its history; `tenant scope` defines the retrievable dataset by organization, user, role, and permission policy.

If `conversationId` is used in place of `tenantId`, the application can retrieve the wrong data scope when a user opens multiple conversations or switches tenants. If only `tenantId` is used to store history, multiple users and conversations within the same tenant can have their contents mixed. SPRING_AI_RAG must maintain these two identifiers independently from request receipt, session reading, vector retrieval, context construction, and tool invocation all the way to returning citations.

This lesson covers designing conversation identifiers, managing sessions in Spring AI, constructing tenant scope from authenticated identity, applying metadata filters to retrieval, protecting caches, and testing against cross-tenant access.

## 1. Distinguishing conversationId and Tenant Scope

`conversationId` is the identifier of a single conversation. It enables the application to locate the right exchange history, maintain context across turns, and manage the conversation lifecycle.

`tenantId` identifies the organization or data space in which the user is operating. In a SaaS system, one tenant typically corresponds to one enterprise customer. One tenant can have multiple users, multiple permission groups, and multiple conversations.

A tenant can contain many conversations; one user can open multiple conversations within the same tenant. Therefore, the two identifiers cannot substitute for each other.

| Attribute | conversationId | tenant scope |
|---|---|---|
| Purpose | Identify a single conversation | Define the permitted data scope |
| Lifecycle | Per conversation | Per organization and permission policy |
| Cardinality | One tenant has many IDs | One tenant has many conversations |
| Source of truth | Server generates or maps from authenticated request | Server derives from current identity and permissions |
| Used for | Reading/writing history, session, turn state | Filtering documents, data sources, tools, caches, and citations |
| Grants access? | No | Forms part of authorization decisions |
| Can change across requests? | Stays constant while continuing the same conversation | Can change when user switches tenant or permissions |

Example:

~~~text
Tenant A
  User Alice
    conversationId = conv-01
    conversationId = conv-02
  User Bob
    conversationId = conv-03

Tenant B
  User Carol
    conversationId = conv-04
~~~

Alice can open two separate conversations within Tenant A. Both conversations keep separate histories yet share the same restriction to data Alice is permitted to access in Tenant A.

Bob belongs to the same tenant as Alice yet may have different document permissions. Thus, tenant scope sometimes needs additional user ID, roles, or access groups; `tenantId` alone may not be enough to express full permissions.

## 2. Three Identity Layers to Separate

In a real application, distinguish at least three concepts:

1. **Principal identity:** the authenticated user or service account.
2. **Conversation identity:** the conversation the request is continuing.
3. **Retrieval scope:** the data scope allowed to be searched in the current request.

Example internal structures:

~~~java
public record AuthenticatedPrincipal(
    String subjectId,
    String tenantId
) {}

public record ConversationRef(
    String conversationId,
    String sessionId,
    String ownerSubjectId,
    String tenantId
) {}

public record RetrievalScope(
    String tenantId,
    String subjectId,
    Set<String> roles,
    Set<String> accessGroups
) {}
~~~

These are application-defined data types. `sessionId` is the history storage ID used by Spring AI; the application can map it from the public `conversationId`.

A request may carry a client-supplied conversationId, yet the server must verify that the ID belongs to the current tenant and principal. RetrievalScope is constructed from authentication information and server-side authorization policy. Never take tenantId from the question, prompt, or model-generated metadata.

### Never Use conversationId as Proof of Authorization

A random, hard-to-guess conversationId reduces ID enumeration risk, but it is not an authorization mechanism. A user could obtain an ID via URLs, logs, browser history, or a shared link.

Every read, write, rename, list, export, or delete operation on a conversation must check ownership or membership. If a request sends the ID of a conversation belonging to another tenant, the server must reject it before reading history.

### Never Use tenantId as the Sole History Key

If the memory store is keyed solely by tenantId, all users in the same tenant could read shared history. That is only suitable for an explicitly designed collaborative conversation with member ACLs.

Normally, history must be keyed by a dedicated session per conversation, while tenant scope is used to restrict retrieved knowledge data.

## 3. Data Model for Conversations and Sessions

A conversation management table can be maintained at the application layer:

| Column | Meaning |
|---|---|
| conversation_id | Public ID of the conversation |
| session_id | Internal session ID used by Spring AI |
| tenant_id | Tenant owning the conversation |
| owner_subject_id | Creator or owner |
| status | ACTIVE, ARCHIVED, or CLOSED |
| created_at | Creation timestamp |
| updated_at | Latest activity timestamp |
| expires_at | Expiration timestamp, if any |

Data constraints should ensure:

- conversation_id is unique according to system policy.
- session_id is never linked to two different conversations.
- Every conversation query includes tenant and owner/ACL conditions.
- Changing the tenant of an existing conversation via arbitrary updates is disallowed.
- Deletion or archival policies exist when a conversation expires.

One option is using random UUIDs for conversationId and sessionId. Another option is using a public conversationId mapped to an internal sessionId. If the memory store accepts only a single ID, ensure global uniqueness or use a dedicated storage key with an explicit namespace.

Example database constraints:

~~~sql
CREATE TABLE conversation (
    conversation_id VARCHAR(64) PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL UNIQUE,
    tenant_id VARCHAR(64) NOT NULL,
    owner_subject_id VARCHAR(128) NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NULL
);

CREATE INDEX idx_conversation_owner
    ON conversation (tenant_id, owner_subject_id, status);
~~~

This is an illustrative schema. Depending on business requirements, you may need a conversation_member table for multi-user conversations, or a tenant_user_role table to manage member permissions.

### Looking Up Conversations with Permission Checks

Do not load a conversation by ID alone and then check permissions in a UI step. Enforce permission predicates directly in the repository query:

~~~java
Conversation conversation =
    conversationRepository
        .findByConversationIdAndTenantIdAndOwnerSubjectId(
            conversationId,
            principal.tenantId(),
            principal.subjectId()
        )
        .orElseThrow(ConversationNotFoundException::new);
~~~

The repository method name is an application-defined example. For collaborative conversations, replace the owner predicate with a membership check or corresponding policy.

Returning 404 rather than revealing whether the conversation exists in another tenant is a common practice to reduce ID probing. Response rules should be consistent across the entire API.

## 4. Session Memory in Spring AI 2.1.0

Starting in Spring AI 2.1.0, the `ChatMemory` API, its repositories, and `MessageChatMemoryAdvisor` were deprecated in favor of Session Memory; deprecated APIs are scheduled for removal in Spring AI 3.0.0. For new applications, prefer `SessionService`, `SessionRepository`, and `SessionAdvisors`.

A session represents an ongoing conversation. It has an ID, creation timestamp, expiration timestamp, and metadata. Messages and tool events are persisted in the session's event log. ChatClient uses advisors to read the active view and record the current turn's events.

High-level flow:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Authenticate principal"]
    B --> C["Resolve tenant scope"]
    C --> D["Verify conversation ownership"]
    D --> E["Obtain sessionId"]
    E --> F["SessionAdvisors"]
    F --> G["Read history for the right session"]
    G --> H["Retrieval with tenant filter"]
    H --> I["Assemble context and call model"]
    I --> J["Append events to session"]
    J --> K["Return answer"]
~~~

`SessionAdvisors.session(sessionId)` sets the session ID for a single ChatClient invocation. Spring AI requires a session ID on every request using session advisors; if missing, the advisor throws an error rather than falling back to a shared default session. This prevents multiple users from accidentally writing to the same history.

### Configuring SessionAdvisors

Example with Spring AI 2.1.0:

~~~java
@Bean
ChatClient chatClient(
        ChatModel chatModel,
        SessionService sessionService) {

    return ChatClient.builder(chatModel)
        .defaultAdvisors(
            SessionAdvisors.builder(sessionService).build()
        )
        .build();
}
~~~

When invoking:

~~~java
String answer = chatClient.prompt()
    .user("Please remind me of the refund conditions.")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

`sessionId` must come from a conversation whose ownership has been verified on the server. Never pass an arbitrary client-supplied ID straight to the advisor before checking.

### Creating a Session with Owner Metadata

Spring AI allows attaching metadata to a session at creation time. You can store principal and tenant to support management, listing, and auditing:

~~~java
Session session = sessionService.create(
    CreateSessionRequest.builder()
        .timeToLive(Duration.ofDays(30))
        .metadata(
            SessionAttributes.PRINCIPAL_NAME,
            principal.subjectId()
        )
        .metadata("tenantId", principal.tenantId())
        .metadata(
            SessionAttributes.AGENT_NAME,
            "rag-support"
        )
        .build()
);
~~~

Metadata fields are descriptive session attributes. Storing `tenantId` in metadata does not automatically enforce permissions on retrieval or guard every SessionService operation. The application must still check conversation mapping, principal, and tenant on each request.

If a session already exists, metadata passed via context at session creation is not the way to refresh tenant scope per request. Tenant scope must be resolved anew from the current identity and checked against stored ownership.

## 5. Do Session ID and conversationId Need to Be Identical?

Not necessarily. You can use the same UUID for both if the application has a single identity layer and guarantees global uniqueness. However, separating the public ID from the internal session ID lets the application change storage or add session types without altering client APIs.

| Option | Advantage | What must be preserved |
|---|---|---|
| conversationId = sessionId | Fewer mapping tables and simpler setup | Globally unique ID; permissions still checked |
| conversationId mapped to sessionId | Decouples public API from internal storage | Mapping table must enforce tenant/owner |
| Physical key with tenant namespace | Reduces collisions when store supports only single key | Tenant scope must still be verified independently |

If using a physical key like `tenantId:conversationId`, treat it strictly as a storage convention. It does not replace RetrievalScope and does not allow skipping authorization. Never include a client-sent tenantId in the key before the server verifies the active tenant.

For multi-tenant applications, globally random IDs plus a mapping table with tenant/owner are usually easier to control.

## 6. Building RetrievalScope from Authenticated Identity

Tenant scope must be constructed server-side after Spring Security authenticates the request. It can include:

- Current tenantId.
- Subject/user ID.
- Roles or permissions.
- Access groups the user belongs to.
- Classification level.
- Authorized projects or workspaces.
- Expiration or access status if required by policy.

Example:

~~~java
public RetrievalScope resolveScope(Authentication authentication) {
    ApplicationPrincipal principal =
        (ApplicationPrincipal) authentication.getPrincipal();

    return authorizationService.resolveRetrievalScope(
        principal.subjectId(),
        principal.activeTenantId()
    );
}
~~~

This is illustrative code. `ApplicationPrincipal` and `authorizationService` are application-defined components.

If a user can switch tenants, the server must verify they are a member of the target tenant before switching active tenant. Never trust a `tenantId` field in a JSON request body simply because the user is logged in.

### Tenant Scope Can Be Finer-Grained Than tenantId

Two users in the same tenant may have different permissions. For example, HR staff can view HR policies but cannot view financial records. Then the filter must combine tenant with access group or classification:

~~~text
tenantId == 'tenant-a'
AND accessGroup IN ['support', 'public-policy']
AND status == 'PUBLISHED'
~~~

The expression above is a logical description. Actual syntax must follow the metadata filter supported by the backend.

## 7. Attaching Tenant Metadata When Ingesting Documents

Every chunk inserted into the vector store needs trustworthy tenant metadata. This metadata must come from an authenticated ingestion source or document registry, never from end-user input.

Example:

~~~java
Document chunk = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata("tenantId", authorizedTenantId)
    .metadata("docId", sourceDocumentId)
    .metadata("sourceVersion", sourceVersion)
    .metadata("accessGroup", accessGroup)
    .metadata("status", "PUBLISHED")
    .build();

vectorStore.add(List.of(chunk));
~~~

Fields may include:

| Metadata | Purpose |
|---|---|
| tenantId | Partition data by tenant |
| docId | Source document identifier |
| chunkId | Chunk identifier |
| accessGroup | Authorized user group |
| classification | Data classification level |
| status | Publication status |
| sourceVersion | Content version |
| effectiveFrom/effectiveTo | Effective validity window |
| language | Document language |

Never allow users to alter a chunk's tenant metadata merely by submitting a content update request. The ingestion service must verify permissions on the source document, assign tenantId from the registry, and enforce rules on upsert or delete.

## 8. Applying Tenant Filters to VectorStore

Spring AI provides `SearchRequest.filterExpression` to filter metadata at retrieval time. You can use a text expression or `FilterExpressionBuilder`.

Example:

~~~java
FilterExpressionBuilder filters =
    new FilterExpressionBuilder();

Filter.Expression tenantFilter = filters.and(
    filters.eq("tenantId", scope.tenantId()),
    filters.eq("status", "PUBLISHED")
).build();

SearchRequest searchRequest = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(tenantFilter)
    .build();

List<Document> documents =
    vectorStore.similaritySearch(searchRequest);
~~~

`scope.tenantId()` must come from the server-built RetrievalScope. Never interpolate a tenant value directly from the prompt or request body.

If users have different access groups, add permission predicates via FilterExpressionBuilder according to the metadata schema supported by your backend. Verify that the specific implementation supports the required operators and data types.

### Filters Must Be Applied Before Context Assembly

Never retrieve across all tenants and filter in Java after receiving results. By then, unauthorized data may already have entered:

- Application memory.
- The reranker.
- Logs or tracing.
- Caches.
- Model prompts.
- External tools or services.

Push filters down to the vector store or search backend so candidate generation considers only authorized data. You can re-check tenant metadata post-retrieval as defense in depth.

If a backend does not support an essential filter, the application must choose a different implementation or reject the query. Never silently drop the filter and search across the whole index.

## 9. Separating Conversation Memory from Knowledge Retrieval

Conversation history and the knowledge base serve different purposes.

| Component | Content | Scope |
|---|---|---|
| Session memory | Messages, tool calls, tool results, and conversation state | One session/conversation |
| Knowledge VectorStore | Chunks from business docs, guides, and policies | Tenant and document permissions |
| Retrieval context | Chunks selected for the current request | Current tenant scope |
| Conversation metadata | Owner, tenant, status, and expiration | Conversation ACL |

Do not put all conversation messages into a shared vector index and search them without session and tenant filters. If semantic recall over history is needed, store sessionId, tenantId, and owner/access group metadata, then filter on all required scopes.

A user may have permission to access a tenant's knowledge base without permission to view every colleague's conversations. Conversely, a conversation may be shared within a team without permission to retrieve all tenant documents. Both ACLs must be checked independently.

## 10. Using Tenant Scope with QuestionAnswerAdvisor or Modular RAG

When using automated advisors, ensure the underlying retriever receives filters from the authenticated request. Never configure a fixed tenant filter on a singleton ChatClient if the application serves multiple tenants.

Two approaches:

1. Use an advisor/retriever that accepts per-request filters and pass values exclusively from the server.
2. Separate retrieval into a dedicated service, pass RetrievalScope explicitly, and feed filtered Documents into generation alongside the session advisor.

Example retrieval service:

~~~java
public List<Document> retrieve(
        String question,
        RetrievalScope scope) {

    FilterExpressionBuilder filters =
        new FilterExpressionBuilder();

    Filter.Expression expression = filters.and(
        filters.eq("tenantId", scope.tenantId()),
        filters.in(
            "accessGroup",
            scope.accessGroups().toArray(String[]::new)
        )
    ).build();

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .filterExpression(expression)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

This is an illustrative skeleton; `in` overloads and collection mapping must match your Spring AI version and backend. If the backend does not support this predicate type, construct the corresponding filter through the native client.

Once retrieval completes with the verified scope, generation can use the session separately:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

This example illustrates the two responsibilities separately: the retrieval service receives tenant scope; SessionAdvisors receives sessionId. In a complete application, the filtered context must be injected into the prompt via a template or appropriate advisor.

## 11. Combining Multiple Retrievers and Hybrid Search

If RAG combines vector search, lexical search, SQL, or business APIs, every branch must receive the same authenticated retrieval scope.

Example:

~~~mermaid
flowchart TD
    A["Authenticated principal"] --> B["Authorization service"]
    B --> C["RetrievalScope"]
    C --> D1["Vector retriever + tenant filter"]
    C --> D2["Lexical retriever + tenant filter"]
    C --> D3["Business API + authorization"]
    D1 --> E["Fusion and deduplication"]
    D2 --> E
    D3 --> E
    E --> F["Reranker"]
    F --> G["Context builder"]
    G --> H["ChatModel"]
~~~

Common mistakes:

- The vector branch has a tenant filter, while the lexical branch searches the entire index.
- The SQL query filters by tenant, while a tool API skips tenant checks.
- The reranker receives candidates before permissions are checked.
- DocumentJoiner merges results from two tenants because IDs are insufficiently namespaced.
- The citation resolver fetches sources by docId without verifying tenant.
- Fallback when one retriever fails falls back to global search.

Fusion is not the place to enforce permissions for the first time. Every retriever must return only authorized data. Provenance can be re-checked after fusion to catch adapter bugs.

## 12. Protecting Caches by Conversation and Tenant

RAG caches may store query embeddings, candidate lists, contexts, answers, or tool results. Cache keys must reflect every factor that alters permissions and outcomes.

Example cache key components:

~~~text
tenantId
+ authorizationScopeFingerprint
+ indexVersion
+ retrievalStrategy
+ normalizedQueryHash
~~~

If the answer depends on history, also include session/conversation identity or the session view version:

~~~text
tenantId
+ authorizationScopeFingerprint
+ sessionId
+ sessionEventVersion
+ promptVersion
+ modelVersion
~~~

Never use query text alone as the cache key. Two tenants asking the same question can have different documents and different answers. Even within the same tenant, two users in different access groups may have different results.

Never share caches holding conversation memory across sessions. When a user's permissions change, caches keyed by the old authorization scope must expire or be revalidated.

## 13. Controlling Tools and External Data Sources

Tools invoked during a conversation can access business data. Each tool must receive tenant scope from a trusted context and verify permissions before reading or writing.

Principles:

- Never take tenantId from the model's prompt or arguments.
- Never treat conversationId as tenant authorization.
- Pass scope via a server-created context object.
- Tools verify permissions in the service owning the data.
- Never let the model alter tenant or access group itself.
- For write operations, check permissions and resource state before executing.
- Log audit events with principal, tenant, conversation, and tool action.
- Restrict data returned to the model to what is necessary.

If enabling injection of session ID into tool context, remember that every tool in the call can see the session ID and an MCP server may receive it as request metadata. Enable this only when tools genuinely need it and are trusted.

## 14. Session Metadata and Ownership in Spring AI

In Session Memory 2.1.0, Session has no dedicated owner property. Ownership is stored in metadata, by convention `SessionAttributes.PRINCIPAL_NAME`. The session repository supports querying sessions by principal metadata; the JDBC repository indexes principal name by default.

You can add tenantId to metadata and configure the repository to index the tenant attribute if you need to list sessions by tenant:

~~~java
JdbcSessionRepository repository =
    JdbcSessionRepository.builder()
        .dataSource(dataSource)
        .indexedAttributes(Set.of("tenantId"))
        .build();
~~~

Spring AI documentation describes `indexedAttributes` as additional metadata keys indexed beyond principal name. Builder types and dependencies must match your Spring AI version.

However, indexing metadata only speeds up queries. It does not automatically enforce authorization. The repository remains a session store; the application is responsible for verifying that the session belongs to the current tenant and principal before invoking advisors or returning history.

Do not simply call `sessionService.findById(sessionId)` with a client-supplied ID and return its contents. Combine conversation mapping checks and access control in the application service.

## 15. EventFilter Is Not a Tenant Filter

Session Memory provides event filters:

- `EventFilter` determines which events in a session are read into the prompt.
- `MessageFilter` determines which messages are persisted into the session.

These two filters control conversation history. They do not restrict documents in VectorStore.

For example, `EventFilter.lastN(10)` can cap how many history turns enter the prompt. It does not mean retrieving only 10 documents or retrieving only documents belonging to the current tenant.

Similarly, `MessageFilter` can prevent persisting certain messages per policy, yet it does not replace access checks on business data.

Name variables clearly, such as `sessionEventFilter` and `tenantDocumentFilter`, to avoid confusing the two filter types.

## 16. Notes on ChatMemory in Older Versions

In Spring AI versions prior to 2.1.0, applications may use `ChatMemory` and `MessageChatMemoryAdvisor`. The conversation ID must be passed per advisor call via `ChatMemory.CONVERSATION_ID`; never use a shared default ID.

Legacy API style example:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .advisors(a ->
        a.param(ChatMemory.CONVERSATION_ID, conversationId)
    )
    .call()
    .content();
~~~

The conversationId value must still be resolved on the server after checking permissions. The tenant filter must still be built separately for the retriever.

Starting in Spring AI 2.1.0, the ChatMemory API and MessageChatMemoryAdvisor were deprecated in favor of Session Memory. When upgrading, you can map legacy conversationIds to new Session IDs while keeping the tenant/owner mapping table. Never migrate all messages into a single shared session per tenant.

## 17. Handling Concurrent Requests in the Same Conversation

Two concurrent requests writing to the same session can interleave messages from two chat turns. Spring AI 2.1.0 Session Memory documentation explicitly notes that a session should have only one active call at a time; the application must serialize calls per session.

Options include:

- A per-sessionId queue.
- A distributed lock keyed by sessionId when multiple instances serve traffic.
- Tracking an in-progress turn state and rejecting or queuing subsequent requests.
- Optimistic concurrency when the application writes custom events.

Do not lock by tenant, because different conversations within the same tenant can run concurrently. Locking by conversation/session preserves history ordering.

Example:

~~~text
Tenant A
  conversation-01: requests processed sequentially
  conversation-02: can run in parallel with conversation-01
  conversation-03: can run in parallel with conversation-01

Tenant B
  conversation-04: independent from Tenant A's conversations
~~~

SessionRepository may be thread-safe, yet that does not mean two concurrent chat turns on the same session maintain semantically valid ordering.

## 18. Lifecycle, TTL, and Data Deletion

Conversations and tenant knowledge have different lifecycles.

When a user closes a conversation:

- The session can be archived.
- The session can be deleted per policy.
- Audit metadata can be retained per retention schedule.
- Shared tenant knowledge documents must not be deleted automatically.

When a tenant is deleted or its contract ends:

- Revoke tenant access immediately.
- Delete or quarantine documents in vector and lexical indexes per policy.
- Delete sessions belonging to the tenant.
- Purge caches, context copies, and intermediate data.
- Handle logs, exports, and backups per retention policy.

Session TTL governs only session expiration. It does not automatically delete tenant documents in the vector store or application caches. You need an auditable, idempotent cleanup process.

When using Spring AI Session JDBC, sessions and events are stored in separate tables. The application must invoke expired-session cleanup on a schedule; never assume every expired session is purged immediately.

## 19. Choosing a Vector Store Partitioning Strategy

Three common approaches exist:

| Partitioning approach | Characteristics | Best suited for |
|---|---|---|
| Shared index + metadata filter | One index holds many tenants; queries filter by tenant | Many tenants, shared schema, operational efficiency |
| Per-tenant namespace/collection | Each tenant has its own data partition within the same backend | Clearer isolation while still sharing infrastructure |
| Dedicated database/cluster | Separate storage infrastructure per tenant | Strict isolation, sensitive data, or special contract policies |

A shared index lowers management overhead but relies on every query applying the exact filter. Dedicated namespaces or collections reduce cross-access risk from forgotten filters, at the cost of managing more partitions. Dedicated databases/clusters maximize isolation at higher operational cost.

No single option fits every system. Decide based on security requirements, tenant count, data volume, backend filtering capabilities, storage regulations, and cost.

Whichever option you pick, permission checks remain required at the application layer. Using separate namespaces does not mean conversationId can skip authorization.

## 20. Observability and Auditing

A conversational RAG trace should correlate components without exposing sensitive data.

Useful fields:

| Field | Purpose |
|---|---|
| requestId | Track a single HTTP request |
| principalRef | Safe identifier of the authenticated principal |
| tenantRef | Active tenant |
| conversationRef | Conversation ID or hashed value |
| sessionRef | Internal session |
| authorizationDecision | Permission check outcome |
| retrievalScopeVersion | Policy version or scope fingerprint |
| indexVersion | Knowledge index version |
| retrievedChunkIds | Selected chunks |
| retrievalFilterApplied | Confirm the filter was applied |
| cachePartition | Cache scope |
| toolName | Invoked tool |
| latencyByStage | Per-stage latency |
| resultStatus | Success, denied, partial, or error |

Do not write full conversation history, prompts, or document contents to default logs. If stored for investigation, use controlled access, redaction, and proper retention limits.

When cross-tenant retrieval is detected, traces must be sufficient to pinpoint which request, retriever, and filter were used.

## 21. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Two users see the same history | Using tenantId or a default ID as conversation ID | Provision separate sessions and verify owner |
| User guesses conversationId and reads another's history | Treating random ID as authorization | Check tenant/owner/ACL on every endpoint |
| Question in tenant A returns tenant B documents | Missing filter or taking tenant from client | Build RetrievalScope server-side and filter before retrieval |
| Memory matches right tenant but knowledge belongs to wrong tenant | Checking only session ownership | Apply tenant filter independently on every retriever |
| Vector search filters, yet lexical search does not | Protecting only one hybrid branch | Pass the same scope to all retrievers |
| Citation links to unauthorized source | Resolving citation by docId without checking tenant | Verify permissions before returning sources |
| Cache returns another tenant's answer | Cache key uses only query text | Include tenant and authorization scope in cache key |
| Two chat turns interleave | Concurrent calls on the same session | Serialize by sessionId |
| Switched tenant yet still uses old session | Failing to re-check mapping and permissions | Verify conversation/session against active tenant |
| Deleted conversation yet related data remains | Deleting only session, skipping caches and secondary data | Apply per-data-type lifecycle cleanup |
| EventFilter used as ACL | Confusing history filter with document filter | Separate session filter and tenant document filter |
| Tenant metadata altered by user | Trusting metadata from client or uploaded file | Assign tenant from server-side ingestion authorization |

## 22. Practice Exercise: Two Tenants, Two Conversations

Build a test application with two tenants:

- Tenant A: contains Company A's refund and shipping policy documents.
- Tenant B: contains Company B's refund and warranty policy documents.

Create two users, each authorized for one tenant. Each user opens at least two conversations.

Steps:

1. Authenticate user A and resolve Tenant A's RetrievalScope.
2. Create a dedicated conversationId and sessionId for the first conversation.
3. Store principal and tenantId in session metadata.
4. Ingest Tenant A's documents with the corresponding tenantId metadata.
5. Create a second conversation for the same user A and verify independent history.
6. Authenticate user B, create a separate session, and ingest Tenant B's documents.
7. Send the same question about refund timeframes in both tenants.
8. Verify each answer uses only documents belonging to its corresponding tenant.
9. Try sending user A's conversationId in user B's request; require the server to reject it before reading history.
10. Try altering tenantId in the request body; verify the server ignores it and uses tenant scope from authentication.
11. Test hybrid retrieval and verify all branches share the same tenant filter.
12. Test caching with the same query across both tenants; verify the cache never leaks across tenants.
13. Send two concurrent requests to the same session; verify they are serialized.
14. Delete the first conversation and verify session/events are handled per retention policy while the tenant knowledge base remains intact.
15. Delete the test tenant and verify the cleanup job removes data according to policy.

The exercise passes when:

- Each conversation keeps its own history.
- One tenant can have multiple conversations.
- Tenant scope is resolved from the authenticated principal.
- A session cannot be read merely by knowing conversationId.
- Vector, lexical, tool, cache, and citation paths all enforce the same authorization scope.
- Two turns on the same session do not interleave.
- Deleting a conversation does not accidentally delete shared tenant knowledge.

## 23. Checklist Before Releasing Multi-Tenant Conversational RAG

- [ ] conversationId and tenantId are two independent fields.
- [ ] Each conversation has its own session ID or unique mapping.
- [ ] Conversation ID is never treated as a credential or authorization token.
- [ ] Server checks tenant, owner, or participant before reading/writing a session.
- [ ] Tenant scope is built from authenticated identity and policy.
- [ ] tenantId is never accepted from prompts or model output.
- [ ] Session metadata stores principal and tenant when needed for management.
- [ ] SessionRepository metadata index is configured properly if querying by tenant.
- [ ] Every Document has trustworthy tenant metadata from ingestion.
- [ ] Every retriever and hybrid branch enforces the same retrieval scope.
- [ ] Filters run before candidates enter context/rerankers.
- [ ] Citation resolver checks source and permissions before returning links.
- [ ] Cache keys include tenant and authorization scope.
- [ ] Tools never accept tenant or permissions from the model.
- [ ] Concurrent requests on the same session are serialized.
- [ ] EventFilter is not used in place of tenant ACLs.
- [ ] TTL and cleanup cover sessions, caches, vectors, and auxiliary data.
- [ ] IDOR and cross-tenant retrieval tests are in place.
- [ ] Traces aid investigation without exposing sensitive content.
- [ ] Per-tenant data retention and deletion policies are defined.

`conversationId` preserves the right conversational thread; tenant scope limits what that conversation is permitted to know. In SPRING_AI_RAG, resolve the session only after verifying ownership, resolve RetrievalScope from the principal on every request, and apply that scope across all data sources. Keeping these two scopes independent allows an application to sustain multiple conversations within a tenant, serve multiple tenants on shared infrastructure, and reduce the risk of leaking history or documents between customers.

## 24. References

- Spring AI 2.1.0 — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI 2.1.0 — Session Concepts: https://docs.spring.io/spring-ai/reference/api/session/concepts.html
- Spring AI 2.1.0 — ChatClient Integration: https://docs.spring.io/spring-ai/reference/api/session/chat-client.html
- Spring AI 2.1.0 — JDBC Session Repository: https://docs.spring.io/spring-ai/reference/api/session/jdbc.html
- Spring AI 2.1.0 — Chat Memory and migration notes: https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI 2.1.0 — Vector Databases and Metadata Filters: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI 2.1.0 — ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html
