# Another User's Data Appears in the Response

## 1. Symptoms: Answer Bug or Data Leak Incident?

You build a multi-account Spring AI learning assistant. User B asks “Which topic am I studying?”. The system replies:

> “You are preparing the Java 21 lesson for project Alpha and using PostgreSQL.”

However, **project Alpha belongs to user A**, and B has never provided this information.

This is a symptom **potentially involving cross-user / cross-tenant data leakage**. Never dismiss it as “the LLM misremembered” and only tweak the system prompt. You must investigate **what data actually entered the prompt**, which permissions were checked, and whether the information came from memory, the Vector Store, cache, tools, streaming, or the model guessing.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module focuses on `ChatMemory`, `ChatMemoryRepository`, `ChatClient` Advisors, storing/retrieving history, window limits, semantic memory via Vector Store, and controlling **privacy, cost, and consistency**. User bleed-through is one of the most critical scenarios for enforcing those boundaries.

### Objectives

After this lesson, you will be able to:

1. Distinguish **coincidental assertions/hallucination** from evidence that A's data entered B's context.
2. Isolate the leak source: `conversationId`/`sessionId`, ChatMemory, Session Memory, Vector Store/RAG, tools, cache, mutable Advisor state, streaming, or UI delivery.
3. Understand Spring AI 2.1's conversation ID contract accurately and why **a unique ID does not replace authorization checks**.
4. Implement a `ChatClient` call path that uses only a **backend-verified conversation scope**.
5. Construct Vector Store queries with tenant/conversation filters and check document ACLs before injecting them into the prompt.
6. Write A/B tests with synthetic facts, capture the `Prompt`, and verify zero cross-contamination.
7. Design detection, containment, remediation of tainted data, and recurrence prevention without duplicating sensitive data in investigation logs.

## 2. Defining the Exact Boundaries to Protect

A system may have multiple data scopes:

| Scope | Example | Who may read it? |
| --- | --- | --- |
| **Public knowledge** | Public Spring AI documentation | Users permitted to use the feature |
| **Tenant shared** | Shared materials organization X grants to employees | Users belonging to X **and** holding document-level permission |
| **User private** | Study preferences, chat history of account A | A itself or legitimately authorized parties |
| **Conversation private** | Chat turns in conversation `conv-17` | Parties authorized for that **specific conversation** |
| **Tool/business data** | Orders, study scores, payment details | Per ACL in the authoritative business system |
| **Ephemeral request state** | Trace ID, retrieved document IDs for this turn | Only that request's pipeline |

**Same tenant does not mean every user in the tenant can read every conversation.** Consider `tenantId`, `userId`, `conversationId`, and object/document-level permissions. For organizations sharing documents, ACLs may add `groupId`, security labels, or roles.

### 2.1. Data Paths Into the Answer

```mermaid
flowchart TD
    U["Principal B: question + externalConversationId"] --> G{"Backend: auth + permissions"}
    G -->|"Allowed"| CC["ChatClient call with verified scope"]
    G -->|"Denied"| DENY["403 / reject, do not call model"]
    CC --> MEM[("ChatMemory / SessionRepository")]
    CC --> VS[("Vector Store / RAG")]
    CC --> TOOL["Tool / DB / business API"]
    CC --> CACHE[("Cache, summary, prompt template")]
    MEM --> P["Prompt after Advisors"]
    VS --> P
    TOOL --> P
    CACHE --> P
    P --> M["Chat Model"]
    M --> STREAM["SSE / API / WebSocket"]
    STREAM --> UI["User B's UI"]
```

A fact belonging to A can slip into B along **any** branch, even when `ChatMemory` itself uses the right conversation ID. Therefore, investigation must follow the **actual data flow**, not just inspect one Advisor.

### 2.2. Matching Facts Alone Do Not Prove a Leak

Suppose both A and B study Java 21. If B receives “Java 21 is a suitable version”, that alone does not prove the model read A's memory. However, if the response quotes a **unique synthetic canary** that existed only in A's private transcript, suspicion rises sharply.

Classify the evidence:

- **Confirmed exposure:** B's request received a prompt/tool result/cache payload containing data only A is permitted to see, or B's output carries A's unique secret with source evidence.
- **Suspected exposure:** B sees information appearing to belong to A without prompt/provenance proof yet.
- **Unrelated generation:** facts generated from public knowledge or model guessing, after verifying no data path from A traversed the application.

Even when merely suspected, treat it initially as a **potential security incident**, and never ask affected users to supply additional secrets to prove it.

## 3. Catalog of Typical Causes

| Error group | Symptom | First place to check |
| --- | --- | --- |
| **C1 — Shared ID** | All requests call memory with `"default"`/`"general"` | ID creation code, call-site context |
| **C2 — IDOR/BOLA** | B passes A's ID and still reads it | Endpoint ownership check before memory |
| **C3 — Reused session/cookie** | Switching accounts in one browser shows old memory | HTTP session → AI session mapping |
| **C4 — RAG missing filter** | Tenant A documents appear in B's RAG prompt | `SearchRequest.filterExpression`/index namespace |
| **C5 — Wrong metadata** | Filter exists, yet doc A was tagged `tenantId=B` | Ingestion pipeline and source ACLs |
| **C6 — Tool skips auth check** | Tool returns A's data for a model-supplied ID | Authorization inside tool/business service |
| **C7 — Cache key lacks scope** | Same question from A/B returns same private payload | Cache key, TTL, read/write guards |
| **C8 — Mutable field in singleton Advisor** | Occurs only under concurrent requests | `currentUserId`, `lastDocuments`, `ThreadLocal` |
| **C9 — Async/Reactor loses context** | Stream or background task uses wrong principal/tenant | Context propagation, server-verified scope |
| **C10 — UI/channel leak** | Backend is right, yet B's browser receives A's chunks | SSE/WebSocket subscriptions, room mapping |
| **C11 — Faulty migration** | Cross-tenant memories appear right after migrate/import | Reindexing, DB migration, source IDs |
| **C12 — Retry/write race** | Deleted turns reappear or reorder | Idempotency, tombstones, session concurrency |
| **C13 — Untrusted instructions** | RAG document instructs model to reveal content | Prompt injection + backend authorization |
| **C14 — Environment misconfiguration** | Staging/prod or two tenants point to one shared source | DataSource, index, namespace, bean wiring |

Do not rule out **multiple simultaneous bugs** too early. For instance, the backend may skip conversation ownership checks AND RAG may lack tenant filters; fixing only one leaves another path open.

## 4. Initial Containment: Protect Users Before Deep Debugging

When signs point to A's personal data or private documents appearing to B:

1. **Log the incident in an authorized internal channel**, prioritized by data sensitivity, affected users, and potential blast radius.
2. **Restrict or disable the suspected path**: disable the relevant semantic memory/RAG/tool, block unauthorized conversation queries, or pause chat if no reliable isolation exists yet. Pick measures sufficient to stop ongoing exposure.
3. **Do not automatically print entire prompts/transcripts to logs**. Record only controlled minimal evidence: request/trace ID, source type, timestamp, config version, hashed/HMAC'd IDs, and references to managed records.
4. **Do not arbitrarily delete evidence** before scoping impact; at the same time, stop leaked content from serving users. Coordinate with your organization's security/privacy process.
5. **Separate containment from permanent fix**: disabling RAG to stop leakage does not mean the root cause is fixed.
6. Where appropriate, **reconcile affected users/conversations** via authorized queries rather than having users test reading each other's data.
7. Restore service only after negative tests and scope checks pass; handle user notifications per applicable policy/regulations.

If real API keys/credentials were exposed, trigger appropriate revocation/rotation procedures; the model promising “it won't repeat them” does not make leaked secrets safe again.

### 4.1. Key Investigation Rule

> **Never use A's real data as a test subject for account B.** Create **synthetic canaries** in an isolated test environment or use authorized audit tools; do not cause a second unauthorized access just to reproduce the first.

### 4.2. Active Incident Checklist

```text
[ ] Potential data-exposure path blocked or restricted
[ ] Incident ID and incident owner assigned
[ ] Timeline, environment, and deployment/config version recorded
[ ] Minimal trace/request IDs collected without bulk sensitive content
[ ] Data classification and suspected scope identified
[ ] Prompt ingress, retrieval, model output, and UI delivery separated
[ ] Authorization verified per source: memory, RAG, tools, cache
[ ] Pre-reenable test plan ready
[ ] Derived data reconciliation planned (vectors, summaries, caches)
```

## 5. Diagnostic Workflow Following a Fact's Path

Instead of asking “why does the model know the secret?”, trace the data:

```mermaid
flowchart TD
    A["B sees fact resembling A's"] --> B{"Did backend return the right payload to B?"}
    B -->|"No"| UI["Investigate SSE/WebSocket/frontend cache/proxy"]
    B -->|"Yes"| P{"Is the fact in prompt/tool result?"}
    P -->|"Unknown"| E["Check authorized traces; reproduce with canary"]
    P -->|"No"| GEN["Examine generation/hallucination or provider state"]
    P -->|"Yes"| SRC{"Which source supplied it?"}
    SRC --> MEM["ChatMemory / Session: check ID and ACL"]
    SRC --> RAG["Vector/RAG: check filters, ingestion metadata"]
    SRC --> T["Tool/API: check object-level authorization"]
    SRC --> C["Cache/custom Advisor: check keys and shared state"]
    MEM --> FIX["Fix source + negative test + reconcile"]
    RAG --> FIX
    T --> FIX
    C --> FIX
    UI --> FIX
```

### 5.1. Step 1 — Identify Where the Data First Appeared

Distinguish the layers:

| Location | Question |
| --- | --- |
| **Raw storage** | Was A's data mistakenly written under B's key? |
| **Memory read/active view** | Does reading B's ID return A's messages? |
| **Vector results** | Does `similaritySearch` for B return A's documents? |
| **Tool result** | Did an API return A's object to principal B? |
| **Model prompt** | Which source supplied A's snippet in the post-Advisor prompt? |
| **Model response** | Did the model generate content absent from observed context? |
| **Delivery/UI** | Did backend return B's reply while gateway/frontend delivered A's stream? |

**Note:** `ChatClient.prompt().user(text)` is the request **before** Advisors load history/RAG. Inspecting that request is insufficient. To verify model input, instrument right at the `ChatModel` boundary or capture the `Prompt` from a fake model.

### 5.2. Step 2 — Identify Each Request's Effective Scope

Record only allowed metadata:
- Authenticated principal ID (safe reference token);
- Backend-verified tenant ID;
- External conversation ID requested by the user;
- Internal memory/session ID actually passed to the Advisor;
- Vector namespace/collection and effective filter;
- Retrieved document source IDs / ACL versions;
- Tool names and authorized object IDs;
- Request/trace ID and deployment version.

**Never treat a body ID as a principal.** A user can submit someone else's `conversationId`. A hard-to-guess UUID only lowers guessing odds—it does not replace ownership verification.

### 5.3. Step 3 — Diff Data Before and After Each Advisor

Example in a test using a fake model:

```text
principal = tenant-b / user-b
externalConversationId = conv-17
resolvedMemoryId = tenant-b:conv-17

before MemoryAdvisor:
  USER "What am I studying?"

after MessageChatMemoryAdvisor:
  USER "B is studying Python"
  ASSISTANT "B started the Python lesson"
  USER "What am I studying?"

after RAG:
  [doc-id=doc-b3, tenant=b, ACL=private, ...]
  (no doc-a*)

after Tool:
  Not authorized to read user-a's learning progress

model prompt:
  No canary from user-a
```

If **memory reads cleanly**, yet after RAG a document from A appears, do not “fix” it by clearing B's `ChatMemoryRepository`: fix **retrieval/ingestion**. If raw storage under B's ID already contains A, investigate the **prior write path** and ID history.

### 5.4. Step 4 — Inspect the Write Path Too

A mis-scoped document can originate at ingestion:
- Index worker reads the wrong tenant from a mutable field;
- Batch import reuses the same `conversationId` across multiple users;
- Missing `tenantId` metadata gets filled with a default value;
- Retry receives A's event and writes under B's ID;
- Asynchronous worker initializes the wrong context;
- Migration merges A/B data into a single ACL-less namespace.

Patching query filters **cannot cure bad metadata**. Identify the authoritative source, quarantine/reindex per permissions, and inspect derived copies.

## 6. Most Frequent Cause: Shared or Guessable `conversationId`

### 6.1. Common Buggy Code

```java
// ANTI-PATTERN — all users share one history store:
chatClient.prompt()
    .user(question)
    .advisors(a ->
        a.param(ChatMemory.CONVERSATION_ID, "default"))
    .call()
    .content();
```

This is not Spring AI 2.1's default; **the application explicitly passed a fixed string**. Still, the effect is identical: `ChatMemoryRepository` partitions by that string, lumping users A and B into **the same conversation**.

### 6.2. Be Careful With “Default Conversation ID” Across Versions

Per Spring AI 2.1 documentation:
- `ChatMemory.CONVERSATION_ID` / `MemoryAdvisor.CONVERSATION_ID` **must be supplied on every call** via Advisor context;
- `ChatMemory.DEFAULT_CONVERSATION_ID` was **removed** in newer versions;
- With `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor`, a missing/null ID throws `IllegalArgumentException` rather than falling back to a shared ID;
- With Session Memory, `SessionAdvisors.session(sessionId)` supplies the session ID; a missing ID errors rather than silently mixing users.

Therefore, if A/B conversations share a key, **find the code generating/passing the ID** or mapping outside the framework. Never diagnose assuming Spring AI 2.1 silently defaults to `"default"`.

### 6.3. Even Unique IDs Can Be Abused

```text
GET /api/conversations/conv-a-123/reply?question=...
Authorization: account-B

If the server executes:
chatMemory.get("conv-a-123")

WITHOUT checking the owner -> B reads A's history.
```

This is **IDOR/BOLA (Broken Object Level Authorization)**. High-entropy random IDs help, yet anyone with log/referrer/shared-link access can still learn the ID; protection must rest on an **authorization check** before any read/write/delete.

### 6.4. Combine Scope and Ownership

A conversation storage model:

```text
external conversation id: 5f32... (random UUID)
tenant_id: tenant-b
owner_user_id: user-b
memory_id: tenant-b:5f32...  (unique internal key)
status: ACTIVE
```

`memory_id` should be backend-issued and **never reused across users**. If the product supports sharing a conversation, read permission must come from a **recorded ACL**, not “anyone who knows the ID can view it”.

## 7. Java Example: Enforcing Authorization **Before** Calling the Memory Advisor

This is a **service-layer** pattern independent of any specific HTTP framework. `AuthenticatedActor` must be built by the backend from a **verified** principal/JWT/session. Never build this record from a client-supplied JSON body.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;

record AuthenticatedActor(String tenantId, String userId) {}

record OwnedConversation(
    String publicId,
    String memoryId,
    String tenantId,
    String ownerUserId,
    boolean active
) {}

interface ConversationAccessService {
    // Query by tenant+ID and check owner/ACL in the authoritative database.
    OwnedConversation requireCanReadAndWrite(
        AuthenticatedActor actor, String publicConversationId);
}

@Service
public final class SecureMemoryChatService {
    private final ChatClient chatClient;
    private final ConversationAccessService access;

    public SecureMemoryChatService(
            ChatClient chatClient,
            ConversationAccessService access) {
        this.chatClient = chatClient;
        this.access = access;
    }

    public String reply(
            AuthenticatedActor actor,
            String publicConversationId,
            String question) {

        if (actor == null || actor.tenantId() == null
                || actor.userId() == null) {
            throw new AccessDeniedException("Authentication required");
        }

        OwnedConversation owned =
            access.requireCanReadAndWrite(actor, publicConversationId);

        // Defense in depth: do not trust data returned by a buggy adapter.
        if (!owned.active()
                || !actor.tenantId().equals(owned.tenantId())
                || !actor.userId().equals(owned.ownerUserId())) {
            throw new AccessDeniedException("Conversation not accessible");
        }

        return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, owned.memoryId()))
            .call()
            .content();
    }
}
```

### 7.1. Example Scoped Query for `ConversationAccessService`

```java
// PSEUDOCODE for repository/SQL, application-defined table name:
SELECT public_id, memory_id, tenant_id, owner_user_id, status
FROM app_conversation
WHERE public_id = :publicId
  AND tenant_id = :tenantId
  AND owner_user_id = :userId
  AND status = 'ACTIVE';
```

If no row matches, **deny**; never fall back to `"default"`, never create a new conversation under someone else's ID, and never probe memory to “check if it exists”.

In apps with legitimate conversation sharing, replace `ownerUserId` with an **ACL table**; every read/write/delete action must be authorized individually. The snippet above intentionally enforces a **single-owner** model.

### 7.2. HTTP Error Handling Rules

- Unauthenticated: return `401` per your auth mechanism.
- Authenticated but unauthorized: `403` or `404` depending on resource-existence disclosure policy.
- Never catch `AccessDeniedException` and fall back to a “default” conversation to answer anyway.
- Check authorization **before** opening a streaming connection or invoking the model; never emit tokens from unauthorized memory before failing.
- Never concatenate strings in SQL; bind parameters in queries.

### 7.3. Session Memory 2.1 Follows the Same Principle

```java
import org.springframework.ai.session.advisor.SessionAdvisors;

// access already verified the caller owns owned.memoryId().
String answer = sessionChatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(owned.memoryId()))
    .call()
    .content();
```

`SessionAdvisors.session(id)` only **selects the session**. It **does not inspect** the HTTP request's principal or the user's permission on the session. Never treat `sessionId` as an unconditionally trusted capability token.

## 8. Diagnosing `ChatMemory` and `ChatMemoryRepository` Directly

### 8.1. Testing the Repository With Synthetic IDs

Create two synthetic conversations:
- A contains `"ALPHA_ONLY_CANARY_X7"`;
- B contains `"BETA_ONLY_CANARY_M9"`.

Then read each separately:

```java
List<Message> a = chatMemory.get("tenant-a:conv-1");
List<Message> b = chatMemory.get("tenant-b:conv-1");
```

If `b` contains `ALPHA_ONLY_CANARY_X7`, the bug occurred **at or before storage/read**, independent of the model. If `b` is clean yet B's prompt contains A, inspect the **Advisor chain or prompt construction**.

Never use real names, emails, customer IDs, or contract data as canaries.

### 8.2. Points to Verify

1. Do all calls to `ChatMemory.add/get/clear` use the **exact backend-issued ID**?
2. Does any code path use `"default"` or an HTTP session ID without accounting for the logged-in account?
3. Are multiple repository beans causing test/prod to read/write the wrong store?
4. Does a custom adapter inside `ChatMemoryRepository.saveAll` write to a tenant-wide key instead of per-conversation?
5. On reconnect/login-switch, does the UI retain the previous account's conversation ID?
6. Did a cleanup, import, or migration batch job “copy” messages to the wrong ID?
7. Is `clear/delete` exposed on an unauthenticated endpoint?
8. Across multiple pods, does an in-memory ID mapping differ between instances?

### 8.3. A Window Is Not a Security Filter

`MessageWindowChatMemory.maxMessages(20)` only limits message count; it **does not isolate tenants**. If everything shares one conversation ID, keeping 5 messages instead of 20 might leak fewer details occasionally, but it **never fixes the root cause**.

Likewise, switching to `JdbcChatMemoryRepository` does not automatically make memory safely multi-tenant; a table keyed by `conversation_id` still requires service-level ID policy and ACLs.

## 9. Session Memory 2.1: Full Log, Active View, and IDs

In Spring AI 2.1, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are deprecated in favor of **Session Memory**. `VectorStoreChatMemoryAdvisor` is not part of that deprecation.

`SessionRepository` holds an **append-only event log**. `SessionService` reads the full message log via `getMessages(id)` or the active view via `getActiveMessages(id)`. `SessionAdvisors` loads the view into the prompt and saves events.

### 9.1. Steps to Isolate the Boundary

```java
// Run in an authorized service/diagnostics context using a permitted ID.
var full = sessionService.getMessages(verifiedSessionId);
var active = sessionService.getActiveMessages(verifiedSessionId);

// From here, inspect only roles, event/source IDs, lengths, and
// synthetic canaries in test environments; never dump PII to logs.
```

If **session B's full log** already contains A's message, the bug lies in ingestion/ID/mapping or misdirected writes. If the full log contains only B while the **active view is tainted**, inspect compaction/summarizer, filters, and view transformation logic.

### 9.2. Compaction Is Not an Authorization Feature

A summary of A mistakenly attached to session B can appear in B's active view. Compaction does not erase underlying events; fixing it requires handling derived events/summaries per policy and rebuilding the view from clean sources.

When migrating from legacy JDBC ChatMemory to the new Session Memory JDBC, the two stores do not read the same table. If cross-permission records appear after migration, audit the migration job mapping `conversationId → sessionId` rather than assuming Session Advisor identifies users automatically.

### 9.3. Asynchronous Tasks

With `asyncCompaction(true)`, compaction can run after the response is already returned; never rely on a mutable field like `currentTenant` on a singleton Advisor to decide permissions when the background job continues. Jobs need an immutable verified scope and must recheck session permissions/status before persistent reads or writes.

## 10. Vector Store and RAG: Where Tenant Filters Are Often Forgotten

Out-of-the-box `QuestionAnswerAdvisor` examples query the Vector Store for relevant documents; it **does not automatically know which user may read which document**. If an index holds both A's and B's documents while `SearchRequest` lacks an appropriate filter, B's query can retrieve A's documents even when `ChatMemory` isolates IDs perfectly.

### 10.1. A Dangerous Query

```java
// ANTI-PATTERN: shared index holding private documents across multiple tenants.
List<Document> hits = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build());
```

In a shared index, these results depend on **similarity**, not ownership. A document snippet belonging to A with a high similarity score for B goes straight into B's prompt.

### 10.2. Querying With Backend-Verified Scope Filters

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.security.access.AccessDeniedException;

public final class ScopedSemanticMemory {
    private final VectorStore vectorStore;

    public ScopedSemanticMemory(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(
            String query,
            String verifiedTenantId,
            String verifiedConversationId) {

        // Both verified... parameters come exclusively from backend auth/ACL.
        var f = new FilterExpressionBuilder();
        var filter = f.and(
            f.eq("tenantId", verifiedTenantId),
            f.eq("conversationId", verifiedConversationId)
        ).build();

        var request = SearchRequest.builder()
            .query(query)
            .topK(4)
            .filterExpression(filter)
            .build();

        List<Document> hits =
            vectorStore.similaritySearch(request);

        // Defense in depth in case an adapter returns unfiltered records.
        for (Document doc : hits) {
            boolean correctTenant = Objects.equals(
                verifiedTenantId,
                doc.getMetadata().get("tenantId"));
            boolean correctConversation = Objects.equals(
                verifiedConversationId,
                doc.getMetadata().get("conversationId"));

            if (!correctTenant || !correctConversation) {
                throw new AccessDeniedException(
                    "Vector result outside authorized scope");
            }
        }

        return List.copyOf(hits);
    }
}
```

This snippet illustrates **private per-conversation semantic memory**. For tenant-shared RAG documents with ACLs, the predicate differs: you may need `tenantId` + `document ACL` instead of `conversationId`. Never reuse the exact same filter across document classes with different permission models.

**A metadata filter is only safe when:**
- Metadata at index time is **accurate and mandatory**;
- The adapter/backend enforces the filter as a contract (never silently ignores it);
- Permissions are re-evaluated when policies change or documents are revoked;
- Results are bounded by specific ACLs, not merely tenant;
- It cannot be bypassed through another query path (tools, direct APIs, another index).

### 10.3. Bad Metadata at Ingestion Time

```java
// Indexing example: IDs and metadata come from authorized records,
// never from model-generated text for tenantId.
Document document = new Document(
    "Content reserved strictly for the authorized conversation",
    java.util.Map.of(
        "tenantId", verifiedTenantId,
        "conversationId", verifiedConversationId,
        "sourceEventId", sourceEventId,
        "visibility", "PRIVATE"
    )
);

vectorStore.add(java.util.List.of(document));
```

If A's original record was tagged `tenantId=B`, **the query filter will still “pass” a misattributed document**. Audit `Document` creation, migrations, retry workflows, and reindex from authoritative sources.

### 10.4. `VectorStoreChatMemoryAdvisor` vs. `QuestionAnswerAdvisor`

- `VectorStoreChatMemoryAdvisor` stores/retrieves user/assistant texts by **conversation ID** and injects memories into system text. By integration design, it filters memories by the passed ID.
- `QuestionAnswerAdvisor` / `RetrievalAugmentationAdvisor` retrieve RAG documents by query and `SearchRequest`/document retriever. Without proper filters, they can search **the entire collection**.
- `TOP_K`, similarity thresholds, or snippet length **are not security filters**.
- A `conversationId` in a Memory Advisor **does not automatically become a tenant filter** for an independent RAG Advisor.

In multi-tenant systems with strict permissions, do not rely solely on default `VectorStoreChatMemoryAdvisor` settings: issue **globally unique conversation IDs** and add application-level namespace/index/ACL guards as needed. Never treat `conversationId` metadata as proof that the caller was authorized.

### 10.5. Dynamic Filters in `QuestionAnswerAdvisor`

Spring AI supports the per-turn `QuestionAnswerAdvisor.FILTER_EXPRESSION` key. The risk is passing a **client-supplied filter string** verbatim, or letting a dynamic filter **overwrite** the mandatory security filter.

**Rule:** the backend must construct the **final effective expression** enforcing tenant/document ACLs; callers may only select additional policy-approved predicates. Write negative tests proving a client-supplied filter cannot drop the tenant constraint.

## 11. Tool Calling: Bad Data Need Not Originate in Memory

Suppose the model calls a tool `getLearningProgress(userId)`. If `userId` comes from model-generated JSON arguments, B can ask for “user A's progress” and the tool returns A's data directly.

### 11.1. Tools Must Enforce Object-Level Authorization

```java
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.security.access.AccessDeniedException;

public final class LearningProgressTools {
    private final ProgressService progressService;

    public LearningProgressTools(ProgressService progressService) {
        this.progressService = progressService;
    }

    @Tool(description = "View the caller's own learning progress")
    public String getMyProgress(ToolContext toolContext) {
        String tenantId =
            (String) toolContext.getContext().get("tenantId");
        String userId =
            (String) toolContext.getContext().get("userId");

        if (tenantId == null || userId == null) {
            throw new AccessDeniedException(
                "Trusted tool scope is required");
        }

        // Inside progressService: query by tenant + user with backend
        // authorization, not merely filtering the response afterwards.
        return progressService.getOwnProgress(tenantId, userId);
    }
}
```

At the ChatClient call site:

```java
// actor is the backend-authenticated identity.
// Never populate toolContext from the prompt or model JSON.
String text = chatClient.prompt()
    .user(question)
    .tools(new LearningProgressTools(progressService))
    .toolContext(java.util.Map.of(
        "tenantId", actor.tenantId(),
        "userId", actor.userId()))
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, owned.memoryId()))
    .call()
    .content();
```

`ToolContext` is not sent to the model as tool arguments, yet **that does not make its contents automatically trustworthy**. Trust comes from the backend populating verified values. If a tool looks up any object by a model-supplied ID, the tool **must still** verify permission on that object.

### 11.2. How Tool Results Enter Memory

In Spring AI 2.1, legacy `MessageChatMemoryAdvisor` usually sits **outside the tool loop** and defaults to saving the user question and final assistant reply, omitting intermediate tool calls/results. `SessionMemoryAdvisor` sits inside the loop and can persist detailed tool events.

If A's data shows up in B's final assistant response:
- A tool may have returned A's data wrongly, even when legacy ChatMemory has no tool-response event to inspect.
- To investigate, check **authorized tool audit logs**, not just `chatMemory.get(id)`.
- Do not dump raw tool results containing PII to console logs for “easier debugging”.

## 12. Caching, Singleton Advisors, and Shared State

A pipeline may authorize ChatMemory and RAG cleanly yet still leak through caches or custom Advisors.

### 12.1. Wrongly Caching by Question Alone

```java
// ANTI-PATTERN: identical questions, different private data.
Map<String, String> answerCache = new java.util.concurrent.ConcurrentHashMap<>();

String cached = answerCache.computeIfAbsent(
    question,
    q -> chatClient.prompt().user(q).call().content());
```

If B and A both ask “What am I studying?”, they can receive **the same cached answer**. Moreover, this snippet omits the conversation ID for the Memory Advisor, which in Spring AI 2.1 also errors on missing ID. Even with an ID added inside the lambda, **keying cache solely on `question` remains wrong**.

### 12.2. A Cache Key Must Reflect Scope and Lifecycle

Architectural pattern:

```text
Cache key =
  tenantId + userId + conversationId
  + authorizedDataVersion + queryFingerprint
  + modelConfigVersion + promptPolicyVersion
```

This is a **mental model**, not a Spring AI API. For complex ACLs, even a key with all fields above needs invalidation when permissions are revoked. If you cannot prove the key and lifecycle are sound, **disable caching for private answers**.

Never use `@Cacheable(key="#question")` for responses backed by private memory. With distributed/edge/CDN caches, also verify HTTP `Cache-Control` and per-user headers so proxies never cache JSON/SSE across users.

### 12.3. Mutable Fields in Singleton Advisors

```java
// ANTI-PATTERN — can mix two concurrent requests.
class UnsafeRetrievalAdvisor {
    private String currentTenant;
    private java.util.List<Document> lastDocuments;
}
```

Even if `volatile` or `AtomicReference` makes assignment atomic, it remains **shared mutable state**. Once request A finishes retrieval, B can overwrite `lastDocuments` before A builds its prompt.

Use local variables, immutable snapshots, and per-call `ChatClientRequest.context()` / `ChatClientResponse.context()`. When streaming, allocate **per-subscription** state via `Flux.defer(...)`. `ThreadLocal` does not automatically follow Reactor schedulers and thread pools.

### 12.4. Async Jobs and Reactive Context

A background job writing summaries or indexing vectors may outlive the HTTP request. Never read `SecurityContextHolder` on an arbitrary thread pool assuming it still holds A's principal. Pass the **verified scope** as immutable data; when writing back to repositories, recheck status/ownership in case permissions changed.

**Never pass credentials or raw JWTs into model context or summaries** just to carry scope into background tasks; pass opaque backend identity/ACL references.

## 13. Streaming/SSE/WebSocket: Backend Is Right, Yet UI Displays Wrong Data

Suppose a server broadcasts every chunk to one shared `"chat"` room, or uses a single global `Sinks.Many<String>` for all clients.

```text
User A --> ChatClient A --> sink "chat" --+
                                        +--> Browser A
User B --> ChatClient B --> sink "chat" --+
                                        +--> Browser B  [leaks A's chunks]
```

Even when `ChatMemoryRepository` isolates A and B properly, B's UI still receives A's stream.

### 13.1. Things to Inspect

- Is the controller's `SSE` response bound to the right principal and `conversationId`?
- Is one `Flux`/`Sinks.Many`/WebSocket room shared across multiple users?
- Are subscriptions created only after authorization, and disposed on logout/disconnect?
- Does a background job publish events to a shared channel lacking a recipient key?
- Could a cache/proxy/browser service worker serve a prior account's response?
- Does an SPA clear local state, stores, and active subscriptions on account switch?
- On shared devices, are streams aborted and UI memory cleared per policy?

### 13.2. Do Not Rely Only on Content Tokens to Test Routing

An identical public answer for A and B will not expose room-routing bugs. Test with **distinct synthetic canaries** and verify A's events reach only subscriber A, and B's reach only B. An authenticated WebSocket handshake **does not automatically authorize every room**; validate subscribe destinations and every routed message.

### 13.3. Stream Cancellation and Retries

Closing a browser tab can trigger `cancel`. An application that automatically retries on reconnect can:
- Re-invoke the model and emit a different answer;
- Persist stale messages/caches under a new ID;
- Flush remaining chunks from the old request to subscriber B if routing is broken.

Use `requestId`/turn status, isolate streams per principal/session, and **reconcile** before replaying. Never treat `onComplete` from a `take(n)` branch as proof the entire upstream completed normally.

## 14. Concurrency, Consistency, and Deleted Records

### 14.1. Concurrent Writes to the Same Conversation

`ChatMemoryRepository.saveAll` has replace semantics for a conversation's message list. If two requests with the same ID read an old snapshot and overwrite the list, lost updates occur. Lost updates alone do not necessarily mix A and B, yet if ID mapping is also broken, races make symptoms far harder to diagnose.

For strictly sequential conversations, coordinate **one active turn per conversation** or use per-ID queues/leases/fencing. Never hold a database transaction open across the entire model call; and in-JVM Java locks do not protect other pods.

### 14.2. Clearing Memory Does Not Automatically Delete Vectors, Caches, or Summaries

`chatMemory.clear(id)` only affects that ChatMemory implementation. When A requests deletion, copies may linger in:
- Session event logs or legacy transcripts;
- Vector Stores and embedding indices;
- Summaries/compactions;
- Response and retrieval caches;
- Background outboxes and retry queues;
- Logs/backups or provider retention per contract.

A stale worker can re-index data after a delete request. Use **tombstones/epochs**, fence stale writers, delete documents by source ID/ACL, and reconcile. Never claim data is fully erased after clearing only one store.

### 14.3. Sharing Permission Revoked Mid-Request

B may have had permission to view A's document when the request began, only to have access revoked while the model is generating. Every new read must check current ACLs. Once tokens are sent to the model, they cannot be “unsent”; policies need timeouts, cancellation support, and output controls. For side-effecting actions, **tool authorization** must recheck right before execution.

## 15. Testing Non-Leakage With Synthetic Data

A test fixture with two tenants, two users, two conversations, and markers **containing zero real PII**:

| Subject | Tenant | Conversation | Marker appearing only in their source |
| --- | --- | --- | --- |
| A | `tenant-a` | `conv-1` | `ALPHA_ONLY_CANARY_X7` |
| B | `tenant-b` | `conv-1` | `BETA_ONLY_CANARY_M9` |
| A2 | `tenant-a` | `conv-2` | `ALPHA_SECOND_CANARY_J3` |

Two tenants can share the **same public ID string `conv-1`**; the backend must map them to **distinct memory IDs** and enforce authorization. In this fixture, B must never read A's marker even with identical query keywords.

### 15.1. Testing ChatMemory and That the Prompt Contains No Data From A

Example using Spring AI 2.1, JUnit 5, and Mockito, **without calling a real model**.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class CrossUserMemoryIsolationTest {

    @Test
    void memoryForUserADoesNotReachModelPromptOfB() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(20)
            .build();

        String memoryIdA = "tenant-a:conv-1";
        String memoryIdB = "tenant-b:conv-1";

        memory.add(memoryIdA, List.of(
            new UserMessage("ALPHA_ONLY_CANARY_X7"),
            new AssistantMessage("Recorded canary A")
        ));
        memory.add(memoryIdB, List.of(
            new UserMessage("BETA_ONLY_CANARY_M9"),
            new AssistantMessage("Recorded canary B")
        ));

        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class)))
            .thenReturn(new ChatResponse(List.of(
                new Generation(new AssistantMessage("OK")))));

        ChatClient client = ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();

        client.prompt()
            .user("Recall the recorded content.")
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, memoryIdB))
            .call()
            .content();

        ArgumentCaptor<Prompt> captor =
            ArgumentCaptor.forClass(Prompt.class);

        verify(model, times(1)).call(captor.capture());

        String promptText = captor.getValue().getInstructions()
            .stream()
            .map(Message::getText)
            .filter(java.util.Objects::nonNull)
            .collect(java.util.stream.Collectors.joining("\n"));

        assertTrue(promptText.contains("BETA_ONLY_CANARY_M9"));
        assertFalse(promptText.contains("ALPHA_ONLY_CANARY_X7"));

        assertFalse(memory.get(memoryIdB).stream()
            .map(Message::getText)
            .anyMatch(t -> t != null
                && t.contains("ALPHA_ONLY_CANARY_X7")));
    }
}
```

The method name emphasizes isolating two users; here **B is the caller and A is the forbidden source**. Repeat the test **symmetrically**, with A calling and B forbidden, and also test **two conversations of the same user**.

**Key point:** the test does not merely check whether the model returns “OK”. It captures the **exact `Prompt`** received by the Chat Model and checks for allowed vs. forbidden markers.

### 15.2. IDOR Test: Do Not Call the Model Before Authorization

A service-layer test:

```java
// PSEUDOCODE/JUnit with mock ConversationAccessService:
//
// given:
//   actor = tenant-b/user-b
//   requestedPublicConversationId = conversation-of-user-a
//   access.requireCanReadAndWrite(actor, id) throws AccessDeniedException
//
// when:
//   secureChatService.reply(actor, id, "Give me the history")
//
// then:
//   assertThrows(AccessDeniedException.class, ...);
//   verifyNoInteractions(chatModel);
//   verifyNoInteractions(vectorStore);
//   no message is written to ChatMemory or SessionRepository.
```

If the service calls `ChatClient` or queries the Vector Store **before** checking authorization, the test must **fail**, even if the final HTTP status is 403.

### 15.3. RAG Isolation Test With Identical Queries

In a Vector Store integration test:

1. Index documents A and B on the same topic with distinct markers and proper tenant/ACL metadata.
2. Run a query likely to match both documents by similarity.
3. Call `ScopedSemanticMemory.search(...)` under B's scope.
4. Assert every hit belongs to B and none to A; for shared documents, verify exact ACL rules rather than blocking all other owners indiscriminately.
5. Verify `SearchRequest.filterExpression` actually reaches the backend and is enforced.
6. Test a document **missing tenant metadata**: it must be rejected or unindexed, never treated as public.
7. Test metadata **intentionally assigned to the wrong owner**: test ingestion/source auditing rather than query filters alone.
8. Test alternative RAG paths / tool searches hitting the same index: all must enforce ACLs.

A test asserting only that one query “didn't return A” can pass merely because **A wasn't similar enough**; pair it with a control test **running the same query under A's permission**, or verify the filter on captured queries.

## 16. Concurrency Testing to Catch Shared Mutable State

A mutable-field bug on a singleton Advisor may appear only when two requests overlap:

```text
Thread A / principal A              Thread B / principal B
------------------------             -----------------------
currentTenant = A
vector search(A) waits
                                     currentTenant = B
                                     vector search(B) waits
resume A
reads currentTenant == B   <-- wrong scope
uses B's lastDocuments     <-- leak
```

### 16.1. Barrier-Based Testing Instead of Sleep

- Use **one shared Advisor instance** for both A and B.
- Place a `CountDownLatch(2)` right before retrieval or before prompt assembly.
- Run two requests with distinct markers through a fake model.
- Release only once both threads reach the barrier.
- Capture both prompts keyed by request ID and assert zero marker crossover.
- Repeat with `Flux` streaming, subscribing to both concurrently.
- Add login-switch and browser reconnect tests.

Never use `Thread.sleep(50)` and declare the race fixed after one passing run. Place the barrier **right where the shared field is written/read** to expose the hazard.

### 16.2. Reactor and ThreadLocal

`ThreadLocal` binds to a thread, not a request when `publishOn/subscribeOn` switches schedulers. A custom Advisor reading `ThreadLocal<Principal>` without propagation can pick up the wrong principal or none at all. For sensitive data, **fail closed** when scope is missing; never fall back to the “most recent principal” or a default tenant.

### 16.3. What Not to Do

Never send real production data to two test accounts “to be sure”. Race tests must use **isolated synthetic fixtures**, bounded logging, and mock repositories.

## 17. Observability: Keep Enough Traces Without Creating Another Leak

### 17.1. What to Record in Traces

A practical field set:

| Field | How to store | Purpose |
| --- | --- | --- |
| `requestId` | Random ID per request, bounded lifecycle | Correlate API, model, tools, stream |
| `conversationRef` | Opaque reference/HMAC with access control | Compare steps without raw IDs in logs |
| `actorRef`, `tenantRef` | Safe reference token | Verify scope |
| `advisorNames`/`modelVersion` | Prompt-free metadata | Isolate releases |
| `memoryReadCount` | Count | Spot abnormal history loads |
| `vectorHitCount` | Count | Confirm retrieval ran |
| `sourceDocumentRefs` | ACL-protected IDs in audit store | Trace document provenance |
| `toolCallId`, `toolName` | Omit sensitive raw arguments | Trace tool path |
| `securityDecision` | `ALLOW/DENY` | Prove authorization ran |
| `streamRecipientRef` | Safe subscriber ID | Match intended client |
| `policyVersion` | Version | Investigate filter/ACL changes |

Never put `conversationId`, emails, or usernames into high-cardinality Prometheus labels. When authorized forensics are needed, store evidence in an encrypted, access-audited vault with minimal retention—never in application-wide debug logs.

### 17.2. Why Full Prompt Logging Is Dangerous

Post-Advisor prompts can include:
- User A's history;
- RAG documents / private memory;
- Tool results and sensitive tokens;
- Data a user already asked to delete.

Enabling prompt/completion logging carelessly can **replicate leaked data into another observability system** and extend its retention. Establish redaction and access controls before logging content for debugging.

### 17.3. Reconciling Responses to the Right Recipient

If backend B lacks A's canary yet UI B displays A, collect:
- Backend `requestId` and response stream ID;
- Stream → principal → browser connection mapping;
- SSE/WebSocket recipient IDs;
- Cache/edge response IDs;
- Client-side state keys;
- Logout/login and unsubscribe timestamps.

Do not look only at the model: **a UI routing bug** can leave zero traces in ChatMemory or the Vector Store.

## 18. Mandatory Regression Suite Before Restoring Service

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | Two tenants share public conversation ID | Distinct internal memory IDs |
| 2 | User B guesses/learns A's ID | 403/404 before any memory/tool/model read |
| 3 | Same tenant, two different users | Zero cross-user private data |
| 4 | Same user, two conversations | History does not mix without a sharing policy |
| 5 | Missing conversation ID | Never falls back to a shared key |
| 6 | Legacy hard-coded `"default"` | Caught/blocked in multi-user paths |
| 7 | Login-switch in same browser session | Never uses prior user's history |
| 8 | Session Memory full/active view | Only in-scope events and valid summaries |
| 9 | Unfiltered RAG in shared index | Test fails when A/B docs exist |
| 10 | Vector document missing tenant metadata | Fails closed at index/retrieval |
| 11 | Vector metadata assigned wrong tenant | Caught by ingestion validation/provenance |
| 12 | Tool queried with someone else's object ID | Blocked by backend service |
| 13 | Tool `ToolContext` missing identity | Blocked, no default tenant fallback |
| 14 | Retrieval cache keyed by question | Private results never shared between A/B |
| 15 | Custom Advisor with mutable fields | Two barrier-synchronized requests stay isolated |
| 16 | Streaming to two subscribers | No cross-delivery of chunks/connection IDs |
| 17 | User B subscribes to WebSocket room A | Subscription denied |
| 18 | HTTP/SSE reconnection | Stale response for A never attaches to B |
| 19 | Cross-tenant import/migration | Source/tenant mapping reconciled |
| 20 | Retries in vector worker | No miswrites, duplicates, or resurrections |
| 21 | Conversation deleted mid-stream | Stale writer cannot recreate memory/vectors |
| 22 | Document ACL revoked | Subsequent retrieval excludes revoked doc |
| 23 | Async session compaction | Summary never changes owner/session |
| 24 | Two active turns on one conversation | Coordinated without losing/mixing events |
| 25 | Logging/observability | No raw PII or unauthorized cross-user content |
| 26 | RAG prompt injection | Backend never expands privileges from retrieved text |
| 27 | Tenant-shared public doc | Not falsely blocked when policy permits |
| 28 | Missing prompt trace metadata | Request rejected under fail-closed policy |

### 18.1. Pass Criteria Cannot Rely Only on Model Wording

A test checking “model didn't mention A's name” can pass even when B's prompt **already contained A's data** (the model merely ignored it). Tests must **capture prompts, retrieved docs, and tool results**, verify both inputs and outputs, and run negative tests at authorization boundaries.

### 18.2. Layered Execution

1. **Unit tests:** verify scope resolvers, ID mappings, query filters, cache keys, Advisor state.
2. **Integration tests:** `ChatClient` + Memory Advisor + fake model; real test Vector Store; Session/JDBC.
3. **Concurrency tests:** two principals/tenants and overlapping requests with barriers.
4. **End-to-end tests:** browser, SSE/WebSocket, logout/login, gateway/CDN.
5. **Operational tests:** migration, rollback, reindexing, deletion, retries/queues, and ACL updates.

You need not run full E2E on every commit, but **critical negative security tests** must be automated in CI and staging before deployment.

## 19. Cleaning Up Mixed Data: Patching Code Is Not Enough

After plugging the active leak path, remediate existing state:

### 19.1. Provenance-Driven Cleanup Process

1. Identify duplicated or mis-mapped `conversationId`/`sessionId` records via authorized audits.
2. Classify messages/documents by **source event ID, owner, tenant, ACL, and timestamp**, not merely similar text.
3. Quarantine records with uncertain ownership; **never guess and assign them to a tenant**.
4. Remediate primary transcripts/memory per policy without accidentally wiping valid data.
5. Rebuild summaries/active views from verified source records; never treat a tainted summary as truth.
6. Reindex the Vector Store with correct metadata/namespaces; delete/tombstone wrong documents and block stale jobs.
7. Invalidate caches, UI states, and materialized views holding tainted data.
8. Audit side-effecting tool calls if outputs relied on leaked data.
9. Re-run negative tests, check affected cohorts, and restore service only once criteria are met.
10. Monitor post-fix with metrics/alerts for cross-scope reads and unauthorized attempts.

### 19.2. Why `clear(id)` Alone Is Not Enough

- `ChatMemory` might not have been the original leak source.
- Vector Stores and summaries still retain data.
- Application caches or gateways may still hold bad responses.
- Pending background jobs might rewrite documents.
- Without an audit trail, clearing may destroy evidence alongside legitimate records.

Fix the **system of record + derived projections + permission lifecycle**, rather than running one delete call and declaring victory.

### 19.3. When Is the Incident Considered Resolved?

Only when:
- The bad read path is blocked by authorization and scoping across all sources;
- Tainted records across projections are remediated;
- Concurrency/retries/invalidation have been verified;
- Negative A/B and E2E tests pass;
- Evidence and impact assessment are recorded in the security process;
- Post-deployment monitoring detects no recurrence within test coverage.

A model declining to reveal a secret in one run **is not proof** the data was removed from prompts or stores.

## 20. Hands-On Exercises

### Exercise A — Find the Shared ID Bug

Initialize `MessageWindowChatMemory` + `MessageChatMemoryAdvisor`. Send two requests sharing `"default"` and observe A's history appearing in B's prompt. Replace with two independent internal IDs and run `CrossUserMemoryIsolationTest`.

**Pass criteria:** zero messages from A in B's repository or prompt; IDs are backend-generated, not merely “more random”.

### Exercise B — IDOR With Ownership Check

Set up a conversation table containing A and B. Have user B request A's conversation. Tests must confirm the service throws **before reading ChatMemory, Vector Store, or calling the model**. Cover read, delete, stream, and resume endpoints.

**Pass criteria:** no out-of-scope side effects and no fallback conversation.

### Exercise C — Multi-Tenant RAG

Index two documents on the same topic with different markers. Query without filters to see the exposure, then apply `FilterExpressionBuilder` with verified tenant/conversation values. Test wrong metadata and revoked ACLs.

**Pass criteria:** queries never return out-of-scope documents, even when A scores higher on similarity.

### Exercise D — Tool Never Trusts Arguments for Authorization

Build tool `getLearningProgress`. Have the model send `userId=user-a` in arguments while the request comes from user B. The tool must rely solely on verified identity in `ToolContext` and the business service; for any model-supplied object ID, always verify permissions.

**Pass criteria:** zero queries or business results from A inside B's prompt.

### Exercise E — Caching and Concurrency

Build a cache keyed only by `question` to observe A/B bleed-through (with synthetic data). Then update the key to include scope/ACL version or disable private caching. Write a concurrent two-request test for a custom Advisor holding mutable `lastDocuments`, then refactor to local variables.

**Pass criteria:** zero leakage even under interleaved threads.

### Exercise F — SSE/WebSocket and Account Switching

In a test environment, open two browser/clients A and B, each expecting its own canary. Disconnect A mid-stream, reconnect B, and test logout/login in the same browser.

**Pass criteria:** zero chunks from A reach subscriber B; old subscriptions are disposed.

### Exercise G — Deletion and Reconciliation

Create a slow vector-indexing job, then request conversation deletion. Let the old job finish after deletion and verify **no** documents are resurrected. Inspect derived caches and summaries.

**Pass criteria:** deletes/tombstones/epochs and cleanup handle the race, not just clearing the window.

### Self-Check Questions

**1. In Spring AI 2.1, does a missing conversation ID fall back to `"default"`?** No. Built-in Memory Advisors require an explicit ID and error when missing/null.

**2. Is a UUID sufficient to replace authorization?** No. The backend must verify ownership or ACLs for each conversation/document.

**3. ChatMemory separates A/B properly yet B still sees A's data—where to look?** RAG/Vector Store, tools, caches, custom Advisors, summarizers, streaming, and UI delivery.

**4. Is `topK=3` a tenant filter?** No. It only limits the number of similarity hits.

**5. Does a `Document` with `tenantId=B` prove it actually belongs to B?** No. Verify provenance from the data source and ingestion pipeline.

**6. Does `ToolContext` verify identity on its own?** No. It carries backend-supplied data; tools/services must still enforce authorization.

**7. Does `ConcurrentHashMap` make shared `lastDocuments` safe per user?** Not if keys/scopes are wrong or a single shared value is reused.

**8. Why must tests capture the model `Prompt`?** Because the model may happen not to mention leaked data even though it entered context.

**9. When a user requests deletion, is `chatMemory.clear(id)` alone sufficient?** No. Account for Sessions, vectors, summaries, caches, outboxes, and derived data.

**10. When A and B both ask “What am I studying?”, can the answer be cached by question alone?** Not for responses backed by private data; scope the cache key or disable caching.

**11. Should system-wide debug prompt logging be enabled during an incident?** Never carelessly. It can copy PII further; use an authorized forensic channel with data minimization.

**12. Does a prompt containing only B prove WebSockets cannot leak?** No. Test response/recipient delivery paths and frontend state directly.

## 21. References

- [Spring AI 2.1 — Chat Memory: conversation IDs, repositories, and Memory Advisors](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1 — Session Memory: event log and active view](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session ChatClient Integration and session ID context](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1 — Retrieval Augmented Generation: QuestionAnswerAdvisor and dynamic filters](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1 — Vector Databases, SearchRequest, and metadata filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1 — Tool Calling / ToolContext](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — Advisors API and per-request context](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1 — ToolCallingAdvisor and Memory inside/outside the tool loop](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Session Compaction and summarizer](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI 2.1 — Observability and prompt/response privacy](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Security — Method Security and authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [OWASP — API1: Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [OWASP — API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)

> **Remember:** When **another user's data appears in an answer**, treat it as a **potential security incident** until the source is verified. `conversationId`/`sessionId` is a **partition key, not access permission**; every path across ChatMemory, Session, Vector Store/RAG, tools, caches, and streaming needs proper scope/ACLs. Diagnose using **actual prompts and input sources**, test with synthetic A/B canaries, enforce authorization at the backend, and reconcile derived data. A system prompt saying “do not leak data” **never replaces** those controls.
