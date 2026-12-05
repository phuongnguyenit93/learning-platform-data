# Conflicts Between Conversation Deletion and In-Flight Requests

> **Chapter:** Data Consistency  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Focus:** Resolving race conditions when deleting a conversation while `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, Memory Advisors, Vector Stores, or tools are still processing. Designing deletion barriers, preventing late writes, and managing consistency and personal data.

## 1. Problem: A Deleted Conversation Reappears

A programming student is chatting with a Spring AI assistant:

1. **10:00:00:** the user sends request R1 "Analyze this Java code snippet."
2. The backend reads C1 history from `ChatMemory` and calls the model. Generating the reply takes several seconds.
3. **10:00:03:** the user clicks "Delete conversation C1."
4. The backend calls `chatMemory.clear("C1")` and returns "Deleted."
5. **10:00:07:** model call R1 completes; `MessageChatMemoryAdvisor` writes the user/assistant pair back under the same C1.
6. C1 has messages again, or fragments of C1 keep appearing in semantic search.

**Both the delete command and the write command may succeed**, yet the end result violates the user's intent. This is a **late write / resurrection** bug—an older worker writes data after write permission was revoked.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant API as API
    participant Client as ChatClient
    participant Mem as ChatMemoryRepository
    participant Model as ChatModel
    User->>API: POST /conversations/C1/messages (R1)
    API->>Client: Invoke model
    Client->>Mem: Read history C1
    Mem-->>Client: [U1,A1]
    Client->>Model: Prompt + history
    User->>API: DELETE /conversations/C1
    API->>Mem: Delete messages C1
    Mem-->>API: Success
    API-->>User: Deleted confirmation
    Model-->>Client: R1 completes
    Client->>Mem: Save U2/A2 under C1
    Note over Mem: C1 data resurrected
~~~

**This is not a mismatched conversation ID bug.** R1 uses the exact right C1, yet the system lacks a mechanism to block stale-turn writes after C1 has been deleted.

### Lesson Objectives

After this lesson, you will be able to:

1. Distinguish logical deletion, physical deletion, tombstones, and user-facing deletion outcomes.
2. Identify conflicts between `DELETE` and in-flight requests, streams, tools, and retrieval jobs.
3. Design `ACTIVE → DELETING → DELETED` states and fencing tokens/epochs.
4. Guarantee no late writes bypass the deletion barrier, including through Memory Advisors.
5. Apply transactions, row locks, or optimistic concurrency control in the right places.
6. Coordinate data deletion across JDBC, Vector Stores, files, caches, event logs, and backups.
7. Handle streaming, cancellation, retries, and tool side effects.
8. Test race conditions deterministically with latches/barriers instead of random `Thread.sleep`.
9. Separate the responsibilities of `ChatMemoryRepository` from authorization catalogs and conversation lifecycles.
10. Choose data models, APIs, telemetry, and recovery mechanisms when deletion only partially completes.

## 2. Types of Conflicts That Commonly Appear

| Scenario | Operation Order | Consequence |
| --- | --- | --- |
| **Late write** | R1 reads → DELETE → R1 saves reply | Conversation reappears |
| **Stale response** | R1 reads content → DELETE → R1 replies | Deleted data still reaches the client |
| **Lost update** | R1/R2 read same snapshot → each calls `saveAll` | One turn is overwritten |
| **Reindex** | Delete C1 vectors → old embedding job writes back | Semantic memory "resurrects" |
| **Tool side effect** | Schedule tool → DELETE → tool updates external system | Chat deletion cannot undo external effect |
| **Post-delete retry** | DELETE → retry of old POST | Writes back if API auto-creates IDs |
| **Scope mix-up** | Delete public ID without tenant filter | Accidental deletion or cross-user leakage |

To reason about ordering, define three timestamps:

- `t_start`: when request R1 begins.
- `t_barrier`: when the backend **commits write-revocation state** for C1.
- `t_purge`: when related data stores finish purging content per policy.

If `t_start < t_barrier < t_response`, R1's response **must not be written back** to C1. While `t_barrier < t_purge`, the conversation may still be **deleting**, even though all regular requests must already be blocked.

### 2.1. Cancellation Alone Is Not Enough for Correctness

Cancelling an HTTP request or calling `Future.cancel(true)` / `Flux.cancel()` helps save work, yet:

- The provider may have already received the prompt and continue generating.
- Other workers do not see in-memory cancel flags on the current instance.
- A tool may have already modified an external system before the cancel signal arrived.
- Retries or late callbacks can still reach the repository save path.

**Cancellation is a work-reduction mechanism; a durable write barrier is what protects correctness.**

## 3. Invariants of a Safe Deletion Operation

A sound design should maintain these invariants:

1. Any conversation no longer `ACTIVE` **rejects new requests**.
2. Every write verifies permissions **at commit time**, not only at start time.
3. An old request returning after deletion must never claim success like a valid turn.
4. Deleting from `ChatMemoryRepository` does not automatically delete from Vector Stores, files, caches, or event logs.
5. Repeated deletes must be idempotent; retries must never recreate data.
6. Never reuse a conversation ID for a new thread after the old thread is deleted.
7. Every writer—`ChatClient` Advisors, ingestion jobs, summary jobs, tool callbacks—must obey the same barrier.
8. Deleting one conversation must never delete RAG documents shared with other tenants.
9. Conversation access permissions must be checked before reading, deleting, or writing.
10. External actions already committed do not automatically roll back when deleting a chat.

**Spring AI-specific note:** `ChatMemory.clear(conversationId)` clears memory entries for that ID. It is **not** a lifecycle state machine, authorization check, or in-flight request coordinator.

### 3.1. "Deletion Succeeded" Has Multiple Levels

| Commitment Level | What Is Complete | What Cannot Be Claimed Yet |
| --- | --- | --- |
| Delete request accepted | `DELETING` barrier committed; new requests/writes blocked | All vectors, files, and backups purged |
| Removed from online stores | Active data purged and verified | Out-of-band backups still hold data per retention |
| Retention lifecycle complete | Derived sources and backups processed per policy | Provider that already received prompt never saw data |

Never return "permanently deleted everywhere" when you have only called `clear(id)`.

## 4. `ACTIVE`, `DELETING`, `DELETED`, and Tombstones

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Create conversation
    ACTIVE --> DELETING: Delete request accepted
    DELETING --> DELETING: Retry purging data stores
    DELETING --> DELETED: Active-store purge complete
    DELETED --> [*]: Clean metadata per retention
~~~

| State | Open / Send New Message | Commit Old Request Result | Normal History Read |
| --- | --- | --- | --- |
| `ACTIVE` | Per ACL | If epoch/revision still valid | Per ACL |
| `DELETING` | **Rejected** | **Rejected** | **Rejected** |
| `DELETED` | **Rejected** | **Rejected** | **Rejected** |

A **tombstone** is a durable record indicating the ID has been revoked. If you delete the catalog row immediately and some code path behaves like "missing ID means create new," an old request can recreate the deleted thread. Retain tombstones or revoked-ID lists long enough to fend off retries and late jobs, aligned with retention policy.

### 4.1. Calling `clear` Alone Is Insufficient

~~~java
// UNPROTECTED: do not use as a production delete workflow.
public void delete(String id) {
    chatMemory.clear(id);
}
~~~

Even if `clear` runs inside a transaction, request R1 finishing in a **later transaction** can still `add` messages under the same ID. A delete transaction **does not prevent future writes** to a key.

### 4.2. Stable Yet Non-Reusable IDs

A user can open multiple conversations, each with a distinct ID. Once C1 is deleted, never silently reuse C1 for a new chat, even if a frontend retries `POST /C1/messages` after a network glitch. When a user deliberately starts a new thread, issue a brand-new C2.

## 5. Epoch and Revision: Two Distinct Checks

Recommended catalog fields:

- `conversationId`: non-reusable UUID.
- `tenantId` / `ownerUserId`: authorization scope.
- `state`: lifecycle state.
- `epoch`: **fencing token** for a lifecycle; incremented on deletion/revocation.
- `revision`: content version number; incremented on message commit or state change.
- `next_sequence`: monotonic append counter, independent of wall-clock timestamps.

| Field | What Bug It Blocks | When It Changes |
| --- | --- | --- |
| `state` | Blocks reads/writes on deleted conversations | Changes on lifecycle transitions |
| `epoch` | Rejects requests holding tokens from a revoked lifecycle | Incremented on delete/revocation |
| `revision` | Detects two concurrent turns reading the same snapshot | Incremented on writes or state changes |
| `next_sequence` | Guarantees unique, non-overlapping event order | Allocated inside transaction |
| `ownerUserId` / `tenantId` | Authorization and isolation | Managed by auth layer |

Request R1 receives `epoch=12, revision=31` at start. When committing the response, if the catalog is `DELETING`, `epoch=13`, or revision changed, the commit must fail per policy.

### 5.1. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE app_conversation (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_user_id UUID NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    epoch BIGINT NOT NULL DEFAULT 1,
    revision BIGINT NOT NULL DEFAULT 0,
    next_sequence BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delete_requested_at TIMESTAMPTZ,
    deleted_at TIMESTAMPTZ,
    CHECK (state IN ('ACTIVE', 'DELETING', 'DELETED')),
    CHECK (epoch > 0),
    CHECK (revision >= 0),
    CHECK (next_sequence > 0)
);

CREATE INDEX idx_conversation_owner
    ON app_conversation (
        tenant_id, owner_user_id, state);
~~~

Event log table if the application stores full events:

~~~sql
CREATE TABLE app_conversation_event (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    conversation_id UUID NOT NULL
        REFERENCES app_conversation(id),
    sequence_no BIGINT NOT NULL,
    turn_id UUID NOT NULL,
    role VARCHAR(16) NOT NULL,
    body_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, conversation_id, sequence_no)
);

CREATE INDEX idx_conversation_event_order
    ON app_conversation_event (
        tenant_id, conversation_id, sequence_no);
~~~

This is an **application-designed schema**, not the schema of `JdbcChatMemoryRepository` or `SessionRepository`. Add migrations, transactions, and appropriate constraints; in particular, `body_json` can contain personal data, so enforce ACLs and retention.

### 5.2. Distinguishing Version Conflicts from Deletion Conflicts

If two turns both start at `revision=31`, the first commits and bumps revision to 32. The other must **retry against the updated history**, rather than writing a result generated from snapshot 31 as if nothing changed.

If a turn starts at `epoch=12` while deletion bumps epoch to 13 and transitions state to `DELETING`, that turn **must never retry on ID C1**. That is not a conflict resolvable by re-calling the LLM.

## 6. The Write Gate Must Sit at Transaction Commit

A long model call and a short database transaction serve different purposes. Follow this sequence:

~~~mermaid
sequenceDiagram
    autonumber
    participant R as Request R1
    participant DB as Conversation Store
    participant LLM as ChatModel
    participant D as Delete API
    R->>DB: Read snapshot (epoch 12, revision 31)
    DB-->>R: History + token
    R->>LLM: Model call without holding DB lock
    D->>DB: ACTIVE -> DELETING, epoch 13
    DB-->>D: Tombstone committed
    LLM-->>R: Assistant response
    R->>DB: Commit with expected epoch 12, rev 31
    DB-->>R: REJECTED (deleted)
    Note over R: Never write U/A or return success
~~~

If the request commits **before** deletion commits, deletion must purge the newly added messages too. Only two valid orderings exist:

~~~text
A. DELETE wins:
   DELETE sets DELETING, bumps epoch
   -> R1 response finishes
   -> R1's write is rejected

B. R1 write wins:
   R1 commits U/A messages
   -> DELETE sets DELETING
   -> cleanup purges R1's U/A too
~~~

Never permit a third ordering: DELETE confirms writes are blocked, yet R1 still inserts messages afterward.

### 6.1. CAS (Compare-and-Swap) in a Write Transaction

~~~sql
BEGIN;

UPDATE app_conversation
SET revision = revision + 1
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :owner_id
  AND state = 'ACTIVE'
  AND epoch = :expected_epoch
  AND revision = :expected_revision;

-- MUST check updated row count here.
-- If 0 rows: ROLLBACK, never INSERT any messages.
-- If 1 row: proceed to write messages in the SAME transaction.

INSERT INTO app_conversation_event (
    event_id, tenant_id, conversation_id,
    sequence_no, turn_id, role, body_json
) VALUES (
    :user_event_id, :tenant_id, :conversation_id,
    :user_sequence, :turn_id, 'USER', :user_json
);

INSERT INTO app_conversation_event (
    event_id, tenant_id, conversation_id,
    sequence_no, turn_id, role, body_json
) VALUES (
    :assistant_event_id, :tenant_id, :conversation_id,
    :assistant_sequence, :turn_id, 'ASSISTANT', :assistant_json
);

COMMIT;
~~~

This illustrates the rule that **state + epoch + revision + event writes must be atomic**. `sequence_no` must also be uniquely allocated via row lock/counter inside the transaction, never from local clocks or variables. Failing to check the updated row count before `INSERT` renders the guard useless.

### 6.2. Row Locks and Operation Ordering

A cleaner way when allocating sequences:

~~~sql
BEGIN;

SELECT state, epoch, revision, next_sequence
FROM app_conversation
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :owner_id
FOR UPDATE;

-- Verify:
-- state = ACTIVE
-- epoch = expectedEpoch
-- revision = expectedRevision
-- If mismatch: ROLLBACK.

-- INSERT user event with sequence_no = next_sequence
-- INSERT assistant event with sequence_no = next_sequence + 1

UPDATE app_conversation
SET revision = revision + 1,
    next_sequence = next_sequence + 2
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :owner_id;

COMMIT;
~~~

When both deletion and writes acquire a **row lock on the conversation row**:

- If DELETE locks first, the subsequent write sees `DELETING` and aborts.
- If the write locks first, DELETE waits until the write transaction commits, then sets `DELETING` and cleanup sees the committed data.
- Two concurrent writers sharing a snapshot collide on revision mismatch instead of overwriting each other.

This is a **transaction within the same database/connection transaction manager**. Never assume atomicity if events also write to a Vector Store, Redis, or a separate data source.

### 6.3. Never Hold a DB Transaction While the Model Runs

Avoid:

~~~java
@Transactional
public String ask() {
    // SELECT app_conversation FOR UPDATE
    // Call ChatClient: may take many seconds
    // Save messages and COMMIT
    return answer;
}
~~~

A transaction spanning a network/provider call ties up connections and locks, raising contention, timeouts, and deadlock risks. Deletions can stall just because a single request is streaming thousands of tokens.

**Safe pattern:** read snapshot in a short transaction → call the model **outside any transaction** → open a short transaction to check state/epoch/revision and either commit or reject.

## 7. Java: Separating the Model Call from the Guarded Commit

To make responsibilities explicit, this lesson defines a custom `GuardedConversationStore` interface—not a built-in Spring AI interface.

### 7.1. Domain Types

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.messages.Message;

public record Actor(UUID tenantId, UUID userId) {
}

public record ConversationSnapshot(
        UUID conversationId,
        long epoch,
        long revision,
        List<Message> history) {
}

public enum CommitResult {
    COMMITTED,
    STALE_REVISION,
    DELETED_OR_FORBIDDEN
}

public interface GuardedConversationStore {

    // Authorize before reading + return immutable snapshot.
    ConversationSnapshot readActive(
            Actor actor, UUID conversationId);

    // Re-check state/epoch/revision at commit,
    // persisting both user and assistant as one unit.
    CommitResult commitTurn(
            Actor actor,
            ConversationSnapshot snapshot,
            UUID turnId,
            String question,
            String answer);
}
~~~

**Critical contract:** `commitTurn` must check and write within one transaction or equivalent atomic mechanism. Implementing it as two separate calls `isActive()` and `saveAll(...)` **violates** this contract.

### 7.2. Using `ChatClient` Without an Auto-Writing Memory Advisor

In this fencing lab, wire a dedicated `ChatClient` for the manually managed path:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GuardedChatConfiguration {

    @Bean("guardedChatClient")
    ChatClient guardedChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem(
                        "You are a Java tutor. Answer in English.")
                // Do NOT attach MessageChatMemoryAdvisor to this client.
                .build();
    }
}
~~~

The service calls the model once, then reports success only if the guarded store commit succeeds:

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class GuardedConversationService {

    private final GuardedConversationStore store;
    private final ChatClient chatClient;

    public GuardedConversationService(
            GuardedConversationStore store,
            @Qualifier("guardedChatClient") ChatClient chatClient) {
        this.store = store;
        this.chatClient = chatClient;
    }

    public String ask(
            Actor authenticatedActor,
            UUID conversationId,
            UUID turnId,
            String question) {

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "Question must not be blank");
        }

        ConversationSnapshot snapshot =
                store.readActive(authenticatedActor, conversationId);

        // Read history from the authorized snapshot.
        // This ChatClient has NO auto-writing Memory Advisor.
        String answer = chatClient.prompt()
                .messages(snapshot.history())
                .user(question)
                .call()
                .content();

        CommitResult result = store.commitTurn(
                authenticatedActor,
                snapshot,
                turnId,
                question,
                answer);

        return switch (result) {
            case COMMITTED -> answer;

            case STALE_REVISION ->
                    throw new ResponseStatusException(
                            HttpStatus.CONFLICT,
                            "Conversation changed; retry with fresh history");

            case DELETED_OR_FORBIDDEN ->
                    throw new ResponseStatusException(
                            HttpStatus.NOT_FOUND,
                            "Conversation no longer accessible");
        };
    }
}
~~~

**Important boundaries of this example:**

- Derive `Actor` from a trusted principal/tenant, never from client-supplied fields.
- `readActive` must genuinely verify permissions and state, not just fetch history by ID.
- `snapshot.history()` is an ordered, message/token-bounded copy; never hold shared mutable references in RAM.
- Never wrap all of `ask(...)` in `@Transactional`.
- `turnId` acts as an idempotency key; mint/validate it at the API layer and store it in the event store to prevent duplicate retries.
- If `revision` changed due to another request, never return an answer built from the stale snapshot as committed; require retry or serialize turns.
- If C1 was deleted, never retry `ask` on that ID.
- Even without a Memory Advisor, `ChatClient` might carry tool/RAG Advisors; guard their side effects too.
- This is a **custom store architecture**, not wrapping default `JdbcChatMemoryRepository` and assuming fencing happens automatically.

### 7.3. When Using `ChatMemory` in a Manual Path

The read layer can call `chatMemory.get(memoryKey)` after verifying permissions; the write layer **must never** call `chatMemory.add` outside a guarded transaction or non-atomically after a CAS check succeeds.

If the backend must keep using `MessageWindowChatMemory`, wrap all `ChatMemoryRepository.saveAll` calls in an adapter sharing the same barrier and transaction, or migrate to an application-managed log/view model.

**Never mix two writers:** once using the manual write service above, never attach an auto-writing `MessageChatMemoryAdvisor` to that `ChatClient` for the same conversation.

## 8. Why Can a Memory Advisor Perform Late Writes After a Model Call?

Spring AI provides `MessageChatMemoryAdvisor` to automatically fetch and update history on every call:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient memoryClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory)
                        .build())
        .build();
~~~

Passing the ID on the call:

~~~java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = memoryClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID,
                verifiedMemoryKey))
        .call()
        .content();
~~~

The Advisor reads history before the model runs and updates memory in its post-response lifecycle. In Spring AI 2.1, the default Memory Advisor sits **outside the tool loop** and typically saves user and final assistant responses rather than all intermediate tool messages.

### 8.1. Anti-Pattern: Checking Only Before Calling `ChatClient`

~~~java
if (!conversationService.isActive(conversationId)) {
    throw new IllegalStateException("Deleted");
}

String answer = memoryClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, memoryKey))
        .call()
        .content();  // Advisor may write before caller receives answer.
~~~

Between `isActive(...)` and the Advisor's save, a delete request may commit. Re-checking `isActive()` **after** `content()` returns is too late to stop the Advisor's own write.

### 8.2. Principled Approaches

| Approach | When to Use | What Must Be Guaranteed |
| --- | --- | --- |
| **Manual history + guarded commit** (Section 7) | Need explicit control over ordering, writes, and deletion barriers | No Advisor writes outside the barrier |
| **Decorate/replace `ChatMemoryRepository`** | Want to keep legacy Memory Advisor APIs | All `saveAll` paths must be fenced at transaction commit |
| **Session Memory + guarded session service** | Need full durable event/turn/tool logs | Appends/deletes must coordinate with tombstone state |
| **Per-conversation queue/lease** | Want full-turn serialization | Expired leases and old workers must be fenced, not just guarded by an in-RAM mutex |

A decorator that merely checks `isActive()` then calls `delegate.saveAll()` still has a gap if `DELETE` lands between those two calls. Likewise, `synchronized` on one Java instance never blocks writers on another instance.

### 8.3. Why Moving the Memory Advisor Inside the Tool Loop Won't Fix This

Moving the Memory Advisor inside the tool loop exposes it to more tool messages while **increasing the number of late-write opportunities**. It does not solve write revocation. Never substitute Advisor ordering for transactions and fencing.

## 9. `DELETE` API: Erect the Barrier Before Purging Data

A reliable API workflow uses two phases:

1. **Phase A — accept deletion and revoke write access:** transition `ACTIVE → DELETING`, increment `epoch`, and write an outbox event in a short transaction.
2. **Phase B — purge data:** delete history, vectors, attachments, and permitted copies; once active-store purge completes, mark `DELETED`.

~~~mermaid
flowchart TD
    D["DELETE /conversations/C1"]
    ACL["Verify owner/tenant"]
    BAR["Transaction: ACTIVE -> DELETING, epoch++"]
    OUT["Outbox: ConversationDeleteRequested"]
    W["Idempotent purge worker"]
    MEM["Delete ChatMemory / event log"]
    VS["Delete vectors for C1"]
    OBJ["Delete files/caches/summaries"]
    DONE["Mark DELETED"]
    D --> ACL --> BAR --> OUT --> W
    W --> MEM
    W --> VS
    W --> OBJ
    MEM --> DONE
    VS --> DONE
    OBJ --> DONE
~~~

Phase A SQL example:

~~~sql
BEGIN;

UPDATE app_conversation
SET state = 'DELETING',
    epoch = epoch + 1,
    revision = revision + 1,
    delete_requested_at = now()
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :owner_id
  AND state = 'ACTIVE';

-- If row count = 1: insert DELETE outbox event in the same transaction.
-- If row count = 0: inspect current permissions/state;
--   DELETING/DELETED -> idempotent response; unauthorized -> reject.

INSERT INTO app_outbox (
    event_id, aggregate_id, event_type, payload_json
) VALUES (
    :outbox_id, :conversation_id,
    'ConversationDeleteRequested', :payload
);

COMMIT;
~~~

**`app_outbox` is an application business table you must define.** This SQL shows the **successful UPDATE** branch; never execute `INSERT` if row count is 0. Enforce unique constraints and retry logic to avoid duplicate outbox entries.

### 9.1. Phase B: Purge Each Store Without Reopening Write Access

The purge worker reads `DELETING`, validates the job's tenant/conversation/epoch, and executes retryable steps:

- Delete messages from `ChatMemoryRepository` (if applicable).
- Delete C1's business event log/history.
- Delete C1-specific vector memories and uploaded documents.
- Delete caches, summaries, and files tied to C1.
- Record per-step status; retry if any store is temporarily unavailable.
- Transition to `DELETED` only after policy completion criteria are verified.

Throughout Phase B, all regular readers/writers remain blocked because C1 is **no longer `ACTIVE`**, even if messages momentarily remain in a slower backend.

### 9.2. Why Return 202 Instead of Immediate 204?

One API design:

| Result | Scenario |
| --- | --- |
| `202 Accepted` | Barrier committed; multi-store purge still running |
| `204 No Content` | Verifiable online deletion policy fully completed |
| `404 Not Found` | No accessible ID exists (or hiding existence) |
| `409 Conflict` | Per policy, an operation prevents immediate deletion; retry |
| `GET /deletion-requests/{id}` | Polls purge status without returning conversation contents |

No single HTTP convention fits every product, but **never report "everything deleted" before stores reach their committed purge state**.

## 10. Multi-Store Deletion: JDBC, Vector Store, and Business History

A Spring AI app may span multiple stores:

| Store | Typical Contents | How to Delete | Race to Prevent |
| --- | --- | --- | --- |
| `ChatMemoryRepository` | Messages in chat window | `ChatMemory.clear(id)` or repository API | Advisor writing after clear |
| `app_conversation_event` | Full application-owned history | Transaction/delete by tenant+conversation | In-flight appends, retries |
| `VectorStore` | Semantic memory embeddings or uploaded docs | `VectorStore.delete(Filter.Expression)` if supported | Late embedding/indexing jobs |
| `SessionRepository` | Session logs and views (Spring AI 2.1) | Session API, e.g. `SessionService.delete(id)` | Session Advisor appending post-delete |
| Cache | Prompt summaries, responses, retriever hits | Scoped or versioned eviction | Cache miss triggering rebuild |
| Object storage | Conversation files/audio/images | Scoped delete API with ACLs | Ongoing uploads or transcoding |
| Job queue | Indexing, summarization, export | Cancel or revoke job authority | Slow or retried jobs |
| Backups / logs | Replicas and telemetry | Retention and deletion workflows | Data persisting longer than online stores |

**Deleting ChatMemory does not delete the Vector Store.** Conversely, deleting vectors leaves JDBC history untouched. You need an active workflow coordinating all stores.

### 10.1. Filter Vectors Strictly to the Verified Conversation

Suppose the app writes semantic-memory `Document`s with metadata:

~~~json
{
  "tenantId": "t1",
  "conversationId": "t:t1:c:c1",
  "memoryScope": "conversation",
  "recordId": "m42"
}
~~~

When purging C1-specific vectors, an authorized worker builds a filter:

~~~java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class ConversationVectorPurger {

    private final VectorStore vectorStore;

    public ConversationVectorPurger(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void purge(PurgeScope authorized) {
        FilterExpressionBuilder b =
                new FilterExpressionBuilder();

        Filter.Expression target = b.and(
                b.eq("tenantId", authorized.tenantId()),
                b.eq("conversationId",
                        authorized.memoryKey()),
                b.eq("memoryScope", "conversation")
        ).build();

        vectorStore.delete(target);
    }
}

// Application-defined domain type,
// not a Spring AI class:
record PurgeScope(
        String tenantId, String memoryKey, long deleteEpoch) {
}
~~~

`PurgeScope` must come from a verified tombstone/job, never straight from a client ID. Inspect actual metadata per pipeline; the snippet above **is not the default schema** of `VectorStoreChatMemoryAdvisor`.

**Never run an empty filter or `deleteAll()` on a shared index** just to clean one conversation. Organization-wide RAG documents must not disappear when one user deletes a thread.

### 10.2. Late Reindexing After the Vector Store Was Purged

~~~mermaid
sequenceDiagram
    participant I as Embedding Job
    participant DB as Conversation Catalog
    participant V as VectorStore
    participant D as Delete Worker
    I->>DB: C1 ACTIVE, epoch=8
    I->>I: Slow embedding generation
    D->>DB: C1 -> DELETING, epoch=9
    D->>V: Delete C1 vectors
    V-->>D: Success
    I->>V: add(C1 document)
    Note over V: C1 vector resurrected
~~~

Checking state **only before starting embedding** is not enough. Vector workers must coordinate with the barrier at publish time and with the purge workflow.

For a Vector Store in another storage engine, no PostgreSQL transaction spans everything atomically. Combine:

1. **Outbox/inbox** and versioned work items `(conversationId, epoch)`.
2. Rejecting new enqueued work once `DELETING`.
3. Workers verifying epoch/ACL upon pickup and before publishing.
4. Coordinating **per-conversation write leases with fencing** or draining all authorized writers before marking purge complete.
5. When a vector backend lacks write-fencing primitives, allowing purge retries and **reconciliation** to detect and delete late arrivals.
6. Keeping `DELETING` until "no writer can still publish" and cleanup are verified—not merely when one `delete(filter)` returns.

Checking the catalog right before `vectorStore.add` still leaves a race between check and add. Design **genuine coordination rules** (write-boundary locks/leases/fencing, draining, or reconciliation) instead of claiming check-before-call is atomic.

### 10.3. Preventing Accidental Deletion of Shared Documents

Distinguish:

- **C1-specific messages and semantic memory:** in scope for deletion.
- **Private files uploaded to C1:** delete per policy and ACL.
- **Course-wide RAG documents:** shared across users; never delete because C1 was deleted.
- **Consent-based cross-conversation user memory:** governed by its own policy and lifecycle; not always tied to deleting C1.
- **Data already exported externally:** handle per target system policy.

Metadata-based deletion **must be data-type aware**. A careless `delete where tenantId=T1` can wipe an entire tenant's memory instead of C1 alone.

## 11. Single Instance vs. Multiple Instances: How Locking Differs

### 11.1. Single JVM: Per-Conversation ID Locking

A `ReentrantLock` or single-thread executor keyed by C1 prevents overlapping writes in one process. However:

- A request can crash and retry elsewhere.
- A new instance cannot see the old instance's locks.
- In-memory locks vanish on restart.
- Holding lock objects forever for millions of conversations leaks memory.
- You should avoid holding locks across full model calls if fast deletes are desired.

Thus single-JVM mutexes are mainly **local coordination optimizations**, not durable deletion barriers.

### 11.2. Multiple Instances: Durable Fencing Tokens

If R1 runs on instance A while `DELETE` hits instance B, all writers must respect shared state/epoch stored in a common database or suitable coordination infrastructure.

A TTL-based distributed lock alone is not enough:

~~~text
A gets lease L1, reads C1, starts long model call.
Lease L1 expires.
B gets lease L2, deletes C1.
A wakes up and tries to write.
~~~

Never allow A to write just because it *once held a lease*. Writers must carry a **fencing token / epoch**; storage rejects stale tokens after B revokes access.

For a datastore exposing only `saveAll(id, messages)` with no token parameter, **you cannot enforce fencing simply by passing an ID to that method**. You need an adapter or external protocol coordinating writes.

### 11.3. Never Rely Solely on `ThreadLocal`

In apps using `@Async`, `CompletableFuture`, Reactor `Flux`, or WebFlux, execution threads switch. `ThreadLocal<epoch>` may fail to propagate across async boundaries or leak on thread reuse.

Pass `conversationId`, `epoch`, and `turnId` as **explicit context** attached to work items or Reactor context and validate at write boundaries. With legacy Memory Advisors using epoch-free repository interfaces, design verified adapters/context propagation rather than assuming threads never change.

## 12. Tool Actions Cannot Be "Un-Done" Simply by Calling `clear`

A conversation may trigger tools against external systems:

~~~text
User: "Send progress summary to the teacher"
  -> Assistant calls sendEmail()
  -> User deletes conversation
  -> sendEmail actually dispatches the email
~~~

Once the email is sent, `chatMemory.clear` cannot recall it. For side-effecting actions, enforce stricter rules:

1. Check tool permissions **before execution**, not only when the model suggests the call.
2. If the action is tied to C1, re-check state/epoch at enqueue and dispatch time.
3. For supported workflows, use a **tool-command outbox**; the dispatcher checks the fence before emitting side effects.
4. Use idempotency keys so retries never send emails or charge payments twice.
5. If an action already committed, report factual status and run compensation **if the external system supports it**.
6. Require explicit confirmation for sensitive actions rather than treating chat deletion as a universal undo button.

### 12.1. Irreversible Boundaries

Deletion stops **future persistence** and erases data in app-controlled stores, yet cannot undo events that already happened:

- Payloads already sent to an LLM provider.
- Response chunks already streamed to a browser.
- Emails sent or external APIs executed.
- Content already downloaded by the user.
- Data residing in backups under retention rules.

Always distinguish "stopping data from appearing going forward" from "undoing every historical effect."

## 13. Streaming: Already-Sent Chunks Cannot Be Recalled

With `ChatClient.prompt().stream()`, the model emits chunks incrementally while a `DELETE` occurs.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as Streaming API
    participant M as ChatModel
    participant DB as Conversation Catalog
    U->>API: Start stream C1
    API->>DB: Snapshot epoch=5, ACTIVE
    API->>M: Start stream
    M-->>API: Chunk 1
    API-->>U: Chunk 1
    U->>API: DELETE C1
    API->>DB: DELETING, epoch=6
    M-->>API: Chunk 2
    API->>DB: Check epoch/state
    Note over API: Cancel stream and stop sending
~~~

Once chunk 1 reaches the client, the backend cannot "unsend" seen bytes. However, it can stop subsequent chunks and block final transcript writes via commit fencing.

### 13.1. Two Display Strategies

| Strategy | Pros | Trade-Off |
| --- | --- | --- |
| Stream immediately, check periodically | Fast UX | Chunks streamed pre-delete cannot be recalled |
| Buffer everything and send only after commit fence | Never emits success after mid-flight delete | Loses streaming UX, consumes RAM/bandwidth |
| Stream with generation ID / epoch per event | Frontend drops chunks from revoked versions | Only prevents stale UI rendering; bytes already arrived |

Practical approach: tag stream events with `turnId` and `epoch`, check state at sensible checkpoints, and on deletion abort the stream, emit a `conversation-deleted` event if still open, and skip final commit. The frontend must also clear UI state/cache and never recreate C1 on stale callbacks.

### 13.2. Never Let a Cancelled Stream Write a "Complete" Turn

In Spring AI, streams terminate via `complete`, `error`, or `cancel`. These are not equivalent. Memory Advisors or custom code need explicit write policies:

- On `complete` with valid epoch → commit per contract.
- On `cancel` after deletion barrier → **do not commit**.
- On provider `error` → never mark answer complete.
- If partial transcripts require auditing → log `INCOMPLETE`/`CANCELLED` in an access-controlled event log without promoting it into prompt history as a finished message.
- On retry → deduplicate using idempotency keys.

**Never assume streaming is safe just because the initial request passed `isActive`.**

## 14. Retries, Timeouts, Idempotency, and Transaction States

Distributed systems retry across browsers, gateways, queues, provider SDKs, and workers. One `POST` can execute multiple times from a single click.

### 14.1. Idempotency Keys for Chat Turns

A robust event design tracks:

- `conversationId` identifying the thread.
- `turnId` identifying the submission turn.
- `requestId` for correlation/observability.
- `epoch` rejecting requests from revoked lifecycles.
- `revision` detecting concurrent turns on the same snapshot.
- `eventId` preventing duplicate writes.

Example constraint:

~~~sql
CREATE UNIQUE INDEX uq_chat_turn
ON app_conversation_event (
    tenant_id, conversation_id, turn_id, role
);
~~~

This constraint only fits schemas where **each turn has at most one USER and one ASSISTANT**. If a turn has multiple assistant/tool events, use a different idempotency/sequence key. Never apply that constraint to full tool logs if it blocks valid events.

### 14.2. Handling Retry Outcomes

| Scenario | Appropriate Response |
| --- | --- |
| Turn ID already committed, conversation `ACTIVE` | Return stored result if caller still authorized; do not re-call model |
| Turn ID currently processing | Return in-progress status or reject concurrent retry |
| Turn ID conflicts with different payload | Return idempotency conflict error |
| Conversation entered `DELETING` after first call | Never return deleted content as normal success |
| Conversation already `DELETED` | Never recreate ID; return not found/gone per policy |
| Delete called a second time | Preserve deleting/deleted state without spawning harmful jobs |

### 14.3. A Timeout Does Not Mean Writes Have Stopped

An HTTP timeout only means the caller missed the deadline. The provider or worker may still be running. Any late callback/response must still pass through the **fenced commit gate**.

During deletion, in-flight turns can be flagged `CANCEL_REQUESTED` to stop work early; **even if cancellation fails**, state/epoch checks still block them from committing.

## 15. Consistency Level: Linearizability vs. Eventual Consistency

### 15.1. Single Database: Linearizing the Write-Revocation Point

When all writers and `DELETE` coordinate through the same row lock/CAS:

- `DELETE` has an exact **commit point** switching state to `DELETING`.
- Writers committing before that point get wiped by subsequent cleanup.
- Writers arriving after that point get rejected.
- Reads verify permissions and state before serving snapshots/history.

This provides strong guarantees within a **single transactional database**.

### 15.2. Across Multiple Stores: Eventual Consistency Is Typical

Across PostgreSQL, Vector Store, Redis, S3, and independent queues, one local transaction cannot atomically delete everything. You need:

- Tombstones blocking external reads/writes.
- Stateful outbox jobs retrying until every store succeeds.
- Write-after-delete checks on every write pipeline.
- Reconciliation scanning for orphaned derived data.
- Observable completion status for each purge step.
- Target lag SLOs and retention disclosures rather than claiming "instant global sync."

**Tombstones hide lingering data during cleanup**, without implying physical erasure is already complete. Access control and physical cleanup must proceed hand in hand.

### 15.3. Caches and Indexes Are Not State Ground Truth

A cached `ACTIVE` flag may be stale the moment `DELETE` commits in the DB. Never trust caches alone to authorize a commit. Authoritative state lives in the system owning permissions, versions, and fences.

Use caches to optimize pre-filtering, while **routing final commit gates through the transactional/authoritative source**. An in-flight request holding stale state in RAM must never write back merely because cache invalidation arrived late.

## 16. Testing Races with `CountDownLatch`, Not `Thread.sleep`

For race conditions, tests relying on `Thread.sleep(100)` pass or fail randomly across machines, CPUs, and schedules. **Control timing deterministically** to force the exact interleaving:

1. Worker reads initial state.
2. Worker pauses as if calling the model.
3. Test deletes the conversation and verifies the barrier took effect.
4. Test releases the worker to attempt commit.
5. Assert commit is rejected and zero new data remains.

### 16.1. JUnit 5 Example with an In-Process Fake Store

This tests **barrier logic in a single JVM**, not full integration with PostgreSQL, Memory Advisors, or multiple instances.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class DeleteBarrierRaceTest {

    enum State { ACTIVE, DELETING }

    record Snapshot(long epoch, long revision) {
    }

    static final class FakeConversation {
        private State state = State.ACTIVE;
        private long epoch = 1;
        private long revision = 0;
        private final List<String> messages = new ArrayList<>();

        synchronized Snapshot snapshot() {
            if (state != State.ACTIVE) {
                throw new IllegalStateException("Deleted");
            }
            return new Snapshot(epoch, revision);
        }

        synchronized boolean commitIfValid(
                Snapshot expected, String answer) {

            if (state != State.ACTIVE
                    || expected.epoch() != epoch
                    || expected.revision() != revision) {
                return false;
            }

            messages.add(answer);
            revision++;
            return true;
        }

        synchronized void delete() {
            state = State.DELETING;
            epoch++;
            revision++;
            messages.clear();
        }

        synchronized int messageCount() {
            return messages.size();
        }

        synchronized State state() {
            return state;
        }
    }

    @Test
    void deletionWinsAndBlocksLateResponse() throws Exception {
        FakeConversation store = new FakeConversation();
        CountDownLatch modelStarted = new CountDownLatch(1);
        CountDownLatch releaseModel = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<Boolean> result = executor.submit(() -> {
                Snapshot old = store.snapshot();
                modelStarted.countDown();

                if (!releaseModel.await(5, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                            "Test model was not released");
                }

                // Simulate model call just completing.
                return store.commitIfValid(old, "late answer");
            });

            assertTrue(
                    modelStarted.await(5, TimeUnit.SECONDS));

            // Barrier wins while model is still waiting.
            store.delete();
            releaseModel.countDown();

            assertFalse(
                    result.get(5, TimeUnit.SECONDS));
            assertEquals(0, store.messageCount());
            assertEquals(State.DELETING, store.state());
        }
        finally {
            releaseModel.countDown();
            executor.shutdownNow();
        }
    }

    @Test
    void writeBeforeDeleteIsAlsoRemoved() {
        FakeConversation store = new FakeConversation();
        Snapshot first = store.snapshot();

        assertTrue(store.commitIfValid(first, "early answer"));
        assertEquals(1, store.messageCount());

        // Delete wins next, wiping even the committed turn.
        store.delete();
        assertEquals(0, store.messageCount());

        // Cannot reopen using the old snapshot.
        assertFalse(
                store.commitIfValid(first, "should not resurrect"));
        assertThrows(
                IllegalStateException.class,
                store::snapshot);
    }

    @Test
    void newerRevisionRejectsAnOlderResponse() {
        FakeConversation store = new FakeConversation();
        Snapshot a = store.snapshot();
        Snapshot b = store.snapshot();

        assertTrue(store.commitIfValid(a, "answer A"));
        assertFalse(store.commitIfValid(b, "stale answer B"));
        assertEquals(1, store.messageCount());
    }
}
~~~

**Conclusion scope:** `synchronized` simulates atomicity, epochs, and revisions in one JVM. It **does not prove** multi-instance deployments or default `JdbcChatMemoryRepository` are safe. Replace the fake store with real transactions/CAS and test against real databases and providers.

### 16.2. Integration Testing with `MessageChatMemoryAdvisor`

A high-value integration test places a **blocking fake model** inside a `ChatClient` wired with a Memory Advisor:

1. Start request R1; fake model receives the prompt and blocks before responding.
2. While R1 is waiting, call `DELETE` C1 and commit the tombstone.
3. Unblock the fake model.
4. Assert the repository adapter **rejects the new write** and the API does not return success.
5. Re-open C1 via API: rejected, no readable history.
6. Inspect the backing store directly to verify no messages slipped through.
7. Repeat with `VectorStoreChatMemoryAdvisor` or embedding jobs to check vector late writes.

Using default `MessageChatMemoryAdvisor` with an unfenced repository, **this test can reveal your system is vulnerable**. Never "fix" the test by adding `isActive()` after `ChatClient.call().content()` and pretending the Advisor's internal write is protected.

### 16.3. Multi-Instance Testing

Run instances A and B against a shared database/queue:

- A starts model call R1 holding `epoch=10`.
- B receives `DELETE` C1 and commits `DELETING`/`epoch=11`.
- A receives the model response and tries to write.
- The DB must reject A's write, even if A never saw B's cache invalidation.
- Reindexing queue workers must also refuse to publish revoked data.
- If B crashes mid-purge, another worker finishes cleanup via the outbox/status.

Single-JVM lock tests **cannot** substitute for this scenario.

## 17. Mandatory Test Matrix

| Scenario | Controlled Ordering | Expected Outcome |
| --- | --- | --- |
| **Delete before model finishes** | R1 starts → delete → R1 finishes | R1 commit rejected |
| **Write before DELETE** | R1 commits → delete | Cleanup removes R1's turn |
| **Two turns on same snapshot** | R1/R2 read revision 1 → R1 commits → R2 commits | R2 hits stale revision |
| **Double delete** | DELETE → DELETE again | Does not reopen ID or corrupt data |
| **POST retry after DELETE** | DELETE → old POST retries | Rejected; never re-mints ID |
| **Stale `ACTIVE` cache** | DB `DELETING`, cache still `ACTIVE` | Final commit still blocked |
| **In-flight tool** | Tool starts → DELETE → tool completes | Chat write blocked; side effect obeys policy |
| **Streaming** | Chunk 1 → DELETE → Chunk 2 | No final commit; stop emitting new chunks |
| **Slow indexing** | Embedding starts → purge vectors → index publishes | Zero vectors exist after purge completes |
| **Purge job crashes** | Tombstone commits → one store fails | State stays `DELETING`, safely retryable |
| **Wrong tenant** | U2 guesses U1's ID and calls DELETE | Rejected before any deletion |
| **Archive instead of delete** | Archive C1 only | Follows separate read/write policy; not a purge |
| **Shared RAG documents** | Delete C1 | Shared documents remain intact |
| **Full event log** | C1 has tool calls/results | Scoped delete only; no cross-tenant loss |
| **Expired lease holder** | Worker A lease expires → B deletes → A writes | Stale fencing token rejected |
| **Provider timeout** | Model times out then late callback arrives | No write past barrier |
| **Tombstone past retention** | Old ID retried very late | ID not reused; anti-resurrection policy enforced |
| **Vectors missing metadata** | Document lacks `conversationId` | Never run index-wide delete; classify separately |

## 18. Monitoring and Operations

Measure races without logging chat content:

| Metric / Log Field | Meaning |
| --- | --- |
| `delete_requested_total` | Delete requests received |
| `delete_barrier_committed_total` | Successful transitions to `DELETING` |
| `conversation_commit_rejected_total` | Writes blocked by state/epoch/revision |
| `late_write_prevented_total` | Turns rejected after deletion |
| `purge_step_retry_total` | Retries needed across purge steps |
| `purge_duration_seconds` | Latency from barrier to active-store completion |
| `vector_orphans_found_total` | Orphaned vectors caught by reconciliation |
| `tool_after_delete_attempt_total` | Tools attempting execution past barrier |
| `stream_cancelled_on_delete_total` | Streams aborted on conversation deletion |
| `conversation_revision_conflict_total` | CAS conflicts from concurrent turns |

These metric names are **application suggestions**, not default Spring AI meters. Wire them into Micrometer/observability per project standards.

### 18.1. Alerts to Configure

- **Any successful write** to a `DELETING`/`DELETED` conversation.
- Purge workers stuck beyond SLA.
- Reconciliation repeatedly discovering new vectors for deleted IDs.
- Sudden spikes in CAS conflict rates.
- Abnormal outbox retry surges for the same job ID.
- UI shows "deleted" yet active data remains retrievable via API.
- Tool side effects executing for a revoked turn.

### 18.2. Never Log Content to Measure Races

Logs should include anonymized `tenantId`, hashed conversation ID, request/turn ID, epoch, revision, state, timestamps, and outcomes. Never log prompts, replies, embedding sources, raw tool outputs, or API keys for debugging.

**An unguessable ID is not an authorization secret.** Every status/deletion-job endpoint must still authenticate the caller and tenant.

## 19. Choosing a Solution by Scenario

| Scenario | Preferred Solution | Additional Requirements |
| --- | --- | --- |
| Single-user demo, in-memory | Bound concurrent requests and deletion state | Does not survive restarts; state limits clearly |
| Single-instance JDBC backend | Transactions + row locks/CAS | Route every write through the guarded store |
| Multi-instance JDBC backend | Shared DB state/epoch + guarded commit | Outbox/workers, idempotency |
| Auto-writing Memory Advisor | Decorate repository with **atomic** write fencing, or switch to manual history | Never check only before/after the call |
| Full tool transcripts needed | Session Memory / event log with guarded append/delete | Tool authorization and session management |
| Separate Vector Store | Outbox + fenced workflow + drain/reconciliation | Verify metadata, scoped deletion |
| Streaming chat | Cancel + check generation/epoch + guarded final commit | Cannot recall already-sent chunks |
| Side-effecting tools | Verify permissions at dispatch/commit, idempotency | Compensation if target system supports it |
| Sensitive content across many stores | Tombstones + purge states + audit | SLAs, backup/retention, transparent messaging |

### 19.1. Performance Trade-Offs

- Checking DB state on every commit adds a short transaction while preventing severe inconsistency.
- Holding row locks across model calls destroys concurrency; avoid it.
- Running multi-store purges synchronously can make `DELETE` take seconds/minutes or time out; tombstones + workers are usually easier to operate.
- Optimistic concurrency can fail parallel requests; if concurrent sending is expected UX, serialize per conversation via a queue.
- Tombstones and event logs consume storage; design retention intentionally rather than purging arbitrarily and reopening resurrection holes.

## 20. Common Pitfalls

| Symptom | Root Cause | Remediation |
| --- | --- | --- |
| Deleted chat reappears | Memory Advisor wrote after `clear` | Guarded repository or fenced manual commit |
| Checking `isActive()` still fails | TOCTOU between check and save | Atomic check at commit |
| Works in one JVM, fails in prod | Relied on `synchronized` | Locks/versions in shared storage |
| Model calls stall during DELETE | Held DB row lock across LLM call | Separate snapshot, model call, and short commit |
| Vectors remain after purge | Late indexing job | Drain/fence workers and reconcile |
| Deleting C1 wiped whole tenant | Delete filter omitted `memoryScope`/conversation | Audit schema/ACLs and scoped purges |
| Queries still see C1 while `DELETING` | Readers query repository bypassing tombstones | Block access at service/catalog |
| HTTP timeout caused late write-back | Callbacks/retries still ran | Every write enforces epoch/revision checks |
| Stream kept emitting after DELETE | Missing cancel/generation checks | Check state, abort stream, block final commit |
| Tool sent email despite deleted chat | Unfenced side effect | Tool dispatch fencing, idempotency, compensation |
| 202 displayed as "permanently deleted" | UI conflated barrier with purge | Present accurate commitment state |
| Deleted conversation reopened on same ID | Code auto-called `findOrCreate` | Never reuse tombstoned IDs |
| Frequent 409 CAS errors | Two turns reading same snapshot | Queue turns or retry with fresh context |
| Partial purge after restart | Missing durable outbox/status | Idempotent purge worker retries |
| Cleared `ChatMemory` yet RAG still remembers | Vector Store persists independently | Separate memory/vectors and purge each store |
| User guessed another's ID and deleted it | Missing tenant/owner checks | Enforce ACLs at API and storage |

## 21. Hands-On Lab: Proving Deletion Cannot Be Resurrected

**Context:** build a Spring Boot app combining `ChatClient`, per-conversation `ChatMemory`, PostgreSQL for metadata, and a Vector Store for conversational memories. A user can send a question and delete the thread immediately while the model is still thinking.

### 21.1. Setup

1. Create `app_conversation` with `state`, `epoch`, `revision`, `next_sequence`, tenant, and owner.
2. Create `app_conversation_event` with event/message ID, turn ID, role, body, and sequence.
3. Implement `GuardedConversationStore` honoring the `readActive` and `commitTurn` contracts.
4. Wire a `ChatClient` **without an auto-writing Memory Advisor** for the manual path, supplying only verified history.
5. Expose `POST /conversations/{id}/messages` and `DELETE /conversations/{id}`.
6. In the delete route, set `DELETING`, bump `epoch`, and insert an outbox event in one transaction.
7. Have the purge worker clean up C1-scoped ChatMemory/event logs and Vector Store entries, recording per-step status.
8. Return `202` or `204` accurately reflecting deletion completion.

### 21.2. Experiments to Run

**Experiment A — delete wins:** create C1, pause a fake model before replying; call `DELETE` C1; unblock the model; verify zero new USER/ASSISTANT events exist and the API does not report success.

**Experiment B — write wins:** create C2; commit a turn; then `DELETE` C2 and purge stores; verify the committed turn is wiped.

**Experiment C — two parallel messages:** R1 and R2 read the same initial revision; only one commits; the other gets `STALE_REVISION` or queues/retries per policy. Zero messages lost to `saveAll`.

**Experiment D — late vector reindex:** create C3 memory, delay its embedding job, delete C3, let the job resume; verify fencing blocks the writer or reconciliation purges late vectors without prematurely marking purge done.

**Experiment E — tool side effect:** mock a tool with `PENDING`/`SENT` states. Delete C4 while the tool waits; verify undispatched jobs cancel while already-`SENT` jobs record factual status without claiming undo.

**Experiment F — streaming:** emit several chunks, delete C5; verify zero final commit and that the frontend does not resurrect C5 from late callbacks.

**Experiment G — multi-tenant:** U1/T1 owns C6; U2/T2 knows C6's ID yet cannot read, delete, or run tools on C6. Never treat knowing a UUID as permission.

**Experiment H — restart:** commit tombstone and outbox event, restart the server mid-purge; verify the worker resumes scoped cleanup without recreating data.

### 21.3. Observations to Collect

| Metric | How to Verify |
| --- | --- |
| Conversation state | `ACTIVE`/`DELETING`/`DELETED` in catalog |
| Epoch / revision | Incremented properly on delete and writes |
| Commit result | `COMMITTED`/`STALE_REVISION`/`DELETED_OR_FORBIDDEN` |
| Message count | Query authorized repository/event store |
| Vector count | Query Vector Store by metadata scope |
| Outbox state | Pending, retrying, completed, dead-letter |
| Client response | Never returns success answer when commit was rejected |
| Tool side effect | Inspect external system, not just history |
| Latency / cost | Unnecessary model calls, purge duration, token usage |

### 21.4. Pass Criteria

- A model turn started before `DELETE` **cannot** write past the deletion barrier.
- If a turn commits before `DELETE`, cleanup removes that turn too.
- Multi-instance deployments never depend on single-node RAM locks.
- No code path calls `ChatMemoryRepository.saveAll` or `VectorStore.add` bypassing the barrier.
- Deletions are retryable; when one store fails, state never falsely flips to `DELETED`.
- Users/tenants never mix permissions, data, or IDs.
- Stream/tool side effects follow explicit contracts without promising impossible rollbacks.
- Tests never rely on `Thread.sleep`.

## 22. Self-Check Questions

**1. Why can a conversation reappear even after `chatMemory.clear(id)` succeeds?**

Because an in-flight request that read history before deletion can finish afterward, letting a Memory Advisor or worker write new messages under the same ID. `clear` neither creates a tombstone nor revokes writers.

**2. Is checking `isActive(id)` right before calling the model sufficient?**

No. `DELETE` can run while the model is generating. You must re-check atomically at the write boundary.

**3. How do `epoch` and `revision` differ?**

`epoch` fences requests from a revoked lifecycle; `revision` detects requests working off a stale content snapshot.

**4. Why shouldn't `@Transactional` span an LLM call?**

Because transactions hold DB connections and row locks for seconds, increasing timeouts and contention. Separate reading the snapshot, calling the model, and running a short commit transaction.

**5. If a request commits right before `DELETE`, should its messages stay?**

No, if `DELETE` requests deleting the conversation. That prior commit may be valid in ordering, yet `DELETE` cleanup must wipe it as well.

**6. Can an auto-writing Memory Advisor bypass a service-level check?**

Yes. The Advisor can write inside its lifecycle before `ChatClient.call().content()` returns. Guard the repository or use a manual write path with no auto-writing Advisor.

**7. Why is `synchronized` insufficient in multi-replica deployments?**

Mutexes exist only within one JVM. Other instances or queue workers can write concurrently; you need shared-store state and fences.

**8. Can you delete from the Vector Store once and immediately mark `DELETED`?**

Not if embedding/indexing workers are still running and might publish later. Coordinate writers, retries/reconciliation, and completion checks.

**9. What do `202 Accepted` and `204 No Content` convey?**

In the sample design: `202` when the barrier committed while purging continues; `204` when the committed online deletion level completed. Never treat either code as a promise about out-of-scope backups.

**10. Once a tool sends an email before the user deletes the chat, can `ChatMemory` undo it?**

No. External side effects require factual state tracking, idempotency, or target-system compensation if supported.

**11. Does cancelling a stream guarantee zero more bytes reach the user?**

No. Already-sent chunks cannot be recalled. You can block further chunks and skip saving a complete response after the deletion barrier takes effect.

**12. Why keep a tombstone even after physically deleting all messages?**

To stop late retries, delayed jobs, or ID-recreation logic from resurrecting the thread. IDs need durable lifecycles and states.

**13. When R1 and R2 share a revision, can you save both without conflict checks?**

Only if your product uses independent appends with controlled response ordering—never silently via snapshot-replacing `saveAll`. When both answers relied on the same stale history, choose queuing, retrying, or branching rather than pretending they form a linear dialogue.

**14. Does keeping all active-store data in one database simplify deletion?**

It enables stronger guarantees if every writer and `DELETE` share one transaction/lock, though you still must account for prompts already sent to providers, caches, tool side effects, and retention. "Same database" guarantees nothing if a repository bypasses that shared transaction.

**15. Why doesn't Session Memory automatically solve every deletion race condition?**

Append-only logs and session APIs structure events cleanly, yet if an old worker's append never checks state/epoch, write-after-delete still occurs. You still must enforce concurrency controls and deletion barriers in your session service/repository layer.

## 23. Core Takeaways

In a concurrent Spring AI system, the question is not merely **"Were the messages deleted?"** but **"After write permission was revoked, can any process still persist or distribute data for this conversation?"**

A solid design requires:

1. **Durable tombstones:** `ACTIVE → DELETING → DELETED`, never reusing IDs.
2. **Commit-time fencing:** atomically verify state/epoch/revision alongside writes, not only before LLM calls.
3. **Controlled Memory Advisors:** never let `MessageChatMemoryAdvisor`/`ChatMemoryRepository.saveAll` write outside the barrier.
4. **Short transactions:** never hold DB locks across `ChatModel` calls.
5. **Multi-store purging:** purge ChatMemory, Session Memory, Vector Store, event logs, files, caches, and backups per policy.
6. **Late-worker defenses:** outboxes, idempotency, fencing/draining, retries, and reconciliation.
7. **Honesty about effects:** already-streamed output and committed tool side effects cannot be undone by `clear`.
8. **Security and observability:** tenant/user ACLs, safe metrics, and deterministic schedule-controlled race tests.

Per Spring AI **2.1.0** documentation, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are deprecated in favor of **Session Memory** with event logs and prompt views. Nevertheless, the principle that **deletion must block stale writers** applies equally to `ChatMemory` and Session Memory. Switching APIs without building a deletion barrier does not make race conditions vanish.

### Official References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory.get/add/clear`, repositories, mandatory conversation IDs, and migration toward Session Memory.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Memory Advisors, call/stream lifecycles, and `ChatClient`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): Memory Advisor placement in tool loops and intermediate messages.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only logs, session services, JDBC repositories, and prompt views.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `delete(Filter.Expression)`, metadata filters, and backend selection.
- [Spring AI — Upgrade to 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): ChatMemory deprecation, Session Memory direction, and migration.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundary principles and data-access error handling.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row-level locks, write/delete ordering, and transaction concurrency.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation levels, snapshots, and conflict resolution.
