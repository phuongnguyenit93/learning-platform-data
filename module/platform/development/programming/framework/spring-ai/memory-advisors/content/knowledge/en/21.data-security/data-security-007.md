# Retention, Deletion Policies, and Backup Scope in Spring AI Memory

## 1. Scenario: The Conversation Was Deleted, Yet Old Answers Still Appear

A Spring AI learning assistant uses `MessageChatMemoryAdvisor` to record Q&A turns in `ChatMemoryRepository`. When the user selects **Delete conversation**, the application calls:

```java
chatMemory.clear(conversationId);
```

The UI displays "Deleted." A few days later, the user asks a similar question and the chatbot mentions an old decision again. The engineering team discovers:

- `ChatMemoryRepository` was cleared properly.
- `VectorStore` still retains memory chunks generated from the old conversation.
- A summary of the conversation still sits in the cache.
- Debug logs and database snapshots still contain the content.
- Restoring from a backup can reintroduce data that had been deleted from the live system.

**Clearing history from working memory does not mean deleting every copy of the data.** Building reliable deletion requires knowing everywhere data travels, how long policies retain it, and how to prevent stale copies from reappearing.

This lesson belongs to the **Data Security** chapter, topic **"Retention, deletion policies, and backup scope"**, in the **SPRING_AI_MEMORY_ADVISORS** module. The module teaches managing conversational context with `ChatMemory`, `ChatMemoryRepository`, and Advisors wired to `ChatClient`; storing and retrieving messages, bounding context windows, combining semantic memory with Vector Stores, while controlling privacy, cost, and consistency.

**Goal:** design the conversation data lifecycle **from collection through expiration, deletion, and backup recovery**, rather than merely writing an endpoint that calls `clear`.

### After This Lesson, You Will Be Able To

1. Distinguish **retention**, **eviction**, **logical deletion**, **physical deletion**, **backup expiration**, and **cryptographic erasure**.
2. Map all copies of messages, embeddings, summaries, caches, logs, events, and backups.
3. Determine the scope of `ChatMemory.clear(...)`, `ChatMemoryRepository`, `VectorStore.delete(...)`, and Session Memory.
4. Author distinct retention policies for recent history, transcripts, semantic memory, errors, and logs.
5. Design an authenticated deletion workflow with anti-resurrection fencing, idempotency, verification, and progress states.
6. Handle snapshots, replicas, WALs, immutable backups, encryption keys, and post-incident recovery.
7. Distinguish **deletion from active serving systems** from **complete erasure across all backup environments**.
8. Test multi-tenancy, retries, active streaming, external tool calls, and data derived from conversations.

## 2. Six Foundational Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Retention** | Duration or conditions under which data may be kept | Retain operation records for the period specified by policy |
| **Window eviction** | Removing data from the working window/memory | `MessageWindowChatMemory` drops older turns past `maxMessages` |
| **Logical deletion** | Marking records inaccessible/inactive | `deletedAt` or tombstone, filtered out of all queries |
| **Physical deletion** | Removing records/objects/index entries from active stores per backend capability | Deleting document IDs in a Vector Store |
| **Backup expiration** | Snapshots/backups reach end-of-life and are purged per backup policy | Old snapshots pass retention deadline |
| **Cryptographic erasure** | Rendering encrypted data undecryptable by destroying the relevant key | Destroying a scope's dedicated key after confirming no key copies remain |

These concepts are **not equivalent**.

For example, deleting a database row does not mean its bytes were physically overwritten across all storage blocks, WALs, and snapshots. Similarly, TTL expiration does not guarantee every replica or search index stops surfacing it instantaneously. Claims about deletion completeness must match **backend contracts, sync windows, and verification results**.

### Three Questions Before Every Deletion Request

1. **Delete what?** One message, one conversation, all of a user's data, shared project data, or a specific type of memory?
2. **Delete where?** Which primary stores, caches, indexes, replicas, backups, and external providers received the data?
3. **When is it confirmed done?** Access blocked? Active stores deleted? Backups expired? Are there authorized regulatory exceptions?

Avoid returning a "fully deleted" status when the system has only completed step one.

## 3. Data Flow from ChatClient to Copies

```mermaid
flowchart TD
    U[UserMessage] --> C[ChatClient and Advisor chain]
    C --> H[ChatMemory / ChatMemoryRepository]
    C --> L[ChatModel / provider]
    L --> A[AssistantMessage]
    A --> H
    H -. "Events or separate extraction" .-> T[(Transcript / session event store)]
    H -. "Data permitted for long-term memory" .-> E[EmbeddingModel]
    E --> V[(Vector Store)]
    H -. "Summary / compaction" .-> S[(Summary store)]
    C --> LOG[(Logs / traces / metrics)]
    H --> B1[(DB backups / WAL / replicas)]
    T --> B2[(Archive backups)]
    V --> B3[(Vector snapshots / indexes)]
    S --> B4[(Cache / backup)]
    C -. "Caches and queues" .-> Q[(Cache / outbox / DLQ)]
    L -. "Per service contract" .-> P[(Data processed by model provider)]
```

**This diagram is a reference architectural model**, not an implication that Spring AI automatically creates transcripts, semantic memories, summaries, or backups. Those branches exist only if your application or operations platform configures them.

The danger is that copies are often **not created at the same time**. For instance, a worker may compute embeddings several minutes later; if the user requests deletion in between, the running worker can recreate the memory unless a **deletion fence/tombstone** exists.

## 4. What Do ChatMemory, ChatMemoryRepository, and MessageWindowChatMemory Hold?

In the legacy `ChatMemory` API, core operations are:

```java
chatMemory.add(conversationId, messages);
List<Message> history = chatMemory.get(conversationId);
chatMemory.clear(conversationId);
```

`ChatMemoryRepository` stores and retrieves message lists by conversation ID. Methods used in typical implementations:

```java
repository.findByConversationId(conversationId);
repository.saveAll(conversationId, selectedMessages);
repository.deleteByConversationId(conversationId);
```

**`ChatMemory.clear(conversationId)`** deletes conversation memory state within the backend used by `ChatMemory`. It is not a command to "delete all user data across the entire ecosystem."

### `MessageWindowChatMemory` and Eviction Effects

`MessageWindowChatMemory` retains a finite number of messages (default 20 per official docs), preserves `SystemMessage` per policy, and evicts older turns once past the limit. However:

- The limit is measured in **message count**, not retention days.
- Evicted messages may already have been copied to transcripts, Vector Stores, or logs.
- Trimming history **does not delete** previously captured snapshots.
- When `saveAll` writes the trimmed list, the repository stops serving older items but does not guarantee wiping every physical copy.

**Eviction serves context/cost; retention serves data governance.** Never answer a "delete all data after 30 days" policy with `maxMessages(10)`.

## 5. Spring AI by Version: Legacy ChatMemory and Session Memory

Spring AI 2.1 documentation marks `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` as **deprecated as of 2.1.0**, steering new projects toward Session Memory. `VectorStoreChatMemoryAdvisor` is not part of that deprecation.

| Topic | Legacy ChatMemory | Session Memory |
| --- | --- | --- |
| Data model | List of messages by conversation ID | `SessionEvent` log plus active view |
| Reading context | `chatMemory.get(id)` | Session service/view, e.g., `getActiveMessages` |
| Deleting by ID | `chatMemory.clear(id)` | `SessionService.delete(id)` API per version |
| Conversation window | `MessageWindowChatMemory` can evict from stored state | Compaction can keep log while changing view |
| Full transcript source | Not guaranteed if repository replaces snapshots | Append-only event log may retain old events |
| Deletes all copies | Not automatic | Not automatic |

**Key point about Session Memory:** compaction hides older events from the view passed to the model without necessarily removing those events from the source log. So even when the model "forgets" old turns, records can still sit inside the session repository.

Never apply 2.1 method names mechanically onto 1.x or another release; verify your exact BOM and Javadoc.

## 6. Vector Stores Hold Derived Data, Not Just "Anonymous Vectors"

A semantic memory entry typically contains:

```text
documentId: "mem-opaque-001"
text: "User chose PostgreSQL because history must survive restarts"
embedding: [0.03, -0.14, ...]
metadata:
  tenantId: "tenant-A"
  userId: "user-1"
  conversationId: "thread-9"
  sourceMessageId: "msg-123"
  memoryKind: "confirmed_decision"
  embeddingVersion: "embedding-v2"
  createdAt: "timestamp"
```

This is an **application-illustrated schema**, not metadata automatically emitted by Spring AI. A Vector Store may store source text, vectors, metadata, ANN indexes, and replicas in its own way.

### Deleting Memories by Document ID

Spring AI `VectorStore` provides:

```java
import java.util.List;
import org.springframework.ai.vectorstore.VectorStore;

void deleteKnownDocuments(VectorStore vectorStore, List<String> documentIds) {
    if (!documentIds.isEmpty()) {
        vectorStore.delete(documentIds);
    }
}
```

`delete(List<String>)` targets explicit IDs. When you maintain a **mapping table from message/turn → vector document IDs**, this deletion approach is usually far cleaner in scope than running a similarity query to "guess" which documents relate.

### Deleting by Metadata Filter

Supporting implementations can use filter expressions:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder builder = new FilterExpressionBuilder();
Filter.Expression scopeFilter = builder.and(
        builder.eq("tenantId", "tenant-A"),
        builder.eq("conversationId", "thread-9")
).build();

vectorStore.delete(scopeFilter);
```

**This illustrates the filter API pattern**; verify builder syntax and delete-by-filter support on your exact Spring AI version and Vector Store backend. Tenant/conversation predicates must come from **verified server context**—never concatenate unverified IDs from user requests into a filter string.

### An Empty Similarity Search Does Not Prove Complete Deletion

`similaritySearch(...)` can return empty because of:

- `topK`, threshold, query embedding, or ANN recall;
- Wrong metadata filter;
- Asynchronous index updates;
- Documents lacking compatible embeddings;
- Query vector not close enough to surviving vectors.

Therefore, **never rely solely on an empty semantic search result as proof of deletion**. Prefer verification by ID, backend filtering, count/audit queries, or existence APIs on the underlying store.

## 7. Mapping the Scope of Data Requiring Deletion

Before building deletion endpoints, compile a **data inventory**:

| Storage location | Data that may exist | Deletion/action requiring verification |
| --- | --- | --- |
| `ChatMemoryRepository` | Messages inside current window | `clear(id)` / `deleteByConversationId` |
| Session repository | Events/messages, metadata, and views | Delete session via version-appropriate API |
| Canonical transcript | Full conversation, turn states | Delete or hide per retention/legal basis |
| Vector Store | Text, embeddings, metadata, ANN indexes | Delete IDs/filter; verify replicas/indexes |
| Summary/compaction store | Derived data holding decisions or personal details | Delete summaries, invalidate views |
| In-app caches | Prompts, responses, memory views, embeddings | Invalidate matching keys and TTLs |
| Redis/session caches | Keys, TTLs, session metadata | Delete keys and cache replicas |
| Outbox/queues/DLQ | Events containing payloads or data references | Block replay, clean/expire cleanly |
| Analytics/search indexes | Events or query copies | Run dedicated deletion pipeline |
| Logs/traces/APM | Prompts, responses, IDs, errors, tokens | Retention/redaction and remediation tickets |
| Exports/downloads | Files users downloaded from the app | Delete copies **managed by the service** |
| Primary DB replicas | Rows/sequences/WALs | Monitor replication lag and cleanup |
| Snapshots/object backups | Historical copies of stores | Lifecycle policy, restore quarantine |
| Embedding/chat model providers | Request data sent to external services | Check processing contracts, retention, and deletion rights |
| Support/incident tickets | Attached conversation excerpts | Deletion workflow per support policy |

Never claim you can erase files a user already downloaded onto personal devices or copies outside organizational control. Describe scope honestly.

## 8. Retention Policies Need Units, Purpose, and Start Anchors

A "keep for 30 days" policy is incomplete. Specify **what is kept**, **from which anchor**, **who may extend it**, and **which event triggers deletion**.

Illustrative matrix **for teaching only, not legal retention periods**:

| Data type | Purpose | Reference retention anchor | On expiration |
| --- | --- | --- | --- |
| Short-term memory | Model context | By message/turn count and conversation lifecycle | Evict from window; transcript may follow separate policy |
| Active transcript | Let users review history | Until deletion date or expiration from last interaction | Delete/hide and block access |
| Closed conversation | Support retrieval for a bounded window | `closedAt + retentionDuration` | Enter deletion workflow |
| Semantic memory | Recall permitted decisions/preferences | Until user edits/deletes or fact expires | Delete related documents and vectors |
| Summaries | Improve prompt efficiency | No longer than source policy permits | Delete/invalidate when source is deleted |
| Caches | Speed up requests | Short TTL depending on data type | Invalidate and check secondary caches |
| Security logs | Investigation and attack detection | Per security policy / legitimate basis | Redact/expire on schedule |
| Backups | Operational recovery | Snapshot cadence + retention policy | Snapshots expire and purge per platform |
| Turn ledger | Idempotency/troubleshooting | Per specific operational obligation | Keep minimal metadata or delete within scope |

Never treat illustrative textbook figures as legal advice. Real requirements depend on data category, organization, jurisdiction, contracts, user rights, and valid exceptions.

### Time Anchor Formulas

Calculations may use:

```text
expiresAt = createdAt + retentionPeriod
expiresAt = closedAt  + retentionPeriod
expiresAt = lastActivityAt + inactivityPeriod
expiresAt = explicitUserConsentExpiresAt
```

Pick **one clear rule per category**, because `lastActivityAt` can shift if the model posts messages or a background job touches records. Never let retention extend indefinitely without justification.

Store timestamps in canonical UTC form (e.g., `Instant`), format with timezone at display time, and account for clock skew across nodes.

## 9. Retention Is More Than Redis TTL

Spring AI's Redis repository supports `timeToLive(...)` and TTL properties depending on backend/version. This is a useful mechanism:

```java
// Reference snippet for Redis repository API in supporting versions:
// RedisChatMemoryRepository.builder()
//     .jedisClient(jedisClient)
//     .timeToLive(Duration.ofHours(24))
//     .build();
```

However, Redis TTL typically governs **only keys managed by that repository**:

- It does not delete Vector Stores, archives, logs, or Redis backups.
- It does not guarantee instant erasure at the exact second of expiration under every eviction mechanism.
- It does not handle data already copied elsewhere before TTL expired.
- It cannot distinguish data types needing different lifetimes if they share one key/collection.
- It may reset when keys are rewritten depending on the implementation.

**TTL is a local retention enforcement tool, not a full data governance program.**

## 10. Classifying Deletion by Business Intent

Separate distinct request types:

| User request | Expected scope | Notes |
| --- | --- | --- |
| "Delete this conversation" | Messages, transcripts, semantic memories sourced from that conversation | Are any memories legitimately shared from other sources? |
| "Forget this preference" | Corresponding facts/summaries/embeddings across authorized conversations | Do not wipe unrelated conversations needlessly |
| "Delete account and data" | User-owned data across multiple services/stores | Needs cross-service coordination and retention exceptions |
| "Delete uploaded file" | Object/file, extracted text, chunks, and embeddings from that file | Source-to-derived mapping must exist |
| "Remove memory from prompt" | Blocks model usage without necessarily erasing archives | State clearly this hides/disables memory rather than full erasure |
| "Revoke login session" | Session tokens, caches, and active access | Does not mean deleting transcripts by default |

A deletion API must state its **exact scope**. If it actually only clears short-term memory, name it `clearWorkingMemory` or describe it accurately—never label it "Delete my data permanently."

## 11. Authentication and Authorization Must Precede Deletion

Deletion is a high-privilege operation. A user who guesses another person's `conversationId` must never be allowed to erase their history.

```text
Client -> POST /conversations/{id}/delete
       -> Authenticate principal
       -> Resolve tenant/account scope
       -> Authorize delete on conversation
       -> Record deletion request
       -> Apply deletion fence
       -> Delete each authorized store
       -> Verify and update status
```

### Mistakes to Avoid

- Using a self-declared `conversationId` as proof of ownership.
- Checking read rights in `ChatClient` while forgetting delete/export endpoints.
- Deleting vectors using only a `conversationId` filter when IDs can collide across tenants.
- Letting an app admin wipe another tenant's data solely based on a broad `"admin"` role without scope checks.
- Logging full conversation content in the deletion audit trail.
- Returning messages distinguishing whether another user's conversation exists, creating an existence oracle.

Always resolve a server-trusted **`ConversationScope`**: tenant, owner, internal conversation ID, policy, and valid capabilities.

## 12. Deletion Fence: Blocking Data Recreation After a Deletion Request

Consider this timeline:

```text
t0  User requests deletion of conversation C
t1  Delete worker clears C's ChatMemory
t2  Old embedding worker is still running
t3  Embedding worker writes C's memory chunk back
t4  Endpoint reports deleted, yet Vector Store holds data again
```

This is a **resurrection** bug: deleted data is recreated by a stale job.

### Solution: Durable Tombstone / Deletion Fence

```text
Conversation C: state = DELETING
  -> API rejects new requests that could write history
  -> Schedulers/workers forbidden from ingesting documents for C
  -> Queue consumers check tombstone before writing
  -> Cancel or drain in-flight tasks
  -> Delete active stores
  -> Re-verify and confirm
  -> State = ACTIVE_STORES_VERIFIED
```

The fence must have **distributed scope** if multiple app replicas exist; an in-JVM boolean will not stop workers on other hosts.

### Race Between Check and Write

Merely writing `if (!deleted) vectorStore.add(...)` is still insufficient: deletion can occur right between the check and the write. Strict guarantees require serialization/versioning, leases, transactional outboxes, or tombstone checks at commit time under a consistent protocol.

**Tombstones need their own lifecycle:** deleting a tombstone too early while stale queues or old backups can replay events allows data to reappear.

## 13. Designing a Deletion Ledger for Honest Progress Reporting

Instead of calling two APIs and returning "done," the app can track explicit state:

```text
DeletionRequest:
  tenantId
  conversationId
  requestId
  actorId / authorization evidence
  requestedAt
  state
  activeStoreChecks
  backupExpiryHorizon
  lastErrorCode
  retryCount
  completedAt
```

Example state machine:

| State | Meaning |
| --- | --- |
| `REQUESTED` | Valid request confirmed and recorded |
| `FENCED` | New writes and re-ingestion blocked within scope |
| `ACTIVE_DELETION_RUNNING` | Deleting from `ChatMemory`, transcripts, vectors, caches, etc. |
| `ACTIVE_DELETION_FAILED` | At least one primary store failed deletion or verification |
| `ACTIVE_STORES_VERIFIED` | Data confirmed absent from verified active stores |
| `BACKUP_RETENTION_PENDING` | Backup copies remain within policy retention window |
| `BACKUP_SCOPE_EXPIRED` | In-scope backups verified expired/handled |
| `EXCEPTION_REVIEW` | Valid retention obligation or blocker requires review |
| `CLOSED` | Workflow closed with evidence and published scope |

This is an **application-defined schema**, not a built-in Spring AI enum.

### Never Equate Active Deletion Completion with Backup Purge

A system can confirm "data is no longer served by live systems" while older immutable backups still remain on schedule. Users and compliance teams must receive **accurate scope and timelines**, not unsubstantiated absolute promises.

## 14. Java Example: Coordinating Per-Conversation Deletion

The sample below illustrates **responsibility boundaries** in a service using real `ChatMemory` and `VectorStore`, where authorization, ledger, ID catalog, and verifier are **application-implemented interfaces**.

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;

record ConversationScope(String tenantId, String conversationId) {}

record DeleteCommand(
        String authenticatedActorId,
        ConversationScope scope,
        String idempotencyKey) {}

interface DeletionAuthorizer {
    void requirePermission(DeleteCommand command);
}

interface DeletionLedger {
    void beginOrResume(DeleteCommand command);
    void markActiveVerified(DeleteCommand command);
    void markRetryableFailure(DeleteCommand command, String errorType);
}

interface WriteFence {
    void blockFutureWrites(ConversationScope scope);
}

interface VectorDocumentCatalog {
    List<String> listDocumentIds(ConversationScope scope);
    void deleteMappings(ConversationScope scope);
}

interface TranscriptStore {
    void deleteConversation(ConversationScope scope);
}

interface DeletionVerifier {
    // Must check all in-scope active stores; throw on failure.
    void verifyActiveAbsence(ConversationScope scope,
                             List<String> vectorIds);
}

public final class ConversationDeletionCoordinator {

    private final ChatMemory memory;
    private final VectorStore vectorStore;
    private final DeletionAuthorizer authorizer;
    private final DeletionLedger ledger;
    private final WriteFence fence;
    private final VectorDocumentCatalog catalog;
    private final TranscriptStore transcript;
    private final DeletionVerifier verifier;

    public ConversationDeletionCoordinator(
            ChatMemory memory, VectorStore vectorStore,
            DeletionAuthorizer authorizer, DeletionLedger ledger,
            WriteFence fence, VectorDocumentCatalog catalog,
            TranscriptStore transcript, DeletionVerifier verifier) {
        this.memory = Objects.requireNonNull(memory);
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.authorizer = Objects.requireNonNull(authorizer);
        this.ledger = Objects.requireNonNull(ledger);
        this.fence = Objects.requireNonNull(fence);
        this.catalog = Objects.requireNonNull(catalog);
        this.transcript = Objects.requireNonNull(transcript);
        this.verifier = Objects.requireNonNull(verifier);
    }

    public void delete(DeleteCommand command) {
        Objects.requireNonNull(command);
        authorizer.requirePermission(command);

        // Must be durable/idempotent and respected by all replicas/workers.
        ledger.beginOrResume(command);
        fence.blockFutureWrites(command.scope());

        try {
            ConversationScope scope = command.scope();
            List<String> documentIds = List.copyOf(
                    catalog.listDocumentIds(scope));

            // Each API clears only its own backend store.
            memory.clear(scope.conversationId());
            if (!documentIds.isEmpty()) {
                vectorStore.delete(documentIds);
            }
            transcript.deleteConversation(scope);

            // Verifier must never be a no-op or an arbitrary topK search.
            verifier.verifyActiveAbsence(scope, documentIds);

            // Delete mappings only after verification, or retain a minimal-access
            // tombstone for retries and reconciliation.
            catalog.deleteMappings(scope);

            ledger.markActiveVerified(command);
            // Never set "all backups deleted" status here!
        }
        catch (RuntimeException ex) {
            try {
                ledger.markRetryableFailure(
                        command, ex.getClass().getSimpleName());
            }
            catch (RuntimeException ledgerError) {
                ex.addSuppressed(ledgerError);
            }
            throw ex;
        }
    }
}
```

### Limits and Prerequisites of This Snippet

1. **No distributed transaction** spans both repositories and the Vector Store; one step can succeed before another fails.
2. `ConversationScope.conversationId` must be a true tenant/user-isolated internal key. If a backend uses non-globally-unique keys, pass full namespaced keys by design.
3. `DeletionAuthorizer`, `WriteFence`, `DeletionVerifier`, `TranscriptStore`, and the ledger **must never be no-op stubs**: if they cannot enforce their contract, fail closed.
4. `VectorDocumentCatalog` must track every memory chunk ID, embedding version, and related index. If the catalog is incomplete, ID-based deletion will miss records.
5. `markActiveVerified` covers only **active stores with matching verifiers**; this snippet omits caches, summaries, queues, analytics, and providers. Expand source coverage to match your system diagram before using this status.
6. Never return `CLOSED` right after this method; backups and retention have their own lifecycles.
7. Deleting mappings requires care: minimal metadata (tombstones) may be needed for retries and anti-resurrection.

**Never paste this coordinator into production and assume all deletion obligations are met.** It illustrates structure, not a substitute for permission governance, migrations, backup runbooks, and integration tests.

## 15. Why Maintain a Source → Derived Data Mapping?

When a user deletes `messageId=msg-42`, the application must know every derived copy:

```text
msg-42
  -> transcript event evt-9
  -> summary sum-13
  -> vector documents mem-1, mem-2, mem-3
  -> vector index embedding-v1
  -> vector index embedding-v2
  -> cache keys cache-A, cache-B
  -> analytics event ref ...
```

Relying solely on similarity search near the original sentence can miss:

- Summaries paraphrased very differently from the original text.
- Older embedding versions.
- Memories synthesized across two messages that no longer contain verbatim text.
- Chunks promoted into another tenant namespace via an authorized sharing workflow.
- Unindexed documents or ones with misapplied metadata.

### Managing Lineage

Derived data should carry metadata identifying **source, ownership scope, and version**:

```text
sourceType
sourceId / sourceMessageIds
tenantId
ownerUserId
conversationId
derivationKind
embeddingVersion
createdAt
expiresAt
deletionStatus
```

Not all metadata belongs inside the Vector Store itself; a separate **data lineage catalog** is often safer and cleaner. The catalog must have its own ACLs, retention, and deletion mechanism.

## 16. Deleting Shared Data: Never Recklessly Delete Others' Data

A tricky case: user X's conversation A generates summary S, which later becomes a shared workspace artifact under valid permissions.

When user X requests deletion of the conversation, two questions arise:

1. Does S contain X's personal data falling within the deletion scope?
2. Does S carry retention obligations, shared ownership, or business facts that cannot be arbitrarily destroyed?

There is no simplistic technical answer like "delete every document with `sourceUserId=X`" for all cases. Apply **data classification, legal, and ownership policies** first; sometimes content must be redacted, non-personal facts separated, or exceptions handled under governance.

**Safety rule:** never delete another tenant's data without authority, and never retain personal data contrary to policy simply because it was copied into a shared document.

## 17. What Types of Backups Exist?

"Backup" means more than a single compressed database dump. Inventory all of them:

| Type | What can it contain? | Deletion question |
| --- | --- | --- |
| Full database snapshot | Old memory/transcript rows at snapshot time | How long retained, and is it immutable? |
| Incremental/differential backup | Changes since base snapshot | Which backups are required to restore? |
| Write-ahead log / binlog | Pre/post-change INSERT/UPDATE/DELETE records | What are WAL retention and backup policies? |
| Read replica | Near-real-time replicated data | What is lag and delete replication status? |
| Vector index snapshot | Embeddings, text, metadata, and graphs/indexes | Are all collections/versions captured? |
| Object storage versioning | Multiple versions of files/summaries | Do delete markers hide rather than purge old versions? |
| Offline/off-site backup | Copies outside primary system | Who owns access and retention? |
| Immutable/WORM backup | Snapshots locked against modification during protection period | Expires on schedule, cannot scrub individual records immediately |
| Disaster recovery image | Cloned environment/volume images | Could recovery reintroduce old memory? |
| Temporary export | CSV/JSON or data dumps for support | Tracked and governed as backups? |

### Backup Scope Must Be Verified Against Real Infrastructure

For example, a PostgreSQL snapshot may hold `ChatMemoryRepository` and transcripts, yet **omit** a Vector Store running on another cluster. A MinIO/S3 backup job might back up uploaded files without capturing the deletion ledger. Never let a "full backup" label imply every store in the application is covered.

## 18. Why Do Immutable Backups Pose a Special Challenge?

Immutable backups defend against ransomware or accidental/malicious alteration. Many platforms forbid deleting individual records or destroying snapshots before their lock expires.

This creates two concurrent objectives:

- **Privacy deletion:** stop serving and processing deleted data when no valid retention ground remains.
- **Recovery integrity:** prevent arbitrary modification of backups during the protection window.

The standard technical/operational resolution is **early active-store deletion**, strict backup access restrictions, minimal purpose-fit backup retention windows, and **ensuring every restore replays deletions** before opening access.

Never promise "permanently erased from all backups immediately" if the platform does not support it. Align policies, disclosures, and verification with legal and security teams.

### Backups Are Not a Daily Query Store

Retaining backups under valid policy does not permit using them to answer chatbot queries or retrain models once data has been deleted from active stores. Backups require strict access and purpose controls—never use them to bypass a deletion fence.

## 19. Restoring Backups Without "Resurrecting" Deleted Data

A safe restore workflow:

```mermaid
flowchart TD
    B[Select valid backup] --> Q[Restore into isolated quarantine]
    Q --> N[Block traffic and ingestion]
    N --> D[Read deletion ledger and tombstones]
    D --> R[Replay deletion requests after backup timestamp]
    R --> V[Verify ChatMemory / transcript / vectors / caches]
    V --> G{Security checks satisfied?}
    G -->|No| X[Continue remediation; do not serve traffic]
    G -->|Yes| U[Rebuild indexes / reconnect services]
    U --> A[Re-enable traffic]
```

### Timeline Example

```text
Day 01: Snapshot S1 contains conversation C.
Day 03: User deletes C; active stores confirm deletion.
Day 05: System fails and restores from S1.

If opened immediately:
  C is restored from snapshot -> VIOLATES deletion commitment.

If restored into quarantine:
  Apply C's tombstone -> delete C from restored stores
  Verify -> only then allow user access.
```

### Deletion Ledgers Must Survive Disasters

If your deletion ledger sits **only inside the same DB restored from an old snapshot**, the ledger itself gets rolled back prior to the deletion date. Maintain an **independent/policy-protected deletion record** to replay post-backup requests. Simultaneously, keep **minimal metadata** in the ledger so it never recreates the deleted payload itself.

## 20. Crypto-Shredding: When Useful and Its Limits

**Cryptographic erasure** relies on encrypting data with a narrowly scoped key and destroying all decryptable copies of that key.

```text
Conversation C -> DEK_C
Data ciphertext_C stored in primary + backups
Delete request -> destroy DEK_C and all recoverable copies
=> ciphertext_C can no longer be decrypted with that key
```

A DEK is a *data encryption key*. Designs can use per-user/per-conversation keys or envelope encryption with a key hierarchy.

### Mandatory Conditions

- The key is truly **exclusive to the scope being deleted**; if multiple tenants share a key, destroying it destroys others' data.
- Zero copies of the key remain in KMS backups, HSM replicas, caches, or decryptable exports.
- Zero plaintext copies remain in indexes, logs, caches, snapshots, or external providers.
- The system can attest key destruction within platform policies and constraints.
- Legal/key-retention obligations for backup/DR and approved exceptions are accounted for.

**An encrypted-at-rest database cannot automatically delete individual users by destroying a key.** If one shared key covers the entire database, destroying it breaks all data; keeping it lets backups decrypt the user's content.

Crypto-shredding is a **conditional supplementary control**, not a replacement for deleting plaintext copies and managing providers.

## 21. Deletion Status and UI/API Design

An API should report progress accurately:

```json
{
  "requestId": "delete-req-001",
  "scope": "conversation",
  "status": "ACTIVE_STORES_VERIFIED",
  "activeAccess": "DISABLED",
  "backups": "RETENTION_PENDING",
  "message": "Data access has been blocked and removed across verified active stores; backups remain subject to retention cycles."
}
```

This is an **illustrative application-designed format**, not a built-in Spring AI response.

### Ambiguous Statuses to Avoid

- `SUCCESS` upon merely receiving the request before deletion has run.
- `FULLY_ERASED` while snapshots remain within retention.
- `FAILED` when several active stores succeeded while one slow backend timed out—use a partial/retry status to avoid misinterpretation.
- `NOT_FOUND` for unauthorized IDs if it leaks whether someone else's conversation exists.

Some systems should return `202 Accepted` with a request ID for asynchronous deletion plus a status endpoint; that is an API choice, not a `ChatClient` default.

## 22. Deletion Workflows Must Be Idempotent and Resumable

A deletion job can fail at any point:

```text
Step 1: fence OK
Step 2: ChatMemory.clear OK
Step 3: VectorStore.delete TIMEOUT
Step 4: transcript delete not yet run
```

On retry:

1. Never drop the fence.
2. Load the ledger and approved scope.
3. Re-read previously identified document IDs.
4. Call delete by ID where backends support idempotent deletes; an already-missing document is not a business failure.
5. Continue remaining stores; record failures rather than flipping status to verified.
6. Update active scope status only after independent verification passes.
7. Retain tombstones long enough to block replays.

**Deletion can be designed for "at-least-once, idempotent effect."** Never promise every backend call executes literally once—when a network ACK is lost, execution count may be unknown.

### Risk of Listing IDs First and Deleting Later

If a worker writes a new vector after the catalog was read, the initial ID list misses the new document. Therefore **fencing/serialization must take effect before snapshotting deletion scope**, and verifiers must catch late-arriving records.

## 23. Legal Holds, Exceptions, and Commitment Boundaries

Sometimes systems must retain certain data under valid obligations despite a deletion request. Never apply broad or indefinite "legal holds" merely to avoid implementing deletion.

An operational policy should specify:

- Who may create/approve exceptions and on what basis?
- What are the exact data scope and retention duration?
- Is retained data **isolated from `ChatClient`/Vector Store retrieval**?
- Who holds access, under what auditing and periodic review?
- How does the deletion workflow resume once the hold expires?
- What does the UI communicate without disclosing sensitive details?

Legal requirements vary by country, data category, industry, and context. This section is **technical/architectural control guidance, not legal advice**. Retention periods and exceptions must be confirmed by your organization's authorized teams.

## 24. Model and Embedding Providers Sit Outside the Application Database

When calling `ChatModel` or `EmbeddingModel` via external APIs, the app may transmit:

- User/assistant text inside prompts.
- Historical messages or summaries.
- RAG data injected into system/user context.
- Text sent for embedding generation.
- Tool results, files, or media depending on enabled features.

Deleting records in the application database **does not prove** data was deleted from all provider systems.

### Clauses to Check in Provider Contracts

1. Is data retained for abuse/incident monitoring, and for how long?
2. Are zero-retention, data residency, or non-training options enabled?
3. Is there an API/process to delete request-linked data?
4. How does the provider use subprocessors and backups?
5. Do usage/telemetry logs capture prompt contents?
6. Are chat payloads and embedding requests treated differently?
7. Can the system avoid sending highly sensitive data via masking or self-hosted models?

Never assert a specific provider's policy without checking current documentation and contracts. **Mapping data flows upfront** reveals whether a deletion request requires a provider workflow.

## 25. Managing Caches, Queues, and Logs: Commonly Forgotten Copies

### Caches

A cache key may hold prompts/responses/memories:

```text
cache-key:
  tenantId + conversationId + normalizedPrompt + modelVersion

cache-value:
  response text + retrieved memory IDs
```

If a conversation is deleted while the cache retains old responses, subsequent requests can receive stale data without touching `ChatMemory`. Invalidate by scope, not solely by exact prompt key. For distributed caches, account for replication and TTLs.

### Queues / Outboxes / DLQs

A `MemoryCreated` event may be sitting in a queue when deletion arrives. Consumers must check the deletion fence prior to ingestion and mark obsolete events appropriately. If events carry plaintext, queues, DLQs, and audit trails also need dedicated retention policies.

### Logs / Tracing

Avoid `log.info("prompt={}", prompt)` or logging `ChatClientRequest.toString()` in uncontrolled production logs. Existing records must follow retention, access control, redaction, and deletion processes matching the data type.

**You cannot clean up past copies simply by lowering log levels today**: historical logs, APM exports, and support bundles may still retain them.

## 26. Two-Tier Deletion Verification Design

### Tier 1: Verifying API Behavior and Active Stores

- `ChatMemory.get(id)` returns empty after `clear` once repository succeeds and no new writes occur.
- Canonical transcripts return no messages for the deleted scope.
- Vector Store no longer holds relevant document IDs across all checked collections/versions.
- Summaries/caches no longer serve that data.
- Queues/workers do not re-ingest from old events.
- Search/analytics indexes no longer expose the data.
- User A's endpoints cannot read or delete user B's data.

### Tier 2: Verifying Persistence and Restore

- Backup inventory identifies every snapshot that could contain the data.
- Backup retention lifecycles are configured and monitored.
- Restore tests restore into **quarantine** and replay the deletion ledger.
- Post-restore verifiers confirm deleted data is never served.
- Out-of-region/offline replicas and object versions are inventoried too.
- Evidence exists for backup expiration milestones or approved exceptions.

**Never verify solely via a similarity search**, because ANN can miss items. Where a backend supports ID/count queries, call direct APIs to confirm zero in-scope records remain; for derived sources, verify coverage using the lineage catalog.

## 27. Testing: Never Use Real Data to Test Deletion

Suggested test matrix:

| Test | Setup | Outcome to prove |
| --- | --- | --- |
| T1 | Memories for two conversations in same tenant | Only target conversation is cleared |
| T2 | Identical raw conversation ID in two mock tenants | Internal key/namespace separation prevents cross-deletion |
| T3 | One memory producing 3 vector documents | All three IDs deleted properly |
| T4 | Concurrent `embedding-v1` and `embedding-v2` | Deleted across every version sourced from conversation |
| T5 | Summary derived from two messages | Summary deleted/updated per lineage |
| T6 | Cache already holding an answer | Cache never serves data after deletion |
| T7 | Embedding worker runs pre-delete, writes post-delete | Fence blocks resurrection |
| T8 | Vector Store delete times out | Ledger records retryable failure, never marks complete |
| T9 | Delete succeeds but ACK lost | Idempotent retry leaves other data untouched |
| T10 | Client resends same request ID | Does not spawn conflicting deletion workflows |
| T11 | Another user attempts to delete unowned ID | Rejected before touching any store |
| T12 | Delete while stream is active | New writes blocked/coordinated per policy |
| T13 | Tool created file copy outside memory | Mapping and workflow clean up that location |
| T14 | Restore from pre-deletion snapshot | Tombstones replayed before serving |
| T15 | Unexpired immutable backup | API accurately reports `BACKUP_RETENTION_PENDING` |
| T16 | Backup reaches end of life | Snapshot deletion observed and evidenced |
| T17 | Approved legal hold | Data isolated; workflow does not claim full erasure |
| T18 | Provider already received prompt | Confirm provider contract scope rather than guessing |
| T19 | In-memory cache/node restart | Deleted memory never repopulated from other sources |
| T20 | User requests account deletion | All conversations, files, embeddings, and derived stores in scope |

### Testing Controller + Service

Verify the deletion endpoint **never accepts an arbitrary `tenantId` from the client**, using only server-resolved scope after authentication. Confirm with spies/mocks that if `authorizer.requirePermission` throws, `chatMemory.clear` and `vectorStore.delete` **never run**.

### Testing Real Backends

Use test databases and vector backends with benign fixtures. Never infer physical or replica deletion capabilities solely from mocks. For backups, run restore drills in an isolated environment disconnected from production data.

## 28. Observability and SLOs for Data Deletion

Collect operational metrics such as:

```text
deletion.requests.total
deletion.active.success
deletion.active.failure
deletion.active.duration
deletion.vector.pending
deletion.queue.replay.blocked
deletion.backup.pending.count
deletion.restore.replay.success
deletion.verification.failed
deletion.outstanding.age
```

These names are **application-defined examples**.

A real SLA/SLO should clearly define:

- Maximum time to revoke active access after a request.
- Target completion time for active deletion.
- Policy retention duration for backups.
- Monitoring for overdue requests or unresponsive stores.
- Who approves exceptions and how notifications work.
- What evidence confirms each milestone.

Never expose user data or exploitable IDs on public dashboards. Use masked/opaque request IDs and minimal metadata.

## 29. Cost and Complexity of Deletion

Deletion carries real trade-offs:

| Item | Trade-off |
| --- | --- |
| Storing lineage IDs | Extra metadata and catalog, enabling precise deletion |
| Per-tenant vector collections | Stronger isolation, potentially more indexes to manage |
| Delete by ID | Accurate when catalog is complete |
| Delete by filter | Flexible, depends on backend/index metadata support |
| Index compaction / rebuild | Can consume CPU/I/O, not always immediate |
| Short backup retention | Shortens data window in snapshots, may affect RPO/RTO |
| Immutable backups | Strong tamper resistance, harder to scrub single records mid-window |
| Per-scope encryption keys | Supports conditional crypto-erasure, complex KMS operations |
| Restore quarantine | Lengthens recovery time while preventing data resurrection |
| Audit ledger | Adds operational overhead, provides evidence and retry/reconciliation |

**Optimizing cost never means skipping deletion.** Build deletion and recovery mechanisms into the memory design from day one, rather than scrambling to trace derived copies when the first user request arrives.

## 30. Worked Example: Deleting a Conversation with Semantic Memory and Backups

Suppose:

```text
User U owns conversation C.
ChatMemoryRepository: 12 messages for C.
TranscriptStore: 30 full turns.
VectorStore:
  index-v1: 5 documents sourced from C.
  index-v2: 8 documents sourced from C.
SummaryStore: 2 summaries for C.
Cache: 3 keys.
Backups: S1, S2 hold pre-deletion data.
```

### Workflow

**Phase A — Intake**

1. Authenticate user U and verify permission to delete C.
2. Ledger records request D and source data scope.
3. Fence blocks new writes for C, including semantic memory workers.

**Phase B — Active Deletion**

4. Query lineage for IDs across both `index-v1` and `index-v2`.
5. `chatMemory.clear(C)`.
6. Delete transcripts and summaries per approved rules.
7. `vectorStore.delete(ids)` on each relevant backend/index.
8. Invalidate the three cache keys and stop replay of old queue/outbox events.
9. Verifier confirms no data remains servable for C.

**Phase C — Backups and Recovery**

10. Ledger marks `ACTIVE_STORES_VERIFIED` and `BACKUP_RETENTION_PENDING` while S1/S2 exist.
11. Backups S1/S2 stay protected and excluded from normal operations.
12. If restoring from S1/S2 is ever needed, restore into quarantine, replay D, then verify.
13. Once S1/S2 expire per policy and all exceptions clear, update backup status accordingly.

**Status message to communicate:** "Data in scope C has been removed/disabled from serving across all verified active stores; backups remain under separate retention policy and will never be restored into service without re-applying deletion." Never make unverified promises about external providers or copies outside your control.

## 31. Hands-On Lab: Building Verifiable Deletion

### Step 1 — Define Policies

Draft a retention table covering working memory, transcripts, semantic memory, summaries, error logs, and backups. For each, specify start anchor, access rules, and deletion triggers. **Never copy illustrative numbers directly as legal retention periods.**

### Step 2 — Map Data Lineage

Create a test conversation with four messages, one summary, and three vector documents. Attach `sourceMessageId`, `conversationId`, `tenantId`, and `embeddingVersion`, and build the mapping catalog.

### Step 3 — Call `ChatMemory.clear`

Run `chatMemory.clear(testConversationId)` and verify `get` returns empty. Check the Vector Store to observe the documents still present, demonstrating `clear`'s scope limit.

### Step 4 — Delete from Vector Store

Call `vectorStore.delete(ids)` with the three recorded IDs. Verify via direct ID/backend APIs rather than relying solely on an empty semantic similarity query.

### Step 5 — Test Authorization

Have a different test user attempt to delete the original owner's conversation. Expect the authorizer to block it with **zero backend write/delete calls**.

### Step 6 — Simulate Re-Ingesting Worker

Hold a pending embedding event, trigger delete/fence first, then run the consumer. Expect the consumer not to recreate the document.

### Step 7 — Test Mid-Workflow Failure

Inject a timeout on vector deletion after `ChatMemory` was cleared. Verify the ledger records a partial failure, retries never delete another tenant's data, and status never falsely claims full completion.

### Step 8 — Backup and Restore Rehearsal

Snapshot **test data**, delete and verify active stores. Restore the snapshot into an isolated environment; replay tombstones before opening access. Confirm deleted data is not served after restore.

### Step 9 — Check Caches and Logs

Create a cached response from the test conversation; after deletion, verify a cache miss or deleted state. Inspect test logs to verify full prompts were never logged accidentally.

### Step 10 — Produce an Evidence Report

Record request ID, scope, timestamps, verified active stores, backups still in retention, exceptions, and restore test outcomes. Never attach the deleted payload itself to the report.

## 32. Self-Assessment Questions

1. What does `ChatMemory.clear(conversationId)` delete, and what does it not automatically delete?
2. Why is `maxMessages` not time-based retention?
3. What are the differences among window eviction, logical deletion, and physical deletion?
4. Why doesn't an empty `similaritySearch` result prove all vectors were deleted?
5. What is the advantage of `VectorStore.delete(List<String>)` when you have document lineage?
6. Why must `conversationId` metadata be paired with tenant/user scope in multi-user environments?
7. If a summary is generated from multiple messages, how should provenance be tracked for proper deletion?
8. How do "delete conversation" and "delete all account data" differ?
9. Why must deletion authorization run before touching the repository or Vector Store?
10. Why is a deletion fence needed prior to clearing active stores?
11. How can a race occur between a worker checking a tombstone and writing a vector?
12. Which states should a deletion ledger track to distinguish active deletion from backup expiration?
13. Why might immutable backups not support deleting a single record?
14. When restoring from a snapshot taken before a deletion date, what must happen before opening access?
15. What goes wrong if the deletion ledger lives inside the same old snapshot being restored?
16. Can crypto-shredding delete a single user's data when the whole database shares one encryption key?
17. Can destroying a DEK "delete" data if plaintext still sits in logs?
18. Which stores does Redis TTL clear automatically, and which does it miss?
19. Why can a queued event resurrect semantic memory after deletion?
20. How does deleting a conversation in Session Memory differ from compaction?
21. Why doesn't one DB transaction cover deleting vectors in a separate backend?
22. When `vectorStore.delete` times out, should the API report that all stores deleted cleanly?
23. How must external embedding/chat providers be accounted for in a data inventory?
24. When backups remain in retention, how should the API describe deletion status?
25. Which evidence is needed to verify active data deletion and prevent restores from resurrecting deleted data?

## 33. Pre-Production Deletion Checklist

| Question | Verification criterion |
| --- | --- |
| Is the data inventory complete? | Covers messages, transcripts, vectors, caches, logs, queues, backups, and providers if applicable |
| Is deletion scope clear? | User/tenant/conversation/record and ownership rules defined |
| Does an authorizer run before every delete? | Cross-tenant deletion impossible |
| Does source-to-derived lineage exist? | Maps messages → summaries/vectors/index versions |
| Is a durable deletion fence active? | Workers cannot recreate deleted data |
| Are idempotency and request IDs present? | Retries after failure never corrupt scope |
| Are active and backup statuses separated? | Never reports "fully erased" prematurely |
| Does the verifier check by ID/backend? | Never relies solely on ANN `topK` |
| Are partial failures handled? | Never swallows exceptions or fakes completion |
| Are `embedding-v1`/`v2` covered? | No stale index versions missed |
| Are queues/DLQs and caches covered? | No stale replays or cache hits |
| Are backup inventory and retention clear? | Snapshot/region/immutable scopes documented |
| Does restore use quarantine + tombstone replay? | Never serves resurrected deleted data |
| Is crypto-erasure understood accurately? | No claims exceeding key/backup boundaries |
| Are legal holds/exceptions governed? | Approved and isolated from normal serving paths |
| Are provider policies verified? | No promises beyond controllable scope |
| Were multi-tenancy and crash/retry tested? | No data leaks or resurrections |
| Is logging minimized? | Ledger and metrics avoid storing unnecessary PII |
| Do operators have a runbook? | Clear ownership and evidence procedures |
| Do API/UX state scope honestly? | Distinguishes `REQUESTED`, `VERIFIED`, `BACKUP_PENDING` |

## 34. Conclusion

**Conversation data security does not end at `ChatMemory.clear(...)`.** In Spring AI, `ChatMemoryRepository` and `MessageWindowChatMemory` manage short-term memory state; `VectorStore` holds semantic memory chunks; and transcripts, summaries, caches, queues, logs, Session Memory, and backups each follow separate lifecycles. Proper deletion must target **every place data is stored or derived**, not solely the class `ChatClient` calls.

To build verifiable retention and deletion policies, combine **a data inventory, pre-deletion authorization, lineage tracking, a deletion ledger, anti-resurrection fencing, ID-based vector deletion, active-store verification, backup retention, and tombstone-replaying restores**. With immutable backups, **never assume single records can be physically scrubbed instantaneously**; state remaining windows clearly, protect backups, and never bring deleted data back into serving environments.

What builds real trust is not a "Delete" button that looks responsive in the UI, but a commitment that is **accurately scoped, conditional on verified facts, backed by audit evidence, and still holds true after failures or disaster recovery**.

## Official References

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, conversation IDs, Redis TTL, and Session Memory direction.
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore.delete(List<String>)`, delete by filter, metadata grouping, and backend limits.
- [Spring AI – Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only session event logs, active views, and why compaction differs from source deletion.
- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Message/VectorStore Memory Advisors and passing conversation IDs.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API changes and legacy memory deprecations.
- [NIST SP 800-88 Rev. 2 – Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final): terminology and methods for sanitizing stored data.
- [NIST SP 800-57 Part 1 – Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle principles.

*Retention periods, ledger schemas, and coordinator snippets in this lesson are architectural illustrations; they do not constitute legal advice or deletion guarantees on any specific system. Before production, verify Spring AI/backend APIs, organizational policies, and provider contracts, and run integration and restore drills. Deep academic Content QA belongs to STEP 6 of the workflow.*
