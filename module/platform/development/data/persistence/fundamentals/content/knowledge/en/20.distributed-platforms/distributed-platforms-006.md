# Leader-Based Writes and Failover

## 1. Why Does a Distributed Storage System Need a Leader?

A Java application storing orders on a single database can read and write over the same connection. As availability demands grow, the system deploys additional data copies across multiple machines. This raises a critical question: **if two machines both receive an update for the same record, who decides the order and final outcome?**

In a **leader–follower** architecture (also called primary–replica), one **leader** node is granted authority to process writes for a scope of data. **Follower** nodes receive those changes via replication. When the leader fails, the system can select an eligible follower as the new leader, update routing, and continue serving writes.

This topic sits in the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is to understand how a write travels from Java to storage, where acknowledged data resides, why failover can lose data or cause duplicate writes, and how to combine transactions, concurrency control, retries, and observability.

> **Foundational question:** When the API returns "write succeeded," against **which failure modes** has the system protected that change, and is the new leader guaranteed to carry previously acknowledged writes?

After this lesson, learners should be able to describe the write path, distinguish async/sync replication from consensus protocols, explain **split-brain**, **fencing**, **quorum**, and **term/epoch**, design retries with operation identifiers, and construct verifiable failover tests.

## 2. Roles of Leader, Follower, Client, and Coordinator

| Component | Primary role | What must not be silently assumed |
| --- | --- | --- |
| **Leader / primary** | Accepts authoritative writes, orders/executes changes within its owned scope | Simply claiming to be leader means write authority is still valid |
| **Follower / replica** | Receives, stores, and optionally applies changes from the leader | Having received a record means flushed, applied, or ready to serve latest reads |
| **Client / Java service** | Sends commands, receives results, keeps operation IDs, handles timeouts | A timeout proves the transaction did not commit |
| **Router / proxy / discovery** | Directs writes to the current leader endpoint | Routing updates instantaneously and can never point to an old leader |
| **Failover controller** | Observes failures, decides or coordinates promotion, reconfigures nodes/routing | Seeing a lost connection means the prior node is definitely dead |
| **Coordination state store** | May store terms, ownership, or cluster config depending on architecture | All products use the same election protocol |

```mermaid
flowchart LR
    A["Java API / client"] --> R["Router / leader discovery"]
    R --> L["Leader: accepts writes"]
    L --> W["WAL / log + data"]
    L --> F1["Follower A"]
    L --> F2["Follower B"]
    F1 --> Q["Read from replica if contract allows"]
    F2 --> Q
    M["Monitor / failover controller"] -.-> L
    M -.-> F1
    M -.-> F2
```

With **single-leader replication**, writes for the same scope go to the leader. Systems may split data into multiple **partitions/shards**, each with its own leader; "single leader" means **one leader per data scope**, not necessarily one single leader for the entire cluster.

Do not confuse a storage **leader** with an application leader or a cron-job lock leader. Electing one pod as leader to run a batch job **does not grant write authority** across database copies or guarantee two nodes never execute side effects concurrently.

## 3. Path of a Normal Write Command

Suppose a client sends an order-creation request with `operation_id = K`:

```mermaid
sequenceDiagram
    participant C as Java client
    participant L as Leader
    participant A as Follower A
    participant B as Follower B
    C->>L: Create order K
    L->>L: Validate transaction, write WAL/log
    L-->>A: Replicate record
    L-->>B: Replicate record
    A-->>L: ACK at a write/flush/apply milestone
    B-->>L: ACK if part of wait condition
    L->>L: Configured commit/ACK condition met
    L-->>C: Success, order_id=O1
```

This diagram is a **conceptual flow**. The exact order of local writes, sending to replicas, flushing, committing, and returning ACKs depends on the DBMS/protocol. Some systems let the leader return success once local WAL flushes while followers have received nothing yet; others wait for a set of replicas; others replicate logs via quorum and declare commit only upon satisfying majority rules.

An **HTTP-level success** also fails to fully describe durability. To evaluate accurately, separate:

1. **Statement executed:** `INSERT`/`UPDATE` ran on the leader, yet the transaction may not have committed.
2. **Local commit/flush:** the leader confirmed the transaction per local durability policy.
3. **Replication write/flush/apply:** replicas received, buffered, durably flushed, or applied WAL/logs, depending on the system.
4. **Cluster commit:** a protocol or policy met its required conditions before publishing the outcome.
5. **API response:** the Java application received DB ACK and replied to the client; the response can drop on the network even when commit occurred.

**Never infer "replicas have the record" from "leader ACKed"** if configured to wait locally only. Nor equate a network-receive ACK with a durable flush ACK.

## 4. Three Replication Policies and Durability Trade-offs

| Illustrative policy | Typical condition used to ACK writes | Benefits | Risks, trade-offs |
| --- | --- | --- | --- |
| **Asynchronous replication** | Leader completes local commit without waiting for followers | Low write latency, tolerates slow replicas | If leader is lost before records reach the promoted follower, acknowledged writes can be lost |
| **Synchronous replication** | Waits for one or more followers to reach a configured milestone | Shrinks write-loss window across failover when choosing the right copy | Raises latency; can block writes when eligible followers are missing |
| **Consensus/quorum commit** | Protocol requires log acceptance/recording by a quorum under system rules | Helps maintain one consistent write history across leader changes under protocol assumptions | Coordination overhead, quorum dependency, requires proper election and leader fencing |

"Synchronous" alone is insufficient to conclude safety. Ask **synchronous to which milestone**: did the replica merely *receive*, *write*, *flush*, or *apply*? ACKing upon receiving bytes does not keep those bytes safe if the replica's OS crashes before flushing.

### Why Can Asynchronous Replication Lose Acknowledged Writes?

```text
T0  Leader L has order_count = 10, Follower F also = 10
T1  Client sends create order K to L
T2  L writes and COMMITs order K, returns ACK success; count = 11
T3  WAL/log for K has not reached F; F still has count = 10
T4  L is permanently lost, unrecoverable
T5  Controller promotes F to new leader
T6  Client reads new leader: order K is missing
```

This is **failover data loss relative to acknowledged state**, not a dirty read. Write K may have genuinely committed and persisted to L's disk, yet the sole node holding it vanished. If L only disconnected temporarily and later returns, the system must also resolve the fact that L's log history and the new leader's may have diverged.

### Synchronous Replication Still Needs Proper Failover

Suppose the leader ACKs only after follower F1 **flushes** log K. If L dies and the controller promotes **F2** (lacking K) instead of F1, record K can still disappear from active service. Synchronous policy only helps RPO targets when **new-leader selection rules preserve records considered committed**.

Failover workflows, promotion authority, fencing, and candidate log criteria are integral to the durability commitment—not optional operational details.

## 5. When Must a New Leader Be Elected?

A system may consider failover when:

- The leader crashes, its process dies, or hardware loses power.
- The leader is network-isolated from most of the cluster.
- The node stays up yet fails to respond to writes within a timeout threshold.
- Planned maintenance intentionally transfers primary ownership to another node.
- The leader node loses storage access or has ownership revoked by the coordinator.

**Unresponsiveness does not prove death.** Network partitions, long GC pauses, I/O stalls, or scheduler delays can make a healthy leader look dead to peers. If two sides of the network simultaneously assume write authority, state can diverge.

```mermaid
flowchart TD
    A["Leader unresponsive"] --> B{"Crashed or merely unreachable?"}
    B --> C["Assess whether old leader can still write"]
    C --> D["Revoke write authority / fence if needed"]
    D --> E["Pick candidate eligible by log/data"]
    E --> F["Elect/promote new leader per protocol"]
    F --> G["Update router and write path"]
    G --> H["Verify read/write + reconcile prior ACKs"]
```

These steps are a **target checklist**, not an implication that every product executes them sequentially in that order. Consensus protocols may unify several steps into election and commit rules. For streaming-replicated databases, an external controller and write-authority governance may be mandatory.

## 6. Split-Brain: Two Nodes Both Think They Are Leader

**Split-brain** occurs when two entities can concurrently claim write authority over the same data scope—for example, old primary L keeps serving requests while follower F has been promoted as the new primary.

```text
                 NETWORK PARTITION

Client A -> old L -> COMMIT order O1
           [cannot see controller/F]

Client B -> new F -> COMMIT order O2
           [promoted]

When network heals:
L has write history ... O1
F has write history ... O2
The two histories do not automatically merge into one valid transaction order.
```

If both sides accept writes:

- `UNIQUE`, foreign keys, and DB constraints apply **within each branch**, never arbitrating across two independent leaders.
- Two nodes may create the same order ID with different payloads.
- Re-syncing is not simply "keep the newer one" by timestamp; wall-clock time cannot reliably determine rightful ownership.
- Data loss or overwrites risk occurring when picking one branch as authoritative, alongside external side effects emitted by the discarded branch.

Split-brain cannot be fixed merely by increasing timeouts. Timeouts too long slow down failover; timeouts too short raise false positives. You need a **single-writer authorization rule** within the protected scope.

### Fencing — Stopping the Old Leader from Writing

**Fencing** prevents an actor that lost ownership from performing writes, even if that actor never received notice it was replaced. Forms include:

1. **Powering off / blocking the old writer:** isolating the old primary's machine, infrastructure, or access before promoting the new node (exact mechanism depends on infrastructure).
2. **Conditional expiring leases:** write authority holds only while the actor's lease remains valid; be extremely careful with long pauses, clocks, and network partitions.
3. **Monotonically increasing fencing tokens / epochs:** each grant of write authority issues a higher token; the execution target **checks the token** and rejects stale ones.
4. **Consensus protocols:** election and commit rules ensure an old node can no longer **validly commit** after losing its term and quorum, provided all participants obey the protocol.

A token only works if **the target receiving write commands actually verifies the token**. If a client merely holds `epoch=42` in memory while the database or storage ignores epochs, data remains unprotected.

## 7. How Term/Epoch, Log Position, and Quorum Differ

In systems using a Raft-like election protocol, a **term** is a monotonically increasing election era. A leader from a newer term serves under protocol conditions; requests carrying stale terms can be rejected.

| Concept | Meaning | Key caution |
| --- | --- | --- |
| **Term / epoch** | Generation of ownership or leadership era | Not a business record timestamp |
| **Log index / position** | Position of an entry in an ordered log | Must pair with mechanisms guaranteeing the entry is committed |
| **Commit index** | Position up to which the log is considered committed per protocol | Not equivalent to merely "leader wrote up to here" |
| **Quorum** | Set of nodes with sufficient votes/ACKs per rules | Quorum size and quorum intersection are critical |
| **Fencing token** | Value/condition blocking an actor whose authority expired | Effective only if the protected resource checks it |

With **majority quorum** in a fixed membership of N nodes, any two majorities intersect. That helps prevent two different leaders from both obtaining valid quorums to commit conflicting logs under the protocol. Yet intersection **is not sufficient on its own**: you still need voting rules, elections, term updates, and candidate log-completeness checks.

Example 3-node consensus cluster:

```text
Node A: leader term 12
Node B: follower term 12
Node C: follower term 12

A appends entry K to log.
A and B persist entry per protocol conditions: 2/3 majority reached.

A loses connectivity.
B is elected in term 13 per proper election/log rules.
Committed updates must not disappear from the valid history.
```

This example explains a **conditional consensus protocol**, not how default PostgreSQL streaming replication operates. Furthermore, "persisting to log" must honor system durability contracts and storage layers to survive the targeted crash class.

### Do Not Equate PostgreSQL Streaming Replication with Raft

Standard PostgreSQL primary–standby uses **physical WAL streaming replication** and standby-configured sync settings. PostgreSQL does not turn every `COMMIT` into a Raft commit simply by adding replicas.

A failover orchestrator may use an external state/consensus store to make leadership decisions, yet that does not guarantee an ACKed WAL record exists on the promoted node. Inspect **both PostgreSQL's replication/commit rules and promotion/fencing rules**.

## 8. PostgreSQL: Primary Status, WAL, and Synchronous Standbys

### On a Node with an SQL Connection

```sql
-- true: node is in recovery/standby; false: not in recovery.
SELECT pg_is_in_recovery();

-- Commit wait settings (subject to read permissions).
SHOW synchronous_commit;
SHOW synchronous_standby_names;
```

In PostgreSQL, `synchronous_commit` has several modes:

| Mode | Conceptual ACK condition | Limits |
| --- | --- | --- |
| `off` | Allows returning commit without waiting for local WAL flush | Risk of losing recent commits if DB/OS crashes before flush |
| `local` | Waits for WAL flush on primary | Does not wait for standbys |
| `remote_write` | With sync standby: waits until record reaches write stage on standby | Standby write is not necessarily a durable flush |
| `on` | Waits for local flush; if sync standby configured, waits for WAL flush on standby per rules | Does not guarantee across failover if wrong node is promoted |
| `remote_apply` | With sync standby, waits until data is applied so it is visible on that standby | Apply latency can be significant; does not mean all standbys caught up |

**Important:** without an appropriate synchronous standby configured, a setting like `on` mainly indicates local flush commitment; never assume cross-node WAL synchronization.

### Observing from the Primary

```sql
-- On primary, inspect connected streaming replica progress.
SELECT application_name,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn
FROM pg_stat_replication;

-- Primary WAL position (observe in the same timeframe).
SELECT pg_current_wal_lsn();
```

`pg_stat_replication` reflects streaming standby connections currently observed by the primary; it is not a list of every node eligible for failover. `write_lsn`, `flush_lsn`, and `replay_lsn` denote distinct milestones. Check permissions, stat refresh frequency, and connection state.

### Observing from a Standby

```sql
SELECT pg_is_in_recovery(),
       pg_last_wal_receive_lsn(),
       pg_last_wal_replay_lsn(),
       pg_last_xact_replay_timestamp();
```

`pg_last_xact_replay_timestamp()` helps observe when the most recent transaction replayed, yet **is not absolute replication lag**. If the primary has no new transactions, the timestamp ages even when the standby is completely caught up. Compare LSNs alongside primary status and lag/timestamp signals to avoid false alerts.

**LSN is not a business transaction ID**; it is a position in the WAL stream. When switching primaries, timelines and WAL histories can diverge; never arbitrarily compare positions from two independent timelines as a global application sequence number.

### Failover Requirements

A PostgreSQL deployment must decide:

1. Use asynchronous or synchronous standbys, and wait for which milestone (`write`, `flush`, `apply`)?
2. Which candidate holds enough data to retain acknowledged commits?
3. Who is authorized to promote a new node; what fences the old primary if it only lost network?
4. How will routers/pools drop old connections and route writes to the new primary?
5. When the old primary returns, how is it re-synced/rebuilt onto the new timeline instead of writing independently?

This is a **protocol and operations** problem, not a single `SELECT pg_is_in_recovery()` or a DNS edit.

## 9. RPO, RTO, and Availability Under Network Partitions

A failover architecture must state two explicit targets:

- **RPO (Recovery Point Objective):** maximum acceptable data loss upon recovery, usually expressed in time or acknowledged transactions.
- **RTO (Recovery Time Objective):** maximum desired time to restore service capability after an incident.

With asynchronous replication, RPO on permanent primary loss can be greater than 0 because followers may miss acknowledged transactions. With synchronous replication, achieving `RPO=0` **within a clearly defined failure scope** requires matching ACK rules, storage, standby selection, and failover/fencing.

| Priority | Common design consequence | What must be tested |
| --- | --- | --- |
| Very fast writes | Less waiting on network/replicas | Count of ACKed transactions lost during failover |
| Minimize loss of ACKed writes | Wait for eligible replicas/quorum | p95/p99 commit latency, behavior when replicas slow down |
| Low RTO | Automated health checks, leader election, routing | False failovers, split-brain, client reconnects |
| No diverged writes | Fencing or strict quorum conditions | Network partitions / old leader returning |
| Allow follower reads | Offload reads from leader | Replica lag, read-your-writes, non-monotonic reads |

During a network partition, a system requiring write quorum may **reject or stall writes** in the non-quorum partition. That is an intentional choice to avoid unmergeable write histories, not necessarily "the database broke." A system letting both partitions write independently must explicitly define conflict detection and resolution, operating a different consistency model.

Do not use "CAP" as a substitute for specification: state clearly **operation types**, **data scope**, **network faults**, **read types**, **ACK commitments**, and **post-failover rules**.

## 10. How Does Failover Affect Java/JDBC?

When the primary changes, Java applications may hit:

1. Active connections severed mid-transaction.
2. Connection pools holding stale sockets or old endpoints.
3. Writes routed mistakenly to a standby returning read-only errors.
4. DNS/proxy propagation delays sending some requests to the old node.
5. `COMMIT` succeeded while the response dropped; caller has an unknown outcome.
6. Lagging read replicas returning "record not found" even though the primary wrote it earlier.

**Do not use "connection refused" to conclude every transaction rolled back.** Failing **before sending operations** carries different risk from failing **after sending `COMMIT`**. When commit outcome is unknown, retrying with a fresh command can cause duplicate writes.

### Stage-by-Stage Handling Table

| Failure stage | What caller can know | Handling |
| --- | --- | --- |
| Cannot acquire connection | No SQL sent on that connection | Wait for new leader readiness, get a fresh connection, bound retries |
| Mid-transaction, before commit | No commit confirmation; connection may be broken | Discard bad connection, verify state/rollback if possible, retry safely per business rules |
| After sending `COMMIT`, response lost | **Commit may have occurred** | Look up by operation ID or retry idempotently with the same ID |
| Received commit success, then failover | Write was ACKed under prior config | Verify against durability/failover contract; do not assume every replica has it |
| Reading from follower after failover | May hit old snapshot or misrouted node | Use authoritative read path/token if read-your-writes is required |

In all cases, **unbounded automatic retries** can overwhelm a freshly failed-over cluster. Enforce retry budgets, exponential backoff with jitter, total timeouts, and circuit breakers; distinguish permanent errors like bad credentials/schemas from transient leader-switch errors.

## 11. PostgreSQL/JDBC Example: Creating Orders with a Stable Operation ID

To retry safely across leader changes, the application needs a **stable operation identifier** unchanged across retries of the same intent. It does not replace durability policies, yet prevents an operation from being **executed twice on the same authoritative data history**.

Illustrative schema:

```sql
CREATE TABLE inventory (
    tenant_id UUID NOT NULL,
    sku TEXT NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE created_orders (
    tenant_id UUID NOT NULL,
    operation_id UUID NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    order_id UUID NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, operation_id),
    UNIQUE (tenant_id, order_id),
    FOREIGN KEY (tenant_id, sku) REFERENCES inventory(tenant_id, sku)
);
```

Business conditions:

- Same `tenant_id` + `operation_id` + canonicalized payload creates **one order**, even on post-timeout retries.
- Same operation ID with a different payload is rejected; never reuse that ID for a new intent.
- Deduct inventory and insert order in **the same transaction**.
- `UPDATE inventory` enforces `available >= quantity` to guard against concurrent clients.
- `tenant_id` must come from the API's authenticated principal, never trusting client-supplied fields.

Java 17+ snippet using a `DataSource` configured to **route to the current authoritative primary**. Router/datasource failover must be built and verified separately.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public UUID createOnce(
            UUID tenantId, UUID operationId, String payloadHash,
            String sku, int quantity) throws SQLException {
        if (tenantId == null || operationId == null
                || payloadHash == null || !payloadHash.matches("[0-9a-f]{64}")
                || sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order command");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);
            try {
                UUID candidate = UUID.randomUUID();
                boolean inserted = insertOrder(
                        connection, tenantId, operationId, payloadHash,
                        candidate, sku, quantity);

                UUID result;
                if (inserted) {
                    int changed = decreaseInventory(
                            connection, tenantId, sku, quantity);
                    if (changed != 1) {
                        throw new IllegalStateException(
                                "Unknown SKU or insufficient inventory");
                    }
                    result = candidate;
                } else {
                    result = loadExisting(
                            connection, tenantId, operationId, payloadHash);
                }

                connection.commit();
                return result;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private static boolean insertOrder(
            Connection c, UUID tenantId, UUID operationId,
            String payloadHash, UUID orderId,
            String sku, int quantity) throws SQLException {
        String sql = """
            INSERT INTO created_orders
                (tenant_id, operation_id, payload_hash, order_id, sku, quantity)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (tenant_id, operation_id) DO NOTHING
            RETURNING order_id
            """;
        try (PreparedStatement st = c.prepareStatement(sql)) {
            st.setObject(1, tenantId);
            st.setObject(2, operationId);
            st.setString(3, payloadHash);
            st.setObject(4, orderId);
            st.setString(5, sku);
            st.setInt(6, quantity);
            try (ResultSet rows = st.executeQuery()) {
                return rows.next();
            }
        }
    }

    private static int decreaseInventory(
            Connection c, UUID tenantId, String sku, int quantity)
            throws SQLException {
        String sql = """
            UPDATE inventory
            SET available = available - ?
            WHERE tenant_id = ? AND sku = ? AND available >= ?
            """;
        try (PreparedStatement st = c.prepareStatement(sql)) {
            st.setInt(1, quantity);
            st.setObject(2, tenantId);
            st.setString(3, sku);
            st.setInt(4, quantity);
            return st.executeUpdate();
        }
    }

    private static UUID loadExisting(
            Connection c, UUID tenantId, UUID operationId,
            String payloadHash) throws SQLException {
        String sql = """
            SELECT payload_hash, order_id
            FROM created_orders
            WHERE tenant_id = ? AND operation_id = ?
            """;
        try (PreparedStatement st = c.prepareStatement(sql)) {
            st.setObject(1, tenantId);
            st.setObject(2, operationId);
            try (ResultSet rows = st.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("Retryable missing operation outcome");
                }
                if (!payloadHash.equals(rows.getString("payload_hash"))) {
                    throw new IllegalArgumentException(
                            "Operation ID used with another request");
                }
                return (UUID) rows.getObject("order_id");
            }
        }
    }
}
```

**Explanation:** if the first attempt committed and the data remains in the current primary's serving history, a retry with the same operation ID reads back the existing `order_id` without deducting inventory again. If the first attempt rolled back, the claim insert also rolled back, so the retry executes cleanly.

In PostgreSQL at `READ COMMITTED`, `ON CONFLICT DO NOTHING` may return no rows when racing with a concurrent transaction; the subsequent `SELECT` is a **new statement** that sees committed state under a new snapshot once contention resolves.

**Important limitations:** this code **does not** elect leaders, guarantee `RPO=0`, or handle all failover cases. If an earlier ACKed commit **is lost during asynchronous failover**, the operation ID record may also disappear; retrying on the new leader re-executes the operation on the new history. That does not erase external side effects emitted during the old commit. If effects must survive failover, choose matching durability/replication policies and reconciliation.

When `connection.commit()` throws due to a lost response, the `rollback()` in `catch` only attempts to clean up a still-usable connection; it **cannot undo a commit already executed on the server**. The API layer should mark the outcome **indeterminate**, reconnect to the authoritative primary, and look up/retry with **the same operation ID** rather than generating a new ID.

`payloadHash` must be computed from a **canonicalized** payload (covering operation type, tenant, SKU, quantity, and other business fields). Do not hash raw JSON strings with arbitrary field order, nor treat the hash as an authentication mechanism.

## 12. From Leader to Read Replicas: Does Read-Your-Writes Hold?

An application may send writes to the leader and subsequent reads to a follower:

```text
T0 Client sends create order K to leader L
T1 L COMMITs K and returns 201
T2 Client sends GET /orders/K to follower F
T3 F has not replayed K's WAL yet
T4 F returns 404
T5 F replays K; subsequent reads see the order
```

This is an **unfulfilled read-after-write**, not proof the database rolled back. If the product requires users to always see newly created orders:

- Read from the **authoritative leader/primary** for post-write sessions, provided that leader preserved ACKed commits.
- Use **commit tokens, log positions, or session watermarks** if supported; read only from replicas that applied at least up to the corresponding mark.
- Wait for a fresh enough replica or fall back to primary on timeout; define explicit timeouts and UX.
- Avoid populating shared caches with stale follower misses so display lag does not persist after the follower catches up.

**Raising isolation levels on a replica does not make it catch up.** `REPEATABLE READ` locks in an old snapshot; it does not guarantee read-your-writes across asynchronous read paths.

After failover, be extra cautious with tokens/LSNs issued on an old timeline. Interpret tokens per history policies and cluster identity rather than blindly comparing integer positions across data branches.

## 13. Two Consistency Layers: Leader Transactions vs. Cluster History

A transaction on a leader can execute under `SERIALIZABLE`, enforcing DBMS-semantic invariants. Yet if commits live only on an old primary and vanish when promoting another replica, the system still suffers **durability and cross-failover commit history** failures.

Conversely, a consensus cluster can maintain a consistent committed write history across terms, yet a poorly designed business transaction can still **drive inventory negative** without database constraints or proper checks.

| Question | Related guarantee |
| --- | --- |
| Can two concurrent requests drive inventory negative? | Transactions, isolation, atomic updates, constraints |
| Does an ACKed record survive primary loss? | Durability, replication ACKs, failover selection |
| Does retrying the same request after timeout create two orders? | Idempotency keys and unique business constraints |
| Does reading a follower see just-committed writes? | Read consistency, replication lag, session tokens |
| Can two nodes concurrently accept valid writes? | Election, quorum, leader fencing |
| How to recover if an accidental delete replicates? | Independent backups, PITR, restore/runbook |

**Replication does not replace backups.** An accidental delete or corrupted edit on the leader replicates rapidly. To recover before a committed business mistake, you need backups, point-in-time recovery logs, and reconciliation workflows.

## 14. Performance: The Leader Is a Coordination Point, Not Infinite

Single-leader architectures clarify write ordering, yet introduce clear bounds:

- **Write throughput:** the leader handles all updates and can bottleneck on CPU, I/O, locks, or network.
- **Commit latency:** waiting on remote flushes or cross-region quorums adds network latency to p95/p99.
- **Hot keys / hot shards:** many concurrent writes to the same rows/keys contend regardless of follower count.
- **Replication lag:** followers must receive and replay logs; heavy queries or slow I/O make read data stale.
- **Failover pause:** while a new leader is being elected/routed, writes may be unavailable.
- **Connection churn:** failover forces pools to reconnect en masse; simultaneous retries can overwhelm the new primary.

Adding followers usually **increases read capacity and redundancy**, without increasing write throughput on the same leader. Sharding with separate leaders per partition scales writes at the cost of cross-shard transactions, locking, and operational complexity.

Choose architectures by workload: read/write ratio, hot keys, transaction sizes, p99 targets, geographic spread, and allowed downtime/data-loss bounds. **Never choose asynchronous replication solely because a single-commit benchmark is faster** without quantifying ACKed writes exposed to loss on failover.

## 15. Observability: What to Measure to Know Failover Is Safe?

| Group | Metrics / facts | Question |
| --- | --- | --- |
| Leadership | Current leader node, term/epoch or timeline per system, role-switch times | Are unexpected leader switches happening, or are two writers active? |
| Routing | Read-only/stale-leader error rate, connections to old endpoints | Are clients hitting the right leader? |
| Replication | Log sent/write/flush/apply lag, replica health | Have failover candidates caught up on commits that must survive? |
| Durability | Count of ACKed operation IDs missing post-promotion | What is the measured RPO? |
| Availability | Time from failure to next successful write | What is the observed RTO? |
| Latency | p50/p95/p99 commit latency, WAL flush/network waits | Which stage slows down writes? |
| Safety | Fencing failures, writes on old leader, diverged histories | Was single-writer violated? |
| Retries | SQLSTATE/network timeouts, retry budgets, duplicates/conflicts | Did failover trigger a retry storm or duplicate writes? |
| Data correctness | Order/inventory invariants, reconciliation results | Is final data still business-valid? |

Metrics must **align with actual API ACK timing**. Counting records processed server-side before returning HTTP cannot reveal how many transactions clients perceived as succeeded. For zero-lost-ACK targets, maintain a durable independent list of IDs to reconcile after incidents.

## 16. Designing Repeatable Failover Experiments

Run these experiments only in **isolated environments** with synthetic data and recovery plans. Never power off production nodes or induce network partitions on live user-serving systems.

### Experiment A: Primary Lost After ACK Under Async Replication

1. Set up a test cluster with leader L and follower F; verify the active replication mode.
2. Send a stream of requests with unique `operation_id`s; log client-ACKed IDs **outside the tested cluster**.
3. Introduce a follower WAL-lag window, then simulate permanent primary loss.
4. Promote F per runbook and shift write/read paths to the new node.
5. Reconcile ACKed IDs against surviving data; compute **missing ACKed writes** and their time window.

Zero lost data in a single run **does not** prove async replication always achieves `RPO=0`. Repeat across schedules and verify configuration specs.

### Experiment B: Synchronous Standby and Single-Node Loss

1. Configure a synchronous standby, verifying `flush` or equivalent ACK milestone.
2. Verify the promotion candidate holds logs for ACKed transactions.
3. Induce primary failure for the allowed fault class; let the failover controller select a node per policy.
4. Measure downtime, commit latency before/after failure, and reconcile ACKed IDs.
5. Also test when the synchronous standby **disconnects before commit**: does the system block, reject writes, or downgrade guarantees? If it auto-downgrades to async, does the RPO contract shift?

### Experiment C: Network Partition and Fencing

1. Partition the network so the controller/candidates cannot see the old primary, while some clients still reach the old primary.
2. Execute election/promotion via the tested mechanism.
3. Send writes to **both old and new endpoints** post-failover.
4. Verify only the validly authorized node commits new writes, or old-leader commands are rejected/fenced.
5. Once the network heals, verify the old node does not reclaim leadership or inject a diverged write history.

This test cannot be replaced by merely killing the primary process: killing the process stops the old primary from writing, whereas a network partition exposes split-brain risk.

### Experiment D: Indeterminate COMMIT Outcome

1. Have the API write an order with operation ID K; inject a connection fault **between sending `COMMIT` and receiving the response**.
2. Verify the client does not generate a new operation ID.
3. Once an authoritative leader is up, look up or retry with **the same K** and canonical payload.
4. Assert no duplicate order or double inventory deduction occurred if the first transaction survived.
5. If replication policy allows commit loss across failover, document conclusion limits and reconciliation plans for external side effects.

### Experiment E: Read-Your-Writes via Followers

1. Commit order K on the leader.
2. Immediately after ACK, read from a follower and record lagging observations.
3. Test leader routing or waiting for watermark/apply position before serving.
4. Verify caches too: a cache miss must not store "K not found" long-term when the read path did not meet required freshness.

Across all experiments, record **event order, term/timeline or LSN as appropriate, transaction outcomes, client endpoints used, and post-failover node states**. Checking only HTTP 200 or seeing two nodes running misses the gravest violations.

## 17. Leader Failure Runbook

An operational runbook can follow these steps:

1. **Detect and assess:** is the leader truly dead or temporarily network-isolated? Are in-flight writes having unknown commit outcomes?
2. **Prevent split-brain:** verify fencing/revoking old write authority executes before or alongside promotion conditions per protocol.
3. **Inspect candidates:** identify followers eligible by ACKed WAL/log position, not merely idle CPU.
4. **Execute controlled election/promotion:** avoid two controllers making conflicting decisions.
5. **Update write paths:** routers, service discovery, pools, and endpoints must reflect the new leader; sever or verify stale connections.
6. **Verify application health:** run a test write/read, checking transactions, constraints, and safe retries.
7. **Reconcile ACKed writes:** query client-confirmed operation IDs and check data-loss gap against RPO targets.
8. **Restore redundancy:** when the old node returns, never re-enable it as primary just because the service is up; rejoin/rebuild onto the official data history via safe procedures.
9. **Post-incident review:** actual RTO, replica lag, reconnect errors, retry counts, fencing failures, and records needing reconciliation.

Promote/fence actions can disrupt service or lose data if mishandled; use administrative tools and procedures specifically tested for the DBMS, infrastructure, and topology in production.

## 18. Common Misconceptions

1. **"Having replicas means never losing ACKed writes."** False under async replication or if failover picks a replica missing logs.
2. **"An unresponsive leader is definitely dead."** False; it may be a network partition or long pause.
3. **"Just point DNS to a follower and you're done."** False; promotion, fencing, connections, recovery, and WAL/log history correctness all matter.
4. **"Synchronous replication automatically prevents split-brain."** No such blanket guarantee; proper write-authority and failover mechanisms are required.
5. **"PostgreSQL physical replication is Raft."** False; physical WAL streaming and quorum consensus are different mechanisms.
6. **"Writing log on a follower means durably flushed."** Write and flush carry different guarantees.
7. **"WAL LSN is a global business transaction order across all timelines."** False; understand timeline history and log contracts.
8. **"Raising isolation level makes followers see new writes immediately."** Isolation is not replication synchronization.
9. **"A Java connection timeout means the order was not created."** Commit may have succeeded while the ACK dropped.
10. **"Retrying with a new order ID avoids duplicates."** It can create two business effects for the same intent.
11. **"A client holding a fencing token is enough."** The write target must validate the token and reject expired actors.
12. **"Adding followers scales write throughput linearly."** One leader for a shard still has single-node limits.
13. **"Leader election replaces constraints and transactions."** No; business invariants still need protection.
14. **"Replication is backup."** Accidental deletes can still spread to every replica.

## 19. Self-Check Exercises

**Question 1.** Leader L ACKed order K after local commit while follower F had not received the log. L fails permanently and F is promoted. K vanishes. What failure is this, and is it a dirty read?

**Question 2.** A cluster has two followers; the leader waits for F1 to flush WAL before ACKing, yet during failover the controller promotes F2 which lacks K. Does synchronous commit guarantee `RPO=0`?

**Question 3.** When the network splits in half, the old primary keeps accepting some writes while a follower on the other side gets promoted. What is the risk named, and what protection is required?

**Question 4.** An epoch token incremented from 7 to 8 is granted to the new leader. If the database does not check request epochs, does the token stop the old leader from writing?

**Question 5.** A three-node Raft cluster has a log entry committed by a valid quorum per protocol. Why can't you arbitrarily elect a node whose log lacks that committed entry as leader?

**Question 6.** On PostgreSQL, `synchronous_commit=remote_write` with a synchronous standby. Can you conclude the standby durably flushed WAL?

**Question 7.** Java sends `COMMIT` and hits a socket reset before receiving a response. Should the API retry with a new operation ID or reuse the old ID? Which outcome cannot be known immediately?

**Question 8.** A client creates an order on the leader and then gets 404 reading from a follower. Is this enough to prove the order rolled back or does not exist?

**Question 9.** An architecture chasing very short RTO auto-promotes after a 100 ms timeout without fencing. Why can this be dangerous even though failover looks fast?

**Question 10.** An organization wants zero lost ACKed ledger entries upon single-node loss. Beyond adding replicas, what must be specified and tested?

**Suggested answers:**

1. This is **loss of an ACKed commit across failover under asynchronous replication**; not reading uncommitted data.
2. **No.** Failover must select a node carrying ACKed commits; syncing with F1 while promoting F2 without K still drops K from active history.
3. **Split-brain.** Requires fencing/revoking write authority or an election/quorum protocol preventing two leaders from validly committing.
4. **No.** The token must be verified by the storage resource or execution target.
5. Election/log safety rules must preserve committed entries across terms; candidates missing committed logs cannot satisfy protocol safety checks.
6. **No.** `remote_write` may only write into the standby's OS buffer, distinct from flushing.
7. Reuse **the same operation ID and canonical payload** to look up or retry idempotently after identifying the authoritative primary. The commit outcome when the ACK dropped may be indeterminate.
8. **No.** The follower may suffer replication lag; read the primary or wait for the appropriate apply position.
9. Too-short timeouts can mistake a healthy leader for dead, causing dual writes without fencing and corrupting data correctness.
10. Specify local/remote flush/quorum ACKs, failure domains, candidate promotion criteria, fencing, RPO/RTO bounds, network partition tests, primary loss tests, retry/reconciliation, and backup/PITR.

## Conclusion

**Leader-based writes** provide an authoritative place to order updates for a data scope. Yet when a leader fails, switching to a new node **is more than swapping a connection string**: it must preserve acknowledged write history, block the old leader from writing, choose a sufficiently caught-up copy, and ensure clients handle indeterminate commit outcomes.

In **DATA_PERSISTENCE_FUNDAMENTALS**, tie every replication and failover decision to **ACK conditions**, **RPO/RTO**, **leadership protocols**, **fencing**, **transaction invariants**, **freshness-appropriate read paths**, and **idempotent retries at Java boundaries**. Only when realistic failure schedules have been tested can a distributed system both recover fast and preserve durable data integrity.
