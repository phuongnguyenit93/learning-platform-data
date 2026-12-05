# MongoChatMemoryRepository and Supported Version Conditions in Spring AI

## 1. Why Check Versions Before Using MongoDB for Chat Memory?

A Spring AI application often needs to remember previous questions and responses to handle the next conversation turn. If history is only stored in a single JVM's RAM, memory may be lost when the application restarts or when requests are routed to another instance. MongoDB is a durable storage option shared across instances and fits systems already operating a document database.

Example:

```text
Conversation thread-101
User:      I am building a course-advising assistant with Spring AI.
Assistant: You can use ChatClient combined with a Memory Advisor.
User:      Which solution should I use to store conversations?
```

To answer the last question accurately, the application must read the right history for `thread-101`, select the appropriate messages, inject them into the prompt, and persist the new turn. Spring AI organizes this flow through `ChatClient`, a Memory Advisor, `ChatMemory`, and `ChatMemoryRepository`. **`MongoChatMemoryRepository`** is a repository implementation backed by MongoDB, but this class does not exist in every Spring AI version and also has limitations on which message types are stored.

This lesson belongs to the **NoSQL Storage** chapter in the **SPRING_AI_MEMORY_ADVISORS** module, covering conversation context management with `ChatMemory`, `ChatMemoryRepository`, and `ChatClient`-attached Advisors, bounding the context window, combining semantic retrieval via a Vector Store, and controlling privacy, cost, and consistency.

After this lesson, you will be able to:

- Identify which versions include `MongoChatMemoryRepository` and select the right artifact, package, and initialization method.
- Connect the MongoDB repository with `MessageWindowChatMemory` and `MessageChatMemoryAdvisor`.
- Understand storage/retrieval by `conversationId`, message ordering, and window policies.
- Configure MongoDB indexes/TTL appropriately for **each version**.
- Recognize limitations around tool-call messages and the shift toward Session Memory.
- Practice testing restarts, multi-instance setups, concurrent updates, authorization, and data deletion.

## 2. Which Layer Does MongoChatMemoryRepository Live In?

```mermaid
flowchart TD
    U[User] --> S[Authentication and Authorization API]
    S --> C[ChatClient]
    C --> A[MessageChatMemoryAdvisor]
    A --> M[MessageWindowChatMemory]
    M <--> R[MongoChatMemoryRepository]
    R <--> DB[(MongoDB)]
    A --> L[ChatModel]
    L --> A
    A --> C
    C --> S
```

| Component | Responsibility | What not to assume |
| --- | --- | --- |
| `ChatClient` | Builds prompts and invokes the model through Advisors | Does not guarantee durable memory by itself |
| `MessageChatMemoryAdvisor` | Reads history, merges context, updates messages | Does not provide a database unless configured |
| `ChatMemory` | API for managing messages by `conversationId` | Does not necessarily keep the entire transcript from the start |
| `MessageWindowChatMemory` | Enforces a window policy based on `maxMessages` | A message limit is not a token limit |
| `ChatMemoryRepository` | API for reading/writing memory state | Not a Vector Store |
| **`MongoChatMemoryRepository`** | Uses MongoDB as the message store for `ChatMemory` | Does not automatically save all tool calls or media |
| Vector Store | Retrieves information by semantics | Does not replace ordered history by ID |

`MongoChatMemoryRepository` enables sharing memory state across processes when they access the same MongoDB instance. However, **MongoDB only stores the messages that the memory policy decides to retain**. If `MessageWindowChatMemory` evicts older messages, the repository cannot restore them unless the application stores them elsewhere.

## 3. Version Support Conditions in Spring AI

This is the core point of this lesson. According to the official Javadoc, `MongoChatMemoryRepository` carries the **`Since: 1.1.0`** marker, in package:

```java
import org.springframework.ai.chat.memory.repository.mongo.MongoChatMemoryRepository;
```

| Version | Status and approach |
| --- | --- |
| **Spring AI 1.0.x** | Do not assume the 1.1 Mongo repository class exists. If forced to stay on 1.0, consider a custom adapter or a planned upgrade. |
| **Spring AI 1.1.x** | Includes `MongoChatMemoryRepository` in the package above. Use dependencies from the same 1.1 line and check the Javadoc for your exact patch version. |
| **Spring AI 2.0.x** | Continues supporting the MongoDB repository and the `spring-ai-starter-model-chat-memory-repository-mongodb` starter. Differences from older versions in underlying configuration, compatibility, and message ordering must be verified. |
| **Spring AI 2.1.x** | The 2.1 documentation marks `ChatMemory`, repositories, and `MessageChatMemoryAdvisor` as **deprecated as of 2.1.0**; the new direction is **Session Memory**. Legacy Mongo Chat Memory remains documented for existing apps. |
| **Spring AI 3.0+, per the 2.1 roadmap** | Legacy APIs are scheduled for removal. Before upgrading, verify which Session repositories are actually shipped in the release and check official migration guides. |

The 2.1 documentation notes plans to add a Session store for MongoDB before removing legacy modules. **"Planned" does not mean released**. For applications needing full tool-call persistence, current documentation recommends Session Memory and the **JDBC session repository**, which supports those message types.

Never conclude an artifact works simply from reading an example in another version's docs. Verify all of the following together:

1. The resolved Spring AI BOM version.
2. Compatible Spring Boot and Java versions for that Spring AI line.
3. The starter artifact name in the dependency tree.
4. That the `MongoChatMemoryRepository` package/class exists in the actual JAR.
5. Whether the project uses the legacy `ChatMemory` API or the new `Session Memory` API.
6. Whether release notes changed message handling, properties, serializers, or schema.

Example dependency check in a Maven project:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
```

Or Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

If the IDE reports `Cannot resolve symbol MongoChatMemoryRepository`, first inspect **version, starter, import, and BOM**; do not hastily create a same-named class that masks the root cause.

## 4. Adding the Right MongoDB Chat Memory Starter

For a version confirmed to include the MongoDB repository and a matching Spring AI BOM:

**Maven:**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-mongodb</artifactId>
</dependency>
```

**Gradle:**

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-mongodb'
}
```

Neither snippet specifies a version because they assume a BOM/dependency management aligns Spring AI versions. Without a BOM, specify compatible versions explicitly. Avoid pairing a `spring-ai-chat-client` from one release line with a MongoDB repository from another.

You also need an **actual chat model starter** to call a model. The Mongo Chat Memory starter handles memory only; it does not provide a model, API key, or a running MongoDB server.

## 5. Configuring the MongoDB Connection According to Spring Boot Version

MongoDB URI properties changed between Spring Boot 3 and Spring Boot 4.

**Spring Boot 3.x:**

```yaml
spring:
  data:
    mongodb:
      uri: mongodb://localhost:27017/spring_ai_chat
```

**Spring Boot 4.x:**

```yaml
spring:
  mongodb:
    uri: mongodb://localhost:27017/spring_ai_chat
```

This is an unauthenticated local learning example. In deployed applications, load the URI/credentials from a secret manager or environment variables, enable TLS, and use a least-privilege account. **Never put real passwords in Git repositories or logs.**

Spring Boot 4 moved many MongoDB properties from `spring.data.mongodb.*` to `spring.mongodb.*`. Do not configure both assuming one will surely take effect; match the Boot line paired with your chosen Spring AI version.

## 6. Auto-configuration vs. Manual Creation of MongoChatMemoryRepository

### 6.1. Using the auto-configured repository

When the starter, Mongo connection, and auto-configuration are active, Spring AI can instantiate `MongoChatMemoryRepository`. You only need `ChatMemoryRepository` to build the memory:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MongoChatMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("You are a Spring AI assistant; answer in English.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

This snippet follows the **legacy ChatMemory** API for supported versions. It assumes `ChatClient.Builder` is configured by a chat model starter and the repository bean exists. If Spring Boot/Spring AI auto-configures another `ChatMemory`, avoid creating conflicting beans or inadvertently wiring the client to a different instance.

### 6.2. Manual initialization with MongoTemplate

Official documentation supports the builder:

```java
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.mongo.MongoChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.MongoTemplate;

@Configuration
class ManualMongoRepositoryConfig {

    @Bean
    ChatMemoryRepository mongoChatMemoryRepository(MongoTemplate mongoTemplate) {
        return MongoChatMemoryRepository.builder()
                .mongoTemplate(mongoTemplate)
                .build();
    }
}
```

Manual creation is useful if your application requires strict bean control or uses a customized `MongoTemplate`. **Do not manually define a bean alongside an equivalent auto-configured bean** unless you understand conditional checks and how Spring DI resolves beans.

Do not confuse `MongoTemplate` with the memory repository: `MongoTemplate` is the Spring Data component for accessing MongoDB; `MongoChatMemoryRepository` uses it to implement `ChatMemoryRepository`.

### 6.3. Passing conversationId per request

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

class LearningAssistant {

    private final ChatClient chatClient;

    LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String reply(String conversationId, String question) {
        // Caller must authenticate and verify conversation ownership.
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` is an **Advisor parameter key**; it is not proof that the caller owns the conversation. One `ChatClient` can serve many conversations, but the right ID must be supplied on **every call**.

## 7. Read and Write Lifecycle with MongoDB

```mermaid
sequenceDiagram
    autonumber
    participant U as User API
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as MongoChatMemoryRepository
    participant DB as MongoDB
    participant L as ChatModel
    U->>C: verified question and conversationId
    C->>A: Advisor context
    A->>M: get(conversationId)
    M->>R: findByConversationId(id)
    R->>DB: Query messages
    DB-->>R: Stored data
    R-->>M: Message list
    M-->>A: History remaining in memory
    A->>L: Prompt augmented with history
    L-->>A: Assistant response
    A->>M: Update messages to store
    M->>R: saveAll(id, memory state)
    R->>DB: Persist conversation state
    A-->>C: Result
    C-->>U: Response
```

The diagram shows the **common logical flow**. Exact timing of user input writes, streaming behavior, and error handling depend on the Advisor and version; do not infer that a response received by the client guarantees MongoDB persisted all data successfully.

Javadoc describes the following methods on `MongoChatMemoryRepository`:

| API | Meaning |
| --- | --- |
| `findByConversationId(id)` | Retrieves the message list for a conversation |
| `saveAll(id, messages)` | **Replaces** the stored message list with the provided list |
| `deleteByConversationId(id)` | Deletes data associated with the conversation ID |
| `findConversationIds()` | Lists IDs stored by the repository |

Specifically, `saveAll` is a **replace**, not an append-only log. If you need a full transcript for auditing, build a separate transcript store with explicit write/delete rules instead of assuming `MongoChatMemoryRepository` keeps every message from the start of the conversation.

## 8. Message Ordering Across Upgrades

Memory sent to the model requires a sensible chronological order:

```text
User1 -> Assistant1 -> User2 -> Assistant2 -> ...
```

Current documentation describes the Mongo repository as reading **oldest first, newest last**, based on timestamp. Spring AI upgrade notes also mention a bug in earlier versions that returned **newest first, oldest last**, which has since been fixed.

If a project previously used a workaround:

```java
List<Message> messages = repository.findByConversationId(id);
Collections.reverse(messages);
```

be sure to **re-verify after upgrading**. If the newer version already returns the right order, `reverse` will scramble the prompt. Never leave a hardcoded `reverse` in place without verifying the installed version and actual behavior.

An effective test is saving U1,A1,U2,A2,U3,A3, reading them back, and asserting the exact list order before assembling a prompt. When two requests for the same conversation run concurrently, timestamps alone are insufficient to guarantee the expected business order.

## 9. MongoDB Indexes, Collection, and TTL

Spring AI documentation describes the `ai_chat_memory` collection and the property controlling index creation:

```properties
spring.ai.chat.memory.repository.mongo.create-indices=true
```

The documented default for this property is `false`. When enabled, index creation/update permissions are required; verify deployment impact, especially when changing TTL.

### TTL vs. maxMessages

| Mechanism | Bounded by | Effect |
| --- | --- | --- |
| `MessageWindowChatMemory.maxMessages(12)` | Message count | May drop older messages when updating memory |
| MongoDB TTL index | Document lifetime | MongoDB cleans up documents eligible for expiration |
| Token budget | Tokens in the model request | Determines how much context can actually be sent |
| Transcript retention | Separate archive policy | Retains/deletes complete records per business rules |

**TTL format requirements depend on the version**: Spring AI 2.0 documentation describes values in **seconds**, while 2.1 documentation describes **`Duration`** values such as `30d`. Do not reuse a single TTL config snippet across all releases.

For example, in the 2.1 documentation line supporting `Duration`:

```properties
spring.ai.chat.memory.repository.mongo.create-indices=true
spring.ai.chat.memory.repository.mongo.ttl=30d
```

For release lines accepting seconds, configure the value according to that version's property metadata. The 2.1 documentation notes `ttl=0` means no expiration; TTL operates via indexes and requires appropriate index creation.

MongoDB TTL cleans up data **asynchronously**; exact second-level deletion is not guaranteed. Changing TTL settings may cause indexes to be recreated. Before deploying to production, verify the collection, indexes, and startup logs.

Even after a document is deleted from MongoDB, copies may remain in caches, logs, backups, transcript archives, summaries, or a Vector Store. **TTL does not replace system-wide data deletion workflows.**

## 10. Data Limitation: Tool-Call Messages May Be Lost

This is a critical limitation of the legacy `MongoChatMemoryRepository`. Current Spring AI documentation warns that it **does not support tool call messages**: `AssistantMessage` instances containing tool calls and `ToolResponseMessage` instances may be **silently filtered out when saving**, and will not appear when reading history back.

A tool-using flow:

```text
UserMessage:         Check order 102.
AssistantMessage:    [tool call: orderService.lookup(102)]
ToolResponseMessage: {status: DELIVERED}
AssistantMessage:    The order has been delivered.
```

If the system only preserves the question and final response, it cannot faithfully reconstruct tool invocations and intermediate results from `ChatMemoryRepository`. This impacts applications requiring auditing, transaction automation, or decision verification.

Options to handle this:

- For simple text Q&A chatbots, accept the storage scope once tested.
- For applications needing full tool-call persistence, evaluate **Session Memory** with a repository that truly supports all message types; 2.1 documentation recommends the **JDBC session repository**.
- If temporarily required to keep legacy Mongo, maintain a separate **tool execution log** tagged with `conversationId`, `requestId`, timestamp, and authorization metadata.
- Do not disguise tool results as fake `UserMessage` items to bypass serializer limits, as that breaks role boundaries.

Similarly, for images, files, or multimodal data, do not assume the repository stores every media payload or metadata entry. Test the full **write → read → replay** loop for the exact messages your app uses.

## 11. Changes in Spring AI 2.1 and Session Memory

Per the 2.1 documentation line, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and their auto-configurations are marked **deprecated as of 2.1.0**, slated for removal in 3.0.0. Spring AI is moving toward **Session Memory**.

Key distinctions for learners:

- **Deprecated** does not mean "the class disappeared immediately", but warns against building new long-term designs assuming it will remain indefinitely.
- Several Session stores are listed in documentation as **planned**; do not treat them as released until you verify the actual release and artifacts.
- Session Memory takes the approach of storing events and creating views to assemble prompts, making it suited for preserving full turn and tool integrity.
- When migrating, do not merely swap imports: verify stored data types, schemas, ordering, transcript compatibility, and data migration steps.
- For existing projects on legacy Mongo, whether to stay temporarily or migrate early must be based on business requirements and official release status.

### Choosing a solution by goal

| Requirement | Option to evaluate |
| --- | --- |
| 1.1/2.0 app needing text memory on MongoDB | `MongoChatMemoryRepository` if tests pass |
| Need full tool call / tool result persistence | Session Memory with a supporting repository, such as the JDBC session store |
| Need verbatim multi-year transcripts | Independent archive store separate from window memory |
| Need retrieval of distant past conversational knowledge | Separate Vector Store / retrieval pipeline with access control |
| Preparing for a Spring AI major version upgrade | Read upgrade notes and plan migration off legacy APIs |

Do not mistake MongoDB Chat Memory Repository for MongoDB Vector Store: **one retrieves history by conversation ID, while the other retrieves passages by semantic relevance**.

## 12. Durability and Consistency Do Not Come Automatically from MongoDB

MongoDB can provide persistence and replication, yet the application still has to handle two requests for the same conversation:

```text
A -> get(id) = H
B -> get(id) = H
A -> ChatModel -> answer A
B -> ChatModel -> answer B
B -> saveAll(id, H + B)
A -> saveAll(id, H + A)
```

Because `saveAll` replaces content, there is a risk of **lost updates** when overwriting state based on stale history. A database transaction around a single write does not wrap the entire "read history → call remote model → save response" cycle in one transaction.

When strict ordering is required:

1. Serialize requests by `conversationId` or use queues/locks.
2. Use versioning/optimistic concurrency if the storage architecture allows it.
3. Use `requestId` or an idempotency key to prevent duplicates during retries.
4. Design policies for model timeouts, client stream cancellations, or MongoDB write failures.
5. Test with **two instances** accessing the same database and monitor message ordering.

For true durability, also evaluate write concern/read concern, replica failover, backups, restores, and latency; a reachable database alone does not guarantee resilience across every failure mode.

## 13. Privacy and Conversation Isolation

Dangerous scenario: an API receives `conversationId` from the client and uses it directly to read MongoDB without verifying whether the caller is authorized to access that ID.

```mermaid
flowchart LR
    A[Authenticated request] --> B[Verify user/tenant permission for thread]
    B --> C{Allowed?}
    C -->|No| D[Reject]
    C -->|Yes| E[Map internal conversationId]
    E --> F[ChatClient + Advisor]
    F --> G[(MongoDB)]
```

`conversationId` is not an authorization token. Even random/UUID IDs must undergo server-side ownership checks. Read, write, list, export, and delete operations all require corresponding authorization policies.

Essential controls:

- Scope IDs by user/tenant and conversation thread; avoid shared default keys such as `"default"`.
- Use a least-privilege MongoDB account; keep credentials out of source code, logs, and exception messages.
- Apply encryption/TLS, backups, and environment-appropriate restrictions on personal data access.
- Define retention policies for `ChatMemoryRepository`, logs, vector indexes, summaries, and transcript archives.
- Never call `findConversationIds()` and return the full list to an unauthorized client.
- Avoid logging verbatim prompts/responses containing sensitive details; prefer metrics and non-identifying IDs.
- Past data loaded from MongoDB is context, not system instructions. Maintain role boundaries to mitigate prompt injection.

## 14. Observing Performance and Cost

MongoDB incurs read/write, index, backup, I/O, and storage costs. Using Mongo does not automatically keep model costs low.

| Metric | Meaning |
| --- | --- |
| `ChatMemory.get` latency | Latency of fetching history before calling the model |
| `saveAll` latency and failure rate | Reliability of saving turns for subsequent reads |
| Number of messages included in prompt | Length of recent history |
| Input/output tokens | Actual model cost |
| Conversation count, message count, and payload size | MongoDB storage capacity planning |
| TTL index / expired documents | Monitoring configured retention behavior |
| Concurrent updates per conversation | Detecting lost updates and out-of-order writes |
| Mongo connection pool / replica health | Capacity to handle concurrent requests |

`maxMessages(12)` is a message count limit, not "12 turns", and does not guarantee prompts stay below a specific token count. A single `UserMessage` can be huge; measure tokens at the model call layer, select RAG data prudently, and reserve output budget.

When scaling, optimize queries by conversation ID, verify actual indexes, and avoid loading an entire long transcript only to truncate it in the JVM. If full transcripts are required, use a separate store/lookup rather than relying on a short window as the sole primary record.

## 15. Hands-on Round-Trip and Version Verification

Use a dedicated test MongoDB instance and verify which repository class Spring DI provides. Never run `clear` or `deleteByConversationId` on real user data.

### Step 1: Verify version and bean

- Check the Spring AI BOM, Spring Boot version, and dependency tree.
- Confirm `MongoChatMemoryRepository` is on the classpath.
- Confirm the injected `ChatMemoryRepository` bean is actually Mongo-backed, not falling back to in-memory.
- Verify the MongoDB URI, database, collection, and access permissions.

### Step 2: Test direct read/write

```java
import java.util.List;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

class RepositoryProbe {

    private final ChatMemoryRepository repository;

    RepositoryProbe(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    void run(String testId) {
        repository.deleteByConversationId(testId); // Test ID only.

        repository.saveAll(testId, List.of(
                new UserMessage("Hello, I am learning Spring AI."),
                new AssistantMessage("Let's start with ChatMemoryRepository.")
        ));

        List<Message> loaded = repository.findByConversationId(testId);
        if (loaded.size() != 2
                || !(loaded.get(0) instanceof UserMessage)
                || !(loaded.get(1) instanceof AssistantMessage)) {
            throw new IllegalStateException("Wrong message round-trip");
        }
    }
}
```

This illustrates the legacy repository API. It verifies basic text messages, and does **not yet verify** tool calls, media, restart durability, or concurrency issues.

### Step 3: Verify persistence across restarts

Write test data, stop the application, and restart it against the same database. Read back the exact ID and distinguish data loss caused by **repository/connection** issues, **TTL**, or **window eviction**.

### Step 4: Verify ordering after upgrades

Save U1,A1,U2,A2,U3,A3; read back and assert order. Check whether existing code uses `Collections.reverse`. Only retain a workaround if you have verified the actual version still has the bug.

### Step 5: Verify tool messages and TTL

Create a test with a tool-call `AssistantMessage` and `ToolResponseMessage`; inspect what is saved and read back. Confirm the legacy repository exhibits the documented limitation. When testing TTL, confirm the index is created and account for asynchronous cleanup.

### Step 6: Verify authorization and concurrency

Send an ID belonging to another user: the backend must reject it before reading. Send two concurrent requests for the same ID to observe lost updates/ordering and design a safeguard. Simulate an HTTP retry with the same request ID to detect duplicate records.

### Step 7: Verify deletion scope

Delete only valid test conversations, then inspect the collection. If the system also maintains archives, vector stores, summaries, or logs, check their respective deletion scope; repository deletion does not automatically purge all copies.

## 16. Common Issues

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `MongoChatMemoryRepository` class not found | Using Spring AI 1.0, missing starter, or BOM mismatch | Version, artifact, package import |
| Cannot connect to MongoDB | Wrong URI/credentials/TLS or network issue | Version-appropriate Spring Boot property, connection logs |
| Data lost after restart | Using in-memory, wrong database, or evicted by TTL/window | Actual bean, ID, collection |
| History in reverse order | Older repository version or leftover manual `reverse` | Upgrade notes and chronology test |
| No TTL expiration | Missing TTL index, `create-indices` disabled, or wrong value | Mongo indexes, property binding |
| Tool messages missing | Unsupported by legacy Mongo repository | Tool round-trip probe, Session Memory alternatives |
| Two turns on the same ID overwrite each other | Competing replace updates | `saveAll`, concurrency control |
| User sees another user's conversation | Missing ID ownership check | Authorization/tenant scoping |
| IDE deprecation warnings in 2.1 | Legacy `ChatMemory` API slated for replacement | Session Memory migration plan |

## 17. Self-Check Questions

1. According to Javadoc, since which Spring AI version has `MongoChatMemoryRepository` existed?
2. In Spring AI 1.0.x, why shouldn't you copy the MongoDB repository import from 1.1?
3. What is the Maven/Gradle starter name for enabling MongoDB Chat Memory?
4. How does the MongoDB URI property differ between Spring Boot 3 and 4?
5. Is `saveAll` an append or a replace, and why does that matter when multiple requests share an ID?
6. How does `MessageWindowChatMemory.maxMessages` differ from MongoDB TTL?
7. Why can durable MongoDB storage still lack very old messages?
8. What limitation do tool calls and `ToolResponseMessage` face with the legacy Mongo repository?
9. Why can't `ChatMemory.CONVERSATION_ID` replace authorization checks?
10. What must be verified before adopting MongoDB Session Memory in a future release?

## 18. Implementation Summary

`MongoChatMemoryRepository` is the MongoDB implementation of `ChatMemoryRepository`, available since **Spring AI 1.1.0**, for storing and retrieving messages by `conversationId`. In applications using `ChatClient` and `MessageChatMemoryAdvisor`, it provides a store capable of surviving restarts, but **actual persistence behavior depends on the version, `ChatMemory` policy, and message types**.

Using MongoDB does not automatically provide infinite transcripts, a Vector Store, ordered concurrent writes, or access control. In particular, verify tool-call message limitations and the migration path from legacy `ChatMemory` to Session Memory in the 2.1 line.

A reliable choice is one verified on the **exact version**, backed by tests for **round-trip**, **restart**, **two instances**, **TTL/indexes**, **concurrency**, **authorization**, **deletion**, and **cost**.

## Official Documentation for Version Cross-Reference

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): Mongo repository, tool-call limitations, and 2.1 deprecation notes.
- [Spring AI Javadoc – MongoChatMemoryRepository (1.1.4)](https://docs.spring.io/spring-ai/docs/1.1.4/api/org/springframework/ai/chat/memory/repository/mongo/MongoChatMemoryRepository.html): package, API, `Since: 1.1.0`.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): behavior changes, message ordering, and migration.
- [Spring AI – Chat Memory Repositories, 2.1 line](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): Duration-based TTL and MongoDB indexes.
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): MongoDB property prefix changes.

*Code examples use the legacy ChatMemory API of supported lines. Before running in production or upgrading, verify against the official API and documentation of your installed version.*
