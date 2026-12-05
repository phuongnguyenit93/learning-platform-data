# Building a Multi-Turn Chatbot Using In-Memory Window Memory

> **Chapter:** Capstone Practice  
> **Module:** Spring AI Memory Advisors  
> **Challenge:** Build a Java/Spring Boot chatbot supporting multi-turn conversations using `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and `InMemoryChatMemoryRepository`. This practice covers storing/retrieving messages, limiting the window, isolating conversations, clearing history, testing, and evaluating correctness — while clearly understanding the privacy, cost, and consistency limits of in-memory RAM storage.

## Learning Objectives and Deliverables

If an application only sends the new HTTP question to the model without sending history, the model does not automatically know what the user said in previous requests:

```text
Turn 1 — USER: My mock project name is Blue Lighthouse.
          AI:   I have noted that.

Turn 2 — USER: What is that project's name?
          AI:   I do not have enough information yet.
```

You will create an application that can retrieve history by **conversationId**, include recent messages in the prompt, and update memory after the Q&A turn. The demo uses a single Spring Boot process, one RAM repository, and a 10-message window.

After this lesson, you need to:

1. Explain the boundaries between `ChatMemory`, `ChatMemoryRepository`, the `MessageWindowChatMemory` policy, and the Memory Advisor.
2. Implement APIs to **create a conversation**, **send a question by ID**, and **delete a conversation**.
3. Prove that two turns with the same ID share history, while two different IDs do not automatically share history.
4. Understand that `maxMessages(10)` limits the **number of messages**, not exactly five turns or a fixed number of tokens.
5. Write unit tests for the window, repository, deletion, and concurrency; design tests that capture the prompt before the model.
6. Prove that history in RAM is lost after a restart and is not shared across multiple pods.
7. Identify risks: ID confusion, missing authentication, duplicate saves on retry, data leaking into logs, model errors, and token limits.
8. Propose when to upgrade to JDBC/Redis, summaries, or vector memory with metadata filters.

**Version note:** examples use Spring AI APIs that include `ChatMemoryRepository`, `InMemoryChatMemoryRepository`, `MessageWindowChatMemory.builder()`, `MessageChatMemoryAdvisor.builder(...)`, and `ChatMemory.CONVERSATION_ID`. Classes, dependencies, or streaming handling may differ across Spring AI versions; pin compatible Spring Boot/Spring AI versions and verify the APIs in your IDE before running. This STEP 4 lesson only authors the guide, **without executing a real build/test or provider**.

## 1. Problem Statement and Functional Criteria

| Code | Feature | Acceptance Criteria |
| --- | --- | --- |
| F01 | Create conversation | Backend returns a new UUID, never reusing a default ID |
| F02 | Send turn | Returns an answer and preserves the conversation ID |
| F03 | Remember recent turns | Subsequent turns receive history via Memory Advisor |
| F04 | Separate IDs | Turn B does not automatically receive A's private messages |
| F05 | Limit window | History is trimmed according to `maxMessages` |
| F06 | Delete conversation | `chatMemory.clear(id)`, old ID is rejected in the demo |
| F07 | Coordinate two requests with the same ID | Demo synchronizes the `call()` block per conversation |
| F08 | Testable without a real LLM | Repository/window contracts are verified |

This lesson intentionally does **not** include multi-user authentication, persistence across restarts, full streaming, file uploads, or a Vector Store. Do not expose this API directly to the Internet: a hard-to-guess UUID **is not proof of access permission**. The demo will only bind to `127.0.0.1`.

### 1.1. What Context Is Allowed to Be Remembered?

```text
Conversation C-A:
  USER: The test project is Blue Lighthouse.
  AI:   Understood.
  USER: What is my project's name?
  AI:   Blue Lighthouse.

Conversation C-B:
  USER: Please explain Spring AI.
  AI:   Spring AI supports model integration and Advisors.
  USER: What is my project's name?
  AI:   You have not provided a project name in this conversation.
```

Choose distinct synthetic data for probes. Avoid using passwords, tokens, real user profiles, or customer data as "memory tests".

## 2. Sample Application Architecture

```mermaid
flowchart LR
    U["REST / PowerShell"] --> API["ChatController"]
    API --> REG["DemoConversationRegistry"]
    REG --> CC["ChatClient"]
    CC --> ADV["MessageChatMemoryAdvisor"]
    ADV --> MEM["MessageWindowChatMemory"]
    MEM --> REPO[("InMemoryChatMemoryRepository")]
    CC --> AI["ChatModel"]
    AI --> CC
    CC --> U
```

| Component | Responsibility | Does Not Do Automatically |
| --- | --- | --- |
| `ChatClient` | Calls the model and executes the Advisor chain | Automatically persist every HTTP request |
| `MessageChatMemoryAdvisor` | Coordinates history before/after the model | Verify the owner of the ID |
| `ChatMemory` | `add/get/clear` on conversation memory | Authorization |
| `MessageWindowChatMemory` | Applies the policy for how many messages to keep | Guarantee an absolute token budget |
| `ChatMemoryRepository` | Contract to save/retrieve snapshots by ID | Prevent retries via `turnId` |
| `InMemoryChatMemoryRepository` | Stores messages in one JVM's RAM | Survive restarts or share across multiple pods |
| `DemoConversationRegistry` | Issues IDs, blocks non-existent IDs, coordinates `call()` | Multi-user authentication |

**Distinguishing policy and storage:** window memory decides **which messages to keep**, while repository decides **where to store them**. Using RAM does not automatically create a window; setting a window does not automatically turn RAM into durable storage.

### 2.1. Lifecycle of a Request

```mermaid
sequenceDiagram
    participant Client as REST Client
    participant Service as Controller + Registry
    participant Advisor as Memory Advisor
    participant Memory as Window Memory / RAM Repo
    participant Model as ChatModel
    Client->>Service: POST /api/conversations/id/messages
    Service->>Service: Validate ID and lock per conversation
    Service->>Advisor: ChatClient request + conversationId
    Advisor->>Memory: get(conversationId)
    Memory-->>Advisor: Recent history
    Advisor->>Model: Prompt with history and new question
    Model-->>Advisor: Assistant response
    Advisor->>Memory: Update memory per behavior version
    Advisor-->>Service: Response
    Service-->>Client: JSON answer
```

The diagram describes the expected behavior on the successful `call()` path. When user/assistant messages are saved, tool handling, and streaming depend on implementation/version; on timeout, you must inspect the actual state rather than treating an HTTP error as proof that memory was not written.

## 3. Project Setup and Dependencies

**Environment:** JDK compatible with the Spring Boot version in use (Java 21 recommended if supported by the release), Spring Boot Web, Validation, Spring AI starter for a provider, JUnit 5, and an HTTP client tool.

In a Spring Boot project with the **right Spring AI BOM version**, an illustrative Gradle dependencies block is:

```groovy
// Dependencies snippet, not a standalone build.gradle.
// Pin a compatible Spring Boot + Spring AI BOM pair in a real build.
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

If using a different provider, swap the model starter/configuration per release. Unit tests for `ChatMemory` do not need an API key; tests calling an external model require real credentials and quota.

Suggested structure:

```text
src/main/java/dev/example/memorycapstone/
  MemoryCapstoneApplication.java
  AiMemoryConfig.java
  DemoConversationRegistry.java
  ChatController.java
src/main/resources/application.yml
src/test/java/dev/example/memorycapstone/
  WindowMemoryTest.java
  RepositoryContractTest.java
  ConversationRegistryTest.java
  ChatAdvisorIntegrationTest.java
```

These paths are a guide for learners to create their own project. In the current STEP 4 task, only Markdown files and the status field of the lesson YAML are allowed to be modified.

### 3.1. Localhost and Model Configuration

```yaml
server:
  address: 127.0.0.1
  port: 8080
spring:
  application:
    name: memory-window-capstone
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: 0.2
logging:
  level:
    root: INFO
```

Set the `OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` environment variables according to your access. Support for temperature and specific properties must be verified per provider/release. Never hardcode keys in YAML committed to the repository, and never log raw prompts or keys.

### 3.2. Bootstrap Class

```java
package dev.example.memorycapstone;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MemoryCapstoneApplication {
    public static void main(String[] args) {
        SpringApplication.run(MemoryCapstoneApplication.class, args);
    }
}
```

## 4. Creating an In-Memory ChatMemoryRepository and Attaching the Memory Advisor

This is the core configuration of the lesson:

```java
package dev.example.memorycapstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiMemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultSystem("""
                You are a Java and Spring AI learning assistant.
                Answer clearly and based on evidence.
                If the user asks about a fact not present in the context,
                say there is not enough information instead of guessing.
                """)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();
    }
}
```

**Why must the repository be a shared bean?** A new HTTP request must be able to read messages from the previous request. If the controller calls `new InMemoryChatMemoryRepository()` each time, history will always be empty even with the same ID.

**Why not manually add history again?** The Memory Advisor already coordinates reading/writing and assembling context according to the implementation. Also calling `chatMemory.add(...)` or `.messages(chatMemory.get(id))` for those same messages can cause duplicates in the repository or prompt.

**If there are multiple beans:** some starters auto-configure a `ChatMemory`/repository. Choose the right bean/qualifier and verify you do not accidentally have two memory stores for one application. Do not infer that your configured bean is being used just because the project starts up cleanly.

### 4.1. Visualizing window=10

```text
U1,A1 -> 2 messages
U2,A2 -> 4 messages
U3,A3 -> 6 messages
U4,A4 -> 8 messages
U5,A5 -> 10 messages
U6,A6 -> typically retains U2,A2,U3,A3,U4,A4,U5,A5,U6,A6
```

This only describes turns with exactly one UserMessage and one AssistantMessage. Tools, SystemMessage, and media can make the number of messages per turn differ from two. Some implementations keep SystemMessage under special rules. Therefore, **do not equate `maxMessages(10)` with "remembering exactly five turns"**.

## 5. Conversation Registry and Per-ID Locking

In the localhost version, the backend generates IDs itself and keeps a registry in RAM. This helps distinguish between created, deleted, and non-existent conversations.

```java
package dev.example.memorycapstone;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public final class DemoConversationRegistry {
    private final ConcurrentMap<String, Slot> conversations =
        new ConcurrentHashMap<>();

    public String create() {
        while (true) {
            String id = UUID.randomUUID().toString();
            if (conversations.putIfAbsent(id, new Slot()) == null) {
                return id;
            }
        }
    }

    public <T> T withActiveConversation(
            String conversationId, Supplier<T> action) {
        Slot slot = getExisting(conversationId);
        slot.lock.lock();
        try {
            if (slot.deleted) {
                throw notFound();
            }
            return action.get();
        } finally {
            slot.lock.unlock();
        }
    }

    public void delete(String conversationId, Runnable clearMemory) {
        Slot slot = getExisting(conversationId);
        slot.lock.lock();
        try {
            if (slot.deleted) {
                throw notFound();
            }
            clearMemory.run();
            slot.deleted = true;
            conversations.remove(conversationId, slot);
        } finally {
            slot.lock.unlock();
        }
    }

    private Slot getExisting(String conversationId) {
        Slot slot = conversations.get(conversationId);
        if (slot == null) {
            throw notFound();
        }
        return slot;
    }

    private static ResponseStatusException notFound() {
        return new ResponseStatusException(
            HttpStatus.NOT_FOUND,
            "Conversation does not exist or has been deleted");
    }

    private static final class Slot {
        final ReentrantLock lock = new ReentrantLock();
        boolean deleted;
    }
}
```

Two requests to the same conversation are processed sequentially inside `withActiveConversation`. Requests belonging to a different ID use a different lock and are not blocked globally.

**Intentional limitations:**

- The lock is only valid within **a single JVM**; it does not span multiple instances.
- If the model is slow, another request to the same ID may wait a long time. The demo does not yet have a gate timeout or waiter limit.
- Without deletion, the number of slots grows indefinitely with new conversations; a real product needs quotas/TTL/cleanup.
- If deleted while a `call()` is running, clear will wait for the call to finish. Once deleted, an old request waiting for the lock will be rejected because `deleted=true`.
- If `clearMemory.run()` fails, the slot has not been removed. Production needs a `DELETING` state and separate retry/reconciliation.
- The lock protects the code **executing synchronously inside the action**. It does not protect async callbacks or a `Flux` that is merely created and returned.

Important: the registry does not store an owner/principal and does not authenticate who is allowed to use an ID. Even though UUIDs are hard to guess, **this is still only a local demo**, not a secure multi-user server example.

## 6. REST API for the Multi-Turn Chatbot

The controller takes a conversation ID from the path, validates the ID via the registry, holds the per-ID lock while calling `ChatClient.call()`, and uses the `ChatMemory.CONVERSATION_ID` parameter so the Memory Advisor selects the right history.

```java
package dev.example.memorycapstone;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/conversations")
public class ChatController {
    private final ChatClient chatClient;
    private final ChatMemory chatMemory;
    private final DemoConversationRegistry registry;

    public ChatController(
            ChatClient chatClient, ChatMemory chatMemory,
            DemoConversationRegistry registry) {
        this.chatClient = chatClient;
        this.chatMemory = chatMemory;
        this.registry = registry;
    }

    public record NewConversationResponse(String conversationId) {}
    public record ChatRequest(@NotBlank String message) {}
    public record ChatResponse(String conversationId, String answer) {}

    @PostMapping
    public NewConversationResponse create() {
        return new NewConversationResponse(registry.create());
    }

    @PostMapping("/{conversationId}/messages")
    public ChatResponse ask(
            @PathVariable String conversationId,
            @Valid @RequestBody ChatRequest request) {

        return registry.withActiveConversation(conversationId, () -> {
            String answer = chatClient.prompt()
                .user(request.message())
                .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();

            if (answer == null || answer.isBlank()) {
                throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY, "Model returned no content");
            }
            return new ChatResponse(conversationId, answer);
        });
    }

    @DeleteMapping("/{conversationId}")
    public ResponseEntity<Void> delete(
            @PathVariable String conversationId) {
        registry.delete(conversationId,
            () -> chatMemory.clear(conversationId));
        return ResponseEntity.noContent().build();
    }
}
```

### 6.1. Why Must You Always Use the Same ID?

```java
// Turn 1:
chatClient.prompt()
    .user("My project is Blue Lighthouse.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, "conversation-A"))
    .call();

// Turn 2 — keep the exact ID from turn 1:
chatClient.prompt()
    .user("What was the project name just mentioned?")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, "conversation-A"))
    .call();
```

If turn two uses a different ID, a different history is retrieved. If the client does not have a Memory Advisor, merely passing an ID in the request will not automatically build a prompt with old messages.

### 6.2. Do Not Treat conversationId as a Password

An ID is an **identifier**, not an authorization mechanism. The example controller is only safe within a **single-user localhost lab scope**. In a real deployment, the backend must verify the owner/tenant and conversation status before every call, even if the ID is an unguessable UUID.

### 6.3. Expected API Statuses

| Request | Demo Result |
| --- | --- |
| `POST /api/conversations` | HTTP 200, JSON `conversationId` |
| Valid `POST /api/conversations/{id}/messages` | HTTP 200, JSON `answer` |
| Body missing `message` or blank | HTTP 400 with Validation |
| Uncreated or deleted ID | HTTP 404 |
| Model returns null/blank content | HTTP 502 |
| `DELETE /api/conversations/{id}` | HTTP 204 if deleted successfully |
| Provider timeout/network error | Corresponding error; demo does not auto-retry full turns |

Do not catch all errors into HTTP 200 and return "No history". A repository/provider error does not mean the conversation never had messages.

## 7. Running the Capstone with PowerShell

Assume the application runs on `http://127.0.0.1:8080`, already configured with a valid API key/model. Use the following commands in PowerShell on your development machine.

### 7.1. Create Conversation A, Seed a Fact, and Ask Again

```powershell
$base = "http://127.0.0.1:8080/api/conversations"
$createdA = Invoke-RestMethod -Method Post -Uri $base
$idA = $createdA.conversationId

$seed = @{ message = "My test project name is Blue Lighthouse." } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri "$base/$idA/messages" -ContentType "application/json; charset=utf-8" -Body $seed

$probe = @{ message = "What was the project name just mentioned?" } | ConvertTo-Json -Compress
$a2 = Invoke-RestMethod -Method Post -Uri "$base/$idA/messages" -ContentType "application/json; charset=utf-8" -Body $probe
$a2.answer
```

**Expectation:** the model can mention "Blue Lighthouse" because the latest history is provided. However, LLM wording is probabilistic output; memory unit tests and prompt-capturing tests are the actual proof that data enters through the right path.

### 7.2. Create B and Verify Independence

```powershell
$createdB = Invoke-RestMethod -Method Post -Uri $base
$idB = $createdB.conversationId
$b1 = Invoke-RestMethod -Method Post -Uri "$base/$idB/messages" -ContentType "application/json; charset=utf-8" -Body $probe

"A: $idA"
"B: $idB"
$b1.answer
```

**Expectation:** B has not been given a project name in its conversation, so the model should say it does not know. However, the model not mentioning A's name **does not prove** the two histories are isolated; tests must verify that B's final prompt does not contain A's messages. The demo also lacks authentication to prevent someone from using ID A directly if they know it.

### 7.3. Delete A and Try Again

```powershell
Invoke-RestMethod -Method Delete -Uri "$base/$idA"

# This request will be rejected (404) after A has been deleted.
Invoke-RestMethod -Method Post -Uri "$base/$idA/messages" -ContentType "application/json; charset=utf-8" -Body $probe
```

Note: `chatMemory.clear(idA)` clears A's memory **in the process RAM**. It does not automatically delete content that has already entered logs, the provider, terminals, object stores, or a Vector Store that the application adds later.

### 7.4. Restart the Application

Stop the Spring Boot process and start it again. The old IDs for A/B are no longer in the registry, and the repository is recreated empty. A request reusing old ID B gets 404; a new conversation has no old history.

**This is the expected outcome** of in-memory RAM. To persist history across restarts, you need to switch to a durable repository **and** design an appropriate registry/conversation ownership model, not just keep the same client ID.

## 8. Understanding Window Policies and Token Limits

With `maxMessages(4)` and each turn having exactly two user/assistant messages:

```text
U1, A1 -> [U1, A1]
U2, A2 -> [U1, A1, U2, A2]
U3, A3 -> [U2, A2, U3, A3]
```

Messages U1/A1 are trimmed per policy. If the seed fact only existed in U1, the model may no longer see that fact after turn 3 — this can be **valid eviction**, not a repository bug.

| Case | Why Does Message Count Differ from Turns/Tokens? |
| --- | --- |
| Plain text User + Assistant | Typically two messages/turn |
| SystemMessage | Some policies retain separately/prioritize |
| Tool calling | Can produce many messages in a single turn |
| Multimodal messages | Low message count, but token/media cost can be large |
| One long user text | Still one message, may contain thousands of tokens |

`maxMessages(10)` does **not** guarantee keeping exactly five turns or staying within the model's context limit. Total budget also includes the system prompt, the new question, retrieved chunks, and tool responses if any. When long-term recall is needed, consider summary/recent, structured facts, or VectorStore after implementing relevance and access-control tests.

## 9. Unit Testing ChatMemory Without Calling an LLM

Write window tests and isolation/deletion tests with JUnit:

```java
package dev.example.memorycapstone;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class WindowMemoryTest {

    @Test
    void trimsOldMessagesWithoutReorderingRecentHistory() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
            .maxMessages(4)
            .build();

        memory.add("C1", List.of(
            new UserMessage("U1"), new AssistantMessage("A1")));
        memory.add("C1", List.of(
            new UserMessage("U2"), new AssistantMessage("A2")));
        memory.add("C1", List.of(
            new UserMessage("U3"), new AssistantMessage("A3")));

        List<String> texts = memory.get("C1").stream()
            .map(Message::getText).toList();
        assertThat(texts)
            .containsExactly("U2", "A2", "U3", "A3");
    }

    @Test
    void separateIdsHaveIndependentHistoryAndClear() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
            .maxMessages(8)
            .build();

        memory.add("A", List.of(new UserMessage("A-only")));
        memory.add("B", List.of(new UserMessage("B-only")));

        assertThat(memory.get("A").get(0).getText())
            .isEqualTo("A-only");
        assertThat(memory.get("B").get(0).getText())
            .isEqualTo("B-only");

        memory.clear("A");
        assertThat(memory.get("A")).isEmpty();
        assertThat(memory.get("B")).hasSize(1);
    }
}
```

These assertions test the **ChatMemory → repository path**; they do not prove the Advisor injected history into the prompt. When adding SystemMessage or tool messages, verify the version-specific contract and role/ordering rather than only list size.

### 9.1. Testing the Repository Contract Directly

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

class RepositoryContractTest {
    @Test
    void saveAllReplacesSnapshotRatherThanAppending() {
        ChatMemoryRepository repo =
            new InMemoryChatMemoryRepository();

        repo.saveAll("C1", List.of(new UserMessage("Old")));
        repo.saveAll("C1", List.of(new UserMessage("New")));

        assertThat(repo.findByConversationId("C1"))
            .hasSize(1);
        assertThat(repo.findByConversationId("C1")
            .get(0).getText()).isEqualTo("New");
    }
}
```

This is a critical test when replacing the RAM store with JDBC/Redis/custom storage. If an adapter treats `saveAll` as "append every element of the new list", history can be duplicated across turns or after retries.

## 10. Testing Whether the Memory Advisor Added History to the Prompt

Even if repository unit tests are green, `ChatClient` can still forget if given the wrong conversation ID, missing an Advisor, or overwritten by a downstream Advisor.

### 10.1. Anti-Pattern That Commonly Causes Prompt Duplication

```java
// DO NOT use in a service if MessageChatMemoryAdvisor is already attached.
var history = chatMemory.get(conversationId);
String response = chatClient.prompt()
    .messages(history)
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

The Memory Advisor can re-inject history, causing the prompt to contain two copies of the messages even when the repository has no duplicates. Also do not manually call `chatMemory.add` for the same turn the Advisor already records, otherwise the repository can contain duplicates too.

### 10.2. Test Matrix Using a Fake/Capturing ChatModel

| Case | What Must the Pre-Model Prompt Contain? |
| --- | --- |
| C1 first turn | Current question exactly once |
| C1 next turn | C1 history injected with right role/order |
| C2 first turn | Must not contain facts belonging only to C1 |
| C1 exceeds window | Only messages permitted by the policy |
| C1 cleared | No old C1 messages remain |
| Adding custom Advisor | Does not overwrite/remove history unintentionally |
| Manual history + Memory Advisor | Test detects history appearing twice |

The capturing model should receive the Prompt and store a **synthetic copy** for test assertions, then return a deterministic response. Fake model code depends on the release's `ChatModel` interface, so verify against your version before implementing.

```text
GIVEN C1 already has USER "The project name is Blue Lighthouse."
WHEN calling ChatClient with question "What is the project name?" and ID C1
THEN the final prompt before the model contains C1 history, and no C2 messages
AND the current question is not inserted twice
AND message roles are preserved per policy
```

**Merely asking the model "do you remember?" is insufficient testing.** A right answer can sometimes be a lucky guess or already present in the current question; a wrong answer can be caused by the model even when the prompt is right. Separating write → read → prompt → model helps pinpoint the root cause.

## 11. Concurrent Requests and Limits of the Per-Conversation Gate

A chatbot can receive two turns for the same ID nearly simultaneously: the user clicks send twice, opens two tabs, or the network retries. If both read the same old history snapshot and overwrite in completion order, a **lost update** can occur.

```text
Initial history: [U1,A1]
Request T2 reads [U1,A1]
Request T3 also reads [U1,A1]
T3 finishes first and saves [U1,A1,U3,A3]
T2 finishes later and saves [U1,A1,U2,A2]

If both save snapshots in replace mode:
  U3,A3 can be lost even though T3 already answered.
```

The sample registry uses a `ReentrantLock` per conversation. Because the controller holds the lock **around the synchronous** `ChatClient.call()`, request T3 waits for T2 to finish on the same ID. A different conversation has a different slot and is not locked globally.

### 11.1. Model-Free Registry Test Matrix

| Test | Setup | What to Prove |
| --- | --- | --- |
| One ID, two actions | T1 blocks on a latch, T2 waits on same ID | T2 has not entered critical section before T1 releases |
| Two IDs | T1 holds C1, T3 enters C2 | T3 can run independently |
| Delete during call | Delete C1 while T1 holds lock | Clear waits for call to finish |
| Late caller after delete | Caller already holds reference to old slot before entering lock | `deleted` check rejects it |
| Fake ID | Send uncreated ID | HTTP 404, model not called |
| Action throws exception | T1 throws RuntimeException | Lock is released in finally |

In JUnit, use `CountDownLatch` with a deadline and `ExecutorService`; avoid `Thread.sleep(...)` to guess concurrency behavior. Tests must have their own timeout so a broken lock does not hang the build indefinitely.

### 11.2. A Mutex Is Not Idempotency

If the client times out after request T1 has already completed and resends the same question, the lock only ensures the retry runs **after T1**. It does **not** know the two requests belong to the same business action, so it may call the model and write to memory a second time.

To prevent duplicates for a logical turn, add a `turnId`, request fingerprint, turn status table, and unique claim. Do not compare raw question text to detect retries: a user can legitimately ask the same question multiple times.

### 11.3. What About Running Multiple Pods?

```text
Pod A:
  DemoConversationRegistry A
  InMemoryChatMemoryRepository A

Pod B:
  DemoConversationRegistry B
  InMemoryChatMemoryRepository B
```

These RAM objects are completely independent. Sticky sessions only route the client to one pod while everything goes well; they do not handle pod restarts, failover, backups, or consistency limits. Production needs shared storage, state lifecycles, and coordination to keep a conversation linear across multiple instances.

## 12. Timeouts, Retries, and Duplicate Records When the Model Fails

Consider this scenario:

```mermaid
sequenceDiagram
    participant User as HTTP Client
    participant API as Spring Boot
    participant Model as Provider
    participant RAM as ChatMemory RAM
    User->>API: POST turn T1
    API->>Model: Call model
    Model-->>API: May have generated response
    API->>RAM: May have written messages
    Note over User,API: HTTP connection timeout / client misses response
    User->>API: POST same question again
    API->>Model: Without idempotency may call a 2nd time
```

**A timeout does not prove the first turn never executed.** The provider may have processed it, billed for it, and messages may have been saved, with only the HTTP response failing to reach the client. A blind retry can:

- Call the model twice, increasing token cost.
- Duplicate user/assistant messages and crowd the window with duplicates.
- Produce two different answers for the same intent.
- If tools/emails are added later, execute side effects twice.

### 12.1. Upgrade Direction: Turn Ledger

```text
tenantId + ownerId + conversationId + turnId
  -> atomic claim

STARTED -> IN_PROGRESS -> COMPLETED
                         -> INDETERMINATE if outcome unclear

Retry same turnId:
  COMPLETED     -> return saved result, do not call model again
  IN_PROGRESS   -> report in progress
  INDETERMINATE -> reconcile, do not blindly retry
```

This is **application design**, not an automatic `exactly-once` feature built into `ChatMemoryRepository`. Preventing duplicates when tools or Vector Stores write data requires idempotent keys and contracts at **every side effect**.

### 12.2. Model Errors Can Leave Incomplete Memory

When `ChatClient.call()` throws an exception, do not assume:

```text
memory is unchanged
or
memory definitely holds a complete user/assistant pair
```

Behavior depends on the Advisor/version and the exact point of failure. Write tests with a fake model throwing exceptions at different points, then read `ChatMemory.get(id)` and inspect actual requests/responses.

In the demo, the controller does not catch errors to fabricate a successful `AssistantMessage`. For production, distinguish provider errors, timeouts, repository errors, and indeterminate turn states.

## 13. Privacy and Security Boundaries

The illustrative controller has no principal, owner, or tenant; therefore **run it locally only**. If exposed on a network, anyone who knows a conversation ID can send messages to or delete that conversation.

A multi-user system needs:

```text
Authentication -> principal + tenantId
    -> conversationRegistry.requireOwnedBy(principal, conversationId)
    -> check ACTIVE / retention / quota
    -> ChatClient with CONVERSATION_ID
    -> memory/repository and all external stores
```

This sequence should execute **before calling the model**. Never take `ownerId` from the request body and trust the sender as the owner; the backend must authenticate and map permissions from a trusted source.

### 13.1. Scenarios That Must Be Blocked

| Risk | Symptom | Mandatory Production Control |
| --- | --- | --- |
| Two users share `"default"` | Histories leak across users | Issue IDs and verify owner |
| User B knows A's UUID | B requests read/write on A | Backend ACL, not just ID entropy |
| Cache keyed only by text | A/B both ask "What is the project name?" | Scope by principal/conversation; invalidation |
| Singleton Advisor holds mutable ID | Request B uses ID A due to race | Per-request context, no mutable state in fields |
| Logging full prompts | Leaks PII, tool results, API keys | Masking, data minimization, retention |
| Deleted RAM but Vector Store retains copy | Data remains retrievable | Coordinated deletion and tombstones |
| Logout deletes or leaks history | Confusing session with conversation | Separate lifecycle rules |
| A tool/RAG returns malicious instructions | Prompt injection | Treat retrieved text as data, never grant authority via prompt |

### 13.2. Security Is Distinct from Recall Quality

A model answering project A correctly while A's prompt includes a private document from B is still a **security failure**. Do not wait until the model actually leaks B's text to flag an incident.

Therefore, integration tests must separately verify **authorized candidate data**, messages inside the prompt, and the final output. Encryption at rest or TLS also cannot replace ACLs: an authorized-to-decrypt application can still hand data to the wrong person if it skips owner checks.

## 14. RAM Memory Lifecycle, Deletion, and Resource Limits

| Event | Registry | Window/RAM Repository | Notes |
| --- | --- | --- | --- |
| Create conversation | New active slot | No history yet | Backend-generated ID |
| Send turn 1 | Slot stays active | Has messages per Advisor | Stored in JVM |
| Send next turn | Same slot | Fetches latest history | Same conversation ID |
| Exceed window | Slot stays active | Old messages trimmed per policy | Not long-term memory |
| Delete | Slot removed after clear | `clear(id)` | Scoped to process RAM |
| App restart | All slots lost | RAM history lost | No persistence |
| Add pod | Pod has own registry | Pod has own repository | No automatic replication |
| Client timeout | Slot may stay active | Commit state may be unclear | Do not blindly retry |

**An easily overlooked issue:** `maxMessages(10)` limits the number of messages *per conversation*, but **does not limit the number of conversations**. If the application allows unlimited ID creation, memory can grow via tens of thousands of slots and short histories.

When moving toward a real product, you need per-user conversation limits, quotas/retention, idle timeouts, absolute TTLs, permission-checked clearing, and cleanup jobs.

### 14.1. Should Logout Clear Memory?

Not by default. For short-lived guest/anonymous chats, logout/session end may trigger deletion per policy. For accounts with persistent history, logout usually only ends the authentication session and does not mean the user asked to delete conversations.

Keep these separate:

```text
sessionId      = login session
conversationId = conversation thread
ownerId        = entity with rights to the conversation
turnId         = one logical query action
```

The RAM capstone has no login/logout yet, so do not wire an unimplemented logout event to automatically wipe all history.

### 14.2. Preventing Deleted Data from Reappearing

The demo synchronizes delete with synchronous `call()` inside the registry, but background/stream/vector write paths outside the registry can still save data after clear.

Production needs `DELETING/DELETED` states, blocking new commits, draining or canceling in-flight work, reconciling caches/Vector Stores/media, and re-checking after eventual consistency. Simply calling `chatMemory.clear(id)` is not enough once multiple storage backends exist.

## 15. Monitoring Performance, Tokens, and Cost

Sample metrics without personal data:

| Illustrative Metric | Meaning | Bounded Tags |
| --- | --- | --- |
| `ai.chat.turn.duration` | End-to-end turn latency | mode, outcome |
| `ai.memory.read.duration` | History read time | backend=ram, operation=find |
| `ai.memory.write.duration` | Write time | backend=ram, operation=save |
| `ai.chat.active_conversations` | Current active slot count | Do not attach raw IDs |
| `ai.memory.history.messages` | Distribution of messages/turn | memory_kind |
| `ai.chat.model.calls` | Number of provider invocations | model_group, outcome |
| `ai.chat.token.usage` | Input/output tokens if provider supports | token_type, model_group |
| `ai.chat.errors` | Error categories | error_kind |

Do not put `conversationId`, `userId`, `turnId`, or raw prompts into metric labels: they create **high cardinality** and can leak identifiers. To investigate a specific request, use authorized traces/logs/audits with proper data minimization and retention.

### 15.1. A Message Window Is Not a Token Window

A budget formula:

```text
inputTokens
  = systemInstructionTokens
  + selectedHistoryTokens
  + currentUserTokens
  + toolAndRetrievedTokens (if any)

totalContextBudget
  >= inputTokens + reservedOutputTokens
```

A single message can be many pages long, so `maxMessages(10)` does not guarantee input stays below the model's limit. When benchmarking multi-turn flows, measure tokens/provider usage, p95 latency, and cost per successful probe instead of just increasing message counts.

### 15.2. Evaluating Recall Quality Using Conversation-Specific Facts

Seed "The test environment name is Star Rain 17" in one turn, then probe "What environment name did I mention?" in a later turn. Do not put the answer inside the probe question itself.

Measure separately:

- **Recall** for facts that were seeded and remain in memory per policy.
- **Correction accuracy:** user updates a choice, model uses the new fact.
- **Abstention accuracy:** when no fact was seeded, model says it does not know.
- **Isolation:** C2 does not use facts exclusive to C1.
- **Cost/latency:** how many tokens and how much time to answer correctly.

A fluent answer alone does not prove memory works correctly; cross-check against captured prompts and golden facts.

## 16. Extending to Streaming: Not Just Replacing call() with stream()

Spring AI can generate content as a stream:

```java
Flux<String> chunks = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content();
```

However, do **not** do this:

```java
// WRONG lock lifecycle:
Flux<String> chunks = registry.withActiveConversation(
    id, () -> chatClient.prompt()
        .user(question)
        .stream()
        .content());
// Lock is released when returning Flux, before subscription may even start.
```

With Reactor, work typically begins upon subscription. Serializing a stream per ID requires holding a permit until complete/error/cancel and cleaning up properly with the subscription lifecycle (for example resource-managing operators like `usingWhen/doFinally` when applied properly).

In addition, the Memory Advisor may update history at different points during streaming depending on the version. Seeing one chunk on the client does not mean the complete assistant message has committed. Test complete/error/cancel and memory readbacks before enabling streaming in production.

### 16.1. Questions to Answer Before Enabling Streaming

1. Which subscription actually owns the conversation gate?
2. If the client cancels after 2 chunks, does the model keep running?
3. Is a partial response saved explicitly as partial or not?
4. If retrying with the same `turnId`, will the client receive duplicate tokens?
5. Are there an overall deadline, idle timeout, and proper backpressure?
6. Once the stream stops, which messages has the Memory Advisor written?
7. Is it guaranteed that memory will not be written again after the conversation is deleted?

For this first capstone, synchronous `call()` is sufficient to understand window memory and allows clearly scoped testing.

## 17. When to Upgrade to a Durable Repository or VectorStore?

| Real Requirement | Upgrade Path | What Must Be Re-Tested |
| --- | --- | --- |
| Survive restarts without losing history | JDBC/Redis/MongoDB/custom repository | Persistence, serialization, snapshot/transaction |
| Multiple instances share history | Shared repository + coordinated writes | Lost updates, retries, cache consistency |
| Recall very distant facts | Summary + recent or vector memory | Provenance, correction, retrieval quality |
| Semantic information search | `VectorStore` + Advisor | Scope filters, topK, similarity, embedding version |
| Prevent duplicates on HTTP retry | `turnId` + ledger | Atomic claim, unknown outcomes |
| Safe handling of personal data | Auth/ACL, TLS, retention, encryption | Tenant isolation and deleting all copies |
| Reliable streaming | Lifecycle-managed resource/permit | Complete, error, cancel, and partials |

With `VectorStore`, do not just call `similaritySearch(query)` on a collection holding all customers. Memory documents need server-verified metadata and tenant/conversation filtering, with integration tests against a real backend. A result from conversation B appearing in request A is a **security bug**, not something you fix by prompting "do not mention B".

## 18. Diagnostic Runbook When the Chatbot "Forgets"

```mermaid
flowchart TD
    Q["Model forgets / confuses info"] --> ID{"Is conversationId right?"}
    ID -->|No| F1["Fix how ID is passed"]
    ID -->|Yes| R{"Does ChatMemory.get(id) have history?"}
    R -->|No| F2["Check writes, eviction, restart, wrong bean"]
    R -->|Yes| P{"Does final prompt have the right history?"}
    P -->|No| F3["Check Memory Advisor, order, manual duplication"]
    P -->|Yes| M["Check model, token budget, gold answer"]
```

| Symptom | First Cause to Check | Remediation |
| --- | --- | --- |
| Turn 2 forgets turn 1 | Wrong ID, missing Advisor | Preserve ID, check ChatClient bean |
| Question is duplicated | Both manual injection and Advisor inject | Remove one injection path |
| History grows too fast | Both manual writes and Advisor write | One component owns writes |
| History only keeps a few turns | Window eviction working per policy | Evaluate long-term strategy |
| Memory lost after restart | Using RAM repository | Expected; upgrade persistence |
| C1 sees C2 facts | Shared/wrong ID or singleton state | Fix scoping, hard-fail security test |
| Same-ID requests wait long | Per-ID gate holding model call | Admission control, deadline/queue, metrics |
| Model 429/timeout | Quota/provider/network | Conditional error handling; avoid blind retry |
| History reappears after delete | In-flight/background write after clear | DELETING state/tombstone |
| Wrong vector recall | Bad metadata/filter/embedding/topK | Scoped retrieval and benchmarks |

Do not swap models or increase the window when `ChatMemory.get(id)` is actually empty because a repository is being recreated on every request.

## 19. Capstone Acceptance Criteria and Grading Rubric

| ID | What Must Be Proven | PASS Condition |
| --- | --- | --- |
| AC01 | Create C1, C2 | Two independent UUIDs |
| AC02 | C1 sends two turns | C1 history can be included in the next turn's prompt |
| AC03 | C2 has not seeded C1's fact | C2's prompt contains no C1-specific facts |
| AC04 | Window of 4 messages | Messages/roles/order match the policy |
| AC05 | Delete C1 | C1 memory is empty, API rejects the old ID |
| AC06 | Deleting C1 does not affect C2 | C2 still retains its history |
| AC07 | Restart | RAM registry/history lost as designed |
| AC08 | Two turns with same ID | Never enter the demo critical section concurrently |
| AC09 | No duplicates | Prompt and repository are not duplicated outside policy |
| AC10 | Unit tests without provider | Contract/window tests pass |
| AC11 | API keys and prompts excluded from logs | Configuration verified |
| AC12 | Understand demo limits | Do not claim random IDs replace authentication |

Reference grading rubric:

| Category | Max Points |
| --- | ---: |
| Spring AI wiring and architecture | 20 |
| API and conversation lifecycle | 15 |
| Multi-turn memory + window eviction | 20 |
| Isolation and concurrency in demo | 15 |
| Unit/integration tests | 15 |
| Security/observability/cost | 10 |
| Accurately stating RAM limits | 5 |
| **Total** | **100** |

**Quality gate:** any test showing data from C2 entering C1's prompt outside policy must be treated as a critical failure. Never offset a data leak with high answer quality scores. The demo lacks authentication and **must not be released as a multi-user product**.

## 20. Six Supplemental Practice Exercises

### Exercise A — Runnable Chatbot Remembering Two Turns

1. Create a Spring Boot app and configure the RAM repository/window/Memory Advisor.
2. Create C1, seed a mock project name, and send a probe with the same ID.
3. Create C2 and ask the probe without seeding the name.
4. Compare results and verify the pre-model prompt.
5. Confirm history is not manually passed alongside the Advisor.

**Pass when:** the `ChatClient → Memory Advisor → ChatMemory → RAM Repo` path works properly and C1/C2 do not mix.

### Exercise B — Proving Window Behavior and Message Order

1. Use `maxMessages(4)` and test U1/A1, U2/A2, U3/A3.
2. Assert the latest history matches the contract.
3. Add a SystemMessage in another test and record the release's behavior.
4. Compare a short message with a long message in terms of token usage.
5. Write a conclusion explaining why message count is not equivalent to token count.

**Pass when:** you accurately distinguish message windows from token budgets and policy-based forgetting.

### Exercise C — Avoiding Duplicates in Prompts and Repositories

1. Use a capturing ChatModel to test the final messages.
2. Intentionally add `.messages(chatMemory.get(id))` to a client that already has a Memory Advisor.
3. Observe that history can be inserted twice.
4. Remove the manual insertion path and compare Prompts before/after.
5. Intentionally call `chatMemory.add` outside the Advisor in a separate test and verify repository duplicates.

**Pass when:** you identify both types of duplication and have a single owner for writing/injecting.

### Exercise D — Races with Concurrent Same-ID Requests

1. Use `CountDownLatch` to block T1 inside `withActiveConversation(C1)`.
2. Have T2 with the same C1 arrive and confirm it has not entered the action before T1 releases.
3. Have T3 belonging to C2 arrive and confirm it is not blocked by C1.
4. Send a delete for C1 while T1 is processing and observe the ordering.
5. Verify a request hitting the old slot is rejected after deletion.

**Pass when:** you can explain that the per-ID gate only guarantees serialization **within one JVM**, and does not automatically prevent HTTP retries or multi-instance races.

### Exercise E — Restarts, Timeouts, and Indeterminate State

1. Create history for C1, restart the app, and try the old ID.
2. Document data loss as an in-memory characteristic.
3. Use a fake model to simulate timeouts before and after simulating a response.
4. Compare memory readbacks, model invocation counts, and message counts on retry.
5. Sketch a `turnId` + ledger for production.

**Pass when:** you do not confuse a timeout with "never executed" and understand the limits of a mutex.

### Exercise F — Designing a Production Upgrade Plan

1. Sketch auth/owner ACLs in front of ChatClient.
2. Choose a JDBC/Redis repository suited for persistence, backups, and retention.
3. Propose a gate/sequence or CAS for same-conversation requests across multiple instances.
4. If long-term recall is needed, design summary + recent or a Vector Store filtered by tenant/conversation.
5. Define low-cardinality metrics, a token budget, and a deletion policy.
6. Build a seed/probe benchmark with facts, corrections, and negative controls.

**Pass when:** you clearly distinguish the purpose of the RAM lab from the requirements of a secure, consistent, operable system.

## 21. Common Misconceptions

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| "ChatClient remembers everything automatically." | Context lost on every request | Needs memory and an Advisor |
| "Same ID remembers even with a new repository." | Empty history on every request | RAM store must live across the process lifecycle |
| "maxMessages=10 means ten turns." | Miscounting the window | Limits messages, not a fixed turn count |
| "10 messages always fit in the token limit." | Prompt too long | Requires a separate token budget |
| "Manual add plus Memory Advisor is safer." | Duplicates | One owner responsible for writes |
| "Adding .messages(history) with Advisor is harmless." | Prompt duplication | One history-assembly path |
| "A UUID is access control." | Conversation leak | Auth + ACL |
| "Logout means deleting chat." | Accidental history loss | Separate session and conversation |
| "A lock makes retries exactly-once." | Still calls model twice | turnId/idempotency |
| "RAM works automatically across two pods." | Context lost after routing/failover | Shared persistence |
| "Stream uses the same lock code as call." | Lock released before subscription | Scoped stream lifecycle |
| "Model didn't mention foreign fact means no leak." | Wrong data may still enter prompt | Test prompt and source scope |
| "Clearing RAM deletes all data." | Logs/provider/vector still keep copies | Data inventory and cleanup |
| "Adding IDs to metrics helps debugging so do it." | High cardinality and ID leaks | Low-cardinality metrics; authorized audits/traces |

## 22. Self-Check Questions

1. Why does calling an LLM with only the new user message not include history by default?
2. What different responsibilities do `ChatMemory` and `ChatMemoryRepository` handle?
3. Why must `MessageChatMemoryAdvisor` be attached to `ChatClient`?
4. Why should the RAM repository be a shared bean rather than created per HTTP request?
5. How many messages does `maxMessages(10)` limit, and does it equal exactly five turns?
6. How do SystemMessages and tool calls affect the window?
7. Does having the same `conversationId` guarantee the caller has read permission?
8. Why are server-generated IDs and owner checks required in production?
9. When B asks about a fact A mentioned, what must be true about B's prompt?
10. After clearing C1, what must happen to C2?
11. Is a passing `ChatMemory.get(id)` test enough to prove the Advisor works?
12. How can you catch a bug where history is inserted twice into the prompt?
13. What is the difference between repository duplication and prompt duplication?
14. Why is a correct answer from the model insufficient proof of memory behavior?
15. What happens to RAM history when the process restarts?
16. Why can't multiple pods share this memory?
17. What bug does a per-ID ReentrantLock prevent inside a single JVM?
18. Why does a lock not guarantee exactly-once when a client retries?
19. Does an HTTP timeout guarantee the provider has not processed the request?
20. Why must a `Flux` hold its permit until subscription termination rather than object creation?
21. When should you use summaries or a Vector Store instead of increasing the window?
22. Why must a Vector Store filter by tenant/conversation?
23. What information should never be logged when debugging chat history?
24. What happens if a user deletes a conversation while a model request is in flight?
25. What requirements must be met before exposing the API to real users?

**Remember:** a multi-turn chatbot requires a **stable conversation ID**, a Memory Advisor attached to `ChatClient`, a `ChatMemory` applying a window policy, and a repository whose lifecycle spans the turns of the conversation. In this capstone, `MessageWindowChatMemory` retains recent messages while `InMemoryChatMemoryRepository` stores them **in a single JVM's RAM**. Verify everything with memory/repository unit tests, prompt capturing, two-ID checks, deletion, restarts, concurrency, and timeouts. When moving to a real system, you must add authentication/ACLs, persistence, token budgets, idempotency, multi-instance concurrency, retention, and safe observability; never treat a fluent answer as the sole proof that memory works properly.

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repositories, windows, and Advisors.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient.Builder` configuration and request Advisor parameters.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor lifecycle, ordering, and requests/responses.
- [Spring Boot — REST Services](https://spring.io/guides/tutorials/rest/): controller structure and REST JSON.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): designing contract tests and reproducible tests.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): subscription lifecycle when extending to streaming.
