# Write Concern, Read Concern, and Read Preference for Different Requirements

A Java service just returned success on an order transition to `PAID`. Moments later, the history screen still shows `CREATED` because it read from a lagging secondary. In another incident, a client wrote to the primary and received an acknowledgement, but the primary failed before replicating fully; after an election, the write was rolled back. These two incidents are related, yet they have **different root causes**. Designing properly requires distinguishing MongoDB **write concern**, **read concern**, and **read preference**.

This lesson belongs to the **MongoDB Foundations** chapter in the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. As Java applications learn to access NoSQL stores—document, key–value, wide-column, and graph—this material dives into MongoDB: choosing write/read guarantees and routing queries to nodes aligned with business requirements. These choices also impact consistency when synchronizing Redis caches, Cassandra read models, or Neo4j graph projections; no single MongoDB setting turns those separate stores into a shared transaction.

After this lesson, you will be able to:

- Explain accurately which question each setting answers and why they cannot substitute for one another.
- Compare `w:1`, `w:"majority"`, journaling, `wtimeout`, read concerns `local`, `majority`, `snapshot`, and `linearizable`, as well as read preferences `primary` and `secondary`.
- Configure concerns and preferences in the MongoDB Java Driver at the client, database, collection, session, or transaction scope as appropriate.
- Select suitable combinations for post-write detail reads, reports, catalogs, payment writes, and eventually consistent read paths.
- Test replica lag, primary failovers, concurrent writes, timeouts, and indeterminate write outcomes instead of relying on vague labels like "strong/eventual."

## 1. Three Independent Questions for Every MongoDB Operation

| Setting | Question Answered | Primary Effect | Does NOT Mean |
|---|---|---|---|
| **Write concern** | "What acknowledgements must the server obtain before reporting **write success**?" | Acknowledgement threshold, journaling, write concern timeout; latency vs. durability trade-off | Selecting which node serves reads; guaranteeing all replicas are updated |
| **Read concern** | "Which **commit level of data** may a read observe, and under what guarantees?" | Visibility of uncommitted/non-majority data, snapshots, linearizability where supported | Routing to primary vs. secondary; forcing the latest write to appear everywhere |
| **Read preference** | "**Which node** is preferred to serve reads?" | Routing, load distribution, geographic proximity, latency vs. stale-read risk | Changing write durability directly; replacing read concern |

Visualizing the flow in a three-member replica set:

```text
Java service
   |
   | update Order
   v
Primary P --------> Secondary S1
   |                 |
   +---------------> Secondary S2
        replication with lag

   Write concern:   when does Java receive ACK after a write?
   Read concern:    which state of data may be returned by the read node?
   Read preference: pick P, S1, or S2 to handle the query?
```

The arrows illustrate replication flow, not guaranteed ordering or instant synchronization bounds. In a replica set, **writes execute on the primary**; read preference may route read queries to secondaries. When a primary fails, an eligible member can be elected the new primary according to election rules and replica set state.

### Four Additional Concepts to Separate

- **Atomicity:** an update to **a single document** applies atomically at the document boundary; it does not automatically update multiple collections or Redis together.
- **Durability:** which failure modes confirmed data survives. Write concern level, journaling, and topology all contribute.
- **Visibility/freshness:** which version a reader sees and when, particularly when routing to secondaries or changing read paths.
- **Isolation/causality:** multiple operations within a session/transaction may require a consistent snapshot or causal ordering.

Thus, saying "MongoDB guarantees consistency" is incomplete. A real contract specifies **operation + write concern + read concern + read preference + session/transaction + topology + failure scenario**.

## 2. Write Concern: When Is a Write Acknowledged?

In MongoDB, write concern specifies the acknowledgement level requested for a write operation. Common configurations:

| Option | What Is Acknowledged | Trade-offs and Limits |
|---|---|---|
| `{w: 0}` | Client requests no write-acknowledgement response | Unknown whether server accepted the command; unsuitable for controlled business data |
| `{w: 1}` | Primary acknowledges the write per write-concern semantics | Risk of losing acknowledged writes during certain failovers/rollbacks |
| `{w: "majority"}` | Requires a majority of **data-bearing voting members** to acknowledge per replica-set rules | Higher latency when replicas lag; does not mean every secondary has caught up or all reads immediately see it |
| `{w: N}` | Requires a specific count of members to acknowledge | Can time out if fewer than N members can acknowledge |
| `{j: true}` | Requires acknowledgement to include journaling per storage-engine/configuration semantics | Journaling does not replace replication or backups |
| `{wtimeout: ...}` | Upper bound on waiting for write-concern acknowledgement | Timeout **does not automatically roll back** writes already applied |

Exact behavior depends on server version, storage engine, journal settings, and topology. In real designs, explicitly record **deployed defaults** rather than assuming all environments share the same defaults.

### `w:1` and Rollback Risk

Example timeline:

```text
T0  Primary P receives update Order version=4 -> version=5
T1  Client receives ACK from P under w:1
T2  P loses connectivity before version=5 replicates sufficiently
T3  Replica set elects a new primary lacking version=5
T4  P rejoins and syncs to the new history; version=5 may be rolled back
```

The takeaway is not that `w:1` "always loses data," but that **acknowledgement at `w:1` is insufficient to rule out such rollbacks**. For payments, ledgers, or state changes with major side effects, evaluate stronger durability guarantees and anti-duplication designs.

### What Does `w:"majority"` Guarantee?

In a three-member data-bearing voting replica set, a majority typically equals **two members**. A majority write does not wait for all three members in typical operation. This prevents majority-committed data from being rolled back under normal primary elections, subject to MongoDB's operational assumptions and configuration.

Never extrapolate that:

- Every secondary has already caught up at the moment of ACK.
- Every `secondary` read immediately sees the new document.
- The write reached every disk, backup, or datacenter.
- The system will never time out if a subgroup of replicas is partitioned.
- A MongoDB write and a Redis write form an atomic transaction.

The trade-off is **latency and availability**: if majority acknowledgement cannot be gathered, the application waits and may receive a write concern error. Even if the primary holds the data, that alone does not mean the write concern succeeded.

### Journaling and Write Concern Timeouts

Illustrative configuration:

```javascript
db.runCommand({
  update: "orders",
  updates: [
    {
      q: { _id: "O-17", tenantId: "T-1", version: 4 },
      u: { $set: { status: "PAID" }, $inc: { version: 1 } }
    }
  ],
  writeConcern: { w: "majority", j: true, wtimeout: 3000 }
});
```

- `w: "majority"` requests majority replication acknowledgement.
- `j: true` requests on-disk journal confirmation per server settings.
- `wtimeout: 3000` caps waiting for write concern in milliseconds; it is not necessarily the entire request deadline or server execution limit.
- If the server **already applied the update** but failed to gather enough acknowledgements in time, the client can receive a **write concern error** even though the write persisted partially or fully. **Never treat a timeout as a canceled or unapplied write.**

In the Java Driver, corresponding settings are `WriteConcern.ACKNOWLEDGED`, `WriteConcern.MAJORITY`, `withJournal(...)`, and `withWTimeout(...)`. Never use `w:0` for operations where you inspect `matchedCount`/`modifiedCount` for business logic; unacknowledged writes cannot supply those results.

## 3. Read Concern: Which Records May Be Observed?

Read concern constrains which data state a read operation can return. Key levels:

| Read Concern | Focus | Design Notes |
|---|---|---|
| `local` | Reads node's locally available data, possibly including non-majority writes | Lower latency; observed data could vanish on rollback |
| `majority` | Returns only majority-committed data per MongoDB semantics | Does not mean "latest in real time" when reading from a secondary |
| `snapshot` | Reads from a consistent snapshot at a logical point within supported scope | Useful for multi-operation transactions/reports; understand version and limits |
| `linearizable` | Guarantees real-time linearizable reads for supported scope—typically single-document on primary under preconditions | Higher cost/lower availability; not a blanket setting for general queries or secondaries |
| `available` | Prioritizes availability in supported contexts, notably sharded clusters | Has consistency caveats including potential orphaned documents; rarely suited for authoritative accuracy |

Every read concern must be evaluated alongside **topology, write timing, write concern, and query type**. Specifically, `majority` excludes uncommitted data; it **does not** independently force every node to return "the latest write committed elsewhere right now."

### Separating Two Commonly Confused Questions

**Question A:** "Could I accidentally read a value that will later be rolled back?"

- `local` can observe locally applied data not yet majority-committed.
- `majority` avoids reading data that has not reached majority commit under its semantics.

**Question B:** "Am I guaranteed to see the record another client just wrote?"

- Depends on whether the reader hits the primary or a secondary, how far replication/majority commit has progressed, sessions, and causal/linearizable guarantees.
- `readConcern: "majority"` **alone is not enough** to guarantee seeing the latest write on a secondary at all times.

### Read Concern Inside Transactions

When multiple reads and writes must observe a consistent point-in-time view, transactions can use `readConcern: "snapshot"` within MongoDB transaction constraints. Availability and exact semantics of snapshot reads outside transactions or on sharded clusters vary by server version, so verify against your target deployment.

If updating two collections such as `orders` and `outbox` in one transaction, set read/write concerns via `TransactionOptions` rather than configuring one collection handle and assuming the transaction inherits it. A committed MongoDB transaction still does not update Redis, Cassandra, or Neo4j synchronously.

## 4. Read Preference: Reading from Primary, Secondary, or Nearest Node?

Read preference controls which replica set members are **eligible** to receive read operations.

| Mode | Preferred Read Path | Risks / Use Cases |
|---|---|---|
| `primary` | Primary only | Naturally aligns with newest authoritative writes; concentrates read load on primary; fails when no primary is available |
| `primaryPreferred` | Primary if available; falls back to secondary otherwise | Fallback reads may return older data |
| `secondary` | Secondaries only | Fits analytics/stale-tolerant reads; unsafe for strict read-after-write without causal/snapshot policies |
| `secondaryPreferred` | Secondaries preferred, falling back to primary if none qualify | Routing can switch nodes, causing varying freshness |
| `nearest` | Eligible node with lowest network latency per driver measurement | "Nearest" does not mean "freshest" or "stable"; may pick primary or secondary |

Changing `primary → secondaryPreferred` does not change `readConcern`, yet it can immediately cause a screen to see **stale versions** right after a primary write succeeded. Evaluate read preference per API path rather than treating it as a pure performance knob.

### Tag Sets and `maxStalenessSeconds`

In geographically distributed or role-tagged replica sets/clusters, read preference can combine **tag sets** to prefer labeled nodes and **maxStalenessSeconds** to avoid secondaries lagging beyond driver/server staleness estimates.

These operational tools do not replace business invariants:

- Tag sets are routing/topology criteria, not a predicate ensuring "`version=9` is present."
- Max staleness is an estimate/bound per MongoDB semantics; **it is not** a strict N-second freshness guarantee for every request, nor does it replace causal consistency.
- If no member meets the criteria, clients wait or fail server selection instead of silently breaking the contract.
- Use only tag/latency options supported by your driver and server versions.

### Writes Always Go to the Primary

In a replica set, normal application writes route to the primary per MongoDB architecture. Setting `ReadPreference.secondary()` on a collection handle **does not send updates to secondaries**. It affects read routing only; writes continue following engine routing and write requirements. Certain operations restrict allowed read preferences, and transactions impose stricter routing rules.

## 5. Combining All Three Settings: What Is Actually Guaranteed?

Never tune the three settings in isolation without analyzing **end-to-end access path behavior**. Illustrative matrix:

| Scenario | Write Concern | Read Concern | Read Preference | What to Understand |
|---|---|---|---|---|
| Unimportant drafts, primary read | `w:1` | `local` | `primary` | Fast, yet acknowledged writes can still roll back on failover |
| Critical order state | `majority` | `majority` | `primary` | Stronger rollback resistance and committed reads; not automatically linearizable |
| Lag-tolerant feed/catalog | `majority` | `majority` or `local` per contract | `secondaryPreferred` | Offloads primary reads; **must publish staleness/lag expectations** |
| Single document needing linearizable read under preconditions | `majority` on related writes | `linearizable` | `primary` | Verify server/version prerequisites, set timeouts, accept availability trade-offs |
| Multi-operation consistent snapshot | `majority` on tx commit | `snapshot` inside transaction | `primary` per tx rules | Scoped to one MongoDB transaction; never spans external stores |
| Time-insensitive reporting | Per source data | `majority` | `secondary` | Reduces primary load; monitor lag and cutoffs |
| Causal read-your-writes session | `majority` | `majority` | Node matching session/topology | Causal sessions can wait for secondary catch-up rather than returning stale versions |

These rows are **starting points for testing**, not universal defaults. A high-availability catalog may tolerate staleness, whereas balance updates accept higher latency for stronger invariants. Document SLOs and failure modes explicitly.

### Example: `majority` on Both Read and Write, Yet Seeing Stale Data?

Suppose A writes version 12 and receives a `w:"majority"` ACK. Then B queries secondary S2 with `readConcern:"majority"` **without sharing a session/causal context with A**. If S2 has not yet applied that oplog entry, B sees an older version. Using the word "majority" on both sides does not guarantee read-after-write on arbitrary secondaries.

When B must observe A's write, use **a shared causal session/cluster time** where appropriate, read from the authoritative primary path, or enforce an application-level minimum-version protocol. Secondary reads with causal bounds may **wait** for replication catch-up and time out if lag exceeds the deadline.

## 6. Configuring in the MongoDB Java Driver: Client, Database, Collection

With the MongoDB Java Sync Driver, set defaults on the client and override on databases, collections, or operations as needed.

Java example across scopes (URI, credentials, and TLS provided by environment config; never hardcode production secrets):

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

public final class MongoConsistencySettings {
    public static void run(String uri) {
        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .readPreference(ReadPreference.primary())
            .readConcern(ReadConcern.MAJORITY)
            .writeConcern(
                WriteConcern.MAJORITY
                    .withJournal(true)
                    .withWTimeout(3, TimeUnit.SECONDS))
            .build();

        try (MongoClient client = MongoClients.create(settings)) {
            MongoCollection<Document> orders = client
                .getDatabase("shop")
                .getCollection("orders");

            MongoCollection<Document> catalogReader = client
                .getDatabase("shop")
                .getCollection("products")
                .withReadPreference(ReadPreference.secondaryPreferred())
                .withReadConcern(ReadConcern.MAJORITY);

            // Orders: uses default primary / majority policy.
            // Catalog: allows secondary-first; define stale-read SLO.
            System.out.println(orders.getNamespace());
            System.out.println(catalogReader.getNamespace());
        }
    }
}
```

URI query parameters can also specify concerns and preferences. When combining URIs and builder calls, verify **final effective settings** to avoid accidentally overriding one option with another. This snippet creates one client for demonstration; production manages a long-lived pool and lifecycle cleanly.

### Which Scope Should Hold Each Setting?

- **Client:** baseline policy across databases/collections when most operations share the same contract.
- **Database/collection:** overrides for distinct workloads, e.g., order commands vs. product catalogs.
- **Transaction:** configure via `TransactionOptions`; never expect a collection-level override to replace transaction options.
- **Session:** carries causal context and/or transactions; a session is not "a pinned TCP socket."
- **Individual operations:** options like `maxTime`, `hint`, filters, and batch sizes; check API support per method.

**Never use concerns to mask query bugs.** Unindexed queries remain slow on secondaries; `majority` does not replace proper indexing, shard keys, or result limits.

## 7. The Read-Your-Writes Problem: Client Sessions and Causal Consistency

A common UI bug:

1. User updates their profile name.
2. Backend writes to MongoDB and confirms success.
3. UI fetches the profile again, and the router hits a lagging secondary.
4. User sees the old name and assumes saving failed.

One solution is a **causally consistent session** when operations truly depend causally. MongoDB tracks session/cluster times to preserve causal ordering within documented limits; under MongoDB's causal guarantees, **`readConcern: "majority"` paired with `writeConcern: "majority"`** is the essential combination.

Java Sync Driver example:

```java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

public final class CausalProfileOperations {
    private final MongoClient client;

    public CausalProfileOperations(MongoClient client) {
        this.client = client;
    }

    public Document updateAndRead(String profileId, String newDisplayName) {
        MongoCollection<Document> profiles = client
            .getDatabase("shop")
            .getCollection("profiles")
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadConcern(ReadConcern.MAJORITY)
            .withReadPreference(ReadPreference.secondaryPreferred());

        try (ClientSession session = client.startSession(
                ClientSessionOptions.builder().causallyConsistent(true).build())) {
            profiles.updateOne(session,
                eq("_id", profileId),
                set("displayName", newDisplayName));

            // Subsequent read in the same causal session; if routed to a secondary,
            // it may wait until replication reaches the causal point.
            return profiles.find(session, eq("_id", profileId)).first();
        }
    }
}
```

**Limitations of this snippet:** it omits checking `matchedCount`, authorization, `version`, and lost-update protection; it illustrates passing **the same session** from write to read. Real applications must verify write outcomes, prevent concurrent overwrites, ensure the server topology supports sessions, and handle errors/timeouts. If the write and subsequent read hit **different service instances** across HTTP calls, the `ClientSession` does not jump across HTTP automatically—you must propagate causal cluster-time tokens / minimum versions or route to an authoritative read path. Never assume secondaries catch up instantaneously.

### Monotonic Reads

If a view first reads version 12 from the primary, then switches to a secondary and reads version 11, the user sees data "go backward in time." When backward jumps are unacceptable, you can:

- Propagate causal context across related operations where architecture supports it.
- Read from the primary with appropriate read concern.
- Pass `minimumExpectedVersion` in the application and refuse returning older versions—retrying within a deadline or returning temporarily stale status.
- Serve read models only with published watermarks/lag bounds.

Enforcing a minimum version is an **application-level protocol**, not a built-in MongoDB read concern. Guard it with deadlines so retries never spin indefinitely.

## 8. `linearizable` and `snapshot`: Pick by Invariant, Not by Name Strength

### When Do You Need `linearizable` Reads?

Suppose the system checks an `accountLocked` flag on a document before authorizing a sensitive action. If the requirement states: "Once a writer has received confirmation locking the account, every subsequent reader starting afterward must see the lock," that approaches **linearizability** for the authoritative record.

MongoDB provides `readConcern: "linearizable"` for supported single-document replica-set reads. Within its guarantees, verify prerequisites such as **reading from the primary, single-document operations, appropriate write concerns on related writes**, and timeouts because the primary may verify it still holds a majority quorum. Never extrapolate linearizability to multi-document aggregations or arbitrary queries.

Java example attaching the read concern:

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;

public final class CriticalStateReader {
    private final MongoCollection<Document> states;

    public CriticalStateReader(MongoCollection<Document> source) {
        this.states = source
            .withReadConcern(ReadConcern.LINEARIZABLE)
            .withReadPreference(ReadPreference.primary());
    }

    public Document findOneById(String id) {
        return states.find(eq("_id", id))
            .maxTime(2, TimeUnit.SECONDS)
            .first();
    }
}
```

This illustrates a **single-document read by `_id`** under supported conditions. Read timeouts must fail as technical/indeterminate errors, **never defaulting `accountLocked` to `false`**. Avoid enabling `linearizable` globally when only one critical check requires it, since availability and latency suffer during partitions.

### `snapshot` Serves a Different Requirement

Suppose a report reads `orders` and `orderItems` and needs both queries to reflect the same logical point in time rather than seeing version A on one and version B on the other. `snapshot` inside a transaction provides consistent snapshot isolation within supported scope:

```text
Transaction T (snapshot)
  READ orders: state at snapshot X
  READ orderItems: data matching snapshot X
  COMMIT/END transaction

Outside transaction:
  READ orders at X
  READ orderItems at Y
  --> may observe two inconsistent points in time
```

`snapshot` does not mean "real-time latest at every instant," nor does it align MongoDB with Redis. When transactions also write, verify write concern and commit outcomes separately.

## 9. Java Transactions vs. Collection-Level Concerns

Consider a payment command updating an order and inserting an outbox event inside **the same MongoDB transaction**:

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class OrderAndOutboxWriter {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public OrderAndOutboxWriter(MongoClient client) {
        this.client = client;
        this.orders = client.getDatabase("shop").getCollection("orders");
        this.outbox = client.getDatabase("shop").getCollection("outbox");
    }

    public void markPaid(String tenantId, String orderId,
                         long expectedVersion, String operationId) {
        TransactionOptions options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .readPreference(ReadPreference.primary())
            .build();

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                var result = orders.updateOne(session,
                    and(eq("_id", orderId),
                        eq("tenantId", tenantId),
                        eq("status", "CREATED"),
                        eq("version", expectedVersion)),
                    combine(set("status", "PAID"), inc("version", 1)));

                if (result.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                        "Business precondition not met");
                }

                outbox.insertOne(session, new Document()
                    .append("_id", tenantId + ":" + operationId)
                    .append("tenantId", tenantId)
                    .append("orderId", orderId)
                    .append("type", "ORDER_PAID")
                    .append("version", expectedVersion + 1));
                return null;
            }, options);
        }
    }
}
```

The goal here is showing **`TransactionOptions` and commit boundaries**. Production code must classify `Business precondition not met` cleanly, handle duplicate operation IDs, validate inputs and authorization, guard version overflow, and handle timeouts or ambiguous commit outcomes. Because the driver can retry the transaction callback depending on errors and version, **never send emails, call payment gateways, or publish non-idempotent events inside the callback**.

Transaction write concern typically applies at **commit** per MongoDB semantics; do not expect each individual statement inside the transaction to wait for separate majority ACKs. Outbox records make MongoDB state and event intent commit atomically **within MongoDB**, after which a publisher propagates to Redis/Cassandra/Neo4j via eventual delivery with retries and idempotency—not a distributed cross-store transaction.

## 10. Timeouts, Failovers, and Indeterminate Write Outcomes

One critical rule in Java persistence design: **a timeout never proves a write did not happen**.

```text
T0  Java sends update with write concern majority
T1  Primary executes update
T2  Some replicas reply, or server is still waiting for ACKs
T3  Network drop / wtimeout / client deadline expires
T4  Java observes exception
T5  Actual state may already be written, replicating, or rolled back
```

At T4, never automatically:

- Return `409 Conflict` claiming business state was invalid.
- Conclude "the database definitely did not write."
- Replay `$inc`, Redis `INCR`, or payment gateway charges without protection.
- Treat every `MongoException` as a safe-to-retry transient error.

### Three Distinct Timeout Sources

| Source | What Was Waiting | How to Interpret |
|---|---|---|
| Server selection timeout | Driver could not locate an eligible node | Operation may not have been sent yet; inspect phase and prior retries |
| Operation/network timeout | Request sent or delivery unknown | Write outcome may be indeterminate |
| Write concern timeout | Write may have applied, yet required ACK quorum did not arrive in time | Never rolls back writes merely because `wtimeout` elapsed |

The MongoDB Java Driver supports **retryable writes** for eligible operations; exact semantics, defaults, and limits depend on driver/server versions and topology. Error labels like `RetryableWriteError` or `UnknownTransactionCommitResult` aid classification, yet never imply that external side effects are safe to replay. **Aim for idempotent retries keyed by `operationId` and outcome reconciliation**, not blind retries at all costs.

### Practical Handling for Orders

- Assign every request a stable `operationId`.
- Guard conditional updates with `version` and business status in the filter.
- When fully acknowledged, report the outcome per selected write concern.
- When a valid response returns `matchedCount=0`, treat it as a **precondition mismatch** and classify within tenant authorization scope.
- On timeouts or unknown commit results, look up `operationId`/outbox or authoritative state via a sufficiently reliable read path; retry only when idempotency is proven.
- For downstream Redis/Cassandra/Neo4j propagation, handle replication lag and duplicate events independently; never re-charge payments merely because a cache is stale.

Reconciliation reads must also check read concern and preference. Reading from a lagging secondary and seeing "nothing" proves nothing about primary state. When a slow in-flight write might still be active, even a primary read finding nothing may not authorize firing a fresh **non-idempotent** action; check/persist idempotency tokens within proper atomic boundaries.

## 11. Verifying on a Real Replica Set: Standalone Tests Are Insufficient

Testing against a single standalone `mongod` validates CRUD and mappings, but cannot reproduce **replica lag, majority acknowledgement, or primary elections**. Validating consistency contracts requires an actual replica set alongside routing tests.

### Suggested Verification Matrix

| Test | Setup | Action | Oracle |
|---|---|---|---|
| Baseline write | Healthy 3-node eligible replica set | Write with `w:1` vs. `w:majority` | Compare ACK latency, version, replication status |
| Primary vs. secondary read | Controlled lag on secondary | Write version 5; read from `primary` and `secondary` | Which read path can observe stale versions? |
| `local` vs. `majority` read concern | Uncommitted/non-majority write in test env | Compare `local` and `majority` reads | Confirm they differ on unconfirmed data visibility |
| Majority durability | Trigger primary failover after majority ACK | Re-read post-election | Qualifying majority writes survive per contract assumptions |
| `w:1` rollback risk | Partition primary before sufficient replication | Demonstrate rollback scenario under controlled test | Confirm `w:1` does not guarantee rollback immunity |
| Causal session | Majority write then secondary read in same session | Repeat with and without causal context | Causal path avoids out-of-order stale reads or times out per deadline |
| Linearizable single-doc | Majority write, primary read with `linearizable` | Read post-ACK; inject primary fault | Correct result or timeout; never returns stale value breaking contract |
| Snapshot transaction | Read two collections inside one transaction | Concurrent writer mutating records | Reads reflect one consistent snapshot |
| Write concern timeout | Slow down replicas below majority | Write with short `wtimeout` | Error response does not imply unapplied write |
| Session/routing node switch | Read secondary A then secondary B | Enforce monotonic versions | App handles staleness per protocol |
| Repeated payment request | Drop response post-write; retry same `operationId` | Inspect source and outbox | No duplicate business transaction created |

**Methodology:** record exact MongoDB version, Java Driver version, voting/data-bearing node counts, node placement, read/write concerns, read preference, retry policies, and fault-injection timestamps. For concurrent clients, log `operationId`, `expectedVersion`, target node, ACK/timeout outcome, timings, and post-recovery version.

### Evidence-Based Verdicts

Classify test runs as **PASS**, **FAIL**, or **INCONCLUSIVE**:

- **PASS:** observed history upholds invariants with complete environmental evidence.
- **FAIL:** clear invariant violation, e.g., two CAS updates both succeeding or a linearizable reader seeing stale state.
- **INCONCLUSIVE:** insufficient evidence to verify whether a timed-out write committed, or fault injection did not trigger the intended race.

Never generalize one successful local run into a universal guarantee across all topologies. Combine version docs, design models, stress/concurrency tests, and continuous lag/failover monitoring.

### Fault Injection Safety

Only inject replica lag, network partitions, or primary kills in isolated authorized test clusters. Never trigger elections or partitions on shared production clusters without formal operational procedures and strict blast-radius controls. Simply "killing a node" often fails to reproduce post-commit response loss; deterministic test proxies that drop responses while recording command history are useful here.

## 12. Selecting Policies by Use Case and SLO

Practical decision matrix:

| Use Case | Goal | Configuration Direction to Evaluate | Verification Test |
|---|---|---|---|
| Payment status transition | Avoid rolling back critical writes and lost updates | `w:majority`, CAS version, strong read path; transaction if spanning multiple source docs | Concurrent CAS, dropped response, primary failover |
| Order detail read right after update | Users never observe backward version jumps | Primary + proper read concern, or causal session / minimum version | Write then immediate read across instances/replicas |
| Rarely changing product page | Offload reads and lower latency, tolerate brief lag | `secondaryPreferred` with contracted read concern | Replica lag behavior and primary fallback |
| Cross-collection report | Consistent snapshot across collections without time skew | `snapshot` transaction or batch/watermark cutoffs | Concurrent writers during multi-collection query |
| Sensitive account-lock check | Never observe an already-cleared/stale lock flag wrongly | Evaluate single-document primary linearizability and matching writes | Linearizable read under topology faults and timeouts |
| Redis cache or graph projection | Eventually consistent with bounded/known lag | MongoDB as authoritative source, outbox + versioned events | Lagging consumer, duplicate events, stale read models |

**Never blindly configure "everything majority + primary + snapshot."** Stronger guarantees carry latency and availability costs. Conversely, routing everything to secondaries breaks read-after-write APIs. Useful operational metrics include P95/P99 latency, server-selection timeouts, write-concern errors, replica lag, failover duration, causal-read wait time, version-tracked stale-read rates, transaction abort rates, and reconciliation lag.

Pre-deployment review checklist:

1. Define business invariants, authoritative source, and impact of stale reads or lost writes.
2. Inventory every read/write API, filter, index, shard key, and transaction boundary.
3. Choose write concern matching durability/availability needs; specify journal and `wtimeout`.
4. Choose read concern matching permitted visibility and snapshot/linearizability needs.
5. Choose read preference matching topology and lag tolerances, including fallbacks.
6. Define causal sessions, minimum versions, operation IDs, and cross-service consistency contracts.
7. Test normal paths, concurrency, replica lag, elections, timeouts, and recovery.
8. Monitor driver metrics/logs and re-validate whenever server, driver, or topology changes.

## 13. Case Study Exercise: Three APIs Sharing One MongoDB Replica Set

A Java order service runs against a three-node replica set. The `orders` collection contains:

```json
{
  "_id": "O-17",
  "tenantId": "T-1",
  "status": "CREATED",
  "version": 4,
  "amountMinor": 300000,
  "currency": "VND"
}
```

Three endpoints have distinct requirements:

1. `POST /orders/O-17/pay`: transition `CREATED → PAID` only when `version=4`; retries must never charge twice.
2. `GET /orders/O-17`: immediately after a client receives write success, reads must reflect at least the version just written.
3. `GET /catalog/recommendations`: catalog data may lag up to a defined tolerance while prioritizing primary load reduction.

Additionally, a report reads both `orders` and `orderItems`; both queries must reflect the same point in time so totals and item counts agree. A background job propagates paid orders to Redis and Neo4j.

**Tasks:**

1. For each endpoint, pick `writeConcern`, `readConcern`, and `readPreference`, stating clearly what **is guaranteed** and what **is not guaranteed**.
2. For `GET /orders/O-17`, describe two ways to achieve read-your-writes when write and read hit the same service instance versus two different instances.
3. Write Java code for the conditional update keyed by `_id + tenantId + status + version`; explain handling `matchedCount=0` and write concern timeouts.
4. Propose read concern/transaction settings for the multi-collection report; explain how `snapshot` differs from `linearizable`.
5. Design primary failover tests comparing `w:1` vs. `w:majority`, plus secondary lag, causal read, and same-`operationId` replay tests.
6. Explain why `w:majority` in MongoDB does not make Redis caches and Neo4j graphs update instantly, and propose handling via outbox, versioned events, and reconciliation.

**Guided Answers:**

- The payment API can use a conditional MongoDB write with `status`/`version` and `w:"majority"`, backed by `operationId` and idempotent payment handling. Never return success when write outcome is uncertain; reconcile via source/outbox and payment records.
- Immediate post-write reads use the primary path with matching read concern, or a causal session when operations share one session. Across distinct service instances, propagate version markers/causal context or poll an authoritative path until `minimumVersion` is observed within a deadline, rather than assuming sessions cross HTTP requests.
- Catalog reads can use `secondaryPreferred` with monitored replica lag. `secondaryPreferred` alone does not guarantee "at most N seconds old"; monitor SLOs and define fallback behavior.
- Reports use a `snapshot` transaction so both collections share one consistent point in time. Linearizable single-document reads address a different requirement and do not replace multi-document snapshots.
- `w:1` risks rollback if a primary fails before replicating; `w:majority` hardens write ACK durability. `readConcern: "majority"` on a secondary can still return older committed data if that secondary lags.
- Redis and Neo4j are derived stores here: update them via outbox/idempotent consumers with version ordering and lag metrics. MongoDB transactions do not commit writes into those stores.

**Key Takeaway:** **write concern** determines **when a write is acknowledged**, **read concern** governs **which data state may be read**, and **read preference** chooses **which node handles the read**. Select them based on invariants and latency tolerances—never on "strong/weak" buzzwords. Every conclusion must be backed by the exact operation, session/transaction, settings, topology, and real test evidence.
