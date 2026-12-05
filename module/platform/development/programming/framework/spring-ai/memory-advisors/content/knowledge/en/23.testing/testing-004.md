# Using a Fake ChatModel to Inspect Prompts Without Depending on an LLM Service

When testing a Spring AI assistant with **ChatMemory**, the model's answer is usually **not the first thing to assert**. More important is whether ChatClient sent the **right UserMessage**, right conversation history, right **SystemMessage**, right order, and right conversation scope. Using a live LLM provider API to answer those questions makes tests slow, expensive, network-dependent, secret-dependent, and hard to reproduce because the model can phrase replies differently each run.

A **fake ChatModel** solves this by implementing the `ChatModel` interface right inside the test process: it **records every incoming `Prompt`** and **returns a deterministic `ChatResponse`**. That lets you execute the **real ChatClient and real Advisors** without calling an external LLM provider. This is especially effective for testing **MessageChatMemoryAdvisor**, **MessageWindowChatMemory**, **ChatMemoryRepository**, conversation ID propagation, RAG, window bounds, and streaming.

This lesson belongs to the **Testing** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module explores context management with ChatMemory, ChatMemoryRepository, and ChatClient Advisors; storing/retrieving messages, memory windows, semantic memory with Vector Stores, privacy, cost, and consistency. The scope of this lesson is **inspecting the actual prompt sent to ChatModel using a fake**; do not use a fake's output to claim a real AI model would understand, obey, or answer correctly.

> **Principle:** swap **ChatModel at the outermost boundary**, keeping the Advisors and repository you actually want to test intact. Then assert against **`Prompt.getInstructions()`** and memory state. A fake must produce deterministic responses without injecting history on the Advisor's behalf.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **prompt-structure unit tests**, **Advisor/repository integration tests**, and **LLM answer-quality evaluations**.
2. Explain the data path from ChatClient → Advisor Chain → Prompt → ChatModel.
3. Implement a `RecordingChatModel` in Java without any provider SDK or API key.
4. Build fixed `ChatResponse` instances with `AssistantMessage` and `Generation`.
5. Assert exact **Message roles, content, order, history, and conversation IDs** using JUnit 5 + AssertJ.
6. Test two conversation turns: turn 2 includes turn 1's history without pulling from another conversation.
7. Use a fake to test **MessageWindowChatMemory.maxMessages** and distinguish the prompt being sent from stored repository data.
8. Use **Mockito ArgumentCaptor** as an alternative when you only need to observe `call(Prompt)` invocations.
9. Simulate `stream(Prompt)` with Reactor `Flux` to test subscriptions, completion, errors, and cancellation.
10. Isolate RAG with a **fake DocumentRetriever** and understand the testing boundaries of ToolCallingAdvisor.
11. Design isolated tests that leak no data or state across cases and do not depend on external LLM APIs.

Prerequisites: Java 17+, JUnit 5, Spring AI ChatClient, `Prompt`, `Message`, and basic Reactor for streaming.

## 2. What does a fake ChatModel actually test?

Consider the execution pipeline:

~~~mermaid
flowchart LR
    T["JUnit test"] --> C["Real ChatClient"]
    C --> A["Real Advisor Chain"]
    A --> M["Real MessageWindowChatMemory"]
    M <--> R[("InMemoryChatMemoryRepository")]
    A --> F["Fake RecordingChatModel"]
    F --> P[("Recorded Prompts List")]
    F --> S["Deterministic ChatResponse"]
    S --> A
    P --> T
    A --> T
~~~

Tests can answer **observable** questions:

| What to verify | How to observe | Needs real LLM? |
|---|---|---|
| Did ChatClient send the current UserMessage? | Inspect `Prompt.getInstructions()` | No |
| Does turn 2 include turn 1's history? | Compare Prompt 1 vs. Prompt 2 | No |
| Does conversation A leak B's memory? | Send with two IDs, inspect Prompt | No |
| Does the Advisor preserve Message roles and order? | Assert `MessageType`, text | No |
| Does the memory window limit history? | Run multiple turns, inspect Prompt/repository | No |
| Does streaming run on subscribe or assembly? | Fake `Flux.defer` + counter | No |
| Does a RAG Advisor inject Documents into the prompt? | Fake retriever and Prompt capture | No |
| Does a real model understand history as users expect? | Evaluation with model + question set | **Yes** or other eval methods |
| Does provider return real usage/tokens/latency? | Provider integration / observability | **Yes** |

### 2.1. An important test boundary

To test a **Memory Advisor**, do not mock the Advisor itself:

~~~text
DO:    Real ChatClient + Real Memory Advisor + test repository + Fake ChatModel
AVOID: Mock ChatClient + mock Advisor + mock repository + mock model
       and concluding the Memory Advisor has been tested
~~~

A test that mocks every component only proves **the stubs return whatever you programmed them to return**. It tells you nothing about whether memory was actually added to ChatClient's prompt.

### 2.2. Fake, stub, spy, and mock

| Test double | Characteristics | When to use |
|---|---|---|
| **Fake** | Simple working logic, records Prompts and returns fixed answers | Most ChatClient/Advisor scenarios |
| **Stub** | Returns pre-programmed answers | Simplifying model responses |
| **Spy** | Observes calls to a real implementation or wrapper | Counting get/add/stream and capturing history |
| **Mock** | Configures expectations and verifies calls | Short tests verifying arguments/interactions |
| **Real LLM** | Calls provider endpoint | Language evaluation, model quality, and provider integration |

In this lesson, `RecordingChatModel` is a **capturing fake**, while the Mockito example later is an alternative option.

## 3. Environment and dependencies

Examples below use Spring AI **2.0.x/2.1.x** ChatModel/ChatClient APIs. Keep versions aligned via the BOM; using legacy ChatMemory on 2.1 emits deprecation warnings.

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- ChatClient, Memory Advisor, and model interfaces -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-client-chat</artifactId>
    </dependency>

    <!-- Some classes may arrive transitively;
         can be declared directly for an explicit contract. -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-model</artifactId>
    </dependency>

    <!-- Testing; Spring Boot projects typically use starter-test. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Use StepVerifier when testing Flux. -->
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

These dependencies illustrate only the interface/testing setup. If a project **does not use the Spring Boot test starter**, replace it with standalone JUnit Jupiter, AssertJ, and Mockito test dependencies. For modular RAG in section 12, add `org.springframework.ai:spring-ai-rag` managed by the Spring AI BOM.

You **do not need** `spring-ai-starter-model-openai`, an API key, an Ollama server, a cloud account, or an external database to run pure Java tests using `RecordingChatModel` and `InMemoryChatMemoryRepository`. If your Spring Boot application auto-configures a real ChatModel bean via a starter, tests should **skip loading the real bean** or override it with a fake via test configuration.

### 3.1. Prefer plain Java tests over a Spring context when possible

For prompt inspection tasks, you can run **JUnit tests without `@SpringBootTest`**:

~~~text
Test method
  -> new RecordingChatModel()
  -> new InMemoryChatMemoryRepository()
  -> MessageWindowChatMemory.builder()...
  -> ChatClient.builder(fake)...
  -> assert
~~~

Fewer beans created, faster execution, no profiles or credentials required, and no interference from model provider auto-configuration. Add Spring context tests only when you actually need to test wiring, bean qualifiers, properties, or security integration.

## 4. Writing a minimal yet practical RecordingChatModel

In Spring AI, `ChatModel` is an interface accepting a `Prompt` and returning a `ChatResponse`; the streaming path accepts a `Prompt` and returns `Flux<ChatResponse>`. For a test fake, you do not need a tokenizer, HTTP client, or LLM inference.

### 4.1. Test helper file: RecordingChatModel.java

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;

public final class RecordingChatModel implements ChatModel {

    private final CopyOnWriteArrayList<Prompt> prompts =
            new CopyOnWriteArrayList<>();
    private final AtomicInteger streamSubscriptions =
            new AtomicInteger();

    @Override
    public ChatResponse call(Prompt prompt) {
        prompts.add(prompt);
        // Fixed output, no network I/O and no text generation.
        return reply("FAKE-ANSWER");
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        // defer lets us count exact upstream subscriptions.
        return Flux.defer(() -> {
            prompts.add(prompt);
            streamSubscriptions.incrementAndGet();
            return Flux.just(
                    reply("FAKE-"),
                    reply("STREAM"));
        });
    }

    public List<Prompt> recordedPrompts() {
        return List.copyOf(prompts);
    }

    public int streamSubscriptionCount() {
        return streamSubscriptions.get();
    }

    private static ChatResponse reply(String text) {
        return new ChatResponse(
                List.of(new Generation(
                        new AssistantMessage(text))));
    }
}
~~~

**Explanation:**

1. `ChatModel.call(Prompt)` stores the Prompt in a collection and returns a fixed answer.
2. `ChatResponse` wraps a `Generation` with a valid `AssistantMessage`; `.call().content()` extracts `FAKE-ANSWER`.
3. `CopyOnWriteArrayList` is thread-safe when test workers append concurrently, though **it does not guarantee conversational turn ordering if requests execute concurrently**.
4. `stream(Prompt)` uses `Flux.defer`: the Prompt is recorded only when a subscriber subscribes to the fake source; subscription count is tracked separately.
5. The two chunks `FAKE-` and `STREAM` exist only to test the **streaming data path**, not real token chunks or provider response metadata.
6. `recordedPrompts()` returns a defensive copy so tests cannot accidentally mutate the fake's internal list.

**Limitation:** `Prompt` can reference options/metadata structures owned by the framework. For tests that need to prove immutable state at invocation time, capture a **snapshot containing only role, text, and needed metadata** right inside `call`/`stream` instead of holding a mutable reference that later code might alter. The simple example above works well for learning prompt capture.

### 4.2. Never let the fake do the Memory Advisor's job

Do not code the fake like this:

~~~java
// ANTI-PATTERN for Advisor testing:
public ChatResponse call(Prompt prompt) {
    List<Message> history = memory.get(conversationId);
    // Fake injects history itself and responds ...
}
~~~

If the fake reads memory itself, the test **cannot tell whether the Advisor actually retrieved history properly**. A good fake observes the inputs that came through the pipeline without fixing them up to “rescue” Advisor bugs.

## 5. First test: ChatClient forwards the right prompt and receives the fake reply

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientPromptTest {

    @Test
    void receivesUserMessageAndReturnsFixedAnswer() {
        RecordingChatModel fake = new RecordingChatModel();
        ChatClient client = ChatClient.builder(fake).build();

        String result = client.prompt()
                .user("Explain Java records.")
                .call()
                .content();

        assertThat(result).isEqualTo("FAKE-ANSWER");
        assertThat(fake.recordedPrompts()).hasSize(1);

        Prompt captured = fake.recordedPrompts().get(0);
        assertThat(captured.getInstructions())
                .anySatisfy(message -> {
                    assertThat(message.getMessageType())
                            .isEqualTo(MessageType.USER);
                    assertThat(message.getText())
                            .isEqualTo("Explain Java records.");
                });
    }
}
~~~

This test proves **a request reached the fake ChatModel with a UserMessage containing the expected text**. It **does not prove** a real model would explain Java records accurately. `assertThat(result).isEqualTo("FAKE-ANSWER")` merely confirms ChatClient handled the fake's output.

### 5.1. Assert on Message fields instead of Prompt.toString

Do not test with:

~~~java
assertThat(captured.toString())
        .contains("Explain Java records.");
~~~

`toString()` on Prompt or Message can change across versions, include extra metadata, and risk leaking data if full prompts are dumped into logs. Assert **structured fields** via `getInstructions()`, `getMessageType()`, and `getText()`.

### 5.2. Inspecting system messages

~~~java
ChatClient client = ChatClient.builder(fake)
        .defaultSystem("You are a Java learning assistant.")
        .build();

client.prompt().user("What is a Java record?").call().content();

Prompt captured = fake.recordedPrompts().get(0);
assertThat(captured.getInstructions())
        .anySatisfy(m -> {
            if (m.getMessageType() == MessageType.SYSTEM) {
                assertThat(m.getText())
                        .contains("Java learning assistant");
            }
        });
~~~

The `anySatisfy` with an `if` above illustrates inspection, **not a strong assertion**: if there is no system message, the branch does not execute yet a USER message could still make the test pass. Filter by role explicitly instead:

~~~java
var systemMessages = captured.getInstructions().stream()
        .filter(m -> m.getMessageType() == MessageType.SYSTEM)
        .map(m -> m.getText())
        .toList();

assertThat(systemMessages)
        .contains("You are a Java learning assistant.");
~~~

A good test must **fail when the required field is missing**, not pass simply because some arbitrary message existed.

## 6. Testing MessageChatMemoryAdvisor across two conversation turns

The primary goal in the memory module is observing the **Prompt sent to ChatModel on the second turn**. Because the fake ChatModel returns a constant answer, any difference in the Prompt comes from ChatClient/Advisor/repository logic rather than model reasoning.

### 6.1. Create a dedicated memory fixture per test

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

public final class MemoryTestFixture {

    public final RecordingChatModel fake;
    public final ChatMemory memory;
    public final ChatClient client;

    public MemoryTestFixture(int windowSize) {
        fake = new RecordingChatModel();

        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(windowSize)
                .build();

        client = ChatClient.builder(fake)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

**Create a new fixture in every test** instead of sharing a static repository across the entire test class. That guarantees no message from an earlier case causes a later test to pass or fail falsely. When using a shared persistent test backend, use distinct conversation IDs and a clear cleanup policy.

### 6.2. Verify turn 2 contains turn 1's history

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

class ChatMemoryPromptTest {

    @Test
    void secondTurnContainsPreviousUserAndAssistantMessages() {
        MemoryTestFixture fixture = new MemoryTestFixture(20);
        String id = "conv-test-001";

        String first = fixture.client.prompt()
                .user("Turn 1: I am learning ChatMemory.")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();

        String second = fixture.client.prompt()
                .user("Turn 2: Repeat the previous topic.")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();

        assertThat(first).isEqualTo("FAKE-ANSWER");
        assertThat(second).isEqualTo("FAKE-ANSWER");
        assertThat(fixture.fake.recordedPrompts()).hasSize(2);

        Prompt firstPrompt =
                fixture.fake.recordedPrompts().get(0);
        Prompt secondPrompt =
                fixture.fake.recordedPrompts().get(1);

        // First call does not contain the second turn's message.
        assertThat(messageTexts(firstPrompt))
                .doesNotContain("Turn 2: Repeat the previous topic.");

        // Second call receives turn 1's USER,
        // the saved ASSISTANT reply, and the current USER.
        assertThat(messageTexts(secondPrompt))
                .containsSubsequence(
                        "Turn 1: I am learning ChatMemory.",
                        "FAKE-ANSWER",
                        "Turn 2: Repeat the previous topic.");

        assertThat(fixture.memory.get(id))
                .anySatisfy(message -> {
                    assertThat(message.getMessageType())
                            .isEqualTo(MessageType.ASSISTANT);
                    assertThat(message.getText())
                            .isEqualTo("FAKE-ANSWER");
                });
    }

    private static List<String> messageTexts(Prompt prompt) {
        return prompt.getInstructions().stream()
                .map(Message::getText)
                .toList();
    }
}
~~~

**Strength of this test:** it verifies the **Prompt structure after Advisor processing**, rather than checking only `ChatMemory.get(id)`. Having messages in a repository does not guarantee the Advisor injected them properly into the prompt; both assertions complement each other.

### 6.3. Why use containsSubsequence instead of equals?

A ChatClient may include an extra SystemMessage, other Advisors, or valid metadata messages depending on version. Comparing the entire `List<Message>` against a rigid list makes tests brittle when formatting or metadata changes while business behavior stays intact.

Choose assertion strictness by need:

- **Exact equality** when testing a serializer, message ordering, or a fixed prompt template.
- **Subsequence matching** when testing that history appears in order inside a pipeline that may carry extra system/context messages.
- **Role and text checks** when verifying separation of USER/ASSISTANT/TOOL.
- **Metadata/correlation checks** when verifying sessions, tool call IDs, or permissions.

Do not over-relax assertions: security tests must **prove unauthorized data is absent**, not merely that one expected message appeared.

## 7. Testing isolation between two conversation IDs

Each conversation must have its own history. If the app accidentally shares one default ID across all users, single-conversation tests will miss the bug.

~~~java
@Test
void conversationBDoesNotReceiveHistoryFromConversationA() {
    MemoryTestFixture f = new MemoryTestFixture(20);

    f.client.prompt()
            .user("PRIVATE-A-MARKER: belongs only to conversation A")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, "conv-A"))
            .call()
            .content();

    f.client.prompt()
            .user("PUBLIC-B-QUESTION")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, "conv-B"))
            .call()
            .content();

    Prompt bPrompt = f.fake.recordedPrompts().get(1);
    String bText = bPrompt.getInstructions().stream()
            .map(Message::getText)
            .filter(java.util.Objects::nonNull)
            .collect(java.util.stream.Collectors.joining("\n"));

    assertThat(bText)
            .contains("PUBLIC-B-QUESTION")
            .doesNotContain("PRIVATE-A-MARKER");

    assertThat(f.memory.get("conv-A"))
            .anySatisfy(m ->
                    assertThat(m.getText())
                            .contains("PRIVATE-A-MARKER"));

    assertThat(f.memory.get("conv-B"))
            .noneSatisfy(m ->
                    assertThat(m.getText())
                            .contains("PRIVATE-A-MARKER"));
}
~~~

This snippet is an **additional test method inside a test class with the JUnit/AssertJ and Message/Prompt imports** from section 6. The marker strings are synthetic; never put real personal data into test fixtures.

**Security limitation:** this test verifies **key-based data isolation** in the Memory Advisor. It **does not prove** the API verifies whether user A is allowed to use `conv-A`. If a user supplies someone else's `conversationId`, the backend still must check owner/tenant permissions **before calling ChatClient**. A separate authorization test is required.

### 7.1. Testing required conversation ID

Spring AI **2.0+** requires a conversation ID to be provided to Memory Advisors via advisor context; `ChatMemory.DEFAULT_CONVERSATION_ID` is gone. On a ChatClient configured with a Memory Advisor:

~~~java
// Missing conversation ID — behavior that must be rejected.
fixture.client.prompt()
        .user("Missing ID")
        .call()
        .content();
~~~

Tests should assert the appropriate version-specific error and **never accept** silently falling back to a shared history store for all users. Avoid asserting exact exception message wording (which may change across library upgrades).

## 8. Verifying roles and order with MessageType

Two prompts with identical concatenated text are not necessarily equivalent. ChatModel distinguishes roles such as SYSTEM, USER, ASSISTANT, and TOOL; a test using plain `String.join` can miss an ASSISTANT message mistakenly saved as USER.

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

List<Message> messages =
        fixture.fake.recordedPrompts().get(1).getInstructions();

int indexOldUser = -1;
int indexOldAssistant = -1;
int indexCurrentUser = -1;

for (int i = 0; i < messages.size(); i++) {
    Message message = messages.get(i);

    if (message.getMessageType() == MessageType.USER
            && "Turn 1: I am learning ChatMemory."
                    .equals(message.getText())) {
        indexOldUser = i;
    }

    if (message.getMessageType() == MessageType.ASSISTANT
            && "FAKE-ANSWER".equals(message.getText())) {
        indexOldAssistant = i;
    }

    if (message.getMessageType() == MessageType.USER
            && "Turn 2: Repeat the previous topic."
                    .equals(message.getText())) {
        indexCurrentUser = i;
    }
}

assertThat(indexOldUser).isGreaterThanOrEqualTo(0);
assertThat(indexOldAssistant).isGreaterThan(indexOldUser);
assertThat(indexCurrentUser).isGreaterThan(indexOldAssistant);
~~~

This assertion block belongs **inside a test using the data from section 6**, not as a standalone Java class. It proves turn 1's messages have the right roles and appear before turn 2's new message.

### 8.1. Watch out for identical ASSISTANT messages

Our fake currently returns `FAKE-ANSWER` for **every turn**. When testing 10 turns, searching by `indexOf("FAKE-ANSWER")` can match the wrong turn's reply. When testing long conversations, extend the fake to return **`FAKE-ANSWER-<attemptIndex>`** or include a fixture turn ID, then assert exact positions.

Do not use random text per turn merely to avoid collisions. Tests should **predetermine** responses without relying on UUIDs or wall-clock time unnecessarily.

## 9. Testing MessageWindowChatMemory without guessing token counts

`MessageWindowChatMemory` maintains a window by **message count**, not token count. A SystemMessage may be retained under its own policy; in some situations, older messages are evicted together to avoid splitting a turn.

### 9.1. Many turns exceeding maxMessages

~~~java
@Test
void oldTurnEventuallyFallsOutOfWindow() {
    MemoryTestFixture f = new MemoryTestFixture(4);
    String id = "conv-window";

    for (int i = 1; i <= 6; i++) {
        f.client.prompt()
                .user("QUESTION-" + i)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();
    }

    assertThat(f.fake.recordedPrompts()).hasSize(6);

    Prompt last = f.fake.recordedPrompts().get(5);
    List<String> texts = last.getInstructions().stream()
            .map(Message::getText)
            .toList();

    assertThat(texts)
            .contains("QUESTION-6")
            .doesNotContain("QUESTION-1");

    // Check memory after completing all six turns.
    assertThat(f.memory.get(id).stream()
            .map(Message::getText).toList())
            .doesNotContain("QUESTION-1");
}
~~~

This test **does not say** the fake consumes a certain number of tokens or what a live model would remember. It proves that an old question **is no longer in the window/prompt** after enough turns, according to the policy under test.

### 9.2. Two things to keep distinct

| Question | How to verify |
|---|---|
| Which messages remain in the repository? | `memory.get(id)` or matching repository query |
| Which messages did ChatModel actually receive? | `fake.recordedPrompts()` |
| Is the token budget exceeded? | Use a model-specific tokenizer/token counter; do not guess from character counts |
| Did DB TTL delete the messages? | Backend integration test for retention, not inferred from windowing |

**Do not hardcode a rigid rule like “window 4 always equals two USER/ASSISTANT turns.”** Message types (SYSTEM, TOOL, multimodal), turn-splitting policies, and implementation details all affect actual item counts. When you need exact `maxMessages` checks, craft explicit message-type fixtures and verify your version's contract.

## 10. Alternative: Mockito ArgumentCaptor on ChatModel

When a test only makes one or two calls, a **Mockito mock** can be shorter than a hand-written fake. Crucially, mock **ChatModel**, never `ChatClient` or `MessageChatMemoryAdvisor`—because those are the components actually under test.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class MockitoPromptTest {

    @Test
    void capturesPromptSentToChatModel() {
        // CALLS_REAL_METHODS keeps ChatModel default methods
        // (such as getOptions on 2.x) working.
        ChatModel model = mock(ChatModel.class, CALLS_REAL_METHODS);

        ChatResponse fixed = new ChatResponse(
                List.of(new Generation(
                        new AssistantMessage("FAKE-MOCK"))));

        when(model.call(any(Prompt.class))).thenReturn(fixed);

        ChatClient client = ChatClient.builder(model).build();

        assertThat(client.prompt()
                .user("A fixed question")
                .call()
                .content())
                .isEqualTo("FAKE-MOCK");

        ArgumentCaptor<Prompt> captor =
                ArgumentCaptor.forClass(Prompt.class);
        verify(model).call(captor.capture());

        Prompt prompt = captor.getValue();
        assertThat(prompt.getInstructions()).anySatisfy(m -> {
            assertThat(m.getMessageType())
                    .isEqualTo(MessageType.USER);
            assertThat(m.getText())
                    .isEqualTo("A fixed question");
        });
    }
}
~~~

On a mock model, `call(Prompt)` is abstract so Mockito returns `null` unless stubbed. `ChatClient` generally cannot extract `.content()` from a `null` response. `CALLS_REAL_METHODS` here lets **default methods** like `getOptions()` run per the 2.x interface; it does not invent a response. Hence you must stub `call(Prompt)` as shown.

### 10.1. When is Mockito a good fit?

| Scenario | Option |
|---|---|
| Single call needing Prompt inspection | Mockito + ArgumentCaptor |
| Multiple turns and multiple Prompts to observe | `RecordingChatModel` is clearer |
| Streaming needing subscribe/Flux lifecycle control | Fake `stream` with `Flux.defer` |
| Specific error simulation | Mockito `thenThrow` or configurable fake |
| Provider integration testing needed | Mocks are **not enough**; use a dedicated provider environment |

**Test code note:** `verify(model).call(...)` expects one call. If an Advisor such as query rewriting or a tool loop intentionally invokes the model multiple times, use `times(n)` or capture all calls **and verify the purpose of each invocation**. Never force every pipeline to have exactly one model call.

## 11. Streaming: the fake must genuinely implement stream(Prompt)

Spring AI distinguishes:

~~~java
ChatResponse call(Prompt prompt);          // Single response.
Flux<ChatResponse> stream(Prompt prompt);  // Multiple response signals.
~~~

You cannot call `.stream().content()` and expect ChatClient to fall back to `call(Prompt)`. The fake in section 4 overrides both methods.

### 11.1. Verify the fake stream runs only upon subscription

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingPromptTest {

    @Test
    void subscriptionTriggersRecordingAndStreamingOutput() {
        RecordingChatModel fake = new RecordingChatModel();
        ChatClient client = ChatClient.builder(fake).build();

        Flux<String> chunks = client.prompt()
                .user("Explain Memory Advisor")
                .stream()
                .content();

        // With RecordingChatModel using Flux.defer, upstream
        // streaming is not recorded before subscribing.
        assertThat(fake.streamSubscriptionCount()).isZero();

        StepVerifier.create(
                chunks.collectList()
                        .map(list -> String.join("", list)))
                .expectNext("FAKE-STREAM")
                .verifyComplete();

        assertThat(fake.streamSubscriptionCount()).isEqualTo(1);
        assertThat(fake.recordedPrompts()).hasSize(1);
        assertThat(fake.recordedPrompts().get(0)
                .getInstructions())
                .anySatisfy(m ->
                        assertThat(m.getText())
                                .contains("Explain Memory Advisor"));
    }
}
~~~

This tests the **defined fake streaming source**, not proof that all real providers emit identical chunks. `String.join` validates aggregated content without coupling tests too tightly to the exact chunk count emitted by ChatClient.

**Timing note:** with a cold Publisher built via `Flux.defer`, subscribing triggers execution. In real ChatClient pipelines, some parameter prep or Advisor work may happen at assembly time; do not assume **every side effect** waits for subscription.

### 11.2. Subscribing twice to the same Publisher

~~~java
Flux<String> chunks = client.prompt()
        .user("Same request")
        .stream()
        .content();

chunks.collectList().block(); // Subscription 1, test illustration only.
chunks.collectList().block(); // Subscription 2, test illustration only.

assertThat(fake.streamSubscriptionCount()).isEqualTo(2);
~~~

This uses `block()` **only in synchronous tests**, never as a pattern inside a WebFlux controller. Because the fake is a cold `Flux.defer`, each subscription increments the counter. In a real app, two subscriptions can cause **two ChatModel calls, two retrievals, and duplicate Memory Advisor side effects**.

Instead of manually calling `subscribe()` to log before returning the Flux to WebFlux, observe on the **same pipeline** with `doOnSubscribe`, `doOnNext`, `doOnError`, and `doFinally`.

### 11.3. Testing errors and cancellation without a live model

Create a never-ending fake Publisher to test cancellation:

~~~java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

AtomicReference<SignalType> end = new AtomicReference<>();

Flux<String> never = Flux.<String>never()
        .doFinally(end::set);

StepVerifier.create(never)
        .thenCancel()
        .verify();

assertThat(end.get()).isEqualTo(SignalType.CANCEL);
~~~

This tests **pure Reactor lifecycle**, not when a ChatMemory Advisor writes an AssistantMessage on cancel. For integration tests, replace `RecordingChatModel.stream` with a scripted `Flux` fake, attach the real Memory Advisor, and **read back the repository after cancel/error/complete**.

An error scenario might look like:

~~~java
Flux<ChatResponse> failed = Flux.concat(
        Flux.just(new ChatResponse(
                List.of(new Generation(
                        new AssistantMessage("FAKE-PARTIAL"))))),
        Flux.error(new IllegalStateException(
                "fake upstream failure")));
~~~

When testing error paths, note that **already-streamed chunks cannot be recalled**. If using `retry`, it may call the model again and append new chunks after old partial output; tests must define clear replay/recovery semantics.

### 11.4. Simulating streaming with tool results

In Spring AI 2.1, ToolCallingAdvisor can inspect a response containing `AssistantMessage.ToolCall`, invoke `ToolCallback`, and send a `ToolResponseMessage` back to the model. A fake that only emits text chunks never enters the tool branch.

To test a tool loop, build a **scripted fake**: the first response carries a valid tool call, the second carries a final assistant answer; pair it with a fake tool tracking call counts and enforcing permissions. Do not just assert `.content()` equals “success”; assert **which tool executed**, its arguments, `ToolContext`, and invocation count. That belongs to tool integration testing, beyond what the text-only fake in section 4 covers on its own.

## 12. Combining RAG with a fake DocumentRetriever

In a ChatClient configured with **RetrievalAugmentationAdvisor**, there can be two sources of variance:

1. A real ChatModel produces non-deterministic answers.
2. VectorStore and EmbeddingModel return Documents based on indexes/thresholds that shift when data or models change.

When the goal is **verifying that retrieved documents are injected into the prompt properly**, isolate **both boundaries**:

~~~mermaid
flowchart TD
    T["JUnit test"] --> C["Real ChatClient + Real RAG Advisor"]
    C --> R["Fake DocumentRetriever"]
    R --> D["Fixed Document text + metadata"]
    C --> F["RecordingChatModel"]
    F --> P["Prompt capture"]
    P --> T
~~~

### 12.1. Fake DocumentRetriever without a VectorStore

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Objects;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;

class RagPromptTest {

    @Test
    void retrievedDocumentIsAddedBeforeFakeModelCall() {
        RecordingChatModel fake = new RecordingChatModel();
        List<Query> queries = new CopyOnWriteArrayList<>();

        DocumentRetriever retriever = query -> {
            queries.add(query);
            return List.of(new Document(
                    "FAKE-DOC-CONTEXT-001: Redis supports configurable TTL."));
        };

        var rag = RetrievalAugmentationAdvisor.builder()
                .documentRetriever(retriever)
                .build();

        ChatClient client = ChatClient.builder(fake)
                .defaultAdvisors(rag)
                .build();

        client.prompt()
                .user("What do the Redis docs say about TTL?")
                .call()
                .content();

        assertThat(queries).hasSize(1);
        assertThat(queries.get(0).text())
                .contains("Redis");

        String promptText = fake.recordedPrompts().get(0)
                .getInstructions().stream()
                .map(m -> m.getText())
                .filter(Objects::nonNull)
                .collect(Collectors.joining("\n"));

        assertThat(promptText)
                .contains("FAKE-DOC-CONTEXT-001");
    }
}
~~~

This test **does not test vector similarity, EmbeddingModel, or real database filters**. It verifies that the RAG Advisor takes a fixed Document and inserts its content into the Prompt seen by ChatModel. For tenant-permission tests, separately test the **DocumentRetriever backend/filter** and ensure another tenant's documents are never returned.

### 12.2. When RAG uses a QueryTransformer that calls a model

A `RewriteQueryTransformer` or `CompressionQueryTransformer` can invoke a ChatModel too. In that case, **recorded Prompts can outnumber user requests**.

Separate them:

- Fake ChatModel A for **query rewrite** (returns a fixed standalone query);
- Fake DocumentRetriever returning fixed Documents;
- Fake ChatModel B for **final answer**, recording the final Prompt;
- Assertions on queries before/after transformation and on the final context.

If you use **the same ChatClient with a RAG Advisor to perform query rewriting**, guard against recursive loops re-entering the same Advisor. Tests can catch this using call counters and call limits instead of hanging indefinitely.

### 12.3. VectorStoreChatMemoryAdvisor vs. document RAG

`VectorStoreChatMemoryAdvisor` retrieves **semantically similar past conversation text** to supply semantic memory, whereas `RetrievalAugmentationAdvisor` typically retrieves **knowledge Documents**. When testing, label sources clearly:

~~~text
CHAT-MEMORY-FACT-A: prefers Java examples
RAG-KNOWLEDGE-DOC-B: Redis TTL configuration rules
~~~

Test both the **Conversation ID filter** of vector memory and the **tenant/project filter** of the knowledge retriever. Never treat a marker appearing in a prompt as proof that real filters work if your mocked retriever returns that marker regardless of permissions.

## 13. Spring AI 2.1: testing Session Memory with the same fake

Starting in Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` are marked **deprecated**, slated for removal in 3.0.0. Spring AI recommends **Session Memory** for new applications. A session records events in an append-only log and builds an active view for prompts, enabling cleaner boundary handling for turns and tool responses.

Good news: **`RecordingChatModel` has no dependency on the memory backend**, so you can reuse it to test Session Advisors. Simply swap out the fixture setup.

### 13.1. Pure Java Session Memory fixture

Example for Spring AI 2.1, requiring the dependency:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-session-advisor</artifactId>
</dependency>
~~~

Java:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

RecordingChatModel fake = new RecordingChatModel();

SessionService sessions = DefaultSessionService.builder()
        .sessionRepository(
                InMemorySessionRepository.builder().build())
        .build();

ChatClient client = ChatClient.builder(fake)
        .defaultAdvisors(
                SessionAdvisors.builder(sessions).build())
        .build();

String sessionId = "session-test-001";

client.prompt()
        .user("Turn 1: I am learning Java.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

client.prompt()
        .user("Turn 2: What is the topic?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

assertThat(fake.recordedPrompts()).hasSize(2);
assertThat(fake.recordedPrompts().get(1)
        .getInstructions().stream()
        .map(m -> m.getText()).toList())
        .contains("Turn 1: I am learning Java.");
~~~

This snippet goes **inside a test method** with the appropriate AssertJ/JUnit imports. The session ID is a test value, not proof of ownership. A Session Advisor may auto-create a session on first use; in production, ensure sessions belong to the authenticated actor and enforce proper TTL/ACLs.

### 13.2. Do not compare Session Memory and MessageWindow by message count alone

| Legacy ChatMemory | Session Memory 2.1 |
|---|---|
| `MessageChatMemoryAdvisor` | `SessionAdvisors.builder(sessionService)` |
| `ChatMemory.CONVERSATION_ID` | `SessionAdvisors.session(id)` or `MemoryAdvisor.CONVERSATION_ID` |
| `MessageWindowChatMemory.maxMessages` | EventFilter/compaction per session policy |
| `ChatMemory.get(id)` | `SessionService.getActiveMessages(id)` |
| `InMemoryChatMemoryRepository` | `InMemorySessionRepository` |
| Windowed message list | Event log with active view / turn-aware compaction |

When migrating versions, keep the same **core test questions around prompts, roles, ordering, ID isolation, cancellation, and tool calls**, while adjusting assertions to match the actual Session Memory contract. Do not force a session event log to look identical to the legacy message list.

**Important:** Session Memory 2.1 configures two Advisors (`SessionTurnAdvisor`, `SessionMemoryAdvisor`) together via `SessionAdvisors`. Do not instantiate only one Advisor by hand and assume full session lifecycle coverage—especially around tool loops and compaction.

## 14. Testing when ChatModel fails

Fakes are valuable because you can trigger failures deterministically at exact points. With Mockito:

~~~java
ChatModel model = mock(ChatModel.class, CALLS_REAL_METHODS);
when(model.call(any(Prompt.class)))
        .thenThrow(new IllegalStateException(
                "synthetic model failure"));
~~~

Then invoke ChatClient/Memory Advisor and observe:

1. Is the exception propagated to the caller per contract?
2. Was the UserMessage saved before the failure or not?
3. Was an AssistantMessage saved as a final answer even though the model failed?
4. Do subsequent turns see unintended error/partial messages?
5. Do retries invoke `ChatModel.call(Prompt)` multiple times and duplicate memory?

**Do not assume** every Spring AI version and every Advisor shares the exact same write-on-error policy. Assert exact state after running tests and record your version's baseline. A test that checks only the thrown exception without reading back the repository can miss a **memory write side effect**.

### 14.1. Testing retries with a counter

A fake can be programmed to “fail first, succeed second” using `AtomicInteger`:

~~~java
AtomicInteger attempts = new AtomicInteger();

ChatModel flaky = mock(ChatModel.class, CALLS_REAL_METHODS);
when(flaky.call(any(Prompt.class))).thenAnswer(invocation -> {
    if (attempts.incrementAndGet() == 1) {
        throw new IllegalStateException("synthetic transient failure");
    }
    return new ChatResponse(List.of(
            new Generation(new AssistantMessage("RETRY-OK"))));
});
~~~

**Limitation:** the fake only simulates an error; it does not implement retry policy. If the pipeline has no retry configured, a single call fails as programmed. Only introduce retries when testing a **real Retry Advisor or service retry**, and bound attempt count, deadline, backoff, and side effects.

In particular, retrying an entire conversation after partial text has streamed can inflate cost and corrupt history. A fake reproduces this without spending tokens.

## 15. Concurrency testing: prompt capture does not create business ordering

A ChatMemoryRepository may use a thread-safe `ConcurrentHashMap`, yet the entire **read–modify–write** sequence of two AI turns is not automatically atomic. Two requests with the same ID can read the same history snapshot and finish in arbitrary order.

### 15.1. Why shouldn't you assert order when running two arbitrary threads?

~~~text
Thread A: read history → call fake A → write response A
Thread B: read history → call fake B → write response B
~~~

When two threads run concurrently, which arrives first depends on the OS scheduler. A test expecting “A definitely precedes B” simply because you called `executor.submit(A)` before `submit(B)` will be flaky.

To test a race condition properly:

- use `CountDownLatch` or `CyclicBarrier` to pause at a deterministic point;
- have the fake model wait until both requests have received their Prompts;
- capture the message snapshot of each prompt;
- release B to finish before A and inspect the repository;
- assert against your **defined invariant**: no lost update, no duplicate final, or stale-snapshot detection.

Do not make the fake model lock each request unless the real application serializes turns: a self-locking fake can accidentally **mask race conditions** in the Memory Advisor.

### 15.2. Isolated state per test or per attempt

If a fake holds a field:

~~~java
private int numberOfCalls;
~~~

incrementing it from multiple threads is unsafe. Use `AtomicInteger` for counts, `CopyOnWriteArrayList` for captures, or snapshot state under controlled locking. Still, a **thread-safe test double** only guarantees accurate call recording; **it does not make a repository transactional**.

### 15.3. Do not replace JDBC/Redis integration tests

Pairing a fake ChatModel with a **real repository in Testcontainers** lets you test storage concurrency with zero LLM calls. For example:

~~~text
Real Testcontainers PostgreSQL/Redis
  + Real ChatMemoryRepository
  + Real MessageWindowChatMemory / SessionService
  + Real ChatClient + RecordingChatModel
  -> tests ordering, transactions, recovery, TTL, queries
~~~

This is a **storage integration test**, no longer a pure RAM unit test, yet still independent of any model provider. When persistence isn't under test, use the InMemory repository for speed.

## 16. Security when recording prompts in tests

Prompts can contain system instructions, chat history, retrieved Documents, personal info, tool output, or secrets. A test fake can record very detailed Prompts—helpful for debugging, yet risky if leaked through **test logs, JUnit reports, or CI artifacts**.

Rules:

1. Use **synthetic data** (`USER-A-MARKER`, `DOC-TENANT-A`); never copy production transcripts into fixtures.
2. Never call `System.out.println(prompt)` to debug on CI.
3. Assert specific roles/texts/metadata instead of accidentally snapshotting full prompts.
4. Never put API keys, JWTs, passwords, or raw tool credentials into fake `Prompt` objects.
5. If golden prompt snapshots are needed, **scrub/mask sensitive fields** and put snapshot files through code review.
6. Test authorization **before ChatClient is called**; never treat a memory ID as an access token.
7. If tests include synthetic sensitive strings, label them clearly as test-only and keep them out of shared vector indexes.

**A fake model does not mean the pipeline never hits the network.** A custom Advisor, real EmbeddingModel, HTTP retriever, tool callback, or query transformer using another ChatClient can still call external services. To test fully offline, control **all of those I/O boundaries**, not only the final ChatModel.

## 17. Combining test layers

| Layer | What is faked? | What is real? | What it catches |
|---|---|---|---|
| **Pure unit test** | Model, all external I/O | Service logic | Decision logic / parameters |
| **ChatClient + Advisor test** | ChatModel | ChatClient, Memory Advisor, RAM memory | Prompt roles/history/window |
| **RAG prompt test** | ChatModel + DocumentRetriever | RAG Advisor | Document augmentation, query routing |
| **Repository integration** | ChatModel | ChatClient, Advisor, test JDBC/Redis | Persistence, transactions, backend behavior |
| **Spring context test** | ChatModel bean | Boot config, security/filters, Advisor beans | Bean wiring, qualifiers, properties |
| **Provider contract test** | None | Provider sandbox/LLM and adapter | SDK payloads, auth, provider semantics |
| **LLM evaluation** | None or separate judge model | Real prompt/model, dataset and evaluator | Relevance, groundedness, hallucination, phrasing |

**Fake prompt tests do not replace LLM evaluations.** Conversely, live-model evaluations do not prove tenant isolation or that the Memory Advisor preserved roles accurately. The two suites complement each other.

## 18. Checklist for designing reliable prompt tests

### 18.1. Before writing tests

1. Identify the **actual target under test**: Memory Advisor, Session Advisor, RAG Advisor, ChatClient builder, or service?
2. Decide whether you **need a fake model or a Mockito mock**.
3. Choose which **I/O boundaries** to fake: model, retriever, embedding, tools, clock, repository.
4. Pick short **synthetic fixtures** with unique markers per conversation/tenant.
5. Write **observable invariants**: role, history, ordering, isolation, window, filter, or invocation count.
6. For multi-turn history tests, ensure fixtures **never leak state across tests**.
7. Check your Spring AI version; use legacy ChatMemory or Session Memory 2.1 per your project's API.

### 18.2. While writing tests

| Do | Avoid |
|---|---|
| Inspect `Prompt.getInstructions()` | Asserting only the fake's `.content()` |
| Assert roles via `MessageType` | Joining all messages into one string and ignoring roles |
| Use `containsSubsequence` or explicit indexes | Relying on `toString()` or internal formatting |
| Return a fake response with a valid `Generation` | Returning `null` or bypassing `ChatResponse` |
| Verify isolation with two conversation IDs | Testing one ID and claiming multi-tenant safety |
| Check both memory `get` and Prompt | Checking only the repository or only the fake |
| Count actual calls/subscriptions | Assuming one HTTP request equals one ChatModel call |
| Script controlled exceptions/streams | Hoping flaky networking tests error paths |
| Scope fakes precisely | Mocking the Advisor too, rendering the test meaningless |
| Keep test data non-sensitive | Dumping real prompts to stdout/CI |

### 18.3. After tests pass

Ask: **If the Memory Advisor were removed completely, would this test fail?**

If the answer is **no**, the test may just be checking that the fake returned its constant string. Add assertions confirming turn 2 **contains** turn 1's UserMessage/AssistantMessage, or add a test with distinct data per conversation ID. That is a practical check for a test's **fault-detection power**.

Another quick mutation check: temporarily **change the conversation ID on turn 2**. History tests should fail meaningfully because memory is no longer matched to the original ID. Never weaken production code just to “make tests green.”

## 19. Suggested test matrix for the SPRING_AI_MEMORY_ADVISORS module

| Goal | Fixture | Core assertion |
|---|---|---|
| ChatClient without Memory Advisor | RecordingChatModel | Prompt has only request messages and configured defaults |
| Single turn with Memory Advisor | MemoryTestFixture | Current USER reaches model, fake response handled |
| Two turns, same ID | MemoryTestFixture | Turn 2 contains USER/ASSISTANT from turn 1 |
| Two distinct IDs | MemoryTestFixture | No marker from A appears in B's Prompt |
| Missing ID | ChatClient + Memory Advisor | Rejected rather than sharing default history |
| System policy | ChatClient.defaultSystem | SYSTEM stays SYSTEM, never turned into USER |
| Message window | Small maxMessages, multiple turns | Old turns leave window/view; do not claim TTL |
| Session Memory 2.1 | InMemorySessionRepository | Later turns receive appropriate active view |
| RAG Document augmentation | Fake DocumentRetriever | Document marker appears in Prompt |
| RAG ACL | Real retriever/vector test | Another tenant's documents are **never returned** |
| Semantic memory | Fake vector adapter + scoping | Right facts per conversation/tenant, never auto-authorizes |
| Streaming | Flux.defer + StepVerifier | Subscription/complete/cancel/error |
| Retry | Fake fails then succeeds | Attempt count, memory side effects, and bounds |
| Tool calling | Fake tool call + spy tool | Only authorized tools run; args/side effects match |
| Concurrency | Latches + repository test | No lost updates or conflicts surfaced clearly |
| TTL and cleanup | Fake clock + repository | After expiry, no read/write access remains |
| Permission revocation | Slow fake model + ACL test | Permissions checked at tool/backend execution point |

**You do not need to run every test on every commit.** Run **fast offline tests** for most logic, **real-backend integration tests** for storage and ACLs, and a **small LLM evaluation suite** when prompt/model changes require checking or before release.

## 20. Common failures

| Symptom | Likely cause | How to fix |
|---|---|---|
| Test passes even after removing Memory Advisor | Only asserting fake's constant reply | Assert turn 2 Prompt and memory state |
| ChatClient returns `null` or NPE | Mockito mock did not stub `call(Prompt)` | Return a valid `ChatResponse` |
| Fake model breaks streaming | Only implemented `call`; `stream` hits unsupported default | Override `stream(Prompt)` |
| Test intermittently misses messages | Shared fixture, uncontrolled concurrency | Isolated fixtures, deliberate latches/synchronization |
| Two tests mix histories | Shared repository or reused conversation ID | Reset state, distinct IDs, clear test lifecycle |
| Wrong USER/ASSISTANT role passes anyway | Comparing one joined string across all roles | Assert `MessageType` and indexes |
| Test hangs on network despite fake ChatModel | Advisor/retriever/tool still uses HTTP or another LLM | Isolate all relevant I/O boundaries |
| Unit test needs an API key | Auto-config creates a real provider bean | Pure JUnit or test fake bean; omit unnecessary starters |
| “Missing conversation id” error | Advisor context param omitted | Pass server-issued ID via `ChatMemory.CONVERSATION_ID`/session key |
| Prompt has duplicated history | Memory Advisor registered twice or misconfigured tool loop | Inspect Advisor chain, version, order |
| Fixed message-count assertion breaks | System/TOOL/window rules differ | Assert invariants and check version docs |
| RAG test has no documents | Fake retriever returns empty list | Return Document fixtures or test empty-context explicitly |
| RAG test passes yet production leaks tenants | Fake retriever skips ACLs | Real backend/vector integration test with real filters |
| StepVerifier hangs | `Flux.never` without timeout/cancel | Add `thenCancel()` or signal bounds |
| Retry multiplies model calls | Cold source re-subscribed or advisor retry | Count attempts, enforce idempotency and bounds |
| `verify(model).call(...)` fails with multiple calls | Query rewrite, tool loop, or retry invoked model again | Capture all calls and classify by purpose |
| Golden prompt snapshot shifts on upgrade | Benign format/metadata change | Assert required roles/text/metadata |
| Test concludes “LLM understands the question” | Fake always returns a constant string | Keep real-model evaluation separate |
| Full Prompt printed in CI logs | Debugging with `toString()` | Use synthetic data and structural assertions |

## 21. Hands-on exercises

### Exercise 1 — Write RecordingChatModel

Create a `RecordingChatModel` class implementing `call(Prompt)` and `stream(Prompt)`, recording received Prompts and returning fixed responses. No OpenAI/Ollama/provider dependencies.

**Pass criteria:** `ChatClient.builder(fake)` runs `.call().content()`; recorded Prompt count matches call count with zero network connections.

### Exercise 2 — Verify SYSTEM/USER roles

Set `defaultSystem` on ChatClient and send two User prompts. Inspect the Prompt to verify **`SystemMessage` has role SYSTEM**, `UserMessage` has role USER, and they were not merged into one string.

**Pass criteria:** the test fails if SystemMessage is removed, its role changes, or user text is wrong.

### Exercise 3 — Two ChatMemory turns

Use `MemoryTestFixture` with `maxMessages=20`. Send `U1` then `U2` with the same ID. Verify the second model call receives `U1`, `A1`, and `U2`.

**Pass criteria:** the test still passes when the fake always returns `A1`; no real model “memory” needed.

### Exercise 4 — Isolate two conversations

Create conversation-A with marker `ONLY-A-221`; send a prompt to conversation-B. Verify B's Prompt **does not contain A's marker**.

**Pass criteria:** includes negative assertions protecting ID isolation, not just checking B's question appeared.

### Exercise 5 — Bounded message window

Create a `MessageWindowChatMemory` with a small `maxMessages` and run six turns. Mark `QUESTION-1` and `QUESTION-6`.

**Pass criteria:** older questions fall out of the window/prompt per contract while newer ones stay; explain the difference between a message window, TTL, and prompt token budget.

### Exercise 6 — Mockito ArgumentCaptor

Without writing `RecordingChatModel`, use a Mockito mock ChatModel and `ArgumentCaptor<Prompt>`. Stub `call(Prompt)` to return a valid `ChatResponse`.

**Pass criteria:** verify the model received the right Prompt; explain when Mockito is shorter than a hand-written fake.

### Exercise 7 — Streaming

Use a `Flux.defer` fake and StepVerifier. Verify **nothing is recorded before subscribing**, and after subscribing both the Prompt and aggregated text match. Subscribe twice to compare the counter.

**Pass criteria:** explain why a cold Publisher can re-run upstream and impact memory/cost.

### Exercise 8 — Errors, cancellation, and retries

Create a fake stream emitting one chunk then erroring, and a non-terminating fake stream to test cancellation. Attach the real Memory Advisor and read the repository after each case.

**Pass criteria:** distinguish `onComplete` from `cancel`, count attempts, and avoid assuming a full response was saved on error.

### Exercise 9 — RAG without a VectorStore

Create a fake `DocumentRetriever` returning a Document containing `RAG-TEST-001`; wire `RetrievalAugmentationAdvisor` into a ChatClient using `RecordingChatModel`.

**Pass criteria:** the marker appears in the fake's Prompt, while recognizing this **does not test real vector database ACLs or similarity**.

### Exercise 10 — Testing Session Memory 2.1

Use `DefaultSessionService`, `InMemorySessionRepository`, and `SessionAdvisors` to replace the legacy fixture. Run two turns on the same session ID and two turns on different session IDs.

**Pass criteria:** verify the right active view and distinguish the `SessionEvent` log from `MessageWindow`.

### Exercise 11 — Security and permission changes

Build a service checking owner/tenant before ChatClient runs. Have actor B try using actor A's conversation ID.

**Pass criteria:** the request is rejected **before** the fake ChatModel records a new Prompt; none of A's data reaches B's model call.

### Exercise 12 — Tier your project's test suite

Design three tiers: offline prompt tests, repository integration tests, and LLM evaluation tests. Specify which tier needs network, API keys, a real database, and synthetic vs. curated data.

**Pass criteria:** frequent tests need no LLM; evaluations measure answer quality rather than replacing authorization/Prompt checks.

## 22. Self-check questions

1. Why is inspecting the Prompt more important than checking returned text when learning about Memory Advisors?
2. How does a fake ChatModel differ from a real LLM API?
3. How do `ChatModel.call(Prompt)` and `stream(Prompt)` differ in return type?
4. What structure must `ChatResponse` have for `ChatClient.call().content()` to work?
5. Why should a fake never read `ChatMemory` and inject history itself?
6. What does `Prompt.getInstructions()` prove that `ChatMemory.get(id)` alone does not?
7. How do you assert that UserMessage and AssistantMessage have the right roles?
8. Why is comparing the entire `Prompt.toString()` usually brittle?
9. In a two-turn test with the same conversation ID, which messages should appear on turn 2?
10. What negative assertion must a two-conversation-ID test include?
11. Does a message-count memory window imply TTL or a token limit?
12. Why should you create a fresh test repository for each test method?
13. What advantage does Mockito `ArgumentCaptor` have over a fake for single-call tests?
14. When do you need `CALLS_REAL_METHODS` or option stubs on a ChatModel mock?
15. How does `Flux.defer` affect when a fake records a streaming Prompt?
16. If the same cold Flux is subscribed to twice, how many Prompts may the fake record?
17. What signal does `StepVerifier.thenCancel()` test, and what does it leave untested regarding ChatMemory?
18. Why does a passing fake test not prove a real model won't hallucinate?
19. When using `RetrievalAugmentationAdvisor`, which boundaries should you fake to test prompt augmentation in isolation?
20. Why is a fake `DocumentRetriever` insufficient to prove a metadata filter is actually secure?
21. How many model calls can a single ChatClient request trigger when query rewriting is enabled?
22. Which memory mechanism does Spring AI 2.1 recommend for new projects?
23. Why do concurrency tests need latches or controlled coordination instead of relying on luck?
24. Why does replacing ChatModel not guarantee a pipeline makes zero network calls?
25. What kinds of sensitive data can be exposed by logging full Prompts on CI?

## 23. Summary

**A fake ChatModel lets you inspect Prompt structure directly without calling an LLM service.** The cleanest setup keeps the **real ChatClient and real Memory Advisor**, uses a RAM or test-backend repository for history, and places **`RecordingChatModel`** at the model boundary. The fake records Prompts and returns a **deterministic `ChatResponse` with `Generation`/`AssistantMessage`**, enabling unit tests to verify USER/ASSISTANT/SYSTEM roles, multi-turn history, ordering, message windows, and conversation ID isolation quickly, reliably, and at zero token cost.

With **Mockito**, use `ArgumentCaptor` when you only need to capture a few Prompts; with **Reactor streaming**, the fake must implement `stream(Prompt)` and pair with `StepVerifier` to test lifecycle signals. With **RAG**, add a fake `DocumentRetriever` to test augmentation; with **Session Memory 2.1**, keep the same fake model and swap in session fixtures. Never treat offline tests as proof of real LLM answer quality, vector search accuracy, provider protocol fidelity, or backend authorization when those boundaries were mocked out.

**Good strategy:** run most regressions offline asserting prompt/memory invariants directly; use real-database tests for persistence, concurrency, and permissions; and run controlled evaluations for language quality. That way, any subtle regression in an Advisor or conversation ID wiring is caught early without network dependencies or LLM fees.

### References

- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatModel` interface, `Prompt`, `ChatResponse`, synchronous/streaming calls.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): building ChatClient, `call()`, `stream()`, and Advisor APIs.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): MessageChatMemoryAdvisor, MessageWindowChatMemory, repositories, and Session Memory replacement direction.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): SessionService, InMemorySessionRepository, SessionAdvisors, and active view.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping legacy ChatMemory to Session Memory.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): execution order, context, and Advisor responsibilities.
- [Spring AI — Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): RetrievalAugmentationAdvisor, DocumentRetriever, query transformation, and Document augmentation.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): relevance and groundedness/fact-checking evaluations; distinct from fake-based prompt testing.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, testing Publisher completion/error/cancellation.
- [Mockito — ArgumentCaptor](https://site.mockito.org/): capturing arguments and verifying interactions in unit tests.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): test organization and Jupiter assertions.



