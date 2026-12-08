# WAIT and the Limits of Replication Confirmation in Redis

Redis replication normally operates **asynchronously**: the primary processes a write command, replies to the client, and then propagates changes to replicas via the replication stream. This creates an interval where the application has received a successful write result while one or more replicas have not yet caught up. The **`WAIT`** command lets a client wait until **a specified number of replicas acknowledge processing the replication stream up to the position corresponding to prior write commands on that exact client connection**.

At first glance, `WAIT 1 1000` seems to turn Redis into a synchronous write system. That understanding is **incorrect**. `WAIT` raises confidence that changes reached replicas, yet **does not guarantee data has been fsynced to disk**, **does not create cross-node transactions**, and **does not prove any failover will retain the newly confirmed change**. Applications must also inspect the **actual replica count returned**, rather than assuming that a reply from `WAIT` means the replication target was met.

This lesson belongs to the **Replication** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, connecting to RDB/AOF persistence, Redis Cluster, cache design, Java clients, error handling, and latency. Examples use Redis CLI, Spring Data Redis, and a test Docker environment; triggering failovers or disconnecting replicas in production is discouraged.

**After this lesson, you will be able to:**

1. Explain Redis primary–replica mechanics and what `WAIT` confirms.
2. Call `WAIT numreplicas timeout`, and accurately interpret replies, timeouts, and cases returning fewer replicas than requested.
3. Understand why `WAIT` must run **on the same connection that performed the writes** and why connection pools/Cluster require care.
4. Distinguish replication acknowledgements, AOF fsync, `WAITAOF`, `min-replicas-to-write`, and Redis transactions.
5. Evaluate impacts on read-after-write, failover, RPO/RTO, latency, and throughput.
6. Write Java code handling write responses, ACK counts, and uncertain outcomes.

## 1. Recap of Asynchronous Replication

In the Redis primary–replica model, applications typically write to the primary while replicas receive the change stream and update their datasets.

```mermaid
sequenceDiagram
    participant C as Java client
    participant P as Primary
    participant R1 as Replica 1
    participant R2 as Replica 2
    C->>P: SET order:42 paid
    P-->>C: OK
    P-->>R1: Replication stream
    P-->>R2: Replication stream
    Note over C,R2: After OK, replicas may not have caught up
    R1-->>P: ACK replication offset
    R2-->>P: ACK replication offset
```

In practice, when the primary transmits data and returns replies can interleave due to buffering and networking. The diagram clarifies one essential truth: **returning `OK` to the client does not mean all replicas have acknowledged that change**.

### 1.1. Why Can a Replica Lag Behind?

- Network between primary and replica has RTT or packet loss.
- Replica experiences temporary CPU, I/O, event-loop, or payload decoding bottlenecks.
- Replication connection is disrupted, reconnecting, or performing full resync.
- Large values or write volume exceed the replica's application speed.
- Replica restarted, is loading RDB/AOF, or has not transitioned to online.

An application reading from a replica immediately after `SET` on the primary may receive stale data due to **replication lag**. `WAIT` is designed to improve this within certain boundaries, though it does not replace a complete consistency design.

## 2. What Does WAIT Do?

`WAIT` asks Redis to wait until **at least `numreplicas` replicas** have acknowledged a **replication offset** no smaller than the offset associated with prior write commands from **the exact client connection** calling the command.

Syntax:

```text
WAIT numreplicas timeout
```

| Parameter | Type | Meaning |
| --- | --- | --- |
| `numreplicas` | Non-negative integer | Number of replicas the client wants confirmed |
| `timeout` | Milliseconds | Maximum wait duration in a blocking-capable command context |
| Reply | Integer | **Actual number of replicas** that ACKed up to the required position when the command completes |

Example:

```redis
SET lab:repl:006:order paid
WAIT 1 1000
```

In this example, the client requests at least **1 replica** to catch up to prior writes on **the same connection**, waiting up to **1,000 milliseconds**.

A reply of `(integer) 1` means at least one replica recorded by Redis ACKed the required offset. If the reply is `0`, the one-replica target **was not met when WAIT returned**, even though the preceding `SET` may already have succeeded on the primary.

**Important:** `WAIT` writes no new data, creates no keys, carries no transaction token, and does not alter the outcome of the `SET` already executed.

### 2.1. What Does Timeout = 0 Mean?

In contexts where `WAIT` can block, `timeout=0` means **no time limit**: the command may continue waiting until the requested replica count is reached.

```text
WAIT 2 0
```

If the system has only one online replica, a request waiting for two replicas **can hang indefinitely** until conditions change or the connection closes. Hence, web/worker applications should generally use a **finite timeout** and handle insufficient-ACK branches.

In contexts where Redis is not permitted to block (such as `WAIT` inside `MULTI`/Lua in versions with non-blocking behavior), the command may **immediately return the currently confirmed replica count**. Do not assume `timeout=0` blocks in every context.

## 3. Underlying Mechanism: Replication Offset and ACKs

The primary maintains a **replication stream** and a position in that stream, commonly called the **replication offset**. Replicas send acknowledgement messages (e.g., via the replication protocol's `REPLCONF ACK`) so the primary knows how far each replica has processed the stream.

When a client issues write commands, Redis tracks the relevant replication position state for that client connection. `WAIT` uses **the offset of prior writes from the same connection**, compares it against replica ACKs, and waits until the count is met.

```text
Connection A:
  SET k v      -> client write replication offset: X
  WAIT 1 1000  -> requires >= 1 replica ACK offset >= X

Replica 1:
  ACK offset X - 10  -> insufficient
  ACK offset X       -> target reached
```

`X` is an illustrative symbol, not a fixed offset or the byte size of `SET` alone. Replication stream contents and offset increments depend on commands emitted by the primary.

### 3.1. WAIT Relies on ACKs, It Does Not Retransmit Data

`WAIT` does not trigger retransmission of full RDBs or lost commands to replicas. Bringing replicas up to date depends on **normal replication mechanics**. `WAIT` primarily asks Redis to observe and wait for progress confirmation at the required point.

### 3.2. What Do Replicas Actually Acknowledge?

An ACK practically means the replica has **received/processed the replication stream up to the corresponding offset per Redis's mechanism**. That is valuable for reducing the risk a replica missed a write, yet differs from proving:

- The replica has **fsynced** that data to storage.
- The replica holds an independent/unlosable backup.
- That replica will definitely be elected primary on failover.
- Downstream applications have finished business processing.

Those guarantees require separate mechanisms and operational verification.

## 4. WAIT Returns a Replica Count, Not OK/FAILED

An example with two replicas:

```redis
SET lab:repl:006:counter 10
WAIT 2 500
```

Within 500 ms, outcomes may include:

| WAIT Reply | Interpretation | Application Action |
| ---: | --- | --- |
| `2` | At least 2 replicas ACKed up to required offset | Can mark replication ACK target as met |
| `1` | Only 1 replica ACKed required offset before command ended | **2-replica target not met** |
| `0` | No replicas ACKed up to that position before command ended | **Target not met**; do not assume SET rolled back |

If you request `WAIT 2 500` and get `1`, **WAIT still executed validly**. Returning fewer than the target is not a Redis Error Reply; it is data for the application to act upon.

### 4.1. WAIT Timeout Differs from a Write Error

Suppose:

```text
SET order:42 paid -> OK
WAIT 2 500        -> 1
```

Accurate state:

- **The write succeeded on the primary** per the `SET` reply.
- Redis confirmed only **1 replica** at the required offset.
- **There is no automatic rollback** of `SET` because `WAIT` fell 1 replica short.
- It may not satisfy business durability policies, yet that does not mean the write "never happened."

If an app returns HTTP 500 and **retries `INCR` or a debit command** as if the write never ran, duplicate effects can occur. You need **idempotency** and explicit state classification.

### 4.2. What If WAIT Returns Fewer Than Targeted?

Never default to:

```text
WAIT < target -> automatically resend entire write command
```

Instead, choose one of these approaches depending on requirements:

1. Mark **WRITE_APPLIED_REPLICATION_BELOW_TARGET** in the system.
2. Retain the operation ID for reconciliation against the business source.
3. Report "written, but desired ACK target unmet" if the product contract permits.
4. If still on the same connection and the operation is unchanged, you may wait again per policy, understanding this only observes ACKs further.
5. If stronger durability is required, redesign persistence/consensus rather than setting infinite timeouts.

## 5. Why Must You Mind the Exact Same Client Connection?

`WAIT` tracks the **replication offset of prior write commands on the exact connection that sent WAIT**. It does not accept a key name or transaction ID to infer "wait for this HTTP request's write" if Java switched connections.

Common mistake:

```bash
# WRONG for verifying the same write-offset:
redis-cli SET lab:repl:006:demo value
redis-cli WAIT 1 1000
```

Those two lines normally spawn **two separate `redis-cli` processes and two distinct TCP connections**. The second `WAIT` is not guaranteed to wait for the `SET` offset from the first connection. It can return a plausible-looking number that **does not verify the write you intended to wait on**.

### 5.1. Right Way: One Interactive redis-cli Session

```bash
redis-cli -p 16379
```

Inside a single session:

```redis
SET lab:repl:006:demo value
WAIT 1 1000
GET lab:repl:006:demo
```

Keep one connection for both `SET` and `WAIT` so the offset tracked by `WAIT` corresponds to the writes that client just sent.

### 5.2. Connection Pooling in Java

Bug-prone pattern:

```text
redisTemplate.opsForValue().set("k", "v");  // connection A
redisTemplate.execute(raw WAIT);            // potentially connection B
```

If an abstraction/pool does not guarantee connection affinity, `WAIT` can run on a different connection. **Never treat two independent template calls as a single Redis session.**

Solutions:

- Use a `RedisCallback` and **a single `RedisConnection`** scoped within the callback.
- Or explicitly hold one Lettuce/Jedis connection for both writes and `WAIT`.
- With Redis Cluster, ensure both write commands and `WAIT` target **the exact primary/node and same connection** for the relevant shard.

### 5.3. Never Switch to a New Connection Thinking You Can "Continue WAITing"

If the connection that sent the write dropped, a new connection does not carry the old connection's **per-client write offset** for the app to automatically resume. Calling `WAIT` on a fresh connection **is not a tool to query replication status of an old operation**.

When write outcome is uncertain, reconcile state/idempotency from authoritative data rather than waiting on an offset a new client cannot reference.

## 6. Timeline: Write, Replica ACK, and Failover

Example with two replicas R1 and R2:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary P
    participant R1 as Replica R1
    participant R2 as Replica R2
    C->>P: INCR counter
    P-->>C: 11
    C->>P: WAIT 1 500
    P-->>R1: Replication stream to offset X
    R1-->>P: ACK X
    P-->>C: 1
    Note over P,R2: R2 may still lag
    P-xP: Suppose primary fails
    Note over R1,R2: Failover is not automatically bound by WAIT
```

Returning `1` proves Redis observed **one** replica ACK when `WAIT` ran; it does not indicate **which replica** will be elected primary or promise that data was fsynced.

If a power outage wipes unpersisted data on both primary and the ACKed replica, or failover promotes a lagging copy, a write previously confirmed by `WAIT` can still vanish after recovery.

**`WAIT` improves probabilistic/situational safety; it does not turn asynchronous Redis replication into consensus.**

## 7. Read Consistency on Replicas After WAIT

An application might attempt:

```text
SET user:42:profile v2
WAIT 1 1000
GET user:42:profile from replica
```

If `WAIT` returns `1`, **at least one replica** ACKed that position. However, `WAIT` **does not return the ID of the replica**, so if the app picks a random replica to read, the chosen replica might **not be the one that ACKed**.

### 7.1. Read-After-Write Strategies

| Requirement | Approach to Consider |
| --- | --- |
| Read-your-writes right after writing | Read back from **primary** on appropriate path |
| Tolerate brief stale reads | Normal replica read, accounting for replication lag |
| Increase odds data reached a replica | Use `WAIT` with suitable target; **do not assume any arbitrary replica updated** |
| Confirm a specific replica | Check that replica's state/offset via tested mechanisms; WAIT returns no ID |
| Strong consistency across failover | Consider a data store/architecture with matching guarantees, not WAIT alone |

Even after `WAIT`, reading from a lagging replica or a recently restarted node can return stale state. Especially during topology changes, "at least one replica ACKed" is not a consistent-read guarantee across all endpoints.

### 7.2. Read-Only Replicas Do Not Automatically Become Strongly Consistent

Redis replicas can serve read-only traffic per configuration, yet replica reads inherently involve replication lag. `WAIT` does not alter that nature across all replicas. Evaluate consistency along the **actual read path**, not just the write path.

## 8. WAIT Is Not Equivalent to AOF or RDB fsync

Redis provides persistence via RDB and AOF; a replication ACK is a **different milestone** from durable disk persistence.

```text
Primary:
  processes SET -> emits replication stream -> returns OK

Replica:
  receives/applies change -> sends replication offset ACK
  [may still be waiting for write/fdatasync/fsync per AOF and OS]
```

Thus `WAIT 2 1000` can achieve two ACKs even when:

- Replicas use AOF `appendfsync everysec` and haven't fsynced the latest writes.
- Replicas lack AOF/RDB configured for desired recovery.
- Disk or node loses data after the ACK.
- Failover fails to elect an ACKed replica.

| Milestone | Evidence Obtained | Not Automatically Guaranteed |
| --- | --- | --- |
| `SET` returns `OK` | Primary reported write success | Replica applied, fsynced, or failover preserves it |
| `WAIT` meets count | Enough replicas ACKed client's replication offset | Replica fsync, consensus, cross-node transactions |
| AOF fsync | Storage durability milestone on node per config/mechanics | All replicas have data, absolute hardware immunity |
| Backup/restore test | Proof of restoring a dataset per procedure | Zero RPO across all future incidents |

### 8.1. Power Outage Risk Example

```text
T0: SET order:42 paid -> OK
T1: R1 receives write and ACKs -> WAIT 1 returns 1
T2: R1 has not yet fsynced change (AOF everysec)
T3: Both Primary and R1 lose power abruptly
T4: Recovery may hold only stale data
```

This illustrative case does not mean Redis loses data on every power loss; it demonstrates that **in-RAM ACKs differ from durable on-disk ACKs**.

## 9. WAITAOF: A Separate Tool for fsync Confirmation

In supported Redis versions, notably since **Redis 7.2**, the **`WAITAOF`** command waits for related AOF writes to sync on the **local primary** and/or the requested number of replicas.

Syntax:

```text
WAITAOF numlocal numreplicas timeout
```

Where:

- `numlocal`: requires local node AOF fsync status, usually `0` or `1`.
- `numreplicas`: number of replicas required to confirm AOF fsyncing the change.
- `timeout`: milliseconds.
- Reply provides **two counts** for achieved local and replica fsyncs, not a single integer like `WAIT`.

**Illustrative** example depending on version, AOF config, and permissions:

```redis
SET lab:repl:006:durable yes
WAITAOF 1 1 1000
```

When system and storage meet criteria, output can resemble two `1`s for local and replicas. If AOF is disabled or the endpoint lacks support, the command may error or fall short of target.

### 9.1. How Do WAIT and WAITAOF Differ?

| Criterion | `WAIT` | `WAITAOF` |
| --- | --- | --- |
| Goal | **Replication offset** ACK | **AOF fsync** ACK where supported |
| Arguments | `numreplicas timeout` | `numlocal numreplicas timeout` |
| Reply | Single ACKed replica count | Local and replica fsync counts observed |
| Depends on AOF enabled? | Not directly | Relies on AOF and version support |
| Controls consensus failover? | No | **No** |
| Creates distributed transactions? | No | No |
| Availability | Many earlier Redis versions | Redis 7.2+ when deployed with support |

**`WAITAOF` also does not turn Redis into a consensus database or guarantee "never lose data."** Fsync has limits from OS, storage hardware, simultaneous failures, and failover/restore procedures. Verify actual endpoint support rather than relying solely on version numbers.

### 9.2. Do Not Call WAITAOF as a Default Replacement

If a workload is just a rebuildable cache, waiting for disk fsync on every request is rarely worth the cost. If a workload is a payment ledger needing strong durability and transactions, even `WAITAOF` cannot replace a storage engine with proper transactions/consensus.

## 10. WAIT and min-replicas-to-write

Redis has another setting pair:

```text
min-replicas-to-write 1
min-replicas-max-lag 10
```

These settings let the primary **reject writes when fewer than N replicas are deemed relatively up-to-date** per lag criteria, depending on version and system state.

**Key distinction:** this is a prerequisite on **replica link/lag status before accepting writes**, not proof that **each specific write** was ACKed by those replicas.

| Mechanism | Question Answered |
| --- | --- |
| `min-replicas-to-write` + `min-replicas-max-lag` | Are enough relatively healthy replicas connected for the primary to **keep accepting writes**? |
| `WAIT N T` | Have prior writes on **this connection** been ACKed by at least N replicas up to their offset? |
| `WAITAOF` | Have local/replica AOF fsync milestones been reached per supported mechanics? |

### 10.1. Do Not Treat min-replicas as Quorum Consensus

This setting helps prevent an isolated primary from accepting writes indefinitely, yet includes no majority commit algorithm guaranteeing every write is replicated before the primary returns success.

Lag update intervals and network state create discrepancy windows. When an app must verify a specific write, use the appropriate mechanism and check per-operation results rather than just reading Redis config.

### 10.2. Caution When Adjusting Configuration

The lines above are **example redis.conf contents**. Never alter production runtime config for practice without authorization and a risk-mitigation plan. Setting min-replicas too high can make Redis **reject writes during replica issues**, directly impacting availability.

## 11. WAIT After MULTI/EXEC, Pipelining, and Lua

Multiple operations can be grouped in transactions or scripts, yet you still must place `WAIT` properly to achieve your goal.

### 11.1. After EXEC on the Same Connection

```redis
MULTI
SET lab:repl:006:a A
INCR lab:repl:006:counter
EXEC
WAIT 1 1000
```

With one client connection to the primary, `WAIT` **after `EXEC`** is the clear pattern: it tracks the replication offset of writes executed inside that transaction (along with any earlier writes on the same connection).

**No rollback:** if `WAIT` returns `0`, commands in `EXEC` are not undone. If one command in `EXEC` fails at runtime, Redis transactions do not automatically undo the other succeeded commands either.

### 11.2. WAIT Inside MULTI/Lua Does Not Block as Expected

In modern Redis versions supporting `WAIT` inside non-blocking contexts (like transactions or scripts), `WAIT` can **return the already known ACK count immediately** instead of waiting up to `timeout`.

Therefore avoid designing:

```redis
MULTI
SET k v
WAIT 1 1000
EXEC
```

and assuming `WAIT` inside the transaction delays commit until a replica catches up. The right pattern is **execute writes/`EXEC`, then call `WAIT` outside** on the same connection.

The same applies to Lua/Redis Functions: to observe ACKs for writes from a script, call `WAIT` **after `EVAL`/`FCALL` returns**, on the appropriate session/connection, rather than attempting a synchronous wait inside the script.

### 11.3. Pipelining Is Not a Transaction

If Java pipelines:

```text
SET key1 v1
SET key2 v2
WAIT 2 1000
```

over **the same connection**, sent in order so `WAIT` runs after both writes, it can wait for the associated offsets. However, note:

- Pipelining **does not** make two writes an atomic transaction.
- If one write fails, never assume the whole batch succeeded just because `WAIT` later met its target.
- A Java client may use multiple nodes/connections in Redis Cluster; **same connection/primary** affinity must be verified.
- If a timeout/disconnect occurs before receiving each command's reply, their status may be **UNKNOWN**; `WAIT` does not prove they succeeded.

## 12. Redis Cluster: WAIT Is Scoped to a Shard's Primary

Redis Cluster partitions 16,384 hash slots across primaries. Each primary has its own replication stream for its shard's replicas.

Suppose:

```text
Shard A: Primary A -> Replicas A1, A2
Shard B: Primary B -> Replicas B1, B2
```

`SET order:{tenant42:order7}:state paid` routes to the primary owning that key's hash slot. A `WAIT 1 1000` intended to wait for this write must run on **that exact primary connection**, not some other random node in the cluster.

### 12.1. WAIT on Another Node Causes False Confidence

```text
Java client:
  SET key on Primary A
  WAIT 1 1000 on Primary B
```

`WAIT`'s result on B **proves nothing** about A's write replicating. Two primaries have independent replication offsets and replica lists.

### 12.2. Multi-Slot Batch

If an app writes two keys belonging to two different primaries:

```text
SET keyA -> Primary A
SET keyB -> Primary B
```

No single `WAIT` on any node provides a **cluster-wide quorum ACK** for both writes. You must:

1. Identify each primary/slot receiving writes.
2. Maintain connections/sessions matching the writes on each node.
3. Wait for/evaluate ACKs **separately per primary** as required.
4. Accept that this is **not an atomic cross-shard transaction**.

### 12.3. Hash Tags Are Not a Cure-All

Keys sharing a hash tag:

```text
order:{tenant42:order7}:status
order:{tenant42:order7}:counter
```

land in the same slot, convenient for multi-key transactions or scripts in Cluster. Yet co-locating too much data under one slot creates a **hot slot**. Do not distort sharding design solely to cover everything with one `WAIT` when business logic does not genuinely share scope.

## 13. Quick Demo on an Existing Primary–Replica Setup

Suppose a primary and at least one replica are already running. On the primary, inspect topology:

```bash
redis-cli INFO replication
```

Typical details:

```text
role:master
connected_slaves:2
master_repl_offset:...
slave0:ip=...,port=...,state=online,offset=...,lag=...
slave1:ip=...,port=...,state=online,offset=...,lag=...
```

This is **illustrative sample output**. Redis may use legacy `master/slave` field names in `INFO` even though the lesson uses primary/replica; exact fields vary by version.

### 13.1. Using a Single Interactive Connection

```bash
redis-cli
```

In the session:

```redis
SET lab:repl:006:status updated
WAIT 1 1000
GET lab:repl:006:status
```

When replicas are online and caught up, `WAIT` can return `1` or higher if multiple replicas ACK. **Do not write tests asserting the result equals exactly `1`** when multiple replicas exist; the proper assertion is `ackCount >= target`.

### 13.2. ACK Count Is Not Configured Replica Count

Even if `INFO replication` shows `connected_slaves:2`, `WAIT 2 500` can still return `1` when one replica lags, or `0` if neither ACKs in time. Distinguish:

- Replicas listed by the primary.
- Replicas actually online/caught up.
- Replicas that ACKed the needed offset **within the WAIT window**.

Never use `connected_slaves` as sufficient evidence of an operation's durability.

## 14. Docker Lab: Running One Primary and Two Replicas

This lab is a **practice guide only**; there is no need to run tools or create files inside the lesson workspace. Docker commands must run on an authorized test machine with distinct container/network names.

### 14.1. Create Network and Primary

```bash
docker network create redis-wait-lab

docker run -d --name redis-wait-primary \
  --network redis-wait-lab -p 16379:6379 \
  redis:7.4 redis-server --appendonly yes
```

`redis:7.4` is merely an illustrative tag for Redis 7.x lab use, not a requirement to use that exact latest tag. Do not use images or ports disallowed in your environment.

### 14.2. Create Two Replicas

```bash
docker run -d --name redis-wait-r1 \
  --network redis-wait-lab -p 16380:6379 \
  redis:7.4 redis-server --replicaof redis-wait-primary 6379

docker run -d --name redis-wait-r2 \
  --network redis-wait-lab -p 16381:6379 \
  redis:7.4 redis-server --replicaof redis-wait-primary 6379
```

Containers on the same Docker network should resolve `redis-wait-primary` via internal DNS. If a replica is not online yet, wait for replication to finish **before testing `WAIT` replies**, rather than misreading an active full sync as failure.

### 14.3. Inspect Status

```bash
docker exec redis-wait-primary redis-cli INFO replication
docker exec redis-wait-r1 redis-cli INFO replication
docker exec redis-wait-r2 redis-cli INFO replication
```

On the primary expect `connected_slaves:2` and replicas showing online once synced. On replicas expect `role:slave`, `master_link_status:up`, and relevant offsets.

### 14.4. Practice WAIT on the Same Connection

Open an **interactive** `redis-cli` session on the primary:

```bash
docker exec -it redis-wait-primary redis-cli
```

Type inside that session:

```redis
SET lab:repl:006:counter 1
WAIT 2 1000
GET lab:repl:006:counter
```

When both replicas are healthy, `WAIT` can return `2`. If not, inspect `INFO replication` and replication lag. Do not force results by repeating `INCR` multiple times.

### 14.5. Test Insufficient Replicas

**In your isolated lab**, stop the second replica:

```bash
docker stop redis-wait-r2
docker exec redis-wait-primary redis-cli INFO replication
```

Inside the still-open primary session, try:

```redis
SET lab:repl:006:counter 2
WAIT 2 500
GET lab:repl:006:counter
```

With only one replica online/caught up, `WAIT` normally returns `1` after the timeout; the key on primary remains `2`. **Actual results depend on link state and lab timing**, so record the real number and explain it rather than asserting every run returns the identical value.

### 14.6. Restart Replica and Verify

```bash
docker start redis-wait-r2
docker exec redis-wait-primary redis-cli INFO replication
```

After the second replica re-syncs, try a new write and `WAIT 2 1000` on **the same `redis-cli` session** as that write. Never use `WAIT` in a fresh session to infer the exact replication state of a write from a previous session.

### 14.7. Clean Up Lab Resources

```bash
docker stop redis-wait-r2 redis-wait-r1 redis-wait-primary
docker rm redis-wait-r2 redis-wait-r1 redis-wait-primary
docker network rm redis-wait-lab
```

Run only after confirming these Docker names belong to **your lab**. Never delete production containers/networks, and never run `FLUSHDB`/`FLUSHALL` on shared Redis instances.

## 15. Spring Data Redis: Writing and WAITing on the Same RedisConnection

The following example uses a `RedisCallback` to hold the same `RedisConnection` for the operation's scope. It works best for **standalone Redis or a specific primary endpoint**; Redis Cluster requires an adapter/routing capable of pinning the exact primary.

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ReplicationWaitService {
    private final StringRedisTemplate redis;

    public ReplicationWaitService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] bytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public record WriteAck(boolean writeSucceeded,
                           long replicasAcknowledged,
                           boolean replicationTargetMet) {}

    public WriteAck setAndWait(String key, String value,
                               int requiredReplicas, long timeoutMillis) {
        if (requiredReplicas < 0 || timeoutMillis < 0) {
            throw new IllegalArgumentException("Invalid WAIT parameters");
        }
        return redis.execute((RedisCallback<WriteAck>) connection -> {
            // Same connection for SET and WAIT; avoid separate template calls
            // that might borrow different connections from the pool.
            Boolean written = connection.stringCommands().set(
                bytes(key), bytes(value));

            if (!Boolean.TRUE.equals(written)) {
                throw new IllegalStateException(
                    "SET was not confirmed successful");
            }

            Object reply = connection.execute(
                "WAIT",
                bytes(Integer.toString(requiredReplicas)),
                bytes(Long.toString(timeoutMillis))
            );
            if (!(reply instanceof Number number)) {
                throw new IllegalStateException(
                    "Unexpected WAIT response");
            }

            long ackCount = number.longValue();
            return new WriteAck(true, ackCount,
                                ackCount >= requiredReplicas);
        });
    }
}
```

**Code prerequisites and limitations:**

- Uses Java supporting `record` and pattern matching `instanceof`; adapt if targeting older Java.
- `connection.stringCommands().set` and raw `execute("WAIT", ...)` must be verified with your **actual Spring Data Redis/Lettuce/Jedis version**; proxies or cluster clients are not automatically guaranteed to route properly.
- `RedisCallback` uses one connection within the callback; crucially, do not split `SET` and `WAIT` across two separate pooled callbacks.
- This example only handles the **successful reply** path. Production code must classify write/`WAIT` exceptions, disconnects, timeouts, and `UNKNOWN` outcomes.
- `replicationTargetMet=false` **does not delete the key** just written. It simply indicates the replica ACK target was unmet.
- Do not interpret `writeSucceeded=true` as data being fsynced or surviving every failover.

### 15.1. Adapting for Redis Cluster

In Cluster, `SET` on a key is routed by the client to that slot's primary. `WAIT` has no key name, so sending it via a generic connection abstraction is **not guaranteed** to hit that exact primary.

When using Cluster:

1. Compute the slot from the key.
2. Select the primary owning that slot.
3. Use a specific connection to that primary for both write and `WAIT`.
4. Upon `MOVED`/`ASK`, topology changes, or failover, re-evaluate overall commit/ACK status of the operation.
5. Never pair a `WAIT` response from another node with a write on the original node.

**Never assume** the `RedisCallback` above is Cluster-safe merely because `RedisTemplate` supports Cluster. Write integration tests against your real topology and client.

## 16. Business Outcome Modeling: Do Not Use a Single Boolean

A write API returning `true`/`false` cannot express all outcomes when `WAIT` is involved.

Suggested statuses:

```text
WRITE_FAILED_CONFIRMED
WRITE_APPLIED_ACK_TARGET_MET
WRITE_APPLIED_ACK_TARGET_NOT_MET
WRITE_OUTCOME_UNKNOWN
ACK_OUTCOME_UNKNOWN_AFTER_WRITE
```

| Status | When Used | Handling |
| --- | --- | --- |
| `WRITE_FAILED_CONFIRMED` | Redis returned a clear write error; no write occurred | Fix error or handle per policy |
| `WRITE_APPLIED_ACK_TARGET_MET` | Write reply succeeded and WAIT reached enough ACKs | Report ACK level met; do not promise fsync |
| `WRITE_APPLIED_ACK_TARGET_NOT_MET` | Write succeeded, WAIT returned fewer than target | Do not roll back; record state and reconcile if needed |
| `WRITE_OUTCOME_UNKNOWN` | Write reply or connection lost during write | Reconcile/check idempotency before retrying |
| `ACK_OUTCOME_UNKNOWN_AFTER_WRITE` | Write confirmed succeeded, yet WAIT reply lost | WAIT ACK unknown, though write was not undone |

### 16.1. HTTP/API Status Example

A cache-update API might accept `WAIT` falling below target and log a warning metric. A critical business API might require higher durability and **refrain from claiming "durably committed"** until further checks pass.

There is no single HTTP status code right for every domain. What matters is **explicitly defining response contracts** and avoiding returning "completely failed, please retry" when the write actually applied.

### 16.2. Idempotency on Retry

```text
operationId = payment-123
intent = "mark payment completed"
SET payment:123 status=completed
WAIT 1 500 -> 0
```

Retrying the whole operation without checking operation IDs or versions can overwrite newer state or duplicate side effects. With `INCR`/`XADD`/`LPUSH`, duplication risk is even clearer.

Safer design employs:

- Unique operation ID and idempotency marker/state.
- Conditional updates or Lua/Functions when atomic check-and-write is needed.
- Authoritative business source with transactions/unique constraints for critical data.
- Periodic reconciliation when write ACKs fall short or client replies are lost.

## 17. WAIT Does Not Create Exactly-Once or Replace Transactions

Three concepts to separate:

1. **Operation atomicity**: a single `INCR` or Lua script can execute atomically on a Redis primary.
2. **Replication acknowledgement**: `WAIT` reports how many replicas ACKed a position in the replication stream.
3. **Business exactly-once**: a requirement like "charge once" requires idempotency, deduplication, DB transactions, and cross-system error handling.

`WAIT` lives strictly in the second layer.

### 17.1. Wrong Pattern

```text
INCR orders:processed
WAIT 2 1000 -> 1
HTTP 500 -> client retries
INCR orders:processed
WAIT 2 1000 -> 2
```

The counter incremented **twice** even though the app thought it "waited for replication" each time. `WAIT` cannot recognize that two `INCR` commands belong to the same business operation.

### 17.2. Better-Directed Pattern

```text
requestId = "evt-42"
Lua:
  if processedRequestId exists:
    return previousResult
  validate request
  apply increment once
  store processedRequestId and result
EVAL -> result
WAIT target timeout
```

The script still must obey key declarations/Cluster same-slot rules, retention markers, and runtime error handling. `WAIT` is only an ACK observation step **after** execution, not a standalone idempotency solution.

## 18. Performance: How WAIT Increases Latency and Reduces Throughput

Redis pipelining typically cuts RTT overhead in batches. `WAIT` intentionally introduces a barrier waiting for replicas to catch up to a replication point.

Request service time may include:

```text
request latency
  = primary write processing time
  + replica propagation/application time
  + ACK return time to primary
  + client/queue/scheduler overhead
```

This model is conceptual; stages can overlap based on networking, buffering, and server load.

### 18.1. Higher Targets Increase Wait Times

| Design | Advantage | Trade-Off |
| --- | --- | --- |
| No WAIT | Low write latency, simple | Replicas may lag when client sees OK |
| `WAIT 1 100` | Increases odds >=1 replica received write | Adds tail latency and insufficient-ACK risk |
| `WAIT 2 1000` | Demands 2 replica ACKs if enough replicas exist | Slower when replicas are weak/missing |
| `WAIT 2 0` | No wait timeout in blocking context | Can hang indefinitely and exhaust pools |
| `WAITAOF` | Additionally confirms AOF fsync where supported | I/O/latency cost, not failure-proof |

**Never pick timeouts by guesswork.** Benchmark RTT to replicas, p50/p95/p99 latency, write rate, replica outage likelihood, and acceptable RPO.

### 18.2. Batch Waiting When Business Logic Permits

If one client connection sends several sequential writes and then calls `WAIT`, it waits for replication up to the final offset, covering prior writes on that same connection.

```text
Connection A:
  SET cache:a v1
  SET cache:b v2
  SET cache:c v3
  WAIT 1 500
```

This saves waiting overhead compared to calling `WAIT` after every command. However:

- Does not make the batch an atomic transaction.
- If one command errors, handle its result individually.
- If the connection drops before `WAIT`, some writes' outcomes are unknown.
- In Cluster, batches must be split by primary/connection.
- An ACK at the end offset does not prove each write succeeded business-wise—only that the replication stream was processed.

## 19. Observing and Diagnosing Replica ACKs

### 19.1. INFO replication

```bash
redis-cli INFO replication
```

Useful details:

- Node role: primary/replica.
- Connected replica count known to primary (`connected_slaves` in common versions).
- `online` or syncing state of each replica.
- Primary replication offset (`master_repl_offset`).
- Replica offsets/lag and upstream link status.

Some displayed fields use legacy `master`/`slave` names. Never rely on field naming as proof of exact Redis version without checking the running server.

### 19.2. INFO persistence

```bash
redis-cli INFO persistence
```

Helps inspect which AOF/RDB features are active/failing, distinguishing between:

- `WAIT` lacking ACKs due to replication lag.
- Writes/recovery hindered by storage errors.
- Unstable AOF fsync or rewrites creating I/O load.

**Never treat `INFO persistence` as proof that a specific write was fsynced.** That requires supported per-operation mechanisms and checks.

### 19.3. Application Metrics to Measure

| Suggested Metric | Why Needed |
| --- | --- |
| `redis_wait_requests_total` | How often WAIT is used |
| `redis_wait_target_replicas` | ACK target per request |
| `redis_wait_ack_count` | Actual ACKs received |
| `redis_wait_below_target_total` | Rate of unmet targets |
| `redis_wait_latency_ms` | p50/p95/p99 WAIT latency |
| `redis_write_unknown_total` | Writes with lost replies |
| `redis_ack_unknown_total` | WAITs with lost replies after write succeeded |
| `replication_lag_bytes` | Offset gap between primary and replica |
| `replication_link_down_total` | Replication link disconnects |
| `reconciliation_pending` | Operations awaiting reconciliation |

These names are **application metric suggestions**, not built-in Redis fields. Never log passwords, tokens, PII, or full sensitive keys in metric labels.

## 20. Runbook When WAIT Consistently Returns Few Replicas

Suppose an app requests `WAIT 2 500` and repeatedly gets `1` or `0`:

1. **Verify topology:** how many online replicas does the primary have? Are any full-syncing/restarting?
2. **Same connection?** Did write and `WAIT` share the exact connection to the right primary?
3. **Right cluster shard?** Was `WAIT` routed to a different node by Java client routing?
4. **Right timeout?** `500` is milliseconds; is it shorter than real RTT/lag?
5. **Check network:** packet loss, jitter, DNS/proxy/TLS issues, bandwidth caps.
6. **Check replica CPU/I/O:** is the node busy loading/persisting, swapping, or throttled?
7. **Read INFO replication:** offsets, lag, link status, sync; check replicas known to primary.
8. **Check Redis load:** write throughput spikes, write amplification, backlog, large values.
9. **Classify business impact:** write succeeded with low ACK differs from a failed write command.
10. **Reconcile and adjust:** handle operations with unmet ACKs, update alerts and capacity plans.

### 20.1. Do Not Fix by Increasing Timeout Indefinitely

If only 1 replica exists and the app asks for 2, `WAIT 2 0` can block forever. Fix the topology or target policy; raising timeouts does not create extra replicas.

### 20.2. Check Client Auto-Reconnect

Drivers can reconnect and send subsequent commands over a different connection. Without proper guarantees, a `WAIT` on a new session does not cover an old connection's writes. Explicitly track connection lifecycles and `UNKNOWN` commit states.

### 20.3. Permission Limits on Managed Redis

`INFO replication`, `CONFIG GET`, or admin commands may be restricted by ACLs/managed providers. `NOPERM` does not prove Redis has no replicas; use official provider metrics/APIs or an authorized monitoring account.

## 21. Verification Exercises

Exercises below use a lab Redis with primary and replicas you are permitted to start/stop. **Never intentionally shut down replicas or trigger failovers in production** just to observe `WAIT` replies.

### Exercise A — Compare Writes Without WAIT vs. With WAIT

On an interactive `redis-cli` connection:

```redis
SET lab:repl:006:a A
WAIT 1 1000
GET lab:repl:006:a
```

Explain the two milestones: the `SET` reply and the `WAIT` reply; which confirms the replica and which confirms the primary?

### Exercise B — WAIT with Target Higher Than Replica Count

In a lab with one online replica:

```redis
SET lab:repl:006:b B
WAIT 2 300
GET lab:repl:006:b
```

Typical expectation: `WAIT` returns less than `2`, while the key on primary is written. Never mark the entire operation as "never happened."

### Exercise C — Compare WAIT on Same Connection vs. Two Connections

Run:

```bash
redis-cli SET lab:repl:006:c C
redis-cli WAIT 1 1000
```

Explain **why this is not a valid check for the write just performed**, regardless of `WAIT`'s reply. Then use one interactive session and compare.

### Exercise D — Read from Two Replicas

After `SET` + `WAIT 1 1000` on primary, read the same key from **both R1 and R2**. If the replicas differ or one is offline, explain why `WAIT 1` does not promise every arbitrary replica has the data at read time.

### Exercise E — WAIT After MULTI/EXEC

```redis
MULTI
SET lab:repl:006:txn ready
INCR lab:repl:006:txn-count
EXEC
WAIT 1 1000
```

Questions: does `WAIT` falling below target roll back `EXEC`? Can you tell from `WAIT`'s reply alone that every command inside `EXEC` succeeded?

### Exercise F — INCR and Dangerous Retry Scenario

```text
INCR processed:orders -> 11
WAIT 2 500 -> 1
Java retries INCR -> 12
```

Design an operation ID mechanism so identical business requests never increment twice, plus a reconciliation flow when ACKs fall short.

### Exercise G — Cluster and Two Primaries

In a Redis Cluster lab, check the slots of:

```bash
redis-cli CLUSTER KEYSLOT 'order:{tenant42:order7}:state'
redis-cli CLUSTER KEYSLOT 'order:{tenant42:order8}:state'
```

Suppose they reside on two different primaries. Sketch separate connection/write/`WAIT` flows for both shards and explain why a `WAIT` on primary A does not confirm writes on B.

### Exercise H — Power-Loss Durability Analysis

Compare two setups:

```text
Scenario 1: WAIT 2 1000, replica AOF appendfsync everysec
Scenario 2: WAITAOF 1 1 1000, supported Redis and AOF enabled
```

Compare confirmation scopes, I/O/latency costs, and why neither can be called "absolute zero data loss." Do not deliberately pull power on shared machines to test.

### Exercise I — Reading INFO replication and Metrics

```bash
redis-cli INFO replication
redis-cli INFO persistence
```

Record online replica count, offsets, and AOF/RDB state. Compare against `WAIT 2 500` in an appropriate session. Why can `connected_slaves=2` still return `WAIT=1`?

### Exercise J — Clean Up Within Lab Namespace

Delete only keys definitely belonging to the lab that you created:

```bash
redis-cli DEL lab:repl:006:demo lab:repl:006:status lab:repl:006:counter lab:repl:006:a lab:repl:006:b lab:repl:006:c lab:repl:006:txn lab:repl:006:txn-count
```

Never run `FLUSHDB`/`FLUSHALL` or alter production replicas for cleanup. If you created the Docker lab in Section 14, clean up only those lab containers/network as described.

## 22. Common Misconceptions

| Wrong Claim | Accurate Fact |
| --- | --- |
| "`SET` returning OK means replicas saved the data." | Replication is normally asynchronous |
| "`WAIT` returns OK or FAILED." | `WAIT` returns the **actual ACKed replica count** |
| "`WAIT 2 500` returning 1 means `SET` failed." | Write may have succeeded; only ACK target unmet |
| "`WAIT` below target rolls back the write." | `WAIT` **does not roll back** |
| "`WAIT` guarantees replicas fsynced AOF." | It checks **replication ACKs**, not disk fsync |
| "With 2 online replicas, `WAIT 2` always returns 2." | Replicas may not have ACKed the needed offset yet |
| "`timeout=0` means do not wait." | In blocking contexts, it means **wait indefinitely** |
| "`WAIT` uses key name to locate the write." | `WAIT` uses the **client connection's** offset state |
| "Two separate `redis-cli` calls share one connection." | Each process normally opens a new connection |
| "Separate `RedisTemplate.set` and `RedisTemplate.WAIT` always work." | Pool may hand out a different connection |
| "`WAIT` returning 1 means any replica read is fresh." | `WAIT` does not identify which replica ACKed |
| "`WAIT 1` protects across all failover scenarios." | Failover may promote another replica; ACKs aren't fsync |
| "`WAIT` is distributed consensus / quorum commit." | Provides none of those guarantees |
| "`WAITAOF` is just `WAIT` renamed." | `WAITAOF` tracks **local/replica fsync** |
| "`min-replicas-to-write` confirms every write reached replicas." | It gates write acceptance based on general replica health |
| "`WAIT` inside `MULTI` always blocks for timeout." | In non-blocking contexts it can return immediately |
| "`WAIT` after `EXEC` rolls back `MULTI` if replicas lack." | `EXEC` already ran; `WAIT` only checks ACKs |
| "`WAIT` on primary A confirms writes on primary B." | Replication offsets are independent per shard |
| "`WAIT` meeting target means every business write succeeded." | Must check individual write replies |
| "Driver reconnects and `WAIT` covers the old connection's write." | Connection write offset does not carry over |
| "`WAIT` solves exactly-once." | Requires separate idempotency/operation IDs |
| "Increasing timeout fixes missing physical replicas." | Timeouts cannot conjure more replicas |
| "`WAIT` ACKs prove data is backed up on replicas." | ACKs are not backup/restore proof |
| "`WAIT` has zero latency impact." | It waits on network/replicas, impacting p99 |

## 23. Self-Check Questions and Design Scenarios

1. Can a Redis primary return `OK` for `SET` before replicas receive the change? Why?
2. Write the syntax of `WAIT` and explain the unit of `timeout`.
3. `WAIT 2 500` returns `1`: what does the application know for sure, and what does it not know?
4. Why must `WAIT` be called on the exact client connection that performed the write?
5. Are `redis-cli SET...` and `redis-cli WAIT...` in two separate processes a valid test for the first write's replication offset?
6. What does `timeout=0` mean in a blocking-capable `WAIT` context? What is the risk to Java connection pools?
7. Primary has 3 online replicas, yet `WAIT 2 100` returns 1. Is Redis broken?
8. Is a replica's replication offset ACK proof that data was fsynced to disk?
9. Distinguish `WAIT` and `WAITAOF` in scope, Redis version, and return value.
10. How does `min-replicas-to-write 1` differ from `WAIT 1 1000`?
11. `WAIT` returns 2, then primary and both replicas lose power before fsync. Can data be lost?
12. `WAIT` returns 1, then failover promotes a different lagging replica. What can happen?
13. After `WAIT 1`, the app reads from an arbitrary replica: is read-your-writes guaranteed?
14. Why is calling `WAIT` after `EXEC` on the same connection generally preferable to placing `WAIT` inside the transaction?
15. If one command in `EXEC` fails at runtime while `WAIT` returns 2, should you report the whole business transaction succeeded?
16. With a pipeline of 100 writes and one `WAIT`, what risks remain around per-command errors and connection drops?
17. A Redis Cluster has 3 primaries; does `WAIT` on primary A confirm writes on shards B and C?
18. Describe how a Cluster-aware Java client should wait for write ACKs on the right primary/connection.
19. In Spring Data Redis, why is a `RedisCallback` wrapping both write and `WAIT` easier to control than two separate calls?
20. If a connection drops after the primary runs `INCR` but before the `WAIT` reply arrives, how should the app classify the outcome and handle retries?
21. Propose an idempotency design so an order counter is never incremented twice when `WAIT` times out.
22. When should you use batch `WAIT` instead of per-command `WAIT`? How does risk change?
23. Which metrics reveal both `WAIT`-below-target rates and replication lag?
24. A payment API forbids data loss: why is `WAIT 2` insufficient to replace DB transactions/consensus?
25. What would you investigate if `WAIT` in production started returning 0 after a Java deployment?
26. Why can raising the target replica count increase tail latency when one replica lags?
27. How do you safely test `WAIT` replies when stopping one replica in a Docker lab?
28. Draft an API return-status table distinguishing **write applied with insufficient ACKs** from **write outcome unknown**.
29. How does AOF `appendfsync everysec` affect the meaning of replication ACKs during a power outage?
30. Propose alert thresholds and operational actions for insufficient ACKs without auto-retrying commands that have side effects.

**Key takeaway:** `WAIT numreplicas timeout` **neither writes nor rolls back**: it waits for **the specified number of replicas to acknowledge the replication offset covering prior writes on that same client connection**, returning the **actual ACK count**, which can be below target. An ACK **does not mean fsync, backup, or failover retention guarantees**. Distinguish `WAIT` from `WAITAOF`, replica-count write gates, and business transactions. In Java, use **the exact same connection/primary** for writes and `WAIT`, check every reply, handle timeouts/`UNKNOWN` outcomes and idempotency; in Redis Cluster, handle each shard separately. `WAIT` is a tool to improve replication confidence, **not a way to turn asynchronous Redis replication into consensus or exactly-once**.
