# Enforcing the saveAll Contract, Read Order, and Per-Conversation Deletion

> **Chapter:** Memory Customization  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Scope:** Implementing or replacing `ChatMemoryRepository` for `MessageWindowChatMemory` and `ChatClient` Advisors; focusing on `saveAll` semantics, message ordering, exact conversation ID deletion, consistency, and privacy.  
> **Target API branch:** Spring AI **2.0.x**, Java **17+**. Legacy chat memory APIs are marked deprecated as of Spring AI 2.1.0; see section 16.

## 1. Why Custom Repositories Easily Break Even When the App Runs

Suppose you build a Spring AI teaching assistant storing context in your own system instead of a built-in repository. On the first turn, the student says “I am learning Java”. On the next turn, the user asks “What am I learning?”. The model should remember the earlier statement, yet sometimes gives a wrong answer or sees the USER/ASSISTANT order reversed.

Common bugs in hand-written repositories:

- `saveAll` is implemented as **append** instead of **replace**, causing the message window to grow unboundedly and old turns to repeat.
- `findByConversationId` queries by descending timestamp, turning history from **oldest → newest** into **newest → oldest**.
- `deleteByConversationId` deletes all data for a user/tenant or collection rather than only one conversation ID.
- Reading a nonexistent conversation returns `null`, causing `MessageWindowChatMemory` to fail when processing the list.
- `saveAll` deletes old records and inserts new ones **without a transaction**, exposing an empty or half-written snapshot.
- Two concurrent requests for the same conversation ID read the same stale state and overwrite each other (**lost update**).

These bugs often stay hidden when testing only a single sequential call. A custom repository must therefore be evaluated as a **data contract**, not merely four database methods.

**Lesson objective:** understand and accurately implement the `ChatMemoryRepository` methods, verify snapshot replacement, ordering, and ID isolation, and then address transactions, serializers, concurrency, retention, and `ChatClient` integration.

## 2. Responsibility Boundary: ChatMemory vs. ChatMemoryRepository

```mermaid
flowchart TD
    USER["Request + conversationId"] --> CLIENT["ChatClient"]
    CLIENT --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> MEMORY["MessageWindowChatMemory<br/>merge + eviction"]
    MEMORY --> REPO["ChatMemoryRepository<br/>find / saveAll / delete"]
    REPO --> STORE[("RAM / SQL / NoSQL / custom backend")]
    CLIENT --> MODEL["ChatModel"]
    MODEL --> CLIENT
```

| Component | What Does It Decide? | Example |
| --- | --- | --- |
| `ChatMemory` | How memory is added, retrieved, and cleared per conversation | `add`, `get`, `clear` |
| `MessageWindowChatMemory` | Which messages are retained and when old turns are evicted | `maxMessages(6)`, keeping system messages |
| `ChatMemoryRepository` | How the current snapshot is stored, read, and deleted | `saveAll`, `findByConversationId` |
| `MessageChatMemoryAdvisor` | When to read/write memory during `ChatClient` calls | Passing `ChatMemory.CONVERSATION_ID` |
| `VectorStoreChatMemoryAdvisor` | Retrieving memories by semantic similarity | Vector search; does not replace ordered repository |

**Separation of responsibilities is a key design principle:** the repository must never truncate history by `maxMessages`, flip message roles, or decide to “append” on `saveAll`. Memory rules belong to `ChatMemory`; the repository must store **the exact current snapshot list requested by the layer above**.

Switching backends from RAM to JDBC or NoSQL must never cause the same `memory.add(...)` calls to return a different sequence. If you want a policy that preserves full transcripts or long-term summaries, design a **separate history/memory store** instead of silently changing the semantics of `ChatMemoryRepository`.

## 3. The Java Contract of ChatMemoryRepository

In Spring AI 2.0.x, the `org.springframework.ai.chat.memory.ChatMemoryRepository` interface defines four methods:

```java
package org.springframework.ai.chat.memory;

import java.util.List;
import org.springframework.ai.chat.messages.Message;

public interface ChatMemoryRepository {

    List<String> findConversationIds();

    List<Message> findByConversationId(String conversationId);

    void saveAll(String conversationId, List<Message> messages);

    void deleteByConversationId(String conversationId);
}
```

| Method | Core Contract | Design Requirements to Verify |
| --- | --- | --- |
| `findConversationIds()` | List conversation IDs stored by the repository | Never expose other tenants' IDs on public APIs; keep empty-snapshot semantics consistent |
| `findByConversationId(id)` | Read the message list for that exact ID | **Preserve oldest → newest order**; return an empty list when absent, never `null` |
| `saveAll(id, messages)` | **Replace all** existing messages for the ID with the given list | Do not append or re-order; replacement should be atomic in the backend |
| `deleteByConversationId(id)` | Delete memory data for that exact ID | Do not delete other conversations; repeated calls must cause no out-of-scope side effects |

Javadoc 2.0.1 explicitly states that `saveAll` **replaces all existing messages** for the conversation ID. This is the single most critical requirement for integrating with `MessageWindowChatMemory`.

### 3.1. Distinguishing the Repository API from the Memory API

```java
// ChatMemory: knows how to append new messages and apply window policies.
memory.add(conversationId, List.of(new UserMessage("U2")));
List<Message> context = memory.get(conversationId);
memory.clear(conversationId);

// Repository: operates directly on the stored snapshot.
repository.saveAll(conversationId, snapshot);
List<Message> stored = repository.findByConversationId(conversationId);
repository.deleteByConversationId(conversationId);
```

**Never call `repository.saveAll` when you only want to “append one new message”** without constructing the full snapshot yourself; use `memory.add` instead. If both application code and `MessageChatMemoryAdvisor` write the same turn, history will duplicate.

## 4. saveAll Means Snapshot Replacement, Not Append

Suppose before writing, the repository holds:

```text
conversation A:
position=0 USER      "U1: I am learning Java"
position=1 ASSISTANT "A1: Let's start with classes"
```

A developer calls:

```java
repository.saveAll("A", List.of(
        new UserMessage("U2: I am learning Spring AI"),
        new AssistantMessage("A2: Let's study ChatMemory")));
```

**Correct result:**

```text
conversation A:
position=0 USER      "U2: I am learning Spring AI"
position=1 ASSISTANT "A2: Let's study ChatMemory"
```

**Incorrect result if the repository appends:**

```text
USER "U1" -> ASSISTANT "A1" -> USER "U2" -> ASSISTANT "A2"
```

Under **`ChatMemoryRepository.saveAll`**, keeping U1/A1 is wrong because the caller requested **snapshot replacement**. If the application wants to keep both turns, it should call:

```java
memory.add("A", List.of(
        new UserMessage("U2: I am learning Spring AI"),
        new AssistantMessage("A2: Let's study ChatMemory")));
```

`MessageWindowChatMemory.add` will read the old snapshot, append the new turn, apply the window policy, and finally call `repository.saveAll("A", processedMessages)`.

### 4.1. Why Is This Rule Tightly Coupled to Eviction?

Example with `maxMessages=4`:

```text
Before: [U1, A1, U2, A2]
Add   : [U3, A3]
After memory processing: [U2, A2, U3, A3]
saveAll(id, [U2, A2, U3, A3])  // replace, only 4 messages remain
```

If the repository treats `saveAll` as **append**, physical storage can turn into:

```text
[U1, A1, U2, A2, U2, A2, U3, A3]
```

The next read returns eight messages even though `maxMessages` is four. This bug is **the repository breaking memory's contract**, not a failure of the eviction algorithm.

### 4.2. Empty Snapshots and Delete Commands

`saveAll(id, List.of())` logically means **the current snapshot has no messages**. `deleteByConversationId(id)` explicitly expresses **removing the conversation from the repository**. The interface does not mandate that all backends represent empty snapshots identically in `findConversationIds()`.

In the example repository in section 7, we choose:

- `saveAll(id, List.of())` stores a key `id` mapped to an empty list.
- `findByConversationId(id)` returns `[]`.
- `findConversationIds()` **still includes id** because the key exists.
- `deleteByConversationId(id)` removes the key completely, and `findConversationIds()` no longer lists id.

This is a **policy specific to the example**, not a universal requirement across all backends. Regardless of implementation, reading back after `saveAll(id, [])` must never resurrect old messages.

## 5. Read Order: Oldest to Newest

For chat messages, order carries **meaning**. Consider a conversation:

```text
1. USER:      "I am learning JDBC."
2. ASSISTANT: "I will help you."
3. USER:      "I am switching to Spring AI."
4. ASSISTANT: "Okay, let's study Spring AI."
```

If the repository returns them reversed:

```text
ASSISTANT "Okay, let's study Spring AI."
USER      "I am switching to Spring AI."
ASSISTANT "I will help you."
USER      "I am learning JDBC."
```

The LLM receives inverted cause-and-effect history, potentially treating JDBC as the newest plan or failing due to invalid role sequencing. Per Spring AI 2.0 Upgrade Notes, chat memory repositories standardize on **oldest-to-newest**; an older MongoDB reverse-ordering bug was fixed.

### 5.1. Do Not Rely Solely on Timestamps in SQL Storage

In some databases, two messages written close together share identical timestamps due to low clock precision. That is why `JdbcChatMemoryRepository` in Spring AI 2.0.x uses a **`sequence_id`** column to guarantee reliable ordering within each conversation.

A custom schema can apply the same principle:

| conversation_id | position | message_type | text |
| --- | ---: | --- | --- |
| A | 0 | USER | U1 |
| A | 1 | ASSISTANT | A1 |
| A | 2 | USER | U2 |
| A | 3 | ASSISTANT | A2 |

The query should be equivalent to:

```sql
SELECT message_payload
FROM app_chat_memory
WHERE conversation_id = :conversationId
ORDER BY position ASC;
```

**Do not** use `ORDER BY created_at DESC` for prompt history. **Do not** run `SELECT ...` without `ORDER BY` and assume the database returns rows in insertion order.

### 5.2. Preserving Roles and Message Structure

Beyond ordering, the repository must preserve every part of a message that the application actually uses:

- Roles: `USER`, `ASSISTANT`, `SYSTEM`, and `TOOL` when supported by the backend.
- Text and required metadata; never merge two messages into one string.
- Tool call IDs, tool arguments, tool responses, and multimodal content if the application replays them.
- Order across messages **and** order across content parts if the version supports structured content.

Never write a serializer that only calls `message.getText()` and reconstructs every row as a `UserMessage`. That destroys roles and metadata and can break tool loops. If the backend does not fully support a message type, **reject unsupported inputs or document the limitation explicitly**, rather than silently truncating content when business requirements demand full fidelity.

## 6. Deleting the Exact Conversation Without Touching Others

Suppose two students A and B share one `ChatMemoryRepository`:

```text
tenant-1:user-A:thread-7 => [UA1, AA1]
tenant-1:user-B:thread-3 => [UB1, AB1]
```

Calling:

```java
repository.deleteByConversationId("tenant-1:user-A:thread-7");
```

The expected result is that A's memory is deleted while **B remains unchanged**. Dangerous bugs include:

- SQL `DELETE FROM app_chat_memory` missing `WHERE conversation_id = ?`.
- Using `WHERE user_id = ?`, wiping **all threads of A** when only one thread was targeted.
- Matching only the raw thread ID `"thread-7"`, accidentally hitting a same-named thread in another tenant.
- Omitting authorization checks, letting a user supply someone else's conversation ID to delete.

`ChatMemory.clear(id)` normally delegates to `repository.deleteByConversationId(id)` and **does not delete vector documents** stored elsewhere by `VectorStoreChatMemoryAdvisor`. Nor does it automatically purge full history archives, logs, or backups.

**Authorization must live at the API/service layer before calling the repository.** `conversationId` is a data key, not proof that the caller is permitted to view/delete it. `findConversationIds()` must be treated as a sensitive administrative capability.

## 7. Writing a Contract-Compliant In-Memory Repository

This example clearly illustrates every operation. It uses `ConcurrentHashMap` and an **immutable snapshot list** to prevent callers from mutating the list after saving. This implementation is for learning and testing; **it does not survive restarts and does not by itself prevent lost updates at the memory layer**.

```java
package com.example.memory;

import java.util.List;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class SnapshotInMemoryChatMemoryRepository
        implements ChatMemoryRepository {

    private final ConcurrentMap<String, List<Message>> conversations =
            new ConcurrentHashMap<>();

    @Override
    public List<String> findConversationIds() {
        // Sort so admin/test APIs return deterministic results in this example.
        return conversations.keySet().stream().sorted().toList();
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        String id = requireId(conversationId);
        return conversations.getOrDefault(id, List.of());
    }

    @Override
    public void saveAll(String conversationId, List<Message> messages) {
        String id = requireId(conversationId);
        Objects.requireNonNull(messages, "messages");
        if (messages.stream().anyMatch(Objects::isNull)) {
            throw new IllegalArgumentException(
                    "messages cannot contain null elements");
        }

        // IMPORTANT: put REPLACES the entire snapshot; do not append.
        // List.copyOf preserves order and prevents list mutation.
        conversations.put(id, List.copyOf(messages));
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        conversations.remove(requireId(conversationId));
    }

    private static String requireId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId must not be null or blank");
        }
        return id;
    }
}
```

### 7.1. Why Each Line Matters

| Line / Trait | Benefit | Limitation |
| --- | --- | --- |
| `put(id, List.copyOf(messages))` | Atomically swaps the whole list snapshot at one key; preserves element order | Does not guarantee inner `Message`/metadata objects are deeply immutable |
| `getOrDefault(id, List.of())` | Returns `[]` when ID does not exist; never null | Does not tell whether the ID belongs to the calling user |
| `remove(id)` | Deletes exactly one key; repeated calls never touch other IDs | Does not purge logs/backups/vector stores |
| `keySet().stream().sorted()` | Deterministic ID list for tests | No built-in authorization or pagination for large stores |
| `ConcurrentHashMap` | Protects single map operations across threads | **Does not** make read–merge–saveAll atomic |
| `requireId` | Rejects null/blank IDs, preventing accidental unscoped pooling | Does not verify ID ownership |

`List.copyOf` copies only the **list wrapper**, not each individual `Message`. If the application mutates a message's `metadata` after calling `saveAll`, stored data may change unexpectedly depending on message design. Real persistence requires a codec that preserves structure and snapshot semantics without leaking mutable references.

**Intentional difference from some real repositories:** the example keeps the key on `saveAll(id, List.of())`. This is one way to represent an empty snapshot; if the product prefers deleting the key, define and test its impact on `findConversationIds()` explicitly. Never let a subsequent read return old messages.

### 7.2. Trying It with ChatMemory

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemoryRepository repository =
        new SnapshotInMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(4)
        .build();

String a = "tenant-1:user-A:thread-7";
memory.add(a, List.of(
        new UserMessage("U1"),
        new AssistantMessage("A1")));
memory.add(a, List.of(
        new UserMessage("U2"),
        new AssistantMessage("A2")));

// After 2 turns: [U1,A1,U2,A2].
System.out.println(memory.get(a).size()); // 4

memory.add(a, List.of(
        new UserMessage("U3"),
        new AssistantMessage("A3")));

// Memory runs eviction, repository REPLACES snapshot:
// [U2,A2,U3,A3], still 4 messages.
System.out.println(memory.get(a).size()); // 4

memory.clear(a);
System.out.println(memory.get(a).isEmpty()); // true
```

With `maxMessages=4` and no `SystemMessage`, the example demonstrates U1/A1 being evicted cleanly as a whole turn when U3/A3 are added. Only when the repository performs **replace** properly and preserves ordering can `MessageWindowChatMemory` maintain the intended window.

## 8. Integrating the Custom Repository into Spring Boot and ChatClient

In a Spring Boot app with a corresponding model starter, register `ChatMemoryRepository` and `ChatMemory` as beans:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomMemoryConfiguration {

    @Bean
    ChatMemoryRepository customChatMemoryRepository() {
        return new SnapshotInMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder.defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Then pass the ID **per request**:

```java
String conversationId = "tenant-1:user-A:thread-7";

String answer = chatClient.prompt()
        .user("What did I just say I am learning?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Prerequisites: `ChatClient.Builder` is provided by a model starter, and `conversationId` comes from a service that verified ownership. In apps with multiple `ChatMemoryRepository` beans, use `@Qualifier` or register a single primary repository; **do not assume** Spring automatically picks the right store when multiple backends are declared.

**Never instantiate a new repository per request**. If every user prompt calls `new SnapshotInMemoryChatMemoryRepository()`, messages end up in separate maps even with the same ID. To share across instances and survive restarts, swap in a shared persistent backend.

## 9. Contract Unit Tests Instead of Testing Only LLM Answers

A repository must be tested **independently of any model**. LLM output is non-deterministic, so never treat model reply strings as proof that `saveAll` works. With JUnit 5, verify snapshots directly:

```java
package com.example.memory;

import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class ChatMemoryRepositoryContractTest {

    private final ChatMemoryRepository repository =
            new SnapshotInMemoryChatMemoryRepository();

    @Test
    void saveAllReplacesExistingSnapshot() {
        String id = "test:replace";
        repository.saveAll(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")));

        repository.saveAll(id, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")));

        assertEquals(List.of("U2", "A2"),
                texts(repository.findByConversationId(id)));
    }

    @Test
    void readKeepsTheOriginalChronologicalOrder() {
        String id = "test:order";
        repository.saveAll(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1"),
                new UserMessage("U2"),
                new AssistantMessage("A2")));

        List<Message> actual = repository.findByConversationId(id);

        assertEquals(List.of("U1", "A1", "U2", "A2"), texts(actual));
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                actual.stream().map(Message::getMessageType).toList());
    }

    @Test
    void deleteOnlyOneConversationAndCanBeRepeated() {
        String a = "test:A";
        String b = "test:B";
        repository.saveAll(a, List.of(new UserMessage("secret-A")));
        repository.saveAll(b, List.of(new UserMessage("safe-B")));

        repository.deleteByConversationId(a);
        repository.deleteByConversationId(a);

        assertEquals(List.of(), repository.findByConversationId(a));
        assertEquals(List.of("safe-B"),
                texts(repository.findByConversationId(b)));
        assertFalse(repository.findConversationIds().contains(a));
        assertTrue(repository.findConversationIds().contains(b));
    }

    @Test
    void readMissingIdAndSaveEmptySnapshot() {
        String id = "test:empty";
        assertEquals(List.of(), repository.findByConversationId(id));

        repository.saveAll(id, List.of(new UserMessage("old")));
        repository.saveAll(id, List.of());

        assertEquals(List.of(), repository.findByConversationId(id));
        // Example repository rule: empty-list key still remains present.
        assertTrue(repository.findConversationIds().contains(id));
    }

    @Test
    void savedSnapshotIsIndependentFromCallerList() {
        String id = "test:copy";
        List<Message> input = new ArrayList<>();
        input.add(new UserMessage("U1"));
        repository.saveAll(id, input);

        input.clear();
        assertEquals(List.of("U1"),
                texts(repository.findByConversationId(id)));
        assertThrows(UnsupportedOperationException.class,
                () -> repository.findByConversationId(id)
                        .add(new UserMessage("unexpected")));
    }

    private static List<String> texts(List<Message> messages) {
        return messages.stream().map(Message::getText).toList();
    }
}
```

**What each test catches:**

- `saveAllReplacesExistingSnapshot` catches the very common append bug.
- `readKeepsTheOriginalChronologicalOrder` catches reversed or timestamp-misordered reads.
- `deleteOnlyOneConversationAndCanBeRepeated` catches accidental cross-tenant/thread deletion and verifies idempotency under the example policy.
- `readMissingIdAndSaveEmptySnapshot` clarifies missing-ID and empty-snapshot states.
- `savedSnapshotIsIndependentFromCallerList` catches holding mutable references to caller-owned lists.

Never assert only on `size()`. Four messages ordered as `[A2,U2,A1,U1]` still fail the contract. Assert **content, roles, order, and ID scoping**.

### 9.1. Integration Test with MessageWindowChatMemory

```java
@Test
void windowEvictsWholeTurnsAndRepositoryKeepsNewSnapshot() {
    ChatMemoryRepository repository =
            new SnapshotInMemoryChatMemoryRepository();
    ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(4)
            .build();

    String id = "test:window";
    memory.add(id, List.of(
            new UserMessage("U1"), new AssistantMessage("A1")));
    memory.add(id, List.of(
            new UserMessage("U2"), new AssistantMessage("A2")));
    memory.add(id, List.of(
            new UserMessage("U3"), new AssistantMessage("A3")));

    assertEquals(List.of("U2", "A2", "U3", "A3"),
            repository.findByConversationId(id)
                    .stream().map(Message::getText).toList());
    memory.clear(id);
    assertEquals(List.of(), repository.findByConversationId(id));
}
```

Place this test in a JUnit 5 class importing `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `UserMessage`, `AssistantMessage`, `Message`, `List`, and `assertEquals`. This proves the repository works properly with Spring AI eviction without an API key or live model.

### 9.2. Reusing the Same Test Suite Across Backends

When moving from RAM to JDBC, MongoDB, Redis, or a custom backend, run **the exact same contract tests** parameterized with that backend's repository factory. For persistent backends, also add:

- Re-reading after constructing a fresh repository instance pointing to the **same** database.
- Transaction testing by injecting a failure between delete and insert.
- Two instances and two independent conversation IDs.
- Serializer round-trip tests for System/USER/ASSISTANT and tool/media messages if needed.
- Paging/retention and deletion tests under real tenant scoping.

Never rely solely on mocking `ChatMemoryRepository` when the goal is verifying that the backend preserves order and durability.

## 10. Real Persistence Design: Snapshot Replacement Must Be Atomic

A `ConcurrentHashMap.put` swaps a value in RAM instantaneously. In a relational database, `saveAll` is often implemented via multiple SQL statements replacing old rows with a new list. Without wrapping them in **one transaction**, readers can observe an empty snapshot or partial rows if the operation fails mid-way.

### 10.1. Illustrative Schema for a Custom Repository

```sql
-- ILLUSTRATIVE DDL for learning the contract, NOT Spring AI JDBC's schema.
CREATE TABLE app_chat_memory (
    conversation_id VARCHAR(256) NOT NULL,
    position BIGINT NOT NULL,
    message_type VARCHAR(32) NOT NULL,
    message_payload TEXT NOT NULL,
    PRIMARY KEY (conversation_id, position)
);
```

`message_payload` must serialize all fields supported by the application: content, metadata, and tool/media parts if applicable. Never assume storing only `message_type` and `getText()` suffices for every model.

For snapshot `[U1, A1, U2, A2]`, `position` numbering is:

```text
position = 0, 1, 2, 3
```

On read:

```sql
SELECT position, message_type, message_payload
FROM app_chat_memory
WHERE conversation_id = :conversationId
ORDER BY position ASC;
```

Within the same conversation ID, the repository must return the list in positional order. `ORDER BY timestamp ASC` is not always equivalent: two messages can share identical timestamps and lose deterministic tie-breaking.

### 10.2. Transaction Structure for saveAll

```sql
-- SQL pseudocode: run the entire snapshot replacement inside one transaction.
BEGIN;

DELETE FROM app_chat_memory
WHERE conversation_id = :conversationId;

-- Insert EACH message in the new list, positions 0 .. N-1.
INSERT INTO app_chat_memory
    (conversation_id, position, message_type, message_payload)
VALUES
    (:conversationId, :position0, :messageType0, :payload0);

-- ... insert rows for every remaining message ...

COMMIT;
```

If any insert fails, **ROLLBACK the transaction** so a half-written snapshot is never exposed. In Spring, a custom repository can use `@Transactional` on the write method (when properly Spring-managed) or `TransactionTemplate` to demarcate boundaries explicitly.

**Caution:** the snippet above illustrates **atomic snapshot replacement within a single `saveAll` call**; it does not yet solve concurrent read–modify–write across two `ChatMemory.add` calls (section 11). Also avoid code wrapped in an outer transaction whose delete/insert queries accidentally execute on separate connections or autocommit sessions.

### 10.3. Why You Must Know the Schema Version

Spring AI `JdbcChatMemoryRepository` in the 2.0.x branch uses a `sequence_id` column to ensure ordering; migrating from older schemas must follow Spring AI Upgrade Notes. The SQL example in this section **does not replace the library schema** and must never be executed against an existing `SPRING_AI_CHAT_MEMORY` table without reading migration documentation.

If the project's requirements are already met by an existing JDBC/NoSQL repository, **prefer the officially supported implementation** rather than copying schemas and writing custom serializers. Customize only when encryption, storage backends, data residency, partitioning, or audit requirements truly demand it.

### 10.4. findConversationIds in a Message-Row Schema

A table holding only **message rows** cannot represent a conversation whose snapshot is empty while the ID still exists. When `saveAll(id, List.of())` runs, zero rows remain for that ID; `SELECT DISTINCT conversation_id` will not return it.

This **differs from the RAM repository policy in section 7**, where we intentionally kept the key with an empty list. Clarify the requirement:

- If `findConversationIds()` only needs to list IDs **currently holding messages**, this table works as is.
- If you must distinguish “thread exists with empty memory” from “thread never existed,” store thread metadata in a **separate conversation table** or status record.
- For authorization and account/thread deletion, **never infer ownership solely from message rows**; use an authoritative ownership table with proper access control.

Different physical representations must never cause `findByConversationId` to return old messages after `saveAll(id, [])`.

## 11. Concurrent Writes: Atomic saveAll Still Allows Lost Updates

The `ChatMemoryRepository` contract only defines:

```java
void saveAll(String conversationId, List<Message> messages);
```

It accepts no `expectedVersion` or `etag` for the read snapshot. In `MessageWindowChatMemory.add`, the logical steps are:

```text
get(id) -> merge existing + new -> trim window -> saveAll(id, snapshot)
```

Suppose two requests A and B target the same conversation ID:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Repository
    A->>R: findByConversationId() -> [U1,A1]
    B->>R: findByConversationId() -> [U1,A1]
    A->>A: Merge [U2,A2]
    B->>B: Merge [U3,A3]
    A->>R: saveAll([U1,A1,U2,A2])
    B->>R: saveAll([U1,A1,U3,A3])
    Note over R: Final snapshot loses [U2,A2]
```

Each `saveAll` may be completely atomic and obey **replace semantics**, yet the overall workflow **does not preserve both updates**. That is a **coordination-layer lost update**, which neither `ConcurrentHashMap` nor putting `synchronized` on `saveAll` alone can fix.

### 11.1. Distinguishing Guarantee Levels

| Guarantee | Example | How to Achieve |
| --- | --- | --- |
| **Atomic replace** | No half-old/half-new snapshot | Atomic `put` or transaction wrapping `DELETE + INSERT` |
| **Read-after-write** | Caller immediately reads back what it just wrote | Appropriate backend consistency/transaction |
| **No lost update** | Two turns on the same ID do not overwrite each other | Serialize entire read–modify–write or version check |
| **Per-conversation ordering** | U2/A2 must precede U3/A3 per business rules | Queue/lock/authoritative sequence ID |
| **Idempotent retry** | Re-sending the same requestId does not store twice | Per-**turn** key, retry state |
| **No resurrection after delete** | Stale request cannot rewrite deleted memory | `DELETING/DELETED` status, version/epoch, write blocking |

### 11.2. Architectural Remedies

- **Single-instance demo:** serialize all memory operations per conversation ID at the service layer. Putting `synchronized` on `saveAll` alone is **not enough**.
- **Multi-instance:** use an ID-partitioned queue, a distributed lock with proper lease and fencing tokens, or DB transactions locking the thread/snapshot record.
- **Optimistic concurrency:** add a version column on the backend and enforce **compare-and-set** against the version the caller read. Because `saveAll` lacks an `expectedVersion` parameter, this requires an extended API and a different invocation strategy—it cannot simply be dropped into current `MessageWindowChatMemory` for every scenario.
- **Session/event architecture:** if you need **every turn** stored with idempotency, ordering, and tool events, consider Session Memory in newer Spring AI; it cleanly separates an append-only event log from the context view.

**Never confuse an idempotency key with a conversation ID.** A conversation spans many turns; `requestId`/`turnId` must identify each logical turn to prevent duplicate writes when retrying after timeouts.

## 12. Deleting During In-Flight Requests and Privacy

Even when `deleteByConversationId` deletes the exact ID, data can still **reappear**:

```text
T1: Request A is calling the model for conversation X
T2: User requests deletion of X
T3: Repository.deleteByConversationId(X) succeeds
T4: Model for A returns result
T5: MessageChatMemoryAdvisor writes USER/ASSISTANT for X back
```

To prevent this, the application needs a **thread status source of truth**:

```text
ACTIVE -> DELETING -> DELETED
             |
             +--> DELETE_FAILED (controlled retry)
```

For `DELETING` or `DELETED` threads, the API must reject new requests and handle in-flight requests per policy. In multi-instance systems, use fencing tokens/epochs or version checks at write time so stale requests cannot “resurrect” data after deletion.

### 12.1. Deleting One Conversation vs. Deleting All User Data

`deleteByConversationId(id)` only deletes **one conversation** inside that repository. It does not automatically cover:

- Other conversations owned by the same user.
- Full transcript archives and audit/event logs.
- `VectorStore` entries containing embeddings written by `VectorStoreChatMemoryAdvisor`.
- Caches, search indexes, exported files, replicas, and backups.
- Thread metadata and ownership records in business databases.

When a user requests **account deletion**, the backend must enumerate authorized scope from a **trusted ownership source**, never blindly iterating `repository.findConversationIds()` and deleting all IDs; that method may list other tenants' IDs.

Deleting from the repository **does not prove data has vanished immediately from backups**. Retention policies must specify guarantees, deletion SLAs, and procedures to avoid restoring deleted data during backup recovery.

### 12.2. Preventing ID Leaks in Logs and APIs

Conversation IDs can leak user or tenant identities if built from emails, phone numbers, or real names. Prefer opaque/random IDs mapped to ownership on the backend, and minimize plaintext logging. Never substitute UUIDs for authorization: **knowing an ID does not grant permission to read or delete it**.

If the repository exposes `findConversationIds()`, restrict it to authorized administrative paths; never expose this full list directly to end-user controllers.

## 13. Serialization and Backend Boundaries

Repositories may use SQL, document databases, key-value stores, or internal APIs. Every codec must pass **round-trip** verification:

```text
Message -> encode -> store -> read -> decode -> Message'
```

The requirement is that `Message'` preserves all meaningful fields of the original `Message`.

| Data Aspect | Impact If Lost | Required Test |
| --- | --- | --- |
| `MessageType` | SYSTEM/ASSISTANT flips to USER | Assert roles after round-trip |
| Text and Unicode encoding | Corrupted accented text, emojis, special characters | Compare UTF-8 content |
| `position/sequence` order | Scrambled conversation or mixed turns | Assert ordering over 4–20 messages |
| Message metadata | Lost timestamps, provenance, request IDs | Compare supported fields |
| Tool call IDs, arguments, tool responses | Cannot replay tool workflows | Test tool payloads when backend supports them |
| Media/multipart content | Lost image/audio parts | Test payload or fail explicitly |
| Schema/codec version | Old data unreadable after upgrade | Migration and backward-compatibility tests |

If the current version does not support a message type, **document the limit and fail safely**. Never silently drop tool responses so that on the next turn the model sees an assistant tool call without its matching response.

Some legacy chat memory repositories have limitations around tool calls or media. By default in Spring AI 2.0.x, `MessageChatMemoryAdvisor` sits **outside** `ToolCallingAdvisor`, so it typically records only the USER message and final ASSISTANT response, avoiding requiring the backend to store intermediate tool events. If the application needs all events for replay/audit, consider an event store or Session Memory rather than forcing a snapshot-contract repository into that role.

## 14. Observability, Failures, and Operational Testing

Monitor three dimensions: **data correctness, performance, and access scope**.

| Metric / Signal | Purpose | Avoid |
| --- | --- | --- |
| `saveAll_latency_ms` and write errors | Detect slow backends or failed commits | Logging entire message lists |
| `read_latency_ms` / `delete_latency_ms` | Track retrieval/deletion speed | Logging raw IDs containing PII |
| `snapshot_message_count` | Catch accidental append or abnormal growth | Treating message count as token count |
| `order_violation_count` | Detect out-of-order reads | Skipping tests because the model “still answered” |
| `concurrent_write_conflict` | Measure lost updates/version conflicts | Skipping idempotent retries |
| `delete_retry_count` / `resurrection_detected` | Catch partial deletes and post-delete writes | Reporting full deletion while other stores retain data |
| `conversation_scope_violation` | Detect cross-tenant access attempts | Exposing personal IDs/metadata in logs |
| `token_usage` and `model_calls` | Track costs as memory grows or retries fire | Inferring cost solely from `message.size()` |

### 14.1. Failure Paths to Intentionally Inject in Tests

1. **Crash between DELETE and INSERT** in `saveAll`: transaction rolls back, old snapshot stays intact or error state is recorded; no half-written snapshot appears.
2. **Read-after-write** from another connection: order matches the committed `saveAll` list.
3. **Same ID, two writers**: conflict detection or serialization works if the product forbids losing turns.
4. **Delete while writer is in flight**: thread in deleting state cannot be resurrected.
5. **Unicode values, roles, metadata**: serializer preserves content faithfully.
6. **Two tenants with colliding short thread IDs**: canonical IDs and policies prevent cross-access.
7. **Empty snapshot, missing ID, double delete**: consistent behavior.
8. **Process restart**: persistent backend reads back cleanly while RAM holds only transient data.
9. **Schema/codec changes**: legacy data migrates appropriately.
10. **Network drop after DB commit**: retry does not corrupt snapshots or create duplicates.

Final verification tests must run against the **real backend or an equivalent environment**. `ConcurrentHashMap` unit tests cannot prove SQL transaction boundaries or Cassandra/Redis consistency.

### 14.2. Typical Failure Diagnostics

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Message count exceeds `maxMessages` | Repository `saveAll` appends instead of replacing | Fix contract, run `saveAllReplacesExistingSnapshot` |
| Latest turn appears at start of list | Query uses `ORDER BY ... DESC` | Return `sequence/position ASC` |
| ASSISTANT appears before USER unexpectedly | Timestamp sorting or dropped role | Preserve input order and serialize typed messages |
| Deleting A wipes B's memory | `DELETE` missing proper WHERE ID or colliding tenant keys | Verify canonical IDs, scoping, and authorization |
| Missing ID throws `NullPointerException` | `findByConversationId` returns `null` | Return `List.of()` |
| Snapshot retains only a few messages | Multi-statement save without transaction | Atomic replace + rollback |
| Two requests on same ID drop one turn | Read–modify–write lost update | Serialize full turn or use versioned updates |
| History disappears after restart | In-memory backend used | Persistent repository + integration test |
| Memory reappears after delete | In-flight request writes after delete | `DELETING/DELETED` state + fencing |
| User still gets prompts referencing deleted data | Vector index or secondary history remains | Purge across all related data stores |
| Tool flow errors after reload | Serializer dropped tool call ID or parts | Round-trip test, full backend support |

## 15. Case Study Exercise and Suggested Answers

**Scenario:** You must replace `InMemoryChatMemoryRepository` with a custom SQL-backed repository. Conversation `C1` has four messages in order:

```text
[U1, A1, U2, A2]
```

A `MessageWindowChatMemory` with `maxMessages(4)` adds turn `[U3, A3]`. Meanwhile, another student owns conversation `C2`.

### Questions

1. State the exact list `saveAll` will receive from `MessageWindowChatMemory` after eviction, and what `findByConversationId(C1)` must return.
2. Describe what fails if `saveAll` executes `INSERT` without deleting/replacing old rows.
3. Write a `SELECT` query filtering by conversation ID and ordering ascending by `position`.
4. Explain why `created_at ASC` is insufficient as a unique ordering key when timestamps collide.
5. Explain why `saveAll(C1, [])` and `deleteByConversationId(C1)` may list IDs differently depending on empty-snapshot design.
6. Write a test calling `deleteByConversationId(C1)` twice and asserting `C2` remains unchanged.
7. Explain how to preserve roles, metadata, and TOOL messages if your codec lacks automatic support.
8. Two requests for C1 read `[U1,A1]` and each writes its own snapshot; why does an atomic transaction inside each `saveAll` still fail to prevent lost updates?
9. A user requests deletion of C1 while the model is generating a reply; propose a workflow preventing the stale response from writing memory back.
10. If the system also uses `VectorStoreChatMemoryAdvisor`, which extra stores must be inventoried to remove all memory traces of C1?
11. Pick metrics/traces for writes, reads, and deletes without logging raw messages.
12. When upgrading to Spring AI 2.1.x, explain why Session Memory must be evaluated and how it impacts custom repositories.

### Quick Check

- After eviction, C1's valid snapshot is **`[U2, A2, U3, A3]`**; messages must be returned in that exact order.
- `saveAll` **replaces**, never appends: inserting without deleting/replacing creates duplicates and breaks the window limit.
- `ORDER BY position ASC` preserves order; the ID must appear in the `WHERE` clause.
- Deleting C1 must never modify C2, and repeated delete calls must be handled safely.
- A transaction inside `saveAll` guarantees **atomic replacement**; preventing lost updates across concurrent requests requires coordination/version checks over the **entire** read–modify–write workflow.
- Deleting from the repository does not automatically clear vector stores, full history archives, caches, replicas, or backups.

## 16. Checklist and Official References

### Implementation Checklist

- [ ] `ChatMemoryRepository` implements all four methods with exact Spring AI signatures.
- [ ] `saveAll` replaces the **entire** snapshot without appending or implicitly merging.
- [ ] `findByConversationId` reads one exact ID, returns a non-null list, and preserves oldest → newest order.
- [ ] `position/sequence_id` or deterministic ordering is stored on the backend.
- [ ] Roles and metadata survive encode–decode for all supported message types.
- [ ] `deleteByConversationId` deletes only the target ID without touching other tenants/threads.
- [ ] Empty snapshots, missing IDs, and repeated deletes behave consistently.
- [ ] Readers never observe half-written snapshots on write failure.
- [ ] A dedicated mechanism prevents lost updates on concurrent requests per conversation.
- [ ] Lifecycle states/coordination prevent stale writers from resurrecting deleted conversations.
- [ ] Backend has been tested across restarts, migrations, network failures, and Unicode payloads.
- [ ] Service layer enforces authorization before every read/write/delete/list-IDs call.
- [ ] Deletion/retention policies cover chat memory, semantic vectors, archives, logs, and backups.
- [ ] Token/DB costs are monitored without logging raw private content.

### Official Sources

- [Spring AI 2.0.1 — ChatMemoryRepository Javadoc: saveAll replaces existing messages](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI 2.0.1 — MessageWindowChatMemory Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI 2.0.1 — InMemoryChatMemoryRepository Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/InMemoryChatMemoryRepository.html)
- [Spring AI 2.0.1 — JdbcChatMemoryRepository Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/repository/jdbc/JdbcChatMemoryRepository.html)
- [Spring AI 2.0 — Chat Memory: distinction between memory and repository](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — Upgrade Notes: Mongo ordering and JDBC sequence_id](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI — MessageWindowChatMemory.java source: read/process/saveAll/clear](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)
- [Spring AI — Tool Calling and legacy repository limits for tool messages](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Upgrading to 2.1.0 and Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html)

**Version note:** starting in Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, and legacy repositories are marked **deprecated** and slated for removal in **3.0.0**. Session Memory separates an append-only event log from model-facing views and uses a different storage contract. For greenfield systems requiring every turn, tool events, or multi-instance event durability, consider session architecture upfront; **do not** assume you can simply rename interfaces while keeping old serializers/schemas unchanged.

**Conclusion:** Customizing `ChatMemoryRepository` successfully means **`saveAll` replaces accurately**, **`findByConversationId` preserves order and roles**, and **`deleteByConversationId` removes only the target conversation**. These three pillars let `MessageWindowChatMemory` and `ChatClient` operate consistently, though they are not by themselves enough for cross-request transactions, concurrent writes, privacy, or full transcript archives. Write standalone contract tests, test against real backends, and design the missing operational guarantees at the right architectural layers.

