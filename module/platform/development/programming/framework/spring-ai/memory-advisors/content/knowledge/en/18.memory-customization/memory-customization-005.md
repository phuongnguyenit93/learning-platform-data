# Adding TTL and Data Cleanup via Application Logic or Storage Backends

A chatbot can accumulate thousands of conversations inside a **ChatMemoryRepository**. If data grows unchecked without an expiration policy, the application may incur higher storage, backup, and processing costs than planned. More importantly, messages intended solely for short-term context can linger far longer than necessary. **TTL (Time To Live)** and **cleanup jobs** bound storage lifecycles, yet they must be engineered so active conversations are never purged prematurely, user permissions never bleed across tenants, and deleted data is never accidentally resurrected.

This lesson belongs to the **Memory Customization** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module teaches managing conversational context with **ChatMemory**, **ChatMemoryRepository**, and **Advisors** attached to **ChatClient**; practicing window limits, combining semantic memory with a **Vector Store**, and controlling privacy, cost, and consistency. Here specifically, we add TTL in two ways: **application-managed expiration metadata with scheduled cleanup**, or **native database TTL support**, combining both when full cross-store deletion policies are required.

> **Principle:** `MessageWindowChatMemory.maxMessages(...)` is not TTL. Bounding the message count in prompts **does not prove** expired records in repositories, indexes, logs, backups, or Vector Stores have been deleted.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **TTL**, **message window**, **retention**, **token limits**, and **on-demand deletion**.
2. Choose between **fixed TTL**, **sliding activity-based TTL**, and **per-message TTL**.
3. Explain why the `ChatMemoryRepository` API does not provide a single universal TTL parameter across all backends.
4. Design a **conversation registry** with `expires_at`, `last_activity_at`, and deletion states, tied to user/tenant authorization.
5. Write a cleanup job using Spring `@Scheduled` and `ChatMemoryRepository.deleteByConversationId(...)`.
6. Use native backend TTLs such as Redis/MongoDB/Cassandra when supported by your Spring AI version and data store.
7. Handle **multi-instance deployments**, **retries**, **partial deletions**, **in-flight requests**, and **post-delete data resurrection**.
8. Test TTL behavior using a controllable `Clock` instead of relying on `Thread.sleep`.
9. Establish privacy policies, monitoring, alerts, and cascading deletion across secondary stores.

Prerequisites: Java, Spring Boot, `ChatClient`, `ChatMemory`, an in-memory/JDBC/NoSQL repository, and basic SQL or Redis.

## 2. How TTL Differs from Message Windows and Retention

| Concept | Mechanism | Example | What It Does Not Guarantee |
|---|---|---|---|
| **Message window** | Retains recent message count when building/maintaining history | `maxMessages(12)` | Does not purge long-term history copies automatically |
| **TTL** | Sets a lifetime limit on a record/key or conversation | Expires after 30 days of inactivity | Does not clean up all related systems automatically |
| **Retention policy** | Defines permitted storage duration and deletion rights | Retain 30 days, with approved exceptions | Does not execute deletion without implementation |
| **Prompt token budget** | Caps tokens sent into `ChatModel` | Trims prompt when threshold exceeded | Does not change record lifecycles in the DB |
| **On-demand deletion** | Authorized actor explicitly requests data removal | `DELETE` conversation | Does not automatically purge backups, logs, or Vector Stores |
| **Access lock upon expiry** | Blocks reads or writes past validity timestamp | `expires_at <= now` → reject | Does not guarantee physical records are already purged |

Suppose a conversation uses `maxMessages=12` with a 30-day retention policy. After many turns, `ChatMemory` supplies only a recent window of messages; however, **the backend, backups, or separate audit events** may still retain older data. Conversely, once a conversation expires, **access must be denied immediately per policy**, even if the physical cleanup job has not run yet.

### 2.1. Two Clocks to Track

Common designs maintain two timestamps:

- `last_activity_at`: the latest activity recognized by the system as refreshing the conversation.
- `expires_at`: the timestamp after which the conversation is **no longer permitted to be used**.

System clocks must use a consistent time source stored in UTC (`Instant`/`TIMESTAMPTZ`). Never compute TTL using browser timestamps, because client clocks are untrusted and vary across time zones.

## 3. Choosing Fixed TTL vs. Sliding TTL

### 3.1. Fixed TTL from Creation

A conversation created at `2026-11-01T00:00:00Z` with a 30-day TTL expires at `2026-12-01T00:00:00Z`, regardless of chat activity in between.

~~~text
created_at ------- 30 days -------- expires_at
    |       |     |                   |
 Created   Chat  Chat               Expired
~~~

**Pros:** predictable maximum lifetime that is simple to enforce. **Cons:** active users can be cut off abruptly at the deadline, so UX needs advance warnings or seamless creation of a fresh conversation.

### 3.2. Sliding TTL Based on Activity

With a **30-day idle TTL**, each valid activity shifts `expires_at` forward to the activity timestamp plus 30 days.

~~~text
Nov 01: Created            → expires_at = Dec 01
Nov 20: Valid message sent → expires_at = Dec 20
Dec 15: Valid message sent → expires_at = Jan 14
~~~

**Pros:** actively used conversations are not purged unexpectedly. **Cons:** continuous user activity can keep data alive longer than intended. When a hard retention cap is required, combine both:

~~~text
expires_at = min(
    last_activity_at + idle_ttl,
    created_at + max_lifetime
)
~~~

For instance, a 30-day idle TTL paired with a 180-day maximum lifetime extends active sessions while bounding total retention.

### 3.3. Per-Message TTL

Some backends assign TTL **per entry/message**. If U1/A1 were saved several days before U2/A2, older messages may expire earlier than newer ones. This differs from deleting **an entire conversation** based on `expires_at` in a registry.

**Do not assume** Redis/Cassandra/Mongo TTL automatically aligns with a conversation-level policy. If messages are stored across multiple keys or rows, expiration may occur piecemeal, leaving partial history.

### 3.4. Selection Matrix

| Need | Policy to Consider |
|---|---|
| Short support session valid only for the day | Short fixed session TTL |
| Study assistant users return to regularly | Sliding idle TTL + max lifetime |
| System with strict maximum data age | Fixed TTL or hard deadline |
| Message cache not requiring full history | Native per-key/per-message TTL |
| Requirement to delete an entire conversation together | Registry + per-conversation-ID cleanup |
| Mandatory compliance transcript/audit retention | Dedicated retention store, partitioning, and strict ACLs |

Never apply a single blanket TTL number to every dataset. **Chat history, RAG documents, approved facts, tool logs, and backups** may have distinct retention periods requiring explicit policies.

## 4. Two TTL Enforcement Approaches

~~~mermaid
flowchart TB
    A["Storage policy"] --> B{"Which mechanism is responsible?"}
    B --> C["Application manages expires_at"]
    B --> D["Database supports native TTL"]
    C --> E["Permissions + status registry"]
    E --> F["Scheduled reaper / background worker"]
    F --> G["ChatMemoryRepository.deleteByConversationId"]
    D --> H["Redis EXPIRE / Mongo TTL index / Cassandra TTL"]
    G --> I["Reconcile remaining data"]
    H --> I
~~~

| Approach | Advantage | Watch Out For |
|---|---|---|
| **Application-managed TTL** | Fixed/sliding policies; whole-conversation deletion; synced with owner/tenant and secondary stores | Needs registry, scheduler, retries, monitoring, and race control |
| **Native database TTL** | Automatic key/document/row expiration with fewer manual delete calls | Entry-level semantics vary by backend/version; ignores ACLs and secondary stores |
| **Hybrid approach** | Backend reaps raw entries; app enforces policy and cross-store cleanup | Must prevent clock skew, mismatched TTLs, and “registry exists while messages vanished” |

Across Spring AI, repositories expose different capabilities. **`ChatMemoryRepository` does not define a common `setTimeToLive(...)` method across all implementations**. Redis, Mongo, and Cassandra TTLs must be checked in **version-specific** documentation and configuration; JDBC typically relies on application-layer or database retention jobs.

## 5. Memory APIs to Use

Common `ChatMemory`/`ChatMemoryRepository` operations:

~~~java
// Legacy ChatMemory API, illustrative:
chatMemory.get(conversationId);
chatMemory.add(conversationId, messages);
chatMemory.clear(conversationId);

// ChatMemoryRepository API, illustrative:
repository.findConversationIds();
repository.findByConversationId(conversationId);
repository.saveAll(conversationId, messages);
repository.deleteByConversationId(conversationId);
~~~

**`deleteByConversationId`** is the hook for clearing **messages managed by that repository**. It **does not** delete application-owned conversation catalogs, media, `VectorStore` documents, audit logs, or external copies.

For policy-driven cleanup, **never rely on `findConversationIds()` as the sole source for discovering expired conversations**: that API returns only IDs without owner/tenant or universal expiration metadata, and some backends cap the returned IDs. Maintain a dedicated **conversation registry** with `expires_at` to drive cleanup decisions.

### 5.1. Spring AI Version Note

Per Spring AI documentation, starting in **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` are **deprecated** in favor of **Session Memory**, with legacy APIs slated for removal in 3.0.0. For new projects on 2.1+, evaluate Session Memory (`SessionService`/`SessionRepository`) and its corresponding session-deletion APIs instead of building long-term designs on legacy APIs.

The `ChatMemoryRepository.deleteByConversationId(...)` examples in this lesson apply to **applications using legacy `ChatMemory` on supported releases**. **The `expires_at` policies, race protections, and cross-store cleanup patterns are framework-agnostic** and remain valuable when migrating to Session Memory.

## 6. Designing a Conversation Registry with `expires_at`

To stay independent of how each `ChatMemoryRepository` persists records, manage lifecycle metadata separately. PostgreSQL example:

~~~sql
CREATE TABLE app_conversation (
    conversation_id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL,
    last_activity_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    deletion_started_at TIMESTAMPTZ,
    deletion_lease_until TIMESTAMPTZ,
    deletion_token VARCHAR(36),
    deletion_attempts INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT ck_conversation_state
        CHECK (state IN ('ACTIVE', 'DELETING', 'DELETED'))
);

CREATE INDEX idx_conversation_due
    ON app_conversation (expires_at, conversation_id)
    WHERE state = 'ACTIVE';

CREATE INDEX idx_conversation_retry
    ON app_conversation (deletion_lease_until, conversation_id)
    WHERE state = 'DELETING';

CREATE INDEX idx_conversation_owner
    ON app_conversation
        (tenant_id, owner_user_id, last_activity_at DESC);
~~~

The **`app_conversation`** table is **application-defined metadata**, not the default JDBC `ChatMemoryRepository` schema. Even when using Redis for messages, this registry can live in a relational database—forming a hybrid **message repository + lifecycle registry** design.

| Field | Meaning |
|---|---|
| `conversation_id` | Server-generated ID linked to the `ChatMemory` key |
| `tenant_id`, `owner_user_id` | Verified before reads, writes, and deletes |
| `state` | `ACTIVE` permits use; `DELETING` blocks activity; `DELETED` acts as tombstone |
| `created_at` | Anchor for computing maximum lifetime |
| `last_activity_at` | Timestamp of last policy-recognized activity |
| `expires_at` | Deadline after which all normal operations are rejected |
| `deletion_started_at` | Timestamp when cleanup began |
| `deletion_lease_until`, `deletion_token` | Coordinates retries across multiple workers |
| `deletion_attempts` | Tracks failed cleanup attempts |
| `deleted_at` | Timestamp when scoped cleanup finished |

**Tombstones** prevent deleted IDs from being reused or “resurrected.” Tombstone records themselves need retention rules; if metadata is eventually purged completely, enforce a policy ensuring old IDs can never be accepted as valid conversations again.

### 6.1. Key Invariants

1. `state != ACTIVE` → normal APIs must neither read nor write memory for that ID.
2. `expires_at <= now` → expired conversations must never be renewed.
3. Only **authenticated and authorized** activities may extend TTL.
4. User A's request must never extend user B's conversation even if A knows the conversation ID.
5. Cleanup requires safe retries and must prevent two workers from processing the same record simultaneously.
6. Any side effects of an in-flight AI turn must be accounted for when a conversation transitions to `DELETING`.

## 7. Creating and Extending TTL on Activity

We inject a **`Clock`** so time-dependent logic is testable. Configuration:

~~~java
import java.time.Clock;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetentionPolicyConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    Duration conversationIdleTtl() {
        return Duration.ofDays(30);
    }
}
~~~

In production systems, TTLs usually come from validated **application configuration** governed by a policy change process. Exposing a `Duration` bean keeps the example readable, not mandatory for every project.

### 7.1. Creating a New Conversation

~~~java
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ConversationLifetimeService {

    private final JdbcTemplate jdbc;
    private final Clock clock;
    private final Duration idleTtl;

    public ConversationLifetimeService(
            JdbcTemplate jdbc, Clock clock,
            Duration conversationIdleTtl) {
        this.jdbc = jdbc;
        this.clock = clock;
        this.idleTtl = conversationIdleTtl;
    }

    public String create(String tenantId, String ownerUserId) {
        Instant now = clock.instant();
        Instant expiry = now.plus(idleTtl);
        String id = UUID.randomUUID().toString();

        jdbc.update("""
                INSERT INTO app_conversation (
                    conversation_id, tenant_id, owner_user_id,
                    state, created_at, last_activity_at, expires_at
                ) VALUES (?, ?, ?, 'ACTIVE', ?, ?, ?)
                """,
                id, tenantId, ownerUserId,
                Timestamp.from(now), Timestamp.from(now),
                Timestamp.from(expiry));

        return id;
    }

    public void authorizeAndTouch(
            String tenantId, String ownerUserId,
            String conversationId) {

        Instant now = clock.instant();
        Instant newExpiry = now.plus(idleTtl);

        int updated = jdbc.update("""
                UPDATE app_conversation
                   SET last_activity_at = ?,
                       expires_at = ?
                 WHERE conversation_id = ?
                   AND tenant_id = ?
                   AND owner_user_id = ?
                   AND state = 'ACTIVE'
                   AND expires_at > ?
                """,
                Timestamp.from(now), Timestamp.from(newExpiry),
                conversationId, tenantId, ownerUserId,
                Timestamp.from(now));

        if (updated != 1) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Conversation not available");
        }
    }
}
~~~

**Intentional design choice:** `UPDATE ... WHERE state='ACTIVE' AND expires_at > now` combines **owner/tenant verification + expiry check + TTL renewal** into one atomic SQL statement, avoiding a race where the service reads a row and then renews a conversation that expired or was deleted in between.

**Identity source:** `tenantId` and `ownerUserId` must come from a server-verified principal. Controllers must never trust those fields from the HTTP request body. The example omits full validation, multi-tenant membership checks, and max lifetime caps; add those in production.

### 7.2. When to Renew

This example renews **when the server accepts a valid request**, rather than after `ChatModel` responds. That means a failed AI call can still shift the expiration deadline once accepted as activity.

An alternative policy renews only when a **turn completes**. That requires handling cancelled streams, retries, and long-running requests—never simply drop `touch` into `doOnComplete` while ignoring state changes in the meantime. Pick an explicit definition of activity and test consistently.

### 7.3. Preventing Concurrent Requests from Shrinking Expiration

`authorizeAndTouch` illustrates the core mechanism, yet if two concurrent requests arrive with slightly skewed clocks or varying TTLs, a late update could **shorten the deadline**. For monotonic sliding TTLs, consider SQL like:

~~~sql
UPDATE app_conversation
   SET last_activity_at = GREATEST(last_activity_at, :now),
       expires_at = GREATEST(expires_at, :new_expiry)
 WHERE conversation_id = :id
   AND tenant_id = :tenant_id
   AND owner_user_id = :owner_id
   AND state = 'ACTIVE'
   AND expires_at > :now;
~~~

When enforcing a hard max lifetime, wrap with `LEAST(..., created_at + max_lifetime)` or the computed hard deadline. Optionally use **database time** instead of per-instance clocks to avoid clock skew, ensuring configuration and tests align on the clock source.

## 8. Cleanup Job with Spring @Scheduled

A naive approach periodically queries expired conversations, marks them unusable, and calls `repository.deleteByConversationId(id)`. However, across **multiple instances**, simply running:

~~~java
// DO NOT use this naive pattern across multiple instances:
for (String id : findExpiredConversationIds()) {
    repository.deleteByConversationId(id);
}
~~~

risks two instances deleting the same ID simultaneously while an active user request writes new messages to that ID. A safer architecture uses **batch claiming**, **bounded leases**, **`DELETING` state**, and **idempotent retries**.

### 8.1. Why Claim Before Deleting?

~~~mermaid
sequenceDiagram
    participant A as Cleanup worker A
    participant B as Cleanup worker B
    participant D as Conversation Registry
    participant M as ChatMemoryRepository
    A->>D: Claim expired batch via SKIP LOCKED
    D-->>A: conversation-1, token-A
    B->>D: Claim another batch via SKIP LOCKED
    D-->>B: conversation-2, token-B
    A->>M: deleteByConversationId(conversation-1)
    M-->>A: Done
    A->>D: Mark DELETED if token-A is still valid
~~~

**Logical workflow:**

1. Select only **ACTIVE and expired** records, or **DELETING records whose previous lease expired** for retry.
2. In a single DB statement, claim a small batch via **`FOR UPDATE SKIP LOCKED`**, setting **`state='DELETING'`** and a new lease/token.
3. As soon as state leaves `ACTIVE`, new requests must be blocked before `ChatMemory` is invoked.
4. The worker calls `ChatMemoryRepository.deleteByConversationId(...)`.
5. On success, mark **`DELETED`** conditioned on the token still belonging to this worker.
6. If the worker crashes or the backend fails, the row remains `DELETING`; once the lease expires, another worker can reclaim it.

**Important:** the SQL below targets **PostgreSQL**. On MySQL, SQL Server, or other databases, adapt row-locking/claiming syntax accordingly. Never treat `SKIP LOCKED` as portable SQL across every JDBC dialect.

### 8.2. Building the Batch-Claim DAO

~~~java
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ConversationCleanupDao {

    private final JdbcTemplate jdbc;

    public ConversationCleanupDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<String> claimDue(
            Instant now, String token,
            Duration leaseDuration, int batchSize) {

        Instant leaseUntil = now.plus(leaseDuration);

        return jdbc.query("""
                UPDATE app_conversation AS c
                   SET state = 'DELETING',
                       deletion_started_at =
                           COALESCE(c.deletion_started_at, ?),
                       deletion_lease_until = ?,
                       deletion_token = ?,
                       deletion_attempts = c.deletion_attempts + 1
                  FROM (
                      SELECT conversation_id
                        FROM app_conversation
                       WHERE (state = 'ACTIVE' AND expires_at <= ?)
                          OR (state = 'DELETING'
                              AND deletion_lease_until <= ?)
                       ORDER BY expires_at, conversation_id
                       LIMIT ?
                       FOR UPDATE SKIP LOCKED
                  ) AS due
                 WHERE c.conversation_id = due.conversation_id
                RETURNING c.conversation_id
                """,
                (rs, rowNum) -> rs.getString("conversation_id"),
                Timestamp.from(now),
                Timestamp.from(leaseUntil),
                token,
                Timestamp.from(now),
                Timestamp.from(now),
                batchSize);
    }

    public int markDeleted(
            String conversationId, String token,
            Instant completedAt) {

        return jdbc.update("""
                UPDATE app_conversation
                   SET state = 'DELETED',
                       deleted_at = ?,
                       deletion_lease_until = NULL
                 WHERE conversation_id = ?
                   AND deletion_token = ?
                   AND state = 'DELETING'
                """,
                Timestamp.from(completedAt),
                conversationId, token);
    }
}
~~~

**Explanation:**

- `claimDue` uses a single **UPDATE ... RETURNING** statement to claim rows and retrieve IDs atomically. Each batch shares one token, sufficient to fence completion updates.
- `FOR UPDATE SKIP LOCKED` prevents multiple workers from claiming the same row simultaneously.
- `deletion_lease_until` allows reclaiming abandoned `DELETING` rows.
- `markDeleted` checks **`deletion_token`** so a worker whose lease expired cannot falsely mark completion on behalf of a new worker.
- The query excludes **`DELETED`**, so completed rows are not reprocessed.

**Limitation:** a lease shorter than actual execution time can allow two workers to invoke delete for the same ID. In production, enforce I/O timeouts, renew leases when needed, bound batch sizes, and verify **idempotency** of deletes on your chosen backend. This query solves cleanup work distribution; **it does not by itself solve in-flight AI requests**.

### 8.3. Scheduler Deleting Messages and Updating the Registry

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.List;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ExpiredConversationCleanupJob {

    private static final Logger log =
            LoggerFactory.getLogger(
                    ExpiredConversationCleanupJob.class);

    private final ConversationCleanupDao dao;
    private final ChatMemoryRepository repository;
    private final Clock clock;

    public ExpiredConversationCleanupJob(
            ConversationCleanupDao dao,
            ChatMemoryRepository repository,
            Clock clock) {
        this.dao = dao;
        this.repository = repository;
        this.clock = clock;
    }

    @Scheduled(
            fixedDelayString =
                    "${app.memory.cleanup.fixed-delay-ms:60000}")
    public void cleanup() {
        String token = UUID.randomUUID().toString();
        List<String> ids = dao.claimDue(
                clock.instant(), token,
                Duration.ofMinutes(3), 50);

        for (String id : ids) {
            try {
                repository.deleteByConversationId(id);

                int changed = dao.markDeleted(
                        id, token, clock.instant());

                if (changed != 1) {
                    log.warn("Cleanup claim changed before completion");
                }
            }
            catch (RuntimeException ex) {
                // Keep state=DELETING so it retries once the lease expires.
                log.warn("Conversation cleanup failed: type={}",
                        ex.getClass().getSimpleName());
            }
        }
    }
}
~~~

Enabling scheduling:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class MemorySchedulingConfiguration {
}
~~~

This example is an **implementation illustration**, not a production-complete data deletion subsystem. Large applications need job orchestration with metrics, retry budgets, dead-letter/quarantine queues, lease renewal, and recovery workflows.

### 8.4. Why Not Hold One Transaction Across All Cleanup Steps?

Deleting from Redis, a separate JDBC database, a `VectorStore`, or object storage can take noticeable time. Holding the registry transaction open across external I/O locks database rows too long and **still fails to make heterogeneous stores atomic together**.

Therefore:

1. **Claim** in a short transaction and commit so `state=DELETING` becomes visible.
2. **Clean each store** outside the registry transaction.
3. **Mark completion** in another short transaction checked by token/version.
4. If anything fails mid-way, retry idempotently.

Where compliance requires deletion across multiple stores, transition to **`DELETED`** only after all policy-mandated stores finish. In the Java snippet above, `DELETED` only reflects that **`ChatMemoryRepository` was handled**, saying nothing about `VectorStore` or backups.

## 9. Preventing Data Resurrection After Cleanup

This bug is even easier to overlook than duplicate cleanup jobs.

~~~mermaid
sequenceDiagram
    participant U as User request
    participant S as Chat service
    participant C as Cleanup
    participant M as ChatMemoryRepository
    U->>S: Start turn while conversation is ACTIVE
    S->>M: Read history
    C->>C: Transition state=DELETING
    C->>M: deleteByConversationId(id)
    M-->>C: Deleted
    S->>M: Save late AI response
    Note over M: Message may reappear!
~~~

**Checking authorization once before calling the model is not enough** to prevent a slow streaming response from writing messages back after cleanup deleted the conversation. This is a classic **time-of-check/time-of-use (TOCTOU)** flaw. Even on a single-instance deployment, a scheduled job and a streaming request run concurrently.

### 9.1. Locking Turns and Draining In-Flight Requests

An enforceable design:

1. When a request is accepted, register an **in-flight turn** in a business table, incrementing a counter or inserting an active `turn` row.
2. Before deleting, transition the conversation from `ACTIVE` to **`CLOSING/DELETING`** so **no new turns are accepted**.
3. Wait for already-started turns to finish, cancel cleanly, or exceed a policy deadline.
4. Ensure no write paths remain open for those turns.
5. Delete from the repository, `VectorStore`, and related stores.
6. Mark deletion complete.

**Important:** the schema in section 6 defines only `ACTIVE/DELETING/DELETED`. If you need a **`CLOSING`** state and an in-flight turns table, **extend the schema and protocol accordingly**; do not assume the scheduler example in section 8 already implements turn draining.

### 9.2. Guarding Directly at the Write Layer

For architectures requiring strict anti-resurrection guarantees, wrap `ChatMemory` with a **decorator** or custom repository layer that checks state/version **before every write**, synchronized with cleanup. A standalone check followed by a separate write still races; use a shared transaction where feasible or per-conversation locks/fencing.

When using built-in **`MessageChatMemoryAdvisor`**, verify all Advisor write paths—especially for **streaming, tool calling, and retries**. When writer freezing cannot be guaranteed, reject new requests, cancel/drain active turns, and only then begin physical deletion.

### 9.3. User-Initiated Manual Deletion

A `DELETE` issued by an authorized user or administrator must block access immediately rather than waiting for the next TTL sweep:

~~~text
DELETE /api/conversations/{id}
    |
    +-- authenticate and verify owner/DELETE permission
    +-- immediately transition conversation to DELETING/CLOSING
    +-- block new reads/writes
    +-- enqueue idempotent cleanup
    +-- return status per API contract
~~~

TTL expiration and explicit deletion can share **the same cleanup engine**, while differing in **triggers and SLAs**.

## 10. Storage-Provided Native TTL

Spring AI backends support different TTL mechanisms. When adopting native TTL, verify exact **artifacts, versions, and server capabilities**. Never infer feature support simply from a database brand name.

### 10.1. RedisChatMemoryRepository

Spring AI documentation describes `RedisChatMemoryRepository` using **Redis Stack 7.0+**, RedisJSON, and Redis Query Engine. With matching starter/dependencies and versions, you can configure:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            host: ${CHAT_REDIS_HOST:localhost}
            port: ${CHAT_REDIS_PORT:6379}
            key-prefix: ai-chat:
            index-name: ai-chat-index
            time-to-live: 30d
            initialize-schema: true
~~~

This uses the **2.0.1+ property prefix**. Spring AI 2.0.0 used `spring.ai.chat.memory.redis.*`; check upgrade notes so properties are not silently ignored. The snippet also omits Redis ACLs/TLS/secrets and illustrates memory TTL only, not a full production config.

`time-to-live: 30d` sets TTL on **chat memory entries** per the Redis repository's mechanism. It is not necessarily an atomic deadline across an entire conversation. Verify via integration tests:

- Which **keys** receive the TTL: individual message entries, conversation entries, or another key group?
- When appending/saving a message, **under what policy is TTL refreshed**?
- How are Redis index entries and metadata cleaned up after keys expire?
- Under concurrent requests, can some messages stay alive while others expire?
- How do Redis persistence, replication, and eviction affect behavior?

**Never rely on native TTL as proof of comprehensive deletion** when transcripts, semantic vectors, files, or backups also exist.

### 10.2. MongoChatMemoryRepository

**Version warning:** Spring AI **2.0** docs describe `spring.ai.chat.memory.repository.mongo.ttl` as **seconds**, whereas **2.1** docs describe it as a **`Duration`**, e.g. `30d`. In 2.1, TTL operates via a **TTL index** requiring `create-indices=true`. Example for **Spring AI 2.1**:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          mongo:
            create-indices: true
            ttl: 30d
~~~

In **2.0**, the equivalent might use `ttl: 2592000` (30 × 24 × 60 × 60 seconds), yet **never copy that bare number into 2.1 where the property binds as `Duration`**. When unset or left at the documented default **`0`**, messages generally do not expire automatically. MongoDB **TTL indexes** purge documents asynchronously via a background server monitor, so an expired document **does not vanish on the exact millisecond**. Docs also warn that changing TTL may trigger **rebuilding the TTL index**; evaluate the impact on large collections.

Never treat Mongo's chat memory TTL index as automatically synchronized with a PostgreSQL registry table. The registry must enforce its own deadline, and the two systems may diverge temporarily.

### 10.3. CassandraChatMemoryRepository

Cassandra supports per-write TTLs well suited for time-series message stores. Spring AI documents `CassandraChatMemoryRepository` as a backend capable of leveraging TTL and generally recommends finite retention suited to your use case.

In **Spring AI 2.1** documentation, `spring.ai.chat.memory.repository.cassandra.time-to-live` takes a **`Duration`**, such as `1095d`. When adopting it, verify **how the repository applies TTL via schema/write options in your exact version**, timestamp rules, and Cassandra **tombstone/compaction** behavior. Never copy Redis or Mongo properties onto Cassandra assuming identical semantics.

### 10.4. JdbcChatMemoryRepository

There is no universal TTL property equivalent to Redis that `JdbcChatMemoryRepository` natively provides. When the policy is **whole-conversation expiration**, an application `expires_at` registry plus scheduled cleanup via `deleteByConversationId` is clear and explicit.

If you want bulk SQL or partition-based purging for scale, base it on **supported schemas/dialects and controlled migrations**. Avoid ad hoc raw SQL deletes against partial Spring AI message tables that leave ordering or metadata inconsistent.

### 10.5. Backend Comparison Table

| Backend | Relevant TTL Form | Things to Verify |
|---|---|---|
| **InMemoryChatMemoryRepository** | Custom application-added TTL policy | Lost on restart; easy to leak without cleanup |
| **JdbcChatMemoryRepository** | App registry + scheduler / DB retention | Schema, transactions, batch deletion |
| **RedisChatMemoryRepository** | `time-to-live` property where supported | Redis Stack, per-key TTL, indexes, eviction |
| **MongoChatMemoryRepository** | `ttl` and TTL index | 2.0: seconds; 2.1: Duration + `create-indices`; monitor lag |
| **CassandraChatMemoryRepository** | Write-level TTL | Tombstones/compaction and how repo sets TTL |
| **New Session Memory** | `SessionService`/`SessionRepository` and backend specifics | Session delete API, event retention, avoiding accidental view wipes |

**A 30-day TTL does not mean every store expires at the exact same instant or in the same way.** Security enforcement must rely on **application-layer deadlines**, while physical deletion proceeds through backend-specific mechanisms.

## 11. Integrating with ChatClient and Memory Advisor

TTL only protects data if `ChatClient` calls **honor conversation state before reading/writing memory**. The example below shows standard Memory Advisor wiring:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetainedChatClientConfiguration {

    @Bean
    ChatClient retainedChatClient(
            ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

Service example using `ConversationLifetimeService` from section 7:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class RetainedConversationService {

    private final ConversationLifetimeService lifetime;
    private final ChatClient client;

    public RetainedConversationService(
            ConversationLifetimeService lifetime, ChatClient client) {
        this.lifetime = lifetime;
        this.client = client;
    }

    public String ask(
            String authorizedTenantId,
            String authorizedUserId,
            String conversationId,
            String text) {

        lifetime.authorizeAndTouch(
                authorizedTenantId, authorizedUserId,
                conversationId);

        return client.prompt()
                .user(text)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
~~~

**Remember:** `authorizedTenantId` and `authorizedUserId` are never trusted directly from HTTP request payloads. They must come from a principal authenticated by Spring Security or your application's identity layer.

This service **illustrates pre-call verification and renewal**. It does not by itself guard against cleanup running **while the model is executing**: to prevent message resurrection, combine turn/lease coordination with writer-closing guards from section 9.

### 11.1. Streaming Needs Its Own Lifecycle Policy

With `stream().content()`, the call typically returns a **`Flux`**; edge cases include:

- Request was authorized, yet the caller **never subscribed**.
- The stream reaches expiration mid-flight.
- The client disconnects and the stream is **cancelled**.
- Retries create a **new subscription**, invoking the Memory Advisor again.
- A cleanup worker claims the conversation before the stream finishes.

**Never assume a streaming turn finishes the same way as a blocking `call()`.** A stronger solution allocates a `turnId` record upfront with `RUNNING/COMPLETED/FAILED/CANCELLED` states, defines when a turn is eligible to extend TTL, and executes cleanup only after active writers finish.

### 11.2. Never Let the Advisor Establish Ownership

The ID passed to `ChatMemory.CONVERSATION_ID` is a **lookup key**, not proof of authorization. Whether using legacy `ChatMemory` or Session Memory, verify user access to the ID **before** any Memory Advisor fetches history. Keeping authorization/TTL logic outside prompts prevents the model from deciding who can keep or delete data.

## 12. Multi-Store Cleanup: Memory, Vectors, and Media

In an assistant using RAG and semantic memory, data resides in multiple places:

~~~mermaid
flowchart TB
    C["Expired conversation"] --> S["state=DELETING, block access"]
    S --> M["ChatMemoryRepository.deleteByConversationId"]
    S --> V["VectorStore: delete Documents by source"]
    S --> F["Media store: delete permitted objects"]
    S --> T["Transcript/event store: separate retention"]
    M --> R["Reconcile + record cleanup status"]
    V --> R
    F --> R
    T --> R
    R --> D["DELETED/tombstone once policy satisfied"]
~~~

**Never assume** `chatMemory.clear(id)` deletes:

1. Documents created from messages for **semantic memory**;
2. Knowledge indexed in a **RAG `VectorStore`**;
3. Attached images, audio, video, or PDF files;
4. Transcripts, tool events, application logs, and audit trails;
5. Snapshots/backups in databases or third-party systems.

If vector `Document`s carry `source_conversation_id` metadata, the app can query/delete them **only if the backend supports that filter and authorization rules permit**. Prefer storing an explicit **source → Document IDs mapping** at the business layer for exact deletion instead of searching by similarity and deleting “nearby” documents.

### 12.1. Coordinated Deletion Without Cross-Store Transactions

Example workflow:

~~~text
1. Transition state=DELETING, reject new chat requests.
2. Wait for or cleanly cancel incomplete AI turns.
3. Delete from ChatMemoryRepository by conversation ID.
4. Delete semantic-memory Document IDs belonging to that source.
5. Delete associated media objects if retention permits.
6. Record transcript/audit deletion status per policy.
7. Mark completion after reconciling all mandatory stores.
8. Trigger alerts/quarantine if repeated failures exceed threshold.
~~~

In most architectures, steps 3–6 do not share a single transaction. Therefore design **idempotent retries**, persist step progress, and run periodic reconciliation. If a step succeeds and the process crashes, the next run must resume cleanly without fatal errors or resurrecting deleted data.

### 12.2. Legal Holds and Retention Exceptions

Some domains require preserving data for a defined period due to legal or audit obligations. When an approved **legal hold** applies, the policy/registry must track explicit hold states and who can alter exceptions. Never silently disable TTL system-wide, and never use retention holds as an excuse to let ordinary users keep accessing closed conversations.

## 13. Monitoring Cleanup and Controlling Cost

A job can log “succeeded” while still leaving expired data behind. Monitor **backlog** and elapsed time from expiration to physical deletion.

| Metric | Interpretation | Anomaly Signal |
|---|---|---|
| `active_conversations` | Count of active conversations | Growing endlessly with no clear bound |
| `expired_active_count` | `ACTIVE` rows past `expires_at` | Steadily growing backlog |
| `deleting_count` | Blocked rows awaiting cleanup | Unusually high or not draining |
| `cleanup_claimed_total` | IDs claimed by workers | Job stalled or under-claiming |
| `cleanup_completed_total` | IDs reaching completed state | Persistently trailing claimed count |
| `cleanup_failed_total` | Cleanup errors by backend/type | Backend outage or misconfiguration |
| `cleanup_lag_seconds` | Lag from `expires_at` to `deleted_at` | Retention SLA breach |
| `cleanup_attempts` | Attempts per ID | Excessive retries or poison records |
| `orphan_memory_entries` | Messages exist while registry blocks access | Broken cleanup or resurrection |
| `vector_orphans` | Semantic memory documents lingering post-delete | Incomplete multi-store cleanup |

Configure **batch size**, **fixed delay**, **per-backend timeouts**, **retry/backoff**, **max attempts**, and alerting. Never run full-table scans during peak traffic across millions of conversations.

### 13.1. Why Index `expires_at`?

With a few hundred conversations, unindexed queries feel fast. With millions of rows, scanning the entire table every minute wastes resources. Indexing on `state` and `expires_at` locates due records quickly. Small batches plus `SKIP LOCKED` shrink lock hold times and enable parallel workers.

**Do not spin up too many workers** if the message backend has tight connection limits. Measure `ChatMemoryRepository`/`VectorStore` load before raising cleanup concurrency.

### 13.2. Logging Without Leaking History

Logs should record **job execution ID**, claimed/succeeded/failed counts, error categories, and latencies. Avoid logging raw conversation text, messages, or backend credentials. If correlation IDs are needed, use non-sensitive identifiers or policy-compliant hashes rather than dumping real owner IDs and full transcripts into error logs.

## 14. Testing TTL Without Waiting in Real Time

Expiration policies commonly fail on **boundary conditions**: exact equality with `expires_at`, time-zone transitions, leap days, midnight, or skewed clocks across instances. Test time logic via an injected `Clock`.

### 14.1. Pure Deadline Calculation Function

~~~java
import java.time.Duration;
import java.time.Instant;

public final class ConversationExpiryPolicy {

    private ConversationExpiryPolicy() {}

    public static Instant expiry(
            Instant createdAt, Instant lastActivityAt,
            Duration idleTtl, Duration maxLifetime) {

        if (idleTtl.isNegative() || idleTtl.isZero()
                || maxLifetime.isNegative()
                || maxLifetime.isZero()) {
            throw new IllegalArgumentException(
                    "TTL values must be positive");
        }

        Instant idleDeadline = lastActivityAt.plus(idleTtl);
        Instant hardDeadline = createdAt.plus(maxLifetime);

        return idleDeadline.isBefore(hardDeadline)
                ? idleDeadline : hardDeadline;
    }
}
~~~

This function is **pure**, touching neither the database nor `ChatModel`. In an implementation with max lifetime, call it when creating and renewing conversations; the SQL update in section 7 omitted the hard lifetime cap.

### 14.2. JUnit 5 Policy Tests

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class ConversationExpiryPolicyTest {

    @Test
    void idleActivityCannotExceedHardLifetime() {
        Instant created = Instant.parse(
                "2026-01-01T00:00:00Z");
        Instant lastActive = Instant.parse(
                "2026-05-29T00:00:00Z");

        Instant result = ConversationExpiryPolicy.expiry(
                created, lastActive,
                Duration.ofDays(30),
                Duration.ofDays(180));

        assertThat(result)
                .isEqualTo(created.plus(Duration.ofDays(180)));
    }

    @Test
    void inactivityExpiresEarlierThanHardLimit() {
        Instant created = Instant.parse(
                "2026-01-01T00:00:00Z");

        Instant result = ConversationExpiryPolicy.expiry(
                created, created.plus(Duration.ofDays(5)),
                Duration.ofDays(30),
                Duration.ofDays(180));

        assertThat(result)
                .isEqualTo(created.plus(Duration.ofDays(35)));
    }
}
~~~

**Note on `Duration.ofDays`:** each day here is strictly 24 hours. If business requirements specify “end of day in the organization's time zone,” use **`LocalDate`/`ZonedDateTime`** with proper daylight-saving rules instead of treating a 24-hour `Duration` as a calendar day.

### 14.3. Testing Services with a Fixed Clock

Instead of `Thread.sleep(30000)`, inject a controllable **`Clock`** or instantiate the service with **`Clock.fixed(...)`** in tests. Cover these cases:

- Request **just before** `expires_at` succeeds per policy.
- Request **exactly at** `expires_at` is rejected under `expires_at > now`.
- Requests past expiration cannot renew the conversation.
- User B and tenant B knowing A's ID are still rejected.
- Concurrent activity never moves `expires_at` backward.
- Once `DELETING`, `touch` cannot revert state to `ACTIVE`.

These tests mostly exercise the registry/test database, **not paid LLM APIs**.

### 14.4. Integration Tests for Cleanup

Using a PostgreSQL test container and a mock/test repository, test:

1. Seed three conversations: A active/unexpired, B expired, C `DELETING` with an expired lease.
2. Call `claimDue` and assert only B/C are claimed.
3. Run the job and verify `deleteByConversationId` receives only B/C.
4. Simulate B's delete succeeding while `markDeleted` fails; after lease expiry, re-run and verify retry.
5. Run two jobs on two threads/instances; verify an active lease/token protects claimed rows.
6. Simulate slow deletion exceeding lease duration; verify lease expiry, stale token rejection, and idempotency.
7. Have a mock `ChatModel` return a late reply after state becomes `DELETING`; verify **no message is written back** if anti-resurrection is guaranteed.

**Distinction:** the job example in section 8 only covers registry claiming/deleting. Test 7 requires adding the in-flight turn coordination from section 9 before it can PASS. Never mark a system safe simply because the cleanup job ran once.

### 14.5. Testing Native TTL

With Redis/Mongo/Cassandra, test against a **real TTL-enabled backend** rather than mocks alone:

- Verify properties bind correctly for your Spring AI version.
- Save messages and inspect entry TTLs or TTL indexes.
- Verify content is no longer accessible via the repository after expiry.
- Check whether other messages of the same conversation remain.
- Check whether appending/renewing resets TTL.
- Verify the application blocks access at `expires_at` even if backend purging lags.

With Mongo TTL indexes especially, never assert deletion happens at an exact millisecond; background purging has asynchronous lag. Use reasonable test timeouts and inspect backend state directly.

## 15. Common Errors and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Window is 12 messages yet DB keeps growing | Confused `MessageWindow` with TTL | Add retention/cleanup on repository and related stores |
| Expired conversation is still readable | Relied solely on physical reaper without checking `expires_at` | Block at API layer before Memory Advisor |
| Redis expires entries yet registry still lists conversation | Two stores have unaligned expiration rules | Sync UX/registry and purge metadata on expiry |
| Mongo has not deleted immediately after deadline | TTL monitor runs asynchronously | Block via authorization immediately; accept eventual physical deletion |
| Job runs twice across instances | Missing claim/lease or duplicate schedulers | Distributed claim, `SKIP LOCKED`/lease, or leader election |
| `DELETING` never finishes | Worker crashed and expired leases are not retried | Monitor backlog and reclaim expired leases |
| New messages appear right after delete | In-flight request wrote a late response | Close writers, track turns, use fencing/coordination |
| Partial cleanup left dangling on job crash | Lacked step states and retries | Idempotent cleanup + state machine + outbox/reconciliation |
| Repeated deletes throw errors | Non-idempotent backend delete or missing not-found handling | Verify semantics and wrap for safe retries |
| `VectorStore` retains data after memory delete | Stores have independent lifecycles | Track source → document IDs mapping; delete per policy |
| TTL shrinks under concurrent requests | Lost update or clock skew | Atomic `GREATEST`/DB clock, explicit max lifetime |
| Spring AI ignores Redis property | Wrong version property prefix | Check BOM and upgrade notes |
| Cleanup cost spikes | Large batches or full table scans | Index `expires_at`, smaller batches, rate limiting |
| Someone guesses ID and reads history | Relied on hard-to-guess UUIDs without ACLs | Enforce owner/tenant checks on every endpoint |
| Tokens/messages leaked in job logs | Logged full raw content and exceptions | Log only metrics and sanitized error codes |

## 16. Practice Exercises

### Exercise 1 — Distinguish Concepts

A `ChatClient` uses `MessageWindowChatMemory` with `maxMessages=8`, a JDBC repository, and no retention policy. A user asks “Why is my data still in the database after a month?”.

**Task:** explain why a message window is not TTL, then propose a registry + cleanup mechanism or suitable backend.

### Exercise 2 — Choose Fixed vs. Sliding TTL

Design two policies:

1. Technical support conversations live at most 7 days total.
2. Study assistant conversations remain 30 days from last activity, capped at 180 days from creation.

**Acceptance criteria:** specify `created_at`, `last_activity_at`, `expires_at`, and deadline math; test exact boundary equality.

### Exercise 3 — Build a Conversation Registry

Create the table from section 6, implement `authorizeAndTouch`, and expose an API generating conversation IDs via `UUID.randomUUID()`. Test with two actors from different tenants/users.

**Acceptance criteria:** only the matching-tenant owner can extend TTL; expired IDs cannot be revived by new requests.

### Exercise 4 — Claim and Clean a Batch

Run `ConversationCleanupDao.claimDue` on test PostgreSQL with active unexpired, active expired, and expired-lease `DELETING` rows. Use a fake `ChatMemoryRepository` recording deleted IDs.

**Acceptance criteria:** only due IDs are claimed; rows with active valid leases are not picked up by another worker.

### Exercise 5 — Crash After Memory Deletion

Simulate `deleteByConversationId` succeeding while `markDeleted` fails. Start a second worker after lease expiry and run cleanup again.

**Acceptance criteria:** no data resurrects, `DELETED` is never set prematurely, and retry succeeds safely.

### Exercise 6 — Late-Arriving Request

Use a mock `ChatModel` returning slowly; mid-call, have cleanup transition the conversation to `DELETING` and purge the repository.

**Acceptance criteria:** reproduce the write-after-delete hazard in the naive pattern; add in-flight turn tracking/leases or write-layer guards to block resurrection.

### Exercise 7 — Integrate Backend TTL

In a test environment, configure a short Redis memory TTL, observe key expiration, and compare against registry `expires_at`. Repeat with a Mongo TTL index if infrastructure allows.

**Acceptance criteria:** distinguish API access-cutoff time from physical deletion time; do not assume backends share identical semantics.

### Exercise 8 — Multi-Store Deletion

A conversation holds text, images, and a fact indexed into `VectorStore`. Design an owner-requested deletion workflow with retries, progress tracking, and backup retention evaluation.

**Acceptance criteria:** identify each store's responsibility and never cite `chatMemory.clear` as proof that all data is gone.

## 17. Self-Check Questions

1. How does TTL differ from `MessageWindowChatMemory.maxMessages`?
2. Can you assume every `ChatMemoryRepository` supports the same TTL property?
3. Why is `expires_at` needed in a registry even when the backend has native TTL?
4. How do fixed TTL and sliding TTL differ?
5. How do you combine idle TTL with a maximum lifetime?
6. Why is per-entry TTL not equivalent to deleting an entire conversation?
7. Why is `findConversationIds()` insufficient to find expired conversations?
8. Where must permissions and expiration be checked before `ChatClient` calls a Memory Advisor?
9. What invariant does `UPDATE ... state='ACTIVE' AND expires_at > now` protect?
10. When an AI turn fails, should TTL be extended? What policy governs the answer?
11. Why is the `DELETING` state necessary?
12. What problem does `FOR UPDATE SKIP LOCKED` solve when multiple workers run?
13. What happens if a lease expires while a worker is still deleting?
14. Why does `deletion_token` prevent a stale worker from overwriting completion state?
15. What should happen if repository deletion succeeds but marking `DELETED` fails?
16. Why can a late `ChatModel` response rewrite a just-deleted message?
17. How do Redis `time-to-live` and Mongo `ttl` differ by property, unit, and version?
18. Does a Mongo TTL index guarantee deletion at the exact millisecond?
19. Why should you avoid running uncontrolled raw SQL cleanup directly against JDBC message tables?
20. When migrating to Session Memory in Spring AI 2.1, which APIs change and which TTL principles remain?
21. How do you test exact equality with `expires_at` without sleeping in real time?
22. Why is clearing `ChatMemory` insufficient to delete `Document`s in `VectorStore`?
23. Which metrics indicate whether cleanup is meeting its retention SLA?
24. Why must tenant/owner come from an authenticated identity rather than the request body?

## 18. Summary

**Adding TTL to conversation memory** requires separating **effective access policy** from **physical deletion**. For applications using legacy `ChatMemory`, build a **registry tracking owner/tenant, state, `created_at`, `last_activity_at`, and `expires_at`**; enforce permissions + deadlines before each `ChatClient` call, and purge messages via **`ChatMemoryRepository.deleteByConversationId`**. Across multiple instances, add claiming, leases, retries, and guards preventing in-flight requests from writing back after deletion.

Backends like **Redis**, **MongoDB**, and **Cassandra** offer native TTLs at the key/document/row level, yet **do not guarantee atomic whole-conversation expiration or automatic cleanup of related stores**. JDBC typically requires application-level or database cleanup jobs; on Spring AI 2.1+'s Session Memory, use the session APIs while preserving the same lifecycle, authorization, race-protection, and reconciliation principles.

**A safe system** blocks access the moment a conversation expires, cleans up every store per retention rules, tracks cleanup failures, verifies zero resurrection, governs backups/logs, and measures storage costs alongside privacy risks. TTL is not just a property—it is a **data lifecycle contract**.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemoryRepository`, Redis/Mongo/Cassandra/JDBC storage, TTLs, and version limits.
- [Spring AI 2.1 — Chat Memory Repositories](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): Mongo TTL Duration/`create-indices`, Cassandra `time-to-live`, and Redis TTL.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): configuration changes and Session Memory roadmap.
- [Spring AI Reference — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): migrating from `ChatMemory` to `SessionService`/`SessionRepository`.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@EnableScheduling`, `@Scheduled`, executors, and periodic tasks.
- [PostgreSQL — SELECT / Locking Clause](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` and row locking behavior.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): key expiration semantics and TTL update caveats.
- [MongoDB — TTL Indexes](https://www.mongodb.com/docs/manual/core/index-ttl/): automatic document expiration and TTL monitor lag.
- [Apache Cassandra — Compaction / tombstones](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/overview.html): role of tombstones/compaction in data lifecycles.

