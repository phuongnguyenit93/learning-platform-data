# Recording Read/Write Histories and Verifying Against Published Consistency Models

A NoSQL API returns `200 OK` after a write, yet a client in another region reads the old value. Is that a bug? You cannot decide from two log lines alone. The answer depends on the **published consistency model**, the **actual consistency options used per operation**, the **invocation and completion ordering of operations**, and whether the write was **confirmed successful** or timed out with an unknown outcome.

For instance, reading a lagging replica may be permitted under eventual consistency, yet constitutes a counterexample to linearizability on that key if the write finished before the read began and no intervening write explains the stale value. Reading version `8` followed by `6` may violate **monotonic reads** within a session promised that guarantee, whereas two independent clients outside any shared session do not necessarily violate it. Two transactions reading the same initial state and updating two distinct records can trigger **write skew** even when each individual write is atomic.

To test correctness in distributed NoSQL systems, we collect an **operation history** detailed enough for a **checker** to find either a valid execution order or a **concrete counterexample**. This differs fundamentally from running a load test and watching CPU, p99 latency, or HTTP 5xx counts.

This lesson belongs to the **Correctness Testing** chapter in the **Database NoSQL** module. Its goal is to teach how to **record client-side read/write histories**, transform them into semantically rich events, and **verify them against the published consistency model**—neither inflating an eventual API to linearizable, nor excusing real defects by calling everything "eventual."

> **Principle:** A test is valid only when three things align: the **consistency contract**, the **actual access path**, and a **sufficiently complete observed history**. Never conclude anything from a stale read until you confirm whether the write completed, whether operations overlapped, and which consistency settings applied to that exact request.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Convert operations from multiple Java clients into `invoke`, `ok`, `fail`, and `info` events with IDs and timestamps.
2. Distinguish **logical requests**, **network attempts**, **database operations**, and **business transactions**.
3. Express **happens-before** relationships from real-time bounds and session ordering.
4. Recognize counterexamples for linearizability, sequential consistency, causal consistency, session guarantees, and transactional serializability.
5. Design a checker for a simple **single register** and recognize when backtracking across execution orders is required.
6. Avoid false conclusions caused by **clock skew, pending operations, timeouts, retries, and stale replicas**.
7. Construct workloads with unique keys/values, genuine concurrency, and controlled fault injection.
8. Map findings accurately to MongoDB, Cassandra, DynamoDB, Redis, Azure Cosmos DB, and search/read models within their **committed scopes**.
9. Write violation reports containing a **minimal reproducible history**, rather than merely saying "read was stale."
10. Understand the limits of finite testing, especially for eventual consistency and behavior during network partitions.

---

## 2. Why "Write Then Read" Is Not a Complete Test

A simple test:

```java
database.put("booking-42", "CONFIRMED");
assertEquals(
    "CONFIRMED",
    database.get("booking-42")
);
```

can always pass because both calls hit the same connection, primary, or local cache.

In production:

```text
Client A -> region 1 -> replica/leader A -> write
Client B -> region 2 -> replica B         -> read
Client C -> region 1 -> replica C         -> conditional update
```

The outcome depends on:

- Did the read hit the primary or a secondary?
- At what level was the write acknowledged?
- Is there background replication lag?
- Did the two operations overlap in time?
- If a write timed out, could it still have committed?
- Does a cache or read model have a different freshness contract from the canonical store?
- Did a newer write overwrite back to an older value?

**History-based testing** turns these questions into measurable events rather than guessing from the last HTTP response.

---

## 3. Consistency Models Are Contracts That Must Be Documented Explicitly

Before testing, fill out a concrete **consistency contract** for the API path:

| Field | Illustrative Example |
| --- | --- |
| Data system | `bookings` canonical collection |
| Scope | Single document by `_id` |
| Write operation | Conditional upsert |
| Write ACK | Per configured write concern |
| Read route | Primary-only or specified read preference |
| Read option | Specified read concern / consistency option |
| Ordering / version | Server-authoritative `revision` |
| Contract | Linearizable single-document read/write, if configuration supports it |
| Uncertain failures | Post-send timeouts recorded as `info` |
| Fault scope | Single-replica failover, packet delay |
| Exclusions | Caches, search projections, cross-service payments |

This is an **illustrative template**, not a claim that every MongoDB read/write is linearizable by default.

### 3.1. State the Exact Level

A database may guarantee atomicity for **one document** while offering none across **multi-collection transactions**. A table may offer strongly consistent `GetItem` while `GSI Query` is eventual. A database may support session consistency yet fail to deliver it if clients omit session tokens.

### 3.2. Do Not Confuse Correctness with Durability

- **Consistency:** Do observed orders and values conform to the model?
- **Durability:** Does acknowledged data survive crashes and failures?
- **Availability:** Are operations accepted and answered?
- **Isolation:** Do concurrent transactions behave per the declared isolation level?
- **Application invariants:** Do bookings, payments, and inventory remain valid?

A history test must declare **which layer** it verifies; never infer from "linearizable key-value" that end-to-end payment workflows are correct.

---

## 4. Core Components of an Operation History

An operation \(o\) comprises:

\[
o = (\mathrm{id},\mathrm{client},\mathrm{key},
\mathrm{kind},\mathrm{argument},\mathrm{result},
t_{\mathrm{invoke}},t_{\mathrm{complete}},\mathrm{outcome}).
\]

where:

- `id`: unique identifier.
- `client`: actor/session/process issuing the operation.
- `key`: target consistency object under test.
- `kind`: `READ`, `WRITE`, `CAS`, transaction, etc.
- `argument`: input value, expected version.
- `result`: observed value, version, or ACK.
- `t_invoke`, `t_complete`: invocation and completion times.
- `outcome`: succeeded, definitely failed, or uncertain.

For transaction checks, also capture:

```text
transaction ID
full read set
full write set
commit/abort result
snapshot/commit metadata if exposed by API
```

### 4.1. Useful Metadata

```text
cluster, region, AZ
driver version and configuration
read/write concern or consistency level
routing target / replica if observable
trace ID
logical request ID
attempt ID
session ID
operation retry count
fault injection window
```

Not all metadata needs to be time-series metric labels; store rich metadata in a history artifact with proper retention and access controls.

---

## 5. `invoke`, `ok`, `fail`, and `info`

A standard history format splits every operation into **invocation** and **completion**:

```text
invoke: client starts the operation
ok:     operation succeeded per API contract
fail:   operation definitely failed with zero relevant effect
info:   final outcome is unknown
```

### 5.1. Why `info` Is Crucial

Suppose:

```text
Client sends WRITE value=8
Server commits value=8
Server response is lost
Client receives timeout
```

The client **cannot** record `fail` without proof the write did not occur. It must record `info` (or an ambiguous state per checker).

### 5.2. When Is `fail` Certain?

Only when the protocol or tooling proves the operation was rejected prior to any effect, or returned an error whose semantics guarantee no commit—such as a conditional write failing its predicate per API contract.

Never turn arbitrary HTTP 500s, connection resets, or timeouts into "no write happened."

### 5.3. `ok` Also Requires Definition

`200 OK`, `acknowledged`, or `SUCCESS` can carry differing durability and visibility guarantees depending on engine and configuration. Checkers rely on the exact **contracted confirmation semantics**.

---

## 6. JSON Lines History Example

Below are hypothetical events, one JSON object per line:

```jsonl
{"type":"invoke","opId":"w-01","client":"c1","session":"s1","kind":"write","key":"x","value":1,"nanos":100}
{"type":"ok","opId":"w-01","client":"c1","kind":"write","key":"x","value":1,"nanos":180}
{"type":"invoke","opId":"r-02","client":"c2","session":"s2","kind":"read","key":"x","nanos":230}
{"type":"ok","opId":"r-02","client":"c2","kind":"read","key":"x","value":0,"nanos":290}
```

Assumptions:

- `nanos` timestamps come from **the same monotonic clock inside one JVM/harness**.
- Initial value of `x` is `0`.
- No operations outside the history touch `x`.
- Write `w-01` returned success per contract semantics.

If the contract requires a **linearizable register**, `r-02` returning `0` is a **counterexample**, because writing `1` completed before the read began.

### 6.1. No Assumption May Be Ignored

If an external writer exists outside the harness or an earlier delete went unrecorded, the checker will draw wrong conclusions. Use an isolated test keyspace and record every operation touching the test key.

---

## 7. Write Intervals and Read Intervals

```text
Time ---------------------------------------------------->

Write x=1:       [ invoke -------- ok ]
Read x:                                  [ invoke -- ok(0) ]
```

The write finishes before the read starts; in single-register linearizability, the read cannot return `0` unless another valid write explains it.

However:

```text
Time ---------------------------------------------------->

Write x=1:      [ invoke ---------------- ok ]
Read x:                 [ invoke -- ok(0) ]
```

The two operations **overlap**. Linearizing the read before the write makes returning `0` completely valid.

### 7.1. Recording Only Response Timestamps Is Error-Prone

The checker needs **both invocation and completion**, never just completion times.

### 7.2. Real Time Differs from Log File Line Order

Logs may flush asynchronously, append from different threads, or merge across machines. Appearing earlier in a log file does not prove an operation ran earlier.

---

## 8. Real-Time Precedence

For two completed operations \(a, b\), define:

\[
a \prec_{\mathrm{rt}} b
\quad \Longleftrightarrow \quad
t_{\mathrm{return}}(a) < t_{\mathrm{invoke}}(b).
\]

This means \(a\) definitely finished before \(b\) began.

If their intervals overlap, real-time precedence **imposes no order** between them.

### 8.1. Never Compare `System.nanoTime()` Across Different JVMs

`System.nanoTime()` measures elapsed time within one JVM/runtime; raw values across separate machines or JVMs do not share a common origin. Never combine them into a global clock.

### 8.2. Wall Clocks and Clock Skew

If client A's clock runs 400 ms fast and client B's runs 200 ms slow, comparing `Instant.now()` produces false orderings. Options:

- Run a single harness recording intervals via one monotonic clock for all controlled clients.
- Synchronize clocks and track explicit uncertainty bounds across distributed observers.
- Record explicit **causal messages/barriers** establishing strict happens-before edges.
- Assert precedence only when uncertainty intervals cannot overlap.

### 8.3. Never Substitute Server Timestamps for Client Observations

Server commit order helps explain failures afterward, yet linearizability evaluates **client-observable start/end intervals**. Server traces cannot replace client histories.

---

## 9. Clock Uncertainty and Safe Conclusions

Suppose client A logs write completion at `12:00:00.100` and client B logs read invocation at `12:00:00.120`, while clock skew between hosts can reach $\pm 100$ ms.

The apparent 20 ms gap **does not** prove the write preceded the read.

### 9.1. How to Handle Uncertainty

- Attach error bounds to every timestamp.
- Enforce precedence only when uncertainty intervals are strictly disjoint.
- Or use explicit barriers: A receives the write ACK and signals B **over a logged control channel** before B starts reading, establishing causal order.
- Never ignore uncertainty and falsely flag a linearizability violation.

### 9.2. HLC and Vector Clocks Are Not Magic Absolutes

Hybrid Logical Clocks and vector clocks help track causality, provided you know **what guarantees the engine attaches to them** and preserve them completely. Document timestamps alone are not linearization points.

---

## 10. One Logical Operation May Span Multiple Attempts

A logical write:

```text
Request ID = req-100
   |
   +-- attempt 1 -> timeout (server may have committed)
   |
   +-- attempt 2 -> success
```

If the recorder logs only the final successful attempt, it loses the fact that attempt 1 may already have produced side effects.

### 10.1. Record Both Levels

```json
{
  "logicalRequestId": "req-100",
  "attemptId": "req-100-a1",
  "method": "write",
  "outcome": "INFO",
  "idempotencyKey": "req-100"
}
```

### 10.2. Never Assume Retries Are Harmless

Retrying `counter = counter + 1` can increment twice. Retrying `register = uniqueValue` may be value-idempotent yet still alter ordering and side effects.

### 10.3. Checkers Must Understand Retry Semantics

Either model the **logical operation** using API-guaranteed retry semantics, or model each **network attempt** as a potential effect. Never collapse attempts blindly and assume exactly-once behavior.

---

## 11. `INFO` Status: Pending and Unknown Outcomes

Example:

```text
w1: invoke write(x=1)
w1: timeout -> info
r2: read(x) -> 1
```

This history **does not prove a bug**. `w1` may have committed while the response timed out.

Similarly:

```text
w1: invoke write(x=1)
w1: timeout -> info
r2: read(x) -> 0
```

does not prove `w1` failed; the write may not have committed, or may commit after the read within allowed semantics.

### 11.1. How Linearizability Checkers Handle Pending Writes

Checkers consider **possible completions** of uncertain operations—allowing a pending write either to take effect or not, consistent with invocation timing and model semantics—rather than picking one arbitrarily to force a failure.

### 11.2. `INFO` Does Not Excuse Every Bug

If an `ok` write completed before a non-overlapping read, a separate pending write may or may not explain the read value depending on keys, values, and timeline. Checkers can still discover genuine counterexamples.

---

## 12. Make Written Values Distinguishable

A register repeatedly written with `1`:

```text
write(1), write(1), read() -> 1
```

cannot reveal which write the read observed.

On dedicated test keys, write identifiable values:

```json
{
  "value": "writer-A-op-00015",
  "testRunId": "run-20261114-001",
  "sourceRevision": 15
}
```

### 12.1. Unique Values Aid Traceability

Reading `writer-A-op-00015` ties the observation to an exact write. For counters, sets, or multi-field documents, model the actual data type rather than forcing everything into a string register.

### 12.2. Revisions Must Carry Real Authority Semantics

A `revision` incremented in local Java client memory does not guarantee global order. If key-level ordering is required, revisions must be issued by the authority or a conditional-update protocol.

### 12.3. Avoid Production User Keys

Use isolated test namespaces/tenants, synthetic identifiers, and policy-compliant TTL cleanup—never touching real bookings or payments.

---

## 13. Normalize Histories Before Running Checkers

Pipeline:

```mermaid
flowchart TD
    A[Java clients + database responses] --> B[Raw invoke / completion logs]
    B --> C[Pair by unique operation ID]
    C --> D[Normalize value and outcome semantics]
    D --> E[Attach contract and key / transaction scope]
    E --> F[Validate clock / ordering evidence]
    F --> G[Consistency checker]
    G --> H[Witness / inconclusive / pass for observed run]
```

### 13.1. History Integrity Checks

- Every `invoke` has a unique ID.
- Every terminal event pairs with a matching ID.
- No invalid duplicate terminal states outside the protocol.
- `start <= end` within the same monotonic clock.
- Consistent value and result formatting.
- Complete client and session IDs.
- Zero unrecorded writes inside the test namespace.
- Error classifications match the API contract.
- Clock provenance is preserved.

### 13.2. Separate Measurement Failures from NoSQL Failures

A recorder dropping logs due to buffer overflow is not evidence of a database bug. Mark the history **incomplete** rather than reporting pass or fail on missing data.

---

# Part I — Verifying Consistency Models

## 14. Linearizability: Intuitive Idea

An object is **linearizable** if every completed operation can be assigned an **instantaneous linearization point** between its invocation and completion such that:

1. All operations appear to execute in a sequential order valid under the object's specification.
2. Whenever A completes before B starts, A precedes B.
3. Overlapping operations may be ordered in any way satisfying outcomes and constraints.

For a simple register:

```text
initial x = 0
write(x,1) -> ok
read(x)    -> 1
```

is valid.

```text
initial x = 0
write(x,1) -> ok
read(x)    -> 0
```

violates linearizability if the write completed before the read and no other write explains `0`.

### 14.1. Linearizability Does Not Mean "Every Replica Always Matches Instantly" Out of Scope

Examine the exact `read`/`write` operations and contracted object scope. If an API is published as eventual, **do not** run a linearizability checker on it and claim a product-contract bug.

---

## 15. Linearizability Counterexample for a Register

Assume initial `balanceView=0`:

| Operation | Start | End | Outcome |
| --- | ---: | ---: | --- |
| `W1: write(1)` | 10 | 20 | `ok` |
| `R1: read()` | 30 | 40 | `ok(0)` |

Because `20 < 30`, `W1` precedes `R1`. If the history on this key is complete with no other writes, `R1` should have returned `1`.

**Verdict:** Violates register linearizability under the stated assumptions.

### 15.1. Distinguish Replica State

If `R1` intentionally read an eventual secondary and the contract allows staleness, this history merely demonstrates that **that read path is not linearizable**, not that the engine broke its contract.

### 15.2. The Read Path Is Part of the Contract

A single database supports multiple read concerns and consistency options. Tests must record the exact per-request option rather than assuming behavior from the database brand name.

---

## 16. Overlapping Operations Can Be Valid

| Operation | Start | End | Outcome |
| --- | ---: | ---: | --- |
| `W1: write(1)` | 10 | 40 | `ok` |
| `R1: read()` | 20 | 30 | `ok(0)` |

`R1` can linearize at 25 and `W1` at 35. The register specification holds.

### 16.1. Why "Stale Read = Fail" Is Wrong

It ignores operation overlap. Linearizability **permits** a read overlapping a write to observe the pre-write state.

### 16.2. Other Writes May Explain It Too

If `W2` wrote `0` overlapping the read, `R1` returning `0` can still be valid even after `W1` completed; inspect the **entire history** and all valid orderings.

---

## 17. What Does a Linearizability Checker Do?

Conceptually, a checker receives:

- Operations with invocation/completion intervals and outcomes.
- A **sequential specification** of the object.
- Required precedence constraints.
- Pending/unknown operations that may or may not have applied.

It searches for a sequential ordering satisfying all constraints.

### 17.1. Backtracking Search

Conceptual pseudocode:

```text
search(state, remainingOperations, chosenOrder):
  if remainingOperations is empty:
    return SUCCESS with chosenOrder

  for op in operations eligible under precedence:
    if op is allowed by sequentialSpecification(state):
      nextState = apply(state, op)
      if search(nextState, remainingWithout(op), chosenOrder + op):
        return SUCCESS

  return FAILURE with conflicting constraints
```

`eligible` is not simply sorting by `end`. Checkers evaluate intervals, real-time precedence, session dependencies, and pending-operation choices.

### 17.2. Complexity

With high concurrency, valid interleavings explode combinatorially. Practical checkers partition by independent key where valid, prune equivalent states, and enforce time budgets.

### 17.3. What Does "No Valid Ordering Found" Mean?

If the checker completed exhaustively on a complete history with clear witness/assumptions, it is a model counterexample. If the checker hit a timeout, memory limit, or incomplete history, report **inconclusive** rather than guessing pass or fail.

---

## 18. Is Partitioning Histories by Key Always Safe?

Linearizability is compositional for independent objects: single-key registers can often be checked key by key.

However, for multi-key transactions:

```text
T1: transfer 100 from A to B
```

splitting A and B into completely independent checkers misses cross-key atomicity and balance invariants.

### 18.1. Match the Checker to the Object Boundary

- Single-key register: usually partitionable per key.
- Atomic counter: use a counter spec, not a register spec.
- Set membership: use a set spec.
- Compare-and-set: capture expected value, outcome, and state transition.
- Multi-key transaction: use transaction models and serialization graphs.
- CRDT: use merge and conflict-resolution specs.

### 18.2. "Each Key Is Linearizable" Does Not Imply Global Transaction Serializability

Complex multi-key transaction histories can violate isolation even when every single-key write is atomic.

---

## 19. CAS and Optimistic Concurrency

Compare-and-set (CAS) semantics:

```text
CAS(expected=4, new=5):
  if current value == 4:
      set to 5; return success
  else:
      return conflict / failure
```

### 19.1. What to Record

- Expected value/version.
- New value/version.
- Explicit success/failure semantics.
- Actual observed value/version if returned.
- Invocation and completion times.
- Key and consistency settings.

### 19.2. Test

Two clients concurrently issue CAS with the same expected version `4`:

```text
C1 CAS(4->5)
C2 CAS(4->6)
```

For an atomic CAS on the same object, **both cannot succeed** unless another operation in the history legitimately restored `4`.

### 19.3. The ABA Problem

If a register moves `A → B → A`, value-only CAS misses the intermediate change. When ABA prevention matters, guard on authoritative `revision`, `etag`, or fencing tokens rather than payload values alone.

---

## 20. Sequential Consistency Differs from Linearizability

**Sequential consistency** requires a single sequential order consistent with **each process/session's local operation order**, without necessarily preserving **real-time order across separate clients**.

### 20.1. Example

Client A:

```text
write(x=1) -> ok
```

Later, independent Client B executes:

```text
read(x) -> 0
```

If there is no shared process order between A and B and the spec promises only sequential consistency, a valid sequential order can place B's read before A's write—even though B started after A finished in wall time.

Linearizability forbids that ordering.

### 20.2. Watch Out for Out-of-Band Session Handoffs

If Client A sends a message to B after writing, and B reads upon receiving it, that causal link matters under causal consistency even across two clients. Never discard causal message edges.

### 20.3. Contracts Must Use Precise Terms

Some docs say "strong consistency" without defining a formal model; never assume that implies linearizability for every operation and transaction.

---

## 21. Read-Your-Writes (RYW) Within a Session

**Read-your-writes** guarantees that within a contracted session, after a confirmed write, subsequent reads observe that write's effect or a valid newer state per the model.

Example:

```text
Session S:
  W(x=version 8) -> ok
  R(x)           -> version 6
```

Without a valid intervening transition explaining version `6`, this is a counterexample under an RYW contract.

### 21.1. Key Requirements

- Preserve session identity across connections and retries.
- Compare versions within the same object epoch.
- Ensure the read used the contracted consistency scope.
- Check whether another writer wrote an older payload under a **newer** version.

### 21.2. Never Test RYW by Comparing Static Payloads Alone

If the session writes `"A"` and another client validly writes `"B"`, the session reading `"B"` still satisfies RYW visibility/order. A read need not return `"A"` forever.

### 21.3. Session Tokens

Some engines require passing a session token or logical clock. Tests must propagate that token across calls when verifying the session contract.

---

## 22. Monotonic Reads

**Monotonic reads** guarantee that reads within a session never step backward to an older state than one already observed, according to valid object version/order.

```text
S reads x@rev=10
S reads x@rev=8    -> suspicious / violation if model guarantees monotonic reads
```

### 22.1. Versions Must Share the Same Lineage

If a database restores an old snapshot and begins a **new epoch**, comparing `rev=10` and `rev=8` may not reflect linear lineage. Document restore/failover semantics explicitly.

### 22.2. Caches and Replicas

If a client reads first from primary and then from a lagging replica within the same session, monotonic reads can break unless drivers, tokens, or routing preserve it.

### 22.3. Do Not Apply Across Separate Sessions

Two independent clients reading `10` and `8` do not violate per-session monotonic reads.

---

## 23. Monotonic Writes

**Monotonic writes** ensure writes issued within the same session are applied in session order within the contracted scope.

Example:

```text
Session S:
  write status=PENDING -> ok
  write status=CONFIRMED -> ok
```

Replicas must not end up observing `PENDING` as the session's latest mutation when this guarantee applies, unless a newer valid write reverted it.

### 23.1. Testing

Record per-operation sequences, completion statuses, and observed revisions across replicas; inject lag, retries, and reconnects to ensure writes are never reordered.

### 23.2. ACKs vs. Applied Order

An ACK from one coordinator does not automatically mean every replica applied mutations in order. Measure promised observable semantics rather than inferring from internals.

---

## 24. Writes-Follow-Reads

A session reads a state and then writes based on it:

```text
Session A:
  read x@rev=10
  write y that depends on x@rev=10
```

**Writes-follow-reads** preserves the causal dependency between the observed read and the subsequent write per formal definition.

### 24.1. Why It Matters

A user sees that a booking is paid and confirms issuing an invoice. If the invoice write propagates downstream before the payment state it depended on, consumers observe broken causality.

### 24.2. Never Confuse Causal Ordering with Atomic Transactions

Writes-follow-reads and causal ordering do not make two separate record updates an atomic multi-record transaction.

---

## 25. Causal Consistency

Operation \(b\) causally depends on \(a\) when, for instance:

- They follow program order within one session.
- A session reads the effect of \(a\) and then writes \(b\).
- Dependency propagates via messages/events.
- By transitive closure of the above.

Causal consistency requires observers to see states respecting causal order within the model's scope.

### 25.1. Example

```text
A: create comment C
B: reads C
B: create reply R referring to C
```

If another client sees reply `R` before comment `C` in a context guaranteeing causal visibility, that is a counterexample.

### 25.2. Concurrent Operations Lack Causal Order

Two independent users posting comments without observing each other may appear in different orders across replicas depending on the model. Never confuse causal consistency with global total order.

### 25.3. Record Dependency Edges

If a history logs timestamps without logging that B read C before creating R, checkers miss the real causal edge.

---

## 26. Consistent Prefix

A **consistent-prefix** guarantee states that observers never see an out-of-order prefix: if updates follow a defined order, clients never see a later update without earlier updates within the guaranteed stream/order scope.

Ordered sequence example:

```text
e1: Order created
e2: Payment confirmed
e3: Shipment scheduled
```

An observer seeing `e3` before `e2` violates consistent prefix if that consumer/query is promised prefix consistency for that sequence.

### 26.1. Prefix Order Must Be Scoped

If events span multiple partitions without global ordering, you cannot demand a global consistent prefix by client wall-clock time. State the exact stream, partition, or causal scope.

### 26.2. CDC and Log Consumers

Per-partition ordering in a consumer does not imply global ordering across an entire Kafka topic or NoSQL cluster. Checkers must use the matching scope.

---

## 27. Eventual Consistency Is a Convergence Property

Common definition: once **new writes stop** and sync conditions hold, replicas eventually converge to a consistent state.

### 27.1. Finite Tests Cannot Prove Eventual Consistency Forever

Running for 5 minutes and seeing replicas match only proves **convergence occurred in that run**. It cannot prove convergence across all future schedules and faults.

### 27.2. Violations Can Still Be Caught Under Stronger Contracts

If a product promises "at most 5 seconds staleness when healthy," reading stale data after 30 seconds violates **bounded staleness** once timestamps, preconditions, and scope are verified.

### 27.3. Quiescence Scenario

```text
Stop all writers
Record known final revision
Wait while system is healthy
Repeatedly read every supported replica/region
```

Measure **time to convergence** and stale-read ratios over time. On exceeding committed operational deadlines, report a deadline breach—never claim "eventual consistency is mathematically broken" simply because an arbitrary short timer expired.

---

## 28. Bounded Staleness

Bounded staleness bounds lag by:

- **Time** \(T\): reads are no older than a defined time window.
- **Versions / operations** \(K\): reads lag by at most \(K\) updates.
- Or both per product semantics.

### 28.1. How to Verify

You need:

1. Trustworthy commit timestamps or version sequences.
2. Exact service bounds and resource scope.
3. Read timestamps/versions per policy.
4. Clock uncertainty bounds if measuring time across hosts.
5. Valid apply/visibility points under async replication.
6. Explicit outage/disconnection exclusions if specified in the contract.

### 28.2. Do Not Infer Bounds from p99 Replication Lag

A p99 replica lag metric is an operational aggregate, not proof every single read met the bound. Verify per operation or via rigorous methodology.

### 28.3. `lagSeconds=0` Is Not Proof of Linearizability

Metrics have coarse granularity, reporting delays, and races. A read can still return stale data while a dashboard displays `0`.

---

## 29. Transactional Serializability

**Serializability** requires a transaction history to produce outcomes equivalent to some serial execution of those transactions per transaction specs.

Unlike **strict serializability**, serializability does not automatically preserve real-time order between non-overlapping transactions.

### 29.1. Atomicity Differs from Serializability

A transaction can update two records atomically while still exhibiting anomalies with concurrent transactions if isolation is weaker than serializable.

### 29.2. Checking with Transaction Histories

Each transaction needs:

```text
TID
read set (key, observed version/value)
write set (key, new value)
begin / commit / abort outcome
session / timestamps
```

Checkers build **dependency/serialization graphs** and detect cycles or anomalies per model. Single-key read/write logs alone cannot prove serializability.

### 29.3. Strict Serializability

Combines serializability with real-time ordering across transactions. A system promising "serializable transactions" does not automatically promise "strict serializability" unless real-time order is documented.

---

## 30. Write Skew: A Transactional Counterexample

Invariant: at least one doctor must stay on call.

```text
A_oncall = true
B_oncall = true
```

Two transactions:

```text
T1:
  read A=true, B=true
  write A=false
  commit

T2:
  read A=true, B=true
  write B=false
  commit
```

Both read the initial state and modify disjoint keys, producing:

```text
A_oncall=false
B_oncall=false
```

When both commit from those reads, this is classic **write skew**, matching no valid serial execution of the invariant check. Snapshot isolation permits this anomaly depending on implementation.

### 30.1. Why Per-Key Checks Miss It

Each write to A and B is individually atomic; the violation stems from the **cross-transaction relationship between read sets and write sets**.

### 30.2. Tests Require Concurrent Barriers

If `T1` commits before `T2` reads, `T2` sees `A=false` and refuses to clear `B`. Force real overlap between reads and writes to expose the anomaly.

---

## 31. Dirty Reads, Non-Repeatable Reads, and Phantoms

Three classic isolation anomalies:

| Anomaly | Description | Required History |
| --- | --- | --- |
| Dirty read | Reading data written by an uncommitted transaction that later aborts | Transaction commit/abort outcomes |
| Non-repeatable read | Re-reading the same row within one transaction sees changes from concurrent commits | Read sets and transaction boundaries |
| Phantom | Repeating a predicate query within one transaction returns different rows due to concurrent writes | Predicates, result IDs, transaction boundaries |

### 31.1. Never Judge Mechanically by Level Names

Isolation labels like "read committed," "snapshot," and "serializable" vary in detail across engines—especially across partitions. Model against the **official specification of your exact version and configuration**.

### 31.2. Never Run Unbounded Scans in Production

Test phantom/predicate reads on controlled isolated datasets so scans do not trigger dangerous production load.

---

## 32. Lost Updates and Compare-and-Set

Suppose:

```text
x=0

C1 reads x=0
C2 reads x=0
C1 writes x=1
C2 writes x=1
```

If business logic expected two increments, the answer should be `2`; unguarded client-side read-modify-write yields `1`.

### 32.1. Separate Storage Contracts from Application Bugs

Two `PUT(x, 1)` calls are completely **linearizable** and `1` is valid under a register spec. The bug is how the app modeled an increment. Use `INCR`, conditional updates, or transactions and verify against a **counter specification**.

### 32.2. Tests Must Model the Intended Operation

Do not label every lost update in client read-modify-write as a key-value linearizability bug. Define the business operation contract and enforce CAS/transactions where required.

---

## 33. CRDTs and Other Convergent Models

Some distributed NoSQL systems provide conflict-free replicated data types and merge rules (e.g., G-Counter, PN-Counter, OR-Set) so replicas converge despite concurrent updates.

### 33.1. Check Merge Semantics, Not Last-Write-Wins Registers

Two clients adding distinct elements to a set may temporarily see differing subsets before converging to the union per CRDT semantics.

### 33.2. Never Apply Linearizability Expectations to Eventual CRDTs

When an API promises only eventual convergence and conflict-free merges, a linearizability checker flags permitted stale reads. Instead verify:

- Eventual convergence after quiescence.
- Associativity, commutativity, and idempotence of merges per type.
- Zero lost protocol-accepted updates.
- Preservation of authorization and business invariants.

### 33.3. CRDTs Do Not Solve Every Business Rule

"Sell this single car to at most one buyer" cannot be enforced safely via eventual merges alone; it requires an authoritative reservation protocol.

---

## 34. Read Models, Caches, Search, and Canonical Stores

An application stack may look like:

```text
Booking service -> canonical NoSQL
       |
       v
CDC / outbox
       |
       +--> Redis cache
       +--> DynamoDB customer view
       +--> OpenSearch search index
```

### 34.1. Each Read Path Has Its Own Contract

- Canonical reads/writes may require strong consistency.
- Redis cache has TTLs and invalidations.
- DynamoDB projections have replication lag.
- OpenSearch queries have refresh delays.

Never test all three paths against one linearizability assumption when product contracts differ.

### 34.2. End-to-End Reconciliation

If the API promises `"After updating a booking, booking details reflect changes immediately,"` it may route detail reads to the canonical path or pass version tokens. When search listings lag, define a dedicated freshness SLO.

### 34.3. Histories Must Tag the Source Path

A record:

```json
{
  "operation": "GET /bookings/1001",
  "route": "canonical-primary",
  "consistencyContract": "ryw-session",
  "observedRevision": 32
}
```

differs from:

```json
{
  "operation": "GET /search/bookings",
  "route": "opensearch-index",
  "consistencyContract": "eventual-with-monitoring",
  "observedRevision": 29
}
```

If API responses hide the route, instrument the test harness or upstream traces to attribute the exact consistency path.

---

## 35. Document the Model Contract Before Collecting Histories

A test specification might state:

```yaml
testName: booking-single-key-consistency
resource: dedicated-test-collection
operationModel: atomic-register
initialValue: "init-0"
scope: one-key
clients: 8
writeAcknowledgment: documented-per-request
readConsistency: documented-per-request
readRoute: explicit
historyClock: single-JVM-monotonic
unknownWriteHandling: may-or-may-not-have-taken-effect
faults:
  - replica-lag
  - leader-failover
expectedModel: linearizability
```

**This is a sample test-harness spec**, not native configuration for a NoSQL engine.

### 35.1. Contracts Change per Test

If you switch to `readPreference=secondary`, update the expected model accordingly. Never hard-code `expectedModel: linearizable` across all topologies and queries.

### 35.2. Never Use "Strong" Without Defining It

Specify `single-object linearizability`, `per-session RYW`, `bounded-staleness 5s`, `transaction serializability`, or `eventual convergence after quiescence` matching actual published guarantees.

---

# Part II — Designing Workloads with Trustworthy Histories

## 36. Choose the Test Object and Operation Set

Start with a simple object:

```text
Key: test-run-123/register-x
Initial value: "init"
Operations:
  read()
  write(uniqueValue)
  compareAndSet(expected, newValue)
```

Once single-register tests are solid, expand to:

- Atomic counters.
- Unique reservations.
- Sets/maps.
- Multi-document transactions.
- Materialized views.
- Cross-region sessions.
- CDC/search projections.

### 36.1. Separate Model Types

Do not mix `INCR`, `PUT`, and `DELETE` into a history analyzed by a checker that understands only register writes. Build a sequential spec covering every operation in the history.

### 36.2. Emit Distinguishable Write Values

Combine `runId + clientId + localSequence` plus server revisions where available. Unique values pinpoint which write each read observed.

---

## 37. Create Genuine Concurrency, Not Just Many Threads

20 Java threads serialized behind one global lock run sequentially and rarely expose concurrency bugs.

### 37.1. Synchronize Starts

Use `CountDownLatch` / `CyclicBarrier` to release waves of requests simultaneously.

### 37.2. Vary Overlap Patterns

- Write–write overlap.
- Write–read overlap.
- Read–read overlap.
- CAS–CAS overlap.
- Multi-key transactions with cyclic dependencies.
- Client reconnects and failovers mid-operation.

### 37.3. Do Not Let Overload Mask Bugs

Overloading the system so most requests time out fills the history with `info` events, leaving insufficient evidence. Sweep across low, moderate, and near-limit loads rather than only peak QPS.

---

## 38. Clients, Sessions, and Causal Messages

A harness layout:

```text
Controller
  |
  +-- Client A, Session S-A
  +-- Client B, Session S-B
  +-- Client C, Session S-C
  |
  +-- Fault controller (separate)
  |
  +-- History collector
```

### 38.1. Session Identity

When driver pools open new connections while the engine tracks sessions via tokens, preserve the token. If a session resets, the checker must not assume session guarantees survive across the reset.

### 38.2. Cross-Client Barriers

Example:

```text
Client A: write x=1 -> ACK
Client A: send token "write-done"
Client B: receives token
Client B: read x
```

This message establishes an unambiguous causal edge even when host clocks drift.

### 38.3. Never Let Barriers Mutate the System Under Test

Route barriers over an out-of-band control channel logged for the checker; never use another write to the test object itself as a barrier.

---

## 39. Record Both Load and Fault Timelines

History tests need operational context:

```text
00:00 Start workload
00:30 Delay network to replica B
01:00 Disconnect replica B
01:15 Leader failover
02:00 Reconnect replica B
02:15 Quiesce writes
03:00 Stop workload
```

This is an illustrative timeline.

### 39.1. Fault Events Differ from Read/Write Operations

Record events such as:

```json
{"type":"nemesis","action":"partition","target":"replica-B"}
```

Capture when the fault **actually took effect**, not only when the controller issued it.

### 39.2. Test Under Multiple Failure Modes

Consistency bugs often emerge only when retries coincide with elections or when a replica rejoins after a log gap. Repeat tests across failure phases.

### 39.3. Safety Does Not Depend on Throughput

A short history containing a clean counterexample is worth more than 10 million uncontended successful reads—provided you verified the recorder itself had no bugs.

---

## 40. Persist Histories Without Losing Events

Choose reliable recording:

- Append-only JSON Lines.
- Local files or a protected collector.
- Every record tagged with `runId` and `opId`.
- Bounded flushing/batching.
- Checkpoints and checksums on artifacts.
- Never block hot paths excessively or drop entries silently.
- Policy-driven rotation and retention.

### 40.1. Be Careful with Asynchronous Logging

If `invoke` and `ok` sit in an in-memory queue lost when the JVM crashes, the history disappears right at the critical moment. Prefer durable event capture on targeted runs, or flag `historyIncomplete=true` if any entries drop.

### 40.2. Performance Trade-Offs

`fsync`ing every operation can distort timing; use bounded backpressure and controlled instrumentation rather than pretending logging overhead is zero.

### 40.3. Never Log Credentials or PII

Histories contain values and routes that may be sensitive. Use synthetic data, redact connection strings, and enforce access controls and retention.

---

## 41. Practical History Artifact Format

Example of a paired operation record:

```json
{
  "runId": "correctness-20261114-001",
  "opId": "a-00012",
  "logicalRequestId": "req-12",
  "attemptId": "req-12-1",
  "clientId": "client-a",
  "sessionId": "session-a",
  "threadId": 42,
  "kind": "CAS",
  "object": "register-x",
  "argument": {
    "expectedVersion": 5,
    "newValue": "op-a-12"
  },
  "result": {
    "casApplied": true,
    "version": 6
  },
  "startNanos": 510000,
  "endNanos": 590000,
  "outcome": "OK",
  "consistency": {
    "readMode": "configured",
    "writeAck": "configured",
    "route": "configured"
  },
  "clockDomain": "single-jvm-harness"
}
```

### 41.1. Separate Test Values from Production Identifiers

An `opId` may be retained for debugging, whereas production transaction IDs carry privacy rules. Prefer isolated test namespaces with synthetic data.

### 41.2. `startNanos` and `endNanos` Are Not Wall Time

They establish ordering within **one clock domain**, while `Instant`/ISO timestamps align operational timelines subject to clock uncertainty.

---

## 42. Controlled Network and Node Fault Injection

Useful fault types:

- Delay, jitter, and packet loss toward a replica.
- Severing connectivity between node groups.
- Restarting a node.
- Triggering controlled elections/failovers via supported mechanisms.
- Throttling disk or network IO.
- Stopping/restarting CDC consumers.
- Delaying replication.
- Timing out clients right after sending requests.
- Triggering shard rebalancing or movement.
- Simulated regional failover in test environments.

### 42.1. Fault Injection Alone Is Not Proof It Triggered

Verify the fault actually engaged: which routes broke, which replica disconnected, whether clients rerouted, and how the cluster recovered.

### 42.2. Never Run Disruptive Faults in Production Arbitrarily

Run them in approved labs, staging, or chaos environments with blast-radius limits and rollback plans. Production canaries require strict change/incident controls.

### 42.3. Account for Background Operations

Compaction, repair, index builds, TTL sweeps, and resharding shift latency and replica visibility. Log them on the fault/context timeline to explain anomalies accurately.

---

## 43. Structure of a Testing Campaign

An iterative campaign:

1. Initialize dedicated test keys/collections.
2. Verify initial values and versions.
3. Start the history recorder.
4. Launch concurrent workers.
5. Inject a predefined fault.
6. Observe retries, timeouts, and session behavior.
7. Heal the fault.
8. Continue reads/writes briefly.
9. Quiesce writes for convergence checks.
10. Stop workers and flush history.
11. Validate history integrity.
12. Run the checker against the declared model.
13. Save minimized witnesses or mark `inconclusive`.
14. Collect relevant server metrics and traces.
15. Clean up test resources through authorized channels.

### 43.1. Run Multiple Seeds

Concurrency bugs depend on timing; reusing one seed ensures reproducibility, while sweeping multiple seeds explores new interleavings.

### 43.2. Passing Iterations Are Not a Formal Proof

Passing across observed histories provides empirical evidence, not a mathematical proof over all possible distributed schedules.

---

## 44. Criteria for Selecting a Test Keyspace

Test data should:

- Have a verified initial state.
- Be unreachable by production writers.
- Have isolated ACL/tenant scope.
- Support safe post-test cleanup.
- Span multiple shards/replicas where needed.
- Support both single-object and multi-key tests.
- Allow route inspection where possible.
- Carry unique values distinguishing every write.

### 44.1. Watch for False Sharing

If multiple logical keys map to the same physical shard, contention alters timing; this does not invalidate tests, yet topology should be recorded.

### 44.2. Avoid Short-TTL Keys in Register Tests Unless TTL Is Modeled

If a key expires mid-test, a basic checker sees a phantom reset to null. Either disable TTLs or model expiry explicitly as a transition.

---

## 45. Classifying Test Verdicts

Outcomes go beyond `PASS`/`FAIL`:

| Verdict | Meaning |
| --- | --- |
| **Model-compatible for observed history** | Checker found a valid ordering matching observed data |
| **Counterexample found** | History cannot fit the model under stated assumptions |
| **Inconclusive: incomplete history** | Dropped events or external writers outside harness |
| **Inconclusive: ambiguous outcomes** | Unknown writes leave outcome undetermined |
| **Inconclusive: checker timeout** | Search exceeded budget before finishing |
| **Invalid test contract** | Mismatched model or consistency settings |
| **Operational failure** | Failed to generate workload, inject fault, or connect |
| **Business invariant failure** | App violated business rules even if DB contract held |

### 45.1. A Counterexample Needs a Witness

Save the minimal subset of operations explaining the contradiction along with configs, routes, fault timelines, and assumptions. Logging only `LinearizabilityViolationException` makes triage nearly impossible.

### 45.2. Tests Do Not Automatically Assign Blame Between Vendor and App

Root causes can sit in middleware/caches, driver defaults, retries, dropped session tokens, clock skew, buggy checkers, or database engines. Investigate before assigning blame.

---

# Part III — Java 17: Collecting and Analyzing Histories

## 46. Java 17: Recording `invoke` and Responses from One JVM

A **test harness** wraps NoSQL driver calls through an interface, logging timestamps immediately before invocation and upon reply. This example uses standard Java only, assuming no specific database driver.

```java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicLong;

public final class HistoryRecorder {
    enum Outcome { INVOKE, OK, FAIL, INFO }

    record Reply(String value, Long revision) {}

    record Event(
        String opId,
        String clientId,
        String sessionId,
        Outcome outcome,
        String operation,
        String key,
        String argument,
        String result,
        Long revision,
        long monotonicNanos,
        String errorClass
    ) {}

    private final String runId = UUID.randomUUID().toString();
    private final AtomicLong sequence = new AtomicLong();
    private final ConcurrentLinkedQueue<Event> events =
        new ConcurrentLinkedQueue<>();

    public Reply record(
            String clientId,
            String sessionId,
            String operation,
            String key,
            String argument,
            Callable<Reply> call
    ) throws Exception {
        String opId = runId + "-" + sequence.incrementAndGet();

        events.add(new Event(
            opId, clientId, sessionId,
            Outcome.INVOKE, operation, key,
            argument, null, null,
            System.nanoTime(), null
        ));

        try {
            Reply reply = call.call();

            events.add(new Event(
                opId, clientId, sessionId,
                Outcome.OK, operation, key,
                argument, reply.value(), reply.revision(),
                System.nanoTime(), null
            ));

            return reply;

        } catch (Exception error) {
            // Conservative: a remote write may already have committed.
            events.add(new Event(
                opId, clientId, sessionId,
                Outcome.INFO, operation, key,
                argument, null, null,
                System.nanoTime(),
                error.getClass().getSimpleName()
            ));
            throw error;
        }
    }

    public List<Event> snapshot() {
        return List.copyOf(events);
    }
}
```

### 46.1. Usage Example

Assuming `adapter.write()` wraps a real test driver:

```java
var recorder = new HistoryRecorder();

recorder.record(
    "client-A", "session-A",
    "WRITE", "test/register-x", "value-A-1",
    () -> adapter.write("test/register-x", "value-A-1")
);
```

`adapter` is an **illustrative stub**; `write` must return a `HistoryRecorder.Reply`. Real implementations must also distinguish ACKs, revisions, and semantic error classes.

### 46.2. Why Are Exceptions Conservatively Recorded as `INFO`?

An exception after sending a request rarely proves the server did not commit. Adapters may classify errors **proven to have zero effect** (like client validation or precondition failure) as `FAIL`; otherwise `INFO` prevents the checker from overlooking a committed write.

### 46.3. Limitations of This Illustrative Code

- In-memory queues lose events if the JVM crashes.
- Lacks durable storage, flushing, and checksums.
- Omits `attemptId`, retry counts, and per-request consistency options.
- `System.nanoTime()` is comparable only within **one clock domain**, never across independent JVMs.
- Unbounded memory growth across millions of operations.
- Lacks business-data/PII redaction and route metadata.

For longer runs, use an append-only collector with drop detection and backpressure.

---

## 47. Java: Generating Intentional Concurrent Operations

Spawning threads is pointless if operations execute sequentially. Use a barrier to maximize overlap:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ConcurrentWriteBatch {

    interface Register {
        HistoryRecorder.Reply write(
            String key, String value) throws Exception;
    }

    static void run(
            HistoryRecorder recorder,
            Register register) throws Exception {

        int count = 8;
        ExecutorService pool = Executors.newFixedThreadPool(count);
        CountDownLatch ready = new CountDownLatch(count);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<?>> futures = new ArrayList<>();

            for (int i = 0; i < count; i++) {
                final int client = i;

                futures.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();

                    recorder.record(
                        "client-" + client,
                        "session-" + client,
                        "WRITE",
                        "test/register-x",
                        "value-" + client,
                        () -> register.write(
                            "test/register-x",
                            "value-" + client
                        )
                    );

                    return null;
                }));
            }

            ready.await();
            start.countDown();

            for (Future<?> task : futures) {
                task.get();
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
```

### 47.1. Practical Notes

- Match client/session counts to driver concurrency limits.
- Interleave readers and CAS operations alongside writes.
- Never wrap `register.write` in a global lock if testing concurrency.
- Run across multiple seeds, durations, and failure windows rather than once.
- Make written values unique per write.
- Use isolated test keyspaces, never production data.

---

## 48. Java 17: Small Single-Register Linearizability Checker

A proper checker goes beyond "stale read = fail" by exploring valid linearization orders for overlapping operations.

This example implements **bounded backtracking** for a register supporting only `READ` and `WRITE`. **Mandatory preconditions:**

- Single key with known initial value.
- Every input operation **completed successfully**; zero `INFO`/pending operations.
- No external writes or TTL expirations outside the history.
- Timestamps originate from one monotonic clock.
- `READ` returns the exact register value at its linearization point.
- Maximum 16 operations to bound search cost.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class TinyRegisterChecker {
    enum Kind { READ, WRITE }

    record Op(
        String id,
        Kind kind,
        String writeValue,
        String readValue,
        long startNanos,
        long endNanos
    ) {
        Op {
            if (endNanos < startNanos) {
                throw new IllegalArgumentException("Invalid interval");
            }
        }
    }

    record SearchState(long usedMask, String value) {}

    static boolean compatible(
            List<Op> operations,
            String initialValue) {

        if (operations.size() > 16) {
            throw new IllegalArgumentException(
                "Maximum 16 operations in teaching example"
            );
        }

        long fullMask = (1L << operations.size()) - 1;
        Set<SearchState> knownImpossible = new HashSet<>();

        return dfs(
            operations, 0L, fullMask,
            initialValue, knownImpossible
        );
    }

    private static boolean dfs(
            List<Op> ops,
            long used,
            long full,
            String value,
            Set<SearchState> impossible) {

        if (used == full) {
            return true;
        }

        SearchState state = new SearchState(used, value);
        if (impossible.contains(state)) {
            return false;
        }

        for (int i = 0; i < ops.size(); i++) {
            long bit = 1L << i;
            if ((used & bit) != 0L) {
                continue;
            }

            Op candidate = ops.get(i);
            if (!predecessorsDone(ops, used, i)) {
                continue;
            }

            String nextValue = value;

            if (candidate.kind() == Kind.READ) {
                if (!Objects.equals(
                        candidate.readValue(), value)) {
                    continue;
                }
            } else {
                nextValue = candidate.writeValue();
            }

            if (dfs(
                    ops, used | bit, full,
                    nextValue, impossible)) {
                return true;
            }
        }

        impossible.add(state);
        return false;
    }

    private static boolean predecessorsDone(
            List<Op> ops, long used, int chosen) {

        Op current = ops.get(chosen);

        for (int j = 0; j < ops.size(); j++) {
            if (j == chosen || (used & (1L << j)) != 0L) {
                continue;
            }

            Op other = ops.get(j);

            // A fully completed operation before this starts
            // must be placed earlier in the linearization.
            if (other.endNanos() < current.startNanos()) {
                return false;
            }
        }

        return true;
    }

    public static void main(String[] args) {
        var invalid = List.of(
            new Op("w1", Kind.WRITE, "1", null, 10, 20),
            new Op("r1", Kind.READ, null, "0", 30, 40)
        );

        var validOverlap = List.of(
            new Op("w1", Kind.WRITE, "1", null, 10, 40),
            new Op("r1", Kind.READ, null, "0", 20, 30)
        );

        System.out.println(compatible(invalid, "0"));
        System.out.println(compatible(validOverlap, "0"));
    }
}
```

### 48.1. Why Not Sort by End Time?

A read completing before a write finishes can still have **started while the write was in flight**. Because their intervals overlap, the read can linearize ahead of the write.

### 48.2. Why Backtracking?

One candidate permutation of overlapping ops might fail while another succeeds. The checker searches for the existence of *at least one* valid ordering rather than testing one arbitrary ordering.

### 48.3. Do Not Use This Checker for `INFO` Operations

A timed-out write may have applied. Dropping it from the history produces false positives. Production checkers must explore **possible completions** per protocol.

### 48.4. Do Not Use This Checker for Transactions

Single-key `READ`/`WRITE` logs cannot verify multi-key transaction serializability; switch both the sequential specification and the history representation.

### 48.5. Scope of Results

`true` means **this specific history is linearizable** under the model. `false` is a counterexample only if all measurements and assumptions hold. Neither is a proof over all possible executions.

---

## 49. Java: Checking Monotonic Reads via Per-Session Revisions

When a datastore exposes **monotonic, comparable, per-key, same-epoch** revisions, you can check a strong necessary condition for monotonic reads:

```java
import java.util.List;

public final class MonotonicReadHistoryCheck {

    record Read(String key, long revision) {}

    static void verify(List<Read> sessionReads) {
        long latest = Long.MIN_VALUE;
        String key = null;

        for (Read observation : sessionReads) {
            if (key == null) {
                key = observation.key();
            }
            if (!key.equals(observation.key())) {
                throw new IllegalArgumentException(
                    "This example checks one key"
                );
            }

            if (observation.revision() < latest) {
                throw new AssertionError(
                    "Revision regressed from " +
                    latest + " to " + observation.revision()
                );
            }
            latest = observation.revision();
        }
    }
}
```

### 49.1. Not a Universal Checker

This works only when revisions come from the **authority**, carry monotonic semantics, and do not reset across restores/failovers. Higher versions also do not prove all causal dependencies are visible.

### 49.2. Session Order

The supplied list must reflect **sequential reads within the session**, not an arbitrary sort across timestamps from multiple clocks.

### 49.3. Catches Observed Regressions Only

It does not catch every RYW or causal violation; use dedicated checkers for those models.

---

# Part IV — Mapping to Specific NoSQL Read/Write Paths

## 50. MongoDB: `readConcern`, `writeConcern`, and Routing

When recording MongoDB histories, capture:

```text
topology: standalone/replica set/sharded
readConcern: local/majority/linearizable/snapshot if available
writeConcern: w:1/majority and ACK/durability settings
readPreference: primary/secondary/nearest...
session/transaction configuration
target shard/replica if observable
```

### 50.1. Do Not Assume `majority` Always Means Linearizable

Read and write concerns have distinct scopes. Single-document linearizable reads require specific configuration and primary routing; never run a linearizability checker against a secondary read promised only stale or different majority semantics.

### 50.2. Testing Session Consistency

Maintain the same MongoDB `ClientSession` when testing causal session guarantees. If the application creates a fresh session per operation, do not expect per-session RYW.

### 50.3. Testing Failover

Log writes that ACK or time out during elections, then read from the new primary. Avoid assuming `timeout == fail` when outcomes are uncertain.

### 50.4. Multi-Document Transactions

Record full read sets, write sets, and start/commit/abort outcomes; single-document register checkers cannot validate multi-document transactions.

---

## 51. Cassandra: Consistency Levels and LWT

To interpret a Cassandra history, capture:

- Replication factor and datacenter topology.
- Per-request read/write consistency level (`CL`).
- Partition key and coordinator.
- Client timestamps if supplied.
- `LWT` / serial consistency when using conditional updates.
- Replicas contacted via tracing where available.
- Repair, tombstone, and failover timelines.

### 51.1. \(R + W > N\) Alone Is Not Sufficient Proof

Quorum overlap aids reasoning but does not automatically make last-write-wins timestamp conflicts and concurrent writes linearizable. Account for engine version, configuration, and operation type.

### 51.2. LWT vs. Unconditional Writes

CAS/LWT follows different semantics from standard writes. When testing atomic CAS, use the LWT protocol consistently rather than mixing differing guarantee paths without modeling them.

### 51.3. Tombstones and TTLs

Keys disappearing via TTL/deletes or lagging replicas produce different histories. If TTL runs during the test, model expiration as a transition or exclude it from the workload.

---

## 52. DynamoDB: Base Table Reads vs. GSI Reads

Histories should capture:

```text
GetItem / Query / Scan / TransactGetItems / TransactWriteItems
base table / local secondary index / global secondary index
ConsistentRead where API permits
region and global tables configuration
conditional/transaction success semantics
request retries and throttling
```

### 52.1. Never Expect Strong Reads on a GSI

Strongly consistent reads on supported base tables/LSIs differ from Global Secondary Indexes (eventually consistent). A GSI returning stale data right after a base-table write matches the GSI contract.

### 52.2. Conditional Writes

Use deterministic CAS/conditional models with explicit return outcomes. If two requests with the same expected version both report success without an intervening change, investigate atomicity and driver logic.

### 52.3. Multi-Region

For Global Tables, document table type, region, replication mode, and published guarantees. Never extrapolate single-region strong guarantees across regions.

### 52.4. Streams Are a Separate Async Path

DynamoDB Streams consumers observe item changes with different ordering and lag from `GetItem`; test them against stream contracts.

---

## 53. Redis: Command Atomicity, Replication, and Cache Freshness

A Redis command on a single server executes atomically within that server, yet:

- Replicas can lag.
- Durability of ACKs across failover depends on persistence and replication modes.
- Redis Cluster shards keys into hash slots.
- TTLs and evictions mutate state outside harness writes.
- Caches typically define separate staleness/freshness contracts.

### 53.1. Three Distinct Tests

1. Atomicity of `INCR` when concurrent clients update one key.
2. Session consistency when reading primary vs. replicas.
3. Whether ACKed writes survive failover/crash under the configured durability contract.

### 53.2. Do Not Assume `WAIT` Creates Absolute Consensus

Replication acknowledgments and linearizable durable commits under arbitrary failures are different properties. Consult docs for your Redis version and deployment.

### 53.3. Disable TTL / Eviction for Register Tests Where Possible

If keys vanish silently, a `READ/WRITE`-only checker reports false violations. Either disable TTL/eviction or model expiration explicitly.

---

## 54. Azure Cosmos DB: Record Consistency Modes and Session Tokens

Supported consistency levels in Cosmos DB include:

- Strong.
- Bounded staleness.
- Session.
- Consistent prefix.
- Eventual.

Available options, regional behavior, and failover impacts depend on account settings and API.

### 54.1. Session Tokens

To test session-scoped RYW across multiple requests or client instances, propagate the session token accurately. Dropping the token forces the test to demand stronger guarantees than the contract provides.

### 54.2. Bounded Staleness

Configure \(K, T\) matching the contract, rely on authoritative server versions/timestamps, and account for clock uncertainty rather than comparing arbitrary local `Instant.now()` calls.

### 54.3. Multi-Region

Record read/write regions, account settings, and failover events. "Stale" observations carry different semantics depending on request mode and region.

---

## 55. OpenSearch / Elasticsearch: `GET` Differs from Search Visibility

Search engines can accept document writes before documents become searchable due to refresh/indexing pipelines.

### 55.1. Distinguish Paths

- Document `GET`.
- Search queries.
- Queries through an alias.
- Searches hitting replica shards.
- Read models updated via CDC/outbox.

### 55.2. Freshness Contracts

If an API promises search visibility within 3 seconds, measure `source commit -> target applied -> index refreshed -> query observed`. A stale search after 1 second fits the SLO; stale after 20 seconds when preconditions hold violates the SLO.

### 55.3. Never Use "Immediate `GET`" to Claim "Immediate Search"

Both APIs have distinct visibility semantics, including version-dependent refresh and consistency options.

### 55.4. Alias Cutovers

When swapping index generations, log alias version and source revision so records from separate timelines are not checked as one register.

---

## 56. Multi-Region Architectures and Read Models

A Java API may read from:

```text
Region A -> canonical write/read
Region B -> async replica
Redis L1/L2 -> cache
OpenSearch -> search result
```

### 56.1. Each Path Needs Its Own Contract

Even under the same endpoint `/bookings/{id}`, flags, tenants, or regions can route to different backends. Tag routes and consistency settings in harnesses or traces.

### 56.2. Strong Canonical, Eventual Projections

Stale reads from a search projection do not prove the canonical DB is inconsistent. Conversely, if an API advertises RYW yet routes requests to a version-blind cache, that is an **application contract bug** even when every engine behaves as designed.

### 56.3. Quiescence and Convergence

Stop writes and measure how long all authorized read paths take to reach the published revision. If a store promises only unbounded eventual consistency, report the measured distribution rather than declaring a 5-second timeout a model violation.

---

# Part V — Counterexample Analysis and Reporting

## 57. Before Declaring a "Stale Read" a Bug

Check:

1. Was the write `OK` or `INFO`?
2. Did the read start after the write completed?
3. Did other reads or writes overlap?
4. Were all writes touching this key captured?
5. Could a timed-out/retried write have committed unrecorded?
6. Did TTL, eviction, or hidden deletes occur?
7. Did the client propagate the proper session token?
8. Was `revision` issued by the server authority?
9. Were the proper read route and consistency mode selected?
10. Are clocks in the same domain without skew?
11. Did a database restore or epoch change occur?
12. Do caches/search/read models define different freshness from canonical storage?
13. Did a newer valid write restore an older payload?
14. Did the checker time out or drop logs?

A true counterexample must have **no valid ordering** under the exact target model.

---

## 58. Minimizing Failure Histories

A run may produce 100,000 operations. When the checker fails:

1. Extract the relevant key or transaction scope.
2. Keep all candidate writes that could influence it.
3. Keep relevant `INFO` operations.
4. Preserve start/end intervals, ACKs, options, and sessions.
5. Preserve fault timelines, topology, and clock provenance.
6. Search for a smaller subset that still fails the checker.
7. Re-verify the subset so you do not prune away a write that explains the read.
8. Archive the full original history with checksum and seed.

### 58.1. Minimal Witness

```text
Initial x = 0
W1 write(x=1): invoke=10, ok=20
R1 read(x):    invoke=30, ok(value=0)=40
No other writes, no pending attempts
Time source: one JVM monotonic clock
Contract: linearizable one-key register
```

If measurements and contract are accurate, this is an indisputable counterexample.

### 58.2. Counterexamples Do Not Automatically Blame the Vendor

Causes include driver routing, API caching, lost session tokens, buggy instrumentation, or the engine itself. Establish the counterexample from the history first, then isolate root cause.

---

## 59. Investigation Workflow for Suspected Consistency Violations

### Step 1 — Preserve Evidence

- Save the immutable history artifact and checksum.
- Record client driver, DB version, and topology.
- Record consistency settings and read routes.
- Record test seeds and random schedules.
- Record fault commands and actual active windows.
- Flag operations with unknown outcomes.

### Step 2 — Audit Measurement Integrity

- Pair `invoke`/terminal events by `opId`.
- Check for dropped events.
- Verify timestamps share one clock domain.
- Confirm zero external writers outside the harness.
- Confirm test keys had no unmodeled TTL/evictions.
- Verify the expected model against official docs and live configs.

### Step 3 — Analyze the History

- Run the appropriate checker.
- Classify as `compatible`, `counterexample`, or `inconclusive`.
- Minimize the witness.
- Account for unknown writes and overlapping intervals.
- Never force `PASS` when the checker times out.

### Step 4 — Trace the Data Path

- Client retries, connection pooling, and read preferences.
- Replica lag, failovers, and leader elections.
- Timestamp and conflict-resolution rules.
- Cache invalidation, CDC, and search refresh.
- DB auth and tenant routing.
- Index and transaction isolation.
- TTL, delete, and restore epochs.

### Step 5 — Remediate

- Select the proper route and consistency options.
- Propagate session tokens where required.
- Use CAS, transactions, or reservation authorities for invariants.
- Fix idempotency and unknown-outcome handling.
- Align freshness contracts or pipeline lag SLAs.
- Add regression tests using the captured witness and seed.
- Monitor user-visible impact and SLOs.

---

## 60. Test Report Template

```markdown
# NoSQL consistency history report

Run ID: correctness-run-001
Engine: <name and exact version>
Driver: <version and configuration>
Topology: <nodes, shards, regions, failure domains>
Resource: <test collection/table>
Expected model: <linearizable/session/causal/etc.>
Scope: <single key/multi-key transaction>
Read options: <exact setting>
Write ACK: <exact setting>
Clock provenance: <single JVM or uncertainty bounds>
Workload: <clients, keys, operations, rate>
Faults: <actual injection/recovery timeline>
History completeness: <dropped/missing events>

Result: COUNTEREXAMPLE / COMPATIBLE / INCONCLUSIVE

Evidence:
- minimal witness operations
- invoke/completion intervals
- values and versions
- unknown outcomes and retries
- causal/session dependencies
- checker name/version/config
- related server traces

Impact:
- which advertised guarantee is challenged
- which production API path, if any, matches test
- possible user impact and scope

Next:
- reproduction and root cause
- code/config remediation
- retest and canary rollout
```

### 60.1. `COMPATIBLE` Is Not a Global Proof

A history admitting a valid ordering only shows **no contradiction was found in that run**, not across all future executions.

### 60.2. `INCONCLUSIVE` Is a Valid Result

When evidence is insufficient due to timeouts, missing events, or checker budgets, report `INCONCLUSIVE` to prevent false confidence.

---

# Part VI — Common Misconceptions

## 61. Thirty-Five Pitfalls When Testing Consistency

1. **"Stale read means the database is broken."** Not if the read path promises only eventual consistency or operations overlapped.
2. **"All ACKs mean the same thing."** Write concerns, durability, and commit semantics vary.
3. **"Timeout means the write never happened."** The server may have committed before the response dropped.
4. **"Retries don't need attempt IDs."** Blind retries risk duplicate side effects.
5. **"Response end times are enough to establish order."** Both invocation and completion are required.
6. **"Log file order equals commit order."** Async logging reorders entries.
7. **"Two machines have identical clocks."** Explicit uncertainty bounds are needed.
8. **"`System.nanoTime()` compares directly across JVMs."** Origins are not shared across JVMs.
9. **"An overlapping stale read is a violation."** It can linearize before the concurrent write.
10. **"Sorting by end timestamp is a linearizability checker."** Valid checkers explore feasible orderings.
11. **"Checker timeout means database failure."** No—it means `inconclusive`.
12. **"Drop `INFO` writes to keep tests simple."** That causes false positives.
13. **"A history with 100% successes needs no checking."** Returned values can still violate the model.
14. **"One passing run proves all schedules safe."** Not a formal proof.
15. **"Monotonic reads apply globally across all clients."** Usually scoped per session.
16. **"RYW means always reading the exact payload you wrote."** A newer valid write may supersede it.
17. **"Causal consistency equals global total order."** Causally independent operations remain concurrent.
18. **"Sequential consistency equals linearizability."** Lacks cross-client real-time precedence.
19. **"Serializability always preserves real-time order."** That requires strict serializability.
20. **"Snapshot isolation prevents write skew."** Write skew still occurs under snapshot isolation.
21. **"Per-key atomicity prevents overbooking the last car."** Requires authoritative invariants on the business operation.
22. **"`READ` then `PUT` increments atomically."** Causes application-level lost updates.
23. **"Quorum overlap makes all Cassandra updates linearizable."** Timestamp, conflict, and LWT rules still apply.
24. **"MongoDB `majority` makes every secondary read linearizable."** False inference.
25. **"DynamoDB GSI reads are as strong as base-table consistent reads."** GSIs are eventually consistent.
26. **"Atomic Redis commands guarantee survival across every failover."** Durability and replication differ from atomicity.
27. **"If OpenSearch `GET` sees a doc, Search must see it immediately."** Search refresh lags separately.
28. **"Eventual consistency has an automatic 5-second bound."** Only when bounded staleness/freshness is contracted.
29. **"Converging within 5 minutes proves eventual consistency forever."** Finite tests do not prove universal properties.
30. **"Replication lag dashboard at 0 means linearizable."** Metrics do not guarantee commit order.
31. **"Client-generated revisions define a global total order."** Clocks skew and collisions happen.
32. **"TTLs and evictions don't need logging in histories."** They look like phantom resets if omitted.
33. **"Putting raw keys and tenants in metric labels is helpful."** Causes high cardinality and PII exposure.
34. **"Only maximum QPS stress uncovers correctness bugs."** Overload fills logs with timeouts and ambiguity.
35. **"Failover testing isn't needed."** Many bugs trigger only during elections, retries, partitions, and catch-up.

---

# Part VII — Practice Exercises

## 62. Exercise 1 — Linearizability Counterexample

`x` starts at `0`, `W1 write(1)` runs 10–20 (`ok`), and `R1 read()` runs 30–40 returning `0`. No other writes exist.

**Question:** Does this violate linearizability?

**Hint:** Yes, because `W1` completed before `R1` started.

---

## 63. Exercise 2 — Overlapping Read

`W1 write(1)` runs 10–40, and `R1 read()` runs 20–30 returning `0`.

**Question:** Why is this not a violation?

**Hint:** `R1` can linearize before `W1`.

---

## 64. Exercise 3 — Unknown Write

`W1` times out after sending `write(1)`, and `R1` later returns `1`.

**Question:** Can you treat `1` as data appearing out of thin air?

**Hint:** `W1` may have committed.

---

## 65. Exercise 4 — Retry Attempts

A logical request has three network attempts, and attempt 1 times out.

**Question:** What must be recorded?

**Hint:** Logical ID, attempt IDs, idempotency key, intervals, and outcome per attempt.

---

## 66. Exercise 5 — Clocks

Client A finishes at wall time `12:00:00.100`, Client B starts at `12:00:00.120`, with clock uncertainty $\pm 100$ ms.

**Question:** Can you prove A preceded B?

**Hint:** No; tighten clock bounds or add a causal barrier.

---

## 67. Exercise 6 — Session Monotonicity

Session S reads revision `11` and then revision `8`. The server promises monotonic reads with no epoch reset.

**Question:** What anomaly must be investigated?

**Hint:** Revision regression within the same session.

---

## 68. Exercise 7 — RYW

A client writes revision `9` (`OK`) and immediately reads revision `7` in the same session.

**Question:** What evidence must you verify?

**Hint:** Session identity, ACK, route/replica, version semantics, and concurrent writes.

---

## 69. Exercise 8 — Two Independent Clients

Client A reads rev `10`; Client B reads rev `8`.

**Question:** Does this violate monotonic reads by itself?

**Hint:** No, because they do not share a session.

---

## 70. Exercise 9 — CAS

Two clients both run CAS with expected version `4`, both report success, and no intervening write restored `4`.

**Question:** Is this valid atomic CAS?

**Hint:** No.

---

## 71. Exercise 10 — Counters

Two clients both read counter `0` and issue `PUT(1)`, leaving final value `1`.

**Question:** Does this prove the key-value database broke linearizability?

**Hint:** No; two `PUT(1)`s are register-valid, while the business increment protocol suffered a lost update.

---

## 72. Exercise 11 — Sequential Consistency

A finishes writing `1`; independent Client B later reads `0`.

**Question:** Why can this satisfy sequential consistency while failing linearizability?

**Hint:** Sequential consistency does not enforce real-time order across separate processes.

---

## 73. Exercise 12 — Causal Order

A creates comment `C`; B reads `C` and posts reply `R`. Another client sees `R` before `C`.

**Question:** Which dependency edges must be logged?

**Hint:** `Create C → Read C → Create R → Observe R`.

---

## 74. Exercise 13 — Write Skew

Doctors A and B both read that the other is on call, then both cancel their shifts and commit.

**Question:** Why is a transaction checker needed instead of a single-key checker?

**Hint:** The invariant breaks due to the interaction between read sets and write sets across two transactions.

---

## 75. Exercise 14 — Eventual Consistency

After stopping writes, all replicas agree after 10 seconds.

**Question:** Does this prove eventual consistency holds forever?

**Hint:** No; it only demonstrates convergence in that run.

---

## 76. Exercise 15 — Bounded Staleness

An SLO promises at most 3 seconds of staleness; a read after 12 seconds still returns stale data.

**Question:** What must be verified before reporting a violation?

**Hint:** Commit time, clocks, preconditions, route, scope, and intervening writes.

---

## 77. Exercise 16 — Cassandra Quorum

`RF=3`, reads/writes at `CL QUORUM`.

**Question:** Does $R + W > N$ imply all concurrent writes are linearizable?

**Hint:** No; consider timestamps, conflicts, and LWT semantics.

---

## 78. Exercise 17 — DynamoDB Indexes

A write to the base table returns `OK`, yet a GSI query does not reflect it immediately.

**Question:** Does this violate strongly consistent base-table reads?

**Hint:** No; GSIs follow an eventual model.

---

## 79. Exercise 18 — MongoDB Read Preferences

A write is ACKed by primary, then a client reads from a secondary.

**Question:** Why must histories log `readConcern`, `writeConcern`, and `readPreference`?

**Hint:** They determine the actual consistency guarantees of each request.

---

## 80. Exercise 19 — Redis Failover

The primary ACKs a write, then fails over before the replica receives it.

**Question:** Which consistency or durability question is this?

**Hint:** Evaluate the replication/failover durability contract, not just single-command atomicity.

---

## 81. Exercise 20 — Search Refresh

Document `GET` sees v2 while a search query returns v1 briefly.

**Question:** Do both APIs share the same visibility semantics?

**Hint:** No; evaluate search refresh and its freshness contract.

---

## 82. Exercise 21 — Hidden TTLs

A key expires while the checker knows only `READ`/`WRITE`.

**Question:** What false positive can arise?

**Hint:** Value disappears with no recorded write; model TTL or disable it.

---

## 83. Exercise 22 — Incomplete History

10% of operations were dropped from logs, and the checker reports zero violations.

**Question:** What is the verdict?

**Hint:** `Inconclusive`.

---

## 84. Exercise 23 — Checker Timeout

An exhaustive checker runs out of memory or time budget.

**Question:** Can you conclude the database has a bug?

**Hint:** No; the checker could not finish.

---

## 85. Exercise 24 — Session Tokens

An app promises session consistency, yet a load balancer switches regions without forwarding the session token.

**Question:** What must tests record and verify?

**Hint:** Token/session scope, regional routing, and contract compliance.

---

## 86. Exercise 25 — Minimization

A 100,000-event history has 2 conflicting operations and 5 potentially related `INFO` writes.

**Question:** Can you discard all `INFO` writes to shrink the witness to 2 operations?

**Hint:** No; retain operations that could render the history valid.

---

## 87. Exercise 26 — Multi-Key Invariants

A checker verifies every single-document operation behaves as an atomic register.

**Question:** Does that prove two-record transfers are serializable?

**Hint:** No; transaction histories are required.

---

## 88. Exercise 27 — Last Available Booking

Two requests reserving the same car and time slot both return `SUCCESS`.

**Question:** At what level must the contract be checked?

**Hint:** Reservation authority and business uniqueness invariants, not just single-key `PUT`.

---

## 89. Exercise 28 — Version Sources

Java clients generate revisions using `System.currentTimeMillis()` on two machines.

**Question:** Can these revisions serve as a global total order?

**Hint:** No, due to clock skew and concurrency.

---

## 90. Exercise 29 — Reporting

Write a report for:

```text
Initial x=0
W1 write(1): start=10,end=20,OK
R1 read():  start=30,end=40,OK(value=0)
```

**Requirements:** State model, clock, missing writers, unknown writes, route, settings, witness, seed, config, and conditional verdict.

---

## 91. Exercise 30 — Testing a Car-Rental Platform

A Java system uses MongoDB for canonical bookings, Redis cache, a DynamoDB customer read model, Cassandra events, OpenSearch search, CDC, and multi-region deployment.

Design a plan covering:

1. Consistency contracts per API.
2. Object specs: registers, CAS, transactions, booking reservations.
3. Isolated test data and unique write values.
4. Client, session, and attempt IDs.
5. Histories capturing invokes, outcomes, and replies.
6. Monotonic clock provenance and causal barriers.
7. Concurrent workloads with barriers.
8. Unknown-write handling.
9. Retry and idempotency tracking.
10. MongoDB read/write concerns and routing.
11. Cassandra CL and LWT.
12. DynamoDB base-table, GSI, and Global Table behaviors.
13. Redis TTLs, replicas, and failovers.
14. OpenSearch refresh and CDC lag.
15. Multi-region token propagation.
16. Session RYW and monotonic tests.
17. CAS and transaction write-skew tests.
18. Business double-booking invariants.
19. Fault injection with blast-radius controls.
20. Separate latency, availability, and correctness metrics.
21. Appropriate checkers per model.
22. Explicit inconclusive verdicts.
23. Minimized witnesses.
24. Reproduction seeds and artifacts.
25. Pre-release regression criteria.

**Hint:** Do not try to prove the entire system is "strong." Prove that every user-facing path delivers **the exact consistency model promised for it**.

---

## 92. Checklist for a Consistency Testing Campaign

### A. Before Running

1. Document model, resource, and topology.
2. Document exact read/write consistency options.
3. Document operation semantics and ACK policies.
4. Isolate a dedicated keyspace with known initial state.
5. Separate canonical storage from caches and read models.
6. Verify drivers, sessions, and tokens.
7. Prepare fault plans, seeds, and rollback steps.
8. Enforce data privacy and access controls.

### B. During Execution

9. Log `invoke`/`ok`/`fail`/`info`.
10. Log values, revisions, keys, and arguments.
11. Log logical requests and network attempts.
12. Log start/end times with clock provenance.
13. Log causal edges and session ordering where relevant.
14. Log the actual fault-effect timeline.
15. Drive genuine concurrent workloads.
16. Track dropped history events.
17. Ensure zero external writers outside the model.
18. Never equate timeouts with failed writes.

### C. During Evaluation

19. Pair all operation intervals completely.
20. Check for invalid or missing records.
21. Choose the exact sequential specification.
22. Respect real-time precedence and overlap.
23. Account for pending/unknown writes.
24. Use transaction checkers for multi-key invariants.
25. Evaluate RYW/monotonic/causal within scope.
26. Evaluate eventual convergence under valid quiescence.
27. Report `inconclusive` on missing evidence or checker timeout.
28. Archive witnesses, configs, and checksums.

### D. After Execution

29. Cross-check driver routes, caches, and replicas.
30. Reproduce using saved seeds and load profiles.
31. Use server traces to explain, never to replace client histories.
32. Record root cause or `inconclusive` status.
33. Create regression tests.
34. Verify business invariants and tenant permissions.
35. Never reclassify contract bugs as "expected eventual" without approval.
36. Clean up test resources safely.

---

## 93. Quick Reference Matrix

| Observed History | First Question | Model to Check |
| --- | --- | --- |
| Write OK then stale read, no overlap | Strong route or eventual replica? | Linearizability if promised |
| Write timed out, read sees value | Were unknown outcomes modeled? | Pending-aware history checker |
| Same session sees revision regress | Session token/epoch valid? | Monotonic reads |
| Same session misses own write | ACK, version, and session scope? | Read-your-writes |
| Reply appears before parent comment | Causal edges / stream order? | Causal / consistent prefix |
| Two CAS with same expected both succeed | CAS semantics and other writes? | Atomic CAS |
| Two committed transactions break invariant | Full read/write sets captured? | Serializability / write skew |
| DynamoDB GSI returns stale | Was strong GSI promised? | Eventual / bounded if applicable |
| Redis read replica returns stale | Replica policy? | Session / eventual |
| Search index v2 lags | Refresh / CDC watermark? | Freshness SLO |
| Cassandra `CL ONE` stale | RF/CL and query scope? | CL-specific contract |
| Cross-region stale read | Routing, tokens, global mode? | Region-aware model |
| Key vanishes without a write | TTL or eviction? | Expiry-aware model |
| Checker does not finish | Minimization/pruning needed? | Inconclusive |
| History dropped events | Recorder integrity? | Inconclusive |
| Two last-slot bookings both succeed | Uniqueness authority? | Business invariant |
| Replicas converge after quiescence | Full scope and duration measured? | Convergence observation |

**Conclusion:** **Recording read/write histories** turns vague symptoms like "sometimes reads return stale data" into **measurable timing and state relationships verifiable against an explicit consistency model**. A trustworthy history captures **invocations and completions, values and versions, clients and sessions, ACKs and unknown outcomes, retry attempts, read/write consistency settings, and clock provenance**. Linearizability checkers seek valid orderings with points inside intervals; session and causal guarantees add session/dependency edges; transactional serializability requires read/write sets; and eventual consistency is verified through convergence rather than proven forever by finite runs. Across MongoDB, Cassandra, DynamoDB, Redis, Cosmos DB, and search projections, test the **actual read path and configuration**, never flagging an eventual path as a linearizability failure. A strong testing campaign excels at **separating genuine counterexamples from incomplete logs, pending writes, and clock skew; capturing reproducible evidence; and fixing the exact responsible layer across drivers, applications, and engines**.
