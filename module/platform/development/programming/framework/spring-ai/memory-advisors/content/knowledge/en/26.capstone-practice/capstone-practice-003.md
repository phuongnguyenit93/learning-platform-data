# Migrating the Chatbot to JDBC and Verifying Post-Restart Recovery

## 1. Capstone Problem and Completion Criteria

You are operating a Java teaching assistant chatbot built with **Spring Boot + Spring AI**. The chatbot uses `ChatClient` and `MessageChatMemoryAdvisor` to inject recent history into the prompt, while `MessageWindowChatMemory` maintains a bounded window. The initial version stores data in `InMemoryChatMemoryRepository`. A learner says "The project uses Java 21, codename ORBIT-26", and then the application restarts; the chatbot forgets all context.

The goal of **"Migrating the Chatbot to JDBC and Verifying Post-Restart Recovery"**, in the **Capstone Practice** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, is to **switch memory storage to PostgreSQL via `JdbcChatMemoryRepository`** and provide independent evidence that the same conversation is read back after the old JVM stops and a new JVM starts.

This is an integration practice on managing conversation context with `ChatMemory`, `ChatMemoryRepository`, and an Advisor on `ChatClient`; learners simultaneously verify the message window, storage durability, ordering, user isolation, privacy, token cost, and consistency. **Do not** just swap one dependency and call it done.

### 1.1. Functional Requirements

1. Keep the application-layer chat API unchanged: users can send a question with a valid `conversationId`.
2. Turn 1 records a test fact, such as `ORBIT-26`, via `MessageChatMemoryAdvisor`.
3. Subsequent turns on the **same ID** reuse history after the **Spring Boot process has completely stopped and restarted fresh**.
4. A different `conversationId` cannot read the previous conversation's history.
5. `MessageWindowChatMemory.maxMessages` continues to limit the number of messages included in the prompt and saved snapshot; do not confuse the memory window with **full raw history**.
6. Only write data when the JDBC repository is ready; connection failures, schema mismatches, or failed commits must be detected.
7. Include at least one verification **without a real LLM**: compare `Message` objects read back from the DB, rather than relying solely on probabilistic model replies.
8. Identify risks of migrating legacy RAM data, sensitive data, data deletion, and concurrent requests.

### 1.2. Expected Deliverables

| Item | Acceptance Indicator |
| --- | --- |
| Architecture | Diagram showing ChatClient → Advisor → ChatMemory → JDBC repository → PostgreSQL. |
| PostgreSQL | Database/schema and persistent volume or DB server that is not wiped with the app lifecycle. |
| Configuration | Proper `spring.datasource.*`; JDBC starter present; only **one** expected ChatMemoryRepository. |
| Java | `ChatMemory` bean using JDBC repository, `ChatClient` with `MessageChatMemoryAdvisor`, conversation ID per request. |
| Pre-restart evidence | DB or repository contains messages for ID `C1`; application answers turn 1. |
| Post-restart evidence | **New PID/JVM**, same database and same ID read back previously stored messages. |
| Isolation | ID `C2` has no markers from `C1`. |
| Errors | Missing ID, database down, invalid schema, and unauthorized access handled properly. |
| Operations | Rollback/backup plan, minimal logging, no secrets or real prompts logged. |

### 1.3. Exact Definition of "Successful Recovery"

Success is claimed only with **three concurrent pieces of evidence**:

- **Data exists in the source of truth:** querying PostgreSQL or `JdbcChatMemoryRepository.findByConversationId(C1)` returns the recorded messages.
- **The application truly restarted:** the application's PID/process or container ID **changed**; `ChatClient`/`ChatMemory`/repository in the new JVM were reconstructed, not reusing prior Java objects.
- **Subsequent turns continue with the same ID:** old history is loaded into the prompt or read via the repository, not merely guessed by chance by the model.

Merely creating a new `MessageWindowChatMemory` bean pointing to the same still-running `InMemoryChatMemoryRepository` is **not** proof of post-restart recovery. Conversely, stopping PostgreSQL and accidentally deleting its volume causes data loss due to test environment handling, not a `JdbcChatMemoryRepository` bug.

## 2. Architecture Before and After Migration

### 2.1. Before: Data Lives on the Application Heap

```mermaid
flowchart LR
    REQ["HTTP request / CLI"] --> CLIENT["ChatClient"]
    CLIENT --> ADV["MessageChatMemoryAdvisor"]
    ADV --> WIN["MessageWindowChatMemory"]
    WIN --> RAM[("InMemoryChatMemoryRepository — JVM heap")]
    CLIENT --> MODEL["ChatModel"]
    RESTART["Restart JVM"] -. "Entire heap lost" .-> RAM
```

`InMemoryChatMemoryRepository` uses an in-process memory map; when the process exits, data disappears. It is great for unit tests and demos, but is not persistent storage. With two Spring Boot replicas, each replica has **a different heap**.

### 2.2. After: Repository Uses Shared PostgreSQL

```mermaid
flowchart TD
    A["HTTP request: conversationId + message"] --> AUTH["Validate / authorize ID"]
    AUTH --> CC["ChatClient"]
    CC --> M["MessageChatMemoryAdvisor"]
    M --> WINDOW["MessageWindowChatMemory(maxMessages=12)"]
    WINDOW --> REPO["JdbcChatMemoryRepository"]
    REPO --> DB[("PostgreSQL: SPRING_AI_CHAT_MEMORY")]
    CC --> MODEL["ChatModel / LLM"]
    R["Restart JVM"] -. "Rebuild beans; DB not wiped" .-> CC
    DB --> BACKUP["Backups / retention / ACL"]
```

**Small but important change:** `ChatClient` still uses `MessageChatMemoryAdvisor` and `ChatMemory`; only the `ChatMemoryRepository` implementation changes from RAM to JDBC. This is the power of the abstraction: the model-calling code does not write SQL manually.

**What does not change:** a chatbot still must pass `conversationId` on **every Advisor call**; the DB does not automatically know which user is speaking. A DataSource is not authorization. `MessageWindowChatMemory` still bounds context; JDBC does not turn a memory window into an immutable audit log of every turn.

### 2.3. Two Meanings of "Migration"

| What You Do | Does Data Migrate Automatically? |
| --- | --- |
| Swap in the new repository bean for conversations created **after** deploy | Yes, new messages are stored in JDBC when wiring/schema are valid. |
| Bring conversations **already in RAM** over to JDBC | **Not automatic**; must copy while the old process is still alive or backfill from another history source. |
| Upgrade from Spring AI 1.x JDBC schema to 2.x | Must migrate schema, including `sequence_id`. |
| Move from Chat Memory JDBC to **Session Memory JDBC 2.1** | Both stores use **different tables**, requiring a separate data/lifecycle migration plan. |

The core exercise performs **backend cutover for subsequent conversations**. Section 13 explains how to handle legacy RAM history if business requirements demand it.

## 3. Environment Setup and Version Constraints

The standard example uses **Spring AI 2.1.0**, a compatible Spring Boot version managed by BOM, **Java 17+**, PostgreSQL, and Maven. If the project already uses Java 21, keep Java 21, though you do **not** need to switch JVMs solely to move memory to JDBC.

| Component | Role |
| --- | --- |
| Java/Spring Boot | Runs ChatClient, REST controller, and bean configuration. |
| Spring AI `ChatModel` | Answering model; a fake model can be used for persistence tests. |
| `spring-ai-starter-model-chat-memory-repository-jdbc` | Auto-configures JdbcChatMemoryRepository. |
| `postgresql` JDBC driver | Connects `DataSource` to PostgreSQL. |
| PostgreSQL server | Durable storage surviving JVM restarts. |
| Docker Compose + volume (optional) | Spins up local DB and preserves data across container stops. |
| JUnit 5/Mockito/Testcontainers (optional) | Tests the repository without relying on a real model. |

> **Lifecycle milestone:** Spring AI **2.1.0** deprecated `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and the legacy JDBC repository, slated for removal in Spring AI 3.0.0. The legacy JDBC examples in this lesson serve **capstones upgrading systems already using those APIs**. For new applications needing tool events/compaction and long-term direction, consider **Session Memory + JDBC** in Section 16. Do not run both architectures simultaneously against the same history source without an explicit design.

## 4. Setting Up Local PostgreSQL with a Persistent Volume

You can use an existing PostgreSQL instance. If using Docker Compose, create a config file **in your practice project** following this example:

```yaml
# compose.yaml — development environment, not production configuration.
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: chat_memory_demo
      POSTGRES_USER: chat_demo
      POSTGRES_PASSWORD: local_dev_only
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - chat_memory_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U chat_demo -d chat_memory_demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  chat_memory_pgdata:
```

**Values like `local_dev_only` are DEMO passwords only**. Never commit real environment secrets; production uses a secrets manager, TLS, security groups, and least-privilege DB accounts. The port is bound to loopback to avoid accidentally exposing PostgreSQL to the network.

Start the DB:

```bash
docker compose up -d postgres
docker compose ps
docker compose exec postgres pg_isready -U chat_demo -d chat_memory_demo
```

Query after the app has written data:

```bash
docker compose exec postgres psql -U chat_demo -d chat_memory_demo
```

Inside `psql`:

```sql
SELECT COUNT(*) AS total_messages
FROM spring_ai_chat_memory;
```

**Do not** run `docker compose down -v` or `docker volume rm` between test runs, as those delete the data volume. Plain `docker compose down` preserves the **named volume**; `docker compose up` can reattach it. Even so, a Docker volume does not replace production backups; recovering from volume deletion or disk failure requires dedicated backup/restore mechanisms.

### 4.1. When Running the App in Another Container

`jdbc:postgresql://localhost:5432/chat_memory_demo` works when the app runs **on the host** and PostgreSQL binds port 127.0.0.1. If both app and DB are **services on the same Docker Compose network**, the JDBC host should be `postgres`, i.e. `jdbc:postgresql://postgres:5432/chat_memory_demo`. This is a common connection misconfiguration often mistaken for "JDBC memory not working".

## 5. Switching Dependencies to the JDBC Repository

An existing Spring AI application typically already has `spring-ai-client-chat` and a model provider starter. Add:

```xml
<!-- Spring AI BOM manages versions, do not pin conflicting versions manually. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- If the project does not have web/controller yet: -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<!-- Example provider; replace with the provider your project uses. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

The JDBC repository starter pulls in Spring Boot's JDBC support; if the app also uses another database for business logic, **check the number of `DataSource` beans**. With two DataSources, auto-configuration needs an accurate `@Primary` or manual repository creation using the right `JdbcTemplate`. Never let memory accidentally write into the business DB or test H2.

**Note:** these XML blocks are **additional `<dependencies>` entries** for an existing `pom.xml`, not a complete POM. Keep Spring AI, Spring Boot, and model starter BOM versions compatible with your project; do not copy a milestone version into a stable build unchecked.

## 6. application-local.yml: Datasource and Schema Configuration

Assuming the Spring Boot app runs on the host:

```yaml
# application-local.yml
server:
  address: 127.0.0.1
  port: 8080

spring:
  datasource:
    url: jdbc:postgresql://127.0.0.1:5432/chat_memory_demo
    username: ${CHAT_DB_USER:chat_demo}
    password: ${CHAT_DB_PASSWORD:local_dev_only}
    driver-class-name: org.postgresql.Driver

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
```

This configuration is for the **`local` profile and practice only**. `initialize-schema: always` tells Spring AI to run the vendor-specific schema script on PostgreSQL; by default this property is **`embedded`**, so against an uninitialized PostgreSQL instance, the app may connect fine yet fail to save messages because `SPRING_AI_CHAT_MEMORY` does not exist. The default schema location is `classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql`, with platform typically detected from the DB.

**Production:**
- Use `initialize-schema: never` and manage schemas with tested Flyway/Liquibase migrations;
- run database migrations once in a deployment step with proper privileges, rather than every app instance executing DDL;
- pull secrets from environment/vault; never store real passwords in git;
- enable TLS/SSL and restrict DB privileges per policy;
- never use the local profile or expose debug endpoints to the Internet.

### 6.1. Schema Limitations and DB Dialects

Spring AI 2.x uses the `SPRING_AI_CHAT_MEMORY` table, where `sequence_id` determines message ordering within a conversation, and `timestamp` records creation time and is populated into metadata on readback. When a database already holds a **Spring AI 1.x schema**, do not merely turn on `initialize-schema: always` and assume automatic upgrades: **you must migrate the `sequence_id` column and corresponding index**.

If building the repository manually instead of via auto-configuration:

```java
ChatMemoryRepository jdbcRepository =
        JdbcChatMemoryRepository.builder()
                .jdbcTemplate(jdbcTemplate)
                .dialect(new PostgresChatMemoryRepositoryDialect())
                .build();
```

This is an **alternative approach** and must not be registered alongside the starter's auto-created repository without explicitly managing `@Bean` and dependency injection. Section 7 uses auto-configuration to minimize boilerplate.

## 7. Wiring ChatMemory and ChatClient with the JDBC Repository

### 7.1. Spring Boot Bean Configuration

```java
package demo.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultSystem("""
                        You are a Java teaching assistant.
                        Use only information from the provided context;
                        when unclear, say it is unclear.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Here, `ChatMemoryRepository` is auto-configured by the JDBC starter from `DataSource` — **no more `new InMemoryChatMemoryRepository()`**. `maxMessages(12)` bounds **message count**, not turn count or token count. `ChatClient` configures a default Advisor; callers must still pass `conversationId` on every request. If the application has multiple `ChatMemory` or `ChatClient` beans, verify endpoints inject the right bean — do not let another builder omit the Advisor.

### 7.2. Verifying the Repository Implementation

A startup check in the local environment can look like:

```java
// Add inside @Configuration with the corresponding imports.
@Bean
@Profile("local")
ApplicationRunner verifyRepositoryType(ChatMemoryRepository repository) {
    return args -> {
        if (!(repository instanceof JdbcChatMemoryRepository)) {
            throw new IllegalStateException(
                    "Expected JDBC ChatMemoryRepository: "
                    + repository.getClass().getName());
        }
        System.out.println("JDBC repository wiring OK");
    };
}
```

Import `ApplicationRunner`, `@Profile`, `@Bean`, and `JdbcChatMemoryRepository` from the right version's package (e.g., `org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository`). If proxies/decorators are present, `instanceof` may not suffice; behavioral tests **reading via a fresh repository instance** in Section 12 are more reliable. Never log JDBC URLs containing passwords or raw messages.

### 7.3. Manual Bean Option for Multiple DataSources

```java
// Alternative to auto-config if the application has multiple DataSources.
@Bean
ChatMemoryRepository jdbcMemoryRepository(
        @Qualifier("chatMemoryJdbcTemplate") JdbcTemplate template) {
    return JdbcChatMemoryRepository.builder()
            .jdbcTemplate(template)
            .dialect(new PostgresChatMemoryRepositoryDialect())
            .build();
}
```

`chatMemoryJdbcTemplate` must be configured by the application to point to the memory DB. Never register a manual bean alongside an auto-configured bean and let dependency injection pick arbitrarily. When building the repository manually, handle schema initialization separately. In a single-DataSource demo, **prefer the auto-config approach in Section 7.1**.

## 8. Local Chatbot API with a Stable Conversation ID

An endpoint running **only under the local profile** is sufficient to test two turns across a restart. The code below has **no authentication/authorization**; do not deploy it as-is to production.

```java
package demo.memory;

import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@Profile("local")
@RestController
@RequestMapping("/demo/chat")
public class LocalChatController {

    private final ChatClient chatClient;

    public LocalChatController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public record ChatInput(String conversationId, String question) { }
    public record ChatOutput(String conversationId, String answer) { }

    @PostMapping
    public ChatOutput ask(@RequestBody ChatInput input) {
        if (input == null || input.question() == null
                || input.question().isBlank()
                || input.question().length() > 3000) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid question");
        }

        final String conversationId;
        try {
            conversationId =
                    UUID.fromString(input.conversationId()).toString();
        }
        catch (IllegalArgumentException | NullPointerException ex) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid conversation ID");
        }

        String answer = chatClient.prompt()
                .user(input.question().strip())
                .advisors(a -> a.param(
                        MemoryAdvisor.CONVERSATION_ID, conversationId))
                .call()
                .content();

        return new ChatOutput(conversationId, answer);
    }
}
```

**Note:** `UUID.fromString` only validates **format**; knowing an ID does not grant permission to read history. Production must extract user/tenant from authentication, verify owner, quotas, requestId/idempotency, and permissions before calling `ChatClient`. The controller injects the `ChatClient` bean; never call `ChatClient.create(model)` per request, as that drops the default Memory Advisor.

### 8.1. Secure Flow in a Real API

```text
POST /api/conversations/{conversationId}/messages
 -> authenticate principal
 -> authorize principal against owner/tenant of conversation ID
 -> validate question and idempotent requestId
 -> serialize concurrent turns per conversation if necessary
 -> ChatClient + MemoryAdvisor.CONVERSATION_ID
 -> persist business outcome/metadata
 -> return permitted response fields
```

This is **application pseudocode**, not an endpoint/framework API provided by Spring AI. `conversationId` identifies the conversation, not `requestId`.

## 9. Acceptance Verification Across Two Real JVM Runs

**Objective:** JVM-A stops completely; JVM-B starts fresh, using **the same DB/volume and the same conversation ID**, and reads back JVM-A's messages. Never treat recreating a bean inside the same JVM as restart proof.

### 9.1. First Run and Recording the PID

Ensure PostgreSQL is ready:

```bash
docker compose up -d postgres
docker compose ps
```

Run the application with the local profile:

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local
```

On Windows PowerShell, use `.\mvnw.cmd` instead of `./mvnw`. A real provider requires `OPENAI_API_KEY`; pure JDBC verification in Section 12 requires neither an LLM nor an API key. Record **PID-A** or the application's container ID.

Pick two test UUIDs:

```text
C1 = 11111111-1111-4111-8111-111111111111
C2 = 22222222-2222-4222-8222-222222222222
```

These two IDs are for local testing only, **not authorization tokens**.

### 9.2. Send Two Turns for C1 Before Restart

Bash/curl example:

```bash
curl --fail-with-body -X POST "http://127.0.0.1:8080/demo/chat" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"11111111-1111-4111-8111-111111111111","question":"My test project code is ORBIT-26. Please confirm."}'

curl --fail-with-body -X POST "http://127.0.0.1:8080/demo/chat" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"11111111-1111-4111-8111-111111111111","question":"What project code did I mention?"}'
```

PowerShell equivalent for one turn:

```powershell
$body = @{
  conversationId = '11111111-1111-4111-8111-111111111111'
  question = 'My test project code is ORBIT-26.'
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8080/demo/chat' -ContentType 'application/json' -Body $body
```

If the model fails to cite `ORBIT-26` verbatim, that **is not enough to conclude** JDBC failed; inspect the actual stored history.

### 9.3. Inspect DB Data Before Restart

Connect:

```bash
docker compose exec postgres psql -U chat_demo -d chat_memory_demo
```

Query **metadata only**:

```sql
SELECT conversation_id,
       COUNT(*) AS stored_messages,
       MIN(sequence_id) AS first_sequence,
       MAX(sequence_id) AS last_sequence
FROM spring_ai_chat_memory
WHERE conversation_id = '11111111-1111-4111-8111-111111111111'
GROUP BY conversation_id;

SELECT sequence_id, type, "timestamp"
FROM spring_ai_chat_memory
WHERE conversation_id = '11111111-1111-4111-8111-111111111111'
ORDER BY sequence_id;
```

Two normal turns without tools typically store **4 messages** (USER/ASSISTANT pairs), within `maxMessages(12)`. However, the count can differ on model errors, guardrail refusals, canceled streams, or different policies. `sequence_id` ordering is additional evidence that `COUNT(*)` alone lacks.

For this **synthetic test fixture** only, you can count the marker without printing raw content:

```sql
SELECT COUNT(*) AS marker_rows
FROM spring_ai_chat_memory
WHERE conversation_id = '11111111-1111-4111-8111-111111111111'
  AND content LIKE '%ORBIT-26%';
```

`content` may contain serialized messages; substring matching is only a sanity check for demo data. **Never** run this query to inspect real user data or dump messages into production logs.

### 9.4. Stop Spring Boot, Keep PostgreSQL Running

1. Stop the application via Ctrl+C/stop service and confirm HTTP `127.0.0.1:8080` stops responding.
2. Confirm **PID-A has terminated**; do not just reload the web page.
3. `docker compose ps` must show the DB is still running.
4. Query PostgreSQL again **while the app is stopped**: data remains in the DB.
5. **Do not run `docker compose down -v`**; it deletes the named volume. Do not drop the database/table or change `spring.datasource.url` between runs.

### 9.5. Start JVM-B and Resend the Exact Same C1

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local

curl --fail-with-body -X POST "http://127.0.0.1:8080/demo/chat" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"11111111-1111-4111-8111-111111111111","question":"After restarting, what project code did I mention?"}'
```

Record **PID-B distinct from PID-A**. Re-run the `SELECT`; old data remains and the new turn's messages are added. An accurate model answer is **supporting signal**, not a replacement for repository/typed-history proof.

Then send a request with ID **C2**:

```bash
curl --fail-with-body -X POST "http://127.0.0.1:8080/demo/chat" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"22222222-2222-4222-8222-222222222222","question":"I am a different conversation."}'
```

C2 must have its own history, **never carrying the `ORBIT-26` marker from C1**. Verify via repository/Prompt in tests; a production API must also **reject** attempts by user B to use user A's ID.

### 9.6. Evidence Record

| Milestone | Process | ID | Database | Expectation |
| --- | --- | --- | --- | --- |
| Before restart | PID-A | C1 | PostgreSQL volume V1 | Contains U1/A1/U2/A2 history per policy. |
| While app stopped | No app JVM | C1 | V1 still running | SQL still reads rows. |
| After restart | PID-B ≠ PID-A | **Same old C1** | **Same old V1** | Pre-restart history intact; new turn saves normally. |
| Isolation | PID-B | C2 | V1 | No C1 data inside C2. |

**Mandatory condition:** same DB, same schema, same ID, **new process**. Merely instantiating a new `ChatMemory` bean inside the same process is not strong enough.

## 10. Verifying Typed Messages and Prompts, Not Just Row Counts

Spring AI injects **typed Messages** into the prompt, not an arbitrarily concatenated string. A test helper reading via `ChatMemoryRepository`:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

static boolean hasPriorUserMarker(
        ChatMemoryRepository repository,
        String conversationId, String marker) {

    List<Message> messages =
            repository.findByConversationId(conversationId);

    return messages.stream()
            .filter(m -> m.getMessageType() == MessageType.USER)
            .anyMatch(m -> m.getText().contains(marker));
}
```

Once `C1` is written to the DB, create a **new repository instance** or run a **second JVM** pointing at the same `DataSource` and assert the helper returns `true` for marker `ORBIT-26`. Also verify:
- USER/ASSISTANT have the **exact roles**.
- Messages are read oldest-to-newest (`sequence_id`).
- Memory window preserves turn boundaries/policies.
- C2 has no markers from C1.
- If timestamp metadata exists, the original creation time is not arbitrarily overwritten after restart.

### 10.1. Timestamp from JdbcChatMemoryRepository

```java
import java.time.Instant;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;

for (Message m : chatMemory.get(conversationId)) {
    Instant createdAt = (Instant) m.getMetadata()
            .get(JdbcChatMemoryRepository.CONVERSATION_TS);

    // In unit/integration tests: assertNotNull(createdAt).
    // Never print m.getText() in production logs.
}
```

`CONVERSATION_TS` corresponds to when the message **was created**, not when JVM-B restarted. If 1.x data was upgraded, metadata/timestamps and `Message.equals` comparisons may differ from newly instantiated objects.

### 10.2. Capturing the Prompt with a Fake Model

A separate check to prove the Advisor **loaded history into the prompt**, rather than the model guessing:

```java
ArgumentCaptor<Prompt> captured = ArgumentCaptor.forClass(Prompt.class);
verify(fakeModel).call(captured.capture());

boolean hasOldMarker = captured.getValue().getInstructions()
        .stream()
        .anyMatch(m -> m.getMessageType() == MessageType.USER
                && m.getText().contains("ORBIT-26"));

assertTrue(hasOldMarker);
```

This assertion snippet belongs in a **JUnit fixture with `fakeModel`** and Mockito/JUnit imports. It proves the prompt contains the old user message; it **does not replace the process restart test** in Section 9.

## 11. Ensuring Window and Ordering Remain Unchanged After JDBC

`MessageWindowChatMemory` is not an append-only history store. On `add`, it fetches the snapshot, appends messages, runs eviction, and calls `ChatMemoryRepository.saveAll`. `saveAll` **replaces the entire snapshot for the conversation ID**, rather than appending two new messages to a transaction log.

### 11.1. Model-Independent Window Test

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(jdbcRepository)
        .maxMessages(6)
        .build();

String id = UUID.randomUUID().toString();

memory.add(id, List.of(
        new UserMessage("T1-U"),
        new AssistantMessage("T1-A")));
memory.add(id, List.of(
        new UserMessage("T2-U"),
        new AssistantMessage("T2-A")));
memory.add(id, List.of(
        new UserMessage("T3-U"),
        new AssistantMessage("T3-A")));

List<Message> before = memory.get(id);
assertEquals(6, before.size());

memory.add(id, List.of(
        new UserMessage("T4-U"),
        new AssistantMessage("T4-A")));

List<Message> after = memory.get(id);
assertTrue(after.size() <= 6);
assertFalse(after.stream()
        .anyMatch(m -> "T1-U".equals(m.getText())));
```

This snippet is for a Java test importing `List`, `UUID`, `UserMessage`, `AssistantMessage`, `Message`, `ChatMemory`, and JUnit. After eviction, **T1 may disappear from the JDBC snapshot**; if business needs full history for auditing, store raw history separately or use Session Memory event logs with proper retention.

### 11.2. Risk of Turn Truncation

When `maxMessages` is smaller than a single turn's length (e.g., a large tool loop), eviction should not leave an "orphaned" `ToolResponseMessage`. Spring AI 2.x trims at **turn boundaries**, so the actual stored count can be **fewer** than the configured limit. Never assert exact `maxMessages` after every `add`; assert valid roles/turns instead.

### 11.3. SystemMessage and Stored Content

Per Spring AI Chat Memory, `MessageWindowChatMemory` preserves `SystemMessage` by rule and evicts older system instructions when a new one arrives. However, in Section 7's app, `defaultSystem(...)` on ChatClient is an **application configuration** policy; do not assume every system prompt is persisted in JDBC memory. Tests must distinguish active system policies from history messages managed by `ChatMemory`.

### 11.4. When Does `ChatMemory.get` Differ from Raw DB Records?

`ChatMemory.get(id)` returns the currently managed window. `JdbcChatMemoryRepository.findByConversationId(id)` returns the stored snapshot for that ID; in standard `MessageWindowChatMemory` designs, the two nearly match, but can diverge if:
- the application uses a cache/decorator or summarization;
- direct repository writes occur outside ChatMemory;
- another request runs concurrently with a writer;
- custom code sets a different policy;
- schema/serializer migrations are incompatible.

Therefore, tests should compare *roles, ordering, and key markers* rather than comparing serialized JSON text as an immutable format.

## 12. JDBC Integration Tests with Testcontainers, Without an LLM

Section 9 tests a **real process restart**. Prior to running that, use Testcontainers to catch schema, serialization, and readback bugs in CI without a model provider.

### 12.1. Test Dependencies

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-postgresql</artifactId>
    <scope>test</scope>
</dependency>
```

Artifacts/test dependencies must be managed by the appropriate BOM. Testcontainers requires a working Docker runtime in the test environment, though **this lesson does not execute Docker or Maven**; learners practice in their own workspace.

### 12.2. JUnit 5: Two Repository Instances, One PostgreSQL

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.UUID;

import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.PostgresChatMemoryRepositoryDialect;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class JdbcRepositoryRecoveryIntegrationTest {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:16-alpine")
                    .withDatabaseName("chat_memory_test")
                    .withUsername("test_user")
                    .withPassword("test_password");

    static DataSource dataSource;

    @BeforeAll
    static void setupSchema() {
        DriverManagerDataSource ds = new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());

        new ResourceDatabasePopulator(new ClassPathResource(
                "org/springframework/ai/chat/memory/repository/jdbc/"
                + "schema-postgresql.sql")).execute(ds);

        dataSource = ds;
    }

    private ChatMemoryRepository freshJdbcRepository() {
        return JdbcChatMemoryRepository.builder()
                .jdbcTemplate(new JdbcTemplate(dataSource))
                .dialect(new PostgresChatMemoryRepositoryDialect())
                .build();
    }

    @Test
    void newRepositoryObjectCanReadPreviouslyPersistedMessages() {
        String id = UUID.randomUUID().toString();

        ChatMemoryRepository writer = freshJdbcRepository();
        writer.saveAll(id, List.of(
                new UserMessage("ORBIT-26"),
                new AssistantMessage("Noted.")));

        // Do not reuse the writer repository object.
        ChatMemoryRepository reader = freshJdbcRepository();
        List<Message> restored = reader.findByConversationId(id);

        assertEquals(2, restored.size());
        assertEquals(MessageType.USER,
                restored.get(0).getMessageType());
        assertEquals("ORBIT-26", restored.get(0).getText());
        assertEquals(MessageType.ASSISTANT,
                restored.get(1).getMessageType());
        assertEquals("Noted.", restored.get(1).getText());

        String differentId = UUID.randomUUID().toString();
        assertTrue(reader.findByConversationId(differentId).isEmpty());
    }
}
```

**Regarding packages/imports:** Spring AI 2.1 has different JDBC packages depending on the artifact; use your IDE/Javadoc to select the right `JdbcChatMemoryRepository` and `PostgresChatMemoryRepositoryDialect` classes for your dependency. This integration pattern tests the **JDBC datasource → schema → writer → fresh reader** flow without requiring a `ChatModel` bean. If the project uses auto-config, replace `freshJdbcRepository()` with an appropriate application context/slice; avoid pulling in a full `@SpringBootTest` that accidentally creates a provider client requiring an API key.

**Important:** the test above proves **persistence via a new object in the same process**, **not JVM restart**. The acceptance check in Section 9 must still be run because it catches profile/DB URL/volume/bean-wiring bugs that only surface across two startups.

### 12.3. Intentional Failure Testing

Before trusting a PASS result, test controlled failures:
- Point `dataSource` to an empty DB **without a schema**: `saveAll` must throw an error, not pretend to save to RAM.
- Initialize a reader against a **different database**: `findByConversationId(id)` must be empty. This proves the test truly depends on the DB.
- Restrict account privileges to SELECT-only: writes must fail, not report "saved".
- Use a different ID C2: no C1 markers.
- Call `deleteByConversationId(C1)` and read back: messages are gone from the canonical repository.

Run these failure tests against an **isolated test database**, never altering real production schemas.

### 12.4. Automating "Restart" with Two Processes

For a **true** automated E2E test, run the application twice under a process supervisor/test harness:

```text
start PostgreSQL container + persistent test volume
start app-process-A with --spring.profiles.active=local
wait until health check READY
POST C1 with marker
read DB, assert marker exists
stop app-process-A; assert process gone
start app-process-B with SAME datasource settings
read DB with fresh connection; assert prior marker
POST C1 follow-up; capture prompt or verify persistence
POST C2; assert isolation
stop app-process-B
cleanup only TEST data/volumes at the end
```

This is a **test plan**, not a ready-made script file. For CI, use dedicated fixtures and app ports, real health/readiness probes, bounded timeouts, and record process/container IDs. If a fake model provider is wired in a test profile, E2E tests will not be disrupted by external token quotas or network flakiness.

## 13. Moving Legacy InMemory Data to JDBC: No Magic Wand

Replacing `InMemoryChatMemoryRepository` with `JdbcChatMemoryRepository` **does not automatically migrate objects living in the heap**. If the old JVM has already shut down without backups or another history source, messages that only lived in RAM **cannot be recovered**. Make an explicit decision:

| Case | Strategy |
| --- | --- |
| Demo chatbot with no data worth keeping | Switch backend and accept old conversations starting fresh. |
| Separate business history exists in DB/logs | Backfill from that source, mapping schema/roles properly. |
| Old in-memory process is still running | Pause traffic, copy snapshots per ID to JDBC before shutdown. |
| Multi-instance system with fragmented RAM | Must scan/copy from **each live instance**, resolving ID collisions and races; a global snapshot may not exist. |
| Sensitive data present | Enforce consent/retention/authorization; never silently copy every ID. |

### 13.1. Backfilling While the RAM Source Is Still Alive

Example code **to run only in a protected migration job**, after writers to the RAM repository have been blocked:

```java
ChatMemoryRepository sourceRam = existingInMemoryRepository;
ChatMemoryRepository targetJdbc = preparedJdbcRepository;

for (String id : sourceRam.findConversationIds()) {
    // 1. Check ownership/permissions, retention policy, and namespace.
    // 2. Block writes to the same id throughout the snapshot duration.
    List<Message> sourceMessages =
            sourceRam.findByConversationId(id);

    if (!sourceMessages.isEmpty()) {
        targetJdbc.saveAll(id, List.copyOf(sourceMessages));
    }

    List<Message> restored = targetJdbc.findByConversationId(id);

    // 3. Compare count/role/text/sequence supported by the backend;
    // 4. Report missing tool messages/metadata that cannot be stored.
    // 5. Audit results using requestId/opaque ID, never print raw content.
}
```

`sourceRam` and `targetJdbc` are **two separate repositories** explicitly supplied to the migration job. `saveAll` **replaces snapshots**; never run the job while ChatClient continues writing to RAM/JDBC concurrently and expect last-write-wins to stay accurate.

### 13.2. Safer Cutover Procedure Than Hot-Copying

1. **Plan:** inventory memory sources and owned conversations, finalize retention, pick a migration window.
2. **Backup:** back up the existing DB; prepare target schema, indexes, and permissions.
3. **Quiesce:** pause accepting/sending turns to RAM and wait for in-flight writes to finish; otherwise you need dual-write/CDC with an explicit conflict policy.
4. **Copy:** read snapshots from RAM sources **while they remain alive**, converting typed messages in valid order.
5. **Verify:** check counts, roles, IDs, and preservable timestamps; test sample conversations without exposing content.
6. **Switch:** update repository config to force all new requests onto JDBC; monitor errors and JDBC row counts.
7. **Retire:** shut down RAM sources only after verifying copied/new traffic, or after explicitly accepting old data loss.
8. **Rollback:** avoid reverting to empty RAM, which loses messages written **after cutover**; if rolling back, keep JDBC as the source of truth or run a tested reverse migration.

**Limitation:** InMemoryChatMemoryRepository holds only a **window snapshot**, not raw history already evicted. Backfilling cannot reconstruct turns evicted from the window. If auditing is required, restore from an independent **business source**.

### 13.3. Upgrading the JDBC Schema from Spring AI 1.x

When the JDBC repository already contains data from an older release, Spring AI 2.x adds the `sequence_id` column and `SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX` index. Upgrade docs describe per-conversation migration/backfill steps. Never drop tables whose data must be preserved; never trust `initialize-schema: always` to transform an old schema into the new one. Missing columns trigger SQL errors even when JDBC URL and credentials are valid.

Migration checklist order:
- Which tables and schema version currently exist in the DB?
- Do the `sequence_id` column and dialect-appropriate index exist?
- Does legacy data have stable ordering without colliding timestamps?
- Is the migration script executed once, backed up, and rollback-tested?
- Are Spring AI versions across all app instances schema-compatible during a rolling deploy?

## 14. Troubleshooting: From "Missing Table" to "Model Forgets"

### 14.1. Symptom and Verification Matrix

| Symptom | Possible Cause | Evidence/Fix |
| --- | --- | --- |
| `relation "spring_ai_chat_memory" does not exist` | PostgreSQL schema uninitialized; default property only initializes embedded DBs. | For **local**, set `spring.ai.chat.memory.repository.jdbc.initialize-schema=always`; for production, run dialect-appropriate migrations. |
| `column sequence_id does not exist` | Table from Spring AI 1.x, app upgraded to 2.x. | Run backed-up migration to add/backfill `sequence_id` and index; never drop production tables. |
| JDBC connect refused | DB stopped, wrong host/port, different Docker network. | `pg_isready`, `docker compose ps`, check `localhost` vs `postgres`. |
| Password authentication failed | Wrong credentials/secret, Postgres volume initialized with old credentials. | Check secret manager, DB role; changing `POSTGRES_PASSWORD` env does not update an already-initialized cluster's password. |
| Spring Boot creates wrong `ChatMemoryRepository` | Missing starter, custom `InMemory...` bean, multiple beans/DataSources. | Check bean injection, `@Qualifier`, dependency tree, and run `freshJdbcRepository()`. |
| Chatbot remembers before restart, forgets after | App connected to different DB, volume wiped, different ID, different profile, still in-memory. | Verify same DB/volume/PID, schema, C1; query SQL while app is stopped. |
| DB has rows but model claims it forgot | Wrong `conversationId`, Advisor not attached, window eviction, prompt too long, model hallucination. | Capture `Prompt.getInstructions()` with fake model; read `ChatMemory.get(C1)`. |
| Only USER present, ASSISTANT missing | Model error, canceled stream, post-call write failed, request in-flight. | Inspect error/terminal signals and pre/post-model persistence; never assume every failed request rolled back. |
| USER/ASSISTANT order wrong | Legacy schema, SQL ordering, concurrency, or custom writer. | Check `sequence_id`, window policy, version migration, and request timing. |
| Unique/constraint violation on save | Concurrent writes, schema mismatch, abnormal transaction. | Inspect transaction/SQL states; test two concurrent writers on same ID. |
| Table initialized on every restart | `always` in dev or schema script executed every boot. | With populated DBs, valid scripts are usually idempotent; production uses migrations/`never`. |
| Tool results disappear after restart | Legacy `JdbcChatMemoryRepository` does not persist tool call messages. | Use `Session Memory JDBC` if persisted tool history is needed. |
| RAG still surfaces deleted data | Vector Store is separate from JDBC Chat Memory. | Delete vector documents/caches per policy, not just `memory.clear`. |
| DB reads fast yet prompt is huge | Increased memory window or RAG topK; message count differs from tokens. | Measure input tokens, summarize/select context, cap prompt budget. |
| User B sees conversation A | Controller trusts client-supplied ID without owner verification. | Protect at service/API and every retrieval source; never treat UUID as an access token. |

### 14.2. Safe Inspection Commands in Local Environments

```bash
docker compose ps
docker compose logs --tail=100 postgres
docker compose exec postgres pg_isready -U chat_demo -d chat_memory_demo
```

In SQL:

```sql
SELECT current_database(), current_schema(), current_user;

SELECT table_name
FROM information_schema.tables
WHERE table_schema = current_schema()
  AND table_name = 'spring_ai_chat_memory';

SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'spring_ai_chat_memory'
ORDER BY ordinal_position;
```

Never enable SQL DEBUG logging printing bind parameters on production databases holding PII; user message content can leak into logs. To debug JDBC, use error codes, operation names, dialect name, pool saturation, message count, duration, and controlled request correlation IDs.

### 14.3. Why Resetting the Postgres Password via Compose Fails

The official PostgreSQL image applies `POSTGRES_PASSWORD` only when **initializing a new data directory**. If the named volume already holds a cluster, changing the container's env var does not execute `ALTER ROLE ... PASSWORD`. This is an environment gotcha often mistaken for a Spring AI bug. Locally, update the password via DB admin commands or intentionally recreate **test-only data**; never delete volumes holding data you need to keep.

### 14.4. Test Failures May Be Fixture Failures

A `@SpringBootTest` with a real `ChatModel` provider can fail before testing the repository due to a missing API key. To test pure JDBC, use `JdbcRepositoryRecoveryIntegrationTest` which wires only `DataSource`, `JdbcTemplate`, the repository, and the schema. For end-to-end HTTP tests, wire a fake model in a dedicated test profile to avoid external provider latency and costs.

## 15. Security, Privacy, Retention, and Backups

### 15.1. DB Accounts and Sensitive Information

Conversations may contain project codes, emails, internal info, tool outputs, and user data. Moving to persistent JDBC makes data outlive **the JVM lifespan**, requiring new policies:

- DB roles may only read/write granted schemas and tables; never run the app as a superuser.
- Use TLS, firewalls, network segmentation, secret managers, and rotation.
- Never log raw `UserMessage`, `AssistantMessage`, API tokens, filter metadata, or SQL bind values.
- Never use `conversationId`/`userId` as Micrometer/Prometheus labels (high cardinality and identifier leaks).
- Document retention periods, legal basis for processing, deletion request workflows, and backup retention.
- For restricted internal data, avoid external model providers without formal approval.
- Store only **messages needed** for context. Do not treat ChatMemory as a complete immutable audit archive.

### 15.2. Authorization Before Every Memory Lookup

A UUID `conversationId` is not enough. On every read/write/delete, the application must look up the owner/tenant record using **authenticated** details from the security context. In multi-tenant systems, maintain a business table:

```sql
-- ILLUSTRATIVE business schema, not a Spring AI table.
CREATE TABLE app_conversation (
    id UUID PRIMARY KEY,
    owner_user_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

In production APIs, `owner_user_id` must come from `Authentication` (never trust `userId` sent in the body). Check authorization **before** `ChatMemory.get`, `ChatClient.prompt`, `deleteByConversationId`, and vector memory retrieval. The repository's `findConversationIds()` is a backend operations API, **not** an endpoint for listing "conversations I am allowed to view".

### 15.3. Conversation Deletion and Races with In-Flight Requests

`ChatMemory.clear(conversationId)` or `ChatMemoryRepository.deleteByConversationId(id)` deletes memory in **that repository**. However, if App A is calling the model while App B deletes C1, App A may write the assistant message after deletion and **resurrect the data**. If the app uses caches, sessions, or Vector Stores, clearing one JDBC table does not remove other copies.

A safer workflow includes:
1. Verify owner and deletion rights.
2. Mark `DELETING/DELETED` or a tombstone/generation in the application's source of truth.
3. Reject new requests and invalidate commit authority for stale writers.
4. Clear the primary repository, invalidate caches, and delete vector documents per retention.
5. Track/retry distributed cleanup steps, and reconcile backups and logs per policy.

**Do not expose an unauthenticated `DELETE /demo/chat/{id}` endpoint in the lab** to avoid modeling an unsafe attack surface.

### 15.4. Backup/Restore Is Different from Restart

| Failure | Does JDBC + PostgreSQL Handle It Automatically? |
| --- | --- |
| Spring Boot restart, DB untouched | **Yes**, committed data stays in the DB. |
| One app instance killed, new instance shares DB | **Possibly**, if data was committed and not stale/overwritten. |
| PostgreSQL container restart, named volume intact | Usually **yes**, per PostgreSQL/volume durability. |
| Volume/database deleted or disk lost | **No**; requires backups/replication and restore. |
| Bad schema migration/corrupt data | **Does not self-heal**; requires rollback/backups and migration processes. |
| Two concurrent requests overwrite snapshot | **No**; requires synchronization/CAS/serial turns. |
| Input messages exceed `maxMessages` window | Does not keep raw history automatically; snapshot may evict. |

Never claim in an acceptance report that "the system has disaster recovery" just because it passed a JVM restart test.

## 16. Extension: Spring AI 2.1 Session Memory JDBC

Spring AI 2.1 moves toward `SessionService` + `SessionRepository` with an **append-only event log**, active views, and compaction. `JdbcSessionRepository` uses tables **`AI_SESSION`**, **`AI_SESSION_INDEX`**, and **`AI_SESSION_EVENT`**, distinct from legacy Chat Memory's **`SPRING_AI_CHAT_MEMORY`** table.

### 16.1. Swapping Starters and Wiring — A Different Design

When building a new system on Spring AI 2.1+ rather than maintaining legacy Chat Memory:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

Dedicated local configuration for Session JDBC:

```yaml
spring:
  ai:
    session:
      repository:
        jdbc:
          initialize-schema: always
```

This is a **different property** from `spring.ai.chat.memory.repository.jdbc.initialize-schema`. Production should use `never` with controlled schema migrations. Given a DataSource, the starter auto-configures `JdbcSessionRepository` and `SessionService`.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

@Bean
ChatClient sessionChatClient(
        ChatModel model, SessionService sessionService) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    SessionAdvisors.builder(sessionService).build())
            .build();
}

String answer = sessionChatClient.prompt()
        .user("Please repeat the project code ORBIT-26.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`authorizedSessionId` has already been authorized by the application. A Session ID is required on every call, and **there is no shared default session**. In an application with both legacy and Session Memory, never run both Advisor sets concurrently on the same user turn without defining a source of truth, to avoid duplicating history.

### 16.2. Restart Criteria with Session Memory

**The PID-A → PID-B flow stays the same**, though data evidence changes:

- Before restart, read `SessionService.getEvents(id)` or `SessionRepository` to inspect events.
- After restart, `SessionService.getActiveMessages(id)` reconstructs the active view and supplies model memory for the old session.
- `AI_SESSION_EVENT` retains original events even after the active view is compacted.
- `EventFilter` or compaction may omit portions of raw history from the prompt; do not mistake this for data loss.
- JDBC Session supports event versioning and `appendEvents(expectedVersion)`; data is appended, unlike `saveAll` snapshot replacement.
- Per Session ChatClient docs, **serialize one ChatClient call per session at a time** so tool pause/resume flows do not interleave.

### 16.3. Cannot Automatically Read Legacy Tables

**This is not an automatic data migration:** passing a session ID equal to an old `conversationId` will not make `JdbcSessionRepository` read from `SPRING_AI_CHAT_MEMORY`. When migrating, convert legacy messages into event logs with proper types/ordering/metadata, standardize ownership/retention, and verify the resulting prompts. For tool-heavy systems, Session JDBC is preferred because legacy `JdbcChatMemoryRepository` **does not support tool call messages** and may silently drop them on save.

## 17. Monitoring Performance and Consistency After Cutover

The capstone does not end at "messages survive restart". Moving data from the JVM heap to JDBC adds I/O latency and concurrency risks. Establish at least a before/after baseline.

### 17.1. Metrics to Track

| Metric | Placement | Signal |
| --- | --- | --- |
| `chat.memory.repository.find.latency` | `ChatMemoryRepository.findByConversationId` | DB read latency, cache misses/pool wait. |
| `chat.memory.repository.save.latency` | `ChatMemoryRepository.saveAll` | Snapshot replacement/transaction cost. |
| `chat.memory.repository.errors` | Find/save/delete | Schema errors, timeouts, DB down. |
| `chat.memory.snapshot.message_count` | After load or save | Oversized windows, anomalous data. |
| `chat.client.latency` | Around `ChatClient` | End-to-end across model, RAG, memory, tools. |
| `gen_ai.client.operation` | Spring AI model observation | Model latency, **not equivalent to JDBC latency**. |
| `gen_ai.client.token.usage` | Model adapter/provider | Input/output tokens and cost trends. |
| `db.vector.client.operation` | Vector Store if using RAG | Retrieval/embedding overhead. |
| `chat.memory.stale_or_conflict` | Application-specific | Lost updates/stale cache when versioning is checked. |

The `chat.memory.*` meters in this table are **custom recommendations**, not Spring AI defaults. Place Timers around **individual repository methods**; do not label inclusive `MessageChatMemoryAdvisor` time as "JDBC time", because it includes model/provider calls and inner Advisors.

**Never use `conversationId` or `userId` as metric labels**. High-cardinality values can overload monitoring systems and leak metadata. Log SQL error details and correlation IDs masked inside a separately protected audit system.

### 17.2. A Shared DB Does Not Automatically Prevent Lost Turns

In legacy `MessageWindowChatMemory`:

```text
App A: find(C1) -> snapshot V
App B: find(C1) -> snapshot V
App A: saveAll(C1, V + UserA)  -> committed
App B: saveAll(C1, V + UserB)  -> committed
Final snapshot: V + UserB (UserA may be lost)
```

Two successful writes do not mean two updates were merged. `saveAll` **replaces the entire snapshot**, and standard `ChatMemoryRepository` has no `expectedVersion`.

When production allows multiple requests for the same ID:
- serialize **the entire user turn** per conversation (queue/actor/distributed claim);
- or use a custom versioned CAS backend, recognizing that CAS writes do not serialize model inference itself;
- apply idempotency on client retries; distinguish request ID from conversation ID;
- handle rollback/fencing when a worker loses write authority after a timeout.

**Single-JVM `synchronized`** or sticky sessions do not prevent lost updates across multiple replicas. A `PostgreSQL transaction` wrapping only `saveAll` also cannot protect against two nodes having already read stale snapshot V beforehand.

### 17.3. History Window and Token Cost

JDBC preserves snapshots across restarts, yet **does not automatically lower token costs**. With a 12-message window, the model may still receive all 12 messages (plus system prompt, RAG documents, tool results, and output reserves). Long messages can blow the budget even with a small message count.

Reports should compare:
- P95 of `repository.find/save` before/after cutover;
- P95 of ChatClient/model separately;
- stored message count, input/output tokens;
- evicted/summarized turn counts;
- write failure rates;
- recovery quality after process restarts.

If the bottleneck is provider inference or embeddings, putting a cache in front of JDBC will not reduce token context; you must optimize prompts/windows/RAG with proper benchmarks.

## 18. Extended Exercises and Test Scenarios

### Exercise 1 — Proving RAM Is Ephemeral

Run the chatbot with `InMemoryChatMemoryRepository`, write C1, then restart the app. Read `memory.get(C1)`.

**Pass criteria:** C1 is empty on the new process (absent external persistence), and you understand why same-JVM unit tests do not prove restart recovery.

### Exercise 2 — Swapping to the Right Repository

Add the JDBC starter, PostgreSQL datasource, and `MessageWindowChatMemory.builder().chatMemoryRepository(repo)`. Verify the injected bean type.

**Pass criteria:** no `new InMemoryChatMemoryRepository()` left in production wiring, and test H2 is not picked up by mistake.

### Exercise 3 — Fixing Missing Schema Errors

Keep PostgreSQL empty, temporarily omit `initialize-schema: always`, and observe the failure. Then enable `always` in the local profile.

**Pass criteria:** distinguish a successful JDBC connection from a valid schema. Know production should use Flyway/Liquibase and `never`.

### Exercise 4 — Two-JVM Evidence Report

Run app PID-A, send C1, check SQL, stop PID-A, start PID-B against the **same DB**, call old C1, and verify history.

**Pass criteria:** present all three proofs — new process, old DB, and old messages — never relying on the model answer as the sole proof.

### Exercise 5 — Isolating C1/C2

Create C1 with marker `ORBIT-26` and C2 with `LUNAR-17`. Read from a fresh repository after restart.

**Pass criteria:** C1 has no LUNAR-17 and C2 has no ORBIT-26; additionally, user B is rejected by the API when attempting to use C1 once authorization is wired.

### Exercise 6 — Verifying Order and Timestamps

Write three USER/ASSISTANT pairs, read back via JDBC, check ascending `sequence_id` ordering and `Instant` type for `CONVERSATION_TS`.

**Pass criteria:** do not blindly assert `Message.equals` against freshly built objects since JDBC attaches timestamp metadata.

### Exercise 7 — Turn-Boundary Eviction

Set `maxMessages(6)` and add 4 turns. Verify old `T1` is evicted while remaining turns are never split mid-user/assistant pair.

**Pass criteria:** distinguish a "JDBC persistent window" from permanent raw history.

### Exercise 8 — Migrating Live RAM

On a still-running local app, pause writers, read `sourceRam.findConversationIds()`, copy snapshots to `targetJdbc.saveAll`, and reconcile.

**Pass criteria:** understand RAM data cannot be recovered once the process dies, and copy jobs require authorization/retention/write coordination.

### Exercise 9 — Testcontainers Without an AI Provider

Run `JdbcRepositoryRecoveryIntegrationTest` in CI with PostgreSQL Testcontainers, initialize the schema, write with repository #1, and read with repository #2.

**Pass criteria:** test runs without an API key, while clearly noting it does not yet prove a JVM restart.

### Exercise 10 — Connectivity Failures

Stop PostgreSQL while the app is running, send a new request, observe the write failure; restore the DB and reconcile state.

**Pass criteria:** never report saved just because the model answered; handle indeterminate/partial writes and bounded retries.

### Exercise 11 — Not Confusing Tool History

Use a mock tool returning `TOOL_RESULT`; observe that legacy `JdbcChatMemoryRepository` does not store complete tool-call transcripts per docs. Try the equivalent design with `SessionAdvisors`/JDBC Session Repository.

**Pass criteria:** know the difference in tool history between legacy snapshots and event logs, avoiding false claims of full persistence when the backend drops tool messages.

### Exercise 12 — One Conversation, Two Writers

Create a barrier for two `MessageWindowChatMemory.add(C1, ...)` calls sharing a repository. After both read the old snapshot, let them write concurrently.

**Pass criteria:** reproduce the lost-update risk and propose a distributed queue/lock or source-of-truth CAS.

### Exercise 13 — Safe Conversation Deletion

Run `chatMemory.clear(C1)`, inspect the DB, then simulate an in-flight request writing back to C1 after deletion.

**Pass criteria:** recognize the need for tombstones/generations, authorization, cache/vector invalidation, and retriable deletion.

### Exercise 14 — Deployment Rollback

After JDBC receives 10 new turns, suppose the app must roll back code. Design a rollback plan without losing those 10 turns committed to JDBC.

**Pass criteria:** do not roll back to blank RAM; keep the DB as the source of truth or run a tested reverse migration.

### Exercise 15 — Session JDBC Branch

Use `spring-ai-starter-model-session-jdbc`, `SessionAdvisors`, and a stable session ID; run PID-A → PID-B and compare `AI_SESSION_EVENT`/active views.

**Pass criteria:** do not expect `SessionRepository` to read `SPRING_AI_CHAT_MEMORY`; know Session ID is required and tool events persist properly.

## 19. Capstone Grading Rubric

Suggested **100-point** rubric:

| Category | Points | Required Evidence |
| --- | ---: | --- |
| PostgreSQL, DataSource, and schema | 15 | Compose/profile, live DB, proper tables/columns/indexes. |
| Proper JDBC + Memory Advisor wiring | 20 | Real ChatMemoryRepository bean, ChatMemory window, ChatClient default Advisor, per-request ID. |
| **Real process restart** | **25** | Stopped PID-A, new PID-B, same DB/ID, queries reading back old messages. |
| Typed message/isolation tests | 15 | JUnit/Testcontainers or fake-model prompt capture, C1/C2 isolated. |
| Errors, migration, and rollback | 10 | Missing schema/DB down/RAM-history plan, no unintended data loss. |
| Data security and operations | 10 | Authorization/retention, no prompt/secret leaks, backup/restore distinction. |
| Acceptance report and trade-off analysis | 5 | Logical report, window/token/concurrency notes, Session JDBC alternative. |
| **Total** | **100** | Reproducible completion. |

**Mandatory completion gate:** the **PID-A → PID-B with same DB/ID** step must have evidence. Even with high scores elsewhere, skipping this step fails to prove "post-restart recovery".

### 19.1. Acceptance Report Template

```text
SPRING_AI_MEMORY_ADVISORS — CAPSTONE JDBC RESTART

Version: Spring AI ______ / Spring Boot ______ / Java ______
Database: PostgreSQL ______ / schema ______ / volume ______
ChatMemoryRepository: JdbcChatMemoryRepository verified? YES/NO
Window: maxMessages = ______
C1: [opaque test UUID]
C2: [opaque test UUID]

Before restart:
  app process PID-A: ______
  C1 rows / USER / ASSISTANT: ______
  marker present from repository read: YES/NO

Stop:
  PID-A exited: YES/NO
  DB and volume unchanged: YES/NO

After restart:
  app process PID-B: ______
  PID-B != PID-A: YES/NO
  same DB/schema/C1: YES/NO
  C1 previous typed messages restored: YES/NO
  C1 follow-up persisted: YES/NO
  C2 isolated: YES/NO

Additional:
  schema/version migration checked: YES/NO
  secret/PII logging avoided: YES/NO
  DB outage behavior noted: YES/NO
  rollback plan present: YES/NO
  storage-only Testcontainers result: PASS/FAIL/NOT_RUN

RESULT = PASS / FAIL / BLOCKED
Evidence: metadata logs, sanitized SQL counts, test output.
```

The report must contain only **test IDs and permitted metadata**, never real customer conversations, production credentials, or full prompts.

## 20. Key Takeaways and References

1. **Restart tests must replace the real JVM**, keeping the DB/volume and conversation ID; creating a new bean in the same JVM only proves the bean itself is stateless.
2. **The JDBC starter only switches the backend for new memory**; it does not automatically migrate messages already in `InMemoryChatMemoryRepository`.
3. **Spring AI 2.x JDBC uses `sequence_id`** to restore messages in order; 1.x schemas may require migration.
4. **PostgreSQL schema init does not run by default** when set to `embedded`; `always` is for local practice, while `never` with Flyway/Liquibase is for production.
5. **`MessageChatMemoryAdvisor` requires a conversation ID on every turn**, while `JdbcChatMemoryRepository` saves snapshots trimmed by `MessageWindowChatMemory` per policy.
6. **Model answers are not persistence proof.** Check SQL, typed messages, captured prompts, and ID isolation.
7. **`ChatMemoryRepository.saveAll` replaces snapshots**, so a shared DB does not automatically prevent lost updates across concurrent writers.
8. **Legacy JDBC Chat Memory does not persist complete tool calls/results**; Session Memory JDBC is the Spring AI 2.1+ path for event logs and compaction.
9. **Privacy, backup/restore, TTL/retention, and data deletion** are integral to persistent memory systems, not optional afterthoughts once the capstone runs.
10. **Most critical acceptance proof:** PID-A exited, new PID-B started, **C1 and PostgreSQL remain the exact same source**, and old typed memory is read back.

### Official Sources to Verify per Version

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `JdbcChatMemoryRepository`, JDBC starter, schema, timestamps, tool-message limitations, and migration.
- [Spring AI — Upgrade Notes 2.0](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): JDBC `sequence_id` migration, module/package renames, and message ordering.
- [Spring AI — Upgrade Notes 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): deprecated Chat Memory APIs and rationale for migrating to Session Memory.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor ordering and context propagation.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `defaultAdvisors` and per-request `advisors`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): ToolCallingAdvisor, message history inside/outside loops.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, append-only event log, SessionAdvisors.
- [Spring AI — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION`/`AI_SESSION_EVENT`, dialects, and schema init.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): Session IDs, serial execution, tool handling.
- [Testcontainers Java — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL container and Testcontainers 2.x compatible dependencies.
- [Spring Boot — JDBC Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html): DataSource, JDBC, and connection configuration.
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): distinguishing post-restart persistence from backup/restore after data corruption.











