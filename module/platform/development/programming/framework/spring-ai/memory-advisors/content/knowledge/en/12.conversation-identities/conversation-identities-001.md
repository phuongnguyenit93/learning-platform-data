# Designing `conversationId` for Users with Multiple Conversations

> **Chapter:** Conversation Identities  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Focus:** Designing and managing `conversationId` when a user has multiple conversations in Spring AI, combining `ChatMemory`, `ChatMemoryRepository`, Memory Advisor, `ChatClient`, persistent storage, Vector Store, and access control mechanisms.

## 1. The Problem to Solve

A user on a programming learning platform may simultaneously open multiple conversations with an AI assistant:

- **Conversation A:** "Explain ChatMemory and how to keep history."
- **Conversation B:** "I am learning how to design REST APIs with Spring Boot."
- **Conversation C:** "Analyze this Java code snippet."

When returning to A and asking "What did we talk about in the previous turn?", the application must use **A's history**, without mixing in content from B or C. If the user logs in from another device, they still need to open the exact conversation A. If another user guesses A's ID, the system must deny access.

This requires a `conversationId` design that answers four questions:

1. **Identification:** Which ID represents a specific conversation?
2. **Ownership:** Who is allowed to read, send messages to, rename, or delete that conversation?
3. **Lifecycle:** When is a new ID created, when is an existing ID reused, and how is it restored after a restart?
4. **Memory routing:** Which ID is passed into `ChatMemory`/Memory Advisor to look up the right history?

`conversationId` is not the model's "memory." It is the **routing key** for the application to find and update the stored context for a conversation.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish between `userId`, `tenantId`, `conversationId`, and the internal memory storage key.
- Design a **one-user-to-many-conversations** relationship without mixing up conversations.
- Generate stable, unguessable IDs free of personal data; store ownership mappings at the application layer.
- Pass the ID into `ChatClient` using `MemoryAdvisor.CONVERSATION_ID` and understand how Memory Advisor calls `ChatMemory`.
- Organize APIs for creating conversations, sending messages, listing conversations, reopening, and deleting them.
- Handle scenarios involving multiple tabs, multiple devices, multiple tenants, multiple ChatClients, and concurrent requests.
- Distinguish conversation identity from persistent storage, context windows, and semantic retrieval.

## 2. Four Easily Confused Identifiers

| Identifier | Question Answered | Illustrative Example | Who Manages It? |
| --- | --- | --- | --- |
| **userId** | Who is performing the action? | `user-482` | Authentication / user management system. |
| **tenantId** | Which organization or workspace does the data belong to? | `tenant-7` | Tenant management system. |
| **conversationId** | Which specific conversation is this? | UUID of conversation A | Conversation management system. |
| **memoryKey** | Under what key does the ChatMemory store save this conversation? | `t:<tenant-uuid>:c:<conversation-uuid>` | Backend, after checking permissions. |

**A `userId` should not by default be a `conversationId`.** If `userId` is used as the key for all of that person's history, conversations A/B/C will be mixed together.

**A `conversationId` is not proof of ownership.** An ID string sent from the browser is merely input data; the backend must still check who is authorized to use it.

**A `memoryKey` can be the same as `conversationId`**, if the ID is globally unique across the system and the memory store is properly partitioned. In a multi-tenant system, creating a namespaced key is an extra safeguard against collisions and scope mix-ups. Authorization still requires a separate layer.

### 2.1. Mapping Example

~~~text
Tenant T1
└── User U1
    ├── Conversation C1: "Learning ChatMemory"
    │   └── memoryKey: t:T1:c:C1
    ├── Conversation C2: "Learning Spring Security"
    │   └── memoryKey: t:T1:c:C2
    └── Conversation C3: "Reviewing Java 21"
        └── memoryKey: t:T1:c:C3

Tenant T1
└── User U2
    └── Conversation C4: "Vector Store"
        └── memoryKey: t:T1:c:C4

Tenant T2
└── User U1 (may have a colliding local name/id)
    └── Conversation C5
        └── memoryKey: t:T2:c:C5
~~~

When U1 in T1 opens C2, the backend retrieves only `t:T1:c:C2`. Another user knowing the string `C2` does not grant them permission to read C2's data.

## 3. How Does ChatMemory Understand `conversationId`?

In Spring AI's Chat Memory API, the key methods look like:

~~~java
public interface ChatMemory {

    void add(String conversationId, List<Message> messages);

    List<Message> get(String conversationId);

    void clear(String conversationId);
}
~~~

The snippet above illustrates the signatures for learning; use the actual interface provided by the Spring AI library.

At the repository layer, methods read and write using the same key:

~~~java
List<Message> history =
        chatMemoryRepository.findByConversationId(memoryKey);

chatMemoryRepository.saveAll(memoryKey, replacementMessages);
~~~

Core points:

- `get(id)` reads the portion of history that `ChatMemory` currently manages for `id`.
- `add(id, ...)` adds messages according to the memory policy; with `MessageWindowChatMemory`, older messages may be evicted from the window.
- `clear(id)` deletes the managed context for that ID.
- `ChatMemoryRepository` is where data is stored; the in-memory implementation does not retain data across restarts, whereas JDBC can retain it if backed by a persistent database.
- This API **does not inherently know which user or tenant owns which ID**. It relies on the key supplied by the application.

In current Spring AI versions using Memory Advisor, the application must provide a conversation ID on each call; **there is no safe default conversation ID shared across everyone**.

### 3.1. ID Flow Through ChatClient

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant API as Authenticated API
    participant Catalog as Table/conversation service
    participant Client as ChatClient
    participant Advisor as Memory Advisor
    participant Memory as ChatMemory
    participant Repo as ChatMemoryRepository
    participant LLM as ChatModel

    User->>API: POST /conversations/C2/messages
    API->>Catalog: Check owner + tenant + C2
    Catalog-->>API: memoryKey of C2
    API->>Client: prompt + MemoryAdvisor.CONVERSATION_ID
    Client->>Advisor: Request with context containing memoryKey
    Advisor->>Memory: get(memoryKey)
    Memory->>Repo: Read messages for memoryKey
    Repo-->>Memory: Stored history
    Memory-->>Advisor: Recent messages
    Advisor->>LLM: Prompt with selected history
    LLM-->>Advisor: Response
    Advisor->>Memory: Update messages per policy
    Memory->>Repo: Persist conversation data
    Advisor-->>Client: Result
    Client-->>API: Reply content
    API-->>User: Response
~~~

In the diagram, the **permission check happens before the Advisor is allowed to fetch history**. Placing the permission check after the model has already been called is too late.

## 4. One User with Multiple Conversations: Data Model

There should be a **conversation metadata table** separate from Spring AI's message storage table. The metadata table serves listing, titles, status, permissions, and conversation selection. Spring AI's repository serves the memory portion injected into the prompt.

As a PostgreSQL example, a minimal business schema:

~~~sql
CREATE TABLE app_conversation (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_user_id UUID NOT NULL,
    memory_key VARCHAR(200) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (status IN ('ACTIVE', 'ARCHIVED'))
);

CREATE INDEX idx_conversation_owner
    ON app_conversation (tenant_id, owner_user_id, updated_at DESC);
~~~

This is an **application-defined table**, not the default schema of `JdbcChatMemoryRepository`. Real systems require appropriate migrations, indexes, and transactions. You can add `deleted_at`, `last_message_at`, group permissions, and versioning to support more complex requirements.

Example data:

| id (abbreviated) | tenant_id | owner_user_id | title | memory_key |
| --- | --- | --- | --- | --- |
| C1 | T1 | U1 | Learning ChatMemory | `t:T1:c:C1` |
| C2 | T1 | U1 | Practicing Spring Security | `t:T1:c:C2` |
| C3 | T1 | U2 | Vector Store | `t:T1:c:C3` |
| C4 | T2 | U1 | Java Streams | `t:T2:c:C4` |

To list U1's conversations in T1, query:

~~~sql
SELECT id, title, status, updated_at
FROM app_conversation
WHERE tenant_id = :tenant_id
  AND owner_user_id = :owner_user_id
  AND status = 'ACTIVE'
ORDER BY updated_at DESC;
~~~

**Do not list conversations by calling `ChatMemoryRepository.findConversationIds()` and returning all IDs directly to the frontend.** The repository API typically lacks sufficient ownership metadata; conversation lists must be filtered from an authenticated metadata source or an equivalent authorized query layer.

### 4.1. Why Not Merge All Messages Into the Metadata Table?

The conversation list may only need titles, update timestamps, and status. LLM memory needs messages with roles and content. These two data groups have different purposes, volumes, and retention policies:

- **Conversation metadata** typically must persist so users can find, open, and manage conversations.
- **ChatMemory** may retain only the most recent window, not necessarily the entire history.
- **UI display history**, if needed in full across years, should have an independent long-term store or an appropriate session/event log mechanism.

Avoid using `ChatMemoryRepository` as the system's authorization store.

## 5. Designing IDs: Uniqueness, Stability, and Unguessability

A good conversation ID should be:

1. **Unique** within the scope used by the system, backed by data constraints and collision handling.
2. **Stable** across turns of the same conversation and when opened from different devices.
3. **Hard to guess**, to reduce enumeration risk; however, do not treat it as a password.
4. **Free of sensitive information**, such as email addresses, phone numbers, full names, or user query text.
5. **Easy to validate and normalize** in format, to avoid the same ID having multiple string representations.
6. **Decoupled from history order or length**, because a conversation's message count changes continuously.

A simple option in Java:

~~~java
import java.util.UUID;

UUID publicId = UUID.randomUUID();  // UUID version 4
String conversationId = publicId.toString();
~~~

`UUID.randomUUID()` generates random IDs suitable for examples and many production applications. Place a `PRIMARY KEY`/unique constraint in the database to protect integrity; in the rare event of a collision, regenerate within reasonable retry limits. Do not design IDs using sequential auto-incrementing integers and assume users cannot guess each other's conversations.

### 5.1. Do Not Use `userId` as the Conversation Key

Wrong:

~~~java
String conversationId = authenticatedUserId.toString();
~~~

If a user has three conversations, they share the same key; contexts get mixed.

Correct in principle:

~~~java
UUID newConversationId = UUID.randomUUID();
// Store owner/tenant + id in the catalog.
// Each conversation has its own UUID, independent of userId.
~~~

### 5.2. Do Not Generate a New ID on Every Message

Wrong:

~~~java
public String ask(String question) {
    String id = UUID.randomUUID().toString();
    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    MemoryAdvisor.CONVERSATION_ID, id))
            .call()
            .content();
}
~~~

Each question receives a new ID, so Memory Advisor cannot retrieve the history from the previous turn.

Correct: **generate the ID when creating the conversation**, save it in the catalog, and pass **the same verified ID** on all turns belonging to that conversation.

### 5.3. Should `tenantId` Be Embedded in `conversationId`?

There are two common patterns:

| Pattern | Example | Considerations |
| --- | --- | --- |
| Global UUID as both public ID and memory key | `6eb...-` | Authorization must still be checked; the database stores owner/tenant separately. |
| Public UUID and namespaced internal memory key | Public: C42; internal: `t:T1:c:C42` | Prevents cross-tenant collisions, but does not replace authorization. |

In our practice implementation, we choose **a UUID as the public ID** and **a `memoryKey` generated by the backend from the verified `tenantId` + public ID**. The user only needs to know the public ID. Internal metadata and `memoryKey` are not data for the client to modify.

If the tenant ID can also change (transferring a conversation to another organization), define a data migration process or keep the key immutable. Do not arbitrarily update the prefix and break the link to old messages.

## 6. Lifecycle of a `conversationId`

~~~mermaid
stateDiagram-v2
    [*] --> Created: User creates new conversation
    Created --> Active: Persist metadata and assign ID
    Active --> Active: Send multiple turns with the same ID
    Active --> Archived: User archives conversation
    Archived --> Active: Reopen if policy permits
    Active --> Deleted: Delete requested
    Archived --> Deleted: Delete requested
    Deleted --> [*]
~~~

Details for each state:

| Event | What to Do With the ID? | Key Considerations |
| --- | --- | --- |
| **Create conversation** | Issue a new ID, store metadata and owner/tenant. | No need to wait for the first message to create the ID. |
| **Send message** | Reuse the ID of that exact conversation. | Verify write permission before calling the Advisor. |
| **Open from another tab/device** | Reuse the ID after authenticating the account. | Avoid generating a new ID just because the device changed. |
| **Rename title** | Keep the same ID. | Metadata can change; `memoryKey` does not necessarily change. |
| **Archive** | Keep the ID; change visibility or write permissions per policy. | Archiving does not automatically mean deleting memory. |
| **Delete** | Block all access to the ID and handle deletion of related data. | Account for database, backups, Vector Store, event logs, and cache. |
| **Create a new conversation after deletion** | Issue a completely new ID. | Never reuse an old key. |

**Do not treat closing a tab or logging out as an event that must delete the conversation.** A chat application can persist conversations and show them again in the list. Retention or deletion is governed by product and privacy policies.

## 7. Java Architecture Example: Creating IDs and Reusing the Right Conversation

Below is a Spring Boot design that clearly separates:

- **Business catalog:** knows which ID belongs to which user/tenant.
- **ChatClient:** queries the model and uses Memory Advisor.
- **ConversationService:** issues an ID once and verifies permissions before each turn.

The `ConversationCatalog` interface and the `AuthenticatedActor` and `ConversationRecord` records are **illustrative business code**, not built-in Spring AI classes.

### 7.1. Domain Data Types

~~~java
import java.util.Optional;
import java.util.UUID;

public record AuthenticatedActor(UUID tenantId, UUID userId) {
}

public record ConversationRecord(
        UUID id,
        UUID tenantId,
        UUID ownerUserId,
        String memoryKey,
        String title,
        boolean archived) {
}

public interface ConversationCatalog {

    void insert(ConversationRecord conversation);

    // Implement with a query filtering by tenant + owner + id.
    Optional<ConversationRecord> findOwned(
            UUID tenantId, UUID userId, UUID conversationId);
}
~~~

For multi-user groups/sharing, replace the single `ownerUserId` check with membership/role verification. A conversation may allow multiple readers while only certain users have permission to send messages. **Never infer permission merely from the user knowing the ID.**

### 7.2. Consistently Generating Internal Memory Keys

~~~java
import java.util.UUID;

public final class MemoryKeys {

    private MemoryKeys() {
    }

    public static String forConversation(
            UUID trustedTenantId, UUID conversationId) {

        return "t:" + trustedTenantId
                + ":c:" + conversationId;
    }
}
~~~

This method accepts `trustedTenantId` from server-side authentication details, not from an arbitrary query string. `UUID` is normalized to a consistent string format. In a real application, store `memoryKey` in metadata so references to already-written data do not break if the key format is upgraded.

### 7.3. Configuring ChatMemory and ChatClient

This example uses in-memory storage for practice. To survive restarts, replace it with a compatible JDBC/persistent repository, and avoid manually creating an in-memory bean when an auto-configured JDBC starter is already present.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CourseChatConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder, ChatMemory memory) {

        return builder
                .defaultSystem(
                        "You are a Spring AI tutor; answer in English.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();
    }
}
~~~

A single `ChatClient` bean can serve many conversations. On each request, **Memory Advisor is supplied with the `memoryKey` of that specific conversation**, so there is no need to create a separate `ChatClient` bean per ID.

### 7.4. Service for Creating and Continuing Conversations

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ConversationCatalog catalog;
    private final ChatClient chatClient;

    public ConversationService(
            ConversationCatalog catalog, ChatClient chatClient) {
        this.catalog = catalog;
        this.chatClient = chatClient;
    }

    public UUID create(
            AuthenticatedActor actor, String title) {

        UUID id = UUID.randomUUID();

        ConversationRecord record = new ConversationRecord(
                id,
                actor.tenantId(),
                actor.userId(),
                MemoryKeys.forConversation(actor.tenantId(), id),
                title,
                false);

        // Real implementations need a UNIQUE constraint and a transaction.
        catalog.insert(record);
        return id;
    }

    public String ask(
            AuthenticatedActor actor,
            UUID requestedConversationId,
            String question) {

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "Question must not be blank");
        }

        ConversationRecord conversation = catalog.findOwned(
                        actor.tenantId(),
                        actor.userId(),
                        requestedConversationId)
                .orElseThrow(
                        () -> new IllegalArgumentException(
                                "Conversation not found or not accessible"));

        if (conversation.archived()) {
            throw new IllegalStateException(
                    "Archived conversation is read-only");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        MemoryAdvisor.CONVERSATION_ID,
                        conversation.memoryKey()))
                .call()
                .content();
    }
}
~~~

**Key points of the service:**

1. `create(...)` issues one ID for **one** conversation, then stores ownership information in the catalog.
2. `ask(...)` reuses the existing ID; it does not call `UUID.randomUUID()` on each message.
3. `findOwned(...)` checks **tenant, user, and ID** before accessing Memory Advisor.
4. `conversation.memoryKey()` is the stored internal key, not a string assembled by the frontend.
5. The same `ChatClient` handles C1, C2, and C3, while history is partitioned by `memoryKey`.
6. `title` and `archived` are business metadata; they do not automatically appear in the prompt.
7. This snippet focuses on the ID flow. Production applications need input limits, standard authorization exceptions, logging, transactions, timeouts, and concurrency handling.

> **Note:** `AuthenticatedActor` must be constructed from the server-verified security principal; do not allow the client to pass an arbitrary `userId` into the service and treat it as proof of access.

### 7.5. From HTTP API to Service

A common endpoint design:

| Endpoint | Purpose | Permission to Check |
| --- | --- | --- |
| `POST /api/conversations` | Create a conversation, return a new ID. | Authenticated user has permission to create a conversation in the tenant. |
| `GET /api/conversations` | List the user's conversations. | Return only conversations authorized for reading. |
| `GET /api/conversations/{id}` | Fetch metadata for one conversation. | Read permission for the ID. |
| `POST /api/conversations/{id}/messages` | Send a question, continue the conversation. | Write permission for the ID before calling `ChatClient`. |
| `GET /api/conversations/{id}/messages` | View displayable history. | Read permission; filter content/roles appropriately. |
| `PATCH /api/conversations/{id}` | Rename or archive. | Metadata modification permission. |
| `DELETE /api/conversations/{id}` | Delete the conversation. | Delete permission; coordinate deletion across related stores. |

Example workflow:

~~~http
POST /api/conversations
Content-Type: application/json

{"title":"Learning ChatMemory"}
~~~

Application response:

~~~json
{
  "id": "9eaa7b88-cd7d-4c5b-ae99-b7f586cd393d",
  "title": "Learning ChatMemory"
}
~~~

Then send a message using **the exact ID just received**:

~~~http
POST /api/conversations/9eaa7b88-cd7d-4c5b-ae99-b7f586cd393d/messages
Content-Type: application/json

{"text":"Please explain ChatMemory.get"}
~~~

To start another conversation, call `POST /api/conversations` again and receive a different ID. When the user returns to an existing conversation page, the UI uses the ID stored in the catalog; it must not generate a new ID simply because a UI component remounted.

These HTTP examples illustrate the contract, not built-in Spring AI endpoints. Controllers, authentication, error mapping, and DTOs are implemented by the application.

## 8. Three Levels of Access Control

Having an unguessable ID reduces brute-force guessing, but **a UUID is not an authorization token**. An ID can leak through URLs, browser history, logs, screenshots, or shared links.

Verification is required at least at the following layers:

### 8.1. Identity Authentication

The backend obtains the user/tenant from a trusted login mechanism, such as the security principal. **Do not take the owner from a client-populated JSON request** to make authorization decisions.

### 8.2. Permission Check on the Conversation Record

Verify that the conversation belongs to the tenant and user, or that the user holds a granted membership/role.

Example conditional query:

~~~sql
SELECT id, memory_key, status
FROM app_conversation
WHERE id = :requested_id
  AND tenant_id = :authenticated_tenant_id
  AND owner_user_id = :authenticated_user_id;
~~~

If no row is found, the API denies the request **before** calling `ChatMemory.get`, `clear`, or `ChatClient` with Memory Advisor. You may return `404` instead of `403` by policy to avoid confirming whether another user's ID exists, provided it is applied consistently.

### 8.3. Isolation at the Storage/Retrieval Layer

Even with a namespaced `memoryKey`, access control over the storage layer is still needed, especially when services can invoke the repository directly. If the application uses row-level security, DB roles, and other storage constraints, they act as defense-in-depth and do not replace authorization checks prior to reading.

### 8.4. Do Not Let the Advisor Read Before Authorization

A dangerous bug:

~~~text
Receive conversationId from user
    -> call Memory Advisor to fetch history
    -> only then check who owns the conversation
~~~

Correct:

~~~text
Authenticate user/tenant
    -> look up catalog and verify permission on conversationId
    -> obtain verified memoryKey
    -> call ChatClient + Memory Advisor
~~~

If an Advisor retrieves from a Vector Store, equivalent permission filters must be applied to semantic documents. Finding a high-similarity vector must never expose another user's content.

## 9. Multiple Tabs, Multiple Devices, and Multi-Session Logins

### 9.1. Two Tabs Open Different Conversations

~~~text
Tab A: /conversations/C1 --> memoryKey C1
Tab B: /conversations/C2 --> memoryKey C2
~~~

Both can use the same account and the same `ChatClient` bean, provided each request carries its respective tab's ID. **Do not store a global `currentConversationId` variable in a singleton bean** to drive all requests, because Tab A/B or different users will overwrite each other.

Also avoid storing a single "default" conversation ID for the entire browser if the UI allows multiple open threads; route by the ID in the route or explicit per-tab state.

### 9.2. Two Tabs Open the Same Conversation

~~~text
Tab A: /conversations/C1
Tab B: /conversations/C1
~~~

This is **the same conversation**, so both tabs can see the shared history once synchronized. However, if both send concurrent requests, the problem is no longer just identity. It becomes a problem of **update ordering** and **consistency**.

### 9.3. Switching Devices or Logging In Again

Conversations tied to an account/tenant and stored in a database can be listed again when the user logs in on another device. This capability does not rely on JavaScript variables in the old browser.

You need to combine:

- A persistently stored conversation catalog.
- A persistently stored message store if content restoration is required.
- The same mapping from public ID to `memoryKey` across all instances.
- Consistent access policies and state synchronization when multiple devices operate concurrently.

**`InMemoryChatMemoryRepository`** retains data only within the process. It may appear to remember history while the application is running, but provides no guarantees across restarts or when requests hit a different instance.

## 10. Conversation Keys in Multi-ChatClient Architectures

A user might interact with two assistants: **QUICK** for fast answers and **DEEP** for thorough analysis. There are two policies:

| Policy | Conversation ID | Memory | Behavior |
| --- | --- | --- | --- |
| **Shared conversation** | Same public ID / same `memoryKey` | Same `ChatMemory` and consistent window | Switching assistants still sees the retained history. |
| **Role-separated** | May share public ID, but separate scoped `memoryKey` | Separate repository or namespace | QUICK does not implicitly read DEEP's history and vice versa. |

If two `MessageWindowChatMemory` instances share the same repository and key but use different `maxMessages` values, the client with the smaller window may overwrite the truncated snapshot, causing the other client to lose desired history.

**Safer designs:**

- To continue the same conversation: standardize on one memory instance, one window policy, and the same `memoryKey`.
- To isolate data: use separate repositories or feature-namespaced keys, and explicitly define context-handoff behavior when the user switches assistants.
- To support different window sizes over the same full history: keep an untruncated event/history store and build views at the prompt layer, or consider Session Memory rather than letting two eviction policies overwrite each other.

### 10.1. Feature-Namespaced Keys When Isolation Is Needed

~~~java
String quickKey =
        "quick:" + trustedTenantId + ":" + conversationId;

String deepKey =
        "deep:" + trustedTenantId + ":" + conversationId;
~~~

These are **two separate memory spaces**. Reusing the same public ID in the UI can organize both modes, but the application must clearly communicate to the user how memory behaves across modes.

## 11. Restoring After Restart: A Stable ID Alone Is Not Enough

For a conversation to be remembered after an application restart, both sides are required:

1. **Remembering the ID:** the conversation catalog and ownership records still exist.
2. **Remembering the messages:** `ChatMemoryRepository` or the history store still holds the necessary messages.

~~~mermaid
flowchart LR
    U["User logs back in"] --> C["Catalog looks up conversationIds"]
    C --> V["Verify permissions and memoryKey"]
    V --> R[("JDBC / persistent repository")]
    R --> H["Remaining stored history"]
    H --> A["Memory Advisor enriches prompt"]
    A --> L["ChatModel"]
~~~

**Misleading scenarios:**

- The catalog still has C1, but the repository is in-memory so `get(C1)` is empty after restart.
- The JDBC repository still has messages, but the frontend creates C2 instead of reusing C1; the app opens a fresh conversation.
- Same C1, but the backend connects to a different database/schema.
- `MessageWindowChatMemory` already evicted older history before the restart.
- The user's permission to C1 was revoked, so retrieval must be denied even though the data still exists.

For applications requiring complete history to review all past messages, persist an additional business history store or session/event log rather than treating the `ChatMemory` window as a permanent record.

## 12. Consistency When Multiple Requests Use the Same ID

Suppose two tabs simultaneously send messages to C1. If `ChatMemory` follows a read → append message → `saveAll` pattern for the new list, a **lost update** can occur.

~~~mermaid
sequenceDiagram
    participant A as Tab A / Request A
    participant R as ChatMemoryRepository
    participant B as Tab B / Request B
    A->>R: Read history [U1, A1]
    R-->>A: [U1, A1]
    B->>R: Read history [U1, A1]
    R-->>B: [U1, A1]
    Note over A: Builds [U1, A1, U2, A2]
    Note over B: Builds [U1, A1, U3, A3]
    A->>R: saveAll([U1, A1, U2, A2])
    B->>R: saveAll([U1, A1, U3, A3])
    Note over R: Final snapshot may lose U2/A2
~~~

Using **the same `conversationId` is right for identity**, yet you still need concurrency rules if the product requires conversation turns not to be lost.

Solutions depending on requirements:

1. **Serialize writes per `memoryKey`** on the backend. In multi-instance systems, use a queue or cluster-wide distributed lock.
2. **Optimistic locking/versioning** in the storage layer; a new request only commits if the original snapshot has not changed.
3. **Append-only event log** as the source of truth; prompts are constructed from a view of the log.
4. **Idempotency key** per submission, so retries do not create duplicate entries or re-execute tool actions unintentionally.
5. Define a policy when two tabs send messages concurrently: queue them, reject conflicts, or intentionally branch the conversation.

Do not work around concurrent writes by **generating a new `conversationId` for every request**, as that breaks conversational continuity. This is a transaction/ordering problem, not an ID allocation problem.

## 13. Vector Store: Identity, Semantic Search, and Permission Filters

When combining semantic memory, an application may want to retrieve relevant details from older turns beyond the `MessageWindowChatMemory` window.

A document stored in a Vector Store might carry metadata:

~~~json
{
  "tenant_id": "tenant-7",
  "owner_user_id": "user-482",
  "conversation_id": "C1",
  "created_at": "2026-11-28T07:00:00Z",
  "source": "conversation-memory"
}
~~~

These values are illustrative; production systems should use normalized IDs and metadata policies matching the Vector Store/provider.

**Three distinct retrieval scopes:**

| Requirement | Appropriate Filter |
| --- | --- |
| Remember content only within C1 | Tenant + user permission + conversation C1. |
| Remember general user preferences across conversations | Tenant + user + memory types permitted for cross-conversation use. |
| Search organization-wide knowledge documents | Tenant + document ACL; never assume every document is user-private. |

Not every application needs to share semantic memory across conversations. If cross-conversation memory is enabled, **there must be clear product and privacy policies**. Having the same `userId` in C1 and C2 does not automatically justify injecting personal data from C1 into C2's prompt.

**Important:** `VectorStoreChatMemoryAdvisor` or a retriever adds context only if configured to do so by the application. Having a `conversationId` in the context does not automatically filter vector documents by permissions; the Advisor/retriever must apply filters derived from trusted sources.

Vector Stores search by similarity and can miss results, return stale information, or conflict with current state. Do not use semantic retrieval as the source of truth for ownership, account state, or data requiring strict consistency.

## 14. Deletion, Archival, and Data Retention

When a user deletes C1, calling only `chatMemory.clear(memoryKey)` may not delete all related data.

Consider:

- **Catalog:** hide or delete the C1 record according to policy.
- **ChatMemoryRepository:** delete the stored history for `memoryKey`.
- **Display history store:** delete long-term message records if present.
- **Vector Store:** delete vectors/embeddings generated from the conversation when required.
- **Caches, files, logs, and backups:** apply retention/deletion policies per technical capabilities and regulations.
- **In-flight sessions:** prevent stale requests from writing messages back after C1 is deleted; synchronize state or verify versions before committing.

### 14.1. Operation Ordering and Partial Failures

Deleting from the catalog and deleting from the repository may span two different storage systems. If one step fails, use retries, an outbox pattern, or a workflow ensuring eventual consistency per policy, especially when a Vector Store is involved.

One strategy is to **mark the conversation as deleting**, block all new turns, then delete data across related stores and record completion. Once finished, never reuse the deleted ID for another conversation.

### 14.2. Archiving Is Not Deleting

Archiving typically changes only visibility or write permissions. If the product supports "unarchiving," retain the ID and `memoryKey` mapping. If retention policies purge messages after a period, clearly inform users that restoring an archived conversation may lack full context.

## 15. Testing `conversationId` Design

There are two independent test groups:

- **Identity and authorization tests** in the catalog/service.
- **Data partitioning tests** in `ChatMemory`/Repository.

### 15.1. Testing Memory Isolation Without an LLM

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class ConversationIdentityMemoryTest {

    @Test
    void oneUserCanHaveSeveralIndependentConversations() {

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        String conversationA = "tenant-1:conversation-A";
        String conversationB = "tenant-1:conversation-B";

        memory.add(
                conversationA,
                List.of(new UserMessage(
                        "I am learning ChatMemory")));

        memory.add(
                conversationB,
                List.of(new UserMessage(
                        "I am learning Spring Security")));

        assertEquals(1, memory.get(conversationA).size());
        assertEquals(1, memory.get(conversationB).size());

        assertEquals(
                "I am learning ChatMemory",
                memory.get(conversationA).get(0).getText());

        assertEquals(
                "I am learning Spring Security",
                memory.get(conversationB).get(0).getText());

        assertTrue(
                memory.get("tenant-1:conversation-C").isEmpty());
    }
}
~~~

This test proves that **different keys return different histories** within a `ChatMemory`. It **does not prove access control**, because the test calls the memory API directly without going through the catalog.

### 15.2. Testing Service-Layer Authorization

Use a mock catalog or test business repository containing records:

~~~text
T1 / U1 / C1 -> memoryKey t:T1:c:C1
T1 / U1 / C2 -> memoryKey t:T1:c:C2
T1 / U2 / C3 -> memoryKey t:T1:c:C3
T2 / U1 / C4 -> memoryKey t:T2:c:C4
~~~

Scenarios to verify:

| Caller | Requested ID | Expected Result |
| --- | --- | --- |
| T1/U1 | C1 | Allowed if status is ACTIVE. |
| T1/U1 | C2 | Allowed; independent of C1. |
| T1/U1 | C3 | Denied before calling `ChatClient`. |
| T1/U1 | C4 | Denied due to wrong tenant. |
| T2/U1 | C4 | Allowed based on permissions in T2. |
| T1/U1 | Non-existent ID | Not found; do not implicitly create new memory. |

In service tests, use a **mock `ChatClient` or an AI gateway interface** and assert that on unauthorized access, no model or Memory Advisor invocation occurs. This differs from the in-memory `ChatMemory` test above.

### 15.3. Lifecycle Tests

1. Create C1, write one turn, reopen C1, and verify memory continuity.
2. Create C2 for the same user; verify C2 does not contain C1's messages.
3. Restart the application with JDBC, load C1 from the catalog, and read the preserved history.
4. Open C1 in two tabs, send concurrent requests, and verify the policy preventing lost updates.
5. Archive C1 and test read/write permissions per policy.
6. Delete C1; confirm it cannot be retrieved again and the ID is never reused.
7. Verify another tenant cannot read C1 even when knowing the ID.
8. If using a Vector Store, verify ACLs and that stale data is handled according to policy.

## 16. Common Mistakes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Two conversations of one user have mixed history | Using `userId` as `conversationId`. | One ID per conversation, with a separate owner mapping. |
| Bot immediately forgets the previous sentence | Generating a new UUID for every message or request. | Generate the ID on conversation creation and reuse it across all turns. |
| Another user can read a conversation | Passing the client-supplied ID straight to Memory Advisor without permission checks. | Verify tenant/owner/membership before retrieval. |
| Conversations disappear after logout/login | Storing IDs only in RAM/temporary local state without a persistent catalog. | Persist conversation metadata per account and re-verify on open. |
| Correct ID opens, but history is empty after restart | Repository is in-memory only, or DB/schema changed. | Use a persistent repository; verify datasource and ID. |
| Opening C1 shows C2's content | Frontend uses a global `currentConversationId` variable across tabs. | Route ID by specific tab route/request. |
| `get(id)` is still empty despite the right ID | Memory Advisor not attached, nothing saved yet, cleared, or evicted by window. | Inspect `ChatMemory`/Repository and data state. |
| Switching from QUICK to DEEP makes the bot forget | Two `ChatClient`s use different `memoryKey`s or repositories. | Decide the context-sharing policy and route consistently. |
| Turns are lost when two tabs send simultaneously | Read–modify–`saveAll` causes a lost update. | Serialize by ID, use versioning, or use an append-only log. |
| Another user's data appears in RAG | Vector Store query lacks tenant/ACL filters. | Apply filters from verified permission sources. |
| C1 deleted, yet the model still recalls old details | Vector Store or another history store was not cleaned up. | Synchronize deletion policies across all stores. |
| Memory Advisor reports missing ID | `MemoryAdvisor.CONVERSATION_ID` not passed per request. | Always pass the verified key via `.advisors(a -> a.param(...))`. |

### 16.1. Sensible Diagnostic Order

~~~text
[1] Is the user authenticated?
[2] Which conversationId was sent to the API?
[3] Does the catalog contain that conversation under the right tenant/user?
[4] What is the memoryKey after authorization?
[5] Did ChatClient/Memory Advisor receive that memoryKey?
[6] Does ChatMemoryRepository hold messages under that key?
[7] Does the window policy retain the needed history?
[8] Was the actual prompt enriched with context?
[9] Are there concurrency conflicts, retries, or Vector Store data involved?
~~~

When debugging production, do not log full prompts and messages. Log only metrics, error types, and correlation IDs obfuscated per policy. The conversation ID itself should not be treated as a secret sufficient for authorization.

## 17. Cost, Performance, and Privacy

### 17.1. Model Costs

Each conversation can grow over time. `conversationId` **selects the right history**, but does not determine how many messages or tokens are sent. `MessageWindowChatMemory.maxMessages(20)` limits by message count, not 20 tokens or 20 chat exchanges.

To control costs, measure:

| Component | Suggested Metrics |
| --- | --- |
| ChatMemory history | Selected message count and payload size. |
| ChatModel | Input/output tokens, latency, error rate. |
| ChatMemoryRepository | Read/write counts, latency, stored data size. |
| Vector Store | Embedding queries, topK, duplicate/stale results. |
| Multiple conversations | Thread count per user and retention. |
| Concurrency | Conflict/duplicate write counts for the same conversation ID. |

Storing many conversations in the catalog does not mean sending all of them into every prompt. Normally fetch only **the active conversation**, and expand to cross-conversation semantic memory only under an explicit policy.

### 17.2. Privacy

Avoid embedding emails, phone numbers, or sensitive data into IDs because IDs frequently appear in routes, logs, and telemetry. Conversation metadata, messages, vectors, and backups require retention limits and deletion policies.

If the application supports sharing conversations, use a **membership/role-based authorization model**, tracking who has access and when access is revoked. Do not implement sharing simply by sending a conversation ID in a URL and granting access to anyone with the link, unless an explicit scoped, expiring share-token mechanism is designed.

## 18. Upgrade Note: Session Memory

Spring AI 2.1.0 documentation marks `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` as **deprecated**, scheduled for removal in 3.0.0; the new direction is **Session Memory**.

In Session Memory, conversations are persisted as an event log and prompts are built from views over that log. Designing **stable identities** and **ownership checks** remains equally valuable:

| Business Design | Chat Memory | Session Memory |
| --- | --- | --- |
| Public conversation ID | Application-managed `conversationId` | ID remains application-managed. |
| Key passed to Advisor | `MemoryAdvisor.CONVERSATION_ID` / `ChatMemory.CONVERSATION_ID` in the respective API | `MemoryAdvisor.CONVERSATION_ID` or corresponding session helper. |
| Data stored per ID | `ChatMemoryRepository` | `SessionRepository`. |
| Retrieve current context | `ChatMemory.get(id)` | `SessionService.getActiveMessages(id)` per the new contract. |
| Protect user/tenant | Application catalog/authorization logic | Still mandatory. |

Because the new repository/session model may use a different schema and storage lifecycle, **upgrading dependencies does not automatically migrate old conversation data**. If preserving history is required, plan tested data migrations and ID mappings rather than merely renaming keys in source code.

For the module you are studying, you need to understand the existing `ChatMemory` and Memory Advisor contract; when building new applications, check the Session Memory direction and the version policy used by your project.

## 19. Comprehensive Hands-On Exercise

**Scenario:** Build a "Conversation History" feature for a Spring AI learning assistant where one account can create multiple conversations.

### Requirements

1. Design the `app_conversation` table including public ID, tenant ID, owner ID, `memoryKey`, title, and status.
2. Create `POST /api/conversations`; each call returns a new UUID, while the same conversation always keeps the same ID across turns.
3. Create two conversations A and B for one user. In A send "I am learning ChatMemory"; in B send "I am learning JDBC".
4. Use `ChatMemory.get` or inspect the repository to prove A and B histories are not mixed.
5. Build `POST /api/conversations/{id}/messages` verifying user/tenant before passing `memoryKey` to `ChatClient`.
6. Create a second user, attempt to access A using its known ID, and prove it is rejected **before** accessing memory.
7. Open the same A in two tabs; send two parallel requests and explain or implement a solution preserving write order.
8. Switch from in-memory to persistent JDBC, restart, and reopen A with the same ID to verify continuity.
9. Experiment with changing `maxMessages`, confirming the window limit is not a token limit.
10. Optional: add a Vector Store, verify tenant/user/conversation filters and cross-conversation memory policies.
11. Design archive and delete operations; explain what data must be removed beyond `ChatMemoryRepository`.

### Completion Criteria

- Each conversation has a **unique, stable ID**; a user can own multiple IDs.
- User/tenant is verified **before** Memory Advisor or repository reads history.
- One `ChatClient` can serve multiple conversations via the per-request `CONVERSATION_ID` parameter.
- The exact conversation can be reopened from another device using persistent metadata and repository storage.
- Clear understanding of limits regarding context windows, token costs, long-term storage, semantic retrieval, and concurrent requests.

## 20. Self-Check Questions

**1. Is using `userId` as `conversationId` appropriate when a user has multiple conversations?**

No. Every thread of the user would share the same key, mixing histories. Each conversation needs its own ID mapped to `userId` in the catalog.

**2. Why is a UUID alone insufficient to secure a conversation?**

A UUID is merely a hard-to-guess identifier and can leak. The backend must still verify that the caller has read/write permission for that ID within the current tenant.

**3. Why does generating a new UUID per request make the bot "forget" the previous sentence?**

Because Memory Advisor retrieves history by key. A new ID points to a brand-new memory space, separate from earlier turns.

**4. If a user has C1 and C2, must `ChatClient` have two separate beans?**

No. One `ChatClient` bean can serve multiple conversations. Select the conversation via the conversation ID parameter passed per invocation.

**5. Once `conversationId` is stored in the database, is history recovery after restart guaranteed?**

Not yet. The message store must also be persistent and the application must reconnect to the right repository/schema. If an in-memory repository loses data, the catalog holds only metadata.

**6. Does `MemoryAdvisor.CONVERSATION_ID` automatically restrict data read permissions?**

No. It is only a memory routing key. Authorization is handled by the backend and storage/retrieval policies.

**7. Is having two tabs use C1 at the same time wrong?**

No. It is the same conversation. However, concurrent messages require an ordering or conflict-handling policy to prevent lost updates.

**8. Why does `maxMessages=20` not mean 20 chat turns or 20 tokens?**

Because the window unit is a **message**; one turn can comprise multiple messages, and one message can contain many tokens.

**9. When needing to remember details from C1 in C2, should you query all of the user's conversations?**

Not by default. You need a clear policy on cross-conversation memory, permission filtering, deduplication, and context limits. Vector Stores support semantic matching but do not guarantee accuracy or recency.

**10. Does deleting a conversation automatically mean deleting all related data?**

Not if data remains in a Vector Store, full history store, backups, or logs. You need a deletion plan across all relevant sources per policy.

**11. How does conversation identity change when migrating to Session Memory?**

The concepts of stable IDs and ownership remain unchanged. Advisor/repository/session APIs may change; check migrations and how legacy data is mapped.

## 21. Key Takeaways

**`conversationId` identifies a conversation, not a user.** One user can have many IDs; every turn of the same conversation must reuse that ID. The backend manages the ID-to-owner/tenant mapping, verifies permissions before reading memory, and passes the verified `memoryKey` into `ChatClient`'s Memory Advisor.

When designing for multiple users, multiple tabs, or multiple `ChatClient`s, clearly separate **identity**, **authorization**, **storage**, and **context selection**. Having the same ID does not guarantee persistence, grant access permissions, prevent concurrent writes, or retrieve information evicted from the window. Those responsibilities belong to the catalog, repository, memory policy, infrastructure, and application logic.

### Official References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repositories, message windows, Conversation ID, and Memory Advisor.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): passing `MemoryAdvisor.CONVERSATION_ID` through `ChatClient`.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): per-request Advisor parameters and `ChatClient` configuration options.
- [Spring AI — Upgrading to 2.1.0](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): API changes and the Session Memory roadmap.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): migrating memory APIs and preserving session-scoped context.
