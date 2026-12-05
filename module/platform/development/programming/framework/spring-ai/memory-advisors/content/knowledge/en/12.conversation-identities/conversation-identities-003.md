# Partitioning by Organization, User, and Conversation

A single `ChatClient` in a Spring AI application can simultaneously serve multiple organizations, multiple users, and multiple conversations. If everyone shares the same `ChatMemory` key, users can see each other's information. Conversely, if the application generates a new key on every request, the assistant cannot continue the context of that conversation. **Partitioning memory by organization, user, and conversation** establishes data boundaries to avoid both mistakes.

This lesson belongs to the **Conversation Identities** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. We will explore designing stable keys for `ChatMemory`, mapping ownership, connecting `MessageChatMemoryAdvisor` to `ChatClient`, persisting through `ChatMemoryRepository`, and coordinating semantic memory from a `Vector Store`. These principles directly affect **privacy, cost, and consistency** across the system.

## 1. Organization, User, and Conversation Are Three Distinct Scopes

Imagine a platform supporting multiple organizations:

~~~text
Tenant Alpha
├── User Lan
│   ├── Thread 101: Learning ChatMemory
│   └── Thread 102: Asking about Vector Store
└── User Minh
    └── Thread 103: Designing a JDBC repository

Tenant Beta
├── User An
│   └── Thread 101: Kotlin guide
└── User Huy
    └── Thread 201: Application consulting
~~~

Here, Alpha's **Thread 101** and Beta's **Thread 101** share the same display code yet are completely different conversations. Even within Alpha, Lan's two threads do not automatically share history.

| Scope | Purpose | Data Example |
| --- | --- | --- |
| **Tenant/organization** | Governance, ownership, and data policy boundary | Company Alpha |
| **User** | Authenticated principal, member with distinct permissions | Lan in Alpha |
| **Thread/conversation** | Sequence of Messages with its own context flow and lifecycle | Lan's Thread 102 |
| **Memory key** | Internal key used by `ChatMemory` to look up history | Unique UUID for Thread 102 |

Key point: **a memory key typically represents a logical thread**, whereas user and tenant determine who is permitted to access that thread. It is not always necessary to concatenate all three IDs into a single string.

### Three Common Mistakes

1. Using **user ID as the conversation ID** for every thread: two conversations by the same user merge histories.
2. Using a **local thread ID** without distinguishing tenants: two customers with the same thread ID mix Messages.
3. Treating a **conversation ID like an access password**: anyone who guesses the ID can call `get` or `clear` if the application layer skips permission checks.

The third mistake is especially severe: **a data key is not proof of authorization**.

## 2. How Does `ChatMemory` Understand Conversation IDs?

At the Spring AI layer, `ChatMemory` manages Messages under a conversation key:

~~~java
chatMemory.add(conversationId, messages);
chatMemory.get(conversationId);
chatMemory.clear(conversationId);
~~~

In an application using `MessageChatMemoryAdvisor`, you pass that key to `ChatClient` on each call:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String response = chatClient.prompt()
        .user("Please continue the Java example from the previous turn.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

When processing the call, the Memory Advisor uses the conversation ID to fetch Messages managed by `ChatMemory` and injects the relevant history into the Prompt. `ChatMemoryRepository` can store data in RAM or JDBC, yet **`ChatMemory` itself has no awareness of your product's tenant–user–thread structure** unless the application explicitly designs and enforces those boundaries.

Passing the wrong ID leads to different failure modes:

| ID Error | Consequence |
| --- | --- |
| Different ID between first and later turns | Assistant cannot retrieve prior history |
| Same ID for two different threads | Histories become mixed |
| ID of an unauthorized thread | Data leak or unauthorized memory modification/deletion if authorization is skipped |
| Separate ID for each member of a shared thread | Members do not see the same context |
| Old ID after a thread transitions lifecycle state | Risk of reading stale data from an invalidated session |

**Core requirement:** the ID must stay stable within a single conversation flow, remain unique across unshared flows, and be used only after permissions are verified.

## 3. Two Memory Key Strategies

### 3.1. Namespaced Keys

An application can construct keys from tenant and thread:

~~~text
tenant=alpha;thread=101
tenant=beta;thread=101
~~~

Two distinct values point to two separate `ChatMemory` regions. This approach is intuitive, provided you ensure:

- Tenant comes from the **authenticated** identity, never trusting a client-declared `tenantId`.
- The thread belongs to the active tenant and the sender holds permission.
- Formatting and canonicalization rules are applied consistently across `add`, `get`, and `clear`.
- Delimiters are encoded or structured so distinct ID pairs cannot produce the same string.
- Emails, phone numbers, or other personal data are omitted from keys unless necessary.

For example, naive colon concatenation can collide between `(tenant = "a:b", thread = "c")` and `(tenant = "a", thread = "b:c")`. A strictly specified scheme prevents this bug.

### 3.2. Globally Unique Opaque Keys

Another common design is issuing an **internal UUID** when creating a thread:

~~~text
(tenant=Alpha, thread=101) -> memoryKey=X
(tenant=Beta,  thread=101) -> memoryKey=Y
(tenant=Alpha, thread=102) -> memoryKey=Z
~~~

In this model:

- The **(tenantId, threadId)** pair identifies a conversation at the business layer.
- **memoryKey** is an internal identifier that never needs to be exposed to users.
- **userId** is the identity used for authorization checks, not necessarily part of `memoryKey`.
- The database enforces a **UNIQUE** constraint on `memoryKey`.

The advantage is that renaming a thread or changing membership does not force changing the key; using an opaque UUID also avoids leaking business meaning in the key. Still, **an unguessable UUID is not an authentication/authorization mechanism**.

| Criterion | Namespace with tenant/thread | Opaque UUID in mapping table |
| --- | --- | --- |
| Debugging clarity | Easier to read directly | Requires checking the mapping table |
| Format collision risk | Must handle delimiters and canonicalization | Reduced with UUID and `UNIQUE` constraint |
| Possible business ID exposure | Yes | Usually no |
| Renaming/moving threads | Requires reviewing format dependencies | Key can stay intact for the same logical thread |
| Group conversations | Members must derive the same key | One thread shares one `memoryKey` |
| ACL verification | Always required | Always required |

In this lesson, examples prefer server-managed opaque `memoryKey`s.

## 4. Authorization Must Happen Before Reading History

Suppose an API URL has the form:

~~~text
POST /api/threads/{threadId}/messages
~~~

Users can alter `threadId` in the URL. Thus, possessing a `threadId` **does not prove** ownership. The application must:

1. Authenticate the sender, identifying tenant and user from a valid session or token.
2. Look up the thread **within the matching tenant**.
3. Check the user's permission on that thread and the requested action.
4. Only then look up the internal `memoryKey` and invoke `ChatClient`/`ChatMemory`.

~~~mermaid
flowchart TD
    Q["Request with threadId"] --> AUTH["Authenticate tenant/user"]
    AUTH --> ACL["Check user permissions on thread"]
    ACL --> D{"Allowed?"}
    D -- "No" --> ERR["Reject before reading memory"]
    D -- "Yes" --> DIR["Fetch stored memoryKey"]
    DIR --> CC["ChatClient + Advisor param"]
    CC --> MEM["ChatMemory.get(memoryKey)"]
    MEM <--> REP[("ChatMemoryRepository")]
    CC --> MODEL["ChatModel"]
    MODEL --> OUT["Return answer"]
~~~

Never retrieve Messages first and check permissions only when returning the response. By that point, data may already have been placed in the Prompt and sent to the model provider.

### Permissions Are Not All Identical

| Action | What to Verify |
| --- | --- |
| View transcript | Permission to read thread history |
| Ask/send Message | Permission to participate and write to the thread |
| Add member | Permission to manage access rights |
| `ChatMemory.clear` | Permission to reset/clear thread memory |
| Full data deletion | Permission matching deletion workflow and retention policy |
| Vector Store retrieval | Permission on **the individual documents or memories** retrieved |

A user allowed to send messages is not automatically allowed to wipe context for an entire discussion room.

## 5. Personal Threads vs. Group Threads

### Personal Conversations

~~~text
Alpha / Lan / Thread A -> memoryKey A
Alpha / Lan / Thread B -> memoryKey B
Alpha / Minh / Thread C -> memoryKey C
~~~

Even though Lan owns both A and B, the two threads maintain independent histories. Cross-thread context sources should only be introduced when the product explicitly permits sharing personal preferences or long-term facts.

### Shared Conversations

~~~text
Alpha / Project Thread P
├── Lan (authorized member)
├── Minh (authorized member)
└── memoryKey P
~~~

If the product wants both members to continue the same conversation thread, both Lan and Minh must map to **memoryKey P** after permission checks. If `memoryKey` were derived from `(tenant, user, thread)`, the two members would get **two separate histories**, defeating the goal of sharing.

Lan's **personal** facts remain a separate source from Project Thread P's shared history. Do not automatically inject Lan's private memories into a Prompt that Minh can view or continue.

**Principle:** a conversation ID corresponds to **a logical conversation unit**, while ACLs govern which users are permitted to use it.

## 6. Mapping Table for Tenant, Thread, and Membership Permissions

You can create a business data layer managing threads separately from Spring AI's internal schema. The DDL below is an **application PostgreSQL example**, not the default structure of `JdbcChatMemoryRepository`:

~~~sql
CREATE TABLE chat_thread (
    tenant_id       UUID NOT NULL,
    thread_id       UUID NOT NULL,
    memory_key      UUID NOT NULL UNIQUE,
    owner_user_id   UUID NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, thread_id)
);

CREATE TABLE chat_thread_member (
    tenant_id        UUID NOT NULL,
    thread_id        UUID NOT NULL,
    user_id          UUID NOT NULL,
    can_write        BOOLEAN NOT NULL DEFAULT FALSE,
    can_clear_memory BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, thread_id, user_id),
    FOREIGN KEY (tenant_id, thread_id)
        REFERENCES chat_thread (tenant_id, thread_id)
);
~~~

When a user sends a question, the application can look up `memoryKey` checking tenant, thread, user, and write permission together:

~~~sql
SELECT t.memory_key
FROM chat_thread AS t
JOIN chat_thread_member AS m
  ON m.tenant_id = t.tenant_id
 AND m.thread_id = t.thread_id
WHERE t.tenant_id = :verifiedTenantId
  AND t.thread_id = :threadId
  AND m.user_id = :authenticatedUserId
  AND m.can_write = TRUE;
~~~

If no row matches, **do not call `ChatMemory`**. To clear memory, replace the permission condition with the appropriate delete/clear permission.

This schema is a minimal template: production systems may also need to check active user status, user roles within the tenant, thread status, member groups, inherited permissions, caching, and row-level security. Access control must be enforced across the business and database layers at the required level of protection.

### Why Not Modify Spring AI's Tables Directly?

A JDBC-backed `ChatMemoryRepository` in Spring AI has its own schema and Message persistence contract depending on the version. The `chat_thread` example above handles **mapping and authorization**, requiring no modifications to internal tables managed by the framework.

An application needing repository-level tenant enforcement can implement a custom `ChatMemoryRepository` matching the contract, while thoroughly verifying Message storage, ordering, `clear`, and special Message types. Never assume the default repository understands `tenantId` simply because your application has that column in another table.

## 7. Spring AI Configuration Example with `ChatClient`

A shared `ChatClient` can be configured with `MessageChatMemoryAdvisor` and `MessageWindowChatMemory`. The snippet uses common Spring AI 1.x API style; align dependencies with your project version.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiTenantChatConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

The in-memory repository suits demos, does not survive restarts, and does not automatically share data across instances. In multi-instance environments, use an appropriate JDBC repository; **changing the storage backend does not replace user/tenant authentication or authorization**.

### Service Using a Server-Verified `memoryKey`

A service can obtain `memoryKey` from a thread directory service only after permission checks:

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

// Actor must be constructed from server-authenticated identity.
record Actor(UUID tenantId, UUID userId) {}

interface ThreadDirectory {
    // Throw if actor lacks permission to send Messages.
    String requireWritableMemoryKey(Actor actor, UUID threadId);

    // Throw if actor lacks permission to clear memory.
    String requireClearableMemoryKey(Actor actor, UUID threadId);
}

@Service
public class ConversationService {

    private final ChatClient chatClient;
    private final ChatMemory chatMemory;
    private final ThreadDirectory threadDirectory;

    public ConversationService(
            ChatClient chatClient,
            ChatMemory chatMemory,
            ThreadDirectory threadDirectory
    ) {
        this.chatClient = chatClient;
        this.chatMemory = chatMemory;
        this.threadDirectory = threadDirectory;
    }

    public String ask(Actor actor, UUID threadId, String question) {
        String memoryKey = threadDirectory
                .requireWritableMemoryKey(actor, threadId);

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        memoryKey
                ))
                .call()
                .content();
    }

    public void clearMemory(Actor actor, UUID threadId) {
        String memoryKey = threadDirectory
                .requireClearableMemoryKey(actor, threadId);
        chatMemory.clear(memoryKey);
    }
}
~~~

**`Actor` must never be built from a `userId` or `tenantId` self-declared in the request body.** The authentication layer must build it from a verified login session or token. Likewise, `ThreadDirectory` must never return `memoryKey` merely because the thread ID exists; it must verify the required permission.

Asking and clearing use **the same internal key**, so when an authorized user clears memory, the application clears the exact conversation used by the Advisor. Calling `clear` does not automatically delete transcripts, Vector Store entries, backups, or other copies.

### Four Concrete Cases

~~~text
A = (Alpha, Lan, Thread 101)  -> key X
B = (Alpha, Lan, Thread 102)  -> key Y
C = (Alpha, Minh, Thread 101) -> key X, if Minh is granted permission
D = (Beta, Huy, Thread 101)   -> key Z
~~~

A and B belong to the same user yet must have separate memory. A and C may share memory per product design when participating in Thread 101. D must be completely isolated because it belongs to a different tenant.

## 8. Conversation ID Lifecycle and Persistent Mapping

If every HTTP request creates a new `memoryKey`, the chatbot cannot continue history:

~~~text
Request 1: Thread 101 -> Key X
Request 2: Thread 101 -> Key Y   (wrong if still the same thread)
Request 3: Thread 101 -> Key Z   (wrong if still the same thread)
~~~

Properly, the mapping is created **when creating the thread**, persisted, and reused:

~~~text
Request 1: Thread 101 -> Key X
Request 2: Thread 101 -> Key X
Request 3: Thread 101 -> Key X
~~~

Lifecycle events to define clearly:

| Event | Appropriate Handling |
| --- | --- |
| Create thread | Generate unique `threadId` and `memoryKey`, save transactionally with initial permissions |
| Rename thread | Keep `memoryKey` if it remains the same conversation |
| Add member | Grant permission; the same thread can share `memoryKey` |
| Revoke member | Block subsequent reads/writes, invalidate permission caches |
| Move thread to another tenant | Controlled data/permission migration workflow, not merely editing display IDs |
| Start new thread | Generate a new `memoryKey` |
| Reset context | Clear the exact `memoryKey` after checking permission |
| Full data deletion | Clean up all related stores per policy, not just `ChatMemory` |
| Application restart | Persistent mapping must still point to the same key |

If you need versioning/epochs to prevent stale requests from writing data back after a clear, design an explicit key or version-check mechanism, especially in multi-instance deployments.

## 9. Partitioning Is Not Just for JDBC

### In-Memory Repository

An `InMemoryChatMemoryRepository` manages data only within a single process. If multiple independent instances share a `memoryKey` while each holds its own in-memory repository, history will diverge across instances. Identical keys **do not automatically synchronize data**.

### JDBC Repository

A shared JDBC store can preserve memory across restarts and instances. However, it does not automatically separate tenants when given the same conversation ID. If the application layer allows Alpha and Beta to both use key X, data will mix despite a persistent backend.

### Dedicated Transcript Store

An application may persist full history for the UI or auditing alongside a windowed `ChatMemory`. The transcript store needs clear filters for tenant, thread, permissions, and ordering. **`ChatMemoryRepository` is not inherently an immutable full transcript**, especially when using `MessageWindowChatMemory`.

### Vector Store Memory

A Vector Store typically stores semantic facts rather than all Messages in chronological order. Its retrieval scope must be defined independently of `ChatMemory`'s `memoryKey`; the next section explores this in detail.

## 10. Partitioning Vector Store by Organization, User, and Thread

A system may store long-term memories:

- **Tenant scope:** internal documents shared with authorized groups.
- **User scope:** personal preferences of an individual user.
- **Thread scope:** decisions and facts belonging solely to one conversation or project.
- **Public data scope:** shared documentation independent of tenant, if policy allows.

For example, Lan once said "I prefer Java examples" in a private thread. If saved as a **personal** preference, the application must consider whether that preference should enter a group chat Prompt where other members might see it reflected in the answer.

~~~mermaid
flowchart TD
    REQ["User question in thread T"] --> AUTH["Authenticate tenant/user/thread"]
    AUTH --> M["ChatMemory by memoryKey T"]
    AUTH --> V["Vector Store with source ACL"]
    V --> F["Filter tenant, scope, user/thread, and permissions"]
    M --> P["Combine recent Message history"]
    F --> P
    P --> MODEL["ChatModel"]
    MODEL --> OUT["Answer"]
~~~

An illustrative memory document might carry metadata:

~~~json
{
  "tenant_id": "alpha",
  "scope": "user",
  "owner_user_id": "lan",
  "thread_id": null,
  "source": "user-confirmed-preference",
  "updated_at": "2026-11-28T00:00:00Z"
}
~~~

This is an **application-proposed structure**, not a mandatory Spring AI schema. Filters must be **genuinely enforced** by the retrieval system, rather than passing a `tenantId` string as a parameter and assuming the vector store restricts results on its own.

Filtering only by tenant risks leaking Lan's private facts into Minh's Prompt within the same organization. Filtering only by user risks mixing work memories across organizations for a user belonging to multiple tenants. **Tenant, scope, and document-level permissions must be evaluated together.**

Vector Store results are usually ranked by semantic relevance, not conversational chronology. Do not treat them as sequential Messages or automatically promote retrieved content to `SystemMessage` role.

## 11. Message Windows and Context Cost

**MessageWindowChatMemory** caps the number of Messages retained per conversation ID. Proper partitioning keeps the window scoped to that thread's Messages, yet does not guarantee important facts remain forever.

Suppose Thread A begins with two Messages:

~~~text
User: I prefer Java examples.
Assistant: I will use Java.
~~~

After many turns exceeding `maxMessages`, those Messages can be evicted. The assistant may forget the Java preference **even though the key is right and the JDBC backend is healthy**. That is a window policy limit, not a partitioning bug.

Moreover, **Message count does not equal token count**. One Message containing a long document can consume more tokens than dozens of short Messages. Measure actual Prompts after Memory Advisor, Retrieval Advisor, and `SystemMessage` are assembled.

Proper partitioning keeps irrelevant information out of the Prompt, reducing wasted tokens and data exposure risk; nevertheless, you still need window limits, selective retrieval, and cost measurement.

## 12. Clear, Data Deletion, and Permissions in Shared Threads

If a user is authorized to reset context, the service may call:

~~~java
chatMemory.clear(memoryKey);
~~~

This operation targets **Messages managed by `ChatMemory` for that key**; it does not automatically erase transcripts, Vector Store embeddings, logs, backups, or data already sent to the model.

For **group threads**, `clear(memoryKey)` wipes the shared history, not just the "personal memory" of the user who clicked the button. Consequently, clear permission should be checked separately from chat permission.

A **"Start a new conversation"** button can create a new thread/`memoryKey` while retaining the old thread per policy. A **"Delete all conversation data"** button requires a broader workflow identifying every scope and storage location to purge. Never map both buttons to a single `clear` call and promise all data is gone.

### Failure When Requests Are In-Flight

If an older request already read history and `ChatMemory.clear` is then invoked, the older request may finish **after `clear`** and write Messages back. To guarantee "immediate effective deletion," use coordination or versioning/epochs and block writes from prior generations. Having the right `memoryKey` alone does not solve race conditions.

## 13. Concurrency and Mid-Flight Permission Changes

Two requests in the same thread may read the same history, execute in parallel, and write Messages in completion order:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant D as ThreadDirectory
    participant M as ChatMemory
    participant L as ChatModel
    A->>D: requireWritableMemoryKey(actorA, threadT)
    D-->>A: Key X
    B->>D: requireWritableMemoryKey(actorB, threadT)
    D-->>B: Key X
    A->>M: get(X)
    B->>M: get(X)
    A->>L: Prompt A
    B->>L: Prompt B
    L-->>B: Response B
    B->>M: add(X, Message B)
    L-->>A: Response A
    A->>M: add(X, Message A)
    Note over M: Write order may differ from arrival order
~~~

If the application needs linear conversation history, serialize per thread, enforce versioning, or use synchronization suitable for multiple instances. **Sharing a conversation ID only selects the same memory; it does not serialize requests.**

Membership permissions can also change while a request is running. If Minh's access is revoked mid-call, the application must define a policy: cancel the request, block returning the response, re-check permissions before writing/exposing data, or allow already-authorized requests to finish. For sensitive data, consider multi-point permission checks and avoid overly stale permission caches.

You cannot recall a Prompt already sent to a provider merely by changing ACLs or calling `clear`; the provider's data-handling and request-cancellation policies are also part of the boundary you must manage.

## 14. Testing Memory Isolation Between Threads

A direct unit test against `ChatMemory` can prove two distinct `memoryKey`s do not mix Messages:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ConversationPartitionTest {

    @Test
    void independentThreadsHaveSeparateMemory() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        String alphaThreadKey =
                "23831cdb-7c3f-466d-a0bd-6e591e272b0e";
        String betaThreadKey =
                "cb3ad33b-7a93-4743-a063-708b64a2a3d0";

        memory.add(alphaThreadKey, List.of(
                new UserMessage("Alpha uses Java.")
        ));
        memory.add(betaThreadKey, List.of(
                new UserMessage("Beta uses Kotlin.")
        ));

        assertEquals(1, memory.get(alphaThreadKey).size());
        assertEquals(1, memory.get(betaThreadKey).size());
        assertTrue(memory.get(alphaThreadKey).get(0)
                .getText().contains("Java"));
        assertTrue(memory.get(betaThreadKey).get(0)
                .getText().contains("Kotlin"));

        memory.clear(alphaThreadKey);

        assertTrue(memory.get(alphaThreadKey).isEmpty());
        assertEquals(1, memory.get(betaThreadKey).size());
    }
}
~~~

This test verifies **`ChatMemory` key-based partitioning**, not whether users are authorized for each key. To verify security, test through `ThreadDirectory`, the service, and authenticated endpoints.

### Test Matrix for a Multi-Tenant Application

| Case | Expected Outcome |
| --- | --- |
| Same user has two private threads | Two distinct `memoryKey`s, no mixed Messages |
| Two tenants share the same display thread ID | Two distinct `memoryKey`s |
| Two users authorized on the same group thread | Can share `memoryKey` per policy |
| User is not a member of the thread | Rejected before `ChatMemory.get` |
| User can ask but cannot clear | Memory clear rejected |
| User whose permission was revoked | Further retrieval blocked per policy |
| Renaming a thread | `memoryKey` mapping does not change unnecessarily |
| Restart with shared JDBC | Mapping and retained Messages still match the right thread |
| Clearing one thread | Other threads do not lose Messages |
| Two concurrent requests on the same thread | Write order follows policy without version confusion |
| Vector Store holds personal memories | Never appears in another user's Prompt against permissions |
| Fact evicted from window | Distinguish memory limit from mapping bug |

### `ChatClient` Integration Testing

When testing Advisors, use a **stub `ChatModel`** to capture the list of Messages passed to the model. For Alpha's request, verify the Prompt **contains no Messages from Beta**, even when both threads share the same display code.

Also test the mapping service across restarts, since regenerating keys arbitrarily causes conversations to lose history even when persisted with JDBC.

## 15. Privacy, Cost, and Operations

Data partitioning must remain consistent across every layer, not only inside a conversation ID generator:

| Topic | Principle |
| --- | --- |
| **Identity** | Use server-managed stable IDs; avoid relying on usernames or thread labels |
| **Authorization** | Authenticate tenant/user and check permissions before read/write/delete |
| **Storage** | Repositories may share a DB, but must never share out-of-scope keys |
| **Vector Store** | Filter by tenant, scope, user/thread, and source ACL |
| **Privacy** | Do not log raw Prompts, sensitive Messages, or secret tokens |
| **Data retention** | Define retention and deletion policies for `ChatMemory`, transcripts, Vector Store, and backups |
| **Cost** | Measure tokens, Message counts, retrieval size, and latency per thread/tenant |
| **Consistency** | One persistent mapping shared across REST, WebSocket, streaming, batch, and clear |

In particular, facts re-injected into a Prompt may be transmitted to the `ChatModel` provider. Just because an application stored data does not mean it is permitted to reuse that data for any user or purpose.

Do not use a shared mutable `HashMap` in a singleton service to hold conversation IDs across requests; pass the key as a **per-call `ChatClient` parameter** so one request never overwrites another request's context.

## 16. Comprehensive Hands-On Exercise

Build a Spring AI chatbot supporting multiple tenants, a shared `ChatClient`, and Memory Advisor.

**Phase A — Identity Design**

1. Create tenants Alpha and Beta; give each tenant two users and two threads.
2. Choose a key strategy: normalized namespace or unique opaque UUID.
3. Design a tenant/thread → `memoryKey` mapping persisted in a database.
4. Define read, write, and delete permissions per user; include at least one group thread.

**Phase B — Connecting `ChatClient`**

1. Configure `MessageChatMemoryAdvisor` with `ChatMemory` and a repository.
2. Implement `ThreadDirectory` checking permissions before returning `memoryKey`.
3. Send two turns on the same thread and verify history continues.
4. Switch to another thread of the same user and verify no data mixes.
5. Send a request from a second member of the group thread and verify shared context when authorized.

**Phase C — Security Verification**

1. Send a request from tenant Alpha to Beta's thread and verify rejection.
2. Have a user with ask permission attempt to clear memory without clear permission.
3. Verify Vector Store documents are retrieved only within the authorized scope.
4. Test a personal preference and verify it is not disclosed to another member of a group thread.
5. Clear one thread's memory and verify other threads retain their data.

**Phase D — Consistency and Cost**

1. Switch to a JDBC repository, restart the application, and verify the `memoryKey` mapping.
2. Simulate two concurrent requests on the same thread and define the ordering policy.
3. Simulate revoking permission or calling `clear` while an older request is still running.
4. Measure Prompt tokens, history Message counts, and latency across different window sizes.

### Self-Assessment Questions

1. Why should a user ID not serve as a shared conversation ID for all of that user's threads?
2. Why must two tenants with the same thread ID still have two distinct `memoryKey`s?
3. Can an unguessable UUID replace authorization checks?
4. In a group thread, what problem can arise if the key embeds a user ID?
5. Which permissions must be checked before calling `ChatMemory.get`, `add`, and `clear`?
6. Why must `memoryKey` be persisted across requests and restarts?
7. Why does a JDBC repository not automatically guarantee tenant isolation if keys are misused?
8. How do you distinguish personal memories from group thread history when using a Vector Store?
9. Why does sharing a `memoryKey` not automatically serialize concurrent requests?
10. Does `ChatMemory.clear` also wipe transcripts, Vector Store entries, and backups?

**Remember:** treat a conversation ID as **the memory address of a logical conversation**, while tenant and user are **the credentials used to determine who is permitted to access that address**. In Spring AI, the application should map tenant/thread to a stable, unique, server-managed `memoryKey`; verify permissions before letting Memory Advisor read or write; and separate shared thread history, personal preferences, and Vector Store semantic memories. That is the foundation for a chatbot that remembers the right person, the right conversation, and the right authorized data scope.
