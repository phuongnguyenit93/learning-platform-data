# PACELC and How to Ask Questions About Consistency/Latency Tradeoffs

When choosing a NoSQL database, asking "is this system CP or AP?" covers only a small slice of the problem. Most of the time, the system **is not experiencing a network partition**, yet you still must decide: must a read immediately observe a write committed in another region or can it lag by a few seconds; must writes wait for multiple replicas to acknowledge or return quickly; if the network splits, how far can serving continue without breaking business invariants?

**PACELC** frames two sets of questions:

> **If there is a Partition (P), trade off Availability (A) vs. Consistency (C); Else (E), when there is no partition, trade off Latency (L) vs. Consistency (C).**

This lesson belongs to the **CAP and Tradeoffs** chapter of the Database No SQL module. Its goal is not to slap an immutable label onto each product, but to **know the right questions to ask about correctness, freshness, response times, replication scope, and network fault handling** before designing APIs, configuring reads/writes, or choosing a topology.

Examples use catalogs, inventory, orders, payments, and multi-region systems. Any timing figures are **illustrative assumptions**, not executed benchmarks or vendor guarantees.

## 1. Why Is CAP Insufficient for Real-World Decisions?

CAP focuses on one specific situation: nodes **cannot communicate with each other due to a network partition**. Yet an application can be slow every single day because a query waits on a replica in a distant geographic region, even with zero network partitions.

Practical questions include:

- On a healthy network, must we pay extra RTT to see the latest data?
- When the network splits, may both sides decide to issue the last ticket?
- Which data can lag by a few seconds without harm?
- Which data requires an atomic check at the source before returning "success"?
- Do users need to **read their own writes**?
- How do GET/POST p95/p99 change when modifying write concern or read consistency?

PACELC adds the everyday **L/C** question alongside the **A/C** question during partitions.

## 2. How Should CAP Be Understood?

| Symbol | Meaning in CAP | Do Not Confuse With |
|---|---|---|
| **C — Consistency** | In the standard CAP model, operations behave as if on a single atomic copy, typically expressed as **linearizability** | ACID "Consistency" (valid invariants) |
| **A — Availability** | Every request to a non-failing node receives a valid response per the model | 99.99% uptime or returning any arbitrary HTTP error |
| **P — Partition** | Situations can occur where node groups cannot exchange messages | An optional feature you can disable in the real world |

When a network partition occurs and both sides must serve requests, you cannot simultaneously guarantee strong CAP consistency and availability for every operation in the CAP model. A **C-leaning** policy blocks or rejects operations on sides lacking authority. An **A-leaning** policy accepts operations across multiple sides while planning how to reconcile conflicting outcomes.

**P is not a checkbox to "opt out of partition tolerance"**: partitions can still occur. You must design behavior under that fault condition.

### 2.1. "C" in CAP Differs from "C" in ACID

In ACID, Consistency describes business state constraints, such as `availableStock >= 0`. In CAP/PACELC, C describes **the consistency level of observation and operation ordering across distributed replicas**.

A linearizable `GET` of Stock does not automatically place Order and an external Payment provider into one transaction. Conversely, an eventually consistent workflow can still use conditional writes, reservation state machines, and reconciliation to avoid overselling. Therefore, state both the **consistency model** and **business invariants** explicitly.

## 3. PACELC Has Two Branches

~~~mermaid
flowchart TD
    A["Distributed system"] --> B{"Network partition?"}
    B -->|Partition P| C["Trade off Availability vs. Consistency"]
    B -->|Else E| D["Trade off Latency vs. Consistency"]
    C --> F["Behavior when groups cannot communicate"]
    D --> G["Normal behavior: how much coordination to wait for?"]
~~~

Common shorthand labels:

- **PA:** during partitions, prioritize continuing to serve some operations even if replicas temporarily diverge.
- **PC:** during partitions, protect consistency so some requests may block or be rejected.
- **EL:** without partitions, prioritize lower latency, potentially using lagging replicas/caches.
- **EC:** without partitions, prioritize stronger consistency and pay coordination costs.

Pairs like `PA/EL` or `PC/EC` should be treated merely as **directional descriptions for a specific config, workload, and operation type**, not "proof" that every read/write on a database behaves identically.

**E = Else** (no active network partition), **not Eventual consistency**. Even on a normal day, network RTT, disk syncs, queues, replication, and quorums take time.

## 4. Partition Example: Only One Ticket Left

~~~text
Before partition:
  Region A: available=1
  Region B: available=1
  Replicas synchronized

After partition:
  Region A  <---X--->  Region B
  Client A: reserve 1
  Client B: reserve 1
~~~

If both regions independently report "HELD successfully" without capacity delegation, escrow quotas, quorums, or proper ownership protocols, the system can allocate **the same single ticket twice**. Once the network recovers, merging data cannot undo promises already sent to both customers.

A C-leaning approach: only the side holding the required authority/quorum may commit; the other side rejects or waits.

An A-leaning approach for an **intent-intake API**: both regions accept requests as `PENDING` without promising the ticket is held. After the network heals, the authoritative source processes them and one request may be rejected. That is **changing the API contract**, not making the tradeoff disappear.

Distinguish clearly:

| Status | What Was Promised |
|---|---|
| ACCEPTED/PENDING | Request received; resource not yet allocated |
| HELD | Reserved under the quota invariant |
| CONFIRMED | Subsequent confirmation conditions satisfied |
| REJECTED | Request could not be granted |

A `202 Accepted` response is not equivalent to a `201 Reserved` promise.

## 5. Even Without Partitions, You Must Choose Between L and C

Suppose the Product source lives in one region and a client is in another. A replica near the client lags replication by one beat.

| Read Path | Benefit | Tradeoff |
|---|---|---|
| Local replica without waiting | Low network RTT | May observe stale copy |
| Distant leader / authoritative source | Easier to provide strong consistency per protocol | Cross-region RTT and higher p99 |
| Cache or search projection | Fast reads, scales well | TTL / invalidation / index lag |
| Local replica waiting on version token | Can satisfy read-your-writes | Sync wait or fallback |

No partition **does not mean replicas are instantaneously identical**. Networks always have latency; queues and disk writes delay replica catch-up.

The EL/EC tradeoff typically sits on the **read/write path**: whether to wait for quorum/leader, use read preference to a local replica, wait for a minimum version, or return quickly from an un-updated copy.

## 6. Latency Must Be Described by Operation Type and Percentile

Never ask only "how many milliseconds?" Ask:

- Which GET, POST, or transaction?
- p50, p95, p99 end-to-end or server-side?
- Tested in local region or cross-region?
- Cache hit or miss; small or large payload?
- Which read consistency / write concern?
- Are retries/timeouts included in latency?
- Does quorum wait for the slowest node or a subset?
- Under compaction, failover, or congestion, how does latency shift?

Illustrative hypothetical numbers, **not benchmarks**:

| Illustrative Read Path | p50 | p99 | Freshness |
|---|---:|---:|---|
| Cache near user | 3 ms | 22 ms | Depends on invalidation/TTL |
| Local replica without waiting | 8 ms | 35 ms | May be stale |
| Read coordinating with distant region | 68 ms | 230 ms | Stronger per protocol |

Never mechanically add component p99s to compute total request p99; it depends on parallel vs. sequential steps and latency correlations.

## 7. Linearizability: "After Writing, Does a Read See It?"

A **linearizable** history can be explained as if each operation took effect at a single point between its invocation and response, while honoring the real-time order of non-overlapping operations.

~~~text
10:00:01  Client A: PUT x=2 -> success
10:00:02  Client B: GET x (begins after PUT completed)
~~~

With no intervening writes, a linearizable GET on the same object must observe `x=2`. If a GET from a lagging replica still sees `x=1`, that read path does not satisfy linearizability in this history.

Linearizability is an **observable consistency level** with a defined scope. It does not automatically make multiple systems commit together, nor does it mean valid JSON or "zero data loss after crashes."

## 8. Linearizability and Serializability Are Not the Same

- **Linearizability:** emphasizes atomicity and real-time ordering of individual operations over a defined object/system scope.
- **Serializability:** multi-operation transaction histories are equivalent to some serial execution order.
- **Strict serializability:** combines serializability with corresponding real-time ordering constraints.

Examples:

- "A user who just changed their password must immediately be checked against the new value" → freshness/linearizability and auth contract.
- "Two transactions must never both sell the last ticket" → atomic conditional write / transaction isolation protecting an invariant.
- "Orders and external payment provider must stay consistent even if responses drop" → idempotency, state machines, and reconciliation on top.

Saying "strong consistency" alone is insufficient to determine transaction scope or business-outcome safety.

## 9. Other Consistency Models Are Useful Too

| Model / Requirement | Meaning | Typical Use Case |
|---|---|---|
| Eventual consistency | Once updates stop and convergence conditions hold, replicas agree | Feeds, search projections |
| Read-your-writes | A session reads its own completed writes per contract | Profile page right after edit |
| Monotonic reads | A session never steps back to an older version than already seen | Routing across multiple replicas |
| Causal consistency | Causally related operations appear in causal order | Comments and replies |
| Bounded staleness | Published upper bound on staleness | Analytics allowing 5-second lag |
| Linearizable operations | Respects real-time order for scoped objects/operations | Certain permission/quota decisions |
| Serializable transactions | Equivalent to serial transaction execution | Multi-record invariants |

Eventual does not mean data always lags by "about 1 second"; if a product states no upper bound, never promise freshness under a fixed threshold.

Read-your-writes can often be achieved via session stickiness, version tokens, causal sessions, or waiting for replica catch-up within engine capabilities. It does not mean every client across every region gets linearizability.

## 10. Not All Data Needs the Same Consistency

| Data | Risk When Stale | Questions to Ask |
|---|---|---|
| Catalog descriptions/images | Usually low | Acceptable to cache for a few minutes? |
| View counters | Usually low | Can it aggregate eventually? |
| Search results | Brief lag acceptable | Does checkout revalidate at source? |
| Price used for charging | Higher | Against which version is final price locked? |
| Inventory / last ticket | High | Does conditional commit at source prevent overselling? |
| Payment ledger | Very high | What is the authoritative source and transaction scope? |
| Revoked access permissions | Potentially very high | What maximum stale-permission window is tolerable? |
| Dashboard | Depends on user | Is last-updated timestamp displayed? |

One product can use eventual caches for catalogs, search projections for discovery, and strong conditional writes/transactions for checkout. There is no need to force one consistency level across the entire app if endpoint contracts are clearly separated.

## 11. "Strong Consistency" Must Be Bound to Data Scope

Saying "inventory needs strong consistency" still leaves out:

- One SKU/one warehouse, or total quota across multiple warehouses?
- Updating only the Stock document, or committing Order and Reservation together?
- One primary region, or multi-region multi-writer?
- Does "Success" mean intent accepted or stock held?
- Who decides final capacity?
- Must every region read the new version immediately, or only the client that wrote it?
- If the primary is unreachable, may checkout reject?
- If the write succeeded yet the response was lost, which ID looks up the outcome?

A common sound design: display estimated stock from cache for fast UI, and **at checkout, verify and conditionally hold stock at the authoritative source**. That is a decision driven by business invariants, not just picking a "CP database."

## 12. Partition Availability Means Availability of Which Operation?

A system can keep serving catalog data from cache even after losing authority to decide exact inventory during a split.

~~~text
During a network partition:
  GET catalog cached       -> may respond
  GET exact inventory      -> may wait or error
  POST reserve confirmed   -> may reject without owner/quorum
  POST reserve intent      -> may accept PENDING for later processing
~~~

Separate **API remains reachable** from **operation succeeds per original contract**. In CAP, an error response returned because a consistent operation cannot complete does not count as availability for that operation under the formal definition.

When discussing "the service must stay up," ask specifically: which GET, which POST, returning `200`, `202`, or `503`, whether write loss is allowed, and what status users are shown.

## 13. Start with Business Questions, Not Database Brand Names

An architecture meeting goes wrong fast when it starts with "Cassandra is AP so use it for everything needing availability." Start instead with these questions:

1. **Who is doing what?** Reading profiles, editing addresses, booking tickets, or transferring money?
2. **What is the data unit?** One document/key, multiple records, multiple partitions, or multiple services?
3. **What is the harm of stale data?** A few seconds of stale display, exceeding quota, wrong money transfer, or leaked permissions?
4. **What is the max latency?** What are p95/p99 SLOs for reads, writes, and full workflows?
5. **What exact consistency is needed?** Read-your-writes, bounded staleness, causal, linearizable, or serializable transactions?
6. **What happens during a partition?** Reject, bounded wait, serve cache, accept pending, or keep writing with conflict resolution?
7. **When data converges, how are conflicts handled?** LWW, versions/CAS, CRDTs, manual reconciliation, compensation, or domain merge?
8. **Who is the authoritative source?** Primary/key owner, transaction log, event stream, or external provider?
9. **Can retries/timeouts duplicate effects?** Are there idempotency keys and outcome lookups?
10. **How do we measure and prove it?** Fault/lag tests, tracing, invariant audits, and recovery checks?

These ten questions do not instantly hand you the "right" choice, yet they force **testable requirements** instead of abstract tradeoffs.

## 14. Write Measurable Consistency Contracts

Vague statement:

> The application must respond fast and always display fresh data.

You cannot use that to make PACELC decisions because "fast" and "fresh" have no bounds.

A better requirement table:

| Operation | Consistency Contract | Illustrative Latency SLO | During Partition |
|---|---|---|---|
| Read catalog | May lag up to 60 s | p95 under 100 ms in user region | Serve cache with updated-at timestamp |
| View just-created Order | Session read-your-writes | p95 under 250 ms | Read authoritative source or show PENDING |
| Hold ticket | Zero oversell; conditional commit | p99 under 500 ms when healthy | Without authority, never return HELD |
| Update profile | CAS preventing lost updates | p95 under 300 ms | Return retryable unavailable if unable to commit |
| Analytics dashboard | Aggregation lagging at most 5 min | p95 under 500 ms | Return last snapshot and data age |
| Capture payment | Never double-charge same business ID | Separate API acceptance from settlement SLA | Reconcile with provider if unknown |

All numbers in the table are **illustrative only** and must be replaced with actual system requirements.

In every row, include four essential fields: **scope**, **freshness**, **failure behavior**, and **validation**. For instance, "stale at most 60 s" must specify measuring from source event/commit timestamp to response generation; if no hard bound holds during partitions, describe it as a **conditional SLO** rather than an absolute guarantee.

## 15. Both Latency and Consistency Need Concrete Deadlines

A strong read option may wait for a replica to catch up to a version or query the leader. So "wait how long?"

Questions to ask:

- If a strong read does not finish in 200 ms, return an error or fall back?
- If falling back to stale data, is that **explicitly disclosed** to the caller?
- Can you return `PENDING` and poll instead of blocking an HTTP request for seconds?
- Is read-your-writes needed per session or globally?
- Can a reader see version 12 and then hit a replica holding only version 11?
- If data is stale, does the API return `lastUpdatedAt`/`observedVersion` or a freshness header?
- How many replicas/regions must a write wait for?
- Does the chosen configuration blow the p99 budget during compaction or failover?

Latency can be broken down conceptually:

\[
T_{\mathrm{request}}
\approx
T_{\mathrm{routing}} + T_{\mathrm{read/write}} +
T_{\mathrm{coordination}} + T_{\mathrm{queue}} + T_{\mathrm{response}}
\]

In reality steps can overlap, so this is a **root-cause diagnostic model**, not an exact sum for predicting p99. "Stronger consistency is slower" is a common trend when extra coordination is needed, not an ironclad rule that every query under every config will be slow.

## 16. Quorums: A Reasoning Tool, Not an Absolute Consistency Badge

Suppose a key has `N=3` replicas, and a design uses:

- `W=2` acknowledgments to complete a write.
- `R=2` replicas participating in a read.

In a simplified model over the same replica set with proper versioning/repair:

\[
R + W > N
\]

The intersection condition shows the read and write sets **must share at least one replica** under the model's assumptions. However, **quorum intersection alone does not guarantee linearizability** in every system; you must also verify concurrent writes, version selection, read repair, failure handling, sloppy quorums, clock behavior, and commit/leader protocols.

Example:

~~~text
N=3, W=2, R=2  -> quorum sets intersect
N=3, W=1, R=1  -> can read a replica not yet written
N=3, W=3       -> write must wait for all 3 replicas under assumptions
~~~

When one node slows down, W=3 drags latency or misses deadlines. W=1 responds faster while risking write loss or staleness depending on system and topology.

Never apply this formula blindly to multi-region replication, disjoint replica sets, managed APIs, multi-leader setups, or engines with specialized protocols. **Rely on the product's actual consistency contract rather than inventing guarantees from one inequality.**

### 16.1. Quorums and Durability Are Not the Same Property

A number of replicas ACKing does not always mean each copy fsynced data to durable storage; write concern, commit logs, and sync policies determine durability under a failure model. Quorums relate to consistency/availability; durability also requires analyzing ACKs, logs, replica retention, and backups.

## 17. Session Reads: A Middle Ground Between Fast Local and Global Linearizable

A user updates their display name:

~~~text
PUT /profile -> version=42, ACK
GET /profile (afterward, same user) -> must not see version=41
~~~

Not every client worldwide needs to see version 42 instantaneously to satisfy this UX. Mechanisms for **read-your-writes / monotonic reads** include:

- Pinning session reads to a source/replica that already saw the required version.
- Passing a **causal/session token** if supported by the product.
- Reading from leader/primary when necessary.
- Waiting for the local replica to reach a version, with deadlines/fallbacks.
- Optimistic UI updates while verifying when strict accuracy matters.

Optimistic UI is not a database consistency guarantee: the UI shows the new value immediately while the server has not yet committed. If the write fails, you must roll back or surface the conflict.

Asking the right question—**"Must the author immediately read what they wrote?"**—is more targeted and far cheaper than forcing "every replica must always be linearizable."

## 18. MongoDB: Ask via Read Concern, Write Concern, and Read Preference

MongoDB allows configuring distinct properties for reads and writes. Keep these concepts separate:

| Property | What to Ask |
|---|---|
| **Read preference** | Read from primary or secondary/nearest? |
| **Read concern** | Which visibility/snapshot guarantees apply to returned data? |
| **Write concern** | At what replica-set level must writes be acknowledged? |
| **Session/causal consistency** | How are causal/read-your-writes guarantees configured within a session? |
| **Transactions** | Which documents/shards commit atomically, and at what isolation? |

Conceptual `mongosh` example:

~~~javascript
// Write; verify write concern matches topology.
db.getCollection("products").updateOne(
  { _id: "p100", version: 7 },
  {
    $set: { name: "Mouse V2" },
    $inc: { version: 1 }
  },
  { writeConcern: { w: "majority" } }
);

// Query from an authoritative source along an appropriate request path.
db.products.findOne({ _id: "p100" });
~~~

Never assume a primary read with default read concern equals a **linearizable read**, nor that majority writes make every secondary read immediately reflect the newest version. If linearizability is needed, check supported conditions for `linearizable` read concern, primary read paths, majority writes, and version limits/timeouts; transaction snapshots and linearizable reads are not the same mode either.

**PACELC question:** when users sit in a region far from the primary, do you accept reading a nearby secondary with bounded staleness, or wait for the stronger source? When connectivity to primary/majority drops, which operations must reject instead of creating conflicting states?

## 19. Cassandra/ScyllaDB: Consistency Levels Must Match Topology and Operation

In Cassandra-family deployments, clients choose per-operation consistency levels like `ONE`, `LOCAL_QUORUM`, or `ALL` depending on capability/version. These govern how many replicas confirm/participate, affecting latency, availability, and freshness per protocol.

Questions to ask:

- What is the replication factor in each datacenter?
- Which replicas and which datacenter does `LOCAL_QUORUM` target?
- Does the request touch one partition or multiple partitions?
- How do concurrent writes, timestamps, read repair, hinted handoff, and repair interact?
- Do clients need serializability/linearizability for conditional updates?
- When must **LWT/conditional writes** be used within supported scope, with their extra coordination cost?
- If one region is unreachable, at what level can local reads/writes continue?

Normal quorum reads/writes generally **cannot be advertised as linearizable solely from R+W>N**. For business rules like preventing overselling, enforce conditions at the source using a protocol with matching scope and semantics—never use weak read-then-write hoping read quorums catch everything.

## 20. DynamoDB: Where Are Strong Reads Available and How Do Indexes Differ?

In DynamoDB, distinguish **base table reads**, **LSIs**, **GSIs**, cross-region replication, and transactional operations. Certain read paths offer strongly consistent reads within service scope; **GSIs have eventual consistency semantics** and cannot be assumed to match base-table read consistency. With multi-region replication, local strong reads (where available) are not automatically globally linearizable across regions.

Conceptual pseudocode:

~~~text
GetItem(
  TableName = "Products",
  Key = {"PK":"TENANT#t01", "SK":"PRODUCT#p100"},
  ConsistentRead = true  // only on supported read paths
)
~~~

Practical questions:

1. Right after a user writes, does the immediate GET read the base table or an index?
2. Is regional/global consistency required, or strong consistency within one region?
3. Can GSI projection lag corrupt checkout decisions?
4. Does conditional `UpdateItem` suffice for one item's quota, or is a multi-item transaction needed?
5. During regional failures, how are routing/failover and conflict resolution defined?
6. How do stronger read/write modes impact latency, capacity units, and cost?

Never use a potentially stale GSI or search projection as the final authority to deduct stock or confirm payments.

## 21. Redis: Low Latency Does Not Equal Strong Consistency

Redis often delivers sub-millisecond responses in appropriate setups with atomic single-server/key commands. However, in primary–replica topologies with configured asynchronous replication, replica reads can be stale, and failovers raise questions about writes not yet replicated.

Questions to ask:

- Is Redis a **cache** or an authoritative store?
- Do clients read primary or replicas?
- Does an atomic command/script protect one key or multiple keys in the same hash slot?
- What does a client ACK guarantee regarding persistence (RDB/AOF), replica state, and failover?
- Is `WAIT` or another replica-wait mechanism used, and what does it actually guarantee?
- When cache invalidation lags, what stale info can appear?
- During split-brain or failover, where are idempotency and business state protected?

Replication waits like `WAIT` must never be equated with system-wide durable/linearizable commits across all faults. When Redis is a cache, define the **authoritative source** for retries, reconciliation, and cache refreshes.

## 22. Search/Index/Cache: One Application Has Multiple Consistency Levels

A pipeline:

~~~mermaid
flowchart LR
    A["Product database: source of truth"] --> B["Outbox / CDC"]
    B --> C["Search index"]
    B --> D["Cache"]
    C --> E["Search API"]
    D --> F["Catalog API"]
    A --> G["Checkout validation"]
~~~

A customer finds a product in a slightly stale search index. When clicking Buy, **Checkout validation** reads/writes at the authoritative source to verify price and stock. This design achieves low discovery latency without sacrificing inventory invariants.

Specify clearly:

- Is search/cache sync speed an SLO or a hard bound?
- How is replication/index lag measured?
- When a Product flips to INACTIVE, how long at most can search still show it?
- If cache fails, could fallback source reads overload the primary?
- If events arrive duplicated or out of order, does the projection apply CAS by version?
- During a partition, search/cached catalog may stay up, yet may checkout promise inventory?

That is applying PACELC **per data path**, rather than picking one "AP" database for the whole app.

## 23. Never Classify a System with Absolute PC/PA/EC/EL Labels

Classification tables help newcomers, yet mislead decision-makers when stated without assumptions.

One product may:

- Read from the leader for checkout, yet read local replicas for catalog.
- Allow different consistency levels per request.
- Use asynchronous replication for read projections, yet conditional writes at the authoritative source.
- Accept CRDT updates during partitions, yet reject unmergeable ticket allocations.
- Support single-partition transactions, while cross-partition transactions need another mechanism.
- Offer different config modes for single-region vs. multi-region deployments.

Thus PACELC labels are useful only alongside **operation + key scope + data model + topology + read/write config + failure assumptions**.

For example, instead of saying:

> Database X is PA/EL.

Describe it as:

> For GET catalog from a nearby replica, we accept eventual consistency to keep p95 low; for POST reserve on an authoritative pool, when the write source is unreachable we return unavailable rather than double-allocating. These guarantees must be verified against Database X's exact configuration.

The second phrasing is longer, yet directly drives concrete architecture and tests.

## 24. Partitions Are Not Only "Total Link Loss Between Two Regions"

Related failure modes:

| Failure Mode | Symptom | Question |
|---|---|---|
| Link loss between DC A/B | Two node groups cannot see each other | Which side holds write authority? |
| One node isolated from quorum | Node runs locally yet cannot coordinate | Are stale reads allowed? |
| High packet loss / latency spikes | Intermittent successes and timeouts | How long is the deadline? When to fail fast? |
| Leader changed, client uses stale route | Requests hit old owner | How do fencing/versions protect state? |
| Clock skew | Timestamp conflicts/ordering misrepresent reality | Are causal/sequence tokens needed? |
| Misconfigured DNS/routing | Users routed to regions missing new data | How do session tokens and failover behave? |
| Process GC or overloaded node | Looks like a timeout without network split | Which metrics tell them apart? |

Not every timeout is a CAP-defined network partition. Yet applications still must handle **not knowing whether a request committed**. If a client times out after a write, retries need idempotency keys and outcome tracking regardless of whether the database is labeled CP or AP.

### 24.1. Protecting Against Old Leaders/Owners with Fencing

During failover, an old owner can keep running after ownership moved to a new owner. If it can still write to the source, split-brain looms.

You need owner epochs/terms/versions or **fencing tokens** checked at the authoritative storage layer. Relying on an in-memory lease TTL hoping an old worker stops on time is insufficient. Specifics depend on the system's consensus/replication protocol.

## 25. Multi-Side Writes: Conflict Resolution Is a Business Problem

Suppose a profile has field `nickname`: a user edits it on two offline devices. Last-write-wins may be acceptable if product explicitly agrees.

By contrast, two transactions selling the same last ticket cannot be merged by "pick the write with the newer timestamp" without breaking a prior promise. Strategies:

| Data / Operation | Candidate Strategy | What to Control |
|---|---|---|
| View counters | Appropriate counter/CRDT, aggregation | Event deduplication, eventual convergence |
| Simple shopping cart | Merge by item ID, set semantics | Add/remove conflicts and user intent |
| Collaborative documents | CRDT/OT if suitable | Edit ordering, tombstones, permissions |
| Personal profile fields | Versioning/LWW per contract | Unintended overwrites |
| Unique-ID tickets | Single owner / conditional allocation, escrow | Never issue twice |
| Payments | Ledger/payment provider authority + idempotency | Never double-charge |
| Access permissions | Revocation meeting required security SLA | Cache stale window and enforcement |

**Being able to merge data does not mean you can merge business promises.** Once a write returned "ticket reserved," post-hoc conflict resolution cannot cleanly preserve UX if two conflicting promises were issued.

### 25.1. CRDTs Are Not Free

CRDTs converge specific data types under clear math rules, yet:

- They do not protect arbitrary invariants spanning multiple objects.
- They incur metadata, tombstone, storage, and merge costs.
- You must define add/remove semantics and event ordering carefully.
- They do not solve payments or uniqueness of a scarce resource on their own.
- Distinguish "eventual shopping cart" from "paid Order."

Monotonic counters merge smoothly with good latency and availability; hard-capped quotas need allocation protocols or source-side conditional guards.

## 26. Escrow Quotas: An Example of Cutting Hot-Path Coordination

A pool has 1,000 total tickets, served by two independent regions:

~~~text
Global capacity = 1000

Region A granted right to issue up to 600
Region B granted right to issue up to 300
Unallocated reserve = 100
~~~

When each region issues strictly within its allocated rights, individual requests need zero cross-region coordination. To transfer 100 rights from A to B, the transfer must guarantee:

1. A stops issuing from the transferred slice.
2. B starts issuing only after transfer confirmation.
3. A transfer ID never applies twice on retry.
4. Timeouts are reconciled; never transfer extra while outcomes are uncertain.
5. Total allocated plus unallocated never violates the global invariant.

Escrow reduces **per-request coordination cost** by pre-allocating rights. In return, one region can temporarily run out of quota while another has surplus, and during partitions quota cannot freely move. That is a crystal-clear PACELC tradeoff across latency, consistency, flexibility, and availability.

## 27. Choose by SLO Instead of "Stronger Is Always Better"

Hypothetical requirements:

- Catalog pages p95 under 100 ms globally.
- Checkout p99 under 700 ms when healthy.
- Stock **non-negative**; never two confirmed holds for one numbered seat.
- Users editing their address immediately see the new version on the detail page.
- During a region outage, catalog stays browsable while checkout may stall.

Breakdown:

| Access Path | Core Requirement | Candidate Design |
|---|---|---|
| Catalog GET | Low latency and soft freshness | Nearby cache/replica, TTL/version |
| Search | Flexible queries, tolerable sync lag | Async index projection |
| Profile GET after PUT | Session read-your-writes | Session token / primary read |
| Reserve POST | Hard business invariant | Authoritative conditional write/transaction |
| Order status | Reliable progress view | State machine, monotonic/causal reads |
| Payment | Zero double charges | Stable attempt ID, provider reconciliation |

One datastore need not optimize every path. However, **adding more datastores** brings CDC/outbox complexity, schema evolution, cache invalidation, and recovery overhead. Add projections only when latency/query gains truly justify the complexity.

## 28. Never Mask Business Failures Behind Eventual Consistency

An easy anti-pattern:

~~~text
Search replica reports: 1 ticket left.
Checkout trusts search result directly and returns HELD.
Search replica had not yet received primary's sold-out event.
Two customers both receive promises for the last ticket.
~~~

The right separation:

~~~text
Search/Catalog: "likely in stock" (estimate, for discovery)
Checkout: atomic check-and-reserve at the authoritative source
Response:
  HELD or REJECTED or PENDING/UNKNOWN per contract
~~~

If all conditional stock writes coordinate within one consistency boundary, checkout still rejects insufficient stock even when the discovery UI was stale. This separates **eventual read models** from **strong business decisions**.

Even when Stock updates atomically, multi-document Order/Reservation writes still require transactions or durable workflows to avoid deducting stock without recording the hold. PACELC does not replace atomicity and idempotency engineering.

## 29. Unknown Commit Outcomes: A/C Tradeoffs Do Not Solve Every Client Fault

A request:

~~~text
Client -> Coordinator -> DB commits successfully
Client <-- X response lost

Client does not know whether commit succeeded.
~~~

You need:

- Stable business intent ID, e.g., `reservationId=R1001`.
- Unique/conditional outcome ledger.
- A way to read decided status from an authoritative source.
- Bounded-backoff retries reusing the same intent ID.
- `UNKNOWN/PENDING_RECONCILIATION` status where appropriate.
- Compensation or manual reconciliation when external systems remain ambiguous.

An "available" API returning the wrong answer after a timeout is worthless. Never treat a timeout as proof the write rolled back. These guarantees apply independently of PA/PC labels.

## 30. Cross-Region Latency Is More Than Distance

Cross-region RTT imposes a physical floor on protocols exchanging messages before committing. On top of that:

- Number of coordination round trips.
- Waiting on quorums, straggler replicas, or leader transfers.
- Disk/journal syncs and compaction.
- Shard fan-out, network congestion, or packet loss.
- TLS/session handshakes.
- Transaction retries, contention, and queues.
- Request timeouts and cancellations.
- Overlapping vs. sequential steps.

If a write must wait for a cross-region round trip, "shaving 1 ms off JSON serialization" will not erase that RTT. Better question: **Does this operation truly require a global commit?** If not, can you shift work to local projections, session guarantees, escrow quotas, or intermediate pending workflows?

At the same time, never strip away coordination if doing so breaks the "no overselling" invariant. Optimize performance strictly within **defined correctness constraints**.

## 31. Separate Consistency from Durability, Backups, and Security

PACELC does not cover every quality attribute:

| Attribute | Question |
|---|---|
| Consistency | Which versions do reads see, and how are writes ordered? |
| Durability | Which crashes do ACKed writes survive? |
| Availability | Under a failure scenario, which operations succeed? |
| Latency | What are end-to-end p95/p99? |
| Isolation | Which anomalies can concurrent transactions produce? |
| Security | Who may read/write, and how fast do revocations take effect? |
| Recoverability | Are backups/PITR in place, and what are restore RPO/RTO? |
| Cost | Cross-region network, index/replication/compute costs? |

A replica serving the freshest reads without durable disk writes may fail durability. A system with majority writes yet stale permission caches can still breach security. A system with solid backups taking hours to restore a lost region misses availability SLOs.

Build an **attribute matrix** rather than treating PACELC as a substitute for every architectural decision.

## 32. Per-Endpoint Failure Contract

Sample matrix for one product:

| Scenario | Catalog GET | Stock Reserve POST | Order GET | Payment |
|---|---|---|---|---|
| Normal | Cache/replica with freshness metadata | Conditional commit at source | Read-your-writes or source | Provider idempotency |
| Secondary lag | May return stale | Never decide from secondaries | Wait for version / fallback if needed | Independent of secondaries |
| Primary/quorum unavailable | Cached catalog if still valid | Unavailable or unpromised PENDING | Last state with freshness label | Reconcile, zero double-charges |
| Region partition | Local reads per contract | Only authorized side allocates | May be delayed/partial | Never start blind new charges |
| Response lost after commit | GET unaffected | Retry with same business ID | Look up outcome | Query provider by attempt ID |
| Link recovered | Reconcile stale data | Process pending intents safely in order | Refresh projections | Reconcile callbacks |

This table does not prove a specific topology magically meets every box—it is **the target contract to test against**. If the implementation falls short, change the design or document the limits rather than getting surprised in production.

## 33. Step-by-Step PACELC Decision Process

Instead of picking a database first, move from questions to a **measurable contract**:

~~~mermaid
flowchart TD
    A["Pick a business operation"] --> B["Identify invariants and data owner"]
    B --> C{"Does reading stale data break business logic?"}
    C -->|Yes| D["Choose concrete freshness / consistency guarantee"]
    C -->|No| E["Set measurable staleness budget"]
    D --> F["Define healthy-mode latency SLO"]
    E --> F
    F --> G{"During partition, is continuing safe?"}
    G -->|No| H["Fail closed / unpromised pending"]
    G -->|Yes| I["Serve locally / rule-based conflict resolution"]
    H --> J["Test concurrency, lag, failover, and timeouts"]
    I --> J
    J --> K["Finalize topology, read/write configs, cost"]
~~~

The workflow boils down to four decisions:

1. **Safety:** what must never be violated?
2. **Freshness:** who needs how fresh a view?
3. **Failure behavior:** if the data owner is unreachable, what is accepted vs. rejected?
4. **Performance:** while upholding the first three, what latency and cost budgets apply?

Be explicit when requirements contradict under the model. For instance, demanding "every region keeps issuing the exact same last ticket during a partition with zero communication and zero pre-allocated rights" is impossible in distributed systems. Never claim a cache solves that.

## 34. Sample Architecture Decision Record

Capture each operation in a compact decision record:

~~~yaml
operation: reserve-seat
owner: inventory-service
scope:
  aggregate: event-42/seat-A10
  regions: [region-a, region-b]
businessInvariant:
  - "At most one valid reservation per seat ID at any time"
consistency:
  write: "Conditional commit at owner or equivalent protocol"
  read: "Display may be stale; checkout must revalidate"
latencySlo:
  healthyP95Ms: 250
  healthyP99Ms: 700
partitionBehavior:
  - "Never return HELD without verifying allocation authority"
  - "May return PENDING without claiming seat is held"
retryContract:
  key: reservationId
  duplicate: "Replay stored outcome"
  unknownCommit: "Query outcome by reservationId"
observability:
  - "Oversell invariant violations"
  - "Reservation conflict rate"
  - "p95/p99 latency"
  - "Replica/read lag"
validation:
  - "Concurrent writes to final seat"
  - "Network partition"
  - "Commit-success-response-lost"
~~~

This is **illustrative discussion YAML**, not a database config file. Regions, SLOs, and schema are examples. Its value lies in letting reviewers ask "where is this guarantee verified?" instead of arguing over labels.

### 34.1. Questions Reviewers Should Ask

- Does the invariant live in a real owner or implemented protocol?
- Can asynchronously replicated data mislead a caller into a bad decision?
- What is the deadline for requests waiting on strong consistency?
- When success cannot be returned, do callers know how to retry safely?
- Can retries double-commit side effects outside the database?
- By what protocol can ownership transfer when a region loses connectivity?
- Will post-partition reconciliation force revoking prior promises?
- Do latency SLOs include errors, cache misses, cross-region RTT, and retries?
- Are metrics sufficient to verify staleness bounds?
- Is there a rollback/migration path if this choice misses SLOs?

## 35. Case Study A — Edited Profile vs. Stale Replica

**Requirement:** a user clicks Save profile and immediately opens the detail page; they must see their new name. Other users may briefly see the old name.

### Suggested Contract

- Write: return success once the authoritative source confirms per durability contract.
- Response carries `version=42` or a suitable session token.
- Immediate GET after PUT in the same session: return at least version 42, or wait/fall back within deadline.
- GET from other users: may hit local replicas within a published freshness SLO.
- During partition: cached views remain browsable with clear labeling; profile edits may reject if the authoritative source is unreachable.

### Questions to Ask

1. Can the client pass a causal/version token?
2. What is the local replica's p99 catch-up lag?
3. When the replica lags behind the required version, does falling back to primary blow SLOs?
4. Across failover, how are monotonic session reads preserved?
5. If PUT times out after commit, can the API look up the outcome by version/intent ID?

This shows you do not need **global linearizable reads for everyone everywhere** just to protect the author's own read-after-write UX.

## 36. Case Study B — Last Ticket and Zero Overselling

**Requirement:** total issued seat IDs or quota must never exceed sellable capacity.

### Invariant

\[
\text{confirmed} + \text{valid held} \leq \text{capacity}
\]

For uniquely numbered seats, you also need uniqueness of `seatId` across valid reservations/confirmations.

### Write Path

~~~text
Client Reserve(seatId, reservationId)
  |
Authoritative conditional check
  |
Commit reservation + seat claim within consistency boundary
  |
Return HELD / REJECTED / PENDING per actual state
~~~

**PACELC questions:**

- If A–B splits, may both issue **the same** seat A10? If so, who prevents duplicates?
- If the authority in A is unreachable from B, may B issue it or must it fail closed?
- If B must keep serving, can **disjoint seat IDs** be pre-allocated to B?
- Is returning PENDING acceptable to avoid false promises?
- How stale can UI availability counts be, and does checkout revalidate?

**Key takeaway:** discovery UX can stay fast via search/caches, yet the `HELD` promise must be guarded by a proper protocol. CAP/PACELC frames the tradeoff; it does not replace transactions, idempotency, and uniqueness checks.

## 37. Case Study C — Analytics and Convergent Counters

Suppose a dashboard shows view counts:

~~~text
Region A counts 120 views during partition.
Region B counts 80 views during partition.
After network healing, totals must aggregate validly.
~~~

If the business tolerates briefly stale displays, counters/events can merge under a provably sound model. For example, a `viewEventId` delivered twice must not be counted twice if exact-once effect is required. Approximate counters can publish acceptable error margins.

Questions:

- Do we only need directional trends or settlement-grade exactness?
- How long can data lag when healthy?
- During partitions, may dashboards show stale numbers with a timestamp?
- When events replay or both sides increment, what merge operation applies?
- Are watermarks / point-in-time cutoffs needed?
- Is this output used to **drive billing/quotas** or purely for observation?

Both are called "counts," yet a view counter and an account balance demand radically different contracts. Never pick AP/EL for a **financial ledger** just because it stores numbers.

## 38. Case Study D — Revoking Access Permissions

**Requirement:** an admin revokes a user's access; sensitive APIs must stop permitting access within a narrow acceptable window.

A global permission cache achieves low latency, yet after admin revocation, a distant replica may not have the event yet. Questions:

1. Which operations require near-instant enforcement?
2. Must permission versions or short-TTL tokens be checked against a stronger source?
3. How long do already-issued JWTs remain valid?
4. If the policy store/quorum is unreachable, do sensitive APIs **fail open** or **fail closed**?
5. If 30 seconds of stale permissions are allowed, what is the worst-case exposure?
6. How are propagation lag and requests using stale permission versions measured?

"Reading permissions from cache is super fast" is not good enough when security forbids stale authorization. Conversely, non-sensitive actions can accept softer tradeoffs. **Classify consistency by risk severity**, not read throughput alone.

## 39. Experiment: Measuring Latency and Staleness Under Normal Operation

A lab environment has a data source and distinct replicas/read paths with observable replication policies. Never assume feature names produce identical numbers across engines.

### 39.1. Setup

- Create a record `profile:u42` with a monotonically increasing version and fresh value.
- Connect one writer to the designated authoritative source.
- Connect two readers: one on a stronger path, one on a replica/eventual path if supported.
- Use synced clocks and tracing to correlate requests; avoid sub-ms deductions from unsynchronized host clocks.
- Record setup details: DB version, topology, replication, consistency levels, read preferences, regions, and background load.

### 39.2. Procedure

1. Writer writes version `v+1` and receives ACK.
2. Immediately after ACK, each reader runs GETs in a bounded loop.
3. Record observed version, latency, stale-read count, and catch-up time/conditions.
4. Repeat across varying load levels.
5. For each config, measure read/write p50/p95/p99, stale-read fraction, and age/version lag.
6. Enable read-your-writes/session tokens if supported and measure wait/fallback costs.
7. Separate healthy, high-load, and post-failover datasets rather than averaging them together.

### 39.3. Metrics to Report

| Metric | Interpretation |
|---|---|
| Read p95/p99 | Reader-perceived latency |
| Write p95/p99 | Latency up to defined ACK milestone |
| Stale read fraction | Share of reads missing the expected version |
| Observed version lag | Version delta on the same record |
| Age of last applied update | Staleness measured against trusted time |
| Read-your-writes failures | Session contract violations |
| Retry/timeout | Extra load or uncertain outcomes |
| Cross-region bytes | Inter-region data transfer cost |

**The goal** is plotting a latency–freshness tradeoff curve on real configs, not proving beforehand that stronger consistency is always slower by a fixed ratio.

## 40. Experiment: Network Partitions and Recovery

Execute only in an **authorized test environment safe for disruption**—never induce partitions in production. Use network fault injection or replica disconnect tools appropriate to the engine.

~~~text
T0: Replicas synchronized.
T1: Split node groups A and B so they cannot communicate.
T2: Send reads/writes to both A and B.
T3: Log all responses: HELD/PENDING/ERROR/STALE.
T4: Restore connectivity.
T5: Monitor recovery, merges, replication, and reconciliation.
T6: Audit invariants and final data.
~~~

Verification questions:

- Did the unauthorized side error/wait as designed?
- Did the side with quorum/ownership keep committing?
- Were stale GETs labeled with freshness metadata?
- Did two conflicting commits occur for the same seat ID?
- If both sides accepted writes, did the merge policy preserve domain semantics?
- Did any requests time out after committing? How do clients verify via business ID?
- Post-healing, did data converge per published model?
- Did compaction/repair/replay raise p99, and is that reflected in SLOs?
- During leader failover, did owner epochs/fencing block stale writers?

When evaluating results, **separate business safety, consistency, availability, and latency**. Rejecting all writes preserves safety while failing availability targets; returning 200 blazingly fast while double-booking fails correctness.

## 41. How to Interview Product Teams to Clarify Tradeoffs

A common demand:

> "The system must always stay up, respond instantaneously, and show everyone the exact same data."

Without clarification, engineering may pick the wrong replication/consistency or commit to impossible SLOs under partitions. Turn that demand into a concrete conversation.

**Product:** "Customers need to see remaining ticket counts right away."

**Engineering:** "Do you mean the count shown on the listing page can lag 1–5 seconds, as long as clicking Reserve confirms real availability without double-booking?"

**Product:** "Listing lag is fine, just never double-book once Reserve succeeds."

**Engineering:** "If a customer's region cannot reach the confirmation authority, is showing PENDING or asking them to retry acceptable?"

**Product:** "Yes, as long as we never say it's reserved unless we're sure."

**Engineering:** "When healthy, is the target p95 200 ms or p99 1 second? Must every region see HELD instantly, or only the user who just reserved?"

**Product:** "The person who reserved must see it right away; others can wait briefly for updates."

Now you have a concrete contract:

~~~text
Catalog/availability preview:
  eventual, may lag within SLO bounds

Reserve decision:
  conditional commit, zero overselling
  if unverifiable -> PENDING or unavailable

Same-user Order status:
  read-your-writes / query authoritative outcome

Operational target:
  measure p95/p99 separately in healthy and failure scenarios
~~~

Good interviews never start with "Do you want CP or AP?" because product owners rarely speak in those terms. They start with **consequences of being wrong, acceptable staleness, and fallback behavior when truth cannot be verified**.

## 42. System Design / Interview Question Bank

Use this checklist when evaluating any NoSQL requirement:

### Data and Invariants

1. Where is the authoritative data source?
2. Which key/record enforces the invariant?
3. Does one update span multiple partitions or services?
4. If two users write concurrently, which outcomes are valid?
5. Can updates merge via commutative/associative operators?
6. Does "succeeded" mean committed, intent accepted, or full workflow done?

### Consistency / Freshness

7. Must the writer immediately read their own write?
8. Must two distinct sessions see the same version at the same instant?
9. How stale may reads be when the system is healthy?
10. Are monotonic reads required when a client switches regions?
11. Are there causal relationships between events that must be preserved?
12. When a version hasn't reached a replica yet, does the caller wait or read elsewhere?

### Latency / Cost

13. What are p95/p99 SLOs per operation?
14. Which regions host users vs. data owners?
15. Which steps incur cross-region RTT?
16. Do reads/writes wait for quorums, leaders, or log syncs?
17. How do cache hits/misses, fan-out, and retries impact tail latency?
18. Can async projections be used while still protecting invariants?

### Partitions / Failover

19. When two node groups cannot communicate, which side holds write authority?
20. Which status/error does an uncommittable request return?
21. Is PENDING acceptable instead of immediate SUCCESS?
22. If both sides accept writes, where are conflicts merged or compensated?
23. When an old owner recovers, how are stale writers blocked?
24. If a client times out after commit, which key queries the outcome?

### Verifiability

25. Which metrics track stale reads, replica lag, p99, conflicts, and invariant violations?
26. Which fault-injection tests prove the promises?
27. Are RPO/RTO and restore separated from consistency contracts?
28. When data is ambiguous, who owns reconciliation?
29. Is the API contract documented so clients know how to retry and fall back?
30. Which assumptions must be revisited when scaling or adding regions?

Answers to these questions are worth far more than a product table sorted by "strong/eventual."

## 43. Misconceptions to Avoid

| Misconception | Why It Is Wrong | Better Approach |
|---|---|---|
| "CAP forces picking two of three at all times" | The A/C tradeoff surfaces during partitions | Specify failure scenario and operation |
| "P can be dropped because our network is good" | Partitions can still happen | Design partition handling and recovery |
| "PACELC is the name of a DB consistency level" | It is a tradeoff framework | Check guarantees per API/config |
| "E stands for eventual consistency" | E = Else | Analyze normal unpartitioned operation |
| "C in CAP equals ACID C" | Different definitions | Separate linearizability from invariants |
| "In a CP system every GET is slow" | Read paths, leaders, caches, and configs vary | Measure against your workload |
| "An AP system cannot uphold any invariant" | Can uphold local or escrow invariants | Define scope and protocol |
| "Eventual means guaranteed lag under 1 second" | Carries no automatic bound | Measure lag and publish SLOs |
| "Quorum R+W>N guarantees linearizability everywhere" | Needs extra assumptions and protocols | Rely on the engine's contract |
| "Majority writes mean secondary reads are instantly fresh" | Replication/read modes vary | Pick read paths matching needs |
| "Read-your-writes means all sessions are linearizable" | Session guarantee is narrower | Use tokens/owners per scope |
| "Low average latency is enough" | p99 can spike during conflicts or failover | Measure percentiles |
| "A replica near the user always has latest data" | Propagation lag still occurs | Track freshness metadata/versions |
| "If the API returns 200 it is available and correct" | May return stale data or break business invariants | Validate domain outcomes |
| "Caches can guarantee checkout won't oversell" | Caches are not decision authorities | Use conditional writes at owner |
| "Timeout means the DB didn't commit" | ACK may be lost after commit | Use idempotency and outcome queries |
| "Conflict merges always fix side effects" | Promised tickets/charges cannot simply merge | Enforce domain safety pre-commit |
| "Strong consistency gives durability and backups for free" | Separate properties | Specify write concern and RPO/RTO explicitly |
| "One DB must use the same consistency mode for every API" | Operations differ in risk and SLA | Decide per operation |
| "To be fast you must abandon all consistency" | Session guarantees, projections, and escrow exist | Optimize within invariants |
| "Global active-active is always fast and conflict-free" | Multi-writer needs ordering/merging | Specify conflict protocols |
| "Every failure is a CAP partition" | Overload, GC, and client timeouts exist too | Classify failures and test each |

## 44. Practice Exercise A — PACELC Analysis from Requirements

An app exposes four APIs:

~~~text
GET /products/search
GET /orders/{id}
POST /seats/{id}/reserve
GET /analytics/views
~~~

Hypothetical requirements:

- Search may lag updates by 30 seconds.
- Users who just created an Order must read their own order status.
- No seat ID may be confirmed for two Reservations.
- Analytics may lag 5 minutes but must display a watermark.
- If one region loses connectivity, the catalog must remain browsable.

Complete the table:

| API | Concrete Consistency | Hypothetical Latency SLO | Partition Behavior | Source of Truth | How to Measure |
|---|---|---|---|---|---|
| Search | Fill in | Fill in | Fill in | Fill in | Fill in |
| Order GET | Fill in | Fill in | Fill in | Fill in | Fill in |
| Reserve | Fill in | Fill in | Fill in | Fill in | Fill in |
| Analytics | Fill in | Fill in | Fill in | Fill in | Fill in |

Propose three different designs: (1) single write region, (2) globally distributed read replicas, (3) regional seat ID / escrow allocation. For each design, identify what gets faster, what loses guarantees during a partition, and what recovery work is required.

## 45. Practice Exercise B — Partition Faults and Observations

Suppose a cluster has three replicas A, B, C. A **simplified-model** experiment uses `N=3` and R/W read/write rules over the same replica set; do not treat this as a real engine specification.

1. Compute theoretical intersection when `R=2, W=2`.
2. Compare against `R=1, W=1`.
3. If B and C are isolated from A, which side can complete requests under those quorums?
4. Why does intersecting quorums not prove linearizability on its own?
5. If a write at A times out after committing, what must the client do?
6. Upon reconnection, which versions and replication lag metrics must be checked?
7. Add a rule "never oversell one ticket": is tuning R/W alone enough to protect transactional invariants?
8. If accepting PENDING on the side lacking quorum, how must API response semantics change?

**Assignment requirement:** structure your answers across consistency, availability, latency, durability, and business safety—do not stop at "CP" or "AP."

## 46. Practice Exercise C — Writing an Architecture Decision Record

A company wants a multi-region system. The UI can read caches, yet operations transferring resource ownership require strong correctness.

Write an Architecture Decision Record covering:

- **Context:** user locations, region count, data requiring sync, read/write workload.
- **Decision:** authoritative source, read/write paths, consistency modes, and partition behavior.
- **Rejected options:** e.g., letting all regions write without conflict protocols.
- **SLOs:** p95/p99, freshness, pending age, and allowed error rates.
- **Safety invariants:** guarantees that must hold despite timeouts/failovers.
- **Retry contract:** business IDs, idempotency, unknown commits.
- **Validation:** tests for concurrency, lag, network isolation, owner failover, and recovery.
- **Rollback:** how to revert to single-region writes or change read preference if SLOs fail.

Then explain why "pick the fastest database" is not a sufficient acceptance criterion.

## 47. Self-Check Questions

1. What gap in CAP-only discussions does PACELC address?
2. What do P, A, C, E, and L stand for?
3. How does C in CAP differ from ACID consistency?
4. Why can you not simply opt out of network partitions?
5. When does the "Else" branch of PACELC apply?
6. What behaviors do PA and PC describe during a partition?
7. What tendencies do EL and EC describe under normal operation?
8. Why should you never apply one immutable PACELC label to an entire database?
9. What does linearizability require when a GET begins after a completed PUT?
10. Are serializability and strict serializability identical to linearizability?
11. How does read-your-writes differ from global linearizability?
12. Does eventual consistency automatically bound staleness below a few seconds?
13. When is bounded staleness more meaningful than generic eventual consistency?
14. Why can a local replica be fast yet stale?
15. Why can reading a distant leader raise p99?
16. What does `R+W>N` show, and what does it fail to prove?
17. How does a majority ACK relate to durability?
18. Can a GSI and its base table have different consistency contracts?
19. Do Redis atomic commands automatically protect read freshness across replicas?
20. Why must search results never be the final authority for reserving the last ticket?
21. During a partition, may you return PENDING instead of HELD?
22. If both regions accept writes, where are conflict resolution and fencing needed?
23. Which data types suit CRDTs, and which invariants do CRDTs fail to protect on their own?
24. How do escrow quotas reduce cross-region coordination?
25. Why must p95/p99, stale-read rate, and version lag be measured together?
26. Does a post-commit timeout prove the write never happened?
27. How can same-user read-after-write be handled with session tokens?
28. Why does catalog availability differ from checkout availability?
29. What parameters must be added to a "fast and fresh" requirement?
30. Why does PACELC not replace security, backups, and RPO/RTO?

## 48. Summary: PACELC Is a Way of Questioning, Not a Labeling Slogan

**CAP** ensures we never ignore the reality that network partitions happen and distributed systems must choose how to respond when availability and strong consistency collide. **PACELC** goes further: even when the network works normally, applications still trade **latency** for the level of consistency required.

The core lesson is **asking per business operation**, rather than stamping one CP/AP label onto the whole system. Identify the authoritative source, invariants, freshness needs, deadlines, p95/p99 SLOs, partition write authority, timeout contracts, and verification tests.

Because catalog, search, analytics, profiles, inventory, and payments carry different risks, they can use different read/write paths. A fast eventual path for discovery works seamlessly when checkout still enforces conditional commits on inventory. A ticket-reservation API cannot promise success in two disconnected regions without a safe rights-allocation protocol.

The decisive question is: **"When forced to choose between waiting longer to be certain, returning fast with potentially stale data, or rejecting without authority, which exact operations may trade off what, for how long, and how do we measure and protect those outcomes?"** Answering that means using PACELC as intended—to design NoSQL systems with sound correctness, operability, and user experience.
