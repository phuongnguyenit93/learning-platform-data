# Testing JDBC or NoSQL with Testcontainers and Application Restarts

In the **SPRING_AI_MEMORY_ADVISORS** module, we learn how to use `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors to preserve context; bound the message window, combine semantic memory with `VectorStore`, and manage privacy, cost, and consistency. A key question is: **after the application process stops and starts back up, can the assistant still read back the exact messages stored earlier?**

A unit test using `InMemoryChatMemoryRepository` proves `add/get/clear` behavior **within a single process**, yet proves nothing about the durability of JDBC, MongoDB, Redis, or any out-of-process NoSQL backend. To verify *persistent memory*, you need a real or faithful data store via **Testcontainers**, explicitly replace the `ApplicationContext` or client/repository, and **read back through the new instance**.

This lesson belongs to the **Testing** chapter and focuses on **testing JDBC or NoSQL with Testcontainers and application restarts**. It covers fixture setup, Java examples with PostgreSQL and MongoDB, schema migration checks, message ordering, conversation isolation, TTL, error handling, retries, streaming, and migrating to Session Memory 2.1.

After this lesson, you will:

- Distinguish in-RAM memory tests, real-database integration tests, and **app-restart tests keeping the same database**.
- Use Testcontainers to launch PostgreSQL/MongoDB on dynamic ports with zero pre-installed DB services.
- Prove that **committed data** remains readable after closing the old `ApplicationContext`/DB client and creating a new instance.
- Verify `MessageWindowChatMemory` limits, `conversationId` isolation, message-type persistence, and durability across requests.
- Understand the difference between **app restart**, **container restart**, and **volume-backed database durability**.
- Control schema state, TTL lifetimes, parallel tests, container lifecycles, and secret-free test data.
- Design follow-up tests for `MessageChatMemoryAdvisor`, `ChatClient`, `SessionAdvisors`, and `JdbcSessionRepository`.

> **Version scope:** memory APIs are presented for Spring AI **2.1.0**, where `ChatMemory`/`ChatMemoryRepository`/`MessageChatMemoryAdvisor` are **deprecated** (scheduled for removal in 3.0.0) while still functional during migration. The new direction is **Session Memory** with `JdbcSessionRepository`. Testcontainers imports illustrate **Spring Boot 3.x and Testcontainers 1.x** (`org.testcontainers.containers.*` packages); if your project uses **Spring Boot 4.x/Testcontainers 2.x**, check new modules and packages such as `org.testcontainers.postgresql.PostgreSQLContainer`. Never mix dependencies across major versions without checking the BOM.

## 1. Why test application restarts?

Imagine a Java learning chatbot:

```text
Turn 1 (before restart):
  USER: "I choose PostgreSQL to store memory."
  ASSISTANT: "Recorded your PostgreSQL choice."

Application stops and starts back up.

Turn 2 (after restart):
  USER: "Which database did I choose earlier?"
```

If the backend is genuinely a persistent JDBC/NoSQL repository, the restarted app must retrieve the earlier utterance for the same `conversationId`. If an in-memory repository was wired instead, the data disappears with the process.

**The verification target is not whether the model guesses the right answer.** A model might guess “PostgreSQL” even when the repository lost data; conversely, the repository might retain full history while the model still answers poorly. **Proof of persistence** must come from reading `ChatMemoryRepository` or `SessionRepository` back through a fresh instance and asserting exact messages, roles, and relevant metadata.

### Three testing tiers

| Tier | What is tested | How to implement | Valid conclusion |
| --- | --- | --- | --- |
| **Unit test** | Window logic, IDs, mappers, filters | `InMemoryChatMemoryRepository`/fakes | In-process rules work |
| **Integration test** | Read/write/deserialize on a real DB | Testcontainers PostgreSQL/MongoDB/Redis | Adapter persists data cleanly in a live container |
| **Restart integration test** | A new app instance reads previously written data | Close context/client A, start context/client B, **keep DB container A** | Data survives application restarts |
| **Disaster/durability test** | DB process/pod/host loss, volume/backup restore | Staging infrastructure, volumes/backups/recovery | DB durability under backup/replication policies |

`@DirtiesContext` **can** force Spring TestContext to build a new context, yet the annotation alone neither proves the database stayed intact nor guarantees proper container lifecycles. Restart tests should explicitly manage two `ApplicationContext` lifetimes inside one test method or use a dedicated harness confirming the container stays up.

## 2. The right model: restart the app while the database stays alive

```mermaid
sequenceDiagram
    participant T as JUnit / Testcontainers
    participant DB as PostgreSQL / MongoDB container
    participant A as App context A
    participant B as App context B
    T->>DB: Start a single container
    T->>A: Boot app with DB URL
    A->>DB: Create schema / connect
    A->>DB: Save U1, A1 under conversation C
    DB-->>A: Acknowledge commit
    T->>A: close()
    Note over DB: Container and database stay running
    T->>B: Boot new app with same DB URL and schema
    B->>DB: get(C)
    DB-->>B: Return U1, A1 from durable storage
    T->>T: Assert role, text, order, and isolation
    T->>B: close()
    T->>DB: Stop container when test finishes
```

Core requirements:

1. **Same container/database:** never spin up a fresh Testcontainer when booting context B.
2. **Genuinely two instances:** context A is closed, and context B uses **new** `ChatMemory`/repository beans.
3. **Data is already committed:** the message-adding step succeeds before closing context A.
4. **No reliance on in-RAM caches:** read through instance B; optionally confirm directly with a DB query in the test environment.
5. **Never wipe schema/data on the second boot:** avoid test hooks running `DROP TABLE`, `clean`, or `deleteAll` accidentally on restart.
6. **Assertions verify the real target:** message count, `MessageType`, text, conversation isolation—never just prompting an LLM and grading prose.

**Do not confuse:** stopping a Testcontainer and starting a fresh default database container is **not** an app restart. A new container usually starts with an empty database; testing survival across DB restarts requires proper volumes/backups and a dedicated test plan.

## 3. Designing the minimal test suite before writing code

For each repository, cover these cases:

| ID | Step | What to assert |
| --- | --- | --- |
| P1 | `add(C1, U1)` and `add(C1, A1)` | `get(C1)` holds written messages with right roles/text. |
| P2 | Close app/context A; start B pointing to the same DB | `get(C1)` from B still holds U1/A1. |
| P3 | Call `get(C2)` with another ID | None of C1's messages appear in C2. |
| P4 | Write U2/A2 on B and read back | History holds both turns per backend contract. |
| P5 | Clear C1 and create a fresh client/repository | C1 is empty; C2 is untouched. |
| P6 | Close/restart B multiple times without wiping data | Messages never duplicate merely from app boot. |
| P7 | Messages containing Vietnamese/Unicode/JSON | Content round-trips without encoding corruption. |
| P8 | Long message with valid metadata | Not silently truncated outside contract/window. |
| P9 | Tool calls/responses (if API supports them) | Matches each repository's contract; never claim unsupported types persist. |
| P10 | Concurrency/retries | No policy-violating duplicate turns; verify versioning/transactions. |
| P11 | Backend TTL/session expiry | Deleted/expired per policy **after enough time**, not hardcoded sleep. |
| P12 | RAG/semantic memory if present | Metadata/ACL filters work; chat store and Vector Store stay distinct. |

**An initial restart test needs only P1–P3.** The rest prepare your system for production and surface differences across JDBC, NoSQL, and Session Memory.

## 4. Selecting consistent dependencies and versions

Gradle Groovy DSL example for **Spring Boot 3.x + Spring AI 2.1.0 + Testcontainers 1.x**, with PostgreSQL:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'

    // Spring Boot testing + JUnit Jupiter.
    testImplementation 'org.springframework.boot:spring-boot-starter-test'

    // Artifact coordinates below are for Testcontainers 1.x.
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'

    // Driver is typically managed by JDBC starter/DB config.
    runtimeOnly 'org.postgresql:postgresql'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

**Import compatible BOMs** managed by your project for Spring AI, Spring Boot, and Testcontainers. The dependencies above are **illustrative**, not replacements for your project's real dependency management.

With Testcontainers 2.x, container modules may carry artifacts such as `testcontainers-postgresql` and move classes to `org.testcontainers.postgresql`. Check Testcontainers docs for your major version instead of mixing `org.testcontainers.containers.PostgreSQLContainer` with an incompatible major upgrade.

### NoSQL MongoDB

For the MongoDB branch:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-mongodb'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:mongodb'
}
```

These Testcontainers artifacts also follow **Testcontainers 1.x**. When using Redis Chat Memory, Spring AI's repository requires **Redis Stack with RedisJSON + Query Engine**; do not pick a plain Redis image and assume all memory/index features work.

### Docker setup

Testcontainers needs a compatible container runtime (Docker Engine, Docker Desktop, or supported runtime). In CI:

- Confirm the runner has container runtime permissions; avoid accidentally pointing tests at a real DB.
- Pin supported DB image tags; never use `latest`.
- Ensure registry access or a reliable mirror.
- Set reasonable container startup timeouts, not infinite waits.
- Never leak test passwords in logs/CI artifacts if reusable elsewhere.

**Unable to run tests due to missing Docker** is an environment issue, not proof of a repository bug. Never swap in H2 and claim you verified real PostgreSQL.

## 5. Spring Boot + Testcontainers: two ways to wire connections

Spring Boot offers two common ways to supply database connection details.

### Approach A — @DynamicPropertySource

Use a static JUnit/Testcontainers container and register URL/username/password dynamically:

```java
@Testcontainers
@SpringBootTest
class JdbcMemoryIT {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
        props.add(
            "spring.ai.chat.memory.repository.jdbc.initialize-schema",
            () -> "always");
    }

    @Autowired
    ChatMemory memory;

    @Test
    void writesAndReads() {
        String id = "test-" + UUID.randomUUID();
        memory.add(id, new UserMessage("I am learning Spring AI."));
        assertEquals("I am learning Spring AI.",
                memory.get(id).get(0).getText());
    }
}
```

Imports are abbreviated in this short snippet; see the next section for full imports on the **restart** test. `@DynamicPropertySource` supplies properties as Spring builds `ApplicationContext`; that is a **single-context integration test**, not yet proving closing and booting a second context.

### Approach B — @ServiceConnection

In Spring Boot with `spring-boot-testcontainers`, you can write:

```java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
```

`@ServiceConnection` provides `JdbcConnectionDetails` from the container to Spring Boot, eliminating `@DynamicPropertySource` boilerplate. This requires:

```groovy
testImplementation 'org.springframework.boot:spring-boot-testcontainers'
```

With custom images or `GenericContainer`, you sometimes need `@ServiceConnection(name = "...")` so Spring recognizes the service type. **Spring Boot gives `ConnectionDetails` precedence over connection properties**; do not mix both mechanisms and assume `spring.datasource.url` always wins.

Both approaches still need **context-restart** tests if persistence across restarts is the goal.

## 6. Complete test: PostgreSQL surviving across two ApplicationContexts

The example below is the heart of this lesson. It intentionally uses **JUnit 5 + Testcontainers 1.x + Spring Boot 3.x** with **zero LLM calls**. Spring Boot auto-configures `ChatMemory`/`JdbcChatMemoryRepository` via the JDBC starter. Across both boots, the exact same PostgreSQL container stays up.

```java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class JdbcMemoryRestartIT {

    // STATIC: outlives opening and closing two Spring ApplicationContexts.
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("memory_test")
                    .withUsername("test_user")
                    .withPassword("test_password");

    // Minimal test configuration without scanning full business beans.
    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class MemoryApp {
    }

    private ConfigurableApplicationContext startApp(String initSchemaMode) {
        return new SpringApplicationBuilder(MemoryApp.class)
                .web(WebApplicationType.NONE)
                .properties(Map.of(
                        "spring.datasource.url", POSTGRES.getJdbcUrl(),
                        "spring.datasource.username", POSTGRES.getUsername(),
                        "spring.datasource.password", POSTGRES.getPassword(),
                        "spring.ai.chat.memory.repository.jdbc.initialize-schema",
                        initSchemaMode))
                .run();
    }

    @Test
    void persistedMessagesRemainAfterApplicationRestart() {
        String conversationId = "restart-" + UUID.randomUUID();

        // APPLICATION INSTANCE #1: initialize schema and write data.
        try (ConfigurableApplicationContext first = startApp("always")) {
            ChatMemory memory = first.getBean(ChatMemory.class);

            memory.add(conversationId, List.of(
                    new UserMessage("I choose PostgreSQL."),
                    new AssistantMessage("Recorded PostgreSQL.")));

            List<Message> before = memory.get(conversationId);
            assertEquals(2, before.size());
            assertEquals(MessageType.USER,
                    before.get(0).getMessageType());
            assertEquals(MessageType.ASSISTANT,
                    before.get(1).getMessageType());
        } // Closes app #1 context, DataSource, and repository bean.

        // PostgreSQL CONTAINER is still running.
        assertTrue(POSTGRES.isRunning());

        // APPLICATION INSTANCE #2: do not re-initialize schema.
        try (ConfigurableApplicationContext second = startApp("never")) {
            ChatMemory memory = second.getBean(ChatMemory.class);

            List<Message> after = memory.get(conversationId);
            assertEquals(2, after.size());

            assertEquals("I choose PostgreSQL.",
                    after.get(0).getText());
            assertEquals("Recorded PostgreSQL.",
                    after.get(1).getText());

            // Partitioning by conversation ID.
            assertTrue(memory.get(
                    "other-" + UUID.randomUUID()).isEmpty());

            // Can continue from app #2 with a new message.
            memory.add(conversationId, new UserMessage(
                    "Please explain JDBC Memory."));

            assertEquals(3, memory.get(conversationId).size());
        }
    }
}
```

### Line-by-line walkthrough of key details

- `@Testcontainers` and `@Container`: JUnit manages the Testcontainer lifecycle **for the whole test class**. Because the field is `static`, the container stays running while the test method opens and closes multiple contexts.
- `MemoryApp`: minimal Boot config focused on JDBC Chat Memory auto-configuration instead of booting the entire production app. If your project has multiple datasources or conflicting beans, align test config with real wiring.
- `POSTGRES.getJdbcUrl()`: URL with Testcontainers' dynamically mapped port. **Never hardcode `localhost:5432`**.
- `startApp("always")` first boot: lets auto-config create `SPRING_AI_CHAT_MEMORY` on the blank PostgreSQL instance.
- `first.close()` via try-with-resources: closes context A and every bean it owns.
- `POSTGRES.isRunning()`: confirms the DB remained alive after closing context A.
- `startApp("never")` second boot: uses the **exact same database** without re-running schema creation; crucial so initialization never masks or alters stored data.
- `getBean(ChatMemory.class)` on B: fresh instance reads data back through the JDBC repository—proof of persistence, not A's cache.
- `message role + text + count`: asserts exact stored data without asking a model to guess.

### Assumptions to check in a real project

1. Classpath contains `spring-ai-starter-model-chat-memory-repository-jdbc` and the PostgreSQL driver.
2. No competing `ChatMemory` bean (e.g., an in-memory bean) causes auto-config to pick the wrong repository.
3. Spring AI/Boot versions match so schema scripts execute cleanly on fresh PostgreSQL.
4. Tests do not also run Flyway/Liquibase creating the same table alongside the initializer; if using migrations, set schema mode and flow accordingly.
5. Tests run sequentially per conversation; no concurrent test wipes the whole database.
6. Default `MessageWindowChatMemory` retains up to 20 messages; the three messages in this example are not evicted.

If tests live inside an app with many auto-configurations, limit component scanning or set test properties so model beans do not demand an API key. The goal is **verifying JDBC persistence without calling a live LLM**.

## 7. Schema initialization: never mix dev and production modes

Spring AI JDBC Chat Memory has the property:

```properties
spring.ai.chat.memory.repository.jdbc.initialize-schema=embedded
```

Main values:

| Value | Meaning | When to use |
| --- | --- | --- |
| `embedded` (default) | Initializes schema only on recognized embedded databases | H2/HSQL in tests; does not auto-init standard PostgreSQL |
| `always` | Runs schema creation script on startup | Fresh, **empty** Testcontainers or controlled dev |
| `never` | Prevents Spring AI from running init scripts | When schema is managed by Flyway/Liquibase or external migrations |

**Production:** prefer versioned migrations and `initialize-schema=never`. Never copy `always` from a lab directly into production, especially as schemas evolve across versions. Migrations can fail if tables already exist or lack new columns.

Spring AI 2.0 added the **`sequence_id`** column to `SPRING_AI_CHAT_MEMORY` to guarantee JDBC message order; databases created on older versions must run the matching migration. A restart test run only on a fresh empty DB **will not** catch upgrade bugs from legacy schemas.

### Separate migration test

Add an extra test:

1. Start a PostgreSQL container with the older schema from a legacy fixture/migration.
2. Write valid data under the legacy schema.
3. Run the upgrade migration **without** dropping tables or rows.
4. Boot the app on the newer Spring AI version with `initialize-schema=never`.
5. Read old messages back and verify `sequence_id` ordering post-migration.
6. Append new messages and confirm both old and new read cleanly.
7. Restart once more to ensure migrations neither duplicate nor drop rows.

This is a **migration test**, distinct from a restart test on a fresh schema. Keep them separate to isolate failure causes.

## 8. Distinguishing direct repository tests from MessageWindowChatMemory

Tests using `ChatMemory` are governed by **window policy**, which may not reflect everything ever passed into `ChatMemoryRepository`.

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(jdbcRepository)
        .maxMessages(4)
        .build();
```

If you add six messages, `memory.get(id)` returns only the post-eviction window. Spring AI 2.0+ also aligns cuts to **`UserMessage` turn boundaries**, so the actual message count returned may be **fewer than four**.

Keep test categories distinct:

- **Repository contract:** `saveAll/findByConversationId/deleteByConversationId` store and return data accurately and privately.
- **Window contract:** `MessageWindowChatMemory.add/get` enforces retention policy, roles, and turn boundaries.
- **Advisor integration:** `MessageChatMemoryAdvisor` loads history into prompts and records user/assistant per lifecycle.
- **Restart contract:** a new bean/repository reads back what **should still exist** under the system's policies.

Never claim “old messages disappeared after restart = JDBC bug” if `MessageWindowChatMemory` already evicted those messages before the restart.

### Fields to verify when reading messages back

| Field | Why? |
| --- | --- |
| `MessageType.USER`, `ASSISTANT`, `SYSTEM` | Roles were not altered by serialization. |
| `Message.getText()` | Vietnamese/Unicode text remained intact. |
| Message order | History fed to the LLM must preserve chronology. |
| Metadata (when supported by backend) | Timestamps or required attributes were not lost. |
| Message count | Nothing dropped or duplicated outside policy. |
| `conversationId` / access control | Another user cannot read history simply by guessing an ID. |
| Tool calls/responses | Must align with the **repository's official capabilities**. |

## 9. Do not claim tool messages persist if the repository does not support them

An easy-to-miss distinction when building integration tests:

| Repository | Text USER/ASSISTANT messages | Tool calls/ToolResponseMessage | Ordering |
| --- | --- | --- | --- |
| `JdbcChatMemoryRepository` (legacy ChatMemory) | Yes | **No**: assistant tool calls and tool responses are filtered out on save | `sequence_id` increasing by position |
| `MongoChatMemoryRepository` | Yes | **No** per 2.1 docs; filtered out | By timestamp |
| `CassandraChatMemoryRepository` | Yes | **No** per 2.1 docs; filtered out | By timestamp |
| `Neo4jChatMemoryRepository` | Yes | Verify per version; do not infer from JDBC/Mongo | By message index |
| `RedisChatMemoryRepository` | Yes | Verify per version/schema and Redis Stack modules | By timestamp |
| `JdbcSessionRepository` (Session Memory 2.1) | Yes | **Yes**, stores message parts/tool calls/results in event log | By DB sequence, preserving event structure |

**Do not write a test expecting `ToolResponseMessage` to round-trip through legacy JDBC ChatMemory** and label it a bug when docs explicitly state those message types are unsupported. For tool-calling agents, test **Session Memory / `JdbcSessionRepository`** specifically to preserve critical message types.

This also affects restart tests: a pre-restart conversation with tool messages may read back differently than you expected if the adapter intentionally filters them. Tests must match the **contract of the version in use**.

## 10. NoSQL variant: MongoDB container and two repository generations

To test NoSQL without a local MongoDB install, use `MongoDBContainer`. The example below focuses on **two distinct `MongoClient`/MongoTemplate/repository instances sharing one MongoDB container**, proving persistence at the adapter layer. That is a *repository/client restart test*; to prove a **full Spring Boot restart**, apply the same two-`ApplicationContext` pattern as PostgreSQL with the Mongo datasource properties matching your Spring Boot major version.

```java
import java.util.List;
import java.util.UUID;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.mongo.MongoChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class MongoMemoryReconnectIT {

    @Container
    static final MongoDBContainer MONGO =
            new MongoDBContainer("mongo:7.0");

    @Test
    void newRepositoryCanReadOldMessages() {
        String id = "mongo-" + UUID.randomUUID();
        String database = "memory_test";

        // Repository A: writes to real MongoDB inside the container.
        try (MongoClient firstClient =
                     MongoClients.create(MONGO.getReplicaSetUrl())) {

            MongoTemplate firstTemplate =
                    new MongoTemplate(firstClient, database);

            ChatMemory firstMemory = MessageWindowChatMemory.builder()
                    .chatMemoryRepository(
                            MongoChatMemoryRepository.builder()
                                    .mongoTemplate(firstTemplate)
                                    .build())
                    .maxMessages(20)
                    .build();

            firstMemory.add(id, new UserMessage(
                    "I choose MongoDB to store memory."));
            assertEquals(1, firstMemory.get(id).size());
        } // Closes client A; data remains in MongoDB container.

        // Repository B: brand-new client/objects; zero RAM carried over.
        try (MongoClient secondClient =
                     MongoClients.create(MONGO.getReplicaSetUrl())) {

            MongoTemplate secondTemplate =
                    new MongoTemplate(secondClient, database);

            ChatMemory secondMemory = MessageWindowChatMemory.builder()
                    .chatMemoryRepository(
                            MongoChatMemoryRepository.builder()
                                    .mongoTemplate(secondTemplate)
                                    .build())
                    .maxMessages(20)
                    .build();

            List<Message> persisted = secondMemory.get(id);

            assertEquals(1, persisted.size());
            assertEquals(MessageType.USER,
                    persisted.get(0).getMessageType());
            assertEquals("I choose MongoDB to store memory.",
                    persisted.get(0).getText());
        }
    }
}
```

**Package note:** Spring AI 2.1 places this class in `org.springframework.ai.chat.memory.repository.mongo`, while the Maven artifact is `spring-ai-starter-model-chat-memory-repository-mongodb`. When upgrading Spring AI, check Javadoc/imports for your pinned BOM rather than guessing packages from artifact names. `MongoChatMemoryRepository.builder().mongoTemplate(...).build()` is the documented API.

**Why isn't this a full Spring Boot restart test yet?** We only recreated `MongoClient`/`MongoTemplate`/`ChatMemory`. For a **complete application restart**, swap out the entire `ApplicationContext`/auto-configuration too. Still, this proves the key repository requirement: **a new client sees data in the same DB**.

### Wise ordering tests for MongoDB

Spring AI's Mongo repository returns messages ordered by **ascending timestamp**. When two messages share the same backend timestamp resolution, strict ordering assertions across rapid writes can be sensitive to tie-breakers. Do not rely on `Thread.sleep(1)` to “enforce ordering”; inspect actual fields and adapter sorting/versioning. If your domain needs strict total ordering, consider Session Memory JDBC with a DB sequence or a dedicated sequence index.

## 11. If NoSQL is Redis, you need Redis Stack—not plain Redis

Spring AI `RedisChatMemoryRepository` relies on **Redis Stack** (Redis Query Engine + RedisJSON), storing messages as JSON with a search index. Plain `redis:7` starts cleanly yet lacks the required module commands.

In Testcontainers:

```java
// Testcontainers 1.x — example creating a Redis Stack container.
GenericContainer<?> redisStack = new GenericContainer<>(
        DockerImageName.parse("redis/redis-stack-server:7.2.0-v18"))
        .withExposedPorts(6379);

// redisStack.start();
// String host = redisStack.getHost();
// int port = redisStack.getMappedPort(6379);
```

**Image tag is illustrative**: pin an existing tag suited to your environment and confirm `JSON` and `FT.SEARCH` modules are loaded in the test image. Never swap `redis/redis-stack-server` for vanilla Redis and blame the memory adapter.

With `@DynamicPropertySource`, map host/port to the repository properties:

```properties
spring.ai.chat.memory.repository.redis.host=...
spring.ai.chat.memory.repository.redis.port=...
spring.ai.chat.memory.repository.redis.initialize-schema=true
spring.ai.chat.memory.repository.redis.key-prefix=test-memory:
spring.ai.chat.memory.repository.redis.index-name=test-memory-index
spring.ai.chat.memory.repository.redis.time-to-live=24h
```

When proving restarts, reuse the **same Redis Stack container**, key prefix, and index name—do not accidentally rename the index between boots. Moreover, Redis persistence across a **Redis process/container restart** depends on AOF/RDB/volume settings, which is separate from restarting the Java app.

## 12. How does a real restart test differ from @DirtiesContext?

`@DirtiesContext` helps reset a Spring test context, yet it is not a magic switch for “preserve DB, restart app, and verify.” Two major risks:

1. **ApplicationContext caching:** Spring TestContext caches contexts by configuration across test classes. If one class declares a static `@Container` that Testcontainers stops after the class ends, a cached context may point at a **stopped container** in a later class.
2. **Untimely database resets:** SQL test hooks, `@Sql`, `deleteAll`, `Flyway.clean`, or initializers can wipe data between two contexts, causing false failures.

Spring Boot docs suggest declaring containers as **Spring beans with `@ImportTestcontainers`/`@ServiceConnection`** when container lifecycles must match cached contexts. For this lesson's restart illustration, we deliberately bypass caching: **one test method owns both contexts while the static container remains running**.

### Do not overuse singleton container reuse

Testcontainers offers an **experimental** `withReuse(true)` mode, not recommended for CI because containers outlive test runs and are hard to isolate/clean up. You do not need it for this lesson. A class-scoped static container suffices for two `ApplicationContext` lifetimes.

In CI running parallel tests, the JUnit Testcontainers extension also has limits coordinating parallel execution. Avoid sharing one mutable database across parallel tests without separate schemas or database namespaces.

## 13. Privacy testing: a conversation ID is not a credential

A request must read only memory the current user is **authorized to access**. `ChatMemory.get(conversationId)` is a key lookup; Spring AI **never checks whether the caller owns that ID**.

An integration test needs two layers:

1. **Storage isolation:** `get(C1)` never returns C2's messages.
2. **Authorization isolation:** the service must **reject user A requesting C2** when C2 belongs to user B, even with the exact UUID.

Service test pseudocode example:

```java
// Application-defined APIs, not built into Spring AI.
String cA = conversationRegistry.createFor("tenant-A", "alice");
String cB = conversationRegistry.createFor("tenant-B", "bob");

memory.add(cA, new UserMessage("Alice is learning Java 21."));
memory.add(cB, new UserMessage("Bob is learning Python."));

assertEquals("Alice is learning Java 21.", memory.get(cA).get(0).getText());
assertEquals("Bob is learning Python.", memory.get(cB).get(0).getText());

// Authorization test: knowing an ID does not grant read access.
assertThrows(AccessDeniedException.class,
        () -> conversationService.getAuthorizedHistory(
                authenticatedAlice, cB));
```

`conversationRegistry`, `conversationService`, and `authenticatedAlice` are application fixtures. This **does not mean** `ChatMemory` checks permissions itself; that logic must live in your service/repository layer.

Reading from app B after a restart must also pass through the authenticating service rather than calling the repository directly in production APIs. Standalone repository tests can call `get` to confirm durability; HTTP tests must assert ACLs.

## 14. Testing message order, Unicode, and metadata

Test datasets should include:

```text
C1:
  USER      "I am learning Spring AI in Vietnamese 🇻🇳."
  ASSISTANT "Example: MessageWindowChatMemory."
  USER      "So should I use JDBC or MongoDB?"
  ASSISTANT "JDBC fits well when you already have a relational database."

C2:
  USER      "This is a different conversation."
```

Verify:

- Zero loss of Unicode/emojis across serialization/deserialization.
- Message roles remain unchanged.
- Order matches **the backend contract**: JDBC uses `sequence_id`, MongoDB/Cassandra/Redis use timestamps, Neo4j uses index.
- Metadata preserves the fields each adapter claims to support, without assuming arbitrary Java objects survive.
- `SystemMessage` obeys its own retention policy; some windows treat SystemMessage differently from regular messages.
- For tool calls/media, do not expect round-tripping if the adapter filters or lacks support.

**Never write assertions against the test machine's absolute clock.** Containers have independent clocks, timezones, and storage precision. With `Instant`, assert types and reasonable bounds instead of demanding nanosecond equality when a backend stores milliseconds.

### Clear assertion structure

```java
List<Message> messages = memory.get(id);

assertEquals(4, messages.size());
assertEquals(List.of(
        MessageType.USER,
        MessageType.ASSISTANT,
        MessageType.USER,
        MessageType.ASSISTANT),
        messages.stream()
                .map(Message::getMessageType)
                .toList());
```

Use this assertion only on backends with deterministic ordering and suitably prepared fixtures; on a Mongo test written within the same timestamp tick, assert content/type or observed contract order rather than adding sleeps to dodge accidental ties.

## 15. Testing deletion and ensuring data never resurrects after restart

“Delete conversation” is a privacy requirement, not just a technical action. On legacy Chat Memory:

```java
memory.clear(conversationId);

assertTrue(memory.get(conversationId).isEmpty());
```

Then **close the context/repository, build a new instance**, and call `get(id)` again. If data reappears, suspect:

- Delete did not commit on the backend.
- An older stream or request wrote a late `AssistantMessage` after deletion.
- The test read the wrong key prefix/database/collection.
- A cache kept stale entries or an index has eventual consistency.
- Another memory store (semantic `VectorStore` or business history) still holds the data.

`ChatMemory.clear(id)` **does not** erase Session event logs, RAG corpora, Vector Store semantic memory, backups, or application logs. Each store has its own erasure policy; tests must track which store is the **source of truth** and which stores need synchronized deletion.

### Verify no over-broad deletion

Always keep at least two conversations C1/C2:

1. Write U/A pairs to both C1 and C2.
2. Delete C1.
3. Read C1 back as empty.
4. Read C2 back intact.
5. Restart the app and re-check both.
6. Never implement `clear(C1)` by wiping the entire collection or table.

## 16. Testing TTL/retention: avoid relying on fixed sleeps

MongoDB and Redis support TTL; Cassandra supports TTL per repository config too. Yet **TTL does not mean rows vanish at the exact millisecond of expiration**.

| Backend | Mechanism | Special test note |
| --- | --- | --- |
| MongoDB | TTL index and background sweeper | Do not assert disappearance at the exact expiration second; the TTL monitor runs on its own schedule. |
| Redis Stack | Key expiration by TTL | Test expiration, renewal policy, and index updates; use bounded polling. |
| Cassandra | Row/cell TTL per schema | Compaction delay, clocks, and consistency levels affect observation. |
| JDBC Chat Memory | No universal built-in TTL across all dialects per docs | If the app runs a cleanup job, test that job/policy directly. |
| Session Memory | Session TTL/expiry and cleanup | Test `SessionService`/repository per contract; do not confuse compaction with deletion. |

Use Awaitility or bounded polling:

```java
// Pseudocode for TTL test; tune condition per backend.
// Never hardcode 2 seconds for the Mongo TTL monitor.
await()
        .atMost(Duration.ofMinutes(3))
        .pollInterval(Duration.ofSeconds(2))
        .until(() -> repository.findByConversationId(id).isEmpty());
```

`await()` requires the Awaitility test dependency. This is **illustrative pseudocode**, not a default backend SLA. In Mongo, configure the TTL index properly and avoid sharing one collection whose TTL another test alters.

Beyond waiting past expiry, verify **data does not vanish prematurely** (within reasonable bounds) and check whether appending messages refreshes TTL. For legal compliance, TTL is only one piece; backups, replicas, indexes, and caches require separate policies.

## 17. Consistency and concurrent conversations

Sequential tests pass easily, while production runs parallel requests:

```text
Request A: read C → [U1, A1]
Request B: read C → [U1, A1]
Request A: append U2, A2
Request B: append U3, A3
```

If a repository performs read–modify–save without concurrency control, one turn can be overwritten. **Testcontainers does not solve race conditions automatically**; it simply lets you reproduce them on a real DB.

Test design pattern:

```java
// Pseudocode: needs ExecutorService, CountDownLatch,
// and proper teardown. Never run blind parallel tests.
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch fire = new CountDownLatch(1);

// Two workers prepare the same conversation C, then add concurrently.
Future<?> left = pool.submit(() -> {
    ready.countDown();
    fire.await();
    memory.add(id, new UserMessage("From request A"));
    return null;
});
Future<?> right = pool.submit(() -> {
    ready.countDown();
    fire.await();
    memory.add(id, new UserMessage("From request B"));
    return null;
});

assertTrue(ready.await(10, TimeUnit.SECONDS));
fire.countDown();

left.get();
right.get();

List<Message> stored = memory.get(id);
// Evaluate per repository's contract/concurrency policy.
// Do not assume A/B ordering is deterministic.
```

The snippet above is **concurrency test pseudocode** needing imports, exception handling, and `pool.shutdown()` before real execution. Passing once does not prove race safety; run many iterations under load and inspect transaction versioning or locks.

With **Session Memory 2.1**, the JDBC session repository uses `event_version` and optimistic concurrency for `appendEvents`/compaction; custom `SessionRepository` implementations must satisfy that contract. Even so, Session Memory docs still advise **one active `ChatClient` call per session at a time** so tool events never interleave. Repository version checks do not replace application-level turn coordination.

## 18. Mid-stream write failures, retries, and “sent” vs. “saved”

When calling `ChatClient.stream()` with `MessageChatMemoryAdvisor`:

- `UserMessage` may be saved **before** the model generates text.
- Assistant output is normally aggregated and saved **when the response stream completes**.
- The browser may display text chunks before any `AssistantMessage` exists in the repository.
- If the stream errors or cancels, memory may hold only the user message or another state depending on Advisor/version.
- If the user retries, duplicate user/assistant entries may be written without request-ID idempotency.

Test both outcomes independently:

| Scenario | UI/subscriber | Memory check |
| --- | --- | --- |
| Normal model completion | Sees full text | Readback shows exact U/A and persisted status. |
| Model errors after 2 chunks | UI sees partial | Read repo to determine which U/A actually saved. |
| Browser cancels | Sees partial or nothing | Never infer from UI; inspect repository/terminal signal. |
| Repository fails on save | UI may have seen reply | Catch save failure; never report fake persistence. |
| Retry with same requestId | May re-run or replay | No unexpected side effects or duplicates outside policy. |

**Do not use `doFinally` to manually save streamed deltas as a complete assistant reply.** With a Memory Advisor attached, that risks duplicate writes; when cancelled, emitted fragments are not necessarily valid answers to feed into the next turn's prompt.

### Testing it meaningfully

In integration tests, use a fake ChatModel/Flux that deterministically emits `onNext`, `onError`, and `cancel`. After the terminal signal and contracted write tasks complete, read the repository from **a different instance**. Never treat UI buffers as the persistence source of truth.

## 19. Testing Advisors without an LLM API key

Initial persistence tests **need no model call**. When you want to verify `MessageChatMemoryAdvisor` actually injects history into prompts, use a **fake ChatModel or mock**:

```java
// Illustrative pseudocode: fakeChatModel records Prompts and
// returns fixed ChatResponses without connecting to a real provider.
ChatClient client = ChatClient.builder(fakeChatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Remind me which database I chose.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedConversationId))
        .call()
        .content();

assertTrue(fakeChatModel.lastPrompt()
        .getInstructions().stream()
        .anyMatch(message -> message.getText()
                .contains("I choose PostgreSQL.")));
```

`fakeChatModel` is a **test-defined test double**, not a built-in Spring AI class with a `lastPrompt()` method. In real tests, use `Mockito` or a test model matching your version to capture prompts and stub `ChatResponse`.

**Two concerns cleanly separated:**

- `repository.get(id)` after restart confirms **persistence**.
- Prompt capture confirms the Advisor loaded history and injected the **right** messages into the model call.

A test querying a live provider and seeing “PostgreSQL” can pass via guessing, network state, caching, or model quirks; never treat that as your sole proof of persistence.

## 20. Session Memory 2.1: testing JDBC event logs across restarts

As of Spring AI 2.1, the modern approach is Session Memory using:

- `SessionService` / `SessionRepository`.
- `JdbcSessionRepository` for PostgreSQL, MySQL/MariaDB, SQL Server, and H2.
- `SessionAdvisors` attached to `ChatClient`.
- Append-only event logs and active views governed by filters/compaction.

Dependencies:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-session-jdbc'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    runtimeOnly 'org.postgresql:postgresql'
}
```

**Do not assume JDBC ChatMemory and JDBC Session share the same tables.** They do **not** share a schema. Migrating to Session Memory requires a dedicated data migration workflow, not just swapping imports.

### Session JDBC tables to understand

| Table | Purpose |
| --- | --- |
| `AI_SESSION` | ID, metadata, expiry, and `event_version` |
| `AI_SESSION_INDEX` | Indexed session attributes for metadata lookup |
| `AI_SESSION_EVENT` | Events stored by DB-assigned `seq`; includes message/event types |

Session Memory compaction **appends a boundary event** without deleting source events. After a restart, check both:

1. **`sessionService.getMessages(id)`** — all messages across the event log.
2. **`sessionService.getActiveMessages(id)`** — active view for prompts per compaction/windowing.
3. Event/tool call/result ordering and replay validity.
4. Session TTL/expiry and ownership access control.
5. Optimistic concurrency on the event log with multiple writers.

### Designing a Session Memory restart test

Reuse the two-context PostgreSQL harness (swapping starter and property):

```java
// First boot:
var first = startSessionApp(
        "spring.ai.session.repository.jdbc.initialize-schema=always");
SessionService s1 = first.getBean(SessionService.class);

// Issue a unique session ID, create session via SessionService API
// (CreateSessionRequest / findOrCreate), then append messages.
// Optionally use fake ChatClient + SessionAdvisors to emit events.
// Then close first, WITHOUT stopping the PostgreSQL container.

// Second boot:
var second = startSessionApp(
        "spring.ai.session.repository.jdbc.initialize-schema=never");
SessionService s2 = second.getBean(SessionService.class);

// Assertions must read getMessages(id) and getActiveMessages(id),
// not merely inspect model output.
```

This is **harness-adaptation pseudocode**: `startSessionApp` is a test helper you write, not a Spring AI API. `SessionService.findOrCreate` takes a `CreateSessionRequest`, not an assumed string-ID overload; check the interface of your pinned version.

### Official contract tests for custom SessionRepository implementations

Spring AI provides the `spring-ai-test` module offering:

```java
import org.springframework.ai.session.SessionRepository;
import org.springframework.ai.test.session.AbstractSessionRepositoryContractTests;

// Illustrative test class for a custom SessionRepository you implement.
class CustomSessionStoreContractIT
        extends AbstractSessionRepositoryContractTests {

    @Override
    protected SessionRepository createRepository() {
        return new MySessionRepository(
                /* connection to started test container */);
    }
}
```

`MySessionRepository` is user-supplied, used only when **building a custom adapter**. The contract suite verifies idempotent appends, optimistic versioning, concurrent creates, filtering/windowing, compaction boundaries, cross-session reads, and expiry. It does not replace your app's own two-`ApplicationContext` restart test, yet it tells you whether the backend satisfies the contract.

## 21. Testcontainers tips for running in CI

A reliable integration test must be **repeatable** without depending on a developer's local Docker state.

| Issue | Mitigation |
| --- | --- |
| Image pull failures | Pin tags, configure registry mirror/credentials via CI secrets, surface clear errors. |
| Port conflicts | Use `getMappedPort`/`getJdbcUrl`; never hardcode fixed host ports. |
| Slow container startup | Use Testcontainers wait strategies and reasonable timeouts; never hardcode sleeps. |
| Cross-class DB state pollution | Isolate containers/databases/schemas per class or clean up explicitly. |
| Spring cached context hits stopped container | Tie container lifecycle to Spring context or disable context caching in restart tests. |
| Parallel JUnit execution | Avoid shared mutable stores; Testcontainers JUnit extension does not suit every parallel pattern. |
| Docker unavailable | Tag integration tests appropriately; never swap in another DB and report PASS as real. |
| CI log retention | Never print connection strings with passwords, raw prompts, or real conversation text. |
| Container killed mid-test | Separate infrastructure failures from app failures; apply bounded CI retries. |
| `withReuse(true)` in CI | Never enable experimental reusable containers for isolated CI tests. |

Depending on scale, separate test groups:

- `unitTest`: fast, no Docker.
- `integrationTest`: repositories/Testcontainers, zero paid LLM calls.
- `restartIT`: two contexts, schema lifecycle, and durable persistence.
- `e2eTest`: live models/APIs, run only with approved secrets, quotas, and environments.

Add JUnit `@Tag("integration")` or equivalent pipeline filters when supported, yet never skip integration suites on releases that must verify persistence.

## 22. Capstone exercise: JDBC → restart → NoSQL

**Goal:** prove `ChatMemory` persists messages cleanly in PostgreSQL, repeat the same principle with MongoDB, and finally design Session Memory 2.1 tests.

### Part A — PostgreSQL

1. Create a dedicated test module with the JDBC Chat Memory starter and PostgreSQL Testcontainers.
2. Run `JdbcMemoryRestartIT`: **one container**, two `ApplicationContext` lifetimes.
3. Save a Vietnamese turn containing both USER and ASSISTANT messages.
4. Close context A, verify the container is still running, and boot B with `initialize-schema=never`.
5. Assert message count, text, roles, order, and conversation isolation.
6. Append a new message through B; optionally read back after a third context boot for extra confidence.
7. Clear C1 and read back after restart; keep C2 intact to verify non-overlapping deletes.

### Part B — MongoDB or Redis Stack

1. Pick `MongoDBContainer` or a Redis Stack image actually containing the modules your repository requires.
2. Build repository A and repository B using **two separate clients** against the same DB instance.
3. Save a user message via A, close A, and read back via B.
4. Check metadata, backend-contracted ordering, and Vietnamese/Unicode handling.
5. Test backend TTL using Awaitility/polling rather than a short fixed sleep.
6. Try a **full Spring context restart** variant with the corresponding NoSQL properties; confirm database/collection/index names stay identical on the second boot.

### Part C — Session Memory and failures

1. Swap the ChatMemory starter for `spring-ai-starter-model-session-jdbc` in an isolated test configuration.
2. Reuse the PostgreSQL container and inspect `AI_SESSION`/`AI_SESSION_INDEX`/`AI_SESSION_EVENT`.
3. Create a session, record structured user/assistant/tool events, close context, and open a new context.
4. Read `getMessages` and `getActiveMessages`, comparing the full event log against the active view.
5. Exercise optimistic concurrency, idempotent appends, and compaction using `AbstractSessionRepositoryContractTests` if writing a custom repository.
6. Simulate stream errors and cancellations: verify persisted U/A/events directly rather than UI chunks.
7. Test ACLs: user A must be denied reading user B's session even with the exact ID.

### Practice verification report

| Case | Backend | App/client A closed? | DB alive? | Readback on B | Result |
| --- | --- | --- | --- | --- | --- |
| JDBC ChatMemory | PostgreSQL Testcontainer | Yes | Yes | Correct U/A | PASS/FAIL |
| JDBC clear then restart | PostgreSQL Testcontainer | Yes | Yes | C1 empty, C2 intact | PASS/FAIL |
| NoSQL ChatMemory | MongoDB/Redis Stack | Yes | Yes | Messages intact | PASS/FAIL |
| TTL | MongoDB/Redis/Cassandra | Yes | Up during window | Data expires per policy | PASS/FAIL |
| Tool messages | Legacy JDBC ChatMemory | Yes | Yes | May be filtered per contract | EXPECTED LIMITATION |
| Session Memory | PostgreSQL JDBC Session | Yes | Yes | Full log + active view intact | PASS/FAIL |
| Concurrency | Supporting DB | N/A | Yes | Contract unbroken | PASS/FAIL |
| Cross-tenant AuthZ | Any | Yes | Yes | No history leaked | PASS/FAIL |

**Pass criteria:** tests genuinely tear down and recreate the app/repository; the container stays unchanged, data is read back from durable storage, backend capabilities are accurately distinguished, and integration tests are never disguised as unit tests.

## 23. Common failures and troubleshooting

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Test returns empty after restart | In-memory repo wired, wrong bean, or new DB/container on boot B | Verify bean types, JDBC URL/DB name, and container identity |
| Second boot reports “table does not exist” | PostgreSQL skipped schema init due to default `embedded` | Use `always` once on fresh test DB, or run migrations |
| Second boot wipes/loses data | Test setup/`Flyway.clean` or wrong schema init | Separate migrations; use `never` after initial boot in harness |
| Test passes with no real DB | `ChatMemory` bean overridden by in-memory bean | Assert bean/repository types and inspect DB queries |
| Messages missing after restart | Uncommitted write, window eviction, or TTL | Separate repository layer, window policy, and retention |
| Unstable MongoDB ordering | Timestamp ties or backend timestamp sorting | Verify contract; never rely on sleeps for total ordering |
| `ToolResponse` vanished | Legacy JDBC/Mongo ChatMemory omits tool calls | Test JDBC Session Memory when full tool events are required |
| Redis error “unknown command JSON/FT” | Vanilla Redis image used instead of Redis Stack | Use image with RedisJSON and Query Engine; verify modules |
| `@ServiceConnection` provides no connection | Missing `spring-boot-testcontainers`, unrecognized custom image | Add dependency/name hint and check `ConnectionDetails` |
| Cached context hits stopped container | Testcontainers extension stopped container after class | Align lifecycles or disable context caching in restart tests |
| Tests fail when run in parallel | Shared DB/test fixtures deleting each other's rows | Use unique IDs/schemas; avoid parallel runs on shared mutable scope |
| Flaky TTL tests | Background sweeper/index lag | Poll with reasonable timeouts and verify index creation |
| Retries duplicate U/A | Double subscription, tool side effects, or HTTP retries | Use request ID/idempotency; enforce single-owner history writes |
| Security leak despite unguessable UUID | Service never checked conversation ownership | Enforce AuthZ before `ChatClient`; test cross-user denial |
| CI cannot run Docker | Runner lacks daemon/socket/permissions | Fix Testcontainers runner setup; never fake integration with mocks |
| Session Memory reads empty after switching | JDBC ChatMemory and JDBC Session use different tables | Build explicit data migration rather than swapping dependencies |
| Memory survives restart yet answers fail | Persistence works, Advisor/prompt assembly broken | Separate repository readback tests from prompt-capture tests |
| Closing app stops the container | Container managed as a bean inside the closing context | Manage the DB container **outside** both contexts in restart harnesses |

## 24. Self-check questions

1. Why is `InMemoryChatMemoryRepository` insufficient to prove persistence across restarts?
2. What is the difference between **restarting a Spring `ApplicationContext`** and **restarting a PostgreSQL container**?
3. Why must both boots in the restart test use the exact same `POSTGRES.getJdbcUrl()`?
4. How do `@Container static` and instance `@Container` fields differ in lifecycle?
5. What problem does `@DynamicPropertySource` solve when Testcontainers maps dynamic ports?
6. How does `@ServiceConnection` differ from `@DynamicPropertySource`, and which dependency does it require?
7. Why is `@DirtiesContext` alone not a complete persistence restart test?
8. When PostgreSQL lacks the `SPRING_AI_CHAT_MEMORY` table, which property should you inspect?
9. Why should `initialize-schema=never` be used alongside Flyway or Liquibase?
10. How does the `sequence_id` schema addition in Spring AI 2.0 affect upgrade tests?
11. How does `MessageWindowChatMemory.maxMessages` make readback differ from querying the raw repository?
12. Which fields beyond text should you assert to confirm a message round-tripped cleanly?
13. Why can tool-call tests fail on legacy JDBC/Mongo ChatMemory while passing on JDBC Session Memory?
14. Why should MongoDB tests not rely on `Thread.sleep(1)` to establish stable ordering?
15. Which Redis modules does Redis Chat Memory require beyond core Redis?
16. Why might data still exist right at the exact second a configured TTL expires?
17. What kind of data loss can two concurrent requests on the same conversation cause?
18. What two different things do a fake-ChatModel prompt test and a repository readback test verify?
19. Why must an HTTP client knowing conversation B's UUID still be denied access to B's memory?
20. Is Testcontainers `withReuse(true)` suitable as a CI default?
21. How do `SessionService.getMessages` and `getActiveMessages` differ after compaction?
22. What are the three main tables of `JdbcSessionRepository` and what does each store?
23. When should you use `AbstractSessionRepositoryContractTests`?
24. If an app restarts cleanly yet RAG semantic memory retrieves wrong records, which store and filters should you inspect?
25. After deleting a conversation, why must you also test in-flight requests and stores outside `ChatMemory`?

## References

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): JDBC/MongoDB/Cassandra/Redis/Neo4j repositories, schemas, message ordering, supported message types, TTL, and Session Memory direction.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, and `SessionService`.
- [Spring AI 2.1 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): three Session JDBC tables, schemas/migrations, optimistic concurrency, idempotency, and contract tests.
- [Spring AI 2.1 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): message events, tool calls, and compaction.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors` and per-turn lifecycle.
- [Spring AI 2.1 — Upgrading](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): JDBC ChatMemory schema history and deprecation/migration notes.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `@DynamicPropertySource`, container bean lifecycle, and context caching.
- [Testcontainers for Java — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, static/instance `@Container`, and parallel execution limits.
- [Testcontainers for Java — PostgreSQL JDBC](https://java.testcontainers.org/modules/databases/jdbc/): running PostgreSQL in containers, dynamic JDBC URLs/ports.
- [Testcontainers for Java — MongoDB](https://java.testcontainers.org/modules/databases/mongodb/): `MongoDBContainer`, replica sets, and connection URIs.
- [Testcontainers for Java — Reusable Containers](https://java.testcontainers.org/features/reuse/): experimental reuse mechanism and why not to enable it by default in CI.
- [Spring AI — AbstractSessionRepositoryContractTests Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/session/AbstractSessionRepositoryContractTests.html): contract test suite for custom repositories.