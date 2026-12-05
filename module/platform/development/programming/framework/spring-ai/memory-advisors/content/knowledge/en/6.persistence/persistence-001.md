# ChatMemoryRepository and the Boundary with ChatMemory Policy

> **Chapter:** Persistence  
> **Scope:** Spring AI Memory Advisors — understanding how `ChatMemoryRepository` stores and retrieves messages; how `ChatMemory` decides which history is retained; and how the Advisor uses that history in `ChatClient`.

## Learning Objectives

In a multi-turn AI application, "storing history" and "the model remembering history" are two related but distinct requirements. You can store thousands of messages in a database, yet the next model call still will not read them if there is no mechanism to inject history into the prompt. Conversely, you can use a window of a few recent messages so the model converses well, yet lose the entire history after an application restart if the storage resides only in RAM.

This lesson helps you:

1. Distinguish between **repository (where messages are stored and retrieved)**, **memory (the memory API and policy)**, and **Advisor (the mechanism connecting memory to the model call)**.
2. Describe the lifecycle of reading, updating, bounding, and clearing messages by `conversationId`.
3. Configure `MessageWindowChatMemory` on top of a `ChatMemoryRepository`, and then integrate it with `MessageChatMemoryAdvisor`.
4. Understand why **persistent storage** does not mean **storing the entire history without limits**, and why windowed memory differs from a long-term conversation archive.
5. Know how to choose a storage backend, test restarts, handle concurrency, and manage privacy, cost, and consistency.

## 1. Three Distinct Responsibilities in a Chat Flow

Imagine a study-advising application. The user says "I am learning Spring Boot", then asks "What is the next step?". The application must decide **what to remember**, **where to store it**, and **what to include in the next model call**.

| Layer | Core Question | Spring AI Component | Example Responsibility |
| --- | --- | --- | --- |
| **Memory Policy and API** | Which messages still belong to this conversation's memory? | `ChatMemory`, such as `MessageWindowChatMemory` | Add, read, clear messages; retain only a configured window of messages |
| **Storage** | Which backend are messages written to and read from? | `ChatMemoryRepository` and concrete implementation | Store/retrieve by `conversationId` in RAM or a database |
| **Model Integration** | When to fetch history, insert it into the prompt, and record the new turn? | `MessageChatMemoryAdvisor` with `ChatClient` | Automatically orchestrate memory within a chat call |

`ChatClient` is the API the application uses to call the model. `ChatModel` reasons over the context that was sent; merely creating a `ChatMemoryRepository` bean does not make the model access the database on its own.

```mermaid
flowchart LR
    U["Application: question + conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <--> M["ChatMemory: policy"]
    M <--> R["ChatMemoryRepository: storage"]
    C --> L["ChatModel / LLM"]
    R --> B[("RAM / Database")]
```

The diagram illustrates the logical relationships. The Advisor can perform pre/post-call processing, while the exact timing of updates depends on the version and implementation. The key boundary is: **the repository does not decide how long the history should be**, and **memory does not independently decide all operational details of the database**.

### An Easy-to-Remember Analogy

- **Repository** is like the filing cabinet system and the function of filing/finding folders.
- **Memory** is like the rule deciding which folders are kept in the active conversation set.
- **Advisor** is like the person who automatically pulls the relevant folders before asking the model and updates the active set after receiving a response.

This analogy only helps separate responsibilities; in practice, a memory policy may **modify the data stored by the repository**, so configuring a window also affects the ability to recover older messages.

## 2. What Does ChatMemoryRepository Do?

`ChatMemoryRepository` is the abstraction for **storing conversation messages by conversation ID**. An implementation is responsible for mapping messages to backend data, reading them back, and deleting data for the corresponding conversation.

Some typical repository API operations in Spring AI versions that include `ChatMemoryRepository`:

| Repository Operation | Conceptual Meaning |
| --- | --- |
| `findByConversationId(conversationId)` | Retrieve stored messages for an ID |
| `saveAll(conversationId, messages)` | Write the conversation's message set according to the implementation's semantics |
| `deleteByConversationId(conversationId)` | Delete the ID's messages from the store owned by that repository |
| `findConversationIds()` | List the conversation IDs managed by the repository, if supported by the API/implementation in use |

**Version note:** repository APIs, constructors/builders, storage formats, and database support may change across Spring AI releases. Check the signatures in the dependency you are using, especially before calling repository methods directly.

For normal chat applications, prefer interacting through `ChatMemory.add/get/clear`. Calling the repository API directly is better suited for admin tools, import/export, diagnostics, or storage adapters when you clearly understand the contract. Writing records directly through the repository can bypass the window policy and break the expectations of the `ChatMemory` layer if done carelessly.

### 2.1. The Repository Manages Data, Not Conversation Meaning

A good repository must store and reconstruct the exact message data required by the contract, partition by key, and provide persistence and error reporting appropriate for the backend.

However, a typical repository **does not automatically**:

- Decide to keep only the 10 most recent messages because the model has a context limit.
- Choose which memories are semantically relevant to the current question.
- Turn all history into a prompt for the model.
- Verify whether the caller actually owns the conversation ID.
- Define personal data retention periods, content moderation workflows, or the right to erasure.
- Guarantee atomicity between a database transaction and an external LLM call.

These requirements must be satisfied at the memory, Advisor, and application layers, along with operational mechanisms from the storage system when needed.

### 2.2. The Repository Stores "Messages", Not Just a Plain Text String

Conversation history can contain `UserMessage`, `AssistantMessage`, `SystemMessage`, and tool messages. Besides text, some messages carry metadata, tool calls, or media references. The repository implementation must define how these data types are serialized and restored.

Do not assume that a backend supporting text storage automatically preserves every image, audio clip, tool call, custom metadata entry, or external resource. If the application uses multimodal messages, you must test **save → readback → restart → readback** for the fields that truly matter.

## 3. What Does ChatMemory Do, and Where Is the Policy?

`ChatMemory` is the interface used by the application side to manage memory. Common operations are:

```java
// Assume a ChatMemory chatMemory variable and appropriate imports already exist.
String conversationId = "study-001";

chatMemory.add(conversationId, List.of(
    new UserMessage("I am learning Spring Boot.")
));

List<Message> history = chatMemory.get(conversationId);

chatMemory.clear(conversationId);
```

Through `ChatMemory`, the application does not need to know whether the backend is RAM, JDBC, or another storage solution. More importantly, the memory implementation can apply a policy for selecting or limiting messages when writing or retrieving information.

### 3.1. Common Policy: MessageWindowChatMemory

`MessageWindowChatMemory` enforces a **message count window**. Suppose an implementation is configured with a maximum of 4 messages and all messages are normal user/assistant messages:

| Point in Time | Messages in Example | Expected Recent Set |
| --- | --- | --- |
| After turn 1 | U1, A1 | U1, A1 |
| After turn 2 | U1, A1, U2, A2 | U1, A1, U2, A2 |
| After turn 3 | U1, A1, U2, A2, U3, A3 | U2, A2, U3, A3 |

This example illustrates the windowing principle; exact rules when system messages or other message types are present depend on the implementation. A single message can be very long, so **4 messages is not equivalent to 4 turns or 4,000 tokens**.

**Key insight to understand deeply:** if a `ChatMemory` implementation trims old messages and then updates the message set stored in the repository, then **messages evicted from the window may also no longer exist in that repository**. Switching from a RAM repository to a database does not automatically turn this store into a permanent archive of the entire conversation.

If the product requires both:

1. **Full history for lookup/auditing under a valid policy**; and
2. **Concise memory to send to the model**,

then you must design two explicit data responsibilities—for example, a separate persistent transcript store and `ChatMemory` as the active working window. Both sources must have rules for synchronization, deletion, and authorization; never assume a windowed repository is a complete historical record.

### 3.2. One Repository, Multiple Memory Policies

Architecturally, the same repository type can be used with differently configured `ChatMemory` instances. For example, one application wants an 8-message window and another wants 20 messages.

However, **two memory instances with different policies should not modify the same conversation ID on the same repository without a coordinated design**. One side could write a truncated message set, leaving the other side unable to restore the expected history. Shared-store rules and message-update behavior must be verified against the implementation in use.

## 4. Lifecycle of a Chat Turn: Who Reads, Who Writes?

When `MessageChatMemoryAdvisor` is enabled, the application typically passes `conversationId` into the `ChatClient` call. Logically, the Advisor retrieves history from `ChatMemory` before building the context, then updates memory based on the outcome.

```mermaid
sequenceDiagram
    participant App as Application
    participant Advisor as Memory Advisor
    participant Memory as ChatMemory
    participant Repo as ChatMemoryRepository
    participant LLM as ChatModel

    App->>Advisor: question + conversationId
    Advisor->>Memory: get(conversationId)
    Memory->>Repo: read messages
    Repo-->>Memory: stored data
    Memory-->>Advisor: policy-filtered history
    Advisor->>LLM: prompt containing question + history
    LLM-->>Advisor: assistant response
    Advisor->>Memory: add(conversationId, appropriate messages)
    Memory->>Repo: write messages per policy
    Advisor-->>App: response
```

A repository can read and write successfully while the Advisor is still not being used—for example, when `ChatClient` does not have the memory Advisor attached, or another piece of code calls `ChatModel` directly. Conversely, the Advisor may be attached properly yet have no history if the application uses a different conversation ID on every turn.

Therefore, when evaluating "is memory working?", inspect all three layers separately:

- **Repository layer:** which messages is the backend currently storing?
- **Memory layer:** which messages does `get(conversationId)` currently return according to the policy?
- **Advisor/model layer:** what history did the request actually contain, and how did the model respond?

Do not infer the state of the data store solely from the model giving an answer that looks right; the model might be guessing from the current question.

## 5. Java Example: Swapping Storage While Keeping the Memory Policy

The purpose of this example is to show the **dependency boundary**. Both `ChatMemory` and the Advisor depend on abstractions; you can switch from a RAM repository to a persistent repository while keeping the `ChatClient` calling structure intact.

### 5.1. Prototype Using InMemoryChatMemoryRepository

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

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
            .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
            .build();
    }
}
```

Here:

- `ChatMemoryRepository` defines how the store is accessed; `InMemoryChatMemoryRepository` keeps data in-process only, suitable for demos and some tests.
- `MessageWindowChatMemory` enforces the 8-message window limit. This policy is not decided by the in-RAM repository.
- `MessageChatMemoryAdvisor` enables `ChatClient` to inject history into the request and perform memory updates along the flow.
- Whether history survives a restart depends on the backend and policy, not on whether the Advisor was attached successfully.

The imports/APIs in the example illustrate the Spring AI style with `MessageWindowChatMemory` and `MessageChatMemoryAdvisor`. Verify the starter, constructors, and builders in your actual version; if auto-configuration already provides a repository bean, avoid declaring a duplicate.

### 5.2. Passing the Conversation ID on Every Turn

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class StudyChatService {

    private final ChatClient chatClient;

    StudyChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String ask(String conversationId, String question) {
        return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}
```

Example:

```java
chatService.ask("study-001", "I am learning Spring Boot.");
chatService.ask("study-001", "What am I learning?");
chatService.ask("study-002", "What am I learning?");
```

In a proper flow, `study-002` is not automatically allowed to read `study-001`'s history. However, separating IDs is **not yet a complete authorization system**: the backend must verify who owns each ID before invoking the Advisor or reading/deleting from the repository.

### 5.3. Switching to a Persistent Repository

When survival across restarts is needed, configure a `ChatMemoryRepository` implementation backed by a persistent store supported in your project's Spring AI version, such as JDBC when the appropriate starter and schema are installed.

The architectural change focuses on the repository bean:

```text
BEFORE:
ChatMemoryRepository -> InMemoryChatMemoryRepository

AFTER:
ChatMemoryRepository -> persistent implementation (e.g., JDBC)

CONCEPTUALLY UNCHANGED:
MessageWindowChatMemory(maxMessages = 8)
       -> MessageChatMemoryAdvisor
       -> ChatClient
```

You must configure the datasource, schema migration/initialization, repository bean, and backend connection for the exact version in use. There is no single JDBC configuration snippet compatible with every Spring AI release, every RDBMS, and every auto-configuration setup.

**Expected observation:** for the same `conversationId`, data within the window persists after restarting the service; messages previously evicted by the policy do not suddenly reappear just because you switched to a database.

## 6. Choosing a Repository Based on Operational Requirements

| Aspect | In-Memory Repository | Persistent Repository (e.g., JDBC) |
| --- | --- | --- |
| Data after restart | Typically lost because it is stored per process | Can persist if the database is running and data has not been deleted |
| Sharing across instances | Not naturally shared across processes | Can be shared when instances point to the same backend |
| Setup complexity | Simple | Requires configuring connections, schema, migrations, and operational resources |
| Latency | Mostly in-memory operations | Involves network/disk I/O, connection pooling, and contention |
| Backup and recovery | Not a strength | Can apply the backend's backup, restore, and operational mechanisms |
| Window policy | Applied by `ChatMemory` | **Still applied by `ChatMemory`** |
| Conversation authorization | Application must check | Application must still check; DB-layer protections can be added |
| Suitable use cases | Demos, local testing, conversations not requiring durability | Services requiring recovery and long-term operation |

**Do not choose a backend solely by the "persistent" label.** A real system also needs to know:

1. Which message types must be stored: text, roles, metadata, tool calls, multimodal payloads?
2. How long must data be retained; are there deletion rules or prohibitions on storing sensitive data?
3. What are the expected conversation volume and concurrent read/write rates?
4. How well does the backend support consistency, transactions, backup/restore, and schema migrations?
5. At which layer must `tenantId`/`userId` isolation be enforced, and how will the application enforce access control?
6. How will storage size, latency, access failures, and storage costs be monitored?

If a backend supports TTL, record TTL can serve data retention policies; however, TTL belongs to the **storage lifecycle** and does not replace `ChatMemory`'s message window limit. Likewise, `maxMessages` does not replace time-based deletion or privacy requirements.

## 7. The Difference Between Persistence and a Full History Record

This is the most important misconception in the repository topic.

An application may want both:

- **Working memory:** a small set of messages so the model answers based on the most recent few turns.
- **Communication history:** all permitted turns stored for lookup, customer support, or policy-compliant auditing.

These two requirements have different lifecycles. If you only use `MessageWindowChatMemory` with a limit of 8 messages and a persistent repository, you cannot assume the database will always contain **every** turn since day one.

Hypothetical example of a memory implementation writing the message set after applying the window:

```mermaid
flowchart TD
    A["Turn U5 / A5 created"] --> B["ChatMemory reads currently retained messages"]
    B --> C["Append new turn"]
    C --> D["Apply maxMessages = 8"]
    D --> E["ChatMemoryRepository saves resulting message set"]
    E --> F["Evicted messages may no longer exist in this repository"]
    C -. "If audit is needed" .-> G["Full transcript store with its own policy"]
```

The diagram illustrates the mechanism to consider and does not replace checking the actual implementation and version.

### 7.1. If a Separate Transcript Store Is Needed

The design should explicitly state:

| Data Source | Content and Purpose | Who Can Read? | Deletion Workflow |
| --- | --- | --- | --- |
| `ChatMemoryRepository` | Messages used by policy-governed memory in chat | Application via memory/Advisor, per conversation permissions | Per `ChatMemory.clear` and operational policy |
| Business transcript store | Permitted turns saved for lookup/auditing | Specifically authorized functional roles | Per retention period, deletion requests, legal constraints |
| Object store (if media exists) | Original images, audio, video, or large resources | Users and services authorized for the resource | Deletion/access revocation, copy control |
| `VectorStore` (if used) | Text chunks/embeddings for semantic search | Retrieval with tenant/user filters | Delete/update embeddings and related metadata |

More copies of data also mean additional responsibility for synchronization, security, and properly scoped deletion. Do not create a full transcript store if the product lacks a clear purpose or users have not been notified/consented as required.

## 8. Repository Does Not Replace ChatMemory and Advisor

The following three operations serve different purposes:

```java
// Read history according to memory policy:
List<Message> visibleHistory = chatMemory.get(conversationId);

// Write a new turn via the memory API:
chatMemory.add(conversationId, List.of(
    new UserMessage("I am learning Java."),
    new AssistantMessage("You can start with Spring Boot.")
));

// Clear the conversation's memory:
chatMemory.clear(conversationId);
```

Being able to retrieve data from the repository does not prove that data was passed to a specific `ChatClient`. If you want the Advisor to orchestrate history automatically, you must attach the Advisor and pass the right conversation ID. If you manually assemble history, you must designate a single place responsible for writing the current turn's messages.

### 8.1. Avoid Duplicate Writes in Advisor-Enabled Systems

Buggy example:

```java
chatMemory.add(conversationId, List.of(new UserMessage(question)));

String answer = advisedChatClient.prompt()
    .user(question)
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(new AssistantMessage(answer)));
```

If `advisedChatClient` already has `MessageChatMemoryAdvisor` attached to save the corresponding turns, having the service write them manually can create duplicate messages and cause the window policy to behave unexpectedly. The repository only stores what it is asked to store; it does not automatically recognize two identical messages as a single turn to deduplicate.

You can combine both approaches in a controlled way—for example, importing verified messages via `ChatMemory.add` before opening a chat, then letting the Advisor manage new turns. However, ownership and import job idempotency must be clearly defined.

### 8.2. Repository Is Not a Vector Store

`ChatMemoryRepository` stores **conversation messages** for retrieval by ID. `VectorStore` typically stores text/document chunks along with embeddings and metadata for retrieval by **semantic relevance**. Although both retain data over time, they answer different questions:

- "What are the messages of `conversation-123`?" → repository/memory.
- "Which old snippet is relevant to the question about Spring Boot?" → semantic retrieval from a vector store.

Adding a message to `ChatMemoryRepository` does not ensure that information is embedded/indexed into `VectorStore`. Conversely, inserting a document into `VectorStore` does not make it an ordered user/assistant turn in `ChatMemory`. When combining windowed memory and semantic memory, manage provenance, freshness, permission filtering, and costs for both sources.

## 9. Data Consistency and Concurrency Requirements

The repository is the storage layer; however, the interface itself does not guarantee that every memory operation executes inside a single transaction spanning the network, LLM, and database.

### 9.1. Two Requests Updating the Same Conversation Concurrently

Consider:

```text
T1: reads history = [U1, A1]
T2: reads history = [U1, A1]
T1: model generates A2, updates with history + [U2, A2]
T2: model generates A3, updates with history + [U3, A3]
```

T2 generated a response without seeing U2/A2. With some read-modify-write implementations, the later update can also overwrite data just written earlier if concurrency control is missing. A persistent repository **does not automatically** serialize parallel chat turns into a properly ordered conversation sequence.

Handling options include:

- Serialize requests per `conversationId` using a queue or appropriate lock.
- Use record versioning / optimistic concurrency when supported by the backend and design.
- Use database transactions for operations that can be wrapped in a transaction, while recognizing that the LLM call remains outside.
- Design retries with idempotency keys so the same turn does not create duplicate records.

Choose a mechanism based on instance count, required consistency level, and backend capabilities.

### 9.2. The Model Responds but Saving Fails

A conversation turn may succeed at the model step yet fail at the repository write step. If the API already returned the answer to the user while memory was not updated, the next turn may "forget" the new information.

The application must choose an observable policy, such as marking an unsynced turn, performing controlled retries, or returning an appropriate error when committing history is mandatory. Do not assume Spring AI automatically rolls back an LLM call if a database transaction fails. In streaming flows, define what constitutes a completed turn and when saving occurs according to the Advisor version.

### 9.3. Changing Backends Requires Recovery Testing

When switching from in-memory to JDBC or another backend, test:

1. Create a new conversation, send two turns, and record the history.
2. Restart the application and reuse the ID to fetch history.
3. Send more turns until exceeding `maxMessages`; verify the actual policy behavior on the backend.
4. Run two instances against the same backend and verify shared access and policy behavior.
5. Simulate backend disconnection or write failure; observe how the application responds and the resulting data state.
6. Delete the conversation and check whether data remains in any related copies or indexes.

## 10. Privacy, Partitioning, and Storage Lifecycle

**A conversation ID is a lookup key, not an authorization mechanism.** A user who knows or guesses someone else's ID must not be allowed to read that history. Before calling `ChatMemory.get/add/clear` or passing the ID to an Advisor, the backend must verify conversation ownership against an authenticated identity.

Example of an application-layer ownership table:

| Authenticated userId | conversationId | Permissions |
| --- | --- | --- |
| user-A | conv-A1 | read/write/delete per A's policy |
| user-A | conv-A2 | independent from conv-A1 |
| user-B | conv-B1 | B's data only |

In multi-tenant scenarios, an ID may need to be uniquely scoped within a tenant; keys, queries, and filters must ensure data is never mixed. Do not trust a `userId`/`tenantId` from client-supplied metadata as truth for granting access.

### 10.1. What Data Needs Protection?

- **Message content:** utterances, code, quoted documents, personally identifiable information, internal data.
- **Metadata:** source info, timestamps, conversation IDs, and attributes linkable to a user.
- **Media:** images, audio files, or linked resources, even when the repository only holds a path.
- **Copies:** logs, traces, backups, business transcripts, embeddings in a vector store.

Apply least-privilege access control, encryption at rest and in transit, redaction of sensitive data in logs, retention limits, and verifiable deletion workflows. `ChatMemory.clear(id)` only handles the scope of the corresponding memory/repository; it does not prove every copy elsewhere has been erased.

### 10.2. Cost and Capacity

A persistent repository incurs read/write, storage, backup, and operational costs. Long memory can also increase token usage when the Advisor injects many messages into the prompt. These are **two distinct types of cost**:

| Cost | Primary Drivers | How to Control |
| --- | --- | --- |
| Storage | Number/size of retained messages, metadata, backend type, replication | Retention, appropriate policies, capacity limits, compression, and backups |
| Repository retrieval | I/O, indexes, latency, connection pool, concurrent load | Key design, indexing, pooling, latency measurement |
| LLM calls | History token count, system prompt, documents, multimodal inputs | Context budget, windowing, summarization/selective retrieval |
| Vector memory (if any) | Embedding, index storage, search, and retrieved data tokens | Index only useful data, metadata filters, update/delete lifecycle |

Increasing `maxMessages` can raise LLM costs without necessarily scaling linearly with database size. Conversely, keeping a long-term transcript does not require sending the entire transcript on every model turn.

## 11. Common Issues and How to Diagnose Them

| Symptom | Cause to Check | How to Verify |
| --- | --- | --- |
| Database exists, but chat forgets previous turns | `ChatClient` lacks a memory Advisor or history is not assembled manually | Inspect client configuration and the request payload sent to the model |
| Two turns sent, but no history appears | Unstable conversation ID, write failure, or a different repository instance is used | Compare IDs, bean instances, `get` output, and error logs with sensitive data masked |
| History disappears after restart | Still using a RAM repository, or data removed by policy/TTL | Inspect the active bean, backend connection, and readback after restart |
| Database lacks all older turns | Memory window evicted messages; TTL/retention may also apply | Compare memory configuration against repository records and storage expectations |
| Model remembers too little despite DB having data | History was truncated, Advisor did not send enough, or model hit context limits | Check data returned from memory and the actual prompt |
| Messages appear multiple times | Service writes the same turn manually while Advisor also writes; duplicate retries | Audit all `add` call sites and idempotency logic |
| User A's data appears in User B's chat | Shared ID or missing authorization check | Create two owners, attempt cross-access, and verify the backend rejects it |
| Concurrent turns lose or reorder messages | Overlapping read-modify-write | Run concurrent requests on the same ID; measure or version records |
| Text saves, but images/tool metadata are lost | Repository does not support that payload part or external resource expired | Test serialization/readback for each message type and referenced file |
| Memory cleared, yet vector search returns old data | Index and copies outside the repository were not deleted | Verify the entire delete/retention flow for every data source |

When diagnosing, avoid logging full verbatim prompts or real user memory. Instead, log non-sensitive metrics such as hashed/authorized IDs, message counts, message types, lengths, latency, query status, and error codes.

## 12. Verifiable Practice Exercises

### Exercise A — Swap Repository, Keep Policy

1. Configure `MessageWindowChatMemory` with `maxMessages(6)` and `InMemoryChatMemoryRepository`.
2. Send a few turns through a `ChatClient` configured with `MessageChatMemoryAdvisor`.
3. Read history using `ChatMemory.get(conversationId)` to verify roles and message count.
4. Switch to a persistent repository supported in your project's Spring AI version, keeping the same memory and Advisor.
5. Restart the application; send additional turns and verify history as well as the effect of the 6-message limit.

**Pass criteria:** clearly identify what changes when swapping storage and what remains unchanged in the window policy.

### Exercise B — Prove Persistence Differs from Full History

Create a conversation with more than 6 messages using `maxMessages(6)`. After each turn, record the number of messages returned by `ChatMemory.get`. Inspect the repository data using an appropriate administrative mechanism. If full transcript retention is needed, design a separate store and specify who has access and how long data is kept.

**Pass criteria:** explain why "using a database" is insufficient to guarantee full history retention, and how to distinguish windowed data from a business transcript.

### Exercise C — Verify Data Isolation

Create two accounts A and B using the service. Give A `conv-A` and B `conv-B`; the backend must allow access only to IDs owned by each account. Attempt to send `conv-A` from B's session to verify that authorization checks occur before reading the repository or invoking the Advisor. If using a Vector Store, also verify tenant and owner filters.

**Pass criteria:** the backend rejects unauthorized requests even when the ID is valid; data cannot leak through history retrieval, memory deletion, or vector search APIs.

### Exercise D — Test Errors and Concurrency

Send two requests nearly simultaneously to one ID and observe the order and saved data. Simulate one case where the repository cannot write (in a controlled test environment), determine how the application responds, and check whether an unsynced state exists. Then test retrying with the same turn identifier if the application implements idempotency.

**Pass criteria:** describe one strategy to protect conversation ordering, one strategy to handle write failures, and the limits of database transactions relative to model calls.

## 13. Self-Check Questions

1. How does `ChatMemoryRepository` differ from `ChatMemory` in terms of responsibility?
2. Why does creating a repository bean not automatically make `ChatModel` remember history?
3. Does `MessageWindowChatMemory.maxMessages(8)` limit the number of messages, turns, or tokens?
4. Does using a persistent repository guarantee that every message ever sent is preserved? Why or why not?
5. When both windowed memory and a long-term transcript are needed, how should data responsibilities be separated?
6. Why can two memory instances with different policies sharing the same repository/conversation ID conflict?
7. Besides verifying application startup, what aspects should be tested when migrating from an in-memory repository to JDBC?
8. Why is passing a conversation ID alone insufficient to guarantee access control?
9. If an LLM turn completes its response but the repository write fails, how should the system represent and handle that state?
10. What is the difference between a message repository and semantic memory backed by `VectorStore`?

**Remember:** `ChatMemoryRepository` answers **"where are messages stored and read?"**; `ChatMemory` answers **"which messages are retained and returned by memory?"**; and the Advisor answers **"when is memory fetched, injected into the prompt, and updated after a turn?"**. Swapping the backend changes durability, but does not automatically change the window policy, access control, token budget, or consistency requirements. Designing this boundary properly is the foundation for deploying Spring AI Memory Advisors safely and sustainably in production.
