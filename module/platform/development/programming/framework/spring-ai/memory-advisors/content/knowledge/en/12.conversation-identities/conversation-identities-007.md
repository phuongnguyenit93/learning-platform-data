# Starting a New Conversation, Resuming an Old One, and Resetting Memory

In a chatbot application, the three actions **"New chat,"** **"Continue conversation,"** and **"Clear memory"** appear to be UI features. Yet in Spring AI, they determine **which identifier is used to read, append, or delete messages** in `ChatMemory` and `ChatMemoryRepository`. Choosing the wrong identifier can cause the assistant to lose context, mix histories from two conversations, or leak another user's information.

This lesson belongs to the **Conversation Identities** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. We will manage the `conversationId` lifecycle, pass the ID via `MessageChatMemoryAdvisor` attached to `ChatClient`, invoke `ChatMemory.clear` when resetting memory, compare the approach with Spring AI 2.1's `Session Memory`, and extend into semantic memory (`VectorStore`), privacy, cost, and consistency.

**After this lesson, you will be able to:**

- Generate a safe, unique new conversation identifier for each conversation.
- Resume the right history by reusing an ID whose ownership has been verified by the server.
- Distinguish **creating a new conversation**, **clearing memory for an old ID**, **deleting business history**, and **erasing long-term data**.
- Avoid bugs related to multiple tabs, multiple devices, parallel requests, retries, and unintended memory resurrection.
- Know the difference between `ChatMemory.clear(id)` and `SessionService.delete(id)` when upgrading to Spring AI 2.1.

> **Version scope:** primary examples use `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` in Spring AI 1.x/2.0 projects or 2.1 projects still using classic APIs. Starting in **Spring AI 2.1.0**, the Chat Memory API group is **deprecated**, scheduled for removal in 3.0.0; Spring AI docs recommend **Session Memory** for new projects. The final section covers creating, looking up, and deleting sessions using the replacement API.

## 1. What Is a Conversation ID, and What Is It Not?

In `ChatMemory`, every operation is keyed by a `conversationId` string:

| Call | Meaning |
| --- | --- |
| `memory.add(id, message)` | Appends one message to memory for `id`. |
| `memory.add(id, messages)` | Appends a list of messages to memory for `id`. |
| `memory.get(id)` | Retrieves the messages **currently retained** in memory for `id`. |
| `memory.clear(id)` | Deletes the memory bound to `id` in the backing repository. |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | Tells the memory Advisor which `id` to use for the current request. |

`conversationId` is a **context partitioning key**, not a natural-language instruction for the LLM. Typing "this is conversation 123" inside a `UserMessage` does **not** replace passing the ID via Advisor context.

`conversationId` is also **not authentication proof**: knowing an ID does not grant permission to read its history. Authentication and ownership verification must occur **before** calling `ChatClient` or `ChatMemory`.

### Distinguishing Four Common Identifiers

| Identifier | What Does It Identify? | Can It Be Reused as `conversationId`? |
| --- | --- | --- |
| `userId` / principal | Identity of a logged-in account. | **Should not** be used alone if the user has multiple conversations. |
| `tenantId` | Organization/customer scope in a multi-tenant app. | No. Must identify both user and conversation. |
| `httpSessionId` | A login/web session. | Only if business rules strictly require one conversation per HTTP session; usually unsuitable for multiple tabs/devices. |
| `conversationId` | One continuous conversation thread and its memory store. | This is the direct key for Chat Memory. |

Example of one user with two topics:

```text
tenant-A / user-42
 ├─ conversation-7   → learning MessageChatMemoryAdvisor
 └─ conversation-8   → asking about Vector Store

tenant-A / user-99
 └─ conversation-9   → another user's private topic
```

Intentionally reusing `conversationId = user-42` for both topics mixes two message threads even though both belong to one person. Using a constant like `"default"` across all users poses an even greater leak risk.

### Rules for Choosing IDs

Prefer generating IDs **on the backend** with unguessable values such as `UUID.randomUUID().toString()`, and persist the `(tenantId, userId, conversationId)` mapping in a business database. UUIDs reduce collision risk, yet **do not protect data on their own**: the application must still verify permissions before every operation.

Some storage schemas enforce ID length limits (for instance, JDBC's `SPRING_AI_CHAT_MEMORY` table typically uses `VARCHAR(36)`). If you want a long composite string like `tenant:user:conversation`, verify the corresponding schema, indexes, and column lengths. It is usually simpler to use a compact UUID as the memory ID and store tenant/owner in a separate access-control table.

## 2. Three Actions, Three Distinct Semantics

| UI Action | Identifier Behavior | Memory Behavior |
| --- | --- | --- |
| **New chat** | Server generates a **new** `conversationId`; links it to the current user. | Memory store for the new ID starts empty. **Does not delete** data for the old ID. |
| **Resume old chat** | Reselects **the exact old ID** after checking permissions and status. | Advisor calls `get(id)` and injects history remaining in the window. |
| **Reset memory on same ID** | Keeps `id` and calls `clear(id)`. | Memory for that ID is deleted from `ChatMemoryRepository`; subsequent requests with the same ID build fresh history. |
| **Start completely fresh and lock old ID** | Closes/disables the old ID; creates another ID. | Optionally `clear(oldId)` per policy; requests to the old ID are rejected, preventing history regeneration. |
| **Delete data for privacy compliance** | Identifies all records/services tied to the user and conversation. | Purges all required stores: chat memory, full history, embeddings, caches, and backups per policy. |

**Key point:** **New chat ≠ delete old chat**, and **`ChatMemory.clear` ≠ erase all data derived from the conversation**. A system may issue a new ID while still allowing users to resume old IDs from the conversation list, or clear old memory while business/audit records remain.

State example when the user clicks "New chat":

```text
Before:
  activeConversationId = C1
  memory[C1] = [U1, A1, U2, A2]

After:
  activeConversationId = C2   (newly created)
  memory[C2] = []
  memory[C1] = [U1, A1, U2, A2]   (does not vanish automatically)
```

When the user selects C1 again, they can continue with the exact history preserved there. If the product forbids returning to C1, the backend must enforce an explicit close/delete policy rather than merely hiding the tab in the frontend.

## 3. Conversation Lifecycle from Backend to `ChatClient`

A controlled flow comprises **generate ID → save owner → verify permissions → call `ChatClient` → save memory → resume or reset**.

```mermaid
flowchart TD
    S["Authenticated user"] --> N{"Action"}
    N -- "New chat" --> C["Generate new UUID on backend"]
    C --> O["Save owner/tenant and ACTIVE status"]
    O --> K["Return conversationId to client"]
    N -- "Resume" --> Q["Receive selected conversationId"]
    K --> Q
    Q --> A["Verify conversation permissions and status"]
    A --> M["ChatClient + MessageChatMemoryAdvisor"]
    M --> R[("ChatMemoryRepository[id]")]
    R --> M
    N -- "Reset" --> D["Verify permissions + block in-flight writes"]
    D --> E{"Reset strategy"}
    E -- "Keep ID" --> F["memory.clear(id)"]
    E -- "Retire old ID" --> X["Close old ID, generate new ID"]
    F --> Q
    X --> K
```

This is a **recommended architecture diagram**, not a workflow auto-generated by Spring AI when adding the dependency. Spring AI manages message memory; **the application** must build its own conversation registry, chat list, statuses, and authorization.

### A Business-Layer Conversation Mapping Table

You can structure a metadata table (illustrative SQL, not a built-in Spring AI schema):

```sql
CREATE TABLE app_conversations (
    conversation_id VARCHAR(36) PRIMARY KEY,
    tenant_id       VARCHAR(64) NOT NULL,
    owner_user_id   VARCHAR(64) NOT NULL,
    status          VARCHAR(12) NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    closed_at       TIMESTAMP NULL,
    CHECK (status IN ('ACTIVE', 'CLOSED', 'DELETED'))
);

CREATE INDEX app_conversations_owner_idx
    ON app_conversations (tenant_id, owner_user_id, updated_at);
```

This table manages **identity and lifecycle**, while `ChatMemoryRepository` continues storing messages by `conversationId`. This separation lets you define distinct policies for listing, authorization, archiving, and memory deletion. With NoSQL, the same owner/status principles apply, just with a different data representation.

## 4. Configuring `ChatMemory` and `MessageChatMemoryAdvisor`

For the `ChatMemory` example, create a shared bean so requests with the same ID hit the same repository. Never instantiate a new `InMemoryChatMemoryRepository` inside each HTTP request handler method, or data will vanish on the next request.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient conversationClient(ChatClient.Builder builder,
                                  ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Assume the application has the matching Spring AI dependencies and a configured `ChatMemoryRepository` bean. Local examples can use `InMemoryChatMemoryRepository`; staging/production normally require JDBC, MongoDB, or a chosen durable backend with appropriate backups, retention, ACLs, and schemas.

**Important:** `MessageWindowChatMemory.maxMessages(12)` retains roughly up to 12 **`Message` objects** per window policy, not 12 turns or 12 tokens. If a conversation spans 100 turns, `ChatMemory.get(id)` typically does **not** return all 100 turns. Resuming an old chat can only rely on messages still retained in memory, unless the application maintains a supplementary history/summarization store.

## 5. Starting a New Conversation: Issue IDs Server-Side, Never From User Input

When a user clicks "New conversation," the backend should generate an ID first and attach it to a record owned by the right user/tenant. Accept chat writes under that ID only after the record exists.

Java example illustrating the service layer:

```java
import java.util.UUID;

// ConversationRegistry is an APPLICATION interface; Spring AI does not provide it.
public interface ConversationRegistry {
    void create(String tenantId, String ownerId, String conversationId);
    void requireActiveOwned(String tenantId, String ownerId,
                            String conversationId);
    void close(String tenantId, String ownerId, String conversationId);
}

public final class ConversationLifecycleService {
    private final ConversationRegistry registry;

    public ConversationLifecycleService(ConversationRegistry registry) {
        this.registry = registry;
    }

    public String startNew(String tenantId, String ownerId) {
        String conversationId = UUID.randomUUID().toString();
        registry.create(tenantId, ownerId, conversationId);
        return conversationId;
    }
}
```

**Code note:** this sketches two types; in a Java project, place them in separate `.java` files or adjust visibility to satisfy Java compilation rules. `ConversationRegistry` is an application-authored abstraction implementable with Spring Data JDBC/JPA/NoSQL; `ChatMemoryRepository` does not manage ownership itself.

### Why Not Accept an Arbitrary ID From the Frontend for a New Chat?

If a controller blindly accepts `request.getConversationId()` to start a new chat without checking, a user could deliberately pick someone else's ID or a closed ID. Even when clients generate UUIDs, the server must still verify uniqueness, permissions, and state.

A clean workflow:

1. Authenticate user and tenant in the middleware/security layer.
2. Generate the ID on the server and persist the ownership mapping in the registry.
3. Return the ID to the client for subsequent turns.
4. On every question, the client sends the ID **as a lookup key**, not as proof of permission.
5. The backend verifies permissions against the registry before accessing memory with that ID.

Do not attach the same conversation ID to every browser tab if your product treats each tab as an independent conversation. Conversely, if multiple tabs intentionally view one conversation, design synchronization and update ordering.

## 6. Sending the First Turn and Continuing with the Same `conversationId`

With a `ChatClient` configured with `MessageChatMemoryAdvisor`, the straightforward interaction pattern passes `conversationId` via Advisor context **on every call**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public final class ConversationChatService {

    private final ChatClient client;
    private final ConversationRegistry registry;

    public ConversationChatService(ChatClient client,
                                   ConversationRegistry registry) {
        this.client = client;
        this.registry = registry;
    }

    public String ask(String tenantId, String ownerId,
                      String requestedConversationId, String userText) {

        // Read/check business metadata before the memory Advisor runs.
        registry.requireActiveOwned(
                tenantId, ownerId, requestedConversationId);

        return client.prompt()
                .user(userText)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        requestedConversationId))
                .call()
                .content();
    }
}
```

Assume `client` uses the `MessageChatMemoryAdvisor` bean from earlier. The Advisor flow typically:

- Extracts the ID from context.
- Calls `chatMemory.get(id)` to place active history into the prompt.
- Invokes the model for the current request.
- Saves the new user message and assistant reply per the Advisor's mechanism.

**Do not call `chatMemory.add(id, new UserMessage(userText))` a second time in your controller** when the Advisor handles that turn, or duplicate messages will be recorded. Manual `add`/`get` calls are only needed when using `ChatModel` directly without a `ChatClient` Advisor.

### Two-Turn Example

```java
String id = lifecycleService.startNew("tenant-A", "user-42");

// Turn 1: fresh memory has no history yet.
String a1 = chatService.ask(
        "tenant-A", "user-42", id,
        "I am learning Spring AI ChatMemory.");

// Turn 2: same ID => retrieves history from turn 1.
String a2 = chatService.ask(
        "tenant-A", "user-42", id,
        "Give a Java example for the topic we just discussed.");
```

If you create a new `id2 = lifecycleService.startNew(...)` and ask the same follow-up, it is a **different conversation** and will not automatically know "the topic we just discussed." To share long-term facts across conversations, use a controlled retrieval mechanism (such as a Vector Store) rather than reusing a single ID intentionally.

### Do You Need to Issue a New ID on Every Request?

**No**, not for the same conversation. An ID is generated once at chat creation and then **passed back** on every subsequent call. However, reusing an ID never lets the server skip owner/status checks: each incoming request might come from a different token, device, or tampered client.

In current Spring AI docs, memory Advisors require an explicit conversation ID. Omitting `ChatMemory.CONVERSATION_ID` or passing `null` causes the Advisor to throw an error. `DEFAULT_CONVERSATION_ID` and pinning an ID on the advisor builder are no longer supported in newer releases.

## 7. Resuming an Old Conversation After a Restart

Whether "resuming" works depends on **where state is stored**:

| Backend / Policy | After Application Restart | What May Still Remain |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Data in RAM is lost. | Conversation metadata (if persisted separately) may remain, yet `get(id)` returns empty. |
| Persistent JDBC/MongoDB/Redis/Neo4j/Cassandra | Data can be read back if the repository connects to the same store. | **Messages within the memory window**, not necessarily the full history. |
| Store with expired TTL | Messages may have been purged by the backend. | The ID still exists in the registry, though remembered history is gone. |
| Dedicated business history store | Depends on storage/retention strategy. | Full transcript may exist, allowing explicit context reconstruction when appropriate. |
| Session Memory 2.1 with persistent repository | Session event log can survive restarts. | Active view and event history can be loaded per session design. |

**Having an old conversation ID does not guarantee the LLM still has full context.** A UI might display 100 exchanges from a business history store while the memory Advisor holds only the last 12 messages. To keep important parts of long histories accessible to the chatbot, summarize, select relevant segments, or use permission-scoped semantic memory.

Never instantiate a new `InMemoryChatMemoryRepository` per request and expect subsequent requests to remember; the repository must outlive individual requests or use a shared backend. In multi-node deployments, per-node in-memory repositories do not share history; requests routed to another node will "forget" content despite the right ID.

## 8. Resetting Memory with `ChatMemory.clear(id)`

When a product offers **"Clear this conversation's memory,"** `ChatMemory` supports:

```java
import org.springframework.ai.chat.memory.ChatMemory;

public final class ConversationMemoryResetService {

    private final ChatMemory memory;
    private final ConversationRegistry registry;

    public ConversationMemoryResetService(ChatMemory memory,
                                          ConversationRegistry registry) {
        this.memory = memory;
        this.registry = registry;
    }

    public void resetMemory(String tenantId, String ownerId,
                            String conversationId) {
        registry.requireActiveOwned(tenantId, ownerId, conversationId);
        memory.clear(conversationId);
    }
}
```

`memory.clear(conversationId)` deletes messages managed by the memory repository for that ID. Once complete (with no concurrent writes in flight), `memory.get(conversationId)` is expected to be empty. New requests with **the same ID** begin building fresh memory from that turn onward.

```text
Before clear:
  id = C1
  memory.get(C1) → [U1, A1, U2, A2]

After clear:
  id = C1
  memory.get(C1) → []

After asking U3 via ChatClient + memory Advisor:
  id = C1
  memory.get(C1) → [U3, A3]    (illustrating one completed turn)
```

### When to Keep the ID vs. Issue a New ID?

- **Keep ID and clear:** fits when business rules consider it **the same conversation** with the model's active context wiped. UI history and metadata may remain tied to the old ID; clearly inform users what data remains.
- **Issue a new ID:** fits a **"New conversation"** button, separating topics and avoiding overwriting prior conversation memory. By default **does not delete** C1.
- **Close old ID, clear memory, issue new ID:** fits when the user clicks **"Start completely over"** and the product must block writes to the old ID. Synchronize both registry and memory.
- **Personal data erasure:** must go beyond `clear`, purging every store holding related copies.

### What Does `clear` Not Delete?

`clear` does not automatically delete:

1. The application's conversation metadata table.
2. A **full chat history** store maintained separately by the application.
3. Long-term facts/embeddings written to `VectorStore` or a semantic-memory pipeline.
4. HTTP sessions, login cookies, downloaded files, external caches, or responses already rendered on clients.
5. Logs, traces, snapshots, backups, or data retained by model providers under their own policies.
6. Access permissions to the conversation if the registry still marks it `ACTIVE`.

Accordingly, never label a button "Permanently delete all my data" if the backend only calls `ChatMemory.clear`.

## 9. Preventing "Resurrection" by In-Flight Requests on Reset

This is a subtle production bug. Suppose a `ChatClient` call is in progress when the user clicks reset before the model finishes replying:

```mermaid
sequenceDiagram
    participant UI as Client
    participant API as Backend
    participant LLM as Model
    participant Mem as ChatMemoryRepository
    UI->>API: Send U2 on conversation C1
    API->>LLM: Prompt with C1 history
    UI->>API: Reset C1
    API->>Mem: clear(C1)
    Mem-->>API: Cleared
    LLM-->>API: Assistant A2 arrives late
    API->>Mem: Advisor writes A2/U2 back into C1
    Note over Mem: Memory may contain stale data again!
```

`ChatMemory.clear` **does not automatically cancel** in-flight model requests and cannot prevent an Advisor from writing after `clear`. Even when `clear` succeeds, old history can reappear if an earlier request commits afterward.

Handling strategies ordered by complexity:

1. **Simplest:** for a hard reset, **close the old ID** in the registry and generate **a new ID**. The server rejects new requests to the old ID and never reuses it for the new conversation.
2. **High-consistency requirement:** track conversation version/generation, per-ID mutex/queue, or in-flight state; upon reset, discard commits from older generations, or cancel/drain active turns under explicit rules.
3. **Resetting on the same ID:** coordinate `clear` with all active requests for that ID. Locking solely around `clear` is insufficient if an Advisor writes after the lock releases.

**Distinguish blocking new requests from blocking late writes:** simply marking C1 `CLOSED` in the registry is **not enough** to stop an already-authorized Advisor from completing its repository write. True "non-resurrection" requires controlling the commit point or isolating memory namespaces by generation/new ID while cleaning up old-ID data per policy. That is an application coordination problem; no simple flag in `ChatMemory.clear` solves it automatically.

If a stale model response still arrives after a reset, the frontend should use a request/generation ID so it **never renders it as a reply to the new conversation**.

## 10. Clean HTTP API and UX Design

An illustrative REST API (not endpoints built into Spring AI):

| Endpoint | Behavior | Required Checks |
| --- | --- | --- |
| `POST /api/conversations` | Create new ID, persist owner, return metadata. | Authenticated user/tenant, conversation quota. |
| `GET /api/conversations` | List user's conversations. | Tenant/user authorization, pagination. |
| `POST /api/conversations/{id}/messages` | Continue sending messages to existing ID. | ID is `ACTIVE` and owned by user; content limits, rate limits. |
| `POST /api/conversations/{id}/reset-memory` | `ChatMemory.clear(id)` if product permits same-ID reset. | Permissions, in-flight coordination, clear deletion scope. |
| `POST /api/conversations/{id}/restart` | Close old ID, create new ID, switch client to new ID. | Permissions, state, race conditions, old data deletion policy. |
| `DELETE /api/conversations/{id}` | Delete/close conversation per business policy. | Permissions, required audit, cleanup across all related stores. |

Depending on product needs, endpoints may have different names, yet **semantics must stay consistent**. In particular, `DELETE` should never remove only the registry record while leaving actual memory accessible.

A conversation creation response might look like:

```json
{
  "conversationId": "8f0a3b8c-73d5-43ec-900c-9cf3abfa2339",
  "status": "ACTIVE"
}
```

The frontend holds the ID in the active chat window's state; when the user selects another conversation, it swaps the ID. Storing the ID in the URL or local storage is a UX choice and **grants no access rights** to anyone who does not own it. If the ID appears in URLs, account for leaks via referrers, analytics, and web logs; never place sensitive conversation content in URLs.

### Naming Buttons Accurately for Their Deletion Scope

| Button Label | Reasonable Expectation | What Backend Should Do |
| --- | --- | --- |
| "New chat" | Open an empty conversation while keeping access to old ones. | Create new ID; **do not clear old ID**. |
| "Reset AI context" | Model stops using prior turns in the current conversation. | Clear memory for the ID; coordinate in-flight requests or bump generation. |
| "Delete conversation" | Conversation is no longer accessible from the account; data handled per policy. | Close/revoke ID and purge memory, history, and related stores. |
| "Delete all personal data" | Multi-scope privacy request, potentially subject to legal requirements. | Verified erasure workflow, not merely `ChatMemory.clear`. |

## 11. Distinguishing Chat Memory, Chat History, and Semantic Memory

`MessageWindowChatMemory` retains only a window of messages for **recent** context. Spring AI emphasizes that `ChatMemory` differs from **chat history**—the full conversation record used for display or auditing.

A complete system may maintain three independent stores:

```mermaid
flowchart LR
    UI["Chat UI"] --> B["Conversation Service / ACL"]
    B --> CM["ChatMemory (window)"]
    B --> CH["Chat History (business store)"]
    B --> VS["Semantic Memory / VectorStore"]
    CM --> L["ChatClient + Memory Advisor"]
    VS --> L
    CH --> UI
```

| Store | Linking Key | Used When Resuming | On Reset/Delete |
| --- | --- | --- | --- |
| `ChatMemoryRepository` | `conversationId`. | Fetches messages remaining in the window; Advisor adds them to the prompt. | `ChatMemory.clear(id)` clears current memory portion. |
| Business history store | `tenantId` + `userId` + `conversationId` and message ID. | Displays transcript; may rebuild/summarize per policy. | Requires explicit delete or hide/retention handling. |
| `VectorStore` / long-term memory | User/tenant, source, document ID, metadata. | Retrieves cross-session facts/preferences via semantic search. | Delete by document/source/user and update embeddings/indexes separately. |

**Starting a new conversation** does not necessarily mean forgetting previously confirmed preferences. If the assistant uses long-term memory to recall "the user prefers Java examples," it can still retrieve that fact in a new chat **if the user permitted it**. Clearly explain the difference between "new conversation" and "stop using remembered personal data."

**RAG never relies on `conversationId` as its sole authorization mechanism.** When semantic data is shared across conversations, `VectorStore` queries need metadata/ACL filters scoped by tenant, user, or authorized documents; filters must originate from the authenticated identity, not from LLM-interpreted prompts.

## 12. Privacy, Cost, and Consistency

### 12.1. Ownership Before Every Operation

At minimum, the application must ensure:

- Only authenticated users see their own conversation list.
- Before `ask`, `get`, `clear`, or `delete`, the server checks `tenantId`, `ownerUserId`, and `status`.
- Closed, deleted, or third-party IDs are never accepted in new requests.
- History and Vector Store queries share the same authorization rigor; do not protect `ChatMemory` alone.
- The backend never injects messages from user B's conversation into a prompt for user A.

In public REST APIs, returning 404 can hide whether an unauthorized ID exists; choose rules per your security design. **Never expose raw exceptions or full memory payloads in error responses or logs.**

### 12.2. Cost and Quotas

Every continuation under the same ID lets `MessageChatMemoryAdvisor` prepend older messages to the prompt, increasing token usage and latency. Starting a new chat typically produces smaller context, though it does not bypass other contributors like system prompts, RAG, or tool outputs.

`maxMessages` caps the number of **message objects**, not tokens. A single very long turn can still exceed the model's context window. For long-lived conversations, consider summarization, compaction, input length limits, and per-user concurrent conversation quotas.

ID management also enables per-user/per-conversation rate limits, capping concurrent in-flight turns, and detecting abnormal retry loops.

### 12.3. Consistency Across Multiple Tabs and Nodes

`ChatMemory.add` typically reads history, appends messages, trims the window, and writes back. Two concurrent requests for **the same ID** risk overwriting each other or scrambling turn order if the storage layer lacks synchronization.

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Two tabs send questions to C1 simultaneously. | Scrambled turn order or lost updates. | Queue/serialize per conversation; optimistic versioning or transactions where appropriate. |
| Reset happens while the model has not replied yet. | Stale data written back to memory after `clear`. | Close old ID, use new ID/generation; control in-flight turns and commits. |
| Multi-instance deployment with separate RAM stores. | Routing to another node yields empty memory. | Choose a shared persistent repository; test restarts and node failover. |
| Client retries after timeout. | The same user message gets recorded twice. | Per-request/message idempotency key; deduplicate completed requests. |
| Backend clears memory while cache remains warm. | User sees or model consumes stale data. | Synchronize cache invalidation to avoid exposing stale content. |

**A stable ID solves only identification**; it does not solve concurrency, ordering, or idempotency. Those policies belong to application architecture and repository capabilities.

## 13. Session Memory 2.1: Starting, Resuming, and Deleting Sessions

Spring AI **2.1.0** introduces `SessionService` and `SessionAdvisors` as the successor to the classic `ChatMemory` approach. `SessionRepository` maintains an **append-only event log**, while prompts consume an *active view* of that log; compaction updates the view without deleting underlying events.

### 13.1. Using `SessionAdvisors` in `ChatClient`

Session Memory example assuming the application configured `SessionService` with an appropriate repository:

```java
ChatClient sessionClient = ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();

String answer = sessionClient.prompt()
        .user("I want to learn Spring AI Session Memory.")
        .advisors(SessionAdvisors.session(ownedSessionId))
        .call()
        .content();
```

`ownedSessionId` must belong to the server-authenticated user. Per the 2.1 docs, **if the session ID does not yet exist, the first use may create a new session automatically**; requests must still always supply an ID, with no default ID to prevent mixing users' conversations.

### 13.2. Creating and Inspecting Sessions via `SessionService`

When creating a session **explicitly** before the first chat turn and attaching owner metadata:

```java
import java.time.Duration;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.Session;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.SessionAttributes;

// sessionService is an application-configured bean.
// The API generates a random ID when none is specified.
Session session = sessionService.create(
        CreateSessionRequest.builder()
                .timeToLive(Duration.ofDays(7))
                .metadata(SessionAttributes.PRINCIPAL_NAME, authenticatedUserId)
                .build()
);

String newSessionId = session.id();
```

**Verify dependencies and accessors** against the exact Spring AI artifact in your build: `SessionAttributes.PRINCIPAL_NAME` belongs to `org.springframework.ai.session.SessionAttributes`, which is **distinct from** Spring MVC's `@SessionAttributes` annotation and is not a Spring Session class. `Session.id()` returns the identifier. This snippet illustrates `CreateSessionRequest` usage and does not substitute for project build verification.

A session can be retrieved via `sessionService.findById(id)`. A principal's sessions can be queried via `findByMetadata` on an indexed principal key, though **listing does not replace per-operation permission checks**. For multi-tenant domains, you still need an application-side registry/ACL just as with `ChatMemory`.

### 13.3. Deleting Sessions vs. Clearing Active Views

`SessionService.delete(id)` deletes **the session and its events** from the session repository. This is stronger than merely excluding older turns from prompts via compaction:

```java
// Execute only after verifying the current user owns this session.
sessionService.delete(ownedSessionId);
```

**Do not confuse** `getActiveMessages(id)` with `getMessages(id)`:

| Session API | Meaning |
| --- | --- |
| `getActiveMessages(id)` | Messages belonging to the active view currently used as model context. |
| `getMessages(id)` | Messages across the entire event log, including those outside the active view. |
| `compact(id, ...)` | Establishes a new view boundary; does not delete older events. |
| `delete(id)` | Deletes the session and event log from the repository. |
| `deleteExpiredSessions(before)` | Deletes sessions expired before the given timestamp; must be invoked by a job rather than running automatically on TTL alone. |

**Important:** because `SessionAdvisors` can auto-create a session for an ID not found on a call, deleting a session and then continuing to call `ChatClient` with **the old ID** can recreate the session. Just like with `ChatMemory`, close/revoke the ID at the application layer and forbid reuse when permanent deletion or a full restart is required.

### 13.4. Session ID and TTL

A `Session` may hold `id`, `createdAt`, `expiresAt`, and metadata. Session creation typically applies a default TTL if omitted. Do not equate `expiresAt` with immediate data erasure: Spring AI documentation notes that `deleteExpiredSessions(...)` must be called by an appropriate job/scheduler.

If a conversation has expired per application policy, do not allow clients to continue merely because they still hold the ID; the server must check expiration/status and require creating a new session when needed.

### Upgrade Mapping Table

| Classic Chat Memory Approach | Session Memory 2.1 Approach |
| --- | --- |
| Issue ID in application; pass `ChatMemory.CONVERSATION_ID`. | Issue/resolve session; pass `SessionAdvisors.session(id)` or `MemoryAdvisor.CONVERSATION_ID` context. |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` (portion used for prompts). |
| `chatMemory.add(id, message)` | `sessionService.appendMessage(id, message)` once session exists. |
| `chatMemory.clear(id)` | `sessionService.delete(id)` when deleting session/event log. |
| `MessageWindowChatMemory.maxMessages` | Event filter/window/compaction by turn or token count. |
| `ChatMemoryRepository` (may be JDBC/NoSQL). | `SessionRepository` (JDBC built-in in 2.1; other options vary by version). |

**Never assume** `SessionRepository` automatically reads `ChatMemoryRepository` tables/schemas. When upgrading applications with existing data to retain, plan migrations, permissions, and new history handling explicitly. In addition, `VectorStoreChatMemoryAdvisor` retains its own lifecycle and is not automatically replaced simply by adopting Session Memory.

## 14. Hands-On Lab: Creating, Resuming, Resetting, and Testing Permissions

### Setup

Build a demo app with `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and a test repository. Use test data; to avoid calling paid AI services, use a mock/fake `ChatModel` to inspect prompts and call counts. Tests operating directly on `ChatMemory.get`/`clear` require no API key.

### Scenario A: New Chat and Resume

1. Simulate login as `tenant-A/user-42`. Generate `C1` via backend UUID and save the owner mapping.
2. Invoke two turns with ID `C1`; confirm turn two sees context from turn one.
3. Create a new `C2` also owned by `user-42`. Send a question on `C2` and confirm no messages from `C1` appear in `C2`'s memory.
4. Reselect `C1` from the list, send another turn, and verify memory still reads `C1`.
5. Create `C3` owned by `user-99`; have `user-42` attempt to access `C3` and verify the registry rejects it **before `ChatClient`**.

### Scenario B: Clearing Memory and Restarting

1. Inspect `memory.get(C1)` to see the current message count.
2. Call `memory.clear(C1)` after ownership verification; confirm `memory.get(C1)` is empty when no writes are in flight.
3. Send a new request with ID `C1`; verify only new messages appear.
4. Create a new `C4`, close `C1`, and try sending to `C1`; the backend must reject it when the "restart" policy forbids reuse.
5. Confirm `memory.get(C2)` is unaffected by clearing `C1`.

### Scenario C: Persistence and Contention

1. Run with an in-memory repository, save two turns, then restart. Observe empty memory after restart.
2. Switch to test JDBC or NoSQL; save, restart, and read back. Explain the difference between persistence and the memory window.
3. Add enough turns to exceed `maxMessages`; observe that reading back retains only partial history.
4. Trigger reset while a slow request is calling the model; verify whether the stale response can write back. Design a solution closing the old ID / issuing a new ID to prevent late writes.
5. Send two concurrent requests on the same ID; verify ordering, duplicate prevention, and locking/versioning mechanisms.
6. Retry with the same idempotency key; the application must not create two turns when only one was intended.

### Scenario D: Session Memory 2.1

1. Use `SessionService` and `InMemorySessionRepository` or `JdbcSessionRepository` with matching dependencies.
2. Create a session via `CreateSessionRequest` with owner metadata.
3. Execute two turns with `SessionAdvisors.session(sessionId)` and observe `getActiveMessages`.
4. If using compaction, compare `getActiveMessages` against `getMessages`.
5. After `sessionService.delete(id)`, confirm the session/event log is gone from the repository; verify business-layer rules reject **reusing the old ID**.

### Expected Results Matrix

| Check | Passing Criteria |
| --- | --- |
| Create new ID | Unique new ID persisted with owner/status before chatting. |
| Resume old ID | Stored history for the right conversation is injected into the prompt. |
| New chat | Old ID's history never leaks into the new ID. |
| Reset memory | `get(id)` is empty without in-flight writes; deletion scope is accurate. |
| Restart | Behavior matches repository type (RAM vs. persistent). |
| Authorization | Other users/tenants cannot read, resume, reset, or delete unauthorized chats. |
| Concurrency | Strategy prevents lost updates, stale writes, and duplicate retries. |
| Session 2.1 | Clearly distinguishes active view from event log and handles session deletion. |
| Security | No secrets/sensitive transcripts in logs; retention and erasure policies enforced. |

## 15. Common Mistakes and Fixes

| Symptom | Possible Cause | Diagnosis |
| --- | --- | --- |
| New chat still remembers old conversation | Reusing old `conversationId` or unintended long-term memory. | Log shortened IDs safely; inspect ID issuance and Vector Store pipeline. |
| Resumed old chat, yet model "forgets" | Different ID, in-memory repository restarted, expired TTL, or window evicted old turns. | Verify ID, repository bean, `get(id)`, `maxMessages`, and backend TTL. |
| Both users see the same history | Shared/default ID or missing ownership check. | Audit registry/ACLs and test across two users/tenants. |
| `IllegalArgumentException` in memory Advisor | Omitted `ChatMemory.CONVERSATION_ID` or `null` value. | Supply a valid ID via `.advisors(a -> a.param(...))` on every turn. |
| Old messages reappear after `clear` | An in-flight request wrote back after `clear`, or reading from another history store. | Check in-flight requests, caches, timeline ordering, and UI data source. |
| Cannot resume across multi-node deploys | New node has its own local RAM store. | Switch to a shared repository; test multi-instance routing. |
| Clicked "Delete conversation" yet embeddings still match | Cleared only `ChatMemory`, leaving `VectorStore` untouched. | Track document IDs/sources and purge embeddings and related copies. |
| Two-tab requests write out of order | Concurrent writes on same ID without coordination. | Apply queues/versions/transactions; test under concurrent load. |
| Chat recorded twice | Both controller and memory Advisor call `add`, or retry lacks idempotency. | Keep a single write mechanism and add request idempotency keys. |
| Deleted 2.1 session reappears | Client keeps sending the old ID; Session Advisor auto-creates a new session. | Close/revoke ID in registry, issue a new ID, and block stale requests. |
| UI shows full history while model remembers little | `ChatMemory` is windowed while UI reads history store. | Separate data sources and design selective summarization or semantic retrieval. |

## 16. Self-Check Questions

1. Why should `userId` not be used as `conversationId` when a user has multiple topics?
2. Should the "New chat" button call `chatMemory.clear(oldId)` by default? Explain.
3. To resume an old conversation, is having the same ID enough? What other conditions matter?
4. What is the difference between `ChatMemory.clear(id)` and erasing personal data across all stores?
5. Why must conversation ownership be checked before calling the memory Advisor?
6. When an AI request finishes **after** a `clear` operation, what risk arises and how do you handle it?
7. If an old chat ID is still valid yet memory is empty after a restart, what could be the causes?
8. Why might the UI display the full transcript while the model only sees recent turns?
9. When using a Vector Store for cross-conversation preferences, does clicking "New chat" erase those preferences?
10. In Session Memory 2.1, how does `getActiveMessages` differ from `getMessages`? Under what circumstance can `delete(id)` result in the ID being recreated?

## References

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): working with conversation IDs, `add`, `get`, `clear`, windows, and repositories.
- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `MessageChatMemoryAdvisor` and passing `conversationId` per call.
- [Spring AI 2.1 — Chat Memory Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): role of memory advisors and context.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): using `SessionAdvisors.session(id)` and first-use session creation.
- [Spring AI 2.1 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): `SessionService.create/findById/delete`, owner metadata, TTL, and active views.
- [Spring AI — Migrating to Session Memory (2.1-SNAPSHOT docs)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping `ChatMemory.get/add/clear` to `SessionService` and migration notes; verify against the stable release used in your project.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): deprecated Chat Memory APIs and conversation ID requirements.
