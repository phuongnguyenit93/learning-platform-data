# Deleting Entities With Many Dependent Records and Preventing Orphaned Data

## 1. Deleting an Entity Is More Than Deleting One Record

In NoSQL systems, data is typically organized around **query patterns** rather than always linked via foreign keys as in a relational database. One business entity can appear across many documents, keys, partitions, graph edges, secondary lookup tables, and external services. Therefore, "deleting an entity" usually spans a far wider scope than a single `DELETE` statement.

For example, a team collaboration app stores:

```text
workspace:W42                           -> workspace info
workspace-members:W42                   -> member ID list
project:P11                             -> project belonging to W42
task:T901                               -> task belonging to P11
activity:W42:2026-11                    -> activity events
user-workspaces:U7                      -> user's workspace list
search-index:workspace:W42              -> copy used for search
object-storage/W42/attachments/...      -> file attachments
cache:workspace:W42                     -> cache
```

Deleting only `workspace:W42` leaves the rest holding references to a nonexistent workspace. Those records become **orphaned** in one or more senses, causing display bugs, broken access control, wasted storage, and hard-to-control recovery.

An even worse scenario occurs when:

1. A worker deletes old tasks of workspace W42.
2. Another request checks that the workspace still exists.
3. The worker deletes workspace W42.
4. That request creates a new task under W42.

Result: **a brand-new orphaned task appears right after cleanup reports completion**.

Thus, deleting correctly requires simultaneously addressing **dependency scope**, **concurrent write races**, **atomicity**, **recoverability**, and **data retention policies**.

### Learning Objectives

After this lesson, you can:

- Classify owned child data, shared linked data, and copied/projected data.
- Choose `RESTRICT`, `CASCADE`, `DETACH`, `SET NULL`, soft delete, or archive policies per business rules.
- Recognize orphan types: dangling references, parentless child documents, stale index copies, detached files.
- Design deletion states so no new child data is created during cleanup.
- Know when a multi-record transaction suffices versus when a batched workflow is needed.
- Design retries, idempotency, checkpoints, outboxes, and reconciliation.
- Distinguish deletion behaviors across document, key–value, wide-column, and graph databases.
- Understand why logical deletion, physical deletion, TTLs, and backup erasure are distinct goals.

## 2. Inventory Ownership Relationships Before Deciding How to Delete

Not every relationship pointing to a parent entity means "delete the parent, delete everything attached".

### 2.1. Data Ownership and Referencing Are Not the Same

Suppose workspace W42 has two users U7 and U8, both of whom also belong to other workspaces.

```mermaid
flowchart TD
    W["Workspace W42"] --> P["Project P11"]
    P --> T["Task T901"]
    W --> M["Membership U7:W42"]
    W --> N["Membership U8:W42"]
    M --> U["User U7 — shared"]
    N --> V["User U8 — shared"]
    T --> F["File attachment — may have separate ownership"]
    W -. "copied into" .-> S["Search index / cache / analytics"]
```

Proper decisions might be:

- **Delete by ownership:** projects, tasks, and memberships owned exclusively by W42 may need deletion or archiving alongside the workspace.
- **Unlink only:** U7 and U8 are shared user accounts and must not be deleted with W42.
- **Inspect file ownership:** files uploaded solely for W42 can be deleted; shared or multi-referenced files need a separate policy.
- **Purge projections/caches:** search copies or caches must no longer expose W42.
- **Retain audits per policy:** certain events must be kept in controlled storage, potentially anonymized or scrubbed of sensitive data.

You cannot decide by "scanning every record with `workspaceId = W42` and deleting it", because some data merely references W42 and must survive.

### 2.2. Dependency Inventory Table

| Data | Access Key | Relationship to W42 | Suggested Policy |
|---|---|---|---|
| Workspace metadata | `workspaceId` | Root entity | Mark then delete / keep tombstone |
| Project | `workspaceId + projectId` | Owned | Delete or archive per policy |
| Task | `projectId + taskId` | Belongs to project | Delete with project; requires access path to tasks |
| Membership | `workspaceId + userId` | Association | Delete membership, keep User |
| User account | `userId` | Shared | Keep intact |
| User workspace listing | `userId` | Index / projection | Remove W42 from list |
| Activity history | `workspaceId + bucket` | History / audit | Retain, anonymize, or delete per requirement |
| Search document | `workspaceId` | Read copy | Delete projection |
| Redis cache | `cache:workspace:W42` | Rebuildable copy | Invalidate, TTL, or namespace version |
| File in object storage | `objectKey` | Dependent or shared | Determine ownership and handle lifecycle |
| Billing record | `invoiceId` | Financial evidence | Never delete blindly; apply retention rules |

**What to document in the design:** for each record type, who owns it, who can create/delete it, which key locates it, whether history must remain, and which transaction scope covers it.

### 2.3. Distinguish Four Types of Orphaned Data

1. **Child orphan:** a child record still holds `workspaceId = W42`, while parent W42 no longer exists.
2. **Dangling reference:** a record still points to a deleted ID, e.g., `user-workspaces:U7` still lists W42.
3. **Stale projection:** a search index, cache, or denormalized table still serves info from a deleted entity.
4. **Detached external resource:** a file, object, event subscription, or off-DB resource no longer validly referenced.

Some records are "orphaned" in business terms without being structurally broken in the database—for example, an audit log retained after its workspace is gone. Detectors must therefore follow **retention and ownership policies**, not merely check whether a parent key exists.

## 3. Six Dependency-Handling Policies

A design must clearly define what "delete" means for each relationship.

| Policy | Behavior | When Appropriate | Risk |
|---|---|---|---|
| **RESTRICT** | Block parent deletion while critical dependents exist | Active contracts or obligations must settle first | Deletion blocked; needs resolution workflow |
| **CASCADE** | Delete owned data alongside parent | Child data only has meaning with parent | Over-deletion if ownership is misclassified |
| **DETACH / unlink** | Remove link, keep related entity | Users, tags, shared resources | Reverse indexes/lists still need updating |
| **SET NULL / reassign** | Clear or move reference to another entity | Tasks moved to another project | Must define new owner without losing data |
| **SOFT DELETE** | Mark deleted / hide from queries | Undo needed, audits, multi-step cleanup | Data remains; every query must filter status |
| **ARCHIVE / RETAIN** | Move to cold storage or keep per policy | History, long-term compliance | Ongoing storage and security/privacy obligations |

One workspace may use multiple policies simultaneously: `CASCADE` for tasks, `DETACH` for users, `RETAIN` for invoices, `INVALIDATE` for caches, and `DELETE OBJECT` for private files. No single generic NoSQL command means "delete exactly everything business rules dictate".

### 3.1. Soft Delete Is Not Physical Deletion

Example:

```json
{
  "workspaceId": "W42",
  "lifecycle": "DELETING",
  "deletedAt": "2026-11-14T08:00:00Z",
  "deletionOperationId": "DEL-W42-20261114"
}
```

This record still sits in storage. If queries omit filtering on `lifecycle`, the workspace can still surface in the UI. If personal data must be permanently erased, simply setting `deletedAt` does not satisfy that requirement.

Separate clearly:

- **Hide from product:** APIs stop serving the entity and reject new mutations.
- **Delete operational dependents:** purge scoped records, indexes, caches, and files.
- **Delete per data policy:** handle backups, snapshots, legal retention, logs, and other copies per regulation.

These milestones differ in timing and verifiability.

## 4. Why Deleting the Parent First Can Create Orphans

Suppose `tasks` holds `workspaceId` with no enforced foreign key to `workspaces`.

Naive code:

```text
DELETE workspace WHERE workspaceId = W42
DELETE tasks WHERE workspaceId = W42
```

If the second command fails, the parent is gone while tasks remain. Reversing the order is still not enough:

```text
DELETE tasks WHERE workspaceId = W42
DELETE workspace WHERE workspaceId = W42
```

If another request creates a new task in between, the new record survives after the parent is deleted. This is a **write race**; picking an order does not replace concurrency protection against parallel writes.

### 4.1. Read–Check–Create Child Race

Suppose the task-creation API does:

```text
parent = GET workspace:W42
if parent exists:
    PUT task:T902 {workspaceId: "W42"}
```

Two actors:

| Time | Task Creation Request | Deletion Worker |
|---|---|---|
| T1 | Reads W42, sees `ACTIVE` | |
| T2 | | Sets W42 to `DELETING` |
| T3 | | Scans and deletes old tasks |
| T4 | Writes task T902 | |
| T5 | | Finishes deletion |
| Outcome | T902 exists | W42 is gone |

**Checking the parent with a `GET` before writing never stops races.** Force child creation and transitioning the parent to non-writable **to contend on the same atomic condition or an equivalent synchronization mechanism**.

### 4.2. API Requests Are Not the Only Source of Child Writes

Writes can also arrive from:

- Background workers processing previously queued jobs.
- Consumers handling late or replayed events.
- Batch imports/backfills.
- Scheduled tasks generating snapshots or reports.
- Other services caching an `ACTIVE` status.
- Client retries after timeouts from requests sent before deletion began.

A sound deletion design must block/gate **every write path capable of creating dependents**, not just the UI endpoint.

## 5. Lifecycle States and "Fences" Against New Writes

For entities with many dependents, an **explicit stateful deletion workflow** recovers far better than a single delete command.

### 5.1. Suggested State Machine

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DELETING: valid delete request
    DELETING --> DELETED: operational cleanup complete
    DELETED --> PURGED: policy-level erasure complete
    DELETING --> DELETE_FAILED: error requiring intervention
    DELETE_FAILED --> DELETING: retry / resume
    PURGED --> [*]
```

Interpretation:

- `ACTIVE`: allows queries and child creation when permissions/conditions pass.
- `DELETING`: rejects new dependents and hides from normal read paths; workers execute cleanup.
- `DELETE_FAILED`: deletion started but a step failed; never automatically reopen writes.
- `DELETED`: operational cleanup conditions met; tombstones/audits may remain per policy.
- `PURGED`: physical deletion steps within committed scope completed; do not claim backups are erased without matching evidence and policy.

State names are **application modeling**, not mandatory database keywords. Some systems use `DELETE_REQUESTED`, `DRAINING`, `TOMBSTONED`, or `ARCHIVED`. What matters is that every state has an explicit read/write contract.

### 5.2. Set Deletion State via Conditional Update

Pseudocode:

```text
UPDATE workspace:W42
SET lifecycle = "DELETING",
    deletionOperationId = "DEL-20261114-W42",
    deletionStartedAt = now
ONLY IF lifecycle = "ACTIVE"
```

A repeated delete request with the same operation ID can be treated as in-progress; a different operation ID must follow conflict policy. If a user clicks "delete" twice, do not spawn two competing cleanup jobs.

**Guard point:** transitioning from `ACTIVE` to `DELETING` must be enforced atomically by the store's API. Once transitioned, all child-creation paths must fail to commit new dependent records.

### 5.3. Parent Updates and Child Creation Must Share a Contention Point

Two common approaches:

1. **Transaction covering both parent state check/update and child creation.** For example, write the child while incrementing a `version`/`counter` on the parent in the same transaction; deletion also updates that same parent. Thus both flows contend on the same item rather than relying on snapshot reads.
2. **Per-parent-ID serialization / coordination.** Every mutation for a workspace passes through one guaranteed control point handling in-flight requests and retries.

Option (1) requires transactions genuinely supporting the needed item scope and isolation. Option (2) requires locks/queues handling failover, leases, and stale workers; an in-process mutex alone fails across multiple instances.

**Do not assume "a transaction reading parent state then creating a child" suffices under all isolation levels.** Under some snapshot models, a transaction that reads the parent and writes a separate child without writing/locking the parent can still race with a deletion transaction.

### 5.4. Prevent ID Reuse After Deletion

If `W42` is fully deleted and someone later creates a new workspace with **the same ID**, an old retried deletion job could wipe the new data. This is the **ABA / identity-reuse** problem.

Mitigations:

- Use non-reusable IDs, or record `generation` / `deletionEpoch`.
- Bind cleanup workers to `(workspaceId, generation)` rather than bare IDs.
- Retain tombstones/ledgers long enough to reject stale requests and events.
- When deleting children, verify owner `generation`/`version` if supported by the model.
- Expire stale events/jobs or require generation reconciliation.

Prefix-based deletion ignoring generation can destroy a newly recreated entity's data.

## 6. Three Deletion Strategies by Scale and Transaction Boundary

### 6.1. One Small Transaction for a Known Dependent Set

Fits when:

- Related items are few and known upfront.
- The database supports transactions across all affected items/collections/partitions.
- Transaction duration and size stay within product limits.
- All other writers also honor concurrency constraints.

A single transaction can delete memberships and the group record together. Yet if a workspace holds millions of tasks and hundreds of thousands of files, putting everything in one transaction is impractical.

### 6.2. Multi-Stage Stateful Deletion With Retries

Used when dependents are huge or span multiple systems:

```mermaid
flowchart TD
    A["Receive delete request for W42"] --> B["Check permissions, retention, and policy"]
    B --> C["Atomic: ACTIVE → DELETING"]
    C --> D["All writers blocked from creating new dependents"]
    D --> E["Enumerate dependents via index/manifest"]
    E --> F["Delete in idempotent batches"]
    F --> G["Clean indexes, projections, caches, files"]
    G --> H["Reconcile and verify completion conditions"]
    H --> I{"Errors or valid dependents remain?"}
    I -->|Yes| J["Checkpoint / retry / investigate"]
    J --> E
    I -->|No| K["Mark DELETED and retain tombstone per policy"]
```

Crucially, **the write fence** is raised before cleanup starts. Otherwise, any scan can miss records created after the scan passed.

### 6.3. Controlled Soft Delete and Retention

If the requirement is hiding the entity immediately while allowing recovery for 30 days:

1. Transition to `DELETING` or `DELETED_SOFT`.
2. Hide from normal queries and block new dependents.
3. Remove/hide projections serving no-longer-available data.
4. Keep source data within retention scope under restricted permissions.
5. Once the recovery window expires, launch controlled purging.
6. Handle backups/audits under separate data policies.

Never conflate "removed from UI" with "permanently erased from every copy".

## 7. Transactions and Engine-Specific Limits to Verify

### 7.1. MongoDB: Embedding, Referencing, and Multi-Document Transactions

In MongoDB, if child data is **embedded** inside a parent document, deleting the parent removes the embedded data in that document. However, embedding has size and update limits; it fails for unbounded lists like millions of tasks.

When dependents live in separate collections, MongoDB does not enforce foreign keys or cascade deletes on `workspaceId`. Applications must design transactions or workflows.

Node.js example using a transaction for **a small, bounded dataset**:

```javascript
async function deleteSmallWorkspace(client, workspaceId) {
  const db = client.db("collaboration");
  const session = client.startSession();

  try {
    await session.withTransaction(async () => {
      // Illustrative example: few dependents and new writes already fenced.
      await db.collection("memberships").deleteMany(
        { workspaceId },
        { session }
      );

      await db.collection("projects").deleteMany(
        { workspaceId },
        { session }
      );

      const result = await db.collection("workspaces").deleteOne(
        { _id: workspaceId },
        { session }
      );

      if (result.deletedCount !== 1) {
        throw new Error("WORKSPACE_NOT_FOUND_OR_CHANGED");
      }
    });
  } finally {
    await session.endSession();
  }
}
```

This **only illustrates a transaction boundary**. If tasks sit in another collection, handle them as well; if dependents are huge, long-running transactions exceed limits. Having `deleteMany` inside a transaction **does not by itself prove** another writer cannot insert a child after the delete query under all concurrency scenarios; enforce write-fencing/synchronization on the parent.

Things to check in MongoDB docs:

- Does your deployment and version support multi-document transactions appropriately?
- Driver write-conflict, snapshot, and retry semantics?
- Time limits and performance impact of large transactions?
- Does an index on `workspaceId` support `deleteMany` cleanly?
- Can change streams/TTL assist cleanup or only detect newly created data?

### 7.2. DynamoDB: Bounded Transactions and Key-Based Cleanup

DynamoDB offers conditional writes and `TransactWriteItems`, though transactions limit action count, payload size, scope, and conditions. Never design deleting millions of child items as a single transaction.

One concurrent-write protection pattern:

- Parent item stores `lifecycle` and `revision`.
- Every child-creation command **in the same transaction** updates the parent's `revision` conditioned on parent still `ACTIVE`, while `Put`ting the child with proper keys/conditions.
- Starting deletion updates **the same parent item** to `DELETING` conditionally.
- Because both flows write to the parent, DynamoDB transaction guarantees force conflict serialization.

Pseudocode:

```text
TRANSACTION createChild:
  UPDATE parent W42
    IF lifecycle == ACTIVE AND revision == expectedRevision
    SET revision = revision + 1

  PUT child (W42, T902)
    IF child key does not yet exist

TRANSACTION startDelete:
  UPDATE parent W42
    IF lifecycle == ACTIVE
    SET lifecycle = DELETING, deletionId = DEL-42
```

Do not put only a `ConditionCheck` on the parent and assume every race is solved without reviewing transaction conflict semantics; the pattern above intentionally makes both operations **write the same parent**. Child keys can start with the parent ID so workers can paginate via `Query`/indexes.

Notes:

- GSIs and replicas may have different consistency semantics than the primary read path; reconcile before using them as proof of "all deleted".
- Deleting many items involves many separate operations requiring idempotency and checkpoints.
- Global tables / cross-region replication have specific rules; never assume a single-region transaction guards concurrent writes across all regions.
- Plan request rates, capacity, throttling, and backoff into cleanup jobs.

### 7.3. Cassandra: Partition Keys and Dependents Across Multiple Read Paths

In Cassandra, data is typically modeled by query. One entity may be duplicated across:

```text
projects_by_workspace
tasks_by_project
activity_by_workspace_day
user_workspaces_by_user
```

Deleting a workspace does not automatically delete copies in the other tables. A `DELETE` on a specific row or partition affects only that target; `BATCH` is also not a cross-table/cross-partition ACID transaction with RDBMS semantics.

Design considerations:

- A path to discover **all dependent keys**; if tasks are only keyed by project, enumerate projects and then each task group.
- Scope of atomic updates or lightweight transactions (LWT) if used to transition parent state.
- Writer protocols preventing new copies in read tables once parent is `DELETING`.
- Impact of **tombstones**, compaction, and retention on scans/cleanup.
- Verification that denormalized tables are purged or hidden per consistency requirements.

A worker reading `ACTIVE` parent state before writing to another partition **has no automatic cross-partition atomicity**. Without suitable primitives, build explicit coordination and eventual cleanup.

### 7.4. Redis: Deleting Keys by Namespace Does Not Replace a Dependency Inventory

A Redis application may store keys:

```text
workspace:W42
workspace-members:W42
cache:workspace:W42
cache:task:T902
session:U7:abc
```

Deleting `workspace:W42` leaves the others intact. `SCAN MATCH workspace:*` can find keys by pattern, yet:

- Pattern matching filters key names rather than providing a full business index.
- `SCAN` can return duplicate keys, empty pages, and shifting results while keys mutate.
- Scanning in Redis Cluster requires understanding per-node/hash-slot scopes and client behavior.
- `KEYS` over large keyspaces can block/degrade the server.
- `DEL`/`UNLINK` does not delete external files or copies in other databases.

Namespace versioning or TTLs work well for caches, yet **never use TTLs or cache invalidation as proof that canonical business data is erased**.

### 7.5. Graph Databases: Deleting Adjacent Edges Differs From Deleting All Business Dependents

In Neo4j Cypher, you can run:

```cypher
MATCH (w:Workspace {workspaceId: $workspaceId})
DETACH DELETE w;
```

`DETACH DELETE` removes node `W` and relationships directly attached to `W`. It **does not** automatically delete all `Project`, `Task`, `User`, or off-system files, even if connected to `W` by edges. In graphs with shared objects, deleting connected nodes can cause severe data loss.

A proper workflow may need to:

1. Identify the subgraph genuinely owned by the workspace.
2. Distinguish linked-only nodes from nodes to preserve.
3. Traverse ownership edges in the agreed direction.
4. Delete in order or scoped transactions, bounded if the set is huge.
5. Detach edges to shared nodes and clean off-graph projections.
6. Verify no orphaned business structures remain.

Exact guarantees of Neo4j, JanusGraph, Neptune, or ArangoDB on node/edge deletion, indexes, and transactions must be checked per product.

## 8. Denormalized Data: Deleting Across Multiple Read Paths

NoSQL systems often duplicate data to cut joins and serve different screens.

For example, task `T901` has three representations:

```text
task-by-id:T901              -> task details
tasks-by-project:P11         -> project list view
tasks-by-assignee:U7         -> user's task list
```

Deleting only `task-by-id:T901` leaves both lists referencing T901. Removing only from the project list leaves it visible on the assignee screen. This is a **stale projection / dangling reference**.

### 8.1. Specify the Source of Truth and Projections

Design table:

| Structure | Role | Must Delete Simultaneously? | What If Deletion Lags? |
|---|---|---|---|
| `task-by-id` | Source of truth or primary record | Per main transaction/workflow | Task keeps existing |
| `tasks-by-project` | Read table by project | Yes, or hidden behind tombstone | Project list shows nonexistent ID |
| `tasks-by-assignee` | Read table by assignee | Yes, or eventual cleanup | User still sees deleted task |
| Search index | Search projection | Needs invalidation/reindex | Search results leak old task |
| Cache | Read-acceleration projection | Needs invalidation/TTL | API may return deleted content |

If all views cannot update in one transaction, read paths need **source-of-truth checks**, tombstone filters, idempotent event handling, or explicit lag SLAs. Deletion state must never leak sensitive info via secondary read paths.

### 8.2. Reverse Indexes Help Locate Dependents

If you must delete all tasks of a project while tasks are keyed only as `task:{taskId}` with no project index, cleanup may require scanning the entire keyspace or table.

A helpful design provides owner-based enumeration:

```text
project-tasks:P11 -> [T901, T902, T903]
```

or a table/partition keyed by `(projectId, taskId)`.

However, **a reverse index is itself data to maintain**. If creating a task succeeds while updating the secondary index fails, cleanup workers may miss the task. A reliable workflow needs transactions/outboxes, reconciliation, or an enumeration path guaranteeing required completeness.

### 8.3. Do Not Treat an Eventually Consistent Index as the Sole Source

If an index updates asynchronously, scanning the index and seeing "0 tasks" can still miss a recently created task not yet indexed. Declaring cleanup complete must rely on the source store and appropriate consistency levels, or an explicitly designed watermark/reconciliation process.

`Query`ing a GSI, `SCAN`ning a cluster, or reading a replica may not share the same semantics as reading the canonical source. Therefore, deletion completion checks must be explicitly defined rather than merely counting one API's output.

## 9. Designing a Recoverable Deletion Workflow

### 9.1. Deletion Manifest and Operation ID

For multi-step deletions, persist a coordination record:

```json
{
  "operationId": "DEL-W42-20261114",
  "workspaceId": "W42",
  "workspaceGeneration": 3,
  "state": "RUNNING",
  "startedAt": "2026-11-14T08:00:00Z",
  "steps": {
    "projects": "DONE",
    "tasks": "RUNNING",
    "memberships": "PENDING",
    "search": "PENDING",
    "files": "PENDING"
  },
  "lastCheckpoint": {
    "taskBucket": "2026-11",
    "continuationToken": null
  }
}
```

The manifest may live in a coordination store, requiring durable storage, version/conditional updates, and guards against two workers unsafely claiming the same job.

**The operation ID must stay stable across retries.** Generating a new ID on each retry can spawn multiple unsynchronized cleanup jobs for one request.

### 9.2. Coordinator Pseudocode

```text
function requestDeleteWorkspace(workspaceId, requestId):
    checkPermissionAndRetentionPolicy(workspaceId)

    result = conditionalTransition(
        parent = workspaceId,
        expectedState = ACTIVE,
        nextState = DELETING,
        operationId = stableOperationId(requestId)
    )

    if result == ALREADY_DELETING_WITH_SAME_OPERATION:
        return CURRENT_PROGRESS

    if result != APPLIED:
        return CONFLICT_OR_NOT_FOUND

    enqueueDeletionJob(operationId)
    return ACCEPTED


function executeDeletionJob(operationId):
    manifest = loadManifest(operationId)
    assertParentIsNotWritable(manifest.workspaceId)

    for category in deletionPlan:
        while hasMoreOwnedRecords(category, manifest):
            page = enumerateNextPage(category, manifest)

            for record in page:
                deleteIdempotently(record, operationId)

            saveCheckpointIfValid(category, page, operationId)

        markStepDone(category, operationId)

    cleanupExternalProjectionsAndFiles(operationId)
    verifyDeletionPostconditions(operationId)
    markParentDeletedAndOperationComplete(operationId)
```

This is pseudocode. A production system must determine:

- Do cursor/continuation tokens remain valid across long durations?
- Are any writers started before the state change still uncommitted?
- Can multiple workers process overlaps, and how are operations idempotent?
- Do off-DB file deletion failures retry safely?
- If cleanup of one category discovers additional children or stale projections, how are they handled?
- Which postconditions prove completion under business rules?

### 9.3. Do Not Treat a Cursor as a Snapshot Guarantee Unless Promised by the API

In some engines, scans can return duplicates, miss records modified mid-scan, or behave unpredictably under concurrent deletes. Scanning while deleting constantly alters ordering and state.

Designs can:

- Snapshot a stable ID list before deleting if the set is small and a reliable snapshot/manifest exists.
- Partition by deterministic buckets/partitions and process groups with clear checkpoints.
- Loop remaining-item queries until empty, **paired with write fences** and strong-enough read semantics.
- Use event logs/watermarks to identify writes accepted before the write gate closed.
- Schedule a follow-up reconciliation cleanup job after a delay.

Without blocking new writes, looping "until count == 0" can still lose to a write arriving right afterward.

### 9.4. Idempotent Deletion

An idempotent delete must be safe to re-run:

```text
deleteTask("T901", operationId="DEL-W42-20261114")
deleteTask("T901", operationId="DEL-W42-20261114")
```

The second call must not delete newly created data from ID reuse, trigger duplicate side effects, or turn "not found" into an infinite error loop once validly deleted.

Combine:

- Stable child IDs with generation/owner IDs.
- Conditional deletes checking owner/generation where supported.
- A deletion ledger tracking completed operations.
- External object versions/ETags to avoid deleting newer objects.
- Bounded retries, backoff, and dead-letter queues for investigation.

**Key-level delete idempotency** does not make an entire workflow idempotent if it also sends emails, emits events, or deletes files.

## 10. Preventing Races With Late Jobs and Events

Suppose the system has a `TaskCreated` event queue. A message was emitted before workspace W42 moved to `DELETING`, yet a consumer processes it afterward.

```mermaid
sequenceDiagram
    participant API as Task creation API
    participant Q as Event queue
    participant D as Deletion coordinator
    participant C as Consumer
    participant DB as Database

    API->>Q: TaskCreated(W42, T902)
    D->>DB: ACTIVE → DELETING
    D->>DB: Cleanup old tasks
    Q->>C: Deliver late TaskCreated
    C->>DB: Attempt to create T902
    DB-->>C: Reject if parent is no longer ACTIVE
```

The consumer must verify **current state using a trustworthy write protocol**, never trusting "the message was emitted before deletion so it must be valid". If historical processing is required for audit logs, record an audit entry or intentionally discard without silently recreating deleted children.

### 10.1. Shared Resources and Duplicate Events

A file `F17` may be used by tasks in both W42 and W99. If W42 cleanup deletes F17 based on a single reference, W99 loses data.

Track **ownership** and reference counts or an association table. Reference counting is an option, though counters themselves require atomic updates and error handling. In object storage, manage files as independent resources deleted only after proving zero valid owners remain.

### 10.2. Time-Bucketed Data and Event Timestamps

If data is time-bucketed:

```text
activities:W42:2026-09
activities:W42:2026-10
activities:W42:2026-11
```

a worker can enumerate known buckets and purge them. Yet a late event with last month's `eventTime` could write into an old bucket after the worker already cleared it. Event ingestion protocols must likewise reject writes when W42 is no longer `ACTIVE`, or enforce explicit late-arrival handling.

Time bucketing helps organize cleanup, **it does not solve concurrency on its own**.

## 11. Deleting Files, Search Indexes, Caches, and Analytics Data

### 11.1. Files in Object Storage

A document database may store only:

```json
{
  "attachmentId": "A77",
  "workspaceId": "W42",
  "objectKey": "workspaces/W42/files/A77.bin"
}
```

Deleting document `A77` does not delete physical object `A77.bin`. Deleting the object first and rolling back the DB transaction leaves metadata pointing to a missing file.

A clean workflow:

1. Mark attachment `DELETING`.
2. Block creating new versions under the same identity, or target specific object versions/generations.
3. Delete the object via an idempotent API or explicit object version.
4. Record the result and delete metadata per protocol.
5. Retry/reconcile lingering objects or metadata.

With bucket versioning, lifecycle rules, and replication, a delete call may only place a delete marker rather than purging all versions; inspect your object store's exact specification. Never claim "object delete succeeded" means absolute erasure across all versions, replicas, backups, and logs.

### 11.2. Search Indexes

Search indexes can lag behind the source database. If a workspace is `DELETING` while search results still appear, users may reach content no longer allowed to be served.

Mitigations:

- Emit `WorkspaceDeleting` events to delete/hide search documents.
- Block serving sensitive data via parent/source-of-truth checks at the API layer.
- Use versions/generations so late `Indexed` events never restore deleted documents.
- Monitor consumer lag, retries, and search-index reconciliation.

Never use a search index as proof that a workspace has been completely cleaned up.

### 11.3. Caches

Caches may hold:

```text
cache:workspace:W42
cache:workspace-list:U7
cache:project:P11
```

Deleting keys individually, TTLs, or namespace versioning reduces stale data, yet a request started before deletion can **populate stale cache entries** right after invalidation.

Solutions include checking generation/version, refusing to cache deleted state, or advancing the active namespace so stale writers can no longer write readable entries. Design cache invalidation alongside concurrency rather than firing a lone `DEL`.

### 11.4. Analytics and Backups

Analytics stores usually sync asynchronously with distinct retention rules. A workspace deleted from the primary database can still linger in warehouses, data lakes, logs, or backups.

Determine:

- Which analytics tables are anonymized aggregates vs. personal-data copies?
- Are tombstones/delete events available for pipelines to purge or mask on demand?
- How long are backups/snapshots retained, and how are deletion requests handled?
- Is there compliance evidence covering the full policy scope?

Legal and retention rules depend on organization and jurisdiction. Never treat an operational table's TTL as an absolute data-erasure guarantee.

## 12. Correctness With Transactions: Do Not Misjudge Scope

Some engines provide multi-record transactions. Even then, "using a transaction" suffices only when three conditions hold together:

1. **All changes requiring atomicity** fit inside the supported transaction boundary.
2. **Isolation/locking** protects the invariant forbidding new children during deletion.
3. **All writers follow the protocol** with no bypass path ignoring parent status.

Suppose transaction T1 only reads `ACTIVE` workspace and deletes existing tasks. Transaction T2 only reads `ACTIVE` workspace and creates a new task in a separate document. Under certain isolation models, if neither writes the same item or holds predicate locks, both can commit despite breaking business invariants.

One way to force contention is having every child creation and parent `DELETING` transition **conditionally write** to the parent or a guard record. Implement this using the engine's actual transaction/isolation semantics rather than naive `GET` and `PUT` sequences.

### 12.1. When Should You Use a Small Transaction?

Transactions make sense when dependents are few and invariants fit within transaction limits:

```text
Delete membership M7
Remove W42 from U7 membership list
Update W42 memberCount
Commit as one unit
```

If all items fall within supported transaction scope, no partial counts or stale lists leak on failure.

### 12.2. When Must You Use a Saga / Workflow?

If deleting a workspace involves millions of tasks, hundreds of thousands of files, and copies across three services, a single DB transaction cannot cover everything. Use a multi-step workflow with:

- Write fence before cleanup.
- Operation ID, state, and checkpoints.
- Idempotent steps.
- Bounded retries and backoff.
- Compensation or recovery paths where business rules allow.
- Reconciliation and verification before reporting completion.

This is **eventual cleanup** engineered under an explicit contract—not an illusion that all data disappears atomically at one instant.

## 13. Estimating Cost and Throttling Bulk Deletion Load

Suppose workspace W42 contains:

| Dependent Type | Illustrative Count |
|---|---:|
| Projects | 500 |
| Tasks | 3,000,000 |
| Memberships | 20,000 |
| Attachments | 200,000 |
| Search documents | 3,500,000 |
| Activity buckets | 60 |

At 500 tasks per batch, the 3 million tasks alone require at least:

\[
3{,}000{,}000 / 500 = 6{,}000\ \text{batches}
\]

That excludes ID discovery, index updates, replication, status checks, network retries, or external file cleanup. If multiple workspaces delete simultaneously, cleanup competes with active users.

### 13.1. Throttling Load

Define limits for:

- Concurrent batches per workspace/tenant.
- Items or bytes deleted per second.
- Retry/backoff on throttling or timeouts.
- CPU/I/O or read/write capacity allocated to cleanup.
- Priority scheduling windows and pause controls.
- Dead-letter queues or `DELETE_FAILED` transitions after retry exhaustion.
- Maximum step and total workflow durations per SLA.

A deletion job running "as fast as possible" can degrade normal traffic, especially when deletes generate tombstones/compaction or heavy search/index traffic.

### 13.2. Do Not Equate "Sent DELETE" With "Reclaimed Disk Space"

Storage engines use tombstones, LSM compaction, snapshots/versioning, replication, or garbage collection. Physical storage may shrink only after subsequent background cycles.

Separate progress metrics into:

1. Records/items logically marked or soft-deleted.
2. Deletes acknowledged by the database.
3. Projections/files processed.
4. Remaining orphans detected.
5. Remaining physical storage and retention/backup status.

Never let one metric substitute for all goals.

## 14. Preventing Orphans at Model Design Time

Safe deletion starts **before any delete request arrives**.

### 14.1. Every Child Record Should Have a Clear Owner

Task example:

```json
{
  "taskId": "T901",
  "workspaceId": "W42",
  "workspaceGeneration": 3,
  "projectId": "P11",
  "assigneeId": "U7",
  "status": "OPEN"
}
```

`workspaceId` and `projectId` show ownership scope. `assigneeId` is strictly a reference to a shared user—never implying the user should be deleted with the task.

Without explicit owner/generation fields, cleanup must guess from key names or links, easily missing records or over-deleting.

### 14.2. Provide a Complete Enumeration Path by Owner

If tasks are keyed only by `taskId` with no way to find all tasks of W42, workspace deletion forces an expensive full scan.

Plan upfront for:

- Collection index on `workspaceId`.
- Partition or composite key containing `workspaceId`.
- Reverse list/index of task IDs.
- Manifests by time bucket or project.
- Event logs enabling rebuild of dependent inventories.

Ensure enumeration paths meet **completeness guarantees**. An eventually consistent secondary index may omit newly created children during event lag.

### 14.3. Separate Ownership Boundaries From Sharing

In graphs or document references, two workspaces can link to the same user, template, or media object. Deleting W42 removes only **the association** or W42's grant; shared resources stay intact.

Never traverse all connected edges and delete every reachable node: traversal will cross into entities not owned by the workspace.

### 14.4. Use Stable IDs, Generations, and Versioned Events

Unique identifiers reduce the risk of retries deleting newly created records. Generations/epochs are especially valuable if entities can be restored or names reused.

Events can include:

```json
{
  "eventId": "EV-992",
  "eventType": "TaskCreated",
  "workspaceId": "W42",
  "workspaceGeneration": 3,
  "taskId": "T902"
}
```

Consumers receiving an event for an old generation after the workspace moved to a newer generation must ignore, audit, or handle it per policy rather than re-inserting stale data.

## 15. Reconciliation: Finding and Repairing Orphaned Data

Never assume only formal deletions cause bad state. Failed imports, legacy bugs, crashed jobs, or lagging external syncs can all leave orphans.

### 15.1. Define Orphan Detectors Against the Source of Truth

Example:

```text
for each task in boundedBatch:
    parent = readWorkspace(task.workspaceId)

    if parent == NOT_FOUND:
        classifyOrphan(task)

    else if parent.lifecycle in [DELETING, DELETED]:
        classifyPendingCleanup(task)

    else if task.workspaceGeneration != parent.generation:
        classifyStaleGeneration(task)
```

This illustrates logic only. Detectors must distinguish:

- **Genuinely deleted parent** vs. parent temporarily unreadable due to network/permission error.
- **Data requiring deletion** vs. permitted audit records.
- **Lagging projections** vs. broken canonical business records.
- **Data inside an active deletion workflow** vs. unexpected lingering orphans.

A transient read error must never become an automatic trigger to delete child data.

### 15.2. Orphan Repair Workflow

1. Detect and log violation type, ID, owner, and verification source.
2. Check retention, permissions, and active operation state.
3. If a valid deletion workflow is running, hand off to it.
4. For true parentless records, choose delete, reattach, quarantine, or archive per policy.
5. Audit the repair decision and operation ID.
6. Retry idempotently and verify outcomes.
7. If the same orphan class recurs, fix the write path producing it rather than endlessly sweeping up.

### 15.3. Measuring Orphan Rates

Suggested metrics:

| Metric | Meaning |
|---|---|
| `orphan_records_detected` | Records lacking a valid owner in sample/scan |
| `stale_projection_count` | Indexes/caches/lists referencing deleted data |
| `deletion_jobs_running` | Active cleanup jobs |
| `deletion_jobs_failed` | Stalled jobs needing attention |
| `deletion_oldest_age` | Longest wait/age among pending deletion jobs |
| `deletion_steps_retried` | Workflow error or throttling rate |
| `external_objects_pending` | Off-DB files/resources awaiting deletion |
| `late_write_rejected` | Stale requests/events blocked by parent state |
| `reconciliation_repairs` | Applied repairs |

Never report "0 orphans" if the detector scanned only a tiny sample or an eventually consistent index; document measurement scope and coverage.

## 16. Testing Concurrency, Failures, and Recovery

A sequential unit test deleting parent then child is insufficient. Critical bugs strike at interleavings and system boundaries.

### 16.1. Scenarios to Cover

| Scenario | Expected Outcome |
|---|---|
| Two concurrent delete requests for W42 | One active operation or both track the same operation, no conflicting runs |
| Concurrent `createTask` and `startDelete` | Zero new tasks commit once the write fence takes effect |
| Late `TaskCreated` event | Does not recreate task under a `DELETING` parent |
| Worker crashes after deleting 70% of tasks | Resumes cleanly; no wrong deletes or lost checkpoints |
| Task-delete API succeeds, ACK lost | Retry produces no bad side effects |
| Search index lags several minutes | API never leaks deleted workspace via stale results |
| File shared with another workspace | Deleting W42 leaves files needed by W99 intact |
| Scan batch returns duplicate/empty pages | Worker neither exits prematurely nor misprocesses |
| Child created before delete, index updates late | Reconciliation still detects and cleans properly |
| Workspace ID reused | Old deletion job must not touch new generation |
| Parent delete succeeds, file cleanup fails | Job tracks failure state and retries per policy |
| Restore requested mid-cleanup | Clear policy: reject, controlled rollback, or new generation |

### 16.2. Fault-Injection Testing at Every Commit Point

Stop the worker after each step:

```text
[1] Transition ACTIVE → DELETING
[2] Persist operation manifest
[3] Delete one batch of tasks
[4] Update checkpoint
[5] Delete memberships
[6] Emit search-index removal events
[7] Delete external files
[8] Mark DELETED
```

After each stop, restart and verify:

- Zero new child records created.
- Zero shared resources deleted.
- Already completed steps cause no harm when re-executed.
- Remaining incomplete steps are detected.
- Completion is never reported before postconditions are verified.

**Note:** these are practice test scenarios, not test results from a specific system.

## 17. End-to-End Example: Deleting a Workspace With Millions of Tasks

### 17.1. Business Requirements

- W42 has 3 million tasks, 500 projects, and 20,000 memberships.
- Deleting the workspace must **hide it from users immediately** upon accepting the request.
- During deletion, no new projects/tasks/memberships may be created for W42.
- User accounts linked to W42 must remain intact.
- Private W42 files are cleaned per policy; shared files remain.
- Search indexes and caches must stop exposing W42 info.
- If cleanup takes hours, APIs must expose in-progress status.
- Transient failures retry safely, with postcondition proof.

### 17.2. Proposed Design

**Step A — Close the write gate:** transition W42 from `ACTIVE` to `DELETING` via a conditional update. All dependent create/edit paths use a write protocol checking state under proper concurrency guarantees.

**Step B — Accept request:** return `202 Accepted` and the operation ID if asynchronous. Returning success here means **deletion is accepted**, not that purging is finished.

**Step C — Clean up owned records:** process projects/tasks/memberships by index or partition; each batch is idempotent with checkpoints and backoff.

**Step D — Clean projections and external resources:** remove from `user-workspaces`, search indexes, caches, and owned files using outboxes/events or verifiable retryable workflows.

**Step E — Reconcile:** confirm zero required-delete children remain in supported sources, zero invalid projections remain visible, and external resources match policy.

**Step F — Finalize:** set `DELETED`, retain tombstones/ledgers blocking late writes and stale jobs, and continue retention/purge steps if applicable.

### 17.3. Possible API Contract

```json
{
  "operationId": "DEL-W42-20261114",
  "workspaceId": "W42",
  "status": "DELETING",
  "acceptedAt": "2026-11-14T08:00:00Z",
  "message": "Deletion request accepted; dependent data is being processed."
}
```

Later:

```json
{
  "operationId": "DEL-W42-20261114",
  "workspaceId": "W42",
  "status": "DELETED",
  "completedAt": "2026-11-14T09:45:00Z",
  "scope": "operational-data-cleanup"
}
```

This is an **illustrative response**, not a claim that all backups, audits, or snapshots are permanently wiped. If the system reports "purge complete", define and verify that purge scope separately.

## 18. Practice Exercises

### Exercise 1 — Identify Ownership

An e-learning app has:

```text
Course C1
  - Lessons L1, L2
  - Enrollments of Students S1, S2
  - Students S1, S2
  - Video V7 used by Courses C1 and C2
  - CourseSearchDocument C1
```

**Question:** when deleting C1, which objects should be deleted, unlinked, retained, or handled under retention?

**Hint:** lessons/enrollments owned by C1 usually need deletion or archiving; students are shared entities to preserve; video V7 must not be deleted while C2 uses it; the search document must be removed; historical/certificate records need separate policies.

### Exercise 2 — Spot the Race

Code:

```text
if GET(workspace:W42).status == "ACTIVE":
    INSERT task:T902 {workspaceId:"W42"}
```

Meanwhile, a deletion worker sets W42 to `DELETING` and deletes old tasks.

**Question:** what can go wrong? How do you fix it?

**Hint:** the task-creation request can read `ACTIVE` before the worker flips state yet commit `INSERT` afterward. You need a transaction/conditional update of sufficient scope making create-child and start-delete contend on a guard record, or guaranteed serialization.

### Exercise 3 — Cursors and Lagging Indexes

A worker uses a GSI on `workspaceId` to iterate tasks. The GSI syncs asynchronously. The worker scans to the end and reports completion.

**Question:** why does that result fail to prove zero orphaned tasks remain?

**Hint:** a new task accepted right before the write gate closed may not yet appear in the GSI. You need write-fencing protocols, proper read/verification mechanisms, and watermarks/manifests/reconciliation per engine guarantees.

### Exercise 4 — Deleting Shared Files

Object `media/F17` is referenced by three tasks: two in W42 and one in W99.

**Question:** can F17 be physically deleted during W42 cleanup? What design prevents losing W99's file?

**Hint:** no, while W99 holds a valid reference. Maintain an ownership/reference registry or lifecycle rules; update references with concurrency protection and delete objects only after verifying zero valid owners remain.

### Exercise 5 — When to Use Transactions?

Case A: a small group with three memberships and one metadata record, all within a database-supported transaction scope.

Case B: a tenant with 10 million events, 500,000 object-storage files, search projections, and analytics replicas.

**Question:** which deletion strategy fits each case?

**Hint:** Case A can use a small transaction if invariants and engine scope align. Case B needs a state machine, write fences, batched cleanup, checkpoints, idempotency, reconciliation, and external-system policies.

### Exercise 6 — Delete and Restore

Workspace W42 moved to `DELETING` and deleted 40% of its tasks; the user requests immediate restoration.

**Question:** is simply flipping state back to `ACTIVE` safe?

**Hint:** no, because dependent data is already partially deleted. You need snapshot/backup restoration policies, verified rebuild workflows, or rejecting restores past a cutoff point. You can create a new generation after draining old jobs, ensuring old deletion jobs cannot touch new data.

## 19. Design Questions to Answer Before Implementation

1. **Ownership scope:** which data is owned exclusively, versus merely referenced or shared?
2. **Invariants:** after deletion, which conditions must hold, and when can success be reported?
3. **Enumeration paths:** is there a complete way to list all children by owner?
4. **Write paths:** which services/jobs/consumers can create children?
5. **Write fences:** does `DELETING` block concurrent writes using a DB-guaranteed mechanism?
6. **Transactions:** which parts delete atomically vs. require async workflows?
7. **IDs and generations:** could an old job mistakenly delete new data?
8. **Retries:** are operations idempotent with a unique operation record?
9. **Cursors/snapshots:** which APIs support resuming, scanning, and proving completeness?
10. **External systems:** how are search, caches, object storage, analytics, and brokers handled?
11. **Retention:** what policies govern audits, backups, and snapshots?
12. **Monitoring:** can you spot stuck jobs, remaining orphans, and production load impact?
13. **Recovery:** if cleanup fails midway or a user requests restoration, is policy clear?
14. **Product docs:** which version documents transaction, consistency, TTL, cascade, scan, and delete guarantees?

No single choice of "delete parent first" or "delete children first" replaces answering these questions.

## 20. Product-Specific References

When applying to real systems, consult official documentation for **your exact version, driver, and topology**:

- [MongoDB Manual](https://www.mongodb.com/docs/manual/) — schema design, embedding/references, transactions, delete operations, indexes, and TTLs.
- [Amazon DynamoDB Developer Guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html) — transactions, conditional writes, `Query`, GSIs, batch operations, TTLs, and consistency.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — partitioned data modeling, `DELETE`, tombstones, batches, LWTs, and compaction.
- [Redis Documentation](https://redis.io/docs/latest/) — key deletion, `SCAN`, expiration, and cluster key distribution.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/) — `DELETE`/`DETACH DELETE`, transactions, and graph constraints.
- [Amazon S3 User Guide](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html) — object deletion, versioning, and lifecycle policies.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — event delivery and consumer behavior when syncing off-DB cleanup.

A document store, key–value store, wide-column store, or graph database may support many of these mechanisms while differing in **atomic scope, isolation, or cascade capabilities**. Never infer concrete guarantees from a NoSQL family name.

## 21. Conclusion

**Deleting an entity with many dependents is an invariant-preservation problem spanning many read paths and write paths.** Orphaned data is not merely a parentless child record: it includes dangling references, stale projections, uncleaned files, and late events resurrecting deleted data.

Sound design starts from **data ownership**, chooses per-dependent deletion policies, raises **write fences** before cleanup, and picks transactions or multi-step workflows matched to real scale. Every step needs stable IDs, idempotency, checkpoints, retries, rate limits, and reconciliation.

The decisive question is not simply "did we call `DELETE` on the parent record?", but rather **"after concurrent requests, network faults, retried jobs, and late-arriving data, do any invalid dependent records or policy-violating copies remain served?"** Only when you answer that with concrete mechanisms and evidence does your system truly prevent orphaned data.
