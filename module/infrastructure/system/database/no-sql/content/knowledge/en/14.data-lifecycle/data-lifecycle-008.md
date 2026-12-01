# Sync Lag of Deleted Data to Indexes and Derived Stores

## 1. The problem: deleted at the source, yet search results persist

A publishing platform stores articles in a document database while other components hold copies for fast reads:

- **Source database** manages content, ownership, and status.
- **Search index** powers keyword lookup.
- **Cache** stores article details or query results.
- **Recommendation store** holds related-article lists.
- **Analytics warehouse** retains data for reporting.

At 10:00, an author deletes article **A123**. The source commits successfully and the API returns "Deleted," yet at 10:00:02 search results still show the article title; the detail endpoint may even return stale content from cache.

~~~text
10:00:00.000  API receives delete request for A123
10:00:00.050  Source database commits DELETED
10:00:00.100  API confirms
10:00:01.100  Search still returns A123
10:00:02.000  Consumer receives delete event
10:00:02.250  Search engine ACKs delete operation
10:00:03.000  Search queries no longer return A123
10:00:05.000  Detail cache is invalidated
~~~

The interval from **source commit** until a **derived read path stops returning deleted data** is called **deletion propagation lag**. When a system has multiple read paths, they can converge at different times.

For a public blog post, search results lagging by a few seconds may just cause poor UX. For confidential documents, personal data, or revoked access, returning stale content even once can be a serious breach. Therefore, deletions must be designed around **business risk**, not merely queue or index throughput.

## 2. "Deleted" can carry four distinct meanings

| Level | Meaning | Example |
| --- | --- | --- |
| **Logical delete at source** | Source marks record inactive | `status = DELETED`, `deletedAt` populated |
| **No longer visible/accessible** | APIs and projections stop serving content within protected scope | Search omits A123; detail GET returns 404/403 appropriately |
| **Physical delete from active stores** | Data or segments reclaimed by the engine | Database drops document; index compaction/merge |
| **Long-term archive/backup handling** | Logs, backups, and archives follow retention and restore policies | Backups expire past retention or undergo dedicated processing |

These levels **do not happen simultaneously**. A search engine may hide results after a refresh while old segments await merging. A database may write a **tombstone** without reclaiming all bytes immediately. CDNs and browsers may retain cached responses; backups taken prior to deletion still hold the record.

Therefore, any "deletion completed" commitment must answer: **deleted from where, unreachable to whom, starting at what time, and proven by what verification?**

### 2.1. Logical delete versus hard delete

A logical delete:

~~~json
{
  "tenantId": "T01",
  "documentId": "A123",
  "status": "DELETED",
  "deletedAt": "2026-11-14T03:00:00Z",
  "revision": 17
}
~~~

Keeping minimal state helps consumers recognize the record was deleted, blocks stale update events from resurrecting it, and supports controlled undo or reconciliation.

**Hard delete** removes the document from normal source access, yet still requires handling logs, backups, tombstones, and derived copies. Avoid keeping entire sensitive payloads indefinitely just for event convenience; when tombstones are needed, prefer **minimal identifiers and revision metadata** governed by retention policies.

### 2.2. Revoking permissions is not deleting content

When revoking permissions:

~~~text
Document A123 still exists.
User U07 no longer has permission to view it.
~~~

The content may remain valid for other users; what must be protected is **the authorization and content-serving path**. Conversely, removing a document completely spans far more storage layers than just changing an ACL.

## 3. Where does derived data live?

~~~mermaid
flowchart TD
    S[("Source DB: A123")] --> E["Outbox / CDC"]
    E --> I["Search indexer"]
    E --> V["Vector / recommendation updater"]
    E --> W["Warehouse loader"]
    S --> C["Redis / application cache"]
    C --> CDN["CDN / edge cache"]
    I --> SI[("Full-text index")]
    V --> VI[("Embedding / recommendation store")]
    W --> DW[("Analytical tables")]
~~~

Each store has a different deletion mechanism:

| Store | What may remain | What must be handled |
| --- | --- | --- |
| Full-text index | Title, snippet, searchable document | Delete exact ID, refresh/visibility |
| Vector index | Multi-chunk embeddings, metadata | Delete every chunk/vector and enforce filters |
| Recommendations | Candidates, related-article lists | Remove ID from candidate sets and precomputed lists |
| Redis/application cache | Objects or cached query results | Invalidate keys, cache versions, TTLs |
| CDN | HTML, thumbnails, static files | Purge/invalidation and proper `cache-control` |
| Materialized views | Projections by owner/tag/status | Delete across every derived access path |
| Warehouse | Snapshots, facts, aggregates, raw events | Delete/recompute policies and lineage |
| Event log | Payloads of historical events | Retention and minimizing sensitive data |
| Backups/archives | Snapshots taken prior to deletion | Retention policies, restores, anti-resurrection |

Not every system has all these components. Step one is **mapping the data flow**, including places storing only titles, thumbnails, excerpts, or embeddings rather than the full document.

## 4. Eventual consistency for delete operations

When the source commits first, downstream stores receive the change afterward:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Source DB
    participant O as Outbox/CDC
    participant W as Worker
    participant I as Search
    C->>S: Delete A123
    S->>O: Store delete change
    S-->>C: Source commit succeeded
    Note over C,I: Search may still hold A123
    W->>O: Consume DocumentDeleted
    W->>I: Delete A123
    I-->>W: Change accepted
    Note over C,I: After refresh, new queries omit A123
~~~

**Eventual consistency** only means copies may lag behind the source temporarily under normal conditions. It does not automatically guarantee:

- Events will never be lost.
- Consumers will never process out of order.
- The target actually deleted the record just because the API returned ACK.
- Data will converge even if a pipeline breaks permanently.
- Old copies cannot be reintroduced by reindexing or restores.

A delete may lag by only a few seconds when healthy; when a consumer halts or events drop, lag can stretch for hours or **never finish**. Hence you need reliable change delivery, deduplication, monitoring, and reconciliation.

## 5. Decomposing lag from source to reader

Define the timestamps:

~~~text
t0  source commits delete
t1  event available in stream
t2  consumer receives event
t3  target index acknowledges delete
t4  target queries stop returning document
t5  all relevant read paths reach required state
~~~

Per branch:

~~~text
Publish lag        = t1 - t0
Queue/consumer lag = t2 - t1
Process/write lag  = t3 - t2
Visibility lag     = t4 - t3
End-to-end lag     = t5 - t0
~~~

An intuitive formula:

\[
L_{\mathrm{delete-visible}} =
L_{\mathrm{publish}} +
L_{\mathrm{queue}} +
L_{\mathrm{process}} +
L_{\mathrm{visibility}}
\]

This formula applies to **one sequential chain**. When search, caches, and the warehouse update in parallel, completion across **all branches** is bounded by the slowest branch, not the sum of all branches.

### 5.1. Delete ACK does not mean immediate invisibility

A near-real-time search engine can acknowledge a delete before queries stop seeing the document. In segment-based engines, **becoming invisible** also differs from **physical data being completely reclaimed**.

Therefore, define measurement milestones accurately:

- **ACK:** target confirms receipt/acceptance per API contract.
- **VISIBLE:** live queries within stated scope no longer return the document.
- **PHYSICAL CLEANUP:** data is reclaimed from underlying storage layers per engine mechanics.

If the SLO states "no longer appears in search," do not measure only up to ACK.

### 5.2. Clocks and measurement evidence

`t0` may be logged by machine A and `t4` by machine B. If clocks skew, subtracting timestamps directly can mislead. Use distributed traces, clock sync, sequences/watermarks, revisions, and verification queries. Client-supplied timestamps are rarely reliable sources for deletion SLAs/SLOs.

## 6. When is deletion lag acceptable?

| Scenario | Risk of stale copies | Protection level to evaluate |
| --- | --- | --- |
| Author deletes a draft | Private list shows it for a few extra seconds | Asynchronous delete, clear UX feedback |
| Deleting a public article | Search returns dead links or missing content | Delete events, status filter, retries |
| Removing policy-violating content | Others keep seeing prohibited content | Block serving through authoritative path |
| Revoking access to confidential docs | Information leak during lag window | Authorization independent of stale projections |
| User-requested personal data erasure | Derived stores or backups retain content | Multi-system deletion workflow, retention, verification |
| Deleting statistical data | Reports briefly inaccurate | Convergence SLO / reconciliation per business rules |
| Pulling an unsafe product | Search or recommendations still suggest it | Block actions at source and prioritize projection cleanup |

**Accepting eventual consistency in search never means accepting unauthorized access.** If someone without permission can still view content via direct URL or snippet, protect **the authorization enforcement path** rather than just waiting for index updates.

### 6.1. Measurable deletion SLO example

Hypothetical example:

> Under normal operating conditions, 99.9% of public article deletions will disappear from search results within 10 seconds of source commit. Past that threshold, alerts fire and detail APIs still block deleted articles.

**99.9% and 10 seconds are purely illustrative**, not benchmarks for any specific product. An SLO must clarify scope:

- Does the clock start at request receipt or source commit?
- Does it end at target ACK or when queries stop returning the content?
- Which regions, tenants, and read paths are covered?
- How are overdue pending deletions counted?
- Do differing data sensitivity tiers share the same SLO?

## 7. How do we ensure delete events are never lost?

A common bug:

~~~text
1. Delete A123 in database -> succeeds
2. Publish DocumentDeleted -> network error
3. API already returned success
4. Search never receives the delete
~~~

When writing to the source and publishing events are two independent steps, a failure between them creates derived data that **never converges**.

### 7.1. Transactional outbox

When the source supports transactions across the needed boundary, update state and append to an outbox in the same commit:

~~~sql
BEGIN;

UPDATE documents
SET status = 'DELETED',
    revision = revision + 1,
    deleted_at = CURRENT_TIMESTAMP
WHERE document_id = 'A123'
  AND status <> 'DELETED';

-- Emit outbox tied to the revision of the update that actually succeeded.
INSERT INTO outbox (
    event_id, aggregate_id, event_type, aggregate_revision, payload
) VALUES (
    'EVT-DELETE-017',
    'A123',
    'DocumentDeleted',
    17,
    '{"documentId":"A123","revision":17}'
);

COMMIT;
~~~

This is **an SQL illustration**, not universal NoSQL syntax; in real implementations, ensure the outbox entry is created only when the update succeeds with the exact revision. A worker reads the outbox and publishes events or updates targets directly.

Outbox eliminates the gap between source commit and publisher, yet **does not automatically deliver exactly-once processing** across the pipeline. If a worker deletes the target and crashes before checkpointing, the event is redelivered. Consumers must handle duplicates safely.

### 7.2. Change Data Capture (CDC)

Another option:

~~~text
Source commits delete
    -> CDC log/stream
    -> connector/broker
    -> search/cache/warehouse consumers
~~~

Verify per product:

- Do delete events include the required ID and partition key?
- Is a pre-image/old document available, or only the document key?
- How are checkpoints and resume tokens protected?
- Is stream retention long enough to survive outages?
- If events expire past retention, do rebuild/reconciliation paths exist?
- On what key is ordering guaranteed between updates and deletes?

Never assume CDC across different databases has the same payload shape or ordering guarantees.

### 7.3. TTL expirations may bypass the API

When the source expires records automatically via TTL, the **`DeleteDocument` controller** may never be invoked. If events are emitted only from the controller, downstream stores retain expired records.

Depending on the engine, combine CDC observing TTL deletes, expiration sweepers, `expiresAt` attributes on projections with read-time checks, or periodic reconciliation. Verify the specific database's behavior; **TTL expiration** and **immediate physical deletion** are not always the same instant.

## 8. Delete event format and ID mapping

A minimal event:

~~~json
{
  "eventId": "EVT-DELETE-017",
  "eventType": "DocumentDeleted",
  "eventSchemaVersion": 1,
  "tenantId": "T01",
  "aggregateId": "A123",
  "aggregateRevision": 17,
  "occurredAt": "2026-11-14T03:00:00Z",
  "payload": {
    "documentId": "A123",
    "deletionKind": "USER_REQUEST"
  }
}
~~~

| Field | Role |
| --- | --- |
| `eventId` | Message identifier preventing duplicate processing |
| `tenantId` | Scopes boundaries and prevents cross-tenant ID collisions |
| `aggregateId` | Identifies the source record |
| `aggregateRevision` | Stops stale events from overwriting the delete |
| `eventSchemaVersion` | Lets consumers handle multiple payload versions |
| `occurredAt` | Business timestamp; does not replace revision |
| `deletionKind` | Distinguishes delete types if policies differ |

Delete events should not carry **the entire sensitive payload** of the record being deleted; otherwise, brokers, logs, and DLQs turn into fresh copies. If downstream stores need derived lookup keys (e.g., tag, owner), pass minimal key metadata or maintain a bounded-retention mapping.

### 8.1. Canonical IDs do not always match target IDs

~~~text
Source documentId   = A123
Search document ID  = T01:A123
Vector chunk IDs    = T01:A123:chunk:1 ... chunk:30
Cache key           = article-detail:T01:A123
CDN asset path      = /T01/A123/thumbnail.jpg
~~~

Consumers must know the ID transformation rules and target index/collection versions. Sending delete `ID=A123` to an index keyed by `ID=T01:A123` returns **not found** while the copy stays intact.

Never treat "not found" as proof of system-wide deletion without verifying the exact index, routing, namespace, and ID.

## 9. Preventing deleted data from resurrecting

Consider the history:

~~~text
revision 15: PUBLISHED
revision 16: UPDATED
revision 17: DELETED
~~~

A consumer may receive:

~~~text
17 (delete)
16 (delayed update)
17 (duplicate delete)
~~~

If it deletes at revision 17 and then upserts revision 16 without version checks, the record **reappears** and can persist until the next mutation.

### 9.1. Version guard

For events carrying **full replacement state**, a standard rule is:

~~~text
incomingRevision < lastAppliedRevision
    -> ignore stale event

incomingRevision == lastAppliedRevision
    -> treat as already-recorded duplicate

incomingRevision > lastAppliedRevision
    -> apply state/delete and persist new revision
~~~

This rule must execute via **atomic/conditional operations where revisions are stored**, or genuine serialization—never by reading revision into memory and issuing a blind write.

If events are **deltas** like "increment counter by 1," intermediate versions cannot simply be skipped; detect gaps/replays or use commutative/idempotent merge semantics.

### 9.2. Minimal tombstone

~~~json
{
  "tenantId": "T01",
  "documentId": "A123",
  "lastRevision": 17,
  "deleted": true
}
~~~

The tombstone preserves proof that the record was deleted at revision 17, rejecting revision-16 updates even after the payload is purged from the index. Retaining the old payload is unnecessary.

Tombstones also need retention policies. Purging tombstones too early while old events still replay lets documents resurrect. Yet retaining tombstones containing personal identifiers indefinitely may violate erasure policies. Balance this via minimal metadata, justified TTLs, replay watermarks, and authoritative state checks.

### 9.3. Delete then recreate with the same ID

If business rules permit reusing `A123`, distinguish **record generations**:

~~~text
aggregateId = A123
generation  = 2
revision    = 1
~~~

or use revisions monotonically increasing across generations. For sensitive content, forbidding ID reuse is far simpler. Otherwise, an old delete can erase a new record, or an old create can resurrect a deleted one.

## 10. Deleting from a search index: ACK, visibility, and cleanup

For search engines, separate:

1. **Delete accepted:** target acknowledges the write API call.
2. **Search visibility updated:** queries in target scope stop returning the document.
3. **Physical cleanup:** segment/file data is reclaimed via engine merges.

An illustrative REST request in Elasticsearch/OpenSearch style:

~~~http
DELETE /articles_v2/_doc/T01%3AA123
~~~

Exact syntax, URL encoding, routing, version conflicts, aliases, and refresh behavior must be checked against your deployed version; this is not a universal API across every search engine.

### 10.1. Refresh and replicas

Near-real-time search engines use a **refresh interval**, so a delete API ACK does not mean queries immediately reflect the change. Forcing a refresh after every delete is expensive under heavy load. To block sensitive content instantly, enforce **checks on the read/authorization path** rather than relying solely on refresh intervals.

### 10.2. Delete-by-ID versus delete-by-query

When exact IDs are known, delete-by-ID makes **idempotency, progress tracking, and verification** far easier.

Delete-by-query suits removing large conditional sets, yet check:

- Does the query properly constrain tenant and scope?
- Can new matching records be created while the job runs?
- Once finished, have all shards/replicas converged?
- Do you need post-refresh verification?
- Could records in older or newer indexes be missed?

A bulk operation with a flawed filter can wipe far more data than intended; enforce guardrails and operational approvals.

### 10.3. Reindexing as a resurrection vector

~~~text
10:00  Begin building articles_v3 from an old snapshot
10:01  A123 deleted at source
10:02  Delete event applied to articles_v2
10:03  Old snapshot indexes A123 into articles_v3
10:04  Alias switches from articles_v2 to articles_v3
~~~

Result: `A123` reappears right after cutover.

A safer reindex workflow requires:

1. An explicit snapshot/watermark boundary.
2. Replaying post-snapshot changes, **including deletes**.
3. Applying revision and tombstone rules.
4. Verifying deleted documents are absent from the new index.
5. Switching aliases/traffic only after criteria pass.
6. Managing the old index per retention and erasure requirements.

Never verify merely by comparing approximate document counts to claim deleted records are gone.

## 11. Caches and CDNs: gone from search, yet readable by URL

Suppose:

~~~text
cache key = article-detail:T01:A123
value     = pre-deletion article content
TTL       = 30 minutes
~~~

If the API reads cache and returns immediately without checking status, anyone holding the direct URL still reads the content even after search removes it.

### 11.1. Cache layers to inspect

- In-process cache on API nodes.
- Shared Redis/Memcached cache.
- Cached query results in GraphQL or search APIs.
- CDN/edge caches storing HTML, images, thumbnails.
- Browser caches/service workers and mobile app caches.
- Autocomplete, recommendations, or pre-rendered feeds.

Not every copy already downloaded to user devices can be revoked instantly. Deletion contracts must separate **halting infrastructure delivery** from erasing local user-saved copies.

### 11.2. Invalidation does not replace authorization

A workflow may dispatch:

~~~text
Delete source
    -> invalidate detail cache
    -> invalidate query caches
    -> purge CDN asset
    -> delete search/vector/recommendation
~~~

If cache invalidation fails, paths serving sensitive content must still **verify authoritative status/permissions**, use trusted version/revocation tokens, or fail closed when verification is unavailable.

Never send sensitive payloads to the frontend first and let frontend code hide them; by then the data is already exposed.

### 11.3. Versioned keys

~~~text
article:T01:A123:revision16
article:T01:A123:revision17
~~~

Versioned cache keys reduce stale reads if the API resolves the authoritative revision before reading. Yet older keys still sit in memory until expiration; this technique does not prove physical deletion.

## 12. Materialized views, analytics, and vector stores

### 12.1. Projections keyed by different attributes

Source `A123` has:

~~~text
owner = U07
tag   = NoSQL
status= PUBLISHED
~~~

Read models:

~~~text
articles_by_owner[U07] -> A123
articles_by_tag[NoSQL] -> A123
recent_articles[T01]  -> A123
~~~

To remove `A123`, consumers must know the **derived keys** where it appeared. If the source hard-deleted it and the event carries only `documentId`, consumers may not know which tag `A123` belonged to.

Solutions include embedding minimal derived keys in the event payload, using CDC pre-images if supported, keeping an `ID -> projection keys` map, or keeping bounded-retention metadata. You do not need to republish the entire document body just to look up a tag.

### 12.2. Analytics and warehouses

A record may appear in:

~~~text
raw_events
article_snapshot
daily_article_counts
owner_activity
~~~

Deleting from snapshots does not automatically purge historical payloads in `raw_events` or fix aggregated tables. You need **data lineage** and explicit policies: which tables must scrub the record, which must recompute, which aggregates may stay, and which retention rules apply.

Never assume aggregated data is harmless by default, nor assume every aggregate must always be wiped in all scenarios. Base that on business contracts and applicable requirements.

### 12.3. Vector indexes and chunks

Article `A123` may be split into 30 chunks producing 30 vectors:

~~~text
T01:A123:chunk:01
T01:A123:chunk:02
...
T01:A123:chunk:30
~~~

Deleting only one representative vector leaves 29 chunks appearing in similarity retrieval. Maintain an `article -> chunk IDs` mapping, delete all chunks, and verify metadata and similarity queries return nothing.

When rebuilding embeddings from old snapshots, chunk resurrection risks reappear; replay deletion state just as with full-text indexes.

## 13. Failure points along the synchronization pipeline

| Failure | Consequence | Mitigation |
| --- | --- | --- |
| Source commits, event publish fails | Target misses delete | Resilient Outbox or CDC |
| Connector stalls | Backlog grows | Retries, lag/age monitoring |
| Stream passes retention | Cannot replay events | Rebuild/reconcile from source |
| Consumer crashes post-delete | Event redelivered | Idempotent deletes |
| Checkpoint saved before target write finishes | Progress lost and delete skipped | ACK only under safe ordering |
| Stale update arrives after delete | Record resurrects | Revision guard/tombstone |
| Wrong tenant/index/document ID | Target returns not found while copy remains | Canonical IDs + mapping + checks |
| Breaking event schema change | Consumer parse failure | Schema versioning/compatibility |
| Target overloaded | Prolonged deletion lag | Bounded queues, backpressure, retries |
| Reindex from old snapshot | Document reappears | Replay deletes and check before cutover |
| Cache invalidation fails | Detail GET serves stale copy | Authoritative read gate + retries |

A **Dead-letter queue (DLQ)** only quarantines failed messages; it does not fix failures itself. Assign owners, alerts, runbooks, payload-repair tools, and replay mechanisms. A single delete event stuck in a DLQ from yesterday can be more severe than thousands of fresh events arriving today.

### 13.1. At-least-once delivery

A consumer may receive:

~~~text
DocumentDeleted A123 rev17
DocumentDeleted A123 rev17
DocumentDeleted A123 rev17
~~~

The result must keep `A123` deleted, never regress revisions, and cause zero harmful side effects. Delete-by-ID is straightforwardly idempotent, yet protect against ID reuse and partially completed secondary targets.

### 13.2. Event ordering is rarely global

A broker may guarantee ordering **within one partition** yet not across partitions. Partitioning events by aggregate ID reduces out-of-order delivery per document, yet does not replace revision guards across replays, parallel workers, failovers, or multiple writers.

## 14. Multi-system deletion workflows require progress tracking

You cannot assume deleting across source + search + Redis + CDN + warehouse is one ACID transaction.

Consumer pseudocode:

~~~text
on DocumentDeleted(event):
    validate schema and tenant
    resolve canonical target IDs
    check revision with an atomic/conditional mechanism
    record deletion version/tombstone
    enqueue or apply delete per downstream target
    retry failed targets idempotently
    record target completion and verification status
    acknowledge event under safe checkpoint policy
~~~

This is a logical flow. **Version checks and tombstone writes require proper concurrency guarantees**, while calls to external services need durable state and retries; you cannot wrap them all into one imaginary atomic statement.

### 14.1. Progress record

~~~json
{
  "requestId": "DEL-1001",
  "tenantId": "T01",
  "documentId": "A123",
  "revision": 17,
  "sourceState": "DELETED",
  "targets": {
    "search": "VERIFIED",
    "detailCache": "VERIFIED",
    "recommendations": "PENDING",
    "warehouse": "QUEUED"
  },
  "requestedAt": "2026-11-14T03:00:00Z"
}
~~~

Status conventions:

- **QUEUED:** task has been recorded.
- **APPLIED/ACKED:** target acknowledged operation via API.
- **VISIBLE/VERIFIED:** read-path check confirms expected state.
- **PENDING:** work still remains.
- **FAILED:** exceeded normal retry count or handling conditions.

Never report "deleted everywhere" when search succeeded while the warehouse remains `PENDING`. For stores lacking direct `GET` verification, define appropriate evidence such as watermarks, job completion markers, or reconciliation—avoiding claims beyond what you can observe.

## 15. Protecting users while projections converge

For data that must never leak, read paths should not blindly trust a potentially stale search index:

~~~text
User -> Search API
      -> Search returns A123 (stale)
      -> API checks authoritative state/permissions
      -> Source reports A123 DELETED
      -> API strips A123 before returning payload
~~~

Crucially, filter out records **before** titles, snippets, highlights, or sensitive metadata leave for the client.

If checking every hit individually is too costly, use batch authorization, reliable revocation lookups, authoritative filters, or revised read models. When permission verification fails for sensitive data, **fail closed** (withhold content) rather than serving stale cache.

Detail `GET` endpoints must verify too, since anyone with a direct URL bypasses search. Autocomplete, facet counts, CDN images, and recommendation cards can also leak deleted content or existence.

## 16. Reconciliation when events fail or are missed

A **reconciliation** job detects projections diverging from the source:

~~~text
1. Select tenant, ID range, or changes since watermark.
2. Read active source records and revisions.
3. Read records in the index/read model.
4. Detect:
   - deleted at source, still present in target
   - live at source, missing in target
   - target holds stale revision
   - record placed in wrong tenant/index
5. Emit idempotent repair operations.
6. Persist watermark, results, and actionable errors.
~~~

When the source **hard-deletes** without keeping IDs or tombstones, knowing "which records were just deleted" is harder. Compare ID sets via snapshots, keep a bounded-retention deletion ledger, or recover from streams/logs within retention.

### 16.1. Reconciliation can also resurrect stale data

~~~text
T0: reconciler snapshots A123 rev15
T1: user deletes A123 rev17
T2: reconciler upserts A123 rev15 into search
~~~

Without revision guards, a repair job fixing missing rows **resurrects** deleted records. Reconciliation must check the latest authoritative source state or use versioned conditional writes—never overwrite blindly.

### 16.2. Full rebuild

When an index is corrupted, an event stream expired past retention, or mappings broke en masse:

1. Take a source snapshot with a consistent watermark.
2. Index valid records.
3. Replay post-snapshot changes, especially **deletes**.
4. Verify deleted records are absent before cutover.
5. Shift traffic to the new index cleanly.

Restoring an old search index from backup can reintroduce deleted records unless post-backup deletes are replayed.

## 17. Measuring SLOs: watch tail lag, not just averages

Suppose a day sees **10,000** deletes; the illustrative target is **99.9%** disappearing from search within **10 seconds** of source commit.

If only **9,985** operations meet the threshold:

\[
\frac{9{,}985}{10{,}000}\times100\% = 99{,}85\%
\]

The **99.9% target failed** even if average lag looks tiny.

### 17.1. Metrics to track

| Metric | Meaning |
| --- | --- |
| `deletion_visibility_lag` | Time from commit until target stops returning record |
| `deletion_publish_lag` | Lag publishing delete into stream |
| `deletion_consumer_lag` | How long events wait for consumers |
| `oldest_pending_delete_age` | Age of the oldest unfinished delete event |
| `pending_deletions_by_target` | Queued work per search/cache/vector/warehouse |
| `deletion_retry_count` | Retry volume |
| `deletion_dlq_count` | Unresolved deletes in DLQ |
| `stale_deleted_document_count` | Records deleted at source yet present in targets |
| `delete_resurrection_count` | Records recreated by stale updates or reindexes |
| `reconciliation_repairs` | Mismatches repaired |
| `deletion_slo_compliance` | Share of deletes meeting deadlines by data class |

**Do not count only completed deletes.** Overdue pending deletes must count as violations; otherwise, dashboards look healthier than reality.

### 17.2. Age matters more than raw backlog count

A queue holding 1,000 brand-new events may be normal load. A queue holding 1 sensitive delete stuck for 24 hours can be far worse. Track **oldest pending task age** and group metrics by risk tier.

### 17.3. Verifying target state

If an SLO governs search visibility, measurements must confirm **search queries no longer return the document** within scope. Where targets cannot be queried directly by ID, use completion markers, watermarks, batch checks, or well-bounded verification methods.

## 18. Bulk deletions: load and cost also drive lag

A tenant offboarding, retention cutoff, or mass takedown can generate hundreds of thousands to millions of deletes.

~~~text
Source delete events
  -> bounded queue
  -> batch workers
  -> target delete API
  -> retry transient errors with backoff
  -> safe checkpoints
~~~

Controls needed:

- Concurrency and batch sizes tuned per target.
- Backpressure when search/indexes saturate.
- Exponential backoff with jitter to avoid retry storms.
- Priority lanes separating sensitive deletes from analytics cleanup.
- Resource caps protecting live read/write availability.
- Watermarks and progress tracking showing completed scope.

Delete-by-query works well for large sets yet requires defining **snapshot/scope**, handling records inserted mid-run, and final verification. A buggy tenant filter can do far more damage than sync lag.

## 19. Restores and backups can resurrect data

~~~text
09:00  Source backup still holds A123
10:00  User deletes A123
10:05  Search/cache delete accordingly
11:00  Incident forces restoring 09:00 backup
11:10  Reindex from restored source sees A123 again
~~~

Without replaying post-backup deletion logs or tombstones, `A123` reappears.

A sound restore procedure requires:

1. Identifying the backup timestamp and subsequent changes.
2. Replaying mandatory updates/deletes in proper order/version.
3. Reapplying critical deletion lists before reopening serving traffic.
4. Rebuilding projections from the properly reconciled source.
5. Verifying deleted records have not reappeared.

Backups and archives follow separate retention policies. With immutable backups, scrubbing bytes inside every snapshot immediately may be infeasible; state retention rules, expiry windows, access controls, and restore-time reapplication clearly instead of promising impossible guarantees.

## 20. Step-by-step design for a Delete Article feature

### Step 1 — Define the contract

~~~text
API: DELETE /articles/{articleId}
Authorization: verify owner/tenant
Source completion: source commits DELETED state
Read authorization: from appropriate boundary, stop serving unauthorized content
Search: converges within measured SLO
Analytics/backups: handled per dedicated retention and policies
Response: distinguish source deletion from in-progress downstream cleanup
~~~

### Step 2 — Reliable source write and event emission

~~~text
transaction/atomic scope:
    verify ownership and current state
    update status=DELETED, revision++
    append outbox DocumentDeleted(articleId, revision, tenantId)
commit
~~~

If `DELETE` is retried, enforce idempotent semantics. Never bump revisions or emit endless new events simply because a client retried after a timeout.

### Step 3 — Protect critical read paths

Detail APIs verify authoritative state. Search APIs can filter deleted records server-side before returning titles/excerpts. Never treat cache TTL as a security boundary.

### Step 4 — Consumers update each store

~~~text
Search: delete article + chunks, handle revisions/refresh
Redis: invalidate detail/query keys
Vector: delete all embedding chunks
Recommendations: drop article from candidate lists
Warehouse: apply retention/delete policy
~~~

Consumers run independently with retries and state tracking. One target's ACK never implies all targets finished.

### Step 5 — Monitor and reconcile

Track source commit, event age, target ACK, and target visibility. Alert on overdue deletes, maintain DLQs, run reconciliation, and keep drift-repair playbooks.

### Step 6 — Guard reindexing and restores

Every snapshot rebuild must replay deletion state and verify cleanliness before shifting traffic.

## 21. Testing typical failure scenarios

### 21.1. Consumer paused

Delete `A123` at the source with consumers paused in a test environment. Verify detail APIs leak nothing unauthorized while search stays stale. Resume consumers and verify search converges.

### 21.2. Out-of-order events

~~~text
DocumentDeleted A123 revision17
DocumentUpdated A123 revision16
~~~

Expected result: `A123` **does not resurrect**. Requires revision/tombstone checks with real concurrency protection.

### 21.3. Duplicate events

~~~text
DocumentDeleted A123 revision17
DocumentDeleted A123 revision17
~~~

Consumers remain idempotent without infinite error loops. Verify ID/namespace accuracy before treating "not found" as valid completion.

### 21.4. Crash before checkpoint

Consumer deletes from target, then crashes before acknowledging the event. Upon redelivery, the final state remains correct.

### 21.5. Automatic TTL deletion

Let a source record expire via TTL without hitting the controller. Verify downstream targets receive the change via the chosen mechanism or read paths filter expired entries.

### 21.6. Reindex from an old snapshot

Build a new index from a snapshot containing `A123`, replay deletes, and verify before cutover that `A123` is absent.

### 21.7. Restore prior to delete

Restore a backup predating `A123`'s deletion, replay the deletion log, and verify all projections before opening traffic.

### 21.8. One target fails persistently

Search confirms clean while the vector store is unreachable. Workflow remains pending, retries, and refuses to report "deleted everywhere."

## 22. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| DELETE returning 200 means all copies are gone | Holds only within the ACK contract |
| Missing from search means physical bytes are erased | Visibility differs from cleanup, compaction, and backups |
| TTL emits an immediate delete event everywhere | TTL/event behavior varies by database |
| Eventual means convergence even if events drop | Requires reliable delivery, replays, and reconciliation |
| Duplicate delete events are unrecoverable errors | Consumers should be idempotent |
| Stale updates won't affect a deleted record | They can resurrect documents without version guards |
| Deleting from primary search is enough | Caches, CDNs, vectors, recommendations, and analytics also hold data |
| Delete-by-ID not found means all indexes are clean | Could be wrong ID/routing/index or another copy |
| Reindexing from old snapshots is always safe | Must replay post-snapshot deletes |
| Backups exist only to recover data | Restoring old backups can resurrect deleted records |
| Having a DLQ solves errors | DLQs need owners, alerts, and replays |
| Low average lag is good enough | Tail latency and stuck deletes matter critically |
| Client-side filtering is enough for security | Data must be blocked before leaving the server |

## 23. Practice exercises

### Exercise 1: Computing lag

~~~text
source commit = 10:00:00.000
event publish = 10:00:00.100
consumer read = 10:00:01.500
index ACK     = 10:00:01.800
query clean   = 10:00:02.400
~~~

**Question:** What are the end-to-end search visibility lag and the post-ACK visibility lag?

**Hint:** **2.4 seconds** and **0.6 seconds** respectively, assuming synchronized clocks and consistent measurement points.

### Exercise 2: Late-arriving update

~~~text
v8 DocumentUpdated
v9 DocumentDeleted
~~~

A consumer receives `v9` before `v8`. If it deletes at `v9` and upserts `v8`, what happens?

**Hint:** Data resurrects. Needs atomic tombstone/version guards or an equivalent mechanism.

### Exercise 3: Stale cache

Search drops article `A123` after 2 seconds, yet detail cache serves content for 30 minutes.

**Question:** Has the system guaranteed "article cannot be viewed after deletion"?

**Hint:** No. Cache invalidation and authoritative state/permission checks on the detail path are required.

### Exercise 4: TTL-driven deletion

Sessions expire automatically in the database while consumers only listen to events from `DeleteController`.

**Question:** Where can stale data linger? Propose a fix.

**Hint:** Projections never hear about TTL-deleted source records. Use CDC if supported, `expiresAt` on read paths, expiration sweepers, or reconciliation.

### Exercise 5: Tag-based projection

Document `A123` had tag `NoSQL`, yet the source hard-deleted it and the event carries only `documentId`.

**Question:** How does the consumer know to remove `A123` from the `NoSQL` tag list?

**Hint:** Emit minimal pre-image metadata, maintain an `ID -> projection keys` map, or keep a bounded tombstone; no need to rebroadcast the entire payload.

### Exercise 6: Computing SLO compliance

Out of 20,000 deletes, 19,970 finish within 10 seconds. Target is 99.9%.

**Hint:** \(19{,}970/20{,}000 = 99{,}85\%\), so **SLO missed**.

### Exercise 7: Reindex resurrection

Index `v2` already deleted `A123`; index `v3` is built from an older snapshot predating the delete, and then the alias flips to `v3`.

**Hint:** Replay post-snapshot deletes and verify deletion state in `v3` before cutover.

### Exercise 8: Backup restore

The 09:00 backup holds `A123`; `A123` is deleted at 10:00; at 11:00 the 09:00 backup must be restored.

**Hint:** Reapply deletes from logs/tombstones after the backup timestamp, rebuild projections, and verify `A123` does not reappear before opening traffic.

### Exercise 9: Bulk deletion

A tenant `T01` deletion job is running while new records arrive and part of `delete-by-query` fails.

**Hint:** Pin scope/time boundaries, monitor progress, retry failures, coordinate writers if needed, and reconcile outcomes; never trust raw deleted counts returned by the job alone.

### Exercise 10: Completion status

~~~text
Source: DELETED
Search: VERIFIED
Cache: VERIFIED
Vector: PENDING
Warehouse: QUEUED
~~~

**Question:** Can you announce "completely deleted"?

**Hint:** Not yet. Confirm only the layers verified within their scopes; vector and warehouse are still processing.

## 24. Conclusion

In multi-projection NoSQL architectures, **deleting at the source begins the deletion lifecycle**, not the moment every store clears simultaneously. Search indexes, caches, CDNs, vector stores, recommendations, analytics, and backups all have distinct retention, update, and observability behaviors.

Deletion lag should be measured from **source commit until live read paths stop returning data within committed bounds**, rather than stopping at event dispatch or target ACK. Sensitive content must be protected **immediately at authorization and serving boundaries**, without waiting for eventual convergence across projections to block unauthorized access.

A reliable design combines **outbox/CDC, stable IDs and revisions, idempotency, anti-resurrection tombstones, retries, per-target lag metrics, reconciliation, and delete-aware reindex/restore procedures**. Only by separating **logical delete, invisibility, physical reclamation, and long-term archive/backup handling** can a system make accurate, verifiable deletion commitments aligned with business risk.
