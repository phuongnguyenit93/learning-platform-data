# Distinguishing Built-In Repositories from External Extensions Like Cosmos DB

## 1. Lesson Objectives

A Java learning assistant application needs to remember conversations even when the user closes the browser or the Spring Boot service restarts. To achieve this, the application can persist messages using `ChatMemoryRepository`. Beyond relational databases via JDBC, Spring AI also supports several NoSQL stores.

When browsing documentation, you may encounter `MongoChatMemoryRepository`, `CassandraChatMemoryRepository`, `Neo4jChatMemoryRepository`, `RedisChatMemoryRepository`, and `CosmosDBChatMemoryRepository`. They all serve conversation storage, yet **they do not belong to the same release package and are not directly maintained by the same team**. This difference affects dependencies, configuration, version support, and operational ownership.

After this lesson, you will be able to:

- Distinguish **repositories built into the Spring AI project** from **repositories provided by external modules**.
- Explain why Azure Cosmos DB once appeared inside Spring AI but is now distributed by the Azure Cosmos DB team.
- Choose the right dependencies and configuration style for MongoDB or Cosmos DB.
- Use both repository types through the `ChatMemoryRepository` interface and wire them into `ChatMemory`/`MessageChatMemoryAdvisor`.
- Establish evaluation criteria for compatibility, data durability, authorization, cost, and message-type persistence.
- Distinguish chat memory storage from a Vector Store used for semantic retrieval.

This lesson belongs to the **NoSQL Storage** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, where `ChatMemory`, `ChatMemoryRepository`, and Advisors collaborate to maintain context for `ChatClient`.

## 2. How Do "Built-In" and "External" Differ?

**Built-in repositories** are implementations released and documented within the module suite maintained directly by the Spring AI project. You add the corresponding starter, configure the data store connection, and can leverage auto-configuration if supported by your version.

**External extensions** are libraries maintained by another team that implement Spring AI's interface. They can still provide Spring Boot auto-configuration, builders, and full read/write operations. "External" refers to **maintenance and release origin**, and does not imply you must write the repository manually.

~~~mermaid
flowchart TD
    API["ChatMemoryRepository<br/>Spring AI interface"]
    API --> B["Spring AI-maintained implementations"]
    API --> X["Externally maintained implementations"]
    B --> M["MongoChatMemoryRepository"]
    B --> C["CassandraChatMemoryRepository"]
    B --> N["Neo4jChatMemoryRepository"]
    B --> R["RedisChatMemoryRepository"]
    X --> D["CosmosDBChatMemoryRepository<br/>Azure Cosmos DB team"]
    API --> CM["ChatMemory<br/>e.g., MessageWindowChatMemory"]
    CM --> A["MessageChatMemoryAdvisor"]
    A --> CC["ChatClient"]
~~~

Comparison table:

| Criterion | Built-in repository | External repository like Cosmos DB |
|---|---|---|
| Source maintenance | Spring AI project | Extension development team/organization |
| Typical Maven groupId | `org.springframework.ai` | `com.azure.spring.ai` for the current Cosmos DB extension |
| Release cycle | Follows the corresponding Spring AI release | Has its own versioning and release schedule |
| Integration API | Implements `ChatMemoryRepository` | Also implements `ChatMemoryRepository` within compatible versions |
| Auto-configuration | Usually includes a Spring AI starter | May ship its own extension auto-configuration module |
| Connection configuration | Repository and underlying database properties | Properties defined by the extension |
| Compatibility responsibility | Follow Spring AI release notes | Must verify **both** Spring AI and the extension |
| Requires running a data service? | Yes, unless using an in-memory store | Yes, e.g., an Azure Cosmos DB account and proper permissions |

**Do not infer that "built-in" means the database is embedded or pre-installed.** Even when using the official MongoDB starter, you still need a running MongoDB server, connection config, accounts, and required permissions.

## 3. Special Version Notes on Spring AI and Cosmos DB

Integration status can **change between versions**:

1. In some Spring AI 1.x releases, docs and APIs listed Azure Cosmos DB modules under the `org.springframework.ai` namespace.
2. **Since Spring AI 2.0.0-M7**, the Cosmos DB modules for Vector Store and Chat Memory along with their auto-configuration/starters **were moved out of the Spring AI project**. The Azure Cosmos DB team now maintains them as independent modules.
3. Spring AI **2.1.0** documentation still displays `CosmosDBChatMemoryRepository` in the repository section, but explicitly notes it is an **external module**; appearing on the official documentation page does not mean it ships inside Spring AI's starter suite.
4. Starting from **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and traditional chat memory repositories are marked **deprecated**, scheduled for removal in **3.0.0** in favor of **Session Memory**. This is a roadmap notice, not a statement that all 2.1 apps using them stop working immediately.

For example, if you use Spring AI 2.x and copy an old Cosmos DB Maven dependency with groupId `org.springframework.ai` from a 1.x tutorial, that artifact may not exist in your chosen release line. Consult the current maintainer's documentation for Maven coordinates and the compatibility matrix.

**Practical rule:** always verify **Spring AI version + Spring Boot version + extension version + Java version** before configuring. Documentation for Cosmos DB extension v1.0.0 lists Java 21+, Spring Boot 4.1+, and Spring AI 2.0+; verify the exact matrix for the release you plan to deploy.

## 4. NoSQL Repositories Built Into Spring AI

According to Spring AI 2.1.0 documentation, representative built-in NoSQL repositories include:

| Repository | Data store type | Starter dependency (groupId `org.springframework.ai`) | Operational notes |
|---|---|---|---|
| `MongoChatMemoryRepository` | MongoDB, document | `spring-ai-starter-model-chat-memory-repository-mongodb` | Uses Spring Data MongoDB; supports configurable TTL and index creation |
| `CassandraChatMemoryRepository` | Apache Cassandra, wide-column | `spring-ai-starter-model-chat-memory-repository-cassandra` | Supports TTL; requires an appropriate keyspace and CQL connection |
| `Neo4jChatMemoryRepository` | Neo4j, graph | `spring-ai-starter-model-chat-memory-repository-neo4j` | Stores conversations as nodes/relationships; manage labels and indexes |
| `RedisChatMemoryRepository` | Redis Stack, key/JSON document | `spring-ai-starter-model-chat-memory-repository-redis` | Requires Redis Stack with Redis Query Engine and RedisJSON; supports TTL/indexes |

`JdbcChatMemoryRepository` is also a built-in repository, but uses a **relational** database and therefore is not in the NoSQL group above.

### 4.1. MongoDB: an intuitive option for conversational data

MongoDB stores data as documents. In Spring AI, you can use the starter to auto-configure `MongoChatMemoryRepository` or use the builder with `MongoTemplate`:

~~~java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.mongo.MongoChatMemoryRepository;
import org.springframework.data.mongodb.core.MongoTemplate;

// mongoTemplate is configured and provided by Spring Data MongoDB.
ChatMemoryRepository repository = MongoChatMemoryRepository.builder()
    .mongoTemplate(mongoTemplate)
    .build();
~~~

This snippet illustrates the repository creation API; in Spring Boot, you place it in a `@Bean` method or simply inject the starter's auto-configured bean. Avoid registering two repository beans without intentionally selecting which one is active.

For long-term persistence, define connection settings, indexes, TTL, and backups. Data in MongoDB differs from the transcript shown in the UI if `ChatMemory` applies a window limit.

### 4.2. Cassandra: distributed data and TTL

`CassandraChatMemoryRepository` fits systems already operating Cassandra that want to leverage Cassandra's distribution, availability, or TTL. You must define the keyspace, table, data types, and message retention period.

Setting a TTL is a **storage retention** policy, not an automatic history summarization feature. Once messages expire, subsequent requests cannot rely on those deleted messages for context.

### 4.3. Neo4j: storing messages in a graph

`Neo4jChatMemoryRepository` uses nodes and relationships to represent conversations. It is a good fit if the application already runs Neo4j and wants to manage conversations on the same platform. Node labels, conversation ID indexes, and message ordering must be properly configured.

Having a graph database **does not mean** Spring AI automatically extracts semantic relationships, creates entities, or builds a knowledge graph from conversations. The repository primarily reads and writes messages per its contract.

### 4.4. Redis Stack: fast access and time-to-live

`RedisChatMemoryRepository` uses Redis Stack with RedisJSON and Redis Query Engine, supporting TTL and optional advanced query capabilities. If using Redis purely as a transient cache, define expiration, persistence, and recovery strategies aligned with real requirements.

**Do not equate the Redis Stack chat repository with any barebones Redis instance.** Several repository features require modules and indexes that the target Redis server must support.

### 4.5. Message type support limitations

An easily overlooked point: in the legacy `ChatMemoryRepository` line, Spring AI 2.1 docs warn that implementations such as **MongoDB, Cassandra, and JDBC** may **silently drop** `AssistantMessage` instances containing tool calls and `ToolResponseMessage` instances during save. Therefore, do not test only USER/ASSISTANT text round-trips; if your assistant uses tools, test round-trips with the actual message types used.

In the Session Memory line, docs recommend the JDBC session repository when full support for all message types is required. Capabilities of other backends, especially external extensions, must be verified from their documentation and hands-on tests; never assume identical behavior merely because they implement the same interface.

## 5. Cosmos DB: API-Compatible but Independently Distributed

### 5.1. Which project owns this repository?

In Spring AI 2.x, `CosmosDBChatMemoryRepository` is distributed through **Spring AI Azure Cosmos DB**, maintained by the **Azure Cosmos DB team**. It supports **Azure Cosmos DB for NoSQL** and implements Spring AI's `ChatMemoryRepository` contract to store and read messages by conversation ID.

Consequently, both of the following statements can be true simultaneously:

- `CosmosDBChatMemoryRepository` **is compatible with Spring AI's ChatMemory architecture** within the version matrix supported by the extension.
- Its current release code and dependency **belong to an external project** outside Spring AI, even though Spring AI documentation links to it.

This matters when troubleshooting: bugs in the `ChatMemory`/Advisor layer versus issues in the Cosmos SDK, partitioning, authentication, or auto-configuration may require consulting two documentation sources and two maintainer teams.

### 5.2. Cosmos DB Chat Memory and Vector Store are two distinct modules

The Cosmos DB project provides separate modules for:

| Feature | Usage |
|---|---|
| **Chat Memory Repository** | Stores/reads `Message` sequences by conversation ID for conversational context |
| **Vector Store** | Stores `Document` embeddings and runs similarity search for relevant information |
| **Chat Memory Auto-Configuration** | Creates the repository bean from Spring Boot properties |
| **Vector Store Auto-Configuration** | Configures connections and the vector store via its own properties |

**Installing the Chat Memory module does not automatically create a Vector Store or embeddings.** If your application needs semantic memory, you must explicitly design vector storage/search, access control, and prompt injection of retrieved results.

### 5.3. How data is partitioned

The extension documentation uses **`/conversationId`** as the default partition key path for the chat memory container. This design groups data by conversation and optimizes per-ID operations.

However, **a partition key does not replace application-layer authorization**. User A must never be allowed to pass User B's conversation ID and read User B's messages. In multi-tenant systems, actively enforce access control, ensure ID uniqueness, and review partitioning strategy if conversation volume or skew changes significantly.

## 6. Lab 1: Built-In Repository via MongoDB Starter

This example targets **Spring AI 1.x/2.x lines supporting `ChatMemoryRepository`**, using Spring Boot and an accessible MongoDB instance. Do not include both MongoDB and Cosmos DB repository starters in the same demo without explicit bean selection.

### 6.1. Maven dependency

When using a Spring AI BOM matching Spring Boot, add:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-mongodb</artifactId>
</dependency>
~~~

This starter provides `MongoChatMemoryRepository` integration within Spring AI. You still need to configure the MongoDB connection, credentials, and environment-specific permissions.

### 6.2. Using the repository via the shared interface

Once Spring creates the bean, application code can depend solely on `ChatMemoryRepository`:

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.stereotype.Service;

@Service
public class StoredConversationService {

    private final ChatMemoryRepository repository;

    public StoredConversationService(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public void writeExample() {
        repository.saveAll("study-session-001", List.of(
            new UserMessage("I want to learn about Spring AI."),
            new AssistantMessage("We will start with ChatMemory.")
        ));
    }

    public List<Message> readExample() {
        return repository.findByConversationId("study-session-001");
    }
}
~~~

Call `writeExample()` once, then `readExample()`. You should receive a list of two messages in the written order. After restarting the application, if connected to the same database and data has not been deleted or expired, `readExample()` can still retrieve both messages.

**Remember that `saveAll` replaces the current list**, rather than appending a single message to the end. To manage windows and append history, use `ChatMemory.add(...)` according to your `ChatMemory` policy.

## 7. Lab 2: External Repository via Azure Cosmos DB

The steps below are based on **Azure Cosmos DB extension v1.0.0** documentation. This is separate from the MongoDB lab above; choose one repository to configure for the demo application.

### 7.1. Maven dependency published by the Azure Cosmos DB team

To use dedicated **auto-configuration** for Cosmos DB chat memory:

~~~xml
<dependency>
    <groupId>com.azure.spring.ai</groupId>
    <artifactId>spring-ai-autoconfigure-model-chat-memory-repository-cosmos-db</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

This module transitively pulls in `spring-ai-model-chat-memory-repository-cosmos-db` from the same project. If configuring manually instead of using auto-configuration, you can depend directly on the implementation module. **Do not reuse groupId `org.springframework.ai` for current Cosmos DB dependencies.**

The value `1.0.0` here is the version published in the external documentation; **it does not mean it matches your Spring AI version**. Check Java, Spring Boot, Spring AI requirements, and the extension's release notes before deploying to production.

### 7.2. Spring Boot configuration

Example `application.yml`:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          cosmosdb:
            endpoint: ${COSMOS_DB_ENDPOINT}
            database-name: springai
            container-name: chat_memory
            connection-mode: gateway
            partition-key-path: /conversationId
~~~

`COSMOS_ENDPOINT` is the service address supplied via an environment variable, such as your Azure Cosmos DB account endpoint. According to extension documentation, when **`key` is not configured**, auto-configuration uses **`DefaultAzureCredential`**; prepare Azure Identity and appropriate RBAC permissions accordingly.

For learning environments needing key-based auth, the extension also provides `spring.ai.chat.memory.repository.cosmosdb.key`. Never commit real keys to repositories, public docs, or logs; use a secret manager or environment variables.

The extension documentation notes that auto-configuration can create the database/container if they do not yet exist. This depends on the permissions of the connecting identity. In production, consider provisioning resources and create/delete permissions via dedicated infrastructure-as-code pipelines.

### 7.3. Injecting the repository and verifying

With valid dependencies, configuration, and access permissions, Spring Boot creates a `CosmosDBChatMemoryRepository` bean. The `StoredConversationService` class from the MongoDB section continues working **without changing its `saveAll`/`findByConversationId` calls**, because it depends only on `ChatMemoryRepository`.

The difference lies in **dependencies, auto-configuration, credentials, and storage target**, not in the core read/write contract used by the service.

When switching backends, re-run read/write checks and inspect the actual bean instance injected. Take extra care if the project has multiple `ChatMemoryRepository` beans; Spring cannot infer your business intent automatically in ambiguous setups.

### 7.4. Manual configuration without auto-configuration

The extension also provides an example creating `CosmosDBChatMemoryRepository` from an Azure Cosmos DB client and explicit config:

~~~java
// Classes belong to the extension and Azure SDK and require corresponding dependencies.
// The snippet below illustrates initialization in Java configuration code.
CosmosAsyncClient client = new CosmosClientBuilder()
    .endpoint(cosmosEndpoint)
    .credential(new DefaultAzureCredentialBuilder().build())
    .gatewayMode()
    .buildAsyncClient();

ChatMemoryRepository repository = CosmosDBChatMemoryRepository.create(
    CosmosDBChatMemoryRepositoryConfig.builder()
        .withCosmosClient(client)
        .withDatabaseName("springai")
        .withContainerName("chat_memory")
        .build()
);
~~~

Key imports per the extension docs:

~~~java
import com.azure.cosmos.CosmosAsyncClient;
import com.azure.cosmos.CosmosClientBuilder;
import com.azure.identity.DefaultAzureCredentialBuilder;
import com.azure.spring.ai.chat.memory.repository.cosmosdb.CosmosDBChatMemoryRepository;
import com.azure.spring.ai.chat.memory.repository.cosmosdb.CosmosDBChatMemoryRepositoryConfig;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
~~~

`cosmosEndpoint` is a variable receiving the endpoint from application configuration; it is not a hardcoded Spring AI constant. This illustrative code is valid only when the SDK and extension are compatible, the application has Cosmos DB permissions, and client lifecycle is properly managed.

If you are using the auto-configuration starter, **do not** add this manual configuration block.

## 8. Same ChatMemory and Advisor Across Compatible Repositories

With a shared interface, the context management layer remains independent of storage technology:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConversationMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

Invocation example:

~~~java
String conversationId = "user-42:study-session-001";

chatClient.prompt()
    .user("I want to study Spring Boot on a 30-minute daily schedule.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String answer = chatClient.prompt()
    .user("How many minutes per day did I plan to study?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Both calls use the same ID to retrieve the same history. `MessageChatMemoryAdvisor` interacts only with `ChatMemory`, and `ChatMemory` delegates to whichever repository bean is injected: MongoDB or Cosmos DB depending on your chosen configuration.

**Note:** the `ChatMemory`/`MessageChatMemoryAdvisor` pattern here illustrates the legacy API covered in this learning module. On Spring AI 2.1+, account for the deprecation of these APIs and consider **Session Memory** for new designs.

Having a repository alone does not make `ChatClient` remember automatically; without attaching the Advisor or passing the right conversation ID, history will not be included in the model call.

## 9. Verifying the Contract Instead of Just Boot Success

An extension that looks compatible on paper still must be verified against the real backend.

### 9.1. Minimal read/write scenario

Using the injected `ChatMemoryRepository repository`, test:

~~~java
String a = "tenantA:conversation-101";
String b = "tenantB:conversation-202";

repository.saveAll(a, List.of(
    new UserMessage("I study on Monday."),
    new AssistantMessage("I have noted Monday.")
));

repository.saveAll(b, List.of(
    new UserMessage("I study on Friday.")
));

List<Message> messagesA = repository.findByConversationId(a);
List<Message> messagesB = repository.findByConversationId(b);

System.out.println(messagesA.size()); // Expected: 2
System.out.println(messagesB.size()); // Expected: 1

repository.deleteByConversationId(a);
System.out.println(repository.findByConversationId(a).isEmpty()); // true
~~~

To confirm **durability**, restart the application after writing and before deleting, reconnecting to the same database/container and ID. If the repository uses TTL or auto-expiration rules, record those conditions in your verification results.

### 9.2. Essential verification checks

| Check | Why is it needed? |
|---|---|
| CRUD by conversation ID | Verify `saveAll`, `findByConversationId`, and `deleteByConversationId` contract |
| Message order preservation | The model needs context ordered from oldest to newest |
| No cross-contamination between A and B | Prevent data leakage across conversations |
| Readable after restart | Confirm durable persistence rather than RAM |
| Save/read messages with metadata/tool calls/media | Detect message types stripped or altered during serialization |
| Handle concurrent requests for the same ID | Detect overwrites, lost updates, or duplicates |
| Read/delete permissions across tenants | Catch missing authorization checks |
| Monitor RUs/latency/indexes/TTL | Evaluate load, cost, and retention policies |

**Do not infer "supports all message types" from successfully reading back two plain text messages.** That is only a baseline check; tool-calling flows and multimodal payloads must be tested separately.

## 10. Common Repository Selection Mistakes

### 10.1. Seeing a name in docs and grabbing the wrong dependency

Mistake: assuming Cosmos DB still lives under `org.springframework.ai` in Spring AI 2.x. Remedy: read the **upgrade notes** and the maintainer's extension docs, then verify Maven coordinates and the version matrix.

### 10.2. Assuming external extensions lack auto-configuration

Mistake: manually wiring clients and beans even after installing the Azure Cosmos DB auto-configuration module. Remedy: choose one clear setup path, verify which bean is created, and avoid conflicting repository beans.

### 10.3. Assuming the same interface means identical behavior

The `ChatMemoryRepository` contract only defines basic operations. TTL, serialization, ordering, tool-call round-trip fidelity, auto-schema/container creation, query limits, and concurrency handling can differ. Remedy: run your business test suite against the exact backend and version.

### 10.4. Equating a conversation store with semantic memory

`ChatMemoryRepository` operates on messages by conversation ID. `VectorStore` searches relevant passages using embeddings. Using one data service like Cosmos DB for both features does not make them automatically share history, embeddings, or permissions. Remedy: design semantic storage/retrieval pipelines explicitly.

### 10.5. Expecting the repository to store all turns indefinitely

`MessageWindowChatMemory` can evict older messages to enforce context bounds. The NoSQL repository stores whatever the memory policy writes; it cannot recover dropped messages by itself. Remedy: if full transcripts are required, design a dedicated history/audit store with explicit retention/deletion controls.

### 10.6. Treating conversation ID as a security boundary

Partitioning by `/conversationId` or using hard-to-guess IDs is insufficient to authenticate users. Remedy: bind conversation IDs to server-side user/tenant identity, enforce authorization **before** invoking repository methods, encrypt/protect secrets, and avoid logging sensitive payloads.

## 11. Operational Considerations: Consistency, Privacy, and Cost

**Consistency:** conversations may be written across multiple application instances. If two requests read the same old history and write replacements, one update can be lost. Evaluate `saveAll` semantics, transactions/concurrency, retries, and message ordering on your chosen backend. Also update changed facts rather than leaving conflicting old and new information in model context.

**Privacy:** repositories can hold personal data or internal content. Restrict database permissions, isolate tenants, manage secrets, audit read/delete actions, set appropriate retention windows, and account for copies in caches, backups, logs, or Vector Stores. For Cosmos DB, Azure Identity/managed identity is generally preferable to embedding static keys in configuration files.

**Storage cost:** MongoDB incurs DB resource and index costs; Redis Stack requires RAM/retention planning; Cassandra and Neo4j incur cluster/index operational overhead; Cosmos DB charges for RUs alongside partitioning, throughput, deployment regions, and data storage. An option cheap in a demo may not scale economically across many tenants and long threads.

**Model cost:** moving to NoSQL does not shrink prompts. `maxMessages` limits **message count**, not tokens; RAG documents, system prompts, and long messages can still exceed the context window. Monitor tokens, latency, and answer quality independently of repository throughput.

**Scalability:** if semantic long-term memory is needed, pair a Vector Store and retrieval strategy with authorization, expiration, and clear data provenance. Do not resend entire histories simply because the backend can hold many documents.

## 12. Hands-On Exercises and Check Questions

### Exercise A — Compare release origins

Build a comparison table for MongoDB and Cosmos DB covering: Maven artifact name, groupId, maintainer, data store type, auto-configuration capability, version requirements, and documentation source. Explain why **both can be auto-configured** yet only one is a built-in repository in Spring AI 2.x.

### Exercise B — Verify the data contract

On either backend, save two messages for conversation A and one message for conversation B. Restart the application and verify:

1. A still contains its saved messages in order.
2. B never returns A's messages.
3. Calling `saveAll(A, List.of(newMessage))` replaces A's previous messages.
4. Deleting A makes subsequent queries for A return empty.
5. A user unauthorized for B is rejected **before** the repository is invoked.

### Exercise C — Wire the ChatClient flow

Attach the chosen repository to `MessageWindowChatMemory`, set `maxMessages(12)`, and configure `MessageChatMemoryAdvisor` on `ChatClient`. Run at least a two-turn conversation using the same conversation ID and inspect the history. Switch IDs to verify a fresh session does not inherit prior history.

### Self-check questions

- Why can a library outside Spring AI still implement `ChatMemoryRepository`?
- Starting from which version were Cosmos DB modules moved out of Spring AI, and what is the impact on dependencies?
- How does the Maven groupId of the current Cosmos DB extension differ from the MongoDB/Cassandra/Neo4j starters?
- If you want to use Azure Cosmos DB for embedding retrieval, is the Chat Memory module sufficient?
- Why must tool calls and metadata be verified after reading history back?
- Does the `/conversationId` partition key replace conversation ownership checks?
- When upgrading to Spring AI 2.1+, which API direction changes must be accounted for?

## 13. Summary

**Built-in** repositories such as MongoDB, Cassandra, Neo4j, and Redis are chat memory modules released by the Spring AI project; **`CosmosDBChatMemoryRepository`** in Spring AI 2.x is distributed as an **extension by the Azure Cosmos DB team**. Both groups can implement `ChatMemoryRepository` and be used through the same `ChatMemory`/Advisor abstractions within compatible version ranges.

The differences to verify are **maintenance origin, Maven coordinates, auto-configuration, version matrix, operations, and exact fidelity for all `Message` types**. Durable storage does not automatically replace authorization, context window management, full transcript archiving, or semantic memory via a Vector Store. For new projects on Spring AI 2.1+, account for the transition roadmap from legacy Chat Memory to **Session Memory**.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): built-in repositories and API status as of 2.1.0.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): relocation of Azure Cosmos DB modules to an independent project.
- [Spring AI Azure Cosmos DB — Overview](https://azurecosmosdb.github.io/spring-ai/docs/index.html): maintainers, modules, and version requirements.
- [Spring AI Azure Cosmos DB — Chat Memory](https://azurecosmosdb.github.io/spring-ai/docs/chat-memory.html): repository and manual configuration examples.
- [Spring AI Azure Cosmos DB — Chat Memory Auto-Configuration](https://azurecosmosdb.github.io/spring-ai/docs/chat-memory-autoconfigure.html): Maven dependency, configuration properties, and authentication.
