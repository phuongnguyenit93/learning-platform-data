# Conditions for Using a Store as a System of Record

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access four NoSQL models: **document** via MongoDB, **key-value** via Redis, **wide-column** via Cassandra, and **graph** via Neo4j. Each system can write and read data, yet **being able to store data does not mean a store qualifies as a system of record** (*authoritative store* or *source of truth*) for a business domain.

For instance, an e-commerce platform may keep temporary carts in Redis, orders in MongoDB, interaction history in Cassandra, and a recommendation graph in Neo4j. If a cart cache drops keys, users can recreate their carts. If paid orders vanish with no recovery path, the consequences are entirely different. If Neo4j holds unique asset-ownership relationships, that graph carries far stricter durability demands than a recommendation graph.

The core question of the **Durability and Lifecycle** chapter is not "which database is fastest?", but **when a store earns the authority to make final decisions and take responsibility for holding state that cannot be reconstructed elsewhere**.

After this lesson, you must distinguish an authoritative system of record from caches, replicas, projections, and backups; explain write ACKs, RPO/RTO, and retention; evaluate each NoSQL store against business invariants and recoverability; and build Java boundaries with idempotency and unknown-write-outcome handling.

## 1. System of Record Is a Role, Not a Product Name

A **system of record** is where the system recognizes state or events as **authoritative** for a business domain. Whenever two stores disagree, the architecture must know which holds the truth, the recovery order, and which copies can be rebuilt.

~~~text
                        Java Order Service
                                |
                          order decisions
                                |
                                v
                       MongoDB: Order
                     authoritative record
                                |
                      outbox / durable event
                  +-------------+-------------+
                  |             |             |
                  v             v             v
              Redis cache   Cassandra      Neo4j graph
              OrderView     read model      projection
                  |             |             |
                  +---- rebuildable from source ---+
~~~

This diagram is **one architecture**, not a mandatory rule. Cassandra can hold authoritative events if they are non-reconstructible source facts; Neo4j can be authoritative for directly written ownership edges; Redis can store short-lived sessions if losing sessions is an accepted outcome.

| Role | If data there is lost | Final decision authority? |
| --- | --- | --- |
| **System of record** | Must restore from authoritative backups/logs or suffer approved loss | Yes, within its assigned domain |
| **Replica** | Can serve failover yet shares bad writes/deletes; not an independent backup | Depends on protocol and replica role |
| **Cache** | Usually cleared and repopulated from primary source | No, if designated as a cache |
| **Projection / read model** | Rebuilt from source data/events while source remains intact | Must never overwrite source truth |
| **Backup / PITR** | Recovery copy at a given point; requires restore testing | Not an active serving source |
| **Authoritative event log** | Losing events can destroy ability to reconstruct state | Can be authoritative if durability and replay guarantees are met |

### 1.1. Ownership Must Be Defined per Data Domain

An entire application need not share a single system of record. **Order Service** may decide order state, **Inventory Service** reservable stock, and **Identity Service** access rights. Each domain may pick a different store, yet **one invariant must never have two co-equal writers without a reconciliation protocol**.

If MongoDB returns `PAID` while Redis cache returns `NEW`, the service must recognize Redis can lag and refresh from the primary source. Allowing both to confirm payments independently creates a distributed consistency problem far harder than picking a database.

### 1.2. Write the Contract Before Selecting Technology

~~~yaml
# Requirements template, not direct database configuration.
data_asset: confirmed_order
owner_service: order-service
identity: "(tenantId, orderId)"
authoritative_command: "confirmOrder(operationId)"
durability_ack: "approved write acknowledgment level"
rpo_target: "max acceptable data loss per failure scenario"
rto_target: "target service recovery duration"
retention: "data retention period and exceptions"
deletion: "soft delete, hard delete, legal hold, backups"
recovery_owner: "team accountable for restores"
audit: "traceability of decisions and actors"
~~~

This is a **business–operational contract**. It helps only when an owner signs off on targets, test evidence, and monitoring procedures. Choosing MongoDB, Redis, Cassandra, or Neo4j before establishing ownership, loss tolerance, and recovery paths only decides how bytes are formatted.

## 2. Understanding Write ACKs Correctly

Java calls such as `insertOne()`, `SET`, `session.execute()`, or `executeWrite()` return success according to **the server's acknowledgment semantics and current configuration**. You cannot infer data is safe against every disk failure, node failure, network partition, or operator error.

~~~text
Java sends command
       |
       v
Server receives and processes
       |
       v
Log/journal/WAL/commitlog/AOF (store-dependent)
       |
       v
Configured durability sync (hardware/fsync dependent)
       |
       v
Replicas/quorum/consensus if requested
       |
       v
ACK returns to Java
       |
       v
API tells user "confirmed"
~~~

This is a **mental model**, not a fixed physical execution order across all four systems; journaling, replication, and acknowledgment may overlap per internal algorithms. The right question is: **after an ACK returns, which failure classes can still lose the data?**

### 2.1. Five Evidence Levels Not to Conflate

| State | What is known for sure? | What remains unproven? |
| --- | --- | --- |
| **Request sent** | Java transmitted the command | Whether the server received or committed it |
| **Server accepted** | Valid command reached the server | Whether it is durable or replicated |
| **ACK per policy** | Acknowledged per configured write concern / consistency / transaction policy | Survival beyond the modeled failures |
| **Backup exists** | A recovery point exists per schedule | Whether writes after that point can recover |
| **Tested restore** | A specific restore procedure worked on test data | Immunity against all future data-loss risks |

**Replication does not replace backups.** Accidental deletes propagate quickly to all replicas. A healthy replica may simply be a faithful copy of wrongly deleted data.

### 2.2. Lost Response After Commit

~~~text
Java client                          Data store
    |         WRITE order#91            |
    | --------------------------------> |
    |                                    | commit succeeds
    |               ACK                  |
    | <---------------- X network drop - |
    |
    | Timeout: unknown whether commit happened.
~~~

This is an **indeterminate outcome**, not automatically a failed write. If Java generates a new ID on retry, two orders may be created. The system of record must support querying decisions by `operationId` or stable business key, and guard against duplicate effects within an appropriate boundary.

A payment-confirmation API should distinguish **`Committed`, `Rejected`, and `Indeterminate`** rather than collapsing every timeout to `false`, `Optional.empty()`, or HTTP 404.

## 3. RPO and RTO: Targets Must Bind to Failure Scenarios

- **RPO — Recovery Point Objective:** maximum acceptable data loss upon recovery, usually expressed as time from the recoverable point to the incident.
- **RTO — Recovery Time Objective:** target duration to restore service/business functionality after an incident.

~~~text
14:00                         14:05                         14:20
backup/recovery point         incident occurs               service resumes
     |<--- 5 min writes at risk of rebuild --->|
                                   |<------- 15 min ------->|
~~~

In this example, if only the 14:00 backup is recoverable with no other logs, writes from 14:00–14:05 risk loss, and downtime is 15 minutes. If the backup itself resided in the lost zone, damage is worse. Hence never write "RPO = 0" without **stating the failure scope**.

### 3.1. What Does "Zero Loss of ACKed Writes" Require?

To target zero loss of acknowledged decisions across **a defined failure set**, prove:

1. **Acknowledgement policy:** journal/log writes and participating replicas or quorum.
2. **Independent failure domains:** processes, nodes, disks, availability zones, regions, cloud accounts.
3. **Replication and failover:** elections, rollbacks, async replication gaps, and lost-quorum cases.
4. **Backups/PITR:** recovery points, log windows, checksums, decryption keys/access, and restores.
5. **Data verification:** post-fault comparison of all command IDs that returned `Committed`.

Never deduce `RF=3 => RPO=0 in all cases` or `w=majority => zero data loss under every fault`. Every guarantee holds only for specific configs, versions, storage, and failure models.

### 3.2. Classifying Data by Consequence

| Data | If lost or corrupted | Requirements for system of record |
| --- | --- | --- |
| Paid orders | Lost obligations and transaction history | Durable decisions, uniqueness/idempotency, backups, reconciliation |
| Reserved inventory | Overselling, duplicate reservations | Conditional writes/transactions, recovery invariants |
| Temporary carts | Users rebuild carts | Data loss may be contractually acceptable |
| Recommendations | Degraded display quality | Rebuildable projection from source events |
| Mandatory audit logs | Missing legal/operational evidence | Retention, audit, archive, tamper/delete protection, recoverability |

Concrete RPO/RTO targets cannot be invented solely from technology names. They require alignment among data owners, business stakeholders, and operations teams.

## 4. Approval Criteria for a System of Record

A datastore must pass **verifiable checks**, not merely show high throughput charts.

| Criterion group | Questions to answer | Required evidence |
| --- | --- | --- |
| **Owner & decision authority** | Who creates/modifies/deletes; who wins conflicts? | Domain contract, owner, command boundaries |
| **ACK durability** | After success, how many writes can node/zone loss lose? | Write policy, crash/failover tests |
| **Independent backups** | Can it recover from logic bugs or full cluster loss? | Backup policy, PITR if supported, restore drills |
| **RPO / RTO** | Are targets met per failure scenario? | Measured restore durations and loss metrics |
| **Invariants** | Does it prevent duplicate IDs, lost updates, overselling? | Unique/CAS/transaction/LWT tests |
| **Retention / lifecycle** | Any unintended TTL, eviction, or purging? | Verified policies and configs |
| **Long-term compatibility** | Will JDK, driver, schema, or serializer upgrades read old data? | Migrations and round-trip tests |
| **Security & compliance** | Tenant isolation, ACL, encryption, erasure, audits? | IAM/KMS/audits, authorization tests |
| **Operations** | Who handles alerts for disk, lag, backup age, and repair? | Dashboards, on-call, runbooks |
| **Scale & cost** | Does retaining data until expiry fit storage/load limits? | Benchmarks, capacity and cost models |

If any mandatory item lacks an answer, that store **is not yet approved as a system of record** for that critical data, even if current read/write tests pass.

### 4.1. Practical Questions

- After an ACK, how many copies and storage devices hold policy-compliant write evidence?
- When a client times out post-commit, which **operation ID** queries the outcome?
- If an operator accidentally deletes a collection/keyspace/graph, how do you restore prior to the mistake?
- Are backups isolated from the primary cluster's failure domains and admin credentials?
- When restoring an older snapshot, how are subsequent valid deletion requests reapplied?
- If a new Java app cannot decode records written by an old codec, what is the migration plan?

## 5. Replication, Backups, Snapshots, and PITR Are Distinct Layers

~~~text
                   Accidental delete
                          |
                          v
                    Primary/Leader
                     /          \
                    v            v
                Replica A    Replica B
                     \          /
                    both may apply delete

                   Independent backup
                          |
                          v
                 restore before delete
~~~

**Replication** survives certain node failures and supports failover; it usually propagates syntactically valid logic errors as well. **Backups** preserve state at a point; **PITR** recovers to finer timestamps where product, config, and logs allow. Never assume every NoSQL database or edition provides identical PITR capabilities.

A backup strategy for a system of record needs:

1. Automated schedules and alerts on failures or staleness.
2. Storage isolated from primary failure domains with deletion safeguards.
3. Encryption, key management, and **verified decryption-key recovery**.
4. Metadata, schemas, indexes/constraints, logs, and configs needed to restore.
5. Restore drills in clean environments measuring RPO/RTO and verifying data **by ID/decision**.
6. Backup retention and deletion policies compliant with legal, privacy, and recovery needs.

### 5.1. "Backup Created" Is Not Enough

Snapshots can lack logs, schemas, decryption keys, or replica configs. A restore might start the database yet miss constraints or break Java driver deserialization on legacy types. Verify:

- Do IDs confirmed shortly before the fault appear after restore?
- Do invariants hold—unique `orderId`, intact payment history?
- Are indexes/constraints and server/JDK/driver versions compatible?
- When replaying outbox events, do consumers **deduplicate** to avoid sending duplicate emails or double-charging?
- Are valid deletion decisions replayed so erased personal data does not resurface?

## 6. Lifecycle: Create, Update, Archive, Expire, and Delete

A system of record may retain data for minutes or years. "Authoritative" does not mean "keep forever": what matters is that **data is removed only under intentional, verifiable policies**.

~~~text
CREATE --> ACTIVE --> UPDATED --> CLOSED --> ARCHIVED --> PURGED
               |                    |          |
               |                    v          v
          Version/audit         Legal hold?   Backup/log policy
                                   |
                              pause deletion
~~~

### 6.1. TTL Can Cause Loss of Authoritative Data

- **Redis:** keys can expire via TTL; eviction policies can drop keys under memory pressure, sometimes before TTL.
- **MongoDB:** TTL indexes delete documents past deadlines; exact-second deletion is not guaranteed.
- **Cassandra:** TTL expires values and creates tombstones; physical cleanup interacts with compaction/repair.
- **Neo4j:** an `expiresAt` property does not auto-delete nodes/edges; requires application-contract cleanup flows.

TTL suits sessions/caches when key loss is permitted. Never let an authoritative orders collection inherit a "7-day TTL" copied from a cache snippet without evaluating retention.

### 6.2. Soft Delete, Hard Delete, and Archiving

| State | Meaning | What must be handled |
| --- | --- | --- |
| **Active** | Live data | Edit permissions, versioning, audit |
| **Soft-deleted** | Excluded from normal serving yet record persists | Recoverability rules, query/index exclusions |
| **Archived** | Moved to long-term / infrequent storage | Formats, decryption keys, reconcilability |
| **Purged** | Removed from store per policy | Replicas, caches, projections, backups, restores |
| **Legal hold** | Deletion suspended on valid grounds | Approvals, duration, auditability |

Never declare "data completely deleted" just because `DELETE` succeeded at the source. Backups and projections can retain stale copies; when restoring old backups, reapply deletions or equivalent safeguards.

In Cassandra, manage **tombstones and repairs** before tuning tombstone retention; if a replica stays offline past tombstone GC, deleted rows can reappear. Never lower `gc_grace_seconds` without a verified repair plan.

### 6.3. Unreadable Bytes on Disk Still Mean Lost Data

Long-lived systems of record need stable conventions for UUIDs, money/`BigDecimal`, timestamps, timezones, enums, and serializers. When changing Java classes, dependencies, JDK, or drivers, include migration plans and round-trip tests against **legacy-version data**.

A backup readable only with a deleted codec cannot fulfill recovery goals. Preserve schema/version info and test restores with the actual runtime that will read them.

## 7. Durability Does Not Fix Violated Business Invariants

A datastore can faithfully replicate and back up **a corrupted business state**. For example:

~~~text
Client A reads available = 1
Client B reads available = 1

A writes available = 0 and confirms one order.
B writes available = 0 and confirms one order.

Store durably persists available = 0, yet 2 orders sold 1 item.
~~~

Systems of record need **unique constraints, conditional writes/CAS, transactions, or LWT** where supported, combined with idempotency. Distinguish:

- **No data:** `NotFound` under an appropriate read path.
- **Data exists with different version:** conflict requiring re-read and business-rule evaluation.
- **Same operation ID already recorded:** return the committed decision without executing twice.
- **Timeout or missing quorum:** `Indeterminate`, never silently coerced to `Rejected`.

No default ACID transaction spans MongoDB, Redis, Cassandra, and Neo4j merely because Java invokes multiple repositories in one method. Final decisions belong inside **a provable atomic boundary or coordination mechanism**.

## 8. MongoDB as an Authoritative Document/Aggregate Store

MongoDB offers BSON documents, indexes, unique constraints, replica sets, sharded clusters, and transactions within supported scopes. It fits order systems of record when operated for durability rather than merely having a valid connection string.

### 8.1. Write Concern, Journal, and Read Concern

Verify:

1. Deployment mode (standalone, replica set, sharded); voting member counts, failure domains, and primary status.
2. **Write concern** for critical decisions; `w: "majority"` provides majority acknowledgment per MongoDB semantics.
3. **Journal/storage** and options affecting majority-write durability in your exact version and config.
4. **Read preference/read concern** for read-your-writes; `majority` read concern does not automatically make all reads linearizable.
5. Backups/PITR, oplog retention, index restoration, and cross-shard consistency if sharded.

Java Sync Driver example:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

// baseOrders is a pre-configured MongoCollection<Document>.
MongoCollection<Document> durableOrders =
    baseOrders.withWriteConcern(
        WriteConcern.MAJORITY.withJournal(true));

// Illustrative ACK policy only; verify server availability,
// journal behavior, and failure model on actual servers.
~~~

Stronger write concerns can raise latency or block writes when majority is unavailable. `j: true` and server journal mechanics must match your version and storage; code alone **does not prove RPO=0 across every failure**.

### 8.2. Unique Identity and Idempotency

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true, name: "order_identity" }
);
~~~

Java can insert:

~~~java
import org.bson.Document;

Document order = new Document("tenantId", command.tenantId())
    .append("orderId", command.orderId().toString())
    .append("operationId", command.operationId().toString())
    .append("status", "CONFIRMED")
    .append("version", 1L);

durableOrders.insertOne(order);
~~~

`command` is an application DTO. On **duplicate key**, read back and compare the existing decision—**never assume the duplicate belonged to this exact request**. If `operationId` must be unique across different `orderId`s, indexing `(tenantId, orderId)` will not enforce that; add a unique constraint/decision ledger on `operationId` within the right scope.

If an ACK is lost post-commit, never generate a new ID. Reconcile using the same `operationId` via an appropriate read path. For multi-document workflows, transactions protect only MongoDB operations **inside the transaction**, not Redis writes or external payment gateway calls.

### 8.3. Lifecycle and Recovery Implications

Replica sets do not protect against replicated accidental deletions. MongoDB systems of record require snapshot/PITR backups per deployment capabilities and **restore drills**; sharded clusters must account for config metadata and cross-shard consistency. TTL indexes fit intentionally expiring documents, not arbitrary source records. **The oplog has a finite retention window**, not infinite history.

Conclusion: MongoDB works well as a document/aggregate source of truth when **ACKs, invariants, topology, backups, and restores** satisfy the contract, though replication alone never makes it unconditionally safe.

## 9. Redis: From Cache to Conditional System of Record

Redis supports Strings, Hashes, Lists, Sets, Sorted Sets, and Streams. It excels at caching/sessions and **can act as an authoritative store for fitting lifecycles** when data-loss tolerance, persistence, memory, and failover are verified.

### 9.1. RDB, AOF, Replication, and Loss Windows

| Mechanism | Meaning | Limitations |
| --- | --- | --- |
| **RDB snapshot** | Point-in-time state image | Writes after snapshot can be lost without another recovery source |
| **AOF** | Replayable operation log | Fsync/rewrites and failure model govern durability |
| `appendfsync everysec` | Usually balances I/O with sync frequency | Does not strictly guarantee at most 1s loss across all failures |
| `appendfsync always` | Requests more frequent syncing | Higher latency; does not provide quorum/consensus |
| **Async primary–replica** | Supports failover and replica reads | Recently ACKed writes can still vanish on failover |
| **Sentinel / Cluster** | Manages topology, failover, hash slots | Does not turn multi-key commands into durable cross-node transactions |
| `WAIT` / replica confirmation | Increases evidence replicas received writes | Does not provide consensus zero-loss guarantees |

Redis can meet the goals of **sessions that can be dropped forcing re-login**, yet does not automatically satisfy "every ACKed payment command recovers after full-AZ loss."

### 9.2. TTL and Memory Eviction Are Critical Disqualifiers

With an **eviction** policy enabled, Redis can drop keys under RAM pressure. With `noeviction`, Redis will not drop keys via eviction, **yet writes fail when memory fills up**. TTL keys also expire per schedule.

Illustrative operational checks:

~~~text
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET maxmemory-policy
INFO persistence
INFO replication
~~~

Some managed services restrict these commands; gather info from control planes or metrics instead. These are **inspection commands only**, not instructions to modify production live.

Redis qualifies as a source of truth only if: data loss within bounds is accepted; AOF/RDB/backups are restore-tested; TTL/eviction match the contract; atomic operations/idempotency guard invariants; failover topology is tested; and memory capacity covers the full data lifecycle.

If authoritative data **must never vanish after ACK** and current persistence/replication cannot prove that under required failure scenarios, keep Redis as a **cache/projection** and pick a qualifying system of record.

## 10. Cassandra: Commit Log, Replicas, Consistency, and Tombstones

Cassandra organizes data by partitions, distributes replicas per replication strategy, and lets each statement select its **consistency level**. Writes pass through **commit log and memtable**, flushing later to SSTables. Real write durability depends on commit-log sync settings, acknowledging replica count, topology, storage hardware, and failure model.

### 10.1. Never Treat Replication Factor as Complete Proof

A keyspace with `RF = 3` and writes at `LOCAL_QUORUM` still leaves open questions:

- Which datacenters/AZs hold the three copies, and how independent are their failure domains?
- Is the driver configured with the **local datacenter** matching replica placement?
- How are commit-log syncing, durable storage, and node recovery operated?
- Are long-offline replicas repaired before tombstone protection expires?
- With concurrent writers on one partition, how do values converge?
- On client timeouts, can you tell which replicas received the write?

Cassandra `QUORUM` for ordinary reads/writes **does not provide general linearizable transactions**. Even when quorums intersect, application **read–modify–write** loops race unless guarded with proper conditions.

### 10.2. LWT for Conditional Decisions

Example CQL for a decision record:

~~~sql
CREATE TABLE order_decision_by_id (
    tenant_id    text,
    order_id     uuid,
    operation_id uuid,
    status       text,
    created_at   timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Preventing two requests from creating conflicting decisions for `(tenantId, orderId)`:

~~~sql
INSERT INTO order_decision_by_id
  (tenant_id, order_id, operation_id, status, created_at)
VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

Java Driver 4.x illustration:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

// session: CqlSession configured with keyspace and local DC.
PreparedStatement insertDecision = session.prepare(
    "INSERT INTO order_decision_by_id " +
    "(tenant_id, order_id, operation_id, status, created_at) " +
    "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS"
);

var statement = insertDecision.bind(
    command.tenantId(),
    command.orderId(),
    command.operationId(),
    "CONFIRMED",
    command.createdAt()
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row result = session.execute(statement).one();
if (result == null) {
    throw new IllegalStateException("Missing conditional-write result");
}
boolean applied = result.getBoolean("[applied]");
if (!applied) {
    // Record already exists or condition no longer holds.
    // Query/reconcile operationId; never treat this automatically as success.
}
~~~

`command` is an application DTO. `LOCAL_QUORUM` and `LOCAL_SERIAL` are illustrative; choose based on topology, placement, and consistency bounds. LWT adds coordination/latency overhead, so avoid applying it blindly to high-volume event appends.

**Example limitation:** primary key `(tenant_id, order_id)` does not prevent one `operationId` from being reused across two different orders. If invariants require tenant-wide unique `operationId`s, design a separate decision ledger/key with a proven write boundary. On LWT timeout, outcome may be **unknown to the client**; never emit a fresh command with a new UUID merely for missing an ACK.

### 10.3. Tombstones, TTL, Repairs, and Restores

In Cassandra, TTL and deletes produce tombstones so replicas recognize expired data. Compaction, repairs, tombstone retention, and isolated nodes interact. If a replica misses deletes and returns after tombstones were prematurely dropped, deleted data can **reappear**.

A Cassandra system of record must:

1. Design **partition keys, clustering, and partition bounds** per access pattern, avoiding hot/wide partitions.
2. Specify **retention and TTL** before choosing how event data is partitioned.
3. Monitor commit log, disk, compaction, tombstones, repairs, replication health, and `Unavailable`/timeout errors.
4. Plan distributed snapshot/backups restoring schema/keyspaces/SSTables and metadata—never call one node's snapshot a cluster-wide consistent backup.
5. Test node loss, AZ loss, cluster recovery, and verify acknowledged command IDs.
6. Clarify which invariants fit LWT and which cross-partition invariants belong to another decision store.

**Conclusion:** Cassandra serves well as a system of record for massive distributed events/data when CL, commit-log durability, repairs, retention, and restores are verified. Complex multi-partition transactions cannot be achieved merely by raising replication factor.

## 11. Neo4j: When Graph Relationships Are Authoritative Data

Neo4j stores **nodes, relationships, and properties**. If a graph derives purely from MongoDB/Cassandra events for recommendations, it is a **rebuildable projection**. If `OWNS` edges between accounts and assets are written directly in Neo4j with legal/business weight, the graph can act as a **system of record**, subject to matching transaction, recovery, and audit requirements.

### 11.1. Transaction Boundaries and Constraints

Verify for your exact version, edition, and topology:

- How do transaction commits and transaction logs protect data on crash?
- In clusters, which node subset can acknowledge writes during network partitions?
- Which node identities or ownership properties are guarded by unique constraints?
- Must node and relationship edits share **one transaction** or span multiple workflows?
- Do backups and restores preserve schemas, indexes/constraints, nodes, and relationships?
- How does node deletion affect connected edges, and are business tombstones or audits needed?

Example unique constraint for `Order`:

~~~cypher
CREATE CONSTRAINT order_key_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.id) IS UNIQUE;
~~~

Constraints enforce uniqueness across specified properties, **not all multi-node/multi-edge invariants**. Complex invariants need transactions/Cypher guards and concurrency tests.

### 11.2. Java Driver and Retryable Callbacks

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;
import java.util.UUID;

String createOrderNode(Driver driver, String tenantId, UUID orderId) {
    try (var session = driver.session()) {
        return session.executeWrite(tx -> {
            var record = tx.run(
                "MERGE (o:Order {tenantId: $tenantId, id: $orderId}) " +
                "ON CREATE SET o.status = 'CONFIRMED' " +
                "RETURN o.id AS id",
                Values.parameters(
                    "tenantId", tenantId,
                    "orderId", orderId.toString()
                )
            ).single();
            return record.get("id").asString();
        });
    }
}
~~~

`driver` is initialized and lifecycle-managed; the snippet shows a single decision node. `executeWrite` is a managed transaction; on driver-classified retryable transient errors, **the transaction callback can execute more than once**. Never invoke payments, emails, or external store updates inside the callback without deduplication.

`MERGE` plus constraints supports find-or-create by identity, yet does not guard every state transition. Check existing state and `operationId` on replay. If a response drops post-commit, query by key/decision record rather than creating a node with a new ID.

### 11.3. Graph Backups Must Verify Relationships Too

Replicated graphs can still suffer erroneous deletes across copies. A backup with approximate node counts yet missing `[:OWNS]` edges or broken constraints **fails to restore business invariants**. Restore drills must check:

- Nodes and relationships preserve cardinality, properties, direction, and identity.
- Unique constraints, indexes, and core traversal queries function again.
- Neo4j/driver versions, transaction logs, and operational resources align.
- Replaying events from the graph post-restore produces no duplicate side effects.

Bookmarks support **causal consistency / read-your-writes**, yet **never replace backups, write durability, or transactions**. Nor do they prove Cassandra/Redis projections caught up with the graph.

## 12. Comparison Matrix for Choosing System-of-Record Roles

| Criterion | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| **Natural model** | Document / aggregate | Key-value and in-memory structures | Wide-column by partition/access pattern | Nodes / relationships |
| **Durability settings to inspect** | Write concern, journal, replica set, shards | RDB, AOF, fsync, replication, failover | Commit log, consistency level, replicas, repairs | Transaction log, commits, cluster/consensus |
| **Invariant protection** | Unique indexes, CAS, transactions | Atomic commands, Lua, WATCH; limited scope | LWT/IF, key design; transaction limits | Constraints, transactions, conditional Cypher |
| **Self-inflicted loss risks** | Configured TTL indexes | TTL, eviction, async failover and persistence policy | TTL/tombstones/repair, retention settings | App cleanup/backup/retention procedures |
| **Recovery** | Snapshots/PITR per deployment, restore indexes/metadata | Independent AOF/RDB backups, restore tests | Distributed backups, schemas and data/repairs | Restore nodes/relationships/schemas/tx logs |
| **Notable limits** | Document size, shard keys, transaction overhead | Memory, eviction, failover loss | Hot partitions, LWT scope, repairs | Graph traversals/supernodes, cluster and tx scope |
| **Qualifies as source when...** | Aggregates have verified decisions and backups | Acceptable bounded loss and proven persistence/policy | Large distributed data with fitting CL/repair/restore | Graph relationships are truly authoritative and tx/backups comply |

Avoid absolute labels like **"MongoDB/Neo4j are always durable," "Redis is only a cache," or "Cassandra is always eventually consistent."** Each has multiple configurations and failure modes. **The very same store** can qualify for sessions yet disqualify for money-transfer decisions.

### 12.1. The Source-of-Truth Identification Test

Ask:

> If we wipe this store right after telling the user "succeeded," can we accurately reconstruct the decision from **another designated and tested source**?

- **Yes, rebuild tested:** the store can act as a cache or projection.
- **No:** it is a system-of-record candidate requiring all durability, retention, invariant, and recovery criteria.
- **Unclear:** the architecture has not defined ownership yet; do not declare any store authoritative yet.

If an event log holds authoritative events and MongoDB stores a rebuildable current-state projection, then **the event log may be the system of record**; MongoDB still warrants backups to speed up RTO, yet its architectural role shifts.

## 13. Java: Command Contract for a System of Record

A repository for critical decisions must not collapse **success, business rejection, and connection errors** into a `boolean`. For example:

~~~java
import java.util.UUID;

record ConfirmOrderCommand(
    UUID operationId,
    UUID orderId,
    String tenantId
) {}

sealed interface ConfirmOutcome
    permits ConfirmOutcome.Committed,
            ConfirmOutcome.Rejected,
            ConfirmOutcome.Indeterminate {

    record Committed(UUID operationId) implements ConfirmOutcome {}
    record Rejected(String reason) implements ConfirmOutcome {}
    record Indeterminate(UUID operationId) implements ConfirmOutcome {}
}

interface AuthoritativeOrderStore {
    ConfirmOutcome confirm(ConfirmOrderCommand command);
    ConfirmOutcome lookupDecision(UUID operationId);
}
~~~

`operationId` must **stay identical across all retries**. Having a UUID in the DTO **does not automatically grant idempotency**: the backend must persist the operation ID alongside the business effect within an atomic/consistent boundary, guard races between two callers sharing an ID, and compare payloads to catch key reuse with altered intent.

### 13.1. Decision and Reconciliation Flow

~~~text
POST /orders/confirm with operationId
             |
             v
Validate actor, tenant, payload, business rules
             |
             v
Look up existing decision record?
    | Found                   | Missing
    v                         v
Return recorded decision   Conditional write at authoritative source
                                    |
                       +------------+-----------+
                       |                        |
                    Committed                Timeout/Unknown
                       |                        |
                       v                        v
                 Return result         Reconcile same operationId
                                       or return Indeterminate
~~~

Checking `operationId` before writing is **insufficient** if two requests both read "missing." You need a unique constraint, CAS, transaction, or equivalent decision mechanism to eliminate races at the write point.

When a client sends the same `operationId` with a different payload, never treat it as a valid new command. If the operation ID expires from the dedupe window before the caller finishes retrying, the system risks double-processing; decision-ledger retention must match workflow lifetime.

### 13.2. Outbox and Projections from the Authoritative Source

~~~text
Transaction at source of truth
  +-- update Order decision
  +-- save outbox event if same transaction is supported
COMMIT
   |
   v
Outbox publisher (stable eventId, retryable)
   |
   +--> Redis cache / OrderView
   +--> Cassandra read model
   +--> Neo4j graph projection
   |
   v
Idempotent consumers, replayable
~~~

If the chosen store **does not support persisting the decision and outbox within the required transaction boundary**, design an alternative recovery mechanism such as an authoritative event log, saga, or command journal. Never call four database APIs in one Java method and claim a cross-store transaction.

Projection lag does not mean lost orders at the source. Never return 404 simply because Redis/Cassandra/Neo4j have not updated yet when MongoDB confirmed the write. Some APIs can tolerate lagged views and show "syncing"; APIs making final decisions must consult the authoritative source.

## 14. Safely Migrating and Changing a System of Record

Changing a system of record is riskier than swapping a cache: one bug can produce two conflicting authorities or lose unique data.

### 14.1. Expand – Migrate – Cut Over – Contract Steps

1. **Expand:** deploy new schema/readers able to read legacy formats; standardize UUID, timestamp, and currency serialization.
2. **Backfill:** copy historical records with checkpoints, checksums, and per-key counts without blocking or dropping live incoming writes.
3. **Track post-snapshot changes:** use CDC, event streams, watermarks/sequences, or runbook write freezes to avoid losing T+1 data.
4. **Verify:** reconcile operation ID sets, business decisions, totals, relationship constraints, and query behavior.
5. **Controlled cutover:** define the exact point when the new writer assumes decision authority; avoid split-brain dual authority.
6. **Rollback window:** ensure new data/formats remain readable by legacy code/store if reverting; never assume server rollback is always trivial.
7. **Contract:** decommission the old source only after recovery, retention, backups, and reconciliation pass approval.

Direct **dual writes** (`write MongoDB; write Neo4j`) are not atomic. If step one succeeds and step two fails, ownership must clearly dictate which step retries; never accept random divergent outcomes.

### 14.2. Restores Can Replay Side Effects

After restoring a snapshot, an old outbox may hold events already published and processed before the crash. Consumers must deduplicate by event ID with adequate retention; external payments must reconcile via provider idempotency keys. **Rolling back a database does not roll back a completed bank transaction.**

Additionally, older backups can contain user data legitimately deleted after the snapshot timestamp. Restoration must reapply deletions or equivalent safeguards before exposing resurrected data to traffic.

## 15. Security and Compliance Are Part of Durability

If backups are durably stored yet decryption keys are lost, the organization **still cannot recover data**. If one operational account has privileges to wipe both the cluster and backups, data-loss risk exceeds a disk-only failure model.

Requirements:

- **Least privilege:** Java services receive access only to needed collections/keyspaces/databases/keys; separate backup/restore privileges where appropriate.
- **Encryption:** TLS in transit, encrypted data and backups at rest, keys managed via KMS/keystore with tested key recovery.
- **Tenant isolation:** tenant ID enforced in keys/queries/constraints per model, never relying solely on UI list filtering.
- **Audit trail:** record who made decisions, operation ID, version, timestamp, and reason, without logging secrets or excessive sensitive payloads.
- **Data residency and deletion:** source data, backups, archives, logs, and projections obey approved geographic and retention rules.
- **Human-error protection:** alerts on bulk deletions, deletion-protected backups, approvals for risky migrations, periodic restore drills.
- **Incident response:** ability to revoke credentials, rotate keys, restore from clean copies, and reconcile indeterminate commands.

A system marketed as storage-"durable" without IAM, isolated backups, or DR decryption capability may **fail operational eligibility** as a system of record.

## 16. Measuring and Testing Durability

Maintain a **controlled fault matrix** in staging with production-like topology. Never sever networks, wipe data, or break quorum in production without explicit approval, backups, and runbooks.

| Scenario | What to verify | Failure symptom |
| --- | --- | --- |
| Process crash right after ACK | Do confirmed decisions recover? | "Succeeded" order disappears |
| Lose node holding recent writes | Does failover retain data per policy? | Rollback exceeds committed RPO |
| 2+1 network partition | Which side accepts writes? | Both sides confirm mutually exclusive invariants |
| Response lost after commit | Does retrying same operation ID prevent duplicates? | Two orders created or customer double-charged |
| Accidental logical delete | Can pre-error restore succeed? | Replicas are healthy yet data stays deleted |
| Corrupted backup / lost permissions | Does the system alert and have fallback? | Failure discovered only during real outage |
| Clean-environment restore | Are schemas/indexes/codecs/keys intact? | Server boots yet Java fails to read data |
| Redis OOM / TTL | Are authoritative keys lost unexpectedly? | Records vanish or get evicted |
| Cassandra replica returns late | Do tombstones/repair stop deleted-data resurrection? | Deleted records reappear |
| Neo4j graph restore | Are edges and constraints intact? | Nodes survive yet ownership edges are wrong |
| Schema migration | Can old money/ID/time records be read? | Lost precision or decoding errors |
| Backfill under active writes | Are post-watermark records captured? | T+1 orders missing in new source |
| Outbox replay post-restore | Do consumers block duplicate events/side effects? | Duplicate emails or double charges |

### 16.1. Recommended Metrics

~~~text
durable_write_latency_p95_p99
write_ack_failures_by_reason
indeterminate_write_total
replication_lag_and_quorum_health
backup_last_success_age
backup_integrity_failures
restore_drill_rpo_rto_observed
outbox_pending_and_oldest_event_age
projection_lag_by_consumer
ttl_expired_and_unexpected_evictions
disk_free_bytes_and_growth_rate
cassandra_repair_and_tombstone_health
mongodb_oplog_window_and_replica_lag
neo4j_transaction_log_and_cluster_health
~~~

These names are a **proposed model**, not verbatim metrics exported by every product. Map them to your server, driver, and observability stack. Never attach high-cardinality raw order IDs or tenant IDs as metric labels; use traces/logs with appropriate access and retention.

### 16.2. A Verifiable Experiment Record

~~~text
Failure scenario: loss of one availability zone
Expected: commands ACKed under write policy X survive
Observed: command ID counts before/after + decision checks
Integrity: unique IDs, status transitions, monetary totals
Recovery: elapsed time until reads/writes resume
Side effects: zero duplicate payments/emails/events
Evidence: cluster config, build/driver versions, test ID, timestamp
Conclusion: PASS or FAIL, with observed boundaries
~~~

A successful drill **is not just pods turning green**. You must prove confirmed decisions **neither vanished nor changed meaning**, and measured RPO/RTO stayed within targets.

## 17. Decision Example for a Polyglot Java System

| Data | Invariants / lifecycle | Conditional choice | What to verify |
| --- | --- | --- | --- |
| **Paid orders** | Non-duplicate, long retention, recoverable | MongoDB as source; Redis cache | Unique/operation IDs, write concern, backup/PITR, restore |
| **Login sessions** | Auto-expire; loss can require re-login | Redis as session source | TTL, auth/security, persistence, and acceptable loss |
| **Non-rebuildable event history** | Durable, long-term retrieval | Cassandra or fitting authoritative event log | RF/CL, commit log, retention, repair/restore |
| **Recommendation edges** | Rebuildable from events | Neo4j as projection | Idempotent ingestion, rebuilds, projection lag |
| **Asset ownership edges** | Must not vanish; auditable | Neo4j can be source | Transactions/constraints, backups, audits, migrations, DR |

This is an **illustrative proposal**, not a mandate to deploy all four stores. A complete event log could be authoritative while document and graph stores act as projections; conversely, if event logs are short-lived and Cassandra holds the sole copy, Cassandra must meet system-of-record standards.

### 17.1. When Must You Reject System-of-Record Eligibility?

1. Cannot explain **what ACK guarantees** after node crash, failover, or zone loss.
2. No **restorable backups**, only replicas.
3. TTL, eviction, or purge jobs can drop data outside policy.
4. No mechanism protecting **invariants** across racing writers.
5. No handling for **post-commit timeouts** and duplicate prevention.
6. Two stores can independently write **final decisions** without ownership rules.
7. No accountable owner or runbook for backups, repairs, migrations, audits, and decryption keys.

In those cases, **demote the store to a cache/projection**, fix configuration, add authoritative safeguards, or pick another technology. Never dismiss risks by saying "the database has replication enabled."

## 18. Practical Exercises

A Java app handles `POST /checkout`, returning `orderId` once the order is confirmed. MongoDB stores orders, Redis caches carts/display stock, Cassandra stores event history, and Neo4j holds customer–order links. Payments occur via an external gateway.

1. Identify **authoritative sources** for Order, Inventory, Payment Decision, event history, and graph. Mark which data is rebuildable.
2. Write the **ACK** contract for `confirmOrder(operationId)`: when to return `Committed` vs. `Indeterminate`, and which replication/transaction conditions to test.
3. Build an **RPO/RTO matrix** for process crash, AZ loss, and accidental collection deletion. Contrast replica failover with PITR against logic bugs.
4. Evaluate Redis as inventory source with eviction enabled and hourly RDB snapshots only. Propose how to prevent overselling and bound data loss.
5. Evaluate Cassandra as an authoritative event store: partitioning, CL, commitlog, LWT where needed, repairs, TTL, and backups.
6. Evaluate Neo4j as an authoritative ownership store: constraints, transactions, node/edge deletion controls, graph restores, and auditing.
7. Design `operationId` and a decision ledger: if MongoDB commits yet the response drops, how do the service and payment gateway reconcile?
8. Plan a live migration from MongoDB to a new source under active writes: snapshot, backfill, CDC/watermarks, cutover, and rollback.
9. Generate 1,000 test command IDs, back up, write a new batch, inject controlled failures, restore, and compare IDs/decisions before and after. Measure RPO/RTO and duplicate events/emails/payments.
10. Design a dashboard covering backup age, restore drills, unknown commits, replica lag, projection lag, and unexpected evictions.

A strong solution explains **why** a store receives decision authority, **how durable ACKs are proven** under the chosen failure model, and **which failing scenarios require rejection or redesign**.

## 19. Key Principles to Remember

A store qualifies as a **system of record** when the organization **defines and verifies**: who owns decisions, how durable data is after an ACK, how invariants are guarded, how much data can be lost per incident, how long restores take, and how data is retained/erased.

For **MongoDB**, verify write concern/journaling, unique constraints/transactions, and backups/PITR. For **Redis**, verify AOF/RDB, async replication, TTL/eviction, and loss bounds. For **Cassandra**, verify commit logs, consistency levels, repairs, tombstones, and distributed backups. For **Neo4j**, verify transactions/constraints, clustering, graph restores, and audits. **No store is exempt from restore testing merely because it uses replication.**

In Java, preserve `operationId`, apply conditional updates where needed, distinguish `Committed`, `Rejected`, and `Indeterminate`, and sync caches/projections from the source via idempotent outbox/event replay. **A system of record is not simply where data is written first; it is where the system can prove and recover correct decisions across failures and the entire data lifecycle.**
