# Schema Initialization in Development and Managing Migrations

A Spring AI application can write messages to PostgreSQL via `JdbcChatMemoryRepository` and still fail at startup because the table does not exist, or run smoothly on a developer machine yet break during an upgrade because the table structure changed. **Schema initialization** handles creating tables for fresh environments; **database migration** handles evolving an existing database's structure and data to the version the application expects.

This lesson belongs to the **JDBC Storage** section of the **SPRING_AI_MEMORY_ADVISORS** module. Its scope covers saving and reading conversations with `ChatMemory`/`ChatMemoryRepository`, wiring into `ChatClient` via `MessageChatMemoryAdvisor`, and choosing between automatic initialization or handing full schema ownership to Flyway/Liquibase. When choosing how to persist data, remember that conversation memory has a window limit, whereas semantic memory backed by `VectorStore` has its own separate schema lifecycle.

> **Version note:** `JdbcChatMemoryRepository` is an API from Spring AI 1.x and 2.0, still present in **2.1.0** but part of the `ChatMemory` group marked *deprecated*, scheduled for removal in **3.0.0**. Spring AI 2.1 documentation recommends **Session Memory**, which uses a different JDBC repository and table set. This lesson explains both paths; examples using `SPRING_AI_CHAT_MEMORY` serve the Chat Memory line and include notes on moving to Session JDBC. Confirm the exact Spring AI version in your application before applying any migration.

## 1. Which Layer Does the Schema Belong To?

`MessageWindowChatMemory` only decides **which messages remain in the conversation window**; `ChatMemoryRepository` is responsible for **reading and writing the selected messages**. With JDBC, this repository works with a `DataSource` and tables in the database. When paired with `ChatClient`, the memory advisor automatically retrieves history by conversation ID and updates it after the interaction.

```mermaid
flowchart LR
    C["ChatClient + MessageChatMemoryAdvisor"] --> M["MessageWindowChatMemory"]
    M --> R["JdbcChatMemoryRepository"]
    R --> DB[("SPRING_AI_CHAT_MEMORY")]
    A["Schema initializer or Flyway/Liquibase"] --> DB
    V["VectorStore / RAG (if present)"] --> VD[("Separate vector tables and indexes")]
```

The default table managed by JDBC Chat Memory is **`SPRING_AI_CHAT_MEMORY`**. Key fields in the Spring AI 2.0+ schema:

| Component | Role |
| --- | --- |
| `conversation_id` | Groups messages belonging to the same conversation; the standard PostgreSQL script typically declares `VARCHAR(36)`, so check ID length. |
| `content` | Content recorded by the repository; may contain private information. |
| `type` | Message role such as `USER`, `ASSISTANT`, `SYSTEM`, or values supported by the schema. |
| `"timestamp"` | Message creation time; returned in metadata by newer JDBC APIs. |
| `sequence_id` | Position of the message within a conversation; introduced in Spring AI **2.0** to guarantee deterministic ordering. |
| Index on `conversation_id` and ordering | Improves efficiency when reading history in sequence; index names and syntax vary by script/DB vendor. |

**Successfully creating the table does not guarantee the right repository is in use.** If bean configuration still points to `InMemoryChatMemoryRepository`, the system will keep losing history on restart even though the database table exists. Conversely, using JDBC without creating the required table/schema causes SQL errors on the first read or write.

**JDBC Chat Memory is not a full-history archive.** `MessageWindowChatMemory` evicts messages outside the window, and `ChatMemoryRepository.saveAll` saves the remaining list. A persistent database keeps the retained memory across restarts, but turns evicted from the window may no longer exist in the table. If you need a complete conversation log, design a dedicated history store or consider Session Memory.

## 2. Two Schema Creation Strategies and When to Use Each

There are two fundamental approaches:

1. **Spring AI's schema initializer:** lets the framework execute its bundled database-specific SQL script at startup. Useful for labs, embedded databases, or fresh development-only databases.
2. **Versioned migrations:** create ordered SQL/changeset files applied once in a controlled manner by Flyway or Liquibase. This is the right approach for staging/production, and also for development when you want every environment to follow one consistent schema history.

| Criterion | Spring AI auto-init | Flyway/Liquibase |
| --- | --- | --- |
| SQL source | `schema-@@platform@@.sql` inside the library, or a custom script. | Version-controlled and reviewed migration files. |
| Execution tracking | Relies on `initialize-schema` property and script behavior. | Tracks applied version/checksum history in the database. |
| Modifying existing tables | Does not replace an upgrade process with data backfill. | Can add columns, backfill, add indexes, and alter constraints per version. |
| Drift detection | Limited; tightly tied to the script bundled with the library version. | Tracks applied migrations and validates checksums/drift. |
| Where to use | Fresh local/sandbox environments. | Staging, production, shared environments; strongly recommended for local once migrations are adopted. |

Never let two tools "own" the same table: if Flyway/Liquibase owns the schema, set `spring.ai.chat.memory.repository.jdbc.initialize-schema=never`. If you use the schema initializer for a temporary lab, do not also include the same `CREATE TABLE` statement in Flyway for that lab.

## 3. Three initialize-schema Modes of JDBC Chat Memory

Spring AI provides the following properties (for the Chat Memory line):

| Property | Meaning | Default value |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | Determines whether DDL scripts run on startup. | `embedded` |
| `spring.ai.chat.memory.repository.jdbc.schema` | SQL script path; may contain a database placeholder. | `classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql` |
| `spring.ai.chat.memory.repository.jdbc.platform` | Explicitly specifies the platform name to resolve `@@platform@@` when needed. | Auto-detected |

Modes:

- **`embedded` (default):** creates the table automatically only when the DataSource is a recognized embedded database. For external PostgreSQL/MySQL, this mode **does not create tables automatically**.
- **`always`:** runs the initializer on every startup in environments where enabled. Useful for a fresh development DB for quick experiments; verify whether the script is safe to re-run and never use it to upgrade an older schema.
- **`never`:** disables JDBC Chat Memory's initializer. Use when Flyway/Liquibase or a DBA manages the schema.

Example declaration in YAML:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: embedded
```

**Do not confuse** `spring.ai.chat.memory.repository.jdbc.initialize-schema` with `spring.sql.init.mode` (Spring Boot's general SQL initializer) or `spring.jpa.hibernate.ddl-auto` (Hibernate/JPA). These are separate mechanisms that can interact or collide if they target the same table. `SPRING_AI_CHAT_MEMORY` is not an application JPA entity.

The `@@platform@@` placeholder belongs to **Spring AI's SQL resource path**, not a `${...}` environment variable resolved by Spring Boot. If platform auto-detection picks the wrong value, check driver/JDBC metadata before setting `platform` manually.

## 4. Setting Up a Development Lab with H2

To quickly test automatic table creation, H2 is a lightweight option. The example below assumes a Spring Boot project using a **consistent Spring AI version**, with matching BOM/dependency management, selecting the JDBC Chat Memory library.

### 4.1. Declaring dependencies

Gradle example (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'com.h2database:h2'
}
```

The Spring AI starter must be version-managed through the BOM matching your project's Spring Boot and Spring AI versions. For Maven, the corresponding artifacts are:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>runtime</scope>
</dependency>
```

Do not add a model provider or API key if the lab's sole objective is testing `ChatMemory.add`/`get`: repository operations run independently of an LLM. If you also wire a real `ChatClient`, a valid model/provider and AI call costs apply.

### 4.2. Configuring the local profile

```yaml
# src/main/resources/application-local.yml
spring:
  datasource:
    url: jdbc:h2:mem:ai_memory_lab;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password: ""
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: embedded
```

Run the application with the `local` profile supplied from the runtime environment, e.g. `SPRING_PROFILES_ACTIVE=local`. `;DB_CLOSE_DELAY=-1` only keeps the H2 database alive within the JVM lifecycle when connections temporarily close; it does **not** preserve data across JVM restarts.

On startup, the initializer creates the `SPRING_AI_CHAT_MEMORY` table. To verify, use H2's database console or JDBC metadata in your test environment. There is no need to expose the H2 web console publicly; if enabled locally, restrict access to the development machine.

### 4.3. Reading and writing without calling a model

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcMemoryLab {

    @Bean
    CommandLineRunner memorySmokeTest(ChatMemory memory) {
        return args -> {
            String id = "9b5aac96-6c73-4dfc-a4db-5bc2b734a914";

            memory.add(id, new UserMessage("This is test data for JDBC."));
            memory.add(id, new AssistantMessage("Acknowledged."));

            List<Message> messages = memory.get(id);
            if (messages.size() != 2) {
                throw new IllegalStateException("JDBC memory readback failed");
            }

            System.out.println("Memory readback count = " + messages.size());
        };
    }
}
```

The sample ID follows a 36-character UUID format, matching the common `VARCHAR(36)` schema of JDBC Chat Memory. The example assumes auto-configuration created a `ChatMemory` bean backed by the JDBC repository without another custom bean overriding it. If constructing memory manually, pass `JdbcChatMemoryRepository` to `MessageWindowChatMemory.builder().chatMemoryRepository(repository)`.

This `CommandLineRunner` should only be enabled in lab/test profiles. Do not include it in production, because every startup would write data again. In real operation, the application must select a dedicated conversation ID scoped to the authenticated user.

### 4.4. When you need to test persistence across restarts

In-memory H2 loses data when the JVM stops. To test **durability** locally, use a development PostgreSQL instance, or a file-backed H2 database with an appropriate JDBC URL (for example `jdbc:h2:file:./.local/ai-memory-db`). With file-backed H2, do not share the same DB file across competing processes and never commit database files to Git. "Readback in the same process" only proves read/write mechanics, not persistence across restarts.

## 5. Using Development PostgreSQL with initialize-schema: always

When you want to test against the same database engine planned for production, configure local PostgreSQL with a dedicated account, database, and privileges. Example:

```yaml
# src/main/resources/application-local-postgres.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/ai_memory_lab
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
```

You need the PostgreSQL JDBC driver:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
```

In this example, `CHAT_DB_USER`/`CHAT_DB_PASSWORD` must be supplied outside the repository. Never put real credentials in YAML or logs. The lab account is allowed to create tables/indexes in its dedicated database; the production application account does not necessarily need DDL privileges.

**`always` does not mean automatic schema migration.** If a table already exists from Spring AI 1.x and 2.x requires `sequence_id`, re-running `CREATE TABLE IF NOT EXISTS` will not add the missing column. When upgrading versions, you must write an additive migration with data backfill—or decide to wipe all test memory if losing that data is truly acceptable.

Once a staging/production database holds real data, never resort to "drop the table so it runs." Dropping destroys active chat memory history; decide on retention, backups, and controlled migrations instead.

## 6. Moving to Flyway: Single Schema Owner

In shared environments, put database structure under source control using **versioned migrations**. Example with Flyway and PostgreSQL:

### 6.1. Dependencies and configuration

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
    implementation 'org.flywaydb:flyway-core'
    // For newer Flyway versions, PostgreSQL may require its dedicated database module:
    runtimeOnly 'org.flywaydb:flyway-database-postgresql'
}
```

Versions must align with the project's dependency management; never mix mismatched Spring Boot, Flyway, and driver generations arbitrarily.

```yaml
# application-staging.yml or application-prod.yml
spring:
  datasource:
    url: ${CHAT_DB_URL}
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
  flyway:
    enabled: true
    locations: classpath:db/migration
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

Spring Boot integrates Flyway into database initialization via Boot's lifecycle. Migration history is tracked in `flyway_schema_history`. On subsequent startups, Flyway knows which migrations already ran and verifies checksums; no manual re-execution of `CREATE TABLE` is needed.

### 6.2. Organizing the migration directory

```text
src/main/resources/
  application.yml
  application-local.yml
  application-prod.yml
  db/
    migration/
      V1__create_chat_memory_schema.sql
      V2__add_chat_memory_indexes.sql
      V3__future_change.sql
```

`V1` and `V2` only illustrate **the project's schema version sequence for a new database**. Do not create a `V2` file merely because the Spring AI version is 2.0: your project's Flyway version and the library version are two different things. If V1 is created from a Spring AI 2.x schema from the start, it **should already include `sequence_id`**, with no need for a second migration to add the column.

For a new application, the safest approach is taking the **exact PostgreSQL DDL script from your pinned Spring AI artifact**, putting the reviewed content into `V1__create_chat_memory_schema.sql`, and letting Flyway apply it. Inside the Spring AI jar, the typical template script is:

```text
classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-postgresql.sql
```

You can extract it from the dependency jar or matching source tag and review column lengths, data types, check constraints, and indexes. **Do not write a "similar-looking" DDL and assume permanent compatibility with newer Spring AI versions.**

To see the SQL structure to understand, below is a **PostgreSQL illustration for a fresh Spring AI 2.0+ style schema**; before real use, verify against your artifact's original SQL:

```sql
-- V1__create_chat_memory_schema.sql (illustration for a new database)
CREATE TABLE IF NOT EXISTS spring_ai_chat_memory (
    conversation_id VARCHAR(36) NOT NULL,
    sequence_id BIGINT NOT NULL,
    "timestamp" TIMESTAMP NOT NULL,
    type VARCHAR(10) NOT NULL,
    content TEXT NOT NULL,
    CONSTRAINT chat_memory_role_check
        CHECK (type IN ('USER', 'ASSISTANT', 'SYSTEM', 'TOOL'))
);

CREATE INDEX IF NOT EXISTS chat_memory_lookup_by_position
    ON spring_ai_chat_memory (conversation_id, sequence_id);

CREATE INDEX IF NOT EXISTS chat_memory_lookup_by_time
    ON spring_ai_chat_memory (conversation_id, "timestamp");
```

Constraint/index names in this example are illustrative; Spring AI's standard script assigns its own index names. In real deployments, stick with the finalized script and **do not rename indexes midstream**, especially if later migrations reference those names.

### 6.3. Choosing one execution point for migrations

You can let Flyway run at Spring Boot startup or in a dedicated job/pipeline step before deploying the application. In production, a dedicated migration step holding DDL privileges while the application process holds only DML privileges is often easier to govern. If the application self-migrates on startup, account for multiple instances starting simultaneously, deployment rollbacks, and Flyway's locking mechanism.

Never enable both at the same time:

```yaml
spring:
  flyway:
    enabled: true
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always # Inappropriate when Flyway owns the table.
```

Change the last line to `never`, and verify that migrations run **before** the first JDBC memory call.

## 7. Upgrading Spring AI 1.x Schema to 2.0+: The sequence_id Column

A major change when upgrading from Spring AI 1.x to **2.0** is adding `sequence_id` for stable message ordering. Previously, some databases relied on `timestamp`; timestamp precision could cause multiple messages written close together to share the same timestamp and return in inconsistent order.

For a **PostgreSQL database that already has a 1.x Chat Memory table**, the migration plan needs to:

1. Back up or establish recovery for data to be retained, and verify the current schema.
2. Add `sequence_id` initially as nullable.
3. Number messages within each `conversation_id`, using the existing timestamp to infer order; if timestamps collide, apply a tie-breaking rule while acknowledging that true original order cannot be recovered if no distinguishing key was stored.
4. Backfill all rows, alter the column to `NOT NULL`, and create the conversation-and-sequence index.
5. Verify existing data reads back in the right order before launching the newer Spring AI application.

Example **PostgreSQL migration for an existing table** (inspired by Spring AI 2.0 Upgrade Notes; review thoroughly before running on real data):

```sql
-- V_next__chat_memory_sequence_id.sql
-- Use only when the 1.x table already exists and lacks sequence_id.
ALTER TABLE spring_ai_chat_memory
    ADD COLUMN sequence_id BIGINT;

WITH ranked AS (
    SELECT
        ctid AS row_locator,
        ROW_NUMBER() OVER (
            PARTITION BY conversation_id
            ORDER BY "timestamp", ctid
        ) - 1 AS new_seq
    FROM spring_ai_chat_memory
)
UPDATE spring_ai_chat_memory AS target
SET sequence_id = ranked.new_seq
FROM ranked
WHERE target.ctid = ranked.row_locator;

ALTER TABLE spring_ai_chat_memory
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX spring_ai_chat_memory_conversation_id_sequence_id_idx
    ON spring_ai_chat_memory (conversation_id, sequence_id);
```

**Limits of this example:** `ctid` is an internal **PostgreSQL** row locator and does not work on MySQL, SQL Server, or Oracle; these statements only apply when the table does not yet have that column or index. When original data has multiple messages with identical timestamps, historical order may already be indeterminate; `ctid` only imposes a secondary tie-breaker during migration rather than recovering lost ordering knowledge. If an earlier project migration already created the matching index, do not recreate it.

In local environments holding no data worth keeping, a simpler choice is recreating the **test database** using the new script. Only do this when you are certain the data is disposable; never apply this casually to staging or production.

### Why backfill before setting NOT NULL?

If you directly add `sequence_id BIGINT NOT NULL` to a table that already contains rows, existing rows lacking values will violate the constraint. The `ADD COLUMN nullable → UPDATE → SET NOT NULL → CREATE INDEX` sequence allows the migration to succeed with existing data.

Post-migration verification, PostgreSQL example:

```sql
-- Every message has been assigned a position:
SELECT COUNT(*) AS missing_sequence
FROM spring_ai_chat_memory
WHERE sequence_id IS NULL;

-- No two messages share the same position within a conversation:
SELECT conversation_id, sequence_id, COUNT(*) AS duplicated
FROM spring_ai_chat_memory
GROUP BY conversation_id, sequence_id
HAVING COUNT(*) > 1;

-- Inspect a few sample conversations in a test environment:
SELECT conversation_id, sequence_id, type, "timestamp"
FROM spring_ai_chat_memory
WHERE conversation_id = '9b5aac96-6c73-4dfc-a4db-5bc2b734a914'
ORDER BY sequence_id;
```

If the database already contained data, verify total row counts before and after, access permissions, constraints/indexes, and readback through the new repository version. You do not need to print `content` to verify ordering—avoid putting conversation contents into logs or reports.

## 8. Liquibase as an Alternative to Flyway

If your project already uses **Liquibase**, you can manage schemas with changelogs carrying IDs, authors, checksums, and dependency ordering instead of Flyway's `V1__...sql` files.

```yaml
# application-prod.yml - relevant excerpt
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

The deployment workflow is similar:

- The initial changelog creates the table from DDL compatible with the active JDBC repository.
- Subsequent changesets apply evolutions such as adding `sequence_id` and backfilling if upgrading a legacy schema.
- Every change is reviewed and version-controlled; never arbitrarily edit a changeset that has already run in another environment.
- The application runs with an account holding appropriate privileges, without creating tables on every startup.

**Pick only one schema owner tool per database.** If Flyway is already in use, do not add Liquibase concurrently over the same tables without an explicit ownership transfer and baseline plan.

## 9. Spring AI 2.1 Session Memory Schema Is a Separate System

In Spring AI **2.1**, new implementations are recommended to use `SessionService` and `JdbcSessionRepository`. This system stores a session's **event log** with compaction and active-view selection policies. Its starter, properties, and tables are completely distinct from JDBC Chat Memory.

| Chat Memory JDBC (Legacy API) | Session Memory JDBC (New Direction) |
| --- | --- |
| Starter: `spring-ai-starter-model-chat-memory-repository-jdbc` | Starter: `spring-ai-starter-model-session-jdbc` |
| Repository: `JdbcChatMemoryRepository` | Repository: `JdbcSessionRepository` |
| Table: `SPRING_AI_CHAT_MEMORY` | `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` |
| Property: `spring.ai.chat.memory.repository.jdbc.initialize-schema` | `spring.ai.session.repository.jdbc.initialize-schema` |
| Script: `org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql` | `org/springframework/ai/session/jdbc/schema-@@platform@@.sql` |
| Data: messages currently kept by the memory window | Per-session event log; view/compaction determines what enters the prompt |
| Tool messages: legacy JDBC Chat Memory has support limitations | Session JDBC persists event types, tool calls, and tool results per the session contract |

**Do not swap Chat Memory properties for Session properties and expect existing data to migrate automatically.** `SPRING_AI_CHAT_MEMORY` is not recognized by `JdbcSessionRepository` as a session; a dedicated domain migration/import is required if you want to preserve prior conversations. Session JDBC 2.1 currently supports PostgreSQL, MySQL/MariaDB, SQL Server, and H2 per official documentation; check your version because dialect lists may change.

### Initializing Session JDBC on a development database

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-session-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
```

```yaml
# application-local-postgres.yml (when using Session Memory 2.1)
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/ai_memory_lab
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
  ai:
    session:
      repository:
        jdbc:
          initialize-schema: always
```

When moving to Flyway/Liquibase, set the session property to `never` and place the **exact version-matched Session PostgreSQL schema** (e.g. `org/springframework/ai/session/jdbc/schema-postgresql.sql`) into your initial session migration. Never copy Chat Memory scripts into Session JDBC migrations.

Session JDBC has foreign-key-linked tables and an ordered event log. Therefore, missing even one table such as `AI_SESSION_INDEX` or `AI_SESSION_EVENT` can break the repository even if `AI_SESSION` exists.

## 10. Migration Lifecycle: From Development to Production

An illustrative workflow:

```mermaid
flowchart TD
    A["Lock Spring AI and database versions"] --> B["Obtain original version-matched DDL"]
    B --> C["Create / review migration in Git"]
    C --> D["Run on empty DB in dev"]
    D --> E["Test upgrading sample DB with legacy data"]
    E --> F["Verify schema + readback + permissions"]
    F --> G{"Meets requirements?"}
    G -- "No" --> C
    G -- "Yes" --> H["Back up and deploy migration to staging"]
    H --> I["Evaluate rollout, monitoring, rollback"]
    I --> J["Run in production via process with dedicated DDL privileges"]
```

Before applying a migration to a database already in use, answer:

- What is the previous schema version and does existing chat memory data need to be retained?
- Is the new migration **creating new tables** or **upgrading old tables**? Which indexes/constraints already exist?
- When moving from Spring AI 1.x to 2.0+, is the `sequence_id` column present yet?
- If migrating to Session JDBC, how should legacy data be imported? Keep raw history or only active conversations?
- Does the migration runner hold DDL privileges while the application operates with restricted DML privileges?
- Can application code roll back after the schema changes? If a change is incompatible, is an expand/contract strategy needed so two versions can run side by side?
- Has backup restoration been tested, especially when backfilling or rebuilding indexes on large tables?

Never edit a migration file already applied in staging/production just to "make it pass" when checksum history exists; create a subsequent migration instead. Never blindly turn on `baselineOnMigrate` on an unfamiliar database just to silence warnings: a wrong baseline can make the system assume DDL is complete when tables are actually missing.

## 11. Verifying and Troubleshooting Schema Initialization

### 11.1. Inspecting tables and columns

With PostgreSQL, you can query metadata without viewing sensitive content:

```sql
-- Does the table exist in the application schema?
SELECT table_schema, table_name
FROM information_schema.tables
WHERE lower(table_name) = 'spring_ai_chat_memory';

-- Which columns exist and what are their NULL constraints?
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE lower(table_name) = 'spring_ai_chat_memory'
ORDER BY ordinal_position;

-- For Flyway: which migrations have run?
SELECT installed_rank, version, description, success
FROM flyway_schema_history
ORDER BY installed_rank;
```

If the application uses a PostgreSQL schema other than `public`, verify `search_path` and `current_schema()`. A table may exist in another schema that the JDBC repository cannot see due to search path or permissions. Seeing the table in an admin tool does not prove the application's connection user has `SELECT`/`INSERT`/`DELETE` privileges.

### 11.2. Common errors

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `relation "spring_ai_chat_memory" does not exist` | Using PostgreSQL with `initialize-schema=embedded`; Flyway has not run; wrong schema/search path | Check active profile, DataSource, Flyway history, and `information_schema.tables`. |
| `permission denied for table/schema` | Application user lacks create or query privileges | Verify connection user; separate migration DDL privileges from runtime DML. |
| `column sequence_id does not exist` | Table created from Spring AI 1.x while code moved to 2.x | Create migration to add column, backfill, and index; do not rely on initializer alone. |
| `duplicate relation / table already exists` | Same schema created by two mechanisms or script is not idempotent | Pick a single owner: initializer or Flyway/Liquibase; review original script. |
| `No suitable driver / dialect` | Missing driver, wrong JDBC URL, or unsupported database | Check driver dependency, metadata, and Spring AI supported dialects. |
| `value too long for type character varying(36)` | Conversation ID exceeds default column size | Use matching UUID/ID length, or design a controlled column migration. |
| Flyway reports checksum mismatch | An already-applied migration file was modified afterward | Preserve history; create a new migration or perform a reviewed repair if genuinely required. |
| App starts, yet memory still disappears on restart | Injecting an in-memory bean or running with in-memory H2 | Verify the actual `ChatMemoryRepository` bean type and DataSource in use. |
| Session app reports missing `AI_SESSION_EVENT` | Only Chat Memory table created or wrong Session script ran | Check starter, properties, and all session tables. |
| Tool responses disappear when reading JDBC chat memory | Legacy repository cannot persist tool-call messages | Evaluate Session JDBC if full tool chains must be retained. |

### 11.3. Post-migration smoke test

Verify **write and readback behavior**, not merely table existence:

1. Start the application with the target profile and pinned Spring AI version.
2. Confirm the JDBC repository bean is genuinely in use.
3. Generate an isolated conversation ID in the test environment; add `UserMessage`/`AssistantMessage` via `ChatMemory.add`.
4. Call `ChatMemory.get` to verify count, order, and content *in the test environment*.
5. Restart if using PostgreSQL or file-backed H2, then read back using the same ID.
6. Test a second conversation ID and confirm no cross-contamination.
7. If using `MessageWindowChatMemory`, write enough turns to verify eviction; do not mistake window-evicted data for a migration bug.

**Do not log full production conversation contents to validate a migration.** Use synthetic conversations, check metadata, message counts, test IDs, and status codes. The chat memory database should be protected with TLS for remote access, least-privilege read access, retention limits, and owner-scoped deletion.

## 12. Privacy, Cost, and Consistency During Schema Changes

**Privacy:** message data may contain personal details or user-entered secrets. Backups, dumps, and snapshots used to test migrations also require matching access controls, retention limits, and deletion policies. Never copy production data locally just to test a DDL statement; use synthetic or properly sanitized data.

**Cost:** migrations creating indexes, backfilling columns, or scanning large tables consume CPU, I/O, locks, and deployment time. `maxMessages` caps the number of messages stored in the window, but does not cap tokens per message or the number of conversations; table storage can still grow substantially with user count.

**Consistency:** `JdbcChatMemoryRepository.saveAll` writes the selected list of messages per conversation. When two requests update the same ID concurrently, read–modify–write at the memory layer can drop turns if uncoordinated. A correct schema migration does not solve this contention on its own; apply concurrency control, transactions, or per-conversation serialization if required.

**RAG/Vector Store:** if the system uses PostgreSQL/pgvector to store embeddings for semantic memory, that is a **separate schema and migration**. Do not assume creating `SPRING_AI_CHAT_MEMORY` installs the `vector` extension or creates embedding tables. RAG configurations must enforce metadata and user/tenant filtering before injecting retrieved data into prompts.

## 13. Hands-on Lab: From Auto-Init to Flyway

**Goal:** build a working development database for JDBC Chat Memory and a repeatable schema creation workflow for new environments.

1. Create a demo app with `spring-ai-starter-model-chat-memory-repository-jdbc`, the H2 driver, and `application-local.yml` using `initialize-schema: embedded`. Run a `ChatMemory.add/get` smoke test with a UUID conversation ID; confirm the `SPRING_AI_CHAT_MEMORY` table exists.
2. Switch to a dedicated PostgreSQL lab. Set `initialize-schema: always` and provide connection details via environment variables; verify schema creation on the fresh database.
3. Extract the vendor `schema-postgresql.sql` script **matching your exact Spring AI version** and place it in `db/migration/V1__create_chat_memory_schema.sql`. Enable Flyway and switch to `initialize-schema: never`; use a **brand-new empty lab database** to prove Flyway creates the schema itself.
4. Add two conversation turns, read them back after a restart, and compare in-memory H2 against PostgreSQL. Check `sequence_id` ordering, application account read permissions, and window size.
5. Prepare a test database with a Spring AI 1.x schema, create the `sequence_id` migration per `Upgrade Notes`, and verify data before and after. Do not apply this migration to a DB that already has the column.
6. Try modifying an already-executed Flyway file to observe the checksum error, then restore the original file and add a new migration instead. Never use `clean` to "fix errors" on a database containing data you need to keep.
7. (Extension) Try Session Memory 2.1 using its starter and the `AI_SESSION`, `AI_SESSION_INDEX`, and `AI_SESSION_EVENT` schema on a separate lab database; verify that Session does not automatically read the legacy Chat Memory table.

**Expected outcome:** successfully demonstrate `embedded`, `always`, and `never` modes; apply Flyway on a fresh database; verify ordered readback; recognize the `sequence_id` migration; and clearly explain schema ownership boundaries between Spring AI's initializer and migration tools.

## References

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `JdbcChatMemoryRepository`, `initialize-schema` properties, schemas, dialects, and tool message persistence limits.
- [Spring AI 2.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): `sequence_id` column change and migration guidance from 1.x schemas.
- [Spring AI 2.1 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): starter, `AI_SESSION*` tables, vendor scripts, and event log consistency.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, Advisors, and active view.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/reference/howto/data-initialization.html): SQL init, JPA interaction, and migration tools.
- [Spring Boot — Flyway](https://docs.spring.io/spring-boot/reference/howto/data-initialization.html#howto.data-initialization.migration-tool.flyway): integrating Flyway into the database initialization lifecycle.
- [Flyway — Versioned Migrations](https://documentation.red-gate.com/fd/versioned-migrations-184127470.html): naming and managing migrations by version.
