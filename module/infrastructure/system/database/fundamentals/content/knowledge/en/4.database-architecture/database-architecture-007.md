# In-Memory Storage and Persistent Storage: Fundamental Trade-offs

## 1. Why Distinguish Memory from Persistent Storage?

Imagine a ticketing system: a customer clicks **Pay**, the app replies **"Ticket booked successfully,"** and the server suddenly loses power. When it restarts, the system must still have the confirmed booking. If the data lived only in RAM, that confirmation would become false.

Yet if every single read and write waited directly on slower storage media, many operations would be slower than necessary. Modern DBMSs therefore typically combine **RAM for fast processing** with **non-volatile storage to retain data across shutdowns**. Combining these two tiers creates critical trade-offs across performance, cost, durability, recoverability, and operations.

In the **Database Architecture** chapter of **DATABASE_FUNDAMENTALS**, this lesson helps learners understand:

- RAM, SSDs/HDDs, and the role of each layer inside a DBMS.
- How **in-memory databases**, **disk-based databases**, **caches**, and **persistence** differ.
- Why data modified in RAM is not necessarily **durable** after a crash.
- Conceptual mechanics of write-ahead logging (WAL), data page writes, checkpoints, and crash recovery.
- How to weigh speed, capacity, cost, consistency, and data-loss risks.
- How to select storage strategies for login sessions, orders, inventory, and reports.

These concepts describe general principles. Exact details of what `COMMIT` guarantees, how writes sync to devices, and recovery behavior **depend on the DBMS, storage engine, and deployment configuration**.

## 2. Two Frequently Confused Concepts: Processing Location vs. Persistence

### 2.1. RAM, SSD, and HDD

| Property | RAM (Main Memory) | SSD (Solid-State Drive) | HDD (Hard Disk Drive) |
| --- | --- | --- | --- |
| Behavior on power loss | Normally loses data | Retains data | Retains data |
| Access latency | Very low | Higher than RAM | Usually higher than SSD, especially for random access |
| Economical capacity per host | More limited | Typically larger than RAM | Can be very large |
| Cost per GB | Typically high | Typically lower than RAM | Typically lower than SSD |
| Best suited for | Active working data, hot pages, cached indexes, temporary structures | Data files, transaction logs, indexes, frequently accessed data | Bulk storage, backups, or latency-insensitive workloads |

These observations reflect typical trends, **not fixed performance numbers**. Actual latency depends on hardware, sequential vs. random I/O, buffering, OS behavior, networking, concurrency, and configuration.

- **RAM** is *volatile* memory (contents are lost on normal power loss).
- **SSDs/HDDs** are *non-volatile* storage media (contents are not lost merely from power-off), yet hardware can still fail, files can corrupt, or unflushed writes can be lost.
- **Durability** is a **system-level guarantee** that committed data remains recoverable under documented conditions. Simply having an SSD does not automatically guarantee durability.

For example, an application issues a file write; the OS may buffer that write in its **page cache** and return immediately before contents are synced to the physical drive. If power fails right after, that write may be lost. Stronger guarantees require explicit sync calls from the DBMS/OS, compatible hardware, and sound recovery design.

### 2.2. Do Not Split DBMSs into Two Mutually Exclusive Worlds

Evaluate two dimensions **separately**:

1. **Where is data primarily accessed and processed?** In RAM, in disk pages, or coordinated via a buffer pool/cache?
2. **Does data have mechanisms to survive crashes?** What logging, snapshots, write-syncing, replicas, backups, and restore procedures exist?

An **in-memory database** can keep working structures primarily in RAM **while still writing logs/snapshots to disk** for persistence. Conversely, a **disk-based database** can serve the vast majority of reads from RAM when its buffer pool is large enough.

Therefore, these pairs are **not equivalent**:

- **"In RAM" ≠ "cannot be persisted."**
- **"On disk" ≠ "every write is safe right after `COMMIT`."**
- **"Read from cache" ≠ "cache is the primary source of truth."**
- **"Has replication" ≠ "has backups or cannot lose data."**

Keep these distinctions in mind before comparing architectures.

## 3. Storage Layers in a Typical DBMS

In a DBMS using persistent storage, data paths generally follow this conceptual flow:

```mermaid
flowchart TD
    A["Application sends SQL / read-write request"] --> B["DBMS: parsing, transactions, I/O coordination"]
    B --> C["RAM: buffer pool / cached pages"]
    B --> L["RAM: log buffer"]
    L --> W["Persistent storage: WAL / transaction log"]
    C -->|flush dirty pages as needed| D["Persistent storage: data files / index files"]
    D -->|read uncached pages| C
    W -. "crash recovery" .-> R["Crash recovery"]
    D -. "read base data" .-> R
    R -. "restore state" .-> B
```

This diagram shows **logical flow**; not every product names or structures components identically. A DBMS may also interact with OS page caches, separate logs, direct I/O, LSM trees, multiple files, or multiple nodes.

### 3.1. Buffer Pool: Why Disk-Based DBMSs Can Still Be Fast

A **buffer pool** is an area of RAM managed by the DBMS to hold frequently used **data pages or index pages**. A read proceeds as:

1. The DBMS needs customer record C001.
2. If the page containing it is already in the buffer pool (*cache hit*), the DBMS serves it straight from RAM.
3. If not (*cache miss*), the DBMS reads the page from storage into RAM.
4. Subsequent accesses reuse that cached page until it is evicted.

On many systems, the OS also maintains a **page cache**. Both cache layers interact and are configured differently depending on the DBMS; not every DBMS manages its buffer pool identically.

When an app modifies a record, its page in RAM becomes a **dirty page** (modified relative to disk). Flushing dirty pages to data files can be deferred, provided the DBMS obeys its logging and recovery rules.

### 3.2. Comparison of Three Common Storage Tiers

| Tier | Example Contents | Primary Priority | What Happens on Power Loss? |
| --- | --- | --- | --- |
| **Working RAM** | Buffer pool, log buffers, intermediate query results | Fast processing, reduced I/O | RAM contents are typically lost; must recover from persistent sources |
| **Data files & logs on SSD/HDD** | Records, indexes, WAL, checkpoints | Long-term storage and crash recovery | Durably flushed contents support recovery; exposed to hardware faults |
| **Independent backups** | Data copies and recovery metadata | Recovery from major loss or corruption | Supports recovery when the host or primary files are unusable, within backup limits |

Backups may also sit on SSDs, HDDs, or object storage; the distinction lies in **recovery intent and isolation** from the primary copy, not just physical media.

## 4. Path of a Write Transaction: From RAM to Durability

Consider a simple fund transfer in a transactional relational DBMS:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 2;

COMMIT;
```

This illustrates **transaction boundaries**, not a complete transfer implementation. Real systems must verify account existence, sufficient balance, affected row counts, concurrency, errors, and other business rules.

Notice: **the DBMS does not necessarily flush every modified data page to data files before returning `COMMIT`**. Many storage engines use **Write-Ahead Logging (WAL)** to reduce random disk writes while retaining crash recoverability.

### 4.1. WAL: Recording Changes Before Writing Data Pages

The core rule of **write-ahead logging** is:

> Log records required to recover a change must reach persistent storage before the data page containing that change is persistently written.

A simplified flow:

1. The app sends update statements.
2. The DBMS modifies pages in RAM and generates **log records** capturing enough detail for engine recovery.
3. When a transaction must be durably committed, the DBMS ensures relevant log records—including the commit marker—are synced appropriately.
4. The DBMS returns success according to the **configured commit durability mode**.
5. **Dirty pages** may be flushed to data files later asynchronously.
6. If a crash happens before all pages flush, **crash recovery** replays logs alongside base data files to restore consistent state per DBMS rules.

```mermaid
sequenceDiagram
    participant App as Application
    participant DB as DBMS
    participant RAM as RAM / Buffer
    participant Log as Persistent Log
    participant Data as Data File
    App->>DB: BEGIN + UPDATE
    DB->>RAM: Modify page in memory
    DB->>RAM: Create WAL record
    App->>DB: COMMIT
    DB->>Log: Write/sync log per durability policy
    Log-->>DB: Sync confirmed
    DB-->>App: COMMIT succeeded
    DB-->>Data: Flush dirty page later (can be deferred)
```

**Practical meaning:** Suppose the DBMS just confirmed ticket booking T001; its data page has not flushed to the data file yet, while the WAL record was durably synced. On restart, the engine applies the missing log entries to stored data files to reconstruct the confirmed booking.

Technically, some engines use redo logs, others use redo/undo combinations or different schemes; handling of uncommitted transactions on restart also varies. Remember the goal: **recover committed changes per guarantee and ensure incomplete transactions do not appear as valid committed data**.

### 4.2. Does `COMMIT` Always Guarantee Zero Data Loss?

**You cannot answer "yes" without checking configuration.** Many DBMSs offer modes trading latency against durability:

- **Confirm after durable log sync:** increases protection against power loss at the cost of I/O latency.
- **Confirm before log sync completes:** reduces wait time for certain workloads, yet transactions reported as succeeded can still be lost if the host crashes at that moment.
- **Group commit:** multiple transactions share a single log sync flush to amortize I/O cost without sacrificing configured durability.

Even with proper sync calls, actual guarantees depend on hardware, storage controllers, filesystems, and configuration. To know precisely what **"success" guarantees**, inspect your DBMS documentation and parameters.

### 4.3. What Is a Checkpoint For?

A **checkpoint** bounds how much work crash recovery must do. Depending on the storage engine, the DBMS flushes dirty pages/state and records progress so recovery does not replay the entire log history from day one.

Checkpointing **does not mean** you have a backup. Checkpoints belong to the running database instance; if both data files and logs are destroyed, checkpoints on the same device cannot replace an independent backup.

### 4.4. How Power Loss, Process Crashes, and Hardware Failure Differ

| Incident | Primary Risk | Typical Safeguards |
| --- | --- | --- |
| App crashes while DBMS keeps running | Incomplete operations or lost responses | Transactions, error handling, idempotent operations where needed |
| DBMS process terminates abruptly | Unflushed RAM lost; files may be out of sync | WAL/logs, crash recovery |
| Full host power loss | RAM lost and unsynced device writes lost | Durability policies and compatible storage infrastructure |
| SSD/HDD fails or host is lost | Primary data becomes unreadable | Independent replicas/backups, restore procedures |
| Accidental mass delete or bad update | Bad changes are validly written and replicated | Historical backups, point-in-time recovery, access controls |

Note that **replication** normally copies accidental deletions too; replicas do not automatically guard against business logic bugs. Backups and point-in-time recovery serve a different goal from replication's high availability.

## 5. In-Memory Databases: Where Are Speed and Risk?

An **in-memory database** keeps primary working data and access structures in RAM. Some products offer persistence via logs, snapshots, or hybrid designs; others act as ephemeral stores that accept data loss on restart.

Consider an app holding millions of **login sessions** or cached entries read many times per second:

- Key lookups are typically fast because common read paths avoid disk access.
- Data can carry a **TTL** (time to live) and be expired or evicted when needed.
- If such data is **reconstructible**, losing some ephemeral entries on crash may be an acceptable trade-off for simplicity and speed.

An in-memory database **is not necessarily a cache**, and a cache **does not always reside in RAM**. The terms highlight distinct roles:

| Term | Core Characteristic | Example |
| --- | --- | --- |
| **In-memory database** | Engine organizes active working data primarily in RAM; may support persistence | High-speed key-value store |
| **Cache** | Holds copies or derived results that can be rebuilt to cut latency/load | Cached product profiles from primary DBMS |
| **Persistent database** | Data survives and recovers across restarts per configured guarantees | Transactional DB with data files and logs |
| **Disk-based database** | Base data stored on persistent media; typically caches hot pages in RAM | Relational DBMS with a buffer pool |

### 5.1. Snapshots and Append-Only Logs in In-Memory Systems

Two commonly discussed persistence mechanisms:

- **Snapshot:** periodically captures RAM state and writes it to persistent storage; recovery reloads the latest snapshot. If snapshots run every few minutes, updates since the last snapshot can be lost on crash.
- **Append-only log / AOF:** sequentially logs operations or events needed to rebuild state. Potential data loss depends on the log sync policy, not merely on "having a log file."
- **Combined:** load a snapshot for fast baseline recovery, then replay subsequent log records.

**Example:** Redis provides snapshot-based persistence (RDB) and append-only files (AOF) with configurable sync options; per-write survival depends on the chosen mode. Do not assume every Redis deployment loses all data on restart, nor assume enabling persistence automatically matches every transactional DBMS's durability guarantees.

### 5.2. Expendable Data vs. Non-Expendable Data

- **Reconstructible:** product catalog caches, temporary view counters, recomputable summary datasets.
- **Must not be arbitrarily lost:** confirmed orders, payment transactions, balance changes, invoices, and auditable business events.

For data that must be preserved, simply saying "put it in RAM for speed" is insufficient. You must know **where data syncs**, when success is reported to the app, and how recovery works. Even an in-memory system with strict logging/persistence may satisfy certain durability needs; measure and test concrete guarantees.

## 6. Disk-Based Databases: Why Do They Still Need Large RAM?

Disk-based databases store **data files and logs** on persistent media while using RAM for buffers, hot pages, query execution structures, and intermediate results.

Consider a retail system with:

- **Total data:** 500 GB, growing with order history.
- **Hot working set:** ~12 GB of indexes and frequently accessed pages.
- **RAM allocated to caching/buffer pool:** ~24 GB.
- **SSD storage:** sized for 500 GB of data, logs, and growth headroom.

These are **hypothetical illustrative numbers**. If the working set fits comfortably in RAM, most queries are served from cache even when the underlying dataset far exceeds RAM. Choosing an engine that keeps all 500 GB in RAM could cost dramatically more and introduce extra infrastructure demands.

Conversely, if workloads regularly scan hundreds of uncached GB, the DBMS can become I/O-bound. Improvements may include:

- Creating **indexes** aligned with filter and sort predicates.
- Reducing scanned data via partitioning, column projection, or cleaner queries.
- Provisioning suitable SSDs and enough RAM for the working set.
- Offloading heavy analytical scans to a reporting system or data warehouse when justified.
- Measuring real telemetry rather than blindly buying more RAM or switching everything in-memory.

Do not blame "the disk" for every slow query: missing indexes, poor query plans, lock waits, network overhead, CPU limits, and resource contention can all be culprits.

## 7. Fundamental Trade-offs: Speed, Cost, Capacity, Durability

| Criterion | Working Data Primarily in RAM | Base Data on Persistent Storage, RAM as Cache |
| --- | --- | --- |
| **Read latency** | Typically very low for key lookups when data sits in RAM | Very low on cache hit; higher when storage I/O is needed |
| **Large-capacity scaling** | Constrained by available RAM or requires sharding across hosts | Easier to reach large capacities at lower cost per GB |
| **Hardware cost** | Can be high when the entire dataset must live in RAM | Combines right-sized RAM with SSD/HDD for bulk data |
| **Power-loss tolerance** | Requires persistence mechanisms if loss is unacceptable | Backed by persistent storage, though commit safety still depends on sync settings |
| **Write cost** | In-memory ops are fast; durable logs still generate I/O if enabled | Typically uses buffers and logs to optimize I/O |
| **Restart recovery** | May need to reload snapshots, replay logs, or rebuild state | May run crash recovery and warm caches gradually |
| **Operations** | Monitor RAM usage, eviction, persistence settings | Monitor I/O, disk space, logs, buffer pool, checkpoints |
| **Suitable use cases** | Sessions, caches, hot data, specialized low-latency workloads | Orders, accounts, large datasets, long-term records |

This table reflects **design tendencies**, not a guarantee that one product always beats another. Engine architecture, indexing, batch writes, and network latency all affect measured outcomes.

### 7.1. Three Questions Before Optimizing for Speed

1. **Which data genuinely needs to sit in RAM?** Identify working set size, frequency, and query patterns.
2. **How much data can the application afford to lose in an outage?** This is a recovery requirement, not just a latency target.
3. **How quickly must operations recover after an outage?** Restarting, loading snapshots, replaying logs, and warming caches all affect user experience.

Optimizing solely for read speed while ignoring the latter two questions easily creates unmeetable business promises.

## 8. Combining a RAM Cache with a Persistent Database

Many architectures combine a **primary database** with a **cache**:

```mermaid
flowchart LR
    A["Application"] -->|"read product"| C["In-RAM Cache"]
    C -->|"cache hit: return result"| A
    C -->|"cache miss"| D["Persistent DBMS"]
    D -->|"current value"| C
    A -->|"write change"| D
    D -. "update / invalidate cache per policy" .-> C
```

This illustrates conceptual cache usage. In real applications, cache-miss paths are commonly orchestrated by the **application** (cache-aside): read cache, fall back to DBMS on miss, populate cache, and return.

### 8.1. Cache-Aside: Typical Read Flow

```text
function getProduct(id):
    cached = cache.get("product:" + id)
    if cached exists:
        return cached

    product = database.getProduct(id)
    if product exists:
        cache.set("product:" + id, product, ttl = 300 seconds)
    return product
```

This is **pseudocode**, not a specific library API. The key point is that **the primary DBMS holds the authoritative source**; the cache holds a reconstructible copy.

When updating product price:

1. The application successfully writes the new price to the primary DBMS.
2. It then deletes or refreshes the related cache entry.
3. Subsequent reads fetch the updated price per cache policy.

Even this sequence can encounter read/write races or cache-deletion failures. TTL bounds how long stale values normally linger, yet **does not strongly guarantee** every user always sees fresh data instantly. Critical data needs invalidation strategies, versioning, or direct reads from the authoritative source.

### 8.2. Why Never Use a Cache as the Sole Store for Orders?

Suppose an application writes payment info only to a RAM cache and reports success. If the process restarts, the entry expires, gets evicted, or the host fails, the order vanishes. Even if a cache enables persistence, risk depends on exact sync policies; **never assume** a default cache meets payment transaction guarantees.

For orders, a safer division of responsibility is:

- Write authoritative data via a durable DBMS transaction.
- Confirm to users only after meeting defined durability commitments.
- Use caches to speed up subsequent reads without replacing the authoritative source.

### 8.3. What Are Write-Through and Write-Behind?

- **Write-through:** writes pass through the cache and sync to persistent storage per system rules, typically waiting for mandatory writes to finish before reporting success. Clarify exactly which step defines completion.
- **Write-behind / write-back:** writes quickly to a cache/buffer first, then flushes asynchronously to persistent storage. Cuts write latency while widening the window where data is not yet durably secured.

For data requiring high retention guarantees, write-behind requires a **sufficiently durable** log or queue and clear error handling; merely placing data in RAM and scheduling a later flush cannot create durability on its own.

## 9. Choosing Architecture by Acceptable Data Loss

Two common recovery metrics:

- **RPO – Recovery Point Objective:** maximum acceptable data loss measured in time upon recovery. An RPO of 5 minutes means the design aims to lose at most ~5 minutes of recent changes during defined incidents—**not a guarantee it will always hit that exact number**.
- **RTO – Recovery Time Objective:** target duration to restore service after an outage.

Example requirement classification:

| Data | Impact if Lost | Suggested Design Direction |
| --- | --- | --- |
| Search result caches, recommendation pages | Recomputable; temporary latency impact | RAM storage, TTL/eviction; persistence may be unnecessary |
| Login sessions | Users may need to sign in again | RAM with replication/persistence based on UX and security needs |
| Unplaced shopping carts | Losing carts hurts user experience | Consider persistent storage or suitable recovery options |
| Paid/confirmed orders | Financial and operational disputes | Durable DB/transactions with suitable commits, backups, and restore |
| Balance entries, ledgers | Strict accuracy and audit needs | Transactions, integrity controls, strict durability, and tight recovery |
| Recomputable summary reports | Delayed reports; recomputable from source | Scheduled caches/warehouses while keeping raw source data safe |

### 9.1. Architecture Selection Scenario

An online learning platform needs to store:

- **Learning progress and quiz scores:** learners expect results to survive sign-out or power loss → store in a persistent DBMS per business requirements.
- **Featured courses list:** computed from source data, changes hourly → cache in RAM with TTL and rebuild logic.
- **Live viewer count right now:** if it is an approximate temporary counter and reset on restart is acceptable → store in memory and re-aggregate as needed.
- **Tuition payment history:** cannot rely on a RAM-only counter → store payment events durably enough for reconciliation and recovery.

Consequently, **you do not need one storage tier for all data**. Group data by business value and recovery needs, then decide where authoritative records live and where caching helps.

## 10. Distinguishing Durability from Other Transaction Properties

The ACID model comprises:

| Letter | Meaning | Verification Example |
| --- | --- | --- |
| **A — Atomicity** | Group of operations completes entirely or not at all | Debit and credit cannot half-succeed |
| **C — Consistency** | Transactions preserve defined integrity constraints | Foreign keys, value domains, balance rules as designed |
| **I — Isolation** | Concurrent transactions are controlled per isolation level | Two edits to the same record avoid lost updates per guarantee |
| **D — Durability** | Committed results survive crashes per configured guarantee | Confirmed orders recover after crashes within guarantee bounds |

These properties are related yet **do not substitute for one another**. Keeping data in RAM for fast updates does not grant durability. Adding a durable log does not prevent race conditions; locking, concurrency control, or proper isolation levels are still required.

**Example:** two buyers purchase the last ticket. If both read "1 left" and both write "0 left" without concurrency control, you oversell even if every transaction is persisted durably. Durability preserves **what was written**, not flawed concurrent logic.

## 11. Measuring and Monitoring: Know Your Trade-offs

When comparing architectures, test metrics suited to your workload instead of benchmarking a single statement:

| Metric | Question to Answer |
| --- | --- |
| p50/p95/p99 latency | Most requests are fast, but how many tail requests are unexpectedly slow? |
| Throughput (requests/sec) | How many operations can the system sustain at target load? |
| Cache hit/miss ratio | How many reads genuinely avoid slower storage layers? |
| RAM usage and working set | Does the buffer fit hot data? Is unwanted swapping or eviction occurring? |
| IOPS and I/O throughput | Is storage bottlenecked on random access, sequential access, or log writes? |
| `COMMIT` / log-flush latency | How does the durability policy affect write speed? |
| Checkpoint & recovery time | Do restarts/crash recovery meet RTO targets? |
| Data loss in failure tests | Do results satisfy RPO targets and application promises? |
| Data/log growth | How soon will disk fill, RAM saturate, or scaling be needed? |

### Meaningful Testing Practices

1. Use realistic datasets and query distributions; **do not benchmark only on empty tables**.
2. Measure both **cold cache** (fresh startup, data absent from RAM) and **warm cache** (repeated access).
3. Measure **reads**, **writes**, **mixed workloads**, and realistic concurrency levels.
4. Explicitly record durability settings when comparing systems; never compare strict log-syncing against unsafe write-buffering silently.
5. Test backup/restore and crash recovery in controlled test environments—never induce outages in live user-facing production.

### Limits to Keep in Mind

- **More RAM does not always mean faster** if the bottleneck is CPU, networking, locking, or bad queries.
- **High durability carries cost**, though optimizations like group commit, sequential log writes, and buffering balance it well.
- **Replicas do not replace backups**; both receive accidental deletes.
- **Disk presence does not prove a transaction is safe** if the system acknowledges before flushing.
- **Snapshots do not guarantee zero data loss**; check how post-snapshot changes are logged and recovered.

## 12. Practice Exercises

### Exercise 1 — Choosing Storage Tiers

An online store handles four kinds of data:

1. Popular product listings, readable from the primary DBMS.
2. Newly paid orders.
3. Active page viewer count in the last 30 seconds.
4. Customer loyalty points redeemable for vouchers.

Identify which belong in RAM as cache/ephemeral data vs. which require persistent storage, and explain the **acceptable data loss**.

**Hint:** (1) RAM cache backed by persistent source; (2) and (4) require an authoritative store with durability and integrity; (3) can live temporarily in RAM if the business accepts recounting after restarts.

### Exercise 2 — When Is It Safe to Report Success?

A DBMS modified data pages in RAM and wrote a log record to its **RAM log buffer**, not yet synced persistently. The app is about to display "Payment saved safely."

**Question:** Can that message be declared accurate yet?

**Hint:** Not based on these steps alone. Check the commit/durability policy and whether the log reached the required sync boundary. Having WAL in RAM is one step, not protection against power loss.

### Exercise 3 — Dataset Larger Than RAM

A DBMS holds 900 GB of data with 32 GB RAM for its buffer pool; daily queries mainly touch a ~15 GB hot working set. Must you buy 900 GB of RAM for good read performance?

**Hint:** Not necessarily. If the working set and key indexes fit in the buffer pool, cache hit ratios stay high and queries can run fast despite a large data file. Measure actual load, cache hit rates, and query plans.

### Exercise 4 — Do We Have Backups?

A company runs a primary node and a near-real-time synchronous replica. An admin accidentally deletes many rows; the deletion replicates to the replica. Is the company guaranteed to recover the pre-deletion data?

**Hint:** No. Replicas primarily serve availability or certain failover goals, and accidental deletions replicate. You need historical backups, point-in-time recovery if required, and periodic restore drills.

### Exercise 5 — Spotting Hidden Trade-offs

System A confirms writes after in-RAM processing and syncs logs in batches every few seconds. System B confirms writes after completing durable sync per documented policy. Benchmarks show A has lower latency.

**Question:** Is that sufficient evidence to declare A strictly superior to B?

**Hint:** No. Compare RPO requirements, potential loss of acknowledged writes, cost, load, and benchmark settings. Both modes provide **different durability guarantees**.

## 13. Summary

In-RAM storage and persistent storage complement each other in database architecture:

- **RAM** cuts latency and speeds processing, yet contents normally vanish on power loss.
- **SSDs/HDDs and persistence mechanisms** retain data, though the DBMS must properly write, sync, and recover to fulfill durability promises.
- **Buffer pools and caches** enable disk-backed data to still be served fast from RAM.
- **WAL and checkpoints** let many DBMSs write efficiently and recover from crashes without flushing every data page synchronously on every `COMMIT`.
- **Sound architecture depends on business semantics:** recomputable data and financial commitments should not share the same data-loss policy.

When choosing storage designs, clearly answer three questions: **Which data must be fast? Which data must never be lost under promises made? How much and how fast must the system recover?** Those answers determine RAM sizing, storage media, transaction settings, caching strategies, and backup plans—connecting directly across **DATABASE_FUNDAMENTALS**: transactions, concurrency, indexing, DBMS selection, and warehouse operations.
