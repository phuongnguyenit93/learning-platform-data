# Testing add, get, and clear with an In-Memory Repository in Spring AI

## 1. Scenario: how do you know the chatbot actually remembers correctly?

You are building a Java learning assistant with `ChatClient` and `MessageChatMemoryAdvisor`. After two question–answer turns, you want to be sure that:

- New turns are **added to the right conversation**.
- `get` returns messages in the **right order and roles**.
- `clear` deletes only the selected conversation.
- Other conversations do not leak or mix data.
- The `MessageWindowChatMemory` window evicts old messages according to policy.
- Tests do not need to call an external ChatModel, do not need an API key, and do not need a database installed.

The right solution is to create a separate `InMemoryChatMemoryRepository` for each test, use `MessageWindowChatMemory` as the system under test, and call `add`, `get`, and `clear` directly.

This lesson is **“Testing add, get, and clear with an in-memory repository”** in the **Testing** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module scope covers managing conversational context in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; practicing storing/retrieving messages, bounding the context window, combining semantic memory from a Vector Store, and controlling privacy, cost, and consistency.

**Focus:** testing the **local memory contract** with an in-memory repository. This is the foundation before later testing Advisors or durable databases; you should not put a ChatModel into every `ChatMemory` test.

### Learning outcomes

After completing this lesson, you can:

1. Create `InMemoryChatMemoryRepository` and `MessageWindowChatMemory` using the correct Spring AI packages and APIs.
2. Write JUnit 5 tests for `add(String, Message)` and `add(String, List<Message>)`.
3. Verify `get` by **count, content, role, and order**.
4. Write tests for `clear`, including isolation between `conversationId` values.
5. Distinguish `ChatMemory.add(...)` (memory policy) from `ChatMemoryRepository.saveAll(...)` (state replacement write).
6. Test latest `SystemMessage` handling and turn-boundary eviction, according to the supported version.
7. Avoid tests that depend on stale data, non-deterministic results, model APIs, and non-existent durability of an in-memory store.
8. Know when to add integration tests with `ChatClient`, a real database repository, and vector memory.

## 2. Distinguishing the three things being tested

```mermaid
flowchart TD
    T[JUnit 5 test] --> M[ChatMemory: MessageWindowChatMemory]
    M --> P[Window limit policy]
    P --> R[ChatMemoryRepository: InMemoryChatMemoryRepository]
    R --> H[(ConcurrentHashMap in JVM)]
    A[MessageChatMemoryAdvisor] -. "Only used in integration tests" .-> M
    C[ChatClient] -. "Test separately when needed" .-> A
    L[ChatModel] -. "Not needed for add/get/clear unit tests" .-> C
```

| Component | Role | What do we verify? |
| --- | --- | --- |
| `ChatMemory` | History management contract by conversation ID | `add`, `get`, `clear`, and memory rules |
| `MessageWindowChatMemory` | Message window-limiting implementation | When many messages are added, which ones remain |
| `ChatMemoryRepository` | Memory state persistence/retrieval interface | `findByConversationId`, `saveAll`, `deleteByConversationId` |
| `InMemoryChatMemoryRepository` | RAM-backed repository implementation | Fast tests, independent of JDBC/Mongo/Redis |
| `MessageChatMemoryAdvisor` | Automatically loads/saves history when `ChatClient` runs | Advisor integration tests, not repository unit tests |
| `ChatClient`/`ChatModel` | Prepares prompts/calls the model | Separate tests for passing `conversationId` and what the model actually receives |

**Do not lump everything together as “memory testing” and use the same assertion.** Testing the repository directly mainly verifies the *storage contract*; testing via `MessageWindowChatMemory` verifies the *policy*; testing via `ChatClient` verifies the *Advisor chain behavior*.

## 3. Spring AI APIs you need to know

According to the legacy `ChatMemory` Javadoc, the main methods are:

```java
public interface ChatMemory {
    void add(String conversationId, List<Message> messages);
    default void add(String conversationId, Message message) { /* ... */ }
    List<Message> get(String conversationId);
    void clear(String conversationId);
}
```

This is an **abbreviated signature** for explanation, not replacement code for the library interface file. `add(id, Message)` is a default overload for adding a single message; the main implementation handles `List<Message>`.

At the repository layer:

```java
public interface ChatMemoryRepository {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

Key distinction:

- `ChatMemory.add` means **add messages according to the memory policy**.
- `ChatMemoryRepository.saveAll` means **replace the entire stored list for the conversation with the provided list**, not append.
- `ChatMemory.get` returns **what the policy currently retains**, not necessarily the full transcript.
- `ChatMemory.clear` deletes memory for that exact ID in the corresponding backend.

### Importing the right packages

In the Spring AI 2.1 API line currently described in the docs/Javadoc:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
```

**Important:** `InMemoryChatMemoryRepository` and `ChatMemoryRepository` live in the `org.springframework.ai.chat.memory` package, **not** `org.springframework.ai.chat.memory.repository`. JDBC/Mongo/Redis backends have their own packages under `...memory.repository...`, so it is easy to mix them up.

Common message imports:

```java
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
```

## 4. Why choose an in-memory repository for unit tests?

`InMemoryChatMemoryRepository` stores data using a `ConcurrentHashMap` inside the JVM, without needing a separate database.

**Advantages:**

- Fast, instantiated directly with `new`.
- Requires no Docker, Flyway, JDBC URL, or API key.
- Each test can create a fresh repository to keep data isolated.
- You can inspect repository state immediately after `ChatMemory.add/get/clear`.
- Well suited for deterministic functional test cases.

**Limitations:**

- Data is **lost when the JVM/process exits**.
- Does not test SQL transactions, persistence across restarts, Redis TTL, Mongo schemas, or replication mechanisms.
- `ConcurrentHashMap` does not automatically turn an entire read–modify–write sequence into an atomic transaction.
- Does not prove the serializer/tool-message behavior of another repository.
- Does not test security authorization if the application has not built an access-control layer.
- Must not be used to claim production performance or backup durability.

Therefore, in-memory tests are the **first layer**, not a verification method that replaces all backends.

## 5. Preparing dependencies and the test environment

You need a Java project compatible with the Spring AI version you are using, JUnit Jupiter, and the memory classes from the Spring AI dependency already on the classpath.

Example Maven test dependency snippet:

```xml
<dependencies>
    <!-- The application already declares the Spring AI dependency containing ChatMemory,
         MessageWindowChatMemory, and InMemoryChatMemoryRepository,
         using the version managed by the Spring AI BOM. -->

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

With Spring Boot you can usually use `spring-boot-starter-test` to get JUnit 5 and the required testing libraries. The project must keep Java/Spring Boot/Spring AI BOM versions aligned; do not mix JARs from different API lines.

**You do not need `@SpringBootTest` just to test `add/get/clear`**. The tests in this lesson instantiate Java objects directly and do not call a model or Spring container. That keeps tests fast and avoids unnecessary application context startup.

If the IDE does not recognize the classes, first check:

1. The Spring AI version and dependencies in the project.
2. Package imports as shown in section 3.
3. The test source set and Maven Surefire/JUnit Platform.
4. Whether you are upgrading to the Session Memory API branch instead of legacy.

Do not change code based on guessed class names when the IDE reports missing symbols; read the Javadoc for your actual BOM.

## 6. Standard fixture: create a fresh repository per test

Use JUnit 5 `@BeforeEach`:

```java
import org.junit.jupiter.api.BeforeEach;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

class ChatMemoryBasicsTest {

    private ChatMemoryRepository repository;
    private ChatMemory memory;

    @BeforeEach
    void setUp() {
        repository = new InMemoryChatMemoryRepository();

        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    // @Test methods go below.
}
```

### Why not use a single static repository for the whole test suite?

```java
// NOT RECOMMENDED in a test suite that needs data isolation.
static final ChatMemoryRepository SHARED =
        new InMemoryChatMemoryRepository();
```

Tests running sequentially or in parallel may reuse the same conversation ID and interfere with one another. One test calling `clear` can wipe another test's data; a test verifying eviction might accidentally rely on history added by a previous test.

**Rule:** create a new repository in `@BeforeEach` or directly inside each test. Do not rely on test execution order, do not use real user data, and do not rely on Spring context caching assuming RAM resets on its own.

## 7. First test: add a UserMessage, then get

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import java.util.List;

class AddAndGetTest {

    private final ChatMemory memory =
            MessageWindowChatMemory.builder()
                    .chatMemoryRepository(
                            new InMemoryChatMemoryRepository())
                    .maxMessages(10)
                    .build();

    @Test
    void addSingleUserMessageThenGet() {
        String id = "test-add-one";

        memory.add(id, new UserMessage("Hello Spring AI"));

        List<Message> actual = memory.get(id);

        assertEquals(1, actual.size());
        assertInstanceOf(UserMessage.class, actual.get(0));
        assertEquals("Hello Spring AI", actual.get(0).getText());
    }
}
```

**Three assertions have three distinct responsibilities:**

- `assertEquals(1, actual.size())` checks the message count.
- `assertInstanceOf(UserMessage.class, ...)` checks the **role**.
- `assertEquals(..., getText())` checks the **content**.

Checking only `getText()` without checking the message type could miss a bug where an assistant message is mistakenly saved as a user message.

### Does the test need ChatClient?

**No.** This tests `ChatMemory` directly. If you add `ChatClient`, a stub model, or an Advisor here, the test becomes complex without clarifying the `add/get` contract.

## 8. Testing list addition and preserving exact order

`ChatMemory.add(id, List<Message>)` adds a group of messages in the provided order.

```java
@Test
void addListPreservesUserAssistantOrder() {
    String id = "test-pair-order";

    memory.add(id, List.of(
            new UserMessage("U1: What is Java?"),
            new AssistantMessage("A1: Java is a programming language."),
            new UserMessage("U2: What is Spring AI used for?"),
            new AssistantMessage("A2: Integrating AI into Spring applications.")
    ));

    List<Message> history = memory.get(id);

    assertEquals(4, history.size());

    assertInstanceOf(UserMessage.class, history.get(0));
    assertEquals("U1: What is Java?", history.get(0).getText());

    assertInstanceOf(AssistantMessage.class, history.get(1));
    assertEquals(
            "A1: Java is a programming language.",
            history.get(1).getText()
    );

    assertInstanceOf(UserMessage.class, history.get(2));
    assertEquals("U2: What is Spring AI used for?",
            history.get(2).getText());

    assertInstanceOf(AssistantMessage.class, history.get(3));
    assertEquals(
            "A2: Integrating AI into Spring applications.",
            history.get(3).getText()
    );
}
```

This snippet assumes `memory` is the fixture from section 6 (or an equivalent field in the current test class).

**Key point:** the repository returns the list in conversational order, not by semantic relevance like a Vector Store. Swapping U2/A2 is a context bug even when all text is still present.

## 9. Adding messages across multiple calls must not overwrite history

With `ChatMemory.add`, subsequent additions must append messages to the currently stored state (within policy limits).

```java
@Test
void twoAddCallsAppendWithinWindow() {
    String id = "test-two-adds";

    memory.add(id, List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1")
    ));

    memory.add(id, List.of(
            new UserMessage("U2"),
            new AssistantMessage("A2")
    ));

    List<Message> actual = memory.get(id);

    assertEquals(4, actual.size());
    assertEquals("U1", actual.get(0).getText());
    assertEquals("A1", actual.get(1).getText());
    assertEquals("U2", actual.get(2).getText());
    assertEquals("A2", actual.get(3).getText());
}
```

If the test yields only the two messages U2/A2, you may be **calling `repository.saveAll(...)` directly** instead of going through `ChatMemory.add(...)`, or a custom memory implementation is faulty.

### Two layers have different semantics

```text
ChatMemory.add("A", [U1,A1])
  -> Repo state: [U1,A1]

ChatMemory.add("A", [U2,A2])
  -> Repo state: [U1,A1,U2,A2] (if window not exceeded)

Repository.saveAll("A", [U3,A3])
  -> Repo state: [U3,A3] (replaces the list)
```

Do not use `saveAll` as if it were an event-log `append`.

## 10. Testing clear: deleting a conversation and reading it back

```java
@Test
void clearRemovesConversationHistory() {
    String id = "test-clear";

    memory.add(id, List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1")
    ));

    assertEquals(2, memory.get(id).size());

    memory.clear(id);

    assertEquals(0, memory.get(id).size());
    assertEquals(0, repository.findByConversationId(id).size());
}
```

Expected result: `get(id)` returns an empty list; the repository state for that ID is also empty.

**Scope of the assertion:** we are only verifying the state of the **in-memory repository**. The test does not prove that data was deleted from snapshots, external caches, a Vector Store, logs, or providers.

### Clear vs. eviction

- `clear(id)` is an **explicit deletion** of the memory for that ID.
- Eviction caused by `maxMessages` is an **automatic size-bounding operation** when messages are added.
- Both affect only the memory data in that specific backend; they are not equivalent to a “delete all personal data” request.

## 11. Clearing twice: verify final state, do not assume every backend

```java
@Test
void clearingAlreadyEmptyMemoryStaysEmpty() {
    String id = "test-clear-again";

    memory.clear(id);
    assertEquals(0, memory.get(id).size());

    memory.add(id, new UserMessage("U1"));
    memory.clear(id);
    memory.clear(id);

    assertEquals(0, memory.get(id).size());
}
```

With `InMemoryChatMemoryRepository`, clearing an ID with no data and clearing repeatedly are straightforward operations. This test is useful for verifying the final state.

However, **do not extrapolate that every external repository has identical error/timeout/idempotency behavior**. A networked backend might fail after succeeding on the server before sending an ACK. Backend-specific integration tests are the next step if strict deletion guarantees are needed.

## 12. Data isolation between two conversation IDs

The most common bug in multi-user applications is sharing one conversation ID across multiple conversations.

```java
@Test
void differentConversationIdsAreIsolated() {
    String alpha = "test-alpha";
    String beta = "test-beta";

    memory.add(alpha, List.of(
            new UserMessage("Alpha asks about JDBC"),
            new AssistantMessage("Alpha chooses PostgreSQL")
    ));

    memory.add(beta, List.of(
            new UserMessage("Beta asks about Redis"),
            new AssistantMessage("Beta chooses Redis")
    ));

    List<Message> a = memory.get(alpha);
    List<Message> b = memory.get(beta);

    assertEquals(2, a.size());
    assertEquals(2, b.size());

    assertEquals("Alpha asks about JDBC", a.get(0).getText());
    assertEquals("Beta asks about Redis", b.get(0).getText());

    memory.clear(alpha);

    assertEquals(0, memory.get(alpha).size());
    assertEquals(2, memory.get(beta).size());
    assertEquals("Beta chooses Redis",
            memory.get(beta).get(1).getText());
}
```

**This test verifies scoping by string key**, not access control. If user Alpha knows Beta's ID and the backend lacks authorization, Alpha can still request to read/delete Beta's memory. When testing real endpoints, authorization tests must run **before** the Memory Advisor or repository.

## 13. An in-memory repository stores state per instance

Create two different repositories:

```java
ChatMemoryRepository first = new InMemoryChatMemoryRepository();
ChatMemoryRepository second = new InMemoryChatMemoryRepository();

ChatMemory memoryA = MessageWindowChatMemory.builder()
        .chatMemoryRepository(first)
        .maxMessages(10)
        .build();

ChatMemory memoryB = MessageWindowChatMemory.builder()
        .chatMemoryRepository(second)
        .maxMessages(10)
        .build();

memoryA.add("same-id", new UserMessage("Only A has this"));
```

Expected:

```java
assertEquals(1, memoryA.get("same-id").size());
assertEquals(0, memoryB.get("same-id").size());
```

Key point: `"same-id"` is a key in **two independent in-memory stores**. A test that creates a new repository will not see another repository's data, even with the same conversation ID.

### When two ChatMemory instances share a repository

If you create **two different `MessageWindowChatMemory` instances backed by the same repository instance**, they will see the same state per ID, provided there is no private caching layer and synchronous writes have completed. This is useful for verifying that replacing a `ChatMemory` instance does not lose data already held in the repository.

It does **not** prove data will survive a JVM process restart.

## 14. Testing ChatMemoryRepository directly

To separate the repository contract, create an independent test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

class InMemoryRepositoryContractTest {

    @Test
    void saveAllReplacesRatherThanAppends() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        String id = "repo-replace-test";

        repository.saveAll(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));

        repository.saveAll(id, List.of(
                new UserMessage("U2")
        ));

        var actual = repository.findByConversationId(id);

        assertEquals(1, actual.size());
        assertEquals("U2", actual.get(0).getText());
    }

    @Test
    void deleteByConversationIdRemovesOnlyTarget() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        repository.saveAll("A", List.of(new UserMessage("A")));
        repository.saveAll("B", List.of(new UserMessage("B")));

        repository.deleteByConversationId("A");

        assertTrue(repository.findByConversationId("A").isEmpty());
        assertEquals("B", repository.findByConversationId("B")
                .get(0).getText());
    }
}
```

These tests **do not test eviction** because `MessageWindowChatMemory` is not involved. Instead, they let you verify that the repo overwrites, reads, and deletes by ID according to the `ChatMemoryRepository` interface.

## 15. Testing findConversationIds with a clear scope

`ChatMemoryRepository.findConversationIds()` returns the list of existing conversation IDs according to the implementation:

```java
@Test
void repositoryListsStoredConversationIds() {
    ChatMemoryRepository repository =
            new InMemoryChatMemoryRepository();

    repository.saveAll("test-B", List.of(new UserMessage("B")));
    repository.saveAll("test-A", List.of(new UserMessage("A")));

    List<String> ids = repository.findConversationIds();

    assertTrue(ids.contains("test-A"));
    assertTrue(ids.contains("test-B"));
}
```

**Do not assert** `ids.equals(List.of("test-A", "test-B"))` unless the contract guarantees ordering. `ConcurrentHashMap` does not provide a deterministic iteration order suitable for testing chronology across **conversation IDs**.

The order of **messages within a conversation** is a different matter: it must be tested because the model depends on roles and chronology.

## 16. Testing SystemMessage: replacing the old policy with the new one

The `MessageWindowChatMemory` documentation describes special `SystemMessage` handling: when a new system message is added, previous system messages are replaced; when eviction must drop other messages, the system message is prioritized for retention.

```java
@Test
void mostRecentSystemMessageReplacesPreviousSystem() {
    String id = "test-system-replacement";

    memory.add(id, List.of(
            new SystemMessage("Policy V1"),
            new UserMessage("U1"),
            new AssistantMessage("A1")
    ));

    memory.add(id, new SystemMessage("Policy V2"));

    List<Message> result = memory.get(id);

    long systemCount = result.stream()
            .filter(SystemMessage.class::isInstance)
            .count();

    assertEquals(1, systemCount);
    assertTrue(result.stream()
            .anyMatch(m -> m instanceof SystemMessage
                    && "Policy V2".equals(m.getText())));
    assertFalse(result.stream()
            .anyMatch(m -> m instanceof SystemMessage
                    && "Policy V1".equals(m.getText())));
}
```

You should not merely check that the list contains the string `"Policy V2"`. You also need to verify the **SystemMessage role**, because user text content must never be treated as a high-priority instruction.

### Security boundary

A test at the memory layer only checks **how the role is stored**. It does not prove a user cannot inject a `SystemMessage` through an application endpoint. The input layer must allow only the trusted application to create system instructions; user-supplied messages must retain the user role.

## 17. Testing turn-boundary eviction without splitting a Q&A turn

In Spring AI lines with **turn-boundary eviction**, a turn starts at a `UserMessage` and includes all subsequent messages up to the next `UserMessage`. When the window is too small, `MessageWindowChatMemory` evicts **entire older turns**, avoiding keeping a partial orphan turn.

### Example: six messages with a window of five

```text
Before eviction:
  U1, A1, U2, A2, U3, A3
maxMessages = 5

Slicing strictly by message count would give:
  A1, U2, A2, U3, A3    <-- starts with an orphaned assistant message

Turn-boundary eviction:
  U2, A2, U3, A3        <-- four messages, two complete turns
```

A test per the supported version's documentation:

```java
@Test
void evictionKeepsWholeTurns() {
    ChatMemory tiny = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

    String id = "test-turn-eviction";

    tiny.add(id, List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1"),
            new UserMessage("U2"),
            new AssistantMessage("A2"),
            new UserMessage("U3"),
            new AssistantMessage("A3")
    ));

    List<Message> actual = tiny.get(id);

    assertEquals(4, actual.size());
    assertEquals("U2", actual.get(0).getText());
    assertEquals("A2", actual.get(1).getText());
    assertEquals("U3", actual.get(2).getText());
    assertEquals("A3", actual.get(3).getText());
}
```

**Version-dependent note:** current release docs describe turn-boundary eviction. If you are on an older version that does not apply it or use a custom implementation, adjust expectations to match the actual version's contract/Javadoc rather than rewriting the test to “force” unsupported behavior.

## 18. SystemMessage and bounded windows: independent test

Another test should ensure the system instruction does not disappear simply because older conversation turns are evicted:

```java
@Test
void systemMessageSurvivesWindowEviction() {
    ChatMemory tiny = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

    String id = "test-system-eviction";

    tiny.add(id, new SystemMessage("System instructions managed by the app."));
    tiny.add(id, List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1"),
            new UserMessage("U2"),
            new AssistantMessage("A2"),
            new UserMessage("U3"),
            new AssistantMessage("A3")
    ));

    List<Message> result = tiny.get(id);

    assertTrue(result.stream()
            .anyMatch(m -> m instanceof SystemMessage
                    && m.getText().contains("managed by the app")));

    assertTrue(result.size() <= 5);
}
```

**Do not assert** `result.size()==5` because the message count after eviction may be less than `maxMessages` in order to preserve turn boundaries. With tool calls, a turn larger than the limit might even be dropped completely depending on version policy.

## 19. Testing a new conversation with no history yet

```java
@Test
void unknownConversationReturnsEmptyHistory() {
    String notCreated = "test-new-conversation";

    assertTrue(memory.get(notCreated).isEmpty());
}
```

This is a simple but important test: callers of `get` should never assume at least one message is always present.

### Avoid confusing empty with access denied

In direct `ChatMemory` tests, an ID with no data returns empty. In a production API, **another user's ID must never turn into an “empty conversation” just because authorization is missing**. You must verify ownership before calling `get`; do not treat an empty result as proof that the user has permission.

## 20. Testing empty lists, null data, and invalid conversation IDs

You should distinguish these input cases:

| Input | What to verify | Should you hardcode a single exception? |
| --- | --- | --- |
| `memory.add(id, List.of())` | Does not create unnecessary messages | Exact behavior depends on implementation/version |
| `memory.get(id)` with a new ID | Empty list | Can be asserted directly |
| `memory.clear(id)` with a new ID | Final state is empty | Can be asserted with in-memory |
| `id=null` or `id=""` | Application must reject before reaching memory | Do not treat the repository as the sole authorization/validation layer |
| List containing `null` | Explicit validation in the service layer | `List.of` rejects nulls anyway; do not infer repository behavior from that |
| Message with empty text | Check application content policy | May still be a valid Message depending on use case |
| Oversized message | Evaluate memory window and token budget | `maxMessages` does not measure tokens |

If you are writing a **custom ChatMemory**, you can explicitly define `IllegalArgumentException` for blank IDs and write tests for that contract. With framework implementations, do not assume a specific exception before checking the Javadoc/source of the version you use.

## 21. Designing a test so learners see state after each step

An Arrange → Act → Assert style test can use a sequence of steps:

```text
Arrange:
  repository = new InMemoryChatMemoryRepository()
  memory = MessageWindowChatMemory(maxMessages=10)
  id = "demo-A"

Act 1:
  add(id, User("U1"))
Assert 1:
  get(id) == [User("U1")]

Act 2:
  add(id, Assistant("A1"))
Assert 2:
  get(id) == [User("U1"), Assistant("A1")]

Act 3:
  clear(id)
Assert 3:
  get(id).isEmpty()
```

### Each assertion has a purpose

- After `Act 1`, verify the minimal state was added.
- After `Act 2`, verify **append** and chronology.
- After `Act 3`, verify deletion by ID.
- Throughout the test, no ChatModel is called, because creating response A1 here is a **fixture**, not a model prediction.

If a lesson only needs to demonstrate add/get/clear, this sequence is already a solid smoke test; the following sections improve regression coverage.

## 22. Repository tests can be independent of memory policy

Consider two tests:

```java
// Test A: repository direct
repository.saveAll(id, List.of(new UserMessage("U1")));
repository.saveAll(id, List.of(new UserMessage("U2")));
assertEquals(1, repository.findByConversationId(id).size());
```

```java
// Test B: ChatMemory
memory.add(id, new UserMessage("U1"));
memory.add(id, new UserMessage("U2"));
assertEquals(2, memory.get(id).size());
```

If you reuse the same fixture/ID within one test, initial state might already contain U2; so when comparing A/B, use **two fresh repositories** or two isolated IDs.

The takeaway is not that the two methods contradict each other, but that they operate at **different abstraction levels**:

- `saveAll`: an operation that rewrites the entire list.
- `add`: adds messages and then applies policy.
- `get`: reads the state retained by the policy.

## 23. When should you assert both repository and memory?

In basic tests:

```java
memory.add(id, new UserMessage("U1"));

assertEquals(1, memory.get(id).size());
assertEquals(1, repository.findByConversationId(id).size());
```

This proves the `ChatMemory` implementation is actually using the **repository passed into it**.

However, do not repeat direct repository assertions in every test: if tests couple too tightly to storage details, changing the `ChatMemory` implementation or adding a caching layer can make tests brittle even when the `get` contract remains valid.

**Test layering:**

- Policy tests assert via `ChatMemory.get`.
- Adapter/repository tests assert `findByConversationId`.
- A few integration tests assert both sides and the actual data the model receives.

## 24. If you want to test ChatClient, put it in a separate test class

This lesson focuses on the memory API. In a real application, however, `MessageChatMemoryAdvisor` automatically calls `ChatMemory.get`/`add` when `ChatClient` runs.

Call path:

```java
String answer = chatClient.prompt()
        .user("Remind me of our earlier database choice.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
```

In modern Spring AI versions, the Advisor key name may be `MemoryAdvisor.CONVERSATION_ID`; check the API for your actual BOM.

**Do not use the snippet above as a replacement for add/get/clear tests:** it requires a model or stub model, may trigger multiple Advisors, and depends on lifecycle behavior. If your goal is to verify the actual history sent to the model, write a **separate integration test** with a fake/stub ChatModel to inspect the `Prompt`, and then verify repository contents after the call.

### Three kinds of Advisor-layer bugs not caught by direct memory tests

1. Forgetting to pass `conversationId` in the request.
2. Attaching the Advisor twice, causing duplicate history and duplicate message writes.
3. Another Advisor short-circuiting or altering the prompt, affecting how memory is read/written.

Therefore, passing memory unit tests do not automatically mean the production ChatClient pipeline is correct.

## 25. Do not try to use an LLM to “prove” add/get/clear

A testing anti-pattern:

```text
Given:
  User: "I choose PostgreSQL."

When:
  Ask model "What did I choose?"

Then:
  Model answers "PostgreSQL" -> conclude memory works.
```

The model might infer from the current prompt, a cached response, or external knowledge. Conversely, the model might answer incorrectly even when memory saved everything properly. A single model call is **not deterministic enough** to verify a repository.

To test memory, assert directly:

```java
List<Message> messages = memory.get(conversationId);

assertEquals(1, messages.size());
assertInstanceOf(UserMessage.class, messages.get(0));
assertEquals("I choose PostgreSQL.", messages.get(0).getText());
```

After that, when needed, test model integration separately with stubs/tracing.

## 26. Testing that data is not lost when swapping ChatMemory instances with the same repository

A useful test:

```java
@Test
void twoMemoryInstancesShareOneRepositoryState() {
    ChatMemoryRepository shared =
            new InMemoryChatMemoryRepository();

    ChatMemory first = MessageWindowChatMemory.builder()
            .chatMemoryRepository(shared)
            .maxMessages(10)
            .build();

    first.add("test-same-repository", new UserMessage("U1"));

    ChatMemory second = MessageWindowChatMemory.builder()
            .chatMemoryRepository(shared)
            .maxMessages(10)
            .build();

    assertEquals(1, second.get("test-same-repository").size());
    assertEquals("U1", second.get("test-same-repository")
            .get(0).getText());
}
```

What this proves: state lives in the **shared repository instance** rather than inside the `MessageWindowChatMemory` object itself.

What it does **not** prove: that data will survive a restart, because the repository is only an object in JVM RAM.

## 27. Concurrency warning: ConcurrentHashMap does not mean an atomic turn

`InMemoryChatMemoryRepository` uses `ConcurrentHashMap` for its storage map, yet a single `ChatMemory.add` call may involve:

```text
Thread A: findByConversationId(C) -> H
Thread B: findByConversationId(C) -> H

Thread A: merge(H, U_A) -> HA
Thread B: merge(H, U_B) -> HB

Thread A: saveAll(C, HA)
Thread B: saveAll(C, HB)

Final state = HB   -> A may be lost
```

Basic sequential tests will not uncover this issue.

### When should you add concurrency tests?

If your application allows two requests for the same conversation ID to run concurrently, write a separate integration test:

- Use `CountDownLatch`/`CyclicBarrier` or a test repository with hooks to coordinate interleaving.
- Trigger the situation where A and B both read before either writes.
- Check for lost turns, ordering, optimistic concurrency, or per-conversation queuing.
- Do not rely on `Thread.sleep(...)` hoping a race condition happens naturally.
- If running multiple replicas, test beyond the scope of a single JVM.

**Do not turn concurrency unit tests into flaky tests.** Design a deterministic coordination harness or test a repository with real transactions/versioning.

## 28. Multi-tenant data testing: a string key is not authorization

`ChatMemory` accepts a `conversationId`, not a principal or tenant object in the basic API. Thus `memory.get("thread-B")` in a direct unit test **does not mean the caller is allowed to read conversation B**.

A production service needs:

```text
Authenticated principal
  -> Resolve tenant
  -> Validate ownership(conversationId)
  -> Call ChatMemory.get/add/clear
```

Service-layer tests should include:

| Scenario | Expected |
| --- | --- |
| User A reads A's thread | Allowed |
| User A reads B's thread | Denied **before calling repository** |
| User A deletes B's thread | Denied; B's data remains intact |
| Two tenants supply the same client-side ID | Mapped to non-overlapping internal keys |
| Missing principal/ownership metadata | Fail closed |
| User changes conversation ID between requests | Re-validate on every call |

Never use a fixed ID `"default"` for all users in production. In-memory repository tests do not replace authorization tests.

## 29. In-memory is not a retention or system-wide deletion solution

An application may simultaneously store:

```text
ChatMemoryRepository (in-memory)
  -> message window

Transcript database
  -> full conversation

Vector Store
  -> semantic memory chunks

Cache / logs / backups
  -> copies or derived data
```

When a `memory.clear(id)` test passes, it **only proves deletion of memory in the repository under test**.

If you want to test genuine “user data deletion,” you need a separate workflow test covering transcripts, the Vector Store, summaries, caches, retention, and managed replicas. Do not use a `clear` unit test as proof of comprehensive deletion compliance.

## 30. Testing with large lists and window bounds

Try sending many turns:

```java
@Test
void windowDoesNotGrowWithoutBound() {
    ChatMemory shortWindow = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(10)
            .build();

    String id = "test-many-turns";

    for (int turn = 1; turn <= 100; turn++) {
        shortWindow.add(id, List.of(
                new UserMessage("U" + turn),
                new AssistantMessage("A" + turn)
        ));
    }

    List<Message> actual = shortWindow.get(id);

    assertTrue(actual.size() <= 10);
    assertFalse(actual.isEmpty());

    assertEquals("U100", actual.get(actual.size() - 2).getText());
    assertEquals("A100", actual.get(actual.size() - 1).getText());
}
```

The test proves the window does not grow unbounded across many **short** turns, and the newest turns remain present.

**Do not claim `maxMessages(10)` = 10 tokens or ten turns.** A single message can be very long; token budgets still must be calculated during prompt construction for the specific model.

## 31. Choosing roles and assertions suited to each message type

`Message` is an interface with several implementations such as:

- `SystemMessage`: system instructions.
- `UserMessage`: user requests.
- `AssistantMessage`: assistant responses, sometimes with tool calls.
- `ToolResponseMessage`: tool results.

In basic text-only tests, use:

```java
assertInstanceOf(UserMessage.class, history.get(0));
assertInstanceOf(AssistantMessage.class, history.get(1));
assertEquals("U1", history.get(0).getText());
assertEquals("A1", history.get(1).getText());
```

If using tool calling, asserting text is **not enough**. You also need to verify:

- Tool call IDs.
- Presence of tool results and their correlation to calls.
- Message ordering within a turn.
- Whether the repository backend round-trips tool messages cleanly.
- Whether `MessageChatMemoryAdvisor` is placed inside or outside the tool loop.

Some legacy backends do not fully persist tool calls/results; therefore do not use an `InMemoryChatMemoryRepository` test to assume Mongo or Cassandra offers the same support.

## 32. Do not use @DirtiesContext to fix broken test fixtures

If you only need to test the memory API:

```text
JUnit @BeforeEach:
    new InMemoryChatMemoryRepository()
    new MessageWindowChatMemory(...)
```

is already enough to isolate data.

Using `@SpringBootTest` and `@DirtiesContext` for every test slows down the suite, increases dependency startup cost, and does not reliably address the root cause. When you need to integration-test auto-configured beans, you can use a Spring Test context; unit tests, however, should **minimize the environment** and not boot the full application.

In a multithreaded test suite, avoid hidden static holders or test-runner-wide singleton repositories unless you intentionally intend to test shared state.

## 33. Diagnostic table when tests fail

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Import `InMemoryChatMemoryRepository` not found | Wrong package `...memory.repository` | Use `org.springframework.ai.chat.memory` |
| `ChatMemory` class does not exist | Incompatible BOM/module, API moved | Check the Javadoc for your version |
| `get` returns empty after add | Different repository instance, different ID, or eviction | Print id, inspect fixture/builder |
| Got 2 messages when expecting 4 | Called `saveAll` directly or window too small | Distinguish repo vs. memory |
| Turn order is wrong | Bug in adding code, different backend serializer | Assert role + content by index |
| Tests depend on execution order | Shared static repository/ID | Create a fresh repo per test |
| System message test has both V1/V2 | Different implementation/version or custom policy | Check Javadoc, select the right memory |
| Eviction test expects N messages but fewer remain | Turn-boundary eviction | Assert ≤ N, check whole turns |
| Clear test also wipes ID B | Shared key or wrong scope | Separate conversation IDs, test isolation |
| Clear test passes but vectors remain | Two different backends | Test Vector Store deletion separately |
| In-memory test passes, JDBC fails | Schema, serialization, transaction, driver | Integration test real backend |
| Flaky pass/fail test | Thread race/shared state | Independent fixtures, deterministic concurrency |
| Chatbot forgets in integration | Forgot ID, Advisor not attached, or cache | Inspect ChatClient request/Advisor chain |
| Model is called when only testing memory | Unnecessarily wrapping test in ChatClient | Test add/get/clear directly |
| Upgrading Spring AI breaks test API | Legacy memory deprecated/moving to Session | Migration and regression tests |

## 34. Organizing the test suite with a multi-layered strategy

A sensible layout:

```text
src/test/java/
  ChatMemoryBasicsTest.java
    - addSingleMessage
    - addList
    - appendAcrossCalls
    - clear
    - isolation

  InMemoryRepositoryContractTest.java
    - saveAllReplaces
    - findConversationIds
    - deleteByConversationId

  MessageWindowPolicyTest.java
    - systemReplaced
    - turnBoundaryEviction
    - windowLimit

  ChatMemoryAdvisorIntegrationTest.java
    - userAndAssistantPersistedWhenModelSucceeds
    - conversationIdPassedCorrectly
    - promptContainsExpectedHistory

  RepositoryBackendIntegrationTest.java
    - reloadFromDatabase
    - transactionAndOrdering
    - messageSerialization
```

The class/test names above are **suggested organization**, not files required to be created in this lesson. At this stage, only knowledge documentation and direct examples are needed.

### When to use @Nested?

JUnit 5 `@Nested` helps group tests by behavior, but do not nest classes just for decoration. If you split into nested classes, ensure `@BeforeEach` fixture creation matches the test lifecycle and does not accidentally share state.

## 35. Hands-on exercise: write add, get, and clear tests step by step

### Step 1 — initialize the environment

Create a JUnit 5 test class. In `@BeforeEach`, build an `InMemoryChatMemoryRepository` and a `MessageWindowChatMemory(maxMessages=12)`. Confirm every test starts with empty state.

### Step 2 — test adding one message

Call:

```java
memory.add("exercise-A", new UserMessage("I choose PostgreSQL."));
```

Assert that `get` has exactly one `UserMessage` and that its content matches.

### Step 3 — test adding two turns

Add `U1,A1` and then `U2,A2` using two `add` calls. Assert four messages with the right chronology and roles.

### Step 4 — test clear

Call `memory.clear("exercise-A")`. Assert `get("exercise-A").isEmpty()` and that reading that ID from the repository is empty.

### Step 5 — test conversation isolation

At the same time add data to `exercise-B`. Clear A and verify B remains intact. Do not use the same conversation ID for both.

### Step 6 — test repository.replace

Call `repository.saveAll("repo-A", [...])` twice with different lists. Assert that the second call **replaces** the first call's data. Compare with `ChatMemory.add`.

### Step 7 — test SystemMessage

Add system V1 and V2, and assert only V2 remains according to the matching implementation.

### Step 8 — test turn-based eviction

Using a window of five, add U1/A1, U2/A2, U3/A3. Assert that history keeps U2/A2 and U3/A3 if your version supports turn-boundary eviction.

### Step 9 — test 100 turns

Add one hundred U/A pairs into a window of ten, assert the message count does not exceed ten, and verify the latest U100/A100 pair is still present.

### Step 10 — write an intentionally failing test

Change the expectation of `saveAll` to “append,” run the test to observe it fail. Fix the expectation back to “replace” and explain the difference between `ChatMemory` policy and `ChatMemoryRepository` storage.

### Step 11 — connect with the Advisor after memory tests pass

Use a fake ChatModel and `MessageChatMemoryAdvisor`, pass a conversation ID on the request, and inspect the actual prompt and memory after the response. Do not put a real API key into unit tests.

### Step 12 — report confidence boundaries

Document clearly **which tests prove RAM state** and which require a real database, tool-message round-trips, token budgets, concurrency, access control, or restart recovery. Do not claim “production memory tested” solely from an in-memory repository.

## 36. Self-assessment questions

1. How do `ChatMemory.add` and `ChatMemoryRepository.saveAll` differ?
2. Why is a fresh repository needed for each `@Test`?
3. Which package does `InMemoryChatMemoryRepository` live in?
4. Why does `ChatMemory.get` not necessarily return the entire transcript from the beginning?
5. What are the three basic assertions for checking a `UserMessage`?
6. Why shouldn't you assert only text and ignore role?
7. After two `ChatMemory.add` calls, how should the order U1,A1,U2,A2 be verified?
8. What scope does `memory.clear(id)` delete?
9. Why does clearing memory not prove the Vector Store was cleared?
10. Do you need a ChatModel/API key to test `add/get/clear`?
11. Why should `findConversationIds()` not be asserted in a fixed order?
12. Do two different in-memory repositories using the same conversation ID share state?
13. Can two `ChatMemory` instances sharing one repository see each other's data?
14. Why can `maxMessages(5)` result in only four messages being kept?
15. How do the Spring AI docs handle the latest `SystemMessage`?
16. Does limiting message count guarantee staying within the token context window?
17. Does `ConcurrentHashMap` guarantee atomicity across an entire `get/modify/saveAll` cycle?
18. Do in-memory tests prove data survives a JVM restart?
19. Why is `ChatMemory.CONVERSATION_ID` not an authorization mechanism?
20. If in-memory tests pass but JDBC integration tests fail, what should you inspect?
21. With tool calling, why is checking `getText()` not enough?
22. What is the benefit of separating repository contract tests from MessageWindow policy tests?
23. If `clear` is called twice, what should tests distinguish between in-memory and networked backends?
24. When upgrading to Spring AI 2.1+, what is the lifecycle status of legacy memory classes?
25. When should you write a `ChatClient` integration test instead of a `ChatMemory` unit test?

## 37. Summary and key principles

**To test `add`, `get`, and `clear`, create a separate `InMemoryChatMemoryRepository` for each test and pass it into `MessageWindowChatMemory`.** Call `ChatMemory` methods directly, verifying **role, content, order, count**, and isolation by conversation ID. This yields a fast test suite that needs no model, no network, and no database.

**Do not confuse the repository contract with memory policy.** `ChatMemory.add` is responsible for appending and applying window eviction, whereas `ChatMemoryRepository.saveAll` overwrites the stored list. `MessageWindowChatMemory` has its own rules for system messages and turn boundaries; check exact behavior against your version.

**Do not extrapolate conclusions beyond the evidence.** Tests in RAM do not prove persistence across restarts, JDBC transactions, vector deletion, multi-tenant access control, tool-message serialization, or real-request concurrency. Once unit tests pass, add integration tests for Advisors, real repositories, and operational policies according to your application's goals.

In the **SPRING_AI_MEMORY_ADVISORS** module, this local test suite is the foundation for confirming conversational memory **adds correctly, retrieves correctly, and clears correctly** before moving on to testing streaming, token cost, security, and data consistency.

## Official reference documentation

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, in-RAM repository, `MessageWindowChatMemory`, default 20 messages, and turn-boundary eviction.
- [Spring AI 2.1 Javadoc – ChatMemory](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/ChatMemory.html): `add`, `get`, `clear`, and overloads.
- [Spring AI 2.1 Javadoc – ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `findConversationIds`, `findByConversationId`, `saveAll`, and `deleteByConversationId`.
- [Spring AI 2.1 Javadoc – InMemoryChatMemoryRepository](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/InMemoryChatMemoryRepository.html): package, constructor, and repository methods.
- [Spring AI 2.1 Javadoc – MessageWindowChatMemory.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.Builder.html): `chatMemoryRepository(...)`, `maxMessages(...)`, `build()`.
- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): passing conversation ID to Advisors and testing at the client layer.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): starting in 2.1.0, legacy ChatMemory APIs are marked deprecated in favor of Session Memory.
- [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/): `@BeforeEach`, `@Test`, Jupiter assertions, and test lifecycle.

*The Java examples focus on the legacy `ChatMemory` API of Spring AI 1.x/2.x; they should be compiled against your project's BOM/Java/JUnit versions. Version-sensitive details, especially turn-boundary eviction and deprecation, must be verified on the release in use. Technical content QA and deep integration testing are performed in STEP 6 of the workflow.*