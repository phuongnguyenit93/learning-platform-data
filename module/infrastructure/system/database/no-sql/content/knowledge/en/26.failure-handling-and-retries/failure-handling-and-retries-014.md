# Testing Packet Loss, Disconnections, and Slow Nodes

A distributed NoSQL system may run smoothly while every node is healthy, only to reveal bugs when a packet drops, a connection breaks mid-flight, or one replica responds much slower than its peers. At that moment, the application often observes only **timeouts**, **connection resets**, **unavailable** errors, or **ambiguous outcomes**—messages that do not reveal whether the operation committed or not.

For example, a client sends an order-creation request. The database commits and deducts inventory, yet the ACK packet is lost. The client sees a timeout and retries. Without idempotency, **one purchase intent can be processed twice**. Conversely, if the client refuses to retry when the original request dropped before reaching the server, a transient network blip drops legitimate business work.

Therefore, **distributed fault testing** (*fault injection*, *chaos testing*) is not simply unplugging Wi-Fi and watching whether the app stays up. You must deliberately inject distinct failure modes, verify **safety**, **liveness**, **consistency**, **retry behavior**, and **recovery**, while knowing precisely where and when each fault occurred.

This lesson belongs to the **Distributed Failures and Retries** chapter in the **NoSQL Database** module. It focuses on three experiment categories:

1. **Packet loss:** certain messages fail to arrive or replies are lost.
2. **Disconnections / partitions:** communication paths close, reset, or become unusable.
3. **Slow nodes:** nodes remain alive yet reply slowly due to network, CPU, GC, disk, or queuing.

To make testing concrete, this article uses flow diagrams, experiment matrices, **lab-environment** emulation commands, single-JVM Java simulations, and design exercises. Every example distinguishes what is directly observable from what **cannot be inferred** from a timeout alone.

> **Operational safety:** never run network-blocking rules, node stops, packet-loss injections, or bandwidth throttling on production clusters without formal approval, blast-radius controls, monitoring, and out-of-band recovery access. Commands shown here target lab network namespaces, interfaces, or proxies you control.

## 1. Why are network failures harder than HTTP 500 errors?

In a single-process program, calling a function yields either a return value or an exception. Over a network, a request traverses multiple stages:

~~~text
Client                  Coordinator               Replica
   |                          |                       |
   |---- request ------------>|                       |
   |                          |--- mutation --------->|
   |                          |<-- replica ACK --------|
   |<--- response ------------|                       |
~~~

If the client receives no response, at least four possibilities exist:

~~~text
A. The request never reached the coordinator.
B. The coordinator received it, yet never executed the mutation.
C. The mutation committed, yet the response was never sent.
D. The mutation committed, and the response was sent but lost.
~~~

Observing only:

~~~text
Timeout / IOException
~~~

**cannot distinguish A, B, C, or D**. This is the *ambiguous outcome* or *unknown commit outcome* problem.

Distinguish:

- **Failure:** a component fails to meet its specification.
- **Fault:** the root condition causing failure, such as a packet drop or disk stall.
- **Error:** an incorrect internal system state.
- **Observation:** what the client or monitor actually sees.

A fault does not automatically cause a business error; lower layers often mask packet loss via retransmission or retries. Yet a business error can still occur **even when the network recovers cleanly**, if a retry executes twice.

## 2. Three criteria: safety, liveness, and performance

When injecting faults, measure all three dimensions:

| Property | Question | Example |
| --- | --- | --- |
| **Safety** | Does anything forbidden ever happen? | One seat is never sold to two people |
| **Liveness** | Once healthy conditions return, does work resume? | After network healing, new requests complete |
| **Performance** | How do latency/load SLOs shift? | p99 rises from 100 ms to 2 s during fault |

A system can be **safe yet unavailable** when quorum is lost: it rejects writes instead of falsely confirming them. Conversely, a system always returning HTTP 200 can be **unsafe** if both sides of a network partition sell the same last item.

Never use the rule:

~~~text
HTTP 200 count high -> system passed chaos test
~~~

as a universal criterion. Tests must validate **data invariants** and **promised consistency contracts**.

## 3. Networks are directed graphs

In a three-node cluster, model communication paths as directed edges:

~~~text
       Node A
       /    \
      /      \
   Node B --- Node C
~~~

In reality, `A -> B` and `B -> A` can behave asymmetrically:

~~~text
A -> B: requests arrive
B -> A: responses dropped
~~~

Every experiment must specify:

1. **Source:** which client, proxy, coordinator, or replica?
2. **Destination:** which node, port, or service?
3. **Direction:** request path, response path, or both?
4. **Layer:** DNS, TCP, TLS, HTTP, RPC, or driver/database protocol?
5. **Duration:** a few seconds, longer than timeouts, or spanning failover?
6. **Rate/shape:** 5% packet loss, 100% drop, fixed delay, or jitter?
7. **Phase:** pre-arrival, mid-write, or post-commit pre-ACK?

**“Block Node B” is underspecified** unless you state blocked from where and in which direction.

## 4. What is packet loss?

**Packet loss** occurs when packets fail to arrive where expected. Over TCP, dropped packets trigger **retransmissions**, so the application may simply see higher latency rather than an immediate exception.

~~~text
Client                  Server
   |---- packet 1 -------->|
   |---- packet 2 ----X    |  lost
   |---- packet 3 -------->|
   |                       |
   |---- retransmit 2 ---->|
~~~

With unreliable datagram protocols like UDP, applications or higher protocols must handle packet recovery themselves. HTTP/3 over QUIC implements its own recovery mechanics distinct from TCP.

### Packet loss does not equal request loss

Injecting:

~~~text
loss = 5% per packet
~~~

does not imply:

~~~text
5% database requests fail
~~~

One request may span many packets, trigger retransmissions, hit deadlines, or interact with congestion control. Actual request failure rates depend on protocol, payload size, deadlines, and traffic patterns.

### Burst loss

Real-world packet loss is rarely independent:

~~~text
10 seconds near-zero loss
2 seconds heavy burst drops
10 seconds normal
~~~

Burst loss induces synchronized timeouts and retry storms. Test both **spread probabilistic loss** and **correlated burst drops**.

## 5. Latency, jitter, reordering, and duplication

Networks exhibit more than binary “delivered vs. dropped”:

- **Latency:** delay experienced by packets or requests in transit.
- **Jitter:** delay variation across packets or requests.
- **Reordering:** packets arriving out of transmission order.
- **Duplication:** messages or packets duplicated in transit.
- **Bandwidth limits:** throttled link throughput.
- **Corruption:** bit flips detected and dropped by lower layers or protocols.

Experiment:

~~~text
Baseline RTT:   2 ms
Injected delay: 200 ms + jitter 100 ms
Client timeout: 150 ms
~~~

Even with **zero packet loss**, requests still time out whenever deadlines are tighter than injected latency.

### Do not equate one-way delay with RTT

Adding 100 ms **only on the request path** increases RTT differently from adding 100 ms on **both request and response paths**. Always record whether delay applies unidirectionally or bidirectionally.

## 6. Disconnections take many forms

| Phenomenon | What client may see | Notes |
| --- | --- | --- |
| **Graceful close / FIN** | EOF, connection closed | Peer deliberately closed |
| **TCP reset / RST** | Connection reset | In-flight stream abruptly severed |
| **Connection refused** | New connections fail fast | No listener or destination rejects |
| **Blackhole/drop** | Connections hang until timeout | No explicit signal returned |
| **Half-open connection** | One side believes socket is alive | Requires heartbeats/keepalive/deadlines |
| **DNS failure** | Host resolution fails | Never reached database |
| **TLS handshake failure** | Cannot establish secure session | Distinct from query failures |
| **Connection pool exhaustion** | Waits for connection then times out | Node might not even be dead |

Severing one active socket does not automatically block **all new connections**. Drivers may reconnect automatically, switch replicas, or rebuild pools.

### Test at least two disconnection behaviors

1. **Silent drop without RST:** tests total deadlines and half-open detection.
2. **Immediate RST/close:** tests fast reconnect and retries.

Both are casually called “disconnection,” yet produce sharply different behaviors.

## 7. Slow nodes are a distinct failure mode

A **slow node** may:

- Accept connections yet stall in internal queues.
- Suffer slow disks or commit logs.
- Run out of CPU.
- Pause in long GC cycles.
- Experience OS scheduler starvation.
- Hit network bandwidth caps.
- Slow down during compaction, repair, or streaming.
- Rebuild indexes or take snapshots.

~~~text
Node A: reply 10 ms
Node B: reply 12 ms
Node C: reply 5 seconds
~~~

Node C never crashes and keeps sending heartbeats, yet causes:

- Spiking **tail latency**.
- Coordinators blocking if consistency requires C.
- Long-held threads and pool connections.
- Retries piling extra traffic onto C.
- Repeated leader elections or flapping circuit breakers.

### Slow is not down

Tests using only `kill -9` miss **GC pauses or disk stalls**. Dead nodes get detected and routed around; **alive-but-slow** nodes tie up resources and trigger cascading failures.

## 8. Three failure scopes to distinguish

~~~text
Process failure:
  DBMS process crashes while host stays reachable.

Host failure:
  VM/node loses compute and likely network access.

Network failure:
  Processes and hosts run normally while links drop traffic.
~~~

Record explicitly in tests:

~~~yaml
faultType: "network-drop"
affectedPath: "client-A -> coordinator-B"
processBStatus: "running"
storageBStatus: "healthy"
duration: "30s"
~~~

Killing a process to simulate packet loss misses asymmetric network edge cases. Strong test suites isolate process, host, link, and slow-processing faults separately.

## 9. Fault injection points along a write path

Trace the path:

~~~text
Client -> API -> Coordinator -> Replica quorum -> Durable commit -> ACK
~~~

Target specific *fault boundaries*:

| Fault point | What can occur | Risk tests must uncover |
| --- | --- | --- |
| Before API receives | Request never arrives | Does client retry safely? |
| Post-receive, pre-write | Request accepted, uncommitted | Is unknown outcome handled cleanly? |
| Mid-replica replication | Subset of replicas apply mutation | How do quorum, repair, and timeouts behave? |
| Post-commit, pre-ACK | State changed, client unaware | Duplicate effects upon retry |
| Mid-response stream | Partial response or reset | Does client misparse partial state? |
| Post-ACK, pre-async replication | Remote replica lags behind | Stale cross-DC reads |

**Testing post-commit ACK drops is especially vital**, because suites only dropping requests pre-server miss duplicate-effect bugs under retries.

## 10. Dropped requests vs. dropped responses look identical

Two schedules:

### Schedule A — request never reaches DB

~~~text
Client                     DB
  |---- CREATE order --X   |
  |                        |
  | timeout                |
~~~

No order exists.

### Schedule B — DB committed, ACK lost

~~~text
Client                     DB
  |---- CREATE order ----->|
  |                        | COMMIT order O123
  |<----- ACK --------X    |
  | timeout                |
~~~

Order `O123` **already exists**.

To the client, both raise:

~~~text
java.net.SocketTimeoutException
~~~

Hence:

~~~text
if (timeout) retryCreateOrderWithNewId();
~~~

can create duplicate orders.

## 11. Idempotency: the foundation of safe retries

An operation is **idempotent** if repeating the same intent leaves business state unchanged after the first execution per contract.

Example:

~~~text
Set status = "PAID"
~~~

can be idempotent **for that status field**, though version ordering and side effects still matter.

By contrast:

~~~text
Increment availableInventory by -1
~~~

is not idempotent if executing twice deducts two units.

### Idempotency keys

Clients attach a stable key for **one logical intent**:

~~~http
POST /orders
Idempotency-Key: order-create-req-801
~~~

On timeout, retries reuse **the exact same key and payload**. The server durably tracks/retrieves the processed outcome without repeating side effects.

### Server guarantees required

- Key uniqueness scoped by tenant and operation.
- Atomic commit (or safe workflow) binding the key->outcome record to the business effect.
- Rejecting key reuse with a different payload rather than silently replaying.
- Safe handling of concurrent retries sharing the same key.
- Defined retention windows for idempotency records.
- Never treating `IN_PROGRESS` as already committed.

**Sending an `Idempotency-Key` header does nothing unless the server enforces this contract.**

## 12. At-most-once, at-least-once, and exactly-once

Networked calls follow distinct delivery semantics:

| Semantics | Typical behavior | Trade-off |
| --- | --- | --- |
| **At-most-once attempt** | Never retries ambiguous ops | Can drop intent if request never arrived |
| **At-least-once delivery** | Retries until acknowledged under rules | May deliver or execute more than once |
| **Effectively-once business effect** | At-least-once + dedup/idempotent commit | Requires state, transactions, retention |
| **Exactly-once semantics** | Guaranteed inside a defined boundary | Never a free network property |

A broker guaranteeing internal exactly-once processing **inside its own transaction scope** does not make an **external payment provider** receive commands once. Always state **exact boundary scope** for any exactly-once claim.

## 13. Retries can amplify outages

Suppose normal DB load is 1,000 requests/s. Each request retries up to three times, and 50% time out initially on a slow node.

If clients retry immediately, load surges while the DB is already saturated:

~~~text
Slow node
   v
Timeouts rise
   v
Retries increase
   v
QPS to node rises
   v
Node gets even slower
~~~

This is **retry amplification** or a retry storm.

### Simple model

If attempts fail independently with probability `p` up to `A` max attempts, expected attempts are:

\[
E[\text{attempts}]
=\sum_{i=0}^{A-1}p^i
=\frac{1-p^A}{1-p}
\]

for `0\le p<1`.

For `p=0.1`, `A=3`:

\[
E=1+0.1+0.01=1.11
\]

This assumes **independent failures**. Production faults are **correlated** (shared overloaded node/region), so rapid retries can raise failure odds on subsequent attempts.

## 14. Exponential backoff and jitter

A common delay schedule:

\[
\operatorname{cap}_i
=\min(\text{maxBackoff},\ \text{base}\times2^{i-1})
\]

at retry index `i`, paired with **full jitter**:

\[
\operatorname{sleep}_i\sim U(0,\operatorname{cap}_i)
\]

Illustrative example with `base=100ms`, `maxBackoff=2s`:

~~~text
Retry 1: random 0..100 ms
Retry 2: random 0..200 ms
Retry 3: random 0..400 ms
Retry 4: random 0..800 ms
...
~~~

Jitter prevents thousands of clients from retrying in lockstep waves.

### Backoff does not replace deadlines

A client with a 2-second deadline must not sleep 2 seconds and launch a 5-second attempt. Each retry must inspect **remaining deadline**, error class, known outcome state, and global retry budgets.

**Do not retry every error:** `400` validation failures or business conflicts will not magically resolve by repeating the identical request.

## 15. Total deadlines, per-attempt timeouts, and retry budgets

An explicit configuration:

~~~yaml
operation: "readProduct"
totalDeadlineMillis: 2000
perAttemptTimeoutMillis: 500
maxAttempts: 3
backoff: "exponential full jitter"
retryable:
  - "Transient transport errors"
  - "Documented retryable overload responses"
nonRetryable:
  - "Invalid input"
  - "Business conflict without a new precondition"
~~~

These numbers are **examples**, not universal recommendations across all NoSQL drivers.

### Three mandatory bounds

1. **Per-attempt timeout:** max wait for one individual call.
2. **Total deadline:** max wall time for the entire logical operation.
3. **Retry budget:** cap on extra attempts relative to healthy baseline traffic.

Across multiple tiers:

~~~text
Browser retry
   -> API gateway retry
       -> Application service retry
           -> DB driver retry
~~~

three retries at each layer multiply attempts far beyond intuition. Assign **single-layer retry ownership** to avoid uncoordinated stacking.

## 16. Retrying reads differs from retrying writes

**Read-only point lookups** are generally easier to retry if side-effect-free and allowed by freshness rules. Still:

- Retrying on a different replica may read stale state under eventual consistency.
- Paginated reads can drift across snapshots.
- Retrying wide scans consumes substantial resources.
- Monotonic reads may need session version watermarks attached.

**Writes** mutate state. Especially:

~~~text
INSERT order
INCREMENT counter
DECREMENT inventory
SEND payment
APPEND event
~~~

require **idempotency or conditional semantics** before retrying.

**Never infer idempotency purely from HTTP method names.** Inspect actual implementation contracts and side effects.

## 17. Quorum behavior when a replica is slow

Suppose a partition has `RF=3` with replicas A, B, and C:

~~~text
A responds in 10 ms
B responds in 12 ms
C responds in 3000 ms
~~~

Under a simple majority quorum model:

- Requiring **one** replica completes quickly from A.
- Requiring **two** replicas completes once A + B respond.
- Requiring **all three** forces waiting/timing out on C.

| Replica responses | Single replica rule | Majority 2/3 | All 3/3 |
| --- | --- | --- | --- |
| A & B fast, C slow | Succeeds | Succeeds | Waits/times out on C |
| Only A reachable | Succeeds | Insufficient | Insufficient |
| A slow, B & C fast | Succeeds | Succeeds | Waits on A |
| All three unreachable | Fails | Fails | Fails |

This is an **arithmetic illustration**, not a substitute for Cassandra, MongoDB, or Raft protocol specifics where versions, leaders, commits, and topology also matter.

### Never equate `QUORUM` automatically with linearizability

Quorum overlap like `R+W>N` is helpful yet does not guarantee linearizability alone without version ordering, commit visibility, and membership protocols. Verify the **actual consistency model documented by your DBMS**.

## 18. Packet loss to one replica does not mean quorum is lost

Example:

~~~text
Client -> Coordinator
           |--> Replica A: OK
           |--> Replica B: OK
           \--X Replica C: packet loss
~~~

If the write policy ACKs once A and B satisfy quorum, the write returns success while C misses it. Upon recovery, C must **catch up** via replication or repair.

Stopping a test at HTTP 200 is incomplete; verify:

1. Once C heals, does data converge per contract?
2. Do ACKed mutations survive restarts on A/B?
3. Do reads across replicas diverge during the fault window?
4. Were any tombstones or TTL expirations dropped?
5. Is repair backlog monitored?

## 19. A 2–1 network partition differs from a node crash

~~~text
       Network partition

Group 1            Group 2
  A, B       X        C
~~~

Under a 2/3 majority rule, `{A, B}` can usually continue strong operations. C must not accept conflicting commits if a single consistent history is required.

Unlike a crash:

- C stays alive and can receive requests from nearby clients.
- C still holds stale state.
- C may believe an old leader remains valid without lease/term protection.
- When healed, data, terms, and membership must reconcile.

### Crucial scenario

Create a partition, **deliberately send writes to both sides**, and validate invariants. The minority side rejecting writes rather than creating divergent history is **proper safety behavior** for strong consistency.

## 20. Asymmetric networks cause hard-to-spot failures

~~~text
A -> B : packets arrive
B -> A : all packets dropped
~~~

On A:

~~~text
Request appears sent.
No response arrives.
~~~

On B:

~~~text
Request processed and response sent.
~~~

This creates **lost responses** even while B is completely healthy. Heartbeats or health checks using another path or direction may report B `UP` while writes time out.

Test cases should include:

- Dropping the request path only.
- Dropping the response path only.
- Dropping both directions.
- Isolating one replica/coordinator.
- Splitting node groups across AZs/DCs.

**Define “reachable” along the actual operation path, not just ICMP/health pings.**

## 21. TCP half-open sockets and connection pools

When a link blackholes packets without FIN or RST, both endpoints may consider the TCP socket open.

Applications may:

- Retain dead connections in pools.
- Hang on socket reads/writes until the deadline.
- Open surges of new connections after timeouts.
- Exhaust file descriptors or pool capacity.
- Trigger head-of-line blocking on multiplexed connections.

Measure during tests:

| Metric | What to check |
| --- | --- |
| Active connections | Do they keep climbing unchecked? |
| Pool wait time | How long do callers block waiting for a connection? |
| Reconnect attempts | Do reconnects respect backoff? |
| Socket timeout | Are timeouts configured and firing? |
| In-flight requests | Do stuck calls pile up without releasing? |
| File descriptors | Are sockets/descriptors leaking? |

**Broken connections must be evicted and replaced per driver/protocol**, never left wedged indefinitely.

## 22. Slow nodes and tail latency

Suppose 99% of requests finish in 10 ms, while 1% take 5 seconds:

~~~text
p50 ~ 10 ms
p95 ~ 10 ms
p99 may sit near 5 s depending on sample distribution
~~~

Means and medians hide tail pain.

Requests fanning out across dependencies:

~~~text
API -> DB coordinator -> 3 replica replies
~~~

inherit the slowest replica whenever policies wait for all three.

### Measurements required

- p50, p95, p99, and max per operation.
- Per-replica latency and timeout counts.
- Queue depth, CPU, and GC pauses.
- Disk write latency and compaction backlog.
- Thread pool and connection pool saturation.

Never inspect CPU alone: low-CPU nodes still stall on disk I/O or lock contention.

## 23. Slow node vs. slow network

Two scenarios produce identical total latency:

~~~text
Scenario A:
  Network RTT 1000 ms
  Server processing 10 ms

Scenario B:
  Network RTT 10 ms
  Server processing 1000 ms
~~~

Although clients see ~1 second in both, mitigations differ:

- **Slow network:** routing around links, timeouts/retries, cross-region tuning, connection recovery.
- **Slow processing:** queues, GC, disk I/O, compaction, thread exhaustion, backpressure.

To isolate them in the lab:

1. Inject delay at a network proxy in one run.
2. Inject server-side processing delay via a test hook in another run.
3. Timestamp at client, proxy, handler, and DB commit.
4. Compare latency breakdowns and retry traces.

Calling `Thread.sleep` inside the API handler does not simulate TCP retransmissions or half-open sockets.

## 24. Designing hypothesis-driven experiments

A well-structured experiment specification:

~~~yaml
experimentId: "db-read-loss-01"
hypothesis: >
  When 10% of packets are dropped toward one replica,
  read-only lookups remain within a defined error budget
  and no requests hang beyond the total deadline.
steadyState:
  workload: "fixed-rate product lookup"
  readConsistency: "documented value"
  expectedErrorRate: "baseline-specific"
fault:
  location: "test proxy to replica C"
  direction: "request egress"
  type: "random packet loss"
  rate: "10%"
  duration: "60s"
abortConditions:
  - "In-flight count exceeds lab safety limit"
  - "Unintended nodes or services are affected"
verification:
  - "Latency and error metrics"
  - "Connection pool recovers"
  - "No stale operation presented as strong"
cleanup:
  - "Disable network toxic"
  - "Verify traffic restored"
~~~

YAML thresholds are illustrative; base real figures on **SLOs, workload class, and lab capacity**.

**Test one primary hypothesis per experiment** so cause and effect stay clear.

## 25. Minimum steps of a fault-injection run

### Step 1 — Establish steady-state baseline

Run steady traffic fault-free; record throughput, p95/p99, resource usage, replication lag, and invariants.

### Step 2 — Bound the blast radius

For instance, target **one test client and one lab replica**, never a production AZ.

### Step 3 — Run an identifiable workload

Tag every operation with `requestId`, test `tenantId`, start/end timestamps, and expected result.

### Step 4 — Inject one defined fault

Apply specific loss, disconnect, or slowdown; log exact start and stop timestamps.

### Step 5 — Observe during the fault

Track active in-flight counts, retries, duplicate effects, quorum failures, timeouts, backlogs, and leader changes.

### Step 6 — Remove fault and observe recovery

Restore the link; monitor data convergence, connection pool cleanup, repair/reconnect, and latency normalization.

### Step 7 — Reconcile business data

Compare business intents against committed state—not merely HTTP 200 counters.

### Step 8 — State conditional conclusions

Separate what was observed from what was proved:

~~~text
Observed: 0 duplicate orders in 10,000 test intents.

Not proven: no duplicate orders under all possible races.
~~~

Never treat one passing run as universal mathematical proof.

## 26. Using toggleable fault-injection proxies

A standard lab setup places a **fault-injection proxy** between the test client and test DB/service:

~~~text
Test client
     |
     v
Fault proxy
     |
     v
Test DB node
~~~

Tools like **Toxiproxy** let tests attach and remove *toxics* simulating latency, connection drops, or bandwidth caps per tool capabilities and version.

### Advantages

- No need to modify host-wide network interfaces.
- Isolated proxy endpoints per test.
- Faults toggle programmatically per phase.
- Integrates smoothly with Testcontainers or docker-compose.

### Limitations

- Only traffic **routed through the proxy** sees the fault.
- Smart DB drivers may bypass proxies via topology discovery.
- TCP-level proxies cannot inject exact “post-DB-commit, pre-ACK” cuts without protocol framing awareness.
- DNS, TLS, and process faults require separate tests.

**Do not insert a proxy and assume replica-to-replica replication also passes through it**; verify actual test traffic routing.

## 27. Linux network emulation with `tc netem`

On Linux, `tc netem` injects delay, loss, reordering, or duplication on a **network interface**. Below is **illustrative syntax on an isolated lab interface named `veth-test`**.

~~~bash
# Only execute when veth-test belongs to an isolated lab network namespace.
# Inject 10% packet loss on interface egress.
sudo tc qdisc replace dev veth-test root netem loss 10%

# Replace with 200 ms delay and 50 ms jitter.
sudo tc qdisc replace dev veth-test root netem delay 200ms 50ms

# Restore lab interface to clean state without netem qdisc.
sudo tc qdisc del dev veth-test root
~~~

### Prerequisites before running

1. `tc` affects **egress** on that interface; simulating the reverse direction requires placing a rule on the peer's egress or appropriate device.
2. Verify the exact lab interface name; **never run on a host's production `eth0`**.
3. `replace` **overwrites** prior qdiscs rather than stacking faults automatically.
4. Loss percentage is **packet-level**, not request-level.
5. Root/sudo privileges, namespaces, container capabilities, and kernel modules govern execution.
6. Test cleanup commands beforehand and keep out-of-band console access when experimenting on remote VMs.

To avoid severing SSH or host traffic accidentally, isolate experiments inside **dedicated network namespaces or container networks** with automated cleanup.

## 28. Never confuse network tests with infrastructure kills

Disconnections can be simulated by:

- Cutting links in a test proxy.
- Dropping packets between isolated network namespaces.
- Stopping a mock service briefly.
- Using storage/client-layer fault hooks.

Yet their mechanics **differ sharply**:

~~~text
Kill process:
  Existing sockets typically reset or close.

Drop packets:
  Sockets can hang half-open until timeout.

Reject connection:
  New connections fail immediately.

Delay server handler:
  Connections stay open; processing stalls.
~~~

Saying “simulate disconnection” without naming the exact mechanism invalidates cross-run comparisons.

## 29. Testing directional and replica-group faults

Sample topology:

~~~text
                     Client
                        |
                        v
                   Coordinator
                     /  |  \
                    A   B   C
~~~

Fault variants:

| ID | Fault | Primary target to observe |
| --- | --- | --- |
| N1 | Drop client -> coordinator | Client timeouts and retries |
| N2 | Drop coordinator -> C | Quorum with one unreachable replica |
| N3 | Drop C -> coordinator | Replica processes write yet ACK drops |
| N4 | Delay B by 3 s | Tail latency, quorum, and timeouts |
| N5 | Disconnect A-B bidirectionally | Cluster membership and replication |
| N6 | Partition A+B from C | Strong write behavior on each side |
| N7 | Reset active TCP connections | Pool recovery |
| N8 | Blackhole TCP without reset | Half-open detection and total deadlines |
| N9 | 10 s burst loss | Retry synchronization |
| N10 | Restore links after burst | Catch-up and repair |

Never assume N3 drops only **one single write's reply** if the rule drops all packets on that link: track fault granularity carefully.

## 30. Test workloads need a business oracle

Submit 1,000 orders, each carrying **one unique business intent**:

~~~text
intent-0001 -> requestId r-0001
intent-0002 -> requestId r-0002
...
intent-1000 -> requestId r-0000
~~~

Wait—let's check exact line 893 of `-014.md`: line 893 says `intent-1000 → requestId r-1000`! Good catch, keep `r-1000`.

After faults and retries settle, verify against the oracle:

~~~text
Confirmed-success intents count
Actual committed order rows
Distinct orderIds
Distinct idempotency keys
Total deducted inventory
Payment captures / outbox events count
~~~

Invariant:

\[
\forall r:\ \operatorname{committedOrders}(r)\le 1
\]

When promising “every confirmed intent has exactly one committed order,” verify:

\[
\operatorname{confirmed}(r)
\Rightarrow \operatorname{committedOrders}(r)=1
\]

**Counting HTTP 201 responses is insufficient**, because a dropped ACK can leave a committed order while the client observed only a timeout.

## 31. Choose workloads that expose real failure semantics

A representative suite covers:

- **Read-only:** point lookups, indexed queries, range scans.
- **Single-key writes:** profile updates, idempotent puts.
- **Conditional writes:** CAS / inventory decrements.
- **Append/event:** writing events with stable `eventId`s.
- **Multi-record transactions:** where DBMS supports the required scope.
- **Large payloads:** large uploads/blobs/documents spanning many packets.
- **Hot keys:** high contention on a single key.
- **Multi-tenant:** small tenants alongside very large tenants.

Testing only tiny `GET` requests under packet loss fails to validate write quorums, retries, pagination, streaming, or business invariants.

### Separate steady load from burst load

~~~text
Steady: 100 requests/s for 5 minutes.
Burst: 1,000 requests/s for 10 seconds.
~~~

They stress queueing, pools, and retry synchronization differently. Numbers are illustrative; scale to your lab environment.

## 32. Java: simulating request drops and post-commit ACK loss

The Java demo below runs **entirely inside one JVM** with no real sockets or OS network changes. It models three scenarios:

1. A request drops before reaching the server.
2. A request **commits**, yet the response drops.
3. The client retries with the same `requestId` and retrieves the prior result without creating a second order.

To highlight the hazard, it also demonstrates how retrying with a **new `requestId`** creates a duplicate order.

Create `FaultRetryDemo.java`:

~~~java
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

public final class FaultRetryDemo {

    enum Fault {
        NONE,
        DROP_REQUEST,
        DROP_RESPONSE_AFTER_COMMIT
    }

    static final class Result {
        final String orderId;
        final int remainingInventory;

        Result(String orderId, int remainingInventory) {
            this.orderId = orderId;
            this.remainingInventory = remainingInventory;
        }
    }

    static final class OrderServer {
        private final Map<String, Result> byRequest =
                new HashMap<>();
        private int inventory = 10;
        private int createdOrders = 0;

        // Within a single JVM, synchronized makes
        // requestId lookup and commit atomic.
        synchronized Result create(String requestId) {
            Result existing = byRequest.get(requestId);
            if (existing != null) {
                return existing;
            }
            if (inventory == 0) {
                throw new IllegalStateException("Sold out");
            }
            inventory--;
            createdOrders++;
            Result result = new Result(
                    "O-" + createdOrders, inventory);
            byRequest.put(requestId, result);
            return result;
        }

        synchronized int countOrders() {
            return createdOrders;
        }
    }

    static final class FakeTransport {
        private final OrderServer server;

        FakeTransport(OrderServer server) {
            this.server = server;
        }

        Result send(String requestId, Fault fault)
                throws IOException {
            if (fault == Fault.DROP_REQUEST) {
                throw new IOException(
                        "Packet lost before server receives request");
            }
            Result response = server.create(requestId);
            if (fault == Fault.DROP_RESPONSE_AFTER_COMMIT) {
                throw new IOException(
                        "ACK lost after server commit");
            }
            return response;
        }
    }

    static void printResult(String label, Result result) {
        System.out.println(label + ": "
                + result.orderId
                + ", remaining=" + result.remainingInventory);
    }

    public static void main(String[] args)
            throws IOException {
        OrderServer server = new OrderServer();
        FakeTransport network = new FakeTransport(server);

        // Case 1: Request never reached the server.
        try {
            network.send("req-A", Fault.DROP_REQUEST);
        } catch (IOException expected) {
            System.out.println("A: " + expected.getMessage());
        }
        System.out.println("Orders after A loss="
                + server.countOrders());

        // Retry with same ID: creates exactly one order.
        Result a = network.send("req-A", Fault.NONE);
        printResult("A retry", a);

        // Case 2: Server committed, yet ACK was lost.
        try {
            network.send("req-B",
                    Fault.DROP_RESPONSE_AFTER_COMMIT);
        } catch (IOException expected) {
            System.out.println("B: " + expected.getMessage());
        }
        System.out.println("Orders after lost B ACK="
                + server.countOrders());

        // Retry with same ID: returns prior result.
        Result b = network.send("req-B", Fault.NONE);
        printResult("B safe retry", b);
        System.out.println("Orders after safe retry="
                + server.countOrders());

        // Bug: same intent retried with a brand-new request ID.
        Result duplicate =
                network.send("req-B-new", Fault.NONE);
        printResult("B unsafe retry", duplicate);
        System.out.println("Orders after unsafe retry="
                + server.countOrders());
    }
}
~~~

Run inside a study directory:

~~~bash
javac FaultRetryDemo.java
java FaultRetryDemo
~~~

Expected output:

~~~text
A: Packet lost before server receives request
Orders after A loss=0
A retry: O-1, remaining=9
B: ACK lost after server commit
Orders after lost B ACK=2
B safe retry: O-2, remaining=8
Orders after safe retry=2
B unsafe retry: O-3, remaining=7
Orders after unsafe retry=3
~~~

### Simulation limitations

- No real TCP, packet retransmission, or wall-clock timeouts.
- No multi-node cluster, crashes, WAL/disk durability, or replication.
- `synchronized` only guards one JVM; production needs durable idempotency records and properly scoped commits.
- Does not simulate payload mismatches on reused keys or marker TTL expiration.
- “ACK loss” is a targeted phase-level fault teaching ambiguous outcomes.

**Core message:** the exact same `IOException` can reflect either **not yet executed** or **already committed**. Same-intent retries must safely handle both schedules.

## 33. Java HTTP client: timeouts never prove writes did not happen

Java 11+ includes `java.net.http.HttpClient`. Configuring both timeouts:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("http://localhost:8080/orders"))
        .timeout(Duration.ofSeconds(2))
        .header("Idempotency-Key", "req-801")
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"SKU-7\",\"quantity\":1}"))
        .build();
~~~

This snippet only **constructs the client and request** without sending yet. If calling `client.send(...)` later times out, the client **must never assume** the server never created the order.

### Two distinct timeouts

- **Connect timeout:** bounds connection setup within API semantics.
- **Request timeout:** bounds overall request wait per client library semantics.

NoSQL drivers and protocols add server timeouts, coordinator timeouts, heartbeats, socket timeouts, and total deadlines—never conflate them solely because they share millisecond units.

## 34. Deterministic vs. probabilistic fault injection

### Deterministic faults

Examples:

~~~text
Request #1: drop before server receives.
Request #2: commit then drop ACK.
Request #3: delay response by 3 seconds.
~~~

Strengths:

- Reproduces exact execution histories.
- Simplifies invariant checks and debugging.
- Ideal for regression tests after fixing bugs.

### Probabilistic faults

Examples:

~~~text
Each packet: 5% random loss.
Each request: random delay 0..300 ms.
Network partition starts at random moment.
~~~

Strengths:

- Explores unexpected interleavings.
- Produces realistic tail latencies and varied retry traffic.

Drawback: hard to reproduce unless you record **seeds, targets, timings, and event histories**.

### Combine both

Use deterministic faults to **verify known counterexamples stay fixed**, then use randomized chaos to uncover new edge cases—while preserving seeds for reproducibility.

## 35. Timing faults relative to transaction phases

Never inject faults only at “random wall times.” For critical writes, expose phase hooks in test builds:

~~~text
BEFORE_RECEIVE
AFTER_RECEIVE_BEFORE_VALIDATE
AFTER_VALIDATE_BEFORE_COMMIT
AFTER_COMMIT_BEFORE_ACK
AFTER_ACK_BEFORE_REPLICA_CATCHUP
~~~

Example:

~~~text
Test: AFTER_COMMIT_BEFORE_ACK
Expected:
  Client outcome may be unknown.
  Server committed exactly one business intent.
  Retried same requestId returns same result.
~~~

This is **phase-aware fault injection**, catching timing bugs that external network chaos rarely hits deterministically.

**Never ship unprotected test hooks into production** where external callers can trigger them. Confine hooks to test builds, isolated labs, or strictly authorized harnesses.

## 36. Read-after-write when retrying onto another replica

Suppose:

~~~text
Client write x=7 -> ACK from a local path.
Replica A: x=7
Replica B: x=7
Replica C: x=5 (lagging behind)
~~~

The client reads immediately afterward, yet the driver routes to C because A disconnected.

If the API only promises **eventual consistency**, returning `x=5` during convergence fits contract.

If the API promises **read-your-writes** or **linearizability**, the read path must enforce consistency levels, session tokens/version watermarks, or equivalent protocols.

### Questions to ask in tests

1. Which reads are allowed to be stale?
2. Under what condition are writes ACKed?
3. Do retries switch coordinators or replicas?
4. Do reads carry session/version tokens?
5. Upon healing, does the lagging replica converge?

**Do not label every stale read a bug** if eventual consistency permits it; equally, never mask stale reads when the API promises strong freshness.

## 37. Retrying writes under LWW can misorder state

Some engines resolve conflicts using timestamps / last-write-wins (LWW).

Schedule:

~~~text
T0: Client sends status=PAID, request W1.
T1: W1 stalls in transit.
T2: Client or workflow writes status=SHIPPED, W2.
T3: Delayed retry of W1 arrives late.
~~~

If the retry of W1 receives a fresh timestamp or executes unconditionally, state can regress from `SHIPPED` back to `PAID`.

### Defenses

- Version checks and conditional updates.
- Authoritative sequence-based ordering.
- Intent-level idempotency.
- State machines forbidding backward transitions.
- Matching read/write consistency levels.

**Request-ID idempotency and valid state-transition enforcement are two separate defenses.** Deduplicating W1 does not prevent an un-ordered early W1 arriving *after* W2 from overwriting W2 unless transitions or versions block it.

## 38. Circuit breakers and backpressure

When a node times out repeatedly, callers can apply a **circuit breaker** to pause traffic to it temporarily:

~~~text
CLOSED    -> send normally
OPEN      -> fail fast / reroute per policy
HALF_OPEN -> permit bounded probes
~~~

This curbs retry storms, provided:

- You never route strong-consistency ops to stale replicas in violation of contract.
- Breakers do not stay `OPEN` permanently after node recovery.
- Probes are capped to avoid overload.
- Health checks test the real operation path, not just TCP pings.

**Backpressure** matters equally: when pools or queues saturate, shed load or throttle admission rather than queueing infinitely toward mass timeouts.

## 39. Hedged requests: lower latency at higher load

Some clients dispatch a **backup request** to another replica when the first stalls:

~~~text
T0: Read sent to Replica A.
T1: A still stalled, send backup read to B.
T2: B responds fast, client consumes B's answer.
~~~

Hedging can lower p99 on **selected idempotent reads**, at the cost of extra DB and network load. When a cluster is already saturated, unrestricted hedging deepens overload.

### Beware hedged writes

Never hedge a non-idempotent write across two replicas or servers without deduplication and commit guarantees. “Fastest reply wins” is not a consistency model for inventory updates.

Measure in experiments:

- Hedging trigger rate.
- Extra requests generated.
- Whether p99 improves or degrades.
- Extra load placed on peer replicas.
- Whether freshness or business invariants ever break.

## 40. Slow quorum members and leader elections

In a replica set or consensus cluster, one slow node impacts:

- Heartbeats.
- Quorum liveness.
- Leader elections.
- Log replication.
- Commit index advancement.
- Read-index / lease-based reads.

If enough nodes slow down that a majority cannot respond in time, write throughput plunges or strong writes halt.

### Claims to avoid in tests

“The node is still UP, so the leader cannot change” — false in general. Health dashboards differ from consensus failure detectors and election rules.

“A leader change guarantees data loss” — also false. Sound consensus protocols transition leaders while preserving committed safety.

Measure:

- Term/epoch transitions.
- Election duration and churn.
- Log and replication lag.
- Committed vs. uncommitted writes.
- Strong-read correctness right after leadership changes.

## 41. Network recovery and data convergence

When the fault clears, **never stop the test immediately**:

~~~text
Fault OFF
   |
   v
Reconnect
   |
   v
Replica catch-up / repair
   |
   v
Backlog drains
   |
   v
Latency returns to baseline
   |
   v
Business reconciliation
~~~

Check:

1. Do nodes reconnect automatically?
2. Does streaming/repair backlog drain cleanly?
3. Do ACKed mutations survive restarts?
4. Did any duplicate orders or charges slip through?
5. Do circuit breakers and connection pools recover?
6. Could a returning stale replica resurrect deleted/TTL data?
7. How long does p99 take to stabilize?

**Recovery time is itself a primary test output**, not merely the timestamp when network rules were removed.

## 42. Consistency when a stale replica rejoins

Three replicas A, B, and C:

~~~text
T0: A, B, C hold value=1.
T1: C loses connectivity.
T2: A/B write value=2, ACK per policy.
T3: A/B apply a DELETE or TTL expiration.
T4: C rejoins still holding value=1.
~~~

The cluster must bring C into alignment and **prevent old values from resurrecting illegally**.

In tombstone/anti-entropy engines, offline duration, tombstone grace periods, and repair schedules govern safety. Never tweak grace windows or disable repair just to make lab tests “finish faster” and claim production safety.

## 43. Test matrix for loss, disconnections, and slowness

| Test ID | Injected fault | Workload | Primary observations |
| --- | --- | --- | --- |
| L01 | 1% packet loss | Key `GET`s | p95/p99, retransmissions |
| L02 | 10% packet loss | Key `GET`s | Timeouts, retry budgets |
| L03 | 100% burst loss for 5s | Mixed R/W | Retry synchronization, recovery |
| L04 | Drop response direction | Idempotent `POST` | Unknown outcomes, duplicate checks |
| L05 | Drop before server receives | Idempotent `POST` | Safe retry completes intent |
| D01 | TCP RST | Pooled reads | Reconnects, pool cleanup |
| D02 | Silent blackhole | Reads/writes | Total deadlines and half-open detection |
| D03 | 2–1 replica partition | Strong writes | Quorum and safety |
| D04 | Partition client -> leader | Mixed workload | Elections and rerouting |
| D05 | Unidirectional partition | Conditional writes | Ambiguous outcomes |
| S01 | Delay one replica 1s | Quorum reads | Tail latency |
| S02 | 10s GC pause | Leader/coordinator | Failovers and stale lock holders |
| S03 | Elevated disk latency | Write-heavy | Commit latency and backpressure |
| S04 | Bandwidth cap | Replication | Lag, backlog, write latency |
| S05 | Slow post-commit callback | `POST` | Late ACKs, retry deduplication |
| R01 | Restore connectivity | Mixed workload | Catch-up and convergence |
| R02 | Stale node rejoins | Reads/tombstones | Zero data resurrection |

**This matrix is a catalog of ideas**, not a uniform pass/fail oracle across Cassandra, MongoDB, Redis, and DynamoDB. Document consistency policies and invariants before every test.

## 44. Experiment abort criteria

Even in staging, fault injection can spill over onto shared services.

Example abort conditions:

- Wrong network interface or node scope targeted.
- Error rates spilling into unrelated services.
- CPU, disk, or connection pools breaching safety ceilings.
- Disk filling up from replication/repair backlogs.
- Admin SSH/control plane access degrading.
- Quorum eroding below safe recovery margins.
- Real production/user data detected inside the test environment.

### Post-abort recovery

1. Remove toxics/rules at the exact place they were injected.
2. Confirm bidirectional network connectivity restored.
3. Verify cluster membership and quorum health.
4. Wait for replication and repair to complete per policy.
5. Reconcile data against the oracle and inspect leaked resources.
6. Mark the experiment closed only after returning to defined steady state.

**Cleanup is a mandatory test stage**, never “optional if time permits.”

## 45. Anti-patterns in distributed fault testing

| Anti-pattern | Why it is wrong | Proper approach |
| --- | --- | --- |
| Stopping one node and calling it “packet loss” | Crash differs from partition | Test each fault mode distinctly |
| Measuring HTTP 200 counts only | Invariants can silently break | Reconcile committed business state |
| Treating timeouts as definite failures | ACKs drop post-commit | Model unknown outcomes + idempotency |
| Retrying `POST` with a new request ID | Causes duplicate effects | Reuse stable idempotency keys |
| Retrying all errors endlessly | Triggers retry storms | Deadlines, budgets, backoff, jitter |
| Treating p99 as a hard upper bound | p99 is not a worst-case SLA | Separate SLOs from safety invariants |
| Injecting 10% packet loss and expecting 10% request failures | TCP retransmits packets | Measure actual request outcomes |
| Testing random packet loss only | Misses burst drops and partitions | Add correlated faults |
| Testing symmetric drops only | Misses one-way ACK loss | Test asymmetric faults |
| Only killing DB processes | Misses half-open sockets | Test silent blackholes |
| Tracking average latency only | Hides tail latency | Measure p95/p99, queues, and pools |
| Seeing a node `UP` and assuming fresh data | Replicas can lag behind | Verify lag and repair convergence |
| Relying on health pings instead of write paths | Pings differ from commit paths | Use path-aware checks |
| Expecting HTTP 200 for strong writes on a minority partition | Violates safety | Treat rejection as success |
| Ending the test the moment faults clear | Backlogs aren't drained yet | Observe full convergence |
| Increasing retries at every layer | Multiplicative amplification | Centralize retry policies |
| Substituting `sleep` for packet drops | Skips TCP/transport semantics | Inject faults at the real layer |
| Running `tc` on production SSH interfaces | Risks locking out admins | Use lab namespaces/proxies |
| Treating one passing run as universal proof | Narrow interleaving coverage | Pair regression + randomized histories |
| Not saving seeds/timestamps/configs | Bugs become unreproducible | Log full test provenance |

## 46. Complete test plan for an order service

Suppose a service exposes:

~~~text
POST /orders
GET  /orders/{orderId}
POST /inventory/reserve
~~~

Business invariants:

~~~text
Each requestId creates at most one order.
Inventory never oversells.
Confirmed orders are never lost within contracted fault tolerances.
~~~

### Workload

- 100 simulated clients carrying stable request IDs.
- Subset of clients racing on a hot SKU.
- Read-after-write verification queries.
- Mix of eventual read-model lookups and authoritative reads.

### Fault phases

1. Steady-state baseline.
2. Drop client -> API before server receipt.
3. Drop ACK after server commit.
4. Delay replica C.
5. 2–1 network partition.
6. Heal partition and drain retries.
7. Restart the previously isolated replica.

### Expected behavior

- Zero duplicate orders for any `requestId`.
- Zero double inventory deductions under retries.
- Minority side rejects strong operations cleanly when lacking quorum.
- Eventual reads stay within staleness bounds; strong reads never lie.
- Replicas converge and metrics normalize post-heal.
- Zero requests hang indefinitely past deadlines.

### Artifacts to archive

~~~text
run_id
fault_config
timeline
request_ids
client_observations
server_commit_log
replica_versions
metrics_before_during_after
reconciliation_report
cleanup_confirmation
~~~

**Never present a green dashboard screenshot alone** as proof a chaos test passed.

## 47. Practice exercises

### Exercise 1 — Request loss or ACK loss?

A client creates an order and gets a timeout. Draw two schedules: request never reached DB vs. DB committed and ACK dropped. Why can't the client tell them apart from the timeout alone?

**Hint:** multiple distinct server states yield the exact same client observation.

### Exercise 2 — Unsafe retries

`POST /orders` deducts inventory once per call with no idempotency key. A client times out and retries three times. List all possible deduction counts and how to protect the endpoint.

**Hint:** timeouts never tell which attempts committed; enforce deduplication and atomic conditional updates.

### Exercise 3 — Packets vs. requests

A network drops 5% of packets. Why can't you conclude 5% of HTTP requests fail?

**Hint:** TCP retransmissions and multi-packet payloads.

### Exercise 4 — One-way fault

A sends a request to B successfully, while all `B -> A` traffic drops. What might B log and what does A see?

**Hint:** B commits; A times out.

### Exercise 5 — RST vs. blackhole

Why do instant connection-reset tests miss silent links that send neither FIN nor RST?

**Hint:** half-open sockets and differing timeout triggers.

### Exercise 6 — Network delay vs. slow handler

Two requests take 1 second each: one from network RTT, one from slow DB execution. Propose metrics and fault hooks to separate them.

**Hint:** latency decomposition across client, proxy, and handler.

### Exercise 7 — 2/3 Quorum

Replicas A and B reply fast; C is disconnected. In a model requiring 2/3, can operations finish? Beyond raw replica count, what else must hold?

**Hint:** versions, commit protocols, and cluster membership.

### Exercise 8 — Minority partition

Three replicas split 2–1. A client sends a strong write to the single-node side. Why is returning `unavailable` often the right behavior?

**Hint:** safety outranks accepting conflicting writes.

### Exercise 9 — Retry storms

A three-tier service lets each layer try up to three times. Why can DB attempts multiply dramatically during outages?

**Hint:** retry counts multiply across uncoordinated layers.

### Exercise 10 — Jitter

Design exponential backoff with full jitter for the first three retries starting at `base=100 ms`. Explain why randomizing beats fixed 100/200/400 ms across clients.

**Hint:** breaks synchronized retry waves.

### Exercise 11 — Total deadlines

Client total deadline is 1.5 s, per-attempt timeout 1 s, backoff 500 ms. After attempt 1 times out, how much time remains? What should happen if remaining budget is too tiny?

**Hint:** never exceed total deadline budget.

### Exercise 12 — Read retry onto a stale replica

Initial read from A fails, driver switches to C which lacks recent writes. Is stale data acceptable under eventual consistency? What about under read-your-writes?

**Hint:** check the promised consistency contract.

### Exercise 13 — Hot keys

10,000 clients update one hot key; its node slows down and everyone retries. Why can increasing retries reduce goodput?

**Hint:** queuing buildup and retry amplification.

### Exercise 14 — Toxiproxy

Draw `client -> proxy -> DB`. If the driver discovers peer replicas directly and connects straight to them, does the proxy still control all traffic?

**Hint:** only traffic traversing the proxy is shaped.

### Exercise 15 — Netem

Which traffic direction does `tc qdisc ... netem loss 10%` on a lab egress interface affect? Why must both request and response directions be tested?

**Hint:** egress direction and asymmetric failure paths.

### Exercise 16 — Post-restore verification

Node C was offline while A/B wrote and deleted records. When C returns, what must be verified beyond node status `UP`?

**Hint:** repair completion, tombstones, and version convergence.

### Exercise 17 — Java demo

Run `FaultRetryDemo.java`. Why does retrying `req-B` with the same ID leave order count unchanged, while `req-B-new` increments it?

**Hint:** the server deduplicates using a map keyed by `requestId`.

### Exercise 18 — Production vs. demo code

In the Java demo, `synchronized` and `HashMap` guard a single JVM. If three server instances run and restart, what changes are required?

**Hint:** durable shared state, atomic commits/dedup, and distributed concurrency handling.

### Exercise 19 — Post-commit ACK loss

Build a fault hook targeting `AFTER_COMMIT_BEFORE_ACK`. Specify the invariants and log fields to inspect.

**Hint:** one business intent, one side effect, possibly unknown client observation.

### Exercise 20 — Circuit breakers

A circuit breaker opens on a slow replica. Why might failing reads over to another replica work for eventual reads yet break strong reads?

**Hint:** consistency and freshness guarantees must still hold.

### Exercise 21 — Hedged requests

When p99 spikes, the client sends a backup read to replica B. State two benefits and three risks of hedging while a cluster is already overloaded.

**Hint:** trims tail latency while raising QPS and staleness risk.

### Exercise 22 — Slow leader

A leader keeps heartbeating while commits stall. Which metrics separate replication lag, disk stalls, and election churn?

**Hint:** commit index, per-replica lag, disk latency, and term transitions.

### Exercise 23 — Reproducible experiments

Write a YAML test plan for 10% one-way packet loss over 60 seconds at 1,000 simulated point reads/s, including baseline, source/destination, cleanup, and abort triggers.

**Hint:** record RNG seeds and exact impaired link direction.

### Exercise 24 — Protecting business invariants

A seat-booking API must ensure one seat has at most one owner. Inject ACK loss after commit and have two clients retry concurrently. Which invariants do you reconcile?

**Hint:** inspect committed DB state and idempotency records, not just HTTP replies.

### Exercise 25 — Fault matrix

Create a table covering random packet loss, silent blackhole, and slow nodes—listing metrics, expected client exceptions, and post-recovery behavior for each.

**Hint:** a single underlying fault can yield varied exceptions depending on timeouts and protocols.

### Exercise 26 — Duplicate business events

An order service writes the DB and then publishes an event; a lost DB ACK triggers a client retry. Why might DB-level deduplication alone miss duplicate events if publishing is a separate step?

**Hint:** transactional outbox handoff and consumer idempotency.

### Exercise 27 — SLOs vs. safety

During a fault test, error rates climb while zero double bookings occur and the minority rejects writes. Why can this pass safety even if availability SLOs dipped?

**Hint:** keep safety, liveness, and performance distinct.

### Exercise 28 — Multi-DC NoSQL

A client in DC-A writes with local quorum, then immediately reads from DC-B across a WAN with 30% packet loss. Distinguish local write ACK, cross-DC replication lag, and read freshness.

**Hint:** never equate local commit with global replica visibility.

### Exercise 29 — Client pool leaks

After a 30-second blackhole, open connections climb and stay high post-restore. Propose metrics and hypotheses to diagnose the leak.

**Hint:** pool wait times, open socket counts, reconnect storms, and close-on-timeout behavior.

### Exercise 30 — End-to-end test plan

Design an experiment with 100 order clients, one coordinator slowed by 2 seconds, one replica dropping responses, and clients retrying up to three attempts. Document:

1. Fault targets, directions, and duration.
2. Request IDs and commit phases.
3. Retry budgets, deadlines, and jitter.
4. Expected quorum behavior.
5. Order and inventory invariants.
6. Telemetry and cleanup procedures.
7. Post-recovery reconciliation.

**Hint:** every confirmed valid request must map to one business effect; timeouts may reflect unknown outcomes.

## 48. Pre-signoff checklist for fault tests

A packet-loss, disconnection, or slow-node test should answer:

1. Which **path, direction, and network layer** received the fault?
2. Is there a reproducible steady-state baseline and workload?
3. Is loss measured per packet or per request?
4. Were faults tested both **pre-request** and **post-commit pre-ACK**?
5. Are total deadlines and per-attempt timeouts enforced accurately?
6. Are retries bounded with backoff and jitter?
7. Is retry-induced extra QPS measured?
8. Does `requestId` stay constant across retries?
9. Is server deduplication atomic and durable across the required scope?
10. Are client error messages kept distinct from server commit outcomes?
11. Were strong operations verified under quorum loss?
12. Were eventual reads and read-your-writes checked against contract?
13. Were **asymmetric** partitions tested?
14. Were both TCP RST and silent blackholes tested separately?
15. Were slow handlers, disks, and GC tested alongside network delays?
16. Were connection pools, threads, and in-flight gauges monitored?
17. Were p95/p99 measured instead of averages alone?
18. Was replication/repair lag tracked after restoration?
19. Were committed business effects reconciled against original intents?
20. Were blast-radius limits and abort criteria clearly set?
21. Were rules/proxies/namespaces cleaned up and baseline traffic verified?
22. Were fault seeds, timelines, and traces archived for reproducibility?
23. Are test limitations explicitly documented?

Simply noting **“unplugged one node and the cluster kept running”** proves nothing about retry safety, deduplication, or read/write consistency.

## 49. Summary

Key takeaways when **testing packet loss, disconnections, and slow nodes**:

1. **Packet loss, connection resets, silent blackholes, and slow responses are distinct faults.** Test them separately by source, destination, direction, and layer.
2. **Timeouts never settle commit outcomes.** Requests may never have arrived or may have committed before the ACK dropped—making blind write retries especially dangerous.
3. **Enforce idempotency at the server/commit boundary.** Retry intents using stable request IDs with atomic/durable deduplication and payload mismatch checks.
4. **Retries carry real cost.** Bound total deadlines, max attempts, retry budgets, and jittered backoff while preventing multi-layer amplification.
5. **Slow nodes can hurt more than hard crashes.** They pin threads and pools, spike p99, and spark cascading retry storms.
6. **Quorums and partitions dictate strong-operation availability.** Minority sides must reject writes when needed to preserve safety.
7. **Reconnecting does not mean data has converged.** Verify repair, stale reads, tombstones, and time-to-steady-state recovery.
8. **Match tooling to the layer:** proxies for proxied paths, `tc netem` for lab packet emulation, failpoints for commit boundaries, and JVM simulators for deterministic schedules.
9. **Measure safety, liveness, and performance together.** A passing chaos test verifies business invariants, p95/p99, zero duplicates, and authoritative state—not just HTTP 200 counts.
10. **Make experiments controlled and reproducible.** Record workloads, seeds, fault configs, timelines, cleanups, and conclusion boundaries.

**Guiding rule:** before claiming “clients retry safely during slow nodes or disconnects,” simulate both **request lost before server** and **ACK lost after commit**, and prove from database state that **both schedules end with the exact expected business effect**. Only then expand outward to packet loss, partitions, and full-cluster recovery.
