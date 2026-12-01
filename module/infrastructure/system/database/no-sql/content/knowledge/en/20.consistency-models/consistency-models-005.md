# Causal Consistency and Cause-and-Effect Relationships

A user publishes a new post, and someone else reads the post and leaves a comment. In region A, both the **post** and the **comment** already exist. However, if the application reads via a replica in region B and the system replicates the two records along separate asynchronous paths, users in region B might see **a comment referencing a post that the replica itself has not seen yet**.

This is a problem of **causal ordering**, not merely replication lag. The comment was created **because its author read the post**; the two events stand in a cause-and-effect relationship. The system must ensure that whenever an observer sees **the effect**, they can also observe **the causes that effect depends on**, under the same guaranteed data model and history.

**Causal consistency** is a consistency model that allows replicas/clients to observe **causally unrelated** operations in different orders, while requiring them to respect the order of **causally related** operations. It is a valuable choice in multi-region distributed NoSQL systems when you want to avoid imposing **one global total order** across all updates while still preventing confusing anomalies for users.

This lesson in **NoSQL Database → Consistency Models** covers: identifying the *happens-before* relation; distinguishing causal consistency from eventual, sequential, and linearizable consistency; propagating **causal context** across sessions and regions; metadata such as **vector clocks, version vectors, Lamport clocks, and hybrid logical clocks**; handling concurrent updates; limits regarding transactions, inventory, and authorization; and testing this model in Java systems.

> **Scope:** “Causal consistency” is not the name of a single uniform read mode across all NoSQL databases. Real guarantees depend on the engine, driver, session, read concern, write concern, replication topology, and access path. The architectural examples, numbers, and test outcomes below are illustrative; never assume a product provides a guarantee without checking documentation for your exact version.

## 1. Why Is “Eventually Reading Fresh Data” Not Enough?

Suppose there are three actors:

- **An** creates post P-42.
- **Binh** reads P-42 and writes comment C-7 referencing P-42.
- **Chi** in another region loads the comments page.

Events:

~~~~text
A: Write Post(P-42)
        |
        v
B: Read Post(P-42) -> success
        |
        v
B: Write Comment(C-7, postId=P-42)
        |
        v
C: Read Comments -> C-7
C: Read Post(P-42) -> not found
~~~~

If Chi sees C-7 while the record or version of P-42 that C-7 depends on has not yet been applied on the read path used, the system has exposed **the effect before the cause** in a model where we want causal visibility preserved.

Crucially, the system does not need everyone to see the post and comment **instantly**. It only needs to avoid publishing or returning a dependent effect before its dependencies are visible per contract.

### 1.1. An Independent Pair of Updates Does Not Need a Shared Order

At the same time:

~~~~text
Region VN:  Alice likes product P-1.
Region EU:  Bob changes the avatar of account B-2.
~~~~

If Alice and Bob do not interact and no information flows from one operation to the other, the two events are **causally concurrent**, even if wall clocks recorded one event a few milliseconds earlier.

Causal consistency does not force every replica to present two independent events in the exact same order immediately. This avoids **global** coordination overhead for unrelated operations.

### 1.2. What Does Causal Consistency Solve?

It aims to rule out histories where **an observer sees an effect without seeing the causal history required for that effect**.

It **does not automatically guarantee**:

- Readers everywhere see the newest data in real time.
- Updates replicate to every replica within 100 ms.
- Two independent writers editing the same key will never conflict.
- Multiple fields across multiple documents commit atomically.
- Inventory counts can never go negative.
- Money transfers never suffer duplicate retries.
- A newly revoked permission is immediately rejected by every request worldwide.

Those belong to other layers: **replication freshness, conflict resolution, transaction atomicity, isolation, linearizability, authorization, and idempotency**.

## 2. Defining the Happens-Before Relation

Causal models are commonly expressed via the **happens-before** relation, denoted:

\[
a \rightarrow b
\]

Read as: “event a **causally precedes** event b.”

The relation is built from three fundamental kinds of links.

### 2.1. Program Order: Order Within One Actor

If a single client executes sequentially:

~~~~text
a. Write profile.displayName = "An"
b. Write profile.bio = "Java developer"
~~~~

and the application establishes an operation order:

\[
a \rightarrow b
\]

Update b is issued after a in the same actor's flow. A causal implementation must propagate enough information so other replicas do not apply/expose b in a way that skips dependency a.

**Note:** If two requests are dispatched **concurrently** from two threads within the same application, you cannot automatically infer a causal program order between them. To enforce order, the application must coordinate or explicitly pass causal context.

### 2.2. Reads-From: A Read Observes a Write

Suppose:

~~~~text
a. An writes Post(P-42) version 1
b. Binh reads and actually observes Post(P-42) version 1
c. Binh writes Comment(C-7) based on that post
~~~~

When b reads the value written by a:

\[
a \rightarrow b
\]

Because b and c lie in program order within Binh's flow:

\[
b \rightarrow c
\]

Thus c indirectly depends on a.

This is the **data-flow witness**: Binh seeing the post is why the comment could meaningfully be written.

### 2.3. Transitivity

If:

\[
a \rightarrow b
\]

and:

\[
b \rightarrow c
\]

then:

\[
a \rightarrow c
\]

Hence, an action can depend **indirectly** on a change that the client creating the action never read directly itself.

Example:

~~~~text
A: Create project Project-9
        |
        v
B: Read project -> Create Task-21
        |
        v
C: Read Task-21 -> Create Comment-7
~~~~

Comment-7 **indirectly depends** on Project-9 through Task-21. A causal view containing Comment-7 must also align with earlier dependencies, not just Task-21.

### 2.4. Causal Concurrency

Two events a and b are called **causally concurrent** when:

\[
a \not\rightarrow b
\quad\text{and}\quad
b \not\rightarrow a
\]

Shorthand notation:

\[
a \parallel b
\]

“Concurrent” here does not require two CPUs executing at the exact same instant. It means **no causal information path has been established between the two events**.

### 2.5. DAG Diagram of a Causal History

~~~~mermaid
flowchart LR
    A["a: Create Post"] --> B["b: Read Post"]
    B --> C["c: Write Comment"]
    C --> E["e: Read Comment"]
    D["d: Independent product like"] 
~~~~

In this graph:
- a causally precedes b, c, and e.
- c precedes e.
- d can be concurrent with a/b/c/e.
- The causal relation graph is a **partial order**, requiring no global total order across all events.

**Real-time order** and **causal order** differ. One operation finishing before another across two completely independent clients does not create a happens-before link without communication or dependency between them.

## 3. Causal Consistency Means Preserving the Causal Past

An intuitive statement:

> If a client observes operation b, the system must ensure that operations in b's **causal past** can also be observed consistently in the view the client is reading.

The **causal past** set of b:

\[
Past(b) = \{a \mid a \rightarrow b\}
\]

A visible set of updates H must be **causally downward-closed**:

\[
b\in H \land a\rightarrow b \implies a\in H
\]

This formula expresses that a snapshot/view must not include effect b while omitting a required dependency a in the same history.

### 3.1. This Does Not Mean Fields Keep Old Values Forever

Suppose:

~~~~text
a: Write x = 1
b: Read x = 1
c: Write y = "seen x=1"
d: Write x = 2 (after a)
~~~~

A view containing c and `x=2` **does not automatically violate causality**. `x=1` was c's dependency, and it may legitimately have been **superseded by a valid newer version**. The requirement is that the view and version lineage **incorporate the appropriate history/progression**, not freeze the UI forever on the exact bytes `x=1`.

Similarly, if after a comment is posted, the post is **validly deleted**, seeing the comment while `GET post` returns “deleted” **does not by itself prove** a causal consistency violation. Proper verification must inspect **versions, tombstones, delete order, and views**, rather than simply asserting “parent always exists.”

### 3.2. Declared Dependencies vs. Guessing from Field Names

A comment having field `postId=P-42` is a **business reference**, yet a causal dependency is only understood by the system if the application/database mechanism tracks the corresponding information link.

For instance, if Service C creates a comment from a **manually typed ID**, never read the post, and carries no causal context, the database cannot magically know `postId` represents a reads-from link.

To guarantee “no comment before post,” you may need:

- Reading/verifying the post at an authoritative source and forwarding causal context.
- Updating atomically inside the same transaction/aggregate.
- Using an event stream with dependency tokens/sequences.
- Designing the workflow not to publish comments before confirming the post exists.

**Causal consistency only protects causal relationships represented and maintained by the system**, without inferring arbitrary constraints from JSON payloads.

## 4. Four Session Guarantees Commonly Paired With Causal Consistency

Causal consistency is often explained through **session guarantees**. Here a session is an identified sequence of operations by an actor/application carrying appropriate causal context; it is not necessarily equal to one TCP connection.

| Guarantee | Intuitive Meaning | Example |
| --- | --- | --- |
| **Read-your-writes (RYW)** | After a client writes successfully, subsequent reads in the session do not revert prior to that write | After changing display name, profile page still shows the new name |
| **Monotonic reads (MR)** | Once a version is observed, the client is never served an “older” view on preserved relations | After seeing a new comment, refreshing does not lose it just from switching replicas |
| **Monotonic writes (MW)** | Sequential writes by a client are applied in the session's causal order | Setting status DRAFT then PUBLISHED never lets a replica expose PUBLISHED before required DRAFT |
| **Writes-follow-reads (WFR)** | A write after reading state carries/respects the dependencies already observed | Reading a Post then writing a Comment makes Comment depend on Post |

These concepts are closely tied to causal consistency, yet **never assume toggling a single “session” flag in a driver delivers all four guarantees**. Always check engine docs: which sessions, which operations, which read/write concerns, and which tokens/metadata.

### 4.1. Read-Your-Writes

~~~~text
Client C:
  Write profile.name = "Lan"  -> ACK
  Read profile.name          -> must see "Lan"
                                or a valid newer version
~~~~

If the read hits a replica that has not received the write yet, a solution is **waiting for the replica to catch up, routing to another replica, or returning unavailable**, rather than silently returning stale data under an RYW contract.

### 4.2. Monotonic Reads

~~~~text
Read 1 in Region A: sees Post v9
Read 2 in Region B: only has Post v7
~~~~

If the same session guarantees monotonic reads, Read 2 must not return a view omitting state already seen in Read 1. Mechanisms can wait, reroute, or use a token verifying Region B is far enough along.

**Monotonic reads does not mean every read gets the global latest version.** It only prevents moving backward relative to the causal context already observed.

### 4.3. Monotonic Writes

~~~~text
Write 1: Add product P-42
Write 2: Set P-42.active=true
~~~~

If Write 2 follows Write 1 from the same actor, a replica must not expose `active=true` in a causal view without having applied the product-creation dependency.

### 4.4. Writes-Follow-Reads

~~~~text
Client Binh:
  Reads An's profile version 5
  Writes notification "Viewed profile version 5"
~~~~

The notification write must carry the dependency **profile version 5** that the client observed. This is where architectures lose causality if one service reads from a database and another service sends an update via a fresh client **without forwarding causal context**.

### 4.5. Parallel Sessions Do Not Automatically Share Causal Context

Client A views a post. A background worker receives a request without any **identity/version token**; even inside the broader application, it has no proof of that read.

To link two operations into a causal relationship, pass valid metadata:

~~~~text
Read Post at service A -> causalContext C
Service A -> command to service B (payload + C)
Service B -> Write Comment with C
~~~~

If you drop C and pass only `postId`, an implementation may guarantee causal order only inside one DB session, losing inter-service dependency tracking.

## 5. Comparing Consistency Models

At a glance:

| Model | What Order / Guarantee Does It Require? | What Can Still Happen? |
| --- | --- | --- |
| **Eventual consistency** | When writes stop and the system operates properly, replicas eventually converge under conflict resolution | Replicas may show effects before dependencies; reads may go new then old |
| **Causal consistency** | Preserves order of causally related operations within protected views and sessions | Two concurrent operations can be observed in different orders; reads need not be latest |
| **Sequential consistency** | One valid sequential history for operations, preserving each actor's program order | Need not respect real-time order between two independent clients |
| **Linearizability** | Each operation takes effect at a point between invoke/response, respecting real-time order of non-overlapping operations | May require coordination and lose availability more often during network partitions |
| **Serializable transactions** | Transactions yield outcomes equivalent to some serial transaction order | Need not respect real-time order without additional guarantees |
| **Strict serializability** | Serializable plus real-time order of transactions | Usually higher coordination cost for distributed transactions |

This table is conceptual. **Linearizability is typically defined over operations on an object/service**, whereas serializability applies to groups of transactions; do not merge them into one property.

### 5.1. Why Is Causal Stronger Than Eventual on Ordering?

Eventual convergence normally states only that **replicas eventually reach a converged state**, without requiring intermediate states at every instant to respect `a -> b`.

Causal consistency adds a **visibility ordering** constraint on dependencies.

Example:

~~~~text
a: PostCreated
b: CommentCreated depending on a

Eventual-only replica:
  receives b -> displays comment
  receives a 10s later -> displays post

Causal replica:
  receives b first but knows b requires a
  holds back b until a is visible in the view
~~~~

Causal consistency does not guarantee **a or b will arrive immediately**—only that presentation respects dependencies.

### 5.2. Why Does Causal Not Require One Order for All Concurrent Writes?

Two independent users update two profiles:

~~~~text
a: Update profile of A in VN
b: Update profile of B in EU
a || b
~~~~

The VN replica may see `a` before `b` while the EU replica sees `b` before `a` and still satisfy causal ordering. No dependency requires the two regions to agree immediately on display order.

Under sequential consistency, the model requires one common sequential history explaining permitted observations; causal does not impose the same ordering across independent operations.

### 5.3. Causal Consistency Is Not Linearizability

Suppose two clients share no session/context:

~~~~text
10:00:00 Client A writes price=1390000 -> ACK
10:00:01 Client B in another region reads price -> 1500000
~~~~

A causal system can permit B to read the old price if **B has no causal dependency on A** and the contract does not promise global real-time visibility. A linearizable system for `price` with non-overlapping write/read as shown must respect that the write finished before the read began.

**Relying on causal consistency to lock prices, inventory, or exclusive locks across all clients** is usually insufficient when a single global real-time decision point is required.

## 6. Causality Is Not Timestamp Order

A common design mistake:

~~~~text
if eventA.timestamp < eventB.timestamp:
    assume A causes B
~~~~

This is **wrong**.

Two events on two non-interacting machines can have different timestamps yet still be **concurrent**. Clock skew, NTP adjustments, offline devices, and delayed receipt make this assumption even worse.

### 6.1. Clock Skew Example

~~~~text
Machine A clock fast +300 ms:
  Event a recorded at 10:00:00.500

Machine B clock slow -200 ms:
  Event b receives info from a and emits at 10:00:00.350
~~~~

By timestamps, b looks “earlier” than a. By actual causality:

\[
a \rightarrow b
\]

**Wall clocks cannot reliably detect happens-before.**

### 6.2. Lamport Clocks: One-Way Implication, Cannot Detect Concurrency

A Lamport logical clock increments on every event and updates upon receiving messages. It guarantees:

\[
a\rightarrow b \implies L(a)<L(b)
\]

Yet the converse **does not hold**:

\[
L(a)<L(b) \centernot\implies a\rightarrow b
\]

Two concurrent events can still have different scalar timestamps. Lamport clocks help construct an order extending causality or protocol ordering, yet **comparing two Lamport numbers alone cannot prove a caused b**.

### 6.3. Hybrid Logical Clocks (HLC)

An **HLC** combines a component close to physical time with a logical component to order events more meaningfully than raw clocks when messages are exchanged.

However, **an HLC alone does not store the full dependency graph**. Two HLC values having an order do not prove earlier events were causally related.

A system may use HLC as a **version/timestamp** alongside separate metadata/context to enforce causal visibility. Never take “uses HLC” as automatic proof of end-to-end causal consistency.

## 7. Vector Clocks and Version Vectors

Vector clocks are a standard tool for representing partial orders and detecting concurrency.

Suppose there are two replicas **VN** and **EU**. A causal vector has two entries:

~~~~text
V = [counter_VN, counter_EU]
~~~~

Example:

~~~~text
a at VN: [1,0]
b at VN after a: [2,0]
c at EU receives a then writes: [1,1]
d at VN after b: [3,0]
~~~~

Define component-wise comparison:

\[
V_a \le V_b
\iff
\forall i,\ V_a[i]\le V_b[i]
\]

And strict less-than:

\[
V_a < V_b
\iff
V_a \le V_b
\land
\exists j,\ V_a[j]<V_b[j]
\]

### 7.1. Dependent Example

Given:

~~~~text
V(a) = [1,0]
V(c) = [1,1]
~~~~

Since `[1,0] <= [1,1]` and they differ, `a` precedes `c` under properly constructed vector clocks:

\[
V(a) < V(c)
\]

Replicas know `c` requires progress including component `[1,0]`.

### 7.2. Concurrent Example

Given:

~~~~text
V(b) = [2,0]
V(c) = [1,1]
~~~~

`V(b)` is not `<= V(c)` because `2 > 1` in VN. `V(c)` is not `<= V(b)` because `1 > 0` in EU. The two vectors are **incomparable**:

\[
V(b) \parallel V(c)
\]

This reflects that `c` knows about `a` but not `b`, while `b` does not yet know about the new update at EU.

### 7.3. Merging Causal Context

When a client has observed two states, contexts merge via component-wise maximum:

\[
merge([2,0],[1,1])=[2,1]
\]

This is the conceptual mechanism of **causal context union**. A subsequent request carrying `[2,1]` depends on observed progress from both sources.

### 7.4. Version Vectors Are Not Free

If a system has N independent actors/replicas, naive vectors can grow to O(N) entries. With thousands of actors, metadata size and membership churn become expensive.

Optimizations may include:
- Vectors per **replication group/shard** rather than per user.
- Sparse/compact vectors.
- Dotted version vectors.
- Server-issued causal contexts as opaque tokens.
- Dependency tracking via checkpoints or stable frontiers.
- Metadata compaction or pruning once provably safe.

**Never invent a custom vector-clock format and arbitrarily drop old entries**, because pruning metadata too early can erase the ability to distinguish dependencies from concurrent events.

## 8. Causal Delivery: What If b Arrives Before a?

Suppose two writes occur:

~~~~text
a: PostCreated(P-42)
b: CommentCreated(C-7, P-42), depends on a
~~~~

Replica B receives `b` first because two network paths have different latencies.

A causal replication protocol can attach dependency context:

~~~~json
{
  "eventId": "b",
  "kind": "CommentCreated",
  "aggregateId": "C-7",
  "dependsOn": {
    "VN": 17,
    "EU": 4
  },
  "payload": {
    "postId": "P-42"
  }
}
~~~~

Suppose the replica has only applied:

~~~~json
{
  "VN": 16,
  "EU": 4
}
~~~~

It has not reached dependency **VN:17**. Therefore it can:
1. Receive event `b` and place it in a **pending/buffer**.
2. Request or wait for the missing event from VN.
3. Once VN:17 is reached, apply `b` per protocol.
4. Expose `b` to queries belonging to eligible causal views.

~~~~mermaid
flowchart TD
    B["Receive event b"] --> C{"Dependency context satisfied?"}
    C -->|No| P["Buffer b, wait/fetch a"]
    P --> C
    C -->|Yes| A["Apply / expose b"]
~~~~

This is an **algorithmic model**, not a rule forcing every system to share one global queue.

### 8.1. Pseudocode for Dependency Checking

~~~~text
onReceive(update):
    deps = update.causalDependencies

    if localVisibleFrontier dominates deps:
        applyUpdateSafely(update)
        advanceLocalFrontier(update)
        retryBufferedUpdates()
    else:
        buffer(update)
        fetchOrWaitForMissingDependencies(deps)
~~~~

**Visible frontier dominates deps** makes sense only when versions/counters are properly constructed by the protocol. If an engine only tracks independent per-key sequences, you cannot glue them into a cluster vector and claim causality is guaranteed.

### 8.2. When a Dependency Cannot Arrive

An event might be missing from a log, a source replica may have died, or the network may be partitioned. If the system must uphold causal consistency, it cannot simply **expose b while skipping a**.

Options depend on design:
- Wait until `a` arrives.
- Fetch `a` from another replica/backup.
- Route reads to a replica that already holds the causal past.
- Return timeout / temporarily unavailable for dependent reads/writes.
- Use a snapshot/checkpoint proven to include the dependency.
- Trigger repair when data is missing.

**Never “fix latency” by silently breaking dependency order** when an API promises causal consistency.

## 9. Multi-Region: Per-User Causal Context

A user travels or routes from region VN to Singapore or EU:

~~~~text
Region VN:
  User writes profile v12 -> ACK

Region EU:
  User refreshes profile.
  EU replica is only at v10.
~~~~

If the new request carries no session context, an eventual-only system may return v10. To preserve read-your-writes, the application/session must carry **a causal token corresponding to v12** so EU knows what progress is required.

### 9.1. Session Token

An illustrative token (not a specific product's format):

~~~~json
{
  "sessionId": "S-778",
  "causalContext": {
    "VN": 120,
    "EU": 48
  },
  "issuedAt": "2026-11-14T09:00:00Z",
  "tokenVersion": 1
}
~~~~

When a client calls read:
- Send the token to the server per the API contract.
- The server serves only from a view satisfying the token's dependencies.
- If the replica is behind, it may wait, redirect regions, or return temporarily unavailable.
- The new read response returns an **updated context** for subsequent client calls.

### 9.2. A Session Is Not Necessarily a TCP Connection

If a mobile app switches networks or requests land on another node, the causal session must persist via a **logical session**. If context lives only in memory on one stateless API instance, requests hitting another instance lose the guarantee.

Approaches:
- Driver-supported sessions / causal tokens per contract.
- API gateway / cookies / headers carrying signed/verified opaque tokens.
- Backend storing per-session context in an appropriate store.
- Propagating context across events/commands when handing off to workers.

**Do not assume load-balancer sticky sessions are enough**: failovers, autoscaling, or background queues can change the execution path.

### 9.3. Session Tokens Must Be Protected

Causal context influences how much data or waiting a server performs. Never trust client-tampered tokens with absurdly huge values:

~~~~json
{
  "causalContext": {
    "VN": 999999999999999
  }
}
~~~~

An invalid token can stall requests forever or exhaust resources. For tokens passed through clients:
- Use official driver/SDK formats whenever available.
- Verify integrity or sign tokens when part of the security boundary.
- Bound token size, version, TTL, and cluster/tenant identifiers.
- Never allow clients to arbitrarily inflate clocks/dependencies.
- Ensure one tenant's token never leaks topology or data of another tenant.

Token hardening measures are application requirements; they do not replace authorization policies on source data.

## 10. Propagating Causal Context Across Microservices

Example forum system:

~~~~mermaid
flowchart LR
    API["Gateway"] --> POST["Post service"]
    POST --> PDB[("Post DB")]
    POST --> BUS["Event bus"]
    BUS --> COMMENT["Comment service"]
    COMMENT --> CDB[("Comment DB")]
    CDB --> FEED["Feed service"]
~~~~

Flow:
1. Post service creates the post and obtains **causal context C1** from the source.
2. Client reads the post and keeps/merges C1.
3. Client sends `CreateComment` carrying C1.
4. Comment service creates the comment with dependency C1 per supported protocol.
5. Feed service only exposes the comment in a view satisfying C1.

### 10.1. An Event Bus Does Not Turn Two Databases Into a Causal Store

A broker may guarantee order **within a specific partition/stream**, yet does not automatically enforce causality across all streams, consumers, and databases.

Example:
- `PostCreated` goes to topic `POSTS`.
- `CommentCreated` goes to topic `COMMENTS`.
- Two consumers run on separate clusters.
- `COMMENTS` processes faster than `POSTS`.

You cannot assume reading `CommentCreated` means `PostCreated` is already visible in every downstream store.

If end-to-end causal visibility is needed, you must:
- Represent dependencies in events/metadata.
- Synchronize apply/publish behavior appropriately.
- Use one read model owning both record types in valid order.
- Or adjust the workflow so comments are not surfaced before their parent post is visible.

### 10.2. Cross-Database Causality Is an Application Contract

If Post DB issues one token type while Comment DB uses an independent protocol, **you cannot paste one DB's JSON token into the other DB and expect causal ordering**.

You can design a coordination layer:
- A shared event log with checkpoints / causal dependencies.
- Projections built along an event DAG.
- APIs waiting on a defined downstream checkpoint.
- Passing source versions and verifying them at render time.

**Causal consistency inside one database does not automatically extend to causal consistency across an entire microservice system.**

## 11. A Java Example Modeling Causal Context

To see how **dependencies merge and compare**, we can model vector context in Java 21:

~~~~java
import java.util.HashMap;
import java.util.Map;

public record CausalContext(Map<String, Long> versions) {
    public CausalContext {
        versions = Map.copyOf(versions);
    }

    public boolean dominates(CausalContext prerequisite) {
        return prerequisite.versions.entrySet().stream()
                .allMatch(entry ->
                        versions.getOrDefault(entry.getKey(), 0L)
                                >= entry.getValue()
                );
    }

    public CausalContext merge(CausalContext other) {
        Map<String, Long> result = new HashMap<>(versions);
        other.versions.forEach((replica, version) ->
                result.merge(replica, version, Math::max)
        );
        return new CausalContext(result);
    }
}
~~~~

Usage example:

~~~~java
CausalContext seenInVN =
        new CausalContext(Map.of("VN", 12L, "EU", 3L));

CausalContext seenInEU =
        new CausalContext(Map.of("VN", 11L, "EU", 8L));

CausalContext merged = seenInVN.merge(seenInEU);
// merged = {VN=12, EU=8}

boolean enough = merged.dominates(
        new CausalContext(Map.of("VN", 12L, "EU", 5L))
);
// true
~~~~

This is an **educational model of vector comparison**, **not a complete causal database implementation**. It leaves unaddressed:
- Who is authorized to issue versions and increment clocks.
- When an update is durable or visible.
- Replica membership/reconfiguration.
- Gaps in logs and duplicates.
- Conflict resolution for concurrent versions.
- Shard/tenant isolation and token security.
- Metadata compaction/GC.
- Read snapshots and transaction semantics.

### 11.1. Application Interfaces Keeping Context Explicit

An illustrative abstraction:

~~~~java
public record CausalRead<T>(
        T value,
        CausalContext observedContext
) {}

public record CausalWrite(
        String operationId,
        CausalContext dependencies
) {}

public interface CausalDocumentStore<T> {
    CausalRead<T> read(
            String id,
            CausalContext requiredContext
    );

    CausalContext write(
            String id,
            T document,
            CausalWrite options
    );
}
~~~~

Expected contract:
- Read only returns a state satisfying `requiredContext` or responds **temporarily unavailable**.
- Write carries `causalDependencies` from prior reads/writes.
- Server returns **the observed or newly created context** for the client to merge.

**Do not implement this interface over a plain GET/PUT while merely passing a Map in HTTP headers.** The underlying engine/protocol must actually use that metadata to gate visibility.

### 11.2. Distinguishing Dependency Context from Business Version

A product has `aggregateVersion=18`. That is a sequence for **one aggregate**. It does not tell whether a consumer has seen **version 7 of the owner's account** or **version 12 of the category policy**.

A causal context can span dependencies across keys and actors; a single-dimensional `aggregateVersion` only compares updates to **the same aggregate**.

## 12. MongoDB: Causal Sessions Require Matching Read/Write Concerns

MongoDB supports **causally consistent sessions** within the scope defined by its documentation. A standard requirement for full causal session guarantees is pairing **majority write concern** with **majority read concern**, with operations executed sequentially in the session.

Illustrative Java driver example:

~~~~java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

public final class CausalSessionExample {
    public static Document updateThenRead(
            MongoClient mongoClient,
            String databaseName,
            String id,
            String body
    ) {
        MongoCollection<Document> notes = mongoClient
                .getDatabase(databaseName)
                .getCollection("notes")
                .withWriteConcern(WriteConcern.MAJORITY)
                .withReadConcern(ReadConcern.MAJORITY);

        ClientSessionOptions options = ClientSessionOptions.builder()
                .causallyConsistent(true)
                .build();

        try (ClientSession session =
                     mongoClient.startSession(options)) {
            // Assumes document id already exists.
            notes.updateOne(
                    session,
                    eq("_id", id),
                    set("body", body)
            );

            // Subsequent read in the same session.
            return notes.find(session, eq("_id", id)).first();
        }
    }
}
~~~~

This snippet illustrates a **sequential read-your-writes flow** inside a session. Production code must handle missing documents, `matchedCount`, exceptions, retry policies, cluster configuration, and session migration as required by the app.

**Operational notes:**
- Do not run multiple operations concurrently on the same session when the driver does not support session concurrency.
- A causal session **is not a multi-document transaction**.
- Propagating causal context across sessions/clients does not mean just copying a string session ID; use official driver APIs per contract.
- Never assume external full-text search indexes, caches, or downstream services inherit the same session guarantees.
- Causal consistency does not upgrade a read into a **linearizable read**.

### 12.1. Majority Does Not Fully Replace Causal Sessions

`WriteConcern.MAJORITY` and `ReadConcern.MAJORITY` govern durability/read acknowledgment per MongoDB's contract, yet preserving **specific in-session ordering dependencies** still requires proper use of sessions/APIs.

Conversely, setting `causallyConsistent(true)` while ignoring required write/read concerns must not be mistaken for a strong durability guarantee in every scenario.

### 12.2. Other NoSQL Stores Do Not Automatically Share the Same Semantics

DynamoDB supports strongly consistent reads for certain base-table paths under service conditions, whereas **Global Secondary Indexes** update asynchronously. Never call an eventual GSI query “causal” merely because the previous request wrote to the table.

Cassandra has its own consistency levels and distributed read/write mechanics. Setting `LOCAL_QUORUM` or `QUORUM` does not mean operations across keys, sessions, and regions automatically carry a maintained causal session context; inspect exact guarantees.

Redis provides single-node atomic operations and its own replication. A sequence of GET/SET calls across multiple clients/nodes does not automatically become globally distributed causal consistency.

**Never infer system-wide causal guarantees from feature names like “session,” “quorum,” “strong read,” or “replica.”**

## 13. Causal Consistency and Concurrent Update Conflicts

Causal ordering guarantees **ordering operations that have dependencies**. It does not pick a winner when **two concurrent writers edit the same key**.

Example with two disconnected regions:

~~~~text
Initially:
  profile.nickname = "Lan"

Region VN:
  a: Set nickname = "Lana"

Region EU:
  b: Set nickname = "Lani"

a || b
~~~~

The two replicas can temporarily diverge. Upon reconnection, **conflict resolution** is required to converge or expose branches.

### 13.1. Last-Write-Wins (LWW)

Some systems pick the “newest” version by timestamp/tie-breaker.

Benefits:
- Simple to yield a single final value.
- Avoids retaining multiple sibling versions long-term.

Risks:
- Can silently drop a valid update.
- Skewed physical timestamps misrepresent intent.
- The “winning” version may not even be the causally newest operation if timestamps are poorly designed.
- Independent field-level merges can produce invalid combined states.

If `a` and `b` are concurrent, picking one winner is a **conflict resolution policy**, not proof that the other write never happened.

### 13.2. Multi-Value Registers or Sibling Values

A system can store both concurrent versions:

~~~~json
{
  "nickname": [
    {
      "value": "Lana",
      "version": {"VN": 8, "EU": 2}
    },
    {
      "value": "Lani",
      "version": {"VN": 7, "EU": 3}
    }
  ]
}
~~~~

The application or conflict resolver decides how to merge them.

Drawback: awkward UX when the field is a nickname or billing address; a clear resolution policy is needed.

### 13.3. CRDTs and Causal Convergence

A **CRDT** enables deterministic merging of concurrent updates under a suitable algebra. For instance, a set of “likes” keyed by `userId` or a mergeable counter; exact resolution depends on the CRDT.

Causal consistency can pair with convergence mechanisms, often discussed as **causal+** models: preserving causal ordering while ensuring replicas converge to compatible results once they receive the same set of updates.

However:
- CRDTs do not automatically enforce financial or inventory invariants.
- Duplicate delivery of the same logical event may still need identity/deduplication depending on the CRDT.
- Add-wins vs. remove-wins carry very different semantics for permissions and deletions.
- Non-commutative operations may still require reconciliation or coordination.

### 13.4. Causal Ordering Does Not Force Independent Events to Commute

Two concurrent updates may not commute:

~~~~text
a: Set stock = 5
b: Set stock = 10
~~~~

Applying them in opposite orders yields different states. To converge, the system needs **a deterministic conflict rule** or a coordinated write boundary. Causal consistency **does not resolve this on its own**.

## 14. Causal Consistency Does Not Replace Atomic Transactions

Suppose an order requires two writes:

~~~~text
a: Decrement inventory BOOK-42
b: Create order O-901
~~~~

If `a -> b`, causal order prevents a replica from showing `b` before dependency `a` **inside a protected causal view**. Yet that **does not mean** the two changes form **an all-or-nothing transaction**.

If `a` commits and `b` fails:
- Inventory may already be decremented.
- The order does not exist.
- Causal consistency does not roll back inventory.

You need a transaction spanning both records, or **reservation + saga/compensation**.

### 14.1. Visibility Order vs. Group Atomicity

Two distinct requirements:

1. **Causal ordering:** if `b` depends on `a`, never expose `b` before `a` is visible.
2. **Atomic visibility:** two updates in a batch/transaction become visible **together** or neither becomes visible.

They are related yet distinct. A system can guarantee the first without guaranteeing the second.

### 14.2. Does Not Guarantee a “Latest” Global Snapshot

A transaction may need to read a set of keys at **the same valid snapshot**. Causal reads protect dependencies, yet do not automatically give serializable transactions or globally latest snapshots.

Example:

~~~~text
T1 reads limit=10
T2 reads usedA=6
T3 reads usedB=5
T4 decides to allocate extra quota
~~~~

Without an appropriate consistency boundary across those reads, calculations can still go wrong due to concurrent writers. Causal consistency does not stop **write skew** or **overselling**.

## 15. Which Business Invariants Require Stronger Than Causal?

| Problem | How Does Causal Help? | What Else Is Needed? |
| --- | --- | --- |
| Feed / comments | Avoids showing effects before observed dependencies | Handling deletes, index lag, moderation |
| Profile changes and notifications | Preserves order of profile change before related event appears | End-to-end session context |
| Non-sensitive shopping cart | Prevents backward session reads; merges concurrent updates | Conflict semantics, item identity |
| Collaborative document history | Preserves causal order across dependent edits | OT/CRDT/conflict strategy |
| Like counts | Allows concurrent updates and convergence | User/event dedup, CRDT if needed |
| Hard inventory limits | Prevents showing orders before certain dependencies | Non-negative **conditional reserve / transaction** |
| Wallets / payments | Event ordering aids audit/read models | **Ledger, atomic debit, idempotency, isolation** |
| Exclusive booking slots | Orders already-observed steps | **Unique / conditional guard** |
| Access revocation | Propagates policy updates and dependent events in order | Authoritative permission checks, fail closed when needed |
| Safe config changes | Prevents applying dependent updates before required config | Version/epoch and policy-driven blocking |

### 15.1. Authorization Is an Especially Sensitive Example

Suppose an admin **revokes access** in region VN. A client in region EU with no causal dependency on the revocation can still read the old state under a causal-only contract. If the requirement is “once revocation is confirmed, **no new request may be allowed** anywhere in the system,” causal consistency alone **is insufficient**.

You may need:
- Authorization checks at a stronger authoritative source/decision point.
- Policy versions/epochs and token revocation.
- Read paths guaranteeing sufficient consistency.
- Failing closed when a serving region cannot verify fresh policy state.

**Never treat causal consistency as a promise of instant global permission revocation.**

### 15.2. Inventory Can Look “Properly Ordered” Yet Still Oversell

Two regions independently read `available=1` with no causal link between them:

~~~~text
VN: Read 1 -> Create Reservation A
EU: Read 1 -> Create Reservation B
~~~~

If two independent operations act on stale reads without an atomic guard or escrow, both can reserve the item. Reservation A and B are **concurrent**, so causal ordering imposes no winner.

You need **conditional updates**, a single quota owner, transactions, or escrow-based allocation.

## 16. Availability Under Network Partitions

Causal consistency avoids **global coordination for independent operations**, yet a client that observed a dependency in Region A and then hits Region B while B is cut off from receiving dependencies faces a tough choice:

~~~~text
Client saw Post version 12 in VN.
Client moves to EU; EU replica only has version 10.
VN -> EU network link is severed.
~~~~

To uphold monotonic reads / RYW, EU cannot simply return version 10 and still claim session compliance.

Options:
- **Wait:** wait for the dependency to arrive; latency rises.
- **Reroute:** serve from a replica that already has the dependency, if reachable.
- **Fail / temporarily unavailable:** return a retryable/recoverable error.
- **Degrade under an explicit different contract:** only if the API/client **explicitly opts in** to weaker reads; never silently break the guarantee.

### 16.1. Causal Consistency Does Not Mean Every Request Is Non-Blocking

Some causal stores maintain **high availability** for independent writes during partitions. However, a request carrying a dependency absent from the local replica may have to block or fail.

Therefore track **dependency wait time and unavailable rate**, not just average write latency.

### 16.2. Geo-Replication and p99

Suppose:
- Users in VN generate 100 updates/second.
- EU replicas lag by 200 ms normally.
- An incident spikes lag to 15 seconds.
- A user carries a fresh causal token from VN to EU.

Reads in EU may wait nearly the full lag or reroute; a design doc claiming “local read = 5 ms” is misleading when clients carry dependencies ahead of the replica.

**The cost of causal guarantees surfaces on requests carrying dependencies**, not just in average replication speed.

## 17. Causal Context Across Message Queues and Retries

A pipeline:

~~~~text
Read Customer v7
   -> Create Order O-901 (dep Customer v7)
   -> Publish OrderCreated
   -> Consumer creates Notification
~~~~

If the broker delivers `OrderCreated` twice or the consumer retries, causal context records that the update depends on Customer v7, yet it **does not make the event idempotent**.

### 17.1. Causal and Idempotent Are Two Different Properties

- **Causal:** Notification must respect dependencies `OrderCreated` and `Customer v7`.
- **Idempotency:** delivering the same `eventId` twice must not send two notifications or deduct inventory twice.

An event payload might include:

~~~~json
{
  "eventId": "evt-order-901",
  "aggregateId": "O-901",
  "aggregateVersion": 1,
  "causalContext": {
    "VN": 25,
    "EU": 9
  },
  "payload": {
    "orderId": "O-901",
    "customerId": "C-77"
  }
}
~~~~

Consumers need **`eventId` deduplication** and/or conditional state transitions alongside dependency tracking.

### 17.2. Lost ACK Does Not Break Causality If Retries Are Done Right

If a write committed at the source and the ACK was lost:
- The client must not assume the write never happened.
- Retries should use a stable **`operationId`** or transaction identity.
- Causal context must update from verified outcomes.
- When outcome is unknown, stay in UNKNOWN and reconcile.

Causal consistency preserves **the order of identified events**, without resolving **commit ambiguity** on its own.

## 18. Deletes, Tombstones, and Causal History

Deleting data is also a causally ordered update.

~~~~text
a: Create Post P-42
b: Comment C-7 depends on a
c: Delete Post P-42 after a
~~~~

Depending on timing and concurrency between `b` and `c`, different histories are valid. A replica might see the comment alongside a tombstone for the post—which **can be completely valid**.

### 18.1. Deletes Must Be Versioned/Ordered

If a replica holds an old Post, receives a Delete, and later receives a delayed old Create/Update over the network, the deleted record must not resurrect in violation of version/conflict-resolution rules.

Required elements:
- Tombstones or equivalent metadata.
- Versions/causal context identifying which updates the Delete supersedes.
- Rules for **concurrent update vs. delete**.
- Safe retention / garbage collection for slow replicas.

### 18.2. Garbage Collecting Causal Metadata

If all causal history is purged after one day while a replica can be offline for seven days, the system needs a safe strategy when old events return.

An implementation may use a **stable frontier**, checkpoints, or snapshots proving all dependencies prior to a cutoff are integrated so metadata can be compacted. This must follow protocol; never prune vectors/tombstones arbitrarily just to save space.

### 18.3. Legal Deletion vs. No Longer Query-Visible

A record disappearing from the feed does not prove every replica, WAL, snapshot, backup, and search index purged the data per legal compliance. Causal consistency is not an automatic permanent erasure or compliance mechanism.

## 19. Caches, Search Indexes, and Read Models Can Break End-to-End Causality

Suppose the backend database is causal-consistent, yet the API reads via a cache:

~~~~text
Source:
  Write profile v12, then Write notification v2 dependent on v12.

Profile cache:
  still at v10.

Notification read model:
  already sees v2.
~~~~

The app renders notification v2 alongside profile v10. **Causal consistency at the source does not automatically propagate through caches and projections.**

### 19.1. Causal-Aware Caching

A cache entry can store:
- **Value version**.
- **Causal context/checkpoint** accepted by the source.
- **Source-of-truth identifier**.
- Refresh/fallback policy when a token requires a newer version than cached.

Pseudocode:

~~~~text
readProfile(id, requiredContext):
    cached = cache.get(id)

    if cached exists and cached.context satisfies requiredContext:
        return cached.value

    authoritative = source.read(id, requiredContext)
    cache.put(id, authoritative.value, authoritative.context)
    return authoritative.value
~~~~

Never compare an `aggregateVersion` arbitrarily against an unrelated causal vector format. The cache must share the source's version/dependency model.

### 19.2. Search Indexes Have Their Own Query Visibility

An event applied by an indexer may not yet be **searchable** due to refresh or segment publishing delays. If the UI must see the Post before the Comment, consumer ACK alone is not enough; evaluate **query-visible checkpoints** on the real search path.

You may need to:
- Publish the Comment only once the search view sees the dependency.
- Render the Post from the source when search lags behind.
- Wait for the index checkpoint with a timeout.
- Return a “syncing” state rather than showing inconsistent data.

### 19.3. Pagination Across Multiple Versions

If a feed updates continuously, page 1 and page 2 may come from two different snapshots. Causal consistency does not automatically make a paginated listing an **immutable snapshot**. To avoid duplicates or skipped items across pages, use cursors, tie-breakers, and snapshot tokens as supported.

**Freshness, causality, and snapshot consistency are overlapping but distinct goals.**

## 20. Defining Session Units and Information Paths

A system may involve:
- A user's web session.
- A database driver session.
- A transaction session.
- A message consumer context.
- A request/trace context.

They are **not automatically identical**. To preserve causal consistency, the design must define:
1. **Who is the actor?** User, device, service, or workflow?
2. **Which operations are ordered?** Sequential reads/writes or explicit dependencies.
3. **Where is metadata stored?** Driver session, token, server session store, or event log.
4. **Does context survive restarts?** If not, session guarantees can break.
5. **Which boundaries carry context?** Browser → API → worker → DB.
6. **Which reads must honor the token?** Primary, replica, GSI, search, cache?
7. **When dependencies are missing, what happens?** Wait, route, fail, or explicitly disclose degradation?
8. **When context grows too large, how is it compacted per protocol?**

### 20.1. Offline Mobile App Case

A mobile app views Post v12 and goes offline. While offline, the user writes Comment C-7.

If the app saves causal context v12 and attaches that dependency when back online, the backend can avoid publishing C-7 out of causal order on supported paths.

If the app sends only `postId`, the server cannot tell whether the comment was written against v12 or another copy; source validation/rebase logic or client-supplied **read tokens** are required.

### 20.2. Multiple Tabs or Devices for the Same User

Tab 1 saw profile v12; Tab 2 still holds context v10. If the business promises **account-wide monotonic reads**, contexts must synchronize/merge across tabs and devices or rely on backend session state. Per-tab causal sessions **do not automatically carry RYW across devices**.

Always declare exact guarantee scope: **per DB session, HTTP session, device, account, or system-wide**?

## 21. Observability: Measure Causality, Not Just Replication Lag

A replication dashboard showing **average lag = 100 ms** does not prove causal consistency holds.

Metrics to monitor:

| Group | Metric | What It Reveals |
| --- | --- | --- |
| **Dependency** | Missing dependency count, age | Which events are blocked waiting on causal past? |
| **Causal delivery** | Buffered updates, buffer age, apply rate | Can the system handle out-of-order events? |
| **Session** | Probe-measured RYW / monotonic-read violations | Are clients seeing older views? |
| **Visibility** | Commit-to-query-visible p95/p99 | How long until dependent results become readable? |
| **Replication** | Per-region stream lag, oldest unreplicated event | Which region is falling behind? |
| **Blocking** | Causal-wait duration, timeout count | The latency cost of the guarantee |
| **Metadata** | Causal token bytes, vector entries, merge cost | Cost of storing/passing context |
| **Conflict** | Concurrent version count, resolution outcomes | Are updates being dropped or merged? |
| **Recovery** | Gap repair, replay, snapshot bootstrap | Do replicas preserve causal order after offline recovery? |
| **Foreground** | API p50/p95/p99, error rate, achieved throughput | Impact on end users |
| **Resource** | CPU, memory, network, storage | Metadata and buffer overhead |

### 21.1. Event Lag Is Not a Causal Violation

A replica lagging by 20 seconds that **withholds effects until their causes arrive** still preserves causal consistency. Conversely, a replica lagging by only 50 ms that exposes a comment before its post has already violated it.

**Freshness SLOs** and **causal ordering invariants** must be measured separately.

### 21.2. Do Not Check Only the Current Value

If Post P-42 reached v3 after v1 and v2 were used to create comments, tests must validate the causal view of **the depended-upon version**, not just look up the current value by ID.

Use synthetic objects and version markers in test environments:
- Every update carries a unique `operationId`.
- Events carry identifiable dependency IDs/versions.
- Probes log read session contexts and applied versions.
- Check whether any read returned a child while omitting its causal past.

### 21.3. Tracing Along Dependency Chains

A trace may record distinct IDs:

~~~~text
requestId       = REQ-442
sessionId       = S-778
postOperationId = OP-201
commentOpId     = OP-202
causalContextId = CTX-889
traceId         = TRACE-...
~~~~

Never put **full vectors with thousands of entries** into high-cardinality metric labels. Logs/traces can capture diagnostic samples while protecting user privacy and sensitive fields.

## 22. Designing Controlled Experiments

A test verifying causal consistency must construct **real dependencies**, rather than firing writes back-to-back and comparing timestamps.

### 22.1. Minimal Dataset

~~~~text
Post:
  id = P-42
  version = 1
  operationId = A

Comment:
  id = C-7
  postId = P-42
  dependsOn = A
  operationId = B

Like:
  id = L-8
  targetId = P-42
  operationId = D
  no dependency on B if concurrent
~~~~

Scenario:
1. Writer A creates the Post; record ACK and causal context.
2. Writer B **reads the Post** in a suitable session.
3. Writer B creates the Comment with the observed context.
4. Independent Writer D creates the Like.
5. Perturb delivery order so EU receives B before A.
6. Reader C in EU attempts to read Comment and Post under the causal session contract.
7. Verify Comment B is not exposed before dependency A in the required view.
8. Let D arrive before or after freely: D's order relative to B **is unconstrained** when concurrent.

### 22.2. Test Matrix

| Scenario | Manipulation | Invariant / Outcome |
| --- | --- | --- |
| Program order | One client writes `a` then `b` | Do not expose `b` while skipping `a` |
| Read-then-write | Client reads `a` then writes `b` | `b` carries dependency `a` |
| Transitive chain | `a -> b -> c` across three services | Reader seeing `c` must have causal past of `a` and `b` |
| Concurrent writes | Two clients exchange no context | Do not demand total order; conflict rule holds |
| Out-of-order delivery | Deliver `b` to replica before `a` | Buffer/wait/fetch; never expose `b` early |
| Session migration | Write VN, read lagging EU | RYW/monotonic read or wait/reroute |
| Multiple tabs | Each tab has different context | Matches published scope guarantees |
| Message replay | Broker redelivers duplicate event | Causal + idempotency prevents double effect |
| Network partition | EU lacks dependency | Never silently return violating view |
| Clock skew | Shift machine clocks in testbed | Never infer causality from physical clock |
| Replica restart | Node recovers from older snapshot | Never apply child ahead of causal history |
| Tombstone GC | Delete plus delayed old update | Never resurrect deleted data illegally |
| Search lag | Source has context, search lacks it | Do not confuse source guarantee with UI guarantee |
| Large token | Context with many actors | Memory/bandwidth limits and input validation |
| Cross-region failover | Client fails over after ACK | Session context is preserved |
| Multi-item workflow | `a` then `b` on two keys | Do not assume atomic batch |
| Hot user/session | Many operations in one session | Measure dependency wait, p99, throughput |

### 22.3. Tests Must Not Force Concurrent Updates Into One Order

If `a || b`, an assertion like:

~~~~text
"Regions VN and EU must see a before b at all times"
~~~~

**demands something stronger than causal consistency**. A valid test asserts only:

~~~~text
If a -> b, never observe b without causal past a.
If a || b, order may differ, yet conflict resolution
must follow the product's convergence contract.
~~~~

### 22.4. Watch Out When Testing Deletes

A naive test asserting “reading a Comment without getting its Post is a failure” can **report false positives** if the Post was validly Deleted after Create.

To test accurately:
- Record versions for Create, Update, and Delete.
- Store causal dependencies.
- Use read/visibility metadata or valid snapshots.
- Verify replicas are not missing required causal past.
- Distinguish **absent because Create has not arrived** from **absent because a subsequent Delete arrived**.

## 23. Performance Comparison: Eventual, Causal, and Stronger Models

Suppose a multi-region app serves:
- 20,000 reads/s.
- 5,000 writes/s.
- 80% independent operations across users.
- 20% operations with dependency chains (post -> comment -> notification).
- Normal replication lag 80 ms, spiking to 10 seconds during incidents.
- Normal read p99 SLO 150 ms.

A **hypothetical** benchmark table:

| Scenario | Read p99 | Dependency Wait p99 | Causal Violations | Notes |
| --- | ---: | ---: | --- | --- |
| Eventual-only, no context passed | 40 ms | 0 ms | Possible | Fast reads, may see effect before cause |
| Causal, dependencies already local | 55 ms | 0–10 ms | None per contract | Metadata and dependency checks |
| Causal, session moves to lagging replica | 280 ms | 220 ms | None per contract | Waits or routes across regions |
| Causal, region partitioned | Timeout/fail | Unavailable | None claimed | May sacrifice availability |
| Global strong read on supported path | 350 ms | Not measured identically | Stronger scoped guarantee | Higher coordination/latency |

**All numbers are hypothetical and cannot compare real products.** Causal consistency can be very fast when dependencies already reside at the nearest replica, yet when a session carries a fresh token from a recently updated region to a lagging region, p99 can be dominated by **dependency wait**.

### 23.1. One SLO Is Not Enough

Separate:
- **Causal correctness:** 0 violations across verifiable histories.
- **Freshness:** p99 or share of updates query-visible within deadline.
- **Availability:** requests rejected because dependencies are missing.
- **Latency:** p50/p95/p99 split by requests with vs. without dependencies.
- **Recovery:** catch-up time after network partitions.
- **Cost:** metadata bytes, buffer sizes, network traffic, replica capacity.

Never hide causal violations by **excluding timed-out requests** without reporting availability. Likewise, never improve p99 by silently returning stale data that breaks the contract.

## 24. Runbook When an Effect Appears Before Its Cause

Symptom: feed shows a comment while the corresponding post is missing.

### Step 1 — Verify the True Causal Relation

- Was the comment genuinely created **after reading which Post version**?
- Is there an `operationId` / dependency token from that read session?
- Was the post created in another transaction and then validly deleted?
- Is the post hidden by privacy/moderation/filtering rather than un-replicated?
- Did both record types pass through **the same causal store** or two independent read models?

**Never infer from `postId` alone** that the system established a causal dependency.

### Step 2 — Trace Versions and Read Paths

- Which version are the source Post and Comment at?
- Which replica served the request?
- Was the session's causal context sent?
- Which events have brokers/CDC delivered?
- Which checkpoints have search/cache reached?
- Did the client switch sessions or regions before reading?

### Step 3 — Separate Stale Reads from Dependency Violations

- Replica lacks the new version and has not exposed the child either? Normal lag.
- Replica exposed the child while missing its dependency? Potential violation.
- Child carried context, yet a service ignored it at render time? End-to-end propagation bug.
- Parent was deleted afterward? Inspect history rather than relying solely on `GET not found`.

### Step 4 — Protect Users While Mitigating

Depending on contract and sensitivity:
- Temporarily wait on or hide dependent updates lacking context.
- Route reads to a region holding the dependencies.
- Fall back to version-checked source reads when required.
- Return “syncing” with a retry token if unfulfillable.
- For authorization/inventory, use stronger checks or fail closed.

### Step 5 — Recover and Verify

- Fix session-token or event-dependency propagation.
- Repair missing stream segments, checkpoints, and replicas.
- Avoid replaying children ahead of parents; handle duplicates idempotently.
- Re-test the `a -> b -> c` chain across regions.
- Monitor dependency backlog, p99 causal wait, and read-session violations.
- If the break happened in downstream search/cache, document clearly which layer broke the guarantee scope.

## 25. Common Misconceptions

1. **“Causal consistency means every replica always has the latest data.”** No; it preserves causality, not global real-time visibility.
2. **“A smaller timestamp is always the cause.”** No; two independent events can be concurrent regardless of clock values.
3. **“If a client writes a then b, every replica sees both immediately.”** No; replication can lag, as long as `b` is not exposed without dependency `a` in protected views.
4. **“Eventual consistency automatically preserves post -> comment order.”** There is no causal ordering guarantee unless explicitly designed.
5. **“Causal consistency = sequential consistency.”** No; causal only imposes a partial order on dependent operations.
6. **“Causal consistency = linearizability.”** No; linearizability adds real-time precedence for non-overlapping operations.
7. **“Having vector clocks makes a system causally consistent automatically.”** No; protocols must also gate apply/visibility and propagate context properly.
8. **“Lamport clocks tell for sure whether two events are concurrent.”** Scalar clocks cannot distinguish concurrency from number comparisons alone.
9. **“HLCs store all dependencies automatically.”** No; an HLC is not a full vector of the causal past.
10. **“Same requestId means same causal session.”** `requestId` and session context serve different roles.
11. **“Every HTTP request in an account automatically shares causal past.”** Not unless context is synced or forwarded.
12. **“Brokers preserve order within a partition, so all topics are causally ordered.”** No; cross-stream dependencies need separate handling.
13. **“A causal-consistent database means cache/search are causal too.”** No; downstream layers must preserve context independently.
14. **“Seeing a comment without getting the post is always a bug.”** The post may have been validly deleted or filtered.
15. **“No conflicts occur when causal ordering is preserved.”** Two concurrent writers can still conflict.
16. **“Causal consistency prevents overselling.”** No; inventory requires conditional updates, transactions, or escrow.
17. **“Causal consistency gives exactly-once retries.”** No; operation identity and idempotency are required.
18. **“Causal transactions mean multi-document all-or-nothing.”** No; causal visibility and transaction atomicity differ.
19. **“A region missing a dependency can still return stale data and claim RYW.”** No; it must wait, route, fail, or explicitly downgrade under a disclosed contract.
20. **“Low replication lag proves causality is never violated.”** No; measure actual dependency ordering.
21. **“Clients can freely adjust clocks in causal tokens.”** No; format, validation, and security controls are required.
22. **“Keeping causal context in a Java ThreadLocal is enough.”** Insufficient across services, instances, queues, or devices.
23. **“Causal consistency guarantees legal data deletion system-wide.”** No; backups, indexes, and replicas have separate lifecycles.
24. **“A sequential test against one replica is enough.”** No; you must inject out-of-order delivery, region migrations, and failures.
25. **“Causal consistency is always faster than strong consistency.”** Cost depends on workload, topology, and actual dependency waits.

## 26. Practice Exercise: Multi-Region Forum

A forum platform built with Java 21 and NoSQL has:

- **Three regions**: VN, EU, US.
- Entities: Post, Comment, Reaction, and UserProfile.
- Posts and Comments use separate collections; feeds are built via an asynchronous stream/index.
- Peak load: 20,000 reads/s and 5,000 writes/s.
- Normal replication lag: 100 ms, spiking up to 15 seconds during network faults.
- Mobile apps can switch regions mid-session or draft comments offline.
- Some users edit their profile and immediately post a comment.
- An auth service revokes access permissions, which must not violate security policy.
- The system must keep valid comments/reactions while supporting post edits and deletes.

### Part A — Draw Happens-Before Relations

Given events:

~~~~text
a: An creates Post P-42 in VN.
b: Binh reads P-42 in VN.
c: Binh writes Comment C-7 depending on b.
d: Chi changes avatar in EU without seeing a/b/c.
e: Dung reads C-7 in US and sends Reaction R-5.
~~~~

1. Draw the DAG for a, b, c, e.
2. Must event `d` precede or follow `c`?
3. Write the causal past set of `e`.
4. If US receives `e` before `c` and `a`, what must happen to preserve causal visibility?

**Hint:** `a -> b -> c -> e`; `d` can be concurrent. A view exposing `e` must include its corresponding dependencies per protocol.

### Part B — Vector Clocks

Given three vectors:

~~~~text
V1 = [VN=4, EU=2, US=1]
V2 = [VN=4, EU=3, US=1]
V3 = [VN=5, EU=2, US=1]
~~~~

Answer:
- How do V1 and V2 relate?
- Are V2 and V3 comparable?
- What is `merge(V2,V3)`?
- Why is a physical timestamp on V2/V3 insufficient to conclude which event caused which?

**Hint:** `V1 < V2`; `V2` and `V3` are incomparable; `merge = [VN=5, EU=3, US=1]`.

### Part C — Session Migration

A mobile app in VN observed Post v12 and then switched to EU. The EU replica only has v10.

1. How should causal context be passed?
2. May EU return v10 under a monotonic reads contract?
3. During a VN–EU network cut, when should the server wait, route, or fail per API?
4. Propose SLIs for **causal-wait p99** and timeouts.

### Part D — Concurrent Conflicts

Two users edit the same post's title in two regions without causal dependency. Compare:
- Last-write-wins.
- Multi-value registers.
- A collaborative merge mechanism (OT/CRDT) where appropriate.

How can each lose data or require conflict-resolution UI? Is causal consistency **alone enough to pick a winner**?

### Part E — Deleting a Post

An creates P-42, Binh writes a comment after reading P-42, and then a moderator deletes P-42. The feed returns the comment while `GET P-42` returns “deleted.”

- Is this definitely a causal violation?
- Which metadata/version is needed to distinguish **Create not received yet** from **Delete already received**?
- Must tombstones and causal context be retained if the EU replica is offline for a long time?

### Part F — Inventory and Authorization

A product has one unit left, and two regions reserve concurrently. Meanwhile, an operator revokes access for account X in VN.

- Why does causal consistency not prevent overselling by itself?
- Once revoke is ACKed, will every new request in US be rejected immediately by causal consistency alone?
- Propose **conditional guards/escrow** for inventory and **authoritative checks/epochs/fail-closed** for permissions.

### Part G — Observability and Fault Injection

Design tests for:
1. Delaying `PostCreated` while delivering `CommentCreated` first to a replica.
2. Migrating a session from VN to EU while EU is lagging.
3. Submitting an offline mobile comment with a dependency token.
4. Duplicate and out-of-order events during broker retries.
5. A 15-second network partition.
6. Rebuilding a search index from a snapshot while events keep arriving.
7. Holding an old reader/snapshot while deleting a post.
8. Two concurrent writers modifying the same field.

Each test must record **how the causal prerequisite was created**, the exact read operation used to verify, acceptable outcomes, and metrics: **dependency wait, pending age, p99, errors, duplicate effects, reconciliation mismatches**.

### Part H — Java API and Context Propagation

Design two endpoints:

~~~~http
POST /posts
POST /comments
~~~~

A comment-creation request must carry `postId` and the causal context from the preceding post read. Describe:
- How tokens are issued and verified by the server.
- How contexts merge across multiple reads.
- What response is returned when client context is ahead of the replica.
- How to prevent clients from forging huge vectors.
- Whether context is preserved when publishing through a queue.
- What UI options exist if the search index is not yet searchable.

### Solution Direction

For feeds, causal consistency preserves **Post -> Comment -> Reaction** relationships without forcing independent operations into one global total order. However, the system needs **session/causal metadata across services and regions**, plus buffer/wait/reroute logic when a replica lacks dependencies. Concurrent writes still need dedicated conflict resolution; invariants like inventory, payments, and permission revocation need stronger decision paths. Search, caches, and brokers must either participate in the visibility contract or be treated explicitly as eventual layers with clear fallbacks/UX.

**Conclusion:** **Causal consistency protects cause-and-effect relationships, not a global real-time order.** It requires that whenever an effect is observed, **its causal past** is not omitted in valid views. Achieving this in distributed NoSQL systems requires identifying **program order, reads-from, and transitivity**, propagating **causal context** across sessions, services, and regions, handling **out-of-order replication**, and monitoring **dependency wait alongside query visibility**. Concurrent operations still require conflict resolution; business flows requiring multi-item atomicity, uniqueness, oversell prevention, or instant revocation need **appropriate additional guarantees**. Design causal consistency along **the application's actual read/write paths**, and verify it with dependency-aware histories and network-fault tests rather than relying solely on consistency labels or average replication lag.
