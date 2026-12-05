# Building Streaming Responses with Verified Memory Persistence

> **Chapter:** Capstone Practice  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Stack:** Java, Spring Boot, Spring AI, and Project Reactor  
> **Capstone Goal:** Build a Java learning assistant that streams partial responses via `ChatClient.stream()`, marking a conversation turn **successfully persisted** only after the answer stream completes, the write operation is verified, and the data can be read back accurately. Practice `ChatMemory`, `ChatMemoryRepository`, Memory Advisors, error/cancellation handling, `StepVerifier` testing, context bounds, access control, cost, and consistency.

## 1. Problem Statement: Fast Streaming Must Still Know Whether It Saved

The learner asks:

> "Analyze the difference between ChatMemory and ChatMemoryRepository, and give a Spring AI example."

The UI displays chunks of the answer incrementally. When the user moves on to the next question, the assistant must accurately recall the question and answer **that were successfully persisted**.

The catch: **seeing chunks in the browser does not mean the data is in memory**. The stream might fail, the learner might click Stop, the HTTP connection might drop, or the repository might reject the write because the conversation was deleted while the model was still running.

A solid application must distinguish two conditions:

- **Content emitted:** the browser received one or more chunks from the model.
- **Memory persistence verified:** the model stream completed, the write succeeded per the store contract, and critical data was read back/reconciled.

This capstone intentionally refuses to treat those two conditions as identical.

### 1.1. Required Outcomes

1. Read the history of the **exact conversation** before sending the prompt.
2. Produce a `Flux<String>` via `ChatClient.prompt().stream().content()`.
3. Emit chunks immediately as they arrive, without claiming the turn is already saved.
4. Buffer the answer within a memory cap, isolated per subscription.
5. Begin committing only after a real **upstream `onComplete`**.
6. Emit the `persisted` event only when both commit and readback succeed.
7. On `onError`, never save an incomplete answer as the final assistant message.
8. When the subscriber `cancel`s before upstream completion, never start the final commit.
9. When a conversation is deleted mid-stream, the stale writer must not resurrect data.
10. Verify authorization, revision, and idempotency before writing.
11. Include `StepVerifier` tests for complete, error, cancel, commit failure, and DELETE races.
12. Understand the limits of in-memory storage and how to replace it with a durable transactional store.
13. Never leak PII in logs, metrics, or confirmation event payloads.

### 1.2. Scope and Assumptions

Examples target Spring AI **2.1.x** and Project Reactor in Spring Boot, using Java supporting `record`, `sealed interface`, and text blocks. `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are kept for learning the module's material; they are marked **deprecated in Spring AI 2.1**, moving toward **Session Memory**.

We structure implementation at two tiers:

- **Practice tier:** single JVM, `InMemoryChatMemoryRepository`, a store with short per-conversation locking, and post-write readback. Does not guarantee survival across restarts or multi-instance runs.
- **Production tier:** durable catalog with owner/tenant, epoch, revision, transactions, append-only events, persistence-layer readback, and multi-store deletion workflows. This tier requires implementation and integration tests against a real database.

**Do not assume Spring AI automatically provides transactional save + readback or conversation ID security.** Those are application responsibilities.

## 2. Overall Architecture

~~~mermaid
flowchart TD
    UI["Browser / SSE client"]
    API["Streaming controller + authenticated actor"]
    SERVICE["VerifiedStreamingService"]
    CATALOG["Conversation catalog / owner / epoch / revision"]
    CLIENT["ChatClient without auto-writing Memory Advisor"]
    MODEL["ChatModel / Flux chunks"]
    STORE["VerifiedConversationMemory"]
    MEMORY["ChatMemory"]
    REPO[("ChatMemoryRepository")]
    UI -->|POST message| API
    API --> SERVICE
    SERVICE -->|begin: ACL + snapshot| CATALOG
    SERVICE -->|prompt + history| CLIENT
    CLIENT --> MODEL
    MODEL -->|text deltas| SERVICE
    SERVICE -->|delta events| API
    API --> UI
    SERVICE -->|only after upstream complete| STORE
    STORE -->|commit + readback| MEMORY
    MEMORY --> REPO
    STORE -->|verified receipt| SERVICE
    SERVICE -->|persisted event| API
~~~

### 2.1. Sequence of a Successful Turn

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Learner
    participant API as SSE API
    participant Service as StreamingService
    participant Store as Conversation Store
    participant Model as ChatClient / Model
    User->>API: POST C1 + turnId + question
    API->>Service: stream(actor, C1, turnId, question)
    Service->>Store: begin(actor,C1): history,epoch,revision
    Store-->>Service: ACTIVE Snapshot
    Service->>Model: stream(prompt + history)
    Model-->>Service: chunk A
    Service-->>API: delta A
    API-->>User: delta A
    Model-->>Service: chunk B
    Service-->>API: delta B
    API-->>User: delta B
    Model-->>Service: onComplete
    Service->>Store: commitComplete(expected epoch/rev, U+A)
    Store->>Store: Readback + verify
    Store-->>Service: CommitReceipt
    Service-->>API: persisted(turnId, revision)
    API-->>User: persisted
    Service-->>API: onComplete
~~~

**The `persisted` event is a sample application contract**, not an event auto-emitted by Spring AI. If the repository errors or readback data mismatches, never emit this event.

### 2.2. Four Branches That Must Be Tested

| Branch | What the Browser Sees | Final Commit? | API Contract |
| --- | --- | --- | --- |
| Model `onComplete`, save + readback pass | `delta` events, then `persisted` | **Yes** | Reports completion and persistence |
| Model `onError` mid-stream | Some `delta`s then error | **No** per policy | Never emits persisted |
| Subscriber `cancel` before complete | Some `delta`s then closed | **No** per policy | Never emits persisted |
| Model completes but DB/repository rejects | `delta`s, then write error | **No successful commit** | Reports failure; never emits persisted |

**Streaming limit:** chunks already sent cannot be recalled. Even if the commit fails, the user may have already read part of the text. If a product requires **zero content shown before saving**, buffer everything, commit, and only then send; that trades away real-time streaming UX.

## 3. Boundary Between Model Output and Verified Data

There are three kinds of data in this capstone:

| Kind | Source | Eligible as Completed History? |
| --- | --- | --- |
| `delta` | Text chunk from model | **Not yet**; display only |
| `completeAnswer` | Concatenated chunks after upstream complete | **Not yet** until write succeeds |
| `CommitReceipt` | Store persisted and verified via readback | **Yes**, within the store's guarantees |

Alongside them are `turnId` (idempotency key), `conversationId` (conversation key), `epoch` (fencing token), and `revision` (snapshot version). They do **not** replace owner/tenant authorization.

### 3.1. Never Have Two Places Writing Memory

A common misconfiguration is configuring `ChatClient` with an auto-saving `MessageChatMemoryAdvisor` while also having a custom service save again after `onComplete`:

~~~text
ChatClient MessageChatMemoryAdvisor -> auto add user/final assistant
VerifiedStreamingService           -> adds user/final assistant a second time

=> duplicate messages / bloated context cost / unclear commit ownership
~~~

In this lesson, `ChatClient` **has no auto-writing Memory Advisor attached**. The service loads history manually and the store is the sole writer. In systems using Session Memory or default Advisors, design a single clearly owned write path; do not bolt on verification policies expecting them to automatically block writes inside an Advisor.

### 3.2. Never Treat Memory Data as System Instructions

A partial reply or a memory entry can contain user- or tool-generated content. When loading `snapshot.history()` into ChatClient, preserve **exact USER/ASSISTANT/TOOL roles** and validate source/ACLs. Never convert tool results or RAG passages into `SystemMessage` just to make the model "remember better".

## 4. Project Setup

This lesson uses dependencies managed by a BOM compatible with your project's Spring Boot and Spring AI versions.

**Maven illustrative dependencies:**

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Choose the ChatModel starter matching your provider; it does not have to be OpenAI. If running only **unit tests** with a fake model, no API key or provider access is needed. Never put secrets in source code, committed YAML, or logs.

**Gradle equivalent:**

~~~groovy
implementation 'org.springframework.ai:spring-ai-starter-model-openai'
implementation 'org.springframework.boot:spring-boot-starter-webflux'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-actuator'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'io.projectreactor:reactor-test'
~~~

Starters/versions should be aligned via your real project's Spring AI and Spring Boot BOMs. Examples here focus on Java logic and testing, **not a pre-executed build on a target system**.

### 4.1. Minimal Model Configuration

~~~yaml
spring:
  ai:
    openai:
      chat:
        options:
          temperature: 0.2
  application:
    name: verified-streaming-memory
~~~

If using another provider, adjust the configuration namespace to match its starter. Never embed API keys directly in example files; manage them via environment variables or a secrets manager.

### 4.2. Suggested Package Structure

~~~text
example.streamingmemory
  ├── config/
  │   └── ChatConfiguration.java
  ├── domain/
  │   ├── Actor.java
  │   ├── ConversationSnapshot.java
  │   ├── CommitReceipt.java
  │   └── ChatStreamEvent.java
  ├── memory/
  │   ├── VerifiedConversationMemory.java
  │   └── InMemoryVerifiedConversationMemory.java
  ├── service/
  │   └── VerifiedStreamingService.java
  ├── web/
  │   └── StreamingController.java
  └── test/
      ├── VerifiedStreamingServiceTest.java
      ├── MemoryGatewayTest.java
      └── StreamingControllerTest.java
~~~

This is an **in-lesson class layout**, not files generated automatically. The capstone only requires implementing the necessary components, without forcing these exact package paths.

## 5. Defining Message History and Verification Results

The following `record` types are **application-defined types**, not Spring AI APIs.

### 5.1. Actor, Snapshot, and Receipt

~~~java
package example.streamingmemory.domain;

import java.util.List;

import org.springframework.ai.chat.messages.Message;

public record Actor(String tenantId, String userId) {
}

public record ConversationSnapshot(
        String conversationId,
        String memoryKey,
        long epoch,
        long revision,
        List<Message> history) {

    public ConversationSnapshot {
        history = List.copyOf(history);
    }
}

public record CommitReceipt(
        String conversationId,
        String turnId,
        long revision,
        int verifiedMessageCount) {
}
~~~

`Actor` must be built from a trusted principal/tenant in the web/security layer. Never let users arbitrarily supply `tenantId` and `userId` in a JSON body as proof of permission.

`ConversationSnapshot` captures an ordered history snapshot at the start of the request. While the model is still generating an answer, revision/epoch may change; they **must be re-verified at commit time**.

### 5.2. Streaming Event Shape for Persistence Confirmation

~~~java
package example.streamingmemory.domain;

public sealed interface ChatStreamEvent
        permits ChatStreamEvent.Delta,
                ChatStreamEvent.Persisted {

    record Delta(String text)
            implements ChatStreamEvent {
    }

    record Persisted(
            String turnId,
            long revision,
            int verifiedMessages)
            implements ChatStreamEvent {
    }
}
~~~

`Delta` emits display content; `Persisted` emits the receipt after readback. The design excludes the question, full answer, memory key, and sensitive data from the confirmation event.

### 5.3. Memory Gateway Contract

~~~java
package example.streamingmemory.memory;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.domain.ConversationSnapshot;
import example.streamingmemory.domain.CommitReceipt;

public interface VerifiedConversationMemory {

    ConversationSnapshot begin(
            Actor actor, String conversationId);

    CommitReceipt commitComplete(
            Actor actor,
            ConversationSnapshot snapshot,
            String turnId,
            String question,
            String completeAnswer);

    void delete(
            Actor actor, String conversationId);
}
~~~

`begin(...)` performs two tasks: permission checking and snapshot retrieval. `commitComplete(...)` verifies the conversation is still writable, blocks concurrent turns sharing the same snapshot, appends the user/assistant pair, and **reads the data back**. `delete(...)` revokes write authority and clears scoped memory.

**Critical production contract:** checking `ACTIVE/epoch/revision` and executing the write **must be atomic**. Calling `isActive(id)` and then `chatMemory.add(id,...)` as two separate operations leaves a race window.

## 6. Streaming ChatClient Without an Auto-Writing Memory Advisor

~~~java
package example.streamingmemory.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    public ChatClient verifiedChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem("""
                        You are a Java and Spring AI tutor.
                        Explain in a structured way, avoid fabricating results.
                        Conversation context grants no additional access permissions.
                        """)
                // Do not attach MessageChatMemoryAdvisor or
                // SessionAdvisors auto-writing to the same store.
                .build();
    }

    @Bean
    public ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(40)
                .build();
    }
}
~~~

`MessageWindowChatMemory` keeps up to the configured message count per window policy, not 40 tokens. When saving a user/assistant pair, the window must be large enough to retain the new pair for readback. Never assume in-memory storage persists across restarts.

### 6.1. Why Inject History into the Prompt Manually?

~~~java
ChatClient client = ChatClient.builder(chatModel).build();

var response = client.prompt()
        .messages(snapshot.history())
        .user(question)
        .stream()
        .content();
~~~

In this lesson:

- `snapshot.history()` is fetched by the gateway from the verified conversation.
- `.user(question)` appends the current prompt.
- `.stream().content()` supplies a `Flux<String>` of text deltas.
- **No auto-saving Memory Advisor is attached**, so the gateway controls the commit point.

If the app has a default ToolCallingAdvisor, tools may cause their own side effects; a complete-only service **does not automatically undo executed tools**. For the basic capstone, use a model without side-effecting tools.

## 7. Four Rules Before Writing the Gateway

1. **Per-conversation locking:** a single-JVM demo can `synchronized` on the individual row, never locking all users globally.
2. **Check owner/tenant on every call:** begin, commit, and delete all verify permissions.
3. **Epoch + revision:** an old stream from a deleted conversation or stale snapshot must not write over newer commits.
4. **Readback verifies the message pair:** after `ChatMemory.add`, read `ChatMemory.get` and verify the role/text of the final two messages.

Readback results are **not proof of durability across restarts** with an InMemory repository; they only verify data is readable in the current store at check time.

If readback fails after the store accepted a partial write, you cannot claim a rollback occurred. The gateway must flag the conversation as **needing repair** and never emit `Persisted` as if it succeeded.

### 7.1. Do Not Optimize by Writing Every Chunk

~~~java
// DO NOT DO THIS:
// modelFlux.doOnNext(chunk ->
//     chatMemory.add(id,
//         List.of(new AssistantMessage(chunk))));
~~~

Individual chunks are not complete `AssistantMessage`s. On stream error or cancellation, partial fragments remain in history, corrupting context and wasting tokens. This lesson will **save only one final assistant message** after upstream completion.

## 8. In-Memory Gateway: Writing and Reading Back the User/Assistant Pair

The implementation below suffices for single-JVM practice. Each conversation has its own `Row` holding state, owner, epoch, and revision. `begin`, `commitComplete`, and `delete` acquire a **brief lock on that row**; locks are **never** held while calling the LLM.

### 8.1. Definition and Initialization

~~~java
package example.streamingmemory.memory;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.domain.ConversationSnapshot;
import example.streamingmemory.domain.CommitReceipt;

public final class InMemoryVerifiedConversationMemory
        implements VerifiedConversationMemory {

    private final ChatMemory memory;
    private final ConcurrentMap<String, Row> rows =
            new ConcurrentHashMap<>();

    private enum State {
        ACTIVE, DELETING, DELETED, NEEDS_REPAIR
    }

    private static final class Row {
        final Actor owner;
        final String memoryKey;
        State state = State.ACTIVE;
        long epoch = 1;
        long revision = 0;
        final Map<String, CommitReceipt> committedByTurn =
                new HashMap<>();

        Row(Actor owner, String memoryKey) {
            this.owner = owner;
            this.memoryKey = memoryKey;
        }
    }

    public InMemoryVerifiedConversationMemory(
            ChatMemory memory) {
        this.memory = Objects.requireNonNull(memory);
    }

    public String create(Actor actor) {
        requireActor(actor);

        String id = UUID.randomUUID().toString();
        String key = "t:" + actor.tenantId() + ":c:" + id;

        rows.put(id, new Row(actor, key));
        return id;
    }

    private static void requireActor(Actor actor) {
        if (actor == null
                || actor.tenantId() == null
                || actor.tenantId().isBlank()
                || actor.userId() == null
                || actor.userId().isBlank()) {
            throw new IllegalArgumentException(
                    "Authenticated actor required");
        }
    }

    private Row requireOwned(
            Actor actor, String conversationId) {

        requireActor(actor);

        String normalized =
                UUID.fromString(conversationId).toString();
        Row row = rows.get(normalized);

        if (row == null || !row.owner.equals(actor)) {
            // Do not reveal whether the ID exists in another tenant.
            throw new NoSuchElementException(
                    "Conversation unavailable");
        }

        return row;
    }

    @Override
    public ConversationSnapshot begin(
            Actor actor, String conversationId) {

        Row row = requireOwned(actor, conversationId);

        synchronized (row) {
            requireActive(row);

            List<Message> history =
                    List.copyOf(memory.get(row.memoryKey));

            return new ConversationSnapshot(
                    conversationId,
                    row.memoryKey,
                    row.epoch,
                    row.revision,
                    history);
        }
    }

    private static void requireActive(Row row) {
        if (row.state != State.ACTIVE) {
            throw new IllegalStateException(
                    "Conversation is not writable");
        }
    }

    // commitComplete and delete in the next sections.
}
~~~

`rows` is a temporary in-RAM catalog. It loses all state and tombstones upon restart, so **never use this implementation in products needing durability or running multiple instances**.

`create()` generates a fresh UUID to avoid reusing deleted conversation IDs. `requireOwned` verifies both tenant and user; callers must pass an `Actor` from the authentication layer, never self-reported user strings.

### 8.2. Commit: Rejecting Stale Snapshots and Verifying Readback

Add the following methods **to the same `InMemoryVerifiedConversationMemory` class**:

~~~java
@Override
public CommitReceipt commitComplete(
        Actor actor,
        ConversationSnapshot snapshot,
        String turnId,
        String question,
        String completeAnswer) {

    if (turnId == null || turnId.isBlank()
            || question == null || question.isBlank()
            || completeAnswer == null
            || completeAnswer.isBlank()) {
        throw new IllegalArgumentException(
                "Turn must have nonempty id, question and answer");
    }

    Row row = requireOwned(actor, snapshot.conversationId());

    synchronized (row) {
        requireActive(row);

        if (!row.memoryKey.equals(snapshot.memoryKey())
                || row.epoch != snapshot.epoch()) {
            throw new IllegalStateException(
                    "Conversation generation changed");
        }

        if (row.committedByTurn.containsKey(turnId)) {
            // Do not return an old receipt for newly generated output;
            // the API layer must check idempotency before calling the model.
            throw new IllegalStateException(
                    "Turn has already been committed");
        }

        if (row.revision != snapshot.revision()) {
            throw new IllegalStateException(
                    "Stale conversation snapshot");
        }

        List<Message> pair = List.of(
                new UserMessage(question),
                new AssistantMessage(completeAnswer));

        // Only this writer writes to the store in the demo.
        try {
            memory.add(row.memoryKey, pair);

            List<Message> restored =
                    memory.get(row.memoryKey);

            if (!isVerifiedTail(
                    restored, question, completeAnswer)) {
                row.state = State.NEEDS_REPAIR;
                throw new IllegalStateException(
                        "Memory readback mismatch");
            }

            row.revision++;

            CommitReceipt receipt = new CommitReceipt(
                    snapshot.conversationId(),
                    turnId,
                    row.revision,
                    restored.size());

            row.committedByTurn.put(turnId, receipt);
            return receipt;
        }
        catch (RuntimeException e) {
            // Partial write may have occurred; do not report success.
            row.state = State.NEEDS_REPAIR;
            throw e;
        }
    }
}

private static boolean isVerifiedTail(
        List<Message> stored,
        String expectedQuestion,
        String expectedAnswer) {

    int n = stored.size();
    if (n < 2) {
        return false;
    }

    Message user = stored.get(n - 2);
    Message assistant = stored.get(n - 1);

    return user.getMessageType() == MessageType.USER
            && assistant.getMessageType()
                    == MessageType.ASSISTANT
            && expectedQuestion.equals(user.getText())
            && expectedAnswer.equals(assistant.getText());
}
~~~

Reading back the final two messages is a **demo-scoped write acceptance check**. It does not prove older history remained intact, does not verify full tool parts or media, and does not prove durability. The window must be large enough for the newly written message pair. `MessageWindowChatMemory` may evict older turns per policy, so never compare the entire list against a pre-write snapshot expecting size to always grow by exactly two.

**Why does `NEEDS_REPAIR` matter?** If `add` partially executes and readback fails, the code cannot prove rollback occurred. Blocking new turns prevents compounding writes onto uncertain history; production requires proper repair workflows and real transactions.

### 8.3. Delete: Blocking Stale Streams from Writing After Deletion

Add:

~~~java
@Override
public void delete(
        Actor actor, String conversationId) {

    Row row = requireOwned(actor, conversationId);

    synchronized (row) {
        if (row.state == State.DELETED) {
            return; // idempotent
        }

        if (row.state != State.DELETING) {
            row.state = State.DELETING;
            row.epoch++;
            row.revision++;
        }

        // This demo has only one ChatMemory store.
        // Production needs to purge other stores via separate workflows.
        memory.clear(row.memoryKey);

        if (!memory.get(row.memoryKey).isEmpty()) {
            throw new IllegalStateException(
                    "Memory clear verification failed");
        }

        row.state = State.DELETED;
    }
}
~~~

If `clear` fails, the row stays in `DELETING`, rejecting new writers. Calling delete again can resume cleanup. Once delete succeeds, the tombstone row stays in the map so **the old ID is never re-created**.

Within one JVM, `synchronized(row)` orders commit and delete:

- Commit wins first: delete clears the newly written pair as well.
- Delete wins first: commit sees non-`ACTIVE` state and is rejected.

Across multiple replicas, `synchronized` provides **zero protection** against workers in other processes; the production section covers DB fencing.

### 8.4. Registering the Gateway in Spring Boot

Add this Bean to `ChatConfiguration` from Section 6:

~~~java
@Bean
public InMemoryVerifiedConversationMemory verifiedMemory(
        ChatMemory memory) {

    return new InMemoryVerifiedConversationMemory(memory);
}
~~~

Never register multiple memory writer Beans while also attaching an auto-writing Advisor to the same conversation. All writes and deletes in the demo must flow through this gateway, or lock/epoch boundaries break down.

## 9. Streaming Service: Deltas First, Persisted Afterward

This is the main orchestrator of the capstone. `Flux.defer` creates a fresh snapshot and `StringBuilder` **per subscription**. Text chunks stream immediately as they arrive; readback/commit runs only after upstream `onComplete`.

~~~java
package example.streamingmemory.service;

import java.util.Objects;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.domain.CommitReceipt;
import example.streamingmemory.domain.ConversationSnapshot;
import example.streamingmemory.memory.VerifiedConversationMemory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public final class VerifiedStreamingService {

    private static final int MAX_ANSWER_CHARS = 40_000;

    private final ChatClient chatClient;
    private final VerifiedConversationMemory memory;

    public VerifiedStreamingService(
            @Qualifier("verifiedChatClient") ChatClient chatClient,
            VerifiedConversationMemory memory) {
        this.chatClient = Objects.requireNonNull(chatClient);
        this.memory = Objects.requireNonNull(memory);
    }

    public Flux<ChatStreamEvent> stream(
            Actor actor,
            String conversationId,
            String turnId,
            String question) {

        return Flux.defer(() -> {
            if (turnId == null || turnId.isBlank()
                    || question == null || question.isBlank()) {
                return Flux.error(
                        new IllegalArgumentException(
                                "Turn ID and question are required"));
            }

            // Check ACL/state and read history at subscribe time.
            ConversationSnapshot snapshot =
                    memory.begin(actor, conversationId);

            StringBuilder answer = new StringBuilder();

            Flux<ChatStreamEvent> deltas = chatClient.prompt()
                    .messages(snapshot.history())
                    .user(question)
                    .stream()
                    .content()
                    .map(chunk -> {
                        if (answer.length() + chunk.length()
                                > MAX_ANSWER_CHARS) {
                            throw new IllegalStateException(
                                    "Streaming answer exceeds limit");
                        }

                        answer.append(chunk);
                        return (ChatStreamEvent)
                                new ChatStreamEvent.Delta(chunk);
                    });

            Mono<ChatStreamEvent> persisted =
                    Mono.fromCallable(() -> {
                        CommitReceipt receipt =
                                memory.commitComplete(
                                        actor,
                                        snapshot,
                                        turnId,
                                        question,
                                        answer.toString());

                        return (ChatStreamEvent)
                                new ChatStreamEvent.Persisted(
                                        receipt.turnId(),
                                        receipt.revision(),
                                        receipt.verifiedMessageCount());
                    })
                    // In-memory demo memory is non-blocking; however,
                    // a production store may use blocking JDBC.
                    .subscribeOn(Schedulers.boundedElastic());

            // concatWith only subscribes to persisted when deltas
            // ends with onComplete. Prior onError / cancel
            // never reaches the commit step.
            return deltas.concatWith(persisted);
        });
    }
}
~~~

### 9.1. Why Is `concatWith` the Right Place for Commit?

~~~text
deltas:     --d1--d2--d3--onComplete
persisted:                    --commit/readback--receipt--onComplete
client:     --d1--d2--d3------------------persisted--onComplete

deltas:     --d1--d2--onError
persisted:  [not subscribed]
client:     --d1--d2--onError

deltas:     --d1--d2--cancel
persisted:  [not subscribed before upstream completes]
client:     --d1--d2--cancel
~~~

Wrapping `persisted` in `Mono.fromCallable(...)` ensures the commit runs **only upon subscription**, never eagerly when building the Flux. `subscribeOn(Schedulers.boundedElastic())` keeps synchronous JDBC operations off the event loop when switching to a production store.

**Warning about the cancel window:** if the model already completed and `persisted` already started its transaction, a cancel right afterward may not abort the in-flight DB commit. The app needs `turnId`, commit status lookup, and fencing. The guarantee here is **never starting a commit before stream completion**, not "cancel can roll back an already-started transaction".

### 9.2. Why Not Write Inside `doOnComplete`?

`doOnComplete(() -> memory.add(...))` is a side effect inside the Reactor lifecycle. If the write blocks or fails, error observation and retries are harder to compose. Using `concatWith(Mono.fromCallable(...))` models **commit as a fallible stage** that suppresses terminal completion if committing fails.

If the app prefers emitting a `failed` event rather than terminating the stream with `onError`, translate the error into a `failed` event **in the controller**, keeping the outcome distinct from success and never emitting `persisted`.

### 9.3. RAM Limits and Cancellation

`StringBuilder` buffers the full text for the final write. `MAX_ANSWER_CHARS` is a basic safeguard, not a context token limit. Once exceeded, the pipeline emits `onError` and skips final commit; upstream may receive cancellation depending on operators/provider. For multi-megabyte outputs, use a quota-enforced buffer/streaming sink rather than growing an unbounded `StringBuilder`.

Each subscription gets its own buffer thanks to `Flux.defer`. Never use a `static StringBuilder` or a shared map keyed by conversation ID where two streams could interleave writes.

## 10. HTTP SSE: Client Marks "Saved" Only Upon Receipt

A WebFlux route can emit `ServerSentEvent`s. Authentication details come from Spring Security authentication and are converted into `Actor` by an application component.

### 10.1. Request DTO and Identity Resolver

~~~java
package example.streamingmemory.web;

import example.streamingmemory.domain.Actor;
import org.springframework.security.core.Authentication;

// This is a business adapter; implement with verified JWT/session claims,
// never trust tenant from the JSON body.
public interface ActorResolver {
    Actor requireActor(Authentication authentication);
}

public record ChatQuestion(
        String turnId,
        String question) {
}
~~~

To use `Authentication`, the app needs Spring Security/WebFlux Security starters and matching auth config. **Never send `tenantId/userId` in the body and construct `Actor` from it**. The capstone does not mandate a specific login scheme.

### 10.2. Streaming Controller

~~~java
package example.streamingmemory.web;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.service.VerifiedStreamingService;

import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/conversations")
public class StreamingController {

    private final VerifiedStreamingService streaming;
    private final ActorResolver actorResolver;

    public StreamingController(
            VerifiedStreamingService streaming,
            ActorResolver actorResolver) {
        this.streaming = streaming;
        this.actorResolver = actorResolver;
    }

    @PostMapping(
            path = "/{conversationId}/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<ChatStreamEvent>> ask(
            @PathVariable String conversationId,
            @RequestBody Mono<ChatQuestion> request,
            Authentication authentication) {

        Actor actor =
                actorResolver.requireActor(authentication);

        return request.flatMapMany(body ->
                        streaming.stream(
                                actor,
                                conversationId,
                                body.turnId(),
                                body.question()))
                .map(event -> ServerSentEvent
                        .<ChatStreamEvent>builder(event)
                        .event(event instanceof ChatStreamEvent.Delta
                                ? "delta" : "persisted")
                        .build());
    }
}
~~~

When sending a POST for SSE streaming, browsers can use `fetch()` and read `ReadableStream`; native `EventSource` sends GET and does not support POST request bodies directly. Choose an appropriate client and do not assume universal `EventSource` compatibility.

**UI requirement:** render `delta` in a "generating/unconfirmed" state; only mark the message as recoverable once `persisted` arrives. If the connection drops after commit but before the browser receives the receipt, the UI must query status by `turnId` rather than re-running the turn and spending model tokens twice.

### 10.3. When the Model Errors After Sending Chunks

Once HTTP headers and a few SSE events have gone out, the server cannot turn the response into a standard HTTP 500 the way it can before sending a body. The client should treat stream errors/closes as "persistence unverified" and optionally call a status query API.

If you prefer emitting a `failed` event instead of abruptly closing the connection, extend `ChatStreamEvent` and add `onErrorResume` at the web layer with a safe error category. Never send stack traces, raw prompts, tool results, or internal details to the browser.

## 11. Three Terminal Signals to Distinguish Clearly

| Reactor Signal | `delta` Emitted? | `commitComplete` Called? | Client Outcome |
| --- | --- | --- | --- |
| Upstream `onComplete` | Yes or no | Yes, then succeeds or fails | `persisted` or `onError` |
| Upstream `onError` | Possibly | **No** | No `persisted` |
| `cancel` before upstream complete | Possibly | **No** | No `persisted` |
| `cancel` after commit started | Yes | May have run | Must query turn status |
| `delete` mid-stream | Possibly | Attempts commit but gets fenced | No `persisted` |
| Two requests same revision | Possibly | At most one commits per policy | Other turn receives conflict |

**Never use `Flux.take(1).verifyComplete()` to claim the model finished**: `take(1)` cancels upstream after the first chunk and signals complete downstream itself. A canceled stream is not a valid final assistant turn.

## 12. Test Setup: Fake ChatModel and Per-Test Isolated Memory

Use `reactor-test` and Mockito to control precisely when the model emits deltas, errors, or completes. Never use real API keys in unit tests.

### 12.1. ChatResponse Text Chunk Fixture

~~~java
package example.streamingmemory.test;

import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

public final class ChatResponseFixtures {

    private ChatResponseFixtures() {
    }

    public static ChatResponse chunk(String text) {
        return new ChatResponse(
                List.of(
                        new Generation(
                                new AssistantMessage(text))));
    }
}
~~~

This fixture only models text deltas. Real providers can emit `ChatResponse` with metadata, finish reasons, reasoning parts, or tool-call deltas. When business logic needs those, test `ChatClient.stream().chatResponse()` or `chatClientResponse()`, rather than flattening everything to `String`.

### 12.2. Store Initialization Test Harness

~~~java
package example.streamingmemory.test;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.memory.InMemoryVerifiedConversationMemory;

public final class MemoryTestFixtures {

    private MemoryTestFixtures() {
    }

    public static final Actor LEARNER =
            new Actor("tenant-demo", "student-1");

    public static ChatMemory memory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(40)
                .build();
    }

    public static InMemoryVerifiedConversationMemory gateway(
            ChatMemory memory) {
        return new InMemoryVerifiedConversationMemory(memory);
    }
}
~~~

Independent tests must each create their own `ChatMemory` and gateway; avoid sharing state via singleton Beans across tests where results could depend on execution order.

## 13. Success Test: Completed, Persisted, and Read Back Accurately

This test verifies both **event ordering** and the data inside ChatMemory after receiving the receipt.

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.memory.InMemoryVerifiedConversationMemory;
import example.streamingmemory.service.VerifiedStreamingService;

class VerifiedStreamingSuccessTest {

    @Test
    void emitsPersistedOnlyAfterCompleteAndReadback() {
        ChatMemory memory = MemoryTestFixtures.memory();
        InMemoryVerifiedConversationMemory gateway =
                MemoryTestFixtures.gateway(memory);

        String conversationId =
                gateway.create(MemoryTestFixtures.LEARNER);

        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(Flux.just(
                        ChatResponseFixtures.chunk("Conversation "),
                        ChatResponseFixtures.chunk("memory")));

        VerifiedStreamingService service =
                new VerifiedStreamingService(
                        ChatClient.builder(model).build(),
                        gateway);

        StepVerifier.create(
                        service.stream(
                                MemoryTestFixtures.LEARNER,
                                conversationId,
                                "turn-success-1",
                                "What is ChatMemory?"))
                .assertNext(event -> {
                    ChatStreamEvent.Delta delta =
                            assertInstanceOf(
                                    ChatStreamEvent.Delta.class,
                                    event);
                    assertEquals("Conversation ", delta.text());
                })
                .assertNext(event -> {
                    ChatStreamEvent.Delta delta =
                            assertInstanceOf(
                                    ChatStreamEvent.Delta.class,
                                    event);
                    assertEquals("memory",
                            delta.text());
                })
                .assertNext(event -> {
                    ChatStreamEvent.Persisted saved =
                            assertInstanceOf(
                                    ChatStreamEvent.Persisted.class,
                                    event);
                    assertEquals("turn-success-1",
                            saved.turnId());
                    assertEquals(1L, saved.revision());
                    assertEquals(2, saved.verifiedMessages());
                })
                .expectComplete()
                .verify(Duration.ofSeconds(3));

        var snapshot = gateway.begin(
                MemoryTestFixtures.LEARNER,
                conversationId);

        assertEquals(2, snapshot.history().size());
        assertEquals("What is ChatMemory?",
                snapshot.history().get(0).getText());
        assertEquals("Conversation memory",
                snapshot.history().get(1).getText());

        verify(model, times(1))
                .stream(any(Prompt.class));
    }
}
~~~

**Test scope:** the InMemory repository holds the data, has the exact user/assistant pair, and the service emits `Persisted` only after readback. The test does **not** prove multi-instance safety or durability across restarts.

### 13.1. Why Read Back After StepVerifier?

StepVerifier asserts `Flux` signals. Reading back `gateway.begin(...).history()` verifies **persistence state independently of stream events**. If an implementation accidentally emits `persisted` without saving data, this test catches it.

An even stronger test can use a fake repository recording `saveAll` events and `findByConversationId` timestamps to assert readback happened **before** emitting the receipt. That checks lifecycle ordering, not just final state.

### 13.2. Second-Turn History Must Include the First-Turn Pair

After a successful turn, the mock model can be called next with "Repeat the previous point". Use `ArgumentCaptor<Prompt>` to inspect messages the model receives:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

ArgumentCaptor<Prompt> promptCaptor =
        ArgumentCaptor.forClass(Prompt.class);

verify(model, atLeastOnce())
        .stream(promptCaptor.capture());

Prompt lastPrompt = promptCaptor.getValue();

assertTrue(lastPrompt.getInstructions().stream()
        .anyMatch(m ->
                "What is ChatMemory?".equals(m.getText())));
~~~

Note: this snippet only makes sense **after executing the second turn** in the same test. On a single call, the initial prompt does not yet contain a prior turn's question. Integration tests must distinguish history read **before** the chat turn from history written **after** the chat turn, avoiding checking at the wrong point.

## 14. Error Test: Do Not Persist Partial Answers

Simulate the model emitting one delta and then `onError`.

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.service.VerifiedStreamingService;

class VerifiedStreamingErrorTest {

    @Test
    void partialAnswerThenErrorDoesNotCommit() {
        var memory = MemoryTestFixtures.memory();
        var gateway = MemoryTestFixtures.gateway(memory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(Flux.concat(
                        Flux.just(ChatResponseFixtures
                                .chunk("Partial")),
                        Flux.error(
                                new IllegalStateException(
                                        "model unavailable"))));

        var service = new VerifiedStreamingService(
                ChatClient.builder(model).build(),
                gateway);

        StepVerifier.create(
                        service.stream(
                                MemoryTestFixtures.LEARNER,
                                id,
                                "turn-error-1",
                                "Give a ChatMemory example"))
                .assertNext(event ->
                        assertEquals("Partial",
                                assertInstanceOf(
                                        ChatStreamEvent.Delta.class,
                                        event).text()))
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && error.getMessage().contains(
                                "model unavailable"))
                .verify(Duration.ofSeconds(3));

        assertTrue(gateway.begin(
                MemoryTestFixtures.LEARNER, id)
                .history().isEmpty());
    }
}
~~~

No `Persisted` event is emitted because StepVerifier expects `onError` right after the first delta. With real providers, errors may be wrapped in different exception classes; integration tests should assert a stable **error category** rather than matching raw SDK message strings verbatim.

### 14.1. Why Not Use onErrorResume to Emit a Fake Success?

~~~java
// Do not use this fallback to claim persistence:
// upstream.onErrorResume(e ->
//     Flux.just(new ChatStreamEvent.Persisted(...)));
~~~

A fallback may display "Unable to answer right now", yet it must be a **failure or warning event**, never a receipt for a non-existent transaction.

If `ChatClient` has a custom Advisor auto-writing before `onErrorResume`, test persistence at that layer separately; this capstone removes auto-writers to prevent confusion.

## 15. Cancellation Test: Subscriber Stops, Model Flux Cancels, Memory Does Not Write

Create an upstream emitting one chunk and waiting indefinitely; then call `thenCancel()`. Using only `Flux.just(...)` can complete too early and fail to prove cancellation.

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.service.VerifiedStreamingService;

class VerifiedStreamingCancellationTest {

    @Test
    void cancelBeforeCompleteDoesNotSaveFinalAnswer() {

        var memory = MemoryTestFixtures.memory();
        var gateway = MemoryTestFixtures.gateway(memory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        AtomicBoolean modelCancelled =
                new AtomicBoolean(false);

        Flux<ChatResponse> source =
                Flux.concat(
                        Flux.just(
                                ChatResponseFixtures.chunk(
                                        "Explaining")),
                        Flux.<ChatResponse>never())
                        .doOnCancel(() ->
                                modelCancelled.set(true));

        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(source);

        var service = new VerifiedStreamingService(
                ChatClient.builder(model).build(),
                gateway);

        StepVerifier.create(
                        service.stream(
                                MemoryTestFixtures.LEARNER,
                                id,
                                "turn-cancel-1",
                                "Explain Memory Advisor"))
                .assertNext(event ->
                        assertEquals(
                                "Explaining",
                                assertInstanceOf(
                                        ChatStreamEvent.Delta.class,
                                        event).text()))
                .thenCancel()
                .verify(Duration.ofSeconds(3));

        assertTrue(modelCancelled.get());
        assertTrue(gateway.begin(
                MemoryTestFixtures.LEARNER, id)
                .history().isEmpty());
    }
}
~~~

The test proves **cancellation reaches the fake model publisher** and final memory is not written under the custom policy. It does **not** prove an HTTP provider stopped generating tokens, cannot recall chunks the UI already saw, and cannot roll back tool side effects that already ran.

### 15.1. Canceling Mid-Commit Means Something Different

If upstream already emitted `onComplete` and `Mono.fromCallable(commitComplete)` started running on `boundedElastic` when the user cancels:

- The subscriber may miss the receipt.
- The already-started database commit may still succeed.
- The user does not know whether the turn was saved.
- Blindly retrying with the same question may call the model a second time and produce duplicate writes.

Therefore production systems need a status query API by `turnId`, idempotency keys, and **a mode to await commit outcome verification** rather than treating client cancel as a rollback command.

## 16. Write Failure Test: Never Emit a Fake Persisted Event

There are at least two failure modes:

1. The store throws an exception before/during the write.
2. The store accepts data yet **readback mismatches**, so the outcome is rejected.

### 16.1. Mocking ChatMemory to Simulate Failed Readback

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;

import example.streamingmemory.memory.InMemoryVerifiedConversationMemory;

class MemoryReadbackFailureTest {

    @Test
    void refusesReceiptWhenRepositoryDoesNotReturnMessages() {
        ChatMemory fakeMemory = mock(ChatMemory.class);

        // Fake write has no effect; read always returns an empty list.
        when(fakeMemory.get(anyString()))
                .thenReturn(List.of());

        InMemoryVerifiedConversationMemory gateway =
                new InMemoryVerifiedConversationMemory(
                        fakeMemory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        var snapshot = gateway.begin(
                MemoryTestFixtures.LEARNER, id);

        assertThrows(IllegalStateException.class,
                () -> gateway.commitComplete(
                        MemoryTestFixtures.LEARNER,
                        snapshot,
                        "turn-readback-bad",
                        "Question",
                        "Answer"));

        // Because the gateway marks NEEDS_REPAIR, never
        // continue using this transcript as ACTIVE.
        assertThrows(IllegalStateException.class,
                () -> gateway.begin(
                        MemoryTestFixtures.LEARNER, id));
    }
}
~~~

In reality, `memory.add` may throw after partially updating the store. **Never treat "no receipt" as certainty that no write occurred**, especially during network timeouts or process crashes. Investigating transaction IDs and turn statuses may be necessary.

### 16.2. Testing Commit Failure Propagation to the Stream

Create a fake `VerifiedConversationMemory` that throws an exception inside `commitComplete`. `StepVerifier` must receive all `Delta`s followed by **`onError`**, never `Persisted`.

If wrapping exceptions into an SSE `failed` event in the controller, the corresponding test must assert receiving the `failed` event with a safe error code; never map it to `persisted` just to close the stream cleanly.

## 17. Testing Conversation Deletion Between Two Chunks and onComplete

A request started before a delete command may complete afterward. Without a **deletion fence**, it would write back data the user thought was deleted.

### 17.1. Deterministic Interleaving with Sinks.Many

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.service.VerifiedStreamingService;

class DeleteDuringStreamingTest {

    @Test
    void deletionBarrierRejectsLateMemoryWrite() {

        var memory = MemoryTestFixtures.memory();
        var gateway = MemoryTestFixtures.gateway(memory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        String memoryKey = gateway.begin(
                MemoryTestFixtures.LEARNER, id)
                .memoryKey();

        Sinks.Many<ChatResponse> source = Sinks.many()
                .unicast()
                .onBackpressureBuffer();

        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(source.asFlux());

        var service = new VerifiedStreamingService(
                ChatClient.builder(model).build(),
                gateway);

        StepVerifier.create(service.stream(
                        MemoryTestFixtures.LEARNER,
                        id,
                        "turn-deleted",
                        "Deleted question"))
                .then(() -> assertEquals(
                        Sinks.EmitResult.OK,
                        source.tryEmitNext(
                                ChatResponseFixtures.chunk(
                                        "Partial"))))
                .assertNext(event ->
                        assertInstanceOf(
                                ChatStreamEvent.Delta.class,
                                event))
                .then(() -> gateway.delete(
                        MemoryTestFixtures.LEARNER, id))
                .then(() -> assertEquals(
                        Sinks.EmitResult.OK,
                        source.tryEmitComplete()))
                .expectError(IllegalStateException.class)
                .verify(Duration.ofSeconds(3));

        assertTrue(memory.get(memoryKey).isEmpty());
        assertThrows(IllegalStateException.class,
                () -> gateway.begin(
                        MemoryTestFixtures.LEARNER, id));
    }
}
~~~

**This test is far better than waiting "a random few milliseconds"**: the stream is driven in exact order `chunk → DELETE → onComplete → commit reject`.

### 17.2. The Reverse Order Must Also Work

When a stream completes and commits **before** DELETE, and the user deletes C1 afterward, `memory.clear` must wipe the newly saved pair too. A test can:

1. Call the service with a fake model `Flux.just(...)` and receive `Persisted`.
2. Verify history has two messages.
3. Call `gateway.delete(actor, id)`.
4. Verify `memory.get(memoryKey)` is empty.
5. Disallow `gateway.begin(...)` from reopening the old ID.

### 17.3. Multi-Instance Deployments Cannot Rely on synchronized

In production, the streaming request may run on pod A while DELETE hits pod B. Java locks inside `InMemoryVerifiedConversationMemory` are not shared. You need a DB catalog with `ACTIVE/DELETING/DELETED`, epoch/revision, and transaction row-level checks right at commit time. The operations section builds the SQL pattern.

## 18. Stale Snapshot and Idempotency Tests

One request can start in parallel with another on the same conversation. If both read snapshot revision 0 and one writes first, the second must not silently overwrite history.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class StaleSnapshotTest {

    @Test
    void rejectsSecondCommitFromSameRevision() {

        var memory = MemoryTestFixtures.memory();
        var gateway = MemoryTestFixtures.gateway(memory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        var first = gateway.begin(
                MemoryTestFixtures.LEARNER, id);
        var second = gateway.begin(
                MemoryTestFixtures.LEARNER, id);

        gateway.commitComplete(
                MemoryTestFixtures.LEARNER, first,
                "turn-1", "Q1", "A1");

        assertThrows(IllegalStateException.class,
                () -> gateway.commitComplete(
                        MemoryTestFixtures.LEARNER, second,
                        "turn-2", "Q2", "A2"));

        assertEquals(2, gateway.begin(
                MemoryTestFixtures.LEARNER, id)
                .history().size());
    }
}
~~~

A `STALE_REVISION` error can be handled by asking the client to resubmit with updated history or via a serial queue, yet an answer generated from a stale snapshot must **never** be treated as valid against newer history.

### 18.1. Cross-Tenant Testing

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import example.streamingmemory.domain.Actor;

class CrossTenantAccessTest {

    @Test
    void anotherTenantCannotReadConversation() {
        var gateway = MemoryTestFixtures.gateway(
                MemoryTestFixtures.memory());

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        assertThrows(NoSuchElementException.class,
                () -> gateway.begin(
                        new Actor("other-tenant", "other-user"),
                        id));
    }
}
~~~

Even if another user knows the UUID, that is not authorization proof. Testing with a fake repository does not replace Spring Security integration tests, though it verifies the gateway's owner/tenant enforcement contract.

### 18.2. Retrying with the Same turnId

The demo gateway rejects saving the same `turnId` twice. However, **it detects duplicates only at commit time**, meaning the model may already spend tokens a second time before detection.

In production, `turnId` state should be managed **before calling the model**, for example:

~~~text
PENDING -> GENERATING -> COMMITTING -> COMMITTED
           |               |
           v               v
         FAILED       UNKNOWN / NEEDS_REPAIR

CANCELLED (only when provably not yet committed)
~~~

When the client retries:

- If `COMMITTED` and the actor still has access: return the saved receipt/answer per policy without calling the model again.
- If `GENERATING`: reattach to the stream if architecture supports it, or report in progress.
- If `COMMITTING/UNKNOWN`: query persisted data by idempotency key; never write duplicates.
- If `FAILED` before write: allow controlled retry.
- If conversation is `DELETING/DELETED`: reject; never recreate the ID.

**Never treat the client not receiving `persisted` as proof the DB did not commit.**

## 19. Upgrading to Durable Persistence: Transactions, Fencing, and Readback

The demo `InMemoryVerifiedConversationMemory` has per-row locking within one JVM, yet loses state on restart, cannot coordinate across nodes, and cannot join `ChatMemory.add` with a business catalog transaction.

For production deployment, switch to a **transactional storage-backed** `VerifiedConversationMemory`. Mandatory requirements:

- `begin` reads the snapshot scoped by owner/tenant and `ACTIVE` state.
- Never hold row locks/transactions while `ChatModel` generates responses.
- `commitComplete` verifies **state/epoch/revision at write time**, not before calling the model.
- Inserting the `USER/ASSISTANT` pair and updating revision/turn status execute in the **same transaction** when on the same database.
- Unique constraints on `turnId` and version prevent retry duplicates.
- Read back after commit to verify data actually returns from the persistence layer.
- If commit outcome is unknown due to connection loss, **query turn status before retrying**.
- Once DELETE wins, stale writers cannot write data back.

### 19.1. PostgreSQL Schema for a Business Store

~~~sql
CREATE TABLE app_conversation (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_user_id UUID NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    epoch BIGINT NOT NULL DEFAULT 1,
    revision BIGINT NOT NULL DEFAULT 0,
    next_sequence BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delete_requested_at TIMESTAMPTZ,
    CHECK (state IN (
        'ACTIVE', 'DELETING', 'DELETED', 'NEEDS_REPAIR')),
    CHECK (epoch > 0),
    CHECK (revision >= 0),
    CHECK (next_sequence > 0)
);

CREATE TABLE app_turn (
    tenant_id UUID NOT NULL,
    conversation_id UUID NOT NULL
        REFERENCES app_conversation(id),
    turn_id UUID NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    state VARCHAR(20) NOT NULL,
    expected_epoch BIGINT NOT NULL,
    committed_revision BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, conversation_id, turn_id),
    CHECK (state IN (
        'GENERATING', 'COMMITTING',
        'COMMITTED', 'FAILED', 'CANCELLED',
        'UNKNOWN'))
);

CREATE TABLE app_conversation_event (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    conversation_id UUID NOT NULL
        REFERENCES app_conversation(id),
    turn_id UUID NOT NULL,
    sequence_no BIGINT NOT NULL,
    role VARCHAR(16) NOT NULL,
    body_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, conversation_id, sequence_no),
    UNIQUE (tenant_id, conversation_id, turn_id, role),
    CHECK (role IN ('USER', 'ASSISTANT'))
);

CREATE INDEX idx_app_conversation_owner
    ON app_conversation(tenant_id, owner_user_id, state);

CREATE INDEX idx_app_event_history
    ON app_conversation_event(
        tenant_id, conversation_id, sequence_no);
~~~

This is a **custom schema for the text-only capstone**, not the default tables of `JdbcChatMemoryRepository` or `JdbcSessionRepository`. Unique `(conversation, turn, role)` makes sense only because a turn has at most one USER and one final ASSISTANT; **do not apply it** if storing multiple tool messages, multiple assistant events, or multi-modal parts per turn. For full tool history, an `event_id/sequence_no` design with flexible parts schemas fits better.

**`request_hash`** should be a controlled canonical request payload hash, never used to log or indirectly expose sensitive content. Tenant and ownership checks are mandatory in both queries and authorization.

### 19.2. Linearizable Commit Transaction

~~~sql
BEGIN;

SELECT state, epoch, revision, next_sequence
FROM app_conversation
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :user_id
FOR UPDATE;

-- The application MUST verify:
-- state == ACTIVE
-- epoch == expectedEpoch
-- revision == expectedRevision
-- turnId is not already COMMITTED with a different payload.
-- If invalid -> ROLLBACK and return conflict/deleted.

-- Only after verification, insert two events:
INSERT INTO app_conversation_event (
    event_id, tenant_id, conversation_id,
    turn_id, sequence_no, role, body_json
) VALUES (
    :user_event_id, :tenant_id, :conversation_id,
    :turn_id, :next_sequence, 'USER', :user_json
);

INSERT INTO app_conversation_event (
    event_id, tenant_id, conversation_id,
    turn_id, sequence_no, role, body_json
) VALUES (
    :assistant_event_id, :tenant_id, :conversation_id,
    :turn_id, :next_sequence_plus_one,
    'ASSISTANT', :assistant_json
);

UPDATE app_conversation
SET revision = revision + 1,
    next_sequence = next_sequence + 2
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :user_id;

UPDATE app_turn
SET state = 'COMMITTED',
    committed_revision = :expected_revision_plus_one
WHERE tenant_id = :tenant_id
  AND conversation_id = :conversation_id
  AND turn_id = :turn_id;

COMMIT;
~~~

This is **transactional pseudocode with illustrative SQL**, not a runnable standalone script: placeholders `:next_sequence_plus_one` and `:expected_revision_plus_one` must be computed inside the transaction; the app must verify affected row counts/turn status, and handle duplicate keys, deadlocks, and rollbacks. `app_turn` must be initialized/reserved before running the model.

Once the transaction commits, run a readback query **by `turnId` on a fresh released connection/transaction** to verify both events have expected roles, ordering, and text/hashes. A `SELECT` hitting an async replica can lag; use primary reads or proper read-your-writes consistency.

### 19.3. Short Transactions in Java

~~~java
// Persistence-layer pseudocode, not a built-in API
// of Spring AI or JdbcChatMemoryRepository.
public CommitReceipt guardedCommit(
        Actor actor,
        ConversationSnapshot snapshot,
        String turnId,
        String question,
        String answer) {

    CommitReceipt committed = transactionTemplate.execute(
            status -> {
                var row = conversationDao.lockOwnedRow(
                        actor, snapshot.conversationId());

                requireActiveEpochRevision(row, snapshot);

                // idempotency: check turn reservation
                // and request hash before inserting.
                return eventDao.insertPairAndAdvanceRevision(
                        row, turnId, question, answer);
            });

    // At this point the transaction has committed if no exception occurred.
    if (!eventDao.verifyTurnFromPrimary(
            actor, snapshot.conversationId(),
            turnId, question, answer)) {

        repairQueue.enqueue(
                actor, snapshot.conversationId(), turnId);

        // May have committed already! Never blindly retry insert.
        throw new VerificationPendingException(
                "Commit completed; readback not confirmed");
    }

    return committed;
}
~~~

`transactionTemplate`, `conversationDao`, `eventDao`, `repairQueue`, and `VerificationPendingException` are **application-built components**. The pseudocode clarifies transaction/readback boundaries; it cannot be pasted directly into Spring Boot without defining those dependencies.

**Never wrap all of `VerifiedStreamingService.stream()` in `@Transactional`**: model calls can take long and hold connections/locks, causing contention. Open transactions only when committing or transitioning deletion state.

### 19.4. If You Still Want to Use JdbcChatMemoryRepository

`JdbcChatMemoryRepository.saveAll(conversationId, messages)` has **replace-snapshot** semantics. Updating a catalog and calling `saveAll` on a separate connection introduces a TOCTOU window, and two concurrent requests can cause lost updates. Never assume two Beans with separate `@Transactional` boundaries share a single transaction.

If production requires full auditing and concurrency control, use an event store/session repository alongside a verified lifecycle layer. If continuing with legacy JDBC ChatMemory, add a fenced write adapter **inside the same transaction boundary** and test thoroughly across cancellation, restarts, and DELETE races.

## 20. Deleting a Conversation Mid-Stream

A request may read history and start the model at `epoch=8`. A delete wins, flips the catalog to `DELETING`, and bumps `epoch=9`. When the old request finishes, `commitComplete(expectedEpoch=8)` must be rejected.

### 20.1. Tombstone First, Purge Later

~~~mermaid
sequenceDiagram
    participant R as Stream R1
    participant DB as Conversation Catalog
    participant L as ChatModel
    participant D as DELETE API
    participant P as Purge Worker
    R->>DB: begin epoch=8, revision=12
    R->>L: model stream
    D->>DB: ACTIVE -> DELETING, epoch=9
    DB-->>D: Tombstone commit
    D-->>D: 202 Accepted (purge pending)
    L-->>R: onComplete
    R->>DB: commit(expected epoch=8)
    DB-->>R: REJECTED
    P->>DB: Delete memory/events/vectors/files
    P->>DB: DELETED if cleanup passes
~~~

Once DELETE accepts and commits the tombstone:

- Block new requests from starting.
- Block old requests from committing results.
- Block normal API history queries.
- Let a worker purge messages, vectors, caches, and attachments per store.
- Never reuse a deleted ID for a new conversation.

When deletion spans multiple stores, `202 Accepted` fits once writers are fenced and purging is queued. `204 No Content` is appropriate only once the API's guaranteed level of erasure has finished.

### 20.2. Why a Single isActive Check Is Insufficient

~~~java
// RACE CONDITION:
if (catalog.isActive(conversationId)) {
    // User could DELETE right here.
    chatMemory.add(conversationId, newMessages);
}
~~~

You need an atomic condition/lock at write time. Stream cancellation is only a supplementary resource-saving mechanism, **not** a durable deletion barrier.

### 20.3. Emitted Chunks Cannot Be Recalled

A `delta` may have reached the browser before the user clicked delete. The backend cannot erase text from the user's memory, cannot guarantee the model provider never saw the prompt, and cannot undo committed tool side effects.

What the capstone guarantees is **never confirming persistence** and blocking stale writers past the deletion barrier. Never promise "DELETE erases everything immediately" if vector indexes, files, or backups must follow retention policies.

## 21. Combining Memory Advisors and Session Memory Without Writing Twice

The capstone deliberately loads history manually so commit/readback placement stays explicit. In an existing app, however, you may already use:

~~~java
MessageChatMemoryAdvisor.builder(chatMemory)
        .build();
~~~

or `SessionAdvisors.builder(sessionService).build()` with tool loops. Those architectures manage their own save lifecycles; **never attach `VerifiedStreamingService` with a gateway writing the same messages again** without defining one primary writer.

### 21.1. Three Architectural Options

| Option | Best When | Verification Contract |
| --- | --- | --- |
| **Manual history + custom guarded store** (this lesson) | You want fine-grained control of each post-stream commit | Single writer, readback, epoch/revision, idempotency |
| **MessageChatMemoryAdvisor + repository adapter** | Legacy systems keeping the ChatMemory API | Every `saveAll` must be fenced and follow completion policy |
| **Session Memory / SessionAdvisors** | Need tool call/result logs, full parts, compaction | Guarded append/delete and per-session tests |

In Spring AI 2.1, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are deprecated; **Session Memory** is the new direction with an append-only event log and separate prompt view. Still, migrating does not automatically **fence stale writers**, replace ACLs, or make external committed side effects rollbackable.

### 21.2. Persisting Structured Tool Messages Differs from Text Answers

The sample service uses `stream().content()`, suited for assistant text. With tool calling:

- Models can emit partial `ToolCallPart`s containing no text.
- Tool results require `TOOL` role, ID, name, error state, parts, and metadata.
- `MessageChatMemoryAdvisor` sitting outside the tool loop typically records only USER/final assistant messages.
- Legacy `JdbcChatMemoryRepository` does not preserve full tool-call/tool-response transcripts.
- To replay full tool history across restarts, use Session Memory/event logs supporting parts or a dedicated store with an equivalent schema.

**Never concatenate tool-call fragments into text and save them as a final assistant message.** Verified-text streaming in this capstone is a foundation, not a replacement for tool-transcript persistence in action-heavy systems.

## 22. Semantic Memory with Vector Stores: A Separate Pipeline

When long-term recall of preferences or past knowledge is needed, you can use `VectorStoreChatMemoryAdvisor` or a pipeline extracting facts/summaries into `Document`s in a Vector Store. This does not mean a "ChatMemory saved receipt" confirms embeddings are indexed.

### 22.1. Two Kinds of Persistence Confirmation

~~~text
core memory:
  Commit user/assistant to ChatMemory/event store
  -> verified core persisted

semantic memory:
  Extract authorized memory fact
  -> embedding
  -> VectorStore.add
  -> verified index visibility per backend/policy
~~~

If indexing runs asynchronously, the `persisted` event in Section 9 confirms only **core memory** was saved and read back. Never claim vectors are also indexed. If the UI needs it, emit a separate `semantic_indexed` event or expose an ingestion job status endpoint.

### 22.2. Never Index After a Conversation Was Deleted

Suppose an embedding job starts before DELETE yet finishes after vectors were purged. The job must honor tombstones/epochs, idempotency, and reconciliation; otherwise deleted memories can **reappear** in semantic search.

A single `isActive()` check before `VectorStore.add` is not atomic with the add when spanning two stores. You need coordination: outbox/fencing at write boundaries, draining workers, re-verification, and cleaning late-arriving vectors. Never mark purge complete while stale workers can still publish.

### 22.3. Controlling Scope and Cost

With `tenantId`, `conversationId`, and `memoryScope` metadata, every vector query/delete must apply authorization filters. Never delete shared course RAG documents when deleting an individual conversation.

Embeddings and vector queries incur their own costs, alongside ChatModel tokens when retrieved memories enter the prompt. When tuning `topK`, chunk size, and retention, measure **quality and privacy** alongside cost, not just reduced vector counts.

## 23. Observing Streaming and Persistence Without Logging Private Data

A streaming system can fail at the **model**, **subscription**, **repository**, or **HTTP layer**. Monitoring only HTTP 200 miscounts streams that sent headers cleanly yet failed after the first chunk as successes.

### 23.1. Suggested Metrics

| Application Metric | Unit | Meaning |
| --- | --- | --- |
| `app.chat.stream.started` | count | Streaming attempts started |
| `app.chat.stream.delta` | count | Delta events emitted by service |
| `app.chat.stream.complete` | count | Streams ending with receipt |
| `app.chat.stream.error` | count | Failed streams |
| `app.chat.stream.cancel` | count | Canceled subscriptions |
| `app.chat.memory.commit.success` | count | Turns passing commit and readback |
| `app.chat.memory.commit.failure` | count | Transaction/verification errors |
| `app.chat.memory.readback.mismatch` | count | Readback data did not match expectation |
| `app.chat.memory.revision.conflict` | count | Two turns using stale snapshot |
| `app.chat.memory.deleted.write_rejected` | count | Late writes blocked by fence |
| `app.chat.stream.duration` | seconds | Time from subscribe to terminal signal |
| `app.chat.stream.time_to_first_delta` | seconds | Latency to first chunk |
| `app.chat.memory.persist.duration` | seconds | Commit + readback duration |
| `app.chat.memory.entries.active` | gauge | Active messages/vectors retained |
| `app.chat.cost.model.tokens` | tokens | Model usage when reported by provider |
| `app.chat.cost.vector.operations` | count | Embedding/query/index operations if any |

`app.*` names are **application-suggested**, not Spring AI default meters. Spring AI Observability/Micrometer also emits ChatClient/ChatModel/EmbeddingModel/VectorStore observations depending on implementation; combine those with capstone events without double-counting.

### 23.2. Recording Terminal Outcomes

You can instrument at the API or service layer:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public Flux<ChatStreamEvent> observedStream(
        Actor actor,
        String conversationId,
        String turnId,
        String question,
        MeterRegistry registry) {

    return stream(actor, conversationId, turnId, question)
            .doFinally(signal -> {
                String outcome = switch (signal) {
                    case ON_COMPLETE -> "complete";
                    case ON_ERROR -> "error";
                    case CANCEL -> "cancel";
                    default -> "other";
                };

                registry.counter(
                        "app.chat.stream.terminal",
                        "outcome", outcome,
                        "feature", "verified_memory")
                        .increment();
            });
}
~~~

This is an **illustrative method if placed inside `VerifiedStreamingService`** alongside `stream(...)` from Section 9. To distinguish `commit_failure` from `model_error`, add safe error classification at the appropriate stage rather than relying solely on `SignalType`.

Note that `doFinally` observes the terminal signal at that point in the chain, which upstream/downstream operators can transform. An outer `onErrorResume` converts an error into completion; record outcomes at the exact layer you intend to measure.

### 23.3. Never Put IDs or Content into Metric Labels

Avoid:

~~~java
// BAD: conversationId is a high-cardinality label,
// and may also be sensitive information.
registry.counter(
        "app.chat.stream.started",
        "conversationId", conversationId)
        .increment();
~~~

Use only low-cardinality labels like `feature`, `provider_tier`, `outcome`, and `operation`. Keep `turnId`/conversation IDs in access-controlled tracing, preferably masked/hashed per policy; never log raw prompts, responses, or tool arguments by default in production.

### 23.4. Accounting for Cost When Streams Error or Cancel

A stream canceled after the provider generated tokens may **still incur model charges**. A retry can trigger a second model invocation. With a Vector Store, embedding queries may complete before model streaming even begins.

Consequently, track at least three distinct denominators:

- **Streaming attempts:** number of requests initiated.
- **Persisted turns:** number of confirmed commit/readback turns.
- **Billable model/vector operations:** operations executed or billed by providers.

Never divide total bills solely by persisted turns assuming failed/canceled streams cost nothing.

## 24. Testing HTTP, SSE Events, and Disconnect Behavior

Unit tests on `VerifiedStreamingService` thoroughly verify `Delta` and `Persisted` emission. Real browsers, however, go through SSE codecs, gateways/reverse proxies, load balancers, and timeout layers.

### 24.1. JSON/SSE Tests with Delta and Persisted Events

With `WebTestClient`, build a test slice using the real controller with a fake model/store:

1. Stub an actor resolver returning a test-authenticated `Actor`.
2. Register a conversation and stub ChatModel with two chunks.
3. Send POST with body `{"turnId":"...","question":"..."}`.
4. Assert HTTP status 200 and `Content-Type: text/event-stream`.
5. Decode the response body using the configured codec.
6. Verify event order: **delta → delta → persisted**.
7. Verify `persisted` contains the right turn ID and revision, with no memory text.
8. Read back memory via the gateway, verifying the user/assistant pair.
9. Test a model error: body may truncate mid-stream; **no persisted event**.
10. Test client cancellation: verify the service receives cancellation and final memory is not committed.

`WebTestClient.bindToController(...)` tests Spring WebFlux serialization, yet does not replace testing through real proxies/load balancers. Keep HTTP serialization tests separate from Spring Security tests.

### 24.2. Canceling Requests in WebTestClient

A cancellation test should use an upstream with `Flux.never()` or `Sinks.Many`, plus `PublisherProbe`/`CountDownLatch` to confirm cancellation reaches the source:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

PublisherProbe<String> pending =
        PublisherProbe.of(Flux.<String>never());

Flux<String> upstream = Flux.concat(
        Flux.just("chunk-1"),
        pending.flux());

StepVerifier.create(upstream)
        .expectNext("chunk-1")
        .thenCancel()
        .verify(Duration.ofSeconds(3));

pending.assertWasSubscribed();
pending.assertWasCancelled();
~~~

This is only a **source-level Reactor test**. In `WebTestClient` integration tests, actually subscribe to the HTTP response body and cancel that subscription. Never use a plain Reactor Flux demo to claim proxies or providers received the cancel signal.

### 24.3. Preserving UX When the Receipt Never Reaches the Browser

Suppose the DB commit succeeded and the server emitted `persisted`, yet the connection dropped before the browser received the event. The UI can neither confirm it saved nor confirm it did not.

Proper design:

~~~text
POST /api/conversations/{id}/stream
  -> receives deltas...
  -> connection drops before persisted

GET /api/conversations/{id}/turns/{turnId}/status
  -> COMMITTED + revision: display as saved
  -> GENERATING/COMMITTING: wait in a controlled manner
  -> FAILED: allow retry per policy
  -> UNKNOWN: require reconciliation
  -> DELETED/NOT_FOUND: do not replay content
~~~

`GET status` is an **application endpoint you build yourself**. No built-in Spring AI method reconciles `turnId` across arbitrary ChatMemoryRepository implementations.

## 25. JDBC Integration Testing and Readback Quality

To promote the capstone from a single-JVM demo to durable persistence, test against a real database or compatible test backend:

### 25.1. Durability Test Matrix

| Scenario | Verification |
| --- | --- |
| Stream completes | Data committed; read back U/A pair by turn ID |
| App restarts | Reopening conversation still sees history |
| Two instances on same conversation | Revision/CAS rejects stale snapshot |
| DELETE mid-stream | Stale request fenced; no resurrected data |
| Commit succeeds, receipt lost on disconnect | GET turn status returns COMMITTED |
| Timeout during commit | No blind retry; inspect DB idempotency |
| Readback hits lagging replica | Do not misclassify as lost write; use primary/consistency |
| Two requests with same turnId | No duplicate writes/model charges outside policy |
| Memory window full | New pair intact; old turns trimmed on turn boundary |
| Another user knows UUID | Cannot read/write/delete |
| Purge conversation | Tombstone then purge; ID never reused |
| JDBC connection pool exhausted | API never emits persisted when write failed |
| DB deadlock/retriable error | Safe transaction retry without blindly re-calling model |
| Serialization error | Never silently drop roles/parts |
| Error/cancel mid-stream | No bogus final assistant message in event log |

### 25.2. Never Assume a SELECT Readback Checks Everything

Readback immediately after a transaction proves something fairly narrow: the expected data **was queryable at that moment** from the chosen reader. It does not automatically prove:

- Replication reached all regions.
- Policy-mandated backups finished.
- File attachments or vector embeddings were indexed.
- Tool side effects were audited.
- Earlier history wasn't lost to a lost update elsewhere.
- Access controls weren't bypassed on another query path.
- The LLM provider deleted prompts from its own systems.

To guarantee those properties, write dedicated tests and workflows rather than stretching the meaning of `CommitReceipt`.

### 25.3. Checking Token Context and Answer Quality

With `MessageWindowChatMemory.maxMessages(40)`, never assume the prompt only contains 40 tokens. A single long assistant message can hold thousands of tokens.

In real capstone operations:

1. Cap question bytes/characters and model output.
2. Budget tokens for system prompt, tools, history, user text, and output.
3. When history grows long, trim on complete turns without splitting tool call/result pairs.
4. If adding semantic memory, bound `topK` and measure actual context tokens.
5. Test answer quality after trimming history.
6. Set retention and delete derived data per consent.

## 26. Quick Troubleshooting of Common Failures

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| UI showed answer yet refresh loses it all | Streamed text only, never committed | Mark "saved" only upon `Persisted` |
| Data in DB yet UI missed persisted | Dropped connection after commit | Query `turnId` status; avoid blind retry |
| Stream finished yet memory is empty | Gateway/Advisor didn't write or verify failed | Check commit/readback and ownership |
| Test passes before model completes | Used `take(1).verifyComplete()` | Test upstream and terminal signals directly |
| Error after chunk yet final assistant exists | Saving every chunk | Commit only after `onComplete` |
| Cancel never triggers in test | Source completed before cancel | Use `Flux.never()`/PublisherProbe |
| No receipt on empty model output | `completeAnswer` rejected as blank | Design fallback or no-content state |
| Partial answer pollutes context | Writer saved partial to history | Separate partial UI display from final memory |
| Two turns overwrite each other | Two snapshots shared same revision | CAS or per-conversation queue |
| Deleted conversation regains messages | Stale writer wasn't fenced | Tombstone/epoch check at commit |
| Readback misses new pair | Window too small, store error, or write filtered | Check backend and window policy |
| Flaky CI test failures | `Thread.sleep`/scheduler races | Sinks, latches, StepVerifier timeouts |
| Single test calls model twice | Cold Flux subscribed twice | Single subscription per request |
| Persisted event appears before last chunk | Commit triggered prematurely | Use `concatWith` after upstream complete |
| Readback passes yet restart loses data | Using in-memory repository | Use durable store and test restarts |
| JdbcChatMemoryRepository loses updates | `saveAll` overwrites snapshot on parallel requests | Versioning + append transactions |
| ChatClient writes messages twice | Both Memory Advisor and manual gateway attached | Single writer only |
| User U2 sees U1 history | Missing ACL/tenant check | Validate before begin/retrieval |
| Tool keeps running after cancel | Side effect outside Reactor | Tool authorization and idempotency |
| Vectors still surface deleted memories | Unpurged or late reindex | Fencing and reconciliation |
| DB query blocks WebFlux event loop | Direct JDBC call on Reactor thread | Bounded elastic or reactive driver |
| Model output exceeds cap | Unbounded chunk accumulator | Cap bytes/chars and fail safely |
| Embedding query costs money despite cancel | Retrieval ran before streaming | Separate metrics and cost policies |

## 27. Comprehensive Capstone Exercise and Acceptance Criteria

**Product requirement:** A Java learning assistant with per-conversation memory; streams replies in real time, marks "Saved" only after verification; supports stopping, deletion, recovery, security, and observability.

### 27.1. Implementation Roadmap

1. Create a Spring Boot project with appropriate Spring AI, WebFlux, and test frameworks.
2. Configure `ChatMemory` with `InMemoryChatMemoryRepository` and a window large enough for at least one turn.
3. Configure `ChatClient` without an auto-writing Advisor for the custom path.
4. Define `Actor`, `ConversationSnapshot`, `CommitReceipt`, and `ChatStreamEvent`.
5. Implement `VerifiedConversationMemory` with version/epoch/owner checks.
6. In `commitComplete`, write **one final USER + ASSISTANT pair** and read back.
7. Build `VerifiedStreamingService` with `Flux.defer`, per-subscription `StringBuilder`, and `concatWith`.
8. Cap output length; emit `onError` if model or commit fails.
9. Build `StreamingController` emitting SSE `delta`/`persisted` events.
10. Enforce authentication/authorization before every operation.
11. Test complete: deltas, receipt, and accurate history.
12. Test error: possible deltas, zero receipt/final memory.
13. Test cancel: upstream sees cancel, no commit before completion.
14. Test readback failure: no receipt, conversation marked for repair.
15. Test DELETE race: commit blocked after tombstone.
16. Test concurrency: stale revision rejected.
17. Test cross-tenant: unauthorized user cannot read conversation.
18. Add turn status query endpoint and pre-model idempotency reservation for production.
19. Migrate to a durable transactional/event store, then test restarts and two instances.
20. If Vector Store is enabled, build a separate memory pipeline with scoped filters and deletion policies.
21. Measure error/cancel/persisted ratios, latency, token usage, and repair backlog.
22. Compile test evidence and remaining unresolved limits.

### 27.2. Acceptance Checklist

| Criterion | Mandatory | Evidence |
| --- | --- | --- |
| Real-time deltas emitted | Yes | StepVerifier delta ordering |
| Persisted only after upstream complete | Yes | Complete and error/cancel tests |
| Readback has exact U/A pair | Yes | Store tests + integration |
| No final memory on pre-complete error | Yes | Error test |
| No final memory on pre-complete cancel | Yes | Cancel test |
| No late write after DELETE | Yes | Sinks test + DB fencing |
| No lost updates between two turns | Yes | Revision/CAS test |
| No cross-tenant reads | Yes | Cross-tenant test |
| No dual writers on same ChatClient | Yes | Config review |
| Production idempotency/turn status | Yes in real deployment | Unique key + retry tests |
| Durable across restarts | Yes in real deployment | DB integration |
| Clear SSE ack semantics | Yes | HTTP contract test |
| Output/context caps | Yes | Limit/error tests |
| No private content in logs | Yes | Logging/metrics inspection |
| Scoped vector memory and purge | If using semantic memory | Index/deletion tests |
| Controlled tool side effects | If using tools | Idempotency/permission tests |

### 27.3. Capstone Evaluation Dimensions

- **Proper reactive lifecycle:** complete/error/cancel distinguished; zero false successes.
- **Proper memory contract:** data verified after writing; partials never saved as final.
- **Proper concurrency:** snapshots/versions/epochs and deletion races handled explicitly.
- **Proper security:** user/tenant authorized; no accidental ID sharing.
- **Proper operations:** restarts, retries, uncertain readbacks, metrics, and costs have clear procedures.
- **Proper scope:** distinguishes in-memory demo from integration-proven production architecture.

## 28. Self-Check Questions

**1. Why is receiving one chunk insufficient to mark a turn "saved"?**

Because chunks are still-generating content; the stream can `onError`/`cancel` or the store can fail afterward.

**2. When does `VerifiedStreamingService` begin committing?**

When upstream deltas emit `onComplete`; `concatWith` only then subscribes to `Mono.fromCallable(commitComplete)`.

**3. If the model stream errors after the first chunk, is a final assistant message saved?**

Not under the capstone policy. An attempt/partial event can be recorded separately if required by the product, yet never used as the final assistant message in prompts.

**4. Does canceling a subscription after a commit transaction started always prevent saving?**

No. The transaction may already commit; turn status/idempotency is needed to determine the actual outcome.

**5. What does readback with InMemoryChatMemoryRepository prove?**

It proves data can be read back from process memory at test time. It does not prove durability across restarts.

**6. Why does the gateway need both epoch and revision?**

Epoch blocks stale turns from writing after deletion/revocation; revision blocks two turns from writing over the same old snapshot.

**7. Why shouldn't MessageChatMemoryAdvisor write concurrently with the gateway?**

Two writers can create duplicate messages, bypass fencing, and break ordering/verified receipts.

**8. Why is `Flux.defer` necessary?**

So each subscription receives a fresh snapshot/buffer, avoiding sharing a mutable `StringBuilder` across turns or users.

**9. Does `take(1).verifyComplete()` prove the model completed?**

No. `take(1)` cancels upstream and emits downstream complete on its own.

**10. If the client saw the answer yet missed `persisted`, should it immediately retry the model?**

No. The commit may have succeeded while the ACK dropped; query `turnId` status first.

**11. Why not hold a DB lock for the entire duration of the ChatModel stream?**

Model/network calls can be slow, holding connections/locks and causing timeouts and contention. Use short transactions only for begin/commit/delete.

**12. When should you use Session Memory instead of legacy ChatMemory?**

When you need durable event logs, complete tool calls/results, per-turn prompt views/compaction, or new 2.1 APIs. Guards and authorization are still required.

**13. Does `persisted` mean the Vector Store has finished creating embeddings?**

Not under the capstone contract. It confirms core ChatMemory only; semantic indexing is a separate pipeline.

**14. Can someone who knows another person's conversation UUID read it?**

No. A UUID is just a key; every begin/commit/delete must verify owner/tenant from trusted authentication.

**15. Does stream cancellation guarantee the provider stops billing?**

No. The provider may have already processed tokens, embedding queries, or tool calls before receiving cancel.

**16. What should you do if readback fails to find the final two messages?**

Do not emit a receipt. Flag the state as needing repair/reconciliation and avoid blind insert retries since partial writes may have occurred.

**17. Should `ChatMemory.clear(id)` be your entire deletion workflow?**

Not when event logs, Vector Stores, files/caches, and active writers exist. You need tombstones, fencing, and scoped purges.

**18. How do you ensure an emitted answer is factually/business-accurate?**

A receipt verifies only **accurate data persistence**, not that model content is correct. Quality/RAG/tool outputs must be evaluated separately.

## 29. Summary and References

**The capstone is complete when the application distinguishes three milestones: text generated, stream completed, and data persisted/read back accurately.** In a stateful streaming system, receiving chunks alone is never enough to claim users can reliably continue the conversation.

Key principles:

1. `ChatClient.stream().content()` is solely a source of text deltas.
2. `Flux.defer` gives each subscription an isolated context.
3. `concatWith` defers persistence until upstream completion.
4. `CommitReceipt` is emitted only after the store verifies the data.
5. `onError` and pre-complete `cancel` never turn partials into final assistant messages.
6. Readback is bounded verification; in-memory stores provide no durability.
7. State/epoch/revision/idempotency and transactions must be designed for concurrent requests/nodes.
8. Memory Advisors and custom gateways must never silently write to the same history simultaneously.
9. Conversation deletion must fence late writers, not merely call `clear`.
10. Session Memory, Vector Stores, tool calling, and observability each carry their own workflows and contracts.

A verified implementation progression is **StepVerifier unit tests → fake ChatModel through ChatClient → memory readback → HTTP SSE → DB transactions/restarts → DELETE/concurrency → monitoring/retention**. Never mistake well-structured Markdown code for proof that it compiled or ran in production.

### Official Documentation

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient.stream().content()`, `chatResponse()`, and Advisor integration.
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatModel.stream(Prompt)`, `ChatResponse`, and model usage.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and 2.1 deprecated APIs.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, and lifecycles.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only session logs, views, and repositories.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): SessionAdvisors and streaming/session events.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, retrieval filters, and semantic memory.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient/ChatModel/Embedding/Vector observations, metrics, and security notes.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, `PublisherProbe`, virtual time, and complete/error/cancel signals.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Flux.defer`, `concatWith`, `doFinally`, backpressure, and scheduling.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and data handling.
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): HTTP streaming, SSE, and WebTestClient.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks, commit ordering, and deletes.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): snapshots, version conflicts, and concurrency.

**Scope note:** The in-memory version is for learning; durable stores, authorization adapters, idempotency status APIs, and real provider/backend integrations must be implemented, tested, and verified against your project's Spring AI BOM before production use.



