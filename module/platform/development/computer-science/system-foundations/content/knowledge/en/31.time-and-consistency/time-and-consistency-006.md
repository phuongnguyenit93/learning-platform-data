# Causal Consistency, Eventual Consistency, and Session Guarantees

In distributed systems, data is often replicated across multiple machines to improve fault tolerance, scale reads, and place services closer to users. Because replicas receive updates over a network with varying latencies, two users can read different versions at the same instant. A key question is what ordering of observations and level of data freshness the system commits to provide.

**Causal consistency** guarantees that causally related operations are observed in a consistent order by all processes. **Eventual consistency** guarantees that replicas will converge if updates stop and propagation/conflict resolution eventually completes. **Session guarantees** add per-user-session guarantees, such as seeing one's own writes or never moving backward to an older version after reading a newer one.

These three concepts address different concerns. Causal consistency preserves order among dependent events; eventual consistency describes convergence; session guarantees maintain a consistent experience across interactions from the same user. A system can combine all three.

## Learning Objectives

After this lesson, learners can:

- Explain why replication introduces delay and differing read results across replicas.
- Identify causal relationships using the happens-before relation.
- Distinguish causally related operations from concurrent operations.
- Describe causal consistency and distinguish it from linearizability, sequential consistency, and eventual consistency.
- Explain the convergence conditions of eventual consistency and the role of conflict resolution.
- Distinguish read-your-writes, monotonic reads, monotonic writes, and writes-follow-reads.
- Explain how version vectors or causal tokens carry dependency metadata across replicas.
- Choose ways to enforce session guarantees when requests are routed across multiple replicas.
- Analyze examples involving social feeds, shopping carts, and user profiles.
- Design tests to detect version regression, causal order inversion, and replica divergence.

## 1. Why Do Distributed Systems Need Consistency Models?

Suppose a service stores user profiles across three replicas A, B, and C. A user updates their name on A. The system propagates the update to B and C over the network. During propagation, a read routed to B might return the old name, while a request to A returns the new name.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C
    U->>A: Write name = "Linh"
    A-->>U: Write succeeded
    Note over A,C: Replication not yet complete
    U->>B: Read profile
    B-->>U: Old name
    A-->>B: Propagate update
    A-->>C: Propagate update
    U->>B: Read profile again
    B-->>U: Name = "Linh"
```

Reading stale data right after a write may be permitted by a consistency model, yet it can surprise users. An application must decide what level of guarantee suffices:

- Account data or balances may require strong ordering and protection against stale regressions.
- A social feed may tolerate delayed updates, yet should not display a reply before the post it replies to.
- View counters may accept converging after some time.
- A user who just updated their profile typically expects the next read in their session to show the change.

No single model fits all data. A consistency model is a contract between the storage system and the application specifying what readers are allowed to observe.

## 2. Causal Order and Happens-Before

Two operations are causally related when the later operation depends on information or the outcome of the earlier one. A common formalization is the **happens-before** relation, denoted \(\rightarrow\).

Basic rules:

1. If two operations occur sequentially within the same process, the earlier operation happens-before the later one.
2. If a process reads the result of a write performed by another process, the write happens-before the read.
3. The relation is transitive: if \(a\rightarrow b\) and \(b\rightarrow c\), then \(a\rightarrow c\).

If neither direction of happens-before holds, the two operations are considered **concurrent** in this model. Concurrent does not necessarily mean they occurred at the exact same instant; it means no causal relationship is established between them.

### Post and Comment Example

Alice publishes a post P. Bob reads P and then writes a comment C in reply. Because Bob only creates C after reading P, we have:

\[
P \rightarrow Read_B(P) \rightarrow C
\]

Hence P causally precedes C. If another user sees C without seeing P, the UI becomes confusing. Causal consistency requires any replica displaying both to respect P before C.

### Two Independent Updates Example

Alice changes her profile picture while Bob updates his own status without reading or depending on Alice's change. The two updates can be concurrent. Causal consistency does not force every replica to observe them in the same global order; replica A might see the profile picture first and replica B the status first, as long as all causal links are preserved.

```mermaid
flowchart TD
    P[Publish post P] --> R[Bob reads P]
    R --> C[Bob writes comment C]
    X[Change avatar X] -. independent .- P
    Y[Update status Y] -. independent .- C
```

Dashed lines illustrate operations assumed to have no causal relationship in the example. Do not infer causality merely from close timestamps.

## 3. What Is Causal Consistency?

A system provides **causal consistency** when every replica or process observes causally related operations in the same causal order. If operation B depends on A, no process may observe B as if A had not occurred.

Concurrent operations can be observed in different orders on different replicas. Thus causal consistency is weaker than linearizability: it does not impose a single global order on all independent operations.

### What Causal Consistency Guarantees

- If a write depends on another write, readers never see the dependent write before its foundational write.
- A message or comment never appears before the content it references if the system tracks the dependency.
- If a client reads version A and then writes B based on A, the system keeps A before B as replicas observe them.

### What Causal Consistency Does Not Guarantee by Itself

- Does not ensure every client reads the same value at the same time.
- Does not ensure concurrent writes share a uniform global order.
- Does not ensure a client always reads the newest write.
- Does not automatically guarantee read-your-writes or monotonic reads if an application routes a session to a replica lacking previously observed history.
- Does not replace conflict resolution rules for concurrent writes.

Implementing causal consistency typically requires dependency metadata, queues for writes whose dependencies are not yet met, or mechanisms that delay surfacing an update until predecessors are present.

## 4. What Is Eventual Consistency?

**Eventual consistency** is a convergence guarantee: if the system stops accepting new updates, accepted updates eventually propagate to all replicas, and conflicts are resolved, then replicas will eventually converge to the same logical state.

"Eventually" depends on assumptions about the network, processes, and replication mechanism. If a replica is permanently lost, messages are never retransmitted, or conflicts lack a convergent rule, the system cannot guarantee convergence merely by labeling itself eventual consistency.

### Like Counter Example

Suppose two replicas receive independent counter increments:

```text
Replica A: likes = 10 -> 11
Replica B: likes = 10 -> 11
```

If the system only replicates raw values and uses last-write-wins, one update can overwrite the other, leaving 11 despite two new likes. Using an appropriate counter CRDT lets the increments merge and converge to 12.

Eventual consistency alone does not tell you whether the system yields 11 or 12. You must examine the data type, merge rules, and business semantics of operations.

### Convergence Does Not Mean Reads Always Move Forward

A client can read from replica A and receive a newer version, then send the next request to a lagging replica B and receive an older version. Replicas may still converge later. Therefore, eventual consistency alone does not guarantee monotonic reads or read-your-writes.

## 5. Comparing Consistency Models

| Model | Key guarantee | What can still happen |
|---|---|---|
| Linearizability | Each operation appears to happen at a single point between invocation and response, matching a global real-time order | System may wait for quorum/leader or reject requests when required connectivity is lost |
| Sequential consistency | All processes see the same sequential order of operations, preserving each process's program order | Global order need not respect real time |
| Causal consistency | All causal relationships stay ordered; concurrent operations may be ordered differently | Replicas can temporarily observe different orders for concurrent operations |
| Eventual consistency | Once updates stop and replication/merging completes, replicas converge | Reads can return stale data or differing states while converging |
| Session guarantees | Preserves specific read/write properties within a user session | Does not necessarily create a global order across sessions |

These models do not always form a single linear hierarchy for every system. A system can provide causal consistency and eventual convergence alongside selected session guarantees. Linearizability is stronger than causal consistency because it imposes a global order respecting real time.

## 6. Session Guarantees

A **session** is a sequence of operations performed by a client or user during an interaction span. A session may span multiple HTTP requests, TCP connections, or replicas; how a session is identified is an application decision.

Session guarantees keep the user experience consistent even when the underlying system has replication lag.

### Read-Your-Writes (RYW)

After a session successfully writes value x, subsequent reads in that same session must see that value or a newer version in data order.

Example: a user changes their display name to "Mai". When reloading the profile page immediately afterward, the system should not return the old name simply because the read hit a replica that has not yet applied the update.

RYW can be implemented by:

- Routing the session's reads to the leader or a replica that has received the write.
- Returning a version token after writing and requiring the reading replica to be at least at that version.
- Waiting for the replica to catch up before serving the read.
- Reading recently written data from a stronger-consistency source.

### Monotonic Reads

If a session has read version v, subsequent reads in that session must never return a version older than v.

Example: a user sees their order status as "Shipping". On refresh, they should not see "Confirmed" if that is an earlier state in the same update history.

Monotonic reads does not necessarily guarantee the next read sees the absolute latest update; it only prevents regressing to a state older than what the session already observed.

### Monotonic Writes

Writes issued by the same session must be applied in the order the session issued them. If a session sends W1 then W2, the system must not apply W2 before W1 in a way that corrupts data meaning.

Example: a user creates a document and then updates its title. The title update must be processed after document creation.

### Writes-Follow-Reads (WFR)

A write performed after a session reads version v must be applied after the operations upon which version v depends. In other words, new writes must preserve causal dependencies on data the session has read.

Example: Bob reads post P and then writes comment C. WFR requires C to be placed after P in causal order, preventing a replica from surfacing the comment before the underlying post is present.

### Summary Table of Session Guarantees

| Guarantee | What is preserved within a session | Check question |
|---|---|---|
| Read-your-writes | Reads after a write see the session's own write or newer | Do I see the change I just saved? |
| Monotonic reads | Later reads are never older than data the session already saw | Does the page roll back to an older state? |
| Monotonic writes | Session writes are applied in the order issued | Could an update run before creation? |
| Writes-follow-reads | A write after a read preserves causal dependency on the read data | Does the comment follow the post it references? |

Guarantees can be implemented individually or combined. RYW and monotonic reads typically govern read experience; monotonic writes and WFR preserve write ordering and dependencies.

## 7. A Session Guarantee Is Not a Transaction

Session guarantees generally apply to a single client's operation sequence and do not automatically create atomic transactions across multiple records or services.

For example, RYW ensures a user sees their own name change, yet does not ensure two updates across two different services both commit or both roll back. For atomicity, the application needs appropriate transactions, distributed transactions, sagas, or business-level compensation workflows.

Nor do session guarantees automatically resolve conflicts when two users edit the same document concurrently. They only preserve relationships defined within each session; merge rules and conflict resolution still need separate design.

## 8. Causal Metadata: Version Vectors

Distributed systems cannot rely solely on wall-clock time to determine causality. Clocks can skew, NTP updates can jump time, and two concurrent operations still have different timestamps.

One way to represent causality is a **vector clock** or **version vector**. With three replicas A, B, and C, metadata can be a vector:

\[
V=[v_A,v_B,v_C]
\]

Each component records the known version/activity count from the corresponding replica per implementation rules. If vector X is less than or equal to Y in every component and strictly less in at least one, X can be seen as preceding Y:

\[
X\leq Y \iff \forall i, X_i\leq Y_i
\]

If neither X ≤ Y nor Y ≤ X holds, the two versions may be concurrent.

### Example

```text
Replica A creates version X: [1, 0, 0]
Replica B receives X then creates Y: [1, 1, 0]

X <= Y  => X precedes Y
```

If A and B create independent updates without seeing each other:

```text
Update A: [2, 0, 0]
Update B: [1, 1, 0]
```

The two vectors are incomparable component-wise; this indicates concurrent updates in the corresponding vector model.

Vector clocks detect before-and-after relationships and concurrency, yet metadata grows with the number of tracked replicas/actors. Large systems may use dotted version vectors, actor compaction, or other metadata structures to bound size.

## 9. Causal Tokens and Serving Requests Across Multiple Replicas

A system can return a **causal token** or version token for the client to carry across requests. The token describes the version the client wrote or observed.

High-level flow:

```mermaid
sequenceDiagram
    participant C as Client session
    participant A as Replica A
    participant B as Replica B
    C->>A: Write profile
    A-->>C: Success + token v7
    C->>B: Read profile, minimum version v7
    alt B has applied up to v7
        B-->>C: Return data >= v7
    else B is lagging
        B->>B: Wait for replication or forward to an up-to-date replica
        B-->>C: Return data >= v7
    end
```

Replica B has several options:

- Wait until all dependencies in the token are applied.
- Forward the request to a replica that has caught up.
- Read from the leader or quorum per system mechanisms.
- Return an error/timeout if the guarantee cannot be satisfied within the allowed deadline.

If B returns data older than the token, RYW or monotonic reads may be violated. Tokens should be authenticated and bound to the right tenant/session; clients should not be allowed to arbitrarily forge higher version tokens, which could trigger infinite waits or unauthorized scope access.

## 10. Distinguishing Vector Clocks from Timestamps and Last-Write-Wins

A simple conflict-resolution approach is **last-write-wins (LWW)**: choose the value with the largest timestamp. While easy to implement, it has limitations:

- Machine clocks can diverge.
- Concurrent updates can be silently overwritten even when both matter.
- Timestamps do not prove causality.
- If two updates have equal timestamps, the system needs a tie-breaking rule.

Vector clocks capture causality better: they distinguish which update follows another from which updates are concurrent. Still, vector clocks do not decide the final business value on their own; the application must merge or ask the user when conflicts occur.

Do not use the larger timestamp as sole proof that one update is a causal descendant of another.

## 11. Conflict Resolution and CRDTs

When two replicas receive concurrent updates, the system must decide how to merge them.

Common strategies:

- **Last-write-wins:** choose one update based on timestamp and tie-breaker.
- **Application merge:** apply business rules, such as preserving both edits or prompting the user to resolve.
- **Set union:** merge set elements if data semantics allow.
- **CRDT (Conflict-free Replicated Data Type):** a data type designed with merge operations that guarantee convergence once updates are fully delivered.

CRDTs can support eventual convergence without requiring a single leader for every operation. However, you must pick the right data type and semantics: a G-Counter fits an increment-only counter; an OR-Set supports adds/removals with metadata; you cannot arbitrarily apply set union to every kind of data.

A convergent CRDT does not automatically yield linearizability or every session guarantee. The application still needs to specify how reads and observation ordering work.

## 12. Integrated Example: Social Media Feed

Suppose Alice publishes post P. Bob reads P and comments C. Charlie independently publishes post Q around the same time.

Relationships:

\[
P\rightarrow Read_B(P)\rightarrow C
\]

Q can be concurrent with P and C if Charlie neither read nor depended on those operations.

A causally consistent system must keep P before C on every replica. It need not force Q before or after P/C across all replicas if Q is genuinely independent.

Eventual consistency requires replicas to eventually receive all of P, C, and Q, and converge per merge rules. During replication lag, a replica might not yet show Q or C.

Session guarantees enhance the experience:

- Bob reads P then writes C: WFR keeps C after P.
- Bob refreshes the feed: monotonic reads prevents rolling back to an older snapshot Bob already saw.
- Alice posts P then opens her profile: RYW lets Alice see P immediately after posting.
- If Alice posts P and then edits it to P2, monotonic writes keeps P before P2.

```mermaid
flowchart TD
    P[Alice posts P] --> R[Bob reads P]
    R --> C[Bob comments C]
    P --> TOKEN[Token carries P dependency]
    TOKEN --> REPLICA[Replica surfaces C only after P]
    Q[Charlie posts Q independently] -. concurrent .- P
    REPLICA --> FEED[Feed displays in causal order]
    Q --> MERGE[Replication and merge]
    FEED --> MERGE
```

## 13. Integrated Example: Shopping Cart and User Profile

### Shopping Cart

Two devices add items to a shopping cart simultaneously. If the data stores a plain quantity integer and two replicas overwrite each other, one addition can be lost. You need a data model supporting proper merging, or write coordination through an ordered source.

If a user adds an item on their phone and then opens the cart on a laptop within the same logged-in session, they generally expect to see the newly added item. RYW requires the subsequent read to see that write or a newer version. A session token can carry the required version floor.

### User Profile

A user changes their name and reloads the profile page. RYW preserves the new change. If another device subsequently updates the address, the system needs merge or conflict resolution rules for the two fields. Causal consistency only preserves order if the later operation actually depends on the earlier one; it does not decide how two independent changes should be combined.

## 14. Availability, Partitions, and Latency

In distributed systems, replicas can temporarily lose connectivity. The system must then decide whether to keep serving using local data, wait for other replicas, or reject requests.

The CAP theorem is often explained in the context of network partitions: when a partition occurs, a distributed system cannot simultaneously guarantee that all requests are served (availability under CAP's definition) and a strong consistency guarantee like linearizability for the same data. This is not a claim that a system must always pick two of three properties during normal operation.

Causal or eventual models can allow serving more requests from replicas closer to users during a partition, yet applications must tolerate stale data and handle conflicts. Causal consistency still requires metadata and dependencies; if a replica lacks a dependency, it may need to wait or delay surfacing an update.

### Latency Cost of Guarantees

A session guarantee can add latency if the target replica has not reached the version token. For instance, RYW may require waiting for replication or routing to the leader. Guarantees therefore represent a design trade-off among consistency experience, availability, and response time.

## 15. API Design and Application Flow

An API can implement session guarantees using explicit tokens:

```text
POST /profile
  body: { "displayName": "Mai" }
  response:
    { "ok": true, "causalToken": "opaque-version-token" }

GET /profile
  header: X-Min-Version: opaque-version-token
  response:
    data with version >= token
```

In practice, the token should be opaque data issued by the server, encrypted or signed to prevent tampering. Internal vector clocks need not be exposed in public APIs.

On the server side:

1. Identify the session and data scope.
2. Read the causal/session token sent with the request.
3. Select a replica that satisfies the token or wait for a replica to catch up.
4. Return the data along with the updated version token.
5. The client retains the latest token for the next request in the session.

If a client opens multiple tabs or devices, define whether session guarantees apply per tab, per device, or across the whole account. Syncing tokens across devices adds overhead and must handle out-of-order token arrivals.

## 16. Testing Causal Consistency and Session Guarantees

Tests should construct operation schedules with clear causal links, then read from different replicas.

### Testing Causal Order

1. Client A writes post P to replica 1.
2. Client B reads P from replica 2.
3. Client B writes comment C based on P.
4. Read from replica 3.
5. Verify replica 3 never surfaces C before P is present.

### Testing Read-Your-Writes

1. Session S writes value V1.
2. Capture the returned token after the write.
3. Send GET with that token to a different replica.
4. Verify the result is not older than V1.

### Testing Monotonic Reads

1. Session S reads version V5.
2. Route the next request to a different replica.
3. Verify the result is not smaller than V5 in version order.

### Testing Monotonic Writes

1. Session S issues W1 then W2.
2. Introduce network conditions causing W2 to reach a replica before W1.
3. Verify the system still applies/displays W1 before W2.

### Testing Writes-Follow-Reads

1. Session S reads version V.
2. S writes W based on V's data.
3. Read from another replica and verify W's dependencies are preserved.

During tests, log request ID, session ID, handling replica, version token, timestamps, and outcomes. Never rely solely on wall-clock timestamps to assert causal order.

## 17. Common Mistakes

**Equating eventual consistency with read-your-writes.** Replicas may converge later while a session can still read stale data before convergence.

**Assuming causal consistency imposes a global total order on all writes.** It only enforces causal order; concurrent operations can be ordered differently.

**Using timestamps to infer causality.** Clock skew and concurrent updates make timestamps insufficient to prove happens-before.

**Treating session guarantees as transactions.** They preserve specific relationships within a session rather than providing atomic commits across multiple records/services.

**Forgetting to carry the token across replica hops.** If subsequent requests lack a version floor or session affinity, RYW/monotonic reads can be violated.

**Assuming CRDTs solve every business conflict.** CRDTs fit only the data types and merge operations they were designed for; business semantics still need definition.

**Assuming causal consistency never waits.** A replica missing a dependency may have to wait, delay surfacing writes, or forward requests.

**Thinking CAP means a system can only pick two properties at all times.** CAP addresses the choice when a network partition occurs under specific definitions of availability and consistency.

## 18. Process for Choosing a Model for a Feature

1. **Identify business invariants:** what must never happen, such as negative balances or orphan comments without a parent post.
2. **Identify causal relationships:** which operations read and depend on results of earlier operations?
3. **Choose the guarantee scope:** system-wide, per object, per account, or per session?
4. **Evaluate tolerable latency:** can reads wait for replicas to catch up, or must they respond immediately?
5. **Select models:** linearizability for invariants needing global order; causal consistency for dependencies; eventual consistency for convergent data; session guarantees for in-session read/write experience.
6. **Design conflict resolution:** choose merge rules, versioning, CRDTs, or user-resolution workflows.
7. **Propagate metadata:** which services must pass version tokens, vector clocks, or session contexts?
8. **Test adverse schedules:** message reordering, replica lag, retries, duplicate requests, and network partitions.
9. **Monitor operations:** measure replication lag, causal wait time, stale reads, conflict rates, and fallback counts.

## Self-Check Questions

1. Must two concurrent operations occur at the exact same instant?
2. Why must comment C be observed after post P if Bob read P before commenting?
3. What does eventual consistency guarantee once new updates stop?
4. Why does eventual consistency not automatically guarantee monotonic reads?
5. Distinguish causal consistency from linearizability.
6. How does read-your-writes differ from monotonic reads?
7. What relationship does writes-follow-reads protect?
8. How do vector clocks help detect two concurrent updates?
9. Why can LWW timestamps lose a meaningful update?
10. When a replica has not reached a causal token, how can a system handle the request?

### Answer Hints

- Concurrent means there is no happens-before link; they need not occur at the same instant.
- Causal consistency preserves P before C because C was created based on reading P.
- Eventual consistency requires replicas to converge once updates stop and replication/merging completes.
- A client may read a fresh replica and then hit a lagging one; eventual convergence does not stop temporary regressions.
- Linearizability requires a global order respecting real time; causal consistency only preserves order among causally related operations.
- RYW preserves the session's own writes; monotonic reads prevents subsequent reads from being older than previously observed data.
- WFR ensures writes issued after a read preserve dependencies on the read version.
- Two component-wise incomparable vectors typically indicate concurrent updates.
- Clocks can skew and timestamps do not prove causality; LWW can overwrite concurrent updates.
- The replica can wait, route to an up-to-date replica, read from the leader/quorum, or return an error/timeout per policy.

## Key Takeaways

Causal consistency ensures causally related operations are observed in proper order; concurrent operations can be observed in different orders. Eventual consistency guarantees replicas converge when updates stop, messages are fully delivered, and conflicts are resolved; it does not prevent reading stale data while converging. Session guarantees preserve a single client's experience: read-your-writes, monotonic reads, monotonic writes, and writes-follow-reads. Version vectors or causal tokens carry metadata to identify dependencies and require replicas to reach a minimum version. When designing, identify business invariants, causal links, session scope, merge rules, and trade-offs among freshness, availability, and latency.
