# Building JdbcChatMemoryRepository via Builder or Auto-Configuration

## 1. Objectives and Use Cases

A Spring Boot study assistant can use `InMemoryChatMemoryRepository` to remember messages within a single Java process. However, when the application restarts or runs across multiple instances, storing data solely in RAM is no longer sufficient to maintain conversations. With **JDBC**, Spring AI can store `Message` objects in a relational database and retrieve them by `conversationId`.

This lesson belongs to the **JDBC Storage** chapter in the **SPRING_AI_MEMORY_ADVISORS** module. The focus is on **two ways to build `JdbcChatMemoryRepository`**:

1. **Auto-configuration:** add the Spring AI JDBC memory starter, configure a `DataSource`, and let Spring create the repository.
2. **Manual creation via builder:** explicitly declare a bean using `JdbcChatMemoryRepository.builder()`, passing a `JdbcTemplate` and the appropriate dialect.

After completing this lesson, you will be able to set up dependencies, choose a schema initialization strategy, create a `ChatMemory` backed by the JDBC repository, integrate it with `ChatClient` via an Advisor, and verify data after an application restart. You will also understand the limits of persistent storage with respect to message windows, cost, privacy, and consistency.

> **Version scope:** The Java examples use the **Spring AI 1.x** API line with `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`. Starting in **Spring AI 2.1.0**, this API group is marked *deprecated* and scheduled for removal in 3.0.0 in favor of **Session Memory**. Confirm your project's exact version before copying examples or upgrading dependencies.

## 2. Understanding the Role of JDBC Memory

The diagram below shows the path of a message in an application using an Advisor:

~~~mermaid
flowchart TB
    U["User<br/>conversationId + question"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["MessageWindowChatMemory<br/>keeps up to maxMessages"]
    M <--> R["JdbcChatMemoryRepository"]
    R <--> J["JdbcTemplate / DataSource"]
    J <--> DB[("Relational database<br/>SPRING_AI_CHAT_MEMORY")]
    A <--> L["Chat Model"]
    L --> C
    C --> U
~~~

Different layers hold distinct responsibilities:

| Component | Role |
|---|---|
| `ChatClient` | Sends requests to the model and retrieves responses |
| `MessageChatMemoryAdvisor` | Reads/writes history while handling a ChatClient request |
| `ChatMemory`, e.g. `MessageWindowChatMemory` | Defines the policy for adding, reading, and evicting messages |
| `JdbcChatMemoryRepository` | Implements `ChatMemoryRepository`, storing and reading `Message` records via SQL |
| `JdbcTemplate` and `DataSource` | Connects to and executes SQL on the database management system |
| `JdbcChatMemoryRepositoryDialect` | Provides the SQL syntax tailored to the database in use |
| `conversationId` | Logical key isolating the history of each conversation |

**The repository stores messages; the Advisor decides when to inject messages into the prompt through ChatMemory.** If you only declare a repository without wiring a matching Memory Advisor into ChatClient, the model will not automatically see prior history.

**JDBC makes data survive beyond the application process.** It does not automatically preserve the full transcript: `MessageWindowChatMemory` can evict older messages according to `maxMessages`. If business requirements call for a complete record for UI display or auditing, use a dedicated history store alongside it.

## 3. Preparing Dependencies and Database

### 3.1. Choosing a database management system

Supported JDBC memory dialects in Spring AI vary by version, with common options including PostgreSQL, MySQL/MariaDB, SQL Server, and HSQLDB; newer releases add additional dialects. The following examples use **PostgreSQL** so you can easily compare auto-configuration and the manual builder.

Prepare a running PostgreSQL instance, a database for the application, and an account with sufficient privileges on the chat memory table. Never hardcode real passwords directly in source code.

### 3.2. Dependencies for auto-configuration

If your Maven project already manages Spring AI versions via a compatible BOM, add the starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Gradle equivalent:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
~~~

The JDBC memory starter serves the **repository**. To invoke a real Chat Model, the project also needs the corresponding model provider starter, such as OpenAI, Ollama, or another configured model. **You do not need to call an LLM** when testing repository persistence and retrieval on its own.

To construct it manually without starter auto-configuration, you can use the JDBC implementation artifact `org.springframework.ai:spring-ai-model-chat-memory-repository-jdbc` together with `spring-boot-starter-jdbc` and the JDBC driver. Ensure all artifacts share the same Spring AI release line; within a single application, pick one consistent way of registering beans.

## 4. Approach 1 — Spring Boot Auto-Configures JdbcChatMemoryRepository

### 4.1. Connection settings in application.yml

Example configuration for a learning environment with PostgreSQL:

~~~yaml
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/learning_ai}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always  # Only use in a demo environment you control
~~~

In a real application, set the environment variables `DB_URL`, `DB_USER`, and `DB_PASSWORD`; for example `DB_URL=jdbc:postgresql://localhost:5432/learning_ai`. Spring Boot resolves these at runtime, keeping passwords out of source control.

When the starter, a valid DataSource, and the auto-configuration conditions are met, Spring can provide a `JdbcChatMemoryRepository` bean and a `ChatMemory` bean using that repository. You do not need to write `new JdbcChatMemoryRepository(...)` or manually register all beans.

### 4.2. Receiving the Spring-managed bean

~~~java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.stereotype.Service;

@Service
public class MemoryRepositoryInspector {

    private final ChatMemoryRepository repository;

    public MemoryRepositoryInspector(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public boolean isJdbcRepository() {
        return repository instanceof JdbcChatMemoryRepository;
    }
}
~~~

The `ChatMemoryRepository` bean in this example should be JDBC when the starter and configuration are correct. If the check returns false, inspect whether the context contains multiple repository beans or a custom bean overriding it. Spring AI can fall back to an in-memory repository when no specialized repository is present.

### 4.3. Customizing the number of retained messages

To explicitly control the window size, register a `ChatMemory` bean using the Spring-managed repository:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }
}
~~~

This snippet **does not create JdbcChatMemoryRepository itself**: it accepts the repository provided by auto-configuration and defines the memory policy. If another custom `ChatMemory` bean exists in the project, keep only one matching bean or use a qualifier to avoid ambiguity.

`maxMessages(12)` means **12 Message objects**, not 12 Q&A turns or 12 tokens. Even though the repository persists to PostgreSQL, the window policy can still evict older messages.

## 5. Approach 2 — Manually Building the Repository with the Builder

When you need exact control over how the repository is instantiated, want to pin a specific dialect, or need to integrate with an existing `JdbcTemplate` setup, you can declare the bean manually.

### 5.1. Builder with JdbcTemplate and PostgreSQL dialect

~~~java
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.PostgresChatMemoryRepositoryDialect;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
public class ManualJdbcMemoryConfig {

    @Bean
    JdbcChatMemoryRepository jdbcChatMemoryRepository(JdbcTemplate jdbcTemplate) {
        return JdbcChatMemoryRepository.builder()
            .jdbcTemplate(jdbcTemplate)
            .dialect(new PostgresChatMemoryRepositoryDialect())
            .build();
    }
}
~~~

Here:

1. Spring Boot builds `JdbcTemplate` from the `DataSource`.
2. The builder accepts `JdbcTemplate` to execute SQL statements.
3. `PostgresChatMemoryRepositoryDialect` provides the SQL dialect for PostgreSQL.
4. `build()` returns a `JdbcChatMemoryRepository` that can be injected into `ChatMemory`.

**Do not declare a manual bean alongside an auto-configured bean of the same role without checking registration conditions.** In these examples, pick **one** approach to creating the repository and use it consistently throughout the application.

### 5.2. Builder with DataSource

The Spring AI 1.x builder also supports passing a `DataSource`:

~~~java
import javax.sql.DataSource;

import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DataSourceMemoryConfig {

    @Bean
    JdbcChatMemoryRepository jdbcChatMemoryRepository(DataSource dataSource) {
        return JdbcChatMemoryRepository.builder()
            .dataSource(dataSource)
            .build();
    }
}
~~~

With this approach, the dialect can be inferred from the DataSource metadata for databases supported by Spring AI. If you use a specialized database or auto-detection is unsuitable, pass the dialect explicitly and verify the generated SQL.

**`ManualJdbcMemoryConfig` and `DataSourceMemoryConfig` are mutually exclusive alternatives; do not place both under the same component scan when they register the same bean type.**

### 5.3. Combining the builder with ChatMemory

Once you have a manually built repository, `ChatMemory` uses it identically to an auto-configured one:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;

// Add this bean to the @Configuration class that created the repository.
@Bean
ChatMemory chatMemory(JdbcChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
}
~~~

The builder only constructs the **repository object**. It does not replace preparing tables, indexes, or running migrations. The schema must be ready before the first read or write; you can use the starter's schema initialization or a migration tool.

## 6. Schema Management: embedded, always, never

The JDBC repository needs a table to store messages. Spring AI documentation uses the table name **`SPRING_AI_CHAT_MEMORY`** and provides SQL scripts per database.

With auto-configuration, the properties below control script execution:

| Property | Meaning |
|---|---|
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | Schema initialization mode: `embedded`, `always`, `never` |
| `spring.ai.chat.memory.repository.jdbc.schema` | Path to the SQL script; supports `classpath:` and platform placeholders |
| `spring.ai.chat.memory.repository.jdbc.platform` | Platform value used for database-specific scripts when needed |

The default is **`initialize-schema: embedded`**: initializes only when a supported embedded database is detected, and does not automatically create tables on production PostgreSQL.

**Modes:**

- **`embedded`**: convenient when learning with an embedded database, not a default solution for external PostgreSQL.
- **`always`**: forces schema initialization at startup; suitable for demo environments with a DB you control, provided the script is compatible and safe to re-run.
- **`never`**: prevents this feature from running DDL automatically; appropriate when the schema is managed by Flyway/Liquibase or a dedicated deployment process.

Example production PostgreSQL configuration using migrations:

~~~yaml
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/learning_ai}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

When choosing `never`, create the table using the script for your exact **library version** before starting chat features; do not improvise a table with a few guessed columns and assume the repository can read/write it. With the manual builder when no starter provides SQL initialization, you must likewise create the schema proactively or configure migrations.

A typical configuration error looks like:

~~~text
Spring Boot starts
  ├─ DataSource connects to PostgreSQL
  ├─ JdbcChatMemoryRepository is created
  └─ On read/write → SQL error: relation/table SPRING_AI_CHAT_MEMORY does not exist
~~~

This error indicates **the repository bean was created, but the required table does not exist yet**. Inspect the default database/schema, connection user privileges, and migrations rather than only modifying Java code.

### Notes on schema upgrades

Spring AI **2.0.0** added a `sequence_id` column in the JDBC memory schema to preserve message ordering. When upgrading from 1.x to a newer version while keeping existing JDBC memory data, check the migration guide and table structure before starting the app. **Never blindly run a new initialization script against existing production data** without a backup and migration plan.

## 7. Integrating ChatClient and Advisor

Having a JDBC repository only solves storage. For the model to retrieve context per conversation, configure **MessageChatMemoryAdvisor** backed by the `ChatMemory` wired to the repository.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientMemoryConfig {

    @Bean
    ChatClient memoryChatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

Example of two calls belonging to the same conversation:

~~~java
String conversationId = "java-learning-session-101";

String first = memoryChatClient.prompt()
    .user("I have 40 minutes to study Java every evening.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String second = memoryChatClient.prompt()
    .user("How many minutes did I say I have to study each evening?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`ChatMemory.CONVERSATION_ID` is the parameter binding requests to the matching history. Subsequent turns can reference facts from earlier turns as long as they remain within window memory.

In multi-user applications, **`conversationId` must be paired with ownership checks and tenant/user scoping**. Never let a client supply someone else's ID arbitrarily to read their data. Having JDBC does not automatically add authentication or authorization.

## 8. Testing Persistence Using the Repository API

You can verify repository behavior **without invoking a model**. The simple example below uses a `ChatMemoryRepository` configured for JDBC:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class MemoryReadWriteExample {

    private final ChatMemoryRepository repository;

    public MemoryReadWriteExample(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public void writeSample() {
        repository.saveAll("verify-jdbc-001", List.of(
            new UserMessage("I am learning Spring AI."),
            new AssistantMessage("Let's start with ChatMemory.")
        ));
    }

    public void readSample() {
        List<Message> messages =
            repository.findByConversationId("verify-jdbc-001");

        System.out.println("Message count: " + messages.size());
        messages.forEach(message ->
            System.out.println(message.getMessageType())
        );
    }
}
~~~

**Verification procedure:**

1. Run `writeSample()` exactly once after the database and schema are ready.
2. Run `readSample()`: expect **2 messages** with roles **USER** then **ASSISTANT**.
3. Completely stop the application process while keeping the database intact.
4. Restart, create the repository bean with the **same DataSource**, and run **only `readSample()`**: you should still read back 2 messages.
5. Change `conversationId` to an unsaved ID: the returned list must be empty when no data exists.
6. You can inspect with a SQL client to confirm rows exist in the right database/schema, while avoiding printing private content to logs.

If you instantiate a new `InMemoryChatMemoryRepository` instead of JDBC in step 4, the data will not be recovered because RAM and PostgreSQL are two separate stores.

### Relationship between saveAll and ChatMemory.add

`ChatMemoryRepository.saveAll(id, messages)` **replaces the entire existing message list** for that conversation ID. It does not have a single-message append contract.

When you want to apply the window policy, prefer:

~~~java
chatMemory.add(conversationId, List.of(
    new UserMessage("I want to learn more about Vector Store.")
));
~~~

`ChatMemory` decides how to combine new messages with existing history and persist them to the repository. Calling `repository.saveAll(id, List.of(newMessage))` directly can wipe out older messages.

| Task | Appropriate API |
|---|---|
| Read saved messages | `repository.findByConversationId(id)` |
| List saved conversation IDs | `repository.findConversationIds()` |
| Overwrite the entire list | `repository.saveAll(id, messages)` |
| Delete a conversation's history | `repository.deleteByConversationId(id)` |
| Add messages via memory policy | `chatMemory.add(id, messages)` |
| Read memory for a prompt | `chatMemory.get(id)` |

Distinguish data still stored in the repository from the full history a user once saw: if `MessageWindowChatMemory` already evicted older messages due to `maxMessages`, reading the JDBC repository will not recover deleted messages.

## 9. Comparing Builder and Auto-Configuration

| Criterion | Auto-configuration | Manual builder |
|---|---|---|
| Source of repository bean | Spring AI starter and auto-configuration conditions | Application `@Configuration` class |
| DB connection | DataSource from Spring Boot | Can use application-provided DataSource or JdbcTemplate |
| Dialect selection | Usually inferred from DataSource | Can pass an explicit dialect |
| Lines of code | Minimal | More code, but explicit control |
| Schema management | Includes schema initialization properties via starter | Builder itself does not run migrations; you must ensure schema readiness |
| ChatMemory customization | Can declare a custom ChatMemory, e.g., maxMessages | Builds ChatMemory from the manually created repository |
| When to use | Standard Spring Boot apps with typical DB config | Systems needing custom connection, dialect, transaction, or bean lifecycle control |

**The expected outcome is the same:** both produce a `JdbcChatMemoryRepository` compatible with `ChatMemoryRepository`; the rest of the application should depend on the appropriate abstraction.

When using the builder, the Spring AI 1.x API also supports passing `transactionManager(...)` if the application needs explicit transaction control; avoid adding arbitrary transaction configurations without knowing the actual DataSource and PlatformTransactionManager.

## 10. Common Errors

### Error 1: Repository is still InMemory

**Symptom:** the application answers properly during one session but loses history after a restart.

**Check:** whether the JDBC memory starter dependency is on the classpath; whether a usable DataSource exists; which bean is actually injected; whether an `InMemoryChatMemoryRepository` is manually created elsewhere; and which repository `ChatMemory` actually references.

### Error 2: Table has not been created

**Symptom:** SQL reports that table `SPRING_AI_CHAT_MEMORY` does not exist.

**Check:** `initialize-schema`, PostgreSQL vs. embedded environment, Flyway/Liquibase migrations, default schema, DDL/DML privileges, and the script path for your exact version.

### Error 3: Dialect does not match the database

**Symptom:** SQL syntax errors or driver-specific errors.

**Check:** database name and version, JDBC URL, and selected dialect. With the builder, pass the matching dialect; with auto-configuration, verify dialect detection and support in your running Spring AI version.

### Error 4: Previous turn forgotten despite JDBC table existing

**Symptom:** the table contains messages, yet ChatClient responses ignore history.

**Check:** whether the Advisor is attached to the right ChatClient, whether the right `ChatMemory` and `JdbcChatMemoryRepository` instances are used, whether the conversation ID stays consistent across turns, and whether relevant messages are still within the window.

### Error 5: Lost messages or overwrites under concurrency

**Symptom:** two closely spaced requests share the same conversation ID, yet part of the history disappears.

**Possible cause:** `saveAll` performs a full replacement write; multiple threads reading the old list concurrently and then writing new lists can cause lost updates.

**Remediation:** review transaction policies, serialize operations per conversation ID if needed, and define an appropriate concurrency strategy across multiple instances.

### Error 6: Incorrectly persisted message types

In the legacy chat memory repository API, **tool call messages are not fully preserved** in some JDBC memory versions/implementations. If your application uses tool calling, test round-tripping an `AssistantMessage` with tool calls and a `ToolResponseMessage` on your exact library version. In modern Spring AI, the documentation recommends **Session Memory JDBC repository** to persist all message types completely.

## 11. Notes on Privacy, Cost, and Semantic Memory

**Privacy.** Chat contents may include personal or business data. Use least-privilege database accounts, secure connections, define backup/retention/deletion policies, and enforce who can access each conversation ID. Deleting records from the repository does not automatically erase copies in logs, caches, or a Vector Store.

**Cost and latency.** JDBC adds I/O operations while enabling persistence across restarts. Re-injecting many messages into every prompt increases token usage and processing time. `maxMessages` only caps **message count**, not tokens. Monitor DB load, connections, token consumption, and latency as conversation turns grow.

**Consistency.** Older facts may become outdated ("used to have 30 minutes, now has 60 minutes each evening"). Persistence alone does not arbitrate which fact is latest. When building preference profiles or long-term decisions, establish update rules and a source of truth.

**Semantic memory.** A Vector Store handles retrieving relevant information from long histories or external documents. `JdbcChatMemoryRepository` **does not embed vectors, generate embeddings, or perform similarity search**. If integrating semantic memory, build a separate mechanism to write, query, filter by owner, and check data freshness. An Advisor or application logic then injects retrieved results into the prompt.

## 12. Hands-on Exercises

### Exercise A — Auto-configuration

Use Spring Boot with PostgreSQL, the Spring AI JDBC memory starter, and the JDBC driver. Configure the connection via environment variables. In a test environment you control, let Spring initialize the schema. Inject `ChatMemoryRepository` and confirm the bean uses JDBC, then write and read two messages under a conversation ID. Restart the application and read without writing again.

**Passing criteria:** the same database and conversation ID still return the data after restart; switching to an unsaved ID returns none of the prior messages.

### Exercise B — Builder

Replace auto-configuration with a manual bean using `JdbcTemplate` and `PostgresChatMemoryRepositoryDialect`. Ensure the table already exists before running, then repeat the read/write checks. Try the `DataSource` builder as well to compare.

**Passing criteria:** both repository creation methods yield the same behavior and data persists durably.

### Exercise C — ChatClient and windowing

Create a `MessageWindowChatMemory` with `maxMessages(6)`, attach `MessageChatMemoryAdvisor` to ChatClient, and use the same conversation ID across four consecutive turns. Check the message count in `ChatMemory` and in the repository. Switch conversation IDs to verify conversations remain isolated.

**Passing criteria:** messages in the window reflect the eviction policy accurately; message count is not assumed equal to turn count; no history leaks across IDs.

### Self-Check Questions

1. When should you use the auto-configuration starter versus `JdbcChatMemoryRepository.builder()`?
2. Does the builder automatically create the `SPRING_AI_CHAT_MEMORY` table if the schema is missing?
3. Why is `initialize-schema: embedded` usually insufficient to create tables on PostgreSQL?
4. Even with a JDBC repository configured, why might ChatClient still forget an earlier turn?
5. Is `saveAll(id, List.of(message))` a safe way to append a single message?
6. What checks are needed so user A cannot retrieve user B's history?
7. When should you use a separate transcript store or Vector Store instead of merely increasing `maxMessages`?

## 13. Summary

`JdbcChatMemoryRepository` is a `ChatMemoryRepository` implementation that persists conversation messages to a relational database via JDBC. You can let **Spring Boot auto-configure it via the JDBC memory starter** or **manually create the bean using the builder with JdbcTemplate/DataSource and a dialect**. Both approaches require a working DataSource, a version-matching schema, stable conversation IDs, and proper authorization checks.

The repository handles persistence and retrieval; `ChatMemory` decides how many messages to retain, and `MessageChatMemoryAdvisor` feeds history into ChatClient. Persistent storage does not replace window policies, token management, concurrency control, or protection of sensitive data. For projects upgrading to Spring AI 2.1+, follow the migration path from legacy chat memory APIs to Session Memory.

### References

- [Spring AI 1.0 Reference — Chat Memory / JdbcChatMemoryRepository](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html): starter, auto-configuration/builder examples, schema initialization, and dialects.
- [Spring AI 1.1.4 API — JdbcChatMemoryRepository.Builder](https://docs.spring.io/spring-ai/docs/1.1.4/api/org/springframework/ai/chat/memory/repository/jdbc/JdbcChatMemoryRepository.Builder.html): `jdbcTemplate`, `dataSource`, `dialect`, and `transactionManager` methods.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): current documentation and migration path to Session Memory.
