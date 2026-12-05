# Testing Window Limits and System Message Preservation

> **Chapter:** Testing  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Context:** Building conversational context memory with `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors in Spring AI; controlling history length, ordering/roles, privacy, cost, and consistency.  
> **Example version:** Spring AI **2.0.x**, Java **17+**, JUnit Jupiter 5. Examples at the `ChatMemory` layer require no LLM account, API key, or live model calls. Note changes to legacy memory APIs in Spring AI 2.1.x in section 18.

## 1. Scenario: the tutor forgets the wrong things, keeps orphans, or loses instructions

A Java tutor has these turns:

```text
SYSTEM    "Reply in English and do not disclose private information."
USER      "Explain Java classes."
ASSISTANT "A class is a blueprint for creating objects..."
USER      "Explain interfaces."
ASSISTANT "An interface defines a contract..."
USER      "What about ChatMemory?"
ASSISTANT "ChatMemory maintains conversational context..."
```

The application uses `MessageWindowChatMemory.builder().maxMessages(5)`. If the repository keeps **appending** data instead of replacing the snapshot, history is never properly bounded. If the algorithm naively takes the **last 5 elements** without checking turn boundaries, the prompt might start with an `ASSISTANT` message missing its corresponding question. If it accidentally evicts `SystemMessage`, the assistant can lose formatting instructions stored in memory.

Therefore, you should not test by asking “did the model reply in English?”; the model's answer can be coincidental or come from another prompt source. You must inspect the **actual `Message` list** returned by memory and the snapshot saved in the repository.

**Goal of this lesson:** write a repeatable test suite to confirm:

1. The window limits the number of **messages**, not the number of turns or tokens.
2. When exceeding the threshold, memory evicts **complete older turns**; it does not keep an orphaned `AssistantMessage` whose opening `UserMessage` was dropped.
3. `SystemMessage` is prioritized for retention across evictions, yet **a new system message replaces an older system message**.
4. Message order and roles are not scrambled across `ChatMemoryRepository`.
5. Conversations are isolated, `clear` is properly scoped, and data does not reappear due to concurrency or retries.
6. You know when to use pure Java unit tests and when to use integration tests with `ChatClient`, a database, or streaming.

## 2. Relevant APIs and contracts to understand

Spring AI 2.0.x uses:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
```

Create a memory instance for testing:

```java
ChatMemoryRepository repository = new InMemoryChatMemoryRepository();
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(5)
        .build();

String conversationId = "test-conversation-001";
memory.add(conversationId, List.of(
        new SystemMessage("Reply in English."),
        new UserMessage("U1"),
        new AssistantMessage("A1")));

List<Message> current = memory.get(conversationId);
```

### 2.1. Three responsibility layers not to conflate

| Layer | Contract | What to test |
| --- | --- | --- |
| `MessageWindowChatMemory` | Appends messages, preserves system, limits window, and performs turn-based eviction | Count, roles, order, turn integrity |
| `ChatMemoryRepository` | Reads/writes snapshots by conversation ID | `saveAll` **replaces entirely**, does not append; reads oldest → newest |
| `MessageChatMemoryAdvisor` | Loads memory into prompt, appends USER and final ASSISTANT in `ChatClient` | Right ID, no lost system, no duplicate writes or per-chunk writes |

`ChatMemory` is not the complete **chat history**. When `MessageWindowChatMemory` evicts a turn from context, that **does not mean** the event vanished from a history DB or semantic memory in a `VectorStore`.

### 2.2. Core rules of MessageWindowChatMemory

According to the Spring AI docs/Javadoc:

- `maxMessages` defaults to **20** and must be greater than **0**; examples can set a custom limit via `maxMessages(N)`.
- `SystemMessage` is prioritized for retention when regular messages must be evicted.
- When a **new** `SystemMessage` is added, older `SystemMessage` entries are removed; the new system instruction replaces the old one in memory.
- A *turn* starts at a `UserMessage` and includes associated ASSISTANT/tool responses up to the next `UserMessage`.
- If the cut point to fit the limit falls inside a turn, memory **shifts the cut point to the next `USER`**, dropping the entire older turn. Hence the result may hold **fewer than N messages**.
- `get(id)` returns the messages currently stored for that exact ID; `clear(id)` deletes that ID's memory through the repository.

```mermaid
flowchart TD
    ADD["ChatMemory.add(id, newMessages)"] --> READ["Repository.findByConversationId(id)"]
    READ --> SYS["Handle new/old SystemMessage"]
    SYS --> MERGE["Merge old memory + newMessages"]
    MERGE --> LIMIT{"Exceeds maxMessages?"}
    LIMIT -->|No| SAVE["Repository.saveAll(id, snapshot)"]
    LIMIT -->|Yes| CUT["Keep SYSTEM, trim non-system<br/>to a valid USER boundary"]
    CUT --> SAVE
    SAVE --> GET["get(id) returns snapshot in order"]
```

**Important:** the system does not necessarily take the exact last \(N\) items. Turn-boundary rules and SYSTEM preservation must be verified with tests rather than simply asserting `size() == maxMessages`.

## 3. Example matrix before writing tests

Let `S` denote `SystemMessage`, `U1`/`A1` denote a USER/ASSISTANT pair, and `U2`/`A2` denote the next pair. Lists below are ordered **oldest to newest**:

| Limit | Input data | Expected snapshot by rules | Reason |
| ---: | --- | --- | --- |
| 4 | `[U1,A1,U2,A2]` | `[U1,A1,U2,A2]` | Exact limit, no eviction |
| 4 | `[U1,A1,U2,A2,U3]` | `[U2,A2,U3]` | Cut point lands on A1; drop all of U1/A1 |
| 4 | `[U1,A1,U2,A2,U3,A3]` | `[U2,A2,U3,A3]` | Keep two complete turns |
| 4 | `[S,U1,A1,U2,A2]` | `[S,U2,A2]` | Keep SYSTEM; drop all of U1/A1, leaving 3 messages |
| 5 | `[S,U1,A1,U2,A2]` | `[S,U1,A1,U2,A2]` | Exactly matches limit |
| 5 | `[S,U1,A1,U2,A2,U3,A3]` | `[S,U2,A2,U3,A3]` | Keep last two turns and SYSTEM |
| 2 | `[S,U1,A1]` | `[S]` | Not enough room for a 2-message turn plus SYSTEM |
| 3 | `[S,U1,A1]` | `[S,U1,A1]` | Enough room for one turn plus SYSTEM |

**Not every row is “take the last N messages.”** For example, `maxMessages=4` with `[S,U1,A1,U2,A2]` returns only **3** messages, not 4, so `A1` is not left orphaned.

### 3.1. Common confusion: turn count, message count, and token count

```text
1 simple turn:    USER + ASSISTANT = 2 messages.
1 tool turn:      USER + ASSISTANT(tool call) + TOOL + ASSISTANT = 4 messages.
1 SYSTEM:         1 message; prioritized for retention.
```

`maxMessages(6)` does not mean “6 Q&A turns.” Nor does it mean “6,000 tokens”: a single very long `SystemMessage` can exceed the token budget even when the message count is small. If your product requires real token limits, add token counting/compaction/budgeting at the prompt layer rather than inferring from `Message` count.

## 4. Preparing the test project and test fixtures

In a Spring Boot project whose dependencies are managed by a Spring AI BOM matching 2.0.x, you can use the model artifact containing `MessageWindowChatMemory` and the JUnit test starter from Spring Boot.

**Maven — core dependencies (example):**

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-model</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

**Gradle — if using Gradle instead of Maven:**

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-model'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

You must import a Spring AI BOM **compatible** with your project's actual Spring Boot version (do not mix library versions to silence import errors). The following `ChatMemory` tests use only the RAM repository, so you **do not need** the OpenAI starter or an API key.

Create a helper so every test receives a **fresh memory and repository** (avoiding interference from earlier tests):

```java
package com.example.learning.memory;

import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;

final class MemoryFixtures {

    private MemoryFixtures() {}

    record Setup(ChatMemory memory, ChatMemoryRepository repository) {}

    static Setup create(int capacity) {
        ChatMemoryRepository repo = new InMemoryChatMemoryRepository();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repo)
                .maxMessages(capacity)
                .build();
        return new Setup(memory, repo);
    }

    static List<String> texts(List<Message> messages) {
        return messages.stream().map(Message::getText).toList();
    }
}
```

Do not use `@TestInstance(PER_CLASS)` or a shared singleton repository across test cases if they can run in parallel. If a persistent backend must be reused, each test should use a separate namespace/conversation ID and clean up in `finally`.

## 5. JUnit: testing exact limits and turn boundaries

The first tests need no live model. All assertions operate on the `Message` list returned by `memory.get`.

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class MessageWindowBoundaryTest {

    @Test
    void exactlyAtLimitDoesNotEvict() {
        var f = MemoryFixtures.create(4);
        String id = "boundary-exact";

        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1"),
                new UserMessage("U2"), new AssistantMessage("A2")));

        assertEquals(List.of("U1", "A1", "U2", "A2"),
                texts(f.memory().get(id)));
        assertEquals(4, f.memory().get(id).size());
    }

    @Test
    void crossingLimitWithUserMessageDoesNotLeaveOrphanAssistant() {
        var f = MemoryFixtures.create(4);
        String id = "boundary-plus-one";

        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1"),
                new UserMessage("U2"), new AssistantMessage("A2")));
        f.memory().add(id, List.of(new UserMessage("U3")));

        // Does not keep [A1,U2,A2,U3], because A1 lost its opening USER.
        assertEquals(List.of("U2", "A2", "U3"),
                texts(f.memory().get(id)));
        assertEquals(MessageType.USER,
                f.memory().get(id).get(0).getMessageType());
    }

    @Test
    void whenAssistantArrivesTheWindowHasCompleteTurns() {
        var f = MemoryFixtures.create(4);
        String id = "boundary-complete";

        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1"),
                new UserMessage("U2"), new AssistantMessage("A2")));
        f.memory().add(id, List.of(
                new UserMessage("U3"), new AssistantMessage("A3")));

        List<Message> result = f.memory().get(id);
        assertEquals(List.of("U2", "A2", "U3", "A3"), texts(result));
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                result.stream().map(Message::getMessageType).toList());
    }
}
```

**Why is the first test alone insufficient?** It only checks `size == N` at one moment. A broken implementation that simply “takes the last N messages” would still pass it. The next two tests verify **which content remains**, which role starts the list, and exact ordering.

### 5.1. Assert both text and MessageType

Comparing text alone may fail to catch a serializer that turns an `AssistantMessage` into a `UserMessage`. Checking size alone will not catch reversed history. Key checks should therefore assert:

```java
List<Message> actual = f.memory().get(id);

assertEquals(expectedTexts,
        actual.stream().map(Message::getText).toList());
assertEquals(expectedRoles,
        actual.stream().map(Message::getMessageType).toList());
```

`expectedTexts` and `expectedRoles` are fixture data prepared inside your test, **not variables provided automatically by Spring AI**. If your system uses tools or media, also test structured fields; `getText()` alone will not cover the full payload.

## 6. JUnit: preserving SYSTEM during eviction

Test `SystemMessage` specifically because it must be retained with priority under the `MessageWindowChatMemory` contract.

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class SystemMessageRetentionTest {

    @Test
    void systemMessageSurvivesEvictionOfWholeOldTurn() {
        var f = MemoryFixtures.create(4);
        String id = "system-window";
        f.memory().add(id, List.of(
                new SystemMessage("Reply only in English"),
                new UserMessage("U1"), new AssistantMessage("A1")));

        f.memory().add(id, List.of(
                new UserMessage("U2"), new AssistantMessage("A2")));

        List<Message> result = f.memory().get(id);
        assertEquals(List.of(
                "Reply only in English", "U2", "A2"), texts(result));
        assertEquals(MessageType.SYSTEM,
                result.get(0).getMessageType());
        assertEquals(MessageType.USER,
                result.get(1).getMessageType());
        assertEquals(MessageType.ASSISTANT,
                result.get(2).getMessageType());

        // Window keeps 3 messages, not forced to fill all 4 slots.
        assertEquals(3, result.size());
    }

    @Test
    void newSystemMessageReplacesOlderSystemMessage() {
        var f = MemoryFixtures.create(10);
        String id = "system-revision";

        f.memory().add(id, List.of(
                new SystemMessage("Old policy"),
                new UserMessage("U1"), new AssistantMessage("A1")));
        f.memory().add(id, List.of(
                new SystemMessage("New policy")));

        List<Message> actual = f.memory().get(id);
        assertEquals(1, actual.stream()
                .filter(SystemMessage.class::isInstance).count());
        assertFalse(texts(actual).contains("Old policy"));
        assertTrue(texts(actual).contains("New policy"));
        assertEquals(List.of("U1", "A1", "New policy"),
                texts(actual));
    }

    @Test
    void verySmallWindowCanKeepOnlySystemMessage() {
        var f = MemoryFixtures.create(2);
        String id = "system-priority";
        f.memory().add(id, List.of(
                new SystemMessage("S"),
                new UserMessage("U1"),
                new AssistantMessage("A1")));

        assertEquals(List.of("S"), texts(f.memory().get(id)));
        assertEquals(MessageType.SYSTEM,
                f.memory().get(id).get(0).getMessageType());
    }

    @Test
    void windowThatFitsSystemAndOneTurnKeepsAllThreeMessages() {
        var f = MemoryFixtures.create(3);
        String id = "system-and-turn";
        f.memory().add(id, List.of(
                new SystemMessage("S"),
                new UserMessage("U1"),
                new AssistantMessage("A1")));

        assertEquals(List.of("S", "U1", "A1"),
                texts(f.memory().get(id)));
    }
}
```

### 6.1. Two subtle details to test against a pinned version

**Position of SYSTEM:** if you add a system message **after** some turns, Spring AI does not guarantee moving the new system message to the **front** of the memory list. In `newSystemMessageReplacesOlderSystemMessage`, older USER/ASSISTANT messages are not automatically removed, and the new SYSTEM is added at the later position where it arrived. Therefore do not assert “SYSTEM must be at index 0” across **every** scenario. Instead assert **that the right system exists**, **the old system is gone**, and **the order of remaining messages is unbroken**.

**Multiple SYSTEMs in one batch:** prioritizing `SystemMessage` retention can allow an abnormal number of system messages to fill the window, or even make certain `size <= N` assumptions inaccurate if the app submits multiple independent system messages at once. In a typical tutor app, maintain **one active system policy** and test legacy/migration data with multiple systems separately. Do not blindly apply window-bound invariants to malformed input.

### 6.2. “Retaining SYSTEM” does not mean keeping SYSTEM forever

A **new** `SystemMessage` can replace an old one—that is the valid policy of `MessageWindowChatMemory`. System preservation means **not arbitrarily evicting the active system message just because message count grows**, not that every system instruction ever seen remains forever.

In particular, a `SystemMessage` in a `ChatClient.defaultSystem(...)` prompt and a `SystemMessage` stored in `ChatMemory` are two separate data paths. When testing preservation at the **repository** level, explicitly add the `SystemMessage` via `memory.add` or verify that an Advisor saved it; do not rely solely on `ChatClient` having a default system template.

## 7. Parameterized tests: multiple boundary values

Testing only one or two hardcoded capacities easily misses *off-by-one* bugs. With JUnit 5, you can run the same test across small, odd, and even capacities.

```java
package com.example.learning.memory;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class MessageWindowParameterizedTest {

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 3, 4, 5, 6, 7, 10})
    void neverKeepsOrphanAssistantWhenAddingCompleteSimpleTurns(
            int capacity) {

        var f = MemoryFixtures.create(capacity);
        String id = "capacity-" + capacity;

        for (int turn = 1; turn <= 30; turn++) {
            f.memory().add(id, List.of(
                    new UserMessage("U" + turn),
                    new AssistantMessage("A" + turn)));
        }

        List<Message> result = f.memory().get(id);
        assertTrue(result.size() <= capacity);
        assertEquals(0, result.size() % 2,
                "Complete 2-message turns must have even length");

        for (int i = 0; i < result.size(); i += 2) {
            assertEquals(MessageType.USER,
                    result.get(i).getMessageType());
            assertEquals(MessageType.ASSISTANT,
                    result.get(i + 1).getMessageType());
        }

        if (capacity >= 2) {
            assertEquals("A30",
                    result.get(result.size() - 1).getText());
        }
    }
}
```

When capacity = **1**, a two-message USER+ASSISTANT turn must be evicted completely so no orphaned ASSISTANT remains. Thus `get(id)` is not required to be non-empty. For larger capacities, the message count can be **less than** an odd capacity to avoid splitting inside a turn.

### 7.1. Property-based tests go further than a few fixed values

If your project uses jqwik or QuickTheories, generate valid turn sequences:

```text
SYSTEM?
(USER ASSISTANT)+
and occasionally a trailing USER awaiting ASSISTANT
```

Check these properties:

- Remaining non-system messages preserve their relative input order.
- When trimmed, the retained non-system slice starts at `USER`, never `ASSISTANT` or `TOOL`.
- No two conversations ever bleed into each other.
- The active system message is never dropped solely due to eviction; a new system message replaces the old one per contract.
- For tests containing only USER+ASSISTANT turns, `result.size() <= N` and there is no leading orphaned ASSISTANT.
- After `clear(id)`, `get(id)` contains none of that ID's messages.

When tool calls are involved, use a **structured turn generator** rather than generating random roles and expecting the algorithm to repair turns that were malformed in the input.

## 8. Testing the repository: snapshots must be replaced

`MessageWindowChatMemory` computes the retained list and then calls `ChatMemoryRepository.saveAll(id, processedMessages)`. If the repository interprets `saveAll` as **append**, the window can grow without bound even if the eviction algorithm itself is right.

Example:

```text
Before:  [U1, A1, U2, A2]
Add:     [U3, A3]
Desired: [U2, A2, U3, A3]

Correct saveAll (replace):
  repository = [U2, A2, U3, A3]

Buggy saveAll (append):
  repository = [U1, A1, U2, A2, U2, A2, U3, A3]
```

### 8.1. Test the state inside the repository, not only via the memory wrapper

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

class RepositorySnapshotTest {

    @Test
    void repositoryContainsExactlyTheProcessedWindow() {
        var f = MemoryFixtures.create(4);
        String id = "repository-window";
        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1")));
        f.memory().add(id, List.of(
                new UserMessage("U2"), new AssistantMessage("A2")));
        f.memory().add(id, List.of(
                new UserMessage("U3"), new AssistantMessage("A3")));

        assertEquals(List.of("U2", "A2", "U3", "A3"),
                texts(f.repository().findByConversationId(id)));
        assertEquals(texts(f.memory().get(id)),
                texts(f.repository().findByConversationId(id)));
        assertEquals(4,
                f.repository().findByConversationId(id).size());
    }

    @Test
    void saveAllDirectlyReplacesInsteadOfAppending() {
        var f = MemoryFixtures.create(4);
        String id = "repository-direct";
        f.repository().saveAll(id, List.of(
                new UserMessage("old"),
                new AssistantMessage("old-answer")));
        f.repository().saveAll(id, List.of(
                new UserMessage("new")));

        assertEquals(List.of("new"),
                texts(f.repository().findByConversationId(id)));
    }
}
```

**`saveAllDirectlyReplacesInsteadOfAppending` is a repository contract test**, not an eviction test; it catches a broken storage adapter even when short-window tests have not exposed it yet.

### 8.2. Testing order scrambling in SQL/NoSQL

With a persistent repository, call `saveAll` with:

```text
S, U1, A1, U2, A2
```

Then instantiate a **new repository instance** pointing to the same database and read it back. Assert:

```java
assertEquals(List.of("S", "U1", "A1", "U2", "A2"),
        texts(reloadedRepository.findByConversationId(id)));
```

`reloadedRepository` is created via a test factory for the real backend. For JDBC, ensure `ORDER BY sequence_id ASC` according to your Spring AI schema version; `ORDER BY timestamp` alone may not disambiguate messages written at the same instant. For Mongo/Redis, verify oldest-to-newest ordering and serializer behavior on reload.

## 9. Testing conversation isolation and properly scoped clear

`ChatMemory` uses `conversationId` to look up data and does not perform owner authentication itself. Two conversations with different IDs must keep separate memory inside the same repository.

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ConversationIsolationTest {

    @Test
    void oneConversationEvictsAndClearsWithoutChangingAnother() {
        var f = MemoryFixtures.create(4);
        String a = "tenant-A:conversation-A";
        String b = "tenant-B:conversation-B";

        f.memory().add(a, List.of(
                new SystemMessage("Policy A"),
                new UserMessage("UA1"), new AssistantMessage("AA1")));
        f.memory().add(b, List.of(
                new SystemMessage("Policy B"),
                new UserMessage("UB1"), new AssistantMessage("AB1")));

        f.memory().add(a, List.of(
                new UserMessage("UA2"), new AssistantMessage("AA2")));

        assertEquals(List.of("Policy A", "UA2", "AA2"),
                texts(f.memory().get(a)));
        assertEquals(List.of("Policy B", "UB1", "AB1"),
                texts(f.memory().get(b)));

        f.memory().clear(a);

        assertTrue(f.memory().get(a).isEmpty());
        assertTrue(f.repository().findByConversationId(a).isEmpty());
        assertEquals(List.of("Policy B", "UB1", "AB1"),
                texts(f.memory().get(b)));
    }

    @Test
    void aNewConversationStartsEmpty() {
        var f = MemoryFixtures.create(5);
        assertTrue(f.memory().get("not-created-yet").isEmpty());
    }
}
```

**Limitation of this test:** it uses two pre-selected distinct string IDs, so it proves **key-based partitioning** in the repository, not that the system **authenticates users**. Production must derive a canonical ID scoped by tenant/user/thread and verify permissions at the API/service layer before `ChatClient`. If two users share the literal ID `"default"`, memory can still leak across them even though all tests here pass.

`clear(id)` deletes memory from the corresponding repository, **not full chat history or vector documents** created by `VectorStoreChatMemoryAdvisor`. When personal data deletion is required, test a multi-store deletion workflow rather than using `memory.get(id).isEmpty()` as proof the whole system is clean.

## 10. Testing validation and malformed inputs

These tests prevent invalid window configurations, blank IDs, or null entries:

```java
package com.example.learning.memory;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class MessageWindowValidationTest {

    @Test
    void zeroOrNegativeWindowSizeIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> MessageWindowChatMemory.builder()
                        .maxMessages(0).build());
        assertThrows(IllegalArgumentException.class,
                () -> MessageWindowChatMemory.builder()
                        .maxMessages(-1).build());
    }

    @Test
    void blankConversationIdIsRejected() {
        ChatMemory memory = MemoryFixtures.create(4).memory();
        assertThrows(IllegalArgumentException.class,
                () -> memory.get(""));
        assertThrows(IllegalArgumentException.class,
                () -> memory.clear(" "));
        assertThrows(IllegalArgumentException.class,
                () -> memory.add(null, List.of(
                        new UserMessage("U1"))));
    }

    @Test
    void nullListsAndNullElementsAreRejected() {
        ChatMemory memory = MemoryFixtures.create(4).memory();

        assertThrows(IllegalArgumentException.class,
                () -> memory.add("c", (List<Message>) null));

        List<Message> malformed = new ArrayList<>();
        malformed.add(new UserMessage("Valid"));
        malformed.add(null);
        assertThrows(IllegalArgumentException.class,
                () -> memory.add("c", malformed));
    }
}
```

These tests verify `MessageWindowChatMemory` input validation in the 2.0.x branch, not HTTP-level schema validation or security filtering. A Java-valid ID can still be an ID **not owned by the signed-in user**; authorization must be tested separately.

### 10.1. Malformed data loaded back from a repository

With a custom `ChatMemoryRepository`, returning `null`, invalid messages, or reversed ordering can break memory even when `MessageWindowChatMemory` is configured properly. Include adapter tests ensuring:

- `findByConversationId(id)` for a non-existent ID returns `List.of()`, never `null`.
- `saveAll(id, list)` must **replace**, not append.
- Returned lists are ordered **oldest-to-newest**; without an `ORDER BY` in SQL, this is not guaranteed.
- Required roles and metadata survive serialization–deserialization.
- If a backend does not support tool messages or media, tests must document the limitation or fail clearly rather than claiming full round-trip support.

## 11. Testing SYSTEM across many eviction rounds

A stronger test adds a single `SystemMessage` and then runs dozens of turns, ensuring the active system instruction never disappears as the window slides repeatedly.

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class LongRunningSystemRetentionTest {

    @Test
    void currentSystemPolicyRemainsAfterTwentyTurns() {
        var f = MemoryFixtures.create(5);
        String id = "repeated-window";

        f.memory().add(id, List.of(
                new SystemMessage("Always reply in English.")));

        for (int turn = 1; turn <= 20; turn++) {
            f.memory().add(id, List.of(
                    new UserMessage("U" + turn),
                    new AssistantMessage("A" + turn)));
        }

        List<Message> result = f.memory().get(id);
        assertEquals(List.of(
                "Always reply in English.",
                "U19", "A19", "U20", "A20"), texts(result));
        assertEquals(MessageType.SYSTEM,
                result.get(0).getMessageType());
        assertEquals(1, result.stream()
                .filter(SystemMessage.class::isInstance).count());
    }

    @Test
    void replacingPolicyDoesNotReintroduceOldSystemMessages() {
        var f = MemoryFixtures.create(5);
        String id = "policy-change";

        f.memory().add(id, List.of(
                new SystemMessage("Policy v1")));
        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1")));
        f.memory().add(id, List.of(
                new SystemMessage("Policy v2")));

        for (int turn = 2; turn <= 10; turn++) {
            f.memory().add(id, List.of(
                    new UserMessage("U" + turn),
                    new AssistantMessage("A" + turn)));
        }

        List<String> stored = texts(f.memory().get(id));
        assertFalse(stored.contains("Policy v1"));
        assertTrue(stored.contains("Policy v2"));
        assertEquals(1, f.memory().get(id).stream()
                .filter(SystemMessage.class::isInstance).count());
    }
}
```

This test also catches a repository that arbitrarily drops SYSTEM or appends stale snapshots. However, **a `SystemMessage` preserved inside `ChatMemory` does not guarantee the policy is enforced on every model call** if `ChatClient` has a misconfigured Advisor, the conversation ID changes, or a prompt builder bypasses memory.

## 12. Integrating ChatClient and MessageChatMemoryAdvisor

Once memory unit tests pass, add `ChatClient`-level integration tests to verify that **the same conversation ID** is passed into the Advisor during model calls:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.SystemMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(5)
        .build();
String conversationId = "tenant-1:learner-8:thread-3";

memory.add(conversationId, List.of(
        new SystemMessage("Reply in English.")));

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = client.prompt()
        .user("What is the role of a Java class?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`chatModel` is a configured model bean/mock/fake. This example shows wiring `MessageChatMemoryAdvisor` and is **not a standalone unit test**, since no fake model or assertions are shown yet.

### 12.1. What exactly should the integration test capture?

Use a fake `ChatModel` or stub provider with **deterministic responses** (no network model needed) and record the `Prompt` it receives:

1. The prompt sent to the model contains the active SYSTEM message with the right role.
2. Recent turns appear in the right USER/ASSISTANT order.
3. Once turns exceed `maxMessages`, subsequent prompts no longer contain evicted turns.
4. `ChatMemoryRepository.findByConversationId(id)` reflects the windowed snapshot.
5. Requests missing `ChatMemory.CONVERSATION_ID` behave or fail per the 2.0.x contract.
6. Calls with conversation B's ID do not receive messages from conversation A.

Once you have a fake model, assertions should target **`Prompt.getInstructions()` and repository state**, not whether a live LLM “remembers” a phrase in its text output.

### 12.2. System in the prompt vs. system stored in ChatMemory

`ChatClient.defaultSystem(...)` sets a system instruction on the prompt, not a guarantee that the instruction is persisted into `ChatMemoryRepository`. Conversely, `memory.add(id, SystemMessage)` stores a system message in memory, but what actually reaches the model still depends on Advisor configuration and prompt assembly.

You should therefore have **two test groups**:

- **Memory-level:** stored system messages survive eviction and policy updates.
- **ChatClient-level:** the model receives the expected system instruction in `Prompt` under the specific wiring.

Do not treat memory unit tests as proof that authorization or model safety policies are enforced on every endpoint.

## 13. Streaming and errors: avoid asserting that a USER/ASSISTANT pair always exists

`MessageChatMemoryAdvisor` in Spring AI 2.0.x has this lifecycle:

```mermaid
sequenceDiagram
    participant API as HTTP/SSE
    participant Advisor as MessageChatMemoryAdvisor
    participant Mem as ChatMemory
    participant Model as ChatModel
    API->>Advisor: stream() + conversationId
    Advisor->>Mem: before: load context and add USER
    Advisor->>Model: forward prompt to model
    Model-->>API: chunk 1
    Model-->>API: chunk 2
    alt Stream completes
        Model-->>Advisor: onComplete / aggregate
        Advisor->>Mem: after: write complete ASSISTANT
    else Error or mid-stream cancel
        Model-->>API: onError or cancel
        Note over Mem: USER may already be saved, ASSISTANT not yet present
    end
```

For a completed stream, avoid writing every chunk as its own `AssistantMessage`. The Memory Advisor uses streaming aggregation to produce the final answer (depending on version). When the model errors or the client cancels the stream, there may be no completed ASSISTANT message while the previously added USER remains.

### 13.1. Reactive test matrix

| Stream outcome | Scenario | Core assertion |
| --- | --- | --- |
| `COMPLETE` | Multiple text chunks, returns final answer | Only one **logical** assistant message for the completed turn, not one message per chunk |
| `EMPTY` | Stream finishes without useful text | Do not assume success; verify version contract |
| `ERROR` | Provider errors after one or more chunks | Do not treat partial output as a committed response |
| `CANCEL` | Client cancels SSE | Do not assume a final ASSISTANT exists |
| Retry after error | Same logical request ID | Do not call model or write USER twice if business idempotency is implemented |
| Two streams in same conversation | Started nearly simultaneously | Preserve order and prevent lost updates |

**There is no invariant** that “every snapshot always has an even number of messages” when the API can insert USER before ASSISTANT or hold SYSTEM in the list. Only assert even U/A pair counts in tests that **deliberately feed complete pairs**, such as the parameterized example in section 7.

### 13.2. Do not subscribe twice to inspect a stream

A common test bug:

```java
Flux<String> stream = client.prompt()
        .user("Explain memory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();

stream.subscribe(chunk -> System.out.println(chunk));
stream.blockLast();  // May SUBSCRIBE A SECOND TIME -> calls the model again.
```

With a cold publisher, each subscription can trigger a new model call, skewing test results and duplicating memory writes. When testing, use **one** `StepVerifier` or `collectList()` on a single subscription. To test aggregated responses, use `MessageAggregator`/`ChatClientMessageAggregator` at the appropriate layer rather than saving each chunk manually.

## 14. Consistency tests: retries, concurrent writes, and post-delete data

A window that works in a single-threaded sequential test can still break in production with concurrent requests for the same `conversationId`.

`MessageWindowChatMemory.add(id, messages)` logically runs:

```text
1. snapshot = repository.findByConversationId(id)
2. merged = process(snapshot, incoming)
3. repository.saveAll(id, merged)
```

`ChatMemoryRepository.saveAll` has **snapshot replacement** semantics. This is necessary for eviction to work, yet two concurrent requests can still read the same stale snapshot and overwrite each other's turn.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Repository
    A->>R: get(C) = [S,U1,A1]
    B->>R: get(C) = [S,U1,A1]
    A->>R: saveAll([S,U1,A1,U2,A2])
    B->>R: saveAll([S,U1,A1,U3,A3])
    Note over R: Turn U2/A2 was lost even though each saveAll was atomic
```

### 14.1. Distinguishing the tests you need

| Test | What does it guarantee? | How to implement |
| --- | --- | --- |
| `MessageWindowChatMemory` unit test | Eviction, SYSTEM, order under sequential calls | JUnit test with `InMemoryChatMemoryRepository` |
| Repository contract test | `saveAll` replaces, reads oldest-to-newest, deletes exact ID | Run the same test suite against each adapter |
| Persistence integration test | Atomic snapshot commit, survives restart | Real database / Testcontainers |
| Concurrency test | No lost updates across concurrent requests on same ID | Barrier + multiple writers + queue/version/coordination mechanism |
| Idempotency test | Retrying same `requestId` creates no duplicate turn | Unique claim and assert model call count |
| Delete/resurrection test | In-flight old request does not rewrite deleted data | `DELETING/DELETED` + fencing/version + post-race check |
| Cross-tenant test | A cannot read/write/delete B's memory | Ownership check in service and repository scoping |

If a concurrency test repeatedly shows two turns on the same conversation losing one turn, **do not fix the test by relaxing expected results**. You need to coordinate the full read–modify–write per conversation or use an appropriate event/versioned store.

### 14.2. Placing failures at the right point

A high-value test places a **barrier inside a fake repository** after both requests have read the snapshot, and only then lets each request write. The test reproduces lost updates deterministically rather than hoping the thread scheduler hits a race. Also test two parallel requests with **different IDs**; testing only retries of one request ID misses lost updates across distinct turns.

For production data requiring strict sequencing, you can use per-`conversationId` partitioned queues, distributed locks with fencing, optimistic concurrency, or a canonical event log. Note that **single-instance `synchronized`** does not protect other instances, and locking only `saveAll` does not cover the read/merge phase inside `MessageWindowChatMemory.add`.

### 14.3. SystemMessage cannot substitute for a deletion gate

Suppose a user deletes a thread while a `ChatClient` stream is still running. `ChatMemory.clear(id)` clears the repository, yet a late-arriving response could still be written back by the Advisor. Test:

```text
T1: Start ChatClient request C.
T2: Transition C to DELETING.
T3: Clear memory C.
T4: Old response completes.
T5: Verify get(C) remains empty and no new vector index entry exists.
```

If this test fails, the bug is in writer/epoch commit gating, **not** in `SystemMessage` or `maxMessages` tests. When `VectorStoreChatMemoryAdvisor` is present, a memory clear does not automatically delete vector documents.

## 15. Testing persistent backends: roles, timestamps, and policy

`InMemoryChatMemoryRepository` is valuable because it is fast and has no I/O. Production, however, may use `JdbcChatMemoryRepository`, `MongoChatMemoryRepository`, `RedisChatMemoryRepository`, or `CassandraChatMemoryRepository`. Tests should run in two tiers:

1. **Shared contract:** use a repository factory to run tests for `saveAll`, read order, `deleteByConversationId`, isolation, Unicode, and system messages.
2. **Backend-specific:** test schema, transactions, TTL, connection failures, restarts, serialization, replica lag, and backend query behavior.

### 15.1. Round-trip warning for tool-containing messages

A turn with tool calling may consist of:

```text
USER("Get weather?")
ASSISTANT(tool-call)
TOOL(response)
ASSISTANT(final text)
```

`MessageWindowChatMemory` is designed not to split turns during eviction. **However**, not every legacy `ChatMemoryRepository` persists all tool calls or media. On some backends/versions, assistant messages with tool calls or `ToolResponseMessage` may be filtered out when saving.

Therefore:

- Test eviction with text-only USER/ASSISTANT turns first to verify window logic.
- Test serializer/tool payloads **separately** with your real backend and exact version.
- Do not report “tool turns preserved” solely because the window avoided splitting a turn if the repository dropped tool messages.
- If full tool event persistence and replay are required, consider Session Memory or a structured event log in newer Spring AI releases.

### 15.2. Testing Unicode data and metadata

In an application with rich Unicode text, add a fixture:

```java
f.memory().add(id, List.of(
        new SystemMessage("Reply clearly, never disclose API keys."),
        new UserMessage("Explain object-oriented classes: Định nghĩa, kế thừa, 🧠"),
        new AssistantMessage("A class describes properties and behaviors.")));
```

After reloading the repository, assert all diacritics, emojis, and `MessageType` values are intact; if business logic relies on metadata, check that the serializer preserves all fields. A backend that truncates text at a column limit or alters encoding can pass RAM eviction tests while still failing in production.

### 15.3. DEFAULT_MAX_MESSAGES = 20: testing the default setting

In Spring AI 2.0.x, a builder without `maxMessages` defaults to 20:

```java
@Test
void defaultWindowKeepsLatestTenSimpleTurns() {
    ChatMemory memory = MessageWindowChatMemory.builder().build();
    String id = "default-window";

    for (int turn = 1; turn <= 11; turn++) {
        memory.add(id, List.of(
                new UserMessage("U" + turn),
                new AssistantMessage("A" + turn)));
    }

    List<Message> result = memory.get(id);
    assertEquals(20, result.size());
    assertEquals("U2", result.get(0).getText());
    assertEquals("A11", result.get(19).getText());
}
```

Place this example in a JUnit class importing `@Test`, `List`, `ChatMemory`, `MessageWindowChatMemory`, `UserMessage`, `AssistantMessage`, `Message`, and `assertEquals`. With 11 two-message turns, 22 messages exceed the 20-message limit; memory keeps only the latest 10 turns when no SYSTEM message is present.

Do not check the default of 20 by calling `get(id).size()` right after constructing memory: before adding messages the size is 0, which tells you nothing about the default limit.

## 16. Privacy, cost, and test boundaries

A `SystemMessage` preserved in memory is primarily a **context management guarantee**, not a standalone security boundary. If the system accidentally injects another tenant's memory into the prompt, a SYSTEM instruction saying “do not leak data” cannot replace authorization.

**Safety principles:**

- Conversation IDs must be issued and ownership-checked server-side; never share the literal `"default"` across users.
- Tests must never contain real API keys, real user profiles, or raw production chats. Use synthetic data.
- Do not dump full `ChatMemory.get(id)` or `ChatClientResponse.context()` contents to CI logs, as they may hold sensitive text.
- Test system policy retention using dummy messages, not secret instructions as fixtures, and do not assert that a model “obeys unconditionally.”
- When a user requests deletion, test both the history DB and vector index if those stores exist; `clear` clears only one memory source.
- Test retries and streaming separately to ensure a single question does not duplicate USER/ASSISTANT records or trigger unnecessary model calls.

**Cost:**

| Test design | Model calls | Speed/value |
| --- | ---: | --- |
| `ChatMemory`/RAM unit tests | 0 | Fast, deterministic, ideal for every CI commit |
| Repository tests with DB container | 0 | Catches persistence/serializer/ordering bugs |
| `ChatClient` with fake model | 0 external provider calls | Tests prompt/Advisor lifecycle |
| Live provider smoke tests | Few, budgeted, opt-in | Checks real model integration, though output can be non-deterministic |
| Multi-turn, multi-tenant load tests | Fixture-dependent | Tests concurrency and backend load; no live LLM needed if testing memory only |

Lowering `maxMessages` can reduce the number of messages in the prompt, yet it **does not guarantee** sufficient token reduction: one long SYSTEM or one long ASSISTANT message can still blow the budget. When using `VectorStoreChatMemoryAdvisor`, semantic retrieval results are a **separate context source** and are not governed by `MessageWindowChatMemory`'s `maxMessages` limit.

## 17. Common failures and diagnostics

| Symptom | Likely cause | How to test/fix |
| --- | --- | --- |
| `memory.get(id).size()` exceeds limit with simple USER/ASSISTANT turns | Repository appends, adapter reads incorrectly, or memory misconfigured | Test `saveAllReplaces` and windowing on real repository |
| Only 3 messages returned despite `maxMessages=4` | Eviction aligns to turn boundary | Assert expected list, do not force size=4 |
| SYSTEM disappears after several turns | Repository drops role, bad filter, policy replaced | Test `systemMessageSurvivesEvictionOfWholeOldTurn` and serializer |
| Two different SYSTEM messages from updates | Serializer/equality bug or update pipeline skips policy | Test new system replaces old; check version/source |
| SYSTEM appears at end of snapshot | System added after user/assistant turns | Do not assume index 0; verify content and role |
| ASSISTANT present without opening USER | Naive `takeLast(N)` or repository reverses order | Test `crossingLimitWithUserMessage...` and role sequence |
| With capacity=1, memory is empty after USER/ASSISTANT turn | Not enough room for a complete turn | Pick capacity large enough for a representative turn |
| Data from A appears in B | Shared conversation ID or missing authorization | Test isolation and authorization before `ChatClient` |
| `clear(A)` wipes B too | Overly broad repository delete | Test A/B keeping B intact after clear |
| Memory still holds data after restart | Using persistent repository, missing test cleanup | Isolate namespaces/fixtures; distinguish persistence |
| Memory vanishes after restart | Default RAM repository | Use JDBC/NoSQL if persistence is required |
| Tests pass but UI shows old info | History/vector index/cache not deleted | Test multi-store deletion workflow |
| Cancelled stream leaves USER without ASSISTANT | USER written in `before`, stream unfinished | Test error/cancel, design turn states |
| Intermittent pass/fail under concurrency | Lost update between two requests | Barrier/queue/version and multi-instance backend tests |
| CI makes costly or flaky model calls | Testing model prose instead of stored messages | Replace with JUnit unit tests and fake ChatModel |
| Tool events vanish after reload | Repository lacks full tool-message support | Test tool round-trips; review Session Memory |

## 18. Hands-on exercise, acceptance criteria, and references

### 18.1. Main exercise

Create a `ChatMemory` with `maxMessages(5)` using `InMemoryChatMemoryRepository`. Call:

```java
String c = "training-thread-A";
memory.add(c, List.of(new SystemMessage("Reply in English.")));
memory.add(c, List.of(
        new UserMessage("U1"), new AssistantMessage("A1")));
memory.add(c, List.of(
        new UserMessage("U2"), new AssistantMessage("A2")));
memory.add(c, List.of(
        new UserMessage("U3"), new AssistantMessage("A3")));
```

**Tasks:**

1. Write JUnit assertions for all of `texts(memory.get(c))`, `MessageType`, and `size()` after the third turn.
2. Change capacity to 4. Explain why the snapshot after adding U2/A2 has only 3 messages, not 4.
3. Call `memory.add(c, List.of(new SystemMessage("Policy v2")))`. Verify the old policy disappeared, the new policy is present, and explain why you should not assume system is always at index 0.
4. Write a parameterized test for N=1..7, adding multiple USER/ASSISTANT pairs, confirming there is never an orphaned ASSISTANT.
5. Write a test distinguishing `saveAll` replace from append in the repository.
6. Create conversation B with a distinct SYSTEM and two turns. After `clear(A)`, verify B is unchanged.
7. Design a test with `MessageChatMemoryAdvisor` and a fake ChatModel to inspect the final prompt after eviction without relying on live LLM-generated text.
8. Simulate a stream cancelled after one chunk. Explain why you cannot enforce that the repository always has equal USER and ASSISTANT counts.
9. Set up a scenario where two writers on the same conversation read a stale snapshot and write. Explain why an atomic `saveAll` alone does not prevent lost updates.
10. Describe what happens if `ChatMemory.clear(A)` succeeds while vector documents still remain in `VectorStore`.

**Reference answer for task 1:** after 3 turns with capacity 5, the snapshot is **`[SYSTEM "Reply in English.", U2, A2, U3, A3]`**. Exactly **5** messages, keeping turns U2/A2 and U3/A3 intact.

**Reference answer for task 2:** with capacity 4, `[SYSTEM,U1,A1,U2,A2]` exceeds the limit; dropping only U1 would leave A1 orphaned, so memory drops all of U1/A1, keeping **`[SYSTEM,U2,A2]`**.

### 18.2. Lesson acceptance criteria

- [ ] At least one exact-limit test and one over-limit test.
- [ ] Test that whole turns are dropped when the cut point lands on ASSISTANT.
- [ ] Test that SYSTEM survives multiple eviction rounds.
- [ ] Test that a new system replaces the old system.
- [ ] Tests verify roles, text, and order, not just item count.
- [ ] Parameterized test covering even, odd, and tiny capacities.
- [ ] Repository test verifying snapshot replacement and persisted read order.
- [ ] Test verifying A/B isolation and scoped conversation clearing.
- [ ] Input validation tests for invalid inputs.
- [ ] Test plan covering Advisor, streaming, concurrency, retries, and privacy at the proper layers.
- [ ] No paid LLM calls needed for window unit tests.
- [ ] No personal data or secrets logged in test fixtures.

### 18.3. Official sources

- [Spring AI 2.0 — Chat Memory, MessageWindowChatMemory, and turn-boundary eviction](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0.1 — MessageWindowChatMemory Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI 2.0.1 — Builder and maxMessages Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.Builder.html)
- [Spring AI 2.0.1 — ChatMemoryRepository / saveAll Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI 2.0 — ChatClient API and MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI — MessageWindowChatMemory source (check against actual release tag)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)
- [JUnit 5 — Writing tests and parameterized tests](https://junit.org/junit5/docs/current/user-guide/)
- [Spring AI — Current Chat Memory and Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

### 18.4. Note on changes in Spring AI 2.1.x

Starting in Spring AI **2.1.0**, legacy `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` are marked **deprecated**, scheduled for removal in **3.0.0**; the replacement direction is **Session Memory**. Window construction, event storage, and compaction in Session Memory have different contracts. When upgrading, migrate tests to the **new semantics** rather than just renaming classes and keeping every assertion from this lesson. Tests for access control, ordering, SYSTEM policy, and avoiding duplicate writes remain valuable, though fixtures and APIs must be redesigned.

**Conclusion:** Proper testing of `MessageWindowChatMemory` must verify **which messages are kept**, **which turns are evicted**, **whether the active SYSTEM remains and updates correctly**, and **whether roles and ordering stay intact**. Asserting only list length or LLM output is insufficient. Combine fast unit tests, repository contract tests, Advisor integration tests, and concurrency/deletion tests so conversational memory is both useful and safe.


