# Version Conflicts, Concurrent Updates, and Reindexing

## 1. Real-World Problem: Search Can Return Stale Versions Even After Writes Succeed

A commerce platform uses **MongoDB** as the authoritative source for orders; a Java service consumes events from an outbox/CDC stream and updates **Elasticsearch** or **OpenSearch** to support keyword search, status filtering, and analytics. A customer just paid for order `O-108`, yet the search page still displays `PENDING`. Another consumer could even overwrite `PAID` backward with `PENDING` after `PAID` was already indexed.

This is not simply "the index hasn't refreshed yet." There are at least three separate layers of issues:

1. **Near-real-time (NRT) visibility:** the record has been accepted by the search engine, yet does not appear in search queries until an appropriate refresh runs.
2. **Concurrent/stale writes:** two workers mutate the same document concurrently or an older event arrives after a newer one, causing index state to regress relative to the source version.
3. **Reindexing:** when mappings, analyzers, or document structures change, the system must build a new index from old data and cut over traffic without dropping ongoing updates.

Within the **Search Stores** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, this lesson connects to the broader module scope: Java applications working with NoSQL document, key-value, wide-column, and graph models; selecting drivers and designing reads/writes across MongoDB, Redis, Cassandra, and Neo4j while evaluating indexes, consistency, transactions, scaling, and failures. Here the search store is a **derived read model for search queries**, not an automatic replacement for the authoritative operational store.

After this lesson, you will be able to:

- Distinguish **source-of-truth revision**, `_seq_no`/`_primary_term`, internal `_version`, and when a document becomes visible to search.
- Explain **optimistic concurrency control (OCC)** and why two writers reading the same document can conflict.
- Use `if_seq_no`/`if_primary_term`, `version_type=external`, and appropriate `_update` operations for the right purposes.
- Distinguish `409 version_conflict_engine_exception`, HTTP timeouts, and eventual search lag.
- Design event consumers with replay, retries, deduplication, and out-of-order protection across updates and deletions.
- Build **index v2**, backfill data, catch up concurrent changes, verify results, and swap **aliases** with a rollback plan.
- Write Java code with Elasticsearch Java API Client 8.x for applicable APIs, and identify adjustments needed when deploying OpenSearch.
- Test contention, refreshes, reindexing, cutovers, mid-flight failures, and key monitoring metrics.

> **Design principle:** When a search index holds derived data, **the business source owns version ordering**; the search engine maintains and serves the index following that order. Never let thread scheduling or HTTP request arrival order decide which version is "newer."

## 2. Data Layers and the Path of a Change

### 2.1. A Typical Architecture

~~~mermaid
flowchart LR
    A["Java Order API"]
    M[("MongoDB\nauthoritative source")]
    O["Outbox / CDC\nversioned events"]
    Q["Broker\npartitioned by aggregate"]
    I["Java Indexer\nidempotent and version-aware"]
    S[("Search indices\norders-v1 / orders-v2")]
    U["Search API\nread alias"]
    A -->|"Transaction writes order + outbox"| M
    M --> O --> Q --> I -->|"Index / Update / Delete"| S
    U --> S
~~~

Sample event:

~~~json
{
  "eventId": "evt-9d6e",
  "aggregateType": "Order",
  "aggregateId": "O-108",
  "tenantId": "t-01",
  "revision": 42,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T09:15:00Z",
  "payload": {
    "status": "PAID",
    "customerId": "C-19",
    "totalMinor": 255000
  }
}
~~~

`revision=42` must be issued by the authoritative source **monotonically per aggregate**, not incremented arbitrarily by consumers. When MongoDB increments `revision` inside the same transaction as the order/outbox write, it establishes a clear boundary distinguishing older vs. newer events **for that order**.

An older event carrying `revision=41` arriving after event 42 must not overwrite the search document backward. `occurredAt` timestamps support observability/auditing only; never trust wall-clock timestamps across producers as the primary version arbiter without ordering guarantees.

### 2.2. Consistency Layers to Define Independently

| Layer | Question | Example |
|---|---|---|
| Business source | What is the latest committed state? | MongoDB: order `O-108` revision 42, status `PAID` |
| Event transport | Up to what point has the consumer processed? | Checkpoint per partition and event revision |
| Search index state | Which revision does the index currently hold? | Indexed document `sourceRevision=42` |
| Search visibility | Do `_search` queries see the new mutation yet? | Pre-refresh: search may still see revision 41 |
| Read contract | Does the user require read-your-writes? | GET order directly from source or wait on projection |

**Never equate "index request returned 200/201" with "all search queries immediately see the new version."** Beyond refresh, check consistency, replication, and routing across shards, replicas, and multi-region setups.

### 2.3. Document IDs Must Be Deterministic

~~~text
document_id = encode(tenantId, orderId)

Readable example: t-01|O-108
Index document:
  tenantId = t-01
  orderId = O-108
  sourceRevision = 42
~~~

Encoding must prevent component collisions (e.g., via length-prefixing or escaping) and remain stable across all retries and reindexes. Never generate a fresh random UUID per attempt, or one order produces duplicate documents. In multi-tenant setups, keep tenant scope in both IDs and query filters/authorization; storing `tenantId` in the document alone does not enforce access control.

## 3. Elasticsearch/OpenSearch Are Near-Real-Time, Not Instant Synchronous Reads

### 3.1. Acknowledged Writes and `_search` Visibility Are Distinct Milestones

An accepted write enters engine buffers before a refresh opens a new search segment to queries. `GET /index/_doc/id` follows a separate real-time GET path in Elasticsearch, whereas `_search` queries the inverted index and may lag behind until refresh.

~~~mermaid
sequenceDiagram
    participant J as Java Indexer
    participant W as Search write API
    participant F as Refresh / reader
    participant A as Search API
    J->>W: Index O-108 revision=42
    W-->>J: Ack mutation
    A->>F: Search status=PAID immediately
    F-->>A: May not see O-108 yet
    Note over W,F: Refresh runs later
    A->>F: Search again
    F-->>A: Observes revision=42
~~~

This explains why `_search` might lag right after a write. However, **never** blame NRT alone if logs show the document was actually overwritten backward by an older event revision.

### 3.2. `refresh`, `refresh=wait_for`, and Why Not Refresh Every Document

Elasticsearch operations commonly accept refresh options, for example:

~~~http
PUT /orders-v1/_doc/t-01%7CO-108?refresh=wait_for
Content-Type: application/json

{"tenantId":"t-01","orderId":"O-108","sourceRevision":42,"status":"PAID"}
~~~

- **Omitted `refresh`:** relies on the index's scheduled refresh policy; best for throughput.
- **`refresh=wait_for`:** holds the response until an eligible refresh exposes the write per API semantics. Adds latency and blocks if refreshes stall; never creates a cross-service transaction.
- **`refresh=true`:** triggers an immediate refresh on involved shards; calling it per event spawns tiny segments, inflates merge/I/O load, and degrades throughput.

Refresh differs from **flush, translog, replica acknowledgments, and durability**. Never use `refresh=true` to claim an entire workflow is durable or instantly consistent across remote replicas or regions.

### 3.3. When Is Read-Your-Writes Needed?

| Endpoint | Requirement | Read Path to Consider |
|---|---|---|
| Keyword order search listing | Tolerates brief seconds of lag | Eventual search index |
| Order detail right after state change | Must match source accurately | Query MongoDB/source by known ID |
| Admin screen requiring "indexed up to rev 42" | Verifiable freshness | Projection checkpoint + bounded read barrier |
| Trend analytics on derived data | Tolerates reported lag | Search + measured ingest/refresh lag |

If the source is Cassandra or MongoDB while the search store is a projection, waiting on search refresh **never pulls in events that have not reached the indexer yet**. Separate *transport/consumer lag* from *refresh lag*.

## 4. Why Concurrent Updates Cause Lost Updates

### 4.1. Races in Client-Side Read–Modify–Write

Suppose a document currently holds:

~~~json
{"orderId":"O-108","status":"PENDING","tags":["new"],"sourceRevision":40}
~~~

Two workers both GET revision 40:

~~~text
Worker A: reads rev 40, adds tag "priority"
Worker B: reads rev 40, sets status "PAID"

A sends A's full document snapshot.
B sends B's full document snapshot.

With unconditional full overwrites, whichever writer arrives second
wipes out the first writer's change.
~~~

Bad outcome: `PAID` regresses to `PENDING` because A re-sent a stale status, or `"priority"` vanishes because B sent an outdated snapshot. Outcome depends on network timing rather than business rules.

### 4.2. Partial `_update` Does Not Automatically Enforce All Business Invariants

Elasticsearch `_update` modifies fields on the shard via partial documents or scripts. While that avoids a client fetching and replacing the entire document, it **does not** resolve:

- Two scripts carrying conflicting business logic or opposite ordering.
- Stale events arriving after newer events.
- Concurrent edits to the same field from different source versions.
- Atomic updates spanning multiple documents or indexes.

A scripted counter increment works for certain direct counters, yet replaying events in a projection double-increments without deduplication. Always ask first: **is this document the source of truth, or a projection of another source?**

### 4.3. Conflict Taxonomy Table

| Scenario | Root Cause | Strategy |
|---|---|---|
| Two users edit the same search-as-primary document | Concurrent writes | OCC via `_seq_no` and `_primary_term` + resolve business conflict |
| Event rev 41 arrives after rev 42 | Out-of-order delivery | Per-aggregate source revision; skip/reject stale |
| Event redelivered | At-least-once delivery | Deterministic IDs, idempotent indexing/revision checks |
| Two fields owned by two separate sources | No single document owner | Split aggregates/merge policies or separate projections |
| Index v2 reindexed from older data | Old copy vs. live writes | Backfill + CDC catch-up + checkpoints |
| Query misses an ACKed write | NRT refresh or consumer lag | Measure lag, use read barriers, or read primary source |
| Delete followed by old upsert event | Tombstone/version expiry | Versioned deletes + durable source tombstones/replay |

General rule: **before retrying a 409, know who owns the state and whether retrying changes business semantics.**

## 5. Version Concepts That Must Never Be Mixed

### 5.1. Comparing Version Types

| Version Marker | Who Issues It? | Purpose | Limitations |
|---|---|---|---|
| `sourceRevision` | Business source | Change ordering of **one aggregate** across events/reindexes | Needs monotonic protocol, handling deletes and recreates |
| `_seq_no` | Search primary shard | Mutation order on a shard within one index | Not a durable business revision across reindexes |
| `_primary_term` | Engine | Identifies primary shard generation; paired with `_seq_no` for OCC | Not interchangeable across indexes |
| Internal `_version` | Engine | Engine document metadata version per API | Never replaces source revisions; semantics vary by API/version |
| Broker offset | Broker/partition | Stream consumption checkpoint per partition | Does not automatically order across all aggregates |
| Wall-clock timestamp | Producer/DB/server | Auditing and display | Clock skew and ties prevent strict ordering |
| Alias/schema generation | Deployment | Identifies which index/mapping serves traffic | Says nothing about whether a doc caught up to source revision |

### 5.2. `_seq_no` and `_primary_term` Belong to One Concrete Index

Elasticsearch uses **sequence number** + **primary term** for optimistic concurrency. Reading a document returns both tokens; conditional writes succeed only if the document remains unchanged since that read.

~~~text
GET orders-v1/_doc/id:
    _seq_no = 118
    _primary_term = 3
    _source.sourceRevision = 42

Index/Update/Delete with:
    if_seq_no = 118
    if_primary_term = 3
~~~

If another writer modified the document after GET, the write fails with a version conflict. Never take `_seq_no=118` from `orders-v1` and pass it against `orders-v2`; each index maintains independent metadata even for identical document IDs.

### 5.3. Source Revision Is Business Order, Not Search Index Order

If MongoDB order `O-108` transitions:

~~~text
rev 40: PENDING
rev 41: PAYMENT_AUTHORIZED
rev 42: PAID
~~~

consumers must prevent rev 41 from overwriting rev 42. `_seq_no` tracks only which mutation arrived last **on that index**; if a consumer writes rev 42 then blindly writes rev 41, rev 41 gets a higher `_seq_no` despite holding stale business state.

Therefore you need either an **authoritative source version guard** or a replay/checkpoint protocol preserving per-aggregate order.

## 6. OCC with `if_seq_no` and `if_primary_term`

### 6.1. Read–Modify–Conditional Write Flow

~~~mermaid
sequenceDiagram
    participant A as Java worker A
    participant B as Java worker B
    participant E as Search index
    A->>E: GET id
    B->>E: GET id
    E-->>A: seq_no=118, term=3
    E-->>B: seq_no=118, term=3
    A->>E: PUT if_seq_no=118, term=3
    E-->>A: 200 / mutation applied
    B->>E: PUT if_seq_no=118, term=3
    E-->>B: 409 version conflict
    B->>E: GET latest, re-evaluate business invariant
~~~

Strength: only one writer mutates the document against the read snapshot. Limit: **409 does not auto-resolve business conflicts**; worker B must reload current state and re-verify whether its mutation remains valid.

### 6.2. Illustrative REST Flow

~~~http
GET /orders-v1/_doc/t-01%7CO-108
~~~

Sample response:

~~~json
{
  "_index": "orders-v1",
  "_id": "t-01|O-108",
  "_seq_no": 118,
  "_primary_term": 3,
  "_source": {
    "tenantId": "t-01",
    "orderId": "O-108",
    "sourceRevision": 42,
    "status": "PAID"
  }
}
~~~

Conditional write (numbers purely illustrative):

~~~http
PUT /orders-v1/_doc/t-01%7CO-108?if_seq_no=118&if_primary_term=3
Content-Type: application/json

{"tenantId":"t-01","orderId":"O-108","sourceRevision":43,"status":"SHIPPED"}
~~~

If the document changed since GET, the server rejects the write with HTTP `409`. Distinguish this from mapping errors, JSON parse errors, missing permissions, and dropped connections.

### 6.3. When to Choose OCC

OCC fits when **the application mutates stateful documents directly in the search store** and wants to avoid lost updates. For a read-model projection, OCC alone is insufficient: it only guards against concurrent attempts sharing a `_seq_no`, without proving which attempt holds the latest `sourceRevision`.

For projections, combine **source revision checks with OCC**: read current `sourceRevision`, compare against the incoming event, then conditionally write with `_seq_no`/`_primary_term`. On 409, reload and re-check `sourceRevision` rather than retrying blindly.

## 7. Reconciling Event Versions: Stopping Data Regression

### 7.1. Three Expected Behaviors

Suppose the index currently holds revision 42:

| Incoming Event | Behavior |
|---|---|
| Revision 43 | Apply if payload is valid and invariants hold |
| Revision 42, identical event/payload | Duplicate: no-op or idempotent ACK |
| Revision 41 | Stale: never overwrite revision 42 |
| Revision 42, differing payload | **Data integrity conflict**: never pick arbitrarily |
| Revision 50 missing 44..49 | Policy-dependent: full snapshots may apply; delta patches require missing events |

Not all events are **full replacement snapshots**. If events carry deltas ("add tag", "increment count", "remove link"), skipping intermediate revisions loses effects. Know your event model and whether projections can hydrate directly from **latest source state**.

### 7.2. Full-Document Writes vs. Partial Updates

**Full-state events/snapshots** carry every field needed in the search doc (or enough to hydrate from source) plus a revision. If rev 50 arrives after rev 42, the consumer replaces the document with rev 50 once permissions and encoding check out.

**Delta events** carry only incremental changes:

~~~json
{"aggregateId":"O-108","revision":43,"operation":"ADD_TAG","tag":"priority"}
~~~

Skipping event 43 while applying rev 44 leaves `"priority"` permanently missing. Handle this by:

- Enforcing per-aggregate sequential processing and retaining/replaying missing offsets.
- Collapsing into full snapshots at the source and re-hydrating whenever a gap appears.
- Using deterministic fold functions paired with durable version checkpoints.

Never take `max(revision)` without verifying delta vs. snapshot payload semantics.

### 7.3. Why "Last Arrival Wins" Fails

~~~text
t0  source rev 41 = PENDING
t1  source rev 42 = PAID
t2  worker B receives rev 42 and indexes PAID
t3  worker A retry sends rev 41 and indexes PENDING
~~~

Without write guards, the search doc regresses to PENDING. That is an ordering/retry bug, **not refresh lag**. Stamping `lastIndexedAt=now()` makes stale data look even fresher.

## 8. Version Conflicts Do Not Automatically Mean Infrastructure Failures

### 8.1. Classifying Responses

| Situation | Interpretation | Action |
|---|---|---|
| `200/201` from index/update | Mutation accepted by search engine | Record index outcome; check visibility separately |
| `409 version_conflict_engine_exception` | OCC/external guard rejected unmet condition | Classify stale/duplicate/concurrent; never retry same payload forever |
| `404 document_missing_exception` on update | Document absent for partial update | Upsert/hydrate from source or flag contract violation |
| Mapping/parsing exception | Payload violates index mapping | Route to DLQ/quarantine; fix data or schema |
| `429` / rejected execution | Cluster overloaded / resource limits hit | Backoff/jitter, resize bulks, inspect hot shards |
| `503` / network timeout | Uncertain whether mutation applied | Reconcile by ID/revision; replay safely |
| `_search` misses document | NRT/ingest lag or bad query | Compare `GET`, refresh checkpoints, filters, routing |

**Never return HTTP 500 to end users merely because an old event hit 409** when the index already holds a newer valid version. That is an expected no-op tracked by its own metric. Conversely, a 409 from two users editing simultaneously may map to `409 Conflict` or `412 Precondition Failed` so the caller resolves the edit.

### 8.2. Retries Need Budgets and Stopping Branches

Projector worker flow:

~~~text
if event.revision < indexed.sourceRevision:
    ACK as STALE_SKIPPED
else if equal:
    verify eventId/fingerprint, ACK duplicate or quarantine mismatch
else:
    attempt conditional update
    on 409:
        GET latest
        re-check sourceRevision
        bounded retry only if event still newer
    on transient failure:
        backoff + reconciliation + retry within budget
~~~

This is **application logic**, not a built-in REST feature. Reading `sourceRevision` then issuing an unguarded `PUT` still leaves a race between GET and PUT; enforce the condition inside the search store (via OCC or external versioning).

## 9. External Versioning: Using Source Versions as Write Gates

### 9.1. How `version_type=external` Works

When each document has a **strictly increasing integer version** issued by the source, compatible Elasticsearch index/delete APIs support **external versioning**. Writes succeed only if the incoming version is **strictly greater** than the stored version.

~~~http
PUT /orders-v1/_doc/t-01%7CO-108?version=42&version_type=external
Content-Type: application/json

{"tenantId":"t-01","orderId":"O-108","sourceRevision":42,"status":"PAID"}
~~~

Once version 42 is stored, retrying version 42 returns `409`. If event version 41 arrives after 42, the engine rejects it rather than regressing state.

Benefit: **version comparison executes atomically inside the search engine** without requiring a client GET–PUT round trip. Caveat: versions must be valid positive integers increasing monotonically per **document identity**, never resetting arbitrarily upon recreate.

### 9.2. Why `external_gte` Requires Caution

Some Elasticsearch versions support `version_type=external_gte`, allowing incoming versions **greater than or equal to** stored versions. While convenient for same-version replays, two messages sharing a version with differing payloads allow the later arrival to overwrite valid data:

~~~text
Event A: revision=42, status=PAID
Event B: revision=42, status=PENDING

external_gte may allow both A and B to write
because their revisions are equal.
~~~

Only consider `external_gte` when the source strictly guarantees **identical `(key, revision)` always maps to identical snapshot bytes/semantics**. Never enable it merely to hide 409s without checking payload integrity. Strict `external` paired with verified duplicate checks is usually safer to reason about.

### 9.3. Do Not Assume Identical Version Parameters Across Every REST Operation

External versioning and conditional writes apply to **specific API scopes**. Never assume `_update`, `_bulk`, `_delete_by_query`, and `_reindex` all accept identical version parameters and retry semantics. Check exact support per **product, major version, and endpoint**.

For OpenSearch, REST shapes overlap heavily, yet Java clients, compatibility matrices, request builders, and versioned features diverge. **Never drop Elasticsearch Java API Client 8.x into an OpenSearch codebase** expecting all methods to align; select the product-specific SDK.

### 9.4. Deletes and Tombstones: The Document Resurrection Trap

Deletions pose a major versioning hazard:

~~~text
rev 42: UPSERT Order=PAID
rev 43: DELETE Order
rev 41: UPSERT Order=PENDING arrives much later
~~~

When a document is physically deleted, the search engine retains deletion version metadata only for a **bounded GC window** per index policy. An old upsert arriving after that metadata expires can **resurrect** the document. Reindexing into a fresh index also starts with empty version metadata.

Defenses:

- Have the **authoritative source** retain final revisions and deleted/tombstone state across the replay window (or long-term when needed).
- Have consumers hydrate **current full state** from the source: if the source reports deleted, refuse to index old events.
- Retain logical tombstones (`deleted=true` with latest `sourceRevision`) in projections when query/privacy rules permit, filtering them out of user queries.
- Include **DELETEs** and upsert/delete ordering in rebuilds/cutovers rather than scanning only surviving records.
- Align log/ledger retention and repair jobs with maximum consumer offline windows.

Versioned search deletes help catch near-term races, yet **never substitute for durable deletion state** across long delays or rebuilds.

## 10. Java: Optimistic Concurrency with Elasticsearch Java API Client 8.x

### 10.1. Application-Scoped Client Lifecycle

Examples use **Elasticsearch Java API Client 8.x** (`co.elastic.clients.elasticsearch.*`). Do not use verbatim for OpenSearch; select the OpenSearch Java client/API matching your server version and verify conflict handling.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

public final class SearchClientFactory implements AutoCloseable {
    private final RestClient lowLevel;
    private final RestClientTransport transport;
    private final ElasticsearchClient client;

    public SearchClientFactory(String host, int port, String scheme) {
        // Structural demo: production must configure TLS, auth,
        // timeouts, credential providers, and safe trust verification.
        this.lowLevel = RestClient.builder(
                new HttpHost(host, port, scheme)).build();
        this.transport = new RestClientTransport(
                lowLevel, new JacksonJsonpMapper());
        this.client = new ElasticsearchClient(transport);
    }

    public ElasticsearchClient client() {
        return client;
    }

    @Override
    public void close() throws java.io.IOException {
        transport.close();
        // Transport owns RestClient here;
        // avoid creating/closing a new RestClient per HTTP request.
    }
}
~~~

In production:

1. Initialize client, transport, and pools once at startup; close cleanly on shutdown.
2. Enforce TLS verification and infrastructure auth; never hardcode passwords or disable trust checks.
3. Configure timeouts, concurrency limits, and bounded retry/backoff per SLA.
4. Scope index/alias credentials by role and tenant; never accept arbitrary index names from users.
5. Verify package names and constructors against your **pinned dependency version**; major releases can alter builders.

### 10.2. A Versioned DTO for Search Projections

~~~java
public record OrderSearchDoc(
        String tenantId,
        String orderId,
        long sourceRevision,
        String status,
        long totalMinor
) {}
~~~

Embedding `sourceRevision` **inside the document** lets application logic compare it on reads, independent of the index's `_seq_no` and `_primary_term`.

Monetary values use `long totalMinor` to avoid floating-point drift; production code also stores currency and validates inputs rather than summing different currencies together.

### 10.3. Repository Applying Full-State Events via `GET` + OCC

This snippet demonstrates:

- Existing doc: compares `sourceRevision`, then conditionally writes via `if_seq_no`/`if_primary_term`.
- Missing doc: uses `create` (never unguarded `index`) so at most one concurrent contender creates it.
- On 409: **re-reads state** and re-evaluates rather than blindly retrying.
- Network timeouts/`IOException`: **never** swallowed or treated as normal version conflicts.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch.core.GetResponse;
import java.io.IOException;
import java.util.Objects;

public final class OrderIndexProjector {
    public enum ApplyOutcome {
        APPLIED,
        DUPLICATE,
        STALE_SKIPPED,
        INTEGRITY_CONFLICT,
        RETRY_LATER
    }

    private final ElasticsearchClient client;
    private final String index;

    public OrderIndexProjector(
            ElasticsearchClient client, String index
    ) {
        this.client = Objects.requireNonNull(client);
        this.index = Objects.requireNonNull(index);
    }

    public ApplyOutcome applySnapshot(
            String stableDocId, OrderSearchDoc incoming
    ) throws IOException {
        Objects.requireNonNull(stableDocId);
        Objects.requireNonNull(incoming);
        if (incoming.sourceRevision() <= 0) {
            throw new IllegalArgumentException("invalid revision");
        }

        for (int attempt = 0; attempt < 4; attempt++) {
            GetResponse<OrderSearchDoc> current = client.get(
                    g -> g.index(index).id(stableDocId),
                    OrderSearchDoc.class);

            if (!current.found()) {
                try {
                    client.create(c -> c.index(index)
                            .id(stableDocId)
                            .document(incoming));
                    return ApplyOutcome.APPLIED;
                } catch (ElasticsearchException e) {
                    if (e.status() == 409) {
                        continue; // Contender created: reload.
                    }
                    throw e;
                }
            }

            OrderSearchDoc previous = current.source();
            if (previous == null) {
                return ApplyOutcome.RETRY_LATER;
            }
            if (incoming.sourceRevision()
                    < previous.sourceRevision()) {
                return ApplyOutcome.STALE_SKIPPED;
            }
            if (incoming.sourceRevision()
                    == previous.sourceRevision()) {
                // Record equals() assumes payloads are canonicalized
                // identically across all consumers.
                return incoming.equals(previous)
                        ? ApplyOutcome.DUPLICATE
                        : ApplyOutcome.INTEGRITY_CONFLICT;
            }

            try {
                client.index(i -> i.index(index)
                        .id(stableDocId)
                        .ifSeqNo(current.seqNo())
                        .ifPrimaryTerm(current.primaryTerm())
                        .document(incoming));
                return ApplyOutcome.APPLIED;
            } catch (ElasticsearchException e) {
                if (e.status() == 409) {
                    continue; // Another writer modified the doc.
                }
                throw e;
            }
        }
        return ApplyOutcome.RETRY_LATER;
    }
}
~~~

**Assumptions to read before adapting:**

- Uses **full-state snapshots** per revision. Delta events require sequential gap/fold protocols.
- Relies on Java `record` `equals()`; if payloads contain non-canonical Maps, decimal scales, or timezone variations with identical meaning, compute a canonical fingerprint.
- Catches only `ElasticsearchException` status 409 at specific calls; parse/mapping/auth failures propagate to error handling rather than being masked as stale.
- `IOException`/timeouts leave **unknown outcomes** requiring GET/source reconciliation before retry rather than assuming no write occurred.
- The 4-attempt loop illustrates *bounded retries* only; production needs deadlines, jittered backoff, and hot-doc protection.
- `index` must be a **server-allowlisted physical index or write alias**—never point the projector at a multi-index read alias during reindexing.
- If a document was previously deleted past internal tombstone retention, the `create` branch could resurrect it unless guarded by **source tombstones/version policy** (section 9.4).

Note: client revision comparison + OCC protects against lost updates within **a single index**, not atomically across `orders-v1` and `orders-v2`. During dual-index migrations, maintain separate checkpoints and reconciliation per target.

### 10.4. How Java Differs When Using External Versioning

When the source issues strictly increasing `long` revisions across supported full-document `index` and `delete` operations, external versioning skips the extra `GET` round trip on the happy path.

REST example (setting `version=43` for a new snapshot):

~~~http
PUT /orders-v1/_doc/t-01%7CO-108?version=43&version_type=external
Content-Type: application/json

{"tenantId":"t-01","orderId":"O-108","sourceRevision":43,"status":"SHIPPED"}
~~~

However, a `409` on retrying revision 43 could be an idempotent replay of the exact same write or a conflicting payload at revision 43. Decide per contract whether 409 requires a `GET` fingerprint check—never assume "409 always equals success" merely because the index holds `>= 43`.

### 10.5. `_update`, Scripts, and `retry_on_conflict`

Elasticsearch supports `_update` with partial documents or Painless scripts where fitting:

~~~http
POST /orders-v1/_update/t-01%7CO-108?retry_on_conflict=3
Content-Type: application/json

{"doc":{"displayLabel":"Đơn ưu tiên"}}
~~~

`retry_on_conflict` asks the shard to retry internal OCC races on that update; it **understands neither business revisions nor cross-document transactions**. Never set `retry_on_conflict=1000` to "paper over" two producers fighting over the same field.

For scripted counter increments, event replays double-increment; solve with event-ID deduplication, source snapshot rebuilds, or separate analytics stores rather than higher retry counts.

## 11. Event Consumers: Ordering, Checkpoints, and Partial Failures

### 11.1. Partitioning Messages by Aggregate

Brokers like Kafka guarantee ordering **within one partition**. Using a consistent `key=tenantId|orderId` routes an order's changes to one partition to preserve delivery order. Even so:

- Multiple producers can emit events out of order if source commits/outboxes are poorly ordered.
- Consumer retries or async worker pools scramble processing order despite ordered broker delivery.
- Rebalances and replays re-deliver previously seen events.
- Repartitioning or topic migration changes key-to-partition mapping.

Never rely on Kafka offsets alone; store `sourceRevision` and verify it on every apply.

### 11.2. Batch/`_bulk` Indexing Is Not "All or Nothing"

`_bulk` reduces overhead and boosts throughput, yet single batches yield mixed item outcomes. Inspect **every item result** and classify:

~~~text
Bulk result:
  O-101 rev 11 -> success
  O-102 rev 24 -> 409 stale/duplicate to classify
  O-103 rev 8  -> 429 retryable
  O-104 rev 3  -> 400 mapping rejection / quarantine
~~~

Never ACK an entire broker batch just because `_bulk` returned HTTP 200; inspect `errors=true`. Never blindly retry **every** item together if replays are unsafe or mapping failures spin in a hot loop.

### 11.3. Cross-Bulk Ordering Also Needs Protection

Two bulk batches touching the same document can finish out of order:

~~~text
Bulk A: order O-108 rev 41 -> network slow
Bulk B: order O-108 rev 42 -> arrives first
Bulk A retries afterward
~~~

Simply "appending events to bulks in order" breaks when workers or batches overlap in flight. Defend by:

- Allowing at most one in-flight mutation per aggregate key inside the indexer.
- Enforcing external versioning or source-revision OCC guards at the sink.
- Preferring full-state snapshots safe to replay at any higher revision.
- Bounding batch sizes, concurrency, and backpressure.

### 11.4. When to Commit Offsets

Under at-least-once delivery:

~~~text
Consume event
  -> Validate schema/version/tenant
  -> Apply index mutation (or skip confirmed stale)
  -> Persist success/quarantine per policy
  -> Commit checkpoint/offset
~~~

Committing offsets **before** write confirmation loses events on crashes. Writing to the index before committing offsets causes replays on crashes—making **idempotency** mandatory in the indexer.

For permanent mapping errors, avoid stalling an entire partition forever by routing to a monitored DLQ/quarantine with alerts and controlled repair/replay, calibrated to data criticality.

### 11.5. Do Not Mirror Full Source Records into Search Unnecessarily

Search indexes need only queryable, sortable, highlightable, and displayable fields—never copying payment tokens, sensitive addresses, or secrets from MongoDB. Enforce attribute allowlists, tenant scopes, retention, and erasure policies.

When dropping a field in schema v2, reindexing must ensure the field **is genuinely gone** from new documents and the old index is retired—hiding it in the UI does not erase indexed data.

## 12. When Is Reindexing Required?

### 12.1. Not Every Mapping Change Applies In-Place

Search stores rely on **mappings** to control field types, analyzers, `keyword`/`text`/numeric/date storage, `nested` objects, and query behavior. While adding new fields is supported on active mappings, changes such as:

- Changing `text` to `keyword` or `keyword` to `date`.
- Changing index-time analyzers, tokenizers, normalizers, or multi-field definitions for existing docs.
- Switching `object` to `nested`.
- Changing ID/tenant normalization or denormalized shapes.
- Scrubbing previously indexed sensitive fields from `_source`.
- Splitting or merging documents around a new aggregate granularity.

generally require **creating a new physical index** and repopulating data under the new schema. Never assume editing an active index's mapping retroactively re-tokenizes existing documents.

### 12.2. Reindex vs. Refresh, Recovery, and Snapshots

| Term | Purpose | What It Solves (and Doesn't) |
|---|---|---|
| **Refresh** | Expose newly indexed docs to search | Does not convert v1 mappings to v2 |
| **Reindex** | Copy docs from a source into a target index | Builds a new mapping index, yet must manage live writes |
| **Source replay** | Rebuild projection from authoritative DB/outbox | Recovers missing/corrupted docs when source retains history |
| **Snapshot/restore** | Cluster-level backup and recovery | Does not solve schema migrations or live deploy races |
| **Shard relocation/recovery** | Rebalance/recover shards in cluster | Infrastructure resilience, not business schema migration |
| **Alias switch** | Flip logical pointer from old to new index | Neither copies data nor pauses in-flight writes |

When rebuilding a projection fed by MongoDB/Cassandra, internal `_reindex` from `orders-v1` to `orders-v2` carries over any stale or missing bugs already in v1. For full correctness, rebuild from the **source of truth** using source versions, or follow up with source reconciliation.

### 12.3. Physical Index and Alias Naming Structure

Suggested pattern:

~~~text
orders-search-v001        # old physical index
orders-search-v002        # new physical index

orders-search-read        # stable read alias
orders-search-write       # stable write alias if writing directly
~~~

Java applications configure **logical alias names** only, never constructing `orders-search-v002` from user inputs. During migrations, backfill/indexer jobs target explicit permitted physical names to coordinate controlled v1/v2 syncing.

Record metadata per generation:

- Index `schemaVersion`.
- Mapping/analyzer hash or IaC revision.
- Projection builder generation/version.
- Completed source checkpoint/replay offset.
- Read/write alias ownership and cutover timestamp.

This proves two indexes share matching data semantics—matching document counts alone never does.

## 13. Creating the New Index Before Copying Data

### 13.1. Example v2 Mapping

~~~http
PUT /orders-search-v002
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 3
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "orderId": { "type": "keyword" },
      "sourceRevision": { "type": "long" },
      "status": { "type": "keyword" },
      "customerName": {
        "type": "text",
        "fields": { "raw": { "type": "keyword" } }
      },
      "totalMinor": { "type": "long" },
      "updatedAt": { "type": "date" },
      "deleted": { "type": "boolean" }
    }
  }
}
~~~

In this mapping:

- `tenantId`, `orderId`, and `status` are `keyword` for exact term filters and aggregations.
- `customerName` is `text` for full-text search with a `raw` `keyword` subfield for exact matching/sorting.
- `sourceRevision` and `totalMinor` are `long`, avoiding accidental text analysis.
- `deleted` supports tombstone projection filtering when policy allows.
- `dynamic: strict` rejects undeclared fields to catch serializer mismatches; handle errors and DLQs clearly during rollouts.

Shard counts, analyzers, refresh intervals, and replicas must match capacity planning—never treat `number_of_shards=3` as a universal preset. Mappings must align with producers: fields omitted by workers will remain absent.

### 13.2. Schema Contracts Precede Traffic

Before provisioning and backfilling:

1. Finalize `_source` fields, types, and normalization rules.
2. Verify analyzers on real language queries (e.g., Vietnamese tokenization/folding).
3. Define `sourceRevision`, DELETE handling, nulls, and partial-data rules.
4. Keep document ID codecs identical across v1 and v2.
5. Verify backward/forward mapping compatibility across rolling writer deployments.
6. Test query plans, sorts, aggregations, tenant filters, and indexing cost.

**Never** copy v1 mappings to v2 expecting version conflicts to vanish on their own. If a consumer bug mints random IDs on retries, reindexing into v2 reproduces the exact same corruption unless the code is fixed.

## 14. Internal `_reindex` API: Uses and Limitations

### 14.1. Example `_reindex` from v1 to v2

Elasticsearch provides an internal source-to-destination reindex endpoint:

~~~http
POST /_reindex?wait_for_completion=false
Content-Type: application/json

{
  "source": {
    "index": "orders-search-v001"
  },
  "dest": {
    "index": "orders-search-v002"
  },
  "conflicts": "proceed"
}
~~~

`wait_for_completion=false` returns a task ID to track asynchronously. Create the destination index **first** with desired mappings/settings; `_reindex` does not automatically design v2 schemas.

`conflicts: proceed` logs version conflicts and continues per engine semantics—it **never reconciles conflicting documents for business correctness**. Heavy conflict counts mean you must investigate which version is newer and replay from the source.

**Warning on source revisions during `_reindex`:** By default, `_reindex` with internal destination versioning **overwrites matching IDs** in the target—even if a live consumer already wrote a newer version there. Even setting `dest.version_type=external` copies v1's engine **`_version`** metadata rather than `_source.sourceRevision` unless explicitly scripted/transformed and tested. Since v1's `_version` rarely equals `sourceRevision`, never run default `_reindex` concurrently with live writers into v2 unless both share **identical business-revision arbitration**. Isolate backfill prior to catch-up, or drive backfill through a version-aware projector reading canonical sources.

### 14.2. `_reindex` Is Not a Consistent Snapshot of the Business Source

Engine `_reindex` copies from one index to another. It does **not**:

- Read MongoDB canonical state directly without an external pipeline.
- Automatically capture source changes happening after copy starts.
- Repair broken ordering already baked into v1.
- Swap aliases upon completion.
- Propagate deletions occurring after the scan passed that ID.
- Re-run Java application projection transforms unless wired explicitly.

Running `_reindex` alone then swapping aliases leaves any document updated in v1 after being scanned stale inside v2.

### 14.3. Tracking Tasks and Handling Failures

~~~http
GET /_tasks/<task-id>
~~~

Illustrative endpoint; use the exact task ID returned by your engine/version. Upon completion, inspect:

- `failures`, `version_conflicts`, and total/created/updated/deleted document counts.
- Throttling, rejections, parse/mapping errors, or timeouts.
- Gaps between snapshot start and subsequent source events.
- Whether v2 queries match expected results under the new schema.
- Whether large volumes need throttling, slicing, or parallelization within cluster budgets.

Never cancel the job and delete the old index while producers are still writing or catch-up is incomplete. If `_reindex` fails mid-way, v2 holds a **partial copy** requiring explicit resume or recreation—never assume completion.

### 14.4. Canonical Source Rebuild Often Beats Internal Reindex

If v1 has missing docs, stale versions, or obsolete fields that must be stripped, prefer:

~~~text
MongoDB source -> Checkpointed snapshot/cursor
               -> Versioned v2 transformer/codec
               -> Index orders-search-v002

Meanwhile:
Outbox/CDC since snapshot watermark -> Catch-up into v2
~~~

Since the canonical source mutates while scanning, anchor a **snapshot watermark** or change-stream resume token and replay overlapping events safely—never paginate the source uncheckpointed assuming an atomic full-store snapshot.

## 15. Zero-Downtime Reindexing: Backfill, Catch-Up, and Cutover

### 15.1. Why "Copy Then Swap Alias" Is Insufficient

~~~mermaid
sequenceDiagram
    participant S as Source DB
    participant V1 as orders-v001
    participant B as Backfill job
    participant V2 as orders-v002
    participant A as Read alias
    S->>V1: Order O-108 rev 40
    B->>V1: Scan/copy O-108 rev 40
    B->>V2: Index O-108 rev 40
    S->>V1: Order O-108 rev 41
    Note over V2: V2 still holds revision 40
    A->>V2: Alias switched to v2
    Note over A,V2: Search serves stale state without catch-up
~~~

Migrations need **replayable change logs** and checkpoints proving v2 caught up before serving traffic. "Matching document counts" alone fails whenever counts align while revisions lag or duplicates mask omissions.

### 15.2. Recommended Process for Source-Authoritative Projections

1. **Prepare:** create physical index `orders-search-v002` with new mapping and transformer version. Record watermark `W0` on the log/outbox/CDC so all later events remain replayable.
2. **Backfill:** scan source snapshots/canonical IDs into v2 with `sourceRevision`. Enforce deletion/tombstone exclusion so deleted records never revive.
3. **Catch-up:** replay all changes from `W0` onward into v2 using version-aware writes, covering concurrent writes and deletes during backfill (controlled dual-target indexing into v1 + v2 is one option here).
4. **Verify:** check tenant/bucket counts, version checkpoints, missing/stale/delete rates, query samples, mapping errors, shard health, and latency/throughput; validate v2 with canary queries.
5. **Cutover:** ensure live projection writers **continue updating v2** post-swap; switch the read alias only after catch-up criteria pass.
6. **Monitor:** keep v1 through a rollback window per policy, run continuous reconciliation on v2, then retire v1 cleanly.

Diagram:

~~~mermaid
flowchart TD
    PRE["Create v2 index + mapping"]
    W["Record replay watermark W0"]
    BACK["Backfill source snapshot -> v2"]
    REPLAY["Catch-up events >= W0\nversion-aware + DELETE"]
    CHECK{"Caught up?\nSamples/checkpoints pass?"}
    REWORK["Repair gaps / retry / DLQ"]
    SWITCH["Atomic read alias switch"]
    MON["Monitor & rollback window"]
    CLEAN["Retire v1 index per policy"]
    PRE --> W --> BACK --> REPLAY --> CHECK
    CHECK -->|"No"| REWORK --> REPLAY
    CHECK -->|"Yes"| SWITCH --> MON --> CLEAN
~~~

When outboxes span multiple partitions, checkpoints are not a single global scalar—store **per-partition watermarks/vectors** or verifiable source boundaries. Advancing partition A does not guarantee partition B caught up.

### 15.3. Handling Overlapping Backfill and Live Replay

During backfill, one item can receive writes from two paths:

~~~text
Backfill reads rev 41 -> sends to v2, delayed on network.
CDC receives rev 42 -> sends to v2, finishes first.
Backfill rev 41 arrives later.
~~~

Without guards, backfill **regresses** rev 42 back to rev 41. Both backfill and live consumers must share **identical version arbitration**—such as external versioning from the source or OCC + `sourceRevision` guards.

**Never disable version guards during backfill** thinking "it's just a one-off job."

### 15.4. What If Only the Old Index Exists Without a Source Event Log?

You cannot guarantee strict zero-loss cutover with `_reindex` alone if v1 receives live writes and **no replayable change log exists**. Choose an explicit trade-off:

- Pause or drain writes briefly to capture a consistent cutover snapshot.
- Add outbox/CDC/logging prior to migration, then reindex + replay.
- Use controlled dual-writes with reconciliation, recognizing dual-writes are non-atomic and can diverge on partial failure.
- Accept eventual source reconciliation afterward if SLAs allow, documenting the risk clearly.

Never claim "zero downtime" if only reads switch while concurrent writes risk getting dropped.

## 16. Aliases: Switching Read and Write Targets Safely

### 16.1. Initializing Read and Write Aliases

Suppose v1 serves live traffic:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "orders-search-v001",
        "alias": "orders-search-read"
      }
    },
    {
      "add": {
        "index": "orders-search-v001",
        "alias": "orders-search-write",
        "is_write_index": true
      }
    }
  ]
}
~~~

`is_write_index=true` designates the active write target if an alias spans multiple indexes. In the simplest pattern, each alias points to **one physical index** at a time. Never let a search read alias point to both v1 and v2 simultaneously if that causes duplicate hits or double-counted aggregations.

### 16.2. Swapping the Read Alias in One Request

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "remove": {
        "index": "orders-search-v001",
        "alias": "orders-search-read"
      }
    },
    {
      "add": {
        "index": "orders-search-v002",
        "alias": "orders-search-read"
      }
    }
  ]
}
~~~

Combining remove + add inside one `_aliases` call updates cluster alias metadata atomically per API semantics, avoiding an empty window where no index backs the alias.

**However:** an atomic alias flip **does not** re-route in-flight writes already resolved to v1, flush queued broker events, or fix missing data in v2. Cutover procedures must coordinate in-flight work.

### 16.3. Switching the Write Alias Needs Its Own Plan

If indexers write to `orders-search-write`, flipping both read and write aliases at once risks:

~~~text
Request A resolves to v1 before alias switch
Alias flips to v2
Request B resolves to v2
Request A lands on v1 after delay
~~~

Never assume v2 holds every event simply because `_aliases` returned 200. Instead:

- Briefly pause writes and **drain in-flight requests** where architecture permits.
- Or run controlled dual-target projection from outbox/CDC with per-target revision checkpoints, catching up after cutover.
- Or point indexers at physical v2 prior to flipping reads, verifying all cutover events reached v2.

In outbox-driven pipelines, separating **read cutover** from **write-target transitions** and verifying replay checkpoints is safer than flipping both aliases simultaneously.

### 16.4. Alias Rollback Is Not Data Rollback

If reads switch to v2 while live updates write **only to v2**, flipping the read alias back to v1 serves data missing post-cutover updates.

Rollback is safe only when:

- v1 kept receiving dual-target updates during the rollback window, **or**
- replay logs can catch v1 up before switching back, **or**
- the product accepts a documented stale-read window.

Also verify schema compatibility: if v2 added fields that deployed reader code expects, rolling back the index without rolling back readers can break deserialization. Coordinate **reader schema, writer schema, mappings, and event codecs** together.

## 17. Proving v2 Is Complete: Never Rely on Document Counts Alone

### 17.1. Three Verification Levels

| Level | Checks | Why Needed |
|---|---|---|
| Infrastructure | Index health, shard allocation, write rejections, task failures | New index may be unhealthy |
| Data | Counts per tenant/status, sample IDs, `sourceRevision`/tombstone checkpoints, consistency diffs | Matching counts can hide stale versions |
| Business/query | Text search, filters, facets/aggregations, sorting, pagination, ACLs, latency | New mappings/analyzers alter query semantics |

Suggested metric:

\[
\text{stale\_rate} =
\frac{\#\{\text{sampled documents where searchRevision < sourceRevision}\}}
{\#\{\text{sampled documents checked}\}}
\]

This is a **sampled metric**, not mathematical proof zero stale records exist. Stronger guarantees require partition checkpoints, cross-checks, and verified event logs.

### 17.2. Comparing Samples by Revision

~~~text
Sample order O-108:
    Source revision      : 42
    v1 sourceRevision    : 42
    v2 sourceRevision    : 40 -> NOT READY

Sample order O-109:
    Source says deleted at revision 19
    v2 still contains live document rev 18 -> NOT READY
~~~

For deletions, distinguish "absent in source" from "filtered by query/permissions." Sampling only surviving source documents misses stale resurrection bugs.

### 17.3. Canary Queries Before Alias Cutover

Run a representative query suite against physical v1 and v2:

~~~text
1. Search customerName with accented and unaccented Vietnamese.
2. Filter tenantId + status.
3. Sort by totalMinor and updatedAt.
4. Multi-page pagination with deterministic sort and ID tie-breaker.
5. Queries immediately around recent updates/deletes.
6. Aggregations comparing tenant totals.
7. Queries hitting legacy/missing optional fields.
8. Concurrent load testing measuring p95/p99 latency.
~~~

Because mappings/analyzers may have **changed intentionally** in v2, text hits need not match ID-for-ID; evaluate against **expected relevance and acceptance criteria** rather than asserting identical ordering.

## 18. Java Orchestration for Alias Cutover and Monitoring

### 18.1. Guarded Application-Layer Alias Wrapper

A dedicated deployment/admin component should hold alias-management permissions—never expose admin index privileges to the everyday Search API. With Elasticsearch Java API Client 8.x:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import java.io.IOException;
import java.util.Objects;

public final class SearchIndexCutover {
    private final ElasticsearchClient client;

    public SearchIndexCutover(ElasticsearchClient client) {
        this.client = Objects.requireNonNull(client);
    }

    public void switchReadAlias(
            String oldIndex,
            String newIndex
    ) throws IOException {
        // Must execute ONLY AFTER orchestrator verifies:
        // - newIndex exists and is healthy
        // - catch-up checkpoints reached target
        // - live writers continue updating newIndex post-cutover
        // - oldIndex is confirmed current alias target.
        client.indices().updateAliases(a -> a
                .actions(x -> x.remove(r -> r
                        .index(oldIndex)
                        .alias("orders-search-read")))
                .actions(x -> x.add(ad -> ad
                        .index(newIndex)
                        .alias("orders-search-read"))));
    }
}
~~~

Never pass `oldIndex`/`newIndex` from external client inputs. Read current cluster metadata and take a deployment/cutover lock so concurrent jobs cannot flip aliases oppositely; this wrapper omits health, checkpoint, rollback, and response checks that belong in the orchestrator.

Generated builder signatures and overloads vary across major Elasticsearch Java API Client versions; verify against pinned dependencies and run integration tests. For OpenSearch, use the version-matched OpenSearch client/alias API.

### 18.2. What If the Server Applied the Alias Swap While the Deploy Job Lost the ACK?

~~~text
Deploy job sends _aliases switch v1 -> v2.
Cluster applies the switch.
Deploy job's connection times out before receiving ACK.
~~~

Never blindly "roll back to v1" solely because of a timeout. First **inspect current alias metadata**, compare with desired state, and perform idempotent no-op, retry, or rollback based on actual cluster state—another **unknown outcome** at operational level.

### 18.3. Cutover Is Complete Only When Read and Write Paths Align

Handover criteria:

~~~text
readAlias -> orders-search-v002
liveIndexerTargets -> v002 (or dual v001+v002)
v002AppliedCheckpoints >= cutoverTargetCheckpoints
mapping/schema version -> expected
sample stale/missing/deleted checks -> PASS
error/throttle budgets -> healthy
rollback policy -> documented and still feasible
~~~

If `readAlias` points to v2 while the live indexer writes only to v1, v2 **freezes behind** despite HTTP cutover success. Similarly, if dual-writing while v2 rejects certain events due to mapping errors, v2 silently falls behind v1.

## 19. Monitoring: Watching Latency, Correctness, and Migration Together

### 19.1. Metrics Groups

| Group | Operational Question |
|---|---|
| Source→broker lag | Are outbox/CDC relays emitting all committed mutations? |
| Broker→index lag | Which offset/checkpoint has each partition applied? |
| Per-doc revision lag | Is index `sourceRevision` trailing the primary source? |
| Search refresh visibility | How long from write ACK until query visibility? |
| OCC 409s | What share is benign stale duplicates vs. live contention? |
| Mapping errors / DLQ | Are schema/serialization errors dropping events? |
| Bulk item errors | How many per-item errors of each class occur per batch? |
| Write/search p50/p95/p99 | Is cluster saturation driven by indexing or search load? |
| Indexing rejections/429s | Are thread pools saturated or shards hot? |
| Refresh/merge/CPU/disk | Is reindexing degrading live query latency? |
| Reindex task progress | Docs copied, failures, conflicts, lag? |
| Alias/index generation | Which index version is each service reading/writing? |
| Cross-index consistency | Do sampled IDs differ in `sourceRevision` between v1 and v2? |
| Delete/tombstone integrity | Did any deleted document resurrect on replay? |
| Search relevance | Did the new analyzer degrade search quality? |

These represent **questions to observe**; exact metric names vary by Elasticsearch/OpenSearch distribution, exporter, and infra. Never use raw `orderId`, emails, or document IDs as metric labels due to unbounded cardinality; label by tenant tier, operation, outcome, and index generation within privacy bounds.

### 19.2. Alerting on Correctness

Examples:

~~~text
Alert: indexer lag > SLA for 10 minutes
  -> inspect broker/backpressure and source checkpoints.

Alert: sourceRevision regression on any document
  -> halt offending writer; inspect version arbitration.

Alert: spike in version_conflict
  -> separate expected stale replays from persistent contention.

Alert: reindex errors or mapping rejects > 0
  -> keep read alias on v1; quarantine failing records.

Alert: v2 cutover active while writer target still v1
  -> urgent repair/rollback per runbook; do not drop v1.
~~~

Never alert on "`409 > 0`." Under at-least-once event delivery, 409s rejecting stale events prove **version guards are working**; alert instead on integrity conflicts, version regressions, and infinite retry loops.

## 20. Testing Concurrency, Reindexing, and Failures

### 20.1. Minimum Test Matrix

| Scenario | Setup | Verification |
|---|---|---|
| Concurrent edits to same snapshot | A and B GET same `seq_no` then conditional PUT | One writer wins; other gets 409 and resolves |
| Stale `seq_no`, stale `term` | Primary term increments after failover | Mutation rejected under old metadata |
| Event 41 after 42 | Apply rev 42 snapshot then replay rev 41 | Search never regresses to rev 41 |
| Duplicate rev 42, same payload | Replay applied event | No-op/idempotent; zero duplicate documents |
| Duplicate rev 42, differing payload | Two producers emit same revision with different state | Integrity conflict/quarantine; never pick last arrival |
| Full snapshot rev 50 skipping 49 | System allows latest-state replacement | Index holds rev 50 per contract |
| Delta rev 50 missing 49 | Incremental step events | Gap detected; never silently skipped |
| Mixed bulk outcomes | 200-item Bulk with `409/429/400` items | Per-item handling and accurate checkpoints |
| Search immediately after index | Index ACKed pre-refresh | `_search` may lag; `refresh=wait_for` visible when required |
| Timeout post-commit | Index API ACK dropped | Reconciles by ID/revision without minting new ID |
| Delete then stale upsert | rev 43 DELETE, late rev 41 UPSERT | Zero resurrection per tombstone/replay policy |
| Backfill + CDC overlap | Backfill rev 40 arrives after CDC rev 42 | v2 stays at rev 42 without regressing |
| Mid-reindex task failure | Inject mapping rejects/429s | v2 never marked ready; alias never swapped |
| Cutover during in-flight write | Swap alias while v1 write runs | v2 catches up with zero lost updates |
| Alias switch timeout | Server swapped while deploy job lost ACK | Reads current alias state and reconciles idempotently |
| Rollback after new writes | v2 holds rev 45, v1 at rev 42 | Never roll reads back to v1 until caught up |
| New analyzer schema | Accented/unaccented Vietnamese data | Relevance queries pass acceptance suite |
| Multi-tenant search | Tenant A/B data with sorting/filtering | Zero cross-tenant leakage |
| Rollover & retention | v1/v2 coexist per policy | Never drops data or replay logs prematurely |

### 20.2. Unit Testing Revision Arbitration Logic

A pure decision function ensures all consumers share identical rules before calling search APIs:

~~~java
public final class RevisionPolicy {
    public enum Decision {
        APPLY,
        STALE,
        DUPLICATE,
        INTEGRITY_CONFLICT
    }

    public static Decision decide(
            long indexedRevision,
            String indexedFingerprint,
            long incomingRevision,
            String incomingFingerprint
    ) {
        if (indexedRevision < 0 || incomingRevision <= 0) {
            throw new IllegalArgumentException("invalid revision");
        }
        if (incomingRevision > indexedRevision) {
            return Decision.APPLY;
        }
        if (incomingRevision < indexedRevision) {
            return Decision.STALE;
        }
        return java.util.Objects.equals(
                indexedFingerprint, incomingFingerprint)
                ? Decision.DUPLICATE
                : Decision.INTEGRITY_CONFLICT;
    }
}
~~~

JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

public class RevisionPolicyTest {
    @Test
    void newerCanApply() {
        assertEquals(
                RevisionPolicy.Decision.APPLY,
                RevisionPolicy.decide(41, "a", 42, "b"));
    }

    @Test
    void olderCannotOverwrite() {
        assertEquals(
                RevisionPolicy.Decision.STALE,
                RevisionPolicy.decide(42, "b", 41, "a"));
    }

    @Test
    void repeatedRevisionNeedsSameFingerprint() {
        assertEquals(
                RevisionPolicy.Decision.DUPLICATE,
                RevisionPolicy.decide(42, "b", 42, "b"));
        assertEquals(
                RevisionPolicy.Decision.INTEGRITY_CONFLICT,
                RevisionPolicy.decide(42, "b", 42, "changed"));
    }
}
~~~

This tests **policy logic only**, not atomic OCC inside Elasticsearch/OpenSearch. Integration tests must spin up two real writers racing with `if_seq_no`/`if_primary_term` or external versioning and verify the server preserves the newer state.

### 20.3. Concurrency Integration Tests Must Use a Real Server

Basic isolated-test flow:

1. Provision a test physical index with `sourceRevision` mapping and deterministic IDs.
2. Index rev 41 and wait for visibility.
3. Have two workers GET identical `seq_no`/`primary_term`.
4. Worker A writes rev 42; Worker B tries writing rev 43 with old tokens and receives 409.
5. Worker B reloads rev 42, confirms rev 43 remains valid, and writes with fresh tokens.
6. Worker A retries rev 41; policy rejects it as stale.
7. Send duplicate rev 43 with a differing fingerprint; system flags a data integrity conflict.
8. Inject a network drop after an accepted write; verify unknown-outcome reconciliation.

Never mock `409` responses and claim concurrency atomicity is proven. Mocks verify service mapping; concurrency semantics must run against the real engine version.

### 20.4. Testing Reindex Overlapping Live Events

~~~text
v1 holds Order O-108 rev 10
Reindex job reads rev 10 but delays target write
CDC delivers rev 11 to v2 and finishes
Delayed backfill rev 10 arrives

Expected:
  v2 stays at rev 11
  source checkpoint records rev 11 processed
  no alias switch while other missing events remain
~~~

This test matters far more than "backfill finished with count v1 == count v2," because it directly catches cutover data-loss races.

### 20.5. Limitations of Simulated Local Environments

Single-node local/Docker instances validate REST syntax, mappings, aliases, and basic conflicts, yet fail to exercise primary failovers, cross-zone latency, network partitions, shard relocations, or hundred-million-doc reindex load. Use production-like staging clusters with controlled fault injection and resource caps for those scenarios.

Never corrupt shards, wipe indexes, or run heavy `_reindex` jobs on production merely to practice lesson exercises.

## 21. Incident Scenario: Order Status Regressed After Cutover

### 21.1. Symptoms

Right after flipping `orders-search-read` from v1 to v2, users report:

~~~text
MongoDB source:
  O-108, revision=42, status=PAID

Search v1:
  O-108, sourceRevision=42, status=PAID

Search v2:
  O-108, sourceRevision=40, status=PENDING
~~~

The `_reindex` task reported completed, yet v2 never caught up. Operators want to immediately roll aliases back.

### 21.2. Analysis

Hypotheses to separate:

- Backfill copied from v1 when it stood at rev 40, missing rev 41–42.
- Live consumer kept writing only to v1, skipping v2.
- Live consumer dual-wrote to both, yet v2 rejected events on new mapping constraints.
- Backfill rev 40 landed **after** live rev 42 and overwrote without version guards.
- Read alias points to v2 while another service still queries physical v1.
- DELETE/recreate events corrupted document IDs or reset `sourceRevision`.

Never stop at checking total document counts—v1 and v2 can have identical counts while holding different revisions per item.

### 21.3. Remediation Runbook

1. **Freeze risky deployments:** do not drop v1/v2 or blindly re-run `_reindex`.
2. **Inspect live aliases/targets** in cluster metadata; confirm active read and write paths.
3. **Query the source** by business key to confirm authoritative revision/status and tenant auth.
4. **Inspect v1 and v2** directly by document ID, comparing `sourceRevision` and fingerprints.
5. **Inspect partition checkpoints, DLQs, mapping rejections, and lag.**
6. Where v2 missed events, **replay source changes** with version guards and confirm v2 catches up.
7. If rolling back the read alias to v1, verify v1 still has current data, reader/writer schemas match, and a post-rollback repair plan exists.
8. Watch sample/diff metrics over a stability window, fix root cause, then retire the old index.

### 21.4. What Never to Do

Never "hotfix" via:

~~~text
PUT /orders-search-v002/_doc/O-108
{"status":"PAID"}
~~~

That strips tenant, version, ID encoding, and projected fields while leaving thousands of sibling documents broken. Even emergency single-doc fixes must reconstruct full versioned documents from the source via guarded writes alongside pipeline repair.

## 22. Hands-On Exercises and Guided Solutions

### Exercise 1 — Does `_seq_no` Replace Source Revision?

An indexer processes rev 42 then rev 41. Both writes succeed; rev 41 receives a higher `_seq_no`. Can you treat rev 41 as newest?

**Answer:** No. `_seq_no` tracks shard mutation order, unaware of business revisions. Enforce `sourceRevision`/external versioning to reject stale writes.

### Exercise 2 — Two Workers GET Concurrently

Worker A and B both GET `seq_no=10`, `primary_term=2`; A succeeds with OCC; B receives 409. Should B immediately resend the same payload without OCC conditions?

**Answer:** No. B must re-read the document, inspect state/version, decide if its change still applies, and write with updated OCC metadata. Dropping OCC causes lost updates.

### Exercise 3 — Equal Version, Different Payload

Two messages both report `sourceRevision=50` with different statuses. Should you switch to `external_gte` to eliminate conflicts?

**Answer:** Not by default. Identical revisions must represent identical snapshots/fingerprints per contract; differing payloads indicate an integrity bug. `external_gte` hides the bug and lets last-arrival win.

### Exercise 4 — Duplicate After Timeout

A client sends index rev 51; the server commits, yet the ACK drops. Retrying rev 51 with `version_type=external` returns 409. Should the event be logged as failed/unprocessed?

**Answer:** You cannot tell from 409 alone. GET by document ID, compare revision/fingerprint, or verify against the source. If rev 51 matches, treat as an idempotent replay; if a higher revision exists, treat as stale; if payload differs, flag an integrity conflict.

### Exercise 5 — Deletion Followed by Resurrection

A document was deleted at rev 52. A consumer offline for six months reconnects and replays upsert rev 50 after the search index was rebuilt. How do you prevent resurrection?

**Answer:** Retain tombstones/source revisions in the authoritative store or rebuild/checkpoint from current source state while honoring DELETEs during replay—never rely on search-engine tombstone metadata lasting indefinitely.

### Exercise 6 — Backfill rev 40 Arriving After CDC rev 42

Reindex reads rev 40 while CDC writes rev 42 first, both using unguarded writes. What happens and how do you fix it?

**Answer:** Backfill overwrites v2 backward to 40. Every writer targeting the same index must enforce identical source-revision arbitration (external versioning or OCC + `sourceRevision`), or strictly isolate backfill before catch-up.

### Exercise 7 — Is Reindex Task Completion Enough?

The task finishes with matching v1 and v2 counts. Is it safe to swap the alias?

**Answer:** No. Inspect failures/conflicts, source catch-up checkpoints, sampled revisions and deletions, queries/mappings/ACLs, cluster health/latency, and live writer targets.

### Exercise 8 — Atomic Alias Flip Drops Writes?

An alias swaps atomically from v1 to v2 while a write request resolved v1 just prior and lands afterward. Does v2 automatically receive that write?

**Answer:** No. Drain in-flight writes or use dual-target/replay logs with checkpoints. Atomic alias metadata switches do not replicate writes between indexes.

### Exercise 9 — `refresh=true` on Every Event

A consumer indexes 10,000 events/s with `refresh=true` on every call to prevent stale reads. What are the risks?

**Answer:** High segment/merge overhead and degraded throughput. Use default scheduled refreshes with reasonable bulks; reserve `refresh=wait_for` for narrow flows or read the source/barriers directly.

### Exercise 10 — Bulk HTTP 200 with One 429 Item

A consumer checks HTTP 200 and commits the batch offset. What went wrong?

**Answer:** Bulk returns partial success; inspect every item response, retry 429s with backoff, and never drop failed items. Never advance checkpoints past unresolved or un-quarantined items.

### Exercise 11 — `_reindex` Copies `_version`

MongoDB holds `sourceRevision=100`, whereas `orders-v1` was re-indexed 7 times so engine `_version=7`. Under default external-versioned `_reindex`, which number does `_reindex` copy from the source index?

**Answer:** The source index's internal `_version` metadata per reindex semantics—it **does not automatically read** `_source.sourceRevision=100`. Enforcing business revision ordering requires explicit transformation or rebuilding from the authoritative source.

### Exercise 12 — Rolling Back Post-Cutover

v2 ingested events rev 60–70 while v1 stopped at rev 59. Is flipping the read alias back to v1 safe?

**Answer:** Not if the API expects fresh data. Catch v1 up before rolling back or explicitly serve degraded stale reads, and verify reader schema compatibility. Flipping the alias alone leaves v1 stale.

## 23. Pre-Production Checklist for Concurrent Updates and Reindexing

1. **Data ownership:** Is the search index primary or projection? Is the owner of every field documented?
2. **Document ID:** Deterministic per tenant/aggregate, invariant on retries, collision-free codec?
3. **Source revision:** Monotonic per aggregate and committed atomically with source/outbox mutations?
4. **Event semantics:** Full-state snapshot vs. delta, with matching gap/ordering handling?
5. **OCC:** Using `if_seq_no`/`if_primary_term` on the exact same index when modifying based on prior reads?
6. **External versioning:** Used only with strictly monotonic positive integers; `external_gte` never masking differing payloads?
7. **Deletions:** Tombstone/version retention sufficient to prevent stale replays across days and reindexes?
8. **Retries:** Separating 409/stale, 429/transient, mapping rejects, and timeout unknown outcomes?
9. **Bulk:** Checking per-item responses and advancing checkpoints accurately without dropping gaps?
10. **Refresh:** Clear NRT/read-your-writes contracts without forcing refresh on every bulk event?
11. **v2 mapping:** Verified analyzers, field types, projections, tenant filters, and migration rules?
12. **Reindex source:** Is v1 trustworthy enough to copy, or must you rebuild from the authoritative source?
13. **Backfill:** Captured snapshot watermarks/CDC start offsets to prevent missing concurrent edits?
14. **Backfill/live concurrency:** Shared version arbitration preventing backfill from overwriting live writes?
15. **Catch-up:** Partitioned checkpoints persisted, covering DELETEs, source revisions, and DLQs?
16. **Aliases:** Unambiguous read/write targets without querying both v1 and v2 simultaneously?
17. **In-flight writes:** Drained, dual-targeted, or replayed across cutover?
18. **Verification:** Counts, sampled `sourceRevision`, deletes, queries, relevance, p95/p99, index health?
19. **Rollback:** v1 kept current or replayable to catch up, with compatible reader/writer schemas?
20. **Security:** Search docs, metrics, and logs free of secrets and cross-tenant exposure?
21. **Operations:** Monitoring reindex errors, conflicts, 429s, lag, disk/merge pressure, and DLQs?
22. **Testing:** Integration tests for concurrency races, post-commit retries, reindex overlap, alias timeouts, and stale deletes?

## 24. Technical References to Consult Before Implementation

APIs and class names vary across major versions. For **Elasticsearch**, consult official docs matching your deployment:

- [Optimistic concurrency control](https://www.elastic.co/guide/en/elasticsearch/reference/current/optimistic-concurrency-control.html) — `_seq_no`, `_primary_term`, and conditional writes.
- [Index API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-index_.html) — indexing, external versioning, and refresh.
- [Update API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-update.html) — partial/scripted updates and conflict retries.
- [Reindex API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html) — source/dest, conflicts, tasks, and backfill limits.
- [Aliases API](https://www.elastic.co/guide/en/elasticsearch/reference/current/aliases.html) — read/write aliases and switching logical targets.
- [Bulk API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-bulk.html) — per-item failure handling.
- [Refresh API and NRT](https://www.elastic.co/guide/en/elasticsearch/reference/current/indices-refresh.html) — visibility and performance.

For **OpenSearch**, consult version-matched [OpenSearch documentation](https://docs.opensearch.org/) alongside the corresponding Java SDK; never assume Elasticsearch and OpenSearch client APIs behave identically across versions.

**Conclusion:** Version conflicts in search stores arise from **concurrent writers**, **out-of-order events**, **non-idempotent retries**, or **reindexes overwriting newer projections**. `_seq_no`/`_primary_term` provide optimistic concurrency **within a single index**, while `sourceRevision` or external-versioning protocols enforce business ordering **across consumers and index generations**. Safe reindexing takes more than copying documents and flipping an alias: it demands sound v2 mappings, snapshot + catch-up replays, concurrent-write arbitration, revision/delete verification, and planned cutovers and rollbacks. By honoring clear boundaries across sources, event logs, index state, and search visibility, Java applications deliver near-real-time search without losing updates or regressing state.
