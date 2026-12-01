# Choosing Consistency Levels From Concrete Business Requirements

In a NoSQL application, not every operation needs to see the latest data across every node. A catalog page can tolerate product prices refreshing after a few seconds, yet confirming **the last seat** must never produce two valid reservations. A user who just updated their profile needs to see their new name upon refresh, while a leaderboard can aggregate a minute behind. Meanwhile, a money transfer also requires never losing ledger entries, never transferring twice, and conserving total balances.

Therefore, the design question should not be:

> “Should this NoSQL database turn on strong consistency or eventual consistency?”

The more accurate question is:

> **“For this business operation, which state invariants must always hold, how stale may reads be, who needs to see which writes, and how must the system behave when nodes or networks fail?”**

This lesson presents a method for choosing consistency levels **from business requirements** rather than product names. Examples cover ordering, inventory, profiles, authorization, payments, reporting, and distributed data; hands-on sections use MongoDB and compare DynamoDB, Cassandra, Redis, and search read models.

The goal is to be able to write a **testable consistency contract** for each operation, select invariant-protection mechanisms, and make deliberate trade-offs across **correctness, data freshness, latency, availability, and cost**.

---

## 1. First Define Which Meaning of “Consistency” You Mean

The word *consistency* carries several meanings in database documentation. Without separating them, it is easy to pick the wrong tool.

| Aspect | Question | Example |
| --- | --- | --- |
| **Replica consistency** | Which version do replicas/clients see, and in what order? | A secondary returns an old profile after the primary wrote a new one |
| **Session guarantees** | Does a client see its own writes and avoid reading “backward”? | User edits name, refreshes, and still sees the new name |
| **Snapshot consistency** | Do multiple reads belong to the same logical point in time? | Revenue report and order details align on one point |
| **Transaction isolation** | How can concurrent transactions observe and overwrite each other? | Two admins edit quota simultaneously |
| **ACID Consistency** | Does committed state satisfy business invariants? | Non-negative stock, at most one reservation per seat |
| **Durability** | Do committed writes survive the promised failure classes? | Confirmed orders survive a crash |
| **Read-model convergence** | Do caches/search/analytics catch up with the source? | Search index updates after 5 seconds |

**A read consistency level cannot replace a business write guard.** For example, reading a fresh inventory count followed by two non-atomic writes can still oversell stock.

Conversely, inventory protected by an atomic conditional update can still appear slightly stale on a catalog page reading from a cache.

### 1.1. Two Separate Axes: Valid State vs. Fresh View

Suppose true stock decremented from 2 to 1 via a valid operation.

- A page reads an old replica and displays **2**: the display is *stale*, yet business state at the source remains valid.
- Two unguarded stock decrements drop the value to **-1**, and all replicas converge to `-1`: replicas agree with each other, yet **the business invariant is broken**.

Thus designs must answer independently:

1. **Which state transitions are allowed to commit?**
2. **Which readers must see which state, and when?**

---

## 2. Start From Business Invariants, Not Database Settings

An **invariant** is a condition that must remain true at every committed system boundary.

Examples:

| Domain | Invariant | Scope |
| --- | --- | --- |
| Inventory | `availableStock >= 0` | Single SKU/document if modeled appropriately |
| Seat booking | Each `(tripId, seatId)` has at most one confirmed reservation | Multiple reservations |
| Payments | One `paymentId` is never recorded twice | Multiple requests/retries, ledger |
| Transfers | A transfer's Debit and Credit entries balance | Multiple documents/accounts |
| Quotas | Allocated resources never exceed limit | Single tenant, multiple items |
| Order IDs | `(tenantId, externalOrderId)` never duplicates | Multiple documents |
| Access control | A user whose access was revoked cannot perform sensitive actions | Auth service, caches, multiple requests |
| Order workflow | Cannot transition from `CANCELLED` to `SHIPPED` if disallowed | Order state |
| Reporting | Totals compute over a consistent dataset and cutoff | Multiple collections/read models |

Some rules fit a **unique index** or single-document **atomic update**. Others need **multi-document transactions**, **shared guards/versions**, **reservations**, or workflow coordination.

### 2.1. Distinguishing Hard Invariants from Experience Targets

- **Hard invariant:** “Never confirm two owners for the same seat.”
- **UX SLO:** “After booking succeeds, My Orders shows the order within 1 second.”
- **Derived-data SLO:** “Leaderboards reflect updates within 60 seconds.”
- **Security rule:** “Once permission revocation takes effect, sensitive APIs must never grant access under old permissions.”

All four speak of “right data,” yet require different mechanisms.

Hard invariants must be enforced **at decision/commit time**, not patched later by an async reconciliation job.

### 2.2. Business Rules Can Permit Valid Intermediate States

An order can progress through:

```text
CREATED -> STOCK_RESERVED -> PAYMENT_PENDING
        -> PAID -> CONFIRMED -> FULFILLED
```

Not every step must sit inside one transaction spanning every service. If the app **explicitly defines** `PAYMENT_PENDING` as a valid state and blocks shipping until payment succeeds, invariants still hold via state machines and workflows.

Do not confuse **an in-progress state** with **invalid data**.

---

## 3. Defining Freshness: “How Stale Is Acceptable?”

*Freshness* or *staleness* measures how close observed data is to the authoritative source state.

A vague requirement:

> “Profile info should be fairly fresh.”

A testable requirement:

> “After a profile update returns success, subsequent reads by the same user within the session must see that update or a newer version.”

Another requirement:

> “Under normal operating conditions, 99% of search results reflect catalog changes within 10 seconds.”

In the search example, **10 seconds is a hypothetical product SLO**, not a bound automatically guaranteed by any database.

### 3.1. Freshness Options You Can Choose

| Requirement | Meaning | Candidate Mechanisms |
| --- | --- | --- |
| **Real-time latest reads** | Reads starting after a write completes observe that write, per object/scope contract | Linearizable reads or authoritative source with matching protocol |
| **Read-your-writes** | A client sees its own writes within the session | Session guarantees, causal consistency, sticky/consistent routing |
| **Monotonic reads** | A client that saw version N never sees an older version | Session version tokens, causal/monotonic reads |
| **Causal order** | If B was created based on A, never show B without A in guaranteed scope | Causal consistency, dependency tracking |
| **Consistent snapshot** | Multiple documents/reads align on one logical state | Snapshot reads/transactions or versioned projections |
| **Bounded staleness** | Data lags by at most a contracted time/version bound | Bounded staleness support or routing/lag guards |
| **Eventual visibility** | Tolerates delay and converges when conditions hold | Async replication, cache/search projections |

**Never turn an observed SLO into an official database guarantee if the product does not enforce it.** You may measure “99% of search index updates appear within 10 seconds,” yet that is an **application-pipeline SLO**, not strong consistency from the search engine.

### 3.2. From What Starting Point Is Freshness Measured?

A solid contract specifies:

- Starts from **when the write request arrived** or **when the write committed/ACKed**?
- Measured at **source store**, **replica**, **cache**, or **search index**?
- Applies to **the same user**, **all users**, **the same region**, or **all regions**?
- Holds under **normal operation** or also during **network partitions**?
- If unmet, does the system **return an error, wait, route elsewhere, or serve stale data**?

Without these details, “consistent read” is untestable.

---

## 4. Replica Consistency Models to Know

### 4.1. Eventual Consistency

Replicas may diverge temporarily. Once new writes stop, recovery/sync conditions hold, and reconciliation runs, states converge.

Common pros:

- Serves reads close to users, cutting latency.
- Reduces reliance on one node for many read paths.
- Fits derived or lag-tolerant data.

Limitations:

- Any individual read can be stale.
- Consecutive reads can lose monotonicity when switching replicas.
- Retries, merges, and conflicts still need handling.
- **Convergence does not imply the converged state satisfies business invariants.**

### 4.2. Read-Your-Writes and Monotonic Reads

These two session guarantees often transform user experience without forcing every read system-wide to be linearizable.

Example:

```text
User updates profile.name = "Lan"
       |
       v
API returns success
       |
       v
User refreshes profile
       |
       +--> Must see "Lan" or a newer valid change
```

Route reads back to the written source or pass session tokens / version barriers to wait for a replica to catch up.

**Note:** “T1 reads T1's own write inside a transaction” differs from “the same user's next HTTP request sees the prior write on a different replica.”

### 4.3. Causal Consistency

If B causally depends on A, clients must not observe B without A within the guaranteed scope.

Example:

```text
Create post A
      |
      v
Create comment B referencing A
```

A feed showing a comment without its parent post is jarring. Causal consistency helps here, yet **does not replace unique indexes or comment-authorization checks**.

### 4.4. Linearizability

For a supported object/scope, a write completed before a read begins must be reflected in an order consistent with real time.

```text
Write status=PAID ----- ACK
                            |
                            v
                        Read begins
                        -> PAID or newer version
```

Linearizability gives a clean model for lease/lock operations or sensitive state reads. However, **per-key linearizability does not protect multi-key predicates**.

### 4.5. Snapshot Isolation and Serializability

**Snapshot isolation** lets a transaction read from a consistent snapshot, typically preventing non-repeatable reads and intra-snapshot phantoms from external writes, yet still allowing **write skew**.

**Serializable** requires transaction outcomes to match some valid serial schedule; stronger for set-based invariants. Not every NoSQL store supports serializable transactions across all scopes.

**Serializable** is not **linearizable**; strict serializability adds the real-time precedence constraint on transaction schedules.

---

## 5. Three Trade-Off Axes: Latency, Availability, and Correctness

Choosing consistency means choosing **behavior under load and faults**, not just syntax.

| Choice | What It Improves | Potential Cost |
| --- | --- | --- |
| Reading a nearby replica | Read latency and cost | Staleness; session consistency requires handling |
| Requiring more replica ACKs | Protocol acknowledgment strength | Latency and availability when replicas lag/fail |
| Linearizable reads | Real-time ordered views in supported scope | Higher latency, restricted read sources, lower availability without quorum/leader |
| Snapshot transactions | Consistent multi-document reads at one point | MVCC cost, version retention, conflicts, timeouts |
| Serializable / guards | Blocks invariant-violating schedules | Aborts/retries, contention, throughput limits |
| Async projections | Flexible scaling | Cache/search lag, requires lag monitoring |
| Read repair / anti-entropy | Aids replica convergence | Background I/O, protocol-dependent latency/freshness |

**Never trade away hard-invariant correctness for a few milliseconds of latency without explicitly changing the business contract.**

Conversely, forcing serializable transactions onto every leaderboard query drives up cost for almost zero value.

### 5.1. Choices During a Network Partition

When one region cannot reach the rest of the cluster, the system can:

1. **Reject/defer** operations whose correctness cannot be verified.
2. **Accept as provisional/pending** and resolve once connectivity recovers.
3. **Continue accepting competing writes** and reconcile later by policy.

Seat-booking example:

- You might let customers **submit a hold request** in `PENDING` state.
- You must not return `CONFIRMED` without authoritative proof the seat was uniquely claimed.
- You may return `503` or “unable to confirm right now” if the allocator is unreachable.

Protecting invariants often requires **designing API states and responses** that honestly reflect what the system knows.

### 5.2. CAP Does Not Mean Every System Is Simply “CP” or “AP”

CAP analyzes trade-offs between one form of strong consistency and availability during network partitions under a specific formal model. **CAP's C is not ACID Consistency.**

A single system can:

- Offer strong local transactions.
- Allow eventual cache reads.
- Require quorums/leaders when allocating scarce resources.
- Return provisional results while cross-service steps complete.

Choose **per operation**, rather than pinning one consistency label onto an entire application.

---

## 6. Per-Operation Consistency Contract Template

Before choosing technology, write a short specification for each operation.

| Field | Question |
| --- | --- |
| **Operation** | Who calls it? Read, write, business command, or report? |
| **Source of truth** | Where is authoritative state ultimately decided? |
| **Invariants** | Which states must absolutely never commit? |
| **Atomic boundary** | One document, multiple documents, partition, or multiple services? |
| **Read freshness** | Latest, read-your-writes, snapshot, or lag-tolerant? |
| **Session scope** | Same client, same tenant, all clients, all regions? |
| **Write acknowledgment** | What confirmation/durability level is needed? |
| **Failure behavior** | On leader/quorum/network loss: fail, queue, or accept provisionally? |
| **Retries** | Are operation IDs and idempotency enforced? |
| **SLO / metrics** | Which metrics verify it? |

### 6.1. Example Contract for “Confirm a Seat”

```yaml
operation: confirm-seat
scope: tripId + seatId
invariants:
  - at_most_one_confirmed_reservation_per_seat
  - same_request_id_has_one_logical_result
authoritative_source: reservations_database
required_read: authoritative_validation_at_write
atomic_boundary: unique_seat_claim
acknowledgment: committed_per_selected_durability_policy
on_conflict: reject_or_offer_alternative
on_partition: do_not_return_confirmed_without_authoritative_claim
retry: idempotent_by_order_request_id
verification:
  - concurrent_double_booking_test
  - timeout_after_commit_test
  - failover_recovery_test
```

This is an **illustrative application contract**, not a built-in MongoDB or vendor configuration.

### 6.2. Example Contract for “View Leaderboard”

```yaml
operation: view-leaderboard
invariant: rankings_use_valid_aggregated_events
required_read: eventually_consistent
freshness_slo:
  percentile: 99
  max_lag_seconds: 60
on_projection_lag: show_last_updated_time
retry: read_retry_if_transient
verification:
  - projection_lag_monitor
  - duplicate_event_replay_test
```

Both features need “correct data,” yet their implementation paths and read/write strength **differ dramatically**.

---

## 7. Selection Matrix From Common Use Cases

| Use Case | Requirement at Decision Point | Display Read Requirement | Direction |
| --- | --- | --- | --- |
| Edit profile name | Update right user; block stale overwrites if disallowed | **Read-your-writes** after ACK | Session consistency + optimistic update |
| Browse products | No allocation decision | Short staleness okay | Cache/secondary/eventual + TTL/invalidation |
| Decrement stock | **Non-negative; never reserve twice for one order** | Catalog may be slightly stale | Atomic condition/transaction + operation ID |
| Book unique seat | **No two CONFIRMED for same seat** | Seat map may lag; commit must revalidate | Unique reservation / serializable claim |
| Money transfer | **Balanced ledger; never apply twice** | Balance has its own SLO | Transaction/ledger/idempotency; consistent reads where needed |
| Revoke permissions | **Never grant stale access past effective revocation** | Zero stale tolerance for sensitive actions | Authoritative check / revocation version |
| Post comment | Must link valid resource and hold write permission | May require causal visibility | Authorization at write + causal/session reads |
| Search | Index may lag | Eventual / bounded SLO | Async projection + last-updated / lag monitor |
| Revenue dashboard | Figures from consistent cutoff/ledger | Snapshot or watermarked report | Snapshot read / materialized report |
| Allocate quota | Never exceed limit | Current figure read from right source | Conditional counter/guard/escrow |
| Login session cache | Prevent revoked tokens from unsafe actions | Depends on sensitivity | Short TTL, version gates, source checks |
| Telemetry logs | Never lose critical events beyond RPO | Eventual okay | Durable ingest + batch/stream/replication |
| Like / view counters | Prevent dropped/duplicate events per policy | Eventual okay | CRDT / eventual aggregation / idempotency |

This table is **directional**—it never replaces verifying your application's real invariants.

---

## 8. Scenario 1: User Profiles Requiring Read-Your-Writes

A user edits their name from “Nam” to “Minh”:

```text
POST /profile (name=Minh)
  -> write on primary
  -> 200 OK
GET /profile
  -> read from lagging replica
  -> name=Nam
```

At storage level, the write committed validly. Yet UX broke the expectation **“after saving, I should see my update.”**

### 8.1. Ways to Structure This

- Read immediately after write from the source that confirmed the write.
- Use causal / read-your-writes sessions when supported by the database.
- Return a **version/token** with the write response and only allow reads returning at least that token.
- Temporarily route that user's reads to a trusted source until replicas catch up.
- Use versioned cache invalidation so older events cannot overwrite newer cached values.

### 8.2. Monotonic Reads

Suppose a user saw profile version 9 on their device, and the next request hits a replica still at version 7. The system must not return version 7 if **monotonic reads** are promised.

You can track a token:

```json
{
  "profile": {
    "name": "Minh",
    "version": 9
  },
  "minReadableVersion": 9
}
```

The client sends the token on subsequent reads; the gateway/DB must enforce it via an **actual enforced mechanism**, rather than trusting an advisory header.

### 8.3. Not Everyone Needs Global Linearizability

“The editor sees the new data” is **weaker than** “every client in every region immediately sees every completed write.” Using session read-your-writes saves substantial cost over applying real-time linearizability to all read traffic.

Still, profile updates need **authorization** and **concurrency control** so stale tabs do not clobber newer edits.

---

## 9. Scenario 2: Inventory and Ordering

Suppose stock has exactly one unit left:

```text
Available stock = 1

Client A reads replica: 1
Client B reads replica: 1

A orders 1 unit
B orders 1 unit
```

A classic mistake is **reading first and writing based on what the client read**:

```javascript
const item = db.products.findOne({ _id: "p1" });

if (item.availableStock > 0) {
  db.products.updateOne(
    { _id: "p1" },
    { $set: { availableStock: item.availableStock - 1 } }
  );
}
```

Both clients read `1` and both set `0`, potentially confirming **two orders while decrementing stock once**. Even reading the freshest primary **does not eliminate the race between read and write**.

### 9.1. Move the Condition Into an Atomic Write

```javascript
const result = db.products.updateOne(
  {
    _id: "p1",
    availableStock: { $gte: 1 }
  },
  {
    $inc: { availableStock: -1 }
  }
);

if (result.matchedCount === 0) {
  print("OUT_OF_STOCK_OR_CONFLICT");
}
```

Single-document updates in MongoDB are atomic. The filter `availableStock >= 1` enforces the condition at **write time**, independent of what the UI displayed.

### 9.2. Yet Single-Document Atomicity Alone Is Not a Full Order Flow

Reserving stock and creating an order often touch **two documents**. You must also ensure:

1. Stock was reserved.
2. The order was created for the same logical request.
3. One `orderRequestId` is never processed twice.
4. If order creation fails, stock does not stay stranded forever.
5. Upon cancellation, stock restores exactly once.

Use multi-document transactions within supported scope, reservation documents with unique keys, or state-machine/outbox workflows with compensation.

**Replica consistency** serves display accuracy; **conditional writes / transactions** are the core defense against overselling.

### 9.3. Stock Displays Can Lag While Commits Stay Exact

A UI might display “1 Left” from a lagging cache. When the user clicks Order, the system checks the authoritative source and returns `OUT_OF_STOCK` if gone.

This is a sound design when page SLOs tolerate staleness; there is no need to force the entire catalog page to be linearizable just to stop overselling.

---

## 10. Scenario 3: Booking a Unique Seat

Rule:

> Each seat on a trip can have at most one `CONFIRMED` reservation.

Querying “is the seat free?” followed by inserting is **insufficient** when two clients race. The clean fix is making uniqueness an enforced database constraint.

MongoDB example:

```javascript
db.reservations.createIndex(
  { tripId: 1, seatId: 1 },
  {
    unique: true,
    partialFilterExpression: {
      status: "CONFIRMED"
    }
  }
);
```

When two transactions try to confirm the same seat simultaneously, the unique index allows at most one matching document.

### 10.1. When `HELD` States and Expiration Are Needed

An app may model:

```text
AVAILABLE -> HELD -> CONFIRMED
                 |
                 v
              EXPIRED
```

Decide explicitly:

- Does `HELD` block other users from claiming the seat?
- Which **authoritative clock** governs hold expiration?
- Can two different holds exist on the same seat?
- Can a late payment after hold expiry still confirm?
- Does retrying the same `requestId` return the existing reservation?

A unique partial index covering only `CONFIRMED` **does not automatically enforce** “at most one active `HELD`” if that is also required.

### 10.2. When Quorum Is Lost

If the seat allocator cannot be reached, the API can:

- Return `PENDING` and check again later.
- Reject confirmation.
- Hand off to another region holding valid allocation rights if supported by protocol.

Never return `CONFIRMED` just because a local cache thought the seat was free.

---

## 11. Scenario 4: Payments and Ledgers

In financial flows, consistency encompasses **transaction validity, logical payment uniqueness, and durability**, not just read freshness.

A transfer from A to B must preserve:

\[
A_{\mathrm{after}} + B_{\mathrm{after}}
=
A_{\mathrm{before}} + B_{\mathrm{before}}
\]

and in double-entry bookkeeping, total Debits equal total Credits for every posted entry.

### 11.1. Why `w:"majority"` Is Not Enough

If an app sends only:

```text
UPDATE wallet A: balance -= 100
```

and forgets to credit B, majority replication simply **replicates a broken state**. Replica acknowledgment levels cannot supply missing business steps.

### 11.2. Guarantees Typically Required

- Transactions or ledger protocols ensuring required legs **commit together**.
- Pre-write balance / credit-limit checks.
- Unique `paymentId` or `transferId` blocking duplicate retries.
- Clear audit records for reconciliation.
- Write concerns / durability matching RPO.
- Snapshot reads or watermarked accounting projections for consistent reports.
- Procedures to resolve **unknown** commit outcomes after timeouts.

Never assume bulk writes or `updateMany` behave as all-or-nothing transactions; multi-document writes **do not create group atomicity automatically**.

### 11.3. Never Blindly Retry Non-Idempotent Increments/Decrements

A timed-out `$inc:{balance:-100}` may already have applied. Re-sending the same logical transfer without checking deducts twice.

The fix is **an operation ID protected alongside the write effect**, not just a client retry counter.

### 11.4. Balance Reads Need Contracts Too

Products often distinguish pending balance, available balance, and settled balance—each with distinct semantics.

Contracts may specify:

- After payment confirmation, users reading their own account see that transaction and matching version.
- End-of-day reports compute from **a settled ledger cutoff**.
- Analytics projections may lag, yet must never serve as decision inputs for new transactions.

---

## 12. Scenario 5: Revoking Permissions and Security Data

When an account is suspended or admin rights are revoked, stale data becomes a **security vulnerability**, no longer just a UX quirk.

Example:

```text
T0: User holds ADMIN role; cache A caches ADMIN
T1: Another admin revokes the role at source
T2: Cache A has not received event yet, still holds ADMIN
T3: User calls DELETE /sensitive-resource
```

If the API at T3 trusts stale cache without policy checks, an unauthorized action succeeds after revocation.

### 12.1. Choose by Enforcement Requirement

State clearly:

> “Once permission revocation returns success, subsequent sensitive authorization decisions must never be granted using revoked permissions.”

From that you can choose:

- Authoritative state checks at **the source of truth** for sensitive operations.
- Embedding **authorization version/epoch** in tokens/sessions and checking current version.
- Suppression lists or revocation markers that read paths cannot bypass.
- Short cache TTLs with quantified risk; if **instant revocation** is required, short TTLs **alone are insufficient**.
- Blocking or failing closed when permissions cannot be verified with required certainty.

### 12.2. Do Not Apply One Policy to Every Endpoint

Public post listings and account-deletion endpoints carry different risks. Weak consistency can fit a public feed, yet never fits **authorization decisions**.

Put strictness where **wrong actions are unacceptable**, not solely where data is displayed.

---

## 13. Scenario 6: Search Indexes and Analytics

A search index is typically a **derived read model**, updated from the transactional source via change streams, events, or batch pipelines.

```text
Canonical database
        |
        v
  Outbox / CDC
        |
        v
  Event consumer
        |
        +--> Search index
        +--> Recommendation feed
        +--> Analytics warehouse
```

Search index data can **lag behind the source**. That is acceptable for product browsing if paired with SLOs and lag monitoring.

### 13.1. A Clear Eventual Contract

Example:

> “99% of product title updates appear in search results within 10 seconds after the source update transaction commits; if the search pipeline stalls, alert within 2 minutes.”

These thresholds are **illustrative product-team targets**—not built-in guarantees from any specific search engine.

### 13.2. When Search Must Not Decide Business Actions

Search may show an out-of-stock item due to lag. When a user places an order, the write path must still verify stock at the authoritative source.

Similarly, search might list a document whose permissions were revoked. If unauthorized display is forbidden, enforce a **gate/suppression check** against trusted state rather than waiting passively for eventual reindexing.

### 13.3. Reporting Snapshots vs. Eventual Indexes

A revenue dashboard for `00:00` can use a snapshot transaction or a projection carrying a **watermark** showing through which events it has processed.

If Chart A includes up to `00:00` and Table B includes up to `00:03`, they can contradict each other even when neither has bugs. Align on a shared **cutoff / version / watermark** when reconciling.

---

## 14. Scenario 7: Social Feeds, Comments, and Causal Order

A user creates post A and then posts comment B referencing A.

A multi-replica system can expose B before A if read models sync out of order, leaving the UI displaying orphaned comments.

Consider:

- Causal consistency within supported session/scope boundaries.
- Partitioning events by post key to preserve ordering.
- Projections withholding B until A is ready.
- Marking comments `PENDING` if the parent resource is not yet visible.

Still, “is this user allowed to comment?” requires **write-path authorization**. Causal order does not enforce access control.

### 14.1. Monotonic Reads for Feeds

A user saw post version 5; the next request hits a replica at version 3 and the title “reverts” to older text. For stable UX, use session monotonic reads or version gates.

Per-session monotonicity **does not require every user everywhere to see version 5 immediately**.

---

## 15. Scenario 8: Quotas and Distributed Counters

Suppose a tenant has a quota of **100 resources**, with 99 currently used.

Two regions both read `used=99` and each allocates one more resource. If both regions decide independently and merge afterward, total usage hits 101.

### 15.1. Why Are CRDT Counters Insufficient?

A CRDT counter ensures increments merge without loss, so replicas converge to 101. Yet **101 still breaches the quota**.

**Convergence does not protect hard bounds.**

### 15.2. Options

- Use an **atomic conditional counter** at a shared source.
- Allocate quotas via **escrow allocation**: Region A holds 40 tokens, Region B holds 60, each issuing only within its local budget.
- Use a single allocator service.
- Accept allocations as `PENDING` when the quota authority is unreachable.
- If brief overages are allowed by business rules, **state that explicitly as permitted behavior** rather than calling it a hard invariant.

### 15.3. Multi-Region and Geography

For global users, local reads cut latency, while resource-allocating writes may need to reach the quota-owning region/leader or draw from safely pre-allocated budgets.

No “strong read everywhere” setting solves this if **multiple regions still grant writes unconditionally**.

---

## 16. Quorums: A Tool, Not a Magic Formula

In a simple quorum model, let:

- \(N\): replica count.
- \(W\): replicas required to acknowledge writes.
- \(R\): replicas participating in reads.

If:

\[
R + W > N
\]

then the two sets intersect **under a fixed-membership model**.

Example:

\[
N=3,\quad R=2,\quad W=2 \Rightarrow 4>3
\]

Yet set intersection alone does not guarantee:

- Reads always return the **real-time latest version**.
- Writes are durably fsynced across the fault model.
- Zero bugs from clock/version conflicts.
- Zero rollbacks on failover.
- Multi-document invariants hold.
- APIs stay available during partitions.

### 16.1. Missing Assumptions

Check:

1. Membership stability and replica-set changes.
2. Leader/commit protocols and log ordering.
3. Sloppy quorums / hinted handoffs, if any.
4. Conflict resolution and timestamps/sequences.
5. Whether replicas persist durably before ACKing.
6. Read repair or stale-value handling.
7. Concurrent writes on the same key vs. multiple keys.
8. Single-key reads vs. multi-key transactions.

**`R+W>N` is a set-intersection condition**, not proof the entire system is linearizable.

### 16.2. Quorum Costs

Requiring more replicas raises latency and lowers completion rate during node/network faults. For critical workflows, that trade-off pays off; for leaderboards, it rarely does.

---

## 17. Separate Durability and Freshness When Choosing Consistency

A store offers write acknowledgments at multiple tiers. **An ACK does not always mean data is fsynced on every replica**; that depends on engine, journal/WAL, write concern, and hardware config.

### 17.1. Three Distinct Goals Example

| Requirement | Relevant Mechanism |
| --- | --- |
| “Never lose a paid order if one node crashes” | Durability, replication, write concern, failover protocol |
| “User who just placed an order sees it immediately” | Read-your-writes, read routing, session guarantees |
| “Never create two orders with the same `externalOrderId`” | Unique keys, idempotency, transactions / conditional writes |

All three must be verified independently.

### 17.2. RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss on failure.
- **RTO (Recovery Time Objective):** target time to restore service.
- **Freshness SLO:** data currency while serving reads.

Having RPO = 0 for committed transactions under chosen settings **does not prevent stale replica reads**. Conversely, reading fresh RAM data does not prove crash durability.

### 17.3. Defining the ACK Reference Time

When measuring freshness, agree on the origin timestamp: **when the application received commit/ACK**, not when an input first entered an upstream queue. Long upstream queues age data before the database even sees it.

---

## 18. MongoDB Hands-On: One Write, Two Purposes

Use `mongosh` with test database `nosql_consistency_choice_lab`.

> **Warning:** the seed script drops the `products` collection in the practice database. Never run against data you need to keep.

```javascript
const lab = db.getSiblingDB("nosql_consistency_choice_lab");

lab.products.drop();

lab.products.insertOne({
  _id: "sku-bike-01",
  tenantId: "tenant-a",
  availableStock: 1,
  version: 1
});
```

### 18.1. Raising Write Concern Alone Does Not Protect Stock

```javascript
const first = lab.products.updateOne(
  { _id: "sku-bike-01" },
  { $inc: { availableStock: -1 } },
  { writeConcern: { w: "majority" } }
);

const second = lab.products.updateOne(
  { _id: "sku-bike-01" },
  { $inc: { availableStock: -1 } },
  { writeConcern: { w: "majority" } }
);

printjson(lab.products.findOne({ _id: "sku-bike-01" }));
// In an eligible environment: availableStock = -1.
```

Both updates execute validly and are **majority-acknowledged**, yet the invariant `availableStock >= 0` is broken.

### 18.2. Reset and Use an Atomic Conditional Update

```javascript
lab.products.updateOne(
  { _id: "sku-bike-01" },
  {
    $set: {
      availableStock: 1,
      version: 1
    }
  }
);

function reserveOne(productId) {
  return lab.products.updateOne(
    {
      _id: productId,
      tenantId: "tenant-a",
      availableStock: { $gte: 1 }
    },
    {
      $inc: {
        availableStock: -1,
        version: 1
      }
    },
    {
      writeConcern: { w: "majority" }
    }
  );
}

const a = reserveOne("sku-bike-01");
const b = reserveOne("sku-bike-01");

printjson({
  aMatched: a.matchedCount,
  bMatched: b.matchedCount,
  final: lab.products.findOne({ _id: "sku-bike-01" })
});
```

In this sequential example, the first call matches and drops stock to 0, while the second matches nothing. Even when both run concurrently on the same document, conditional update atomicity protects the guard.

**Two layers explained:**

- Filter `availableStock: {$gte:1}` enforces **the invariant**.
- Majority write concern specifies **replica acknowledgment level**.

You cannot drop either and expect the other to do both jobs.

### 18.3. Stable IDs Are Needed per Reservation

Retrying `reserveOne` after a timeout **is unsafe** if the first request may have applied. Production code must tie stock reservation to an `orderRequestId` or unique reservation record under a consistent protocol.

Each logical order must yield one final outcome even across multiple client retries.

---

## 19. MongoDB: Read Concern, Write Concern, Read Preference

Commonly used settings:

| Setting | General Purpose | What It Does Not Replace |
| --- | --- | --- |
| `writeConcern: {w:1}` | Requests primary acknowledgment | Majority durability or business invariants |
| `writeConcern: {w:"majority"}` | Majority acknowledgment | Every secondary matching immediately |
| `readConcern: "local"` | Reads node-local state | Majority-committed guarantee |
| `readConcern: "majority"` | Reads majority-committed state | Freezing one snapshot across statements outside transactions |
| `readConcern: "snapshot"` | Reads a consistent snapshot in supported scope | Default serializable transactions |
| `readConcern: "linearizable"` | Linearizable reads under supported conditions | Multi-document atomic transactions |
| `readPreference: "secondary"` | Allows serving reads from secondaries | Always reading the latest data |

In MongoDB, **write concern**, **read concern**, **read preference**, and **transaction isolation** are related tools that never substitute for one another.

### 19.1. Reading From a Secondary

A secondary may lag behind the primary. Reading a secondary under allowed modes can return stale values even after the primary acknowledged the write.

```text
Primary: status=PAID
Secondary: status=PENDING (lagging)
```

If the application requires read-your-writes, use matching sessions, routing, or causal guarantees. **Do not write tests expecting secondaries to always be stale**: in fast environments they may catch up right away.

### 19.2. Read Concern Majority Does Not Create a Multi-Query Snapshot

```javascript
const one = lab.products.findOne({ _id: "sku-bike-01" });

// Another writer may commit in between.

const two = lab.products.findOne({ _id: "sku-bike-01" });
```

Two independent reads, even both majority-committed, **can observe two different commit points**. To read multiple documents at one logical point, use **snapshot transactions or supported read-timestamp mechanisms**.

### 19.3. Causal Sessions and Read-Your-Writes

A client can combine a causal session with majority read concern and majority write concern under MongoDB's supported conditions to obtain causal guarantees.

```javascript
const conn = db.getMongo();
const session = conn.startSession({
  causalConsistency: true
});

const sdb = session.getDatabase("nosql_consistency_choice_lab");

sdb.profiles.updateOne(
  { _id: "user-01" },
  { $set: { displayName: "Lan" } },
  {
    upsert: true,
    writeConcern: { w: "majority" }
  }
);

const profile = sdb.profiles.findOne(
  { _id: "user-01" },
  { readConcern: { level: "majority" } }
);

printjson(profile);
session.endSession();
```

This illustrates **session context**; exact behavior and guarantees depend on API, driver, version, and topology. Production code must ensure all related operations share **the same causal session** with matching read/write concerns.

Never fake “causal consistency” with a client-side boolean flag.

---

## 20. MongoDB: Protecting Uniqueness With Unique Indexes

A seat-booking system can create:

```javascript
db.reservations.createIndex(
  {
    tripId: 1,
    seatId: 1
  },
  {
    unique: true,
    partialFilterExpression: {
      status: "CONFIRMED"
    }
  }
);
```

This directly enforces **no two `CONFIRMED` reservations** share the same `(tripId, seatId)`.

What it **does not do**:

- Verify the user is authorized to book.
- Verify the seat exists or the trip is active.
- Expire stale `HELD` reservations unless separately modeled.
- Prevent duplicate payment charges.
- Make the whole order–inventory–payment workflow atomic across services.

Yet for the invariant **unique confirmed seat**, a unique index is a prime example of **picking a mechanism from the requirement**, rather than cranking up consistency on every read.

---

## 21. DynamoDB: Choosing the Right Scoped API

DynamoDB provides multiple read/write modes with distinct guarantees:

- **Eventually consistent reads** fit many lag-tolerant read flows.
- **Strongly consistent reads** can be requested on eligible resources/APIs; never assume secondary indexes or multi-region copies share identical semantics.
- **Conditional writes** enforce item preconditions atomically with the write.
- **`TransactWriteItems` / `TransactGetItems`** offer transactional semantics within service limits.
- **`BatchWriteItem`** optimizes bulk writes—**not an atomic all-or-nothing batch transaction**.
- **Global Tables** have replication/conflict modes governed by configuration; check exact mode and regions.

### 21.1. Conditional Quantity Update Example

Update only while stock remains:

```text
UpdateItem
Key: productId = "p1"
UpdateExpression: SET available = available - :one
ConditionExpression: available >= :one
```

A conditional update enforces **the write-time condition** far better than reading first and writing unconditionally. When the condition fails, return an appropriate `OUT_OF_STOCK` or `CONFLICT`.

### 21.2. When to Use Transactions

When creating an order and reserving stock across **two items** must commit/abort together, use the transactional API within supported limits. Never assume `BatchWriteItem` is batch-atomic.

### 21.3. Strong Reads Alone Do Not Stop Races

Two clients can both **strongly read** `stock=1` before either writes. If both issue unconditional writes afterward, they still race.

Freshness of **the prior read** never replaces atomicity of **the write condition**.

---

## 22. Cassandra: Consistency Levels and LWT Are Two Distinct Layers

In Cassandra, consistency levels like `ONE`, `QUORUM`, and `ALL` govern **replica participation per read/write** under product rules.

They tune latency, availability, and fault behavior, without creating multi-partition serializable transactions.

### 22.1. Regular Operations vs. Conditional Operations

```sql
-- Conceptual CQL: ordinary update.
UPDATE inventory
SET available = 0
WHERE product_id = 'p1';
```

When inventory conditions matter, never implement them via client read–check followed by an ordinary write. Use **Lightweight Transactions (LWT)**, scoped conditions, or proper partition/ownership modeling.

```sql
-- Illustrative conditional update against expected value.
UPDATE inventory
SET available = 0
WHERE product_id = 'p1'
IF available = 1;
```

This ties transitioning 1 to 0 to current state per LWT semantics; arbitrary quantities still need proper state modeling and retries.

**QUORUM does not replace `IF`/LWT** when business rules demand a write-time precondition.

### 22.2. Do Not Equate `BATCH` With SQL Transactions

CQL batches carry specific semantics for grouping mutations, without automatically providing serializable transactions across arbitrary partitions. Inspect logged vs. unlogged batches, partition layout, and supported conditions.

---

## 23. Redis: Fast and Command-Atomic Does Not Make Every Invariant Valid

Redis is widely used for caches, sessions, counters, and lightweight coordination.

Example:

```redis
DECR stock:p1
```

`DECR` executes atomically on the key, yet if stock was 0, the result becomes **-1**. An atomic command **does not automatically enforce business rules**.

### 23.1. Conditions and Optimistic Concurrency

Redis supports `WATCH`, `MULTI/EXEC`, or Lua scripts to check and mutate with required semantics.

```redis
WATCH stock:p1
GET stock:p1
MULTI
DECR stock:p1
EXEC
```

This is an **illustrative skeleton**—it omits checking stock `> 0` and handling rejected `EXEC` when the key changed. Production code must verify values, types, retries, and idempotency.

### 23.2. Replicas and Durability

Redis replicas can lag. Waiting for replica ACKs, AOF/RDB persistence, and read/write options **do not turn every command into a durable distributed transaction**.

If Redis is a rebuildable cache, eventual visibility fits well. If Redis is the source of truth for quotas or revocation tokens, define a tighter contract and evaluate failure modes carefully.

---

## 24. One Product Often Needs Multiple Consistency Levels

Never apply a single configuration blindly across the entire system.

Car-rental application example:

```text
Nearby cars listing:
  cache/search read (may lag a few seconds)

Car detail view:
  sufficiently fresh state read per requirement

Hold car for 10 minutes:
  unique reservation / conditional availability

Payment:
  idempotent transaction / ledger

My bookings:
  read-your-writes after commit

Rental statistics dashboard:
  eventual projection per SLO

Suspend violating account:
  authoritative authorization check
```

Read paths can use varied read models while **commit points** stay guarded in authoritative databases.

### 24.1. Identifying Where Strength Is Mandatory

Ask:

- If a decision relies on stale data, **is the damage reversible**?
- Is a **scarce resource** being allocated?
- Is there a **uniqueness** or financial invariant?
- Is **instant permission revocation** required?
- Is the data only for **display/analytics**, or a commit input?
- Can the API return `PENDING` or `CONFLICT` when uncertain?

Wherever wrong decisions **cannot be tolerated**, protect the write path strongly and read authoritative state.

### 24.2. Identifying Where Eventual Is Acceptable

Ask:

- Does display lag violate a product commitment?
- Can clients see a “last updated” timestamp?
- Does the writer need read-your-writes?
- If projection lag breaches SLO, should the system error, fall back, or continue serving stale?
- After access changes, could a stale read model leak restricted data?

Eventual consistency **is not ignoring correctness**; it is a contract accepting bounded/unbounded lag under well-defined conditions.

---

## 25. Building Selection Rules With a Decision Tree

```mermaid
flowchart TD
    A[Start from one operation] --> B{Hard invariant on write?}
    B -->|Yes| C{Invariant inside one document?}
    C -->|Yes| D[Atomic conditional update or unique constraint]
    C -->|No| E[Appropriate transaction, guard, reservation, or saga]
    B -->|No| F[Define required read freshness]
    D --> G[Define durability and retries]
    E --> G
    G --> H[Define post-commit reads]
    F --> H
    H --> I{Must clients see new writes immediately?}
    I -->|Same session| J[Read-your-writes / causal / version routing]
    I -->|All clients in real time| K[Linearizable/strong reads in supported scope]
    I -->|No| L[Eventual or bounded SLO]
    J --> M[Measure latency, availability, lag, correctness]
    K --> M
    L --> M
```

This decision tree is directional. It **does not assume transactions are the only solution for multi-document invariants**; guards or reservations often shrink invariants to a smaller boundary, and intermediate-state workflows often beat long-held transactions.

### 25.1. Standard Question Sequence

1. **What operation?** Read, write, or business decision?
2. **What invariant?** Write it as a testable condition.
3. **Invariant scope?** Single record or multiple records/systems?
4. **Allowed outcomes?** `CONFIRMED`, `PENDING`, `CONFLICT`?
5. **How fresh must reads be?** Linearizable, RYW, causal, snapshot, or eventual?
6. **RPO/RTO and durability?** After ACK, which crash classes are survived?
7. **On partition?** Reject, wait, or handle provisionally?
8. **Which database primitives enforce it?** Unique, conditional, transaction, quorum, session?
9. **Are retries safe?** Operation IDs, versions, unknown outcomes?
10. **How to measure/test?** Concurrent conflicts, stale reads, failovers, replays?

---

## 26. Defining SLOs and Verifying Empirically

Any consistency choice must be **measured and tested** under load and faults, not just drawn on slides.

### 26.1. Two Metric Groups to Keep Separate

| Group | Metric | Meaning |
| --- | --- | --- |
| **Freshness** | Replication lag | How far behind a replica is |
| **Freshness** | Stale read rate | Share of reads violating contract |
| **Session** | Read-your-writes violations | Clients missing their own ACKed writes |
| **Session** | Monotonic read violations | Clients seeing backward versions |
| **Projection** | Event backlog / watermark | How far search/analytics caught up |
| **Write** | Commit acknowledgment latency | Cost of the write concern |
| **Durability** | Recovered acknowledged writes | Do ACKed writes survive fault tests? |
| **Business** | Negative stock count | Did inventory ever go negative? |
| **Business** | Duplicate confirmed seats | Was any seat issued twice? |
| **Business** | Ledger discrepancies | Did the ledger drift out of balance? |
| **Concurrency** | Write conflict/abort rate | Contention protecting invariants |
| **Retry** | Duplicate logical operations | Was any request applied multiple times? |

A dashboard showing `replication lag = 0` does not prove business invariants hold. Conversely, zero negative stock does not prove session read-your-writes works.

### 26.2. Freshness Test Example

Suppose the profile contract requires read-your-writes:

```text
1. Client sends update with operationId and version N.
2. Wait for write confirmation response.
3. In the same session, execute a read right after ACK.
4. Record the version returned by the read.
5. Fail the test if version < N or required conditions fail.
6. Repeat while routing across replicas and during failovers.
```

Log enough context to separate **uncommitted writes** from **stale reads**.

### 26.3. Invariant Concurrency Test Example

Suppose only one seat `S12` exists:

```text
1. Seed S12 as AVAILABLE.
2. Launch 100 requests with distinct orderRequestIds trying to CONFIRM S12.
3. Synchronize start with a barrier.
4. Collect each request's outcome.
5. Verify exactly one CONFIRMED reservation exists.
6. Retry selected requests after simulated timeouts.
7. Verify zero duplicate reservations after replays/failovers.
```

Verify **final state at the authoritative source** and per-operation results, not just HTTP 200 counts.

### 26.4. Distributed Fault Testing

Controlled injections can simulate:

- Replica lag via network delay.
- A node isolated from quorum.
- Failover between a write and a read.
- Client timeout after commit.
- Late or out-of-order event consumers.
- Long-running snapshots amid active writers.
- Two regions allocating from the same quota.
- Permission caches missing revocation events.

Run in **isolated test environments**—never inject deliberate outages into production.

### 26.5. Never Fill In “Benchmark” Numbers Without Measuring

A test report template:

| Option | Read p95 | Write p95 | Stale Read Rate | Invariant Violations | Failure Behavior |
| --- | --- | --- | --- | --- | --- |
| Secondary eventual | Measure | Measure | Measure | Measure | Measure |
| Primary/strong route | Measure | Measure | Measure | Measure | Measure |
| Guard + eventual reads | Measure | Measure | Measure | Measure | Measure |
| Transaction + snapshot read | Measure | Measure | Measure | Measure | Measure |

Never fabricate numbers for those rows. Decisions must rest on **measurements under representative load and operating conditions**.

---

## 27. Common Mistakes When Choosing Consistency Levels

### 27.1. Picking “Strong” Without Knowing What Needs Protection

All queries hit the primary, yet the app still oversells because it uses non-atomic read–check–write. Identify the invariant and move the guard onto the write path.

### 27.2. Picking “Eventual” System-Wide for Low Latency

Fine for likes or leaderboards; dangerous for seat allocation, payments, or permission revocation. Decide per operation.

### 27.3. Treating Quorums as Serializable Transactions

Quorums govern protocol-level read/write acknowledgments. They do not detect multi-document write skew or balance ledgers.

### 27.4. Using Snapshots Instead of Unique Constraints

Two transactions can both read “no seat S12 exists” and insert two reservations with different IDs. Without conflict/predicate guards, invariants break. Use uniqueness or serializable reservations.

### 27.5. Using Atomic `$inc` Without Idempotency

Stock decrements can safely serialize concurrent writers yet still double-decrement when **one request retries** after a timeout. Protect both concerns separately.

### 27.6. Assuming `writeConcern: "majority"` Means Every Secondary Is Immediately Fresh

Majority ACK does not mean all replicas synced simultaneously; read preferences still determine what reads observe.

### 27.7. Treating `readConcern: "majority"` as One Snapshot Across Queries

Two queries outside a transaction at different times can observe two different commits. Multi-document reports need snapshots or watermarks when consistency is required.

### 27.8. Omitting Network-Partition Behavior

If an API returns `CONFIRMED` when it cannot safely claim a seat, users get double-booked. Support `PENDING` or explicit unconfirmed rejections.

### 27.9. Confusing “Seeing Fresh Data” With “Durable Data”

Visibility, durability, replica ACKs, and backups are separate layers. Set explicit SLOs for RPO/RTO and freshness.

### 27.10. Treating Search Indexes as Inventory Authority

Search can lag or miss events. Business commit points must check the authoritative source with proper preconditions.

### 27.11. Letting Permission Caches Stay Stale Like Image Caches

Security data carries very different failure costs. Sensitive actions require revocation gates and contracted permission checks.

### 27.12. Wrapping Everything in One Giant Transaction to “Make It Safe”

Long transactions raise MVCC overhead, conflicts, and timeouts, and cannot span external APIs. Use sagas, reservations, or outboxes where appropriate.

### 27.13. Monitoring Only Replication Lag Without Monitoring Invariants

Replicas can converge cleanly onto an invalid state. Also track business violations like negative stock or duplicate reservations.

### 27.14. Ignoring Client Sessions in UX Verification

A user edits their name and refreshes to see the old name even though replicas will eventually converge. That is a read-your-writes bug even if event sourcing/replication works as designed.

### 27.15. Never Testing Retries After Timeouts

An operation may commit before its response drops. Retrying with a new ID creates duplicate orders or charges. Enforce idempotency and reconciliation.

---

## 28. Practice Exercises

### Exercise 1: Classifying Requirements

A user updates their avatar and must see the new image on their next read, whereas other users can tolerate seeing the old image for a few seconds.

**Question:** Which guarantees should be prioritized?

**Hint:** Read-your-writes / session consistency for the editor; eventual visibility with an SLO for others.

### Exercise 2: Confirming Seats

Two clients both perform strong reads seeing seat S12 available, then both insert reservations with different IDs.

**Question:** Why were strong reads insufficient?

**Hint:** A race exists between read and write. Use unique/conditional reservations or sufficiently strong transaction isolation.

### Exercise 3: Negative Stock Yet Synced Replicas

Every replica displays `stock=-1` after two unguarded decrements.

**Question:** Which layer primarily failed?

**Hint:** Business invariants / ACID Consistency on the write path—not replication lag.

### Exercise 4: Profile Read from Secondary

After updating a profile on the primary, a subsequent read returns an older version.

**Question:** Which factors should be inspected?

**Hint:** Read preference, replication lag, session guarantees, causal consistency, or version-based routing.

### Exercise 5: Majority and Quorums

With `N=3, R=2, W=2`, can we declare the whole system linearizable?

**Hint:** No. You also need guarantees on ordering, membership, durability, conflicts, failovers, and key/transaction scope.

### Exercise 6: Revenue Dashboard

Accounts `A=60, B=40`; a transfer moves 10 so `A=50, B=50`. A dashboard reads A before and B after, computing 110.

**Question:** Which mechanism is needed?

**Hint:** Consistent snapshots or watermarked projections at one point—not merely per-read “majority.”

### Exercise 7: Multi-Region Quota

Two regions both see `used=99` out of quota 100 and each allocates one more unit.

**Question:** Is a convergent CRDT counter enough?

**Hint:** No. Use token/escrow allocation, a single quota authority, or conditional writes enforcing the hard limit.

### Exercise 8: Revoked Permissions

A user loses ADMIN rights, yet a cache holds the old role for 20 seconds.

**Question:** Can this staleness be treated the same as a like counter?

**Hint:** No if sensitive APIs still authorize with it. Use revocation gates / authoritative validation.

### Exercise 9: Money Transfer

Strong write concern is enabled, yet the transaction debits A and forgets to credit B.

**Question:** Does write concern rescue the invariant?

**Hint:** No. Replicas durably persist buggy logic. Complete transaction/ledger logic is needed.

### Exercise 10: Delayed Search Updates

Search index lags 5 seconds, while checkout always verifies stock at the source before confirming.

**Question:** Must search be forced linearizable to prevent overselling?

**Hint:** No. Protect invariants on the write path; search freshness carries its own SLO.

### Exercise 11: Causal Consistency

A comment appears in a feed before the post it references.

**Question:** Which guarantee helps?

**Hint:** Causal ordering or dependency-aware projections, alongside comment write authorization.

### Exercise 12: Retry After Timeout

A client calls the order API, times out after the server committed, and resends with a new ID.

**Question:** What can go wrong?

**Hint:** Creating two logical orders. Use a stable `orderRequestId`, unique constraints/idempotency, and reconciliation.

### Exercise 13: Snapshot Transactions

Two doctors are on call. Each transaction reads a snapshot showing both on call and takes one off call.

**Question:** Does snapshot isolation automatically keep one doctor on call?

**Hint:** No. Write skew can happen. Use a shared guard, serializability, or remodeled data.

### Exercise 14: Behavior Under Partition

One region cannot reach the unique seat-allocation service.

**Question:** What can the API return without lying?

**Hint:** `PENDING`, rejection, or routing to a valid owner if protocol permits. Never return `CONFIRMED` from a local cache.

### Exercise 15: Choosing Across Three Paths

A system has: a leaderboard, a “My Orders” screen, and a payment API.

**Question:** Should all three share one consistency level?

**Hint:** Leaderboards can be eventual; “My Orders” needs read-your-writes; payments need atomicity/invariants, durability, and idempotency.

### Exercise 16: Write Your Own Contract

Pick a workflow (room booking, inventory management, or API quota allocation). Write out:

1. Hard invariants.
2. Source of truth.
3. Atomic boundary.
4. Freshness for each read type.
5. Behavior when quorum is lost.
6. Retries / idempotency.
7. Two concurrency/failover tests.

**Hint:** Never use the word “strong” alone; tie every requirement to a verifiable behavior.

---

## 29. Pre-Selection Consistency Checklist

Before shipping a NoSQL feature to production, answer:

1. **What operation is it?** A read, write, reporting job, or multi-service workflow?
2. **Which invariants must never break?**
3. **Which states may be `PENDING` or `STALE`?**
4. **Where is the source of truth, and who can commit?**
5. **Do unique/conditional constraints suffice for one record?**
6. **If multi-document, do you need transactions, guards, reservations, serializability, or sagas?**
7. **Are write skew or lost updates possible?**
8. **Do reads need latest, read-your-writes, monotonic, causal, snapshot, or eventual?**
9. **From which commit/ACK point is the freshness SLO measured?**
10. **Which clients, tenants, or regions does the requirement cover?**
11. **When replicas lag, is there a fallback path or version gate?**
12. **What are the write concern, durability, RPO, and RTO?**
13. **During partitions, which actions fail closed or return `PENDING`?**
14. **Are caches, search, or analytics outside transaction scope?**
15. **Which operation ID handles retries and unknown commit outcomes?**
16. **Are stale reads and business invariant violations monitored separately?**
17. **Do tests force two writers to contend at the same point?**
18. **Do p95/p99 latency, availability, and throughput fit SLOs?**

### Summary Decision Table

| Question | Primary Solution Focus |
| --- | --- |
| “I must never oversell quantity” | **Atomic condition / transaction / invariant** on write |
| “I just edited it and must see my new value” | **Read-your-writes / session guarantee** |
| “Every read after ACK must see the latest write” | **Linearizable / strong read** in supported scope |
| “Multi-table reports must match one point in time” | **Snapshots or watermarks** |
| “Search can lag a few seconds” | **Eventual projection + freshness SLO** |
| “Never lose confirmed transactions” | **Durability / write concern / replication + recovery tests** |
| “Never double-charge on retry” | **Idempotency key + ledger / transaction** |
| “Permission revocation must apply immediately” | **Authoritative authorization / revocation gate** |

**Conclusion:** Choosing consistency for NoSQL does not start with `ONE`, `QUORUM`, `majority`, or `linearizable`. It starts with **which business outcomes are allowed and forbidden**, followed by **who needs how fresh a view and what happens during failures**. Only then do you pick the right blend of **atomic conditional writes, unique indexes, transactions/isolation, session guarantees, snapshots, read/write concerns, replication, and eventual read models**. Good design does not force the heaviest setting everywhere; it puts **strong enough guarantees at critical decision points**, while using looser paths where lag is acceptable—backed by clear contracts, metrics, and concurrency tests.
