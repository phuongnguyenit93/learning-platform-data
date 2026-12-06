# Initial Data Sync Followed by Continuous Change Capture Without Gaps

## 1. Problem Statement: Copying 20 Million Records While Users Keep Writing

A Java order-management application uses **MongoDB** as its authoritative data source. The engineering team wants to build a **search read model** on Elasticsearch/OpenSearch to search orders by status, customer, and keywords. The source store holds millions of documents; the initial copy takes several hours. Meanwhile, users continue creating, updating, cancelling, and deleting orders.

If you merely do:

~~~text
1. Query all of MongoDB.
2. Write everything into the search index.
3. Turn on change stream / CDC.
~~~

then an order created **after the scanner already passed its position yet before CDC started** may never reach the search index. A deleted order may be written back by an old snapshot, causing **data resurrection**.

This is the problem of **initial load / backfill / snapshot and continuous change data capture (CDC) without creating gaps**. It differs from the simple task of "reading 100 documents and inserting them into another store".

In the **Change and Data Synchronization** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, learners already have context on accessing NoSQL document, key–value, wide-column, and graph models in Java—especially MongoDB, Redis, Cassandra, and Neo4j. This lesson connects those drivers to principles of **data accuracy, ordering, recoverability, and observability** when copying data into a derived store.

### 1.1. Learning Objectives

After this lesson, you can:

- Explain why **snapshot first, CDC afterward** can miss writes, and why CDC before backfill requires appropriate buffering/retention.
- Design sync boundary `W0`, source checkpoints, replay windows, and cutover frontier `Wcut`.
- Distinguish **at-least-once**, **zero missed changes**, **no revision regression**, and **end-to-end exactly-once**.
- Implement monotonic revisions, idempotent projections, and tombstones so stale data never overwrites newer data.
- Apply MongoDB change streams, resume tokens, and the Java driver appropriately; understand the limits of `fullDocument=UPDATE_LOOKUP`.
- Compare snapshot + CDC against outboxes, Debezium/Kafka, Cassandra CDC, Neo4j CDC, and change streams/feeds of other stores.
- Build crash-recovery procedures, checkpoint-gap defenses, delete detection, and zero-lost-write cutovers.
- Write concurrent timeline tests and **GO/NO-GO** criteria before switching read routing.

> **Key invariant:** After backfill and catch-up reach a verified source boundary, every authoritative change within that scope must **be reflected accurately or logged as an explicit exception for repair**, including **INSERT, UPDATE, REPLACE, and DELETE**. Sync verification must never rely solely on "both stores have the same document count".

## 2. Distinguishing Snapshots, Change Streams, Event Logs, and Read Models

### 2.1. Components

| Component | Role | What It Does Not Guarantee By Itself |
|---|---|---|
| **Source of truth** | Decides authoritative state for each entity | Does not automatically sync read models |
| **Initial snapshot** | Enumerates baseline state during a phase | Does not cover writes arriving after its cut |
| **CDC/change stream** | Emits source changes and resumable positions | Does not retain events infinitely or enforce global order by default |
| **Durable buffer/log** | Holds changes while snapshot runs and supports replay | Does not validate event schema correctness |
| **Projector/indexer** | Applies snapshots/deltas to destination store | Cannot tell newer/older events apart without revisions |
| **Checkpoint** | Durably processed source position | Does not reflect destination state if saved out of order |
| **Read routing/alias** | Determines which target serves users | Does not catch up lag or repair corrupted data |

### 2.2. Sample Architecture

~~~mermaid
flowchart LR
    API["Java Order Service"]
    SRC[("MongoDB Orders\nauthoritative source")]
    SNAP["Snapshot reader\nstable pagination"]
    CDC["Change stream / Outbox\nsource cursor"]
    LOG[("Durable change log\nsufficient retention")]
    APPLY["Java Projector\nrevision guard + delete"]
    DST[("Search index v2\nread model")]
    READ["Search API\nread alias"]
    API --> SRC
    SRC --> SNAP --> APPLY
    SRC --> CDC --> LOG --> APPLY
    APPLY --> DST --> READ
~~~

Here the **snapshot** pipeline and **change** pipeline can overlap. Crucially, both paths must share rules for **document ID, source revision, deletes, and idempotency** so an old snapshot never overwrites a newer event.

### 2.3. An Example Event

~~~json
{
  "eventId": "evt-9c71",
  "aggregateType": "Order",
  "tenantId": "t01",
  "aggregateId": "O-108",
  "sourceRevision": 42,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T09:10:00Z",
  "schemaVersion": 3,
  "snapshot": {
    "status": "PAID",
    "totalMinor": 255000,
    "customerId": "C-19"
  }
}
~~~

Values are illustrative. `sourceRevision` must be **issued by the business source** monotonically per aggregate (or by equivalent source ordering rules); never use consumer processing time as `sourceRevision`.

If an event holds only a delta (such as `INCREMENT` or `ADD_TAG`), never blindly apply "keep highest revision": missing an intermediate revision drops an effect. Explicitly specify whether events are **full-state snapshots** or **deltas**.

## 3. Three Data Races That Break Snapshot–CDC Sync

### 3.1. Race A: Starting CDC Too Late

~~~mermaid
sequenceDiagram
    participant S as Source DB
    participant B as Snapshot reader
    participant C as CDC consumer
    participant D as Destination
    B->>S: Scan snapshot pages
    S-->>B: Page containing Order A
    S->>S: Create Order B (behind scanned region)
    B->>D: Write Order A, ... to destination
    Note over S,C: CDC opens only after snapshot ends
    C->>S: Start change stream from now
    Note over D: Order B can be missed forever
~~~

The system can run with zero exceptions, nearly matching record counts, and nobody notices immediately. Never treat "snapshot job succeeded, then CDC job succeeded" as proof of **zero gaps**.

### 3.2. Race B: Stale Copy Arrives After Newer Change

~~~text
t0: Source O-108 rev 41 = PENDING.
t1: Snapshot reader fetches rev 41, sends slowly.
t2: Source commits rev 42 = PAID.
t3: CDC event rev 42 applies to destination.
t4: Snapshot rev 41 arrives at destination and overwrites.

Wrong outcome without revision guard:
    Destination rev 41 = PENDING.
~~~

Race B cannot be solved merely by "starting CDC first" if snapshot and live events can both write to the same destination. They must share **version arbitration rules** or a strict phase-separated backfill/catch-up protocol.

### 3.3. Race C: Deletion During Scan

~~~text
t0: Snapshot already read O-108 rev 41.
t1: Source DELETEs O-108 at rev 42.
t2: CDC processes DELETE at destination.
t3: Stale snapshot rev 41 writes O-108 back.
~~~

Without a **tombstone/DELETE version**, a deleted item can "resurrect". Furthermore, for source deletes, a current GET returning "not found" does not always tell you **which revision performed the deletion**; designs must retain deletion traces across the replay horizon.

### 3.4. Issue Classification Table

| Symptom | Typical Cause | Safeguard |
|---|---|---|
| New orders missing at destination | CDC started after snapshot gap | Capture-before-snapshot / consistent snapshot watermark |
| Destination state regressed | Stale snapshot/retry wrote after newer event | Source revision guard or semantics-preserving merge |
| Deleted orders reappear | `DELETE` lacks tombstone/version guard | Durable deletion protocol |
| Duplicate entities at destination | Random ID per replay | Stable destination ID and idempotent mutations |
| Snapshot complete yet destination lags | Consumer hasn't reached checkpoint | Inspect source/target watermarks and DLQ |
| Equal counts yet different data | One item missing, one extra, wrong version | Reconcile by ID, version, hash, deletes |
| CDC stops after days | Resume token/offset exceeded retention | Detect gap, re-snapshot per protocol |

**The goal of a proper protocol is eliminating A, B, and C together**, not just patching startup timing.

## 4. Semantics of "Zero Missed Changes"

### 4.1. Zero Missed Changes Does Not Mean Processing Each Change Only Once

With real brokers/CDC, **at-least-once + idempotency** usually fits:

~~~text
Change E is detected
  -> consumer writes to destination store
  -> consumer dies before checkpoint
  -> E is replayed
  -> projector safely handles E as duplicate
~~~

An event can be **delivered and attempted multiple times**, yet the goal at the destination is **the exact single business version**, with zero duplicated side effects. "Exactly-once" must state its **concrete boundary**: a broker can offer transaction mechanics for certain flows, yet never automatically gives one atomic commit spanning MongoDB, Redis, Cassandra, Neo4j, and search stores.

### 4.2. Four Distinct Criteria

1. **Coverage (no misses):** changes within the source boundary are propagated or logged as exceptions.
2. **Ordering/version correctness:** stale events never overwrite newer ones; deltas never lose sequence continuity.
3. **At-least-once recoverability:** crashes/restarts do not drop a received event before destination writes succeed.
4. **Visibility/freshness:** after the destination acknowledges a write, can readers see it immediately, and is lag within SLO?

An Elasticsearch Bulk API returning success before search refreshes is a **visibility** concern, not automatically a coverage bug. Conversely, an event lost across a snapshot/CDC gap cannot be cured by `refresh=true`.

### 4.3. Read Model Invariants

A contract might read:

~~~text
For every entity (tenantId, id):
  destination.sourceRevision must never regress;
  a confirmed source DELETE must not be undone
      by any older snapshot/event;
  duplicate event delivery must not duplicate effects;
  after target reaches watermark W,
      all applicable source changes <= W are reflected,
      subject to explicit and audited exceptions.
~~~

Across multiple partitions/shards, `W` may be a **vector of checkpoints**, not one global scalar. Never compare LSNs/offsets across two partitions as if they shared one total order.

## 5. Two Common Initial Sync Strategies

### 5.1. Strategy A — Take a Consistent Snapshot at W0, Then Emit CDC from W0

~~~text
Source logical timeline:
      --- before W0 ---|W0|--- changes after W0 --->

Initial snapshot:
      read state at exact W0

CDC:
      replay all changes after W0

Destination:
      snapshot(W0) + CDC(>W0)
~~~

This is the cleanest model to reason about: one **consistent snapshot at a commit point** and a change log readable from **that same point**. Yet it works only if the product's snapshot mechanism and CDC cursor guarantee a **linked boundary**. A Java wall-clock timestamp paired with an ordinary `find()` does not form a snapshot at the same boundary.

CDC connector technologies have specific snapshot modes and handoff protocols (e.g., Debezium connectors for supported sources). Never assume all MongoDB/Cassandra/Neo4j drivers support multi-hour snapshot transactions tightly bound to log cursors.

### 5.2. Strategy B — Capture Changes First, Scan Source Next, Then Replay Overlap

An application-level option often easier to deploy is **capture-before-scan**:

~~~mermaid
sequenceDiagram
    participant S as Source
    participant C as CDC capture
    participant L as Durable log
    participant B as Snapshot backfill
    participant D as Destination v2
    C->>S: Register change feed from valid boundary W0
    S-->>C: Stream/offset ready
    C->>L: Persist changes starting from W0
    Note over C,L: Retention and checkpoint active
    B->>S: Scan entities by stable key
    S-->>B: Rows from varying moments in time
    B->>D: Apply snapshot with sourceRevision
    L->>D: Replay changes after W0 (including DELETE)
    Note over D: Version guard protects overlap
~~~

When choosing B, critical conditions apply:

- Capture/stream must **actually be running or have its replayable position durably locked before scanning begins**. Merely instantiating a Java `MongoChangeStreamCursor` without securing a valid stream/offset is insufficient.
- Source and change log must **cover all relevant mutations**, including deletes and key/identity renames. If secondary tables or out-of-band updates bypass CDC, copies will still miss data.
- Snapshot scan must **cover the entire valid keyset**: iterate keyset by immutable ID, avoid `skip` on mutating sets, and plan for records whose keys can change.
- **Backfill and replay must never overwrite versions unconditionally.** Even if snapshot reads after event 50 committed, its apply may race ahead of or behind event 49 over the network.
- Durable CDC buffer must have capacity/retention covering backfill time plus lag and recovery time; if changes are lost before replay, **you cannot claim zero gaps**.

Advantage: avoids locking writes for hours. Trade-off: requires a durable log, versioning/tombstones, an overlap window, and an auditable catch-up step.

### 5.3. Why "Scan First, Then Find `max(updatedAt)`" Fails

A flawed implementation:

~~~text
Scan all rows;
SELECT max(updatedAt) from results;
CDC WHERE changedAt > maxUpdatedAt.
~~~

Problems:

1. Clocks across multiple writers skew; timestamps collide.
2. `updatedAt` is not guaranteed to update on every business operation.
3. `DELETE` removes the row, leaving no timestamp to read.
4. A row with a far-future/high `updatedAt` scanned early pushes the watermark past other mutations.
5. Using `>` instead of `>=` skips same-timestamp events; switching to `>=` still does not fix unordered gaps.

Use **log positions, resume tokens, transaction commit markers, or source-specific protocols** as replay boundaries; timestamps aid observability, not capture guarantees.

### 5.4. You Don't Have to Freeze Writes Under the Right Protocol—Just Define Limits

Sometimes a source lacks replayable change logs or retention is too short. Three honest options then remain:

| Option | Trade-off | Precondition |
|---|---|---|
| Capture-before-scan + replay | Adds log/consumer; avoids halting all writes | Log retained long enough; accurate versions/tombstones |
| Connector-supported consistent snapshot + CDC handoff | Cleaner protocol; needs compatible feature/version | Source and connector truly support it |
| Controlled write pause / dual-write during cutover | Availability impact or deployment complexity | Acceptable maintenance window or routing policy |

Never advertise "zero downtime and zero missed writes" when you actually just ran a single full scan and started a change stream at the end.

## 6. Watermarks, Replay Horizons, and Checkpoints

### 6.1. Three Distinct Marks

| Mark | Meaning | Example |
|---|---|---|
| `W0` | Source position covered by CDC before snapshot | Valid resume token/LSN/offset |
| `WscanEnd` | When the source scan job completed | Observation timestamp; **not** automatically a commit position |
| `Wcut` | Source change frontier target must finish applying before cutover | Offset vector or verified commit position |

With an 8-partition broker, `Wcut` might be:

~~~json
{
  "topic": "orders-changes",
  "partitions": {
    "0": 1201,
    "1": 998,
    "2": 1510
  }
}
~~~

Only 3 partitions are shown for brevity; real records must include the full partition range. **Never compare partition 0's offset 1201 against partition 2's offset 1510** to conclude partition 0 is "behind".

### 6.2. Checkpoints Must Point to Durably Applied Regions

Basic safe pipeline:

~~~text
Read CDC event E
  -> Validate schema/tenant/revision
  -> Apply to destination (or classify safe stale/duplicate)
  -> Confirm destination outcome at required guarantee
  -> Persist/commit checkpoint covering E
~~~

Saving the checkpoint **before** destination writes creates permanent holes on crashes. Writing destination then dying before checkpoint replays E: that is why **idempotency** is mandatory.

### 6.3. Unordered Workers Need a "Contiguous Ack Frontier"

Suppose one partition has offsets:

~~~text
100: APPLIED
101: APPLIED
102: RETRY_PENDING
103: APPLIED
104: APPLIED
~~~

The safe prefix checkpoint is **101**, not 104. You can track 103–104 in an ack bitmap/ledger, yet never "commit the highest seen offset" while 102 remains unresolved.

If broker commits represent the **next offset to read**, convert conventions consistently (e.g., committing 102 means 0..101 are processed). Define "last processed" vs. "next to process" clearly to prevent off-by-one bugs.

### 6.4. Backfill Checkpoints Differ from CDC Checkpoints

A job status record might look like:

~~~json
{
  "jobId": "orders-search-v2-rebuild",
  "snapshot": {
    "partition": "tenant-bucket-03",
    "lastScannedKey": "t01|O-24000",
    "completedPartitions": 17
  },
  "cdc": {
    "startedAt": "opaque-source-position-W0",
    "lastApplied": "opaque-source-position-W17",
    "bufferHealthy": true
  },
  "target": {
    "indexGeneration": "orders-v2",
    "schemaVersion": 3
  }
}
~~~

Strings like `opaque-source-position-W0` are purely **illustrative placeholders**, not directly usable resume tokens. Never serialize a MongoDB resume token into a homemade string and expect MongoDB to parse it back; preserve BSON/offset structure and driver protection rules.

**Snapshot cursors and CDC cursors must be checkpointed separately**: finishing the backfill scan does not mean CDC finished applying. Conversely, CDC replay may advance far ahead while backfill is still running.

### 6.5. Source Log Retention Budget

~~~text
Required replay horizon >
  expected snapshot duration
  + worst credible consumer interruption
  + catch-up time
  + operational recovery margin
~~~

This is a planning inequality, not an absolute guarantee formula. If change streams rely on the oplog and peak-hour churn invalidates the token before the snapshot completes, increase capacity/retention or **persist events into a separate durable buffer** as soon as captured. Lost log segments cannot be cured by retrying the same resume token forever.

### 6.6. Metadata Worth Retaining for Recovery

| Field | Role |
|---|---|
| Job/generation ID | Prevents cross-writing old/new indexes |
| Source namespace & schema version | Identifies collection/table/topic |
| Source resume position/partition offsets | Resumes without gaps |
| Last completed snapshot key/chunk | Safe backfill restart |
| Applied revision/fingerprint per entity | Blocks stale/duplicate writes |
| Delete tombstones/versions | Prevents resurrection |
| Pending failures/DLQ references | Avoids hiding failing data |
| Mapping/transformer version | Ensures replays use consistent semantics |

Checkpoints can contain sensitive tokens or internal identifiers; restrict permissions/encrypt and avoid dumping entire records into application logs.

## 7. Establish Stable Identities and Source Revisions Before Copying

### 7.1. Destination IDs Must Stay Fixed Across Runs

~~~text
source business key: (tenantId="t01", orderId="O-108")
destination ID:    encode("t01", "O-108")
~~~

Encoding must prevent collisions across components. Never use naive string concatenation if data can contain unescaped delimiters; use **length-prefixing**, canonical encoding, or a domain-separated hash on normalized inputs.

Generating a new UUID per retry makes it impossible to tell which event replaces which record and breaks reconciliation.

### 7.2. Revisions Must Increment Inside Valid Source Transactions

Document example:

~~~json
{
  "_id": "t01|O-108",
  "tenantId": "t01",
  "orderId": "O-108",
  "revision": 42,
  "status": "PAID"
}
~~~

When changing status:

~~~text
WHERE _id = ... AND revision = 42
SET status = SHIPPED, revision = 43
~~~

A **conditional update** at the source ensures two writers cannot both claim revision 43 with different payloads. If using an outbox, the state mutation and event must be written within **the same appropriate transaction boundary** or via CDC from authoritative mutations.

### 7.3. Never Use Search Engine Versions as Source Versions

| Type | Purpose | Stable Across Index Rebuilds? |
|---|---|---|
| `sourceRevision` | Business order per aggregate | Yes, if durably issued by source |
| Elasticsearch `_seq_no/_primary_term` | OCC within one physical index | Does not carry over verbatim to a new index |
| MongoDB change-stream resume token | Position in stream | Not a per-entity business revision |
| Kafka offset | Position in one partition | Not a cross-entity/cross-partition revision |
| Java timestamp `System.currentTimeMillis` | Time observation | Does not guarantee commit order |

If the source schema cannot be altered to carry a revision, you can use a **source/CDC-provided ordering token** with a proven single-writer/per-key protocol or re-hydrate from current source state. Yet comparing opaque tokens as increasing numbers is not always valid; check connector properties carefully.

### 7.4. A Newer Revision Does Not Automatically Permit Applying Gapped Deltas

~~~text
rev 42: SET status=PAID (full snapshot)
rev 43: ADD_TAG priority (delta)
rev 44: SET status=SHIPPED (delta)
~~~

If the projector sees rev 42 and then rev 44, "picking revision 44 because it's higher" drops the tag from rev 43. Three paths:

1. Emit only **full snapshots** for read models and apply latest-state with revision guards.
2. Preserve per-key event sequences, detect gaps, and replay all deltas.
3. On a gap, fetch **canonical current state** from the source and rebuild the document at the read-time revision.

Choose one path and test it before running backfill.

## 8. `DELETE`, Tombstones, and Identity Changes

### 8.1. Why Are Deletes Harder Than Upserts?

With `UPSERT`, the new snapshot usually carries `revision`. With physical `DELETE`, no source document remains from which to read the delete's version. If an older consumer replays a prior `UPSERT` after the destination's tombstone expired, data can reappear.

Event contract:

~~~json
{
  "eventId": "evt-9c72",
  "tenantId": "t01",
  "aggregateId": "O-108",
  "sourceRevision": 43,
  "operation": "DELETE",
  "schemaVersion": 3
}
~~~

The projector can store state:

~~~json
{
  "tenantId": "t01",
  "orderId": "O-108",
  "sourceRevision": 43,
  "deleted": true
}
~~~

and ensure user queries filter `deleted=false`. Another design physically deletes the index document while keeping a tombstone in a **durable source/ledger** long enough to block replays; the choice depends on search/index semantics, privacy policies, and retention.

### 8.2. "Renaming an ID" Is Often Old Delete + New Insert

If the source allows changing a business key used as destination ID (e.g., transferring an order to another tenant per policy), one mutation effectively does:

~~~text
DELETE old destination ID
UPSERT new destination ID
~~~

If CDC sees only the post-change document without the old key, the old destination ID can linger forever. Capture sufficient **before-key / change semantics**, or forbid mutating primary keys by using an immutable technical ID separate from business attributes.

### 8.3. TTL and Hard Deletes Are Also Changes That Must Be Captured

TTL-bound documents can vanish without passing through the Java application service. If destinations must reflect those deletions, verify **whether CDC emits delete events for TTL/compaction** in your exact product; if not, use tombstone/retention reconciliation or matching TTL rules at the destination.

For privacy-mandated deletions, tombstones may still carry metadata; design minimal version markers that satisfy deletion and retention policies without violating privacy rules.

### 8.4. Testing `DELETE` Between Backfill and Catch-Up

~~~text
Given:
    Source A rev10 exists; snapshot reader fetches rev10.
When:
    Source DELETEs A rev11; CDC captures event.
    CDC delete applies before snapshot rev10.
    Snapshot rev10 arrives at destination afterward.
Then:
    A must NOT appear as active.
    Destination/ledger still knows rev11 beats rev10.
~~~

Verifying that the delete event was merely sent is insufficient; tests must intentionally invert the **apply** order of snapshot and CDC.

## 9. MongoDB Change Streams in Java: Resumable Change Tracking

### 9.1. What Do Change Streams Provide?

MongoDB Change Streams monitor changes on a collection/database/deployment within supported scopes, emitting events like `insert`, `update`, `replace`, and `delete`. On a properly configured replica set/sharded cluster, the Java Sync Driver supports `watch()` and `resumeAfter(...)`.

Change event shape:

~~~json
{
  "_id": {"_data": "opaque-resume-token-from-server"},
  "operationType": "update",
  "ns": {"db": "orders_db", "coll": "orders"},
  "documentKey": {"_id": "t01|O-108"},
  "updateDescription": {
    "updatedFields": {"status": "PAID", "revision": 42}
  }
}
~~~

JSON is illustrative. **Resume tokens are opaque**: never construct `_data` yourself or assume arithmetic ordering from token contents. Under sharding, rely on MongoDB's scoped stream ordering semantics rather than inventing a global integer offset.

### 9.2. `fullDocument=UPDATE_LOOKUP` Is Not the After-Image of That Exact Event

On `update`, `ChangeStreamDocument.getFullDocument()` can be null unless the right mode is enabled. `FullDocument.UPDATE_LOOKUP` tells the server to look up the current document after the update, yet if another mutation occurred meanwhile, the looked-up document **may be newer than the state at event time**, or absent if already deleted.

Therefore:

- Never pin event 41's source revision onto a lookup document already carrying revision 42.
- If event-accurate after-images are needed, inspect MongoDB **pre/post images** per version, enablement options, retention, and cost.
- For current-state projections, you can hydrate from source by key and apply the latest full snapshot with a revision guard.
- For `delete`, use `documentKey` and tombstone/version protocols rather than expecting a document in `fullDocument`.

### 9.3. Java Code: Capturing to a Durable Journal

Example using **MongoDB Java Sync Driver**. Every event is durably persisted before the checkpoint advances past its token.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.ChangeStreamIterable;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.BsonDocument;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

public final class MongoChangeCapture {
    public interface DurableJournal {
        // Must persist event/position durably:
        // checkpoint must never advance ahead of durable events.
        void appendThenCheckpoint(
                ChangeStreamDocument<Document> event
        ) throws Exception;

        BsonDocument lastSafeResumeToken();
    }

    private final MongoCollection<Document> source;
    private final DurableJournal journal;

    public MongoChangeCapture(
            MongoCollection<Document> source,
            DurableJournal journal
    ) {
        this.source = source;
        this.journal = journal;
    }

    public void capture() throws Exception {
        ChangeStreamIterable<Document> stream = source.watch()
                .fullDocument(FullDocument.UPDATE_LOOKUP)
                .maxAwaitTime(1, TimeUnit.SECONDS);

        BsonDocument token = journal.lastSafeResumeToken();
        if (token != null) {
            stream = stream.resumeAfter(token);
        }

        try (MongoChangeStreamCursor<
                ChangeStreamDocument<Document>> cursor =
                     stream.cursor()) {
            // W0 must be established/recorded validly
            // BEFORE the snapshot reader begins.
            while (!Thread.currentThread().isInterrupted()) {
                ChangeStreamDocument<Document> event =
                        cursor.tryNext();
                if (event == null) {
                    continue;
                }
                journal.appendThenCheckpoint(event);
            }
        }
    }
}
~~~

**This is only a capture worker**; it does not establish `W0` by itself. When no persisted token exists yet, the app must use a MongoDB/connector-supported startup protocol verifying a **valid replay position before scanning**. Depending on version/driver, post-batch resume tokens exist after empty batches; check the exact API and test against the server. Never fabricate tokens from the Java clock or guessed `ObjectId`s.

`appendThenCheckpoint` is safe only if the journal implements **atomic durable append + checkpoint, or checkpoints strictly after durable append**. The interface itself creates no transaction. Crashing after append before checkpoint produces replay duplicates—consumers must be idempotent; checkpointing before append loses events.

### 9.4. Never Leave a Cursor Sitting Idle Throughout the Scan

Wrong:

~~~text
Open change stream cursor.
Leave it idle for 6 hours while scanning the entire source.
Start reading events afterward.
~~~

An open cursor **is not a durable infinite buffer**. Event history still depends on oplog/log retention, liveness, and resume validity. You must run an **actively consuming capture loop persisting events** to a journal before scanning, or use a source/connector mechanism guaranteeing continuous replay from `W0` across the entire scan.

Measure `CDC capture rate`, journal bytes/backlog, oldest unapplied event age, snapshot pages/minute, retention horizon, and catch-up duration. If the backlog grows unboundedly, adding another `while(true)` loop fixes nothing; scale buffering/capacity, speed up scans, or revise the plan.

### 9.5. Resuming After Restart and Expired Tokens

~~~text
Crash:
  persisted journal event E with token T
  checkpoint T safely persisted

Restart:
  stream.resumeAfter(T)
  capture after T
~~~

If a worker dies **before** checkpointing T after persisting E, resuming from the older token replays E as an acceptable duplicate provided the journal/projector is idempotent. If checkpoint T was written **before** E became durable, E is lost.

When the resume token is no longer in the oplog/history or the stream hits `invalidate` making `resumeAfter` unsuitable, never retry forever. In some contexts `startAfter` works if supported, yet scope and consistency must still be checked. If continuity cannot be proven: **mark `GAP_DETECTED`, block cutover, and re-snapshot/reconcile**.

### 9.6. Pre/Post Images and Removed Fields

`updateDescription.updatedFields` is not a full snapshot. It may hold only a few fields, and changes may also carry `removedFields` or other metadata. When projections need full documents, obtain an accurate after-image, apply deltas in strict order, or hydrate the canonical source with guards.

Every event must pass through a versioned schema transformer: MongoDB `ObjectId`, `Date`, `Decimal128`, null/missing fields, and nested arrays have semantics distinct from Redis, Neo4j, Cassandra, or search indexes. Never copy secrets/PII merely because they existed in BSON.

## 10. Snapshot Reader in Java: Scanning by Stable Keys

### 10.1. Keyset Scan on Immutable `_id`

Example collection with an immutable, properly indexed **String `_id`**. Instead of large `skip`s:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public final class OrderSnapshotReader {
    private final MongoCollection<Document> source;

    public OrderSnapshotReader(MongoCollection<Document> source) {
        this.source = source;
    }

    public void scanAll(
            Consumer<List<Document>> durableSink
    ) {
        String lastId = null;
        final int pageSize = 250;

        while (true) {
            var filter = lastId == null
                    ? new Document()
                    : Filters.gt("_id", lastId);

            List<Document> page = source.find(filter)
                    .sort(Sorts.ascending("_id"))
                    .limit(pageSize)
                    .into(new ArrayList<>());
            if (page.isEmpty()) {
                break;
            }

            // In real applications: durable sink must
            // apply version guard and commit checkpoint.
            durableSink.accept(page);
            lastId = page.get(page.size() - 1)
                    .getString("_id");
        }
    }
}
~~~

**Limitations of this example:**

- Multiple ordinary `find()` queries **do not form a consistent snapshot at the same transaction timestamp**. This pattern serves **capture-before-scan + replay overlap** only.
- A document inserted with an `_id` smaller than `lastId` after the scan passed may not be scanned. **CDC from `W0` must capture that insert**.
- If `_id` spans mixed types or can mutate, comparison order and pagination assumptions break; use a different codec and keyspace.
- If `durableSink.accept(page)` merely enqueues into RAM and returns, advancing `lastId` loses pages on a crash. Save the **last durable page checkpoint** only after destination writes acknowledge durability.
- When restarting and re-scanning a page, the projector must be idempotent. A `Consumer` declares no checked exceptions; production code should handle exceptions, cancellation, and backpressure.

### 10.2. Why Does `skip/limit` Create Holes?

~~~text
Page 1: skip 0, limit 100
Page 2: skip 100, limit 100
~~~

If a document before position 100 is deleted between pages, offsets shift and a document gets skipped. New inserts near the front cause documents to repeat. Large `skip` values also incur heavy scan overhead.

Keyset scans reduce positional drift, yet **do not themselves create a consistent snapshot**. True coverage depends on log replay from `W0` and source identification.

### 10.3. Splitting Scan Ranges in Parallel

~~~text
Partition 0: ID in [A, G)
Partition 1: ID in [G, N)
Partition 2: ID in [N, U)
Partition 3: ID in [U, +infinity)
~~~

Each range tracks its own `lastScannedKey` and status. Ranges must partition the entire keyspace **with zero gaps** under the exact collation/encoding. Splitting by hashed routing keys does not automatically align with ranges on `_id`.

Cutover may be considered only when **all snapshot partitions** have completed and been verified. CDC positions remain independent state.

### 10.4. Do Not Stretch Snapshot Transactions Indefinitely

Some stores support snapshot isolation or consistent transactional reads, yet scanning for hours inside **one transaction** can exceed time limits, pin resources/old versions, and degrade operations. In MongoDB, verify read concerns, session/transaction lifetimes, cursor behavior, sharding, and server versions.

Do not treat `ClientSession` with `ReadConcern.SNAPSHOT` as a universal recipe to bootstrap hundreds of millions of documents. Use truly supported snapshot–CDC handoff protocols or capture-before-scan with overlap.

## 11. Replay Overlap: Older Data Must Never Beat Newer Data

### 11.1. Arbitrating by Source Revision

Suppose target currently holds `sourceRevision=42`:

| Incoming Mutation | Action for Full-State Snapshot |
|---|---|
| `revision=43` | Apply if payload passes schema/authorization |
| `revision=42`, same fingerprint | Duplicate; can no-op |
| `revision=42`, different payload | Integrity conflict; quarantine/investigate |
| `revision=41` | Skip stale; never regress |
| `revision=50`, skipping 44–49 | Can apply **if 50 is full state**; if delta, handle gap |

Never use the indexer machine's timestamp to pick winners. If the source has multiple writers, revisions must be assigned atomically/serially per aggregate.

### 11.2. Pure Java Policy Evaluator

~~~java
import java.util.Objects;

public final class ProjectionRevisionPolicy {
    public enum Decision {
        APPLY_NEWER,
        DUPLICATE,
        STALE_SKIPPED,
        INTEGRITY_CONFLICT
    }

    public static Decision classify(
            long appliedRevision,
            String appliedFingerprint,
            long incomingRevision,
            String incomingFingerprint
    ) {
        if (appliedRevision < 0 || incomingRevision <= 0) {
            throw new IllegalArgumentException("invalid revision");
        }
        if (incomingRevision > appliedRevision) {
            return Decision.APPLY_NEWER;
        }
        if (incomingRevision < appliedRevision) {
            return Decision.STALE_SKIPPED;
        }
        return Objects.equals(
                appliedFingerprint, incomingFingerprint)
                ? Decision.DUPLICATE
                : Decision.INTEGRITY_CONFLICT;
    }
}
~~~

**Warning:** this method is policy, **not atomic OCC**. If two consumers both read revision 41—one handling rev43 and one handling rev42—both may decide `APPLY_NEWER`; the slower write can regress state if the target lacks conditional/versioned writes.

### 11.3. Push the Condition Down to the Destination Server

When the destination is Elasticsearch/OpenSearch, a full-state projection can use **external source versioning** per supported API/version, or **GET current revision + conditional `_seq_no/_primary_term`** with budgeted retries. A MongoDB destination can use conditional update filters and unique IDs; DynamoDB uses `ConditionExpression`; Neo4j uses transactions/predicates within a single Cypher statement.

A pseudo-operation:

~~~text
APPLY_ATOMICALLY_IF(
    incoming.revision > stored.revision
):
    replace destination document with incoming full state
    store incoming.revision and payload fingerprint

ELSE IF incoming.revision == stored.revision:
    verify fingerprint, classify duplicate/integrity conflict

ELSE:
    reject stale mutation
~~~

**Not every store offers this primitive with the same API.** Each adapter must prove *comparing version and writing state* happen in one matching atomic boundary. "Java reads first and writes second" without a server guard still races.

### 11.4. Example Using MongoDB Conditional Replace as Target

Putting the guard in the filter:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.ReplaceOptions;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;

public final class VersionGuardedMongoProjection {
    private final MongoCollection<Document> target;

    public VersionGuardedMongoProjection(
            MongoCollection<Document> target
    ) {
        this.target = target;
    }

    public void applyNewer(
            String stableId,
            long sourceRevision,
            Document fullSnapshot
    ) {
        if (sourceRevision <= 0) {
            throw new IllegalArgumentException("revision");
        }
        Document replacement = new Document(fullSnapshot);
        replacement.put("_id", stableId);
        replacement.put("sourceRevision", sourceRevision);

        var guardedFilter = and(
                eq("_id", stableId),
                or(
                        lt("sourceRevision", sourceRevision),
                        exists("sourceRevision", false)));

        // May insert if absent. If the same _id exists
        // yet fails the guard, upsert can raise E11000.
        // Read back on E11000 to classify stale/duplicate.
        target.replaceOne(
                guardedFilter,
                replacement,
                new ReplaceOptions().upsert(true));
    }
}
~~~

Requirements for this pattern to be safe:

- **Unique `_id`** at the target, never reusing IDs for different entities.
- Every projector (snapshot, CDC, repair) must use **the same guard**. If any path executes an unconditional replace, the whole system can regress.
- If a document already exists with an equal/higher revision, the conditional filter fails to match; with `upsert(true)`, the server attempts an insert and raises a **duplicate key** error. The adapter must read back with proper consistency to classify **stale, duplicate, or integrity conflict**; never treat every E11000 as success and never retry endlessly.
- For revision 1 when the target holds a legacy document lacking `sourceRevision`, the filter permits controlled migration; do not let legacy schema writes lacking revisions overwrite arbitrarily.
- **Tombstones must be documents storing revisions** or durable version ledgers: physically deleting documents without markers lets old snapshots re-insert them.
- This example omits full retry/transactions, checksums, and chunking; it illustrates the *atomic server-side guard*.

### 11.5. Fingerprints Must Compute Over Canonical Payloads

Two messages with identical revision and semantics yet differing JSON field orders, timezone formats, or Decimal scales can yield different byte hashes. When using fingerprints:

1. Lock down a canonical data representation: field order, types, normalization, null/missing.
2. Hash precisely the fields meaningful to the projection.
3. Include schema/transformer version in the fingerprint where appropriate.
4. If hashes match yet `sourceRevision` differs, never conclude you can ignore revisions and checkpoints.

Never use Java's `Object.hashCode()` as a durable cross-language or cross-deployment fingerprint.

## 12. Phased Source-to-Destination Snapshot Protocol

### 12.1. Recommended State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> CAPTURING: Valid W0 + durable journal
    CAPTURING --> SCANNING: Snapshot partitions start
    SCANNING --> CATCHING_UP: All partition scans complete
    CATCHING_UP --> VERIFYING: Applied frontier reaches Wcut
    VERIFYING --> READY: Consistency/quality tests PASS
    VERIFYING --> REPAIRING: Gaps/mismatches/DLQ
    REPAIRING --> CATCHING_UP: Repair and replay
    READY --> CUTOVER: Switch read routing
    CUTOVER --> MONITORING: Live projection continues
    MONITORING --> FINISHED: Rollback window elapsed
    CAPTURING --> BLOCKED: History gap
    SCANNING --> BLOCKED: Source coverage unknown
    CATCHING_UP --> BLOCKED: Resume unavailable
~~~

States must be durably persisted as job/target-generation metadata, not merely a boolean inside a Java process. A restarted job must know which index/schema generation, which tokens/offsets, and which snapshot partitions have finished.

### 12.2. `PREPARED` Phase

- Provision a **new, empty physical target index/table or isolated generation**; avoid stale records lacking tombstones leaking into results.
- Define source owner, stable ID codec, source revision, delete policy, schema mapping, and allowed fields.
- Set size/time/capacity targets and retention for snapshots, change logs, and retries.
- Prepare log/error budgets, read/write permissions, TLS, metrics, DLQs, and restore strategies.
- Create migration run IDs and locks/ownership so two deployment jobs never switch targets simultaneously.

### 12.3. `CAPTURING` Phase

- Start CDC at a **valid source-replayable position** with the product's persistence protocol.
- Verify the journal is receiving events and checkpoints do not advance before durable writes.
- Record `W0` alongside namespace/connector version.
- **Only after that**, start the snapshot scan.

If no safe `W0` can be established, mark **`BLOCKED`** rather than guessing with `Instant.now()`.

### 12.4. `SCANNING` Phase

- Read the source across partitions/key ranges with verifiable coverage.
- Apply full-state snapshots with source revisions and target version guards.
- Checkpoint each page/chunk **after durable success**.
- Keep CDC capture running continuously into the durable log; live events can apply concurrently if guards share identical semantics.
- Monitor backlog/retention, checksums/samples, scan rate, and failures.

A scanned page containing skipped items due to mapping errors **must never be silently marked complete**. Retry/quarantine per policy and keep cursors able to repair.

### 12.5. `CATCHING_UP` Phase

- Replay from `W0`, including events emitted during the snapshot scan.
- Use per-aggregate revisions + duplicate/delete policies during apply.
- Retry transient failures with backoff; quarantine permanent schema errors and block cutover readiness if data accuracy is affected.
- Catch up to the defined `Wcut` across all partitions.
- Then **continue live CDC**, never shutting down the log when switching aliases while the source keeps changing.

Never terminate the CDC consumer right upon reaching `Wcut`; once the destination begins serving live reads without live updates, it goes stale immediately.

### 12.6. `VERIFYING` and `CUTOVER` Phases

Check counts/diffs per tenant bucket, sample revisions, delete tombstones, query correctness, security filters, lag, error rates, and rollback readiness. Once `PASS`, switch read routing/aliases via the engine's appropriate atomic operation **at the routing layer**.

**An atomic alias switch is not atomic with in-flight CDC writes.** Live consumers must keep writing to the new target or use a dual-target/checkpoint protocol; a write routed to the old target before the switch does not automatically replay onto the new target.

### 12.7. `MONITORING` and Rollback Phase

- Monitor freshness, data mismatches, and source→target lag across a meaningful traffic window.
- Keep the old target if rollback is needed, while tracking whether the old target is still receiving updates.
- Never roll back to an old target that missed writes without catching up/reconciling first.
- Once the rollback window expires, retire the old target per retention/privacy policies and clean up credentials/compute.

## 13. Outbox and Debezium/Kafka: Preserving Changes Across Runs

### 13.1. Outbox Beats Non-Atomic HTTP Dual-Writes

A common design:

~~~mermaid
flowchart LR
    API["Java Order Service"]
    TX["Commit Order + Outbox"]
    DB[("Authoritative MongoDB")]
    CDC["Source CDC connector"]
    BUS[("Kafka / Durable log")]
    IDX["Search indexer"]
    GRAPH["Graph projector"]
    CACHE["Redis invalidation"]
    API --> TX --> DB --> CDC --> BUS
    BUS --> IDX
    BUS --> GRAPH
    BUS --> CACHE
~~~

An Order update increments the revision and inserts an outbox event in **the same source transaction where properly supported**. If Java dies after commit before calling search, the outbox remains for CDC to emit. Never write Order and outbox in two separate requests and call it a "transactional outbox".

Event example:

~~~json
{
  "_id": "evt-9801",
  "aggregateKey": "t01|O-108",
  "revision": 42,
  "type": "OrderChanged",
  "schemaVersion": 3,
  "occurredAt": "2026-11-29T09:10:00Z",
  "snapshot": {
    "tenantId": "t01",
    "orderId": "O-108",
    "status": "PAID"
  }
}
~~~

An outbox **does not automatically provide a current-state snapshot**: if the log keeps 30 days while the source holds 3 years of data, rebuilding still requires initial source backfill plus replay from `W0`. `eventId` guards against replaying the same event, while `sourceRevision` guards against aggregate regression.

### 13.2. Debezium Snapshots Are Connector Protocols

Debezium connectors support initial snapshot modes before streaming; some connectors/versions support incremental snapshots with chunking, signaling, and snapshot–stream conflict handling. Capabilities and how source offsets lock down **vary by DB/connector/version**.

~~~text
Initial snapshot:
    snapshot-read records from baseline state.

Streaming:
    create / update / delete after source checkpoint.

Downstream:
    apply by stable ID, source revision, delete policy.
~~~

Never assume every connector emits the same `r/c/u/d` opcodes, identical schema envelopes, or global ordering across topics/partitions. In particular, when stale snapshot records collide with newer streaming updates of the same key, rely on **supported connector protocols** and semantically accurate downstream version arbitration.

### 13.3. Source Connector Offsets and Sink Consumer Offsets Are Different

~~~text
Connector:
    captured/produced source up to DB position W9.

Sink consumer:
    durably applied up to Kafka partition offset K3.

Search index:
    holds applied sourceRevision per document.
~~~

A Kafka connector showing `RUNNING` does not prove Elasticsearch/Neo4j caught up to `W9`. Kafka offsets **are not business revisions** for aggregates. Brokers can replay records after rebalances/crashes; each sink needs its own idempotency and checkpoints.

DLQs/quarantines help isolate poison records, yet if critical documents remain unapplied, the target cannot be deemed **complete** merely because the consumer moved to a higher offset.

### 13.4. Transactional Outbox Varies by Store

MongoDB can write Order and outbox inside a transaction when boundaries and server topology support it. Cassandra, Redis, and Neo4j have distinct transaction/batch semantics; design outboxes or event logs **matching the source's real atomicity**, rather than porting SQL transactions directly onto stores that lack them.

When events already ingest into Kafka prior to building read models, a **durable event log** can serve as the rebuild source, provided retained data covers full states/sequences including `DELETE`, with proper checkpoints. If the log misses earlier history, you must still scan current authoritative state alongside change capture.

## 14. Change-Capture Capabilities Differ Across MongoDB, Redis, Cassandra, and Neo4j

### 14.1. MongoDB

MongoDB Change Streams observe mutations on eligible replica sets/sharded clusters, providing resume tokens and scoped event types. Initial scans can use keysets over immutable `_id` or supported connector snapshots combined with replay overlap.

Watch out for oplog retention, stream invalidation, `fullDocument UPDATE_LOOKUP` not always matching the event-commit after-image, pre/post images per version, deletes/TTLs, and writes bypassing the Java service. If you rely solely on domain events from the main API while admin scripts/jobs update the collection directly, projections will drift.

### 14.2. Redis

Redis Streams offers entries and consumer groups for event logs when applications **explicitly call `XADD`** with proper persistence/retention/recovery:

~~~redis
XADD order-events * tenant t01 orderId O-108 revision 42 status PAID
~~~

However, `SET order:t01:O-108 ...` **does not automatically emit an event to a Stream**. Two separate `SET` and `XADD` commands can crash in between; combining them atomically requires supported Redis mechanisms (e.g., Lua script/transaction on the same slot in Redis Cluster) and understanding failure semantics. `MULTI/EXEC` does not roll back every runtime command error like SQL transactions.

**Redis keyspace notifications** serve Pub/Sub/invalidation use cases, lacking default durable replay and retention. If a subscriber is offline, notifications are lost. Never rely on notifications alone as CDC to claim "zero misses".

When Redis is strictly a cache, rebuild from the business source and invalidate via source change events; never build a source of truth out of an evictable cache.

### 14.3. Cassandra

Apache Cassandra offers commitlog-based CDC per version/configuration, requiring an agent/connector/processor to consume and manage retention, errors, and checkpoints. There is no single `SELECT all` CQL command paired with a Java timestamp that forms a snapshot + CDC protocol.

Typical considerations:

- Partition-based distribution means mutations span multiple nodes; never assume one simple global integer order.
- Timestamp reconciliation/last-write-wins, tombstones, and TTLs shape the meaning of updates/deletes.
- Logged CQL `BATCH` does not atomically tie a snapshot cursor to a CDC offset.
- If schemas lack stored source revisions/event IDs, replay arbitration becomes hard.
- Full-table scans in Cassandra can be heavy; use infrastructure-appropriate export/snapshot/backfill methods.

When Cassandra is the source and search rebuilds are needed, consider designing a domain event log on the write path or a CDC pipeline proving deletes/TTL and replay coverage, backed by periodic reconciliation to catch missing rows.

### 14.4. Neo4j

Neo4j CDC/transaction change capabilities depend on product, version, and environment. When building projections from a graph:

1. Identify which node/relationship types, property edits, and `DELETE`s must be tracked.
2. Use **the source API's CDC cursor/change identifier**, never computing order with the Java clock.
3. Scan the initial graph by stable keys/ranges with checkpoints; `UNWIND` does not guarantee row order.
4. When relationships are deleted, remove/mark corresponding projections rather than only upserting surviving nodes.
5. One edge change can impact many multi-hop results; size fan-out/recompute scope accordingly.

If Neo4j is purely a read projection from MongoDB, CDC should come from **MongoDB's domain events**; never assume Neo4j is the primary source for every attribute.

### 14.5. Capability Matrix

| Source | Track Changes Via | Limitations to Verify |
|---|---|---|
| MongoDB | Change Streams/outbox | Resume tokens/oplog, `UPDATE_LOOKUP`, deletes |
| Redis | Explicit `XADD` Streams/outbox | Keyspace Pub/Sub lacks durable replay |
| Cassandra | Commitlog CDC/connector or domain events | Tombstones/TTL, per-partition order, retention |
| Neo4j | Version-appropriate CDC/transaction changes | Relationship deletes, graph fan-out, cursors |
| DynamoDB | DynamoDB Streams | Retention, shard sequencing, scan+stream overlap |
| Search index | Upstream event log and versioned projections | Reindex/aliases, stale writes, NRT refresh |

Never build a generic `getChangesAfter(timestamp)` interface assuming every store satisfies it with identical guarantees. Adapters must respect **source-specific checkpoints/ordering**.

## 15. DynamoDB Streams and Search Reindexing: Two Additional Notes

### 15.1. DynamoDB Streams and Short-Retention Sources

When a DynamoDB table is the source, `DynamoDB Streams` emits stream records per its configured **stream view type**. A standard operational limit is **24-hour record retention**; check current features/Regions/versions before designing.

- A `Scan` on a table receiving writes **is not a table-wide transactionally consistent snapshot**.
- Stream records carry per-shard sequences/order; never assume a table-wide total-order offset.
- Depending on view type, events carry keys and old/new images; choose enough data for updates and deletes.
- If backfill runs longer than log retention without durable capture/buffering, initial loading risks losing earlier events.
- Parallel Scans speed up scanning, yet all segments must be checkpointed/verified completely.

Hence apply the same rule: **start capturing before scanning**, or use a service-supported export/snapshot handoff, then replay changes with source versions/tombstones.

### 15.2. Search Stores Are Targets, Not Sources of Truth

~~~text
MongoDB canonical + CDC
   -> version-aware indexer
   -> Elasticsearch/OpenSearch orders-v2
   -> refresh / search visibility
   -> read alias cutover
~~~

Internal `_reindex` from `orders-v1` to `orders-v2` can copy **already wrong/stale/missing** documents from v1. To restore a clean read model, rebuild from the canonical source/CDC or a complete source log. If v1 was corrupted, cloning v1 fixes nothing.

Elasticsearch/OpenSearch supports optimistic concurrency, external versioning, or target-specific guards by version. **A write succeeding does not mean `_search` sees it immediately**, as refresh visibility and CDC lag are two distinct layers.

### 15.3. Alias Cutovers Do Not Protect In-Flight Writes

Suppose an indexer request A resolved a write alias to v1, and then the read alias switches to v2 while A is still in flight. If A lands on v1 after the switch, v2 **does not automatically receive A**.

Options:

- Maintain **dual-target projections** with separate checkpoints across the cutover window.
- Drain in-flight requests behind a provable barrier.
- Write directly to physical v2 well before the read cutover, replay from source up to `Wcut`, and continue live.

An **atomic alias update** only swaps routing metadata per engine semantics; it does not commit atomically with the source DB, Kafka, and in-flight writes.

### 15.4. Multi-Region / Multi-Master Writes Need a Different Protocol

If multiple sources can write the same entity across different regions, a single CDC cursor cannot tell which copy wins business-wise. Design per-key ownership, conflict resolution, vector/version protocols, or domain transaction routing. Never treat arrival time at Region B as a default "source revision".

## 16. Checkpoint Commit Timing: Three Common Failure Sequences

### 16.1. Checkpoint Before Destination Write: Data Loss

~~~mermaid
sequenceDiagram
    participant C as CDC consumer
    participant K as Checkpoint store
    participant D as Destination
    C->>K: Commit source position E
    K-->>C: ACK
    Note over C: Process crash
    Note over D: Event E unapplied
    Note over C,K: Restarts after E
~~~

This is a critical bug: source position jumped past E without writing the target. Increasing retry counts cannot fix it because the consumer **no longer knows to retry E** unless pending work was persisted.

### 16.2. Write Destination Before Checkpoint: Safe Duplicate If Idempotent

~~~mermaid
sequenceDiagram
    participant C as CDC consumer
    participant D as Destination
    participant K as Checkpoint store
    C->>D: Apply event E (version guard)
    D-->>C: ACK
    Note over C: Process crash before checkpoint
    Note over K: Position still before E
    C->>D: Replay E after restart
    D-->>C: Safe duplicate/no-op
~~~

This is the **at-least-once** pattern: duplicates occur on certain failures and must be expected. On unguarded `INCR` or appends lacking an event ID ledger, this would not be safe.

### 16.3. Parallel Consumers Must Never Jump Over Holes

~~~text
Source partition:
    offset 100 -> APPLIED
    offset 101 -> APPLIED
    offset 102 -> RETRY_PENDING
    offset 103 -> APPLIED

Safe last-processed frontier: 101
Unsafe: 103
~~~

A system can record an ack bitmap/ledger for 103, yet never commit "last processed 103" while 102 is not handled/quarantined per policy. If Kafka committed offsets mean **next to read**, committing 102 represents 100..101 complete; standardize conventions to avoid off-by-one bugs.

### 16.4. Do We Need a Transaction Between Target and Checkpoint?

If target and checkpoint reside in the same transactional system, an atomic commit simplifies things. When the target is Elasticsearch/Redis/Neo4j and checkpoints live in Kafka/another MongoDB, there is no default shared transaction.

A simple reliable protocol is:

~~~text
Idempotent apply at target
  -> verify ACK and business outcome
  -> checkpoint source position
  -> on restart replay uncommitted events safely
~~~

Unprocessable errors such as schema mismatches, ACL conflicts, or corrupt data need DLQs/quarantine and **must count toward cutover readiness**, rather than being filtered out to make consumer lag look clean.

## 17. Java: Modeling Job State, Checkpoints, and Responsibility Boundaries

### 17.1. Interfaces Avoiding Mixing Source Tokens with Business IDs

~~~java
public record SyncJobId(String value) {}

public enum SyncPhase {
    PREPARED,
    CAPTURING,
    SCANNING,
    CATCHING_UP,
    VERIFYING,
    READY,
    CUTOVER,
    MONITORING,
    BLOCKED
}

public record EntityRef(String tenantId, String entityId) {}

public record VersionedSnapshot(
        EntityRef ref,
        long sourceRevision,
        String payloadFingerprint,
        boolean deleted
) {}
~~~

In Java source files, separate `public` top-level types into their own files or nest them in one class. This is an **illustrative contract**, not a single-file compilable project.

### 17.2. One Shared Apply Seam for Both Backfill and CDC

~~~java
public interface VersionedProjection {
    enum Outcome {
        APPLIED,
        DUPLICATE,
        STALE_SKIPPED,
        INTEGRITY_CONFLICT,
        RETRY_LATER
    }

    Outcome apply(VersionedSnapshot snapshot)
            throws Exception;
}
~~~

Adapters must implement **atomic compare-and-write** at the target. Both snapshot readers and CDC consumers call this same interface/algorithm instead of each running separate unconditional `index/replace` calls.

### 17.3. Separating Source Checkpoints from Snapshot Checkpoints

~~~java
public interface SyncCheckpointStore {
    // Source position is opaque. Each connector uses its
    // own codec: BSON resume token, Kafka partitions/offsets, ...
    byte[] lastDurableSourceCursor(SyncJobId job);

    void recordSourceCursorAfterApply(
            SyncJobId job,
            byte[] opaquePosition
    ) throws Exception;

    String lastCompletedSnapshotKey(
            SyncJobId job,
            String partition
    );

    void recordSnapshotPageAfterApply(
            SyncJobId job,
            String partition,
            String lastKey
    ) throws Exception;
}
~~~

This interface is **conceptual**. Do not turn all source cursors into homemade `String`s; when `byte[]` serializes internal BSON/tokens, preserve version/namespace, protect integrity, and check compatibility on resume. `record...AfterApply` APIs must persist durably with single-owner/CAS or job-generation fencing so an old worker cannot overwrite a running worker's checkpoints.

### 17.4. Orchestration Must Never Mark READY Merely Because Tasks Stopped Erroring

~~~java
public record ReadinessEvidence(
        boolean sourceCaptureContinuous,
        boolean snapshotPartitionsComplete,
        boolean appliedThroughCutoverWatermark,
        boolean deletesVerified,
        boolean reconciliationPassed,
        boolean schemaAndAclTestsPassed,
        boolean liveConsumerHealthy
) {
    public boolean canCutover() {
        return sourceCaptureContinuous
                && snapshotPartitionsComplete
                && appliedThroughCutoverWatermark
                && deletesVerified
                && reconciliationPassed
                && schemaAndAclTestsPassed
                && liveConsumerHealthy;
    }
}
~~~

A boolean only summarizes **measured evidence**; it does not prove data coverage by itself. In production, each field needs checkpoints, timestamps, error budgets, samples/diffs, or audit records; "complete" criteria must match business objectives.

### 17.5. Java Client Lifecycle

MongoDB `MongoClient`, Cassandra `CqlSession`, Neo4j `Driver`, and Redis/search HTTP clients should generally be managed at application scope per SDK contract. However, cursors/transactions/sessions may be **not thread-safe** and need explicit lifecycles:

- MongoDB change stream cursors run in a controlled capture loop; never share one cursor across threads.
- Java source scans use bounded cursors/pages and close resources on errors/cancellation.
- Neo4j drivers are shared while sessions/transactions stay short-lived per operation.
- Redis pipelines must not inadvertently alter flush modes on a shared connection serving other requests.
- Kafka/connector consumers manage partition assignments, heartbeats, rebalances, and ordered offset commits.

Never use unbounded futures/queues or create a new MongoDB client per CDC event; use pooling/backpressure, cancellation, retries, and metrics.

## 18. Comparing Three Strategies When Source Revisions Are Absent

### 18.1. Keeping One Writer per Key

If the source does not issue `sourceRevision`, a controlled option is **serializing all mutations for the same key** through one log/partition and one writer at a time, with fencing on rebalances. Yet backfill overlap still needs handling: stale snapshots can arrive after events. You can replay CDC **only after** backfill finishes into an isolated target generation to avoid contention, using an exact checkpoint from `W0`.

This strategy relies on strong assumptions around ordering, resharding, crash recovery, and deletes; it is not equivalent to durable source revisions.

### 18.2. Re-Hydrating Current Source State

On any event, the projector reads the latest authoritative state:

~~~text
On notification for key K:
  read current K with consistency requirement
  if exists:
      replace target with canonical snapshot
  else:
      delete/mark tombstone according to policy
~~~

To stop two concurrent hydrate requests from regressing state, add version/conditional comparisons or serial writers/fencing. Never assume "always GET current" suffices if request A reads rev41 slowly while request B reads rev42 and applies first.

### 18.3. Periodic Full Reconciliation

Without a reliable CDC feed, periodic full diffs can repair projections from the source. This reduces drift yet **cannot guarantee zero missed real-time changes**, particularly delete+recreate between scans. Publish matching freshness/correctness SLAs and never claim "zero gap" without logs/revisions.

| Option | Appropriate Guarantee | Limitation |
|---|---|---|
| Source revision + CDC log | Strong when coverage and compare-and-write hold | Version/schema/ledger overhead |
| Per-key ordered single writer | Preserves processing sequence within locked scope | Complex fencing/rebalance and backfill overlap |
| Hydrate current source | Good for current-state read models | N+1 reads, races, deletes, and throughput |
| Periodic reconciliation | Detects/heals eventual drift | Cannot replace gap-free real-time CDC |

## 19. Verifying Results: Never Just Count Documents

### 19.1. Equal Counts Can Still Be Wrong

~~~text
Source at watermark Wcut:
    {A rev10, B rev20, C rev30}

Destination:
    {A rev10, B rev19, D rev2}

Count source = 3
Count destination = 3

Yet:
    B is stale
    C is missing
    D is orphan (deleted/out of scope)
~~~

Total record count is a necessary signal, yet **insufficient**. Compare stable IDs, source revisions, meaningful fields, and deletion status.

### 19.2. Three Levels of Verification

| Level | Evidence | What Remains Unproven |
|---|---|---|
| Infrastructure | CDC healthy, queues lossless, consumer error-free | Mapping logic might still be broken |
| Coverage | All snapshot partitions complete and applied offsets reach `Wcut` | Fields/IDs might map wrong or deletes be missing |
| Correctness | ID/revision/hash diff, `DELETE` tests, query & ACL validation | Sampling might miss rare edge cases |

For critical systems, build verification **per partition/bucket** covering all keys or Merkle-like hash audits rather than sampling alone. If hashes differ, drill down by range. Define canonicalization/hashes strictly so byte differences never cause false positives on semantically identical data.

### 19.3. Comparing at a Common Time Boundary

When the source keeps writing continuously, reading source at T1 and destination at T2 for direct comparison can flag false drift from newer events. You can:

- Compare at a known source watermark/changelog frontier.
- Use matched snapshot consistency with target checkpoints where supported.
- Compare per-key latest revisions while allowing a bounded-lag grace window with evidence.
- Briefly gate writes on a narrow scope for reconciliation if business rules permit.

Never declare "missing" right after entity creation before search refreshes when the SLA specifies eventual consistency.

### 19.4. Sample Reconciliation Record

~~~json
{
  "jobId": "orders-v2-rebuild",
  "partition": "tenant-bucket-17",
  "watermark": "Wcut-partition-17",
  "sourceCount": 50780,
  "targetCount": 50779,
  "missingKeys": 1,
  "staleRevisions": 3,
  "unexpectedKeys": 0,
  "deleteMismatches": 0,
  "validationComplete": false
}
~~~

Numbers are illustrative. From here, build a repair list by ID and advance to `READY` only after resolving hard-gate issues. Never print raw PII in error logs; use protected IDs/hashes.

### 19.5. Business Query Verification

For a search target, test:

1. Finding orders by ID, status, date range, and tenant.
2. Vietnamese search (diacritics/accentless, typos) if corresponding mappings/analyzers apply.
3. Facets/aggregations counting accurately without duplicates.
4. Stable pagination and ID tie-breakers.
5. Zero `DELETE`d entities appearing in results.
6. Sampled documents holding `sourceRevision` no lower than expected marks.
7. Tenant/role permissions unaffected by new fields/mappings.
8. Query p95/p99 and error rates meeting SLA under realistic load.

Having enough backfilled bytes does not mean business queries work if target mappings/ACLs are broken.

## 20. Measuring Progress, Backlog, Source History, and Freshness

### 20.1. Essential Metric Groups

| Metric | Purpose |
|---|---|
| Snapshot partitions done/total | Tracks scan coverage |
| Snapshot rows read/written/rejected | Detects data loss/poison records |
| CDC captured offset/position | How far source has been captured |
| CDC durable journal bytes/lag | Whether buffer is filling or trailing source |
| CDC applied frontier per partition | How far destination has applied |
| Source→target visibility lag p95/p99 | Meets data freshness |
| Retryable/permanent/unknown outcomes | Avoids hiding schema errors or lost ACKs |
| Stale/duplicate/integrity conflicts | Separates normal replays from corrupt data |
| Deletes/tombstones applied and verified | Ensures no entity resurrection |
| Reconciliation stale/missing/orphan rates | Measures correctness |
| Oplog/log history headroom | Time left to resume safely |
| Index write/query p95/p99, 429, pool/CPU/disk | Prevents backfill from breaking production SLAs |
| Applied checkpoint vs. read alias generation | Prevents switching to an uncaught-up target |

Never put raw `orderId`, email, full resume tokens, or query text into metric labels. Use job generation, partition bucket, operation type, and normalized outcome codes to avoid leaks and unbounded cardinality.

### 20.2. Freshness Has Multiple Milestones

~~~text
Source commit at:          09:10:00.000
CDC event durable at:      09:10:00.400
Event applied to search:   09:10:03.000
Search visible after refresh: 09:10:03.600

Capture lag:               ~0.4 s
Apply lag:                 ~3.0 s
Search visibility lag:     ~3.6 s
~~~

Illustrative example only. Subtracting timestamps from machines with unsynchronized clocks can mislead; synchronize time sources, verify source commit timestamp semantics, and pair with positional lag/checkpoints. Some APIs do not expose exact timings for every step—state clearly what is measured vs. estimated.

### 20.3. Snapshot Throughput Is Not Catch-Up Speed

If the source mutates at 10,000 events/s while the CDC projector applies at 8,000 events/s, once scanning ends the backlog **keeps growing**. You can never reach cutover merely by waiting longer.

~~~text
Source change rate       = 10,000 events/s
Target apply capacity    =  8,000 events/s
Backlog growth           =  2,000 events/s
~~~

To catch up, the projector must sustain higher throughput than the source long enough, or you must shed load/adjust scope/capacity. Also measure useful throughput **after dedup/errors**, not raw requests/s.

### 20.4. Alerts Must Separate Normal Recovery from Dangerous Failures

A duplicate/stale event skipped by a revision guard may be **correct defensive behavior**. In contrast:

~~~text
ALERT: history headroom < recovery margin
    -> risk of losing CDC resume capability.

ALERT: integrity conflicts same revision/diff payload
    -> risk of source bug/mapping drift.

ALERT: applied frontier stalled while capture climbs
    -> DLQ, throttling, pending offset gap.

ALERT: deletes missing after Wcut
    -> risk of resurrecting deleted data.

ALERT: read alias v2 while projector still writes v1
    -> cutover dropping live changes.
~~~

Never target "all retries/duplicates must be zero" when at-least-once legitimately replays.

## 21. Runbook: CDC Cursor Cannot Resume

### 21.1. Symptoms

~~~text
Snapshot reaches 90%.
CDC consumer pauses 36 hours due to broken worker.
Source log history only retains a shorter window.
Resume from old checkpoint is rejected.
~~~

If the app merely catches the exception and calls `watch()` from now, **36 hours of changes are lost** and the old snapshot cannot reconstruct INSERTs/DELETEs within that gap.

### 21.2. Remediation Steps

1. **Mark target `NOT_READY`/`GAP_DETECTED`**; block switching read routing onto it.
2. Record job/generation, source namespace, last durable token/offset, and downtime duration (without printing raw secret tokens).
3. Inspect source log retention, durable journal health, DLQs, and capture progress before disconnect.
4. Check if **another reliable replay source** exists, such as an outbox or longer-retention Kafka topic.
5. If continuity cannot be proven, **re-establish a valid `W0` and re-snapshot/rebuild/repair** per protocol; never silently jump to now.
6. Provision a fresh target generation or perform a controlled reset to avoid orphan documents from the aborted run.
7. Test insert/update/delete across the recovery window and verify against source revisions.
8. Permit cutover only once snapshot/CDC/reconciliation all `PASS` and the live consumer is healthy.

### 21.3. What Not to Do

Never:

~~~text
Set lastAppliedPosition = currentTimestamp.
Delete error logs and mark "success".
Wipe destination and run a one-off scan without CDC.
Re-run INSERT with random IDs.
Check counts only and ignore DELETEs.
Switch alias because release deadline arrived despite unfixed CDC gap.
~~~

If SLAs mandate availability and rebuilding takes too long, keep the old read path or a clearly communicated degraded mode rather than serving incomplete data as accurate.

## 22. Runbook: After Cutover, Search Returns Stale State

### 22.1. Diagnostic Evidence

~~~text
MongoDB source:
    O-108 revision 52, SHIPPED

Search v1:
    O-108 sourceRevision 52, SHIPPED

Search v2:
    O-108 sourceRevision 49, PAID

Read alias:
    orders-search-read -> v2
~~~

Distinguish among:

- Backfill rev49 overwrote CDC rev52 in v2.
- CDC subscribed to the wrong collection/tenant.
- Source events rev50–52 are buffered yet unprocessed by the target projector.
- Events hit mapping rejections in v2 and sit pending in the DLQ.
- Read alias switched while the live writer still targets only v1.
- Search simply hasn't refreshed right after target mutation ACK.

### 22.2. Investigation Sequence

~~~mermaid
flowchart TD
    A["Detect stale search"]
    B["Confirm tenant, ID, query, and read alias"]
    C["Read source revision and deleted state"]
    D["Read physical target revision / get-by-ID"]
    E{"Does target have right revision?"}
    R["Check NRT refresh / query / ACL"]
    F["Check CDC capture + applied offsets\nDLQ + retries + target write path"]
    G["Repair from canonical source\nvia same guard semantics"]
    H["Reconcile partition and verify SLO"]
    A --> B --> C --> D --> E
    E -->|"Yes"| R
    E -->|"No"| F --> G --> H
~~~

Never manually patch one document with an unconditional update without knowing how many other entities are stale. Even during emergency repairs from source, use stable IDs, full-state payloads, revision/tombstone guards, and follow up with bulk reconciliation.

### 22.3. Rollback Needs Source Completeness

If v2 received updates post-cutover while v1 stopped updating, rolling back the read alias to v1 serves **even staler** data. Before rolling back:

- Check whether v1 still has a dual-target consumer or replay path.
- Catch v1 up from logs/source to the appropriate watermark if needed.
- Verify reader/app schema compatibility and data deletion policies.
- Explicitly document degraded read semantics if forced to roll back incomplete.

**Switching an alias is not rolling back data.** Rollback requires a plan for source replay, live writers, and reconciliation.

## 23. Java MongoDB: Writing Business State and Outbox in One Transaction

### 23.1. Why Share the Commit Boundary?

Wrong:

~~~text
Update Order rev42 -> rev43 succeeds.
Java process crashes.
Insert Outbox OrderChanged rev43 never runs.
~~~

If no external CDC watches this mutation, read models never learn the order changed. On MongoDB deployments supporting transactions, place the **Order update** and **Outbox insert** in the same transaction.

### 23.2. Java Sync Driver Example

~~~java
import com.mongodb.MongoException;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

import java.time.Instant;
import java.util.Objects;

public final class MongoOrderOutboxWriter {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public MongoOrderOutboxWriter(
            MongoClient client,
            MongoCollection<Document> orders,
            MongoCollection<Document> outbox
    ) {
        this.client = Objects.requireNonNull(client);
        this.orders = Objects.requireNonNull(orders);
        this.outbox = Objects.requireNonNull(outbox);
    }

    public void markPaid(
            String tenantId,
            String orderId,
            long expectedRevision,
            String stableEventId
    ) {
        if (expectedRevision < 1) {
            throw new IllegalArgumentException("revision");
        }
        long nextRevision = Math.addExact(
                expectedRevision, 1);
        String stableId = tenantId + "|" + orderId;

        // Event ID must be stably provided by the request/job,
        // never regenerated inside the transaction retry callback.
        Document event = new Document("_id", stableEventId)
                .append("aggregateId", stableId)
                .append("tenantId", tenantId)
                .append("revision", nextRevision)
                .append("type", "OrderChanged")
                .append("status", "PAID")
                .append("occurredAt", java.util.Date.from(
                        Instant.now()));

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                UpdateResult changed = orders.updateOne(
                        session,
                        Filters.and(
                                Filters.eq("_id", stableId),
                                Filters.eq("tenantId", tenantId),
                                Filters.eq("revision",
                                        expectedRevision),
                                Filters.eq("status", "PENDING")),
                        Updates.combine(
                                Updates.set("status", "PAID"),
                                Updates.set(
                                        "revision", nextRevision)));

                if (changed.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                            "stale order or invalid transition");
                }

                outbox.insertOne(session, event);
                return null;
            });
        }
    }
}
~~~

**Mandatory notes before use:**

- Code illustrates transaction boundaries; production must configure transaction options, write/read concerns, timeouts, and retries per deployment. MongoDB transactions carry environment requirements and operational limits.
- `tenantId` and `orderId` must be validated/encoded so `stableId` cannot collide; never trust tenant values sent raw by HTTP clients.
- `stableEventId` is created **before execution** and stays invariant across retries. Outbox needs appropriate unique IDs/constraints.
- The snippet writes an event containing only `status`, **not a full-state snapshot**. Consumers must hydrate current source or the source event schema must include all fields needed by read models.
- `withTransaction` can retry callbacks/commits per driver behavior. Never send emails, call external HTTP APIs, or increment external counters inside the callback, as those side effects do not roll back with MongoDB.
- If commit occurred yet Java sees an unknown commit outcome/network error, reconcile source by ID, revision, and event/request ID before initiating another mutation. Never transition status twice.
- `Instant.now()` inside the event is purely for auditing; ordering relies on `revision` and source log positions. Compute this timestamp once before the callback so it does not shift across retries.

### 23.3. When Not to Use Multi-Document Transactions

If source updates and event markers are embedded in one aggregate document under your model, single-document atomic updates may suffice without two-collection transactions. If the source lacks suitable transactions, choose a different protocol (such as making a durable log with event IDs the entry point), never pretending two separate operations are atomic.

Never return business API success when policy requires an outbox event and the transaction failed. If a state transition hits a conflict, consumers must never emit the corresponding event.

## 24. Mandatory Test Matrix for Snapshot–CDC Handoffs

### 24.1. Race Conditions

| Case | How to Induce | Right Result |
|---|---|---|
| `INSERT` between snapshot pages | Scan past an ID range, then insert an already-passed ID | CDC from `W0` delivers item to destination |
| `UPDATE` after snapshot read | Delay snapshot write; apply newer CDC revision first | Old snapshot does not regress |
| `DELETE` after snapshot read | Delay snapshot; apply CDC delete first | Higher-revision tombstone protects |
| `UPDATE` lookup sees newer revision | CDC event 41 yet lookup returns state 42 | Never attach rev 41 metadata to payload 42 |
| `UPDATE` and `DELETE` on same key | Delete arrives after update, then update retries | Entity not resurrected |
| `DELETE` then `RECREATE` on same business key | Source permits recreation policy | Revision/identity generation handles properly without bad version reset |
| Key/tenant change | Source has old/new keys | Old projection cleaned; new projection has right permissions |
| Full snapshot rev50 after rev41 | Intentional skip of rev42–49 | Target ends at rev50 if full-state |
| Delta rev50 missing rev49 | Inject gap | Never silently drop delta; hydrate/replay |
| Backfill and live events apply concurrently | Multiple workers/batches | Target version guard arbitrates atomically |

### 24.2. Crash/Restart and Retention

| Case | How to Induce | Right Result |
|---|---|---|
| Crash after journal append, before token checkpoint | Kill capture worker | Duplicate replay, zero lost events |
| Crash after checkpoint before append | Fault-inject journal implementation | Test catches broken protocol; never run on prod |
| Crash after target write before sink checkpoint | Kill projector | Safe duplicate replay |
| Crash mid-snapshot page | Kill reader mid-page | Page retried without losing/duplicating state |
| CDC buffer full | Stop target, ramp up source writes | Backpressure/alert; zero dropped capture |
| Source oplog/stream expired | Stop capture past retention | `GAP_DETECTED`; requires resnapshot/reconcile |
| Broker rebalance | Reassign partition ownership | Fencing/checkpoint neither regresses nor jumps gaps |
| Consumer 102 fails, 103 ACKed | Run parallel workers | Last contiguous checkpoint stops at 101 |
| DLQ holds critical record | Inject mapping/schema error | Cutover blocked or approved exception logged |
| Target unavailable for hours | Shut down test target | Capture persists/logs within retention budget |

### 24.3. Data Quality and Cutover

| Scenario | What to Verify |
|---|---|
| Source/target equal counts yet different IDs | Reconciliation detects missing/orphan |
| Target revision below source | Reports stale and repairs accurately from source |
| Tombstone compacted/expired too early | Old replay does not resurrect item |
| Alias switches during in-flight write | New target still catches up that event |
| Live writer still targets only v1 post-cutover | Health/cutover gate catches it |
| Rollback to un-updated v1 | Blocked or v1 caught up first |
| Search indexed yet unrefreshed | Distinguish visibility lag from missing CDC event |
| Cross-tenant boundary test | Zero cross-tenant access via IDs, indexes, or results |
| Legacy records with null/missing/`Decimal128` | Mapped accurately without precision loss |
| Unversioned source with delta events | Never promise monotonic correctness without protocol |

### 24.4. Unit Tests for Revision Policy

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

public final class ProjectionRevisionPolicyTest {
    @Test
    void newerSnapshotMayApply() {
        assertEquals(
                ProjectionRevisionPolicy.Decision.APPLY_NEWER,
                ProjectionRevisionPolicy.classify(
                        41, "old", 42, "new"));
    }

    @Test
    void staleSnapshotMustNotOverwriteNewer() {
        assertEquals(
                ProjectionRevisionPolicy.Decision.STALE_SKIPPED,
                ProjectionRevisionPolicy.classify(
                        42, "new", 41, "old"));
    }

    @Test
    void duplicateNeedsSameFingerprint() {
        assertEquals(
                ProjectionRevisionPolicy.Decision.DUPLICATE,
                ProjectionRevisionPolicy.classify(
                        42, "same", 42, "same"));
        assertEquals(
                ProjectionRevisionPolicy.Decision.INTEGRITY_CONFLICT,
                ProjectionRevisionPolicy.classify(
                        42, "same", 42, "changed"));
    }
}
~~~

This tests **pure rules** only; it does not prove atomicity across concurrent writers. Integration tests must hit a **real server** with conditional updates/version guards and deliberately invert request arrival order.

### 24.5. Integration Test Timeline

~~~text
T0: Start CDC capture at valid W0, journal durable.
T1: Start snapshot scan.
T2: Snapshot reads O-108 revision 41, holds write.
T3: Source commits O-108 revision 42.
T4: CDC event 42 persists and applies to target.
T5: Snapshot rev41 arrives at target.
T6: Source DELETEs O-108 revision 43.
T7: CDC delete 43 applies and checkpoints.
T8: Worker crashes/restarts, replays event 42.
T9: Verify target tombstone rev43, no active result.
T10: Checkpoint covers all source events up to Wcut.
~~~

This test matters more than a row-count benchmark because it directly exercises **all three races** across snapshot, stream, and delete.

### 24.6. Test Environment Limitations

A local MongoDB replica set can exercise change streams/resumes/cursors, yet does not reproduce production oplog churn, sharded change streams, failovers, network partitions, source load, and resource limits. Use isolated staging or test clusters matching production versions/topologies, bounded costs, and non-sensitive data.

Never wipe oplogs, stop replica sets, or overload production merely to run learning experiments.

## 25. Anti-Patterns That Commonly Lose Data During Synchronization

| Anti-Pattern | Latent Bug | Alternative Design |
|---|---|---|
| Scan first, then turn on CDC from now | `INSERT`/`UPDATE`/`DELETE` between phases lost | Capture from valid `W0` before snapshot or consistent handoff |
| Use `Instant.now()` as log cursor | Clock skew/collisions/mismatched commit order | Source-issued resume token/LSN/offset |
| Open cursor yet don't consume during scan | Oplog/stream records expire past retention | Durable capture buffer or verified replay horizon |
| Use `skip` pagination on mutating sets | Positional shifts skip/duplicate records | Keyset/partitioned scan plus replay overlap |
| Unconditional backfill writes | Stale snapshots overwrite newer events | Source revision guard on both paths |
| Watch updates/inserts only, ignore `DELETE` | Orphan/resurrected records | Tombstones, old keys, durable delete events |
| Treat `UPDATE_LOOKUP` as event after-image | Event 41 carries payload already at rev 42 | Read exact revision or hydrate current state with guards |
| Treat Kafka offsets as business revisions | Offsets are per-partition only | Source aggregate revision / connector semantics |
| Commit checkpoint before destination write | Crash leaves un-replayed gap | Apply → ACK → checkpoint, idempotently |
| Commit highest completed offset | Skips lower retrying offset | Contiguous ack frontier or ledger |
| Check source/target counts only | Equal counts hide stale/missing/orphans | Reconcile IDs/revisions/hashes/deletes per partition |
| Generate random ID per retry | Duplicate documents and failed reconciliation | Stable ID codec |
| Store event ID only without revision | Stale replay can regress state | Revision/conditional update or serial writer protocol |
| Store revision only for delta events | Gaps silently drop effects | Complete delta replay/ledger or full snapshots |
| Catch duplicate key and mark success | Same key with wrong payload | Check fingerprint/source; raise integrity conflict |
| Treat keyspace notifications as durable CDC | Offline subscribers miss Pub/Sub messages | Redis Streams/outbox/durable change log |
| Treat Cassandra CQL `BATCH` as CDC source | Batches lack replayable log APIs | CDC connector/app events and tombstone policies |
| Equate CDC connector `RUNNING` with target `READY` | Sink consumer may lag or fail mapping | Verify target-applied watermarks and data diffs |
| Snapshot and CDC use two different codecs | Different IDs/schemas/versions, conflicts | Shared versioned projection contract |
| Purge target tombstones too early | Late `UPSERT` replay resurrects item | Keep deletion ledger across replay horizon |
| Switch read alias and stop live stream | Destination stops updating post-cutover | Maintain target writer path + checkpoints across cutover |
| Roll back to CDC-starved v1 | Serves even staler data | Catch up v1/dual-target or documented degraded contract |
| Retry whole bulk without checking per-item errors | Duplicate/poison loops or lost items | Per-item/unknown-outcome handling with retry budget |
| Log raw resume tokens/PII into metrics | Leaks data and blows up label cardinality | Secure opaque checkpoint store, redacted metrics |
| Abort snapshot on error and delete v1 immediately | Loses recoverability | `BLOCKED`, repair/re-backfill, preserve rollback window |

## 26. Six Practical Scenarios for Choosing a Protocol

### 26.1. Case A — MongoDB to Search for 20 Million Orders

**Requirement:** MongoDB is source; search index v2 needs accurate data, tolerates 10–20s eventual freshness, and cannot pause writes.

**Design:**

1. Create isolated index v2 with tested schema/mappings.
2. Start change stream capture before scan, persisting events to a journal or using a source-positioned outbox/connector.
3. Keyset-scan MongoDB by immutable `_id` into versioned snapshots.
4. Replay from `W0`, including `DELETE`s, with version guards on v2.
5. Checkpoint per partition and compare IDs/revisions/deletes up to `Wcut`.
6. Run canary queries/ACLs then switch read alias; keep indexer writing to v2.

**Why:** Cannot stop users for hours; capture-before-scan prevents gaps, revision guards prevent overlaps.

### 26.2. Case B — Redis Cache for 500,000 Sessions

**Requirement:** Redis is purely a cache; session data can be reconstructed from a session service or token validator.

**Reasonable design:** Rate-limited lazy/cold-warm cache, TTLs, and authoritative source. If invalidation is needed, use source events; do not copy every cache entry or build CDC on Redis solely to recover ephemeral data.

**Why:** Caches tolerate misses/rebuilds; strict replay protocols often cost more than their value here, provided expired sessions are verified properly.

### 26.3. Case C — Cassandra Telemetry to OLAP

**Requirement:** hundreds of thousands of events/s, hourly reports, late arrivals, and corrections.

**Design:** Ingest events into a durable stream with stable IDs and event times, bulk snapshot/import baseline data, stream changes into raw/rollups, deduplicate fact identities, and plan late-window recomputations. When using Cassandra CDC, verify connector and TTL/tombstone semantics.

**Why:** Multi-hour `SELECT` scans lack natural log positions; zero-gap guarantees need explicit event log/CDC contracts. Late data can alter already-computed aggregates.

### 26.4. Case D — Neo4j Graph Derived from MongoDB

**Requirement:** build graph nodes/relationships for customers and orders; orders can be cancelled/deleted.

**Design:** MongoDB domain events `OrderChanged`/`OrderDeleted`, idempotent graph projector, uniqueness constraints, and causal/revision policies. Snapshot creates nodes first, then edges per phase/transaction capability; replay `DELETE`/relationship mutations.

**Why:** The graph is a projection—no need to turn Neo4j into a second CDC source for the same state; relationship updates and deletes need explicit handling. `UNWIND` does not guarantee row ordering.

### 26.5. Case E — Initial Load Takes Longer Than CDC Retention

**Requirement:** scanning takes three days while source change log retains only one day.

**Design:** Capture before scan and **write to a durable journal with sufficient retention**, or increase source history/switch to a provable connector snapshot, parallelize/shorten scan duration; if impossible, state plainly that no zero-gap option exists and choose a maintenance window or different architecture.

**Why:** Once resume tokens lose history, "retry until complete" never works. A gap forces re-snapshotting.

### 26.6. Case F — Search Cutover While Writes Still Hit Old Index

**Requirement:** switch v1 → v2 while async indexing requests remain in flight.

**Design:** Keep v2 live projection and replay watermarks active, drain/dual-target per protocol, confirm v2 catches up past in-flight writes, then switch read routing. Roll back to v1 only if v1 kept receiving updates or has a replay path.

**Why:** Atomic metadata alias switches do not magically migrate in-flight writes across indexes.

### 26.7. Quick Decision Matrix

| Problem | Source of Truth | Bootstrap Path | Continuation |
|---|---|---|---|
| Orders → Search | MongoDB | Keyset scan + `W0` capture | Change streams/outbox + revision guard |
| Redis cache | Session/Domain Service | Lazy warm/rebuild | TTL/invalidation events |
| Cassandra → OLAP | Event ingest/Cassandra | Partitioned bulk snapshot | Durable stream/verified CDC + dedup |
| Orders → Graph | MongoDB | Node/edge backfill | Domain events, graph upsert/delete |
| Search index upgrade | Canonical DB | New index from source | CDC catch-up + alias cutover |
| Archive/Data lake | Canonical DB/log | Snapshot/export with manifest | Incremental files/log offsets + reconciliation |

Never force one default choice onto every dataset. First determine **who is authoritative**, which replayable logs exist, and what freshness users accept.

## 27. Scenario Exercises and Guided Answers

### Exercise 1 — Gap Between Scan and Stream

A job scans MongoDB from 09:00 to 10:00; Java calls `watch()` for the first time at 10:01. Order O-108 is created at 09:30 in an ID range already scanned. Can the order be lost?

**Answer:** Yes. The snapshot missed it, and CDC started too late to emit past events. Lock in a valid `W0` and start capturing before the scan, or use a proven connector snapshot + streaming handoff.

### Exercise 2 — Cursor Opened Yet Unread

A worker opens a change stream cursor before scanning, leaves it idle for 8 hours, and the oplog retains only 2 hours. Are zero misses guaranteed?

**Answer:** No. A cursor is not a durable buffer. You must actively capture and persist events during the scan, or ensure the replay horizon exceeds the entire recovery window.

### Exercise 3 — Snapshot and CDC Contention

CDC rev42 wrote `PAID` to search; snapshot rev41 arrives late and writes `PENDING`. Can `refresh=true` fix it?

**Answer:** No. Refresh affects only search visibility. You need revision guards/atomic compare-and-writes or a handoff protocol preventing stale snapshots from writing after newer events.

### Exercise 4 — Delete Followed by Resurrection

Source deletes at revision 43; snapshot `UPSERT` revision 41 arrives afterward. If the target physically deleted the document without leaving a tombstone, what happens?

**Answer:** The stale `UPSERT` recreates the document. Retain durable tombstones/source deletion revisions or use a ledger/rebuild protocol verifying authoritative current state.

### Exercise 5 — Checkpoint Before Apply

A consumer commits Kafka offset 102 and crashes before writing offset 102's search document. Can the event be lost?

**Answer:** Yes, if the commit advances past an unapplied event. Apply/ACK first, then checkpoint; make duplicate replays safe.

### Exercise 6 — Checkpoint After Apply

A consumer writes search successfully and dies before committing the offset. Restart replays the same event. Is this wrong?

**Answer:** This is a normal at-least-once duplicate. Not wrong if applied idempotently with source revision guards and final state stays accurate; never duplicate counters or emails.

### Exercise 7 — Offset with a Hole

Offsets 100, 101, 103 succeed; 102 is retrying. Can we checkpoint 103 to keep up?

**Answer:** Not under a contiguous frontier. Safe last-processed is 101 (or next-to-read 102 per convention), though 103's ack can be tracked separately.

### Exercise 8 — Equal Counts

Source has `{A,B,C}`; destination has `{A,B,D}`. Both count 3. Safe to cut over?

**Answer:** No. Diff by stable IDs, revisions, and deleted status—not counts alone. C may be missing and D an orphan.

### Exercise 9 — CDC `UPDATE_LOOKUP`

Change event revision 41 arrives, yet `UPDATE_LOOKUP` returns document revision 42. May you package rev42's payload as event rev41?

**Answer:** No. Lookup can observe a newer state. Use exact-revision after-images or hydrate current-state while binding the payload's actual revision and guarding.

### Exercise 10 — MongoDB Resume Token Gone

After a week-long outage, MongoDB rejects the old token. Java simply opens `watch()` from now and continues. Can zero gaps still be claimed?

**Answer:** Cannot be claimed. Both `INSERT`s and `DELETE`s may have been skipped. Mark gap, look for another durable replay source, or resnapshot/reconcile from a safe mark.

### Exercise 11 — Outbox Outside Transaction

Java writes Order revision 18 successfully and crashes before inserting the outbox event. Is this transactional outbox?

**Answer:** No. Two separate writes leave a crash gap. Place both in one atomic transaction/single-aggregate update or choose another sync protocol.

### Exercise 12 — `SourceRevision` vs. Kafka Offset

Order O-108 has `sourceRevision=51` and Kafka offset 500. Order O-109 has `sourceRevision=7` and offset 501. Can you conclude O-109 is "newer" than O-108?

**Answer:** No. Offsets order topic-partition positions; revisions are per-aggregate only. Never compare revision numbers across different orders to determine business order.

### Exercise 13 — Lost Delta Event

Events: rev10 `ADD_TAG A`, rev11 `ADD_TAG B`. Consumer receives only rev11 and sets `appliedRevision=11`. Is this right?

**Answer:** No if events are independent deltas: tag A is missing. Replay rev10, detect the gap, or hydrate the authoritative full-state snapshot.

### Exercise 14 — Redis Keyspace Notifications

An app wants to migrate a Redis cache by scanning keys at 9 AM and subscribing to keyspace notifications afterward. Does that guarantee zero missed key changes?

**Answer:** No. Pub/Sub notifications have no durable replay. When Redis is a cache, rebuild from source and rely on proper invalidation; if a real log is needed, design Redis Streams/outboxes with appropriate atomic writes.

### Exercise 15 — Cassandra TTL

Raw telemetry in Cassandra hits TTL. Search/OLAP projections hold data forever because no delete event arrived. Is CDC enough?

**Answer:** No. TTL/tombstones/retention vary by target; configure matching lifecycles, verified CDC support, or retention reconciliation. Never assume TTL emits an event identical to CQL `DELETE` in every connector.

### Exercise 16 — Graph Relationship Changes

Neo4j derives `Customer-[:OWNS]->Device`. Source deletes the relationship, yet the projector handles only node property updates. Consequence?

**Answer:** Stale edges remain, corrupting graph traversals. Event schemas and projectors must handle relationship creates/updates/deletes as well as node deletes and related fan-outs.

### Exercise 17 — Insufficient Journal Capacity

Snapshot takes ~30 hours; durable buffer holds 8 hours of peak change volume. Ready to scan production?

**Answer:** Not yet. Increase retention/capacity, speed up scanning/chunking, or pick another protocol; buffer overflow breaks zero-gap guarantees.

### Exercise 18 — Cutover Before Catch-Up

Snapshot is 100% done; CDC applied 65% of backlog. Product wants to switch the alias because the deployment window is ending. Allowed?

**Answer:** Not under a complete contract. You must reach `Wcut` across all partitions, verify data, and keep live consumers healthy. Snapshot completion does not equal target readiness.

### Exercise 19 — Unknown Outcome on Target Write

Indexer sends external-versioned `UPSERT` revision 40; server may have applied it, yet the response timed out. May you mark the event failed and generate a new ID to retry?

**Answer:** No. Keep the stable ID, read/reconcile target revision/fingerprint, or retry safely per versioning policy. Never rotate IDs and never assume timeouts rolled back.

### Exercise 20 — Choosing a Protocol Without `W0`

The source supports neither log replay nor snapshot consistency, offering only a full scan under live writes. Can you promise zero misses?

**Answer:** No. Establish a durable event trail, apply controlled write throttling/pauses, or accept eventual reconciliation with transparent SLAs—never fabricate guarantees from timestamps.

## 28. Production Checklist Before Running Initial Sync

1. **Authority:** identified authoritative source per entity/field and immutable business keys?
2. **Scope:** enumerated all collections/tables/relationships/tenants to copy?
3. **Deletes:** protocols covering `INSERT`/`UPDATE`/`REPLACE`/`DELETE`/TTL/key renames?
4. **`W0`:** valid source resume position **before snapshot** or verified consistent snapshot–CDC handoff?
5. **Capture:** CDC actively persisting into a durable journal/log, not sitting idle in an unread cursor?
6. **Retention:** source oplog/stream and durable buffer have replay horizons covering snapshot, outages, and catch-up?
7. **Snapshot coverage:** scanning complete key ranges/segments via immutable keys and safe pagination?
8. **Source revisions:** snapshots and change events carry monotonic per-entity revisions/ordering?
9. **Delta gaps:** distinguished full snapshots from deltas and caught missing sequences?
10. **Stable IDs:** destination IDs encoded deterministically without collisions or regeneration on retries?
11. **Tombstones:** deletes retain versions/ledgers long enough to block late-replay resurrection?
12. **Version guards:** backfill, CDC, and repair share **identical** atomic compare-and-write rules?
13. **No-op/integrity:** duplicate revisions classified properly; differing payloads at same revision never silently overwrite?
14. **Source connector:** resume tokens/offsets secured, versioned, and checkpointed in exact scope?
15. **Consumer acks:** target durably applied/ACKed before checkpoint, with unknown outcomes handled?
16. **Partitions:** per-partition/per-shard checkpoints advancing strictly across contiguous ACK frontiers?
17. **Isolation:** overlapping workers/batches preserve ordering/version semantics?
18. **Error handling:** bounded retries/backoff; DLQs/quarantine and permanent errors never forgotten?
19. **Checkpoint ownership:** job-generation fencing prevents old workers from overwriting newer checkpoints?
20. **Schema:** mappings/codecs for `ObjectId`/`Date`/`Decimal128`/null/nested fields and schema evolution?
21. **Security:** source and target enforce tenant ACLs, TLS, secrets, network isolation, and data minimization?
22. **Privacy:** deletes/retention/anonymization applied across all projections/archives per policy?
23. **Capacity:** target apply throughput exceeds incoming change rate for catch-up, with bounded queues/bytes?
24. **Monitoring:** capture lag, apply lag, history headroom, stale/duplicate/delete metrics, and p99?
25. **Verification:** count + ID/revision/hash/delete diffs, query correctness, ACLs, and skew-aware sampling?
26. **Cutover gate:** snapshot complete, applied `>= Wcut`, zero blocking DLQ items, live writer healthy on new target?
27. **In-flight writes:** alias/read-routing switch backed by drain/dual-target/replay protection?
28. **Rollback:** old target kept live/catch-up-capable, with compatible reader schemas and permissions?
29. **Fault tests:** tested crashes between journal append/checkpoint, lost ACKs, expired tokens, delete-overlaps, and out-of-order?
30. **Operations:** owners/runbooks ready for `GAP_DETECTED`, rollback, resnapshot, remediation, and retirement?

## 29. Official References to Verify by Version

CDC rules, offsets, retention, and clients vary across products, versions, and deployments. In real implementations, consult:

- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changeStreams/) — change event scope, resume tokens, operation types, and server requirements.
- [MongoDB Java Sync Driver — Watch for Changes](https://www.mongodb.com/docs/drivers/java/sync/current/usage-examples/watch/) — `watch()`, resume options, and client examples.
- [MongoDB Change Streams with Document Pre- and Post-Images](https://www.mongodb.com/docs/manual/changeStreams/#change-streams-with-document-pre--and-post-images) — after-image preconditions and limits.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — sessions, atomic writes with outboxes, and limitations.
- [Debezium Documentation](https://debezium.io/documentation/reference/stable/) — snapshot modes, change event envelopes, incremental snapshots, and source connectors.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — topic partitions, offsets, consumer groups, transactional behavior, and retention.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — durable event stream data type/consumer groups and lifecycle.
- [Redis Keyspace Notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) — Pub/Sub without durable replay like change logs.
- [Apache Cassandra CDC](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/cdc.html) — CDC setup, commit log, and version-specific operations.
- [Neo4j CDC](https://neo4j.com/docs/cdc/current/) — change identifiers, source transaction changes, and supported APIs.
- [AWS DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html) — stream view types, sequences/shards, and retention.
- [Elasticsearch Reindex API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html) — reindexing, conflicts/tasks, and source–destination limits.
- [Elasticsearch Aliases](https://www.elastic.co/guide/en/elasticsearch/reference/current/aliases.html) — read/write routing cutovers.

Never treat a documentation URL as proof your implementation holds those guarantees. Source connector versions, cluster topologies, transactions, oplog/stream retention, serializers, and SDK dependencies **must all be tested in an appropriate environment**.

## 30. Conclusion: "Snapshot + CDC" Is a Recovery Protocol, Not Two API Calls

To synchronize initial data and seamlessly continue with changes **without missing anything**, three requirements must hold together:

~~~text
1. COVERAGE:
   Source changes are captured from a valid W0
   before scanning begins, or bridged directly
   via a consistent snapshot–CDC handoff.

2. ORDERING / CORRECTNESS:
   Snapshot and CDC share stable IDs,
   source revisions, version guards, and tombstones.
   Stale never beats newer; deltas never drop gaps.

3. RECOVERY / CUTOVER:
   Events are durable before checkpoints,
   crashes replay duplicates safely,
   scan/catch-up/verify all complete to Wcut,
   and live projection continues after switching read routing.
~~~

MongoDB Change Streams, outboxes/Debezium, Redis Streams, Cassandra CDC, Neo4j CDC, and DynamoDB Streams are **distinct mechanisms** for capturing changes; none turns an asynchronous full scan into an atomic snapshot across every store. In Java applications, reliable design starts from **source authority, stable identities, and source positions**, then combines **durable capture, versioned apply, checkpoints, reconciliation, and runbooks** to recover cleanly from failures.

**Cutover readiness is not "the scan finished"—it is "proven data and change coverage up to a verified source boundary, zero blocking errors, and continuous ingestion of new changes."** That is what separates a one-off import script from a sync system fit for long-term operations.
