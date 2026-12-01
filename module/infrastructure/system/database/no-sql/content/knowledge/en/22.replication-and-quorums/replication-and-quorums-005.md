# Reading from the Leader Replica vs. Other Replicas

## 1. A Record Was Just Updated, Yet Users Still See the Old Value

Suppose a customer profile application stores data across three replicas in a replication group:

```text
                  Client
                    |
                    v
              API / Load Balancer
                    |
          +---------+---------+
          |                   |
          v                   v
     Replica A            Replica B          Replica C
      (leader)           (follower)         (follower)
     version 108         version 107        version 106
```

A user just changed their address from `Hanoi` to `Da Nang`. The write request succeeded on A, while replication to B and C takes additional time.

If the next read request routes to B, the application may display the old address. If it reads from A, the chance of seeing fresh data is typically higher, yet **reading from the leader does not by itself prove the result is linearizable** in every scenario — especially if the leader is partitioned, recently lost authority, or serves reads through a stale cache/snapshot.

This lesson raises a concrete design question:

> **Should a read request go to the leader replica or another replica, and what must the system promise regarding freshness, ordering, consistency, latency, and result availability?**

This is core knowledge in **NoSQL Databases**, chapter **Replication and Quorums**, because NoSQL systems frequently scale the read path by distributing requests across multiple replicas. Choosing a replica is not merely load balancing; it is choosing the API's **consistency contract**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish leader/primary, follower/secondary, replica, coordinator, and client router.
2. Describe the write, commit, apply, and replica-visibility lifecycle.
3. Compare **leader reads** vs. **follower/replica reads** across freshness, latency, load, and failure behavior.
4. Distinguish **linearizable**, **majority-committed**, **eventual**, **read-your-writes**, **monotonic reads**, **causal**, and **bounded-staleness**.
5. Explain why reading directly from a leader may require a read barrier, lease, or read-index for strong guarantees.
6. Understand quorum reads/writes and the limits of the \(R+W>N\) formula.
7. Select replicas using version watermarks, session tokens, failover capabilities, and deadlines.
8. Interpret examples in MongoDB, DynamoDB, Cassandra, Redis, and etcd without conflating their mechanisms.
9. Design APIs, monitoring, and chaos tests for stale reads, leader failover, and network partitions.
10. Choose appropriate read policies per business data category.

## 2. Concepts to Separate Clearly

| Concept | Meaning | Do Not Infer |
|---|---|---|
| **Replica** | Copy of data or a data subset maintained by the system | Every replica immediately holds the same version |
| **Leader / primary** | Node coordinating or accepting writes under a protocol | Every read on that node is automatically linearizable |
| **Follower / secondary** | Node learning state or applying changes from leader/source | Not allowed to serve reads |
| **Coordinator** | Node receiving requests, contacting replicas, and aggregating results | Always the leader owning the data |
| **Log index / LSN / offset** | Position in a log or update sequence within a scope | Globally ordered version across all shards |
| **Committed index** | Point recognized as committed by the protocol within scope | Followers have already applied every entry up to that point |
| **Applied index** | Point applied by the state machine into readable data | Every client/replica sees it immediately |
| **Replication lag** | How far behind a replica is relative to a source reference | Always accurately measured in seconds |
| **Read preference** | Rule for selecting which node/replica serves a read | Guarantees consistency of the returned result |
| **Read concern/consistency level** | Data guarantee required when returning results | Has no effect on routing, latency, or failures |
| **Session token** | Session/version metadata to maintain a minimum read threshold | Serves as an access permission or proof of authorization |

A NoSQL deployment may use leader–follower, multi-leader, leaderless replication, or a managed service hiding topology. Hence **"reading from another replica"** is not an identical concept across products.

## 3. Write and Replication Path in a Leader–Follower Model

Conceptual model:

```mermaid
flowchart LR
    C["Client write"] --> L["Leader A"]
    L --> LOG["Append log / process mutation"]
    LOG --> B["Follower B"]
    LOG --> D["Follower C"]
    B --> AB["Apply to readable state"]
    D --> AD["Apply to readable state"]
    L --> ACK["ACK per write policy"]
```

Actual sequencing depends on the protocol: the leader may append logs first, stream entries to followers, wait for quorum, commit, and then apply, or follow another storage mechanism. **Do not treat this diagram as the technical specification of a specific database.**

### 3.1. Four Milestones to Distinguish

Suppose a mutation sets `profile.version = 108`:

1. **Received:** the leader receives the write command.
2. **Replicated:** some followers receive the data/log, persisted or not depending on ACK config.
3. **Committed:** the protocol's commit condition is met, e.g., quorum confirmation.
4. **Applied/visible:** the replica has applied the change into the read path queried by clients.

In replicated-log systems, **a follower may have received a log entry without yet applying it**. Reading the follower's state machine directly at that instant can still return the prior version.

### 3.2. ACK Does Not Mean the Same Thing in Every Config

A write can be ACKed:

- After the node buffers it in memory.
- After the local log is persisted.
- After enough replicas receive it.
- After a consensus group's quorum confirms it.
- After a transaction meets its write concern.
- After an event is written to a queue, before becoming business state.

When guaranteeing **read-after-write**, know which milestone the received ACK corresponds to. Never look only at HTTP `200` and assume all secondaries have applied the change.

### 3.3. Is Replication Asynchronous or Synchronous?

In some systems, the leader sends changes and continues without waiting for all replicas; followers can lag. In systems requiring quorum commits, a subset of replicas must participate for the ACK to succeed, yet remaining replicas can still lag.

**A quorum write does not mean all followers have caught up.** That is why read routing must respect consistency policies.

## 4. Leader Reads: A Simple Path, Not Magic

An intuitive solution is "send all reads to the leader." Advantages:

- The read path sits close to the newest writes processed by the leader.
- Often makes **read-your-writes** easier to preserve in many topologies.
- Avoids routing requests to heavily lagging replicas.
- Some protocols support strong reads via leader/quorum coordination.

Costs as well:

- The leader handles both writes and reads, risking hot CPU/disk/cache contention.
- Clients far from the leader incur extra network latency.
- During leader elections, the read path may briefly interrupt.
- The leader read path itself **must follow the proper protocol** to guarantee fresh data.
- A partitioned old leader may not realize it lost authority if it only checks local memory.
- Queries through secondary indexes, caches, or materialized views can still be stale even when the endpoint targets the leader.

### 4.1. Why Can an Old Leader Return Non-Linearizable Results?

Scenario:

```text
t0: A is leader, holding x=10.
t1: A becomes partitioned from majority B,C.
t2: B,C elect a new leader and commit x=11.
t3: Client sends GET x to A.
t4: A has not detected loss of authority, returns x=10.
```

If the client read at t3 after write x=11 completed at t2, returning x=10 **violates a linearizable read**. A's local data is completely valid for an old snapshot, yet too stale for the contract.

Therefore, a truly linearizable read usually needs **a leadership verification mechanism or read barrier** per protocol, not merely checking a local `isLeader=true` flag.

### 4.2. Leader Replicas Also Come in Multiple Forms

- **Write-accepting primary:** typical in a replica set.
- **Consensus log leader:** terms/epochs and quorum commits matter.
- **Per-shard leader:** each shard has its own leader.
- **Service-level leader:** a scheduler picks a service leader while the database keeps its own topology.

Reading from a scheduler's "leader" **does not turn a database read into a strong read** if the database serves from another cache or replica index.

## 5. Follower/Secondary Reads: Scaling Reads While Accepting Lag

Follower reads can be useful because they:

- Reduce CPU, disk I/O, and connection count on the primary.
- Serve users closer to the follower's region/availability zone.
- Support reports, dashboards, exports, and batch reads.
- Isolate heavy workloads from write-handling nodes.
- Increase read capacity when data fits the replication model.

Common trade-offs:

- **Replica lag:** followers have not yet received/applied new writes.
- **Stale reads:** may observe older state.
- **Non-monotonic reads:** a second request routes to a slower follower than the first.
- **Inconsistent views:** results across consecutive queries may come from different points in time.
- **Failover edge cases:** weakly ACKed writes might not exist on the new primary.
- **Divergent/uncommitted state:** check whether the engine allows reading uncommitted or rollback-prone data in that mode.
- **Security/authorization lag:** new policies might not yet have reached followers.

### 5.1. Example Where a User Sees an Old Name

```mermaid
sequenceDiagram
    participant U as User
    participant API as API
    participant L as Leader
    participant F as Follower
    U->>API: PATCH /profile {name:"Mai"}
    API->>L: Update name, version=108
    L-->>API: Write ACK
    API-->>U: Updated
    U->>API: GET /profile
    API->>F: Read (follower)
    F-->>API: version=107, name="An"
    API-->>U: Displays old name
    L-->>F: Replicate / apply version=108
```

This can occur even when the write succeeded and the follower has zero hardware faults.

### 5.2. Follower Reads Are Not Automatically Bugs

If a product overview page can be 10 seconds stale, follower reads may be an ideal choice. Yet if a user changes a password, revokes access, or makes a payment, reading stale data can cause serious consequences.

Decide based on **API semantics**, not solely on offloading the primary.

## 6. Common Consistency Models for Reads

### 6.1. Eventual Consistency

When writes stop and replication runs, replicas converge per protocol. During lag or partitions, reads may see stale data.

Eventual consistency **does not define a maximum number of seconds** data may lag unless backed by additional SLAs/assumptions.

### 6.2. Read-Your-Writes

After a client succeeds in writing, subsequent reads in the same session are guaranteed not to see state older than that write, within the defined scope and contract.

Example:

```text
PATCH profile -> server ACK version=108
GET profile -> must observe version >=108
```

Implementations may use leader reads, session pinning, version watermarks, or waiting for followers to catch up.

### 6.3. Monotonic Reads

If a user has read version 108, subsequent reads in the same session must not regress to version 106.

```text
GET #1 -> version 108 (Replica B)
GET #2 -> version 106 (Replica C)  // Invalid if monotonic reads are promised
```

A session token carrying a minimum version or routing that avoids lagging replicas helps preserve this guarantee.

### 6.4. Causal Consistency

Causally related operations must be observed in appropriate causal order. For example, user A posts an article, then B sees it and writes a reply; readers should not observe the reply without the original post under causal contracts.

Causal consistency **is not automatically equivalent** to linearizability or cluster-wide serializable transactions.

### 6.5. Bounded Staleness

An API may promise reads are no staler than a defined limit, such as:

- No more than 5 seconds behind the authoritative source under a trustworthy clock/measurement mechanism.
- No more than 100 log entries behind on the same partition.
- At least the session's last known version.

These forms differ. Without a reliable source reference clock, **you cannot deduce seconds of staleness** solely from a follower's local clock.

### 6.6. Linearizability

Reads/writes on a single object behave as if occurring atomically at a point between each operation's start and completion, preserving the real-time order of non-overlapping operations.

Concrete condition:

```text
Write x=108 completes.
Then Read x starts.
With no newer valid write, Read must see x=108.
```

The read path may need to coordinate with quorums/leader terms/read barriers to achieve this guarantee.

### 6.7. Snapshot Consistency

Multiple reads observe **a consistent snapshot** of data at one point in time, rather than mixing different timestamps per record. Snapshots keep reports/transactions self-consistent, though the snapshot itself may be **stale**.

**A snapshot read is not by default the newest read.** A snapshot-isolation transaction may read data older than writes committed after the transaction began.

### 6.8. Comparison Table

| Guarantee | Question Answered | Must Read Directly from Leader? |
|---|---|---|
| Eventual | Will replicas eventually converge? | Not necessarily |
| Read-your-writes | Does the user see their just-ACKed write? | Not mandatory if followers support session watermarks |
| Monotonic reads | Does the session avoid reading backward? | Achievable via version-aware routing |
| Causal | Are dependent events seen in causal order? | Protocol-dependent |
| Bounded staleness | Is lag behind source capped by a bound? | Can use followers with verified lag |
| Linearizable | Do reads respect real-time ordering? | Protocol-dependent; leader alone is insufficient |
| Snapshot | Do records share one consistent point-in-time view? | Depends on engine and transaction/read concern |

There is no universal rule where "leader read = strong column, follower read = weak column" for every system.

## 7. Commit, Apply, and When a Follower Can Serve the New Version

In a replicated-log system:

```text
Leader:
  log index:       100 101 102 103 104 105
  commitIndex:     105
  lastApplied:     105

Follower B:
  log index:       100 101 102 103 104 105
  commitIndex:     105
  lastApplied:     103

Follower C:
  log index:       100 101 102
  commitIndex:     102
  lastApplied:     102
```

Suppose the user's write corresponds to entry 104.

- B **received logs up to 105**, yet has not applied 104 to its read-serving state machine.
- C does not even have log 104.
- A local read right now on B or C may miss update 104.
- If the API requires at least version 104, the reader must wait for apply or route to a replica capable of serving version 104.

These numbers are an illustrative model, not exact API metrics for every product.

### 7.1. Do Not Check "Last Received" and Return a Read

A follower may have received an entry without committing or applying it. To satisfy a session watermark, choose a milestone that genuinely means **readable** in the storage engine. Seeing an offset in a network buffer is insufficient.

### 7.2. Uncommitted Data Can Be Discarded on Leader Change

A primary/leader may process a write without meeting the required ACK/durability level. After failover, that change can be rolled back or overwritten by the valid committed history per protocol.

Hence **write acknowledged** must be defined alongside write concern/commit semantics. If an app promises read-your-writes based on a weak ACK, understand what happens across failovers.

## 8. Why Does a Linearizable Leader Read Need Extra Protocol Steps?

Suppose leader A still believes it is leader after a network partition, while a quorum elected new leader B. If A simply serves local `GET`s, it can return stale data.

Consensus systems use techniques such as:

- **Read-index / read barrier:** the leader verifies leadership and committed index with a quorum, waits for local state to apply up to that index, then reads.
- **Lease-based reads:** uses a leader lease and bounded clock/time assumptions in the protocol to skip quorum round trips on each read.
- **Log-based reads:** orders reads through the consensus log or an equivalent synchronization mechanism.
- **Follower linearizable reads:** followers forward or verify reads via the consensus path or wait to apply a valid read-index, if supported by the engine.

### 8.1. Conceptual Read-Index Model

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant Q as Quorum peers
    C->>L: Linearizable read(x)
    L->>Q: Verify leadership / read barrier
    Q-->>L: Quorum confirmation
    L->>L: Determine committed index to observe
    L->>L: Wait applied index >= read index
    L-->>C: Read x from applied state
```

This diagram does not mandate the exact RPC sequence of every consensus implementation. Yet it shows **the hard problem is proving no newer leader has committed writes the reader would miss**.

### 8.2. Read Leases Carry Specific Assumptions

Lease-based reads can be faster by avoiding quorum round trips on reads, yet must account for:

- Clock drift and clock-rate bounds.
- Leader terms/epochs.
- Heartbeat loss and expiration.
- Long process pauses (e.g., GC pauses).
- Network partitions.
- In-flight operations.
- Node restarts and state recovery.

Never copy a naive `now < leaseExpiry` check using a client clock to invent your own strong read.

### 8.3. Quorum Reads Are Not Simply "Take a Majority and Done"

A quorum read protocol must pick the right committed version and handle concurrent writes, stale membership, and replication/repair per contract. Simply fetching 2/3 values and taking the largest timestamp does not prove linearizability across all failure scenarios.

## 9. Quorum Read/Write Formula and Its Limits

In a simple replicated key–value model:

- \(N\): number of participating replicas.
- \(R\): number of replicas read to produce a result.
- \(W\): number of replicas required to acknowledge a write.

A commonly cited intersection condition:

\[
R + W > N
\]

Example:

\[
N=3,\quad R=2,\quad W=2
\]

The two sets share at least one replica if both are subsets of the same stable set of three replicas.

### 9.1. Why Is Intersection Useful?

Suppose write \(x=108\) is acknowledged by B and C. A read quorum of A and B encounters at least one replica (B) holding that record, assuming no other anomalies.

### 9.2. Why Is It Still Insufficient to Claim Linearizability?

You must also account for:

- Concurrency: two in-flight writes may lack a single agreed order.
- Version/timestamp ordering and winner selection rules.
- Sloppy quorums/hinted handoff: actual quorums may fall outside the home replica set.
- Failures between reads and repairs.
- Membership changes and node replacements.
- Single-item vs. multi-item reads/writes.
- Engine-specific read repair, anti-entropy, and consistency guarantees.
- Whether replicas return received-but-uncommitted data.
- Conditional writes/transactions for business invariants.

**Quorum intersection is a necessary mathematical property in many protocols, not a complete proof of distributed transactions.**

### 9.3. Leaderless Differs from Leader–Follower

In Cassandra, a coordinator contacts replicas per consistency level; the coordinator **is not automatically a partition leader**. Therefore "read leader vs. follower" translates to "read at which consistency level, via which coordinator/replicas?" rather than misusing primary/secondary terms.

## 10. Selecting Replicas Based on Minimum Version

One way to preserve **read-your-writes** and **monotonic reads** is for the client/session to carry a **watermark**: the minimum version a read result must meet.

Example:

```json
{
  "resourceId": "profile:U42",
  "minVersion": "108",
  "scope": "profile:U42"
}
```

The router receives:

```text
GET profile:U42 with minVersion=108
```

It can:

1. Find a follower that has applied version ≥108.
2. If a suitable follower exists, serve immediately.
3. If not yet caught up and deadline remains, wait up to a bound.
4. If policy allows, route to the authoritative/leader read path.
5. If still unmet, return an error or undetermined status per API contract; **never return version 107 pretending the requirement was met**.

### 10.1. Diagram

```mermaid
flowchart TD
    A["GET with minVersion=108"] --> B{"Nearby replica has appliedVersion >=108?"}
    B -->|Yes| C["Read from nearby replica"]
    B -->|No| D{"Deadline remaining to wait?"}
    D -->|Yes| E["Bounded wait/catch-up"]
    E --> B
    D -->|No| F{"Authoritative read path satisfies contract?"}
    F -->|Yes| G["Reroute/read leader with proper barrier"]
    F -->|No| H["Fail closed / return requirement-unmet status"]
```

### 10.2. Versions Must Have the Right Scope

Some versions are only comparable **within the same partition/aggregate/shard**:

```text
profile:U42 -> version 108
orders:O99  -> version 311
```

Do not infer that order version 311 is newer than profile version 108 on a global clock. For sessions spanning multiple partitions, you need **vector/session tokens** or DB-supported causal/transaction snapshots.

### 10.3. A Watermark Is Not an Arbitrary Client Token

If a client sends `minVersion=999999999999`, a router without bounds could hang forever. You must:

- Validate scope and format.
- Enforce deadlines/maximum waits.
- Bound token size.
- Ensure tokens represent actual system-recognized checkpoints.
- Authenticate or avoid trusting client tokens for security/cost decisions.
- Never treat a raw millisecond timestamp as a commit index.

### 10.4. Session Tokens Do Not Replace Authorization

A client carrying a watermark for a record does not imply permission to read that record. Authorization must be checked separately against sufficiently fresh policy data.

## 11. Java Pseudocode: Version-Aware Read Routing

The following example illustrates **application-layer decision logic**, not a driver for a specific product. A real implementation must use the database's version/metadata APIs rather than trusting an unreliable cache for applied indexes.

```java
import java.time.Duration;
import java.util.List;
import java.util.Optional;

record ReadRequest(
    String resourceId,
    long minimumVersion,
    Duration deadline
) {}

record ReadResult(
    String resourceId,
    long version,
    String payload,
    String source
) {}

interface ReplicaReader {
    String name();

    // Version already applied and servable on this read path.
    long appliedVersion(String resourceId);

    // Read with conditional/version check in the right consistency domain.
    Optional<ReadResult> readAtLeast(
        String resourceId,
        long minimumVersion
    );
}

interface AuthoritativeReader {
    // Must use a sufficiently strong protocol if the API requires linearizability.
    ReadResult readWithRequiredConsistency(
        String resourceId,
        long minimumVersion
    );
}

final class ReadRouter {
    private final List<ReplicaReader> followers;
    private final AuthoritativeReader authority;

    ReadRouter(
        List<ReplicaReader> followers,
        AuthoritativeReader authority
    ) {
        this.followers = followers;
        this.authority = authority;
    }

    ReadResult read(ReadRequest request) {
        if (request.minimumVersion() < 0) {
            throw new IllegalArgumentException("Invalid version");
        }

        // Illustrative example: pick a replica that has caught up.
        for (ReplicaReader replica : followers) {
            if (replica.appliedVersion(request.resourceId())
                    < request.minimumVersion()) {
                continue;
            }

            Optional<ReadResult> value =
                replica.readAtLeast(
                    request.resourceId(),
                    request.minimumVersion()
                );

            if (value.isPresent()
                    && value.get().version() >= request.minimumVersion()) {
                return value.get();
            }
        }

        // Production: enforce deadlines, retry budgets, and route health checks.
        // Never silently return a stale copy when the session requires a newer version.
        ReadResult result = authority.readWithRequiredConsistency(
            request.resourceId(),
            request.minimumVersion()
        );

        if (result.version() < request.minimumVersion()) {
            throw new IllegalStateException(
                "CONSISTENCY_REQUIREMENT_NOT_MET"
            );
        }
        return result;
    }
}
```

### 11.1. Why Check Version Inside `readAtLeast`?

A health cache might report a follower reached version 108, while the actual read returns stale data due to:

- Metadata updating ahead of the state machine.
- The read hitting a different snapshot.
- The router targeting the wrong shard.
- The replica restarting or rolling back.
- Multiple cache layers inside the API.

Hence `appliedVersion` is only a hint without a contractual guarantee; **the read operation itself must validate the returned result**.

### 11.2. Real Waiting Is Omitted in This Example

To keep code concise and readable, the snippet omits bounded waiting and deadline enforcement. Production routing must budget timeouts, cancel expired reads, jitter retries, apply admission control, and ensure fallbacks never weaken consistency promises.

### 11.3. What If There Is No Version Field?

You may have to rely directly on database primitives:

- Driver-supported causal sessions.
- Strong/linearizable read APIs.
- Appropriate read concern/read consistency levels.
- Quorum read protocols.
- Transaction snapshots/read-at-timestamp.
- Reads from an authoritative owner with proper conditions/leases.

**Never add an `updatedAt` field and treat it as a global version** when clocks and concurrency lack guarantees.

## 12. Comparing Three Read Policies

An API may define three classes of read paths:

| Policy | Read Path | Advantages | Limitations |
|---|---|---|---|
| **AUTHORITATIVE** | Leader/quorum read with strong protocol | Fresh and accurate per contract | Latency/availability/coordination |
| **SESSION_FRESH** | Follower meeting watermark, authority fallback | Read-your-writes, monotonic reads, offloads leader | Requires session/version support |
| **EVENTUAL_FAST** | Nearby replica/cache per policy | Low latency, high read scale | May return stale data; restrict usage |

### 12.1. Example API Contract

```yaml
endpoint: GET /v1/profiles/{userId}
read_policy: SESSION_FRESH
session_min_version: from_previous_write
on_replica_lag: wait_bounded_then_authoritative
max_wait_ms: 200
on_unavailable: return_503_or_consistency_error
authorization: always_required
```

This is an **illustrative application specification**, not a universal NoSQL config file.

### 12.2. Choose Policy per Request, Not App-Wide

Product pages can use `EVENTUAL_FAST`; payment confirmation pages use `AUTHORITATIVE`; post-edit profile screens use `SESSION_FRESH`.

One cluster can serve all three simultaneously if the database and router support them.

## 13. Fresh Reads: Linearizable Does Not Mean Multi-Record Snapshot

Consider two records:

```text
Account A: balance=100
Account B: balance=0
```

A transfer commits A=70 and B=30 in one transaction. An API executes:

```text
GET A from leader
GET B from follower
```

Without a consistent snapshot/transactional read across both requests, it may see A=70 and B=0, even though each read was valid at different instants under its own contract.

### 13.1. Distinguish Three Problems

1. **Freshest single key:** reading the latest version of one object.
2. **Consistent multiple keys:** reading a snapshot preserving cross-record invariants.
3. **Safe read-modify-write:** validating a predicate and writing under sufficient isolation.

You cannot simply point both reads at the leader and assume serializable isolation. When cross-record snapshots are needed, use transaction/read-concern APIs or aggregate design.

### 13.2. A Snapshot Can Be Stale Yet Consistent

A financial report needing point-in-time alignment may prefer snapshot version 100 even when the latest state is 105. That can be the right choice; "absolute latest" is not always better than "consistent at one point in time."

### 13.3. Reading Follower to Decide Then Writing Leader Still Races

Example:

```text
Read stock from follower -> stock=1
Insert confirmed order at leader
```

Even if the follower was completely caught up when read, another buyer can claim the last unit between the two steps. You need an **atomic conditional decrement/transaction**, not just a strong read.

## 14. Leader Failover and Read Path Transitions

Timeline:

```text
t0  A is leader, B/C are followers.
t1  A is isolated from B/C.
t2  B/C elect a new leader via quorum.
t3  B commits version 109.
t4  GET request reaches old A.
t5  A only sees version 108.
```

A read path requiring linearizability must prevent old A from successfully returning 108 if 109 committed before the GET started.

### 14.1. Rerouting

Clients/routers must know:

- Which protocol establishes the new leader.
- Whether to retry on `NOT_LEADER` errors.
- Whether a request started on the old leader caused side effects.
- Deadlines and retry budgets.
- Whether reads target the right shard/tenant replica.

### 14.2. Topology Caches Can Lag

SDKs or load balancers commonly cache membership and leader metadata. After failover, this cache can briefly be wrong. Systems should handle redirects/topology refreshes and fail rather than guessing authority.

Never treat DNS or a "TCP port open" health check as proof that a node is authorized to serve linearizable reads.

### 14.3. Reading When No Leader Exists

If the protocol requires a leader/quorum for strong reads:

- Wait up to a bound for leader election.
- Return an error if recovery misses the deadline.
- Serve stale follower reads **only for APIs that explicitly permit weaker guarantees**.

Never silently downgrade a financial endpoint from strong read to eventual read just because the primary is unavailable.

## 15. Network Partitions and Minority Reads

With three nodes A | B,C:

```text
A isolated: 1 replica
B,C:        2 replicas
```

Under majority consensus for a key, B,C can keep making progress with a valid leader; A cannot confirm new quorum state. Still, A may retain local data and serve stale reads if the protocol/application permits.

### 15.1. Requests Reaching A Must Decide

- Wait for quorum/leader recovery for strong reads.
- Reroute to B,C if a path exists.
- Return an error rather than insufficiently fresh data.
- Return local data labeled stale **if the API permits and security is preserved**.

### 15.2. CAP Does Not Mean "Follower Reads Are AP"

The CAP theorem addresses formally defined properties under partitions. Local stale reads are one consistency trade-off; leader reads may block or reject in a minority; **the specific product and operation** dictate exact behavior.

One API may always permit stale product catalog reads while rejecting permission/inventory reads when authority cannot be verified.

## 16. Freshness: Measurable Time, Versions, and Bounds

"Follower lag is 5 seconds" sounds clear, yet ask **measured from where?**

### 16.1. Types of Lag Metrics

- **Log-index apply lag:** leader committed 10,000, follower applied 9,990; behind by 10 entries in that partition.
- **Source timestamp lag:** timestamp of applied point vs. a trusted source reference.
- **Observed transport lag:** delay until messages arrive.
- **End-to-end visibility lag:** time from write ACK until the follower's read path exposes the value.
- **Snapshot staleness:** gap between snapshot time and current time under a defined clock/protocol.

These figures **are not equivalent**.

### 16.2. Log Entry Counts Do Not Convert Directly to Seconds

A log might ingest 100,000 entries/second at peak and 10 entries/second when idle. "100 entries behind" means completely different durations. If an API needs a 2-second bound, measure time properly and verify it.

### 16.3. Client Timestamps Can Be Wrong

Mobile clients can be skewed by 10 minutes. Setting `updatedAt=Date.now()` and using it to judge follower freshness leads to bad choices. Use database/server commit metadata or logical versions with clear contracts.

### 16.4. Percentiles Matter

A follower with 20 ms p50 lag yet 8 s p99 lag breaks the "saved and immediately visible" UX for a slice of users. Measure:

- p50/p95/p99 lag.
- Maximum lag and staleness duration.
- Breakdown by shard, region, and tenant.
- Lag under write peaks, compaction, snapshots, and repairs.
- Rate of reads failing to meet watermarks before deadline.

## 17. Read Routing and Cross-Region Latency

Suppose a user is in Ho Chi Minh City while the authoritative leader sits in a more distant region than a local follower. Round-trip latency to the two can differ significantly depending on the network.

A policy might choose:

- **Nearest follower:** low latency, higher staleness.
- **Leader:** fresher on guaranteed read paths, higher WAN RTT.
- **Follower meeting session watermark:** balances freshness and latency.
- **Read quorum:** coordinates multiple replicas; latency can be governed by slow nodes or quorum members.
- **Cached snapshot:** very fast, subject to TTL/invalidations.

Do not estimate latency purely from region names. Measure actual RTT from real client/workload locations.

### 17.1. Hypothetical Performance Comparison

| Config | p95 Read Latency | Stale Rate vs. Session Requirement | Read Load on Leader |
|---|---:|---:|---:|
| Leader read with barrier | 45 ms | 0% per measured contract | 100% |
| Local eventual follower | 8 ms | 4% | 0% |
| Version-aware follower + fallback | 18 ms | 0% per watermark | 12% |

These are **hypothetical numbers** for learning comparison, not benchmarks of any product. Stale rates must be measured against the contract; if leader reads lack barriers, this table no longer holds.

### 17.2. Do Follower Reads Actually Reduce Load?

In some databases, followers are simultaneously applying writes, building indexes, running backups, or compacting. Pushing heavy analytical reads onto followers can:

- Slow down replication apply.
- Increase memory/page-cache contention.
- Drive heavy disk I/O.
- Make the follower itself even staler.
- Threaten write concerns or failover readiness if replicas fall behind.

It is not free. Monitor CPU, IOPS, apply queues, and read throughput on every node.

## 18. Read-Your-Writes and Session Stickiness

A simple approach pins a user's session to one replica/region after a write. Yet sticky routing has limits:

- The pinned replica can fail.
- Sessions switch devices or networks.
- Applications have multiple backend services sharing the DB.
- Users may read via CDNs or separate search indexes.
- Leader failovers invalidate routing targets.

To preserve correctness across failovers, **data-layer session tokens/watermarks** are generally clearer than hostname-based sticky cookies.

### 18.1. Write Returns a Version

```http
PATCH /v1/profile
Content-Type: application/json

{
  "displayName": "Mai"
}
```

```json
{
  "status": "UPDATED",
  "resourceId": "profile:U42",
  "version": "108",
  "sessionToken": "opaque-token-from-service"
}
```

Next request:

```http
GET /v1/profile
X-Min-Read-Version: 108
```

The server must validate token scope and provenance; if opaque tokens carry sensitive details, avoid logging or exposing them carelessly in public URLs.

### 18.2. When Users Switch Devices

A session token kept only in Tab A's RAM will not reach Device B. If cross-device read-your-writes is required, persist the commit watermark per user/account or route critical screens through strong reads.

### 18.3. Do Not Equate Sessions with Transactions

A causal session orders reads/writes within a session, yet does not turn a read-modify-write across two items into a serializable transaction.

## 19. MongoDB: readPreference, readConcern, and writeConcern

MongoDB replica sets are a clear example of a primary–secondary model. Always consult docs for your exact server and driver versions.

### 19.1. Read Preference Selects Nodes

Common options:

- `primary`: prefers reading primary (common default).
- `primaryPreferred`: primary if available, falls back to secondary per contract.
- `secondary`: reads from secondaries.
- `secondaryPreferred`: prefers secondaries, falls back to primary.
- `nearest`: selects based on latency/tags and driver topology rules.

**Read preference is not a consistency level.** Selecting `nearest` does not mean "freshest data"; selecting `primary` does not automatically equal `linearizable` readConcern.

### 19.2. Mongo Shell Secondary Read Example

```javascript
const secondaryConn = db.getMongo();
secondaryConn.setReadPref("secondary");

const result = db.profiles.find(
  { _id: "U42" },
  { _id: 1, displayName: 1, updatedAt: 1 }
).limit(1);
```

This illustrates reading from a secondary via shell/driver APIs. In real apps, `readPreference` can be configured at client, database, collection, or operation scope; ensure compatibility with shell/driver APIs and session/transaction constraints.

Secondary reads may be stale. If no eligible secondary exists, `secondary` mode may error instead of falling back to the primary.

### 19.3. Majority Reads Are Not Linearizable Newest Reads

`readConcern: "majority"` aims to read data committed under the deployment's majority semantics. Yet a majority-committed snapshot may not reflect **the newest real-time state**; distinguish it from linearizable read requirements.

`readConcern: "linearizable"` is a specialized mode for supported reads with routing and performance constraints. Do not use it on secondaries.

Illustrative `runCommand` requesting a linearizable read from primary:

```javascript
db.runCommand({
  find: "profiles",
  filter: { _id: "U42" },
  limit: 1,
  readConcern: { level: "linearizable" },
  maxTimeMS: 2000
});
```

Verify deployment and operation support; this read concern does not replace multi-document transactions.

### 19.4. Majority Write Followed by Causal Session Read

MongoDB provides **causally consistent sessions** per driver/server contracts. Causal/session guarantees come with specific read/write concern and session-usage rules.

Conceptual Node.js example:

```javascript
const session = client.startSession({
  causalConsistency: true
});

try {
  const profiles = client
    .db("shop", { readConcern: { level: "majority" } })
    .collection("profiles");

  await profiles.updateOne(
    { _id: "U42" },
    { $set: { displayName: "Mai" } },
    {
      session,
      writeConcern: { w: "majority" }
    }
  );

  const profile = await profiles.findOne(
    { _id: "U42" },
    {
      session,
      readPreference: "secondary",
      readConcern: { level: "majority" }
    }
  );

  console.log(profile);
} finally {
  await session.endSession();
}
```

The goal is demonstrating shared session + aligned read/write concerns. Exact behavior/options depend on Node.js driver version, MongoDB server, topology, and feature support. In practice, configure `readConcern` on collection/client/session per your version's docs and **verify the session tracks the needed operation time**.

### 19.5. Causal Sessions May Wait on Secondaries

If a client demands reads at least as fresh as the newly ACKed write's operation time, a lagging secondary may wait to catch up or time out. Enabling causal consistency does not guarantee secondary reads are always fast and available.

### 19.6. Transactions and Read Preference

Multi-document transactions impose specific routing/`readPreference`/`readConcern` requirements and generally forbid arbitrary secondary reads. Check session/transaction documentation rather than assuming secondary queries inside transactions are valid.

### 19.7. Failover Considerations

Weakly ACKed writes can be rolled back under the failure model when primary changes. If the app requires ACKed writes to survive failover, choose proper write concern/durability rather than relying solely on primary reads.

## 20. DynamoDB: Strongly Consistent vs. Eventually Consistent Reads

Amazon DynamoDB abstracts internal replica topology, so applications rarely pick "primary IP vs. secondary IP." Instead, the API exposes read modes.

### 20.1. Base Tables and LSIs

Where supported, `GetItem`, `Query`, or `Scan` can set `ConsistentRead = true` for strongly consistent reads on base tables and Local Secondary Indexes (LSIs).

AWS SDK for Java v2 example:

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import java.util.Map;

public class ProfileStrongRead {
    public static void main(String[] args) {
        try (DynamoDbClient dynamo = DynamoDbClient.create()) {
            GetItemRequest request = GetItemRequest.builder()
                .tableName("Profiles")
                .key(Map.of(
                    "userId", AttributeValue.builder()
                        .s("U42").build()
                ))
                .consistentRead(true)
                .build();

            GetItemResponse response = dynamo.getItem(request);
            System.out.println(response.item());
        }
    }
}
```

This is a request example omitting production credentials, region config, retries, schema setup, and error handling.

### 20.2. GSIs Do Not Share the Same Strong-Read Behavior

DynamoDB Global Secondary Indexes (GSIs) under standard contracts provide **eventually consistent reads** and do not support `ConsistentRead=true` on GSIs. LSIs differ from GSIs.

Hence:

```text
Put order into base table -> ACK
Query GSI by status immediately -> may not see order yet
```

A GSI query missing the order **does not prove the base-table write failed**.

To verify a newly written order, read by authoritative key on the base table with appropriate consistency rather than treating a GSI as a commit oracle.

### 20.3. Multi-Region Is Not One Single Mode

DynamoDB offers global tables/multi-region capabilities with consistency modes varying by feature and version. Do not extrapolate from GSI docs or an eventual global-table example that **all** multi-region deployments share one guarantee, nor turn a single-region strong read into global serializability across all paths.

In multi-region workloads, inspect the exact enabled mode, APIs, tables, indexes, and write conflict semantics.

### 20.4. Conditional Read-Modify-Write

A strong read may observe `inventory=1`, yet another buyer can still purchase before your update runs. Inventory invariants require `ConditionExpression` or transactions on write.

Choosing strong reads does not replace atomic check-and-write.

## 21. Cassandra: Coordinators and Replicas Instead of Primary/Follower

Apache Cassandra typically uses replication **without a single fixed primary–secondary leader per partition**. A request enters a **coordinator**, which contacts replicas per consistency level.

### 21.1. Common Consistency Levels

- `ONE`: requires response from one eligible replica.
- `QUORUM`: requires a quorum of replicas across topology.
- `LOCAL_QUORUM`: quorum within the local datacenter per semantics.
- `ALL`: requires all eligible replicas.
- Other levels vary by read/write, local/each quorum, and version.

With RF=3 and read CL=ONE, results can come from a replica lagging behind a recent write that reached other replicas.

### 21.2. Java Example with DataStax/Apache Cassandra Java Driver 4.x

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public class ReadOrder {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder().build()) {
            SimpleStatement statement =
                SimpleStatement.builder(
                    "SELECT status, total_minor FROM "
                    + "shop.orders_by_id WHERE order_id = ?"
                )
                .addPositionalValue("O42")
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM
                )
                .build();

            session.execute(statement).one();
        }
    }
}
```

This example depends on real connection, schema, and driver config. Its purpose is showing consistency is chosen **per operation**, not by designating one replica as a "leader read."

### 21.3. R + W > RF Does Not Automatically Make Linearizable Transactions

Quorum configs support read/write intersection; yet Cassandra involves timestamp ordering, concurrent writes, hinted handoff, read repair, tombstones, and its own mechanisms.

When compare-and-set/uniqueness on a key requires stronger guarantees, look at **lightweight transactions (LWT)** within their supported scope/consistency. Changing `ONE` to `QUORUM` does not protect a multi-step "read balance then write two records" flow against races.

### 21.4. LOCAL_QUORUM and Multi-Region

`LOCAL_QUORUM` requires quorum only within the corresponding datacenter, not that all regions have applied changes. During a WAN partition, local reads may keep working while visibility of remote writes depends on model, consistency, and replication.

### 21.5. Read Repair and Tombstones

A read may trigger or benefit from replica comparison/repair depending on version. Yet the existence of read repair in an engine/version is not a promise that every read sees the latest data immediately. Deletions also depend on tombstone/repair windows; long-stale replicas can cause issues if mismanaged.

## 22. Redis: Reading Primary vs. Replica

Redis is commonly deployed with a primary and replicas. Replication is typically asynchronous by contract; replicas can serve reads yet return data not yet received from the primary.

### 22.1. A Cache Scenario

```text
SET user:U42:name "Mai" -> primary ACK
GET user:U42:name     -> replica returns "An"
```

If an app uses Redis as a profile cache, this produces the "saved and saw old name" UX. You can read primary after writes, invalidate caches appropriately, or attach versions.

### 22.2. Reading from Replicas in Redis Cluster

Certain client/Redis Cluster modes permit replica reads with appropriate config/commands, such as `READONLY` on connections routed to replicas. Verify API and command support against exact version, topology, and client.

### 22.3. WAIT and Replication ACK

Redis provides `WAIT` to wait for a number of replicas to acknowledge writes per Redis semantics. This **does not turn Redis into a consensus database**, does not make reads from every replica linearizable, and does not prove writes cannot be lost across all failover/durability modes.

### 22.4. Never Use Stale Replicas to Allocate Strict Quotas

A worker reading `stock=1` from a Redis replica and creating an order elsewhere can oversell. You need an authoritative conditional mutation/transaction against the source-of-truth contract.

Redis replicas work well for less sensitive caches; decisions on inventory, tokens, or access control require stronger guarantees.

## 23. etcd and Consensus Systems: Linearizable vs. Serializable Reads

etcd uses consensus to manage KV state. It typically distinguishes reads:

- **Linearizable read:** guarantees results do not violate the real-time order of committed writes per protocol.
- **Serializable read:** served from a member's local state and may therefore lag behind the newest committed state.

### 23.1. "Serializable" Must Be Read in etcd's Documentation Context

In some DBMSs, "serializable transaction" is a very strong isolation level. In **etcd RangeRequest serializable**, however, the term denotes a local read path that may be stale relative to the quorum.

**Never equate etcd's `serializable` read option with a linearizable read or a serializable multi-record ACID transaction in another database.**

### 23.2. Follower Reads Can Still Be Strong If Coordinated

A follower need not always return local state: it can forward/verify reads via the consensus path, or wait for state to apply up to a valid read-index if supported by the engine.

Hence **the node receiving the request** does not always dictate **consistency semantics**; sometimes the follower is merely an entry point.

### 23.3. Minority Partitions

A member in a minority partition can keep serving local serializable reads per contract, yet cannot serve fresh linearizable reads without contacting a quorum. Under suitable configs and modes, strong reads time out or fail.

### 23.4. Coordination State Has Different Needs from Catalog Data

etcd often stores configs, locks/leases, and leader elections. Stale reads of lock ownership or permission configs can cause dangerous side effects if used directly to authorize writes. When fencing is needed, target mutations must validate generation/epoch tokens rather than trusting a stale local read from the coordination store.

## 24. Query Engines, Search Indexes, and Caches Can Lag Even When DB Reads Are Strong

An API can span multiple data paths:

```text
Authoritative NoSQL table
      |
      +--> Secondary index
      |
      +--> Search index
      |
      +--> Redis cache
      |
      +--> Materialized view
      |
      +--> Analytics pipeline
```

If an app says "read leader" while the request actually hits an unrefreshed search index, results stay stale. Know each endpoint's **data lineage**.

### 24.1. GSIs and Materialized Views

An asynchronously maintained secondary index may miss a new record even after the source table commits. Never query an index to verify whether a write succeeded unless the consistency contract permits it.

### 24.2. Search Refresh

A search engine has its own refresh/indexing interval and near-real-time mechanics. An ACK on the source DB does not make a search query find the record instantly.

### 24.3. Cache Invalidation

Reading a nearby cache saves RTT, yet requires defining:

- Maximum TTL.
- Invalidation on write.
- Whether stale-while-revalidate is allowed.
- Version keys or ETags.
- Cache-bypass rules for security/financial state.
- Stampede protection when the source is unavailable.

### 24.4. Two-Tier Consistency Diagram

```mermaid
flowchart TD
    A["API needs fresh data"] --> B{"Is the read source primary data?"}
    B -->|Yes| C["Select DB read consistency"]
    B -->|No| D["Index/cache/projection freshness contract"]
    C --> E["Validate read result"]
    D --> F{"Sufficiently fresh?"}
    F -->|Yes| E
    F -->|No| G["Fallback to authority / wait / reject"]
```

## 25. When to Prefer Leader/Quorum Reads

Situations commonly requiring stronger guarantees:

- Confirming a recently committed payment status.
- Reading available balance for subsequent decisions.
- Checking access permissions right after revocation.
- Checking state of an exclusive reservation.
- Querying the outcome of a timed-out operation that might have committed.
- Fetching current version before a conditional state transition.
- Reading guard/lease generations for write authority.
- Verifying a critical data deletion has taken effect.

Note: **strong reads may still need atomic writes** for invariants. For example, reading a balance does not keep it unchanged while another request transfers funds.

### 25.1. Can Leader Load Be Reduced Without Breaking the Contract?

Possibly, depending on the engine:

- Followers serving reads via read-index/quorum barriers.
- Session-aware follower reads once caught up to watermark.
- Caching versioned immutable objects.
- Read replicas enforcing DB-guaranteed bounded staleness.
- Separating analytical list queries from state-verification paths.

Each option must be verified for consistency, latency, throughput, and failure modes.

## 26. When to Prefer Follower/Local Reads

Examples that frequently tolerate staleness:

| Workload | Typical Freshness Consideration | Follower Benefit |
|---|---|---|
| Product catalog | Few seconds stale may be fine per policy | Cuts latency and primary load |
| Post feeds | Briefly missing brand-new posts acceptable | Scales read-heavy traffic |
| Analytics dashboards | Uses watermarks/refresh timestamps | Offloads batch scans from leader |
| Long-term order history | Immediate post-update reflection unnecessary | Offloads list queries |
| Periodic reports | Fixed cutoff/snapshot | Fits batch-reading replicas |
| Log/telemetry exploration | Ingestion lag SLA | Read-heavy exploration |
| Static content cache | TTL/ETag | Locality and bandwidth |

Yet within the same app, **the post-checkout order detail screen** may need fresher reads than **the general history page**.

### 26.1. Follower Reads for Backups/Analytics

A dedicated analytics follower isolates heavy scans from the leader. However, backups/analytics can induce lag; monitor compaction, replication queues, read throughput, and snapshot consistency.

### 26.2. "Nearest Replica" Is Not Always Cheapest

A geographically close replica overloaded with CPU/disk contention can be slower than a farther node. Drivers can select by RTT, health, tags/region, and freshness watermarks. Do not route purely by geography while ignoring metrics.

## 27. Bounded Staleness: How to Set Thresholds

Suppose a dashboard tolerates data at most 10 seconds old.

To enforce that SLA, you need:

- A reliable source reference to know the latest event.
- The timestamp/version the follower has applied.
- A way to measure the delta without depending on unboundedly skewed clocks.
- Wait, fallback, or error behavior when the bound is exceeded.
- Metrics proving p99 and max lag under failure scenarios.

### 27.1. Do Not Rely Only on Health Checks

A health endpoint may report `UP` while a follower lags by 2 minutes. For bounded-staleness reads, routers must inspect replication status or applied watermarks, not just TCP reachability.

### 27.2. Measure via End-to-End Canaries

You can write test records with operation IDs through the authoritative path and poll followers until the version appears. That measures **write-ACK-to-read-visible lag** using one consistent observer clock, avoiding server clock skew.

Run canaries with tight control so they do not add unnecessary production load or cost.

### 27.3. Do Not Block Every Read When SLA Allows Staleness

If a dashboard tolerates 30-second-old data, forcing quorum waits on every read adds latency with zero business value. Match guarantees to real requirements.

## 28. Retries, Timeouts, and Ambiguous Read Outcomes

### 28.1. Read Timeout Does Not Prove a Key Is Missing

A client timing out while reading a follower may be hitting a slow replica or partition. Never return `404 Not Found` merely because no response arrived; return 404 only when the database confirms non-existence under valid read semantics.

### 28.2. Retries Can Switch Replicas

Attempt 1 hits follower B; attempt 2 hits follower C. Without a watermark, attempt 2 can return an **older** version than attempt 1.

If the API promises monotonic reads, propagate the session lower bound across retries and routing.

### 28.3. Exceeding Deadlines

When a replica has not reached `minVersion`:

- Wait up to a bound.
- Fall back to an authoritative read.
- If impossible, return `503`/consistency-not-met per API contract.
- Never silently weaken guarantees.
- Never hold requests indefinitely and exhaust queues.

### 28.4. Retries Do Not Replace Transactions

A failed strong read can be retried; yet in a read-modify-write, multiple clients observing the exact same latest state still race before writing. Use conditional writes or transactions per invariant.

## 29. Designing Clear API Contracts

### 29.1. Potentially Stale Read

```http
GET /v1/catalog/P42
```

```json
{
  "productId": "P42",
  "title": "Notebook",
  "priceMinor": 45000,
  "readConsistency": "EVENTUAL",
  "dataVersion": "catalog-P42-v19",
  "mayBeStale": true
}
```

Labels must reflect reality; if exact versions are unavailable, never fabricate fake versions to look trustworthy.

### 29.2. Reading At Least the Just-Written Version

```http
GET /v1/profiles/U42
X-Min-Read-Version: 108
```

```json
{
  "userId": "U42",
  "displayName": "Mai",
  "version": 108,
  "readConsistency": "SESSION_FRESH"
}
```

If unmet, the API should report insufficient freshness rather than returning version 107 as if it succeeded.

### 29.3. Authoritative Read

```http
GET /v1/payments/P42?consistency=authoritative
```

```json
{
  "paymentId": "P42",
  "state": "AUTHORIZED",
  "committedVersion": "v41",
  "readConsistency": "AUTHORITATIVE"
}
```

The term `AUTHORITATIVE` must be defined concretely in documentation: linearizable, committed snapshot, or a specific DB-backed strong level. Never use an arbitrary label to claim every replica is instantly identical.

### 29.4. Never Let Callers Downgrade Sensitive Data

If a client passes `consistency=eventual` to an authorization check, the backend need not honor the downgrade. **Server safety requirements must override client latency preferences.**

### 29.5. Avoid Exposing Unnecessary Internal Topology

Public APIs can expose consistency categories and data versions without leaking hostnames, IPs, internal epochs, or keyspace topology when unnecessary. Internal audit/observability logs can retain routing details for debugging.

## 30. Managing Caches and In-Session Read Order

Suppose a user updates their profile; the authoritative DB holds version 108, yet an edge cache still holds 107.

If the client fetches the profile through the cache afterward:

```text
PATCH profile -> committed v108
GET profile via CDN -> cached v107
```

Even with leader reads at the DB tier, **the request never reached the DB**, so the read stays stale.

### 30.1. Mitigation Approaches

- Invalidate cache keys on write, accounting for invalidation propagation bounds.
- Versioned cache keys: `profile:U42:v108`.
- Bypass cache within the session after writes.
- Cache responses with ETags/versions and conditional validation.
- Carry a session watermark so caches serve only when `cachedVersion >= minVersion`.
- Use stale-while-revalidate **only when the contract allows**.

### 30.2. Deletes/Revocations Matter More Than Routine Updates

A user whose access was revoked must not keep accessing resources because an old permission cache entry has not expired its TTL. Security-sensitive decisions need authoritative checks or revocation mechanisms designed for the required consistency.

Do not apply catalog caching rules to authorization merely because both use GET.

## 31. Choosing Read Paths in Long-Running Business Workflows

An order saga has multiple states:

```text
PENDING -> INVENTORY_RESERVED -> PAYMENT_AUTHORIZED -> CONFIRMED
```

An overview dashboard can read an eventual projection. Yet a worker deciding whether to transition `PAYMENT_AUTHORIZED` to `CONFIRMED` must verify transition preconditions at the authoritative source and use conditional mutations/transactions.

### 31.1. Display Reads Differ from Decision Reads

| Read Purpose | Stale Risk | Recommended Design |
|---|---|---|
| Render order list | Missing latest state | Eventual/session-fresh per UX |
| Confirm newly received payment | False failure/success display | Authoritative read/status lookup |
| Decide stock deduction | Overselling | Conditional write/transaction instead of separate read |
| Keyword search for orders | Index lag | Eventual search with source verification when needed |
| Read audit ledger | Inaccurate financial reporting | Well-defined snapshot/consistency |
| Authorization decision | Security breach | Sufficiently fresh policy source and fail closed |

### 31.2. What If the Authoritative Source Is Temporarily Unavailable?

Return `PENDING_VERIFICATION` for unverified actions, or temporarily reject. Never use stale replicas to conclude strict preconditions hold.

## 32. Benchmarks: Measuring the Right Trade-Offs

A benchmark should compare at least:

1. Leader/quorum reads with true target guarantees.
2. Follower reads without watermarks.
3. Follower reads with session watermarks and bounded waits.
4. Follower reads with fallback to authority on lag.
5. Cache/index reads if the API exposes those paths.

### 32.1. Dataset and Workload

- Multiple shards/partitions with tenant skew.
- Small/large records and nested payloads.
- Production-like read/write ratios.
- Write bursts alongside background compaction/index builds.
- Cross-region latency, packet loss, and failovers.
- Same-session read-after-write flows.
- Multi-record snapshot report reads.
- Client retries and changing request routes.

### 32.2. Metrics

| Group | What to Measure |
|---|---|
| Latency | p50/p95/p99 read latency per policy and region |
| Throughput | RPS per replica, leader read share |
| Freshness | Version gaps, visibility lag, session watermark failures |
| Consistency | Reads returning versions below `minVersion` |
| Replication | Apply lag, pending log/queue depth, repair backlog |
| Routing | Leader/follower selection, fallback rate |
| Resources | CPU, IOPS, network, cache hit/miss |
| Availability | Timeouts/rejections when quorum or replicas drop |
| Failover | Election duration, stale-route duration |
| Business | Wrong state transitions, false missing records, stale authorization |
| Operations | Retry rates, unknown status lookups, reconciliation counts |

### 32.3. Hypothetical Results Table for Interpretation

| Option | p95 Read | Fallback to Authority | p99 Read Lag | Notes |
|---|---:|---:|---:|---|
| Leader read | 38 ms | — | N/A for follower | Leader absorbs all reads |
| Eventual follower | 9 ms | 0% | 3.2 s | Fails read-your-writes |
| Session-aware follower | 16 ms | 18% | 0 for session `minVersion` on success | Needs metadata/protocol |
| Follower, 200ms max wait | 24 ms | 6% | Per contract | Needs deadline & failure handling |

**Do not treat hypothetical figures as benchmarks of any specific NoSQL engine.** Actual numbers depend on hardware, partition count, networking, read concern, and workload.

### 32.4. Follower Reads Can Slow Followers Down Further

If a follower lags due to compaction, adding 10,000 RPS of analytical reads can worsen apply lag, forcing even more session reads to fall back. Any read-scaling evaluation must measure **system-wide feedback**, not single-query latency alone.

## 33. Deliberate Fault Testing

### Test 1 — Read-Your-Writes

1. Write profile version 108 and receive ACK per contract.
2. Immediately GET profile via another replica.
3. Repeat thousands of times with randomized routing.

**Expected:** if the API promises read-your-writes, every successful response must have version ≥108 or a valid newer version.

### Test 2 — Monotonic Reads When Switching Replicas

1. Read version 108 on B.
2. Route the next request to C still at version 106.
3. Inspect the result.

**Expected:** session-fresh must wait/reroute/reject rather than returning 106.

### Test 3 — Isolated Old Leader

1. A is leader, partitioned from B,C.
2. B,C elect a new leader and commit version 109.
3. Send a linearizable GET to old A.

**Expected:** A must not return version 108 as a linearizable success.

### Test 4 — Follower Has Log Yet Unapplied

1. Deliver log 109 to B while artificially delaying apply.
2. Session requests `minVersion=109`.
3. Send GET to B.

**Expected:** B must not return data 108 labeled as session-fresh.

### Test 5 — Read Quorum

1. Split RF=3 into A | B,C.
2. Attempt reads needing quorum CL/readConcern from both sides.
3. Observe timeouts, routing, and consistency.

**Expected:** only paths genuinely meeting conditions serve reads per contract; no silent consistency downgrade.

### Test 6 — Unknown Write Outcome

1. DB commits write; ACK to client is lost.
2. Client queries status from a lagging follower.
3. Follower does not see the write.

**Expected:** never conclude the write did not happen solely from a lagging follower read; verify via authoritative/idempotency protocols.

### Test 7 — GSI/Search Lag

1. Write order to base table.
2. Immediately query secondary index.
3. Observe visibility delay.

**Expected:** never conflate index lag with base write failure.

### Test 8 — Permission Revocation

1. Revoke access permissions on the authoritative store.
2. Replicas/caches have not seen the revocation yet.
3. Attempt to read sensitive data.

**Expected:** security policies prevent stale authorization from allowing unauthorized access.

### Test 9 — Failover After Weak ACK

1. Write under a weaker acknowledgment/durability mode.
2. Trigger failover before full replication.
3. Read from the new primary.

**Expected:** system/app handles the failure model accurately without promising unconfigured durability.

### Test 10 — Overloaded Follower

1. Run heavy scans on a follower.
2. Write continuously to the leader.
3. Measure apply lag and session fallback rate.

**Expected:** detect when read-scaling spikes lag and apply admission control or resource isolation.

## 34. Common Mistakes

| Mistake | Why It Is Wrong | Correct Approach |
|---|---|---|
| "Leader reads are always linearizable" | Old leaders can be stale; read paths need protocol guards | Use read barriers/leases/read concern per contract |
| "Followers are always wrong" | Many APIs tolerate lag or support strong follower reads | Choose per business semantics |
| "`ReadPreference=nearest` means newest" | It selects routing, not consistency | Separate routing from guarantees |
| "Write ACK means all replicas applied it" | ACKs have varying scopes | Understand commit/applied indexes and write concern |
| "Log entry received means readable" | Receipt ≠ applied/query-visible | Check applied watermarks and read conditions |
| "Majority reads are always linearizable latest" | Majority snapshots have different semantics | Read exact read-concern/protocol specs |
| "`R+W>N` proves serializability" | Only set intersection under fixed assumptions | Check version ordering and concurrency |
| "Strong read then blind write suffices" | Suffers TOCTOU races | Use conditional writes/transactions |
| "Session stickiness survives failover" | Replicas/leaders can change | Use session watermarks/causal tokens |
| "Versions on shard A compare directly to shard B" | Versions are scoped | Use vector/transaction tokens |
| "`updatedAt` is a reliable commit timestamp" | Clock skew and delayed apply | Use storage-protocol commit metadata |
| "GSI missing order means write failed" | GSIs can lag | Query authoritative base keys |
| "Cassandra has a primary per partition like MongoDB" | Leaderless coordinator model differs | Choose CL per operation |
| "Redis `WAIT` makes replica reads linearizable" | Replication ACK ≠ consensus | Check durability/failover semantics |
| "etcd serializable read is latest" | Local serializable reads can be stale | Choose linearizable reads when needed |
| "More read replicas are always better" | Heavy reads can lag followers | Measure apply backlogs and CPU/I/O |
| "100-entry lag equals 1-second lag" | Entry rates fluctuate | Measure visibility lag directly |
| "Healthy replica means fresh enough" | TCP health ignores apply lag | Use freshness probes/watermarks |
| "Follower timeout means key missing" | Timeout ≠ 404 | Classify errors properly |
| "Cache holds v108 so source DB holds v108" | Caches/projections have independent lifecycles | Verify against source of truth |
| "Downgrade strong reads silently when leader dies" | Breaks contract without notice | Wait/reroute/reject per policy |
| "Stale auth reads are fine just like catalogs" | Leaks data after revocation | Fail closed / authoritative policy |
| "Measure latency only" | Fast responses can return wrong versions | Measure consistency failures too |
| "Snapshots must be the newest state" | Snapshots can represent older points | Separate freshness from consistency |
| "All reads to the same DB reflect one instant" | Indexes/caches/replicas lag independently | Map the actual data path |

## 35. Practice Exercises

### Exercise 1 — Leader vs. Follower Choice

A system has leader A and followers B, C. A applied version 108, B=107, C=106. A user just wrote version 108 and received an ACK.

**Task:** for an API promising read-your-writes, which replica can immediately return current data given the info above? If you want to read from B, what must happen?

**Hint:** only A meets the version in this model; B needs to catch up to 108 or fall back. Do not assume A is linearizable purely because its local version matches; the protocol contract still applies.

### Exercise 2 — Read Routing and Monotonic Reads

First GET sees version 50 on B; second GET routes to C holding version 48.

**Task:** describe how to record the session watermark, router checks, and fallback if C does not catch up.

**Hint:** carry `minVersion` 50; wait, switch replicas, or reject as freshness unmet.

### Exercise 3 — Leader Partition

A is old leader; B,C elect a new leader and commit x=11. A still holds x=10.

**Task:** why is a local GET on A insufficient to promise linearizability? Describe what a read barrier or leader lease must verify.

**Hint:** verify the leader is still valid and local state has applied through the relevant commit index.

### Exercise 4 — Quorum

A key has RF=5, read quorum R=3, write quorum W=3.

**Task:** compute R+W and minimum intersection between the two quorums, then give at least three reasons you must still inspect the read/write protocol for linearizability.

**Hint:** \(3+3>5\), quorums overlap by at least one replica; version ordering, concurrent writes, and membership/repair still matter.

### Exercise 5 — DynamoDB

Base table `Orders` just received a `PutItem`. A GSI query by `status` does not see the record yet.

**Questions:** can you conclude `PutItem` failed? How do you verify the order by key? Does a GSI support `ConsistentRead=true` like the base table?

**Hint:** GSIs are eventual; use base-table `GetItem` with strong reads when needed.

### Exercise 6 — Cassandra

RF=3 in one datacenter; CL=ONE reads can see old versions, CL=QUORUM needs two replicas.

**Task:** explain availability impact during a 1|2 partition. Does CL=QUORUM alone protect a two-account money transfer?

**Hint:** the one-replica side cannot reach quorum; multi-key transactions/invariants require different primitives.

### Exercise 7 — MongoDB

A developer uses `readPreference=secondaryPreferred` and says "reads are still strong because `writeConcern=majority`."

**Task:** analyze how `readPreference`, `readConcern`, and `writeConcern` differ, and propose how to preserve read-your-writes.

**Hint:** majority write ACK does not force every secondary to apply immediately; use causal sessions/appropriate read concern or authoritative paths.

### Exercise 8 — Redis

Primary accepts `SET count=100` and ACKs; replica has not applied it. A replica GET returns 99.

**Task:** explain why this fits the replication model, when it is acceptable vs. unacceptable, and whether `WAIT` makes all replica reads linearizable.

**Hint:** no; application requirements and durability/failover semantics decide.

### Exercise 9 — Authorization

A user's access is revoked on the primary, yet a local follower has not seen the change.

**Task:** why is reading a stale follower for authorization dangerous? Propose fail-closed handling or a suitable token/revocation protocol.

**Hint:** stale authorization leaks restricted data; never reuse catalog read policies for permissions.

### Exercise 10 — Snapshots vs. Latest Results

A report needs order count and total revenue at a single point in time. A system runs multiple queries across different replicas.

**Task:** why is "send every query to primary" insufficient to guarantee all results share one snapshot? What mechanism should be chosen?

**Hint:** transaction/snapshot reads tied to a shared point in time; primary routing alone does not bind separate requests together.

### Exercise 11 — Read Cost

100,000 reads/second: 90% catalog tolerating staleness and 10% payment/status requiring strong confirmation.

**Task:** propose read routing to offload the leader, session conditions, and metrics to manage risk.

**Hint:** followers/caches for catalog, authoritative/appropriate consistency for payments; track p99 lag, fallbacks, and invariant failures.

### Exercise 12 — Chaos Test

Design a 3-replica test: leader A is isolated from B,C for 20 seconds. During that window, send writes to B,C and reads to A/B.

**Task:** define expected outcomes for linearizable reads vs. eventual reads; which metrics prove the system behaved right?

**Hint:** linearizable reads on A must never succeed with stale data, while eventual reads may be stale per contract; inspect operation histories and versions.

## 36. Checklist Before Configuring Replica Reads

### Business Specification

- [ ] Does the API require the newest data in real-time order?
- [ ] Are read-your-writes or monotonic reads required within a session?
- [ ] How much lag is acceptable, in seconds or versions?
- [ ] Is this read display-only or used to decide invariant-preserving mutations?
- [ ] Does the data carry financial, security, or authorization impact?
- [ ] Is a consistent snapshot across multiple records needed?

### Data and Topology Specification

- [ ] Is the system leader–follower, leaderless, multi-leader, or managed?
- [ ] What does read preference route, and what does read concern guarantee?
- [ ] Which durability/replication level does the write ACK correspond to?
- [ ] Do followers read applied state or merely received logs?
- [ ] What is the scope of versions/watermarks (key/shard/region)?
- [ ] Do indexes/caches/projections sit outside the source DB?
- [ ] Is there a leader/quorum fallback path when followers lag?

### Latency and Failures

- [ ] Are deadlines, bounded waits, backoff/jitter, and retry budgets defined?
- [ ] When quorum or leader is lost, does the API fail closed instead of serving silently stale data?
- [ ] Are leader failovers, stale routes, and unknown write commits handled?
- [ ] Can clients reach majority/authority after rerouting?
- [ ] Have replica lag and apply backlogs been measured under peak writes?
- [ ] Have non-monotonic reads across replica switches been tested?
- [ ] Have analytics reads been prevented from slowing down follower replication?

### Monitoring and Testing

- [ ] Measure p50/p95/p99 latency per read policy?
- [ ] Measure version gaps and p95/p99 visibility lag?
- [ ] Measure rate of reads returning versions below session watermarks?
- [ ] Measure fallback-to-authority rates and quorum timeouts?
- [ ] Chaos-tested leader partitions and failovers?
- [ ] Tested search/GSI/cache lag after writes?
- [ ] Tested authorization revocation while replicas lag?
- [ ] Audited read routing and source versions for incident forensics?

## 37. Official References

Consult **the exact database version, driver, deployment, and replication configuration**. Identical terminology across two products does not guarantee identical behavior.

- [MongoDB Replication](https://www.mongodb.com/docs/manual/replication/) — replica sets, primary/secondaries, and failover.
- [MongoDB Read Preference](https://www.mongodb.com/docs/manual/core/read-preference/) — replica selection modes.
- [MongoDB Read Concern](https://www.mongodb.com/docs/manual/reference/read-concern/) — majority, linearizable, snapshot, and limits.
- [MongoDB Write Concern](https://www.mongodb.com/docs/manual/reference/write-concern/) — ACK/durability semantics.
- [MongoDB Causal Consistency](https://www.mongodb.com/docs/manual/core/causal-consistency-read-write-concerns/) — sessions and read-your-writes per contract.
- [Amazon DynamoDB Read Consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html) — strong/eventual reads and GSI/LSI.
- [DynamoDB Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html) — multi-region replication and consistency modes.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — consistency levels, RF, repair, and LWT.
- [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — replica behavior and asynchronous replication.
- [Redis WAIT](https://redis.io/docs/latest/commands/wait/) — replica acknowledgments and limits.
- [etcd API Guarantees](https://etcd.io/docs/v3.5/learning/api_guarantees/) — linearizable and serializable reads in etcd terminology.
- [Raft: In Search of an Understandable Consensus Algorithm](https://raft.github.io/raft.pdf) — foundations of leaders, logs, commits, and consensus read requirements.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — replication lag, consistency models, leader-based replication, and network partitions.

These links verify real product contracts and do not replace benchmarks or failover tests on your actual topology.

## 38. Conclusion

**Choosing between reading from the leader replica or other replicas is a decision about data guarantees and execution placement, not just picking whichever node is idle.** Follower reads often cut latency and scale read throughput, yet can return stale data or regress across replicas. Leader reads sit closer to the write source, yet promising linearizability still depends on a proper read protocol rather than a simple `isLeader` flag.

Design in this order:

1. Determine whether the read is for **display** or for **business decisions**.
2. State the requirement explicitly: eventual, bounded staleness, read-your-writes, monotonic, snapshot, or linearizable.
3. Choose a read path/consistency level that genuinely supports that requirement.
4. Attach session watermarks/versions when stale post-write reads must be prevented.
5. Define fallbacks: bounded wait, reroute to authority, or reject — never silently downgrade consistency.
6. Measure replication lag, visibility lag, p99 latency, and resource contention.
7. Test network partitions, failovers, weak write ACKs, cache/index lag, and access revocations.

The most important question is not **"how many replicas do we have to split read load?"**, but **"when a user just wrote, a leader changes, or a replica falls behind, does every API response still uphold its promise of freshness and consistency?"**
