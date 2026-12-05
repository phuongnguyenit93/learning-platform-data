# Wiring a Custom Repository into MessageWindowChatMemory

> **Chapter:** Persistence  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Scope:** Spring AI `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `ChatClient` Advisors, and combining with semantic memory.  
> **Practice Versions:** Spring AI **2.0.x** (e.g., 2.0.3), Spring Boot **4.1.x**, Java **21** (Java 17+ meets minimum requirements). Starting in Spring AI 2.1.x, traditional chat memory APIs are marked deprecated in favor of transitioning to Session Memory.

## 1. Why Do We Need a Configurable Repository?

A study assistant needs to remember what the learner just said to answer the next question. Yet there are two independent jobs:

1. **Context selection:** which messages to keep, how many messages to cap at, and which messages to drop when the window is full.
2. **Context storage:** whether messages reside in RAM, a database, or another storage system; how to look up, write, and delete by conversation ID.

Spring AI separates these two jobs via `ChatMemory` and `ChatMemoryRepository`:

| Component | Responsibility | Example |
| --- | --- | --- |
| `MessageWindowChatMemory` | Maintains a message window, handles updates and eviction | Retains at most 10 messages, prioritizing `SystemMessage` and turn boundaries |
| `ChatMemoryRepository` | Reads/writes/deletes a conversation's message list | `findByConversationId`, `saveAll`, `deleteByConversationId` |
| `InMemoryChatMemoryRepository` | Repository implementation backed by process RAM | Demos, tests, single-instance development |
| `JdbcChatMemoryRepository` | Repository implementation backed by a relational database | Preserves memory state across restarts |
| `MessageChatMemoryAdvisor` | Uses `ChatMemory` during `ChatClient` calls | Loads past history before calling the model; appends the exchange afterward |

**Core idea:** `MessageWindowChatMemory` is not hard-wired to a fixed storage technology. You can select the repository when building memory via `.chatMemoryRepository(repository)`. If omitted, the builder defaults to an in-memory repository; when durability or cross-instance sharing is needed, supply the appropriate repository.

### Learning Outcomes

After this lesson, you will be able to:

- Create a `MessageWindowChatMemory` without specifying a repository and one using a chosen repository.
- Understand how `ChatMemoryRepository` reads, performs **full replacement** writes, and deletes by conversation ID.
- Configure Spring Boot to inject an in-memory or JDBC repository into the same `ChatMemory` bean.
- Distinguish a **memory window** from a full transcript archive; never confuse persistent storage with "remembering everything forever."
- Verify post-restart readback, order preservation, security boundaries, cost, and concurrent write risks.

## 2. Relationship Between ChatClient, ChatMemory, and Repository

```mermaid
flowchart TD
    REQUEST["Request + conversationId"] --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> MEMORY["MessageWindowChatMemory<br/>decides what to keep/drop"]
    MEMORY --> API["ChatMemoryRepository<br/>storage contract"]
    API --> RAM["InMemoryChatMemoryRepository"]
    API --> JDBC["JdbcChatMemoryRepository"]
    API --> CUSTOM["Custom repository"]
    ADVISOR --> MODEL["ChatClient → ChatModel"]
    MODEL --> ADVISOR
```

A typical request proceeds in this sequence:

1. The server determines `conversationId` for an authenticated user.
2. The Advisor asks `ChatMemory` for the retained messages of that conversation.
3. `MessageWindowChatMemory` reads from the repository via `findByConversationId`.
4. The Advisor injects history into the `ChatClient` prompt; the model generates an answer.
5. The Advisor records the turn's messages into memory; `MessageWindowChatMemory` trims if exceeding `maxMessages` and writes the new list back to the repository.

Switching the repository from RAM to JDBC requires no change to the windowing algorithm; only how data is stored and read changes. However, the storage choice affects access speed, durability, shareability, message ordering, and lost-update risks.

## 3. The Contract of ChatMemoryRepository

In Spring AI 2.0.x, `org.springframework.ai.chat.memory.ChatMemoryRepository` defines four main methods:

```java
public interface ChatMemoryRepository {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

| Method | Meaning | What to Watch Out For |
| --- | --- | --- |
| `findConversationIds()` | Lists IDs known to the repository | Use only in authorized admin contexts; never expose the ID list on public APIs |
| `findByConversationId(id)` | Reads messages of one conversation | Preserves **oldest → newest order** and message roles |
| `saveAll(id, messages)` | **Replaces all** stored messages for the ID | This is not an append API; omitting old messages removes them |
| `deleteByConversationId(id)` | Deletes messages for an ID from the repository | Does not automatically delete records in backups, caches, vector stores, or other history stores |

The `saveAll` method is especially critical. Suppose the repository holds `[U1, A1]`:

```java
repository.saveAll(id, List.of(
        new UserMessage("U2"),
        new AssistantMessage("A2")));
```

After this call, the repository holds `[U2, A2]`, **not `[U1, A1, U2, A2]`**. It is `MessageWindowChatMemory.add(id, messages)` that fetches history, appends the new messages, applies limits, and calls the repository to store the result:

```java
memory.add(id, List.of(
        new UserMessage("U2"),
        new AssistantMessage("A2")));
```

Therefore, when the application needs to add a new turn, go through `ChatMemory.add(...)` or let the advisor handle it. Only call `repository.saveAll(...)` directly when intentionally replacing a snapshot, importing/migrating data, or implementing storage mechanics you control.

## 4. Option 1: Using the Default Repository with No Extra Setup

`MessageWindowChatMemory.builder()` uses `InMemoryChatMemoryRepository` if `chatMemoryRepository(...)` is not called:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(10)
        .build();
```

Characteristics:

- Requires no `DataSource`, network, or schema setup.
- The message list stays in **process memory** and is lost when the application stops or restarts.
- Every call to `builder().build()` without specifying a repository creates a separate repository owned by that memory. Never build a fresh memory per HTTP request if conversation continuity is needed.
- Suitable for learning the windowing algorithm and writing fast unit tests.

### Difference Between the Default Builder and Spring Boot's Repository Bean

In a Spring Boot application with a Spring AI starter, the framework can **auto-configure an in-memory `ChatMemoryRepository` bean** when no other repository exists. That is Spring's bean management mechanism.

```java
// Built manually via builder: uses an internal default repository inside the builder.
ChatMemory localMemory = MessageWindowChatMemory.builder().build();

// In Spring configuration, inject the existing ChatMemoryRepository bean:
@Bean
ChatMemory sharedMemory(ChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
}
```

These two approaches **do not share the same repository**. `localMemory` keeps its own private RAM store, while `sharedMemory` uses the Spring-injected repository. In multi-bean applications, prefer passing the repository explicitly so you know which store memory uses.

## 5. Option 2: Explicitly Passing a Chosen Repository

### 5.1. An In-Memory Store Can Be Shared Across Multiple Memory Objects

The plain Java example below makes no LLM calls and needs no API key:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class SharedRepositoryDemo {
    public static void main(String[] args) {
        ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

        ChatMemory memoryA = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(3)
                .build();

        ChatMemory memoryB = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(3)
                .build();

        String id = "tenant-7:user-42:thread-1";
        memoryA.add(id, List.of(
                new SystemMessage("Explain concisely."),
                new UserMessage("U1: I am learning Java."),
                new AssistantMessage("A1: Let's start with Java.")));

        // memoryB sees data written by memoryA because same repository + same ID.
        System.out.println("Memory B: " + memoryB.get(id).size()); // 3

        memoryB.add(id, List.of(
                new UserMessage("U2: What is Memory?"),
                new AssistantMessage("A2: Memory helps retain context.")));

        for (Message message : memoryA.get(id)) {
            System.out.println(message.getMessageType()
                    + ": " + message.getText());
        }
    }
}
```

**Expected output after adding U2/A2 with a limit of 3:**

```text
SYSTEM: Explain concisely.
USER: U2: What is Memory?
ASSISTANT: A2: Memory helps retain context.
```

The U1/A1 pair was evicted from **the stored window**, even though both memory objects reference the same repository. If you replace `memoryB`'s repository with `new InMemoryChatMemoryRepository()`, `memoryB` will not see the data added through `memoryA`.

### 5.2. The Repository Interface Can Point to Different Backends

The memory-creation snippet **remains unchanged**:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

The `repository` variable can be:

| Implementation | Use Case | Additional Requirements |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Local demos, tests | Not durable across restarts |
| `JdbcChatMemoryRepository` | Store state in PostgreSQL/MySQL/... | JDBC driver, `DataSource`, version-matched schema |
| `MongoChatMemoryRepository` | Document store | Spring Data Mongo and connection configuration |
| `RedisChatMemoryRepository` | Fast access, optional TTL | Redis Stack and RedisJSON/Query components per docs |
| Application-implemented repository | Custom backend or special requirements | Implement all 4 methods, preserve roles/order and `saveAll` rules |

Spring AI supports additional backends depending on release branch. Choose a repository based on real operational needs; avoid adding multiple storage starters just to "try them all" in one app, as multiple beans of the same type may conflict.

## 6. Spring Boot Integration: Injecting Repository into MessageWindowChatMemory

Example using Spring AI **2.0.x** and an already-configured model starter. Simply declare **one** `ChatMemory` bean using the Spring-managed `ChatMemoryRepository` bean:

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
public class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Then invoke `ChatClient`:

```java
String conversationId = "tenant-7:user-42:thread-1";

String answer = chatClient.prompt()
        .user("What was I studying in the previous turn?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

The Advisor reads and writes memory using `ChatMemory.CONVERSATION_ID`. Never reuse the same ID across unrelated users. Also do not call `chatMemory.add` manually to save **the same turn** when `MessageChatMemoryAdvisor` is already doing so; duplicate writes fill the window prematurely and duplicate prompt content.

### When Multiple ChatMemoryRepository Beans Exist

In Spring, a `ChatMemoryRepository repository` parameter is only autowired when the framework can unambiguously resolve a single bean. Registering multiple beans of the same type can raise `NoUniqueBeanDefinitionException`.

Choose deliberately with `@Qualifier`, or declare **one** dedicated repository for memory and pass it into `MessageWindowChatMemory`:

```java
@Bean
ChatMemory chatMemory(
        @Qualifier("primaryChatMemoryRepository")
        ChatMemoryRepository repository) {

    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
}
```

This example applies **when a bean named `primaryChatMemoryRepository` already exists** and requires importing `org.springframework.beans.factory.annotation.Qualifier`. If the app has only one repository bean, `@Qualifier` is unnecessary. Avoid declaring an extra in-memory bean when auto-configuration already creates the needed bean.

## 7. Option 3: Replacing the Repository with JDBC

JDBC allows storing memory messages in a relational database and reading them back from another instance or after a restart. Wiring into `MessageWindowChatMemory` **is identical to in-memory**; changes lie mainly in dependencies and datasource configuration.

### 7.1. Add the Repository Starter and Driver

In a `pom.xml` that already imports the Spring AI BOM (e.g., `spring-ai-bom:2.0.3`), add:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>

<!-- Example when using PostgreSQL. -->
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

In Gradle Groovy DSL, the equivalent is:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
```

Spring Boot dependency management and the Spring AI BOM must be configured beforehand to manage versions. If the project does not already auto-configure `DataSource`/`JdbcTemplate`, ensure the appropriate JDBC starter libraries for your Spring Boot branch are included.

### 7.2. Configure DataSource and Schema

Example `application.yml` for a **PostgreSQL database with pre-created DB and account**:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/chat_memory
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`CHAT_DB_USER` and `CHAT_DB_PASSWORD` are loaded from environment variables; never commit real passwords to source control. `initialize-schema: never` is appropriate when Flyway/Liquibase or your application's SQL migration suite handles table creation.

When testing purely against an **embedded database** like H2, you can leave the default `initialize-schema: embedded` (depending on driver and configured `DataSource`). An **in-memory** H2 database still loses data when the app stops, even when using `JdbcChatMemoryRepository`. To verify **persistence across restarts**, use an out-of-process database or an appropriate disk-backed mode.

| Property | Meaning | Default |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | `embedded`, `always`, `never` controlling schema creation | `embedded` |
| `spring.ai.chat.memory.repository.jdbc.schema` | Path to platform-specific SQL script | Default script in the JDBC module |
| `spring.ai.chat.memory.repository.jdbc.platform` | Script platform if configured manually | Auto-detected when supported |

By default, Spring AI creates the `SPRING_AI_CHAT_MEMORY` table for eligible embedded databases; for out-of-process PostgreSQL/MySQL/Oracle, it **does not create the schema by default**. Teams should run controlled migrations. Especially when upgrading to Spring AI 2.0.x from an older schema, check the new `sequence_id` column and migration notes before touching existing data.

> **Do not mix schema initialization strategies.** Letting the framework run `initialize-schema: always` should only be a deliberate choice in controlled environments. For production, prefer versioned migrations with `never` to avoid unintended table modifications.

### 7.3. Using the Auto-Configured JDBC Bean

When dependencies, `DataSource`, and schema are valid, Spring AI can auto-create a `JdbcChatMemoryRepository` bean. Because `JdbcChatMemoryRepository` implements `ChatMemoryRepository`, the `ChatMemoryConfiguration` in Section 6 continues working when only that single candidate bean exists.

If you want to specify the repository type explicitly:

```java
@Bean
ChatMemory persistentChatMemory(JdbcChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
}
```

This is an **alternative variant** to the `chatMemory` bean in Section 6, not a second bean to create alongside it. If you keep both, `ChatClient` and services injecting by `ChatMemory` type will need explicit bean disambiguation.

In applications that need manual repository construction, Spring AI docs also provide a builder:

```java
ChatMemoryRepository repository = JdbcChatMemoryRepository.builder()
        .jdbcTemplate(jdbcTemplate)
        .dialect(new PostgresChatMemoryRepositoryDialect())
        .build();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

Here `jdbcTemplate` must wrap a `DataSource` connected to PostgreSQL, the schema must already exist, and the dialect must match the DBMS. This example mainly illustrates **the extension point**; there is no need to build the repository manually if auto-configuration suffices.

## 8. Reading, Writing, and Deleting Across the Lifecycle

Suppose a service needs to store messages **without** going through an advisor; it can use `ChatMemory` directly:

```java
String id = "tenant-7:user-42:thread-2";

chatMemory.add(id, List.of(
        new UserMessage("I am learning Java."),
        new AssistantMessage("Let's review Java together.")));

List<Message> context = chatMemory.get(id);

// When an authorized subject requests to delete the conversation:
chatMemory.clear(id);
```

`ChatMemory.clear(id)` deletes memory managed in the active `ChatMemory`'s repository. It does not necessarily delete history records in business systems, backup files, logs, caches, or vector stores. Those data sources need separate deletion mechanisms governed by retention policies.

### When to Use `ChatMemoryRepository` Directly?

- **Reading for inspection/migration:** `findByConversationId` supports verifying data once conversation access is authorized.
- **Administrative ID inventory:** `findConversationIds` is strictly for authorized admin code, as IDs can reveal activity details.
- **Importing a complete snapshot:** `saveAll` fits when intentionally replacing the whole window; you must preserve roles, order, and repository-supported fields.
- **Storage-layer deletion:** `deleteByConversationId` deletes a conversation's state in the specific backend.

Routine business commands (appending turns, retrieving context, clearing memory) should go through `ChatMemory`, since it enforces window-strategy consistency.

## 9. What Actually Persists When Using JDBC?

Suppose `maxMessages = 5`:

```text
Initial:     SYSTEM | U1 A1 | U2 A2          (5 messages)
Added:                      | U3 A3
After trim:  SYSTEM | U2 A2 | U3 A3          (5 messages)
```

If memory uses `JdbcChatMemoryRepository`, after updating, the JDBC store holds **the trimmed window**: `SYSTEM, U2, A2, U3, A3`. After a restart, the application reads back **only these five messages**, because U1/A1 were already evicted from memory state.

Persistence answers **"does the remaining data survive a restart?"**. It does not answer **"are all historical messages kept forever?"**. If you need full history for lookup/auditing, use a separate history store or an appropriate session mechanism.

### Ordering Consistency

`JdbcChatMemoryRepository` in Spring AI 2.0.x stores message order using the `sequence_id` column and reads **oldest → newest**. Timestamp columns can serve UI display, yet should not replace `sequence_id` as the authoritative ordering key. When upgrading from an older schema, migrate the new column and verify history restores in the right sequence.

### Tool Calls and Metadata

An important limitation: Spring AI docs note that `JdbcChatMemoryRepository` does not persist `AssistantMessage` instances containing tool calls or `ToolResponseMessage`, and these parts may be **silently filtered out on save**. Therefore, **do not use traditional JDBC chat memory as a full transcript for tool-using agents**. If you need to store/replay every tool event, consider Session Memory and its supported session repository in the newer branch; verify APIs and migrations before upgrading.

## 10. Verifying Repository Swapping with Tests and Expected Results

### 10.1. Unit Test Using InMemoryChatMemoryRepository

JUnit 5 example where two memory objects share one backend:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class RepositoryWiringTest {

    @Test
    void twoMemoriesShareTheExplicitRepository() {
        ChatMemoryRepository repository = new InMemoryChatMemoryRepository();
        ChatMemory writer = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository).maxMessages(4).build();
        ChatMemory reader = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository).maxMessages(4).build();

        String id = "unit:conversation-1";
        writer.add(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")));
        reader.add(id, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")));

        List<Message> actual = writer.get(id);
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                actual.stream().map(Message::getMessageType).toList());
        assertEquals(List.of("U1", "A1", "U2", "A2"),
                actual.stream().map(Message::getText).toList());

        writer.clear(id);
        assertEquals(List.of(), reader.get(id));
    }
}
```

This test verifies **wiring**, **ordering**, and **clear** without starting Spring, calling a model, or connecting to a database. Add another test with two separate in-memory repositories to verify data isolation.

### 10.2. Integration Test for JDBC

Unit tests do not prove data truly survives a restart. A proper integration test should:

1. Provision a test PostgreSQL instance via container/test service and create tables matching Spring AI 2.0.x migrations.
2. Instantiate a real JDBC repository, add `[U1,A1]` to `conversationId=A`, and read it back.
3. Destroy/close the repository instance or Spring context and spin up a new instance pointing to **the same database**; verify A still has `U1,A1`.
4. Add `[U2,A2]` via a `MessageWindowChatMemory` with a small limit; verify proper eviction after reload.
5. Verify conversation B cannot read A's history when the service enforces ownership checks.
6. Clean up test data by deleting the test conversation or resetting the test environment.

If using in-memory H2, the test only confirms storage while the database remains alive; **it does not prove persistence across a full DB restart**.

## 11. Common Pitfalls When Wiring a Repository

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| Next request "forgets" the conversation | Each request calls `builder().build()` and creates a new RAM repository | Use a Spring-managed singleton `ChatMemory`/repository and keep the same conversation ID |
| Data still vanishes after restart despite using JDBC | Using in-memory H2; database reset; schema recreated | Use a durable DB, verify JDBC URL and data before/after restart |
| `NoSuchBeanDefinitionException` for `ChatMemoryRepository` | Missing starter/auto-configuration; missing config | Check dependencies, auto-config conditions, or declare the bean explicitly |
| `NoUniqueBeanDefinitionException` | Multiple `ChatMemoryRepository` beans match injection | Select one bean via `@Qualifier` or `@Primary` intentionally |
| `relation SPRING_AI_CHAT_MEMORY does not exist` | JDBC schema not initialized on external DB | Create migrations or configure schema initialization appropriately |
| Old data out of order after upgrade | Schema lacks `sequence_id` or migration failed | Check Spring AI 2.0 Upgrade Notes, run migration, and verify |
| Old messages vanish right after calling `saveAll` | `saveAll` is **replace**, not append | Add via `ChatMemory.add`; for imports, pass the full snapshot |
| Context duplicated | Calling `chatMemory.add` manually while advisor also writes the same turn | Pick a single consistent write path |
| Different users' histories mixed | Reusing conversation ID or trusting client-supplied ID blindly | Bind ID to authenticated tenant/user and verify ownership |
| Tool calls disappear from JDBC chat memory | This backend filters out tool calls/responses | Assess full-persistence needs; consider Session Memory |
| Messages lost when two requests write concurrently | Both read one snapshot and overwrite via `saveAll` | Serialize per conversation ID or add concurrency control |

### Concurrent Writes and Atomicity

Because `MessageWindowChatMemory` executes **read → merge → trim → saveAll**, two requests sharing the same conversation ID can read the same stale state and overwrite each other's result:

```text
A reads [U1,A1]       B reads [U1,A1]
A adds [U2,A2]        B adds [U3,A3]
A saveAll(...)        B saveAll(...)
                      => U2/A2 can vanish
```

A `ConcurrentHashMap` in a RAM repository makes individual map calls thread-safe, yet **does not make the entire read–modify–write sequence atomic**. JDBC and transactional databases likewise require scoping transactions/locks appropriately for business semantics.

Solutions depend on environment: serialize requests per conversation ID, use optimistic locking/sequence versioning, transaction locks, or an event queue. Test retries and idempotency to avoid recording a turn twice.

## 12. Privacy, Cost, and Storage Scope

**A repository can be more durable, yet also holds sensitive data longer.** When moving from RAM to JDBC, engineering teams must address:

- **Authorization:** the backend must verify ownership of `conversationId` before every read/write/delete. Never let users read data by guessing an ID.
- **Retention and deletion:** establish retention periods, on-demand deletion flows, handling of logs/backups/replicas, and policy-compliant deletion audit records.
- **Security:** encrypt connections, manage secrets, apply least-privilege DB permissions, and avoid logging raw prompts or replies containing personal data.
- **Context bounds:** `maxMessages` only counts messages. One long message can consume many tokens; maintain model token budgets, embedding costs, and `VectorStore` retrieval limits.
- **Multi-instance systems:** a shared repository lets all instances see one data source, yet does not automatically resolve ordering and lost updates among concurrent requests.
- **Data layer separation:** the memory window holds short-term context; vector stores serve semantic retrieval; full history stores serve playback/auditing. Each layer needs its own access and deletion policies.

When combining `VectorStoreChatMemoryAdvisor`, data is retrieved by similarity rather than replacing the windowed `ChatMemoryRepository`. If evicted facts must be remembered long-term, design explicit storage/indexing, tenant controls, and avoid accidentally pushing private content into a vector index.

## 13. Practice Exercise

**Scenario:** A Spring AI study assistant runs on Spring Boot 4.1.x and Spring AI 2.0.x. Initially it uses an in-memory repository retaining at most 4 messages. Later it moves to PostgreSQL so memory survives service restarts.

1. Create `MessageWindowChatMemory` with a manually instantiated `InMemoryChatMemoryRepository`. Using ID `tenant1:userA:thread1`, add `[U1,A1]` then `[U2,A2]`. Verify both turns are retained.
2. Create a **second memory** sharing the same repo with `maxMessages(4)`, and read the ID above. Why does the second memory see the data despite receiving no `ChatClient` requests?
3. Add `[U3,A3]`. Predict the remaining list after eviction and compare `get` against `findByConversationId`.
4. Swap the second memory's repository to a `new InMemoryChatMemoryRepository()`. Do `get` results still match? Explain the data source of each memory.
5. Add the JDBC starter, PostgreSQL driver, `DataSource`, and migration for `SPRING_AI_CHAT_MEMORY`. Switch the repository bean from RAM to JDBC while keeping the window configuration intact. Verify memory after restarting the application.
6. Deliberately configure both repository beans and inspect the injection error. Resolve it by choosing a single bean or `@Qualifier`.
7. Explain why `saveAll(id, [U3,A3])` can lose U1/A1; why JDBC storage does not equal full transcript retention; and why two users must never share the same conversation ID.

**Pass criteria:** wire custom repositories into `MessageWindowChatMemory`, distinguish the default builder from Spring-managed beans, swap backends without changing the window strategy, verify durability properly, and explain `saveAll` limitations, concurrency cases, privacy, and cost.

## 14. Official Sources and Version Notes

Spring AI documentation spans multiple branches. Examples in this lesson primarily use **2.0.x** APIs. Spring AI **2.1.0** (GA released 2026-11-20) marked `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and traditional repositories/Advisors as **deprecated**, slated for removal in 3.0.0. New systems on Spring AI 2.1.x should evaluate **Session Memory** along with session repositories and full tool-event persistence before choosing an architecture.

- [Spring AI — Chat Memory 2.0, repositories and configuration examples](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — ChatMemoryRepository Javadoc 2.0.1 (4 methods and saveAll semantics)](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI — MessageWindowChatMemory Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI — Chat Memory (current documentation)](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — ChatClient API and MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Upgrade Notes 2.1: migrating from ChatMemory to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html)
- [Spring AI — Release Announcement 2.1.0/2.0.3 GA](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)

**Remember:** `MessageWindowChatMemory` decides **which messages to keep**; `ChatMemoryRepository` decides **where those messages are stored**. To change storage, pass the right repository into the builder and verify read/write/delete behavior, conversation boundaries, ordering, eviction, and survival across restarts.
