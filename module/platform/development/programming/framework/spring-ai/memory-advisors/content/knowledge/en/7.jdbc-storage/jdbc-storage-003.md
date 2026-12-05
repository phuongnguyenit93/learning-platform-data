# Message Storage Schema and Choosing a Database Dialect

## 1. Why Understand Schema and Dialect?

A programming study assistant using `ChatClient` and `MessageChatMemoryAdvisor` can remember recent exchanges with `ChatMemory`. If it uses `InMemoryChatMemoryRepository`, that memory is usually lost when the process stops. `JdbcChatMemoryRepository` solves the need to **persist the messages managed by memory into a relational database**, so the application can read them back after a restart.

When moving to JDBC, there are two separate concerns to understand:

1. **Schema**: the database must have the table, columns, data types, and indexes that the repository expects; in particular, it must store message ordering within the same conversation.
2. **Dialect**: database engines such as PostgreSQL, MySQL, and SQL Server differ in SQL syntax and data type handling. Spring AI uses a dialect layer to generate compatible queries, along with matching schema initialization scripts.

This lesson belongs to the **JDBC Storage** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. These topics support the overall goal: managing context with `ChatMemory`, `ChatMemoryRepository`, and an Advisor attached to `ChatClient`; practicing reading/writing messages, window limits, combining semantic memory with a Vector Store, controlling privacy, cost, and consistency.

**Learning outcomes**

- Identify the structure of the `SPRING_AI_CHAT_MEMORY` table and the roles of `conversation_id`, `content`, `type`, `timestamp`, and `sequence_id`.
- Explain why Spring AI 2.0 added `sequence_id` instead of sorting purely by timestamp.
- Distinguish between **runtime SQL dialect** and **database platform for schema script selection**.
- Configure the JDBC starter, datasource, and schema initialization policy for development or production environments.
- Create a conversation, save/read messages back, and inspect the data directly with SQL.
- Outline a schema upgrade plan from Spring AI 1.x, run migrations, and enforce multi-user data isolation.

> **API version:** the primary examples follow `JdbcChatMemoryRepository` from the Spring AI 2.0/2.1 line. Starting in **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and the corresponding JDBC repositories are marked *deprecated*, scheduled for removal in **3.0.0**; new applications should consider **Session Memory JDBC**. The two mechanisms use **different schemas**, compared at the end of this lesson. Do not apply the SQL shown here to Session Memory tables.

## 2. How ChatMemory, Repository, and Database Connect

`ChatMemory` decides which messages **remain retained as context**. `ChatMemoryRepository` takes responsibility for saving/reading the message state provided by memory. `JdbcChatMemoryRepository` implements the repository contract over JDBC, while `MessageChatMemoryAdvisor` connects memory to `ChatClient`.

```mermaid
flowchart TD
    U["Learner asks a new question"] --> CC["ChatClient"]
    CC --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory (MessageWindowChatMemory)"]
    M <-->|"findByConversationId / saveAll / delete"| R["JdbcChatMemoryRepository"]
    R --> D["JdbcChatMemoryRepositoryDialect"]
    D <-->|"Database-specific SQL"| DB[("SPRING_AI_CHAT_MEMORY")]
    M --> A
    A --> MODEL["ChatModel / LLM"]
    MODEL --> A
    A --> CC
    CC --> U
```

A typical turn proceeds as follows:

1. The application authenticates the user and resolves `conversationId`.
2. The Advisor reads the messages currently in memory for that conversation.
3. `ChatClient` injects the selected messages into the prompt and calls the model.
4. The Advisor updates `ChatMemory` with the new turn's data according to the version's behavior.
5. `MessageWindowChatMemory` applies the window limit; the repository persists **the retained state** to the database.

**JDBC persistence does not mean storing the complete history.** If `MessageWindowChatMemory` retains only 10 messages, older rows may be removed from the table when saving the new window. To export every turn since day one, you must design a dedicated domain `chat_history` store or choose a session architecture that fits that requirement.

### 2.1. Contract at the repository layer

`ChatMemoryRepository` supports these core operations:

```java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
```

These are simplified signatures for illustration. `saveAll` persists **the entire new message state of the conversation**, rather than functioning as an arbitrary SQL `INSERT` per call. In the JDBC implementation, replacing state can involve **deleting the conversation's existing rows and inserting the retained rows** inside a transaction. Consequently, rows evicted from the window no longer remain in the table.

`findConversationIds()` can return IDs across multiple users sharing the database. This API **does not enforce tenant/user authorization itself**. Expose it only to trusted server-side components.

## 3. Standard Schema of JdbcChatMemoryRepository

In Spring AI 2.0/2.1, the JDBC starter uses the **`SPRING_AI_CHAT_MEMORY`** table. Each row represents **one message currently stored by the repository**, and rows are grouped by a shared `conversation_id`.

| Column | Purpose | Notes |
| --- | --- | --- |
| `conversation_id` | Logical key grouping messages by conversation. | Standard PostgreSQL script uses `VARCHAR(36) NOT NULL`. Does not include a tenant or user ID by default. |
| `content` | Text content of the message. | SQL type depends on database; PostgreSQL uses `TEXT NOT NULL`. Content may include personal data. |
| `type` | Message role: `USER`, `ASSISTANT`, `SYSTEM`, `TOOL` per schema. | This is the **allowed type in the table**, not a guarantee that every message type is fully preserved by the repository. |
| `timestamp` | Creation timestamp of the message. | Retained for display/time comparison; starting in 2.0, no longer the primary ordering source. |
| `sequence_id` | Sequence number of the message **within a conversation**. | Added in Spring AI 2.0; required for 2.0+ repositories to query in the right order. |

### 3.1. PostgreSQL example: reference DDL from Spring AI 2.0.1

Below is the PostgreSQL schema structure provided by Spring AI in the 2.0.1 line (formatted for readability). In real projects, prefer **the script packaged inside your exact dependency version**, because schemas can change in later releases:

```sql
CREATE TABLE IF NOT EXISTS SPRING_AI_CHAT_MEMORY (
    conversation_id VARCHAR(36) NOT NULL,
    content TEXT NOT NULL,
    type VARCHAR(10) NOT NULL
        CHECK (type IN ('USER', 'ASSISTANT', 'SYSTEM', 'TOOL')),
    "timestamp" TIMESTAMP NOT NULL,
    sequence_id BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_TIMESTAMP_IDX
    ON SPRING_AI_CHAT_MEMORY(conversation_id, "timestamp");

CREATE INDEX IF NOT EXISTS SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY(conversation_id, sequence_id);
```

Key takeaways from the DDL:

- **One conversation has many rows**; repeating `conversation_id` is normal, so do not put a `UNIQUE` constraint on this column alone.
- `sequence_id` is scoped **within a single conversation**. Two different conversations can both have messages numbered 0, 1, 2.
- The `(conversation_id, sequence_id)` index serves queries retrieving messages in logical chronological order; the timestamp index supports time-based operations.
- PostgreSQL quotes `"timestamp"` in double quotes; do not blindly copy this identifier quoting syntax to every DBMS.
- The `VARCHAR(36)` length means identifier strings longer than 36 characters do not fit the default schema. A **standard string UUID (36 characters)** is a straightforward choice. An application-crafted ID like `tenant-123:user-456:conversation-789` can exceed the column length.
- This script has no `tenant_id`, `user_id`, `expires_at`, or audit status columns. Those requirements must be handled in a business/conversation registry layer or a separate data store design.

**Do not treat the example DDL as a general migration script.** On a database that already has the table, running `CREATE TABLE IF NOT EXISTS` successfully **does not add a missing `sequence_id` column**, nor does it fix old columns with mismatched types.

### 3.2. Schema supports the TOOL role, yet the repository has limits

The schema includes the `'TOOL'` value in `type`. However, per Spring AI documentation, `JdbcChatMemoryRepository` **does not fully preserve tool-call messages**: `AssistantMessage` instances with tool calls and `ToolResponseMessage` instances are **filtered out when saving**. This is a repository limitation, not something solved merely by expanding the allowed types in DDL.

If a product must faithfully replay every tool execution, tool output, and multi-step ordering, choose a suitable storage mechanism such as Session Memory or a dedicated audit/history store. Do not interpret "the table allows `TOOL`" as "JDBC memory persists complete tool history."

## 4. Why Did Spring AI 2.0 Add sequence_id?

In some Spring AI 1.x schemas, the repository relied on `timestamp` to order messages. This is a fragile assumption: database timestamp precision may not distinguish two messages written close together. MySQL/MariaDB with default second-level timestamp precision is a classic example.

Suppose the user speaks and the assistant replies within the same second:

| conversation_id | type | timestamp | sequence_id (2.0+) |
| --- | --- | --- | --- |
| `c-100` | USER | `10:00:01` | 0 |
| `c-100` | ASSISTANT | `10:00:01` | 1 |
| `c-100` | USER | `10:00:01` | 2 |
| `c-100` | ASSISTANT | `10:00:01` | 3 |

With `ORDER BY timestamp`, the ordering of rows with identical timestamps **is not guaranteed**. With `ORDER BY sequence_id` scoped to a conversation, results remain deterministic and preserve the logical order assigned by the repository.

Illustrative PostgreSQL query:

```sql
SELECT conversation_id, sequence_id, type, content, "timestamp"
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = '550e8400-e29b-41d4-a716-446655440000'
ORDER BY sequence_id ASC;
```

The conversation ID value here is an **example**; replace it with a UUID generated by your application that actually exists in your test database. `sequence_id` may be reassigned when `saveAll` replaces window contents; do not treat it as a permanent audit record ID.

### 4.1. Timestamp still serves its own purpose

Spring AI 2.0+ retains the `timestamp` column as **the message creation time**. With the JDBC repository, read-back message metadata contains the key `JdbcChatMemoryRepository.CONVERSATION_TS` holding a `java.time.Instant`. The documentation notes that message timestamps are preserved when re-saving conversation state.

```java
List<Message> messages = chatMemory.get(conversationId);
for (Message message : messages) {
    Instant createdAt = (Instant) message.getMetadata()
            .get(JdbcChatMemoryRepository.CONVERSATION_TS);
    System.out.println(createdAt + " | " + message.getText());
}
```

This snippet requires importing `java.time.Instant`, `java.util.List`, `org.springframework.ai.chat.messages.Message`, and `org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository`. Messages constructed in RAM before saving may not have that timestamp metadata yet, since it is enriched by the JDBC repository on retrieval.

Because metadata changes after reading back, a freshly constructed message may **not satisfy `equals`** against a message read from JDBC even when text contents match. Tests should assert role/content and timestamps explicitly rather than relying on raw object equality.

## 5. Dialect: SQL Syntax Tailored to Each Database Engine

`JdbcChatMemoryRepositoryDialect` is the abstraction that enables the repository to generate or select database-compatible SQL for reading, writing, and deleting messages. For example, PostgreSQL, MySQL, and SQL Server can differ in column quoting, data types, syntax, and engine-specific behaviors.

### 5.1. Supported databases

According to Spring AI 2.1 documentation, JDBC chat memory dialects are provided for:

| Database | Corresponding Dialect | Usage notes |
| --- | --- | --- |
| PostgreSQL | `PostgresChatMemoryRepositoryDialect` | Uses script `schema-postgresql.sql`. |
| MySQL / MariaDB | `MysqlChatMemoryRepositoryDialect` | Choose script `schema-mysql.sql` and check collation/text types for your engine. |
| Microsoft SQL Server | `SqlServerChatMemoryRepositoryDialect` | Verify SQL syntax, schema, and DB permissions. |
| HSQLDB | `HsqldbChatMemoryRepositoryDialect` | Suitable for compatible test environments. |
| H2 | `H2ChatMemoryRepositoryDialect` | Can use an in-memory database for exercises. |
| Oracle Database | `OracleChatMemoryRepositoryDialect` | `sequence_id` type differs from PostgreSQL BIGINT; use the Oracle script. |
| SQLite | `SqliteChatMemoryRepositoryDialect` | Use the matching script and verify environment suitability. |

**This table describes the Spring AI 2.1 API line; older versions may list different dialects.** Never assume a database is supported based solely on having a JDBC driver. Check the documentation and installed starter before deploying.

### 5.2. Two easily confused kinds of "database selection"

| Mechanism | Purpose | How to configure |
| --- | --- | --- |
| **Runtime dialect**: `JdbcChatMemoryRepositoryDialect` | Selects SQL for `findByConversationId`, `saveAll`, `deleteByConversationId`, etc. | Repository builder uses the dialect detected from `DataSource` or explicitly set via `.dialect(...)`. |
| **Schema platform**: `spring.ai.chat.memory.repository.jdbc.platform` | Substitutes `@@platform@@` in the **table creation script** path. | Auto-initialization config property; defaults to detecting the database. |

These are two **related but distinct mechanisms**. For example, simply changing `platform: postgresql` in config is **not** a valid way to force a repository connected to a MySQL `DataSource` to execute PostgreSQL dialect SQL. Mismatched dialect/schema combinations can cause initialization or query failures.

In the Spring AI 2.1 documentation line, `JdbcChatMemoryRepositoryDialect.from(DataSource)` inspects the database product name from JDBC metadata to choose a dialect. For unrecognized databases, the fallback may be inappropriate, so **specify the dialect explicitly and test real queries** instead of assuming auto-detection covers unsupported databases.

### 5.3. Specifying the dialect in Java

Most Spring Boot applications only need the starter and `DataSource` configured; the repository is auto-configured. If you need explicit setup with `JdbcTemplate` or transaction control, you can construct the repository manually:

```java
import javax.sql.DataSource;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepositoryDialect;
import org.springframework.jdbc.core.JdbcTemplate;

// Place this code in a @Configuration or factory class of the application.
ChatMemoryRepository repository = JdbcChatMemoryRepository.builder()
        .jdbcTemplate(new JdbcTemplate(dataSource))
        .dialect(JdbcChatMemoryRepositoryDialect.from(dataSource))
        .build();
```

`dataSource` is an already-configured `DataSource`. If you know for sure the database is PostgreSQL, you can replace the dialect line with:

```java
.dialect(new PostgresChatMemoryRepositoryDialect())
```

That replacement is **a single builder call**, not a standalone Java statement; it requires importing `org.springframework.ai.chat.memory.repository.jdbc.PostgresChatMemoryRepositoryDialect`. Use it only when the database truly is PostgreSQL. If you declare a manual repository bean, you must **avoid creating two unambiguous beans of the same type** alongside auto-configuration.

To support another DBMS, you can implement a custom `JdbcChatMemoryRepositoryDialect` with the appropriate SQL and run integration tests against that database; modifying DDL alone is rarely sufficient.

## 6. Schema Initialization and Script Selection

Spring AI ships per-database SQL scripts on the classpath. For JDBC chat memory, the default path uses a placeholder:

```properties
spring.ai.chat.memory.repository.jdbc.schema=classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql
```

For example, on PostgreSQL when the detected platform is `postgresql`, the matching script is named `schema-postgresql.sql`. If your application requires custom schema SQL for a supported dialect, you can point `schema` to another location. The script must match both the database engine and the Spring AI version.

Three commonly used properties:

| Property | Default | Function |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | `embedded` | Controls when scripts run: `embedded`, `always`, `never`. |
| `spring.ai.chat.memory.repository.jdbc.schema` | `classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql` | SQL script initializing the table and indexes. |
| `spring.ai.chat.memory.repository.jdbc.platform` | Auto-detected | Platform name substituted into the `@@platform@@` placeholder. |

### 6.1. Using initialize-schema appropriately per environment

- **`embedded` (default):** runs the script for recognized embedded databases; convenient with H2/HSQLDB in development.
- **`always`:** runs schema initialization on startup, including for external databases. Suitable for experiments on a fresh, dedicated demo database; ensure the script is compatible and the DB account has privileges.
- **`never`:** skips running Spring AI's built-in script automatically. Recommended when Flyway, Liquibase, or database deployment workflows already manage the schema.

**Do not set `always` as a production migration strategy.** It is not schema-version aware and will not add missing columns to an existing table. In production, schema changes should be deployed through versioned migrations with backups and verification before the application uses them.

### 6.2. Distinguishing the schema script from the SQL query dialect

In the rare case where auto-detection picks the wrong platform, you can configure:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
            platform: postgresql
```

This configuration only illustrates **selecting the PostgreSQL script when the application genuinely uses PostgreSQL**. `platform` does not alter `spring.datasource.url`, install a driver, or guarantee the runtime dialect is right. When debugging, inspect the URL/driver, database metadata, runtime dialect class, and loaded schema script together.

## 7. Practical Example Setup with PostgreSQL

In this section, we use PostgreSQL and `MessageWindowChatMemory`. The goal is to save messages, read them back in the right order after constructing a new memory instance connected to the same database, and inspect the rows directly in the table.

### 7.1. Maven dependencies

Assuming the project already imports the appropriate Spring AI BOM, add the JDBC repository starter and matching driver:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

The Spring AI starter must stay aligned in version with the project's `ChatClient`/`ChatModel` modules. To call an LLM through `ChatClient`, also add a compatible model provider starter and API key configuration; the basic JDBC check below **does not require calling a model**.

### 7.2. application.yml for development

Assuming PostgreSQL is running at `localhost:5432` and the `spring_ai_learning` database has been created:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/spring_ai_learning
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
```

Set the `DB_USER` and `DB_PASSWORD` environment variables for the demo account; never commit credentials to Git. If the database itself does not exist yet, table initialization **will not create the database** for you. The connecting user must have privileges to create tables and indexes in the target schema.

For production PostgreSQL, replace `initialize-schema: always` with `never` and apply migrations before the application uses the repository. Do not grant the production runtime app DDL privileges unnecessarily.

### 7.3. Configuring ChatMemory with the auto-configured repository

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }
}
```

In this configuration, the starter creates the JDBC repository bean when the datasource and dependencies align; `ChatMemory` receives that bean via dependency injection. If the project already defines another `ChatMemory` bean, keep **one intentional configuration** to avoid ambiguity.

### 7.4. Writing and reading messages back in Java

Try the following in a `CommandLineRunner` inside a Spring Boot project connected to PostgreSQL:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcMemoryRoundTripDemo {

    @Bean
    CommandLineRunner tryJdbcMemory(ChatMemory memory) {
        return args -> {
            String conversationId = UUID.randomUUID().toString();
            System.out.println("Conversation ID = " + conversationId);

            memory.add(conversationId, List.of(
                    new UserMessage("I am learning Java 21."),
                    new AssistantMessage("I will use Java 21 examples.")
            ));
            memory.add(conversationId, List.of(
                    new UserMessage("What is ChatMemoryRepository used for?"),
                    new AssistantMessage("It stores and reads conversation messages.")
            ));

            List<Message> retained = memory.get(conversationId);
            for (Message message : retained) {
                System.out.printf("%s | %s%n",
                        message.getMessageType(), message.getText());
            }

            System.out.println("Message count = " + retained.size());
        };
    }
}
```

With a 10-message window, two simple user/assistant turns leave **4 messages**. The data is stored in the database and can be inspected with SQL. Since we supplied the message texts ourselves, this example verifies JDBC and memory policy without depending on LLM output quality.

After running, copy the **exact** printed UUID and execute a query in your demo database:

```sql
SELECT sequence_id, type, content, "timestamp"
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'UUID_PRINTED_IN_CONSOLE'
ORDER BY sequence_id;
```

Replace `UUID_PRINTED_IN_CONSOLE` with the valid UUID from the output. The expected rows represent the two turns in order **USER → ASSISTANT → USER → ASSISTANT**, with `sequence_id` values 0, 1, 2, 3.

Next, **restart the application without wiping the database**, and read back using the exact same previous UUID. Calling `ChatMemory.get(oldConversationId)` lets you verify whether the data survived. A new UUID points to a different conversation and will initially contain no messages.

## 8. Changing the Memory Window: How SQL Data Changes

Suppose you configure:

```java
MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(4)
        .build();
```

After adding three user/assistant pairs sequentially for the same `conversationId`:

| Point in time | Messages in memory and JDBC table | Notes |
| --- | --- | --- |
| After turn 1 | U1, A1 | 2 messages. |
| After turn 2 | U1, A1, U2, A2 | 4 messages. |
| After turn 3 | U2, A2, U3, A3 | U1/A1 evicted by the window. |

When the repository saves the new state, rows from the older turn are no longer guaranteed to exist in `SPRING_AI_CHAT_MEMORY`. Thus, `SELECT * FROM SPRING_AI_CHAT_MEMORY WHERE conversation_id=...` is **not** a query over every message that ever occurred in the application.

If a `SystemMessage` is present, the memory strategy can preserve it when trimming the window; when a new system message arrives, it replaces the previous one according to implementation rules. The JDBC table simply holds **the end result of the memory policy**, rather than enforcing the policy itself.

### 8.1. APIs with distinct responsibilities

```java
chatMemory.get(conversationId);      // Messages retained by memory.
chatMemory.clear(conversationId);    // Clear memory for the conversation.

repository.findByConversationId(conversationId); // State stored in the repository.
repository.deleteByConversationId(conversationId);
```

Here `repository` is the application's `ChatMemoryRepository` bean. Both read APIs generally reflect the same retained data, while windowing logic lives in memory. With JDBC, `clear` triggers the corresponding deletion in the repository; it does not automatically delete copies in a business history store, Vector Store, caches, or logs.

## 9. Schema Migration: From Spring AI 1.x to 2.0+

The most critical change in the JDBC schema is adding `sequence_id` and its matching index. **Tables created by 1.x may fail with newer repositories** if this column is missing. Merely restarting the app with `initialize-schema: always` **does not substitute for a migration**.

### 9.1. Safe migration workflow

Before altering the schema, follow these steps:

1. Identify your **current** and **target** Spring AI versions; compare the schema scripts bundled in the target release.
2. Back up the database/memory table and test restoring it in a staging environment.
3. Stop or block requests writing to the table during the upgrade to prevent interleaved writes.
4. Add the new column, backfill `sequence_id` in order per existing conversation, apply the `NOT NULL` constraint, and create the index.
5. Validate by reading several existing conversations, writing a new turn, and verifying `ORDER BY sequence_id`.
6. Deploy the application using the new repository once migration succeeds; monitor SQL errors and newly written rows.

### 9.2. PostgreSQL migration example

Below is a reference approach based on the Spring AI Upgrade Notes for a **1.x table missing `sequence_id`**. Test the SQL on a copy of your data and align it with your migration process before applying:

```sql
-- 1) Add a nullable temporary column.
ALTER TABLE SPRING_AI_CHAT_MEMORY
    ADD COLUMN sequence_id BIGINT;

-- 2) Number rows starting from 0 within each conversation.
WITH ordered AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY conversation_id
               ORDER BY "timestamp"
           ) - 1 AS seq
    FROM SPRING_AI_CHAT_MEMORY
)
UPDATE SPRING_AI_CHAT_MEMORY t
SET sequence_id = o.seq
FROM ordered o
WHERE t.ctid = o.ctid;

-- 3) Enforce constraints and index.
ALTER TABLE SPRING_AI_CHAT_MEMORY
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY(conversation_id, sequence_id);
```

`ctid` is a PostgreSQL-specific row identifier and is **not portable** to MySQL/SQL Server/Oracle. Column quoting, integer types, and row identification strategies must be adapted per DBMS. If the table already has `sequence_id` or an index with the same name, **do not re-run this migration as-is**.

**Historical limitation:** if multiple 1.x rows share the same timestamp and the legacy app stored no other ordering key, a migration **cannot reliably reconstruct** the exact original order from timestamp alone. You can add a deterministic tie-breaker if another suitable column exists, though that still cannot recover ordering that was never recorded. When memory only serves temporary context and policy allows, creating a fresh table from the 2.0 script and resetting memory is an alternative, with explicit sign-off on data loss.

### 9.3. Using Flyway or Liquibase

For production, create a clearly versioned migration (such as `V3__add_chat_memory_sequence_id.sql`) and configure:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

Deployments must execute migrations before application processes start reading/writing. Never let **Spring AI's schema initializer** and **Flyway/Liquibase** compete to modify the same table. In multi-instance deployments, run migrations once and ensure instances never run concurrently against incompatible schema versions.

## 10. Operational Concerns and Data Safety

### 10.1. A conversation key is not an access control

`SPRING_AI_CHAT_MEMORY` groups rows by `conversation_id`; it **does not store user/tenant identity by default**. If an application trusts an arbitrary ID sent from a client, users can read someone else's memory.

Application design should maintain a domain table/service mapping `conversationId → ownerUserId / tenantId` and authorize **before** passing the ID to `ChatMemory.get/add/clear` or an Advisor. Prefer server-generated UUIDs; avoid sharing a single `default` ID. Multi-tenant systems may use separate databases/schemas or additional authorization filters per security requirements.

### 10.2. Token cost does not drop just because storage uses JDBC

A JDBC repository makes memory persistent, but **it does not compress prompts**. Every time an Advisor injects 10 messages into a model call, token consumption depends on the total length of those messages, the system prompt, the current question, and any retrieved context. `maxMessages(10)` caps message count, **not 10 tokens or 10 turns**.

For long conversations, enforce token budgets and choose an appropriate window size. If you also retrieve content from a Vector Store, cap `topK`, retrieved snippet length, and source quality.

### 10.3. Consistency under concurrent requests

`saveAll` replaces the entire conversation state. If two parallel requests read the same stale state and then write back their own updated states, the outcome depends on write order and one turn can be overwritten. The `sequence_id` index **does not automatically solve** workflow-level lost updates.

For strict conversational integrity, consider serializing execution per conversation, application-level locking or optimistic versioning, scoped transactions, and concurrent load testing against a real database.

### 10.4. Data retention and deletion

A persistent JDBC table has no automatic TTL. Define retention durations, cleanup workflows for expired conversations, backup/restore permissions, and restrictions on logging sensitive contents. When a user requests deletion, `ChatMemory.clear(id)` only affects memory in the active repository; you must also handle data in domain history stores, Vector Stores, backups, and logs according to policy.

### 10.5. SQL logs and manual queries

`content` can contain private data. Never dump the entire table into logs, dashboards, or support tickets without authorization. During debugging, prefer checking `conversation_id`, row counts, `sequence_id`, and roles; when inspecting `content` is strictly necessary, do so in an authorized environment and minimize exposed identifiers.

## 11. Troubleshooting Schema and Dialect Errors

| Symptom | Common cause | Where to check |
| --- | --- | --- |
| `relation SPRING_AI_CHAT_MEMORY does not exist` | Schema not initialized, different schema namespace, wrong datasource. | Check JDBC URL, `initialize-schema`, startup logs, and DB `search_path`/schema. |
| `column sequence_id does not exist` | Legacy 1.x table has not been migrated. | Inspect DB columns and apply the Spring AI 2.0+ migration. |
| SQL error involving `timestamp` or table creation syntax | Script does not match the database engine. | Compare `platform`, schema path, runtime dialect, and actual DB engine. |
| `value too long for type character varying(36)` | `conversationId` exceeds default column width. | Use 36-character UUIDs or design a controlled migration; do not alter columns ad-hoc. |
| Data stays empty across restarts | Still using RAM repository, connected to another DB, or generating a new ID. | Check actual repository bean, datasource, table rows, and reuse of `conversationId`. |
| Messages out of order after upgrade | Missing/incorrect `sequence_id`, faulty backfill. | Query `ORDER BY sequence_id` for a conversation and compare with raw logs. |
| Tool calls missing from the table | Limitation of the JDBC chat memory repository. | Evaluate Session Memory or a dedicated tool-event audit store. |
| Older messages vanish even though JDBC works | Memory window trimmed older turns and `saveAll` wrote the new state. | Check `maxMessages`; build a separate history store if full history is required. |
| Startup error on a new database | Unsupported driver/dialect or failure reading JDBC metadata. | Verify driver, product name, supported dialects, and DB permissions. |

When diagnosing issues, confirm **Spring AI version**, **database**, **actual schema**, **runtime dialect**, **schema initialization mode**, and **conversation ID** before modifying SQL. Avoid guessing from a single error message.

## 12. Comparing Session Memory JDBC (Spring AI 2.1+)

Spring AI 2.1.0 introduced **Session Memory** to replace the legacy Chat Memory APIs. JDBC Session Memory provides the `spring-ai-starter-model-session-jdbc` starter and uses **different tables**:

| Session Memory component | Function |
| --- | --- |
| `AI_SESSION` | Session information and metadata. |
| `AI_SESSION_INDEX` | Index over searchable metadata attributes. |
| `AI_SESSION_EVENT` | Event log ordered by a database-assigned sequence. |

These tables **are not `SPRING_AI_CHAT_MEMORY`**. Switching from `JdbcChatMemoryRepository` to `JdbcSessionRepository` and `SessionService` **does not automatically migrate legacy data**.

Key schema difference: **ChatMemory + MessageWindowChatMemory** can delete older messages when updating the window. **Session Memory** centers on an *event log* and constructs an *active view* for the prompt; compaction reshapes the view without deleting recorded events by default. Even so, full history retention, policy-driven deletion, and event management must still align with product requirements.

Session JDBC has its own dialects and scripts, such as `org/springframework/ai/session/jdbc/schema-postgresql.sql`, and separate initialization properties:

```properties
spring.ai.session.repository.jdbc.initialize-schema=embedded
spring.ai.session.repository.jdbc.schema=classpath:org/springframework/ai/session/jdbc/schema-@@platform@@.sql
```

Do not use `spring.ai.chat.memory.repository.jdbc.platform` to configure Session JDBC, and do not use `AI_SESSION_*` scripts to create `SPRING_AI_CHAT_MEMORY`. When upgrading, plan data migration, authorization, TTL, and end-to-end behavior testing.

## 13. Reinforcement Exercises

### Exercise 1 — Reading the schema

Initialize the PostgreSQL schema in a learning database. List all columns and indexes of `SPRING_AI_CHAT_MEMORY`. Explain why there is no `UNIQUE(conversation_id)` constraint and why `sequence_id` must be paired with the conversation ID in queries.

**Passing criteria:** clearly explains that each row is one message, each conversation has multiple messages, and `ORDER BY sequence_id` is required.

### Exercise 2 — Comparing two schema initialization choices

In a freshly created development database, test `initialize-schema: always`. Then switch to `never` while keeping the created table. Distinguish **table creation mode** from **message read/write capability** once the table already exists.

**Passing criteria:** understands that `never` does not disable the JDBC repository; it only stops automatic schema initialization.

### Exercise 3 — Message ordering

Run `JdbcMemoryRoundTripDemo`, query with `ORDER BY sequence_id`, and compare the roles/messages across the four rows. If database timestamps collide, explain why `ORDER BY timestamp` alone cannot guarantee the right order.

**Passing criteria:** distinguishes logical sequence from message creation timestamp.

### Exercise 4 — 1.x schema migration

On a test database copy containing a simulated 1.x table (without `sequence_id`), run the PostgreSQL migration shown earlier. Verify row counts before and after, the `NOT NULL` constraint, the new index, and reads through the newer repository version.

**Passing criteria:** no rows lost during migration and understands ordering reconstruction limits when timestamps collide.

### Exercise 5 — Choosing dialect per database

Create a checklist of settings that must change when moving the demo from PostgreSQL to MySQL: driver, `spring.datasource.url`, schema SQL/script, table creation permissions, and runtime dialect. Explain why setting `platform: mysql` while still connecting to PostgreSQL is misconfigured.

**Passing criteria:** distinguishes runtime SQL dialect from initialization script platform.

### Exercise 6 — Memory vs. full history

Set `maxMessages(4)` and save three turns. Use SQL to verify the first turn is trimmed. Propose an independent business schema to satisfy an "Export all conversations" requirement with user/tenant ownership, timestamps, and stable ordering.

**Passing criteria:** does not treat `SPRING_AI_CHAT_MEMORY` as proof that history is never deleted.

## 14. Key Points to Remember

- `JdbcChatMemoryRepository` stores **the messages still managed by memory** in `SPRING_AI_CHAT_MEMORY`. It does not automatically guarantee full history retention.
- `conversation_id` groups messages; `type` and `content` describe the message; `timestamp` records creation time; since Spring AI 2.0, `sequence_id` preserves consistent ordering.
- **SQL dialect** governs the repository's read/write syntax; **platform** determines the schema script used during initialization. Configure both consistently with the connected database.
- `initialize-schema=embedded` is the default suited for embedded DBs; `always` is for deliberate dev/demo use; `never` pairs with Flyway/Liquibase in production.
- Migrating from 1.x tables requires adding and backfilling `sequence_id`. Review the SQL and test on a database copy before deploying.
- Data persistence, memory window limits, conversation authorization, token cost, concurrency handling, and data deletion are **separate responsibilities** that each require control.
- For Spring AI 2.1+, **Session Memory JDBC** is the replacement API direction and uses a different set of tables.

### Official References

- [Spring AI Reference — Chat Memory Repositories (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): JDBC repository, supported databases, schema initializer, and dialects.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): roles of `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and version changes.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): `sequence_id`, timestamp metadata, JDBC migration from 1.x to 2.0+, and deprecation in 2.1.0.
- [Spring AI Reference — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` schemas and new dialects.
- [Spring AI Reference — Migrating to Session Memory (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): direction replacing Chat Memory, APIs, and migration requirements.
