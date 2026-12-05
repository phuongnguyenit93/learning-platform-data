# Wrong Message Ordering or JDBC Schema and Dialect Errors

An application using `MessageChatMemoryAdvisor` can run into two bugs easily mistaken for model issues: **the assistant appears to read the conversation out of order**, or **every call starts failing after changing databases or upgrading Spring AI**. Users see nonsensical answers; engineers see log messages such as *column sequence_id does not exist*, *table not found*, *bad SQL grammar*, or *unsupported database*. The right response is not immediately rewriting the prompt, raising `maxMessages`, or wiping the table.

In the **SPRING_AI_MEMORY_ADVISORS** module, we learn how to retain context with `ChatMemory`, `ChatMemoryRepository`, `ChatClient`-attached Advisors, message windows, semantic memory via `VectorStore`, and how to control privacy, cost, and consistency. This lesson belongs to the **Troubleshooting** chapter and focuses on **wrong message ordering or JDBC schema and dialect errors**: how to isolate root causes, gather evidence from the repository and database, verify `sequence_id` migrations, align driver/dialect/schema, recover safely, and prevent regressions with Testcontainers.

**After this lesson**, you will know how to:

- Distinguish wrong ordering **stored in the DB**, wrong ordering **returned by the repository**, differences caused by **window/Advisor**, and the **model misinterpreting history**.
- Diagnose the shift from `timestamp` to `sequence_id` in JDBC Chat Memory starting in Spring AI 2.0.
- Accurately inspect `DataSource`, schema, dialect, `schema-@@platform@@.sql` scripts, database permissions, and migration versions.
- Use **read-only** SQL queries to inspect data before modifying or deleting anything.
- Handle common errors on PostgreSQL, MySQL/MariaDB, SQL Server, and support differences in Session Memory 2.1.
- Design reproducible tests for ordering, schema migration, application restarts, and concurrency.
- Separate technical bugs from miswritten data, avoiding user history leaks or loss.

> **Version scope:** This lesson references Spring AI **2.1.0** and the [official Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html). Starting in 2.1.0, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` are **deprecated** and scheduled for removal in 3.0.0; the new direction is **Session Memory** with `JdbcSessionRepository`. `VectorStoreChatMemoryAdvisor` is not deprecated. This lesson still covers JDBC Chat Memory because that is where `sequence_id` column errors commonly surface during upgrades. **Never run schema-altering SQL in production based solely on sample snippets**: back up, check schema versions, review migrations, and test on staging first.

## 1. Cause Map: Out-of-Order Messages Are Not Necessarily SQL

A conversation passes through several layers:

```mermaid
flowchart TD
    U["HTTP / UI with conversationId"] --> C["ChatClient + MessageChatMemoryAdvisor"]
    C --> W["MessageWindowChatMemory"]
    W --> R["JdbcChatMemoryRepository"]
    R --> D[("SPRING_AI_CHAT_MEMORY\nDataSource + SQL dialect")]
    C --> P["Prompt sent to ChatModel"]
    P --> L["LLM"]
    L --> O["Output / streaming UI"]
    X["Tool loop / retry / concurrent requests"] -.-> C
    X -.-> R
    T["schema migration / driver / permissions"] -.-> D
```

If message “B” appears before “A” in the UI, there are at least five possibilities:

1. **Mixed UI streams:** two requests emit chunks into the same message bubble or the renderer sorts wrongly.
2. **Wrong `conversationId`:** the request reads a different conversation; an ID is not proof of ownership.
3. **Window/Advisor reshaped context:** `MessageWindowChatMemory` evicted older turns or `MessageChatMemoryAdvisor` assembled system/current user differently from expectations.
4. **Repository/DB returned wrong order:** `sequence_id` column, `ORDER BY` query, migration, or overwritten writes are broken.
5. **LLM misread:** prompt ordering is right yet the model misinterprets conversation logic.

**Diagnostic rule:** locate the **first layer** where order breaks. Never swap models, edit data, and widen the window simultaneously; otherwise you will not know which change fixed it.

### Bottom-Up Verification Ladder

| Evidence | How to check | What you can conclude |
| --- | --- | --- |
| SQL in DB | Query by `conversation_id`, `ORDER BY sequence_id` | The row order actually held by the database |
| Repository | `findByConversationId(id)` | Order and content after adapter deserialization |
| ChatMemory | `chatMemory.get(id)` | The active message window provided by memory |
| Prompt | Spy/fake `ChatModel` recording `Message`s sent to the model | How the Advisor assembled history and current request |
| Output | `ChatResponse`, HTTP stream, frontend | What model/UI displayed—**does not** prove DB order |

If the DB is right while `chatMemory.get` lacks the first turn, it may be **valid window eviction**, not SQL. If the prompt is right while the model answers wrongly, evaluate model and prompt design separately.

## 2. Foundational Change: sequence_id Replaces timestamp

**JDBC Chat Memory since Spring AI 2.0** uses a `sequence_id` column to determine **message position within a conversation**. Previously, sorting often relied on `timestamp`. However, timestamp precision varies across databases—on MySQL/MariaDB, default `TIMESTAMP` precision can be only **one second**. Two messages written within the same second share identical timestamps, so `ORDER BY timestamp` alone **cannot guarantee ordering**.

Example:

```text
conversation_id = C1

Message | timestamp              | sequence_id
--------+------------------------+------------
U1      | 2026-11-28 08:00:01    | 0
A1      | 2026-11-28 08:00:01    | 1
U2      | 2026-11-28 08:00:01    | 2
A2      | 2026-11-28 08:00:02    | 3
```

`timestamp` is suitable for **displaying when a message was created**; `sequence_id` is suitable for **feeding messages to the LLM in order**. A wall-clock timestamp is not automatically a total order.

Per Spring AI docs, `JdbcChatMemoryRepository` reads **oldest → newest** using `sequence_id`. The `timestamp` column still exists and is populated into message metadata under key `JdbcChatMemoryRepository.CONVERSATION_TS` of type `Instant`.

### Key Impacts When Upgrading From Spring AI 1.x

- Old `SPRING_AI_CHAT_MEMORY` table **lacks `sequence_id`**: new SQL fails with *column not found* or *invalid column name*.
- Column exists without **backfill**: legacy rows have `NULL` in `sequence_id` or sort improperly.
- Backfilling by timestamp with ties: **original order cannot be reliably recovered** solely from identical timestamps; use another authoritative ordering source if available.
- Missing index `SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX`: queries may remain correct yet slow, depending on SQL and table size.
- After readback, messages carry extra `CONVERSATION_TS` metadata: tests using `Message.equals` against freshly constructed objects may fail even though text and role match.

Never fix ordering by “sorting all messages by timestamp in Java”. That can **break** `sequence_id` ordering that was already right.

## 3. 60-Second Checklist Before Touching the Database

When hitting a runtime error, record **minimal technical metadata**:

1. **Spring AI BOM/version**: 1.x, 2.0.x, or 2.1.x? Are old repository modules still on the classpath?
2. **Backend and JDBC URL** (redacting passwords/sensitive hosts): PostgreSQL, MySQL/MariaDB, SQL Server, HSQLDB, Oracle, or other?
3. **Actual repository bean**: `JdbcChatMemoryRepository` or `InMemoryChatMemoryRepository`? Multiple `DataSource`s or bean overrides?
4. **Conversation scope**: which ID had **server-verified ownership**; are two requests sharing one ID?
5. **Failure category**: startup schema, read SQL, write SQL, or just the model replying “I don't remember”?
6. **Environment difference**: passes on local H2 yet fails on production PostgreSQL/MySQL? Did Flyway/Liquibase run against this DB?
7. **Message counts and order across three layers**: DB → `ChatMemoryRepository` → `ChatMemory`.
8. **Exception cause chain**: root `SQLException`, SQLState/vendor error code, not just the outer `BadSqlGrammarException`.
9. **Schema version**: are `sequence_id`, index, and columns from your Spring AI version present?
10. **Safety state**: do you have a backup/snapshot before considering a backfill or migration change?

Store the above as **sanitized incident metadata**; never dump full prompts, user histories, JDBC passwords, or RAG documents into logs.

## 4. Symptom → Cause → First Verification Matrix

| Symptom | Likely cause | First verification step |
| --- | --- | --- |
| `column "sequence_id" does not exist` | New app reading 1.x schema | `information_schema.columns`; migration history |
| `relation "spring_ai_chat_memory" does not exist` | Table uninitialized, wrong DB/schema, or wrong `search_path` | `current_database/current_schema`, tables, and migrations |
| `Table '...SPRING_AI_CHAT_MEMORY' doesn't exist` (MySQL) | Wrong database, permissions, default `embedded` init | `SELECT DATABASE()`, `information_schema.tables` |
| `invalid object name` (SQL Server) | Wrong default schema/database or missing table | `DB_NAME()`, `SCHEMA_NAME()`, permissions, and table name |
| `BadSqlGrammarException` | Dialect/DB mismatch, missing column, bad reserved-word/quoting | Root SQLException + redacted actual SQL |
| `Cannot determine dialect` / `IllegalStateException` | Unrecognized JDBC URL/metadata; unsupported DB | `DatabaseMetaData`, driver, builder dialect |
| `permission denied` | DB user lacks `SELECT/INSERT/UPDATE/DELETE` or schema rights | User, grants, role, and schema; never use superuser to mask errors |
| `DuplicateKeyException` / conflict | Duplicate sequence, concurrent write race, or bad migration | Query duplicates on `conversation_id, sequence_id`; thread/attempt IDs |
| Later message appears before earlier one | Sorted by timestamp/Java or corrupt sequence data | SQL `ORDER BY sequence_id` and repository readback |
| History suddenly drops older turns | `MessageWindowChatMemory` whole-turn eviction, TTL/clear, wrong ID | Compare repository directly against `memory.get` |
| Tool response vanished | Legacy JDBC ChatMemory omits tool calls/results | Check message type and API version; consider Session Memory |
| App restart loses memory | In-memory bean, different DB connection, or schema reset | Bean class, JDBC URL, container/schema lifecycle |
| Two concurrent turns overwrite | Read–modify–write contention on one conversation | Logs by `requestId` and barrier-based race test |
| `Message.equals` fails after round-trip | Added `CONVERSATION_TS` metadata | Compare `type/text` and required metadata explicitly |

**Never jump to conclusions from the outer exception class alone.** `BadSqlGrammarException` can wrap “missing column”, “wrong table”, or SQL written for another database engine. Root cause and DB metadata guide the fix.

## 5. Checking Which Repository Is Actually Active

If the app boots yet “forgets” everything on restart, Spring AI may be using `InMemoryChatMemoryRepository`. Per docs, Spring AI **auto-configures in-memory** when no other persistent repository exists.

### Java: Checking Bean Types in a Test Environment

```java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.context.ApplicationContext;

public final class MemoryWiringProbe {

    public static void inspect(ApplicationContext context) {
        ChatMemoryRepository repository =
                context.getBean(ChatMemoryRepository.class);
        ChatMemory memory = context.getBean(ChatMemory.class);

        System.out.println("repositoryClass=" +
                repository.getClass().getName());
        System.out.println("memoryClass=" +
                memory.getClass().getName());
    }
}
```

Run this probe only in controlled lab/debug sessions. If multiple beans implement the same interface, `getBean(...)` can throw `NoUniqueBeanDefinitionException`; check **bean names and qualifiers** in app config. Class name alone does not prove it connects to the right DB.

### Required Dependencies for Legacy JDBC Chat Memory

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql' // If DB is PostgreSQL
}
```

If you only have `spring-boot-starter-jdbc` without the JDBC Chat Memory starter or a repository bean, never assume `ChatMemory` writes to SQL. If both the JDBC starter and a custom in-memory bean exist, check auto-configuration backoff and actual bean selection.

Another note: legacy `ChatMemory` and new `SessionService` use **different tables**. Adding `spring-ai-starter-model-session-jdbc` does not automatically migrate legacy rows.

## 6. Configuring Three Key JDBC Schema Properties

Spring AI JDBC Chat Memory provides:

| Property | Role | Default per 2.1 docs |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | When to run the init script | `embedded` |
| `spring.ai.chat.memory.repository.jdbc.schema` | Path to schema script | `classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql` |
| `spring.ai.chat.memory.repository.jdbc.platform` | Platform name substituting `@@platform@@` | Auto-detected |

`initialize-schema` accepts:

- `embedded`: initializes when Spring detects an **embedded** database; **does not** create tables for production PostgreSQL.
- `always`: runs the init script on startup—useful for **empty Testcontainers DBs** or controlled development; **never** use as a substitute for production migrations.
- `never`: skips Spring AI's initializer; use when **Flyway/Liquibase/custom migrations** manage the schema.

Example test profile for a fresh PostgreSQL Testcontainer:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/memory_lab
    username: memory_test
    password: ${MEMORY_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
```

**Note:** URL/password are **lab config examples**, not live Testcontainers values; with Testcontainers, bind `postgres.getJdbcUrl()` because host ports vary per run. In source code, supply passwords via a secret manager or environment variables—never commit credentials. In this Markdown file, `${MEMORY_DB_PASSWORD}` represents a Spring Boot placeholder.

For production with Flyway:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
  flyway:
    enabled: true
```

This **does not** create migrations automatically. Ensure Flyway targets the right schema and reviewed SQL scripts apply before the repository executes queries.

### Two Initializers Are Not the Same Thing

- `spring.ai.chat.memory.repository.jdbc.initialize-schema` controls the **Spring AI JDBC Chat Memory schema**.
- `spring.sql.init.mode` controls **Spring Boot SQL initialization**, typically `schema.sql`/`data.sql`.
- `spring.flyway.*` / `spring.liquibase.*` are separate migration engines.

Enabling multiple initializers against the same table can trigger “relation already exists”, out-of-order init, or inconsistent schemas. Pick **one schema owner** for production.

## 7. Checking Database, Schema, and search_path Before Blaming Dialect

A JDBC URL can reach the right host yet land on the **wrong database/schema**. PostgreSQL uses `search_path`; SQL Server uses a default schema; MySQL/MariaDB selects the database name in the URL.

### PostgreSQL: Read-Only Inspection Queries

Run as the **exact DB user** and against the **exact database URL** used by the app; in production, enforce read-only privileges:

```sql
-- 1) Where are we connected?
SELECT current_database() AS db_name,
       current_schema() AS current_schema,
       current_user AS db_user,
       current_setting('search_path') AS search_path;

-- 2) Actual table resolved in the current search path?
SELECT to_regclass('spring_ai_chat_memory') AS memory_table;

-- 3) Which schema holds this table?
SELECT table_schema, table_name
FROM information_schema.tables
WHERE lower(table_name) = 'spring_ai_chat_memory'
ORDER BY table_schema;

-- 4) Data types and nullable columns in the table:
SELECT table_schema, table_name, column_name, data_type,
       is_nullable, ordinal_position
FROM information_schema.columns
WHERE lower(table_name) = 'spring_ai_chat_memory'
ORDER BY table_schema, ordinal_position;

-- 5) Does the index actually exist in the active schema?
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE lower(tablename) = 'spring_ai_chat_memory'
ORDER BY schemaname, indexname;
```

These queries **do not modify data**, making them safe for inspection. If the table lives in `app_memory` while `search_path` contains only `public`, `SELECT ... FROM SPRING_AI_CHAT_MEMORY` fails even though the table exists.

### MySQL/MariaDB: Equivalent Queries

```sql
SELECT DATABASE() AS selected_database, CURRENT_USER() AS db_user;

SELECT TABLE_SCHEMA, TABLE_NAME
FROM information_schema.tables
WHERE lower(TABLE_NAME) = 'spring_ai_chat_memory';

SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME,
       DATA_TYPE, IS_NULLABLE, ORDINAL_POSITION
FROM information_schema.columns
WHERE lower(TABLE_NAME) = 'spring_ai_chat_memory'
ORDER BY TABLE_SCHEMA, ORDINAL_POSITION;

SELECT TABLE_SCHEMA, TABLE_NAME, INDEX_NAME,
       COLUMN_NAME, SEQ_IN_INDEX, NON_UNIQUE
FROM information_schema.statistics
WHERE lower(TABLE_NAME) = 'spring_ai_chat_memory'
ORDER BY TABLE_SCHEMA, INDEX_NAME, SEQ_IN_INDEX;
```

MySQL/MariaDB table-name case sensitivity depends on OS and `lower_case_table_names`. Never copy PostgreSQL identifier quoting blindly to MySQL; rely on actual metadata and vendor-specific scripts.

### SQL Server and Oracle

- SQL Server: check `DB_NAME()`, `SCHEMA_NAME()`, `INFORMATION_SCHEMA.COLUMNS`, or `sys.tables/sys.schemas`; never assume every user's default schema is `dbo`.
- Oracle: unquoted identifiers normalize to uppercase; check `USER_TABLES`/`ALL_TAB_COLUMNS` and grants; `NUMBER(19)` for sequences must match the dialect script.
- HSQLDB/H2: local tests may boot cleanly, yet never use H2 results to assume syntax, locking, or sequence behavior matches PostgreSQL, MySQL, or Oracle.

**Never use superuser credentials to “fix” an undiagnosed schema error.** Identify the right schema and grant least-privilege access.

## 8. Checking Data and Ordering With Read-Only Queries

Once `sequence_id` is confirmed present, inspect **one authorized test conversation**.

### PostgreSQL

```sql
-- Replace ID with a synthetic/authorized ID; use bind parameters in Java code.
SELECT conversation_id, sequence_id, "timestamp", type,
       LEFT(content, 80) AS content_preview
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'lab-conversation-001'
ORDER BY sequence_id ASC;
```

**Schema/column note:** verify exact column names for message type and content (`type`, `content`) against your application's **actual schema script/version** before running the query. If your schema names them differently, check `information_schema.columns` first instead of inventing columns or blaming the repository.

To minimize risk on real data, **never SELECT plaintext content**. Inspect only role/sequence/timestamp/counts or use isolated lab data. Safer example:

```sql
SELECT conversation_id, sequence_id, "timestamp"
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'lab-conversation-001'
ORDER BY sequence_id ASC;
```

### Detecting Duplicate, Missing, or Gapped Sequences

```sql
-- Duplicate sequence_id within the same conversation.
SELECT conversation_id, sequence_id, COUNT(*) AS duplicates
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id, sequence_id
HAVING COUNT(*) > 1;

-- Any un-backfilled rows?
SELECT COUNT(*) AS missing_sequence
FROM SPRING_AI_CHAT_MEMORY
WHERE sequence_id IS NULL;

-- Check MIN/MAX + row count for gaps (read-only, do not alter).
SELECT conversation_id,
       COUNT(*) AS rows_count,
       MIN(sequence_id) AS min_seq,
       MAX(sequence_id) AS max_seq
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id
ORDER BY rows_count DESC;
```

**Caution:** a gap in `sequence_id` **does not by itself prove data loss**, because repository logic may rebuild sequences during `saveAll`, window eviction, or version changes. Check your active implementation's contract and business history before inferring data loss.

### Detecting Timestamp Ties From Legacy Schemas

```sql
SELECT conversation_id, "timestamp",
       COUNT(*) AS messages_at_same_time
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id, "timestamp"
HAVING COUNT(*) > 1
ORDER BY messages_at_same_time DESC;
```

Two rows sharing a timestamp **are not a bug if `sequence_id` establishes the right order**. They matter only when a migration/backfill lacks a reliable ordering source.

## 9. Comparing SQL vs. ChatMemoryRepository vs. ChatMemory

If SQL is ordered properly yet returned history looks wrong, isolate the adapter and memory policy.

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class MemoryOrderProbe {

    private final ChatMemoryRepository repository;
    private final ChatMemory memory;

    public MemoryOrderProbe(ChatMemoryRepository repository, ChatMemory memory) {
        this.repository = repository;
        this.memory = memory;
    }

    public void inspectAuthorizedConversation(String authorizedId) {
        // Use only a test conversation ID or an ownership-verified ID.
        List<Message> fromRepository =
                repository.findByConversationId(authorizedId);
        List<Message> fromMemory = memory.get(authorizedId);

        System.out.println("repository.count=" + fromRepository.size());
        System.out.println("memory.count=" + fromMemory.size());

        for (int i = 0; i < fromMemory.size(); i++) {
            Message m = fromMemory.get(i);
            // Never print raw m.getText() or m.getMetadata() in production.
            System.out.println("memory[" + i + "].type=" +
                    m.getMessageType());
        }
    }
}
```

This class **does not verify ID ownership itself**. Enforce authorization in the service beforehand. Run it with synthetic/approved data and log only roles and counts.

If `repository.findByConversationId` returns 12 messages while `memory.get` returns 6, check whether `MessageWindowChatMemory` performed eviction or the repository was queried under a different context. If SQL is unsorted yet the repository sorts in memory, verify contract compliance rather than trusting the UI.

### Tests Must Assert Order, Not Just Size

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.*;

String id = java.util.UUID.randomUUID().toString();

chatMemory.add(id, List.of(
        new UserMessage("U1: choose PostgreSQL"),
        new AssistantMessage("A1: noted"),
        new UserMessage("U2: follow-up"),
        new AssistantMessage("A2: use JDBC")));

List<Message> stored = chatMemory.get(id);

assertEquals(4, stored.size());
assertEquals(List.of(
        MessageType.USER,
        MessageType.ASSISTANT,
        MessageType.USER,
        MessageType.ASSISTANT),
        stored.stream().map(Message::getMessageType).toList());

assertEquals("U1: choose PostgreSQL", stored.get(0).getText());
assertEquals("A1: noted", stored.get(1).getText());
assertEquals("U2: follow-up", stored.get(2).getText());
assertEquals("A2: use JDBC", stored.get(3).getText());
```

`chatMemory` is a fixture wired with a real JDBC repository (not in-memory), `maxMessages >= 4`, and its own conversation ID. To prove persistence, close the context/repository and read back through a **new instance**.

## 10. When sequence_id Is Missing: Migrating Properly

This is common when upgrading Spring AI **1.x → 2.0/2.1**. Upgrade Notes provide a **PostgreSQL** migration example:

```sql
-- For migration review/testing after backup;
-- DO NOT run directly in production without inspecting schema.
ALTER TABLE SPRING_AI_CHAT_MEMORY
    ADD COLUMN sequence_id BIGINT;

WITH ordered AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY conversation_id
               ORDER BY "timestamp"
           ) - 1 AS seq
    FROM SPRING_AI_CHAT_MEMORY
)
UPDATE SPRING_AI_CHAT_MEMORY AS t
SET sequence_id = o.seq
FROM ordered AS o
WHERE t.ctid = o.ctid;

ALTER TABLE SPRING_AI_CHAT_MEMORY
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY (conversation_id, sequence_id);
```

This is a **migration template from Spring AI docs**, intended for PostgreSQL on a compatible legacy schema. It is not universal SQL for MySQL/MariaDB/SQL Server/Oracle. In real migrations, **execute exactly once** via versioned Flyway/Liquibase and verify each step afterward.

### Why Consider Timestamp Ties Before Backfilling?

`ROW_NUMBER() OVER (PARTITION BY conversation_id ORDER BY "timestamp")` assigns distinct numbers, yet when two rows share a timestamp, **relative order between them is undefined** by that expression. PostgreSQL picks an execution order and assigns sequences accordingly—**with no guarantee** it matches original submission order.

When preserving critical conversation data:

1. Pause writers / schedule a maintenance window or use a controlled zero-downtime strategy.
2. Back up and verify backup restoration.
3. Use read-only SQL from section 8 to count timestamp ties per conversation.
4. If reliable **message IDs, transaction logs, audit events, or business sequence numbers** exist, use them as tie-breakers.
5. If none exist, acknowledge pure timestamp sorting cannot guarantee recovering original order; align on data policy with system owners.
6. Run the migration on a staging clone, check role pairs/turn boundaries, and read back with the new repository.
7. Review index, cardinality, and locks/downtime before releasing to production.

`ctid` in the script is **PostgreSQL's physical row identifier at execution time**, used to join backfill results; it is **not a durable business primary key** and must never become an application message identifier. Never use `ctid` syntax on other databases.

### Which Constraints Should Be Added?

Docs specify the `sequence_id` column and index on `(conversation_id, sequence_id)`, which does not mean every version enforces a **UNIQUE constraint** on that pair. Before adding a unique index:

- Check the official schema script for your exact version.
- Check whether the repository ever reuses sequences after window eviction.
- Audit existing rows and concurrency races.
- Test with `saveAll`, `clear`, retries, and concurrent writes on Testcontainers.

**Never add a unique constraint just to “fix ordering” without verifying the contract**; an incompatible constraint can break all new writes.

## 11. Safe Production Migration Strategy

```mermaid
flowchart TD
    I["Detect legacy schema version"] --> B["Backup + verified restore"]
    B --> R["Read-only audit: columns/indexes/timestamp ties"]
    R --> M{"Reliable ordering source exists?"}
    M -- "Yes" --> O["Backfill using business order"]
    M -- "No" --> C["Assess risk & tie-break policy"]
    O --> S["Apply migration on staging clone"]
    C --> S
    S --> T["Test JDBC repository + Advisor + restart"]
    T --> Q{"Passes contract?"}
    Q -- "No" --> F["Fix migration/tests; do not release"]
    Q -- "Yes" --> P["Deploy per plan + measure/monitor"]
```

**Checklist per version upgrade:**

- Lock compatible versions of Spring AI / Boot / JDBC driver / database.
- Verify schema/table/column names and custom schema scripts (if any).
- Record migrations in Flyway/Liquibase history; **never run ad-hoc SQL outside version control**.
- Do not mix two incompatible app versions against one schema without a rollout/rollback plan.
- Never drop `SPRING_AI_CHAT_MEMORY` in production “to let the app recreate it”.
- On app rollback, remember the upgraded schema may break older drivers/repositories; plan realistic rollback steps.
- Run Testcontainers against a **populated legacy schema**, not only an empty DB.
- Monitor SQL errors, pool exhaustion, and memory readback after deployment.

In dev environments with disposable data, you can drop and recreate tables from the new script for quick iteration, **knowing that is a data reset**, not a conversation-preserving migration.

## 12. What Is a Dialect and Why Does a Wrong Dialect Cause Cryptic Errors?

`JdbcChatMemoryRepositoryDialect` defines the SQL used by the repository to **select/insert/delete messages**. Databases differ in:

- Pagination syntax, identifier quoting, and timestamp/JSON/text types.
- Handling keyword-like column names (such as `timestamp`).
- Bind parameter syntax, batch writes, and identity/sequences.
- Case sensitivity of table/schema names.
- Transactional DDL and locking support.
- SQLState and vendor error codes.

Per Chat Memory 2.1 docs, JDBC ChatMemory includes built-in dialects for **PostgreSQL, MySQL/MariaDB, SQL Server, HSQLDB, and Oracle**. Distinguish this from **JDBC Session Memory 2.1**: dialects are listed separately and currently support **PostgreSQL, MySQL/MariaDB, SQL Server, and H2**. Having a ChatMemory dialect for a database does not guarantee a Session JDBC dialect exists in the same version.

### Selecting a Dialect From DataSource

```java
import javax.sql.DataSource;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepositoryDialect;
import org.springframework.jdbc.core.JdbcTemplate;

// jdbcTemplate is bound to the RIGHT DataSource.
DataSource dataSource = jdbcTemplate.getDataSource();

JdbcChatMemoryRepositoryDialect dialect =
        JdbcChatMemoryRepositoryDialect.from(dataSource);

ChatMemoryRepository repository =
        JdbcChatMemoryRepository.builder()
                .jdbcTemplate(jdbcTemplate)
                .dialect(dialect)
                .build();
```

This demonstrates `JdbcChatMemoryRepositoryDialect.from(DataSource)`, **not a substitute** for verifying the DB user/schema. If `getDataSource()` returns `null` in a custom setup, retrieve the injected `DataSource` directly; never craft synthetic JDBC strings to guess a dialect.

If an explicit PostgreSQL override is required:

```java
import org.springframework.ai.chat.memory.repository.jdbc.PostgresChatMemoryRepositoryDialect;

ChatMemoryRepository repo =
        JdbcChatMemoryRepository.builder()
                .jdbcTemplate(jdbcTemplate)
                .dialect(new PostgresChatMemoryRepositoryDialect())
                .build();
```

**Override only when the database is genuinely PostgreSQL** and you know why auto-detection failed. Never pick the Postgres dialect for MySQL just because Postgres queries “look shorter”.

### Custom Databases

If a database engine is unsupported, implement `JdbcChatMemoryRepositoryDialect` **and** matching schema/migrations, then run contract tests covering:

- USER/ASSISTANT round-trips, message ordering, Unicode/metadata.
- `saveAll` semantics, `findByConversationId`, delete/clear.
- Rollback on write failure and transaction consistency.
- Quoting, schema qualification, concurrency, and indexing.
- Re-running against Testcontainers or the real vendor database.

Never assume changing `spring.ai.chat.memory.repository.jdbc.platform` to a custom name generates a new **dialect implementation**. The `platform` property selects the **schema script**; the **runtime SQL dialect** is a separate concern.

## 13. Reading Root SQLExceptions and Driver Metadata Accurately

When SQL fails, responders need the **real database**, **real JDBC driver**, and **SQLState**.

Java helper for lab/diagnostics only:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public final class JdbcEnvironmentProbe {

    public static void printNonSecretFacts(DataSource dataSource)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.println("DB product: " +
                    meta.getDatabaseProductName());
            System.out.println("DB version: " +
                    meta.getDatabaseProductVersion());
            System.out.println("Driver: " +
                    meta.getDriverName());
            System.out.println("Driver version: " +
                    meta.getDriverVersion());
        }
    }
}
```

Never print `connection.getMetaData().getURL()` verbatim when the JDBC URL contains usernames, passwords, or sensitive hosts. Use the metadata above to verify dialect mapping and driver version.

### Reading SQLState by Class

| Common SQLState class | General meaning | Investigation direction |
| --- | --- | --- |
| `08` | Connection exception | Network, auth, pool, TLS, DB availability |
| `22` | Data exception | Oversized value, type/encoding, serialized data |
| `23` | Integrity constraint violation | Unique/FK/NOT NULL, duplicate writes, migration |
| `40` | Transaction rollback/serialization | Deadlock, concurrent transactions, controlled retry |
| `42` | Syntax/access rule violation | Missing table/column, quoting, permissions, wrong SQL dialect |

These are **standard SQLState classes**, though drivers/vendors add specific codes and Spring `DataAccessException` often translates them. Unwrap `getCause()` down to `SQLException` without logging bind parameters or chat text. Class `42` can indicate access permissions, not solely syntax.

### Do Not Overuse SQL Logging

Logging every SQL statement and bind parameter can expose `conversation_id` and **chat content**. In production debugging, prefer:

- Operation name, vendor error code, migration status.
- SQL stripped of literals/parameters.
- Backend, schema name (if policy permits), correlation ID.
- Before/after message counts and execution duration.
- Disabling verbose SQL debugging once the incident ends.

## 14. A Bug That Looks Like Bad SQL: MessageWindowChatMemory Eviction

`MessageWindowChatMemory` keeps up to **20 Message objects** by default per docs. Since Spring AI 2.0, when evicting, the window preserves **turn boundaries**: it cuts at a fresh `UserMessage` rather than splitting a user–assistant–tool sequence.

```text
History:
  U1, A1, U2, A2, U3, A3

maxMessages = 3

Naive last 3 elements -> A2, U3, A3   (breaks turn boundary)
Cut at UserMessage    -> U3, A3       (valid, only 2 messages)
```

Returning **fewer than `maxMessages`** can be completely valid. If the app sees only `U3, A3` while the SQL adapter is healthy, never manipulate `sequence_id` or indexes to “bring back” `U1`; older data was evicted from active history per window policy.

Points to verify:

- `maxMessages` counts **messages**, not turns and not token budgets.
- `SystemMessage` is typically preserved during eviction by design.
- When a single turn exceeds the window, all non-system messages may be evicted to respect boundaries.
- `ChatMemory` is a context window, **not a full conversation ledger**. If your product needs an immutable transcript for auditing, use a dedicated business history store or Session Memory architecture per contract.

## 15. A Bug That Looks Like Bad Ordering: Concurrent Writes on One Conversation

Suppose two HTTP requests share a `conversationId`:

```text
T1: reads [U1,A1]
T2: reads [U1,A1]
T1: appends [U2,A2] and saves
T2: appends [U3,A3] and saves

Possible outcome: lost update, interleaved turns, or
history not matching the order the user actually sent.
```

`sequence_id` **orders saved rows**; it does not enforce business ordering when **two writers execute concurrently**. If the repository performs read–modify–write, one writer can overwrite the other's snapshot depending on transactions and schema. **SQL sorting remaining rows cleanly does not prove no turn was lost.**

Prevention:

1. Allow **one active ChatClient call per conversation/session** when turn consistency is required.
2. Attach `requestId/turnId/attemptId`; never use `conversationId` as a per-turn idempotency key.
3. Use queues or per-conversation serialization at the service layer; across multiple instances, use distributed coordination.
4. For side-effecting operations, use dedicated idempotency/transactions.
5. Test lost updates using barrier-synchronized concurrency tests against a real DB.
6. On retries, never blindly re-run the entire `ChatClient` call when `UserMessage`/tools may already have written.

### Race Symptoms in Safe Logs

- Two request IDs on the same conversation (hashed/tokenized internally) have overlapping execution windows.
- Constraint errors or transaction conflicts appear randomly under load.
- Message count drops after another writer saves a new snapshot.
- Final assistant reply references a question not yet shown in the UI.

Never use `Thread.sleep(...)` in a controller as a makeshift “lock”. Concurrency limits require real synchronization mechanisms and tests.

## 16. Testing Ordering on Real JDBC With Testcontainers

H2 is not enough to catch PostgreSQL/MySQL/SQL Server-specific bugs. Use Testcontainers for the exact database engine. Example for **Spring Boot 3.x + Testcontainers 1.x** with PostgreSQL (if using Testcontainers 2.x, adjust modules/packages accordingly):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
}
```

### JUnit: Testing Sequence and Restart

```java
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
class JdbcOrderIT {

    @Container
    static final PostgreSQLContainer<?> DB =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", DB::getJdbcUrl);
        registry.add("spring.datasource.username", DB::getUsername);
        registry.add("spring.datasource.password", DB::getPassword);
        registry.add(
            "spring.ai.chat.memory.repository.jdbc.initialize-schema",
            () -> "always");
    }

    @Autowired ChatMemory memory;

    @Test
    void readsMessagesOldestToNewest() {
        String id = UUID.randomUUID().toString();

        memory.add(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1"),
                new UserMessage("U2"),
                new AssistantMessage("A2")));

        List<Message> result = memory.get(id);

        assertEquals(4, result.size());
        assertEquals(
                List.of("U1", "A1", "U2", "A2"),
                result.stream().map(Message::getText).toList());
    }
}
```

This tests **one context + real database**; it does not yet prove surviving an application restart. Open a second context B against the same running DB container (without stopping the DB), set `initialize-schema=never`, read the same conversation ID, and verify roles/text/order again. With typical PostgreSQL JDBC ChatMemory schemas, `conversation_id` is `VARCHAR(36)`, so examples use a **36-character `UUID.toString()`** rather than adding long prefixes that overflow the column. When testing migrations, **seed the old schema with messages** and run the migration rather than only starting with an already-updated empty DB.

**Important:** before running this test, ensure the Spring Boot test application has JDBC Chat Memory auto-configuration enabled and no in-memory `ChatMemory` bean overriding it. Also ensure no test migration runs `DROP TABLE` on restart.

### Timestamp Tie Test

Insert multiple messages within a tiny window and verify readback order. Never use `Thread.sleep(1)` to “fix” a tie; starting in Spring AI 2.0, the JDBC contract must rely on `sequence_id`. This test passes reliably only when the backend matches the new schema and the adapter uses the right dialect.

## 17. Checking Multiple DataSource Beans and Transaction Boundaries

A Spring Boot application may contain:

- A primary business `DataSource`.
- A secondary memory `DataSource`.
- Flyway running under different credentials/schema.
- `JdbcChatMemoryRepository`'s `JdbcTemplate` pointing to a different `DataSource` than the one Flyway migrated.

In that setup, the schema may exist **in DB A** while runtime queries **DB B**. This is frequently overlooked when someone checks a database console and sees “the table is already there”.

How to verify:

1. Print **bean names and classes** of `DataSource`/`JdbcTemplate` via safe Spring Actuator/diagnostics.
2. Fetch `DatabaseMetaData` from the **exact DataSource used by the repository**, not a DataSource injected casually into a controller.
3. Compare `current_database()/current_schema()` between the runtime connection and Flyway.
4. Compare DB users/roles and table grants.
5. Inspect `@Primary`, `@Qualifier`, and auto-configuration conditions.
6. With shared schemas, check which transaction manager actually wraps memory operations; never assume `@Transactional` on a service spans separate DataSources automatically.

A committed transaction on repository A cannot be rolled back by a `try/catch` in Advisor B if they use different transaction managers. Never “fix” lost updates by raising isolation levels app-wide without testing lock contention and throughput.

## 18. Upgrading Versions: Dependencies and Schemas Must Move Together

Spring AI renamed modules and auto-configurations across releases. Diagnosing a post-upgrade JDBC failure requires checking the **dependency tree, Java packages, configuration prefixes, and schema together**.

| Symptom | Possibility | Action |
| --- | --- | --- |
| `JdbcChatMemoryRepository` class not found | Artifact/package renamed between 1.x–2.x | Check dependencies and imports against BOM |
| App compiles yet runs in-memory | JDBC starter/bean missing or overridden | Inspect bean type and auto-config report |
| `sequence_id` column missing | Database still on 1.x schema | Versioned migration + backfill + index |
| Startup runs wrong script | `schema`/`platform` mismatches database | Check resolved resource and JDBC metadata |
| Old `ChatMemory.DEFAULT_CONVERSATION_ID` fails compile | Since 2.0, conversation ID must be explicit | Issue ID from authenticated session/user and check owner |
| `Message.equals` test fails after round-trip | JDBC adds timestamp metadata | Compare role/text/metadata per contract |
| `ToolResponseMessage` missing | Legacy JDBC repository filters tool calls/results | Use Session Memory if tool logs are needed |
| Switching to Session Memory reads empty | Session JDBC does not read ChatMemory tables | Plan dedicated data migration, not just swapping Advisors |

Avoid “solving” upgrades by leaving both legacy and new starters active on the same request without clear memory ownership: that can trigger **duplicate writes, double retrieval, or tangled transactions**.

## 19. Session Memory 2.1: A Different Schema and Dialect System

Spring AI 2.1 recommends **Session Memory**. It is an **append-only event log** and active view, not a tweak keeping the legacy `SPRING_AI_CHAT_MEMORY` table.

JDBC Session uses three tables:

| Table | Data |
| --- | --- |
| `AI_SESSION` | Session ID, timestamps, JSON metadata, `event_version` |
| `AI_SESSION_INDEX` | Indexed metadata attributes for session lookup |
| `AI_SESSION_EVENT` | Event log with DB-assigned `seq` and message/parts payload |

`JdbcSessionRepository` has its own dialects, supporting per Spring AI 2.1 docs: **PostgreSQL, MySQL/MariaDB, SQL Server, H2**. **Oracle/HSQLDB** may work in legacy ChatMemory yet **not necessarily have a built-in Session JDBC dialect** in the same version.

### Session JDBC Configuration Differs From Legacy Prefixes

```yaml
spring:
  ai:
    session:
      repository:
        jdbc:
          initialize-schema: never
```

`spring.ai.session.repository.jdbc.initialize-schema` belongs to **Session Memory**, not `spring.ai.chat.memory.repository.jdbc.initialize-schema`. Using the wrong prefix prevents initialization from behaving as expected.

Per Session JDBC docs, `spring.ai.session.repository.jdbc.continue-on-error` defaults to `true` in auto-configuration. So **never assume the schema is healthy just because the app booted**. In tests and deployments, verify migration status, init errors, and required tables/columns; configure fail-fast per environment if supported by your version.

### Two Sequence Concepts Not to Confuse

| Legacy ChatMemory | Session Memory 2.1 |
| --- | --- |
| `SPRING_AI_CHAT_MEMORY.sequence_id` | DB-assigned `AI_SESSION_EVENT.seq` |
| Positions stored messages within a conversation | Event order in an append-only event log |
| Can change during window eviction/rewrites per implementation | Compaction appends a boundary event without deleting original events |
| `timestamp` is message timestamp metadata | `created_at`/event sequence and metadata follow a separate contract |
| Does not persist all tool messages | JDBC Session stores message parts and tool calls/results via event codec |

**Never run a migration adding `sequence_id` to `AI_SESSION_EVENT`** after reading a legacy repository error; Session JDBC already has its own `seq`. Verify **which repository class is actually running** before altering any table.

### Session Concurrency

`AI_SESSION.event_version` supports optimistic concurrency for append/compaction operations. A version conflict is not “bad ordering from a missing `sequence_id` column”; inspect `SessionService` retry/serialization. Docs still recommend **one active ChatClient call at a time per session** to prevent interleaved tool events.

## 20. Do Not Mistake Tool-Message Filtering for a Schema Bug

Legacy `JdbcChatMemoryRepository` does not support persisting tool call messages. Per 2.1 docs:

- An `AssistantMessage` containing tool calls may be filtered out on save.
- `ToolResponseMessage` is not saved in legacy message history.
- An outer-loop `MessageChatMemoryAdvisor` usually writes only the user and final assistant messages.
- Missing intermediate steps on readback **is not by itself a schema or `ORDER BY` error**.

If the product requires replaying full tool history, use `SessionMemoryAdvisor` and a compatible `JdbcSessionRepository`, or a dedicated business event log with an explicit contract. Trying to “fix” it by adding custom JSON columns to the legacy table without changing serializers/repositories **will not teach the adapter to understand tool calls**.

### Difference Between Final Stored Message and Streaming UI

A stream may emit many chunks to the frontend before memory commits the assistant reply. If upstream errors, the DB may hold only the user message; if the browser closes the tab late, the DB may have saved everything. **UI-displayed data ≠ committed data**. When testing message order, decouple delivery state from persistence—never rely on screenshots as truth.

## 21. Handling Out-of-Order Data: Fix Logic Before Touching Rows

Once SQL is confirmed to hold out-of-order rows, distinguish:

- **Wrong because query lacks `ORDER BY`**: fix the dialect/repository or query path. Do not mutate data without proof it is corrupt.
- **Wrong because backfill lacked original order**: audit/recover from an authoritative ordering source, or mark uncertain historical ranges.
- **Wrong because of lost-update races**: add serialization/idempotency/transaction policies. Reordering surviving messages cannot resurrect lost turns.
- **Wrong because of window policy**: tune `maxMessages`/compaction or use a dedicated transcript store; do not alter `sequence_id`.
- **Wrong because of frontend**: attach `requestId/sequence` to SSE events; do not rewrite the database.
- **Wrong because of conversation ID**: fix authorization and ID mapping; this can be a **data security incident**, not merely a UX bug.

### What Never to Do During an Incident

1. Never run `DELETE FROM SPRING_AI_CHAT_MEMORY` as a debugging step.
2. Never run manual `UPDATE sequence_id = ...` in production without a trusted ordering source.
3. Never set `initialize-schema=always` to patch missing columns in an already populated database.
4. Never disable authorization or dump the entire table “to see if messages are there”.
5. Never log raw user transcripts to inspect ordering.
6. Never retry side-effecting tool requests without idempotency/state checks.
7. Never patch Session JDBC schemas using legacy ChatMemory scripts.
8. Never roll out incompatible new app code and schema migrations separately across live instances without a rollout plan.

## 22. Lab A: Classifying Schema and Dialect Errors

**Objective:** use a PostgreSQL Testcontainer in a lab to distinguish three failures: missing table, missing `sequence_id` column, and dialect/query mismatch.

Prepare a test Spring AI JDBC Chat Memory app, Docker/Testcontainers, and a schema **managed by the test environment**. Never experiment on production schemas.

### Steps

1. Start an **empty DB** in a PostgreSQL Testcontainer.
2. Boot the app with `initialize-schema=never` and **no migrations run**: call `memory.add(...)`/`get(...)`; observe the missing-table exception.
3. Close the context; apply the official schema script for your Spring AI version (or set `always` on a **fresh boot against an empty DB**).
4. Reboot with `initialize-schema=never`: write U1/A1, assert `get(id)` succeeds.
5. Create a **1.x schema fixture** in a **separate test database** without `sequence_id` and seed a few messages; boot the 2.x repository to observe the root SQLException.
6. Query `information_schema.columns` and `pg_indexes` to confirm the missing column and index.
7. Back up the fixture, apply a versioned migration on the test DB, and read messages back with the 2.x repository.
8. Insert two rows with identical timestamps in the legacy fixture and note the limits of order recovery without a business sequence.
9. Test an intentionally mismatched custom dialect against PostgreSQL in the **lab** (or a broken query stub) to contrast SQL errors with schema errors.
10. Clean up by **destroying the test container**, never running cleanup against other environments.

**Pass criteria:** each failure is backed by SQLState/root cause, schema metadata, and repository evidence—never guessed solely from exception names.

## 23. Lab B: Verifying Ordering Across All Layers

**Objective:** prove JDBC ChatMemory returns U1, A1, U2, A2 in order across restarts and distinguish window eviction.

1. Start a PostgreSQL Testcontainer with schema init enabled on the empty DB.
2. Create a dedicated test conversation ID and write U1, A1, U2, A2 sequentially.
3. Query SQL directly with `ORDER BY sequence_id`, recording sequence numbers and order.
4. Call `ChatMemoryRepository.findByConversationId(id)`: assert roles/text and timestamp metadata if needed.
5. Call `ChatMemory.get(id)`: assert results with `maxMessages >= 4`.
6. Use a fake ChatModel/spy to capture the `Message` list after the Advisor; verify the model prompt contains the right history.
7. Close `ApplicationContext` A while keeping the PostgreSQL container running.
8. Boot `ApplicationContext` B against the same DB URL with `initialize-schema=never`; read back and verify U1, A1, U2, A2.
9. Build a second fixture with `maxMessages=3` and add enough turns; observe cutting at `UserMessage` without blaming JDBC for returning fewer than 3 messages.
10. Run two concurrent requests on one conversation; observe race/lost updates if present, then add serialization and retest.
11. Measure `ChatMemoryRepository` call counts and latency without printing plaintext in production logs.
12. End by testing deletion of that single conversation without touching other test conversations.

### Results Table

| Layer | Evidence to record | PASS condition |
| --- | --- | --- |
| PostgreSQL SQL | `sequence_id` and timestamps | Valid rows, ascending sequence |
| JDBC repository | Role/text sequence | Matches oldest → newest contract |
| MessageWindowChatMemory | Active window | Honors `maxMessages` / whole-turn eviction |
| Advisor prompt | History + current user | Right ID and expected ordering |
| Application B post-restart | DB history intact | No loss or duplication on boot |
| Concurrency test | State after two writers | Matches serialization/idempotency policy |

## 24. Lab C: Verifying Session Memory 2.1

Create an isolated test configuration with `spring-ai-starter-model-session-jdbc`, keeping legacy beans out unless intentionally needed.

1. Choose PostgreSQL/H2/MySQL/MariaDB/SQL Server per actually supported **Session JDBC** dialects.
2. Create `AI_SESSION`, `AI_SESSION_INDEX`, and `AI_SESSION_EVENT` via proper Session migrations/schemas.
3. Create an isolated session via `SessionService`/`CreateSessionRequest` per API version, and write a user and assistant message.
4. Restart the app against the same DB; read `getMessages(id)` and `getActiveMessages(id)`.
5. Record a tool call/response via Session Advisors or test fixtures; verify message parts replay accurately.
6. Trigger compaction: active view changes while original log retains events and the `COMPACTION` boundary.
7. Run two writers and observe `event_version`/optimistic concurrency without losing events.
8. Set `continue-on-error=false` in a **test environment** if testing fail-fast init (check version support), intentionally drop a column in a fixture, and verify clear detection.
9. Inspect SQL metadata to contrast Session `seq` with legacy `sequence_id`.
10. Enforce tenant/session authorization before reading event logs.

If implementing a custom `SessionRepository`, you can use `AbstractSessionRepositoryContractTests` from `spring-ai-test` to validate adapter contracts, while **still running a real-database restart test** for your system.

## 25. Pre-Deploy Prevention Checklist

| Item | Confirm before release |
| --- | --- |
| Dependencies/BOM | Spring AI, Boot, JDBC driver, dialect versions pinned and compatible |
| DataSource | App, repository, and migrations point to the same backend/schema |
| Schema | Tables/columns/indexes intact; `sequence_id` present for JDBC ChatMemory 2.x |
| Migrations | Versioned, backed up, tested on staging clone, timestamp ties reviewed |
| Init mode | `never` in production when migrations manage schema; no competing initializers |
| Ordering | Integration tests confirm oldest → newest across SQL/repository/ChatMemory/prompt |
| Turn/window | Tested `maxMessages`, `SystemMessage`, whole-turn eviction |
| Conversation scope | Ownership verified per ID; no shared `default` |
| Concurrency | One active turn per conversation/session or proper coordination |
| Retry/idempotency | No duplicate user/assistant writes or repeated tool side effects |
| Session Memory | Distinguish the three Session JDBC tables, dialects, `seq`, and `event_version` |
| Tool support | Legacy ChatMemory is not used as a complete tool event log |
| Security | Never log plaintext, bind params, credentials, or sensitive RAG docs |
| Observability | SQL error metrics by SQLState/backend, get/save latency, migration events |
| Restart | App B tested reading messages back via a fresh instance on the same DB |
| Rollback | Schema compatibility clearly understood between old and new app versions |

## 26. Self-Check Questions

1. Why does a wrong model answer not by itself prove JDBC rows were sorted wrongly?
2. In Spring AI 2.0+, which column determines message ordering in JDBC ChatMemory?
3. Why can `timestamp` fall short for sorting when multiple messages are written in one second?
4. When backfilling `sequence_id` across timestamp ties, is original submission order guaranteed?
5. What data type does `JdbcChatMemoryRepository.CONVERSATION_TS` carry, and why can `Message.equals` change after a round-trip?
6. What is the difference between `initialize-schema=embedded`, `always`, and `never`?
7. Why shouldn't `always` be used to fix every schema error in production?
8. What distinct responsibilities do `spring.ai.chat.memory.repository.jdbc.platform` and `JdbcChatMemoryRepositoryDialect` handle?
9. How do you verify the exact `DataSource` used by the memory repository when multiple beans exist?
10. When PostgreSQL reports *relation does not exist*, what else should you check besides whether the table exists?
11. Which kinds of errors can SQLState class `42` represent?
12. Why don't legacy JDBC ChatMemory and Session Memory 2.1 share the same tables?
13. What roles do `AI_SESSION`, `AI_SESSION_INDEX`, and `AI_SESSION_EVENT` serve?
14. How does `sequence_id` in ChatMemory differ from `seq` in Session JDBC?
15. What problem does `event_version` solve in Session Memory?
16. Why don't a valid `sequence_id` column and index eliminate lost updates when two requests write concurrently to one conversation?
17. Why can `maxMessages=3` return only two messages?
18. Why can H2 tests pass while production MySQL/PostgreSQL fails on dialect or locking?
19. When a `ToolResponseMessage` is absent from legacy JDBC history, is it always a SQL bug?
20. Why capture prompts with a fake ChatModel even after repository tests pass?
21. Which component must Testcontainers keep running while restarting `ApplicationContext`?
22. What checks are needed before adding a `UNIQUE` constraint on `(conversation_id, sequence_id)`?
23. When SQL is right yet UI displays mixed content, which identifiers should be checked per request/stream?
24. When a user clicks delete while a stream is still running, what failure can happen?
25. Which facts should be logged during JDBC troubleshooting without leaking chat content?

## References

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `JdbcChatMemoryRepository`, `sequence_id`, timestamp metadata, supported dialects, schema properties, window eviction, and tool message limitations.
- [Spring AI — Upgrade Notes 2.0/2.1](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): PostgreSQL `sequence_id` migration, MySQL timestamp precision, message equality changes, mandatory conversation IDs, and deprecation.
- [Spring AI 2.1 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT`, dialects, `event_version`, and schema options.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, `SessionService`, active view, and API migration.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionMemoryAdvisor`/`SessionTurnAdvisor` and tool/concurrency boundaries.
- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Advisor context, conversation IDs, and prompt mechanics.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html): Spring SQL initializer, Flyway/Liquibase, and schema source of truth.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): connection details, lifecycle, and integration tests.
- [Testcontainers for Java — JDBC Databases](https://java.testcontainers.org/modules/databases/jdbc/): PostgreSQL test databases and connection properties.
- [PostgreSQL — Information Schema](https://www.postgresql.org/docs/current/information-schema.html): inspecting table/column structure without modifying data.
- [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/tutorial-window.html): `ROW_NUMBER`, `PARTITION BY`, and `ORDER BY` semantics in backfills.
