# Latency, Divergent Clocks, and the Lack of an Instantaneous Global View

A user places an order through an application. Server A receives the request, writes the order to the database, and then sends a message to Server B to deduct inventory. For a few milliseconds or a few seconds, the UI, the database, and the inventory service may display **different states**. If A's clock runs faster than B's clock, B's log may even record a timestamp **earlier** than A's log, even though B only acted after receiving the message from A. A client-side timeout does not prove the order was not created either: the response may have been lost after a successful write.

This is not necessarily a bug where "the computer is running wrong." These are consequences of three fundamental facts:

1. **Communication has latency:** information takes time to travel from one node to another and may wait in queues.
2. **Each node has its own clock and local state:** clocks have different offsets, adjustments, and uncertainty bounds; a process sees only what it has observed.
3. **There is no free instantaneous global view:** a node does not automatically know all states and events at other nodes simultaneously.

In the **Distributed Systems** chapter, we connect logic, graphs, algorithms, data structures, operating systems, networking, and databases to understand how to design programs that **do not confuse timestamps with causality**, do not confuse timeouts with failures, and do not assume all replicas always see the same state.

**Learning objectives:** after this lesson, you can distinguish transmission latency, physical clocks, and logical clocks; analyze clock offset/drift; use the *happens-before* relation, Lamport clocks, and vector clocks to reason about ordering; understand consistent snapshots; and apply these principles to timeouts, deadlines, leases, logs, replication, transactions, and real-world APIs.

## 1. Distributed Systems: Multiple Processes, Multiple Memories, Multiple Views

A **distributed system** consists of computational components that communicate over communication mechanisms and coordinate to provide shared functionality. Components may reside across multiple physical machines, VMs, containers, or processes; what matters is that **they do not have a shared instantaneous memory state with arbitrary guarantees** and typically must exchange messages across boundaries.

### A Three-Service Example

```mermaid
flowchart LR
    U["User Application"] --> A["A: Order API"]
    A --> D[("Database")]
    A --> B["B: Inventory service"]
    B --> C["C: Notification service"]
    C --> U
```

At the moment A has just written the order to the DB:

- A may know the result of the write command.
- B **may not yet** have received the inventory deduction message.
- C **may not yet** know there is a new order.
- The user may still see an old UI because the HTTP response has not arrived.

The set of states each node observes depends on **what information has arrived, what has been processed, and the consistency mechanisms** of each component.

### "Node" and "State" Have Multiple Levels

A node can have:

- Private RAM state of the process.
- Committed records in a database.
- A queue of messages received but not yet processed.
- User cache or reverse proxy cache.
- Logs written to a buffer but not yet synced to durable storage.

Therefore, the statement "A knows event X" must be clarified: **has process A received the message, parsed it, stored it, committed it, or produced a business side effect?**

### There Is No Omniscient Observer

Even a centralized dashboard must receive metrics/logs over the network. When it displays "all nodes are healthy," it actually has **observations from different points in time**, which may already be delayed. A dashboard does not bypass communication limits merely because data is displayed together on a single screen.

## 2. Latency: Messages Do Not Arrive the Instant They Are Sent

A request from A to B must pass through the runtime, kernel, NIC, physical links, routers/switches, transport layer, application queues, and B's processing schedule. A conceptual model can be used:

\[
T_{\mathrm{end\ to\ end}}
=T_{\mathrm{client}}+T_{\mathrm{network}}+T_{\mathrm{server}}
+T_{\mathrm{dependencies}}+T_{\mathrm{return}}.
\]

This is a way to **decompose the latency of an interaction**, not to imply all steps always run sequentially or without overlap; actual execution may involve parallelism, retries, queueing, and multiple buffering layers.

### Four Components of Latency on a Single Network Hop

\[
d_{\mathrm{hop}}
=d_{\mathrm{processing}}+d_{\mathrm{queue}}
+d_{\mathrm{transmission}}+d_{\mathrm{propagation}}.
\]

- **Processing:** inspecting headers, routing, or applying policies.
- **Queueing:** waiting behind other packets when resources are busy.
- **Transmission:** time to push `L` bits onto a link of rate `R`, approximately `L/R`.
- **Propagation:** signal traveling across distance `d` at speed `v`, approximately `d/v`.

Beyond network latency, a service can be slow due to GC pauses, CPU starvation, blocked threads, exhausted connection pools, or database locks.

### Quantitative Example

Suppose a call has:

| Component | Assumed Time |
| --- | ---: |
| Client A request preparation | 2 ms |
| Network A→B | 12 ms |
| Queueing at B | 8 ms |
| B processing and DB read | 30 ms |
| Network B→A | 15 ms |

In a sequential model:

\[
T=2+12+8+30+15=\boxed{67\ \mathrm{ms}}.
\]

One should not assume network latency is always the largest factor: **38 ms at B** in this example already exceeds the 27 ms of two-way network transit.

## 3. RTT Does Not Tell You the Exact One-Way Latency

**Round-trip time (RTT)** is the time from when A sends a probe/request until A receives the corresponding response. It does not equal "A→B latency" without additional assumptions.

In the model:

\[
\mathrm{RTT}=d_{A\to B}+t_{\mathrm{B\ processing}}+d_{B\to A}.
\]

The forward path and return path can be **asymmetric**; B also needs processing time before sending the response.

### Example

Measuring RTT = 80 ms does not mean A→B = 40 ms. It could be:

- A→B = 10 ms.
- B processing = 5 ms.
- B→A = 65 ms.

Or other distributions summing to 80 ms.

### Measuring One-Way Delay Requires Clock Synchronization

If A records a timestamp when sending and B records a timestamp when receiving, to subtract the two values as **one-way transmission time**, you must know that both clocks share a common time scale and that their offset lies within appropriate bounds. Otherwise, the result can even be **negative** even though the packet arrived after it was sent.

For this reason, **measuring RTT using the same clock at A** is usually easier than measuring one-way delay between A and B; even though RTT still includes noise from processing, network queues, and endpoints.

### Distribution Matters More Than a Single Value

A call may have an average RTT of 20 ms yet occasionally spike to 2,000 ms. With a 200 ms timeout, those spikes can trigger retries and overload the service. One must measure **p50, p95, p99, timeout rate, and distribution under load**, not just the average.

## 4. Local Timelines: Which Events Does Each Node See?

Consider A sending a request, B receiving it, and B replying:

```mermaid
sequenceDiagram
    participant A as Node A
    participant B as Node B
    Note over A,B: Each node has its own clock and queue
    A->>B: M1: request
    Note right of B: B receives and processes M1
    B-->>A: M2: response
    Note left of A: A receives M2
```

From this protocol, we are certain of several **causal** relationships:

1. A sends M1 **before** B receives M1.
2. B receives M1 **before** B sends M2 if the response is produced in reply to M1.
3. B sends M2 **before** A receives M2.

We know these relationships **even if A's and B's clocks display different values**.

### Independent Events

Suppose C writes an unrelated file while A sends M1. If there is no message path or control dependency linking C to the A–B chain, we have no basis to say C's action **happened causally before** or after A's action. The two events can be regarded as **concurrent** under the causal model.

**"Concurrent" in event theory does not necessarily mean two CPUs execute at the exact same nanosecond.** It means that given the available causal information, neither `a\to b` nor `b\to a` is established.

## 5. Physical Clocks and a Machine's Local Clocks

Each machine typically has different time sources and mechanisms for providing time:

- **Wall-clock (calendar time):** represents points in time such as UTC date/time, used for logs, schedules, certificates, and data timestamps.
- **Monotonic clock:** a time scale used for measuring durations and deadlines, designed not to jump backward due to ordinary calendar clock adjustments per OS/runtime contract.
- **CPU/performance counters:** count cycles or provide time measurements with their own assumptions and limitations.

### Wall-Clocks Can Jump

Wall-clocks can be adjusted due to NTP, manual clock resets, VM migrations, time-source glitches, or administrative actions. If a clock is stepped backward:

```text
Before adjustment:  12:00:10
After adjustment:   12:00:02
```

then the difference between two wall-clock reads can be negative, even though the program kept moving forward. Therefore, **wall-clocks are not a good default choice for measuring timeouts or elapsed time**.

### Monotonic Clocks Are Not UTC Calendar Time

Monotonic time makes calculating `t_end - t_start` more reliable against calendar clock adjustments. However, a value like `monotonic() = 123456.7` on machine A **has no meaning when compared directly** to a value on machine B; local clock epochs and scales are not unified across hosts.

In addition, depending on the API/OS, monotonic time may have different rules regarding **machine suspend time**, rate adjustments, and resolution; one must read the specific API contract if those cases matter.

### Python: Measuring Duration with Monotonic Time

```python
import time

start = time.monotonic()
# ... perform an operation ...
elapsed_seconds = time.monotonic() - start
print(f"Elapsed: {elapsed_seconds:.3f}s")
```

`time.time()` provides wall-clock time relative to the Unix epoch in many environments; use it to **record when an event occurred**, not by default for measuring accurate durations across clock changes. When timezone-aware timestamps are needed, use an explicit UTC format and source at the application layer.

## 6. Clock Offset, Skew, Drift, and Uncertainty

Two physical clocks can be modeled approximately as:

\[
C_A(t)=t+\theta_A(t),\qquad
C_B(t)=t+\theta_B(t),
\]

where `t` is the ideal reference time and `\theta_i(t)` is the **offset** (clock error) of node `i`.

### Offset: Difference at a Point in Time

Suppose at reference time `t=100.000` s:

- A displays `100.008` s.
- B displays `99.995` s.

Their offsets relative to the reference are respectively:

\[
\theta_A=+8\ \mathrm{ms},\qquad
\theta_B=-5\ \mathrm{ms}.
\]

Hence A is **13 ms ahead of B**. This does not mean a message A→B must take 13 ms.

### Skew: Terminology Can Be Ambiguous

In many texts, **clock skew** refers to the difference between two clocks at a point in time; elsewhere `skew` is used near the sense of rate difference. Therefore, it is clearer to explicitly write **offset (ms)** and **drift/rate error (ppm)** when measuring, avoiding arguments over naming alone.

### Drift: Unequal Clock Rates

A clock can run slightly fast or slow over time. Rate error is commonly expressed in **parts per million (ppm)**:

\[
1\ \mathrm{ppm}=10^{-6}\ \text{relative rate}.
\]

If a clock runs `20\ \mathrm{ppm}` fast relative to a stable reference, after one hour the drift accumulated due to rate error is approximately:

\[
3600\times20\times10^{-6}
=0.072\ \mathrm{s}
=72\ \mathrm{ms}.
\]

This is an **estimate** assuming constant rate error and ignoring clock adjustments. Without frequent synchronization, the offset can continue to grow.

### Accuracy, Resolution, and Uncertainty

- **Resolution:** the smallest step an API/clock can represent.
- **Precision/repeatability:** spread/variance across repeated measurements.
- **Accuracy:** how close the reading is to true reference time.
- **Uncertainty bound:** guaranteed or modeled interval of possible error.

An API displaying nanoseconds **does not mean** that time is accurate to one nanosecond relative to UTC on another machine.

## 7. Network Time Synchronization: NTP, PTP, and Their Limits

Machines can adjust their clocks using **Network Time Protocol (NTP)**, **Precision Time Protocol (PTP)**, or other synchronization mechanisms. The goal is to reduce error relative to a reference time source, not to give the entire system an absolute shared "now" or instantaneous state observation.

### How NTP Estimates Offset and Delay

A time-exchange model uses four timestamps:

- `t_1`: client A sends request according to clock A.
- `t_2`: server B receives request according to clock B.
- `t_3`: server B sends response according to clock B.
- `t_4`: client A receives response according to clock A.

```mermaid
sequenceDiagram
    participant A as Clock A
    participant B as Clock B
    Note left of A: t1: send
    A->>B: NTP request
    Note right of B: t2: receive
    Note right of B: t3: send
    B-->>A: NTP response
    Note left of A: t4: receive
```

In the simple standard model, the estimated **offset of B relative to A** is:

\[
\widehat{\theta}_{B-A}
=\frac{(t_2-t_1)+(t_3-t_4)}{2}.
\]

And the estimated **network round-trip delay** excluding B's processing time is:

\[
\widehat{\delta}
=(t_4-t_1)-(t_3-t_2).
\]

Both formulas assume nearly stable clock rates during the exchange and estimate offset assuming **nearly symmetric two-way delay**. If A→B and B→A delays differ, the estimated offset can be biased.

### Four-Timestamp Example

Given (in the same ms unit on both clocks as in the exchange model):

\[
t_1=1000,\quad t_2=1020,\quad t_3=1025,\quad t_4=1045.
\]

Then:

\[
\widehat{\theta}_{B-A}
=\frac{(1020-1000)+(1025-1045)}{2}=0\ \mathrm{ms},
\]

\[
\widehat{\delta}
=(1045-1000)-(1025-1020)=40\ \mathrm{ms}.
\]

This is only **a single measurement**; it does not prove the clocks are perfectly synchronized. Network load, the layer where timestamping occurs, and multiple samples over time still matter.

### Error Due to Asymmetry

Suppose A→B delay is 10 ms while B→A is 30 ms. If the algorithm assumes both directions are equal, the offset estimation error due to asymmetry has magnitude **10 ms** in that ideal model:

\[
\left|\frac{10-30}{2}\right|=10\ \mathrm{ms}.
\]

Thus, a small RTT is **not enough** to infer cross-machine timestamp accuracy below 1 ms.

### How PTP Differs from NTP at an Abstraction Level

PTP is typically used in environments needing higher synchronization precision, with designs and capabilities supporting **hardware timestamping** and compatible network equipment per configuration. PTP does not automatically guarantee every system achieves microsecond or nanosecond accuracy; results depend on hardware, topology, asymmetry, time sources, and configuration.

### Leap Seconds, Timezones, and Clock Smear

- **UTC** is a widely used time reference system.
- **Timezone** is a local time display rule; do not store timestamps simply as `2026-11-29 09:00` without a timezone if exchanging data across regions.
- **Leap seconds** and handling policies like clock smearing can cause time representations/scales to differ across systems.
- **Unix timestamps** are not a complete physical model of all calendar/UTC phenomena; precise conventions are needed when building time-sensitive systems.

For general application logs, a **UTC timestamp format with explicit offset**, along with clock-sync context and request ID, is usually much more useful than displaying local time without an offset.

## 8. Why Physical Timestamps Do Not Determine Causal Order

Suppose A sends a message to B. When sending, A logs:

```text
A: send event at 12:00:00.120
```

When receiving, B's clock is running 200 ms behind A, so B logs:

```text
B: receive event at 11:59:59.950
```

If you sort logs by raw timestamp, B's receive event appears **before** A's send event. That does not prove B received data before A sent it; it proves that **the two clocks do not produce a reliable physical time ordering given their current error**.

### Two Different Kinds of Order

1. **Physical/real-time order:** which event occurred earlier in real time; inferring this from timestamps requires sufficiently strong clock bounds.
2. **Causal order:** which event can influence the other through execution order and communication.

Receiving a message always comes **after sending that message** in ordinary causality, even if the receiver's wall-clock reading is smaller.

### You Cannot Fix This by Adding a Few Milliseconds to Logs

If you take B's timestamp and add 200 ms using an offset measured earlier in the day, the clock may have drifted or NTP may have adjusted it. A fixed additive offset does not solve:

- Changing clock rates.
- Asymmetric delays.
- Timestamps generated at different layers.
- Multiple timezones and representations.
- Ordering of events that have **no causal relationship**.

The solution must match the **right kind of question**: use monotonic clocks to measure durations; use logical metadata to check causality; use an appropriate coordination/commit mechanism to establish transaction order.

## 9. Lamport's Happens-Before Relation

In a message-passing model, Leslie Lamport introduced the **happens-before** relation, denoted:

\[
a\to b.
\]

This relation is built from three rules:

1. **Local order:** if events `a` then `b` are executed sequentially within the same process, then `a\to b`.
2. **Send and receive:** if `a` is the sending of a message and `b` is the corresponding receipt of that message, then `a\to b`.
3. **Transitivity:** if `a\to b` and `b\to c`, then `a\to c`.

If `a\not\to b` and `b\not\to a`, the two events are **causally concurrent**:

\[
a\parallel b.
\]

### Illustrative Diagram

```mermaid
sequenceDiagram
    participant P as Process P
    participant Q as Process Q
    participant R as Process R
    Note left of P: a: prepare
    P->>Q: m1
    Note right of Q: b: receive m1
    Q->>R: m2
    Note right of R: c: receive m2
```

By this relation, `a\to b` and `b\to c`, so `a\to c`, even though P and R never communicated directly.

### Concurrency Is Not a Bug

Two users updating completely separate profiles with no dependency can have concurrent events. There is no need to impose a global order on them just to preserve business correctness.

Conversely, two users modifying **the same balance** requires a mechanism to determine outcomes and enforce constraints; merely knowing "the two operations are concurrent" does **not** ensure their additions are applied safely.

### Happens-Before Is Not a Timestamp

The relation `a\to b` is a **definition based on event/communication structure**, not a comparison of millisecond numbers in logs. It is a **partial order**, because there can exist pairs of events that cannot be causally compared.

## 10. Logical Clocks: Ordering Without UTC Clocks

A **logical clock** assigns logical labels to events to reflect certain ordering properties. It is not a clock for telling "what date today is."

### Lamport Scalar Clock

Each process `P_i` maintains an integer `L_i`, initially 0. A common variant of the rules:

1. **Before each local event** or message send, increment `L_i:=L_i+1`.
2. When sending a message, attach the value `L_i`.
3. When receiving a message carrying timestamp `t`, set `L_i:=\max(L_i,t)+1` to timestamp the receive event.

### Three-Event Example

```text
P1: L=0
  event a: L=1
  send m: L=2; m carries 2

P2: L=0
  event x: L=1
  receive m: L=max(1,2)+1=3
  event y: L=4
```

We have:

\[
\text{send}(m)\to\text{receive}(m),\qquad
L(\text{send}(m))=2<3=L(\text{receive}(m)).
\]

### Key Property and Limitation

If:

\[
a\to b,
\]

then:

\[
L(a)<L(b).
\]

**The converse is not true**: `L(a)<L(b)` does not prove `a\to b`. Two independent events can receive different logical numbers simply because their processes executed other local events.

Lamport clocks impose an **order consistent with causality**, but cannot by themselves detect concurrency just by comparing two numbers.

### Total Order via Tie-Breaker

Events can be ordered by the pair:

\[
(L(e),\mathrm{processId}(e))
\]

using a fixed total order on process IDs, yielding a total order on event labels provided identifiers are unique and the rules are followed properly.

However, **a total sort on logs does not turn two independent operations into synchronized operations**, nor does it automatically guarantee linearizability or transaction correctness.

## 11. Illustrative Implementation of a Lamport Clock

The Python example below illustrates the three operations `tick`, `send`, and `receive`. This is in-memory logic only, without real sockets and without crash/persistence/replay handling.

```python
class LamportClock:
    def __init__(self) -> None:
        self.value = 0

    def tick(self) -> int:
        self.value += 1
        return self.value

    def send(self) -> int:
        return self.tick()

    def receive(self, remote_timestamp: int) -> int:
        if type(remote_timestamp) is not int or remote_timestamp < 0:
            raise ValueError("Invalid logical timestamp")
        self.value = max(self.value, remote_timestamp) + 1
        return self.value


a = LamportClock()
b = LamportClock()

assert a.tick() == 1
stamp = a.send()
assert stamp == 2
assert b.tick() == 1
assert b.receive(stamp) == 3
```

### A Note on Persistence

If a process restarts and resets its logical clock to 0 while old messages can still arrive, labeling events across multiple "process generations" requires **an epoch/incarnation ID, durable counter persistence, or dedicated protocol rules**. You cannot unconditionally preserve ordering properties across restarts using only an in-RAM counter.

### A Note on Security

Logical timestamps received over a network may come from untrusted peers. If an attacker sends an arbitrarily huge number to force a clock to jump abnormally, data structures and logic may suffer range/rate issues. Protocols must authenticate messages and validate domains/identities in production designs.

## 12. Vector Clocks: Knowing Both Causality and Concurrency

Scalar Lamport clocks only guarantee `a\to b\implies L(a)<L(b)`. To distinguish whether two events are **causally related or concurrent**, a classic tool is the **vector clock** in a well-defined process/message-passing model.

With `n` processes, each process `P_i` maintains a vector of `n` integers:

\[
V_i=[v_1,v_2,\ldots,v_n].
\]

Each component tracks known logical step progress at the corresponding process.

### Basic Rules

In a standard variant:

1. When `P_i` has a local/send event, increment `V_i[i]`.
2. When sending a message, attach a copy of the current vector.
3. When `P_j` receives vector `V_m`, take the **component-wise maximum** with its own vector, then increment `V_j[j]` for the receive event.

### Comparison

`V(a)\le V(b)` means **every component** of `V(a)` is less than or equal to the corresponding component of `V(b)`. We define:

\[
V(a)<V(b)
\iff \bigl(V(a)\le V(b)\bigr)\land \bigl(V(a)\ne V(b)\bigr).
\]

In the standard vector clock model with fixed process identities and proper event updates:

\[
a\to b \iff V(a)<V(b).
\]

If two vectors are **incomparable** under component-wise `<=`, the two events are concurrent under that model.

### Two-Process Example

```text
P1 initializes [0,0]    P2 initializes [0,0]

P1 event a: [1,0]       P2 event b: [0,1]

The two vectors are incomparable:
[1,0] ≰ [0,1] and [0,1] ≰ [1,0]
=> a and b are concurrent.

P1 sends m at [2,0] ----> P2 receives:
                            max([0,1],[2,0]) = [2,1]
                            increment P2 component => [2,2].
```

`V(a)=[1,0]<[2,2]`, reflecting `a\to\text{receive}(m)`. Meanwhile event `b` at P2 occurred before receiving `m`, yet is concurrent with `a` at P1.

### Cost of Vector Clocks

Vectors may require **`O(n)` metadata** per timestamp/message if there are `n` independent processes. With hundreds of thousands of dynamic nodes, managing membership, restarts, and vector size is nontrivial. Therefore, real systems often use **dotted version vectors, replica-scoped version vectors, hybrid clocks, or other mechanisms** depending on requirements.

Do not force vector clocks onto every log just because they express causality better: one must weigh **metadata overhead, topology, identity/epoch handling, and semantics**.

## 13. Python Example: Comparing Vector Clocks

The code below illustrates how to compare two vectors and return **before**, **after**, **equal**, or **concurrent**. For equal vectors, they are two labels with identical vector values; **do not automatically infer that two distinct real events are the same event**.

```python
from collections.abc import Sequence


def compare_vectors(a: Sequence[int], b: Sequence[int]) -> str:
    if len(a) != len(b):
        raise ValueError("Both vectors must have the same dimension")
    if any(type(x) is not int or x < 0 for x in [*a, *b]):
        raise ValueError("Vector components must be non-negative integers")

    a_le_b = all(x <= y for x, y in zip(a, b))
    b_le_a = all(y <= x for x, y in zip(a, b))
    if a_le_b and b_le_a:
        return "equal"
    if a_le_b:
        return "before"
    if b_le_a:
        return "after"
    return "concurrent"


assert compare_vectors([1, 0], [0, 1]) == "concurrent"
assert compare_vectors([1, 0], [2, 2]) == "before"
assert compare_vectors([3, 2], [2, 2]) == "after"
assert compare_vectors([2, 2], [2, 2]) == "equal"
```

To apply this correctly over a real network, you must know **which component `i` corresponds to which replica/process**, and handle membership/epoch/restarts. If two systems index components differently and still compare vectors, the conclusions are no longer trustworthy.

### Two Concurrent Writes

Suppose replicas A and B hold the same initial document. A edits the `title` field and B edits the `description` field before receiving each other's updates:

```text
Replica A: version [2,1], edit title
Replica B: version [1,2], edit description
```

The two vectors are incomparable, so the two versions are **concurrent**. Merge strategies can include:

- **Field-level merge** if business rules allow and operations do not conflict.
- **Keeping sibling versions** and letting the user/application resolve them.
- **CRDTs or convergent structures** with explicit rules.
- **Selecting one version** per policy, accepting loss of some updates if that is the contract.

Vector clocks help **detect relationships**, not automatically know whether two payloads can be merged without breaking business semantics.

## 14. Hybrid Logical Clocks (HLC) and Bounded-Uncertainty Timestamps

Systems sometimes want timestamps that:

1. Stay reasonably close to physical time for observability.
2. Reflect causal order when send/receive message events link them.

**Hybrid Logical Clocks (HLC)** are a family of mechanisms combining a physical time component with a logical counter, for example labels of the form:

\[
\mathrm{HLC}=(\mathrm{physicalPart},\mathrm{logicalPart}).
\]

Update rules ensure the logical component distinguishes events when the physical clock does not advance enough or when receiving timestamps from peers. Exact details depend on the **specific HLC algorithm**.

### Intuition Example

```text
A: wall-clock millis = 1000
A: event 1 => HLC (1000, 0)
A: event 2 => HLC (1000, 1)

A sends m carrying (1000, 1)
B: wall-clock millis = 997
B receives m => HLC gets physicalPart at least 1000
                and increments logicalPart appropriately
```

Thanks to the logical part, B can assign a label ordered after the received message's label even though B's wall-clock lags behind.

### HLC Does Not Mean an Absolute Clock

HLC does not automatically provide **exact true milliseconds**, guarantee small time uncertainty across all nodes, create a global snapshot, or guarantee linearizable transactions.

If a peer's clock is skewed far into the future, HLC can be dragged forward toward large timestamps; protocols usually need **clock-skew bounding policies, handling of untrusted peers, membership, and persistence**.

### Clocks with Uncertainty Intervals

Some architectures model true time at a machine as an interval:

\[
T_{\mathrm{true}}\in[\mathrm{earliest},\mathrm{latest}].
\]

For two events `a` and `b`, if:

\[
\mathrm{latest}(a)<\mathrm{earliest}(b),
\]

we can infer `a` happened before `b` **under the assumed uncertainty guarantees**. If the two intervals overlap, physical timestamps alone are insufficient to determine true order.

**Uncertainty bounds** are a guarantee that must be produced and maintained by infrastructure and algorithms; you cannot arbitrarily declare `±1 ms` for every server.

## 15. No "Global Now": Why You Cannot Snapshot All Nodes Instantaneously with One Command

Inside a single process, you can read multiple variables sequentially while holding an appropriate lock. In a distributed system, sending "return your state right now" to multiple nodes still incurs **transmission latency**, and they do not receive or capture their snapshots at the exact same physical instant.

### A Money Transfer Example Between Two Accounts

Suppose A holds 100 units and B holds 0. A transfers 30 to B:

1. A deducts 30, leaving 70.
2. The message "add 30" travels over the network.
3. B receives it and adds 30, becoming 30.

At an intermediate moment, the two **visible** balances are 70 and 0. If you simply sum the balances, you get 70, even though the remaining 30 is **in flight inside a message**, not lost.

### Why Polling Node by Node Produces Wrong Results

A monitor reads:

- A before deduction: 100.
- B after addition: 30.

The result 130 is **a combination of states from two different points in time**; it does not represent total assets in any valid global state if the transfer protocol conserves the sum of 100.

Conversely, reading A after deduction and B before addition gives 70, because it ignores the **in-flight message**.

### "No Instantaneous View" Does Not Mean "Nothing Can Be Known"

We can still:

- Use transactions/consensus for operations requiring strict synchronization.
- Compute a **consistent snapshot** according to a protocol.
- Record event logs with causal/trace metadata.
- Accept stale results labeled with freshness for problems that do not require absolute currency.

What we do not get for free is **a simultaneous, up-to-date, consistent snapshot across everywhere** while the network has latency and components continuously change.

## 16. Consistent Cuts: Causally Valid Global Snapshots

A **cut** selects one point in the local event history of each process. A **consistent cut** must be closed under causality:

\[
b\in C\land a\to b\quad\Longrightarrow\quad a\in C.
\]

That is, if the snapshot contains event `b`, then **every event that causally precedes `b` must also be contained**.

### Inconsistent Example

```text
Process A:  send(m)  --------->
Process B:                    receive(m)

The cut places A before send(m), but B after receive(m).
```

That snapshot includes **receive without send**, so it is **not a consistent cut**.

### Snapshot Example with an In-Transit Message

```text
Process A:  send(m)  ---- |snapshot A| ----->
Process B:               |snapshot B| ---- receive(m)
```

If the cut contains send but not yet receive, that **can be a consistent cut**. When capturing global state in a message-passing model, message `m` is in **channel state (in transit)** and must be accounted for if system invariants depend on it.

### Consistent Does Not Necessarily Mean Same UTC Second

A causally valid snapshot does not require all local snapshots to have identical physical timestamps. Cut consistency is a **property of event and message order**, not a comparison of two clock readings.

## 17. The Chandy–Lamport Algorithm: Snapshotting While the System Keeps Running

The **Chandy–Lamport distributed snapshot algorithm** is a classic example of capturing a consistent global state **without halting all processes** in a message-passing model with appropriate assumptions, typically:

- Processes and communication channels form a defined set during the snapshot.
- Channels are **FIFO** and messages are delivered reliably in the model.
- Processes can record local state and handle markers per the algorithm.
- Application activity continues while capturing the snapshot.

### Marker Idea

A process initiating a snapshot:

1. Records its **local state**.
2. Sends a **marker** on outgoing channels before any application messages sent after recording local state.
3. Begins recording incoming messages on each relevant channel until receiving that channel's marker.

When a process **receives its first marker**:

- It records its local state.
- Records the state of the channel on which the first marker arrived as **empty** in the standard FIFO algorithm.
- Forwards markers on its outgoing channels.
- For incoming channels that have not yet received a marker, continues recording arriving messages until each channel's marker arrives.

### Result Has Two Parts

\[
\mathrm{GlobalSnapshot}
=\{\mathrm{LocalState}_i\}
\cup\{\mathrm{ChannelState}_{i\to j}\}.
\]

It does not consist solely of nodes' RAM; it also includes **in-flight messages** on the relevant channels, because they contribute to the system state.

### Why Is FIFO Important?

Markers separate "pre-snapshot" messages from "post-snapshot" messages on a FIFO channel. If messages arrive out of order or can be lost, the original algorithm cannot be applied verbatim; **variants or additional protocols** are required.

### A Snapshot Is Not Automatically a Transactional Backup

Obtaining a consistent cut is a result about state under the model and algorithm. Turning it into a recoverable backup also requires:

- Serialization and durable persistence of local/channel states.
- Ability to reconstruct process/database/device states.
- Alignment of code/schema versions.
- Rules to replay/recover in-flight messages without duplicating effects.

This is why many databases and stream processors use **dedicated checkpoint protocols** rather than simply copying files at arbitrary moments.

## 18. Observing State Over a Network Always Has Staleness

Suppose a dashboard queries five services for CPU load and request count:

```text
Dashboard requests at 10:00:00.000
A returns data measured at 09:59:59.980
B returns data measured at 09:59:59.300
C times out
D returns data measured at 10:00:00.010
E returns cached data from 09:59:57.000
```

A summary table rendered at `10:00:00.500` can contain **observations differing by seconds**, plus missing data from C.

### Timestamps Have Multiple Meanings

| Name | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event occurred at the source by definition | Sensor measures temperature |
| **Processing time** | When the system processes the record | Worker computes a sum |
| **Ingestion/receive time** | When infrastructure receives the record | Gateway receives message |
| **Commit time** | When the transaction reaches commit according to the system | DB records transaction |
| **Display time** | When the dashboard builds/renders the view | UI render |

Do not lump all of these under one undocumented `timestamp` name. Differences between event time and ingestion time can reflect **slow networks, caches, offline devices, or wrong source clocks**.

### Monitoring Data Can Be Wrong in Both Freshness and Order

When source timestamps are skewed or messages arrive late, a chart sorted by event time may show "future events." When sorted by ingestion time, true temporal relationships among source events may be lost. In event-analytics systems, you need **watermarks, late-event policies, retention, and clock assumptions** aligned with business needs.

### Not Receiving a Response Does Not Prove a Node Is Dead

A silent node could mean:

- The node actually crashed or lost power.
- The network is partitioned, packets are dropped, or a firewall is blocking traffic.
- Queues/server overload are delaying the response severely.
- Runtime pause, CPU starvation, or threads waiting on locks.
- The request/response is still in flight or held in a proxy.

A timeout only means **no completion was observed before the deadline**; it does not identify a single root cause.

## 19. Timeouts and Failure Detectors: Suspicion vs. Certainty

In a system where delays can grow arbitrarily long, **no response** within a finite interval may be due to a failed node or simply slow messages/scheduling. An observer cannot distinguish the two from silence alone.

### Failure Detector

A **failure detector** uses heartbeats, timeouts, or other signals to **suspect** a node is no longer operating. Example:

```text
Node B sends a heartbeat every 1 second.
Node A has not received a new heartbeat for 5 seconds.
Node A marks B = SUSPECTED.
```

This does not prove B crashed. B might be experiencing a network partition or a long GC pause.

### Choosing a Timeout Is a Trade-Off

- Timeout **too short**: detects quickly but causes many false positives when the network is slow.
- Timeout **too long**: fewer false positives but slower recovery when a node truly dies.
- Adaptive timeouts: use RTT/heartbeat history and load models to balance, yet still cannot eliminate uncertainty.

Some distributed algorithms provide liveness guarantees under **partial synchrony** or **eventual timeliness** assumptions: after some point, delays and processing stabilize enough to make progress. One must state those assumptions explicitly rather than claiming "a timeout alone gives certainty of failure."

### Connection to Consensus

Consensus protocols may use leader election and timeouts to make progress under specific assumptions. A timeout is **not proof** the old leader has stopped; hence mechanisms like **terms/epochs, quorums, log validation, and fencing** are needed to prevent two leaders from causing conflicting side effects.

## 20. Latency, Tail Latency, and Amplification Effects

In a distributed system, a request may require **multiple downstream dependencies**. Overall request latency depends on whether tasks execute sequentially or in parallel.

### Sequential Chain

```text
API -> Auth -> Inventory -> Payment -> DB -> response
```

If each stage begins after the previous finishes, latency is approximately the sum of stage times:

\[
T_{\mathrm{serial}}=\sum_{i=1}^{n}T_i.
\]

Adding a network hop adds not just serialization/propagation, but potentially **queueing, TLS/connection setup, retries, and server compute**.

### Parallel Fan-Out

A request needs results from 20 shards running concurrently; completion time is roughly governed by the **slowest shard**:

\[
T_{\mathrm{fanout}}\approx\max(T_1,\dots,T_{20})+T_{\mathrm{merge}}.
\]

If the 20 shards are independent and each has a **1% probability of being slower than threshold `t`**, the probability that at least one shard is slow under independence is:

\[
1-(1-0.01)^{20}
=1-0.99^{20}
\approx18.2\%.
\]

In practice, shard latencies are often **correlated** due to shared network/storage and load, so this calculation is merely an illustration of tail amplification under independence, not an exact production probability.

### Percentiles Do Not Add Linearly

You cannot say "A's p99 is 100 ms and B's p99 is 200 ms, so total p99 is always 300 ms." The percentile of a sum depends on the **joint distribution and correlation**. You can sum the durations of each individual real request and compute percentiles on the measured end-to-end totals.

### Head-of-Line Blocking

One slow request can hold locks, connections, queues, or threads and stall subsequent requests. Thus a bottleneck can **propagate latency** to tasks that did not directly cause it.

## 21. Deadlines Differ from Per-Hop Timeouts

Suppose a user requires a response within at most **500 ms**, and the API must call three services sequentially.

If each service independently sets a 500 ms timeout, the whole request could drag on for **over 1.5 seconds** just waiting on each hop, plus network and other processing. This is the failure of **not sharing a time budget**.

### Absolute Deadlines via Local Monotonic Clocks

Within **the same process**, you can create a deadline:

```python
import time


def time_remaining(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())


deadline = time.monotonic() + 0.5
# ... execute a step ...
remaining = time_remaining(deadline)
```

In production environments, you must also check which APIs accept a **timeout duration**, how cancellation behaves, and the cost of cleanup.

### Do Not Send Raw Monotonic Timestamps Across Machines

The value `deadline = 81743.2` on machine A **cannot** be directly compared against `time.monotonic()` on machine B: the two clocks do not share an epoch/counter.

Common approaches:

- Send the **remaining time budget** according to a protocol with rules for subtracting elapsed time.
- Send a **UTC deadline with explicit uncertainty/skew assumptions**, combined with local monotonic clocks on each node to measure elapsed time.
- Use an RPC framework with well-defined, tested deadline propagation.

Sending a duration is also "eroded" while the message travels over the network; side B must define whether the budget starts **at send time, receive time, or from a synchronized timestamp**.

### Timeouts Do Not Automatically Cancel Side Effects

If a client times out while the server is processing, cancellation may **arrive after the server commits**, be lost, or not be supported by the server. Therefore retry logic must assume the prior attempt may have succeeded.

## 22. Retries: Do Not Overload an Already Slow System

Retries help with transient errors, but if all clients retry immediately when a service slows down, request volume surges, queues grow longer, and a **retry storm** occurs.

### Exponential Backoff

An exponentially increasing wait schedule can use:

\[
\Delta_k=\min(\Delta_{\max},\Delta_0 2^k).
\]

For example, with `\Delta_0=100 ms` and cap `\Delta_{\max}=1.6 s`:

```text
Attempt 0 failed -> wait 100 ms
Attempt 1 failed -> wait 200 ms
Attempt 2 failed -> wait 400 ms
Attempt 3 failed -> wait 800 ms
Attempt 4 failed -> wait 1600 ms
```

### Jitter

If thousands of clients use the exact same schedule, they can synchronize retries onto the same timestamps. **Jitter** spreads out retry timing, such as randomizing within an appropriate interval according to the chosen policy.

### Retries Need Four Bounds

1. **Overall deadline:** do not keep retrying after the user is no longer waiting.
2. **Retry count or retry budget:** prevent unbounded load amplification.
3. **Error classification:** validation or authorization errors generally will not improve with an identical retry.
4. **Idempotency:** operations with side effects must tolerate the possibility that the earlier request already succeeded.

### Exactly-Once Does Not Come Free from the Network

Some message delivery systems provide **at-most-once**, **at-least-once**, or transactional/dedup guarantees within a **defined scope**. That does not mean external side effects (emails, money transfers, third-party API calls) automatically become "exactly once" just because a broker advertises that mode.

To prevent duplicated business effects, design **idempotency keys, durable result tables, unique constraints, and transactions** at the proper boundaries.

## 23. Clocks and Expirations: TTLs, Sessions, Tokens, and Certificates

Applications use time for many policies:

- Cache entries expire after a TTL.
- Sessions/tokens have `expires_at`.
- TLS certificates have `notBefore`/`notAfter`.
- Jobs have deadlines.
- Records have retention periods.

There are at least two ways to model expiration:

### Elapsed-Duration Expiration

"30 seconds after creation in the **same process**" should rely on **monotonic elapsed time** when counting purely local duration, avoiding wall-clock jumps.

### Absolute-Time Expiration

"Token invalid after `2026-12-01T00:00:00Z`" requires **UTC wall-clocks** along with policies for tolerance bounds, clock sync, and handling clock adjustments.

### When Tokens Are Verified on Another Machine

If the issuer is 3 minutes ahead of the verifier, a token's `iat/nbf/exp` may be treated as "not yet valid" or expired differently than expected. Some systems allow a reasonable **clock leeway/skew tolerance**, though increasing leeway also widens the acceptance window for tokens.

Leeway must never be used to ignore serious clock-sync issues or accept old tokens indefinitely.

### TTL Does Not Automatically Mean Fresh Data

A cache entry with a 60 s TTL just fetched from a **replica already 30 s behind** means the data's age from the source event can exceed 60 s even right when the cache entry is created. One must distinguish **cache-relative TTL**, **event time**, **replica lag**, and the end-to-end freshness contract.

## 24. Leases and Fencing: Expiration Alone Does Not Stop an Old Owner from Writing

A **lease** grants time-bounded rights to use/control a resource under protocol rules. Many leader-election or distributed-lock designs use leases to limit how long an actor may operate.

### Long Pause Risk

Suppose:

1. Worker A holds a lease to own a resource.
2. A experiences a long pause (GC, CPU starvation, VM suspension).
3. A's lease expires at the coordinator.
4. Worker B is granted a new lease.
5. A wakes up and keeps sending writes using **stale credentials/beliefs**.

If storage still accepts A's commands without checking anything, A and B can both modify data even though the lock manager believes only B holds the lease.

### Fencing Tokens

One mitigation is issuing a **monotonically increasing fencing token** per ownership grant, and **the resource server must validate** and reject commands from stale epochs/tokens.

```text
Lease A -> token 41
Lease expires
Lease B -> token 42

Storage remembers the highest accepted fencing token.
Write request with token 41 arriving after token 42 => rejected.
```

Crucially, fencing must be **enforced at the resource receiving the commands**, not merely logged by the worker. External side effects like sending emails may have no server supporting fencing and require different business mechanisms.

### Clock Assumptions

Leases need matching timing/sync rules: the lease issuer and lease holder may have different clocks, paused processes, network delays, and lost renewal messages. One should not define "A sees its local wall-clock hasn't passed expiry, so A is definitely still leader" without corresponding clock and protocol guarantees.

## 25. Consistency: When Is Each Operation Observed?

When multiple replicas hold copies of the same data, the word "consistent" must be tied to a **specific observation model**.

### Strong Consistency and Linearizability

**Linearizability** requires that operations can be explained as occurring atomically at a single point between **invocation and response**, while preserving the real-time order of **non-overlapping** operations.

If writing `x=1` finishes before a client begins reading `x`, in a linearizable object model (with no intervening write changing the value), the read must return `1`. This is stronger than merely "all replicas will eventually update."

Linearizability **does not automatically mean** multi-key transactions have serializability; those two concepts must be evaluated within their respective single-object and transactional models.

### Sequential Consistency

**Sequential consistency** requires the existence of a total order of operations preserving each participant's program order, though **it does not necessarily preserve wall-clock real-time order across different participants**.

### Eventual Consistency

**Eventual consistency** generally states that if no new updates occur and required communication/recovery conditions hold, replicas can eventually converge under the system model. It does not define a fixed convergence time bound or guarantee that a read immediately after a write sees the newest value.

### Session Guarantees

Guarantees such as:

- **Read-your-writes:** within the same session, a client sees its own writes.
- **Monotonic reads:** once a newer version has been seen, subsequent reads do not revert to an older version under protocol conditions.
- **Monotonic writes:** writes from a principal are applied in the expected order.

can make application behavior predictable without forcing full system-wide linearizability on every read.

### Timestamps Do Not Replace Consistency Protocols

Attaching a wall-clock timestamp to each write and picking the "newest value" **does not guarantee** linearizability, especially with clock skew, message delays, and concurrent writes. You need synchronization mechanisms, quorums/consensus/transactions, or convergent data designs suited to real requirements.

## 26. Replication, Stale Reads, and Concurrent Updates

**Replication** creates multiple copies of data to increase availability, distribute read load, or support recovery. But when multiple storage locations exist, the same key can temporarily hold different versions.

### Primary and Replica Example

```mermaid
flowchart TD
    C["Client"] --> P[("Primary: x=2")]
    P -- "Replication message in transit" --> R[("Replica: x=1")]
    C -. "Read replica" .-> R
```

Suppose a client writes `x=2` to the primary and gets confirmation, then immediately reads from a replica and still sees `x=1` because replication has not finished applying. The result is a **stale read** relative to the primary.

This is not necessarily a broken DB. It may be **expected behavior** under a consistency model permitting replica lag.

### Read-Your-Writes

To ensure users see updates they just made, a system can:

- Read from where the write occurred or from a replica confirmed to have reached the required version.
- Use an appropriate session token/version barrier.
- Wait for the replica to catch up to an attested log index/timestamp.
- Use a stronger consistency level on critical endpoints.

Each option may increase latency or reduce availability during poor network conditions. The **freshness contract** must be explicitly specified according to application behavior.

### Last-Write-Wins (LWW) Can Lose Updates

Suppose:

```text
Replica A: write "title=A" at physical timestamp 10:00:10.500
Replica B: write "title=B" at physical timestamp 10:00:10.200
```

If A's clock is 2 seconds fast, an algorithm choosing the larger timestamp may keep **the write that actually happened earlier in real time** and discard B's later write. LWW is a **tie-breaking winner rule**, not proof that the winning value was the last user action in real time.

### Causal Consistency

A **causal consistency** model guarantees that causally related operations are observed in a compatible order, whereas concurrent operations may be observed in different orders depending on the protocol.

It is stronger than a pure eventual model without causal constraints, but does not force all concurrent operations into a single real-time total order.

### CRDTs Only Solve the Problem They Are Defined For

A **Conflict-free Replicated Data Type (CRDT)** uses updates/states with algebraic convergence properties so replicas can merge without losing convergence under model assumptions. Increment-only counters or certain sets/maps have specific CRDT constructions.

However, "two replicas eventually converge" is not enough to enforce business invariants like **non-negative inventory** or **not exceeding a credit limit**; cross-replica invariants may require coordination, escrow, transactions, or another protocol.

## 27. Quorums, Leaders, and Trade-Offs During Network Partitions

A replicated store may require **multiple nodes to acknowledge** before returning a result. For instance, in a cluster of `N=5` replicas, a majority quorum is `3` nodes.

If every read/write quorum is a majority of **the same membership**, any two quorums intersect in at least one node:

\[
|Q_1\cap Q_2|\ge |Q_1|+|Q_2|-N.
\]

With `N=5` and `|Q_1|=|Q_2|=3`:

\[
|Q_1\cap Q_2|\ge 3+3-5=1.
\]

### Intersection Alone Is Not Enough for Every Guarantee

Quorum intersection is an important condition, yet **it does not by itself prove data is linearizable**. You also need:

- Proper selection of versions/log entries and update rules.
- Detection/bounding of stale leaders, epochs, and fencing.
- Handling of concurrent operations, log ordering, and membership changes.
- Clear commit and read protocol rules.

### Network Partitions

If the network splits the cluster into two unreachable sides, each side may see only a subset of nodes. To avoid two leaders committing conflicting writes, a majority-based system typically lets the side with a quorum proceed with certain operations while **rejecting or blocking on the side lacking a quorum**.

Other systems may let both sides accept writes and merge afterward, adopting a different consistency model and conflict-resolution policy.

### Do Not Turn CAP into a "Pick Two of Three" Slogan

Under relevant network partition models, there is a trade-off between a **specific consistency guarantee** and **ability to serve every request** while a partition exists. However, "CP/AP" is a coarse label; applications must also evaluate latency, durability, failure models, replica lag, SLAs, and per-operation requirements.

A system may allow **weak reads during a partition** while restricting certain strong writes, so a single label rarely describes full behavior.

## 28. Ordering in Event Logs and Message Brokers

Applications use queues or event logs such as:

```text
OrderCreated -> InventoryReserved -> PaymentCaptured
```

To process correctly, distinguish several kinds of ordering:

1. **Order within producer:** in what order does the app emit events?
2. **Order within partition:** what order does the broker guarantee inside a partition/log?
3. **Order across partitions:** is there a total order across partitions?
4. **Order of processing:** which consumer receives and processes first?
5. **Order of committed effects:** in what order do DB/external systems apply side effects?

A broker guaranteeing per-partition ordering **does not automatically guarantee** that consumers running tasks concurrently will commit side effects in that exact order, or that all topics share one total order.

### Out-of-Order Delivery Example

```text
Producer emits:
  (account-7, version=5, balance=100)
  (account-7, version=6, balance=90)

Consumer observes:
  version=6 arrives before version=5
```

If the consumer applies version 5 last without checking versions, state can **regress** from 90 back to 100. For **state-snapshot** events, older versions can be ignored if a monotonic versioning protocol is enforced.

For **delta** events such as "subtract 10," dropping or duplicating an event corrupts the result; you need **deduplication, ordering, or semantics-aware aggregation**.

### Event Time, Ingestion Time, and Windowing

A stream processor may aggregate events into 5-minute **event-time** windows, yet messages can arrive after a window appears "closed" in processing time. A **watermark** estimates/asserts event-time progress in the model and enables defining late-event handling.

Watermarks **do not turn a wrong sensor clock into a right one**, nor do they guarantee even later events can never appear from any source. You need explicit policies for allowed lateness and how published results are updated.

## 29. Database Timestamps and Commit Order

An application-assigned `created_at` column is usually not **absolute proof of commit order** across transactions.

Suppose transaction T1 starts earlier, records timestamp 10:00:01, and blocks on a lock. T2 starts later and commits first with timestamp 10:00:02. Afterward T1 commits. Sorting by `created_at` yields start order, **not commit order**.

### Common Ordering Metadata

| Metadata | Possible Meaning | What It Does Not Automatically Prove |
| --- | --- | --- |
| App `created_at` | When the app constructed the object on its clock | Cross-node real-time or commit order |
| App `updated_at` | When code set this field | Durable transaction or last causal update |
| Transaction ID | Label issued by DB under specific rules | Total commit order unless DB commits to it |
| WAL/LSN/log offset | Position inside a specific system's log | True physical time order outside that log's scope |
| Commit sequence/version | Commit order per DB contract | That external services have processed it |
| Logical/version clock | Tracked causal/version ordering | UTC accuracy or ordering of concurrent ops |

### Optimistic Concurrency with Versions

Suppose each record has a non-negative integer `version`. A client reads `version=7` and wants to update:

```sql
UPDATE accounts
SET nickname = :new_nickname,
    version = version + 1
WHERE account_id = :account_id
  AND version = :expected_version;
```

If `:expected_version=7` while another transaction already updated the record to version 8, the statement will **match zero rows** under the right isolation model; the app must inspect **affected rows** and decide to retry, merge, or reject.

Version checks prevent **lost updates on the protected record**, but do not automatically preserve multi-record invariants if transaction isolation is insufficient.

### Business Ordering Can Differ from Write Time

An order may be **created** at T1, **paid** at T2, and **refunded** at T3, yet events may be **re-sent or delayed**. Systems need a valid state machine and transition IDs/versions so a late `OrderCreated` event cannot "roll back" an already refunded order.

## 30. Distributed Tracing: Connecting Events Across Boundaries

To trace a request through A→B→C, standalone timestamps can mislead when clocks diverge. **Distributed tracing** uses **trace IDs, span IDs, and parent/child/link relationships** to correlate activities belonging to the same request.

```text
trace_id=7f... (illustrative value)
  span API:          receive request -> send response
    span inventory:  request -> response
    span database:   query -> result
  span notification: enqueue event
```

### Spans Describe Events and Dependencies

Within a single process, a span can measure duration using a monotonic time source. Across multiple machines, a trace backend can order by **relationship metadata and timestamps**, though timeline diagrams can still be skewed by clock offsets.

Never rely solely on "span B started before span A in UTC" to conclude B ran before A causally if A actually invoked B.

### Correlation IDs and Business IDs

- **Trace ID:** links activities of a single request or task tree.
- **Message ID/idempotency key:** identifies a specific command/transaction and handles duplicates.
- **Business entity ID:** identifies the order, user, or domain object.
- **Version/epoch:** captures change ordering within a defined scope.

These can coexist, yet **they do not replace one another**. A trace ID does not prevent double-charging; an idempotency key does not trace a request's path across every service.

### What Should Good Logs Contain?

An investigative log entry might look like:

```json
{
  "observed_at": "2026-11-29T03:00:00.123Z",
  "service": "inventory-api",
  "node_id": "inv-3",
  "trace_id": "trace-017",
  "operation": "ReserveInventory",
  "order_id": "OD-18",
  "event": "request_received",
  "version": 12
}
```

Timestamps should clearly document timezone, clock source, and semantics. Logs must not accidentally contain tokens, passwords, or sensitive data beyond diagnostic needs.

### Negative Duration in a Timeline Is a Diagnostic Signal

If a trace shows a child span starting before its parent span on another machine, it may indicate **clock skew or instrumentation mistakes**. Do not fix it by inverting business order; inspect span relationships, local monotonic durations, server timing, and NTP/PTP synchronization.

## 31. Boundaries That Cannot Be Inferred from an HTTP Response

A `200 OK` response reflects only one step of the **application contract**. If the system uses asynchronous messaging, a downstream worker can still fail later.

### Difference Between Accepted and Completed

```text
HTTP 202 Accepted
{
  "job_id": "J-42",
  "status": "queued"
}
```

`202 Accepted` is commonly used when the server accepts a request for asynchronous processing. It **does not confirm the job has completed**.

For an API, define clearly:

- **Accepted:** where was the request validated and recorded, and is it durable yet?
- **Queued:** which queue holds the message, and what delivery guarantees apply?
- **Processing:** which worker is handling it, and is there a lease/epoch?
- **Succeeded:** which side effects are committed and verified?
- **Failed/Unknown:** what retry or reconciliation rules apply?

### Do Not Confuse Absence with a Negative Result

"Not seeing the record in a replica" does not always mean it does not exist on the primary; "not seeing a worker reply" does not mean the worker never ran; "missing log" does not mean the event never happened.

Every conclusion must be grounded in the **observation source and guarantee level**:

- Reading from primary or replica?
- Has the log been flushed?
- Which event counts as committed?
- What snapshot isolation level does the query have?
- Is there a guaranteed delay bound or only an expectation?

This is how you avoid design bugs when systems **lack an instantaneous global view**.

## 32. Case Study 1: Order Creation, Lost Response, and Retries

Consider an e-commerce service exposing:

```text
POST /orders
Idempotency-Key: client42-order-XYZ
Body: {"sku":"BOOK","quantity":1}
```

The client expects each valid order action to create **one order**, yet requests/responses crossing the network can be delayed or lost.

### Timeline Creating Uncertain Outcomes

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: POST /orders, key=K
    A->>D: Transaction: create order(K)
    D-->>A: COMMIT success
    Note over A,C: Response lost/timed out
    C->>A: Retry POST /orders, key=K
    A->>D: Lookup existing result by K
    D-->>A: Same order ID/result
    A-->>C: Order already created
```

When a client times out, all three outcomes are possible:

1. The original request never reached the API.
2. The API received it but has not committed yet or failed.
3. The API committed, but the response never returned.

Observing only a timeout **cannot distinguish these three cases**.

### Why Immediate Retries Can Create Duplicate Orders

If the server does not recognize two requests as the same **business intent**, a retry may execute another `INSERT` and deduct inventory twice. Network latency turns an observability failure into a **duplicate side-effect risk**.

### Designing Idempotency at the Transaction Layer

A common approach:

- The client generates a **stable idempotency key for one order intent**.
- The server scopes the key to identity and operation; do not share a global key namespace across all customers without scoping.
- Inside the transaction, record the key alongside the result/order and enforce a unique constraint.
- When the key already exists, return the stored result or current status rather than creating a new order.
- If the same key arrives with a different payload, **reject as a conflict** per contract.
- Set a sufficiently long retention/idempotency window and define behavior after expiration.

Illustrative data model:

```sql
CREATE TABLE order_requests (
    customer_id BIGINT NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    order_id BIGINT,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (customer_id, idempotency_key)
);
```

This is an **illustrative schema only**. In practice, you need proper transactions/isolation, concurrency handling when two requests arrive with the same key simultaneously, data protection, and explicit `IN_PROGRESS`/`SUCCEEDED`/`FAILED` state handling—not an unsynchronized "SELECT then INSERT."

### Downstream Events

If the API commits an order and then tries to publish an event to a queue, failing before publish can leave an order without inventory deduction. A technique often considered is the **transactional outbox**, writing the event record in the same local transaction as the order so a publisher can emit it afterward; consumers still need deduplication/appropriate semantics because events may be redelivered.

**Case takeaway:** timestamps and timeouts do not tell you whether a transaction occurred. You need a **durable source of outcomes**, duplicate-request recognition, and clear commit protocols.

## 33. Case Study 2: Holding the Last Seat Across Partitioned Network Regions

A ticketing system has **one seat** left. Two regions A and B each hold an inventory copy and both receive purchase requests.

### The Distributed Problem

```mermaid
flowchart LR
    UA["Client in Region A"] --> A["Region A: stock=1"]
    UB["Client in Region B"] --> B["Region B: stock=1"]
    A -. "Network partition / replication delay" .- B
```

If both A and B independently decide "I see stock=1 so I can sell it," both can sell the single seat. Picking the larger timestamp after synchronization **cannot undo a ticket already promised to a customer**.

### Three Design Directions

**1. Coordinate to protect strong invariants.** A single authoritative inventory owner or an appropriate transaction/consensus/quorum mechanism confirms the deduction. When a region cannot meet coordination requirements, requests may **wait or fail**, trading availability/latency to preserve the invariant.

**2. Pre-allocate selling quota (escrow).** Partition quota upfront—for instance, allocating selling authority for that last seat to A while B holds zero quota; regions can sell locally during disconnects within their quota without overselling total supply.

**3. Allow intentional overbooking and compensate.** In some industries, accepting bookings over capacity and handling cancellations/refunds afterward is acceptable. That is a **cost-bearing business decision**, not an eventually consistent system magically keeping every customer happy.

### Leases Are Insufficient Without Fencing

If a single "leader" holds selling rights, consider what happens if an old leader pauses and wakes back up. With stateful backends, an **epoch/fencing token** checked at commit time blocks stale commands.

### Mandatory Design Questions

- Does "sold successfully" mean **reserved**, **payment authorized**, or **ticket issued**?
- Must stock never go negative, or is overbooking allowed?
- How long may a request wait during a partition?
- Is there a refund flow if payment succeeded while reservation failed?
- Can UI reads from a replica show **available** and then reject the actual booking?

**Case takeaway:** lacking an instantaneous global view is a problem of **information and decision policy**; systems must explicitly choose which invariants must hold and what trade-offs pay for them.

## 34. Case Study 3: IoT Sensors, Skewed Clocks, and Late Events

A system has three temperature sensors at different locations. Each device records its own timestamp and sends readings through a gateway when connected.

### Input Data

```json
[
  {"sensor":"S-A","measured_at":"2026-11-29T10:00:00Z","received_at":"2026-11-29T10:00:02Z","temp_c":25.0},
  {"sensor":"S-B","measured_at":"2026-11-29T10:01:05Z","received_at":"2026-11-29T10:00:03Z","temp_c":27.0},
  {"sensor":"S-C","measured_at":"2026-11-29T09:58:00Z","received_at":"2026-11-29T10:00:10Z","temp_c":24.0}
]
```

These sample timestamps assume UTC, yet looking at `S-B`, the measurement time is **after the server receive time**. Possibilities include:

- Sensor B's clock is running fast.
- The gateway/server clock is wrong.
- The timestamp came from the wrong source or format.
- The record was spoofed or schema-mapped incorrectly.

Do not blindly sort by timestamp and conclude B "sent data from the future" physically.

### Separate Three Time Axes

1. **Measured/event time:** defined by the sensor.
2. **Gateway/ingestion time:** when a system receives the message.
3. **Processing/commit time:** when the pipeline processes and stores the result.

To analyze temperatures at measurement time, event time is meaningful; to monitor system latency, comparing ingestion/processing times helps; however, you still need **clock calibration/correction policies** and quality flags.

### Sequence Numbers and Boot Epochs

A record might include:

```json
{"sensor":"S-A","boot_id":"boot-47","sequence":1031,"measured_at":"2026-11-29T10:00:00Z","temp_c":25.0}
```

`sequence` increases per message within a `boot_id`; on reboot it may reset. The tuple `(sensor_id, boot_id, sequence)` can help deduplicate gateway retries under an authenticated identity protocol. If IDs can be reused or collide, additional rules are needed.

### Late Events and Window Computation

A stream computes 5-minute average temperatures:

- Should data whose event time is valid but arrives 10 minutes late update prior results?
- Should the system emit a **preliminary result** followed by a **correction**?
- When a sensor is offline for an hour, will backfilled data cause the dashboard to "rewind" time?
- Do we need a future-skew threshold on event time to reject corrupted readings?

These are **data and operational contracts**, not problems solved simply by calling `time.time()` on the server.

### Real-Time Physical Actuation

If data controls turning physical equipment on or off, **freshness and deadlines** matter far more than in a statistical summary table. A delayed "open valve" command cannot be processed the same way as a late historical temperature reading.

**Case takeaway:** distinguish **event time, observation time, clock trustworthiness, and causality**, then specify how the system behaves when data is late or uncertain.

## 35. Common Misconceptions to Avoid

### "Two servers synced with NTP always have identical clocks"

No. NTP **estimates and adjusts offset**; it does not eliminate network delay, asymmetry, reference errors, or clock drift. Check **uncertainty and observed offset** if the application is time-sensitive.

### "Nanosecond timestamps mean nanosecond accuracy"

No. API resolution differs from accuracy relative to UTC, especially when comparing across hosts.

### "Clocks showing different hours due to timezones mean physical clocks are wrong"

No. Timezones can simply be **different displays of the same instant**. When comparing logs, normalize timezones/offsets as well as clock sources; different timezones are not automatically clock skew.

### "Wall-clocks always move forward"

No. The OS can step clocks forward/backward or adjust clock rate. Use monotonic clocks for local duration measurement per API contract.

### "Machine A's monotonic timestamp can be compared with B's"

Not by default. Two monotonic clocks have **separate epochs and rules**; do not transmit raw values and subtract them as if they share a coordinate system.

### "An RTT of 40 ms proves one-way delay is 20 ms"

No. Forward and return paths can differ, and the peer incurs processing time.

### "A message received at B with a smaller timestamp than sent at A traveled backward in time"

No. Usually caused by clock offset/skew or instrumentation differences. The causal send→receive relationship remains intact.

### "A larger physical timestamp proves an event happened causally later"

Not when clocks differ or lack proper bounds. Even with perfect clocks, **occurring later in time** does not imply the second event was causally influenced by the first.

### "Two concurrent events happen during the exact same microsecond"

No. Concurrent under happens-before means **no causal relationship** in the model; they can occur at completely different real times.

### "Lamport clocks are server-issued UTC time"

No. They are **logical counters** reflecting a partial ordering of events.

### "A smaller Lamport timestamp always proves happens-before"

No. Only the implication `a→b` ⇒ `L(a)<L(b)` holds. The reverse does not hold.

### "Vector clocks define a total order"

No. Two vectors can be **incomparable**, thereby representing concurrency in the model.

### "Vector clocks automatically fix content conflicts"

No. Vectors determine version relationships; merging and preserving invariants require business rules, CRDTs, or transactions.

### "HLC provides exact absolute UTC"

No. It combines physical and logical components, can inherit clock skew, and still requires assumptions/protocols.

### "One command querying all nodes captures an exact single instant"

No. Every request/response takes time; nodes can keep changing state before, during, and after sampling.

### "Summing local balances across all nodes always equals the true total"

Not if **in-flight messages** are ignored or the local states do not form a consistent cut.

### "A valid snapshot requires all local timestamps to be equal"

No. A consistent cut is defined by **causal closure**, not identical UTC timestamps.

### "Chandy–Lamport works unchanged with packet loss and non-FIFO channels"

No. The original algorithm assumes reliable FIFO channels and proper marker handling; other channel models require variants.

### "A central dashboard sees all nodes in real time"

No. A dashboard receives **observations from different times** and may also read caches.

### "Missing heartbeats prove a node is definitely dead"

No. A node can be slow, partitioned, paused, or have dropped packets; failure detectors use **suspicion** under assumptions.

### "A client timeout cancels the transaction on the server"

No. A client timeout only means the client did not receive a response on time; the server may have already committed.

### "Retries only increase reliability and have no downsides"

No. Unbounded retries can trigger **retry storms** and duplicate side effects without idempotency.

### "Total request timeout equals each dependency's timeout"

No. Calling dependencies sequentially can add up far beyond a single hop's timeout. You need an **end-to-end deadline budget**.

### "Sending raw monotonic deadlines to another node is standard practice"

No. Monotonic clocks on different hosts usually do not share an epoch; propagate remaining duration/budget or deadlines with explicit time conventions and uncertainty bounds.

### "Once a lease expires, the old worker has definitely stopped"

No. A worker may pause and wake back up. You need fencing/epochs **enforced by the resource server** when conflicting operations are possible.

### "Wall-clock Last-Write-Wins always picks the truly newest write"

No. Clock skew can give a real-time older write a higher timestamp than a newer write.

### "Eventual consistency means all replicas update within a few milliseconds"

No. Eventual convergence does not specify a fixed convergence deadline.

### "Intersecting quorums guarantee linearizability"

No. Quorum intersection requires proper **read/write protocols, versions, epochs, and commit rules**; it is not sufficient alone.

### "With CRDTs, business invariants need no coordination"

No. State convergence does not enforce invariants such as "non-negative inventory" or "each ticket sold at most once."

### "Database timestamps give a system-wide total commit order"

No. Know whether a timestamp was set by **app code, the database, or a transaction manager**, and what its semantics are. Do not guess from field names.

### "If the message broker preserves per-partition order, consumers cannot apply out of order"

No. Parallel processing, retries, external side-effect commits, and multiple partitions can reorder effects unless the application constrains them.

### "Trace ID and idempotency key are the same thing"

No. Trace ID links a request's execution journey; an idempotency key identifies **one business intent** across retries.

### "HTTP 202 means the job is finished"

No. It typically means accepted for asynchronous processing. Provide a proper status/result endpoint.

### "CAP means every system must permanently pick two of C/A/P"

No. Trade-offs depend on **partitions, consistency definitions, operation types, and availability models**. A simplified label cannot replace protocol design.

### "Lowering network latency eliminates all discrepancies between nodes"

No. Even on a very fast network, process scheduling, clock offsets, replication, caching, commit timing, and partial failures still cause divergent observations.

## 36. Practice Exercises

Work through the exercises before checking the answers. For each question, distinguish **what is observed** from **what the protocol guarantees**. For calculations, include units and assumptions; for design questions, state which events may already have happened before a timeout or partition.

**Exercise 1 — Distributed system.** An application has an API, a database, a worker, and a message queue in four separate processes. Why is state across the four components not instantaneously synchronized by default?

**Exercise 2 — End-to-end latency.** A request traverses sequential stages: client 3 ms, outbound network 15 ms, server queue 8 ms, DB 42 ms, return network 12 ms. Under the additive model, what is the total in ms?

**Exercise 3 — RTT.** A probe measures RTT = 100 ms. Can you conclude the one-way delay is 50 ms? Name two sources of uncertainty.

**Exercise 4 — Clock offset.** At the same reference instant, A is 8 ms fast and B is 7 ms slow. How much ahead of B is A?

**Exercise 5 — Clock drift.** A clock steadily runs 25 ppm fast. Without synchronization for 2 hours, roughly how many ms of offset accumulates due to rate error?

**Exercise 6 — Resolution.** An API reports timestamps at nanosecond resolution. Does that prove synchronization accuracy between hosts A and B is 1 ns? Why?

**Exercise 7 — NTP offset.** Given `t_1=1000`, `t_2=1018`, `t_3=1022`, `t_4=1040` (ms). Compute the estimated offset B−A and network RTT excluding server processing using the simple NTP formulas.

**Exercise 8 — NTP asymmetry.** Forward delay is 12 ms, reverse delay is 32 ms. In the symmetric-delay NTP offset model, what is the magnitude of error due to asymmetry?

**Exercise 9 — Monotonic clocks.** You need to measure the duration of a request inside a single process. Should you use wall-clock or monotonic time? Should you send raw `time.monotonic()` numbers to another server to compare?

**Exercise 10 — Reversed timestamps.** A logs send at `12:00:00.200`, B logs receive at `12:00:00.100`. Did the message travel backward in time? What certain conclusion still holds?

**Exercise 11 — Happens-before.** A sends message m to B, B processes it and sends n to C, and C receives n. State the causal relationship between sending m and receiving n.

**Exercise 12 — Concurrency.** Two processes exchange no messages and each has one local event. Under the happens-before model, can we say either event influenced the other?

**Exercise 13 — Lamport clock.** P has `L=5` and receives a message with timestamp `9`. What is the receive event's timestamp under the common rule?

**Exercise 14 — Lamport clock.** Two events `a` and `b` have `L(a)=3` and `L(b)=7`. Can we conclude `a→b`? Why?

**Exercise 15 — Lamport total order.** Two events on different processes share Lamport timestamp 10. How do you define a deterministic total order? Does that order prove causal dependency?

**Exercise 16 — Vector comparison.** Compare `[2,1,0]` and `[2,2,0]`. What relation is reflected by component-wise comparison?

**Exercise 17 — Concurrent vectors.** Compare `[3,1]` with `[2,2]`. Why cannot they be ordered causally by comparing component sums?

**Exercise 18 — Vector receive.** P2 holds vector `[0,3]` and receives a message carrying vector `[4,1]`. Using component-wise max then incrementing P2's entry, what is the new vector?

**Exercise 19 — Metadata cost.** A vector clock for 1,000 processes uses an unsigned 64-bit integer (8 bytes) per entry, ignoring all overhead. How many bytes long is one complete vector timestamp?

**Exercise 20 — HLC.** A generates two events within the same physical millisecond, and B receives A's message while B's wall-clock lags behind. Why is a single UTC millisecond insufficient for causal labeling? What does HLC do?

**Exercise 21 — Consistent cut.** A cut includes B receiving a message without including A sending that message. Is the cut causally consistent?

**Exercise 22 — In-flight money.** A has deducted 30 from 100 and sent a transfer message to B; B has not credited it yet. At a consistent cut after send and before receive, where must the 30 be counted to preserve the total-balance invariant?

**Exercise 23 — Chandy–Lamport.** Why does the standard snapshot algorithm care about FIFO channels and markers? Does the snapshot require every node to sample at the exact same UTC millisecond?

**Exercise 24 — Dashboard.** A UI collects health state from four services, but each returns measurements from different timestamps and one times out. Can the UI claim it shows an instantaneous global state?

**Exercise 25 — Failure detector.** Node A receives no heartbeat from B for 10 seconds. Can it conclude B definitely crashed? State three alternative hypotheses.

**Exercise 26 — Tail amplification.** 10 shards are queried in parallel; each independently has a 2% chance of exceeding latency threshold `t`. What is the probability at least one shard is slow?

**Exercise 27 — Timeout budget.** A request calls three services sequentially, each with a 400 ms timeout, while the user deadline is 500 ms. What is the design risk?

**Exercise 28 — Retries.** A service is overloaded. Why can 10,000 clients retrying simultaneously right after timeouts make things worse? List the required bounds.

**Exercise 29 — Idempotency.** An order command committed to the DB, then the response was lost. The client retries with the original idempotency key. What must the server do to avoid creating two orders?

**Exercise 30 — TTL.** An absolute token expires at `2026-12-01T00:00:00Z` and a verifier's clock runs 3 minutes fast. What can happen? Should you configure unbounded skew tolerance?

**Exercise 31 — Lease.** Worker A holds a lease and pauses; the lease expires and B gets ownership; A wakes up and writes. Why must fencing tokens be checked at the storage target?

**Exercise 32 — Stale read.** A client writes `x=2` to the primary and immediately reads `x=1` from an unsynchronized replica. Is read-your-writes satisfied? Give one mitigation.

**Exercise 33 — LWW.** A's clock is 2 seconds fast and A writes earlier than B in real time; A's timestamp is larger than B's. LWW chooses A. Can you say A is the newest write in real time?

**Exercise 34 — Quorum.** With 7 replicas, two quorums each have size 4. At least how many nodes do they share? Is intersection alone enough for linearizability?

**Exercise 35 — Event log.** A consumer receives version 8 before version 7 of the same object. If both are state snapshots, what is the risk of applying version 7 last?

**Exercise 36 — Event time.** A sensor emits records with `measured_at` 15 minutes earlier than `received_at`. To compute average temperature by measurement time, which timestamp do you use? What policies are needed?

**Exercise 37 — Database.** Transaction T1 records a timestamp before T2, yet commits after T2. Can you sort by `created_at` to determine commit order?

**Exercise 38 — Trace.** A trace for A→B shows span B "starting" before span A by wall-clock. Can you infer B acted on its own before A called it? What data is needed?

**Exercise 39 — 202 Accepted.** An API returns HTTP `202` with a `job_id`. Can you conclude the job is finished? What mechanisms should the API support for the client?

**Exercise 40 — Synthesis problem.** Two regions A/B both see one last ticket available. A network partition occurs, and both regions sell a ticket and promise success. Why does syncing afterward and picking the largest timestamp fail to resolve the whole business problem? Propose at least two system strategies.

## 37. Answers and Explanations

### Exercise 1 — Distributed State

Each process has its own **RAM, execution schedule, received messages, and commit/cache mechanisms**. Messages across queues/networks can be delayed, lost, retried, or still waiting to be processed. Therefore states across components can diverge while the system coordinates, depending on its consistency model.

### Exercise 2 — Total Latency

\[
3+15+8+42+12=\boxed{80\ \mathrm{ms}}.
\]

This assumes a sequential model without retries or overlapping work.

### Exercise 3 — RTT Is Not One-Way

**No.** A 100 ms RTT combines outbound transit, server processing, and return transit. Paths may be **asymmetric**, queueing fluctuates, and servers take processing time. Measuring one-way delay across machines requires tight clock synchronization assumptions/bounds.

### Exercise 4 — Two-Machine Offset

A is `+8 ms` fast relative to reference and B is `-7 ms` slow, so:

\[
\theta_A-\theta_B=8-(-7)=\boxed{15\ \mathrm{ms}}.
\]

A displays a time **15 ms** ahead of B at the same reference instant.

### Exercise 5 — Drift

Two hours = `7200 s`. At a constant `25 ppm` rate error:

\[
7200\times25\times10^{-6}
=0.18\ \mathrm{s}=\boxed{180\ \mathrm{ms}}.
\]

This excludes any initial offset or clock adjustments during that period.

### Exercise 6 — Resolution vs. Accuracy

**No.** An API can output nanoseconds, yet hardware, OS scheduling, NTP/PTP sync, and network paths introduce much larger errors. **Display resolution does not guarantee cross-host accuracy**.

### Exercise 7 — NTP

With `t_1=1000`, `t_2=1018`, `t_3=1022`, `t_4=1040`:

\[
\widehat{\theta}_{B-A}
=\frac{(1018-1000)+(1022-1040)}{2}
=\boxed{0\ \mathrm{ms}}.
\]

\[
\widehat{\delta}
=(1040-1000)-(1022-1018)
=40-4=\boxed{36\ \mathrm{ms}}.
\]

This is a single-exchange estimate assuming nearly stable clock rates and symmetric delays.

### Exercise 8 — Asymmetry Error

\[
\left|\frac{12-32}{2}\right|
=\boxed{10\ \mathrm{ms}}.
\]

This offset error arises when treating both directions as equal when they differ by 20 ms in the idealized model.

### Exercise 9 — Choosing a Clock

Use a **monotonic clock** to measure duration within the same process per platform contract. Do not directly compare a monotonic reading from A against one from B, because epochs/scales may differ. For cross-host deadlines, use a **time budget/protocol** or absolute timestamps with explicit assumptions.

### Exercise 10 — Reversed Logs

There is **no** evidence the message traveled backward in time. B's clock may lag behind A's, timestamps may have been captured at different layers, or a clock may have stepped. For a properly delivered protocol message, **sending causally precedes receiving**.

### Exercise 11 — Transitivity

`send_A(m) → receive_B(m)`; B processes and sends n, then C receives n. By local order, message transfer, and transitivity:

\[
\boxed{\mathrm{send}_A(m)\to\mathrm{receive}_C(n)}.
\]

A does not need to communicate directly with C for a causal relationship to exist.

### Exercise 12 — Two Independent Events

Without a shared local sequential order or a connecting message chain, the two events are **concurrent under happens-before**. Do not infer from wall-clocks that one influenced the other, nor infer that they ran at the exact same physical instant.

### Exercise 13 — Lamport Receive

\[
L_{\mathrm{new}}=\max(5,9)+1=\boxed{10}.
\]

The increment represents the receive event following the message carrying timestamp 9.

### Exercise 14 — Lamport Does Not Imply the Converse

**No.** `L(a)=3<L(b)=7` is compatible with `a→b`, yet two events could be concurrent and simply assigned different logical counts. The property only guarantees `a→b\implies L(a)<L(b)`.

### Exercise 15 — Tie-Breaker

Order by `(Lamport timestamp, process ID)` with a fixed ID ordering, adding event identity if uniqueness is required. The result is a **chosen** total order, not proof that every pair has a causal dependency.

### Exercise 16 — Vector Before

`[2,1,0]≤[2,2,0]` component-wise and strictly larger in one coordinate, so:

\[
\boxed{[2,1,0]<[2,2,0]}.
\]

In the standard vector clock model, the earlier label reflects an event that **happens-before** the event with the later label.

### Exercise 17 — Concurrent Vectors

`[3,1]` is larger than `[2,2]` in the first dimension and smaller in the second; neither vector is component-wise `≤` the other. Thus they are **concurrent** in the standard vector clock model. Component sums or lexicographical order **are not tests for causal order**.

### Exercise 18 — Merge Then Increment

P2 before receive: `[0,3]`. Message carries `[4,1]`:

\[
\max([0,3],[4,1])=[4,3].
\]

Increment the second component (P2):

\[
\boxed{[4,4]}.
\]

### Exercise 19 — Vector Cost

`1000×8=8000 bytes`, roughly **8,000 decimal bytes**, before serialization overhead, process IDs, network headers, metadata, and membership mechanisms. This illustrates why vector size can grow significantly in large systems.

### Exercise 20 — HLC

Two events within the same millisecond can share a physical timestamp; a lagging peer can read an earlier local time when receiving. HLC combines a **physical component + logical counter** and message-receive update rules to advance labels causally under the right model without making physical clocks absolute.

### Exercise 21 — Inconsistent Cut

**No.** If a cut contains `receive(m)` while omitting `send(m)`, it violates **causal closure**:

\[
b\in C\land a\to b\Rightarrow a\in C.
\]

### Exercise 22 — In-Flight Money

A has 70, B has 0, and **30 units are inside the in-flight message**. The snapshot must include that channel state so the total remains 100 under the value-conserving transfer model. Ignoring in-flight messages makes summing local states produce the wrong total.

### Exercise 23 — Markers and FIFO

Markers separate pre-snapshot and post-snapshot messages on **FIFO** channels so processes know which messages belong in channel state. The standard algorithm does not require nodes to capture at the exact same UTC millisecond; it requires a **consistent cut and appropriate communication assumptions**.

### Exercise 24 — Stale Dashboard

**No.** The result is a collection of observations of **different ages**, even missing C due to timeout. Dashboards should expose timestamps/freshness/collection status and distinguish `UNKNOWN` from `UNHEALTHY`, rather than claiming an instantaneous global snapshot.

### Exercise 25 — Failure Suspicion

No. Three alternative hypotheses:

1. A network partition or packet drop prevented heartbeats from arriving.
2. B is alive but overloaded or stuck in a GC pause.
3. Heartbeats/responses were delayed by queues, proxies, or OS scheduling.

Failure detectors only **suspect** based on timeouts unless additional failure-model/protocol guarantees hold.

### Exercise 26 — Probability At Least One Shard Is Slow

With 10 independent shards and slow probability `p=0.02` each:

\[
P(\text{at least one slow})
=1-(1-p)^{10}
=1-0.98^{10}
\approx\boxed{18.29\%}.
\]

This depends on **independence**; shared dependencies in practice can correlate latencies.

### Exercise 27 — Timeout Budget

Three sequential dependencies could leave a request waiting roughly **1,200 ms** on hop timeouts alone, violating the 500 ms user deadline. Propagate the **remaining deadline/budget**, bound queueing/waiting, support cancellation where feasible, and account for operations that may still commit.

### Exercise 28 — Retry Storm

If 10,000 clients retry simultaneously, an already congested service gets flooded again, queues expand, timeouts repeat, and the cycle worsens. You need:

- Exponential backoff **with jitter**.
- Overall deadlines and retry budgets.
- Classification of which errors are retryable.
- Circuit breaking, load shedding, and backpressure where appropriate.
- Idempotency for operations with side effects.

### Exercise 29 — Idempotency

The server must bind the key to **a business intent** and identity/scope, recording outcomes in a transaction with a unique constraint or equivalent mechanism. On retry with the same key, **look up the stored result/current state** rather than creating another order. If reused with a different payload, reject as a conflict per contract.

### Exercise 30 — Skewed Clock and Tokens

A verifier 3 minutes fast may treat `exp` as already passed before true issuer time, rejecting valid tokens early. You can configure a **small, bounded skew leeway** informed by time-sync infrastructure and security needs; unbounded leeway widens the abuse window and breaks expiration contracts.

### Exercise 31 — Fencing

A can wake up holding stale lease beliefs. **The data store** must compare the fencing token/epoch against the highest accepted value and reject A's command once B holds a newer token. Checking only at the coordinator cannot stop an in-flight request reaching storage.

### Exercise 32 — Read-Your-Writes

**No** in the observed scenario: the client finished writing `x=2` yet immediately read `x=1`. One way to guarantee read-your-writes is **reading from the primary** or waiting for/routing to a replica that has reached the required **version/log index** for that write.

### Exercise 33 — LWW and Clocks

No. A wrote earlier in real time, yet because its clock ran fast, A received a higher timestamp; LWW picks A according to its **timestamp rule**, not true operation order. If the business requires strong ordering, use a proper commit/version/consensus protocol.

### Exercise 34 — Quorum Intersection

With 7 replicas and two quorums of size 4:

\[
|Q_1\cap Q_2|\ge 4+4-7=\boxed{1}.
\]

**Intersection alone is insufficient** to guarantee linearizability; you also need proper version/log selection, leader fencing, read/write protocols, membership handling, and commit semantics.

### Exercise 35 — Consumer Applying Stale Version

Applying state snapshot version 8 and then version 7 can **regress state to an older version**. One solution is tracking the highest applied version per entity and accepting snapshots only if newer via an atomic check. If events are deltas rather than snapshots, different ordering/dedup designs are required.

### Exercise 36 — Sensor Event Time

To aggregate by **measurement time**, use `measured_at` after applying sound clock-validation/correction policies. You need watermarks/late-event policies, future/past skew thresholds, rules for updating published windows, and separation between clock skew and network delay.

### Exercise 37 — Created_at vs. Commit

**No.** T1 got an earlier timestamp yet committed after T2. If commit order is required, rely on **mechanisms/metadata guaranteed by the DB** under its contract, not application-assigned creation timestamps.

### Exercise 38 — Tracing with Clock Skew

You cannot conclude B ran spontaneously before A called it. Parent/child spans or RPC message IDs establish **invocation/receipt relationships**, while host clocks may be skewed. Rely on span relationships, local monotonic durations, clock sync, boundary logs, and network telemetry.

### Exercise 39 — HTTP 202

`202 Accepted` **does not guarantee job completion**. The API should return `job_id`, expose a status endpoint or notification channel (`PENDING/RUNNING/SUCCEEDED/FAILED`), define retry rules, ensure idempotency, and provide durable result retrieval upon completion.

### Exercise 40 — Last Ticket and Network Partition

Both regions **promised the same unique resource**. Picking the higher timestamp after reconnection decides which record wins in storage, yet **does not automatically cancel the promise or external side effects** made to the other customer.

Two or more strategies:

1. **Quorums, consensus, transactions, or a valid leader** protecting commit decisions; the side without quorum cannot promise success, trading availability/latency.
2. **Pre-allocated quota/escrow** so each region sells only within assigned quota; with one ticket left, only one region holds selling rights.
3. **Intentional overbooking** with compensation/refund workflows, if permitted by business rules and clearly disclosed in the contract.

The design must separate "reservation" from "ticket issued," track payment states, handle retries/idempotency, and define compensation ownership.

**Exercise summary:** Incorrect conclusions usually stem from **treating timestamps as causal proof**, **treating timeouts as failure proof**, or **treating local state as global truth**. For sound systems, tie every claim to specific guarantees of clocks, messaging protocols, transactions, and consistency models.

## 38. Checklist: Designing Systems Without an Instantaneous Global View

A reliable distributed design should answer these questions **before implementation**, especially wherever data mutations, deadlines, retries, or multiple replicas exist.

### A. System Model and Observation Sources

1. **What processes/nodes exist?** Where are memory, network, database, and external service boundaries?
2. **Who owns authoritative state?** Is there a primary, leader, or final source of truth?
3. **Which copies can be stale?** How do replicas, caches, dashboards, and logs lag behind?
4. **Communication via messages or shared storage?** What delivery/ordering guarantees does each channel provide?
5. **What does "seen here" mean?** Received, processed, committed, replicated, or published?
6. **Are observation time and event/commit time separated?** How old is observed data?
7. **Is the failure model specified?** Are crashes, partitions, message loss/reordering, pauses, clock skew, and Byzantine behavior in scope?

### B. Latency and Performance

8. **Which stages make up end-to-end latency?** Network, queues, CPU, locks, DB, TLS, or downstream dependencies?
9. **Are you measuring RTT or one-way delay?** Does cross-host measurement have sufficient clock-uncertainty bounds?
10. **Do latency metrics track percentiles?** p50, p95, p99, timeouts, and spikes under load?
11. **Are there fan-outs or sequential chains?** Is tail latency amplified by the slowest shard?
12. **How are deadlines propagated?** Do dependencies know the remaining budget?
13. **Are backpressure and load shedding present?** How does an overloaded service reject, queue, or defer work?
14. **Do retries use backoff+jitter and bounds?** Prevent retry storms during incidents.

### C. Clocks and Timestamps

15. **What is the wall-clock source?** NTP, PTP, hypervisor, device clock, or application clock?
16. **Are clock offset and drift monitored?** Are skew thresholds and alerts defined?
17. **What accuracy is guaranteed?** Never confuse resolution with accuracy.
18. **Is monotonic time used for elapsed durations?** Are suspend and restart handled per contract?
19. **Are raw monotonic timestamps sent between hosts?** If so, fix the protocol.
20. **Do timestamps specify timezone/epoch/unit?** Are UTC, ms vs. s, leap-second policy, and serialization clear?
21. **Which clock drives tokens/leases/TTLs?** Is clock-skew leeway bounded by risk?

### D. Causality and Ordering

22. **Which order is required?** Local program order, causal order, per-key order, total log order, or commit order?
23. **Are send→receive links identifiable?** Are message IDs and correlation metadata attached?
24. **Are Lamport clocks used in the valid implication direction?** `a→b` ⇒ `L(a)<L(b)`, never the reverse.
25. **Do you need to detect concurrent writes?** Vector/version clocks, version checks, or CRDTs?
26. **Are process identities and epochs explicit?** How is clock/version state handled across restarts or membership changes?
27. **Do physical timestamps decide winners?** Is wall-clock LWW risk acceptable?
28. **Is a total order just for sorting logs or for committing state?** Those are different goals.

### E. Consistency and Snapshots

29. **Which consistency model is required?** Linearizable, sequential, causal, eventual, or session guarantees?
30. **Are there multi-replica invariants?** Non-negative stock, conserved balances, or single-sale tickets?
31. **Are writes allowed during a partition?** Decide per operation on availability vs. consistency.
32. **Do quorums have an explicit protocol?** Intersection alone does not ensure correctness.
33. **Is replica lag bounded and observed?** Do users get read-your-writes?
34. **Do snapshots form a consistent cut?** Are in-flight messages captured?
35. **Are channels FIFO and reliable for the snapshot algorithm?** If not, use a suitable variant.
36. **Is conflict merging defined?** Does the data suit CRDTs or require coordination?

### F. Failures, Leases, and Side Effects

37. **Are timeouts treated as UNKNOWN?** Never assume an earlier request failed.
38. **What is the scope of an idempotency key?** User, action, payload, and lifetime clearly defined?
39. **Is the commit point explicit?** Distinguished between accepted, queued, processed, durable, and completed?
40. **What are the limits of message delivery guarantees?** Does broker "exactly once" cover external side effects?
41. **Are outcomes durably stored for reconciliation?** Can retries look up prior state after restarts?
42. **Do leases use resource-enforced fencing/epochs?** Will a paused old worker be rejected on wakeup?
43. **Are external side effects compensable?** Emails, payments, inventory, and shipping do not always roll back like DB transactions.
44. **Is recovery after network partitions designed?** How are conflicts, retries, backfills, and intermediate states handled?

### G. Observability and Testing

45. **Do trace/span/message IDs link causal chains?** Avoid relying on timestamps as sole evidence.
46. **Is clock skew separated from network delay?** Are logs normalized to UTC with tracked uncertainty?
47. **Do dashboards flag stale/unknown data?** Never mark a node "green" from stale readings.
48. **Have injected latency, packet loss, and reordering been tested?** Do contracts hold when messages arrive late?
49. **Have GC pauses, worker restarts, and clock steps been tested?** Especially for leases and deadlines.
50. **Have concurrent writers and partitions been tested?** Any overbooking, lost updates, or double charges?
51. **Has DB commit success followed by response loss been tested?** Does retrying duplicate side effects?
52. **Have recovery paths been measured, not just steady state?** Tail latency, backlog drain, replica catch-up, and replay?

### Quick Diagnostic Table

| Symptom | Hasty Conclusion to Avoid | What to Check |
| --- | --- | --- |
| Log B shows earlier timestamp than log A even though B received from A | "B ran before A" | Clock skew, trace links, send/receive causality |
| Request timeout | "Server definitely never processed it" | Idempotency key, commit state, correlated logs |
| Replica returns old version | "Database lost data" | Replication lag, consistency level, read source |
| One slow shard slows the API | "All shards are slow" | Fan-out behavior, max latency, per-dependency p99 |
| Missed heartbeats | "Node is dead" | Network partition, GC pause, scheduling, failure detector |
| Two leaders write concurrently | "Leases already prevented that" | Term/epoch/fencing enforcement at resource server |
| Dashboard shows conflicting states | "A node has corrupt data" | Observation times, snapshot consistency, in-flight messages |
| Event v8 arrives before v7 | "Broker corrupted data" | Per-partition order vs. parallel processing vs. version checks |
| Token rejected earlier than expected | "User acted wrongly" | UTC, drift, NTP, leeway, and TTL semantics |
| Two regions sell last ticket during partition | "Sorting timestamps fixes it" | Invariants, quorum/escrow, or compensation workflow |

### A Rule for Testing Claims About a System

Whenever documentation or code says:

> "At that moment, all nodes know X."

rewrite it into a verifiable statement:

> "Nodes in set N have acknowledged receiving/committing version V via protocol P before deadline D, under failure assumptions F."

The second phrasing exposes the conditions the solution relies on. If you cannot specify `N, V, P, D`, and failure assumptions, the first claim is likely **an unverified assumption**.

## 39. Core Vocabulary and Summary

### Glossary

| Concept | Brief Meaning |
| --- | --- |
| **Distributed system** | Multiple processes/nodes coordinating via communication and distributed state |
| **End-to-end latency** | Time from start to finish of an operation at defined measurement points |
| **RTT / one-way delay** | Round-trip time / single-direction transmission latency |
| **Tail latency** | Slow cases in the high percentiles of the distribution, such as p99 |
| **Clock offset** | Displayed difference between a clock and reference time at a point in time |
| **Clock drift** | Rate discrepancy causing clock error to accumulate over time |
| **Wall-clock** | Calendar time source used for UTC/timestamps |
| **Monotonic clock** | Time source suitable for local elapsed-time measurement per contract |
| **NTP / PTP** | Network time synchronization protocols with specific assumptions |
| **Time uncertainty** | Modeled/estimated error bound when assigning timestamps |
| **Happens-before** | Causal relation built from local order, send/receive, and transitivity |
| **Concurrent events** | Two events with no happens-before relation in either direction |
| **Lamport clock** | Logical counter providing an ordering compatible with causality |
| **Vector clock** | Vector metadata enabling comparison of causality vs. concurrency in a model |
| **Hybrid logical clock** | Label combining a physical time component and a logical counter |
| **Consistent cut** | Snapshot event set closed under causal dependency |
| **In-flight message** | Message sent before the cut but not yet received at the cut |
| **Chandy–Lamport snapshot** | Distributed snapshot algorithm using markers under appropriate channel assumptions |
| **Failure detector** | Mechanism for suspecting failures from observations/timeouts under a model |
| **Deadline / timeout** | Desired completion time / wait limit for an operation |
| **Exponential backoff / jitter** | Increasing retry intervals / spreading retry timing randomly |
| **Idempotency key** | Identifier enabling safe retries of one intent without duplicate unwanted effects |
| **Lease / fencing token** | Time-bounded ownership / generational token blocking stale actors |
| **Replication lag / stale read** | Delay in propagating updates to replicas / reading an older version |
| **Linearizability** | Single-object model respecting real-time order of non-overlapping operations |
| **Eventual / causal consistency** | Gradual convergence / preservation of causal order under the model |
| **Quorum** | Sufficient subset of nodes required to participate/agree per protocol |
| **CRDT** | Replicated data structure with convergent merge rules by definition |
| **Event time / processing time** | When an event occurred at the source / when the system processes it |
| **Distributed trace / span** | Metadata linking work across multiple services |

### Summary Mind Map

```mermaid
flowchart TD
    A["Multiple nodes with local state"] --> B["Network delay / loss / partition"]
    A --> C["Clock offset / drift / uncertainty"]
    B --> D["Each node knows only what it observed"]
    C --> D
    D --> E["Causality: happens-before, logical clocks"]
    D --> F["Consistency: replication, quorum, transactions"]
    D --> G["Timeouts, retries, idempotency, leases"]
    E --> H["Snapshots / tracing / ordering"]
    F --> I["Protect business invariants"]
    G --> I
    H --> J["Bounded observability and debugging"]
    I --> K["System correct by contract"]
    J --> K
```

### Five Takeaways to Remember

1. **Latency does not merely slow apps down:** it causes different nodes at the same UI "moment" to **know different things**.
2. **Two clocks need not agree:** wall-clocks serve calendar time, monotonic clocks serve local durations, while causality requires **messages and logical labels**.
3. **Happens-before is a partial order:** Lamport clocks preserve one direction of causality; vector clocks detect concurrency; neither automatically resolves business conflicts.
4. **There are no free instantaneous global snapshots:** consistent-cut algorithms must account for local state **and** in-flight messages under proper communication assumptions.
5. **Timeouts, retries, leases, and replicas need explicit contracts:** missing responses do not prove failure; resyncing does not undo double charges or overbooking; correctness demands **versions, idempotency, transactions, fencing, and suitable consistency mechanisms**.

### Closing Thought

Distributed systems do not run on a single perfect clock, an instantaneous network, or one state snapshot visible everywhere at once. Every node holds only **local observations**, combined with information transmitted across channels that have latency, failures, and distinct ordering. That is why measuring time, sorting logs, and deciding on state updates must rely on **the right kind of guarantee**.

When designing, ask: **what do I know for certain, via which mechanism, and what remains unobserved?** Use monotonic clocks for single-process durations; use causality and logical clocks to reason about order; use consistency protocols and transactions to uphold invariants; use deadlines, bounded retries, and idempotency to handle slow or lost responses; and use traces and snapshots to diagnose within their true limits.

That is the foundation for moving from a single-machine program to a multi-machine system that remains **explainable, verifiable, and recoverable even when messages arrive late, clocks differ, and global state is never visible instantaneously**.
