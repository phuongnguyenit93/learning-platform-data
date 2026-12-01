# Reading a Product's Protocol Contract Before Designing Locks or Coordination

A distributed system often has to answer deceptively simple questions: **Who has the authority to process this order? Can we guarantee two workers never run the same task at the same time? Does an update really happen only once? If the node holding a lock loses network connectivity, can another worker take over?** Many engineering teams start by picking a command such as `SET NX`, a compare-and-set (CAS), a TTL, or a lease creation API, and then build business workflows around it.

That approach easily goes wrong if you have not read the **product/protocol contract**: what the vendor **actually promises**, within **what scope**, and under **which version, configuration, topology, and failure conditions**. An operation that is atomic on a single key does not automatically make a multi-system workflow atomic. A lock with a TTL does not automatically stop an old worker from sending writes after its lease expires. A response timeout does not prove a write failed to commit; an acknowledgment from a replica does not by itself prove data is globally linearizable.

In the **Consensus and Write Authority** chapter of Database No SQL, this lesson shows how to **read, translate, and verify formal guarantees** before choosing a locking or coordination technique. We will use a scenario where two workers contend to process an invoice, then analyze CAS, leader election, leases, fencing, idempotency, retries, durability, failover, and product examples.

> **Core principle:** Never design a business invariant on top of a guarantee that the product's API, driver, and topology **never promised**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the **operation, data scope, fault model, and configuration** that must be examined when reading the technical documentation of a NoSQL or coordination service.
2. Distinguish the semantics of **atomicity, linearizability, serializability, durability, availability, lease, TTL, fencing, lock ownership, and fairness**.
3. Translate documentation statements into a structured **assumption → guarantee → limitation → applicability conditions → verification test** table.
4. Spot weaknesses in distributed locks under **GC pauses, partitions, timeouts, lease expiry, failover, and stale holders**.
5. Know when **conditional write/CAS** is a better fit than a distributed lock.
6. Explain why **fencing tokens must be enforced by the destination resource**, not merely issued by the lock.
7. Design **idempotency keys, deduplication, and reconciliation** for operations with unknown commit outcomes.
8. Compare the contracts of **Redis, MongoDB, DynamoDB, Cassandra, etcd, and ZooKeeper** in a principled way, avoiding unsubstantiated assumptions.
9. Know **where to look in official docs**, which claims must be verified per version, and what type of test matches each claim.
10. Create a design review checklist to select locking/coordination primitives based on **the invariant to protect**, rather than an API syntax that looks convenient.

## 2. Running Scenario: Two Workers Processing the Same Invoice

Suppose a system generates monthly invoices for tenants. The `generateInvoice(tenantId, period)` job must never produce two final invoices for the same period and must never let an old process overwrite a newer result.

Initially, the system uses a timed lock:

~~~text
Lock key: invoice-lock:tenant-a:2026-11
Lease duration: 30 seconds

Worker A -> acquire lock -> SUCCESS
Worker A -> compute invoice
Worker A -> write result and release lock
~~~

In a simple environment, the logic seems fine. Consider a different schedule:

| Hypothetical time | Worker A | Worker B | Lock / data source |
| --- | --- | --- | --- |
| 12:00:00 | Acquires lock, 30 s lease | — | Holder A |
| 12:00:05 | Reads data, starts computing | — | Holder A |
| 12:00:08 | Paused by GC pause / VM suspend | — | Holder A |
| 12:00:30 | Still paused | — | Lease A expires |
| 12:00:31 | — | Acquires lock successfully | Holder B |
| 12:00:34 | — | Writes new invoice version | Result B |
| 12:00:40 | Resumes, thinks it still holds the lock | — | A sends stale write |
| 12:00:41 | Write can overwrite B's result if storage does not check | — | **Invariant violated** |

The hard part is not whether the *acquire* command is atomic. Even if **only one lease is valid at any point in time**, Worker A can still hold an **old write intent** and send it to the destination resource **after losing authority**.

### 2.1. Questions to Ask Before Coding

- According to the docs, **whose clock** governs the lock's expiration?
- Is acquire **atomic**, and for **one key or multiple keys**?
- Can the lock be lost during **node failover**?
- Does lease expiry stop an old process from calling another API?
- When renewal fails, does the worker know for certain it has **lost authority**?
- Is a **monotonically increasing fencing token** issued in ownership order?
- Does the **database storing invoices** reject writes carrying an older token?
- If the write commits but the response is lost, can a retry create a second invoice?
- Does the business actually require a **single executing worker**, or only **one validly committed result**?

The last question matters greatly: sometimes a **conditional insert with a unique key** is enough to protect the outcome, while a distributed lock only adds components and failure modes.

## 3. What Specifically Is a “Protocol Contract”?

In this lesson, a **protocol contract** is the set of guarantees and conditions defined across:

1. **Official API documentation:** Which methods, inputs/outputs, errors, and preconditions apply?
2. **Consistency model:** Are operations linearizable, eventual, causal, snapshot, or only locally guaranteed?
3. **Atomicity scope:** One key, one document, one partition, one transaction, or multi-region?
4. **Replication/commit/durability:** Where does an ACK mean data is written, with what quorum, and under what failover conditions?
5. **Lease/lock semantics:** Acquire, renew, expire, release, session expiry, ordering, and write authority.
6. **Client/driver contract:** Automatic retries, timeouts, idempotency, redirects, failover behavior, error classification.
7. **Topology and configuration:** Single instance, replica set, cluster, single-region or multi-region; read/write concern or consistency mode.
8. **Version and limitations:** Since which version is the feature available, and what exceptions or caveats exist?

There is not always a single file called “protocol contract.” It is usually scattered across **API Reference, Consistency Model, Transactions, Replication, Failure Recovery, Client SDK, Locking, Migration Notes, and Known Limitations**.

### 3.1. One Sentence in the Docs May Have Hidden Conditions in the Next Paragraph

Suppose the documentation states:

> “Conditional writes are atomic on an item.”

Do not extrapolate that into:

> “A conditional write on item A and an external payment HTTP call will commit atomically together.”

To rely on the first claim, you must clarify:

- What unit is an item?
- Does this apply across multi-region replicas?
- Does the command take a condition from an earlier read, or does the server evaluate the condition atomically at commit?
- Does an error/timeout prove the operation did not commit?
- When operating on multiple items, which API applies and what are its limits?

**Reading an assertion while skipping its scope/conditions is the fastest way to build a flawed design.**

### 3.2. Source Reliability Hierarchy

| Source | What to use it for | Caveat |
| --- | --- | --- |
| Official API and consistency model docs for the exact version | Determine stated guarantees | Read every condition and exception |
| Protocol design/specification | Understand invariants, term/epoch, failure model | Distinguish theoretical design from implementation |
| Client SDK docs/release notes | Understand retries, timeouts, failover, versions | Drivers can alter observed semantics |
| Official operational guide | Configure quorum, persistence, topology | Guarantees change when config changes |
| Tests and chaos labs | Expose real bugs, test assumptions | Passing tests do not prove all schedules |
| Blogs/talks/tutorials | Build intuition and options | Do not replace official contracts |
| Benchmarks/marketing | Learn throughput/latency in sample setups | Not a correctness guarantee |

### 3.3. Contracts Depend on Version and Configuration

A useful statement must include:

~~~yaml
product: "product-name"
version: "exact version or supported range"
clientSdk: "name and version"
deploymentMode: "single-node | replica-set | cluster | multi-region"
writeConfiguration: "write concern / consistency mode"
readConfiguration: "read concern / consistency mode"
failureModel:
  - "process crash"
  - "node restart"
  - "network partition"
  - "leader failover"
operation:
  api: "conditional update"
  scope: "one item"
assumedGuarantee: "condition checked atomically at commit"
officialSource: "document title + section + version"
openQuestions:
  - "timeout outcome"
  - "cross-region concurrent writers"
~~~

This is a **design review note template**, not the configuration syntax of any specific product.

## 4. Start From the Business Invariant, Not From a Tool Name

Before reading docs for `SET NX` or `CompareAndSwap`, write down the **invariant you need to protect**.

### 4.1. Result Invariants

Example:

~~~text
Each (tenantId, invoicePeriod) has at most one FINAL invoice.
~~~

A solution may use a **unique key + conditional insert** without needing to guarantee that only one worker ever ran the calculation code. Two workers might compute the same invoice, yet **only one result commits**.

### 4.2. External Action Invariants

Example:

~~~text
Each invoice must have payment captured only once.
~~~

A lock in a NoSQL store cannot make an **HTTP call to a payment gateway** atomic with a database transaction. You need idempotency at the payment API, a request ID, workflow state, and reconciliation.

### 4.3. Ownership Ordering Invariants

Example:

~~~text
A worker with an older generation must not overwrite a result
committed by a newer-generation worker.
~~~

This is where **fencing tokens** fit—provided the destination resource supports checking tokens in ownership order.

### 4.4. Progress Invariants

Example:

~~~text
When the holding worker dies, another worker must
be able to take over within an acceptable interval.
~~~

If you only create a permanent lock without a recovery mechanism, the system may preserve safety while losing **liveness**.

### 4.5. Selecting Primitives by Requirement

| Invariant / need | Primitive to examine first | What else to check |
| --- | --- | --- |
| Prevent lost updates on one document | CAS / version conditional update | Atomic scope, retries, read version |
| Unique invoice per tenant+period | Unique key / conditional insert | Uniqueness scope under sharding |
| Worker takeover after crash | Lease / queue visibility / session | Expiry, redelivery, fencing |
| Prevent stale workers from writing | Monotonic fencing token + guarded destination | Where tokens are generated and checked |
| Single leader per term | Leader election / quorum | Term, majority, partition policy |
| Prevent duplicate processing after timeout | Idempotency key + dedup record | Atomic commit with business effect |
| Commit multiple items together | Transaction within supported scope | Isolation, read/write sets, conflicts |
| Execute side effects outside the DB | Outbox/inbox, saga, idempotent external API | Exactly-once scope, reconciliation |

**If a conditional write at the data source already protects the invariant, do not assume a distributed lock is a mandatory safety layer.**

## 5. Glossary Before Reading Product Documentation

| Term | Verifiable meaning | What must not be inferred |
| --- | --- | --- |
| **Atomic operation** | Operation takes effect as a single specific atomic unit | Whole multi-service workflow is atomic |
| **Linearizability** | Operations can be ordered linearly respecting real time | Every multi-key transaction is serializable |
| **Serializability** | Transaction outcome matches a serial schedule | Automatically respects real-time order |
| **Strict serializability** | Serializable and respects real-time order | Any stale replica read is also strong |
| **Durability** | Committed data survives defined failures | Every ACK under any config cannot be rolled back |
| **Availability** | Operations continue serving under the chosen fault model | Never times out |
| **Idempotency** | Repeating the same logical operation changes state at most once per contract | Automatically resolves concurrent operations with different IDs |
| **CAS/conditional write** | Updates only if condition holds at the atomicity point | External steps outside the DB are protected |
| **Lock** | Exclusive access permission under defined rules | Stale holders can never keep running |
| **Lease** | Time-bounded authority requiring renewal per protocol | OS automatically freezes process when lease expires |
| **Fencing token** | Ordered ownership generation used to reject older holders | Token helps even if destination never checks it |
| **TTL** | Lifetime or cleanup policy | Exact-instant deletion or fencing order |
| **Quorum** | Number/set of replicas required for a decision | Every `R+W` configuration is linearizable |
| **Leader term/epoch** | Coordination/leadership authority generation | Same as document version or wall-clock timestamp |
| **Watch/notification** | Signal that a change occurred | Every event is delivered exactly once |
| **Fairness** | Waiter priority / anti-starvation policy | An atomic lock is implicitly FIFO |

### 5.1. Atomicity Has a Scope

If the docs promise **atomic update of a single document**, look for answers to:

~~~text
Atomic on which document?
Does condition evaluate at commit?
What happens across shards?
Are external HTTP effects included?
How are timeout and retries handled?
~~~

A strong operation scoped to **one item** does not automatically expand into a transaction across **multiple items, multiple regions, or multiple services**.

### 5.2. Consistency Is Not Durability

A value can be read consistently while the system is running and still be lost after a crash if the ACK did not correspond to the desired durability level. Conversely, durable copies do not automatically guarantee that reads from an arbitrary replica observe the latest version.

**Which guarantees govern read ordering? Which govern crash recovery?** You must read those two contracts separately.

### 5.3. Lock Acquisition Is Not Continuous Lock Ownership

`acquire() -> SUCCESS` means that at **one point in time**, the worker received authority according to the protocol. It does not guarantee the worker retains that authority until application logic finishes, especially when TTLs/leases, pauses, or partitions exist.

## 6. Failure Models and Write Authority Questions

A design review should examine at least:

1. **Process crash:** The worker holding the lock dies.
2. **Stop-the-world pause:** The worker stops executing for 45 seconds even though the lease is 30 seconds.
3. **Network partition:** The worker is alive but unreachable from the lock service.
4. **Lock service failover:** The primary is lost and a replica takes over.
5. **Slow network/timeout:** The request may have committed, while the response arrives late or is lost.
6. **Concurrent acquire:** Two workers request authority simultaneously.
7. **Session expiry:** The coordination service expires the session, while the application worker keeps running.
8. **Clock drift:** Client and server clocks diverge.
9. **Partial workflow failure:** DB update completes while external API fails, or vice versa.
10. **Stale read:** A worker checks lock/status from a lagging replica.

### 6.1. You Cannot Infer Node Death From a Timeout

A timed-out lease renewal request could mean:

~~~text
Renew did not reach the server.
Renew arrived but was rejected because the lease expired.
Renew succeeded, but the response was lost.
~~~

The client may not know its ownership state for certain. When authority cannot be verified, **never continue sensitive side effects based on a guess that “we probably still hold the lock.”**

### 6.2. Safety and Liveness

**Safety:** Something bad never happens—for example, two owners holding conflicting write authority.

**Liveness:** Eventually the system makes progress—for example, another worker can take over a task after a crash.

Leases usually improve takeover/liveness but introduce the **stale holder problem**. Non-expiring locks can hold authority longer than desired after a crash. A design must address **both**.

## 7. Schedule H1: Lease Expires Yet the Old Worker Still Writes

Suppose a service grants a 30-second lease, with latencies and pauses measured in real time in this example:

| Time UTC | Worker A | Worker B | Resource |
| --- | --- | --- | --- |
| 12:00:00 | Acquires lease generation 71 | — | Owner A |
| 12:00:08 | Paused for 34 seconds | — | Lease keeps ticking |
| 12:00:30 | Still paused | — | Generation 71 expires |
| 12:00:31 | — | Acquires lease generation 72 | Owner B |
| 12:00:35 | — | Writes `invoice=NEW` | State B |
| 12:00:42 | Resumes, writes `invoice=OLD` | — | **Overwrite risk** |

If the destination only receives:

~~~text
PUT /invoice-result {value: "OLD"}
~~~

it cannot tell the request came from a stale holder. The lock service may have fulfilled its lease contract, yet **the application still fails** because it assumed lock expiry would stop the old program.

### 7.1. Fencing Tokens Increase With Ownership Generations

Suppose the lock/coordination protocol issues ordered tokens:

~~~text
Worker A receives fencingToken = 71.
Worker B receives fencingToken = 72.
~~~

Every mutation sent to the **destination resource** includes the token, and the destination enforces the rule:

~~~text
Reject a write whose fencingToken is lower than
the highest generation already accepted.
~~~

In the schedule:

~~~text
B writes with 72 -> ACCEPT, maxSeenToken=72.
A resumes with 71 -> REJECT.
~~~

The key point: a token only works if the **destination itself checks and rejects**. Generating an incrementing number at the lock service and merely logging it will not prevent A from overwriting.

### 7.2. Why Checking `stillOwnLock()` Before Writing Is Not Enough

~~~text
T1: A calls stillOwnLock() -> true.
T2: A pauses.
T3: Lease expires, B acquires authority and commits.
T4: A resumes and sends PUT.
~~~

Checking ownership and sending the PUT are **two separate operations**; authority can be lost in between. That is a **time-of-check to time-of-use (TOCTOU)** race. The condition must be **enforced at the write boundary**, not merely checked beforehand.

### 7.3. Tokens Need True Ordering, Not Arbitrary Timestamps

If A and B generate tokens using `System.currentTimeMillis()` on two machines:

- Clock skew can give an older worker a “larger” number than a newer worker.
- Clocks can step backward.
- Two owners can receive identical timestamps.

Fencing tokens must follow **ownership order** produced by a trustworthy coordination mechanism. Do not take random UUIDs or local timestamps and call them **monotonic fencing tokens**.

### 7.4. Fencing Does Not Solve Every Side Effect

If the destination is a payment provider that **does not support checking fencing tokens**, token 72 cannot retroactively cancel an HTTP request A already sent earlier. You also need **destination idempotency, workflow state, reconciliation**, or to route external calls through an authority capable of enforcing the invariant.

## 8. CAS/Conditional Write: Sometimes Shorter and Stronger Than a Lock

Suppose the business invariant is:

~~~text
Invoice (tenantId, period) can only transition
from NEW to FINAL once.
~~~

A worker can send a conditional command:

~~~text
UPDATE invoice
SET state=FINAL, result=...
WHERE tenantId=... AND period=... AND state=NEW
~~~

If the database **atomically** checks and modifies the same record, only one of two competing writes can win, depending on the contract.

### 8.1. Comparing the Two Approaches

**Using an external lock outside the DB:**

~~~text
Acquire lock -> Read invoice -> Compute -> Save invoice -> Release lock
~~~

You must handle leases, renewals, stale owners, timeouts, and the network between the lock service and the DB.

**Using a conditional update at the source:**

~~~text
Compute candidate ->
Compare-and-set state NEW -> FINAL
~~~

Multiple workers may compute in parallel, yet only one result is committed. If computing involves expensive side effects or must avoid duplicate external calls, further analysis is needed; a conditional update does not by itself protect work happening **before commit**.

### 8.2. Optimistic Concurrency Control (OCC)

Another pattern:

~~~text
Read document version = 17.
Compute change.
UPDATE only if version = 17.
If success: version = 18.
If conflict: re-read and decide.
~~~

If another worker already updated version 17, the conditional command must reject. **Rejecting on conflict is the right outcome**—do not blindly retry by bumping to the new version without re-evaluating intent.

### 8.3. Do Not Confuse Single-Item Atomicity With Multi-Item Business Logic

Example:

~~~text
Decrement inventory item
AND
Create order item
AND
Capture payment externally
~~~

A CAS on inventory does not turn these three steps into a single transaction. You must examine transaction scope, saga/outbox, idempotency, and compensation.

## 9. Unknown Commit Outcomes and Idempotency

Schedule:

| Time | Event |
| --- | --- |
| 12:10:00.000 | Client sends `reserve(requestId=R42)` |
| 12:10:00.250 | Server commits reservation |
| 12:10:00.260 | Response is lost |
| 12:10:00.800 | Client times out |

A timeout **does not prove the reservation did not execute**. If the client retries with a new request ID, it may create two reservations.

### 9.1. Logical Request ID vs. Network Attempt ID

~~~text
logicalOperationId = R42
attempt 1: send, timeout
attempt 2: retry, same R42
~~~

The server can maintain a ledger:

~~~json
{
  "operationId": "R42",
  "payloadHash": "hash-of-canonical-request",
  "status": "SUCCEEDED",
  "reservationId": "RES-901",
  "resultVersion": 18
}
~~~

When receiving `R42` again with the same payload, the system can return the recorded outcome instead of deducting stock a second time. The request ID must be stable and unique within the **business scope**; the same ID with a different payload must be treated as a conflict, not as an equivalent request.

### 9.2. Updating the Business Effect and Dedup Record Must Be Coupled

Danger:

~~~text
T1: decrement stock.
T2: process crash.
T3: dedup ledger not yet written.
T4: client retries R42 -> decrements again.
~~~

You must use an appropriate transaction/conditional protocol or a recoverable workflow to achieve the **necessary atomicity/consistency between the business effect and the deduplication record**.

### 9.3. “Exactly Once” Always Requires Stating the Scope

A product may promise that a message is delivered once **within a specific system or API boundary**, which does not automatically mean:

~~~text
Exactly once:
  dequeue event
  + update database
  + call third-party HTTP service
  + send email
~~~

Without a shared commit protocol across systems, you need idempotent consumers, outbox/inbox, deduplication, and reconciliation. Never say “exactly once” without stating **the scope and failure model**.

## 10. A 7-Step Method for Reading Protocol Documentation

Do not just search Google for “distributed lock in X.” Start from a **verifiable problem** and look up the necessary guarantees in official documentation.

### Step 1 — Write Down the Operation and Invariant

Example:

~~~text
Operation: finalizeInvoice(tenantId, period)
Invariant: At most one FINAL invoice per tenant-period.
Failure model: worker pause, crash, network timeout, DB failover.
~~~

Separate the **invariant to protect** from the envisioned solution. Do not start with “we need a Redis lock” before proving a lock is required.

### Step 2 — Identify Boundaries

Specify the exact scope:

~~~text
One Redis key?
One MongoDB document?
One DynamoDB item?
One Cassandra partition/LWT?
One etcd key/transaction?
One ZooKeeper znode/session?
One database shard?
Cross-region?
External payment gateway?
~~~

If a business operation crosses multiple boundaries, a primitive's guarantee on one boundary **does not automatically extend across the remaining boundaries**.

### Step 3 — Pin Down Version, Configuration, and Topology

Example:

~~~text
Engine version: fixed
Driver version: fixed
Deployment: single instance / replica set / cluster
Replication: mode and number of replicas
Read consistency: chosen setting
Write acknowledgment/durability: chosen setting
Failover and cross-region mode: enabled/disabled
~~~

If the docs say “strongly consistent reads are supported,” but your application reads through an index type or region that does not support that mode, the claim **does not apply**.

### Step 4 — Read Canonical Statements Along With Exceptions

Record a **concise summary**, a link to the official documentation, section heading, and conditions:

| Claim to verify | Where to check in docs | Follow-up question |
| --- | --- | --- |
| Conditional write atomic | API Reference / Transactions | Single-item or multi-item scope? |
| Lock acquire atomic | Commands / Locking Guide | Single key / single leader / multi-node? |
| Lease expiry | Lease / Session Documentation | Which clock, what revocation mechanism? |
| Failover durability | Replication / Persistence | Can an ACKed write roll back? |
| Strong read | Consistency / Read Concern | Which read paths support it? |
| Cross-region semantics | Global Replication | How are concurrent writers' conflicts resolved? |
| Retryability | Client Driver / SDK | Which errors are retried? |

Do not treat a tutorial snippet as proof that the product guarantees every case.

### Step 5 — Record the *Negative Space*: What Do the Docs Not Promise?

Suppose the docs only confirm:

> “Setting a key with the no-overwrite option and an expiration time is atomic on a single instance.”

Things **not yet proven**:

- Does the lock survive failover like a consensus transaction?
- Will a worker experiencing a stop-the-world pause be blocked from writing to an external resource?
- Does lock release always delete only the owner's lock?
- Does acquire provide FIFO/fairness?
- Is a multi-key business workflow atomic?
- Do tokens issued by the lock increase monotonically across ownership changes?

**The absence of a stated guarantee does not automatically mean the product is broken.** It means your design is not yet allowed to **rely on that assumption** without documentation support or an additional protocol layer.

### Step 6 — Turn Claims Into Observable Tests

Example claim:

~~~text
After lease expires, stale worker cannot overwrite
an accepted write by a newer owner.
~~~

Test:

1. Have A acquire generation 71.
2. Pause A longer than the lease.
3. Have B acquire generation 72.
4. Have B commit the new result.
5. Resume A and let it send the stale write.
6. Observe the destination: was A rejected or did it overwrite?

**Passing tests do not prove every failure schedule**, yet they quickly expose invalid assumptions and validate your implementation.

### Step 7 — Document Decisions, Limits, and Owner

Template:

~~~yaml
decisionId: invoice-finalization
businessInvariant: "one FINAL per tenant-period"
chosenPrimitive: "conditional insert at authoritative record"
productVersion: "specific supported release"
clientVersion: "specific supported release"
supportedGuarantee: "atomic condition check on one record"
unsupportedAssumptions:
  - "no cross-service atomic commit"
  - "network timeout is not proof of no commit"
applicationSafeguards:
  - "unique idempotency key"
  - "reconciliation for external payment"
verification:
  - "concurrent finalize"
  - "crash after server commit"
owner: "team responsible for design"
reviewTrigger:
  - "upgrade"
  - "switch to multi-region"
  - "change consistency settings"
~~~

This is a design document for team review, not executable syntax for a database.

## 11. Redis: Read Exact Command Contracts Before Using Locks

Redis appears frequently in tutorials because its primitives look concise. However, you must distinguish **an atomic command on one instance**, **replication/failover**, and **workflows outside Redis**.

### 11.1. Locking With SET NX PX

Illustrative syntax pattern:

~~~redis
SET invoice-lock:tenant-a:2026-11 4b8d3f... NX PX 30000
~~~

Intended semantics:

- `NX`: Set the key only if it does not already exist.
- `PX 30000`: Attach an expiration time in milliseconds.
- Value stores a **unique random owner token** to avoid deleting another worker's lock.

One command can avoid a “`GET` then `SET`” race on **the same key at the executing instance**, yet it **does not guarantee** the old worker stops running after expiry, nor that lock state recovers cleanly under every failover scenario.

### 11.2. Never Release With Unconditional DEL

Failure schedule:

~~~text
A holds value=tokenA, lease expires.
B acquires value=tokenB.
A resumes and runs DEL lockKey.
=> A deletes B's lock.
~~~

You must **compare the owner token and delete atomically**, for example via a Lua script or CAS command supported by your product/version.

Lua pseudocode:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

The script prevents **accidentally releasing another owner's lock** on the handling instance, but **does not create fencing** for an external invoice storage system outside Redis.

### 11.3. Renewals Must Also Check Ownership

An incorrect approach:

~~~text
PEXPIRE lockKey 30000
~~~

without verifying that the value is still your token. Worker A could inadvertently extend B's lock.

You must use an operation that **checks the token and renews atomically** per the relevant contract; also recognize that a renew timeout still produces an **unknown lease state**. When ownership is uncertain, a worker should not continue sensitive side effects without destination-side fencing.

### 11.4. Redis Replication/Failover

Redis supports primary–replica models and configurable persistence; applications must never assume:

~~~text
SET NX success on one primary
=> no other primary can ever grant the same lock
   under all network partitions and failovers.
~~~

If replication is asynchronous and failover happens before the lock is replicated to the promoted replica, schedules can arise that violate single-owner assumptions. Always read **replication, failover, durability, write acknowledgment, and consistency guarantees** for your deployed topology.

### 11.5. WAIT / Persistence Is Not Consensus

Some commands or configurations increase replica acknowledgments or durability. Yet an **ack from replicas** is not automatically equivalent to a linearizable consensus transaction with fencing toward external storage.

Check precisely what the command guarantees, what its response signifies, and whether acknowledged writes can still be lost on failover.

### 11.6. Redlock: Do Not Turn an Algorithm Name Into a Conclusion

Redis documentation discusses multi-instance distributed locks and algorithms such as Redlock. When evaluating them for sensitive business logic:

- Read all the algorithm's **assumptions regarding timing, majority, latency, clock drift, lease expiration, and failure behavior**.
- Distinguish the safety properties stated by the protocol from what your application wants to protect.
- Examine the impact of client pauses/stale holders and the requirement for destination-side fencing.
- Do not treat “acquired on a majority” as proof that an external resource will reject an older writer.

For invariants that are hard to compensate, a simpler design often uses a **conditional write at the authoritative source** or a coordination service with an appropriate consistency protocol, complemented by fencing/transactions where needed.

### 11.7. Redis Checklist

| Question when reading docs | Why it matters |
| --- | --- |
| Within what scope is `SET NX PX` atomic? | Atomic acquire |
| How does the server process expiration? | Lease semantics |
| Do release/renew check the owner token atomically? | Avoid breaking another holder's lock |
| Is Redis running standalone, Sentinel, or Cluster? | Failover/topology |
| What do ACK and replication mean? | Durability/safety under failures |
| Can node restarts or network splits cause double ownership? | Lock protocol |
| Does the data destination enforce fencing? | Stale holder |
| Are retries after timeout idempotent? | Unknown outcome |

## 12. MongoDB: Conditional Updates, Uniqueness, and Transaction Scope

When a task needs to protect an outcome on a single document, MongoDB can often enforce the condition right inside the update instead of using a separate lock.

### 12.1. Claim to Read: Atomicity of Single-Document Mutations

Suppose the `invoices` collection has one document per tenant+period:

~~~javascript
{
  tenantId: "tenant-a",
  period: "2026-11",
  state: "NEW",
  version: 17
}
~~~

Illustrative command:

~~~javascript
db.invoices.findOneAndUpdate(
  {
    tenantId: "tenant-a",
    period: "2026-11",
    state: "NEW",
    version: 17
  },
  {
    $set: { state: "FINAL", totalVnd: 1250000 },
    $inc: { version: 1 }
  },
  { returnDocument: "after" }
);
~~~

The team should read the docs for their exact version to verify the **atomic scope of a single-document update** and the semantics of the returned result. With the condition evaluated server-side during mutation, a second worker can no longer match `state=NEW,version=17`.

### 12.2. Do Not Overlook Unique Indexes

If two workers both attempt to **insert** a document for tenant+period, a conditional update on a non-existent document does not automatically enforce unique business keys. You may need a unique index such as:

~~~javascript
db.invoices.createIndex(
  { tenantId: 1, period: 1 },
  { unique: true }
);
~~~

However, in a **sharded collection**, restrictions on unique indexes and shard keys must be checked against the **official documentation for your version/topology**. Never assume local uniqueness on one shard automatically provides global uniqueness.

### 12.3. Multi-Document Transactions

If finalization must update both `invoices` and `invoiceJobs`, check MongoDB transactions, isolation, write/read concern, retries, and commit outcomes within supported limits.

Do not pull an external payment gateway HTTP call into a transaction by invoking it between two MongoDB commands and calling the whole thing atomic.

### 12.4. TTL Indexes Are Not Exact-Instant Lock Expiration Systems

MongoDB provides TTL indexes for background cleanup of expired documents. **Do not rely on a TTL document being deleted at exact second X** as the foundation of a lease/ownership protocol unless the docs guarantee it.

If you need a lease, define how conditions check expiration timestamps and which source of time is used—do not merely hope background cleanup runs right on time.

### 12.5. Read/Write Concerns and Failover

A write acknowledged under one configuration can carry different durability/failover semantics than under another. Reads from secondaries can be stale. Record explicitly:

~~~text
Deployment: replica set / sharded cluster
Read path: primary / secondary / selected concern
Write concern: explicit
Transaction mode: enabled or not
Driver retryable-write behavior: known
~~~

Never assume every MongoDB API is linearizable across every read path solely because single-document updates are atomic.

## 13. DynamoDB: Condition Expressions, Transactions, and TTL

One way to protect outcomes is to let the database evaluate conditions **inside the write itself**.

### 13.1. Conditional Update on an Item

Suppose an item is:

~~~json
{
  "PK": "INVOICE#tenant-a#2026-11",
  "SK": "STATE",
  "status": "NEW",
  "version": 17
}
~~~

API pseudocode:

~~~text
UpdateItem(
  Key = (PK, SK),
  ConditionExpression =
    "status = :expected AND version = :oldVersion",
  UpdateExpression =
    "SET status = :final, version = :newVersion"
)
~~~

Check the docs to verify **condition evaluation/atomicity within the item scope and supported API**. A conditional check failure signals that **the condition was not met**; never retry by dropping the condition.

### 13.2. PutItem With attribute_not_exists

If the requirement is “at most one item per invoice ID,” an `attribute_not_exists` condition on the item key can support conditional creation. However, if uniqueness is required on an attribute other than the item key, a different authority/key design is needed; do not assume an item condition enforces table-wide uniqueness across arbitrary attributes.

### 13.3. TTL Is Not Lease Coordination

DynamoDB TTL is an asynchronous **expiration/deletion** service mechanism. Reaching the TTL timestamp must not be treated as proof that the item was immediately deleted and the lock revoked with fencing/ordering guarantees.

If you use an item as a “lease,” define explicit **conditional update/epoch/expiry semantics** rather than merely enabling TTL.

### 13.4. Transactions and Global Tables

`TransactWriteItems` has documented scope, conditions, and limits. Distinguish single-region transactions from **multi-region replication/global tables** and concurrent-write conflict resolution policies across regions.

Never assume a single-region CAS guarantees **global linearizable ownership** across regions unless the documentation states so.

### 13.5. Unknown Outcomes

A client timeout after `UpdateItem` leaves commit status unknown. Design idempotency/reconciliation, especially for counter increments/decrements or external side effects. Never replace a `ConditionExpression` with a non-atomic read-then-write loop.

### 13.6. Contract Items to Record

| Topic | Question |
| --- | --- |
| Atomic conditional write | One item or multiple items? |
| Isolation | Which transaction API and scope? |
| Read consistency | Which tables/indexes/regions support which modes? |
| TTL | Is expiry a logical condition or background deletion? |
| Global tables | How do concurrent writes and conflict resolution behave? |
| Retries | Which errors does the SDK retry, and what happens on timeout? |
| Idempotency | Which tokens are enforced by the API vs. the application? |

## 14. Cassandra/ScyllaDB: Regular Writes and LWTs Do Not Share the Same Contract

In wide-column stores like Cassandra/ScyllaDB, regular writes and **lightweight transactions (LWT)** differ in mechanism, cost, and guarantees.

### 14.1. Regular Updates Are Not CAS

Example:

~~~sql
UPDATE invoices
SET status = 'FINAL'
WHERE tenant_id = 'tenant-a'
  AND invoice_period = '2026-11';
~~~

On its own, this statement does not express “write only if state is still NEW.” Under concurrent writers, mutations apply according to regular-write replication/conflict resolution semantics.

### 14.2. IF as a Conditional Write (LWT)

An illustrative example on an appropriate schema:

~~~sql
UPDATE invoices
SET status = 'FINAL'
WHERE tenant_id = 'tenant-a'
  AND invoice_period = '2026-11'
IF status = 'NEW';
~~~

This uses **LWT/CAS**. Read the documentation for your product/version regarding:

- Scope of partition/row/conditional statements.
- Coordination protocol and number of network round trips.
- Consistency levels of the regular and serial phases.
- `SERIAL`/`LOCAL_SERIAL` and multi-DC topologies.
- Contention, timeouts, retries, and cases where different write paths must not be mixed.
- Guarantees if regular mutations are executed concurrently on the same data.

Never assume every CQL `UPDATE` shares the same semantics as an LWT.

### 14.3. A Partition Is an Important Boundary

Many Cassandra designs rely on partition keys for data locality. A conditional operation within one partition does not automatically become a transaction across arbitrary partitions.

To guarantee a “unique invoice per tenant+period,” choose keys and tables to match access patterns so **one authority/conditional path** protects the exact business key.

### 14.4. Quorum Overlap Is Not Enough

`R+W>N` describes quorum overlap over a fixed replica set; it does not automatically make all regular writes linearizable, eliminate timestamp conflicts, or provide external fencing.

### 14.5. Row TTL Is Not Fencing

TTL/tombstones/compaction govern data lifecycle. Do not treat “the lock row's TTL expired” as a guarantee that a stale process will stop writing to another table; generation-based write authority and destination-side checks or appropriate CAS are required.

## 15. etcd: Leases, Revisions, Transactions, and Watches

etcd is a key-value system commonly used as a **coordination store**. Features such as **compare-and-swap transactions, leases, revisions, and watches** can support leader election or ownership tracking, yet each has its **own contract**.

### 15.1. Key-Level Compare-and-Put Pattern

Conceptual pseudocode:

~~~text
Txn(
  IF createRevision("/locks/invoice/A") == 0
  THEN put("/locks/invoice/A", ownerToken, leaseId)
  ELSE return LOCK_BUSY
)
~~~

Read the official docs to verify how compare conditions, transactional scope, values/revisions, and lease attachment work. An etcd transaction can protect ownership metadata inside the store, but **does not make an external database update atomic with etcd**.

### 15.2. A Lease Is Time-Bounded Authority

A key can be attached to a lease and deleted when the lease expires per protocol. Workers must understand:

- How leases are granted and kept alive.
- When keep-alive times out, whether the worker can know for sure the lease still holds.
- What happens to keys when the session/lease expires.
- If a worker pauses and resumes, whether it is still allowed to act.

**An expired key does not force a worker process to stop computing.** Fenced writes or destination-side condition checks remain necessary.

### 15.3. Revisions and Fencing

etcd provides revisions tied to KV mutation history. An **ordered protocol generation** can support fencing designs when monotonicity and scope requirements hold.

However, do not grab any revision field and assume it is automatically a valid token for every lock:

- Revisions have specific scopes and semantics.
- Key recreation, compaction, and watch resumption require careful understanding.
- The destination resource must still compare the token.

### 15.4. Watches Do Not Replace Authority

Watches deliver change notifications, but clients can disconnect or miss compacted history. When a watch cannot resume from an older revision, the client must **resync a snapshot per protocol** rather than assuming “no event seen” means leadership did not change.

### 15.5. Read Docs Per Endpoint

| etcd primitive | What to verify |
| --- | --- |
| `Txn/Compare` | Atomicity and scope of conditions |
| `LeaseGrant/KeepAlive` | Effective TTL, session loss scenarios |
| `Watch` | Event ordering, resumption, compaction |
| `Revision` | Ordering and scope for use as fencing |
| `Range/Read` | Chosen consistency mode |
| `Cluster membership` | Quorum, failover, partition semantics |

## 16. ZooKeeper: Ephemeral Nodes, Sessions, and Sequential Nodes

ZooKeeper is widely used for coordination tasks such as leader election, membership, and locks. Key concepts include **znodes, ephemeral znodes, sequential znodes, sessions, and watches**.

### 16.1. An Ephemeral Node Does Not Mean the Process Stops

A worker can create an ephemeral node bound to its session. When the session expires, the node can be removed per protocol, allowing another worker to claim ownership.

However, the old process may still be alive and sending commands to an **external database**. Session expiration does not undo or block all side effects from a worker that previously held the lock.

### 16.2. Sequential Nodes and Ordering

A lock recipe may use ephemeral sequential znodes to order waiters. When using it:

- Read the exact official lock recipe/algorithm.
- Check which znode watches are placed on to avoid herd effects.
- Distinguish znode sequence order from **fencing tokens enforced by the destination**.
- Handle session expiration and reconnects according to the protocol.

Never infer that “having a sequential node” makes all external writes serializable.

### 16.3. Watch Events and Reconnects

Watches have specific semantics and limits (depending on API/version). Clients must understand:

- Whether watches are one-time triggers or persistent per API.
- Which events can be missed during disconnect/reconnect.
- How to re-read state and re-register watches properly.
- What happens to ephemeral nodes/lock ownership if the session expires.

### 16.4. Fencing Is Still Required at the Destination

Even when election picks the right new leader, the old worker may be paused or partitioned. The destination update still needs **token/order/conditional authority** to reject writes from the old worker after the new leader commits.

## 17. Comparing Primitives on the Same Workload

Suppose the operation is `finalizeInvoice(tenant,period)`.

| Solution | What does it protect when used correctly? | What does it NOT protect on its own? |
| --- | --- | --- |
| Redis `SET NX PX` | Contention creating one lock key on one instance per contract | Failover, stale workers, external writes |
| MongoDB conditional update | Condition on a single document at the source | External payments and other boundaries |
| DynamoDB condition | Condition checked on supported item writes | Arbitrary global uniqueness, cross-region workflows |
| Cassandra LWT | Conditional coordination within supported scope | Arbitrary multi-partition business transactions |
| etcd lease + txn | Coordination state with protocol/lease/atomic compare | External DB writes by stale workers after expiry |
| ZooKeeper ephemeral sequential recipe | Session-based ownership/waiter ordering per recipe | Fenced external side effects |
| Idempotency ledger | Prevents re-running the same logical operation if storage/commit is sound | Conflicts between logical operations with different IDs |
| Outbox/inbox | Closes the crash gap between DB state and event delivery | Does not create an atomic commit with a remote service |

**The same word “lock” does not imply all products offer the same fault tolerance, commit semantics, or liveness.** You must read the original contract of the primitive actually in use.

## 18. From Product Contracts to Application Contracts

A workflow may span multiple components:

~~~text
Coordination store
    |
    | lock/lease
    v
Worker process
    |
    +-- Read source database
    +-- Update output database
    +-- Call payment provider
    +-- Publish event
~~~

**Product contracts** describe the guarantees of individual APIs inside each system; **application contracts** describe the invariants required by users and business logic. An external lock does not create a transaction spanning database, payment provider, and event broker.

| Boundary | Guarantee to read | Gap the application must handle |
| --- | --- | --- |
| Lock/lease | Acquire, renew, release, expiry | Old worker keeps executing |
| Source DB | Read consistency, version | Data changes after read |
| Output DB | Conditional update/transaction | Side effects in other systems |
| Payment provider | Idempotency and outcome lookup | DB and payment lack shared commit |
| Message broker | Delivery and ordering scope | Consumers duplicate side effects |
| Search index | Indexing lag/read consistency | New source data not yet visible |
| HTTP client | Deadline and retry | Unknown commit outcome |

### 18.1. An Authoritative Record Can Reduce Coordination

If the invariant is simply one FINAL invoice per `(tenantId,invoicePeriod)`, you can model:

~~~text
InvoiceState:
  tenantId
  period
  status = NEW | PROCESSING | FINAL | FAILED
  version
  operationId
  result
~~~

A conditional mutation or unique key on the authoritative record often protects the outcome more directly than trusting an external lock. However, this holds only if **the engine guarantees atomicity across all relevant conditions and fields at commit**.

### 18.2. When Is a Coordination Service Still Needed?

When a problem requires leader election, membership, worker assignment, barriers, generation ordering, or leases across a set of resources, a coordination service may fit well. Still, the key question remains:

> **Which destination enforces the invariant if an old holder keeps sending commands?**

If only the coordination store knows the lock expired while the destination database accepts writes unconditionally, the system is not protected against stale holders.

## 19. Minimum Contract of a Distributed Lock

Before using a lock to guard a sensitive mutation, document:

~~~text
Acquire:
  - Atomic over which unit?
  - Who is allowed to receive SUCCESS?
  - Can failover or partition grant duplicate ownership?

Renew/expiry:
  - Which clock and session determine expiry?
  - What does a renew timeout mean?
  - Does a paused worker know it has lost authority?

Release:
  - Can only the valid owner release?
  - Are token check and delete atomic?

Handoff:
  - How is owner generation/term generated?
  - Is there a monotonic fencing token?
  - Does the destination reject older generations?

Recovery:
  - When a response is lost, where is the outcome looked up?
  - When a process dies, who takes over?
  - When metadata/replicas lag, what is the read/write policy?
~~~

### 19.1. Check-Lock-Then-Write Still Races

~~~text
T1: Worker A checks stillOwnLock() -> true.
T2: A pauses.
T3: Lease expires; B acquires authority.
T4: B commits new result.
T5: A resumes and sends write.
~~~

The ownership check at T1 is not executed **atomically with the write at T5**. Stopping A requires conditions checked at the destination resource, not merely a heartbeat or `stillOwnLock` API.

### 19.2. Holding a Lock Across HTTP Calls Has Costs

~~~text
Acquire lock
  -> Read database
  -> Call payment API (may take many seconds)
  -> Update database
Release lock
~~~

If the payment request times out, it may already have succeeded; if the worker pauses, the lease may expire. Such workflows typically require persistent intent, provider idempotency keys, a state machine, and reconciliation even when locks are used to reduce contention.

## 20. Fencing Tokens: Understanding Their Limits Too

Suppose A's generation is 71 and B's is 72. The destination tracks `maxSeenEpoch` and rejects writes with lower tokens.

### 20.1. Protected Schedule

~~~text
T1: A holds 71, then pauses.
T2: A's lease expires.
T3: B acquires 72.
T4: B writes with 72 -> destination records 72.
T5: A resumes, writes with 71 -> REJECT.
~~~

This prevents a **stale owner from overwriting an accepted mutation from a newer owner**.

### 20.2. Schedule Requiring Stronger Guarantees

~~~text
T1: A holds 71, lease expires.
T2: B acquires 72 but has not sent a write to destination yet.
T3: A sends write with 71.
T4: B sends write with 72.
~~~

If the destination only knows `maxSeenEpoch=70` at T3, a rule checking `token < maxSeenEpoch` might still accept A's write **before seeing 72**.

If the invariant forbids **any write from A as soon as B is granted authority**, you need a protocol that updates/checks authority at the destination or another sufficiently strong mechanism. Do not treat simple write-time fencing as a complete solution for immediate cutoff requirements.

### 20.3. Epoch, Version, and Idempotency Are Three Separate Barriers

~~~text
ownerGeneration   -> reject stale owner
documentVersion   -> prevent lost update
logicalOperationId -> prevent retrying the same intent
businessState     -> prevent invalid state transitions
~~~

The same generation can issue multiple commands; therefore, separate duplicate-handling rules are still required.

### 20.4. Commit-Boundary Pseudocode

~~~java
// Pseudocode: atomic scope must be guaranteed by the product contract.
Result applyCommand(Command cmd) {
    return authoritativeStore.atomic(() -> {
        State s = load(cmd.entityKey());

        if (cmd.fencingEpoch() < s.maxAcceptedEpoch()) {
            return Result.STALE_OWNER;
        }
        if (s.wasProcessed(cmd.logicalOperationId())) {
            return s.previousResult(cmd.logicalOperationId());
        }
        if (!businessTransitionAllowed(s, cmd)) {
            return Result.CONFLICT;
        }

        State next = applyBusinessChange(s, cmd);
        next.maxAcceptedEpoch(Math.max(
            s.maxAcceptedEpoch(), cmd.fencingEpoch()
        ));
        next.recordProcessed(cmd.logicalOperationId());
        save(next);
        return Result.SUCCESS;
    });
}
~~~

`authoritativeStore.atomic` is only a placeholder. If the entity, generation, and dedup ledger live on different shards and the engine lacks cross-shard transactions covering them, this example **no longer provides the illustrated atomicity**.

## 21. CAS, Lease, or Asynchronous Workflow?

~~~mermaid
flowchart TD
    A["Write down business invariant"] --> B{"Can it be checked at one authoritative record?"}
    B -->|Yes| C["Conditional mutation / unique business key"]
    B -->|No| D{"Need owner/leader across multiple steps?"}
    D -->|Yes| E["Consider coordination/lease"]
    D -->|No| F["Idempotent workflow, outbox, saga"]
    E --> G["Lease + term + fencing + destination guard"]
    C --> H["Read official API contract"]
    F --> H
    G --> H
    H --> I["Fault injection + invariant verification"]
~~~

| Scenario | Primitive to evaluate first | What must not be forgotten |
| --- | --- | --- |
| Single Order transition NEW→FINAL | Conditional update | Conflicts and timeouts |
| Unique invoice per tenant-period | Unique key/conditional create | Shard/global uniqueness scope |
| Single-leader scheduler | Election/lease | Stale workers, fencing |
| Work queue with multiple consumers | Visibility lease/claim | Redelivery, idempotency |
| External payment | Provider idempotency + ledger | Unknown outcomes |
| Multi-item mutation | Supported transaction | Isolation, participants, retries |
| Cross-service side effects | Outbox/inbox or saga | No automatic global atomicity |

**Trade-off costs:** locks carry renewal and lease risks; CAS carries contention/recomputation; transactions add coordination overhead; async workflows entail eventual completion and reconciliation. Choose based on the invariant, not the shortest API call.

## 22. Contract Matrix for Design Reviews

| Required claim | API/scope | Configuration | Failure case | Evidence to collect |
| --- | --- | --- | --- | --- |
| Only one conditional write wins | Item/document | Key, consistency mode | Concurrent writers | Official API docs + test |
| Reads see ACKed writes | Read path | Read concern/consistency | Replica lag | Official consistency docs |
| ACK survives failover | Commit path | Durability/write concern | Crash after ack | Replication docs |
| Lease revokes authority | Lock/session | TTL/keepalive | Pause/disconnect | Lease docs |
| Ordered generations | Coordination transaction | Term/revision scope | Leader failover | Protocol spec |
| Old owner cannot write | Destination | Fencing check | Zombie process | Application invariant + test |
| Retries cause no double effect | Business effect | Idempotency ledger | Lost response | DB transaction + app test |
| Multiple items commit atomically | Transaction | Topology/scope | Crash/partition | Transaction docs |
| Watch does not lose state on reconnect | Watch/read | Revision/resync | Compaction/session expiry | Watch docs |
| Cross-region uniqueness | Global operation | Regions/config | Simultaneous writes | Official cross-region docs |

A claim may only be relied upon in a design when it follows:

~~~text
Required behavior
  -> Product guarantee
     -> Preconditions/configuration
        -> Implementation and client behavior
           -> Verification and fallback
~~~

If evidence is missing for any link, document it as an **open assumption** and design a fallback—never infer guarantees from words like “strong,” “atomic,” or “distributed.”

### 22.1. When Must Docs Be Re-Read?

When upgrading engines/SDKs, moving from single-node to replica set, adding regions, changing read/write concern, enabling sharding, modifying TTL/retry policies, adopting active-active, or changing coordination services. Any of these changes can render a previously valid claim **no longer applicable under the new conditions**.

## 23. Product Contracts vs. Application API Contracts

**Product contract:**

~~~text
Conditional update is atomic on a supported item.
~~~

**Application contract:**

~~~text
POST /invoices/finalize
  - at most one FINAL per tenant-period
  - retry with same requestId returns same logical outcome
  - timeout may be UNKNOWN/PENDING
  - stale worker cannot overwrite newer accepted result
  - completed invoice survives the documented failure model
~~~

The application must **compose** multiple primitives into its own contract. A product API can honor every promise it makes while the application still fails due to reasoning beyond the API's scope.

### 23.1. State Machine Instead of a Single `locked` Flag

~~~text
NEW
 |
 v
CLAIMED(ownerGeneration=72, operationId=R42)
 |                           |
 |                           v
 |                    RETRYABLE_FAILURE
 v
FINAL(resultId, version)
~~~

Each transition needs a condition enforceable at the data source:

- `NEW → CLAIMED`: Conditional claim, queue visibility, or lease protocol.
- `CLAIMED → FINAL`: Owner/version guard, idempotency, business conditions.
- `CLAIMED → RETRYABLE_FAILURE`: Failure status and retry policy.
- `FINAL`: Terminal state; duplicate logical requests produce no new side effects.

An external lock can reduce computational contention but does not replace commit conditions on the state machine.

### 23.2. Application Response Semantics

| Observed at client | Meaning that must be specified |
| --- | --- |
| `HTTP 200` | At what level has commit been confirmed? |
| `HTTP 202` | Where has intent been durably stored, or is it only in RAM? |
| `HTTP 409` | Business conflict or stale owner? Should client retry? |
| `HTTP 503` | Rejected before mutation or unknown outcome? |
| Network timeout | Is there a way to look up operation status by ID? |

**HTTP status codes alone do not convey full transaction or lease semantics.**

## 24. Schedule H2: Old Leader Never Learns It Was Replaced

A scheduler has three coordination replicas:

~~~text
Leader A: term 9
Follower B: term 9
Follower C: term 9
~~~

Network partition:

~~~text
{ A }  |  { B, C }
~~~

If the quorum protocol lets B/C elect a new leader in term 10, A may remain alive yet isolated, unaware the term changed.

| Step | Worker A | B/C | External system |
| --- | --- | --- | --- |
| T0 | Leader term 9 | Follows term 9 | — |
| T1 | Isolated | B/C can communicate | — |
| T2 | Still holds `isLeader=true` | B becomes leader term 10 | — |
| T3 | Sends `createBatch` | B also sends `createBatch` | Two commands hit DB |

If the database simply executes:

~~~text
INSERT batch(tenantId, day, generatedAt)
~~~

without a unique business key or fencing, two batches can be created. **Correct leader election does not automatically make external side effects correct.**

### 24.1. Two Ways to Protect at the Source

1. **Unique business key** on `(tenantId,day)`, with appropriate global/shard scope.
2. **Owner term/fencing** if an older worker must be blocked not only on a final record but across a sequence of mutations.

Some systems combine both to protect different layers.

### 24.2. When Quorum Is Lost, Evaluate Availability

If A loses quorum, a system favoring strong consistency can reject strong operations on A. Never rely on successful pings or an in-memory flag to let A continue committing.

## 25. Schedule H3: Old Holder Deletes New Holder's Lock

~~~text
T0: A SET lockKey=randomA, TTL=30s.
T1: A pauses for 40s.
T2: Lock A expires.
T3: B SET lockKey=randomB, succeeds.
T4: A resumes and calls DEL lockKey.
~~~

An unconditional `DEL` at T4 can **delete B's new lock**.

### 25.1. Compare-and-Delete Must Be Atomic

Better:

~~~text
IF lockKey.value == randomA:
    delete lockKey
ELSE:
    do not delete
~~~

Checking the value and deleting must occur in one **atomic** operation. Two separate commands `GET` then `DEL` have a race:

~~~text
A GET -> randomA.
Lock expires.
B SET -> randomB.
A DEL -> deletes B's lock.
~~~

Yet **compare-and-delete only protects lock release**; it does not protect destination data from stale writes after lease expiry.

## 26. Queue Visibility Timeouts Are Also a Form of Lease Contract

A message queue can temporarily hide a message from other workers for a configured period. However, never infer:

~~~text
Message delivered at most once
AND
external business effect applied exactly once.
~~~

Example:

~~~text
T0: Worker A receives message M.
T1: A processes slowly.
T2: Visibility timeout expires.
T3: Worker B also receives message M.
T4: B processes and commits.
T5: A resumes and also tries to commit.
~~~

A queue contract may **allow redelivery**, which aids recovery while requiring consumers to be idempotent. Extending visibility can improve liveness and reduce duplicate attempts, yet it cannot replace destination-side guards.

### 26.1. What to Check in Queue Docs

- Visibility/ack timeouts and extension semantics.
- Delivery guarantees and redelivery conditions.
- Ordering scope: global queue or per-partition/message group?
- Retry/redrive/dead-letter behavior.
- Message retention and duplicate detection windows.
- Can a lost ack response cause replay?
- Are actions outside the queue protected by any transaction?

### 26.2. Broker Ordering Is Not Always Commit Ordering

A broker may deliver A before B, yet worker A pauses and worker B commits first. If business invariants depend on commit order, use **sequence/version/fencing or serialized processing**, not delivery order alone.

## 27. Drivers/SDKs Are Part of the Contract Too

Even when the database contract is clear, a client SDK may:

- Automatically retry certain commands.
- Switch hosts/coordinators after failover.
- Cancel the client-side request while the server keeps executing.
- Route replica reads dynamically based on topology.
- Normalize or collapse error codes.
- Enforce timeouts different from business deadlines.

### 27.1. Driver-Specific Checklist

1. **Which error classes** does the SDK retry?
2. Do retries preserve the same transaction/request ID?
3. Are commands idempotent across every enabled retry path?
4. Can connection resets occur **after commit**?
5. Does a client deadline actually cancel execution on the server?
6. Which errors are guaranteed no-op vs. unknown?
7. How does the driver select primaries/replicas during topology changes?
8. Can release/lease methods be retried by the SDK?

### 27.2. Retry Amplification

Suppose:

~~~text
Logical operations/s = 10,000
Average attempts per operation = 1.25
~~~

\[
\text{RPC attempts/s} = 10000\times1.25=12500
\]

Retries amplify load during incidents. You need **bounded retries, overall deadlines, exponential backoff, and jitter**, yet those only control load; **retry safety** still depends on idempotency and outcome verification.

### 27.3. Multi-Layer Retries

~~~text
Gateway retries 3 times
  -> Service SDK retries 3 times
     -> Coordinator may retry 2 times
~~~

Never allow each layer to retry independently without coordination. Define the **layer owning retries**, a shared attempt budget, and a logical operation ID spanning all layers.

## 28. Plausible-Sounding Claims Without Evidence

| Statement | Flaw | Evidence to check |
| --- | --- | --- |
| “The lock key exists, so I am the owner.” | Key may already belong to another session | Token/lease authority at commit |
| “Renew was sent, so the lease holds.” | Renew may fail or lose response | Renew outcome |
| “With the lock held, no other worker can write.” | Stale worker after expiry | Fencing at destination |
| “Primary ACK means data cannot be lost.” | Depends on durability/replication | Write concern/failover docs |
| “One replica has the update, so all replicas see it.” | Replication lag | Read contract |
| “Single-item CAS suffices for multiple services.” | External side effects | Transaction boundaries |
| “TTL expiry means deleted at that exact instant.” | Cleanup can be asynchronous | TTL semantics |
| “Timeout proves it did not commit.” | Response may be lost | Outcome lookup |
| “FIFO broker means DB commits are FIFO.” | Workers can execute out of order | Commit ordering |
| “Election picked a leader, so old processes stop.” | Zombie workers may keep running | Term/fencing |
| “`R+W>N` suffices to make every write linearizable.” | Overlap alone is not a full protocol | Read/write algorithm |
| “Three replicas survive every partition.” | Quorum/failure domains | Fault model |
| “100 passing tests prove it can never fail.” | Does not cover all schedules | Contract + model + tests |

## 29. Practice: Analyzing a Flawed Design

Suppose a teammate explains:

> “I use a TTL key in Redis to block two workers. The worker holding the lock reads data, calls the payment provider, updates the database, and runs `DEL` in `finally`. On network errors, it retries until it succeeds.”

Assumptions to flag:

1. Which atomic command actually performs the acquire?
2. What will a worker do if it pauses longer than the TTL?
3. Could `DEL` delete a newer holder's lock?
4. How can Redis failover affect lock state under this topology?
5. Does the payment API accept an idempotency key?
6. If payment succeeds but the DB write times out, which state is accurate?
7. If the DB write commits but the response is lost, will retries cause duplicate effects?
8. Could a conditional write and operation ledger replace the external lock?
9. If a lease is still needed, does the destination enforce a fencing guard?
10. **Where** is the business invariant verified beyond the lock service itself?

### 29.1. A Recoverable Workflow

~~~text
1. Client sends logicalOperationId.
2. Service records durable intent using conditional/transaction API.
3. Worker claims job via documented protocol.
4. External call passes provider idempotency key.
5. Persist outcome via conditional state transition.
6. If outcome is unknown, query provider/source.
7. Use outbox to publish events after source commit.
8. Downstream consumers deduplicate if delivery can repeat.
~~~

A lock may still be useful to reduce redundant computation, but it is **never the sole proof of safety for the entire workflow**.

## 30. Lab: Testing Lease Contracts and Stale Workers Safely

A design may look fine under normal conditions yet fail when a process pauses, a lease expires, or a response is lost. This lab requires an **isolated test environment, synthetic data, and reversible fault injection**.

### 30.1. Define What Needs to Be Proven

Example:

~~~yaml
experiment: stale-holder-fencing
businessKey: "invoice/tenant-a/2026-11"
initialState: "NEW"
workers:
  - "A"
  - "B"
leaseDurationSeconds: 30
fault:
  kind: "pause worker A longer than lease"
guaranteesToVerify:
  - "at most one FINAL invoice"
  - "stale A cannot overwrite accepted result from B"
  - "duplicate operationId does not cause duplicate business effect"
capture:
  - "leaseId and fencingEpoch"
  - "attemptId and logicalOperationId"
  - "invoke/response time"
  - "mutation result and document version"
  - "destination-side rejection reason"
~~~

This is a **plan template**, not a direct configuration for a specific fault-injection tool.

### 30.2. Case A — Stale Holder After Pause

1. A acquires lease, receiving generation 71.
2. A reads input and starts computing.
3. Pause A longer than the TTL.
4. Let B acquire generation 72 and commit a result.
5. Resume A and have it actually try sending a write with generation 71.
6. Verify whether **the destination rejected** A.
7. Inspect the FINAL state, version, and audit log.

If you only verify that “A failed to re-acquire the lock” without testing a **stale-holder write to the destination**, the test misses the core bug.

### 30.3. Case B — Lost Response After Commit

1. Have A send a mutation with logicalOperationId `op-42`.
2. Server commits successfully.
3. Fault injection drops the response.
4. Client times out.
5. Retry with the same `op-42` as designed.
6. Verify only **one business effect** occurred and the outcome can be re-verified.

Do not change the ID when retrying the same intent. If the same ID arrives with a different payload, the application should detect a conflict per its contract.

### 30.4. Case C — Release After Expiry

1. A acquires value tokenA.
2. Pause A until the lock expires.
3. B acquires tokenB.
4. A resumes and calls release.
5. Verify **B's lock still exists and remains protected**.

If `DEL` deletes B's lock, compare-and-delete was not implemented properly.

### 30.5. Case D — Coordination Store Failover

1. Acquire a lock or conditional ownership record.
2. Fault a node/leader according to the test topology.
3. Observe leader election/failover and ownership state.
4. Have another worker attempt acquire.
5. Check what the product contract allows and whether invariants hold.

**Do not conclude a product violated its contract** if the application used weaker settings than required by the docs. Always tie results to version, deployment mode, and durability/consistency configuration.

### 30.6. Case E — Network Partition

1. Split the network into majority/minority sides (if the protocol uses quorums).
2. Send acquire/renew/write calls from both sides.
3. Record responses, timeouts, and epochs/terms.
4. Check whether the side lacking authority is rejected for strong operations.
5. Heal the network, then reconcile journals and business state.

What matters is proving that **two owners are never simultaneously recognized to commit conflicting side effects**, not that “every node returns HTTP 200 during a split.”

### 30.7. Case F — Queue Redelivery

1. Worker A receives a message without acking yet.
2. Pause A past the visibility timeout.
3. Worker B receives the redelivered message and executes the side effect.
4. A resumes and also attempts the side effect.
5. Verify the idempotent consumer and destination guard.

## 31. Storing Execution History to Separate Evidence From Guesswork

A useful test log entry:

~~~json
{
  "logicalOperationId": "op-42",
  "attemptId": "op-42-2",
  "businessKey": "invoice/tenant-a/2026-11",
  "workerId": "B",
  "leaseId": "lease-901",
  "ownerGeneration": 72,
  "expectedDocumentVersion": 17,
  "consistencyMode": "configured-mode",
  "writeAcknowledgment": "configured-ack",
  "invokedAt": "2026-11-14T12:00:34.010Z",
  "completedAt": "2026-11-14T12:00:34.060Z",
  "outcome": "COMMITTED",
  "resultDocumentVersion": 18
}
~~~

Each attempt should log only directly observed facts—never attach `committed=true` when the client only observed a timeout.

### 31.1. Do Not Confuse Timestamps Across Nodes

Node A being 200 ms fast and B being 150 ms slow can make wall-clock log order contradict **causal order**. Use:

- Request/attempt IDs.
- Server commit sequences/terms/revisions when provided by the engine.
- Trace spans and causal edges.
- Monotonic durations within each process.
- Clock uncertainty or synchronization evidence when comparing times across nodes.

Never compare `System.nanoTime()` across two JVMs as an absolute clock.

### 31.2. Classifying Outcomes

| Outcome | When to use |
| --- | --- |
| `COMMITTED` | Confirmed per write/commit contract |
| `REJECTED_NO_APPLY` | API guarantees condition rejected before mutation |
| `CONFLICT` | Business/conditional predicate failed |
| `UNKNOWN` | Timeout/lost response, commit unverified |
| `PENDING` | Application recorded intent but not yet finished |
| `COMPENSATED` | Side effect occurred and compensation ran |

A timed-out `write` must never be labeled `REJECTED_NO_APPLY`.

### 31.3. Sensitive Data Logging Policy

Do not log secret tokens, raw payment credentials, or full invoice contents unnecessarily. Logs should record **operation IDs, appropriately masked/hashed business keys, versions, and statuses**. Fencing tokens are coordination data yet may still reveal topology/sequences; apply controlled access.

## 32. Verify Three Separate Layers of Guarantees

A locking or coordination design must be checked at three layers:

### Layer 1 — Coordination Correctness

Ask:

~~~text
Can two different owners both legitimately acquire
the same lock under the supported failure model?
~~~

This is the contract scope of the lock/election/lease/transaction store. CAS/leader protocols must be verified per version and topology.

### Layer 2 — Destination Correctness

Ask:

~~~text
If an old owner continues running,
can its side effect overwrite a newer accepted state?
~~~

Requires fencing, conditional updates, or unique keys at the destination—or an equivalent mechanism protecting the business invariant.

### Layer 3 — End-to-End Workflow Correctness

Ask:

~~~text
What if DB commit succeeds but response is lost?
What if payment succeeds before DB transaction fails?
What if message is redelivered?
~~~

Requires request IDs, idempotency, outbox/inbox, recovery, and reconciliation. **A design can pass Layer 1 and still fail Layer 2 or Layer 3.**

## 33. Pre-Lock Design Checklist

1. **What is the invariant?** One FINAL record, one payment, or one leader?
2. Can it be protected by a **conditional write/unique key** directly at the source?
3. Under which **topology/replication/consistency** setup is the lock service deployed?
4. Is the acquire API atomic over the **right scope**?
5. Which **clock/rules** govern lease issuance and expiration?
6. Can a worker **pause longer than the TTL**?
7. On renewal failure/timeout, does the worker know it lost authority?
8. Does release **check the owner token atomically**?
9. Which token establishes **generation order** across owner changes?
10. Does the destination **enforce fencing at commit**?
11. Is there any gap allowing a new owner to write before an old owner stops?
12. Do **quorum/term/election** protect during network splits?
13. Does ACK/durability match requirements during failover?
14. Is the read path fresh enough to inform write decisions?
15. Which operations does the SDK automatically retry?
16. Are timeouts classified as **UNKNOWN**?
17. Is the dedup ledger persisted atomically/durably with the business effect?
18. Does the invariant span **multiple items/shards/regions/services**?
19. If using queues, what are the delivery/visibility/ordering contracts?
20. Have you tested pauses, failover, partitions, duplicate deliveries, and lost responses?
21. Have you saved **official doc links/section names/versions** for each claim?
22. When upgrading products or changing topology, who owns **re-reviewing the contract**?

## 34. Exercises

### Exercise 1 — Reading Guarantees With the Right Scope

A hypothetical doc states: “Atomic conditional update on a single item.”

1. Does this prove a two-item transaction?
2. Does it ensure an external HTTP payment commits together with the DB?
3. If the client times out, can you be sure the condition did not apply?
4. What follow-up questions are needed regarding regions and write ACKs?

### Exercise 2 — Leases and Pauses

A holds a 30-second lease and pauses for 45 seconds. B acquires a new lease and writes successfully. Afterward, A resumes.

- Could the lock service have operated correctly?
- If A overwrites B, which layer has the bug?
- Where must fencing tokens be issued and checked?
- Is checking `stillOwnLock` before writing sufficient?

### Exercise 3 — Fencing Only via maxSeenToken

The destination has `maxSeenEpoch=70`. A's lease for generation 71 expired, and B just received generation 72 without writing yet. A sends a write with token 71.

1. Can a guard `token < maxSeenEpoch` still accept A?
2. If the invariant forbids any write from A once B acquires, where is a stronger protocol needed?
3. Contrast this with the schedule where B wrote token 72 before A.

### Exercise 4 — Compare-and-Delete

With a Redis lock value tokenA, A pauses past TTL and B acquires with tokenB.

- Why is A running `DEL lockKey` wrong?
- Give an atomic compare-and-delete command/script.
- Does compare-and-delete prevent A from writing to another database?
- Must renewals also verify the token?

### Exercise 5 — Conditional Updates Instead of Locks

Two workers both try to transition an Invoice from NEW to FINAL, both having read version 17.

1. What predicates should the CAS command include?
2. One worker wins and the other gets a conflict; is that a failure?
3. If the invoice does not exist yet, how should unique keys/conditional creates be used?
4. If invoices live in a sharded collection, what uniqueness scope must be verified?

### Exercise 6 — DynamoDB TTL

A team plans to use a TTL attribute as a lease to reserve stock.

- Is TTL deletion guaranteed at the exact expiration second?
- How do you use conditional expressions instead of waiting for background deletion?
- When two regions accept writes, which contract must be read?
- If a conditional update times out, how should it be handled?

### Exercise 7 — Cassandra LWT

Two clients update the same partition:

~~~sql
UPDATE invoices
SET status = 'FINAL'
WHERE tenant_id = 'tenant-a'
  AND invoice_period = '2026-11'
IF status = 'NEW';
~~~

- Why does `IF` differ from a regular `UPDATE`?
- Which `SERIAL`/`LOCAL_SERIAL` settings and topologies must be inspected?
- What remains unguaranteed for an external API?
- Should you blindly retry if the response times out?

### Exercise 8 — MongoDB Write Concern

A worker receives an ACK and the primary crashes immediately afterward.

- Why must you know the write concern/durability config?
- Can secondary reads observe stale data?
- Does single-document atomicity prove durability under all configs?
- Do two-document transactions share the same contract as single-document updates?

### Exercise 9 — etcd Leases and Watches

Worker A holds a key attached to a lease; a long network disconnect expires the session/lease; B takes over.

1. Does a watch event automatically stop process A?
2. Which revision/term can supply generation information?
3. If the watch disconnects or history compacts, how does the client recover state?
4. Does the destination still need to block stale A?

### Exercise 10 — ZooKeeper Ephemeral Sequential

A leader election/lock recipe uses ephemeral sequential znodes.

- What happens when the session expires?
- Why can an old worker keep running after its znode disappears?
- Sequence numbers order waiters, yet are they sufficient for external fencing?
- On disconnect followed by reconnect, how must state be re-read?

### Exercise 11 — Redis Replication/Failover

A client uses `SET NX PX` on Redis with replication and failover.

1. What is atomic within the command on one instance?
2. What more must be read in replication/failover docs?
3. Does `WAIT` prove a consensus lock?
4. If the goal is a single FINAL invoice, can the DB protect it directly?

### Exercise 12 — Unknown Outcomes and Retries

A client sends `capturePayment(op-42)`; the payment provider completes it, but the response is lost.

- Why does a timeout not prove failure?
- Which token must the retry preserve?
- Which API/logs should verify the outcome?
- If the provider lacks idempotency support, what risks and reconciliation steps exist?

### Exercise 13 — Queue Redelivery

Message M is received by A, A pauses past the visibility timeout, and B receives M.

1. Does the queue contract allow this?
2. If both A and B invoke an external side effect, what invariant is needed?
3. Does a visibility heartbeat replace fencing?
4. Where should the dedup ledger live?

### Exercise 14 — Evidence Table

Build a table for your chosen product covering:

~~~text
Product/version/driver
Operation and scope
Required guarantee
Official docs section
Configuration
Failure assumptions
What the docs do NOT guarantee
Fallback
Test scenario
~~~

Fill in at least five claims covering atomicity, availability/failover, durability, leases, and retries. Do not rely on a single blog post as a source.

### Exercise 15 — Real-World Design Review

A system runs a daily promotion calculation batch:

~~~text
4 worker instances
Multiple AZs
Batch execution: 2–5 minutes
Database stores final discount results
External email provider sends notification
Network can partition for 60 seconds
~~~

Propose:

1. Which business invariants take priority?
2. Is a lock/lease or conditional finalization needed?
3. If a lease is needed, how should renewal and fencing work?
4. When worker A pauses longer than the lease and resumes, what bugs could it trigger?
5. If email sends successfully but the DB response is lost, how do you reconcile?
6. Which products' official documentation must be read?
7. Which faults should be injected in tests?
8. How should latency SLOs, duplicate side effects, and recovery be measured?

## 35. Complete Design Review Output Template

A summary can be structured as:

~~~yaml
design: "invoice finalization"
invariant:
  - "at most one FINAL invoice per tenant-period"
  - "same logicalOperationId cannot produce duplicate effect"
  - "old owner cannot overwrite newer accepted result"
technology:
  databaseVersion: "pinned release"
  driverVersion: "pinned release"
  deploymentMode: "documented topology"
  consistencyConfiguration: "explicit"
productGuarantees:
  - claim: "conditional update of one item is atomic"
    scope: "one authoritative document"
    source: "official API section + version"
  - claim: "configured write ACK has documented durability"
    scope: "selected deployment mode"
    source: "official replication section + version"
notAssumed:
  - "lease expiry forcibly stops a paused worker"
  - "network timeout means no commit"
  - "external payment is in the DB transaction"
applicationSafeguards:
  - "unique business key"
  - "conditional finalization/version"
  - "operation ID and durable outcome lookup"
  - "fencing where external ownership applies"
  - "outbox and reconciliation"
failureTests:
  - "two concurrent finalizations"
  - "pause past lease duration"
  - "lost response after commit"
  - "leader failover / network partition"
  - "duplicate message delivery"
reviewTriggers:
  - "product/driver upgrade"
  - "region/topology or consistency setting change"
  - "new external side effect"
~~~

This is a **report template**; every claim in a real document must cite a specific official source and be evaluated against the running version and configuration.

## Conclusion

Before creating a distributed lock, electing a leader, or using leases, CAS, TTLs, or message queues to coordinate work, **read the product's protocol contract** and verify it against the business invariant you need to protect.

Key takeaways:

- **Put invariants first, pick primitives second.** Never use a lock just because an `acquire()` API exists.
- **Every guarantee has a scope.** Single-key/document atomicity does not turn a multi-service workflow into a transaction.
- **Lease expiry does not stop an old worker.** A paused process can still resume and write to a destination.
- **Fencing must be enforced by the destination**, with clear protection bounds and owner generations.
- **CAS/unique keys can be simpler than distributed locks** when the goal is simply one valid final state at the source.
- **Timeouts do not mean uncommitted**; retries require logical operation IDs, idempotency, and outcome reconciliation.
- **Replication, leader election, durability, and read consistency are separate contracts**; never infer one from another.
- **TTL cleanup is not automatically a correct lease/lock protocol**; understand the product's exact semantics.
- **Queue redeliveries and automatic SDK retries can produce duplicate attempts**; applications must protect business effects.
- **Versions, topology, configuration, and fault models are part of the contract**, not minor details.
- **Read official sources, document both what is guaranteed and what is not**, then validate with execution histories capturing data, timing, and commit outcomes.

The right question is not “Does this product have distributed locks?”, but rather: **“What does this product actually promise for this operation, under which failures, and are the most critical invariants enforced at the right data boundaries?”**
