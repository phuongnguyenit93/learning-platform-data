# Synchronization Responsibilities When Data Exists in Multiple Places

A customer changes their shipping address. The profile database records the new address, yet the UI still displays the old address from cache, fulfillment reads a lagging replica, and analytics retains address history. **Who is responsible for making these places consistent, within what timeframe, and under which rules?** Without answering this during design, a successful `UPDATE` statement is not enough to ensure the whole system uses the right information.

This lesson belongs to the **Data Lifecycle** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module builds the foundation for durable application data storage—from data modeling, schemas, queries, and indexes to transactions, isolation, concurrency; designing persistence boundaries in Java; and handling connection failures, schema evolution, security, backups, and performance. Within that scope, this lesson focuses on **synchronization responsibilities when one piece of information exists in multiple copies or representations serving different purposes**.

After this lesson, you will be able to:

- Identify authoritative data sources, permitted write targets, replicas, and derived data.
- Distinguish **atomic writes within one data store** from **propagating changes to other systems**.
- Select consistency timing and guarantees aligned with each business flow.
- Design change-propagation mechanisms capable of handling delays, duplicates, reordering, and partial failures.
- Assign responsibilities for monitoring, reconciliation, drift repair, and data deletion throughout the lifecycle.

## 1. What Does "Data Exists in Multiple Places" Mean?

The same business information can reside in multiple locations with different roles:

| Where Data Lives | Why Is a Copy Stored There? | Can It Be Treated as Primary Source? |
| --- | --- | --- |
| **Transactional database** | Holds authoritative state for business processing | Usually authoritative for entities it owns |
| **Read replica** | Offloads read queries, increases availability | Usually a copy of primary; update timing depends on replication mechanism |
| **Cache** (e.g., Redis, in-JVM cache) | Reduces read latency and database load | Typically an expirable or evictable copy |
| **Search index** | Fast full-text search, filtering, or ranking | Derived representation; can lag behind source |
| **Read model / materialized view** | Joins, aggregates, or reshapes data for UI screens | Computed from one or more sources |
| **Message broker / event log** | Delivers change notifications to other parties | Stores events; not automatically a current-state snapshot |
| **Reporting system / data warehouse** | Time-series analytics, aggregations, history | May have distinct data definitions and refresh cadences |
| **Offline client / mobile device** | Enables viewing or editing offline | May hold stale data or unsent edits |
| **Backup / snapshot** | Recovery after incidents or accidental deletions | Point-in-time recovery copy, not a live transactional read store |

Distinguish **structural replicas** (such as primary → replica) from **derived data** (orders → monthly revenue totals). Derived data does not need to match the source byte-for-byte. "Synchronizing" may mean replicating, refreshing caches, updating indexes, recomputing totals, or applying business events.

An enterprise may also have *multiple authoritative sources* for different attributes: the accounts service owns contact emails, the inventory service owns stock quantities, and accounting owns posted balances. Do not force one "global truth database" for all attributes when ownership is actually split.

### Distinguishing Three Often-Conflated Concepts

- **Durability:** written data survives the failure modes the storage system promises to tolerate.
- **Consistency/visibility:** which versions reads observe and after how long.
- **Synchronization:** the mechanism transferring or reconstructing changes across locations under contracts for ordering, lag, failures, and reconciliation.

A change can be **durable at the source** yet **not yet visible in caches or search indexes**. Conversely, a cache might show a new price even while the source transaction remains uncommitted if the application updates the cache prematurely. The two failures require different fixes.

## 2. Identifying Authoritative Sources and Write Rights

Before picking Redis, an event bus, or change data capture (CDC), answer:

1. **Who owns the information?** Which service validates business rules and accepts changes?
2. **Which record is canonical?** Where do the canonical identifier and version live?
3. **Who is allowed to write?** Only the owner or multiple parties? Can writers overwrite one another?
4. **Which places are read-only?** Replicas, indexes, aggregates, or historical stores?
5. **Who fixes discrepancies?** The producer, the consumer, or coordinated operations?

Example for product pricing:

| Component | Rights and Responsibilities |
| --- | --- |
| **Catalog service** | Owns list prices; verifies edit permissions; applies pricing rules and emits changes after successful writes |
| **Catalog database** | Enforces types, constraints, and atomicity of changes inside transactions |
| **Search service** | Builds price projection for search; checks versions, rejects stale data; reports sync progress |
| **Website cache** | Sets TTL, invalidation, or refresh policies; never decides canonical price |
| **Checkout service** | Decides to verify current price before payment; never blindly trusts prices read from search/cache |
| **Operations/SRE** | Monitors sync lag, dead letters, retries, reconciliation, and recovery plans |

**Authoritative source is a business and architectural decision**, not merely wherever data happens to be stored. When two services independently mutate an attribute without reconciliation rules, the system falls into an undefined *multi-writer* state.

In genuine multi-writer setups (such as offline apps or multi-leader databases), define how edits merge, how conflicts resolve, and which source wins. That is a dedicated design problem: keeping "latest by machine clock" can drop updates due to clock skew. Never assume `last-write-wins` fits money, inventory, or access permissions.

## 3. At Which Boundaries Does Synchronization Happen?

A common pattern updates primary data in a database and then propagates events so other places catch up:

```mermaid
flowchart LR
    U["User / Java API"] --> S["Data-owning service"]
    S --> T["Transaction at source DB"]
    T --> D[("Business table")]
    T --> O[("Transactional outbox")]
    D -. "DB-managed replication" .-> R[("Read replica")]
    O --> P["Publisher / CDC"]
    P --> B[("Event bus")]
    B --> C["Cache invalidator"]
    B --> I["Search projector"]
    B --> A["Analytics ingestion"]
    C --> RC[("Cache")]
    I --> RI[("Search index")]
    A --> RA[("Analytics warehouse")]
```

**Boundaries to understand:**

- **Inside the source DB transaction:** business rows and outbox rows can be written atomically if supported by the same transaction.
- **From outbox to broker:** usually asynchronous delivery requiring retries and potentially emitting duplicates; DB commit does not automatically mean the broker received it.
- **From broker to consumers:** each destination updates at its own pace, ordering, and capacity; one consumer succeeding does not guarantee others have finished.
- **Read replicas:** replication managed by the database/infrastructure with its own sync and failover contract; do not conflate with application event buses.
- **Backups:** serve recovery; they do not replace event emission or daily read-model refreshes.

No standard local transaction spans SQL databases, Redis, search engines, message brokers, and mobile devices. While those places temporarily disagree, the system must know **which staleness is acceptable and which must block business actions**.

## 4. Choosing Consistency Levels by User Behavior

Not every screen must wait for every replica to catch up, and not every action can tolerate lag.

| Scenario | Contract to Consider | Typical Approach |
| --- | --- | --- |
| User updates address and reloads profile | **Read-your-writes:** the writer must see their own committed edits | Read from owner/primary or use session mechanisms providing that guarantee |
| Customer pays final price | Requires **authoritative price verification** at checkout finalization | Re-verify in checkout flow; never rely solely on search/cache |
| Product search results | May tolerate a few seconds of lag per product specs | Asynchronous search indexing, measure freshness |
| Daily analytics dashboard | May accept batch/time-windowed data | Scheduled pipelines, display last-updated timestamp |
| Revoking account access | Often needs rapid effect within specific risk bounds | Check permissions at an authoritative source, token/session revocation per design |
| Offline device entering notes | Conflicts can arise on resync | Local queue, versions, merge/conflict resolution rules |

Guarantee models applicable by need:

- **Strong/linearizable reads:** returns state under strong consistency semantics supported by the store; typically carries coordination costs or availability limits.
- **Read-your-writes:** a session reads the writes it produced, even while other sessions lag behind.
- **Monotonic reads:** a user session should not observe state revert to an older version after already seeing a newer version.
- **Eventual consistency:** if updates cease and no persistent faults exist, valid replicas eventually converge; the term **does not** specify how long convergence takes or how permanent errors resolve.

**Acceptable lag must be stated as numbers or conditions:** e.g., "At least 99% of price changes appear in search within 5 seconds; if lagging, checkout still validates price at the owner." Those are measurable targets on real systems, not automatic promises from an event bus.

For APIs: if returning `200 OK` after the source DB commits while search still lags, document that behavior. When a request is only queued for processing, `202 Accepted` expresses the "accepted for processing" contract more accurately.

## 5. Common Change-Propagation Mechanisms

| Mechanism | How It Works | Strengths and Limitations |
| --- | --- | --- |
| **Write-through / synchronous in request** | Request writes source, then updates secondary store before returning | Can reduce display lag, yet offers no cross-system atomicity; partial failure leaves inconsistent state |
| **Cache-aside + invalidation/TTL** | App reads cache; on miss, reads source and populates cache; on write, invalidates/updates | Simple, yet prone to read/write/populate races; TTL only bounds entry lifetime per config, not guaranteeing zero stale reads |
| **Transactional outbox** | Same transaction writes business row and event row; worker relays events | Avoids "DB committed but forgot to emit event" gap; still needs deduplication, ordering, relay, and duplicate handling |
| **CDC (change data capture)** | Reads changes from DB log/stream per engine capability | Reduces business-code changes, yet requires managing schemas, log retention, offsets, snapshots, and business semantics |
| **Watermark polling** | Periodically reads new/updated rows since a marker | Easy at low load; must avoid skipping ties on timestamps, late updates, or hard deletes |
| **Snapshot + incremental updates** | Loads initial state then applies subsequent events/CDC | Fits rebuilding large read models; needs exact snapshot/log boundaries to avoid gaps or misordering |
| **Bidirectional sync** | Both sides mutate and exchange changes | Needs strict identities, versions, and conflict rules; risks loops and overwrites |

Never choose solely by "fastest." Criteria include write load, acceptable lag, reliability, transaction properties, replayability, infrastructure limits, and post-incident verifiability.

### The Dual-Write Trap

Consider pseudocode:

```java
database.save(product);
searchIndex.update(product);
```

If DB commit succeeds yet the search API call fails, search retains the old price. Reordering does not fix it: search can update before the DB rolls back. Wrapping both calls in Java `@Transactional` does not enroll the search engine into the database transaction.

When source data lives in a transactional DB, **transactional outbox** is a standard way to guarantee every committed business change produces an outgoing event record. It does not guarantee single-execution at consumers; "at-least-once + idempotency" is usually the realistic contract.

## 6. Concrete Example: Updating Prices and Propagating to Projections

Suppose catalog stores prices as integer minor units (such as dong or cents per system rules) and increments `version` on each update. SQL examples below use **PostgreSQL**; adapt table names, drivers, and syntax for other engines.

### 6.1. Source Data and Outbox

```sql
CREATE TABLE product (
    id UUID PRIMARY KEY,
    name TEXT NOT NULL,
    price_minor_units BIGINT NOT NULL CHECK (price_minor_units >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE product_price_outbox (
    event_id UUID PRIMARY KEY,
    product_id UUID NOT NULL REFERENCES product(id),
    product_version BIGINT NOT NULL,
    price_minor_units BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ,
    UNIQUE (product_id, product_version)
);
```

On price change, **one transaction** executes:

```sql
BEGIN;

UPDATE product
SET price_minor_units = 125000,
    version = version + 1
WHERE id = '00000000-0000-0000-0000-000000000123'
RETURNING version;

-- Assume the statement returned version = 8 and updated exactly one product.
INSERT INTO product_price_outbox (
    event_id, product_id, product_version, price_minor_units
) VALUES (
    '00000000-0000-0000-0000-000000000888',
    '00000000-0000-0000-0000-000000000123',
    8,
    125000
);

COMMIT;
```

This illustrates a **single update pass**. Production code must capture the `version` returned by the DB rather than hardcoding 8, use prepared statements, verify record existence, and handle transaction errors. If commit fails client-side from a dropped connection, the outcome may be **indeterminate**; reconcile using a stable request/command key before retrying to avoid applying the operation twice. A random `event_id` per call **does not protect** against a client resending the same business intent.

The Java example below shows using **one connection/transaction** to update the price and write the outbox. It demonstrates the write path and separating commit errors; production apps must add idempotency keys, authorization checks, input validation, and an API contract for indeterminate outcomes.

```java
import java.sql.*;
import java.util.UUID;
import javax.sql.DataSource;

public final class ProductPriceWriter {
    private final DataSource dataSource;

    public ProductPriceWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void changePrice(UUID productId, long newPrice) throws SQLException {
        if (newPrice < 0) throw new IllegalArgumentException("Negative price");

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);
            boolean commitAttempted = false;

            try {
                long nextVersion;
                try (PreparedStatement update = conn.prepareStatement("""
                        UPDATE product
                        SET price_minor_units = ?, version = version + 1
                        WHERE id = ?
                        RETURNING version
                        """)) {
                    update.setLong(1, newPrice);
                    update.setObject(2, productId);
                    try (ResultSet rows = update.executeQuery()) {
                        if (!rows.next()) {
                            throw new IllegalArgumentException("Unknown product");
                        }
                        nextVersion = rows.getLong("version");
                    }
                }

                try (PreparedStatement event = conn.prepareStatement("""
                        INSERT INTO product_price_outbox
                        (event_id, product_id, product_version, price_minor_units)
                        VALUES (?, ?, ?, ?)
                        """)) {
                    event.setObject(1, UUID.randomUUID());
                    event.setObject(2, productId);
                    event.setLong(3, nextVersion);
                    event.setLong(4, newPrice);
                    event.executeUpdate();
                }

                commitAttempted = true;
                conn.commit();
            } catch (SQLException failure) {
                if (commitAttempted) {
                    // Uncertain whether commit actually succeeded.
                    throw new CommitOutcomeUnknown(failure);
                }
                try {
                    conn.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } catch (RuntimeException failure) {
                if (!commitAttempted) {
                    try {
                        conn.rollback();
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            }
        }
    }

    public static final class CommitOutcomeUnknown extends RuntimeException {
        public CommitOutcomeUnknown(SQLException cause) {
            super("Check the persisted operation before retrying", cause);
        }
    }
}
```

**Limitations of the example:** if `close()` or returning the connection to the pool throws after a confirmed commit, callers must still classify by error site; `commit()` success and connection-close errors have different meanings. Production systems typically use a well-tested transaction abstraction and standardized representation of unknown commit outcomes.

### 6.2. Publisher Handling Event Dispatch

A worker/publisher reads unpublished outbox rows, sends them to the broker, and records progress. If the broker accepted the message yet the publisher dies before marking `published_at`, the event may be resent. Therefore:

- Use `event_id` to identify the event and `product_id` as the routing key if per-product ordering is required.
- Establish claiming/locking when multiple publishers run; otherwise they may emit the same row simultaneously.
- Mark published only per the **desired broker acknowledgment level**; on broker timeout, the outcome may be unknown.
- Retain outbox entries long enough for retries and investigation; manage backlogs and retention.
- Never delete outbox rows as if publishing guaranteed every consumer has already processed them.

**"Published" differs from "applied by all consumers."** Each consumer tracks its own progress. If a broker tracks offsets, committing offsets too early drops unfinished processing.

### 6.3. Version-Guarded Consumers Preventing Stale Overwrites

Suppose search/read models need only the product price. Projection table at the receiving system:

```sql
CREATE TABLE product_price_projection (
    product_id UUID PRIMARY KEY,
    price_minor_units BIGINT NOT NULL,
    source_version BIGINT NOT NULL
);
```

When receiving `ProductPriceChanged(productId, version, price)`, enforce **update only if newer version**:

```sql
INSERT INTO product_price_projection (
    product_id, price_minor_units, source_version
)
VALUES (:product_id, :price_minor_units, :version)
ON CONFLICT (product_id) DO UPDATE
SET price_minor_units = EXCLUDED.price_minor_units,
    source_version = EXCLUDED.source_version
WHERE product_price_projection.source_version < EXCLUDED.source_version;
```

`:...` parameters denote bind parameters; plain JDBC uses `?`. This `ON CONFLICT` statement uses PostgreSQL syntax; on search engines, perform an **equivalent atomic version check** via the engine's API.

Suppose events arrive in order `v8 → v7 → v8`. Once `v8` is applied, `v7` and the duplicate `v8` do not overwrite the new price. Useful as this is, it has limits:

- Versions must **increase monotonically per entity**, issued by the authoritative source and persisted atomically with the change.
- When a single projection combines facts from multiple aggregates, one `version` cannot describe all dependencies; manage versions and joins under an explicit contract.
- Skipping stale events does not mean always skipping **intermediate events**. When events represent *incremental* deltas like "add 10 points," consumers must process in strict order or sources must emit replaceable full-state snapshots.
- When consumers trigger side effects like sending emails, track processed `event_id` values transactionally to prevent duplicates; projection version checks alone may not suffice.

## 7. Failure Scenarios and Handling Responsibilities

| Failure | Symptom | Responsibility and Response |
| --- | --- | --- |
| **Source committed without emitting event** | DB holds new data; receivers never see it | Producer/outbox owner ensures transactional event write; relay is monitored and retried |
| **Event delivered twice** | Consumer receives same `event_id` again | Consumer must be idempotent; store processed keys or use conditional updates |
| **Events arrive out of order** | Price from older version overwrites newer version | Producer/consumer agree on ordering keys, source versions, and comparison rules |
| **Consumer goes down** | Lag and queue depth climb | Consumer owner alerts and drains backlog; SRE supports infrastructure and storage limits |
| **One consumer succeeds, another fails** | Search is fresh while reporting lags | Each consumer tracks checkpoints and errors separately; never claim "synced everywhere" from one target |
| **Source record deleted** | Cache/search retains data or old data reappears | Owner emits deletion notice; consumer applies tombstones/invalidation and verifies retention |
| **Events unreadable after schema change** | Consumer decoding errors, backlog, or dead-lettering | Producer/consumer manage event schema versions; roll out backward-compatible changes |
| **Events lost to retention expiry** | Consumer restarts with offset too old | Pipeline owner maintains rebuild path from snapshots/authoritative source, not infinite retries |
| **Replica or cache returns stale data** | User just edited yet reads old state | API owner defines consistency level; read path picks appropriate store and surfaces lag if needed |
| **Reconciliation detects drifted projection** | Totals/prices/IDs diverge from source | Projection owner repairs drift from authoritative source, documents root cause, prevents recurrence |

Never blame everything on "the database is out of sync." Synchronization is an **end-to-end** responsibility: change producers must emit reliable signals, transport must preserve traceability/recovery, consumers must process accurately, and product owners must set acceptable lag bounds.

## 8. Responsibilities for Deletes, Edits, Retention, and Schema Evolution

Copies must receive more than `INSERT` and `UPDATE`. **Data deletion is a change that must be synchronized and verified**, especially for privacy, retention limits, or disabled accounts.

### Deletions and Tombstones

Suppose product `v12` is deleted while event `v10` still sits in a queue. If search deletes the document completely **without retaining a deletion version marker**, the consumer may process the late `v10` event and recreate the product.

Use a **tombstone** holding `product_id`, `version=12`, and `deleted` status. Upon receiving `v10`, the system recognizes it as stale and ignores it. Tombstones also need retention or watermark/rebuild strategies: pruning tombstones too early risks resurrecting data from old events. Retention duration should account for maximum event age, replay policies, and offline flows.

For personal-data erasure requests, inventory caches, search, analytics, logs, object storage, replicas, and backups; evaluate legal obligations and retention policies per type. Never treat a successful delete in the source database as proof that data is gone everywhere. Backups in particular cannot usually be edited per record: define backup retention/rotation, access controls, and erasure replay upon restore.

### Data Changes and Schema Migrations

Suppose old events carry `price` as a float while new events use integer `price_minor_units`. If publishers switch immediately before consumers support the new field, queues pile up with failures. A safe transition flow typically is:

1. Define schema versions and rules for reading old/new formats.
2. Deploy consumers capable of reading both formats before producers emit the new format, when system constraints allow.
3. Emit new payloads and watch error/lag metrics.
4. Backfill or rebuild projections if needed, with explicit snapshot and offset boundaries.
5. Remove legacy support only after confirming no valid old events/replays remain.

Never use event arrival time as business event order. Recording `occurred_at` aids tracing, yet machine clocks drift; rely on source versions or appropriate sequences/checkpoints to decide application order.

## 9. Reconciliation Is Mandatory for Long-Term Synchronization

Even with retries and idempotency, projections still drift due to bugs, partial deploys, manual historical fixes, or events expiring from retention. **Reconciliation** compares source state with derived stores and repairs discrepancies in a controlled way.

A practical workflow:

1. **Define reconciliation keys:** `product_id`, `source_version`, deletion status, and critical values. For derived data, specify the exact transformation from source.
2. **Pick a consistent comparison point:** snapshot/version or watermark; avoid false positives from comparing live source state against a projection still catching up on older events.
3. **Detect discrepancies:** count missing/extra rows, inspect version lag, partition checksums, or targeted sample queries.
4. **Repair from the authoritative source:** replay remaining events, snapshot + CDC catch-up, or rebuild partitions. Depending on the case, pause writes or enforce versions so stale repairs do not overwrite newer edits.
5. **Record and verify:** track repaired counts, remaining errors, timestamps, and root causes. Never mark "succeeded" merely because a job exited without throwing an exception.

Product search example:

```text
Source product:    id=P01, version=23, price=125000, active=true
Search projection: id=P01, version=21, price=119000, active=true

=> Search lags at least 2 versions behind for P01.
=> Inspect consumer/queue or rebuild P01 from source v23.
=> After repair, re-read search to confirm source_version >= 23.
```

If `v24` arrives during reconciliation, a blind write from snapshot `v23` can regress state. Therefore use version-conditional updates and respect source markers.

### Operations: What to Measure?

Metrics should tie directly to each flow's contract:

- **Propagation lag / freshness:** elapsed time between source commit and projection reaching that version; keep clock skew across hosts in mind.
- **Backlog, consumer lag, oldest pending age:** count and age of unprocessed events.
- **Retry rate, decoding errors, dead letters:** signals that an event type is stuck or incompatible.
- **Version drift and mismatched record count:** measured via reconciliation, not just counting received messages.
- **Recovery time after outages:** how long a disconnected consumer takes to catch up, rebuild duration, and whether it exceeds retention.
- **Deletion completion and privacy turnaround:** confirmation across destinations per applicable policy.

Example SLO: "At least 99% of product updates reflect in search within 30 seconds; events failing for over 5 minutes trigger alerts; daily reconciliation leaves zero unclassified drifted records." This is only a **sample target**, to be tuned for measurability, cost, and business risk.

Observability must pair with tracing via `event_id`, `aggregate_id`, `source_version`, `correlation_id`, and processing timestamps. Avoid placing passwords, tokens, personal addresses, or unnecessary sensitive payloads into messages and logs; events may be retained long-term and copied across many systems.

## 10. Design Boundaries in Java Applications

A clean structure can assign responsibilities like this:

```text
CatalogApplicationService
  -> ProductRepository          : updates authoritative source inside transaction
  -> ProductOutboxRepository    : records event in same transaction
OutboxRelay                   : dispatches post-commit events, retries, monitors
SearchProjectionConsumer      : version-conditional updates by source_version
CacheInvalidationConsumer     : evicts/refreshes cache, manages stale reads
ReconciliationJob             : compares, rebuilds, and reports drift
CheckoutService               : verifies authoritative price at order finalization
```

Spring's `@Transactional` or JDBC's `Connection.commit()` governs commit scope only across resources genuinely participating in the transaction. Never let `ProductRepository` silently write to search or send emails while callers assume it is one atomic transaction.

**Technical notes for Java designs:**

- Design separate keys for `event_id` (message identification) and `aggregate_id + version` (freshness ordering); do not conflate the two purposes.
- Do not blindly retry every `SQLException` at the commit boundary; classify unknown outcomes and reconcile business commands.
- Consumers must commit broker acks/offsets only after successful application per the broker's contract; side-effect handlers need separate deduplication.
- For local in-JVM caches across multiple instances, invalidating one instance does not clear caches on other instances; use TTL, pub/sub, versioning, or a consistent shared strategy.
- For critical mutations, write tests verifying **observable behavior**: accurate source row, outbox entry present, projection reaches new version, stale versions rejected, and clean catch-up after restarting the consumer.

## 11. Applied Exercises

**Exercise 1 — Data ownership.** A user-management system has an accounts DB, login session cache, staff search index, and reporting warehouse. When changing display name, contact address, and locking an account, identify the authoritative source and maximum acceptable lag for each change.

*Hint:* Display names may tolerate slight lag in search, whereas locking access typically requires prompt enforcement or security-contract checks. That difference must appear in read-path design and revocation mechanisms.

**Exercise 2 — Dual-write.** A Java service writes to the database successfully and then fails calling the search API. Rewrite the flow using transactional outbox and explain why both publisher and consumer still need idempotency.

*Hint:* DB commits the product and outbox together; the relay can redeliver if it crashes after broker ack before saving progress; the consumer deduplicates and guards versions.

**Exercise 3 — Out-of-order delivery.** A projection sits at `version=17` and receives events `v19, v18, v19` in order. How do you update if events carry **full price state**? How does the answer change if events carry only **"add 10 bonus points"**?

*Hint:* With replaceable full state, apply `v19` and ignore non-newer versions. With delta additions, intermediate events cannot be skipped; you need strict ordering, deduplication, and gap detection.

**Exercise 4 — Deletion and data resurrection.** An account is deleted at `v12`, yet an update event `v10` replays later. Design a tombstone and write condition so the account never reappears; state conditions allowing tombstone cleanup.

*Hint:* Keep deleted state with its version long enough to reject stale events; cleanup requires retention/watermark policies and plans for replay/offline sources.

**Guided Practice:**

1. Create source, outbox, and projection tables in a test database or two separate simulated stores.
2. Write multiple sequential changes to one product, confirming `source_version` increments cleanly and every committed transaction has a matching outbox row.
3. Emit the same event twice, emit out of order, stop the consumer and restart it; inspect final projection state and backlog.
4. Delete a record at a newer version, resend an older event, and confirm the tombstone blocks recreation.
5. Intentionally drop one event and run reconciliation; measure detection and repair times.

Success means **the system converges according to the defined contract** under test scenarios—not merely that the message broker reported "sent."

## Key Takeaways

When data lives in multiple places, **synchronization responsibilities must be clearly assigned across write sources, change propagation, every projection, operations, and recovery**. Know who owns each attribute, where writes are permitted, what lag is acceptable, how ordering/versions are identified, how missing/duplicate/reordered failures are handled, and how post-incident reconciliation runs. In Java applications, transactions protect changes within their supported scope; correctness across caches, replicas, search engines, and external services demands explicit contracts and supporting mechanisms.
