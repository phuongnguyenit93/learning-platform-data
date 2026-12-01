# Accepting Eventual Consistency When the Business Permits

## 1. Opening Scenario: Accurate Data That Has Not Appeared Everywhere Yet

An e-commerce platform has two interfaces:

- **Product admin page**: sellers edit names, descriptions, and prices.
- **Product search page**: shoppers filter, search by keyword, and browse product listings.

At 10:00:00, a seller renames a product from “Headphones A” to “Headphones A Pro”. The source database commits the write successfully. However, the search system uses a separate index and does not ingest the update until 10:00:02.

~~~text
10:00:00.000  Seller saves new name
10:00:00.020  Source database acknowledges commit
10:00:00.200  Shopper searches: list still displays old name
10:00:01.400  Sync worker processes change event
10:00:02.000  Search index displays new name
~~~

During those two seconds, **two places return different answers for the same product**. The system is in a **not-yet-converged** state, not necessarily a data bug. If the product contract accepts a few seconds of search-listing lag, this can be a sound architectural choice.

However, if the change were **revoking access to a confidential document**, **confirming payment**, or **decrementing available stock to 0**, serving or acting on stale copies can cause severe harm. Thus, you cannot proclaim “NoSQL should use eventual consistency” as a blanket rule.

**Lesson goal:** understand when **eventual consistency** is acceptable, when business invariants demand stronger guarantees, and how to make a system converge reliably rather than merely “hoping data syncs.”

## 2. What Is Eventual Consistency?

Conceptually, eventual consistency describes a system with multiple replicas or representations of the same state: once new updates **stop arriving**, assuming messages are delivered and processed successfully, replicas **eventually converge** to a consistent state per the system's rules.

This is a statement about convergence when required conditions hold; it **does not specify any time bound** and **does not guarantee convergence if messages are permanently lost, processing bugs remain unfixed, or conflict-resolution rules are broken**.

Logical example:

~~~text
Time T0:
  Source = version 8
  Read model A = version 7
  Read model B = version 6

After events are delivered and applied:
  Source = version 8
  Read model A = version 8
  Read model B = version 8
~~~

In between, a user might see version 7 or 8 depending on which read path they hit. Once converged, all copies reflect version 8 under the chosen update model.

### 2.1. Distinguishing Commonly Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Strong consistency / linearizable read-write** | Operations appear to take effect instantaneously at a point between start and completion per contract | Reading after an acknowledged write returns the latest version |
| **Eventual consistency** | Replicas may temporarily differ, converging once updates stop and the system operates normally | Search index updates behind the source database |
| **Read-your-writes consistency** | A session/user sees their own updates on subsequent reads | Seller saves a new name and sees it immediately on the admin page |
| **Monotonic reads** | A session never reads backward to an older version than already observed | Having seen version 8, never regresses to version 7 |
| **Causal consistency** | Causally related updates are observed in matching order | Seeing a reply comment only after seeing the parent comment |
| **Bounded staleness** | Staleness is capped by time or version lag per product contract | Reads cannot lag beyond a defined threshold |
| **Durability** | Acknowledged writes survive the failure modes the system commits to tolerate | Server restarts while committed data remains intact |
| **Availability** | System serves requests within defined failure boundaries | One replica fails and the service still responds |

**Durability** is not **consistency**. A replica can durably store **stale** data; a strongly consistent system still needs backups and recovery against accidental deletes.

### 2.2. “Eventual Consistency” Does Not Mean “Wrong for However Long”

An underspecified technical contract:

> Search will sync after a while.

A better contract:

> When the pipeline is healthy and load is within design bounds, 99% of product-name edits become searchable within 5 seconds. Remaining updates have retries, alerting, reconciliation, and rebuild capability; when lag exceeds thresholds, the system enters a controlled degraded state.

Those numbers are **illustrative SLO targets** showing how to write requirements, not default guarantees of any NoSQL product.

## 3. Data Grouping and Business Invariants: The Critical Boundary

An **invariant** is a condition that must hold at the times and within the scope required by the business. For example:

- An order code is charged **at most once**.
- Inventory is never sold beyond available stock under ordering policy.
- A transaction's total equals the sum of recorded entries per accounting rules.
- Revoked users cannot access confidential documents.
- No two people hold an exclusive confirmed reservation for the same seat.

Unlike slightly delayed display data, violating an invariant can create **business decisions that cannot heal themselves by waiting for convergence**.

### 3.1. “Data Grouping” Identifies Where Strong Consistency Is Needed

An **aggregate** or **business data group** can be defined as a set of state managed as one unit guarding specific invariants. For example, a shopping cart:

~~~json
{
  "cartId": "CART-072",
  "userId": "U01",
  "version": 12,
  "items": [
    { "sku": "P10", "quantity": 2 },
    { "sku": "P20", "quantity": 1 }
  ],
  "updatedAt": "2026-11-14T10:00:00Z"
}
~~~

If the invariant is “no line item has negative quantity, and total item count never exceeds 30,” the app can consider storing the whole cart in **one document** and using **versioned conditional writes / CAS** to update atomically within that document boundary, if supported by the DBMS.

However, “total items across all carts never exceed physical stock” spans **many carts and inventory**, and cannot be enforced merely by updating individual cart documents.

### 3.2. An Invariant-Based Decision Table

| Operation | Tolerates stale reads? | Tolerates invariant violation? | Design hint |
| --- | --- | --- | --- |
| Increment article view count | Usually yes | Temporary dashboard skew acceptable | Convergent counters/analytics with deduplication |
| Update product recommendations | Usually yes | Slow ranking updates rarely break transactions | Async search or recommendation projection |
| Display new user avatar | Usually yes | Doesn't have to appear everywhere instantly | Cache invalidation; read-your-writes for account owner |
| Seller edits product description | Often a few seconds | Depends on publishing contract | Write source first; index converges |
| Confirm payment | Must not decide from stale reads | **Never** double-charge | Transactions/idempotency and appropriately guaranteed source |
| Hold the last seat | High risk | **Never** confirm two guests for one exclusive seat | Consistent single arbiter; conditional write/transaction |
| Revoke access rights | Display may lag, enforcement must not violate security policy | **Never** permit unauthorized access | Auth checks authoritative source or strong revocation |

Core point: **not every part of a system needs strong consistency**. Protect invariants at the right boundaries and let **read projections** converge wherever lag consequences are acceptable.

### 3.3. Separating “Decisions” from “Display”

A product page may display an **“In Stock”** badge from a search index or cache. Yet when the shopper clicks **Place Order**, the system must verify and reserve quantity at the authoritative inventory source using conditional writes or appropriate transactions.

~~~text
Search listing: "In Stock" (may lag)
                ↓
User clicks Buy
                ↓
Inventory source checks and reserves per invariant
                ↓
Return "Order placed" only if condition is guaranteed
~~~

This pattern lets UIs stay fast without turning slightly stale data into the basis for committing a business promise.

## 4. Consistency Within One Entity vs. Across Entities

Different NoSQL databases offer different atomicity, consistency, and transaction levels. An engine may guarantee atomic updates on **one document/item** without automatically guaranteeing changes across **multiple documents, partitions, or services**.

Order flow example:

~~~text
Order O9001     -> status = PAID
Payment TX100   -> captured = true
Inventory P10   -> available = 8
Search index    -> badge = "In Stock"
Notification    -> confirmation email
~~~

Do not force one consistency policy across all of them:

1. **Order/Payment/Inventory** hold decisions protecting invariants. They need transactions, conditional writes, idempotency, or controlled distributed workflows.
2. **Search index** is a read projection; it can update asynchronously if the UI does not promise instant stock accuracy and checkout re-checks stock.
3. **Notification** can be sent after the order commits via a reliable event queue. A few seconds of email delay is fundamentally different from recording a wrong payment status.

This embodies **separating write models and read models by need**: decision state is tightly guarded while read models optimize for performance and scale.

## 5. Sample Scenario: Primary Source and Search Projection

Suppose a product management system has:

- **Product DB**: source of truth for name, description, list price, and product status.
- **Search index**: projection serving full-text search, filtering, and sorting.
- **Checkout API**: verifies price and stock at authoritative sources before committing.

~~~mermaid
flowchart LR
    A["Admin API"] --> B[("Product DB - primary source")]
    B --> C["Transactional outbox / CDC"]
    C --> D["Indexer"]
    D --> E[("Search index - projection")]
    F["Search API"] --> E
    G["Checkout API"] --> H[("Order/Inventory - decisions")]
    F -. "User selects product" .-> G
~~~

Questions to answer explicitly:

| Question | Sample system answer |
| --- | --- |
| When is a product edit considered succeeded? | When the source transaction commits |
| When can search observe the edit? | Once the event is indexed and refreshed |
| Can search lag? | Yes, within published thresholds |
| Can search index lock checkout prices? | No, check the authoritative pricing source |
| If the indexer dies, are updates lost? | No, while outbox/event log remains with retries/replay |
| If the index corrupts, how is it restored? | Rebuild from primary source and replay changes |

### 5.1. An Event Sequence

~~~mermaid
sequenceDiagram
    participant A as Admin
    participant DB as Product DB
    participant O as Outbox
    participant W as Indexer
    participant S as Search
    A->>DB: Update product P10, version 42
    DB->>O: Write ProductUpdated in same transaction
    DB-->>A: Commit succeeded
    Note over A,S: Search temporarily remains at version 41
    W->>O: Receive version 42 event
    W->>S: Upsert projection version 42
    S-->>W: Update accepted
    Note over A,S: After refresh, queries see version 42
~~~

This diagram highlights the **difference between source write acknowledgment and projection visibility**. Even when a search index accepts an upsert, when queries see the change depends on the product's refresh/visibility mechanics.

## 6. Transactional Outbox: Never Lose Changes Between Two Systems

A common bug:

~~~text
1. UPDATE product DB                  -> succeeded
2. Publish ProductUpdated event       -> network failure
3. API already returned success to seller
4. Search never receives the update
~~~

When two writes hit two systems without a shared transaction, a failure between them leaves the projection drifted indefinitely. Eventual consistency **cannot heal an event that was never emitted**.

**Transactional outbox** eliminates this class of failures by writing source data and an event notification record **within the same source transaction**.

### 6.1. Simple Pattern

~~~sql
BEGIN;

UPDATE products
SET name = 'Headphones A Pro',
    version = version + 1
WHERE product_id = 'P10';

INSERT INTO outbox (
    event_id, aggregate_id, event_type, payload, created_at
) VALUES (
    'EVT-420',
    'P10',
    'ProductUpdated',
    '{"productId":"P10","version":42}',
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

This is a **conceptual SQL example** for a transactional source; it is not universal NoSQL syntax. When a NoSQL source supports scoped transactions or single-item atomicity, design an equivalent within the guaranteed boundary. Otherwise, consider alternative event sources, reshaped aggregate boundaries, or missing-event recovery.

After commit:

1. Worker/CDC reads the outbox.
2. Dispatches the event to a queue/broker or processes directly.
3. Indexer updates the projection.
4. Marks completion and handles retries on failure.

### 6.2. An Outbox Does Not Make the Whole Pipeline “Exactly Once”

Possible failure:

~~~text
Indexer writes version 42 to search successfully
Indexer crashes before acknowledging event processing
Worker redelivers the same version 42 event
~~~

Therefore, consumers must be **idempotent**: reprocessing the same event never corrupts state. Typically use **stable IDs, monotonically increasing per-aggregate versions**, or conditional writes to prevent older events from overwriting newer ones.

An outbox reduces source–event loss, yet you still need:

- Bounded retries with backoff.
- Dead-letter queues or error storage for investigation.
- Monitoring for slow event processing.
- Replay capability after outages.
- Rules for duplicate and out-of-order messages.
- Reconciliation between source and projections.

## 7. Versions and Event Ordering: Prerequisites for Correct Convergence

Suppose product P10 receives two updates:

~~~text
Version 41: name = "Headphones A"
Version 42: name = "Headphones A Pro"
Version 43: name = "Headphones A Pro 2026"
~~~

If events reach the indexer out of order:

~~~text
43 arrives before 42
~~~

and the indexer overwrites blindly, the projection can end at **version 42**, **regressing to stale data**. Waiting longer will not converge it unless another event arrives.

One strategy attaches a monotonic version **per aggregate**:

~~~json
{
  "eventId": "EVT-430",
  "aggregateType": "Product",
  "aggregateId": "P10",
  "aggregateVersion": 43,
  "eventType": "ProductUpdated",
  "occurredAt": "2026-11-14T10:00:10Z",
  "payload": {
    "name": "Headphones A Pro 2026",
    "status": "PUBLISHED"
  }
}
~~~

Indexer applies the rule:

~~~text
Incoming event version < stored version  -> ignore
Incoming event version = stored version  -> idempotent handling / dedup check
Incoming event version > stored version  -> apply if payload carries full state
~~~

**Important condition:** If events carry only **deltas** like “increment views by 1” or “change field X,” you cannot simply skip intermediate versions. The consumer may need strict in-order processing, gap detection with missing-event replay, or fetching a **full-state snapshot** from the source before writing the projection.

### 7.1. Distinguish Event ID, Aggregate ID, and Version

| Value | Role |
| --- | --- |
| **`eventId`** | Identifies one message/event to prevent duplicate processing |
| **`aggregateId`** | Identifies the source entity, e.g., product P10 |
| **`aggregateVersion`** | Mutation sequence of the same aggregate |
| **`occurredAt`** | Business occurrence timestamp |
| **`processedAt`** | Time consumer applied the update to the projection |

Never use wall-clock timestamps from multiple machines as a **strictly ordered version** without controlling clock skew. Under concurrent multi-source updates, use a version/sequence arbiter aligned with your write model.

### 7.2. Deletions Need Versions Too

Suppose:

~~~text
Version 44: product P10 is deleted
Version 43: ProductUpdated arrives late afterward
~~~

If the projection hard-deletes the record without retaining version/tombstone metadata long enough, the late version 43 event can **resurrect the deleted product**.

One option is keeping a **tombstone with version 44** to reject older events. Define tombstone retention and handling for very old replays; immediate physical deletion is not always safe for async pipelines.

## 8. Data Replication: Eventual Consistency Happens Inside the Same Database Too

Stale reads do not occur only in “source DB → search.” A multi-replica NoSQL cluster can also return differing results depending on replication mode and read/write levels.

Example:

~~~text
Primary/leader: version 9
Replica R1:     version 9
Replica R2:     version 8
~~~

A client reading R2 can see a stale version even though a newer write already committed elsewhere.

### 8.1. Different Products Have Different Contracts

- **DynamoDB:** Certain reads on base tables and local secondary indexes can request strongly consistent reads within supported scope; queries on global secondary indexes are eventually consistent. Design must distinguish which read path is used.
- **Cassandra:** Replication factor plus read/write consistency levels like `ONE`, `LOCAL_QUORUM`, or `QUORUM` govern acknowledgments and change visibility. Quorum rules depend on topology and assumptions; no single formula guarantees everything in every failure scenario.
- **MongoDB replica sets:** Read preference, read concern, and write concern determine which nodes serve reads, write durability acknowledgments, and available consistency guarantees. Secondary reads can lag behind primary; choose semantics per business need.
- **Redis replication:** In many setups, replication from primary to replicas is asynchronous; leader failovers and replica reads must be evaluated against lag and data contracts.

These descriptions highlight **configurability**; exact behavior must be verified against your specific version, service tier, topology, and SDK. Never infer from “NoSQL” that all engines offer only eventual consistency or that all support linearizability.

### 8.2. `R + W > N` Is Not a “Magic Formula”

A rule often taught for quorum systems with **`N` replicas**, requiring **`R` replicas to read** and **`W` replicas to write**, is:

\[
R + W > N
\]

For appropriate replica sets, this expresses **overlap** between read and write quorums. Yet it **does not automatically guarantee** every read is linearizable:

- The system must define matching read/write acknowledgments.
- Replicas must resolve versions and concurrent writes properly.
- Account for hinted handoff, sloppy quorums, node replacements, repairs, and real topology.
- Network partitions, writer conflicts, and overlapping read/write timings may require stronger protocols.

Rely on the **documented guarantees of your specific database**, rather than treating an inequality as a substitute for design and testing.

## 9. Update Conflicts: Which Value Should Systems Converge To?

Eventual consistency is not always just “replica A lags behind replica B.” Systems allowing concurrent writes at multiple locations can produce **conflicts**.

Example: two devices edit a profile description while offline:

~~~text
T0: name = "An"

Device A: name = "An Nguyễn"
Device B: name = "An N."
~~~

On reconnect, the system must decide which value to keep, how to merge, or whether to ask the user.

### 9.1. Last-Write-Wins (LWW)

**Last-write-wins** is simple and makes replicas converge, yet raises hard questions:

- Is “last” determined by client clock, server clock, version, or leader order?
- Are device clocks skewed?
- Did the losing value hold valid edits that should be preserved?

LWW can fit **low-stakes display preferences**, yet risks silent data loss in shopping carts, collaborative documents, or financial records if used carelessly.

### 9.2. Optimistic Concurrency Control / CAS

When updating a single record at the primary source, use versioning:

~~~text
Read profile version = 5
Write new profile IF version = 5
  -> if succeeded, version = 6
  -> if conflicted, return error and ask to recompute
~~~

CAS prevents blind overwrites, provided the engine supports **atomic conditional writes** in the needed scope. If a user edits different fields in two browser tabs, the app can attempt field-level merges or present the conflict clearly.

### 9.3. Mergeable Operations

Some operations can be structured so results depend less on arrival order:

- **Set union:** add a tag to a tag set.
- **Max:** retain the highest observed timestamp for a metric.
- **Structured counters:** merge counter components via an appropriate mechanism.
- **CRDTs:** data types designed so replicas merge and converge despite out-of-order updates, subject to algorithmic preconditions.

Example of a **G-Counter**:

~~~text
Replica A: [A: 3, B: 0]
Replica B: [A: 1, B: 4]

Merge taking per-component max:
  [A: 3, B: 4]

Total value = 7
~~~

This is an intuitive illustration, not a claim that every Redis/Cassandra counter is automatically a CRDT. You must implement or pick suitable types, manage replica identities, and respect operation constraints.

**Important:** CRDTs aid convergence in certain models, yet do not automatically enforce invariants like “non-negative balance” or “only one seat remaining.” Invariants needing global arbitration may still require strong coordination.

### 9.4. When Conflicts Should Be Surfaced Instead of Auto-Picked

For shared editorial documents, legal records, or critical configuration, the safest choice is often storing conflicting versions and letting a user or workflow resolve them. Automatically picking “latest” can discard valid edits.

## 10. Consistency Guarantees Framed Around User Experience

An application does not need every user worldwide to see the exact same version every millisecond. Yet UX breaks badly if someone clicks **Save** and immediately sees stale data on their own screen.

### 10.1. Read-Your-Writes for the Editor

Solutions include:

1. Returning the **latest document** from the write response and updating UI immediately.
2. Temporarily reading directly from a **more consistent source** rather than lagging replicas/indexes.
3. Using a **session token/version** to verify whether a read view has caught up to the desired version.
4. Showing **“Saved; search results are updating”** when search may lag.

Example:

~~~text
Admin saves new name       -> source version 42
Admin opens detail view    -> reads version 42 from source
Shopper searches right now -> may see version 41 for a few seconds
After sync                 -> search sees version 42
~~~

This gives the editor a consistent experience while still permitting convergent read projections.

### 10.2. Monotonic Reads Within a Session

If request 1 sees version 42 and request 2 routes to a replica at version 41, the user sees state “go backward.” Mitigations include:

- Session affinity to a read path no older than the last read.
- Version/session tokens requesting a minimum read watermark.
- Session-scoped caches with sound invalidation.
- Native monotonic-read guarantees if provided by the DBMS.

Not all options exist in every NoSQL store; weigh failover, TTL, and overhead.

### 10.3. Optimistic UI Does Not Replace Confirmed Writes

An app can increment a like counter in the UI before the server responds, provided it handles outcomes properly:

~~~text
User clicks Like
  -> UI optimistically increments displayed count
  -> sends request with stable ID
  -> server confirms success: keep state
  -> server fails: roll back or show error
~~~

If “liking” triggers critical business effects (such as quota-limited voting), never rely solely on optimistic UI counts.

## 11. Scenarios Where Eventual Consistency Is Typically Acceptable

### 11.1. Views, Likes, and Analytics

A view-count dashboard lagging by seconds or minutes is completely acceptable if those counts do not drive immediate billing or strict quotas.

Common design:

~~~text
UserViewedArticle
    ↓
Event stream
    ↓
Aggregator
    ↓
Read model: views_per_article
~~~

If events flow under **at-least-once** delivery, consumers must deduplicate to prevent double-counting when accuracy is required. If approximate counts are acceptable, use appropriate statistical sketches and document error bounds.

Never equate “eventual” with “allowed to miscount forever.” **Lag** and **inaccuracy** are two separate decisions.

### 11.2. News Feeds and Recommendations

A newly published post may take a few seconds to appear in every follower's feed. Asynchronous fan-out or per-user read models keep posting latency low.

Acceptance criteria:

- Original post is durably persisted.
- Feeds can be rebuilt or backfilled for missing items.
- Private posts never leak to unauthorized viewers.
- UI does not promise every follower sees identical feeds at the exact same instant.

### 11.3. Product and Document Search

Search indexes can lag on updating names and descriptions, provided:

- Convergence and lag monitoring exist.
- Hidden/recalled items obey safety and access-control requirements.
- Purchase decisions re-verify authoritative data sources.
- Reindexing can restore missing projection state.

### 11.4. Public User Profiles

Changes to avatars, bios, or display names can propagate gradually through caches/CDNs and read models. However, changes to **passwords, access permissions, or security keys** must never share the same lag policy as avatars.

### 11.5. Offline Shopping Carts

Multi-device carts may support offline edits merged later, provided merge semantics are explicitly designed:

- Sum quantities or take max?
- Does deleting an item beat older offline edits?
- Are operation history and versions retained?
- At checkout, are stock and prices re-verified?

“Just use LWW” fails for non-commutative add/remove edits. Carts can converge per custom merge rules, while checkout still needs stronger invariants.

## 12. Scenarios That Should Not Rely Solely on Eventual Consistency

### 12.1. Ledgers and Payments

If two requests both read balance = 100 and deduct 80:

~~~text
Client A reads balance = 100
Client B reads balance = 100
Client A writes balance = 20
Client B writes balance = 20
~~~

One deduction is lost—or unchecked delta writes produce negative balances. Replicas converging to the same value **do not prove that value obeys invariants**.

Money, payments, and ledgers require transactions, source invariants, idempotency, concurrent arbitration, and reconciliation. An analytics dashboard over transactions can be eventually consistent; **the write committing a funds transfer** cannot trust arbitrary stale copies.

### 12.2. Selling Limited-Stock Products

If two regions both observe “1 item left” on lagging replicas and both confirm sales, overselling occurs. Pick a clear strategy:

- Single arbiter reserving stock via transactions/conditional writes.
- Pre-allocated regional quotas/stock with hard caps and controlled transfers.
- Controlled backorders/overselling only if **explicitly permitted by business rules**, with transparent compensation.

Choosing eventual consistency merely for fast writes does not solve unfulfillable orders.

### 12.3. Allocating Unique Names or Resources

Two people register username “minh” on unconverged replicas. If both are told they succeeded, the **unique username** invariant is broken.

You need unique/conditional writes at an appropriate consistency scope, or temporary holds confirmed only after central arbitration. If using the latter, never report “permanently claimed username” before arbitration completes.

### 12.4. Revoking Permissions and Security

If access is revoked at 10:00 while search uses stale ACLs until 10:05, a revoked user could view sensitive data during that window.

Display lag may be tolerable (e.g., a folder name lingering briefly), yet **access-control enforcement** must meet security policy consistency. Options include checking an authoritative auth service, short-lived session tokens with revocation checks, or tighter permission sync.

Never store ACLs solely inside an eventually consistent projection and claim data is protected if unauthorized access is unacceptable.

## 13. Sagas and Multi-Service Workflows: Conditional Eventual Consistency

An order workflow spanning multiple services:

~~~text
Order Service
    ↓
Inventory Service
    ↓
Payment Service
    ↓
Shipping Service
~~~

Not every system can run an ACID transaction across all services, especially with external payment gateways. One option is a **saga**: each step runs a local transaction, and if a later step fails, compensating actions trigger per business rules.

State example:

~~~text
PENDING
   ├── inventory reserved
   ├── payment authorized
   └── order CONFIRMED

If payment fails:
   └── release reserved inventory
       -> order CANCELLED
~~~

A saga lets state across services stay temporarily unsynchronized. Yet it is not a guarantee that **every discrepancy heals safely on its own**:

- Compensations can fail and require retries.
- Some actions cannot be undone (emails sent, parcels shipped).
- Without idempotency, retries repeat side effects.
- Some conditions must still be guarded immediately at local steps, such as never holding beyond available stock.

**Sagas manage multi-step workflows**, while critical invariants still need protection at their respective decision points.

### 13.1. Intermediate States Must Be Valid Business States

Avoid having only:

~~~text
PAID / NOT_PAID
~~~

when the system is actually awaiting gateway responses or processing refunds. You may need:

~~~text
CREATED
PENDING_PAYMENT
PAYMENT_AUTHORIZED
CONFIRMED
CANCEL_PENDING
CANCELLED
REFUND_PENDING
REFUNDED
~~~

These states let the system represent an “unconverged” period **without lying to users**. For instance, an API must not return “Refunded” merely because a refund request was queued without confirmation.

## 14. Convergence Lag Must Be Measurable

If the business allows 5 seconds of lag, the system must know **how much lag actually exists**.

### 14.1. Types of Lag

Example product-update timeline:

~~~text
sourceCommittedAt = 10:00:00.020
publishedAt       = 10:00:00.080
consumedAt        = 10:00:00.300
indexedAt         = 10:00:00.450
searchVisibleAt   = 10:00:01.000
~~~

You can measure:

- **Publish lag:** source commit until event availability.
- **Consumer lag:** event availability until consumer receives/processes it.
- **Index lag:** consumer processing until projection writes state.
- **Visibility lag:** written to index until queries observe it.
- **End-to-end staleness:** source commit until projection readers observe the new version.

Not every product exposes all these timestamps. Measuring across different machine clocks must account for clock skew; some lag metrics derive from sequences/watermarks instead of raw timestamp diffs.

### 14.2. You Need More Metrics Than Average Lag

A dashboard showing “1-second average lag” can hide 1% of events delayed by 30 minutes.

Useful indicators:

| Category | Examples |
| --- | --- |
| Convergence time | p50, p95, p99 of end-to-end lag |
| Backlog | Unprocessed event count, age of oldest pending event |
| Completeness | Percentage of aggregates whose projection version matches source |
| Errors | Retried events, dead-letter counts, indexing failures |
| Ordering | Version gaps, rejected stale events, conflicts |
| Recovery | Backlog replay duration post-outage, full rebuild duration |
| Permissions | Rate and lag of critical ACL/visibility updates |

Beyond immediate alert thresholds, define an **error budget** or acceptable degradation level. If 99% of events converge in 5 seconds while the tail occasionally takes a day, that may still violate publishing or moderation needs.

### 14.3. Reconciliation Mechanisms

Clean pipeline logs do not guarantee a projection has no long-term gaps. Bugs, skipped events, or incompatible mappings still happen.

A reconciliation job can:

1. Scan segments of source data by time range, ID, or tenant.
2. Compare versions/checksums/counts against the projection.
3. Flag missing, overly stale, or extra aggregates.
4. Fetch authoritative state from the source to repair the projection.
5. Report drift and track recovery until resolved.

Example:

~~~text
Product P10:
  Source version     = 43
  Search version     = 41
  Status             = STALE
  Repair action      = reindex P10 from source
~~~

Reconciliation must be idempotent and never overwrite newer versions with older snapshots while the source keeps updating.

## 15. When Lag Exceeds Thresholds: What Must the System Do?

Eventual consistency may work fine in steady state, yet **outages or backlogs** can push lag far past expectations.

Suppose the search index lags by 30 minutes:

| Situation | Possible system behavior |
| --- | --- |
| Newly created article not searchable | Show indexing notice; let author access via direct link |
| Product list shows stale price | Re-verify price at product/checkout source |
| Search index contains hidden product | Filter status/permissions at trusted source or suppress risky segment |
| View dashboard lags | Display “Data updated through 09:30” |
| Update queue fills up | Shed/limit load, scale consumers, retry, investigate incident |

“Falling back to the source DB” is not always safe for every query. Full-text search or aggregations over millions of rows may crush the primary database under equivalent traffic. When fallback is unsafe or too costly, **graceful degradation** (limiting features, labeling stale data, returning clear errors) is better than melting down the source with table scans.

### 15.1. Operational Runbooks for Prolonged Outages

An explicit runbook should specify:

- Who gets paged when lag crosses thresholds?
- When to pause accepting actions dependent on fresh projections?
- How to distinguish a lagging replica from lost events?
- When replay suffices vs. when a full index rebuild is required?
- How to ensure projections never accidentally resurrect deleted data?
- How to communicate degraded status to users?

The more a system relies on eventually consistent views, the more **observability and self-healing** must be treated as core product features rather than afterthoughts.

## 16. CAP and Consistency Tradeoffs: Understanding the Scope

CAP is often cited when discussing distributed systems under **network partitions**. Its core point: under specific definitions of consistency and availability, a partitioned system cannot simultaneously serve every request and uphold certain strong consistency guarantees across disconnected sides.

Avoid reducing it to “NoSQL always picks AP and SQL always picks CP,” because:

- Many NoSQL stores offer strong-consistency operations or configurations.
- Distributed relational databases must also handle partitions.
- A single product can expose different consistency levels per operation.
- CAP does not replace analyzing **latency, durability, conflict resolution, and invariants** during normal network operation.

### 16.1. Two Choices During a Network Partition

Suppose two regions lose connectivity:

**Choice A: Keep accepting writes in both regions.**

- Pro: preserves local write availability.
- Risk: conflicts can occur; requires merge rules and temporary divergence tolerance.
- Fits operations that merge safely or domains tolerant of post-hoc resolution.

**Choice B: Allow writes only on the side holding arbitration/quorum.**

- Pro: protects invariants/consistency per designed protocol.
- Risk: the disconnected side must reject or defer certain operations.
- Fits updates needing a single deterministic winner, such as exclusive seat holds.

In practice, choose **per data type and operation**: view counts can log locally and merge; payments must commit through an appropriately arbitrated write path.

## 17. Layered Design: Hard Invariants, Soft Read Views

A common, practical architecture:

~~~mermaid
flowchart TD
    C["Client / API"] --> W["Command / Write handler"]
    W --> A[("State source + invariants")]
    A --> E["Outbox / Event log"]
    E --> P1[("Search projection")]
    E --> P2[("Feed projection")]
    E --> P3[("Analytics projection")]
    R["Read API"] --> P1
    R --> P2
    R --> P3
    R -. "Authoritative read when needed" .-> A
~~~

This is a variant of **CQRS / read-model separation**, without requiring full CQRS or event sourcing across every application.

Principles:

1. **The state source** owns defined invariants.
2. **Events/outbox** reliably transmit committed changes.
3. **Projections** serve diverse read shapes and may be eventually consistent.
4. **Sync logic** handles duplicates, retries, out-of-order events, and deletions.
5. **Business APIs** never make irreversible decisions from unverified projections.

If a projection is wiped, it can be rebuilt from the source and logs. If the source is lost, projections alone may lack the history and invariants needed to recover fully.

### 17.1. Event Sourcing Is Optional

Event sourcing stores an event stream as the source of truth; CQRS separates write and read models. Eventual consistency frequently appears in read projections, yet:

- You can use an outbox on a standard state-based database without event sourcing.
- You can use event sourcing while certain read paths still demand strong consistency or read directly from aggregates.
- Not every domain needs separate read models from day one.

Add complexity only when it yields measurable gains in query patterns, scalability, or domain modeling.

## 18. Testing Eventual Consistency: Verify Convergence and Unconverged Behavior

A test suite that only checks “after 2 seconds search shows the new name” misses rare bugs. Test **transient states, failures, and recovery**.

### 18.1. Delayed Event Test

~~~text
1. Source commits version 42.
2. Artificially stall the consumer in the test environment.
3. Verify admin API sees version 42.
4. Verify search may still show version 41 without leaking unauthorized data.
5. Unpause the consumer.
6. Verify search eventually shows version 42.
~~~

### 18.2. Out-of-Order and Duplicate Event Test

~~~text
Send to consumer:
  ProductUpdated version 43
  ProductUpdated version 42
  ProductUpdated version 43 again
~~~

If events carry full state with version guards, the final projection must sit at **version 43**. If events carry deltas, the consumer must detect missing sequence numbers or apply its own ordering rules.

### 18.3. Delete and “Resurrection” Test

~~~text
1. Product version 50 is created.
2. Delete version 51 is applied.
3. Update version 50 arrives very late.
4. Projection must never recreate the product from the stale event.
~~~

This test is critical for access control, removed posts, and compliance deletions.

### 18.4. Outage and Replay Test

Stop the consumer or sever its connection to the index in a test environment. Keep writing to the source, then restore the pipeline and verify:

- No backlog items are lost.
- Events process idempotently.
- Lag returns to normal thresholds.
- Projections match the source by version/checksum.
- Recovery duration meets operational targets.

### 18.5. Cross-Group Invariant Test

With stock = 1, fire concurrent purchase requests reading from potentially lagging views. Outcomes must satisfy the source invariant: only the number of orders permitted by reservation policy are confirmed; other requests receive pending/failed states or backorder per business contract.

**Do not test only whether data converges; test decisions made while data has not yet converged.**

## 19. Decision Checklist: When Is Eventual Consistency Permissible?

Before choosing a consistency model, answer each question:

| Question | If “yes” | Evaluation direction |
| --- | --- | --- |
| Is the data a rebuildable projection? | Losing the projection does not lose the source | Eventual consistency is easier to accept |
| Can users tolerate slightly delayed display? | Lag does not break product promises | Set freshness SLOs and UI expectations |
| Could reading stale data cause losses or security leaks? | Acting on stale copies is dangerous | Read authoritative source or strengthen guarantees |
| Is there a cross-aggregate invariant? | Records must coordinate to stay valid | Identify transactions / conditional writes / sagas |
| Are there multiple independent/offline writers? | Conflicts can arise | Define versions, merges, and conflict resolution |
| Can you replay and repair drift? | Projections have a recovery path | Outbox/CDC, idempotency, reconciliation |
| Are lag bounds and alerts defined? | Staleness stays observable | Allow eventual consistency within measurable bounds |
| Are there cases where temporary wrongness is forbidden? | Invariant needs immediate protection | Isolate read/write paths with stronger guarantees |

### 19.1. Simple Decision Tree

~~~mermaid
flowchart TD
    A["Can this operation/read path tolerate stale data?"] -->|"No"| B["Needs matching consistent read or write arbiter"]
    A -->|"Yes"| C{"Can stale data cause irreversible wrong decisions?"}
    C -->|"Yes"| D["Re-verify authoritative source before committing"]
    C -->|"No"| E{"Pipeline has convergence + replay + monitoring?"}
    E -->|"No"| F["Design sync and recovery paths first"]
    E -->|"Yes"| G["Set lag SLOs and test real failure modes"]
~~~

This is a reasoning aid, not a safety certificate for an architecture. Severity, compliance requirements, and real technical contracts always govern the final choice.

## 20. Common Mistakes

### 20.1. Using Eventual Consistency Everywhere Because “That's How NoSQL Works”

NoSQL spans many models and products. Choose consistency from **invariants and access patterns**, never technology stereotypes.

### 20.2. Treating Sync Lag as a Rare Bug to Ignore

Whenever an app has async read models, unconverged windows exist **even when healthy**. UIs, APIs, and business flows must treat those windows as normal design states.

### 20.3. Failing to Distinguish “Processing” from “Completed”

Issuing a refund command does not mean the refund completed; enqueuing an email does not mean the user received it. Use state machines and accurate status names.

### 20.4. Ordering Versions by Client Timestamps

Clock skew and offline edits can make old data look newer. Use explicit versions or well-defined conflict resolution.

### 20.5. Skipping Intermediate Versions with Delta Events

With “+1” delta events, seeing versions 10 and 12 does not let you skip version 11; skipping v11 corrupts totals. Process deltas in order without gaps or switch to another aggregation model.

### 20.6. Replicating Without Reconciliation

Replication can copy the same bug or bad write everywhere. Projections need replay/rebuild; source data needs backups/restores per requirements.

### 20.7. Enforcing Permissions from Stale Caches or Indexes

Revoked ACLs can linger in caches. Resource-protection paths must honor revocation SLAs rather than hoping caches expire soon.

### 20.8. Labeling Entire Read Views as “Safe to Lag”

Within one screen, fields carry different risks: a lagging product name is usually far less severe than a stale checkout price or stale permissions. Classify **by field, operation, and consequence**, not just by table.

### 20.9. Ignoring Schema Changes and Rebuilds

When a projection schema evolves, older records may not match. Plan schema versions, reindexing/backfills, traffic cutovers, and rollbacks.

### 20.10. Ignoring Prolonged Outages

“It will sync eventually” means nothing if the pipeline stays down for a week. Track backlog age, set alerts, bound retries, and prepare recovery runbooks.

## 21. Practical Workflow for a New Feature

**Step 1 — Write exact business statements.** E.g.: “When a seller updates a description, their own detail page must show it immediately; global search may lag up to a few seconds normally.”

**Step 2 — List invariants.** E.g.: “No `PRIVATE` product is readable by unauthorized users; checkout never uses stale index prices to finalize invoices.”

**Step 3 — Choose authoritative sources.** Every decision needs to know which store guards the invariant. Avoid letting two stores both claim final authority without a conflict protocol.

**Step 4 — Split read models only when beneficial.** Add projections only when they cut query cost, boost performance, or serve key access patterns. Set allowed lag per projection.

**Step 5 — Build reliable update pipelines.** Use transactions/outbox/CDC, event IDs, aggregate IDs, versions, retries, and deletion handling aligned with source capabilities.

**Step 6 — Design the UX of lag.** Choose read-your-writes, syncing indicators, “updated as of” timestamps, and source re-checks before critical actions.

**Step 7 — Set SLOs and monitor.** Measure p95/p99 lag, backlog age, stale projection rates, and errors by tenant/event type.

**Step 8 — Build reconciliation and playbooks.** Compare projections against sources, replay/backfill, handle stale events, and recover from outages.

**Step 9 — Test failures.** Lag, duplicates, reordering, disconnects, failovers, delete-then-replay, stale permission reads, and concurrent invariant contention.

**Step 10 — Decide by real risk.** If the cost of stale reads/writes outweighs lower latency or higher availability, do not choose eventual consistency on that decision path.

## 22. Practice Exercises

### Exercise 1: Classifying Data

An e-learning platform tracks:

1. Lesson view counts.
2. Final exam scores used to issue certificates.
3. Related-lesson recommendations.
4. Access rights to paid courses.
5. User avatars.

**Question:** Which data can accept eventual consistency, and which needs stronger protection?

**Hint:** Views, recommendations, and avatars typically tolerate lagged reads. Certificate-issuing scores and access rights carry critical invariants; granting certificates or course access must rely on appropriately guaranteed sources. An exam analytics dashboard can lag, while the authoritative gradebook must not corrupt results.

### Exercise 2: Out-of-Order Events

Product P10 has:

~~~text
v10: name = "A"
v11: name = "B"
v12: name = "C"
~~~

The indexer receives v12 then v11; both events contain **full state**.

**Question:** Why does blind overwriting produce the wrong result? How do you fix it?

**Hint:** Applying v11 after v12 regresses the projection to B. Store the version and apply only newer states; duplicate or late events must never downgrade versions.

### Exercise 3: Delta Events

A counter starts at 10. Two valid “+1” events sit at versions 20 and 21. The consumer receives version 21 first.

**Question:** Can you apply the same “keep latest version only, ignore older ones” rule as with full state?

**Hint:** No. Skipping v20 loses one increment. Ensure every delta is applied once per desired semantics, recover gaps, or switch to a different aggregation/aggregate model.

### Exercise 4: Cart Across Two Devices

Initially a cart has 1 unit of P10. Offline device A increases it to 2; offline device B removes P10. On sync under LWW, what happens?

**Hint:** The outcome depends on which edit wins; one valid user action may disappear. Define business intent, event/operation identity, conflict policies, and how to surface conflicts when automatic merging is unsafe.

### Exercise 5: Lagging Search Projection

A seller sets product P10 to `PRIVATE` at 09:00; the search index lags until 09:03.

**Question:** How do you ensure shoppers cannot view private content during those 3 minutes?

**Hint:** Do not rely solely on the index. Search/detail APIs must check permissions against a trusted source or strong revocation mechanism meeting requirements; snippets/search results need access checks too. Hide or withhold results when permissions cannot be verified.

### Exercise 6: Double Charging

A client calls the payment API; the server processes it, the response is lost, and the client retries.

**Question:** Does eventual consistency prevent charging twice?

**Hint:** No. You need stable idempotency keys, transaction/conditional-write rules, and a way to look up processed outcomes at a trusted source. A payment UI view can lag, while the actual charge action must be accurate.

### Exercise 7: Calculating SLO Compliance

Out of 10,000 updates, 9,950 appear in search under 5 seconds and 50 take longer than 5 seconds.

**Question:** What is the 5-second convergence rate? Does it meet a 99% SLO?

**Hint:** \(9,950 / 10,000 = 99.5\%\), meeting the 99% SLO on this sample. Still inspect those 50 slow cases, especially if any stall for hours or affect permission changes.

### Exercise 8: Delete Arrives Before Edit

A document is deleted at version 16, then an update for version 15 arrives late. The consumer already removed the document from the index and lost version 16 metadata.

**Question:** What is the risk? How can you design around it?

**Hint:** The v15 event can resurrect the deleted document. Keep tombstones/versions or cross-check the source so stale events are rejected even after the item disappears from search results.

### Exercise 9: Availability Under Network Partition

An app has two features:

1. Recording a post view.
2. Reserving the last seat on a bus.

Two datacenters split while users keep sending requests to both sides.

**Question:** Should both features make the same tradeoff?

**Hint:** Views can be recorded locally and merged if deduplicated; reserving the last seat requires one arbiter, or returning pending/rejected on the side unable to confirm. Choose by invariant and consequence, not a blanket availability rule.

## 23. Conclusion

**Eventual consistency is a conditional architectural choice, never permission for data to be wrong indefinitely.** It fits when read lag carries acceptable consequences, updates converge under clear rules, and the system handles retries, duplicates, reordering, deletions, and reconciliation.

In NoSQL modeling, identify **which data groups and invariants must hold immediately**. Protect them with conditional writes, transactions, arbitration, or appropriate business workflows. Read projections like search, feeds, caches, and analytics can update asynchronously as long as they are never used to make risky commitments from stale data.

Ultimately, choosing eventual consistency is complete only once you define **permitted lag bounds, UX while unconverged, recovery paths, and operational metrics**. A system can be eventually consistent and still stay business-accurate—provided critical decision boundaries are designed properly.
