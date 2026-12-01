# Freshness, Read-Your-Writes, and Concurrent Update Requirements

When designing a NoSQL database, asking “is the data consistent?” is still too vague to choose storage layouts and query paths. An application needs to know **how fresh reads must be**, **whether the writer must immediately see their own write**, and **how concurrent requests modifying the same data are handled**. These three requirements are related yet distinct.

In the **Workload and Requirements** chapter, we turn user and business expectations into contracts that can be measured, designed for, and tested. This is particularly important in NoSQL because data is often partitioned, replicated, cached, or synchronized asynchronously across components.

## 1. Distinguish the Three Requirements from the Start

Suppose a retail application stores product info, shopping carts, and inventory:

1. An administrator changes a product’s price from 100,000 VND to 90,000 VND. How soon must shoppers see the new price? This is the **freshness requirement**.
2. A shopper just added an item to their cart and immediately reopens the cart. Must they see the item they just added? This is **read-your-writes**.
3. Two shoppers simultaneously buy a product with only one unit left in stock. Does the system prevent both orders from deducting inventory into negative numbers? This is the **concurrent updates requirement**.

| Aspect | Primary Question | Risk if Left Unspecified |
|---|---|---|
| **Freshness** | How recent must reads be, and how much lag is acceptable? | Displayed prices, statuses, or metrics are stale |
| **Read-your-writes** | Must a user who just wrote successfully see that exact change on their next read? | UI reports save succeeded, yet reloading shows the old value |
| **Concurrent updates** | Do overlapping read–modify–write operations on the same record preserve business rules? | Lost updates, overwrites, negative stock, duplicate request execution |

**Freshness** describes how stale observed information may be. **Read-your-writes** is a guarantee tied to the observation order of one user or session. **Concurrent update safety** is preserving invariants when multiple operations interleave. A system can satisfy one requirement while still violating another.

For example, always reading from a fast-updating replica may deliver fairly fresh data, yet a read immediately after a write might occasionally observe the prior version. Conversely, a UI can display the user’s just-submitted change using local state while other servers still read an older version and two concurrent updates can still collide.

## 2. How Should “Latest Data” (Freshness) Be Defined?

### 2.1. The Latest Version Is Not Always Immediately Visible

A piece of data may travel through multiple layers:

```text
Application writes data
       |
       v
  Writer node  -------->  Replica in another region
       |                         |
       |                         v
       +----------------->  Search index
       |
       +----------------->  Cache / CDN
                                 |
                                 v
                         Application reads data
```

If replicas, search indexes, or caches update **asynchronously**, different layers can hold different versions. A read request may receive stale data even after the initial write succeeded.

Consider an illustrative timeline; these timestamps explain the mechanism and are not fixed characteristics of any product:

| Timestamp | Event | Visible Version |
|---|---|---|
| 10:00:00.000 | Product price is 100,000 VND | Primary and replicas are all at version 7 |
| 10:00:00.100 | Writer node acknowledges new price 90,000 VND | Writer node holds version 8 |
| 10:00:00.120 | User queries a lagging replica | Still sees version 7 |
| 10:00:00.450 | Replica receives all changes | Can now see version 8 |
| 10:00:01.000 | Cache has not expired or been invalidated yet | Cache reads may still see version 7 |

This example highlights two points:

- **A successful write does not automatically mean every reader sees new data.** What is guaranteed depends on write acknowledgment rules, replication mechanics, and which source the read hits.
- **Application latency and data freshness are different.** A query returning in 5 ms can still serve 30-second-old data; a query taking 200 ms may return a fresher version.

### 2.2. Common Freshness Requirement Levels

| Requirement Level | Characteristics | Potentially Suitable Examples |
|---|---|---|
| **Strong read consistency** | Reads satisfy the committed strong consistency model, such as observing the most recent completed write in *linearizable* order | Exclusive resource allocation decisions, certain financial states |
| **Bounded staleness** | Tolerates lag but bounds it by time or version count, if the system actually provides that guarantee | State data needing synchronization within a fixed bound |
| **Operational SLO freshness** | E.g., 99.9% of changes appear on screen within 2 seconds; a measured SLO, not an absolute guarantee for every operation | List prices, descriptive details, aggregated metrics |
| **Eventual consistency** | Once updates stop and connectivity recovers, replicas eventually converge; the model itself imposes no specific time bound | View counts, recommendations, or data where delay causes no business error |

Distinguish **mechanism guarantees** from **typical observed behavior**. A system that normally replicates within 100 ms does not guarantee 100 ms replication during network partitions or heavy load.

Freshness is also usually defined per **entity** (one product, one account), rather than a vague “latest version of the entire system.” Independent records written separately do not necessarily share a single global ordering.

### 2.3. How to Measure Data Freshness

Two useful measurement approaches:

**By time**: measure the delay between when an update is committed and when it becomes observable on the target read path.

\[
\text{Visibility latency} = t_{\text{new version observed}} - t_{\text{write committed}}
\]

**By version or log position**: each update advances a version number, sequence number, offset, or equivalent token. Readers can compare the observed version against the expected version, provided these values are **validly comparable within the same scope**.

For example, if a product has `version = 18` while the search index still returns `version = 16`, the index lags by two versions for that product. You cannot compare version numbers of two independent entities to infer system-wide order.

For time-based measurements, clocks across machines can drift. Use timestamps from a single trusted source or dedicated observability tooling; never infer exact replication lag simply by subtracting two unsynchronized clocks.

Questions to ask: **which queries require freshness, at which layer is it measured, at what percentile, under peak load, and how does the application react when it falls short?**

## 3. Read-Your-Writes: Writers Must See What They Just Saved

### 3.1. Read-Your-Writes Is a Session Guarantee

A user changes their display name from “An” to “An Nguyen.” The server returns `200 OK` confirming the save succeeded. If the user immediately reloads the page and gets “An” back from a lagging replica, the experience becomes confusing.

**Read-your-writes consistency** guarantees that after a session writes an update, subsequent reads within that session’s guaranteed scope never revert to a state older than the updates that session successfully wrote. It is a **session guarantee**, typically weaker than requiring all users everywhere to always see the latest write.

```text
User A's session:

Write profile v12 -> receive ack -> Read profile -> must see v12 or newer
                                                    (within session guarantee scope)

User B in another session:

Read from lagging replica -> may still see v11 if the system allows it
```

In product documentation, *read-after-write consistency* sometimes means reads following an acknowledged write see that write; elsewhere it refers to stronger consistency. In project specifications, explicitly state **who is covered, which records, after what acknowledgment, for how long, and across which devices**.

Some databases support **causal consistency** to preserve causal order within a session; others offer specific read/write concern settings and routing. Never assume simply enabling replication or writing to multiple replicas gives you read-your-writes.

### 3.2. Four Common Ways to Satisfy Read-Your-Writes

| Approach | Mechanism | Considerations |
|---|---|---|
| **Read via a suitably guaranteed path** | After writing, read from the leader or use a strong read mode per the DBMS contract | Reading the leader alone does not automatically imply full linearizability; proper ack/read modes are still required |
| **Maintain session or causal tokens** | The client carries prior write info so later reads wait for or route to a caught-up source | Tokens must survive across requests and reach the storage layer; exact guarantees vary by DBMS |
| **Version fence / minimum version** | Writes return version `v`; subsequent reads require at least `v` | Lagging replicas may have to wait, reroute, or report unavailable; never wait indefinitely |
| **Display just-saved state in the app** | The UI retains the updated value or temporarily reads from a more consistent store | Smooths UX, but is purely a UI workaround unless backed by backend read guarantees |

Example **minimum-version protocol**, written in pseudocode to remain vendor-neutral:

```javascript
// Write API returns the accepted version.
const saved = await profileStore.updateProfile({
  userId: "u-42",
  displayName: "An Nguyễn"
});
// saved = { userId: "u-42", version: 12 }

// Next read requires seeing at least the version just written.
const profile = await profileStore.getProfile("u-42", {
  minVersion: saved.version
});
```

`minVersion` is an **illustrative application contract**, not a built-in parameter of every database. The backend must implement version checking, bounded waiting, routing to an authoritative source, or returning a meaningful error if unmet. Without backend enforcement, passing this parameter guarantees nothing.

### 3.3. Define Session and Device Boundaries

The same user may:

- Write on a phone and immediately read on a laptop.
- Log out and log back in after writing.
- Open two browser tabs editing the same document.
- Query an API directly while the UI reads from a cache.

If a session token lives only in one browser tab’s memory, the “read-your-writes” guarantee breaks across devices. The system must define whether the guarantee holds **within one tab**, **within one auth session**, **across an entire account**, or **for all readers**. Broader scopes place greater demands on token propagation or datastore consistency settings.

Alongside read-your-writes is **monotonic reads**: once a session observes version 12, subsequent reads never regress to version 11. The two properties complement each other yet differ: a session might already have observed version 12 written by someone else, even without writing anything itself.

### 3.4. “Write Succeeded” Must Be Clearly Defined

An API returning success can mean very different things:

1. The request was accepted into a queue.
2. One node received and stored the update.
3. The write reached a specific durability level or replica acknowledgment count.
4. The data has appeared in a read projection or cache.

Never reuse a single “saved” label for all four meanings if users expect new data immediately. For instance, if an API only acknowledges enqueuing an event, distinguish **processing** from **completed**; reading from the target store immediately afterward might not reflect the update yet.

## 4. Concurrent Updates: Handling Multiple Requests Modifying the Same Data

### 4.1. The Lost Update Problem

Suppose two staff members simultaneously edit a product profile currently at `version = 7`:

```text
Timestamp       Staff A                      Staff B
---------       -------                      -------
t1              Read v7
t2                                           Read v7
t3              Rename, write v8
t4                                           Change price, overwrite full v7
t5              A's new name may be overwritten by B with the old name
```

If each person reads and submits the **entire document**, the second write can wipe out the first person’s change. This is not a “NoSQL lacks consistency” flaw—it is a concurrency bug that happens in SQL too if applications lack proper concurrency controls.

Anomalies to distinguish:

- **Lost update:** A valid change is overwritten by another operation.
- **Write conflict:** Two requests attempt to modify the same state; the system detects the clash and forces one to retry or resolve.
- **Duplicate execution:** The same request is retried after a timeout and triggers side effects twice.
- **Write skew / multi-record invariant violation:** Operations read a shared dataset and modify different records; each record looks valid individually, yet an aggregate constraint breaks under insufficient isolation.
- **Out-of-order event:** A version-11 event arrives after version 12 and gets applied onto newer state if ordering is unchecked.

A single `version` field cannot solve all of these. Define the **invariant boundary**: a single field, a single document, multiple documents, a partition, or multiple services.

### 4.2. Atomic Updates Within a Single Document

Many document databases support atomic update operations **within the scope of a single document**. In MongoDB, for example, deducting inventory only if at least 2 units remain:

```javascript
const result = db.inventory.updateOne(
  {
    _id: "sku-42",
    availableQty: { $gte: 2 }
  },
  {
    $inc: { availableQty: -2 }
  }
);

if (result.matchedCount === 0) {
  // Product not found or sufficient-stock condition no longer holds.
  // Do not proceed assuming the order succeeded.
}
```

The `availableQty >= 2` predicate and the decrement execute within the same atomic document update. If two requests both want 2 units when only 2 remain, they cannot both succeed simply by reading 2 and subtracting independently inside the same document.

However, **atomicity of the stock deduction does not make the entire checkout flow atomic**. Creating an order in another document, recording payment, sending notifications, and updating analytics are separate operations. Moreover, if the same request is retried while enough stock remains for both attempts, two deductions can still happen unless idempotency is handled.

### 4.3. Optimistic Concurrency: Checking Version Before Writing

A useful strategy when conflicts are relatively infrequent is **optimistic concurrency control (OCC)**. Each document carries a `version`; write requests must declare the version they read.

Example document:

```json
{
  "_id": "product-100",
  "name": "Mechanical keyboard",
  "price": 950000,
  "version": 7
}
```

Conditional update in MongoDB:

```javascript
const expectedVersion = 7;

const result = db.products.updateOne(
  { _id: "product-100", version: expectedVersion },
  {
    $set: { price: 900000 },
    $inc: { version: 1 }
  }
);

if (result.matchedCount === 1) {
  // Write succeeded; document version incremented to 8.
} else {
  // Document missing or version has changed.
  // Re-read and resolve conflict; do not overwrite blindly.
}
```

If two clients both edit from version 7, only one command matches `version = 7`. The other sees zero matched documents and can re-read to prompt the user, merge non-conflicting fields, or retry per business rules.

**Implementation points to remember:**

1. Pass `expectedVersion` from the data the user actually read—do not fetch the latest version silently and force an overwrite.
2. Increment `version` **in the same atomic operation** as the update.
3. Distinguish “document no longer exists” from “document exists with a different version” if user feedback differs.
4. Never retry infinitely; user-driven edits require a conflict-resolution strategy.
5. A write can succeed while the response is lost; if the request is retried, deduplication is needed to prevent repeat side effects.

In REST APIs, a similar pattern uses `ETag` and `If-Match` so clients send version preconditions on `PUT`/`PATCH`. Even then, HTTP headers alone are not enough; the storage layer must still enforce the atomic match.

### 4.4. Operator-Based Updates Instead of Read–Modify–Write

For counters, a **direct increment** such as `$inc` is generally safer than having the application read `count = 10`, compute `count + 1`, and write `11`. Under read–modify–write, two requests can both read 10 and both write 11, losing an increment.

For sets of items, atomic operations like add-if-absent, unique key checks, or set structures may fit better than replacing the entire array. Still, whether an operation is atomic, commutative, or conflict-resolving depends on the **specific data type and DBMS**.

### 4.5. Multi-Document and Multi-Service Transactions

When an invariant spans multiple records—for instance, **creating an order and reserving inventory must succeed together**—single-document atomicity is insufficient.

Options depending on context:

| Scope | Approaches to Consider | Limits or Caveats |
|---|---|---|
| Single document | Atomic update, conditional update, version/CAS | Strong enough for local single-document invariants |
| Multiple documents in one database | Transactions if supported by DBMS and isolation meets needs | Must verify actual guarantees, overhead, timeouts, contention, and sharding limits |
| Multiple databases or services | State workflows, events/outbox, sagas, and compensating actions | No default global atomicity; must handle mid-flight failures and duplicate events |
| Exclusive resource contended by processes | Conditional writes, leases, or locks with safeguards | Expiring locks alone cannot stop a stalled process from writing; fencing tokens may be needed |

For example, transitioning order status `PENDING -> PAID` conditioned on “current status is still `PENDING`” prevents two requests from transitioning out of the old state twice. Yet if the system must also record a payment ledger entry in another store, design the workflow so steps are neither lost nor duplicated.

## 5. Idempotency: Mandatory When Retries and Timeouts Exist

Networks can fail at ambiguous moments:

```text
Client sends order request
       |
       v
Server created the order
       |
       X  Response lost due to network error
       |
Client retries the same request
```

From a timeout alone, the client cannot tell whether the first attempt executed. If the second attempt creates another order or deducts stock again, you have a duplicate-execution bug even if each individual write was atomic.

**Idempotency** means designing operations so repeating the same business intent produces no extra side effects. For order placement, the client can send a stable `idempotencyKey` per logical request:

```json
{
  "idempotencyKey": "checkout-req-8f12",
  "customerId": "u-42",
  "items": [{ "sku": "sku-42", "quantity": 2 }]
}
```

The server uses a unique constraint or keyed result-storage mechanism so retries with the same intent do not create distinct orders. Clearly define key scope (user, tenant, API), retention TTL, and behavior when **the same key arrives with a different request payload**.

A processing pattern may involve:

1. Check/insert the idempotency key in a race-safe manner; two concurrent requests with the same key must never both start side-effecting work.
2. Record processing state and result; on retries, return the recorded outcome or an in-progress status.
3. Apply business mutations via an appropriate transaction, or use explicit state tracking and recovery for partial progress.
4. When emitting events, attach a unique event ID and make consumers idempotent, because queues may redeliver messages.

**Idempotency does not mean every operation executes “exactly once.”** In distributed systems, you typically must accept possible re-sends/redeliveries and neutralize duplicate side effects at the receiver.

## 6. Connecting Freshness, Read-Your-Writes, and Concurrent Writes

These three requirements often lead to distinct design choices:

| Need | Target Guarantee | Applicable Mechanisms |
|---|---|---|
| A user editing their profile must see the new name immediately after saving | Read-your-writes within a defined session scope | Session tokens, suitably consistent reads, version fences |
| Users only need a recent recommendation list | SLO-based freshness or eventual consistency | Read replicas, caches, async projections with lag monitoring |
| Must never oversell available stock | Concurrent write invariant | Conditional atomic updates, or transactions if invariant spans documents |
| Two staff must not silently overwrite each other’s edits | Conflict detection and resolution | Version/CAS, ETag/If-Match, merge rules |
| Retrying payment must not create two charges | Idempotency and transaction workflow control | Unique request keys, state machines, recovery flows |
| Readers must never regress to an older version already seen | Monotonic reads | Session consistency, tokens, or sticky/routed reads |

An illustration for a catalog using replicas and caches:

```mermaid
flowchart TD
    A[Product update API] --> W[Write store]
    W -->|Ack write with version| C[Client receives new version]
    W -->|Sync| R[Read replica]
    W -->|Event| K[Cache / projection]
    C --> Q{What guarantee does the read need?}
    Q -->|At least version just written| F[Read with version check / bounded wait]
    Q -->|Lag allowed within SLO| S[Read from replica or cache]
    F --> R
    S --> K
```

The read path requiring `minVersion` needs the ability to switch sources or wait for a replica to catch up. The read path tolerating stale data can optimize cost and latency. This is an intentional split based on **operation semantics**, not a claim that caches or replicas always satisfy freshness.

### What Happens During a Network Partition?

If a database cluster splits and nodes cannot communicate across sides, the system must define behavior per operation. Allowing all sides to accept writes raises availability for writes but creates conflicts requiring reconciliation. Restricting or blocking certain writes protects consistency while reducing availability for those operations during the partition.

The CAP theorem expresses the trade-off between strong consistency guarantees and availability during a network partition; it does **not** dictate an application’s requirements. Within the same product, catalog browsing and inventory reservation can be designed with different guarantees if the storage engine and data layout support it.

## 7. Turning Business Needs into Verifiable Contracts

Words like “latest,” “immediately,” and “never overwritten” must be translated into concrete criteria. Below is an **illustrative** requirements table for a retail system:

| Business Flow | Requirement to Verify | Behavior When Unmet |
|---|---|---|
| Admin updates price | After API returns “saved,” the same admin reading back must see that version or newer | Read from an authoritative source or indicate sync pending; never display stale data as if save failed |
| Shopper views catalog page | 99.9% of displayed prices catch up within 2 seconds at projected load | Track projection lag; proactively evict stale cache or degrade display gracefully |
| Two editors edit the same product | If both start from the old version, only one write succeeds; the other receives a conflict error | Prompt re-read/merge; never overwrite automatically |
| Two orders claim the last unit | Non-negative inventory invariant always holds across committed operations | One request receives out-of-stock or waits/retries per policy |
| Client retries checkout | Same `idempotencyKey` and payload never creates a second order or deducts stock twice | Return prior outcome or in-progress status |
| System fails over across regions | Critical read/write paths meet approved consistency levels and recovery times | Reject operations that cannot uphold guarantees rather than silently corrupting data |

**Note:** Figures like 99.9% and 2 seconds are hypothetical criteria illustrating specification format, not industry norms or default NoSQL SLAs.

Every requirement must state:

- **Target:** A single document, a dataset, or an entire transaction?
- **Observer:** Just the writer, all users, one tenant, or all regions?
- **Start point:** Request received, write acknowledged, or transaction committed?
- **Read path:** Primary, replica, cache, aggregated API, or search index?
- **Tolerance:** Strict invariant, or time/SLO-bounded freshness?
- **Failure behavior:** Wait, fall back to another source, return a conflict error, retry safely, or show a syncing state?

Without aligning on these six points, engineering and operations teams may both say “consistent” while measuring two completely different phenomena.

## 8. Testing Under Load and Failure Scenarios

Read and write requirements must be tested **under concurrency**, rather than sending one isolated request and inspecting the result.

### 8.1. Testing Read-Your-Writes

Scenario:

1. Create an entity and record `version = n`.
2. Update via the official API, capturing the returned `version = n + 1` after the contracted write ack.
3. Immediately read across every read path the application actually uses (API, replica, cache, or aggregate query).
4. Verify paths with read-your-writes guarantees never return a version lower than `n + 1`.
5. Repeat under high load, when losing connectivity to a replica, and when a client switches devices/regions if the contract covers it.

Testing once may miss intermittent replication lag. Nor should you treat a locally updated UI as proof that backend read-your-writes works; verify the actual read path.

### 8.2. Testing Lost Updates and Contention

Have two or more clients read the same version and submit updates nearly simultaneously. Expected outcomes depend on business logic:

- With **OCC**, one request succeeds while the others receive explicit conflict errors or reprocess against the new version.
- With **atomic increments**, the final sum equals the initial value plus all accepted increments.
- With **inventory reservation**, under many competing orders, stock never goes negative and total reserved units never exceed available supply.
- With **idempotency**, repeating the same request multiple times produces no extra side effects.

Always test client timeouts occurring *after* the server has committed; this is a common trigger for retries and duplicate writes.

### 8.3. Testing Freshness and Recovery

Instrument both write and read paths. Observe:

| Metric | Meaning |
|---|---|
| Replication lag | Replica delay per the DBMS’s published mechanism |
| Projection/index lag | Delay until data reaches search indexes or read views |
| Cache hit rate & data age | Is data served from cache within required freshness bounds? |
| Visibility latency p95/p99 | Latency distribution for an update to become visible on a specific read path |
| `minVersion` miss rate | How often session reads fail to meet the minimum version |
| Conflict/retry rate | Contention frequency during concurrent updates |
| Duplicate suppression rate | Share of repeated requests detected and safely handled |

In a controlled test environment, inject network faults, stop a writer node, delay replicas, stall cache invalidation, and restart consumers one by one. Tie every test to **observable outcomes** and defined service bounds. Automatic recovery alone does not prove correctness if updates were lost or applied out of order afterward.

## 9. Common Mistakes When Selecting Mechanisms

| Hasty Conclusion | What Actually Needs Checking |
|---|---|
| “Using NoSQL means data is always eventually consistent, so read-your-writes is impossible.” | Eventual consistency does not preclude session guarantees; many systems offer per-operation consistency options. |
| “Reading from primary always yields the absolute latest data.” | Depends on read/write concern contracts, commit timing, failovers, and consistency settings. |
| “Once multiple replicas acknowledge a write, every replica sees it immediately.” | The specific replica selected for a read may still lag, depending on configuration and mechanics. |
| “Caching only speeds things up and cannot hurt correctness.” | Stale caches can violate freshness SLOs or read-your-writes; invalidation/versioning policies are required. |
| “Single-document updates are atomic, so the entire workflow is safe.” | Invariants may span multiple documents, queues, and services. |
| “Having a `version` field means no conflict handling is needed.” | Versions only detect/gate certain conflicts; you still need logic when conditional writes fail to match. |
| “Retrying is safe because it calls the same endpoint.” | Without idempotency, the endpoint may create duplicate orders or deduct stock twice. |
| “Last-write-wins always resolves conflicts.” | It picks one final state but can silently drop user intent; clock-based ordering also risks clock skew. |
| “Testing under low load is enough.” | Lag, conflicts, and failovers surface most clearly under heavy load or network partitions. |

## 10. Deciding Based on Real Requirements

When evaluating a new feature, walk through this decision tree:

```text
Does the feature have business invariants that must not break?
       |
       +-- Yes --> Is the invariant within one document or across entities?
       |              |
       |              +-- Single document: atomic / conditional update / CAS
       |              +-- Multiple entities: transaction or compensating workflow
       |
       +-- Must the writer read their own result immediately?
       |              |
       |              +-- Yes: define session boundary and guaranteed read path
       |
       +-- May other readers see stale data?
                      |
                      +-- No: require an appropriate read consistency model
                      +-- Yes: set freshness limits/SLO and measure the exact read path
```

Only after clarifying these requirements should you select the NoSQL database type, partitioning/replication strategy, write acknowledgment level, read consistency level, caching, schema, transactions, and error handling. A product may offer many options, yet guarantees hold only when **both configuration and application usage** match the design.

### Conclusion

Three questions must always be answered separately:

1. **How fresh must the data be?** Specify freshness per read operation, read path, scope, and measurable targets.
2. **Who must see their own updates immediately?** Define read-your-writes per session or account, routing/token mechanics, and fallback behavior when replicas lag.
3. **What must never go wrong under concurrent writes?** Lock down business invariants, and apply atomic operations, version preconditions, transactions, and idempotency at the right scope.

NoSQL provides rich levers to balance latency, scalability, availability, and consistency. Design quality depends on turning those levers into **concrete read/write contracts that can be verified under load and failure**.
