# Impact of Node Transitions on Active Connections and In-Flight Operations

> **Module:** DATA_CACHING · **Chapter:** Distributed Redis
>
> Redis often sits on high-traffic read/write paths. When a Redis primary fails, a replica is promoted, a hash slot migrates to another node, or an entire cluster undergoes a rolling upgrade, the impact extends beyond a topology diagram. **Open TCP connections, commands awaiting replies, pipelines, transactions, background jobs, and active user requests can all be affected.** This lesson distinguishes types of node transitions, describes possible outcomes per operation, and designs recovery around the core principle: reduce latency and origin load without sacrificing cache correctness, freshness, or capacity.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **primary–replica failover**, **hash slot resharding/migration**, **rolling restarts**, and **address/route changes**, and know when each forces clients to switch nodes.
2. Explain impacts on active connections, connection pools, topology caches, `MOVED`, `ASK`, `READONLY` errors, timeouts, and how Redis clients update routing.
3. Classify command outcomes on connection loss: **not sent**, **sent with unknown execution**, and **response received**; avoid treating "timeout" as "definitely not written."
4. Decide whether to retry `GET`, `SET`, `INCR`, `DEL`, Lua, `MULTI/EXEC`, pipelines, and lock/lease-based tasks.
5. Understand risks from replica lag, failover, cache data loss, missed Pub/Sub messages, Redis Streams consumers, and post-transition cache stampedes.
6. Design timeouts, backoff, retry budgets, topology refreshes, bounded concurrency, and DB fallbacks per freshness requirements.
7. Run fault-injection tests and measure availability, p95/p99, reconnects, redirects, ambiguous writes, origin QPS, and freshness violations.

## 2. What Situations Fall Under "Node Transitions"?

Systems typically encounter at least several related operational events:

| Scenario | What Actually Changes | Visible Impact |
| --- | --- | --- |
| **Redis Cluster primary failover** | A primary's replica is elected to take over that primary's hash slots | Connections to old primary break or are rejected; clients must learn the new slot owner |
| **Redis Sentinel failover** | A replica is promoted to primary for a primary–replica group without Redis Cluster slot routing | Clients must discover the new primary address via Sentinel/service discovery |
| **Cluster resharding** | Some hash slots migrate from primary A to primary B while the cluster keeps running | `MOVED`/`ASK`, occasionally `TRYAGAIN` for multi-key commands mid-migration |
| **Rolling restart/upgrade** | An instance stops and restarts after shifting traffic | Live connections close; pools must re-establish connections |
| **Network partition or DNS/service change** | Some nodes lose connectivity/change IPs, routes or discovery lag | Connect timeouts, read timeouts, stale topology, restricted write availability |
| **Planned operational switchover** | Intentional switchover ahead of maintenance | Disruption reduced if drained, yet an in-flight window still exists |

**Redis Cluster and Redis Sentinel are not the same topology.** Cluster partitions the keyspace into **16,384 hash slots**, spans multiple primaries, and coordinates slot transfers. Sentinel monitors one primary/replica group and helps clients discover the new primary, yet **does not shard keys by Cluster slots**. A client pointing to a static primary address without Sentinel discovery support will not find the new primary automatically.

### 2.1. Paths Before and After Failover

~~~mermaid
flowchart LR
    A["API Pod / Redis Client"] -->|"Old connection"| P["Primary A"]
    P -. "Async replication" .-> R["Replica B"]
    F["A fails / role switches"] -.-> P
    F -.-> R
    A -->|"Topology refresh / discovery"| R
    R -->|"New primary"| C["New commands for slot/group"]
~~~

After failover, clients may need to **open new connections**, re-authenticate, update routing/read preferences, and validate pooled connections. Never assume an existing TCP socket transparently forwards to the new primary address.

### 2.2. What Else Besides Redis Is Affected?

- APIs awaiting cache lookups or cache updates.
- Workers reloading values from the DB on cache misses.
- Background refresh/hot-key warm-up jobs.
- Multi-command pipelines, batch GET/SETs, or same-slot multi-key commands.
- Flows using `MULTI/EXEC`, Lua scripts, or Redis locks/leases.
- Pub/Sub or Redis Streams consumers, and tasks waiting on blocking commands.
- Caffeine L1 caches that may retain stale snapshots while Redis L2 transitions.

Crucially: **services using Redis purely to optimize reads** can safely skip a failed cache write, whereas **tasks using Redis for coordination or primary state** carry entirely different contracts. Never mix these two contracts when designing retries/fallbacks.

## 3. Timeline: How Changing Primaries Affects Requests

Suppose a cache runs on Redis Cluster: key `product-card:v3:tenant:42:id:982` sits in a slot owned by primary A, which has replica B.

~~~mermaid
sequenceDiagram
    participant U as HTTP Client
    participant S as App Redis Client
    participant A as Redis Primary A
    participant B as Redis Replica B
    participant C as Cluster Topology
    U->>S: GET product 982
    S->>A: GET key (over old connection)
    A--xS: Connection closed / timeout
    Note over A,B: A no longer serves as primary
    C->>B: Elect B as new primary (if eligible)
    S->>C: Refresh topology or follow redirect
    C-->>S: Current slot owner is B
    S->>B: GET key (retry within deadline)
    B-->>S: Value or nil / error
    S-->>U: Result per policy
~~~

This diagram illustrates **one possible scenario**, not a protocol guarantee that failover always completes instantaneously. Eligible replicas may be absent, the cluster may fail to cover the slot temporarily, or clients may hit deadlines before the new topology stabilizes.

### 3.1. Three Outcome Milestones for a Command

| Milestone | What the Client Actually Knows | What Must Not Be Inferred |
| --- | --- | --- |
| **Command not sent** because pool failed to supply a socket | Redis never received that attempt | That no other attempt ran elsewhere in the system |
| **Sent, no reply received** before socket broke/read timed out | Outcome is **unknown from the client's perspective** | Cannot claim Redis never executed or committed it to memory |
| **Received OK/value response** | Responding node executed/read per command semantics | Does not prove all replicas synced or state survives failover |

This is why seemingly harmless retries cause bugs: `GET` can usually be re-read, whereas sending `INCR` twice can increment twice; deducting quota or recording jobs can also duplicate without idempotency.

### 3.2. Receiving an ACK Does Not Mean Data Is Indestructible

Redis replication is normally **asynchronous** depending on topology/config. A primary can return OK for `SET` and crash before the newly promoted replica receives that update. The just-written key/value **may vanish** on the new primary. Mechanisms like `WAIT` can wait for replicas to acknowledge receiving prior writes per command contract, yet **do not turn Redis into a consensus database guaranteeing zero write loss**. If persistence is enabled, durability still depends on AOF/RDB and fsync policies per environment.

For **cache-aside**, losing some cache entries is usually handled by missing and reloading from the origin DB. For **idempotency tokens, distributed locks, job progress, or sourceless data**, carefully assess durability and consistency limits; store decisive state in a dedicated DB/queue instead of treating Redis cache as a source of truth.

## 4. Resharding Is Not Failover

When a cluster scales from three to four primaries, some slots may move from A to D. Node A is not necessarily unhealthy; slot ownership shifts **while the rest of the cluster keeps serving other keys**.

~~~text
Before:
    slot 6000 -> primary A

During migration:
    slot 6000 moving A to D
    keys may be transferring incrementally

After:
    slot 6000 -> primary D
~~~

A cluster-aware client computes the slot from the key and consults its **slot → node** map. That map may be briefly stale during resharding. Common routing responses:

| Response | Primary Meaning | Correct Action |
| --- | --- | --- |
| `MOVED` | Request must go to another node because the slot has a new owner | Client updates/refreshes topology and performs bounded command redirect |
| `ASK` | **Temporary** redirect during active slot migration | Send `ASKING` to target node per protocol ahead of command; do not treat as permanent map |
| `TRYAGAIN` | Transitional state makes operation temporarily unavailable, notably some multi-key cases | Backoff and retry within deadline; never loop forever |
| `CLUSTERDOWN` | Cluster cannot serve some or all keys per cluster config/state | Never treat as cache miss; handle unavailable/fallback |
| `READONLY` | Write sent to a replica/node no longer holding write role | Refresh routing and evaluate attempt outcome; never ignore error |

**Do not confuse:** Two keys on the **same primary** in two **different slots** still fail normal server-side multi-key `MGET` in Redis Cluster. During resharding, even same-slot multi-key commands may need retries as keys move. Use cluster-aware clients or split batches by slot; paths can change between preparation and dispatch.

## 5. Connection Lifecycle When Clients Switch Nodes

Redis clients hold more than a server address: TCP sockets, connection pools or multiplexed connections, TLS/auth state, slot–node maps, read preferences, timeouts, and potentially multiple pending commands on one socket.

### 5.1. When an Old Socket Closes

A connection may report:

- `ECONNRESET` / connection closed when a node stops or network drops.
- Connect timeout when client fails to establish TCP/TLS to the new node.
- Command/read timeout when the command was sent but no reply arrived within deadline.
- `READONLY` when writing to a node demoted to replica.
- `MOVED` when targeting the old slot owner after topology shifts.
- Auth/ACL or TLS handshake failure if the new node's config diverges.

**Socket errors never reveal whether the command ran.** Redis might have processed the command while the reply vanished in transit. Especially for writes, separate **uncertain outcomes** from **confirmed failures**.

### 5.2. Connection Pooling and Multiplexing

Some Redis drivers (such as Lettuce) use an async connection architecture that multiplexes many commands onto a single connection; applications may also configure pools depending on usage. Other drivers/options manage connections differently. Never assume **one request = one socket** or **pool size = max concurrent commands**.

When node A changes roles, old connections may no longer suit writes while the driver hasn't refreshed its map yet. Consequences:

1. Pending commands get errors/timeouts or finish before connection teardown.
2. New requests temporarily use stale topology and receive redirects.
3. Driver opens connections to the new primary, running TLS/auth/handshakes.
4. Burst concurrent retries can overwhelm connection pools, DNS resolvers, or the new Redis node.
5. During recovery, stale connections must not keep serving the wrong role just because TCP remains open.

Never fix this by creating a new Redis client/connection factory **per HTTP request**. Clients should follow application-managed lifecycles with proper topology refresh, timeouts, and shutdown.

### 5.3. Routing Metadata Is Not Instantly Fresh

~~~text
T0 Client maps slot 6000 -> A
T1 Cluster moves slot 6000 -> D
T2 Client sends GET to A
T3 A returns MOVED -> D
T4 Driver retries on D and refreshes cached topology
T5 Later requests go straight to D once map updates
~~~

T4 can fail if D's address is unreachable from the application network, D is mid-failover, or the request deadline expired. Verify **cluster-advertised addresses** and network/DNS/TLS reachability, especially across NAT/Kubernetes or multiple network zones.

### 5.4. Define a Request-Wide Deadline

Timeouts apply per command, yet a request may perform multiple attempts:

~~~text
API total deadline = 200 ms (example)
  Initial Redis GET  = 40 ms
  Topology refresh   = 20 ms
  Redis retry        = 40 ms
  DB fallback        = within remaining time, if permitted
~~~

If each step resets its own 200 ms timeout **from scratch**, an API can overrun its deadline many times over. Retries must draw from **one shared budget**, with bounded attempt counts, wait intervals, and load limits. Those millisecond numbers only illustrate design, not universal configs.

## 6. In-Flight Operations: What Happens to Each Command Type?

| Operation Type | On Broken Connection or Node Switch | How to Retry? |
| --- | --- | --- |
| `GET`/`MGET` | May return success, nil, redirect, error, or timeout | Re-reading is usually acceptable for caches; note snapshot/revision may have changed |
| `SET key value` | Unknown if write processed when ACK missing; later retry can regress data | Retry only with same key/value and suitable version/idempotency guards |
| `DEL key` | Repeating deletion normally shares the same final intent on an uncontested key | Mind races: a late DEL retry can delete a fresh value from another writer |
| `INCR`, `DECR` | May have incremented/decremented before ACK was lost | Never blindly retry; use request IDs/dedup or transactional origin updates |
| `LPUSH`/`RPUSH`/`XADD` | May have appended message before ACK was lost | Retries can duplicate entries without idempotency |
| Lua script | Atomic for **one execution on one Redis node** within valid scope | Not automatically exactly-once across reconnects; evaluate retry side effects |
| `MULTI/EXEC` | Connection drops before or after EXEC; commit status may be unknown | Do not retry entire transaction without safe idempotency/conditions |
| Multi-command pipeline | Some commands may finish, others not; replies can be lost | Never assume whole batch succeeded or failed as a unit |
| Blocking commands | Closed socket interrupts wait; timeout does not confirm source progress | Re-subscribe/re-read per consumer protocol; cannot resume "mid-command" |

**Re-reading** is usually safer to retry than **side effects**, yet a Redis `GET` driving business decisions must still satisfy freshness; reading from a Redis primary does not mean the cache matches the DB primary.

### 6.1. Why Can `SET` Still Be Harmful?

Suppose writer A wants to write cache rev 41, while writer B writes rev 42:

~~~text
t0 A: SET card rev41, times out — unknown if executed
t1 B: SET card rev42 -> OK
t2 A: retries SET card rev41 -> OK
t3 cache holds rev41 (regression)
~~~

Even though `SET` with the same value appears idempotent in isolation, **interleaved writers** make late retries break freshness. Embed source revisions in values and enforce versioned keys/compare-and-set/fencing where needed. `SET NX` is a "write only if absent" policy for a specific condition; it **does not solve** revision ordering or invalidation races.

### 6.2. Is `DEL` Idempotent?

On a static key, calling `DEL` twice yields the same end state (key absent). Yet in a live system:

~~~text
Writer A: DEL(key) executed, ACK lost
Writer B: SET(key, newValue)
Writer A: retries DEL(key)
=> B's newValue is deleted
~~~

For rebuildable cached data, this usually causes an **extra miss** rather than origin data loss, though it can trigger stampedes or break performance expectations. For locks/coordination, retrying `DEL` on the wrong owner is dangerous. Distinguish **idempotency without concurrent interference** from **safety under contention**.

### 6.3. Some Redis Operations Alter Expiration

`SET key value EX 60` sets TTL relative to **execution time**, so retrying the same payload can **extend TTL** unintentionally. Plain `SET` can strip existing TTLs unless preservation options are used. For freshness-sensitive values, compute TTL from source observation/revision or apply guards; never let retries extend stale windows indefinitely.

## 7. Safe Retries Start by Classifying Command Semantics

A sound retry design answers four questions:

1. **Can we tell whether the command ran?** If not, the state is an *ambiguous outcome*.
2. **Can the operation repeat without extra side effects?** Account for concurrent mutations.
3. **Where can current truth be verified?** Source-of-truth DB, revision tokens, request ID status, or fenced Redis keys?
4. **What are the retry limits?** Deadlines, max attempts, backoff, concurrency, and stop conditions.

| Category | Examples | Handling Approach |
| --- | --- | --- |
| Idempotent read per cache contract | `GET` a display value | Retry 1–few times on redirects within deadline; origin fallback when needed |
| Rebuildable cache write | `SET` derived DTO | May drop write on error; if retrying, guard revision/TTL against regression |
| Critical state mutation | Deduct quota, create idempotency marker | Use durable origin/transaction, request IDs, and dedup; never blindly retry |
| Owner-conditional deletion | Release distributed lock | Token-safe compare-delete, never bare `DEL` |
| Jobs with external side effects | Send email, charge card, transfer funds | Origin-side idempotency; never treat Redis ACK as exactly-once proof |

### 7.1. Backoff with Jitter

If 10,000 requests hit `MOVED`/connection reset and all retry instantaneously, the new primary can be overwhelmed. Apply exponential backoff **with jitter**, cap total duration, and separate recoverable errors from permanent config errors (bad ACL/TLS, unsupported commands).

~~~text
Example bounded policy:
  attempt 1: send to topology-known node
  if MOVED: refresh route, may retry immediately if deadline allows
  if timeout/connect failure:
       wait brief jittered interval, check deadline
       retry at most once more if operation is replay-safe
  if side-effect write outcome is unknown:
       do not auto-repeat; return unknown outcome or reconcile
~~~

There is no universal "retry count = 3" for every service; tune per recovery times, latency SLOs, and load capacity. Avoid stacking retries across layers (HTTP client, Redis driver, Spring Retry, service, gateway) without knowing **the multiplied total attempt count**.

## 8. Pipelines, Batches, and Multi-Key Commands During Node Transitions

Pipelining sends multiple commands **without waiting for each response before sending the next**. It does not turn commands into a transaction, guarantee all succeed, or force Redis Cluster to route an entire batch to one node.

### 8.1. Pipelines Can Partially Succeed

~~~text
Client sends over one connection:
    GET K1
    SET K2 rev41
    DEL K3
    INCR counter

Connection resets before client reads all responses.

Client cannot infer from the socket error alone:
    "0/4 commands ran" or "4/4 commands ran".
~~~

Pipelined commands follow sending order on **that connection**, yet the client cannot know precisely how far Redis executed when the connection broke. In particular, retrying the **entire pipeline** can double-count `INCR` or overwrite a newer snapshot with an old `SET`. Track outcomes per command where responses exist and reconcile ambiguous ones.

### 8.2. Redis Cluster Must Route to the Right Slots

~~~text
GET product:982  -> slot S1 -> primary A
GET product:983  -> slot S2 -> primary B
GET product:984  -> slot S3 -> primary A
~~~

Some cluster-aware clients support multi-node pipelining/scatter–gather via driver-specific logic. Never assume `RedisTemplate.executePipelined` works across arbitrary keys, Redis Cluster drivers, and versions. Verify your library's behavior, especially when nodes switch roles **between sending commands and collecting replies**.

For standard server-side `MGET` in Redis Cluster, keys must share a hash slot; two keys on the same physical node in different slots **do not qualify** for a single multi-key `MGET`. During migration, even a same-slot `MGET` can be disrupted if keys sit on both sides; drivers need bounded retries/`TRYAGAIN` handling.

### 8.3. Merging Batch Results When One Node Fails

A request reads 120 product IDs; 80 keys reside on healthy slots, 40 keys belong to a failing-over primary. Model outcomes **per key**:

~~~text
CacheResult =
    Hit(value, revision)
  | Miss
  | Error(reason, mayHaveExecuted)

Miss   -> May query origin in batch.
Error  -> Unknown if key exists; fall back or return Unavailable.
~~~

For cache reads, driver errors do not mean keys are absent; **never record NotFound** for the 40 keys just because Redis timed out. If the API requires an all-or-nothing result, fail the batch or fall back for unverified keys within budget. If partial results are allowed, preserve input order, mark unverified items unavailable, and never fabricate outcomes.

## 9. MULTI/EXEC and Lua: Atomic Once Is Not Exactly-Once Across Failover

Redis `MULTI/EXEC` runs transactions per Redis semantics on the serving node, yet connections can drop before/after `EXEC`. Without a reply, whether the transaction executed is **unknown**.

~~~text
Client: MULTI
Client: SET k1 ...
Client: INCR k2
Client: EXEC
[connection drops before receiving EXEC reply]

Two possibilities:
  A. EXEC was never processed.
  B. EXEC was processed, response lost.
~~~

Retrying the whole block without idempotency can execute `INCR` twice. In Redis Cluster, multi-key operations must also satisfy slot/topology rules; never treat transactions as a workaround for `CROSSSLOT`.

### 9.1. Lua Scripts Are Atomic, Not Replay-Proof

A Redis script can atomically check conditions and mutate multiple valid same-slot keys. However, if the script ran and its reply was lost, a client retry **runs the script again** unless guarded by a request ID/fence.

~~~lua
-- Token-safe example: delete lock only if still owned by caller.
-- KEYS[1] = lock key; ARGV[1] = unique lock token.
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

Here, the caller must generate a **unique token per acquisition**. The script prevents deleting a new owner's lock if its own lease expired. Yet the script **does not make external business actions atomic**, does not prevent lock loss on failover, and does not replace fencing tokens when protecting origin stores.

### 9.2. Difference Between Lock Tokens and Fencing Tokens

A random token lets an owner safely release its own lock. A **fencing token** is a monotonically increasing sequence number checked by the **target resource** to reject stale workers:

~~~text
Worker A acquires lease with fence 41; pauses.
A's lease expires.
Worker B acquires lease with fence 42; writes data.
Worker A wakes up, sends update with fence 41.
Origin rejects because 41 < last accepted fence (42).
~~~

If tokens reside only in Redis and Redis failover loses state or ordering, monotonicity is not guaranteed. For critical work (DB writes, files, payments), fencing must be checked and persisted with adequate consistency **at the protected resource**, not just in cache. A Redis lock alone never guarantees exactly-once execution.

## 10. How Are Background or Blocking Tasks Affected?

"The app isn't receiving HTTP requests" does not mean Redis work isn't running. Node transitions also impact consumers, schedulers, and housekeeping:

| Task | What Can Happen | Recovery Strategy |
| --- | --- | --- |
| **Pub/Sub subscriber** | Subscription socket drops; messages published during gap are lost | Re-subscribe and use reconciliation/snapshots; never rely solely on Pub/Sub for mandatory invalidation |
| **Redis Streams consumer group** | Disconnect mid `XREADGROUP`/`XACK`; some messages processed but unacked | Reconnect, inspect pending entries, claim/recover per policy; idempotent handlers |
| **`BLPOP` / `BRPOP`** | Blocking wait interrupted or command succeeded server-side with lost reply | Account for possibility item was popped; do not assume "definitely not popped" |
| **`XREAD BLOCK`** | Blocking socket read interrupted | Resume reading from valid stream ID/checkpoint |
| **Cache refresh worker** | Read/write commands time out; old refresh may finish late | Keep revisions, hard expiry, cap concurrent loads, block regression |
| **TTL cleanup/eviction monitor** | Expired/evicted counts shift across nodes; counters may reset per instance | Collect per node and handle counter resets in rates |
| **Distributed lock holder** | Worker keeps running while lock expires/is lost on failover | Token-safe release, origin fencing, stop/check lease as needed |
| **Batch importer** | Some keys SET, others not | Checkpoints, idempotent replay, do not assume whole batch atomic |

### 10.1. Pub/Sub Cannot Replay Missed Messages

If a Pub/Sub channel announces "invalidate Caffeine key K," a pod offline for 3 seconds can miss the event. Upon reconnecting, it may still serve L1 rev 41 even though Redis/DB hold rev 42. **Never treat re-subscribing as recovering missed invalidations.**

Appropriate safeguards include hard TTLs, revision/epoch feeds, periodic reconciliation, or durable event logs (e.g., outbox + checkpointed consumers). Each choice must explicitly state allowed convergence delay and behavior when events drop.

### 10.2. Streams Have Pending State, Not Exactly-Once

With Redis Streams consumer groups, delivered-but-unacked (`XACK`) messages stay in the pending entries list (PEL) if state persists per configuration and failover. Recovering consumers can inspect/claim pending messages; yet redelivery can still occur, and Redis state faces write-loss risk depending on replication/persistence.

Therefore, handlers must be **idempotent by event/job ID**, persist checkpoints/business decisions durably, and implement retry/backoff plus dead-letter/quarantine policies for poison payloads. Never treat "I ACKed Redis" as absolute proof that downstream DB or external side effects committed.

### 10.3. Background Batch Pipelines Must Not Retry Blindly in Full

A warm-up job pipelines 500 `SET`s. If the socket resets after 300 may have run, retrying all 500 **may be acceptable for derivable caches** if payloads carry matching revisions and proper TTLs, yet can still regress state if another writer updated keys meanwhile. If Redis acts as a job/queue store, replaying the whole batch is far riskier.

Better: write values with revisions, keep chunks modest, track per-key outcomes when possible, use compare/version guards, and drop optimization-only writes when safety cannot be verified. Track unverified warm-up keys rather than assuming a pipeline error means zero keys were written.

## 11. Implications for Caffeine L1, Redis L2, and Origin DB

In DATA_CACHING, Redis is usually the **shared L2**, while Caffeine holds **per-JVM L1**. Switching Redis primaries exposes at least four states:

~~~mermaid
flowchart TD
    R["HTTP request"] --> A["Caffeine L1"]
    A -->|"Hit"| OK["Return if freshness policy allows"]
    A -->|"Miss or stale"| B["Redis Cluster L2"]
    B -->|"Hit"| C["Validate schema / tenant / revision"]
    C --> OK
    B -->|"Nil"| D["Origin DB/API"]
    B -->|"Timeout / unresolved redirect"| F{"Fallback allowed?"}
    F -->|"Within budget"| D
    F -->|"No"| U["Unavailable or bounded stale"]
    D --> E["Guarded cache fill; return origin snapshot"]
    E --> OK
~~~

### 11.1. Cache Miss, Cache Error, and Negative Result Are Three Distinct States

| State | Meaning | Safe to Return 404? |
| --- | --- | --- |
| **Redis nil** | Redis lacked the key at read time | **Not yet.** Must verify origin to conclude NotFound |
| **Redis timeout/connection reset** | Client does not know key status | **No.** Fall back to origin or error per policy |
| **DB primary confirms NotFound** | Authoritative source confirms record absent per contract | May return NotFound/write negative cache if auth and TTL permit |
| **Redis returns Found rev 41** | Redis holds a snapshot | Return only if revision/scope/TTL valid; never assume latest |
| **Replica behind rev 42** | Read path may see rev 41 while DB committed | Never use stale result as strong proof of current state |

If Redis failover loses an entry, Redis `GET` returns nil and triggers an origin read. That is normally **losing an optimization copy**, not origin data. Yet if thousands of keys vanish at once, the DB can face a miss burst causing a cache stampede. Never measure Redis availability alone while ignoring **origin load after Redis recovers**.

### 11.2. L1 Can Mask Redis Outages, Yet Still Serve Stale Data

Pod A holds Caffeine `ProductCard revision=41`; DB committed revision 42; Redis L2 is unreachable during a 10-second failover. On L1 hit at pod A:

- For display pages tolerating staleness up to a hard age, serving snapshot 41 may be allowed **within budget**.
- For read-your-writes requiring at least rev 42, **never** serve rev 41 just because Redis timed out.
- For revoked permissions or payment steps, use an authoritative path or **fail closed**.
- Without a revision feed or trusted time source, Caffeine's remaining TTL cannot prove strong consistency.

A new Redis L2 after failover does not invalidate Caffeine L1 on other pods. Pub/Sub invalidations can drop during reconnects; hard TTLs, versions/epochs, or replayable/reconciled events are necessary supplements.

### 11.3. Stale Repopulation After Node Transition

~~~text
T0: Reader A L2 miss, DB replica returns rev 41.
T1: Writer B DB primary commits rev 42.
T2: Invalidation event clears Redis L2 and Caffeine L1.
T3: Redis primary fails over, Reader A's client reconnects.
T4: Reader A retries SET cache rev 41 onto new primary.
T5: Reader C GET -> rev 41.
~~~

**Stale data is re-inserted after invalidation** even though the final retry succeeded. Embed source revisions in values, maintain trusted current revisions/fences, use versioned keys, or bound staleness. If doing Redis atomic compare against current cached values, note a preceding `DEL` may have erased the very revision you intended to compare against.

### 11.4. TTL Is Not a Guarantee That an Entry Survives

Failover, capacity eviction, non-persistent restarts, or hash slot shifts can make keys miss **before TTL**. TTL is how long a cache entry is *allowed to live* in one cache state, not a retention guarantee. During post-failover cache fills, watch source QPS, not just `expired_keys`; `evicted_keys` and cold misses matter equally.

## 12. Durability, Replication, and Limits of the New Primary

Separate four things:

1. **Command processed by old primary:** state updated in that primary's memory at that instant.
2. **Replica received update:** subject to replication propagation/application lag.
3. **Update persisted on disk:** depends on AOF/RDB and the node's fsync policy.
4. **Application received ACK:** a network event, not equivalent to the three guarantees above in all cases.

### 12.1. Primary ACK Followed by Failover Can Still Drop Writes

~~~mermaid
sequenceDiagram
    participant App as Client
    participant A as Primary A
    participant B as Replica B
    App->>A: SET cache:K rev42
    A-->>App: OK
    Note over A,B: Async replication has not reached B
    A--xB: A fails
    Note over B: B is promoted
    App->>B: GET cache:K
    B-->>App: nil or stale rev
~~~

For cache data backed by a DB source, this usually causes a miss and origin load. For critical state, it can lose track of a newly ACKed operation. Evaluate persistence and topology per SLA, and **never turn on AOF alone and claim writes have consensus across nodes**.

### 12.2. WAIT, Durability, and Architectural Decisions

`WAIT` lets clients await replication acknowledgment for prior writes on the connection up to a requested replica count/timeout. `WAIT` raises the odds replicas saw a write before failover at the cost of latency, yet **is not a consensus commit protocol guaranteeing zero write loss**. Depending on Redis version/config, extra persistence options exist, yet their exact semantics and limits must be verified before trusting them with business state.

If state must be durable, ask: does it actually belong in the **origin DB**? A Redis cache can be wiped and rebuilt cleanly, whereas an `idempotencyKey` preventing double charges, payment status, or source checkpoints needs stricter durability/transactions.

### 12.3. Split-Brain and Network Partitions Make Not Every Node Validly Writable

During a network partition, a client may still hold an open TCP socket to the old primary while the cluster elects a new primary. Redis Cluster has quorum/cluster-state rules so minority-side primaries stop accepting writes under specific conditions; **never assume every open TCP socket is a valid write endpoint**. Errors, brief outages, or ACKed writes discarded upon cluster reconciliation can occur.

Applications must never "just `SET` to whichever node responds to ping" when the cluster hasn't settled slot ownership. Clients must respect cluster routing/read-only status; high-consistency operations must target an authoritative source.

## 13. Fallback Rules and Origin Load Shedding During Redis Transitions

A Redis primary outage can fail **thousands of cache lookups** simultaneously. If every request immediately falls back to the DB primary, a Redis outage turns into a DB outage.

### 13.1. Read Paths Have Different Contracts

| API / Task | On Redis Error | Must Never Do |
| --- | --- | --- |
| Display ProductCard | Serve valid Caffeine, bounded origin fallback, or return unavailable | Serve Caffeine stale past budget silently |
| Partial-tolerant search/suggestions | Return available items and flag unverified ones, if API permits | Turn timeouts into NotFound for all items |
| GET right after user's CREATE | Bypass negative cache, read primary or require minimum revision | Return stale 404 despite origin commit |
| Revoked access permissions | Verify origin/strong guard or fail closed | Allow access from stale cached permissions |
| Inventory check / order checkout | Origin transaction/conditional update | Decide from unverified cache snapshots |
| Cache SET after DB read | Skip cache write and return origin result if DB is right | Retry cache writes endlessly, timing out responses |
| Distributed lock/queue state | Follow recovery protocol with idempotency/fencing | Treat as "cache miss and proceed" like display data |

### 13.2. Required Load Limiters

~~~text
max API batch size
max Redis retries/request
Redis connect/command timeout
overall request deadline
max DB fallback concurrent loads/pod
max source QPS across pods (if needed)
cache fill concurrency budget
per-key single-flight in L1
backoff + jitter for recovery
load shedding when origin capacity is exhausted
~~~

**Local single-flight** (e.g., Caffeine `Cache.get(key, loader)`) coalesces misses for the same key within one JVM. It does not coalesce loaders across 30 cold-starting pods. Distributed coordination can help genuinely hot keys, but only after measuring duplicate loads and understanding lease/failover risks.

### 13.3. Decision Flow for a Cache GET

~~~mermaid
flowchart TD
    A["GET cache key"] --> B{"Redis result?"}
    B -->|"Hit"| C["Check scope, schema, revision, TTL"]
    C -->|"Valid"| D["Return value"]
    C -->|"Stale/invalid"| F["Origin read per policy"]
    B -->|"Nil"| F
    B -->|"Transient redirect"| G["Cluster client refreshes and bounded retries"]
    G -->|"Success"| C
    G -->|"Deadline/error"| H{"Fallback budget & freshness?"}
    B -->|"Connection/timeout"| H
    H -->|"Allowed"| F
    H -->|"Not allowed"| U["Unavailable or fail closed"]
    F -->|"Found"| I["Return origin value, guarded cache fill"]
    F -->|"Authoritative NotFound"| J["NotFound, negative TTL if allowed"]
    F -->|"Error"| U
~~~

This diagram is for **cache reads**. Never copy this exact retry/fallback flow for counters, distributed locks, job acknowledgments, or side-effecting Redis writes.

## 14. Java/Spring Data Redis Example: Proper Error Classification

In Spring Data Redis, infrastructure failures typically map to Spring Data exceptions; therefore `null` from a successful GET **differs completely** from connection/timeout exceptions. The pattern below separates those states so downstream code can decide fallbacks without writing bogus negative caches.

### 14.1. Three-State Cache Result Type

~~~java
// L2ReadResult.java - Java 17, placed in its own file.
public sealed interface L2ReadResult
        permits L2ReadResult.Hit,
                L2ReadResult.Miss,
                L2ReadResult.Unavailable {

    record Hit(String payload) implements L2ReadResult {}
    record Miss() implements L2ReadResult {}
    record Unavailable(String errorType) implements L2ReadResult {}
}
~~~

### 14.2. A StringRedisTemplate Adapter That Does Not Hide Errors

~~~java
// RedisL2Reader.java
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisL2Reader {
    private final StringRedisTemplate redis;

    public RedisL2Reader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public L2ReadResult read(String redisKey) {
        try {
            String payload = redis.opsForValue().get(redisKey);
            return payload == null
                    ? new L2ReadResult.Miss()
                    : new L2ReadResult.Hit(payload);
        } catch (DataAccessException error) {
            // Never equate exceptions with Redis nil / NotFound.
            return new L2ReadResult.Unavailable(
                    error.getClass().getSimpleName());
        }
    }
}
~~~

`StringRedisTemplate` uses string serialization; if production caches store JSON/Protobuf/binary, use a matching codec and verify schema, tenant/scope, and revision before accepting hits. `DataAccessException` here is an example category; applications should distinguish connection failures, command timeouts, exhausted redirects, serialization errors, and config errors per library contract. Never catch `Throwable`/every `Exception` and "return Miss."

**Important:** This adapter only demonstrates `GET`; it does not implement topology refresh or retries itself. A Cluster-aware Redis connection factory/client must handle slot routing, connection lifecycle, and `MOVED`/`ASK`. Spring Data Redis does not decide on your behalf whether stale values may be returned.

### 14.3. L1 → L2 → Primary Read Service with Origin Budget

~~~java
// ProductKey.java
public record ProductKey(long tenantId, long productId) {}

// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        long dataRevision,
        String title
) {}

// ProductSource.java
import java.util.Optional;
public interface ProductSource {
    // empty only when primary confirms NotFound.
    Optional<ProductCard> findFromPrimary(ProductKey key);
}

// CardCodec.java
public interface CardCodec {
    ProductCard decode(String payload);
}
~~~

~~~java
// ResilientCardReader.java - simplified to illustrate cache read.
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.Semaphore;

public final class ResilientCardReader {
    private final RedisL2Reader l2;
    private final ProductSource primary;
    private final CardCodec codec;
    private final Cache<ProductKey, ProductCard> l1 =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofSeconds(20))
                    .build();
    private final Semaphore sourceBudget = new Semaphore(24);

    public ResilientCardReader(
            RedisL2Reader l2, ProductSource primary, CardCodec codec) {
        this.l2 = l2;
        this.primary = primary;
        this.codec = codec;
    }

    public Optional<ProductCard> read(ProductKey key) {
        if (key.tenantId() <= 0 || key.productId() <= 0) {
            throw new IllegalArgumentException("Invalid ID");
        }
        // AUTH and freshness contract must be enforced at the boundary.
        ProductCard local = l1.getIfPresent(key);
        if (local != null) return Optional.of(local);

        String redisKey = "card:v3:tenant:" + key.tenantId()
                + ":id:" + key.productId();
        L2ReadResult outcome = l2.read(redisKey);
        if (outcome instanceof L2ReadResult.Hit hit) {
            try {
                ProductCard card = codec.decode(hit.payload());
                if (matches(key, card)) {
                    l1.put(key, card);
                    return Optional.of(card);
                }
            } catch (RuntimeException invalidPayload) {
                // Policy: flag corrupt cache, never return wrong value.
                // Never turn decode failures into "DB NotFound".
            }
        }

        // Redis Miss, Unavailable, or invalid payload: go to origin
        // while protecting DB from a fallback storm.
        if (!sourceBudget.tryAcquire()) {
            throw new IllegalStateException("Source budget exhausted");
        }
        try {
            Optional<ProductCard> found = primary.findFromPrimary(key);
            found.ifPresent(card -> {
                if (!matches(key, card)) {
                    throw new IllegalStateException("Source scope mismatch");
                }
                l1.put(key, card);
            });
            return found;
        } finally {
            sourceBudget.release();
        }
    }

    private static boolean matches(ProductKey key, ProductCard card) {
        return card.tenantId() == key.tenantId()
                && card.productId() == key.productId();
    }
}
~~~

This is an **illustrative eventual-consistency read path**, not production-ready code. It deliberately **does not return 404 on Redis timeout**; only `Optional.empty()` from `primary.findFromPrimary` signifies origin-confirmed NotFound. Elements required in a real system:

- Authentication/authorization on every request, including Caffeine hits; key by locale/projection/visibility if values depend on them.
- Revision/hard age guards on L1 and L2. In the example, a 20-second TTL **does not prove** DB updates appear immediately after commit.
- Guarded Redis write-back/cache-fill `SET EX`, timeouts, and skip-on-error write policy; the example only populates Caffeine L1 from origin to avoid demonstrating unsafe write retries.
- Timeouts on Redis clients, DB queries, and HTTP APIs, request-wide deadlines, metrics, bounded loader queues, and multi-pod coordination of source budgets.
- Never swallow decode errors silently: emit sampled metrics/traces and handle corrupt entries; code here merely skips untrusted values to re-read origin.
- Fail-closed policies on sensitive business paths. Never let `sourceBudget.tryAcquire` emit generic 500s in production; map to meaningful errors (e.g., 503/overload) per API contract.

### 14.4. Never Write Reconnect Loops Inside Controllers

If a controller creates a new Redis client, retries infinitely, and closes it per request, both performance and stability collapse. Use a lifecycle-managed `LettuceConnectionFactory`/Redis client with appropriate pooling/multiplexing and **cluster awareness**. Service-level business retries belong only on replay-safe commands with remaining deadline.

## 15. Configuring Redis Client Routing/Topology

For Redis Cluster, clients need **seed nodes**, slot map discovery, primary routing, and topology refresh when slots/roles change. For Sentinel, clients need **Sentinel discovery** for the group's primary. Supplying only one fixed primary hostname makes failover ineffective.

### 15.1. Lettuce Cluster Topology Refresh Example

The code below illustrates common Lettuce configuration APIs; match against your actual Lettuce/Spring Data Redis version and topology, never using fake seed addresses in production.

~~~java
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import java.time.Duration;

RedisClusterClient client =
        RedisClusterClient.create("redis://redis-seed.example:6379");

ClusterTopologyRefreshOptions refresh =
        ClusterTopologyRefreshOptions.builder()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .enableAllAdaptiveRefreshTriggers()
                .build();

client.setOptions(ClusterClientOptions.builder()
        .topologyRefreshOptions(refresh)
        .autoReconnect(true)
        .build());

// Create and share connections per application lifecycle;
// close connections/client on service shutdown.
~~~

Periodic refresh re-checks mappings on a timer; adaptive triggers refresh upon slot moves/redirects or specific events. **No configuration guarantees zero request errors during a failover window.** Options like reconnect, offline queuing, max redirects, command timeouts, and read preferences vary by client/version; test before enabling for side-effecting commands.

### 15.2. Configuration Variables to Verify

| Group | Decisions to Verify |
| --- | --- |
| Discovery | Seed nodes/Cluster topology or Sentinel addresses and master name are accurate |
| Network | Cluster-advertised IPs/DNS are reachable; TLS, auth/ACL consistent across nodes |
| Commands | Connect timeout, command timeout, max attempts, redirect budget |
| Connections | Multiplex vs. pool, max in-flight/queue, idle/health settings |
| Topology | Periodic/adaptive refresh, `MOVED`/`ASK`/failover handling |
| Pending work | Offline queue, auto-reconnect, whether timed-out commands may replay |
| Reads | Primary/replica read preference, replication lag, consistency requirement |
| Origin fallback | DB concurrency limits, circuit breakers, cache warming rates |
| Observability | Per-node connect failures, redirects, queue depth, timed-out/canceled commands |

**Note:** A driver automatically replaying commands on reconnect can interact with service-level retries. Understand your driver version's command replay policy; counting retries only in app code does not tell you how many times Redis actually received commands.

## 16. Operational Procedure for Planned Node Transitions

A maintenance switchover should never start with "restart Redis and see if the app recovers." Plan for client state, backend origin data, and background jobs.

### 16.1. Before the Change

1. **Verify topology:** Redis Cluster or Sentinel? Which primary/replica owns which data/slots? Are replicas caught up? What addresses do nodes advertise to clients?
2. **Assess business impact:** which routes only optimize reads vs. use Redis locks/queues/primary state? Which operations must not blindly retry?
3. **Capture baselines:** Redis command latency, connect errors, cache hit/miss, origin QPS, API p99, queue depth, and event/consumer lag.
4. **Verify discovery and ACL/TLS:** applications can connect to the promotion candidate; no hardcoded legacy hostname acting as a single point of failure.
5. **Throttle heavy background work:** if suitable, defer huge warm-ups, cache prefills, or concurrent resharding during mass deploys or large batch jobs.
6. **Check replica lag/persistence:** understand risks to writes near role transitions and reconciliation steps.
7. **Prepare rollback/escalation:** who monitors, stop conditions, traffic recovery or feature degradation options, and remaining origin headroom.

Under Kubernetes, never equate a Redis pod showing `readiness=true` with the cluster having converged slot maps or all application clients having refreshed topology. Probes can reflect real readiness, provided they match role/cluster state without exposing admin info.

### 16.2. During the Change

~~~text
Execute planned switchover/reshard via admin tooling/procedure
    |
    +--> Monitor role/slot/replication state
    |
    +--> Monitor client reconnects, MOVED/ASK, timeouts, retry budgets
    |
    +--> Monitor API p99/errors and DB fallback QPS
    |
    +--> If origin overloads: shed load / throttle warm-up / fail closed
    |
    +--> Never auto-retry ambiguous side-effect operations
~~~

Perform Redis administrative actions (promote, failover, cluster reshard, shutdown) only via authorized personnel/automation inside controlled windows. This lesson describes **behaviors to design for**, not production commands to run blindly without topology checks.

### 16.3. After the Cluster Stabilizes

1. Verify clients route directly to the new primary; `MOVED`/`ASK` and connect failures return to baseline.
2. Measure **cache hit rates, DB QPS, API p99**, not just `PING` responses.
3. For derivable caches, run bounded warm-ups if miss bursts stay elevated.
4. Check source revisions and Caffeine L1 across multiple pods to confirm invalidations/epochs converged.
5. Inspect consumer backlogs/PELs, duplicate job processing, outbox delivery, missed Pub/Sub events, and previously blocked tasks.
6. Reconcile writes with **unknown outcomes** using request IDs/origin state instead of late blind retries.
7. Record disruption duration, attempt counts, lost cache data, origin overload, and action items.

### 16.4. Per-Node Maintenance Differs from Emergency Failover

During planned transitions, you can **drain traffic** or pause non-critical jobs before touching nodes, check replica catch-up, and watch role transitions before closing sockets. On sudden node failures, preparation is impossible; the system relies entirely on pre-tested timeouts, topology refresh, retry policies, and fallbacks.

## 17. Observability: Measure Both Redis and Application Behavior

A dashboard saying "Redis cluster up = 1" is insufficient. During failover, Redis may look healthy before applications refresh routing or before the DB recovers from a miss storm.

| Group | Metrics/Signals | Interpretation |
| --- | --- | --- |
| **Topology** | Role changes, slot ownership shifts, failover attempts/completions, replica lag | Which node switched roles, has data caught up? |
| **Client connections** | Active connections, connect failures, reconnect counts, auth/TLS errors | Did pools/drivers restore links to new nodes? |
| **Routing** | `MOVED`, `ASK`, `TRYAGAIN`, `CLUSTERDOWN`, topology refreshes | Are clients using stale routes or is cluster migrating? |
| **Pending commands** | In-flight/queued commands, command timeouts, canceled/unknown outcomes | Are commands sent with unknown results? |
| **Latency** | Redis GET/SET p95/p99, API p95/p99, DB fallback latency | Where is post-transition latency coming from? |
| **Cache** | L1/L2 hit ratios, miss bursts, expirations, evictions, live entries | Did cold starts/cache loss shrink the working set? |
| **Origin** | DB QPS, pool saturation, CPU, source timeouts, concurrent loaders | Are fallbacks triggering cascading overload? |
| **Freshness** | Source revision gap, commit-to-visible, invalidation lag | Are L1/L2 returning stale data after commits? |
| **Background jobs** | Pub/Sub reconnects, Streams PEL, unacked events, outbox lag, duplicate processing | Were events/jobs dropped or replayed? |
| **Durability** | Replication offset/lag, persistence errors, write reconciliation | Did ACKed writes survive on the new primary? |

### 17.1. Use Properly Scoped Diagnostic Commands

Useful observation commands in **authorized** environments:

~~~redis
INFO replication
INFO stats
INFO memory
INFO commandstats
ROLE
CLUSTER INFO
CLUSTER SLOTS
~~~

`CLUSTER INFO`/`CLUSTER SLOTS` apply to Redis Cluster; Sentinel uses its own discovery/management commands. In Cluster, to see full status, query relevant nodes and aggregate by topology; `INFO stats` on one node **does not represent the entire cluster**. Command availability/output depend on version and ACLs, so never treat sample outputs as fixed schemas across all Redis builds.

### 17.2. Separate Four Timestamps

~~~text
T0: primary node A fails
T1: cluster elects/recognizes new primary
T2: app clients refresh routes and reconnect
T3: API p99, Redis hit rate, and DB QPS stabilize
~~~

**Redis-layer failover time** (T1−T0) can be significantly shorter than **application recovery time** (T3−T0). Measuring only cluster health misses reconnect storms, stale topology caches, and warm-up load spikes.

### 17.3. Never Use Raw Keys/User IDs as Metric Labels

Millions of Redis keys, product IDs, tenant IDs, or sensitive tokens explode time-series cardinality and leak data. Use bounded labels: `cache_name`, `operation=GET/SET`, `result=hit/miss/error`, `error_class`, `cluster_role`, `layer=L1/L2`, size buckets. Investigate specific keys via sampled, anonymized, access-controlled traces.

### 17.4. SLOs Must Include Fallback Consequences

Example test targets:

~~~text
Redis recovery: topology stabilizes within defined operational bounds.
API: p99/timeouts/error budgets remain within SLO or clean degraded mode.
DB: QPS and connection pools stay within safe limits.
Freshness: stale reads/read-your-writes violations stay within budget.
Jobs: duplicate side effects do not violate idempotency rules.
~~~

Targets need concrete numbers from your system—there is no universal "2-second rule" for all clusters/SLAs. Failover may cause valid API cache misses while still demanding **correctness**. Never trade transactional safety to avoid a few brief 503s.

## 18. Controlled Testing Under Node Changes and Busy Connections

**Never test only on single-node standalone Redis.** It cannot simulate Redis Cluster slot routing, replica promotion, `MOVED`/`ASK`, or Redis Sentinel discovery. Use integration environments matching target topology, synthetic data, and controlled fault injection. All node transitions must run outside production unless specifically approved.

### 18.1. Behavioral Test Matrix

| Test | How to Induce | Expectation to Prove |
| --- | --- | --- |
| **GET not sent** | Cut link before client writes socket | Fails fast within deadline; falls back safely, no fake 404 |
| **GET sent, response lost** | Drop responses via test proxy | Bounded retry, no hanging requests or infinite loops |
| **SET executed, ACK lost** | Drop response after server writes | Classify unknown outcome; retries never regress revisions |
| **INCR ambiguous outcome** | Cut network right after command may have run | No double increment from blind replay; idempotency/reconciliation works |
| **DEL races with new SET** | Barrier before DEL retry | Does not accidentally delete newer value against protocol |
| **Primary failover** | Isolate primary A, let eligible replica promote | Client finds new owner, stops writing to A |
| **Replica misses write** | Delay replication before failing A | Measure ACKed key absent on B; DB origin stays accurate |
| **Sentinel discovery** | Switch over primary–replica group | Client discovers new primary; never stuck on old hostname |
| **MOVED** | Transfer slot ownership to another node | Driver updates slot map, retries cleanly within budget |
| **ASK during migration** | Move subset of keys in migrating slot | Driver uses temp redirect/`ASKING` per protocol |
| **TRYAGAIN on multi-key** | Migrate during same-slot `MGET` | Never treated as NotFound; backoff/deadline honored |
| **Cluster loses slot coverage** | Kill primary and eligible replicas | `CLUSTERDOWN`/timeout reported unavailable, no silent success |
| **Pool full on reconnect** | Burst requests waiting for new connections | Bounded queue/backpressure; API never holds threads forever |
| **Bad DNS/announced address** | New node advertises unreachable endpoint | Config error detected, never retries endlessly |
| **Mismatched TLS/ACL** | New node rejects current credentials/config | Classified as permanent config error, clear alert |
| **Partial pipeline** | Send GET/SET/INCR then cut socket mid-replies | Never assume all-or-nothing; side effects reconciled |
| **MULTI/EXEC reply lost** | Drop connection right after sending EXEC | Non-idempotent transaction not blindly re-run |
| **Contended Lua lock release** | A's lease expires, B holds lock, A releases | Token-safe script does not delete B's lock |
| **Pub/Sub subscriber offline** | Stop listener while publisher emits invalidation | Missed event detected; TTL/revision/replay recovers |
| **Streams processed, ACK lost** | Consumer commits DB, drops socket before XACK | Message reprocessed without duplicating side effects |
| **Mass Redis cache miss** | Wipe test L2 cache, restart node | Single-flight/origin bulkheads keep DB QPS safe |
| **Stale Caffeine L1** | DB rev 42, pod A L1 rev 41, Redis failover | Freshness policy enforced; never returns contract-breaking value |
| **Negative cache after CREATE** | Cache Missing in L1, create entity in DB | Read-your-writes stops returning stale Missing |
| **Late cache fill** | Reader holds rev 41; writer COMMITS 42/invalidates; reader SETS 41 | Fence/version/hard-stale policy behaves properly |
| **Multi-node rolling restart** | Controlled sequential restarts | Error counts, reconnects, Redis/DB peaks remain in budget |

### 18.2. Reproducing Ambiguous Writes with Proxies or Test Doubles

You cannot conclude a write definitely didn't run merely from a client exception. Tests need both schedules:

~~~text
Schedule 1: failure before command reaches Redis
    Client SET K -> proxy drops command -> error
    Verify retry logic is acceptable if write is replay-safe.

Schedule 2: Redis executed, proxy drops response
    Client SET K revision 41 -> Redis executes
    Proxy holds response, client times out
    Another writer SET K revision 42
    Client retries revision 41
    Verify code DOES NOT regress cache against contract.
~~~

If network-level control is unavailable, use test doubles modeling **unknown** states to unit-test retry/fencing policies separately. Real cluster integration tests remain mandatory to catch pool and topology redirect bugs that unit tests miss.

### 18.3. Barrier Test for Stale Writes After Invalidation

~~~text
Reader A: Redis miss; DB SELECT -> rev 41
         [wait at barrier before cache SET]
Writer B: DB COMMIT -> rev 42
Writer B: invalidate L1/L2
         [trigger Redis primary failover if testing that case]
Reader A: reconnect and attempt SET rev 41
Reader C: GET via L1/L2

Expectations:
  - Never return rev 41 if contract requires at least rev 42.
  - Or if eventual, measure staleness duration within published bounds.
  - Never let source/cache retries grow unbounded.
~~~

`Thread.sleep(100)` does not guarantee the race order occurs. Use latches/barriers/fake repositories and fault injectors to enforce `read → commit → invalidate → retry SET`.

### 18.4. Testing Background Tasks and Checkpoints

For Streams consumers, emit an event with a unique `eventId`. Let the worker process and commit side effects, then cut the connection **before ACK**. After reconnecting, recover the pending message and reprocess: the DB/origin must accept the side effect only once via idempotency keys. Measure pending age, claim rates, and duplicate attempts, plus long-failing tasks to validate dead-letter/quarantine behavior.

For Pub/Sub, disconnect a subscriber while the publisher emits events. Upon reconnecting, **do not expect past messages**: the test must prove another mechanism (TTL/epoch/reconciliation/event log) brings Caffeine to sufficient freshness. Otherwise document the real stale window rather than labeling it "reliable invalidation."

### 18.5. Load-Test Recovery, Not Just Happy Paths

Run three consecutive phases:

1. **Pre-failover:** steady state with representative hit/miss and read/write distributions.
2. **During failover/reshard:** measure Redis errors/redirects, command queues, p99, request deadlines, and actual retries.
3. **Post-convergence:** measure warm-up, DB fallback QPS, stale violations, PEL/job backlogs, heap, and time from Redis healthy to API steady state.

Compare a no-retry baseline against topology-refresh + bounded retries under the **same workload**, pod count, and dataset. A config that lowers Redis errors while overloading DB/CPU for minutes afterward **is not a success**.

## 19. Practical Scenarios and How to Analyze Them

### A. Redis Primary Changed, Yet API Calls Old Hostname

A Redis Sentinel setup promotes replica B to primary. The application initialized its Redis client with A's static IP, skipping Sentinel master discovery. After failover, writes fail with `READONLY` or timeouts.

**Analysis:** Redis switched roles, yet **the client never updated its target endpoint**. Use a Sentinel-aware client or accurate service discovery, proper lifecycle/pool reconnects, timeouts, and role-mismatch alerts. Retrying `SET` against A forever cannot fix broken routing config.

### B. Every GET Hits One MOVED Before Succeeding

Cluster reshards slot 6000 from A to D. The application keeps caching the old slot→node map in memory. Every request hits A, receives `MOVED`, then goes to D.

**Analysis:** The driver follows redirects yet fails to refresh topology fast enough or is blocked by refresh policies. Check cluster-aware client settings, periodic/adaptive refreshes, seed/advertised addresses, D's health, and TLS/ACL permissions. Sustained `MOVED` rates signal poor routing; do not watch GET success rates alone.

### C. ASK Mid-Migration Treated as "Key Does Not Exist"

A group of keys is mid-transfer from A to D. A custom client receives `ASK`, catches the exception, returns null, and the API writes a negative cache entry.

**Analysis:** `ASK` is a **temporary redirect**, not Redis nil or DB NotFound. Implement the protocol properly (`ASKING` ahead of the target command per migration rules) or use a compliant cluster client with bounded retries/deadlines. Never negative-cache routing errors.

### D. Retrying INCR Double-Charges Quota

Client calls `INCR quota:tenant:42`; Redis sends a reply that drops in transit. Client times out and retries once. Quota increases by two for a single user action.

**Analysis:** `INCR` is not replay-safe without dedup. For quotas or critical business counters, use operation IDs with atomic dedup/upserts at an appropriate store, or manage quotas via authoritative DB transactions. Never assume "timeout means not incremented."

### E. Redis GET Errors Flood All Traffic to DB

Redis primary A fails; 30 pods fail on hot keys. Every pod falls back straight to DB per request with 3 retries at two layers; DB connection pools exhaust.

**Analysis:** Retries/fallbacks lacking a **system-wide budget** turned a cache outage into an origin outage. Add per-pod hot-key single-flight, source bulkheads/semaphores, global rate limits if needed, request deadlines, load shedding, and skip failing cache fills. Measure DB QPS during the first 30 seconds of failover, not only after Redis recovers.

### F. Redis ACKed SET, Yet Key Vanished After Failover

Primary A accepted `SET` and returned OK, yet replica B hadn't received the update. A fails, B is promoted; the key is gone. The service concludes "data is lost" and tries reading from Redis as its sole database.

**Analysis:** Async replication means ACK at A does not guarantee B holds identical state. If this is a **derivable cache**, treat it as a miss and reload from DB with load protection. If this is irreplaceable business data, durability was placed in the wrong tier; use an appropriate durable/transactional store instead of raising Redis TTLs.

### G. XREADGROUP Processes Job, Then Times Out Before XACK

Consumer finishes sending a notification and commits DB, then loses Redis socket before ACK. After recovery, the pending message is claimed and reprocessed, sending a second notification.

**Analysis:** Streams recovery generally requires **at-least-once + idempotency**. Store `eventId`/idempotency markers alongside side effects in a reliable store; reprocessing must not multiply side effects. Monitor pending age, consumer ownership, and dead-letters. Never treat Redis ACK and external notifications as one atomic transaction.

### H. Pub/Sub Invalidation Lost During Reconnect Window

Pod B holds Caffeine rev 41. While B's subscriber is disconnected, writer commits rev 42 and publishes invalidation. B reconnects without replay and keeps serving rev 41 until TTL.

**Analysis:** Pub/Sub does not replace a durable invalidation log. Use TTLs/hard ages, revision feeds, periodic reconciliation, or outbox + replayable consumers; assess read-your-writes and revoked permissions separately. Redis Cluster recovering does not prove all L1s converged.

### I. Late DEL Retry Deletes Freshly Repaired Cache

Writer A sends `DEL card:982`, loses ACK. Reader B reloads and `SET`s rev 42. A retries `DEL` and wipes the fresh cache.

**Analysis:** Origin DB value is intact, yet extra misses and potential stampedes occur. For normal data caches, occasional extra invalidation within load limits may be acceptable; otherwise use versioned keys/epochs or conditional deletes. For locks, generic `DEL` retries are dangerous: use token-safe unlocks and fencing.

### J. Client Stuck Because New Node Address Is Unreachable from App

Redis Cluster advertises private IPs on another network. After a slot moves, clients get `MOVED` to that address and fail to connect; timeouts spike even though Redis nodes report healthy.

**Analysis:** Distinguish **cluster internal connectivity** from **application reachability**. Check node advertised addresses, network policies/NAT, DNS, TLS hostnames, and seed discovery. A healthy cluster does not guarantee every app client can reach the current slot owner.

### K. Pipeline of SET and INCR Errors Mid-Stream

A job pipelines 100 cache `SET`s and 10 `INCR` counters. Socket closes before all replies arrive; the job retries the entire batch and counters jump unexpectedly.

**Analysis:** Pipelines are not all-or-nothing transactions. Separate replayable derived cache writes (with revision guards) from side-effecting operations; use job checkpoints, request IDs, and reconciliation. Never assume "missing replies = zero commands ran."

### L. Planned Switchover Succeeds, Yet p99 Degrades for 5 Minutes

Cluster picks a new primary quickly. However, 50 pods refresh topology simultaneously, Caffeine misses after rollout, and warm-up workers reload thousands of keys; DB QPS spikes and API p99 suffers even after Redis is healthy.

**Analysis:** **Full application stack** recovery outlasts Redis failover. Track from role switch until p99 and DB QPS return to baseline; coordinate warm-ups, cap origin concurrency, avoid stacking deploys with reshards, and eliminate retry storms.

### M. Using Redis Lock to Guard Payments Without Fencing

Worker A gets a lock and pauses. Its lease expires during a Redis primary transition; worker B gets the lock and does the work. A wakes up and writes old results.

**Analysis:** Locks/leases are time-bounded coordination hints, never proof that an old worker halted. To stop stale overwrites at the sink, enforce monotonic fencing tokens and conditional updates at the **protected resource**, alongside idempotency/transactions. Never rest critical transaction correctness solely on `SET NX PX` and timeouts.

## 20. Checklist for Designing and Recovering from Node Transitions

### Before Deployment

- [ ] Identified whether Redis runs as **Cluster**, **Sentinel**, or another topology; clients support matching discovery/routing.
- [ ] Separated routes using Redis strictly as **cache** from routes using Redis for **coordination state** or non-derivable data.
- [ ] Defined policies per command for **not sent / sent awaiting reply / ACKed**; never equate timeout with "did not run."
- [ ] Classified GET, SET, DEL, INCR, Lua, MULTI/EXEC, pipelines, and queue operations by replay/idempotency safety.
- [ ] For cache writes, accounted for revision regression from late retries or stale repopulation after invalidation.
- [ ] For non-repeatable actions, added operation IDs, dedup/transactions, or fencing at the authoritative source.
- [ ] Connection factory follows application lifecycle; never creating new Redis clients per request.
- [ ] Verified topology refresh, `MOVED`/`ASK`, `READONLY`, `TRYAGAIN`, `CLUSTERDOWN`, and failover on real driver/version.
- [ ] Verified seeds/discovery, advertised addresses, DNS, ACL, TLS, and network reachability to new primaries from **application networks**.
- [ ] Configured connect/command timeouts, max attempts, jittered backoff, overall deadlines, and bounded in-flight queues.
- [ ] Inspected driver offline command queues/auto-reconnects; never accidentally replaying side effects outside service retry layers.
- [ ] Treated Redis nil, cache hit, cache error, authoritative NotFound, and origin errors as distinct states.
- [ ] Protected DB fallbacks with source budgets/bulkheads, single-flight/hot-key guards, and load shedding on cache loss.
- [ ] Enforced L1 Caffeine TTL/hard age/invalidation; never assuming Redis L2 updates update all L1s.
- [ ] Prevented negative caches from serving stale 404s after CREATE or caching 403/timeouts as NotFound.
- [ ] Enforced strong origin/revision levels for read-your-writes, revoked permissions, and transactions, never assuming Redis hits are latest.
- [ ] For Redis Streams, implemented checkpoint/PEL recovery, idempotent handlers, and dead-letter policies.
- [ ] For Pub/Sub invalidation, accounted for missed messages during disconnects via TTL/replay/reconciliation.
- [ ] Distributed locks use token-safe release; where stale writers must be blocked, sinks enforce proper fencing.
- [ ] Evaluated replica lag, persistence/replication, and risk of losing ACKed writes on failover.

### During Operations and Testing

- [ ] Maintained runbooks for planned switchovers/reshards with stop conditions, rollbacks, and owners.
- [ ] Tested in-flight commands under both schedules: **never reached Redis** and **executed with lost response**.
- [ ] Tested partial pipeline failures and multi-key commands mid-slot migration.
- [ ] Tested connection pool exhaustion, topology refresh, bad auth/TLS, and unreachable DNS/endpoints.
- [ ] Tested primary failover under replica lag and measured lost cache entries plus cold-cache DB load.
- [ ] Tested offline Redis Pub/Sub listeners and Streams consumers losing ACK after committing side effects.
- [ ] Tested stale cache-fill races after writer COMMIT and invalidation.
- [ ] Tested request/hot-key bursts across many pods during failover, timeouts, and retries.
- [ ] Separated metrics for Redis availability, client reconnects, redirects, command timeouts, API p99, origin QPS, and event lag.
- [ ] Kept monitoring after the new primary turned healthy until **application and DB fallbacks** stabilized.
- [ ] Kept raw IDs/keys/tokens/PII out of metric labels; used access-controlled sampled tracing.
- [ ] Kept safe non-production canary/chaos tests and recovery plans if errors exceed budgets.

### 20.1. Three Non-Negotiable Principles

1. **Never guess execution state from a lost reply.** A write may already have run. Retries are safe only when semantics are understood and duplicate/late writes are handled.
2. **Never turn a cache outage into an origin outage.** Redis failover/resharding triggers miss bursts and retries; cap concurrency, enforce deadlines, apply backpressure, and fail predictably.
3. **Never confuse availability with consistency.** A new Redis primary coming online, Pub/Sub reconnecting, or a Caffeine hit do not prove data matches the latest DB commit. Enforce freshness/authorization/transaction contracts per business need.

**Key takeaway:** Redis node transitions do more than swap server addresses. They disrupt **command paths and open connections**, create **ambiguous in-flight outcomes**, risk dropping cached entries via replica lag, invite read/write races, and drive sharp origin load spikes. A resilient DATA_CACHING architecture combines **cluster-aware routing, bounded timeouts/retries, idempotency/fencing for side effects, multi-tier TTL/invalidation, DB protection, and end-to-end measurement**. Success is confirmed only when the application recovers **and** data continues honoring its contract.
