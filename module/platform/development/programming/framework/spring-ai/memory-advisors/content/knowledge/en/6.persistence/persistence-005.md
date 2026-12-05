# Deleting Conversations with `deleteByConversationId`

## 1. When Do You Need to Delete a Conversation from Memory?

A customer support assistant built with Spring AI may let users open multiple conversations. Each conversation has its own `conversationId`, used by `ChatClient` and the Memory Advisor to retrieve past messages. When a user clicks **"Clear this conversation's memory"**, the application must stop including that conversation's stored messages in prompts on subsequent turns.

Example:

- Conversation `c-101`: the customer asks about delivery, address, and delivery time.
- Conversation `c-102`: the same customer asks about warranty coverage.
- The user chooses to clear the memory of `c-101`.
- Afterward, `c-101`'s memory must be empty; `c-102` must remain intact.

Spring AI provides `ChatMemoryRepository.deleteByConversationId(String conversationId)` to remove the messages stored in the repository under the specified conversation key. This method is useful when a user resets context, a session ends, or the application needs to purge data under a retention policy.

However, **deleting messages from `ChatMemoryRepository` does not automatically delete every copy of the conversation's data**. A system may also have a separate transcript store, Vector Store, summaries, caches, logs, or a Session Memory store. This lesson clarifies those boundaries before you implement a deletion API.

This lesson belongs to the **Persistence** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. Its concepts fit into the learning sequence covering `ChatMemory`, `ChatMemoryRepository`, `ChatClient` Advisors, context window limits, semantic memory, and requirements around privacy, cost, and consistency.

### Objectives

After this lesson, you will be able to:

1. Call `deleteByConversationId` properly, understanding its parameter and outcome.
2. Distinguish `ChatMemory.clear` at the memory layer from `ChatMemoryRepository.deleteByConversationId` at the storage layer.
3. Delete only the conversation that an authenticated user is authorized to manage, without affecting other conversations.
4. Verify deletion results via the repository rather than guessing from model responses.
5. Design workflows for deleting derived data and handling errors/concurrency.
6. Recognize the replacement API in **Spring AI 2.1 Session Memory**.

## 2. What Does `ChatMemoryRepository` Actually Store and Delete?

In the `ChatMemory` API family, the repository is responsible for storing and retrieving a message list by `conversationId`. Its core operations include:

| Method | Meaning | Return |
| --- | --- | --- |
| `findConversationIds()` | List the conversation IDs present in the repository | `List<String>` |
| `findByConversationId(id)` | Fetch stored messages for conversation `id` | `List<Message>` |
| `saveAll(id, messages)` | Overwrite the message list for `id` | `void` |
| **`deleteByConversationId(id)`** | Delete message data belonging to `id` in the repository | **`void`** |

Signature to remember:

```java
void deleteByConversationId(String conversationId);
```

This is a method of the `org.springframework.ai.chat.memory.ChatMemoryRepository` interface. Its name indicates the deletion is scoped to **a single ID**, not a command to wipe all conversations in the repository.

### 2.1. Scope of `conversationId`

`conversationId` is an application-supplied key. There is no guarantee that the string `"123"` belongs to the user calling the API; someone else could guess or send the same string. Therefore:

- Generate IDs scoped by user or tenant, preferring hard-to-guess IDs and server-side ownership mappings.
- Separate the authenticated identity (`principalId`) from the `conversationId` parameter sent by the client.
- Before reading or deleting, verify that **the caller owns or has permission to manage** the conversation.
- Never expose `findConversationIds()` directly on a public API; its result is not automatically filtered by the caller's account.

In multi-tenant applications, a key pattern might look like `tenant-id:conversation-uuid`, yet **embedding the tenant name into the ID does not replace authorization checks**. Ownership tables and data constraints must still be enforced on the server.

### 2.2. Minimal Example

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

repository.saveAll("user-17:chat-a",
    List.of(new UserMessage("I want to learn Spring AI.")));
repository.saveAll("user-17:chat-b",
    List.of(new UserMessage("Explain Vector Store.")));

// Delete exactly one conversation.
repository.deleteByConversationId("user-17:chat-a");

// Records for chat-a have been removed from the repository.
List<?> deletedConversation =
    repository.findByConversationId("user-17:chat-a");

// Records for chat-b are preserved.
List<?> otherConversation =
    repository.findByConversationId("user-17:chat-b");
```

Expected outcome: `deletedConversation.isEmpty()` is `true`, while `otherConversation.size()` is `1`. The example uses an in-memory repository to demonstrate behavior; in a real application, **the deletion call must happen only after authorization checks**. Custom repositories must uphold the interface contract, though error handling, transactions, and nonexistent-ID behavior may differ.

### 2.3. A `void` Return Type — Understanding Its Meaning

`deleteByConversationId(...)` does not return a deleted row count, a list of messages, or a `true/false` flag. Hence you cannot infer:

- How many messages existed before deletion;
- Whether a conversation ever existed;
- Whether copies remain in another database, cache, or external system.

To verify the repository state, read back with `findByConversationId(id)` when no concurrent writes are happening. For system-wide erasure requests, track every step of the derived-data cleanup pipeline.

## 3. Difference Between `ChatMemory.clear` and `deleteByConversationId`

Spring AI exposes two API layers:

```mermaid
flowchart TD
    A["ChatClient + MessageChatMemoryAdvisor"] --> B["ChatMemory"]
    B --> C["MessageWindowChatMemory"]
    C --> D["ChatMemoryRepository"]
    D --> E[("In-memory / JDBC / Redis / ...")]
    F["chatMemory.clear(conversationId)"] --> B
    G["repository.deleteByConversationId(conversationId)"] --> D
```

**`ChatMemory.clear(conversationId)`** clears context at the `ChatMemory` abstraction layer. With a repository-backed `MessageWindowChatMemory`, clearing removes that ID's messages from the underlying storage used by memory.

**`ChatMemoryRepository.deleteByConversationId(conversationId)`** goes directly to the persistence layer. Use it when a service owning the repository needs to delete by ID directly or inspect exact save/retrieval operations.

Example operating through memory:

```java
import org.springframework.ai.chat.memory.ChatMemory;

public class ChatMemoryResetService {
    private final ChatMemory chatMemory;

    public ChatMemoryResetService(ChatMemory chatMemory) {
        this.chatMemory = chatMemory;
    }

    public void resetContext(String verifiedConversationId) {
        chatMemory.clear(verifiedConversationId);
    }
}
```

Example operating directly on the repository:

```java
import org.springframework.ai.chat.memory.ChatMemoryRepository;

public class RepositoryDeletionService {
    private final ChatMemoryRepository repository;

    public RepositoryDeletionService(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public void deleteStoredMessages(String verifiedConversationId) {
        repository.deleteByConversationId(verifiedConversationId);
    }
}
```

Both examples assume `verifiedConversationId` has already passed authorization checks and is the actual ID used by the Advisor. **There is no need to call both `clear` and `deleteByConversationId` to "delete twice"** when both target the same repository. Pick one consistent, access-controlled path; if the application maintains multiple independent data stores, each store needs its own deletion step.

### 3.1. Deletion and Memory Window Eviction Are Different Things

`MessageWindowChatMemory` typically keeps only a fixed number of recent messages, defaulting to 20. When exceeding `maxMessages`, older messages may be evicted from the repository used to construct prompts. This is **context-policy eviction**, not an explicit "user requested to delete the conversation" action.

By contrast, `deleteByConversationId` removes **all messages currently stored for that ID in the repository**, whether new or old, system or user messages. If the system must keep a complete transcript independent of prompt memory, it needs a dedicated archive store; neither eviction nor repository deletion should touch that archive automatically unless an authorized data-deletion workflow calls for it.

### 3.2. Do Not Confuse with `saveAll(id, List.of())`

The primary purpose of `saveAll` is **overwriting the message list**. Even though some implementations might treat an empty list similarly to deletion, the clearest expression of intent when deleting a conversation is still:

```java
repository.deleteByConversationId(conversationId);
```

Do not use an ambiguous overwrite operation in place of the dedicated deletion API in team-maintained code.

## 4. On JDBC, Where Is Data Deleted?

In applications that must persist across restarts, you can use `JdbcChatMemoryRepository` through Spring AI's starter. Maven example (version managed by the Spring AI BOM):

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
```

Gradle Kotlin DSL example:

```kotlin
implementation("org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc")
```

With a valid `DataSource` and appropriate auto-configuration, Spring AI can create a JDBC-backed `ChatMemoryRepository` bean. The table used in the default JDBC implementation is `SPRING_AI_CHAT_MEMORY`. `conversation_id` identifies the message group, and newer Spring AI releases also include `sequence_id` to preserve ordering.

Example schema initialization configuration:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`never` is suitable when operations teams manage schemas using migrations such as Flyway/Liquibase. The default is `embedded`: Spring AI auto-initializes eligible embedded databases; for PostgreSQL/MySQL in test environments, `always` may be used when appropriate. In production, prepare schemas and migrations before deployment; database connection properties are configured via Spring Boot and externalized secrets outside source code.

When the JDBC repository executes:

```java
repository.deleteByConversationId(verifiedConversationId);
```

the operation is scoped to the memory records matching that ID in the repository. It **does not mean**:

- The database dropped tables for other conversations;
- Separate application transcript tables were deleted;
- Data was purged from all backups or logs;
- Memories written to a Vector Store were also deleted;
- Content previously sent to an LLM provider was "recalled" from the provider.

Ordering, atomicity, and transaction mechanics in JDBC must be verified with your exact running repository/dialect; never assume a single transaction spans every data store just because they share the same `conversationId`.

> **Related limitation:** The legacy Chat Memory `JdbcChatMemoryRepository` does not fully persist tool-call/tool-response messages. If your application requires the complete tool-invocation event trail, design additional storage or consider Session Memory. Thus, even before deletion, the JDBC Chat Memory table is not necessarily a complete business transcript.

## 5. Designing an Authorized Deletion API in Multi-User Apps

A typical endpoint looks like:

```http
DELETE /api/conversations/{conversationId}/memory
Authorization: Bearer <access-token>
```

The server needs to know **who is logged in**, **which conversation ID is requested for deletion**, and **whether that person is allowed to delete it**. Service design should enforce authorization before touching the repository.

### 5.1. Service with an Authorization Step

The snippet below is application-level code. The `ConversationAuthorization` interface is **defined by the application**, not a built-in Spring AI API. Its implementation should check permissions against the product's database or access-control system:

```java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.stereotype.Service;

interface ConversationAuthorization {
    // Reject if the caller lacks permission to delete conversationId.
    void requireDeleteAccess(String principalId, String conversationId);
}

@Service
public class ConversationMemoryDeletionService {
    private final ChatMemoryRepository repository;
    private final ConversationAuthorization authorization;

    public ConversationMemoryDeletionService(
            ChatMemoryRepository repository,
            ConversationAuthorization authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    public void deleteMemory(String principalId, String conversationId) {
        authorization.requireDeleteAccess(principalId, conversationId);
        repository.deleteByConversationId(conversationId);
    }
}
```

This snippet intentionally clears only **the memory repository**. For an endpoint that deletes the entire conversation, an orchestrating service must also handle transcripts, summaries, vectors, session logs, and other data sources as required by the business.

### 5.2. Controller Using the Authenticated Identity

```java
import java.security.Principal;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/conversations")
public class ConversationMemoryController {
    private final ConversationMemoryDeletionService deletionService;

    public ConversationMemoryController(
            ConversationMemoryDeletionService deletionService) {
        this.deletionService = deletionService;
    }

    @DeleteMapping("/{conversationId}/memory")
    public ResponseEntity<Void> deleteMemory(
            @PathVariable String conversationId,
            Principal principal) {

        if (principal == null) {
            return ResponseEntity
                .status(HttpStatus.UNAUTHORIZED)
                .build();
        }

        deletionService.deleteMemory(
            principal.getName(), conversationId);

        return ResponseEntity.noContent().build();
    }
}
```

`204 No Content` indicates that the service successfully handled the memory deletion request within its designed scope. It **does not prove** that backups, previously generated model outputs, or every derived data source have been scrubbed.

In the real security layer, enable authentication and endpoint authorization; `Principal` can be supplied by the configured authentication mechanism. Never let unauthenticated guests delete arbitrarily. `ConversationAuthorization` must deny unauthorized access, optionally returning `404` to avoid leaking the existence of other conversations depending on the application's security policy.

### 5.3. Who Is Authorized to "Forget Information"?

Distinguish two types of requests:

| Request | Permission to Verify | Deletion Scope |
| --- | --- | --- |
| "Stop using old messages in future replies." | Permission to edit conversation memory | `ChatMemoryRepository` / active prompt view |
| "Delete this entire chat history." | Conversation deletion permission and retention policy | Transcripts, memory, indexes, summaries, and in-scope copies |
| "Erase my personal data." | Data subject verification and legal obligations | Multiple conversations and data stores identifiable to the subject |
| "Clear caches/summaries but keep the original." | Maintenance permission or product decision | Selected derived stores |

In the UI, button labels must accurately reflect behavior. Calling `deleteByConversationId` and displaying **"Permanently deleted all of your data"** overstates the method's scope.

## 6. Lifecycle of a Deletion and Data Races

The simplest deletion flow looks like:

```mermaid
sequenceDiagram
    participant U as User
    participant API as API/Service
    participant ACL as Authorization Check
    participant Repo as ChatMemoryRepository
    U->>API: DELETE conversationId
    API->>ACL: Check principal + conversationId
    alt Unauthorized
        ACL-->>API: Deny
        API-->>U: 401 / 403 / 404 per policy
    else Authorized
        ACL-->>API: Allow
        API->>Repo: deleteByConversationId(conversationId)
        Repo-->>API: void (done)
        API-->>U: 204 No Content
    end
```

In a real system, however, a `ChatClient` request may be executing **at the same time**:

1. Turn A starts; `MessageChatMemoryAdvisor` reads memory for `c-101`.
2. The user clicks delete and the server runs `deleteByConversationId("c-101")`.
3. Turn A finishes afterward; the Advisor writes the user/assistant messages back to the repository.
4. Memory for `c-101` **reappears** even though the delete API already returned success.

This is a *delete–write race* bug: a successful delete statement does not guarantee data stays empty if another process is still writing to the same ID.

### 6.1. How to Prevent Unintended Resurrection

When the request is to **close/delete a conversation**, you can model state at the application layer:

```text
ACTIVE
  |
  | Owner requests deletion
  v
DELETING -- block new turns / wait for in-flight turns --> DELETED
                                                             |
                                                             v
                                                  Disallow reusing this ID
```

An operational workflow can:

1. Transition the conversation to `DELETING` in a metadata store protected by an appropriate transaction/lock.
2. Reject new requests and coordinate/wait for or cancel in-flight model turns for the conversation.
3. Delete from `ChatMemoryRepository`; proceed to clean up transcripts, summaries, vectors, and caches if included in scope.
4. Record `DELETED` status or a minimal tombstone to prevent recreating the ID, according to data policy.
5. Provide retry/reconciliation if any cleanup step fails.

If the goal is simply to **reset context and continue chatting**, creating new messages after deletion is **expected behavior**. In that case, you can also start a fresh `conversationId` to avoid mixing pre-reset and post-reset state.

### 6.2. Repeated Deletes, Errors, and Idempotency

A `DELETE` API should be designed so repeated requests never cause data loss in other conversations. State-wise, if an ID's data is already empty, subsequent deletes should leave it empty. However:

- The `ChatMemoryRepository` interface does not define HTTP status codes or deleted row counts; the controller decides whether to return `204`/`404` based on policy and ownership.
- A custom repository may throw an exception on connection errors or invalid IDs; never automatically treat every exception as success.
- Never allow a delete query with an empty/null ID or a shared default ID to affect multiple users.
- Across multiple stores, every step must track status, apply safe retries, and capture enough information for reconciliation.

No single ACID transaction spans a JDBC database, a remote Vector Store service, caches, logging pipelines, and network LLM calls. Comprehensive data deletion workflows must handle **partial success**.

## 7. Deleting Across Every Data Layer: Memory, Transcript, Vector, and Summary

A Memory Advisor may store or retrieve from multiple places. `deleteByConversationId` knows only about the `ChatMemoryRepository` it is called on:

```mermaid
flowchart TD
    A["Authenticated deletion request"] --> B["Application deletion orchestrator"]
    B --> C["ChatMemoryRepository: deleteByConversationId"]
    B --> D["Independent transcript/archive: delete per permissions & retention"]
    B --> E["Vector Store: delete related documents/embeddings"]
    B --> F["Summary/cache: delete or invalidate"]
    B --> G["Backup/logs: enforce policy lifecycle"]
    C --> H["Verify, reconcile, record status"]
    D --> H
    E --> H
    F --> H
    G --> H
```

| Data | Deletion Method to Consider | Handled Automatically by `deleteByConversationId`? |
| --- | --- | --- |
| `ChatMemory` window in the target repository | `ChatMemoryRepository.deleteByConversationId(id)` or `ChatMemory.clear(id)` | **Yes**, for that specific repository |
| Full application transcript | Delete by `conversationId` and permissions in separate DAO/repository | **No** |
| Embeddings and documents in Vector Store | Locate document IDs / metadata tagged with the conversation and delete via the Vector Store API | **No** |
| History summaries | Delete summaries in separate storage or mark invalid | **No** |
| Session Memory 2.1 | `SessionService.delete(sessionId)` | **No**, different API and store |
| Cache/CDN/logs/backups | Policy-based retention, invalidation, redaction, and deletion mechanisms | **No** |
| Content previously sent to LLM provider | Subject to provider terms and data policies | **No** |

### 7.1. If Using `VectorStoreChatMemoryAdvisor`

`VectorStoreChatMemoryAdvisor` works with `VectorStore` and can persist semantic memories in its own way. Deleting a conversation ID from JDBC chat memory does not automatically locate and remove embeddings in the Vector Store.

At vector write time, store appropriate metadata, such as:

```json
{
  "tenantId": "tenant-7",
  "conversationId": "c-101",
  "sourceMessageId": "msg-00018",
  "sourceType": "chat-memory",
  "createdAt": "2026-11-28T09:00:00Z"
}
```

This is **application-designed metadata**, not mandatory built-in Spring AI fields. For deletion requests, the application must locate the relevant document IDs via stored indexes/metadata, then call the backend-appropriate Vector Store delete API. Never assume all Vector Stores support metadata-filter deletion identically.

When using `topK` retrieval or token limits, the fact that a memory snippet no longer appears in prompts **does not prove** it was deleted from the vector store.

### 7.2. Transcript Stores Can Hold More Data Than Memory

`ChatMemoryRepository` is not inherently the application's complete history:

- `MessageWindowChatMemory` may evict older messages due to the window.
- Legacy JDBC Chat Memory does not store certain tool-call/tool-result types.
- The application may record streaming chunks, attachments, tool events, metadata, and business state in a dedicated transcript store.

When a user requests **to delete all history**, clearly identify the data to purge from the transcript according to retention policies. Running `deleteByConversationId` on prompt memory alone is insufficient for that requirement.

### 7.3. Privacy and Data Protection

A deletion workflow must consider:

- **Subject scope:** delete only conversations belonging to the authenticated user/tenant; avoid broad table-wide delete statements.
- **Minimization:** never log sensitive message bodies verbatim in deletion access or error logs.
- **Credential security:** API keys, auth tokens, and database connection strings must never appear in responses or error handling.
- **Retention and backups:** define backup retention windows, restoration procedures, and how to prevent deleted data from reappearing after a restore.
- **Operational evidence:** if auditing is required, log an event stating "who requested deletion of what, when, and with what result" using minimal metadata; do not retain chat content just to prove deletion.
- **Legal obligations:** mandatory retention exceptions may exist; the application should disclose scope and retention timelines rather than promising instantaneous erasure of every copy in all circumstances.

## 8. Spring AI 2.1: Equivalent with `SessionService.delete`

**Version note:** Starting in Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked **deprecated**, slated for removal in 3.0. This lesson remains essential for reading and maintaining the legacy API, while new applications should explore **Session Memory**.

Session Memory replaces storing "a message list for a conversation ID" with **a session backed by an event log**, supporting record durability and active-view selection for prompts. It uses the API:

```java
import org.springframework.ai.session.SessionService;

public class SessionDeletionService {
    private final SessionService sessionService;

    public SessionDeletionService(SessionService sessionService) {
        this.sessionService = sessionService;
    }

    public void deleteSession(String verifiedSessionId) {
        sessionService.delete(verifiedSessionId);
    }
}
```

`SessionService.delete(sessionId)` removes **the session and its events** from the Session Repository under the new API contract. `SessionService.deleteExpiredSessions(Instant before)` supports deleting expired sessions by timestamp, though the cleanup schedule must be configured by the application; no automatic scheduler runs by default.

Quick comparison:

| Legacy API: Chat Memory | New API: Session Memory |
| --- | --- |
| `ChatMemory.clear(conversationId)` | `SessionService.delete(sessionId)` |
| `ChatMemoryRepository.deleteByConversationId(conversationId)` | `SessionRepository.delete(sessionId)` or via `SessionService` |
| Repository holds a message list subject to eviction | Session event log; compaction only changes the active view |
| Memory window used to assemble prompts | Session active view used to assemble prompts |
| Does not auto-delete independent transcripts/vectors | Also does not auto-delete independent transcripts/vectors |

**Do not call `deleteByConversationId` expecting it to clear `SessionService`.** The two mechanisms use different repositories, and the legacy JDBC table `SPRING_AI_CHAT_MEMORY` is not automatically read or migrated into Session Memory. When migrating an application, account for legacy data and delete requests against the actual active stores.

In particular, **Session compaction does not mean deleting data**: compaction appends a boundary event to shrink the active view while retaining older events in the log until the session is deleted or retention acts on them.

## 9. Verifying That Deletion Takes Effect

### 9.1. Verifying at the Repository Level

Illustrative test using `InMemoryChatMemoryRepository`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

class ConversationDeletionTest {

    @Test
    void deleteOnlySelectedConversation() {
        ChatMemoryRepository repository =
            new InMemoryChatMemoryRepository();

        repository.saveAll("user-a:chat-1",
            List.of(new UserMessage("Content to delete")));
        repository.saveAll("user-a:chat-2",
            List.of(new UserMessage("Content to keep")));

        repository.deleteByConversationId("user-a:chat-1");

        assertTrue(repository
            .findByConversationId("user-a:chat-1").isEmpty());
        assertEquals(1, repository
            .findByConversationId("user-a:chat-2").size());
    }
}
```

This test verifies **repository scope only**, not authorization or derived data stores. For `JdbcChatMemoryRepository`, add integration tests against the actual deployed database/dialect. If tests span multiple storage containers/services, verify results in each store as well as error-retry rules.

### 9.2. Verifying Through `ChatClient`

To verify behavioral effect:

1. Using conversation ID A, send a message containing an easily verifiable preference.
2. Run a follow-up question turn to confirm the Memory Advisor retrieved that context.
3. Delete A's repository entries through an authorization-checked API.
4. Read A from the repository and confirm an empty list when no concurrent writes occur.
5. Send a new turn with the same ID A. Verify the prompt is built from empty memory before the new turn, after which memory can be populated again from new messages.
6. Repeat with conversation B to ensure deleting A did not affect B.

Do not rely solely on the model's natural-language reply. Models occasionally guess prior info even without memory. The strongest verification at the repository layer is actual stored state and observable prompt structure in a test environment with sensitive data masked.

### 9.3. Test Scenario Matrix

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Delete conversation with messages | Call `deleteByConversationId(A)` then read A | A is empty if no concurrent writes occur |
| Other conversations unaffected | Save A and B, delete only A | B remains intact |
| Repeated deletion | Call delete on A again | B is not accidentally deleted; application handles cleanly |
| Nonexistent ID | Call with a valid ID that has no memory yet | Application handles per repo and API contracts |
| Another user's ID | Call endpoint using a different account | Rejected before the repository is invoked |
| In-flight request | Trigger a race between delete and a `ChatClient` turn | Blocking/coordination prevents unintended reappearance |
| Vectors/summaries present | Save derived copies before deleting | Scoped deletion/invalidation when full erasure is requested |
| JDBC connection error | Simulate DB failure | API does not return false "success"; retries/monitoring active |
| Application restart | Use JDBC repository, delete, then restart | Deleted data does not return from active tables |
| Backup restore | Restore an older snapshot in a controlled test | Policy-compliant replay of deletes/tombstones runs |

## 10. Common Pitfalls

### Pitfall 1 — Right Method Name, Wrong Repository

The application has two `ChatMemoryRepository` beans or points to different database environments. The deletion service hits bean A while `ChatClient` reads from bean B.

**Fix:** inspect bean wiring, `DataSource` configuration, and Advisor setup. Ensure deletion targets the exact repository used by memory.

### Pitfall 2 — Using a Shared Conversation ID

For instance, every request uses `"default"`. Deleting that ID wipes context for many users or mixes their data beforehand.

**Fix:** generate per-conversation, owner-bound IDs on the server, enforce authorization, and never use a global default ID.

### Pitfall 3 — Deleted from Repository, Yet History Still Shows in UI

The UI may read from a separate transcript table. This can be expected behavior if the API is described as "clear recall memory" rather than "delete all history."

**Fix:** clearly distinguish the two product intents. If full data erasure is required, orchestrate deletion across the appropriate stores per policy.

### Pitfall 4 — Old Messages Reappear After Deletion

An in-flight `ChatClient` turn or delayed sync job writes messages back after the delete ran.

**Fix:** manage `DELETING/DELETED` states, block new turns, coordinate in-flight turns, and check idempotency.

### Pitfall 5 — Memory Cleared, Yet Vector Store Still Returns Old Memories

Embeddings were stored independently, outside `ChatMemoryRepository`.

**Fix:** design `conversationId`/`tenantId` metadata, track document ID mappings, and delete/invalidate the corresponding vectors.

### Pitfall 6 — Relying on `void` to Claim Data Was Permanently Erased

`void` is just a return type; it provides no count of deleted copies. A method returning normally does not prove the entire data pipeline was scrubbed.

**Fix:** track per-store outcomes, reconcile, and phrase user notifications accurately within scope.

### Pitfall 7 — Mixing Up Chat Memory and Session Memory APIs

The project uses Spring AI 2.1 Session Advisors, yet deletion code still only calls `ChatMemoryRepository.deleteByConversationId`.

**Fix:** verify which memory and repository types are actually configured. For Session Memory, call `SessionService.delete(sessionId)` after authorization checks.

## 11. Practice Exercises

### Exercise A — Delete One Conversation, Keep the Rest

Create an `InMemoryChatMemoryRepository` and save three conversations:

```text
tenant-1:user-A:conversation-1 → ["Hello", "I am learning Java"]
tenant-1:user-A:conversation-2 → ["Give a Spring AI example"]
tenant-1:user-B:conversation-3 → ["Explain JDBC"]
```

Call `deleteByConversationId("tenant-1:user-A:conversation-1")`. Write a test proving conversation 1 is empty while conversations 2 and 3 remain unchanged. Then attempt to delete conversation 3 using Account A at the service layer: the operation must be rejected **before calling the repository**.

### Exercise B — Reset Context in `ChatClient`

Create a `MessageWindowChatMemory` with `maxMessages(6)` and a `MessageChatMemoryAdvisor`. Send two turns, verify memory recorded the messages, call `chatMemory.clear(conversationId)`, read memory again, and start a new question. Explain why the new turn repopulates memory and how that differs from permanently deleting an entire conversation.

### Exercise C — Multi-Store Deletion

Design a service diagram with three stores: `ChatMemoryRepository` (prompt memory), PostgreSQL transcript (full history), and Vector Store (long-term memory). A user submits "Delete all data for this conversation." Define:

- Owner authentication and conversation state transition to block new writes;
- Which records must be deleted/invalidated in each store;
- How progress is recorded if PostgreSQL succeeds while Vector Store fails;
- How to verify and retry without accidentally deleting other conversations;
- A user-facing message that accurately reflects completion status.

### Self-Check Questions

**1. What parameter does `deleteByConversationId` take?** A `String conversationId`.

**2. Does it return the number of deleted messages?** No, its return type is `void`.

**3. Is `chatMemory.clear(id)` a way to delete at the `ChatMemory` layer?** Yes; with a repository-backed `MessageWindowChatMemory`, it clears memory for that ID.

**4. Does deleting JDBC chat memory delete vector embeddings and separate transcripts?** No.

**5. If an in-flight turn writes messages after deletion, can the repository contain data again?** Yes. Concurrency coordination or a new ID/tombstone is needed depending on product goals.

**6. Which API does Session Memory 2.1 use to delete a session and its events?** `SessionService.delete(sessionId)`.

**7. Is an unguessable ID alone sufficient authorization for deletion?** No. Always verify the caller's permissions.

## 12. References

- [Spring AI Reference — Chat Memory, Conversation IDs, and Storage](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI Reference — ChatClient and Memory Advisors](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI API — SessionService](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionService.html)
- [Spring AI Reference — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)

> **Remember:** `deleteByConversationId(conversationId)` deletes **the messages currently stored for one ID in a specific `ChatMemoryRepository`**. A safe deletion operation must enforce authorization and handle concurrent writes; a comprehensive data-erasure request must also account for transcripts, Session Memory, Vector Stores, summaries, caches, and retention policies.
