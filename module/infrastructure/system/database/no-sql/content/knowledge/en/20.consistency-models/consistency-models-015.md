# Checking Documentation and Experimental Results Instead of Inferring from Strong/Eventual Labels in NoSQL

## 1. "This Database Is Strong" Is an Incomplete Answer

Suppose a development team is choosing a storage system for an ordering application:

- One product overview states: **"strong consistency"**.
- Another blog post remarks: **"NoSQL usually means eventual consistency"**.
- Someone tests writing one document, reads it back immediately, sees the right value, and concludes the system is "linearizable".
- Someone else reads from a search index, sees stale data after a write, and concludes the source database is "inconsistent".

All four of those inferences can be wrong because they **fail to specify the exact operation, read/write path, data scope, configuration, and failure type**.

For a NoSQL system, the questions that matter more than marketing labels are:

1. **Strong in what sense?** Linearizability, sequential consistency, serializability, causal consistency, or read-your-writes?
2. **Applied where?** A single item, a document, a partition, a multi-item transaction, or an entire multi-region system?
3. **Which API path?** Primary read, secondary read, global secondary index, cache, search, change stream, or a separate read model?
4. **Which configuration?** Read concern, write concern, consistency level, session, transaction, routing, and topology?
5. **What does ACK mean?** Committed, acknowledged by a majority of replicas, durably written to log, or merely request accepted?
6. **Under what faults?** Normal reads, concurrent writes, connection loss, failover, network partition, or crash?
7. **Where is the evidence?** Official technical documentation, published limitations, reproducible measurements, and verifiable histories?

This lesson shows how to **read documentation methodically** and **design experiments to verify observed behavior** before drawing conclusions about a NoSQL system's consistency.

The goal is not to build a ranking of the "strongest" database, but to write a **scoped consistency contract**, understand the limits of evidence, and choose read/write paths that match business invariants.

## 2. A Valid Consistency Claim Must Have Full Context

Instead of:

> Database A has strong consistency.

Write it using this structure:

> When using **API X** with **configuration Y** on **topology Z**, for **data unit U**, the system provides **guarantee C** under **conditions F**; paths **R1/R2** lie outside that guarantee.

Example of a template claim not tied to a specific vendor:

> For direct key-based read requests from the leader, after a quorum-committed write within the same region, the system is designed to return the latest version per item when there are no competing writes. Queries via an asynchronously updated search projection are outside this guarantee.

The statement above gives a verifiable scope: **key-based read path**, **commit semantics**, **single item**, **no competing writes**, and **search exception**.

### Seven Dimensions to Record in a "Consistency Claim"

| Dimension | Example to Fill In | Why Does It Matter? |
|---|---|---|
| **Operation** | `GetItem`, `Query`, `findOne`, `UPDATE`, transaction | APIs have different semantics |
| **Object** | Single key/document, item set, partition, multi-key transaction | A single-object guarantee does not extend to multiple objects |
| **Read path** | Primary, replica, GSI, cache, search, cross-region endpoint | These paths can hold different versions |
| **Write path/ACK** | Leader ACK, majority, journal, conditional write | Defines when a write counts as completed |
| **Session/routing** | Client session, bookmark, session token, replica affinity | Determines how read-after-write relations are preserved |
| **Topology and faults** | Single-zone, multi-AZ, multi-region, failover, timeout | Behavior can change when leaders/replicas change |
| **Version/configuration** | Engine/SDK version, flags, isolation, read concern | Documentation and defaults can change |

If any key dimension is missing, the conclusion should be marked **"unverified"** rather than extrapolated to the entire product.

## 3. Reading Consistency Model Definitions Accurately Before Testing

Before cross-checking documentation, model names must be clearly distinguished.

### 3.1. Linearizability

For operations on an object or a well-defined set of objects, the history can be ordered as if **each operation takes effect atomically at some point between invocation and response**, while respecting the **real-time** order between non-overlapping operations.

Example:

```text
A: W(x=1) -------- ACK
                         B: R(x) -> ?
```

If B starts after A has completed and there is no competing write setting x back to an old value, a linearizable read path must return `1`.

### 3.2. Sequential Consistency

Requires there to exist **one common sequential order** explaining all operations and preserving **each client/process's program order**. It **does not require** preserving real-time order between operations of two different clients.

Therefore, in the same example where A ACKs and then B reads `0`, it can still satisfy sequential consistency if B and A are independent and we can place B's read before A's write in logical order.

### 3.3. Causal Consistency

Preserves the order of changes that have a **causal relationship**, such as program order, a write depending on a value just read, and transitivity. Independent writes may be observed in different orders depending on the model.

### 3.4. Eventual Consistency

Usually describes replicas **eventually converging** when no new updates arrive and operational/replication assumptions hold. This label **does not specifically define** how long stale reads may last, whether sessions get monotonic reads, or whether writes can be lost after failover.

### 3.5. Serializability and Strict Serializability

These are **transaction-level** properties, not just individual isolated reads/writes. Serializability requires the history to be equivalent to transactions running serially; strict serializability adds the real-time constraint between non-overlapping transactions.

### 3.6. Session Guarantees

Guarantees like **read-your-writes**, **monotonic reads**, **monotonic writes**, and **writes-follow-reads** apply per logical session or client. Having session guarantees **does not automatically mean** a global sequential order across all clients and keys.

### Quick Comparison Table

| Model | Primary Unit | Key Condition | Not Automatically Guaranteed |
|---|---|---|---|
| Linearizability | Operation/object | Valid sequential order + real-time order | Atomic transactions across multiple separate operations |
| Sequential consistency | Operation/history | Single global order preserving program order | Cross-client real-time order |
| Causal consistency | Causally related operations | Causal order | Total order of independent writes |
| Eventual consistency | Replica state | Convergence under suitable conditions | Maximum staleness or default read-your-writes |
| Serializability | Transaction | Equivalent to some serial schedule | Real-time order |
| Strict serializability | Transaction | Serial schedule + real-time order | Immunity to all storage disasters |
| Read-your-writes | Session | Session's reads after its own write reflect completed write | Guarantees for other clients' reads |

**Durability, availability, and authorization are separate axes.** You cannot infer RPO=0, uptime, or proper read permissions simply because a system is linearizable.

## 4. Four Layers of Evidence: Marketing, Contract, Configuration, and Observation

When studying a NoSQL engine, classify evidence by what specific question it can answer.

| Layer | Source | Value | Limitation |
|---|---|---|---|
| **Overview/marketing** | Product pages, overview articles | Shows design goals and vendor terminology | Often omits conditions and exceptions |
| **API docs/contract** | Official docs, reference, consistency model, limitations | States what is committed within a defined scope | Must match version/topology |
| **Running configuration** | Cluster topology, read/write settings, SDK options, IAM | Shows whether the app actually uses the documented mode | Does not prove runtime correctness or absence of bugs |
| **Experiments/observability** | Histories, traces, logs, fault tests, metrics | Evaluates actual behavior, detects mismatches | Does not prove correctness for every possible history |

A passing test **does not upgrade vague documentation into a theorem**. An experiment that finds a clear counterexample can refute a specific claim, but you must classify whether it is a **test bug, wrong assumption, out-of-scope read path**, or an actual system bug.

### Do Not Turn Marketing Into a Theorem

For example, a marketing line like "all operations are processed with strong consistency" leaves unanswered:

- Does it include **GSI/query projections** or only base table lookups?
- Does it include **multi-region reads**?
- Does it apply to **reads after a write timeout with unknown outcome**?
- Does it guarantee a **multi-key snapshot**?
- Does it require **reading from the leader**?
- Does it hold under **SDK retries/failover**?

Good technical documentation helps pinpoint those conditions. If it does not, mark the ambiguity and run targeted tests instead of guessing.

## 5. Procedure for Reading Official Documentation

When investigating a datastore, prioritize reading **documentation for the exact version and deployment mode** in this order:

1. **Consistency model / guarantees:** definitions of terms and scope.
2. **Read API reference:** can results be stale, default options, paths that do not support strong reads.
3. **Write API / acknowledgment:** when the command is acknowledged, write concern, and write conditions.
4. **Transactions / isolation:** single-key or multi-key atomicity, isolation level, limits.
5. **Replication / failover:** leader election, replica lag, rollbacks, cross-region consistency.
6. **Indexes / read models:** secondary indexes, materialized views, search refresh, CDC.
7. **Timeout / retry semantics:** what happens if commit succeeded but the ACK was lost?
8. **Release notes / migration notes:** did defaults, terminology, or options change?
9. **Operational limitations:** required topology, regions, quotas, permissions, monitoring.

### Evidence Extraction Sheet

A documentation sheet should capture:

```text
Claim ID: C-ORD-001
Database/engine version: <exact version>
Topology: <single node / replica set / multi-DC / multi-region>
Operation: Get order by primary key
Read path: base table / primary
Write ACK mode: <exact settings>
Read mode: <exact settings>
Object scope: one item
Concurrent writes: <assumptions>
Failure scope: <normal / failover / partition>
Document reference: <official docs page + version + section>
Quote/interpretation: <short grounded summary>
Exceptions: <indexes, replicas, timeouts>
Unknowns: <what is not specified>
Proposed test: <history and expected outcome>
```

This is a **testable contract record**, not merely a note saying "strong database".

### "Default" Is Data That Must Be Verified

If documentation says "strong reads are supported", that does not mean **the application has strong reads enabled**. The SDK might default to eventual reads, a request might hit a GSI, an endpoint might route to a read replica, or an intermediate service might return a cache hit. Inspect live requests, not just database initialization code.

### When Documentation Across Generations Conflicts

Suppose an older article describes one read behavior while the newer API reference mentions a limitation. You should:

- Pin down the exact deployed version.
- Prioritize official API reference and release notes for that same version.
- Record the discrepancy between the two sources and its applicability conditions.
- Run a small scenario to confirm which option is active.
- Avoid mixing commitments for a **managed service** with a **self-hosted** setup using a different topology.

## 6. Tracing Behavior Along the End-to-End Data Path

A user clicks "confirm order" and immediately searches:

```text
Browser
   |
   v
Order API ----> MongoDB source
   |
   +---------> Redis cache
   |
   +---------> Search API ----> Elasticsearch index
                                  ^
                                  |
                              CDC/Outbox
                                  ^
                                  |
                             MongoDB source
```

If MongoDB has committed but Elasticsearch has not refreshed yet, the search screen may not show the order. That finding **says nothing by itself about the linearizability of a MongoDB point lookup**.

Similarly:

- An API reading Redis cache can return stale values even when source reads are strong.
- An endpoint passing through an API gateway with HTTP caching can serve stale data.
- An app writing to the primary and reading from a secondary may not see new writes immediately.
- A screen combining base table, GSI, and search can observe different versions.

Therefore, you must draw the **exact read/write path the product traverses**, place each measurement at its proper layer, and only then evaluate consistency.

### Checking Source Data vs. Checking a Read Model

Suppose:

```text
Source order version = 8
Search document version = 7
Cache order version = 6
```

A reasonable statement is "**both projections are lagging behind the source**" if we know the source is authoritative and has the right version. You cannot infer from this that "the source has eventual consistency" or "no operation anywhere in the system is serializable".

## 7. Choose Business Invariants Before Choosing Tests

Not every feature needs the same level of consistency.

| Scenario | Actual Invariant | What Must Be Verified |
|---|---|---|
| Look up product description | Can tolerate stale data for an acceptable window | Convergence/lag, TTL, query visibility |
| View order just created by oneself | User must see the newly created order | Read-your-writes/session behavior |
| Update status by version | Never overwrite a newer change | Atomic conditional update/CAS |
| Reserve the last seat | Never grant the same seat to two people | Linearizable decision or suitable transaction |
| Transfer money | Never read/write half-transaction state | Transaction atomicity + suitable isolation |
| Order list via GSI | Can lag briefly, never permanently lost | Eventual index convergence, index lag, replay |
| Revoke document access | Never serve forbidden content after revocation takes effect | Authorization at source/appropriate strong read path |
| Revenue aggregation | Can converge, never double-count events | Idempotency, reconciliation, watermark |

An SLA might require **linearizable reservation** while only needing **eventually consistent search**. Applying a blanket "strong/eventual" label to the whole application misses key decision boundaries and may incur unnecessary coordination overhead.

## 8. Experiments Must Check Histories, Not Just a Single Request

A test that "writes then reads back and sees the right value" proves only **one observation**. It is insufficient to distinguish most consistency models.

To test rigorously, collect a **history** containing:

```text
operationId
clientId / sessionId
programSequence
operationType: READ | WRITE | COMPARE_AND_SET | TRANSACTION
key / aggregateId
writeValue or expectedVersion
readResult or updateResult
invokeTime
completeTime
responseStatus / timeout
readPath: primary | replica | GSI | cache | search
topology / replica / region
configurationVersion
```

The history must include **every relevant operation** in the experiment. If an unrecorded background writer exists, a read that looks "inexplicable" might actually be explained by the missing write.

### Distinguishing Invoke and Complete Events

An operation spans an interval:

```text
invoke -------- execution -------- complete/response
```

If operation A finishes before B begins, **linearizability** forces A before B. If two operations overlap, linearizability may allow any order consistent with assigning each operation a linearization point.

For **sequential consistency**, each client's program order must be preserved, without automatically adding all cross-client real-time constraints.

### Pending Operations

If a request times out after the server may already have committed, the history contains an operation with an **unknown outcome**. The checker must handle it per the model's rules: treating a pending write as either having occurred or not having occurred when evaluating the history, rather than assuming "timeout = rollback".

If the application retries with a new ID, the retry itself can change the history. **Business correctness requires idempotency**, not just a consistency checker.

## 9. First Test: Read-Your-Writes

Suppose key `x=0` and there are no other writers.

```text
Client A:
  W(x=1) -> ACK
  R(x)   -> ?
```

If the read belongs to the same client/session per the contract, a system with read-your-writes must not return `0` after the write completes. For this simple operation history, `0` also cannot be explained by sequential consistency when program order forces the write before the read.

### How to Run Better Than a One-Off Trial

1. Use a fresh key or unique version per run to avoid leftover data.
2. Write a value with a unique ID, such as `run-42-v1`.
3. Wait for the write's real ACK.
4. Read through the **exact API path under test**, without accidentally switching to a stronger path.
5. Record stale reads, timeouts, and replica reads as well.
6. Repeat while routers switch replicas, during failovers, and under high concurrency.

### Calibrated Conclusions

- If always seeing the new value: **no violation found** in the tested trials.
- If seeing a stale value within the same session with no other writers: you have a **counterexample** to read-your-writes within the tested scope.
- If the client switched sessions or read from an API not promising session stickiness: check the contract before calling it a system bug.

**Read-your-writes does not prove linearizability for other clients.**

## 10. Test Distinguishing Linearizability from Sequential Consistency

Initially `x=0`:

```text
Real time:

Client A:  W(x=1) -------- ACK
                                 Client B: R(x) -> 0
```

Suppose B starts **after** A has received its ACK, with no competing write setting x back to 0.

- **Linearizability:** the result `0` is a counterexample if both operations belong to the same committed object.
- **Sequential consistency:** `R_B(x)=0` can be placed before `W_A(x=1)` in logical order; **not yet a counterexample**.
- **Eventual consistency:** a stale read can be valid if the contract allows replication lag; convergence still must be checked separately.

### Guaranteeing True Temporal Ordering

Do not rely on wall clocks from two independent machines and compare them directly when clocks can skew. A controller can **receive confirmation that A completed before dispatching B's read**, establishing a clear happens-before relation.

```text
Controller
   |
   +--> send WRITE A
   |       |
   |<-- response A complete
   |
   +--> send READ B
           |
        response B
```

This creates **non-overlapping operations** without relying on two clients' clocks being synchronized to the millisecond.

### What If B Reads via a Search Index?

If documentation only promises strong reads on the base table, observing a stale result on search/GSI **does not refute** the claim for the base table. Record the read path explicitly and evaluate the claim within its proper scope.

## 11. Testing Monotonic Reads and Replica Switching

A client reads:

```text
R(x) -> version 8
R(x) -> version 6
```

If there is no valid operation reverting x to version 6 and versions are monotonic, the client observed a **read regression**.

This happens especially easily when a router switches a client from a caught-up replica to a lagging replica:

```text
Replica A at version 8
Replica B at version 6

Client -> A : v8
Client -> B : v6
```

A system providing session-level **monotonic reads** must prevent this, for example by:

- Session tokens or watermarks requiring a replica to have applied at least version 8.
- Waiting for the replica to catch up.
- Falling back to the primary or a stronger read path.
- Controlled routing/session affinity.

**Do not confuse session monotonicity with global linearizability.** One client seeing non-decreasing versions still does not prove all clients share a single total order.

## 12. Message Passing Test: Observing Dependencies in Order

Initially:

```text
payload = 0
ready = 0
```

Writer:

```text
W(payload=1)
W(ready=1)
```

Reader:

```text
R(ready)   -> 1
R(payload) -> 0
```

With only those operations, that outcome **cannot be explained by sequential consistency**.

Proof:

```text
W(payload=1)         < W(ready=1)       (writer program order)
W(ready=1)           < R(ready)=1       (reader sees write)
R(ready)=1           < R(payload)=0     (reader program order)
R(payload)=0         < W(payload=1)     (reader sees initial value)

=> forms a before-after cycle; no valid total order exists.
```

This is a useful test when the two fields live on different replicas/keys.

### Conditions for the Test to Be Meaningful

- Only the stated writer exists; no hidden write resets `payload` to 0.
- The writer/reader operations are issued **sequentially in order**, not unintentionally in parallel.
- The reader reads both keys within the same advertised guarantee scope.
- The initial state is verified or initialized in a fresh namespace.

If the vendor only commits to strong reads **per individual item**, this cross-key test may lie **outside the contract**. It is still valuable for understanding the system, but must not be labeled a "bug" beyond what the vendor promised.

## 13. Store Buffering Test: Each Client Writes Then Reads the Other Key

Initially `x=y=0`:

```text
Client P1            Client P2
---------            ---------
W(x=1)               W(y=1)
R(y)=0               R(x)=0
```

If each client preserves write-before-read order, both reads returning 0 form a cycle:

```text
W1(x) -> R1(y)=0 -> W2(y) -> R2(x)=0 -> W1(x)
```

**No sequentially consistent history exists** under these assumptions.

### Why Is the Test Trickier Than It Looks?

If both writes are dispatched without ACKs and the reads start while writes are pending, you need to know program order, completion, and the semantics the app uses. For a consistency checker, pending operations can be ordered into the history differently depending on the model. For a clean test, each client should **wait for its write to complete** before reading, and record full completion metadata.

Each client seeing its own write does not prove the overall system achieves SC; this test forces evaluating **a shared order** across two keys.

## 14. IRIW Test: Two Readers See Two Different Orders of Independent Writes

**Independent Reads of Independent Writes**:

```text
Initially x = 0, y = 0

P1                    P2
W(x=1)                W(y=1)

P3                    P4
R(x)=1                R(y)=1
R(y)=0                R(x)=0
```

P3 observes the write to x without yet seeing the write to y; P4 observes y without yet seeing x. No single total order can match both read sequences.

An SC checker finds the constraint cycle:

\[
W(x) < W(y) < W(x)
\]

Key takeaway: **per-key ordering alone is insufficient for global sequential consistency**. This is why documentation saying "reads and writes to a single item are strongly consistent" is not enough to conclude multi-key properties.

### When Does IRIW Not Refute a Claim?

If the documentation only promises consistency **per partition/item** and does not promise ordering across two keys/partitions, an IRIW outcome only shows an **observable limitation** of the system, not necessarily a contract breach.

Verification must stick to the **unit of guarantee** established at the beginning.

## 15. Transaction Testing: Distinct from Operation-Level Consistency Testing

Suppose there are two initial accounts:

```text
A = 100
B = 100
Total = 200
```

A transaction transfers 10:

```text
T1:
  A = 90
  B = 110
```

A reader sees `A=90, B=100`. That **does not by itself violate SC of the two individual update operations**, because a global order could place the read between the two writes.

However, if the application commits to updating the account pair as an **atomic transaction**, reading a half-transaction snapshot can violate atomic visibility or isolation under the contract.

### Tests That Must Be Distinguished

| Property to Check | Appropriate Test |
|---|---|
| A key never reads an old value after another client's completed write | Linearizability |
| All operations can be serialized preserving program order | Sequential consistency |
| A transaction never exposes half of its changes | Atomic visibility/transaction |
| Multiple transactions are equivalent to a serial schedule | Serializability |
| Serial transactions also preserve real-time order | Strict serializability |
| Two writers never unexpectedly overwrite versions | Conditional update/CAS/lost-update test |
| Two transactions both observe a condition then update, causing write skew | Isolation/serializability test |

### Write Skew Cannot Be Dismissed by a Generic Label

Two doctors both check "at least one person remains on call" and then each drops their own shift. If both transactions read the old snapshot and both commit, **write skew** can occur under some snapshot isolation levels. This tests **transaction invariant preservation**, not just a key-based read-after-write.

Do not assume "snapshot read" means serializable, or that "linearizable single-item operations" means atomic multi-item transactions.

## 16. Faults, Network Partitions, and Failovers Must Be in the Test Plan

A system can behave properly in steady state yet exhibit sharp changes when:

- The leader loses connectivity.
- A lagging replica gets elected as the new leader.
- An AZ/region temporarily drops out.
- A client times out after a write already committed.
- A network partition splits nodes into two groups.
- Clock skew or timestamp-ordering anomalies occur.
- Retries, connection pools, and routing switch endpoints.

### Experiment Matrix

| Scenario | What to Observe | Do Not Jump to Conclusions |
|---|---|---|
| Normal single writer | Read-your-writes, ACK→read | Getting it right does not prove the whole system is linearizable |
| Concurrent writers | CAS/lost update, conflicts | Last-write-wins is not a serializable transaction |
| Read replica lag | Stale reads, monotonicity | Stale reads on a replica do not refute primary-only promises |
| Leader failover | Do ACKed writes survive, stale reads/rollbacks | Lost writes vs. stale reads require separating durability from consistency |
| Network partition | Availability/timeouts and permitted outcomes | Do not treat timeouts as a consistency violation |
| Multi-region | Lag, conflicts, read-after-write | One strong region does not mean all regions |
| Search/GSI | Index projection lag | Index delay does not prove base item loss |
| Concurrent transactions | Atomicity, write skew, isolation | One atomic update is not enough to prove multi-item serializability |

### ACK Ambiguity

```text
Client sends W(x=1)
Server commits successfully
Response is lost
Client times out
```

The test must not automatically treat the write as failed. If `x=1` is read later, that may be the committed write. If the client retries, it needs an **idempotency key** or conditional write to avoid creating two business effects.

In a formal history, a request without a response belongs to **pending/unknown**. The checker must process it according to formal rules rather than silently dropping it just to make the history "pretty".

## 17. Clocks, Latency, and Experimental Conditions

### Do Not Confuse Measurement Time with Commit Time

From logs:

```text
Client A send:  10:00:00.001
Client A recv:  10:00:00.030
Client B send:  10:00:00.040
Client B recv:  10:00:00.050
```

if the two clients use **skewed clocks**, those timestamps are not enough to prove non-overlap. Instead, orchestrate via a controller and record the causal handoff "A's response arrived before sending B's request".

### Checking Load and Replication Lag

Catching one stale read out of 1,000 requests is useful data, but that frequency should not be generalized as a universal rate for all workloads. Contributing factors:

- Number of clients, concurrency, key distribution.
- Read/write ratio, burstiness.
- Read/write concern configuration and routing.
- Warm/cold cache state.
- Replica lag, compaction, log replay.
- Request/response size, network RTT.
- Region placement, topology, and failover.

Document the environment clearly so others can reproduce it.

### Do Not "Fix" a Test by Inserting `sleep`

If a program writes and then calls `sleep(1000)` before reading and sees no stale reads, that only shows **after one second in that environment** the system usually converged. It does not prove reads immediately after ACK have strong consistency.

Conversely, injecting artificial delays can help reproduce races, but must be clearly documented as **fault injection**, not default behavior.

## 18. A Java Test Harness: Recording Histories Instead of Asserting One Result

The following Java example shows how a test can log operations via a datastore interface, **without binding to a specific SDK**.

```java
import java.time.Instant;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicLong;

interface RegisterStore {
    void write(String key, String value) throws Exception;
    String read(String key) throws Exception;
}

record OperationLog(
    long operationId,
    String clientId,
    int clientSequence,
    String operationType,
    String key,
    String argument,
    String result,
    long startedNano,
    long completedNano,
    String outcome
) {}

final class HistoryRecorder {
    private final AtomicLong ids = new AtomicLong();
    private final List<OperationLog> events = new CopyOnWriteArrayList<>();

    void write(
        RegisterStore store, String clientId, int sequence,
        String key, String value
    ) {
        long id = ids.incrementAndGet();
        long started = System.nanoTime();
        String outcome = "OK";
        try {
            store.write(key, value);
        } catch (Exception failure) {
            outcome = "UNKNOWN_OR_ERROR";
        }
        long completed = System.nanoTime();
        events.add(new OperationLog(
            id, clientId, sequence, "WRITE", key, value, null,
            started, completed, outcome
        ));
    }

    String read(
        RegisterStore store, String clientId, int sequence,
        String key
    ) {
        long id = ids.incrementAndGet();
        long started = System.nanoTime();
        String result = null;
        String outcome = "OK";
        try {
            result = store.read(key);
        } catch (Exception failure) {
            outcome = "UNKNOWN_OR_ERROR";
        }
        long completed = System.nanoTime();
        events.add(new OperationLog(
            id, clientId, sequence, "READ", key, null, result,
            started, completed, outcome
        ));
        return result;
    }

    List<OperationLog> snapshot() {
        return List.copyOf(events);
    }
}
```

**Notes on the example:**

- This is an **illustrative skeleton**, not a full production test runner.
- `System.nanoTime()` measures elapsed time within the same JVM/process; timestamps from separate machines must not be directly merged.
- `UNKNOWN_OR_ERROR` intentionally does not assume the write rolled back. Real implementations need to classify exceptions/timeouts and SDK outcomes.
- Also log **session ID, read path, region, replica, write concern, retry ID** when relevant to the claim.
- `CopyOnWriteArrayList` works for illustrating a low-volume recorder, but carries high overhead under heavy writes; high-throughput tests can use a dedicated queue/buffer.
- Tests may need to separate **invoke** and **completion** into two events so pending requests are preserved if a process crashes. With this recorder, if the test process dies before `events.add`, the operation is lost, so independent durable logging is needed for real crash tests.

### Using It for Litmus Tests

A controller generates unique keys `run-42-x` and `run-42-y`, then coordinates two threads/clients:

```text
P1: write(x, "1") -> ACK -> read(y)
P2: write(y, "1") -> ACK -> read(x)
```

Do not store only the final value. Store **operationId, process sequence, invoke/complete, result, and error status**. Then apply a consistency checker matching the model.

## 19. A Small Checker for Sequential Consistency

For histories with **few operations, simple registers/keys, and no transactions**, you can search for a total order via permutations, checking program order and read values.

```python
from itertools import permutations

# (client_id, operation, key, write_value, read_result)
# Appearance order for operations of the same client is program order.
history = [
    ("P1", "WRITE", "x", 1, None),
    ("P1", "READ",  "y", None, 0),
    ("P2", "WRITE", "y", 1, None),
    ("P2", "READ",  "x", None, 0),
]

def has_sequential_witness(ops, initial):
    n = len(ops)

    for ordering in permutations(range(n)):
        position = {op_index: rank
                    for rank, op_index in enumerate(ordering)}

        # Preserve program order within each client.
        order_ok = all(
            not (
                ops[i][0] == ops[j][0]
                and position[i] > position[j]
            )
            for i in range(n)
            for j in range(i + 1, n)
        )
        if not order_ok:
            continue

        state = dict(initial)
        valid = True

        for index in ordering:
            _, kind, key, written, observed = ops[index]
            if kind == "WRITE":
                state[key] = written
            elif kind == "READ":
                if state.get(key) != observed:
                    valid = False
                    break
            else:
                raise ValueError("Unsupported operation")

        if valid:
            return True, ordering

    return False, None

print(has_sequential_witness(history, {"x": 0, "y": 0}))
# (False, None): store buffering where both READs return 0
```

### Important Limitations

- This is a witness finder **for small histories where all operations are known to have completed**.
- Worst-case complexity approaches \(n!\); never use it directly on millions of operations.
- It does not handle transactions, CAS, ambiguous retries, or pending operations.
- It does not analyze real-time order, so it is **not a linearizability checker**.
- If the same client actually issues operations concurrently, program order must reflect the program structure rather than an arbitrary log append order.
- Finding a witness only says **this particular history can be explained under SC**, not that every system history is valid.

In professional testing, use specialized checkers/models combined with **property-based workloads**, fault injection, and accurate history collection. Checker output should be interpreted relative to the **model and assumptions about pending operations**.

## 20. Reading Evidence for MongoDB Without Overstating Scope

When using MongoDB, check these concepts in the documentation:

- **Write concern**: `w:1`, `w:"majority"`, journaling, and ACK timing.
- **Read concern**: API-supported read levels such as `local`, `majority`, `snapshot`, and `linearizable` with their specific applicability conditions.
- **Read preference**: reading from primary vs. secondary.
- **Causal-consistent session**: does the session preserve causal order when conditions are met?
- **Transaction**: multi-document atomicity, isolation, and commit write concern.
- **Replica set failover**: writes not meeting conditions may roll back, replication lag, and stale reads.

### An Easy-to-Get-Wrong Question

> "I use `readConcern: majority`, so all reads are linearizable, right?"

You cannot infer that. `majority` and `linearizable` describe different properties. You must read the **exact conditions for each read concern** on your topology and API. A read from a secondary can reflect a majority point without necessarily being the latest version at invocation time under real-time requirements.

### Example MongoDB Call to Measure

```javascript
// Learning example: create a document with a unique ID.
db.consistency_demo.insertOne(
  { _id: "run-42", value: 1, version: 1 },
  { writeConcern: { w: "majority", j: true } }
);

// Read with the specified read concern via runCommand.
db.runCommand({
  find: "consistency_demo",
  filter: { _id: "run-42" },
  readConcern: { level: "majority" }
});
```

Do not interpret this read seeing `version=1` as proof that every read after ACK across all secondaries/regions is linearizable. Design tests with real routing, multiple clients, monotonically increasing versions, and clear awareness of read concern scope.

### When Using `linearizable`

If your deployment docs support this read concern, follow its **exact usage requirements**, including primary read path, associated write concern, and proper timeouts. Do not assume the option applies to transactions/cursors/paths outside what the documentation permits.

## 21. Reading Evidence for DynamoDB: Base Table, LSI, GSI, and Global Tables

A common mistake is seeing **"strongly consistent read"** in DynamoDB documentation and applying it to every query.

What must be distinguished:

- **GetItem/Query/Scan** on the base table along supported read paths.
- **Local secondary indexes (LSI)** and their corresponding consistency options.
- **Global secondary indexes (GSI)**, with eventual consistency characteristics per API documentation.
- **Global tables** and replication/consistency semantics of the specific multi-region mode.
- **Transactions/conditional writes** to protect multiple items or business invariants per API scope.

Example low-level `GetItem`:

```json
{
  "TableName": "Orders",
  "Key": {
    "PK": { "S": "ORDER#ORD-1001" },
    "SK": { "S": "META" }
  },
  "ConsistentRead": true
}
```

This example assumes the primary key actually consists of `PK` and `SK`, and the operation uses an API path allowing `ConsistentRead`. It **does not say** that querying a GSI at the same time also gets strong reads.

### A Meaningful Experiment

1. Write the base table item with a new version.
2. Wait for ACK.
3. Read back via the base table with `ConsistentRead: true`.
4. Query a GSI derived from that item.
5. Separately record when each path sees the new version.

If step 3 sees the new version while step 4 sees the old one, that is the **difference between the base table path and the GSI path**, not conflicting evidence about the same API.

### Multi-Region Requires Checking the Deployment Mode

Do not blindly claim "Global Tables are always eventual" or "every region is strong" without checking the **version and multi-region mode** in use. Replication policies and conflict handling can differ by feature/deployment. To evaluate cross-region read-after-write, record **write region, read region, API path, and ACK type**.

## 22. Reading Evidence for Cassandra: Consistency Level Is Not a Global Label

Cassandra uses **replication factor (RF)** and **consistency levels (CL)** such as `ONE`, `QUORUM`, `LOCAL_QUORUM`, `ALL`, along with specialized mechanisms for **lightweight transactions (LWT)**.

A partition-oriented table design:

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
);
```

### Do Not Over-Infer from \(R+W>RF\)

In many quorum descriptions, the condition:

\[
R + W > RF
\]

indicates that the read and write replica sets overlap under corresponding assumptions. It **does not automatically become a proof of linearizability or serializability** for every Cassandra operation.

You must still consider:

- Concurrent writes and last-write-wins/timestamp mechanics.
- Clock skew across writers.
- Replica recovery, hinted handoff, repair, and stale values.
- Which datacenter scope applies.
- Read/repair modes and how the system handles concurrent updates.
- Specific guarantees of **LWT/Paxos** when using conditional updates.

### Ordinary Writes Differ from LWT

```sql
UPDATE orders_by_customer
SET status = 'SUBMITTED'
WHERE tenant_id = 'T01'
  AND customer_id = 'C007'
  AND created_at = '2026-11-14T09:00:00Z'
  AND order_id = 'ORD-1001';
```

An ordinary write and a conditional update using `IF` must not be assumed to have the same concurrency semantics. If you want to enforce "only change DRAFT → SUBMITTED if still DRAFT", inspect **LWT, serial consistency, and partition limits** on the exact Cassandra version running.

LWT carries coordination mechanisms and higher cost than an ordinary write. Do not extrapolate a cluster as "cluster-wide linearizable" across every table/partition merely because LWT is available.

## 23. Redis: Sequential on One Server vs. Uniform Across Topology

Redis core processes many commands like `GET`, `SET`, `INCR` on a single server according to command semantics. However, production deployments may include:

```text
Primary -> asynchronous replicas
  |
  +--> Cluster shards / failover
  |
  +--> application cache layers
```

A `SET` acknowledged by the primary followed by a `GET` from a replica can behave differently from a `GET` on the primary itself.

### Do Not Use One Atomic Command to Infer System-Wide Transactions

```redis
INCR order:ORD-1001:version
GET order:ORD-1001:version
```

An atomic `INCR` command does not automatically provide:

- A transaction between Redis and MongoDB.
- Atomic visibility across multiple shards.
- A read-after-write guarantee when a client routes to a lagging replica.
- Durability if the primary fails before replication/persistence completes.

### `WAIT` Is Not a Universal Strong Consistency Claim

Redis provides mechanisms to wait for replica acknowledgments in certain modes/APIs. Waiting for N replicas to respond does not automatically turn every read/failover path into a linearizable transaction, nor does it automatically mean data is fsynced durably across all replicas.

When evaluating Redis, read the **replication/failover contract, ACLs, persistence, and client routing**; then test real behavior under your configuration.

## 24. Neo4j, Graph Reads, and Bookmark/Session Semantics

In a clustered graph database, a traversal might be:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
      -[:PLACED]->(o:Order)
RETURN o.orderId;
```

To evaluate consistency, you need to know:

- Where was the transaction committed?
- Which server does the next query read from?
- Does the session carry **bookmarks/causal chaining**?
- Is the query one read transaction or multiple independent requests?
- Have the new relationships been applied on the reading replica yet?
- What guarantees apply during leader failover?

With the Neo4j driver, **bookmarks** can be a key mechanism for preserving causal order across transactions/sessions coordinated in supported ways. However, causal chaining **does not mean** every client across every server has a global linearizable read by default.

A query finding a node without its related edge can result from transaction boundaries, replica lag, or the application actually creating the node and edge in **two separate transactions**. Do not blame storage consistency without verifying the write pattern.

## 25. Elasticsearch/OpenSearch: Refresh/Visibility Is Not Source Durability

Search engines typically update a **near-real-time index**. After an index request, a document may not appear in `_search` until a refresh occurs.

```text
Source commit (MongoDB) -- CDC --> Search index write -- refresh --> _search visible
```

There are at least three distinct milestones:

1. The source record has committed.
2. The search index received/ACKed the write.
3. The search view refreshed so users can find it.

If an API supports options like `refresh=wait_for`, understand the exact scope of **search visibility** they provide. Do not interpret refresh as source journal/fsync, or as a joint transaction with Redis/message brokers.

### Two Different Tests

**Testing source consistency:** read via the source API under your chosen read concern/consistency level.

**Testing projection lag:** measure the elapsed time from source commit until search returns a document whose `sourceVersion` matches the source version.

If the source is strong while the projector lags, fix **CDC/outbox, checkpoints, refresh, or lag**, rather than just replacing the source database.

## 26. Consistency With Caches, CDNs, and Middleware

A system often has many layers:

```text
Browser cache
   |
   v
CDN / reverse proxy
   |
   v
API response cache
   |
   v
Redis cache
   |
   v
Database
```

If a client receives a stale value, determine **which layer actually served the response** before concluding the database violated a claim.

### What a Trace Should Capture

```json
{
  "requestId": "req-42",
  "logicalOperation": "ReadOrder",
  "orderId": "ORD-1001",
  "readPath": "redis-cache",
  "sourceVersion": 8,
  "returnedVersion": 6,
  "cacheAgeMs": 4200,
  "replicaRegion": "region-A"
}
```

Example uses synthetic data. In production logs, avoid storing sensitive data, tokens, or unnecessary personal IDs. **Do not serve `sourceVersion` from the stale cache itself and treat it as authoritative**; to compare against the source, obtain verified watermarks/metadata from the source or an appropriate pipeline.

A query tester measuring only the final API can check the **end-to-end contract**, but root-cause investigation requires tracing across every layer.

## 27. Experimental Results: "No Errors Found" Differs from "Proven Correct"

Suppose you run 100,000 read-after-write iterations and every single one returns the new value.

Accurate conclusion:

> In the documented environment, load, API path, configuration, and test scenario, no stale reads were observed.

Do not write:

> The database guarantees linearizability in all cases.

Reasons:

- **Failover** may not have been tested.
- There may have been no **concurrent writers**.
- Tests may have touched only **a single key**.
- Caches may always have been hot or every request hit the primary.
- **Multi-region**, read replicas, GSIs, and transactions may not have been tested.
- Very rare races may appear only under heavy load or abnormal network conditions.
- The test may have ignored timed-out/pending requests.

### One Counterexample Outweighs "No Errors Seen" Statistics

A completely recorded history within the exact claim scope that cannot be explained under the consistency model is **refuting evidence** for that claim in that specific trial. Still, check:

1. Were there unrecorded background operations?
2. Was the initial value right?
3. Did both operations truly belong to the same session/object?
4. Did the client silently retry?
5. Was the API path inside the contract?
6. Did the checker handle pending writes properly?
7. Was there a test harness or clock bug?

**Do not brush counterexamples aside**, yet do not publish sweeping conclusions from incomplete histories either.

### Trial Counts and Statistical Confidence

If independent trials have a constant failure probability \(p\), seeing zero errors in \(n\) trials has probability approximately:

\[
P(\text{0 errors}\mid p) = (1-p)^n
\]

This formula is illustrative **under assumptions of independence and identical distribution**. In distributed systems, failures often correlate with failovers, load spikes, and network partitions, so never mechanically extrapolate trial counts into absolute failure rates or formal guarantees.

A test with **targeted fault injection during the vulnerable window** is often far more valuable than millions of sequential read/write iterations under calm conditions.

## 28. Combining Consistency Verification with Performance Measurement

Stronger consistency can bring coordination overhead, yet there is no universal law saying "strong is always slow" across all workloads and deployments. Measure on the real system.

An experiment table:

| Read/Write Mode | p50 | p95 | p99 | Throughput | Timeouts | Observed Violations |
|---|---:|---:|---:|---:|---:|---:|
| Mode A, primary read | measured | measured | measured | measured | measured | per history |
| Mode B, replica read | measured | measured | measured | measured | measured | per history |
| Mode C, quorum | measured | measured | measured | measured | measured | per history |
| Mode D, failover | measured | measured | measured | measured | measured | per history |

**Do not fill in fabricated numbers as if they were experimental results.** For each row, document engine version, node count, RF, placement, network RTT, workload, read/write ratio, dataset, and tested conditions.

### Common Trade-offs

- Coordination/quorum can increase tail latency on slow networks.
- Local replica reads are often faster yet can be stale if the contract allows.
- GSIs/search enable fast queries yet introduce index propagation lag.
- Session tokens/read barriers protect single-client UX yet may wait for replicas to catch up.
- Multi-region strong coordination can affect availability/latency during partitions.

A good choice achieves not only **correctness**, but also throughput and latency fitting the SLO.

## 29. Writing a Defensible Experiment Report

A report should contain these sections:

### 29.1. Claim Under Test

```text
Claim: Read-after-write on base table in region A,
       with ConsistentRead=true, never observes an older version
       after write ACK when no competing writes exist.
```

This is far more concrete than "DynamoDB is strong".

### 29.2. Scope and Documentation Sources

Record service, version/deployment mode, APIs, exact read/write options, topology, read paths, reference docs, and known exceptions.

### 29.3. Workload and Methodology

Specify keys, initial data, per-client operations, concurrency, how non-overlap is enforced, run duration, iteration count, fault injection, and history collection method.

### 29.4. Raw Results and Analysis

Report:

- Success/failure/timeout operation counts.
- Stale read frequency within measured scope.
- Number of histories without a witness per the checker.
- p50/p95/p99 latency.
- Sample counterexamples, if any.
- Replica lag/failover context at occurrence time.

### 29.5. Scoped Conclusions

Example:

> No stale reads were observed across 50,000 read-after-write runs on the primary under configuration C, though leader failover and cross-region reads were not tested. These results support expected behavior within the tested scope, do not replace the formal contract, and do not prove global linearizability.

Or:

> When switching clients from replica A to B, a same-session history reading version 8 then 6 was recorded with no regressive write. This is a counterexample to monotonic reads on this read path if the contract guarantees monotonic reads; verify whether the session token was propagated properly.

### 29.6. Engineering Recommendations

Choose actions grounded in findings: change read path, enable appropriate mode, pass session tokens, add atomic conditional writes, co-locate data in one aggregate, use transactions, attach search watermarks, or relax consistency SLAs where unnecessary.

## 30. Design Questions to Prevent False Inferences

| Question | If Unanswered |
|---|---|
| Does "strong" mean a linearizable operation or a serializable transaction? | Never use the label "strong" alone |
| Is the read path the exact API guaranteed by docs? | No basis to apply the claim |
| Single-key or multi-key? | Do not extrapolate single-key to cross-key |
| Primary or replica/index? | Do not extrapolate primary to GSI/search |
| What level did the write ACK reach? | Do not assume durability or replication |
| Are session semantics preserved when clients switch replicas? | Do not assume read-your-writes |
| Did the read start after ACK or overlap the write? | Do not infer linearizability from uncoordinated timestamps |
| Are there hidden writers/resets or retries? | History may be incomplete |
| How does the checker handle pending operations? | Conclusions may be wrong |
| Are multi-item transactions involved? | Do not conflate atomicity with ordering |
| Which version/topology do docs apply to? | Do not extrapolate across versions |
| Were failover/cross-region tested? | Scope limits must be stated explicitly |
| Are caches/CDNs/search inside the API? | Separate source vs. projection |
| Across how many trials were zero errors seen? | Confine conclusions to the tested scope |
| Do counterexamples include complete history and timing? | Verify before assigning blame |

## 31. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Phrasing |
|---|---|---|
| "NoSQL = eventual consistency" | Engines/APIs support many models | Read docs by API and scope |
| "Strong = globally linearizable everywhere" | Strong is not a single technical definition | Specify model, object, topology |
| "One right read means strong" | Low-concurrency tests fail to distinguish models | Collect multi-client histories |
| "Stale read after ACK always violates sequential consistency" | SC does not enforce cross-client real-time order | Distinguish linearizability vs. SC |
| "Strong per key means multi-key transactions are serializable" | Operations vs. transactions differ | Test atomicity/isolation separately |
| "Quorum automatically means linearizable" | Concurrency, timestamps, failover, and CL contracts still matter | Check API, protocol, and histories |
| "ReadConcern majority = linearizable" | Different purposes and conditions | Use the read concern matching your claim |
| "DynamoDB strong read covers all GSIs" | GSIs have separate semantics | Distinguish base table/LSI/GSI |
| "Kafka offset is a global order across partitions" | Offsets are per-partition | Identify aggregate/partition boundaries |
| "Redis primary atomic commands make the whole cluster strong" | Replication/failover/external systems differ | Inspect the actual read path |
| "Search missing a document means the source didn't commit" | Search has a pipeline and refresh delay | Measure source and projection separately |
| "Timeout = write failed" | Commit may succeed while ACK is lost | Use idempotency and verify source |
| "Session token gives global SC" | Protecting one session doesn't create total order | Examine cross-key/client relations |
| "Zero errors across 1 million runs = proof" | Cannot cover every history/failure | State scope and assumptions |
| "Sleeping a few seconds then reading right = strong" | Only observes convergence after waiting | Test reads immediately after ACK |
| "Strong consistency protects data from power loss" | Consistency differs from durability | Check WAL/fsync/replicas separately |
| "Snapshot isolation = serializable" | Anomalies like write skew can still happen | Test transaction isolation |
| "No counterexample means the claim holds everywhere" | Testing is not a universal proof | Combine contract + experiments |

## 32. Practice Exercises

### Exercise 1 — Rewriting a Vague Claim

A colleague says: "System X is strong and System Y is eventual." Rewrite this into two claim templates specifying **operation, object scope, read path, write ACK, topology, version, and failure assumptions**. Which parts currently lack sources to conclude?

### Exercise 2 — Reading After Another Client's ACK

A writes `x=1` and receives ACK. Afterward, B starts reading `x` and gets `0`, with no other writes. Does this history refute linearizability or sequential consistency? Explain using real-time order and logical order.

### Exercise 3 — Read-Your-Writes

The same client A writes `x=1`, receives ACK, and reads `x=0`, with no other writers. Can this result be sequentially consistent? If the SDK silently switches the client's session after the write, what must you verify before calling this a contract violation?

### Exercise 4 — IRIW and Single-Key Scope

P1 writes x, P2 writes y; two readers observe x then y and y then x with conflicting results as in Section 14. Prove the history is not SC. If documentation only commits to per-key consistency, can you conclude the database broke its claim?

### Exercise 5 — Base Table and GSI

Write a DynamoDB item; a strongly consistent base table read returns version 8, while a GSI query returns version 7. What is a reasonable explanation? Write an experiment plan separating the latency of both paths.

### Exercise 6 — MongoDB Concerns

An application uses `w:"majority"` for writes and `readConcern:"majority"` when reading from secondaries. Can it advertise "all reads are linearizable"? Which documentation sections should be read and which scenarios tested?

### Exercise 7 — Cassandra Quorum

RF=3, W=QUORUM, and R=QUORUM. From \(R+W>RF\), what do we know in the quorum model? Why is it insufficient to prove strict serializability for cross-partition transactions?

### Exercise 8 — Store Buffering

P1 writes x=1 then reads y=0; P2 writes y=1 then reads x=0. Write down the constraint edges and show the cycle preventing a sequential witness.

### Exercise 9 — Half-Updated Transaction

Transfer 10 units from A to B using two separate updates; a reader sees A decreased while B has not increased yet. Does this violate SC for the individual operations? Which model is needed if the business requires an atomic transaction?

### Exercise 10 — Session Migration

A client reads version 8 via replica A and then version 6 via replica B. Distinguish "monotonic reads violation", "read-your-writes violation", and "linearizability violation" based on the history and actual contract.

### Exercise 11 — Writing an Experiment Report

Design a test with four clients, two keys, concurrent workload, recorder, and fault injection. Draft a raw log schema (operation ID, program sequence, invoke/complete, value, API, region). Which constraints does an SC checker need, and which additional constraints does a linearizability checker need?

### Exercise 12 — Evaluating Evidence

A team runs 100,000 write-then-read loops on the primary, observes zero stale values, and measures p95=8ms. Write a **non-exaggerated conclusion**, list at least five untested scenarios, and propose the top two priority follow-up tests.

### Exercise 13 — End-to-End Consistency

MongoDB source is at version 9, Redis cache at version 7, and Elasticsearch index at version 8. An API returns cache version 7 right after a user updates data. Identify the layer causing the stale result and propose a read-your-writes or version-barrier solution without concluding MongoDB source is inconsistent.

### Exercise 14 — Business Priorities

Three features: product search, claiming the last seat, and revoking document access. For each feature, choose:

- The invariant that must hold immediately.
- Whether stale reads are acceptable, and if so within what bounds.
- Which API/source is authoritative.
- Which test is sensitive enough to catch critical bugs.
- Metrics and fallback actions when consistency targets are missed.

## 33. Pre-Decision NoSQL Checklist

A practical checklist, not a "strong certificate":

1. **Is the exact model defined?** Linearizability, SC, causal, session, or transaction isolation?
2. **Is the scope stated?** Key, document, partition, transaction, region, index?
3. **Were version-matched official docs checked?** Any API exceptions or limits?
4. **Is runtime configuration confirmed?** Read/write concern, SDK, routing, replicas?
5. **Is the end-to-end path mapped?** Source, GSI, cache, search, CDC, and API gateway?
6. **Are business invariants defined?** No overselling, no double billing, access control?
7. **Are histories designed instead of single requests?** Multi-client, independent vs. dependent, same/cross key?
8. **Are overlaps and non-overlaps verified?** Timestamps, completion, and happens-before?
9. **Are timeouts/pending ops and retries classified?** Avoiding treating timeouts as rollbacks?
10. **Were failover/network partitions tested?** In an isolated environment with synthetic data?
11. **Were tail latency and availability measured?** Without silently sacrificing SLOs?
12. **Are conclusions scoped accurately?** Not extrapolating test passes into system-wide proofs?

If any critical question lacks an answer, mark **unknown/assumption** and schedule verification rather than ticking a "strong" or "eventual" checkbox.

## 34. Conclusion

In NoSQL, labels like **"strong consistency"** and **"eventual consistency"** are useful only as conversation starters. They **do not replace** a technical contract specifying operations, object scope, paths, topology, and read/write settings.

A reliable workflow comprises:

1. **Precisely defining the required guarantee** by business need: does one key need linearizable read-after-write, does a session need monotonic reads, or does a transaction need serializability?
2. **Reading official docs for the exact API and version**, capturing conditions, defaults, and exceptions like replicas, GSIs, search, and cross-region paths.
3. **Verifying runtime configuration** so the real app actually uses the documented mode.
4. **Collecting multi-client histories** with program order, invoke/complete, read values, ACKs, timeouts, and read/write paths.
5. **Running litmus tests sensitive to each anomaly**: read-your-writes, read-after-ACK, message passing, store buffering, IRIW, transaction isolation, and failover.
6. **Evaluating with a suitable checker**, separating concrete counterexamples from merely not having found errors yet.
7. **Measuring costs and limits too**, including latency, availability, replication lag, read-model lag, and recovery behavior.

A system that is "strong" on **single-item base table reads** can still have an **eventual GSI**, while a system supporting strong transactions can use an **asynchronous search cache**. There is no contradiction once we specify **which scope each claim covers**.

**The most important rule:**

> Never conclude "this NoSQL DB is strong" or "that NoSQL DB is eventual" from a product name or a single write–read test. Write it as a conditional claim, ground it in verifiable documentation, and collect properly scoped experimental histories to confirm or refute it.
