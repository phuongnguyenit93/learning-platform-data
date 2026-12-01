# Bidirectional Synchronization, Data Deletion, and Preventing Accidental Resurrection of Stale Copies

A note-taking app stores data on a **NoSQL server** and across multiple phones and laptops. Users can edit while offline, and devices perform **bidirectional synchronization**: pushing local changes to the server and pulling server changes back to the device.

Suppose phone A deletes note **note-42** at 09:00. Laptop B has been offline since yesterday and still holds the old content. A week later, B reconnects and uploads `note-42` to the server. If the server simply checks "which records exist" and copies data from B, **the deleted note reappears**. This is a **resurrection** or **zombie record** bug: stale data is mistaken for a valid new creation or update.

You cannot solve this properly by "waiting longer to sync" or "having both sides send all their records to each other." When a record **no longer exists**, the system must distinguish at least two cases:

- The record **never existed at the reader** and may need to be created from another replica.
- The record **was intentionally deleted**, so stale copies **must not restore it** without an explicit, authorized recreation action.

This distinction is typically captured via **tombstones (deletion markers), versions/causality, operation IDs, changelogs, and merge rules**. There is also a harder operational question: how long can tombstones be retained when a client can stay offline for a very long time, or when a database is restored from an old backup?

This lesson belongs to the **Conflict and Synchronization** chapter of the **NoSQL Databases** module. We will design bidirectional sync protocols, trace timelines that cause resurrection, resolve concurrent delete–update races, examine version vectors, anti-entropy, change-feed checkpoints, retention, and safe garbage collection—illustrated across CouchDB, MongoDB, Cassandra, DynamoDB, Redis, and offline-first systems. The final sections cover operational runbooks, fault testing, and practice exercises.

## 1. What Is Bidirectional Synchronization Really?

**Bidirectional synchronization** means both sides can simultaneously act as **change producers** and **change consumers**.

Example:

~~~text
Phone A   --push updates-->  Server
Phone A   <--pull updates--  Server

Laptop B  --push updates-->  Server
Laptop B  <--pull updates--  Server
~~~

Applications expect all parties to eventually converge to a valid state once networking stabilizes and sync completes. Yet **convergence** differs from **business correctness**: every device agreeing on a record that was supposed to stay deleted is still an erroneous converged state.

Bidirectional sync must answer:

1. By **which ID** is a data object identified?
2. What **version, operation ID, and actor identity** does each change carry?
3. How do we tell whether copy A is newer than copy B, or whether they are **concurrent**?
4. In what data form is a **DELETE** transmitted?
5. When a DELETE and an UPDATE happen concurrently, which wins?
6. How do we avoid **applying the same change twice** across pushes, pulls, and retries?
7. Does a device offline for too long sync incrementally or require a **full resync**?
8. When can tombstones be pruned without enabling stale data resurrection?

A sound synchronization system answers every one of these explicitly; the label "eventual consistency" does not replace a design.

## 2. Do Replication, Caches, and Offline Synchronization Differ?

| Mechanism | Where Writes Originate | Key Characteristic |
|---|---|---|
| **Leader–follower replication** | Usually one leader per scope | Followers learn changes via database protocol |
| **Multi-leader replication** | Multiple leaders/regions accept writes | Must detect or resolve concurrent writes |
| **Leaderless replication** | Multiple replicas/coordinators accept writes per policy | Version conflicts, read repair, anti-entropy |
| **Client–server offline sync** | Both devices and server can mutate | Devices can vanish for long periods and return with stale data |
| **Cache invalidation** | Authoritative data store; cache holds ephemeral copies | DELETE must prevent cache from serving stale values |
| **Read model / materialized view** | Source emits events; view is derived | Deletions must propagate as changes, not just omitted events |

Systems often combine these: a MongoDB replica set guards the source database, mobile apps sync through a dedicated API, and Redis holds caches. A record "absent" in MongoDB vs. still present in cache are two separate layers requiring coordination.

**Having database replication between nodes does not automatically give your application proper offline conflict semantics.** Row-level, event-level, and CRDT-level synchronization carry distinct contracts.

## 3. Bidirectional Sync Architecture Overview

~~~mermaid
flowchart LR
    A["Device A\nLocal store + outbox"] <-->|"Push/Pull"| G["Sync API"]
    B["Device B\nLocal store + outbox"] <-->|"Push/Pull"| G
    G --> S["Authoritative NoSQL state"]
    G --> C["Change log / tombstones"]
    C --> G
    S --> C
~~~

In a typical **server-authoritative** design:

- Devices maintain a **working copy** for offline use.
- Local mutations are recorded in an **outbox** with an `operationId`.
- When online, devices **push** unacknowledged operations.
- The server checks permissions, versions, and conflict rules before accepting.
- The server persists the change to the source store and **change log** reliably.
- Devices **pull** changes starting from a checkpoint and apply them to their local store.

Some systems are **peer-to-peer** or pure multi-master with no central server arbitrating every conflict. Those require convergent merge protocols such as version vectors or CRDTs. Yet regardless of architecture, **DELETE still needs an explicit representation and retention rules**.

## 4. A Timeline That Causes Resurrection Even Without an Obvious Code Bug

~~~text
Day 01, 08:00
  Server: note-42 = "Plan A", version 5
  Device A: version 5
  Device B: version 5

Day 01, 09:00
  A sends DELETE note-42.
  Server physically deletes record and returns OK.
  A no longer has note-42.

Day 08, 10:00
  B comes online after 7 days.
  B pushes all local notes.
  B sends note-42 = "Plan A", version 5.

Server sees:
  note-42 does not exist.

Server creates new:
  note-42 = "Plan A".
~~~

In this scenario:

- The initial DELETE succeeded completely.
- No network bug forced duplicate delivery.
- The flaw lies in **the merge rule "missing = never existed."**

To prevent this, the server needs evidence that **note-42 previously existed and was deleted**, while distinguishing **a stale version 5 copy** from an **intentional new creation** after deletion.

## 5. DELETE Is an Event, Not Just Empty Space

For a live record:

~~~json
{
  "id": "note-42",
  "content": "Plan A",
  "revision": 5,
  "deleted": false
}
~~~

A DELETE can be represented as a **tombstone**:

~~~json
{
  "id": "note-42",
  "revision": 6,
  "deleted": true,
  "deletedAt": "2026-11-14T09:00:00Z",
  "deleteOperationId": "delete-note-42-e91"
}
~~~

The tombstone remains a **state carrying identity and version**. When B submits version 5, the server responds that **revision 6 is a newer deletion** instead of recreating the record.

Related terms:

- **Soft delete:** flags a record as hidden from default views while potentially retaining its content.
- **Tombstone:** metadata representing deletion in a replication or merge protocol.
- **Hard delete / physical purge:** removes bytes or objects from a specific storage scope.
- **Logical deletion:** no longer treated as a live record in the API.
- **Deletion propagation:** spreading deletion effects to replicas, caches, and downstream systems.
- **Garbage collection:** purging tombstones once safe under policy.

**Soft deletes and tombstones are not always synonymous.** A soft-deleted record often keeps the full payload; a tombstone may retain only the ID, version, and minimal metadata.

## 6. Missing Records Cannot Substitute for Delete Markers

Suppose a system transfers only **snapshots of live records**:

~~~text
Snapshot A: [note-1, note-2]
Snapshot B: [note-1, note-2, note-42]
~~~

Nothing in snapshot A proves whether `note-42`:

- Was deleted.
- Never belonged to A's sync scope.
- Was hidden by permissions or filters.
- Was missed due to pagination.
- Was temporarily omitted due to a query failure.

**Union-style synchronization** brings `note-42` back. **Intersection-style synchronization** can accidentally delete valid records not yet loaded on one side.

Therefore, a reliable protocol requires **change events**, **tombstones**, **versioned snapshots**, or a reconciliation protocol capable of interpreting absence unambiguously.

## 7. Object Identity Must Remain Stable Across Deletion and Recreation

Example:

~~~text
noteId = note-42
~~~

If `note-42` is deleted at revision 6, a stale client might submit:

~~~text
UPSERT noteId=note-42, revision=5
~~~

The server must treat this as a **stale update**, not a valid `CREATE` just because no live row remains.

If a user intentionally creates a new note after deletion, define an explicit contract:

**Approach 1 — New ID:**

~~~text
Old: note-42 (deleted)
New: note-99
~~~

**Approach 2 — Same logical ID with a new generation:**

~~~text
(noteId=note-42, generation=1) DELETED
(noteId=note-42, generation=2) LIVE
~~~

Generations must be issued and checked by the authority so stale clients cannot bump generations themselves and unintentionally resurrect content. This is especially vital when IDs derive from filenames, usernames, paths, or reusable entity keys.

## 8. Three Version Relationships to Distinguish

When comparing two updates for the same object, determine:

1. **A causally precedes B (`A → B`):** B observed A's effect.
2. **B causally precedes A:** A observed B's effect.
3. **A and B are concurrent:** neither side observed the other's change prior to writing.

Example:

~~~text
Server note v5
  |
  +--- A DELETEs note, based on v5
  |
  +--- B UPDATEs content, also based on v5
~~~

A's DELETE and B's UPDATE are **concurrent**; you cannot rely on arbitrary client-assigned "v6" numbers to assert which happened causally later.

Thus, rules for **a stale update arriving after a delete** and rules for **a delete concurrent with an update** are two distinct problems.

## 9. Monotonic Versions at an Authoritative Source

In a system where the **server is the authority** per record, the server can issue **increasing revisions**:

~~~text
revision 10: CREATE
revision 11: UPDATE
revision 12: DELETE
~~~

A client pushing an update supplies:

~~~json
{
  "id": "note-42",
  "baseRevision": 10,
  "operationId": "edit-abc",
  "type": "UPDATE",
  "content": "Plan B"
}
~~~

The server currently holds tombstone revision 12. Predicate:

~~~text
IF currentRevision == baseRevision
THEN apply mutation and issue next revision
ELSE return CONFLICT / STALE_BASE
~~~

Because `12 != 10`, the stale write is blocked.

**The revision check must execute atomically with the mutation.** If the application executes a separate `GET` revision followed by an unconditional `UPDATE`, another change can slip in between.

## 10. Version Vectors for Representing Causality

In a **multi-writer** system, scalar revisions incremented independently by devices collide:

~~~text
Server v5
A offline -> edit A v6
B offline -> edit B v6
~~~

Two `v6`s do not prove which copy is newer. An illustrative **version vector**:

~~~text
Base:
  {A:2, B:4}

A deletes after observing Base:
  {A:3, B:4}

B edits independently from Base:
  {A:2, B:5}
~~~

The two new vectors are **concurrent** because neither is component-wise greater than or equal to the other.

If a version:

~~~text
{A:3, B:5}
~~~

is constructed after observing both branches per a sound version-vector protocol, it represents a state aware of both changes.

**Vector clocks / version vectors detect causality or concurrency**, yet **do not decide** whether the delete or the edit wins. That decision belongs to the data's **conflict policy**.

## 11. Wall Clocks and Last-Write-Wins Easily Cause Wrongful Resurrection

A common strategy:

~~~text
newer timestamp wins
~~~

Example:

~~~text
09:00 actual: A DELETEs note-42, device A timestamp = 09:00.
09:05 actual: B comes online with old copy v5.
              B's clock is skewed fast to 11:00.
              B UPSERTs note-42, timestamp = 11:00.
~~~

If the system takes the **largest timestamp** without checking causality or deletion, the stale copy "wins" and `note-42` resurrects.

Even with well-synchronized clocks, **arriving later** does not mean **the edit intent occurred after the delete**: B could simply be flushing an offline queue from yesterday.

Last-write-wins (LWW) can fit fields like UI themes where losing edits is tolerable. For deletions, privacy, or business relationships, explicitly specify:

- "Last" according to **which timestamp**?
- Does `DELETE` take precedence?
- Is a stale update accepted or rejected?
- Are client clocks trusted?
- Is there an intentional recreation mechanism?

**Stamping a fresh `updatedAt` when uploading stale data** is one of the easiest ways to mistake deleted data for a brand-new record.

## 12. Delete-Wins, Update-Wins, and Manual Conflicts

When `DELETE` and `UPDATE` are **concurrent**, no single policy fits every domain.

| Policy | Outcome When Delete and Update Are Concurrent | Suitable When |
|---|---|---|
| **Delete-wins / remove-wins** | Object remains deleted | Privacy-sensitive data; users expect deletions to dominate |
| **Update-wins / add-wins** | Edited version survives under defined rules | Collaborative data prioritizing avoiding lost edits |
| **Manual conflict** | Retain conflict metadata; prompt user | High-value documents where neither action should vanish silently |
| **Owner-based** | Designated owner/role decides | Data with clear ownership hierarchy |
| **Field-level merge** | Some fields merge; deletion handled separately | Schemas with independent field semantics |

A personal notes app might pick **delete-wins**. A collaborative editor might notify: "You edited a document that was just deleted; restore as a new copy or discard your edits?"

**Never resurrect silently** merely to avoid losing edits. If users choose to restore, model it as a fresh action with explicit identity/generation, authorization, and auditing.

## 13. Delete Has Multiple Business Meanings

Actions sharing a "Delete" button can mean very different things:

1. **Hide for me:** hides from one user's view; the object stays live.
2. **Remove relationship:** removes a user–object link without deleting the shared object.
3. **Archive:** changes status so it is hidden by default.
4. **Delete shared object:** deletes the object for all collaborators.
5. **Erase personal data:** scrubs copies and derived stores per policy.
6. **Revoke access:** bars a user or device from reading further, even while data legitimately persists elsewhere.

If client A merely "hides the note from A's list," client B still seeing the note is **not resurrection**. Therefore, every delete operation must carry an explicit **scope**:

~~~json
{
  "operationId": "delete-abc",
  "objectId": "note-42",
  "type": "DELETE_SHARED_OBJECT",
  "scope": "workspace-7",
  "actorId": "user-11",
  "baseRevision": 18
}
~~~

The server must verify the actor's permissions at commit time per contract. A tombstone does not mean "every physical copy vanished instantaneously."

## 14. Why Must Tombstones Carry Versions?

A tombstone containing only:

~~~json
{"id":"note-42","deleted":true}
~~~

may be insufficient to compare against a late-arriving `UPDATE`. Better to include:

~~~json
{
  "id": "note-42",
  "generation": 1,
  "revision": 19,
  "deleted": true,
  "deleteOperationId": "del-5501",
  "origin": "server",
  "deletedAt": "2026-11-14T09:00:00Z"
}
~~~

Fields to consider:

- **Object ID:** exact target deleted.
- **Generation/epoch:** distinguishes valid recreation from old lives.
- **Revision / causal metadata:** tells stale from concurrent.
- **Delete operation ID:** deduplication and audit trail.
- **Scope/tenant:** prevents deletions crossing tenants.
- **Server commit sequence:** drives change feeds and checkpoints.
- **Retention metadata:** guides safe cleanup without replacing replication-state checks.

A tombstone **need not retain the original payload**. Dropping content improves both privacy and storage efficiency, provided enough metadata remains to block stale copies.

## 15. State Machine for a Deletable Object

~~~mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> LIVE: CREATE generation 1
    LIVE --> LIVE: UPDATE with expected revision
    LIVE --> DELETED: DELETE revision 19
    DELETED --> DELETED: retry DELETE same operation
    DELETED --> LIVE_NEW_GENERATION: explicit RECREATE
    LIVE_NEW_GENERATION --> LIVE_NEW_GENERATION: UPDATE
    LIVE_NEW_GENERATION --> DELETED: DELETE generation 2
~~~

Notes:

- **ABSENT** does not mean **DELETED** when no history exists.
- **DELETED → LIVE_NEW_GENERATION** is an explicit business transition, never a stale upsert.
- **LIVE_NEW_GENERATION** represents a live object under a new generation; implementations may record status as `LIVE` paired with the incremented generation.
- Retrying a delete with the same `operationId` must be idempotent—never incrementing generations or repeating side effects.

In systems that forbid ID reuse completely, remove the **RECREATE** transition and require `CREATE` to mint a brand-new ID.

## 16. Designing the Change-Push Path

Client local outbox item:

~~~json
{
  "clientId": "phone-A",
  "operationId": "op-8801",
  "objectId": "note-42",
  "type": "DELETE",
  "baseRevision": 18,
  "generation": 1,
  "localSequence": 114
}
~~~

Push workflow:

1. Client keeps `operationId` stable across retries.
2. Server authenticates tenant, actor, object, and write permissions.
3. Server reads the **authoritative object or tombstone** along with its version.
4. Compare `baseRevision` / causal metadata and run conflict policy.
5. Persist **state mutation + change event + operation outcome** in one atomic unit or recoverable protocol.
6. Return **server revision / commit cursor**.
7. Client marks the local outbox operation acknowledged, never changing `operationId` if the response was lost.

Critical condition:

~~~text
Compare current version
AND apply delete/update
AND record result
~~~

must be race-free. An unguarded **GET followed by an unconditional UPDATE** across two RPCs is never CAS.

## 17. Designing the Change-Pull Path

Device B persists:

~~~text
lastServerCursor = 5021
~~~

Server exposes a change feed:

~~~text
5022: note-12 UPDATE rev 7
5023: note-42 DELETE rev 19
5024: note-99 CREATE rev 1
~~~

Client:

~~~text
PULL after cursor 5021
  -> receives 5022, 5023, 5024
  -> safely applies each change to local store
  -> persists cursor 5024
~~~

At **5023**, B must not merely "skip because no data remains." B must delete or tombstone local `note-42`, reconcile any pending local edits, and record the new version so it never pushes `v5` as a fresh update.

**A cursor is a change-stream checkpoint**, not a wall-clock timestamp. Valid cursors generally bind to the server log/stream and preserve continuity per protocol.

## 18. Checkpoints Must Be Persisted Atomically with Applying Changes

A client pulls two events:

~~~text
E1: UPDATE note-1
E2: DELETE note-42
~~~

If the client saves:

~~~text
lastCursor = after E2
~~~

and crashes **before applying E2**, upon restart it may skip the DELETE permanently.

Local protocol needs:

~~~text
Atomic local transaction:
  apply E1/E2
  save lastCursor
COMMIT
~~~

or per-event processing markers/checkpoints for safe replay.

If the local store lacks transactions, use **at-least-once + idempotent apply**:

- Advance the cursor only after changes are durably persisted.
- On restart, previously seen events may replay.
- Applying events must check versions or `operationId` so effects never repeat.

**A checkpoint must never skip past an unprocessed gap** when the protocol requires contiguous in-order application.

## 19. Never Use Ambiguous Timestamps as Sync Cursors

An error-prone API:

~~~text
GET /changes?updatedAfter=2026-11-14T09:00:00Z
~~~

Problems:

- Multiple updates share the exact same millisecond.
- Node clocks can skew.
- A transaction committing later may carry an older client timestamp.
- Hard `DELETE` removes rows, leaving them invisible to standard `updatedAt` queries.
- Pagination can miss records inserted mid-scan.
- Timezone shifts or precision truncation introduce boundary bugs.

If time-based pagination cannot be avoided, you need explicit **tie-breakers and snapshots / high-watermarks**. Far better in most cases is using **monotonic log sequences, change-stream tokens, or server-issued opaque cursors**.

Example:

~~~text
cursor = opaque("partition=p1;sequence=5100;epoch=7")
~~~

Clients must never parse or increment opaque cursors themselves; store and return them verbatim per protocol.

## 20. Avoiding Echo Loops in Bidirectional Sync

A client pulls a server event:

~~~text
Server -> A: note-42 DELETE
~~~

If A applies it by calling a default local handler where "every local change enters the outbox," A will push the same DELETE right back:

~~~text
A -> Server: note-42 DELETE
Server -> A: note-42 DELETE
...
~~~

Separate clearly:

- **Local user-originated mutations:** mint an `operationId` and enqueue to the outbox.
- **Remote change application:** update local materialized state and cursor **without creating a new local intent**.
- **User-selected conflict resolution:** may emit a new operation with clear lineage.

Applying a remote DELETE repeatedly must be **idempotent**—never generating fresh delete `operationId`s when seeing old events again.

## 21. Idempotency for Every Push Operation

A DELETE is sent:

~~~text
A push delete(opId=del-5501)
Server commit tombstone.
HTTP response lost.
A push again del-5501.
~~~

If the server mints a new revision on each receipt, changes can replay endlessly or trigger spurious conflicts.

An idempotent push:

~~~text
if operationId already committed:
  verify scope/payload fingerprint
  return original result/revision
else:
  validate and apply state change
  save operation outcome
~~~

Ideally, **state mutation and deduplication outcome** commit in a single atomic unit or recoverable protocol.

This applies equally to **UPDATE, DELETE, RECREATE, MOVE, and RELATIONSHIP REMOVE**. In eventual systems, **receiving an event twice** is normal; effects must never apply twice.

## 22. Resolving Local Pending Edits When a Remote DELETE Arrives

Offline B edits `note-42`:

~~~text
Local note v5:
  content="Plan A"

Pending local operation:
  EDIT content="Plan B", basedOn v5
~~~

Meanwhile A deletes `note-42`, and the server commits tombstone `v6`.

When B pulls the DELETE while still holding a pending EDIT, never automatically do:

~~~text
apply DELETE -> remove local
then replay EDIT -> UPSERT note
~~~

Doing so deletes the note and immediately resurrects it.

Options:

1. **Delete-wins:** mark EDIT superseded, preserve temporary conflict data for user visibility, and never push as an upsert.
2. **Manual resolution:** ask whether the user wants to save their offline edits as a **brand-new note**.
3. **Update-wins:** only if the contract allows a concurrent edit to revive the object.
4. **Field-level CRDT:** merges compatible fields, while object deletion still follows explicit semantics.

**Pending edits must not vanish silently** if the product promises draft preservation. Yet keeping a separate local draft differs completely from automatically resurrecting a deleted server document.

## 23. Managing Conflict Records Separately from Live Records

When B has an edit concurrent with a remote delete, store:

~~~json
{
  "conflictId": "conflict-710",
  "objectId": "note-42",
  "remoteOperation": "DELETE",
  "remoteRevision": 19,
  "localOperation": "EDIT",
  "localOperationId": "edit-900",
  "resolution": "UNRESOLVED",
  "localDraftReference": "encrypted-local-draft-900"
}
~~~

Notes:

- Never let a conflict record masquerade as a **LIVE `note-42`**.
- Sensitive draft contents require encryption, ACLs, and retention limits.
- When the user chooses **Restore as new**, emit an operation with a fresh ID/generation that the server authorizes like `CREATE`.
- If deletion was an **erasure or access-revocation** request, retaining or restoring drafts may be prohibited; check legal and product contracts separately.

Conflict UIs must never become a backdoor bypassing access control or data-erasure rules.

## 24. CRDTs and What "Remove" Means

In some CRDT models, deletion uses specialized merge rules.

For example, an **Observed-Remove Set (OR-Set)** stores elements alongside **unique add tags**:

~~~text
Replica A:
  ADD "tag:books" with addTag=a1

Replica B (saw a1):
  REMOVE "tag:books" -> removes a1
~~~

A removal in an add-wins OR-Set removes only **observed** add tags. If another replica concurrently ADDs the same element with a fresh tag, that addition survives merging.

That is not an algorithm bug; it is **add-wins** semantics.

| Scenario | Add-Wins Set | Remove-Wins Set |
|---|---|---|
| Concurrent REMOVE and ADD on same element | Add survives | Remove wins by type definition |
| REMOVE after observing ADD | Remove deletes observed add | Remove deletes |
| Intentional ADD after REMOVE | Succeeds if protocol treats it as a valid fresh add | Depends on generation/causal protocol |

Never say "CRDTs resolve all conflicts" without specifying **which CRDT variant** and **add-wins vs. remove-wins** per business requirements.

## 25. Deleting an Object Differs from Removing a Relationship Edge

A workspace:

~~~text
Document doc-42
  collaborators = [user-A, user-B]
~~~

When `user-A` clicks **Remove collaborator B**, that **removes the `(doc-42, user-B)` edge**—it does not DELETE `doc-42`.

If relationships are denormalized:

~~~text
doc_collaborators[doc-42] contains B
user_documents[user-B] contains doc-42
~~~

then the operation must update both read models or emit an event:

~~~json
{
  "eventId": "acl-change-901",
  "type": "COLLABORATOR_REMOVED",
  "documentId": "doc-42",
  "userId": "user-B",
  "revision": 12
}
~~~

A stale `user_documents` index might still list the document temporarily, yet **`user-B` must never be allowed to read its contents** once access is revoked. Enforce authorization at the authoritative source rather than relying solely on eventual read models.

To prevent "resurrecting old edges," relationships also need their own **identities, versions/tombstones, or event ordering**.

## 26. Cascading Deletes and Denormalized Data

A note spans:

~~~text
note primary document
note_by_user index
notes_by_workspace feed
search index
attachments metadata
cache
analytics projection
~~~

A `DELETE` at the source does not automatically erase all copies:

~~~mermaid
flowchart TD
    D["DELETE note-42 at source"] --> T["Persist tombstone + delete event"]
    T --> U["User/workspace read models"]
    T --> S["Search index"]
    T --> C["Caches"]
    T --> A["Attachment lifecycle"]
    T --> R["Replication clients"]
    U --> V["Reconciliation / visibility checks"]
    S --> V
    C --> V
    A --> V
    R --> V
~~~

Design:

1. **Authoritative delete commit.**
2. **Outbox / change log** so delete intent is never lost post-commit.
3. **Consumer idempotency** keyed by delete `operationId`.
4. **Ordering/version checks** so stale `UPDATE`s never recreate search documents.
5. **Retries and dead-letter / backlog recovery.**
6. **Verification** across all deletion targets.
7. **Retention/purge** of payloads and tombstones per policy.

In an eventual system, read models can lag briefly, yet **access to revoked data** must be blocked immediately on the authorization path.

## 27. Outbox/Inbox for `DELETE` Events

A classic failure:

~~~text
1. Database commits DELETE note-42.
2. Application intends to publish NoteDeleted.
3. Process crashes before publishing.
~~~

Without a reliable change feed or outbox, downstream stores never learn about the deletion.

**Transactional outbox:**

~~~text
DB atomic unit:
  update note to tombstone
  append outbox event NoteDeleted(opId, revision)
COMMIT

Relay:
  publish event to broker
  mark delivered at checkpoint
~~~

Relays can redeliver events. Consumers use **inbox / `eventId` / version guards**, for example:

~~~text
On NoteDeleted(note-42, rev=19):
  if projection revision >= 19:
      ignore as duplicate/stale
  else:
      remove/hide projection
      save projection revision=19 (tombstone)
~~~

If the consumer subsequently receives **`NoteUpdated rev=18`**, it **ignores** it instead of recreating the search document.

**Never simply delete the projection row and forget its revision**, or a late stale update arriving after DELETE will recreate it.

## 28. Anti-Entropy and Repairing Replica Divergence

Some NoSQL stores run **anti-entropy**: replicas compare state, versions, or hashes and transfer missing items to converge. Techniques include Merkle trees, repair jobs, and multi-replica reads.

~~~text
Replica A: note-42 tombstone rev=19
Replica B: note-42 live rev=18
Replica C: note-42 tombstone rev=19
~~~

Correct repair advances B to **tombstone rev 19**, never treating live rev 18 as missing data to restore onto A and C.

Preconditions:

- Tombstones or revision evidence still exist.
- Resolvers understand version ordering and delete semantics.
- Repair never blindly favors "non-null documents."
- When versions are concurrent, conflict contracts are explicit.
- Long-offline replicas must not assume tombstones live forever.

**Read repair** helps when reads touch keys, yet cold keys still require background anti-entropy if full convergence is required.

## 29. When Can Tombstones Be Garbage-Collected?

Tombstones block stale copies, yet keeping them forever consumes storage. **Tombstone garbage collection (GC)** is safe only when the protocol guarantees all sources capable of reintroducing stale copies have been handled or will be rejected.

Candidate conditions:

1. All replicas/clients within **managed membership** have received or acknowledged the delete.
2. Unconfirmed replicas or offline clients are forced into **full resync** or rejected on uploads from old epochs.
3. No unprocessed old messages or events remain that could recreate records without version guards.
4. Backup restores cannot re-inject stale data into authoritative state while bypassing delete history.
5. **Minimum accepted generation/version floor** metadata remains intact if needed.
6. Retention and compliance windows permit purging both content and markers per contract.

**No fixed TTL alone proves safety for every system.** A client can stay offline longer than any assumed TTL unless the protocol itself enforces limits and forces stale clients to re-register.

## 30. Saying "7 Days Have Passed" Is Not Enough

Example:

~~~text
Day 1: note-42 deleted, tombstone rev 19.
Day 8: server purges tombstone due to 7-day TTL.
Day 30: laptop offline since Day 0 reconnects.
Laptop pushes note-42 rev 18.
~~~

The server holds neither a record nor a tombstone. If it performs **upsert on miss**, `note-42` reappears.

To GC safely after 7 days, enforce a guard such as:

~~~text
Client sync token has epoch older than minimumSupportedEpoch
  -> server rejects incremental push
  -> client must full resync from current source
  -> pending edits are reviewed as conflicts, never auto-upserted
~~~

Alternatively, keep a **compact deletion floor / tombstone identity** long enough to reject stale IDs. If any old client can still submit unguarded `UPSERT`s, **tombstone GC is unsafe**.

## 31. Minimum-Supported Epoch and Forcing Full Resync

A protocol can maintain:

~~~yaml
syncProtocolVersion: 4
currentEpoch: 12
minimumAcceptedClientEpoch: 10
latestChangeCursor: 950001
~~~

Offline device:

~~~text
clientEpoch = 7
~~~

On reconnect:

~~~text
POST /sync/push
  clientEpoch=7

Server:
  409 SYNC_EPOCH_TOO_OLD
  requiredAction=FULL_RESYNC
~~~

Principles:

- Server validates **authoritative namespace epoch**.
- Clients must never bump their own epoch to 12 and push stale writes as valid.
- Full resync fetches **live dataset + baseline version/cursor** via a snapshot protocol.
- Pending local edits must be **rebased or resolved** against current versions.
- Garbage-collected tombstones never mean "missing, so `CREATE` is allowed."

**Full resync must not silently wipe local user drafts without warning.** Define clear UX policies, safe local draft backups, and privacy protections.

## 32. Full Resync Requires Snapshots and Change Checkpoints

If a client pages through live data while the server continues accepting `UPDATE` and `DELETE`:

A proper snapshot protocol:

~~~text
1. Server issues snapshot token S at a logical point.
2. Client downloads pages consistent with snapshot S
   or as permitted by sync protocol.
3. Client replaces/updates local baseline.
4. Client pulls change feed since S.
5. Client advances cursor after durable apply.
~~~

Without cross-page snapshots, you get:

~~~text
Page 1 sees note-42.
Server DELETEs note-42.
Page 2 omits note-42.
Client finishes full sync still holding note-42 from page 1.
~~~

Protocols can use snapshot isolation, consistent snapshot tokens, or **snapshot copy + change-log catch-up** bootstrapping. Never assume plain offset pagination gives a consistent snapshot.

## 33. Membership and Forgotten Devices

A system might have:

~~~text
Workspace 7:
  phone-A active
  laptop-B active
  tablet-C offline 18 months
~~~

If GC requires **every device that ever existed to ACK every DELETE**, `tablet-C` forces infinite tombstone retention.

Strategies:

- Maintain a registry of **active devices** with a maximum offline window.
- Revoke/expire overdue devices and sessions, requiring full resync upon re-registration.
- Enforce a **server-authoritative minimum version floor**.
- Retain compact tombstone archives longer than payloads.
- Use causal-stability/GC protocols when membership is bounded.
- Maintain **runbooks** for lost, wiped, or untrusted devices.

In completely open peer-to-peer networks, you can never know "every replica received `DELETE`" if arbitrary peers return after unbounded time. Safe GC requires **membership/retention assumptions** or protocol limits.

## 34. Cassandra: Tombstones, Repair, and `gc_grace_seconds`

Apache Cassandra uses tombstones for many `DELETE` and `TTL` operations. Tombstones keep replicas from preferring older live values when peers that missed a `DELETE` rejoin.

Example:

~~~sql
CREATE TABLE notes_by_id (
    tenant_id text,
    note_id text,
    content text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, note_id))
);

DELETE FROM notes_by_id
WHERE tenant_id = 'shop-a'
  AND note_id = 'note-42';
~~~

Suppose:

~~~text
Replica A: received tombstone
Replica B: received tombstone
Replica C: offline, still has old live data
~~~

If tombstones are garbage-collected before C is repaired, C's old data can trigger **resurrection / zombie data** under engine reconciliation.

### Role of `gc_grace_seconds`

**`gc_grace_seconds`** governs how long tombstones wait before becoming eligible for compaction cleanup. It **does not run repair automatically**, nor does it guarantee physical deletion at an exact timestamp. Safety depends on repair cadence, replica downtime, topology, TTLs, and engine version/compaction strategy.

Before lowering this setting, verify:

1. Has any replica been offline longer than the repair window?
2. Could deleted/TTL-expired data still sit on an old replica?
3. Has anti-entropy repair completed thoroughly across relevant token ranges?
4. Are node replacements, snapshot restores, or rebuilds planned?
5. Is high read amplification from tombstones better solved by data modeling rather than shrinking grace blindly?

**Never blindly set `gc_grace_seconds=0` in production to reclaim disk faster** without verifying topology and repair guarantees for your exact Cassandra version.

## 35. Cassandra: Consistency Levels Do Not Solve Delete GC

An application sets:

~~~sql
CONSISTENCY QUORUM;
~~~

in `cqlsh` for reads and writes.

Even when read and write quorums intersect under valid assumptions, remember:

- Offline replicas miss tombstones.
- Hinted handoff stores hints only within policy/time limits, never replacing repair indefinitely.
- Compaction can drop tombstones after the grace window.
- An old replica or snapshot restore can reintroduce deleted data.
- Concurrent writes and TTLs carry their own timestamp conflict semantics.

**`QUORUM` does not mean "deleted on every replica and immune to resurrection."** Long-term delete safety requires proper replication, repair, and GC policies—plus business-level delete identity when clients can replay.

## 36. CouchDB: Revisions, Replication, and Deletion Markers

Apache CouchDB is a classic example of document replication capable of operating offline. Documents carry **`_id`**, **`_rev`**, and a **`_deleted`** deletion marker within revision/replication semantics.

Deleting a current revision can be represented via CouchDB's revision protocol as:

~~~json
{
  "_id": "note-42",
  "_rev": "5-opaque-revision",
  "_deleted": true
}
~~~

This illustrates the data model, not an invitation to invent `_rev` strings manually; **revision tokens are issued by CouchDB per protocol**, never forged by clients.

Key points:

- Revision history tracks changes and concurrent branches across replication.
- Deleting a document records deletion metadata to replicate to peers.
- Replication resumes after offline periods and can produce **conflicts**.
- The engine picking a **winning revision** does not mean business conflicts are resolved.
- Tombstone cleanup or purging carries distinct semantics and affects how offline replicas resync.

When offline clients modified the same document, the application must fetch and resolve conflicts per policy. **`_deleted=true` does not mean all conflicts and peer copies vanished physically on the spot.**

## 37. CouchDB: `DELETE` and `purge` Are Not the Same Operation

**`DELETE`** via document revision preserves metadata needed for replication and conflict resolution within the product's model. **`purge`** strips revisions/data with different semantics and should not be used as a shortcut to "clear conflicts quickly" while offline replicas remain.

Illustrative scenario:

~~~text
Replica A:
  note-42 -> deleted revision

Replica B (offline):
  note-42 -> live old revision
~~~

During replication:

- The system relies on deletion revision evidence to interpret branches.
- If A purged all relevant history and the replication policy lacks matching deletion proof, B can still reintroduce the old copy.
- A live/deleted conflict may require application rules for visibility and resolution.

Always consult CouchDB documentation for your exact version on **deletions, conflicts, purge, and replication checkpoints**—never assume `purge` is simply a stronger `DELETE` with no side effects.

## 38. MongoDB: Applications Must Model Tombstones for Offline Sync

MongoDB replica sets replicate `DELETE` operations at the database tier, yet that **does not design offline-device semantics automatically**.

If an application simply runs:

~~~javascript
db.notes.deleteOne({ _id: "note-42" });
~~~

and later executes:

~~~javascript
db.notes.updateOne(
  { _id: "note-42" },
  { $set: { content: "Stale copy from laptop" } },
  { upsert: true }
);
~~~

the stale copy gets recreated.

An application-level model:

~~~javascript
{
  _id: "note-42",
  tenantId: "shop-a",
  generation: 1,
  revision: NumberLong(18),
  deleted: false,
  content: "Plan A"
}
~~~

Conditional `DELETE`:

~~~javascript
const result = db.notes.updateOne(
  {
    _id: "note-42",
    tenantId: "shop-a",
    generation: 1,
    revision: NumberLong(18),
    deleted: false
  },
  {
    $set: {
      deleted: true,
      deletedAt: new Date(),
      deleteOperationId: "del-5501"
    },
    $unset: { content: "" },
    $inc: { revision: NumberLong(1) }
  }
);
~~~

This illustrates **single-document revision CAS**. Handle types, `matchedCount`, write concerns, retries/idempotency, and authorization. If no document matches, reload current state and apply conflict policy—never blindly upsert.

## 39. MongoDB Change Streams: `DELETE` Events Need Reliable Consumption

MongoDB **Change Streams** deliver insert, update, and delete events per API support. Consumers can store **resume tokens** to resume from checkpoints within the retained oplog/change-stream window.

However:

- Resume tokens have an **availability window and conditions**; a consumer offline too long may fail to resume.
- A `DELETE` event from a change stream does not automatically become a **permanent tombstone in your application data model**.
- Sending only "currently live documents" to mobile devices still exposes offline devices to resurrection.
- If a consumer pauses longer than oplog retention, a **full rebuild/bootstrap** per protocol is required.
- Change stream consumers must apply events and persist checkpoints durably without dropping updates.
- With soft deletes, the stream emits an **update** rather than a delete; downstream consumers must inspect `deleted` and `version`.

An architecture may maintain dedicated **tombstones + an application change log** to serve offline clients exceeding the oplog window. Change Streams can feed ingestion pipelines, yet never confuse a **valid resume token** with **infinite delete-history retention**.

## 40. DynamoDB: TTL, Global Tables, and Stale Copies

DynamoDB offers conditional item writes and **TTL** cleanup per service mechanics. For offline sync applications, distinguish:

- **Business `DELETE`** initiated by a user.
- **TTL expiration** per storage lifecycle policy.
- **Conditional writes** protecting versions and generations.
- **Multi-region replication** and Global Tables conflict semantics per deployment mode.

Example application item:

~~~json
{
  "PK": "NOTE#shop-a#note-42",
  "generation": 1,
  "revision": 18,
  "deleted": false,
  "content": "Plan A"
}
~~~

One guard uses **`UpdateItem` with `ConditionExpression`**:

~~~text
Key:
  PK = NOTE#shop-a#note-42

ConditionExpression:
  #revision = :expectedRevision
  AND #deleted = :false

UpdateExpression:
  SET #deleted = :true,
      #revision = :newRevision,
      #deleteOperationId = :opId
  REMOVE #content
~~~

This is an API sketch, not a fully typed `AttributeValue` payload. Keeping conditions and mutations on **the same item** is essential; never perform **`GetItem` followed by an unconditional `PutItem`**.

### Caution with Global Tables

Multiple regions can accept writes depending on the Global Tables configuration/mode. Never assume conditional writes succeeding independently in two WAN-partitioned regions guarantee a global invariant. In modes using LWW-style conflict resolution, **timestamps and ordering** can handle stale copies or deletes unexpectedly unless the data model defends against resurrection.

Design specifically for **your exact consistency mode, replication policy, transaction support, and service documentation**. Never paste a generic Dynamo-paper quorum or merge formula onto every DynamoDB mode.

## 41. DynamoDB TTL Is Not an Offline Deletion Protocol

Suppose an application tombstone stores:

~~~text
PK = NOTE#note-42
deleted = true
revision = 19
ttl = now + 7 days
~~~

Once TTL purges the item, the server no longer holds a record to block a **stale upsert** from a client. Therefore:

- TTL must never be shorter than your protocol's safety/retention window.
- You may need a **version floor or tombstone archive** separate from payload items.
- Stale clients must be rejected or forced to full-resync past the sync epoch.
- Multi-region Global Tables writes must account for replication delay and offline items in other regions.
- TTL expiration is not complete **user-requested erasure** everywhere.

Never substitute TTL for **`operationId`, causal ordering, and anti-resurrection checks**.

## 42. Redis Cache: Deleted at Source Yet Still Cached

Example:

~~~text
MongoDB: note-42 already tombstoned rev=19.
Redis:   cache:note-42 holds rev=18 content.
~~~

If the API reads Redis first without checking revisions or invalidation, users continue seeing deleted data.

Strategies:

1. **Cache invalidation events** when `DELETE` commits.
2. **Versioned cache keys:** `noteId:generation:revision`, resolving current revision from the source.
3. **Cached tombstones** with appropriate TTLs returning deleted state.
4. **Read-through validation** for sensitive data or revoked permissions.
5. **Fail-closed authorization** instead of trusting stale permission caches.

Even then, cache delete/invalidation events can arrive **before or after a stale `UPDATE`**. If a cache consumer blindly executes `SET`/`DEL` without checking revisions, a delayed event can restore stale content:

~~~text
DELETE rev 19 -> DEL cache
UPDATE rev 18 -> SET cache with old data
~~~

Cache projections therefore also need **version guards** or invalidation rules preventing stale rewrites.

## 43. Search Indexes: Stale Deletes and Stale Updates Arriving Out of Order

A search index holds:

~~~text
note-42 rev18 = "Plan A"
~~~

Event delivery:

~~~text
E19 DELETE rev19
E18 UPDATE rev18 (delayed)
~~~

If the consumer simply runs:

~~~text
E19 -> DELETE search document
E18 -> UPSERT search document
~~~

the search index **resurrects** `note-42` even though the source deleted it.

Maintain or query a **per-entity high-watermark**:

~~~text
searchProjectionRevision[note-42] = 19

On E18:
  if incomingRevision <= projectionRevision:
      ignore
~~~

If you cannot keep a post-delete high-watermark, use alternatives like engine-supported external versioning, projection-store tombstones, or consistent-snapshot rebuilds.

Not every search engine supports version-conditioned deletes with identical semantics. Verify exact **versioned write/delete** behavior in your engine.

## 44. Object Storage and Attachments

A note has an attachment:

~~~text
note-42
  -> attachment:objects/notes/note-42/photo.jpg
~~~

Deleting the note does not automatically delete object bytes.

Questions to answer:

- Is the attachment **exclusively owned** by one note or shared across multiple notes?
- Are object versions or history retained?
- After `DELETE`, can users still download via old URLs?
- Could a delayed cleanup job run after the note is recreated?
- How long do backups and snapshots retain the object?

An old cleanup job keyed purely by path:

~~~text
DELETE objects/notes/note-42/photo.jpg
~~~

can accidentally delete **a brand-new attachment created at the same path**. Use **object generations, versions, or immutable keys**, ownership checks, and operation IDs—never reusable bare paths.

Systems can schedule objects for physical purge after a grace period while ensuring **read-permission revocation** takes effect immediately before physical purge finishes.

## 45. Intentional Recreation vs. Blocking Stale Clients

Suppose `note-42` was deleted in generation 1. A user clicks **Restore** on a validly synced device.

A dedicated API:

~~~http
POST /notes/note-42/recreate
Idempotency-Key: restore-2201
~~~

Request:

~~~json
{
  "expectedDeletedGeneration": 1,
  "sourceDraftId": "draft-900"
}
~~~

Server:

1. Authorize the restore action.
2. Verify `note-42` is currently `DELETED` at the expected generation.
3. Mint a **new generation** or **new ID**.
4. Persist the permitted restored content.
5. Emit a `CREATE`/`RECREATE` event with the new version.
6. Save the operation outcome so retries with the same `Idempotency-Key` never create duplicates.

Laptop B holding generation 1 cannot submit a generation-1 `UPSERT` and have the server mistake it for a recreation. Thus **intentional restoration** stays cleanly separated from **accidental resurrection**.

## 46. Backup Restores Can Bring Back Deleted Data

Timeline:

~~~text
Day 01: backup captures note-42 LIVE revision 18.
Day 03: user DELETEs note-42, tombstone revision 19.
Day 05: system outage.
Day 05: operator restores Day 01 backup.
~~~

After restoration, if the source immediately serves queries from the old backup without replaying the deletion log, `note-42` comes back to life.

A sound restore procedure must:

- Define **recovery point objectives** and acceptable data loss.
- Replay changes, outbox events, and tombstones after the snapshot up to the target point.
- Never skip **delete events** or version floors.
- Alert if a backup is too old relative to required retention.
- Keep write traffic closed until mandatory reconciliation finishes.
- Verify that data deleted under compliance policies never re-exposes.

**Backups can hold data already deleted at the live source.** Align retention, access control, purging, and restore testing with storage and regulatory requirements.

## 47. Minimum-Version Floors to Block Stale Copies After Restore

A design can maintain minimal metadata:

~~~text
resourceId: note-42
minimumAcceptedGeneration: 2
minimumAcceptedRevision: 19
~~~

When restoring a snapshot holding version 18, the system recognizes that the snapshot **lacks authority to become live state**.

Approaches:

- Replay authoritative deletion events after the snapshot.
- Maintain a **protected deletion ledger** with independent backup and retention.
- Advance to a new namespace/epoch and force clients and projections to resync.
- Check version floors before admitting reads or writes.

**Minimum-version floors must also survive restores.** If floor metadata gets rolled back to 0 alongside the old backup, it blocks nothing. Never claim safety by placing a floor field solely inside the very dataset that can be rolled back.

## 48. Do Personal Data Erasure and Tombstones Conflict?

Tombstones retain proof of deletion, while privacy rules may require purging unnecessary personal data.

A data-minimizing design:

~~~json
{
  "opaqueObjectKey": "hash-or-internal-id",
  "generation": 1,
  "revision": 19,
  "deleted": true,
  "deleteOperationId": "del-5501"
}
~~~

Tombstones **do not need to keep note content, emails, addresses, or raw PII fields** unless required by protocol. Even a hashed ID or token can still count as personal data when linkable to an individual; evaluate against applicable legal and threat contexts.

Separate five layers:

1. **User-visible deletion:** data no longer appears or loads.
2. **Logical tombstone:** metadata blocking resurrection.
3. **Physical purge:** scrubbing payloads from respective stores.
4. **Backups/archives:** governed by separate retention and access controls.
5. **Offline devices:** may retain local copies outside active servers.

Claiming "deleted everywhere in the system" is valid only once scope and verification steps are explicitly defined.

## 49. Revoking Permissions on Offline Devices

Suppose `user-B` previously had workspace read access, which was revoked while laptop B was offline.

Laptop B still holds a cached `note-42`. Upon reconnecting:

- B must not push stale updates to "restore" access or data.
- The API must check **current permissions** before accepting pushes.
- B must not pull new content.
- Depending on product policy, the client should wipe or lock local caches upon learning of revocation.
- If a device never comes online again, the server cannot guarantee physical erasure on that disconnected machine.

Therefore, an **offline-first** design must state its threat model clearly: local store encryption, key revocation, device enrollment, and limits of remote wipe on disconnected devices.

**Bidirectional sync must never treat a client's possession of an object as proof the client is still authorized to edit it.**

## 50. Schema Evolution Across Client Versions

A device offline for months may run an older schema:

~~~text
Client v1:
  note fields: id, content, updatedAt

Server v3:
  note fields: id, content, revision, deleted, generation
~~~

If v1 sends an `UPSERT` omitting `deleted` and `version`, the server might default missing fields and wipe out a tombstone.

Mitigations:

1. Enforce a **minimum supported sync protocol version**.
2. Require `baseRevision`, `generation`, and `operationId` on mutating operations.
3. Use **explicit patch semantics** rather than letting omitted fields overwrite whole documents.
4. Preserve deletion metadata across migrations.
5. Force overly old clients to **upgrade / full-resync** and rebase local edits.
6. Never silently turn a **legacy whole-object `PUT`** into `CREATE` when the server record is missing.

Operational fields like `deleted` and `generation` must never be overwritten from old client payloads when the server is the authority.

## 51. Combining Delta Sync and Snapshot Sync

A practical architecture:

~~~text
Newly registered client:
  bootstrap snapshot at cursor 9000
  then pull changes > 9000

Daily active client:
  pull deltas from latest cursor

Client offline 3 months, cursor expired:
  full resync + conflict review
~~~

If the server retains change events for only 30 days, specify what clients offline **longer than 30 days** must do. Never let a client pass an expired cursor and assume "no changes" simply because the server pruned old history.

An API response might return:

~~~json
{
  "error": "SYNC_CURSOR_EXPIRED",
  "action": "REBASE_REQUIRED",
  "serverEpoch": 12
}
~~~

The client must execute the **proper rebase protocol** rather than merely updating its cursor to latest while keeping stale local records intact.

## 52. Causal Stability and When a `DELETE` Is No Longer Contested

In systems managing membership and causal metadata, **causal stability** means a change is known or encompassed by every participant still tracked in the model under the specific protocol.

Once a `DELETE` is causally stable and stale copies can no longer re-enter, old metadata can be pruned.

However, assumptions must be explicit:

- The actor/replica set is bounded and managed.
- Expired offline actors are evicted and forced to resync.
- Old events cannot bypass the version floor after GC.
- Snapshots and restores never inject lower versions into authoritative state.
- State merges never "forget" a required `DELETE`.

**Causal stability cannot be inferred merely because a month elapsed on a wall clock.** It is a property of protocol, membership, and acknowledgements.

## 53. Designing a Complete Sync API

A push request:

~~~json
{
  "clientId": "phone-A",
  "clientEpoch": 12,
  "operations": [
    {
      "operationId": "del-5501",
      "objectId": "note-42",
      "generation": 1,
      "baseRevision": 18,
      "type": "DELETE",
      "scope": "workspace-7"
    }
  ]
}
~~~

A push response:

~~~json
{
  "accepted": [
    {
      "operationId": "del-5501",
      "objectId": "note-42",
      "serverRevision": 19,
      "outcome": "DELETED"
    }
  ],
  "conflicts": [],
  "serverEpoch": 12
}
~~~

A pull request:

~~~text
GET /sync/changes?cursor=opaque-950000
~~~

A pull response:

~~~json
{
  "changes": [
    {
      "cursor": "opaque-950001",
      "operationId": "del-5501",
      "objectId": "note-42",
      "revision": 19,
      "generation": 1,
      "deleted": true
    }
  ],
  "nextCursor": "opaque-950001",
  "hasMore": false,
  "serverEpoch": 12
}
~~~

The **API contract** must clearly specify:

- Which mutations require `expectedRevision`/CAS.
- How conflicts are detected and returned.
- When a push counts as committed.
- Whether cursors survive failovers and restores.
- Whether events can be redelivered.
- Retention windows for changelogs and tombstones.
- Rules for handling expired cursors and epochs.
- Who is authorized to `CREATE` a previously `DELETED` object anew.

## 54. Server Pseudocode: Handling `UPDATE` and `DELETE`

~~~typescript
type Operation = {
  operationId: string;
  tenantId: string;
  objectId: string;
  generation: number;
  baseRevision: number;
  type: "UPDATE" | "DELETE" | "RECREATE";
  payload?: unknown;
};

async function applySyncOperation(op: Operation, actor: AuthenticatedActor) {
  assertAuthorized(actor, op.tenantId, op.objectId, op.type);

  // Conceptual: must be a database transaction / conditional operation.
  return atomicExecute(async (tx) => {
    const previous = await tx.findOperationResult(
      op.tenantId,
      op.operationId
    );
    if (previous) {
      assertSameRequestFingerprint(previous, op);
      return previous.savedOutcome;
    }

    const current = await tx.readEntityIncludingTombstone(
      op.tenantId,
      op.objectId
    );

    if (op.type !== "RECREATE") {
      if (!current || current.generation !== op.generation) {
        return await tx.saveConflictOutcome(op, "UNKNOWN_OR_STALE_GENERATION");
      }
      if (current.revision !== op.baseRevision) {
        return await tx.saveConflictOutcome(op, "STALE_BASE");
      }
    }

    const next = validateAndBuildNextState(current, op);
    const committed = await tx.conditionallyReplaceEntity(
      current,
      next
    );
    if (!committed) {
      throw new RetryableConcurrencyConflict();
    }

    const change = await tx.appendChangeEvent(next, op.operationId);
    return await tx.saveOperationOutcome(op, change);
  });
}
~~~

This is pseudocode. Transactions, conditional replacements, generation creation, authorization, and version checks must use real engine primitives. **You cannot stack multiple `await`s inside a function and treat them as atomic.**

## 55. Client Pseudocode: Push-Then-Pull Without Echo

~~~typescript
async function synchronize(client: LocalSyncStore, api: SyncApi) {
  const state = await client.readSyncState();
  const ops = await client.listPendingUserOperations();

  // Operations must keep the exact same operationId across retries.
  const push = await api.push({
    clientEpoch: state.epoch,
    operations: ops
  });

  if (push.requiresFullResync) {
    await client.enterRebaseRequiredState(push.serverEpoch);
    return;
  }

  await client.transaction(async (tx) => {
    for (const outcome of push.accepted) {
      await tx.acknowledgeLocalOperation(outcome);
    }
    for (const conflict of push.conflicts) {
      await tx.saveConflictForReview(conflict);
    }
  });

  let cursor = state.lastCursor;
  while (true) {
    const page = await api.pullChanges(cursor);
    await client.transaction(async (tx) => {
      for (const change of page.changes) {
        // Remote apply MUST NOT emit a new local outbox operation.
        await tx.applyRemoteChangeByVersion(change);
      }
      await tx.saveLastCursor(page.nextCursor);
      await tx.saveServerEpoch(page.serverEpoch);
    });
    cursor = page.nextCursor;
    if (!page.hasMore) break;
  }
}
~~~

Limitations of this example:

- Push-before-pull does not suit every protocol; if `baseRevision` is stale, the server returns a conflict and the client must rebase.
- The client must use a real transaction covering remote applies + cursor updates.
- The local outbox may hold dependent operations; causal order must be preserved.
- If the API returns an expired cursor mid-pull, switch to full resync.
- If the server returns **partial acceptance** for a batch push, ACK only operations actually accepted.

## 56. Conflict Resolution Is a Business Operation

Scenario:

~~~text
A DELETEs note-42 at v19.
B EDITs note-42 offline from v18.
Server returns CONFLICT_STALE_BASE.
~~~

User-facing UI:

~~~text
This note was deleted on another device.

You can:
  [Discard offline edits]
  [Save content as a new note]
~~~

If the user picks **Save content as a new note**:

~~~text
CreateNote(newId=note-99, sourceDraft=local-draft-900)
operationId=create-from-conflict-777
~~~

This is an **intentional new `CREATE`**, properly authorized and audited. It does not erase `note-42`'s v19 tombstone and never misleads other clients into thinking the deletion was silently undone.

In sensitive domains, restoration may be disallowed; UX must honor erasure and ownership policies.

## 57. Essential Operational Metrics

| Metric | Meaning |
|---|---|
| **`sync_push_success_rate`** | Share of operations acknowledged by the server |
| **`sync_push_conflict_rate`** | Share of updates hitting stale or concurrent base versions |
| **`stale_update_rejection_count`** | Count of stale writes blocked |
| **`delete_propagation_lag`** | How long DELETE takes to reach active replicas and clients |
| **`tombstone_count/age`** | Count and age of retained deletion markers |
| **`tombstone_gc_safety_debt`** | Unconfirmed sources still blocking safe cleanup |
| **`offline_client_age`** | Oldest active device not yet synced |
| **`expired_cursor_count`** | Clients forced into full resync |
| **`change_feed_backlog`** | Consumers lagging behind events |
| **`projection_stale_update_ignored`** | Stale updates arriving post-delete and safely dropped |
| **`recreated_object_count`** | Valid intentional recreations |
| **`suspected_resurrection_count`** | Live objects detected with version/generation below a delete floor |
| **`repair_completion_lag`** | Duration anti-entropy/replica repair remains unconverged |
| **`backup_restore_delete_replay_gap`** | Unreplayed delete events remaining after a restore |
| **`data_erasure_backlog`** | Targets awaiting physical purge or access revocation |

Never put raw `objectId` or `tenantId` values into high-cardinality metric labels. Protect PII in detailed logs and traces with explicit retention policies.

## 58. A Trace for Investigating Resurrection

~~~text
operationId: stale-edit-900
objectId: note-42
clientId: laptop-B
clientEpoch: 7
baseRevision: 18
incomingGeneration: 1

server:
  currentState: DELETED
  currentRevision: 19
  currentGeneration: 1
  minimumAcceptedEpoch: 10
  decision: REJECT_STALE_EPOCH

after:
  objectState: DELETED
  revision: 19
~~~

During a real incident, determine:

1. Where and when did the `DELETE` commit?
2. Which client/device held the stale copy?
3. Was there a tombstone or version floor?
4. Through which API did the stale update enter?
5. Did any upsert path bypass conditional checks?
6. Did a consumer, cache, or search projection drop version metadata?
7. Was the tombstone purged too early?
8. Was there a backup restore or data migration?

Merely seeing "the object reappeared" without tracing **source operation + version lineage** makes root-cause remediation nearly impossible.

## 59. Proactive Fault Injection

| Test Schedule | What to Observe | Expected Outcome Under Delete-Wins Contract |
|---|---|---|
| B offline, A `DELETE`s, B comes online and pushes old snapshot | Does a stale `UPSERT` happen? | Rejected; note stays deleted |
| A `DELETE`s, B `EDIT`s concurrently | Is the policy clear? | Conflict or delete-wins |
| `DELETE` response lost, client retries | Does it add a duplicate revision or delete event? | Replays prior outcome via `operationId` |
| Pull `DELETE`, client crashes before saving cursor | Is the delete missed? | Redelivered and applied idempotently |
| Save cursor before applying `DELETE` | Local remains stale | Test catches the bug |
| Change events E19 then E18 | Does consumer revive projection? | E18 is ignored |
| Tombstone TTL expires, old client returns | Is old `UPSERT` accepted? | Rejected via epoch/floor/full resync |
| Replica offline past repair grace | Does zombie data appear? | Quarantined/rebuilt per runbook |
| Pre-`DELETE` backup restored | Is the delete log replayed? | Does not wrongfully restore live object |
| Client clock +2 hours fast | Does LWW favor stale value? | Client clock never used as authority |
| Valid recreate generation 2 | Are old gen-1 edits accepted? | Old gen-1 edits rejected |
| User revoked, then client pushes | Does authorization get bypassed? | Rejected |
| Projection loses tombstone | Old update arrives after `DELETE` | Object does not reappear |
| Multi-region partition | Competing writes and deletes | Policy followed; no false guarantees promised |

Never run network partitions or backup restores on production without approval, plans, and rollback capability. Passing once does not prove every interleaving is safe.

## 60. Incident Response Procedure When Deleted Data Resurrects

1. **Contain:** identify object IDs, tenants, all surfaces showing the object, and the authoritative source.
2. **Halt propagation:** block stale clients/consumers from further upserts while investigating; preserve diagnostic logs.
3. **Trace delete lineage:** `operationId`, revision, commit timestamp, actor, generation, outbox events.
4. **Find the resurrection path:** stale client push, backup restore, delayed event, cache/search projection, or replica repair.
5. **Audit version guards:** which path lacked CAS, tombstones, or floors?
6. **Assess impact:** who read the resurrected data, and are there privacy, security, or compliance implications?
7. **Repair authoritative state** with a recorded delete/correction operation carrying an ID and version.
8. **Reconcile replicas and projections**, rather than deleting only one visible row.
9. **Restore safety mechanisms:** retention, epochs, change-feed replays, authorization, schema validation.
10. **Reproduce the failure schedule** in a controlled test environment.
11. **Add alerts** if an incoming version below a deletion floor is ever accepted.
12. **Update runbooks and incident records**, and review backup/third-party erasure per policy.

**Never "fix" resurrection by running a cron job that repeatedly deletes rows while ignoring the source re-creating them.** Fix ingestion guards and delete-metadata lifecycles.

## 61. Anti-Resurrection Bidirectional Sync Design Workflow

~~~mermaid
flowchart TD
    A["Define object ID, generation, and permissions"] --> B["Choose source authority / conflict policy"]
    B --> C["Give every mutation an operationId + causal/base version"]
    C --> D["DELETE writes versioned tombstone / change event"]
    D --> E["Push: CAS / conditional merge + dedup"]
    E --> F["Pull: apply events + cursor atomically"]
    F --> G["Consumers: both deletes and updates check revisions"]
    G --> H["Offline clients: epochs / expired cursors / rebase"]
    H --> I["Tombstone GC only after safety conditions"]
    I --> J["Backup restore/replay + erasure policy"]
    J --> K["Fault tests, reconciliation, and observability"]
~~~

Implementation steps:

1. **Define deletion semantics:** hide, unlink, archive, object delete, or erasure; define scope and authorization.
2. **Choose IDs and generations:** stale `UPSERT`s must never be treated as valid `CREATE`s.
3. **Specify conflict semantics:** delete-wins, update-wins, manual, or appropriate CRDT.
4. **Attach causal metadata:** server revisions/CAS or version vectors in multi-writer setups.
5. **Persist tombstones and change events** inside an atomic unit or recoverable workflow.
6. **Make pushes idempotent:** stable `operationId`, payload fingerprint, and saved outcome.
7. **Make pulls checkpoint-safe:** apply changes and advance cursors in the same transaction or idempotently on redelivery.
8. **Prevent echoes:** remote applies never emit new local outbox operations.
9. **Manage offline devices:** max offline age, expired cursors, min epochs, full resync/rebase.
10. **Design tombstone lifecycles:** never GC while stale write paths remain open.
11. **Protect projections, caches, and search:** every consumer checks revisions or keeps high-watermarks.
12. **Prepare restores and repairs:** replay delete history; never restore stale bytes authoritatively.
13. **Address privacy:** payload purges, backups, offline devices, and tombstone PII minimization.
14. **Fault-test** and monitor stale rejections, delete propagation lag, and resurrections.

## 62. Common Misconceptions

| Misconception | Why Wrong | Accurate Reasoning |
|---|---|---|
| "No row left means permanently deleted" | Stale copies may sit offline | Use tombstones / version floors |
| "Bidirectional sync = copy live records both ways" | Missing records do not distinguish deletes | Sync operations and causal metadata |
| "Set union avoids losing data" | Resurrects deleted data | Honor deletion policies |
| "Set intersection is safe" | Can wipe records not yet loaded | Use meaningful snapshots / change logs |
| "Largest `updatedAt` is always newest" | Clock skew and offline queues | Server revisions / causal ordering |
| "Client-incremented scalar `rev` suffices for multi-master" | Two actors can mint the same `rev` | Vectors / authority / conflict rules |
| "Vector clocks decide if delete wins" | Only reveal causality/concurrency | Define remove-wins vs. update-wins |
| "Every CRDT is remove-wins" | OR-Set uses add-wins semantics | Pick CRDT matching requirements |
| "Soft delete and physical purge are identical" | Tombstones still keep metadata | Separate logical from physical |
| "Deletes do not belong in the change feed" | Offline clients never learn to delete | Propagate delete events |
| "Only delete events are needed, not versions" | Delayed old updates recreate projections | High-watermarks / version guards |
| "Client applying remote delete and pushing it back is fine" | Echo loops / duplicate events | Separate local intent from remote apply |
| "Save cursor before applying for speed" | Crashes skip deletes | Atomic apply + checkpoint |
| "7-day tombstone TTL is always safe" | Clients can stay offline 30 days | GC by safety conditions / epochs |
| "Once tombstone is gone, old upserts are valid" | Marker may simply have been purged | Generations / floors / full resync |
| "Full resync is just plain paginated GETs" | Pages skew across concurrent writes | Snapshots + change-log catch-up |
| "Quorum means every replica knows the delete" | Offline replicas and repair gaps exist | Repair and GC policies |
| "`gc_grace_seconds` runs Cassandra repair automatically" | It is only a grace/compaction window | Run repair separately; monitor downtime |
| "CouchDB `purge` is safer than `delete` across replicas" | Loses revision evidence | Understand deletion vs. purge |
| "MongoDB change streams keep deletes forever" | Oplog/resume windows are bounded | App logs / tombstones + full resync |
| "DynamoDB TTL is instant user erasure" | TTL is async; replication has scope | Define deletion lifecycle |
| "Cache `DEL` is enough" | Stale update events can `SET` again | Versioned invalidation |
| "Deleted search documents cannot return" | Delayed `UPDATE` can upsert | Projection revision floors |
| "Backup restores do not affect deletes" | Old snapshots contain live records | Replay delete lineage |
| "Tombstones must keep the original payload" | Minimal ID/version often suffices | Privacy-aware tombstones |
| "Restoring under the same ID acts like a new create" | Old clients can spoof `CREATE` | New generation / explicit recreate |
| "Deleting on the server wipes offline devices" | Disconnected machines are unreachable | Threat models / revocation |
| "Convergence means business correctness" | Replicas can converge on resurrected data | Business invariants and audits |

## 63. Practice Exercises

### Exercise 1 — Minimal Resurrection Timeline

Server, phone A, and laptop B all hold `note-42` at version 5. A `DELETE`s, server physically deletes; B goes online later and pushes v5. Draw the timeline, pinpoint what causes resurrection, and show how a version-6 tombstone prevents it.

### Exercise 2 — Missing or Deleted?

Compare two snapshots: A lacks `note-42`, B has `note-42`. List at least four reasons A might lack the record and explain why blind union or intersection fails.

### Exercise 3 — Designing a Tombstone

Propose a tombstone schema containing `tenantId`, `objectId`, `generation`, `revision`, `deleteOperationId`, `deletedAt`, and sync-cursor fields. Indicate which fields need not hold raw PII.

### Exercise 4 — Stale Update After Delete

`note-42` has tombstone revision 19; a client sends an `UPDATE` based on revision 18. Write the CAS predicate and conflict response so the client never re-upserts.

### Exercise 5 — Concurrent Delete and Edit

A and B share base revision 18; A `DELETE`s while B `EDIT`s offline. Compare delete-wins, update-wins, and manual conflict resolution, noting UX consequences of each.

### Exercise 6 — Vector Clocks

Base `{A:2,B:4}`. A `DELETE`s to `{A:3,B:4}`; B `UPDATE`s to `{A:2,B:5}`. Prove they are concurrent and propose a business merge rule.

### Exercise 7 — Clock Skew

`DELETE` occurs at 09:00 on A; B pushes v5 with B's clock 2 hours fast. Explain why LWW using client `updatedAt` can resurrect the stale copy.

### Exercise 8 — Generations for Recreation

`note-42` generation 1 is deleted. Design an explicit `RECREATE` transitioning to generation 2 with permission and operation IDs. How do you reject a laptop still carrying generation 1?

### Exercise 9 — Push Idempotency

A sends `DELETE` operation `del-5501`; the server commits, yet the HTTP response is lost. A retries with the same `operationId`. How do you avoid creating a second revision or delete event?

### Exercise 10 — Pull Checkpoints

A client receives `UPDATE E1` and `DELETE E2` and crashes. Construct two histories: (a) cursor saved before `E2` skips `DELETE`; (b) atomic apply+cursor or safe replay.

### Exercise 11 — Preventing Echoes

A client pulls `DELETE` from the server and its local store queues a fresh outbox `DELETE`. Explain the loop and how to separate user-originated mutations from remote applies.

### Exercise 12 — Too Stale: Mandatory Full Resync

The server keeps 30 days of change feeds; a laptop returns after 90 days offline still holding `note-42`. Design `SYNC_CURSOR_EXPIRED`, snapshot bootstrapping, and conflict review for local edits.

### Exercise 13 — Tombstone GC

`DELETE` on Day 1, tombstone TTL on Day 8, device returns on Day 30. Show when stale copies could be accepted again and specify requirements on `minimumAcceptedEpoch` or version floors.

### Exercise 14 — Snapshot Bootstrap

A client downloads a multi-page full snapshot while the server processes `DELETE`s. Design snapshot tokens and change-log catch-up so deleted records are never retained.

### Exercise 15 — Membership

A device offline for 18 months stalls tombstone GC. Propose an active-device registry, revocation/expiration, full resync, and limits of wiping copies on offline devices.

### Exercise 16 — Cassandra Repair

`RF=3`: A and B receive `DELETE` while C is offline. Tombstones are purged before C is repaired. Trace the zombie-data scenario, the role of `gc_grace_seconds`, and the repair runbook.

### Exercise 17 — CouchDB

Explain the roles of `_id`, `_rev`, and `_deleted` in document replication, and why `purge` is not a default conflict-resolution tool while offline replicas remain.

### Exercise 18 — MongoDB CAS

Design an `updateOne` filtering on `revision=18, generation=1, deleted=false` and mutating to tombstone `rev=19`. Why must `upsert=true` never be used blindly for incoming stale edits?

### Exercise 19 — MongoDB Change Streams

A consumer goes offline longer than the resume-token window. Propose how to re-bootstrap a read model or mobile sync without missing `DELETE`s.

### Exercise 20 — DynamoDB

Design an `UpdateItem` with `ConditionExpression` checking `revision`, `deleted`, and `generation`. Explain why TTL tombstones alone do not stop stale offline upserts after expiration.

### Exercise 21 — Redis Cache

MongoDB deleted `note-42` at revision 19 while Redis held `rev=18`. After invalidation, a delayed `UPDATE` event for `rev=18` arrives. Design versioned caching so stale content never reappears.

### Exercise 22 — Search Projections

Event `E19 DELETE` processes before `E18 UPDATE`. Write consumer logic using a high-watermark to drop `E18`, and explain what breaks if version metadata is wiped after deletion.

### Exercise 23 — Relationship Removal

`user-B` is removed from `doc-42`'s collaborator list, yet a stale `user_documents` index still lists it. Why must you never rely solely on the index and instead check authorization on the read path?

### Exercise 24 — Outbox/Inbox

Source `DELETE` commits, yet the app crashes before publishing the event. Design a transactional outbox and idempotent inboxes for search indexes, caches, and mobile feeds.

### Exercise 25 — Attachment Cleanup

`note-42` is deleted, its old attachment path is reused in a new generation, and a delayed cleanup job runs late. Design immutable attachment keys or conditional deletes so new files are never erased.

### Exercise 26 — Backup Restores

Day 1 backup holds a `LIVE` note, Day 3 `DELETE`s it, Day 5 restores Day 1. Write a restore protocol replaying delete logs, verifying revision floors, and gating reads/writes until reconciliation completes.

### Exercise 27 — Erasure and Offline Clients

A user requests personal data deletion while an offline laptop retains a copy. State what the server controls, what cannot be guaranteed instantaneously, and a payload-free tombstone schema.

### Exercise 28 — Schema Evolution

Client v1 sends a whole-document `PUT` lacking `deleted`/`generation`; server v3 requires `baseRevision` and `operationId`. Design version negotiation so legacy clients cannot resurrect deleted data.

### Exercise 29 — Multi-Region Testing

Region A `DELETE`s `note-42` while partitioned Region B `UPDATE`s the same note. Design the conflict policy and identify why both regions cannot simultaneously always ACK locally and guarantee instant global delete-wins.

### Exercise 30 — Incident Investigation

A note deleted on Day 3 reappears on Day 10. Write an investigation plan covering audit logs, `operationId`, tombstone age, offline clients, change feeds, caches/search, backup restores, and remediation policies.

### Exercise 31 — Complete Sync API Contract

Design push/pull endpoints covering `clientEpoch`, `operationId`, `baseRevision`, `generation`, tombstones, saved outcomes, opaque cursors, expired-cursor errors, full resync, authorization, and retention.

### Exercise 32 — Offline-First System Design

A task-management product has 500,000 devices, up to 90 days offline, concurrent document edits, soft deletes, relationship removals, and compliance erasure. Design:

1. Authoritative NoSQL store and data model.
2. Client outbox/inbox and stable operation IDs.
3. Revision/vector/causal metadata and conflict policies.
4. Tombstone schema, deletion propagation, and restore-as-new.
5. Change feeds/checkpoints and snapshot bootstrapping.
6. 90-day offline policy, expired cursors, and full resync.
7. Conditional tombstone GC and version/floor checks on restore.
8. Version-guarded search, cache, and projection invalidation.
9. Security/authorization and erasure lifecycle.
10. Fault injection, metrics, and incident runbooks.

"Run `DELETE` in the database and sync both ways" is never enough: prove that **stale copies cannot be accepted after a deletion decision**, even with offline devices or late-arriving consumers.

---

**Conclusion:** Bidirectional synchronization is not copying surviving records between two stores; it is **exchanging changes carrying identity, versions, and conflict-resolution rules**. For `DELETE` operations, mere absence of data cannot distinguish "never existed" from "already deleted." **Tombstones, delete events, and causal/version metadata** retain the evidence needed to reject stale updates, while **operation IDs and atomic checkpoints** defend against retries, crashes, and duplicate deliveries. When `DELETE` races against `EDIT`, applications must explicitly choose **delete-wins, update-wins, or manual resolution**—never trusting client clocks or arbitrary LWW as business truth. **Tombstone garbage collection is safe only when no valid path remains for stale copies to re-enter**, typically requiring managed membership, minimum sync epochs, version floors, and full resyncs for long-offline devices. NoSQL systems like Cassandra, CouchDB, MongoDB, and DynamoDB differ in replication and deletion mechanics, while caches, search indexes, and backups each demand separate verification. A sound design protects the entire lifecycle **delete → propagate → reconcile → retain/GC → restore/recover**, ensuring a stale copy resurfacing days later never turns into an unauthorized restoration of deleted data.
