# Planning Data Migration and Testing When Upgrading Memory Mechanisms

> **Chapter:** Version Compatibility  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — learning conversation context management in Spring AI with `ChatMemory`, `ChatMemoryRepository`, and Advisors wired to `ChatClient`; practicing message persistence/retrieval, context window limits, combining semantic memory with Vector Store, and controlling privacy, cost, and consistency.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **library version upgrades**, **same-repository schema upgrades**, and **full memory mechanism migrations**; know when data migration is required.
2. Build an inventory of all sources: Chat Memory, transcripts, Session event logs, Vector Store, summaries, metadata, partitioning keys, and deletion policies.
3. Explain the `sequence_id` change in Spring AI 2.0 JDBC Chat Memory, why 1.x data needs migration, and ordering issues when timestamps collide.
4. Plan migration from `MessageChatMemoryAdvisor`/`ChatMemoryRepository` to Spring AI 2.1+ Session Memory without assuming the new system reads legacy tables automatically.
5. Convert messages while preserving **roles, order, identity, timestamps, and recoverable metadata**; document source data already lost that cannot be fabricated.
6. Design `publicConversationId` → `internalMemoryKey`/`sessionId` mappings, owner/tenant authorization, idempotency, and tombstones to prevent cross-tenant reads or writes.
7. Choose among freeze-and-backfill cutovers, snapshot + change capture, and coordinated dual-writes; explain rollback when both stores receive new writes.
8. Build tests from unit level through dual-JVM/replica integration: readback, schema, mapping, tool events, compaction, streaming, concurrency, security, latency, and token budgets.
9. Define **go/no-go** criteria, canaries, metrics, pre/post reconciliation, backups, rollback retention windows, and incident runbooks.
10. Separate technical data migration from follow-up question quality evaluation; a model answering correctly is not proof that data was stored or migrated completely.

**Core principle:** Upgrading memory is not just swapping Advisor names or dependencies. It changes **data and behavioral contracts**: which source is authoritative, what gets stored, who may read it, which history enters prompts, and how recovery works.

**Version scope:** This lesson covers Spring AI 1.x → 2.0.x and Chat Memory → Session Memory from 2.1.0 onward. Per official Spring AI 2.1.0 docs, `ChatMemory`, legacy repositories, and `MessageChatMemoryAdvisor` are deprecated and planned for removal in 3.0.0. `VectorStoreChatMemoryAdvisor` is **not** in that deprecated group. In 2.1.0, Session JDBC supports PostgreSQL, MySQL, MariaDB, SQL Server, and H2; do not assume every legacy Chat Memory backend has a Session counterpart. **Always verify resolved Spring AI and Spring Boot versions**; never run 2.1 code on a 1.x runtime.

---

## 2. Identifying the Three Types of Changes Correctly

### 2.1. Upgrading Dependencies While Keeping Chat Memory

For example, moving from 1.x to 2.0.x while keeping:

~~~text
ChatClient
  -> MessageChatMemoryAdvisor
  -> MessageWindowChatMemory
  -> JdbcChatMemoryRepository
  -> SPRING_AI_CHAT_MEMORY
~~~

The main issues are **schema and semantic changes**. Spring AI 2.0 adds `sequence_id` for stable per-conversation ordering; `timestamp` remains as message creation time. If 1.x tables lack that column, bumping the JAR without migrating schema breaks repository reads/writes.

You do not need to jump straight to Session Memory merely because you upgraded 1.x → 2.0.x; still, audit packages, artifacts, configuration, and Advisor ordering.

### 2.2. Migrating from Chat Memory to Session Memory

~~~text
BEFORE (Chat Memory):
  ChatMemoryRepository
  -> SPRING_AI_CHAT_MEMORY
  -> Current / windowed message list

AFTER (Session Memory):
  SessionService + SessionRepository
  -> AI_SESSION
  -> AI_SESSION_INDEX
  -> AI_SESSION_EVENT
  -> Event log + active view / compaction
~~~

The two systems **do not share tables**. Adding `spring-ai-starter-model-session-jdbc` and switching to `SessionAdvisors` does not copy rows from `SPRING_AI_CHAT_MEMORY`. Using the same `conversationId` before importing makes the assistant appear to "forget" even though old messages still sit in the legacy table.

### 2.3. Changing Storage Backends While Keeping the API

For instance, moving from `InMemoryChatMemoryRepository` to JDBC, or from Redis Chat Memory to Session JDBC. Existing data may live only in JVM heap (unrecoverable if the JVM died), or carry TTLs, evictions, custom serializers, or distinct formats. Planning must verify **actual extractability** from the source.

Switching backends does not mean migrating full history. `MessageWindowChatMemory` retains only the active window; if a full transcript is required, extract it from an authoritative **transcript store** rather than inventing unstored messages.

### 2.4. Initial Decision Table

| Scenario | Current Source | Target | Minimum Work |
| --- | --- | --- | --- |
| 1.x JDBC → 2.0.x JDBC | `SPRING_AI_CHAT_MEMORY` | Same table, new schema | Backup, add/backfill `sequence_id`, test ordering, timestamp metadata, rollback. |
| Chat Memory JDBC → Session JDBC 2.1 | Chat Memory table | Three Session tables | ID mapping, convert messages to session events, verify active view, cutover/rollback. |
| Chat Memory Redis/Neo4j/Mongo → Session JDBC | Other Chat Memory store | Session JDBC | Export via API/source, audit fidelity/TTL/tool gaps, import as event model. |
| InMemory → JDBC/Session | JVM heap | Durable DB | If process is alive, authorized export; once stopped, RAM data is normally lost. |
| Message window → summarized memory | Message window | Event log + compaction | Define retention, source of truth, recall, and quality evaluation. |
| Upgrading Advisor solely for order changes | Same repository | Same repository | Test prompt/tool-loop behavior; do not treat automatically as data migration. |

---

## 3. Mapping Every Place Where Memory Lives

### 3.1. Trace Data Flows Before Writing Migration Scripts

~~~mermaid
flowchart TD
    U["User/tenant + publicConversationId"] --> ACL["Service authorization check"]
    ACL --> Key["internalMemoryKey / sessionId"]
    Key --> Old["Current ChatMemoryRepository"]
    Key --> New["Target SessionService"]
    Old --> W["Existing window messages"]
    New --> E["Session events + active view"]
    W --> T["Separate transcript if any"]
    W --> S["Summary / indexing job"]
    E --> S
    S --> V["Vector Store / semantic memory"]
    ACL --> D["Retention / delete / tombstone"]
    D --> Old
    D --> New
    D --> T
    D --> V
~~~

An application can hold multiple copies of conversation data:

- `ChatMemoryRepository` stores messages written by Advisors/`ChatMemory`.
- Application-built `TranscriptStore` for displaying full chat history.
- `SessionRepository` stores session metadata and event logs.
- Vector Store stores `Document` entries, embeddings, chunks, and source metadata.
- Summary/long-term memory stores distilled facts that may diverge from transcripts.
- Caches, queues/outboxes, tool execution logs, traces, and backups with separate lifecycles.

**Never** lump all of these together as "memory" and try to migrate them with one SQL statement. Each store has its own purpose, data model, permissions, retention, deletion method, and fidelity criteria.

### 3.2. Migration Manifest Inventory Table

| Field to Catalog | Example | Why |
| --- | --- | --- |
| Source/target version | `1.1.x → 2.1.0` | Identifies APIs and schemas. |
| Repository type + location | JDBC PostgreSQL / Redis | Determines export and backup methods. |
| Schema migration version | Flyway `V...` | Tracks current DB version. |
| Active conversation count | By tenant / permissions | Quantifies migration scope. |
| Message/event count | Total and per conversation | Coverage reconciliation. |
| Message types | USER/ASSISTANT/SYSTEM/TOOL | Flags unsupported types. |
| Existing ordering | `timestamp` / `sequence_id` | Reconstructs conversation order accurately. |
| Timestamps & metadata | Created at, redaction policy | Determines what is recoverable. |
| TTL / retention | 30 days / on-demand delete | Prevents resurrecting expired data. |
| Derived data | Vector IDs, summary source IDs | Reconciliation / cleanup post-migration. |
| Cutover state | Old-only / migrating / new-only | Prevents uncoordinated dual writes. |
| Ownership & permissions | ACL, tenant, sharing roles | Prevents cross-reads and lost permissions. |

The manifest should be an authorized **technical metadata table**, not a file dumping raw prompts or secrets. If checksums are needed for reconciliation, compute them inside a controlled environment and avoid exposing values vulnerable to dictionary attacks against sensitive content.

---

## 4. Defining the Target Contract and Acceptable "Data Loss"

### 4.1. Four Dimensions of Success

1. **Data fidelity:** Permitted messages preserve roles, ordering, policy-allowed contents, provenance, timestamps, and cross-turn links where the source provides them.
2. **Behavior fidelity:** Follow-up questions, active window selection, and tool loops behave as intended even though prompt assembly changed.
3. **Security fidelity:** Zero cross-tenant reads/writes; zero resurrection of deleted data; metadata and vectors obey permissions.
4. **Operational fidelity:** Data reads back cleanly after restarts/replica switches; latency, tokens, storage, error rates, and rollback stay within bounds.

Never set a pass criterion like "100% identical model answers to the legacy system." LLMs are stochastic. Separate **deterministic data integrity** from **conversational quality** (evaluation datasets / semantic rubrics).

### 4.2. What Cannot Be Recovered If the Source Never Stored It

Examples:

- Turns evicted by `MessageWindowChatMemory` when no separate transcript existed.
- Assistant tool calls / `ToolResponseMessage` entries dropped by legacy Chat Memory backends.
- Low-precision 1.x timestamps leaving multiple messages with indistinguishable ordering.
- Metadata or media unsupported by legacy serializers.
- Expired cache entries or in-memory keys lost after a restart.
- Messages deleted under valid user/retention requests.

Never fabricate fake events pretending a tool call occurred just to hit "100% event count." Document **historical loss** scope and rationale in the migration report instead of inventing data or restoring deleted content unlawfully.

### 4.3. Choosing the Authoritative Source

If the app has a complete transcript while Chat Memory held only a window, consider populating Session history from the valid transcript — **after confirming** both share identical conversation ownership and ordering. Where transcripts omit tool calls or critical fields, define an explicit policy for the gap.

For any historical turn, never import both the transcript copy and the Chat Memory copy as duplicate events. Pick **one canonical source per data type**, establish deterministic merge rules, and reconcile.

---

## 5. Upgrading JDBC Chat Memory 1.x → 2.0 Without Losing Data

### 5.1. Concrete Changes to Verify

Spring AI 2.0 docs specify:

- `SPRING_AI_CHAT_MEMORY` gains a 64-bit integer `sequence_id` column (SQL type dialect-dependent) and a conversation/order index.
- Read ordering uses `sequence_id` rather than relying directly on `timestamp`.
- `timestamp` is retained and exposed in metadata on read under key `JdbcChatMemoryRepository.CONVERSATION_TS` as an `Instant`.
- Read-back messages carry timestamp metadata absent from newly instantiated code objects, so `Message.equals` can return false despite identical text/roles.
- Legacy 1.x tables lacking the new column **must be migrated** before the new repository code runs.

This is a **same-repository schema migration**, not a switch to Session Memory. If upgrading Spring Boot / Spring AI concurrently, also verify artifacts, Java packages, and properties — not just DDL.

### 5.2. Controlled Migration Steps

1. Lock source/target versions, DB dialect, migration tooling, and target replicas.
2. Pause or coordinate writes during backfill so new inserts never lack `sequence_id` or hit incompatible schemas.
3. Back up and verify restore in a test database.
4. Add `sequence_id` in a controlled DDL step **without** `NOT NULL` until legacy rows are backfilled.
5. Determine per-conversation ordering from available source data.
6. Backfill `sequence_id`; verify zero nulls and valid per-conversation uniqueness/ordering.
7. Create indexes and constraints per target script; rehearse application rollback **on a clone**.
8. Deploy compatible code and test reads/writes/responses across restarts and multiple replicas.
9. Mark migration complete only after reconciliation finds zero errors.

### 5.3. Illustrative PostgreSQL SQL from Upgrade Guidance

~~~sql
-- ILLUSTRATIVE for backed-up test/clone databases.
-- Do not run directly in production without a locking/migration plan.

ALTER TABLE SPRING_AI_CHAT_MEMORY
    ADD COLUMN sequence_id BIGINT;

WITH ordered AS (
    SELECT
        ctid,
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
~~~

This documented script is a **one-shot PostgreSQL sample**: it is not idempotent if re-run and does not apply verbatim to MySQL/Oracle/SQLite. `ctid` is PostgreSQL's physical tuple locator within a single operation, not a durable business key; if concurrent writes occur during backfill, the plan must lock or freeze the affected scope.

**Timestamp pitfall:** If multiple rows share identical timestamps (especially on low-precision DBs), `ORDER BY "timestamp"` alone cannot recover lost **true chronological order**. Add a secondary tie-breaker using a reliable ID/source sequence if available; otherwise flag cases as `ORDER_AMBIGUOUS` and accept an approved deterministic convention rather than claiming exact historical reconstruction.

### 5.4. Read-Only Reconciliation Queries

~~~sql
-- Before/after backfill stats, using an authorized account.
SELECT COUNT(*) AS total_rows
FROM SPRING_AI_CHAT_MEMORY;

SELECT COUNT(*) AS missing_sequence
FROM SPRING_AI_CHAT_MEMORY
WHERE sequence_id IS NULL;

SELECT conversation_id, sequence_id, COUNT(*) AS duplicates
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id, sequence_id
HAVING COUNT(*) > 1;

-- Only on clone/test; identify conversations with tied timestamps.
SELECT conversation_id, "timestamp", COUNT(*) AS same_time
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id, "timestamp"
HAVING COUNT(*) > 1;
~~~

If checks run **before adding the column**, querying `missing_sequence` fails; sequence checks per migration stage. Never print raw `content` or full conversation IDs to production consoles/logs. Aggregate counts within authorized scopes; inspect individual conversations only after authorization.

### 5.5. Artifact, Package, and Settings Changes

During upgrades, repository module names were standardized. Suitable 2.0.x example:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
~~~

~~~properties
spring.ai.chat.memory.repository.jdbc.initialize-schema=never
~~~

Choosing `never` in production assumes Flyway/Liquibase manages schemas. The default `embedded` only initializes embedded DBs and will not create PostgreSQL tables. Never flip to `always` on a populated production DB merely to bypass missing-column errors.

Verify branch-specific imports, e.g. `JdbcChatMemoryRepository` in `org.springframework.ai.chat.memory.repository.jdbc` on 2.0.x. Classes/packages moved across versions; similar-looking dependencies can cause compile errors or instantiate the wrong bean.

### 5.6. Test Contract for 1.x → 2.0

| Check | Passing Criterion |
| --- | --- |
| Schema | `sequence_id` column/index present; zero nulls across migrated rows. |
| Readback | Per-conversation counts and usable order preserved; zero cross-tenant mixing. |
| Timestamp | Source timestamps not overwritten en masse with migration date. |
| Message metadata | Assertions compare role/text/source rather than naive `Message.equals`. |
| Advisor | `ChatClient` passes valid conversation IDs; no fresh ID minted per request. |
| Restart | Fresh instance reads identical committed data. |
| Multi-version overlap | Old and new writers never contend on schema without coordination. |
| Rollback | Tested booting old code against new schema on a clone; never assume backward compatibility. |

---

## 6. When Moving to Session Memory: Designing Target Data

### 6.1. Three JDBC Session Tables

~~~text
AI_SESSION
  session_id / id, created_at, expires_at, metadata JSON,
  event_version, and session data.

AI_SESSION_INDEX
  session_id, attr_name, attr_value for indexed metadata.

AI_SESSION_EVENT
  event_id, session_id, seq, event_type, message_type,
  message_content, payload JSON, timestamp/metadata per schema.
~~~

Exact column names depend on the SQL script **of the version you deploy**. Never hand-write DDL from this conceptual diagram; use the official version script or reviewed migration so constraints and indexes are complete.

`AI_SESSION_EVENT` is **append-only** during normal operation: compaction appends a boundary event instead of editing or deleting older events. On full session deletion or policy expiry, the repository can delete the event log. Session metadata and indexes enable lookups; they **do not prove ownership** if a caller passes an unauthorized session ID.

### 6.2. Two Session Views

~~~mermaid
flowchart TD
    T["Full session event log"] --> A["getEvents(id, EventFilter.all())"]
    T --> V["EventFilter.active() / getActiveMessages(id)"]
    V --> P["Prompt for model"]
    T --> R["Authorized recall / audit / transcript"]
    C["COMPACTION boundary"] --> V
    C -.-> T
~~~

- `getEvents(id, EventFilter.all())` accesses the full log (with authorization), including events hidden from the active view by compaction.
- `getActiveMessages(id)` returns current messages for prompt assembly.
- Session windows may use `EventFilter.lastN` or turn-based compaction; never equate legacy `maxMessages(20)` 1:1 with "20 events" in Session.
- `COMPACTION` and synthetic summaries are generated by Session as needed. **Never fabricate these from legacy Chat Memory** if the source never had them.

### 6.3. Message/Event Type Mapping Table

| Source | Suggested Target | Notes |
| --- | --- | --- |
| `UserMessage` | `MESSAGE` event carrying `UserMessage` | Starts a turn; preserve exact ordering. |
| Text `AssistantMessage` | `MESSAGE` event carrying `AssistantMessage` | One turn may have multiple responses/tool rounds; never merge arbitrarily. |
| `SystemMessage` | Usually move to app config; store only if policy allows | `SessionService` rejects `SystemMessage` by default; requires opt-in. |
| Assistant with tool calls | `MESSAGE` event with appropriate message parts / tool-call schema | Import only if the source actually persisted such messages. |
| `ToolResponseMessage` | `MESSAGE` event preserving tool correlation | Never invent fake tool results or orphaned pairs. |
| Existing summary | Document/provenance or custom app event | Do not import as synthetic compaction by default unless semantics match. |
| Legacy metadata | Allowlisted session/event metadata | Never assume every legacy metadata entry round-trips automatically. |
| Source time | `SessionEvent.timestamp` when backed by reliable evidence | Append order relies on `seq`, not `timestamp`. |

`SessionEvent` has an ID, timestamp, session ID, and metadata. `JdbcSessionRepository` serializes message contents/payloads including `MessagePart` and newer tool/media types better than legacy Chat Memory, yet **cannot recover tool events that the legacy backend never stored**.

### 6.4. Choosing a Session ID Strategy

Two valid options:

1. Reuse the legacy internal conversation key as session ID, **if** no cross-tenant collisions exist, policy allows it, and the app enforces proper mapping/ACLs.
2. Mint new session IDs and store a versioned mapping between public conversation, legacy key, and target session ID.

Example **application-defined** mapping schema (not a Spring AI table):

~~~sql
CREATE TABLE app_memory_migration_mapping (
    tenant_id           VARCHAR(128) NOT NULL,
    public_conversation UUID NOT NULL,
    legacy_memory_key   VARCHAR(255) NOT NULL,
    target_session_id   VARCHAR(255) NOT NULL,
    migration_state     VARCHAR(24) NOT NULL,
    source_version      VARCHAR(32) NOT NULL,
    migrated_at         TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, public_conversation),
    UNIQUE (target_session_id)
);
~~~

If an existing conversation table already tracks canonical IDs, **extend that table/record** or manage a dedicated migration table with its own lifecycle rather than maintaining two conflicting authorization sources. `tenant_id` partitions scope, while owner/membership permissions must still be checked in the service on every read/write. This table is illustrative; add real DB constraints, indexes, and rollback DDL.

---

## 7. Building a Testable, Safely Re-Runnable Importer

### 7.1. Separate Export, Normalize, Import, and Verify

~~~mermaid
flowchart LR
    S["Authorized source / snapshot"] --> E["Exporter"]
    E --> N["Normalizer: order, role, policy"]
    N --> V{"Validate"}
    V -->|FAIL| Q["Quarantine + report; no blind import"]
    V -->|PASS| I["Importer: create session + append events"]
    I --> R["Read back full event log"]
    R --> C["Compare source snapshot vs. target"]
    C --> M["Mark migrated / controlled retry"]
~~~

Each stage needs schema-defined, versioned inputs/outputs and checksums/manifests. Only import **policy-permitted messages** into the target. Never log raw user text at `INFO` level for debugging. On incident recovery, re-running a conversation must **never** duplicate already-imported events.

### 7.2. Normalizing a Source Record

An **illustrative** intermediate record:

~~~text
tenantId        = "tenant-test"
publicId        = "public-conversation-uuid"
legacyKey       = "legacy-internal-key"
targetSessionId = "target-session-uuid"
sourceStore     = "jdbc-chat-memory"
sourceVersion   = "2.0.2"
sourceOrdinal   = 17
sourceRole      = "ASSISTANT"
sourceCreatedAt = "2026-01-15T08:30:10Z" (only if a trusted source exists)
message         = deserialized/permitted Message object
policyVersion   = "privacy-v3"
deleted         = false
~~~

`sourceOrdinal` must reflect verifiable per-conversation ordering, never invented from arbitrary timestamps. Source records with unsupported media/tools or expired retention must be **excluded per policy** with a reason code logged without raw content.

### 7.3. Illustrative Java Importing Messages into SessionService 2.1

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.SessionAttributes;
import org.springframework.ai.session.SessionEvent;
import org.springframework.ai.session.SessionService;

// The records/services below belong to the application, not Spring AI.
record ImportedMessage(
        String stableEventId,
        Instant createdAt,
        Message message
) {}

record AuthorizedMigration(
        String targetSessionId,
        String principalId,
        String tenantId,
        List<ImportedMessage> messages
) {}

final class SessionHistoryImporter {

    private final SessionService sessions;

    SessionHistoryImporter(SessionService sessions) {
        this.sessions = sessions;
    }

    void importVerifiedSnapshot(AuthorizedMigration source) {
        Objects.requireNonNull(source);

        // Only a migration caller that already verified owner/tenant creates
        // AuthorizedMigration; never take session ID from user payload.
        sessions.findOrCreate(
                CreateSessionRequest.builder()
                        .id(source.targetSessionId())
                        .timeToLive(Duration.ofDays(30))
                        .metadata(
                                SessionAttributes.PRINCIPAL_NAME,
                                source.principalId()
                        )
                        .metadata(
                                "tenantId",
                                source.tenantId()
                        )
                        .build()
        );

        // Input HAS ALREADY been validated for order, Message types, and
        // absence of policy-prohibited data.
        for (ImportedMessage item : source.messages()) {
            SessionEvent event = SessionEvent.builder()
                    .id(item.stableEventId())
                    .sessionId(source.targetSessionId())
                    .timestamp(item.createdAt())
                    .message(item.message())
                    .metadata("migrationOrigin", "chat-memory")
                    .build();

            sessions.appendEvent(event);
        }
    }
}
~~~

**This illustrates the event-import API**, not a complete production migration tool. `AuthorizedMigration` and `ImportedMessage` are application types, and the upstream pipeline must verify mappings, timestamps, roles, sensitive data, deletion status, ordering, and permissions. If the source lacks trustworthy timestamps, never synthesize fake historical precision; use import time tagged with provenance or an explicit tested strategy.

**TTL warning:** `CreateSessionRequest.timeToLive(Duration.ofDays(30))` here is illustrative — it does **not** mean every conversation should have its retention extended by 30 days on import. In production, compute remaining TTL from policy and authorized source timestamps; skip or purge expired sessions rather than extending lifetimes unjustifiably.

### 7.4. Stable Event IDs for Idempotent Retries

`JdbcSessionRepository` in Spring AI 2.1 provides this contract: appending a `SessionEvent` with **the same event ID** already committed in the same session is a no-op; reusing that ID in a different session must be rejected. However, if each import retry calls `SessionEvent.builder()` with a brand-new random UUID, retries will still create **duplicate content events**.

Derive `stableEventId` deterministically from immutable source identity + ordinal, or store issued IDs in a migration mapping table before the first append:

~~~text
source = ("jdbc-legacy", legacyKey, sourceOrdinal=17)
  -> stableEventId = "migration-generated-uuid-stored-once"

retry with same sourceOrdinal
  -> look up issued stableEventId
  -> appendEvent with that exact ID
  -> repository handles as replay/no-op.
~~~

Never compute UUIDs from raw prompts or hash message text as a unique key: two legitimate turns can share identical text, and hashing raw text creates additional sensitive artifacts. If using UUIDv5 under a namespace, verify the inputs (stable ID + ordinal) leak no identity and check for collisions/scope.

### 7.5. Do Not Mistake Idempotent Appends for Whole-Import Transactions

Individual `appendEvent` calls inside a loop can commit before a later event fails. Stable IDs let retries resume; still, a **half-imported** session must never be exposed to live user traffic.

Track state in a mapping or migration-control table:

~~~text
DISCOVERED
  -> SNAPSHOT_READY
  -> IMPORTING
  -> VALIDATING
  -> READY_FOR_CUTOVER
  -> NEW_ACTIVE
  -> FINALIZED

Any error:
  -> FAILED_NEEDS_REVIEW (never route users into an incomplete session)
~~~

Perform state transitions atomically in the service DB with per-conversation locks, not in-memory flags. On retry, verify existing session metadata/ownership before appending; `findOrCreate` returns an existing session **without verifying** tenant match. If the target session ID already belongs to another actor, halt and raise a critical security alert.

### 7.6. Batch Append and Optimistic Concurrency

Spring AI 2.1 `SessionService` exposes `getEventVersion(sessionId)` and `appendEvents(sessionId, events, expectedVersion)`. Batch append requires the version to remain unchanged and returns `false` on concurrent modification (per contract). When using batches:

1. Read the current version.
2. Read session/ACL state and existing event IDs.
3. Assemble the batch with stable event IDs.
4. Append with `expectedVersion`.
5. If `false` returns, reload and recompute the remaining batch rather than blindly retrying a stale list.

Never split a batch across multiple separate writes while claiming "whole-batch atomicity." For large histories, checkpointed sub-batches can work provided partial states and post-batch readbacks are explicitly handled.

---

## 8. Authorization, Privacy, and Deletion Policies During Migration

### 8.1. An ID Is Not Proof of Authorization

`ChatMemory.CONVERSATION_ID` and `MemoryAdvisor.CONVERSATION_ID` are history identifier keys. Never pass raw values from JSON payloads or model outputs directly into target-store reads.

Application layer:

~~~text
AuthenticatedPrincipal + tenant
  -> ConversationAccessService.requireReadable/requireWritable(publicId)
  -> app_conversation (owner, members, status)
  -> internalLegacyKey or targetSessionId
  -> ChatMemory / SessionService
~~~

Migration mappings must never accidentally grant a new user access to someone else's old history due to ID reuse. For shared chats, enforce `READ`/`WRITE`/`DELETE` separately, especially because Advisors write new User/Assistant messages on follow-up turns.

### 8.2. Metadata Does Not Replace Authorization

Session JDBC indexes `SessionAttributes.PRINCIPAL_NAME`, and apps can index `tenantId` for lookups. Yet metadata queries **are not full ACLs**. If an actor spans multiple tenants, has permissions revoked, or accesses a shared session, verify business-level permissions before reading the event log or active view.

~~~text
Session metadata has:
  principalName = "user-123"
  tenantId      = "tenant-A"

That DOES NOT replace:
  does the current actor have READ/WRITE permission on publicConversationId?
  is the session still ACTIVE, not deleted/tombstoned?
~~~

### 8.3. Never Resurrect Deleted Data

A snapshot taken yesterday might include a conversation the user asked to delete today. An import worker reading only that snapshot will **resurrect** deleted data in the new Session store.

Mitigation:

- Track snapshot watermarks and delete/tombstone events all the way to cutover.
- Before importing and before publishing a session, check authoritative conversation status.
- When deletes race against imports, use version fencing or locks to decide the winner deterministically.
- Block late indexing jobs from writing into Vector Stores or summaries.
- Purge all derived artifacts by source/version whenever policy requires.
- Never restore messages removed by retention policies merely to boost import counts.

### 8.4. Never Silently Alter History Content to "Optimize" Secrets

During import, you may apply `MemoryWritePolicy`/DLP to strip or redact disallowed content. Recognize this as a **deliberate transformation**, not a byte-for-byte copy. Record:

- The policy version applied.
- Counts of allowed, redacted, dropped, and rejected records by type.
- Review status when messages are unsupported.
- Impact on follow-up question quality.
- Mechanisms to purge originals if scope/policy requires.

Never log before/after diffs containing raw secrets. Avoid sending sensitive histories through an LLM summarizer during migration without explicit data-processing approval.

### 8.5. Encryption, Backups, and Operational Access

Backups, snapshots, and staging exports are **copies of user data**. Encrypt at rest and in transit per policy, scope migration account privileges tightly, set short TTLs, audit access, and schedule post-migration purging.

A DBA account with table read access does not automatically authorize copying full user conversations into CI logs. When testing with realistic datasets in staging, apply strict data governance or anonymization per policy.

---

## 9. Choosing Cutover and Data Sync Strategies

### 9.1. Option A — Freeze Writes, Backfill, Then Switch Routing

~~~mermaid
flowchart LR
    F["Pause writes per conversation"] --> S["Consistent snapshot"]
    S --> I["Import into Session"]
    I --> V["Readback + compare"]
    V --> C{"Meets thresholds?"}
    C -->|Yes| N["Route conversation to Session"]
    C -->|No| O["Keep legacy route; investigate"]
    N --> W["Open writes on target"]
~~~

**Pros:** Simplest ordering guarantees and zero messages lost mid-migration.

**Cons:** Introduces a brief read-only window or chat pause; requires draining active streams, tool loops, and background jobs before snapshotting.

Best when short downtime is acceptable, conversation counts are moderate, or minimizing risk outweighs zero-downtime complexity.

### 9.2. Option B — Snapshot + Change Capture / Outbox

~~~text
T0: record migration watermark W0
T1: capture source data matching snapshot
T2: backfill up to W0
T3: receive writes/deletes after W0 via reliable outbox/CDC
T4: replay deltas into Session in order/idempotency
T5: briefly fence writes, drain deltas up to cutover watermark W1
T6: verify, then switch routing
~~~

This works only if a **reliable delta source** captures complete payloads and ordering. `ChatMemoryRepository.saveAll` replaces whole message lists by contract; legacy tables may hold only windows rather than append-only logs. Row-level CDC may fail to reconstruct **all historical user turns**, especially under eviction or window rewrites.

If full history is required, build an outbox or transcript event source upfront. Never claim "CDC will recover all history" when the source table never retained every message.

### 9.3. Option C — Coordinated Dual-Write

New user turns pass through **one** authoritative write-control service that writes to both old and new stores:

~~~mermaid
flowchart TD
    U["Single user turn with turnId/idempotency"] --> A["AuthorizedConversationService"]
    A --> O["Old ChatMemory write"]
    A --> N["Session event append"]
    O --> J["Write journal / reconciliation state"]
    N --> J
    J --> C["Reconcile and retry gaps"]
~~~

**Warning:** Dual-writing across two databases/models rarely shares a single ACID transaction covering both the model call and both writes. One write can succeed while the other fails. Never call both APIs and return success blindly assuming full sync.

Design requirements:

- Stable `turnId`/`eventId` persisted at the app layer before writing.
- Journal/outbox tracking per-backend status.
- Clear policy designating one authoritative source at each stage.
- Idempotent, ordered retries toward the secondary target.
- Explicit rules when old and new diverge, especially for eviction and tool events.
- Deletions and permission revocations propagated with **priority** to prevent data resurrection.
- Time-boxed dual-write period; never leave "running both forever," which complicates audits and doubles cost.

### 9.4. Beware of Replaying Model Replies

To migrate history, **never** re-invoke `ChatModel` on past user prompts to "regenerate replies." Doing so:

- Produces answers differing from actual history.
- Re-executes side-effecting tools (emails, payments, DB mutations).
- Incurs unnecessary token costs and data-exposure risks.
- Breaks provenance by pretending newly generated text was spoken earlier.

Migration must **transfer stored events**, not replay live business execution. Reserve fake models and synthetic fixtures for testing the new system's behavior.

### 9.5. Comparing the Three Options

| Criterion | Freeze + Backfill | Snapshot + CDC/Outbox | Dual-Write |
| --- | --- | --- | --- |
| Complexity | Low–medium | High | High |
| Disruption window | Yes | Usually short | Potentially minimal |
| Delta source needed | No | Yes, complete and ordered | Journal and idempotency |
| Duplicate/lost event risk | Low if writers fenced | Depends on delta & watermark | Depends on partial-write handling |
| Rollback ease | Easier before opening target writes | Needs reverse delta replay | Needs clear authoritative source |
| Best fit | First migration, moderate load | Many conversations, tight downtime | Systems with strong outboxes & observability |

There is no universally "best" strategy independent of the product. Pick the lowest-risk option satisfying disruption SLOs, backfill feasibility, and data policies.

---

## 10. Building a Phased Playbook with Checkpoints

### Phase 0 — Discovery and Scope Lock

- Record versions of Spring AI, Spring Boot, Java, JDBC drivers, starters, and Memory/Session/Vector Store beans.
- Lock backend/source schemas and verify whether a separate transcript store exists.
- Inventory all writers: `ChatClient`, direct `ChatModel`, tool callbacks, batch jobs, summary/index workers.
- Classify data: private, shareable, expired, tombstoned, tool-only, media, and policy-unsupported content.
- Lock governance: who approves migration, who holds read/write access, and who authorizes restores.
- Lock SLOs: downtime, error rates, latency, token/cost caps, and rollback deadlines.

**Checkpoint:** Approved migration manifest, test fixture suite, and go/no-go criteria.

### Phase 1 — Target and Backup Readiness

- Run a backup/restore drill on the source DB; confirm backups **actually restore**, not merely that files exist.
- Apply target Session JDBC schema via Flyway/Liquibase using the exact target script.
- Set `spring.ai.session.repository.jdbc.initialize-schema=never` in production post-migration.
- Verify Boot auto-configures `JdbcSessionRepository` against the right `DataSource`, not accidentally `InMemorySessionRepository` or a stray custom bean.
- Check whether `SessionService`'s 60-day default TTL fits retention; override explicitly if not.
- Build mapping/journal/tombstone services and privacy-safe diagnostic metrics (no raw content).

**Checkpoint:** A synthetic session can be created, appended, read back, deleted, and survives restarts / replica switches.

### Phase 2 — Dry-Run on a Clone

- Snapshot source data under proper authorization and policy.
- Run the importer across a representative subset: multiple tenants, long histories, tied timestamps, missing fields, and varied message types.
- Verify roles/order, event IDs, metadata, TTLs, active views, and unmigratable cases.
- Re-run the importer on the exact same snapshot; event counts must not grow on the second pass.
- Rehearse schema/app rollback **on the clone**, never in production.
- Run follow-up question tests using a fake model / evaluation corpus.

**Checkpoint:** Coverage, mismatch, and latency metrics meet predefined thresholds.

### Phase 3 — Bounded Production Backfill

- Select a canary cohort (such as internally owned, authorized test conversations).
- Throttle batch sizes and rates to avoid exhausting DB pools or I/O.
- Lock per conversation when necessary to avoid interleaving backfill with live writes.
- Checkpoint each batch; retry using stable event IDs and migration states.
- Prioritize tombstone/deletion events; never append into deleted sessions.
- Never route users to a target in `IMPORTING` state.

**Checkpoint:** Verified readback and `READY_FOR_CUTOVER` status for every conversation in the cohort.

### Phase 4 — Canary and Routing Cutover

- Drive feature flags from **conversation migration state**, never randomly per request.
- While a conversation is `old-only`, all its turns keep hitting the legacy backend.
- Switch a conversation to `new-only` only after snapshot/delta verification passes.
- Post-cutover, read/create authorized `sessionId` values and test real memory and tool loops with synthetic/canary data.
- Monitor errors, storage, cost, latency, follow-up quality, and cross-tenant denials.
- Expand canary cohorts after each metric review.

**Checkpoint:** Zero data-loss or security regressions; rollback remains viable.

### Phase 5 — Finalization or Controlled Rollback

- Seal the final watermark and verify every in-scope conversation migrated or has an approved exception report.
- Do not rush to delete sources/backups; honor rollback windows and legal retention.
- If rollback must preserve new events written to Session, execute a designed and tested **reverse migration** rather than flipping a feature flag blindly.
- Decommission dual-writes/outboxes once obsolete so delayed events never resurrect deleted sources.
- Update operational runbooks and regression suites once deployment stabilizes.

**Checkpoint:** Release report documenting reconciliation evidence, go/no-go sign-off, exception counts, backup/deletion status, and operational owners.

---

## 11. Safe Routing by Conversation State

### 11.1. Never Randomize Per Request

A critical bug:

~~~text
Request 1 conversation-X -> old ChatMemory
Request 2 conversation-X -> new SessionMemory
Request 3 conversation-X -> old ChatMemory

Both stores lack the same history; the bot alternates between remembering and forgetting.
~~~

A sounder model:

~~~text
app_conversation:
  publicConversationId
  tenantId, owner
  legacyMemoryKey
  targetSessionId
  memoryBackend = OLD | NEW
  migrationState = DISCOVERED | IMPORTING | READY | ACTIVE | ...
  stateVersion
  deletedAt
~~~

Keep routing **sticky per conversation** with server-side versioning/fencing — never rely on client cookies or load-balancer stickiness. If a request starts on `OLD` and routing flips to `NEW` mid-call, a late `OLD` write callback can invalidate watermarks. Drain/freeze in-flight turns before cutover or enforce journals and commit fencing.

### 11.2. Illustrative Router Pseudocode

~~~java
// PSEUDOCODE: classes belong to application domain.
Answer reply(AuthenticatedActor actor, PublicConversationId id,
             String question) {

    AuthorizedRoute route = accessService
            .requireWritableAndResolveRoute(actor, id);

    if (route.deleted() || route.migrating()) {
        throw new ConversationTemporarilyUnavailable();
    }

    return switch (route.backend()) {
        case OLD -> legacyChatService.reply(route.legacyKey(), question);
        case NEW -> sessionChatService.reply(route.sessionId(), question);
    };
}
~~~

`AuthorizedRoute` should stay immutable for the request, while preventing late writes requires an authoritative version/state check right before commit. Never put backend routing choices into prompts or let the model pick "which DB to read."

### 11.3. Rollback Is Not Simply Flipping a Flag

Post-cutover, Session may already have recorded new turns:

~~~text
Old snapshot up to W0:
  User #1, Assistant #1, ... User #10, Assistant #10

New Session after W0:
  User #11, ToolCall, ToolResult, Assistant #11
  User #12, Assistant #12
~~~

Flipping routing from `NEW` back to `OLD` drops turns 11–12 from legacy Chat Memory, and reverse-migrating them may fail to preserve full tool messages. Therefore:

- **Rollback before opening new writes:** simpler when the source stayed intact and live writes were fenced.
- **Rollback after opening new writes:** requires reverse-replaying representable data with a policy for unsupported tool events, or keeping `NEW` and fixing forward instead of reverting to `OLD`.
- **Schema rollback:** never auto-drop tables/columns holding new writes; use tested reversible migrations.
- **Permission/retention rollback:** never resurrect deleted sources.

When no reliable reverse path exists, explicitly document "no automatic rollback after cutover" and rely on alternative mitigations such as read-only mode or fix-forward.

---

## 12. Configuring the Target Application for Spring AI 2.1

### 12.1. Session JDBC Starter

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
~~~

Per 2.1.0 docs, `spring-ai-starter-model-session-jdbc` pulls in Session APIs/Advisors, JDBC session repository, and Spring Boot JDBC auto-configuration. It **does not** turn legacy Chat Memory rows into Session events. Your app also needs the matching DB driver and `DataSource`.

Spring AI 2.1 targets Spring Boot 4.2 per upgrade notes (while Spring AI 2.0 targets Spring Boot 4.1); verify Java, Spring Boot, and BOM alignment rather than bumping one Spring AI dependency alone.

### 12.2. Separate Schema and Retention Configuration

~~~yaml
# application-prod.yml: after schema migration has been verified.
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    session:
      time-to-live: 30d
      repository:
        jdbc:
          initialize-schema: never
~~~

**Explanation:**

- `spring.ai.session.repository.jdbc.initialize-schema` defaults to `embedded`. On PostgreSQL/MySQL, never assume tables appear automatically.
- `always` suits dev initialization after verifying scripts; production should use versioned migrations and `never`.
- `spring.ai.session.time-to-live` defaults to 60 days for service-created sessions unless specified. `30d` here is **illustrative**, not a Spring AI mandate or universal privacy standard.
- Newly created sessions receive an expiry timestamp; schedule `deleteExpiredSessions(...)` if you want expired rows purged, rather than assuming instant automatic removal.
- Legacy property `spring.ai.chat.memory.repository.jdbc.initialize-schema` does **not** configure Session JDBC.

Never print passwords, full `Environment` dumps, or credentialed connection strings into logs during verification.

### 12.3. ChatClient Before and After

~~~java
// BEFORE — Spring AI Chat Memory 1.x/2.0.x
ChatClient oldClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String oldAnswer = oldClient.prompt()
        .user("Repeat the previous question.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, legacyMemoryKey
        ))
        .call()
        .content();
~~~

~~~java
// AFTER — Spring AI 2.1; SessionService auto-configured from JDBC.
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;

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
// Ownership and mapping verified before calling:
String sessionId = conversationAccessService
        .requireAuthorizedSessionId(actor, publicConversationId);

String answer = sessionChatClient.prompt()
        .user("Repeat the previous question.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
~~~

`conversationAccessService` belongs to the application and must verify owner, tenant, capabilities, and migration state. `SessionAdvisors.session(sessionId)` only passes context; it **does not** prove user authorization on the session.

When an existing session ID is mapped, verify `SessionService` reads the right target. Passing an uninitialized new ID lets Session Advisor auto-create an empty session on first call, making the bot forget without throwing "migration incomplete." Never expose a target ID whose state is not yet `ACTIVE` to user endpoints.

### 12.4. Auditing Custom Beans and Auto-Configuration

An app may define a custom `SessionService` or `SessionRepository`, causing JDBC auto-configuration to back off. Smoke tests must confirm:

- Which `SessionService` bean is injected into `ChatClient`.
- Whether `SessionRepository` is the intended JDBC backend rather than in-memory.
- That `DataSource`, database, schema, and tenant configuration match expectations.
- That privacy/authorization `SessionService` decorators are actually active.
- That `SessionTurnAdvisor`/`SessionMemoryAdvisor` sit in the right order relative to `ToolCallingAdvisor`, with no duplicate Advisor pairs.
- That streaming endpoints, secondary controllers, and background jobs share the same policy.

Likewise, having a legacy JDBC dependency on the classpath does not guarantee `MessageWindowChatMemory.builder()` uses JDBC if code constructs an instance with the default in-memory repo.

### 12.5. When the Current Backend Has No Session Counterpart

In 2.1.0, Session JDBC supports the published relational databases; Session repositories for Redis, Cassandra, Neo4j, MongoDB, or unsupported dialects are **planned**, not guaranteed built-in APIs.

If your legacy system runs on an unbacked store:

1. Migrate sessions to a supported JDBC backend with proper DB operations.
2. Or implement a contract-compliant `SessionRepository` and pass repository SPI tests.
3. Or defer moving to Session until the needed backend gains stable, verified support.

Never assume an artifact marked "planned before 3.0" already ships in 2.1.0.

---

## 13. Validating Data: Coverage, Ordering, and Semantics

### 13.1. Never Compare Total Message Counts Alone

An import reporting 100% total message count can still:

- Assign tenant A's messages to tenant B's session.
- Invert user/assistant order inside a conversation.
- Duplicate one message and drop another (leaving the sum unchanged).
- Create target sessions with expired TTLs or wrong owners.
- Double-inject transcript + memory for the same turn.
- Import content already marked for deletion.
- Persist old system prompts containing secrets against policy.

Always reconcile by **tenant + conversation + source ordinal/ID + role + provenance + status** rather than checking aggregate counts alone.

### 13.2. Canonical Snapshot and Fingerprint

A canonical comparison record inside an authorized migration environment:

~~~text
CanonicalMessage {
    sourceStore
    tenantId
    publicConversationId
    sourceOrdinal
    sourceMessageType
    sourceCreatedAt?        // only if reliable
    normalizedAllowedBody  // stored temporarily only inside secure zone
    sourceVersion
    redactionPolicyVersion
}
~~~

Normalization must standardize Unicode, line endings, allowlisted metadata, tool payloads, and media. Never use `Message.toString()` for canonicalization, as it can change across versions, leak content, or be unstable. Compute checksums/HMACs inside the authorized zone for comparison; emit only **match/mismatch booleans**, keeping raw content and dictionary-attackable hashes of sensitive data out of public metrics.

### 13.3. Per-Conversation Reconciliation Formula

~~~text
expected = count of source records permitted for migration by policy
actual   = count of imported message events matching source IDs

missing   = expected source IDs absent from target
extra     = target imported IDs absent from manifest
duplicate = same source ID has multiple target events
orderBad  = sourceOrdinal increases while target seq does not
roleBad   = MessageType violates mapping
contentBad= fingerprint of normalized allowed content differs
securityBad = owner/tenant or deletion status mismatches
~~~

Exclude `COMPACTION` events and synthetic summaries when counting migrated source messages for coverage. Post-cutover target events must be segregated by provenance and watermark so new traffic does not skew import ratios.

### 13.4. Stratified Sample Evidence

Include at least:

- A conversation with a single user message and no assistant reply yet.
- A long multi-turn conversation truncated by the legacy window.
- Two conversations with identical text belonging to different owners/tenants.
- Tied timestamps from a 1.x JDBC source.
- A `SystemMessage` when the source genuinely stored one.
- Repeated identical assistant text, verifying stable event IDs derive from source ordinal rather than text hashes.
- History containing tool calls and tool results **when backed by a trusted full transcript**.
- Deleted or retention-expired source events.
- A session compacted on the target after import.
- A stream active, cancelled, or failing to write during cutover.
- Two concurrent requests on the same conversation hitting two different replicas.

Sampling is only one layer; maintain **full cohort metadata coverage reports** and invariant checks. Never trust "20 random chats sounded fine" as proof of a safe migration.

### 13.5. Post-Commit Readback from a Second JVM

To prove real persistence:

1. Import synthetic conversation K into JDBC Session.
2. Read back via `SessionService.getEvents(K, EventFilter.all())`.
3. Shut down importer/app JVM A while keeping PostgreSQL running.
4. Boot fresh app B pointing at the same datasource/schema.
5. Read events via B's fresh `SessionService`/`SessionRepository`.
6. Verify event IDs, order, message types, and fake markers.
7. Invoke ChatClient B with `SessionAdvisors` and K; verify prompt history is valid.
8. Confirm another conversation/tenant cannot access K even knowing its ID.

**Never** reuse one `InMemorySessionRepository` object across a "simulated restart" and claim JDBC durability.

---

## 14. Importer Unit and Integration Tests

### 14.1. Idempotent Append Unit Test in Spring AI 2.1

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.EventFilter;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionEvent;
import org.springframework.ai.session.SessionService;

class SessionEventReplayTest {

    @Test
    void sameEventIdInSameSessionIsNotDuplicated() {
        SessionService service = DefaultSessionService.builder()
                .sessionRepository(
                        InMemorySessionRepository.builder().build()
                )
                .build();

        String sessionId = "migration-fixture-001";
        service.create(
                CreateSessionRequest.builder()
                        .id(sessionId)
                        .timeToLive(Duration.ofDays(1))
                        .build()
        );

        SessionEvent event = SessionEvent.builder()
                .id("stable-fixture-event-001")
                .sessionId(sessionId)
                .message(new UserMessage("DEMO_LEGACY_MESSAGE"))
                .build();

        service.appendEvent(event);
        service.appendEvent(event); // Same event ID.

        assertEquals(
                1,
                service.getEvents(sessionId, EventFilter.all()).size()
        );
    }
}
~~~

This test verifies `InMemorySessionRepository`'s **same-event-ID retry semantics** under 2.1. It **does not prove** JDBC transactions, multi-turn ordering, permission checks, or tool side-effect idempotency; add dedicated integration tests for those.

### 14.2. Testing Target Session Ownership

Service tests should verify:

~~~text
actor A / tenant A:
  resolve(publicId-A) -> session-A
  getActiveMessages(session-A) -> A only

actor B / tenant A:
  resolve(publicId-A) -> DENY unless shared

actor C / tenant B:
  resolve(publicId-A) -> DENY

migration worker creates target session:
  session metadata tenant == source
  mapping lookup == verified owner/tenant
  target session ID does not collide with another session
~~~

Never expose `SessionService.getEvents(untrustedId)` directly from controllers. If a session is shared read-only, enforce `WRITE` separately when a user tries to continue chatting, since Advisors append new events.

### 14.3. Testing Ordering and Turn Flow

Given fixture:

~~~text
Turn 1:
  USER "Explain JDBC"
  ASSISTANT "JDBC is..."

Turn 2:
  USER "Give a PostgreSQL example"
  ASSISTANT (tool call #X)
  TOOL_RESPONSE (matching tool call #X)
  ASSISTANT "Here is an example..."
~~~

Expectations:

- Events read back in target `seq` order, not sorted by `timestamp`.
- `UserMessage` opens each turn.
- Tool result never precedes its matching assistant tool call.
- Zero fabricated assistant/tool events when missing from the source.
- Compaction/windowing never splits a tool call from its response in the active view.
- Post-cutover follow-up questions retrieve antecedents per policy.

If the legacy source had only two text messages per turn, the target must reflect that exact truth without inventing tool calls just because the modern model supports tools.

### 14.4. Testing Missing Data and Failure Modes

| Input / Error | Expected Importer Behavior |
| --- | --- |
| Null message or unrecognized role | REJECT/quarantine; never write raw content under any role. |
| Missing source timestamp | Apply provenance policy; never invent fake "historical" timestamps. |
| Tied timestamps, ambiguous order | Flag ambiguous state; resolve via secondary source if available. |
| Event ID collides with another session | Fail/alert; never silently treat as replay. |
| Target session already exists under another owner | Abort; never append. |
| Single event fails serialization | Halt batch/checkpoint; never dump raw payload to logs. |
| JDBC timeout after partial events | Retry with stable IDs, readback, and checkpoint. |
| Delete occurs mid-import | Tombstone wins; never publish session. |
| Re-running importer on full snapshot | Imported message event count stays constant. |
| Compaction runs during import | Per policy, never breaks source order/events; preferably block until post-publish. |

---

## 15. Pre-Cutover Test Matrix

### 15.1. Covering Every Boundary

| Group | Scenario | Passing Criterion |
| --- | --- | --- |
| Build | Target Spring AI/Boot versions & imports | Compiles cleanly against target APIs/starters. |
| Schema 1.x → 2.0 | Backfill `sequence_id` | Zero nulls/duplicates per conversation; timestamps preserved. |
| Schema Session 2.1 | Run three-table target migration | Constraints/indexes match; legacy tables untouched. |
| Runtime | Repository beans & datasource | Real JDBC backend active; no in-memory fallback. |
| Conversation mapping | Public IDs and keys across two replicas | Same conversation → same session; different tenant → isolated scope. |
| Basic import | User/assistant text | Roles, order, and allowed content match manifest. |
| Timestamps | Missing, tied, or low precision | Ambiguity flagged; chronology never fabricated. |
| Tool events | Structured source available | Tool-call/response correlation intact; zero fake events. |
| Legacy tool limits | Text-only window source | Never claims unstored tool calls were recovered. |
| System messages | System prompts present | Not persisted automatically unless policy opts in. |
| Retry importer | Re-run same snapshot | Event count unchanged; zero duplicate IDs. |
| Partial import | Fails after event N | Incomplete session never published; resumes from checkpoint. |
| Concurrency | Two writes to same session | No lost updates contrary to contract; `expectedVersion` handled. |
| Security | Cross-user and cross-tenant | Denied before reading memory; metadata matches ACLs. |
| Delete race | Stale snapshot contains deleted session | Tombstone blocks import, reindex, and publish. |
| TTL | New session retention | Never extends unauthorized data lifetimes. |
| Compaction | Active view shorter than full log | Full log retains needed events; never cuts mid-turn. |
| Streaming | Complete, error, cancel | Never reports committed message without readback. |
| Replica/restart | Process A imports, process B reads | Same DB + key yields identical event IDs and order. |
| Rollback | Before and after target writes | Recovers per plan without losing new turns. |
| Semantic memory | Vector Store, embedding/index versions | No double-indexing; no unauthorized source leaks. |
| Cost | Tokens, p95 latency, storage | Within release budget. |

### 15.2. Fault Injection on Synthetic Data

1. JDBC Session times out after committing partial events: retry reuses stable IDs with zero duplicates.
2. Import worker is killed and restarted: checkpoint resumes cleanly.
3. Two workers pick up the same conversation: lock/fencing prevents double-publish.
4. Target session ID already belongs to another user: fails security check without appending.
5. Delete arrives after snapshot but before publish: target never becomes `ACTIVE`.
6. Outbox delta arrives late: blocked until cutover watermark clears.
7. Stream still active during route switch: drained/fenced so no late writes hit the legacy store post-cutover.
8. One replica points to wrong schema or in-memory store: smoke test fails immediately.
9. Message carries unserializable media/metadata: quarantined without logging raw payload.
10. Compaction fires mid-import: ordering preserved; preferably blocked until post-publish.

### 15.3. Two Independent Checks: Persistence and Behavior

**Persistence check:** Write/import into JDBC Session, shut down that JVM, and read back via `getEvents(sessionId, EventFilter.all())` from a **separate JVM**; compare types, roles, ordered source IDs, timestamps, and metadata.

**Behavioral check:** With a new `ChatClient` using `SessionAdvisors`, use a fake `ChatModel` to assert active history enters prompts properly, then run a follow-up question suite with labeled answers.

A model answering correctly does not prove DB durability, and a DB holding events does not prove the right Memory Advisor is wired. Both checks are mandatory.

### 15.4. Follow-Up Question Corpus

~~~text
Turn 1: "I am learning PostgreSQL with JdbcTemplate."
Turn 2: "Please explain rollback."
Turn 3: "Which DB did the previous example use?"
Expected: "PostgreSQL".

Turn 1: "My application stores context with ChatMemory."
Turn 2: "The window keeps only 10 messages."
Turn 3: "What happens when exceeding 10?"
Expected: "Policy-based eviction; full transcript is not automatically kept".
~~~

Run identical fixtures on legacy and target setups; measure groundedness, reference precision, off-context replies, and token usage. LLMs vary in wording; evaluate semantics against thresholds rather than requiring byte-for-byte equality.

---

## 16. Canaries, Metrics, and Go/No-Go Criteria

### 16.1. Metrics to Monitor

| Signal | Purpose |
| --- | --- |
| `migration_conversations_total{state}` | Progress by cohort and state. |
| `migration_imported_events_total` | Events written and verified via readback. |
| `migration_replay_noop_total` | Event IDs retried cleanly without duplication. |
| `migration_mismatch_total{type}` | Count/role/order/metadata/security mismatches. |
| `memory_write_error_total` | Failed Session/ChatMemory writes. |
| `session_append_conflict_total` | `ExpectedVersion` conflicts. |
| `memory_read_latency` | p95/p99 legacy vs. target. |
| `chat_model_token_usage` | Cost driven by context and tool rounds. |
| `cross_tenant_violation_total` | Unauthorized data access attempts. |
| `deleted_data_resurrection_total` | Previously deleted data reappearing. |

Never attach conversationId, user email, prompts, or text chunks as metric labels. Severe failures like cross-tenant violations and deleted-data resurrection are **immediate halt signals**, never averaged into overall success percentages.

### 16.2. Sample Release Criteria

| Dimension | GO | NO-GO |
| --- | --- | --- |
| Security | Zero unauthorized reads/writes in tests and canary. | Any ACL or retention breach. |
| Data | 100% of required records read back; exceptions approved. | Unexplained missing, extra, or duplicate events. |
| Order | Source ordinals preserved; ambiguity explicitly flagged. | Broken turn or tool correlations. |
| Idempotence | Re-import leaves imported count unchanged. | Replay creates duplicates. |
| Availability | Error rate meets agreed SLO. | Connection drops/timeouts exceed threshold. |
| Latency | p95 under service threshold. | Regression without mitigation. |
| Cost | Tokens/DB/storage within budget. | Tool loops or compaction cause cost spikes. |
| Rollback | Tested for exact cutover stage. | No plan for new target-side events. |

Latency, error, and cost thresholds are **product-defined**, not Spring AI defaults. Route canaries by **fixed conversation**, never randomly sending one request to `OLD` and the next to `NEW`. Recommended progression: fixtures → authorized internal chats → small cohort → reviewed tenant group → full active dataset.

---

## 17. Checking Semantic Memory and Vector Store Separately

### 17.1. Session Memory Does Not Migrate Embeddings

`VectorStoreChatMemoryAdvisor` was not deprecated alongside `MessageChatMemoryAdvisor` in Spring AI 2.1. When moving Chat Memory to Session, existing `Document` records, embeddings, summaries, and metadata in the Vector Store **keep their own separate lifecycle**.

~~~mermaid
flowchart TD
    L["Legacy Chat Memory"] --> M["Session migration"] --> S["Session events"]
    L --> V[("Existing Vector Store")]
    S --> I["Policy-aware indexing worker"] --> N[("New Vector Store version")]
    V --> C["Reconcile sourceId/sourceVersion"]
    N --> C
    C --> R["Retriever with ACL + indexVersion"]
~~~

If both old and new pipelines index the same message during dual-write, similarity searches can return **duplicates**, wasting `topK` slots and increasing token costs.

### 17.2. Provenance for Semantic Memory

**Application-defined** fields:

~~~text
tenantId
sourceConversationId
sourceEventId
sourceVersion
originBackend = legacy | session
policyVersion
visibility = active | deleted
embeddingModelVersion
indexVersion
~~~

Never assume Spring AI backends auto-populate these fields. If legacy vector documents lack source IDs, you cannot invert embeddings back to original events; reindex from authorized text sources or document the limitation.

### 17.3. Switching Embedding Models Is a Separate Migration

Changing embedding models alters dimensions, normalization, and similarity scores. Never mix incompatible vectors in one index. To reindex:

1. Create a new collection/index version with matching dimensions and distance metric.
2. Reindex **only** non-deleted, authorized data carrying source metadata.
3. Enforce idempotency by `sourceId + indexVersion`.
4. Run shadow retrieval and measure Recall@K and groundedness on an authorized corpus.
5. Verify tenant filters and deleted-source handling on both indexes.
6. Cut over retrievers per cohort with a revert path.
7. Clean up the old index per retention/rollback policy.

### 17.4. Never Import Summaries as Original User Utterances

Summaries or distilled facts in a Vector Store **are not** verbatim `UserMessage`/`AssistantMessage` turns. Importing a summary as a `USER` event makes the target present summarized prose as actual user speech. Preserve provenance and feed semantic memories via the appropriate retriever without corrupting transcripts.

---

## 18. Post-Cutover Incident Runbook

### 18.1. Bot Reports "Forgot the Conversation"

~~~mermaid
flowchart TD
    A["User reports lost context"] --> B["Verify permissions + publicConversationId"]
    B --> C{"Routed OLD or NEW?"}
    C -->|OLD| D["Check legacy repository/key"]
    C -->|NEW| E{"Session ACTIVE and mapping valid?"}
    E -->|No| F["Stop routing to unready target"]
    E -->|Yes| G{"Full event log has imported events?"}
    G -->|No| H["Check importer/checkpoint/datasource"]
    G -->|Yes| I{"Active view has expected messages?"}
    I -->|No| J["Check window/compaction/TTL"]
    I -->|Yes| K["Check SessionAdvisors/tool loop/prompt"]
~~~

Never restore a database before verifying which ID the route used, which source applied, and whether Session holds events. An empty target session alongside a populated legacy DB signals incomplete migration or routing, not necessarily lost source data.

### 18.2. Duplicates After Retry

**Symptom:** Running the importer a second time increases message event counts.

**Likely causes:** Importer generated fresh `SessionEvent.id` values, used unstable source ordinals, or merged overlapping sources.

**Resolution:** Halt publishing the affected cohort, inspect stable ID mappings and journals, and reconcile against the manifest. Never delete arbitrary rows from an append-only log referenced by compaction boundaries. For unactivated targets, rebuild sessions cleanly from verified snapshots; for active targets, design a fix-forward repair protecting new turns.

### 18.3. Out-of-Order Messages After 1.x → 2.0 Backfill

When low-precision source timestamps collided, SQL cannot guess who spoke first. Look for a secondary source ordinal or transcript; if none exists, mark `ORDER_AMBIGUOUS` and apply an approved policy rather than asking an LLM to guess chronology and labeling it "restored verbatim."

### 18.4. Rollback After NEW Received Fresh Turns

Flipping a flag back to `OLD` without replaying new turns causes a second "lost history" incident. When legacy stores lack full tool calls/results, reverse migration will be lossy. Keeping the target read-only and fixing forward may be safer than reverting; decide this in the release plan before turning on canaries.

### 18.5. Incident Reports Without Raw Content

Include: app version, repository class, schema version, manifest ID, checkpoint, counts, mismatch types, cutover watermark, route state, retry counts, error categories, and remediation decisions. Never dump full prompts, event payloads, or secrets into logs or unauthorized incident channels.

---

## 19. Eight Hands-On Exercises

### Exercise A — Pre-Migration Inventory

Create two synthetic tenants with two conversations each, plus one expired conversation and one deleted conversation. Build a manifest listing source, owner/tenant, retention, permitted message counts, target, and state.

**Pass when:** scope reconciles cleanly without exposing real user data.

### Exercise B — Backfilling sequence_id

Use a test PostgreSQL DB with Spring AI 1.x schema and tied timestamps. Back up, add and backfill `sequence_id` per 2.0 migration guidance, check for nulls/duplicates/ordering, and handle ambiguous chronology.

**Pass when:** zero data is dropped and tied timestamps are never falsely claimed to have guaranteed true order.

### Exercise C — Importing a Conversation to Session

Set up JDBC `SessionService` and a target mapping. Convert fixture User/Assistant messages into `SessionEvent` records with stable IDs; read back via `EventFilter.all()` and verify roles, ordering, owner, and TTL.

**Pass when:** running the import twice produces zero duplicates.

### Exercise D — Retrying After Partial Failure

Simulate 5 messages where the importer crashes after 3 events. Restart and retry using the journal and stable IDs, verifying final count = 5. Also test a target ID colliding with another tenant's session.

**Pass when:** incomplete sessions are never published and data never mixes.

### Exercise E — Canary with Target Writes and Rollback

Move a synthetic conversation `OLD → NEW`, send two new turns, then simulate a rollback decision. Design a reverse replay or fix-forward path without re-running tools.

**Pass when:** flags never flip blindly and new messages are not lost.

### Exercise F — Tools, Compaction, and Streaming

Use a realistic transcript fixture containing synthetic tool calls/results; import in order, run compaction, and compare full log vs. active view. Test stream cancellation before final commit.

**Pass when:** zero fake tool events are invented and uncommitted streams are never reported as persisted.

### Exercise G — Vector Store and Erasure Requests

Index two versions of a source carrying `sourceEventId`. Detect duplicates, run cross-tenant query tests, delete a conversation while an indexing job is running, and verify tombstones block late upserts.

**Pass when:** zero unauthorized documents leak and deleted data never resurrects.

### Exercise H — Two JVMs, One PostgreSQL

Import in process A, stop A, boot B against the same DB, read back event IDs/roles/order, and run a follow-up turn through `SessionAdvisors`. Point a test profile for B at the wrong DB to verify smoke tests catch it.

**Pass when:** durability is proven across distinct app lifecycles rather than a shared in-memory bean.

---

## 20. Common Upgrade Mistakes That Lose Data

**"Changing dependencies moves the data automatically."**  
No. `spring-ai-starter-model-session-jdbc` creates a new repository/`SessionService`; it does not import from `SPRING_AI_CHAT_MEMORY`.

**"JDBC is durable, so migration cannot lose data."**  
Durable backends still lose data via mismatched schemas, missing DDL, transaction rollbacks, `sequence_id` bugs, or erroneous retention/cleanup scripts.

**"Having `sequence_id` means historical order was restored accurately."**  
Not when the source had tied timestamps and no reliable ordinal. Backfilling creates a deterministic target order; it cannot reconstruct unrecorded history.

**"`MessageWindowChatMemory` is a full transcript archive."**  
No. It manages a context window; evicted older messages may already be gone from the repository. Use a dedicated archive for full transcripts.

**"Session will re-import every historical tool call."**  
Not if the legacy repository filtered them out. Session supports storing tool events, yet cannot invent events missing from the source.

**"Summaries can be imported as original `UserMessage` turns."**  
No. Summaries are derived data requiring provenance; turning them into user messages falsifies history.

**"A new session with the same ID grants access automatically."**  
No. Conversation/session IDs are keys only. Services must still verify principal, tenant, owner/membership, `READ`/`WRITE`, and status.

**"Calling `findOrCreate` guarantees the existing session belongs to the right owner."**  
No. If the target ID already exists, the service returns it; the importer must verify metadata/mappings and ownership before appending.

**"Retrying with a fresh random event ID is still idempotent."**  
No. `appendEvent` is a no-op only when the **same committed ID is reused** in the same session; a new ID writes a new event.

**"Missing from active view means deleted from the full log."**  
No. Compaction hides events from prompts while keeping them in the event log until deletion or expiry per policy.

**"Dual-write automatically wraps both stores and the model in one ACID transaction."**  
No. You need journals/checkpoints and partial-write handling; separate stores and LLM calls do not share a distributed transaction.

**"A 50% random request feature flag makes a good canary."**  
Not for multi-turn chats: one conversation bounces between old and new and "forgets." Route consistently by fixed conversation/cohort.

**"Rollback just means switching routing back to old."**  
False once the target recorded new turns. You need reverse replay or a fix-forward / read-only plan.

**"We can re-run the model to regenerate old replies."**  
No. Replies can diverge and tools can fire side effects a second time.

**"Migrating to Session migrates the Vector Store too."**  
No. Semantic indexing, embeddings, versions, ACLs, and deletion requests are separate pipelines.

**"Import deleted records too so counts reach 100%."**  
That violates policy. Coverage counts only **eligible** records, and tombstones must block late workers.

**"InMemorySessionRepository unit tests prove production persistence."**  
No. You need JDBC integration tests where a fresh JVM/replica reads back committed data.

**"Identical answer quality proves the migration succeeded."**  
Not necessarily. LLMs can guess right without history; run deterministic source/target readbacks and ACL tests.

---

## 21. Migration Release Checklist

### 21.1. Before Writing Code

- [ ] Locked source and target versions of Spring AI, Spring Boot, JDK, DB drivers, and BOM.
- [ ] Clarified whether upgrading Chat Memory schema or migrating fully to Session.
- [ ] Verified exact legacy starter, Session starter, Java packages, and properties per version.
- [ ] Inventoried all repositories, transcripts, Vector Stores, summaries, caches, queues, and backups.
- [ ] Built manifest of conversations, source/target IDs, counts, versions, and states.
- [ ] Defined owner/tenant/ACL rules for `READ`/`WRITE`/`DELETE`/`SHARE`.
- [ ] Selected canonical source per event type, avoiding duplicate transcript/memory imports.
- [ ] Documented evicted history, missing tool events, ambiguous timestamps, and unsupported media.
- [ ] Locked retention, deleted/tombstoned records, redaction policies, and consent/legal bases.
- [ ] Approved downtime, budgets, SLOs, and rollback windows.

### 21.2. Schema and Importer Readiness

- [ ] Verified source backup actually restores, not just file existence.
- [ ] 1.x → 2.0: `sequence_id` backfill passed per-conversation null/duplicate/order checks.
- [ ] Session JDBC has `AI_SESSION`, `AI_SESSION_INDEX`, and `AI_SESSION_EVENT` per target migration version.
- [ ] `initialize-schema=always` is NOT enabled on populated production DBs.
- [ ] Runtime `SessionService` binds to `JdbcSessionRepository`, with no silent in-memory fallback.
- [ ] Public conversation → legacy key / target session ID mapping is durable and tenant-safe.
- [ ] Importer validates owner, tenant, TTL, and deletion status before creating/writing.
- [ ] Normalized roles, order, timestamps, and metadata with provenance; zero fabricated tool events.
- [ ] Stable event IDs issued and persisted durably; retries produce zero duplicates.
- [ ] Partial imports tracked via checkpoints/journals; incomplete sessions never published.
- [ ] Evaluated `SystemMessage`: kept in app config or persisted under explicit opt-in policy.
- [ ] Verified serializers across real message, media, and tool types.
- [ ] Enforced write/compaction blocking or version fencing during import.

### 21.3. Testing and Cutover

- [ ] Unit tests cover importer, replay, bad input, cross-tenant isolation, and deletion races.
- [ ] Integration tests cover JDBC and two distinct JVMs/replicas.
- [ ] Reconciled roles, source ordinals, event IDs, counts, metadata, and versions.
- [ ] Verified full event log separately from active view in Session tests.
- [ ] Fake `ChatModel` tests verify Advisor wiring and prompt assembly.
- [ ] Follow-up corpus tests evaluate real conversational behavior.
- [ ] Tested tool loops, concurrent appends, stream cancel/error, and compaction.
- [ ] Verified Vector Store metadata, filters, and `sourceVersion` independently.
- [ ] Prevented double-indexing while both old and new pipelines exist.
- [ ] Cutover routes deterministically per conversation, never randomly per request.
- [ ] Drained or fenced in-flight requests prior to routing switch.
- [ ] Canary ramps only after passing data, security, and performance thresholds.
- [ ] ACL violations or deleted-data resurrection treated as hard stop-release triggers.

### 21.4. Post-Cutover

- [ ] Reconciled every in-scope conversation and documented approved exceptions.
- [ ] Monitored p95/p99 latency, token usage, DB storage, errors, and import mismatches.
- [ ] Verified zero raw prompts, histories, or sensitive metadata leak into metrics or debug logs.
- [ ] Tested rollback after target-side events exist, or explicitly documented no auto-rollback.
- [ ] Protected legacy data under retention during the rollback window.
- [ ] Retired legacy jobs, indexes, caches, and exports once past deadline per policy.
- [ ] Confirmed intermediate backups/exports were purged on schedule.
- [ ] Updated runbooks, data-lineage diagrams, and regression tests for future upgrades.
- [ ] Never claimed data is "fully erased" while valid retention copies remain.

---

## 22. Self-Assessment Questions

1. Distinguish a 1.x → 2.0 schema upgrade from a ChatMemory → 2.1 Session Memory migration in terms of storage location.
2. What problem with `timestamp` in JDBC Chat Memory does `sequence_id` solve?
3. Why can backfilling from tied timestamps not guarantee true chronological order?
4. Does `JdbcSessionRepository` automatically read `SPRING_AI_CHAT_MEMORY`?
5. Which three core tables does 2.1 Session JDBC require?
6. How does `SessionEvent` differ from `Message` in ID, timestamp, event type, and metadata?
7. What is the difference between `getActiveMessages` and `getEvents(id, EventFilter.all())`?
8. Does compaction delete stored messages from the Session event log?
9. Why should a windowed Chat Memory not be used as a full transcript source?
10. Why cannot tool calls omitted by a legacy repository be reconstructed during migration?
11. Which fields can an import record carry to preserve provenance, authorization, and order?
12. Does `findOrCreate` prove an existing session belongs to the right tenant?
13. Why are stable event IDs critical when an importer retries?
14. What should you do when `appendEvents` returns false due to a version change?
15. How do you prevent a target session in `IMPORTING` state from reaching `ChatClient`?
16. Can Snapshot + CDC recover messages already evicted by a window?
17. Does dual-writing to two stores automatically wrap the model call in one ACID transaction?
18. Why is rollback harder after Session receives new events than before cutover?
19. Why must you never re-call the model to regenerate historical assistant replies?
20. How do you detect that tenant B's conversation was mistakenly imported into tenant A's session?
21. Why must you separate data fidelity from behavioral fidelity?
22. What test design proves data survives a real JVM restart?
23. How do you test an interrupted mid-stream request without reporting false write success?
24. Should data tombstoned after a snapshot be imported to reach 100% count?
25. Is `VectorStoreChatMemoryAdvisor` automatically deprecated when Session Memory replaces Chat Memory?
26. Does switching embedding models require reindexing and re-evaluating retrieval?
27. During canary rollout, should routing randomize per request or stay fixed per conversation? Why?
28. Which metric labels must be avoided due to PII or high cardinality?
29. Can a single cross-tenant violation in canary be ignored because the rate is small?
30. When new tool events cannot be reverse-migrated to a legacy backend, how should rollback be handled?

**Reference answers:** (1) adding a column in the same table vs. moving to three Session tables; (2) deterministic per-conversation ordering; (3) source lacks ordering information; (4) no; (5) `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT`; (6) events carry identity, session, time, and type; (7) active prompt view vs. full log; (8) no; (9) eviction; (10) data was never stored; (11) source ID, ordinal, role, trusted timestamp, policy; (12) no; (13) replay no-op; (14) reload, recompute, bounded retry; (15) durable state + router check; (16) no if source did not keep them; (17) no; (18) new writes live only in target; (19) answers may diverge and tools can fire side effects; (20) ACL + mapping tests; (21) stored data vs. model quality; (22) two separate processes sharing one DB; (23) terminal signals + readback; (24) no; (25) no; (26) likely yes, depending on dimensions/model; (27) per conversation, to avoid bouncing backends mid-chat; (28) email/UUID/prompt; (29) no — immediate halt signal; (30) fix forward / read-only or designed reverse replay, never blind flag flips.

---

## 23. Official Version-Specific Documentation

- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API changes, dependencies, Boot compatibility, and deprecation notices.
- [Spring AI — 2.0 Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): `sequence_id`, timestamp metadata, PostgreSQL schema migration, module/package changes, and Advisor order.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): Chat Memory → Session mapping table, starter/API names, and note that stores do not share tables. SNAPSHOT paths serve as reference only; match the stable 2.1.0 branch of your build.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemoryRepository`, `MessageWindowChatMemory`, JDBC/Redis, and tool-message limits.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event logs, active views, `SessionService`, and `SessionAdvisors`.
- [Spring AI — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): `SessionEvent`, ordering, TTLs, turns, idempotency, and optimistic concurrency.
- [Spring AI — Session JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): three tables, dialect/schema scripts, `initialize-schema`, constraints, and append semantics.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, context keys, and tool-loop behavior.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): custom events, decorators, and `SessionService` customization.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): documents/indexes, metadata filters, cleanup, and embedding storage.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loops and conversation history.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): profiles, precedence, secrets, and environment handling.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html): schema management and Flyway/Liquibase migrations.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): DB integration tests isolated from the app JVM.
- [OWASP — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-level permission checks before reading or migrating conversations.

### Key Takeaway

**A memory mechanism upgrade is complete only with proof that data migrated accurately, reads back accurately, and stays scoped to authorized users.** For Spring AI, 1.x → 2.0 JDBC requires a `sequence_id` migration, while Chat Memory → Session Memory 2.1 migrates data between **two distinct storage models**, not just renaming Advisors. Inventory canonical sources, preserve provenance/roles/ordering, never fabricate lost events, use stable event IDs and checkpoints for retries, honor retention/tombstones, roll out cutovers per conversation, measure canaries, and prepare rollback **before** opening writes on the target. Finally, keep persistence/restart readbacks, security tests, and follow-up question quality separate — never treat a single plausible model reply as sole proof.
