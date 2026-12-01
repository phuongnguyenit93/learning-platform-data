# Write Authority After Failover and In-Flight Operations

## 1. Introduction: Did a Write Succeed or Fail When the Leader Disappears?

Suppose a ticketing application writes to a NoSQL system with three replicas:

~~~text
Replica A: current leader
Replica B: follower
Replica C: follower
~~~

A customer submits a request to hold the last seat:

~~~text
POST /reservations
Idempotency-Key: hold-cart-9001

{
  "seatId": "concert-42-A01",
  "customerId": "customer-42"
}
~~~

At that exact moment, node A fails. The client sees only a **timeout**. Nobody on the application side knows for sure what A accomplished before losing connectivity:

- A may never have received the request.
- A may have received it without appending to its log.
- A may have appended to its local log without replicating.
- A may have replicated, satisfied commit conditions, yet failed before sending the ACK.
- A may have committed and sent the ACK, yet the response was dropped on the wire.
- A may have called payments or emitted events before transaction confirmation, leaving external side effects outside the DB.
- A may not have crashed at all, only suffered a **network partition**; it might keep running with stale write-authority state.

After failover, node B or C can become the new leader. The question is not merely *"which node is leader?"*—it is:

**Who holds authority to keep accepting writes, which write history is recognized, what happens to in-flight commands, and how can clients retry without creating duplicate data or breaking invariants?**

This is the focus of **"Write Authority After Failover and In-Flight Operations"** in the **"Consensus and Write Authority"** chapter of the Distributed NoSQL Databases module.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **failover, leader election, failback, split-brain, and fencing**.
2. Understand write authority via **terms, epochs, generations, leases, or ownership metadata**.
3. Distinguish the milestones **received, appended, replicated, committed, applied, and acknowledged**.
4. Classify outcomes as **COMMITTED, REJECTED, and UNKNOWN** when a request times out.
5. Explain why an old leader must lose write authority once a new leader is elected.
6. Analyze the fate of committed and uncommitted log entries across failovers.
7. Design retries with **idempotency keys**, conditional writes/CAS, and reconciliation.
8. Understand the boundaries of Raft, MongoDB replica sets, Cassandra, Redis, and DynamoDB.
9. Handle external side effects outside the DB via outboxes, inboxes, sagas, or reconciliation.
10. Write Java APIs and test scenarios covering in-flight operations, failovers, retries, and split-brain.

---

## 2. Five Concepts That Must Not Be Conflated

| Concept | Meaning | Example |
|---|---|---|
| **Leader / Primary** | Node currently tasked with coordinating/accepting writes under a protocol | Replica A accepts Order writes |
| **Follower / Replica** | Node storing/receiving history copies, optionally voting in quorums | Replica B receives log entries from A |
| **Failover** | Shifting serving responsibility to another node after failure or lost authority | B is elected leader |
| **Failback** | Returning serving role under policy, not necessarily automatic | A recovers and rejoins as follower |
| **Write authority** | Right to decide or confirm valid writes within a scope | Leader of the group holding `seat-42` |

A node being **alive** does not mean it still holds write authority. A node **called primary by a client** does not mean it still holds the primary role under the latest consensus state.

### 2.1. Failover Is More Than Changing an IP Address

A simple diagram:

~~~mermaid
flowchart LR
    C["Client"] --> R["Driver / router"]
    R --> A["Leader A - term 7"]
    A --> B["Follower B"]
    A --> D["Follower C"]
    A -. "Lost communication" .- B
    B --> E["B elected in term 8"]
    R --> E
~~~

Switching traffic from A to B is only the **routing** step. A safe failover also requires:

- Electing the new leader/owner under a valid protocol.
- Preserving already-committed writes.
- Preventing the old owner from confirming conflicting writes.
- Handling incomplete entries/requests.
- Updating metadata and client drivers.
- Recovering lagging replicas and checking external side effects.

### 2.2. Write Authority Is Scoped

A sharded cluster can have separate leaders per partition/consensus group:

~~~text
Partition P1: leader A, followers B/C
Partition P2: leader D, followers E/F
Partition P3: leader G, followers H/I
~~~

When A loses authority on P1, you cannot infer D also lost authority on P2. **Analyze failovers per key, shard, group, region, and actual topology.**

### 2.3. Leaderless Systems Do Not Have a "New Leader" in the Same Sense

Not all NoSQL systems use single-leader replication. Leaderless/multi-leader systems can let multiple coordinators accept writes under distinct quorum, versioning, or conflict-resolution rules.

Hence Raft's **term/leader election** rules cannot be copied verbatim onto regular Cassandra writes or every global table mode.

---

## 3. Distinguishing Six Milestones in a Write's Lifecycle

A request can pass through these stages:

~~~mermaid
flowchart LR
    A["Received"] --> B["Appended locally"]
    B --> C["Replicated"]
    C --> D["Committed"]
    D --> E["Applied"]
    E --> F["ACK to client"]
~~~

This is a **conceptual diagram**. In some engines, application order, ACK timing, storage flushes, and replication differ. Always verify actual milestones against the product contract.

| Milestone | What happened | What you CANNOT infer automatically |
|---|---|---|
| **Received** | Server received request | Anything persisted |
| **Appended locally** | Receiving node stored entry locally per protocol | Entry accepted by other replicas |
| **Replicated** | Entry reached some replicas | Committed or durable under failure model |
| **Committed** | Protocol recognizes entry under commit rule | Client knows result; read path applied it |
| **Applied** | State machine applied committed change | Downstream/search/payments finished |
| **ACK sent/received** | Response sent or received by client | All replicas, caches, indexes synced |

### 3.1. Append Does Not Mean Commit

Suppose A wrote `reserve(seat-A01)` to its local log and then lost authority before the entry committed.

Under a valid consensus protocol, the new leader might not hold that entry and is permitted to replace **uncommitted** log tails per protocol rules. If the client treated `append` as selling the seat, the application promised ownership that no longer exists.

### 3.2. Replicated to Multiple Nodes Still Needs Commit Rules

In Raft, conditions such as **entry term, log matching, leader completeness, and commit index** determine which entries are recognized as committed. Never oversimplify to "whenever 2 of 3 nodes hold a record, every entry is committed" while ignoring protocol rules.

### 3.3. Committed Does Not Mean the Client Received the ACK

Example:

~~~text
T1: A sends entry to B.
T2: Protocol commit conditions are met.
T3: A applies change.
T4: A sends HTTP response.
T5: Network drops response.
T6: Client times out.
~~~

At T6, **the database may already have committed successfully**. A client-side timeout must never be interpreted as a rolled-back transaction.

### 3.4. ACKs and Durability Depend on Policy

An ACK returned under a weak write concern/commit level may not promise surviving failover. An ACK under a stronger majority/commit policy protects committed writes within **the protocol's stated failure model**.

Separate:

- Received by a node.
- Quorum/consensus committed.
- Fsynced to durable storage.
- Client ACKed.
- Survives failover, zone loss, or region loss.

Never use a single word "success" for all of these.

---

## 4. Write Authority via Terms or Epochs

In leader-based consensus protocols, a **term/epoch** is a logical generation distinguishing leadership tenures.

~~~text
Term 41:
  A is leader.
  B, C are followers.

A is isolated from B/C.

Term 42:
  B is elected leader.
  C accepts B.
  A does not yet know it lost authority.
~~~

### 4.1. Why Do Tenure Numbers Need to Increase?

If replicas accepted commands from two different leaders without checking generations, one key could receive two conflicting histories.

A stale-term message must be handled per protocol:

~~~text
Incoming command: term=41, proposed leader A
Replica current term=42

=> Reject A as valid leader of the new term.
~~~

In Raft, a server observing a higher term updates its term and stops acting as leader of the older term. Message handling must follow the full protocol, not merely compare one integer while ignoring all other metadata.

### 4.2. Terms Are Not Timestamps

Terms are **logical** generations governed by the protocol. They are not wall-clock time (`Date.now()`) or per-machine physical time order.

Even if two nodes' clocks skew by several seconds, terms manage authority under consensus. Never mint terms using system clocks and assume you built safe leader election.

### 4.3. Incrementing a Term Without Quorum Is Insufficient

A node cannot simply increment `epoch` in memory and declare itself the rightful owner while other nodes continue accepting writes. Authority must come from a **consistent granting mechanism**, including required membership/quorums/metadata stores.

### 4.4. Fencing Tokens for External Resources

Suppose A holds a generation-41 lease to process a file. A pauses for a long time; the lease expires. B receives new authority with token 42 and writes to object storage. Then A wakes up and sends its stale write.

If object storage or the target service does not check fencing tokens, A can overwrite newer data even after the coordinator revoked A's lease.

A fencing mechanism:

~~~text
Destination's highest accepted token = 42

Write from B (token 42): accepted
Write from A (token 41): rejected as stale
~~~

**Lease expiration clocks cannot stop a paused process by themselves.** Fencing must be enforced at the final point applying side effects or via an equivalent authoritative protocol.

### 4.5. Fencing Differs from Idempotency

- **Fencing tokens:** block old owners from acting after losing authority.
- **Idempotency keys:** prevent the same business intent from executing multiple times on retry.

The same request ID could still be sent by an expired old owner; the same new owner could still trigger a side effect twice without idempotency. Many workflows need **both**.

---

## 5. Split-Brain: Two Nodes Both Believe They Can Write

**Split-brain** occurs when two components both consider themselves authoritative to accept/commit conflicting changes for the same data scope.

~~~mermaid
sequenceDiagram
    participant CA as Client on side A
    participant A as A (old leader, term 8)
    participant B as B (new leader, term 9)
    participant CB as Client on side B

    Note over A,B: Network partition
    CA->>A: Reserve seat-A01
    A-->>CA: "Success" if fencing is missing
    CB->>B: Reserve seat-A01
    B-->>CB: Success
    Note over CA,CB: Two conflicting promises for one seat
~~~

### 5.1. Quorums Prevent Both Sides From Committing in Proper Models

In an N=3 consensus group, any two majority quorums of size 2 intersect. When leader election, commits, and membership follow protocol properly, the single-node side cannot claim a majority to commit new writes as a valid leader.

This does not mean **every old node immediately stops executing**; it may keep processing requests locally before learning it lost authority. The protocol **preventing it from confirming illegal commits** is the key safeguard.

### 5.2. A Stale Leader Can Still Return Wrong Reads

An isolated old leader still holds its local data. If it serves a linearizable read without verifying authority per protocol, clients can observe stale state after the new side committed.

Hence a **strong read from leader** in consensus systems may require ReadIndex/quorum checks, valid leases under timing assumptions, or other read barriers. "Read from primary" is insufficient if the primary is stale.

### 5.3. Availability Yields on the Unauthorized Side

For a scarce resource, a partitioned side cannot both confirm writes independently and guarantee zero conflicting promises without a suitable quota/authority design.

When lacking quorum/authority, a system can:

- Reject writes.
- Wait up to a deadline and fail.
- Record **`PENDING`** requests not treated as confirmed allocations, under a separate workflow.
- Serve stale reads only if the product allows it and states freshness clearly.

Never report `CONFIRMED` without authoritative backing.

### 5.4. Quorums Do Not Replace Business Invariants

Even on a consensus leader with linearizable single-key operations, two requests that both read `available=1` and then both write `available=0` across separate operations can still create two reservations.

You need **conditional updates/CAS/transactions** for business operations. Consensus orders writes; the application must express business preconditions as atomic operations.

---

## 6. Modeling Outcomes After Failover

A write API should distinguish at least three outcomes:

| Outcome | Meaning | Client/application action |
|---|---|---|
| **COMMITTED** | Proof the operation completed per commit contract | Return recorded result on retry |
| **REJECTED** | Proof preconditions failed or operation was disallowed | Return appropriate business error |
| **UNKNOWN** | Client cannot verify whether the operation committed | Use stable ID, query/reconcile, or retry idempotently |

You can also add `PENDING` for workflows not yet in a terminal state and `COMPENSATING` for side effects undergoing compensation.

### 6.1. Where Do HTTP Timeouts Belong?

Typically:

~~~text
Socket timeout
Connection reset
Gateway timeout
Broken pipe
~~~

**Provide insufficient information to conclude uncommitted.** Treat outcomes as `UNKNOWN` until concrete evidence proves otherwise.

### 6.2. Conditional Failures Can Mean a Retry Already Succeeded

If a client retries the same `reservationId`, a conditional insert may fail because the record already exists. Read it back and check:

- Same business request ID?
- Matching payload hash?
- State already `HELD`/`CONFIRMED`?
- Record belongs to the right tenant/user?
- Or is it an ID collision from a different request?

Never treat every duplicate-key error as success, nor treat every duplicate-key error as a fresh failure.

### 6.3. Outcomes Must Be Verified From an Authoritative Source

After failover, a secondary or search index may be stale. Relying on a stale read saying "reservation not found" can cause the client to issue a brand-new request and create duplicates.

Use:

- Read APIs with suitable consistency.
- Request ledgers/idempotency records on an authoritative source.
- Transaction outcome/status endpoints when available.
- DBMS-supported retry tokens.
- Reconciliation when outcomes stay ambiguous.

**A stale `404 Not Found` is not proof an earlier write failed to commit.**

---

## 7. Which Entries Survive Leader Failover?

Consider three replicas A, B, C and an indexed log:

~~~text
Index:       1   2   3   4   5   6   7
Entry:       a   b   c   d   e   f   g

A (old):     a   b   c   d   e   f   g
B:           a   b   c   d   e   f
C:           a   b   c   d   e
~~~

Suppose `a..e` are committed per protocol, while `f` and `g` appear in some logs yet never satisfied commit rules in this scenario.

### 7.1. Committed Entries Must Be Preserved Under Consensus Safety

A protocol like Raft ensures any valid new leader holds all committed entries under the protocol's safety assumptions on quorums, persistent state, and membership.

Thus when leader A loses authority, **committed** entries must never be arbitrarily dropped or overwritten by a valid new leader.

### 7.2. Uncommitted Entries May Survive or Disappear

Uncommitted entries `f` or `g` may:

- Be retained by the new leader and committed later per protocol.
- Be replaced by a new valid history.
- Sit on a follower without applying as committed state.
- Require rollback/cleanup in engines using different replica models.

**Uncommitted does not mean definitely deleted**, and "appended on the old primary" does not mean definitely kept.

### 7.3. Raft Has a Special Rule for Committing Entries from Older Terms

In Raft, a leader does not simply count how many replicas hold an entry from an **older term** and directly declare it committed under the rule for current-term entries. A leader commits a current-term entry via quorum, and earlier entries in the log are then committed indirectly via log matching/ordering.

That is why you cannot teach "whenever a majority of copies hold an entry, any entry is committed" without understanding terms.

### 7.4. Commit Index and Applied Index

A server may report:

~~~text
lastLogIndex = 120
commitIndex = 118
lastApplied = 117
~~~

Conceptually:

- Log holds entries through 120.
- Protocol recognizes commits through 118.
- State machine has applied through 117.

A read needing state as of 118 may have to wait for apply to catch up per contract. Never return entry 120 as committed merely because it sits on disk.

### 7.5. Never Trigger Side Effects From Uncommitted Entries

If an application sends an email or charges a card when a leader **only appended an uncommitted entry**, and that entry is later replaced, the external side effect still happened.

One safeguard is emitting side effects only from **committed state** or an outbox written atomically with the business transaction, paired with idempotent consumers.

---

## 8. Timeline A: Request Never Reached the Server

~~~text
T0 Client sends Reserve(R1).
T1 Network fails before server receives.
T2 Client times out.
T3 B is elected new leader.
~~~

If you had certain proof the server never received it, the request never ran. Yet from an ordinary timeout, the client **cannot tell where T1 happened**.

Therefore, in general designs, retry with the exact same:

~~~text
Idempotency-Key = hold-cart-9001
Reservation ID = res-9001
Payload hash = stable
~~~

If the request already executed on another path, idempotency detects it.

---

## 9. Timeline B: Old Leader Appended, Not Yet Committed

~~~text
T0 Client sends Reserve(R1) to leader A.
T1 A appends entry #71, insufficient quorum.
T2 A loses connectivity to B/C.
T3 B is elected in new term.
T4 Client times out.
~~~

At T4:

- Do not claim `COMMITTED` just because A had the entry.
- Do not assume entry #71 definitely vanished.
- B may lack #71 or hold a different log state.
- Retries must preserve the business ID and follow the new authority's protocol.

If entry #71 is later discarded, a valid retry establishes the request in the new history. If #71 was committed or retained and committed by the new leader, the retry recognizes the same intent and avoids duplicate allocation.

### 9.1. Log Entry ID Differs from Request ID

Log index and term identify position in the replication log. `requestId` identifies the **business intent**.

When retried after failover, the same request can land in a different entry/term if it had not committed previously. Never use `logIndex` as a client-chosen idempotency key.

---

## 10. Timeline C: Committed, Yet Response Was Lost

~~~mermaid
sequenceDiagram
    participant Client
    participant A as Leader A
    participant B as Follower B
    participant N as Leader B after failover

    Client->>A: Reserve R1 (idempotency key K)
    A->>B: Replicate transaction
    B-->>A: ACK according to protocol
    Note over A,B: Commit achieved
    A--xClient: Response lost
    Note over Client: Timeout, outcome UNKNOWN
    Note over A,N: A loses authority, B elected
    Client->>N: Retry Reserve R1 with key K
    N-->>Client: Return committed result for K
~~~

A sound idempotent system returns the result corresponding to the already-committed request—**never holding an extra seat**.

### 10.1. Persist Results Alongside the Business Effect

If a transaction creates a `reservation` yet the idempotency record is written **afterward** in a separate operation, a crash between steps leaves the inventory held while the idempotency ledger knows nothing about it.

Consider:

- Using a **stable reservation ID as the primary/unique key** with conditional insert.
- Writing the idempotency record in the same transaction as the business mutation.
- Running compensation/reconciliation workflows if the backend lacks multi-record transactions.

### 10.2. Payloads Must Never Change Under the Same ID

Retrying `K` first requesting 1 seat and then requesting 2 seats is a conflict. The server must compare payload hashes or key fields rather than silently applying a new payload under the same request ID.

### 10.3. Old Outcomes Can Be Business Errors

An idempotency store does not record only successes. If the first request suffered a deterministic **business rejection**, retrying with the same key can return that recorded outcome per API contract. Separate transient errors from persisted terminal outcomes.

---

## 11. Timeline D: Old Leader Still Running After New Leader Has Authority

~~~text
Term 10: A leader.
A is isolated from quorum yet process keeps running.

Term 11: B is elected leader by quorum.
B commits update x=20.

Old client still connects to A and sends update x=15.
~~~

If A accepts and returns "commit success" from local memory without quorum/authority, the application sees two conflicting histories.

### 11.1. Safeguards

A sound consensus-backed system must:

1. Prevent A from committing new entries when protocol rules fail.
2. Force A to step down to follower upon observing a newer term.
3. Reject writes carrying stale terms/epochs on replicas that know the newer term.
4. Protect reads from stale leaders when linearizability is required.
5. Refresh routing metadata and handle client retries.
6. Distinguish an open network connection from valid write authority.

### 11.2. Network Partitions Do Not Equal Process Death

Network failures are trickier than clean crashes: A can still read/write locally, keep heartbeating to a small subset, and discover lost authority slowly.

With lease-based distributed locks, network delays and long pauses can let an old worker wake up after lock expiry. Never rely on "the process will notice it lost authority" when external side effects need fencing.

### 11.3. Electing a New Leader Does Not Give Two Nodes Authority

In a majority consensus group with valid membership, election quorums intersect. A sound election protocol will never grant safe commit authority to both sides concurrently for the same scope under its theoretical assumptions.

Still, an application can create split-brain **outside the DB** if two workers both think they can send payments or run jobs and the external system performs no authority checks.

---

## 12. Retries Need Order: Do Not Blindly Resend on Every Error

A reliable retry policy checks:

- Is there a **stable request ID**?
- Is the business operation idempotent?
- Is the outcome already known?
- Does the driver/DBMS provide retryable writes or transaction tokens?
- Can the request ledger be read from an authoritative source?
- Could an external side effect have already occurred?
- Will retries route to the right new leader?
- Should the client back off while the cluster fails over?
- Are deadline and retry budget still sufficient?

### 12.1. Avoid Uncontrolled Retries

Wrong:

~~~java
while (true) {
    try {
        createNewReservationWithRandomId();
        break;
    } catch (Exception ex) {
        // Infinitely retries with a new ID.
    }
}
~~~

The first request may have committed. Every retry with a fresh ID can reserve more inventory.

### 12.2. Retrying the Same Intent

Conceptual flow:

~~~text
Client sends K.
  |
  +-- COMMITTED -> return response.
  |
  +-- REJECTED_BY_CONDITION -> return business conflict.
  |
  +-- UNKNOWN/TEMPORARY_UNAVAILABLE:
       |
       +-- discover current authority
       +-- query request outcome with strong enough semantics
       +-- if found, return persisted result
       +-- if not found and safe to retry, resend same K
       +-- if still uncertain, return PENDING/UNKNOWN for reconciliation
~~~

### 12.3. Retrying Timed-Out Writes Can Hit Duplicate Keys

If the first transaction created `Reservation(K)` and the response dropped, retrying `INSERT Reservation(K)` hits a duplicate key. The server should verify matching payload/user/tenant and return the existing result rather than generating another ID.

### 12.4. Backoff and Jitter

Failovers can trigger many clients to retry together, causing a **thundering herd** on the new leader.

Policies should use exponential backoff with jitter and an overall deadline—never retry continuously at full speed.

Example:

~~~text
Attempt 1: immediate
Attempt 2: random wait in [0, 100 ms]
Attempt 3: random wait in [0, 200 ms]
Attempt 4: random wait in [0, 400 ms]
...
Stop at request deadline/retry budget.
~~~

Numbers are illustrative; tune for your engine/driver and protect user SLOs.

---

## 13. Java: Modeling Uncertain Write States

A Java API design should allow an `UNKNOWN` outcome rather than collapsing every exception to `false`.

~~~java
public enum WriteOutcome {
    COMMITTED,
    REJECTED_BY_CONDITION,
    UNKNOWN
}

public record WriteReceipt(
    String requestId,
    WriteOutcome outcome,
    String resourceId,
    String reservationId,
    String message
) {}

public record ReserveCommand(
    String requestId,
    String tenantId,
    String resourceId,
    int quantity,
    String payloadHash
) {}
~~~

### 13.1. Repository Contract

~~~java
import java.time.Duration;
import java.util.Optional;

public interface ReservationRepository {

    // Only execute side effect for a unique requestId.
    // If request already exists with different payload -> conflict.
    WriteReceipt reserveAtomically(ReserveCommand command);

    // Read authoritative state by key,
    // with consistency appropriate after failover.
    Optional<WriteReceipt> findCommittedRequest(
        String tenantId,
        String requestId
    );

    // Leader/topology lookup managed by driver/DBMS.
    // Never guess nodes by fixed hostname.
}
~~~

This is a **design interface**, not an off-the-shelf Java library for every NoSQL database.

### 13.2. Bounded Service Retries

~~~java
import java.time.Duration;
import java.util.Optional;

public final class ReservationService {

    private final ReservationRepository repository;

    public ReservationService(ReservationRepository repository) {
        this.repository = repository;
    }

    public WriteReceipt reserve(ReserveCommand command) {
        if (command.requestId() == null
                || command.requestId().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid reservation command"
            );
        }

        // Pseudocode: needs deadline, backoff, driver-specific errors,
        // authentication, and telemetry in a real implementation.
        try {
            return repository.reserveAtomically(command);
        } catch (TransientOrUnknownCommitException failure) {

            Optional<WriteReceipt> known =
                repository.findCommittedRequest(
                    command.tenantId(),
                    command.requestId()
                );

            if (known.isPresent()) {
                return known.get();
            }

            // Not finding in a single read is not proof
            // the first request definitely failed to commit.
            return new WriteReceipt(
                command.requestId(),
                WriteOutcome.UNKNOWN,
                command.resourceId(),
                null,
                "Outcome needs safe retry/reconciliation"
            );
        }
    }
}
~~~

`TransientOrUnknownCommitException` is a **hypothetical exception class**; this snippet illustrates the pattern, is not standalone compilable code, and does not replace any driver's actual exception hierarchy.

### 13.3. Why Must `findCommittedRequest()` Read the Right Source?

If this method queries a stale search index, it can return empty even when the write committed. A proper implementation respects **read consistency, failover topology, and data versioning** for the request ledger.

### 13.4. Where Do Retries Actually Happen?

Drivers may auto-retry certain errors; applications may also retry. If both layers retry without a shared budget, actual requests multiply rapidly.

Clarify:

- Driver retries: error classes, counts, idempotency semantics.
- Application retries: deadlines, conflict handling, reconciliation.
- Gateway retries: are POSTs ever auto-replayed?
- Payment retries: is there a separate provider idempotency key?

---

## 14. CAS and Conditional Writes After Failover

Suppose a client wants to update a profile if `version` is currently 7:

~~~text
Expected version: 7
New value: displayName = "An Nguyễn"
~~~

A conditional operation:

~~~text
UPDATE profile
IF version == 7:
    displayName = "An Nguyễn"
    version = 8
ELSE:
    reject as conflict
~~~

### 14.1. Value of CAS

CAS **prevents overwriting based on stale state**. After failover, if version 8 already committed and a client retries with expected version 7, the condition fails.

### 14.2. A CAS Failure Might Mean Your Own Request Already Succeeded

If the client updated version `7→8` yet lost the ACK, retrying with expected version 7 fails with a conflict.

Do not automatically conclude another client wrote first. Check `requestId` or state contents:

~~~text
If request K already committed:
    return original success.

Else if version changed by another request:
    return conflict.

Else:
    consider safe retry.
~~~

### 14.3. Condition and Mutation Must Be Atomic

Reading `version=7` in Java and then writing `version=8` in two separate operations **is not CAS**. Use conditional updates, transactions, or equivalent DBMS primitives.

### 14.4. Versions Are Scoped

Incrementing a profile version establishes no order against an Order or an item on another partition. If a workflow needs CAS across multiple resources, define the transaction scope or coordinator protocol.

---

## 15. Idempotency Ledgers: Designing for Retries After Ownership Changes

A request ledger can store:

~~~json
{
  "tenantId": "tenant-7",
  "requestId": "hold-cart-9001",
  "requestHash": "sha256-of-normalized-payload",
  "resourceId": "seat-42-A01",
  "result": "HELD",
  "reservationId": "res-9001",
  "committedVersion": 52,
  "createdAt": "2026-11-14T08:00:00Z",
  "retainedUntil": "2026-12-14T08:00:00Z"
}
~~~

This is an **illustrative schema**, not a built-in DBMS configuration.

### 15.1. Invariants

- Within `(tenantId, requestId)`, at most one business decision commits.
- Retries with identical payloads return the recorded decision.
- Retries with the same ID and a different payload are rejected.
- Reservation and request ledger commit together or coordinate via a recoverable protocol.
- Duplicate `CONFIRM` callbacks never increment sold counts a second time.
- Terminal records are never purged before the retry/callback window closes.

### 15.2. Request State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> COMMITTED: Business transaction commits
    RECEIVED --> REJECTED: Deterministic condition fails
    RECEIVED --> UNKNOWN: Result cannot be established
    UNKNOWN --> COMMITTED: Reconcile finds commit
    UNKNOWN --> REJECTED: Authoritative proof of rejection
    UNKNOWN --> RETRYING: Safe retry with same requestId
    RETRYING --> COMMITTED: Commit or existing result
    RETRYING --> REJECTED: Business conflict
~~~

This diagram shows **application-observed states**; `UNKNOWN` need not be a physical state persisted in the DB. Never treat `RECEIVED` as a persisted transaction if the system has not durably written it yet.

### 15.3. Ledger TTL Deletion and Late-Retry Risk

If request records expire after 5 minutes while payment callbacks/retries can arrive a day later, the same request ID looks brand new.

Base retention on:

- Client/gateway/driver retry windows.
- Provider callback windows.
- Offline queues.
- Audit/reconciliation policies.
- Terminal operations must outlive active windows.

### 15.4. Unique Constraints and Tenant Permissions

Request IDs must be unique within the chosen **business scope**. Never allow one user to read or write results using another tenant's request ID; verify authentication and authorization independently.

---

## 16. MongoDB Replica Sets: Primary Election, Majority, and Rollback

MongoDB replica sets illustrate **primary–secondary replication**, failovers, and configurable write concerns.

### 16.1. A Primary Can Lose Authority

When a replica set loses an operational primary, elections select a new primary under replica-set rules. Client drivers discover the new topology and route operations accordingly.

During elections, writes may time out or encounter transient errors.

### 16.2. Write Concern `w:1`

A write ACKed on the primary before reaching enough replicas can be **rolled back** if the primary loses authority and the new primary's history lacks that write.

Logical flow:

~~~text
A primary accepts W1, ACK to client at w:1.
W1 has not reached B/C yet.
A is isolated.
B is elected new primary.
W1 may not exist in majority history.
~~~

You cannot promise "once ACKed, writes survive every failover" while ignoring write concern.

### 16.3. Write Concern `majority`

Configuring majority write concern protects acknowledged writes under MongoDB's majority rules and supported durability/topology assumptions.

~~~javascript
db.orders.insertOne(
  {
    _id: "order-9001",
    state: "CREATED"
  },
  {
    writeConcern: {
      w: "majority",
      j: true,
      wtimeout: 5000
    }
  }
);
~~~

Understand:

- `w: "majority"` enforces majority acknowledgment per MongoDB semantics.
- `j: true` governs journaling per server configuration/version.
- `wtimeout` indicates the ACK wait exceeded its timeout; it does not prove the write failed to apply.
- Read paths, transactions, and secondary indexes carry separate semantics.

### 16.4. Unknown Transaction Outcomes

A transaction may commit server-side while the client never receives the reply. MongoDB drivers provide error labels and retry semantics for transaction retries and **unknown commit results**.

Do not write:

~~~java
catch (TimeoutException e) {
    startNewTransactionWithNewOrderId();
}
~~~

as a default fallback.

Follow driver guidelines: retry commits when appropriately labeled, keep stable request IDs, separate retrying a transaction body from retrying a commit, and keep external side effects out of retried transaction callbacks.

### 16.5. Reads After Failover

Secondary reads can be stale; causal sessions and read/write concerns provide session guarantees within supported bounds.

A `find` from a secondary does not prove whether a write committed or rolled back. To verify an idempotency record, use a read path matching the business consistency contract.

### 16.6. Rollback Recovery

A returning former primary may have to roll back uncommitted local history to align with the new source. Earlier writes that were not majority-committed may disappear from authoritative state.

That is why weak ACKs must never promise completion of high-value transactions without matching durability/recovery policies.

---

## 17. Raft: Leader Completeness and In-Flight Operations

Raft relies on:

- **Terms:** logical tenures.
- **Elections:** selecting leaders via votes/quorums.
- **Log replication:** leader appends and ships entries to followers.
- **Commit index:** boundary of committed entries.
- **Leader completeness:** valid new leaders contain all committed entries under Raft safety.
- **State machine apply:** applying only committed entries in order.

### 17.1. Pre-Crash Log Example

~~~text
Term 7, leader A
Entry 81: create order-1   COMMITTED
Entry 82: reserve seat-1  COMMITTED
Entry 83: reserve seat-2  PENDING (not committed)
~~~

A disconnects right after appending entry 83.

Under Raft safety, the new leader preserves entries 81 and 82. Entry 83 may be kept and committed later or overwritten per protocol; you cannot infer the request's outcome solely because it reached A.

### 17.2. New Leaders Must Stabilize Commit Capability

Details such as the current-term commit rule, term/index matching, vote restrictions, and advancing `commitIndex` protect history.

**Quorum intersection is one part of the proof**, not the whole proof. Never cite `R+W>N` to skip log ordering and election safety.

### 17.3. ReadIndex and Stale Leaders

An old leader may not know it lost authority. Serving linearizable reads requires Raft implementations to confirm leadership/commit points per protocol, such as ReadIndex or conditional leases.

A `GET` from "the node that used to be leader" is not automatically strong during a partition.

### 17.4. Commit vs. Applied

If `commitIndex` reached 82 while the state machine applied only through 81, reads needing state as of 82 must wait for apply or use an equivalent consistent read mechanism.

### 17.5. Application-Level Exactly-Once Does Not Come From Raft Alone

Raft protects logs and state machines per protocol, yet a client retrying the same request with a new ID still appends **two valid business commands**.

You need request IDs + deduplication in the state machine or business transaction. Consensus **does not automatically understand "same user intent."**

---

## 18. Cassandra: Regular Writes and LWT Do Not Share Write-Authority Semantics

Cassandra typically uses a multi-coordinator/leaderless design for regular reads/writes. Clients can send requests through multiple coordinators, each communicating with a partition's replicas.

### 18.1. No Single Primary for Every Write

Losing a coordinator node does not force the cluster to **elect a new primary** for regular writes like MongoDB/Raft.

On retry, drivers can pick another coordinator; still evaluate:

- Consistency levels (`ONE`, `LOCAL_QUORUM`, `QUORUM`, etc.).
- Replication factor and topology.
- Timestamps / conflict resolution.
- Timeouts with **unknown write outcomes**.
- Hinted handoff / repairs or replica lag.
- Application idempotency.

### 18.2. Write Timeouts Can Still Partially Apply

Suppose a regular write goes to `RF=3` at `CL=QUORUM`, yet only one replica answers before timeout. The client gets no required ACK, yet one replica persisted the mutation.

Retries can send the same mutation multiple times. If it is an **idempotent value assignment**, impact is lower than external side effects, counters, or transactions.

Never conclude `CL timeout -> definitely no node wrote`.

### 18.3. Last-Write-Wins and Timestamps

Cassandra uses timestamp-based reconciliation for many data types/operations. Retrying the same logical mutation with a new timestamp changes conflict semantics under concurrent updates or clock skew.

Understand how your driver generates timestamps, idempotent statements, and conflict rules; never assume "identical SET commands" equal an exactly-once business transaction.

### 18.4. LWT for CAS

When you need "only one request wins" or "update only if version X," use **Lightweight Transactions (LWT)** within supported scope.

~~~sql
CREATE TABLE seat_by_id (
  seat_id text PRIMARY KEY,
  state text,
  reservation_id text,
  version bigint
);
~~~

~~~sql
UPDATE seat_by_id
SET state = 'HELD',
    reservation_id = 'res-9001',
    version = 8
WHERE seat_id = 'seat-42-A01'
IF state = 'FREE' AND version = 7;
~~~

Applications must inspect the **`[applied]`** result column rather than checking only transport success. If an LWT times out, handle the unknown outcome and retry/query per protocol.

### 18.5. Regular QUORUM Does Not Replace LWT

Two clients reading `FREE` and writing `HELD` at `QUORUM` can overwrite each other under conflict semantics without an atomic conditional check protecting the last seat.

For business write authority, distinguish **a coordinator accepting a write** from **a safely linearized conditional business operation**.

---

## 19. Redis Sentinel/Cluster: Failovers and Unreplicated Writes

Redis primary–replica setups often use asynchronous replication; Sentinel and Redis Cluster carry distinct failover/topology mechanics.

### 19.1. Primary ACK Does Not Guarantee Replica Receipt

~~~text
T1: Primary A SET order:9001 = CREATED.
T2: A ACKs client.
T3: A dies before write replicates to B.
T4: B is promoted to primary.
T5: order:9001 may not exist on B.
~~~

This demonstrates that **an atomic command on one primary** does not guarantee durability or visibility across failover.

### 19.2. WAIT Has Limits

Redis `WAIT` waits for a count of replicas to acknowledge receipt of prior writes per command semantics. However:

- Receiving a write does not mean fsynced.
- It does not replace a general consensus commit protocol for every key.
- It does not guarantee every future promoted replica holds that write.
- It does not make downstream side effects idempotent.
- It does not cure application-level split-brain windows.

### 19.3. Persistence Must Be Defined Explicitly

AOF/RDB settings, fsync policies, and deployment topology determine how much data can be lost on crash/failover.

Workloads using Redis as cache/ephemeral leases accept rebuilding state. Using Redis as **the authoritative source for high-value resource allocations** demands stricter failure-model review.

### 19.4. Fencing for Redis-Based Locks

A TTL lock can expire while a worker hits a stop-the-world pause. The waking worker can still emit side effects.

Holding a Redis lock key **does not force external systems to reject stale workers**. You need a monotonically ordered fencing token/generation issued by a trusted source and checked at the target if duplicate or regressive side effects are forbidden.

### 19.5. Cluster MOVED/ASK

Redis Cluster emits redirects when placement/slot ownership moves. Drivers must refresh topology and retry appropriately. Never hardcode node routes, and never mistake a redirect for proof that an earlier write failed.

---

## 20. DynamoDB: Conditions, Transactions, and Multi-Region Do Not Imply One Global Leader

DynamoDB is managed NoSQL; internal elections and replica placement are not controlled by the application like a self-managed Raft group.

### 20.1. Item-Level Write Path

`PutItem`/`UpdateItem` support conditional expressions. An item-level condition protects local invariants per API contract—for instance, transitioning `FREE -> HELD` only if the seat is still free.

~~~javascript
import { UpdateCommand } from "@aws-sdk/lib-dynamodb";

await documentClient.send(new UpdateCommand({
  TableName: "Seats",
  Key: { seatId: "seat-42-A01" },
  UpdateExpression:
    "SET #s = :held, reservationId = :rid",
  ConditionExpression:
    "#s = :free",
  ExpressionAttributeNames: {
    "#s": "state"
  },
  ExpressionAttributeValues: {
    ":held": "HELD",
    ":free": "FREE",
    ":rid": "res-9001"
  }
}));
~~~

This illustrates a conditional update on **one item**. If the item is missing or `state` is not `FREE`, the mutation does not apply as desired.

### 20.2. Multi-Item Transactions

When Seat updates and Reservation/Idempotency records must commit atomically together, consider `TransactWriteItems` within its supported limits and scope.

Note:

- Transaction client request tokens have specific semantics and expiration windows.
- Those tokens do not permanently replace a business request ledger.
- Retrying after timeouts must account for the transaction possibly having committed.
- Conditional failures can mean either conflicts or idempotent replays.
- Transactions do not cover external payment providers outside the DB.

### 20.3. Global Tables

Global table modes carry distinct replication and conflict semantics. Never assume "after failing over to region B, region A's conditions hold like a linearizable global transaction" without verifying the exact multi-region mode and contract in use.

### 20.4. Strong Base-Table Reads vs. GSIs

A strongly consistent base-table read has different semantics from an eventually consistent GSI query. When verifying a write's outcome, **a GSI read not seeing the record** does not prove the write failed to commit.

### 20.5. Summary

State guarantees in terms of **documented item/transaction/region API contracts**, rather than inventing an internal "leader" model DynamoDB does not expose.

---

## 21. Payments and Message Brokers: Failures Outside DB Transactions

Consider a checkout flow:

~~~text
1. Reserve inventory.
2. Charge payment.
3. Confirm order.
4. Publish OrderPaid.
5. Send email.
~~~

No standard database transaction spans the payment provider, broker, and email service.

### 21.1. Risk When a Leader Fails Over Mid-Flow

~~~text
A committed Inventory HELD.
A calls payment; provider charges successfully.
A crashes before updating Order PAID.
B becomes leader.
Client retries checkout.
~~~

If B sees Order is not yet `PAID` and calls charge again with a **new payment ID**, the customer gets charged twice.

### 21.2. Payment Idempotency

Use a stable provider idempotency key per logical payment intent (per provider contract) and persist mappings:

~~~text
businessPaymentId -> providerPaymentId
requestId -> orderId
orderId -> reservationId
~~~

When payment outcomes are unknown, query/reconcile with the provider before issuing a new charge. Account for provider idempotency retention windows and pending/refund/void states.

### 21.3. Transactional Outbox

Pattern:

~~~text
DB transaction:
  UPDATE order state to PAID
  INSERT outbox event OrderPaid(eventId=E1)
COMMIT
~~~

A worker reads the committed outbox and publishes. If it crashes after publishing before marking sent, the event can publish again. Consumers must be idempotent by `eventId`.

### 21.4. Inbox / Deduplication

Consumers can record:

~~~text
ProcessedEvent(eventId, handlerName)
~~~

inside the same transaction as the target DB side effect when possible. That prevents broker redeliveries from applying duplicate DB mutations.

If a consumer calls an external API, that API's idempotency or reconciliation is still required; **at-least-once delivery + idempotent handlers** do not make external systems atomic with your DB.

### 21.5. Sagas and Compensation

When inventory is held yet payment fails, release the reservation via the state machine. If payment captured yet the hold expired, workflows must refund/void or conditionally re-allocate per policy.

Compensation **is not instantaneous atomic rollback**. States like `COMPENSATING`, retries, and dead-letter queues for investigation are normal.

---

## 22. Business Invariants to Protect Across Leader Changes

Consensus protocols preserve log order, while the application must state its invariants explicitly.

Numbered-seat ticketing example:

\[
\forall seat,\quad
\#\{\text{confirmed allocations for seat}\}\le1.
\]

Quota example:

\[
available+held+confirmed=capacity
\]

and:

\[
available\ge0,\quad held\ge0,\quad confirmed\ge0.
\]

### 22.1. A Single Leader Alone Is Not Enough

If leader A executes:

~~~text
Read available=1.
Create Reservation A.
Read available=1 from stale cache.
Create Reservation B.
~~~

even a single leader breaks business invariants if read-check-write is not atomic.

### 22.2. Confirm and Expire Can Race

A hold has a deadline. Payment callbacks and expiry workers run concurrently:

~~~text
Worker A: HELD -> CONFIRMED
Worker B: HELD -> EXPIRED
~~~

Use **conditional state transitions** atomically paired with counter updates:

~~~text
CONFIRM if state=HELD and deadline valid
EXPIRE  if state=HELD and deadline elapsed
~~~

Only one transition wins regardless of owner/leader changes mid-flight.

### 22.3. Retries Must Never Double-Allocate

After failover, if a client retries create-hold with the same business request ID:

- If the old hold committed: return the existing hold.
- If the old hold does not exist and protocol allows retry: safely create a hold for the same intent.
- If outcome is indeterminate: keep `UNKNOWN`/`PENDING` and reconcile—never confirm two holds.

### 22.4. Client Timestamps Do Not Replace Fencing/Transactions

Clients may send skewed clocks or deliberately supply newer timestamps to overwrite state. Never use `clientTime > previousTime` as the sole condition for allocation or new leadership.

---

## 23. Session Continuity After Failover

A user receives confirmation of a profile update, then a read routes to another replica:

~~~text
Write profile v12 ACK.
Failover.
Read profile -> v11.
~~~

If the contract promises **read-your-writes** or **linearizable reads** in that scope, post-failover reads must not silently regress to v11.

### 23.1. RYW Differs from Durability

If weak ACKs permit write rollbacks, session tokens alone cannot "preserve" lost data. Durability/commit policies and session consistency are two distinct requirements.

### 23.2. Monotonic Reads

A session observing v12 and later reading v11 exhibits time regression. Preserve session watermarks/context or use read paths meeting the guarantee.

### 23.3. Stale Caches/Search

The authoritative DB may hold v12 while caches or search indexes still hold v11. Applications must fall back, wait, invalidate, or display sync status per business contract.

### 23.4. Replica Catch-Up and Read Barriers

After a new node is elected, strong-consistency reads may require the leader to verify current authority and ensure its state machine applied up to the commit point. Never treat a stale read from a recovering node as proof a write never existed.

---

## 24. Recovery After Failover: Handling `UNKNOWN` Requests

A reconciliation job can track requests needing verification:

~~~json
{
  "requestId": "hold-cart-9001",
  "tenantId": "tenant-7",
  "expectedOperation": "RESERVE",
  "resourceId": "seat-42-A01",
  "observedOutcome": "UNKNOWN",
  "lastAttemptAt": "2026-11-14T08:00:00Z",
  "attemptCount": 2
}
~~~

### 24.1. Conceptual Workflow

~~~text
For each unresolved request:
  1. Identify authoritative store/topology.
  2. Read idempotency ledger and consistent business object.
  3. If result committed -> update outcome COMMITTED.
  4. If confirmed business rejection -> REJECTED.
  5. If pending side effect -> inspect provider/broker.
  6. If safe to retry -> retry with same ID.
  7. If indeterminate -> keep UNKNOWN,
     alert and escalate for supervised handling.
~~~

### 24.2. Prevent Parallel Processing of the Same `UNKNOWN`

Two reconciliation workers processing the same request can trigger duplicate side effects. Use conditional claims/leases or transactional/idempotent handlers.

If a worker claims via TTL and pauses, a new worker can pick up the job; when the old worker resumes, target-side fencing or idempotency remains necessary.

### 24.3. Pending Must Not Drag On Forever

Define SLOs and policies for unresolved requests:

- After X minutes: alert.
- After Y hours: escalate.
- If payment captured yet reservation unconfirmed: prioritize reconciliation.
- Until an authoritative outcome is established: never tell customers "completed."
- If compensated: record terminal reason and audit trail.

Thresholds must match the business domain—no universal number fits every service.

### 24.4. Reconciliation Needs Auditing

Record:

~~~text
request ID
resource ID
old/new state
decision evidence
leader/epoch if relevant
payment reference
retry count
trace ID
human/system actor
~~~

Avoid logging unnecessary sensitive PII; a request ID is not authorization to expose customer data.

---

## 25. Lease-Based Write Authority: Clock Pitfalls

A system may use **leases** alongside or instead of pure elections/quorums to time-bound owner authority.

~~~text
Owner A holds lease until time L.
A pauses for 20 seconds.
Lease expires.
Owner B receives new lease.
A wakes up and continues operating.
~~~

### 25.1. Leases Hold Only Under Explicit Timing Assumptions

Lease-based protocols rely on monotonic clocks, clock-skew bounds, delay bounds, and renewal rules. If assumptions fail, an old owner can think its lease is still valid.

Never compare timestamps from two unsynchronized machines to claim safety.

### 25.2. Revoking Authority in the Control Plane Does Not Block the Data Plane

The control plane grants a new lease to B. Yet if the target datastore does not check owner generations, A can still send commands.

That is why **fencing must live at the authoritative data-mutation boundary**, or every data-plane operation must pass through a protocol that rejects stale owners.

### 25.3. Never Issue New Grants Too Early

If the service grants authority to B before proving A can no longer commit, split-brain occurs. Lease expiration must fit inside the full safety proof rather than replacing majorities/elections when needed.

### 25.4. Locks vs. Business Idempotency

Even when only one worker holds a lock at a time, the same request can re-run after a crash between side effect and ACK. Thus locks never replace idempotency and outcome ledgers.

---

## 26. Membership Changes Concurrent With Failover

Initial cluster:

~~~text
Configuration C1: voters {A, B, C}
A is leader.
~~~

Transitioning to:

~~~text
Configuration C2: voters {C, D, E}
~~~

An election quorum of C1 may fail to intersect a quorum of C2 if configurations change arbitrarily.

### 26.1. Reconfiguration Needs a Protocol

Consensus systems use joint consensus or other safe reconfiguration mechanisms so commit/election quorums across configurations never lose committed history.

Never improvise:

~~~text
Step 1: edit voter list in config file.
Step 2: restart all nodes.
Step 3: assume new leader has all writes.
~~~

without understanding the protocol.

### 26.2. New Nodes Must Hold Required Data

A newly joined follower may not have caught up on logs. Never let it become leader unless election rules protect leader completeness.

### 26.3. Rebalancing Concurrent With Failover

A shard migrating owners/placement while simultaneously losing its leader creates competing events:

- How far did the migration snapshot get?
- Did delta replay catch up?
- Which routing epoch is authoritative?
- May the old owner still accept new writes?
- Which voter set decides commits?
- Do in-flight requests belong to the old or new path?

Rely on engine metadata/consensus rather than simply pointing a shard hostname elsewhere.

### 26.4. Never Clean Up Old Copies Without Safety Evidence

Data copied to a new node that has not yet been committed/verified per migration protocol is no reason to delete the source copy.

---

## 27. Availability During the Failover Window

An idealized timeline:

~~~text
T0 Primary operates normally.
T1 Primary lost.
T2 Failure detected.
T3 Election/quorum.
T4 New leader established.
T5 Drivers refresh routing.
T6 Clients retry operations.
T7 Background catch-up/reconciliation.
~~~

### 27.1. There Is No Single "Failover Duration"

Users may experience:

- Write unavailability.
- Read staleness.
- Transaction timeouts.
- Retry spikes.
- Rising p99 latency.
- Background replica lag.
- Pending business requests.

T6 can happen before T7 completes. **Resuming writes** does not mean **every replica has caught up**.

### 27.2. Write Authority Must Be Clear in Every Phase

| Phase | Who may commit writes? | What should clients see? |
|---|---|---|
| Old leader holds quorum, pre-failure | Valid leader per protocol | Normal ACK |
| Quorum split / no valid leader yet | Possibly neither side | Retryable unavailable/timeout |
| New leader elected and eligible | New leader within group scope | Route/retry with old ID |
| Old replica returns | Follower/catch-up per protocol | Must not self-claim write authority |
| Reconciliation | Idempotent service resolving unknowns | Status / `PENDING` / `COMMITTED` |

### 27.3. CAP and Tradeoffs

When a network partition prevents nodes from coordinating to maintain strong single-owner semantics, one side must reject writes. That tradeoff preserves consistency—never "fix" it by letting both sides confirm the last resource.

### 27.4. Storing Offline Requests

An API may return `202 Accepted` and queue intents on an isolated side, provided it makes clear:

- The request **is not authoritatively committed yet**.
- Never present it as an allocated seat.
- The queue has its own durability/retention bounds.
- Replay must use idempotency keys and conditional business operations.
- If inventory sells out, the request can still be rejected later.

Never disguise `202 Accepted` as a `CONFIRMED` promise.

---

## 28. Observability: Measuring Write Authority and In-Flight Operations

| Group | Metrics/logs | Purpose |
|---|---|---|
| Election | Leader changes, term/epoch transitions | Detect failovers |
| Quorum | Quorum unavailable, election timeouts | Spot inability to commit |
| Routing | Not-primary / stale-owner redirects | Clients holding stale routes |
| Write | Attempted, committed, rejected, unknown | Separate outcomes |
| Log | Last log index, commit index, applied index | Track log gaps |
| Replication | Lag in bytes/seconds per replica | Track replica catch-up |
| Safety | Conflicting leaders / epoch violations | Critical alerts |
| Fencing | Rejected stale-token counts | Stale workers still active |
| API | 5xx, deadline exceeded, p95/p99 | User impact |
| Retry | Retries per request ID, retry storms | Load amplification risk |
| Idempotency | Duplicate requests (matching/mismatched payload) | Protect business effects |
| Reconciliation | `UNKNOWN` age/count, pending payments | Unresolved decisions |
| Durability | Rollback incidents, journal/fsync lag | ACK policy and lost writes |
| External | Duplicate charges, provider unknowns, outbox lag | Side effects outside DB |
| Consistency | RYW violations, stale index/cache rate | Post-failover UX |
| Audit | Double-confirmed seats, inventory invariants | Business correctness |

### 28.1. Alert by Severity

- **Critical:** two owners committing conflicting writes; double-confirmed seat; committed entry missing per contract; external stale worker overwrite.
- **High:** rising `UNKNOWN` or paid-but-unconfirmed counts; replicas failing to catch up; idempotency mismatches.
- **Medium:** repeated elections; retry storms; rising routing redirects; stale caches.
- **Info:** leader changed, replica joined/left, reconciliation completed.

### 28.2. Monitor Before, During, and After Incidents

A dashboard checking only "primary healthy" turns green the moment a new leader is elected, even while `UNKNOWN` requests from earlier still await reconciliation.

### 28.3. Audit Across Services by Request ID

Link traces across:

~~~text
HTTP request K
DB transaction T
Reservation R
Outbox event E
Payment provider charge P
Notification N
~~~

When investigating duplicate side effects, these IDs matter far more than timestamps alone.

---

## 29. Application-Level Failover Runbook

### Step 1 — Identify Incident Scope

- Which cluster, group, or partition lost its leader?
- Which read paths are still serving?
- Which APIs require strong authority?
- Is a membership change or migration running?

### Step 2 — Determine Current Authority

Rely on official driver/DBMS/control-plane status and quorum/term/epoch state—**never merely whether a node's TCP port is open**.

### Step 3 — Stop Promises Lacking Commit Evidence

Without sufficient authority, reject or return `PENDING`/`UNKNOWN` appropriately. Never return `CONFIRMED` solely because the request reached the old primary.

### Step 4 — Preserve Stable IDs

Every retry must keep the same request ID, reservation/order ID, and payment idempotency key per policy.

### Step 5 — Curb Retry Storms

Enforce deadlines, backoff, jitter, and retry budgets; watch load on the new leader. Never let gateways blindly replay POSTs unless operations are idempotent.

### Step 6 — Check Authoritative History

Use matching consistency policies to verify commit points, logs, or transaction ledgers in the DBMS. Never treat stale GSIs/search/caches as proof no write occurred.

### Step 7 — Resolve `UNKNOWN`

- Committed business object exists? Return result and finalize request ledger.
- Confirmed condition failure? Return business conflict.
- External side effect exists? Reconcile with provider before retrying.
- Indeterminate? Keep case open, alert, and never multiply side effects.

### Step 8 — Reconcile Old Workers

Check leases, fencing, and epochs. Ensure old workers cannot keep writing after losing authority.

### Step 9 — Monitor Recovery

Track replica lag, retry rates, commit latency, p99, outbox backlogs, idempotency duplicates, and business invariants.

### Step 10 — Write Postmortem

Record timelines, impact scope, `UNKNOWN` counts, evidence sources, reconciled requests, idempotency failures, and which data guarantees held or broke.

**Never hand-edit commit logs, delete replica files, or force-promote nodes outside protocol without official recovery guidance and accountable sign-off.**

---

## 30. Failure Testing: Inspect Histories, Not Just Final State

A concurrency/failover test must record:

~~~text
request ID
client ID
operation type/key
invocation timestamp
response timestamp
outcome
term/epoch
leader/coordinator
replica commit point
business object version
external side-effect ID
~~~

### 30.1. Test 1 — Commit Followed by Lost Response

1. Send request K.
2. Let transaction commit per protocol.
3. Drop response to client.
4. Client retries K after failover.
5. Verify only one reservation was created.
6. Verify client receives the persisted result of K.

### 30.2. Test 2 — Append Without Commit

1. Send command to old leader.
2. Delay replication long enough that the command does not commit.
3. Fail over to new leader.
4. Retry same K.
5. Determine whether the old entry survived or vanished in the new history.
6. Ensure at most one terminal business decision executed.

### 30.3. Test 3 — Old Leader Still Alive

1. Isolate old leader from quorum.
2. Elect new leader on the majority side.
3. Keep sending writes and strong reads to the old leader.
4. Verify it never confirms invalid commits/reads per contract.
5. Verify stale workers/external sinks reject old fencing tokens.

### 30.4. Test 4 — Duplicate Payment Callbacks

1. Provider executes charge P.
2. App crashes before marking Order `PAID`.
3. Provider sends callback P twice.
4. Client retries checkout K.
5. Verify only one charge/confirmation per provider+business contract.
6. If hold expired, verify refund/compensation.

### 30.5. Test 5 — Application-Level Lost Updates

Even with a single valid DB leader, fire 100 concurrent requests for the last seat. Verify **atomic conditional business operations** prevent overselling.

### 30.6. Test 6 — Failover With Multi-Region / Resharding

1. Shift placement/membership in staging.
2. Send writes with explicit terms/epochs.
3. Trigger controlled failover simultaneously.
4. Verify committed entries retained, stale owners rejected, and routes refreshed.
5. Verify zero duplicate side effects.

Never intentionally inject network partitions, crashes, or data loss in production outside approved procedures.

---

## 31. Exercise 1: Classifying Write States

Given three replicas A/B/C and `W=majority` in a leader-consensus system.

History:

~~~text
R1: leader receives request, not yet appended.
R2: leader appends locally, not yet replicated.
R3: entry committed per protocol, client not yet ACKed.
R4: client received majority ACK.
R5: primary received weak ACK before replication, then failed over.
~~~

Classify:

| Request | Can application treat as COMMITTED? | Can it be UNKNOWN to client? | Risk of loss across failover? |
|---|---|---|---|
| R1 | ? | ? | ? |
| R2 | ? | ? | ? |
| R3 | ? | ? | ? |
| R4 | ? | ? | ? |
| R5 | ? | ? | ? |

**Hint:** separate *true database state* from *what the client has proof of*. R3 already committed yet the client does not know. R5 depends on ACK policy and failure model—not "every ACK is durable."

## 32. Exercise 2: Identifying a Stale Leader

Suppose:

~~~text
Term 17: A leader.
Network splits A | B,C.
Term 18: B elected by B,C.
A still receives requests from old client.
~~~

Answer:

1. Is A's process still running?
2. May A ACK a new write as authoritatively committed without quorum?
3. Why do increasing terms and majority elections protect history?
4. If A holds newer uncommitted local state than B, may A serve linearizable reads?
5. If A emits side effects to a service outside the DB, what stops it?
6. How should drivers handle redirects/retries?
7. If neither side has a valid quorum, should both sides accept `CONFIRMED`?

## 33. Exercise 3: Lost ACK Timeline

A client sends request K:

~~~text
T0: Reserve K.
T1: Seat marked HELD and request ledger commits.
T2: Leader sends 200 OK.
T3: Response lost.
T4: New leader elected.
T5: Client retries K.
~~~

1. What is the true outcome of K at T1?
2. Why is the client timeout not proof of rollback?
3. How does the new leader return the prior reservation?
4. If K retries with a different quantity, how should it be handled?
5. If a GSI lacks the record while the base table committed, may a new record be created?
6. How should the idempotency ledger be stored in the same transaction as Seat/Reservation?
7. If TTL purges the ledger too early, what can late retries cause?

## 34. Exercise 4: Uncommitted Log Entries

Log at an instant:

~~~text
Index:    1  2  3  4  5  6
A:        a  b  c  d  e  f
B:        a  b  c  d  e
C:        a  b  c  d
Committed through index 4.
~~~

A loses authority and B becomes leader under a qualifying protocol.

Questions:

1. How must entries `a–d` be protected?
2. Are entries `e` and `f` guaranteed to be deleted?
3. Why is "entry exists on two nodes" not the definition of commit for all Raft terms?
4. If the client was told `f` succeeded before commit, what mistake did the app make?
5. If an earlier read observed `f` and a later read observed `d`, what linearizability violation arises?
6. Should emails ever be sent based on uncommitted entry `f`?

## 35. Exercise 5: MongoDB Write Concern

A system has:

~~~text
3-node replica set.
Primary A.
Initial write concern w:1.
Client receives ACK.
A loses connectivity to majority before other replicas receive write.
B is elected primary.
~~~

Answer:

1. Can the old write be rolled back?
2. If changed to `w: "majority"`, which property improves?
3. What does `j: true` govern?
4. If `wtimeout` occurs, can you conclude the write did not apply?
5. Do causal sessions replace majority durability?
6. Are secondary reads after failover suitable for verifying business outcomes?
7. How should transaction commit retries follow driver semantics?

## 36. Exercise 6: How Do Cassandra and Redis Differ From Raft?

Compare:

| Scenario | Cassandra regular write | Redis primary/replica | Raft leader group |
|---|---|---|---|
| Mandatory single primary for every write? | ? | ? | ? |
| Does failover elect a leader in the same sense? | ? | ? | ? |
| Can a write timeout still partially apply? | ? | ? | ? |
| Are CAS/conditional tools available? | ? | ? | ? |
| Can weak ACKs be lost on failures? | ? | ? | ? |
| Is business idempotency needed on retry? | ? | ? | ? |
| Does one atomic command cover payments? | ? | ? | ? |

**Hint:** do not force every system into a term-leader model. Use each product's actual API and consistency semantics.

## 37. Exercise 7: Designing Checkout Against Double-Charging

Context:

~~~text
Inventory authoritative DB
Order DB
External payment provider
Message broker
Email service
Client may retry the same checkout
Failover may occur at any step
~~~

Design:

1. Stable `checkoutRequestId`, `orderId`, `reservationId`.
2. Stable provider idempotency key.
3. Reservation conditional update.
4. Request ledger/transaction boundary.
5. Outbox event `OrderPaid` and idempotent consumer.
6. Reconciliation when payment response is unknown.
7. State machine `HELD -> CONFIRMED/EXPIRED/CANCELLED`.
8. Refund/void policy if payment succeeds after expiry.
9. Fencing if worker leases can expire.
10. Metrics `doubleCharge`, `unknownPayments`, `outboxLag`, `duplicateRequest`.

Diagram timelines for at least three crashes: before commit, after commit before ACK, and after provider charge before updating Order.

## 38. Exercise 8: Writing a Failover Runbook

A staging system has:

~~~text
A old leader
B new leader
100 requests timed out
12 payment callbacks pending
15 outbox events unpublished
One replica lagging 30 seconds
One background worker lost its lease
~~~

Tasks:

- Classify which requests need reconciliation.
- Choose authoritative status sources.
- Block the stale worker.
- Throttle retries.
- Verify no double-allocations or double-charges occurred.
- Handle outbox events that may publish twice.
- Select metrics and incident exit criteria.
- Write an evidence-backed timeline and postmortem.

Never operate on production using experimental runbooks without formal approval.

---

## 39. Common Misconceptions

| Misconception | Consequence | Correct understanding |
|---|---|---|
| "Old primary's port is open so it can still write." | Split-brain | Write authority comes from protocol/epochs/quorums |
| "Once a new leader exists, old leader stops instantly." | Stale owner sends side effects | Terms/leases + target-side fencing |
| "Local append means committed." | ACKed writes get replaced | Wait for true commit rules |
| "Two replicas having an entry suffices in any Raft term." | Wrong commit safety inference | Understand current-term commit rule |
| "Client timeout means request never ran." | Retries create duplicates | `UNKNOWN` outcome + idempotency |
| "Every ACK survives failover." | Promised writes disappear | Pick durability/write concern per contract |
| "Majority ACK means every replica already has the data." | Stale replica reads | Separate read consistency and lag |
| "Commit done means GSI/search sees it." | Missing newly created records | Fall back to authoritative source |
| "Stale 404 proves write failed." | Duplicate object creation | Verify via consistent source |
| "Retrying with a new ID is safe." | Duplicate reservations/payments | Stable request IDs |
| "CAS retry conflict means another user changed data." | Misreporting own request's outcome | Check request ledger |
| "Distributed lock TTL stops old workers." | Stale workers keep writing | Target-side fencing tokens |
| "Fencing replaces idempotency." | Same owner processes duplicates | Need both authority and dedup |
| "One leader prevents all overselling." | Read-then-write races | Atomic conditional business invariants |
| "Raft provides exactly-once for all business ops." | Duplicate commands with same intent | Deduplicate by client request ID |
| "Cassandra QUORUM is Raft leader failover." | Wrong system model | Understand coordinators/CL/LWT |
| "Redis WAIT equals cluster-wide transaction quorum." | Misjudging durability | Understand replication/persistence semantics |
| "DynamoDB GSI is a strong verification path." | Stale reads after writes | Use base-table reads / transaction status |
| "Payments participate in DB transactions." | Double-charges on crash | Provider idempotency + reconciliation |
| "Outbox publishes strictly once." | Duplicate consumer side effects | At-least-once + idempotent consumers |
| "Error retries only slow things down." | Thundering herd | Backoff / jitter / deadlines |
| "Fail back to A as soon as A is alive." | Losing newer history | A must catch up and validly earn authority |
| "Leader healthy means incident over." | `UNKNOWN` requests still linger | Reconcile and verify business invariants |
| "Terms are client timestamps." | Wrong authority ordering | Protocol logical generations |
| "Every NoSQL system elects a primary." | Broken Cassandra/multi-leader designs | Study each product's write-authority model |

---

## 40. Pre-Production Failover Checklist

1. **Scope:** does leadership/ownership cover a key, shard, group, or region?
2. **Authority:** who holds write authority after election/cutover, and who can revoke it?
3. **Quorum/membership:** how are voter sets and reconfigurations protected?
4. **Term/epoch:** how are stale messages detected?
5. **Fencing:** do external side effects reject old owners?
6. **Commit rules:** where do received, appended, replicated, committed, applied, and ACK differ?
7. **Durability:** do ACKs require memory, journals, fsync, majority, or other conditions?
8. **Unknown outcomes:** how are timeouts recorded and reconciled?
9. **Idempotency:** stable request keys, uniqueness scope, payload hashes, and retention?
10. **CAS/transactions:** do business invariants sit inside the right atomic boundary?
11. **Retries:** how do drivers, gateways, and applications share a retry budget?
12. **Strong reads:** which source verifies outcomes after failover?
13. **Transaction retries:** do callbacks trigger external side effects outside the DB?
14. **External systems:** do payments, brokers, and emails have idempotency and reconciliation?
15. **Outbox/inbox:** are duplicate publishes safe?
16. **Session consistency:** is read-your-writes preserved across regions, caches, and replicas?
17. **Workload:** can the new leader absorb a retry storm?
18. **Observability:** elections, terms, unknown requests, log lag, and business invariants?
19. **Recovery:** does an old primary rejoin as follower and catch up per protocol?
20. **Testing:** staging fault injection for commit-before-ACK, stale leaders, and network partitions?
21. **Runbook:** who may force failover, what data-loss risks exist, and what approvals are required?
22. **Post-incident:** how many requests were reconciled, and were any side effects duplicated or lost?

Checklists are design aids; **a guarantee holds only within the scope and failure model actually supported by the DBMS or protocol**.

---

## 41. Summary

**Write authority after failover and in-flight operations** are two sides of one coin: a distributed system must establish both **who holds authority to decide writes** and **which commands actually belong to the recognized history** whenever nodes, networks, or leaders change.

Core principles:

1. **A living node does not equate to write authority.** Leaders/owners must be decided by terms/epochs, quorums, membership, or an appropriate authority protocol.
2. **Old leaders must be invalidated in the data plane**, not just removed from routing metadata; external side effects need fencing against stale workers.
3. **Received, appended, replicated, committed, applied, and ACK are distinct milestones.** Never promise success based on a milestone weaker than the commit contract.
4. **Uncommitted writes may be replaced or retained** depending on protocol; clients cannot deduce outcomes from timeouts alone.
5. **Committed writes may still be unknown to clients.** Retries require stable request IDs, deduplication, and authoritative outcome verification.
6. **Quorums/consensus do not make multi-step business operations idempotent or atomic automatically.** You need CAS/transactions, state machines, and request ledgers.
7. **Write concerns/durability govern what survives failover** within the failure model; read concerns/session consistency govern what users observe.
8. **Never force every NoSQL database into a single-leader mold.** MongoDB replica sets, Cassandra regular writes/LWT, Redis primary replication, and managed DynamoDB have distinct semantics.
9. **Payments, brokers, and emails sit outside DB transactions.** Use outboxes, provider idempotency, reconciliation, and compensation.
10. **An incident is not over when the new leader looks healthy.** Resolve `UNKNOWN` requests, replica lag, duplicate side effects, and all business invariants.

**Rule to remember: "After a failover, don't ask only 'which node is accepting writes?'. Ask 'who is allowed to commit, which writes actually committed, which requests have unknown outcomes, and what stops old owners or retries from creating extra side effects?'"**
