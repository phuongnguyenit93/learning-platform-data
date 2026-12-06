# Consistency and Availability Trade-offs During Network Partitions

## Learning Objectives

Upon completing this lesson, learners can:

1. Accurately explain **consistency**, **availability**, and **network partition** in the CAP theorem, distinguishing them from ACID, SLAs, and availability in the ordinary operational sense.
2. Trace execution histories when two server groups cannot exchange messages and identify why linearizable reads/writes and completing every request on every running group cannot both be guaranteed simultaneously.
3. Analyze **consistency-first (CP)** and **availability-first (AP)** behavior per operation type rather than mechanically labeling an entire database product.
4. Explain the impact of leaders, quorums, sync/async replication, split-brain, fencing tokens, and failover on acknowledged writes.
5. Choose read/write paths for Java applications based on business invariants, staleness tolerance, RPO/RTO, and user-experience requirements.
6. Design retries, idempotency, and intentional partition tests without causing duplicate writes or data corruption.

This lesson belongs to the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module examines durable data storage in Java applications, including data models, schemas, queries, indexes, transactions, isolation, concurrency, connection errors, schema evolution, security, backups, and performance tuning. When a data store expands across multiple nodes or geographic regions, an extra question arises: **What is permitted to happen when nodes can no longer reach one another?**

## 1. A Real-World Scenario: Two Regions Unable to Talk

Suppose an e-commerce service deploys in two regions **A** and **B**, both serving users. Each region holds a replica of product state. Before an incident:

~~~text
                          Users
                       /         \
                  Region A     Region B
                  Replica A    Replica B
                     |             |
                     +-- network --+
                            |
                      Synchronized data
~~~

Product `id=101` has price `100000` and version `v7` in both regions. The network link between A and B breaks while both regions still receive client requests:

~~~text
                   NETWORK PARTITION

              +--------------+      X      +--------------+
Client A ---> |  Region A    |   cannot    |  Region B    | <--- Client B
              |  Replica A   |  exchange   |  Replica B   |
              |  v7          |  messages   |  v7          |
              +--------------+             +--------------+
~~~

At this point, a user in A requests updating the price to `120000`, while a user in B wants to view or change the price. Because A and B cannot communicate, B cannot know for sure whether A succeeded in updating.

There are two trade-off directions:

- **Prioritize consistency:** reject or pause certain operations in a group lacking authority to confirm new state, accepting that some users cannot be served.
- **Prioritize request serving:** let each group proceed using local state, accepting potentially stale reads or conflicting updates that must be reconciled later.

This tension cannot be resolved merely by speeding up the network or adding an index. When messages fail to arrive, a group lacks information about changes occurring in the other group.

## 2. CAP: What Exactly Do the Three Letters Mean?

The **CAP theorem** describes a fundamental limit of a distributed data store under network partitions: when the system cannot guarantee message delivery between nodes, it cannot simultaneously guarantee **linearizability** and **availability as defined by CAP** for all operations on the relevant data.

### 2.1. C — Consistency: Linearizability

In the standard CAP formulation, C aligns closely with **linearizability**: every operation on a data object must appear to take effect atomically at a single point between its invocation and completion; non-overlapping operations must respect real-time order.

Example:

~~~text
T1: Client A writes price = 120000 -> receives success ACK
T2: After ACK, Client B reads price for the same key
Linearizability requirement: B must see 120000 or a newer value,
                            never 100000 from an older copy.
~~~

If A completed the write before B began reading and no intervening write occurred, B must observe the new price. If two operations **overlap**, multiple outcomes may be valid depending on the linearization order.

**CAP's C does not mean:**

- **ACID's C** (consistency of invariant/schema constraints).
- That all transactions system-wide are serializable in every sense.
- That all replicas hold identical bytes at every instant.
- "Eventually becoming identical" (*eventual consistency*).

A database can enforce `CHECK (stock >= 0)` and transaction atomicity on one node while still serving **stale reads** from replicas; single-node ACID does not prove cross-region linearizability.

### 2.2. A — Availability: Ability to Complete Requests

A in CAP is a **liveness** requirement: every request sent to a non-failing node must eventually receive a valid response per the data interface, even during a partition.

It **does not mean** a 99.9% uptime KPI, a healthy HTTP load balancer, or a service returning just any message. An API returning `503 Service Unavailable` for an important write on a group of nodes did not actually complete that operation; thus that group does not satisfy CAP's strong availability definition for that operation.

The theoretical definition attaches no explicit latency bound. In operations, an ultra-slow response can be useless too. Therefore, pair it with latency bounds, SLOs, deadlines, and policies for stalled requests.

A valid domain error such as `INSUFFICIENT_STOCK` when inventory is genuinely short differs from a technical refusal caused by inability to verify the latest state.

### 2.3. P — Partition: Loss of Reliable Message Exchange

A partition occurs when one group of nodes cannot reliably exchange messages with another group. Causes include severed links, firewalls, misrouting, cross-region outages, or messages delayed/dropped long enough to be indistinguishable from crashes.

A node can remain alive with normal CPU and database health while unreachable from quorum or the leader. In an asynchronous distributed model, you cannot always distinguish immediately between "node crashed" and "network merely slow."

**P is not a feature toggle you turn on or off.** In multi-node systems, partitions are a failure mode you must design against. The practical question is how the system behaves when a partition occurs, not "do we want P or not?"

### 2.4. Statement to Remember

**When a partition occurs, a system cannot simultaneously guarantee both linearizable C and CAP-style A across all active node groups for the same related data operations.**

Saying "pick two of C, A, P" often misleads: when the network runs normally, many systems can both respond fast and return fresh data; when the network partitions, P is a **failure condition forced upon the system**, making the key trade-off **C vs. A** scoped to the keys and operations at hand.

## 3. Proof via a Small Execution History

Suppose two nodes X and Y both store key `k`, initially `k=0`. The link between X and Y breaks.

~~~text
Time             X                              Y
  |              |                              |
  v              |------ network severed ------X|
                 |                              |
  t1             | Client X: WRITE(k=1)         |
  t2             | WRITE returns ACK success    |
  t3             |                              | Client Y: READ(k)
  t4             |                              | ?
~~~

Y has received no messages from X since t1. From Y's perspective, two worlds are indistinguishable:

1. X had no new write: the true value is `0`.
2. X wrote `1` and acknowledged it: the latest value is `1`.

If Y **must answer `READ` even while unreachable from X**, it cannot always pick the right value for both worlds. If Y **waits until it knows the latest state**, it may fail to complete requests while the partition lasts. That is the core conflict.

No local read algorithm can simultaneously guarantee linearizable answers and require zero communication/coordination across all partition histories. You can design key ownership, quorums, or leaders so only one side may confirm writes, forcing the other side to wait or reject certain operations.

## 4. Prioritizing Consistency (CP) During a Partition

A C-prioritizing design may permit writes only on a group **holding sufficient quorum and valid leadership**; other groups cannot independently confirm conflicting updates.

Example 3-node cluster split 2–1:

~~~text
Partition:
   Group 1 (connected)         |    Group 2 (isolated)
   N1 <--> N2                 X            N3
       2/3 nodes                           1/3 nodes
       Has majority                        No majority
       Can elect/keep leader               Cannot commit writes
~~~

In a properly configured majority-quorum consensus system, the 2/3 group can continue majority-requiring operations if it holds a valid leader. The 1/3 group typically rejects writes requiring linearizability or waits for the network to heal.

**The cost:** clients reaching only the 1/3 group may be unable to write, or even perform linearizable reads. Even though those servers remain up, the system sacrificed CAP availability there to avoid confirming contradictory data.

Some systems allow **intentional stale reads from the minority group** while blocking writes. In that case, do not label it "every operation is C": guarantees now differ **per read/write path**.

### 4.1. Majority Is a Coordination Condition, Not Magic

Quorum only helps when protocol design enforces:

- Quorums confirming critical decisions intersect under membership rules.
- Two leaders cannot both be valid for the same epoch/term in a way that confirms conflicting writes.
- Nodes reject writes from an old leader after leadership shifts.
- Replicas and logs obey the algorithm; never infer quorum just by counting pingable machines.

With 3 fixed voters, majority is 2. With 5 fixed voters, majority is 3. When changing membership, safe reconfiguration protocols are required; editing node lists independently on each server without a transition protocol can break quorum intersection.

## 5. Prioritizing Availability (AP) During a Partition

An A-prioritizing system may let both sides keep accepting operations allowed by contract—for example, each region saving independent drafts or approximate like counters.

~~~text
Before partition: k = 0

Region A receives update k = 10
Region B receives update k = 20

Network heals:
   System must choose/decide how to merge the two branches.
~~~

Both nodes complete requests, yet there cannot be a single linearizable history in which every client always sees "the latest successful write" in real time while the two sides cannot talk.

**Eventual consistency** is a common choice: if new updates stop and synchronization recovers, copies converge. **Convergence does not happen automatically just because two regions accept writes.** The system needs merge rules, conflict detection, versioning, anti-entropy, repair, and intentional conflict handling.

### 5.1. Conflicts Are Not Always Solved by "Last Write Wins"

A simple approach is last-write-wins (LWW) by timestamp. Yet timestamps from different machines may fail to reflect business order due to clock skew and event emission timing. LWW can also **drop an acknowledged update** when picking one branch and discarding the other.

For instance, two users edit a shipping address in two regions: picking the "larger timestamp" does not always match user intent. Keeping both versions and surfacing a conflict may be necessary.

For additive data, CRDTs or suitable merge functions can preserve concurrent updates without a shared leader for every operation. However, **not every business invariant can be expressed via a safe merge**.

### 5.2. Why Are Inventory and Payments Hard Under Pure AP?

Suppose shared inventory has one unit left:

~~~text
A sees stock = 1 -> accepts selling 1
B sees stock = 1 -> accepts selling 1
Network is partitioned so A and B have not synced
Business result: promised to sell 2 units when only 1 exists
~~~

After the network heals, merging cannot erase promises already sent to two customers. Refunds/compensation are possible, yet that is a business cost, not preserving the invariant "never oversell stock."

An architecture may **pre-allocate separate quotas/inventory per region before network loss**: A may sell up to its allocated allowance, and B uses its own. This reshapes the problem so regions do not contend for the same single unit. It carries a cost: inventory can sit idle in one region while another reports out-of-stock, requiring quota transfer workflows and duplicate-allocation guards.

## 6. Comparison by Behavior, Not by Product Label

| Criterion | Prioritize C during partition | Prioritize A during partition |
| --- | --- | --- |
| Behavior in under-informed group | Waits/rejects operations requiring linearizable results | Can serve based on local state |
| Read outcomes | May require leader/quorum to avoid staleness | May read unsynchronized copies |
| Write outcomes | Acknowledged only when consensus protocol conditions hold | May accept writes on multiple sides, requiring merges |
| Primary risk | Partial request unavailability during partition | Conflicts, stale reads, lost updates on improper merges |
| Good fit for | Balances, unique ownership, seat booking needing strict invariants | Feeds, telemetry, drafts, mergeable counters |
| Post-recovery work | Restore quorum/leader and handle blocked requests | Converge, repair, resolve conflicts, reconcile |

Do not simply write "database X is CP, database Y is AP." The same product can support **strong reads on one path**, **stale reads on another**, or vary consistency settings by table, operation, cluster topology, and version.

## 7. Quorum: A Coordination Tool and Its Limits

Suppose a system replicates data across `N` nodes. In a **simple read/write quorum model**:

- `W`: number of replicas that must accept a write before returning ACK.
- `R`: number of replicas participating in a read.
- `N`: number of replicas treated as members of the replica set.

A commonly cited intersection condition is:

`R + W > N`

With `N=3`, choosing `R=2`, `W=2` ensures any two-node subset of a fixed three-node set intersects in at least one node.

**Quorum intersection does not automatically guarantee linearizability.** You still must ask:

1. Is the intersecting node guaranteed to hold the latest committed record and return the right version?
2. Are there concurrent writes? When is a write considered successful?
3. Which version does the reader select, and is there read repair/coordination?
4. Are there sloppy quorums, hinted handoffs, temporary replicas, or membership changes?
5. Could an old node accept writes after a new leader is elected?
6. Can network delays and timeouts produce reads seeing a version older than an ACKed write?

In leader-based consensus systems, quorum also ties into **terms/epochs, log ordering, and commit indexes**, not simply "read two machines and take the max value."

### 7.1. Under a 2–1 Partition

If `W=2` is required on 3 fixed replicas, the isolated single node cannot gather two ACKs and thus fails writes under that policy. The two-node group can proceed, though in a leader/quorum protocol it also needs valid leadership status. Allowing `W=1` on the minority can raise local write availability while altering conflict/durability guarantees.

Choosing quorums is a business-risk decision. No single R/W pair is optimal for all data types.

## 8. Leaders, Split-Brain, and Fencing Tokens

**Split-brain** happens when both sides believe they hold exclusive authority over the same data. It is especially dangerous for primary databases or resource allocators.

Example:

~~~text
Before incident:
   Primary A -> accepts writes
   Standby B -> follows A

Partition:
   A stays running but cannot reach B
   Group B elects/promotes a new primary

Risk:
   A keeps accepting writes from old clients
   B also accepts writes from new clients
~~~

If two primaries independently write to the same logical dataset without conflict prevention, healing connectivity leaves diverged data histories.

**Fencing** stops an old actor from continuing to act after authority transferred to a new actor. One method uses monotonically increasing epochs/tokens; every write must carry the current token, and the execution layer rejects stale tokens. Some systems isolate the old node at the infrastructure or storage layer (storage fencing).

~~~text
A holds lease/token = 7
A is isolated; B is granted token = 8

Write from B(token=8) -> permitted
Write from A(token=7) -> must be rejected at the shared guard point
~~~

**Time-based leases alone are insufficient if the old node can still write outside the lease contract** or when clock/GC pauses violate timing assumptions. Fencing works only when every dangerous operation is checked by a **resource empowered to reject stale tokens**.

Never infer that placing `synchronized` or a distributed lock in Java prevents split-brain. If a network partition breaks lock maintenance while the old writer can still write to DB/storage, a real fencing layer is required.

## 9. Synchronous vs. Asynchronous Replication and Data Promises

A primary–standby setup often uses replication to improve recoverability and serve reads. Yet simply "having replicas" does not specify which ACKed writes are guaranteed to exist on the standby.

### 9.1. Asynchronous: Faster Commits, Data-Loss Window on Failover

~~~text
Client -> Primary: UPDATE
Primary: write local WAL -> COMMIT ACK
Primary ---- WAL not yet arrived ----> Standby

Primary crashes/disconnects right after ACK
Standby is promoted but may lack the just-ACKed update
~~~

Here the change may be **durable on the primary** yet unreplicated. If the primary cannot recover and the old standby becomes the new source, the system can lose transactions previously ACKed to clients. This affects **failover RPO**, even when primary local durability held.

### 9.2. Synchronous: Waiting for Replicas, Trading Latency and Write Blocking Risk

With sufficiently strong synchronous replication configured, the primary waits for one or more standbys to confirm the matching durability level before returning `COMMIT` to the client.

~~~text
Client -> Primary: COMMIT
Primary -> Standby: WAL
Standby -> Primary: ACK at configured wait level
Primary -> Client: COMMIT OK
~~~

If a partition prevents eligible standbys from returning ACKs, commits can **block**, lowering write availability. That is an intentional design choice to improve protection against modeled failures.

However, "synchronous replication" **does not guarantee zero data loss under all faults and failover paths**. Inspect ACK conditions, waited-on standby sets, promotion selection, storage flushing, failure domains, and lost client commit responses.

### 9.3. PostgreSQL: What to Verify

PostgreSQL supports streaming replication and settings such as `synchronous_commit` and `synchronous_standby_names`. When designing:

- `synchronous_commit = on` ordinarily means local WAL flushes before ACK; if synchronous standbys are properly configured, it also waits for corresponding sync ACKs.
- `remote_write`, `on`, and `remote_apply` enforce different standby wait conditions under synchronous replication.
- `synchronous_commit = off` can return ACK before the commit WAL record flushes locally, widening the crash-loss window.
- Synchronous replication in PostgreSQL does not by itself provide comprehensive leader election/quorum failover. Promotion, split-brain prevention, and standby selection must be designed/tested separately.

Exact modes, defaults, and capabilities depend on PostgreSQL version and topology. Never relax production durability settings solely to boost a throughput benchmark without approval from data requirements.

## 10. CAP vs. PACELC: Trade-offs Persist Even When Networks Are Healthy

CAP focuses on **partitions**. Yet even when the network operates normally, waiting for confirmations across regions affects latency.

The **PACELC** framework emphasizes:

- **P → A/C:** during a partition, trade off availability against consistency.
- **ELSE → L/C:** otherwise (no partition), commonly trade off **latency** against desired consistency, especially in multi-region architectures.

Examples:

- Reading from a replica near the user is fast, yet that replica may lag the primary.
- Linearizable reads may need to hit the leader or run confirmation protocols, adding network hops.
- Writes waiting for a remote synchronous standby reduce commit-loss risk on failover while lengthening `COMMIT` time.

PACELC is an analytical lens, **not an immutable product classification table**. One system can pick strong consistency for payments, bounded staleness for catalogs, and eventual consistency for telemetry—even on the same storage engine.

## 11. Choosing Read Semantics: "Latest" Is Not the Only Need

| Requirement level | Example | Considerations |
| --- | --- | --- |
| Linearizable for one key | Reading status of a just-confirmed order | Leader/quorum or read path with supported consistency mechanism |
| Read-your-writes | User edits profile and reopens it | Session affinity, token/version watermark, or reading a fresh enough source |
| Monotonic reads | User never sees a newer version then reverts to older | Version/session tracking; avoid switching to a lagging replica |
| Bounded staleness | Displayed price may lag by at most a few seconds | Monitor replica lag and set thresholds/switch-to-primary |
| Eventual consistency | Recommendation feeds, advisory stats | Data convergence, TTLs, reconciliation, lag measurement |
| Multi-row consistent snapshot | Closing report at a single timestamp | DB transaction/snapshot or dedicated snapshot export pipeline |

**Reading from the primary does not prove linearizability in every architecture**, especially across failovers, caches, transaction isolation, or multi-writer setups. Check leadership protocols and the API's own consistency.

### 11.1. Read-Your-Writes After Writing in Region A, Reading in Region B

If a client updates a profile on primary A and the load balancer routes the next request to region B reading a lagging replica, the client may see the old profile. How to handle:

1. After writing, return an appropriate `version` or token.
2. Reads in B use a replica only if it has applied up to the required version/token; otherwise wait up to a deadline or route to a stronger read source.
3. If no suitable source remains, return an intentional status; never silently serve stale data as a guaranteed read-your-writes result.

Per-row versions and WAL LSNs are distinct concepts; you cannot compare an entity's version number directly against a WAL position without a mapping. Progress-tracking protocols must fit the specific topology.

## 12. Business Design: Which Products May Reject During a Partition?

Good architectures do not force every path to the same consistency level:

| Workflow | Invariant to protect | Options to consider |
| --- | --- | --- |
| Booking a unique seat | Never two confirmed bookings for the same seat | `UNIQUE`/transaction at proper authority; block writes when coordination lacks |
| Deducting inventory | Never sell beyond available stock | Conditional `UPDATE`, controlled regional quotas, or reject without authority |
| Money transfer | Never mint value from conflicting histories | Ledger/transactions, strong consistency, idempotency, reconciliation |
| Updating product description | Allow edits while a region is offline? | Can use versioning and reconciliation if the business accepts conflicts |
| View counter | Accept eventual convergence | Counters with safe merges, event aggregation |
| Activity feed | Tolerate brief stale content | Caching and async replication, eventual consistency |
| Revoking access permissions | Sensitive actions must not honor revoked grants | Authoritative check path or epoch/permission mechanism with defined guarantees |
| Operations dashboard | May lag seconds/minutes | Bounded staleness and displayed as-of timestamp |

**Invariants like "a seat is sold only once" must be guarded at the data store or a proven authority mechanism.** Caching, Java thread safety, or returning HTTP 200 cannot replace transactions/constraints.

### 12.1. Choosing Controlled Graceful Degradation

When quorum is absent, services can:

- Allow browsing catalogs from cache labeled "data updated as of …".
- Stop accepting new checkouts or return "cannot confirm yet," never faking success.
- Enqueue requests with unique identifiers while clearly distinguishing **"request accepted"** from **"order successfully placed."**
- Use pre-allocated regional quotas for writes within that region's budget.
- Return `503`/deadline-bounded responses for strong-consistency actions, paired with idempotent retry policies.

A queued request has not necessarily produced a committed write. APIs must expose accurate statuses and query endpoints so users are not misled.

## 13. Java/JDBC: Guarding Writes at the Authoritative Source

PostgreSQL example tracking inventory per tenant:

~~~sql
CREATE TABLE products (
    tenant_id  BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    available  INTEGER NOT NULL CHECK (available >= 0),
    version    BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, product_id)
);

INSERT INTO products (tenant_id, product_id, available)
VALUES (42, 101, 1);
~~~

When a single primary holds write authority, put the deduction check inside the DB:

~~~sql
UPDATE products
SET available = available - ?,
    version = version + 1
WHERE tenant_id = ?
  AND product_id = ?
  AND available >= ?;
~~~

When two concurrent requests hit the **same authoritative DB**, the database serializes row contention and the conditional `UPDATE` prevents going negative. **If the architecture permits two primaries to diverge independently during a partition**, never assume two `UPDATE`s on opposite sides protect the global invariant; use authority/quorum or partitioned quotas.

Java 17/JDBC example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InventoryRepository {
    private final DataSource primaryDataSource;

    public InventoryRepository(DataSource primaryDataSource) {
        this.primaryDataSource = primaryDataSource;
    }

    /**
     * Returning true only means the statement was accepted by the DB and
     * committed via an autocommit connection.
     * Do not auto-retry when commit outcome may be indeterminate.
     */
    public boolean reserveOnce(
            long tenantId, long productId, int quantity)
            throws SQLException {

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }

        String sql = """
            UPDATE products
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND product_id = ?
              AND available >= ?
            """;

        try (Connection connection = primaryDataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            // This example explicitly requests autocommit for one statement.
            connection.setAutoCommit(true);

            statement.setInt(1, quantity);
            statement.setLong(2, tenantId);
            statement.setLong(3, productId);
            statement.setInt(4, quantity);

            int updated = statement.executeUpdate();
            return updated == 1;
        }
    }
}
~~~

This snippet only shows **one conditional `UPDATE` on a single authority**. It is incomplete for multi-table order workflows, idempotency, outboxes, or uncertain commit detection.

Specifically, if `executeUpdate()` throws `SQLException` from a dropped connection, you cannot know whether the server committed the autocommit statement. **Do not unconditionally re-invoke `reserveOnce()`**: it could deduct inventory twice. Production APIs need a unique `request_key`, durably persisted transaction outcomes, and reconciliation.

### 13.1. Contract for a Single Transaction with an Idempotency Key

Design pattern for a primary authority:

~~~sql
CREATE TABLE reservation_requests (
    tenant_id  BIGINT NOT NULL,
    request_key TEXT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    outcome    TEXT NOT NULL
               CHECK (outcome IN ('PENDING', 'RESERVED', 'REJECTED')),
    PRIMARY KEY (tenant_id, request_key)
);
~~~

Flow:

1. Client sends `tenant_id`, `product_id`, `quantity`, and a fixed `request_key` for the logical request.
2. The transaction inserts a `PENDING` record under the unique key. If that key exists, verify payload and return the **committed outcome** rather than deducting again.
3. If the key is new, run the conditional inventory `UPDATE`; record `RESERVED` if one row updated, or `REJECTED` if insufficient.
4. Commit both request status and inventory change **in the same transaction**. Confirm reservation success only once commit succeeds.
5. If the client loses the `COMMIT` response, open a new connection to the valid authority to query by `request_key`. If absent, retry only with **the same key** and unique-constraint guard; the prior transaction may not have completed.

**Never send the request to a new primary after failover with a new key** just because the old primary did not reply. Failover and replication protocols must preserve request history or enable reconciliation/compensation if an old commit vanished from the new primary.

## 14. When COMMIT ACK Is Lost: Partitions Create Indeterminate Outcomes

~~~text
Java App                   Primary DB                 Standby
   |                           |                        |
   |------- COMMIT ----------->|                        |
   |                           | WAL/COMMIT succeeds    |
   |                           |---- replication ------>|
   |           X ACK lost      |                        |
   |<-----------X--------------|                        |
   | SQLException              |                        |
~~~

From Java's perspective, this is an **unknown transaction outcome**. Possible realities:

- `COMMIT` never reached the primary.
- The primary received `COMMIT` but rolled back due to an error.
- The primary committed locally, while the response failed to reach the client.
- The primary committed and failed over before the required replica received the log, depending on replication policy.

A retry is safe only when **idempotency + authority + reconciliation** prevent duplicates. Increasing `maxRetries` or catching every `SQLException` cannot solve this.

For critical transactions, specify where a "confirmed commit" is durable and which replica threshold defines a "successful failover." This connects CAP, ACID durability, replication, and recovery policies.

## 15. RPO, RTO, and Measurable Availability

In operations, two metrics typically matter:

- **RPO (Recovery Point Objective):** maximum acceptable data loss upon recovery.
- **RTO (Recovery Time Objective):** maximum acceptable duration to restore service to required operation.

| Choice | Potential impact on RPO | Impact on RTO/latency/availability |
| --- | --- | --- |
| Async replication | Window of commits not yet on standby | Commits avoid waiting on distant networks; failover may require reconciliation |
| Eligible sync replication | Lowers risk of losing ACKed commits within supported fault scope | `COMMIT` may block when standbys/network fail |
| Multi-voter majority | Can keep quorum across single-node loss in right setup | Minority cannot finish certain operations |
| Multi-primary independent writes | Can keep accepting writes across regions | Must resolve conflicts; cannot uphold all shared invariants |
| Backup/PITR | Recovers history after deletion/corruption | Restore takes time; does not provide instant availability |
| Near-client read cache/replica | Not a commit-protection mechanism | Lowers latency, but staleness must be documented |

**Replication does not replace backups.** Accidental deletes and logic bugs replicate very rapidly. Conversely, backups do not guarantee an ACKed primary write exists on a newly promoted standby after failover. Both are needed in persistence architectures with data-protection goals.

## 16. Intentional Partition Testing

A distributed system needs testing for both **safety** (invariants never break) and **liveness** (which operations keep working) when networks misbehave.

### 16.1. Three-Node 2–1 Split Scenario

In an authorized test environment:

1. Stand up a 3-voter cluster starting fully synchronized.
2. Verify normal reads and writes.
3. Use fault injection to partition `N1,N2` from `N3`.
4. Send reads and writes independently to each side; measure responses, error codes, and deadlines.
5. Verify which operations the quorum side with a valid leader completes.
6. Verify the minority does not confirm linearizable writes while lacking quorum.
7. Heal the network, wait for catch-up, and inspect logs/state, ACKed requests, and unknown requests.
8. Test the old leader returning; verify fencing and non-divergent state.

**Never test network partitions by severing production networks** without strict operational safety procedures and authorization. Run these tests in test/staging or recoverable lab environments.

### 16.2. Verification Matrix by Operation

| Situation | Question to verify |
| --- | --- |
| Client in minority invokes strong write | Intentionally blocked/rejected, or erroneously ACKed? |
| Client in minority invokes stale read | Does the contract permit stale reads, and is version/time shown? |
| Client moves from minority to majority | Does it ever read backward in version? |
| Old leader recovers | Does it accept writes from a stale epoch/term? |
| `COMMIT` ACK lost | Do idempotency keys avoid duplicate writes and enable reconciliation? |
| Primary crashes before standby gets WAL | How many ACKed commits are affected per RPO? |
| Quorum barely met, then another voter dies | Does the service degrade cleanly? |
| Replication events arrive late or reordered | Are version/ordering guards effective? |
| Cache holds stale entry post-failover | Does the API return data violating strong-read contracts? |
| Isolated region writes telemetry | Does data merge later without losing required records? |
| Two regions use the same idempotency key | Is there one authority or global deduplication rule? |
| Node reconnects with skewed clock | Do LWW/leases cause lost updates or split-brain? |

Tests that merely kill processes do not replace **partition** tests: during a partition, live nodes still receive traffic, elevating split-brain risk. Nor should low-latency local tests count as validating multi-region architectures.

### 16.3. Signals to Observe

- Per-region operation outcomes: succeeded requests, timeouts, `503`s, and queued responses.
- Leader/term/epoch, quorum health, election frequency, failover duration.
- Replication lag, WAL sent/write/flush/replay progress, snapshot catch-up.
- Counts of conflicts, reconciliations, stale reads, and read-your-writes violations.
- Counts of requests with unknown commit outcomes, reconciliation duration, and idempotent duplicate rate.
- p50/p95/p99 read/write/commit latency, pending connection pools, lock waits, and timeouts.
- Count of ACKed transactions missing on the new primary after failover in controlled tests.

Do not track only 99.9% uptime. A system can return HTTP 200 constantly with corrupt data, or guard every invariant while minority users cannot finish work. **Metrics must reflect both correctness and per-use-case serviceability.**

## 17. Common Misconceptions

**"CAP means each database chooses exactly two of the three letters."** When a partition occurs, linearizable C and CAP-style A cannot both be guaranteed everywhere for related data; choices can even vary per operation.

**"Consistency in CAP is the C in ACID."** Two distinct concepts: linearizability of distributed histories versus invariant validity within transactions.

**"If a server returns 503, it achieved availability because it responded."** A technical refusal does not complete the data request under CAP's availability definition.

**"Partition tolerance only needs enabling when scaling out."** Networks can partition regardless of configuration; fault behavior must be designed.

**"Quorum `R + W > N` always guarantees linearizable reads."** Set intersection alone is insufficient; concurrency, membership, and version/commit ordering algorithms are required.

**"A leader lease suffices to prevent split-brain."** The old leader must be genuinely fenced at the write-control point, not merely expired on paper.

**"Having a synchronous standby makes every failover zero-loss."** Check ACK level, waited-on standbys, promotion policy, and fault model; synchronous replication does not design safe leader elections on its own.

**"Async replication is always wrong."** It can fit data tolerating non-zero RPO or read workloads, provided the loss window is explicit.

**"Eventual consistency means data converges automatically."** Sync/merge algorithms and conflict handling are required; some invariants cannot be solved by simple merges.

**"Using CRDTs lets you sell the same seat to two people and fix it later."** CRDTs support certain merge operations; they cannot validate a violated exclusivity promise.

**"Reading from the primary is always a strong read."** Authority, failover, caching, transactions, and actual read protocols still matter.

**"`SQLException` means `COMMIT` failed."** On lost responses, the DB may have committed; non-idempotent retries cause duplicates.

**"Replication is backup."** Replicas copy accidental deletes too; backup/PITR serves distinct recovery goals.

## 18. Practice Exercises

**Exercise 1 — CAP History.** Two nodes X/Y store `k=0`, a partition occurs, and X ACKs `WRITE(k=1)`; then Y receives `READ(k)`. Explain why Y cannot simultaneously always answer and guarantee linearizability. Propose two different policies and their client impacts.

**Exercise 2 — 3-Node Majority.** A cluster splits 2–1. Identify which group can form a majority if 2/3 is required and which must block writes. If the minority were still allowed to write independently, what conflicts arise when the network heals?

**Exercise 3 — Insufficient Quorum.** With `N=3, R=2, W=2`, prove that read and write sets intersect. Then list at least three reasons that condition **does not automatically prove** linearizability in practice.

**Exercise 4 — Cross-Region Checkout.** Only 1 unit of a product remains; two regions become isolated and each receives a checkout. Design: (a) an approach keeping one authority or quorum; (b) an approach allocating per-region quotas. Compare availability, overselling risk, and customer experience.

**Exercise 5 — Lost COMMIT ACK.** Java `executeUpdate()`/`COMMIT` hits a socket timeout; the user clicks again. Design a schema storing a unique `request_key`, a transaction updating inventory and recording the result, and a post-failover reconciliation flow. Why is generating a new key on each retry wrong?

**Exercise 6 — RPO/RTO.** The primary uses async streaming replication, the client got a write ACK before the standby received the WAL, and the primary fails unrecoverably. Analyze the post-promotion state, actual RPO, and architectural changes if losing ACKed writes is unacceptable.

**Exercise 7 — Read-Your-Writes.** A user just updated their address in region A; the next request routes to region B reading a lagging replica. Propose a version/token, replica read criteria, fallback to primary, and response if deadlines expire.

**Exercise 8 — Partition Testing.** Build a matrix covering live old leader, lost quorum, extreme latency, lost ACKs, and network recovery. Define metrics proving **safety** and **liveness**, rather than merely checking HTTP 200.

## Takeaways

**When a network partition occurs, a distributed system cannot simultaneously guarantee linearizable operations everywhere and completion by every non-failing node despite missing communication.** That is the essential meaning of CAP. C-prioritizing designs typically block certain operations on the non-quorum side; A-prioritizing designs serve from local state while accepting staleness/conflicts and running convergence processes. When the network runs normally, PACELC reminds us that latency and consistency still trade off.

For Java persistence, choices must flow from **business invariants and failure models**: protect transactions and unique keys at the right authority, understand quorums and failover, never confuse replication with backups, make read-path staleness explicit, use idempotency when commit outcomes are unknown, and test network partitions with deliberate execution schedules. A reliable system does not just "always respond"—it knows **when it can commit a correct answer** and when to refuse or verify before proceeding.
