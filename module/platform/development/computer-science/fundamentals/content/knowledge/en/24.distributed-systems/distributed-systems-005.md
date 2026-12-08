# Strong Consistency, Eventual Consistency, and the Data Observation Experience

A learner just finished the lesson **"Recursion and the Call Stack"** on a phone. The UI reports **"Saved"**, yet when opening the progress dashboard on a laptop, the completion bar still shows **60%** instead of **70%**. A few seconds later, the progress bar updates on its own to 70%. Is that a bug? The answer depends on the **data consistency contract** the system chose and how the UI communicates state to the user.

In a distributed system, multiple processes or servers can maintain **replicas** of the same data. Those replicas cannot communicate instantaneously: networks have latency, packets can drop, processes can crash, clocks are not perfectly synchronized, and one region may still serve requests while another has lost connectivity. Therefore, the question "once a write finishes, which reads will see it?" must be defined as a **consistency model**, rather than leaving users to guess.

This lesson focuses on **strong consistency**, especially the **linearizability** model, and **eventual consistency**, then expands to intermediate guarantees, *staleness* bounds, conflict resolution, CAP, transactions, caching, and designing the **data observation experience**. It belongs to the **Distributed Systems** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**: principles of ordering, logic, state, messaging, algorithms, and memory connected to networking, operating systems, databases, and real learning applications.

All data values, timestamps, and servers in this lesson are **illustrative examples**, not measurements of a live production system. Models are distinguished by their **precise contracts**, because labels like "strong," "eventual," "quorum," or "saved" do not carry the exact same meaning across every product.

## Learning Objectives

After this lesson, you can:

1. Explain why multiple replicas require a **consistency model**, and distinguish it from **durability, availability, and business correctness**.
2. Use **read/write histories with invocation and response times** to test intuition about **linearizability**.
3. State the conditions of **eventual consistency** accurately: if no new updates arrive and updates can propagate and be applied, replicas eventually converge.
4. Distinguish **linearizability, sequential consistency, causal consistency, session guarantees, snapshot/serializability, and strict serializability** at a foundational level.
5. Analyze **read-your-writes**, **monotonic reads**, stale data after failover, cross-device synchronization, and CDN caching.
6. Explain the roles of **leader replication, quorums, ordered logs, versions, retries, and read repair** without equating them with a single consistency guarantee.
7. Understand **CAP limits under network partitions**, and why a system cannot promise both universal success responses on every side and linearizability for the same object.
8. Distinguish **concurrent conflicts** from lagging replicas; understand **last-write-wins, version vectors, merges, and CRDTs**.
9. Design contracts for **accepted / committed / syncing / visible** and communicate clearly to users when data is not yet fresh.
10. Choose appropriate models for **official grades, learning progress, view counts, notifications, and dashboards**, weighing cost, latency, and faults.
11. Test read–write histories, simulate partitions, verify per-session staleness, and define meaningful operational metrics.

## 1. Why Does Distributed Data Have Multiple Observable "Truths"?

Suppose a learning platform runs clusters in two regions:

```text
Learner on phone                            Learner on laptop
       │                                            │
       ▼                                            ▼
  Region A API                                Region B API
       │                                            │
       ▼                                            ▼
  Replica A ─────────── network ─────────────► Replica B
  progress=70%                                 progress=60%
```

At a given instant, **Replica A** has applied the new write while **Replica B** has not yet received or applied it. Two read requests to different endpoints can return **two different values**, even though each replica truthfully returns its local state.

### 1.1. Replicas Exist for Multiple Goals

Replication can support:

- **Availability** when a server or region suffers a fault.
- **Read scaling** and lower latency for geographically distant users.
- **Recovery** from infrastructure failures or maintaining copies per storage architecture.
- **Reading closer to users** or isolating distinct workloads.

Yet replication introduces a question: **when must replicas agree on an outcome before responding?**

### 1.2. Speed of Light and Non-Instantaneous Networks

An update takes time to:

1. Be received and validated by the application.
2. Be persisted in one or more locations.
3. Travel across the network as a message or log record.
4. Be processed in order by remaining replicas.
5. Possibly be flushed to durable storage per contract.

Some steps may overlap or run asynchronously. **There is no universal assumption that all of them finish before the client receives HTTP 200.**

### 1.3. Local State vs. Authoritative Data

That a replica **knows** the value 60% does not prove 60% is the **latest across the entire system**. Returning 70% also does not automatically prove it is the final accepted update if **two devices wrote concurrently**.

To state which data is "correct," you must at minimum know the **write model, version order, and acceptance/commit criteria**.

## 2. Concepts to Separate Before Comparing

| Concept | Question Answered | What Must Not Be Inferred |
| --- | --- | --- |
| **Consistency model** | Which values may reads observe relative to the write history? | Does not automatically promise durable disk persistence |
| **Durability** | Do committed updates survive the modeled faults? | Does not automatically make all replicas see data immediately |
| **Availability** | Under what fault assumptions does a non-failing node return a successful response? | Does not guarantee responses contain the latest version |
| **Latency** | How long does a request take to respond? | Does not alone determine correctness |
| **Isolation** | How may concurrent transactions interact and observe one another? | Not automatically a cross-replica freshness guarantee |
| **Replication** | Where is data copied and how does it propagate? | Does not imply one fixed consistency model |
| **Business invariant** | Do rules like "never grade twice" hold? | Not automatically true just because each key is strongly consistent |

### 2.1. Consistency Is Not Always "Identical Every Millisecond"

Even a strict definition can allow a read **concurrent** with a write to see either the old or new value, so long as the observed history fits a valid linear order. Conversely, a system promising only eventual consistency may return the newest value immediately on most requests.

**A consistency model specifies which histories are permitted**, not a millisecond prediction for every individual request.

### 2.2. "ACID Consistency" Means Something Else

In ACID, **Consistency** generally refers to transactions moving data from one state **satisfying defined constraints/invariants** to another valid state. By contrast, "strong vs. eventual consistency" addresses **ordering and visibility of updates across distributed components**.

Both use the word "consistency," yet **they must not be conflated**. For instance, a system with linearizable counters can still send duplicate emails if business retries are not idempotent.

## 3. Read–Write Histories: A Shared Language for Debate

Consider an object `progress` initially set to `60`, with two operations:

- `W(70)`: write value 70.
- `R() → v`: read and receive value v.

An operation spans a real-time interval from **invocation** to **response**:

```text
Time ────────────────────────────────────────────────────►

Client A:   |---- W(70) ----|  ACK received
Client B:                           |--- R() → 70 ---|
```

Here, the read **begins after** the write completes. A model guaranteeing strong real-time read visibility such as linearizability forbids that read from returning **60** if no other intervening update occurred and the object obeys its specification.

### 3.1. Real-Time Precedence vs. Observed Order

We write `op1 ≺ op2` if `op1` **completes before `op2` is invoked**. This defines a real-time ordering over non-overlapping operations.

If two operations **overlap in time**, real-time precedence alone does not force an order between them:

```text
Client A:     |------- W(70) --------|
Client B:          |--- R() → ? ---|
```

In standard register specifications, a read overlapping a write may observe either the old or the new value depending on a valid serialization with other operations. **Never declare a system non-linearizable solely from a single concurrent read.**

### 3.2. A Multi-Client History

To verify a contract, record:

1. Which client issued the operation?
2. Which operation type and key?
3. Invocation time and response time?
4. Written/returned value?
5. Did it succeed, fail, or have an unknown outcome?

Merely sampling two DB rows at two moments without knowing **commit states and request time intervals** is rarely sufficient to determine linearizability.

## 4. Linearizability: A Canonical Strong Consistency Model

**Linearizability** requires that a history of concurrent operations on an object can be explained as if each operation **took effect atomically at a single point** between its invocation and response, such that the resulting order:

1. Preserves the **real-time order** of non-overlapping operations.
2. Obeys the **sequential specification** of the object (e.g., reads return the value of the most recent valid write in that order).

That conceptual instant is called the **linearization point**. It need not be a single physical CPU instruction or a centralized clock directly readable by every host.

### 4.1. Valid History Example

```text
Initially progress=60

time →
Writer:    [ W(70) ----- ACK ]
Reader:                           [ R() → 70 ]

Valid sequential order: W(70) then R()→70.
```

With no other intervening writes, a read starting after ACK sees 70 under the model.

### 4.2. Violating History Example

```text
Initially progress=60

time →
Writer:    [ W(70) ----- ACK ]
Reader:                           [ R() → 60 ]

No other writes.
```

`R()` cannot be placed before `W(70)` because the read started **after** the write completed. Returning 60 violates linearizability for a read/write register under this specification.

### 4.3. Overlapping History That Can Still Be Valid Even When Two Readers Differ

```text
Initially progress=60

Writer:    [-------- W(70) --------- ACK ]
Reader 1:      [ R() → 60 ]
Reader 2:                     [ R() → 70 ]
```

If overlapping intervals let us place Reader 1 before the write's linearization point and Reader 2 after it without violating other constraints, the history **can be linearizable**. Differing results from two overlapping reads do not prove a violation.

### 4.4. Linearizability Is Often Scoped Per Object

A key–value store may promise **linearizable operations per key**. That **does not automatically guarantee multi-key transactions are atomic or strongly isolated**.

For instance, updating `completed_lessons` and `completion_percent` in **two separate keys** can expose mismatched values unless the app uses multi-object transactions or consistent state derivation.

### 4.5. Linearizability and Real-Time Ordering

If Client B begins reading **after observing Client A's successful ACK**, the real-time precedence `W ≺ R` holds. For B to see new data, the guarantee must hold across **the actual read path**; having a strongly consistent primary database while an edge cache serves stale values means **the full API path is not linearizable**.

### 4.6. "Strong Consistency" Has No Single Universal Definition

In engineering docs and product literature, "strong consistency" may mean linearizability, fresh reads within a narrow scope, or another model with specific caveats. **Always ask for the exact formal model, key/transaction scope, commit point, and replica-read rules** rather than inferring from the word "strong."

## 5. Sequential Consistency Differs from Linearizability

**Sequential consistency** requires the existence of some sequential order of operations consistent with **each client/process's program order** and the object specification, yet **does not require respecting all real-time ordering across different clients** as linearizability does.

### 5.1. Illustrative History

```text
Initially x=0

Client A:  W(x=1) → ACK
                                  (A finished)
Client B:                         R(x) → 0
```

Without a program-order link tying A and B in the modeled setup, a hypothetical global order placing `R(x)` before `W(x=1)` can satisfy **sequential consistency** yet violate **linearizability**, because real time placed A's write completion before B's read invocation.

### 5.2. Why Does the Distinction Matter?

A user switching between two devices **sees an action confirmed**, opens the second device, and expects to read that outcome. That **real-time** expectation makes linearizability stricter than merely finding a sequential interleaving preserving per-process program order.

### 5.3. Sequential Consistency Is Still Not Chaos

It still demands that operations can be explained by **one shared sequential history** preserving every client's local program order. Lacking real-time precedence never means the system can return arbitrary nonsensical outcomes.

## 6. Eventual Consistency: Replicas Eventually Converge

**Eventual consistency** is a model in which, under suitable assumptions, **if updates to an object stop** and outstanding changes can propagate and be applied, replicas **eventually converge** to a consistent state governed by the system's conflict-resolution mechanism.

### 6.1. A Valid Timeline

```text
Time ────────────────────────────────────────────────────►

Replica A: 60 ── W(70) ─────────────────────────────── 70
Replica B: 60 ───────── R()→60 ─── receives update ─── 70
                           ▲                           ▲
                      stale read                  converged
```

If A accepted the write while B had not applied it yet, **B may return 60 after A's ACK**. This satisfies eventual consistency, though it violates linearizability for the same object/read path under Section 4's assumptions.

### 6.2. "Eventually" Does Not Mean "Within Exactly 1 Second"

Eventual consistency **does not inherently** promise a fixed convergence bound like 100 ms, 5 seconds, or 1 minute. A specific system may publish a replication-lag SLO or bounded-staleness contract, which is an **additional guarantee** requiring measurement and testing.

### 6.3. What If the Network Stays Partitioned Forever?

Convergence cannot be promised if a replica **never receives updates** due to a permanent network partition or unrecoverable delivery failure. Any eventual-consistency claim rests on assumptions about **communication recovery, liveness of participants, and conflict resolution**.

### 6.4. Eventual Does Not Mean Random Data

A system can specify:

- Which updates are accepted?
- In what order are changes replicated and processed?
- Under concurrent writes, who wins or how are states merged?
- When do replicas synchronize?

A well-designed eventual system still has **deterministic, measurable rules**, even without forcing every read to return the newest state.

### 6.5. Eventual Does Not Resolve Conflicts Automatically

If A and B **both accept different writes while disconnected**, "delivering all updates" alone does not dictate the final value. The system needs a **conflict-resolution policy** or data model supporting **merges** so all replicas converge identically.

## 7. Comparing via Read–Write Behavior and UX

| Scenario | Linearizability on Target Object | Pure Eventual Consistency |
| --- | --- | --- |
| Write W ACKed, read R starts after W, no other writes | R must see W or a newer valid state | R may see stale data if replica hasn't updated |
| Read overlapping write | May see old or new if a valid order exists | May see old or new depending on replica state |
| Replica partitioned from update source | May wait, reroute, or fail to preserve contract | May serve stale state if policy permits |
| Multiple reads in one session | Consistent history; never regresses without valid intervening writes | May see newer then older across replicas without session guarantees |
| Concurrent writes at multiple sites | Requires a valid total ordering protocol | May accept writes locally and reconcile afterward |
| Typical cost | Often requires coordination to enforce order | Can reduce coordination on read/write paths |
| Suitable UX | Clear commit confirmation and committed display | Sync status indicators, refresh, anti-regression logic |

An eventually consistent system is **not automatically faster** than a linearizable one across all workloads. Network topology, payload size, caches, batching, replication, quorums, and implementation details decide real performance.

## 8. "Saved" Must Be an Observable Contract

A UI saying "Saved" can mean very different things:

1. **Written in browser memory:** exists only on the client.
2. **Written to local storage or offline queue:** server may not have received it yet.
3. **Server received the request:** transaction may not have committed yet.
4. **Committed at the primary write store:** read replicas may not have caught up yet.
5. **Acknowledged by required replicas per protocol:** still need to know quorum scope and read path.
6. **Visible on another dashboard:** separate caches/aggregations may still lag.

### 8.1. Name States by Their Real Semantics

Instead of an ambiguous `saved=true` flag, an API/UX can define:

```text
LOCAL_PENDING  → written on device, not yet confirmed by server
SYNCING        → in flight awaiting response
COMMITTED      → server confirmed durable commit per contract
PROPAGATING    → some views/replicas have not updated yet
SYNCED         → defined synchronization criteria satisfied
FAILED         → requires handling, retry, or user action
```

Not every app needs all six states; this is an **illustrative contract pattern**. In particular, `SYNCED` needs **measurable criteria**: "every replica on the Internet" is rarely verifiable instantaneously.

### 8.2. A Success Response Does Not Prove Every Screen Shows the Data

An API returns HTTP 200 after DB commit, yet a dashboard reads from a cache with a 30-second TTL. Without **cache invalidation or consistent reads**, opening that dashboard immediately afterward still shows stale numbers. This is the gap between a **persistence contract** and an **observation contract**.

### 8.3. Clarify "Latest Relative to What?"

"Latest" could mean:

- Includes at least **the current session's own writes**.
- Includes at least **a specific version ID returned in a write response**.
- Includes every write completed in real time before the read began.
- Updated within **N seconds** under normal replication health.
- Equivalent to a **transactional snapshot** at a point in time.

Each definition demands different machinery. Labeling a dashboard "real-time" without stating staleness bounds or commit milestones invites misunderstanding.

## 9. Read-Your-Writes: Seeing Your Own Newly Written Data

**Read-your-writes (RYW)** is a **session guarantee**: after a client successfully performs a write, subsequent reads within the **same logical session** must reflect at least that session's prior writes, per the object's update semantics.

### 9.1. Example Without RYW

```text
Phone → Replica A: W(progress=70) → ACK
Phone → Replica B: R(progress) → 60
```

Under eventual consistency where clients hop freely across replicas, this history can happen. When a user **just tapped "Complete" and opens the progress page**, dropping back to 60% triggers fear that "my submission was lost."

### 9.2. Providing RYW on Asynchronous Replication

Common design patterns:

- **Sticky sessions:** keep reading from the replica that processed the write, while handling failover.
- **Read from leader/authoritative source:** route RYW-critical reads to an authoritative node per protocol.
- **Version/session tokens:** write responses return a minimum version, which clients pass on reads; servers serve only from sources at or above that version (or wait/redirect/fail cleanly).
- **Client-side pending state:** render newly written state optimistically while confirming with the server, distinguishing pending UI from committed server state.

### 9.3. Observation Token Example

```json
{
  "status": "COMMITTED",
  "submission_id": "sub-9381",
  "version": 42
}
```

Followed by:

```text
GET /submissions/sub-9381?min_version=42
```

The server waits for the replica to reach version 42, routes to a sufficiently fresh source, or returns a clear error/retry hint. **The integer `42` is just an example**: in partitioned multi-shard stores, a single integer may be **insufficient to capture a global snapshot**.

### 9.4. RYW Is Not System-Wide Linearizability

RYW protects observations **of one session**; another user in another session can still read stale data without stronger guarantees. Furthermore, a user switching between phone and laptop may need **account-scoped session pinning** or server-tracked minimum versions across devices.

### 9.5. What If Someone Else Writes Afterward?

RYW does not freeze reads at **the exact value you wrote** forever. If another valid update modified the object afterward, reads can return the **newer state** per consistency and conflict rules.

## 10. Monotonic Reads: Observed Data Does Not "Go Backward"

**Monotonic reads** guarantee that within a session, once a client observes a version, subsequent reads will never revert to an **older version under the system's version ordering**.

### 10.1. A Trust-Eroding Timeline

```text
09:00:05  Progress via Replica A: 70% (version 42)
09:00:07  App routes to Replica B: 60% (version 41)
09:00:11  B catches up: 70% (version 42)
```

The user watches the progress bar **jump backward then forward** even though nobody reverted any score. Pure eventual consistency allows that. Monotonic reads within a session prevent **reading version 41 after observing version 42**.

### 10.2. Implementation Sketch

The client tracks `max_observed_version`. On each read:

```text
If replica has version >= max_observed_version:
    return data, update max_observed_version
If replica has lower version:
    wait, route to a fresher source, or return temporarily unavailable
```

In practice, **versions must have a valid comparison order**. Concurrent writes on separate replicas may be **incomparable via a single local integer**, so taking `max(version)` blindly fails when version numbers only carry per-node meaning.

### 10.3. Do Not Confuse Version Numbers with Business Values

If progress drops from 70% to 60% because the learner **intentionally unchecked a completed lesson**, 60% is a **valid newer version**. Monotonic reads prohibit **reverting to stale versions**, not legitimate downward numeric changes.

### 10.4. Monotonic Reads Matter for Notifications Too

A user who already saw "Graded" should not suddenly see "Pending grading" because an API hit an outdated replica. Explicit versions or state transitions separate **real new states** from **lag-induced stale views**.

## 11. Monotonic Writes and Writes-Follow-Reads

Two additional session guarantees directly impact multi-device applications:

### 11.1. Monotonic Writes

If a client issues `W1` followed by `W2`, the system applies that session's writes **in session order** per contract. Example:

```text
W1: rename course to "SQL Basics"
W2: rename course to "SQL Basics Advanced"
```

If Replica B receives W2 first and later overwrites it with W1, the final title **regresses to the earlier edit**. Preserving per-session ordering or version preconditions prevents this.

### 11.2. Writes-Follow-Reads

If a client reads state containing update X and then issues a write informed by that state, writes-follow-reads ensures the new write is ordered **after all updates the client already observed** under causal/dependency rules.

For example, a learner reads question version 5 and submits an answer based on version 5. The backend should track **which question version the submission depends on**, rather than silently applying it against a newly edited version 6.

### 11.3. Summary of Session Guarantees

| Guarantee | Per-Session Requirement | UX Failure Prevented |
| --- | --- | --- |
| Read-your-writes | Reads after own write reflect that write or newer | "Just saved and it disappeared" |
| Monotonic reads | Never read a version older than already observed | "Progress bar jumped backward" |
| Monotonic writes | Own writes apply in issued order | "Second edit overwritten by first" |
| Writes-follow-reads | New writes follow previously observed updates | "Submitting against stale prompt silently" |

A system can provide these session guarantees **without promising global linearizability across all clients and keys**. Conversely, if underlying storage is strongly consistent while client caching misbehaves, the application path can still break session expectations.

## 12. Causal Consistency: Preserving Order for Causally Related Events

In distributed systems, one update can **depend** on a prior update. **Causal consistency** requires causally related updates to be observed in a **causally consistent order**, whereas **concurrent, independent** updates need not share one global total order across every replica.

### 12.1. Lesson and Comment Example

```text
Event X: Instructor publishes lesson version 5.
Event Y: Learner reads version 5 and comments on an example inside it.

X → Y (Y depends on X).
```

A causally consistent system should not show a user **comment Y without the required causal update X** within its modeled scope; yet different regions may observe **two independent comments** in different orders.

### 12.2. Happens-Before Relation

In Lamport's model, `a → b` (*happens-before*) holds when:

1. `a` precedes `b` in the same process's program order.
2. `a` is the send event of a message and `b` is its corresponding receive event.
3. By **transitivity**: if `a → b` and `b → c`, then `a → c`.

If neither `a → b` nor `b → a`, the events are **concurrent** in this causal model, even if physical wall-clocks record different timestamps.

### 12.3. Dependency Graph

```mermaid
flowchart LR
    X["X: publish lesson v5"] --> Y["Y: comment referencing v5"]
    Z["Z: update learner avatar"] --> T["T: profile page"]
```

Branches X→Y and Z→T are independent. Causal consistency focuses on **preserving dependencies within each causal chain**, without forcing all machines to serialize every unrelated update identically.

### 12.4. Causal Does Not Mean All Reads Are Latest

A client that never observed X may see neither X nor Y yet; causal consistency **does not guarantee** in real time that writes ACKed elsewhere appear instantly on every replica.

### 12.5. Metadata Has a Cost

Tracking causality often requires **version vectors, dependency metadata, or equivalent protocols**. Managing metadata growth, dependency compaction, and replica counts is a real trade-off, not a "free guarantee."

## 13. Lamport Clocks, Vector Clocks, and Update Ordering

**Physical clocks** on machines are imperfect: offsets, sync intervals, and clock adjustments can prevent timestamps from reflecting causality accurately. Distributed systems therefore add **logical clocks**.

### 13.1. Lamport Logical Clocks

In a Lamport clock model:

- Each process keeps a logical counter.
- Before a local or send event, increment the counter.
- Messages carry the sender's counter.
- On receiving timestamp `t`, set `local = max(local, t) + 1`.

If `a → b`, then a's Lamport timestamp is smaller than b's; **the converse does not hold in general**: a smaller timestamp does not prove two events are causally linked.

### 13.2. Vector Clocks

With identified replicas, vector clocks track per-replica counters:

```text
A wrote:            V_A = [2, 0]
B wrote separately: V_B = [0, 3]
```

Neither vector is component-wise `≤` the other. This indicates the updates are **potentially concurrent** in the vector-clock model.

### 13.3. Vector Comparison

For two vectors `u` and `v`:

```text
u ≤ v when every entry u_i ≤ v_i.
u < v when u ≤ v and u ≠ v.
If neither u ≤ v nor v ≤ u: concurrent.
```

When replicas exchange state, vector merging typically takes the **component-wise maximum**, paired with valid counter increments and version rules.

### 13.4. Vectors Detect Conflicts, Not Business Winners

Knowing two updates are **concurrent** does not tell you which wins by business rules. It simply lets the system know **a conflict exists requiring a merge or selection rule**.

### 13.5. Physical Timestamps and Last-Write-Wins

Choosing the record with the **largest timestamp** looks simple, yet a clock skewed into the future lets an actually older update overwrite newer work. Some systems combine logical/physical clocks plus tie-breakers, yet **technical tie-breaking never guarantees business intent**.

## 14. Bounded Staleness: When Old Data Has Explicit Limits

Between "every read sees real-time latest" and "converges eventually" lie models permitting **bounded staleness**.

### 14.1. Time Bounds

An API might commit to returning data **at most 5 seconds stale** under explicit clock/network assumptions, otherwise waiting or failing.

This guarantee is **stronger than pure eventual consistency**, yet weaker than linearizability: a write ACKed within the last 100 ms might still not appear.

### 14.2. Version / Operation-Lag Bounds

Another store may promise read replicas lag **by at most K update versions** behind the reference source per policy. Version comparisons require a **valid ordering and unit** within that scope.

### 14.3. Guarantee vs. Observed SLO

| Statement | True Nature |
| --- | --- |
| "Eventual consistency" | Convergence model under assumptions; no built-in deadline |
| "Usually updates within 2 seconds" | Empirical observation / typical behavior |
| "99.9% of reads have lag < 2 seconds" | SLO / measured distribution under stated load |
| "Reads never return data > 2 seconds stale; otherwise wait/error" | Stronger conditional read contract |

Never rewrite "usually" into "always" in specs. During network incidents, strict staleness bounds force the system to **sacrifice availability or fail requests**.

### 14.4. Data Age Differs from Request Latency

A 30 ms response does not mean data is only 30 ms old. It may read rapidly from a cache holding data **10 minutes stale**. Track separately:

- `response_latency_ms`: request execution duration.
- `replication_lag_ms`: propagation delay per definition.
- `data_age_ms` or version watermark: age of the observed snapshot/value.

## 15. Choosing Consistency UX by Information Type

Not every piece of data in a learning platform needs the same model.

| Data | Risk of Stale Read | Contract to Consider | Appropriate UX |
| --- | --- | --- | --- |
| **Finalized exam score** | Learner sees conflicting scores or broken gating | Transactional source of truth, consistent reads as required | "Published", official timestamp/version |
| **Submission status** | User re-submits causing duplicates | RYW / idempotency and clear commit states | "Submitting", "Received", receipt ID |
| **Learning progress** | Progress bar jumps backward across devices | RYW + monotonic reads; eventual across replicas if acceptable | Version tracking, pending sync, refresh |
| **Lesson view count** | Rarely impacts critical decisions | Eventual / batch aggregation if business allows | "~N views", periodic updates |
| **Leaderboard** | Rankings can shift slightly late | Point-in-time snapshot or bounded staleness | "Updated at 10:00" |
| **Notifications** | Can arrive delayed or duplicated | Eventual delivery + dedup + read status | Show timestamps, deduplicate alerts |
| **Course access permissions** | Wrongly granting or denying access | Read sufficiently fresh auth source; secure by default | Avoid stale caches for grants/revocations |
| **Static lesson content** | Minutes of caching tolerable when versioned | CDN/eventual cache with invalidation/versioning | Versioned URLs, reload trigger |

### 15.1. Do Not Pay Strong-Coordination Costs Where Unneeded

View counters can flow through event streams and batch aggregation. Requiring every page view to synchronously coordinate a global multi-region counter adds massive cost without commensurate learner benefit.

### 15.2. Never Use Blind Eventual Consistency for Critical Decisions

If billing shows "paid" while authorization still reads a stale cache, a learner gets unfairly blocked. Conversely, if a stale permission cache continues **allowing access after revocation**, you have a security breach.

Separate **actions tolerating stale reads** from decisions requiring **authoritative verification** per policy.

### 15.3. Storage Consistency Alone Does Not Determine UX

Even over an eventually consistent store, apps build trustworthy UX by:

- Distinguishing **pending vs. committed** states.
- Tracking session **min version**.
- Returning **timestamps/versions/watermarks** in APIs.
- Ignoring late stale responses if a newer version is already displayed.
- Offering **refresh** and honest sync/error feedback.

Still, **hiding stale UI locally does not make backend data stronger**. Business decisions must rely on proper backend consistency, not client-side display tricks.

## 16. UI Example Handling Asynchronous Updates

A learner taps "Complete" on a phone:

```mermaid
sequenceDiagram
    participant U as Learner
    participant UI as Application
    participant API as API
    participant DB as Write Store
    participant RP as Read Replica
    U->>UI: Tap "Complete"
    UI->>UI: Show "Saving..."
    UI->>API: POST /progress with idempotency key
    API->>DB: Transaction recording progress
    DB-->>API: Commit + version 42
    API-->>UI: COMMITTED, version=42
    UI->>UI: Show "Saved", min_version=42
    UI->>API: GET /progress?min_version=42
    API->>RP: Read; replica at version=41
    RP-->>API: Below min_version
    API->>DB: Read fresh source or wait per policy
    DB-->>API: progress=70, version=42
    API-->>UI: progress=70, version=42
```

### 16.1. Why Not Show "Success" the Instant the User Taps?

Apps can **optimistically render** while in flight, yet must visually distinguish **unconfirmed** state. If the request fails, roll back or hold in a sync queue per contract—never silently claim commit succeeded.

### 16.2. Losing Connectivity Right After Server Commit

```text
Client sends POST → server commits → response lost.
Client does not know whether commit happened.
```

If the client retries, you need an **idempotency key** or status-lookup endpoint to prevent duplicate side effects. RYW and linearizability **do not replace idempotency** on side-effecting operations.

### 16.3. What If the Replica Cannot Catch Up?

APIs need a bounded wait and a contract-compliant fallback: read from a fresher source, return "not ready yet, retry," or serve stale **when users explicitly opt into approximate views**. Never hang indefinitely just to preserve a "strong" badge.

### 16.4. Cross-Device Continuity Requires Propagating Observation Watermarks

If the phone knows `version=42` while the laptop does not, device-local monotonic reads alone do not force the laptop to see version 42. You can persist minimum versions at the account level, push sync events, or force a strong read after completion actions.

### 16.5. "Saved on Device" Must Differ from "Saved on Server"

Offline mode can use a local outbox:

```text
OFFLINE_PENDING (stored locally)
    ↓ network returns
SENDING
    ↓ server confirms commit
COMMITTED
    ↓ other views catch up
VISIBLE_ACROSS_SELECTED_VIEWS
```

Never label `OFFLINE_PENDING` as `COMMITTED` when a learner needs certainty an assignment beat a deadline.

## 17. Caches, CDNs, Materialized Views, and End-to-End Consistency

The primary store may obey a strict model while aggregated APIs or CDNs still serve stale data.

```text
Primary DB holds version 42 (committed)
        │
        ├── Read replica: version 41
        ├── Redis/app cache: progress=60, 20s TTL left
        ├── Materialized dashboard: refreshes every 1 minute
        └── Browser cache: stale JSON copy
```

### 17.1. Each Layer Has Its Own Contract

A read traverses:

```text
Browser → CDN → API → app cache → read replica → DB
```

To claim **`GET /progress` is linearizable**, every layer on that read path must **honor the contract**, or bypass/validate versions whenever cached layers fall short. Configuring strict DB transactions alone **is not enough**.

### 17.2. Cache Invalidation

After a write commits, an application may:

- Delete affected cache keys.
- Update caches carrying version tags.
- Emit invalidation events.
- Use short TTLs or background refresh.
- Version keys directly (e.g., content-hashed static assets).

Each technique has failure modes: invalidations can arrive late or drop, and a stale read-miss refill can finish after a write and **re-populate old data** unless version/ordering guards prevent it.

### 17.3. Stale-While-Revalidate

Caches can immediately return stale items while refreshing asynchronously. Useful for **freshness-tolerant content**, unsuitable unconditionally for **access permissions, submission confirmation, or financial actions**.

### 17.4. Materialized Views Are Copies of Aggregated Results

A precomputed "total course score" dashboard may refresh on schedule or events. It serves fast, yet carries its own **snapshot timestamp and lag**. Displaying `updated_at` or `source_version` clarifies why totals lag behind detail screens.

### 17.5. Do Not Equate TTL with Strict Bounded Staleness

TTL bounds how long a cache layer holds a record, yet **data age prior to caching** and upstream lag can make end-to-end age exceed local TTL. Guaranteeing "at most 5 seconds stale" requires reasoning across **the entire pipeline and timestamps/versions**, not merely setting `TTL=5`.

## 18. Replication: Copying Data Does Not Automatically Pick a Consistency Model

Systems organize replicas in several common topologies:

| Model | Conceptual Write Path | Key Considerations |
| --- | --- | --- |
| **Single-leader** | One leader sequences writes; followers pull/receive updates | Failover, leader election, follower lag |
| **Multi-leader** | Multiple nodes accept writes | Conflicts, cross-region ordering, merges |
| **Leaderless** | Client/coordinator writes/reads multiple replicas | Quorums, versioning, read repair, contention |
| **State machine replication** | Nodes apply an identical agreed command sequence | Consensus, log ordering, failover, read path |
| **Cache / derived replica** | Built asynchronously from source or event streams | Propagation delay, invalidation, freshness watermarks |

Being **single-leader** does not automatically make reads linearizable: the system might ACK at the leader while serving reads from lagging followers. Performance depends on workload and implementation.

### 18.1. Leader and Followers

```mermaid
flowchart LR
    A["Client write"] --> L["Leader: orders writes"]
    L --> F1["Follower 1"]
    L --> F2["Follower 2"]
    R["Client read"] --> F2
```

If Follower 2 has not applied the latest write, reading it returns stale state. Strong reads require **explicit read-source selection** or **freshness verification protocols**, not merely having a leader.

### 18.2. Synchronous vs. Asynchronous Is Not a Binary Switch

Replication may wait for some replicas before ACKing writes, or queue asynchronously. Clarify:

- Does ACK mean **received in memory**, **logged**, **fsynced durably**, or **applied to queryable state**?
- How many replicas must confirm?
- If a replica is unreachable, do writes **wait, fail, or proceed**?
- Does the read path follow the same commit order and verify the leader is still valid?

Never equate "synchronous replication = linearizability" without verifying read rules, elections, split-brain protection, and commit completion.

### 18.3. Failover Can Expose Stale Data

```text
Leader A receives W(v42) and ACKs early.
Follower B only has up to v41.
A crashes; B becomes leader.
Client reads → v41.
```

If W(v42) was contracted as **committed** under a strong guarantee yet failover drops it, linearizability breaks. Strong protocols enforce **commit rules, quorum elections, and protections forbidding new leaders from omitting committed entries**.

### 18.4. Split-Brain

Two nodes both believing they are leader and committing conflicting updates without arbitration cause **split-brain**. Systems needing a single write history use terms/epochs, quorum leadership, fencing, or related mechanisms to stop **deposed leaders from committing further writes**.

A **health check** showing a node is alive never proves it still holds **leadership authority**.

## 19. Read–Write Quorums: Intersection Conditions and Limits

In a simple model with `N` replicas, writes wait for `W` replicas and reads query `R` replicas.

The familiar rule:

\[
R + W > N
\]

ensures **any read quorum and write quorum overlap** provided both are chosen from **the same fixed set of N replicas**, counted accurately, without fallback nodes breaking intersection.

### 19.1. Example N = 3

With `N=3`, `W=2`, `R=2`:

```text
Replicas: A, B, C
Write quorum: A, B
Read quorum:  B, C
Overlap at B.
```

`2+2>3` ensures at least **one replica in common** in that model.

### 19.2. Intersection Alone Is Not Linearizability

To return the **latest valid value**, clients/coordinators must also handle:

- Version numbering and comparison rules.
- Concurrent writes and conflicts.
- Replicas replying with unapplied/stale data.
- **Read repair**, write-back, and read validation.
- Incomplete/partial writes.
- Leader changes and membership reconfiguration.

Thus **`R+W>N` is a helpful structural condition, not sufficient proof of linearizability** in real systems.

### 19.3. Sloppy Quorums and Hinted Handoff

Some designs write to **fallback nodes** when designated owners are unreachable (*sloppy quorum*) and hand updates back later. Once participants fall outside the fixed set N, naive `R+W>N` arithmetic **no longer guarantees intersecting the newest write**.

This trades freshness for availability during faults, which documentation must state clearly.

### 19.4. Quorums Can Still Serve Stale Data in Eventual Systems

Even with `R`/`W` set to quorum sizes, a system using different versioning/conflict-repair rules may still guarantee only eventual consistency or a weaker level. **An API parameter named `QUORUM` does not replace reading its consistency specification.**

### 19.5. Writing 3 Replicas Is Not Safe If All 3 Die

Durability depends on **durable disk flushes vs. RAM buffers**, fault domains, and recovery procedures. Replication ACK count alone does not prove `fsync` occurred or that data survives a whole-region power outage.

## 20. Consensus, Leader Election, and an Agreed Log

Consensus algorithms like **Raft** and **Paxos** solve **reaching agreement on values or decision order** across multiple nodes under a defined fault model.

### 20.1. Replicated Log Sketch

```text
Leader log:
  [index 7: set progress 60]
  [index 8: set progress 70]  ← committed per protocol

Follower A:
  [index 7] [index 8]

Follower B:
  [index 7]             ← index 8 not yet applied
```

A replicated state machine orders commands in a **shared log**. If Follower B serves reads directly from un-updated local state, it still returns 60 even after index 8 commits—**linearizable reads require explicit freshness steps**.

### 20.2. Consensus Uses Quorums, Yet Not Every Read Needs Full Quorum Round-Trips

Implementations may use leader reads, read-index checks, leases, or other protocol mechanisms to serve valid reads. Each relies on strict preconditions involving **current leadership, quorums, clock bounds, or authority validation**; never assume reading any nominal leader node is automatically linearizable.

### 20.3. Majorities and Fault Tolerance

With 3 nodes and majority quorums, operations can proceed when **2 valid nodes communicate**. If partitioned into 1 and 2, the minority cannot finish quorum-requiring operations.

This reflects the **partition availability trade-off**; it does not mean the isolated node lost its stored data or failed hardware-wise.

### 20.4. Consensus Does Not Automatically Give Multi-Object Transactions

An ordered log supports strong consistency within its scope. Multi-shard/multi-key transactions still require **atomic commit protocols, isolation, and cross-group coordination**; running Raft per shard **does not automatically make cross-shard transactions strict serializable**.

### 20.5. Never Assume "Consensus Always Requires 3 Nodes"

Three nodes is an accessible textbook example for surviving one crash under majority rules. Real deployments vary node counts, voter configurations, and trade-offs. Focus on **quorum/intersection analysis and failure assumptions**, not memorizing a single magic number.

## 21. CAP: Consistency vs. Availability Under Network Partitions

The **CAP theorem** relates three terms:

- **C – Consistency:** in CAP typically denotes **linearizability** of operations on shared data objects, not SQL constraints or business rules.
- **A – Availability:** in the formal CAP model, every request sent to a non-failing node must receive a non-error response even during a partition; not merely "high uptime."
- **P – Partition tolerance:** the system operates under a model where **messages between subsets of nodes may be dropped or arbitrarily delayed**, disconnecting them temporarily.

### 21.1. Two-Region Disconnect Scenario

```mermaid
flowchart LR
    C1["Region A client"] --> A["Replica A"]
    C2["Region B client"] --> B["Replica B"]
    A -. "NETWORK PARTITION: unreachable" .- B
```

Suppose:

1. Both replicas start with `x=0`.
2. A receives write `x=1`.
3. B, disconnected from A, receives read `x`.

If A **acknowledges write success** and B must **immediately return a read success without knowing about the write**, B risks returning 0, violating linearizability for this history.

### 21.2. Two Choices Imposed by the Model

To preserve **linearizability**, the system may force a subset of nodes **not to complete** operations they cannot verify (blocking, erroring, or rejecting writes). That sacrifices **CAP-A** on that side.

To let isolated groups **continue accepting and succeeding independently**, the system serves potentially stale reads or accepts conflicting writes for later reconciliation, giving up **CAP-C / linearizability** across those histories.

### 21.3. Not a Permanent "Pick Two of Three" Rule

Saying "a CP system is never available" misunderstands reality. When **no partition exists**, systems routinely achieve both strong consistency and high availability. CAP defines a **limit during network partitions** in the formal model, not an all-weather ranking formula.

### 21.4. "P" Is Not Optional Over Real Networks

Whenever nodes span networked machines, partitions can happen. You cannot abolish link failures by declaring "we pick CA" on a brochure. Design must define behavior **when partitions actually happen**.

### 21.5. CAP Does Not Capture Every Trade-Off

Even without partitions, stronger guarantees often carry coordination and latency costs. The **PACELC** framework reminds engineers of both the **Partition (P) availability/consistency trade-off** and the **Else (E) latency/consistency trade-off**—an analytical aid rather than a rigid law claiming every C system is slower than every E system.

### 21.6. User Experience During Partitions

| Policy | Behavior for Progress Requests | UX Message to Consider |
| --- | --- | --- |
| Keep strong reads/writes; lack quorum | Certain operations cannot finish | "Temporarily unable to confirm; please retry" |
| Accept local writes; sync later | Stored on device, not globally committed | "Saved on device; awaiting sync" |
| Eventual reads from reachable replica | May return stale data | "Metrics updated as of version/time..." |

Never label an unconfirmed write **"submitted successfully"** merely to make the UI appear highly available.

## 22. Latency, Timeouts, and Performance Across Models

### 22.1. A Simple Latency Comparison

Suppose local cache reads take `L_local` while remote quorum confirmation takes `L_quorum` normally. In a given environment:

\[
L_{\text{local}} < L_{\text{quorum}}
\]

may hold, yet this **is not a universal law**. Cold cache misses, distant endpoints, or lock contention can invert real timings.

### 22.2. Tail Latency Matters

When requests wait on **multiple replicas/responses**, p95/p99 latency tracks slow nodes, retransmissions, and timeouts. Batching or flexible quorums can reduce overhead yet increase staleness or alter risk boundaries.

### 22.3. Backpressure and Availability

Queueing unbounded local writes forever just to "always return OK" can cause **backlogs to exhaust memory/disk**, eventually losing data or crashing services. Eventual designs still need:

- Bounded queues or storage quotas.
- Tracking age of unsynced updates.
- Retries/backoff distinguishing permanent errors.
- Alerts when thresholds approach.
- Clear rejection policies when **no more work can be accepted**.

Keeping a service nominally responsive by hiding unbounded unsynced backlogs is not sustainable.

### 22.4. Replication Lag Is an Operational Variable, Not a Constant Law

How fast replicas catch up depends on write throughput, bandwidth, RTT, log apply speed, contention, disk I/O, payload sizes, and incidents. If sustained write rate exceeds apply rate, **lag grows unboundedly** until load drops or systems recover.

### 22.5. Match Coordination Costs to Product Risk

For **official exam scores**, paying latency for strongly confirmed writes/reads makes sense. For **30-minute view totals**, approximate batch counts suffice. Choose consistency by **the cost of stale or wrong data**, not technology buzzwords.

## 23. Concurrent Writes and Conflicts Are Not Replication Lag

A **lag** scenario:

```text
A receives W1=70; B still has 60.
B receives W1; both A and B become 70.
```

A **conflict** scenario:

```text
A and B partition, both starting at 60.
A receives W1=70 from phone.
B receives W2=65 from laptop.
Neither write knew of the other.
After reconnection: need a policy for W1 and W2.
```

Merely "waiting for replication" yields **no single obvious business outcome** here. You need an explicit **conflict-reconciliation contract**.

### 23.1. Last-Write-Wins (LWW)

Systems can keep the record with the "largest" version/timestamp per rule. Pros: trivially converges if all replicas apply the same rule. Cons:

- Concurrent updates can be **silently lost**.
- Skewed physical clocks create counterintuitive winners.
- A chronologically "later" timestamp is not always **the higher-priority business intent**.

### 23.2. Optimistic Concurrency Control

APIs can require clients to pass `expected_version`:

```text
Client reads version=41.
Client requests: update progress=70 IF version=41.
Server commits only if current version is still 41.
If already 42 → reject as conflict, return latest state.
```

This prevents **silent lost updates** when two clients overwrite the same object. Implementable via transactions or compare-and-swap, though it does not automatically merge divergent edits if merging is desired.

### 23.3. Versions May Not Form a Total Order

In asynchronous multi-leader setups, concurrent updates can have **incomparable version vectors**. Simple per-node incrementing integers cannot establish which update causally followed the other.

### 23.4. Domain-Aware Merging

If two devices **mark two distinct lessons completed**, a sensible policy is **taking the union of completed lesson IDs**, rather than overwriting the entire list from one device and dropping the other's progress.

Yet if learners can **uncheck completed lessons**, naive set union **cannot represent deletions**. Data modeling must distinguish **monotonic** growth from reversible/editable states.

## 24. CRDTs: Resolving Conflicts via Data Structures with Merge Rules

**Conflict-free Replicated Data Types (CRDTs)** are data structures and protocols engineered so replicas **converge under suitable assumptions** even when updates arrive out of order, duplicated, or merged along different paths.

### 24.1. Three Useful Merge Properties

In many **state-based CRDTs**, state merge obeys:

- **Commutativity:** `merge(a,b) = merge(b,a)`.
- **Associativity:** `merge(merge(a,b),c) = merge(a,merge(b,c))`.
- **Idempotence:** `merge(a,a) = a`.

These properties guarantee states **duplicated, reordered, or regrouped** in transit converge to the exact same merged result.

### 24.2. G-Counter Example: Increment-Only

With 3 replicas A, B, C, each tracks its own slot in a vector:

```text
Initial:      [0,0,0]
A adds 2:     [2,0,0]
B adds 3:     [0,3,0]

Component-wise max merge:
              [max(2,0), max(0,3), max(0,0)]
            = [2,3,0]
Total value = 2+3+0 = 5.
```

### 24.3. Python Illustration of G-Counter Merge

```python
from typing import Sequence


def merge_gcounter(left: Sequence[int], right: Sequence[int]) -> tuple[int, ...]:
    if len(left) != len(right):
        raise ValueError("Replicas must agree on vector dimension")
    if any(x < 0 for x in left) or any(x < 0 for x in right):
        raise ValueError("G-counter entries must be non-negative")
    return tuple(max(a, b) for a, b in zip(left, right))


def value(counter: Sequence[int]) -> int:
    return sum(counter)


a = (2, 0, 0)
b = (0, 3, 0)
merged = merge_gcounter(a, b)
print(merged, value(merged))  # (2, 3, 0) 5
```

This snippet illustrates **merging existing state vectors**. In real G-counters, each entry may only be incremented by its designated replica under membership/identity rules—never allow arbitrary replicas to mutate shared entries like a plain global counter.

### 24.4. G-Counters Cannot Decrement

To support reversals/decrements, study **PN-counters**, which pair two G-counters (increments and decrements) in supported models. Still, free addition/subtraction does not enforce domain rules like **non-negativity, caps, or permissions**.

### 24.5. Set CRDTs and Element Removal

For completed lesson IDs, a **grow-only set** merges via union when items are only **added**. Supporting **un-completion** requires explicit removal semantics (such as observed-remove set variants, add-wins or remove-wins).

Different conflict rules yield **different results under concurrent add and remove**. There is no single "set CRDT" universally right for every domain.

### 24.6. CRDTs Do Not Enforce Multi-Object Invariants

A converging G-counter does not prevent overselling "the last seat in class" when two users enroll concurrently on partitioned replicas. **Caps, uniqueness, and bounded quotas** typically demand coordination or pre-allocated escrow rules.

### 24.7. When Are CRDTs Valuable?

CRDTs shine when:

- Local writes/progress are required even while disconnected.
- Data admits **semantically valid merges**.
- Propagation lag before global visibility is acceptable.
- Post-sync convergence matters more than instant global ordering.

They never excuse skipping **authentication, authorization, metadata size bounds, memory limits, or external side-effect handling**.

## 25. Per-Key Consistency Differs from Multi-Key Transactions

A single learning-platform action might update several fields:

```text
submission.status = "GRADED"
submission.points = 9
course_progress.completed_count = 5
course_progress.percentage = 100
notification_event = "RESULT_READY"
```

These may span **multiple rows, tables, keys, or services**. **Linearizable per-key reads/writes** do not guarantee readers observe **all of these updates atomically as one unit**.

### 25.1. Atomicity and Isolation

- **Transaction atomicity:** all operations in the unit commit together or none do per contract.
- **Isolation:** defines what concurrent transactions can observe from one another.
- **Linearizability:** constrains operation ordering relative to real time.

With **strict serializability** for transactions, transaction history is equivalent to a valid serial execution **preserving real-time order of non-overlapping transactions**.

### 25.2. Serializability Does Not Always Enforce Real Time

**Serializability** guarantees transactions equate to **some valid serial schedule**, yet by itself **does not force that serial order to match real-time completion precedence** across clients.

**Strict serializability** adds that real-time precedence constraint at the transaction level, analogous to linearizability.

### 25.3. Snapshot Isolation Differs from Serializability

Many DBMSs offer **snapshot isolation**, letting transactions read a consistent snapshot and check write–write conflicts. However, snapshot isolation **is not full serializability in all cases**.

A classic anomaly is **write skew**: two concurrent transactions read a shared precondition and write **disjoint rows**, leaving a final state violating a cross-row invariant.

### 25.4. Write Skew Example

Two proctors A and B cover an exam; business policy requires **at least one proctor always on duty**:

```text
Initial: A.on_duty=true, B.on_duty=true

T1 reads: both A and B on duty → take A off duty.
T2 reads: both A and B on duty → take B off duty.

T1 writes A.on_duty=false.
T2 writes B.on_duty=false.

Final state: both off duty → invariant broken.
```

Because the two transactions update **different rows**, simple write–write conflict detection misses this logical race. Enforcing cross-row invariants requires **appropriate isolation levels, explicit locking, constraints, or serialization logic** matching the DBMS.

### 25.5. Distinguish from Replica Eventual Consistency

A transaction can execute flawlessly under strict isolation on the primary while an **asynchronous read replica** serves a stale snapshot. Conversely, a per-key linearizable store still needs **multi-key transactions** for multi-key invariants. These are **two separate design dimensions**.

### 25.6. 2PC Is Neither Consensus Nor 2PL

- **Two-phase commit (2PC):** atomic commit/abort coordination protocol across participants; classic variants can block if the coordinator crashes.
- **Two-phase locking (2PL):** concurrency-control protocol governing **lock acquisition and release** to achieve isolation properties.
- **Consensus:** protocol for agreeing on values/log order despite node/network faults.

They share "two-phase" or coordination themes yet **solve distinct problems**. They can complement one another, yet adding 2PC alone does not make arbitrary transactions strict serializable or undo external side effects.

## 26. Retries, ACKs, and "Once" Are Three Different Contracts

Over networks, clients cannot tell whether a request ran when the response vanishes.

```text
Client: POST /submissions/sub-9381/finalize
    ↓
Server: commits successfully
    ↓
Network: response dropped
    ↓
Client: times out; outcome unknown
```

### 26.1. Why Can Retries Cause Duplicates?

If retrying creates a second submission or awards points twice, business logic breaks even if every individual storage write is linearizable.

### 26.2. Idempotency Keys

An API can accept:

```json
{
  "idempotency_key": "submit-9381-unique-request",
  "submission_id": "sub-9381",
  "action": "finalize"
}
```

Inside the transaction, the server stores a record proving the key was processed, detects repeats, and returns the stored outcome without repeating side effects.

**Idempotency also needs policies**: retention TTL, caller scoping, conflict rejection when payloads differ with the same key, and ensuring all side effects participate safely.

### 26.3. At-Most-Once, At-Least-Once, and Exactly-Once

| Guarantee | Consequence Within Scope | Watch Out For |
| --- | --- | --- |
| At-most-once | Work may drop without retries | Unsuitable for mandatory operations |
| At-least-once | Redelivers to prevent loss | Consumers must deduplicate |
| Exactly-once | Scoped guarantee under strict assumptions | Does not automatically make external DBs or emails once-only |

Message broker **delivery guarantees** and database **consistency guarantees** are separate contracts. Inspect the handoff where delivery, DB commit, ACK, and worker crashes meet.

### 26.4. Transactional Outbox

When a DB commit must both save a grade and publish a "graded" event, write **the grade and an outbox row in the same DB transaction**, then let a publisher emit events afterward. This prevents losing **publishing intent** after commit, though publishers can still emit duplicates prior to marking sent—consumers still need idempotency.

### 26.5. Versions and Idempotency Do Not Replace Each Other

- **Version preconditions** catch stale reads and prevent unintended overwrites.
- **Idempotency keys** recognize **retries of the same logical business request**.

A submission system often needs **both**.

## 27. Data Modeling Shapes Mergeability

Design should start from **business semantics of updates**, not slapping on LWW and calling lost edits acceptable.

### 27.1. Overwriting Full Snapshots

```json
{
  "student_id": 1,
  "completed_lessons": [101, 102]
}
```

If a laptop reads `[101]` and overwrites the whole array after the phone added `102`, **`102` is lost**. Full-list overwrites invite lost updates without versions or merges.

### 27.2. Sending Semantic Operations

Instead of "here is the whole list," clients can send:

```json
{
  "request_id": "evt-9381",
  "operation": "mark_lesson_completed",
  "lesson_id": 102
}
```

If lesson completion is an **append-only monotonic event**, servers can merge completed IDs and deduplicate by `request_id`/business key. This **is not sufficient alone** if learners can undo completions or completion depends on graded quiz checks.

### 27.3. State vs. Event

- **State:** "progress is currently 70%."
- **Event:** "lesson 102 marked completed at version/timestamp X."

Event logs aid derived views, audits, and async distribution; however, **storing events does not make downstream consumers immediately synchronized**, and duplicate/out-of-order deliveries remain real concerns.

### 27.4. Business Transitions

```text
SUBMITTED → GRADED → PUBLISHED
```

If a consumer observes `PUBLISHED` before `GRADED` without causal ordering, UI breaks. Carry `version/sequence`, preserve per-entity ordering, or buffer until prerequisites arrive.

### 27.5. Event Sourcing Does Not Automatically Solve Conflicts

If two partitioned sites emit events mutating the same entity, you still need **valid ordering rules, idempotency, and conflict resolution**. Separate local logs do not magically form one trustworthy global total order.

## 28. Dual-Region Design: Where Do Writes and Reads Go?

Suppose the platform runs regions **A** and **B**. Let us compare three conceptual strategies.

### 28.1. Strategy 1 — Consistent Reads and Writes Through One Authoritative Source

```text
Client A ─────┐
              ├──► Primary API/transaction ──► Strongly contracted DB/log
Client B ─────┘
```

Pros: clear commit point and write ordering. Trade-off: distant users see **higher latency**, requiring strong source availability and failover design.

If APIs read from local caches/replicas, they must enforce **freshness contracts** as analyzed earlier.

### 28.2. Strategy 2 — Multi-Region Asynchronous Replication

```text
Region A client → API A → Replica A ───┐
                                       │ async sync / merge
Region B client → API B → Replica B ───┘
```

Pros: low-latency local intake, local availability during partitions. Trade-off: **conflicts, lag, stale reads, and complex merges**.

Never claim operations are **globally committed** when only saved locally.

### 28.3. Strategy 3 — Differentiate by Data Requirements

A common practical architecture:

```mermaid
flowchart LR
    UI["Web/Mobile client"] --> API["API with auth & idempotency"]
    API --> C["Strong transactional store: submissions, grades, permissions"]
    C --> O["Outbox / event stream"]
    O --> V["Derived views: progress, notifications, dashboards"]
    API --> V
    V --> CDN["Caches for eligible content/metrics"]
```

In this design:

- **Critical decision data** uses strong authoritative sources.
- **Derived views** accept documented propagation lag.
- Reads requiring `min_version` route to sufficiently fresh sources.
- UI clearly distinguishes **local pending**, **committed**, and **derived/stale** views.

### 28.4. One Product Can Mix Multiple Consistency Levels

You rarely need "strong for the whole company" or "eventual for everything." Evaluate **each dataset, operation, and observation path** by actual risk.

### 28.5. Authorization and Isolation Never Wait on Eventual Sync

Using eventual consistency for dashboards never excuses returning another tenant's grades due to buggy cache keys. **Authorization and tenant isolation** must be enforced at authoritative boundaries, never bypassed for speed.

## 29. Case Study A — Published Exam Grade Shows Two Different Values

**Scenario:** An instructor grades a submission as 9 on the primary database. A learner opens the results page in another region and sees 7, then refreshes and sees 9.

### 29.1. Diagnostic Questions

1. When did the API return the **commit ACK** for the grade update?
2. Did the read returning 7 begin **before or after** that commit?
3. Which read replicas, caches, or materialized views did the read traverse?
4. Did **another valid grade edit** happen in between?
5. What versions correspond to 7 and 9?
6. Does the page promise **the latest official published grade** or a lagging summary snapshot?

### 29.2. If the Contract Promises Linearizable Reads

If writing 9 completed before the read of 7 started, with no other writes and a linearizable endpoint guarantee, then **returning 7 violates the contract** under the simple model. Fix the read path—do not tell learners "just refresh a few times."

### 29.3. If the Contract Is an Eventual Derived View

If the page is designed as a summary lagging by a few seconds, seeing 7 can comply **when users know data may lag**. Still, never treat that lagging copy as **authoritative pass/fail eligibility** when fresh truth is required.

### 29.4. Design Approach

- Publish grades transactionally.
- Attach explicit `grade_version` or `published_at`.
- Read authoritative scores from sources meeting freshness guarantees.
- Update caches/derived views by version.
- Stamp "as of ..." on non-real-time reports.

## 30. Case Study B — Offline Study and Deferred Sync

**Scenario:** A learner studies on two devices over flaky connectivity. Phone marks lesson 101 complete; laptop marks lesson 102 complete while offline.

### 30.1. Fragile Approach That Loses Data

Each device saves the entire array:

```text
Phone:  [101]
Laptop: [102]
On reconnect, LWW picks Phone's list → 102 vanishes.
```

### 30.2. If Operations Are Append-Only Completions

Represent events instead:

```text
mark_completed(student=1, lesson=101, request=a)
mark_completed(student=1, lesson=102, request=b)
```

After syncing, the resulting set is **{101, 102}** if all valid events arrive and merge via idempotent set union.

### 30.3. If Un-Completion or Grade Edits Are Allowed

Pure union fails because it cannot express **removal**. Choose explicitly:

- Remove-wins or add-wins under concurrency.
- Version preconditions and user conflict prompts.
- Appropriate CRDT merge semantics.
- Server authority for certified final states.

### 30.4. Transparent Sync UX

An offline UI should communicate clearly:

```text
✓ Saved on device
↻ Waiting to sync (2 changes)
✓ Synced with account at 10:24
! Conflict on lesson 102; choose a version
```

These labels are illustrative. Never reuse one generic ✓ icon for both **local pending** and **server committed** when deadlines are at stake.

## 31. Case Study C — Leaderboards and View Counters

**Scenario:** The platform shows "2,480 views" on a lesson page, while analytics has recorded 2,520 events.

### 31.1. Is That Automatically a Bug?

Not necessarily. A public counter may update in minute batches. Check:

- Does the counter count **raw events** or **deduplicated valid views**?
- Where were events ingested/ACKed?
- Is a replica or consumer lagging?
- Does the UI display a **snapshot timestamp**?
- Does any authorization or scoring rule rely on exact live view counts?

### 31.2. Derived Metrics vs. Source of Truth

Event stores hold raw facts; dashboards show **derived views**. Differences within published lag SLAs can be **compliant**, though lag and drift must still be monitored.

### 31.3. Counters Under Retries

If view events redeliver, naive consumers increment twice. **Eventual consistency does not fix duplicate deliveries.** Deduplicate by event ID or use semantics matching the KPI.

### 31.4. Suitable UX

Leaderboards should show **when they were last updated**, optionally track snapshot versions, and avoid claiming "real-time rankings" when refreshed in batches.

## 32. Diagnosing Cross-Region Mismatches

Do not start with "flush all caches" before identifying which consistency contract applies.

### 32.1. Capture Correlated Operation Histories

Critical reads/writes benefit from structured telemetry:

```json
{
  "request_id": "req-9381",
  "object_id": "student-1/progress",
  "operation": "read",
  "region": "B",
  "returned_version": 41,
  "required_min_version": 42,
  "timestamp": "2026-11-29T10:24:00Z"
}
```

This is an **illustrative log format**; avoid logging unnecessary PII and enforce access controls. A single machine's wall-clock timestamp cannot prove real-time precedence across skewed clocks.

### 32.2. Verify Whether the Write Committed

- Which ACK type did the client receive?
- Is there a transaction ID, log index, or version?
- What state does the primary/leader show?
- Which replicas applied the change?
- Did any rollback or failover happen?

### 32.3. Trace the Full Read Path

```text
Client → browser cache → CDN → API → cache → replica → primary
```

Locate **the first hop returning a version lower than expected**. Primary at 42 with Redis at 41 differs completely from a write lost at the leader.

### 32.4. Distinguish Four Root Causes

| Symptom | Likely Cause | Evidence Required |
| --- | --- | --- |
| A=42, B=41, later B=42 | Replication lag | Apply position/lag and queue depth |
| A=42, B=43 under concurrent writes | Conflict / version ordering | Write history, vectors/epochs, merge policy |
| Write ACKed, failover reverts to 41 | Lost ACKed write or weaker ACK contract | Commit index, election, durability config |
| DB=42, UI=41 | Stale cache / derived view / client state | Cache keys/TTLs/versions, response headers |

### 32.5. Preserve Diagnostic Evidence During Incidents

Immediately restarting every node or flushing caches wipes **replication logs, version state, and unapplied queues**. When safe and authorized, snapshot key metrics before intervening while prioritizing recovery and data safety.

## 33. Measuring and Monitoring Data Staleness

Monitoring "99.9% HTTP 200" says nothing about what users actually saw. An eventually consistent service can return 200 constantly while serving **minutes-old data**.

### 33.1. Essential Metrics

| Metric | Meaning | Slice By |
| --- | --- | --- |
| `write_ack_latency_ms` | Time to confirm writes per contract | Write type, region, consistency level |
| `read_latency_ms` | Read response duration | Read source, region, endpoint |
| `replica_apply_lag_ms` | Apply lag behind source | Replica, partition/shard |
| `replication_queue_depth` | Pending updates in backlog | Node, link, data type |
| `oldest_unapplied_age_ms` | Age of oldest unapplied update | Region and queue |
| `read_version_gap` | Gap between returned version and reference | Key/partition, consistency level |
| `ryw_violation_count` | Reads older than session watermark where RYW applies | Client/session, endpoint |
| `monotonic_read_regression` | Session saw newer version then older | Session, region switch, cache |
| `conflict_rate` | Frequency of concurrent writes needing resolution | Object type, region |
| `failed_min_version_reads` | Reads failing freshness requirement | Region, deadline |
| `cache_stale_hit_ratio` | Rate caches serve stale entries per criterion | Cache tier, TTL |
| `commit_to_visible_ms` | Time from commit until visible on target view | View, region, SLO |

### 33.2. Define Version Gap Precisely

On **a shard with monotonically increasing log indexes**:

\[
\operatorname{version\_gap} =
\operatorname{committed\_index} -
\operatorname{applied\_index}.
\]

If a replica applied index 41 while source committed 44, the gap is 3 **log entries**. It **does not mean** 3 seconds or 3 updates to the same key, as logs carry mixed keys and varying entry costs.

### 33.3. Never Rely Solely on Wall-Clocks

Subtracting timestamps across two hosts requires validating **clock synchronization, sources, offsets, and instrumentation**. Negative lag from clock skew does not mean a replica came from the future.

Where **log positions, versions, or watermarks** exist, they reliably track logical progress. Whenever absolute durations are reported, document clock assumptions.

### 33.4. Distributions Matter More Than Averages

A 200 ms average replication lag can hide one stuck replica lagging 20 minutes. Inspect p95/p99, max, **oldest unapplied age**, freshness SLO breach rate, and regional breakdown.

### 33.5. Dashboards Should Expose Freshness

Example:

```text
Official grades:        version 42 (committed)
Course statistics:      snapshot at 10:24 UTC
Approximate views:      aggregated through offset 93810
Sync health:            Region B replica 3 versions behind
```

Avoid exposing raw internal offsets directly to learners—translate into **"Updated as of 10:24"** or **"Syncing"** while giving ops full diagnostic metadata.

## 34. Testing Consistency with Histories and Controlled Faults

Testing linearizability cannot rely on running one write and one read **on a single node under healthy conditions**. Exercise interleaved histories across clients, nodes, and fault modes.

### 34.1. Recording Operation Histories

A test harness can log:

```json
[
  {
    "client": "A",
    "op": "write",
    "value": 70,
    "invoke_monotonic_ns": 100,
    "complete_monotonic_ns": 200,
    "result": "OK"
  },
  {
    "client": "B",
    "op": "read",
    "invoke_monotonic_ns": 250,
    "complete_monotonic_ns": 300,
    "result": 60
  }
]
```

In a simulation sharing a **single trustworthy monotonic clock**, this history proves **non-linearizability** for an initial register 60 with a single write 70 completing before the read began.

Across **separate machine clocks**, use a harness coordinating invocation/completion barriers rather than blindly comparing raw per-host nanosecond counters.

### 34.2. Linearizability Checkers

A checker searches for a **valid sequential execution** matching:

- Real-time order of non-overlapping operations.
- The object's sequential specification (register/counter/queue).
- Observed return values of completed reads.

If **no valid schedule exists**, the history violates the object model. Operations ending in **timeouts or unknown outcomes** must be modeled carefully as possibly committed or uncommitted—never arbitrarily treated as "not written."

### 34.3. Testing Eventual Consistency

A controlled test:

1. Initialize replicas with shared state.
2. Partition communication between two groups.
3. Execute valid updates per model.
4. Heal the network and **stop generating new writes**.
5. Verify replicas converge, check the converged value, and measure convergence time.
6. Confirm concurrent conflicts resolved **according to policy**, not merely identical bytes.

Passing one convergence run **does not prove** convergence across all schedules and failure modes.

### 34.4. Testing Session Guarantees

**RYW:**

```text
Client A writes v42 → ACK
Client A reads another region with min_version=42
Expect: returns v42 or valid newer version; otherwise contract-defined response.
```

**Monotonic reads:**

```text
Client B reads version 42.
Switch read path to cache/region holding version 41.
Expect: never displays 41 as a fresh read in the same session.
```

**Monotonic writes:**

```text
Session sends W1 then W2 with dependent versions.
Verify W1 never overwrites W2 outside contract.
```

### 34.5. Keep Fault Injection Safely Scoped

Simulate in controlled test environments:

- Added latency or packet loss between replicas.
- Isolating a leader from its quorum.
- Restarting followers before and after log apply.
- Dropping responses after server commit.
- Concurrent client writes during partitions.
- Stale caches overlapping fresh writes.
- Slow event consumers lagging several minutes.

Never run partition or quorum-breaking experiments directly on production without authorization and safeguards.

### 34.6. Model-Based Testing

A simple state model helps generate operation histories and oracles:

```text
State: value, version
Write(expected_version, new_value):
    if version matches: commit version+1
    else: conflict
Read(min_version):
    return valid state or freshness-unmet outcome
```

Specify **valid behavior** for timeouts, concurrency, and conflicts rather than merely asserting "request returns HTTP 200."

## 35. Python Example: Simulating Stale Reads and Version Guards

The code below **does not build a real distributed system**. It simulates two replicas in one process to illustrate **the gap between a committed write in one place and read visibility elsewhere**. It runs standalone without networking.

```python
from dataclasses import dataclass


@dataclass
class Replica:
    name: str
    version: int
    progress: int

    def read(self) -> tuple[int, int]:
        return self.version, self.progress

    def apply_snapshot(self, version: int, progress: int) -> None:
        if version >= self.version:
            self.version = version
            self.progress = progress


primary = Replica(name="A", version=41, progress=60)
secondary = Replica(name="B", version=41, progress=60)

# Assume this satisfies A's commit contract.
primary.apply_snapshot(version=42, progress=70)
ack_version = primary.version
print("Write ACK version:", ack_version)

# Reading from un-updated Replica B.
print("Stale read:", secondary.read())  # (41, 60)

# An API enforcing minimum version must check before returning.
def read_at_least(replica: Replica, min_version: int):
    if replica.version < min_version:
        return None  # Wait, reroute, or return an explicit error.
    return replica.read()


print(read_at_least(secondary, ack_version))  # None

# Simulated sync once communication catches up.
secondary.apply_snapshot(*primary.read())
print(read_at_least(secondary, ack_version))  # (42, 70)
```

### 35.1. Lessons from the Simulation

- **ACK at A** does not mean B has updated.
- **Reading B** returns version 41 when endpoints allow stale reads.
- **Minimum version checks** prevent endpoints from silently serving 41 to a request needing version 42.
- After syncing, B serves version 42.

### 35.2. What the Simulation Does Not Prove

This toy has **no real network partitions, crashes, concurrent writes, transactions, leader elections, consensus, durability, or conflict resolution**. It is not a linearizable database. Using `version >= self.version` in `apply_snapshot` also fails when equal versions hold different values or multi-leader versions are incomparable.

### 35.3. Why Simplified Models Remain Useful

They distill the core **observation contract** into one crisp invariant:

\[
\operatorname{returned\_version} \geq
\operatorname{required\_min\_version}
\]

This holds meaningfully only when both versions live in the **same comparable total order**. Multi-partition or causal vector-clock systems require richer comparison and waiting models.

## 36. Consistency Selection Decision Table

Before designing a data flow, answer:

1. **What object?** Single key, single record, multi-row transaction, or derived view?
2. **Who observes?** Same session, multiple devices, other users, admin reports?
3. **Harm of staleness?** Minor UX lag or wrong business/authorization decisions?
4. **Concurrent writes?** Single leader or offline/multi-leader devices?
5. **Under partitions?** Wait/fail or accept local pending and merge later?
6. **On retries?** Are idempotency keys and version preconditions present?
7. **Freshness target?** Never older than seen version, or a multi-second SLO?
8. **Transaction scope?** Do invariants span multiple keys or services?

### 36.1. Illustrative Selection Matrix

| Use Case | Minimum Guarantees to Consider | Data / UX |
| --- | --- | --- |
| Assignment submission before deadline | Durable commit, idempotency, clear confirmation | Receipt ID, explicit unknown on timeout |
| Viewing official grades | Read authoritative source, transactional consistency | Version and publish timestamp |
| Progress bar right after "Complete" | RYW and monotonic reads per session | Never jump backward from stale cache |
| Syncing two offline devices | Eventual + sound merge/conflict policy | Offline outbox, conflict states |
| View counts | Eventual/batch if business permits | "Updated periodically", event dedup |
| Admin dashboards | Point-in-time snapshot, bounded staleness, or strong query as needed | Explicit timestamp/watermark |
| Revoking access permissions | Authorization reads sufficiently fresh truth | Never grant blindly from stale cache |
| Static lesson assets | Aggressive caching by content version/hash | Versioned asset bundles |

### 36.2. Choices Are Not Mutually Exclusive

One system can combine **strong transactions for authoritative writes**, **causal/session guarantees for learners**, and **eventual analytics for dashboards**. What matters is **honestly documenting per-layer contracts**, rather than slapping one blanket "strongly consistent" label across every endpoint.

### 36.3. Cost Evaluated Against Holistic Risk

Strong models increase coordination cost under disconnects; eventual models defer complexity into **conflict resolution, UI, observability, and recovery**. Total cost includes learner-impacting data errors, not just benchmark throughput.

### 36.4. Specifying Critical Read Paths by Contract

Example contract for `GET /results/{submission_id}`:

```text
Data source: committed published results.
Authorization: submission owner or authorized staff only.
Freshness: never return lower than supplied min_version.
Timeout: past deadline return retryable error; never silently serve stale grades.
Response: submission_id, grade_version, published_at, score.
Fallback read: only to sources upholding the same contract.
```

Clear contracts let frontend, backend, caching, and ops verify **identical criteria** rather than guessing what "real-time" means.

## 37. Practice Exercises with Suggested Answers

Each question assumes **only the model stated in its prompt**, rather than attributing identical behavior to every DBMS or cache. Trace time order and object scope yourself before checking answers.

### Exercise 1 — Two Replicas

Replica A has applied `progress=70` while Replica B still holds 60. Does reading 60 from B prove A lost data?

**Answer:** No. A may have committed it while B **has not caught up yet**. Inspect commit state, replication lag, and the read path.

### Exercise 2 — Strong Consistency vs. Durability

A store offers linearizable reads yet keeps ACKed writes only in RAM before losing power. Does linearizability guarantee survival across power loss?

**Answer:** No. **Durability** is a separate contract under storage/fault models and cannot be inferred from consistency alone.

### Exercise 3 — Linearizable History

Initially x=0. `W(x=1)` completes with ACK. Afterward `R(x)` begins and returns 0, with no other writes. Is this linearizable?

**Answer:** **No.** The read began after the write finished, so real-time precedence forbids returning 0 under any valid sequential explanation.

### Exercise 4 — Read Overlapping Write

Initially x=0. `R(x)` starts while `W(x=1)` is executing and returns 0. Is that enough to prove a linearizability violation?

**Answer:** Not yet. Because they overlap, `R(x)`'s linearization point can sit **before** the write in a valid history. Inspect the full history and specification.

### Exercise 5 — Sequential Consistency

Client A's write completes before Client B starts reading, yet B sees the old value. Which difference between linearizability and sequential consistency does this show?

**Answer:** Linearizability enforces **real-time ordering** across clients; sequential consistency only requires a sequential order respecting each client's program order, permitting B's read before A's write in that hypothetical global order.

### Exercise 6 — Does Eventual Have a Deadline?

A store advertises eventual consistency. Can you promise every read sees new writes within 2 seconds based solely on that label?

**Answer:** No. Pure eventual consistency defines no convergence deadline. A 2-second limit is an **additional guarantee/SLO** requiring concrete conditions and metrics.

### Exercise 7 — Convergence Conditions

Two replicas are permanently isolated with no update channel between them. Can eventual consistency force them to converge anyway?

**Answer:** No; convergence relies on the assumption that updates can **eventually propagate and apply** under the modeled communication mechanism.

### Exercise 8 — Read-Your-Writes

A learner taps Complete on their phone, receives a server ACK, then reads the progress page from a lagging follower. Why is this a UX bug?

**Answer:** The user received confirmation yet saw stale state, violating **RYW** expectations if promised. Use minimum versions, fresher sources, or transparent pending UI.

### Exercise 9 — Monotonic Reads

The first read in a session returns version 42, the next returns 41, dropping progress from 70 to 60. Which guarantee is violated if no valid write intervened?

**Answer:** **Monotonic reads.** Sessions must not regress to older versions; track versions and route or wait appropriately.

### Exercise 10 — Value Drops While Version Rises

A learner intentionally unchecks a lesson: version 43 has progress 60%, version 42 had 70%. Does serving version 43 after 42 violate monotonic reads?

**Answer:** **Not necessarily.** Monotonic reads constrain **version order**, not monotonic numerical growth of business values.

### Exercise 11 — Monotonic Writes

A client sends course renames W1 then W2. A replica applies W2 and later applies W1, reverting to the old title. What guarantee was missed?

**Answer:** Possible violation of **monotonic writes** within the session, or missing version/conflict rules preserving client write order.

### Exercise 12 — Writes-Follow-Reads

A learner reads question version 5 and submits an answer based on it while the system updates the question to version 6. What metadata prevents misapplying the submission?

**Hint:** Send `expected_question_version=5`, attach the dependency to the submission, enforce version preconditions, or store the prompt snapshot referenced.

### Exercise 13 — Causal Consistency

Y is a comment referencing newly published lesson X. Under causal consistency, a replica displays Y before receiving X. What went wrong?

**Answer:** Readers see **effect before cause**. Causal consistency must preserve the order of causally dependent updates.

### Exercise 14 — Two Independent Updates

Two learners independently update their own avatars simultaneously with no dependency. Does causal consistency force every replica to observe both updates in the same global order?

**Answer:** No. **Concurrent/independent** updates need not share a global total order under causal consistency alone.

### Exercise 15 — Lamport Clocks

If event a's Lamport timestamp is smaller than b's, can you be certain a caused b?

**Answer:** No. Happens-before **implies** smaller timestamp, yet the converse fails in general.

### Exercise 16 — Vector Clocks

Compare `u=[2,0]` and `v=[0,3]` component-wise. Which is causally newer?

**Answer:** Neither is component-wise `≤` the other, so they are **incomparable**; the corresponding updates are potentially concurrent in the model.

### Exercise 17 — Bounded Staleness

An API promises data at most 5 seconds stale. Disconnected from its source for 20 seconds, can it keep returning the 20-second-old snapshot and claim contract compliance?

**Answer:** No. Without fresh data, it must **wait or return an error/contract-defined fallback** instead of serving stale data as compliant.

### Exercise 18 — Cache TTL

Primary DB holds version 42, cache holds version 41 with 10s TTL remaining. Does linearizability on the primary ensure GET through the cache returns 42?

**Answer:** No. **The entire read path** must honor freshness or bypass stale cache entries.

### Exercise 19 — Leader and Followers

A single leader accepts and ACKs writes; reads hit lagging followers. Can you declare the system linearizable just because "it has a leader"?

**Answer:** No. You also need a **fresh read protocol** alongside sound commit and election rules.

### Exercise 20 — Quorum N=3

With N=3, R=2, W=2, why must any read quorum and write quorum intersect?

**Answer:** Because `R+W=4>N=3` over **the same fixed 3 replicas**. You cannot pick two subsets of size 2 out of 3 without sharing at least one element.

### Exercise 21 — Are Quorums Automatically Linearizable?

A store uses `R+W>N` alongside sloppy quorums, LWW, and concurrent replica versions. Can it claim linearizability?

**Answer:** No. Naive quorum overlap misses **membership, reading latest values, concurrent writes, partial writes, and conflict resolution**.

### Exercise 22 — Failover Losing an ACKed Write

Leader ACKs version 42 and crashes; promoted follower holds only version 41 and serves it afterward. What should be investigated?

**Answer:** Possible **lost acknowledged write or broken read contract**, unless the original ACK promised weaker semantics. Audit commit index, election rules, and durability settings.

### Exercise 23 — CAP Under Partitions

Two regions lose contact. A ACKs a write while B keeps returning stale reads. Can the system claim both linearizability and CAP availability across these histories?

**Answer:** No for those histories. Keeping linearizability forces blocking/erroring somewhere; letting both reply independently sacrifices strong consistency.

### Exercise 24 — "Pick Two of Three"

Is it true that a "CP" system cannot succeed on requests even when the network is healthy?

**Answer:** No. CAP governs limits **during partitions in the formal model**, not normal healthy operation.

### Exercise 25 — Last-Write-Wins

Two partitioned replicas edit progress with physical clocks skewed by 2 minutes. Does timestamp LWW guarantee keeping the learner's latest real intent?

**Answer:** No. Skewed clocks and concurrent edits mean "largest timestamp" is a **technical tie-breaker**, not reliable business intent.

### Exercise 26 — Union Merging

Offline phone completes lesson 101; offline laptop completes lesson 102. With **append-only** updates, what does set union yield?

**Answer:** `{101, 102}` once both valid updates arrive, avoiding snapshot overwrite loss.

### Exercise 27 — Deletable State

If learners can also unmark lesson 101 as complete, does simple set union still work?

**Answer:** No. Pure union cannot represent removals. You need remove-tracking or conflict rules for concurrent add/remove.

### Exercise 28 — G-Counter CRDT

Two replicas hold vectors `[4,0,0]` and `[0,2,0]`. What does component-wise max yield, and what is the sum?

**Answer:** Vector `[4,2,0]`, total **6**.

### Exercise 29 — CRDTs vs. Invariants

A class allows at most 1 remaining seat. Partitioned regions A and B each decrement a PN-counter by 1. After merging, the total goes negative. Did a converging PN-counter enforce the non-negative cap?

**Answer:** No. **Counter convergence** does not enforce caps; use coordination or pre-allocated quota/escrow rules.

### Exercise 30 — Multi-Key Transactions

A store keeps `completed_count` and `completion_percent` in two separate per-key linearizable keys. Does that prevent a read from seeing the new count alongside the old percentage?

**Answer:** No. You need **atomic multi-key transactions/consistent snapshots** or co-located/derived design.

### Exercise 31 — Snapshot Isolation and Write Skew

Two transactions both check "at least one proctor on duty" and then turn off different proctors without row-write overlap. Why can this break the invariant?

**Answer:** Both read the same snapshot and write disjoint rows, causing **write skew**; enforce cross-row invariants via serializable isolation, locking, or constraints.

### Exercise 32 — Post-Commit Timeouts

Client submits work, server commits, response drops. Can the client assume timeout means "not submitted" and create a fresh submission?

**Answer:** No. Use an **idempotency key** or status lookup to distinguish unprocessed requests from lost ACKs.

### Exercise 33 — Replica Lag and Score UI

A UI displays official grades from a replica lagging 40 seconds without showing an update timestamp. What design flaw exists?

**Answer:** Learners may mistake stale data for the official published score. Use contract-compliant sources, version/freshness indicators, or snapshot timestamps with refresh.

### Exercise 34 — Metrics

Response latency is 20 ms; data age is 5 minutes. Is the system fast? Is the data fresh?

**Answer:** Responses are **fast** per request duration, yet data is **5 minutes stale**. Those are separate metrics.

### Exercise 35 — Testing Linearizability

You collect write and read logs carrying timestamps from two skewed machines. Does comparing raw timestamps prove real-time execution order?

**Answer:** No. Use harnesses establishing **trustworthy precedence**, capturing overlaps, timeouts/unknown outcomes, and exact object specs.

### Exercise 36 — Application Architecture

An e-learning system needs offline progress tracking and strictly accurate official exam scores. Should one single consistency model govern every table?

**Hint:** Not necessarily. Combine **eventual + merge/session guarantees** for offline progress with **transactions, fresh reads, idempotency, and strict authorization** for official grades; clearly label pending/committed and dashboard freshness.

## 38. Consistency & Data Observation Design Checklist

1. **Objects:** single key, multi-key, rows, transactions, events, or derived views?
2. **Source of truth:** which node/service holds authoritative state?
3. **"Strong" definition:** if used, does it mean linearizability or something narrower?
4. **Scope:** per key, per partition, per transaction, or full API path?
5. **Real-time ordering:** if a write ACKs before a read begins, must the read see it?
6. **Concurrency:** what outcomes are permitted when reads/writes overlap?
7. **Sessions:** are read-your-writes, monotonic reads, monotonic writes, and writes-follow-reads needed?
8. **Cross-device:** must minimum version watermarks travel with user accounts or shared sources?
9. **Causal dependencies:** must causally linked events appear in dependency order?
10. **Versioning:** do versions or vectors form a valid comparison order?
11. **Staleness:** is there a strict bound, an observed SLO, or only "usually fast"?
12. **Read pipeline:** do browser/CDN/API/cache/replicas all uphold the freshness contract?
13. **Cache invalidation:** are late stale responses and refill races prevented?
14. **Replication:** single-/multi-leader/leaderless topology and exact ACK milestone defined?
15. **Failover:** do new leaders preserve committed writes per contract?
16. **Quorums:** is intersection proven against real membership/quorums, beyond naive `R+W>N`?
17. **Partitions:** does each side error, block, or take local writes per policy?
18. **Conflicts:** how are concurrent writes detected and merged or selected?
19. **LWW:** are clock-skew and silent-overwrite risks acceptable?
20. **CRDTs:** do structures handle removals and invariants properly?
21. **Transactions:** are atomicity, isolation, and multi-key invariants covered?
22. **Durability:** does ACK mean RAM, WAL, disk fsync, or fault-domain replication?
23. **Retries:** are idempotency keys, version preconditions, and post-commit timeouts handled?
24. **Domain sensitivity:** can grades, permissions, or receipts tolerate stale reads?
25. **UX states:** are local pending, syncing, committed, stale, and failed distinct?
26. **Messaging:** are sync statuses and snapshot timestamps communicated clearly?
27. **Security:** are tenant keys isolated and auth checks protected from stale caches?
28. **Latency vs. age:** are p95/p99 latency and lag/age measured separately?
29. **Observability:** do logs capture request ID, object ID, version, region, commit state, and read source?
30. **Testing:** have interleaved histories, failovers, partitions, retries, conflicts, and cross-device sync been exercised?
31. **Convergence:** when writes stop and networks heal, do replicas converge per policy?
32. **Operations:** can recovery/rollback run without losing committed writes or duplicating side effects?

## 39. Summary: Consistency Is a Contract About What Users Can Observe

**Linearizability** is a strong consistency model: operations behave as if executed atomically at one instant between invocation and response while preserving real-time precedence of non-overlapping operations. It applies whenever users expect a **confirmed result to appear on subsequent reads** within the guaranteed object scope.

**Eventual consistency** allows replicas to diverge temporarily, yet promises **convergence once updates cease and propagation/apply conditions hold**. It includes no default convergence deadline, and concurrent writes require explicit **conflict-resolution rules**. Intermediate models such as **read-your-writes, monotonic reads, causal consistency, and bounded staleness** fill crucial gaps, especially across multi-device experiences.

**Replication, quorums, leaders, and consensus** are mechanisms used to implement contracts, never automatic proof of consistency by buzzword alone. `R+W>N` supports intersection reasoning inside strict bounds rather than guaranteeing linearizability automatically. CAP frames **consistency vs. availability limits during network partitions**, not a blanket "pick two of three" rule for healthy traffic.

Submissions need **commit certainty and idempotency**; official grades need **authoritative sources and transactions**; offline progress benefits from **merges and session guarantees**; summary dashboards accept **timestamped lag**. You need not force one model onto everything, yet every choice must **honestly communicate what users are observing**.

**Remember:** **strong consistency is more than fast copying; eventual consistency never makes every output unconditionally trustworthy.** Always ask: **at what boundary do writes ACK, which source serves reads, which version did the session last see, how stale can data get, and what happens under partitions or concurrent edits?** Only when those answers are explicit and tested do UI states like "Saved," "Syncing," and "Official Result" truly earn user trust.
