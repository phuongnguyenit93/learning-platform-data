# Compatibility Testing When Swapping Repositories Under the Same Memory Policy

## 1. Objective and Scenario to Solve

You are building a Spring Boot chatbot using `ChatClient`, `MessageChatMemoryAdvisor`, and `MessageWindowChatMemory.maxMessages(10)`. During prototyping, memory uses `InMemoryChatMemoryRepository`; for deployment, the team wants to switch to JDBC, Redis, MongoDB, or Neo4j for durable storage shared across multiple instances. The question is not merely **“Does the application still boot?”**—it is:

> After swapping `ChatMemoryRepository`, does **the exact same memory policy** still return the right messages, preserve ordering, bound the window, isolate conversations, delete by ID, and restore history as before?

An application may continue calling the model and replying plausibly while silently dropping `ToolResponseMessage`s, reading in reverse order, expiring records sooner than expected, or mixing data on a mistaken `conversationId`. Therefore you must verify at the **repository boundary**, the **`ChatMemory` boundary**, and the **`ChatClient`/Advisor boundary**, rather than relying solely on an LLM-generated reply.

Within the **SPRING_AI_MEMORY_ADVISORS** module, chapter **Memory Customization**, this lesson focuses on swapping storage backends while preserving conversational business semantics. After this lesson, you will be able to:

- Clearly separate **memory policy** (`ChatMemory`) from **storage capabilities** (`ChatMemoryRepository`).
- Write a reusable suite of **contract tests** across repositories covering save/read/delete, ordering, roles, isolation, windowing, and system messages.
- Identify differences hidden behind the common interface: tool calls, media/metadata, TTL, timestamps, schemas, and concurrency.
- Configure Spring Boot to swap repositories without accidentally creating two data sources or altering policy.
- Plan data copying, parallel verification, cutover, and rollback when migrating to persistent stores.
- Assess security, cost, performance, and consistency risks, and know when **Session Memory** fits better than swapping legacy repositories.

**Version scope:** Contract examples primarily target Spring AI **1.1.x/2.0.x**; legacy APIs still run on **2.1.0**, though `ChatMemory`, `ChatMemoryRepository`, built-in chat memory repositories, and `MessageChatMemoryAdvisor` are **deprecated as of 2.1.0** and slated for removal in **3.0.0**. For greenfield apps or full tool-calling history on JDBC, prefer **Session Memory**. Do not apply Spring AI 2.1.0 backend claims to unverified versions.

## 2. Architectural Boundary: “Policy” Is Not “Repository”

```mermaid
flowchart TD
    U["User request + authorized conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory: MessageWindowChatMemory(maxMessages=10)"]
    M --> R{"ChatMemoryRepository"}
    R --> I[("InMemory")]
    R --> J[("JDBC")]
    R --> D[("Redis / Neo4j / MongoDB / Cassandra")]
    C --> L["ChatModel"]
```

Three responsibilities are separated:

| Layer | Responsibility | Invariants When Swapping Repositories |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | Extracts ID from request, injects prior messages into prompt, saves turn via `ChatMemory` | Same `conversationId` extraction, Advisor order, and tool-loop handling |
| `ChatMemory` / `MessageWindowChatMemory` | Policy for reading, appending, and trimming by message count, retaining system messages and turn boundaries | Same `maxMessages`, same `SystemMessage` and turn-boundary rules |
| `ChatMemoryRepository` | Saves, restores, and deletes **message snapshots** by ID | Must satisfy all contracts that the policy and business logic depend on |
| `ChatModel` | Generates replies from the assembled prompt | Does not need changes solely due to swapping the memory store |

**You can swap the repository without changing the policy**, for example:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

`repository` can be any `ChatMemoryRepository` implementation. However, substitutability **at the Java type level** does not imply equivalence **in data fidelity, durability, or side effects**.

Another distinction: `VectorStore` persists `Document`s and embeddings for semantic retrieval, yet is **not** a `ChatMemoryRepository` you can plug into that variable. `VectorStoreChatMemoryAdvisor` is a separate mechanism injecting semantically similar memory text into prompts; it does not guarantee ordered role-preserving message records like `MessageWindowChatMemory`.

## 3. Minimum Contract of `ChatMemoryRepository`

The legacy repository API centers on these operations:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

// repository is the bean injected / created in the test.
repository.saveAll(conversationId, messages);

List<Message> restored =
        repository.findByConversationId(conversationId);

repository.deleteByConversationId(conversationId);
```

**Note:** `saveAll(id, messages)` writes the **snapshot list** for a conversation, **not** an append-only event log. `ChatMemory.add` typically loads prior data, appends new messages, applies windowing, and asks the repository to save the result. If a custom repository implements `saveAll` as “append every element,” each `ChatMemory` turn can **duplicate older messages**.

Invariants to lock down before swapping stores:

1. **Partitioning:** an ID reads/writes/deletes only its own data; two IDs never bleed across.
2. **Ordering:** `findByConversationId` returns messages in valid oldest-to-newest order regardless of physical database scan order.
3. **Snapshot replacement:** a second write replaces the list with the new snapshot rather than appending a copy of the prior snapshot.
4. **Type fidelity:** for every message type required by the app, roles, text, structured tool calls, tool results, and metadata round-trip cleanly.
5. **Empty/delete semantics:** new IDs return empty lists; deleting one ID clears it without affecting other IDs.
6. **Window compatibility:** `MessageWindowChatMemory`'s trimming policy behaves accurately over messages restored by the repository.
7. **Durability/TTL:** restarts, multi-JVM sharing, retention deadlines, and recovery meet product requirements.
8. **Failure semantics:** timeouts, write failures, and concurrent updates never silently mix histories or drop critical messages.

The base contract **does not promise** optimistic locking, full-cycle transactions spanning read–modify–write, uniform metadata normalization, or persistence for every `MessagePart` subtype.

## 4. Compatibility Matrix Across Legacy Chat Memory Repositories

Before running tests, build a capability matrix matched to your Spring AI version and backend configuration:

| Repository | Restores User/Assistant Text | Full Tool-Call / Tool-Response Storage | Durability / Environment | Specific Items to Test |
| --- | --- | --- | --- | --- |
| `InMemoryChatMemoryRepository` | Yes | **Yes** | Single-JVM RAM, lost on restart | Same-JVM concurrency; not shared across pods |
| `JdbcChatMemoryRepository` | Yes | **No** in legacy API: filters tool messages on write | Shared RDBMS if schema, transactions, connections are right | `sequence_id`, schema migration, timestamp metadata, transactions |
| `RedisChatMemoryRepository` | Yes | **Yes** (per 2.x docs) | Redis Stack with configured persistence/HA | TTL, key prefix, read message caps, indexes |
| `Neo4jChatMemoryRepository` | Yes | **Yes** (per 2.x docs) | Graph DB with backend data and indexes | Labels, message indexes, tool nodes, consistency |
| `MongoChatMemoryRepository` | Yes | **No**: tool messages filtered in legacy API | Durable MongoDB per cluster config | TTL index, timestamps, ordering |
| `CassandraChatMemoryRepository` | Yes | **No**: tool messages filtered in legacy API | Distributed store with policy TTLs | Time-series schema, timestamp/order, TTL |

**Three crucial notes:**

- **“Lacks tool support” does not mean tools fail to run.** Tool loops still execute within a single turn; the gap appears when you must **save/restore tool transcripts across turns**.
- JDBC/MongoDB/Cassandra may **silently filter out** `AssistantMessage`s carrying tool calls and `ToolResponseMessage`s during `saveAll`. An integration test checking only that no exception was thrown will miss this data loss.
- `Neo4jChatMemoryRepository` is a graph-backed chat memory store—it does **not** automatically become `Neo4jVectorStore`; the two abstractions serve different purposes.

Per Spring AI 2.0/2.1 docs, `MessageChatMemoryAdvisor` defaults to order `HIGHEST_PRECEDENCE + 200`, sitting outside `ToolCallingAdvisor` at `+300`, so it normally records only **the user message and final assistant reply**. That default aligns with every repository in the table. **Only when full tool transcripts must be saved** with the memory advisor **inside** the tool loop do you need full tool-message support; on JDBC, migrate to Session Memory instead of accepting data loss.

## 5. Freezing the Policy Before Swapping the Store

In Spring Boot configuration, define the policy **once** and keep the repository as a swappable dependency:

```java
package com.example.memorycompat;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryPolicyConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(8)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem(
                        "You are a Spring AI study assistant. Answer accurately.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

**Never change `maxMessages(8)` to `maxMessages(20)` at the same time you swap databases** and then blame incompatibilities on the repository. Isolate any changes to policy, advisor order, model/provider, conversation ID format, or prompt templates into separate experiments.

On each request:

```java
String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .call()
        .content();
```

`authorizedMemoryKey` is a conversation key whose **ownership was verified by the server** before invoking `ChatClient`. Never let clients pick someone else's ID; `ChatMemoryRepository` does not authenticate users or tenants.

When toggling between two backends via Spring Profiles, ensure **exactly one `ChatMemoryRepository` bean is active** and starter auto-configuration does not register a surprise second bean. Especially if both JDBC and Redis starters sit on the classpath, verify auto-configuration conditions or configure explicit qualifiers/profiles. Never let an Advisor read from repository A while a probe or cleanup job deletes from repository B.

## 6. Writing Reusable Contract Tests Independent of the LLM

Start by testing the **repository directly**, then test the **`MessageWindowChatMemory` policy**. That way, any discrepancy points clearly to **storage** or **memory policy**.

### 6.1. Test Suite for Save/Read/Snapshot Replacement and Conversation Isolation

This JUnit helper runs against any valid `ChatMemoryRepository`. All test IDs embed UUIDs to avoid colliding with real data.

```java
package com.example.memorycompat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

public final class RepositoryCompatibilityChecks {

    private RepositoryCompatibilityChecks() {}

    private static List<MessageType> roles(List<Message> messages) {
        return messages.stream()
                .map(Message::getMessageType)
                .toList();
    }

    private static List<String> texts(List<Message> messages) {
        return messages.stream()
                .map(Message::getText)
                .toList();
    }

    public static void verifyBasicContract(ChatMemoryRepository repository) {
        String alice = "compat-alice-" + UUID.randomUUID();
        String bob = "compat-bob-" + UUID.randomUUID();
        try {
            assertTrue(repository.findByConversationId(alice).isEmpty());

            List<Message> firstSnapshot = List.of(
                    new UserMessage("U1: I am learning Java"),
                    new AssistantMessage("A1: Understood"));

            repository.saveAll(alice, firstSnapshot);
            assertEquals(
                    List.of(MessageType.USER, MessageType.ASSISTANT),
                    roles(repository.findByConversationId(alice)));
            assertEquals(
                    List.of("U1: I am learning Java", "A1: Understood"),
                    texts(repository.findByConversationId(alice)));

            // Second ID must never see contents of the first ID.
            repository.saveAll(bob, List.of(
                    new UserMessage("Bob: BOB-202")));
            assertEquals(
                    List.of("Bob: BOB-202"),
                    texts(repository.findByConversationId(bob)));
            assertEquals(2,
                    repository.findByConversationId(alice).size());

            // saveAll is SNAPSHOT WRITE, not append.
            repository.saveAll(alice, List.of(
                    new UserMessage("U2: new snapshot")));
            assertEquals(
                    List.of("U2: new snapshot"),
                    texts(repository.findByConversationId(alice)));

            repository.deleteByConversationId(alice);
            assertTrue(repository.findByConversationId(alice).isEmpty());
            assertEquals(
                    List.of("Bob: BOB-202"),
                    texts(repository.findByConversationId(bob)));
        }
        finally {
            repository.deleteByConversationId(alice);
            repository.deleteByConversationId(bob);
        }
    }
}
```

This verification proves:

- **USER → ASSISTANT** order and text survive a simple snapshot.
- A second `saveAll` **replaces the list** instead of duplicating prior content.
- Two conversations remain isolated.
- `deleteByConversationId` removes only the targeted conversation.

It **does not yet prove** tool metadata persistence, media handling, concurrency safety, survival across restarts, or encryption/TTL compliance. Those require extended backend-specific contract tests.

### 6.2. Running the Same Contract on InMemory

```java
package com.example.memorycompat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;

class InMemoryRepositoryContractTest {

    @Test
    void behavesLikeChatMemoryRepository() {
        RepositoryCompatibilityChecks.verifyBasicContract(
                new InMemoryChatMemoryRepository());
    }
}
```

When switching to JDBC or Redis, **do not alter `verifyBasicContract`**. Simply write a test adapter injecting the backend configured under the test profile, e.g.:

```java
package com.example.memorycompat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ConfiguredRepositoryContractTest {

    @Autowired
    ChatMemoryRepository repository;

    @Test
    void mustSatisfySameBasicContract() {
        RepositoryCompatibilityChecks.verifyBasicContract(repository);
    }
}
```

Against a real backend, configure an **isolated test database**, matching schemas/migrations, and least-privilege test credentials. `@SpringBootTest` only boots the application context; it does not start PostgreSQL, Redis Stack, or Neo4j automatically. Use Testcontainers in your project test suite, and **never run** this test against a production database.

## 7. Verifying Identical Window Policy Behavior

A backend returning exact snapshots does not automatically prove `MessageWindowChatMemory` behaves as expected over that backend's restored objects. Test using the **same builder and `maxMessages`**:

```java
package com.example.memorycompat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class WindowPolicyChecks {

    private WindowPolicyChecks() {}

    private static List<String> texts(List<Message> messages) {
        return messages.stream().map(Message::getText).toList();
    }

    public static void verify(ChatMemoryRepository repository) {
        String id = "window-check-" + UUID.randomUUID();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(4)
                .build();

        try {
            memory.add(id, List.of(
                    new UserMessage("U1"),
                    new AssistantMessage("A1")));
            assertEquals(
                    List.of("U1", "A1"),
                    texts(memory.get(id)));

            memory.add(id, List.of(
                    new UserMessage("U2"),
                    new AssistantMessage("A2")));
            assertEquals(
                    List.of("U1", "A1", "U2", "A2"),
                    texts(memory.get(id)));

            memory.add(id, List.of(
                    new UserMessage("U3"),
                    new AssistantMessage("A3")));

            // 4-message policy must evict turn U1/A1.
            assertEquals(
                    List.of("U2", "A2", "U3", "A3"),
                    texts(memory.get(id)));
            assertEquals(
                    texts(memory.get(id)),
                    texts(repository.findByConversationId(id)));

            memory.clear(id);
            assertTrue(memory.get(id).isEmpty());
        }
        finally {
            repository.deleteByConversationId(id);
        }
    }
}
```

In a plain user/assistant scenario with `maxMessages(4)`, three turns should leave **the two most recent turns**. In Spring AI 2.x, window eviction respects **turn boundaries** and keeps `SystemMessage`; when tool calling adds multiple messages inside one turn, the retained count may be **fewer than** `maxMessages`. Therefore:

1. Test `maxMessages` with simple `USER`/`ASSISTANT` pairs to verify baseline policy behavior.
2. Separately test a turn containing multiple assistant/tool messages to verify whether eviction honors turn boundaries.
3. Test a new `SystemMessage` superseding an older one so two conflicting policies do not linger.
4. Measure **tokens** if context budgeting is required; `maxMessages=4` caps neither at 4 tokens nor 4,000 tokens.

**Suggested `SystemMessage` test:** add `new SystemMessage("policy v1")` followed by `"policy v2"` under the same ID; verify only the newer system message remains active per your version's policy. Meanwhile, you **do not need** to save `ChatClient`'s default system prompt into memory every turn: client-level system instructions and application-persisted memory messages are separate sources.

## 8. Extended Contracts: Tool Calls, Tool Results, and Multimodal Content

A new repository can pass text-only tests yet drop critical messages when memory sits **inside the `ToolCallingAdvisor` loop**. Test with a fixture like:

```text
USER            "Look up my progress"
ASSISTANT       ToolCall(id="call-42", name="getProgress", arguments="{}")
TOOL            ToolResponse(id="call-42", name="getProgress", data="{...}")
ASSISTANT       "You have completed 12 lessons."
```

In Spring AI 2.0/2.1, `AssistantMessage.ToolCall` and `ToolResponseMessage.ToolResponse` provide ID-bearing constructors to preserve correlation. Fixture example:

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

AssistantMessage requestTool = AssistantMessage.builder()
        .content("")
        .toolCalls(List.of(new AssistantMessage.ToolCall(
                "call-42", "function", "getProgress", "{}")))
        .build();

ToolResponseMessage toolResult = ToolResponseMessage.builder()
        .responses(List.of(new ToolResponseMessage.ToolResponse(
                "call-42", "getProgress", "{\"completed\":12}")))
        .build();

List<Message> toolTurn = List.of(
        new UserMessage("Look up my progress"),
        requestTool,
        toolResult,
        new AssistantMessage("You have completed 12 lessons."));
```

Spring AI 2.1.0 builders still provide methods compatible with `toolCalls(...)` and `responses(...)`, yet starting in 2.1.0 messages can hold ordered **`MessagePart`s**. For multimodal or provider-specific parts, inspect `getParts()`, media, reasoning, and replay-critical attributes—not `getText()` alone.

A deeper check using the same fixture:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.ToolResponseMessage;

public static void verifyFullToolRoundTrip(
        ChatMemoryRepository repository, List<Message> toolTurn) {

    String id = "tool-contract-" + UUID.randomUUID();
    try {
        repository.saveAll(id, toolTurn);
        List<Message> loaded = repository.findByConversationId(id);

        assertEquals(4, loaded.size());
        assertEquals(
                List.of(MessageType.USER, MessageType.ASSISTANT,
                        MessageType.TOOL, MessageType.ASSISTANT),
                loaded.stream().map(Message::getMessageType).toList());

        AssistantMessage callMessage =
                (AssistantMessage) loaded.get(1);
        assertEquals("call-42",
                callMessage.getToolCalls().get(0).id());

        ToolResponseMessage resultMessage =
                (ToolResponseMessage) loaded.get(2);
        assertEquals("call-42",
                resultMessage.getResponses().get(0).id());
    }
    finally {
        repository.deleteByConversationId(id);
    }
}
```

**This snippet is a helper method to add inside a test/helper class**, not a standalone Java class. Invoke it **only when product requirements mandate full tool-message support in the repository**. Failing on legacy `JdbcChatMemoryRepository`, `MongoChatMemoryRepository`, or `CassandraChatMemoryRepository` is **expected characterization of backend capability**, not a reason to delete assertions to “make tests green.”

### Do Not Confuse Role Preservation with Full Object Fidelity

A test checking only `[USER, ASSISTANT, TOOL]` can miss:

- Tool calls losing `id`, `name`, `arguments`, or ordering when an assistant invokes multiple tools.
- Tool responses changing IDs or losing error flags, media, or JSON payloads.
- Timestamps/metadata shifting across round-trips.
- Multimodal `AssistantMessage`s losing images, audio, or provider-specific `MessagePart`s.
- Multiple tool-call results losing correlation upon reload.

Define upfront **which exact business fields must survive**. Technical metadata added by a repository, such as internal timestamps, need not match the input byte-for-byte as long as the contract permits it and domain fields stay intact.

## 9. Timestamps, Ordering, and TTL: Subtle Differences

Even when two repositories both return `List<Message>`, how they persist and sort entries can differ:

| Dimension | Risk When Swapping Stores | How to Test |
| --- | --- | --- |
| Message order | Sorting by timestamp may fail to tie-break rapid writes; without deterministic order, turns flip | Save multiple rapid messages, read back, assert exact source order; re-test after restart |
| Timestamps | Backends inject write-time metadata; copying to a new store may lose original timestamps | Decide which timestamp field is authoritative and include it in migration |
| TTL | Redis/Mongo/Cassandra enforce distinct TTL mechanics, expiring records outside window policy | Use controlled clocks/tests and verify reads past TTL, distinct from explicit deletes |
| Returned message caps | Redis configures `max-messages-per-conversation` and query return limits | Test counts exceeding backend caps, not just `maxMessages` |
| Indexes/schemas | Missing indexes, stale schemas, or wrong versions | Verify migrations, query plans, smoke tests, and replay/cutover validation |
| `SystemMessage` | Adding new system messages, retaining old ones, or mis-trimming | Test with `MessageWindowChatMemory` and inspect post-Advisor prompts |

### JDBC: `sequence_id` and Schemas Since Spring AI 2.0

Per Spring AI 2.0+ docs, `JdbcChatMemoryRepository` maintains ordering via a **`sequence_id`** column alongside a `timestamp` column. Timestamps are exposed in metadata under `JdbcChatMemoryRepository.CONVERSATION_TS` in supporting versions. When upgrading or swapping from older schemas:

1. Read the upgrade notes for your **exact version** and inspect the existing schema.
2. Author Flyway/Liquibase migrations for columns/indexes as documented; never assume production tables self-upgrade.
3. With `initialize-schema=never`, ensure migrations ran first; the default `embedded` setting auto-initializes only embedded databases.
4. Verify ordering with a multi-message fixture across restarts and multiple pods.
5. Never treat “sort by timestamp and drop `sequence_id`” as an unconditional substitute.

Example JDBC configuration:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`initialize-schema: never` is appropriate when the project **already** runs Flyway/Liquibase—not as a workaround for missing-table errors. Know the exact database, schema, and dialect your app targets.

### Redis, Mongo, and Cassandra: Expiration Policies

- Redis configures `time-to-live`, `key-prefix`, indexes, and query limits; requires Redis Stack with matching RedisJSON/query engine.
- Mongo enforces TTL only when a **TTL index** exists; setting `ttl` while disabling `create-indices` may have no effect.
- Cassandra applies backend write-level TTLs and time-series storage; records can expire before the application tries to restore them.

`maxMessages` and storage retention are **orthogonal**: a window may keep six messages while the DB retains them well before TTL; conversely, TTL can wipe an entire conversation even when `maxMessages` is 100. Test both scenarios.

## 10. Verifying Behavior Through ChatClient and Advisors

Direct repository contract tests prove only that **storage** obeys the API. A final check must test the **actual `ChatClient` flow**:

```java
String conversationId = "smoke-" + UUID.randomUUID();
try {
    chatClient.prompt()
            .user("Test marker is JAVA-42.")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();

    List<Message> afterFirstTurn =
            chatMemory.get(conversationId);

    chatClient.prompt()
            .user("What test marker did I just say?")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();

    List<Message> afterSecondTurn =
            chatMemory.get(conversationId);
}
finally {
    chatMemory.clear(conversationId);
}
```

**Note:** `UUID`, `List`, `Message`, and `ChatMemory` are imported/available in the enclosing test class; this is an illustrative test snippet, not a standalone program. Verify:

- After turn one, complete `UserMessage` and `AssistantMessage` exist.
- Before turn two, the memory advisor **reads back the exact marker** from the new repository.
- The outbound prompt to the model on turn two actually includes history with **roles**. Use a mock model or a custom advisor **after the memory advisor** to observe the assembled prompt in tests.
- After turn two, counts, roles, ordering, and contents in the repository match `maxMessages`.
- A fresh ID sees zero data from prior IDs.

**Never assert solely on the LLM's reply text.** A model might guess a marker or answer poorly despite accurate history injection. Inspect prompt structures, repository state, and deterministic assertions.

When `ToolCallingAdvisor` is active, run at least one test **without tools** and one **with tools**. The default memory advisor outside the tool loop usually only needs the repo to store user/final assistant messages. If you move the memory advisor inside the tool loop, run section 8's contract test to prove the repo persists full tool transcripts.

## 11. Multi-Instance, Restart, and Recovery Testing

Single-JVM tests cannot catch every durability difference:

```mermaid
flowchart TD
    U["User A + authorized conversationId"] --> LB["Load balancer"]
    LB --> P1["Pod A: ChatClient + MemoryWindow"]
    LB --> P2["Pod B: ChatClient + MemoryWindow"]
    P1 --> DB[("Shared / persistent repository")]
    P2 --> DB
    DB --> B["Backup / monitoring / retention"]
```

Execute these scenarios in a test environment:

| Scenario | Procedure | Acceptance Criteria |
| --- | --- | --- |
| Restart | Save two turns, restart app, read with same ID | Retained history survives on durable backends |
| Multi-pod | Write via Pod A, read via Pod B | Identical message list and ordering |
| Failover | Kill pod or sever backend connection mid-turn | App distinguishes uncommitted vs. committed errors; never claims false save success |
| Recovery | Restore a backup into a test environment | Exact schema, IDs, order, and mandatory fields intact |
| TTL | Wait past TTL or simulate clock appropriately | Expires per policy without leaking from caches/indexes |
| Isolation | Two tenants send nearly identical questions with distinct IDs | Zero cross-bleed into the other tenant's prompt |

Repositories do not authenticate users. **Another user's `conversationId`, even if stored in JDBC, must be rejected by the API layer before reading.** If ID generation formats change during migration, maintain an old-to-new ID mapping/migration so conversations are neither merged nor lost.

## 12. Write Contention: Swapping Backends Does Not Fix Lost Turns

`MessageWindowChatMemory` typically executes **read → append/trim → save snapshot**. Two concurrent requests targeting the same `conversationId` can interleave:

```text
T0: history = [U1, A1]
T1: Request R2 reads [U1, A1]
T2: Request R3 reads [U1, A1]
T3: R2 writes [U1, A1, U2, A2]
T4: R3 writes [U1, A1, U3, A3]
=> R2 may be lost even though the request succeeded.
```

Even when each `saveAll` runs inside a database transaction, the **overall read–modify–write cycle** orchestrated by `ChatMemory` is rarely wrapped in a single lock or transaction. A repository that behaves “per contract” sequentially **may still fail** under your app's concurrency profile.

Common mitigations:

- **One active turn per conversation:** queue or serialize per memory key while letting unrelated conversations run concurrently.
- **Versioning / optimistic locking:** add a backend version column and resolve conflicts/retries at the orchestration layer; the legacy contract lacks built-in CAS, requiring application extension.
- **Multi-pod distribution:** use distributed queues or leases/locks; in-JVM `synchronized` blocks do not stop peer pods from overwriting.
- **Idempotency:** bind a request ID so retries never duplicate turns, especially when tools have side effects.
- **Success timing:** distinguish “model produced an answer” from “memory committed”; instrument and handle write failures honestly.

Add one integration test for **two concurrent requests on the same ID** and one for **two distinct IDs**. Concurrency bugs can stay hidden unless barriers/latches force both requests to read the same snapshot concurrently; never declare “race-free” just because two threads happened to pass once.

## 13. Migrating Data Safely Between Two Repositories

Swapping a bean against an empty database **does not move old data automatically**. When users must continue conversations across deployments, plan a migration.

### Recommended Steps

1. **Inventory:** enumerate conversation IDs from an authorized **conversation registry or source of truth**. Never assume every `ChatMemoryRepository` implementation exposes a complete, unthrottled ID scan.
2. **Scope:** decide whether to migrate **window-trimmed snapshots** or full transcripts. Messages previously evicted by an older window cannot be resurrected from the old repository.
3. **Freeze policy:** lock down `maxMessages`, advisor order, tokenizer assumptions, key formats, and tool/media requirements.
4. **Backup:** back up the legacy store and verify restore capability using authorized access in protected environments.
5. **Copy strategy:** during a maintenance window, pause writes, read snapshots by ID, write `saveAll` to the target store, and verify readback.
6. **Compare:** check conversation counts, role/text/order lists, required fields, zero ID collisions, TTLs, and tool-message fidelity.
7. **Cutover:** switch DI/configuration so every pod points to the **single** new repository; run a canary and watch error rates and p95 latency.
8. **Rollback:** keep the old store recoverable. If new turns were already written to the new store, rollback requires **back-syncing post-cutover turns**; flipping config backward blindly loses recent history.
9. **Retire:** decommission legacy data/stores only after the rollback window closes and retention, backup, and legal requirements are satisfied.

```mermaid
flowchart LR
    A["Old repository"] --> S["Export snapshot per authorized ID"]
    S --> V["Verify roles, order, metadata, tool types"]
    V --> N["New repository"]
    N --> P["Read back / compare contract"]
    P -->|"PASS"| C["Canary -> Cutover"]
    P -->|"FAIL"| B["Halt cutover, keep old store"]
```

**Do not enable ad hoc dual-writes** by chaining two `saveAll` calls and treating them as a distributed transaction. One write can succeed while the other fails, or two message windows can diverge mid-flight. For zero-downtime migration, use an ordered outbox/change stream, watermarks, idempotent retries, and post-copy verification before switching reads.

### Illustrative Migration Pseudocode

```java
// oldRepository and newRepository beans must point to approved
// test or migration backends.
for (String id : authorizedConversationIds) {
    List<Message> source =
            oldRepository.findByConversationId(id);

    newRepository.saveAll(id, source);
    List<Message> restored =
            newRepository.findByConversationId(id);

    // Compare by required contract (roles, text, order,
    // metadata/tools/media), not element count alone.
    verifyMigrationResult(id, source, restored);
}
```

`authorizedConversationIds` and `verifyMigrationResult` are **application abstractions**, not built-in methods. Against a backend lacking tool-message support, migration **must fail deliberately** if the source contains tool transcripts that must be kept. Never silently drop incompatible messages and report success.

## 14. Monitoring Performance, Cost, and Failure Behavior

Replacing `InMemory` with a networked backend introduces network latency, connection pools, retries, and storage costs. Even with identical Java APIs, per-turn latency can rise because the memory advisor typically **reads before and writes after** the model call.

| Metric | Why It Matters | How to Measure |
| --- | --- | --- |
| `memoryReadP50/P95/P99` | History loads before model execution | Timer around `ChatMemory.get` or repository read |
| `memoryWriteP50/P95` | Post-turn writes affect UX and consistency | Timer around save and commit confirmation |
| `memoryReadErrors` / `writeErrors` | Chat may return an answer while memory fails to commit | Counters categorized by timeout, connection, serialization |
| `conversationSize` | Too many messages or an oversized message | Message count and estimated tokens; never log PII |
| `poolUtilization` | Multiple pods can saturate JDBC/Redis/Neo4j pools | Driver/DB metrics and circuit breakers |
| `expiredConversations` | Misaligned TTLs can drop active history | Counts by backend and actual expiration timestamps |
| `duplicateOrLostTurns` | Races or dual-writes corrupt transcripts | Check request IDs, versions, event counts |
| `promptTokens` | Message windows do not guarantee a token ceiling | Provider usage metrics compared against token budgets |

**Cost:** JDBC brings storage, backup, and query cost; Redis brings RAM/TTL/index cost; Neo4j brings node/relationship/index cost; and models still charge input tokens for replayed history. Pick backends not solely for low latency, but for **durability, privacy, recoverability, and verified semantics**.

**Security:** every message may carry personal data, corporate secrets, tokens inside tool results, or RAG-injected context. Enforce encryption at rest and in transit, database permissions, compliant TTL/retention, and deletion workflows. Never export raw transcripts to metrics or copy customer data into test fixtures.

**Observability:** healthy telemetry tags repository type and schema version; avoid using real `conversationId` values as metric labels due to high cardinality and identifier exposure. Use anonymized correlation IDs in access-restricted logs.

## 15. When Should You Switch to Session Memory Instead of Swapping Legacy Repositories?

Starting in **Spring AI 2.1.0**, Spring AI recommends **Session Memory** for new applications. It uses an **append-only event log** paired with an **active view** for prompts, so windowing/compaction never deletes underlying events. With structured events and turn-boundary management, Session Memory fits tool transcripts and complex flows much better.

| Goal | Legacy API: Chat Memory | New API: Session Memory |
| --- | --- | --- |
| Wiring into `ChatClient` | `MessageChatMemoryAdvisor.builder(memory)` | `SessionAdvisors.builder(sessionService).build()` |
| Conversation key | `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(id)` |
| Window policy | `MessageWindowChatMemory.maxMessages(n)` | Event filters / compaction over the active view |
| Write & read | `ChatMemory.add/get/clear` | `SessionService.appendMessage/getActiveMessages/delete` and event log |
| Persistent backend | `JdbcChatMemoryRepository` (tool limitations) | `JdbcSessionRepository` (designed for full tool messages) |
| Swapping stores | Can keep `ChatMemory` when backends match | Implement/configure an appropriate `SessionRepository` |

Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = chatClient.prompt()
        .user("Please continue the Spring AI lesson.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`chatModel`, `sessionService`, and `sessionId` come from verified configuration/handlers. With `spring-ai-starter-model-session-jdbc`, `SessionService` auto-configures over a compatible `DataSource`. Note:

- `JdbcSessionRepository` **does not automatically read** legacy `SPRING_AI_CHAT_MEMORY` rows—it requires an explicit data and model migration.
- `Session Memory` does not automatically enforce ID ownership, universal concurrency safety, or RAG/`VectorStore` linking; business contracts must still verify them.
- Extend **`AbstractSessionRepositoryContractTests`** (when building a custom `SessionRepository`) plus dedicated concurrency/ACL/tool tests rather than reusing legacy `ChatMemoryRepository` checks verbatim.

**Decision point:** if your sole requirement is **swapping InMemory for a persistent store to retain recent USER/ASSISTANT pairs**, legacy `ChatMemoryRepository` can suffice until you upgrade. If you need **complete tool-event logs, cross-session recovery, durable JDBC storage, and turn-based compaction**, invest in migrating to Session Memory rather than expecting a different database to give the legacy API capabilities it lacks.

## 16. Test Matrix and Go/No-Go Checklist

| ID | Test | Execute Against Both Source and Target Repositories | Priority |
| --- | --- | --- | --- |
| C01 | Unknown ID returns empty list | `findByConversationId` with fresh ID | Mandatory |
| C02 | Text and role round-trip | `USER → ASSISTANT`; compare text/roles/order | Mandatory |
| C03 | Snapshot replacement | Two writes to same ID without duplication | Mandatory |
| C04 | Isolation | Two IDs/tenants; cross-reads never leak | Mandatory |
| C05 | Deletion | Delete one ID; verify other ID unchanged | Mandatory |
| C06 | Message window | `maxMessages(4)`, add three turns, keep last two | Mandatory |
| C07 | System messages | New system supersedes old without dropping policy | Mandatory if using system memory |
| C08 | Tool messages | Assistant tool-call + `ToolResponse` ID and arguments | Mandatory if memory is in tool loop |
| C09 | Metadata/media | Timestamps, media, ordered parts | Mandatory if required by domain |
| C10 | Restart/multi-pod | Write from Pod A, read from Pod B and post-restart | Mandatory for durable stores |
| C11 | TTL/retention | Expires on schedule and deletes cleanly | Mandatory if retention applies |
| C12 | Same-ID concurrency | Force two requests to read same snapshot; no lost turns | Mandatory under concurrent load |
| C13 | Failover | DB outage, network timeouts, retries, commit distinction | Mandatory in production |
| C14 | End-to-end Advisor | Model/probe observes exact history without duplicates | Mandatory |
| C15 | Schema/cutover | Migration, per-ID verification, rollback | Mandatory when moving legacy data |
| C16 | Security | User B cannot read/delete A's ID | Mandatory |
| C17 | Load/cost | P95 memory I/O, token usage, DB pool utilization | Mandatory per SLO |

### Exercise 1 — Same Contract on Two Backends

Run `RepositoryCompatibilityChecks.verifyBasicContract` and `WindowPolicyChecks.verify` with `InMemoryChatMemoryRepository`. Then configure a `JdbcChatMemoryRepository` against a test database, **without changing** either helper, and compare results. For any failure, classify whether it stems from API contract, schema, transactions, or test fixtures.

### Exercise 2 — Proving Tool-Message Limits

Build a fixture with an `AssistantMessage` containing a tool call ID, a `ToolResponseMessage` with the matching ID, and a final assistant message. Save and read back from both InMemory and legacy JDBC Chat Memory. Compare roles and structured metadata, and explain why the app can still answer correctly outside the tool loop even when JDBC omits tool messages.

### Exercise 3 — Same Policy, Different TTL

Keep `MessageWindowChatMemory.maxMessages(8)` unchanged while configuring a short TTL on test Redis. Send one turn, read immediately, and read again after expiration. Explain why TTL is not a message window and requires its own retention specification.

### Exercise 4 — Catching Lost Updates

Simulate two concurrent requests for the same ID. Use a barrier to force both reads before either writes; check whether the final snapshot keeps both turns or detects conflicts per policy. Propose per-conversation queuing or optimistic versioning; never treat occasional green runs as proof of no race.

### Exercise 5 — Planning Cutover and Rollback

Suppose a system with 50,000 conversations must move from InMemory/Redis to PostgreSQL JDBC with zero cross-tenant leaks. Draft an inventory checklist, snapshot export, write-pause window, schema migration, reconciliation, canary, rollback, and minimum go/no-go metrics.

### Final Checklist

- [ ] `ChatMemory`, `maxMessages`, system policy, and Advisor order remain unchanged when swapping backends.
- [ ] Target repository passes all **mandatory contracts** for every message type the product uses.
- [ ] Verified explicitly whether the backend persists tool calls, tool responses, media, and metadata.
- [ ] `conversationId` is server-authorized rather than a shared default ID.
- [ ] Schemas, sequences, timestamps, and TTLs have been verified on the real database.
- [ ] Multi-pod, restart, concurrent same-ID, failover, and latency tests exist.
- [ ] Legacy data has been copied, reconciled, backed up, and paired with a consistent rollback plan.
- [ ] Never declare compatibility merely because code compiles or the LLM answers plausibly.
- [ ] Evaluated **Session Memory** wherever requirements exceed legacy Chat Memory capabilities.

## 17. Conclusion and References

**The same `MessageWindowChatMemory` does not guarantee identical behavior across all `ChatMemoryRepository` backends.** To swap stores safely, freeze the policy and independently verify **per-ID snapshot contracts, roles/order, window eviction, message types, TTLs, durability, and concurrent update behavior**. The sharpest behavioral difference is that several legacy repositories filter out tool messages, while schema, TTL, and race defects may surface only after deployment. A reusable contract suite, reconciled migration, and clear rollback plan turn **go/no-go** into an evidence-based decision.

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, window eviction, conversation IDs, repositories, and migration.
- [Spring AI — Chat Memory Repositories](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): InMemory/JDBC/Cassandra/Neo4j/MongoDB/Redis ordering, schemas, TTLs, and tool-message persistence. Verify against the stable 2.1.0 release when adopting in projects.
- [Spring AI — Tool Calling Loop](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/loop.html): memory/tool ordering, messages saved by default, and backend compatibility.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): differences between Chat Memory and Session event logs, plus API migration steps.
- [Spring AI — Spring AI 2.1.0 Release](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): release notes on Session Memory and Chat Memory deprecation.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): JDBC `sequence_id` and version-upgrade API changes.
