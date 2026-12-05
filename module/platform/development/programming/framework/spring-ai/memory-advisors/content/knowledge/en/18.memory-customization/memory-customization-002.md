# Building a ChatMemoryRepository for an Unsupported Storage System

> **Chapter:** Memory Customization  
> **Scope:** Spring AI Memory Advisors — implementing `ChatMemoryRepository` for a database, storage service, or internal system without an out-of-the-box adapter; integrating with `ChatMemory`, `MessageWindowChatMemory`, and Advisors on `ChatClient`. This lesson emphasizes read/write contract correctness, message serialization, conversation isolation, durability, cost, and consistency.

## Learning Objectives

Spring AI provides abstractions that let an application invoke models without caring whether chat data lives in RAM, a relational database, or another storage system. However, a project may need to store conversation history in an internal service, a custom document store, a policy-mandated corporate system, or a backend that lacks a built-in starter/implementation.

In that case, **customization does not mean just writing a `save(...)` method**. If you read in the wrong order, write in append mode when memory requires snapshot replacement, drop metadata, or share conversation IDs across tenants, `ChatClient` calls may appear to work on the surface while returning wrong context or leaking data.

After this lesson, you will be able to:

1. Distinguish the responsibilities of `ChatMemoryRepository` from `ChatMemory` policies and memory Advisor behavior.
2. Understand the four operations commonly found in the repository interface: `findByConversationId`, `saveAll`, `deleteByConversationId`, and `findConversationIds`.
3. Build an adapter following the **Spring AI interface → codec → store-specific client** architecture without coupling `ChatClient` logic to the storage provider.
4. Decide how to represent roles, text, metadata, tool calls, media references, and schema versions.
5. Implement **snapshot-replacement writes** per conversation instead of unconditional appends.
6. Write tests for readback, restarts, windows, concurrent writes, retries, deletion, authorization, and complex data.
7. Know when a custom adapter is worth building and when to use an officially supported repository or a separate transcript store.

**API Note:** examples target the Spring AI API family that uses `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, and `ChatMemory.CONVERSATION_ID`. Packages, method signatures, encoders, and bean names may vary across versions. Before compiling against a specific release, verify against its corresponding interfaces and starters. The `ConversationStorage` and `MessageCodec` interfaces in this lesson are **application-defined**, not built-in Spring AI APIs.

## 1. Typical Problem: An Enterprise Has Its Own Store

Suppose a coding-assistant application already has:

```text
ChatClient
  └── MessageChatMemoryAdvisor
        └── MessageWindowChatMemory
              └── InMemoryChatMemoryRepository
```

This setup is easy to start with, but when the application restarts, in-process memory history disappears. The enterprise wants to use an internal storage service hypothetically named the **Conversation Storage API**. The service provides operations to fetch a document by key, atomically replace a document, delete by key, and list keys for administration.

You do not need to rewrite `ChatClient` or build a memory Advisor from scratch. You can swap out the repository layer:

```mermaid
flowchart TD
    U["Question + conversationId"] --> C["ChatClient"]
    C <--> A["MessageChatMemoryAdvisor"]
    A <--> M["ChatMemory / MessageWindowChatMemory"]
    M <--> R["CustomChatMemoryRepository"]
    R <--> E["MessageCodec: Message ↔ StoredMessage"]
    R <--> S["ConversationStorage adapter"]
    S <--> X[("Storage system not yet supported by Spring AI")]
    C <--> L["ChatModel"]
```

Benefits of this separation:

- Model invocation and conversation logic continue using Spring AI abstractions.
- Switching backends only affects the repository, codec, and infrastructure client.
- Repository contract tests can run independently without calling a real LLM.
- Window policies, access control, and retention remain designed at their proper layers.

**Pitfall to avoid:** seeing an “append event” feature on the backend and assuming append maps directly to `saveAll(...)`. The memory API may pass **the entire set of messages to retain** to the repository for saving, not just the latest message.

## 2. Three Layers with Distinct Responsibilities

| Layer | Responsibility | What It Does Not Guarantee Automatically |
| --- | --- | --- |
| `ChatMemoryRepository` | Store, read, delete, and list message sets by conversation ID | Token truncation, history summarization, user authentication |
| `ChatMemory` | `add/get/clear` API and memory policy; e.g., message count window | A permanent full transcript |
| Memory Advisor | Inject history into prompts and update memory during `ChatClient` lifecycle | All tool calls or media being preserved intact |
| Application conversation registry | Owner, tenant, `ACTIVE/DELETING` status, retention period | Working automatically just by having a `conversationId` |
| Separate transcript / audit store | Full business history if needed, with retention and ACLs | Replacing memory directly without a context selection policy |

**Example:** `MessageWindowChatMemory.maxMessages(10)` lets memory decide to keep only the 10 most recent messages. The repository stores whatever message set memory sends. If the organization needs to retain transcripts for 3 years, design a separate transcript store with its own policy rather than relying on the memory repository as proof that old messages were never evicted.

### 2.1. How a Call Flows Through the Layers

```mermaid
sequenceDiagram
    participant App as Backend
    participant Advisor as Memory Advisor
    participant Memory as ChatMemory
    participant Repo as Custom Repository
    participant Store as Storage Service
    participant Model as ChatModel

    App->>App: Verify owner, conversation status
    App->>Advisor: Prompt + conversationId
    Advisor->>Memory: get(conversationId)
    Memory->>Repo: findByConversationId(id)
    Repo->>Store: Read document by ID
    Store-->>Repo: Serialized messages
    Repo-->>Memory: List<Message>
    Memory-->>Advisor: Policy-retained history
    Advisor->>Model: Prompt + history
    Model-->>Advisor: Assistant response
    Advisor->>Memory: add(id, messages) per implementation
    Memory->>Repo: saveAll(id, messages to retain)
    Repo->>Store: Replace snapshot
    Store-->>Repo: Commit succeeded
    Advisor-->>App: Result
```

The diagram illustrates a normal synchronous flow. Exact timing of when the Advisor saves user/assistant messages varies by version, and streaming/tool calling have their own lifecycles. Do not treat receiving an LLM response as proof that the repository has committed.

## 3. Preserving the ChatMemoryRepository Contract

In Spring AI versions supporting this abstraction, the repository interface typically defines four operations:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

// Signatures illustrating the contract of Spring AI versions with the corresponding API.
interface ChatMemoryRepositoryContract {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

`ChatMemoryRepositoryContract` above merely restates the signatures for study purposes; **when implementing, implement the real `ChatMemoryRepository` interface** from the dependency rather than creating a separate replacement interface.

| Method | Meaning | Design Rule |
| --- | --- | --- |
| `findByConversationId(id)` | Retrieve messages for one conversation | Return exact ID, exact order, exact message types; an unknown ID should return an empty list per verified contract |
| `saveAll(id, messages)` | Save the **current message set** for the ID | Replace the stored set, even when the new list is shorter than the old one |
| `deleteByConversationId(id)` | Delete memory for the ID | Delete strictly within scope and handle repeated calls safely |
| `findConversationIds()` | List IDs managed by the repository | May require internal indexing/pagination; never expose directly to regular users |

### 3.1. Why `saveAll` Must Not Become Append

Suppose a window memory retains only 4 messages:

```text
Call 1: saveAll(C1, [U1, A1])
Call 2: saveAll(C1, [U1, A1, U2, A2])
Call 3: saveAll(C1, [U2, A2, U3, A3])
```

If the backend **appends the entire list** on every call, the store after Call 3 may contain:

```text
[U1, A1,
 U1, A1, U2, A2,
 U2, A2, U3, A3]
```

The store now contains duplicates and still holds U1/A1 even though they are absent from the final snapshot. On the next turn when `findByConversationId` reads back, history is corrupted and the window fails to behave as expected.

**What to implement:** replace **the entire current set of one conversation** as atomically as the backend permits, never treating `saveAll` as “append delta.” If the backend only supports appending events, the adapter must materialize the snapshot per contract or choose another storage model.

### 3.2. Minimum Invariants

For a valid ID `C1`:

1. `findByConversationId("C1")` after `saveAll("C1", xs)` returns a message set equivalent to `xs` in the specified order.
2. A subsequent `saveAll("C1", ys)` replaces `xs` with `ys`, without accumulating.
3. Updating `C1` does not modify `C2`'s data.
4. `deleteByConversationId("C1")` does not delete `C2`.
5. Saved data remains readable after an application restart if the backend is designed for durability.
6. No partially written messages become readable if snapshot writing fails mid-way.
7. Unsupported serialization data must fail explicitly rather than silently dropping fields.

These invariants matter more than whether the adapter uses NoSQL, HTTP, object storage, or any particular client library.

## 4. Designing Storage Schemas Independent of Internal Java Classes

Never serialize every `Message` object directly via Java native serialization and treat that as a long-term data format. Framework classes can change, payloads can contain complex types, and uncontrolled deserialization poses security risks.

A conceptual schema per conversation:

```json
{
  "conversationId": "conv-42",
  "schemaVersion": 1,
  "revision": 7,
  "messages": [
    {
      "position": 0,
      "type": "USER",
      "text": "I am learning Spring AI.",
      "metadata": {}
    },
    {
      "position": 1,
      "type": "ASSISTANT",
      "text": "Let's start with ChatMemory.",
      "metadata": {}
    }
  ]
}
```

This is an **application-designed format**, not the official schema of any Spring AI repository.

### 4.1. Fields to Define Explicitly

| Field | Role | Risk If Omitted |
| --- | --- | --- |
| `conversationId` | Key selecting history | Mixing across conversations |
| `schemaVersion` | Interpret payload with matching codec version | Inability to read data after upgrades |
| `revision` | Track current snapshot version | Overwriting newer state with stale state |
| `position` | Message order inside the snapshot | User/assistant order may be scrambled |
| `type` | `USER`, `ASSISTANT`, `SYSTEM`, `TOOL`, etc. per support | Unable to reconstruct exact role |
| `text` | Text content | Loss of relevant prompt text |
| `metadata` | Important storable attributes | Loss of info, or accidental retention of sensitive data |
| `toolCalls/toolResponses` | Call ID links, tool names, results if supported | Loss of structure/tool chronology |
| `mediaRefs` | Media references and attributes | URLs/files may expire or lack permissions |

Not every system needs every field. However, a codec that does not support a message type must **reject it with an explanation** rather than silently stripping what it does not understand. If the product only handles text, you can start with a text-only codec for learning and extend it as needed.

### 4.2. Should Conversation ID Be the Physical Key?

You can store by an unpredictable internal ID and attach owner/tenant in an **authorization registry**. If multiple tenants share a backend, never let two tenants collide on the same physical key using an identical local ID code. Use globally unique IDs or server-verified tenant namespaces/partitions.

A memory storage backend **does not verify** that someone requesting `C1` is permitted to read `C1`. Conversation ID is a lookup key, not an authorization token. Authorization must run before `ChatMemory.get/add/clear` or before passing the ID into an Advisor.

## 5. Adapter Design Using Three Separated Contracts

Consider an implementation against a backend capable of atomically replacing one document by ID. Separate clearly:

1. `ConversationStorage`: backend-specific operations.
2. `MessageCodec`: conversion between Spring AI messages and storage payloads.
3. `CustomChatMemoryRepository`: implements the Spring AI contract and delegates to the two above.

### 5.1. Application Data Transfer Objects (DTOs)

```java
import java.util.List;

// Application-defined types, not Spring AI classes.
record StoredMessage(
    int position,
    int schemaVersion,
    String messageType,
    String payload
) {}

record StoredConversation(
    String conversationId,
    long revision,
    List<StoredMessage> messages
) {}
```

Here `payload` is modeled as a `String` for illustration; it can be versioned JSON or another backend-appropriate representation. **Never drop metadata/tools/media during conversion just because the example focuses on text.**

### 5.2. Backend Adapter

```java
import java.util.List;
import java.util.Optional;

// Application-defined API. Implementation calls the real storage service.
interface ConversationStorage {

    Optional<StoredConversation> load(String conversationId);

    // Replace the snapshot of ONE conversation, do not append.
    void replace(String conversationId, List<StoredMessage> messages);

    void delete(String conversationId);

    List<String> listConversationIds();
}
```

The `replace(...)` contract must be implemented atomically enough that a concurrent read never observes a half-written document. If the backend only supports adding/deleting individual records, use transactions, staging + pointer swaps, versioned snapshots, or an equivalent mechanism.

Placing the API behind an interface allows testing the repository with an in-memory fake store without connecting to the real backend. Still, a fake store **does not prove** durability, transactionality, or consistency on the production backend.

### 5.3. Custom Codec

```java
import org.springframework.ai.chat.messages.Message;

// Application-defined API.
interface MessageCodec {
    StoredMessage encode(int position, Message message);
    Message decode(StoredMessage stored);
}
```

This is where roles, text, metadata, tool messages, and media references are guaranteed to encode/decode per contract. Codecs must have standalone round-trip tests; never “serialize arbitrary Objects and guess the type on read.”

## 6. Implementing CustomChatMemoryRepository

The template below illustrates a Spring AI repository implementation. Package/method names reflect the corresponding API family; verify actual dependency interfaces during integration.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class CustomChatMemoryRepository
        implements ChatMemoryRepository {

    private final ConversationStorage storage;
    private final MessageCodec codec;

    public CustomChatMemoryRepository(
            ConversationStorage storage, MessageCodec codec) {
        this.storage = Objects.requireNonNull(storage);
        this.codec = Objects.requireNonNull(codec);
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        String id = requiredId(conversationId);

        return storage.load(id)
            .map(stored -> stored.messages().stream()
                .sorted(Comparator.comparingInt(StoredMessage::position))
                .map(codec::decode)
                .toList())
            .orElseGet(List::of);
    }

    @Override
    public void saveAll(String conversationId, List<Message> messages) {
        String id = requiredId(conversationId);
        Objects.requireNonNull(messages, "messages");

        List<StoredMessage> encoded = new ArrayList<>(messages.size());
        for (int i = 0; i < messages.size(); i++) {
            encoded.add(codec.encode(i,
                Objects.requireNonNull(messages.get(i), "message")));
        }

        // Instruct storage to replace the entire dataset for this ID.
        storage.replace(id, List.copyOf(encoded));
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        storage.delete(requiredId(conversationId));
    }

    @Override
    public List<String> findConversationIds() {
        return List.copyOf(storage.listConversationIds());
    }

    private static String requiredId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException(
                "conversationId must not be null or blank");
        }
        return id;
    }
}
```

### 6.1. Analyzing Key Sections

- **`requiredId(...)`:** rejects empty IDs; this is input validation, **not** owner/tenant verification.
- **`storage.load(id)`:** retrieves one snapshot for the exact ID; if absent, returns an empty list.
- **`sorted(position)`:** restores message order. In production, validate unique/contiguous positions rather than sorting and silently accepting corrupt data.
- **`codec.decode(...)`:** returns `Message` types with proper roles/metadata, not plain text only.
- **`storage.replace(...)`:** replaces the stored set; a shorter list must ensure excluded messages are no longer read back.
- **`findConversationIds()`:** can trigger costly scans if the backend lacks an index. Implement per contract, and never expose a system-wide listing endpoint to end users.

### 6.2. This Pattern Lacks a Complete Concurrency Solution

`ChatMemoryRepository.saveAll(id, messages)` does not take a standard `expectedRevision` parameter. If two requests both call `saveAll` from a stale snapshot, one write can overwrite the other even when `ConversationStorage.replace` itself is atomic.

In systems with concurrent requests on the same conversation, add **per-ID serialization**, service-layer coordination, appropriate locking/transactions, or an enhanced memory implementation with version management. Never claim optimistic concurrency merely because the DTO stores a `revision` field.

### 6.3. Consider Snapshot Size

Because every `saveAll` replaces the whole document, the backend may retransmit many bytes. For small memory windows this is usually an acceptable trade-off; for histories spanning thousands of messages, latency, document size, API limits, and write amplification can become problematic.

Measure serialized snapshot size, write frequency per turn, p95/p99 latency, and cost. If long transcripts are needed, store them separately as an ID-keyed append-only/event log with proper retention, rather than silently altering the `saveAll` contract of the memory repository.

## 7. Codec: Explicit Support Over Silent Data Loss

To illustrate, we can write a codec that **accepts only plain text messages without metadata**. This approach is intentionally limited: good for initial tests, **not** supporting media, tool calls, custom metadata, or all fields of modern messages.

### 7.1. Example Text-Only Codec with Guardrails

```java
import java.util.Objects;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class TextOnlyMessageCodec implements MessageCodec {

    @Override
    public StoredMessage encode(int position, Message message) {
        Objects.requireNonNull(message, "message");

        if (message.getMetadata() != null
                && !message.getMetadata().isEmpty()) {
            throw new UnsupportedOperationException(
                "Text-only codec does not support metadata");
        }

        if (message instanceof UserMessage user) {
            if (user.getMedia() != null && !user.getMedia().isEmpty()) {
                throw new UnsupportedOperationException(
                    "Text-only codec does not support media");
            }
            return new StoredMessage(position, 1, "USER",
                Objects.requireNonNull(user.getText()));
        }

        if (message instanceof AssistantMessage assistant) {
            if (assistant.getToolCalls() != null
                    && !assistant.getToolCalls().isEmpty()) {
                throw new UnsupportedOperationException(
                    "Text-only codec does not support tool calls");
            }
            return new StoredMessage(position, 1, "ASSISTANT",
                Objects.requireNonNull(assistant.getText()));
        }

        throw new UnsupportedOperationException(
            "Unsupported message type: " + message.getMessageType());
    }

    @Override
    public Message decode(StoredMessage stored) {
        if (stored.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema version: " + stored.schemaVersion());
        }

        return switch (stored.messageType()) {
            case "USER" -> new UserMessage(stored.payload());
            case "ASSISTANT" -> new AssistantMessage(stored.payload());
            default -> throw new IllegalArgumentException(
                "Unsupported message type: " + stored.messageType());
        };
    }
}
```

**Important warning:** this codec is **deliberately restricted**. If a Spring AI version attaches default metadata or introduces other message structures, this codec may reject those messages; verify with tests beforehand. Even so, failing loudly is far better than reporting save success while losing metadata/tools/media.

Do not use this codec in applications involving images, audio, tool calling, or metadata preservation. For real applications, build an explicit schema codec for each supported message type and run round-trip tests before/after upgrades.

### 7.2. Production Codec Strategy

A complete codec should:

1. Explicitly distinguish `USER`, `ASSISTANT`, `SYSTEM`, `TOOL`, and types supported by the active version.
2. Preserve text, permitted metadata, roles, ordering, and required tool call/result structures.
3. For media, store stable references and relevant metadata; never treat temporary paths or closed streams as durable payloads.
4. Maintain an explicit `schemaVersion`, legacy conversion tables, and compatibility tests.
5. Never deserialize arbitrary objects from untrusted data via unsafe polymorphic type expansion.
6. Enforce payload size, MIME, JSON nesting depth, character, and input-type bounds.
7. Reject unrecoverable payloads rather than mutating them into another role/text.

With JSON, you can use Jackson alongside schema-defined DTOs and an allowlist of permitted message types. Never enable broad polymorphic default typing that instantiates arbitrary Java classes from untrusted payloads.

## 8. Fake Store for Contract Testing Before Wiring the Real Backend

To test the implementation without running a storage service, create an in-memory fake store:

```java
import java.util.List;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

// For unit test / demo use only.
final class FakeConversationStorage implements ConversationStorage {

    private final ConcurrentMap<String, StoredConversation> values =
        new ConcurrentHashMap<>();

    @Override
    public Optional<StoredConversation> load(String id) {
        return Optional.ofNullable(values.get(id));
    }

    @Override
    public void replace(String id, List<StoredMessage> messages) {
        values.compute(id, (key, previous) -> {
            long nextRevision =
                previous == null ? 1 : previous.revision() + 1;
            return new StoredConversation(
                id, nextRevision, List.copyOf(messages));
        });
    }

    @Override
    public void delete(String id) {
        values.remove(id);
    }

    @Override
    public List<String> listConversationIds() {
        return List.copyOf(values.keySet());
    }
}
```

This fake store supports keyed snapshot replacement and serves as a fast test harness. However, it has limitations:

- Data disappears when the application stops.
- It does not prove the real backend offers the same atomic replace/transactional guarantees.
- It provides no authorization, encryption, TTL, or backups.
- Incrementing `revision` does not prevent two requests using a stale snapshot from overwriting each other.
- `findConversationIds()` order is not guaranteed because it uses a map.

When swapping in the real client, keep the same contract test suite and add integration tests. Never swap the class name and assume persistence meets requirements.

### 8.1. Example: Verifying Replace Semantics, Not Append

```java
import java.util.List;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ConversationStorage store = new FakeConversationStorage();
MessageCodec codec = new TextOnlyMessageCodec();
ChatMemoryRepository repo = new CustomChatMemoryRepository(store, codec);

repo.saveAll("C1", List.of(
    new UserMessage("U1"),
    new AssistantMessage("A1")
));

List<Message> first = repo.findByConversationId("C1");
// Expected: [U1, A1] with exact roles and order.

repo.saveAll("C1", List.of(new UserMessage("U2")));

List<Message> second = repo.findByConversationId("C1");
// Expected: only [U2], NOT [U1, A1, U2].

repo.deleteByConversationId("C1");
// Expected: repo.findByConversationId("C1").isEmpty() == true
```

This illustrates the concept in Java; for automated verification, place it in JUnit and assert exact message count, roles, and text. If the codec rejects version-added default metadata, update the codec or construct suitable test fixtures **after confirming which fields must be preserved**, rather than disabling checks to hide failures.

## 9. Wiring the Custom Repository into Spring Boot and ChatClient

Once the backend adapter is implemented, expose a `ChatMemoryRepository` bean for memory to use:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CustomMemoryConfiguration {

    @Bean
    ChatMemoryRepository customChatMemoryRepository(
            ConversationStorage storage,
            MessageCodec codec) {
        return new CustomChatMemoryRepository(storage, codec);
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

The `ConversationStorage` and `MessageCodec` beans are **application-supplied**. A text-only demo might register `FakeConversationStorage` and `TextOnlyMessageCodec`, whereas production swaps `ConversationStorage` for the real storage client and a codec supporting all required data.

**Auto-configuration note:** if a Spring AI starter already registers another repository bean, resolve bean selection unambiguously (exclude unneeded auto-config, bean conditions, `@Qualifier`, or equivalent configuration). Never let `ChatMemory` silently fall back to an in-memory RAM repository while you believe it uses your new adapter.

### 9.1. Calling ChatClient with a Conversation ID

```java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
    .user("Please explain MessageWindowChatMemory.")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

With a memory Advisor, `conversationId` selects the history for this call. It must be issued/protected by the backend. Never share a single default ID across users, and never let a client supply someone else's ID to read it.

### 9.2. Only One Writer Per Turn

When using `MessageChatMemoryAdvisor`, avoid:

```java
// DUPLICATION RISK: service manually writes the same turn already managed by the Advisor.
chatMemory.add(conversationId, List.of(
    new UserMessage(question)));

String answer = advisedClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(
    new AssistantMessage(answer)));
```

If you write manually while the Advisor also writes, messages duplicate in history and fill the window prematurely. Similarly, do not manually call `.messages(chatMemory.get(id))` on a client that already attaches a memory Advisor, as that can inject history into the prompt twice.

## 10. Concurrency Control: The Hardest Part of a Custom Adapter

Consider two calls targeting the same `conversationId = C1`:

```text
T1: find(C1) -> [U1, A1]
T2: find(C1) -> [U1, A1]

T1: computes response A2 for U2
T2: computes response A3 for U3, unaware of U2/A2

T1: saveAll(C1, [U1, A1, U2, A2])
T2: saveAll(C1, [U1, A1, U3, A3])

Ultimately C1 may lose U2/A2.
```

`ConversationStorage.replace(...)` may guarantee each snapshot replacement is **atomic**, yet the multi-step read–modify–write sequence remains vulnerable to lost updates. This is why “atomic” cannot be used loosely.

### 10.1. Solution Approaches

| Approach | Mechanism | Limitation |
| --- | --- | --- |
| One active turn per conversation | Per-conversation gate/queue in service | Needs multi-instance support when scaling horizontally |
| Optimistic locking | Store `revision`; compare-and-set on write | `saveAll` interface lacks expected version; requires coordination change |
| Backend transaction/lock | Execute read-modify-write under a suitable lock | Cannot hold a DB lock for the duration of an LLM call |
| Sequenced event log | Write events once by `turnId`, then materialize snapshot | Increases complexity and still must obey repository contract |
| Safe retry after conflict | Reload fresh state and decide next action | Must not blindly re-run tools/models with side effects |

**Pragmatic design:** for linear histories, it is often easiest to start with **one in-flight turn per conversation** at the orchestration layer, then add multi-instance coordination when needed. A `synchronized` block in the repository bean is insufficient across multiple processes and cannot prevent two model invocations from running in parallel on stale history.

### 10.2. Deleting a Conversation While a Model Call Is Running

A failure sequence:

```text
T1: Advisor reads C1 and invokes the model.
T2: User requests deletion of C1 -> status DELETING.
T2: repository.deleteByConversationId(C1) succeeds.
T1: Model completes and Advisor calls saveAll(C1, ...).
=> C1 may reappear.
```

The backend must block writes once status is `DELETING/DELETED`, or drain/cancel in-flight requests before completing deletion. This may require tombstones, versioning/fencing tokens, or application-level transaction coordination. Never check ACLs only at request entry and allow unconditional writes seconds later.

## 11. Durable Storage, Failures, and Retries

An adapter bridging a new backend must distinguish **request accepted** from **data committed**:

- External APIs may accept writes asynchronously and acknowledge before indexing completes.
- A service may time out after the write actually succeeded.
- Network drops can leave the client unsure whether the snapshot replacement committed.
- Serialization errors must fail **before** writing half a message set.
- Writing successfully and reading immediately may miss updates on eventually consistent backends.

### 11.1. Report Errors Whenever Results Cannot Be Guaranteed

`saveAll(...)` returns `void` in the interface, which does not mean swallowing exceptions is allowed. When a backend write fails, the adapter must surface a clear error so the caller can decide on retry/compensation, instead of logging and pretending success.

Never turn a store error into “no history” by returning `List.of()` on every exception in `findByConversationId(...)`. Doing so causes the model to answer without context, leading to wrong behavior or hard-to-diagnose cross-context leaks.

### 11.2. Save Idempotency

Re-running a snapshot replacement with the same payload is safer to retry than append, yet business logic does not automatically become exactly-once. An HTTP retry can execute the model/tool twice and produce different messages for the same turn.

When precision is required, use a `turnId`/request ID, committed-turn status, and deduplication per business key. Tools with side effects must enforce idempotency on their own target systems.

### 11.3. Backup/Restore and Schema Migration

A durable storage system is only trustworthy with a verified recovery strategy:

1. Back up snapshots and encrypted data per policy.
2. Perform test restores into an isolated environment.
3. Read back messages written by older codec/schema versions.
4. Verify roles, metadata, ordering, conversation IDs, and required content.
5. Test mixed deployments where new code reads legacy data.
6. Never resurrect user-deleted messages from backups in violation of retention or tombstones.

Privacy and deletion requirements apply during data transfers and migrations as well; a technical backup does not grant permission to retain data indefinitely.

## 12. Authorization and Security for a Custom Repository

`ChatMemoryRepository` is a storage abstraction, **not an authorization service**. The `findByConversationId(id)` interface takes only an ID and carries no trusted principal/tenant. Therefore the application must enforce:

1. **Conversation registry:** owner/tenant, read/write eligibility status, expiration, and deletion rights.
2. **Backend authorization:** verify before querying `ChatMemory` or passing an ID to a memory Advisor.
3. **Storage isolation:** guarantee keys and namespaces cannot collide across tenants; use appropriate credentials/partitions.
4. **Encryption:** encrypt data in transit and at rest, managing keys per policy.
5. **Data minimization:** strip sensitive fields, bound retention, and never serialize access tokens for debugging convenience.
6. **Observability:** log status, latency, errors, and message counts; avoid logging raw prompts/history.
7. **Input safety:** validate IDs, payload size, and codec format; never run arbitrary deserialization.

### 12.1. Example Authorization-Checking Service

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class SecureStudyAssistant {
    private final ChatClient client;
    private final ConversationAccess access;

    SecureStudyAssistant(ChatClient client, ConversationAccess access) {
        this.client = client;
        this.access = access;
    }

    String ask(String authenticatedUserId,
               String conversationId,
               String question) {
        access.requireWritableByOwner(
            authenticatedUserId, conversationId);

        return client.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}

// Application-defined, not Spring AI.
interface ConversationAccess {
    void requireWritableByOwner(String userId, String conversationId);
}
```

`authenticatedUserId` must come from server-side authentication; never accept a client-supplied `userId` string for authorization. The check must evaluate owner/tenant and lifecycle states such as `ACTIVE`, `DELETING`, and `DELETED`.

**Additional boundary:** if the custom repository is accessed by batch/import jobs or internal workers, those paths also need authorization policies and tenant isolation. Never rely on a single controller to guarantee every caller was checked.

## 13. Media, Tool Messages, and Serialization Limits

A memory repository is not by default an image/audio blob store, tool-event store, or full audit transcript log.

| Data | Storage Need | Recommendation |
| --- | --- | --- |
| Text `UserMessage` | Text, role, and appropriate metadata | Schema-versioned round-trip codec |
| Text `AssistantMessage` | Text, role; tool calls if present | Never drop tool-call fields when present |
| `SystemMessage` | If forwarded to repository by memory policy | Define whether storable; preserve source/role |
| `ToolResponseMessage` | Tool call ID, tool name, and matching response | Test explicitly; do not flatten everything to assistant text |
| User message with image | Text, MIME, media reference, or payload | Usually needs separate object storage and valid access control |
| Audio/video | Large payloads and timing metadata | Do not assume message JSON serializers keep raw bytes |
| RAG/vector memory | Embeddings, source metadata, and permissions | `VectorStore` has its own lifecycle and does not auto-sync with repository |

When using `MessageChatMemoryAdvisor`, the Advisor may persist only messages needed to sustain conversation flow, **not every intermediate tool event**. Thus distinguish:

- **Does the Advisor pass that message to ChatMemory?**
- **Does ChatMemory forward it to the repository?**
- **Do the codec and backend preserve every field?**

If you need a full transcript or tool-execution audit, build an independent event store rather than overloading `ChatMemoryRepository`. Never replay tools with side effects just to reconstruct history.

## 14. Contract Tests: Criteria to Mark the Adapter Ready

A custom repository should never be judged ready just because two chat turns appear to “remember each other.” Maintain a reusable test suite run against both the fake store and the real backend.

| Category | Scenario | Expected Behavior |
| --- | --- | --- |
| Empty | `findByConversationId("new")` | Empty list, no cross-data bleed |
| Write/Read | `saveAll(id, [U1,A1])` then `find` | Preserves role, text, order, and supported metadata |
| **Replace** | `saveAll(id, [U1,A1])` then `saveAll(id, [U2])` | Only U2 remains, no append |
| Partitioning | Write C1/C2, delete C1 | C2 remains unaffected |
| Listing | Write/delete several conversations, call `findConversationIds` | Returned IDs reflect committed state per contract |
| Window | `MessageWindowChatMemory.maxMessages(4)` then send multiple turns | Trimmed snapshot reflected accurately |
| Complex round-trip | Tool calls, metadata, media refs | Preserved or fails explicitly as unsupported |
| Restart | Write then restart process/connection | History survives when backend guarantees durability |
| Failure | Backend timeout or mid-write error | No half-written state readable; no false success |
| Concurrency | Two requests with same ID | Clear handling strategy or lost-update detection |
| Retry | Re-run same command/logical turn | No duplication per business contract/idempotency |
| Authorization | User B tries to read/delete A's ID | Backend rejects before retrieval |
| Retention | Conversation expires/deleted with in-flight request | Deleted data never reappears after cleanup |
| Upgrade | Older codec/schema version | Data decoded/migrated or fails in controlled manner |
| Load | Many conversations, large messages, peak traffic | Latency, CPU, I/O, and cost meet SLO |

### 14.1. JUnit Test for Replace Semantics

Conceptual example for an integration test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

class RepositoryContractTest {

    private final ChatMemoryRepository repo =
        new CustomChatMemoryRepository(
            new FakeConversationStorage(),
            new TextOnlyMessageCodec());

    @Test
    void saveAllMustReplaceSnapshot() {
        repo.saveAll("c-test", List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1")));

        assertThat(repo.findByConversationId("c-test"))
            .hasSize(2);

        repo.saveAll("c-test", List.of(
            new UserMessage("U2")));

        assertThat(repo.findByConversationId("c-test"))
            .hasSize(1);
        assertThat(repo.findByConversationId("c-test").get(0).getText())
            .isEqualTo("U2");
    }
}
```

The example uses JUnit 5 and AssertJ; ensure matching test dependencies. To run against a real backend, replace `FakeConversationStorage` with the integration adapter and isolate test data by ID/context.

### 14.2. Never Skip Testing Unsupported Data

Another essential test:

```text
GIVEN UserMessage containing image and text
WHEN  codec supports text only
THEN  saveAll must reject explicitly before committing
AND   the previous snapshot remains intact

GIVEN AssistantMessage with tool calls
WHEN  codec does not support tool calls yet
THEN  do not write a text-only AssistantMessage that strips the call ID
```

If the system chooses to support those types, add corresponding DTOs/codecs and test bytes/metadata, media access permissions, call ID linkage, and post-restart readback.

## 15. Operations: Measuring Cost and Bounding Growth

A custom repository needs its own metrics rather than relying solely on end-to-end model call duration:

| Metric | Meaning |
| --- | --- |
| `repository.find.latency` / `save.latency` | How fast/slow backend reads and writes are |
| `repository.errors` | Timeouts, serialization errors, permission denials, conflicts |
| Encoded snapshot size | Network/storage cost and limit-breach risk |
| Messages per conversation | Evaluates window policy and duplication |
| `saveAll` rate per turn | Detects write amplification |
| Concurrent requests on same ID | Measures lost-update exposure |
| Records requiring migration | Tracks codec/schema transitions |
| Cleanup/retention backlog | Data lingering past deadline or deletion request |
| Post-restart readback success rate | True durability, not mere acknowledgments |

### 15.1. Budgeting Cost

Total cost typically consists of:

```text
storage cost
  = snapshot capacity
    + read/write operations
    + replication / backup
    + bandwidth
    + CPU/serialization
    + administration / monitoring / migration

AI cost
  = history tokens injected into prompt
    + question/answer tokens
    + embedding/vector retrieval (if any)
    + additional tool/model calls
```

Moving from an in-memory repository to persistent storage can raise latency and I/O cost, yet persistence itself does **not** lengthen LLM context if the `ChatMemory` policy stays constant. Conversely, raising `maxMessages` increases prompt tokens even if the backend is blazingly fast.

### 15.2. When Not to Build a Custom Repository

Prefer a built-in adapter when:

- The storage system is officially supported and satisfies durability, retention, and security requirements.
- The team lacks capacity to test serializers, concurrency, and migrations thoroughly.
- The goal is a short-lived demo or prototype without durable persistence requirements.
- Upgrade risk and custom adapter maintenance outweigh integrating a proprietary backend.

Writing a custom adapter makes sense when real constraints exist—data residency, proprietary storage, standardized retention policies, existing infrastructure integration, or operational guarantees unmet by existing adapters. Decide based on **contracts and SLOs**, not database preference alone.

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Implementing `saveAll` as append | Duplicates grow and window fails to trim | Replace snapshot per contract |
| `find` returns messages out of order | Model misunderstands conversation flow | Store and validate position/sequence |
| Returning `List.of()` on DB timeout | Model answers without context and no error raised | Distinguish not-found from storage failure |
| Using text-only codec for media/tools | Content and call IDs lost | Fail fast or extend codec with tests |
| Unversioned Java native serialization | Hard upgrades/recovery and security risks | Versioned DTO/schema, type allowlist |
| Two concurrent `saveAll` calls | Lost updates | Per-conversation coordination, proper versioning/locking |
| Sharing IDs across tenants | Mixed memory and data leaks | Unique IDs/namespaces, ACL before Advisor |
| Testing in RAM and assuming durability | Data loss on restart | Integration tests on real backend |
| Ignoring `deleteByConversationId` | Memory persists after user deletes | Delete exact ID, clean up related stores |
| `findConversationIds` scans entire DB unbounded | Slow, expensive, or leaks IDs | Indexing, admin jobs, and access control |
| Wiring both custom and in-memory repos | Spring injects wrong bean | Explicit bean configuration |
| Calling `add` manually alongside Advisor | Duplicate messages | Single write owner per turn |
| Cleanup runs while stream is in-flight | Deleted history reappears | `DELETING` state, block writes, reconcile |

## 17. Five Hands-On Labs

### Lab A — Implement an Adapter for a Mock Backend

1. Write `ConversationStorage` and `MessageCodec` following the example.
2. Create `CustomChatMemoryRepository` and `FakeConversationStorage`.
3. Write/read two independent conversations with text messages.
4. Call `saveAll` a second time with a shorter list and verify no append occurs.
5. Delete one conversation and verify the other remains untouched.

**Acceptance criteria:** core contract tests pass; unknown IDs return empty lists, writes replace snapshots, and deletion is scoped by ID.

### Lab B — Swap the Fake Store for a Real Storage Service

1. Pick a backend lacking an adapter compatible with your dependencies.
2. Implement `load/replace/delete/listConversationIds` against the real client.
3. Configure schema/indexes keyed by conversation ID and revision.
4. Write messages, restart the app/client, read back, and compare roles/text/order.
5. Simulate a timeout or connection drop during replace; verify no half-written snapshot exists.

**Acceptance criteria:** proves durability and atomic replacement in a real backend environment, not just in-memory tests.

### Lab C — Test Windowing and Complex Codecs

1. Configure `MessageWindowChatMemory.maxMessages(4)` on the custom repository.
2. Add three user/assistant pairs turn by turn and read back memory.
3. Verify messages outside the window are absent from the snapshot saved by memory.
4. Pass a message containing metadata, a tool call, or media to the text-only codec; verify the unsupported error.
5. Extend the codec for one needed complex message type, then write round-trip tests before/after restart.

**Acceptance criteria:** demonstrates window trimming, repository snapshot replacement, and codecs never dropping data silently.

### Lab D — Concurrency, Retries, and Deletion

1. Launch two requests with the same `conversationId` reading the same initial snapshot.
2. Control write ordering to reproduce a lost update.
3. Add per-conversation coordination or a suitable versioning protocol.
4. Trigger a delete request while a model turn is running; block writes after `DELETING`.
5. Retry delete and save operations and verify deleted data never reappears.

**Acceptance criteria:** adapter and application layers jointly prevent out-of-policy overwrites; do not equate atomic writes with atomic conversations.

### Lab E — Privacy and Cost Control

1. Create two users A and B and bind owners to two conversations in the backend registry.
2. Have B attempt to read/delete A's ID; verify rejection before touching memory.
3. Write several long messages and measure snapshot size, write count, and latency.
4. Adjust `maxMessages` and compare I/O cost against prompt tokens.
5. Delete a conversation and verify cleanup across the repository and vector/media/transcript copies per policy.

**Acceptance criteria:** strict user data isolation, metrics to evaluate trade-offs, and verifiable deletion workflows.

## 18. Review Questions

1. Why can `ChatMemoryRepository` be replaced without changing `ChatClient`?
2. How do `ChatMemory` and `ChatMemoryRepository` divide responsibilities?
3. What operations do the four basic `ChatMemoryRepository` methods cover?
4. Why must `saveAll` replace the message set rather than appending all messages every time?
5. How do you preserve message roles and ordering when persisting to a document store?
6. Why should a text-only codec reject tool messages/media instead of dropping unrecognized parts?
7. How do `schemaVersion` and `revision` differ in purpose?
8. If the backend replaces atomically, why can two concurrent requests for the same conversation still cause lost updates?
9. What should `findByConversationId` do when an ID is missing versus when the backend times out?
10. Who is responsible for checking owner/tenant before passing a conversation ID to an Advisor?
11. When adding a custom repository to Spring Boot, what must you watch out for if a starter auto-configures another repository?
12. Why are fake-store tests insufficient to claim a system is durable?
13. Does `ChatMemory.clear(id)` delete transcripts, tool audits, media, and `VectorStore` entries?
14. What must be verified when deleting a conversation while a model call is running?
15. With `MessageWindowChatMemory.maxMessages(10)`, what determines the actual number of tokens sent to the model?
16. By what criteria would you choose between building a custom adapter and using an officially supported repository?

**Key takeaway:** a custom `ChatMemoryRepository` is more than a bridge between Spring AI and a database. It is a **data contract**: reading exact IDs/roles/order, performing **snapshot-replacement writes**, deleting strictly within scope, maintaining a versioned format, and reporting errors honestly. Separate the backend client from the codec, test round-trips and restarts before wiring into `MessageWindowChatMemory` and Advisors, and design access control, concurrency, retries, retention, and cost bounds at the application layer. When boundaries between `ChatMemoryRepository`, `ChatMemory`, and `ChatClient` remain clear, you can integrate new storage systems without sacrificing conversational correctness or safety.
