# Losing History After Restarting or Switching Application Replicas

> **Chapter:** Troubleshooting  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — learning conversational context management in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and `ChatClient`-integrated Advisors; storing/retrieving messages, window limits, using Vector Store for semantic memory, privacy protection, cost control, and consistency.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **actual stored data loss** from **reading the wrong conversation** or **history trimmed from the active window**.
2. Explain why `InMemoryChatMemoryRepository` works within a single JVM process yet does not survive restarts or share across multiple replicas.
3. Inspect the actual `ChatMemoryRepository`/`SessionRepository` used at runtime when Spring Boot auto-configuration, custom `@Bean`s, and multiple profiles coexist.
4. Verify a stable, unique, server-issued `conversationId` or `sessionId` that is **authorization-checked** before passing it to an Advisor.
5. Configure `JdbcChatMemoryRepository` with PostgreSQL or another shared store so data survives restarts, pod moves, and multi-replica deployments.
6. Identify datasource, schema, migration, transaction, TTL, startup init, and Spring AI version-change bugs.
7. Understand `MessageWindowChatMemory.maxMessages`, tool-message persistence limits, and the difference between prompt memory and a full transcript.
8. Analyze migrations from legacy Chat Memory to Session Memory 2.1+: the new JDBC repository **does not read legacy memory tables** unless data is migrated.
9. Design tests for instance restarts, replica switching, repository readback, network loss, retries, and concurrent writes using synthetic data.
10. Build a recovery/response runbook that never leaks chat content in logs or accidentally wipes healthy stores.

**Key principle:** “The bot forgot our earlier conversation” is a **symptom**, not proof that the database lost data. Answer three questions in order: **where was it written?** → **did the read use the right key and store?** → **which data is permitted in the memory window?**

**Version scope:** Primary examples target the Spring AI Chat Memory API 1.x–2.0.x. Starting in Spring AI 2.1.0, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are deprecated and scheduled for removal in 3.0; Spring AI recommends Session Memory. Session examples are shown separately and **starter names, tables, and properties are not interchangeable** with Chat Memory. Check your resolved dependencies and docs for your active release branch.

---

## 2. Describing the Bug Through Three Easily Confused Scenarios

### 2.1. Scenario A — Single JVM, Forgets After Restart

~~~text
10:00 - Instance A starts up.
10:01 - user: "I am using PostgreSQL for the next example."
10:02 - user: "What is my database?"
        bot: "PostgreSQL."

10:05 - Restart instance A.
10:06 - user sends another turn with the EXACT SAME conversationId.
        bot: "You haven't told me your database yet."
~~~

Most likely cause if no other repository was configured: Spring AI is using `InMemoryChatMemoryRepository`, so data lived inside the previous process's Java map. Still, **verify the runtime bean and storage target**, because the app could also have connected to a fresh H2 in-memory database or a different datasource after restart.

### 2.2. Scenario B — Two Replicas, Remembers Randomly

~~~text
request #1 -> Pod A -> InMemory repository A -> writes history.
request #2 -> Pod A -> still remembers.
request #3 -> Pod B -> InMemory repository B -> sees none of A's history.
request #4 -> Pod A -> remembers A's history again.
~~~

Users think it is “random” because the load balancer rotates instances. A `@Singleton` `ChatMemory` bean per pod **does not** mean pods share one heap. Sticky sessions can hide the bug temporarily, yet scaling, rolling deployments, or a crashed pod immediately exposes it again.

### 2.3. Scenario C — JDBC Still Holds Rows, Yet Still “Forgets”

~~~text
First request: conversationId = "conv-7f9e"
  -> JDBC stores 4 messages.

Request after restart:
  conversationId = "conv-a318" (app just generated a new ID)
  -> JDBC lookup returns empty.

Database:
  conv-7f9e still holds 4 messages.
~~~

This is **reading the wrong key**, not data loss. Similarly, `tenantId`, schema, datasource URL, profile, or ACL denial may differ. Never wipe or reinitialize the database before finding the root cause.

### 2.4. Symptom Classification Table

| Observed behavior | First hypothesis | Evidence to gather |
| --- | --- | --- |
| Lost only after restart | RAM repo, H2 in-memory, changed DB/volume | Repository class, JDBC URL, readback by same ID |
| Lost only when routed to pod B | Per-process memory, mismatched backend/scope | Pod identity, backend endpoint, count for a synthetic key |
| Uses a new ID after restart | Non-persistent ID, changed web session/cookie | Public ID → internal key mapping before/after |
| DB has rows, model doesn't remember | Wrong key, wrong schema, window, Advisor not run | Query by exact ID, bean wiring, prompt message count |
| Older turns gone, newer turns intact | Window eviction/compaction/TTL | `maxMessages`, TTL, active view, event log |
| Assistant missing while UserMessage remains | Write error/cancel, policy rejection, split commits | Readback and per-write status |
| Tool calls absent in JDBC Chat Memory | Legacy repo does not persist those tool message types | Message type, Session event log if needed |
| Lost right after version upgrade | Config/migration/schema/API differences | Resolved dependency tree, migration history, old/new tables |
| User sees another user's history | Shared key or auth bug — security incident | Restrict access immediately, audit keys & ACLs, no raw logs |

---

## 3. Data Map: Where Data Is Written vs. Where It Is Read

### 3.1. Legacy Chat Memory Has Two Responsibility Layers

~~~mermaid
flowchart TD
    U["User sends question + conversationId"] --> API["API authenticates, checks permissions"]
    API --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> G["ChatMemory.get(conversationId)"]
    G --> M["MessageWindowChatMemory"]
    M --> R{"Actual ChatMemoryRepository bean"}
    R --> RAM["InMemoryChatMemoryRepository (per-JVM heap)"]
    R --> JDBC["JdbcChatMemoryRepository (DB)"]
    R --> OTHER["Redis/Cassandra/MongoDB/Neo4j..."]
    A --> L["ChatModel generates reply"]
    L --> W["ChatMemory.add(conversationId, messages)"]
    W --> M
~~~

- `ChatMemory` manages the **conversational context** seen by the model, including window trimming per policy.
- `ChatMemoryRepository` is the underlying store `ChatMemory` uses to persist and read messages.
- `MessageChatMemoryAdvisor` wires memory loading/saving into `ChatClient`.
- `ChatClient` and `ChatModel` **do not remember conversations on their own** across requests.

`MessageWindowChatMemory` is a windowed memory implementation; it **does not mean** RAM-only storage. It can use an in-memory or JDBC repository depending on how beans are wired. Saying “we already use MessageWindowChatMemory” is **not enough** to know whether history is durable.

### 3.2. Questions per Layer

| Layer | What to verify | What never to assume |
| --- | --- | --- |
| HTTP/API | Received right public conversation ID? Actor authorized? | Existing cookie implies old ID still exists |
| ChatClient | Is a Memory Advisor actually registered? | `ChatClient.builder` adds memory automatically |
| Advisor | Is `ChatMemory.CONVERSATION_ID` passed on that turn? | All requests share an ID if frontend omits it |
| ChatMemory | What are `maxMessages` and eviction rules? | Messages outside the window were wiped from all stores |
| Repository | Which bean class, datasource, and table schema? | Adding a JDBC starter guarantees runtime uses JDBC |
| Infrastructure | Which pod/DB/volume/Redis endpoint? | Same env var name across replicas implies same real DB |
| LLM | Did the prompt contain valid history? | Model “remembers” means persisted; “forgets” means empty DB |

### 3.3. Do Not Equate Memory With a Full Transcript

A product often serves **two distinct purposes**:

- *Conversation context*: a few recent turns for coherent follow-ups.
- *Chat transcript*: every message for UI display, audit, export, or support.

`MessageWindowChatMemory` caps retained messages and evicts older turns from the window. If the UI needs a learner's entire semester history, maintain a dedicated transcript store or appropriate Session event log. Using a windowed memory table as a permanent archive can cause “lost history” even when the repository works as designed.

---

## 4. Number One Cause: In-Memory Repository

### 4.1. An Easy-to-Miss Default

Per the Spring AI reference, if no other repository is configured, Spring Boot can auto-configure:

~~~java
ChatMemoryRepository repository =
        new InMemoryChatMemoryRepository();
~~~

It uses a `ConcurrentHashMap` inside **one JVM**. Characteristics:

| Property | InMemoryChatMemoryRepository |
| --- | --- |
| Survives restart | No |
| Shared across JVMs/pods | No |
| Intended use | Demos, unit tests, local development |
| Automatic durable snapshots/backups | No |
| Adding replicas fixes it | No—usually exposes the bug faster |
| Sticky load balancing fully fixes it | No |

Do not hunt for “when data got deleted” in the DB, because with this option **no JDBC write ever happened**. Restarting wipes the old Java objects.

### 4.2. Misleading Configuration Example

~~~java
@Bean
ChatMemory chatMemory() {
    // Does not inject the JDBC chatMemoryRepository.
    return MessageWindowChatMemory.builder()
            .maxMessages(20)
            .build();
}
~~~

If the builder is not given a durable repository, it defaults to an in-memory repository per that version's behavior. Adding a JDBC dependency in `pom.xml` **does not fix** a manually built bean like this.

Under Boot auto-configuration, defining a custom `@Bean ChatMemoryRepository` can also disable JDBC repository auto-configuration. Inspect which bean is selected at runtime rather than counting dependencies.

### 4.3. How to Verify Without Logging Messages

Inspect the `ChatMemoryRepository` bean class, bean count, active profiles, and initialized datasource. Log only **allowed class names and static config identifiers**; never log `Message.getText()`, raw `conversationId`, or `repository.findConversationIds()`.

A simple probe: write a synthetic `UserMessage` under a test key and read it back **on the same instance**. If that succeeds before restart, fails after restart, and the runtime repository is in-memory, the cause is confirmed without touching production data.

---

## 5. Wrong conversationId: Data Exists, Lookup Returns Empty

`ChatMemory.get(conversationId)` reads **only the exact key passed in**. If each request generates a new ID, the JDBC repository still holds data yet the model receives no history.

Frequent causes:

- Controller calls `UUID.randomUUID()` per **message** instead of per new conversation.
- Frontend stores the ID only in JavaScript memory; reloading drops the ID.
- ID derives from an HTTP session/cookie and changes on re-login, restart, domain change, or expiry.
- First request uses the public conversation ID while the next uses an internal key, or a tenant prefix changes.
- Streaming and blocking endpoints derive keys with two different rules.
- The user's session actually changed or permissions were revoked: the app intentionally withholds the old key.

~~~java
// WRONG: creates a brand-new conversation on every call.
String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                UUID.randomUUID().toString()
        ))
        .call()
        .content();
~~~

Better design:

~~~text
POST /conversations
  -> authenticate actor and tenant
  -> generate publicConversationId + internalMemoryKey
  -> persist mapping durably (owner, tenant, status)

POST /conversations/{publicConversationId}/messages
  -> check WRITE permission
  -> look up internalMemoryKey
  -> pass key into ChatMemory.CONVERSATION_ID
~~~

`conversationId` is a partition key, **not proof of ownership**. A fixed `"default"` ID for everyone leaks history; a random ID does not substitute for authorization either.

### 5.1. Pre/Post-Restart Key Comparison Checklist

1. Did the public conversation ID stay intact?
2. Does the server mint the ID when creating a conversation or on every message?
3. Does the tenant/owner mapping still exist?
4. Do two replicas resolve the same internal key?
5. Are repository class, schema, and datasource identical?
6. If the DB has rows under the old key, why did the request use a new key?
7. Does any fallback silently “create a new conversation” when SELECT fails or permission is denied?

Never log raw user history or IDs to debug. Use **synthetic conversations**, count metrics, or authorized audits.

---

## 6. JDBC Chat Memory: Configuring Durable Persistence

### 6.1. Starter for the Legacy Chat Memory API

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
~~~

Add the matching JDBC driver/DataSource at runtime; verify the active `ChatMemoryRepository` bean is `JdbcChatMemoryRepository`, not overridden by an `InMemoryChatMemoryRepository` `@Bean`.

### 6.2. YAML Configuration

~~~yaml
# application-local.yml: fresh test database.
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/learning}
    username: ${DB_USER:learning_app}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
~~~

`spring.ai.chat.memory.repository.jdbc.initialize-schema` accepts `embedded` (default), `always`, and `never`. Default `embedded` runs scripts only on embedded DBs and **does not** create PostgreSQL tables automatically. `always` fits fresh local/dev DBs. In production, use versioned migrations (Flyway/Liquibase) so tables are ready first:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

Never flip `always` on to “heal” a live production database without reviewing migrations. Never put real passwords in YAML or logs.

### 6.3. ChatClient With the Configured Repository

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
class MemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repo) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repo)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

This snippet relies on Boot auto-configuring the JDBC `ChatMemoryRepository` bean. Ensure no custom `new InMemoryChatMemoryRepository()` bean exists in the application context, and check `@Qualifier`/`@Primary` if multiple repository beans exist.

### 6.4. Passing the Authorized Internal Key

~~~java
// accessService is an application service verifying owner/tenant/WRITE.
String memoryKey = accessService.requireMemoryKeyForWrite(
        authenticatedActor, publicConversationId
);

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, memoryKey
        ))
        .call()
        .content();
~~~

Do not call `UUID.randomUUID()` inside every `answer()` call or store a user's key in a mutable singleton field. Built-in Memory Advisors in Spring AI 1.0.8+/2.x require an explicit ID; there is no `DEFAULT_CONVERSATION_ID`.

### 6.5. Measuring Readback Instead of Asking the Model

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

List<Message> before =
        repository.findByConversationId(testMemoryKey);

// Restart JVM with the SAME datasource, creating a fresh repository instance.

List<Message> after =
        repository.findByConversationId(testMemoryKey);
~~~

If committed and neither deleted nor evicted, valid messages must appear in `after`. If `before` is already empty, check whether `add/saveAll` was called and whether the transaction committed.

~~~sql
-- Read-only SQL on verified DB with bound test key.
SELECT COUNT(*) AS stored_messages
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = :boundTestMemoryKey;
~~~

Check database name, schema/`search_path`, and connection permissions. Never run `DROP`, `TRUNCATE`, or export raw content to diagnose root cause. In PostgreSQL, unquoted identifiers fold to lowercase.

### 6.6. 1.x Schema Differs From 2.0+

Starting in 2.0, `JdbcChatMemoryRepository` adds a `sequence_id` column governing message order; `timestamp` records creation time. Upgrading from 1.x requires proper migration/backfill—never drop the table to “fix” the schema. Read [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html), test on a synthetic copy, and prepare a rollback plan.

---

## 7. Docker, H2, and Kubernetes: JDBC Is Not Automatically Durable

### 7.1. Comparing Database URLs

~~~text
jdbc:h2:mem:learning
  -> in-process RAM database; wiped on restart.

jdbc:h2:file:/path/learning
  -> file-based DB; durable only if path/volume persists.

jdbc:postgresql://db-service:5432/learning
  -> stored in PostgreSQL; verify PostgreSQL has durable volumes,
     the right database/schema, and backups.
~~~

An H2 `file` database written inside an ephemeral container filesystem is lost when the pod/container is replaced. Even PostgreSQL is not durable if its data directory sits on non-persistent storage. And even with an external database server, dev/test and prod may point to different databases.

### 7.2. Diagram of Replicas Sharing One Backend

~~~mermaid
flowchart TD
    LB["Load balancer"] --> A["Pod A"]
    LB --> B["Pod B"]
    A -.-> RAMA["InMemory A: separate heap"]
    B -.-> RAMB["InMemory B: separate heap"]
    A --> P[("Shared durable PostgreSQL")]
    B --> P
~~~

Only paths connected to the **same durable backend and namespace** share history. Sticky sessions can make tests appear to “always remember” when requests land on pod A, but fail on restarts, autoscaling, rolling deployments, and node failures.

### 7.3. Configuration Variables to Compare Across Pods

- `SPRING_PROFILES_ACTIVE`: is one replica running the `test` profile with H2?
- `DB_URL`: same hostname yet different DB name, port, cluster, or service?
- Secrets/config maps: rolled out uniformly across pods?
- Database `search_path`/schema or read/write permissions differing?
- Are JDBC starter/chat memory library versions identical?
- Does one replica define a custom in-memory bean while another does not?
- Are diagnostic reads hitting a lagging read replica?
- With Redis: are host, database/index, key prefix, and TTL consistent?
- Does one replica actively call `clear` or run its own cleanup policy?

**Do not** log the full `Environment` or a `DataSource` containing passwords. Export an allowlisted metadata report (repo class, build version, logical DB alias, schema name, secret-free config checksum) via an admin channel.

### 7.4. Readiness Does Not Prove the Repository Can Write

An application can pass startup yet still fail because:

1. Tables were never created due to `initialize-schema=embedded` on PostgreSQL.
2. The DB role has `SELECT` but lacks `INSERT/DELETE`.
3. Connection pool exhausts or times out only under load.
4. Transaction rolls back after an exception swallowed in an Advisor/service.
5. Schema version mismatches; SQL fails on access.
6. Memory repo reads from a different endpoint than where it wrote.

To verify durability, run a **write/read probe on an authorized synthetic test conversation** after commit; never rely solely on `/actuator/health` or “HTTP 200”.

---

## 8. Checking Actual Beans and Auto-Configuration

### 8.1. Having the Dependency Is Not Enough

Spring AI auto-configures `InMemoryChatMemoryRepository` when no other repository exists. Conversely, if an application defines its own `ChatMemoryRepository`, the JDBC starter's auto-configuration condition may skip creating the bean you expect.

An easily overlooked example:

~~~java
@Configuration
class DemoMemoryConfig {
    @Bean
    ChatMemoryRepository demoRepository() {
        return new InMemoryChatMemoryRepository();
    }
}
~~~

Even with the JDBC dependency present, injecting `demoRepository` still loses history on restart. Inspect `@Bean`/`@Primary`/`@Qualifier` annotations and Boot's condition evaluation report instead of guessing at datasource files.

### 8.2. Testing the Repository Type Without Printing Content

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertInstanceOf;

@SpringBootTest
class RepositoryWiringTest {

    @Autowired
    ChatMemoryRepository repository;

    @Test
    void productionProfileUsesDurableRepository() {
        assertInstanceOf(JdbcChatMemoryRepository.class, repository);
    }
}
~~~

**Check the package in the Javadoc of your resolved version** before compiling: Spring AI reorganized modules across branches, so `JdbcChatMemoryRepository`'s FQN may differ from what an IDE guesses. This test is a **pattern template**, not a replacement for DB read/write tests, and do not assume `@SpringBootTest` under a dev profile represents production.

To test independently of package names, inspect `repository.getClass()` (mind proxies) or the bean definition / auto-config report. Only expose class names in controlled admin diagnostics, never message contents.

### 8.3. Verifying ChatClient Configuration

`ChatClient` uses `MessageChatMemoryAdvisor` **only when registered**. Calling a client without the Advisor still answers normally while neither loading nor saving history.

Example of two distinct beans:

~~~java
@Bean
ChatClient normalClient(ChatModel model) {
    return ChatClient.builder(model).build(); // No memory.
}

@Bean
ChatClient rememberedClient(ChatModel model, ChatMemory memory) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
}
~~~

If a controller injected `rememberedClient` before restart and injected `normalClient` after deployment, users see the bot forget even though the DB still has messages. Check service wiring, qualifiers, and actual request paths—never assume every `ChatClient` has memory automatically.

### 8.4. Checking Direct ChatModel Call Paths

`ChatModel.call(...)` is stateless. If code switches from `ChatClient` to `ChatModel` directly without manually loading `chatMemory.get(id)` into the prompt and saving replies via `chatMemory.add(id, ...)`, calls will not remember. This is an **integration path bug**, not a database bug.

A test should distinguish both paths using a fake ChatModel and repository assertions. Never “fix” it by sending full history from the frontend, which breaks access control, token cost, and consistency.

---

## 9. Memory Window, History Deletion, and TTL

### 9.1. Eviction Can Be Expected Behavior

`MessageWindowChatMemory.maxMessages(10)` maintains a window of at most 10 messages (20 by default in current docs). When exceeded, older messages are evicted per window rules; `SystemMessage`s are preserved per implementation. Current versions also **evict on turn boundaries** so an answer is never retained without its corresponding question.

~~~text
Turn 1: User says "My name is An."
...
Turn 15: User asks "Do you still remember my name?"

MessageWindowChatMemory(maxMessages=10):
  Turn 1 may already have left the window.
  JDBC DB is still working, request has the right ID.
  Model no longer sees the name.
~~~

This is not necessarily “lost after restart”; a restart may simply have coincided with window shift or compaction. Read the memory policy and data **at the authoritative store**, rather than inferring from model answers.

### 9.2. Do Not Treat the Window as a Full Transcript

With legacy Chat Memory, the repository may store only the window written back by `MessageWindowChatMemory`; evicted messages **are not kept by default in this repository**. If the product needs every historical message, use a dedicated transcript/event log with proper retention and permissions.

In Session Memory 2.1+, the event log retains session events while the *active view* can be shorter due to compaction. Reading the active view does not prove old events were deleted; see section 10.

### 9.3. Distinguishing TTL From Window Size

`maxMessages` caps message count, **not** TTL. With a Redis memory configured with `time-to-live` or a database retention job, keys can expire between requests:

~~~text
10:00: saves conversation-A, TTL 24h.
10:10: history still present.
Next day: key expired, repo returns empty.
~~~

This is policy-driven expiration, not a pod switch. Check:

- Where is TTL enabled: Redis repository, app table, session, DB job, cache?
- Is TTL counted from creation or refreshed on write?
- Does Redis have proper persistence (RDB/AOF or managed durability), eviction policy, and memory headroom?
- Are prefix, DB index, and access permissions identical across replicas?

**Note:** Redis Stack Chat Memory can use TTL, which does not mean Redis survives restarts if Redis persistence itself is unconfigured. A transient Redis cache can be “shared across pods” and still wipe data when Redis restarts.

### 9.4. An Explicit Deletion Task May Be the Real Cause

Check these paths:

- `chatMemory.clear(conversationId)`.
- `repository.deleteByConversationId(conversationId)`.
- Retention or account-closure cleanup jobs.
- User-facing conversation delete APIs.
- Test fixtures sharing a database and cleaning up records.
- Deployment scripts or migrations accidentally running `TRUNCATE`/drop table.
- Vector Store cleanup unrelated directly to JDBC, causing semantic recall to “forget”.

A valid deletion must check permissions and record audit metadata. Never disable retention or restore intentionally deleted data just because someone reported “the bot forgot”.

---

## 10. Spring AI 2.1+: Session Memory and “Lost” Data During Migration

### 10.1. Two Storage Systems Do Not Share Tables

Starting in Spring AI 2.1, `ChatMemory` and `MessageChatMemoryAdvisor` are deprecated; `SessionService` and Session Advisors are the recommended path. Session Memory records history as an **append-only event log** with an active view, rather than a single message window per conversation ID.

| Legacy Chat Memory API | New Session API |
| --- | --- |
| `ChatMemoryRepository` | `SessionRepository` |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` |
| `SPRING_AI_CHAT_MEMORY` | `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` |
| `MessageChatMemoryAdvisor` | `SessionMemoryAdvisor`/`SessionTurnAdvisor` via `SessionAdvisors` |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(id)` |
| `ChatMemory.get(id)` | `SessionService.getActiveMessages(id)` |
| `ChatMemory.clear(id)` | `SessionService.delete(id)`, per policy |

**There is no automatic data migration** from `SPRING_AI_CHAT_MEMORY` to `AI_SESSION_EVENT` just from swapping dependencies. After deploy, the session service reads empty new tables and the bot “forgets”, even though all legacy Chat Memory rows remain intact.

### 10.2. JDBC Session Starter and Configuration

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
~~~

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    session:
      repository:
        jdbc:
          # Production: migrations manage tables; do not auto-run schema init.
          initialize-schema: never
~~~

On a fresh dev PostgreSQL database, `initialize-schema=always` may be used per docs; default is `embedded`. The Session property name **differs** from Chat Memory: `spring.ai.session.repository.jdbc.initialize-schema`. Setting `spring.ai.chat.memory.repository.jdbc.initialize-schema` by mistake does not configure JDBC Session.

### 10.3. ChatClient With SessionAdvisors

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

@Bean
ChatClient sessionChatClient(
        ChatModel model,
        SessionService sessionService
) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    SessionAdvisors.builder(sessionService).build()
            )
            .build();
}
~~~

~~~java
// sessionKey is server-authorized and durably mapped.
String answer = sessionChatClient.prompt()
        .user("Continue from the previous question.")
        .advisors(SessionAdvisors.session(sessionKey))
        .call()
        .content();
~~~

`SessionService` may create a non-existent session within the `SessionAdvisors` integration path, so passing a brand-new session ID after restart can silently create an **empty** session without throwing an error. Therefore, inspect the public ID → session ID mapping and the `AI_SESSION` table before concluding old data was lost.

### 10.4. Active View Differs From Full Event Log

~~~text
AI_SESSION_EVENT:
  User 1, Assistant 1, User 2, Assistant 2, ...
  [Compaction event] ...
  User 18, Assistant 18

Active view:
  only a few recent turns or necessary summary.
~~~

`SessionService.getActiveMessages(id)` returns the active view per policy; it does not dump the full event log. Compaction **does not delete older events** from the log, so if a user asks about an older detail absent from the active view, the bot can appear to “forget” even though the session is durably stored.

When diagnosing, compare:

1. Does the session still exist?
2. Does the full event log still hold events, checked via an authorized admin tool?
3. How many messages are in the active view?
4. Did compaction/window/summarization drop the antecedent fact?
5. Did session TTL / `expires_at` expire?

**Never dump the full event log into the prompt just to mask the symptom.** Design a provenance-backed, token-bounded recall policy, reading only with authorization.

### 10.5. Data-Preserving Migration Requires a Plan

If migrating from legacy Chat Memory:

- Back up legacy tables and owner/conversation ID mappings.
- Decide whether you need only recent context or full transcripts.
- Read legacy messages scoped by owner/tenant; account for message types the legacy store may have omitted.
- Create new session events in **valid order and roles**, preserving provenance/timestamps where supported by the API.
- Verify readback via `SessionService` and the active view.
- Track migration progress with idempotency and rollback.
- Never drop legacy tables before verifying data transfer, retention rules, and access controls.

---

## 11. First-15-Minute Diagnostic Runbook

The timeframe in the title indicates **priority order of action**, not a guarantee an incident resolves within a fixed clock.

### 11.1. Evidence-Based Decision Tree

~~~mermaid
flowchart TD
    A["User reports bot forgot after restart/replica"] --> B["Verify user authorization + public conversation ID"]
    B --> C{"Is runtime repo InMemory?"}
    C -->|Yes| D["Cause: per-process RAM only; move to durable store"]
    C -->|No| E{"Same internal key and same datasource/schema?"}
    E -->|No| F["Fix mapping/config/profile; do not delete data"]
    E -->|Yes| G{"Does repository readback have committed messages?"}
    G -->|No| H["Check writes, transactions, TTL, DELETE, migration"]
    G -->|Yes| I{"Does Memory Advisor/Session active view include them?"}
    I -->|No| J["Check wiring, window, compaction, tool types"]
    I -->|Yes| K["Check prompt, token budget, query/response behavior"]
~~~

### 11.2. Low-Data Evidence Table

| Evidence | Where to collect | Do not collect |
| --- | --- | --- |
| Build/profile, replica identity | Audited deployment metadata | Full env vars containing secrets |
| Runtime repository implementation | Bean metadata / authorized Actuator | Raw messages |
| DataSource alias/schema | Allowlisted DB metadata | Passwords, full JDBC URLs with credentials |
| Consistent public ID → internal key | Authorized mapping service/fixture | List of all user IDs |
| Read/write outcome counts | Metrics + test repository ID | Full SQL bind values or prompts |
| Post-restart message count | Repository test readback | Any other customer's content |
| Memory window / Session active view count | Authorized Memory/Session service | Full event log at DEBUG |
| Error class / correlation ID | Filtered structured logs | Exceptions containing request payloads |

### 11.3. Safe Order of Actions

1. **Preserve current state.** Pause automated migrations, resets, or cleanups that could delete more data while root cause is unknown. Avoid restarting instances unnecessarily if data still lives only in RAM and needs policy-compliant export.
2. **Bound the scope.** Is it one conversation, one user, one pod, or all users after a release?
3. **Verify permissions.** Never use another user's internal key in debug tools, and never leak content into logs.
4. **Check runtime repo.** In-memory, JDBC, Session JDBC, Redis...? Is the expected bean active?
5. **Check keys.** Compare ID mappings across two requests/instances via tests or authorized audits.
6. **Check backend.** Same host/schema, expected rows and version? Did writes commit?
7. **Check active memory.** Window, TTL, compaction, and role/tool messages.
8. **Test on a fixture.** Write/read a synthetic marker in a dedicated test conversation before/after restart.
9. **Controlled recovery.** If data was wiped, restore only from valid backups per policy; never fabricate history.
10. **Add regression tests.** Separate persistence tests, authorization tests, and answer-quality tests.

### 11.4. Criteria to Declare the Incident Resolved

Never close an incident just because the chatbot answered correctly **once**. Acceptance criteria:

- Runtime uses the intended store.
- A test conversation keeps the same key across restarts and replica switches.
- Commit/readback verified against the real backend.
- Memory/Session active view receives the expected data per policy.
- Zero cross-tenant reads/writes; retention and deletion rules honored.
- Metrics/alerts suffice to catch recurrence.
- Regression results and root cause recorded without private content.

---

## 12. Uncommitted Writes, Cancellation, and Retries

### 12.1. “Received an Answer” Does Not Prove “Persisted”

~~~text
User sends question -> ChatModel answers -> UI displays text
                                         -> JDBC AssistantMessage write fails
Next turn -> repository holds only UserMessage or is empty.
~~~

During streaming, the user can receive chunks before aggregation callbacks or the final memory write completes. If the client cancels mid-stream, `onComplete` may never fire; depending on Advisor/Session policy, the final assistant message is not persisted.

**Never treat a model response as proof of persistence.** Check write status, exceptions, and post-commit readback.

### 12.2. Causes of Write Failure

| Cause | Symptom | How to verify |
| --- | --- | --- |
| DB role missing INSERT/DELETE | SQL permission denied | Check DB role in test env; do not over-privilege blindly |
| Mismatched column/schema version | SQL column not found / constraint error | Compare migrations, build version, DDL |
| `conversation_id` longer than schema limit | Truncation / SQL data exception | Inspect actual DDL and internal key length |
| Transaction rollback-only | Response generated yet DB did not commit | Transaction/DB readback and error metrics |
| Retry runs multiple rounds | Duplicated/misordered turns | Request/turn ID, idempotency |
| Connection pool exhausted | Timeouts or errors under load | HikariCP/DB metrics, pool settings |
| Writes to DB A, reads from DB B | Data missing despite successful insert | Compare configs, hosts, replication lag/schema |
| Policy filter blocks content | Message intentionally dropped/rejected | Policy outcomes without raw content |
| Client cancels while streaming | Partial answer not saved as complete message | Reactor terminal signal, memory readback |

### 12.3. Legacy JDBC Chat Memory Does Not Persist All Tool Messages

Per current documentation, `JdbcChatMemoryRepository` **does not support persisting tool-call messages**: assistant messages containing tool calls and `ToolResponseMessage`s can be filtered out during `saveAll` and absent on `findByConversationId`. If “the bot forgot last turn's tool output”, distinguish **unsupported message types** from database loss.

If the app needs full tool-workflow replay, consider Session Memory JDBC in 2.1+ and test the event log. Never alter legacy chat-memory table schemas manually and assume typed tool events are supported if the repository implementation still filters them out.

### 12.4. Concurrent Writes Can Cause Lost Updates

By contract, `ChatMemoryRepository.saveAll(id, messages)` **replaces the entire list** for that conversation. With `MessageWindowChatMemory`, an `add` reads history, merges messages, and writes back the window. Two concurrent requests on the same conversation can both read snapshot H and write divergent versions, causing a lost update.

~~~text
Request A reads H
Request B reads H
Request A writes H + A
Request B writes H + B
Final result may be missing A.
~~~

This is a concurrency issue, not a restart issue. If strict turn ordering is needed, enforce a per-conversation queue/lock, optimistic versioning, or Session event append contracts; never hold a DB transaction open across a long model call.

---

## 13. Observability: Sufficient Evidence Without Exposing Content

| Suggested metric | Meaning | Never log |
| --- | --- | --- |
| `memory_read_total` | Read count by backend/outcome | Raw conversation ID, email |
| `memory_read_message_count` | Messages read after windowing | Message text |
| `memory_write_total` | Write success or failure | Prompts / SQL bind values |
| `memory_read_latency_ms` | Repository read latency | User ID in metric labels |
| `memory_miss_total` | Empty lookup for a valid key | Raw conversation UUIDs |
| `session_compaction_total` | Active view shortened | Full event log |
| `memory_write_conflict_total` | Race / version conflicts | Raw transaction payloads |
| `memory_access_denied_total` | Authorization denials | Content of unauthorized resources |

A sufficient diagnostic log line with a fixture looks like:

~~~text
event=memory.read
backend=jdbc
outcome=empty
replica=pod-B
schemaVersion=2
messageCount=0
traceId=server-generated-id
content=omitted
~~~

`SimpleLoggerAdvisor` logs requests/responses at DEBUG, and its default formatter can emit raw history/RAG/tool payloads. Enable it only in authorized environments with an allowlisting formatter; keep Spring AI Observability prompt/completion content logging off unless legitimately needed. **Never** dump `repository.findConversationIds()` or `ChatMemory.get(id)` verbatim into logs.

### 13.1. Separate Two Checks

- **Persistence test:** Write a synthetic marker, verify commit/readback in the repository after a JVM restart.
- **Behavior test:** Send a follow-up via `ChatClient`, verify the Advisor injects history into the prompt per policy.

Testing behavior alone may pass via general LLM reasoning rather than memory. Testing persistence alone may miss a `ChatClient` lacking the Advisor. Both are required.

---

## 14. Unit Tests Demonstrating In-Memory Limits

### 14.1. Two Wrappers in One JVM Can See the Same Repository

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class InMemoryLifetimeTest {

    @Test
    void sharedObjectOnlyProvesWithinProcessVisibility() {
        ChatMemoryRepository sameObject =
                new InMemoryChatMemoryRepository();

        ChatMemory memoryA = MessageWindowChatMemory.builder()
                .chatMemoryRepository(sameObject)
                .build();

        ChatMemory memoryB = MessageWindowChatMemory.builder()
                .chatMemoryRepository(sameObject)
                .build();

        String id = "fixture-memory-01";
        memoryA.add(id, new UserMessage("DEMO_CONTEXT_42"));

        assertEquals("DEMO_CONTEXT_42",
                memoryB.get(id).get(0).getText());
    }

    @Test
    void newInMemoryRepositoryIsEmpty() {
        String id = "fixture-memory-02";

        ChatMemory before = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .build();
        before.add(id, new UserMessage("DEMO_CONTEXT_42"));

        // This is a new object, NOT a real JVM restart.
        ChatMemory after = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .build();

        assertEquals(0, after.get(id).size());
    }
}
~~~

The first test proves two wrappers **share the same repository object** in one JVM; it does **not** prove two JVMs share data. The second simulates a fresh object and illustrates why `InMemoryChatMemoryRepository` is non-durable; it does not replace real post-restart testing.

### 14.2. Spring Boot Repository Type Smoke Test

~~~java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class RuntimeMemoryRepositoryTest {

    @Autowired
    ChatMemoryRepository repository;

    @Test
    void expectedJdbcBeanIsSelected() {
        assertInstanceOf(
                JdbcChatMemoryRepository.class,
                repository
        );
    }
}
~~~

Run with the exact Spring profile and dependencies of the deployment being verified. Proxies or qualifiers may require different verification. Checking class type does not prove database URL, transaction commit, or survival across restarts.

### 14.3. Testing Internal Memory Key Issuance

The service layer must guarantee:

~~~text
resolve(user-A, conversation-X) call 1 -> key K
resolve(user-A, conversation-X) call 2 -> key K
resolve(user-B, conversation-X)        -> denied per ACL
resolve(user-A, conversation-Y)        -> key different from K
~~~

This is a unit/integration test of `ConversationAccessService`, independent of `ChatModel`. If the ID changes across requests for the same conversation, fix the mapping layer before touching JDBC.

---

## 15. Integration Testing: Two-Process Restarts and Replica Switching

### 15.1. A Durability Test Must Create a New Lifecycle

~~~mermaid
sequenceDiagram
    participant T as Test orchestrator
    participant A as App process A
    participant D as Test PostgreSQL
    participant B as App process B
    T->>A: Start (same test DB)
    T->>A: Write marker under key K
    A->>D: Commit K's messages
    T->>A: Readback succeeds
    A->>D: SELECT by K
    D-->>T: Marker present
    T->>A: Stop JVM A
    T->>B: Start JVM B with same DB/key K
    B->>D: SELECT by K
    D-->>B: Same marker as before
    B-->>T: Readback PASS
~~~

To prove persistence, **never** retain the old `ChatMemoryRepository` bean across the test's two “restarts”: that only proves a RAM object survived.

### 15.2. Testcontainers or Dedicated Test Database

Standard flow:

1. Start a test PostgreSQL instance (e.g., Testcontainers), never production DB.
2. Run versioned schema migrations.
3. Start app A, confirm `JdbcChatMemoryRepository` and datasource configuration.
4. Using an authorized synthetic conversation key, write two or three messages.
5. Read back the **repository**, verifying roles, order, and marker after commit.
6. Shut down JVM A completely while **keeping PostgreSQL running**.
7. Start JVM B with the same datasource/schema and conversation key.
8. Read back from repository B, verifying earlier data.
9. Send a follow-up via `ChatClient` B, confirming the Advisor loads history.
10. Intentionally test a wrong DB profile or wrong key; the test must catch it and FAIL.
11. Clean up only the authorized test fixture without resetting shared tables.

Testing a **database restart** is a separate test: PostgreSQL storage needs durable volumes, backups, and explicit post-restart verification.

### 15.3. Read-After-Commit Across Two Running Replicas

~~~text
App A: add(UserMessage("DEMO_A")) to key K.
App B: get(K) after commit -> sees DEMO_A.

App B: add(UserMessage("DEMO_B")) to key K.
App A: get(K) -> sees data per active policy.
~~~

Only after sequential tests pass should you test two concurrent writes to expose lost updates. A durable JDBC repository does not automatically serialize two requests on the same conversation. Set clear expectations for `MessageWindowChatMemory` eviction, conflicts, and retries.

### 15.4. Testing Backend Disconnection

Simulate an unreachable PostgreSQL instance:

- The app should report a write failure rather than claiming data saved when `saveAll` fails.
- Never silently fall back to in-memory when durability is required.
- Retries must be idempotent, avoiding duplicate writes or reordering.
- Keep secrets and full payloads out of exception logs.
- Once connectivity recovers, verify post-commit readback rather than relying on stale HTTP statuses.

### 15.5. Avoid Uncontrolled Random Requests

A multi-user load test can accidentally cross permission boundaries, collide on IDs, or delete fixtures. Use synthetic actors/tenants with explicit resource mappings, track event IDs for cleanup, tag test namespaces, and isolate test DBs. Never share one hard-coded default ID across parallel tests.

---

## 16. Remediation and Recovery Runbook by Root Cause

### 16.1. When the Root Cause Is InMemory

- Switch configuration to a shared durable repository per requirements.
- Run the process A → B test against the same DB.
- If the old JVM is **still running** and policy allows, consider exporting needed messages via an authorized admin service before stopping it.
- If the JVM already terminated with no backup/snapshot, do not promise recovery of RAM-only content.
- Do not expect adding a JDBC dependency to automatically migrate in-heap map entries.
- If the product needs full transcripts, build a separate transcript store rather than relying solely on the window.

### 16.2. When Data Is Still in the DB

Check **before restoring**:

1. Right database/schema/cluster?
2. Same internal memory key before and after restart?
3. Was the conversation revoked or marked deleted?
4. Is the runtime Memory Advisor using the right bean?
5. Did `maxMessages`, TTL, or compaction remove messages per policy?
6. Did writes commit, or did a transaction roll back?

If the bug is a wrong key, fixing the mapping/ID issuer can bring history back **without touching stored data**. Restoring from an older backup prematurely can overwrite newer messages.

### 16.3. When Upgrading From Chat Memory to Session Memory

Keep a backup of the legacy store, decide which history needs migration, and execute a migration verifying owner/tenant, roles, timestamps, order, and tool-event support. Test readback via `SessionService` and the active view. Never blindly copy SQL rows between `SPRING_AI_CHAT_MEMORY` and `AI_SESSION_EVENT` as if both schemas shared identical semantics.

### 16.4. When Data Was Intentionally Deleted

Never restore from backup because someone reported “the bot forgot” if the conversation was legitimately deleted. Respect retention, privacy, tombstones, and all derived stores (transcripts, Session event log, Vector Store, summaries, caches). Distinguish storage outages from **correct honoring of a deletion request**.

### 16.5. Mitigation While Fixing

You can temporarily degrade “continuous chat” or signal memory-unavailable when the backend is down rather than pretending persistence works. Never adopt sticky sessions as the sole fix for data loss, and never silently fall back to in-memory without alerting, as that makes user state unpredictable.

---

## 17. Multi-Cause Diagnostic Matrix

| Test scenario | Observed error | Valid conclusion | Action needed |
| --- | --- | --- | --- |
| In-memory, single JVM restart | Marker gone after restart | Heap is ephemeral | Shared durable repository |
| In-memory, pod switch | A sees it, B doesn't | Two separate heaps | Shared DB/Redis/Session backend |
| JDBC, changing ID | DB holds rows under old ID | Wrong mapping/key, not necessarily data loss | Stabilize ID and verify permissions |
| JDBC, wrong schema | Schema A has rows, app reads B | Wrong datasource/`search_path` | Align config/migrations |
| PostgreSQL tables uninitialized | SQL table-not-found error | Default `embedded` skips PG DDL | Proper migrations (or dev init) |
| Spring AI 1.x → 2.0 upgrade | Missing `sequence_id` error | Schema out of date | Backfill migration; do not drop table |
| Chat Memory → Session 2.1 upgrade | Legacy table has rows, new session empty | Data not migrated to new tables | Event-model migration |
| H2 `mem` | Restart drops messages | Embedded DB dies with process | External DB and durable storage |
| H2 `file` inside pod | New pod loses file | Local container filesystem is ephemeral | Persistent volume or external backend |
| Shared Redis with TTL | Keys vanish on expiry | Expiration policy | Review TTL/retention; do not assume crash |
| Redis restart loses data | Depends on RDB/AOF/managed config | Backend durability unmet | Configure/verify persistence & backups |
| Small `MessageWindowChatMemory` | Remembers only recent turns | Policy eviction | Tune window/summary/recall |
| Short Session active view | Event log still holds history | Compaction, not log loss | Inspect active view and recall |
| Assistant reply unsaved | UI shows text, repo lacks it | Write callback/transaction/error failed | Verify commit/readback & stream terminal |
| Tool messages absent in JDBC Chat Memory | Tool message types missing | Legacy API limit; data may exist elsewhere | Session Memory / structured event log |
| Two writes on one conversation | One turn overwritten | Replace-all race or policy | Queue / optimistic versioning |
| API lacks Memory Advisor | Model replies, history unsaved | Wiring/integration bug | Attach Advisor or manual memory |
| Valid key without permission | Denied / no history read | Correct security behavior | Never bypass ACLs to “recover” |

**Never apply one root cause to every symptom.** Require at least a committed readback test and key/backend verification before moving on to prompt/model inspection.

---

## 18. Guided Hands-On Exercises

### Exercise A — Reproduce Restart Loss With InMemory

1. Build `MessageWindowChatMemory` with `InMemoryChatMemoryRepository`.
2. Write a synthetic `UserMessage` under key `fixture-A`.
3. Read it back in the same JVM and verify the marker.
4. Create a **new** repository and verify it is empty.
5. Explain why step 4 only simulates—not tests—a two-JVM restart.
6. Propose an integration test with app processes A/B and a durable backend.

**Pass when:** You clearly distinguish RAM lifecycle from durable storage.

### Exercise B — Fix Conversation ID Generation

1. Build a faulty service generating a fresh UUID on every chat call.
2. Send two messages with the same public conversation ID.
3. Inspect the internal key chosen in a test fixture.
4. Fix it so the mapping key is minted on conversation creation and persisted durably.
5. Resend both messages and verify the same key is used.
6. Add a test confirming actor B cannot read A's conversation.

**Pass when:** No new ID is generated per message, no shared default ID is used across users, and ACLs are enforced.

### Exercise C — Configure PostgreSQL Chat Memory

1. Provision an isolated test PostgreSQL instance with the version-matched schema.
2. Add `spring-ai-starter-model-chat-memory-repository-jdbc` and the driver.
3. Configure datasource and schema initialization appropriate for the environment.
4. Assert runtime `ChatMemoryRepository` is JDBC.
5. Write synthetic User/Assistant messages and verify readback.
6. Stop the JVM and launch a new instance against the same DB.
7. Read back using the same key and check roles and ordering.

**Pass when:** History survives a **real JVM lifecycle**.

### Exercise D — Replica Switching With Kubernetes or Two Processes

1. Start A and B against the same database.
2. Write from A, read from B after commit.
3. Write next from B, read from A.
4. Intentionally point B at a different DB/schema to verify your test catches the mismatch.
5. Restore matching config and re-run.
6. Run two concurrent writes and explain why a concurrency policy is needed.

**Pass when:** No reliance on sticky sessions, no key mixing, and verified cross-instance readback.

### Exercise E — Diagnose Window vs. TTL

1. Set `maxMessages(6)` and send multiple short turns.
2. Compare total turns sent against messages remaining in the window.
3. Simulate Redis/Session TTL in a test environment.
4. Distinguish eviction, expiration, and explicit deletion.
5. Never describe evicted messages as “wiped from every store”.

**Pass when:** Policy behavior is cleanly separated from storage failures.

### Exercise F — Migrating From Chat Memory to Session Memory

1. Populate synthetic data in `SPRING_AI_CHAT_MEMORY`.
2. Switch the test app to `spring-ai-starter-model-session-jdbc`.
3. Confirm `AI_SESSION`/`AI_SESSION_EVENT` are separate tables.
4. Plan migrating authorized messages into the event log preserving roles and order.
5. Test session and active view without blindly copying raw rows.
6. Write tenant-isolation and restart-durability tests.

**Pass when:** You never assume swapping starters reads legacy Chat Memory tables automatically.

### Exercise G — Streaming Failures and Write Errors

1. Use a fake streaming model emitting two chunks and then cancelling or erroring.
2. Measure terminal signals, memory write outcomes, and readback.
3. Force a DB failure right at save time; never catch and fake success.
4. Test safe retries with a request ID.
5. Check transcript/Session policy for partial responses.

**Pass when:** UI-displayed text is clearly distinguished from a committed `AssistantMessage`.

---

## 19. Misconceptions to Avoid

**“Using MessageWindowChatMemory means we have persistence.”** No. Durability depends on its backing repository.

**“Adding the JDBC starter to Maven means we're using JDBC.”** Not guaranteed. Auto-configuration, custom beans, and the runtime DataSource decide.

**“H2 is a SQL database so it cannot lose data on restart.”** H2 `mem` lives in-process; H2 `file` depends on durable storage.

**“Add more replicas to make history more reliable.”** With per-process repositories, more replicas expose the bug more often.

**“Sticky sessions completely solve it.”** No. They fail whenever instances are replaced or traffic routes to another pod.

**“The bot forgot, so the table must be empty.”** It could be wrong key, windowing, TTL, wrong bean, missing Advisor, or model ignoring context.

**“A SQL query shows rows, so the user may read them.”** No. Admin diagnostics must respect ACLs and never reuse someone else's internal key.

**“An HTTP 200 proves memory persisted.”** No. Post-model writes or streaming callbacks can still fail.

**“Upgrading Spring AI automatically migrates memory data.”** No. Session 2.1 and legacy Chat Memory use different tables and contracts.

**“Compaction deletes the Session event log.”** No. It updates the active view without deleting recorded events.

**“MessageWindowChatMemory keeps the full tool workflow.”** No. Legacy JDBC repositories restrict typed tool messages.

**“Shared Redis is always durable.”** Redis requires proper TTL, eviction, and persistence/managed durability configuration.

**“Quickly fix it with DROP/CREATE table.”** That can destroy healthy data; use backups, migrations, and clear root cause first.

---

## 20. Operations and Acceptance Checklist

- [ ] Distinguished “DB lost data”, “wrong key lookup”, and “absent from active view”.
- [ ] Runtime `ChatMemoryRepository` or `SessionRepository` bean matches the intended backend.
- [ ] `InMemoryChatMemoryRepository` is not used where persistence is required.
- [ ] No custom in-memory bean accidentally overrides JDBC auto-configuration.
- [ ] `ChatClient` has a Memory/Session Advisor on every path needing history.
- [ ] Each conversation gets a stable ID at creation with a durably persisted mapping.
- [ ] Every ID passes owner/tenant/permission checks before read/write.
- [ ] No shared global default ID or per-message UUID generation.
- [ ] All replicas point to the intended shared backend/schema/namespace.
- [ ] DB infrastructure has durable storage, backups, and tested restores.
- [ ] Database schema matches version; 1.x → 2.0 migrations include `sequence_id`.
- [ ] JDBC schema init does not replace production migrations.
- [ ] Verified post-commit readback on a synthetic key before restart.
- [ ] Verified readback across **two independent JVMs/replicas**.
- [ ] Tested DB failure/timeout without faking “saved” status.
- [ ] Window size, turn eviction, TTL, and Session compaction/active view are well understood.
- [ ] Separate transcript store exists outside `MessageWindowChatMemory` if full transcripts are required.
- [ ] Session Memory JDBC uses the right tables and legacy migration is verified.
- [ ] Tool messages are persisted in an appropriate store if business auditing needs them.
- [ ] Concurrent writes/retries are guarded by versioning/idempotency/queues where required.
- [ ] Backend read/write outcome metrics exist without logging raw messages.
- [ ] Logs and traces leak no secrets, prompts, or unauthorized conversation keys.
- [ ] Deletion/tombstone/retention workflows are never bypassed because someone reported “bot forgot”.
- [ ] Runbook and regression tests executed after dependency or deployment changes.

## 21. Self-Assessment Questions

1. Why can `InMemoryChatMemoryRepository` run fine all day and lose everything upon one JVM restart?
2. Do two `ChatMemory` instances sharing one in-memory repository object prove cross-pod sharing?
3. Why can a new conversation ID after restart make the bot forget even when the DB still holds messages?
4. Does `MessageWindowChatMemory` default to JDBC persistence?
5. Which beans/configs should you check when the JDBC starter is present yet runtime still uses in-memory?
6. Does `spring.ai.chat.memory.repository.jdbc.initialize-schema=embedded` create PostgreSQL tables automatically?
7. Why should production manage schemas via Flyway/Liquibase rather than setting `always` casually?
8. Do `SPRING_AI_CHAT_MEMORY` and `AI_SESSION_EVENT` belong to the same repository?
9. Why can upgrading Spring AI from 1.x to 2.0 cause a missing `sequence_id` column error?
10. Why does switching to Session Advisors not automatically load all legacy Chat Memory history?
11. How do H2 `mem` and H2 `file` differ in durability?
12. Why can an H2 file inside an ephemeral container still be lost when a pod is replaced?
13. Are sticky sessions a persistence solution when scaling to multiple replicas?
14. What should be compared across two pods before declaring the JDBC repository broken?
15. Why does `maxMessages(10)` not mean the database forgets—or must remember—every historical turn?
16. Does Session compaction delete old events from the full event log?
17. How does TTL differ from message count limits and explicit deletion?
18. When an `AssistantMessage` with tool calls fails to reappear in legacy JDBC Chat Memory, what should you check?
19. Why does a successful HTTP response not guarantee the memory write committed?
20. Why does seeing SQL rows under a conversation ID not give a debugger permission to read that user's content?
21. How can `ChatMemoryRepository.saveAll` cause lost updates when two requests on one conversation run concurrently?
22. Which two test checks must be separated to prove both repository durability and that `ChatClient` uses history?
23. Which components' lifecycles must a valid restart integration test separate?
24. If a user legitimately requested conversation deletion, should you restore from backup just because someone reported “the bot forgot”?
25. When debugging “remembers intermittently” on Kubernetes, what is the lowest-risk, highest-signal first check?

**Answer hints:** (1) `ConcurrentHashMap` lives on the process heap; (2) no; (3) wrong key lookup; (4) no, depends on repository; (5) `ChatMemoryRepository` bean, `ChatMemory` builder, `ChatClient` Advisor, datasource/profile; (6) no; (7) versioned, data-safe migrations; (8) no; (9) new schema needs backfill; (10) different tables and event model; (11) `mem` dies with process, `file` depends on underlying storage; (12) non-persistent volume; (13) no; (14) backend, schema, keys, build/config; (15) window eviction; (16) no; (17) expiration time vs. message count vs. intentional removal; (18) legacy repo tool-message persistence limits; (19) write can fail/cancel; (20) separate ACLs; (21) replace-all from divergent snapshots; (22) repository readback and ChatClient Advisor verification; (23) independent JVMs A/B while keeping the DB alive across app restarts; (24) no, respect deletion policy; (25) check runtime repository implementation and backend/key using an authorized fixture.

---

## 22. Official References

Consult documentation matching the exact Spring AI / Spring Boot versions resolved in your project build:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): default in-memory repository, `MessageWindowChatMemory`, JDBC/Redis repositories, required conversation IDs, tool-message limitations, and Session migration.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring `MessageChatMemoryAdvisor` and passing per-request conversation IDs.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor ordering in the chain, call/stream behavior, and observability.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): `sequence_id` column, JDBC Chat Memory migration, and default conversation ID changes.
- [Spring AI — JDBC Chat Memory Repository Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/repository/jdbc/JdbcChatMemoryRepository.html): `findByConversationId`, `saveAll`, `deleteByConversationId`, and repository contract.
- [Spring AI — ChatMemoryRepository Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `saveAll` replaces a conversation's messages.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, append-only events, in-memory vs. JDBC, active view, and compaction.
- [Spring AI — Session JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): JDBC starter, `AI_SESSION`/`AI_SESSION_INDEX`/`AI_SESSION_EVENT`, schema initialization, and indexed attributes.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, session ID, tool rounds, and active view.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics and traces for ChatClient/Advisor/model/Vector Store.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property precedence, profiles, and environment variables.
- [Spring Boot — SQL Database Initialization](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html): schema initialization and Flyway/Liquibase.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): running integration tests against independent lifecycle-managed backends.

### Key Takeaway

**Losing history after a restart or replica switch must be diagnosed across all three layers: storage backend, conversation key, and the context actually sent in the prompt.** `InMemoryChatMemoryRepository` does not survive restarts or share across JVMs; JDBC/Session repositories are durable only when datasource, schema, storage, and ID mappings are right. Conversely, a database with intact rows can still look like “forgetting” due to wrong keys, missing Advisors, window eviction, TTL, compaction, tool-message limits, or uncommitted writes. Verify with **post-commit readback and two-lifecycle app tests** rather than guessing from model replies, and always enforce authorization and data-deletion policies.
