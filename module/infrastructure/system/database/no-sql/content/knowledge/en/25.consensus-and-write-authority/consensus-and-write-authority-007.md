# Leases, Clocks, and Timing Assumptions

In a distributed NoSQL database, a piece of data may reside on multiple replicas, yet **not every replica holds authority to decide a write**. A system needs mechanisms to establish **who holds write authority**, especially when a leader loses connectivity, the network partitions, or a node temporarily pauses and then resumes.

A **lease** is a form of **time-bounded authority grant**. For example, a coordinator grants Node A authority to process a group of keys for 30 seconds. Yet if Node A suffers a 45-second GC pause, Node B receives new authority, and A then resumes running, what prevents A from continuing to write with stale authority?

Answering that question requires understanding simultaneously:

- **Lease duration:** who grants it, who measures it, and who confirms the authority is still valid?
- **Clocks:** wall clocks, monotonic clocks, logical clocks; clock skew, drift, uncertainty.
- **Write-authority protocols:** quorums, terms, epochs, fencing, renewals, failovers.
- **Timing assumptions:** whether message delays are bounded, how long processes can pause, and how far clock rates can drift.
- **Business impact:** writes arriving late after expiry, timeouts after commit, and retries causing duplicate effects.

This topic belongs to the **Consensus and Write Authority** chapter of the **Distributed NoSQL Databases** module. This lesson uses event histories, simple mathematical models, Java examples, and operational scenarios to distinguish **data safety** from **system liveness**.

> **Core principle:** "Node A still holds a lease according to A's clock" **does not prove** A still holds write authority. Leases are safe only within the scope of **the granting protocol, verified timing assumptions, and rejection of stale operations at the actual commit boundary**.

## 1. What Is a Lease?

A **lease** is a time-bounded grant of authority or commitment. In an illustrative example:

~~~text
Resource:    order-partition-17
Grantor:     coordination quorum
Holder:      Node A
Permission:  authoritative write
Lease ID:    lease-801
Epoch:       105
Duration:    30 seconds
~~~

The holder is permitted to perform a set of operations **while the lease protocol's conditions remain valid**. Once the lease expires or authority transfers safely, the old holder must stop operations requiring that authority.

### Fields That Must Be Clarified

| Component | Question |
| --- | --- |
| Resource scope | Does authority apply to a key, partition, shard, tenant, or job? |
| Grant authority | Is one node or a quorum allowed to grant authority? |
| Holder | Which node or process actually holds authority? |
| Lease duration | From which event does the timer start? |
| Clock | Which clock measures elapsed time or absolute expiry? |
| Term/epoch | How are old vs. new authority generations distinguished? |
| Renewal | How are extensions committed? |
| Revocation | Can authority be revoked prior to expiry? |
| Fencing | Where are stale writes rejected? |

A lease differs from a permanent lock in that authority **can expire automatically under protocol-recognized time**. This aids recovery when a holder becomes unreachable, yet clocks and lease-grant state must be managed properly.

## 2. Leases Are Not Synonymous With TTLs or Transactions

Several concepts are frequently confused:

| Concept | Meaning | Does it guarantee single-writer? |
| --- | --- | --- |
| **Leader lease** | Leadership authority granted for a time window | Only if proven by the protocol |
| **TTL-based distributed lock** | Holder keeps a time-bounded lock | Insufficient without fencing/side-effect guards |
| **Cache TTL** | Cached entry may be treated as stale | No |
| **Document expiration** | Document expires via storage mechanism | No |
| **Session expiration** | Auth session is no longer valid | Not by default |
| **Election term/epoch** | Ordered leadership generation | May not depend on physical time |
| **Transaction timeout** | Wait/processing time limit | Does not decide write authority itself |

For instance, an app using a Redis TTL lock:

~~~text
SET lock:job:42 worker-A NX PX 30000
~~~

In a suitable deployment model, this command can let worker A hold a lock for 30 seconds. However, **a Redis key's TTL expiring does not automatically stop Java process A from issuing an HTTP POST to a payment provider after 30 seconds**.

Application-layer authority and acceptance at **the point of side effect** are two separate concerns.

## 3. Safety and Liveness in Write Authority

Distributed systems carry two classes of guarantees:

- **Safety:** forbidden bad states never commit—for example, two requests must never both own seat A12.
- **Liveness:** the system can keep making progress—for example, eventually electing a new leader after eligible failures.

Suppose Node A stops responding:

~~~text
Node A: current leader
Node B: follower

B misses heartbeat from A for 5s.
~~~

B cannot conclude with certainty that A is dead. A might just be partitioned, in a GC pause, experiencing an I/O stall, or dropping packets. If B unilaterally grants itself authority and writes while A is still accepting writes, safety can break.

Conversely, waiting forever for A to answer in every case would stall the cluster. **Consensus protocols** balance these needs via quorum/term rules; leases are an additional mechanism used in certain designs.

## 4. A Timeout Is Not Proof a Node Died

An RPC request that gets no reply after 3 seconds could be caused by:

1. The target node crashed before receiving the request.
2. The node received, processed, and committed it, yet the ACK was lost.
3. The request was dropped in transit.
4. The response was dropped on the return path.
5. The node is paused or overloaded.
6. The network path is partitioned in one or both directions.

In an **asynchronous** model, there is no guaranteed bound on processing or message delivery time. A very slow node cannot be distinguished from a dead node using any finite timeout alone.

### What Are Timeouts Useful For?

Timeouts help with:

- Triggering elections or retries.
- Returning bounded-wait errors to clients.
- Detecting operational anomalies.
- Shifting routing away from an unhealthy-looking endpoint.

Yet they are **insufficient to grant conflicting write authority** unless prior authority has been invalidated per protocol.

## 5. Wall Clocks: Calendar Time

A wall clock returns timestamps such as:

~~~text
2026-11-14T09:30:00.000Z
~~~

Typically used for audits, billing dates, contract deadlines, or UTC event times. In Java, `System.currentTimeMillis()` returns calendar epoch time.

However, wall clocks can:

- Jump forward or backward due to time synchronization.
- Be affected by hypervisor/virtualization settings.
- Fail to advance uniformly with real time.
- Become ambiguous if represented in local time without timezones/offsets during DST transitions.

### Bug When Measuring Lease Duration With Wall Time

~~~java
long expiresAt =
        System.currentTimeMillis() + 30_000L;

if (System.currentTimeMillis() < expiresAt) {
    performWrite();
}
~~~

If the wall clock is **stepped backward by 60 seconds**, the comparison can report the lease is still active even after more than 30 real seconds elapsed. If stepped forward, the lease may be marked expired prematurely.

**Measuring local elapsed time with a wall clock is vulnerable to unexpected jumps.**

## 6. Monotonic Clocks: Measuring Elapsed Time

A monotonic time source is designed so readings within its supported scope **never step backward due to calendar-time adjustments**, making it suitable for local durations and deadlines.

Java commonly uses:

~~~java
long startNanos = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - startNanos;
~~~

`System.nanoTime()` is not a UTC timestamp; its origin is arbitrary. Use it only to compute differences within **the same JVM's lifetime**—never compare `nanoTime` values across two machines directly.

### Two Things Monotonic Clocks Do Not Guarantee

1. That clocks on A and B run at **the exact same real-time rate**.
2. That clocks share identical semantics across OS/VM suspends, host migrations, or process restarts.

**Monotonic clocks eliminate one class of elapsed-time bugs; they do not automatically make distributed leases safe.**

## 7. Logical Clocks Differ from Physical Clocks

Common logical time mechanisms:

- **Lamport clocks:** counters reflecting happens-before ordering under protocol rules.
- **Vector clocks:** track certain causal vs. concurrent relationships.
- **Hybrid Logical Clocks (HLC):** combine physical time components with logical ordering in a specific model.

Example:

~~~text
Event A: logical timestamp 100
Event B: logical timestamp 101
~~~

This does not mean the two events occurred 1 real millisecond apart.

An HLC may be represented as:

~~~text
(physical_millis, logical_counter)
~~~

Yet an advancing logical counter **does not prove 30 real seconds of a lease elapsed**. Never use logical versions/timestamps as a substitute for expiry mechanisms analyzed with clock uncertainty.

## 8. Offset, Skew, Drift, and Uncertainty

**Clock offset:** difference between a clock and a reference time at an instant.

~~~text
Reference: 12:00:00.000
Clock A:   12:00:00.100
Offset A: +100 ms
~~~

**Clock skew:** difference between two clocks, e.g., A is 150 ms ahead of B.

**Clock drift / rate error:** rate at which a clock runs slightly faster or slower than real time.

**Clock uncertainty:** error interval within which the system has grounds to trust real time lies, e.g., `[earliest,latest]`.

| Term | Question |
| --- | --- |
| Offset | How far is the clock from the reference right now? |
| Skew | How far apart are Clock A and Clock B? |
| Drift | How much does clock rate err over time? |
| Uncertainty | What error bound is guaranteed/estimated? |

**Small skew at time `t` does not guarantee small skew forever.** If clock rates differ, error accumulates whenever synchronization drops.

## 9. Calculating Drift in ppm

If a clock has a maximum rate error of 100 ppm:

\[
100\,\mathrm{ppm}=100\times10^{-6}=0.0001
\]

Over 3,600 real seconds, the maximum **one-way** elapsed error under that assumption is:

\[
3600\times0.0001=0.36\ \mathrm{seconds}
\]

Two clocks drifting in opposite directions can diverge by more than a single clock's drift against real time.

**The 100 ppm number is purely an illustrative assumption**, not a bound guaranteed by Java, NTP, or every VM. When relying on a bound to prove a lease safe, specify:

- What provides the bound.
- Hardware/OS/time-source scope.
- How bound violations are monitored.
- Fail-closed behavior when the bound can no longer be trusted.

## 10. Why Can Two Monotonic Clocks Still Cause Leases to Overlap?

Suppose the coordinator and holder both count 30 seconds on monotonic clocks, yet:

~~~text
Grantor clock: slightly faster than real time.
Holder clock:  slightly slower than real time.
~~~

The grantor reaches 30 local units **earlier** than the holder. If the grantor then grants new authority to B while A still thinks its old lease has not expired, the two grants overlap:

~~~text
Real time ─────────────────────────────────────────>

Grantor:  [--- lease A ---] [--- lease B ---]
Holder A: [--------- thinks lease A valid --------]
~~~

This bug **does not require any clock to step backward**. Differing clock rates without a safety margin suffice.

### Takeaway

A serious lease protocol must specify **drift bounds**, when duration measurement starts, grant/renewal semantics, quorums, and fencing. You cannot just say "we used monotonic clocks, so we're good."

## 11. Timing Models: Synchronous, Asynchronous, Partially Synchronous

### Synchronous Model

Known, guaranteed upper bounds exist on message delay and processing time. Such bounds enable deadline proofs, yet rarely describe every real fault in a cloud cluster.

### Asynchronous Model

Assumes no known finite bounds on message delay or process speed. Timeouts cannot reliably distinguish crashed nodes from slow nodes.

The FLP result highlights termination limits for deterministic consensus in asynchronous environments when even one process may crash. **It does not mean real systems cannot use consensus**; real deployments add liveness conditions, failure detectors, or partial synchrony.

### Partial Synchrony

The system may experience arbitrarily slow periods, yet after some point becomes stable enough for nodes to communicate and make progress per protocol.

Consensus **safety** is typically designed not to rely on "network must stay under 50 ms." **Liveness** may require sufficiently stable connectivity, reachable quorums, and properly tuned timers.

## 12. Leader Election, Terms, and Leases Are Not the Same

~~~text
Election:
  Which node is elected leader?

Term / epoch:
  Which coordination term/version is currently valid?

Lease:
  What time-bounded authority was granted under which protocol?
~~~

A consensus algorithm can use election terms and quorums to preserve log/commit safety **without relying on accurate physical clocks**. Another implementation may add **leader leases for fast reads** or optimizations proven under explicit clock assumptions.

### Example

~~~text
T0: A leader, term=7.
T1: A isolated from majority.
T2: B/C elect leader B, term=8.
T3: A restores network and receives a stale write.
~~~

If A applies writes without checking terms/authority, correctness is at risk. Authority checks are required on the commit path, not just local heartbeats.

## 13. Split-Brain and Stale Write Authority

A simple timeline:

~~~text
T=0s:  A receives 30s lease.
T=10s: A hits GC pause.
T=20s: B is granted new lease because "A is unresponsive".
T=25s: B performs write.
T=45s: A wakes up and performs write.
~~~

If B is granted authority **before A's grant is guaranteed invalid** and the system lacks fencing, both can produce conflicting effects.

### The Danger of "Missed Heartbeat"

Missing heartbeats do not necessarily mean:

- A stopped running.
- A finished all writes already in flight on the network.
- A received revocation notice.
- A will not resume after a pause.

**Lease expiration and leader replacement must be coordinated by a protocol ensuring two conflicting authorities cannot both be valid.**

## 14. Absolute Deadlines Across Hosts Require a Clock Contract

Suppose a grantor returns:

~~~json
{
  "resource": "partition-17",
  "expiresAtMillis": 1900000030000,
  "epoch": 42
}
~~~

The holder compares `expiresAtMillis` against its own clock. If the holder's clock lags the grantor's by 5 seconds, it may think the lease stays valid too long.

Never compare absolute expiry across hosts if:

- Clock offset is unbounded.
- Uncertainty/safety margins are absent.
- Grant/commit start times are undefined.

**Synchronized calendar time is useful for audits and many expiry contracts, yet does not automatically provide perfect equivalence across machines.**

## 15. Conservative Duration Model With Drift Bounds

Consider an **educational** model with very specific assumptions:

1. Both holder and grantor clocks are monotonic and run at rates within `[1-\rho,1+\rho]` relative to real time.
2. The holder starts counting **before or at the moment** it sends the grant request.
3. The grantor starts counting duration **no earlier than when it receives** the request.
4. The grantor honors the grant for at least `D` **grantor-clock** units and issues no conflicting grant before it expires.
5. The holder operates only while holding a valid grant.
6. Grant/epoch state survives reboots, and no other grantor overrides authority.

Then the holder can self-expire early at a local elapsed threshold:

\[
H=D\frac{1-\rho}{1+\rho}
\]

Why:

- If the holder runs at its slowest rate `1-\rho`, it reaches `H` no later than `H/(1-\rho)=D/(1+\rho)` real seconds from start.
- If the grantor runs at its fastest rate `1+\rho`, the grantor cannot reach `D` before `D/(1+\rho)` real seconds from grant.
- Since the holder started counting before the grantor, the holder stops **no later than** the earliest real time the grantor could expire.

With `D=30` and `\rho=0.0001`:

\[
H=30\frac{0.9999}{1.0001}
\approx29.9940006\ \mathrm{seconds}
\]

### Crucial Limitations

This **is not a complete distributed lock algorithm**. It does not account for:

- Multiple grantors/quorums issuing leases safely.
- Delayed grant/renewal responses.
- Process/VM suspends violating the drift bound.
- Grantor reboots losing state.
- Holder sending a write before expiry whose packet arrives after expiry.
- External side effects outside the database accepting a stale holder.

Never ship production systems built on `H` and two timers alone. Real lease systems also require **consensus, ordered authority issuance, and fencing**.

## 16. A Write Sent Before Expiry Can Still Commit Afterward

~~~text
T0: A holds lease, sends write W.
T1: Network delay holds packet W.
T2: A's lease expires.
T3: B receives new authority.
T4: A's write W reaches resource.
~~~

Checking `leaseValid()` on A before sending the request **is insufficient**. A packet that already left A can arrive and be processed long after A's authority expired.

**Send time and commit time are two different instants.** The resource or commit authority must verify valid authority per protocol when applying the side effect.

## 17. Fencing Tokens: Generation Stamps for Write Authority

A **fencing token** is an ordered number/version that increases across valid authority grants.

~~~text
Owner A: epoch=41
Owner B: epoch=42

Resource has installed current epoch=42:
  write(epoch=41) → REJECT
  write(epoch=42) → ACCEPT if data preconditions are valid
~~~

Tokens must be minted by a **trusted authoritative source**, not:

~~~java
long fencingToken = System.currentTimeMillis();
~~~

Skewed clocks, backward steps, or identical timestamps can violate order. A coordinator/consensus-backed revision or protocol-committed generation is the standard approach.

### Fencing Must Take Effect Where Writes Actually Happen

A service might log `epoch=42`, yet if the target datastore never checks the epoch, a stale holder can still write.

Likewise, a DB leader fence does not automatically fence:

- Payment gateways.
- Email/notification providers.
- Object storage.
- External devices or third-party systems.

Separate **conditional writes, idempotency, transactional outboxes, or dedicated side-effect guards** are required.

## 18. Subtle Trap: Remembering Only the Highest Token Seen Is Not Always Enough

Consider:

~~~text
T0: Coordinator grants epoch 42 to B.
T1: Resource X does not yet know epoch 42.
T2: A's stale epoch-41 write reaches X.
T3: X only knows maxSeen=41, accepts write.
T4: B's epoch-42 write only now reaches X.
~~~

If the requirement is that **no write from A commits after B has been granted authority**, a "highest token seen at the resource" filter **is insufficient** unless granting and installing authority at the resource are synchronized properly.

The protocol must define:

1. What event marks epoch 42 effective at the resource?
2. How does the resource check current authority?
3. May B write only after epoch 42's fence is genuinely installed?
4. Is there a transaction/consensus boundary protecting handoff and writes?

**Fencing tokens are useful only inside a protocol with explicit ordering across issuance, installation, and enforcement.**

## 19. Quorum Leases Need Intersecting Granting Sets

A cluster has 5 grantors:

~~~text
N1 N2 N3 N4 N5
Majority quorum = 3
~~~

Any two sets of three grantors share at least one member:

~~~text
Q_A = {N1,N2,N3}
Q_B = {N3,N4,N5}
Intersection = {N3}
~~~

If each grantor refuses to issue **two active conflicting leases** and expiry/recovery rules hold, the intersecting member helps prevent two holders from owning authority through two quorums.

### "Having Majority ACKs" Is Still Not Enough

You must specify:

- What **grant** does the ACK confirm, and in which term?
- Which clock does the grantor use and how is expiry computed?
- Does grant state survive crashes?
- How are duplicate or out-of-order renewal requests handled?
- When membership changes, does quorum intersection still hold?
- Does the holder act only after collecting genuine grants rather than just sending requests?

Quorum intersection is **part of the proof**, not the entire protocol.

## 20. Leader Leases and Consensus Are Not Identical

A consensus algorithm can use terms, log matching, leader election, and majority commits to protect safety. Clocks/timeouts serve to **trigger elections and restore progress**, not necessarily to guarantee log safety.

Some implementations add **leader leases** to:

- Optimize local strong reads while holding authority.
- Reduce quorum round trips on the read path.
- Curb election churn during normal operation.

When adding a lease optimization, prove the **clock assumptions and failover conditions**. Never claim "every Raft deployment needs precise NTP to keep log safety" or "having terms removes the need for fencing external side effects."

### Safety vs. Liveness

| Property | Example |
| --- | --- |
| Safety | Two leaders cannot commit conflicting histories against protocol |
| Liveness | When a majority is reachable long enough, the system eventually serves writes |
| Performance | Leader reads can save a round trip via a valid lease |

These three properties relate to each other, yet none replaces the others.

## 21. Read Leases Differ from Write Authority

Suppose A is allowed to serve strong reads from local state during a **leader lease** per protocol:

~~~text
Client → A → read(x)
~~~

If A loses majority connectivity, its lease expires, and B commits a new value, A must never keep returning stale values as a **linearizable read**.

### Counterexample History

~~~text
Initial x=0

B: write(x,1) → OK
A: read(x)    → 0  (started after B's write completed)
~~~

If A's read is promised linearizable and no other writes occurred, this history violates real-time ordering.

Read paths can:

- Use read-index/quorum checks per protocol.
- Serve local strong reads only while a leader lease is provably valid under assumptions.
- Wait for replicas to catch up.
- Return stale reads **under a distinct contract** if business rules allow.

**Authority to optimize reads does not automatically grant authority to execute arbitrary external writes.**

## 22. Renewals: Sending a Request Does Not Mean Renewed

Suppose a 30-second lease sends a renewal with 10 seconds remaining.

~~~text
T0: Holder sends renew.
T1: Grantor may or may not receive it.
T2: ACK may be lost or arrive late.
T3: Old lease may expire.
~~~

The holder **must not self-extend** merely because it sent a request.

A typical policy requires:

- Sending renewals early enough with a safety margin.
- Treating the lease as extended only after a valid ACK/commit matching term/lease ID.
- If renewal success is uncertain, **stopping authoritative work before conservative expiry**.
- Handling late renewal replies via a state machine.

### Late Renewal Reply

~~~text
A: renew(term 10) sent
Lease A expires
B: granted term 11
A: delayed ACK for old term arrives
~~~

An old ACK must never "resurrect" A's authority if authority already changed and the renewal is invalid. Bind renewals to epoch/grant identity and commit order.

## 23. Lease Duration Affects Failover

Too short a lease:

- Frequent renewals.
- High risk of renewal timeouts/false expirations during jitter or GC.
- Leadership churn and lower throughput.

Too long a lease:

- In some protocols, new authority must wait for old authority to expire.
- Slower failovers.
- Hung holders retain nominal authority longer.

A value like "30 seconds" is not universally right. Choose lease durations based on:

- Clock and network bounds/assumptions.
- Liveness/failover SLOs.
- Observed GC/pause times (without treating p99 as an absolute upper bound).
- Renewal overhead.
- Business risk if a stale holder writes late.

**No finite TTL stops an arbitrarily long pause if the target resource lacks an authority check.**

## 24. GC Pauses: Checked and Then Preempted Immediately After

Consider:

~~~java
if (leaseValid()) {
    // 45-second stop-the-world GC pause here.
    performExternalWrite();
}
~~~

If the lease lasts 30 seconds and the holder pauses for 45 seconds, `performExternalWrite()` runs after authority expired. This is a classic **time-of-check/time-of-use (TOCTOU)** bug.

Adding another check right before writing still does not fully solve it, because the process can pause **right after the final check** or the packet can stall in transit.

### Safeguards

- Conditional updates/CAS at the storage boundary.
- Epoch/fencing at the write target.
- Deduplication/idempotency for external APIs.
- Revalidation after abnormal pauses.
- Authoritative commit paths protecting invariants.

## 25. Suspends, Restarts, and Lost Lease State

### VM Suspends

A VM can sleep and resume later. Each OS/hypervisor monotonic time source has **different rules for suspended intervals**. Never assume every clock counts suspended seconds identically.

When a holder resumes, safe designs **revalidate** authority or fail closed if clock assumptions can no longer be proven.

### Grantor Restarts

~~~text
T0: Grantor grants A lease until deadline X.
T1: Grantor crashes.
T2: Grantor restarts yet forgets grant.
T3: Grantor grants B a conflicting lease.
~~~

If A is still running, the two grants overlap. Fixes depend on the protocol:

- Persist grant/epoch state across crashes.
- Recover from consensus state.
- Wait out a safe recovery window if prior grants cannot be known.

**Never treat a reboot as erasing leases already granted to other nodes.**

## 26. What Do NTP, chrony, and PTP Provide?

- **NTP** is a network time-synchronization protocol.
- **chrony** is widely used software for OS clock synchronization and monitoring.
- **PTP** is a protocol capable of high-precision synchronization in compatible network/hardware environments.

In production, monitor:

~~~text
clock offset
frequency correction
estimated uncertainty
last successful sync
source health
clock step or slew events
~~~

### Synchronization Does Not Mean Two Clocks Are Identical

NTP/chrony/PTP reduce divergence, yet:

- Sync can be lost.
- Offset is not guaranteed to be zero.
- Clocks can step or slew.
- Virtualization layers can affect time sources.

Thus **NTP does not replace quorums/epochs/fencing** when exclusive write authority is required.

## 27. DST, Timezones, and Leap Seconds

For calendar-based deadlines such as:

~~~text
Contract expires at 2026-12-01T00:00:00+07:00
~~~

always record explicit timezones/offsets. Local timestamps without timezones become ambiguous around DST transitions.

For elapsed lease durations, timezones and DST **should never determine duration**. Also account for leap seconds, leap smearing, and wall-clock adjustments causing hosts to represent physical time differently.

### Distinguish

- **Business expiry:** explicit UTC/calendar instant, subject to clock accuracy.
- **Local RPC timeout:** monotonic elapsed time.
- **Distributed leader lease:** elapsed/uncertainty per granting protocol and drift bounds.

Never reuse a single timestamp mechanism for all three without stating its semantics.

## 28. Physical-Time Uncertainty and TrueTime-Like APIs

Some systems represent physical time as an **interval**:

~~~text
real time ∈ [earliest, latest]
~~~

When uncertainty is bounded, transaction protocols can assign commit timestamps and **wait out the uncertainty interval** to preserve real-time ordering by design.

### TrueTime as an Example Time Contract

Systems using TrueTime-style mechanisms do more than "run better NTP"; they also provide:

- An API exposing uncertainty bounds.
- Transaction ordering rules.
- Commit/visibility conditions.
- Handling when uncertainty grows.

**Never infer that HLC, NTP, or accurate timestamps alone create strictly serializable transactions.** Timestamps are one piece of a protocol, not the entire consistency guarantee.

## 29. Is a Local Lock TTL Enough for Workflows?

A job acquires a 30-second lock:

~~~text
T0: A acquires lock.
T1: A calls external API.
T2: A suspends for 45s.
T3: TTL expires, B acquires lock.
T4: B calls API.
T5: A resumes, retries API.
~~~

If the external API lacks idempotency keys/fencing, the job can cause duplicate side effects.

Invoice-sending example:

- Locks only reduce the chance of multiple workers running concurrently.
- Stable request IDs protect repeated intent.
- Outbox/workflow state lets you inspect committed effects.
- External provider idempotency avoids issuing two invoices/emails/payments where supported.

**Single scheduler ownership does not equal exactly-once business effects.**

## 30. Epochs Do Not Replace Conditional Business Invariants

Suppose a leader holds a fresh epoch and writes:

~~~text
inventory.available = -3
~~~

If the protocol accepts it as the valid leader, the write is valid **with respect to authority**, yet still violates the **non-negative inventory** invariant.

Distinguish:

| Protection | Question |
| --- | --- |
| Leader/epoch | Who may propose/commit writes? |
| Fencing | Are stale owners rejected? |
| Conditional write/CAS | Does current state satisfy preconditions? |
| Transaction | Are multi-record changes atomic with suitable isolation? |
| Idempotency | Do retries create duplicate effects? |
| Audit | Can operation history be reconstructed? |

Never write "we have a lease, so we don't need transactions." Each mechanism addresses a different risk.

## 31. Business Example: Updating Product Prices

Two workers synchronize a price feed:

~~~text
A acquires lease(epoch=17) for feed X.
A reads price snapshot version=100.
A pauses.

B receives epoch=18.
B writes price version=102.

A wakes up, writes version=100.
~~~

If the database permits unconditional writes, the stale price overwrites the newer one. A sound design:

1. Each price record carries `sourceVersion`.
2. Target writes succeed only if the version is newer.
3. Worker epoch is verified at the commit boundary where single-owner authority applies.
4. Retries use a stable request ID.
5. Resuming workers must revalidate both authority and version.

**Valid write authority and valid payload content are two separate checks.**

## 32. Java: Simulating Wall-Clock Rollback and Monotonic Elapsed Time

The code below uses a fake clock to separate wall time from elapsed time. It is not a distributed lease implementation.

Create `LeaseClockDemo.java`:

~~~java
public final class LeaseClockDemo {

    static final class FakeClock {
        long wallMillis = 1_000_000L;
        long monotonicNanos = 0L;

        void elapseMillis(long millis) {
            wallMillis += millis;
            monotonicNanos += millis * 1_000_000L;
        }

        void stepWallClock(long deltaMillis) {
            wallMillis += deltaMillis;
        }
    }

    public static void main(String[] args) {
        FakeClock clock = new FakeClock();
        long ttlMillis = 30_000L;

        long wallExpiry = clock.wallMillis + ttlMillis;
        long monoStart = clock.monotonicNanos;

        clock.elapseMillis(20_000L);
        System.out.println("Elapsed 20s:");
        System.out.println("  wall active = "
                + (clock.wallMillis < wallExpiry));

        clock.stepWallClock(-60_000L);
        clock.elapseMillis(20_000L);

        long elapsedMillis =
                (clock.monotonicNanos - monoStart)
                / 1_000_000L;

        System.out.println("Elapsed 40s, wall stepped back:");
        System.out.println("  wall active = "
                + (clock.wallMillis < wallExpiry));
        System.out.println("  mono elapsed millis = "
                + elapsedMillis);
        System.out.println("  monotonic expired = "
                + (elapsedMillis >= ttlMillis));
    }
}
~~~

Compile and run:

~~~bash
javac LeaseClockDemo.java
java LeaseClockDemo
~~~

Expected output:

~~~text
Elapsed 20s:
  wall active = true
Elapsed 40s, wall stepped back:
  wall active = true
  mono elapsed millis = 40000
  monotonic expired = true
~~~

### Meaning

- A stepped-back calendar clock can falsely report the lease is active.
- Monotonic elapsed time in the model still tracks elapsed duration.
- This **does not prove** clocks on A and B run at the same rate, nor does it prove leader leases are safe during partitions.

## 33. Java: Fencing at the Write Boundary

Simulates a resource holding an installed **current epoch**, accepting writes only when the epoch matches. Uses `synchronized` to show check and update are atomic **within a single JVM**.

File `FencingDemo.java`:

~~~java
public final class FencingDemo {

    static final class FencedResource {
        private long currentEpoch = 0L;
        private String value = "initial";

        synchronized void installEpoch(long epoch) {
            if (epoch <= currentEpoch) {
                throw new IllegalArgumentException(
                        "Epoch must increase");
            }
            currentEpoch = epoch;
        }

        synchronized void write(long epoch, String next) {
            if (epoch != currentEpoch) {
                throw new IllegalStateException(
                        "Stale epoch: " + epoch);
            }
            value = next;
        }

        synchronized String value() {
            return value;
        }
    }

    public static void main(String[] args) {
        FencedResource store = new FencedResource();

        store.installEpoch(41L);
        store.write(41L, "from-A");

        // New generation authority installed at write point.
        store.installEpoch(42L);
        store.write(42L, "from-B");

        try {
            store.write(41L, "late-from-A");
        } catch (IllegalStateException expected) {
            System.out.println(expected.getMessage());
        }

        System.out.println(store.value());
    }
}
~~~

Run:

~~~bash
javac FencingDemo.java
java FencingDemo
~~~

Output:

~~~text
Stale epoch: 41
from-B
~~~

### Example Limitations

- `installEpoch` **must never** be callable by arbitrary clients with high numbers in a real system.
- Authority to install epochs must come from a trusted coordinator/consensus engine.
- The order **grant epoch 42 → install fence on resource → allow B to write** must be preserved. If B receives the grant before the resource installs epoch 42, A's stale write could still pass an epoch-41 guard.
- This example does not model quorums, networks, packet delays, or transactions.

The snippet illustrates only that **the resource must verify the epoch when applying writes**.

## 34. Linearizable Reads Can Be Broken by an Old Leader

History:

~~~text
Initial x=0

Leader B: write(x,1) → OK
Old leader A: read(x) → 0
~~~

If A's read starts **after** B's write returned OK, no other writes occurred, and the API promises linearizability, this history is a counterexample.

To prevent this, read paths can:

- Use read-index/quorum verification.
- Optimize with local reads only while a leader lease is valid under protocol assumptions.
- Wait for followers to catch up to the commit index/version.
- Or explicitly declare the path an **eventual/stale read**.

**Read leases also require a contract on time and authority**, not just write leases.

## 35. Timeouts, Request Deadlines, and Lease Expiry

Three distinct time limits:

~~~yaml
client:
  requestDeadline: "2 seconds"
server:
  rpcTimeout: "1 second per attempt"
leadership:
  nominalLeaseDuration: "30 seconds"
  epoch: 42
~~~

- **Client deadline:** caller stops waiting for a response.
- **RPC timeout:** a single network exchange fails to finish on time.
- **Lease expiry:** holder loses authority per protocol.

A client hitting its deadline **does not prove the write failed to commit**. An RPC timeout **does not revoke authority**. Lease expiry **does not cancel packets already sent earlier**.

Critical writes need an API to look up **unknown outcomes** and an idempotency key per intent.

## 36. Monitoring Clocks and Leases in Production

| Area | Useful metrics/logs |
| --- | --- |
| Clock | Offset, frequency correction, sync status, clock steps |
| Lease | Resource, lease ID, holder, epoch, grant/expiry |
| Renewal | Attempts, latency, rejections, late ACKs, expired count |
| Leader | Term transitions, leader churn, election duration |
| Quorum | Reachability, majority status, commit index lag |
| Fencing | Stale epoch rejections, unauthorized side effects |
| Runtime | GC pauses, process restarts, VM suspends |
| Network | RTT, drops, partitions, retransmissions |
| API | Client timeouts, unknown commits, duplicate request IDs |

Sample incident log:

~~~text
12:00:00 A elected term 10
12:00:04 A GC pause starts
12:00:10 B starts election term 11
12:00:11 B elected
12:00:45 A resumes
12:00:46 resource rejects write(epoch=10)
~~~

Never rely solely on UTC timestamps in logs to infer ordering across skewed machines. Use **terms/epochs, operation IDs, and commit revisions** to determine what was actually accepted.

## 37. Fault Injection and Invariants

Valuable tests:

1. Step holder wall clock backward by 60 seconds.
2. Step grantor wall clock forward.
3. Give two monotonic clocks opposite rate drift.
4. Trigger a holder GC pause longer than the lease.
5. Suspend and resume a VM.
6. Reboot the grantor to lose or recover state.
7. Drop renewal requests.
8. Deliver a renewal ACK after expiry.
9. Partition the network into two groups.
10. Have the old leader send a packet that arrives after a new epoch.
11. Have two holders race to acquire simultaneously.
12. Have a client time out after commit and retry.
13. Disrupt clock synchronization.
14. Elect a new leader while the old leader has writes in flight.

An invariant to verify:

~~~text
No two conflicting authority generations both commit
transitions forbidden by the business contract.
~~~

Seat-booking example:

~~~text
Seat A12 must never have two different CONFIRMED owners.
~~~

A test producing a violating history proves a bug. **Passing many tests is not a mathematical proof that every interleaving is safe.**

## 38. Incident Matrix

| Incident | Risk | Safeguard |
| --- | --- | --- |
| Wall clock steps backward | Local lease expires late | Monotonic elapsed + expiry protocol |
| Wall clock steps forward | Premature expiry | Clock sync monitoring, renewal policy |
| Grantor clock runs fast | Grants may overlap | Drift bounds + conservative holder expiry |
| GC pause | Stale owner resumes and writes | Revalidation, fencing |
| Old packet arrives late | Stale write after handoff | Commit-boundary guard |
| Lost renewal ACK | Unclear whether authority extended | Lease ID/epoch + fail-closed |
| Grantor restart | Forgets unexpired grant | Durable state or recovery protocol |
| Network partition | Both sides think they hold authority | Quorum intersection / terms |
| NTP unavailable | Bounds no longer trustworthy | Alert + fail-safe per contract |
| HLC increments | Mistaken for elapsed time | Separate logical ordering |
| Client timeout | Unknown commit, duplicates | Stable idempotency key |
| External API call | External side effect unfenced | Provider idempotency / transactional workflow |

## 39. Write-Authority Specification Template

Suppose a ticketing system has seat `event42:A12`, which may be confirmed for at most one person.

~~~yaml
resource:
  type: "seat"
  id: "event42:A12"
invariants:
  - "At most one confirmed owner"
authority:
  type: "Consensus-backed or transactional source"
  generation: "Monotonic committed epoch"
lease:
  enabled: "Only if protocol explicitly supports"
  duration: "Based on validated time assumptions"
  localClock: "Monotonic elapsed"
  driftBound: "Specified, monitored, and enforced if required"
  renewal: "Must be committed by authority"
  onUncertainExpiry: "Stop authoritative operations"
fencing:
  location: "Authoritative write commit boundary"
  reject: "Stale or unauthorized epochs"
write:
  method: "Conditional update if seat still available"
  requestId: "Stable idempotency key"
  onTimeout: "Lookup outcome by requestId"
networkPartition:
  withoutQuorum: "Do not confirm new owner"
read:
  strong: "Use supported authoritative path"
  informational: "May use stale cache if contract permits"
tests:
  - "Concurrent claims in disconnected groups"
  - "Old holder resumes after pause"
  - "In-flight write arrives after handoff"
  - "Renewal ACK is delayed"
  - "Clock drift exceeds bound"
  - "Timeout after successful commit"
~~~

This is a **design documentation template**, not a runnable config. Every item must be verified against the capabilities of your DBMS/coordination service and specific API path.

## 40. Practice Exercises

### Exercise 1 — Choosing a Clock

For these tasks—recording an audit timestamp, measuring RPC latency, ordering causal events, measuring 30 elapsed seconds in a worker—pick wall, monotonic, or logical clocks and state each type's limits.

**Hint:** calendar time differs from duration; logical ordering does not measure elapsed seconds.

### Exercise 2 — Backward Clock Jump

A wall-clock lease starts at 10:00:00 with `expiresAt` 10:00:30. After 20 real seconds, the clock steps back 60 seconds. After 40 total real seconds, what can the wall-clock check report?

**Hint:** it can falsely report the lease is still active.

### Exercise 3 — Monotonic Clocks Still Drift

Why can two monotonic clocks that never step backward still cause the holder and grantor to see a lease expire at different real times?

**Hint:** clock rates have error.

### Exercise 4 — ppm

With a 100 ppm drift bound, calculate one clock's maximum divergence from real time after one hour in the model.

**Hint:** 0.36 seconds.

### Exercise 5 — Conservative Lease Threshold

Given `D=20s` and `\rho=0.001` in Section 15's model, compute `H=D(1-\rho)/(1+\rho)` and list three essential assumptions.

**Hint:** roughly 19.96004 seconds; bounded clock rates and start/grant ordering.

### Exercise 6 — Timeouts

Node A fails to answer an RPC within five seconds. List five causes other than crashing; explain why a timeout does not permit unconditionally granting a conflicting lease.

**Hint:** packet loss, partition, GC, I/O stall, scheduler pause.

### Exercise 7 — GC Pause

Holder A holds a lock with `TTL=30s` and pauses for 50s; B acquires the lock at second 35. Write a history where A triggers a side effect after resuming.

**Hint:** TOCTOU.

### Exercise 8 — Late-Arriving Packet

A sends a write while its lease is valid; the packet reaches storage after B receives a new epoch. Why is checking on A before sending insufficient?

**Hint:** commit time differs from send time.

### Exercise 9 — Fencing Tokens

A team uses `System.currentTimeMillis()` as a fencing token. Point out the risks of steps, skew, and collisions.

**Hint:** tokens must have ordering decided by an authority.

### Exercise 10 — Majority

With five grantors and three-node quorums, prove any two quorums intersect. What must the intersecting node guarantee regarding grants?

**Hint:** never issue conflicting active leases.

### Exercise 11 — Grantor Restart

The grantor issued A a lease, then rebooted and forgot its state. It issues B a new lease. What can go wrong? State two recovery approaches.

**Hint:** persistent grant/epoch state or a proven wait/recovery protocol.

### Exercise 12 — Late Renewal Response

A term-10 renewal ACK arrives after term 11 was already granted to B. May A use that ACK to resurrect its authority?

**Hint:** no; the state machine must reject stale grants/responses.

### Exercise 13 — Stale Leader Read

B writes `x=1` and ACKs, then A returns `x=0` on a strong read. Why can this history violate linearizability?

**Hint:** real-time order.

### Exercise 14 — NTP and TrueTime

Why does a server running NTP not mean all transactions have external consistency? What guarantees are needed beyond clock sync?

**Hint:** uncertainty bounds, commit ordering, and transaction protocols.

### Exercise 15 — HLC

Do HLC timestamps `(1000,3)` and `(1000,4)` mean one real millisecond elapsed? Are they sufficient to measure a 30-second lease?

**Hint:** logical counters are not elapsed physical time.

### Exercise 16 — Client Timeouts

A client sends a write and times out after 2s while the DB already committed. What bug can retrying the same intent under a different request ID cause?

**Hint:** duplicate side effects; a stable idempotency key is required.

### Exercise 17 — Price Data

Two workers update prices; an old worker wakes up after a pause and writes a lower `sourceVersion`. Besides leases, what condition is needed at the write boundary?

**Hint:** conditional version/CAS and epoch guard.

### Exercise 18 — Two-DC System

Two DCs lose connectivity; one has quorum and the other does not. Describe policies for `reserveSeat`, `getCatalog`, and `getSeatOwnerStrong`.

**Hint:** not every operation needs the same availability policy.

### Exercise 19 — Suspend

A holder VM is suspended for 1 minute. What must be verified regarding monotonic sources, drift assumptions, and revalidation before writing again?

**Hint:** never assume the lease is still valid after resuming.

### Exercise 20 — High-Water Mark Fencing

B is granted epoch 42, yet the resource does not know 42 yet. A stale epoch-41 write arrives first. Why can a simple `maxSeenToken` accept it? Propose a protocol installing authority before opening the new write path.

**Hint:** installing the epoch/guard must share the authoritative commit point.

### Exercise 21 — Incident Investigation

Propose eight log fields/metrics to investigate "A kept writing after B was elected": clock offset, GC pauses, lease ID, epoch, request ID, commit index, retries, fencing rejections...

**Hint:** never rely solely on host log timestamps.

### Exercise 22 — Running Java

Run `LeaseClockDemo` and `FencingDemo`. Explain the difference between local clock adjustments and resource-side authority checks. Why do these two examples not form distributed consensus?

**Hint:** they lack networking, quorums, and granting protocols.

### Exercise 23 — Invoice-Sending Job

A job usually takes 3 seconds but occasionally runs for 90 seconds while multiple instances retry. Design leases, job state, and idempotency so invoices are never sent twice.

**Hint:** lock TTLs do not fence external providers.

### Exercise 24 — Limited Vouchers

Design an API allowing at most 100 voucher claims using:

~~~yaml
resource: "campaign:42"
invariant: "At most 100 confirmed claims"
authority: "..."
leaseClockAssumptions: "..."
epochAndFencing: "..."
conditionalCommit: "..."
idempotencyKey: "..."
onPartition: "..."
unknownOutcome: "..."
faultTests:
  - "..."
~~~

**Hint:** never grant vouchers based only on a stale count from cache.

## 41. Lease/Clock Review Checklist

Before using a lease to protect writes, answer:

1. Which resource is being protected?
2. Who can grant authority, and do grants require a quorum?
3. Can two grantors issue conflicting grants?
4. Is there a monotonically increasing term/epoch persisted across crashes?
5. At which event does lease timing begin?
6. Which clocks do grantor and holder use?
7. Are bounded drift/uncertainty genuinely guaranteed and monitored?
8. Does the holder expire earlier than the grantor with a safety margin?
9. How are failed renewals and late ACKs handled?
10. Must a holder revalidate after pauses, suspends, or restarts?
11. Where is an old packet arriving after handoff rejected?
12. Does the resource check the current epoch from a trusted authority or only max-seen?
13. Is the sequence of installing a new epoch and opening the new holder's write path safe?
14. Does the API provide idempotency and unknown-outcome lookup?
15. Do business invariants have matching conditional updates/transactions?
16. During a network partition, does the unauthorized side halt strong writes?
17. Do reads promise linearizability or permit staleness?
18. Are clock drift, election churn, and stale write rejections monitored?
19. Has fault injection covered pauses, restarts, partitions, and late ACKs?
20. Does documentation separate safety guarantees from operational heuristics?

If a design merely specifies `leaseTTL=30000` without answering these questions, **it is not sufficient to claim safe exclusive write authority in a distributed system**.

## 42. Common Misconceptions

| Claim | Why it is wrong or incomplete | Correct understanding |
| --- | --- | --- |
| "A lease is a TTL lock, so it's completely safe." | Holder can pause and write late | Protocol/fencing required |
| "Monotonic clocks are never wrong." | Clocks still drift and differ across hosts | Use for local elapsed time |
| "Offset is small now, so it stays accurate." | Drift can accumulate | Monitor bounds |
| "Timeouts prove a node is dead." | Delays/partitions/GC look identical | Timeouts only indicate suspicion |
| "Sending renew means renewed." | Requests/ACKs can be lost | Wait for committed grant |
| "A late old renewal ACK is still valid." | Epoch may already have moved on | Verify term/lease ID |
| "Increasing TTL eliminates stale owners." | Pauses can last arbitrarily long | Fence at the resource |
| "Packets sent during a valid lease stay valid." | They can commit after expiry | Guard at commit boundary |
| "Use milliseconds as a fencing token." | Skew/steps/collisions | Authority-issued generations |
| "Highest token seen is always enough." | Resource may not have installed new generation | Protect handoff/installation |
| "NTP makes every clock identical." | Offsets and uncertainty still exist | Clock contract, not consensus replacement |
| "HLC counters measure duration." | Logical order ≠ real time | Pick the right clock type |
| "Consensus safety needs perfect NTP." | Many protocols base safety on quorums/terms | Separate core protocol from lease optimizations |
| "Majority ACK makes every lease safe." | Grantor expiry/reboots/races must be right | Prove the full protocol |
| "Leases solve CAP." | Partitions still force tradeoffs | Choose per-operation policies |
| "Leases prevent duplicate payments." | Client retries and unknown outcomes | Idempotency and reconciliation |
| "Leader leases guarantee ACID invariants." | Write authority ≠ data constraints | Separate transactions/CAS |

## 43. Summary

1. **A lease is time-bounded authority** and must specify resource, grant authority, holder, epoch, expiry, and renewal.
2. **Wall clocks, monotonic clocks, and logical clocks serve different goals.** Wall clocks track calendar time; monotonic clocks measure local elapsed intervals; logical clocks capture ordering rather than real-time durations.
3. **Clock skew and drift are not cosmetic.** A slow monotonic clock can leave a holder believing a lease is active after the grantor expired it unless the protocol includes proper timing margins.
4. **Timeouts do not prove a node died.** Networks, GC pauses, OS pauses, and lost ACKs produce indistinguishable symptoms.
5. **Quorums, terms, and epochs protect authority.** Two partitioned sides must never independently grant two write authorities when business rules require single-writer semantics.
6. **Fencing must be enforced at the commit boundary** with a safe handoff/installation protocol. Writes sent before expiry can still arrive after expiry.
7. **Renewals, reboots, and pauses must be handled as normal cases**, not dismissed as too rare to matter.
8. **Clock synchronization supports operations yet does not replace consensus.** NTP/chrony/PTP, HLC, and TrueTime-like APIs carry distinct guarantee boundaries.
9. **Leases do not replace transactions, idempotency, or business invariants.** A valid owner can still write invalid data; a retry can still trigger duplicate side effects.

**Operational rule:** when documentation says "A may write because it holds a 30-second lease," ask **"who granted the lease, which clock defines expiry, what drift bound is guaranteed, where are stale owners fenced, and can a late stale write still take effect?"** Only when those questions are answered within a coherent protocol is a lease a trustworthy write-authority safeguard in distributed NoSQL systems.
