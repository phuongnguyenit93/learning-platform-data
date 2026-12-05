# Tracing Multi-Turn Conversations to Verify Memory Read and Write Mechanisms

## 1. Problem and Objectives

A Spring AI chatbot can answer “What did I say I am studying?” accurately for several reasons: conversation history was loaded properly, the information appeared in the current question itself, or the model simply guessed right by chance. Consequently, **seeing a plausible answer is not enough to conclude that memory reads and writes are working**.

In the **SPRING_AI_MEMORY_ADVISORS** module, **MessageChatMemoryAdvisor** chapter, we verify both directions of conversation memory: the application writes `UserMessage`/`AssistantMessage` after each turn, then reads past messages back to inject into the prompt on the following turn. This lesson guides you through observing three verifiable checkpoints and comparing results using concrete data.

After completing this lesson, you will be able to:

- Understand the exact roles of `MessageChatMemoryAdvisor`, `ChatMemory`, `ChatMemoryRepository`, and `conversationId`.
- Record memory state **before and after** each turn, inspecting message types, counts, order, and test content.
- Use an observer Advisor to inspect the **prompt after history injection** to verify that the read step actually took place.
- Test at least three turns with the same ID, two independent IDs, window overflow, clearing and recalling, and failure scenarios.
- Distinguish message count limits from tokens, how tool-calling results are saved, streaming behavior, and concurrent write races.
- Apply authorization, retention, and cost monitoring when moving from lab exercises to production.

**Version scope:** Code examples focus on Spring AI **1.1.x/2.0.x** using `ChatMemory` and `MessageChatMemoryAdvisor`. Starting in Spring AI **2.1.0**, these APIs and their corresponding repositories are marked *deprecated* and planned for removal in 3.0.0; Spring AI recommends **Session Memory** for new projects. The technique for building read/write proof remains valuable, though the inspection classes and methods must adapt to the newer API.

## 2. Components Participating in a Conversation Turn

| Component | Responsibility | Verifiable Checkpoint |
| --- | --- | --- |
| `ChatClient` | Builds prompts and calls `ChatModel` | Each `.prompt()` sends a new request with its own parameters. |
| `MessageChatMemoryAdvisor` | Reads history and injects role-bearing messages into the prompt; saves the exchange after the reply | Inspect the prompt after the Advisor and memory contents after the call. |
| `ChatMemory` | Interface offering `add(id, ...)`, `get(id)`, `clear(id)` | Read state immediately before/after a turn by ID. |
| `MessageWindowChatMemory` | Maintains a recent message window and applies turn-eviction rules | Compare the list before/after exceeding `maxMessages`. |
| `ChatMemoryRepository` | Stores and restores the message list | `findByConversationId(id)` returns the persisted snapshot. |
| `conversationId` | Routing key for a conversation thread | Same ID reads history back; other IDs must never cross-read. |

Basic flow of a successful request:

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel
    U->>C: Next question + conversationId
    C->>A: Current prompt and ID
    A->>M: get(conversationId)
    M->>R: findByConversationId(id)
    R-->>M: Past messages
    M-->>A: History for ID
    A->>L: Prompt with history + new question
    L-->>A: Assistant response
    A->>M: add(id, turn messages)
    M->>R: saveAll(id, processed snapshot)
    A-->>C: Return response
    C-->>U: Answer text
```

This diagram illustrates logical order, not the exact internal method invocations in every Spring AI version. In particular, with streaming, writing may happen once the response is aggregated; when a request errors or cancels, never assume writes succeeded.

**Distinguish two senses of “read”:** `chatMemory.get(id)` shows what the memory store returns, whereas the model call is only proven to **have received history** when you observe the post-advisor prompt or verify behavior via a controlled test. Both forms of evidence are necessary.

## 3. Project Setup and Fixed Configuration

Assume you have a Spring Boot project and a compatible Spring AI version managed by the Spring AI BOM. For an OpenAI example, the Gradle dependency includes:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

In `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Place `OPENAI_API_KEY` in an environment variable or secret manager. Never commit real keys into Git, logs, or test conversation content. If you already use another model provider, keep that provider's starter and configuration; `MessageChatMemoryAdvisor` does not depend specifically on OpenAI.

Create `MemoryLabConfiguration.java` in a Spring Boot component-scanned package:

```java
package com.example.memorylab;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryLabConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(6)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultSystem(
                        "You are a Spring AI study assistant. Answer concisely, "
                                + "using only evidenced information.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

In this configuration, `ChatMemoryRepository` and `ChatMemory` are **shared beans within a single JVM**. The in-memory repository is declared explicitly for learning; if Spring AI already auto-configures the repository you need, avoid declaring a duplicate bean. `maxMessages(6)` limits the number of message objects retained for an ID—**it is not six turns and not six tokens**.

Declaring `ChatMemory` alone does not make `ChatClient` remember anything. The required wiring is:

```java
.defaultAdvisors(
    MessageChatMemoryAdvisor.builder(chatMemory).build()
)
```

The Advisor uses the exact `ChatMemory` passed to it. If the application has multiple `ChatMemory` beans or multiple `ChatClient` beans, verify dependency injection does not accidentally wire a different store than the one you are inspecting.

## 4. Measuring Before and After Each Turn with `ChatMemory`

We need a class that does not judge whether memory works merely from an answer that “looks like it remembered.” The `MemoryLab` class below reads the message list before the call, invokes the model through the same `ChatClient`, and then reads `ChatMemory` and `ChatMemoryRepository` after the result returns.

```java
package com.example.memorylab;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.stereotype.Service;

@Service
public class MemoryLab {

    private final ChatClient client;
    private final ChatMemory memory;
    private final ChatMemoryRepository repository;

    public MemoryLab(ChatClient client, ChatMemory memory,
            ChatMemoryRepository repository) {
        this.client = client;
        this.memory = memory;
        this.repository = repository;
    }

    public record TurnSnapshot(
            String answer,
            List<MessageType> beforeRoles,
            List<MessageType> afterRoles,
            List<MessageType> storedRoles) {}

    private static List<MessageType> roles(List<Message> messages) {
        return messages.stream().map(Message::getMessageType).toList();
    }

    public TurnSnapshot ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()
                || question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId and question are required");
        }

        // Step 1: read stored context BEFORE the current turn.
        List<MessageType> before = roles(memory.get(conversationId));

        // Step 2: let the advisor fetch history, call model, and record the turn.
        String answer = client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();

        // Step 3: read state again after the call finishes.
        List<MessageType> after = roles(memory.get(conversationId));
        List<MessageType> raw = roles(
                repository.findByConversationId(conversationId));

        return new TurnSnapshot(answer, before, after, raw);
    }

    public List<Message> inspect(String conversationId) {
        return memory.get(conversationId);
    }

    public void reset(String conversationId) {
        memory.clear(conversationId);
    }
}
```

Key takeaways from this example:

- `beforeRoles` is what the application **can restore before the model generates an answer**. On the first turn of a new ID, this list must be empty.
- `afterRoles` is the result once the Advisor completes a normal call. For a basic text turn, a `USER` and an `ASSISTANT` are typically added, subject to the window limit.
- `storedRoles` is the repository's actual snapshot. With `MessageWindowChatMemory` backed by the repository above, this list generally matches `afterRoles` after the turn finishes.
- `answer` lets learners check response quality, **not** serve as sole proof of read/write behavior.

This example uses **synchronous `.call()`**, no tool calling, no concurrent requests on the same ID, and assumes the provider returns normally. On exception, the method does not return a `TurnSnapshot`; catch errors at the caller and inspect the store's actual state rather than assuming writes completed.

To inspect messages in a **test environment with no sensitive data**:

```java
for (Message message : memoryLab.inspect("lab-conversation-a")) {
    System.out.println(
            message.getMessageType() + " | " + message.getText());
}
```

In production, log only message types, counts, and retrieval latency. Never dump verbatim prompts, messages, or tool results containing customer data into logs.

## 5. Repeatable Three-Turn Scenario

Use a single test conversation ID, such as `lab-conversation-a`. Run **sequentially**, waiting for each request to finish before starting the next.

```java
String id = "lab-conversation-a";
memoryLab.reset(id);

var first = memoryLab.ask(
        id, "My test color code is BLUE-77.");
var second = memoryLab.ask(
        id, "Repeat the test color code I mentioned.");
var third = memoryLab.ask(
        id, "What did I just ask you on the previous turn?");

System.out.println(first.beforeRoles());
System.out.println(first.afterRoles());
System.out.println(second.beforeRoles());
System.out.println(second.afterRoles());
System.out.println(third.beforeRoles());
System.out.println(third.afterRoles());
```

With fresh in-memory storage, `maxMessages(6)`, ordinary text turns, and no tool messages, you can observe:

| Milestone | `beforeRoles` | `afterRoles` | Meaning |
| --- | --- | --- | --- |
| Turn 1 | `[]` | `[USER, ASSISTANT]` | Advisor saves the first exchange pair. |
| Turn 2 | `[USER, ASSISTANT]` | `[USER, ASSISTANT, USER, ASSISTANT]` | Turn 1 can be read back, then turn 2 is saved. |
| Turn 3 | `[USER, ASSISTANT, USER, ASSISTANT]` | `[USER, ASSISTANT, USER, ASSISTANT, USER, ASSISTANT]` | Window now holds at most six messages. |

This is the **expectation for a minimal scenario**, not a rule for every prompt or version. System messages, tool-using turns, filtering, or windowing mechanics can change message counts. `ChatClient.defaultSystem(...)` does not automatically imply a new `SYSTEM` entry is written to memory after every turn; inspect `memory.get(id)` rather than assuming system messages are added.

The code `BLUE-77` is purely a synthetic marker to avoid recording personal data. Having the model answer the marker correctly on turn two is a **helpful signal**, yet stronger proof is:

1. After turn one, `repository.findByConversationId(id)` actually contains the `UserMessage` with the marker.
2. Before turn two, `ChatMemory.get(id)` restores that `UserMessage`.
3. Turn two's post-memory-advisor prompt contains the attached history **before** reaching the model.

Section 6 shows how to observe that third point.

## 6. Verifying That the Read Step Actually Enters the Prompt

Reading `memory.get(id)` before the call only proves the repository **can read** history. To verify the Advisor actually **places history into the model prompt**, create an observer `CallAdvisor` positioned **after `MessageChatMemoryAdvisor`** in the request chain.

In Spring AI 2.0, the default order of `MessageChatMemoryAdvisor` is `Ordered.HIGHEST_PRECEDENCE + 200`; `ToolCallingAdvisor` defaults to `+ 300`. Placing the observer Advisor at `+ 250` lets it inspect the prompt right after the memory step and before the model. Lower `getOrder()` runs earlier on the request path.

```java
package com.example.memorylab;

import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.core.Ordered;

public final class PromptShapeAdvisor implements CallAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(PromptShapeAdvisor.class);

    @Override
    public String getName() {
        return "PromptShapeAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 250;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        List<MessageType> roles = request.prompt().getInstructions()
                .stream()
                .map(message -> message.getMessageType())
                .toList();

        // Observe shape only; never log raw content or conversationId.
        log.info("Prompt roles right before model: {}", roles);

        return chain.nextCall(request);
    }
}
```

In Section 3's configuration class, add the observer Advisor **after declaring the memory Advisor**:

```java
@Bean
ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
    return builder
            .defaultSystem("You are a Spring AI study assistant.")
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(chatMemory).build(),
                    new PromptShapeAdvisor())
            .build();
}
```

**This configuration replaces the `chatClient` bean in Section 3** rather than adding a second bean. The framework sorts by `getOrder()`, so do not rely solely on argument order in `defaultAdvisors(...)`.

On the first turn, the prompt log usually shows the system instruction and current user message. On the second turn, the prompt observed after the memory Advisor adds `USER` and `ASSISTANT` roles from the prior turn alongside the current request. This directly verifies that the Advisor loaded **role-bearing history** into the prompt, instead of relying only on the model guessing the right answer.

**Observability note:** `PromptShapeAdvisor` logs the list of roles, not text. In an isolated lab environment, a test assertion can additionally check for the synthetic marker `BLUE-77` in `request.prompt().getInstructions()`. Never push content-logging code to production or run it on real user data. If the framework changes default orders in another version, verify actual ordering before assuming the observer Advisor sits in the right place.

## 7. Same ID, Different ID, and Clearing History

These three tests are mandatory to prove **conversation isolation**.

### 7.1. Reusing an ID Across Two Requests

```java
memoryLab.reset("lab-alice");

memoryLab.ask("lab-alice", "My test alias is Alice.");
var next = memoryLab.ask("lab-alice", "What is my test alias?");
```

Before turn two, `beforeRoles` must include turn one; the prompt after the memory Advisor must also contain that history. That is the prerequisite for the model to answer “Alice” on solid grounds.

### 7.2. Switching to an Unused ID

```java
memoryLab.reset("lab-bob");

var bob = memoryLab.ask(
        "lab-bob", "What is my test alias?");

System.out.println(bob.beforeRoles()); // []
```

With a shared repository yet independent IDs, `lab-bob` must not retrieve `lab-alice`'s history. The model may reply “I don't know” or phrase it differently; what must be verified is that **neither stored records nor prompt inputs contain Alice's messages**.

### 7.3. Resetting Exactly One Conversation

```java
memoryLab.reset("lab-alice");

System.out.println(memoryLab.inspect("lab-alice").size()); // 0
System.out.println(memoryLab.inspect("lab-bob").size());   // still holds Bob's turns
```

`chatMemory.clear(id)` clears the context for one ID in the active repository. It is not a mechanism to erase all user data from logs, vector stores, backups, or external systems. When a real application exposes reset/delete features, verify ownership before allowing `clear`.

### 7.4. Missing `conversationId` or Using a Fixed ID

A call omitting the memory parameter:

```java
chatClient.prompt()
        .user("Do you remember me?")
        .call()
        .content();
```

With modern Spring AI's `MessageChatMemoryAdvisor`, this is a configuration error: `ChatMemory.CONVERSATION_ID` is **required** and has no default ID. Runtime may throw `IllegalArgumentException`. Adding `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, "default"))` just to silence the error only **merges** everyone's history if they share `"default"`; that is never a safe fix.

## 8. Verifying the Message Window and Storage Limits

We are using `maxMessages(6)`. After three text turns, `ChatMemory` normally holds six messages. Asking a fourth turn exceeds the limit and requires evicting older messages. With Spring AI's turn-boundary-preserving window mechanism, the oldest turn may be evicted **as a pair**.

```java
var fourth = memoryLab.ask(
        "lab-conversation-a",
        "Explain more about distinguishing memory and repository.");

System.out.println(fourth.beforeRoles()); // typically 6 messages
System.out.println(fourth.afterRoles());  // at most 6 messages
```

With a four-turn sequence where each turn has one user message and one assistant message, the expectation after turn four is the three most recent turns (turns 2, 3, and 4). To **prove** turn one was evicted, inspect the synthetic text/markers of the `Message` objects via `memoryLab.inspect(id)` in the lab and cross-check `repository.findByConversationId(id)`. Do not guess from counts alone.

Key points to distinguish:

- `maxMessages` counts **messages**, not tokens or turns. A single 20,000-character message still counts as one message while consuming substantial tokens.
- `MessageWindowChatMemory` has rules for preserving `SystemMessage` and replacing older system messages; a list containing a system message may trim differently from a user/assistant-only scenario.
- The repository receives the windowed snapshot. Once `MessageWindowChatMemory` evicts older turns, querying the repository directly will **not necessarily** find them either.
- Never use `ChatMemory` as a complete audit record. If the product requires long-term history, maintain a parallel transcript/event log or use Session Memory with an event log.

In Spring AI branches with complete-turn trimming, a turn with multiple tool messages can leave **fewer** than `maxMessages` entries retained. For a specific 1.x/2.0.x release, check the exact trimming logic in that version's Javadoc/source. Never generalize exact counts from a simple example to all message structures.

## 9. Repository Writes Only vs. Actually Having a Memory Advisor

Run a control experiment: keep the same `ChatMemory`, yet create a `ChatClient` **with no Advisor registered** and call the model with the same user question.

```java
// Control example: uses the ChatModel injected by Spring Boot.
ChatClient withoutMemoryAdvisor = ChatClient.builder(chatModel).build();

String answer = withoutMemoryAdvisor.prompt()
        .user("What color code did I mention earlier?")
        .call()
        .content();
```

`ChatMemory` and the repository may still hold history from earlier calls, yet `withoutMemoryAdvisor` **does not automatically fetch that history**. The prompt sent to the model in the control call contains only what this call itself configured. For a rigorous test, compare the prompts of both clients using an observer Advisor or mock model instead of comparing reply text alone.

Another mistake is **attaching `MessageChatMemoryAdvisor` while also manually calling `chatMemory.add(...)` on each request**. Since the Advisor also saves the same turn, history can end up with duplicate messages. Pick one clear memory management mechanism: use the Advisor with `ChatClient`, or manage memory entirely yourself when calling `ChatModel` directly.

### Calling `ChatModel` Directly Requires Manual Handling

```java
ChatMemory memory = MessageWindowChatMemory.builder().build();
String id = "manual-001";

memory.add(id, new UserMessage("Color code is BLUE-77."));
ChatResponse first = chatModel.call(new Prompt(memory.get(id)));
memory.add(id, first.getResult().getOutput());

memory.add(id, new UserMessage("What is my color code?"));
ChatResponse second = chatModel.call(new Prompt(memory.get(id)));
memory.add(id, second.getResult().getOutput());
```

This snippet illustrates the responsibilities the Advisor handles for developers; the example assumes the model returns valid outputs. When using `ChatClient` with a memory Advisor, do not repeat these manual `add` calls.

## 10. Streaming and Post-Completion Verification

With `.stream()`, the application receives response chunks via `Flux` and can use the same memory Advisor:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Explain three ways to store conversation history.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
```

**Creating a `Flux` does not mean the request was sent or history was written.** The stream must be subscribed to and consumed. In the lab, wait for the consumer to drain the stream before checking `chatMemory.get(id)`. If the client closes the connection, the provider times out, or the stream errors, never assume the turn was saved completely.

In WebFlux applications, `doOnComplete`, `doOnError`, and `doFinally` can **observe** stream state, yet the side-effect ordering between the Advisor and downstream operators must be verified empirically. Notably, `doFinally` runs on `CANCEL` too, and early cancellation can leave different messages saved than a completed stream.

Never call `.block()` or `.collectList().block()` on a production event loop just to “wait for memory persistence”; that can stall streaming and add latency. When inspecting aggregated responses, Spring AI provides `ChatClientMessageAggregator` or version-appropriate observation hooks.

## 11. Tool Calling: Which Messages Will Appear?

In Spring AI 2.0, `ToolCallingAdvisor` drives the model → tool call → model loop. Default ordering is:

```text
MessageChatMemoryAdvisor: HIGHEST_PRECEDENCE + 200
ToolCallingAdvisor:       HIGHEST_PRECEDENCE + 300
```

Because a lower order runs earlier, the memory Advisor sits **outside** the tool loop. It typically reads history once before the loop and writes only the `UserMessage` and the **final `AssistantMessage`** after the loop. It does not automatically see or save intermediate tool-request `AssistantMessage` or `ToolResponseMessage` entries. This is normal behavior, not evidence of a broken repository.

When inspecting, you may observe:

| Item | Appears in History Under Default Config? | Explanation |
| --- | --- | --- |
| User asks about an order | Typically **yes** | This is the turn's initial user message. |
| Assistant generates a tool call | Typically **no** | Happens inside the tool loop inner to the memory Advisor. |
| Tool returns JSON result | Typically **no** | Outer memory Advisor does not observe intermediate messages. |
| Assistant phrases final answer | Typically **yes** | This is the reply the Advisor receives after the tool loop. |

If you need full tool transcripts on the 2.0.x branch, consider placing the Advisor order **inside** `ToolCallingAdvisor` and choosing a backend capable of persisting those message types (such as InMemory, Redis, or Neo4j in supported versions). Legacy JDBC/Cassandra/MongoDB Chat Memory APIs have limitations around tool messages. For new projects, Session Memory 2.1.0+ is designed to store tool event chains and apply turn-based windowing cleanly.

In this lab, verify a **USER/ASSISTANT text-only** conversation chain first. Only then expand to tool calling, so you avoid conflating two causes: an Advisor not seeing messages vs. a repository unable to persist them.

## 12. Multiple Users, Multiple Instances, and Concurrent Updates

A single `ChatClient` bean can serve multiple users as long as each `.prompt()` carries its own data and the Advisor receives the right `conversationId`. Yet `conversationId` is only a **memory key**, not proof of ownership.

- **Bind to user/tenant:** generate the conversation ID on the server or verify that a chosen public ID belongs to the authenticated user. Pass an authorization-checked internal memory key to the Advisor.
- **Never use a system-wide constant ID:** if all users share `"default"`, histories mingle even when `ChatClient` and the repository function properly.
- **Never store mutable fields in singletons:** a `currentConversationId` field on a singleton `@Service` will be overwritten by concurrent requests; pass the ID via local variables into the request spec.
- **Multiple instances:** each JVM's `InMemoryChatMemoryRepository` keeps private state that vanishes on restart. For multiple pods to read shared history, use a shared backend such as JDBC aligned with deployment needs.
- **Two concurrent turns on the same ID:** `MessageWindowChatMemory` may read a stale snapshot, append messages, and call `saveAll`. Two requests can overwrite each other's updates. A shared database does not turn the whole read–modify–write sequence into a single transaction; use per-conversation coordination or version checking.

Race example:

```text
T0: memory [U1, A1]
T1: Request R2 reads [U1, A1]
T2: Request R3 reads [U1, A1]
T3: R2 writes [U1, A1, U2, A2]
T4: R3 writes [U1, A1, U3, A3]
=> Turn R2 may be lost even though R2 returned successfully.
```

When writing tests, send two concurrent requests to **two distinct IDs** to prove context isolation, and then send two requests to the **same ID** to uncover races. Both scenarios test different properties.

## 13. Semantic Memory, Cost, and Privacy

`MessageChatMemoryAdvisor` restores history as a **list of role-bearing messages**; `VectorStoreChatMemoryAdvisor` restores relevant passages by **semantic similarity** and appends them into prompt instruction text. Both mechanisms can be combined, yet never treat vector search results as an exact, complete, or pre-authorized transcript.

| Aspect | Verification with `MessageChatMemoryAdvisor` | When Adding a Vector Store |
| --- | --- | --- |
| Restored data | Messages by `conversationId`, with roles and order | Embedding-similar passages, potentially from various timestamps. |
| Read evidence | `chatMemory.get(id)` + post-advisor prompt | Retrieval data/metadata, ACL filters, and post-retrieval prompt. |
| Write evidence | `repository.findByConversationId(id)` after turn | Verify whether documents/chunks were actually written to the vector index. |
| Capacity management | `maxMessages` and backend storage | Passage count, chunk size, tokens, and retention duration. |
| Risks | ID mixing, lost turns under concurrency | Cross-tenant leaks, approximate matches, stale outdated facts. |

**Cost:** when the Advisor loads history, the model receives more tokens. `maxMessages(6)` does not cap the prompt at a fixed token count; a single message containing long code or huge JSON can still cost thousands of tokens. Track `ChatResponse.getMetadata().getUsage()` when supported by the provider, alongside message counts and context length.

**Privacy:** history can contain personal data, corporate info, and sensitive tool outputs. Log only roles/counts for operations; use synthetic markers when testing text matching. Enforce ACLs on conversation read/write/delete, apply retention policies, and protect data across repositories, vector indexes, backups, and downstream systems.

**Reliability:** when an answer depends on authoritative business data such as order status or account balance, fetch from the source system with proper access control. Anything the model “remembers” from history may be outdated, incomplete, or affected by prompt injection.

## 14. Recommended Verification Matrix

| Test | Action | Expected Evidence |
| --- | --- | --- |
| First turn | Use a fresh ID, send one sentence | Before: empty. After: user/assistant present. |
| Second turn same ID | Ask for marker `BLUE-77` | Before: turn one exists; post-memory prompt contains historical messages; after: turn two added. |
| Third turn same ID | Ask a question depending on prior context | History loaded in right order; after turn, three pairs if not trimmed. |
| Fourth turn | Exceed `maxMessages(6)` | Window evicts older turns per policy; distinguish message count from tokens. |
| Different ID | Ask question without introducing marker | No history from first ID; no text leaked from other conversations. |
| Missing ID | Call client with memory Advisor but omit param | Configuration error, typically `IllegalArgumentException`. |
| Clear one ID | `chatMemory.clear(id)` | Only that ID's memory is empty; other IDs remain intact. |
| No Advisor registered | Call another client on the same model without memory Advisor | Prompt does not auto-load history even if repository holds data. |
| Restart in-memory | Stop and restart app | RAM repository loses data. |
| Persistent store | Restart while using shared JDBC repository | History persists if database, schema, and config are sound. |
| Tool calling | Call a tool then read memory | Default typically retains user/final assistant only, without intermediate tool transcript. |
| Cancelled streaming | Cancel `Flux` before completion | Observe actual state; do not assume a complete assistant message was saved. |
| Two requests same ID | Send concurrently | Detect duplicate turns, lost turns, or reordered turns; add coordination mechanism. |

When writing a lab report, each row should record `testCase`, synthetic `conversationId`, `beforeRoles`, `promptRoles`, `afterRoles`, `repositoryRoles`, `windowSize`, error/cancel status, and token count (if available). Never include real identifying data or print raw user transcripts.

### False Conclusions to Avoid

1. **“The model answered correctly, so memory definitely read accurately.”** It might have guessed, the question might have contained the answer, or a tool/RAG supplied it.
2. **“The repository has messages, so the Advisor definitely injected them into the prompt.”** Verify the Advisor chain and `conversationId`.
3. **“Having a `ChatMemory` bean means `ChatClient` automatically writes.”** Only true when the Advisor is attached or `add/get` is handled manually.
4. **“Memory has six messages, so it kept six turns.”** Six text messages typically equal only three user/assistant pairs.
5. **“Same conversation ID on two pods means shared history.”** False if each pod uses its own in-memory repository.
6. **“A tool was called but no TOOL message appears, so the DB is broken.”** The default Advisor may sit outside the tool loop.

## 15. Migration Path to Session Memory

In Spring AI 2.1.0+, instead of storing a directly mutable/trimmable message list in the repository, **Session Memory** writes events to a log and then builds a *view* for assembling prompts. This preserves full history in the session store while keeping windowing/compaction independent.

| Checkpoint | Chat Memory (Legacy API) | Session Memory (New API) |
| --- | --- | --- |
| Loading context | `MessageChatMemoryAdvisor` + `ChatMemory.get(id)` | `SessionMemoryAdvisor` fetches active view via `SessionService`. |
| Post-turn write | `ChatMemory.add(id, messages)` then save snapshot | `SessionService` appends conversation events. |
| Per-request ID | `ChatMemory.CONVERSATION_ID` | `SessionAdvisors.session(id)` or corresponding context key. |
| Window limit | `MessageWindowChatMemory.maxMessages(n)` | Event filtering/compaction along turn boundaries. |
| Post-turn inspection | `chatMemory.get(id)` and repository | `sessionService.getActiveMessages(id)` and session event log. |
| Durable storage | Corresponding in-memory/JDBC/NoSQL repository | In-memory or JDBC Session Repository with the new schema. |

When writing tests on the new API, keep the same three pieces of evidence: **pre-turn data**, **prompt constructed from the active view**, and **post-turn log/view**. `InMemorySessionRepository` likewise does not survive restarts; multi-instance setups require a persistent session backend. Switching starters from JDBC Chat Memory to JDBC Session **does not automatically migrate legacy history**.

## 16. Capstone Exercise

Build a programming learner chatbot with two `conversationId` values: `lab-java` and `lab-spring`. Give each ID three dedicated turns using synthetic markers such as `JAVA-101` and `SPRING-202` for verification.

1. Record a table of `beforeRoles` and `afterRoles` for every turn. Attach `PromptShapeAdvisor` and also record `promptRoles` right before the model.
2. Run a fourth turn on `lab-java` with `maxMessages(6)`; prove the oldest turn was trimmed and no longer appears in the repository snapshot.
3. Reset `lab-java`; verify `lab-spring` is untouched. Explain why these IDs still require authorization checks in real systems.
4. Omit `ChatMemory.CONVERSATION_ID` on one turn; verify the resulting error type. Do not fix it with a shared hardcoded ID.
5. Create a client without a memory Advisor to prove that having data in the repository does not mean the model receives history.
6. Extend with streaming or a small tool; explain differences between what the UI receives, what the Advisor observes, and what remains in the repository.

An exercise is considered **successfully verified** when conclusions rest on observed read/write states and prompt structures, rather than merely on the model's natural-language answers.

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, mandatory IDs, and migrating to Session Memory.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `getOrder()`, `CallAdvisorChain`, and modifying prompts inside Advisors.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient.Builder`, `defaultAdvisors`, `.prompt()`, `.call()`, `.stream()`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html#_memory_and_the_tool_loop): memory Advisor placement and which messages are persisted across a tool loop.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event logs, active views, session advisors, and JDBC storage.
