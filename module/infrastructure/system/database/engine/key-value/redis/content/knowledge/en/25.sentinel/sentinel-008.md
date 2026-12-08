# Network Partitions, Split-Brain, and Data Guarantee Limits in Redis Sentinel

## 1. Context and Lesson Objectives

Redis Sentinel is a **high availability (HA)** monitoring and coordination system for Redis **without Redis Cluster**. It can detect an unreachable primary, coordinate electing a Sentinel responsible for failover, promote a replica to the new primary, update remaining replicas, and help applications rediscover the current primary address.

A seemingly simple question has major implications for correctness:

> If a Sentinel group decides the old primary is dead and promotes a new replica, has the old primary **actually stopped accepting writes**? Are commands that returned `OK` on the old primary guaranteed to survive when the network reconnects?

The answer is: **there is no absolute guarantee**. When a network is partitioned, an old primary may keep running and still serve clients connected to it, while a Sentinel majority on the other side elects a new primary. That situation is called **split-brain** from the write-path perspective. Because Redis replication is asynchronous by default, when both sides converge onto the new configuration, some writes ACKed by the old primary may **be lost**.

This lesson belongs to the **Sentinel** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, connecting replication, RDB/AOF persistence, transactions, Java clients, and operational diagnostics.

After this lesson, you will be able to:

1. Distinguish **network partitions**, real node crashes, and false monitoring failures.
2. Understand `SDOWN` and `ODOWN`, quorum's role, majority requirements, and leader election.
3. Explain split-brain using a timeline with **old primary, new primary, Sentinels, and two client groups**.
4. Explain why Sentinel majority is **not** a write-acknowledgment quorum.
5. Understand what happens to writes on the old primary when a partition heals.
6. Use `min-replicas-to-write`, `min-replicas-max-lag`, `WAIT`, and `WAITAOF` within their valid risk-reduction scope.
7. Design Sentinel-aware Java clients handling stale topology, timeouts, `READONLY`, and idempotent retries.
8. Read `SENTINEL CKQUORUM`, `SENTINEL MASTER`, `ROLE`, `INFO replication`, and event logs to diagnose incidents.
9. Build network-partition tests in an **isolated lab**, evaluating RPO, correctness, and recovery.
10. Choose other data stores/architectures when the business cannot tolerate losing any ACKed write.

> **Scope:** Redis Sentinel on Redis Open Source, not Redis Cluster's failover mechanism. Depending on version and distribution, some commands/configs may differ; verify against docs and actual deployments. Never alter topology or sever networks on production Redis for practice.

## 2. Which Components Does Sentinel Manage?

A basic topology comprises a **primary** P, **replicas** R1/R2, multiple **Sentinel** processes S1/S2/S3, and Java clients.

```text
                  Java applications
                   |             |
               Sentinel       Redis data
               discovery       operations
                   |             |
        +----------+----------+  |
        |          |          |  |
      S1          S2          S3 |
        |          |          |  |
        +----------+----------+  |
                   |             v
               Monitors       +----------+
                              | Primary P|
                              +----------+
                                |      |
                       Replicate|      |Replicate
                                v      v
                              +----+ +----+
                              | R1 | | R2 |
                              +----+ +----+
```

Sentinel's four main tasks:

- **Monitoring:** checks whether the primary and replicas respond/remain available from the Sentinels' view.
- **Notification:** emits events and exposes APIs for monitoring systems.
- **Automatic failover:** if conditions are met, elects a Sentinel leader to promote an eligible replica.
- **Configuration provider:** informs clients of the current Redis primary and updates after failover.

Sentinel **does not store business data** in place of Redis and **does not turn asynchronous replication into synchronous replication**.

### 2.1. Sentinel is not Redis Cluster

| Criterion | Redis + Sentinel | Redis Cluster |
| --- | --- | --- |
| Primary goal | HA for unsharded Redis primary–replica | Sharding across 16,384 hash slots, with HA per shard |
| Keyspace | A group's primary usually holds the group's entire keyspace | Keyspace split by slots across multiple primaries |
| Failover coordination | Independent Sentinels monitor and elect a leader | Redis Cluster nodes run the cluster protocol |
| Primary address | Clients query Sentinel by master name | Cluster-aware clients route by slot |
| Partition issues | Split-brain and risk of losing ACKed writes | Other partition/failover risks |
| Strong consistency | Not provided automatically | Not provided merely by enabling Cluster |

Do not use Redis Cluster commands or designs to reason directly about Sentinel votes, or vice versa.

### 2.2. Primary–replica is not two independent write endpoints

Under normal conditions, clients should send mutations only to the **current primary**. Replicas receive the replication stream from the primary and are usually configured with `replica-read-only yes`.

If an application keeps sending `SET` to a node demoted to replica, it usually receives:

```text
READONLY You can't write against a read only replica.
```

Yet during a **network partition**, the old primary may **not know** it has been replaced. It can continue viewing itself as primary and accepting writes. That is the hard part of the problem.

## 3. Network Partition: Network Splits into Groups Seeing Each Other

A *network partition* happens when some nodes **cannot communicate** with nodes on the other side, even though individual nodes keep running normally.

```text
                Before partition
             P --- R1 --- R2
              \   |   /  |
              S1--S2-----S3
                   |
                 Clients

                 After partition
       Group A                     Group B
   +----------------+      X    +-------------------+
   | P, S1, Client A| <-------->| R1, R2, S2, S3    |
   +----------------+   network +-------------------+
                       partition       |
                                   Client B
```

On side A:

- P is still alive; the Redis process can still accept connections from Client A.
- S1 sees P and may not consider P disconnected.
- P receives no replication ACKs from R1/R2 across the severed link.

On side B:

- S2/S3 cannot connect to P.
- R1/R2 stop receiving data from P.
- S2/S3 may satisfy conditions to promote a replica.

**Core problem:** "cannot reach P" does not mean "P has stopped processing every request from every client on the planet."

### 3.1. Distinguish crash from partition

| Symptom | Can node P still run? | Can nearby clients still write? | Can remote Sentinels see P down? |
| --- | --- | --- | --- |
| Redis P process crashes | No | No | Yes |
| Host P loses power | No | No | Yes |
| Firewall blocks S2/S3 to P | Yes | Yes | Yes |
| Network partition between two availability zones | Yes | Yes, if client is on same side | Yes |
| P is very slow, misses PING deadline | Yes | May be intermittent | Yes |

That explains why a valid failover decision cannot automatically **fence** the old primary on an isolated side.

### 3.2. Write-path split-brain

In this context, *split-brain* describes a window where **two Redis processes both act as primary for different clients**:

- Old primary P in group A still thinks it is master.
- Replica R1 in group B was promoted by Sentinel and became the new primary.
- Two client groups can write to two diverging data branches.

Do not confuse this with Sentinel **electing two valid leaders in the same epoch**. Majority/epoch voting aims to prevent competing failovers within Sentinel; it **does not automatically block writes on the old Redis process**.

## 4. How Does Sentinel Mark SDOWN and ODOWN?

Sentinel uses two important states to assess node unavailability.

### 4.1. SDOWN — Subjectively Down

One Sentinel marks an instance **`SDOWN`** when **it alone** fails to receive valid replies within the configured `down-after-milliseconds` window.

Config example:

```conf
sentinel down-after-milliseconds mymaster 10000
```

This means Sentinel starts treating the instance as troubled if no valid reply arrives within the 10,000 ms observation threshold.

**SDOWN is a local judgment**; it can appear when the network between Sentinel and Redis fails even while Redis serves other clients.

### 4.2. ODOWN — Objectively Down

When enough Sentinels agree a primary is unreachable, the state can transition to **`ODOWN`**.

The required consensus count is set via **quorum** in the monitor config:

```conf
sentinel monitor mymaster 127.0.0.1 6379 2
```

The trailing `2` is the quorum of the primary group named `mymaster`. That address only illustrates syntax; in distributed deployments, pointing monitor to `127.0.0.1` across multiple hosts would be a **wrong** configuration.

**ODOWN does not mean Sentinel has switched the primary.** It is only the primary-failure assessment condition allowing failover to be considered.

### 4.3. Visualizing the two stages

```text
S1 fails to ping P long enough
         |
         v
S1 marks P: SDOWN
         |
         v
S1 queries/collects assessments from peer Sentinels
         |
         +-- Below quorum --> not ODOWN
         |
         +-- Quorum met ----> P: ODOWN
                                    |
                                    v
                              Consider leader election
                                    |
                                    v
                           Need sufficient authorization votes
                                    |
                                    v
                              Failover can begin
```

Do not lump "SDOWN," "ODOWN," "leader elected," "replica promoted," and "clients switched primary" into one single state called "failover succeeded."

## 5. Quorum Differs from Sentinel *Majority*

These are two distinct conditions:

- **Quorum:** how many Sentinels must agree the primary is unreachable to mark `ODOWN`.
- **Majority/election authorization:** requires **over half** of the total Sentinels known to the primary group to elect and authorize failover; if quorum is set higher than majority, that higher threshold must also be met.

### 5.1. Formula and example table

With `N` Sentinels, the majority threshold is:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Assuming a consistent group configuration known by Sentinels, minimum required authorization votes are:

\[
\operatorname{votesRequired}\ge
\max(\operatorname{quorum},\operatorname{majority}(N))
\]

| N Sentinels | Quorum | Marking ODOWN needs | Authorizing failover needs at least | Consequence |
| ---: | ---: | --- | ---: | --- |
| 3 | 2 | 2 agreeing down | 2 votes | Common layout |
| 5 | 2 | 2 agreeing down | 3 votes | ODOWN can occur before enough votes exist |
| 5 | 4 | 4 agreeing down | 4 votes | Harder to trigger, requires broader network/consensus |
| 2 | 2 | 2 agreeing down | 2 votes | Losing one Sentinel makes failover difficult |
| 1 | 1 | 1 agreeing down | 1 vote | No protection against single-observer fault, poor HA |

Do not rely on a sample table and skip discovery checks: known Sentinel membership can alter the real election denominator. Operationally, run `SENTINEL CKQUORUM` and inspect Sentinel lists.

### 5.2. Why does quorum=2 not mean two votes suffice for every topology?

With `N=5`, quorum `2` allows two Sentinels to see P down. Yet to execute failover, a Sentinel leader still needs **at least 3 votes** (majority).

This prevents a minority group from unilaterally creating a new primary configuration competing against the majority.

### 5.3. What if only a minority of Sentinels can communicate?

Example with 5 Sentinels: group A has only S1, S2; group B has S3, S4, S5:

```text
Group A (2/5)           Group B (3/5)
S1, S2                  S3, S4, S5
   |                        |
Quorum 2 may              Has majority
suffice for ODOWN         to authorize failover
but lacks majority        if other conditions hold
```

Group A **cannot** unilaterally execute an authorized failover. This is a **Sentinel configuration-decision** guarantee, not a guarantee the primary in group A stops accepting writes.

## 6. Role of Epoch, Leader Election, and Winning Configuration

After ODOWN, Sentinels coordinate to pick one Sentinel authorized to execute failover. Every valid failover gets a **configuration epoch** — a logical version used to compare and propagate new configurations.

```text
Initial config:
  epoch 12 -> primary P

Authorized Sentinel leader:
  epoch 13 -> promote R1

After info propagates:
  Sentinels converge on epoch 13
  clients discover primary R1
```

This illustrates epoch semantics, not mandatory numbers Redis must log literally.

### 6.1. What does epoch protect?

- Helps determine which failover configuration is newer.
- Prevents two Sentinel leaders from using the same valid epoch for the same group.
- Supports configuration propagation and convergence after a network partition.
- Stops Sentinels holding stale state from arbitrarily overwriting newer configurations.

### 6.2. What does epoch not prove?

- Does not confirm R1 received **every** write ACKed by old P.
- Does not guarantee old P was fenced at election time.
- Does not prove all Java clients switched to R1.
- Does not ensure business transactions in Redis roll back if writes are lost.
- Does not provide a data store capable of merging changes across two primaries.

**A validly elected configuration can overwrite a data branch that kept accepting writes on an isolated side.**

## 7. Split-Brain Timeline: Both Sides Can Accept Writes

Consider topology:

```text
Primary P, Replica R1, Replica R2
Sentinel S1, S2, S3 (quorum = 2)

Isolated group:
    P + S1 + Client A

Majority group:
    R1 + R2 + S2 + S3 + Client B
```

Suppose both initially have:

```text
account:42:status = PENDING
```

### 7.1. Timeline of events

| Milestone | Group P/S1/Client A | Group R1/R2/S2/S3/Client B |
| --- | --- | --- |
| T0 | P is primary, R1/R2 caught up | Same state PENDING |
| T1 | Network splits; P still serves A | R1/R2 lose path to P |
| T2 | A writes `SET status PAID` to P; may get `OK` | S2/S3 mark P SDOWN then ODOWN |
| T3 | P still thinks it is primary | S2/S3 reach quorum and majority; elect leader |
| T4 | A continues seeing PAID on P | Leader promotes R1 to new primary |
| T5 | P and R1 have diverging data | B reads/writes R1 under new topology |
| T6 | Network reconnects | Sentinel propagates new config |
| T7 | P is reconfigured as replica of R1; local changes may be discarded | New primary's data becomes replication source |

**Possible outcome:** the `PAID` write that returned `OK` on P **is absent on R1** and lost when P resyncs.

This models one valid failure mode; exact outcomes depend on replication timing, Sentinel election, networking, and prior saved/received state.

### 7.2. Why doesn't the majority group send "STOP WRITES" to P?

Because **the network path to P is severed**. The majority group cannot send `REPLICAOF`, `CLIENT KILL`, or any control command to a process P it cannot reach.

There is no default mechanism forcing P on the other side to **prove a lease/epoch before every write**. That is the *fencing* limit of the architecture.

### 7.3. After the network recovers, does Redis auto-merge both branches?

There is no automatic data-merge mechanism like merging document versions in conflict-free systems.

Sentinel tends to converge on the **latest configuration by epoch**. The old primary is reconfigured as a replica of the current primary; data created solely on the old branch can be **discarded during resync**.

If writes on the old branch hold business value, the application needs its own **source of truth, event log, idempotency, and reconciliation**. Never expect Redis to automatically add two counters, merge two Hashes, or resolve payment conflicts by business rules.

## 8. How Does "Split-Brain" in Sentinel Differ from Electing Two Leaders?

Two layers must be separated:

1. **Control plane (Sentinel):** discovers primary, detects failures, decides one valid failover via quorum/majority/epoch.
2. **Data plane (Redis nodes):** Redis processes handling client reads/writes and replicating data asynchronously.

A Sentinel minority **cannot authorize a new failover** without majority, yet the old Redis primary on that side **may still serve clients**. Thus the control plane tries to keep a single ordered sequence of configs, while the data plane may briefly observe **two write paths**.

### 8.1. Two statements can both be true

- "Sentinel does not allow a minority partition to elect a valid failover" — **true** regarding failover authority.
- "An old primary in a minority partition can still accept writes" — **also true** if writes are not isolated.

Never equate Sentinel election guarantees with data guarantees like linearizability or RPO=0.

### 8.2. Why understand this clearly before claiming HA?

HA helps the system automatically restore service availability. Yet **availability**, **data correctness**, and **durability** are separate goals:

| Goal | Sentinel's contribution | Limit |
| --- | --- | --- |
| Detect primary failure | Monitors and marks SDOWN/ODOWN | Can mistake partition for crash |
| Promote replica | Automatic failover when conditions met | New primary may miss latest writes |
| Update routing | Announces new primary address | Old clients may use old endpoint briefly |
| Fence old primary | Can reconfigure when reconnected | Cannot immediately block writes across a broken partition |
| Durability per write | Not directly | Needs replication ACK/AOF/source of truth, still bounded |
| Merge data branches | No | Does not auto-merge conflicting writes |

## 9. Two Data-Loss Patterns to Recognize

### 9.1. Write loss because promoted replica had not caught up

Two primaries accepting writes simultaneously are not even required to lose data:

```text
P receives SET x 10, returns OK
R1 has not received SET
P crashes
Sentinel promotes R1
R1 lacks x=10
```

This is a standard risk of **asynchronous replication** during failover.

### 9.2. Loss of writes accepted on old primary during a partition

```text
Network partition
Old P keeps accepting INCR counter -> OK
R1 already promoted in majority group
Network recovers
Old P becomes replica, loses its divergent delta
```

This is the **split-brain** failure mode emphasized in this lesson. It can persist if write policies do not restrict a primary that has lost replica connectivity.

### 9.3. Write loss vs. "command timeout"

If a client loses connection after sending `INCR`, at least three possibilities exist:

- The command never reached Redis.
- The command executed, yet the reply was lost.
- The command executed on the old primary, then was lost across failover.

A timeout alone cannot tell whether the business effect happened. Blindly retrying `INCR` can increment the counter **twice**, while skipping retry can drop an update.

You need request IDs, an auditable write source, and an appropriate retry policy.

## 10. Mitigating Split-Brain with min-replicas-to-write

Redis offers two important settings on the **primary Redis data server**:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Meaning: the primary accepts write commands only if it sees at least **1 healthy replica**, estimated from replication ACKs received within roughly 10 seconds.

If P is isolated from all replicas, once no replica meets the condition, P can **stop accepting writes**.

### 10.1. Effect in the split-brain timeline

```text
Network just split:
  P may still consider replicas healthy
  => continues accepting writes for a brief window

Replica ACKs exceed max-lag:
  P lacks enough "good replicas"
  => rejects mutations with NOREPLICAS

Network reconnects:
  Sentinel applies new primary config
  => P becomes replica of R1
```

This policy can **cap how long the old branch continues accepting writes**, yet does not eliminate all write-loss risks.

### 10.2. Reading effective settings

On a Redis primary with config read access:

```redis
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
INFO replication
```

When the policy rejects writes due to insufficient healthy replicas, clients may see:

```text
NOREPLICAS Not enough good replicas to write.
```

This is a **write-safety signal**, not a syntax error or unsupported command.

### 10.3. Why is max-lag not "wait 10 seconds per write"?

Redis **does not wait for a replica ACK on every `SET`** before returning OK simply because of this setting. It checks how many replicas communicated/ACKed recently within the threshold.

Consequently, during the window before replica ACKs expire as stale, a partitioned primary can still return OK for writes **that no replica ever received**.

### 10.4. Availability vs. data-limit trade-off

| Config | Advantage | Cost / limit |
| --- | --- | --- |
| No minimum replica set | Primary accepts writes even when all replicas disconnect | Data can diverge for long windows |
| `min-replicas-to-write 1`, tuned max lag | Limits isolated solo writes | Can reject writes when replicas/networks fail |
| Higher replica threshold | Requires more healthy copies before writing | Lower availability when replicas drop |
| Low max lag | Detects lost ACKs faster | Easily blocks writes during network jitter |
| High max lag | Tolerates jitter better | Can accept writes longer during a partition |

Never enable this setting without knowing how many replicas exist and where they reside. Setting `min-replicas-to-write 2` when only one replica exists will permanently block primary writes.

### 10.5. Not absolute fencing

`min-replicas-to-write` **does not**:
- Force every write to be ACKed by a replica before returning `OK`.
- Guarantee the write reaches the specific replica later picked for failover.
- Prevent every brief split-brain window.
- Guarantee disk durability.
- Replace a consensus system with leader fencing when RPO=0 is required.

It is **risk mitigation**, not proof Redis Sentinel became a strongly consistent database.

## 11. WAIT: Waiting for ACKs of Previous Writes

Redis command:

```redis
WAIT numreplicas timeout
```

`numreplicas` is the desired ACKing replica count, and `timeout` is in **milliseconds** (`0` can wait indefinitely).

Example running **on the same connection to the primary**:

```redis
SET demo:sentinel:lab:order42 "PAID"
WAIT 1 1000
```

If `WAIT` returns `1`, at least one replica acknowledged receiving the connection's prior writes up to the matching offset within the timeout.

### 11.1. Always check the returned count

```text
SET -> OK
WAIT 2 1000 -> 1
```

This outcome **fails the two-replica ACK requirement**. Yet it **does not roll back** `SET` and does not prove the write never ran. Most bugs come from apps treating a short WAIT count as "not written" and re-sending non-idempotent operations.

### 11.2. WAIT does not guarantee zero data loss on failover

Even when `WAIT 1` returned `1`:
- One replica received the write.
- Yet Sentinel might **promote another replica** lacking that write if topology/constraints dictate.
- The ACKing replica can lose state from a crash/persistence issue.
- No synchronous quorum/consensus commit guarantee exists.

Redis documents that `WAIT` **improves practical data safety**, not creating a strongly consistent store.

### 11.3. Never call WAIT on an unrelated connection

Redis tracks write offsets within the context of **one client connection**. If Java writes on connection A and borrows connection B from a pool to run `WAIT`, the result on B **does not prove** A's write reached replicas.

Keep this write-and-wait sequence on the exact same primary connection, or use an API explicitly providing that contract.

### 11.4. Do not expect blocking WAIT inside Lua/MULTI

In non-blocking contexts like scripts or `MULTI`, `WAIT` does not block normally. To wait for ACKs, call `WAIT` **after** the write finishes on the proper connection and inspect its return value.

## 12. WAITAOF: Confirming AOF Fsync, Not Magic

Redis 7.2+ provides:

```redis
WAITAOF numlocal numreplicas timeout
```

It waits for preceding writes on the **current connection** to be fsynced into the local primary's and/or replicas' AOF.

| Argument | Meaning |
| --- | --- |
| `numlocal` | `0` or `1`, whether local primary AOF fsync is required |
| `numreplicas` | Number of replicas required to confirm AOF fsync |
| `timeout` | Wait limit in milliseconds; `0` can wait indefinitely |

Example on a suitable instance **with AOF enabled**:

```redis
SET demo:sentinel:lab:order42 "PAID"
WAITAOF 1 1 1000
```

Example response when conditions are met:

```text
1) (integer) 1    # local primary fsynced
2) (integer) 1    # one replica fsynced
```

This is an illustrative output; on timeout it can return lower counts. Applications must check **both numbers**.

### 12.1. Usage conditions

- Available from Redis 7.2.
- Not used on replicas.
- `numlocal=1` requires local primary **AOF enabled**.
- Does not block normally inside `MULTI`/Lua.
- Does not guarantee the promoted replica is the one that fsynced.
- Does not guarantee business transactions in databases external to Redis.

Even when data fsynced on several instances, events like failover picking a different branch and reconfiguration can still lose ACKed data under conditions outside `WAITAOF`'s scope.

## 13. Comparing Risk-Mitigation Mechanisms

| Mechanism | Main problem solved | Problems **not** solved |
| --- | --- | --- |
| SDOWN/ODOWN quorum | Do enough Sentinels agree primary is unreachable? | Whether old primary still accepts writes |
| Majority/epoch | Authorizes failover leader and config ordering | Synchronizing every write across data nodes |
| `min-replicas-to-write` | Blocks writes when healthy replicas drop below threshold | Per-write replica ACK, zero split-brain window |
| `WAIT` | Waits for N replicas to ACK writes on connection | Fsync, promoting that specific ACKing replica |
| `WAITAOF` | Waits for local/replica AOF fsync per thresholds | Consensus, multi-system transactions |
| RDB/AOF | Improves node-level state recovery | Auto-merging branches or protecting all failover ACKs |
| Sentinel-aware client | Discovers current primary, reconnects on topology change | Fencing old primary, exactly-once |
| Request idempotency | Reduces duplicate writes on retry | Rescuing a lost write without an audit source |
| Durable source of truth/outbox | Supports business reconciliation/replay | Turning Redis Sentinel into a CP store |

Do not look for "one switch" to solve split-brain, data loss, and retries altogether. Practical protection is a **combination of mechanisms** matched to the data.

## 14. Correctness When the Old Primary Keeps Accepting Writes

Suppose an application executes:

```redis
INCR demo:sentinel:lab:paid-orders
```

On old P during a partition:

```text
Old P returns 101
New R1 only has 100

Network reconnects:
  Old P becomes a replica
  Data syncs from R1
  paid-orders reverts to 100
```

If an API already told the user "order #101 has been paid," Redis Sentinel cannot explain or fix that business inconsistency itself.

### 14.1. Not just a single counter

The following data can also be affected:
- Payment/order status.
- Revoked sessions or permissions.
- Inventory reservations and remaining stock.
- Jobs added to Streams/Lists before replication.
- Tokens/markers used for deduplication.
- Saga or outbox state if stored only on the old Redis branch.

### 14.2. Idempotency markers in Redis can also be lost

A common design uses:

```text
SET dedup:{eventId} processed NX EX 86400
```

If this marker exists only on old P and disappears after failover, a retried request can **be processed again** as brand new.

Therefore, for high-value business logic, idempotency markers and business history belong in a **sufficiently durable store** per SLA. A bare Redis key under Sentinel cannot guarantee eternal deduplication across every partition.

### 14.3. Mandatory workflows should not rely solely on Pub/Sub

If a service publishes a "paid" event over Redis Pub/Sub, an offline subscriber can lose the event even without split-brain; Pub/Sub provides no log/ACK/replay. Redis Streams persist entries/consumer groups, yet still require evaluating replication/persistence and failover under Sentinel.

If **every** event must be processed, consider a transactional outbox, suitable broker/DB, retention, and idempotent consumers.

## 15. Sentinel-Aware Clients: Discovery Can Also Return Stale State

A Sentinel-aware Redis client typically knows:
- **Primary group name** (e.g., `mymaster`), not just one fixed hostname.
- **List of multiple Sentinel endpoints** to query when one Sentinel loses connectivity.
- Timeout, authentication, and TLS policies.
- How to verify a Redis node's role and refresh connection pools on topology changes.

Discovery command on a Sentinel:

```redis
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Response format:

```text
1) "10.10.0.12"
2) "6379"
```

This is an **illustrative example**, not a fixed address for every deployment.

### 15.1. Sound discovery flow

Per Redis client specifications, an application should:

1. Contact one configured Sentinel with a short timeout.
2. Call `SENTINEL GET-MASTER-ADDR-BY-NAME mymaster`.
3. If the Sentinel does not know the group or does not reply, try another Sentinel.
4. Connect to the returned Redis address.
5. Verify the node is actually primary via `ROLE` (or equivalent role indicator).
6. If role mismatches or connection fails, restart discovery.
7. On reconnect due to timeout/socket error/failover, **re-query Sentinel**, never clinging permanently to cached addresses.

### 15.2. One Sentinel can return a stale address

During a partition, a Sentinel that has not received the new epoch config can still return old primary P. The Redis client spec recommends **checking ROLE** on the newly discovered Redis endpoint.

Still, understand the remaining limit: if the stale Sentinel and old primary P sit in the same partition, P may still return `ROLE=master`. Therefore **checking ROLE alone cannot prove P is the cluster-wide legitimate primary at that instant**.

Protecting critical data requires proper failover/fencing/source-of-truth procedures, not just two calls (discovery + ROLE).

### 15.3. Sentinel Pub/Sub events are hints, not the sole source of truth

Sentinel can publish events like `+switch-master`. Clients allowed to listen can react faster by rediscovering the primary.

However, Pub/Sub events can be **lost when clients are offline**. On reconnect, always follow the discovery procedure; never replace socket error handling and role verification with "subscribed to event."

### 15.4. Connections borrowed from a pool can become stale

A connection borrowed right before failover may still point to old P. When using that connection errors:
- Do not keep sending writes endlessly to P.
- Close/evict the failed connection and let the client update the pool per new topology.
- Classify the write as possibly **executed with lost response**.
- Retry only under an idempotency or reconcilable contract.
- Never allow writing to a replica to "work around" `READONLY`.

Redis Sentinel closes some client connections when reconfiguring instances, yet has no guarantee it can disconnect P across a severed network partition.

## 16. Java/Jedis: Connecting Through Sentinel and Avoiding Blind Retries

In older Jedis lines and existing projects, `JedisSentinelPool` routes to the Redis primary via multiple Sentinel endpoints. Starting in **Jedis 7.2.0**, the library introduced `RedisSentinelClient` as the new API replacing `JedisSentinelPool`; in newer versions, the legacy class is marked deprecated. Always check your project's actual dependency version.

Example using `JedisSentinelPool` supported in applicable Jedis versions:

```java
import java.util.Set;

import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;
import redis.clients.jedis.exceptions.JedisConnectionException;
import redis.clients.jedis.exceptions.JedisDataException;

public final class SentinelOrderDemo {
    private static final String SERVICE = "mymaster";

    public static void main(String[] args) {
        Set<String> sentinels = Set.of(
            "127.0.0.1:26379",
            "127.0.0.1:26380",
            "127.0.0.1:26381"
        );

        // Only for lab environments without auth/TLS.
        // Production: configure separate user/password/TLS and timeouts
        // for Redis data nodes and Sentinel endpoints.
        try (JedisSentinelPool pool =
                 new JedisSentinelPool(SERVICE, sentinels)) {

            try (Jedis primary = pool.getResource()) {
                String key = "demo:sentinel:order:42";
                primary.set(key, "PENDING");
                System.out.println("Primary read: " + primary.get(key));
            }
        } catch (JedisConnectionException error) {
            // Cannot conclude the write was not executed by Redis
            // if the socket lost response after sending the request.
            System.err.println("Redis connection/topology error: " + error);
        } catch (JedisDataException error) {
            // E.g.: READONLY, NOREPLICAS, command errors.
            System.err.println("Redis command rejected: " + error);
        }
    }
}
```

**Note:** ports `26379..26381` are Sentinels, while Redis data nodes normally use a different port (e.g., `6379`). The Java client contacts **Sentinel for discovery**, then uses connections to the **Redis primary** to call `SET`/`GET`.

### 16.1. Do not "fix" errors by writing directly to the old endpoint

Bad example:

```java
// Flawed HA architecture: hardcoding old primary.
try (Jedis redis = new Jedis("10.10.0.11", 6379)) {
    redis.incr("prod:shop:payments");
}
```

If topology changes, the app can write to an old node, a replica, or a partitioned old primary. **Discover the primary via Sentinel**, while remembering discovery does not guarantee RPO=0.

### 16.2. Retrying INCR without idempotency

Suppose:

```text
Java -> INCR counter -> Redis executes, returns 101
Connection drops before Java receives reply
Java retries INCR counter -> increments another time
```

A `catch (Exception)` retry loop has no evidence to tell those cases apart. Proper approach:
- Use a stable business `requestId` across retries.
- Design idempotent updates from a reliable transaction source.
- Record an **unknown** outcome if execution cannot be proven.
- Reconcile after failover before issuing transactions or changing balances.

Idempotency markers **stored solely on the old Redis branch** can vanish in failover, so critical payments/inventory need durable audit logs and state.

### 16.3. Do not mix connections when calling WAIT

If a workflow runs `SET` then `WAIT`, use **the same Jedis resource/connection** and check the ACK count:

```java
try (Jedis jedis = pool.getResource()) {
    jedis.set("demo:sentinel:lab:status", "PAID");
    long acknowledged = jedis.waitReplicas(1, 1000);
    if (acknowledged < 1) {
        // The write on the primary may already have succeeded.
        // Do not treat the operation as "not written" to blindly retry.
        throw new IllegalStateException(
            "Required replica ACK was not observed");
    }
}
```

This example illustrates the concept; **Jedis's WAIT method signature can differ across versions**. Verify your dependency API before compiling. On exception, the service needs a reconciliation policy instead of throwing and auto-retrying the write.

### 16.4. Newer RedisSentinelClient API

In projects on newer Jedis 7.2+, prefer `RedisSentinelClient` per library documentation to replace deprecated classes. Do not assume new API constructors/builders match `JedisSentinelPool` identically; verify configuration types for Sentinel auth, Redis auth, TLS, timeouts, and pooling.

## 17. Sentinel Placement and Network Topology

Redis recommends deploying **at least three Sentinels across distinct hosts/failure domains** for a standard HA group. Three Sentinels on one host/VM offer zero protection if that host fails completely.

Example:

```text
Failure domain A            Failure domain B       Failure domain C
+------------------+       +------------------+   +------------------+
| Redis P          |       | Redis R1         |   | Redis R2         |
| Sentinel S1      |       | Sentinel S2      |   | Sentinel S3      |
+------------------+       +------------------+   +------------------+
          |                           |                      |
          +---------------------------+----------------------+
                        Quorum=2 / Majority=2
```

### 17.1. Balancing availability and isolation

Spreading S1/S2/S3 across three failure domains keeps Sentinel majority alive if one domain fails. However:
- A network partition can isolate the old primary from most Sentinels.
- Clients on the old primary's side may keep writing for a window.
- The promoted replica may lag behind.
- Never treat "3 AZs" as a strong-consistency guarantee.

### 17.2. Sentinel needs to persist runtime configuration

Sentinel saves state and new config details across restarts. Managed paths/configs must have required write permissions per deployment model, and configs must not be blindly overwritten in ways that wipe auto-updated state.

In containers/orchestrators, design proper persistence/volumes and configuration update flows. Avoid read-only mounts that prevent Sentinel from saving operational state.

### 17.3. Public endpoints vs. private networking

A common operational issue is Redis/Sentinel advertising IPs/addresses unreachable from where clients/peers run, due to NAT, container networking, or DNS changes. Verify:
- Redis nodes can reach required Sentinels.
- Sentinels can reach one another at their discovered addresses.
- Sentinels can reach Redis data nodes.
- Java clients can reach the primary address returned by `GET-MASTER-ADDR-BY-NAME`.
- Firewalls open Redis data ports as well as Sentinel ports.
- TLS/ACLs are configured on **both** Sentinels and Redis.

A logically valid HA config with unreachable endpoints still leaves clients unable to find the primary after failover.

## 18. Sentinel Settings Affecting Failover

**Illustrative** config example, not verbatim for production:

```conf
port 26379
sentinel monitor mymaster 10.10.0.11 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

### 18.1. sentinel monitor

`sentinel monitor mymaster <ip> <port> <quorum>` identifies the primary group and quorum needed to mark ODOWN. `mymaster` is the logical name clients use for discovery.

When using DNS, dynamic address changes, or other infrastructure, verify version-specific resolution settings; never assume all versions re-resolve DNS identically.

### 18.2. down-after-milliseconds

Sets the threshold for **one Sentinel** to transition a node to SDOWN.

- Too low: reacts to jitter, GC pauses, disk stalls, or network blips.
- Too high: slower failure detection and recovery.
- Does not guarantee failover completes in exactly N ms.

### 18.3. failover-timeout

`failover-timeout` governs timeouts and coordination scheduling across failover phases; it is not a simple guarantee that "Redis finishes failover in exactly 60 seconds."

In some situations, Sentinel delays retrying after a failed failover to avoid uncontrolled simultaneous attempts.

### 18.4. parallel-syncs

`parallel-syncs` limits how many replicas are reconfigured to sync from the new primary **in parallel** after failover. Higher values speed resynchronization while raising load on the new primary; lower values stretch replica recovery time.

### 18.5. Quorum vs. min-replicas policy

These two settings live in **different places**:

```conf
# Sentinel config (control plane)
sentinel monitor mymaster 10.10.0.11 6379 2

# Redis data server config (data plane)
min-replicas-to-write 1
min-replicas-max-lag 10
```

Quorum governs **down judgment/failover**, while min-replicas governs **primary write eligibility**. Never confuse or misplace them thinking one setting controls both mechanisms.

## 19. Observing Sentinel with Read-Only Commands

On a Sentinel endpoint (e.g., `127.0.0.1:26379` in a lab), run:

```redis
SENTINEL MASTERS
SENTINEL MASTER mymaster
SENTINEL REPLICAS mymaster
SENTINEL SENTINELS mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
SENTINEL CKQUORUM mymaster
```

Some older versions have command/alias `SENTINEL SLAVES`; modern docs use `SENTINEL REPLICAS`.

### 19.1. Meaning of each command

| Command | Question | Cannot infer |
| --- | --- | --- |
| `SENTINEL MASTERS` | Which primary groups this Sentinel knows | Status of all clients |
| `SENTINEL MASTER mymaster` | View of group, flags/epoch/config | That the cluster cannot split-brain |
| `SENTINEL REPLICAS mymaster` | Replicas monitored by Sentinel | That each replica holds every ACKed write |
| `SENTINEL SENTINELS mymaster` | Known peer Sentinels | Reachability from clients on other networks |
| `SENTINEL GET-MASTER-ADDR-BY-NAME` | Primary address per this Sentinel | That endpoint definitely holds latest data |
| `SENTINEL CKQUORUM mymaster` | Enough Sentinels for quorum/authorization? | Failover succeeded or zero data-loss risk |

### 19.2. CKQUORUM and NOQUORUM messages

```redis
SENTINEL CKQUORUM mymaster
```

When insufficient reachable Sentinels exist for quorum or majority authorization, it may return `NOQUORUM`.

This is a critical monitoring metric because a lone running Sentinel can **lack failover authority**. Still, `CKQUORUM` reflects a single moment's view; check across relevant Sentinels/partitions.

### 19.3. Runtime data from Redis data nodes

On primaries and replicas, run:

```redis
ROLE
INFO replication
INFO persistence
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

- `ROLE`: master or slave/replica according to the node itself.
- `INFO replication`: link, offset, replica count, sync state.
- `INFO persistence`: RDB/AOF status; does not replace replication.
- `min-replicas-*`: policy blocking writes without enough healthy replicas.

If Sentinel returns address P while `ROLE` on P reports `slave`, clients must **rediscover**, never continuing writes.

## 20. Sentinel Event Logs: Reconstructing an Incident Timeline

Sentinel emits logs/events for states and failover actions. Common names include:

| Event | General interpretation |
| --- | --- |
| `+sdown` | Local Sentinel considers an instance down |
| `-sdown` | Sentinel cleared SDOWN judgment |
| `+odown` | Enough judgments to enter ODOWN |
| `-odown` | No longer ODOWN from Sentinel's perspective |
| `+try-failover` | Sentinel tries initiating failover |
| `+elected-leader` | Sentinel won leader authority |
| `+selected-slave` | Candidate replica selected to promote (logs may retain legacy name) |
| `+promoted-slave` | Candidate replica promoted |
| `+switch-master` | Master config switched to new address |
| `+failover-end` | A failover cycle ended |
| `+slave-reconf-done` | A replica finished reconfiguring after failover |

Event names and log counts depend on version and system state; never assume **every** failover produces one identical line for **every** event on **every** Sentinel.

### 20.1. Read logs chronologically across all sources

When investigating:
1. Record timestamps (sync clocks across machines if possible).
2. Collect logs from **each Sentinel**, not just one.
3. Collect logs from **old primary**, **new primary**, replicas, and Java clients.
4. Correlate network-loss, ODOWN, leader election, promotion, switch-master, and reconnect times.
5. Identify the window when **old P continued accepting writes**.
6. Reconcile writes that were ACKed yet missing on the new primary.

A `+switch-master` log is not proof every app finished switching, much less proof RPO=0.

### 20.2. Pub/Sub events are not a historical log

Sentinel Pub/Sub events reach only connected subscribers; if a consumer is offline, it can miss events. Observability systems should store logs/metrics durably in an independent monitoring backend rather than relying on one subscriber receiving every event.

## 21. Lab A — Inspecting Quorum and Topology Without Breaking Networking

**Prerequisites:** a Redis Sentinel lab with **3 Sentinels + 1 primary + at least 1 replica**, no production data. All addresses in examples are illustrative; substitute your actual lab values.

In a terminal connected to Sentinel:

```bash
redis-cli -h 127.0.0.1 -p 26379
```

At the prompt:

```redis
PING
SENTINEL MASTER mymaster
SENTINEL REPLICAS mymaster
SENTINEL SENTINELS mymaster
SENTINEL CKQUORUM mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

**Expectation:** see primary group `mymaster`, known replicas/Sentinels, healthy CKQUORUM, and the primary address from Sentinel's perspective.

### 21.1. Run from multiple Sentinels

Run the same inspection commands on S1/S2/S3. If Sentinels temporarily show different info, note causes and timestamps. Never treat the first Sentinel returning a primary address as absolute truth in every partition.

### 21.2. Verify Redis data-node roles

On the discovered primary endpoint:

```redis
ROLE
INFO replication
```

Verify `ROLE` reports master. Then connect to replicas per Sentinel info, run `ROLE`, and inspect replication state. This baseline is mandatory before executing a controlled failover test.

### 21.3. Questions

1. Does `CKQUORUM` succeeding prove old P cannot accept writes during a network partition?
2. Quorum=2 with 5 Sentinels: how many votes are required to authorize failover?
3. Can `SENTINEL MASTER` on two different Sentinels diverge temporarily during a partition?
4. Is `ROLE` returning `master` on old P enough to prove it is the primary recognized by the Sentinel majority?

## 22. Lab B — Paper Analysis of a Partition Model

You do not need any network-breaking command to trace the timeline.

Given topology:

```text
Group A: P, S1, client A
Group B: R1, R2, S2, S3, client B
Quorum: 2
```

Read the steps:

1. T0: P, R1, R2 all hold `counter=10`.
2. T1: network splits groups; P loses connectivity to R1/R2.
3. T2: client A sends `INCR counter` to P.
4. T3: S2/S3 mark P SDOWN then ODOWN.
5. T4: majority reached; R1 promoted to new primary.
6. T5: client B sends `INCR counter` to R1.
7. T6: network heals; P becomes replica of R1.

Questions:

- If P returned `11` at T2 and R1 also returned `11` at T5, are the two increments automatically added into `12`?
- If the app issued an invoice based on `11` from P, does Redis still hold proof after T6?
- If `min-replicas-to-write 1` with max-lag=10 is enabled, which writes **may** be blocked and why not immediately?
- If client A queries stale Sentinel S1, what happens with master discovery?

**Guiding answer:** Redis does not merge two diverging counters like a CRDT; one branch can be discarded when P resyncs. Durable event logs/sources of truth are needed for accurate business accounting.

## 23. Lab C — Real Partition Testing Only in an Isolated Environment

Network partition testing must be **authorized by operations** and run inside a **dedicated test** Cluster/VM/container with snapshot/reset scripts and no real data. Never share copy-pasteable commands that break production networking.

### 23.1. Preparation

- Three separate Redis data instances: P, R1, R2.
- Three Sentinels S1, S2, S3 in appropriate failure domains/network namespaces.
- Two clients A/B placed intentionally on opposite sides.
- A lab key `demo:sentinel:partition:counter`.
- An external logger outside Redis tracking requestId, server endpoint, response, and timestamp.
- Plan to roll back/reset the entire topology when done.
- Healthy baseline `ROLE`, `INFO replication`, and `SENTINEL CKQUORUM`.

### 23.2. Test sequence

1. Initialize `counter=0` on P, wait for replicas to catch up.
2. Create the partition matching **P+S1+A / R1+R2+S2+S3+B** using network tools in the isolated environment.
3. Record when S2/S3 transition from SDOWN to ODOWN.
4. Record when failover is authorized and R1 becomes primary.
5. During the partition, attempt writes **only on the demo key** from A to P; record success vs. `NOREPLICAS`.
6. Attempt writes from B to the new primary; record endpoints.
7. Restore networking, let Sentinels converge, and observe P reconfiguring.
8. Compare final data against the **external request ledger**, classifying surviving/lost/duplicate writes.
9. Reset the lab before re-running with different `min-replicas-*` configs.

### 23.3. Two variants to compare

| Variant | Redis data-node policy | What to observe |
| --- | --- | --- |
| A — No healthy-replica requirement | No minimum replica required for writes | Old P can accept writes longer while A stays connected |
| B — Healthy-replica requirement | `min-replicas-to-write 1`, `min-replicas-max-lag 10` | Old P stops accepting writes once replica ACKs go stale |

**Do not extrapolate from one run** that every write is safe. Test varied timings, network latencies, and replica failover selections.

### 23.4. Do not break networking on your working host

Avoid running system-wide firewall edits, disabling host network interfaces, or cutting production Redis ports. Use testbed network namespaces/virtual networks or controlled fault injection with out-of-band management access for recovery.

## 24. Lab D — WAIT/WAITAOF and ACKed Data

In lab Redis with replicas, use **one interactive connection to the primary**:

```redis
SET demo:sentinel:lab:payment:req-001 "PENDING"
WAIT 1 1000
```

Explanation:
- If WAIT returns 1, one replica ACKed prior writes.
- If WAIT returns 0, data may **still have been written on the primary**.
- If the primary crashes afterward, Redis does not promise every WAIT=1 write promotes the specific ACKing replica.

On Redis 7.2+ with appropriate AOF:

```redis
SET demo:sentinel:lab:payment:req-001 "PAID"
WAITAOF 1 1 1000
```

Check both returned numbers. Never treat `(1,1)` as meaning a business transaction is exactly-once or committed to a payment database.

### 24.1. Common mistake with redis-cli

Running `redis-cli -p 6379 SET ...` and `redis-cli -p 6379 WAIT 1 1000` from **two separate processes/connections** does not share the same client offset context as running both commands on one interactive connection.

When testing WAIT, keep the exact connection that performed the write.

### 24.2. Testing with insufficient replicas

If requesting `WAIT 2 1000` with only one online replica, the response can be `1` or lower. `WAIT` does not turn the prior write into an auto-rolling-back transaction; record the outcome state separately.

## 25. Runbook When Receiving a Partition/Split-Brain Alert

### Step 1. Isolate scope without destroying evidence

- How many Redis primary processes still report `ROLE=master`?
- Which nodes are clients sending writes to?
- Which Sentinels see `SDOWN`/`ODOWN`, and which epoch is advertised?
- Is a Sentinel majority reachable?
- Are data replication links `up` or `down`?
- Are there signs of diverging data across branches?
- Did any service emit external side effects based on the old branch?

Do not restart old P or force `REPLICAOF` before collecting evidence/backups for reconciliation; resyncing can wipe divergent state sitting in RAM on the old branch.

### Step 2. Gather info from every component

On Sentinel:

```redis
SENTINEL MASTER mymaster
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
SENTINEL CKQUORUM mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

On Redis data nodes:

```redis
ROLE
INFO replication
INFO persistence
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

On clients:
- Endpoints receiving writes, requestIds, and outcomes.
- Timeouts, `READONLY`, `NOREPLICAS`, primary/connection switches.
- Retry attempts and acknowledgment timestamps.

### Step 3. Stop additional writes to the wrong branch per runbook

Goal is **halting conflicting write paths** without losing recoverable data:

- Stop/throttle app writes or fail closed temporarily for critical workflows.
- Apply routing, firewall/fencing controls designed and tested by the organization.
- Confirm current primary per Sentinel majority/topology before restoring traffic.
- Never arbitrarily run `REPLICAOF NO ONE` or `SENTINEL FAILOVER` to "make another primary."
- Never disable `min-replicas-to-write` just to reopen traffic mid-investigation.

If financial data cannot tolerate discrepancies, **pause sensitive operations** until outcomes are reconciled.

### Step 4. Capture and protect old-branch data when needed

When old P was isolated and before it is reconfigured as a replica, unreplicated writes may remain. If business value demands inspection, authorized staff should follow proper **evidence/data preservation procedures**.

Do not automatically read an old RDB file and bulk-merge it into the new primary. Redis does not know individual request semantics; merging must use event IDs and business rules to avoid double-counting or duplicate payments.

### Step 5. Verify convergence

- Sentinels agree on the same primary name/configuration epoch.
- `ROLE` on the new primary is master; other nodes are properly oriented replicas.
- Replication links recover and offsets advance.
- Client pools rediscovered the address; READONLY/connection errors drop.
- Authorized test writes no longer hit old P.
- Business data source reconciled uncertain-outcome requests.

### Step 6. Post-incident review

- Why did the network partition?
- How long did SDOWN → ODOWN/election/promotion take?
- How long did old P keep accepting writes?
- How did `min-replicas-*` help? Were there false-positive write blocks?
- Did clients use stale Sentinels or hardcoded endpoints?
- Were any ACKed writes missing on the new primary?
- Were monitoring/outbox/backups sufficient to reconstruct business state?

## 26. Matrix of Failure Conditions to Test

| Scenario | Situation | Expected behavior |
| --- | --- | --- |
| Primary process crash | P stops completely | With quorum/majority, failover can proceed |
| Sentinel minority disconnected | 2/5 Sentinels on one branch | Branch lacking majority cannot authorize failover |
| Primary + client isolated | P still serves client A | Split-brain risk if R1 is promoted |
| No min-replicas policy | P loses all replicas but keeps client | P can continue accepting writes |
| min-replicas policy enabled | P lacks recent replica ACKs | `NOREPLICAS` once condition fails |
| Promoted replica lagging | P recently ACKed writes | New primary may lack writes |
| WAIT ACKs sufficient | Write then WAIT>=N | N connection-scoped ACKs received, still not strong consistency |
| WAIT ACKs short | Write then WAIT<N | Write on P may still have succeeded |
| WAITAOF fsync short | Local/replica not fsynced enough | Response below target, does not roll back write |
| Stale Sentinel discovery | S1 has not learned new epoch | Can return old P; client needs role/retry and policy |
| Old primary returns | P sees new config | P may be demoted/resynced; divergent data may vanish |
| Java reconnect | Socket drops mid-write | Outcome unknown; do not retry non-idempotent commands |
| One Sentinel dies | S1 dies, S2/S3 stay up | Verify quorum/majority and failure domain |
| Sentinel Pub/Sub event lost | Listener offline | Rediscover instead of relying on event backlog |
| Critical data Redis-only | Write lost after failover | Reconciliation may fail without a source log |

## 27. Business Case: Order Payment During a Partition

A `checkout` service executes:

```text
1. Payment gateway confirms payment req-007.
2. Service writes Redis status(order42)=PAID.
3. Service returns HTTP 200 to user.
```

After a network partition:
- HTTP service A keeps writing to old P and gets `OK`.
- Sentinels on R1's side promote R1 to primary.
- Client B reads new primary and sees `PENDING`.
- User may click pay again if the app treats a bare Redis key as source of truth.

### 27.1. Concrete risks

- Prompting customer to pay again for an already-paid order.
- Sending duplicate confirmation emails/fulfillment.
- Missing orders on dashboards.
- RequestId dedup markers vanishing with old P.
- Redis counters diverging from accounting reports.
- Timeout retries creating a second payment charge.

### 27.2. Safer design

1. Payment transactions carry an **idempotency key** and payment gateway transaction source.
2. Business database maintains transactions, order status, and a durable outbox as needed.
3. Redis serves as a cache/read model or auxiliary state, never the sole evidence.
4. Consumers process events by requestId/eventId **idempotently**.
5. After failover, reconcile Redis from the database/payment gateway rather than trusting the new primary alone.
6. If latest Redis version falls behind expected version, return **unverified** status rather than initiating a new payment.
7. Monitor reports of missing or intentionally replayed events.

### 27.3. When caches are reconstructible

For product caches or low-criticality landing pages, losing a few writes during failover may be acceptable if cache misses/TTL rebuild them. Sentinel remains valuable there without the cost of a stricter quorum data store.

Choose architecture by **data value**, not the wish that "one Redis setting solves everything."

## 28. Common Misconceptions

| Misconception | Consequence | Accurate understanding |
| --- | --- | --- |
| Sentinel quorum = number of data copies written | False durability promises | Quorum is monitoring consensus |
| Quorum reached means immediate failover | Missing majority votes | Needs leader/epoch authorization |
| One Sentinel SDOWN means primary physically dead | False failover assessment | SDOWN is a local judgment |
| ODOWN means replica promotion finished | Premature evaluation | ODOWN is only a starting condition |
| Majority picked R1 so old P automatically stops writing | Split-brain across partition | No instant fencing across broken network |
| Never can two nodes accept writes | Missing old P branch | Control plane and data plane differ |
| Sentinel auto-merges two branches | Lost old-branch writes | New config wins, no CRDT merge |
| Redis replication = synchronous quorum | Loss of ACKed writes | Replication is async by default |
| `min-replicas-to-write 1` waits per write ACK | Believing RPO is 0 | Checks only recent replica ACKs |
| `WAIT 1` means that replica will be promoted | Lost writes | Which replica promotes is not guaranteed |
| `WAIT` timeout rolls back SET | Wrong retries, duplicates | SET may already have succeeded |
| `WAITAOF` makes Redis strongly consistent | Overpromising | Fsync improves safety, not consensus |
| AOF on old P alone saves every write | Confusing recovery with current topology | Old P branch may be reconfigured and overwritten |
| One Sentinel discovery reply is always fresh | Client writes to old P | Reconnect, check ROLE and policies |
| ROLE=master on old P is enough | Continuing writes to isolated branch | ROLE does not prove Sentinel majority chose P |
| No need to monitor CKQUORUM | Running Sentinels lack failover authority | Monitor quorum and majority |
| Subscribing to `+switch-master` is enough | Missed events while offline | Rediscover upon reconnect |
| Hardcode Redis host even with Sentinel | Writes hitting replica/old primary | Sentinel-aware client/pool |
| Disable `NOREPLICAS` to clear errors | Higher data-loss risk | Evaluate risk and fix replication |
| Retry every timeout | Double charges / double INCRs | Idempotency, unknown outcomes |
| One passing failover test proves RPO=0 | Misses different timings/networks | Test partitions and reconcile |
| Redis Sentinel = Redis Cluster | Wrong sharding/slot design | Two distinct HA mechanisms |
| RDB snapshot equals transactional rollback | Fails to restore latest writes | RDB is a point-in-time snapshot |

## 29. Production Checklist Before Deploying Redis Sentinel

1. **Data classified?** Reconstructible cache vs. transactional data needing near-zero RPO?
2. **Async replication limits understood?** Never promise absolute acknowledged-write durability.
3. **Sentinels placed across distinct failure domains?** Never put three Sentinels on one host.
4. **Quorum chosen and majority verified?** Test `SENTINEL CKQUORUM` from relevant vantage points.
5. **SDOWN/ODOWN understood?** Never equate fault detection with completed failover.
6. **Tested partitions, not just killing primary?** Two distinct failure modes.
7. **Aware old primary can accept writes?** Enforce policy/fencing for critical data.
8. **Evaluated `min-replicas-to-write`?** Choose lag/count per topology and availability SLO.
9. **Not equating min-replicas with WAIT?** Each addresses a different goal.
10. **Checked `WAIT`/`WAITAOF` return counts?** Never ignore below-threshold replies.
11. **Idempotency implemented?** Same requestId across retries; durable state where needed.
12. **Source of truth established?** Payments/orders need dedicated transactions/reconciliation.
13. **Jedis/Lettuce Sentinel-aware?** Never hardcode old primary; pick version-matched APIs.
14. **Checking Redis ROLE after discovery?** Handle stale Sentinels and reconnects.
15. **Not treating ROLE alone as partition authority?** Enforce business policy.
16. **Separate Sentinel and Redis auth/TLS verified?** Never leak credentials.
17. **Advertised addresses/NAT verified?** Clients and peers reach returned endpoints.
18. **Monitoring election/failover timelines?** SDOWN, ODOWN, epoch, switch-master, reconnect.
19. **Monitoring data plane?** Role, replica offset/link, lag, RDB/AOF.
20. **Alerting on NOQUORUM/NOREPLICAS/READONLY?** Distinct failure natures.
21. **Tested stale replicas/read routing?** Never use stale reads for revocation/money.
22. **Protected old-branch data during split-brain investigations?** Avoid resync wiping evidence before reconciliation.
23. **Business conflict-resolution process ready?** Never merge keys blindly.
24. **Tested off-node backups/restores?** Replicas are not independent backups.
25. **Runbooks and safe drills established?** All network-breaking/failover tests stay in labs.
26. **Admin permissions locked down?** Never let arbitrary services invoke `SENTINEL FAILOVER`.
27. **Tested under load and network jitter?** Overly low thresholds risk false failovers.
28. **Availability vs. consistency SLO defined?** Which wins during a partition.
29. **Unknown-outcome recording implemented?** Never convert timeouts into guaranteed failures.
30. **Rehearsed post-failover reconciliation?** Business data accuracy matters more than merely having a primary online.

## 30. Self-Assessment Questions

1. How does a network partition differ from a process crash?
2. Can a live old primary isolated from the Sentinel majority keep accepting writes?
3. How does `SDOWN` differ from `ODOWN`?
4. With 5 Sentinels and quorum 2, at least how many votes are needed to authorize failover?
5. With 3 Sentinels and quorum 2, can a branch with only S1 unilaterally promote a replica?
6. Why is Sentinel quorum not a data-replication quorum?
7. What configuration ordering does epoch protect, and which writes does it not protect?
8. Why might promoted R1 lack a write P just ACKed?
9. After the partition heals, does Redis automatically merge counters from P and R1?
10. How do `min-replicas-to-write 1` and `min-replicas-max-lag 10` operate?
11. Why does that policy still leave a split-brain window?
12. What does `WAIT 1 1000` confirm, and what does it not confirm?
13. If WAIT requests 2 and returns 1, should you unconditionally retry `INCR`?
14. In what dimension does `WAITAOF` improve safety?
15. When Sentinel returns a primary IP, why should a client check `ROLE`?
16. When old P is partitioned, is `ROLE`=master on P enough to prove authority?
17. Why can Sentinel Pub/Sub events not replace reconnect/discovery?
18. Why can an idempotency marker stored only in Redis vanish during failover?
19. In a payment workflow, which system should hold the source of truth?
20. How would you design a lab to distinguish crash failover from split-brain?

## 31. Official References

- Redis — [High availability with Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): SDOWN/ODOWN, quorum, majority, epochs, network partitions, split-brain, and data-safety limits.
- Redis — [Sentinel client specification](https://redis.io/docs/latest/develop/reference/sentinel-clients/): discovery via `GET-MASTER-ADDR-BY-NAME`, `ROLE` verification, and reconnects.
- Redis — [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): asynchronous replication, partial/full sync, and acknowledged-write loss risks.
- Redis — [WAIT](https://redis.io/docs/latest/commands/wait/): replication offset ACKs and consistency limits.
- Redis — [WAITAOF](https://redis.io/docs/latest/commands/waitaof/): waiting for AOF fsync confirmation on Redis 7.2+.
- Redis — [SENTINEL CKQUORUM and Sentinel commands](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): monitoring quorum and master state.
- Redis — [ROLE](https://redis.io/docs/latest/commands/role/) and [INFO](https://redis.io/docs/latest/commands/info/): observing roles, replication, and persistence.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF, fsync, and data-loss bounds.
- Redis — [Jedis guide](https://redis.io/docs/latest/develop/clients/jedis/): Java APIs, including Redis Sentinel support per Jedis version.
- Redis — [Redis Sentinel security](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): auth, ACLs, configuration, and Sentinel operations.

**Conclusion:** Redis Sentinel increases availability through failure detection, quorum/majority leader election, and replica promotion. However, a **network partition** can let an old primary keep serving clients while a new primary is elected on the majority side; data branches **are not auto-merged by Redis**, and writes that returned `OK` can be lost. `min-replicas-to-write` narrows the divergence window; `WAIT`/`WAITAOF` improve safety within ACK/fsync bounds, yet **do not make Sentinel a strongly consistent system**. For Java applications, pair proper discovery/reconnects, idempotency, reliable sources of truth, full-topology monitoring, and lab partition/failover drills to protect business correctness.
